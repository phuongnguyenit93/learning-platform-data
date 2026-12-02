# Bài toán nhiều package được export từ cùng module

> **Chương:** Import module — **JAVA_VERSION_JAVA23**. Bài học giải thích vì sao **một module có thể export nhiều package**, cách câu lệnh `import module M;` đưa các kiểu public từ nhiều package vào phạm vi tra cứu, và đặc biệt là bài toán **trùng tên kiểu ngay trong cùng một module**. Ta sẽ dùng ví dụ thực tế từ `java.base`, `java.desktop` và Java Platform Module System (JPMS), đồng thời phân biệt trạng thái **preview ở Java 23** với **API/cú pháp đã final từ Java 25**.

**Cập nhật tháng 11/2026:** Module Import Declarations lần đầu xuất hiện ở **JDK 23 (JEP 476, preview)**, được preview lần hai ở **JDK 24 (JEP 494)** và **trở thành tính năng ngôn ngữ chính thức trong JDK 25 (JEP 511)**; cú pháp tiếp tục được mô tả trong **Java Language Specification của JDK 27, `7.5.5**. Khi phát triển ứng dụng mới trên JDK 25–27, **không cần `--enable-preview`** cho `import module`. Nếu cần hỗ trợ chạy/biên dịch trên JDK 21/23/24 mà không dùng preview, hãy dùng **import từng kiểu hoặc từng package**, chứ không sao chép nguyên hướng dẫn preview cũ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **module**, **package** và **public top-level type**.
2. Hiểu `exports p;`, `exports p to client;`, `opens p;` và `requires m;` giữ các vai trò khác nhau.
3. Giải thích vì sao `import module java.base;` giúp dùng `List`, `Path`, `Function`, `Collectors`, `Duration` từ **nhiều package được export bởi cùng module**.
4. Biết `import module` là một **import-on-demand tại compile time**, không phải lệnh load toàn bộ lớp vào bộ nhớ.
5. Phân biệt `import module java.desktop;` với các import từng package kiểu `import java.awt.*;`.
6. Phát hiện **hai public type cùng simple name từ hai package được export bởi chính một module**: `javax.swing.text.Element` và `javax.swing.text.html.parser.Element` thuộc `java.desktop`.
7. Sửa lỗi **ambiguous reference** bằng `single-type-import` hoặc **tên fully qualified**.
8. Phân biệt xung đột **nội bộ một module** với xung đột do **import nhiều module**, ví dụ `java.awt.List` và `java.util.List`.
9. Giải thích **exports có điều kiện**, **module readability** và **requires transitive** giới hạn chính xác những kiểu được import.
10. Biết `import module` **không thay thế `requires`** trong `module-info.java` của named module.
11. Xác minh các module/exports qua `java --describe-module` và biên dịch ví dụ tích cực/tiêu cực trên JDK phù hợp.
12. Nhận biết preview class file của JDK 23 không phải artifact tương thích chéo JDK lâu dài.
13. Thiết kế mã có imports rõ ràng để tránh xung đột khi nâng JDK hoặc dependency.
14. Đặt kiểm thử phù hợp cho named module, classpath application và custom runtime image.

**Yêu cầu:** Biết Java imports, package và `javac` cơ bản; có **JDK 25+** để chạy các ví dụ **`import module` không preview**. Các đoạn `module-info.java` bổ sung dành cho bài tập JPMS. Không cần GUI, thư viện ngoài hay network service.

## 2. Vì sao một module thường export nhiều package?

Từ Java 9, JPMS cho phép một module **đóng gói nhiều package có trách nhiệm liên quan** thành một thành phần triển khai.

Ví dụ, module `java.base` cung cấp nền tảng Java và export nhiều package:

| Package được `java.base` export | Ví dụ public top-level types | Chức năng |
|---|---|---|
| `java.util` | `List`, `Map`, `TreeMap` | Collections |
| `java.util.function` | `Function`, `Predicate` | Functional interfaces |
| `java.util.stream` | `Stream`, `Collectors` | Stream processing |
| `java.nio.file` | `Path`, `Files` | File paths và I/O |
| `java.time` | `Duration`, `LocalDate` | Thời gian |
| `java.math` | `BigDecimal`, `BigInteger` | Số học |
| `java.net` | `URI`, `HttpURLConnection` | Mạng cơ bản |

Các tên trên là **ví dụ**; `java.base` export nhiều package khác nữa. Không có nghĩa **mọi** package trong một module đều là API công khai: module có thể chứa package **không export**.

~~~mermaid
flowchart TD
    A["Module java.base"] --> B["exports java.util"]
    A --> C["exports java.util.function"]
    A --> D["exports java.util.stream"]
    A --> E["exports java.nio.file"]
    A --> F["exports java.time"]
    B --> G["List / Map"]
    C --> H["Function"]
    D --> I["Stream / Collectors"]
    E --> J["Path"]
    F --> K["Duration"]
    L["import module java.base;"] --> M["Tra cứu public top-level types<br/>từ các package được export"]
    M --> B
    M --> C
    M --> D
    M --> E
    M --> F
~~~

**Cốt lõi:** Một module **không phải** một package. Vì thế một dòng `import java.util.*;` **không** import `java.util.stream.Collectors` hay `java.util.function.Function`. Module import được thiết kế để xử lý chính bài toán nhiều package như vậy.

## 3. Import từng type, từng package và cả module

Ba cách được dùng để viết source Java:

### 3.1. Single-type imports — rõ ràng nhất

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.nio.file.Path;
import java.time.Duration;
~~~

Ưu điểm là reviewer thấy ngay các kiểu dùng. Nhược điểm là file dùng nhiều phần của cùng module cần nhiều dòng.

### 3.2. Type-import-on-demand — phạm vi một package

~~~java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
import java.nio.file.*;
import java.time.*;
~~~

Dấu `*` trong `import java.util.*;` **không bao gồm subpackage** `java.util.stream`; mỗi package cần import riêng. Dùng nhiều wildcard imports cũng có thể dẫn đến trùng simple name.

### 3.3. Single-module-import — phạm vi nhiều package export

~~~java
import module java.base;
~~~

Từ **JDK 25**, câu lệnh này là cú pháp **final**. Nó làm những public top-level types thuộc các package được `java.base` export trở thành ứng viên tra cứu tên **khi cần**, giúp code dùng `List`, `Function`, `Collectors`, `Path` và `Duration` không phải khai báo từng package.

| Cú pháp | Phạm vi | Điều không tự động làm |
|---|---|---|
| `import java.util.List;` | Một type cụ thể | Không import mọi type trong `java.util` |
| `import java.util.*;` | Các accessible types trong một package | Không lấy `java.util.stream.*` |
| `import module java.base;` | Public top-level types từ các exported packages của module (và một số exports từ transitive readable modules) | **Không** mở package nội bộ, thêm static imports hay tạo dependency `requires` |
| `import static java.lang.Math.max;` | Một static member | Không thay module import |

**Không có `import module java.base.*;`.** Cú pháp đúng chỉ là `import module <module-name>;`.

### 3.4. “Import-on-demand” không có nghĩa load eager

Câu lệnh import được compiler dùng để giải **simple name → canonical type name**. Nó không bắt JVM tạo instance `List`, khởi tạo tất cả classes trong module hay cấp phát bộ nhớ cho toàn bộ module lúc startup.

- Import **không** tạo phụ thuộc runtime mới chỉ vì file có dòng import.
- Những class thực sự được tham chiếu và code sử dụng vẫn chịu quy tắc **module readability, package exports và runtime resolution**.
- Nếu một type chưa bao giờ được tham chiếu, không có lý do coi nó được tải chỉ vì `import module`.

## 4. Lịch sử JDK 23 → 27: đừng dạy preview như API hiện hành

| JDK | Trạng thái Module Import Declarations | Cách dùng đúng |
|---|---|---|
| **21–22** | Chưa có cú pháp `import module` | Dùng `import p.Type;` hoặc `import p.*;` |
| **23** | **Preview lần đầu — JEP 476** | Chỉ thử với compiler/runtime **JDK 23** và `--enable-preview` |
| **24** | **Second Preview — JEP 494** | Chỉ thử với compiler/runtime **JDK 24** và `--enable-preview` |
| **25** | **Final — JEP 511** | `javac Example.java`, không cần preview |
| **26–27** | Tính năng **chuẩn, còn được hỗ trợ** | Dùng như một Java language feature bình thường |

JDK 24 đã có một số cải tiến/điều chỉnh so với preview Java 23, trong đó có quy tắc import transitive dependencies và mức ưu tiên khi kết hợp module imports với các loại imports khác. **Không suy luận rằng mọi trường hợp biên của JEP 476 giống hoàn toàn JLS JDK 27.**

Ví dụ trong bài chủ yếu nhắm **JDK 25–27**, không tái tạo API preview lỗi thời. Các lệnh preview lịch sử chỉ được nêu để hiểu source Java 23 cũ và kế hoạch nâng cấp.

## 5. Ví dụ 1: một import dùng nhiều package của java.base

Tạo file **`MultiPackageBase.java`** trên JDK 25+:

~~~java
import module java.base;

public class MultiPackageBase {

    public static void main(String[] args) {
        List<String> words = List.of("apple", "mango", "pear");

        Function<String, String> firstLetter =
                word -> word.substring(0, 1);

        Map<String, Long> counts = words.stream()
                .collect(Collectors.groupingBy(
                        firstLetter,
                        TreeMap::new,
                        Collectors.counting()));

        Path report = Path.of("reports", "summary.txt");
        Duration ttl = Duration.ofMinutes(5);

        System.out.println("counts=" + counts);
        System.out.println("report=" + report.getFileName());
        System.out.println("ttl=" + ttl);
    }
}
~~~

### Những kiểu đến từ đâu?

| Simple name | Fully qualified type | Package |
|---|---|---|
| `List` | `java.util.List` | `java.util` |
| `Map` | `java.util.Map` | `java.util` |
| `TreeMap` | `java.util.TreeMap` | `java.util` |
| `Function` | `java.util.function.Function` | `java.util.function` |
| `Collectors` | `java.util.stream.Collectors` | `java.util.stream` |
| `Path` | `java.nio.file.Path` | `java.nio.file` |
| `Duration` | `java.time.Duration` | `java.time` |

Tất cả các package đó đều được **`java.base` export**.

### Biên dịch và chạy

~~~shell
java --version
javac --version

# Trên JDK 25+:
javac --release 25 -encoding UTF-8 MultiPackageBase.java
java MultiPackageBase
~~~

Kết quả dự kiến:

~~~text
counts={a=1, m=1, p=1}
report=summary.txt
ttl=PT5M
~~~

`TreeMap` giữ các key theo thứ tự tự nhiên nên chuỗi `counts` xác định đối với dataset này. `report.getFileName()` tránh phụ thuộc separator `/` hoặc `\` giữa các hệ điều hành.

**Không cần `--enable-preview`.** Nếu compiler là JDK 25/26/27 có hỗ trợ release 25, `--release 25` hợp lệ. Nếu môi trường cần dùng cú pháp này nhưng target **Java 23 stable**, đó là yêu cầu mâu thuẫn: `import module` ở Java 23 vẫn là **preview**, không được đưa vào bộ source target 23 ổn định.

### Điều gì nếu chỉ dùng import java.util.*;?

~~~java
import java.util.*;

// Function, Collectors, Path, Duration không được đưa vào phạm vi
// chỉ bằng import java.util.*;
~~~

Với cùng chương trình, compiler sẽ không tìm thấy những simple names ngoài `java.util` nếu chưa có imports thích hợp. Đây là lý do module imports hữu ích khi module **export nhiều package liên quan**.

## 6. Một module cũng có thể export hai type trùng tên

Bài toán chính không chỉ là tiết kiệm số dòng `import`. Khi module export nhiều package, **hai package khác nhau có thể chứa các public top-level types trùng simple name**.

Ví dụ trong cùng module **`java.desktop`**:

| Fully qualified name | Package | Loại |
|---|---|---|
| `javax.swing.text.Element` | `javax.swing.text` | `public interface` |
| `javax.swing.text.html.parser.Element` | `javax.swing.text.html.parser` | `public class` |

**Cả hai package đều được `java.desktop` export.** Vì vậy, chỉ một câu lệnh:

~~~java
import module java.desktop;
~~~

cũng đủ đưa **hai ứng viên tên `Element`** vào phạm vi on-demand. Nếu source dùng tên đơn `Element` mà không có khai báo/import ưu tiên cao hơn, compiler không thể tự đoán kiểu nào được muốn dùng.

Điều này được **Java Language Specification `7.5.5 (Example 7.5.5-3)** nêu rõ, không phải suy đoán từ cách IDE gợi ý imports.

