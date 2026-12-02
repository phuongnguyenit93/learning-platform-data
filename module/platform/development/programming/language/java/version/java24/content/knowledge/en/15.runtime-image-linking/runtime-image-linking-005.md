# Chọn root module, module path và dịch vụ cần đưa vào image

> **Phạm vi phiên bản — 29/11/2026.** Bài thuộc chương **Liên kết runtime image** của module Java 24. [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) có mặt từ **JDK 24** và vẫn có giá trị trên JDK hiện hành, nhưng **việc cho phép liên kết trực tiếp từ runtime image phụ thuộc cấu hình khi nhà cung cấp xây dựng JDK**; không phải mọi bản phân phối đều bỏ thư mục `jmods`. Tài liệu ưu tiên công cụ `jlink` và cơ chế JPMS chính thức trên **JDK 25 LTS trở lên**, không dùng hướng dẫn legacy như `--compress=2` trong JDK 27 (hãy dùng `--compress=zip-6`). Không cần `--enable-preview` để tạo runtime image.

## 1. Bài toán: tạo image vừa đủ mà vẫn chạy đúng

Một JDK đầy đủ có nhiều module tiêu chuẩn, module công cụ và tài nguyên không phải ứng dụng nào cũng cần. Với ứng dụng được tổ chức theo **Java Platform Module System (JPMS)**, `jlink` có thể ghép **các root module do bạn chọn và toàn bộ phụ thuộc cần thiết** thành một runtime image riêng. Nếu đưa module ứng dụng vào image, đây còn là một **application image** tự chứa runtime và mã ứng dụng.

Mục tiêu không chỉ là giảm dung lượng. Một image thiếu module có thể **khởi động bình thường nhưng lỗi khi chạy đến nhánh chức năng cụ thể**, nhất là khi ứng dụng dùng `ServiceLoader`, reflection, JDBC driver, charset, locale, logging provider hoặc các plugin nạp động.

Sau bài này, bạn sẽ:

1. Phân biệt **root modules**, **dependency closure**, **module path** và **service provider modules**.
2. Biết khi nào dùng `--add-modules demo.app`, khi nào cần `--add-modules demo.app,demo.provider`, khi nào dùng `--bind-services`.
3. Tìm provider bằng `jlink --suggest-providers`, đối chiếu kết quả với `uses`/`provides ... with` và `ServiceLoader`.
4. Chọn module path hợp lệ cho `jlink` trên bản JDK **có `jmods` hoặc có khả năng liên kết trực tiếp từ runtime image** nhờ JEP 493.
5. Tạo ba image chạy được từ ví dụ Java 25+, xem module nào được đóng gói, kiểm thử hành vi có/không có provider.
6. Hiểu giới hạn nền tảng, các module tùy chọn, automatic modules, `jpackage` trên JDK 25+ và quy trình cập nhật image an toàn.

## 2. Những khái niệm quan trọng trước khi chạy `jlink`

### 2.1. Root modules và dependency closure

Lệnh:

```bash
jlink --module-path mods --add-modules demo.app --output image-app
```

yêu cầu `jlink`:

- Lấy `demo.app` làm **root module**.
- Từ khai báo `requires` trong module descriptor, tìm các module phụ thuộc cần được resolve, rồi tiếp tục **đệ quy** tới khi được **transitive dependency closure**.
- Đưa các module đã resolve vào image cùng phần runtime cần thiết, ví dụ `java.base`.

`--add-modules` **không** có nghĩa chỉ đóng gói đúng một module được liệt kê. Các module trong `requires` closure vẫn được thêm vào. Ngược lại, **một module chỉ cung cấp implementation cho một service có thể không nằm trong `requires` closure**, do đó sẽ không tự xuất hiện trong image nếu không được chỉ định hoặc dùng service binding.

Ví dụ sơ đồ:

```text
--add-modules demo.app
      │
      ├── requires demo.spi
      │         └── requires java.base (ngầm)
      └── uses demo.spi.GreetingService
                │
                └── KHÔNG tự đồng nghĩa requires demo.provider

module demo.provider:
      requires demo.spi
      provides demo.spi.GreetingService
          with demo.provider.VietnameseGreeting
```

**Không** thêm `demo.provider` vào `requires` chỉ để service discovery: consumer thông thường nên phụ thuộc **SPI/contract** qua `requires`, còn implementation được phát hiện bằng `ServiceLoader`. Nếu chọn một provider cố định khi build image, có thể thêm chính **module provider** vào danh sách roots của `jlink`.

### 2.2. Module path — nơi công cụ tìm module

`--module-path` (dạng ngắn `-p`) chỉ ra **các địa điểm chứa observable modules**. `jlink` đọc được:

- **Modular JAR** có `module-info.class`.
- **JMOD** nếu bản JDK/thư viện phân phối dưới dạng `.jmod`.
- **Exploded module directories** sau khi biên dịch, ví dụ `mods/demo.app/` chứa `module-info.class` và mã class.

`jlink` **không hỗ trợ đưa automatic modules vào image**. Một JAR không có `module-info.class` có thể được java launcher đặt lên module path để trở thành automatic module ở runtime thông thường, nhưng **không thể link trực tiếp** bằng `jlink` như một explicit named module. Với thư viện như vậy, cần tìm bản modular, tạo descriptor thích hợp hoặc thay đổi chiến lược đóng gói; đừng coi việc đổi tên JAR là đủ.

**Đừng lẫn hai flag:** `--module-path mods` là **đường dẫn để tìm**; `--add-modules demo.app` là **tên module cần resolve**. Các thư mục trên module path không tự trở thành root modules.

### 2.3. Service binding là quyết định độc lập

Mẫu JPMS:

```java
// Consumer module-info.java
uses demo.spi.GreetingService;

// Provider module-info.java
provides demo.spi.GreetingService
        with demo.provider.VietnameseGreeting;
```

- `uses` khai báo consumer sử dụng một **service type**.
- `provides ... with` khai báo một hoặc nhiều lớp implementation tương ứng.
- `ServiceLoader.load(GreetingService.class)` truy tìm provider **trong cấu hình module đã resolve**.
- Theo tài liệu `jlink` JDK 25/27, **mặc định jlink không thực hiện service binding**. Các provider **không phải phụ thuộc `requires`** có thể vắng mặt.
- `--bind-services` yêu cầu service binding (tương đương ý tưởng `Configuration.resolveAndBind`), kéo vào những provider modules phù hợp và phụ thuộc của chúng.

Không có quy tắc rằng **mọi** service provider cần được đóng gói: tiêu chí đúng là **những provider nào thực sự được sản phẩm yêu cầu**.

## 3. Bảng quyết định: chọn roots, module path và services

| Tình huống | Roots | Module path | Chiến lược service |
|---|---|---|---|
| App dùng đúng những module khai báo `requires`, không dùng SPI ngoài closure | `demo.app` | `mods` + module nguồn từ JDK | Không cần `--bind-services`. |
| App dùng một implementation cụ thể của SPI | `demo.app,demo.provider` | Có `demo.app`, `demo.spi` và `demo.provider` | **Thêm provider tường minh** để image dự đoán được. |
| App cần mọi provider khả dụng ở thời điểm link | `demo.app` | Chứa **tất cả module provider định chọn** | Dùng `--bind-services`, rồi kiểm tra danh sách thực tế vì có thể kéo thêm provider JDK. |
| App dùng JDBC driver/JCA provider/charset hoặc plugin qua `ServiceLoader` | App + provider cụ thể | Đưa module provider lên module path | Ưu tiên thử `--suggest-providers` và test feature thực tế. |
| App dùng `requires static X` | App, thêm `X` khi cần tính năng tùy chọn | Chứa `X` nếu muốn link | `requires static` không buộc `jlink` thêm `X` nếu không là root/được resolve vì lý do khác. |
| Thư viện là non-modular JAR/automatic module | Không đưa trực tiếp làm root được | Cần explicit modular module | Modularize hoặc chọn `jpackage` với runtime riêng và classpath ứng dụng. |

`--bind-services` **không** “thêm mọi thứ trên module path”. Nó chỉ thêm các module provider liên quan đến service được sử dụng trong graph đang resolve, và tiếp tục xử lý các service từ module vừa được đưa vào theo quy tắc module resolver. Dù vậy, trên JDK đầy đủ có nhiều provider built-in, kết quả có thể lớn hơn đáng kể so với image dùng roots được chọn tường minh.

## 4. JEP 493: vì sao JDK 24 có thể không cần thư mục `jmods`?

Trước khi JEP 493 được hiện thực, một cách phân phối JDK phổ biến chứa cả:

```text
JDK/
├── bin/java, bin/jlink, ...
├── lib/modules            # runtime image đang dùng
└── jmods/*.jmod           # bản module được đóng gói phục vụ jlink
```

**JEP 493** cho phép nhà cung cấp xây JDK theo chế độ `jlink` có thể **lấy các module JDK từ chính runtime image**, thay vì buộc phải lưu **một bản sao dạng JMOD**. Khi nhà cung cấp chọn chế độ này, bộ cài có thể **không có `jmods/`** mà `jlink` vẫn hoạt động.

Kiểm tra trên **JDK đang sử dụng**, thay vì đoán từ số phiên bản:

```bash
java -version
jlink --version
jlink --help
```

Cuối kết quả `jlink --help` của các bản build có hỗ trợ sẽ thể hiện dòng tương tự:

```text
Capabilities:
    Linking from run-time image enabled
```

Một số bản build khác có thể báo `disabled` và sử dụng `$JAVA_HOME/jmods` như trước. **JEP 493 được đưa vào JDK 24 nhưng phải được bật lúc BUILD JDK; không phải cờ runtime bật trên mọi JDK**. Ví dụ Eclipse Temurin 24 đã bật khả năng này cho bộ cài của họ, trong khi khả năng có/không có `jmods` vẫn phải được kiểm tra theo bản phân phối cụ thể.

**Hệ quả cho module path:**

- Nếu JDK hỗ trợ **linking from runtime image**, các module JDK có thể được lấy ngay từ runtime hiện tại; thường chỉ cần `--module-path mods` cho các **module ứng dụng**.
- Nếu JDK sử dụng **packaged JMODs**, tài liệu `jlink` mô tả `$JAVA_HOME/jmods` là đường dẫn mặc định/được bổ sung khi `java.base` không có trong `--module-path`; có thể chỉ rõ thư mục đó khi cần.
- **Không viết script bắt buộc phải có `$JAVA_HOME/jmods`** trên mọi JDK 25+, vì nhiều bản phân phối `jmods`-less theo JEP 493.
- Nếu đang cố **cross-link image cho OS/CPU khác**, runtime image hiện có của máy build không chứa native runtime của platform đích; cần JMODs được phát hành **riêng cho nền tảng đích** và dùng đúng build/version tương thích.

### Những giới hạn của runtime-image linking

JEP 493 có hạn chế chuyên biệt: khi liên kết từ runtime image không có packaged JMODs, không thể tạo một image mới chứa `jdk.jlink` để tiếp tục dùng `jlink` **lồng nhiều bước**. Một số trường hợp `--bind-services` có thể kéo theo `jdk.jlink` từ providers của JDK, làm lỗi liên kết trên bản JDK kiểu này. Khi gặp tình huống đó, **chọn module provider cần thiết làm root tường minh** và tránh service binding quá rộng.

