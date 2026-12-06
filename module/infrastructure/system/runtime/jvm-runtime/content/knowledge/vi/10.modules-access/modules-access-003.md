# Readability, exports và opens trong kiểm soát truy cập

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích readability trong Java Platform Module System (JPMS) và vai trò của `requires`, `requires transitive`, `requires static`.
- Phân biệt module có thể đọc một module khác với việc module đó được phép truy cập một package cụ thể.
- Dùng `exports` và qualified exports để công bố API theo package.
- Phân biệt `opens`, qualified opens và `open module` với `exports`.
- Giải thích vì sao reflection có thể truy cập public API nhưng không thể tự động mở private member trong module chưa được mở.
- Chẩn đoán lỗi module như package không visible, `IllegalAccessError`, `InaccessibleObjectException` và lỗi phân giải module.
- Dùng `jdeps`, `jar --describe-module`, `--show-module-resolution` và các tùy chọn `--add-reads`, `--add-exports`, `--add-opens` để điều tra.

## 1. JPMS kiểm soát truy cập ở cấp module như thế nào?

Trước Java 9, classpath chủ yếu quyết định JVM tìm class ở đâu. Các quy tắc `public`, `protected`, package-private và `private` kiểm soát quyền truy cập thành viên, nhưng không có một ranh giới module chuẩn của nền tảng để giới hạn package nào được công bố cho thư viện khác.

Java Platform Module System (JPMS), được giới thiệu trong Java 9, bổ sung một lớp kiểm soát ở cấp module. Một module gom các package và tài nguyên liên quan, khai báo dependency và xác định package nào được công bố hoặc mở cho reflection.

Ba câu hỏi cần tách riêng:

1. **Module readability:** module hiện tại có đọc được module chứa kiểu mà nó muốn sử dụng không?
2. **Package accessibility:** module được đọc có export package chứa kiểu đó cho module hiện tại không?
3. **Java access control:** sau khi qua hai lớp kiểm soát module, mã có thỏa mãn quy tắc `public`, `protected`, package-private hoặc `private` của Java không?

Đọc được module không có nghĩa là mọi package của module đó đều được truy cập. Một module có thể được liệt kê trong `requires` nhưng vẫn không cho module khác truy cập package nội bộ của nó.

## 2. Module descriptor và `module-info.java`

Một named module thường có file `module-info.java` ở thư mục gốc của source module. Compiler chuyển file này thành `module-info.class`, chứa module descriptor được JVM và các công cụ module sử dụng.

Ví dụ cấu trúc dự án:

```text
src/
  com.acme.billing/
    module-info.java
    com/acme/billing/api/InvoiceService.java
    com/acme/billing/internal/TaxRules.java
  com.acme.app/
    module-info.java
    com/acme/app/Main.java
```

Module `com.acme.billing` có thể khai báo:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

Module ứng dụng khai báo dependency:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

`com.acme.app` có thể sử dụng public API nằm trong package `com.acme.billing.api`. Package `com.acme.billing.internal` vẫn được giữ kín ở cấp module vì không được export.

Các directive thường gặp trong descriptor:

| Directive | Vai trò |
|---|---|
| `requires` | Khai báo dependency và tạo readability đến module khác |
| `requires transitive` | Khai báo dependency đồng thời truyền readability đến module đọc module hiện tại |
| `requires static` | Dependency cần khi biên dịch nhưng có thể không bắt buộc có mặt lúc runtime |
| `exports` | Công bố package cho các module đọc module này |
| `opens` | Cho phép deep reflection vào package ở runtime |
| `uses` | Khai báo module sử dụng một service qua `ServiceLoader` |
| `provides ... with ...` | Khai báo implementation cung cấp cho một service |
| `open module` | Mở tất cả package của module cho deep reflection ở runtime |
| `to` | Giới hạn export hoặc open cho các module được chỉ định |

Một module có thể có nhiều directive cùng loại. Tên module và tên package là hai namespace khác nhau: `requires` nhận tên module, còn `exports` và `opens` nhận tên package.

## 3. Readability: module nào đọc được module nào?

### 3.1. `requires` tạo readability trực tiếp

Khi module A khai báo:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