~~~mermaid
flowchart TD
    M["Module java.desktop"] --> P["exports javax.swing.text"]
    M --> Q["exports javax.swing.text.html.parser"]
    P --> A["interface Element"]
    Q --> B["class Element"]
    I["import module java.desktop;"] --> C["Tên đơn Element"]
    A --> C
    B --> C
    C --> E["Ambiguous reference nếu dùng Element<br/>mà không làm rõ"]
~~~

### Chỉ khi dùng tên mới phát sinh xung đột

Chỉ viết `import module java.desktop;` **không tự động là lỗi**, vì cơ chế này import các kiểu **on demand**. Compiler báo ambiguous khi gặp một lần **tham chiếu tới simple name `Element`** mà không có quy tắc ưu tiên xác định một type duy nhất.

Đây là lý do không nên diễn giải “module có trùng tên ⇒ module không import được”. Module vẫn import được; chỉ những tên mơ hồ **được dùng** mới cần xử lý.

## 7. Ví dụ 2 (negative test): trùng Element từ cùng java.desktop

Tạo file **`ElementAmbiguous.java`**:

~~~java
import module java.desktop;

public class ElementAmbiguous {

    static Element identity(Element value) {
        return value;
    }
}
~~~

Biên dịch trên **JDK 25+**:

~~~shell
javac --release 25 ElementAmbiguous.java
~~~

