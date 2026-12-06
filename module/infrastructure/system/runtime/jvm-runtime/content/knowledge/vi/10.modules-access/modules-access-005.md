# Strong encapsulation và lỗi truy cập API nội bộ

Từ Java 9, nền tảng Java được tổ chức thành các module. Mỗi module có thể xác định package nào được cung cấp cho module khác và package nào chỉ dùng bên trong. Cơ chế này tạo ranh giới rõ ràng giữa API được hỗ trợ và chi tiết triển khai nội bộ của JDK.

**Strong encapsulation** là việc JVM và compiler thực thi các ranh giới đó một cách nghiêm ngặt. Một class hoặc member có thể khai báo `public` nhưng vẫn không truy cập được từ module khác nếu package chứa nó không được export. Tương tự, reflection không mặc nhiên được phép mở private member của một package thuộc module khác.

Điều này thường làm lộ ra vấn đề khi nâng cấp JDK hoặc thư viện: code cũ từng truy cập `sun.*`, `com.sun.*` hoặc dùng reflection để sửa field nội bộ có thể bắt đầu báo lỗi. Để chẩn đoán đúng, cần phân biệt lỗi đọc module, lỗi export package, lỗi deep reflection và trường hợp API nội bộ đã thay đổi hoặc bị loại bỏ.

## 1. Encapsulation ở cấp module khác gì access modifier của Java?

Access modifier như `public`, `protected`, package-private và `private` điều khiển khả năng truy cập ở cấp ngôn ngữ Java. JPMS (Java Platform Module System) bổ sung một lớp kiểm soát ở cấp module và package.

Một package có thể chứa class public nhưng vẫn không được module của nó export. Khi đó, module khác không thể dùng public class ấy chỉ bằng cách import tên đầy đủ.

Ví dụ, một module khai báo:

~~~java
module com.example.library {
    exports com.example.api;
}
~~~

Module này chỉ công khai package `com.example.api`. Package `com.example.internal` vẫn là chi tiết nội bộ, ngay cả khi bên trong có class public.

Có thể phân biệt:

| Cơ chế | Kiểm soát điều gì? |
|---|---|
| `public` | Thành viên hoặc kiểu có thể được truy cập theo quy tắc ngôn ngữ, nếu ranh giới module cho phép |
| `protected` | Truy cập từ package hoặc subclass theo quy tắc Java |
| Package-private | Truy cập trong cùng package |
| `private` | Truy cập trong phạm vi class và các ngữ cảnh Java được phép |
| `exports` | Công khai các kiểu public của package cho module khác |
| `opens` | Cho phép reflection sâu vào package ở runtime |
| Strong encapsulation | Buộc các ranh giới module được tuân thủ, kể cả với nhiều cách truy cập reflection trước đây |

Một quy tắc quan trọng: **`exports` và `opens` không thay thế access modifier**. Export package không làm private member trở thành public; open package cho phép deep reflection nhưng không cho source code thông thường gọi trực tiếp private method.

## 2. Vì sao JDK áp dụng strong encapsulation?

Trước Java 9, nhiều ứng dụng và thư viện dựa vào class nội bộ của JDK. Những API như `sun.misc.Unsafe`, `sun.reflect.*`, `sun.nio.ch.*` hoặc các class trong `com.sun.*` có thể được dùng dù chúng không phải API Java SE được cam kết ổn định.

Cách dùng đó tạo ra một số rủi ro:

- JDK khó thay đổi implementation vì phải giữ tương thích với code bên ngoài đang phụ thuộc nội bộ.
- Thư viện có thể truy cập trạng thái private của class nền tảng và phá vỡ invariant của JDK.
- Cùng một ứng dụng có thể chạy trên một bản JDK nhưng lỗi sau khi nâng cấp vì tên field, class hoặc cách triển khai thay đổi.
- Công cụ bảo mật và kiểm tra module khó xác định ranh giới API nếu mọi package đều có thể bị truy cập sâu.

JPMS đưa ra module descriptor, module graph, export và open để phân định API công khai với implementation detail. Strong encapsulation giúp JDK tiến hóa mà không phải duy trì mọi chi tiết nội bộ như một hợp đồng công khai.

### 2.1. Mốc thay đổi qua các phiên bản JDK

