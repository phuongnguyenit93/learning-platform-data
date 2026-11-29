# Quy tắc `exports`: `import module` không mở quyền truy cập nội bộ

## 1. Mục tiêu, phạm vi và nguyên tắc cốt lõi

Khi viết `import module java.base;`, bạn có thể dùng trực tiếp `List`, `Map` hoặc `Collectors` mà không cần liệt kê `java.util.*`, `java.util.stream.*`. Nhưng điều này **không cấp thêm quyền** truy cập các package nội bộ của JDK. Cú pháp **module import** chủ yếu thay đổi **cách một compilation unit tìm tên kiểu (type names)**; còn **module readability, `exports`, `opens` và Java access modifiers** tiếp tục quyết định những gì code được phép sử dụng.

Bài thuộc chương **Import module** của học phần **`JAVA_VERSION_JAVA23`**. Học phần nghiên cứu các cải tiến quanh Java 23 còn giá trị với JDK hiện đại, phân biệt khả năng đã chuẩn hóa với preview. Vì vậy, ví dụ sử dụng **module import đã final từ Java 25**; Java 23 được nhắc để hiểu mốc **JEP 476 preview**, không khuyến nghị giữ nguyên chế độ preview cũ cho dự án mới.

Sau bài học, bạn có thể:

1. Giải thích `import module M;` thực sự nhập các kiểu nào và **không** nhập kiểu nào.
2. Phân biệt **`requires`, `requires transitive`, `exports`, `exports ... to`, `opens`**.
3. Hiểu bộ lọc **module được đọc → package được export tới module hiện tại → type là `public`**.
4. Chứng minh `java.base` không export `jdk.internal.misc`, dù bạn viết `import module java.base;`.
5. Thử `java.sql` với các packages được export từ module mà nó đọc nhờ `requires transitive`.
6. Xử lý lỗi **tên trùng** như `java.util.List` và `java.awt.List` khi import nhiều modules.
7. Phân biệt **truy cập trực tiếp lúc biên dịch** và **deep reflection ở runtime**.
8. Biết cách sửa lỗi module configuration bằng **API công khai và khai báo dependency đúng**, thay vì mở các gói nội bộ một cách tùy tiện.

**Thông điệp chính:**

```text
import module M;
       |
       +-- Đưa những public top-level types có thể truy cập
       |   vào phạm vi tìm kiếm tên của file nguồn hiện tại.
       |
       +-- KHÔNG tự sửa module-info.java.
       +-- KHÔNG bổ sung exports hoặc opens của module M.
       +-- KHÔNG bỏ qua public/package-private/private.
       +-- KHÔNG cho quyền truy cập jdk.internal.*.
       +-- KHÔNG thay thế sự kiểm tra module readability.
```

## 2. Trạng thái tính năng qua các phiên bản JDK

| JDK | JEP | Trạng thái `import module` | Cách sử dụng |
| --- | --- | --- | --- |
| **Java 23** | **JEP 476** | **Preview lần đầu** | `javac` và `java` cùng **JDK 23** với flags preview khi thực hành lịch sử |
| **Java 24** | **JEP 494** | **Second Preview** | Chỉ xem là giai đoạn phát triển, không phải API/ngữ pháp cuối cùng |
| **Java 25** | **JEP 511** | **Chuẩn hóa (final)** | `import module M;` **không cần `--enable-preview`** |
| **Java 26–27** | Quy tắc ngôn ngữ chuẩn | Được duy trì | Đọc JLS và Javadoc/JDK toolchain đúng phiên bản |

Với project **đang sử dụng JDK 25 hoặc mới hơn**, ví dụ trong bài có thể biên dịch với:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Trong khi đó, để **tái hiện preview Java 23** với source `import module`:

```bash
# Cả hai executable phải thuộc JDK 23:
javac --enable-preview --release 23 ModuleExportDemo.java
java --enable-preview ModuleExportDemo
```

Không thể dùng `javac` của JDK 25 cùng `--enable-preview --release 23` để giả lập preview ngôn ngữ Java 23: compiler mới chỉ bật preview **của chính bản compiler**. Nếu đã biên dịch một class có marker preview Java 23 **67.65535**, JVM Java 25 cũng không load nó nguyên trạng; hãy **biên dịch lại từ source**.

**Điểm áp dụng bền vững:** kiến thức về **JPMS exports, access control và readability** vẫn hữu ích dù cú pháp module import đã final. Không dùng `--enable-preview` chỉ vì học phần này có tên Java 23.

## 3. Hiểu chính xác `import module M;`

### 3.1. `import` là quy tắc phân giải tên, không phải cấp quyền

Trong **JLS 7.5.5 — Single-Module-Import Declarations** từ Java 25, cú pháp:

```java
import module M;
```

nhập **theo nhu cầu (on demand)** các **`public` top-level classes và interfaces** trong:

1. Những **packages module `M` export đến module hiện tại**.
2. Những packages được export từ **các module mà module hiện tại đọc được do đọc `M`**, điển hình qua `requires transitive`.

Một `import` không có hiệu lực toàn project: nó chỉ làm các tên kiểu có thể được dùng bằng **simple names** trong **compilation unit chứa `import`**.

**Không có bước “tải mọi class của module vào bộ nhớ” khi viết import.** Đây là khai báo cú pháp phục vụ phân giải tên lúc biên dịch. Việc load class, module resolution và chạy code được JVM xử lý riêng theo ngữ cảnh.

### 3.2. Ba bộ lọc quyết định type được dùng hay không

```text
       Module A muốn dùng type T của Module B
                        |
              [1] A đọc được B?
                  |          |
                 Không      Có
                  |          |
            Không thấy    [2] Package chứa T
             module       được B export tới A?
                              |             |
                             Không          Có
                              |             |
                       Không truy cập   [3] T là public?
                                       |           |
                                      Không        Có
                                       |           |
                                Không truy cập  Có thể gọi
                                   từ A         API accessible
```

Còn **bộ lọc thứ tư** khi gọi một member: constructor/field/method cần có **access modifier** hợp lệ (`public`, `protected` và các quy tắc riêng), không phải cứ class `public` là mọi thành viên bên trong dùng được.

### 3.3. Phạm vi của module import

| Điều bạn viết | Tác dụng |
| --- | --- |
| `import java.util.List;` | Một kiểu cụ thể, ưu tiên rõ ràng |
| `import java.util.*;` | Những kiểu accessible từ **một package** |
| `import module java.base;` | Những kiểu accessible của **các package được `java.base` export** |
| `requires java.sql;` | Module hiện tại **đọc được `java.sql`** |
| `exports com.example.api;` | Module của bạn **export package** để modules khác dùng API công khai |
| `opens com.example.internal;` | Cho phép **deep reflection runtime**, **không** tự cấp quyền type import lúc compile |