**Dự kiến:** compiler từ chối với lỗi dạng:

~~~text
error: reference to Element is ambiguous
  both interface javax.swing.text.Element
  and class javax.swing.text.html.parser.Element match
~~~

Đây là **minh họa nội dung thông báo**, không phải output đã chạy trong bài; đường dẫn, thứ tự và cách diễn đạt phụ thuộc phiên bản compiler.

### Vì sao phép thử này quan trọng?

1. Không có `import module java.base;` hay module import thứ hai.
2. **Chỉ `java.desktop`** export hai package có một public type tên `Element`.
3. Cả hai đều là ứng viên import-on-demand.
4. Một method có tham số `Element` không có đủ thông tin để chọn giữa hai canonical types.
5. Dù JVM runtime có đủ cả hai classes, **lỗi xảy ra ở compile time** khi giải tên.

**Không dùng `--enable-preview` để “sửa” lỗi ambiguous** trên JDK 25+: tính năng đã final, lỗi đến từ **name resolution**, không phải thiếu feature gate.

## 8. Sửa xung đột bằng một single-type-import

Cách rõ ràng nhất khi phần lớn code dùng Swing text `Element` là khai báo import cụ thể:

~~~java
import module java.desktop;
import javax.swing.text.Element;
~~~

Một **single-type-import** như `import javax.swing.text.Element;` có **mức ưu tiên cao hơn** module-import-on-demand đối với simple name `Element` trong cùng compilation unit. Khi đó:

- `Element` nghĩa là **`javax.swing.text.Element`**.
- Nếu cũng cần parser element, viết **`javax.swing.text.html.parser.Element`** ở nơi dùng.
- Không khai báo cả hai bằng **hai single-type imports cùng simple name**, vì điều đó gây lỗi trùng simple import.

### Ví dụ 3: chương trình hoàn chỉnh sử dụng nhiều package của một module

Tạo file **`DesktopPackages.java`**:

~~~java
import module java.desktop;

// Chỉ rõ Element mặc định cho code của file này:
import javax.swing.text.Element;

public class DesktopPackages {

    public static void main(String[] args) {
        // java.awt.Color:
        Color color = Color.BLUE;

        // java.awt.event.KeyEvent:
        int enterCode = KeyEvent.VK_ENTER;

        // javax.swing.text.Element (single-type-import):
        Element textElement = null;

        // Cũng trong java.desktop, nhưng package khác:
        javax.swing.text.html.parser.Element parserElement = null;

        // Không mở cửa sổ GUI, có thể chạy headless.
        System.out.println("blue=" + color.getBlue());
        System.out.println("enter=" + enterCode);
        System.out.println("bothNull="
                + (textElement == null && parserElement == null));
    }
}
~~~

Biên dịch/chạy trên **JDK 25+** có module `java.desktop`:

~~~shell
javac --release 25 DesktopPackages.java
java DesktopPackages
~~~

Kết quả mong đợi:

~~~text
blue=255
enter=10
bothNull=true
~~~

### Bốn package/type khác nhau trong một chương trình

