# Named module, unnamed module và automatic module

## 1. Vì sao cần phân biệt ba loại module?

Từ Java 9, nền tảng Java có hệ thống module (JPMS – Java Platform Module System). Module gom các package thành một đơn vị có tên, khai báo dependency và kiểm soát package nào được module khác truy cập. Khi triển khai một thư viện hoặc ứng dụng, cách đặt JAR trên **classpath** hay **module path** có thể làm thay đổi module mà các lớp thuộc về.

Ba khái niệm thường gặp:

- **Named module (module có tên):** module có tên xác định. Nó có thể là explicit named module với `module-info.java`, hoặc automatic module được suy ra khi một JAR không có descriptor được đặt trên module path.
- **Unnamed module (module không tên):** module đặc biệt chứa các lớp được nạp từ classpath bởi một class loader. Nó không có tên module và không có `module-info.class`.
- **Automatic module (module tự động):** một named module được tạo ngầm từ JAR không có `module-info.class` nhưng được đặt trên module path. Tên module được lấy từ manifest hoặc suy ra từ tên file JAR.

Điểm dễ nhầm nhất là **automatic module vẫn là named module**. Nó khác unnamed module ở tên, cách được phân giải, quan hệ readability và cách thư viện được đưa vào module graph.

## 2. Named module: module có descriptor rõ ràng

Một explicit named module khai báo tên và các quy tắc trong tệp `module-info.java`. Sau khi biên dịch, descriptor được đóng gói thành `module-info.class` trong module hoặc modular JAR.

Ví dụ module thư viện:

```java
// src/com.example.greetings/module-info.java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

```java
// src/com.example.greetings/com/example/greetings/api/Greeter.java
package com.example.greetings.api;

public class Greeter {
    public String greet(String name) {
        return "Xin chao, " + name;
    }
}
```

Module `com.example.greetings` có tên ổn định và chỉ export package `com.example.greetings.api`. Các package khác trong module không tự động trở thành API công khai cho module khác.

Một module ứng dụng có thể khai báo dependency:

```java
// src/com.example.app/module-info.java
module com.example.app {
    requires com.example.greetings;
}
```

```java
// src/com.example.app/com/example/app/Main.java
package com.example.app;

import com.example.greetings.api.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Lan"));
    }
}
```

Ở đây, `requires` khai báo quan hệ phụ thuộc module; `exports` cho phép module khác đọc và truy cập các kiểu public trong package được export. Chỉ có `requires` mà package chưa được export thì module gọi vẫn không thể truy cập API public trong package đó theo quy tắc JPMS.

### 2.1. Biên dịch và chạy module

Với cấu trúc thư mục ở trên, có thể biên dịch hai module bằng JDK 9 trở lên:

```bash
javac -d mods --module-source-path src -m com.example.greetings,com.example.app
```

Chạy module ứng dụng:

```bash
java --module-path mods -m com.example.app/com.example.app.Main
```

Tùy chọn `--module-path` (viết tắt `-p`) chỉ nơi tìm module. Tùy chọn `-m` hoặc `--module` chọn module và lớp main. Module system phân giải module ứng dụng cùng các dependency được khai báo trong descriptor.

### 2.2. Đặc điểm của named module

- Có tên module, chẳng hạn `com.example.app`.
- Có descriptor khai báo `requires`, `exports`, `opens`, `uses` hoặc `provides`.
- Được đưa vào module graph khi được phân giải trong một module layer.
- Chịu quy tắc readability và package access của JPMS.
- Có thể kiểm soát API công khai và quyền reflection theo từng package.

Một named module có thể được định nghĩa bởi class loader khác nhau trong các module layer khác nhau. Tên module là tên trong module system; nó không thay thế khái niệm defining class loader của từng lớp.

## 3. Unnamed module: các lớp trên classpath

Khi lớp được nạp từ classpath, lớp đó thuộc unnamed module tương ứng với class loader định nghĩa nó, trừ khi lớp thuộc một named module được định nghĩa theo module system.

Ví dụ:

```bash
java -cp "app.jar;lib/*" com.example.Main
```

Trên Windows, dấu phân cách các phần tử classpath là dấu chấm phẩy (`;`). Trên Linux và macOS, dùng dấu hai chấm (`:`):

```bash
java -cp "app.jar:lib/*" com.example.Main
```

Các lớp tìm thấy trên classpath thuộc unnamed module của class loader tương ứng. Không có `module-info.java` để khai báo tên hoặc dependency; code tiếp tục dùng cơ chế classpath truyền thống.

### 3.1. Mỗi class loader có unnamed module riêng

Unnamed module không phải một module toàn cục duy nhất cho mọi lớp trong JVM. Mỗi class loader có một unnamed module riêng. Các lớp không thuộc named module mà loader đó định nghĩa sẽ thuộc unnamed module của loader ấy.

Hệ quả:

- Hai lớp trên classpath do cùng một application class loader định nghĩa thường thuộc cùng unnamed module.
- Lớp do một plugin class loader định nghĩa có thể thuộc unnamed module khác với lớp do application class loader định nghĩa.
- Quy tắc class identity vẫn áp dụng: tên lớp cộng defining loader quyết định danh tính kiểu.
- `Class.getModule()` trả về unnamed module tương ứng; `Module.getName()` của module này là `null`.

Có thể kiểm tra từ code:

```java
Module module = Main.class.getModule();