Không thể thay thế `requires`/`exports` chỉ bằng cách tăng số dòng import. Ngược lại, một module có thể đọc module khác và truy cập API bằng tên đầy đủ mà **không cần** `import module`.

## 4. Ví dụ chạy được: `java.base` chỉ cung cấp API đã export

### 4.1. Một file hoàn chỉnh — Java 25+ không preview

Trong một project thử nghiệm riêng, tạo **`ModuleExportDemo.java`**:

```java
import module java.base;

public final class ModuleExportDemo {
    public static void main(String[] args) {
        List<String> values = List.of("java", "module", "exports");

        String text = values.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));

        System.out.println(text);
        System.out.println("count=" + values.size());
    }
}
```

**JDK:** Java 25+; `import module` **standard từ JEP 511**. **Dependencies:** chỉ JDK. **Không cần flags preview**. Các types `List` và `Collectors` là `public` ở những packages mà `java.base` export (`java.util`, `java.util.stream`).

Chạy:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Kết quả:

```text
JAVA MODULE EXPORTS
count=3
```

Lưu ý: tuy code source này có thể nghiên cứu từ JEP 476 Java 23, **hướng dùng cho chương trình mới** là **cú pháp đã final trên JDK mới**, không giữ preview flags theo lịch sử.

### 4.2. Điều mà lệnh `import module java.base;` KHÔNG làm

```java
import module java.base;

// Đây là đoạn minh họa CỐ Ý SAI, không phải chương trình biên dịch được.
class IllegalInternalAccess {
    jdk.internal.misc.Unsafe instance;
}
```

Compiler phản hồi tương tự:

```text
package jdk.internal.misc is not visible
(package jdk.internal.misc is declared in module java.base,
 which does not export it to the unnamed module)
```

**Tại sao?** `jdk.internal.misc` tồn tại trong module `java.base`, nhưng **không được export cho code ứng dụng ở unnamed module**. `import module` chỉ tìm từ những packages đã export; ngay cả việc ghi **fully qualified name** `jdk.internal.misc.Unsafe` cũng không vượt qua JPMS access checks.

**Mấu chốt:** module chứa một package **không đồng nghĩa** module export package đó. Việc Javadoc/search source hiển thị internal APIs cũng **không** chứng minh chúng được hỗ trợ làm public API.

### 4.3. `public` và `exports` là hai điều kiện độc lập

Giả sử module `com.demo.lib` chứa:

```java
// module-info.java (minh họa, không phải file riêng đã được tạo)
module com.demo.lib {
    exports com.demo.lib.api;
    // Không exports com.demo.lib.internal.
}
```

Nếu `com.demo.lib.internal.InternalUtil` được khai báo `public`, module khác **vẫn không thể gọi trực tiếp** khi package `com.demo.lib.internal` không được export tới nó.

Ngược lại, trong package được export, một **package-private top-level class** vẫn không accessible từ module khác. **`exports` không tự biến class package-private thành `public`** và không cấp quyền vào private fields/methods.

## 5. `requires` và `requires transitive`: đi qua những API công khai nào?

### 5.1. Phân biệt hai kiểu dependency

Xem mô hình giả định:

```java
// module-info.java của m.api (minh họa)
module m.api {
    exports m.api.contract;
    requires transitive m.shared;
    requires m.impl;
}
```

```text
  module m.client
     requires m.api
          |
          v
     module m.api ---- requires transitive ----> module m.shared
          |
          +---------- requires ----------------> module m.impl
```

Khi `m.client` đọc `m.api`:

- Các package `m.api` **export tới `m.client`** có thể đóng góp types qua `import module m.api;`.
- Các packages **`m.shared` export và `m.client` đọc được nhờ cạnh `requires transitive`** cũng có thể đóng góp types.
- `requires m.impl` bình thường chỉ là dependency nội bộ của `m.api`, **không** tự làm `m.client` đọc `m.impl` qua `m.api`.

Đây là một ý tưởng của JPMS: thư viện có thể **tái xuất dependency API** qua `requires transitive` nếu public signatures của nó dựa vào types từ module kia. Nhưng vẫn phải đáp ứng **export-to-current-module** của packages tương ứng.

### 5.2. Ví dụ thật: `import module java.sql;`

Theo tài liệu Oracle về JDK 25, `java.sql` có các transitive dependencies hữu ích đến `java.logging` và `java.xml`. Vì vậy một module import đơn có thể cho các types từ những API liên quan ở phạm vi:

```java
import module java.sql;

public final class SqlExportDemo {
    public static void main(String[] args) {
        Connection connection = null; // java.sql
        Logger logger = Logger.getLogger("lesson"); // java.logging
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance(); // java.xml

        System.out.println("connection=" + (connection == null));
        System.out.println("logger=" + logger.getName());
        System.out.println("xmlFactory=" + (factory != null));
    }
}
```

**JDK:** Java 25+. Không cần driver JDBC, kết nối database, file XML hay bất kỳ credential nào vì đây chỉ là demo **phân giải type names và public API**. Công cụ có thể load XML parser provider JDK, nhưng không parse XML hoặc mở network.

```bash
javac --release 25 SqlExportDemo.java
java SqlExportDemo
```

Kỳ vọng:

```text
connection=true
logger=lesson
xmlFactory=true
```

**Không rút ra rằng `import module java.sql;` làm mở mọi implementation class trong `java.sql` hoặc `java.xml`.** Nó chỉ mang các public top-level types của packages được export và đáp ứng readability vào phạm vi tên.

### 5.3. Có phải import module tự khai báo dependency?

**Không.** Trong source thuộc **named module** `m.client`:

```java
// src/m.client/module-info.java
module m.client {
    requires m.api;
}
```

```java
// src/m.client/m/client/Client.java
package m.client;

import module m.api;

public class Client {
    // Có thể dùng các public types được m.api export tới m.client.
}
```

Nếu `module-info.java` không khai báo `requires m.api;` hoặc một dependency/readability hợp lệ khác, `import module m.api;` **không thay thế** việc cấu hình dependency đó. JLS quy định compile-time error khi module `m.api` không được module hiện tại đọc.

Với code **classpath/unnamed module**, quy tắc module resolution khác named modules; một số modules chuẩn là mặc định resolved. Đừng tự áp dụng nguyên văn một file `module-info.java` giả định cho một chương trình trên classpath.