| Phiên bản | Thay đổi đáng chú ý |
|---|---|
| Java 8 trở về trước | Chưa có JPMS; nhiều internal API có thể truy cập theo cơ chế classpath cũ, nhưng không được bảo đảm ổn định |
| Java 9 | JPMS được giới thiệu; có giai đoạn relaxed strong encapsulation để hỗ trợ migration |
| Java 9–15 | Tùy chọn `--illegal-access` có thể kiểm soát mức cho phép truy cập bất hợp pháp tới một số package JDK cũ |
| Java 16 | Strong encapsulation trở thành mặc định; có thể dùng chế độ tương thích lịch sử trong phạm vi còn được hỗ trợ |
| Java 17 trở lên | JEP 403 loại bỏ khả năng dùng `--illegal-access` để mở rộng hàng loạt package JDK cũ; cần mở hoặc export đúng package bằng tùy chọn có mục tiêu |

Từ JDK 17, thêm `--illegal-access=permit` không còn là cách khôi phục hành vi cũ. Launcher có thể phát cảnh báo rằng tùy chọn đã bị loại bỏ hoặc không còn hiệu lực. Các tùy chọn có mục tiêu như `--add-exports` và `--add-opens` vẫn có thể dùng cho trường hợp migration cụ thể.

Một số API nội bộ quan trọng vẫn được cung cấp qua module riêng để duy trì tương thích, nhưng điều đó không biến chúng thành API được cam kết ổn định. Hãy kiểm tra tài liệu của đúng JDK và kết quả `jdeps` thay vì giả định mọi package nội bộ đều có cùng trạng thái.

## 3. Đọc module descriptor: requires, exports và opens

Một module có thể công khai package bằng `exports` hoặc cho phép reflection sâu bằng `opens`.

~~~java
module com.example.domain {
    exports com.example.api;
    exports com.example.spi to com.example.plugin;

    opens com.example.model to com.example.json;
}
~~~

Ý nghĩa:

- `exports com.example.api`: các module đọc được `com.example.domain` có thể truy cập các kiểu public trong package này.
- `exports com.example.spi to com.example.plugin`: chỉ module `com.example.plugin` được export package này.
- `opens com.example.model to com.example.json`: module `com.example.json` có thể dùng reflection sâu vào package model, bao gồm member không public, theo quy tắc reflection của Java.

Module muốn dùng API của module khác thường khai báo `requires`:

~~~java
module com.example.application {
    requires com.example.domain;
}
~~~

Việc một module đọc được module khác và việc package được export là hai điều kiện khác nhau. Có quan hệ readability mà package vẫn không được export; khi đó truy cập vẫn bị chặn.

### 3.1. exports không tương đương opens

| Câu hỏi | `exports` | `opens` |
|---|---|---|
| Cho source code truy cập public type? | Có, nếu module đọc được và access modifier cho phép | Không tự cấp quyền truy cập source |
| Cho reflection truy cập public API đã export? | Có theo quy tắc truy cập thông thường | Có |
| Cho deep reflection vào private field/method? | Không | Có |
| Có thể khai báo qualified target? | Có: `exports p to m;` | Có: `opens p to m;` |
| Có thể dùng trong open module? | Có | Open module không khai báo thêm `opens` directive |

Một module khai báo `open module com.example.domain { ... }` sẽ mở tất cả package của nó cho deep reflection ở runtime. Open module không tự export các package cho source code của module khác. Nếu cần cả API source và reflection, vẫn phải thiết kế export riêng.

### 3.2. Quy tắc truy cập reflection

Ví dụ một framework muốn đọc private field trong package model:

~~~java
Field field = Model.class.getDeclaredField("id");
field.setAccessible(true);
Object value = field.get(model);
~~~

Nếu package `com.example.model` thuộc named module và không mở cho module của framework, `setAccessible(true)` có thể ném `InaccessibleObjectException`. Chỉ vì field là private hoặc class là public không đủ để vượt qua ranh giới module.

Khi module mở package phù hợp, reflection có thể tiếp tục áp dụng các quy tắc ngôn ngữ và runtime còn lại. Việc mở package không tự biến mọi thao tác thành hợp lệ: field final, giới hạn của reflection và các ràng buộc riêng của JDK vẫn cần được xem xét.

## 4. Nhận diện các lỗi truy cập thường gặp

Thông báo lỗi thường chỉ ra lớp kiểm soát nào đang từ chối truy cập. Đọc đúng loại lỗi giúp chọn đúng giải pháp.