System.out.println("isNamed=" + module.isNamed());
System.out.println("name=" + module.getName());
System.out.println("descriptor=" + module.getDescriptor());
```

Với lớp trong unnamed module, kết quả là `false`, `null` và `null` tương ứng. `Module.getDescriptor()` không có descriptor cho unnamed module.

### 3.2. Readability và package access của unnamed module

Unnamed module có khả năng đọc các named module. Các package của unnamed module được xem là exported và open, nên code thuộc module này không cần `module-info.java` để export package hoặc mở package cho reflection.

Điều đó không có nghĩa mọi lớp trên máy đều tự động nhìn thấy nhau. Class loader vẫn phải có khả năng tìm và nạp lớp; class identity, Java access rules và các ranh giới loader vẫn còn hiệu lực.

Một điểm quan trọng khi tích hợp code cũ với module mới: **named module không tự động đọc unnamed module**. Do unnamed module không có tên ổn định, một named module không thể viết `requires` tới nó. Trong giai đoạn chuyển đổi, có thể thêm quan hệ readability bằng tùy chọn `--add-reads` với đích đặc biệt `ALL-UNNAMED`.

Ví dụ chạy ứng dụng named module cần tạm thời đọc lớp trên classpath:

```bash
java --module-path mods --class-path legacy-classes \
     --add-reads com.example.app=ALL-UNNAMED \
     -m com.example.app/com.example.app.Main
```

Lệnh minh họa thêm readability từ `com.example.app` tới các unnamed module. Trong thực tế, code được tham chiếu còn phải có trên classpath và được loader phù hợp nhìn thấy. `ALL-UNNAMED` là token đặc biệt của tùy chọn này, không phải tên một module thật.

## 4. Automatic module: JAR cũ đặt trên module path

Một JAR có thể không chứa `module-info.class` nhưng vẫn được đưa vào module path. Khi đó, module system xem JAR đó là một **automatic module**. Nó có tên module và tham gia module graph như một named module, dù descriptor được tạo ngầm thay vì do tác giả thư viện khai báo.

Ví dụ một thư viện cũ:

```text
lib/
  legacy-json-2.4.jar
```

Kiểm tra cách JDK nhận diện JAR:

```bash
jar --describe-module --file lib/legacy-json-2.4.jar
```

Nếu manifest không khai báo `Automatic-Module-Name`, tên module được suy ra từ tên file. Với ví dụ trên, tên suy ra thường là `legacy.json`: phần mở rộng `.jar` và hậu tố phiên bản được loại bỏ, các dấu phân cách còn lại được chuyển thành dấu chấm theo quy tắc đặt tên automatic module.

Nếu một module ứng dụng muốn sử dụng thư viện này, nó khai báo tên module được suy ra:

```java
module com.example.app {
    requires legacy.json;
}
```

Đặt JAR vào module path để module system nhận diện nó:

```bash
java --module-path "mods;lib" \
     -m com.example.app/com.example.app.Main
