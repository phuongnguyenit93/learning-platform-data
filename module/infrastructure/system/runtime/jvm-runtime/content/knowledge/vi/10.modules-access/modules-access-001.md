# Module runtime và sự khác biệt với classpath truyền thống

## 1. Vì sao Java cần hệ thống module?

Trong nhiều năm, ứng dụng Java tổ chức mã bằng package và phân phối thư viện dưới dạng JAR. Khi chạy chương trình, JVM nhận danh sách thư mục và JAR qua **classpath**. Cách này đơn giản và tương thích rộng, nhưng khi ứng dụng lớn lên, nó bộc lộ một số vấn đề:

- **Phụ thuộc khó mô tả:** một JAR có thể cần nhiều thư viện khác nhưng thông tin đó thường nằm trong tài liệu, build script hoặc được suy ra khi chạy.
- **Phạm vi truy cập quá rộng:** nếu một JAR nằm trên classpath, các lớp công khai trong đó thường có thể được mã ở nơi khác sử dụng, kể cả những package vốn chỉ được xem là chi tiết nội bộ.
- **Xung đột package và phiên bản:** nhiều JAR có thể chứa các lớp thuộc cùng package hoặc cùng một thư viện ở nhiều phiên bản. Kết quả phụ thuộc vào thứ tự classpath và cách class loader tìm lớp.
- **Thiếu ranh giới ở cấp ứng dụng:** package kiểm soát truy cập ở cấp package, còn JAR chỉ là đơn vị đóng gói. Không có khai báo chuẩn để nói package nào là API công khai của một thư viện và package nào phải được giữ kín.
- **Lỗi phụ thuộc thường xuất hiện muộn:** một số vấn đề chỉ lộ ra khi JVM nạp lớp hoặc khi một nhánh chức năng được thực thi.

Java Platform Module System (JPMS), được đưa vào Java 9, bổ sung một lớp tổ chức và kiểm soát truy cập ở cấp **module**. Module gom các package, khai báo phụ thuộc và công bố rõ những package mà module khác được phép sử dụng. JVM vẫn nạp và thực thi bytecode như trước; JPMS bổ sung cơ chế xác định module, giải quyết đồ thị phụ thuộc và thực thi ranh giới truy cập ở thời điểm biên dịch lẫn thời gian chạy.

Trong chương **Module và truy cập**, cần phân biệt ba khái niệm:

- **Package** tổ chức namespace và hỗ trợ kiểm soát truy cập ở cấp lớp.
- **JAR** là định dạng đóng gói các lớp và tài nguyên.
- **Module** là đơn vị có danh tính, ranh giới package, khai báo phụ thuộc và chính sách truy cập.

Một module có thể được đóng gói trong JAR, nhưng JAR tự nó không đồng nghĩa với một named module. Một JAR có thể là explicit module nếu chứa `module-info.class`, automatic module khi đặt trên module path mà không có descriptor, hoặc chỉ là một phần của unnamed module khi đặt trên classpath.

## 2. Module được nhận diện và chạy như thế nào?

Một **named module** có tên ổn định và khai báo trong tệp `module-info.java`. Khi biên dịch, compiler tạo ra `module-info.class` cùng bytecode của các lớp. Khi chạy, JVM đọc module descriptor để biết module cần những module nào và package nào được xuất ra ngoài.

Cấu trúc tối thiểu:

```text
src/
└── com.acme.greetings/
    ├── module-info.java
    └── com/
        └── acme/
            └── greetings/
                └── Greeting.java
```

Tệp `module-info.java` nằm ở gốc source của module, cùng cấp với các package:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

Lớp API:

```java
package com.acme.greetings;

public class Greeting {
    public String message() {
        return "Hello from a named module";
    }
}
```

Tên module là `com.acme.greetings`; tên này không bắt buộc phải trùng với tên JAR. Tên package là `com.acme.greetings`. Dòng `exports` cho phép mã ở module khác truy cập các kiểu public trong package đó, với điều kiện module gọi có quyền đọc module này.

Khi khởi chạy ứng dụng modular, JVM thực hiện các bước khái quát:

1. **Tìm module:** xác định module gốc và các module có thể dùng trên module path hoặc trong runtime image.
2. **Giải quyết phụ thuộc:** đọc các directive `requires`, xây dựng tập module cần thiết và kiểm tra các ràng buộc của đồ thị.
3. **Tạo cấu hình module:** xác định module nào đọc được module nào, package nào được export hoặc open.
4. **Nạp lớp và thực thi:** class loader nạp lớp, verifier kiểm tra bytecode và JVM thực thi như thông thường; JIT, GC và các thành phần runtime khác tiếp tục hoạt động.

Đây là mô hình ở mức khái quát. Cơ chế nạp lớp vẫn do class loader đảm nhiệm; JPMS gắn thêm danh tính module và quy tắc truy cập vào các package, lớp và class loader tương ứng.

## 3. Module path và classpath khác nhau ở đâu?

Classpath và module path đều giúp runtime tìm bytecode, nhưng chúng diễn đạt hai mô hình tổ chức khác nhau.

| Khía cạnh | Classpath truyền thống | Module path |
|---|---|---|
| Đơn vị tổ chức ở runtime | Các lớp được đặt trong unnamed module của class loader tương ứng | Các named module hoặc automatic module |
| Khai báo phụ thuộc | Thường nằm trong build tool, manifest hoặc tài liệu | Khai báo bằng `requires` trong module descriptor |
| Công bố API | Chủ yếu dựa trên `public`, package và quy ước | Dùng `exports` để công bố package |
| Phản chiếu sâu | Ít bị giới hạn bởi ranh giới module trong mô hình classpath | Cần package được `opens` hoặc quyền mở tương ứng |
| Giải quyết phụ thuộc | Class loader tìm lớp theo classpath; xung đột có thể phụ thuộc thứ tự | Module system giải quyết đồ thị module trước khi ứng dụng chạy |
| Package trùng giữa các thư viện | Có thể cùng tồn tại trên classpath và gây hành vi khó đoán | Các named module trong cùng một module layer không được chia sẻ cùng package |
| Tương thích thư viện cũ | Là mô hình tự nhiên của JAR cũ | Có thể dùng automatic module hoặc đưa lên classpath theo chiến lược chuyển đổi |

### 3.1. Classpath: một không gian truy cập rộng

Ví dụ ứng dụng không dùng module descriptor:

```text
legacy-app/
├── app.jar
├── lib/
│   ├── commons-text.jar
│   └── json-library.jar
└── ...
```

Chạy chương trình:

```bash
java -cp "app.jar:lib/*" com.acme.app.Main
```

Trên Windows, dấu phân cách các phần tử classpath là dấu chấm phẩy:

```powershell
java -cp "app.jar;lib/*" com.acme.app.Main
```

Các lớp trên classpath thuộc **unnamed module** của class loader định nghĩa chúng. Unnamed module không có tên khai báo và không có module descriptor do ứng dụng cung cấp. Mô hình này thuận tiện cho ứng dụng cũ: thêm JAR vào classpath thường đủ để JVM tìm thấy lớp.

Tuy nhiên, classpath không biểu đạt rõ ràng rằng thư viện A phụ thuộc thư viện B, hoặc chỉ package nào của A được coi là API ổn định. Nếu hai JAR có cùng tên lớp, class loader có thể chọn lớp đầu tiên tìm thấy theo thứ tự tìm kiếm. Nếu nhiều JAR cùng chứa các lớp thuộc một package, các lớp đó có thể cùng xuất hiện trong một package ở mô hình classpath, khiến việc xác định nguồn gốc và tính nhất quán của package khó kiểm soát.

### 3.2. Module path: một đồ thị phụ thuộc có khai báo

Giả sử có hai module:

- `com.acme.greetings` cung cấp API chào hỏi.
- `com.acme.app` sử dụng API đó.

Cấu trúc mã nguồn:

```text
src/
├── com.acme.greetings/
│   ├── module-info.java
│   └── com/acme/greetings/Greeting.java
└── com.acme.app/
    ├── module-info.java
    └── com/acme/app/Main.java
```

Descriptor của thư viện:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

Descriptor của ứng dụng:

```java
module com.acme.app {
    requires com.acme.greetings;
}
```

Lớp chạy ứng dụng:

```java
package com.acme.app;

import com.acme.greetings.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeting().message());
    }
}
```

