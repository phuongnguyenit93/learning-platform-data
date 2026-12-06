# Xung đột package, thiếu module và thư viện chưa tương thích

Khi một ứng dụng Java chạy trên classpath hoặc module path, JVM phải xác định lớp nào được nạp, module nào được đưa vào module graph, package nào được phép truy cập và phiên bản thư viện nào thực sự được sử dụng. Một chương trình có thể biên dịch thành công nhưng thất bại khi chạy vì môi trường runtime thiếu module, có package bị chia tách, chọn nhầm phiên bản thư viện hoặc không đáp ứng quy tắc truy cập của Java Platform Module System (JPMS).

Các lỗi này thường xuất hiện sau khi thêm dependency, nâng cấp JDK, chuyển ứng dụng từ classpath sang module path, ghép nhiều JAR hoặc triển khai plugin. Một số lỗi được phát hiện ngay khi JVM xây dựng module graph; một số khác chỉ xuất hiện khi một lớp hoặc phương thức cụ thể được dùng lần đầu.

Bài học tập trung vào cách nhận diện xung đột package, thiếu module và không tương thích thư viện; phân biệt lỗi classpath với lỗi JPMS; sử dụng công cụ JDK và build tool để tìm dependency gây lỗi; rồi chọn cách sửa phù hợp mà không tạo thêm xung đột mới.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt classpath, module path, unnamed module, automatic module và named module.
2. Giải thích duplicate class và split package trong môi trường classpath.
3. Nhận diện split package và xung đột module trong JPMS.
4. Phân tích lỗi thiếu module, thiếu class, thiếu method và sai phiên bản class file.
5. Phân biệt readability, exports và opens trong module descriptor.
6. Dùng jar, jdeps, java unified logging và dependency tree để điều tra runtime.
7. Đánh giá tác động của automatic module, shading, relocation và các tùy chọn add-exports/add-opens.
8. Xây dựng quy trình xử lý dependency conflict và xác minh sau khi sửa.

## 1. Package, class, artifact và module là các khái niệm khác nhau

Trước khi điều tra xung đột, cần phân biệt các đơn vị mà Java và công cụ build sử dụng.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Package | com.example.payment | Namespace nhóm các kiểu Java. |
| Class | com.example.payment.Invoice | Một kiểu dữ liệu có tên nhị phân xác định. |
| JAR artifact | payment-client-2.4.jar | Gói chứa class, resource và metadata. |
| Maven/Gradle coordinate | com.example:payment-client:2.4 | Định danh artifact trong hệ thống quản lý dependency. |
| Module name | com.example.payment | Tên module được khai báo trong module-info hoặc suy ra cho automatic module. |
| Module version | 2.4 | Metadata phiên bản module nếu được khai báo; không phải cơ chế tự giải quyết mọi version conflict. |

Tên package không phải tên module. Một module có thể chứa nhiều package; một package cũng có thể xuất hiện trong nhiều JAR trên classpath.

Tên artifact và module name cũng không nhất thiết giống nhau. Ví dụ artifact payment-client-2.4.jar có thể khai báo module name com.example.payment-api. Khi dùng module path, cần kiểm tra tên module thực tế bằng công cụ JDK thay vì đoán từ tên file.

### 1.1. Danh tính của một class

Trong JVM, danh tính kiểu runtime về cơ bản gắn với tên nhị phân của lớp và defining class loader. Hai lớp có cùng tên nhưng được định nghĩa bởi hai loader khác nhau là hai kiểu khác nhau.

Điều này quan trọng trong hệ thống plugin, application server và ứng dụng dùng nhiều phiên bản thư viện. Một dependency có thể xuất hiện ở nhiều nơi, nhưng việc chọn lớp cụ thể phụ thuộc loader và cấu hình runtime.

Module bổ sung quy tắc tổ chức, readability và access control. Module name không thay thế defining class loader trong danh tính runtime của class.

### 1.2. Ba dạng không tương thích thường gặp

- **Trùng lớp hoặc package:** nhiều JAR chứa cùng tên lớp hoặc cùng package, khiến việc chọn lớp và quyền truy cập trở nên mơ hồ hoặc sai.
- **Thiếu thành phần:** module hoặc class cần thiết không có trong runtime image, module path hoặc classpath.
- **Không tương thích phiên bản:** mã được biên dịch với API hoặc bytecode khác với thư viện/JDK thực tế lúc chạy.

Một ứng dụng có thể gặp đồng thời nhiều dạng. Ví dụ, nâng cấp một thư viện có thể đưa vào module name mới, đồng thời thay đổi method signature và tạo split package với JAR cũ.

## 2. Classpath và module path xử lý package khác nhau

### 2.1. Classpath: các JAR thuộc unnamed module

Khi chạy ứng dụng theo classpath truyền thống, các lớp trên classpath được nạp vào unnamed module gắn với class loader tương ứng. Classpath không có module descriptor tường minh để khai báo requires, exports hay opens.

Ví dụ:

~~~bash
java -cp "app.jar;lib/*" com.example.Main
~~~

Trên Windows, dấu chấm phẩy thường phân tách các phần tử classpath; trên Linux/macOS thường dùng dấu hai chấm.

Nếu nhiều JAR chứa cùng một class, kết quả phụ thuộc class loader và thứ tự tìm kiếm. Với class loader hệ thống thông thường, lớp đầu tiên được tìm thấy có thể được nạp; các bản còn lại không tự động hợp nhất.

Ví dụ:

~~~text
lib/
  payment-api-1.8.jar
  payment-api-2.4.jar
  payment-adapter.jar
~~~

