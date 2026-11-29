# Cú pháp `import module` và phạm vi các package được export

> **Chương:** Import module  
> **Module học:** `JAVA_VERSION_JAVA24` — lựa chọn tính năng Java trên JDK mới, phân biệt API chuẩn với cơ chế phụ thuộc phiên bản, và đánh giá tác động khi nâng cấp.  
> **Mốc kiến thức:** 29/11/2026. **Module Import Declarations đã là cú pháp chuẩn từ Java 25** (JEP 511), sau vòng *Second Preview* trong Java 24 (JEP 494). Bài học ưu tiên cú pháp và quy tắc còn áp dụng trên Java 25–27; chỉ nhắc Java 24 để giải thích cách biên dịch và di chuyển mã cũ.

## 1. `import module` giải quyết vấn đề gì?

Một thư viện Java thường cung cấp nhiều package. Khi dùng các kiểu nằm ở nhiều package của cùng một module, mã nguồn phải viết nhiều `import`:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Stream;
import java.util.stream.Collectors;
```

Với Java 25+, có thể viết gọn:

```java
import module java.base;
```

Module `java.base` export các package `java.util`, `java.util.function` và `java.util.stream`, nên các kiểu công khai trong chúng có thể được gọi bằng tên ngắn. Cách viết này đặc biệt hữu ích cho ví dụ, công cụ nhỏ, chương trình thao tác nhiều package thuộc một module và một số nguồn dùng Java 24 API chuẩn như **Stream Gatherers** hoặc **Class-File API**.

Tuy nhiên, **`import module` là khai báo ở cấp mã nguồn để phân giải tên kiểu**, không phải lệnh nạp toàn bộ class vào RAM, không tự động mở quyền truy cập các package nội bộ và không thay thế cấu hình phụ thuộc module. Một chương trình dùng rất nhiều module cũng không mặc nhiên dễ đọc hơn khi nhập tất cả bằng `import module`.

### 1.1. Trạng thái qua các bản JDK

| Phiên bản Java | JEP | Trạng thái của `import module` | Tác động đến mã nguồn |
|---|---|---|---|
| Java 23 | [JEP 476](https://openjdk.org/jeps/476) | First Preview | Chỉ dùng theo quy trình preview của Java 23. |
| Java 24 | [JEP 494](https://openjdk.org/jeps/494) | **Second Preview** | Cần bật `--enable-preview` với trình biên dịch/runtime Java 24; quy tắc ưu tiên package import và khả năng import toàn bộ Java SE qua `java.se` được bổ sung ở vòng này. |
| **Java 25 trở lên** | [JEP 511](https://openjdk.org/jeps/511) | **Chuẩn, được đặc tả trong JLS §7.5.5** | Dùng `import module` không cần `--enable-preview` riêng cho tính năng này; vẫn cần giải quyết module readability và các tên kiểu trùng nhau. |

Nếu ứng dụng vẫn có baseline Java 24, xem đó là **phụ thuộc preview của một phiên bản cũ**. Với mã đang phát triển mới, ưu tiên bản JDK còn được hỗ trợ và cú pháp đã chuẩn ở Java 25+ thay vì xây dựng đường triển khai mới trên preview Java 24.

## 2. Cú pháp và ba khái niệm thường bị nhầm

Khai báo có dạng:

```java
import module <ten.module>;
```

Ví dụ hợp lệ:

```java
import module java.base;
import module java.sql;
import module java.xml;
```

`ten.module` phải là **tên module có thể đọc được** từ module hiện tại (được JPMS nhận diện), chẳng hạn `java.base`, chứ không phải tên một package, thư mục hay tên file JAR tùy ý.

| Cú pháp | Phạm vi | Điều nó **không** làm |
|---|---|---|
| `import java.util.List;` | Nhập một kiểu cụ thể, dùng tên ngắn `List`. | Không nhập các kiểu còn lại trong `java.util`. |
| `import java.util.*;` | Nhập theo nhu cầu các kiểu truy cập được trong package `java.util`. | Không tự mở rộng sang `java.util.stream` hoặc `java.util.function`; `*` không duyệt package con. |
| `import module java.base;` | Nhập theo nhu cầu kiểu công khai của **mọi package được export thích hợp** bởi `java.base` (và các phần công khai được chuyển tiếp theo quy tắc bên dưới). | Không nhập package ẩn, không nhập phương thức/biến `static`, không cấp thêm quyền đọc module. |
| `requires java.sql;` trong `module-info.java` | Khai báo **phụ thuộc/readability** của một named module. | Không làm cho `Connection` thành tên ngắn trong các file Java; vẫn cần `import` hoặc tên đầy đủ. |
| `exports com.acme.api;` trong `module-info.java` | Cho module khác truy cập các kiểu `public` của package được export. | Không tự thêm import vào mã của module sử dụng. |
| `opens com.acme.internal;` trong `module-info.java` | Cấp quyền truy cập phản chiếu sâu theo các quy tắc JPMS. | Không tương đương `exports` để mã nguồn bên ngoài dùng trực tiếp các kiểu đó. |

### 2.1. Chính xác những kiểu nào được nhập?

Theo Java Language Specification (JLS) §7.5.5, `import module M;` nhập **theo nhu cầu (*on demand*)** các **class và interface top-level có mức truy cập `public`** nằm trong:

1. Các package mà module `M` **export cho module hiện tại**.
2. Các package được export phù hợp từ các module mà module hiện tại đọc được **do đọc `M`** qua chuỗi phụ thuộc **`requires transitive`**.

Enum, record và annotation interface `public` cũng thuộc các loại class/interface của Java. Trái lại, các kiểu package-private, các package không export, các package chỉ `opens`, cũng như member/field/method `static` không trở thành tên có thể dùng trực tiếp chỉ nhờ khai báo module import.

Ví dụ:

```java
import module java.base;