**Đừng nhầm mục tiêu JEP 493:** nó giúp **giảm kích thước bản phân phối JDK nguồn** bằng cách tránh trùng dữ liệu JMODs. Việc image ứng dụng **nhỏ hơn bao nhiêu** vẫn do **bộ root modules, service providers, resources và plugin jlink** quyết định, không phải chỉ vì có JEP 493.

## 5. Ví dụ thực hành: ứng dụng ba module dùng `ServiceLoader`

Ví dụ có **ba explicit named modules**, không dùng framework, không dùng preview:

| Module | Vai trò | Module descriptor |
|---|---|---|
| `demo.spi` | Định nghĩa hợp đồng dịch vụ `GreetingService`. | `exports demo.spi;` |
| `demo.provider` | Cung cấp implementation cho lời chào tiếng Việt. | `requires demo.spi; provides ... with ...;` |
| `demo.app` | Gọi `ServiceLoader` để tìm các implementation. | `requires demo.spi; uses demo.spi.GreetingService;` |

Tạo cây thư mục dưới **một thư mục học tập riêng** trên máy bạn:

```text
runtime-link-lab/
├── src/
│   ├── demo.spi/
│   │   ├── module-info.java
│   │   └── demo/spi/GreetingService.java
│   ├── demo.provider/
│   │   ├── module-info.java
│   │   └── demo/provider/VietnameseGreeting.java
│   └── demo.app/
│       ├── module-info.java
│       └── demo/app/Main.java
└── mods/                     # sẽ tạo sau khi biên dịch
```

### 5.1. SPI: `demo.spi`

**`src/demo.spi/module-info.java`**

```java
module demo.spi {
    exports demo.spi;
}
```

**`src/demo.spi/demo/spi/GreetingService.java`**

```java
package demo.spi;

public interface GreetingService {
    String greet(String name);
}
```

`exports demo.spi` cho phép các module khác đọc kiểu public `GreetingService`. Nó **không** yêu cầu đưa module provider vào image.

### 5.2. Provider: `demo.provider`

**`src/demo.provider/module-info.java`**

```java
module demo.provider {
    requires demo.spi;
    provides demo.spi.GreetingService
            with demo.provider.VietnameseGreeting;
}
```

**`src/demo.provider/demo/provider/VietnameseGreeting.java`**

```java
package demo.provider;

import demo.spi.GreetingService;

public final class VietnameseGreeting implements GreetingService {
    public VietnameseGreeting() { }

    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

Điểm đáng chú ý: `demo.provider` **không cần `exports demo.provider`** chỉ để service loading hoạt động. Module descriptor `provides ... with` công bố implementation qua cơ chế service. Consumer chỉ biết interface, không cần phụ thuộc trực tiếp implementation.

### 5.3. Consumer: `demo.app`

**`src/demo.app/module-info.java`**

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.GreetingService;
}
```

**`src/demo.app/demo/app/Main.java`**

```java
package demo.app;

import demo.spi.GreetingService;
import java.util.List;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        List<GreetingService> services =
                ServiceLoader.load(GreetingService.class)
                        .stream()
                        .map(provider -> provider.get())
                        .toList();

        System.out.println("Số provider: " + services.size());
        for (GreetingService service : services) {
            System.out.println(service.greet("Lan"));
        }
    }
}
```

Ứng dụng **không ném lỗi khi thiếu provider**. Việc in `Số provider: 0` giúp thấy rõ sự khác biệt giữa các cách link image. Trong sản phẩm thật, nếu provider là **bắt buộc**, hãy kiểm tra `services.isEmpty()` và báo lỗi startup rõ ràng thay vì tiếp tục chạy một dịch vụ không hoạt động.

### 5.4. Biên dịch và kiểm tra module graph

Trong thư mục `runtime-link-lab/`, mở terminal có **JDK 25 LTS trở lên**:

```bash
java -version
javac -version
jlink --version

javac --release 25 --module-source-path src -d mods \
      --module demo.spi,demo.provider,demo.app

java --module-path mods --module demo.app/demo.app.Main
```

Trong **PowerShell** không dùng dấu `\` để nối dòng như Bash:

```powershell
java -version
javac -version
jlink --version

