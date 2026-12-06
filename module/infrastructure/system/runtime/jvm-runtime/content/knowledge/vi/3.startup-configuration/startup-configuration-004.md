# Classpath, module path, thư mục làm việc và tìm tài nguyên

## 1. Bốn khái niệm cần phân biệt

Khi khởi động ứng dụng Java, JVM và ứng dụng phải trả lời những câu hỏi khác nhau:

- **Classpath:** JVM tìm các lớp và tài nguyên thuộc classpath ở đâu?
- **Module path:** module system tìm các named module và giải quyết phụ thuộc module như thế nào?
- **Thư mục làm việc (working directory):** tiến trình Java đang chạy với thư mục hiện hành nào để phân giải đường dẫn tương đối?
- **Tìm tài nguyên (resource lookup):** mã Java lấy tệp cấu hình, mẫu, ảnh, schema hoặc dữ liệu đóng gói trong thư mục/JAR/module bằng cách nào?

Các khái niệm này có liên quan nhưng không thay thế nhau. Một JAR có thể nằm trên classpath để JVM nạp lớp, trong khi ứng dụng lại mở một tệp cấu hình theo đường dẫn tương đối từ working directory. Nếu chạy ứng dụng từ IDE, thư mục làm việc có thể là thư mục dự án; khi chạy từ service hoặc container, thư mục đó có thể khác. Vì vậy, ứng dụng có thể tìm thấy class nhưng vẫn báo thiếu file cấu hình.

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Classpath | Tìm class và resource trên classpath | `-cp "app.jar;lib/*"` |
| Module path | Tìm và giải quyết module | `--module-path mods` |
| Working directory | Gốc phân giải đường dẫn tương đối của tiến trình | `Path.of("config/app.properties")` |
| Resource lookup | Tìm resource trong class loader/module | `Main.class.getResourceAsStream("/defaults/app.properties")` |

## 2. Classpath: nơi JVM tìm lớp và resource kiểu classpath

### 2.1. Classpath là gì?

Classpath là danh sách các thư mục, JAR hoặc ZIP mà class loader dùng để tìm lớp và tài nguyên. Mỗi phần tử có thể là:

- Một thư mục chứa cây package đã biên dịch.
- Một JAR chứa class file và resource.
- Một ZIP chứa các mục tương thích với cơ chế tìm kiếm classpath.

Ví dụ cấu trúc ứng dụng:

```text
application/
├── app.jar
├── lib/
│   ├── logging.jar
│   └── database-driver.jar
└── config/
    └── app.properties
```

Nếu lớp main nằm trong `app.jar` và thư viện nằm trong `lib`, có thể chạy bằng classpath.

**Windows (PowerShell hoặc Command Prompt):**

```powershell
java -cp "app.jar;lib/*" com.acme.Main
```

**Linux hoặc macOS:**

```bash
java -cp "app.jar:lib/*" com.acme.Main
```

Dấu phân cách giữa các phần tử classpath phụ thuộc nền tảng:

- Windows dùng dấu chấm phẩy `;`.
- Linux và macOS dùng dấu hai chấm `:`.

Dùng dấu nháy kép để shell không diễn giải các ký tự đặc biệt và để giữ nguyên biểu thức wildcard cho Java launcher. Wildcard `lib/*` bao gồm các tệp JAR trực tiếp trong thư mục `lib`; nó không quét đệ quy các thư mục con. Thứ tự các JAR được mở rộng từ wildcard không được bảo đảm, vì vậy không nên dựa vào thứ tự đó khi có các lớp trùng tên.

### 2.2. Chỉ định classpath

Có thể dùng một trong các dạng:

```bash
java -cp "out:lib/*" com.acme.Main
java --class-path "out:lib/*" com.acme.Main
```

`-cp`, `-classpath` và `--class-path` là các cách viết của cùng một tùy chọn. Đường dẫn tương đối trong classpath được hiểu theo thư mục làm việc của tiến trình lúc khởi chạy.

Nếu không chỉ định classpath, Java launcher có thể dùng biến môi trường `CLASSPATH` nếu biến đó được thiết lập; nếu không, thư mục hiện hành thường là classpath mặc định. Trong triển khai ứng dụng, nên truyền classpath rõ ràng thay vì phụ thuộc vào biến môi trường toàn cục, vì giá trị đó có thể khác nhau giữa máy phát triển và máy chủ.