| Lời gọi | Package | Đến từ |
|---|---|---|
| `Color.BLUE` | `java.awt` | `import module java.desktop` |
| `KeyEvent.VK_ENTER` | `java.awt.event` | `import module java.desktop` |
| `Element textElement` | `javax.swing.text` | `import javax.swing.text.Element` ưu tiên |
| `javax.swing.text.html.parser.Element` | `javax.swing.text.html.parser` | Tên đầy đủ; không cần import |

Chương trình không tạo GUI, không kết nối mạng, không đọc dữ liệu ngoài và không cần JavaFX. **Nó minh họa đầy đủ bài toán nhiều exported packages từ cùng module**, bao gồm cách giải một tên trùng ngay trong module đó.

## 9. Ba chiến lược xử lý name collision

### 9.1. Single-type-import cụ thể — lựa chọn thường nên ưu tiên

~~~java
import module java.desktop;
import javax.swing.text.Element;

// Element → javax.swing.text.Element
~~~

Đây là cách tốt nhất nếu file dùng **một kiểu Element chủ yếu**, vì rất rõ ý nghĩa.

### 9.2. Dùng fully qualified name ở điểm cần thiết

~~~java
import module java.desktop;

// Hai type đều hiện diện không gây lỗi khi viết tên đầy đủ:
class ElementPair {
    javax.swing.text.Element text;
    javax.swing.text.html.parser.Element parser;
}
~~~

Ưu điểm: code thể hiện chính xác canonical type và không lệ thuộc vào luật ưu tiên imports. Nhược điểm: tên dài làm code nặng nếu dùng thường xuyên.

### 9.3. Import on demand một package cụ thể để ưu tiên

~~~java
import module java.desktop;
import javax.swing.text.*;

// Theo JLS hiện hành, type-import-on-demand từ package cụ thể
// có thể shadow ứng viên cùng tên do module-import-on-demand.
class SelectedByPackage {
    Element textElement;
}
~~~

Cách này **có thể** giải ambiguous theo luật shadowing JLS JDK 25–27, nhưng với API lớn nó vẫn mở rộng phạm vi tên. **Ưu tiên explicit single-type-import** trong code production hoặc chỗ dễ trùng tên.

### Không có alias import cho Java types

Java không hỗ trợ cú pháp như:

~~~java
// CÚ PHÁP KHÔNG HỢP LỆ TRONG JAVA:
import javax.swing.text.Element as TextElement;
~~~

Nếu cần hai types trùng tên trong cùng một file, chọn **một single import** và viết **fully qualified name** cho kiểu còn lại, hoặc viết FQN cho cả hai.

## 10. Trùng tên giữa hai module là trường hợp khác

Ngoài hai `Element` từ **một module**, còn có ví dụ kinh điển khi import **hai module**:

~~~java
import module java.base;    // java.util.List
import module java.desktop; // java.awt.List
~~~

Hai canonical types có tên đơn giống nhau:

| Simple name | Fully qualified name | Module |
|---|---|---|
| `List` | `java.util.List` | `java.base` |
| `List` | `java.awt.List` | `java.desktop` |

### Ví dụ âm (không biên dịch)

Tệp **`TwoModulesAmbiguous.java`**:

~~~java
import module java.base;
import module java.desktop;

public class TwoModulesAmbiguous {
    static List value() {
        return null;
    }
}
~~~

Từ `List` là ambiguous theo JLS `7.5.5`. Không thể sửa bằng cách **đổi thứ tự hai dòng `import module`**: import order không phải một cơ chế ưu tiên đáng tin cậy.

### Sửa có chủ đích

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class TwoModulesResolved {
    static List<String> names() {
        return List.of("a", "b");
    }

    static java.awt.List awtListTypeOnly() {
        return null;
    }
}
~~~

Đoạn trên là một Java source hoàn chỉnh khi lưu tên file **`TwoModulesResolved.java`**. Nó không tạo AWT widgets khi chạy; kiểu `java.awt.List` chỉ xuất hiện ở return type. Dùng `import java.util.List;` nhằm làm rõ kiểu generic `List<String>`, còn AWT `List` được viết fully qualified.

**Tình huống trung tâm bài này vẫn là một module `java.desktop`**: không nhất thiết phải import hai modules mới gặp trùng simple name.

## 11. Lưu ý xung đột còn xuất hiện khi nâng JDK

Khi nâng JDK, một module có thể export thêm package hoặc thêm **public top-level type mới** vào package đã export. Vì `import module M;` cung cấp on-demand **nhiều kiểu hơn** so với một vài single imports cụ thể, source có thể **trở nên ambiguous** khi dùng một simple name từng có một nghĩa duy nhất.

Ví dụ trên các JDK hiện hành, khi import cả `java.base` và `java.desktop`, ngoài `List` còn có tên `Label`:

- `java.awt.Label` thuộc `java.desktop`.
- `java.lang.classfile.Label` thuộc `java.base` (Class-File API đã final từ JDK 24).

Nếu code dùng `Label` mà không có single-type-import ưu tiên, compiler có thể báo ambiguous.

**Không coi JDK upgrade là nguyên nhân mọi lỗi imports.** Khi có lỗi, đọc **cả hai canonical types** do compiler liệt kê và kiểm API/module mới; không đổ lỗi vào thứ tự source files hoặc packaging khi vấn đề là name resolution.

### Khuyến nghị style cho dự án lâu dài

- Dùng `import module` khi code đọc/viết thử nghiệm hoặc một module có API thống nhất nhiều package, và imports dễ rà.
- Với codebase lớn, ưu tiên **single-type-imports** cho những tên có thể trùng như `List`, `Date`, `Element`, `Label`.
- Nếu type dùng hiếm, dùng **fully qualified name** ngay tại chỗ.
- Không bật thêm `import module java.se;` rộng khắp chỉ để bỏ vài dòng import; phạm vi tên lớn có thể tạo nhiều xung đột hơn.
- Khi nâng JDK, luôn **biên dịch lại source**; binary tương thích không đảm bảo source vẫn giải tên y hệt khi bộ API exports thay đổi.