module `com.acme.app` đọc được module `com.acme.billing`. Điều này cho phép compiler và runtime xem xét các kiểu công khai được module billing export, với điều kiện các quy tắc truy cập khác cũng được đáp ứng.

`requires` không có nghĩa là module billing sẽ được đóng gói vào ứng dụng. Nó khai báo dependency trong module graph; việc tìm và phân giải module vẫn phụ thuộc module path, module finder và cấu hình runtime.

Module `java.base` được mọi module đọc ngầm định. Vì vậy, descriptor thông thường không cần viết `requires java.base;`.

### 3.2. Readability có tính bắc cầu

Giả sử:

```java
module com.acme.data {
    requires com.acme.model;
}

module com.acme.app {
    requires com.acme.data;
}
```

`com.acme.app` đọc `com.acme.data`, nhưng không tự động đọc `com.acme.model` chỉ vì data đọc model. Nếu API public của `com.acme.data` để lộ kiểu thuộc `com.acme.model`, client có thể cần khai báo dependency trực tiếp.

Nếu module data muốn truyền readability của model cho các module đọc data, nó có thể khai báo:

```java
module com.acme.data {
    requires transitive com.acme.model;
}
```

Khi đó, module đọc `com.acme.data` cũng đọc được `com.acme.model` theo quan hệ transitive. Đây là lựa chọn phù hợp khi kiểu của module model xuất hiện trong public API của module data và người dùng API cần truy cập các kiểu đó.

Không nên dùng `requires transitive` cho mọi dependency. Nó làm dependency trở thành một phần của bề mặt API mà module hiện tại truyền cho người dùng, khiến việc thay đổi dependency về sau khó hơn.

### 3.3. `requires static`

`requires static` biểu thị một dependency cần thiết ở compile time nhưng không nhất thiết phải có ở runtime:

```java
module com.acme.app {
    requires static com.acme.annotations;
}
```

Directive này hữu ích với annotation hoặc công cụ chỉ cần lúc biên dịch. Nếu module được cung cấp trong runtime module path, nó vẫn có thể được resolve. Nếu không có, runtime có thể tiếp tục khi ứng dụng không cần sử dụng các kiểu của dependency đó trong đường chạy thực tế.

`requires static` không phải cách để bỏ qua một dependency runtime bắt buộc. Nếu code thực sự cần class của module vắng mặt, ứng dụng vẫn có thể thất bại khi nạp hoặc sử dụng class liên quan.

Có thể kết hợp `static` và `transitive` khi cần cả hai semantics:

```java
module com.acme.api {
    requires static transitive com.acme.annotations;
}
```

Chỉ dùng kết hợp này khi có chủ đích rõ ràng về compile-time dependency và readability được truyền cho client.

## 4. `exports`: công bố package cho mã Java thông thường

### 4.1. Export package

`exports` công bố một package cho các module đọc module hiện tại:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

Một module khác cần đồng thời:

- Đọc module `com.acme.billing`, thường qua `requires`.
- Truy cập kiểu nằm trong package được export.
- Thỏa mãn quy tắc access control Java đối với class và thành viên.

Export không làm mọi thành viên trong package trở thành public. Một class package-private vẫn không thể được dùng trực tiếp từ package khác; một field `private` vẫn là private. `exports` chỉ gỡ rào cản encapsulation ở cấp module cho package đó, sau đó các quy tắc Java thông thường tiếp tục áp dụng.

### 4.2. Package không export là implementation detail

Một module có thể export API và giữ package nội bộ:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

```java
package com.acme.billing.api;

public interface InvoiceService {
    Invoice createInvoice(String customerId);
}
```

```java
package com.acme.billing.internal;

public final class TaxRules {
    public static int calculate(int amount) {
        return amount / 10;
    }
}
```

Một module client đọc `com.acme.billing` vẫn không thể import `com.acme.billing.internal.TaxRules`, vì package internal không được export. Modifier `public` của `TaxRules` không vượt qua ranh giới module.

Đây là điểm quan trọng trong thiết kế API: `public` mô tả quyền truy cập ở cấp Java; `exports` quyết định package có được công bố qua ranh giới module hay không.

### 4.3. Qualified exports

Nếu package chỉ nên được công bố cho một số module nhất định, dùng qualified exports:

```java
module com.acme.billing {
    exports com.acme.billing.api;
    exports com.acme.billing.spi to com.acme.billing.adapter,
                                   com.acme.billing.tests;
}
```