Biên dịch tất cả module vào thư mục `out`:

```bash
javac --module-source-path src -d out \
  -m com.acme.greetings,com.acme.app
```

Trên PowerShell, có thể viết lệnh trên một dòng:

```powershell
javac --module-source-path src -d out -m com.acme.greetings,com.acme.app
```

Chạy ứng dụng:

```bash
java --module-path out -m com.acme.app/com.acme.app.Main
```

Cú pháp `-m module/main-class` chỉ rõ module chứa lớp main và tên lớp main. Module system đọc descriptor của `com.acme.app`, thấy `requires com.acme.greetings`, sau đó giải quyết module thư viện. Nếu bỏ `requires`, mã trong ứng dụng không có quan hệ đọc module được khai báo và việc biên dịch tham chiếu API của thư viện sẽ thất bại.

## 4. Các directive quyết định ranh giới module

Module descriptor không chỉ liệt kê thư viện. Nó mô tả quan hệ đọc, package công khai và khả năng truy cập qua reflection.

### 4.1. `requires`: khai báo phụ thuộc

```java
module com.acme.order {
    requires com.acme.customer;
}
```

Module `com.acme.order` cần đọc module `com.acme.customer`. Module system dùng quan hệ này khi xây dựng đồ thị module.

Hai biến thể thường gặp:

- `requires transitive module.name;` cho biết module phụ thuộc này là một phần của API mà module hiện tại truyền ra cho các module phụ thuộc nó. Module đọc module hiện tại cũng có thể đọc module được khai báo transitive.
- `requires static module.name;` khai báo phụ thuộc cần có khi biên dịch nhưng có thể không cần hiện diện trong cấu hình runtime. Nếu mã thực tế cần lớp đó khi chạy, việc thiếu module vẫn có thể gây lỗi.

Không nên thêm `requires` chỉ vì một JAR có mặt trong thư mục thư viện. Chỉ khai báo quan hệ mà module thực sự cần, trực tiếp hoặc qua hợp đồng API.

### 4.2. `exports`: công bố API theo package

```java
module com.acme.customer {
    exports com.acme.customer.api;
}
```

Module công bố package `com.acme.customer.api`. Các kiểu public trong package này có thể được module đọc nó sử dụng. Những package không được export vẫn được giữ kín với các named module khác, kể cả khi bên trong có lớp public.

Có thể export có giới hạn cho một module đích:

```java
module com.acme.customer {
    exports com.acme.customer.spi to com.acme.order;
}
```

Đây là **qualified export**. Nó hữu ích khi muốn công bố một SPI cho một số module tích hợp cụ thể.

### 4.3. `opens`: cho phép reflection sâu

Framework như dependency injection, serializer hoặc ORM đôi khi cần truy cập constructor, field hay method không public. `exports` không tự cấp quyền reflection sâu vào các thành viên private.

Có thể mở package ở runtime:

```java
module com.acme.customer {
    exports com.acme.customer.api;
    opens com.acme.customer.entity;
}
```

`opens` cho phép reflection sâu vào package được mở. Có thể giới hạn module nhận quyền:

```java
opens com.acme.customer.entity to com.acme.persistence;
```

Một `open module` mở tất cả package cho reflection ở runtime, nhưng không có nghĩa là tất cả package được export để mã module khác tham chiếu trực tiếp khi biên dịch.

### 4.4. `uses` và `provides`: cơ chế service

JPMS tích hợp với Java Service Provider Interface (SPI). Module tiêu thụ khai báo service mà nó sử dụng:

```java
module com.acme.app {
    requires com.acme.payment.api;
    uses com.acme.payment.api.PaymentProvider;
}
```

Module cung cấp implementation khai báo provider:

```java
module com.acme.payment.card {
    requires com.acme.payment.api;
    provides com.acme.payment.api.PaymentProvider
        with com.acme.payment.card.CardPaymentProvider;
}
```

Ứng dụng có thể tìm implementation bằng `ServiceLoader`. Cách này giảm phụ thuộc trực tiếp vào lớp triển khai cụ thể và phù hợp với kiến trúc plugin hoặc provider.

## 5. Classpath tương tác với module system như thế nào?

JPMS được thiết kế để chuyển đổi dần hệ sinh thái Java, vì vậy classpath không biến mất.

