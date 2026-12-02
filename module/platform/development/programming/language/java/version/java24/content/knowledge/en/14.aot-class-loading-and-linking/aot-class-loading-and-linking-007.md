# Ảnh hưởng của class loader, agent và các tùy chọn JVM tới AOT cache

## 1. Mục tiêu và bối cảnh Java 24

**Ahead-of-Time Class Loading and Linking** cho phép HotSpot JVM làm trước một phần công việc **nạp, phân tích và liên kết lớp** để giảm chi phí lúc khởi động ứng dụng. Từ **Java 24**, **JEP 483** cung cấp **AOT cache**: một tệp lưu kết quả của những tối ưu hóa được chuẩn bị từ một lượt chạy huấn luyện (*training run*).

Không phải ứng dụng nào cũng có thể tận dụng toàn bộ cache. Đặc biệt:

- **Class loader** quyết định lớp nào được nạp và có thể lưu trong archive.
- **Java agent hoặc JVMTI agent** có thể can thiệp vào định nghĩa lớp, khiến kết quả liên kết trước không còn phù hợp.
- **Các tùy chọn JVM** liên quan đến classpath, module path, linking, GC và chế độ AOT ảnh hưởng đến tính tương thích, nội dung và mức độ sử dụng cache.
- **Lượt training** phải phản ánh đủ những class được ứng dụng dùng thực tế; một nhánh chưa chạy khi training thường không được AOT tối ưu như những nhánh đã chạy.

Bài thuộc chương **Nạp và liên kết lớp AOT** của module `JAVA_VERSION_JAVA24`. Trong hệ sinh thái Java 24, AOT là tính năng HotSpot đã chính thức (JEP 483), khác với API Java SE như Stream Gatherers hay Class-File API và cũng khác các tính năng đang preview/incubator. Vì vậy không thể lấy cờ `--enable-preview` làm cơ chế bật AOT.

> **Cập nhật đến tháng 11/2026:** JDK 24 là bản **non-LTS** cũ; với hệ thống mới cần bảo trì dài hạn, hãy ưu tiên JDK còn được hỗ trợ (ví dụ JDK 25 LTS). Các khái niệm về tính tương thích cache, class loader và agent **vẫn áp dụng**. Tuy nhiên, cách tạo cache đã đơn giản hơn từ **JDK 25 (JEP 514)**; method profiles có thể được lưu từ JDK 25 (JEP 515), và **JDK 26 (JEP 516)** bổ sung khả năng AOT object caching với mọi GC kể cả ZGC. Không áp nguyên cú pháp của bản mới vào JDK 24.

## 2. AOT cache là gì và không phải là gì?

```text
       Ứng dụng + cùng JDK + workload training
                        │
                        ▼
             Nạp các class thực sự dùng
                        │
                        ▼
            Lưu cấu hình huấn luyện AOT
                   (.aotconfig)
                        │
                        ▼
                 Tạo AOT cache
                     (.aot)
                        │
                        ▼
                 Lượt chạy sau
       có thể dùng dữ liệu class/link đã chuẩn bị
                        │
                        ▼
          Startup / warm-up có thể cải thiện
```

| Khái niệm | Vai trò |
| --- | --- |
| **CDS (Class Data Sharing)** | Cơ chế chia sẻ dữ liệu class, nền tảng của các tối ưu hóa archive trong HotSpot. |
| **AOT class loading** | Chuẩn bị dữ liệu/metadata class trước lượt chạy production. |
| **AOT class linking** | Chuẩn bị thêm một số bước resolution/linking (ví dụ `invokedynamic`) trước khi chạy, giảm việc làm ở startup. |
| **AOT cache** | Tệp lưu các kết quả tối ưu hóa; trên JDK 24 có thể chứa **class metadata và archived heap objects**. |
| **AOT training** | Chạy ứng dụng thật với workload đại diện để JVM quan sát những class cần lưu. |
| **AOT assembly** | Đọc dữ liệu training và dựng tệp cache để dùng trong production. |

**Không nhầm với native executable:** AOT cache của JEP 483 **không biến ứng dụng Java thành binary độc lập** như GraalVM Native Image; để chạy vẫn cần JVM phù hợp. Trên **JDK 24**, JEP 483 tập trung vào dữ liệu nạp/liên kết class và một số object state, **chưa** phải cơ chế lưu tất cả mã máy JIT đã biên dịch sẵn.

AOT cache cũng **không phải bản sao đầy đủ của mọi class trên classpath**. Nếu một class chưa xuất hiện trong lượt training hoặc chỉ được nạp bởi một class loader không được hỗ trợ cho archiving, ứng dụng vẫn có thể hoạt động và nạp class đó theo cách thông thường; lợi ích tối ưu sẽ ít hơn.

