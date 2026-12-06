# Chạy lớp chính, JAR thực thi, module và tệp mã nguồn

## Mục tiêu bài học

Sau khi có bytecode, bạn cần chọn đúng cách gọi Java launcher để khởi động chương trình. Một ứng dụng có thể được chạy bằng tên lớp chính trên classpath, bằng JAR có khai báo điểm vào, bằng module trên module path hoặc trực tiếp từ file `.java` trên các JDK hỗ trợ source-file mode. Mỗi cách chạy có quy tắc tìm lớp, giải quyết phụ thuộc và truyền tham số riêng.

Bài học này tập trung vào cách khởi chạy ứng dụng Java trong thực tế. Sau khi hoàn thành, bạn có thể:

- Chạy lớp chính bằng `java` và cấu hình classpath.
- Đóng gói, kiểm tra và chạy executable JAR.
- Phân biệt classpath với module path và chạy một module có tên.
- Chạy trực tiếp file nguồn bằng source-file mode, đồng thời nhận biết giới hạn theo phiên bản JDK.
- Đặt tùy chọn JVM và tham số ứng dụng đúng vị trí, từ đó chẩn đoán các lỗi khởi chạy thường gặp.

## 1. Java launcher chọn cách chạy như thế nào?

Lệnh `java` là launcher của runtime. Nó nhận tùy chọn cho JVM, xác định mục tiêu khởi chạy, tạo môi trường chạy và gọi điểm vào của chương trình. Tùy cú pháp, mục tiêu có thể là tên lớp, file JAR, module hoặc file nguồn.

```mermaid
flowchart TD
    A["Lệnh java"] --> B{"Loại mục tiêu?"}
    B -->|"Tên lớp"| C["Tìm lớp trên classpath"]
    B -->|"-jar app.jar"| D["Đọc manifest và Main-Class"]
    B -->|"-m module[/Main]"| E["Tìm module trên module path"]
    B -->|"File .java"| F["Source-file mode: biên dịch và chạy"]
    C --> G["Nạp lớp và gọi main"]
    D --> G
    E --> G
    F --> G
    G --> H["Ứng dụng chạy trong JVM"]
```

Các dạng lệnh phổ biến:

| Cách chạy | Ví dụ | Mục tiêu được chỉ định |
|---|---|---|
| Lớp chính | `java -cp out com.example.Main` | Tên lớp đầy đủ, tìm trên classpath |
| JAR thực thi | `java -jar app.jar` | File JAR có manifest khai báo `Main-Class` |
| Module | `java --module-path mods -m com.example.app` | Module có tên trên module path |
| File nguồn | `java src/com/example/Main.java` | File nguồn `.java`, được launcher biên dịch theo source-file mode |

Trong các ví dụ, `java` và `javac` phải đến từ JDK/runtime tương thích. Hãy kiểm tra môi trường trước khi điều tra lỗi:

```bash
java -version
javac -version
```

Nếu hai lệnh trỏ đến các bản JDK khác nhau, bạn có thể biên dịch bằng phiên bản mới nhưng lại chạy bằng runtime cũ, dẫn đến `UnsupportedClassVersionError`.

## 2. Chạy lớp chính trên classpath

### 2.1. Điểm vào của chương trình

Với kiểu ứng dụng Java truyền thống, launcher gọi phương thức `main` tĩnh, công khai, trả về `void` và nhận một mảng `String`:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Java");
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d] = %s%n", i, args[i]);
        }
    }
}
```

Tên lớp đầy đủ là `com.example.Main`, bao gồm package. Tên này phân biệt chữ hoa và chữ thường. Nếu lớp nằm trong package `com.example`, lệnh chạy phải dùng tên đầy đủ, không phải chỉ `Main`.

Các phiên bản Java mới đã mở rộng những dạng main method có thể dùng cho chương trình đơn giản. Tuy nhiên, `public static void main(String[] args)` vẫn là dạng tương thích rộng và là lựa chọn rõ ràng trong ví dụ ứng dụng truyền thống của bài học.

### 2.2. Biên dịch và chạy

Với cấu trúc dự án:

```text
project/
  src/
    com/example/Main.java