## 12. exports, opens và requires quyết định đúng tập kiểu được import

`import module M;` không đồng nghĩa “mọi class trong module M đều dùng được”. Phạm vi import phụ thuộc **package exports**, khả năng **read** module và **accessibility** của từng type.

### Export công khai và export có điều kiện

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.spi to com.example.partner;
}
~~~

- `api`: các public top-level types trong package được export công khai; consumer vẫn phải **đọc được** module.
- `spi`: chỉ được export cho named module `com.example.partner`.
- `com.example.catalog.internal`: nếu tồn tại nhưng không được export, các public class bên trong **không tự trở thành API public của module**.
- Classpath application/unnamed module **không tự nhận** exports dành riêng cho `com.example.partner`.

### opens không phải exports

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    opens com.example.catalog.internal to some.framework;
}
~~~

`opens` phục vụ **reflective access** theo quy tắc JPMS, không cho phép source tùy ý gọi types của package internal như thể module đã export nó.

### requires khác import module

| Cú pháp | Đặt ở đâu? | Tác dụng |
|---|---|---|
| `requires com.example.catalog;` | `module-info.java` của consumer | Thiết lập **module readability** |
| `requires transitive M;` | `module-info.java` | Truyền readability tới các module đọc consumer |
| `exports p;` | `module-info.java` của library | Public API package |
| `exports p to X;` | `module-info.java` | API chỉ cho named module X |
| `opens p;` | `module-info.java` | Reflective access, không thay compile-time exports |
| `import module M;` | Java source | **Import-on-demand names** từ accessible exported packages |

**Trong named module**, nếu module được nêu ở `import module M;` không readable thì compiler báo **compile-time error**. Không có cơ chế “thấy import thì tự thêm `requires`”. Đây là quy tắc rõ ràng trong JLS `7.5.5`.

## 13. requires transitive: có thể import exports của module liên quan

Tập kiểu do `import module M;` cung cấp còn bao gồm public top-level types từ exported packages của các module **được current module đọc do đọc M**, theo các quan hệ như `requires transitive`.

Ví dụ chính thức của Oracle:

~~~java
import module java.sql;
~~~

Nó không chỉ đưa public types từ `java.sql` mà còn có thể đưa types từ exported packages của các module đọc transitively, như **`java.logging`** và **`java.xml`**, theo descriptor hiện hành. **Đó là tên module**, không phải hai tên package.

### Mô hình từ Java Language Specification

Các khai báo dưới đây là **pseudocode module descriptors**, không phải một tệp Java đầy đủ:

~~~java
// M0/module-info.java:
module M0 {
    requires M1;
}

// M1/module-info.java:
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}

// M4/module-info.java:
module M4 {
    exports p10;
}

// M5/module-info.java:
module M5 {
    exports p11;
}
~~~

Với một source thuộc M0:

~~~java
package q;
import module M1;
class C {
}
~~~

Compiler đưa các public top-level types vào phạm vi on-demand theo bảng:

| Package | Có được module import vào M0? | Vì sao |
|---|---|---|
| `p1` | Có | M1 export công khai |
| `p2` | Có | M1 export có điều kiện cho chính M0 |
| `p3` | Không | Chỉ export tới M3 |
| `p10` | Có | M1 `requires transitive M4`, M4 export p10 |
| `p11` | Không | M1 chỉ `requires M5` không transitive |

Sơ đồ là nội dung dựa theo **Example 7.5.5-1 JLS JDK 27**. Muốn compile thực tế cần tạo **đủ source/module descriptors/types** cho mỗi module và package.

**Điểm cần nhớ:** `requires transitive` mở rộng **readability**, còn `import module` quyết định **những names nào được đưa vào phạm vi source**. Dù một module có thể đọc một dependency, chưa có nghĩa mọi source file của module đó tự import tất cả simple names từ dependency.

## 14. Bài lab tự tạo: hai package export Result trong cùng module

Thay vì chỉ dựa vào `java.desktop`, ta tự tạo hai named modules:

1. `com.example.analytics` export packages `ingest` và `report`.
2. `com.example.client` đọc module analytics và sử dụng **hai kiểu `Result` khác package**.

### Cây thư mục

~~~text
module-import-lab/
└── src/
    ├── com.example.analytics/
    │   ├── module-info.java
    │   └── com/example/analytics/
    │       ├── ingest/Result.java
    │       └── report/Result.java
    └── com.example.client/
        ├── module-info.java
        └── com/example/client/Main.java
~~~

### Module thư viện

File `src/com.example.analytics/module-info.java`:

~~~java
module com.example.analytics {
    exports com.example.analytics.ingest;
    exports com.example.analytics.report;
}
~~~

File `src/com.example.analytics/com/example/analytics/ingest/Result.java`:

~~~java
package com.example.analytics.ingest;

public record Result(String source) {
}
~~~

File `src/com.example.analytics/com/example/analytics/report/Result.java`:

~~~java
package com.example.analytics.report;

public record Result(int total) {
}
~~~

Hai tên canonical **khác nhau**, do đó hoàn toàn hợp lệ:

~~~text
com.example.analytics.ingest.Result
com.example.analytics.report.Result
~~~

Không có quy tắc nào cấm **hai package khác nhau** trong cùng module có public top-level type cùng simple name `Result`.

### Module client

File `src/com.example.client/module-info.java`:

~~~java
module com.example.client {
    requires com.example.analytics;
}
~~~

File `src/com.example.client/com/example/client/Main.java`:

~~~java
package com.example.client;

import module com.example.analytics;

// Chọn Result của package ingest làm simple name.
import com.example.analytics.ingest.Result;

public final class Main {
    public static void main(String[] args) {
        Result input = new Result("csv");

        com.example.analytics.report.Result report =
                new com.example.analytics.report.Result(42);

        System.out.println("source=" + input.source());
        System.out.println("total=" + report.total());
    }
}
~~~

