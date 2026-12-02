# Đối chiếu dung lượng, khả năng chạy và trách nhiệm cập nhật runtime

## 1. Mục tiêu học tập và trạng thái Java hiện hành

Sau bài học, bạn có thể:

1. Phân biệt **full JDK**, **custom runtime image** do `jlink` tạo và **gói triển khai hoàn chỉnh** gồm runtime, ứng dụng, thư viện, cấu hình.
2. Đo và so sánh **dung lượng trên đĩa**, **dung lượng artifact/container**, khả năng khởi chạy và những chức năng thực sự hoạt động, thay vì đánh giá duy nhất số MB.
3. Dùng `jdeps` để ước lượng module phụ thuộc, dùng `jlink` tạo runtime image, rồi kiểm tra bằng **chính executable `java` nằm trong image**.
4. Phát hiện thiếu module liên quan đến reflection, `ServiceLoader`, JDBC driver, charset, locale, TLS, quan sát và các chức năng chỉ được dùng tại runtime.
5. Hiểu tác động của **JEP 493 — Linking Run-Time Images without JMODs** trong Java 24, không nhầm giảm kích thước **bản phân phối JDK** với giảm kích thước **mọi custom runtime**.
6. Lập quy trình cập nhật bảo mật cho runtime image đã đóng gói: **build lại từ JDK được vá → thử nghiệm → phát hành lại → triển khai/rollback**.

> **Kiến thức còn áp dụng đến tháng 11/2026:** `jlink` là công cụ chuẩn để tạo runtime image theo các module của Java Platform Module System (JPMS). Java 24 có **JEP 493**, cho phép bản phân phối JDK được **xây dựng để `jlink` liên kết trực tiếp từ runtime image, không cần thư mục `jmods/`**. Tính năng này **phụ thuộc lựa chọn khi build JDK**, không mặc định được bật trong mọi JDK từ mọi nhà cung cấp. Java 26 còn siết kiểm tra phiên bản/vendor khi **cross-linking**. Trên Java 27, tài liệu `jlink` ưu tiên cú pháp nén `--compress=zip-N`; mức `--compress=2` của tài liệu Java 24 hiện đã là cú pháp **deprecated** ở JDK mới. Hãy dùng JDK còn được hỗ trợ và đọc `jlink --help` của đúng bản JDK đích.

Bài thuộc chương **Liên kết runtime image** trong module `JAVA_VERSION_JAVA24`. Runtime image có thể đóng gói các module cần cho ứng dụng dùng Stream Gatherers, Class-File API, virtual threads, AOT hay thuật toán mật mã hậu lượng tử, nhưng không tự bật những tính năng đó. Trọng tâm của bài là **quyết định giữa tiết kiệm tài nguyên và bảo đảm có đủ chức năng, rồi duy trì bản vá runtime**.

## 2. `jlink` tạo ra cái gì?

`jlink` nhận một tập **root modules** và liên kết chúng cùng **các phụ thuộc module bắc cầu** thành một thư mục runtime chứa chương trình `java` và các thành phần JVM/module cần thiết.

```text
JDK dùng để build
 |-- jlink
 |-- module graph (java.base, java.logging, java.net.http, ...)
 |
 +---- jlink --add-modules java.base,java.logging,java.net.http
                     |
                     v
             custom-runtime/
               |-- bin/java
               |-- conf/
               |-- legal/
               |-- lib/
               `-- ...
                     +
                application.jar
                     |
                     v
          custom-runtime/bin/java -jar application.jar