Cả hai phiên bản payment-api có thể chứa com.example.payment.Client. Nếu runtime nạp Client từ bản 1.8 nhưng adapter được biên dịch với API 2.4, lỗi có thể chỉ xuất hiện khi gọi method mới.

### 2.2. Duplicate class trên classpath

Duplicate class xảy ra khi nhiều JAR chứa cùng tên nhị phân, ví dụ com.example.util.Strings. Class loader chọn một định nghĩa theo quy tắc tìm kiếm; JVM không tự kiểm tra rằng hai bản có cùng nội dung hoặc tương thích.

Hệ quả có thể gồm:

- Hành vi khác nhau tùy thứ tự classpath.
- NoSuchMethodError hoặc NoSuchFieldError khi caller và callee được biên dịch với API khác nhau.
- ClassCastException nếu cùng tên lớp được định nghĩa bởi loader khác nhau.
- Resource hoặc service descriptor bị chọn thiếu hoặc không theo thứ tự mong đợi.
- Khó tái hiện lỗi khi thứ tự JAR khác giữa máy phát triển và production.

Cách xử lý tốt là xác định artifact nào thực sự cần thiết và loại bỏ bản trùng không dùng. Đổi thứ tự classpath có thể che lỗi trong ngắn hạn nhưng thường không giải quyết nguyên nhân.

### 2.3. Split package trên classpath

Split package nghĩa là các lớp cùng một package được phân tán qua nhiều JAR. Trên classpath truyền thống, đây là cách đóng gói có thể gặp và không nhất thiết khiến JVM từ chối chương trình.

Ví dụ:

~~~text
legacy-core.jar
  com/example/legacy/Parser.class

legacy-extra.jar
  com/example/legacy/Formatter.class
~~~

Cả hai JAR cùng đóng góp package com.example.legacy. Nếu class loader nhìn thấy cả hai, các lớp có thể được sử dụng như một package runtime theo quy tắc của loader.

Tuy nhiên, split package trên classpath vẫn có rủi ro:

- Khó xác định artifact nào sở hữu package.
- Có thể có class trùng tên giữa các JAR.
- Thay đổi classpath có thể làm thay đổi lớp được chọn.
- Khi chuyển sang named module, cấu trúc này có thể không còn hợp lệ.
- Package-private access phụ thuộc định nghĩa runtime package, trong đó defining loader cũng quan trọng.

### 2.4. Module path: module graph và ranh giới package

Khi chạy trên module path, JVM tìm các module và xây dựng module graph từ các module gốc cùng quan hệ requires. Named module có module descriptor xác định tên, dependency, package export/open và service.

~~~bash
java --module-path "mods;lib" --module com.example.app/com.example.app.Main
~~~

Trong JPMS, package là đơn vị được module sở hữu. Hai named module trong cùng configuration/layer không thể tùy ý cùng định nghĩa một package như cách nhiều JAR có thể cùng đóng góp package trên classpath. Split package giữa các named module thường bị từ chối trong quá trình resolution hoặc khi tạo module layer.

Thông báo cụ thể phụ thuộc vị trí phát hiện xung đột và phiên bản runtime. Có thể gặp ResolutionException hoặc LayerInstantiationException với nội dung chỉ ra package bị xuất hoặc xuất hiện từ nhiều module.

Điểm cần nhớ: cấu trúc package từng chạy được trên classpath có thể không chuyển thẳng sang module path.

### 2.5. Ví dụ split package giữa hai named module

Giả sử có hai module:

~~~text
module com.example.billing.core
  package com.example.billing

module com.example.billing.extension
  package com.example.billing
~~~

Cả hai cùng khai báo package com.example.billing. Khi đưa chúng vào cùng module configuration/layer, module system có thể từ chối vì package bị chia giữa các module.

Cách tổ chức phù hợp hơn là:

- Đặt các lớp thuộc cùng package vào một module.
- Tách API và implementation sang các package khác nhau.
- Dùng package con như com.example.billing.api và com.example.billing.extension nếu ranh giới thiết kế phù hợp.
- Nếu cần hợp nhất thư viện legacy, xem xét đóng gói lại thành một module duy nhất hoặc dùng cơ chế patch có kiểm soát trong giai đoạn chuyển đổi.

Không nên đổi tên package máy móc nếu package-private access, serialization name, reflection hoặc API công khai phụ thuộc tên cũ. Cần kiểm tra tác động tới binary compatibility.

## 3. Named module, automatic module và unnamed module

### 3.1. Named module

Một named module có module descriptor, thường được biên dịch từ module-info.java:

~~~java
module com.example.billing {
    requires java.sql;
    exports com.example.billing.api;
}
~~~

- requires khai báo module mà module hiện tại cần đọc.
- exports công khai package cho module khác theo quy tắc JPMS.
- opens cho phép truy cập reflective sâu vào package theo phạm vi được khai báo.
- uses và provides khai báo service consumer/provider.

Named module tạo ranh giới rõ hơn cho dependency và API. Một package không được export không tự động trở thành API công khai cho module khác.

### 3.2. Automatic module

Một JAR không có module-info nhưng được đặt trên module path có thể trở thành automatic module.

Tên module có thể được lấy từ manifest Automatic-Module-Name nếu JAR khai báo; nếu không, tên có thể được suy ra từ tên file JAR. Tên suy ra có thể thay đổi khi tên file hoặc phiên bản artifact thay đổi.

Automatic module có hành vi tương thích rộng:

- Đọc các module khác theo quy tắc của automatic module.
- Export tất cả package của nó.
- Có thể dùng như bước trung gian khi chuyển thư viện từ classpath sang JPMS.

Ví dụ, JAR có thể khai báo:

~~~text
Automatic-Module-Name: com.example.legacy
~~~

Việc khai báo tên ổn định giúp tránh phụ thuộc vào tên file. Tuy vậy, automatic module không có ranh giới package/access chặt như explicit named module và có thể làm lộ nhiều package hơn mức cần thiết.

### 3.3. Unnamed module

Các lớp được nạp từ classpath thuộc unnamed module tương ứng với class loader. Unnamed module thường được dùng để duy trì khả năng chạy ứng dụng chưa modular hóa.

Một số điểm:

- Không có module-info.java cho unnamed module.
- Mã trong unnamed module có quyền truy cập rộng theo mô hình tương thích classpath, nhưng named module không tự động đọc unnamed module.
- Khi cần, có thể bổ sung readability bằng tùy chọn --add-reads trong thời gian chuyển đổi.
- Không nên xem unnamed module như một named module có tên đặc biệt; quy tắc và khả năng đóng gói khác nhau.

### 3.4. So sánh ba dạng module

| Đặc điểm | Named module | Automatic module | Unnamed module |
|---|---|---|---|
| Nguồn | module-info.java | JAR trên module path không có descriptor | Classpath |
| Tên | Khai báo trong descriptor | Manifest hoặc suy ra từ tên JAR | Không có tên module tường minh |
| Readability | Theo requires và các quy tắc JPMS | Có khả năng đọc rộng | Có khả năng đọc rộng theo quy tắc unnamed module |
| Export package | Chỉ package được khai báo export | Tất cả package | Không có exports descriptor |
| Mức kiểm soát | Cao | Trung gian | Tương thích classpath |
| Vai trò thường gặp | Module đã modular hóa | Cầu nối cho thư viện legacy | Ứng dụng/thư viện chưa modular hóa |

## 4. Thiếu module và thiếu class

Một dependency có thể được khai báo trong source hoặc module descriptor nhưng không có ở runtime. Cần xác định đang thiếu module ở bước xây dựng module graph hay thiếu class khi một lệnh thực thi được chạy.

### 4.1. Thiếu module trên module path

Ví dụ module-info.java:

~~~java
module com.example.app {
    requires com.example.payment;
}
~~~

Nếu module com.example.payment không có trong module path hoặc runtime image, JVM không thể giải quyết dependency.

Có thể gặp lỗi dạng:

~~~text
java.lang.module.FindException:
Module com.example.payment not found, required by com.example.app
~~~

Đây là lỗi tìm module trong quá trình tìm/resolve module. Cần kiểm tra module path, tên module thực tế và cách đóng gói runtime.

Tên module trong requires phải khớp tên module, không nhất thiết khớp tên artifact Maven/Gradle hoặc tên file JAR.

### 4.2. Thiếu class trên classpath hoặc trong module

Nếu module graph được xây dựng nhưng một class cần thiết không thể được tìm thấy khi runtime sử dụng nó, có thể gặp NoClassDefFoundError.

Nếu chương trình chủ động tìm lớp theo tên bằng API reflection và loader không tìm thấy, có thể nhận ClassNotFoundException.

| Lỗi | Ngữ cảnh thường gặp |
|---|---|
| FindException | Không tìm thấy module cần thiết khi tìm/resolve module. |
| ResolutionException | Module graph không thể được resolve do dependency hoặc ràng buộc module. |
| ClassNotFoundException | API tìm lớp theo tên không tìm thấy lớp. |
| NoClassDefFoundError | JVM cần một định nghĩa lớp trong quá trình liên kết/thực thi nhưng không thể cung cấp. |

NoClassDefFoundError cũng có thể là hậu quả của initialization thất bại trước đó. Vì vậy, phải xem thông báo và cause chain thay vì kết luận mọi trường hợp đều thiếu JAR.

### 4.3. requires static và dependency tùy chọn

JPMS hỗ trợ requires static để biểu thị dependency cần khi biên dịch nhưng có thể không có trong runtime module graph.

Ví dụ:

~~~java
module com.example.app {
    requires static com.example.metrics;
}
~~~

Điều này hữu ích với tích hợp tùy chọn như metrics adapter hoặc annotation processor API. Tuy nhiên, nếu mã runtime thực sự dùng class của module tùy chọn mà module đó không có mặt, ứng dụng vẫn có thể lỗi khi đường code liên quan được thực thi.

requires static không tự biến mọi tham chiếu tới module thành an toàn khi thiếu dependency. Cần cô lập phần tích hợp tùy chọn và kiểm tra sự hiện diện trước khi gọi.

### 4.4. Thiếu module do runtime image tối giản

Ứng dụng chạy bằng custom runtime image được tạo bởi jlink có thể thiếu module mà JDK đầy đủ vốn có.

Ví dụ, ứng dụng dùng JDBC driver hoặc logging module nhưng image chỉ chứa một tập module tối thiểu. Khi chạy, JVM có thể báo thiếu module hoặc class.

Kiểm tra danh sách module trong image:

~~~bash
java --list-modules
~~~

Với runtime image cụ thể, chạy lệnh java thuộc image đó, không phải một JDK khác trên máy phát triển.

Khi tạo image, cần xác định dependency module bằng công cụ như jdeps và cấu hình jlink đúng với module graph cần thiết.

## 5. Readability, exports và opens: ba điều kiện truy cập khác nhau

Một module có thể tồn tại nhưng code vẫn không được phép sử dụng package hoặc truy cập thành viên. Cần phân biệt ba khái niệm.

### 5.1. Readability: module có đọc module khác không?

Nếu module A dùng kiểu từ module B, module A cần đọc module B. Quan hệ này thường được khai báo bằng requires:

~~~java
module com.example.app {
    requires com.example.payment;
}
~~~

requires transitive còn cho phép module phụ thuộc gián tiếp tiếp tục đọc dependency đó khi API công khai của module hiện tại làm lộ kiểu từ dependency:

~~~java
module com.example.payment.client {
    requires transitive com.example.payment.api;
    exports com.example.payment.client;
}
~~~

Nếu module không đọc module chứa kiểu cần dùng, compiler có thể báo package không được export hoặc module không đọc module đó. Ở runtime, truy cập không hợp lệ có thể dẫn tới lỗi liên kết hoặc truy cập tùy tình huống.

### 5.2. Exports: package có được truy cập như API không?

Module có thể export package:

~~~java
module com.example.payment {
    exports com.example.payment.api;
}
~~~

Qualified export chỉ cho phép một số module cụ thể truy cập package:

~~~java
module com.example.payment {
    exports com.example.payment.internal to com.example.payment.adapter;
}
~~~

Exports kiểm soát truy cập tới public/protected type và thành viên theo quy tắc Java access control giữa các module. Nó không đồng nghĩa với việc mọi private member đều có thể được truy cập bằng reflection.

Nếu module B có package nhưng không export cho module A, A không thể coi package đó là API công khai chỉ vì B có mặt trên module path.

### 5.3. Opens: cho phép deep reflection

Một số framework cần truy cập private field, constructor hoặc method bằng reflection. JPMS có cơ chế opens:

~~~java
module com.example.domain {
    opens com.example.domain.model;
}
~~~

Qualified opens giới hạn module được phép reflective access:

~~~java
module com.example.domain {
    opens com.example.domain.model to com.example.orm;
}
~~~

Exports chủ yếu phục vụ truy cập kiểu và thành viên công khai theo ngôn ngữ; opens phục vụ deep reflection tới các thành viên không công khai trong package.

Một lỗi InaccessibleObjectException khi framework cố setAccessible(true) thường hướng tới package chưa được mở phù hợp. Mở package bằng opens hoặc --add-opens có thể giải quyết trong ngắn hạn; về lâu dài nên thiết kế API hoặc cấu hình framework theo cơ chế được hỗ trợ.

### 5.4. Bảng phân biệt

| Câu hỏi | Cơ chế | Khai báo |
|---|---|---|
| Module A có đọc module B không? | Readability | requires / requires transitive |
| Module B có công khai package cho A không? | Export | exports / exports ... to |
| Framework có được deep reflection vào package không? | Open | opens / opens ... to |

Một module có thể đọc module khác nhưng vẫn không truy cập được package chưa export. Package có thể export nhưng không được deep reflection vào private member nếu chưa mở. Cần chẩn đoán đúng điều kiện bị thiếu.

## 6. Thư viện chưa tương thích: source, binary và behavior

Không phải mọi dependency conflict đều là lỗi module. Một thư viện có thể được tìm thấy, nạp thành công và vẫn không tương thích với code gọi nó.

### 6.1. Source compatibility

Source compatibility nói về việc mã nguồn cũ có thể biên dịch lại với phiên bản thư viện mới hay không.

Ví dụ, thư viện bỏ một method public mà ứng dụng đang gọi. Sau khi nâng cấp, source có thể không biên dịch được và báo cannot find symbol.

Source compatibility thường được kiểm tra ở thời điểm build.

### 6.2. Binary compatibility

Binary compatibility nói về khả năng tiếp tục chạy bytecode đã biên dịch với phiên bản thư viện mới.

Nếu ứng dụng đã được biên dịch với method calculate(int) nhưng runtime library không còn method đó, JVM có thể ném NoSuchMethodError khi lệnh invoke được resolution/thực thi.

Các thay đổi có thể phá binary compatibility:

- Xóa hoặc đổi tên method/field.
- Đổi descriptor của method, gồm kiểu tham số hoặc kiểu trả về.
- Đổi method instance thành static hoặc ngược lại.
- Làm giảm khả năng truy cập của thành viên.
- Thay đổi quan hệ class/interface theo cách không tương thích.
- Thay đổi abstract/concrete method gây lỗi với implementation cũ.

### 6.3. Behavioral compatibility

Một thư viện có thể vẫn biên dịch và chạy nhưng thay đổi hành vi:

- Giá trị mặc định thay đổi.
- Thứ tự xử lý thay đổi.
- Timeout hoặc retry policy thay đổi.
- Validation nghiêm ngặt hơn.
- Exception được ném trong tình huống trước đây không lỗi.
- Serialization format hoặc giao thức mạng thay đổi.

Đây là behavioral incompatibility. JVM không thể tự phát hiện mọi trường hợp vì chữ ký class/method vẫn hợp lệ.

### 6.4. Module version không tự giải quyết dependency version conflict

JPMS có thể lưu module version metadata, nhưng requires trong module descriptor tham chiếu tên module chứ không phải một biểu thức version range như hệ thống quản lý dependency.

Module system không tự chọn phiên bản thư viện theo semantic versioning. Việc chọn artifact version thường do Maven, Gradle, hệ thống đóng gói hoặc runtime image quyết định.

Vì vậy, một module graph hợp lệ vẫn có thể chứa phiên bản thư viện có hành vi không tương thích với ứng dụng.

## 7. Các lỗi tương thích thường gặp

