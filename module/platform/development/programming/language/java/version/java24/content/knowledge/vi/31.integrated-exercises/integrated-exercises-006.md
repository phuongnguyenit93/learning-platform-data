# Thiết kế thí nghiệm startup với AOT cache và runtime image liên kết bằng `jlink`

> **Chương:** Thực hành tổng hợp Java 24  
> **Module:** `JAVA_VERSION_JAVA24` — phát triển ứng dụng trên JDK mới, đánh giá khả năng chuẩn và cơ chế phụ thuộc phiên bản (Stream Gatherers, Class-File API, virtual threads, AOT, mật mã hậu lượng tử), lựa chọn cách kiểm thử và nâng cấp phù hợp.  
> **Mốc đối chiếu:** 29/11/2026. Bài thực hành dựa trên **JDK 24 / JEP 483** và đối chiếu **JDK 25 / JEP 514, 515**, **JDK 26 / JEP 516**, tài liệu Java/JLink **JDK 27**. Chỉ khuyến nghị workflow AOT còn được hỗ trợ, không xem tùy chọn cũ là mặc định chung của mọi bản JDK. **Bài thuộc bước biên soạn STEP 4:** lệnh và source là tài liệu thực hành, chưa chạy benchmark trên máy thật.

## 1. Bài toán thực hành và câu hỏi nghiên cứu

Một nhóm phát triển triển khai Java microservice có thời gian khởi động đáng kể vì khởi tạo framework, cấu hình, xử lý XML, regex, loggers và các nhà cung cấp mật mã. Nhóm muốn biết hai kỹ thuật có giúp giảm startup và chi phí triển khai hay không:

- **AOT cache** của HotSpot, xuất hiện trong **JDK 24**: sử dụng một lần chạy **training** để lưu thông tin có thể tái sử dụng, giảm công việc khởi tạo/nạp và liên kết lớp khi process mới bắt đầu.
- **`jlink` custom runtime image**: liên kết **những Java/JDK modules cần thiết và các dependencies** thành một thư mục runtime có `bin/java` của **OS/CPU cụ thể**, thay vì phân phối toàn bộ JDK.

**Đề bài trực tiếp:** *Thiết kế thí nghiệm startup với AOT cache và image liên kết bằng jlink*. Điều cần trả lời bằng số liệu không phải “AOT có nhanh hơn không?” một cách chung chung, mà là:

1. Trong **cùng JDK vendor/build, OS/CPU, GC, app version**, AOT cache thay đổi thời gian khởi động bao nhiêu?
2. `jlink` image, **khi tắt AOT**, có khác full JDK về startup/footprint không?
3. Khi kết hợp `jlink + AOT`, lợi ích có cộng dồn không? Cache phải tạo thế nào để thực sự tương thích image?
4. Thay đổi AOT cache có ảnh hưởng **CPU, peak RSS, startup variance, thời gian tới trạng thái sẵn sàng** và kích thước artifact không?
5. Có bằng chứng **cache đã được load**, hay JVM âm thầm fallback về đường không AOT?
6. Kết quả có đổi khi **training workload** ít/đủ đại diện, khi **filesystem cache** nóng/lạnh, đổi JDK/OS/CPU hoặc bản ứng dụng không?

Thí nghiệm có **bốn nhóm chính** trên **một JDK release** và một nền tảng, cộng hai nhóm *default* để đối chiếu vận hành thực.

### 1.1. Không nhầm ba khái niệm

| Khái niệm | Là gì? | Điều nó **không** phải |
|---|---|---|
| **AOT cache** | Artifact ứng dụng `.aot` tạo từ training, giúp HotSpot tái sử dụng kết quả chuẩn bị trước. | **Không** phải native executable biên dịch toàn bộ Java thành mã máy; không bảo đảm startup luôn nhanh hơn. |
| **`jlink` image** | Thư mục runtime chứa JVM và các modules được chọn (thêm launcher nếu cấu hình). | **Không** phải GraalVM Native Image; không tự tạo AOT cache cho application nếu chỉ dùng `jlink`. |
| **CDS / AppCDS** | Chia sẻ metadata/lớp từ archive, là cơ sở lịch sử cho tiến hóa AOT. | `jlink --generate-cds-archive` **không tương đương** training AOT cache theo JEP 483. |

**Lưu ý tính áp dụng:** `java.lang.foreign`, `Stream.gather(...)`, Class-File API và các API Java 24 khác có thể có mặt trong ứng dụng thật; nhưng thí nghiệm startup **không đòi dùng các tính năng đó**. Ta cố ý dùng một ứng dụng **modular Java chuẩn, không dependency bên ngoài** để đo riêng tác động của AOT và `jlink`, sau đó mở rộng cho framework/service thực tế.

## 2. Mốc phiên bản: Java 24 khác Java 25–27 như thế nào?