```

Trên Linux và macOS, thay dấu `;` bằng `:` trong giá trị module path. Nếu module path chứa nhiều thư mục, các thư mục đó là nguồn để module finder tìm explicit và automatic modules.

### 4.1. Tên automatic module

Tên automatic module được xác định theo thứ tự:

1. Nếu manifest có thuộc tính `Automatic-Module-Name`, dùng giá trị đó.
2. Nếu không có, suy ra tên từ tên file JAR theo quy tắc của module system.

Ví dụ manifest:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.vendor.legacyjson
```

Tên khai báo trong manifest ổn định hơn tên suy ra từ file. Nếu đổi tên JAR hoặc phiên bản mà không có `Automatic-Module-Name`, tên module suy ra có thể thay đổi và làm hỏng dòng `requires` của module tiêu thụ.

Với thư viện đang trong quá trình chuyển đổi, nên khai báo `Automatic-Module-Name` nhất quán trong các bản phát hành. Khi có thể sửa thư viện, lựa chọn dài hạn tốt hơn là cung cấp explicit `module-info.java` với dependency và API được thiết kế rõ ràng.

### 4.2. Hành vi mặc định của automatic module

Automatic module được thiết kế như cầu nối cho thư viện chưa chuyển sang JPMS:

- Có tên module và có thể được module khác `requires`.
- Được xem là đọc các module khác, kể cả unnamed modules.
- Các package của nó được export rộng rãi.
- Các package của nó cũng được mở cho deep reflection theo hành vi automatic module.
- Không có descriptor do tác giả khai báo để kiểm soát chính xác `requires`, `exports` hoặc `opens`.

Nhờ vậy, thư viện cũ thường hoạt động với ít thay đổi hơn khi chuyển từ classpath sang module path. Đổi lại, automatic module không cung cấp mức đóng gói mạnh và ranh giới API rõ như explicit named module.

## 5. So sánh ba loại module

| Tiêu chí | Explicit named module | Unnamed module | Automatic module |
|---|---|---|---|
| Có tên module? | Có, khai báo trong `module-info.java` | Không; `Module.getName()` trả `null` | Có, từ manifest hoặc tên JAR |
| Descriptor `module-info.class` | Có | Không | Không có descriptor gốc; descriptor được tạo ngầm |
| Vị trí phổ biến | Module path | Classpath | Module path |
| Khai báo dependency | `requires` | Không có descriptor để khai báo | Không khai báo được; đọc các module khác theo quy tắc automatic module |
| Package export | Theo `exports` | Tất cả package được export | Tất cả package được export |
| Package open cho reflection | Theo `opens` | Tất cả package được open | Tất cả package được open |
| Mức đóng gói | Kiểm soát rõ | Yếu, tương thích classpath cũ | Yếu hơn explicit module |
| Trường hợp phù hợp | Ứng dụng/thư viện đã thiết kế cho JPMS | Ứng dụng hoặc thư viện chưa module hóa | Cầu nối cho JAR cũ khi dùng module path |

Nhớ rằng automatic module là named module được tạo ngầm. Unnamed module là module đặc biệt gắn với class loader và không có tên.

## 6. Classpath và module path không tương đương

Cùng một JAR có thể được xử lý theo hai cách khác nhau tùy vị trí:

```text
JAR trên classpath  -> các lớp thuộc unnamed module của loader phù hợp
JAR trên module path -> explicit module hoặc automatic module
```

Nếu JAR có `module-info.class`, khi đặt trên module path nó được nhận diện là explicit named module. Nếu không có descriptor, nó có thể trở thành automatic module. Khi đặt trên classpath, descriptor module không được dùng để tạo named module; các lớp thường thuộc unnamed module.

Ví dụ:

```bash
# Đưa thư viện vào classpath: code thuộc unnamed module.
java -cp "app.jar;lib/legacy-json-2.4.jar" com.example.Main

# Đưa thư viện vào module path: JAR không có module-info có thể thành automatic module.
java --module-path "mods;lib/legacy-json-2.4.jar" \
     -m com.example.app/com.example.app.Main
```