class Example {
    // List là public interface thuộc java.util, được java.base export.
    List<String> items = List.of("Java", "Stream");

    void demo() {
        // Dùng tên class Collections vì class được import:
        var empty = Collections.emptyList();

        // Không thể chỉ viết emptyList() nếu thiếu import static:
        // var broken = emptyList();  // cannot find symbol
    }
}
```

Nếu muốn viết trực tiếp `emptyList()`, cần `import static java.util.Collections.emptyList;` hoặc một cách tham chiếu hợp lệ khác. Khi dùng tên kiểu có dấu chấm đầy đủ, chẳng hạn `java.util.List`, bản thân import không cần thiết.

### 2.2. Phạm vi tên được nhập: chỉ trong compilation unit

Một `import module` có hiệu lực trong **đơn vị biên dịch chứa khai báo đó**: thông thường là đúng file `.java` đang sử dụng. Khai báo trong `A.java` không làm `List` tự động thành tên ngắn trong `B.java`, ngay cả khi hai file ở cùng package.

```java
// A.java
import module java.base;
class A {
    List<String> names;
}
```

```java
// B.java — một compilation unit khác
class B {
    java.util.List<String> names; // dùng tên đầy đủ nên vẫn hợp lệ
}
```

`B.java` có thể thêm `import module java.base;` hoặc `import java.util.List;` nếu muốn dùng tên `List`. Khai báo module import cũng có thể xuất hiện trong một số compilation unit đặc biệt như `module-info.java` và `package-info.java`, nhưng vẫn phải tuân theo ngữ nghĩa import và readability.

## 3. Package được export quyết định phạm vi `import module`

### 3.1. `exports` công khai, `exports ... to` và `opens`

Xét mô hình minh họa (các module/package giả định do dự án tự định nghĩa):

```java
// module-info.java của module shop.api
module shop.api {
    exports shop.api;
    exports shop.partner to shop.client;
    opens shop.runtime;

    requires transitive shop.model;
    requires shop.impl;
}
```

```java
// module-info.java của module shop.client
module shop.client {
    requires shop.api;
}
```

Giả sử `shop.model` export package `shop.model`, còn `shop.impl` export `shop.impl`. Trong file Java thuộc module `shop.client`:

```java
package shop.client;
import module shop.api;

