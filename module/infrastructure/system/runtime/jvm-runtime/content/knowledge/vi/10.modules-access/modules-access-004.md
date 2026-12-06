# Phân giải đồ thị module và module layer khi khởi động

Khi một ứng dụng Java chạy trên module path, JVM không đơn giản nạp tất cả JAR tìm thấy. Java launcher và module system xác định các module gốc, tìm những module phụ thuộc, kiểm tra quan hệ `requires`, rồi xây dựng một **module graph** hợp lệ. Từ cấu hình đã phân giải, JVM tạo một **module layer** để các module được nạp và thực thi bằng class loader phù hợp.

Phân biệt hai khái niệm này giúp giải thích vì sao một module có trên đĩa nhưng không được đưa vào runtime graph, vì sao `requires transitive` ảnh hưởng đến khả năng đọc module, vì sao service provider đôi khi không được liên kết tự động, và vì sao ứng dụng có thể gặp lỗi trước khi `main()` chạy.

Bài học này thuộc chương **Module và truy cập** của module RUNTIME_JVM_RUNTIME. Trọng tâm là quá trình resolution khi khởi động, vai trò của root modules và observable modules, service binding, quan hệ readability/exports/opens, cũng như cách tạo layer bằng API.

Sau bài học, bạn có thể:

- Giải thích module graph, module configuration và module layer khác nhau thế nào.
- Xác định module gốc và các module có thể được quan sát trên module path/runtime image.
- Mô tả cách `requires`, `requires transitive` và `requires static` ảnh hưởng đến resolution và readability.
- Giải thích `exports`, `opens`, `uses` và `provides` trong quá trình chạy ứng dụng.
- Sử dụng các tùy chọn launcher để quan sát hoặc điều chỉnh module graph.
- Tạo `Configuration` và `ModuleLayer` bằng API Java.
- Chẩn đoán lỗi thiếu module, xung đột package, service binding và lỗi truy cập module.

## 1. Từ module descriptor đến module graph

Một module có tên và một descriptor mô tả các quan hệ cũng như quyền truy cập của nó. Với named module thông thường, descriptor được khai báo trong `module-info.java` và biên dịch thành `module-info.class`.

Ví dụ:

```java
module com.acme.report {
    requires com.acme.data;
    requires transitive com.acme.api;

    exports com.acme.report.api;
    opens com.acme.report.model to com.acme.json;

    uses com.acme.api.Formatter;
}
```

Descriptor này nói rằng:

- `com.acme.report` cần module `com.acme.data`.
- Module phụ thuộc và các module đọc `com.acme.report` cũng có thể đọc `com.acme.api` qua quan hệ `requires transitive`.
- Package `com.acme.report.api` được export để module đọc `com.acme.report` có thể truy cập các kiểu public trong package đó theo quy tắc Java.
- Package `com.acme.report.model` được mở cho deep reflection từ `com.acme.json`.
- Module sử dụng service có kiểu `com.acme.api.Formatter`.

Khi JVM khởi động ứng dụng module, module system cần xác định các module nào thuộc cấu hình chạy. Kết quả là một đồ thị phụ thuộc đã được phân giải, không phải danh sách tất cả JAR nằm trong thư mục.

### 1.1. Ba khái niệm cần tách biệt

| Khái niệm | Vai trò |
|---|---|
| Module descriptor | Khai báo tên module, dependency, package exports/opens và service use/provision. |
| Module graph / configuration | Tập module đã được tìm và phân giải cùng các quan hệ phụ thuộc, readability và service binding liên quan. |
| Module layer | Môi trường runtime chứa các module của configuration, gắn với một hoặc nhiều parent layer và class loader. |

`Configuration` là biểu diễn của kết quả resolution. `ModuleLayer` là cấu trúc runtime được tạo từ configuration đó. Một configuration có thể được dùng để tạo layer với cách ánh xạ class loader khác nhau; vì vậy graph và layer có liên hệ chặt chẽ nhưng không phải cùng một đối tượng.

## 2. Module system tìm những module nào?

Trước khi phân giải dependency, module system cần biết các module nào có thể được tìm thấy. Tập này thường được gọi là **observable modules**.

Nguồn module phổ biến gồm:

- **System modules:** các module trong runtime image của JDK, thường được tìm qua `ModuleFinder.ofSystem()`.
- **Application modules:** các module trên module path, thường được chỉ định bằng `--module-path` hoặc `-p`.
- **Automatic modules:** JAR không có `module-info.class` nhưng được đặt trên module path có thể được coi là automatic module.
- **Parent configurations/layers:** khi tạo layer mới bằng API, các module ở parent layer có thể tham gia vào quá trình resolution theo quan hệ đã có.

Module path có thể chứa thư mục module đã giải nén hoặc JAR module. Classpath là cơ chế khác: mã trên classpath thuộc unnamed module của class loader tương ứng, không phải một named module có descriptor thông thường.

