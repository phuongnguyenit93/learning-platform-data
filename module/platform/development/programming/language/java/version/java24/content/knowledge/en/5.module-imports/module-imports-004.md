# Dùng module import trong mã thuộc unnamed module

## Mục tiêu

Sau bài học, bạn có thể:

1. Giải thích **unnamed module** là gì và vì sao mã Java đặt trên **classpath** vẫn có thể sử dụng `import module ...;`.
2. Dùng một khai báo `import module M;` để tham chiếu các kiểu `public` do module `M` và những module phụ thuộc `transitive` của nó xuất ra.
3. Chạy đúng ví dụ Java 24 sử dụng **JEP 494 (Second Preview)**, đặc biệt khi module cần nhập chưa được tự động giải quyết.
4. Phân biệt **nhập tên kiểu**, **giải quyết module**, **khả năng đọc module** và **khai báo phụ thuộc bằng `requires`**.
5. Chuyển sang **JDK 25+**, nơi tính năng này đã được chuẩn hóa qua **JEP 511**, không còn yêu cầu cờ preview riêng cho module import.

> **Tình trạng tính năng đến tháng 11/2026:** `import module` lần đầu là preview ở JDK 23 (JEP 476), được xem xét lại trong **JDK 24 với JEP 494**, rồi **trở thành tính năng chuẩn ở JDK 25 (JEP 511)**. Đối với dự án mới, nên dùng bản JDK LTS còn được nhà cung cấp hỗ trợ, chẳng hạn JDK 25. JDK 24 là phiên bản non-LTS đã kết thúc chu kỳ cập nhật thông thường; các lệnh có `--enable-preview` bên dưới phục vụ việc học hoặc bảo trì mã đúng bản 24. Cú pháp module import vẫn là kiến thức còn áp dụng trong Java hiện đại.

Chủ đề này nằm trong phần **Import module** của module học tập `JAVA_VERSION_JAVA24`. Nó giúp sử dụng các API có sẵn trong JDK 24 (bao gồm Java Collections, Stream, Class-File API trong `java.base`) từ mã ngắn, và cả thư viện có module riêng. `import module` chỉ tác động đến cách tham chiếu **tên kiểu ở mã nguồn**: nó không kích hoạt Stream Gatherers, tối ưu virtual threads, AOT hay cơ chế mật mã hậu lượng tử, và không quyết định API nào đã ổn định.

## 1. Mã thuộc unnamed module là mã nào?

Hệ thống module Java (JPMS) hỗ trợ:

- **Named module**: mã gắn với một module có tên, thường được khai báo trong tệp `module-info.java`.
- **Unnamed module**: mã không thuộc một named module, chẳng hạn các lớp được đưa vào **classpath**. Trong lúc chạy, mỗi class loader có một unnamed module; các lớp do class loader đó định nghĩa ngoài named module thuộc unnamed module của nó.

Ví dụ dự án nhỏ chỉ có một tệp:

```text
demo/
└── ModuleImportsDemo.java
```

Nếu tệp này được biên dịch và chạy trên classpath, **không có `module-info.java`**, chương trình hoạt động trong unnamed module. Có thể kiểm chứng khi chạy bằng:

```java
public class CheckModule {
    public static void main(String[] args) {
        Module ownModule = CheckModule.class.getModule();
        System.out.println("isNamed = " + ownModule.isNamed());
        System.out.println("name = " + ownModule.getName());
    }
}
```

Biên dịch/chạy theo cách thông thường:

```bash
javac CheckModule.java
java -cp . CheckModule
```

Kết quả mong đợi:

```text
isNamed = false
name = null
```

> **Điều cần nhớ:** `unnamed module` không có nghĩa Java 9+ đã vô hiệu hóa JPMS. Đây vẫn là một module tại runtime, nhưng không có tên và không khai báo quan hệ `requires` bằng `module-info.java`. Để tương thích mã classpath, unnamed module **đọc được tất cả named module đã được giải quyết** trong cấu hình module hiện thời; không có nghĩa mọi module đặt trên đĩa đều tự động được giải quyết.

