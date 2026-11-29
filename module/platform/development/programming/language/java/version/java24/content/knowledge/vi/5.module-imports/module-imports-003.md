# Quan hệ giữa `import module`, `requires` và khả năng đọc module

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Import module.
>
> **Mục tiêu:** phân biệt việc đưa tên kiểu vào phạm vi mã nguồn, khai báo phụ thuộc giữa các module và quyền truy cập API; vận dụng `requires`/`requires transitive` với `import module`; biết cách biên dịch trên JDK 24 và nâng cấp an toàn lên JDK mới hơn.

**Điểm mấu chốt:** `import module M;` giúp dùng tên ngắn của các kiểu công khai thuộc các package được xuất bởi module `M` và các module liên quan theo quy tắc `requires transitive`. Nó **không tự thêm quan hệ đọc module, không thay thế `requires` và không làm lộ package không được `exports`**. Trong một named module, trước khi viết `import module M;`, mã nguồn phải có khả năng *read* module `M`.

Đây là kiến thức nằm trong phạm vi Java 24 nhưng vẫn phù hợp với JDK hiện nay: **JEP 494** đưa Module Import Declarations vào **lần preview thứ hai trên JDK 24**, còn **JEP 511** chuẩn hóa cú pháp trong **JDK 25**. Từ JDK 25, `import module` là tính năng ngôn ngữ chính thức và không cần `--enable-preview` chỉ vì dùng cú pháp này. Sự phân biệt quan trọng khi lựa chọn JDK cho CI, build tool và triển khai.

## 1. Ba câu hỏi khác nhau khi dùng API từ một module

Hãy xét một ứng dụng muốn sử dụng kiểu `java.sql.Connection`:

| Câu hỏi | Cơ chế quyết định | Điều kiện cần |
| --- | --- | --- |
| **Module có được tìm thấy và đưa vào đồ thị phân giải?** | Module resolution, module path, root modules | Module phải quan sát được (*observable*) và được phân giải theo cấu hình build/runtime |
| **Module ứng dụng có quyền đọc module chứa kiểu đó?** | Readability của JPMS, `requires`, `requires transitive` và quy tắc module không tên | Module của ứng dụng phải *read* module chứa API |
| **Kiểu có thể tham chiếu và dùng tên ngắn không?** | `exports`, mức truy cập `public`, `import module` hoặc `import` thông thường | Package phải export phù hợp; import chỉ giúp phân giải tên đơn giản |

Quy trình để đánh giá việc một mã nguồn có dùng được API:

```text
Tìm thấy module trên module path / trong runtime?
                       |
                       v
Module đã được resolve và hiện tại có read module đó?
                       |
                       v
Module chứa kiểu export package cho module hiện tại?
                       |
                       v
Kiểu có public/accessible và tên được phân giải?
                       |
             +---------+---------+
             |                   |
      Tên đầy đủ          Tên ngắn qua import
             |                   |
             +---------+---------+
                       v
            Compiler có thể dùng kiểu
```

Nếu thiếu một điều kiện quyền truy cập, việc thêm import thông thường hay `import module` không thể tự sửa quan hệ module. Một module đã readable cũng **không** đồng nghĩa mọi package trong nó đều được truy cập: `exports` mới kiểm soát API cấp package.

## 2. `import module M;`: chỉ nhập tên kiểu, không khai báo phụ thuộc

Trong một file nguồn Java, cú pháp:

```java
import module java.sql;
```

đưa vào phạm vi tên, theo cơ chế **on demand**, các *public top-level types* của:

1. Những package mà module `java.sql` export cho module chứa file hiện tại.
2. Những package được export bởi các module mà module hiện tại đọc được **do việc đọc `java.sql`**, tức các phụ thuộc `requires transitive` có liên quan.

`import module` chỉ có hiệu lực trong **compilation unit** chứa nó. File Java khác trong cùng package vẫn phải khai báo import riêng nếu muốn dùng tên ngắn. Các kiểu không `public`, package không export phù hợp, hoặc phần tử nằm trong module không đọc được sẽ không trở nên khả dụng chỉ vì import.