```

`jlink` tạo **runtime**, không nhất thiết đóng gói luôn JAR của ứng dụng. Với ứng dụng classpath thông thường, bạn vẫn phải **phân phối JAR và các thư viện** cạnh runtime. Với ứng dụng modular, `jlink --module-path ... --add-modules ten.module` có thể chứa module ứng dụng vào image và tạo launcher bằng `--launcher`.

### So sánh ba lựa chọn

| Tiêu chí | Full JDK | Runtime image tối giản | Runtime image đủ chức năng |
|---|---|---|---|
| Mục đích | Môi trường build và phát triển có compiler/công cụ | Chạy một ứng dụng có tập module nhỏ | Chạy ứng dụng đã xác minh toàn bộ nhu cầu production |
| Thành phần | Runtime, tools (`javac`, `jlink`, `jdeps`, ...), các module JDK được phân phối | `java`, JVM và closure của root modules được chọn | Các thành phần tối giản **cộng** module/provider/quan sát cần ở runtime |
| Dung lượng | Thường lớn hơn runtime thu gọn, nhưng khác theo vendor và cách đóng gói | Thường nhỏ nhất trong nhóm image đủ chạy demo | Có thể lớn hơn image tối giản để hỗ trợ TLS, locale, JDBC, JFR, ... |
| Khả năng chạy | Nhiều thành phần sẵn có, vẫn phải có JAR/dependency đúng | Chỉ chạy nếu **nhu cầu thực tế** nằm trong các module đã giữ | Mục tiêu triển khai thực tế, nhưng vẫn cần integration tests |
| Linh hoạt thêm module | Có thể có sẵn nếu vendor đóng gói | Không thể tự sinh module bị loại khỏi image khi chạy | Muốn thêm module phải **tạo lại image** |
| Vá JDK | Cập nhật JDK theo nhà cung cấp/OS | **Tự rebuild, kiểm thử và triển khai lại image** | **Cùng trách nhiệm cập nhật như image tối giản** |
| Dùng trong production | Đơn giản nhưng có thể dư dung lượng/công cụ | Chỉ thích hợp sau khi kiểm tra đủ module | Hợp lý nếu lợi ích vượt chi phí vận hành |

Không có tỷ lệ giảm kích thước cố định nào đúng với tất cả ứng dụng. Một ứng dụng chỉ dùng `java.base` có thể tạo runtime rất nhỏ; ứng dụng desktop `java.desktop`, networking, database, locale và providers có thể cần nhiều module và lớn hơn đáng kể.

## 3. Phân biệt JEP 493 với chức năng `jlink` cốt lõi

**JEP 493 trong Java 24** giải quyết chủ yếu việc **bản JDK dùng để liên kết** phải mang thêm các file `.jmod`. Với bản JDK được build bật tính năng này, `jlink` có thể lấy dữ liệu module từ **runtime image của JDK**, không cần `jmods/`. Mục tiêu trong JEP là giảm khoảng **25% dung lượng bản phân phối JDK** nhờ bỏ sự trùng lặp module được đóng gói.

Điều này **không đồng nghĩa** chạy `jlink` với bất kỳ ứng dụng nào cũng sinh runtime giảm đúng 25%. Hai phép so sánh khác nhau:

- **Tối ưu bản phân phối JDK:** so kích thước của **JDK package/build** có và không có packaged JMODs.
- **Tối ưu custom runtime:** so runtime gồm **đúng các module được chọn**, các tài nguyên và cách nén, không phụ thuộc cứng vào một tỷ lệ.

Ví dụ từ **Eclipse Temurin JDK 24**: nhà cung cấp này bật JEP 493 từ build được công bố, báo cáo bản tải xuống giảm khoảng **35%** và dung lượng cài đặt trên đĩa giảm khoảng **15%**. Đây là **kết quả của một nhà cung cấp và một cách đóng gói cụ thể**, không phải cam kết cho image do ứng dụng bạn tự tạo.

### Kiểm tra bản JDK có hỗ trợ liên kết không cần JMODs

Trên máy đang dùng:

```bash
java --version
jlink --version
jlink --help
```

Nếu bản JDK bật capability, phần cuối của `jlink --help` có thể chứa:

```text
Capabilities:
      Linking from run-time image enabled
```

Nếu có capability này, **việc không có `$JAVA_HOME/jmods` có thể hoàn toàn bình thường**. Ngược lại, nếu JDK chưa bật và `jmods` bị thiếu, `jlink` có thể không tìm được các JDK modules cần cho việc liên kết.

**Không dùng quy tắc “Java 24 luôn có `jmods`” hay “Java 24 luôn không có `jmods`”.** Sự khác biệt là **bản JDK do vendor build**, không phải tính năng Java language preview. Trong các bản JDK không bật JEP 493, quy trình dựa trên `.jmod` vẫn được hỗ trợ.

### Một giới hạn cần nhớ khi dùng bản không có JMODs

Trong chế độ **linking from runtime image** của JEP 493, có các hạn chế như **không thể liên kết `jdk.jlink` vào chính runtime mới**. Một lệnh `--bind-services` không được cân nhắc kỹ hoặc công cụ đóng gói tự chọn quá nhiều provider có thể vô tình đưa `jdk.jlink` vào module graph và gây lỗi. Vì vậy:

1. Ưu tiên root modules thật sự cần.
2. Chỉ dùng `--bind-services` khi đã đánh giá nhu cầu `ServiceLoader` và thay đổi module graph.
3. Nếu gặp lỗi liên quan `jdk.jlink`, kiểm tra capability JEP 493, tập module được đưa vào và bản JDK/vendor đang dùng; **đừng mặc định thêm tất cả module để chữa lỗi**.

## 4. Thước đo dung lượng phải công bằng

Khi so sánh, ghi ít nhất **bốn đại lượng**:

| Thước đo | Cách hiểu | Điểm dễ so sai |
|---|---|---|
| **Dung lượng full JDK trên đĩa** | Thư mục JDK được cài đặt hoặc giải nén | Vendor, phiên bản, JEP 493 và debug files làm thay đổi baseline |
| **Dung lượng runtime image** | Thư mục output của `jlink` | Không nhất thiết chứa JAR ứng dụng |
| **Dung lượng gói triển khai** | Runtime + JAR + dependencies + native libraries + config/certs | Đây mới gần với dung lượng ứng dụng phải phân phối |
| **Dung lượng container image/layer** | Kết quả xây OCI image bao gồm base OS, runtime và ứng dụng | Không bằng tổng dung lượng các thư mục; layer nén, trùng lặp và base image ảnh hưởng kết quả |

Gọi:

```text
S_runtime = dung lượng custom runtime
S_app     = app.jar + third-party libraries + tài nguyên
S_other   = cấu hình, tài nguyên native, thành phần OS đóng gói