| Lỗi hoặc thông báo | Thường có nghĩa là | Hướng kiểm tra |
|---|---|---|
| Compiler báo package không hiển thị hoặc module không export package | Module đang biên dịch không được phép truy cập package | Kiểm tra `requires`, `exports`, module path và `--add-exports` |
| `IllegalAccessError` | Bytecode đang truy cập kiểu hoặc member mà runtime không cho phép | So sánh module descriptor lúc compile và runtime; kiểm tra export |
| `InaccessibleObjectException` | Reflection muốn mở quyền truy cập sâu nhưng package chưa được open | Kiểm tra `opens` hoặc `--add-opens` |
| `IllegalAccessException` | Reflection không vượt qua được access check khi gọi hoặc đọc/ghi member | Kiểm tra modifier, module và quyền truy cập đã thiết lập |
| `trySetAccessible()` trả về `false` | Không thể bật quyền truy cập sâu trong ngữ cảnh hiện tại | Kiểm tra package có được mở cho module gọi hay không |
| `NoSuchFieldException` hoặc `NoSuchMethodException` | Thành viên được tìm không tồn tại với tên/chữ ký yêu cầu | Kiểm tra thay đổi implementation, phiên bản JDK và reflection code |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Class không được tìm thấy hoặc không thể nạp/liên kết | Kiểm tra module resolution, classpath/module path và dependency trước khi quy lỗi cho encapsulation |

Không phải mọi lỗi khi dùng class nội bộ đều là lỗi strong encapsulation. Nếu một field đã bị đổi tên hoặc xóa, thêm `--add-opens` không thể tạo lại field đó. Nếu module không được resolve hoặc dependency không có trong runtime image, cần sửa cấu hình module path hoặc dependency.

### 4.1. Ví dụ InaccessibleObjectException

Một thư viện cũ có thể cố truy cập field private trong `java.lang.ClassLoader` hoặc `java.lang.String`:

~~~java
Field value = String.class.getDeclaredField("value");
value.setAccessible(true);
~~~

Trên JDK có strong encapsulation, code có thể nhận lỗi dạng:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private final byte[] java.lang.String.value accessible:
module java.base does not "opens java.lang" to unnamed module
~~~

Thông báo cho biết:

- Module chứa class là `java.base`.
- Package cần mở là `java.lang`.
- Code gọi nằm trong unnamed module (thường là ứng dụng chạy trên classpath).
- Package chưa mở cho module gọi.

Đây là lỗi deep reflection. `--add-exports` không giải quyết đúng loại truy cập này; cần xem xét API thay thế hoặc một `--add-opens` có phạm vi hẹp nếu đang duy trì thư viện cũ.

## 5. Dùng --add-exports khi cần truy cập public API trong package chưa export

`--add-exports` bổ sung một export ở runtime cho package cụ thể từ module nguồn tới module đích. Nó phù hợp khi code cần tham chiếu **public type hoặc public member** trong package mà module nguồn chưa export.

Ví dụ, một ứng dụng cũ tham chiếu class trong package nội bộ `sun.nio.ch` của `java.base`. Với ứng dụng chạy trên classpath (unnamed module), có thể thử:

~~~shell
javac --add-exports java.base/sun.nio.ch=ALL-UNNAMED -d out src/com/example/Main.java

java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -cp out com.example.Main
~~~

Cấu trúc:

~~~text
--add-exports <module>/<package>=<target-module>
~~~

- `java.base`: module đang sở hữu package.
- `sun.nio.ch`: package cần export.
- `ALL-UNNAMED`: tất cả unnamed module, thường bao gồm code chạy từ classpath.

Nếu ứng dụng là named module, chỉ định tên module đích thay vì mở cho tất cả:

~~~shell
java --add-exports java.base/sun.nio.ch=com.example.application -m com.example.application/com.example.Main
~~~

Khi biên dịch source code có tham chiếu trực tiếp tới package chưa export, cần truyền `--add-exports` cho `javac` nữa. Khi chạy, cũng cần thiết lập export tương ứng cho JVM. Chỉ thêm cờ ở một giai đoạn có thể khiến compile thành công nhưng runtime vẫn ném `IllegalAccessError`.

`--add-exports` không cho phép truy cập private member qua reflection. Nó cũng không biến API nội bộ thành API được hỗ trợ ổn định.

## 6. Dùng --add-opens cho deep reflection

`--add-opens` mở package ở runtime cho reflection sâu. Nó phù hợp với framework hoặc thư viện cũ dùng `setAccessible(true)`, `trySetAccessible()` hoặc một số thao tác MethodHandles cần quyền truy cập private.