javac --release 25 --module-source-path src -d mods --module demo.spi,demo.provider,demo.app
java --module-path mods --module demo.app/demo.app.Main
```

Với `java` thông thường, module resolver có thể **bind service provider** từ các module quan sát được trên module path, nên khi `demo.provider` có trong `mods`, có thể thấy:

```text
Số provider: 1
Xin chào, Lan!
```

**Đừng dùng kết quả của lệnh `java --module-path mods ...` để kết luận rằng `jlink` tự bao gồm provider.** Java launcher và `jlink` có **mặc định service binding khác nhau**. Chúng ta sẽ kiểm chứng sự khác biệt bằng ba image ở phần tiếp theo.

### 5.5. Kiểm tra phụ thuộc trước khi link

Để liệt kê phụ thuộc module có thể dùng:

```bash
jdeps --module-path mods --module demo.app --print-module-deps
```

Kết quả chính phụ thuộc vào `demo.spi` và `java.base`. Tuy nhiên, **`jdeps` là công cụ phân tích static dependencies**, không tự suy ra mọi dependency phát hiện động qua reflection, `ServiceLoader` hoặc code sinh bằng framework. Vì vậy phải đối chiếu thêm **`uses`/`provides`, `ServiceLoader` và các feature test**.

Để xem descriptor đã được compiler viết đúng:

```bash
java --describe-module demo.app
```

Lưu ý: lệnh trên chỉ tìm module đã observable với launcher; nếu `demo.app` chỉ nằm trong `mods`, phải thêm `--module-path mods`:

```bash
java --module-path mods --describe-module demo.app
```

Kiểm tra phần `uses demo.spi.GreetingService`, và tương tự `java --module-path mods --describe-module demo.provider` để thấy `provides`. Nếu `module-info.java` thiếu `uses` trong module consumer, `ServiceLoader.load(...)` có thể ném `ServiceConfigurationError` dù provider đã có trong image.

## 6. Ba cách link: không provider, provider cụ thể, hoặc tất cả provider

Tất cả lệnh dưới đây chạy **từ thư mục `runtime-link-lab/`** sau khi có `mods/`. Chúng dùng cấu trúc module path tối giản phù hợp khi `jlink` có thể lấy JDK modules từ JMODs hoặc runtime image theo cách bản phân phối hỗ trợ.

### 6.1. Image A — chỉ chọn root `demo.app`

```bash
jlink --module-path mods \
      --add-modules demo.app \
      --launcher app=demo.app/demo.app.Main \
      --output image-no-provider
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app --launcher app=demo.app/demo.app.Main --output image-no-provider
```

Chạy thử:

**Bash (Linux/macOS):**

```bash
./image-no-provider/bin/java --list-modules
./image-no-provider/bin/java --module demo.app/demo.app.Main
```

**PowerShell (Windows):**

```powershell
.\image-no-provider\bin\java.exe --list-modules
.\image-no-provider\bin\java.exe --module demo.app/demo.app.Main
```

Output ứng dụng mong đợi:

```text
Số provider: 0
```

Đây là **image hợp lệ**: `demo.app` và `demo.spi` nằm trong image, nhưng `demo.provider` **không** phải root, không nằm trong `requires` closure và `jlink` mặc định không bind services. `--launcher` tạo lệnh chạy ứng dụng (`image-no-provider/bin/app` trên Unix, script launcher tương ứng trên Windows), nhưng ta dùng `java --module` trong các thử nghiệm để tránh khác biệt đường dẫn launcher theo OS.

Nếu bạn nhìn thấy `demo.provider` trong `--list-modules` ở bước này, hãy kiểm tra lại root list, module graph và image output: **`jlink` không nên âm thầm đưa provider này vào chỉ vì có `uses`**.

### 6.2. Image B — root thêm provider cụ thể

```bash
jlink --module-path mods \
      --add-modules demo.app,demo.provider \
      --launcher app=demo.app/demo.app.Main \
      --output image-explicit-provider
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app,demo.provider --launcher app=demo.app/demo.app.Main --output image-explicit-provider
```

Chạy:

```bash
./image-explicit-provider/bin/java --module demo.app/demo.app.Main
./image-explicit-provider/bin/java --list-modules
```

PowerShell:

```powershell
.\image-explicit-provider\bin\java.exe --module demo.app/demo.app.Main
.\image-explicit-provider\bin\java.exe --list-modules
```

Output ứng dụng:

```text
Số provider: 1
Xin chào, Lan!
```

Image B **kiểm soát chính xác** việc thêm `demo.provider` (cùng các `requires` dependencies của nó). Đây thường là lựa chọn phù hợp khi ứng dụng cần một provider cố định, đặc biệt trên bản JDK kiểu JEP 493 **không có JMODs** và bạn muốn tránh service binding quá rộng vô tình kéo vào công cụ JDK khác.

### 6.3. Image C — thêm provider qua `--bind-services`

```bash
jlink --module-path mods \
      --add-modules demo.app \
      --bind-services \
      --launcher app=demo.app/demo.app.Main \
      --output image-bound-services
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app --bind-services --launcher app=demo.app/demo.app.Main --output image-bound-services
```

Trước khi thử, đọc kỹ **giới hạn JEP 493 ở mục 4**: nếu bản JDK đang link trực tiếp từ runtime image và `--bind-services` kéo theo module `jdk.jlink`, lệnh có thể **thất bại với thông báo về `jdk.jlink`**. Đó là một giới hạn được tài liệu hóa, không phải lý do xóa bỏ provider nghiệp vụ hay thêm JMODs sai phiên bản một cách tùy tiện. Khi gặp lỗi, **quay lại image B**, tức chỉ định tường minh các provider cần thiết.

Nếu tạo image C thành công, chạy:

```bash
./image-bound-services/bin/java --module demo.app/demo.app.Main
./image-bound-services/bin/java --list-modules
```

PowerShell:

```powershell
.\image-bound-services\bin\java.exe --module demo.app/demo.app.Main
.\image-bound-services\bin\java.exe --list-modules
```

Output của demo khi `demo.provider` được bind:

```text
Số provider: 1
Xin chào, Lan!
```

**Không giả định image C chỉ chứa ba module của ví dụ.** Một số service được sử dụng bởi các JDK modules trong graph có thể kéo theo thêm provider khác, như `jdk.charsets` hoặc các security providers. Việc image C **lớn hơn** image B không phải bug nếu graph có thêm các provider được resolve.

## 7. Khám phá provider trước khi quyết định link

Đừng đoán tên module provider chỉ từ package của implementation. Hãy **tra cứu metadata của module** để quyết định:

```bash
jlink --module-path mods --suggest-providers demo.spi.GreetingService
```

Trên JDK/build hỗ trợ tính năng thông thường, output có thông tin về các module **`provides demo.spi.GreetingService`**, trong ví dụ là `demo.provider`. Lệnh `--suggest-providers` **chỉ liệt kê gợi ý**, không tự thêm provider vào output image. Lệnh này hữu ích cả với SPI có sẵn trong JDK, ví dụ:

```bash
jlink --suggest-providers java.security.Provider
```

Trên các JDK hiện hành, có thể nhận về nhiều gợi ý như module cryptography, authentication, naming hoặc smart-card, tùy bản phân phối. **Không mặc định mang tất cả vào image**: chỉ chọn provider mà ứng dụng thực sự cần và được phép phân phối.

### Kiểm tra producer/consumer theo descriptor

Để kiểm tra khai báo JPMS trước khi link:

```bash
java --module-path mods --describe-module demo.app
java --module-path mods --describe-module demo.provider
```

Bạn cần thấy tương ứng:

```text
# Rút gọn, không phải toàn bộ output phụ thuộc JDK:
demo.app:
    requires demo.spi
    uses demo.spi.GreetingService