## 6. `exports`, `exports ... to` và `opens` khác nhau thế nào?

### 6.1. Export không có `to` và export có `to`

Hãy xem một module:

```java
// module-info.java (minh họa)
module demo.provider {
    exports demo.provider.api;
    exports demo.provider.friend to demo.friendclient;
    opens demo.provider.internal to demo.friendclient;
}
```

Trong đó:

- `exports demo.provider.api;`: public/protected API của package `demo.provider.api` có thể được code ở **các module khác** truy cập, nếu các điều kiện readability và Java access đều thỏa mãn.
- `exports demo.provider.friend to demo.friendclient;`: **qualified export**, chỉ trao quyền truy cập package đó cho **module có tên `demo.friendclient`**. Module khác không được quyền chỉ vì nó import `demo.provider`.
- `opens demo.provider.internal to demo.friendclient;`: cho phép **deep reflection** vào package này ở **runtime** đối với `demo.friendclient`, **không export package để code Java client dùng các types ở compile time**.

Từ phía `demo.friendclient`:

```java
import module demo.provider;

// Public types của demo.provider.api được import on demand.
// Public types của demo.provider.friend cũng được import on demand,
// vì module này nằm trong danh sách "to demo.friendclient".
//
// Types của demo.provider.internal KHÔNG được import bằng opens.
```

**Không có khái niệm “mọi package của một module đều công khai” trong JPMS.** Module descriptor là phần hợp đồng của chủ sở hữu thư viện. Consumer không được tự mở rộng hợp đồng ấy bằng một import statement.

### 6.2. Bảng quyết định quyền truy cập

Giả sử module A muốn dùng package P từ module B và A đã đọc được B:

| Cấu hình của B đối với P | A có thể dùng public type trực tiếp? | A có deep reflection vào P? |
| --- | --- | --- |
| `exports P;` | **Có** | Không mặc định vào private members |
| `exports P to A;` | **Có**, vì A là đích | Không mặc định vào private members |
| `exports P to C;`, A khác C | **Không** | **Không**, nếu không có `opens` tương ứng |
| `opens P;` | **Không chỉ nhờ `opens`** | **Có**, theo luật reflective access |
| `opens P to A;` | **Không chỉ nhờ `opens`** | **Có**, cho A |
| Không `exports`, không `opens` | **Không** | **Không** (trừ quyền đặc biệt của cùng module/cơ chế khác) |

**Phân biệt:** `exports` giúp public API accessible cho **compile-time** và ordinary runtime linkage; nó cũng cho ordinary reflection trên những members đã public và accessible. `opens` liên quan **deep reflection** vào cả nonpublic members theo điều kiện runtime, **không phải quyền import package**.

### 6.3. Các mức visibility của Java vẫn áp dụng

Ngay cả với:

```java
module demo.provider {
    exports demo.provider.api;
}
```

và một class:

```java
package demo.provider.api;

public final class PublicFacade {
    public static String title() {
        return "public";
    }

    private static String secret() {
        return "private";
    }
}
```

Module khác có thể dùng `PublicFacade.title()` (nếu đọc được module) nhưng **không** thể gọi `PublicFacade.secret()` trực tiếp, vì member là `private`. `exports` không đổi `private` thành `public`.

Tương tự, class top-level không có modifier `public` vẫn package-private, kể cả package được export.

### 6.4. Không trộn lẫn mở reflective access với type import

Ví dụ một framework muốn truy cập **private field** trong package được `opens ... to framework.module`. Framework có thể dùng reflection khi module đã cho phép, nhưng `import module ...` trong source framework **không tự tạo quyền này**.

Một ví dụ mang tính cấu trúc:

```java
// module-info.java của thư viện:
module demo.provider {
    exports demo.provider.api;
    opens demo.provider.internal to demo.framework;
}
```

Khi lập luận về quyền truy cập, hãy trả lời riêng:

1. Client có **đọc module** đích không?
2. Package đích có **`exports`** phù hợp cho **compile-time type access** không?
3. Nếu dùng reflection: package có **`opens`** phù hợp cho **deep reflection** không?
4. Type/member có visibility phù hợp không?

Không suy từ câu trả lời “có `opens`” sang “được dùng mọi class nội bộ bằng tên đơn”.

## 7. Dự án nhỏ minh họa qualified exports: 2 modules thực tế

Phần này là **bài thực hành trong thư mục riêng của người học**. Nó tạo **hai named modules**: một provider với API công khai, API chỉ export cho một client cụ thể, và một package nội bộ chỉ mở để reflection.

### 7.1. Cấu trúc nguồn

```text
module-import-lab/
  src/
    demo.provider/
      module-info.java
      demo/provider/api/Visible.java
      demo/provider/friend/Friendly.java
      demo/provider/internal/InternalConfig.java
    demo.friendclient/
      module-info.java
      demo/friendclient/Main.java
  mods/                          # sẽ được javac tạo
```

**JDK:** JDK 25+ cho `import module` ở trạng thái chuẩn; không có thư viện ngoài. Nếu project khác đang dùng JDK 23 preview, phải dùng flags riêng của JDK 23 và nên nâng sang JDK final khi thích hợp.

### 7.2. Module provider

File `src/demo.provider/module-info.java`:

```java
module demo.provider {
    exports demo.provider.api;
    exports demo.provider.friend to demo.friendclient;
    opens demo.provider.internal to demo.friendclient;
}
```

File `src/demo.provider/demo/provider/api/Visible.java`:

```java
package demo.provider.api;

public final class Visible {
    private Visible() {}

    public static String message() {
        return "public-api";
    }
}
```

File `src/demo.provider/demo/provider/friend/Friendly.java`:

```java
package demo.provider.friend;

public final class Friendly {
    private Friendly() {}

    public static String message() {
        return "qualified-api";
    }
}
```

File `src/demo.provider/demo/provider/internal/InternalConfig.java`:

```java
package demo.provider.internal;

// public type vẫn bị module encapsulation hạn chế.
public final class InternalConfig {
    private static final String TOKEN = "demo-only";

    private InternalConfig() {}
}
```

**Vì sao `InternalConfig` vẫn có `public`?** Để kiểm tra đúng tác động **`exports`**, không phải gộp thêm lỗi class package-private. Mặc dù class `public`, package `demo.provider.internal` **không được export**, nên client không thể viết `InternalConfig x;` qua import module hoặc tên đầy đủ.

### 7.3. Module client

File `src/demo.friendclient/module-info.java`:

```java
module demo.friendclient {
    requires demo.provider;
}
```