Khi một tên lớp xuất hiện trong nhiều phần tử classpath, kết quả nạp có thể phụ thuộc vào thứ tự tìm kiếm của class loader. Đây là nguyên nhân phổ biến khiến ứng dụng chạy với một phiên bản thư viện trên máy này nhưng lại nạp phiên bản khác trên máy khác.

### 2.3. Chạy JAR bằng `-jar`

Nếu JAR có manifest khai báo `Main-Class`, có thể chạy:

```bash
java -jar app.jar
```

Khi dùng `-jar`, classpath do các tùy chọn classpath khác cung cấp sẽ bị bỏ qua. Nếu ứng dụng cần các JAR phụ thuộc, có thể khai báo `Class-Path` trong manifest hoặc dùng cách khởi chạy với `-cp` và tên lớp main.

Ví dụ manifest:

```text
Manifest-Version: 1.0
Main-Class: com.acme.Main
Class-Path: lib/logging.jar lib/database-driver.jar
```

Các mục trong manifest `Class-Path` được biểu diễn dưới dạng URL tương đối với vị trí JAR chứa manifest. Khi phát hành ứng dụng, phải bảo đảm các đường dẫn đó trỏ đến đúng tệp ở môi trường đích.

### 2.4. Classpath không phải là thư mục làm việc

Classpath trả lời câu hỏi “JVM tìm lớp/resource ở đâu?”. Nó không thay đổi thư mục làm việc của tiến trình.

Ví dụ:

```powershell
java -cp "D:\apps\acme\app.jar;D:\apps\acme\lib/*" com.acme.Main
```

Lệnh trên chỉ định nơi tìm class và thư viện. Nếu mã Java mở:

```java
Files.readString(Path.of("config/app.properties"));
```

thì đường dẫn tương đối vẫn được phân giải theo working directory, không tự động theo thư mục chứa `app.jar`.

## 3. Module path: nơi tìm named module

### 3.1. Module path khác classpath như thế nào?

Từ Java 9, Java Platform Module System (JPMS) bổ sung module path. Module path chứa các module đã được đóng gói hoặc biên dịch dưới dạng module:

- **Explicit module:** có module descriptor `module-info.class`.
- **Automatic module:** JAR không có descriptor nhưng được đặt trên module path và được module system coi là một module tự động.
- **Exploded module:** thư mục chứa module descriptor và các package đã biên dịch.

Module descriptor khai báo tên module, phụ thuộc và ranh giới truy cập. Ví dụ:

```java
module com.acme.app {
    requires java.sql;
    requires com.acme.data;
}
```

Module `com.acme.app` cần đọc `java.sql` và `com.acme.data`. Module system giải quyết đồ thị phụ thuộc trước khi ứng dụng thực thi.

### 3.2. Ví dụ chạy ứng dụng modular

Giả sử thư mục triển khai có các module:

```text
distribution/
└── mods/
    ├── com.acme.app.jar
    └── com.acme.data.jar
```

Khởi chạy module main:

```bash
java --module-path mods --module com.acme.app/com.acme.app.Main
```

Có thể viết ngắn tùy chọn:

```bash
java -p mods -m com.acme.app/com.acme.app.Main
```

Trong cú pháp `-m module/class`:

- `com.acme.app` là tên module.
- `com.acme.app.Main` là tên lớp main đầy đủ.

Nếu module bắt buộc không có trên module path hoặc tên module sai, quá trình khởi động có thể thất bại với lỗi phân giải module như `FindException` hoặc `ModuleNotFoundException`.

### 3.3. Classpath và module path có thể cùng xuất hiện

Classpath và module path phục vụ hai mô hình tổ chức khác nhau:

| Đặc điểm | Classpath | Module path |
|---|---|---|
| Mô hình | Unnamed module của class loader tương ứng | Named module hoặc automatic module |
| Khai báo phụ thuộc | Không có `requires` trong module descriptor | Có `requires` |
| Công bố package | Theo quy tắc truy cập Java và cơ chế classpath | Dùng `exports` |
| Reflection sâu | Ít bị ranh giới module giới hạn | Có thể cần `opens` |
| Giải quyết phụ thuộc | Tìm lớp qua class loader | Module system giải quyết module graph |