### 2.1. Named module

Một named module có descriptor rõ ràng. Tên module phải duy nhất trong configuration. Descriptor cho module biết nó cần module nào, export package nào và có cung cấp hoặc sử dụng service nào.

Để xem descriptor trong JAR:

```bash
jar --describe-module --file libs/com.acme.api.jar
```

Để xem các module trong runtime image:

```bash
java --list-modules
```

### 2.2. Automatic module

Một JAR không có descriptor nhưng được đặt trên module path có thể trở thành automatic module. Tên module thường được lấy từ thuộc tính `Automatic-Module-Name` trong manifest nếu có; nếu không, tên có thể được suy ra từ tên file theo quy tắc của Java.

Automatic module có các đặc điểm rộng để hỗ trợ migration:

- Nó đọc các module khác trong cấu hình theo quy tắc automatic module.
- Các package của nó được export rộng rãi.
- Nó có thể phụ thuộc vào nhiều module mà một explicit module không thể khai báo theo cùng cách.

Điều này giúp thư viện cũ hoạt động trên module path, nhưng làm giảm mức đóng gói và tính tường minh. Khi có thể, nên chuyển thư viện sang explicit module descriptor hoặc xác định tên automatic module ổn định bằng manifest.

### 2.3. Unnamed module và classpath

Mã chạy trên classpath thuộc unnamed module gắn với class loader tương ứng. Unnamed module không có tên module cố định và không được khai báo bằng `module-info.java`. Nó có khả năng đọc rộng đối với các module phù hợp trong layer của nó và export các package của chính nó theo quy tắc unnamed module.

Đây là lý do ứng dụng có thể dùng classpath cùng một số named module, nhưng không nên nhầm `-cp` với `--module-path`. Nếu cần kiểm soát dependency và encapsulation theo JPMS, hãy đóng gói mã thành named modules.

## 3. Xác định root modules

Module resolution bắt đầu từ một tập **root modules**. Từ các root này, module system lần theo dependency để tìm và đưa những module cần thiết vào configuration.

Với ứng dụng khởi chạy bằng:

```bash
java --module-path mods -m com.acme.app/com.acme.app.Main
```

module `com.acme.app` là root chính. Module system đọc descriptor của nó, tìm các module được khai báo bằng `requires`, rồi tiếp tục xử lý dependency của các module đó.

Có thể bổ sung root modules bằng `--add-modules`:

```bash
java --module-path mods \
     --add-modules com.acme.tools,com.acme.metrics \
     -m com.acme.app/com.acme.app.Main
```

Các giá trị đặc biệt thường dùng gồm:

| Giá trị | Ý nghĩa khái quát |
|---|---|
| Tên module | Thêm module có tên vào tập root. |
| `ALL-DEFAULT` | Thêm các module export ít nhất một package không giới hạn cho module cụ thể, theo định nghĩa của launcher. |
| `ALL-SYSTEM` | Thêm tất cả system modules có thể quan sát. |
| `ALL-MODULE-PATH` | Thêm tất cả module tìm được trên module path làm root. |

Không nên dùng `ALL-MODULE-PATH` như giải pháp mặc định. Nó có thể đưa vào runtime nhiều module không cần thiết, làm tăng phạm vi module được resolve và khiến xung đột hoặc lỗi cấu hình khó nhận diện hơn. Ưu tiên root rõ ràng và dependency được khai báo trong descriptor.

### 3.1. `--limit-modules`

`--limit-modules` giới hạn tập system modules có thể quan sát cùng với những module cần thiết theo dependency closure của các root. Nó thường dùng để tạo môi trường chạy nhỏ hơn hoặc kiểm tra ứng dụng có vô tình phụ thuộc module JDK ngoài dự kiến hay không.

Ví dụ:

```bash
java --limit-modules java.base,java.logging \
     --module-path mods \
     -m com.acme.app/com.acme.app.Main
```

Đây chỉ là ví dụ minh họa. Nếu `com.acme.app` hoặc dependency cần module khác, quá trình resolution sẽ thất bại. Hãy xác định module closure thực tế trước khi áp dụng giới hạn trong production.

## 4. Resolution đi theo các quan hệ `requires`

Sau khi có root modules và module finder, module system tìm dependency được khai báo trong descriptor. Một module explicit thường phải khai báo trực tiếp các module mà nó cần đọc.

```java
module com.acme.app {
    requires com.acme.service;
}

module com.acme.service {
    requires com.acme.api;
}

module com.acme.api {
    exports com.acme.api;
}
```

Nếu `com.acme.app` là root, resolution phải tìm được `com.acme.service` và `com.acme.api`. Nếu một dependency bắt buộc không tồn tại trong tập observable modules, resolution thất bại trước khi ứng dụng vào `main()`.

