# `--add-reads`, `--add-exports`, `--add-opens` và phạm vi sử dụng

Java Platform Module System (JPMS) kiểm soát module nào được đọc module nào, package nào được truy cập theo cách thông thường và package nào được mở cho reflection sâu. Khi tích hợp thư viện cũ, framework reflection hoặc API nội bộ của JDK, ứng dụng đôi khi cần nới một phần các ranh giới này.

Ba tùy chọn `--add-reads`, `--add-exports` và `--add-opens` cho phép điều chỉnh module graph lúc chạy. Chúng thường xuất hiện như giải pháp tương thích khi một ứng dụng chưa thể sửa `module-info.java` hoặc phụ thuộc vào thư viện chưa được cập nhật. Tuy nhiên, mỗi tùy chọn thay đổi một quyền khác nhau: **readability**, **ordinary access qua exports** và **deep reflection qua opens**. Dùng sai loại tùy chọn có thể không giải quyết lỗi, đồng thời làm cấu hình module rộng hơn cần thiết.

## 1. Ba lớp kiểm soát truy cập trong JPMS

Trước khi dùng các cờ mở rộng, cần phân biệt ba câu hỏi:

1. Module gọi có **đọc (read)** module chứa kiểu cần dùng hay không?
2. Module chứa kiểu có **export** package đó cho module gọi hay không?
3. Nếu framework cần truy cập thành viên không public bằng reflection, package có được **open** cho module của framework hay không?

Ba điều kiện này độc lập. Một module có thể đọc module khác nhưng không được truy cập package chưa export. Một package được export có thể cho phép code dùng các kiểu và thành viên public nhưng vẫn không cho phép reflection sâu vào private field. Mở package cho reflection không tự biến package thành API có thể import trong mã nguồn.

| Quyền | Tùy chọn | Hiệu lực chính | Ví dụ nhu cầu |
|---|---|---|---|
| Readability | `--add-reads` | Thêm cạnh đọc từ module nguồn tới module đích. | Module `app.core` cần đọc module `java.logging` hoặc một module plugin đã được resolve. |
| Ordinary access | `--add-exports` | Export một package từ module nguồn cho module đích. | Ứng dụng cần tham chiếu kiểu public trong package vốn chưa được export. |
| Deep reflection | `--add-opens` | Open một package của module nguồn cho module đích ở runtime. | Framework cần `setAccessible` để đọc/ghi private field hoặc gọi private method. |

```mermaid
flowchart TD
    A[Module A muốn dùng kiểu trong Module B] --> B{A đọc B?}
    B -- Không --> C[Thêm requires hoặc --add-reads]
    B -- Có --> D{Package đã export cho A?}
    C --> D
    D -- Không --> E[Thêm exports hoặc --add-exports]
    D -- Có --> F{Chỉ cần truy cập public API?}
    E --> F
    F -- Có --> G[Ordinary access]
    F -- Không, cần deep reflection --> H{Package đã open cho A?}
    H -- Không --> I[Thêm opens hoặc --add-opens]
    H -- Có --> J[Reflection sâu được phép theo quy tắc access]
```

Sơ đồ là cách phân loại để chẩn đoán. Các quy tắc truy cập Java thông thường như `public`, `protected`, package-private và `private` vẫn áp dụng sau khi module graph cho phép đi qua ranh giới module.

## 2. Cú pháp và cách đọc tên module/package

Ba tùy chọn có dạng tổng quát:

```text
--add-reads <source-module>=<target-module>(,<target-module>)*
--add-exports <source-module>/<package>=<target-module>(,<target-module>)*
--add-opens <source-module>/<package>=<target-module>(,<target-module>)*
```

Trong đó:

- `source-module` là module sở hữu quyền được điều chỉnh. Với `--add-reads`, đây là module được bổ sung quyền đọc. Với hai tùy chọn còn lại, đây là module chứa package được export hoặc open.
- `package` là tên package đầy đủ, phân biệt chữ hoa/chữ thường và không có hậu tố `.*`.
- `target-module` là module nhận quyền đọc, quyền truy cập package đã export hoặc quyền reflection sâu.
- Có thể liệt kê nhiều target module bằng dấu phẩy.