Một unnamed module có thể đọc các named module trong cấu hình phù hợp. Chiều ngược lại không tự động đúng: named module không tự đọc unnamed module trên classpath. Vì vậy, nếu một module khai báo `requires` đến thư viện, thư viện đó phải được cung cấp như module có thể resolve trên module path; chỉ đặt JAR trên classpath không đáp ứng quan hệ đó.

Trong ứng dụng modular, hãy ưu tiên khai báo phụ thuộc tường minh. Cách trộn classpath và module path có thể hữu ích trong giai đoạn chuyển đổi, nhưng cần hiểu module nào đang đọc module nào và lớp nào thuộc unnamed module.

## 4. Working directory và đường dẫn tương đối

### 4.1. Working directory là gì?

Working directory (thư mục làm việc) là thư mục hiện hành của tiến trình. Khi mã Java mở một đường dẫn tương đối như:

```java
Path config = Path.of("config", "app.properties");
```

đường dẫn đó được phân giải từ thư mục làm việc của tiến trình.

Java cung cấp thuộc tính hệ thống:

```java
System.out.println(System.getProperty("user.dir"));
```

Thuộc tính này thường cho biết thư mục làm việc ban đầu khi JVM được khởi chạy. Có thể chuyển đường dẫn tương đối thành đường dẫn tuyệt đối để ghi log:

```java
Path config = Path.of("config", "app.properties");
System.out.println(config.toAbsolutePath().normalize());
```

`normalize()` loại bỏ các thành phần dư thừa như `.` và một số cặp `..`; nó không kiểm tra tệp có tồn tại hay quyền truy cập.

### 4.2. Vì sao chạy từ IDE và terminal có kết quả khác nhau?

IDE thường cho phép cấu hình working directory riêng cho từng Run Configuration. Một cấu hình có thể đặt thư mục làm việc là thư mục gốc dự án. Khi đóng gói ứng dụng và chạy bằng service, Docker hoặc scheduler, working directory có thể là thư mục khác.

Ví dụ:

```text
project/
├── config/
│   └── app.properties
└── build/
    └── app.jar
```

Chạy từ thư mục dự án:

```bash
cd project
java -jar build/app.jar
```

Đường dẫn tương đối `config/app.properties` có thể tìm thấy tệp.

Nhưng nếu service khởi chạy từ `/opt/acme` hoặc một thư mục khác, ứng dụng sẽ tìm `config/app.properties` dưới working directory mới. Tệp cấu hình vẫn nằm trong dự án, nhưng tiến trình không tìm ở vị trí đó.

Không nên giải quyết vấn đề bằng cách giả định thư mục làm việc luôn giống nhau. Hãy quy định rõ vị trí cấu hình hoặc nhận đường dẫn qua tham số, biến môi trường hay system property.

### 4.3. Không dùng `user.dir` để “đổi” working directory

`user.dir` là một system property mô tả thư mục làm việc được thiết lập cho JVM. Gán lại thuộc tính này trong lúc chạy không phải là cách di động để thay đổi thư mục hiện hành thực sự của tiến trình hoặc môi trường của các tiến trình con.

Nếu cần chạy chương trình từ một thư mục khác, hãy đặt working directory ở nơi khởi chạy ứng dụng: terminal, IDE, service manager, container runtime hoặc công cụ điều phối. Nếu cần truy cập một vị trí cụ thể, hãy dùng đường dẫn tuyệt đối được cấu hình.

### 4.4. Dùng `Path` thay vì tự ghép chuỗi đường dẫn

Tránh:

```java
String file = System.getProperty("user.dir") + "\\config\\app.properties";
```

Cách trên tự ghép dấu phân cách của Windows. Dùng API NIO:

```java
import java.nio.file.Path;

Path config = Path.of(
    System.getProperty("user.dir"),
    "config",
    "app.properties"
).toAbsolutePath().normalize();
```

`Path.of` có từ Java 11. Với baseline Java 8, dùng `Paths.get`:

```java
Path config = Paths.get(
    System.getProperty("user.dir"),
    "config",
    "app.properties"
).toAbsolutePath().normalize();
```

