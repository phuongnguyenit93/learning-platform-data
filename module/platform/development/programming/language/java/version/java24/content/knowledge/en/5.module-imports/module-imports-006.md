# requires transitive java.base và ảnh hưởng của import module java.se

> **Chương:** Import module. Bài học thuộc `JAVA_VERSION_JAVA24`, tập trung vào thay đổi **`requires transitive java.base;`** và cách thay đổi này mở rộng tập kiểu có thể sử dụng với **`import module java.se;`**. Đây là kiến thức về cú pháp import và khả năng đọc module trong Java Platform Module System (JPMS), giúp chọn cách nhập API phù hợp trước khi phát triển ứng dụng Java dùng các thư viện mới như Stream Gatherers, Class-File API, virtual threads, AOT hoặc API mật mã. Những API đó có thể nằm ở các module khác nhau và cần xét phạm vi phụ thuộc riêng.

**Mốc phiên bản:** Trong **Java 24**, module import declarations thuộc **JEP 494 — Second Preview**, phải bật preview khi biên dịch/chạy mã nguồn dùng cú pháp này. Từ **Java 25**, tính năng đã trở thành **chuẩn chính thức** qua **JEP 511**; có thể dùng cú pháp tương tự mà không bật preview. Bài chỉ dùng cơ chế còn phù hợp hiện nay và ghi rõ khác biệt theo phiên bản, đúng tinh thần chọn kiến thức còn áp dụng trong thực tế.

## 1. Kết quả cần đạt

Sau bài, bạn có thể:

1. Phân biệt **`requires`**, **`requires transitive`** trong `module-info.java` với **`import module`** trong tệp `.java`.
2. Giải thích vì sao module nào cũng đọc được `java.base` nhưng một tệp Java thông thường **không tự động import** toàn bộ các kiểu của `java.base`.
3. Mô tả ý nghĩa thay đổi trong Java 24: cho phép `requires transitive java.base`, đồng thời `java.se` yêu cầu `java.base` theo cách này.
4. Giải thích chính xác tập kiểu mà `import module java.se;` có thể đưa vào phạm vi tên ngắn, và giới hạn của nó.
5. Chạy ví dụ trên Java 24 và Java 25+ với đúng cờ, bao gồm `--add-modules java.se` khi cần.
6. Xử lý xung đột tên lớp do import rộng; biết khi nào nên dùng import theo kiểu, package hoặc module.

## 2. Ba khái niệm dễ bị nhầm lẫn

| Cú pháp | Xuất hiện ở đâu? | Tác dụng chính |
|---|---|---|
| `requires java.sql;` | `module-info.java` của **named module** | Module hiện tại phụ thuộc và đọc được `java.sql`. |
| `requires transitive java.sql;` | `module-info.java` | Module hiện tại đọc `java.sql`, đồng thời các module đọc module hiện tại sẽ đọc `java.sql` theo quan hệ transitive. |
| `import module java.sql;` | Tệp mã nguồn Java, ở phần `import` | Cho phép dùng **tên ngắn** của các kiểu `public` cấp cao nhất thuộc các package được export bởi `java.sql` và các module liên quan mà tính bắc cầu cho phép. |

Khác biệt cốt lõi:

- **Module readability**: module hiện tại có quyền *đọc* module khác trong đồ thị module.
- **Import declaration**: trình biên dịch cho phép **tra cứu kiểu theo tên đơn** trong một compilation unit, ví dụ viết `List` thay vì `java.util.List`.
- **Package export và accessibility**: dù module đã được đọc, code chỉ truy cập được các kiểu mà module xuất ra cho module đang dùng và đáp ứng các quy tắc truy cập Java.

**`import module M;` không tương đương với `requires M;`.** Một import không tự thay thế việc khai báo phụ thuộc trong `module-info.java`, cũng không tự làm module `M` trở nên readable nếu chưa được phân giải trong đồ thị module.

## 3. Vì sao java.base là trường hợp đặc biệt?

`java.base` là module nền tảng của Java SE, chứa các API rất thường dùng: `java.lang`, `java.util`, `java.io`, `java.nio.file`, `java.time`, `java.util.stream`, và nhiều package khác. Hầu hết mã Java thông thường đều phụ thuộc vào các kiểu này.

Quy tắc JPMS có từ Java 9:

- Mọi **named module** (ngoại trừ chính `java.base`) đều phụ thuộc/đọc `java.base` một cách ngầm định nếu chưa ghi tường minh phụ thuộc đó.
- Mỗi tệp mã Java thông thường ngầm có import tương đương `import java.lang.*;`. Điều này giải thích vì sao có thể viết `String`, `System` hoặc `Integer` mà không cần import.
- Nhưng khả năng đọc `java.base` **không tự đưa** mọi kiểu của `java.util`, `java.time` hay `java.nio.file` vào phạm vi tên ngắn.

Ví dụ trước khi sử dụng module import:

~~~java
import java.util.List;
import java.time.LocalDate;
import java.nio.file.Path;

public class BasicImports {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        LocalDate day = LocalDate.of(2026, 1, 15);
        Path file = Path.of("notes.txt");
        System.out.println(names + " | " + day + " | " + file);
    }
}
~~~

Cả ba `List`, `LocalDate` và `Path` đều đến từ `java.base`. `String` và `System` dùng trực tiếp vì `java.lang` đã được import ngầm. Quy tắc này vẫn đúng trên các Java hiện đại.

**Vấn đề đặt ra:** Với hệ sinh thái JPMS, một API của module này thường dùng trong phương thức/trường các kiểu thuộc nhiều module được phụ thuộc bắc cầu. Import từng package bằng `import some.package.*;` vừa dài vừa không thể tự mở rộng theo các `requires transitive` của module.

## 4. `import module M;` hoạt động như thế nào?

Cú pháp:

~~~java
import module M;
~~~

Module import đưa vào phạm vi sử dụng **theo nhu cầu** (*on demand*) các kiểu `public` cấp cao nhất từ:

1. Các package do `M` export và hiện có thể truy cập.
2. Các package do **những module mà module hiện tại đọc được nhờ đọc `M`** export; nhóm này phát sinh từ chuỗi phụ thuộc `requires transitive`.

Ví dụ:

~~~java
import module java.base;

public class BaseImport {
    public static void main(String[] args) {
        Map<String, Integer> scores = Map.of("Java", 24);
        LocalDate date = LocalDate.of(2026, 1, 15);
        Path path = Path.of("result.txt");
        System.out.println(scores + " | " + date + " | " + path);
    }
}
~~~

`Map`, `LocalDate`, `Path` thuộc ba package khác nhau nhưng đều nằm trong các package do `java.base` export.

- **JDK 24:** lệnh compile cần `--enable-preview --release 24`.
- **JDK 25+:** cú pháp `import module java.base;` đã chuẩn, không cần `--enable-preview`.

Điều không thay đổi: module import chỉ ảnh hưởng **một tệp mã nguồn** có chứa `import`; nó không import thay cho tất cả các tệp trong package hoặc project.

## 5. Thay đổi trong Java 24: `requires transitive java.base`

Trước Java 24, Java đã có `requires transitive` để module công bố những phụ thuộc công khai. Tuy nhiên, `java.base` là ngoại lệ: không thể ghi `requires transitive java.base;` trong module declaration, vì mọi module đều phụ thuộc `java.base` mặc định.

Ở **Java 24 / JEP 494**, quy tắc được sửa để **cho phép phụ thuộc transitive đến `java.base`**. Vì tập kiểu của `import module M;` được xác định từ các module `M` xuất ra và các phụ thuộc transitive của `M`, thay đổi này giải quyết nhu cầu **đưa các API của `java.base` vào chuỗi import**.

Ví dụ mô hình của một module gom API, `module-info.java`:

~~~java
module demo.api.bundle {
    requires transitive java.base;
}
~~~

Trong Java 24, dòng `requires transitive java.base;` dùng cơ chế được bổ sung cùng JEP 494; ở Java 25+ cơ chế này đã được chuẩn hóa. Đây là **ví dụ về module descriptor**, không đặt dòng `requires` vào một tệp lớp Java thông thường.

Một module `demo.consumer` có `requires demo.api.bundle;` và một tệp mã nguồn với `import module demo.api.bundle;` có thể nhận các kiểu được export bởi `java.base` qua phụ thuộc transitive này, theo quy tắc module import.

### Hiểu đúng mục đích của thay đổi

- Mọi module đã đọc được `java.base` từ trước, nên thêm `requires transitive java.base;` không đơn giản là “mở khóa quyền sử dụng `String`”.
- Điểm có ý nghĩa là quan hệ **transitive** giúp `import module M;` tính ra tập kiểu được import từ `java.base` thông qua `M`.
- Không nên tự động thêm `requires transitive java.base;` cho mọi module trong project: khi không muốn công bố nó qua module import thì dòng này ít giá trị thực tế.