Những điều **không xảy ra** khi thêm `import module`:

- Không tự thêm `requires M;` vào `module-info.java`.
- Không tự đặt module `M` vào tập root modules nếu chưa được resolve.
- Không cấp quyền truy cập vào package nội bộ chỉ có `opens` mà không `exports`.
- Không sửa cách module khác đọc module của ứng dụng.
- Không import các method hoặc field tĩnh theo kiểu `import static`.

**Quy tắc của JLS:** nếu `M` *không được module hiện tại đọc*, `import module M;` gây lỗi biên dịch. Đây là trọng tâm để phân biệt import với dependency.

## 3. `requires` là khai báo quan hệ đọc trong `module-info.java`

Giả sử file `module-info.java` của ứng dụng có nội dung:

```java
module com.example.app {
    requires java.sql;
}
```

Đây là một **named module**. Khai báo `requires java.sql;` tạo phụ thuộc đến module `java.sql` và cho phép `com.example.app` *read* module đó sau khi resolution thành công.

Khi ấy, mã nguồn bên trong ứng dụng có thể dùng:

```java
package com.example.app;

import module java.sql;

public class Main {
    public static void main(String[] args) {
        Connection connection = null; // java.sql.Connection
        System.out.println(connection);
    }
}
```

Ở đây:

- `requires java.sql;` xác lập **readability**.
- Module `java.sql` xuất package `java.sql` nên `Connection` là kiểu có thể truy cập.
- `import module java.sql;` giúp viết `Connection` thay cho `java.sql.Connection`.

Có thể bỏ `import module java.sql;` nhưng vẫn giữ `requires java.sql;`, rồi dùng `import java.sql.Connection;` hoặc `java.sql.Connection`. Điều đó chứng minh quan hệ đọc và cách đặt tên là hai vấn đề khác nhau.

### 3.1. Vì sao chỉ thêm `import module` sẽ bị lỗi?

Nếu sửa `module-info.java` thành:

```java
module com.example.app {
    // Thiếu requires java.sql;
}
```

mà giữ `import module java.sql;` trong `Main.java`, chương trình **không biên dịch hợp lệ**: module `com.example.app` không đọc `java.sql`. Ngay cả viết `java.sql.Connection` bằng tên đầy đủ cũng không vượt qua được quyền truy cập module.

**Cách sửa bình thường:** khai báo đúng `requires java.sql;` ở `module-info.java`, bảo đảm `java.sql` được phân giải và vẫn dùng import tùy cách tổ chức mã nguồn. Không chọn `--add-reads` như một cách lách cấu hình thông thường; đó chỉ là công cụ đặc biệt cho các tình huống tích hợp hoặc chuyển đổi có kiểm soát.

### 3.2. `java.base` là trường hợp nền tảng

Mọi named module (trừ bản thân `java.base`) có quan hệ đọc `java.base` ngầm định. Vì vậy có thể viết:

```java
import module java.base;

public class BaseExample {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        System.out.println(names);
    }
}
```

`List` ở đây là `java.util.List`. `import module java.base` không đòi một khai báo `requires java.base;` bổ sung trong module thông thường. Nó **không** đồng nghĩa import toàn bộ Java SE: `java.sql`, `java.desktop` và `java.xml` là những module riêng.

## 4. `requires transitive`: phụ thuộc được lan truyền cho bên sử dụng

Một module A thường chỉ khai báo `requires B;` khi chính A cần dùng B. Nếu API công khai của A **để lộ kiểu của B trong chữ ký**, A thường nên khai báo `requires transitive B;` để module đọc A cũng đọc được B.

Sơ đồ:

```text
module com.example.client
    requires com.example.api
              |
              v
module com.example.api
    requires transitive java.sql
              |
              v
module java.sql
    requires transitive java.logging
    requires transitive java.xml
```