Đoạn mã Java 8 này cần `import java.nio.file.Paths;`.

Dù dùng `Path`, vẫn cần xử lý các lỗi như `NoSuchFileException`, `AccessDeniedException` và `IOException`.

## 5. Tìm tài nguyên bằng classpath

### 5.1. Resource là gì?

Resource là dữ liệu ứng dụng cần đọc trong lúc chạy nhưng không phải class file. Ví dụ:

- `app.properties`, `messages.properties`.
- JSON, XML, YAML hoặc schema.
- Ảnh, font, template email và tệp HTML.
- Chứng thư hoặc dữ liệu mặc định được đóng gói cùng thư viện.

Resource có thể được đặt trong thư mục output hoặc đóng gói bên trong JAR. Khi đóng gói, resource được lưu theo đường dẫn bên trong archive. Vì vậy, mã ứng dụng nên dùng API resource thay vì giả định resource là một tệp độc lập trên filesystem.

Ví dụ cấu trúc source thường gặp:

```text
src/
├── main/
│   ├── java/
│   │   └── com/acme/Main.java
│   └── resources/
│       └── defaults/
│           └── app.properties
```

Các build tool Java phổ biến thường sao chép nội dung `src/main/resources` vào thư mục output hoặc JAR, giữ nguyên đường dẫn tương đối. Khi đó resource có tên:

```text
defaults/app.properties
```

### 5.2. Dùng `Class.getResource`

`Class.getResource` nhận tên resource theo hai cách:

- Tên bắt đầu bằng `/` là đường dẫn tuyệt đối từ gốc resource.
- Tên không bắt đầu bằng `/` là đường dẫn tương đối với package của class.

Ví dụ:

```java
package com.acme;

public class Main {
    public static void main(String[] args) {
        // Từ gốc resource:
        URL rootResource =
            Main.class.getResource("/defaults/app.properties");

        // Tương đối với package com.acme:
        URL packageResource =
            Main.class.getResource("messages.properties");

        System.out.println(rootResource);
        System.out.println(packageResource);
    }
}
```

Trong ví dụ đầy đủ, thêm `import java.net.URL;` ở đầu tệp.

Nếu resource nằm trong `com/acme/messages.properties`, tên tương đối `messages.properties` có thể tìm thấy nó. Nếu resource nằm ở gốc classpath, dùng `/defaults/app.properties`.

Có thể mở trực tiếp stream:

```java
try (InputStream input =
         Main.class.getResourceAsStream("/defaults/app.properties")) {
    if (input == null) {
        throw new IllegalStateException(
            "Missing resource: defaults/app.properties"
        );
    }

    // Đọc nội dung từ input.
}
```

`getResourceAsStream` trả về `null` nếu không tìm thấy resource. Luôn kiểm tra kết quả trước khi đọc và đóng stream bằng try-with-resources.

### 5.3. Dùng `ClassLoader.getResource`

`ClassLoader.getResource` tìm từ gốc resource và tên truyền vào không có dấu `/` ở đầu:

```java
ClassLoader loader = Main.class.getClassLoader();

URL url = loader.getResource("defaults/app.properties");
if (url == null) {
    throw new IllegalStateException("Resource not found");
}

System.out.println(url);
```

Hai cách gọi thường gặp:

| API | Tên resource | Cách hiểu |
|---|---|---|
| `Main.class.getResource("/defaults/app.properties")` | Có `/` đầu | Từ gốc resource |
| `Main.class.getResource("messages.properties")` | Không có `/` đầu | Tương đối package của `Main` |
| `loader.getResource("defaults/app.properties")` | Không có `/` đầu | Từ gốc resource của class loader |

Không nên chuyển URL resource thành `File` bằng cách lấy `url.getFile()`. Khi resource nằm trong JAR, URL có thể có dạng `jar:file:...!/defaults/app.properties`, không phải đường dẫn tệp thông thường. Hãy đọc qua `InputStream`. Nếu cần xử lý nội dung archive, dùng API phù hợp như `JarFile` hoặc `FileSystem` của NIO với quy trình quản lý vòng đời rõ ràng.

### 5.4. Đọc Properties với charset rõ ràng

Ví dụ đọc resource properties theo UTF-8:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties defaults = new Properties();