Thay đổi này **không** cho phép đọc mọi package nội bộ của JDK. Các package **không export** hoặc chỉ export có điều kiện vẫn tuân theo quy tắc truy cập module và các giới hạn API.

## 6. Vì sao `import module java.se;` đặc biệt?

`java.se` là một **module tập hợp** (*aggregator module*): bản thân nó **không export package nào**, nhưng yêu cầu bắc cầu các module tiêu chuẩn Java SE khác. Nhờ đó nó có thể đại diện cho một tập API tiêu chuẩn rộng lớn.

Trong Java 24, khai báo module `java.se` được bổ sung quan hệ **`requires transitive java.base`**. Có thể hình dung một phần đồ thị phụ thuộc (rút gọn, không phải mã `module-info.java` đầy đủ):

~~~mermaid
flowchart LR
    A["import module java.se;"] --> B["java.se<br/>Module tổng hợp"]
    B -->|"requires transitive"| C["java.base<br/>java.util / java.time / java.nio"]
    B -->|"requires transitive"| D["java.sql<br/>java.sql"]
    B -->|"requires transitive"| E["java.xml<br/>javax.xml / org.w3c.dom"]
    B -->|"requires transitive"| F["java.desktop<br/>java.awt / javax.swing"]
    B -->|"và các module Java SE khác"| G["Các API Java SE được export"]
~~~

Nhờ quan hệ `requires transitive java.base`, **`import module java.se;` import cả những kiểu từ package do `java.base` export**, bên cạnh kiểu từ các module Java SE được yêu cầu bắc cầu khác.

| API/kiểu | Module cung cấp | Có thể được nhập qua `import module java.se;`? |
|---|---|---|
| `Map`, `List`, `Stream`, `Path`, `LocalDate` | `java.base` | Có, nhờ quan hệ transitive mới từ Java 24. |
| `Connection` | `java.sql` | Có, nếu `java.se` đã được phân giải và module hiện tại đọc được. |
| `DocumentBuilderFactory` | `java.xml` | Có. |
| `JFrame`, `java.awt.List` | `java.desktop` | Có, nhưng có thể xung đột tên với kiểu khác. |
| `HttpServer` | `jdk.httpserver` | **Không** chỉ nhờ `java.se`: `jdk.httpserver` là module đặc thù của JDK, không nằm trong tập module Java SE này. |
| Kiểu trong package không `exports` | Bất kỳ module nào | **Không**: module import không bỏ qua tính đóng gói. |

### Trước và sau thay đổi

**Trước Java 24:** `java.se` không công bố `java.base` bằng `requires transitive`, nên không thể kỳ vọng module import riêng `java.se` sẽ nhập toàn bộ `java.base`.

**Từ Java 24:** `java.se` công bố `java.base` bắc cầu. Một `import module java.se;` có thể đại diện cho **toàn bộ các API Java SE được export** trong phạm vi phù hợp, bao gồm cả `java.base`. Đây là lý do cụ thể của điều chỉnh JEP 494 và vẫn được giữ sau khi tính năng chuẩn hóa ở Java 25.

## 7. Thực hành: dùng java.base, java.sql và java.xml với một module import

Tạo tệp **`SeApiDemo.java`**:

~~~java
import module java.se;
import java.util.List; // Nói rõ loại List được chọn, tránh trùng tên java.awt.List

public class SeApiDemo {
    public static void main(String[] args) {
        List<String> lessons = List.of("Java", "Module");
        Path report = Path.of("report.txt");
        LocalDate date = LocalDate.of(2026, 1, 15);

        System.out.println("Bài học: " + lessons);
        System.out.println("Tệp: " + report);
        System.out.println("Ngày: " + date);
        System.out.println("SQL module: " + Connection.class.getModule().getName());
        System.out.println("XML module: "
                + DocumentBuilderFactory.class.getModule().getName());
    }
}
~~~

Các kiểu sử dụng trong mã nguồn:

- `List`, `Path` và `LocalDate` đều từ **`java.base`**.
- `Connection` đến từ **`java.sql`**, chỉ tham chiếu tới kiểu, **không mở kết nối CSDL thật**.
- `DocumentBuilderFactory` đến từ **`java.xml`**, chỉ tham chiếu tới lớp API, **không xử lý tệp XML thật**.
- `import java.util.List;` được thêm có chủ đích để xử lý xung đột `List` với `java.awt.List` có thể được nhập qua `java.desktop`.

Đầu ra dự kiến:

~~~text
Bài học: [Java, Module]
Tệp: report.txt
Ngày: 2026-01-15
SQL module: java.sql
XML module: java.xml
~~~

### Chạy trên đúng JDK 24

Xác nhận phiên bản:

~~~shell
java --version
javac --version
~~~

Chạy trực tiếp mã nguồn (từ thư mục chứa tệp):

~~~shell
java --enable-preview --source 24 --add-modules java.se SeApiDemo.java
~~~

Hoặc biên dịch rồi chạy:

~~~shell
mkdir out
javac --enable-preview --release 24 --add-modules java.se -d out SeApiDemo.java
java --enable-preview --add-modules java.se -cp out SeApiDemo
~~~

Tùy chọn:

- `--enable-preview`: bắt buộc với cú pháp module import **trong Java 24**.
- `--release 24` (`javac`) hoặc `--source 24` (source-file mode): chỉ rõ mức ngôn ngữ Java 24 cho preview.
- `--add-modules java.se`: khiến `java.se` có mặt trong **đồ thị module được phân giải** của chương trình thuộc **unnamed module**. Theo tài liệu Oracle, `java.se` không nằm trong tập root modules mặc định của unnamed module, nên phải khai báo tường minh.
- `-d out` và `-cp out`: tách bytecode khỏi mã nguồn và cho JVM tìm class đã biên dịch.

**Lưu ý:** Nếu dùng source-file mode, các cờ launcher đặt **trước tên `.java`**. Những từ sau tên file được xem là đối số của chương trình.

### Chạy trên Java 25 trở lên

Cùng tệp `SeApiDemo.java` có thể dùng cú pháp đã chuẩn hóa:

~~~shell
java --add-modules java.se SeApiDemo.java
~~~

Hoặc:

~~~shell
javac --add-modules java.se -d out SeApiDemo.java
java --add-modules java.se -cp out SeApiDemo
~~~

Trên Java 25+, **không thêm `--enable-preview` chỉ vì cú pháp `import module`**: tính năng đã chính thức. Vẫn giữ `--add-modules java.se` khi chạy mã thuộc unnamed module để không phụ thuộc cấu hình root modules của máy.

## 8. Import module rộng dễ tạo xung đột tên

`import module java.se;` lấy tên kiểu từ rất nhiều package. Do đó các kiểu **trùng tên đơn** có thể trở nên mơ hồ.

Ví dụ:

~~~java
import module java.se;

public class AmbiguousList {
    List<String> names = List.of("Java");
}
~~~

Nếu cùng lúc có `java.util.List` và `java.awt.List` được nhập theo nhu cầu, `List` không còn là một tên đơn duy nhất. Trình biên dịch sẽ báo **ambiguous reference**.

### Cách xử lý 1: chọn kiểu bằng import tường minh

~~~java
import module java.se;
import java.util.List;

public class ResolvedList {
    List<String> names = List.of("Java");
}
~~~

Single-type import (`import java.util.List;`) được ưu tiên và làm rõ ý định.

### Cách xử lý 2: dùng tên đầy đủ

~~~java
import module java.se;

public class ExplicitList {
    java.util.List<String> names = java.util.List.of("Java");
}
~~~

Bạn cũng có thể chọn import giới hạn theo package:

~~~java
import module java.se;
import java.util.*;

public class PackageList {
    List<String> names = List.of("Java");
}
~~~

Từ Java 24, **type-import-on-demand** như `import java.util.*;` có quy tắc shadowing ưu tiên hơn các kiểu trùng tên đến từ module import. Đây cũng là một thay đổi cụ thể của bản preview thứ hai, được giữ khi chuẩn hóa.

**Quy tắc thiết kế:** Trong ứng dụng lớn, chỉ import rộng khi lợi ích rõ ràng. Với những tệp hay xử lý `java.awt.List`, `java.util.List`, `java.awt.Label` hoặc `java.lang.classfile.Label` (Class-File API), nên chỉ rõ tên kiểu bằng single-type import hoặc qualified name để tránh lỗi và giúp reviewer hiểu ý định.