### 5.1. Unnamed module

Khi JAR hoặc thư mục lớp được đặt trên classpath, các lớp thuộc unnamed module của class loader tương ứng. Unnamed module không yêu cầu `module-info.java`, nên thư viện cũ vẫn chạy theo cách quen thuộc.

Unnamed module có thể đọc các module khác trong cấu hình phù hợp, nhưng named module không tự động đọc unnamed module. Vì vậy, một ứng dụng modular không thể đơn giản khai báo `requires` cho một JAR đang chỉ nằm trên classpath. Nếu cần module đó trong đồ thị module, hãy đặt nó trên module path hoặc thiết kế lại ranh giới triển khai.

### 5.2. Automatic module

Một JAR chưa có `module-info.class` khi được đặt trên module path có thể được coi là **automatic module**. Tên module có thể lấy từ thuộc tính `Automatic-Module-Name` trong manifest; nếu không có, runtime suy ra tên từ tên tệp JAR theo quy tắc đặt tên module.

Automatic module giúp thư viện cũ tham gia vào đồ thị module mà chưa cần sửa mã nguồn. Tuy nhiên, đây là bước chuyển tiếp:

- Nó tự động export các package của mình.
- Nó có khả năng đọc các module khác rộng hơn một named module được thiết kế rõ ràng.
- Tên suy ra từ tên JAR có thể kém ổn định nếu cách đặt tên artifact thay đổi.

Với thư viện được duy trì lâu dài, nên cung cấp tên module ổn định và tiến tới module descriptor tường minh khi phù hợp.

### 5.3. Explicit module

JAR có `module-info.class` là explicit module. Module descriptor xác định tên module, phụ thuộc, package export, package open và các service liên quan. Đây là dạng thể hiện rõ nhất ý định thiết kế của thư viện.

Một JAR có `module-info.java` có thể vẫn được dùng theo classpath trong một số kịch bản tương thích; khi chạy theo classpath, descriptor module không tạo ra ranh giới named module như khi JAR được đặt trên module path.

## 6. Những khác biệt quan trọng ở thời gian chạy

### 6.1. Giải quyết phụ thuộc trước khi thực thi

Với classpath, JVM thường chỉ phát hiện một số thiếu hụt khi lớp cần dùng được nạp. Với module path, module system giải quyết đồ thị module và kiểm tra các ràng buộc của cấu hình khi khởi động. Vì vậy, thiếu module bắt buộc hoặc đồ thị module không hợp lệ có thể được phát hiện sớm hơn.

Điều đó không loại bỏ mọi lỗi runtime: một lớp có thể vẫn thiếu do tải động, một service provider có thể không được tìm thấy, hoặc mã có thể truy cập một lớp không có mặt trên đường dẫn thực tế. Module system giúp mô tả và kiểm tra cấu trúc phụ thuộc rõ hơn, chứ không chứng minh toàn bộ hành vi chương trình là đúng.

### 6.2. Đóng gói mạnh ở cấp module

Trên classpath, các package thường được xem là có thể truy cập rộng nếu lớp và thành viên thỏa quy tắc truy cập Java. Với named module, một package phải được export để module khác sử dụng API thông thường. Reflection sâu cũng chịu kiểm soát bởi `opens`.

Ranh giới này giúp thư viện thay đổi package nội bộ mà không vô tình biến mọi lớp public thành API hỗ trợ chính thức. Nó cũng làm lộ sớm các framework hoặc ứng dụng đang dựa vào API nội bộ của JDK hay package không được công bố.

### 6.3. Module không đồng nghĩa với class loader

Một module không nhất thiết có class loader riêng. Một class loader có thể định nghĩa các lớp thuộc nhiều module, và một module có thể gắn với class loader theo cấu hình module layer. JVM vẫn dùng cơ chế delegation và nạp lớp của class loader; module system bổ sung kiểm tra package và quyền truy cập.

Khi điều tra lỗi, cần phân biệt:

- `ClassNotFoundException`: mã chủ động yêu cầu nạp lớp nhưng không tìm thấy lớp theo cơ chế tìm kiếm.
- `NoClassDefFoundError`: JVM cần định nghĩa lớp nhưng không thể hoàn tất, có thể do thiếu định nghĩa hoặc lỗi khởi tạo trước đó.
- `ModuleNotFoundException`: module được yêu cầu không tìm thấy trong quá trình phân giải module.
- `IllegalAccessError` hoặc lỗi truy cập phản chiếu: có thể liên quan đến ranh giới truy cập, package chưa export/open hoặc thay đổi tương thích nhị phân.

Tên lỗi chỉ là manh mối ban đầu; cần xem đầy đủ stack trace, lệnh khởi chạy và cấu hình module thực tế.

## 7. Thực hành quan sát module runtime

### 7.1. Xem các module được resolve

Với ứng dụng modular, thêm tùy chọn:

```bash
java --show-module-resolution --module-path out \
  -m com.acme.app/com.acme.app.Main
```

Tùy chọn này in thông tin về quá trình giải quyết module. Nó hữu ích khi ứng dụng có nhiều module hoặc phụ thuộc bắc cầu và cần biết module nào được đưa vào cấu hình.

### 7.2. Liệt kê module có trong runtime image

```bash
java --list-modules
```

Lệnh hiển thị các module trong runtime image đang được sử dụng. Có thể lọc nhanh theo tên:

```bash
java --list-modules | findstr java.base
```

Trên Linux hoặc macOS, dùng `grep` thay cho `findstr`.

### 7.3. Kiểm tra một JAR và phụ thuộc của nó

Công cụ `jar` có thể xem module descriptor:

```bash
jar --describe-module --file library.jar
```

Công cụ `jdeps` phân tích phụ thuộc ở cấp package hoặc module:

```bash
jdeps --summary library.jar
jdeps --print-module-deps library.jar
```

Khi chuyển một ứng dụng lớn sang JPMS, `jdeps` giúp phát hiện package hoặc module mà bytecode đang tham chiếu. Kết quả là dữ liệu phân tích tĩnh; cần đối chiếu với các đường đi được tải động, reflection và cấu hình plugin.

### 7.4. Chẩn đoán lỗi reflection

Giả sử một framework cũ cần truy cập sâu vào `java.lang` hoặc package entity của ứng dụng. Nếu package chưa được mở, framework có thể gặp `InaccessibleObjectException`.

Có thể mở tạm package cho một module đích bằng tùy chọn JVM:

```bash
java --add-opens com.acme.customer/com.acme.customer.entity=com.acme.persistence \
  --module-path mods -m com.acme.app/com.acme.app.Main
```