File `src/demo.friendclient/demo/friendclient/Main.java`:

```java
package demo.friendclient;

import module demo.provider;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Visible.message());
        System.out.println(Friendly.message());
    }
}
```

Code này truy cập `Visible` từ **unqualified export** và `Friendly` từ **qualified export cho đúng client module**. Không import `InternalConfig` vì `opens` **không tạo quyền compile-time**.

### 7.4. Compile và chạy bằng JDK 25+

Từ thư mục `module-import-lab` trên Bash:

```bash
javac --release 25 \
    --module-source-path src \
    -d mods \
    -m demo.provider,demo.friendclient

java --module-path mods \
    -m demo.friendclient/demo.friendclient.Main
```

Trên Windows PowerShell, dùng lệnh **một dòng**:

```powershell
javac --release 25 --module-source-path src -d mods -m demo.provider,demo.friendclient
java --module-path mods -m demo.friendclient/demo.friendclient.Main
```

Kết quả dự kiến:

```text
public-api
qualified-api
```

**Các điều kiện cần có:** đúng cấu trúc folders theo tên module và package, Java 25+ toolchain, module source path `src` và module output `mods`. `-m` trong `javac` chỉ định modules cần compile; `-m` trong `java` chọn **main module / main class**, hai lệnh có mục đích khác nhau.

### 7.5. Thử truy cập internal type: lỗi đúng thiết kế

Nếu thêm dòng sau trong `Main.main`:

```java
// CỐ Ý SAI: package không được exports từ demo.provider.
System.out.println(
    demo.provider.internal.InternalConfig.class.getName()
);
```

Compiler sẽ từ chối vì package `demo.provider.internal` **không được export** tới `demo.friendclient`. Dù `module-info.java` có:

```java
opens demo.provider.internal to demo.friendclient;
```

... nó vẫn **không** tạo ordinary source access cho `InternalConfig`. Muốn dùng API public trực tiếp, chủ sở hữu thư viện phải **cố ý export API phù hợp** (hoặc cung cấp facade công khai), không nên dùng reflection để làm đường tắt.

### 7.6. Qualified export chỉ dành cho module có tên chính xác

Nếu tạo thêm `demo.otherclient` với `requires demo.provider;`, thì:

- `Visible` trong `demo.provider.api` có thể accessible.
- `Friendly` trong `demo.provider.friend` **không** accessible, vì package chỉ export tới `demo.friendclient`.
- `InternalConfig` vẫn không accessible trực tiếp, vì không được export.

**Không có “kế thừa quyền” chỉ vì `demo.otherclient` đặt tên giống hoặc cùng package prefix.** Điều kiện `exports ... to` dựa trên **tên module chính xác**.

### 7.7. Nếu muốn cho reflection, cần chủ đích và kiểm thử riêng

Với `opens demo.provider.internal to demo.friendclient;`, code reflection trong `demo.friendclient` có thể thao tác sâu hơn theo luật JPMS:

```java
// Fragment minh họa dùng trong Main.main, không phải source file độc lập.
Class<?> type =
    Class.forName("demo.provider.internal.InternalConfig");
var field = type.getDeclaredField("TOKEN");
field.setAccessible(true);
System.out.println(field.get(null));
```

Nhưng **khả năng phản xạ không đồng nghĩa import quyền truy cập trực tiếp**. Ví dụ này minh họa security model; **không nên** dùng deep reflection để truy cập package nội bộ của một dependency bên thứ ba trái với hợp đồng API. Còn cần đánh giá quyền người chạy, dữ liệu nhạy cảm và rủi ro nâng cấp. Giá trị `demo-only` chỉ là chuỗi minh họa, không phải secret thật.

## 8. Lỗi trùng tên khi import nhiều modules

### 8.1. Vấn đề: import quá rộng có thể làm phát sinh ambiguity

`java.base` export package `java.util` chứa interface **`java.util.List`**. `java.desktop` export package `java.awt` chứa class **`java.awt.List`**. Nếu viết:

```java
import module java.base;
import module java.desktop;

public final class AmbiguousListDemo {
    // CỐ Ý SAI: compiler không biết chọn java.util.List hay java.awt.List.
    List value;
}
```

Bạn có thể gặp lỗi:

```text
reference to List is ambiguous
both class java.awt.List in java.awt
and interface java.util.List in java.util match
```

Đây là lỗi **phân giải tên**, không phải lỗi bảo mật hay thiếu package exports. Cả hai `List` đều là types accessible từ packages đã export. Module import rộng hơn có thể làm **tăng khả năng trùng simple name**.

### 8.2. Sửa bằng một single-type import tường minh

Tạo file `AmbiguityFixedDemo.java`:

```java
import module java.base;
import module java.desktop;
import java.util.List; // Chọn đúng kiểu cần dùng.

public final class AmbiguityFixedDemo {
    public static void main(String[] args) {
        List<String> names = List.of("public", "api");
        System.out.println(names);
    }
}
```

**JDK:** 25+; có module `java.desktop` trong runtime image, không cần mở cửa sổ AWT và không cần `--enable-preview`.

```bash
javac --release 25 AmbiguityFixedDemo.java
java AmbiguityFixedDemo
```

Kỳ vọng:

```text
[public, api]
```

**Vì sao hết trùng?** `import java.util.List;` là **single-type import** cụ thể, có ưu tiên trong cơ chế phân giải tên so với các imports-on-demand tương ứng. Khi dùng nhiều modules, chỉ import tường minh các types cần thiết hoặc viết tên đầy đủ tại vị trí dễ nhầm.

### 8.3. Một module cũng có thể tạo tên trùng

Theo JLS, riêng `import module java.desktop;` đã có thể gây ambiguity với tên **`Element`**, vì các packages export khác nhau của module này chứa types trùng simple name. Do đó:

- Không phải mọi lỗi ambiguous đều đến từ **hai import statements**.
- Compiler chỉ báo ambiguity khi một simple name được sử dụng trong ngữ cảnh cần phân giải, không nhất thiết báo lỗi ngay tại dòng `import module`.
- Không cần bỏ hết `import module`; có thể thêm **single-type import** hoặc dùng tên đầy đủ khi cần.

### 8.4. Dùng tên đầy đủ khi code cần cả hai types

```java
// Đoạn minh họa bên trong một method cần cả hai loại List:
java.util.List<String> items = java.util.List.of("a", "b");
java.awt.List awtList = new java.awt.List();
```