## 9. Module import không thay thế yêu cầu phụ thuộc

Cần phân biệt hai tình huống phát triển:

| Tình huống | Cần làm gì? |
|---|---|
| Tệp `.java` của chương trình đơn giản, **unnamed module**, cần `java.se` | Dùng `import module java.se;` và `--add-modules java.se` lúc build/chạy. |
| Class thuộc **named module** và cần thư viện API từ `java.se` | Khai báo khả năng đọc phù hợp trong `module-info.java`, ví dụ `requires java.se;`, rồi dùng `import module java.se;` trong tệp muốn nhập các kiểu. |
| Chỉ cần `java.util`, `java.time` và `java.nio` | Ưu tiên `import module java.base;` hoặc import vài kiểu cụ thể; không cần kéo cả `java.se` vào biểu đồ phân giải. |
| Muốn cho module khác nhìn thấy API phụ thuộc qua module của mình | Cân nhắc `requires transitive ...` trong `module-info.java` để phản ánh bề mặt API công khai. |
| Cần API nội bộ không được export | `import module` không đủ; nên dùng API được hỗ trợ công khai thay vì phụ thuộc package nội bộ. |

Ví dụ **tối giản ý tưởng** cho dự án modular (hai file ở hai vị trí khác nhau):

`src/demo.app/module-info.java`:

~~~java
module demo.app {
    requires java.se;
}
~~~

`src/demo.app/demo/app/Main.java`:

~~~java
package demo.app;

import module java.se;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3);
        System.out.println("Tổng: "
                + values.stream().mapToInt(Integer::intValue).sum());
    }
}
~~~

Cách tổ chức named module yêu cầu **module source path/module path** và lệnh biên dịch tương ứng. Đoạn mã minh họa để phân biệt `requires` với `import`; nếu chưa học JPMS, hãy hoàn thành ví dụ `SeApiDemo.java` ở phần 7 trước.

## 10. Kiểm tra đồ thị module và chẩn đoán lỗi

Bạn có thể xem module hiện có và metadata từ JDK đang dùng:

~~~shell
java --list-modules
java --describe-module java.se
java --describe-module java.base
~~~

Trên JDK 24 hoặc JDK mới hơn có thay đổi này, bản mô tả `java.se` thể hiện quan hệ phụ thuộc transitive với `java.base`; các module Java SE khác cũng có thể xuất hiện. Dòng hiển thị cụ thể phụ thuộc phiên bản JDK.

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `import module java.se` bị báo preview disabled trên JDK 24 | Chưa bật JEP 494 | Thêm `--enable-preview` và `--release 24` hoặc `--source 24` đúng ngữ cảnh. |
| `module not found: java.se` / import module không đọc được | `java.se` chưa được phân giải hoặc đang dùng JDK không cung cấp module mong đợi | Kiểm tra `java --list-modules`, thêm `--add-modules java.se` đối với unnamed module, kiểm tra module path với named module. |
| `reference to List is ambiguous` | `java.util.List` và `java.awt.List` trùng tên đơn | Thêm `import java.util.List;` hoặc viết `java.util.List`. |
| `cannot find symbol Path` khi xóa module import | `Path` thuộc `java.nio.file` không được import ngầm trong class thông thường | Thêm `import java.nio.file.Path;` hoặc `import module java.base;`. |
| Dùng `requires transitive java.base;` nhưng compiler Java cũ báo lỗi | Cơ chế được nới từ JDK 24 (preview) và chuẩn hóa ở JDK 25 | Chọn JDK phù hợp hoặc bỏ dòng này khi dự án nhắm đến JDK cũ. |
| Dùng `import module java.se;` rồi tìm kiểu `jdk.httpserver.HttpServer` không thấy | Module `jdk.httpserver` không thuộc module tập hợp Java SE | Khai báo/đưa `jdk.httpserver` vào đồ thị module khi cần, import module hoặc kiểu liên quan riêng. |
| Build từ JDK 24 thành công nhưng chạy `.class` preview trên runtime khác | Bytecode preview phụ thuộc phiên bản JDK và tùy chọn chạy | Biên dịch lại bằng JDK đích và chạy các test tương thích, không dùng artifact preview như cam kết chạy đa phiên bản. |

**Vấn đề nguồn gốc lỗi:** Đừng mặc định mọi `cannot find symbol` đều do thiếu `import`. Hãy kiểm tra lần lượt **tên kiểu**, **module có tồn tại**, **module được phân giải và readable**, **package có export**, **import có xung đột**, và **đã bật preview nếu là JDK 24**.