Hoặc mở package của module JDK cho mã trên classpath trong tình huống tương thích:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar:lib/*" com.acme.Main
```

Các tùy chọn như `--add-opens`, `--add-exports` và `--add-reads` là công cụ tương thích hoặc chẩn đoán. Chúng nên có phạm vi hẹp, được ghi nhận rõ và được loại bỏ khi thư viện đã hỗ trợ JPMS. Không nên dùng chúng để che giấu một ranh giới module được thiết kế chưa đúng.

## 8. Khi nào nên dùng classpath, khi nào nên dùng module path?

Classpath vẫn phù hợp với ứng dụng nhỏ, công cụ đơn giản, môi trường legacy hoặc hệ sinh thái thư viện chưa sẵn sàng cho JPMS. Nó có ít yêu cầu cấu hình và giữ tương thích với nhiều công cụ cũ.

Module path đặc biệt hữu ích khi:

- Hệ thống có nhiều module nội bộ và cần biểu đạt phụ thuộc rõ ràng.
- Một thư viện cần phân biệt API được hỗ trợ với package triển khai nội bộ.
- Ứng dụng cần phát hiện lỗi phụ thuộc và xung đột package sớm.
- Framework cần tích hợp có kiểm soát qua service hoặc reflection.
- Nhóm phát triển muốn xây dựng runtime image gọn bằng công cụ như `jlink`, dựa trên tập module cần thiết.

Chuyển đổi nên diễn ra theo từng bước. Có thể bắt đầu bằng việc kiểm tra thư viện với `jdeps`, xác định module name ổn định, tạo descriptor cho module nội bộ, sau đó đưa các thư viện phù hợp lên module path. Automatic module là cầu nối hữu ích, nhưng cần theo dõi các package export rộng và phụ thuộc chưa tường minh.

Không nên xem JPMS như một cơ chế tăng tốc thực thi. Lợi ích chính của nó nằm ở cấu trúc, khả năng kiểm tra phụ thuộc, đóng gói và quản lý truy cập. Hiệu năng thực tế vẫn phụ thuộc bytecode, JIT, GC, I/O, thuật toán và cách ứng dụng sử dụng tài nguyên.

## 9. Các lỗi chuyển đổi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `module not found` | Module bắt buộc không có trên module path hoặc sai tên module | Kiểm tra `--module-path`, tên trong descriptor và kết quả `--show-module-resolution` |
| `package ... is not visible` | Module tiêu thụ chưa đọc module cung cấp hoặc package chưa được export | Kiểm tra `requires` và `exports` |
| `module does not read` | Thiếu quan hệ đọc giữa hai module | Xem module descriptor; chỉ thêm `requires` khi phụ thuộc là có chủ đích |
| `does not export` | Package tồn tại nhưng module không công bố cho module gọi | Xác định package đó có phải API hay không; tránh export package nội bộ tùy tiện |
| `InaccessibleObjectException` | Framework dùng reflection sâu vào package chưa mở | Cập nhật framework hoặc mở đúng package cho đúng module |
| `FindException` hoặc lỗi package trùng | Hai named module trong cùng cấu hình có package xung đột, hoặc đồ thị module không hợp lệ | Dùng `jar --describe-module`, `jdeps` và kiểm tra module path |
| Ứng dụng chạy bằng classpath nhưng thất bại trên module path | JAR cũ dựa vào package không export, reflection sâu hoặc giả định về classpath | Xác định dependency, automatic module name, `exports`, `opens` và service provider |

## 10. Quy trình chuyển một ứng dụng từ classpath sang module path

Một quy trình thực tế có thể thực hiện theo các bước sau:

1. **Ghi nhận cấu hình hiện tại:** lưu lệnh khởi chạy, classpath, phiên bản JDK và danh sách JAR.
2. **Phân tích phụ thuộc:** dùng `jdeps` để xem package/module được tham chiếu; kiểm tra thêm các lớp được nạp qua reflection hoặc tên lớp cấu hình.
3. **Xác định ranh giới:** nhóm package thành module theo trách nhiệm, xác định API công khai và package nội bộ.
4. **Tạo module descriptor:** khai báo `requires`, `exports`, `opens`, `uses` và `provides` đúng nhu cầu.
5. **Đưa thư viện lên module path:** ưu tiên explicit module; dùng automatic module cho thư viện chưa có descriptor và ghi nhận tên module.
6. **Biên dịch và chạy thử:** dùng `--module-source-path`, `--module-path`, `-m` và `--show-module-resolution`.
7. **Xử lý tương thích:** chỉ thêm `--add-exports` hoặc `--add-opens` khi có bằng chứng cần thiết, giới hạn module nhận quyền và lên kế hoạch bỏ tùy chọn đó.
8. **Kiểm tra hành vi thực tế:** chạy test tích hợp, luồng khởi động, tải plugin, serialization, dependency injection và các chức năng dùng reflection.
9. **Chuẩn hóa triển khai:** cố định tên module, loại bỏ phụ thuộc dư thừa và cân nhắc tạo runtime image tối thiểu bằng `jlink`.

## 11. Kết luận

Classpath là cơ chế tìm lớp đơn giản và vẫn giữ vai trò quan trọng trong hệ sinh thái Java. JPMS bổ sung mô hình module có danh tính, đồ thị phụ thuộc và ranh giới truy cập được kiểm soát. Sự khác biệt cốt lõi nằm ở chỗ module path cho runtime biết một đơn vị mã phụ thuộc vào module nào và công bố package nào, trong khi classpath chủ yếu đưa các JAR vào không gian tìm lớp.

Khi đọc log khởi động hoặc điều tra lỗi runtime, hãy kiểm tra đồng thời đường dẫn tìm kiếm lớp, module path, module descriptor, quan hệ `requires`, package `exports` và `opens`. Cách nhìn này giúp phân biệt lỗi thiếu lớp với lỗi thiếu module hoặc lỗi quyền truy cập, đồng thời tạo nền tảng để quản lý runtime Java có cấu trúc hơn.