| Lỗi | Ý nghĩa thường gặp | Dữ liệu cần kiểm tra |
|---|---|---|
| UnsupportedClassVersionError | Class file được biên dịch cho phiên bản Java mới hơn runtime hỗ trợ | JDK biên dịch, JDK chạy, major version của class file |
| NoSuchMethodError | Bytecode gọi method không có trong class runtime | Method descriptor và JAR thực tế |
| NoSuchFieldError | Bytecode tham chiếu field không có trong class runtime | Field name/type và JAR thực tế |
| AbstractMethodError | Runtime object không cung cấp implementation phù hợp cho method được gọi | Phiên bản interface, implementation và dependency |
| IncompatibleClassChangeError | Cấu trúc class/interface hoặc loại thành viên thay đổi không tương thích | API compile-time và runtime |
| IllegalAccessError | Truy cập thành viên/type không hợp lệ ở runtime | Modifier, package và module exports |
| ClassCastException | Object không thuộc kiểu runtime mà caller mong đợi | Defining loader của hai kiểu |
| InaccessibleObjectException | Reflection bị chặn bởi module access | opens, --add-opens và module đích |
| NoClassDefFoundError | Class cần thiết không thể được cung cấp khi runtime dùng nó | Classpath/module path, loader và cause chain |

### 7.1. UnsupportedClassVersionError

Mỗi class file có major version tương ứng với mức Java mà compiler target. Nếu runtime quá cũ để hiểu class file, JVM có thể ném UnsupportedClassVersionError.

Có thể kiểm tra class file bằng:

~~~bash
javap -verbose path/to/SomeClass.class
~~~

Tìm dòng major version. Sau đó so sánh với JDK runtime thực tế:

~~~bash
java -version
javac -version
~~~

Lưu ý java và javac có thể trỏ tới hai JDK khác nhau trên PATH. Trong container hoặc service, cần kiểm tra binary thực sự được dùng bởi tiến trình.

Cách sửa thường là nâng runtime lên phiên bản phù hợp hoặc biên dịch dependency với target tương thích. Chỉ đổi target của ứng dụng không giúp nếu một dependency vẫn chứa class file mới hơn runtime.

### 7.2. NoSuchMethodError và dependency mediation

Ví dụ:

~~~java
// Ứng dụng được biên dịch với thư viện phiên bản mới:
client.send(request, timeout);
~~~

Runtime lại nạp phiên bản cũ chỉ có:

~~~java
client.send(request);
~~~

Ứng dụng có thể biên dịch thành công trên máy phát triển nhưng ném NoSuchMethodError trong production nếu classpath runtime chọn bản cũ.

Cần kiểm tra dependency graph để xác định ai kéo phiên bản cũ vào, sau đó align phiên bản hoặc exclude dependency không mong muốn. Không nên chỉ copy thêm JAR mới vào thư mục lib vì có thể tạo duplicate class.

### 7.3. AbstractMethodError

Một implementation có thể được biên dịch trước khi interface thêm một abstract method. Khi runtime dùng interface mới với implementation cũ, lời gọi method mới có thể gây AbstractMethodError.

Cần đồng bộ phiên bản API và implementation, hoặc cung cấp default method/implementation tương thích theo thiết kế thư viện.

### 7.4. InaccessibleObjectException

Framework reflection có thể truy cập private member trong JDK cũ nhưng bị chặn khi chạy trên module system chặt hơn.

Ví dụ, một framework cố mở private member của package java.base/java.lang. Có thể cần tùy chọn:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

Tùy chọn này mở package cho deep reflection từ unnamed module. Nó là biện pháp tương thích có phạm vi rộng; nếu framework đã được nâng cấp để dùng API công khai hoặc module descriptor phù hợp, nên ưu tiên giải pháp đó.

## 8. Automatic module và migration từ classpath

### 8.1. Chuyển thư viện legacy lên module path

Một JAR cũ không có module-info có thể được dùng như automatic module trên module path. Điều này giúp ứng dụng modular hóa từng phần mà chưa cần sửa ngay mọi dependency.

Tuy nhiên, automatic module:

- Export toàn bộ package.
- Có readability rộng.
- Có thể tạo split package với module khác.
- Tên module suy ra từ tên JAR có thể không ổn định.
- Không thể diễn đạt ranh giới API chính xác như explicit module.

Nếu duy trì thư viện lâu dài, nhà phát hành nên cung cấp module-info hoặc Automatic-Module-Name ổn định.

### 8.2. Xác định tên module thực tế

Dùng:

~~~bash
jar --describe-module --file payment-client-2.4.jar
~~~

Lệnh cho biết module name, package và metadata module mà JAR cung cấp. Với JAR không có descriptor, công cụ có thể cho biết tên automatic module được suy ra.

Không nên viết requires theo tên file hoặc artifact coordinate trước khi kiểm tra module name thực tế.

### 8.3. Tránh trộn classpath và module path tùy tiện

Một ứng dụng có thể dùng cả classpath và module path, nhưng cần hiểu thành phần nào thuộc unnamed module và thành phần nào thuộc named module.

Các thư viện legacy trên classpath có thể không nhìn thấy named module theo cách mong đợi. Named module cũng không tự động đọc unnamed module. Trong giai đoạn chuyển đổi, có thể cần --add-reads hoặc đưa dependency lên module path theo kế hoạch.

Không nên thêm toàn bộ thư viện lên module path chỉ để làm biến mất một lỗi classpath. Hãy xác định package ownership, module name và dependency graph trước.

## 9. Công cụ điều tra module và dependency

### 9.1. jar --describe-module

Dùng để xem descriptor và module name:

~~~bash
jar --describe-module --file lib/payment-client.jar
~~~

Câu hỏi cần trả lời:

- JAR có module-info không?
- Module name là gì?
- Nếu là automatic module, tên suy ra là gì?
- Module chứa package nào?
- Có uses/provides hoặc requires nào được khai báo?