Sau khi module graph được resolve, `com.example.client` đọc `com.example.api`, và còn đọc `java.sql`, `java.logging`, `java.xml` do các cạnh `requires transitive`.

**Ví dụ về hai file `module-info.java` của hai module khác nhau:**

```java
// com.example.api/module-info.java
module com.example.api {
    requires transitive java.sql;
    exports com.example.api;
}
```

```java
// com.example.client/module-info.java
module com.example.client {
    requires com.example.api;
}
```

Ở module client, dù không có `requires java.sql;` trực tiếp, Java đã xác lập tính đọc được của `java.sql` qua `com.example.api`. Do đó, một class trong client **có thể** viết `import module java.sql;`, hoặc `import module com.example.api;` để dùng các kiểu được export qua chuỗi transitive, nếu không có nhập nhằng tên.

Ngược lại, nếu `com.example.api` dùng `requires java.sql;` **không transitive**, client chỉ `requires com.example.api;` **không mặc nhiên đọc `java.sql`**. Trong trường hợp client thực sự cần dùng kiểu từ `java.sql`, cần đánh giá lại thiết kế API hoặc khai báo phụ thuộc trực tiếp ở client.

| Khai báo trong module A | Bản thân A đọc B? | Module C chỉ `requires A;` có tự đọc B? |
| --- | --- | --- |
| `requires B;` | Có | Không, nếu không có quan hệ đọc khác |
| `requires transitive B;` | Có | Có, do implied readability |
| `requires static B;` | Có tại thời điểm biên dịch; dependency có thể vắng mặt lúc chạy | Không có transitivity nếu không thêm modifier `transitive` |
| Không có `requires B;` | Không theo quan hệ trực tiếp, ngoại trừ quy tắc ngầm định/đường khác trong graph | Không do A |

**Lưu ý:** `requires static` là cơ chế phụ thuộc ở *compile time* nhưng tùy chọn ở *runtime*, không phải từ khóa import. Dù compiler chấp nhận nguồn, mã thực thi vẫn có thể gặp lỗi nếu thật sự gọi API khi module tùy chọn không hiện diện; phải kiểm tra đường chạy liên quan.

## 5. Vì sao `import module` có thể đưa cả kiểu của module khác vào phạm vi tên?

Một ví dụ đã ổn định từ Java 9 là module `java.sql`. Trong JDK 24, descriptor của nó có:

```java
// Trích lược quan hệ phụ thuộc, không phải toàn bộ module descriptor
module java.sql {
    requires transitive java.logging;
    requires transitive java.xml;
    requires transitive java.transaction.xa;
    exports java.sql;
    exports javax.sql;
}
```

Do đó, code khi **đã đọc được `java.sql`** có thể dùng một import để đưa tên kiểu của những package xuất từ các module trên vào phạm vi:

```java
import module java.sql;

public class SqlExample {
    public static void main(String[] args) {
        Connection connection = null; // từ java.sql
        Logger logger = Logger.getLogger(SqlExample.class.getName()); // java.util.logging
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance(); // javax.xml.parsers
        logger.info("connection=" + connection
                + ", xmlFactory=" + factory.getClass().getSimpleName());
    }
}
```

Ở đây `Logger` và `DocumentBuilderFactory` đến từ **module khác**, nhưng `java.sql` khai báo phụ thuộc transitive đến chúng. Đây là giá trị thực tế của module import: không phải liệt kê riêng tất cả package trong chuỗi API công khai.

**Nếu dùng code trong named module**, vẫn cần `requires java.sql;` (hoặc một đường đọc hợp lệ khác) ở descriptor. Nếu dùng ở classpath/unnamed module, các module hệ thống nằm trong tập root mặc định thường đã đọc được, bao gồm `java.sql`; với module không được resolve mặc định, phải cấu hình bổ sung bằng `--add-modules`.

## 6. `exports` và `opens`: đọc được chưa đủ để dùng được