Trong ví dụ, mọi module đọc billing đều có thể truy cập `com.acme.billing.api`, còn package `com.acme.billing.spi` chỉ được export cho hai module được liệt kê.

Qualified exports hữu ích khi một package dành cho adapter, plugin hoặc integration nội bộ. Nó vẫn là API ở cấp module đối với các module đích, vì vậy hãy cân nhắc tính ổn định của hợp đồng được công bố.

### 4.4. Export không tạo readability

Nếu billing export `com.acme.billing.api`, điều đó không tự làm module app đọc billing. App vẫn cần quan hệ readability, thường là:

```java
module com.acme.app {
    requires com.acme.billing;
}
```

Ngược lại, nếu app đã `requires com.acme.billing` nhưng package không được export, app vẫn không thể truy cập package đó bằng Java source thông thường.

## 5. `opens`: cho phép deep reflection ở runtime

### 5.1. Vì sao cần opens?

Framework thường cần reflection để đọc annotation, tạo object, gán field private, gọi constructor hoặc truy cập metadata nội bộ. Những thao tác deep reflection này có thể xâm nhập vào thành viên không public.

Trong JPMS, một package thuộc named module không mặc nhiên mở cho deep reflection từ module khác. `opens` cho phép module đích dùng reflection để truy cập sâu vào các kiểu và thành viên của package ở runtime.

Ví dụ module persistence:

```java
module com.acme.persistence {
    exports com.acme.persistence.api;
    opens com.acme.persistence.model to com.acme.orm;
}
```

Module ORM có thể dùng reflection để truy cập sâu vào package model, ví dụ đọc hoặc gán field private theo nhu cầu mapping. Package API vẫn được export riêng cho việc sử dụng Java thông thường.

### 5.2. `opens` khác `exports`

| Đặc điểm | `exports` | `opens` |
|---|---|---|
| Mục đích | Công bố API package cho mã Java thông thường | Cho phép deep reflection ở runtime |
| Compile-time access | Có, đối với kiểu và thành viên đáp ứng quy tắc Java | Không cấp quyền import package để dùng API trong mã nguồn |
| Public type/member | Có thể truy cập khi module đọc package | Có thể được reflection truy cập; việc dùng trực tiếp vẫn cần export |
| Private member | Không làm private member thành public | Có thể cho phép reflection vượt qua access check bằng `setAccessible` khi các điều kiện module phù hợp |
| Phạm vi | Package được export | Package được mở cho một hoặc nhiều module ở runtime |

Một package có thể vừa export vừa open nếu có nhu cầu công bố API và cho framework truy cập sâu. Hai directive phục vụ hai mục đích khác nhau.

### 5.3. Qualified opens