- `requires com.example.analytics;` thiết lập **readability**.
- `import module com.example.analytics;` đưa hai packages được export vào phạm vi import-on-demand.
- `import com.example.analytics.ingest.Result;` chọn nghĩa cụ thể của simple name `Result`.
- `com.example.analytics.report.Result` được viết đầy đủ ở nơi cần kiểu còn lại.

### Biên dịch và chạy bằng JDK 25+

Từ thư mục `module-import-lab/`, Bash/Linux/macOS:

~~~bash
javac --release 25 --module-source-path src \
  -d mods \
  -m com.example.analytics,com.example.client

java --module-path mods \
  --module com.example.client/com.example.client.Main
~~~

PowerShell dùng một dòng cho mỗi lệnh:

~~~powershell
javac --release 25 --module-source-path src -d mods -m com.example.analytics,com.example.client
java --module-path mods --module com.example.client/com.example.client.Main
~~~

Kết quả dự kiến:

~~~text
source=csv
total=42
~~~

Đây là cách chạy **exploded modules** từ thư mục output; bài không cần đóng JAR riêng. Có thể packaging thành modular JAR khi làm dự án thật, nhưng phải kiểm lại module path và dependencies trong artifact cuối.

### Negative test: xóa một dòng import

Chỉ xóa dòng sau khỏi `Main.java`:

~~~java
import com.example.analytics.ingest.Result;
~~~

Giữ `import module com.example.analytics;` và `requires com.example.analytics;`. Dự kiến compiler báo **`Result is ambiguous`**, vì hai packages được **cùng module** export đều có type tên `Result`. Thêm lại single-type import sẽ giải quyết.

**Không xóa `exports com.example.analytics.report;` chỉ để tránh lỗi cho consumer** nếu API đó đã được library công bố. Với một thư viện mới do bạn thiết kế, đặt tên rõ hơn (`IngestResult`, `ReportResult`) thường làm API dễ dùng hơn.

## 15. Classpath và named module khác nhau ở đâu?

| Tiêu chí | Classpath / unnamed module | Named JPMS module |
|---|---|---|
| Có `module-info.java` | Không | Có |
| Khai báo `requires M;` | Không có cách viết trong source | Thường cần nếu M là dependency |
| `import module java.base;` | Dùng được JDK 25+ | Dùng được JDK 25+ |
| `import module java.desktop;` | Dùng khi module đã resolve/readable | Cần readable (thường qua `requires java.desktop;`) |
| `exports p to X;` | Không tự nhận export dành cho X | Có thể truy cập nếu đúng named module X |
| Chạy | `java -cp ... Main` | `java --module-path ... -m M/Main` |

Trong JDK đầy đủ, các module chuẩn như `java.desktop` thường được resolve trong tập **default roots** của unnamed module; vì vậy `DesktopPackages.java` trên classpath có thể biên dịch mà không có module-info. Với module tùy biến nằm ngoài image, cần đặt đúng **module path** và khi cần `--add-modules`.

### Trường hợp java.se

~~~java
import module java.se;
~~~

Module `java.se` là aggregator: nó không export trực tiếp package, nhưng có các `requires transitive`. Trên JDK hiện hành, có thể dùng nó để import rất nhiều public types từ các Java SE modules.

Tuy nhiên, Oracle lưu ý `java.se` **không phải default root module** của classpath application; ví dụ phải chủ động resolve qua `--add-modules java.se` khi thích hợp:

~~~shell
javac --add-modules java.se --release 25 Example.java
~~~

`Example.java` là placeholder cho source thật. **Không lạm dụng `java.se`** chỉ để giảm imports: nó mở rộng tập simple names cần phân giải, có thể tạo nhiều collisions hơn. JDK 24 cũng có thay đổi về transitive dependence lên `java.base`, nên không áp suy luận của bản preview JDK 23 cho bản final.

## 16. Giới hạn: import module không phải static import, tải lớp hay module exports

### Không import static members

~~~java
import module java.base;

class MathExample {
    int maxOf(int a, int b) {
        return Math.max(a, b);
    }
}
~~~

Lệnh `import module java.base;` không giúp gọi thẳng `max(a,b)`. Nếu muốn bỏ tiền tố `Math.`, vẫn cần:

~~~java
import static java.lang.Math.max;
~~~

### Không import riêng nested type như simple name

`Map.Entry` là **nested type**, không phải top-level type được import trực tiếp bởi module-import. Dùng:

~~~java
Map.Entry<String, Integer> entry;
~~~

hoặc import `java.util.Map.Entry` tường minh nếu muốn viết `Entry`.

### Không load mọi class cùng module lúc startup

`import module` chỉ tham gia **name resolution khi biên dịch**, không khiến JVM khởi tạo toàn bộ classes hay tạo tất cả objects trong các exported packages. Đừng gắn suy đoán hiệu năng/bộ nhớ lên số lượng imports.

### Không bảo đảm desktop GUI chạy được

Tham chiếu `Color`, `KeyEvent` và `Element` trong `java.desktop` có thể compile trên server không GUI, nhưng việc tạo cửa sổ còn chịu **headless mode, display server và event dispatch thread**. Bài cố tình không mở GUI để tập trung vào module/package semantics.

## 17. Kiểm tra module và public exports bằng công cụ JDK

Trên runtime đầy đủ:

~~~shell
java --version
javac --version

java --list-modules
java --describe-module java.base
java --describe-module java.desktop
java --describe-module java.sql
~~~

Tìm `exports javax.swing.text` và `exports javax.swing.text.html.parser` trong output của `java --describe-module java.desktop`; đây là hai packages tạo xung đột `Element`.

Khi kiểm tra custom module:

- Tìm `requires` trong consumer's `module-info.java`.
- Xác định module/library có export package của type muốn dùng hay không.
- Kiểm tra JDK/runtime image có chứa module phụ thuộc không.
- Đọc nguyên văn hai **canonical type names** trong thông báo ambiguity.
- Không coi việc module tồn tại là đủ: vẫn cần **resolved, readable và exported** đúng cho consumer.

**Lưu ý:** `java --describe-module` hiển thị descriptor của module trong JDK/runtime. Nó không thay compiler xác nhận **qualified exports/readability** của riêng consumer.

## 18. Ma trận phiên bản và quy tắc preview

| Compiler/runtime | Khi dùng `import module` | Cách xử lý |
|---|---|---|
| JDK 21/22 | Chưa có cú pháp | Dùng imports từng type/package |
| JDK 23 | JEP 476 **preview** | Chỉ nghiên cứu trên JDK 23 với `--enable-preview` |
| JDK 24 | JEP 494 **second preview** | Chỉ nghiên cứu trên JDK 24 với `--enable-preview` |
| **JDK 25** | **Final JEP 511** | `javac --release 25`, không preview |
| JDK 26/27 | Vẫn final | `javac --release 25`/`26`/`27` tùy compiler/runtime floor |

Các lệnh **chỉ để tham khảo lịch sử** trên chính JDK 23:

~~~shell
javac --enable-preview --release 23 DesktopPackages.java
java --enable-preview DesktopPackages
~~~

Đây **không** là quy trình production được khuyến nghị hiện nay. Khi dùng `javac` JDK 25/27, không thể mở lại preview JDK 23 bằng `--enable-preview --release 23`; feature preview gắn với **compiler release tương ứng**. Artifacts sử dụng preview features có thể mang class-file **minor version 65535**, không được tự coi là tương thích chạy trên JVM của release khác.

### Fallback dùng được trên Java 23 không preview

File `PortableDesktop.java`:

~~~java
import java.awt.Color;
import java.awt.event.KeyEvent;
import javax.swing.text.Element;

public class PortableDesktop {
    public static void main(String[] args) {
        Color c = Color.BLUE;
        int enter = KeyEvent.VK_ENTER;
        Element text = null;
        javax.swing.text.html.parser.Element parser = null;

        System.out.println(c.getBlue());
        System.out.println(enter);
        System.out.println(text == null && parser == null);
    }
}
~~~

Nguồn này dùng imports đã ổn định trước Java 23 và có thể biên dịch bằng `javac --release 23 PortableDesktop.java` trên một compiler còn hỗ trợ target đó. Nếu sản phẩm cần Java 21, các types được dùng ở đây cũng đã tồn tại, nhưng phải kiểm tra các dependencies và source level toàn dự án.

## 19. Migration từ imports thông thường sang module imports

1. Xác định **minimum supported runtime**. Nếu còn phải hỗ trợ JDK 21/23/24 stable không preview, **đừng đổi source** sang cú pháp final JDK 25.
2. Xem module descriptors/exports bằng `java --describe-module` hoặc docs của thư viện.
3. Chọn file có nhiều imports từ **một module**; thay bằng `import module M;` nếu lợi ích rõ ràng.
4. Compile với `--release 25` hoặc cao hơn theo runtime floor.
5. Nếu có `Element`, `List`, `Label` hoặc tên dễ trùng, đặt **single-type-imports** tường minh.
6. Nếu consumer là named module, kiểm tra `requires M;`; nếu library có qualified exports, xác nhận nó export cho đúng consumer.
7. Chạy unit/integration tests, artifact smoke tests và kiểm custom runtime images có đủ modules.
8. Khi nâng JDK/vendor/dependency, **biên dịch lại** để phát hiện type mới được export gây name collisions.
9. Không giữ `--enable-preview` chỉ vì bài Java 23 lịch sử: từ JDK 25 feature đã final.
10. Nếu việc thay import tạo quá nhiều mơ hồ, giữ **imports tường minh** là lựa chọn hợp lý về maintainability.

| Tình huống | Chọn cách import |
|---|---|
| Demo nhỏ dùng nhiều phần của `java.base` | `import module java.base;` |
| Code có nhiều kiểu `Element`/`List` | Single-type-import + FQN |
| Library hỗ trợ JDK 21/23 stable | Imports cũ, không preview |
| Named module thiếu dependency | Sửa `requires`, không đổi thứ tự imports |
| Package nội bộ không export | Dùng public API đúng hợp đồng |
| Chỉ có một vài types cần dùng | Single-type-import dễ review hơn |
| Custom JDK image thiếu `java.desktop` | Sửa runtime packaging/module graph |
| App có yêu cầu sandbox hoặc reflection | `import` không thay `opens`/security policy |

## 20. Troubleshooting thường gặp

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Compiler JDK 21 không hiểu `import module` | Cú pháp chưa xuất hiện | Dùng imports thông thường hoặc nâng JDK |
| JDK 23/24 báo preview disabled | Tính năng chỉ preview lúc đó | Chỉ bật preview khi nghiên cứu bằng đúng JDK |
| `--enable-preview --release 23` lỗi trên JDK 27 | Preview chỉ thuộc compiler release hiện hành | Migrate code final và chọn target 25+ |
| `reference to Element is ambiguous` với **một** `java.desktop` | Hai exported packages cùng có `Element` | Import type cụ thể hoặc FQN |
| `reference to List is ambiguous` | `java.util.List` và `java.awt.List` | Single-type-import/FQN |
| `reference to Label is ambiguous` | `java.lang.classfile.Label` và `java.awt.Label` | Single-type-import/FQN |
| `module M not found` | Module không ở module path/image | Sửa resolution, dependency, runtime |
| `module M is not read` | Consumer không đọc module | Sửa `requires`/module graph |
| `package ... not visible` | Package không export cho consumer | Dùng public exported API/đổi thiết kế |
| `opens p` mà compile vẫn lỗi | Reflection access khác compile access | Cần `exports` hoặc API phù hợp |
| Không thấy static method `max` | Module import không import static methods | Gọi `Math.max` hoặc `import static` |
| Không tìm thấy simple name `Entry` | Nested type không tự import độc lập | Dùng `Map.Entry`/single-type-import |
| JVM chạy trên container không có desktop | Runtime image thiếu module hoặc GUI environment | Kiểm image, không nhầm compile với headless runtime |
| Mã preview JDK 23 không chạy trên JVM JDK 25 | Preview binary phụ thuộc release | Biên dịch lại source final |
| IDE compile nhưng CI fail | Compiler JDK/`--release` khác | Khóa toolchain và compile matrix |
| Module import bỗng gây ambiguity sau nâng JDK | Có type mới trong exported packages | Dùng single-type-import/FQN, cập nhật tests |