### 9.2. java --show-module-resolution

Khi khởi chạy modular application:

~~~bash
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main
~~~

Tùy chọn này in thông tin module resolution, giúp thấy module nào được tìm và đưa vào graph.

Nếu thiếu module, kiểm tra:

- Module path có đúng thư mục không?
- Tên module có khớp requires không?
- JAR có thực sự chứa module đó không?
- Có nhiều JAR trùng module name không?
- Module có nằm trong runtime image đang chạy không?

### 9.3. java --validate-modules

Có thể dùng chế độ kiểm tra module:

~~~bash
java --module-path mods --validate-modules
~~~

Tùy phiên bản JDK và cách tổ chức module path, công cụ có thể báo các vấn đề như module không hợp lệ, xung đột package hoặc module không thể resolve.

Đây là bước kiểm tra sớm trước khi chạy workload. Nó không thay thế việc kiểm tra dependency graph của build tool hoặc thử ứng dụng thực tế.

### 9.4. jdeps

jdeps phân tích dependency ở cấp class/package/module. Ví dụ:

~~~bash
jdeps --summary app.jar
jdeps --print-module-deps app.jar
jdeps --check com.example.app
~~~

- --summary tóm tắt dependency.
- --print-module-deps ước tính danh sách module JDK cần thiết cho ứng dụng.
- --check kiểm tra dependency của module được chỉ định trong ngữ cảnh phù hợp.

Kết quả jdeps là dữ liệu hỗ trợ. Reflection, service loading, JNI và tên class được tạo động có thể không được phát hiện đầy đủ bằng phân tích tĩnh.

### 9.5. JVM class loading log

Khi nghi ngờ runtime chọn nhầm JAR hoặc class, bật unified logging:

~~~bash
java -Xlog:class+load=info -cp "app.jar;lib/*" com.example.Main
~~~

Log class loading có thể cho thấy lớp được nạp và nguồn tương ứng. Hãy lọc theo tên lớp lỗi để xác định JAR hoặc module thực tế.

Trên các JDK cũ, có thể dùng -verbose:class. Cú pháp và mức chi tiết tùy phiên bản; dùng java -Xlog:help để xem tag khả dụng.

### 9.6. Dependency tree của Maven và Gradle

Với Maven:

~~~bash
mvn dependency:tree -Dverbose
~~~

Lệnh giúp xem dependency trực tiếp, transitive dependency và các phiên bản bị chọn/omitted.

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency payment-client --configuration runtimeClasspath
~~~

Trên Windows có thể dùng gradlew.bat thay cho ./gradlew.

Dependency tree trả lời câu hỏi artifact nào kéo phiên bản nào vào. Sau đó cần so sánh với class loading log để xác nhận artifact được đóng gói và nạp ở runtime có đúng là bản build tool đã chọn hay không.

## 10. Các tùy chọn tương thích JPMS

Một số tùy chọn launcher giúp ứng dụng cũ chạy trong module system. Chúng hữu ích trong migration, nhưng nên được ghi nhận và thu hẹp phạm vi.

### 10.1. --add-reads

Bổ sung quan hệ readability:

~~~bash
--add-reads com.example.app=ALL-UNNAMED
~~~

Ví dụ này cho phép named module com.example.app đọc unnamed module. Nó không tự export package hoặc mở private member.

### 10.2. --add-exports

Export một package cho module đích:

~~~bash
--add-exports java.base/sun.nio.ch=ALL-UNNAMED
~~~

Tùy chọn này có thể cho phép code truy cập package nội bộ hoặc package chưa export theo descriptor. Dùng package nội bộ JDK là rủi ro tương thích vì API có thể thay đổi giữa các phiên bản Java.

### 10.3. --add-opens

Mở package cho deep reflection:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

Dùng khi framework cần reflective access tới private member. Nó không thay thế readability hoặc exports cho truy cập kiểu thông thường.

### 10.4. --add-modules

Thêm module làm root trong quá trình resolution:

~~~bash
--add-modules java.sql,java.management
~~~

Tùy chọn này hữu ích khi module không được kéo vào từ root module hiện tại nhưng ứng dụng cần nó trong runtime graph.

### 10.5. --patch-module

Đưa thêm class/resource vào một module cụ thể:

~~~bash
--patch-module com.example.app=patches/com.example.app
~~~

Đây là công cụ đặc biệt để vá module trong một số kịch bản test, migration hoặc triển khai. Không nên dùng để che giấu package ownership sai hoặc tạo một cơ chế phân phối thư viện lâu dài thiếu kiểm soát.

### 10.6. Khi nào nên dùng và khi nào nên loại bỏ?

| Tùy chọn | Giải quyết | Điều không giải quyết |
|---|---|---|
| --add-reads | Thiếu readability | Không tạo class/module còn thiếu |
| --add-exports | Package chưa export cho module đích | Không mở private member cho deep reflection |
| --add-opens | Reflection sâu bị chặn | Không sửa API binary không tương thích |
| --add-modules | Module cần thiết chưa được đưa vào graph | Không tự cung cấp JAR/module bị thiếu |
| --patch-module | Thêm hoặc thay class trong một module | Không tự giải quyết version conflict tổng thể |

Mỗi tùy chọn nên có issue hoặc ghi chú kỹ thuật nêu rõ module/package, framework cần nó, phiên bản áp dụng và kế hoạch bỏ khi dependency được nâng cấp.

## 11. Shading, relocation và đóng gói thư viện

### 11.1. Shading là gì?

Shading gộp nội dung nhiều JAR vào một artifact, đôi khi đổi package của một dependency để tránh xung đột tên.

Ví dụ:

~~~text
org.vendor.json
    |
    | relocate
    v
com.example.internal.vendor.json
~~~

Relocation có thể hữu ích khi ứng dụng cần giữ một phiên bản dependency riêng tư mà không muốn đụng với phiên bản do môi trường cung cấp.

### 11.2. Rủi ro khi relocation

Đổi package không chỉ là thay tên file class. Cần kiểm tra:

- Tên class được lưu trong string cho reflection.
- META-INF/services provider descriptor.
- ServiceLoader metadata và module-info.
- Serialization name hoặc schema có chứa tên lớp.
- Resource path theo package.
- JNI symbol hoặc native library.
- Framework configuration và annotation scanning.
- Signature hoặc generic metadata được thư viện khác đọc.

Nếu shade plugin không cập nhật service descriptor hoặc module metadata đúng cách, ứng dụng có thể khởi động nhưng không tìm được provider.

### 11.3. Không shade API dùng chung một cách tùy tiện

Nếu framework và plugin cần trao đổi object qua một interface, interface đó phải có một định nghĩa thống nhất trong namespace chung. Relocate hoặc đóng gói hai bản API có thể tạo hai kiểu runtime khác nhau và dẫn tới ClassCastException.

Thường chỉ nên relocate dependency nội bộ mà API không để lộ ra ngoài ranh giới module/plugin.

## 12. Quy trình xử lý dependency conflict

Khi ứng dụng báo lỗi sau khi thêm hoặc nâng cấp thư viện, thực hiện theo thứ tự:

### Bước 1: Ghi lại môi trường thực tế

Thu thập:

- Phiên bản java -version.
- Phiên bản compiler và target bytecode.
- Lệnh khởi chạy đầy đủ.
- Classpath hoặc module path thực tế.
- Runtime image/module list nếu dùng jlink.
- Dependency lockfile hoặc dependency report.
- Stack trace đầy đủ và cause chain.

Không dùng cấu hình máy phát triển để thay thế dữ liệu của tiến trình production.

### Bước 2: Phân loại lỗi

Xác định lỗi thuộc nhóm nào:

- Module không được tìm thấy.
- Package/module bị xung đột.
- Readability/exports/opens không đủ.
- Class không tìm thấy.
- Class file không tương thích JDK.
- Method/field không tương thích binary.
- Kiểu bị nạp bởi nhiều class loader.
- Hành vi thư viện thay đổi.

Phân loại đúng giúp chọn công cụ và tránh thay đổi classpath một cách ngẫu nhiên.

### Bước 3: Xác định artifact và module thực tế

Dùng dependency tree để xem build tool chọn artifact nào. Dùng jar --describe-module để xem module name. Dùng class loading log để xác định JAR hoặc module được runtime nạp.

Nếu tên file, module name và artifact coordinate khác nhau, ghi nhận cả ba để tránh nhầm lẫn.

### Bước 4: Tìm xung đột package/class

Kiểm tra:

- Có nhiều JAR chứa cùng class không?
- Có package bị chia giữa named module không?
- Có API bị đóng gói trùng trong plugin không?
- Có resource/service descriptor cùng tên cần hợp nhất không?

Trên classpath, xác định thứ tự loader và nguồn lớp. Trên module path, xác định package ownership và module graph.

### Bước 5: Chọn cách sửa có chủ đích

Ưu tiên:

1. Dùng một phiên bản dependency tương thích cho toàn ứng dụng.
2. Align dependency qua BOM hoặc version catalog.
3. Exclude dependency transitive không mong muốn.
4. Nâng framework hoặc adapter để hỗ trợ API mới.
5. Chia lại module/package để loại split package.
6. Tách plugin bằng loader riêng và API dùng chung.
7. Chỉ dùng add-reads/add-exports/add-opens như biện pháp migration có kiểm soát.
8. Dùng shading/relocation khi dependency thực sự cần cô lập và có thể xử lý metadata đi kèm.

### Bước 6: Xác minh runtime sau khi sửa

- Chạy dependency tree lại.
- Kiểm tra module graph.
- Kiểm tra class loading log.
- Chạy ứng dụng với đúng JDK và lệnh production.
- Thử đường code trước đó gây lỗi, không chỉ kiểm tra startup.
- Xác minh ServiceLoader, reflection và resource lookup nếu có.
- Kiểm tra các tính năng tùy chọn và plugin có thể chỉ được dùng muộn.

Một ứng dụng khởi động thành công chưa chứng minh mọi dependency lazy đều tương thích.

## 13. Ví dụ chẩn đoán tổng hợp

### 13.1. Ứng dụng modular thiếu module

module-info.java:

~~~java
module com.example.report {
    requires com.example.pdf;
    exports com.example.report.api;
}
~~~

Runtime command:

~~~bash
java --module-path mods --module com.example.report/com.example.report.Main
~~~

Lỗi:

~~~text
FindException: Module com.example.pdf not found, required by com.example.report
~~~

Cách điều tra:

1. Dùng jar --describe-module để xác định tên module của JAR PDF.
2. Kiểm tra JAR có nằm trong thư mục mods không.
3. Kiểm tra module path có trỏ đúng thư mục không.
4. Xác minh module name thực tế có phải com.example.pdf hay tên khác.
5. Kiểm tra runtime image nếu ứng dụng chạy từ image tùy chỉnh.

Nếu JAR khai báo tên com.vendor.pdfengine, sửa requires theo module name thực tế hoặc điều chỉnh cách đóng gói module; không dùng tên artifact theo cảm tính.

### 13.2. NoSuchMethodError sau khi nâng cấp

Triệu chứng:

~~~text
java.lang.NoSuchMethodError:
  com.example.payment.Client.send(Request, Duration)
~~~

Ứng dụng được biên dịch với phiên bản mới, nhưng runtime chọn bản cũ.

Cách điều tra:

1. Chạy mvn dependency:tree hoặc Gradle dependencyInsight.
2. Xác định dependency transitive kéo phiên bản cũ vào.
3. Bật class+load logging để xem Client được nạp từ JAR nào.
4. Dùng javap -classpath path/to/client.jar -p com.example.payment.Client để kiểm tra method thực tế.
5. Align phiên bản và loại bỏ JAR trùng.
6. Chạy lại test tích hợp trên đúng runtime artifact.

### 13.3. InaccessibleObjectException trong framework

Triệu chứng:

~~~text
InaccessibleObjectException:
Unable to make ... accessible
~~~

Cách điều tra:

1. Xác định module sở hữu class/field đang bị reflection.
2. Xác định module của framework gọi reflection.
3. Kiểm tra package đã opens cho module gọi chưa.
4. Nếu cần giải pháp tạm thời, dùng --add-opens với đúng module/package và module đích.
5. Nâng framework hoặc bổ sung opens trong module descriptor nếu có thể.
6. Ghi lại tùy chọn tương thích và kế hoạch loại bỏ.

Không dùng --add-exports để thay cho --add-opens khi vấn đề là deep reflection vào private member.

### 13.4. Split package khi chuyển lên module path

Một ứng dụng chạy tốt trên classpath có hai JAR cùng chứa package com.example.codec. Khi đưa cả hai lên module path, module resolution hoặc layer creation từ chối.

Cách xử lý:

1. Dùng jar --describe-module cho cả hai JAR.
2. Liệt kê package do mỗi module sở hữu.
3. Xác định package có thể hợp nhất về một module.
4. Nếu hai thư viện độc lập, tách package hoặc thay dependency bằng bản đã modular hóa đúng.
5. Nếu chỉ đang chuyển đổi tạm thời, đánh giá patch-module hoặc giữ dependency trong unnamed module với hiểu biết rõ về giới hạn.
6. Chạy java --validate-modules và thử module graph thực tế.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng package và module là một.** Module có thể chứa nhiều package; package có thể xuất hiện trong nhiều JAR trên classpath.
2. **Cho rằng split package luôn lỗi trên classpath.** Classpath có thể chứa package được chia giữa nhiều JAR, dù cấu trúc đó gây rủi ro.
3. **Cho rằng cấu trúc classpath chuyển thẳng sang module path.** Named module có quy tắc package ownership và access chặt hơn.
4. **Cho rằng tên JAR là tên module.** Tên module cần lấy từ module descriptor, Automatic-Module-Name hoặc quy tắc suy ra.
5. **Cho rằng JPMS tự chọn phiên bản thư viện tương thích.** Build tool hoặc hệ thống đóng gói thường quyết định artifact version; module name không phải version range.
6. **Cho rằng FindException và NoClassDefFoundError giống nhau.** Một lỗi tìm module khi resolve graph; lỗi kia xảy ra khi JVM cần class mà không thể cung cấp.
7. **Cho rằng requires là đủ để truy cập mọi package.** Module còn cần package được export; deep reflection cần opens.
8. **Cho rằng --add-opens sửa lỗi NoSuchMethodError.** Nó chỉ xử lý quyền reflective access, không sửa binary incompatibility.
9. **Cho rằng tăng thứ tự ưu tiên classpath là cách giải quyết duplicate class bền vững.** Nó chỉ thay đổi lớp nào được chọn và có thể che lỗi.
10. **Cho rằng automatic module có ranh giới như explicit module.** Automatic module export toàn bộ package và có readability rộng.
11. **Cho rằng đóng gói fat JAR tự loại bỏ mọi dependency conflict.** Shading có thể giữ hoặc tạo xung đột nếu không xử lý package, resource và service metadata.
12. **Cho rằng ứng dụng khởi động được nghĩa là mọi dependency đều tương thích.** Resolution và class loading có thể diễn ra muộn theo đường code.
13. **Cho rằng NoSuchMethodException và NoSuchMethodError là một.** Một lỗi thường xuất hiện trong reflection API; lỗi kia là linkage error khi bytecode tham chiếu method không tồn tại.
14. **Cho rằng tăng phiên bản JDK sẽ tự sửa mọi lỗi module.** JDK mới có thể hỗ trợ class file mới hơn nhưng không tự sửa split package, API bị xóa hoặc dependency conflict.

## Kết luận

Xung đột package, thiếu module và thư viện chưa tương thích có thể xảy ra ở nhiều lớp khác nhau của runtime. Classpath cho phép nhiều JAR cùng đóng góp package nhưng dễ gặp duplicate class và chọn nhầm phiên bản. Module path bổ sung module graph, readability, exports và opens; đổi lại, split package giữa named module và dependency không hợp lệ có thể bị từ chối ngay khi resolve hoặc tạo layer.

Khi điều tra, hãy phân loại lỗi trước: FindException thường hướng tới module path hoặc module name; NoClassDefFoundError hướng tới class runtime hoặc initialization; NoSuchMethodError và AbstractMethodError hướng tới binary compatibility; InaccessibleObjectException hướng tới opens; còn split package cần kiểm tra package ownership trên module path. Kết hợp dependency tree, jar --describe-module, jdeps, java --show-module-resolution và class loading log để xác định artifact/module thực tế. Sau khi sửa, phải xác minh cả module graph lẫn những đường code được gọi muộn, vì một ứng dụng khởi động thành công chưa chứng minh toàn bộ dependency đều tương thích.