### 4.1. `requires` thường

`requires M` khai báo module hiện tại phụ thuộc module `M`. Module hiện tại đọc `M`, và resolution phải tìm được `M` khi quan hệ này cần thiết ở runtime.

Đây là dependency trực tiếp. Nếu module A cần API của C thông qua B, việc B đọc C không tự động có nghĩa A đọc C. A nên khai báo dependency trực tiếp hoặc B nên dùng `requires transitive` nếu API của C xuất hiện trong contract mà B công khai cho consumer.

### 4.2. `requires transitive`

`requires transitive M` vừa khai báo dependency, vừa truyền khả năng đọc `M` đến các module đọc module hiện tại. Nó phù hợp khi API public của module hiện tại để lộ kiểu từ `M`.

Ví dụ:

```java
module com.acme.service {
    requires transitive com.acme.api;
    exports com.acme.service.api;
}

module com.acme.app {
    requires com.acme.service;
}
```

Nếu kiểu trong package `com.acme.service.api` có phương thức nhận hoặc trả về kiểu thuộc `com.acme.api`, việc truyền readability giúp `com.acme.app` đọc được module API thông qua dependency service.

Không nên gắn `transitive` cho mọi dependency. Chỉ dùng khi module phụ thuộc thực sự là một phần của API mà consumer cần truy cập.

### 4.3. `requires static`

`requires static M` thể hiện dependency cần ở compile time nhưng có thể không có ở runtime. Nếu module `M` hiện diện trong cấu hình runtime, quan hệ đọc được áp dụng; nếu không có, dependency này không nhất thiết làm resolution thất bại.

Ví dụ:

```java
module com.acme.app {
    requires static com.acme.annotations;
}
```

Điều này hữu ích với annotation hoặc công cụ chỉ cần khi compile. Tuy nhiên, nếu mã runtime thực sự gọi class của module tùy chọn mà module đó không có, ứng dụng vẫn có thể gặp lỗi nạp class. `requires static` không tự biến mọi lần sử dụng dependency thành an toàn khi module vắng mặt.

## 5. Resolution graph và readability không phải một khái niệm

Module graph mô tả các module được đưa vào configuration và quan hệ phụ thuộc. Readability xác định module nào có thể đọc module nào khi kiểm tra truy cập kiểu và thành viên.

Ví dụ:

```text
com.acme.app ──requires──> com.acme.service
com.acme.service ──requires transitive──> com.acme.api
```

Khi graph được resolve, `com.acme.app` đọc `com.acme.service`; vì dependency thứ hai là transitive, `com.acme.app` cũng đọc `com.acme.api`. Nếu `com.acme.service` chỉ khai báo `requires com.acme.api`, app không tự động có readability đến API chỉ vì service đọc API.

Một module đọc module khác vẫn chưa đủ để truy cập mọi package của nó. Còn cần package được export hoặc open phù hợp.

## 6. `exports` và `opens` quyết định kiểu nào được truy cập

`exports` và `opens` là hai cơ chế khác nhau.

| Directive | Mục tiêu | Phạm vi truy cập |
|---|---|---|
| `exports p` | Công khai API trong package `p`. | Cho phép module đọc module hiện tại truy cập các kiểu public và thành viên public được phép theo quy tắc Java. |
| `exports p to M` | Export có chọn lọc. | Chỉ module được liệt kê mới có quyền truy cập API public của package. |
| `opens p` | Cho phép deep reflection trên package `p` lúc runtime. | Hỗ trợ truy cập reflective đến thành viên không public theo quy tắc reflection/module. |
| `opens p to M` | Mở package có chọn lọc. | Chỉ module được chỉ định có quyền deep reflection. |
| `open module M` | Mở tất cả package của module cho deep reflection. | Không đồng nghĩa export tất cả package như API compile-time. |