Ví dụ:

```bash
--add-reads com.acme.app=java.logging
--add-exports java.base/sun.nio.ch=com.acme.app
--add-opens java.base/java.lang=com.acme.framework
```

Ở ví dụ thứ hai, `java.base` là module nguồn, `sun.nio.ch` là package được export và `com.acme.app` là module nhận quyền. Không được đảo module và package: cú pháp là `module/package=target`.

### 2.1 `ALL-UNNAMED`

`ALL-UNNAMED` là target đặc biệt, biểu thị tất cả unnamed modules. Unnamed module thường gắn với một class loader khi các lớp được nạp từ class path thay vì một named module.

Ví dụ:

```bash
--add-opens java.base/java.lang=ALL-UNNAMED
```

Lệnh này mở package `java.lang` của `java.base` cho tất cả unnamed modules trong tiến trình. Nó thường được dùng khi một framework trên class path cần reflection sâu vào package đó.

`ALL-UNNAMED` không có nghĩa là tất cả named modules và không phải tên một module thật để đặt ở phía nguồn. Nếu chỉ một framework trong named module cần quyền, hãy chỉ định tên module đó thay vì mở cho toàn bộ unnamed modules.

### 2.2 Package không bao gồm các subpackage

Export hoặc open một package không tự động áp dụng cho các package con. Ví dụ:

```text
--add-opens java.base/java.util=ALL-UNNAMED
```

mở `java.util`, nhưng không mặc nhiên mở `java.util.concurrent` hay `java.util.concurrent.atomic`. Nếu lỗi phát sinh ở package khác, phải xác định đúng package từ tên lớp hoặc stack trace.

## 3. `--add-reads`: bổ sung quan hệ readability

### 3.1 Readability là gì?

Một module đọc module khác khi module graph có cạnh readability từ module nguồn tới module đích. Với module khai báo tường minh, cạnh này thường được tạo bằng directive `requires` trong `module-info.java`.

Ví dụ:

```java
module com.acme.app {
    requires java.logging;
}
```

Nếu không thể sửa descriptor hoặc cần thử nghiệm tương thích tại thời điểm chạy, có thể thêm cạnh bằng:

```bash
java --add-reads com.acme.app=java.logging \
     -m com.acme.app/com.acme.Main
```

Sau thay đổi này, `com.acme.app` được xem là đọc `java.logging` trong module graph của tiến trình đó.

### 3.2 Readability không đồng nghĩa với export

Giả sử `com.acme.app` đọc được `com.acme.lib`, nhưng `com.acme.lib` không export package `com.acme.lib.internal`. Module ứng dụng vẫn không thể dùng ordinary access để tham chiếu kiểu public trong package chưa export.

Tương tự, `--add-reads` không mở private field cho reflection. Nếu framework cần deep reflection, phải xem xét `opens` riêng.

### 3.3 Module đích phải được resolve

`--add-reads` bổ sung cạnh readability; nó không thay thế cơ chế chọn và resolve module vào module graph. Nếu module đích chưa được resolve vào graph, cần kiểm tra cấu hình module path và có thể cần `--add-modules` để đưa module đó vào tập module được resolve.

Ví dụ:

```bash
java --add-modules com.acme.extension \
     --add-reads com.acme.app=com.acme.extension \
     -m com.acme.app/com.acme.Main
```

Chỉ dùng `--add-modules` khi module thực sự cần được resolve mà chưa nằm trong graph theo cơ chế khởi chạy hiện tại. Không thêm tùy chọn này một cách máy móc.

## 4. `--add-exports`: cho phép truy cập thông thường vào package

### 4.1 Export package có nghĩa gì?

Một module có thể export package để các module đọc nó truy cập những kiểu và thành viên public trong package đó. Trong `module-info.java`, export không giới hạn target được viết:

```java
module com.acme.api {
    exports com.acme.api;
}
```

Export có giới hạn target:

```java
module com.acme.api {
    exports com.acme.api.spi to com.acme.host;
}
```