### Phân biệt ba vị trí của mã và thư viện

| Đặt mã ở đâu? | Liên hệ với JPMS | Lưu ý khi dùng `import module` |
|---|---|---|
| Lớp ứng dụng trên `--class-path` / `-cp` | Thuộc unnamed module | Có thể dùng `import module ...;`; **không phải** tạo `module-info.java`. |
| JAR thư viện trên `--module-path` | Có thể là named module, gồm cả automatic module | Cần module có tên quan sát được và được **giải quyết**; thường cần `--add-modules` khi ứng dụng chạy ở unnamed module. |
| JAR thư viện chỉ trên classpath | Các lớp thuộc unnamed module | **Không thể** nhập toàn JAR bằng `import module ten.jar;`, vì classpath không tạo ra module có tên tương ứng. Dùng các `import package.Type` bình thường hoặc đưa thư viện lên module path có tên module xác định. |

## 2. `import module` thực sự làm gì?

Cú pháp:

```java
import module java.base;
```

So với:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
```

khai báo `import module java.base;` cho phép dùng tên ngắn của nhiều kiểu **public** được xuất từ các package thuộc module `java.base`. Ví dụ `List`, `Map`, `Stream`, `Path`, `IOException`, `ClassFile` (API Class-File chuẩn của JDK 24).

Phạm vi chính xác của một module import là các kiểu `public` cấp cao nhất trong:

1. Những package module được nhập **`exports` cho module của mã nguồn**.
2. Những package được `exports` từ các module khác mà mã nguồn đọc được thông qua chuỗi phụ thuộc **`requires transitive`** của module đã nhập.

Không nhập các thành viên `static` của lớp, không tự nhập package `opens` nhưng không `exports`, không phá vỡ ranh giới truy cập JPMS và không lấy toàn bộ các thư viện có trong máy.

| Khái niệm | Tác động | Cú pháp minh họa |
|---|---|---|
| `import package.Type;` | Cho phép viết tên ngắn của **một kiểu**. | `import java.util.List;` |
| `import package.*;` | Cho phép viết tên ngắn các kiểu công khai trong **một package**. | `import java.util.*;` |
| `import module M;` | Cho phép viết tên ngắn các kiểu công khai được xuất từ **nhiều package** của module và các phụ thuộc transitive. | `import module java.base;` |
| `requires M;` | Khai báo quan hệ phụ thuộc/đọc module trong **`module-info.java` của named module**. | `requires java.sql;` |
| `--add-modules M` | Bổ sung module vào tập **root modules** để giải quyết khi biên dịch/chạy. | `--add-modules java.se` |

**Quy tắc cốt lõi:** `import` giải quyết **tên kiểu trong mã nguồn**; nó **không thay thế** cấu hình `--module-path`, `--add-modules`, phụ thuộc Maven/Gradle hoặc `requires`. Với unnamed module, `requires` không phải cú pháp được viết ở đầu lớp Java: nó là directive chỉ hợp lệ trong khai báo named module.

## 3. Ví dụ chạy ngay trong unnamed module trên Java 24

Tạo tệp **`ModuleImportsDemo.java`** (không tạo `module-info.java`):

```java
import module java.base;

public class ModuleImportsDemo {
    public static void main(String[] args) {
        List<String> topics = List.of("streams", "class-file", "threads");

        Map<String, Integer> lengths = topics.stream()
            .collect(Collectors.toMap(Function.identity(), String::length));

        lengths.forEach((topic, length) ->
            System.out.println(topic + " -> " + length));

        System.out.println("Module cua ung dung: "
            + ModuleImportsDemo.class.getModule().getName());
    }
}
```

Trong một tệp mà không có `import module java.base;`, bạn sẽ cần import tường minh `java.util.List`, `java.util.Map`, `java.util.stream.Collectors` và `java.util.function.Function`.

**Với JDK 24**, kiểm tra môi trường rồi biên dịch/chạy:

```bash
java --version
javac --version