// Các tên kiểu public từ shop.api, shop.partner và shop.model
// có thể được phân giải bằng tên ngắn nếu không trùng tên.
```

| Package trong mô hình | Cơ chế trong module `shop.api` | Có được đưa vào tập kiểu `import module shop.api` từ `shop.client`? |
|---|---|---|
| `shop.api` | `exports shop.api;` | **Có**, với các kiểu top-level `public`. |
| `shop.partner` | `exports shop.partner to shop.client;` | **Có**, vì module nhập chính là đối tượng được phép. |
| `shop.runtime` | `opens shop.runtime;` | **Không**, vì chỉ `opens` không phải `exports`. |
| `shop.model` | Đến từ `requires transitive shop.model;` và module con export package đó | **Có**, do phụ thuộc được chuyển tiếp. |
| `shop.impl` | Chỉ `requires shop.impl;` | **Không được nhập theo module import trên**, vì phụ thuộc thường không tự chuyển tiếp tên kiểu tới `shop.client`. |
| Package riêng của `shop.api` không export | Không xuất hiện trong `exports` | **Không**, dù bên trong có class `public`. |

Khả năng import package `shop.partner` là **phụ thuộc module đích**: một module khác không nằm trong `to shop.client` sẽ không được nhập các kiểu đó chỉ bằng cách thêm `import module shop.api;`. Không khắc phục bằng `--add-exports` trong mã sản xuất vì như vậy dựa vào việc phá giới hạn đóng gói của thư viện.

### 3.2. Vì sao `requires transitive` làm mở rộng phạm vi import?

Với đồ thị:

```mermaid
flowchart LR
    CLIENT["shop.client"] -->|"requires"| API["shop.api"]
    API -->|"requires transitive"| MODEL["shop.model"]
    API -->|"requires"| IMPL["shop.impl"]
    API -->|"exports"| PUB["shop.api (package)"]
    API -->|"exports ... to shop.client"| PART["shop.partner (package)"]
    MODEL -->|"exports"| TYPES["shop.model (package)"]
```

Khi module `shop.client` **đọc** `shop.api`, phụ thuộc `requires transitive` của `shop.api` làm `shop.client` tiếp tục đọc `shop.model`. Do đó các package của `shop.model` được export phù hợp cũng nằm trong phạm vi module import `shop.api`. Chỉ có `requires shop.impl` thì `shop.client` không có quyền đọc module `shop.impl` do nhánh này.

Chú ý: `requires transitive` có thể lan qua nhiều lớp, nhưng **không** có nghĩa “import toàn bộ dependency tree”. Ở mỗi bước, vẫn phải kiểm tra điều kiện module readability, package export, đối tượng của qualified export và khả năng truy cập kiểu.

## 4. Ví dụ thực tế với các module Java tiêu chuẩn

### 4.1. `java.base`: dùng Stream Gatherers và Collection mà không liệt kê package

File `BaseImportDemo.java`:

```java
import module java.base;

public class BaseImportDemo {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(batches);
        // [[1, 2], [3, 4], [5]]
    }
}
```

`List` đến từ `java.util`, còn `Stream` và `Gatherers` từ `java.util.stream`. Cả hai package được `java.base` export, nên có thể dùng tên ngắn. `Stream Gatherers` là API **chuẩn từ JDK 24**, do đó ví dụ này không cần preview để sử dụng Gatherers khi chạy trên Java 25+.

Trên **JDK 25 hoặc mới hơn**:

```bash
javac --release 25 BaseImportDemo.java
java BaseImportDemo
```

Nếu đang **nghiên cứu Java 24 với đúng JDK 24**, cú pháp import module khi đó vẫn là preview:

```bash
javac --enable-preview --release 24 BaseImportDemo.java
java --enable-preview BaseImportDemo
```

Không được giả định rằng `--release 24` chạy từ `javac` Java 25/27 sẽ cho phép bật lại preview của Java 24: **`--enable-preview` chỉ áp dụng cho release của chính compiler đang chạy**. Khi chuyển mã lên JDK 25+, biên dịch với mức release mới và bỏ preview flag nếu chương trình không còn sử dụng tính năng preview khác.

### 4.2. `java.sql`: bao gồm cả package đến từ module đọc được gián tiếp

Module `java.sql` export package `java.sql` và khai báo các phụ thuộc chuyển tiếp tới module như `java.logging`, `java.xml`. Vì vậy một câu `import module java.sql;` có thể làm các tên sau khả dụng:

| Kiểu | Package nguồn | Vì sao khả dụng? |
|---|---|---|
| `Connection` | `java.sql` | Được chính `java.sql` export. |
| `Logger` | `java.util.logging` | `java.logging` được `java.sql` đọc qua `requires transitive`; package được export. |
| `Document` | `org.w3c.dom` | `java.xml` được đọc qua `requires transitive`; package được export. |

File `SqlImportsDemo.java`:

```java
import module java.sql;