Ví dụ:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.model to com.acme.json;
}
```

Consumer có thể dùng API public trong `com.acme.domain.api`. Framework `com.acme.json` có thể dùng reflection sâu trên package model theo cơ chế được mở. Các module khác không tự động có quyền deep reflection vào package đó.

`--add-exports` và `--add-opens` có thể bổ sung quyền trong runtime cho mục đích tương thích hoặc chẩn đoán:

```bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar legacy-app.jar
```

Đây là ví dụ cho mã trên classpath (unnamed module). Không nên thêm hàng loạt package nội bộ của JDK vào cấu hình production. Hãy xác định thư viện nào cần quyền truy cập và ưu tiên nâng cấp thư viện để dùng API được hỗ trợ.

## 7. Service binding: `uses`, `provides` và `--bind-services`

JPMS hỗ trợ service provider thông qua `uses` và `provides` trong module descriptor. Điều này kết nối module graph với cơ chế `ServiceLoader`.

Ví dụ module API:

```java
module com.acme.codec.api {
    exports com.acme.codec.api;
}
```

Module ứng dụng sử dụng service:

```java
module com.acme.app {
    requires com.acme.codec.api;
    uses com.acme.codec.api.Codec;
}
```

Module cung cấp implementation:

```java
module com.acme.codec.json {
    requires com.acme.codec.api;
    provides com.acme.codec.api.Codec
        with com.acme.codec.json.JsonCodec;
}
```

`uses` khai báo service type mà module cần. `provides ... with ...` khai báo provider implementation. Provider class không nhất thiết phải export package implementation cho consumer; service binding và `ServiceLoader` có thể tạo provider theo quy tắc module system.

### 7.1. Vì sao provider có thể không xuất hiện?

Việc module provider nằm trên module path chưa đủ để đảm bảo nó được đưa vào configuration. Nếu chỉ resolve dependency `requires`, module provider không phải lúc nào cũng được chọn nếu không có đường dependency dẫn tới nó.

Service binding có thể đưa provider modules cùng các dependency của chúng vào graph khi có module sử dụng service tương ứng. Trong API, `Configuration.resolveAndBind()` thực hiện resolution có service binding. Ở launcher, `--bind-services` yêu cầu liên kết các service provider modules có thể quan sát cùng dependency của chúng.

Ví dụ:

```bash
java --module-path mods \
     --bind-services \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

`--bind-services` không thay thế `uses` trong explicit module descriptor. Module dùng service cần khai báo service type theo đúng module descriptor; nếu chạy classpath/unnamed module thì quy tắc provider discovery tương ứng khác.

### 7.2. Service binding và `ServiceLoader`

Sau khi provider module được đưa vào layer, ứng dụng có thể dùng:

```java
ServiceLoader<Codec> codecs = ServiceLoader.load(Codec.class);

for (Codec codec : codecs) {
    System.out.println(codec.getClass().getName());
}
```

Trong named module, `uses` là khai báo quan trọng để module system biết module tiêu thụ service nào. Khi provider không xuất hiện, hãy kiểm tra cả `uses`, `provides`, module path, service binding và class loader/layer nơi `ServiceLoader` đang tìm.

## 8. Quy trình resolution khi khởi động

Ở mức khái quát, một lần khởi động ứng dụng trên module path diễn ra như sau:

1. Launcher đọc các tùy chọn như `--module-path`, `--module`, `--add-modules`, `--limit-modules` và `--bind-services`.
2. Module finder tìm các module có thể quan sát từ system modules và module path.
3. Launcher xác định root modules, thường gồm module chính được chỉ định bởi `-m` và các root bổ sung.
4. Module system đọc descriptor, tìm các dependency `requires` và xây dựng graph.
5. Nếu bật service binding, provider modules phù hợp và dependency của chúng được xem xét để đưa vào graph.
6. Resolution kiểm tra các điều kiện như dependency bắt buộc, tên module, package và quan hệ module.
7. Từ configuration đã resolve, launcher tạo boot layer và ánh xạ module sang class loader theo chính sách runtime.
8. Launcher tìm main class trong module được chỉ định và bắt đầu thực thi.

```mermaid
flowchart TD
    A[Launcher options] --> B[ModuleFinder: system + module path]
    B --> C[Chọn root modules]
    C --> D[Đọc requires và resolve dependencies]
    D --> E{Có --bind-services?}
    E -->|Có| F[Thêm service provider modules và dependencies]
    E -->|Không| G[Tiếp tục graph đã resolve]
    F --> H[Configuration]
    G --> H
    H --> I[Kiểm tra điều kiện và package constraints]
    I --> J[Định nghĩa boot ModuleLayer]
    J --> K[Chọn main class và chạy ứng dụng]
```

Thứ tự chi tiết có thể có khác biệt giữa launcher và API, nhưng mô hình này giúp xác định giai đoạn gây lỗi: tìm module, resolve dependency, bind service, tạo layer hay thực thi ứng dụng.

## 9. Các tùy chọn launcher quan trọng

| Tùy chọn | Vai trò |
|---|---|
| `--module-path` hoặc `-p` | Chỉ định nơi tìm named/automatic modules của ứng dụng. |
| `--module` hoặc `-m` | Chỉ định module và tùy chọn main class để chạy. |
| `--add-modules` | Bổ sung root modules ngoài tập root mặc định. |
| `--limit-modules` | Giới hạn tập system modules có thể quan sát. |
| `--bind-services` | Thực hiện service binding khi resolution để đưa provider modules phù hợp vào graph. |
| `--show-module-resolution` | In thông tin các module được resolve và quan hệ liên quan trong quá trình khởi chạy. |
| `--add-reads` | Bổ sung quan hệ readability giữa module nguồn và module đích. |
| `--add-exports` | Export package của module nguồn cho module đích. |
| `--add-opens` | Mở package của module nguồn cho deep reflection từ module đích. |
| `--patch-module` | Bổ sung hoặc thay nội dung của một module trong một số tình huống đặc biệt. |