Đây là **method fragment**. Tạo `java.awt.List` thực sự có thể cần môi trường GUI; **không chạy nó trong headless CI** chỉ để chứng minh type name có thể phân biệt. Khi thử bằng IDE/compiler, chỉ cần chọn `java.util.List` hoặc dùng `java.awt.List` trong một API GUI thích hợp.

## 9. Kiểm tra `exports` thực tế từ module descriptor

### 9.1. Dùng `java --describe-module`

Công cụ launcher `java` có khả năng in thông tin module descriptor.

```bash
java --describe-module java.base
java --describe-module java.sql
```

Trên PowerShell có thể lọc:

```powershell
java --describe-module java.base | Select-String 'exports java.util','jdk.internal.misc'
java --describe-module java.sql | Select-String 'requires'
```

**Đọc kết quả đúng cách:**

- `exports java.util`: package `java.util` được export không giới hạn module đích.
- Một dòng `qualified exports ... to ...` cho package nội bộ là **export có đích cụ thể**, không phải public API cho mọi chương trình.
- Các dòng `requires transitive` giúp xác định tại sao một import module có thể bao gồm types từ modules khác.
- Tên một package xuất hiện trong descriptor **không tự nghĩa là nó được export đến module của bạn**.

Không dựa vào một output duy nhất của JDK 25 để kết luận mọi vendor/JDK 27 đều có cùng nội dung internal modules. Những package không phải API Java SE công khai có thể thay đổi theo bản JDK.

### 9.2. Từ ngôn ngữ sang module graph

Khi phân tích một thư viện:

```text
source file:
  import module some.library;
          |
          v
module-info.java của consumer:
  requires some.library;
          |
          v
module descriptor của library:
  exports package.api;
  exports package.friend to consumer.name;
  requires transitive shared.contract;
          |
          v
type Java cụ thể:
  public class/interface?
  method/field accessible?
```

**Đây là bốn tầng kiểm tra khác nhau**. Nếu `import module` không giúp type accessible, xác minh **readability**, **package exports** và **Java visibility** theo thứ tự, thay vì sửa bừa import.

### 9.3. Các nguồn để kiểm tra

| Nguồn | Trả lời câu hỏi |
| --- | --- |
| `java --describe-module M` | Module `M` export packages nào, requires modules nào? |
| `module-info.java` của thư viện | Chính sách đọc, export, open và service |
| JavaDoc API docs | Type nào thực sự được công bố công khai, ở phiên bản nào? |
| JLS `7.5.5` | Một module import khai báo những public top-level types nào? |
| JLS `6.6` và `7.7.2` | Access modifiers/exports/opens tác động tới quyền truy cập ra sao? |
| `jdeps` trong workflow đầy đủ | Class/JAR phụ thuộc modules nào, có dùng internal APIs không? |

Không xem decompile nội bộ thư viện là “hợp đồng chính thức” nếu tác giả không công bố những classes đó làm public API.

## 10. Phân biệt cờ dòng lệnh có thể thay đổi module graph

`import module` **không** có cùng ý nghĩa với các tùy chọn JVM/compiler sau:

| Cơ chế | Vai trò | Có phải tác dụng của `import module`? |
| --- | --- | --- |
| `--add-modules` | Bổ sung root modules/cho module được resolve | **Không** |
| `--add-reads` | Điều chỉnh quan hệ readability trong ngữ cảnh cụ thể | **Không** |
| `--add-exports` | Cấp quyền truy cập bổ sung tới package chỉ định | **Không** |
| `--add-opens` | Mở package cho reflection runtime theo đích chỉ định | **Không** |
| `--enable-preview` | Bật tính năng preview **của chính release JDK đang chạy** | **Không** từ Java 25 trở đi |
| `--module-path` | Chỉ định vị trí tìm các named modules | **Không**, chỉ là cấu hình môi trường |

**Lưu ý quan trọng về `--add-exports`:** đây là một cơ chế override encapsulation có thể phục vụ công cụ/migration theo kiểm soát, **không phải cách chuẩn** để dùng `jdk.internal.*` lâu dài. Nó không biến internal API thành **Java SE supported public API**, không bảo đảm tương thích release sau, và có thể tạo rủi ro bảo mật/bảo trì.

**Tương tự `--add-opens`** có thể cấp reflection runtime theo module đích, nhưng **không khiến một source import các type từ package chỉ `opens`**. Không khuyên dùng flags này như bước mặc định “sửa lỗi module import”.

### 10.1. Trường hợp đặc biệt `import module java.se;`

`java.se` là **aggregator module**; bản thân nó không export nhiều packages như `java.base`, mà dựa vào **requires transitive** để tập hợp các modules Java SE. Trên JDK mới, `import module java.se;` có thể làm nhiều public API types hiện diện theo nhu cầu.

Với code ở **unnamed module**, `java.se` có thể **không thuộc các root modules mặc định**, và có thể cần `--add-modules java.se` để resolve nó, theo Oracle Java 25 guide.

**Không nên dùng aggregator import như một giải pháp vượt quyền.** Nó chỉ mở rộng tập **accessible exported API names**, có thể tăng ambiguity, không tự mở các package internal, và cũng không thay thế metadata dependencies của named modules.

### 10.2. Khi một runtime image được tối giản

Một custom runtime image tạo bằng `jlink` có thể chỉ có một tập modules. Khi chương trình cần `java.sql`/`java.desktop` nhưng image không chứa module đó, không thể sửa chỉ bằng câu `import module java.sql;` ở source. Cần cấu hình runtime image và module resolution đúng với dependency, kiểm tra:

```bash
java --list-modules
```

**Đây là vấn đề hiện diện module tại runtime**, không phải chuyện syntax import. Đừng nhầm “compiler tìm thấy type” với “runtime image có module đó”.

## 11. Phân biệt `exports` với các cơ chế đóng gói và bảo mật khác

### 11.1. Import/module export không phải sandbox

JPMS giúp ứng dụng tuân theo boundaries của modules và hạn chế truy cập trực tiếp vào các packages không export, nhưng:

- Module import **không** cấp quyền mạng, file I/O, database hoặc private field.
- `exports` **không** kiểm tra authorization cho từng người dùng hay business object.
- Một `public` method được export có thể có side effects cần kiểm soát riêng.
- `opens` dành cho runtime reflection, không phải cam kết rằng framework nên đọc mọi dữ liệu.
- Java 24+ đã **vô hiệu hóa vĩnh viễn Security Manager** (JEP 486); không thể xem một JVM có module boundaries là security sandbox cho bytecode không tin cậy.