Ví dụ mở `java.lang` trong `java.base` cho ứng dụng trên classpath:

~~~shell
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-service.jar
~~~

Với ứng dụng chạy bằng module:

~~~shell
java --add-opens java.base/java.lang=com.example.framework -m com.example.application/com.example.Main
~~~

Cấu trúc:

~~~text
--add-opens <module>/<package>=<target-module>
~~~

Khác với `--add-exports`, `--add-opens` là tùy chọn runtime để cho phép reflection sâu; nó không làm cho source code có thể import và gọi trực tiếp private hoặc package-private member.

Có thể khai báo open trong module descriptor của module do chính ứng dụng kiểm soát:

~~~java
module com.example.application {
    requires com.example.framework;

    opens com.example.model to com.example.framework;
}
~~~

Đây là cách thể hiện ý định ở cấp module. Với package thuộc JDK như `java.lang`, ứng dụng không thể sửa module descriptor của `java.base`; cần dùng tùy chọn launcher có mục tiêu nếu thật sự cần.

### 6.1. Chọn đúng cờ

| Mục tiêu | Cách phù hợp |
|---|---|
| Dùng public type trong package chưa export | `--add-exports` |
| Framework cần đọc private field bằng reflection | `--add-opens` |
| Module cần đọc module khác | Kiểm tra `requires` hoặc `--add-reads` |
| Module không được resolve | Kiểm tra `--module-path`, `--add-modules` và cấu hình runtime image |
| Member đã bị xóa/đổi tên | Nâng cấp hoặc thay thư viện; cờ export/open không khôi phục member |

Đừng thêm đồng thời cả hai cờ theo kiểu thử vận may. Trước tiên hãy xác định thao tác bị chặn là truy cập public API, deep reflection, readability hay module resolution.

## 7. Các tùy chọn module liên quan khác

Ngoài hai cờ thường gặp, Java launcher có các tùy chọn giúp chẩn đoán hoặc điều chỉnh module graph:

| Tùy chọn | Mục đích |
|---|---|
| `--add-reads A=B` | Bổ sung quan hệ readability để module A đọc module B |
| `--add-modules` | Yêu cầu resolve thêm module trong quá trình khởi động |
| `--limit-modules` | Giới hạn tập module observable |
| `--module-path` | Chỉ định nơi tìm named module |
| `--patch-module` | Bổ sung hoặc thay thế nội dung của một module trong các trường hợp đặc biệt |
| `--show-module-resolution` | In thông tin quá trình resolve module |

Các cờ này không thể thay thế lẫn nhau. Ví dụ, `--add-reads` chỉ bổ sung readability; nó không export package. `--add-modules` giúp module được resolve nhưng không mở package private. `--patch-module` là cơ chế đặc biệt dành cho kiểm thử hoặc tương thích có kiểm soát, không phải cách thông thường để sửa lỗi truy cập API nội bộ.

Khi dùng nhiều cờ, đặt chúng trước `-jar`, tên main class hoặc điểm vào module để Java launcher xử lý như tùy chọn khởi động.

## 8. Reflection và MethodHandles vẫn tuân thủ ranh giới module

Reflection và MethodHandles là API chính thức của Java, nhưng không phải cơ chế bỏ qua strong encapsulation.

Ví dụ:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandles.Lookup privateLookup =
    MethodHandles.privateLookupIn(Target.class, lookup);
~~~

`privateLookupIn` có thể tạo lookup với quyền truy cập sâu hơn nếu các điều kiện về module readability và package openness được đáp ứng. Nếu package không mở cho module gọi, thao tác có thể thất bại bằng `IllegalAccessException`.

Tương tự:

~~~java
if (field.trySetAccessible()) {
    Object value = field.get(target);
} else {
    // Handle the case where deep reflection is not permitted.
}
~~~

`trySetAccessible()` cho phép code xử lý trường hợp không được mở mà không phải dựa vào exception như luồng điều khiển thông thường. Nếu dùng `setAccessible(true)`, việc không thể mở quyền có thể tạo `InaccessibleObjectException`.

Các API này vẫn phải tôn trọng:

- Modifier và quy tắc truy cập của Java.
- Readability giữa các module.
- Export hoặc open của package.
- Các hạn chế riêng đối với một số member hoặc class của nền tảng.