Ví dụ quan sát resolution:

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Khi launcher báo thiếu module, hãy kiểm tra tên root, đường dẫn module path, tên module trong descriptor và các dependency bắt buộc. Khi resolution thành công nhưng ứng dụng gặp `IllegalAccessError` hoặc `InaccessibleObjectException`, hãy kiểm tra readability, exports/opens thay vì tiếp tục thêm module path.

## 10. Tạo module layer bằng Java API

Java cung cấp API trong `java.lang.module` và `java.lang.ModuleLayer` để tìm module, resolve configuration và tạo layer mới một cách lập trình.

Các lớp chính:

- `ModuleFinder`: tìm module từ system image, thư mục hoặc JAR.
- `ModuleReference`: tham chiếu đến module được tìm thấy.
- `Configuration`: kết quả resolution của module graph.
- `ModuleLayer`: layer runtime chứa các module đã được định nghĩa.
- `ModuleLayer.Controller`: đối tượng điều khiển layer để bổ sung một số quan hệ reads/exports/opens theo quyền API.

### 10.1. Tìm module và resolve configuration

Ví dụ giả định module plugin nằm trong thư mục `plugins` và cần parent boot configuration:

```java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.Set;

ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));
Configuration parent = ModuleLayer.boot().configuration();

Configuration configuration = parent.resolve(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin")
);
```

Các tham số của `resolve` gồm:

1. Finder chứa module cần tìm ở phía trước/nguồn module mới.
2. Finder phía sau dùng cho các module thuộc cấu hình parent theo mô hình API.
3. Tập root module cần resolve.

Trong ví dụ này, `com.acme.plugin` là root. Các dependency của nó được tìm theo finder và parent configuration. Nếu module bắt buộc không được tìm thấy hoặc graph không hợp lệ, resolution ném lỗi như `FindException` hoặc `ResolutionException`.

Nếu cần service binding, dùng `resolveAndBind()`:

```java
Configuration configuration = parent.resolveAndBind(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin")
);
```

`resolveAndBind()` xét các service provider có thể quan sát theo quy tắc service binding, dựa trên các service được module trong graph sử dụng.

### 10.2. Tạo layer với một class loader

```java
import java.util.List;

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader()
);

ModuleLayer pluginLayer = controller.layer();
```

`defineModulesWithOneLoader()` ánh xạ các module mới trong configuration vào một class loader chung (cùng với quan hệ parent loader được cung cấp). Cách này phù hợp khi các module trong layer có thể chia sẻ namespace và package theo các ràng buộc loader.

### 10.3. Tạo layer với nhiều class loader

```java
import java.util.List;

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithManyLoaders(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader()
);

ModuleLayer pluginLayer = controller.layer();
```

`defineModulesWithManyLoaders()` tạo loader riêng cho các module mới trong layer theo quy tắc API. Điều này hữu ích khi cần cách ly class loader ở mức module, nhưng không có nghĩa mọi dependency được cách ly tuyệt đối: các module vẫn có quan hệ readability và parent layer.

### 10.4. Tự cung cấp ánh xạ class loader

`ModuleLayer.defineModules()` cho phép truyền hàm ánh xạ module sang class loader. Cách này linh hoạt hơn nhưng đòi hỏi người thiết kế bảo đảm loader được chọn phù hợp với module, package và quan hệ parent. Nếu các module có package xung đột nhưng bị gán vào cùng loader, layer creation có thể thất bại.

### 10.5. Layer không tự động thay thế thread context class loader

Tạo một `ModuleLayer` không tự động làm mọi framework hoặc `ServiceLoader` trong ứng dụng dùng loader của layer mới. Khi cần discovery theo plugin layer, hãy truyền loader/layer phù hợp hoặc đặt thread context class loader trong phạm vi công việc rồi khôi phục lại sau đó.

## 11. Boot layer và các layer con

Launcher tạo boot layer từ module graph của runtime khi khởi chạy ứng dụng modular. Có thể lấy layer này bằng:

```java
ModuleLayer boot = ModuleLayer.boot();
```

Một ứng dụng có thể tạo layer con để nạp plugin hoặc nhóm module động. Layer con có thể có một hoặc nhiều parent layer. Module trong layer con có thể đọc module từ parent theo dependency và visibility được cấu hình.

Ví dụ khái niệm:

```text
Boot layer
├── java.base
├── java.logging
├── com.acme.api
└── com.acme.host
     |
     +-- Plugin layer A
     |    └── com.acme.plugin.a
     |
     +-- Plugin layer B
          └── com.acme.plugin.b
```