Nếu xử lý **plugins hoặc code của bên thứ ba không tin cậy**, cần tiến trình/VM/container, OS permissions và giới hạn tài nguyên phù hợp, chứ không dựa vào việc không import package nội bộ.

### 11.2. Dùng API công khai là lựa chọn nâng cấp an toàn

Nếu muốn tính năng của một class trong `jdk.internal.*`:

1. Xác định **mục tiêu thật** của code: xử lý bytecode, I/O, concurrency, cryptography, foreign memory, v.v.
2. Tìm **API Java SE hoặc JDK public supported** tương đương trên JDK đích.
3. Đọc Javadoc/JEP và trạng thái final/preview.
4. Kiểm thử trên đúng runtime/vendor.
5. Nếu không có API công khai, cân nhắc thiết kế lại phần phụ thuộc; đừng thêm `--add-exports` như giải pháp thường trực.

Ví dụ thay vì thao tác bytecode bằng internal JDK compiler classes hoặc những thư viện dựa vào internals, Java 24+ cung cấp **Class-File API chuẩn (`java.lang.classfile`, JEP 484)** cho nhu cầu đọc/sinh/biến đổi `.class`. Tuy nhiên **chỉ chọn API đúng bài toán**; `Class-File API` không thay thế mọi công năng của mọi internal JDK class.

### 11.3. `exports` không tự chia sẻ mọi thứ tại runtime

JPMS còn có:

- **Services (`uses`/`provides`)**: định nghĩa cơ chế service provider; `import module` không tự gọi `ServiceLoader`.
- **Reflection**: phụ thuộc opens/ordinary accessibility theo ngữ cảnh.
- **Resources**: truy cập resource phụ thuộc module/classloader APIs và các quy tắc khác, không phải do nhập kiểu đơn.
- **Native access**: có chính sách riêng; module import không bật native-access permissions.

Do vậy, khi debug một hệ thống lớn, đừng kết luận chỉ từ “source đã có `import module foo;`” rằng service providers, resources, reflection và runtime native libraries đều sẵn sàng.

## 12. Chẩn đoán lỗi theo đúng tầng quyền truy cập

### 12.1. Lỗi: package được khai báo trong module nhưng không export

Thông báo dạng:

```text
package jdk.internal.misc is not visible
(package jdk.internal.misc is declared in module java.base,
 which does not export it to the unnamed module)
```

**Chẩn đoán:** module được tìm thấy, package tồn tại, nhưng **không export tới module hiện tại**. Việc thêm `import module java.base;` không thay đổi access restriction.

**Cách xử lý:** tìm public API phù hợp ở package được export; nếu tác giả module là team mình, chủ động thiết kế và export một **facade** nhỏ thay vì mở rộng package nội bộ không cần thiết.

### 12.2. Lỗi: module không được module hiện tại đọc

Ví dụ một named module `client.app` có source:

```java
package client.app;

import module partner.api;

public final class Client {
    // ...
}
```

nhưng `module-info.java` chưa khai báo phụ thuộc `partner.api` và không có cách khác khiến nó readable.

**Chẩn đoán:** ngay cả khi `partner.api` export đúng packages, **module readability** chưa được thiết lập. JLS yêu cầu named module được import phải readable.

**Cách xử lý:** thêm `requires partner.api;` vào module descriptor **nếu đây là dependency chủ đích**, đảm bảo module có trên module path, và build lại. Không dùng `opens` hay `--add-exports` để thay cho một dependency thiếu.

### 12.3. Lỗi: class không phải `public`

Giả sử `demo.provider.api` đã được export nhưng có:

```java
package demo.provider.api;

class PackagePrivateHelper {
    // Không khai báo public.
}
```

Client khác module không thể dùng type bằng simple name hay tên đầy đủ, vì **Java type access modifier** không cho phép. **`exports` chỉ làm accessible những types/members đủ quyền theo Java access rules**.

**Cách xử lý:** gọi một public facade hoặc API được thư viện thiết kế. Không khuyên chuyển helper nội bộ thành `public` chỉ để thỏa một import trong code consumer.

### 12.4. Lỗi: module import chứa nhiều `List`

Thông báo dạng:

```text
reference to List is ambiguous
both java.awt.List and java.util.List match
```

**Chẩn đoán:** hai types đều accessible nhưng cùng simple name. Sửa bằng:

```java
import java.util.List;
```

hoặc viết `java.util.List` tại nơi dùng, thay vì thêm nhiều wildcard imports.

### 12.5. Lỗi: module thiếu trong runtime image

`java --list-modules` không hiển thị một module cần thiết, hoặc ứng dụng báo thiếu module khi launch. Đây thường là vấn đề **module resolution/runtime image**, không phải package exports.

**Cách xử lý:** xác minh `--module-path`, `--add-modules` khi phù hợp, runtime image `jlink`, deployment artifact và dependency graph. Đừng xóa `requires` rồi hy vọng import giúp JVM load class từ module không có.

### 12.6. Lỗi: reflection không có quyền mở package

Ví dụ một framework gọi `setAccessible(true)` và gặp **`InaccessibleObjectException`**. Có thể package **không được `opens` tới module caller**; đây là **deep reflection access** và khác lỗi compile-time `package not visible`.

**Cách xử lý:** nếu bạn sở hữu module, cân nhắc `opens package to framework.module;` với phạm vi tối thiểu và đánh giá bảo mật. Với thư viện bên thứ ba, xem hướng dẫn chính thức/vendor trước khi dùng `--add-opens`.

### 12.7. Lỗi: thiếu flags preview khi biên dịch Java 23

Lệnh sau là **CỐ Ý SAI nếu chạy bằng JDK 23**:

```bash
javac --release 23 ModuleExportDemo.java
```

Do `import module` **preview ở JDK 23**, cần:

```bash
# Chỉ khi đang dùng đúng JDK 23:
javac --enable-preview --release 23 ModuleExportDemo.java
java --enable-preview ModuleExportDemo
```

Ngược lại, trên JDK 25+ **đã final**, cách đúng là:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Không thêm flag preview Java 23 một cách máy móc vào mọi dự án Java hiện đại.

### 12.8. Bảng phân loại lỗi

| Triệu chứng | Tầng cần kiểm | `import module` có sửa được không? |
| --- | --- | --- |
| Không tìm thấy module khi compile | Module observability/path | **Không**, cần dependency/path đúng |
| Module không readable | `requires`/module graph | **Không** |
| Package not exported | `exports`/`exports ... to` | **Không** |
| Type package-private | Java access modifiers | **Không** |
| Private method inaccessible | Java member access | **Không** |
| Simple name ambiguous | Name resolution | Thêm import tường minh/fully qualified name |
| `InaccessibleObjectException` | Runtime `opens`/reflection | **Không** |
| `UnsupportedClassVersionError` | Class-file version/JVM | **Không** |
| `NoClassDefFoundError` | Runtime availability/dependencies | **Không** |
| Internal JDK API yêu cầu `--add-exports` | Unsupported internal dependency | **Không**; nên thiết kế lại bằng public API |