Nếu không thể thay descriptor, tùy chọn runtime có thể bổ sung export:

```bash
java --add-exports com.acme.api/com.acme.api.spi=com.acme.host \
     -m com.acme.host/com.acme.Main
```

Package `com.acme.api.spi` của module `com.acme.api` được export cho `com.acme.host` trong tiến trình này.

### 4.2 Export không bỏ qua access modifier

`--add-exports` cho phép module đích truy cập các kiểu và thành viên mà quy tắc Java thông thường cho phép, chủ yếu là API public. Nó không biến private field hoặc private method thành public, không bỏ qua kiểm tra truy cập thành viên và không tự cấp quyền reflection sâu.

Ví dụ, nếu package đã export nhưng framework gọi `setAccessible(true)` trên private field, thao tác đó vẫn có thể thất bại vì package chưa open. Khi đó cần xác định framework có thực sự cần deep reflection hay có thể dùng public API.

### 4.3 Export ở compile time và runtime

`--add-exports` có thể được dùng ở cả compiler và launcher, nhưng cần áp dụng tại đúng giai đoạn:

```bash
# Compile: cho phép mã đang biên dịch tham chiếu public type trong package
javac --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
      -d out src/LegacyAdapter.java

# Runtime: thêm export vào module graph của tiến trình
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     -cp out LegacyAdapter
```

Nếu chỉ thêm cờ khi compile, module graph của tiến trình runtime không tự động nhận thay đổi đó. Nếu chỉ thêm cờ lúc chạy, compiler có thể vẫn từ chối mã nguồn tham chiếu package chưa export. Cần cấu hình cả hai nơi khi cả hai giai đoạn đều gặp kiểm tra module.

Package `sun.nio.ch` là ví dụ API nội bộ của JDK, không phải API ổn định để ứng dụng phụ thuộc lâu dài. Hãy ưu tiên API chuẩn; ví dụ trên chỉ minh họa cơ chế tương thích.

## 5. `--add-opens`: cho phép deep reflection

### 5.1 Open package khác export package

`opens` cho phép reflection sâu vào các kiểu trong package của module nguồn từ module đích. Đây là cơ chế dành cho framework cần truy cập thành viên không public, ví dụ:

- Dependency injection cần đọc hoặc gán private field.
- Serialization framework cần truy cập field không public.
- ORM cần đọc trạng thái entity qua reflection.
- Framework proxy hoặc công cụ kiểm thử cần truy cập thành viên nội bộ.

Trong `module-info.java`, có thể khai báo:

```java
module com.acme.model {
    opens com.acme.model.entity to com.acme.orm;
}
```

Hoặc mở toàn bộ package trong module cho reflection bằng `open module`:

```java
open module com.acme.model {
    requires com.acme.api;
}
```

Một `open module` mở tất cả package của module cho deep reflection tại runtime. Nó không tương đương với export mọi package để code khác import và gọi API thông thường.

Nếu không thể thay descriptor, có thể dùng:

```bash
java --add-opens com.acme.model/com.acme.model.entity=com.acme.orm \
     -m com.acme.app/com.acme.Main
```

### 5.2 `--add-opens` chỉ có hiệu lực runtime

`--add-opens` là tùy chọn runtime. Nó không giúp `javac` biên dịch một import từ package chưa export, vì compiler cần ordinary access và kiểm tra export. Nếu compiler báo package không visible, hãy xem `exports`/`--add-exports`; nếu runtime báo reflection bị chặn, hãy xem `opens`/`--add-opens`.

Ví dụ lỗi reflection thường gặp:

```text
java.lang.reflect.InaccessibleObjectException:
Unable to make field ... accessible:
module java.base does not "opens java.lang" to unnamed module ...
```