public class SqlImportsDemo {
    Connection connection;
    Logger logger;
    Document document;

    public static void main(String[] args) {
        System.out.println("All three type names are accessible");
    }
}
```

```bash
javac --release 25 SqlImportsDemo.java
java SqlImportsDemo
```

Ví dụ này kiểm tra **khả năng phân giải tên kiểu khi biên dịch**; nó không tạo kết nối JDBC. Để truy cập cơ sở dữ liệu thật còn cần JDBC driver, URL, thông tin đăng nhập, quản lý tài nguyên và cấu hình module/classpath phù hợp.

### 4.3. `java.se`: module tổng hợp không trực tiếp export package

Module `java.se` có vai trò **aggregator**: bản thân nó không export package, nhưng có `requires transitive` đến các module Java SE, bao gồm `java.base` từ JDK 24. Vì vậy:

```java
import module java.se;

public class SeImportDemo {
    XPathFactory factory = XPathFactory.newInstance();
}
```

Cho phép tham chiếu `XPathFactory` từ package `javax.xml.xpath` của module `java.xml`. Với chương trình **không có `module-info.java` (unnamed module)**, `java.se` **không thuộc nhóm root module mặc định**. Do đó lệnh có thể cần thêm `--add-modules`:

```bash
javac --release 25 --add-modules java.se SeImportDemo.java
```

Nếu ứng dụng chạy từ classpath và cần các module được giải quyết tương ứng khi chạy, dùng cấu hình module thích hợp như `java --add-modules java.se ...`. Cú pháp gọn không làm biến mất vấn đề giải quyết module.

**Không nên dùng `import module java.se;` như mặc định cho mọi file lớn**: nó mở rộng tập kiểu ứng viên, làm tăng nguy cơ trùng tên (`List`, `Label`, `Element`, ...) và khiến người đọc khó xác định một kiểu đến từ package nào.

## 5. Tên kiểu trùng nhau: quy tắc ưu tiên và cách khắc phục

Module import hoạt động **on demand**, vì vậy nhập một module rộng không nhất thiết tạo lỗi tức thì. Lỗi xuất hiện khi tham chiếu một **tên đơn không xác định được duy nhất**.

### 5.1. Ví dụ xung đột `List`

File `AmbiguousList.java` dưới đây cố tình gây lỗi biên dịch trên Java 25+:

```java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List value;
}
```

`java.base` export `java.util.List` (interface), còn `java.desktop` export `java.awt.List` (class). Vì cùng tên `List`, compiler không tự biết kiểu nào đúng.

**Cách sửa bằng single-type import**:

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class AmbiguousList {
    List<String> names = List.of("A", "B");
    java.awt.List awtList = new java.awt.List();
}
```

`import java.util.List;` được ưu tiên hơn tên `List` do các module import đem vào. Nếu muốn cả hai kiểu, dùng tên đầy đủ cho kiểu thứ hai là cách đọc rõ ràng.

### 5.2. Ngay trong một module cũng có thể trùng tên

`import module java.desktop;` nhập kiểu `Element` từ cả `javax.swing.text.Element` và `javax.swing.text.html.parser.Element`. Nếu chỉ ghi `Element`, compiler báo nhập nhằng. Đây không phải lỗi “module import không hoạt động”, mà là hai kiểu `public` khác nhau được export có **cùng simple name**.

Một ví dụ khác khi nhập `java.base` và `java.desktop`: `Label` có thể chỉ `java.lang.classfile.Label` (Class-File API chuẩn từ JDK 24) hoặc `java.awt.Label`. Cần nhập cụ thể đúng kiểu hoặc gọi bằng tên đầy đủ.

### 5.3. Thứ tự ưu tiên khi nhiều kiểu cùng tên