Giả sử `com.example.library` có:

```java
module com.example.library {
    exports com.example.library.api;
    exports com.example.library.partner to com.example.client;
    opens com.example.library.internal;
}
```

Ngay cả khi client `requires com.example.library;` và viết `import module com.example.library;`:

| Package | Trong `com.example.client` | Trong một module bên ngoài không được chỉ định |
| --- | --- | --- |
| `com.example.library.api` | Được dùng các kiểu `public` | Được dùng các kiểu `public` nếu có quan hệ đọc |
| `com.example.library.partner` | Được dùng các kiểu `public` nếu đáp ứng readability | Không được dùng package đó chỉ bằng import |
| `com.example.library.internal` | Không được import như API thông thường chỉ vì `opens` | Không được import như API thông thường chỉ vì `opens` |

`exports` quyết định quyền truy cập API lúc biên dịch giữa các module; `opens` chủ yếu phục vụ reflective access ở runtime. Quyền access còn phụ thuộc vào `public` của lớp, phương thức và thành viên liên quan. Một `public class` trong package không được export vẫn không thể được sử dụng tự do từ module khác.

Đặc biệt, `requires transitive` **không biến package nội bộ thành package export**. Nó chỉ tăng các quan hệ đọc trong graph.

## 7. Named module, unnamed module và module tổng hợp `java.se`

| Bối cảnh | Điều cần biết trước khi import module |
| --- | --- |
| **Named module**: có `module-info.java` | Phải có đường đọc hợp lệ qua `requires`, transitive hoặc quy tắc JPMS khác; đối chiếu `exports` |
| **Unnamed module**: mã chạy bằng classpath | Không cần tự viết `module-info.java`; unnamed module đọc các module đã được resolve, nhưng không có nghĩa mọi module trên hệ thống đều được resolve mặc định |
| **`java.base`** | Luôn là module nền tảng mà các named module thường đọc ngầm định |
| **`java.se`** | Module tổng hợp (*aggregator*) có các `requires transitive` đến module Java SE, bao gồm `java.base` từ JDK 24; không phải root mặc định cho unnamed module |

Ví dụ `import module java.se;` có thể đưa các package công khai từ toàn bộ Java SE vào phạm vi tên. Tuy nhiên, khi biên dịch file thuộc unnamed module và muốn import `java.se`, cần bảo đảm nó thực sự được resolve, ví dụ khai báo `--add-modules java.se` trong cấu hình build. Đối với named module, khai báo `requires java.se;` là cách xác lập quan hệ đọc tương ứng.

Đừng nhầm `import module java.se` với `requires java.se;`: một câu rút gọn phần **import tên kiểu**, câu còn lại là **quan hệ phụ thuộc module**. Dùng import quá rộng cũng làm tăng khả năng trùng tên đơn giản, vì thế ở thư viện hoặc ứng dụng lớn thường nên import module/API cụ thể mà mã thực sự sử dụng.

## 8. Khi hai module xuất cùng tên kiểu: lỗi nhập nhằng import

Ví dụ `java.util.List` và `java.awt.List` đều là kiểu công khai. Khi import cả hai module:

```java
import module java.base;
import module java.desktop;

public class Ambiguous {
    List items; // Lỗi: List có thể là java.util.List hoặc java.awt.List
}
```

Nếu cả hai module đã readable đối với file nguồn, việc dùng tên ngắn `List` gây lỗi nhập nhằng. Giải pháp phù hợp:

```java
import module java.base;
import module java.desktop;
import java.util.List; // Single-type import xác định rõ tên List

public class Unambiguous {
    List<String> items = List.of("A", "B");
    java.awt.List legacyUiList; // Tên đầy đủ nếu thực sự cần kiểu AWT
}
```