## 11. Giới hạn, đánh đổi và khuyến nghị áp dụng

`import module java.se;` có lợi khi:

- Làm ví dụ, khám phá các API Java SE thuộc nhiều module trong một tệp.
- Viết chương trình ngắn có nhu cầu sử dụng các module tiêu chuẩn khác nhau như `java.sql`, `java.xml` và `java.base`.
- Muốn tận dụng việc JPMS biểu đạt một nhóm API thông qua chuỗi `requires transitive`.

Cần cân nhắc khi:

- Code có nhiều kiểu trùng tên đơn. Chúng làm phát sinh import bổ sung, có thể mất lợi ích của import rộng.
- Project có mục tiêu giữ đồ thị module tối giản hoặc chạy trong runtime image tùy biến. `--add-modules java.se` khiến đồ thị phân giải bao gồm các phụ thuộc của module tập hợp; nên lựa chọn theo nhu cầu thực tế của ứng dụng và kiểm tra lại khi tạo runtime image.
- API của ứng dụng được công bố cho module khác. `import module` làm mã nguồn gọn hơn nhưng **không tự công bố** phụ thuộc trong `module-info.java`; thiết kế `requires`/`requires transitive` vẫn cần xem xét riêng.
- Project cần tương thích Java 24 và Java 25+. Trên JDK 24 phải bật preview; Java 25+ đã có tính năng chuẩn. Hãy biên dịch trên JDK mục tiêu, kiểm thử lại khi nâng cấp, và ưu tiên bản JDK đang được hỗ trợ cho môi trường vận hành.

Đặc biệt, **`java.se` không có nghĩa là toàn bộ các module `jdk.*` hay thư viện bên thứ ba**. Nó là phạm vi Java SE có trong runtime và chịu các quy tắc exports/readability, không phải lối tắt bỏ giới hạn của module system.

## 12. Bài tập tự kiểm tra

1. **Đọc module:** Chạy `java --describe-module java.se` trên JDK hiện có. Tìm quan hệ `requires transitive java.base` và giải thích vai trò của nó đối với `import module java.se;`.
2. **Thực hành import rộng:** Tạo `SeApiDemo.java` từ phần 7, chạy với tùy chọn đúng cho phiên bản JDK của bạn. Nêu module cung cấp từng kiểu `List`, `Path`, `LocalDate`, `Connection`, `DocumentBuilderFactory`.
3. **Thử xung đột:** Bỏ `import java.util.List;` rồi biên dịch lại. Giải thích lỗi nếu có; sửa bằng single-type import hoặc tên đầy đủ.
4. **Giới hạn của java.se:** Thử viết kiểu `HttpServer` chỉ với `import module java.se;`. Sau đó xác định module đúng chứa nó và giải thích vì sao `java.se` không nhập được kiểu này.
5. **So sánh mức import:** Thay `import module java.se;` bằng `import module java.base;`. Xác định chính xác những kiểu nào trong `SeApiDemo` còn dùng được và những kiểu nào cần module/import khác.
6. **Lý luận về transitive:** Một module tự khai báo `requires transitive java.base;`. Giải thích vì sao điều này **không chỉ đơn thuần cấp quyền dùng String** cho các module khác, mà ảnh hưởng đến việc import các API qua `import module`.

Bạn đã hiểu bài khi có thể vẽ quan hệ **`java.se` → `requires transitive java.base` → kiểu được import on demand**, đồng thời chỉ ra điểm khác nhau giữa **readability**, **exports** và **import declaration**.

## Tài liệu tham khảo chính thức

1. Oracle, [Module Import Declarations — Java 24](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — ví dụ `import module java.se`, yêu cầu `--add-modules java.se` và giải thích `requires transitive java.base`.
2. Oracle, [Module Import Declarations (Second Preview) — JLS 24](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html) — quy tắc phạm vi import, quan hệ transitive, sự thay đổi về `java.base`.
3. Oracle, [Module Import Declarations — Java 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — hướng dẫn với tính năng đã chuẩn hóa.
4. Oracle, [Java Language Changes by Release — Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận JEP 511 trở thành tính năng chuẩn của Java 25.
5. OpenJDK, [JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) và [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — bối cảnh, phạm vi và quá trình chuẩn hóa.
