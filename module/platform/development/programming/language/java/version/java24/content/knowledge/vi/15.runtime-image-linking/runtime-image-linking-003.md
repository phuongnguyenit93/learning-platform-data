# Điều kiện bản build JDK hỗ trợ --enable-linkable-runtime

> **Chương:** Liên kết runtime image · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Trọng tâm là **JEP 493 — Linking Run-Time Images without JMODs** trong Java 24: vì sao một số JDK có thể chạy `jlink` mà **không cần thư mục `jmods`**, cách nhận biết chính xác năng lực của **bản build JDK đang sử dụng**, giới hạn khi liên kết/đóng gói và quy trình kiểm thử trên các phiên bản JDK được hỗ trợ hiện nay. Cơ chế này là cải tiến công cụ build/runtime; không phải preview language feature và không phải một JVM flag bật được vào lúc chạy chương trình.

## 1. Điều cần nhớ: đây là tùy chọn **build JDK**, không phải lệnh của jlink

**`--enable-linkable-runtime` được truyền vào bước `configure` khi xây dựng bản phân phối JDK từ nguồn OpenJDK.** Nó yêu cầu hệ thống build tạo JDK có runtime image chứa dữ liệu cần thiết để `jlink` **liên kết lại từ chính runtime image ấy**, thay vì phải lấy lại toàn bộ module JDK từ các file `.jmod` đóng gói riêng.

Đây **không phải** option được truyền vào `java`, `javac`, `jpackage` hoặc `jlink` khi người dùng bình thường tạo một custom image.

```text
ĐÚNG (người build OpenJDK từ source):
    bash configure --enable-linkable-runtime
    make images

ĐÚNG (người dùng bản JDK có capability):
    jlink --add-modules java.base,java.logging --output app-runtime

SAI (nhầm build option với option của jlink):
    jlink --enable-linkable-runtime --add-modules java.base --output app-runtime

SAI (nhầm với JVM/preview flag):
    java --enable-linkable-runtime -jar app.jar
```

**Điểm phân biệt ba tầng:**

| Tầng | Thành phần quyết định | Dấu hiệu/kiểm tra |
| --- | --- | --- |
| **Xây dựng bản JDK** | Vendor hoặc người build bật `--enable-linkable-runtime` trong `configure` | Bản JDK tạo ra hỗ trợ runtime-image linking; không mặc định có trong mọi vendor |
| **Dùng công cụ jlink** | `jlink` có capability và tìm được module thích hợp | `jlink --help` có `Linking from run-time image enabled`; `jlink --verbose` cho biết nguồn module |
| **Chạy ứng dụng** | JVM trong custom runtime chứa các module/phụ thuộc cần thiết | `app-runtime/bin/java --list-modules` và integration test ứng dụng |

JEP 493 giảm **sự trùng lặp của module đã có trong `lib/modules` và file `jmods/*.jmod`**. Nó **không tự thay đổi** nghiệp vụ, bytecode, API Java của ứng dụng, GC, virtual threads, AOT hay chính sách mật mã. `jlink` vẫn là công cụ tạo ảnh runtime từ tập các module và phụ thuộc bắc cầu.