Hai lệnh có thể dẫn đến khác biệt về readability, export, reflection và cách module được phân giải. Không nên di chuyển toàn bộ JAR từ classpath sang module path mà không kiểm tra tên module và các package/API mà ứng dụng sử dụng.

## 7. Readability, exports và opens là ba điều kiện khác nhau

JPMS kiểm soát truy cập theo nhiều lớp. Một module muốn dùng kiểu public trong module khác thường cần:

1. **Readability:** module gọi đọc được module cung cấp, thường qua `requires`.
2. **Exports:** package chứa kiểu public được module cung cấp export tới module gọi.
3. **Java access:** kiểu và thành viên còn phải đáp ứng quy tắc truy cập của Java như `public`, `protected` hoặc quyền truy cập phù hợp.

Ví dụ:

```java
module com.example.data {
    exports com.example.data.api;
}

module com.example.app {
    requires com.example.data;
}
```

Module `com.example.app` đọc được `com.example.data` và truy cập được các kiểu public trong package `com.example.data.api`. Các package nội bộ khác của `com.example.data` vẫn được đóng đối với module gọi.

### 7.1. `exports` và `opens`

- `exports package.name;` cho phép module khác truy cập các kiểu public trong package theo quy tắc module. Nó không tự động cấp quyền reflection sâu để truy cập thành viên private.
- `opens package.name;` mở package cho deep reflection lúc runtime. Nó không làm package trở thành API compile-time mà module khác có thể import theo cách của `exports`.
- `exports package.name to module.one;` và `opens package.name to module.one;` là dạng qualified, chỉ cấp quyền cho các module được liệt kê.

Ví dụ thư viện cần cho framework ánh xạ object bằng reflection:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.json;
}
```

Module `com.example.json` có thể thực hiện deep reflection trong package `com.example.model.internal`; module khác không tự động có quyền đó. Hãy mở đúng package và đúng module cần thiết thay vì mở toàn bộ module nếu không có lý do.

## 8. Dùng `--add-reads`, `--add-exports` và `--add-opens` khi chuyển đổi

Các tùy chọn launcher có thể tạm thời bổ sung quyền trong lúc chuyển ứng dụng cũ sang JPMS:

| Tùy chọn | Tác dụng |
|---|---|
| `--add-reads A=B` | Bổ sung readability từ module A tới module B |
| `--add-reads A=ALL-UNNAMED` | Cho module A đọc các unnamed module |
| `--add-exports A/p=B` | Export package `p` của module A cho module B |
| `--add-opens A/p=B` | Mở package `p` của module A cho deep reflection từ module B |

Ví dụ:

```bash
java --module-path mods \
     --add-reads com.example.app=ALL-UNNAMED \
     --add-opens java.base/java.lang=com.example.json \
     -m com.example.app/com.example.app.Main