Trong JDK 24, **type-import-on-demand** như `import java.util.*;` được quy định có độ ưu tiên trước module import tương ứng khi có tên trùng. Quy tắc này cũng được duy trì sau khi tính năng chuẩn hóa. Tuy vậy, khi phát triển API lâu dài, import kiểu cụ thể `import java.util.List;` hoặc viết tên đầy đủ thường rõ ràng hơn nếu có xung đột.

## 9. Thử đầy đủ trên JDK 24 và chạy lại trên JDK mới hơn

### 9.1. Thí nghiệm với named module

Tạo cấu trúc ví dụ trong một thư mục thực hành riêng:

```text
src/
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

Nội dung `module-info.java`:

```java
module com.example.app {
    requires java.sql;
}
```

Nội dung `Main.java`:

```java
package com.example.app;

import module java.sql;

public class Main {
    public static void main(String[] args) {
        Connection connection = null;
        Logger logger = Logger.getLogger(Main.class.getName());
        logger.info("connection = " + connection);
    }
}
```

**Biên dịch và chạy bằng đúng JDK 24:**

```bash
java --version
javac --enable-preview --release 24 --module-source-path src -d out -m com.example.app
java --enable-preview --module-path out -m com.example.app/com.example.app.Main
```

`--enable-preview` và `--release 24` được dùng cùng nhau vì `import module` **vẫn là preview tại JDK 24**. Nếu cố biên dịch mã chứa tính năng preview của 24 bằng một JDK khác với `--release 24`, các giới hạn của javac đối với preview sẽ chặn cách dùng đó; dùng JDK 24 để thực hành phần này.

**Chứng minh sự khác nhau:** xóa tạm dòng `requires java.sql;` trong descriptor rồi biên dịch lại và quan sát lỗi; khôi phục `requires` và biên dịch lại. Sau đó thử bỏ riêng `import module java.sql;` nhưng thêm `import java.sql.Connection;` và `import java.util.logging.Logger;` để thấy cách import tên có thể thay đổi còn cấu hình đọc module vẫn đúng.

### 9.2. Biên dịch cùng ý tưởng từ JDK 25 trở lên

Từ **JDK 25**, JEP 511 đã chuẩn hóa module import, nên với JDK 25 có thể dùng:

```bash
javac --release 25 --module-source-path src -d out -m com.example.app
java --module-path out -m com.example.app/com.example.app.Main
```

Nếu đang chạy **JDK 26/27 hoặc mới hơn**, dùng `--release` phù hợp mục tiêu tương thích thực sự và JDK compiler hỗ trợ. Không dùng cờ `--enable-preview` để “bật” một tính năng đã chuẩn hóa; chỉ dùng cờ đó nếu mã đồng thời có một **tính năng khác** vẫn là preview trên đúng JDK đang biên dịch.

**Nâng cấp có kiểm soát:** kiểm tra phiên bản Java của compiler, runtime, IDE, Maven/Gradle toolchain, test JVM và module path. Chạy kiểm thử trên bản JDK đích vì compile pass không thay thế được kiểm thử startup, service loading, reflective access hoặc tương tác với framework.

## 10. Chẩn đoán lỗi module một cách có hệ thống

| Thông báo hoặc triệu chứng | Câu hỏi cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| `module M is not read` hoặc compiler báo package/module không visible | Module hiện tại có đọc `M` sau resolution không? | Kiểm tra `module-info.java` và đường `requires`/transitive |
| `module not found: M` | Module nằm trên module path hoặc có trong runtime image không? | Kiểm tra runtime, dependency build và `--module-path` |
| `package ... is not visible` | Module đã đọc được nhưng package có được `exports` phù hợp không? | Chỉ dùng API được export; tránh dựa vào package nội bộ |
| `reference to List is ambiguous` | Có nhập nhiều module chứa kiểu cùng simple name không? | Chọn single-type import hoặc tên đầy đủ |
| Không dùng được `import module` trên JDK 24 | Đã bật preview cho đúng compiler/runtime JDK 24 chưa? | Dùng `--enable-preview --release 24` khi biên dịch bằng JDK 24 |
| Không dùng được `import module java.se;` ở classpath | Module `java.se` có được resolve như root không? | Khai báo `--add-modules java.se` khi cần trong cấu hình tương ứng |

Một số lệnh kiểm tra hữu ích:

```bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
jdeps --module-path out --module com.example.app
```

`java --describe-module java.sql` giúp xem `requires transitive` và `exports` thực tế của JDK đang chạy. `jdeps` hỗ trợ phân tích dependency của ứng dụng đã biên dịch; với ví dụ nhỏ có thể chưa cần dùng. Những công cụ này phục vụ chẩn đoán nhưng không tự thay đổi descriptor.

## 11. Bài thực hành và câu hỏi kiểm tra

1. **Dự đoán kết quả:** trong module có `requires java.sql;`, viết `import module java.sql;` rồi dùng `Connection`, `Logger`, `DocumentBuilderFactory`. Giải thích mỗi tên kiểu đến từ module nào.
2. **Thử lỗi có chủ đích:** bỏ `requires java.sql;` của named module, giữ nguyên import. Chỉ ra phần nào trong ba tầng resolution/readability/import thất bại.
3. **So sánh module graph:** client `requires api;` và api `requires sql;` khác thế nào với api `requires transitive sql;`? Khi nào client cần thêm `requires sql;`?
4. **Kiểm tra đóng gói:** một package chỉ `opens` cho framework có được module import đưa các kiểu vào phạm vi dùng bình thường không? Vì sao?
5. **Nâng cấp:** xác định JEP 494 so với JEP 511 và viết lại lệnh build khi chuyển từ JDK 24 sang JDK 25+.
6. **Tính đọc được:** tại sao `import module java.base;` trong named module không đòi khai báo `requires java.base;` tường minh, trong khi `java.sql` thông thường có?
7. **Trùng tên:** trình bày hai cách giải quyết `java.util.List` và `java.awt.List` khi dùng cùng module imports.

Có thể tự đánh giá đã nắm chắc bài nếu giải thích được câu: **`requires` quyết định module nào đọc được; `exports` quyết định package nào có thể dùng; `import module` quyết định những kiểu hợp lệ nào được gọi bằng tên ngắn trong một file Java.**

## 12. Nguồn chính thức để xác minh hiện trạng

Các đường dẫn dưới đây phân biệt đặc tả **JDK 24** với tình trạng chuẩn hóa ở các JDK mới hơn, tránh áp dụng hướng dẫn preview đã lỗi thời:

- [Oracle JDK 24 — Module Import Declarations (Second Preview), JLS §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): quy tắc module phải readable, imports từ exports và phụ thuộc transitive, cũng như nhập nhằng tên.
- [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): ví dụ `java.base`, `java.sql`, `java.se` và cờ preview.
- [Oracle JDK 24 API — module java.sql](https://docs.oracle.com/en/java/javase/24/docs/api/java.sql/module-summary.html): kiểm chứng trực tiếp `requires transitive java.logging`, `java.xml`, `java.transaction.xa`.
- [Oracle JDK 24 API — module java.se](https://docs.oracle.com/en/java/javase/24/docs/api/java.se/module-summary.html): các module được `requires transitive` bởi `java.se`.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): trạng thái tại JDK 24.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) và [Oracle JDK 25 — Java Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): trở thành tính năng chuẩn từ JDK 25.
- [Oracle JDK 26 — Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html): cách dùng hiện hành không cần preview.
- [Dev.java — Implied Readability with requires transitive](https://dev.java/learn/organizing/modules/implied-readability/): giải thích quan hệ đọc module trong JPMS.

**Ghi nhớ khi áp dụng trên dự án:** xem `module-info.java` và module graph trước; sau đó kiểm tra `exports`; cuối cùng mới tối ưu số dòng import. Việc giảm import là lợi ích về khả năng đọc mã, không làm mất đi tính đóng gói và các ràng buộc module của Java.