Nếu thư viện cần truy cập private member của module khác, module sở hữu package phải chủ động mở package đó hoặc ứng dụng phải cấp một quyền mở có mục tiêu ở runtime. Không có API reflection chuẩn nào tự động vượt qua mọi ranh giới.

## 9. Tìm API nội bộ bằng jdeps

Trước khi nâng cấp JDK hoặc chuyển ứng dụng từ classpath sang module, hãy kiểm tra dependency có tham chiếu tới internal API hay không.

Với JAR:

~~~shell
jdeps --jdk-internals --recursive service.jar
~~~

Nếu cần phân tích theo phiên bản JDK mục tiêu:

~~~shell
jdeps --multi-release 17 --jdk-internals --recursive service.jar
~~~

`jdeps --jdk-internals` phát hiện các tham chiếu tĩnh mà công cụ nhận diện được tới internal API của JDK. Kết quả có thể chỉ ra class nào sử dụng package nội bộ và gợi ý API thay thế.

Ví dụ output minh họa:

~~~text
service.jar -> java.base
   com.example.BufferHelper -> sun.nio.ch.DirectBuffer
      JDK internal API (java.base)
~~~

Đây là dạng kết quả minh họa; nội dung cụ thể phụ thuộc artifact và JDK. Nếu công cụ đưa ra API thay thế, hãy kiểm tra tính năng, hiệu năng và semantics của API mới trước khi thay.

### 9.1. Giới hạn của jdeps

`jdeps` phân tích dependency tĩnh trong bytecode và module descriptor. Nó có thể không phát hiện đầy đủ:

- Tên class hoặc field được tạo từ chuỗi runtime.
- Reflection gọi `Class.forName` với tên được ghép động.
- Bytecode được sinh bởi agent hoặc proxy lúc chạy.
- Plugin được nạp từ vị trí chỉ biết ở runtime.
- Native code gọi ngược vào JVM hoặc truy cập thư viện hệ điều hành.

Vì vậy, kết quả không có internal API không phải bảo đảm tuyệt đối rằng ứng dụng không dùng reflection nội bộ. Hãy kết hợp tìm kiếm source, log lỗi khi chạy thử, kiểm tra dependency và kiểm thử trên JDK mục tiêu.

## 10. Thay thế internal API bằng API được hỗ trợ

Giải pháp lâu dài là loại bỏ phụ thuộc vào implementation detail. Tùy mục đích, có thể dùng API Java SE hoặc API công khai của framework.

| Nhu cầu cũ | Hướng thay thế thường gặp |
|---|---|
| Base64 qua class nội bộ | `java.util.Base64` |
| Đọc metadata class/method | Reflection API chính thức hoặc `Class`, `Method`, `RecordComponent` |
| Truy cập biến và field có semantics bộ nhớ | `VarHandle` hoặc `MethodHandles` theo use case |
| Tạo object bằng constructor | Constructor, factory method hoặc dependency injection |
| Truy cập byte buffer trực tiếp | `ByteBuffer` và API buffer được hỗ trợ |
| Ghi log qua implementation nội bộ | `System.Logger`, facade logging hoặc API của framework |
| Nạp class động | API class loader được hỗ trợ hoặc `MethodHandles.Lookup#defineClass` trong phạm vi phù hợp |

Bảng này là định hướng, không phải ánh xạ một-một. Ví dụ, `VarHandle` không thay thế mọi hành vi của `Unsafe`; cần xác định chính xác thao tác atomic, memory ordering, layout hoặc cấp phát mà code cũ yêu cầu.

Nếu một thư viện phụ thuộc internal API, hãy nâng cấp lên phiên bản có hỗ trợ JDK mục tiêu. Nếu không còn phiên bản phù hợp, cân nhắc thay thư viện hoặc cô lập phần tương thích vào một adapter nhỏ, có kiểm thử và có kế hoạch loại bỏ.

## 11. Quy trình chẩn đoán khi nâng cấp JDK

Khi một ứng dụng hoặc framework bắt đầu lỗi sau khi chuyển JDK, có thể theo trình tự:

1. **Xác định JDK thực tế:** ghi lại phiên bản, nhà cung cấp, lệnh khởi chạy và runtime image.
2. **Đọc đầy đủ exception:** xác định lỗi xảy ra lúc compile, module resolution, linkage hay reflection.
3. **Xác định module và package:** lấy tên module nguồn, package bị chặn và module gọi từ thông báo lỗi.
4. **Xác nhận thao tác:** code đang import public type, gọi bytecode, dùng reflection sâu hay dùng MethodHandles?
5. **Kiểm tra module descriptor:** xem `requires`, `exports`, `opens` và tên module của ứng dụng/framework.
6. **Quét dependency:** dùng `jdeps --jdk-internals` và kiểm tra các thư viện có liên quan.
7. **Chọn biện pháp đúng:** sửa module descriptor, thêm export/open hẹp trong thời gian migration, hoặc thay API nội bộ.
8. **Kiểm thử lại trên JDK mục tiêu:** chạy cả compile và runtime; kiểm tra không còn lỗi linkage hoặc reflection.
9. **Gỡ cờ tương thích:** sau khi thư viện đã được nâng cấp, loại bỏ `--add-exports` hoặc `--add-opens` không còn cần thiết.

Một lỗi runtime có thể xuất hiện muộn dù ứng dụng compile thành công. Ví dụ, build pipeline có `--add-exports` nhưng container production thiếu cờ tương ứng. Vì vậy, hãy kiểm tra cả lệnh `javac` và lệnh `java` của môi trường triển khai.

## 12. Ví dụ: phân tích và sửa lỗi deep reflection

Giả sử framework cũ cố đọc private field trong package `java.lang`. Trên JDK mới, log báo:

~~~text
InaccessibleObjectException:
module java.base does not "opens java.lang" to unnamed module
~~~

Quy trình:

**Bước 1 — Xác định đúng loại truy cập.** Đây là deep reflection, không phải lỗi import public type. Vì vậy, `--add-exports` không phải cờ phù hợp.

**Bước 2 — Tìm thư viện thực hiện truy cập.** Kiểm tra stack trace để xác định framework, serializer hoặc ORM đang gọi `setAccessible`.

**Bước 3 — Ưu tiên nâng cấp thư viện.** Phiên bản mới có thể đã dùng API được hỗ trợ hoặc đã tránh truy cập field nội bộ.

**Bước 4 — Nếu cần thời gian migration, mở đúng package cho đúng module.** Ví dụ, ứng dụng classpath có thể tạm dùng:

~~~shell
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-service.jar
~~~

Nếu framework là named module, thay `ALL-UNNAMED` bằng tên module framework:

~~~shell
java --add-opens java.base/java.lang=com.example.serializer -m com.example.application/com.example.Main
~~~

**Bước 5 — Kiểm thử và theo dõi.** Xác nhận lỗi biến mất, các chức năng serialization hoạt động và cờ chỉ được áp dụng cho tiến trình cần thiết.

**Bước 6 — Gỡ cờ sau migration.** Cờ mở package làm giảm mức encapsulation của module nền tảng. Giữ nó lâu dài có thể che giấu việc thư viện vẫn phụ thuộc implementation detail.

Nếu lỗi tiếp theo là `NoSuchFieldException`, điều đó cho thấy field được kỳ vọng có thể đã thay đổi hoặc không còn tồn tại. Mở package không giải quyết được thay đổi cấu trúc; cần thay cách triển khai.

## 13. Ghi nhớ

- Strong encapsulation thực thi ranh giới module và package; `public` không tự động có nghĩa là mọi module đều truy cập được.
- `exports` cho phép module khác dùng public API của package; `opens` cho phép deep reflection ở runtime.
- JDK 17 trở lên không thể dùng `--illegal-access` để mở hàng loạt package nội bộ như giai đoạn migration cũ.
- `IllegalAccessError` thường liên quan đến truy cập bytecode không được export; `InaccessibleObjectException` thường liên quan đến deep reflection trên package chưa open.
- `--add-exports` dành cho public type/member; `--add-opens` dành cho reflection sâu. Cần đặt cờ ở đúng giai đoạn compile hoặc runtime.
- `--add-reads` bổ sung readability, không export hoặc open package.
- Reflection và MethodHandles vẫn tuân thủ ranh giới module.
- Dùng `jdeps --jdk-internals` để tìm tham chiếu tĩnh tới internal API; kết hợp kiểm tra source và runtime vì reflection động có thể không được phát hiện.
- Ưu tiên API Java SE, nâng cấp thư viện và loại bỏ cờ tương thích sau migration.

Khi gặp lỗi truy cập API nội bộ, hãy đọc tên module, package và loại exception trước khi thêm cờ JVM. Xác định rõ code cần public access, deep reflection hay readability sẽ giúp chọn đúng biện pháp và giữ ranh giới module ở mức cần thiết.