Hai plugin layer có thể dùng các phiên bản implementation khác nhau nếu graph, package và class loader được thiết kế phù hợp. API mà host và plugin trao đổi nên nằm trong boot/parent layer chung để giữ class identity thống nhất.

### 11.1. Thêm quan hệ reads/exports/opens qua Controller

`ModuleLayer.Controller` có các phương thức như `addReads`, `addExports` và `addOpens` để điều chỉnh quan hệ module trong phạm vi quyền mà controller sở hữu.

Ví dụ minh họa:

```java
Module hostModule = Host.class.getModule();
Module pluginModule = pluginLayer.findModule("com.acme.plugin")
        .orElseThrow();

controller.addReads(pluginModule, hostModule);
```

Đây là thao tác thay đổi quan hệ readability trong runtime. Không nên dùng như giải pháp thay thế cho descriptor đúng đắn nếu quan hệ đó là một phần ổn định của thiết kế. Với API công khai lâu dài, hãy khai báo `requires`, `exports` hoặc `opens` trong descriptor.

## 12. Các lỗi thường gặp khi resolve graph hoặc tạo layer

| Lỗi | Giai đoạn thường gặp | Nguyên nhân cần kiểm tra |
|---|---|---|
| `FindException` | Tìm module | Module không tìm thấy, module path sai, JAR/module descriptor không đọc được hoặc lỗi khi tìm module. |
| `InvalidModuleDescriptorException` | Đọc descriptor | `module-info.class` hoặc metadata module không hợp lệ. |
| `ResolutionException` | Resolve graph | Graph không thỏa điều kiện resolution, chẳng hạn xung đột package hoặc các ràng buộc module không tương thích; module không tìm thấy thường được báo qua `FindException`. |
| `LayerInstantiationException` | Tạo layer | Không thể ánh xạ module vào loader/layer hợp lệ, ví dụ ràng buộc package và class loader bị vi phạm. |
| `IllegalAccessError` | Liên kết/thực thi | Module không đọc được module khác hoặc package không export phù hợp. |
| `InaccessibleObjectException` | Reflection runtime | Package không được mở cho deep reflection từ module thực hiện truy cập. |
| `ServiceConfigurationError` | Service discovery | Provider không hợp lệ, không tạo được provider hoặc cấu hình service không khớp. |
| `NoClassDefFoundError` | Loading/linkage sau resolution | Class/dependency runtime không thể được cung cấp bởi loader tương ứng. |

Thông báo lỗi chính xác phụ thuộc phiên bản JDK và đường khởi chạy. Đọc nguyên nhân gốc (`Caused by`) và xác định lỗi xảy ra ở giai đoạn nào trước khi thay đổi module descriptor.

### 12.1. Thiếu module bắt buộc

Nếu module `com.acme.service` khai báo `requires com.acme.api` nhưng module API không có trong module path hoặc parent configuration phù hợp, resolution không thể hoàn tất. Kiểm tra tên module thực tế bằng `jar --describe-module`, không chỉ dựa vào tên file JAR.

### 12.2. Split package và ánh xạ loader

Hai module cùng chứa package có thể gây xung đột khi resolve hoặc tạo layer, đặc biệt khi chúng được ánh xạ vào cùng một class loader. Cần hợp nhất package về một module, thay đổi ranh giới package hoặc thiết kế lại loader mapping. Không nên xử lý split package bằng cách thêm `--add-exports`; exports không hợp nhất hai package thành một.

### 12.3. Readability có nhưng package không export

Module A có `requires B`, nhưng nếu B không export package chứa kiểu mà A truy cập, A vẫn không thể dùng kiểu public trong package đó theo quy tắc module. Cần thêm export phù hợp trong descriptor B hoặc dùng qualified export nếu chỉ muốn cấp quyền cho A.

### 12.4. Reflection cần opens

Framework có thể tìm thấy class nhưng không truy cập được private field/constructor qua reflection. Khi đó, kiểm tra `opens` hoặc `--add-opens`; thêm `requires` hoặc `--add-exports` có thể không giải quyết deep reflection.

### 12.5. Provider không được liên kết

Nếu provider module có trên module path nhưng không có đường `requires` đến nó, provider có thể không thuộc configuration. Kiểm tra `uses` ở consumer, `provides` ở provider và dùng service binding (`resolveAndBind()` hoặc `--bind-services`) khi phù hợp.

## 13. Công cụ quan sát module resolution

### 13.1. Xem module trong runtime image

```bash
java --list-modules
```

Lệnh này liệt kê các module có thể quan sát theo runtime và các launcher options hiện tại. Khi cần kiểm tra module ứng dụng, hãy truyền `--module-path` tương ứng cùng lệnh.

### 13.2. Xem descriptor trong JAR

```bash
jar --describe-module --file mods/com.acme.app.jar
```