demo.provider:
    requires demo.spi
    provides demo.spi.GreetingService with demo.provider.VietnameseGreeting
```

**Kết luận khi chọn module:**

- Không có `uses` trong consumer → xem lại descriptor và cách gọi `ServiceLoader`.
- Không có `provides` hoặc implementation không hợp lệ → `--bind-services` **không thể tự sửa** implementation.
- Provider chỉ nằm trong một plain JAR ở classpath ngoài image → không thể kỳ vọng `jlink` kéo nó vào như một named module.
- Nếu muốn cho phép plugin được cài **sau** khi giao image, ứng dụng có thể tiếp tục mở rộng qua module path bên ngoài khi launch, nhưng phải thiết kế quy trình phân phối, trust policy và cách khởi động phù hợp; **khác** mục tiêu image tự chứa toàn bộ provider.

### Service discovery không phải class reflection

`ServiceLoader` dùng các khai báo dịch vụ có cấu trúc. Ngược lại, đoạn:

```java
Class.forName("com.vendor.DriverImpl");
```

có thể nạp class theo chuỗi tên mà `jdeps` không suy ra được. `--bind-services` **không** tự mang mọi class được tìm bằng reflection vào image. Nếu ứng dụng còn dùng reflection, dynamic proxy, plugin hoặc resource lookup, phải kiểm tra riêng các module tương ứng bằng **test thực tế**, không chỉ dùng danh sách `requires`.

## 8. Khi lựa chọn root module, nên xét cả module tùy chọn

### `requires`, `requires transitive` và `requires static`

Giả sử module `demo.app` có:

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.GreetingService;
}
```

`jlink` resolve `demo.spi` vì là dependency bình thường. Với những descriptor phức tạp hơn:

| JPMS declaration | Quan hệ lúc resolve | Khi dùng `jlink` |
|---|---|---|
| `requires X;` | Module hiện tại đọc `X`. | `X` thuộc dependency closure, phải observable. |
| `requires transitive X;` | Module hiện tại đọc `X`; readability có thể truyền tới module phụ thuộc vào module hiện tại. | `X` vẫn thuộc closure; chữ `transitive` liên quan readability, không phải service binding. |
| `requires static X;` | Dependency chỉ cần ở compile time; lúc runtime có thể không được resolve. | Nếu tính năng runtime cần `X`, **chủ động thêm `X` làm root** hoặc đưa vào graph vì một lý do khác. |
| `uses Service;` | Đăng ký điểm tiêu thụ dịch vụ. | **Không tự bảo đảm provider** được đóng gói khi `jlink` không bind services. |
| `provides Service with Impl;` | Đăng ký provider do module này cung cấp. | Provider có hiệu lực khi **module provider được resolve trong image**. |

**Bẫy `requires static`:** với thư viện dùng compiler plugin, annotation processor hoặc plugin runtime tùy chọn, mã có thể biên dịch thành công nhưng tính năng runtime vắng mặt khi module không được đưa vào image. Việc thêm `--bind-services` không giải quyết mọi dependency `requires static`; phải kiểm tra từng feature.

### Không chọn `ALL-MODULE-PATH` để xây image nhỏ

`--add-modules ALL-MODULE-PATH` không phù hợp mục tiêu image tối giản vì có thể đưa **quá nhiều module** vào output. Từ **JDK 24**, theo release notes Oracle, dùng token `ALL-MODULE-PATH` **bắt buộc** chỉ rõ `--module-path`, khác một số cách sử dụng cũ. Dù vậy, bài này ưu tiên **roots cụ thể** và đo graph thực tế; không coi `ALL-MODULE-PATH` là công thức build chuẩn.

Tương tự, `--limit-modules` giới hạn **vũ trụ module observable**; nó không phải phép phân tích tự động giúp chọn module đủ cho mọi nhánh chương trình. Chọn giới hạn quá hẹp có thể làm module/service cần thiết biến mất hoặc tạo lỗi resolve. Hãy bắt đầu với roots và module path đúng; chỉ tối ưu giới hạn khi đã có bộ test đầy đủ.

## 9. Kiểm chứng ba image bằng module list và chức năng

Sau khi link thành công, đối chiếu:

| Thử nghiệm | Image A: `image-no-provider` | Image B: `image-explicit-provider` | Image C: `image-bound-services` |
|---|---|---|---|
| Có `demo.app` | **Có** | **Có** | **Có**, nếu link thành công |
| Có `demo.spi` | **Có**, do `requires` | **Có** | **Có** |
| Có `demo.provider` | **Không** | **Có**, là root | **Có**, do `--bind-services` |
| `ServiceLoader` tìm implementation | 0 | 1 | 1 |
| Có thể mang thêm JDK service providers | Không tự bind | Không tự bind | **Có thể có nhiều** |
| Kích thước cố định trên mọi máy? | Không | Không | Không |

Muốn kiểm tra module cụ thể mà không phụ thuộc `grep`/`findstr`, chỉ cần xem toàn bộ `--list-modules`:

```bash
./image-no-provider/bin/java --list-modules
./image-explicit-provider/bin/java --list-modules
./image-bound-services/bin/java --list-modules
```

Không có image C thì bỏ qua lệnh cuối. Lệnh `--list-modules` chỉ phản ánh **danh sách các module trong image**, không chứng minh mọi đường runtime/reflective path đều hoạt động.

### Tối thiểu phải kiểm tra những gì?

1. **Có main module và phụ thuộc:** `demo.app`, `demo.spi`, `java.base` hiện diện.
2. **Có provider cần thiết:** `demo.provider` hiện diện đúng trong image B hoặc C, không có trong image A.
3. **Ứng dụng chạy:** đúng thông điệp và số provider.
4. **Đường chức năng không thường xuyên:** test các SPI, JDBC/crypto/charset/locale hoặc plugin khác được ứng dụng dùng.
5. **Lỗi theo thiết kế:** image không có provider phải báo/cho kết quả rõ; không để ứng dụng âm thầm mất chức năng quan trọng.
6. **Đồng bộ với build:** cập nhật image khi nâng JDK hoặc dependency, không để image cũ chạy mã module mới chưa có trong graph.

Nếu framework dùng một provider nhưng `--list-modules` đã thấy provider đó mà `ServiceLoader` vẫn không tìm được, hãy kiểm tra **`uses`/`provides`, module layer, class loader và việc client gọi đúng service type**. Việc tồn tại một module trong image chưa chắc chứng minh mọi service contract đều đăng ký đúng.

## 10. Tối ưu dung lượng không làm mất chức năng

Khi đã chứng minh đúng graph/module/service, mới cân nhắc loại tài nguyên không cần thiết:

```bash
# Cú pháp tương thích jlink JDK 27 hiện hành:
jlink --module-path mods \
      --add-modules demo.app,demo.provider \
      --no-header-files --no-man-pages \
      --strip-debug --compress=zip-6 \
      --launcher app=demo.app/demo.app.Main \
      --output image-optimized
```

PowerShell:

```powershell
jlink --module-path mods --add-modules demo.app,demo.provider --no-header-files --no-man-pages --strip-debug --compress=zip-6 --launcher app=demo.app/demo.app.Main --output image-optimized
```

**Lưu ý phiên bản:** `--compress=zip-6` là cú pháp được mô tả trong **JDK 27**; JDK 25 LTS document vẫn mô tả các mức `0`, `1`, `2` cũ. Để có hướng dẫn dùng chung **JDK 25+**, bạn có thể **bỏ hoàn toàn `--compress`** và chỉ bật compression sau khi kiểm tra `jlink --help` của đúng JDK đang chạy. Không dùng `--compress=2` như một ví dụ “chuẩn hiện hành” cho JDK 27 vì đã được đánh dấu deprecated.

Đánh đổi của từng option:

- `--no-header-files` / `--no-man-pages`: thường an toàn cho runtime triển khai không dùng API headers hoặc tài liệu hệ thống.
- `--strip-debug`: giảm debug information trong image; kiểm tra ảnh hưởng tới stack trace, chẩn đoán hoặc các công cụ cần debug symbols.
- `--compress`: tiết kiệm disk, nhưng có thể tác động CPU khi nạp tài nguyên; đo **cold start và footprint** thay vì chỉ xem kích thước.
- `--include-locales=vi,en`: chỉ có ý nghĩa khi thêm module `jdk.localedata` làm root; cần test định dạng số, ngày, thời gian theo locale thực tế.

Ví dụ chỉ chọn locale:

```bash
jlink --module-path mods \
      --add-modules demo.app,demo.provider,jdk.localedata \
      --include-locales=vi,en \
      --output image-with-locales
```

Thêm module `jdk.localedata` **là một quyết định root module bổ sung**, vì không thể kỳ vọng `java.base` tự kéo mọi dữ liệu locale cần thiết theo `requires`.

**Không so sánh kích thước giữa image A và C như một con số tiết kiệm universal.** Các JDK vendor, OS, CPU, GC/runtime settings, modules và compression quyết định dung lượng. Hãy đo image thực tế trên đúng target.

## 11. Liên hệ với `jpackage` khi triển khai ứng dụng

`jlink` tạo runtime/application image trực tiếp từ graph module. `jpackage` giúp tạo thêm **app image hoặc gói cài đặt** có launcher, cấu trúc file và metadata phù hợp nền tảng. Nó cũng **gọi `jlink`** để sinh runtime nếu chưa cung cấp runtime image.

Một thay đổi hiện hành đáng chú ý: **từ JDK 25**, `jpackage` **không còn tự service-bind** các provider khi tạo runtime image. Với ứng dụng sử dụng SPI, không nên phụ thuộc vào hành vi của `jpackage` ở JDK cũ.

Ví dụ với module của bài:

```bash
jpackage --type app-image --name GreetingApp \
         --module-path mods \
         --module demo.app/demo.app.Main \
         --add-modules demo.provider \
         --dest dist
```

Trên PowerShell:

```powershell
jpackage --type app-image --name GreetingApp --module-path mods --module demo.app/demo.app.Main --add-modules demo.provider --dest dist
```

Chỉ định `--add-modules demo.provider` ở đây giúp `jpackage` biết provider nào cần đưa vào runtime. Nếu muốn service binding rộng, tài liệu Oracle mô tả:

```bash
# Ví dụ minh họa tùy chọn, không mặc định khuyến nghị:
jpackage --type app-image --name GreetingApp \
         --module-path mods \
         --module demo.app/demo.app.Main \
         --jlink-options --bind-services \
         --dest dist
```