javac --enable-preview --release 24 ModuleImportsDemo.java
java --enable-preview -cp . ModuleImportsDemo
```

Tất cả lệnh Java ở trên phải đến từ **JDK 24**; `java --version` và `javac --version` phải đều bắt đầu bằng `24`. Chương trình in các cặp tên chủ đề/độ dài; thứ tự xuất từ `Map` không được đảm bảo. Dòng cuối in `null`, vì lớp ứng dụng thuộc unnamed module.

Có thể dùng chế độ chạy trực tiếp tệp nguồn bằng chính JDK 24:

```bash
java --enable-preview --source 24 ModuleImportsDemo.java
```

Ở **JDK 25+**, tính năng này đã chuẩn hóa:

```bash
javac ModuleImportsDemo.java
java -cp . ModuleImportsDemo

# Hoặc chạy trực tiếp:
java ModuleImportsDemo.java
```

Không cần bật preview chỉ vì dùng `import module`. Nếu cùng tệp sử dụng **một tính năng khác vẫn là preview trong JDK đang chạy**, bạn vẫn phải bật preview theo yêu cầu riêng của tính năng đó.

## 4. Nhập module có phụ thuộc transitive: `java.sql`

JPMS cho phép một named module khai báo `requires transitive` nhằm công khai quan hệ phụ thuộc đến module khác. Theo JDK 24, module `java.sql` phụ thuộc transitive vào các module như `java.logging` và `java.xml`.

Tạo **`SqlImportsDemo.java`**:

```java
import module java.sql;

public class SqlImportsDemo {
    public static void main(String[] args) {
        System.out.println(SQLException.class.getModule().getName());
        System.out.println(Logger.class.getModule().getName());
        System.out.println(Document.class.getModule().getName());
    }
}
```

Các tên ngắn được dùng là:

- `SQLException` thuộc package `java.sql` (module `java.sql`).
- `Logger` thuộc package `java.util.logging` (module `java.logging`).
- `Document` thuộc package `org.w3c.dom` (module `java.xml`).

Ba kiểu này đều có thể xuất hiện trong một file không chứa `module-info.java` nhờ module import và các phụ thuộc transitive công khai.

Chạy trên JDK 24:

```bash
javac --enable-preview --release 24 SqlImportsDemo.java
java --enable-preview -cp . SqlImportsDemo
```

Kết quả:

```text
java.sql
java.logging
java.xml
```

Chạy trực tiếp nguồn:

```bash
java --enable-preview --source 24 SqlImportsDemo.java
```

Ví dụ chỉ tham chiếu **kiểu API**; nó **không cần kết nối cơ sở dữ liệu**, không cài JDBC driver và không tạo `Connection`.

> **Giới hạn transitive:** `import module java.sql;` không tự nhập kiểu từ mọi module mà `java.sql` hoặc runtime có thể đọc. Phạm vi nhập phụ thuộc chính xác vào các đường `requires transitive` trong đồ thị module và điều kiện `exports`. Nếu một kiểu ở package không được xuất hoặc chỉ thuộc phụ thuộc `requires` thông thường, phải import module/package thích hợp và bảo đảm nó được giải quyết.

## 5. Trường hợp đặc biệt: `java.se` và `--add-modules`

`java.se` là **module tổng hợp** đại diện cho tập API Java SE. Bản thân nó không xuất package; thay vào đó, nó có các quan hệ `requires transitive` tới những module tiêu chuẩn. Từ JDK 24, nó còn `requires transitive java.base`, nhờ đó:

```java
import module java.se;
```

có thể đưa vào phạm vi các kiểu công khai của **toàn bộ Java SE API** mà các module này xuất ra, nếu những module cần thiết được giải quyết. Đây là thay đổi của bản preview lần hai JEP 494 và tiếp tục có giá trị sau khi JEP 511 chuẩn hóa.

Tạo **`SeImportsDemo.java`**:

```java
import module java.se;
import java.util.List; // Chọn rõ java.util.List nếu có xung đột với java.awt.List.