```

Các tùy chọn này hữu ích để chẩn đoán hoặc duy trì tương thích trong giai đoạn chuyển đổi. Chúng không thay thế thiết kế module descriptor. Nếu ứng dụng cần quyền truy cập lâu dài, hãy cân nhắc `requires`, `exports` hoặc `opens` trong module do mình sở hữu; với module bên thứ ba, ưu tiên API công khai thay vì phụ thuộc vào package nội bộ của JDK.

## 9. Automatic module và service provider

Thư viện cũ thường khai báo service provider bằng file trong `META-INF/services`. Automatic module hỗ trợ cơ chế cấu hình service kiểu cũ này để ứng dụng module hóa có thể tiếp tục sử dụng provider.

Explicit named module có thể khai báo service rõ ràng:

```java
module com.example.payment.api {
    exports com.example.payment;
    uses com.example.payment.PaymentProvider;
}
```

```java
module com.example.payment.card {
    requires com.example.payment.api;
    provides com.example.payment.PaymentProvider
        with com.example.payment.card.CardPaymentProvider;
}
```

`uses` khai báo module tiêu thụ service; `provides ... with ...` khai báo module cung cấp implementation. Cách khai báo tường minh giúp module system xác định quan hệ service trong module graph.

Khi chuyển thư viện từ classpath sang automatic module, hãy kiểm tra service descriptor, tên module và cách provider được tìm thấy. Khi chuyển tiếp sang explicit module, cần khai báo `uses`/`provides` phù hợp và kiểm thử lại service discovery.

## 10. Rủi ro khi dùng automatic module lâu dài

Automatic module thuận tiện cho giai đoạn chuyển tiếp, nhưng có một số giới hạn:

- Tên module suy ra từ tên JAR có thể thay đổi khi đổi tên hoặc phiên bản file.
- Tất cả package được export và open, nên không có ranh giới encapsulation chi tiết.
- Không thể khai báo rõ dependency module bằng `requires` trong descriptor của chính thư viện.
- Nhiều thư viện cũ có thể chứa package trùng nhau, gây vấn đề split package khi đưa vào module path.
- Dependency có thể vô tình được đọc rộng hơn mức cần thiết, khiến việc xác định module graph khó khăn.

Để giảm rủi ro:

1. Dùng `Automatic-Module-Name` ổn định nếu chưa thể cung cấp module descriptor.
2. Tránh đóng gói cùng một package trong nhiều JAR trên module path.
3. Kiểm tra các package thực sự được thư viện sử dụng và dependency runtime.
4. Theo dõi phiên bản thư viện và kiểm thử khi đổi tên JAR hoặc nâng cấp.
5. Lập kế hoạch chuyển sang explicit named module khi thư viện có thể được sửa hoặc thay thế.

## 11. Kiểm tra module bằng công cụ JDK

Các lệnh sau hữu ích khi kiểm tra một ứng dụng hoặc thư viện:

```bash
# Liệt kê các module trong runtime image hiện tại.
java --list-modules

# Xem descriptor hoặc tên automatic module của một JAR.
jar --describe-module --file lib/legacy-json-2.4.jar

# Phân tích dependency module của một JAR.
jdeps --print-module-deps app.jar

# Hiển thị quá trình phân giải module khi chạy.
java --show-module-resolution --module-path mods \
     -m com.example.app/com.example.app.Main
```

`jdeps` phân tích phụ thuộc tĩnh từ class file; các lớp được nạp bằng reflection, tên lớp tạo động, service configuration hoặc plugin có thể không được nhận diện đầy đủ. Vì vậy, kết quả là điểm bắt đầu để xây dựng module path/runtime image, không phải bằng chứng rằng mọi đường chạy đều đã được bao phủ.

Trong ứng dụng, có thể kiểm tra module của một lớp:

```java
Module module = SomeType.class.getModule();
Module javaBase = Object.class.getModule();