Kiểm tra tên module, `requires`, `exports`, `opens`, `uses` và `provides`. Với automatic module, công cụ có thể báo tên module suy ra từ JAR.

### 13.3. Xem graph khi khởi động

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Đầu ra giúp biết module nào được resolve và module nào được dùng làm dependency. Khi cần, kết hợp `--bind-services` để kiểm tra provider modules có được đưa vào graph hay không.

### 13.4. Phân tích dependency tĩnh

```bash
jdeps --module-path mods --check com.acme.app
```

`jdeps` giúp phân tích dependency và một số vấn đề module ở mức bytecode. Nó không thay thế việc chạy ứng dụng với đúng launcher options, class loader và service binding.

### 13.5. Kiểm tra từ Java code

```java
ModuleLayer layer = ModuleLayer.boot();

layer.modules().stream()
        .map(Module::getName)
        .sorted()
        .forEach(System.out::println);
```

Có thể dùng `layer.findModule("com.acme.api")` để tìm module theo tên, hoặc `layer.configuration()` để xem configuration đã được resolve. Với layer con, kiểm tra cả parent layers và loader của module cụ thể.

## 14. Bài thực hành: phân giải plugin module khi khởi động

Tạo ba module nhỏ:

```text
mods/
├── com.acme.codec.api.jar
├── com.acme.codec.json.jar
└── com.acme.app.jar
```

Module API:

```java
module com.acme.codec.api {
    exports com.acme.codec.api;
}
```

```java
package com.acme.codec.api;

public interface Codec {
    String name();
}
```

Module provider:

```java
module com.acme.codec.json {
    requires com.acme.codec.api;
    provides com.acme.codec.api.Codec
        with com.acme.codec.json.JsonCodec;
}
```

```java
package com.acme.codec.json;

import com.acme.codec.api.Codec;

public final class JsonCodec implements Codec {
    public String name() {
        return "json";
    }
}
```

Module ứng dụng:

```java
module com.acme.app {
    requires com.acme.codec.api;
    uses com.acme.codec.api.Codec;
}
```

```java
package com.acme.app;

import com.acme.codec.api.Codec;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader.load(Codec.class)
                .forEach(codec -> System.out.println(codec.name()));
    }
}
```

### Bước 1: Biên dịch module

Biên dịch API trước, rồi dùng module path chứa API để biên dịch provider và app. Có thể dùng `javac --module-source-path` nếu đặt source theo cấu trúc module; hoặc build riêng từng module vào thư mục output tương ứng.

### Bước 2: Chạy không bật service binding

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Quan sát graph. Module app yêu cầu API, nhưng provider không nhất thiết được resolve chỉ vì JAR provider có mặt trên module path.

### Bước 3: Chạy với service binding