Có thể chỉ mở package cho framework cần nó:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.entity to com.acme.orm;
}
```

Ở đây chỉ module `com.acme.orm` được deep reflection vào `com.acme.domain.entity`. Những module khác không nhận quyền này chỉ vì chúng đọc module domain.

Qualified opens là cách giới hạn quyền phản chiếu sâu theo nguyên tắc quyền tối thiểu. Nó đặc biệt hữu ích với ORM, JSON binding, dependency injection, serialization framework và thư viện kiểm thử.

### 5.4. `open module`

Nếu module cần mở tất cả package cho deep reflection, có thể khai báo:

```java
open module com.acme.legacy.integration {
    requires com.acme.framework;
}
```

Một open module mở tất cả package cho deep reflection ở runtime. Nó không tự động export các package cho mã Java thông thường. Vì vậy, `open module` không thay thế `exports` nếu client cần import và gọi public API qua module boundary.

Khi đã dùng `open module`, không khai báo thêm các directive `opens` riêng trong cùng descriptor; module đã mở toàn bộ package. Nếu chỉ một vài package cần reflection, ưu tiên qualified opens để giới hạn phạm vi.

## 6. Reflection và access control trong named module

### 6.1. Truy cập public API bằng reflection

Nếu package được export cho module gọi, reflection có thể tìm và sử dụng public type/member theo quy tắc truy cập thông thường. Ví dụ:

```java
Class<?> type = Class.forName("com.acme.billing.api.InvoiceService");
Object instance = ...;
var method = type.getMethod("createInvoice", String.class);
Object invoice = method.invoke(instance, "C-100");
```

Việc tìm class và gọi method vẫn phụ thuộc class loader, module readability, export và các quy tắc reflection khác. Reflection không bỏ qua mọi giới hạn của JPMS.

### 6.2. Deep reflection vào private member

Giả sử framework cần gán field private:

```java
Field field = entityClass.getDeclaredField("id");
field.setAccessible(true);
field.set(entity, "INV-100");
```

Nếu package chứa `entityClass` chưa được mở cho module gọi, `setAccessible(true)` có thể thất bại với `InaccessibleObjectException`. Khi module đích khai báo `opens` đúng package cho module framework, deep reflection có thể được cho phép theo quy tắc của JPMS.

`trySetAccessible()` là lựa chọn hữu ích khi ứng dụng muốn kiểm tra khả năng mở trước khi thực hiện:

```java
if (field.trySetAccessible()) {
    field.set(entity, "INV-100");
} else {
    // Bao loi hoac dung API cong khai thay the.
}
```

Không nên gọi `setAccessible(true)` trên mọi field một cách mặc định. Nếu framework có thể dùng constructor, getter/setter hoặc public API, cách đó thường ít phụ thuộc vào chi tiết nội bộ hơn.

### 6.3. `IllegalAccessException` và `InaccessibleObjectException`

Hai lỗi phản ánh hai tình huống khác nhau:

- `IllegalAccessException` là checked exception có thể phát sinh khi reflection cố gọi một member nhưng không được phép truy cập theo quy tắc access hiện hành.
- `InaccessibleObjectException` là runtime exception được ném khi không thể thay đổi trạng thái accessible của một reflected object, thường do package trong named module chưa được mở cho module gọi.

Ở đường gọi bytecode thông thường, vi phạm quyền truy cập ở cấp linkage có thể dẫn đến `IllegalAccessError`. Vì vậy, hãy đọc loại lỗi chính xác và xác định đường truy cập là lời gọi bytecode hay reflection.

## 7. Ví dụ thiết kế module cho ứng dụng và framework

Giả sử có ba module:

- `com.acme.domain`: chứa entity và public domain API.
- `com.acme.orm`: framework ORM cần reflection vào entity.
- `com.acme.app`: ứng dụng sử dụng domain API.

Descriptor của domain:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.entity to com.acme.orm;
}
```

Descriptor của ORM:

```java
module com.acme.orm {
    requires com.acme.domain;
}
```

Descriptor của ứng dụng:

```java
module com.acme.app {
    requires com.acme.domain;
    requires com.acme.orm;
}
```

Kết quả:

- Ứng dụng đọc domain và truy cập package `com.acme.domain.api` vì package được export.
- Ứng dụng không tự động truy cập package `com.acme.domain.entity` bằng mã Java thông thường.
- ORM đọc domain và có quyền deep reflection vào package entity vì domain đã qualified-open package đó cho `com.acme.orm`.
- Một module thứ ba không có quyền deep reflection vào entity nếu không được mở.

```mermaid
flowchart LR
    APP[com.acme.app] -->|requires| DOMAIN[com.acme.domain]
    APP -->|requires| ORM[com.acme.orm]
    ORM -->|requires| DOMAIN
    DOMAIN -->|exports api| API[com.acme.domain.api]
    DOMAIN -.->|opens entity to ORM| ENTITY[com.acme.domain.entity]
```

Sơ đồ biểu diễn quan hệ dependency và quyền package. `requires` tạo readability; `exports` và `opens` xác định cách package được truy cập.

## 8. Automatic module và unnamed module

### 8.1. JAR trên module path không có `module-info.class`

Một JAR không có module descriptor rõ ràng nhưng được đặt trên module path có thể trở thành automatic module. Tên module có thể được lấy từ manifest attribute `Automatic-Module-Name`; nếu không có, tên có thể được suy ra từ tên JAR theo quy tắc đặt tên module.

Automatic module có một số đặc tính tương thích:

- Nó đọc các module khác trong cấu hình module graph.
- Các package của nó được export để module khác sử dụng.
- Nó giúp thư viện cũ tham gia module path mà chưa cần bổ sung `module-info.java`.