```

Biên dịch:

```bash
javac -d out src/com/example/Main.java
```

Sau lệnh này, class file nằm tại `out/com/example/Main.class`. Chạy lớp chính:

```bash
java -cp out com.example.Main
```

Truyền tham số cho ứng dụng:

```bash
java -cp out com.example.Main dev --port 8080
```

Trong phương thức `main`, mảng `args` nhận ba phần tử: `dev`, `--port` và `8080`. Tên lớp chính và các tùy chọn launcher đã được xử lý trước khi gọi `main`; các phần tử đứng sau tên lớp được chuyển cho ứng dụng.

### 2.3. Classpath là nơi tìm lớp và tài nguyên

Classpath cho class loader biết các thư mục và JAR cần tìm lớp ứng dụng. Có thể cấu hình bằng `-cp`, `-classpath` hoặc `--class-path`:

```bash
java --class-path out com.example.Main
```

Nếu ứng dụng phụ thuộc vào thư viện trong thư mục `lib`, có thể thêm các JAR vào classpath. Ký tự phân cách phần tử classpath phụ thuộc hệ điều hành:

| Hệ điều hành | Dấu phân cách | Ví dụ |
|---|---|---|
| Windows | Dấu chấm phẩy `;` | `out;lib/*` |
| Linux / macOS | Dấu hai chấm `:` | `out:lib/*` |

Ví dụ trên Windows:

```powershell
java -cp "out;lib/*" com.example.Main
```

Ví dụ trên Linux hoặc macOS:

```bash
java -cp 'out:lib/*' com.example.Main
```

Wildcard `lib/*` cho phép launcher đưa các JAR trong thư mục `lib` vào classpath. Nó không có nghĩa mọi thư mục con đều tự động được tìm kiếm. Nếu có lớp trong một thư mục riêng, hãy thêm chính thư mục gốc chứa cấu trúc package vào classpath.

Classpath thường được dùng cho mã ứng dụng và thư viện trên classpath. Các lớp đó thuộc unnamed module của loader tương ứng trong môi trường module system. Classpath không cung cấp các ràng buộc module có tên như `requires`, `exports` và `opens`.

### 2.4. Tùy chọn JVM và tham số ứng dụng

Tùy chọn JVM phải đặt trước mục tiêu khởi chạy. Tham số ứng dụng đặt sau tên lớp:

```bash
java -Xms256m -Xmx1g -Dapp.env=prod -cp out com.example.Main --port 8080
```

Trong lệnh này:

- `-Xms256m` đặt heap ban đầu theo cấu hình JVM.
- `-Xmx1g` đặt giới hạn tối đa Java heap.
- `-Dapp.env=prod` tạo system property có tên `app.env` và giá trị `prod`.
- `-cp out` cấu hình classpath.
- `com.example.Main` là lớp chính.
- `--port 8080` là tham số ứng dụng và xuất hiện trong `args`.

Có thể đọc system property trong Java bằng `System.getProperty("app.env")`. Biến môi trường của hệ điều hành được đọc bằng `System.getenv("NAME")`; đây là hai cơ chế khác nhau. Tùy chọn `-D` không tự tạo biến môi trường.

## 3. Đóng gói và chạy executable JAR

### 3.1. Vì sao cần JAR thực thi?

JAR (Java Archive) là gói ZIP có cấu trúc dành cho lớp Java, tài nguyên và metadata. Thay vì yêu cầu người chạy nhớ tên lớp chính và classpath của thư mục biên dịch, một executable JAR khai báo điểm vào trong manifest. Người dùng có thể chạy bằng một lệnh ngắn:

```bash
java -jar app.jar
```

JAR giúp phân phối ứng dụng thuận tiện, nhưng bản thân định dạng JAR không tự động đóng gói mọi thư viện phụ thuộc. Cần chọn chiến lược phân phối dependency phù hợp.

### 3.2. Tạo JAR có Main-Class

Giả sử mã nguồn ở `src/com/example/Main.java`. Biên dịch:

```bash
javac -d out src/com/example/Main.java
```

Tạo executable JAR bằng `jar` của JDK:

```bash
jar --create --file app.jar --main-class com.example.Main -C out .
```

Các thành phần của lệnh:

- `--create`: tạo archive mới.
- `--file app.jar`: đặt tên file JAR đầu ra.
- `--main-class com.example.Main`: ghi tên lớp chính vào manifest.
- `-C out .`: chuyển thư mục làm việc sang `out` rồi thêm nội dung bên trong vào JAR, giữ cấu trúc package.

Kiểm tra nội dung JAR:

```bash
jar --list --file app.jar
```

Kiểm tra manifest:

```bash
jar --extract --file app.jar META-INF/MANIFEST.MF
```

Manifest sẽ có các thuộc tính quan trọng như:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
```

Giá trị `Main-Class` phải là tên lớp đầy đủ, không có phần mở rộng `.class`. Tên lớp cần trỏ đến một lớp có điểm vào hợp lệ cho phiên bản Java dùng để chạy.

Chạy:

```bash
java -jar app.jar
```

Tham số ứng dụng đặt sau tên JAR:

```bash
java -jar app.jar --port 8080
```

Các phần tử sau `app.jar` được chuyển vào `main(String[] args)` của lớp chính.

### 3.3. Xử lý thư viện phụ thuộc

Giả sử ứng dụng cần `lib/example-library.jar`. Có một số chiến lược phổ biến:

1. **Phát hành thư mục kèm thư viện:** đặt JAR ứng dụng và các JAR phụ thuộc cạnh nhau, rồi cung cấp classpath rõ ràng khi chạy.
2. **Khai báo `Class-Path` trong manifest:** liệt kê URL tương đối đến các JAR phụ thuộc để launcher tìm chúng khi chạy executable JAR.
3. **Tạo fat JAR hoặc uber JAR:** đóng gói lớp ứng dụng và nội dung thư viện vào một archive, xử lý cẩn thận tài nguyên trùng tên, service descriptor và chữ ký JAR.
4. **Dùng công cụ build hoặc đóng gói ứng dụng:** để quản lý dependency, phiên bản và layout phát hành một cách lặp lại được.

Ví dụ manifest có thể khai báo:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/example-library.jar lib/another-library.jar
```

Các đường dẫn trong thuộc tính `Class-Path` là URL được phân giải tương đối với vị trí JAR chứa manifest. Chúng phải trỏ đến tài nguyên có thể truy cập được khi chạy. Thuộc tính này không phải là cách khai báo đường dẫn tuyệt đối tùy ý cho mọi môi trường.

Một điểm dễ nhầm: khi dùng `java -jar app.jar`, JAR được chỉ định là nguồn lớp ứng dụng chính. Cấu hình classpath bên ngoài như `-cp` không được dùng để bổ sung lớp ứng dụng cho chế độ này; hãy khai báo dependency theo manifest hoặc đóng gói/phát hành chúng theo chiến lược phù hợp. Đừng dựa vào `-cp` để sửa lỗi thiếu thư viện khi vẫn chạy với `-jar`.

### 3.4. Kiểm tra JAR trước khi phát hành

Trước khi chuyển JAR cho người khác, hãy xác minh:

- Có lớp chính và manifest khai báo `Main-Class` chính xác.
- Cấu trúc package trong archive đúng với tên lớp.
- Tất cả dependency cần thiết đều được đóng gói hoặc có đường dẫn phân phối hợp lệ.
- Tài nguyên cấu hình, file mẫu và service descriptor có mặt.
- Phiên bản class file phù hợp với runtime mục tiêu.
- Chạy thử JAR trong môi trường sạch, không dựa vào classpath IDE hoặc thư mục build cục bộ.

## 4. Chạy ứng dụng theo module

### 4.1. Module system giải quyết vấn đề gì?

Từ Java 9, Java Platform Module System (JPMS) cho phép ứng dụng chia thành các module có tên. Một module có thể khai báo module phụ thuộc, package được phép export và package mở cho truy cập phản chiếu. Module system bổ sung lớp kiểm soát cấu trúc và truy cập trên class loader.

Ví dụ, một module ứng dụng có thể có cấu trúc:

```text
src/
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

Nội dung `module-info.java`:

```java
module com.example.app {
    requires java.logging;
    exports com.example.app;
}
```

`requires java.logging` khai báo module phụ thuộc vào module `java.logging`. `exports com.example.app` cho phép các module khác truy cập các kiểu public trong package đó theo quy tắc module. Nếu package chỉ dùng nội bộ, không cần export.

Lớp chính:

```java
package com.example.app;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName())
                .info("Application module started");
    }
}
```

### 4.2. Biên dịch module

Với JDK hiện đại, có thể biên dịch module bằng `javac`:

```bash
javac -d mods/com.example.app \
    src/com.example.app/module-info.java \
    src/com.example.app/com/example/app/Main.java
```

Thư mục `mods` là module path đầu ra. Sau biên dịch, cấu trúc cơ bản là:

```text
mods/
  com.example.app/
    module-info.class
    com/example/app/Main.class
```

Trên Windows PowerShell, có thể viết lệnh trên một dòng hoặc dùng ký tự nối dòng của PowerShell thay cho dấu `\` của shell kiểu Unix.

### 4.3. Chạy module có tên

Chạy module bằng `--module-path` (viết tắt `-p`) và `--module` (viết tắt `-m`). Với module vừa biên dịch ở phần trên, chỉ rõ lớp chính trong cú pháp module/lớp:

```bash
java -p mods -m com.example.app/com.example.app.Main
```

Phần trước dấu `/` là tên module; phần sau là tên lớp chính đầy đủ. Khi chỉ rõ lớp chính, launcher dùng lớp đó làm điểm vào cho module.

Nếu muốn chạy chỉ bằng tên module, module cần có metadata `ModuleMainClass`. Khi đóng gói modular JAR, có thể đặt metadata này bằng `jar --main-class`:

```bash
jar --create --file app.jar --main-class com.example.app.Main \
    -C mods/com.example.app .
java --module-path app.jar --module com.example.app
```

Với module dạng thư mục đã biên dịch ở trên, chưa có metadata main class, nên hãy dùng cú pháp chỉ rõ lớp chính.

Có thể truyền tham số ứng dụng sau module mục tiêu:

```bash
java -p mods -m com.example.app/com.example.app.Main --mode batch
```

### 4.4. Classpath và module path khác nhau thế nào?

| Khía cạnh | Classpath | Module path |
|---|---|---|
| Đơn vị tìm kiếm | Thư mục và JAR trên classpath | Module có tên, thường là exploded module hoặc modular JAR |
| Tên module | Các lớp thường thuộc unnamed module | Module có tên và module descriptor |
| Khai báo phụ thuộc | Thường dựa vào việc đặt thư viện trên classpath | `requires` trong `module-info.java` |
| Quyền truy cập package | Quy tắc truy cập Java truyền thống và loader | Có thêm `exports`, `opens` và readability của module |
| Cách chạy | `java -cp ... package.Main` | `java -p ... -m module[/Main]` |

Một ứng dụng có thể kết hợp module path và classpath. Các module có tên có thể phụ thuộc vào những thư viện trên classpath thông qua unnamed module trong các điều kiện phù hợp, nhưng thiết kế module rõ ràng thường giúp quản lý phụ thuộc dễ hiểu hơn. Không nên mặc định rằng mọi JAR trên classpath đều tự trở thành module có tên.

### 4.5. Modular JAR và automatic module

Một modular JAR chứa `module-info.class` ở vị trí gốc archive. Có thể kiểm tra metadata module bằng:

```bash
jar --describe-module --file app.jar
```

Một JAR không có module descriptor khi được đặt trên module path có thể được xử lý như **automatic module**. Tên module tự động thường được suy ra từ metadata hoặc tên file JAR. Đây là cơ chế hỗ trợ chuyển tiếp cho thư viện cũ; tên suy ra có thể không ổn định nếu tên file thay đổi. Với module ứng dụng cần giao diện rõ ràng, nên khai báo `module-info.java` tường minh.

## 5. Chạy trực tiếp từ file nguồn

### 5.1. Source-file mode

Từ JDK 11, Java launcher hỗ trợ chạy trực tiếp một file nguồn bằng source-file mode. Với file `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from source-file mode");
    }
}
```

Chạy:

```bash
java Hello.java
```

Launcher biên dịch file nguồn rồi chạy chương trình. Cách này thuận tiện cho ví dụ nhỏ, script kỹ thuật hoặc thử nghiệm API mà không cần gọi `javac` thành lệnh riêng. Theo cách dùng thông thường, class file trung gian không được đặt thành sản phẩm build trong thư mục làm việc như khi chạy `javac -d`.

Với file có package, đường dẫn nguồn phải phù hợp với vị trí file:

```bash
java src/com/example/Hello.java
```

### 5.2. Truyền tham số và cấu hình trong source-file mode

Các tùy chọn launcher và tùy chọn biên dịch phù hợp phải đặt trước file nguồn; tham số ứng dụng đặt sau file nguồn:

```bash
java -Dapp.env=dev src/com/example/Hello.java alpha beta
```

Trong `main`, `args` nhận `alpha` và `beta`. System property `app.env` có giá trị `dev`.

Nếu chương trình cần thư viện đã biên dịch, hãy cung cấp classpath:

```bash
java -cp "lib/*" src/com/example/Hello.java
```

Trên Linux hoặc macOS, dùng dấu `:` để phân tách classpath; trên Windows dùng dấu `;`. Khi cần chọn mức ngôn ngữ nguồn cụ thể, launcher có tùy chọn `--source` trên các JDK hỗ trợ source-file mode, ví dụ:

```bash
java --source 17 Hello.java
```

Phiên bản nguồn được chọn phải được JDK hiện tại hỗ trợ. Nếu dự án có nhiều file nguồn, module, annotation processor hoặc quy trình build phức tạp, hãy dùng công cụ build và `javac` với cấu hình rõ ràng thay vì coi source-file mode là phương án thay thế toàn bộ quy trình biên dịch dự án.

### 5.3. Source-file mode và class-file mode

Hai lệnh dưới đây có ý nghĩa khác nhau:

```bash
java -cp out com.example.Main
java src/com/example/Main.java
```

Lệnh thứ nhất yêu cầu launcher nạp một lớp đã biên dịch từ classpath. Lệnh thứ hai yêu cầu launcher xử lý một file nguồn ở source-file mode. Đừng thêm `.java` vào tên lớp khi chạy class-file mode; cũng đừng truyền đường dẫn `.class` như thể đó là tên lớp chính.

JDK mới tiếp tục mở rộng trải nghiệm chạy chương trình nguồn đơn giản. Khả năng cú pháp và mức hỗ trợ phụ thuộc phiên bản JDK; khi chia sẻ script hoặc ví dụ cho nhóm, hãy ghi rõ phiên bản JDK tối thiểu.

## 6. Đặt tùy chọn và tham số đúng vị trí

Một lệnh khởi chạy thường gồm các phần theo thứ tự:

1. Tên launcher `java`.
2. Tùy chọn JVM và launcher, ví dụ `-Xmx`, `-D`, `--class-path`, `--module-path`.
3. Mục tiêu khởi chạy: tên lớp, `-jar`, `-m` hoặc file nguồn.
4. Tham số ứng dụng được truyền vào `main`.

Ví dụ chạy lớp chính:

```bash
java -Xms256m -Xmx1g -Dapp.profile=staging \
    -cp "out:lib/*" com.example.Main --config config/app.yml
```

Ví dụ chạy JAR:

```bash
java -Xmx1g -Dapp.profile=production -jar app.jar --config config/prod.yml
```

Ví dụ chạy module:

```bash
java -Xmx1g -p mods -m com.example.app/com.example.app.Main --dry-run
```

Lưu ý rằng ví dụ classpath ở trên dùng dấu `:` cho Linux/macOS. Trên Windows, thay bằng dấu `;`. Với `-jar`, không dựa vào `-cp` để thêm thư viện; xử lý dependency qua manifest hoặc cách đóng gói đã chọn.

Một số tùy chọn hữu ích:

| Tùy chọn | Tác dụng |
|---|---|
| `-Xms<size>` | Đặt kích thước heap ban đầu |
| `-Xmx<size>` | Đặt giới hạn heap tối đa |
| `-Dname=value` | Đặt system property |
| `-ea` hoặc `-enableassertions` | Bật assertion trong các lớp được áp dụng |
| `--class-path` | Đặt classpath |
| `--module-path` | Đặt module path |
| `--show-version` | In thông tin phiên bản rồi tiếp tục chạy mục tiêu |
| `--version` | In phiên bản và kết thúc |
| `--help` | Hiển thị trợ giúp launcher |

Để tránh lỗi do dấu cách hoặc ký tự đặc biệt trong đường dẫn, hãy đặt đường dẫn trong dấu nháy phù hợp với shell đang dùng. Cú pháp escape và cách nối dòng khác nhau giữa PowerShell, Command Prompt, Bash và Zsh.

## 7. Chẩn đoán lỗi khởi chạy

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `Could not find or load main class` | Sai tên lớp, sai package hoặc thiếu thư mục/JAR trên classpath | Kiểm tra tên đầy đủ, cấu trúc thư mục và `-cp` |
| `Main method not found` | Lớp không có điểm vào được launcher chấp nhận hoặc chạy nhầm lớp | Kiểm tra lớp chính và dạng main method theo JDK mục tiêu |
| `no main manifest attribute` | JAR thiếu thuộc tính `Main-Class` | Kiểm tra `META-INF/MANIFEST.MF` và tạo lại JAR với `--main-class` |
| `ClassNotFoundException` | Ứng dụng hoặc thư viện yêu cầu lớp không tìm thấy qua loader hiện tại | Kiểm tra classpath, dependency và class loader |
| `NoClassDefFoundError` | Dependency có lúc chạy bị thiếu hoặc lớp từng khởi tạo thất bại | Tìm nguyên nhân gốc và kiểm tra dependency runtime |
| `UnsupportedClassVersionError` | Runtime cũ hơn phiên bản class file | So sánh `java -version` với JDK biên dịch; biên dịch cho release mục tiêu |
| `Module not found` | Module path thiếu module hoặc tên module sai | Kiểm tra `--module-path`, `jar --describe-module` và tên module |
| `Package ... is not visible` hoặc lỗi truy cập module | Package không được export/open hoặc module chưa đọc module phụ thuộc | Kiểm tra `requires`, `exports`, `opens` và module graph |
| Chạy bằng IDE được nhưng chạy terminal thất bại | IDE tự cấu hình classpath, module path, working directory hoặc biến môi trường | Đối chiếu command line và working directory mà IDE sử dụng |
| JAR chạy được trên máy build nhưng không chạy ở máy khác | Thiếu dependency, tài nguyên, cấu hình hoặc runtime tương thích | Thử trong môi trường sạch với đúng lệnh phân phối |

Một quy trình điều tra có thể thực hiện theo thứ tự:

1. Xác nhận `java -version` và `javac -version`.
2. Xác nhận mục tiêu đang chạy là tên lớp, JAR, module hay file nguồn.
3. Kiểm tra đúng tên lớp/module và điểm vào.
4. Kiểm tra classpath hoặc module path, manifest và dependency.
5. Chạy lại bằng lệnh tối giản, sau đó thêm dần tùy chọn JVM và tham số ứng dụng.
6. Ghi lại command line, working directory và môi trường để có thể tái hiện lỗi.

Khi cần xem lệnh và trạng thái của một tiến trình đang chạy, có thể dùng `jcmd` để liệt kê JVM có thể quan sát và kiểm tra các lệnh được hỗ trợ:

```bash
jcmd
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
```

Các lệnh chẩn đoán cần quyền truy cập phù hợp và cú pháp có thể thay đổi theo JDK. Không nên công khai log chứa mật khẩu, token hoặc giá trị cấu hình nhạy cảm khi chia sẻ kết quả điều tra.

## 8. Bài thực hành: chạy cùng một chương trình theo bốn cách

Tạo file `src/com/example/LauncherDemo.java`:

```java
package com.example;

public class LauncherDemo {
    public static void main(String[] args) {
        System.out.println("LauncherDemo started");
        System.out.println("app.env=" + System.getProperty("app.env", "unset"));
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d]=%s%n", i, args[i]);
        }
    }
}
```

Thử lần lượt:

**Cách 1 — biên dịch rồi chạy lớp chính**

```bash
javac -d out src/com/example/LauncherDemo.java
java -Dapp.env=dev -cp out com.example.LauncherDemo one two
```

**Cách 2 — đóng gói và chạy JAR**

```bash
jar --create --file launcher-demo.jar --main-class com.example.LauncherDemo -C out .
java -Dapp.env=jar -jar launcher-demo.jar one two
```

**Cách 3 — chạy file nguồn trực tiếp (JDK 11 trở lên)**

```bash
java -Dapp.env=source src/com/example/LauncherDemo.java one two
```

**Cách 4 — chạy dưới module path**

Tạo `src/com.example.launcher/module-info.java`:

```java
module com.example.launcher {
    exports com.example.launcher;
}
```

Tạo lớp `src/com.example.launcher/com/example/launcher/Main.java`:

```java
package com.example.launcher;

public class Main {
    public static void main(String[] args) {
        System.out.println("Named module started");
        System.out.println("Module = " + Main.class.getModule().getName());
    }
}
```

Biên dịch và chạy:

```bash
javac -d mods/com.example.launcher \
    src/com.example.launcher/module-info.java \
    src/com.example.launcher/com/example/launcher/Main.java
java -p mods -m com.example.launcher/com.example.launcher.Main
```

Với từng cách, hãy ghi lại mục tiêu launcher nhận được, nơi JVM tìm lớp, cách tham số được chuyển vào ứng dụng và metadata nào xác định điểm vào. Cuối cùng, cố ý bỏ `Main-Class` khỏi một bản JAR thử nghiệm hoặc xóa thư mục `out` khỏi classpath để quan sát lỗi và giải thích thông báo.

## Ghi nhớ

Chạy tên lớp yêu cầu tên đầy đủ và classpath đúng. Chạy executable JAR yêu cầu manifest có `Main-Class`, còn dependency cần được phân phối rõ ràng. Chạy module sử dụng module path và `-m`, để JVM phân giải module graph cùng các quy tắc truy cập package. Source-file mode cho phép chạy trực tiếp file `.java` trên JDK hỗ trợ. Trong mọi trường hợp, hãy đặt tùy chọn JVM trước mục tiêu, tham số ứng dụng sau mục tiêu, xác nhận phiên bản JDK và kiểm tra đúng đường tìm lớp khi khởi chạy thất bại.