**Cân nhắc:** nếu `--jlink-options` được đưa vào `jpackage`, các giá trị tự chọn sẽ thay thế **bộ tùy chọn `jlink` mặc định của `jpackage`** (ví dụ strip debug/header/man pages). Hãy chỉ định đầy đủ các option thực sự cần, và đánh giá rủi ro `jdk.jlink` nếu dùng JDK có runtime-image linking theo JEP 493. Với sản phẩm chỉ cần một provider, cách **thêm root tường minh** dễ kiểm soát hơn.

**Image của `jlink` và gói `jpackage` khác mục đích:** runtime image của `jlink` tự chạy với `bin/java` hoặc launcher được tạo; `jpackage` phục vụ phân phối ứng dụng theo chuẩn OS, có thể tạo gói cài đặt native. Hai công cụ không dịch toàn bộ bytecode thành native machine code theo nghĩa của GraalVM Native Image.

## 12. Các lỗi phổ biến khi chọn module

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `Module demo.app not found` | `demo.app` không nằm trên `--module-path`; đường dẫn sai; biên dịch chưa tạo `module-info.class`. | Kiểm tra `mods/demo.app` và cách gọi `javac --module-source-path`. |
| `Module demo.spi not found, required by demo.app` | Thiếu module dependency trong module path; JAR bị đặt nhầm chỗ. | Bổ sung `demo.spi` vào `mods` hoặc modular JAR tương ứng. |
| `jlink` báo không thể xử lý automatic module | Dependency JAR chưa có descriptor explicit. | Modularize dependency, chọn release hỗ trợ JPMS hoặc đổi chiến lược packaging; không cố ép `jlink` link automatic module. |
| Image chạy nhưng `ServiceLoader` thấy 0 provider | Không thêm provider root, không bind services hoặc provider không được đăng ký. | Kiểm tra `uses`/`provides`, dùng `--suggest-providers`, thêm root provider và test. |
| `--bind-services` làm image rất lớn | Service binding kéo thêm nhiều provider JDK và dependency. | Chỉ thêm những provider thực sự cần vào `--add-modules`. |
| Link lỗi vì `jdk.jlink` với bản JDK không có JMODs | Runtime-image linking theo JEP 493 không hỗ trợ đưa lại `jdk.jlink` vào image sinh ra. | Hạn chế service binding rộng; chọn roots cụ thể. |
| Script báo không tìm thấy `$JAVA_HOME/jmods` | Nhà cung cấp đã phát hành JDK có khả năng link trực tiếp từ runtime image, bỏ thư mục `jmods`. | Kiểm tra `jlink --help`; để `jlink` tự dùng module runtime thay vì ép đường dẫn không tồn tại. |
| `ALL-MODULE-PATH` bị từ chối khi thiếu `--module-path` | JDK 24+ yêu cầu chỉ rõ module path với token này. | Dùng roots tường minh, hoặc chỉ rõ module path nếu thật sự cần ALL-MODULE-PATH. |
| `--compress=2` bị cảnh báo deprecated | JDK 27 chuyển sang `zip-0 ... zip-9`. | Dùng cú pháp mới theo `jlink --help` của JDK hoặc bỏ option để dùng mặc định. |
| Image chạy được trên máy build nhưng không chạy ở OS khác | Image chứa JVM, native libs và launchers cho **platform cụ thể**. | Tạo image cho OS/architecture đích; nếu cross-link cần JMODs của target phù hợp. |
| Update code nhưng quên tạo lại image | Image đã chứa version module cũ; `--module-path` bên ngoài có thể bị system modules trong image che khuất. | Build image mới cùng application release; kiểm thử `bin/java --list-modules` và chức năng. |

### Chẩn đoán bằng lệnh gì?

```bash
java -version
jlink --help
java --module-path mods --describe-module demo.app
java --module-path mods --describe-module demo.provider
jlink --module-path mods --suggest-providers demo.spi.GreetingService

# Sau khi link:
./image-explicit-provider/bin/java --list-modules
./image-explicit-provider/bin/java --module demo.app/demo.app.Main
```

**Lưu ý Windows:** hai lệnh cuối cần dùng `.\image-explicit-provider\bin\java.exe` trong PowerShell. Không nên chạy `java` của hệ thống và tưởng rằng đã kiểm tra runtime tùy biến: phải dùng **đúng executable nằm trong image**.

## 13. Checklist triển khai an toàn và kiểm thử

1. **Ghi nhận baseline:** phiên bản JDK, nhà cung cấp, OS, kiến trúc CPU, danh sách `--add-modules`, `--module-path`, và khả năng `Linking from run-time image enabled/disabled`.
2. **Kiểm tra descriptor:** `requires`, `requires static`, `uses`, `provides`, explicit module và các dependency nằm trên module path.
3. **Chọn root tối thiểu:** main module + những module cần bắt buộc lúc runtime, bao gồm provider và optional dependencies thực sự dùng.
4. **Chọn service binding có chủ đích:** nếu bật `--bind-services`, phải kiểm tra danh sách module được thêm; nếu không bật, kiểm tra trực tiếp các provider đã thêm làm root.
5. **Tạo image mới:** dùng một thư mục `--output` chưa tồn tại; không sửa đè image đang chạy. Thêm `--launcher` nếu cần shortcut khởi động.
6. **Chạy bằng runtime bên trong image:** `image/bin/java --list-modules`, `image/bin/java --module ...` hoặc launcher tạo bởi `jlink`.
7. **Kiểm thử feature:** SPI, reflection, database driver, security provider, locale/charset, network, logging và các nhánh không được gọi trong smoke test đơn giản.
8. **Đo size và startup:** so sánh cùng JDK/bản build và cùng máy; kiểm soát tùy chọn compression. Không đánh đổi chức năng quan trọng lấy một con số MB không được đo.
9. **Quản lý artifact:** đưa image vào pipeline release, gắn digest/version; khi JDK cập nhật bản vá hoặc dependencies đổi, phải **tạo lại và kiểm thử image**. Chính ứng dụng phải chịu trách nhiệm cập nhật custom runtime image.
10. **Đánh giá security/operations:** image tối giản vẫn cần cập nhật bản vá bảo mật của JDK và native libraries; thiếu module công cụ chẩn đoán có thể ảnh hưởng thao tác vận hành, cần có kế hoạch phù hợp.