Đây là cầu nối di trú, không phải thiết kế encapsulation chặt. Khi phát hành thư viện dùng lâu dài trên module path, nên khai báo tên module ổn định và descriptor rõ ràng.

### 8.2. Unnamed module trên classpath

Các class được nạp từ classpath thuộc unnamed module của class loader tương ứng. Unnamed module có khả năng đọc các module quan sát được và các package của nó được export/open rộng theo quy tắc của JPMS. Tuy nhiên, named module không khai báo `requires` đến unnamed module.

Điều này giải thích vì sao một ứng dụng chạy trên classpath có thể hoạt động với nhiều truy cập reflection mà khi chuyển lên module path lại gặp lỗi encapsulation. Chuyển ứng dụng sang JPMS có nghĩa là cần thiết kế module graph và quyền package rõ ràng hơn.

## 9. Module path, classpath và cách chạy ứng dụng

Classpath và module path có vai trò khác nhau:

- `-cp` hoặc `-classpath` đưa class và JAR vào unnamed module.
- `--module-path` cung cấp các module để JVM phân giải module graph.
- `-m` hoặc `--module` chỉ định module và main class cần chạy.

Ví dụ biên dịch nhiều module từ module source path:

```bash
javac --module-source-path src -d out -m com.acme.domain,com.acme.orm,com.acme.app
```

Chạy ứng dụng:

```bash
java --module-path out -m com.acme.app/com.acme.app.Main
```

Nếu đưa một JAR lên module path, hãy xác định tên module mà JVM nhìn thấy. Không nên suy luận tên module chỉ từ package trong JAR.

## 10. Các lỗi thường gặp khi cấu hình readability, exports và opens

| Thông báo hoặc lỗi | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `package ... is not visible` | Module client không đọc module chứa package hoặc package không được export | Kiểm tra `requires`, module name và `exports` |
| `module ... does not read ...` | Thiếu quan hệ readability | Thêm `requires` phù hợp hoặc xem lại `requires transitive` |
| `package ... is not exported` | Module đích không export package cho client | Export package hoặc qualified export đúng module |
| `IllegalAccessError` | Bytecode gọi thành viên qua ranh giới module/access không còn hợp lệ | Kiểm tra runtime module descriptor và nguồn class |
| `InaccessibleObjectException` | Reflection muốn mở sâu member nhưng package chưa được opens | Thêm qualified `opens` hoặc điều chỉnh framework/API |
| `IllegalAccessException` | Reflection không được phép gọi member | Kiểm tra member access và module/package openness |
| `FindException: Module ... not found` | Module không có trong module path hoặc tên module sai | Kiểm tra module path và tên module thực tế |
| `ResolutionException` | Module graph không thể phân giải, chẳng hạn thiếu dependency hoặc xung đột package | Kiểm tra requires, phiên bản module và split package |
| `NoClassDefFoundError` | Class cần dùng không thể được nạp hoặc liên kết | Kiểm tra dependency, module readability và class loader |

Một lỗi truy cập ở compile time và lỗi runtime có thể khác nhau. Compiler có thể báo package không visible trước khi tạo bytecode; nếu bytecode được biên dịch trong môi trường khác hoặc được tạo bởi công cụ, JVM có thể phát hiện vấn đề lúc linking hoặc reflection.

## 11. Các tùy chọn mở quyền tạm thời trên command line

Trong giai đoạn di trú hoặc điều tra, launcher Java hỗ trợ một số tùy chọn để bổ sung quan hệ module mà không sửa ngay descriptor.

### 11.1. `--add-reads`

Thêm readability từ module nguồn đến module đích:

```bash
java --add-reads com.acme.app=com.acme.legacy -m com.acme.app/com.acme.app.Main
```

Tùy chọn này giúp module `com.acme.app` đọc `com.acme.legacy`. Nó không tự export package của module legacy.

### 11.2. `--add-exports`

Export một package cho module đích:

```bash
java --add-exports com.acme.legacy/com.acme.legacy.internal=com.acme.app -m com.acme.app/com.acme.app.Main
```

Nó mở quyền truy cập API thông thường vào package được chỉ định cho module đích. Nó không cho phép deep reflection vào private member như `opens`.

### 11.3. `--add-opens`

Mở package cho deep reflection:

```bash
java --add-opens com.acme.domain/com.acme.domain.entity=com.acme.orm -m com.acme.app/com.acme.app.Main
```

`--add-opens` thường được dùng khi framework cần truy cập field hoặc constructor không public. Nó không biến package thành API có thể import ở compile time.

### 11.4. `ALL-UNNAMED`

Nếu cần mở package cho code nằm trên classpath, có thể chỉ định `ALL-UNNAMED`:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-app.jar
```

Đây là quyền mở cho unnamed modules. Nó thường được dùng như giải pháp chuyển tiếp cho thư viện cũ, nhưng nên giới hạn package và thời gian sử dụng. Đừng thêm hàng loạt `--add-opens` để che một thiết kế module chưa rõ ràng.

Các tùy chọn `--add-reads`, `--add-exports` và `--add-opens` là công cụ vận hành hữu ích, nhưng nên xem chúng như cấu hình bổ sung có chủ đích. Với ứng dụng ổn định, hãy chuyển quan hệ cần thiết vào module descriptor hoặc thiết kế lại API để giảm phụ thuộc vào internals.

## 12. Công cụ kiểm tra module graph và descriptor

### 12.1. Xem descriptor của JAR

```bash
jar --describe-module --file billing.jar
```

Lệnh này hiển thị tên module, các package, requires, exports, opens và thông tin service nếu có. Nếu JAR không có descriptor tường minh, kết quả có thể cho biết nó được xem là automatic module.

### 12.2. Xem module resolution khi chạy

```bash
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main
```

Tùy chọn này hiển thị quá trình JVM phân giải module. Nó hữu ích khi một module không được tìm thấy, phiên bản không đúng hoặc dependency graph khác với dự kiến.

### 12.3. Phân tích dependency bằng `jdeps`

```bash
jdeps --module-path mods --check com.acme.app
```

`jdeps` có thể giúp phân tích dependency và cảnh báo về module descriptor hoặc phụ thuộc cần thiết. Kết quả phụ thuộc phiên bản JDK và cấu trúc artifact; hãy đọc cả output thay vì chỉ dựa vào exit code.

Có thể xem dependency ở cấp package/class bằng:

```bash
jdeps --module-path mods --recursive --summary application.jar
```

Các lệnh này giúp xác định module mà ứng dụng thực sự phụ thuộc, từ đó kiểm tra `requires` và `requires transitive` có được khai báo hợp lý hay không.

## 13. Thiết kế module với nguyên tắc quyền tối thiểu

Khi thiết kế module, hãy áp dụng các nguyên tắc sau:

- Export package API cần thiết, giữ package implementation ở trạng thái encapsulated.
- Dùng qualified exports khi chỉ một số module được phép sử dụng package.
- Mở package bằng qualified opens cho framework thật sự cần deep reflection.
- Tránh `open module` nếu chỉ một vài package cần reflection.
- Chỉ dùng `requires transitive` khi dependency xuất hiện trong API mà client cần đọc.
- Chỉ dùng `requires static` cho dependency có thể vắng mặt ở runtime mà không làm hỏng đường chạy thực tế.
- Tránh split package và nhiều bản thư viện không nhất quán trên module path.
- Dùng tên module ổn định khi phát hành thư viện; cân nhắc `Automatic-Module-Name` cho giai đoạn tương thích với JAR cũ.
- Hạn chế các tùy chọn `--add-opens` và `--add-exports` ở môi trường production; ghi rõ lý do và phạm vi nếu cần.
- Kiểm tra module graph trong CI để phát hiện dependency ngoài dự kiến.

Encapsulation ở cấp module giúp giảm phụ thuộc vào implementation detail. Khi package nội bộ không được export, thư viện có thể thay đổi class private/package-private mà không buộc client bên ngoài phụ thuộc vào chúng. Khi chỉ mở đúng package cho framework, ứng dụng vẫn hỗ trợ reflection mà giữ phần còn lại của module được đóng kín.

## 14. Quy trình chẩn đoán lỗi module access

Khi ứng dụng gặp lỗi package không visible hoặc reflection bị chặn, hãy làm theo trình tự:

1. **Xác định đường truy cập:** lỗi xảy ra khi biên dịch, khi JVM resolve lời gọi bytecode hay khi framework dùng reflection?
2. **Xác định module caller và module target:** kiểm tra tên module thực tế, class loader và module chứa class.
3. **Kiểm tra readability:** caller đã có `requires` hoặc quan hệ readability phù hợp chưa?
4. **Kiểm tra package directive:** package cần dùng đã được `exports` hoặc `opens` cho đúng module đích chưa?
5. **Kiểm tra access modifier:** class và member có đáp ứng quy tắc `public`, `protected`, package-private hoặc `private` không?
6. **Xem module descriptor thực tế:** dùng `jar --describe-module` và `java --show-module-resolution`.
7. **Xác định dependency và package trùng:** dùng `jdeps`, module path và nội dung JAR để tìm module bị thiếu hoặc xung đột.
8. **Thử quyền bổ sung có giới hạn:** dùng `--add-reads`, `--add-exports` hoặc `--add-opens` để xác nhận giả thuyết trong môi trường kiểm thử.
9. **Sửa thiết kế lâu dài:** cập nhật `module-info.java`, thay API reflection bằng public API nếu có thể hoặc cấu hình qualified opens chính xác.
10. **Chạy lại integration test:** dùng đúng module path và launcher options của môi trường triển khai.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `requires` cho phép truy cập mọi package của module | `requires` chỉ tạo readability; package vẫn cần được export |
| `exports` cho phép truy cập private member | `exports` công bố API thông thường; private vẫn bị Java access control giới hạn |
| `opens` cho phép import package ở compile time | `opens` phục vụ deep reflection ở runtime, không thay thế `exports` |
| `open module` tự export mọi package | Nó mở mọi package cho deep reflection, nhưng không export API cho compile-time access |
| `requires transitive` chỉ là cú pháp ngắn cho nhiều requires | Nó truyền readability đến module đọc module hiện tại |
| `requires static` có thể dùng cho mọi dependency tùy chọn | Chỉ phù hợp khi dependency có thể vắng ở runtime mà đường chạy không cần nó |
| Reflection luôn vượt qua module boundary | JPMS có thể chặn deep reflection bằng `InaccessibleObjectException` |
| `--add-opens` và `--add-exports` giống nhau | Một cái mở deep reflection; cái kia export cho truy cập Java thông thường |
| JAR trên classpath và module path có semantics giống nhau | Classpath dùng unnamed module; module path tham gia module resolution |
| Chỉ cần thêm `--add-reads` để sửa lỗi reflection | Readability không tự mở package; có thể cần `opens` |

## 16. Tự kiểm tra sau bài học

1. Một module đã `requires com.acme.billing` nhưng vẫn không import được `com.acme.billing.internal`. Cần kiểm tra directive nào?
2. Vì sao `requires transitive` có thể cần thiết khi public API của module A để lộ kiểu thuộc module B?
3. Phân biệt `exports com.acme.domain.entity` với `opens com.acme.domain.entity`.
4. Khi nào nên dùng qualified exports hoặc qualified opens?
5. Vì sao `open module` không thay thế `exports`?
6. Một ORM ném `InaccessibleObjectException` khi gán field private. Cần kiểm tra module nào và package nào?
7. Phân biệt `IllegalAccessError`, `IllegalAccessException` và `InaccessibleObjectException`.
8. `requires static` khác `requires` thông thường như thế nào ở runtime?
9. Dùng `jar --describe-module` và `java --show-module-resolution` để kiểm tra module graph của một ứng dụng.
10. Khi nào `--add-opens` là giải pháp chuyển tiếp phù hợp và vì sao không nên mở toàn bộ module một cách tùy tiện?

## Ghi nhớ

JPMS áp dụng nhiều lớp kiểm soát. `requires` xác định readability; `exports` công bố package cho mã Java thông thường; `opens` cho phép deep reflection ở runtime. Module phải đọc được module đích và package cần truy cập phải được công bố theo đúng cách, sau đó quy tắc access modifier của Java vẫn được áp dụng. `requires transitive` truyền readability cho client, còn `requires static` mô tả dependency tùy chọn ở runtime. Khi chẩn đoán, hãy xác định caller, target module, package và kiểu truy cập trước khi dùng `--add-reads`, `--add-exports` hoặc `--add-opens`; thiết kế lâu dài nên công bố API và mở reflection ở phạm vi nhỏ nhất cần thiết.