Một cách khắc phục tạm thời trong môi trường tương thích là:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar legacy-application.jar
```

Điều này mở package cho unnamed modules trong tiến trình hiện tại. Nó không thay đổi quyền truy cập của các tiến trình Java khác và không sửa được một module khác đang thiếu `requires` hoặc export.

### 5.3 Open không làm mọi thao tác reflection thành công

`--add-opens` gỡ rào cản encapsulation của module cho package/target cụ thể. Các điều kiện khác vẫn có hiệu lực: đối tượng phải có kiểu phù hợp, thành viên phải tồn tại, quy tắc access modifier và các hạn chế riêng của reflection vẫn được áp dụng. Việc mở package cũng không đảm bảo một API nội bộ sẽ giữ nguyên giữa các phiên bản JDK.

## 6. So sánh ba tùy chọn bằng cùng một ví dụ

Giả sử `com.acme.app` cần dùng một class trong package `com.acme.internal` của module `com.acme.lib`.

| Tình huống | Cấu hình cần xem xét | Điều không được cấp |
|---|---|---|
| App chưa đọc được `com.acme.lib` | `--add-reads com.acme.app=com.acme.lib` | Không export package và không mở private members. |
| App đọc được module nhưng package chưa export | `--add-exports com.acme.lib/com.acme.internal=com.acme.app` | Không cho phép deep reflection vào private members. |
| Framework cần reflection sâu vào package | `--add-opens com.acme.lib/com.acme.internal=com.acme.framework` | Không làm package trở nên importable trong mã nguồn. |

Một cấu hình có thể cần nhiều hơn một quyền nếu ứng dụng thực sự có nhiều loại truy cập. Tuy nhiên, hãy xác định lỗi cụ thể trước khi thêm nhiều cờ cùng lúc. Việc thêm cả ba tùy chọn để “thử xem có hết lỗi không” khiến khó biết ranh giới nào đang bị vi phạm và làm module graph rộng hơn mức cần thiết.

## 7. Ví dụ chạy ứng dụng với ba tùy chọn

Giả sử một ứng dụng named module có tên `com.acme.app`, cần đọc module logging, truy cập một API public trong package nội bộ và một thư viện framework trên class path cần reflection sâu vào `java.lang`.

```bash
java \
  --add-reads com.acme.app=java.logging \
  --add-exports java.base/sun.nio.ch=com.acme.app \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -m com.acme.app/com.acme.Main
```

Các tùy chọn được đặt trước `-m`. Chúng thay đổi module graph của tiến trình được khởi chạy. Nếu chạy bằng executable JAR, đặt chúng trước `-jar`:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED \
     --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     -jar legacy-application.jar
```

Trong lệnh thứ hai, target là `ALL-UNNAMED` vì ứng dụng được nạp từ class path của executable JAR và cần quyền ở unnamed module. Nếu code nằm trong named module, hãy chỉ định tên module nhận quyền thay vì dùng `ALL-UNNAMED`.

## 8. Phạm vi hiệu lực và nơi đặt cấu hình

Các tùy chọn `--add-*` không sửa file `module-info.class` và không thay đổi JDK cài đặt. Chúng điều chỉnh module graph hoặc quyền truy cập của **một JVM process** khi process đó được khởi chạy.

| Nơi đặt | Phạm vi và lưu ý |
|---|---|
| Lệnh `java` | Rõ ràng nhất cho một lần chạy; đặt trước `-jar`, `-m` hoặc tên main class. |
| Script khởi động/service | Áp dụng cho process được script tạo; cần kiểm tra script thực tế của service. |
| `JDK_JAVA_OPTIONS` | Launcher có thể thêm các tùy chọn vào lệnh; hữu ích cho môi trường nhưng dễ làm cấu hình ẩn nếu không ghi nhận. |
| Cấu hình test fork của build tool | Cần đặt JVM arguments cho từng test process; cờ của JVM chạy Gradle/Maven không tự động áp dụng cho fork JVM. |
| Container entrypoint | Cần truyền cờ vào đúng tiến trình Java trong container; thay đổi ở shell ngoài container không tự động tác động process đang chạy. |

Nếu một ứng dụng có nhiều process con, mỗi process cần cấu hình riêng. Tương tự, khi test framework fork một JVM mới, phải truyền cờ vào JVM đó thay vì chỉ cấu hình process điều phối build.

### 8.1 Thứ tự đối số

Các cờ launcher phải xuất hiện trong phần tùy chọn của lệnh `java`, trước điểm vào:

```bash
# Đúng
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar

# Sai vị trí: cờ có thể bị coi là đối số ứng dụng
java -jar app.jar --add-opens java.base/java.lang=ALL-UNNAMED
```

Trong trường hợp sai vị trí, launcher đã chọn JAR làm điểm vào; chuỗi sau `app.jar` được chuyển cho ứng dụng thay vì xử lý như tùy chọn VM.

## 9. Phạm vi compile-time và runtime

| Tùy chọn | `javac` | `java` runtime | Mục đích |
|---|---|---|---|
| `--add-reads` | Có thể dùng để điều chỉnh readability khi biên dịch module. | Có | Thêm quan hệ đọc. |
| `--add-exports` | Có | Có | Export package cho module đích. |
| `--add-opens` | Không phải tùy chọn mở package cho compiler. | Có | Cho phép deep reflection tại runtime. |

Nếu `javac` báo `package ... is not visible`, hãy kiểm tra module đọc và package export. Nếu chương trình đã compile nhưng lỗi khi chạy, hãy kiểm tra module graph runtime. Nếu lỗi chỉ xảy ra khi framework gọi `setAccessible`, hãy kiểm tra package open.

Thay đổi runtime không được ghi ngược vào artifact. Nếu muốn module có quan hệ ổn định khi build và chạy, hãy khai báo `requires`, `exports` hoặc `opens` trong `module-info.java` khi bạn sở hữu module đó.

## 10. Strong encapsulation và API nội bộ của JDK

JPMS tăng cường đóng gói các package nội bộ của nền tảng. Các package như `sun.*` hoặc một số package trong `com.sun.*` không phải API Java SE ổn định chỉ vì chúng tồn tại trong JDK.

Trong các phiên bản JDK đầu tiên có JPMS, tùy chọn `--illegal-access` từng cung cấp chế độ tương thích cho một số truy cập reflection cũ. Từ JDK 17, tùy chọn này không còn là cách mở rộng encapsulation có hiệu lực như trước; không nên dựa vào nó để sửa lỗi. Nếu thực sự cần, hãy mở đúng package cho đúng target bằng `--add-opens`.

`--add-exports` hoặc `--add-opens` tới package nội bộ có thể giúp ứng dụng cũ chạy tạm thời, nhưng vẫn tạo phụ thuộc vào chi tiết triển khai của JDK. Một bản cập nhật JDK có thể thay đổi hoặc loại bỏ class/method nội bộ, khiến ứng dụng tiếp tục lỗi dù quyền module đã được mở.

Có thể dùng `jdeps` để tìm một số phụ thuộc vào API nội bộ:

```bash
jdeps --jdk-internals --recursive application.jar
```

Kết quả hỗ trợ xác định package nội bộ đang được dùng và gợi ý API thay thế trong một số trường hợp. Sau khi thay thế dependency bằng API chuẩn, hãy loại bỏ các cờ `--add-exports`/`--add-opens` không còn cần thiết.

## 11. Chẩn đoán theo thông báo lỗi

| Triệu chứng | Kiểm tra | Hướng xử lý có thể phù hợp |
|---|---|---|
| `module A does not read module B` | Module graph có cạnh readability chưa? Module B đã được resolve chưa? | Thêm `requires` trong descriptor hoặc `--add-reads`; cân nhắc `--add-modules` nếu B chưa được resolve. |
| `package p is not visible` hoặc compiler báo package không được export | Package thuộc module nào? Module nguồn có export cho module đang compile không? | Sửa `exports` hoặc dùng `javac --add-exports` cho build tương thích. |
| `IllegalAccessError` khi liên kết/chạy | Module có đọc module chứa kiểu và package đã export cho caller chưa? | Kiểm tra `requires`/`--add-reads` cùng `exports`/`--add-exports`. |
| `InaccessibleObjectException` khi `setAccessible` | Package của declaring class đã open cho module của caller chưa? | Dùng `opens` hoặc `--add-opens` đúng package và target. |
| `ClassNotFoundException` | Class có trên class path/module path và module có được resolve không? | Sửa đường dẫn, dependency hoặc module resolution; `--add-opens` không nạp class bị thiếu. |
| `NoSuchMethodError` sau khi thêm export | Runtime có đang nạp đúng phiên bản thư viện không? | Kiểm tra dependency/class path/module path; export không bổ sung method bị thiếu. |