## 13. Quy trình kiểm thử: khẳng định cả thành công lẫn từ chối

### 13.1. Các ví dụ được kiểm chứng trên JDK hiện hành

Trên môi trường có **OpenJDK 25.0.1**:

1. `import module java.base;` cho phép `List` và `Stream` từ public exported packages.
2. `import module java.sql;` cho phép `Connection`, `Logger` và `DocumentBuilderFactory` nhờ exports/readability liên quan.
3. `import module java.base;` cùng `java.desktop` gây ambiguity khi dùng simple name `List`.
4. `jdk.internal.misc.Unsafe` không accessible từ unnamed module vì package không được `java.base` export tới module đó.

**Phép thử số 3 và 4 được kỳ vọng là compile errors.** Trong CI, có thể dùng negative compilation tests với diagnostic patterns và compiler exit code **khác 0**, không coi những thử nghiệm này là lý do phải bypass encapsulation.

### 13.2. Những kiểm tra nên có trong CI project thực tế

| ID | Test | Tiêu chí PASS |
| --- | --- | --- |
| **M01** | `ModuleExportDemo` build bằng JDK25+ | Không dùng preview flags, compile thành công |
| **M02** | Chạy `ModuleExportDemo` | In `JAVA MODULE EXPORTS`, `count=3` |
| **M03** | `SqlExportDemo` sử dụng API transitive | Compile/run, in các trạng thái dự kiến |
| **M04** | `AmbiguityFixedDemo` có `import java.util.List;` | Compile/run không ambiguity |
| **M05** | `AmbiguousListDemo` chỉ có hai module imports | Compiler phát hiện `List` ambiguous |
| **M06** | Truy cập `jdk.internal.misc.Unsafe` trực tiếp | Compiler từ chối do package không export |
| **M07** | Dự án `demo.provider` và `demo.friendclient` | Build/run, in `public-api` và `qualified-api` |
| **M08** | Client thử dùng `InternalConfig` bằng tên đầy đủ | Compiler từ chối vì package không export |
| **M09** | Module thứ ba khác `demo.friendclient` dùng `Friendly` | Compiler từ chối qualified export không đúng đích |
| **M10** | Kiểm tra descriptor của modules | `exports` và `requires transitive` đúng thiết kế |
| **M11** | Test reflection theo `opens` thực tế | Chỉ module đích được grant mới có quyền cần thiết |
| **M12** | Tích hợp trên runtime image đích | Không thiếu named modules hay dependency |

**Phân biệt:** Java 25+ là mức **ngôn ngữ đã final** cho ví dụ; nếu sản phẩm cần hỗ trợ nhiều JDK/vendors, thực sự chạy integration tests trên những JDK/runtime image được hỗ trợ. Biên dịch bằng `--release 25` chưa chứng minh mọi hệ thống vận hành JDK 25 đều có đủ modules, providers hoặc libraries.

### 13.3. Kiểm tra trạng thái khi nâng JDK

```text
1. java --version, javac --version
2. module-info.java và module path
3. java --describe-module <name>
4. public API docs và exports/qualified exports
5. import names, ambiguous/simple names
6. negative compilation tests cho package internal
7. runtime linkage / reflection / service dependencies
8. ghi JDK đã kiểm thử, không suy đoán từ một JDK khác
```

### 13.4. Không cần làm `exports` rộng hơn vì ngại import

Khi consumer phàn nàn `import module foo` không thấy một helper:

- Kiểm tra helper có thuộc **public contract** hay chỉ là implementation detail.
- Nếu helper phải công khai, thêm một **public facade** trong package đã export hoặc thiết kế **qualified export** đúng module đích.
- Nếu chỉ dùng reflection framework, cân nhắc **qualified opens** thay vì export toàn bộ package.
- Nếu vấn đề là thiếu module readability, sửa **`requires`** đúng dependency.
- Nếu chỉ là trùng tên, sửa bằng **single-type import**.

Đây là cách giữ **encapsulation nhất quán**, tránh đánh đổi bảo mật và chi phí bảo trì để tiết kiệm một dòng import.

## 14. Bài tập thực hành và đáp án

### Bài 1 — `import module` nhập những gì?

**Câu hỏi:** `import module java.base;` có tự nhập mọi class nằm trong JDK vào source của bạn không?

**Đáp án:** **không**. Nó chỉ nhập on demand những `public` top-level types thuộc các packages accessible/exported từ `java.base` (và rules về transitive readability nếu có), **không** phải toàn JDK và **không** vượt JPMS access.

### Bài 2 — Internal JDK class

**Câu hỏi:** Sau `import module java.base;`, `jdk.internal.misc.Unsafe` có dùng được trong một classpath application bình thường không?

**Đáp án:** không; `jdk.internal.misc` không được `java.base` export tới unnamed module. Dùng tên đầy đủ cũng không vượt qua `exports`.

### Bài 3 — Package exported nhưng type không public

**Câu hỏi:** Module A export package `a.api` có top-level class `class Helper` (không có `public`). Module B có thể import `Helper` không?

**Đáp án:** **không**, vì Java type visibility không thỏa. `exports` không sửa access modifier của class.

### Bài 4 — Qualified export

**Câu hỏi:** `exports a.friend to b.partner;` cho quyền truy cập package đó tới modules `b.partner` và `b.partner.tests` không?

**Đáp án:** chỉ **`b.partner`**; `b.partner.tests` là **tên module khác**, không tự kế thừa quyền.

### Bài 5 — Mở package cho reflection

**Câu hỏi:** `opens a.internal to b.framework;` có làm `import module a;` đưa `a.internal.InternalType` vào scope của source `b.framework` không?

**Đáp án:** không. `opens` cấp một dạng **runtime reflective access**, không làm package được export cho ordinary compile-time access.

### Bài 6 — Transitive readability

**Câu hỏi:** `m.api` có `requires transitive m.contract` và `requires m.impl`. `m.consumer` chỉ `requires m.api`. `import module m.api;` có thể bao gồm public types từ package exported của module nào?

**Đáp án:** từ `m.api` và **`m.contract`** theo điều kiện exports/readability; **không tự kéo toàn bộ `m.impl`** chỉ nhờ `requires m.impl` thông thường.