public class SeImportsDemo {
    public static void main(String[] args) {
        List<String> values = List.of("A", "B");
        System.out.println("So phan tu: " + values.size());
        System.out.println("SQL API: " + SQLException.class.getModule().getName());
        System.out.println("Desktop API: " + Frame.class.getModule().getName());
    }
}
```

**Trên JDK 24**, dùng:

```bash
javac --enable-preview --release 24 --add-modules java.se SeImportsDemo.java
java --enable-preview --add-modules java.se -cp . SeImportsDemo
```

Hoặc chạy nguồn:

```bash
java --enable-preview --source 24 --add-modules java.se SeImportsDemo.java
```

**Trên JDK 25+**, cú pháp không cần preview:

```bash
javac --add-modules java.se SeImportsDemo.java
java --add-modules java.se -cp . SeImportsDemo
```

Vì sao thêm `--add-modules java.se`? Theo tài liệu Oracle, module `java.se` **không nằm trong tập root modules mặc định khi mã chạy trong unnamed module**. Có tên module trong JDK là chưa đủ; compiler và runtime phải **giải quyết** module đó. `--add-modules java.se` làm việc này một cách tường minh ở cả hai giai đoạn.

**Lưu ý:** Một bộ runtime được tạo bằng `jlink` có thể không chứa toàn bộ module Java SE. Nếu `java --list-modules` không liệt kê `java.se` hoặc module mà chương trình cần, thêm `--add-modules` không thể tạo ra module còn thiếu; cần dùng runtime/JDK có module đó.

## 6. Thư viện bên thứ ba trên module path

Module import vẫn dùng được từ ứng dụng **không có `module-info.java`** khi thư viện có tên module hợp lệ. Giả sử bạn đã có một JAR **modular** (hoặc automatic module có tên ổn định) của một thư viện, và kiểm tra được tên thật là `com.example.analytics`.

Đây là **mẫu lệnh**, không phải ví dụ có thể chạy ngay nếu chưa cài thư viện:

```java
import module com.example.analytics;

// Trong lớp Java ứng dụng, bạn có thể dùng tên ngắn
// của các kiểu public mà module com.example.analytics exports.
```

Thư viện ở thư mục `libs/`; ở bản JDK 24:

```bash
javac --enable-preview --release 24 \
  --module-path libs --add-modules com.example.analytics \
  -d out src/Client.java

java --enable-preview \
  --module-path libs --add-modules com.example.analytics \
  -cp out Client
```

Trên Windows PowerShell, nhập mỗi câu lệnh trên **một dòng** hoặc sử dụng cú pháp xuống dòng của PowerShell; dấu `\\` ở trên là ký tự nối dòng của shell POSIX, không phải của PowerShell.

Sang JDK 25+, bỏ `--enable-preview` và `--release 24` nếu không dùng tính năng preview khác, vẫn giữ `--module-path`, `--add-modules` và classpath của ứng dụng phù hợp.

Các bước cần kiểm tra trước khi áp dụng:

1. Tìm tên module thật bằng `jar --describe-module --file libs/ten-thu-vien.jar` hoặc tài liệu nhà cung cấp; **không suy ra** tên module từ tên file JAR.
2. Bảo đảm module hiển thị trên module path và có các package `exports`; `opens` chỉ dành cho truy cập phản chiếu, không thay thế `exports`.
3. Dùng `--add-modules com.example.analytics` nếu ứng dụng ở unnamed module và module trên module path không được giải quyết theo mặc định.
4. Cập nhật classpath/module path và phiên bản thư viện thống nhất giữa `javac`, `java`, IDE, CI và công cụ build.

Nếu thư viện **chỉ** nằm trên classpath thì không tồn tại tên module để dùng `import module com.example.analytics;`. Hãy dùng `import com.example.analytics.SomeType;` theo package thực tế. Với thư viện automatic module, tên suy ra có thể đổi khi tác giả thay JAR bằng explicit module; đối với dự án lâu dài nên dựa trên tên module được công bố và kiểm tra tương thích khi nâng cấp.

## 7. Xử lý xung đột tên kiểu

Nhập cùng lúc nhiều module có thể tạo ra các tên lớp trùng nhau. Trong JDK 24:

```java
import module java.base;
import module java.desktop;