Nguồn: [JEP 493](https://openjdk.org/jeps/493), [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24), [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

## 2. Trước và sau JEP 493: JMOD khác runtime image

Một JDK truyền thống có hai dạng chứa nội dung module:

- **`lib/modules`** của runtime image: dữ liệu mà JVM sử dụng để chạy Java modules; có thể xem qua `java --list-modules` hoặc hệ thống `jrt:/`.
- **`jmods/*.jmod`**: module đóng gói ở dạng riêng để `jlink` tạo ảnh tùy chỉnh; bên cạnh class/resources còn có dữ liệu native và metadata phục vụ image generation.

Trong JDK cũ, `jlink` thường phải đọc JMODs để tạo custom runtime. Đây là **sự trùng lặp dung lượng** khi JDK đã có sẵn nội dung của các module trong runtime image.

```mermaid
flowchart LR
    A["JDK truyền thống"] --> B["lib/modules cho JVM chạy"]
    A --> C["jmods/*.jmod cho jlink"]
    C --> D["jlink"]
    D --> E["Custom runtime image"]

    F["JDK build bật JEP 493"] --> G["lib/modules + dữ liệu cho runtime linking"]
    G --> H["jlink của cùng JDK"]
    H --> I["Custom runtime image không cần JMOD của JDK"]
```

JEP 493 cho phép bản JDK được build theo cách khác: cung cấp thêm dữ liệu phục vụ `jlink` trong runtime image của chính nó, đồng thời **có thể loại bỏ JMODs đóng gói** khỏi gói JDK phát hành. Theo mục tiêu của JEP, việc bỏ sự trùng lặp này có thể giảm kích thước JDK **khoảng 25%** trong điều kiện phù hợp; con số thực tế phụ thuộc cách đóng gói/phân phối và mức nén.

**Một số giới hạn khái niệm cần nhớ:**

1. **Không có `jmods` chưa chắc là lỗi**. Bản JDK có khả năng link từ runtime image vẫn tạo custom runtime bình thường.
2. **Có `jmods` chưa chắc JEP 493 đã bật**. JDK truyền thống vẫn dùng `jlink` tốt khi có JMODs.
3. **Không có `jmods` và cũng không có runtime-linking capability** là tín hiệu JDK/ảnh runtime đang dùng có thể **không đủ đầu vào để tạo custom runtime**; cần dùng bản JDK đầy đủ phù hợp.
4. **Link từ runtime không phải link từ bất cứ runtime image nào khác**. JEP 493 cho phép `jlink` tiêu thụ **runtime image của chính JDK chứa nó**, không phải trỏ `--module-path` vào một runtime image bất kỳ rồi coi đó như JMODs.
5. **JDK có module `jdk.jlink` chưa đủ** nếu chính runtime image không được chuẩn bị để link lại; phải kiểm tra capability.

## 3. Điều kiện thực tế: phiên bản Java + cấu hình build + phân phối

JEP 493 có trong **JDK 24** nhưng là **opt-in lúc xây dựng JDK**. Mặc định ở cấu hình nguồn OpenJDK **không tự bật**; nhà cung cấp có thể bật hoặc không. Không nên suy khả năng từ chữ “OpenJDK”, “Java 24”, “LTS” hay chỉ từ `java -version`.

| Bản JDK/hoàn cảnh | Có thể kết luận gì? | Cách ra quyết định |
| --- | --- | --- |
| **JDK 24 bất kỳ** | JEP 493 đã tồn tại về mặt tính năng; **không biết vendor có bật không** | Chạy `jlink --help`, rồi thử link |
| **Eclipse Temurin 24.0.0+36 và các bản 24 cập nhật tương ứng** | Adoptium xác nhận **đã bật** runtime image linking và bỏ `jmods` khỏi archive mặc định | Có thể dùng `jlink` không JMODs cho native platform; kiểm tra đúng bản phát hành |
| **Eclipse Temurin 25 LTS** | Adoptium tiếp tục bật JEP 493, **`jmods` được bỏ mặc định** | Phù hợp hơn JDK 24 cho môi trường cần bản JDK được hỗ trợ |
| **JDK 26/27 từ vendor khác** | Công cụ có thể hỗ trợ nhưng **trạng thái phụ thuộc build cụ thể** | Không tự đoán: đọc tài liệu vendor, xem capability và test |
| **JDK truyền thống có `jmods`** | `jlink` vẫn có thể tạo image qua JMODs, dù capability runtime-image linking không bật | Vẫn là phương án hợp lệ |
| **Runtime image do jlink tạo ra** | Thường là ảnh chỉ để **chạy ứng dụng**, không phải môi trường build đầy đủ | Không mặc nhiên dùng nó để link lần nữa |

**Ví dụ vendor có bằng chứng:** Adoptium công bố bản **Temurin 24** có JEP 493 bật, kích thước **archive khoảng 35% nhỏ hơn** và **kích thước cài đặt khoảng 15% nhỏ hơn**, đồng thời không còn thư mục `jmods` trong gói phân phối mặc định. Đây là số liệu cụ thể của Temurin, **không phải bảo đảm mức giảm cho mọi JDK**. Adoptium cũng xác nhận Temurin 25 tiếp tục thiết lập đó.

Nguồn: [Adoptium — Temurin 24 & JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled), [Adoptium — Temurin 25 Available](https://adoptium.net/news/2025/09/eclipse-temurin-25-available/), [Oracle Java 24 announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/).

**Khuyến nghị tại 11/2026:** JDK 24 là bản non-LTS đã qua thời gian hỗ trợ thông thường. Với pipeline mới, chọn **JDK còn được cập nhật** (chẳng hạn JDK 25 LTS), sau đó đánh giá capability trên đúng **binary vendor + version/update + OS/architecture** dùng trong build agent.

## 4. Kiểm tra một bản JDK có hỗ trợ link từ runtime hay không

Trước khi thay đổi pipeline, phải xác nhận **chính xác `jlink` nào** đang được gọi. Trong máy có nhiều JDK, lệnh `java` và `jlink` có thể đến từ hai thư mục khác nhau.

### 4.1. Linux/macOS

```bash
command -v java
command -v javac
command -v jlink
java -version
jlink --version
jlink --help
```

Trong phần cuối output `jlink --help` của bản build hỗ trợ JEP 493, tìm dòng:

```text
Capabilities:
      Linking from run-time image enabled
```

Lệnh xem nhanh:

```bash
jlink --help | grep -F "Linking from run-time image enabled"
```

Nếu không thấy dòng trên, **không khẳng định JEP 493 được bật**. Khi đó thử link qua JMODs nếu có, hoặc lấy bản JDK đã bật tính năng từ vendor.

Kiểm tra thư mục JMODs với JDK đang chọn:

```bash
ls "$JAVA_HOME/jmods"
```

Nếu không có thư mục, chưa thể kết luận JDK lỗi. So sánh với `jlink --help`.

### 4.2. Windows PowerShell

```powershell
Get-Command java
Get-Command javac
Get-Command jlink
java -version
jlink --version
jlink --help | Select-String "Linking from run-time image enabled"

# Kiểm tra JMODs của đúng JDK.
Test-Path "$env:JAVA_HOME\jmods"
```

Nếu `Get-Command java` và `Get-Command jlink` trỏ sang hai JDK khác nhau, ưu tiên gọi bằng đường dẫn tuyệt đối đến cùng một JDK đã chọn (`$env:JAVA_HOME\bin\jlink.exe` hoặc `$JAVA_HOME/bin/jlink`), kiểm tra lại quyền truy cập rồi mới link.

### 4.3. Thử nghiệm chức năng an toàn

Tạo một thư mục output **chưa tồn tại** và không trùng với bất kỳ runtime/image đang dùng:

```bash
jlink --add-modules java.base,java.logging \
      --output ./demo-runtime-link \
      --verbose

./demo-runtime-link/bin/java --version
./demo-runtime-link/bin/java --list-modules
```

Trong Windows PowerShell (một dòng, tránh nhầm cách nối lệnh):

```powershell
jlink --add-modules java.base,java.logging --output demo-runtime-link --verbose
.\demo-runtime-link\bin\java.exe --version
.\demo-runtime-link\bin\java.exe --list-modules
```

**Kết quả mong đợi:** `java.base` và `java.logging` có trong danh sách modules, cùng các phụ thuộc bắc cầu nếu có. Thông báo của `--verbose` cho biết liên kết dùng nguồn nào.

Khi đang dùng bản JDK **không có JMODs nhưng JEP 493 đã bật**, `--verbose` có thể hiện:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
java.logging jrt:/java.logging (run-time image)
```

Khi JMODs được chọn trên module path, `jlink` có thể đọc từ JMODs thay vì runtime image, kể cả trong bản JDK cũng có runtime-linking capability. **Lệnh chạy thành công không tự xác nhận cơ chế JEP 493 được sử dụng**: xem cả capability, nguồn được hiển thị ở `--verbose`, và cấu trúc bản build.

Nguồn: [Adoptium — hướng dẫn thử và output từ Temurin 24](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled), [Oracle — jlink reference JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html).

## 5. Vậy `--enable-linkable-runtime` phải xuất hiện ở đâu?

Tùy chọn này chỉ liên quan **đơn vị xây JDK từ nguồn** — ví dụ vendor, nhóm quản lý toolchain hoặc người tự dựng OpenJDK. Với nguồn/build system tương ứng JEP 493:

```bash
# Thực hiện bên trong source tree OpenJDK đúng release.
bash configure --enable-linkable-runtime
make images
```

Bước `configure` thiết lập để tạo runtime image **có khả năng làm nguồn cho jlink**; bước `make images` xây bản JDK tương ứng. Ở quy trình build OpenJDK, điều này dẫn đến các lựa chọn khi tạo JDK image (nội bộ có `--generate-linkable-runtime`) và mặc định **không giữ packaged JMODs** trong bản JDK cài đặt theo cấu hình này.

Lưu ý:

- **`--enable-linkable-runtime`** là option **của hệ thống build JDK**, không phải flag runtime hoặc `jlink`.
- Cấu hình **có thể khác theo nhánh nguồn, vendor và bản cập nhật**; hãy đọc tài liệu build của bản phân phối cụ thể. Không chỉnh option nội bộ của `jlink` vào lệnh người dùng chỉ để thay thế một binary vendor không hỗ trợ.
- Bản build nguồn OpenJDK **mặc định** không bật runtime linking; cũng có tùy chọn build quản lý việc giữ packaged modules. Vì vậy, sự tồn tại của `jmods` không xác nhận hay phủ định duy nhất capability.
- Nếu không có quyền/nhu cầu tự build JDK, **đừng tự biên dịch JDK chỉ để có tính năng này**: dùng một bản phát hành vendor đã được kiểm chứng và đang được cập nhật sẽ dễ bảo trì hơn.
- Kết thúc build phải **đọc lại `jlink --help` và chạy smoke test `jlink`** trên JDK thật, không chỉ dựa vào việc `configure` không báo lỗi.

Tham khảo mã nguồn [OpenJDK build configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) (phần `linkable-runtime` và packaged modules) và [JEP 493](https://openjdk.org/jeps/493). Các tên option nói ở đây là **kiến thức kiến trúc**, còn lệnh xây JDK nên tuân thủ hướng dẫn build chính thức của tag/release thực tế.

## 6. jlink tìm module theo thứ tự nào?

Một lần `jlink` có thể lấy đầu vào từ:

1. **JMOD files** của JDK (hoặc từ đường dẫn xác định) — vẫn là đường truyền thống.
2. **Modular JARs hoặc exploded modules** do ứng dụng tự cung cấp qua `--module-path`.
3. **Runtime image của chính JDK chứa `jlink`** — **chỉ khi bản build hỗ trợ JEP 493** và cần tìm các module JDK như `java.base` từ đây.

Khi module `java.base` đã được cung cấp trên module path, `jlink` xử lý nguồn module đó thay vì fallback sang runtime image. Với bản linkable JDK không có `jmods`, có thể đưa **JAR modular của ứng dụng** vào `--module-path` và cho `jlink` lấy các module JDK còn lại từ image hiện hành.

### 6.1. Ví dụ một named module

Một chương trình Java rất nhỏ:

```text
src/
  com.example.greeting/
    module-info.java
    com/example/greeting/Main.java
```

`module-info.java`:

```java
module com.example.greeting {
    requires java.logging;
}
```

`Main.java`:

```java
package com.example.greeting;

import java.util.logging.Logger;

public class Main {
    private static final Logger LOG = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Hello from custom linked runtime");
    }
}
```

Biên dịch thành module dạng thư mục và tạo image:

```bash
javac -d mods/com.example.greeting \
    src/com.example.greeting/module-info.java \
    src/com.example.greeting/com/example/greeting/Main.java

jlink --module-path mods \
      --add-modules com.example.greeting \
      --launcher hello=com.example.greeting/com.example.greeting.Main \
      --output greeting-image \
      --verbose

./greeting-image/bin/hello
./greeting-image/bin/java --list-modules
```

Ví dụ này **không giả định JMODs có mặt** nếu bản build đã bật JEP 493: `jlink` có thể lấy `java.base`/`java.logging` từ runtime image đang chạy. Trong JDK truyền thống có JMODs, cùng ví dụ vẫn có thể hoạt động nhờ JMODs. Cấu trúc `mods` cần chứa module `com.example.greeting` đã được biên dịch; đường dẫn trình bày dành cho Linux/macOS và cần đổi dấu đường dẫn trên Windows.

**Điều cần kiểm tra:** runtime image đầu ra phải chứa launcher `hello`, module `com.example.greeting` và `java.logging`. Không tự suy rằng chỉ vì có `java.base`, ứng dụng dùng JDBC, HTTPS, charset ngoài mặc định hay JSON provider sẽ hoạt động.

### 6.2. ServiceLoader và các module được tải động

`jlink` liên kết phụ thuộc **tĩnh** từ module descriptor. Một số thư viện dùng `ServiceLoader`, locale data, TLS provider, JDBC driver, reflection, resource bundles hoặc native libraries có thể cần module/provider khác với đồ thị `requires`.

- Xem `jdeps --print-module-deps` để ước lượng module dependencies, nhưng kết quả **không thay thế kiểm thử runtime** đối với reflection, ServiceLoader hoặc thư viện nạp động.
- Có thể thêm các module cần thiết bằng `--add-modules` và cân nhắc `--bind-services` theo chính sách triển khai.
- **Đặc biệt với link từ runtime image:** `--bind-services` có thể kéo theo provider/module ngoài mong đợi; nếu nó dẫn tới `jdk.jlink`, có thể vấp hạn chế **không relink module `jdk.jlink`** của JEP 493.
- Đừng rút hết locale/crypto/charset modules chỉ vì `hello world` chạy được; phải thử chức năng thực của ứng dụng.

## 7. Các hạn chế hiện hành quan trọng của JEP 493

### 7.1. Không dùng source runtime-image linking để đưa `jdk.jlink` vào image mới

Bản linkable JDK chứa dữ liệu đặc biệt phục vụ `jlink`. Khi **đọc các module JDK từ chính runtime image** theo cơ chế JEP 493, công cụ **không cho phép liên kết `jdk.jlink` vào custom image kết quả**. Vì thế, ảnh được tạo không trở thành một bản JDK “có thể dùng tiếp để link ra ảnh khác” theo cách này (*multi-hop jlink*).

Thông báo lỗi điển hình:

```text
This JDK does not contain packaged modules and cannot be used to create
another image with the jdk.jlink module
```

Đây là **giới hạn thiết kế**, không phải do thiếu `--enable-preview` hay sai module name. Phương án khắc phục là tạo runtime tối thiểu **chỉ chứa module ứng dụng cần**, không bắt buộc đưa `jdk.jlink` vào output; hoặc dùng bộ JMODs phù hợp nếu nghiệp vụ thực sự yêu cầu một runtime chứa công cụ link.

**Lưu ý về jpackage:** một lỗi tích hợp `jpackage` trong các bản JDK 24 ban đầu có thể dẫn đến việc nó vô tình yêu cầu `jdk.jlink` do service binding; Adoptium ghi nhận lỗi **JDK-8345185** đã được sửa trong **JDK 24.0.2 (tháng 07/2025)**. Không tái sử dụng workaround của bản cũ như khuyến nghị hiện hành. Với môi trường sản xuất, dùng JDK được cập nhật; nếu gặp vấn đề, xem release notes/JDK bug của chính phiên bản đó.

Nguồn: [Adoptium FAQ JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

### 7.2. `ALL-MODULE-PATH` thay đổi hành vi từ JDK 24

Trong JDK 24 trở đi, lệnh:

```text
jlink --add-modules ALL-MODULE-PATH --output everything
```

không còn là cách hợp lệ để ngầm lấy mọi module từ JDK như các ví dụ cũ: **`ALL-MODULE-PATH` yêu cầu chỉ rõ `--module-path`**. Với JDK có thư mục `jmods`, có thể đặt module path tương ứng. Nếu vendor bỏ `jmods`, **không chỉ việc sửa cờ là đủ** — hãy chọn **một tập module root có ý nghĩa** như `java.base,java.logging,java.net.http` hoặc module ứng dụng, thay vì “tất cả mọi module” và mong image nhỏ.

Đây là thay đổi hành vi của công cụ JDK 24, **không** có nghĩa mọi bản build được bật JEP 493. Nguồn: [Oracle JDK 24 Release Notes — JDK-8345259](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Adoptium FAQ](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

### 7.3. Cross-link sang OS/kiến trúc khác vẫn cần JMODs của đích

JEP 493 cho phép link từ **runtime image của chính JDK đang chạy**. Nó **không** tạo ra native libraries và launcher của **Windows** khi nguồn chỉ là runtime image **Linux**. Nếu cần link khác platform (ví dụ Linux x64 → Windows x64), hãy lấy **bộ JMODs của hệ đích** và chỉ định `--module-path` rõ ràng.

Adoptium có tài liệu mô tả lấy **bộ JMODs riêng** từ API cho Temurin để cross-link. Cần bảo đảm bộ JMODs khớp **JDK version, vendor và kiến trúc hệ đích**. Theo [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html), kiểm tra khi cross-link **siết chặt**: các standard/JDK modules phải khớp **chính xác vendor và bản version/update của công cụ `jlink`**, vì pipeline tối ưu class/resources có thể phụ thuộc đúng bản JDK.

Ví dụ biểu diễn, giả định **đã có** bộ JMODs đích **khớp bản jlink**:

```bash
# ĐƯỜNG DẪN GIẢ ĐỊNH: không dùng các gói JMOD khác vendor/build.
./host-jdk/bin/jlink \
    --module-path ./target-windows-x64-jmods \
    --add-modules java.base,java.logging \
    --output ./windows-x64-runtime
```

Output trên là **image dành cho Windows**, không thể chạy trên Linux build agent để kiểm chứng `java.exe`; phải copy sang máy Windows x64 để smoke/integration test. Đừng diễn giải `--endian` là một “cross-platform compiler”: flag đó không tạo native libraries của platform khác.

### 7.4. Không được chọn JDK vendor chỉ theo khả năng link

Hai bản JDK có thể đều làm `jlink` thành công nhưng khác hỗ trợ bảo mật, license, CPU targets, TLS/crypto providers, container image và vòng đời cập nhật. Với module Java 24 này, hãy đối chiếu riêng từng tính năng:

| Khả năng | Tình trạng tương quan với runtime-linking |
| --- | --- |
| **Stream Gatherers JEP 485** | API **chuẩn từ Java 24**, độc lập với `--enable-linkable-runtime` |
| **Class-File API JEP 484** | API **chuẩn từ Java 24**, không cần linkable-runtime mode |
| **JEP 491 (virtual threads trong synchronized)** | Cải tiến JVM từ Java 24; khả năng pinning/monitor không quyết định JMODs |
| **AOT Class Loading & Linking JEP 483** | Cơ chế tối ưu khởi động JVM, **khác** `jlink` tạo runtime image |
| **PQC JEP 496/497** | Algorithms/providers mật mã; khi custom image phải kiểm tra security providers được mang theo |
| **`jdk.incubator.vector`** | Module **incubator**; image chỉ chứa module này nếu được yêu cầu và có mặt |
| **Structured Concurrency** | Vẫn preview trong JDK 27; không được mặc nhiên bật vì image có `java.base` |

Đặc biệt, **JEP 483 AOT Class Loading & Linking** và **JEP 493 Linking Run-Time Images without JMODs** đều có từ Java 24, nhưng là **hai cơ chế khác nhau**. AOT làm việc với chuẩn bị/loading/linking lớp khi JVM khởi động; `jlink` chọn/lắp các **module và tài nguyên** thành image runtime. Không nói “bật JEP 493 sẽ tạo native executable” hay “runtime image liên kết sẵn tất cả class ứng dụng”.

## 8. Cấu hình build pipeline đúng với Java 25/27

### Quy trình nên triển khai ở CI

```mermaid
flowchart TD
    A["Chọn vendor + JDK update + OS/arch"] --> B["Ghi lại java/jlink --version"]
    B --> C["Kiểm tra jlink --help và jmods"]
    C --> D{"Có runtime link capability hoặc JMODs phù hợp?"}
    D -- "Không" --> E["Dùng JDK distribution có đầu vào phù hợp"]
    D -- "Có" --> F["Liệt kê module app + providers + native dependencies"]
    F --> G["jlink --add-modules ... --output image"]
    G --> H["Chạy image/bin/java --list-modules"]
    H --> I["Chạy app smoke + integration + security tests"]
    I --> J["Lưu artifact, checksum, provenance và phát hành"]
```

**Để tái hiện chính xác build**, ghi nhận:

- JDK vendor, `java.runtime.version`, build metadata, update và kiến trúc, không chỉ Java major.
- Kiểu input `jlink` dùng: JMODs hay runtime image (với `--verbose`).
- Module roots trong `--add-modules`, nội dung `--module-path`, tùy chọn `--bind-services` và plug-ins.
- OS/architecture, runtime image checksum, các module thực có trong output.
- Các khả năng đã kiểm thử: HTTPS/TLS, locale/charset, JDBC/native library, reflection/ServiceLoader, logging/JFR, I/O, tiến trình trong container.

Không phụ thuộc vào kích thước archive nhỏ hơn làm bằng chứng image đã đầy đủ hoặc an toàn. **Ảnh runtime do `jlink` tạo ra phải được xây lại và phát hành lại khi JDK có bản vá bảo mật**; nó không tự cập nhật như JDK cài trên máy build.

### Những khác biệt option cần chú ý ở bản JDK mới

Trong tài liệu `jlink` của **JDK 27**, cú pháp nén khuyến nghị là `--compress=zip-6` (hoặc zip-0 đến zip-9); các giá trị kiểu **`--compress=2`** vốn xuất hiện trong nhiều bài cũ được đánh dấu **deprecated**. Vì vậy, trong pipeline dùng JDK 27, ví dụ:

```bash
jlink --add-modules java.base,java.logging \
      --compress=zip-6 \
      --no-header-files \
      --no-man-pages \
      --output app-runtime
```

Với JDK 24, phải kiểm tra `jlink --help` của **bản đang dùng** vì cú pháp nén theo phiên bản có thể khác; tránh áp dụng mù quáng option mới lên JDK 24. Điều này độc lập với capability JEP 493. Nguồn: [jlink JDK 27 man page](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html), [jlink JDK 24 man page](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html).

### Liên hệ với jpackage

`jpackage` có thể dùng `jlink` để dựng runtime của ứng dụng khi đóng gói. Nếu pipeline có yêu cầu đặc thù hoặc gặp vấn đề module providers, có thể **tự tạo runtime bằng `jlink` và truyền runtime image vào `jpackage`** theo option phù hợp của phiên bản đó, rồi kiểm tra kết quả cuối. Với JDK 25+, hành vi ràng buộc providers mặc định của `jpackage` đã thay đổi so với bản cũ; đừng giả định ảnh tạo trên hai release có cùng tập module nếu không kiểm tra.

Nguồn: [Oracle Packaging Tool User’s Guide JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf). Với package và runtime có liên quan file PDF, tài liệu được dùng như **tham khảo phụ**; trọng tâm bài vẫn là khả năng build-time JEP 493.

## 9. Ma trận chẩn đoán sự cố

| Triệu chứng | Chẩn đoán khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Không có `$JAVA_HOME/jmods` | Có thể là **Temurin linkable JDK**, không phải lỗi | Kiểm tra `jlink --help`; nếu enabled, dùng runtime-image linking |
| `jlink --help` **không** có dòng runtime linking enabled | Build JDK không bật capability (hoặc JDK cũ) | Dùng JMODs nếu có, hoặc đổi bản JDK/vender đã kiểm chứng |
| `jlink` báo không tìm `java.base` | JMODs không có, runtime image không linkable hoặc module path sai | Xác nhận `java`/`jlink` cùng JDK; kiểm tra capability và nguồn modules |
| `Unrecognized option: --enable-linkable-runtime` ở lệnh `jlink` | Nhầm option của `configure` với option của công cụ | Bỏ option; chọn bản JDK được build đúng |
| `jlink --add-modules ALL-MODULE-PATH` bị từ chối | JDK 24+ yêu cầu `--module-path` tường minh | Chọn danh sách root modules; hoặc chỉ rõ JMODs khi thật sự cần tất cả |
| Link image yêu cầu `jdk.jlink` và báo lỗi | Giới hạn của runtime-image linking, hoặc service binding kéo thêm module | Bỏ `jdk.jlink` khỏi ảnh ứng dụng; kiểm tra `--bind-services` |
| `jpackage` đời JDK 24 cũ gặp lỗi `jdk.jlink` | Bug JDK-8345185, đã được sửa ở 24.0.2 | Dùng bản vá phù hợp hoặc JDK được hỗ trợ |
| Cross-link sang Windows không có modules native | Chỉ dùng runtime image Linux, không có JMODs Windows | Lấy JMODs **đích** khớp version/vendor/build, test ở Windows |
| JDK 26+ từ chối module nguồn khác update/vendor | Quy tắc đối chiếu version/vendor chặt hơn | Đồng bộ toàn bộ JDK/JMODs về cùng nguồn/bản |
| Runtime image chạy được `java -version` nhưng app lỗi | Thiếu module/service provider/resource/native lib | Xem `jdeps`, `--bind-services`, module list; integration test |
| Ảnh runtime không có tool `jlink` | Ảnh ứng dụng được tạo **không phải JDK đầy đủ** | Dùng bản JDK build gốc để tạo image mới |
| Bản vá bảo mật JDK đã cập nhật nhưng image cũ còn trên server | Runtime image không tự được vá | Rebuild custom image, chạy regression và deploy lại |

## 10. Checklist kiểm chứng trước phát hành

- [ ] Xác định đúng bài toán: **liên kết image từ module JDK không có JMODs**, không phải Java preview, native image hay AOT class caching.
- [ ] Ghi nhận vendor, JDK update, OS/CPU và đường dẫn chính xác của cả `java`, `javac`, `jlink`.
- [ ] Kiểm tra `jlink --help` có dòng `Linking from run-time image enabled` nếu quy trình cần JEP 493.
- [ ] Kiểm tra `jmods` có/không; không xem sự vắng mặt là lỗi khi capability đã bật.
- [ ] Chạy `jlink --verbose` để thấy nguồn module thật dùng khi tạo image.
- [ ] Nếu tự build OpenJDK, bật `--enable-linkable-runtime` lúc `configure`, không dùng flag đó ở lệnh `jlink`.
- [ ] Khi chọn các module, không mặc định dùng `ALL-MODULE-PATH` trên JDK không có JMODs.
- [ ] Không đưa `jdk.jlink` vào image được link lại từ runtime image; tránh multi-hop linking không được hỗ trợ.
- [ ] Đối với cross-link, dùng target JMODs và kiểm tra version/update/vendor chính xác, nhất là JDK 26+.
- [ ] Thử `image/bin/java --list-modules` và chạy app/test trên **OS/architecture đích**.
- [ ] Kiểm tra module dùng qua reflection, ServiceLoader, security providers, TLS, locale/charset và các phụ thuộc native.
- [ ] Ghi rõ compression/plugin options theo **JDK đích**; trên JDK 27 không lấy ví dụ `--compress=2` cũ làm mặc định.
- [ ] Đo kích thước image/download/startup và chi phí vận hành nếu đó là mục tiêu tối ưu; không sử dụng phần trăm trong JEP như cam kết bắt buộc.
- [ ] Có quy trình **rebuild/redeploy** custom images khi JDK phát hành bản vá, kèm checksum và provenance.
- [ ] Với production mới cuối 2026, ưu tiên **JDK còn được hỗ trợ** như JDK 25 LTS thay vì duy trì JDK 24 non-LTS.

## 11. Bài tập và câu hỏi kiểm tra

**1. Một bộ Temurin 24 không có thư mục `jmods`. Có phải `jlink` không dùng được?** Không. Temurin bật JEP 493 từ bản 24.0.0+36, vì thế có thể link từ runtime image. Xác minh trên binary thực bằng `jlink --help` và `jlink --verbose`.

**2. Có thể chạy `jlink --enable-linkable-runtime ...` để bật tính năng trên bản JDK vendor không hỗ trợ không?** Không. Tùy chọn đó thuộc **quy trình cấu hình build JDK từ source**. Khi chọn JDK đã được build, không thể bật lại bằng lệnh `jlink`.

**3. Một JDK có `jmods` đầy đủ nhưng không có `Linking from run-time image enabled`. Có tạo custom runtime được không?** Có, bằng **JMOD-based linking** truyền thống nếu các modules hợp lệ.

**4. Vì sao JEP 493 không thay thế JMODs cho việc tạo runtime Windows từ JDK Linux?** Runtime image Linux không mang native libraries và launcher Windows. Muốn cross-link cần bộ JMODs Windows phù hợp, và phải kiểm thử output trên Windows.

**5. Có thể đưa `jdk.jlink` vào image vừa link từ runtime-image để dùng nó link tiếp không?** Không theo restriction JEP 493. Xây runtime ứng dụng cần thiết, còn `jlink` tiếp tục chạy từ bản JDK build gốc.

**6. Vì sao link thành công mà ứng dụng HTTPS vẫn có thể thất bại?** Image có thể thiếu security provider, trust store/resource phù hợp hoặc các module được nạp động. Kiểm thử TLS, ServiceLoader, locale và native dependencies là bước riêng.

**7. Hai bản JDK 27 từ hai vendor có cùng `java --version` nhưng `jlink` khác khả năng. Điều này mâu thuẫn với Java 27 không?** Không. Java language/class-file compatibility không đồng nghĩa hai **JDK binary build configurations** có cùng capability JEP 493.

## Nguồn tham khảo chính thức

1. [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — thiết kế, điều kiện opt-in ở build và những giới hạn.
2. [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24), [Oracle Java 24 announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — xác nhận JEP 493 và trạng thái không mặc định trên mọi vendor.
3. [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled) — bản Temurin, output capability, ví dụ runtime linking, JMODs riêng cho cross-link, hạn chế `jdk.jlink` và lỗi `jpackage` đã sửa.
4. [Adoptium — Eclipse Temurin 25 Available](https://adoptium.net/news/2025/09/eclipse-temurin-25-available/) — xác nhận Temurin 25 LTS tiếp tục bỏ `jmods` mặc định và bật JEP 493.
5. [OpenJDK — cấu hình build JDK](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) và [Images.gmk](https://github.com/openjdk/jdk/blob/master/make/Images.gmk) — cách `--enable-linkable-runtime` ảnh hưởng bản build; chỉ đối chiếu với tag chính xác khi tự build.
6. [Oracle — jlink command JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) và [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — các options, module path và thay đổi khuyến nghị compression.
7. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — quy tắc `--add-modules ALL-MODULE-PATH` yêu cầu `--module-path`.
8. [Oracle — JDK 26 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — cross-linking đòi khớp chính xác vendor và version/update.
9. [dev.java — Creating Runtime and Application Images with jlink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/) — modular runtime, jdeps, portability và kiểm thử platform.
10. [Oracle — jpackage Packaging Tool User’s Guide JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf) — liên hệ đóng gói ứng dụng và custom runtime.

> **Ghi nhớ:** `--enable-linkable-runtime` là **lựa chọn khi build bản JDK**, không phải option của người dùng `jlink`. Khả năng thực tế phụ thuộc vendor/binary build; hãy nhìn `jlink --help`, nguồn module ở `--verbose` và smoke test. JDK không có JMODs vẫn có thể link tốt nếu bật JEP 493, nhưng **không thể mặc định cross-link OS khác hoặc relink cả `jdk.jlink`**. Đối với hệ thống cần bảo trì, chọn JDK đang được hỗ trợ và kiểm tra image đầu ra như một artifact độc lập phải được cập nhật bảo mật.