S_delivery ≈ S_runtime + S_app + S_other
```

Công thức chỉ áp dụng như một **ước lượng chi phí phân phối** khi các thành phần không chia sẻ/trùng dữ liệu. Với container, phải đo thêm kích thước layers thực tế. Không so **full JDK gồm compiler** với **runtime-only image** rồi kết luận ứng dụng sẽ giảm cùng phần trăm.

Bên cạnh dung lượng, nên theo dõi **cold-start latency**, RSS/heap, thời gian sẵn sàng nhận request, chi phí xây image và số module/provider. `--compress` thường giảm dữ liệu lưu trữ nhưng có thể tác động chi phí giải nén khi chạy; **đo trên workload thật**.

## 5. Thực hành JDK 24: xây JAR và hai runtime images

### 5.1. Mã nguồn kiểm thử

Tạo **`RuntimeCheck.java`**:

```java
import java.net.http.HttpClient;
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.logging.Logger;

public class RuntimeCheck {
    private static final Logger LOG =
            Logger.getLogger(RuntimeCheck.class.getName());

    public static void main(String[] args) {
        LOG.info("Runtime image smoke test");

        System.out.println("Java: " + Runtime.version());
        System.out.println("HTTP default: "
                + HttpClient.newHttpClient().version());
        System.out.println("Zone: " + ZoneId.of("Asia/Ho_Chi_Minh"));
        System.out.println("UTF-8: " + Charset.forName("UTF-8"));

        if (args.length > 0 && args[0].equals("extended")) {
            // Phụ thuộc charset ngoài nhóm charset cơ bản:
            System.out.println("Shift_JIS: "
                    + Charset.forName("Shift_JIS"));
        }
    }
}
```

Ở chế độ cơ bản, ứng dụng dùng `java.base`, `java.logging` và `java.net.http`. Đường chạy `extended` cố tình yêu cầu `Shift_JIS` — một charset thường được cung cấp bởi module **`jdk.charsets`**, giúp bạn thấy nguy cơ phân tích tĩnh bỏ qua dependency được chọn qua tên chuỗi ở runtime.

### 5.2. Biên dịch và đóng gói

Trên **JDK 24**:

```bash
java --version
javac --version

javac --release 24 -d build/classes RuntimeCheck.java
jar --create --file build/runtime-check.jar \
    --main-class RuntimeCheck -C build/classes .