// List<String> items; // Lỗi: java.util.List và java.awt.List cùng có tên List.
```

Có hai cách minh bạch để giải quyết:

**Cách A: nhập kiểu cụ thể, ưu tiên dùng cho dự án cần rõ ràng.**

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ChooseList {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        java.awt.List visualList = new java.awt.List();
        System.out.println(names.size() + visualList.getItemCount());
    }
}
```

Ở đây `java.util.List` được **single-type import** nên nó thắng các tên `List` do module import đưa vào; `java.awt.List` vẫn có thể gọi bằng tên đầy đủ.

**Cách B: nhập on-demand một package cụ thể.**

```java
import module java.base;
import module java.desktop;
import java.util.*;

public class ChooseList2 {
    List<String> names = List.of("A", "B");
}
```

Từ **JEP 494 ở JDK 24**, `import java.util.*;` được phép **shadow** tên cùng dạng đến từ `import module`. Quy tắc này cũng tiếp tục trong JEP 511 của JDK 25. Tuy nhiên, nếu đã có nhiều tên trùng đến từ các package cùng mức ưu tiên, hãy khai báo `import package.Type;` rõ ràng hoặc dùng tên đầy đủ thay vì dựa vào thứ tự khai báo.

Không nên dùng `import module java.se;` ở mọi file một cách máy móc: số lượng kiểu có cùng tên có thể tăng, và thay đổi xuất khẩu package ở các module có thể ảnh hưởng việc phân giải tên khi nâng cấp.

## 8. Quy trình xác minh và nâng cấp

### Trên JDK 24: kiểm tra cả preview và module graph

```bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
java --describe-module java.se
```

- Hai lệnh phiên bản phải hiển thị **24**.
- `--list-modules` cho biết module **có trong runtime image**, không có nghĩa mọi module trong danh sách đều đã được giải quyết cho chương trình.
- `--describe-module` giúp xem `exports` và `requires transitive` thực tế.
- Nếu dùng module import từ module path hoặc module `java.se`, hãy cấu hình giải quyết bằng `--add-modules` trong các lệnh biên dịch/chạy cần thiết.
- Với mã class đã biên dịch sử dụng preview Java 24, chạy `java --enable-preview`; với nguồn Java 24, dùng `java --enable-preview --source 24`.

### Khi chuyển lên Java 25+

| Nội dung | JDK 24 | JDK 25+ |
|---|---|---|
| Đặc tả | JEP 494 — **Second Preview** | JEP 511 — **chuẩn hóa** |
| Cú pháp nhập | `import module java.base;` | **Giữ nguyên** |
| Biên dịch | `javac --enable-preview --release 24 File.java` | `javac File.java` |
| Chạy class | `java --enable-preview File` | `java File` |
| Module ngoài default roots | Vẫn cần `--add-modules M` | **Vẫn cần** `--add-modules M` nếu module chưa được giải quyết |
| Phạm vi chức năng | Nhập tên các kiểu được xuất, cùng phụ thuộc transitive | **Giữ nguyên về cơ bản** |

Việc bỏ `--enable-preview` chỉ đúng khi **không còn dùng tính năng preview khác**. Khi dự án nâng từ Java 24 lên bản hiện hành, hãy biên dịch lại, kiểm thử, đối chiếu các module thực tế được giải quyết và kiểm tra hành vi library/module path. Không dựa vào việc chạy lại class file preview 24 trên JVM mới mà không biên dịch lại.