| JDK | Cải tiến AOT chủ yếu | Cách tạo cache phù hợp |
|---|---|---|
| **JDK 24** | **[JEP 483](https://openjdk.org/jeps/483): Ahead-of-Time Class Loading & Linking** — AOT cache có lớp và heap objects có thể chuẩn bị trước. | **Hai lệnh/phases:** `-XX:AOTMode=record -XX:AOTConfiguration=...`; sau đó `-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`. |
| **JDK 25** | **[JEP 514](https://openjdk.org/jeps/514): AOT Command-Line Ergonomics**; **[JEP 515](https://openjdk.org/jeps/515): AOT Method Profiling** để hỗ trợ warmup/JIT. | Có thể dùng **`-XX:AOTCacheOutput=app.aot`** một lần gọi launcher (nội bộ vẫn có training/assembly). |
| **JDK 26** | **[JEP 516](https://openjdk.org/jeps/516): AOT Object Caching with Any GC**, bao gồm ZGC. | Workflow JDK 25+ tiếp tục được hỗ trợ, thêm lợi ích heap-object cache trên nhiều GC. |
| **JDK 27** | Tiếp tục các cơ chế AOT trước đó, trong JDK có thêm nhiều tối ưu JVM/GC; **`AOTMode=required`** là fail-fast mode được tài liệu ưu tiên hơn alias `on`. | `-XX:AOTCacheOutput=...` để train/create, `-XX:AOTCache=...` để chạy, `-XX:AOTMode=required` chỉ cho validation. |

**Ranh giới quan trọng:**

- **JDK 24 không có workflow một lệnh `-XX:AOTCacheOutput` của JEP 514.** Không copy hướng dẫn JDK 25 rồi khẳng định chạy trên JDK 24.
- `-XX:AOTMode=on` là **fail-fast mode trong JDK 24**. **JDK 27** có tên **`required`** và mô tả `on` là alias **không được khuyến nghị dùng cho code mới**. Mẫu dưới đây dùng cách ghi phù hợp release.
- **JDK 25/JEP 515** thêm *method profiling*, **không** đồng nghĩa JDK 24 đã lưu mã máy đã JIT compile của app trong cache.
- **JDK 26/JEP 516** bổ sung khả năng dùng AOT heap-object optimizations với tất cả GCs; **không** suy ra cache sinh trên JDK 24 có thể chuyển nguyên vẹn sang JDK 26/27.
- Các `-XX:` options là **HotSpot-specific**: không được mặc định hỗ trợ trong mọi JVM vendor/implementation hoặc bản tùy biến.

Tài liệu gốc: [Oracle java command JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle java command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle JDK 26 significant changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html).

## 3. Thiết kế thực nghiệm 2 × 2: runtime × AOT

Giữ **một JDK build cụ thể** cho một lần chạy thí nghiệm (ví dụ JDK 24 update hoặc JDK 27 update). Biến độc lập:

- **Runtime:** full JDK `$JDK/bin/java` hoặc custom image `image-lab/bin/java` từ **cùng JDK** bằng `jlink`.
- **Cache:** không dùng AOT (`-XX:AOTMode=off`) hoặc sử dụng AOT cache **riêng** đã training cho runtime này.

| Mã nhóm | Runtime | App AOT | Ý nghĩa |
|---|---|---|---|
| **F0 — Full / Off** | Full JDK | Tắt bằng `-XX:AOTMode=off` | Baseline tách riêng ảnh hưởng AOT/CDS. |
| **F1 — Full / AOT** | Full JDK | `full.aot`, train bằng full JDK | Mức cải thiện từ app AOT trên full runtime. |
| **L0 — Linked / Off** | `jlink` image | Tắt bằng `-XX:AOTMode=off` | Tác động riêng của runtime được liên kết. |
| **L1 — Linked / AOT** | `jlink` image | `linked.aot`, train bằng đúng linked image | Hiệu quả kết hợp `jlink` + app AOT. |
| **F-default** | Full JDK | Không truyền AOT flags | Baseline ứng dụng **thực tế**: JDK có thể dùng CDS/AOT archive mặc định. |
| **L-default** | Linked image | Không truyền AOT flags | Xem những default archives sẵn có của image đã xây. |

**Vì sao cần thêm hai nhóm default?** `-XX:AOTMode=off` có thể làm cả AOT/CDS optimizations mặc định **không được sử dụng**. Nếu chỉ so F0 với F1, một phần lợi ích là do F0 đã tắt tối ưu vốn có ở cấu hình vận hành thông thường. Bốn nhóm F0/F1/L0/L1 để kiểm soát biến; hai nhóm *default* giúp trả lời “từ cách chạy hiện tại sang AOT thì có lợi gì?”.

### 3.1. Mô hình pipeline

```mermaid
flowchart TD
    A["Một bộ source và bản JDK chính xác"] --> B["javac -> modular JAR"]
    A --> C["jlink -> custom runtime"]
    B --> D["F0: Full JDK, AOT off"]
    B --> E["F1: Full JDK + full.aot"]
    C --> F["L0: Linked runtime, AOT off"]
    C --> G["L1: Linked runtime + linked.aot"]
    B --> H["Train/create full.aot trên Full JDK"]
    C --> I["Train/create linked.aot trên Linked JVM"]
    H --> E
    I --> G
    D --> J["Benchmark: wall, CPU, RSS, ready, size"]
    E --> J
    F --> J
    G --> J
```

**Không lấy `full.aot` tạo trên full JDK rồi đổi đường dẫn java thành `image-lab/bin/java`** mà mặc nhiên kết luận cache sẽ được dùng. AOT cache gắn với **JDK build/runtime image, application launch configuration, OS và CPU**; thay đổi module graph/image/JVM options có thể làm cache không tương thích. Mỗi nhóm AOT cần **training + assembly + xác minh load** riêng.

## 4. Quy tắc giữ biến trước khi bắt đầu

Để số liệu đáng tin, cần khóa ít nhất các yếu tố:

| Yếu tố | Cách kiểm soát | Vì sao |
|---|---|---|
| **JDK vendor/build** | Ghi output `java -version`, image digest, build patch. | Cải tiến JIT/GC/AOT giữa các releases có thể thay đổi kết quả. |
| **OS/CPU** | Cùng host/CPU microarchitecture, kernel, architecture, CPU frequency policy. | Cache không portable giữa OS/CPU; hardware tác động startup. |
| **JVM flags** | Cùng `-Xms/-Xmx`, collector, module options, logging flags (trừ biến được nghiên cứu). | Heap, GC, CDS/AOT và module graph ảnh hưởng khởi động. |
| **App artifact** | Cùng SHA-256 của `mlib/lab.startup.jar`, cùng dữ liệu/config. | Sửa bytecode/resource có thể làm cache không còn tương thích. |
| **Training workload** | Nạp cùng feature paths, giống môi trường chạy thật trong mỗi runtime. | Cache chỉ có ích cho code/class/object paths đã được warmup/record. |
| **Filesystem cache** | Tách phép đo **warm page cache** và **cold-ish** nếu thiết kế được. | Đọc modules/archive thường chịu ảnh hưởng OS page cache. |
| **Machine load** | Hạn chế container khác, cron, download/build đồng thời, CPU thermal throttling. | Số đo thấp hơn/cao hơn không do JDK. |
| **Process lifetime** | Với lab dùng app **in READY và thoát ngay**; với service thật đo tới health readiness. | `/usr/bin/time` đo toàn process, không trực tiếp đo readiness. |
| **Repetitions** | Ít nhất 20–30 lần đo mỗi nhóm, xen kẽ thứ tự. | Một lần chạy bị nhiễu không đủ kết luận p50/p95. |

**Không ghép số đo JDK 24 và JDK 27 vào cùng một nhóm F0/F1**. Làm **một bảng 2×2 cho từng JDK**; so sánh giữa hai bảng chỉ là đánh giá **toàn bộ thay đổi JVM**, không phải chỉ riêng AOT.

## 5. Chuẩn bị môi trường và cấu trúc dự án thực hành

Các lệnh bên dưới sử dụng **Bash trên Linux**; cần GNU `/usr/bin/time` cho phần đo chi tiết. Với macOS/Windows, cú pháp module path, utilities và cách lấy CPU/RSS khác; có ví dụ PowerShell riêng ở phần sau.

Yêu cầu:

- **JDK 24+ 64-bit** hỗ trợ HotSpot AOT, có đầy đủ công cụ `javac`, `jar` và `jlink`.
- Biết chính xác `JAVA_HOME` trỏ tới JDK đang thử nghiệm; không trộn `jlink` của JDK 27 với `java` của JDK 24.
- Một thư mục làm việc **mới** dành riêng lab, không có artifact cũ; tệp `.aot` không được reuse từ lần thử khác.
- CPU, RAM, disk và quyền ghi để tạo `mlib`, `image-lab`, `build`, `results`.
- Không cần internet, Maven, Gradle hay framework khác để chạy mã Java mẫu.

Tạo cấu trúc trên **máy thực hành của người học**:

```bash
mkdir -p startup-lab/src/lab.startup/lab/startup
cd startup-lab
mkdir -p mods mlib build results

# Dùng một JDK cho toàn bộ lab, kiểm tra trước:
export JDK="$JAVA_HOME"
"$JDK/bin/java" -version
"$JDK/bin/javac" -version
"$JDK/bin/jlink" --version
```

Kết quả cây file sau khi người học tạo sources và chạy các bước:

```text
startup-lab/
  src/
    lab.startup/
      module-info.java
      lab/startup/Main.java
  mods/                       # classes đã biên dịch
  mlib/lab.startup.jar        # modular JAR được dùng bởi Full JDK
  image-lab/                  # runtime do jlink tạo
  build/
    full.aotconfig
    full.aot
    linked.aotconfig
    linked.aot
  results/                    # log và CSV mẫu đo
```

**Không ghi source mẫu vào module kiến thức này.** Các file `Main.java`, `module-info.java`, JAR, image và cache được liệt kê chỉ là **artifact do người học tự tạo** khi làm bài, không phải thay đổi workspace trong bước biên soạn Markdown.

## 6. Ứng dụng Java mẫu: modular startup workload có thể kiểm tra kết quả

Ta mô phỏng ba nhóm công việc startup thường gặp: đọc XML config, chuẩn hóa/bộ lọc chuỗi và tính checksum SHA-256. Các tác vụ buộc JVM nạp nhiều lớp thư viện, nhưng kết quả đầu ra **ổn định** để so tính đúng giữa bốn nhóm.

File `src/lab.startup/module-info.java`:

```java
module lab.startup {
    requires java.xml;
    requires java.logging;
}
```

File `src/lab.startup/lab/startup/Main.java`:

```java
package lab.startup;

import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.HexFormat;
import java.util.Locale;
import java.util.logging.Logger;
import java.util.regex.Pattern;
import java.util.stream.IntStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

public final class Main {
    private static final Logger LOG =
            Logger.getLogger(Main.class.getName());

    private static int configWorkers() throws Exception {
        String xml = "<application><workers>240</workers></application>";
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        var doc = factory.newDocumentBuilder()
                .parse(new InputSource(new StringReader(xml)));
        return Integer.parseInt(
                doc.getElementsByTagName("workers")
                        .item(0).getTextContent());
    }

    private static long prepareRoutes(int count) {
        Pattern route = Pattern.compile("route-([0-9]{3})");
        return IntStream.range(0, count)
                .mapToObj(i -> String.format(
                        Locale.ROOT, "route-%03d", i))
                .filter(value -> route.matcher(value).matches())
                .mapToLong(value ->
                        Long.parseLong(value.substring("route-".length())))
                .sum();
    }

    public static void main(String[] args) throws Exception {
        // Chỉ tính từ lúc vào main(), KHÔNG gồm thời gian JVM startup.
        long mainStart = System.nanoTime();

        int workers = configWorkers();
        long checksumInput = prepareRoutes(workers);
        String timestamp = DateTimeFormatter.ISO_INSTANT.format(
                Instant.parse("2026-09-01T00:00:00Z"));

        byte[] bytes = ("v1|" + workers + "|" + checksumInput
                + "|" + timestamp).getBytes(StandardCharsets.UTF_8);
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));

        LOG.fine("Startup workflow complete");
        double mainMs =
                (System.nanoTime() - mainStart) / 1_000_000.0;

        System.out.printf(Locale.ROOT,
                "READY checksum=%s main_ms=%.3f%n", digest, mainMs);
    }
}
```

**Tại sao thiết kế như vậy?**

- `module-info.java` khiến ứng dụng là **named module**, tương thích với `jlink --add-modules lab.startup`.
- `java.xml`, `java.logging` là các dependencies tường minh; `java.base` luôn được đọc ngầm.
- XML không dùng external entities/DTD, có `FEATURE_SECURE_PROCESSING`; tránh biến demo startup thành ví dụ xử lý XML không an toàn.
- `SHA-256` tính theo dữ liệu cố định để chứng minh bốn đường chạy tạo **cùng checksum**; không dùng random network/files.
- Chỉ in **một dòng READY** ở gần cuối process. Điều này cho phép GNU time đo **startup + xử lý + exit** gần với readiness, **nhưng không phải phép đo time-to-ready chính xác cho service sống lâu**.
- `main_ms` chỉ là **thời gian trong main**: không bao gồm khởi động JVM, bootstrap, module resolution, phần lớn class loading trước main. **Không thay nó cho external wall-clock metric**.

**Không kỳ vọng tốc độ tăng “khủng” từ chương trình nhỏ này.** Nó là **control example** để chạy đúng workflow AOT + `jlink`. Với service thật, startup thường gồm nhiều dependencies và I/O; sau khi kiểm chứng lab nhỏ, lặp lại thiết kế trên workload đại diện.

### 6.1. Biên dịch và đóng gói module

```bash
# Lệnh dùng cho JDK 24+; mỗi lần đổi JDK hãy clean mods/mlib.
"$JDK/bin/javac" --release 24 \
  --module-source-path src -d mods -m lab.startup

"$JDK/bin/jar" --create \
  --file mlib/lab.startup.jar \
  --main-class lab.startup.Main \
  -C mods/lab.startup .

# Xem module descriptor trong JAR:
"$JDK/bin/jar" --describe-module \
  --file mlib/lab.startup.jar

# Chạy bằng Full JDK; chưa thêm AOT cache do app tự tạo:
"$JDK/bin/java" --module-path mlib \
  --module lab.startup/lab.startup.Main
```

Kiểm tra đầu ra bắt đầu bằng `READY checksum=`; hash phải **giữ nguyên** qua mọi biến thể (trừ khi thay source/dữ liệu). Giá trị `main_ms` phụ thuộc host, không dùng một con số cố định để assert.

## 7. Liên kết custom runtime image bằng `jlink`

`jlink` là công cụ **chuẩn của JDK** để liên kết modules và dependencies của chúng thành một **custom runtime image**. Vì app có module descriptor, có thể đóng gói **chính app module** trong image, đồng thời tạo launcher `startup`.

```bash
# Đảm bảo image-lab chưa tồn tại khi gọi jlink.
"$JDK/bin/jlink" \
  --module-path "$JDK/jmods:mlib" \
  --add-modules lab.startup \
  --launcher startup=lab.startup/lab.startup.Main \
  --output image-lab

# Xem image và chạy cùng app module:
./image-lab/bin/java --version
./image-lab/bin/java --list-modules
./image-lab/bin/java \
  --module lab.startup/lab.startup.Main

# Launcher do jlink tạo:
./image-lab/bin/startup
```

**Lưu ý về đường dẫn:** `:` là dấu ngăn cách **module path Linux/macOS**; Windows dùng `;`. Thư mục `$JDK/jmods` yêu cầu bản **JDK**, không phải JRE tối giản. Khi `jlink` đã gom module vào image, **không phải truyền lại `--module-path mlib`** để chạy `lab.startup`.

**Không thêm tùy chọn nén/strip ngay ở thí nghiệm đầu tiên.** Trước hết so *full JDK vs jlink module subset*; sau đó có thể tạo một image khác với `--strip-debug --compress=zip-6 --no-header-files --no-man-pages` để đo trade-off giữa disk size và startup. Trộn nhiều tùy chọn ngay từ đầu làm thí nghiệm khó suy luận.

### 7.1. `jlink` giúp gì và có giới hạn gì?

- Lợi ích chính của `jlink` thường là **giảm kích thước runtime được phân phối**, loại công cụ/modules không dùng và kiểm soát tập modules. Startup có thể được cải thiện hoặc không, tùy app và filesystem/OS.
- Custom image chứa **JVM native binaries**, nên **không portable** giữa Windows/Linux hay x64/AArch64. Phải xây bằng JDK/artifacts cho OS/CPU mục tiêu và chạy integration tests.
- Với app thật, `ServiceLoader`/crypto providers, locale, charsets, reflection, JNI/FFM, agents, logging, TLS và resources có thể đòi **modules không thấy qua chỉ `requires` trong source**. Cần `jdeps --print-module-deps`, `jlink --suggest-providers` hoặc `--bind-services` và integration tests theo nhu cầu.
- `jlink` không giải quyết vấn đề **thư viện bên ngoài automatic module không link được** trong mọi hoàn cảnh. Một framework/classpath app có thể chọn **custom runtime chứa JDK modules + JAR/dependencies phân phối riêng**, không ép toàn bộ thành JPMS mà chưa kiểm thử.
- Ưu tiên **cùng JDK build, OS/CPU và module set ổn định**. Đổi image hoặc cấu hình modules → xem AOT cache cũ là chưa được xác minh và nên train/create lại.

### 7.2. Kích thước image không đồng nghĩa kích thước deployment cuối

```bash
# Linux/macOS, có thể so dung lượng JDK gốc và custom runtime:
du -sh "$JDK" image-lab mlib

# Sau khi tạo AOT caches ở phần sau:
du -h build/*.aot
```

Tính **đầy đủ** disk cost của **JAR + linked image + AOT cache + config/resources + native libs**. Nếu app module **đã nằm trong image-lab**, không cộng thêm JAR y hệt vào tổng image trừ khi chính deployment có copy duplicate. File `.aotconfig` phục vụ build/training; thường không cần ship vào production.

## 8. JDK 24: tạo hai AOT caches độc lập theo workflow JEP 483

**Đây là đoạn lệnh dành riêng JDK 24.** Trước khi chạy, xác minh:

```bash
"$JDK/bin/java" -version
./image-lab/bin/java -version
```

Cả hai phải thuộc **JDK 24 cùng build** (image được link từ đúng `$JDK`). Trên JDK 25–27 vẫn có thể giữ workflow ba pha, nhưng phần tiếp theo trình bày cách tạo ngắn hơn.

### 8.1. F1 — Train + create bằng Full JDK

**Training (ứng dụng thật sự chạy):**

```bash
"$JDK/bin/java" \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/full.aotconfig \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

**Assembly (ứng dụng không thực thi logic startup một lần nữa):**

```bash
"$JDK/bin/java" \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/full.aotconfig \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

**Chạy app bằng cache:**

```bash
"$JDK/bin/java" \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

Sau các lệnh này, kiểm tra `build/full.aotconfig` và `build/full.aot` tồn tại, không rỗng. Đừng nhầm **`record`** với kết quả benchmark: nó là **lần chạy training** có chi phí ghi cache/config, **không được đưa vào tập dữ liệu startup production**.

### 8.2. L1 — Train + create bằng JVM bên trong jlink image

**Tất cả phases** phải chạy với **`./image-lab/bin/java`**, vì AOT cache này dành cho image liên kết.

```bash
# Training:
./image-lab/bin/java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/linked.aotconfig \
  --module lab.startup/lab.startup.Main

# Assembly:
./image-lab/bin/java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/linked.aotconfig \
  -XX:AOTCache=build/linked.aot \
  --module lab.startup/lab.startup.Main

# Deployment:
./image-lab/bin/java \
  -XX:AOTCache=build/linked.aot \
  --module lab.startup/lab.startup.Main
```

**Tại sao không tạo chung một cache?** Full JDK và custom image có **bộ JDK modules/paths và cấu hình JVM khác**. Dù source Java giống nhau, AOT cache có ràng buộc với environment khi training/assembly. Tốt nhất là **có cache riêng** và **thử fail-fast** để khẳng định cache của từng runtime được load đúng.

### 8.3. Kiểm tra đã dùng cache thật trên JDK 24

```bash
# Fail-fast: một cache không tương thích sẽ khiến JVM exit,
# thay vì chạy âm thầm không có app AOT optimization.
"$JDK/bin/java" \
  -XX:AOTMode=on \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main

# Đọc log về CDS/AOT:
"$JDK/bin/java" \
  -Xlog:cds=info \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

Trong **JDK 24**, `AOTMode=auto` có thể fallback khi cache không dùng được; `AOTMode=on` giúp **test fail-fast**, còn `-Xlog:cds` cung cấp chẩn đoán. Ở **JDK 27** hãy dùng `required` như phần sau. **Không dùng fail-fast mode một cách máy móc trong production** nếu môi trường có thể thêm JVMTI agents/options không tương thích; production thường nên dùng `auto` và theo dõi **cache hit/usage**, không chỉ startup success.

## 9. JDK 25–27: AOTCacheOutput rút ngắn bước tạo cache

Từ **JDK 25/JEP 514**, có thể yêu cầu JVM **training + assembly** trong một lệnh launcher:

```bash
# Phải dùng JDK 25+, không áp dụng lệnh này cho JDK 24.
"$JDK/bin/java" \
  -XX:AOTCacheOutput=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main

# Linked image, cũng sinh cache riêng:
./image-lab/bin/java \
  -XX:AOTCacheOutput=build/linked.aot \
  --module lab.startup/lab.startup.Main

# Các lệnh chạy production về cơ bản không đổi:
"$JDK/bin/java" -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main

./image-lab/bin/java -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main
```

**Một dòng lệnh không đồng nghĩa một JVM process.** JEP 514 thực hiện training và có **subprocess assembly** khi ứng dụng kết thúc; phải chừa **CPU/RAM/disk budget** cho quy trình tạo cache. Với môi trường RAM thấp, workflow `record → create` riêng ở **JDK 25–27 vẫn hợp lý** để tạo cache trong builder có tài nguyên phù hợp.

**Giới hạn production:** `AOTCacheOutput` thuộc **build/training pipeline**, không đặt trong launcher production để tạo lại cache mỗi lần service khởi động. File `.aot` cần được tạo trước, đóng gói cùng app/runtime và giữ quyền truy cập file phù hợp.

### 9.1. JDK 27: fail-fast với tên mode hiện hành

```bash
# JDK 27: dùng 'required' khi kiểm tra tương thích cache.
"$JDK/bin/java" \
  -XX:AOTMode=required \
  -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main

./image-lab/bin/java \
  -XX:AOTMode=required \
  -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main

# Chẩn đoán cache bằng unified logging:
"$JDK/bin/java" -Xlog:aot=info \
  -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main
```

Theo [Oracle java command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), `AOTMode=on` hiện là **alias** của `required` và **không khuyến nghị** dùng cho code/config mới vì có thể bị deprecated/removed về sau. `auto` là đường production có khả năng fallback nhưng **cần giám sát**; `required` là **công cụ xác minh/fail-fast** trong CI.

**Kiểm tra log tag theo release:** `-Xlog:cds` là ví dụ chuẩn trong tài liệu JDK 24, `-Xlog:aot` được ghi cho JDK hiện hành; nếu distro khác hỗ trợ tags khác, kiểm tra `java -Xlog:help` trước khi xây parser. Không suy ra **READY** nghĩa là cache đã được load.

## 10. Thử tương thích cache trước khi benchmark

### 10.1. Ràng buộc giữa training và production

Theo Java launcher specification, cache thường gắn với:

- **Ứng dụng:** classpath/JAR/module path, module graph, bytecode và tài nguyên nhất quán.
- **JDK release và HotSpot implementation**: mỗi lần thay bản JDK/vendor/build phải **tái tạo cache rồi kiểm thử**, không ép reuse.
- **Hệ điều hành và CPU architecture**: cache Linux x64 **không portable** sang Windows x64, Linux ARM64 hoặc image native khác.
- **JVM options**: một số flags thay đổi class linking/module graph/JVMTI class-file hooks hoặc instrumentation có thể làm AOT class linking không phù hợp.
- **AOTClassLinking**: được bật tự động khi dùng `-XX:AOTMode` theo tài liệu, tăng tối ưu nhưng cũng kéo theo giới hạn compatibility; cần đối chiếu JEP 483 nếu runtime có agents/patch-module/custom loaders.

**Không dựa vào ngày build hoặc tên file `app.aot` để quyết định cache tương thích.** Đưa vào metadata: JDK version, vendor, OS/arch, module/application digest, launcher options, image digest và training scenario.

### 10.2. Các negative tests an toàn

| Case | Cách thử | Kết quả mong đợi |
|---|---|---|
| **Cache không tồn tại** | Chạy `AOTMode=on` (JDK24) hoặc `required` (JDK27) với path không có file. | **Fail-fast** thay vì tạo kết quả benchmark AOT giả. |
| **Cache khác image** | Thử `linked.aot` trên full JDK ở mode fail-fast (chỉ staging). | Có thể bị từ chối; **nếu được nhận cũng không được mặc định coi là thiết kế portable**. |
| **Đổi JDK 24 → 27** | Mang cache của JDK24 sang JDK27 và thử fail-fast. | **Không được dùng lại**: rebuild cache. |
| **Đổi module/JAR** | Sửa app hoặc module dependencies rồi thử cache cũ. | Treat cache as stale; rebuild cho bản mới. |
| **Agent/JVMTI injection** | Thêm agent theo môi trường production thực tế. | Có thể không tương thích; xử lý theo JEP483, ghi nhận fallback/không fallback. |
| **Cờ `auto`** | Truyền cache invalid cùng logging. | App có thể vẫn chạy **không dùng app AOT**, phải phát hiện từ logs. |

**Không bắt mọi AOT incompatibility thành "Bug HotSpot"**. AOT cache là một tối ưu có điều kiện, không phải hợp đồng buộc tất cả VM options/module layouts tương thích. Ngược lại, **không coi startup “đã READY” là bằng chứng cache có hiệu lực**.

## 11. Chạy benchmark startup lặp lại: đo từ process launch

Đối với chương trình lab **in READY rồi thoát**, ta dùng **GNU time** đo:

- `elapsed_s`: wall-clock time **từ khi process bắt đầu tới khi kết thúc**, bao gồm JVM/bootstrap, app work và process shutdown.
- `user_s`, `sys_s`: CPU time user/system của process, hữu ích khi kết hợp tải máy và CPU quotas.
- `max_rss_kb`: peak resident set size theo GNU time trên **Linux**; không bằng Java heap `-Xmx` và không phải metric chuẩn hóa đồng nhất trên mọi OS.
- `main_ms` in bởi ứng dụng: **thời gian bên trong main**, không tính JVM initialization; chỉ là chỉ số bổ trợ.

**Không dùng `time java ...` với app server chạy mãi** rồi gọi đó là startup latency. Với service thật, đo **từ khi launcher bắt đầu tới khi health/readiness endpoint trả trạng thái hợp lệ**, kết hợp logs/metrics của orchestrator. Nếu server không thoát, `/usr/bin/time` đo thời lượng sống của process chứ không phải thời gian sẵn sàng.

### 11.1. Thử một lần để kiểm tra công cụ

```bash
# Dành cho Linux có GNU /usr/bin/time, cùng thư mục startup-lab.
/usr/bin/time -f 'elapsed_s=%e user_s=%U sys_s=%S rss_kb=%M' \
  "$JDK/bin/java" -XX:AOTMode=off \
  --module-path mlib -m lab.startup/lab.startup.Main

/usr/bin/time -f 'elapsed_s=%e user_s=%U sys_s=%S rss_kb=%M' \
  ./image-lab/bin/java -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main
```

**Lưu ý:** Trên **macOS**, lệnh `/usr/bin/time -f` theo cú pháp GNU có thể không khả dụng; trên Windows cũng không có tiện ích này mặc định. Không so trực tiếp peak RSS giữa Linux/macOS/Windows bằng các công cụ có định nghĩa khác nhau.

### 11.2. Bash runner cho bốn nhóm có đảo thứ tự

Đoạn dưới là **mẫu script người học tạo trong lab**, không phải lệnh đã chạy khi soạn bài. File `run-benchmark.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy từ startup-lab trên Linux/GNU time.
# Cùng JDK build, app JAR, OS/CPU cho cả 4 nhóm.
test -n "$JDK"
test -x "$JDK/bin/java"
test -x ./image-lab/bin/java
test -s build/full.aot
test -s build/linked.aot
test -x /usr/bin/time
mkdir -p results

for variant in F0 F1 L0 L1; do
  printf 'round,elapsed_s,user_s,sys_s,max_rss_kb\n' \
    > "results/$variant.csv"
done

expected_checksum=""

run_one() {
  local variant="$1"
  local round="$2"
  local cmd=()
  local output="results/$variant.stdout"
  local errors="results/$variant.stderr"

  case "$variant" in
    F0)
      cmd=("$JDK/bin/java" -XX:AOTMode=off
           --module-path mlib -m lab.startup/lab.startup.Main)
      ;;
    F1)
      cmd=("$JDK/bin/java" -XX:AOTCache=build/full.aot
           --module-path mlib -m lab.startup/lab.startup.Main)
      ;;
    L0)
      cmd=(./image-lab/bin/java -XX:AOTMode=off
           -m lab.startup/lab.startup.Main)
      ;;
    L1)
      cmd=(./image-lab/bin/java -XX:AOTCache=build/linked.aot
           -m lab.startup/lab.startup.Main)
      ;;
    *)
      printf 'Unknown variant: %s\n' "$variant" >&2
      return 1
      ;;
  esac

  # GNU time: append một dòng dữ liệu cho lượt measurement.
  # Warmup rounds 1..5 được ghi riêng và KHÔNG đưa vào CSV đo chính.
  local file="results/$variant.csv"
  if (( round <= 5 )); then
    file="results/warmups.csv"
  fi
  /usr/bin/time -a -o "$file" \
    -f "$round,%e,%U,%S,%M" \
    "${cmd[@]}" > "$output" 2> "$errors"

  local checksum
  checksum="$(sed -n \
    's/^READY checksum=\([[:xdigit:]]*\) main_ms=.*/\1/p' \
    "$output")"
  if [[ -z "$checksum" ]]; then
    echo "Missing READY: $variant round=$round" >&2
    return 1
  fi

  if [[ -z "$expected_checksum" ]]; then
    expected_checksum="$checksum"
  elif [[ "$checksum" != "$expected_checksum" ]]; then
    echo "CHECKSUM MISMATCH: $variant round=$round" >&2
    return 1
  fi
}

# 5 warmups + 30 samples mỗi nhóm. Đảo thứ tự giảm bias nhiệt/OS cache.
for round in $(seq 1 35); do
  if (( round % 2 == 1 )); then
    variants=(F0 L0 F1 L1)
  else
    variants=(L1 F1 L0 F0)
  fi
  for variant in "${variants[@]}"; do
    run_one "$variant" "$round"
  done
done

printf 'OK checksum=%s\n' "$expected_checksum"
printf 'Results: results/F0.csv F1.csv L0.csv L1.csv\n'
```

Thực thi trên máy thực hành:

```bash
chmod +x run-benchmark.sh
./run-benchmark.sh
```

**Cách script kiểm soát dữ liệu:**

1. **Fail ngay** nếu cache hoặc binary không có (tránh nhầm đường cache rỗng).
2. Dùng **cùng một chương trình** ở cả bốn nhóm; so checksum để loại các phép đo có kết quả ứng dụng khác nhau.
3. **Đảo thứ tự** F0/L0/F1/L1 giữa các vòng nhằm giảm bias theo thời gian. Muốn chặt hơn có thể random hóa thứ tự với seed đã ghi lại.
4. **Không đưa warmup samples vào kết quả chính**; để đánh giá OS warm page cache, dùng các vòng đã ổn định. **Không** nhầm warmup runs của harness với **AOT training** đã được thực hiện trước.
5. Ghi stdout/stderr cuối mỗi variant để điều tra, nhưng CSV chỉ chứa metrics đo. Với workload thật, bảo đảm log không có bí mật.
6. **Không bật `-Xlog:aot`, JFR hoặc class-load verbose logging trong benchmark chính**: chúng có overhead. Chạy một lượt xác minh cache riêng trước/sau phép đo.

**Độ dài đo quá ngắn:** Nếu app khởi động rất nhanh, thời gian phần trăm giây của GNU time có độ phân giải hạn chế. Cân nhắc công cụ có timestamp nanosecond/host monotonic clock, thêm nhiều repetitions và so với service startup có workload thực, thay vì kết luận từ chênh lệch một vài milliseconds.

### 11.3. Không biến warm-page-cache thành “cold startup”

Sau khi khởi động một lần, OS có thể giữ nội dung `java`, JAR, modules và `.aot` trong **page cache**. Vì vậy các vòng lặp trên phản ánh trạng thái **filesystem cache tương đối ấm**, thường gần với repeated process starts trong host lâu sống.

Muốn đo cold startup, cần **phác thảo protocol riêng**: máy/VM được kiểm soát, khởi động lại hoặc cô lập cache state, ghi IO/OS metrics; không dùng lệnh drop filesystem caches có quyền root trên production host dùng chung. **Không gộp số cold/warm**, hoặc bảo đảm mọi variant được đo với trạng thái cache tương tự.

## 12. Đọc CSV, thống kê p50/p95 và phân tích tác động

Mỗi file `results/F0.csv`, `F1.csv`, `L0.csv`, `L1.csv` có format:

```csv
round,elapsed_s,user_s,sys_s,max_rss_kb
6,...
7,...
```

Dấu `...` trong block này là **ký hiệu ví dụ**, **không phải một file kết quả hợp lệ**. Hãy dùng CSV do script thật tạo; **không chèn số đo tưởng tượng** vào báo cáo production.

### 12.1. Tính median và p95 từ sorted elapsed times

Lệnh Linux có thể dùng `awk`/`sort`, không cần Python:

```bash
tail -n +2 results/F0.csv |
  cut -d, -f2 | sort -n > results/F0.sorted

awk '
  { x[NR] = $1 }
  END {
    n = NR
    if (n == 0) exit 1
    if (n % 2 == 1) median = x[(n + 1) / 2]
    else median = (x[n / 2] + x[n / 2 + 1]) / 2
    p95index = int(0.95 * n)
    if (p95index < 0.95 * n) p95index++
    printf "n=%d median_s=%.5f p95_s=%.5f\n",
           n, median, x[p95index]
  }
' results/F0.sorted
```

Lặp lại cho `F1`, `L0`, `L1`. Với chỉ **30 lần đo**, p95 là ước lượng khá nhiễu; **p99 hầu như không đáng tin** nếu không tăng số samples nhiều hơn. Trình bày cả **n, trung vị, p95, range/interquartile range và noise của máy**, không công bố “x% nhanh hơn” từ một lần đo.

### 12.2. Bảng báo cáo cần điền bằng dữ liệu thật

| Nhóm | N | Median elapsed (ms) | p95 elapsed (ms) | Peak RSS median (MiB) | CPU user+sys (ms) | Ghi chú xác minh cache |
|---|---:|---:|---:|---:|---:|---|
| **F0 Full Off** | *điền* | *điền* | *điền* | *điền* | *điền* | AOT disabled |
| **F1 Full AOT** | *điền* | *điền* | *điền* | *điền* | *điền* | AOT load PASS |
| **L0 Linked Off** | *điền* | *điền* | *điền* | *điền* | *điền* | AOT disabled |
| **L1 Linked AOT** | *điền* | *điền* | *điền* | *điền* | *điền* | AOT load PASS |
| **F-default** | *điền* | *điền* | *điền* | *điền* | *điền* | Stock behavior |
| **L-default** | *điền* | *điền* | *điền* | *điền* | *điền* | Stock linked image |

**Đơn vị:** `elapsed_s × 1000` thành milliseconds; Linux `%M` trả **kilobytes** peak RSS, muốn trình bày MiB dùng `/1024` với điều kiện công cụ môi trường thực dùng cùng units. `user_s + sys_s` là **CPU-seconds**, có thể lớn/nhỏ hơn elapsed tùy mức song song. Đây là metrics khác nhau, không cộng CPU time vào elapsed rồi gọi là tổng latency.

### 12.3. Phân tích hiệu ứng tương đối

Đặt `T(F0)` là **median elapsed** của nhóm F0, tương tự các nhóm khác. Các hiệu ứng cần tính:

**AOT trên full runtime:**

\[
\mathrm{Gain}_{AOT,full}
=\frac{T(F0)-T(F1)}{T(F0)}\times100\%.
\]

**jlink khi tắt AOT:**

\[
\mathrm{Gain}_{jlink,off}
=\frac{T(F0)-T(L0)}{T(F0)}\times100\%.
\]

**AOT trên linked runtime:**

\[
\mathrm{Gain}_{AOT,linked}
=\frac{T(L0)-T(L1)}{T(L0)}\times100\%.
\]

**Kết hợp so với baseline full/off:**

\[
\mathrm{Gain}_{combined}
=\frac{T(F0)-T(L1)}{T(F0)}\times100\%.
\]

Nếu kết quả âm, cấu hình mới **chậm hơn**, không được biến thành “được lợi 0%”. Hiệu ứng **không nhất thiết cộng tuyến tính**: cache có thể loại bỏ một phần công việc mà image nhỏ cũng làm giảm, hoặc IO cache footprint có thể thay đổi.

**Đừng quên đường vận hành thực:** so thêm **F-default/L-default** với **F1/L1**. Có thể lợi ích AOT so với `AOTMode=off` lớn nhưng so với **CDS default có sẵn** nhỏ hơn — đây mới là thông tin quyết định sản phẩm.

## 13. Từ startup time tới sản phẩm: thước đo còn thiếu

Với microservice phục vụ request thật, cần đo nhiều tầng:

| Metric | Định nghĩa vận hành | Dụng cụ |
|---|---|---|
| **Process launch → READY** | Từ khi spawn JVM đến khi ứng dụng nhận traffic được; **không** chỉ main entry. | Orchestrator events, health endpoint, high-resolution external probe. |
| **First useful response** | Thời gian tới request đầu tiên trả đáp án hợp lệ. | HTTP client/probe và end-to-end traces. |
| **Warmup throughput** | QPS và p95/p99 ngay sau READY so với trạng thái ổn định. | Load generator/APM; cần concurrency/traffic pattern cố định. |
| **Peak RSS** | Bộ nhớ cư trú của JVM process, gồm heap, metaspace, native và AOT mappings. | OS/cgroup metrics, GNU time, container monitoring. |
| **CPU-seconds tới readiness** | Số CPU resources cần cho một instance mới. | perf/OS metrics và process samples. |
| **GC metrics** | Pause, allocation, footprint; collector/flags phải nhất quán. | `-Xlog:gc*`, JFR/GC analysis ở lượt riêng. |
| **Artifact size** | Runtime image + app code/resources/native + app AOT cache. | `du`/OCI image layers theo cùng filesystem/content. |
| **Train/build cost** | CPU/RAM/disk time tạo AOT, số bản build mỗi ngày. | CI metrics, artifact sizes và logs. |

**JEP 515** ở JDK 25 cải thiện **method profile availability** phục vụ JIT warmup. Một phép đo **process exit rất sớm** có thể không thấy đủ lợi ích của method profiling; với service thực hãy đo **đường load/throughput sau READY**.

### 13.1. Ví dụ time-to-ready với HTTP service (thiết kế, không phải lệnh chạy ngay)

```text
T0: orchestrator bắt đầu tạo process
T1: JVM thực thi main()
T2: server bind port
T3: /readyz trả HTTP 200 sau khi dependencies cần thiết đã sẵn sàng
T4: request nghiệp vụ đầu tiên trả kết quả hợp lệ

Startup-to-ready = T3 - T0
Time-to-first-useful-response = T4 - T0
In-main initialization = thời gian đo từ T1 theo instrumentation của app
```

Nếu app trả `/readyz=200` ngay khi bind port nhưng database migrations hoặc cache warming chưa xong, T3 chưa phản ánh readiness thật. Định nghĩa READY phải bao gồm điều kiện nghiệp vụ/cơ sở hạ tầng tối thiểu mà service cam kết.

## 14. Ba bài mở rộng để phân tích độ nhạy

### 14.1. Training coverage: ít và nhiều workload

Trong app mẫu, startup luôn chạy XML/regex/SHA. Ở service thật, training một request `/health` có thể bỏ sót: serializer cho payload lớn, DI lazy beans, TLS handshake, SQL driver, plugin loader, locale/resources hoặc class paths sử dụng sau khi READY.

Thiết kế **hai AOT caches** từ cùng JVM/JAR:

- **T-small:** khởi động rồi gọi một health endpoint, tắt service sạch.
- **T-representative:** khởi động, chạy tập API/jobs **đủ loại**, chuẩn hóa input và số request, tắt có kiểm soát.

Sau đó đo **cùng** production workload bằng cache tương ứng. **Không so hai caches nếu đổi JDK, data, OS hoặc các flags khác**; các đặc điểm đó phải được giữ cố định. Nhiều class được record **không mặc nhiên** nghĩa cache tốt hơn: cache lớn làm tăng IO/RSS và thời gian build.

### 14.2. GC configuration trên JDK 24/25 và 26+

Trong bản JDK 24/25, một số heap-object AOT optimizations **không áp dụng đầy đủ với ZGC** do yêu cầu object layout; [JEP 516](https://openjdk.org/jeps/516) trong **JDK 26** giúp AOT object caching hoạt động với **mọi GC, bao gồm ZGC**.

Thí nghiệm đúng:

1. Lấy hai nhóm cache-on/cache-off **trên cùng JDK 26/27** và **cùng GC**.
2. Thử G1 riêng và ZGC riêng, với bộ cache tương ứng và workload đại diện.
3. Nếu muốn so JDK 24 G1 với JDK 27 ZGC, ghi rõ **đây là nhiều biến thay đổi**, không thể quy lợi ích cho JEP 516.
4. Không áp chính sách `-XX:+UseZGC` vào mọi service chỉ để kiểm tra AOT; GC cần chọn theo latency/throughput/heap và môi trường thật.

### 14.3. `jlink --generate-cds-archive` là nhóm khác, không phải AOT của app

`jlink` có plugin **`--generate-cds-archive`** được Oracle tài liệu hóa để tạo CDS archive nếu runtime image hỗ trợ. Có thể làm **bài mở rộng thứ năm**:

```bash
# Cần hỗ trợ CDS cho image/JDK đang dùng; xây image KHÁC để so.
"$JDK/bin/jlink" \
  --module-path "$JDK/jmods:mlib" \
  --add-modules lab.startup \
  --generate-cds-archive \
  --output image-cds
```

Image này **không đồng nghĩa** đã có AOT cache ứng dụng được training với `-XX:AOTMode=record`. Nó là **một biến mới**: phải đo riêng image-cds với cache off/default, không gộp vào L0 của ma trận 2×2 ban đầu. Kiểm tra plugin có tồn tại bằng `jlink --list-plugins` và output/logs; không khẳng định mọi vendor build đều sinh archive phù hợp.

## 15. Bổ sung Windows/PowerShell và định nghĩa benchmark tương đương

Trên **Windows**, module path phân tách bằng dấu **`;`**; các executables có phần mở rộng `.exe`. Ví dụ **cùng nguồn và mô hình** nhưng cần thay đúng đường dẫn JDK:

```powershell
# Chạy trong thư mục startup-lab, dùng JDK 25/27 Windows x64.
$jdk = "C:\jdk\jdk-27"

& "$jdk\bin\javac.exe" --release 24 --module-source-path src `
  -d mods -m lab.startup
& "$jdk\bin\jar.exe" --create --file mlib\lab.startup.jar `
  --main-class lab.startup.Main -C mods\lab.startup .

& "$jdk\bin\jlink.exe" `
  --module-path "$jdk\jmods;mlib" `
  --add-modules lab.startup `
  --launcher startup=lab.startup/lab.startup.Main `
  --output image-lab

& ".\image-lab\bin\java.exe" -m lab.startup/lab.startup.Main

# Trên JDK 25+, lệnh train/create cache một lượt bằng launcher:
& ".\image-lab\bin\java.exe" `
  -XX:AOTCacheOutput=build\linked.aot `
  -m lab.startup/lab.startup.Main

# Measure-Command đo toàn thời gian process đến exit của app lab:
$elapsed = (Measure-Command {
  & ".\image-lab\bin\java.exe" `
    -XX:AOTCache=build\linked.aot `
    -m lab.startup/lab.startup.Main | Out-Null
}).TotalMilliseconds
"Elapsed process ms = $elapsed"
```

**Không xem `Measure-Command` của PowerShell là thay thế hoàn toàn GNU time**: nó đo tổng wall time của script block, có overhead PowerShell và không tự cấp các trường peak RSS/CPU time. Khi cần so đa hệ điều hành, dùng cùng framework benchmark và cùng định nghĩa đo, thu OS counters tương ứng, không gộp số khác đơn vị vào cùng biểu đồ.

**Quan trọng:** Đoạn PowerShell dùng **`AOTCacheOutput` chỉ với JDK 25+**. Nếu muốn thực hành đúng Java 24 trên Windows x64, thay bằng ba pha `record/create/runtime` đã trình bày ở phần 8, với path phù hợp Windows.

## 16. Bảo mật, tính tái lập và vòng đời artifact AOT

AOT cache và custom runtime đều là **artifact cần được quản trị như một phần của release**, không phải tệp tạm tùy ý copy giữa hosts.

### 16.1. Tập metadata tối thiểu

```yaml
# VÍ DỤ metadata trong tài liệu release/build riêng của người học.
# Không thêm file này vào repository module bài học.
experiment: startup-aot-jlink
application: lab.startup
jdk_version: "<exact version/build>"
jdk_vendor: "<vendor>"
os_arch: "<os / cpu / libc>"
jar_sha256: "<digest>"
linked_image_digest: "<artifact digest>"
gc: "<G1/ZGC + exact flags>"
app_launch: "<module/classpath flags>"
cache_full_sha256: "<digest of full.aot>"
cache_linked_sha256: "<digest of linked.aot>"
training_scenario: "<scenario version>"
measurement_n: 30
measurement_state: "warm-page-cache"
```

**Quan trọng:** Ghi JDK version ở mức **feature/update/build**, không chỉ “Java 27”; patch upgrades có thể sửa JVM/object layouts. Nếu image, app dependencies hoặc options thay đổi, **rebuild/revalidate cache**.

### 16.2. Không dùng dữ liệu/khóa thật trong training tùy tiện

Training có thể chạy **application initialization code thật**, tạo requests, truy cập database, đọc env/config và khởi tạo objects được JVM xem xét để archive. Không dùng môi trường production chứa secrets/PII nếu chưa có đánh giá chính sách và biện pháp bảo vệ. Cần:

- Dataset **giả lập hoặc đã ẩn danh**, không mang token/private key vào artifact công khai.
- Quản lý quyền truy cập `.aot`/`.aotconfig`, logs và training workspace.
- Giới hạn side effects: không gửi email, ghi DB production hay thực hiện giao dịch từ training.
- Ghi training workload đủ đại diện nhưng **an toàn, có kiểm soát**.
- Xác minh checksum/signature và provenance khi đưa cache vào deployment.

**Không giả định cache “chỉ chứa tên lớp nên chắc chắn không có thông tin nội bộ”.** Nó có thể chứa các loại artifact JDK tối ưu theo phiên bản; quản lý như build artifact nhạy cảm, không dùng làm kênh chia sẻ công khai.

### 16.3. Chi phí tạo cache và điểm hòa vốn

Vì AOT yêu cầu **training + assembly trước deployment**, lợi ích startup nên được định lượng:

\[
N_{\mathrm{break-even}} \approx
\frac{C_{\mathrm{training+assembly}}}
     {S_{\mathrm{startup\ saved\ per\ instance}}}.
\]

Ở đây **C** và **S** phải cùng đơn vị (ví dụ CPU-seconds hoặc chi phí tiền). Nếu `S ≤ 0`, không có điểm hòa vốn theo startup savings. Thêm chi phí storage/cache shipping, reproducibility, bảo mật và nguy cơ fallback.

**Với autoscaling/serverless**, thời gian tới READY và CPU-seconds có thể rất quan trọng. Với process sống hàng tháng, startup nhanh hơn vài milliseconds có thể ít giá trị hơn artifact size, correctness, p99 latency và chi phí duy trì build pipeline.

## 17. Đưa thí nghiệm vào CI/CD

### 17.1. Từng job có nhiệm vụ rõ

| CI job | Nhiệm vụ | Điều kiện PASS |
|---|---|---|
| **Build** | Compile `--release 24`, tạo modular JAR và checksum. | App chạy được, checksum READY đúng. |
| **Link image** | Dùng `jlink` cùng JDK build, kiểm tra modules/binary. | Image/bin/java chạy, module được resolve. |
| **Train Full** | Tạo `full.aot` từ Full JDK, workload đại diện. | Cache không rỗng, không lỗi, quyền file hợp lệ. |
| **Train Linked** | Tạo `linked.aot` từ custom runtime. | Cache không rỗng, đúng runtime/image. |
| **Cache gate** | Chạy **fail-fast** với cache tương ứng (JDK24 `on`, JDK27 `required`). | Cache được chấp nhận; nếu fail, không công bố “AOT benchmark”. |
| **Correctness** | So output READY và integration tests. | Các nhóm có hành vi nghiệp vụ giống nhau. |
| **Benchmark** | Lặp 20–30+ lần, run order xen kẽ, ghi OS/JDK/CPU metrics. | Đủ samples, error-free, dữ liệu được bảo toàn. |
| **Package** | Ship image/JAR/cache/metadata theo kiến trúc. | Checksum/signature, no secret leakage, platform support. |
| **Canary** | Đo true readiness/throughput/RSS/p99 trên workload thật. | Không regress vượt ngưỡng SLO. |

### 17.2. Có nên đặt “AOT phải nhanh hơn 30%” trong CI?

**Không dùng một ngưỡng phần trăm cứng từ microbenchmark** khi chưa có baseline nhiều lần đo. Máy CI có dao động nhiệt độ, clock, I/O, tải nền; nên dùng dedicated benchmark runner.

1. **Compatibility gate** và **correctness gate** phải PASS.
2. **Size budget** không vượt threshold của sản phẩm.
3. **Startup regression threshold** đặt từ **baseline statistical distribution** của dedicated benchmark runner.
4. **Production canary** đo readiness, p95/p99, error rate và RSS trước khi bật AOT mặc định.
5. Nếu `auto` fallback không dùng app AOT, phải ghi thành telemetry/test failure về cache usage, **không cho báo cáo hiệu năng sai**.

### 17.3. Cập nhật security patch và rollback

Một bản cập nhật JDK/build image có thể làm cache cũ không còn phù hợp. Pipeline cần:

- Gắn cache với **JDK build + module graph + app/image digest**.
- Rebuild cache ngay trong release pipeline sau khi thay JDK/source/dependencies/OS/CPU.
- Test with production agents/JVMTI options, JVM flags và GC.
- Khi cache incompatibility sau rollout, có **bản release đầy đủ để rollback**, không chỉ copy cache cũ về một runtime mới.
- Với production, ưu tiên **`auto` + observability** khi không thể đảm bảo hoàn toàn JVM options; fail-fast `required` dành cho CI nếu sự thất bại app không phải mục tiêu vận hành.

## 18. Troubleshooting: khi thí nghiệm không ra kết quả kỳ vọng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| JDK 24 báo `AOTCacheOutput` không được nhận | JEP 514 chỉ có từ JDK 25. | Dùng `record → create` của JDK24. |
| `AOTMode=required` không được JDK 24 chấp nhận | JDK24 dùng `on` làm fail-fast. | `on` trên JDK24; `required` trên JDK27. |
| App READY nhưng cache không được load | `auto` fallback vì mismatch/path/JVM options. | Fail-fast và `-Xlog:cds` (JDK24)/`-Xlog:aot` (JDK27). |
| Cache file không tồn tại | Training không exit sạch, assembly chưa hoàn tất, sai path. | Check exit code, logs và file; không đo file rỗng. |
| `AOTMode=create` in rất ít app output | Assembly không chạy business logic. | Đúng expected; đo lúc chạy production. |
| Cache full không dùng được trên linked runtime | JDK modules/path/image khác training. | Train/cache riêng bằng JVM của image. |
| Cache JDK 24 không dùng được trên JDK27 | Cache phụ thuộc JDK release/implementation. | Tạo lại cache từ app/JDK mới. |
| `jlink` báo module không tìm thấy | Module descriptor/module path/JMODs sai. | `jar --describe-module`, `jlink --module-path`, `--add-modules`. |
| App chạy Full JDK nhưng fail trong image | Thiếu provider/module/service/resources. | `jdeps`, `--bind-services`, `--suggest-providers`, integration tests. |
| Image lớn hơn mong đợi | JDK module graph hoặc resources kéo nhiều modules. | So `--list-modules` và footprint từng artifact. |
| Cache lớn làm image tăng | Thêm `.aot` và heap-object artifacts. | Phân tích disk/RSS/IO, lựa chọn training paths. |
| F1/L1 chậm hơn F0/L0 | Cache load overhead, workload lệch, I/O hoặc noise. | Xác minh cache hit, workload, warm/cold, CPU/RSS. |
| AOT verify PASS nhưng thêm agent làm fail | JVMTI instrumentation/class-file hooks có thể không tương thích. | Test với agents production, xem JEP483. |
| `-Xlog` làm số liệu benchmark lệch | Logging thêm overhead. | Chạy lượt chẩn đoán tách khỏi benchmark. |
| Cache copy từ x64 sang ARM64 không dùng được | AOT cache không portable OS/CPU. | Cache per architecture/image digest. |
| GNU time `-f` không chạy trên macOS | BSD time khác GNU time. | Dùng công cụ phù hợp OS, không gộp dữ liệu khác nghĩa. |
| `time` đo nhiều phút với server | Nó đo lifetime tới exit. | Đo health readiness/timing bên ngoài. |
| Lượt đầu rất chậm, sau nhanh | OS page cache/CPU frequency/thermal khác. | Tách warm/cold, đảo thứ tự, warmups. |
| Output bốn nhóm khác nhau | App input, data/provider hoặc artifact không giống. | Dừng test, sửa tính đúng rồi đo lại. |

## 19. Những kết luận sai cần tránh

1. **“`jlink` giống GraalVM Native Image.”** Sai: nó tạo custom **JVM runtime**, không biến app thành executable native AOT.
2. **“`jlink` chắc chắn cải thiện startup.”** Sai: lợi ích rõ hơn là kiểm soát modules/footprint, startup phải đo.
3. **“JDK24 có `AOTCacheOutput`.”** Sai: JEP514 có từ JDK25.
4. **“AOT cache JDK24 dùng trên JDK27 cùng Linux x64.”** Sai: cần tạo lại cho JDK/application/environment đích.
5. **“READY là cache đã được dùng.”** Sai: `auto` có thể fallback.
6. **“AOT cache Java24 biên dịch toàn bộ bytecode thành mã máy.”** Sai: JEP483 class loading/linking; JEP515 bổ sung profiling từ JDK25.
7. **“Một lần đo `time` là đủ.”** Sai: noise/scheduler/file cache làm kết quả dao động.
8. **“`main_ms` đo JVM startup.”** Sai: chỉ từ đầu `main`.
9. **“JDK26 AOT với ZGC giống JDK24.”** Sai: JEP516 cải thiện khả năng cached-object cho mọi GC.
10. **“Cache trong build có thể publish công khai.”** Sai: cần provenance, quyền file, rà soát dữ liệu training.
11. **“`jlink --generate-cds-archive` là training app AOT.”** Sai: đây là plugin tạo CDS archive, đo như nhóm khác.
12. **“Image jlink portable với mọi OS vì Java portable.”** Sai: JVM/custom runtime và native binaries là OS/CPU-specific.

## 20. Bộ bài tập tích hợp và yêu cầu nộp bài

### Bài A — Dựng môi trường đúng

Tạo `lab.startup`, biên dịch `--release 24`, đóng gói modular JAR và linked runtime từ **cùng JDK**. Nộp `java --version`, `jlink --version`, `jar --describe-module`, `image-lab/bin/java --list-modules`, checksum JAR và kích thước image. **Điểm đạt:** cùng checksum READY, không trộn toolchain.

### Bài B — Cache đúng từng phiên bản

Trên JDK24 dùng `record → create` tạo cache **riêng** Full/Linked; trên JDK27 dùng `AOTCacheOutput`. Nộp lệnh thật, exit codes, file sizes, fail-fast PASS và negative test cache missing. **Điểm đạt:** chứng minh cache được JVM chấp nhận, không chỉ tồn tại.

### Bài C — Benchmark có kiểm soát

Chạy F0/F1/L0/L1 cùng JDK và CPU, **5 warmups + 30 samples**, đảo thứ tự, thu median/p95 wall, CPU, peak RSS, artifact size, so thêm hai nhóm default. Nộp CSV và mô tả filesystem-cache state. **Điểm đạt:** output checksum nhất quán, không trộn training với đo.

### Bài D — Training coverage và warmup

Mở rộng app có hai đường khởi tạo/feature paths khác nhau, tạo **T-small** và **T-representative** bằng cùng JVM/build. So startup p50/p95, cache size, throughput sau READY. Giải thích vì sao nhiều lớp được record không đồng nghĩa luôn nhanh hơn.

### Bài E — Security và release engineering

Viết metadata release: JDK vendor/build, OS/CPU, JAR checksum, image digest, module graph và flags. Khi nào invalidate cache? Training secrets lưu thế nào? CI dùng `required` còn production dùng `auto` trong trường hợp nào? Khi cache mismatch sau update JDK/agent, rollback ra sao?

### Bài F — Quyết định triển khai

Giả sử service scale 0→50 instances. Phân biệt download OCI image, JVM startup, readiness, warmup throughput, RSS/CPU, cache build/ship cost. Đưa ra quyết định bật AOT/jlink theo **SLO + ROI**, không vì tính năng mới.

### 20.1. Rubric chấm điểm

| Tiêu chí | Tỷ trọng | Mức đạt |
|---|---:|---|
| **Phiên bản & commands** | 20% | Đúng JDK24/JDK25+, không dùng cờ khác release. |
| **Runtime linked** | 15% | Module graph/launcher đúng, output đồng nhất. |
| **AOT validity** | 20% | Cache riêng, fail-fast/logs có bằng chứng. |
| **Phép đo công bằng** | 20% | Bốn nhóm + default, nhiều samples, metrics/đơn vị đúng. |
| **Trade-off** | 15% | Readiness, RSS, CPU, disk và training overhead. |
| **Bảo mật/vận hành** | 10% | Provenance, secrets, CI, canary/rollback. |

**Tổng: 100%.** Không tự thưởng điểm “nhanh hơn X%” khi chưa có số liệu thực.

## 21. Checklist kết thúc thí nghiệm

```text
[ ] Đã ghi JDK vendor/version/build, OS/CPU và test host.
[ ] App module-info requires java.xml, java.logging đúng source.
[ ] Cùng modular JAR được sử dụng cho full và linked variants.
[ ] jlink --module-path, --add-modules, --launcher tạo image đúng.
[ ] Full JVM và linked image in cùng checksum READY.
[ ] F0/L0 dùng AOTMode=off; F-default/L-default không truyền AOT flags.
[ ] JDK24: record/create riêng full/linked; JDK25+: AOTCacheOutput.
[ ] Không dùng tùy chọn JDK25 cho JDK24.
[ ] Cache file không rỗng và tương thích đúng runtime.
[ ] CI fail-fast: JDK24 on; JDK27 required.
[ ] Logs xác nhận cache được sử dụng, không chỉ process READY.
[ ] Benchmark chính không bật JFR/Xlog verbose.
[ ] Có ≥5 warmups và ≥30 valid samples/variant.
[ ] Đảo thứ tự và kiểm tra checksum, tách training khỏi measurement.
[ ] Báo cáo median/p95, CPU, RSS và disk footprint.
[ ] Phân biệt process exit của lab với readiness của service.
[ ] So default CDS/AOT behavior để tránh baseline thiên lệch.
[ ] Không reuse cache giữa JDK/image/OS/CPU khác.
[ ] Không nhầm --generate-cds-archive với app-specific AOT training.
[ ] Cache/JAR/linked image có checksum, provenance, versioning.
[ ] Training không có secrets/PII hay side effects production.
[ ] Có invalidation, CI gates, canary và rollback.
```

## 22. Kết luận

**JDK 24/JEP 483** đưa AOT cache vào HotSpot để chuẩn bị trước **class loading/linking** theo workflow **record → create → runtime**. **JDK 25/JEP 514** đơn giản hóa bằng `-XX:AOTCacheOutput` và **JEP 515** thêm method profiling cho warmup; **JDK 26/JEP 516** cho cached objects hoạt động với mọi GC; **JDK 27** dùng fail-fast mode **`required`** thay vì khuyến nghị alias `on`.

**`jlink`** tạo runtime theo modules và OS/CPU, giúp kiểm soát artifact footprint; **không phải native-image compilation** và không chứng minh startup luôn nhanh hơn. Một thí nghiệm đáng tin phải đo **full vs linked; cache off vs cache on**, tạo **cache riêng** cho mỗi runtime và xác minh cache đã được nạp. So kết quả với **default JVM behavior**, lặp nhiều lượt và phân biệt **process startup, READY và warmup**.

Chỉ áp dụng AOT/jlink trong sản phẩm khi **số liệu và nhu cầu vận hành** chứng minh lợi ích về autoscaling, CPU startup, kích thước image hoặc SLO. Cache phải được version hóa cùng JDK build/app/image và tạo lại khi thay đổi không tương thích, không dùng dữ liệu training nhạy cảm ngoài kiểm soát.

## 23. Nguồn chính thức và tài liệu tiếp tục

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — AOT cache ra đời từ JDK24, training, compatibility và class linking.
2. [Oracle JDK 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `AOTMode=record/create/auto/on/off`, `AOTConfiguration`, `AOTCache` và `-Xlog:cds`.
3. [Oracle JDK 24 — The jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — xây linked runtime image bằng modules.
4. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — từ JDK25 có `AOTCacheOutput`, một lệnh launcher cho training/assembly.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — JDK25, cải thiện warmup/JIT profiles.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — JDK26, object caching với mọi GC bao gồm ZGC.
7. [Oracle JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html) — JEP516 trong JDK26.
8. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `AOTCacheOutput`, `required`, `auto` fallback và `-Xlog:aot`.
9. [Oracle JDK 27 — The jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — `--module-path`, `--add-modules`, `--launcher` và `--generate-cds-archive`.
10. [Oracle JDK 27 — The jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — đóng gói modular JAR và main class.
11. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--module-source-path` và `--release`.
12. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--print-module-deps` cho image ứng dụng thật.
13. [Oracle JDK 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/jfapi/) — observability startup/JVM, đo ở run riêng.
14. [Inside.java — Run into the New Year with Java's AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/) — workflow mới và chi phí training/assembly.
15. [Oracle JDK 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — đóng gói native installer.
16. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK25 LTS/JDK27 và vendor lifecycle.
17. [OpenJDK — Project Leyden](https://openjdk.org/projects/leyden/) — định hướng giảm startup/warmup/footprint bằng AOT.

> **Giới hạn:** Mã và script là tài liệu người học chạy trong thư mục thực hành độc lập. Bước **STEP 4** chưa chạy benchmark/hệ thống thật; số liệu phải đo trên JDK/CPU đích và không bịa kết quả minh họa làm bằng chứng. Vòng **Content QA chuyên môn STEP 6** là bước khác.