java -jar build/runtime-check.jar
```

Dùng JDK 24 còn được cung cấp cho việc nghiên cứu lại release này; không lấy `javac` của bản JDK mới rồi đặt `--release 24` nếu mục đích là kiểm thử chính xác **toàn bộ hành vi toolchain Java 24**.

Lệnh `jar` có thể nhập **trên một dòng** ở PowerShell/CMD:

```text
jar --create --file build/runtime-check.jar --main-class RuntimeCheck -C build/classes .
```

### 5.3. Phân tích module phụ thuộc bằng jdeps

```bash
jdeps --print-module-deps build/runtime-check.jar
```

Với mã nguồn này, `jdeps` thường báo:

```text
java.base,java.logging,java.net.http
```

`jdeps --print-module-deps` in tên module thuận tiện đưa vào `jlink --add-modules`. Nhưng **đây không phải công cụ chứng minh đầy đủ mọi dependency được dùng khi chạy**. Nó chủ yếu phân tích tham chiếu tĩnh trong class file. Các module được truy cập bằng reflection, service provider, class loading động, JDBC drivers, tài nguyên, charset theo tên hay provider mật mã có thể **không được tìm thấy**.

Với ứng dụng có `lib/*.jar`, hãy cung cấp classpath/module path tương ứng cho `jdeps`, chứ không phân tích duy nhất JAR chính. Không nên thêm `--ignore-missing-deps` để làm im các cảnh báo trước khi hiểu dependency bị thiếu. Kết quả `jdeps` là **điểm khởi đầu**, không phải chứng minh mọi tình huống runtime đã được bao phủ.

### 5.4. Tạo runtime thông thường

Trên JDK 24:

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http \
    --output build/runtime-default
```

Nếu dùng Windows PowerShell/CMD, nhập thành một dòng:

```text
jlink --add-modules java.base,java.logging,java.net.http --output build/runtime-default
```

`jlink` sẽ đưa ba root modules và các phụ thuộc bắc cầu vào image. Bản JDK 24 có JMODs hoặc bản bật JEP 493 đều có thể tạo runtime theo cách này khi được cài đặt/cấu hình đúng.

### 5.5. Tạo runtime tối ưu dung lượng

**Cú pháp dành riêng cho JDK 24:**

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --compress=2 \
    --output build/runtime-compact
```

`--strip-debug` bỏ metadata debug, `--no-header-files` và `--no-man-pages` bỏ các tài nguyên phát triển, `--compress=2` yêu cầu ZIP compression của tài nguyên image trong **JDK 24**. Đối với **JDK 27**, tài liệu đã ưu tiên `--compress=zip-6` hoặc mức `zip-N`; các giá trị `0/1/2` được đánh dấu **deprecated**. Không chuyển flags giữa các JDK mà không xem `jlink --help`.

Trên Windows có thể nhập thành một dòng:

```text
jlink --add-modules java.base,java.logging,java.net.http --strip-debug --no-header-files --no-man-pages --compress=2 --output build/runtime-compact
```

Không chạy lên thư mục output đã có sẵn; nếu muốn xây lại, hãy chọn tên khác hoặc xóa **đúng thư mục build đã xác minh**. Không dùng lệnh xóa đệ quy với một biến path không được kiểm chứng.

### 5.6. Chạy bằng `java` của **runtime image**

Trên Linux/macOS:

```bash
build/runtime-default/bin/java --version
build/runtime-default/bin/java --list-modules
build/runtime-default/bin/java -jar build/runtime-check.jar

build/runtime-compact/bin/java --version
build/runtime-compact/bin/java --list-modules
build/runtime-compact/bin/java -jar build/runtime-check.jar
```

Trên Windows PowerShell:

```powershell
.\build\runtime-default\bin\java.exe --version
.\build\runtime-compact\bin\java.exe --list-modules
.\build\runtime-compact\bin\java.exe -jar build\runtime-check.jar
```

Trong điều kiện chuẩn, **chế độ cơ bản** của `RuntimeCheck` chạy được trên cả hai image. Đừng gọi mỗi `java -jar build/runtime-check.jar` trên PATH rồi xem đó là kiểm thử custom image: có thể máy đang dùng **full JDK** nên không lộ những module đã bị lược bỏ.

`--list-modules` chỉ chứng minh image chứa các module đang liệt kê; nó **không chứng minh** ứng dụng sẽ chạy đầy đủ trong mọi tình huống production. Khi cần thêm module, phải tạo image mới.

## 6. Đo dung lượng thực và lập bảng so sánh

### Đo kích thước filesystem

Trên Linux/macOS:

```bash
du -sh "$JAVA_HOME" \
       build/runtime-default \
       build/runtime-compact \
       build/runtime-check.jar
```

Đảm bảo `$JAVA_HOME` tương ứng với đúng JDK đã chạy `jlink`; nếu không, phép đối chiếu full JDK sẽ không công bằng. Kiểm tra bằng:

```bash
java -XshowSettings:properties -version
```

Trên Windows PowerShell, có thể tính tổng logical bytes:

```powershell
(Get-ChildItem .\build\runtime-default -Recurse -File |
    Measure-Object -Property Length -Sum).Sum
(Get-ChildItem .\build\runtime-compact -Recurse -File |
    Measure-Object -Property Length -Sum).Sum
```

Dung lượng thư mục trên đĩa, logical bytes, file ZIP khi nén và kích thước OCI container layers **có thể rất khác nhau**. Nếu muốn tối ưu chi phí tải xuống/triển khai, hãy đo các artifact sau đóng gói bằng cùng phương pháp.

### Bảng kết quả cần tự ghi

| Phương án | Kích thước thực đo | Chạy chế độ cơ bản | Charset mở rộng | Trách nhiệm cập nhật |
|---|---|---|---|---|
| Full JDK 24 | *Tự đo* | Kỳ vọng chạy | Kỳ vọng chạy nếu có `jdk.charsets` | Bên vận hành cài bản cập nhật do vendor cung cấp |
| `runtime-default` | *Tự đo* | Kỳ vọng chạy | Có thể thiếu `Shift_JIS` | **Tự tạo và phát hành image mới** |
| `runtime-compact` | *Tự đo* | Kỳ vọng chạy | Có thể thiếu `Shift_JIS` | **Tự tạo và phát hành image mới** |
| Image bổ sung `jdk.charsets` | *Tự đo* | Kỳ vọng chạy | Kỳ vọng chạy | **Tự tạo và phát hành image mới** |

Không đưa ra một con số giảm MB cố định: kết quả còn phụ thuộc vendor/JDK build, CPU/OS, root modules, plugin options và cách đóng gói.

### Cùng một JAR nhưng runtime thiếu tính năng

Chạy chế độ extended:

```bash
build/runtime-compact/bin/java -jar build/runtime-check.jar extended
```

Với image không chứa `jdk.charsets`, lời gọi `Charset.forName("Shift_JIS")` thường ném `UnsupportedCharsetException`. Trong khi đó, đường chạy cơ bản vẫn hoạt động. Đây là minh họa rằng **thành công của một smoke test không đủ để chứng minh image đáp ứng đầy đủ production**.

Tạo image mới có module mở rộng:

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http,jdk.charsets \
    --strip-debug --no-header-files --no-man-pages \
    --compress=2 \
    --output build/runtime-with-charsets

build/runtime-with-charsets/bin/java \
    -jar build/runtime-check.jar extended
```

Đây là lệnh **JDK 24**; trên JDK 27, chuyển option nén sang `--compress=zip-6`. Hãy đo lại kích thước và đánh giá độ tăng khi có capability mới: image lớn hơn một chút nhưng **đúng chức năng** tốt hơn image nhỏ nhất lại không dùng được.

## 7. Các module và tài nguyên bị phân tích tĩnh bỏ sót

`jdeps` chủ yếu phân tích tham chiếu tĩnh, trong khi nhiều thư viện Java nạp lớp/provider **theo cấu hình, tên chuỗi hoặc `ServiceLoader`**.

| Nhu cầu runtime | Module/thành phần có thể cần | Tại sao phải thử thật? |
|---|---|---|
| Charset ngoài nhóm mặc định | `jdk.charsets` | Có thể chỉ dùng qua `Charset.forName(...)` tại runtime |
| Locale data quốc tế | `jdk.localedata` | Người dùng có thể yêu cầu locale không được dùng lúc compile |
| TLS/crypto nâng cao | `jdk.crypto.ec`, provider JCA/JCE thích hợp | Provider được chọn động; còn phụ thuộc truststore/CA |
| JDBC | `java.sql` **và** driver JAR/provider | `java.sql` không chứa driver JDBC bên thứ ba |
| XML, naming, logging | `java.xml`, `java.naming`, `java.logging` khi thực sự cần | Framework có thể khởi tạo bằng reflection |
| JFR và quan sát | `jdk.jfr`, `jdk.management` hoặc capability cần thiết | Runtime quá tối giản có thể gây khó khăn khi điều tra sự cố |
| Plugin, service loading | Module/JAR provider tương ứng | Không thể suy ra hết từ import trong một JAR |
| Mật mã hậu lượng tử Java 24+ | Provider/module thực tế chứa các thuật toán cần dùng | Cần kiểm tra ML-KEM/ML-DSA trên chính runtime image |

**Không sử dụng `--bind-services` theo phản xạ.** Option này đưa service provider modules và dependencies vào image, có thể tăng dung lượng mạnh; trên bản JDK dùng JEP 493, còn có khả năng vô tình kéo theo `jdk.jlink`, đụng giới hạn liên kết từ runtime image. Trước khi dùng, tham khảo các providers:

```bash
jlink --suggest-providers java.security.Provider
```

Chọn providers cần cho ứng dụng và thử nghiệm. `--bind-services` cũng không tự biến mọi JDBC driver JAR trên classpath thành module có trong image.

### Giữ locale thực sự cần

Nếu hệ thống có phạm vi locale rõ ràng, dùng `jdk.localedata` cùng `--include-locales`:

```bash
jlink --add-modules java.base,jdk.localedata \
      --include-locales=en,vi \
      --output build/runtime-locales
```

Đây là ví dụ **độc lập** về locale, không bắt buộc để chạy `RuntimeCheck`. Nếu triển khai đa quốc gia, phải kiểm thử ngày giờ, số, tiền tệ và văn bản thực tế; không cắt bớt locale, timezone hoặc security resources tùy tiện chỉ vì mục tiêu dung lượng.

## 8. Cập nhật runtime: trách nhiệm không tự chuyển cho host

Tài liệu `jlink` của Oracle nhấn mạnh rằng **người tạo custom runtime image phải chịu trách nhiệm cập nhật image đó**.

Nếu container chứa:

```text
service/
  app/app.jar
  runtime/bin/java
  runtime/lib/modules
  runtime/conf/security/
```

thì khi nhà cung cấp JDK phát hành bản vá, việc nâng JDK của **máy build hoặc host** không tự thay `runtime/lib/modules` trong artifact đã đóng gói. Ngay cả cập nhật base image cũng không thay JVM riêng được nhúng nếu không **relink** bằng JDK đã được vá.

Quy trình vận hành đúng:

```text
Security advisory / lịch nâng JDK
           |
           v
Chọn JDK được hỗ trợ và bản vá cụ thể
           |
           v
Build lại custom runtime bằng jlink
           |
           v
Kiểm tra phiên bản, modules, tính năng
           |
           v
Smoke/integration/TLS/locale/security tests
           |
           v
SBOM + provenance + ký/chốt artifact
           |
           v
Canary/rolling deployment và quan sát
           |
           v
Rollback đồng bộ app + runtime nếu lỗi
```

**Không yêu cầu source code phải đổi mới cập nhật runtime.** Một lỗi JDK được vá trong JVM, thư viện chuẩn, mã native hoặc bảo mật có thể đòi tạo lại image dù `app.jar` giữ nguyên.

### Trách nhiệm theo vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Lập trình viên** | Khai báo module/providers cần dùng và tạo integration tests chạy trên custom runtime |
| **Build/Release** | Khóa version/vendor JDK, lệnh jlink, checksum; tạo artifacts và container tái lập |
| **Security** | Theo dõi CVE/advisory của JDK, thư viện bên thứ ba, native và OS packages |
| **Operations/SRE** | Triển khai bản mới, theo dõi lỗi, latency, observability và rollback |
| **Chủ sản phẩm** | Quyết định cân bằng dung lượng, tính đầy đủ và chi phí bảo trì |

Dự án nhỏ vẫn phải có **người chịu trách nhiệm và lịch cập nhật rõ**, dù một người kiêm nhiều vai trò.
## 9. Xây pipeline CI/CD có thể truy xuất nguồn gốc runtime

Một runtime image nên được xem là **artifact phát hành bất biến**, gồm cả thông tin về **JDK đã dùng để liên kết**.

Ví dụ manifest do pipeline quản lý (không phải định dạng yêu cầu của `jlink`):

```text
application-version: 3.2.1
application-sha256: <hash-cua-app-va-dependencies>
jdk-vendor:        <vendor>
jdk-version-build: <java --version va build id>
target-platform:   linux/amd64
root-modules:      java.base,java.logging,java.net.http,jdk.charsets
jlink-options:     --strip-debug --no-header-files --no-man-pages ...
runtime-sha256:    <hash-cua-runtime-artifact>
```

### Các bước tối thiểu để build/rebuild an toàn

1. **Khóa JDK vendor, full version/build và platform** dùng để chạy `javac`, `jdeps`, `jlink`. Nếu dùng container, khóa digest của build image thay vì một tag có thể tự đổi.
2. **Build ứng dụng và dependencies**, chạy `jdeps` để chọn root modules ban đầu. Bổ sung từ cấu hình, reflection, providers, kiểm thử nghiệp vụ.
3. **Liên kết runtime image mới** với đúng flags, ghi danh sách modules thực tế qua `image/bin/java --list-modules`, lưu checksum và SBOM.
4. **Kiểm thử bằng chính image/bin/java**, tại platform đích, không dùng full JDK trên CI runner. Bao gồm smoke test, integration, TLS, JDBC, locale, charset, feature flags và capability quan sát.
5. **Quét security và ký artifact** gồm JDK modules, third-party JARs và native OS packages. Xác nhận đầy đủ bản JDK đã vá nằm trong output.
6. **Phát hành runtime và ứng dụng như một đơn vị**, giữ immutable identifiers để triển khai/canary/rollback đúng phiên bản đã test.
7. **Triển khai từng đợt**, theo dõi tỷ lệ lỗi, startup, memory, throughput và p95/p99. Khi regression, rollback **cặp runtime + app** đã biết chạy tốt.

### Vì sao chỉ sửa `JAVA_HOME` là chưa đủ?

Giả sử production gọi:

```bash
/app/runtime/bin/java -jar /app/app.jar
```

Nâng `JAVA_HOME` trên host **không thay executable** `/app/runtime/bin/java`. Cần tạo lại `/app/runtime` từ JDK đã được vá rồi phân phối lại artifact. Đó là lý do tổ chức có quy trình cập nhật JDK tập trung vẫn có thể bỏ sót các dịch vụ nhúng runtime tùy biến.

## 10. Đa nền tảng và thay đổi cross-linking trên JDK 26

Runtime image chứa launcher, VM và các thành phần native gắn với hệ điều hành, kiến trúc CPU và ABI. Nó **không phải JAR trung lập nền tảng**.

| Artifact | Có thể di chuyển giữa OS/CPU khác nhau? | Lưu ý |
|---|---|---|
| JAR bytecode Java | **Thường có thể**, nếu target JDK hỗ trợ class version/API | JNI và native dependencies có thể làm mất tính di động |
| Custom runtime Linux x86-64 | **Không chạy trực tiếp** trên Windows x64 | JVM/native libraries phụ thuộc OS |
| Custom runtime Linux x86-64 | **Không dùng nguyên** trên Linux ARM64 | Kiến trúc CPU khác |
| OCI image linux/amd64 | **Không tự trở thành** linux/arm64 | Phải tạo variant theo platform |
| `jlink` cross-linking | Có thể khi toolchain/source module thỏa điều kiện | Từ **JDK 26**, kiểm tra version/vendor nghiêm ngặt hơn |

Oracle công bố thay đổi trên **JDK 26**: khi dùng `jlink` để cross-linking, các **standard/JDK modules** đưa vào target phải **khớp chính xác phiên bản và vendor** của JDK chứa công cụ `jlink`. Trước đó công cụ có thể ít nghiêm ngặt hơn, nhưng việc trộn modules từ các JDK update/vendor khác nhau **không phải thực hành an toàn**.

Với CI/CD, nên build runtime riêng theo target platform bằng toolchain JDK tương ứng, rồi chạy integration tests trên đúng OS/architecture. Giữ tên/digest variant riêng, tránh dùng nhầm image `linux/amd64` cho `linux/arm64`.

## 11. “Chạy được” còn bao gồm cả khả năng vận hành

Ngoài smoke test, production phải đáp ứng nhiều yêu cầu khác:

| Tiêu chí | Câu hỏi kiểm định |
|---|---|
| **Chức năng** | Tất cả endpoint chính, data formats, DB, queue, scheduler, external services đều hoạt động? |
| **Quốc tế hóa** | Charset, tiếng Việt, locale, timezone và định dạng tiền tệ/ngày tháng có đúng? |
| **Bảo mật** | TLS handshake, truststore/CA, JCA/JCE providers, certificate rotation và ML-KEM/ML-DSA (nếu dùng) hoạt động? |
| **Quan sát** | JFR, logging, metrics, thread dump và JVM diagnostics phục vụ sự cố có đủ không? |
| **Tài nguyên** | Startup time, RSS/heap, GC, CPU, throughput và p95/p99 có tốt không? |
| **Khôi phục** | Có thể rollback đúng artifact runtime + app và giữ evidence để debug? |
| **Bảo trì** | Có SLA phát hiện/adopt bản vá JDK và relink/deploy runtime không? |
| **Chuỗi cung ứng** | Có SBOM, checksum, chữ ký, nguồn gốc JDK và thông tin OS packages không? |

Đừng tự cắt `jdk.jfr`, `jdk.management` hay provider bảo mật chỉ vì muốn giảm kích thước nếu đội vận hành còn cần chúng. **Mục tiêu không phải runtime nhỏ nhất tuyệt đối, mà là runtime nhỏ nhất vẫn bảo đảm đầy đủ chức năng, an toàn và khả năng duy trì.**

Để so sánh hiệu năng công bằng, dùng cùng JVM version, cùng JAR, flags quan trọng, CPU/RAM, đầu vào và số lần chạy. Nếu thay cả GC, JDK release và app trong một phép đo, không thể quy kết chênh lệch cho `jlink`.

## 12. Bảng lỗi thường gặp

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `jlink` không tìm thấy `java.base` | Module path sai, bản JDK thiếu JMOD và không bật link-from-runtime | Kiểm tra `jlink --help`, vendor/build và môi trường |
| Không có thư mục `jmods` nên nghi JDK hỏng | JEP 493 có thể đã được bật ở lúc build JDK | Xác nhận capability “Linking from run-time image enabled” |
| `--bind-services` làm image lớn hoặc lỗi liên quan `jdk.jlink` | Kéo theo nhiều provider/module hoặc ràng buộc JEP 493 | Chọn providers cần thiết, đọc thông báo và restriction |
| JAR chạy trên full JDK nhưng hỏng trong custom image | Thiếu module, driver, charset, crypto provider hoặc resource | Test bằng `image/bin/java`; bổ sung module rồi relink |
| `jdeps` cho quá ít module | Reflection, service discovery và config không nằm ở static references | Phân tích runtime requirements, chạy integration tests |
| HTTP chạy nhưng HTTPS lỗi | Thiếu crypto provider, truststore/CA hoặc TLS config | Thử TLS handshake thực, rà `jdk.crypto.ec` và certificate chain |
| Charset, locale sai | Thiếu `jdk.charsets`/`jdk.localedata` | Rebuild với modules cần và kiểm thử dữ liệu thật |
| Cảnh báo `--compress=2` deprecated trên JDK mới | JDK 27 ưu tiên `zip-N` | Dùng `--compress=zip-6` và đo lại |
| Host cập nhật JDK nhưng app vẫn chạy JVM cũ | Runtime image đóng gói riêng có `bin/java` riêng | Relink bằng bản vá mới và redeploy |
| Cross-link bị từ chối từ Java 26 | Tool và standard/JDK module khác vendor/version | Sử dụng toolchain/module có phiên bản tương thích chính xác |
| Custom image không có `javac` | Image được tạo để chạy, không phải full JDK | Compile trong build stage |
| OCI image không giảm theo tỷ lệ runtime folder | Base image, JARs, native libs, config và layer compression | Đo image artifact thực và so cùng baseline |

## 13. Bài tập, câu hỏi và checklist

### Bài tập

1. Chạy `RuntimeCheck` trên full JDK 24; xem output và các modules mà `jdeps --print-module-deps` tìm ra.
2. Tạo `runtime-default` và `runtime-compact`, ghi dung lượng thực của **hai runtime images** và **full JDK**; giải thích vì sao không có một con số MB cố định.
3. Chạy chế độ `extended` khi chưa có `jdk.charsets`; quan sát lỗi (nếu xảy ra) rồi relink với module này.
4. Dùng `jlink --help` để xác định JDK có bật JEP 493 hay không. Vì sao thiếu `jmods` có thể là hành vi hợp lệ?
5. Trên JDK 27, thử `--compress=zip-6` và so sánh với cách nén JDK 24. Vì sao nên ưu tiên cú pháp còn được khuyến nghị?
6. Với một dịch vụ triển khai Linux/amd64 và Linux/arm64, hãy thiết kế một pipeline xây **hai custom runtime images** từ cùng một JAR portable.
7. Nhà cung cấp phát hành security update JDK trong khi mã ứng dụng không đổi. Viết quy trình relink, test, SBOM, deployment và rollback.
8. Đề xuất checklist điều tra khi HTTPS hoạt động trên full JDK nhưng lỗi trên image: provider, truststore, certificate chain, TLS và modules.
9. Làm thế nào CI phát hiện vô tình deploy image đã build từ JDK cũ? Nêu cách đối chiếu full build number, vendor, checksum và manifest.

### Checklist hoàn thành

- [ ] Hiểu sự khác nhau giữa full JDK, runtime image và gói triển khai.
- [ ] Biết `jlink --add-modules` liên kết cả các module phụ thuộc bắc cầu.
- [ ] Biết dùng `jdeps` và giới hạn **phân tích tĩnh** của công cụ.
- [ ] Tạo/đo được hai runtime images trên JDK 24.
- [ ] Luôn chạy thử ứng dụng bằng **image/bin/java**.
- [ ] Nhận diện modules như `jdk.charsets`, `jdk.localedata`, `jdk.crypto.ec`, `jdk.jfr` có thể cần cho production.
- [ ] Phân biệt JEP 493 **giảm dung lượng bản phân phối JDK** với tối ưu kích thước **custom runtime**.
- [ ] Biết JEP 493 được bật lúc **build JDK**, không mặc định ở mọi vendor Java 24.
- [ ] Biết JDK 27 ưu tiên `--compress=zip-N`, JDK 26 siết version/vendor khi cross-link.
- [ ] Biết người tạo runtime phải **chủ động cập nhật bản vá**, không dựa vào JDK trên host.
- [ ] Có pipeline relink → kiểm thử → SBOM → phát hành → canary → rollback.
- [ ] Đánh giá dung lượng **cùng với** tính đúng, bảo mật và khả năng chẩn đoán.

## Tài liệu chính thức và tham khảo có giá trị hiện hành

1. [Oracle JDK 24 — The `jlink` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): root modules, `--compress=2`, `--strip-debug`, `--bind-services` và trách nhiệm cập nhật.
2. [Oracle JDK 27 — The `jlink` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): cú pháp nén `--compress=zip-N`, đánh dấu deprecated của `0/1/2`.
3. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): linking from runtime, build-time configuration và các hạn chế.
4. [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): ví dụ vendor bật JEP, kích thước archive/installed JDK và giới hạn `jdk.jlink`.
5. [Oracle JDK 24 — The `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--print-module-deps`, phân tích phụ thuộc tĩnh.
6. [Oracle JDK 26 — Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): stricter version/vendor checking của `jlink` cross-linking.
7. [dev.java — Jlink](https://dev.java/learn/jvm/tools/core/jlink/): khái niệm module closure và liên kết runtime image.
8. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): kiểm tra launcher, version và module availability.