```bash
java --module-path mods \
     --bind-services \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Quan sát provider module được đưa vào graph và `ServiceLoader` phát hiện `JsonCodec`.

### Bước 4: Thử bỏ `uses`

Xóa `uses com.acme.codec.api.Codec` khỏi descriptor app, biên dịch lại và chạy với `--bind-services`. Provider có thể không được liên kết như trước; khi mã trong named module gọi `ServiceLoader.load(Codec.class)` mà module không khai báo `uses`, API từ chối yêu cầu bằng `IllegalCallerException`. Điều này cho thấy consumer descriptor là một phần của hợp đồng module.

### Bước 5: Tạo layer con bằng API

Viết một host class sử dụng `ModuleFinder.of(pluginPath)`, gọi `resolveAndBind()` với root module plugin, sau đó tạo layer bằng `defineModulesWithOneLoader()` hoặc `defineModulesWithManyLoaders()`. Dùng `layer.modules()` để in các module đã được tạo và dùng `ServiceLoader.load(layer, Codec.class)` khi cần tìm provider trong layer cụ thể.

### Bảng kết quả cần ghi

| Lần chạy | Root modules | Service binding | Module/provider được resolve | Kết quả |
|---|---|---|---|---|
| A | `com.acme.app` | Tắt | Ghi lại graph thực tế | Ghi nhận provider có xuất hiện hay không. |
| B | `com.acme.app` | Bật | Ghi lại graph thực tế | Kiểm tra provider và output của `ServiceLoader`. |
| C | `com.acme.app` | Bật, bỏ `uses` | Ghi lại graph thực tế | So sánh lỗi/cảnh báo và khả năng tìm provider. |
| D | Plugin root trong API | `resolveAndBind()` | Ghi lại configuration/layer | Kiểm tra parent layer, loader mapping và service discovery. |

## 15. Quy trình chẩn đoán lỗi module startup

Khi ứng dụng không khởi động được trên module path, hãy tách vấn đề theo giai đoạn:

1. **Kiểm tra launcher command.** Xác nhận `--module-path`, `-m`, root modules và biến môi trường bổ sung.
2. **Kiểm tra module descriptor.** Dùng `jar --describe-module` để xác nhận tên module và các directive.
3. **Kiểm tra module có thể quan sát.** Xác nhận JAR nằm đúng module path, system module có trong runtime image và module name không bị suy ra khác dự kiến.
4. **Kiểm tra dependency closure.** Lần theo từng `requires`, đặc biệt dependency bắc cầu và `requires static`.
5. **Kiểm tra service binding.** Xác nhận `uses`, `provides`, `--bind-services` hoặc `resolveAndBind()`.
6. **Kiểm tra readability và package access.** Phân biệt thiếu `requires`, thiếu `exports` và thiếu `opens`.
7. **Kiểm tra layer và loader mapping.** Với layer động, xem parent layer, root modules, một-loader/nhiều-loader và split package.
8. **Quan sát graph.** Dùng `--show-module-resolution`, `jdeps` và API `Configuration`/`ModuleLayer` để xác định module nào được resolve.
9. **Tái hiện bằng đúng JDK và artifact.** Cùng runtime image, module path, flags và thứ tự triển khai như môi trường lỗi.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi JAR trên module path đều tự động được resolve. | Module path cung cấp observable modules; root và dependency/service binding quyết định module nào vào configuration. |
| `requires transitive` chỉ là cách viết khác của `requires`. | Nó truyền readability đến các module đọc module hiện tại. |
| `requires static` đảm bảo class tùy chọn luôn có khi chạy. | Nó cho phép dependency vắng mặt ở runtime; nếu code thực sự dùng class thiếu vẫn có thể lỗi. |
| `exports` và `opens` giống nhau. | `exports` công khai API; `opens` cho phép deep reflection runtime. |
| `--bind-services` tự tìm mọi provider bất kể consumer. | Service binding dựa trên service được khai báo sử dụng và các provider có thể quan sát theo quy tắc module system. |
| Module graph và module layer là một. | Configuration biểu diễn kết quả resolution; layer là cấu trúc runtime được tạo từ configuration. |
| `--add-exports` sửa được module không có trên module path. | Nó chỉ điều chỉnh package export/readability liên quan; không cung cấp module/JAR bị thiếu. |
| Tạo layer mới tự động làm framework dùng loader của layer đó. | Cần truyền layer/loader phù hợp cho service discovery hoặc điều chỉnh TCCL trong phạm vi cần thiết. |
| `--add-modules ALL-MODULE-PATH` là cách tốt nhất để sửa lỗi thiếu module. | Nó mở rộng tập root; nên xác định dependency thực sự và khai báo đúng trong descriptor. |

## 17. Tự kiểm tra

**Tình huống 1:** `com.acme.app` là root và khai báo `requires com.acme.service`. `com.acme.service` khai báo `requires com.acme.api`. Module nào cần có trong configuration?

**Gợi ý:** Cả app, service và API đều cần được resolve vì đây là dependency closure bắt buộc.

**Tình huống 2:** Module B khai báo `requires transitive C`; module A chỉ `requires B`. A có đọc C không?

**Gợi ý:** Có. `transitive` truyền readability đến module đọc B.

**Tình huống 3:** Module A đọc B nhưng B không export package `p`. A có thể truy cập kiểu public trong `p` không?

**Gợi ý:** Không theo quy tắc module thông thường; readability không thay thế exports.

**Tình huống 4:** Framework cần truy cập private field bằng reflection. Nên xem `exports` hay `opens`?

**Gợi ý:** `opens` cho phép deep reflection; có thể dùng qualified opens nếu chỉ framework đó cần truy cập.

**Tình huống 5:** Provider module có trên module path nhưng không xuất hiện trong layer. Nên kiểm tra gì?

**Gợi ý:** `uses` của consumer, `provides` của provider, service binding qua `--bind-services` hoặc `resolveAndBind()`, và module finder.

**Tình huống 6:** `Configuration.resolve()` thành công nhưng tạo layer thất bại. Nên kiểm tra gì?

**Gợi ý:** Loader mapping, package constraints, parent layers và lỗi `LayerInstantiationException`.

## Kết luận

Module resolution bắt đầu từ các root modules, tìm dependency trong tập observable modules và tạo configuration thể hiện graph đã phân giải. `requires` xác định dependency; `requires transitive` truyền readability; `requires static` cho phép dependency tùy chọn ở runtime. `exports` kiểm soát API public, `opens` kiểm soát deep reflection, còn `uses`/`provides` kết nối service provider với service binding. Từ configuration, JVM tạo module layer và ánh xạ module vào class loader. Khi chẩn đoán lỗi startup, hãy xác định lỗi nằm ở tìm module, resolve dependency, service binding, quyền truy cập hay tạo layer; sau đó kiểm tra đúng descriptor, launcher options và runtime graph.