### 11.1 Xác định module của caller

Khi framework báo package chưa open, target thường là module chứa code thực hiện reflection, không nhất thiết là module của ứng dụng gọi framework. Có thể ghi nhận module của class caller:

```java
Module callerModule = FrameworkEntryPoint.class.getModule();
Module targetModule = SomeModel.class.getModule();

System.out.println("caller module = " + callerModule.getName());
System.out.println("target module = " + targetModule.getName());
System.out.println("target package open = " +
        targetModule.isOpen("com.acme.model", callerModule));
System.out.println("target package exported = " +
        targetModule.isExported("com.acme.model", callerModule));
```

`Module.isOpen(package, otherModule)` và `Module.isExported(package, otherModule)` giúp kiểm tra trạng thái đối với một module cụ thể. Nếu `getName()` trả về `null`, module đó là unnamed module; khi cấu hình launcher, target tương ứng thường được biểu diễn bằng `ALL-UNNAMED`.

## 12. Cách chọn cấu hình hẹp và có thể bảo trì

Khi cần mở quyền module, nên đi theo trình tự:

1. **Xác định class gây lỗi:** lấy tên class, package và module chứa class đó.
2. **Xác định caller:** tìm module thực hiện truy cập hoặc reflection, không đoán từ module của main class.
3. **Phân loại thao tác:** cần đọc module, gọi public API hay truy cập private member bằng reflection?
4. **Chọn quyền nhỏ nhất:** `--add-reads` cho readability, `--add-exports` cho ordinary access, `--add-opens` cho deep reflection.
5. **Giới hạn target:** ưu tiên tên module cụ thể; chỉ dùng `ALL-UNNAMED` khi thật sự cần cho các thành phần class path.
6. **Giới hạn package:** mở đúng package gây lỗi; không giả định package con được bao gồm.
7. **Đặt cờ đúng JVM process:** kiểm tra service script, test fork, container entrypoint và biến môi trường.
8. **Ghi nhận và loại bỏ:** mô tả lý do, phiên bản thư viện cần cờ và kế hoạch bỏ cờ sau khi nâng cấp dependency.

Nếu bạn sở hữu module nguồn, khai báo `exports` hoặc `opens` trong `module-info.java` thường rõ ràng và có thể kiểm soát bằng source control hơn việc yêu cầu người dùng cuối thêm cờ runtime. Nếu chỉ tích hợp thư viện bên ngoài, cờ launcher có thể là biện pháp tương thích tạm thời trong khi chờ thư viện cập nhật.

## 13. Những điểm cần ghi nhớ

- `--add-reads` bổ sung readability; nó không export package và không mở private members.
- `--add-exports` cho phép module đích truy cập ordinary public API trong package; nó không cấp quyền deep reflection.
- `--add-opens` mở package cho deep reflection tại runtime; nó không làm package có thể import khi compile.
- `ALL-UNNAMED` là target cho tất cả unnamed modules, không phải tất cả named modules.
- Export/open áp dụng cho package được chỉ định, không tự lan sang subpackage.
- `--add-reads` và `--add-exports` có thể được dùng trong giai đoạn compile và/hoặc runtime theo công cụ; `--add-opens` là tùy chọn runtime.
- Các cờ chỉ ảnh hưởng module graph của JVM process được khởi chạy; test fork, process con và container entrypoint cần nhận cấu hình riêng.
- `--add-modules` dùng để đưa module vào tập module được resolve; nó khác với việc thêm cạnh readability bằng `--add-reads`.
- `--illegal-access` không còn là cách mở rộng encapsulation phù hợp trên JDK 17 trở lên.
- Ưu tiên API công khai và descriptor module rõ ràng; nếu phải dùng cờ tương thích, hãy giới hạn đúng module, package, target và thời gian sử dụng.