System.out.println("name=" + module.getName());
System.out.println("named=" + module.isNamed());
System.out.println("reads java.base=" + module.canRead(javaBase));
System.out.println("packages=" + module.getPackages());
```

Các API `Module.isNamed()`, `getName()`, `canRead()`, `isExported()` và `isOpen()` có thể giúp chẩn đoán readability và package access. Kết quả cần được diễn giải theo module layer và đối tượng module cụ thể.

## 12. Lỗi thường gặp khi trộn ba loại module

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `Module ... not found` | Module cần thiết không có trên module path hoặc tên trong `requires` không khớp | Dùng `jar --describe-module`, kiểm tra module path và tên module |
| `Package ... is not visible` | Module gọi không đọc module cung cấp hoặc package chưa được export | Kiểm tra `requires`, `exports` và module graph |
| `IllegalAccessError` | Quyền truy cập runtime không đáp ứng do module/package hoặc class loader | Kiểm tra readability, exports và defining loader |
| `InaccessibleObjectException` | Reflection sâu bị module đóng | Kiểm tra `opens`, qualified opens hoặc API thay thế |
| `FindException` hoặc `ResolutionException` | Module path có module thiếu, tên trùng, split package hoặc dependency không giải quyết được | Đọc lỗi phân giải và kiểm tra module graph |
| `ClassNotFoundException` khi chạy modular app | Lớp không có trong module được phân giải hoặc loader không nhìn thấy nguồn lớp | Kiểm tra module path, classpath và loader |
| Named module không thấy lớp trên classpath | Named module không tự động đọc unnamed module | Xem xét chuyển dependency thành named/automatic module hoặc dùng `--add-reads` tạm thời |
| Lỗi sau khi nâng cấp JAR automatic | Tên module suy ra đã đổi theo tên file hoặc package/dependency thay đổi | Kiểm tra `Automatic-Module-Name`, `jar --describe-module` và `requires` |

## 13. Quy trình chọn loại module khi triển khai

1. Xác định JAR có `module-info.class` hay không.
2. Nếu có descriptor, đọc tên module và các `requires`, `exports`, `opens`, `uses`, `provides`.
3. Nếu không có descriptor và JAR nằm trên module path, xác định tên automatic module bằng `jar --describe-module`.
4. Nếu JAR nằm trên classpath, xác định các lớp thuộc unnamed module của class loader tương ứng.
5. Kiểm tra module tiêu thụ có đọc được module cung cấp và package cần dùng có được export không.
6. Nếu framework cần deep reflection, kiểm tra `opens` thay vì chỉ kiểm tra `exports`.
7. Nếu buộc phải kết nối named module với classpath cũ, dùng `--add-reads ...=ALL-UNNAMED` như giải pháp chuyển tiếp và lên kế hoạch module hóa dependency.
8. Chạy kiểm thử trên đúng lệnh triển khai, module path, classpath và phiên bản JDK của môi trường đích.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Automatic module và unnamed module là một | Automatic module có tên và nằm trong module graph; unnamed module không có tên và gắn với class loader |
| Mọi JAR đều là named module | JAR trên classpath thường thuộc unnamed module; JAR không descriptor trên module path mới được xem là automatic module |
| `module-info.java` chỉ dùng để đặt tên | Nó còn khai báo dependency, package exports/opens và service use/provision |
| Named module chỉ cần `requires` là dùng được mọi package | Module cung cấp còn phải export package cần truy cập |
| `exports` cho phép reflection vào private member | `exports` phục vụ truy cập API; deep reflection cần `opens` phù hợp |
| Mọi named module đều đọc được unnamed module | Named module không tự động đọc unnamed module; có thể thêm readability bằng `--add-reads` trong trường hợp chuyển tiếp |
| Automatic module đóng gói chặt như explicit module | Automatic module export và open rộng các package, không có descriptor kiểm soát chi tiết |
| Đổi tên JAR không ảnh hưởng module | Nếu không có `Automatic-Module-Name`, tên suy ra có thể đổi và làm hỏng `requires` |
| `jdeps` luôn tìm đủ mọi dependency | Reflection và nạp lớp động có thể không được phân tích đầy đủ bằng phân tích tĩnh |

## 15. Tự kiểm tra kiến thức

1. Named module khác unnamed module ở tên và cách khai báo như thế nào?
2. Vì sao automatic module vẫn được xem là named module?
3. Lớp trên classpath thuộc unnamed module nào khi ứng dụng có nhiều class loader?
4. Nếu một JAR không có `module-info.class` được đặt trên module path, JVM/module system xử lý nó như thế nào?
5. Tên automatic module được xác định từ những nguồn nào? Vì sao nên khai báo `Automatic-Module-Name`?
6. So sánh readability của unnamed module, automatic module và explicit named module.
7. Vì sao named module không thể viết `requires` tới unnamed module?
8. Phân biệt `exports` và `opens` bằng một ví dụ framework dùng reflection.
9. Khi nào `--add-reads A=ALL-UNNAMED` hữu ích và vì sao chỉ nên xem nó là giải pháp chuyển tiếp?
10. `jar --describe-module`, `jdeps` và `--show-module-resolution` giúp điều tra những vấn đề gì?

## 16. Ghi nhớ

Explicit named module có descriptor và kiểm soát dependency, exports, opens; unnamed module chứa lớp trên classpath và gắn với từng class loader; automatic module là named module được tạo ngầm từ JAR không có descriptor khi đặt trên module path. Cùng một JAR có thể thuộc unnamed module trên classpath nhưng thành automatic module trên module path. Khi chuyển đổi, hãy xác định tên module, readability, package exports/opens và dependency thực tế trước khi thay đổi cách đóng gói.