try (InputStream input =
         Main.class.getResourceAsStream("/defaults/app.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing default properties");
    }

    try (InputStreamReader reader =
             new InputStreamReader(input, StandardCharsets.UTF_8)) {
        defaults.load(reader);
    }
}
```

Dùng `InputStreamReader` với charset tường minh giúp tránh phụ thuộc vào encoding mặc định. Cần phân biệt cách đọc bằng `Properties.load(InputStream)` với `Properties.load(Reader)`: dạng nhận `InputStream` sử dụng quy tắc ISO-8859-1 truyền thống, còn dạng nhận `Reader` dùng charset đã chọn khi tạo reader.

### 5.5. Liệt kê nhiều resource trùng tên

Nếu nhiều JAR cùng chứa một resource, `getResource` trả về một kết quả theo thứ tự tìm kiếm của class loader. Để chẩn đoán hoặc xử lý trường hợp cần tất cả provider/resource, dùng `getResources`:

```java
import java.net.URL;
import java.util.Enumeration;

Enumeration<URL> resources =
    Main.class.getClassLoader().getResources(
        "META-INF/services/com.acme.spi.Plugin"
    );

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

Nếu resource trùng tên, không nên dựa vào kết quả đầu tiên trừ khi thứ tự đó được quy định và kiểm soát trong cách đóng gói. Với SPI, ưu tiên `ServiceLoader` thay vì tự đọc file dịch vụ nếu có thể.

## 6. Resource trong JAR và named module

### 6.1. Resource trong JAR

Khi resource được đóng gói trong JAR, nó nằm ở một đường dẫn bên trong archive:

```text
app.jar
├── com/acme/Main.class
└── defaults/app.properties
```

Có thể kiểm tra nội dung JAR:

```bash
jar tf app.jar
```

Hoặc dùng:

```bash
jar --list --file app.jar
```

Nếu resource không có trong kết quả, vấn đề nằm ở bước đóng gói/build chứ không phải working directory. Nếu resource có trong JAR nhưng ứng dụng không tìm thấy, kiểm tra tên đường dẫn, cách gọi API, class loader và module encapsulation.

### 6.2. Resource trong named module

Một module có thể chứa class và resource:

```text
src/
└── com.acme.app/
    ├── module-info.java
    └── com/
        └── acme/
            └── app/
                ├── Main.java
                └── messages.properties
```

Resource trong package của named module chịu quy tắc đóng gói của module. Package không được mở có thể khiến mã ở module khác không truy cập được resource bằng các API class loader thông thường. Đây là một khác biệt quan trọng khi chuyển thư viện từ classpath sang module path: resource trước đây đọc được có thể trở nên không truy cập được do package encapsulation.

Nếu framework bên ngoài cần đọc resource hoặc dùng reflection sâu trong package, module có thể cần mở package có chủ đích:

```java
module com.acme.app {
    opens com.acme.app to com.acme.framework;
}
```

`opens` cấp quyền truy cập phản chiếu sâu cho module được chỉ định và cho phép truy cập resource trong package theo quy tắc module. Chỉ mở package thật sự cần thiết. `exports` chủ yếu công bố API public cho module khác; nó không thay thế `opens` khi framework cần reflection sâu hoặc resource bị đóng gói.

Nếu resource chỉ phục vụ implementation bên trong module, nên truy cập từ code của module sở hữu nó và giữ package nội bộ. Nếu resource là dữ liệu mà module khác cần sử dụng, hãy thiết kế API rõ ràng hoặc mở package có giới hạn thay vì mở toàn bộ module một cách tùy tiện.

### 6.3. Resource mặc định và cấu hình bên ngoài

Cần phân biệt hai loại dữ liệu:

- **Resource mặc định đóng gói:** dữ liệu chỉ đọc đi kèm ứng dụng, ví dụ template, schema hoặc cấu hình mặc định.
- **Cấu hình triển khai bên ngoài:** dữ liệu thay đổi theo môi trường, ví dụ thông tin kết nối, đường dẫn log, endpoint hoặc giới hạn tài nguyên.