### Bài tập có đáp án gợi ý

1. **Tại sao image A có `demo.spi` nhưng không có `demo.provider`?** Vì `requires demo.spi` buộc resolve SPI; `uses` không tương đương `requires demo.provider` và `jlink` mặc định không service-bind.
2. **Nếu chỉ muốn đúng một implementation, chọn image B hay C?** Thường chọn **B**, vì chỉ định provider tường minh tránh kéo thêm những module không cần.
3. **Làm sao xác minh `demo.provider` thật sự nằm trong image?** Dùng `image/bin/java --list-modules` rồi chạy `ServiceLoader` path với app.
4. **JDK có thể bỏ thư mục `jmods` từ JDK 24 không?** Có, nếu nhà cung cấp build với khả năng theo **JEP 493**; kiểm tra `jlink --help`, không chỉ suy đoán từ số phiên bản JDK.
5. **`--bind-services` có thay thế `requires` không?** Không; nó bổ sung provider theo service use, còn `requires` quyết định readability/dependency.

## 14. Câu hỏi vận dụng thêm

1. Một ứng dụng cần `java.sql` và một JDBC driver cung cấp `java.sql.Driver`. Hãy xác định module API, provider module và các root nên đưa vào image mà không bật `--bind-services` toàn cục.
2. Có thêm provider `demo.provider.en` và `demo.provider.vi`. Nếu muốn người dùng lựa chọn ngôn ngữ lúc chạy, bạn sẽ thêm root và test `ServiceLoader` như thế nào?
3. Một module thư viện khai báo `requires static com.vendor.feature` và dùng nó khi feature flag bật. Vì sao static analysis có thể không đủ để quyết định image cuối?
4. Nếu `jlink --help` nói `Linking from run-time image enabled` mà `$JAVA_HOME/jmods` không tồn tại, cách nào để link image B?
5. Một bản JDK có runtime-image linking báo lỗi vì `jdk.jlink` khi chạy `--bind-services`. Bạn sẽ chọn lại root/provider modules ra sao?
6. Vì sao `--module-path mods` không đồng nghĩa `--add-modules ALL-MODULE-PATH`? Tại sao không nên dùng `ALL-MODULE-PATH` cho image tối giản?
7. Tại sao một image link cho Linux x64 không thể chạy trực tiếp trên Windows x64, dù tất cả `.class` đều viết bằng Java?
8. Nếu `jpackage` trên JDK 25+ tạo image không có JDBC provider từng tự xuất hiện trên JDK cũ, bạn sẽ kiểm tra và sửa thế nào?
9. Điều gì sẽ xảy ra nếu sửa `demo.provider` sau khi link image B nhưng chỉ thay file trong `mods/`? Giải thích vì sao phải build image mới.
10. Nếu cần tối ưu size trên JDK 27, hãy so sánh image có `--compress=zip-6` và không có compression; những phép đo nào quan trọng ngoài dung lượng?

## 15. Nguồn tham khảo chính thức và tài liệu đối chiếu

- [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): mục tiêu giảm trùng dữ liệu JMOD, điều kiện enable khi build JDK và các hạn chế runtime-image linking.
- [Oracle — `jlink`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): `--module-path`, `--add-modules`, `--bind-services`, `--suggest-providers`, `--launcher`, compression và các tùy chọn hiện hành.
- [Oracle — `jlink`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): cú pháp jlink trên JDK 25 LTS và khác biệt tùy chọn với JDK 27.
- [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/organizing/jlink/): giải thích root modules, service binding mặc định, automatic modules, launchers và image dành cho OS cụ thể.
- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): thay đổi yêu cầu `--module-path` khi dùng `ALL-MODULE-PATH` từ JDK 24.
- [Eclipse Adoptium — JEP 493 enabled in Eclipse Temurin 24](https://adoptium.net/en-GB/news/2025/03/eclipse-temurin-jdk24-JEP493-enabled): ví dụ vendor build không có JMODs, cách kiểm tra capability và giới hạn `jdk.jlink` khi dùng service binding.
- [Oracle — Packaging Overview, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): từ JDK 25, `jpackage` không tự bind services; cách thêm provider và dùng `--jlink-options --bind-services` khi cần.
- [Oracle — `ServiceLoader` API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): nguyên tắc service providers và việc load service trong named modules.
- [Oracle — `jdeps` tool, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): phân tích phụ thuộc module tĩnh, hỗ trợ chọn roots nhưng không thay kiểm thử runtime.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--module`, `--list-modules` và cách khởi động named modules.

**Ghi nhớ:** Để xây runtime image đúng, hãy chọn **root modules** bằng `--add-modules`, để `jlink` kéo theo `requires` dependencies, và chỉ cung cấp **module path** chứa các module observable. Các **service provider** là quyết định riêng: thêm module provider tường minh cho image có kiểm soát, hoặc `--bind-services` sau khi hiểu sự mở rộng graph. **JEP 493** cho phép một số bản JDK 24+ liên kết từ chính runtime image mà không cần thư mục `jmods`, nhưng không thay đổi quy tắc chọn module hay yêu cầu kiểm thử image sau khi liên kết.