## 9. Lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `import module` bị báo preview disabled trên JDK 24 | Chưa bật preview khi biên dịch. | `javac --enable-preview --release 24 ...` hoặc chạy file với `java --enable-preview --source 24 ...`. |
| `module not found: java.se` hoặc không nhìn thấy kiểu khi nhập `java.se` | Module chưa được giải quyết hoặc runtime thiếu module. | Thêm `--add-modules java.se`; kiểm tra `java --list-modules`. |
| Module thư viện có trong `libs` nhưng không import được | JAR ở sai path, module chưa được giải quyết hoặc tên module nhầm. | Kiểm tra `jar --describe-module`, dùng `--module-path` và `--add-modules` nhất quán. |
| Không truy cập được `internal.Type` dù đã `import module M;` | Package không được `exports` đến module đang dùng hoặc kiểu không public. | Dùng API được module xuất ra; không coi module import là cách bỏ qua encapsulation. |
| `reference to List is ambiguous` | Có cả `java.util.List` và `java.awt.List` trong phạm vi. | `import java.util.List;` hoặc viết `java.util.List` và `java.awt.List` đầy đủ. |
| Ứng dụng chạy từ IDE nhưng terminal báo lỗi | Khác JDK, cờ preview, module path, classpath hoặc `--add-modules`. | Đồng bộ cấu hình biên dịch/chạy của từng môi trường và kiểm tra JDK thực tế. |
| JDK 25+ báo lỗi khi cố chạy `javac --enable-preview --release 24` | Preview chỉ có thể bật cho **phiên bản compiler hiện tại**. | Dùng compiler JDK 24 để bảo trì bản 24; khi nâng cấp, biên dịch lại trên JDK mới không cần preview cho module import. |

## 10. Bài tập tự kiểm tra

1. Biên dịch và chạy `ModuleImportsDemo.java` trên JDK 24 với preview. Bỏ dòng `import module java.base;` và quan sát những kiểu nào cần import tường minh.
2. Chạy `SqlImportsDemo.java` và xác nhận ba module `java.sql`, `java.logging`, `java.xml` được in đúng.
3. Dùng `java --describe-module java.sql` để xác nhận quan hệ `requires transitive`; giải thích vì sao một `import module java.sql;` dùng được kiểu của module khác.
4. Tạo tệp `SeImportsDemo.java` và thử bỏ `--add-modules java.se`; ghi lại chẩn đoán của JDK 24 trước khi thêm lại cờ.
5. Chạy `ChooseList.java` để giải thích vì sao `import java.util.List;` xử lý được xung đột tên.
6. Chuyển ví dụ `ModuleImportsDemo.java` sang JDK 25+ và bỏ cờ preview; giữ nguyên `import module java.base;`.

### Checklist hoàn thành

- [ ] Phân biệt được mã classpath/unnamed module với named module.
- [ ] Hiểu `import module` chỉ hỗ trợ sử dụng tên kiểu và tôn trọng `exports`/đồ thị `requires transitive`.
- [ ] Biết lúc nào cần thêm `--module-path` và `--add-modules`, nhất là với `java.se`.
- [ ] Xử lý được xung đột `List` giữa các package bằng import tường minh.
- [ ] Biên dịch đúng ví dụ JDK 24 với `--enable-preview --release 24`.
- [ ] Biết `import module` là tính năng chuẩn trên JDK 25+ (JEP 511), và có phương án nâng cấp phù hợp.

## Nguồn đối chiếu chính thức

1. [Oracle Java 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): ngữ nghĩa, ví dụ, xung đột kiểu và lưu ý `java.se` trong unnamed module.
2. [Java SE 24 — Đặc tả preview cho module import (JLS)](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): `exports`, `requires transitive`, shadowing và quy tắc import.
3. [Oracle Java 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cờ biên dịch/chạy preview và hạn chế khi đổi phiên bản.
4. [Oracle Java 24 — `java` launcher](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): chế độ chạy trực tiếp tệp nguồn, `--add-modules` và unnamed module.
5. [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): cú pháp chuẩn hóa từ Java 25.
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): ghi nhận JEP 511 trở thành tính năng vĩnh viễn trong Java 25.
7. [dev.java — Code on the Class Path: The Unnamed Module](https://dev.java/learn/organizing/modules/unnamed-module/): hành vi unnamed module, module resolution và root modules.