## 3. Quy trình tạo AOT cache đúng trên **JDK 24**

Theo `java` launcher của JDK 24, quy trình có **ba giai đoạn**, trong đó hai giai đoạn đầu được khởi chạy bằng hai lệnh riêng biệt:

| Giai đoạn | Chế độ | Kết quả |
| --- | --- | --- |
| 1. **Training** | `-XX:AOTMode=record` | Chạy ứng dụng với workload tiêu biểu, ghi `.aotconfig`. |
| 2. **Assembly** | `-XX:AOTMode=create` | Đọc `.aotconfig`, tạo tệp `.aot`; **không gọi business main**. |
| 3. **Production** | `-XX:AOTCache=...` (mặc định `AOTMode=auto`) | Nạp cache nếu tương thích, nếu không sẽ tiếp tục chạy bình thường. |

### Ví dụ Java tự chứa: một JAR với các class được nạp theo nhánh

Tạo tệp **`AotDemo.java`**:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class AotDemo {
    static class CheckoutService {
        static long total() {
            long sum = 0;
            for (int i = 0; i < 1000; i++) {
                sum += i;
            }
            return sum;
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("Main loader: " + AotDemo.class.getClassLoader());

        String command = args.length == 0 ? "basic" : args[0];
        switch (command) {
            case "warm" -> {
                System.out.println("Checkout = " + CheckoutService.total());
            }
            case "custom" -> {
                URL jar = Path.of("aot-demo.jar").toUri().toURL();
                try (URLClassLoader loader = new URLClassLoader(
                        new URL[]{jar},
                        ClassLoader.getPlatformClassLoader())) {
                    Class<?> plugin = Class.forName(
                            "PluginFeature", true, loader);
                    System.out.println("Plugin loader: "
                            + plugin.getClassLoader());
                }
            }
            default -> System.out.println("Basic startup");
        }
    }
}

// Class top-level phụ; cùng nằm trong aot-demo.jar.
class PluginFeature {
}
```

Chương trình có ba đường đi:

- `basic`: in thông tin runtime, không gọi `CheckoutService`.
- `warm`: gọi `CheckoutService.total()`, làm class này được nạp trong workload training.
- `custom`: tạo một `URLClassLoader` riêng để nạp `PluginFeature` từ cùng JAR. Vì parent là **platform class loader**, loader mới tự định nghĩa một bản sao của class đó, thay vì để application class loader làm việc.

Đây là ví dụ **phân biệt loader và coverage**, không phải phép đo throughput. Đừng sửa source, thay JAR giữa các giai đoạn, vì sẽ làm thay đổi đầu vào cache.

### Bước 1 – Đóng gói thành JAR

Trên **Bash/zsh** khi JDK 24 đang được chọn:

```bash
java -version
javac -version
mkdir -p classes
javac --release 24 -d classes AotDemo.java
jar --create --file aot-demo.jar -C classes .
```

Trên **Windows PowerShell**, thay dòng tạo thư mục bằng:

```powershell
New-Item -ItemType Directory -Force classes | Out-Null
```

Các lệnh `javac` và `jar` còn lại dùng tương tự. **Đặt `aot-demo.jar` trong thư mục làm việc hiện tại** để nhánh `custom` có thể nạp đúng URL của JAR.

**Vì sao dùng JAR thay vì `-cp classes`?** Với CDS/AOT class archiving trong JDK 24, **classpath và module path không được chứa thư mục không rỗng** khi chuẩn bị archive. JAR giúp classpath có cấu trúc phù hợp và ổn định. Không dùng wildcard `-cp "lib/*"` trong một bài kiểm chứng cần đảm bảo thứ tự JAR và danh tính ứng dụng: hãy ghi rõ classpath thực tế.

### Bước 2 – Training bằng JDK 24

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp aot-demo.jar AotDemo warm
```

Trên **PowerShell**, chạy một dòng:

```powershell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp aot-demo.jar AotDemo warm
```

Ứng dụng **thật sự chạy**; nhánh `warm` in `Checkout = 499500`. JVM ghi dữ liệu quan sát vào `app.aotconfig`. Lượt training **không tạo file cache production cuối cùng**. Chỉ chạy các lớp đã biết khi training không bảo đảm mọi đường đi của production đều được tối ưu, nên hệ thống lớn cần workload đại diện hoặc một chế độ *application training* riêng.

### Bước 3 – Assembly bằng JDK 24

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo
```

Kết quả là **`app.aot`**. Trong chế độ `create`, JVM **không thực thi `main`**. Đừng mong thấy dòng `Checkout = 499500` ở giai đoạn này. Giai đoạn assembly phải được thực hiện với **cùng phiên bản JDK, ứng dụng/JAR và cấu hình JVM liên quan** như training.

### Bước 4 – Dùng cache trong lượt chạy sau

```bash
java -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo warm
```

Ở JDK 24, khi khai báo `AOTCache` nhưng không ghi `AOTMode`, JVM dùng **`auto`**: nếu cache hợp lệ thì tải, nếu không hợp lệ thì **chạy bình thường mà không hưởng lợi từ cache**. Kết quả nghiệp vụ vẫn là `Checkout = 499500`.

Khi cần **kiểm thử fail-fast**:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo warm
```

`-XX:AOTMode=on` trong **JDK 24** yêu cầu cache phải dùng được; nếu không tương thích, JVM báo lỗi và dừng. **Không lấy `on` làm mặc định production** trong môi trường có agent/option ngoài tầm kiểm soát.

## 4. Class loader nào được hưởng lợi từ AOT class loading/linking?

JVM **không coi các class có cùng tên là cùng một class** nếu chúng do các *defining class loader* khác nhau định nghĩa. Danh tính kiểu trong JVM phụ thuộc vào **(tên lớp, class loader định nghĩa)**. Đây là lý do không thể “cứ lưu class bytes là mọi custom loader đều dùng được cache”.

### Các nhóm class loader cơ bản

| Class loader | Thường nạp những gì? | Tình huống đối với AOT JDK 24 |
| --- | --- | --- |
| **Bootstrap** | Phần lớn `java.base` và các lớp nền tảng đặc biệt | Có cơ chế archiving của JDK. |
| **Platform** | Các module/platform classes do platform loader quản lý | Có thể hưởng lợi khi được nạp/ghi trong archive hợp lệ. |
| **Application/System** | Các class ứng dụng nằm trên classpath hoặc module path được nạp theo đường mặc định | Có thể được lưu nếu đủ điều kiện, nằm trong input training và cấu hình ổn định. |
| **Custom loader** | Plugin, class từ thư mục/JAR động, framework tự định nghĩa `URLClassLoader` hoặc `ClassLoader#defineClass` | **Giới hạn quan trọng của JEP 483:** class do loader tùy biến tự định nghĩa **không được AOT class loading/linking theo cùng cách** trên JDK 24; lợi ích có thể chỉ đến từ class của parent built-in loader. |

**Đọc kỹ chữ “định nghĩa”:** Nếu custom loader **ủy quyền** một yêu cầu cho application/platform loader, class được parent định nghĩa vẫn có thể hưởng lợi. Nhưng nếu custom loader gọi `defineClass` để định nghĩa **một bản sao riêng** thì không thể suy ra nó dùng metadata đã archived của class cùng tên do built-in loader định nghĩa.

### Minh họa bằng nhánh `custom`

Sau khi đã có `app.aot`:

```bash
java -XX:AOTCache=app.aot \
     -cp aot-demo.jar AotDemo custom
```

`AotDemo` được application loader nạp, còn `PluginFeature` được `URLClassLoader` mới tạo định nghĩa. Điều này **không có nghĩa cache lỗi hoặc toàn bộ AOT bị tắt**. JVM vẫn có thể dùng cache cho các lớp khác, trong khi class plugin do loader riêng định nghĩa được xử lý động.

Để xác minh class đến từ đâu, kết hợp:

```bash
java -XX:AOTCache=app.aot \
     -Xlog:class+load=info \
     -cp aot-demo.jar AotDemo custom
```

Tìm log nạp `AotDemo`, `AotDemo$CheckoutService` và `PluginFeature`. Với class được sử dụng từ archive, thông báo nguồn có thể là **`shared objects file`**; class do loader riêng định nghĩa thường xuất hiện theo nguồn JAR/loader thông thường. Dòng log thực tế phụ thuộc JDK và loại class, vì vậy cần xem log của **lượt chạy cụ thể**, không kết luận chỉ từ đầu ra của ví dụ.

### Framework có nested JAR hoặc class loader riêng

Một số framework hoặc *executable fat JAR* dùng loader của riêng mình để đọc class từ nested JAR. Trên JDK 24, việc này có thể khiến **class ứng dụng** không đủ điều kiện được archived dù class JDK vẫn tận dụng cache. Nếu framework hỗ trợ **unpack/extract JAR** để class được nạp từ JAR qua application loader, hãy sử dụng cơ chế **chính thức của framework** và tái tạo cache với classpath thực tế đó. Ví dụ Spring Boot/Spring Framework có tài liệu về **JVM AOT cache** và yêu cầu bố trí JAR phù hợp.

Không tự ý thay class loader của ứng dụng production chỉ để tối ưu startup khi chưa kiểm tra tài nguyên, visibility, service loading và tính đúng đắn của framework.

## 5. Agent có thể làm cache bị vô hiệu hóa như thế nào?

**Java agent** (`-javaagent:...`) và **native/JVMTI agent** (`-agentlib:...` hoặc `-agentpath:...`) có thể quan sát, đo hoặc **biến đổi bytecode** trong lúc nạp class. Khi agent can thiệp các bytes hoặc danh tính lớp, JVM không được sử dụng một kết quả prelink dựa trên định nghĩa **khác**.

Các điểm can thiệp quan trọng gồm:

- `java.lang.instrument.ClassFileTransformer`: agent có thể đăng ký để thay đổi nội dung class trước khi được JVM định nghĩa.
- JVMTI **`ClassFileLoadHook`**: được dùng để xem hoặc biến đổi class file bytes trong quá trình load/retransform.
- JVMTI **`AddToBootstrapClassLoaderSearch`** và **`AddToSystemClassLoaderSearch`**: thay đổi nơi tìm class, có thể ảnh hưởng cấu hình archive.
- Hỗ trợ **redefine/retransform class**, debugger hoặc profiling agent dùng JVMTI options đặc biệt: có thể làm giả định linking trước không còn đúng.

| Tình huống agent | Rủi ro cho AOT cache | Cách kiểm tra |
| --- | --- | --- |
| Không có agent | Ít biến số hơn | Dùng làm baseline kiểm tra cache có nạp được. |
| Agent chỉ thu số liệu theo cách **không sửa class/loading search path** | **Không tự động kết luận không tương thích**; phụ thuộc vào hooks và JVM options thực tế | Kiểm tra cache log và kết quả nghiệp vụ với agent bật. |
| Agent dùng `ClassFileLoadHook` để thay đổi class | Có thể **không tương thích** với AOT-linked cache hoặc khiến JVM không sử dụng cache | Dùng `AOTMode=on` cho kiểm thử fail-fast; xác nhận trong log và tài liệu agent. |
| Agent thay đổi bootstrap/system class-loader search | Có nguy cơ không phù hợp với classpath/JVM link assumptions đã lưu | Rà soát cách khởi chạy agent, tạo cache lại hoặc cấu hình tối ưu khác. |
| Agent **chỉ được thêm ở production**, không có ở training | Input nạp/liên kết class có thể khác, cache không hợp lệ hoặc bị giảm lợi ích | So khớp cùng bộ agent/cấu hình ở training, assembly và production khi được hỗ trợ. |
| Agent gắn động rồi retransform class khi chạy | Có thể phá vỡ assumptions AOT, gây vấn đề cần điều tra theo phiên bản | Kiểm thử kịch bản dynamic attach riêng, kết hợp JFR, log, chẩn đoán của nhà cung cấp. |

**Không nói “mọi agent đều cấm dùng với AOT”.** Agent chỉ log thông thường khác agent sửa class. Nhưng cũng **không khẳng định agent tương thích chỉ vì ứng dụng vẫn khởi chạy**: trong chế độ `auto`, JVM có thể lặng lẽ bỏ qua AOT cache để chạy được như cũ.

### Ví dụ kiểm tra khi có agent thực tế

Giả sử có một JAR agent đã được cung cấp và kiểm thử, tên là `observability-agent.jar`. Đây là **tên minh họa**, bài này không tạo ra JAR agent:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot \
     -javaagent:observability-agent.jar \
     -Xlog:cds=info \
     -cp aot-demo.jar AotDemo warm
```

Nếu không có `observability-agent.jar`, **không chạy lệnh này**. Với agent thật, so sánh log ở hai cấu hình **bật agent** và **tắt agent**; xác định agent có đăng ký transformer hoặc hook làm thay đổi class không. Nếu archive bị từ chối, trong `auto` chương trình có thể vẫn thành công nhưng **không còn lợi ích AOT**.

**Về bảo mật:** không dùng mẹo tắt agent bảo mật hoặc bỏ instrument bắt buộc chỉ để cache hoạt động. Trước tiên hỏi nhà cung cấp agent về phiên bản hỗ trợ AOT, sau đó chọn chính sách fallback hoặc cấu hình AOT an toàn cho hệ thống.

## 6. Các tùy chọn JVM ảnh hưởng trực tiếp đến AOT

### 6.1. Các lựa chọn cốt lõi của JDK 24

| Tùy chọn | Chức năng đúng trên **JDK 24** | Lưu ý |
| --- | --- | --- |
| `-XX:AOTMode=off` | Không dùng AOT cache | Hữu ích làm đối chứng khi đo. |
| `-XX:AOTMode=record` | Chạy training, ghi `AOTConfiguration` | Cần cung cấp `-XX:AOTConfiguration=...`. |
| `-XX:AOTMode=create` | Tạo archive từ file cấu hình | Cần `AOTConfiguration` và đích `AOTCache`; **không gọi `main`**. |
| `-XX:AOTMode=auto` | Cố dùng archive hợp lệ, nếu không thì chạy không có cache | Phù hợp production khi cần an toàn khả dụng. |
| `-XX:AOTMode=on` | Buộc archive hợp lệ; fail-fast nếu không thể dùng | Dùng chẩn đoán, cẩn trọng khi deploy. |
| `-XX:AOTConfiguration=file.aotconfig` | Chỉ định file training/assembly | File trung gian, không phải archive production. |
| `-XX:AOTCache=file.aot` | Đích ghi cache khi `create` hoặc file đọc khi `auto/on` | **Không** gắn JAR khác với cache đã tạo. |
| `-XX:+AOTClassLinking` | Bật tối ưu linking trước khi chạy | Tăng cơ hội cải thiện startup nhưng giới hạn tương thích hơn. |
| `-XX:-AOTClassLinking` | Tắt phần AOT linking nâng cao | Không đồng nghĩa tự giải quyết mọi bất tương thích với JVMTI agent. |
| `-Xlog:cds` | In chẩn đoán CDS/AOT archive trên JDK 24 | Kết hợp `-Xlog:class+load=info` để xem class đến từ archive. |

**Mặc định linking:** trong HotSpot JDK 24, nếu dòng lệnh sử dụng `-XX:AOTMode`, **`AOTClassLinking` được bật tự động**, trừ khi ghi rõ `-XX:-AOTClassLinking`. Khi chỉ dùng các lựa chọn CDS truyền thống mà **không có `AOTMode`**, HotSpot không bật linking nâng cao mặc định, để duy trì tương thích với workflow CDS.

Trong JDK 24, `-XX:AOTCacheOutput=file.aot` **chưa phải cú pháp chuẩn của workflow này**; không copy từ ví dụ JDK 25 vào JDK 24. Hãy dùng **record → create → run** như mục 3.

### 6.2. Cờ JVM thay đổi danh tính ứng dụng hoặc module graph

| Tùy chọn / yếu tố | Vì sao tác động? | Hướng xử lý |
| --- | --- | --- |
| `-cp`, `-classpath`, `-jar` | Xác định class ứng dụng, JAR và thứ tự tìm kiếm | Giữ **cùng JAR, thứ tự classpath** ở training/assembly/production; thay đổi thì tạo lại cache. |
| `--module-path`, `--module`, `--add-modules` | Thay đổi module graph và tập class/quan hệ phụ thuộc | Giữ giá trị nhất quán; thay đổi module nên rebuild cache. |
| `--patch-module`, `--upgrade-module-path`, `--limit-modules` | Có thể xung đột với cơ chế archiving module/CDS | Đối chiếu hạn chế JVM; không giả định AOT linking vẫn dùng được. |
| `-Xbootclasspath/a`, mở rộng system-loader search | Thay đổi đường tìm/định nghĩa lớp | Tránh thay đổi giữa các giai đoạn và kiểm thử với agent thật. |
| `-javaagent`, `-agentlib`, `-agentpath` | Instrumentation có thể sửa class hoặc can thiệp startup | So khớp cấu hình và thử `AOTMode=on`/log. |
| `-D...` / biến môi trường | Có thể đổi đường code, class loader, class/resource được nạp | Dùng giá trị đại diện tại training, không ép mọi property phải giống nếu không liên quan; kiểm chứng. |
| GC và một số `-XX` flags | Tác động đến archive heap objects/VM behavior và khả năng tương thích | Test cấu hình GC thực tế, phân biệt quy tắc của JDK 24 và JDK 26+. |

**Không phải mọi `-D` hoặc `-Xmx` thay đổi đều luôn gây lỗi cache.** Hãy tách:

1. **Danh tính/binary ứng dụng** (JAR, JDK, OS/CPU) làm cache **phải xây lại**.
2. **Tùy chọn JVM liên quan đến class loading/linking** có thể khiến archive không tương thích.
3. **Giá trị nghiệp vụ**, chẳng hạn request ID, thường không trực tiếp là điều kiện nhị phân của archive nhưng có thể làm **workload training không đại diện**.

### 6.3. Cờ GC và giới hạn theo JDK

Trên JDK 24–25, một số tối ưu AOT **archived heap objects** không hoạt động với **ZGC** do cách lưu object khác cơ chế của G1 và một số GC khác. **JDK 26 (JEP 516)** đã cải thiện AOT object caching để làm việc với **mọi garbage collector, bao gồm ZGC**.

Đây là thay đổi **phụ thuộc phiên bản**: không nên ghi hướng dẫn chung “AOT cache không chạy với ZGC” cho JDK 26+, nhưng cũng không nên kỳ vọng mọi tối ưu JDK 26 sẵn có trên JDK 24. Khi thử `-XX:+UseZGC`, cần xem bản JDK, loại tối ưu được sử dụng và log, chứ không suy ra chỉ từ việc ứng dụng chạy được.

## 7. Bảng chẩn đoán khi cache bị từ chối hoặc không có tác dụng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/khắc phục |
| --- | --- | --- |
| Cache tồn tại nhưng startup không cải thiện | Workload training chưa nạp các class nóng; custom loader chiếm phần lớn app; giới hạn I/O/DB | Xem `-Xlog:class+load=info`, profiling, mở rộng workload; đo riêng startup và ready-time. |
| `AOTMode=on` báo lỗi rồi dừng | Archive không tương thích với JAR, JDK, OS/CPU, JVM flags hoặc file bị thiếu | Xem `-Xlog:cds=info`; build cache lại từ đúng artifact/runtime. |
| `AOTMode=auto` vẫn chạy nhưng class không từ shared archive | JVM fallback không dùng cache | Đọc log; thử `on` trong môi trường kiểm thử để fail-fast và biết nguyên nhân. |
| Thêm `-javaagent` thì archive không còn được dùng | Agent có `ClassFileLoadHook` hoặc sửa định nghĩa lớp | Test không agent/có agent; xác định transformer, cấu hình lại hoặc yêu cầu hỗ trợ từ vendor. |
| Class của plugin luôn load động | Được định nghĩa bởi custom class loader | Xem `class.getClassLoader()` và log nguồn class; không coi đó là lỗi khi các class khác vẫn cached. |
| JAR thay đổi, cache cũ không dùng được | Binary/metadata classpath không còn khớp | Regenerate cache trong pipeline build/deploy, không sửa trực tiếp JAR sau training. |
| Chuyển Java 24 → Java 25 | AOT cache phụ thuộc **phiên bản JDK** | Tạo cache mới bằng chính JDK 25; không tái sử dụng `.aot` của Java 24. |
| Dùng `-cp classes` hoặc `--module-path` với exploded directories | Hạn chế archiving/CDS với thư mục không rỗng | Đóng gói class thành JAR/modular JAR, duy trì classpath cố định. |
| Cache dùng được với G1 nhưng lợi ích kém trên ZGC ở JDK 24 | Một số archived heap optimization bị giới hạn bởi GC | Kiểm thử riêng và ghi rõ phiên bản; JDK 26+ đã bổ sung JEP 516. |
| Copy ví dụ `-XX:AOTCacheOutput=...` vào JDK 24 nhưng JVM không nhận | Đây là cải tiến CLI từ JDK 25 | Trên JDK 24 dùng hai lệnh `record` và `create`. |
| Lớp có kết quả sai khi đổi agent hoặc class loader | Xung đột về instrument/loader hoặc phụ thuộc vào môi trường | Ưu tiên kiểm tra tính đúng đắn, tạm bỏ AOT để phân lập nguyên nhân; không “bật ép” cache. |

## 8. Thiết kế ma trận kiểm thử AOT cache

Đo AOT theo cách **tách các biến**, không so sánh hai tập JVM flags hoàn toàn khác nhau rồi quy mọi chênh lệch cho AOT.

| Kịch bản | JDK | Loader / agent | JVM mode | Điều cần kiểm tra |
| --- | --- | --- | --- | --- |
| A. Baseline | 24 | System loader, không agent | `AOTMode=off` | Thời gian khởi động không dùng archive AOT. |
| B. Cache chuẩn | 24 | System loader, không agent | `auto + AOTCache` | Cache có nạp được không, class nào từ shared archive? |
| C. Fail-fast | 24 | System loader, không agent | `on + AOTCache` | Xác minh cache thực sự được chấp nhận. |
| D. Loader riêng | 24 | `URLClassLoader` ở nhánh `custom` | `auto + AOTCache` | Class plugin không mặc nhiên được AOT-link; app/JDK classes có thể vẫn được cache. |
| E. Agent | 24 | Có agent instrumentation thật | `auto` hoặc kiểm thử `on` | Cache bị từ chối hay giảm phạm vi? Agent có sửa class? |
| F. Thay JAR | 24 | JAR khác bản training | `on + cache cũ` | Kỳ vọng cache không tương thích; xây lại. |
| G. Nâng JDK | 25 | Cùng source/JAR build cho JDK 25 | Cache **tạo mới** bằng 25 | Test cú pháp JEP 514, method profiles JEP 515; không dùng cache của 24. |

### Kiểm tra cache được dùng, thay vì chỉ đo thời gian

**A. Lượt baseline không dùng cache** (trên JDK 24):

```bash
java -XX:AOTMode=off \
     -cp aot-demo.jar AotDemo warm
```

**B. Lượt dùng cache và ghi log**:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot \
     -Xlog:cds=info -Xlog:class+load=info \
     -cp aot-demo.jar AotDemo warm
```

**C. Lượt buộc tương thích**:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot \
     -Xlog:cds=info \
     -cp aot-demo.jar AotDemo warm
```

Trên PowerShell, chuyển mỗi lệnh thành **một dòng** như ở mục 3. Nếu muốn ghi log ra tệp, có thể dùng `-Xlog:cds=info:file=cds.log` trên HotSpot; tránh ghi đè giữa các lần thử để không làm mất bằng chứng.

Khi đọc `class+load`, tìm **`source: shared objects file`** ở class phù hợp; thông báo JDK/HotSpot có thể khác nhau giữa các bản. Không mặc định rằng mọi class trong JAR đều được cached. Để có kết quả định lượng, còn cần đo **cold start**, thời gian đạt trạng thái ready, CPU và bộ nhớ (RSS), số lần GC; chạy lặp lại nhiều lần, cùng JDK, cùng JAR, cùng OS/CPU và máy ở trạng thái tương đương.

**Không bịa số liệu hiệu năng:** Bài này thiết kế phép thử và dấu hiệu xác minh, không khẳng định AOT giúp giảm một tỷ lệ % cố định. Với ứng dụng rất nhỏ như `AotDemo`, chi phí khởi động JVM có thể che mất khác biệt.

## 9. Nâng lên JDK 25/26: giữ kiến thức, đổi đúng tùy chọn

### JDK 25 – Tạo cache bằng một lệnh (JEP 514)

Với **JDK 25**, thay vì gọi `record` rồi `create` thủ công, có thể dùng:

```bash
java -XX:AOTCacheOutput=app25.aot \
     -cp aot-demo.jar AotDemo warm
```

JVM thực hiện các giai đoạn cần thiết để tạo cache tự động. Sau đó:

```bash
java -XX:AOTCache=app25.aot \
     -cp aot-demo.jar AotDemo warm
```

**Phải sử dụng JDK 25 cho cả hai lệnh trên.** `app25.aot` **không** phải bản nâng cấp của `app.aot` đã tạo bằng Java 24; cần tái tạo từ JDK 25 cùng artifact hợp lệ. Việc JEP 514 rút gọn CLI **không bỏ qua** quy tắc tương thích với agent, class loader và module.

**JEP 515** trong Java 25 bổ sung lưu **method execution profiles**, giúp JIT có thông tin sớm hơn khi startup. Trên Java 24, **không** nói AOT cache đã có toàn bộ profile/machine-code optimization của các JDK về sau.

### JDK 26 – AOT object caching với mọi GC (JEP 516)

JDK 26 thay đổi cách dựng archived heap objects để hỗ trợ **bao gồm ZGC**. Với workload dùng ZGC, điều này có thể mở thêm lợi ích từ AOT so với JDK 24/25. Nhưng các ràng buộc về danh tính ứng dụng, thời điểm training, classloader và instrumentation **vẫn cần kiểm tra**, không vì đổi GC mà tự hết các hạn chế khác.

**Quy trình nâng cấp an toàn:**

1. Chọn phiên bản **JDK đang được hỗ trợ** làm đích deployment.
2. Dùng chính JDK đó để chạy training và dựng cache.
3. Giữ nguyên artifact JAR, đường classpath/module path và bộ flags liên quan khi chạy production.
4. Kiểm thử với **agent, custom loader, GC, JIT và container image** thực tế.
5. Bắt đầu production bằng **`AOTMode=auto`** khi cần fallback; chỉ dùng fail-fast trong kiểm chứng/kiểm soát có chủ đích.

## 10. Nguyên tắc vận hành và bảo mật

- **Cache là output của build/training**, không phải thư viện chung dùng được mọi JDK. Phiên bản JDK, kiến trúc CPU và OS thay đổi thì cần rebuild.
- **Không sửa, “patch” hoặc truyền cache giữa các artifact không tương thích** để ép JVM sử dụng; nếu cache không hợp lệ, tái tạo bằng pipeline có thể kiểm toán.
- **Không lưu bí mật training vào cấu hình ví dụ.** Lượt training phải dùng dữ liệu giả lập và cấu hình kiểm soát. Đánh giá rủi ro cache chứa trạng thái đối tượng được archived; áp dụng quyền đọc tệp và chính sách artifact phù hợp.
- **Không bỏ agent bảo mật/giám sát bắt buộc** chỉ để AOT hoạt động; kiểm tra khả năng tương thích hoặc chọn chạy không cache.
- Với **custom loader** của plugin/framework, xác định phần code nào do loader riêng định nghĩa; đừng đoán tỷ lệ lớp được cached từ kích thước `.aot`.
- Khi đánh giá hiệu năng, luôn xác minh **đúng nghiệp vụ, sẵn sàng nhận request, tỉ lệ lỗi và các giới hạn tài nguyên** trước khi xét tốc độ startup.

## 11. Checklist và câu hỏi tự đánh giá

- [ ] Phân biệt **AOT class loading/linking**, **CDS**, **AOT cache** và **native image**.
- [ ] Biết ba giai đoạn **record → create → run** của **JDK 24**; không nhầm `-XX:AOTCacheOutput` của **JDK 25**.
- [ ] Đóng gói đầu vào thành **JAR** ổn định, giữ thứ tự classpath/module và phiên bản runtime.
- [ ] Phân biệt class do **application/platform/bootstrap loader** định nghĩa với class do **custom loader** tự định nghĩa.
- [ ] Kiểm tra tác động thực của `-javaagent`/JVMTI hooks thay vì kết luận tất cả agent đều tương thích hoặc đều bị cấm.
- [ ] Biết `AOTMode=auto` có fallback và `AOTMode=on` fail-fast trên **JDK 24**.
- [ ] Sử dụng `-Xlog:cds` và `-Xlog:class+load=info` để xác nhận cache có hiệu lực.
- [ ] Tái tạo cache khi nâng JDK, đổi OS/CPU, JAR hoặc cấu hình có ảnh hưởng class loading.
- [ ] Phân biệt hạn chế ZGC của một số tối ưu JDK 24/25 với cải tiến **JEP 516 ở JDK 26**.

**Câu hỏi 1:** Vì sao cache tạo từ `AotDemo warm` không bảo đảm tối ưu cho `PluginFeature` trong `AotDemo custom`? **Vì training chưa đi qua nhánh đó và class plugin do custom `URLClassLoader` định nghĩa**, không thỏa giả định archiving JDK 24 cho application loader.

**Câu hỏi 2:** Khi bật `-javaagent`, chương trình vẫn chạy và kết quả đúng; có thể khẳng định cache đã được dùng không? **Không.** `auto` có thể fallback; cần xem `-Xlog:cds` và class load source, thử `on` trên môi trường kiểm thử.

**Câu hỏi 3:** Tại sao không nên chia sẻ `app.aot` giữa image JDK 24 và JDK 25? **Cache gắn chặt với phiên bản JDK**; phải rebuild trên JDK đích.

**Câu hỏi 4:** Nếu app dùng ZGC trên JDK 24 không tận dụng tốt archived heap objects, có phải Java 26 cũng vậy? **Không**; Java 26 đã bổ sung **JEP 516** cho mọi GC, nhưng vẫn phải đo và kiểm tra lớp thực sự dùng archive.

## Tài liệu chính thức còn áp dụng

1. [OpenJDK – JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): nền tảng JDK 24, liên kết trước và hạn chế consistency/class loader/agent.
2. [Oracle Java SE 24 – The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache` và `AOTClassLinking`.
3. [Oracle Java SE 24 – Application Class Data Sharing](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#application-class-data-sharing): giới hạn nonempty directories, classpath/module path, flags, các tùy chọn logging `-Xlog:cds`.
4. [Oracle Java SE 24 – ClassLoader](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ClassLoader.html): loader nền tảng, application loader, custom loader, quy tắc định nghĩa class.
5. [Oracle Java SE 24 – JVM TI](https://docs.oracle.com/en/java/javase/24/docs/specs/jvmti.html) và [Java Instrumentation API](https://docs.oracle.com/en/java/javase/24/docs/api/java.instrument/java/lang/instrument/package-summary.html): `ClassFileLoadHook`, class file transformer và thay đổi đường tìm class.
6. [OpenJDK – JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) và [Oracle Java SE 25 – The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): `AOTCacheOutput` từ Java 25.
7. [OpenJDK – JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): mở rộng loại dữ liệu cache trong Java 25.
8. [OpenJDK – JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) và [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): cải tiến archived objects/ZGC.
9. [Spring Framework – JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): yêu cầu classpath JAR, tính tương thích khi dùng framework và ví dụ AOT theo phiên bản.