Theo JLS §6.4.1 và §7.5:

| Nguồn của tên | Quan hệ với `import module` | Hướng xử lý |
|---|---|---|
| Kiểu top-level cùng package hoặc kiểu trong phạm vi gần hơn | Có thể che khuất tên được module import theo quy tắc scope/shadowing. | Xác định type thực sự mà compiler chọn; viết tên đầy đủ khi cần. |
| `import java.util.List;` | Single-type import che tên `List` từ module import. | **Nên dùng** khi cần lựa chọn dứt khoát một kiểu. |
| `import java.util.*;` | Type-import-on-demand có thể che tên cùng tên đến từ module import. | Hữu ích khi ưu tiên một package rõ ràng; tránh nhập nhiều package wildcard trùng tên. |
| `import static SomeType.*;` | Static-import-on-demand cho **kiểu thành viên static** cũng có quy tắc che kiểu trùng tên từ module import. | Xem tính rõ ràng của tên và chọn single-type import khi cần. |
| `java.lang.*` implicit trong file Java thông thường | Các kiểu thuộc `java.lang` được ưu tiên theo quy tắc import-on-demand trước kiểu trùng từ module import. | Không giả định `import module` sẽ thay thế nghĩa của tên quen thuộc từ `java.lang`. |
| Hai `import module` cùng đem vào hai kiểu khác nhau có cùng tên | Không có “module nào khai báo sau thì thắng”. | Thêm import cụ thể hoặc dùng tên đầy đủ. |

Lặp `import module java.base;` hai lần không làm nhập thêm kiểu: khai báo trùng module là thừa và được xem như một lần nhập.

## 6. `import module` và `requires` trong dự án JPMS thật

**Khác biệt cốt lõi:** `requires` điều khiển **khả năng đọc module**; `import module` cho phép dùng **tên kiểu ngắn** từ module đã đọc được. Nếu named module của bạn chưa đọc được `M`, thêm `import module M;` **không tự tạo dependency**. JLS yêu cầu module được import phải đọc được từ module hiện tại; nếu không, đó là lỗi compile.

Ví dụ cấu trúc thư mục:

```text
src/
  com.example.report/
    module-info.java
    com/example/report/App.java
```

File `src/com.example.report/module-info.java`:

```java
module com.example.report {
    requires java.sql;
}
```

File `src/com.example.report/com/example/report/App.java`:

```java
package com.example.report;

import module java.sql;

public class App {
    Connection database;
    Logger log;
    Document xml;

    public static void main(String[] args) {
        System.out.println("Named module can read java.sql");
    }
}
```

Biên dịch và chạy trên JDK 25+ (lệnh từ thư mục chứa `src`):

```bash
javac --release 25 -d mods/com.example.report \
  src/com.example.report/module-info.java \
  src/com.example.report/com/example/report/App.java

java --module-path mods -m com.example.report/com.example.report.App
```

Đây là dự án modular: `requires java.sql;` trong `module-info.java` tạo quan hệ đọc, sau đó `import module java.sql;` làm `Connection`, `Logger`, `Document` trở thành tên ngắn theo các export/transitive dependency tương ứng.