### Bài 7 — Trùng tên `List`

**Câu hỏi:** Có `import module java.base; import module java.desktop;` và code `List<String> names;`. Điều gì xảy ra?

**Đáp án:** simple name `List` ambiguous giữa `java.util.List` và `java.awt.List`. Sửa bằng `import java.util.List;` hoặc dùng tên đầy đủ.

### Bài 8 — Thiếu dependency trong `module-info.java`

**Câu hỏi:** Named module `m.client` không đọc `m.api`, nhưng `Client.java` chứa `import module m.api;`. Điều cần sửa là gì?

**Đáp án:** khai báo đúng dependency (`requires m.api;` hoặc cơ chế readability hợp lệ), cung cấp module tương ứng trên module path; không dùng `import` để tạo quan hệ `requires`.

### Bài 9 — `--add-exports` có biến internal API thành chuẩn?

**Câu hỏi:** Nếu một chương trình chạy được khi thêm `--add-exports`, có nên coi internal API là public API ổn định không?

**Đáp án:** **không**. Đây là override encapsulation, không làm API thành supported Java SE contract và có nguy cơ hỏng khi nâng JDK. Nên thay thế bằng API công khai nếu có thể.

### Bài 10 — Xác minh bằng tools

**Câu hỏi:** Cách kiểm tra `java.base` có export `java.util` cho tất cả modules nhưng không export `jdk.internal.misc` cho unnamed module?

**Gợi ý:** `java --describe-module java.base`, đọc dạng `exports`/`qualified exports`; thử JavaCompiler/JShell với public `List` và `jdk.internal.misc.Unsafe`. Không chỉ xem tên class trong JDK source tree.

### Bài 11 — Dự án qualified export

**Yêu cầu:** tạo project mục 7 trên JDK25+, chạy `demo.friendclient` rồi thêm dòng tham chiếu `InternalConfig` vào source.

**Đáp án mong đợi:** bản gốc in `public-api`, `qualified-api`; khi thêm tham chiếu trực tiếp tới internal package, compiler **từ chối**. Không sửa bằng `--add-exports`; đọc lại `opens` và `exports`.

### Bài 12 — Nâng cấp từ Java 23 preview

**Câu hỏi:** Một thư viện còn mang class preview `67.65535`. Muốn chạy trên JDK25 có module imports final, chỉ cần thêm `--enable-preview` lúc launch?

**Đáp án:** **không**. Biên dịch lại từ source theo JDK25, cập nhật API nếu có đổi, kiểm tra `module-info.java`, build/run regression tests; không tái sử dụng class preview của release khác.

## 15. Checklist dùng module import trong ứng dụng

```text
[ ] Đã xác minh JDK 25+ nếu muốn dùng module imports bản final
[ ] Nếu tái hiện Java23 preview, compiler/runtime đều đúng JDK23 + flags
[ ] Import module chỉ là on-demand name resolution, không cấp quyền mới
[ ] Module hiện tại đọc module cần dùng (module-info requires/readability)
[ ] Package được exports đúng tới module hiện tại
[ ] Qualified exports ... to khớp CHÍNH XÁC tên module consumer
[ ] Public top-level type và member access modifiers phù hợp
[ ] Không nhầm opens với exports hoặc module import
[ ] Chỉ dùng deep reflection khi module owner đã cho phép và có lý do
[ ] Kiểm requires transitive khi dùng API phụ thuộc module khác
[ ] Không suy requires M thường làm consumer đọc mọi dependency của M
[ ] Xử lý List/Element/Label trùng tên bằng import cụ thể
[ ] Không cố truy cập jdk.internal.* chỉ nhờ import module java.base
[ ] Không thêm --add-exports/--add-opens như cấu hình mặc định
[ ] Kiểm java --describe-module, --module-path và runtime image
[ ] Test cả code hợp lệ và negative compile tests
[ ] Không coi JPMS là authorization layer hoặc sandbox untrusted code
[ ] Cập nhật JEP/JLS/Javadoc theo JDK target khi nâng phiên bản
```

## 16. Tài liệu chính thức

- [Java SE 25 JLS 7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): phạm vi public top-level types, exports tới module hiện tại và transitive readability.
- [Java SE 25 JLS 7.7.2 — Exported and Opened Packages](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.2): `exports`, qualified exports, `opens`, và khác biệt compile/runtime.
- [Java SE 25 JLS 6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.6): visibility của types và members.
- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): ví dụ `java.base`, `java.sql` transitive dependencies, `java.desktop` ambiguity và cách sửa.
- [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): trạng thái **preview ở Java 23** và lý do ra đời.
- [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): trạng thái **second preview ở Java 24**.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): cú pháp đã **final trong Java 25**.
- [Java SE 23 — Module Import Declarations, Preview JLS](https://docs.oracle.com/javase/specs/jls/se23/preview/specs/module-import-declarations-jls.html): phiên bản đặc tả tương ứng **Java 23 preview**.
- [Oracle JDK 25 — `java.base` module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html): danh sách packages export và Java SE APIs trong `java.base`.
- [Oracle JDK 25 — `java.sql` module](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/module-summary.html): dependencies/transitive exports liên quan database, logging, XML.
- [Oracle JDK 27 — Java Language Specification, Packages and Modules](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html): đối chiếu quy tắc module import và exports của JDK mới.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): nguyên tắc nền của JPMS, module graph và module descriptors.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484): ví dụ một API chuẩn Java 24 thay cho các phương án phụ thuộc internals khi xử lý class files.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): ranh giới bảo mật Java 24+; JPMS không phải sandbox dành cho code không tin cậy.

**Tổng kết:** `import module M;` chỉ làm các **public top-level types của những packages được export và readable** dễ được nhắc tới bằng **simple names** trong file nguồn. Nó **không tự thêm `requires`, không sửa `exports`, không thực hiện `opens` và không cho truy cập internal JDK packages**. `requires transitive` có thể làm lộ thêm **types thuộc các exported packages của dependencies** nhưng không phá visibility; qualified exports chỉ dành cho **module được chỉ định**, còn `opens` phục vụ deep reflection ở runtime. Trong dự án mới dùng **JDK 25+** với module imports đã final; khi kiểm thử lịch sử Java 23 preview, giữ đúng JDK 23 và flags riêng rồi biên dịch lại khi nâng JDK. Khi gặp lỗi, kiểm theo thứ tự **readability → exports → public visibility → name ambiguity → runtime availability** thay vì mở packages nội bộ vô điều kiện.