## 21. Bài tập thực hành

1. Liệt kê năm packages `java.base` export và một public type từ mỗi package.
2. Viết lại `MultiPackageBase.java` bằng explicit single-type-imports.
3. Chỉ dùng `import java.util.*;` rồi giải thích vì sao `Collectors`/`Path` không có simple names.
4. Giải thích vì sao `import module` là import-on-demand chứ không load toàn bộ classes.
5. Compile `ElementAmbiguous.java` và chỉ ra **hai package trong cùng java.desktop**.
6. Sửa `ElementAmbiguous` bằng một single-type-import.
7. Viết source có cả `javax.swing.text.Element` và `javax.swing.text.html.parser.Element` bằng FQN.
8. Compile `DesktopPackages.java` và đối chiếu `blue=255`, `enter=10`.
9. Compile `TwoModulesAmbiguous.java`, phân biệt với bài toán chỉ một module.
10. Thử `import javax.swing.text.*;` cùng `import module java.desktop;` trên JDK25+.
11. Giải thích vì sao `import ... as ...` không phải Java syntax.
12. Xây hai exported packages tự tạo cùng có `Result` theo lab mục 14.
13. Xóa single-type-import của client và giải thích compiler báo ambiguous.
14. Xóa `requires com.example.analytics;` và giải thích lỗi readability.
15. Đổi một `exports` thành `exports ... to client;`, thử với consumer khác.
16. Thay `exports` bằng `opens`, giải thích vì sao không còn quyền compile-time.
17. Dựa vào M0/M1/M4/M5, giải thích vì sao `p10` có nhưng `p11` không.
18. Dùng `java --describe-module java.desktop` tìm cả hai exported packages có Element.
19. Với `import module java.base;`, vì sao `Math.max` được nhưng `max` không tự có?
20. Với `Map.Entry`, khi nào phải dùng nested name hoặc explicit import?
21. So `javac --release 23` và `--release 25` cho nguồn dùng module import trên JDK27.
22. Phân biệt JEP 476/JEP 494/JEP 511, thời điểm feature final.
23. Viết source dự phòng trên Java 23 stable bằng imports từng type.
24. Đề xuất migration plan cho thư viện từ JDK 23 stable lên JDK 25 LTS.
25. Viết CI positive/negative compile tests cho cả `Element` và `List`.
26. Giải thích tại sao code `import module java.desktop;` không đảm bảo GUI chạy trong container headless.
27. Thiết kế tên kiểu `IngestResult`/`ReportResult` để giảm collisions trong API tự tạo.

**Tiêu chí hoàn thành:** Bạn dùng được **một `import module` để import public types từ nhiều exported packages**, giải thích được **hai `Element` cùng trong module `java.desktop`**, sửa ambiguity bằng single-type-import/FQN, phân biệt `exports`/`requires`/`opens` và thực hành module tự tạo có hai `Result` khác package. Các ví dụ production mục tiêu **JDK 25–27 final**, không dựa vào preview lỗi thời của JDK 23.

## 22. Tài liệu tham khảo chính thức và còn áp dụng

1. OpenJDK, [JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — mốc JDK 23 preview lịch sử.
2. OpenJDK, [JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — JDK 24 second preview.
3. OpenJDK, [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — tính năng final từ JDK 25.
4. Oracle, [Module Import Declarations — JDK 23](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — trạng thái preview ban đầu.
5. Oracle, [Module Import Declarations — JDK 24](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — trạng thái second preview.
6. Oracle, [Module Import Declarations — JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — ví dụ Java base, desktop, java.se và cách sửa ambiguity.
7. Oracle, [JLS JDK 27 `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.5.5) — hợp đồng hiện hành về exported packages, readability, transitive imports và trùng Element.
8. Oracle, [`java.base` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html) — exported packages.
9. Oracle, [`java.desktop` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/module-summary.html) — hai packages javax.swing.text.
10. Oracle, [javax.swing.text.Element — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/text/Element.html) — interface.
11. Oracle, [javax.swing.text.html.parser.Element — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/text/html/parser/Element.html) — class.
12. Oracle, [javac — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--module-source-path`.
13. Oracle, [java — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — module path, `--module`, `--describe-module`.
14. Oracle, [java.lang.module package — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html) — module resolution và readability.
15. Oracle, [Java Language Changes by Release — JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận permanent từ Java 25.

> **Ghi nhớ:** `import module java.base;` có thể đưa `List`, `Path`, `Function`, `Collectors` và `Duration` từ **nhiều packages của một module** vào phạm vi source. Nhưng `import module java.desktop;` đưa tới **hai public `Element` cùng simple name từ hai exported packages**; dùng `Element` đơn lẻ sẽ ambiguous. **Dùng single-type-import hoặc tên fully qualified**. `import module` không thay `requires` hay `exports`. Feature chỉ preview ở JDK 23/24 và **final từ JDK 25**, vẫn có trong JDK 27.