Nếu dùng PowerShell, nhập lệnh `javac` trên **một dòng** hoặc dùng dấu tiếp dòng phù hợp với shell; ký tự `\` trên đây minh họa cách xuống dòng của shell POSIX. Có thể kiểm tra đồ thị và các package export trên runtime đang dùng bằng:

```bash
java --describe-module java.sql
java --describe-module java.base
java --list-modules
```

Với module của thư viện ngoài JDK, cần khai báo đúng `--module-path` ở thời điểm biên dịch/chạy; nếu chương trình thuộc unnamed module và module ngoài JDK chưa được root, có thể cần `--add-modules ten.module`. Không dùng `--add-exports` để coi package nội bộ là API công khai.

## 7. Chọn mức Java và kiểm thử tương thích

### 7.1. Lựa chọn câu lệnh biên dịch

| Mục tiêu | Lệnh mẫu | Điều cần nhớ |
|---|---|---|
| Biên dịch cú pháp chuẩn cho Java 25 | `javac --release 25 BaseImportDemo.java` | Cần `javac` hỗ trợ target 25; không phải bật preview chỉ để dùng module import. |
| Biên dịch source `import module` trên **đúng JDK 24** | `javac --enable-preview --release 24 BaseImportDemo.java` | Java 24 là Second Preview; chạy chương trình preview cùng JDK 24 và cờ `--enable-preview`. |
| Kiểm soát phụ thuộc module `java.se` trong unnamed module | `javac --release 25 --add-modules java.se SeImportDemo.java` | `java.se` không phải root module mặc định của unnamed module. |
| Phát hiện lỗi cú pháp/tùy chọn và cảnh báo khi nâng JDK | `javac --release 25 -Xlint:all BaseImportDemo.java` | Lint là bước kiểm tra bổ sung; compile thành công chưa chứng minh runtime tương thích. |
| Liệt kê API đã export của module | `java --describe-module java.sql` | Đối chiếu `exports`, `requires transitive`, `opens` trên JDK đang chạy. |

Chú ý khi dự án phải hỗ trợ Java 21 hoặc các JDK cũ hơn: `import module` không tồn tại ở những baseline đó. Với thư viện dùng chung cần hỗ trợ JDK trước 25, **single-type import** và **package import** vẫn là lựa chọn ổn định, dễ hiểu và độc lập với module import. Việc có thể biên dịch nguồn trên JDK 25 không có nghĩa `.class` target 25 chạy được trên runtime Java 21 hoặc Java 24.

### 7.2. Các bài kiểm thử có giá trị trước khi nâng cấp

1. **Biên dịch trên release đích:** đặt rõ `--release`, xem phiên bản `javac`/JDK, kiểm tra lỗi “module is not read”, “module not found”, tên kiểu trùng và API không xuất hiện trong runtime mục tiêu.
2. **Kiểm tra module graph:** đối chiếu `module-info.java`, các export có `to ...`, các phụ thuộc `requires transitive` và cách module được giải quyết từ module path.
3. **Đo độ tương thích thực tế:** chạy unit/integration tests trên bản JDK và bản phân phối dự kiến triển khai; kiểm tra cả reflection, service loading, native libraries, runtime image đã đóng gói bằng `jlink`.
4. **Kiểm tra thư viện liên quan:** nếu dùng Stream Gatherers, Class-File API, virtual threads, AOT hoặc ML-KEM/ML-DSA, đánh giá riêng tính tương thích của các API/JVM này. `import module` **chỉ** thay cách viết tên kiểu nên không thể tự cải thiện throughput, thời gian khởi động hay tính bảo mật.
5. **Giữ độ rõ nghĩa của source:** với module có nhiều tên trùng, thêm single-type import hoặc tên đầy đủ thay vì cố gắng giữ duy nhất một dòng `import module`.

### 7.3. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có khả năng cao | Cách sửa |
|---|---|---|
| `'module' not expected` hoặc lỗi cú pháp gần `import module` | Baseline ngôn ngữ quá cũ, hoặc Java 24 chưa bật preview. | Dùng compiler Java 25+ với `--release` tương ứng; nếu buộc dùng JDK 24 thì bật preview trên chính JDK 24. |
| `module ... is not read` | Named module không `requires` module được import, hoặc module không được giải quyết trong graph. | Kiểm tra `module-info.java`, `requires`, `--module-path`, `--add-modules` theo loại dự án. |
| `module not found: ...` | Sai tên module, thiếu JAR/module hoặc runtime image đã lược bỏ module. | Dùng `java --list-modules`, `java --describe-module` và kiểm tra module path. |
| `cannot find symbol` cho kiểu nằm trong module đã import | Kiểu không `public`, package không được export cho module hiện tại, hoặc kiểu thuộc package không có trong tập transitive exports. | Dùng API công khai hoặc import module chính xác; không dựa vào internal package. |
| `reference to List is ambiguous` | Cùng tên kiểu được export từ nhiều package/module. | Thêm `import java.util.List;` hoặc dùng tên đầy đủ. |
| Mã chạy trong classpath nhưng fail khi chuyển sang named module | Named module phải khai báo readable dependencies và tuân theo export; quan hệ được giải quyết khác unnamed module. | Thêm `requires` phù hợp, chạy với module path và kiểm thử module graph. |
| `import module java.se;` báo không đọc được module trong chương trình classpath | `java.se` không được mặc định đưa vào nhóm root modules của unnamed module. | Thêm `--add-modules java.se` vào cấu hình biên dịch/chạy phù hợp. |
| Cờ preview Java 24 vẫn còn sau khi nâng Java 25+ | Cấu hình build giữ lại đường phát triển cũ. | Bỏ preview flag nếu chỉ dùng tính năng đã chuẩn, biên dịch lại đúng target và kiểm tra các preview còn lại riêng biệt. |

## 8. Bài tập củng cố

**Bài 1 — Phân tích phạm vi export:** Với ví dụ `shop.api` ở mục 3, hãy giải thích vì sao `shop.partner` và `shop.model` được nhập vào `shop.client`, còn `shop.runtime` và `shop.impl` thì không. Sau đó đổi `requires transitive shop.model;` thành `requires shop.model;` và dự đoán tác động đến tên kiểu dùng trong `shop.client`.

**Bài 2 — Kiểm chứng Java SE:** Biên dịch `BaseImportDemo.java` với Java 25+ và xem kết quả của Gatherers. Đổi `import module java.base;` thành các package import riêng cho `List`, `Stream`, `Gatherers`; kiểm tra tính đúng đắn của kết quả không đổi.

**Bài 3 — Giải quyết tên trùng:** Thử `AmbiguousList.java` trước và sau khi thêm `import java.util.List;`. Sau đó thêm cả `import module java.desktop;` và tìm ví dụ thực tế với tên `Label`; dùng tên đầy đủ để không còn nhập nhằng.

**Bài 4 — Named module vs unnamed module:** Chạy `SqlImportsDemo.java` như chương trình thông thường, rồi thực hành cấu trúc `com.example.report` ở mục 6. Hãy chỉ ra file chứa `requires`, file chứa `import module` và giải thích vì sao hai khai báo không thay thế nhau.

## 9. Kết luận áp dụng

`import module M;` là cú pháp Java đã **chuẩn từ JDK 25** giúp rút gọn các import kiểu khi một module cung cấp API qua nhiều package. Phạm vi chính xác phụ thuộc vào **package được export**, quyền đọc module, **qualified exports** và các phụ thuộc **`requires transitive`**. Khai báo này nhập kiểu top-level `public` theo nhu cầu, không cấp quyền truy cập package nội bộ và không thay cho `requires` của JPMS.

Đối với hệ thống đang nâng cấp từ Java 24, hãy bỏ cách phụ thuộc preview khi chuyển lên JDK 25+ và giữ kiểm thử biên dịch/runtime theo đúng baseline. Với mã dài hạn, sử dụng module import nơi nó làm giảm các dòng import mà vẫn rõ nguồn gốc kiểu; khi có xung đột tên hoặc cần hỗ trợ JDK cũ, import cụ thể vẫn là lựa chọn tốt.

## 10. Nguồn chính thức và hướng đọc tiếp

1. [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — trạng thái lịch sử của Java 24.
2. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — tính năng chuẩn từ Java 25.
3. [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — ví dụ `java.base`, `java.sql`, `java.se` và tên trùng.
4. [Java Language Specification, Java SE 25 — §7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) — cú pháp và điều kiện chính xác về phạm vi import.
5. [Java Language Specification, Java SE 25 — §6.4.1 Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1) — thứ tự ưu tiên giữa package import và module import.
6. [Oracle Java SE 27 — Java Language Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html) — tham chiếu đặc tả phát hành mới hơn (2026).
7. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận chuyển từ preview ở Java 23–24 sang chuẩn ở Java 25.
8. [Oracle JDK 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--add-modules`, `--module-path`.
9. [Oracle Java SE 24 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — đối chiếu thao tác trên đúng JDK 24 khi di chuyển mã cũ.

> **Lưu ý phiên bản:** Các lệnh ở trên là ví dụ dành cho JDK tương ứng, không phải lời khuyên giữ JDK 24 preview trong môi trường sản xuất hiện nay. Khi dùng JDK hoặc vendor khác, đối chiếu `java --version`, `javac --version` và danh sách module thực tế trước khi triển khai.