Resource trong JAR/module thường không phải vị trí thích hợp để ghi đè hoặc lưu dữ liệu vận hành. Nếu ứng dụng cần đọc cấu hình theo môi trường, hãy nhận đường dẫn từ tham số, system property hoặc biến môi trường, rồi mở bằng `Files`.

Ví dụ:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public final class AppConfig {
    public static Properties load() throws Exception {
        String configuredPath = System.getProperty(
            "app.config",
            System.getenv().getOrDefault(
                "APP_CONFIG",
                "config/app.properties"
            )
        );

        Path path = Path.of(configuredPath)
            .toAbsolutePath()
            .normalize();

        if (!Files.isRegularFile(path) || !Files.isReadable(path)) {
            throw new IllegalStateException(
                "Configuration file is not readable: " + path
            );
        }

        Properties properties = new Properties();
        try (InputStream input = Files.newInputStream(path);
             InputStreamReader reader =
                 new InputStreamReader(input, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }

        return properties;
    }
}
```

Khởi chạy với system property:

```bash
java -Dapp.config=/etc/acme/app.properties -cp "app.jar:lib/*" com.acme.Main
```

Trong ví dụ này, system property `app.config` được ưu tiên; nếu không có, ứng dụng dùng biến môi trường `APP_CONFIG`; cuối cùng mới dùng đường dẫn mặc định tương đối với working directory. Đây là chính sách do ứng dụng định nghĩa, không phải thứ tự ưu tiên tự động của JVM.

Resource mặc định vẫn có thể dùng làm fallback nếu không có cấu hình ngoài. Khi đó cần quy định rõ cách hợp nhất giá trị và không ghi dữ liệu nhạy cảm vào resource được đóng gói trong artifact.

## 7. Context ClassLoader và thư viện/framework

### 7.1. Vì sao có nhiều class loader?

JVM có thể dùng nhiều class loader. Một số loader phổ biến trong môi trường Java hiện đại gồm:

- Bootstrap class loader: nạp các lớp nền tảng cốt lõi.
- Platform class loader: nạp các lớp nền tảng/module được giao cho loader này.
- Application class loader: thường nạp classpath của ứng dụng.

Ứng dụng server, plugin framework hoặc môi trường container có thể tạo class loader riêng. Vì vậy, resource được tìm thấy bởi class loader của một class không nhất thiết giống resource được tìm thấy bởi class loader khác.

Có thể quan sát loader của class:

```java
System.out.println(Main.class.getClassLoader());
System.out.println(Thread.currentThread().getContextClassLoader());
```

Class thuộc bootstrap loader có thể trả về `null` khi gọi `getClassLoader()`, vì bootstrap loader được biểu diễn đặc biệt.

### 7.2. Thread Context ClassLoader

Một số framework và SPI cần nạp implementation mà không biết trước class loader của class gọi. Chúng có thể dùng **Thread Context ClassLoader (TCCL)**:

```java
ClassLoader contextLoader =
    Thread.currentThread().getContextClassLoader();

if (contextLoader != null) {
    URL resource = contextLoader.getResource("plugin/defaults.properties");
    System.out.println(resource);
}
```

Thêm `import java.net.URL;` nếu dùng riêng đoạn mã này.

TCCL thường được thiết lập bởi container hoặc framework khi tạo thread. Nó hữu ích cho plugin và thư viện cần nhìn thấy class/resource của ứng dụng gọi. Tuy nhiên, không nên giả định TCCL luôn khác null hoặc luôn là application class loader. Khi cần dùng, hãy kiểm tra null và hiểu ai chịu trách nhiệm thiết lập nó.

Với Java SPI, nên dùng:

```java
ServiceLoader<Plugin> plugins = ServiceLoader.load(Plugin.class);
```

Cơ chế này tích hợp với cấu hình service trên classpath và module system. Trên classpath, provider truyền thống có thể được khai báo trong `META-INF/services`; trong named module, provider được khai báo bằng directive `provides ... with ...` và module tiêu thụ khai báo `uses`.

## 8. Đặt tài nguyên ở đâu?

Chọn vị trí theo mục đích sử dụng:

| Loại dữ liệu | Vị trí phù hợp | Cách truy cập |
|---|---|---|
| Cấu hình mặc định chỉ đọc | Resource trong JAR/module | `Class.getResourceAsStream` |
| Cấu hình theo môi trường | File ngoài artifact hoặc secret/config store | `Files.newInputStream` |
| Dữ liệu người dùng có thể thay đổi | Thư mục dữ liệu được cấu hình | `Path`, `Files` |
| Template/schema dùng chung trong thư viện | Resource thuộc package của thư viện | `SomeLibrary.class.getResourceAsStream` |
| Plugin/service provider | Cấu hình SPI hoặc module descriptor | `ServiceLoader` |
| Tệp log hoặc file xuất ra | Thư mục ghi được do triển khai cấp | Logging framework hoặc `Files` |

Không nên đặt file cần ghi vào bên trong JAR. JAR là artifact triển khai, thường được phân phối ở vị trí chỉ đọc hoặc được thay thế nguyên gói khi nâng cấp. Dữ liệu vận hành cần có vòng đời, quyền và backup độc lập.

Cũng không nên đặt mật khẩu hoặc secret trong resource mặc định, vì mọi người có quyền đọc artifact có thể trích xuất nội dung đó.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` | Mã gọi `Class.forName` hoặc loader yêu cầu một class không tìm thấy | Kiểm tra classpath/module path, tên class và loader đang dùng |
| `NoClassDefFoundError` | Class cần liên kết không có hoặc khởi tạo class thất bại trước đó | Đọc đầy đủ stack trace, kiểm tra dependency và lỗi khởi tạo ban đầu |
| `FindException` / `ModuleNotFoundException` | Module không có hoặc module graph không resolve được | Kiểm tra `--module-path`, tên module, `requires` |
| `getResource(...) == null` | Resource không được đóng gói, sai tên hoặc không truy cập được qua module boundary | Kiểm tra nội dung JAR, đường dẫn resource, API lookup và `opens` |
| `NoSuchFileException` | Đường dẫn filesystem tương đối được tính từ working directory khác dự kiến | In `user.dir` và đường dẫn tuyệt đối |
| `AccessDeniedException` | Người dùng chạy tiến trình không có quyền đọc/ghi | Kiểm tra owner, permission, mount và policy của service/container |
| IDE chạy được, JAR chạy lỗi | IDE thêm resource/classpath hoặc đặt working directory khác | Kiểm tra artifact, lệnh chạy thực tế, Run Configuration |
| Resource tìm thấy nhưng đọc sai ký tự | Charset không thống nhất | Chỉ định UTF-8 hoặc charset theo đặc tả dữ liệu |
| Chạy classpath được, module path lỗi | Package/resource bị encapsulate hoặc phụ thuộc chưa khai báo | Kiểm tra descriptor, `requires`, `exports`, `opens` |

### 9.1. In thông tin chẩn đoán ngay khi khởi động

Có thể thêm log tạm thời hoặc diagnostic mode:

```java
import java.net.URL;

public class StartupDiagnostics {
    public static void print() {
        System.out.println("user.dir = " +
            System.getProperty("user.dir"));
        System.out.println("java.version = " +
            System.getProperty("java.version"));
        System.out.println("java.class.path = " +
            System.getProperty("java.class.path"));
        System.out.println("jdk.module.path = " +
            System.getProperty("jdk.module.path"));
        System.out.println("Main loader = " +
            Main.class.getClassLoader());
        System.out.println("TCCL = " +
            Thread.currentThread().getContextClassLoader());

        URL resource =
            Main.class.getResource("/defaults/app.properties");
        System.out.println("Default resource = " + resource);
    }
}
```

Các thuộc tính chỉ phản ánh một phần cấu hình. Ví dụ, `java.class.path` không liệt kê toàn bộ module path. Với ứng dụng modular, cần xem thêm module resolution và descriptor.

### 9.2. Các lệnh hữu ích

Xem thông tin runtime và system properties:

```bash
java -version
java -XshowSettings:properties -version
```

Xem các module được resolve:

```bash
java --show-module-resolution --module-path mods \
  --module com.acme.app/com.acme.app.Main
```

Xem descriptor của JAR:

```bash
jar --describe-module --file app.jar
```

Liệt kê resource và class bên trong JAR:

```bash
jar tf app.jar
```

Khi so sánh môi trường, hãy ghi lại lệnh khởi chạy đầy đủ, working directory, biến môi trường liên quan, phiên bản Java, classpath, module path và nội dung artifact thực tế.

## 10. Quy trình thực hành từ source đến lúc khởi chạy

Giả sử ứng dụng có một resource mặc định và một cấu hình triển khai bên ngoài:

```text
project/
├── src/
│   └── com/acme/
│       └── Main.java
├── resources/
│   └── defaults/
│       └── app.properties
├── config/
│   └── app.properties
└── lib/
    └── helper.jar
```

Một quy trình triển khai rõ ràng:

1. **Biên dịch:** đưa class vào thư mục output.
2. **Đóng gói:** đưa resource mặc định vào JAR theo đường dẫn `defaults/app.properties`.
3. **Chuẩn bị cấu hình ngoài:** tạo file cấu hình theo môi trường ở một vị trí do hệ thống triển khai quản lý.
4. **Chọn cách khởi chạy:** truyền classpath hoặc module path đúng với cách đóng gói.
5. **Truyền cấu hình:** dùng system property hoặc biến môi trường để chỉ định file cấu hình.
6. **Ghi nhận working directory:** in `user.dir` và đường dẫn cấu hình tuyệt đối khi chẩn đoán.
7. **Kiểm tra resource:** dùng `getResourceAsStream` để đọc resource mặc định; không chuyển URL JAR thành File.
8. **Kiểm tra artifact:** dùng `jar tf` để xác minh resource thực sự có trong JAR.

Ví dụ khởi chạy classpath trên Windows:

```powershell
java -Dapp.config="D:\apps\acme\config\app.properties" `
  -cp "D:\apps\acme\app.jar;D:\apps\acme\lib/*" `
  com.acme.Main
```

Trên Linux:

```bash
java -Dapp.config=/etc/acme/app.properties \
  -cp "/opt/acme/app.jar:/opt/acme/lib/*" \
  com.acme.Main
```

Trong triển khai thực tế, đường dẫn phải khớp với vị trí file đã mount hoặc cài đặt. Nếu chạy trong container, cần kiểm tra cả đường dẫn bên trong container và quyền của user chạy ứng dụng.

## 11. Checklist khi cấu hình khởi động

Trước khi kết luận một resource hoặc class “bị mất”, hãy trả lời các câu hỏi:

- Lệnh khởi chạy dùng `-cp`, `-jar` hay `--module-path`?
- Classpath có bao gồm thư mục/JAR chứa class hoặc resource không?
- Module cần thiết có trên module path và có được resolve không?
- Nếu dùng `-jar`, manifest có khai báo `Main-Class` và dependency cần thiết không?
- Working directory thực tế là gì? Đường dẫn tương đối sau khi chuyển thành tuyệt đối trỏ đến đâu?
- Resource có thực sự nằm trong output/JAR/module không?
- Đang gọi `Class.getResource` hay `ClassLoader.getResource`; tên resource có dấu `/` đúng quy tắc không?
- Resource có nằm trong package của named module chưa mở cho module gọi không?
- Có nhiều JAR chứa cùng class/resource khiến thứ tự tìm kiếm ảnh hưởng kết quả không?
- File cấu hình là resource mặc định hay file bên ngoài? Có quyền đọc không?
- Charset có được chỉ định rõ không?
- IDE, service, scheduler hoặc container có dùng cùng lệnh và working directory không?

## 12. Ghi nhớ

Classpath và module path xác định nơi JVM tìm lớp và các thành phần được đóng gói. Working directory quyết định cách phân giải đường dẫn filesystem tương đối. Resource lookup dùng API của class hoặc class loader để đọc dữ liệu đóng gói trong thư mục, JAR hoặc module. File cấu hình triển khai và dữ liệu cần ghi thường nên nằm ngoài artifact và được chỉ định bằng cấu hình rõ ràng.

Khi ứng dụng chạy được trong IDE nhưng thất bại sau khi đóng gói, hãy kiểm tra ba thứ độc lập: class/module có được nạp từ đúng vị trí không, tiến trình có đang chạy từ đúng working directory không, và resource có được đóng gói cũng như truy cập đúng cách không. Việc ghi log đường dẫn tuyệt đối, loader, module resolution và kiểm tra nội dung JAR thường giúp xác định nguyên nhân nhanh hơn.
