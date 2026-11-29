# Lập ma trận tương thích source, binary và hành vi từ Java 21 hoặc Java 23

> **Chương: Nâng cấp ứng dụng lên Java 24.** Khi chuyển một ứng dụng từ **Java 21 (LTS)** hoặc **Java 23 (non-LTS)** lên **Java 24**, không thể kết luận “tương thích” chỉ vì `javac` thành công hoặc JVM khởi động được. Cần kiểm tra ít nhất **ba trục độc lập**: **source compatibility** (mã nguồn biên dịch bằng JDK mới), **binary compatibility** (JAR/class files và dependencies liên kết, nạp và chạy được) và **behavioral compatibility** (chức năng, bảo mật, hiệu năng và vận hành không bị thay đổi ngoài ý muốn). Java 24 phát hành **03/2025**, là bản **non-LTS**; tại **29/11/2026**, kế hoạch production lâu dài nên chọn một JDK **còn được bảo trì**, ví dụ **Java 25 LTS**, nhưng ma trận Java 21/23 → 24 vẫn là bước phân tích có ích cho mọi lộ trình 21 → 25/27. Chỉ nên áp dụng những hướng di trú **còn hữu hiệu trên JDK hiện hành**, không giữ cờ tương thích đã lỗi thời làm giải pháp lâu dài.

## 1. Hiểu đúng ba lớp tương thích

| Lớp | Câu hỏi phải trả lời | Dữ liệu cần kiểm tra | Dấu hiệu không tương thích |
| --- | --- | --- | --- |
| **Source** | Mã `.java` hiện tại có biên dịch với `javac` JDK 24, đúng Java language level và APIs mục tiêu? | Compiler errors/warnings, annotation processors, `--release`, dependencies dùng để biên dịch | `cannot find symbol`, signature thay đổi, API bị xóa, bộ xử lý annotation không chạy |
| **Binary / linkage** | JAR/class file **đã biên dịch** trên 21/23 có chạy được với JVM 24 và các dependencies mới không? | Class-file major/minor, module graph, classloader, libraries, SPI/JNI/agents | `UnsupportedClassVersionError`, `NoSuchMethodError`, `NoClassDefFoundError`, `IllegalAccessError`, native loading errors |
| **Behavioral / operational** | Với cùng dữ liệu, dịch vụ có giữ **kết quả nghiệp vụ, mức bảo mật, SLA và tài nguyên** chấp nhận được? | Integration/contract tests, TLS handshake, locale/time zone, GC/JIT, monitoring và performance | Thay đổi định dạng ngày tiền, TLS fail, code phụ thuộc Security Manager bị hỏng, p99 tăng, memory pressure |

Các trục này **có liên quan nhưng không suy ra nhau**:

- **Source PASS, binary FAIL:** mã mới biên dịch thành công trên JDK 24 nhưng production vô tình chạy **JVM 21**, hoặc trộn JAR có ABI/API khác phiên bản.
- **Binary PASS, behavior FAIL:** class files Java 21 vẫn được JVM 24 load, nhưng **TLS_RSA cipher suites bị disable**, khiến kết nối tới một peer cũ thất bại.
- **Source FAIL, binary vẫn có thể PASS:** mã nguồn dùng API đã thay đổi có thể không biên dịch lại, trong khi **JAR cũ** vẫn chạy được ở một số đường thực thi.
- **Mọi unit test PASS, production vẫn có thể FAIL:** một nhánh JNI/TLS, annotation-generated code hoặc native launcher chỉ xuất hiện trong deployment thực.

```mermaid
flowchart TD
    A["Artifact và baseline JDK 21/23"] --> B["Binary: chạy artifact cũ trên JVM 24"]
    A --> C["Source: biên dịch lại bằng javac 24"]
    B --> D["Runtime: liên kết module, classloader, native deps"]
    C --> D
    D --> E["Behavior: nghiệp vụ, TLS, locale, GC, latency"]
    E --> F{"Tất cả gate đạt?"}
    F -->|Có| G["Canary / staged rollout và monitor"]
    F -->|Không| H["Phân loại lỗi + sửa + lặp lại test"]
    H --> B
```

**Mục tiêu của ma trận** là xác định *mình đang kiểm tra điều gì, bằng bằng chứng nào*, tránh thay đổi code và JDK đồng thời rồi không xác định được nguyên nhân regression.

## 2. Điểm xuất phát Java 21 và Java 23 khác nhau ra sao?

| Yếu tố | **Từ Java 21 → Java 24** | **Từ Java 23 → Java 24** |
| --- | --- | --- |
| Vòng đời release | 21 là **LTS**, nhiều hệ thống sản xuất tiếp tục nhận vá theo vendor | 23 là **non-LTS**, thường là bước nâng theo chu kỳ sáu tháng |
| Số release đã bỏ qua | **22, 23 và 24** — phải rà thay đổi cả 3 | **24** — tập trung delta một release |
| Virtual threads | **JEP 444 final ngay từ 21**; JDK 24 JEP 491 giảm carrier pinning do `synchronized` | Virtual threads đã có; quan sát khác biệt monitor pinning |
| Foreign Function & Memory | **JEP 454 final ở JDK 22** — khác hẳn FFM preview trong JDK 21 | FFM API final đã hiện diện từ 22 |
| Annotation processing mặc định | **Thay đổi ở JDK 23:** `javac` không chạy processor từ classpath nếu không yêu cầu/cấu hình rõ | Chính sách này **đã tồn tại** ở JDK 23, thường không phải delta mới |
| Locale data | **COMPAT locale provider bị bỏ ở JDK 23**; cần chuyển sang CLDR và test i18n | Thay đổi đó đã xảy ra khi đến 23 |
| Security Manager | Từ 21 API bị deprecated for removal nhưng một số cách dùng còn chạy; **JDK 24 vô hiệu hóa vĩnh viễn** | JDK 23 còn giai đoạn trước JEP 486; sang 24 bị disable |
| ZGC | 21 có lựa chọn non-generational/generational; 23 generational mặc định; **24 bỏ non-generational** | 23 generational mặc định nhưng còn mode cũ; 24 chỉ còn mode generational |
| Internal Unsafe | JDK 23 đánh dấu memory-access methods **for removal**; JDK 24 bắt đầu cảnh báo runtime | JDK 23 có compile warning, sang 24 thêm runtime warning |
| TLS static RSA | Chỉ disabled theo danh sách/config cũ | **JDK 24 SunJSSE thêm `TLS_RSA_*` vào mặc định disabled** trong cả hai lộ trình |
| Windows x86-32 | Windows 32-bit port đã deprecated trong 21; bị **xóa ở 24** | Bị xóa ở 24 |
| New APIs | Có thêm Stream Gatherers, Class-File API, ML-KEM, ML-DSA... | Các API được final/triển khai trong 24 cũng là phần mới |
| Preview từ bản cũ | Preview bytecode Java 21 **không chạy nguyên trên 24** | Preview bytecode Java 23 **không chạy nguyên trên 24** |

**Không được rút gọn Java 21 → 24 thành chỉ các JEP phát hành ở 24.** Ngoài delta 24, cần kiểm tra các thay đổi Java 22/23, ví dụ FFM chuyển từ preview thành final, mặc định annotation processing và COMPAT locale provider.

### Không nhất thiết phải qua 22 rồi 23

Không có yêu cầu phải triển khai Java 22, sau đó 23, mới lên 24. Có thể **nâng thẳng JDK 21 → 24**, nhưng **phải kiểm kê các thay đổi tích lũy và dependencies** trong những release trung gian. Với production cuối 2026, **21 LTS → 25 LTS** thường có ý nghĩa vận hành hơn triển khai Java 24 non-LTS như đích lâu dài.

## 3. Ma trận SOURCE compatibility — biên dịch mã cũ bằng JDK mới

**Source compatibility** xét khả năng mã hiện có **được phân tích và biên dịch bởi compiler đích** dưới một mức Java language/API đã chọn.

| Hạng mục source | Java 21 → 24 | Java 23 → 24 | Việc cần làm |
| --- | --- | --- | --- |
| Mã chỉ dùng Java SE ổn định và target 21/23 | Thường biên dịch lại được | Thường biên dịch lại được | Dùng `javac --release 21` hoặc `--release 23` cho contract tương ứng |
| API bị xóa giữa các release | **Kiểm tra JDK 22, 23, 24** | Kiểm tra JDK 24 | Xem migration guides; không cố che lỗi compiler |
| Annotation processor tự được dò trên classpath | **Không còn chạy ngầm từ javac JDK 23** | Đã thay ở JDK 23 | Cấu hình processor path/class và chính sách `-proc:full` rõ ràng |
| Preview source Java 21 | Phải cập nhật code sang cú pháp/API tương ứng JDK 24 hoặc final API | — | Không dùng `--enable-preview --release 21` trên compiler JDK 24 |
| Preview source Java 23 | — | Phải cập nhật/biên dịch lại với preview của **JDK 24** | Bám JEP tương ứng, không chỉ bật flag |
| API JDK internal | Có thể mất khả năng truy cập/đã bị deprecate | Tương tự | `jdeps --jdk-internals`; thay bằng supported APIs |
| Lombok, MapStruct, processors, bytecode tooling | Cần bản công cụ hiểu compiler JDK 24 | Tương tự | Cập nhật thư viện/compiler plugin trước, verify generated sources |
| Dependencies Java 24-only | Không tồn tại trong contract 21 | Không tồn tại trong contract 23 | Dùng `--release 24` và xác nhận chấp nhận bỏ khả năng chạy runtime cũ |

### 3.1. Dùng `--release`, không chỉ `-source`/`-target`

Trên **JDK 24**, các lệnh sau có mục đích khác nhau:

```sh
# Giữ Java language/API contract Java 21:
javac --release 21 -d out-21 src/com/example/Main.java

# Giữ Java language/API contract Java 23:
javac --release 23 -d out-23 src/com/example/Main.java

# Chủ động chọn Java 24 APIs và class-file target:
javac --release 24 -d out-24 src/com/example/Main.java
```

**`--release N`** đồng thời kiểm tra **cú pháp, standard library APIs và bytecode target** phù hợp release N. Đây là lựa chọn đúng hơn `-source N -target N` nếu cần tránh code vô tình dùng API chỉ xuất hiện ở JDK mới.

**Quan trọng:**

- `--release 21` không có nghĩa ứng dụng “chạy như JVM 21” về GC, TLS, locale, JIT hoặc defaults.
- `--release 21` không bảo đảm thư viện bên thứ ba cũng đã biên dịch cho 21.
- `--release 24` tạo class files **không chạy được trên JVM 21/23**.
- `--release` phải là **giá trị compiler được hỗ trợ**; một JDK sau này có thể ngừng hỗ trợ biên dịch cho release quá cũ. Kiểm tra `javac --help` của đúng JDK.
- **Preview features** chỉ dành cho **release của `javac` đang chạy**; compiler JDK 24 không dùng `--enable-preview --release 23` để biên dịch lại source preview 23.

### 3.2. Annotation processing: thay đổi đã xảy ra ở JDK 23

Kể từ **JDK 23 (JDK-8321314)**, `javac` **không mặc định tự chạy annotation processors** chỉ vì chúng xuất hiện trên classpath. Một dự án chuyển thẳng từ JDK 21 sang 24 có thể gặp:

- Không tạo được generated sources / implementation classes.
- Các lớp kiểu `GeneratedMapper`, `Dagger...`, factory/serialization adapters không có.
- Build qua unit tests đơn giản nhưng packaged code thiếu những tệp được sinh.

Cấu hình compiler rõ ràng, ví dụ **chỉ minh họa `javac` với đường dẫn placeholder**:

```sh
javac --release 21 -proc:full \
  --processor-path libs/processor-and-dependencies.jar \
  -cp libs/application-api.jar \
  -d out \
  src/com/example/Main.java
```

Trong dự án Maven/Gradle, cập nhật compiler plugin và khai báo **annotation processor dependencies/path** theo tài liệu phiên bản đang dùng. **Không khuyên quay lại tự động thực thi bất kỳ processor nào được nhét lên classpath**: cấu hình rõ processor và nguồn dependencies an toàn hơn.

### 3.3. API thực sự đã bị xóa

Oracle JDK 24 Migration Guide liệt kê:

| Release xóa | Ví dụ Java SE API | Lộ trình bị ảnh hưởng |
| --- | --- | --- |
| **JDK 22** | `Thread.countStackFrames()` | 21 → 24 |
| **JDK 23** | `Thread.suspend()`, `Thread.resume()`, một số `ThreadGroup` APIs; một số `javax.management.loading.MLet*` types | 21 → 24 |
| **JDK 24** | `java.awt.Window.warningString`, `javax.naming.Context.APPLET` | **Cả 21 → 24 và 23 → 24** |

Đây là **danh sách ví dụ dựa theo migration guide**, không phải mọi thay đổi ở thư viện và JDK internals. Những API **đã removed thật** có thể gây compiler error với source và binary-link error với class files cũ. **Không nhầm với `@Deprecated(forRemoval=true)`**: nhiều API bị đánh dấu để loại bỏ **vẫn tồn tại** ở JDK 24.

## 4. Ma trận BINARY compatibility — JAR/class files và linkage

**Binary compatibility** là khả năng code đã biên dịch tiếp tục **nạp class và giải quyết các liên kết** với JVM và các libraries khi chạy. Java SE thường duy trì khả năng chạy class files không dùng preview từ những release cũ, **nhưng điều đó không là cam kết rằng mọi application binary hay JNI library đều hoạt động nguyên trạng**.

| Artifact / thành phần | JVM 21 | JVM 23 | JVM 24 | Điều kiện |
| --- | --- | --- | --- | --- |
| Class file **Java 21, major 65.0** không preview | **Hỗ trợ** | **Hỗ trợ** | **Hỗ trợ** | Nếu dependencies, APIs, access và behavior tương thích |
| Class file **Java 23, major 67.0** không preview | **Không hỗ trợ** | **Hỗ trợ** | **Hỗ trợ** | JVM 21 chưa biết major 67 |
| Class file **Java 24, major 68.0** không preview | **Không hỗ trợ** | **Không hỗ trợ** | **Hỗ trợ** | Không chạy JVM cũ hơn 24 |
| Class file **Java 21 preview, major 65.65535** | Chỉ **JDK 21 có `--enable-preview`** | **Không** | **Không** | Preview bytecode bị ràng buộc release |
| Class file **Java 23 preview, major 67.65535** | **Không** | Chỉ **JDK 23 có `--enable-preview`** | **Không** | Phải biên dịch lại theo quy tắc release mới |
| Class file **Java 24 preview, major 68.65535** | **Không** | **Không** | Chỉ **JDK 24 có `--enable-preview`** | Không nên giữ làm artifact lâu dài |
| JAR từ 21/23 chỉ dùng API có trong 24 | Theo target | Theo target | **Có khả năng chạy** | Cần kiểm thử linkage và runtime behavior |
| JAR có lời gọi API đã **removed** ở 24 | Tùy JDK cũ | Tùy JDK cũ | **Có thể lỗi khi gọi** | Ví dụ `NoSuchMethodError` hoặc `NoSuchFieldError` |
| JNI DLL / native agent | Theo OS/ABI JVM | Theo OS/ABI JVM | Theo OS/ABI JVM | **Không** được nhầm Java class-file compatibility với native binary compatibility |

**Đây là tương thích class-file, không phải kiểm thử sản phẩm.** Một class file 65.0 có thể được JVM 24 load, nhưng code phụ thuộc `SecurityManager` hoặc một TLS peer lỗi thời vẫn thay đổi hành vi.

### 4.1. Preview bytecode không mang sang release tiếp theo

JVM đánh dấu những class files phụ thuộc preview bằng **minor version 65535**, ví dụ:

```text
Java 21: 65.0      (normal), 65.65535      (preview)
Java 23: 67.0      (normal), 67.65535      (preview)
Java 24: 68.0      (normal), 68.65535      (preview)
```

**Quy tắc:** class file `65.65535` chỉ được JVM **Java 21** chấp nhận khi bật preview của chính Java 21; JVM Java 24 không chạy được nó **ngay cả khi có `--enable-preview`**. Tương tự với `67.65535`. Khi một JEP preview chuyển trạng thái/đổi API, cần **sửa mã nguồn, biên dịch lại trên target release và kiểm thử**.

Để kiểm tra một class file:

```sh
# Ví dụ, lớp được build ở out-21:
javap -verbose -classpath out-21 com.example.Main
```

Tìm hai dòng **`major version`** và **`minor version`**. Trong các JAR lớn, cần khảo sát **nhiều classes và dependencies**, không kết luận cả artifact chỉ từ class `Main`.

### 4.2. Binary-link errors và nguyên nhân

| Lỗi | Ý nghĩa thường gặp | Kiểm tra trước |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class file có major mới hơn JVM, hoặc preview bytecode không phù hợp | `java --version`, `javap -verbose`, compiler `--release` |
| `NoSuchMethodError` | Bytecode gọi method **không có signature tương ứng** ở runtime | Dependency versions, API đã removed, mixed JAR |
| `NoSuchFieldError` | Trường được tham chiếu không có/đã thay descriptor | API removals, dependency/classpath conflict |
| `NoClassDefFoundError` | JVM không thể định nghĩa/nạp class cần thiết | Dependencies, module graph, initialization failure |
| `ClassNotFoundException` | Classloader chủ động tìm nhưng không thấy class | Classpath, modules, generated classes, SPI |
| `IllegalAccessError` | Binary truy cập member/package/module không còn được phép | JPMS, access modifiers, runtime libraries |
| `InaccessibleObjectException` | Deep reflection tới phần tử không mở cho code gọi | Reflection/JPMS opens; không dựa vào lách quyền |
| `ServiceConfigurationError` | ServiceLoader không tìm hoặc không thể tạo provider | `META-INF/services`, module `provides/uses`, runtime image |
| `UnsatisfiedLinkError` | DLL/SO/JNI library thiếu, sai ABI hoặc không tải được | Native architecture, loader path, transitive libs |
| `VerifyError` / `ClassFormatError` | Instrumentation, generated bytecode hoặc class-file format không hợp lệ | ASM/Byte Buddy/agent/plugin version cho class major 68 |

**Không chọn workaround chỉ từ tên exception.** `NoClassDefFoundError` có thể xuất phát từ lỗi **static initializer** trước đó; một `UnsatisfiedLinkError` có thể do **transitive native DLL** chứ không phải chỉ missing file.

### 4.3. Chạy artifact cũ trước khi compile lại

Oracle khuyên **thử chạy application cũ trên JDK đích trước khi biên dịch lại**. Điều này giúp tách:

- **Runtime incompatibility**: class cũ không chạy vì API/module/security/native environment.
- **Compile-tool incompatibility**: compiler/plugin/annotation processors hoặc source syntax không tương thích JDK mới.

Ví dụ có một JAR **đã build trên JDK 21** và main class `com.example.Main`:

```sh
# Không rebuild trước bước baseline runtime:
java --version
java -cp dist/app-21.jar com.example.Main
```

Dùng đúng JDK 24 cho lần chạy target, còn baseline thực hiện riêng trên JDK 21 hoặc JDK 23. Nếu JAR có manifest `Main-Class` phù hợp, có thể dùng `java -jar dist/app-21.jar`.

**Không dùng chính một JDK 24 binary rồi đổi tên thư mục để giả vờ có JDK 21/23**: test matrix cần **runtime thật**, có vendor/patch và artifact checksum rõ ràng.

### 4.4. Các công cụ quan sát static dependencies

```sh
# JDK 24: tìm module cần bởi JAR.
jdeps --print-module-deps --class-path "libs/*" dist/app.jar

# Phát hiện phụ thuộc JDK internal APIs.
jdeps --jdk-internals --recursive --class-path "libs/*" dist/app.jar

# Báo cáo references tới APIs deprecated for removal.
jdeprscan --release 24 --for-removal --class-path "libs/*" dist/app.jar

# Xem module descriptor của modular JAR.
jar --describe-module --file dist/app.jar
```

**Cần chuẩn bị các dependencies ở đúng đường dẫn**. `jdeps` là **phân tích tĩnh**: reflection, dynamic class loading, native calls, runtime-generated classes và cấu hình ServiceLoader có thể không được xác định hết. `jdeprscan` chỉ giúp phát hiện APIs được đánh dấu deprecated; nó không thay thế việc đối chiếu **removed API list** hay chạy ứng dụng.

**Đừng chỉ dùng `jdeps --ignore-missing-deps`** rồi coi kết quả là “hết lỗi”: tùy chọn đó có thể che mất phần chính bạn đang cần điều tra.

### 4.5. Multi-release JAR, modules và Java agents

Khi một JAR có thư mục `META-INF/versions/`, JVM có thể chọn class file khác nhau theo runtime feature version. Hãy kiểm tra **tất cả variants quan trọng** bằng `jar tf` và `jdeps --multi-release 24` khi thích hợp.

Nếu dùng module system:

- Kiểm tra `module-info.class`, `requires/exports/opens/uses/provides`.
- Kiểm tra `ServiceLoader` và provider modules được đóng vào runtime image.
- Không dùng `--add-opens` bừa bãi làm phương pháp nâng cấp lâu dài; chỉ là workaround có kiểm soát cho dependencies chưa được sửa.
- Cập nhật Java agents, instrumentation và bytecode frameworks để hiểu **class file major 68** của JDK 24.
- Với `jlink`, phải giữ **module graph thực sự cần tại runtime**, đặc biệt phần dịch vụ, timezone/charset hoặc các modules phụ thuộc.

## 5. Ma trận BEHAVIOR compatibility — những điểm Java 24 dễ gây thay đổi

| Vùng ảnh hưởng | **Java 21 → 24** | **Java 23 → 24** | Gate kiểm thử |
| --- | --- | --- | --- |
| **Security Manager** | Từ cơ chế đã deprecated → **vĩnh viễn disable** theo JEP 486 | **Disable** ở JDK 24 | Startup, authorization path, sandbox/permission assumptions |
| **TLS cipher suite policy** | `TLS_RSA_*` mặc định disabled theo policy JDK 24 | Tương tự | TLS 1.2/1.3 handshake, mTLS, certificate/hostname validation |
| **sun.misc.Unsafe** | Có thêm JEP 471 (terminal deprecation) rồi JEP 498 (runtime warnings) | JEP 498 thêm runtime warnings | Startup/logs, `=debug`, `=deny` trong CI |
| **JNI/FFM restricted access** | JEP 472 chuẩn bị siết native access; FFM final từ 22 | JEP 472 warnings | Native library loads, logs, proper `--enable-native-access` |
| **ZGC** | Từ lựa chọn mode 21 → chỉ còn **generational** | Non-generational bị xóa trong 24 | GC init logs, stalls, live set, latency |
| **Virtual threads/synchronized** | JEP 491 giảm pinning khi virtual thread bị chặn do Java monitors | Tương tự | Concurrency, deadlock/starvation, throughput/p99 |
| **Default/locale/time zones** | COMPAT provider đã bỏ từ JDK 23; CLDR/tzdata updates | CLDR/tzdata/locale updates | Golden tests định dạng date/number/currency, timezone |
| **GC/JIT** | G1 JEP 475 và nhiều thay đổi VM 22–24 | JEP 475 | CPU/heap/GC logs/JFR, p95/p99, startup |
| **Platform port** | Windows x86-32 deprecated từ 21 → **removed** 24 | Windows x86-32 removed 24 | OS/CPU/JVM, JNI binary, installers |
| **Annotation processing** | Default khác từ 23 (ảnh hưởng **build behavior**) | Đã đổi ở 23 | Generated sources, processor outputs, build reproducibility |
| **Providers & crypto** | ML-KEM/ML-DSA được thêm trong 24 | Tương tự | `Security.getProviders()`, key formats, interop |
| **AOT/packaging** | JEP 483/493 thêm cơ chế tối ưu/build | Tương tự | Training cache phù hợp artifact, `jlink` module/runtime correctness |

**Không có con số hiệu năng JEP nào là cam kết throughput cho dịch vụ.** Ngay cả khi code không đổi, JIT/GC/CPU quotas, thread scheduling, object layouts và container setup có thể làm kết quả khác nhau.

### 5.1. Security Manager — khác biệt hành vi quan trọng

**JEP 486** của JDK 24 **vô hiệu hóa vĩnh viễn Security Manager**. Những ứng dụng từng dựa vào `System.setSecurityManager(...)`, security policy files hoặc sandbox theo quyền `Permission` **cần thay đổi kiến trúc bảo mật**, không chỉ thay runtime flag.

Hướng tiếp tục áp dụng hiện nay:

- Dùng **isolation ở OS/container/process**, policies ở service boundary và kiểm soát quyền truy cập phù hợp.
- Không dùng một `-Djava.security.manager=...` lỗi thời để “phục hồi” sandbox Java.
- Test các đường logic **đã từng giả định Security Manager chặn truy cập** — một số ứng dụng có thể chạy mà *không còn cơ chế bảo vệ ban đầu*.
- Với plugin system không tin cậy, thiết kế **process isolation, resource limits, authentication và serialization boundary** thay cho trust vào Security Manager.

### 5.2. TLS security defaults — handshake có thể đổi dù JAR không đổi

**JDK 24** mặc định thêm `TLS_RSA_*` vào **`jdk.tls.disabledAlgorithms`**. Các TLS 1.2 suites dùng **static RSA key exchange** không có forward secrecy và bị disabled mặc định. Điều này **khác** các TLS 1.2 suites dùng **ECDHE_RSA authentication** và các TLS 1.3 suites.

Ví dụ:

```text
TLS_RSA_WITH_AES_128_GCM_SHA256       # Static RSA KEX: default disabled
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 # ECDHE KEX + RSA signature: không khớp TLS_RSA_*
TLS_AES_128_GCM_SHA256                # TLS 1.3 suite
```

Nếu app không còn bắt tay được với server cũ:

1. Thu thập `javax.net.debug=ssl,handshake` trong môi trường test.
2. Xem **ServerHello** đã chọn gì hoặc nơi handshake bị từ chối.
3. Xác định TLS version, cipher, chứng chỉ, named groups và truststore.
4. Nâng cấp peer sang ECDHE+AEAD/TLS 1.3 thay vì gỡ restriction mặc định.
5. Không sử dụng `TrustManager` “trust all” để “test nhanh” khi lỗi bắt tay.

**Không ghi đè toàn bộ `jdk.tls.disabledAlgorithms` bằng danh sách cũ**: có thể vô tình cho phép lại thuật toán mà JDK mới cố ý chặn.

### 5.3. Locale / i18n và dữ liệu thời gian

Chuyển **21 → 24** đã qua bước **COMPAT locale provider bị bỏ trong JDK 23**. Tránh cấu hình `java.locale.providers=COMPAT` cũ; kiểm tra các ứng dụng phụ thuộc vào cách viết tháng, dấu phân cách số, biểu diễn tiền tệ, tên ngôn ngữ và dữ liệu CLDR/tzdata.

**Đừng so sánh trực tiếp chuỗi định dạng phụ thuộc default locale** nếu môi trường test dùng locale/time zone khác production. Ghi rõ `Locale`/`ZoneId` trong code nghiệp vụ, dùng golden tests theo ngữ cảnh và bảo toàn data contracts đã công bố.

## 6. Ma trận tính năng Java 24: standard, preview, incubator, experimental và VM change

Sau khi ứng dụng **đã tương thích**, nhóm mới nên quyết định có dùng tính năng Java 24 hay không. **Không nên gộp mọi JEP thành một nhóm “Java 24 APIs đã ổn định”.**

| JEP / khả năng | Trạng thái **trong Java 24** | Tác động đến source/binary/hành vi | Hướng dùng còn phù hợp trên JDK mới |
| --- | --- | --- | --- |
| **JEP 484 — Class-File API** | **Final / standard API** | Dành cho tool đọc/sinh/transform class files, có thể thay phụ thuộc internal ASM | Ưu tiên API chuẩn khi xây bytecode tooling |
| **JEP 485 — Stream Gatherers** | **Final / standard API** | Thêm `Stream.gather(...)` và `Gatherer` cho custom intermediate operation | Có thể dùng trên runtime có API; không phù hợp `--release 21` |
| **JEP 491 — Virtual Threads without Pinning under `synchronized`** | **VM improvement đã phát hành** | Không có syntax/API mới; thay đổi scheduling/scalability | Dùng virtual threads chuẩn, đo pinning còn lại ở native/FFM paths |
| **JEP 475 — Late Barrier Expansion for G1** | **HotSpot C2 implementation** | Giảm overhead compiler cho G1, không đổi semantics Java | Đo JIT/GC trên tải thật, không thêm “enable JEP475” flag |
| **JEP 483 — AOT Class Loading & Linking** | **Production capability, cần quy trình AOT cache** | Có thể giảm startup khi cache phù hợp | Tạo/training/cache artifact tương ứng, không bật “AOT” mù quáng |
| **JEP 493 — Linking Runtime Images without JMODs** | **Khả năng build/link runtime image** | Ảnh hưởng toolchain `jlink` và cách build JDK | Kiểm tra JDK build capabilities, không đồng nhất với JAR compatibility |
| **JEP 490 — ZGC generational-only** | **VM removal / behavior** | Cờ chọn non-generational không còn tác dụng | `-XX:+UseZGC`; kiểm tra GC logs/latency |
| **JEP 496 — ML-KEM** | **JCA/JCE implementation chuẩn** | Key encapsulation hậu lượng tử qua `KEM` provider | Dùng protocol đã chuẩn hóa, không suy TLS tự dùng hybrid |
| **JEP 497 — ML-DSA** | **JCA implementation chuẩn** | Ký số hậu lượng tử; kiểm thử key/certificate interop | Phân biệt signature và KEM, dùng đúng provider/suite |
| **JEP 487 — Scoped Values** | **Fourth Preview** | API preview JDK 24; code có thể thay giữa releases | **JDK 25 JEP 506 đã final**; viết code lâu dài theo API final |
| **JEP 499 — Structured Concurrency** | **Fourth Preview** | API + lifecycle của `StructuredTaskScope` thay đổi giữa preview rounds | Kiểm tra API chính xác JDK đích; **JDK 27 vẫn preview** |
| **JEP 478 — KDF API** | **Preview** | `javax.crypto.KDF` preview JDK 24 | **JDK 25 JEP 510 final**; ưu tiên API final hoặc provider thích hợp |
| **JEP 492 — Flexible Constructor Bodies** | **Third Preview** | Java syntax preview tại 24 | **JDK 25 JEP 513 final**; nên dùng bản final |
| **JEP 494 — Module Import Declarations** | **Second Preview** | Syntax preview tại 24 | **JDK 25 JEP 511 final**; cân nhắc Java minimum version |
| **JEP 495 — Simple Source Files and Instance Main Methods** | **Fourth Preview** | Syntax preview JDK 24 | **JDK 25 JEP 512 final**; không dùng source preview cũ nguyên trạng |
| **JEP 488 — Primitive Types in Patterns...** | **Second Preview** | Java language preview, có thể thay | Kiểm tra preview/final status của release đích trước khi đưa vào hệ thống |
| **JEP 489 — Vector API** | **Ninth Incubator** | `jdk.incubator.vector` cần add-module; API chưa là Java SE standard | Chỉ dùng có chủ đích cùng module/runtime đóng gói phù hợp |
| **JEP 450 — Compact Object Headers** | **Experimental HotSpot feature** | Không phải mặc định Java 24; flag experimental và thay đổi layout | Benchmark với đúng JDK/flags, không dùng làm baseline tự động |
| **JEP 486 — Disable Security Manager** | **Removal/behavior** | Sandbox cũ không hoạt động như trước | Loại bỏ thiết kế phụ thuộc Security Manager |
| **JEP 472/498 — Native/Unsafe warnings** | **Warnings / preparation for restrictions** | Log và chính sách runtime có thể đổi | Migrate FFM/VarHandle, kiểm thử `=deny` |

**Ba nguyên tắc quan trọng:**

1. **Final/standard** nghĩa API có hợp đồng Java SE ổn định **trong release nó được phát hành**, nhưng nếu bạn dùng API mới với `--release 21` thì compiler vẫn phải từ chối.
2. **Preview** chỉ chạy trên **đúng release**, thường cần `--enable-preview` cho source/VM; không đưa artifacts preview JDK 24 vào JVM 25/27 rồi kỳ vọng tương thích.
3. **Incubator** và **experimental** là những cơ chế khác preview, với module/flags/khả năng thay đổi riêng. Không dùng một cờ `--enable-preview` để cố bật mọi tính năng.

### Bài toán chọn đích giữa 2025 và cuối 2026

Nếu **mục tiêu kiến thức** là Java 24: dùng JDK 24 trong lab/CI riêng để tái hiện behavior và kiểm tra source/binary. Nếu **mục tiêu production hiện nay**: cân nhắc JDK 25 LTS/vendor được bảo trì, đối chiếu lại tính năng **đã final ở 25** và các tính năng **còn preview ở 27**.

**Không suy từ “JDK 24 có ML-KEM” thành “SunJSSE JDK 24 tự đàm phán TLS 1.3 hybrid ML-KEM”.** Việc tích hợp TLS hybrid là chủ đề riêng (JEP 527 trong JDK 27 và một số bản vá LTS theo vendor).

## 7. Ví dụ Java tự chứa: chụp baseline hành vi trên JVM 21, 23 và 24

Tạo file **`src/com/example/MigrationProbe.java`**. Chương trình dùng **chỉ các API Java 21 đã ổn định**, nên có thể biên dịch với `--release 21` rồi chạy **cùng một class artifact** trên ba JVM.

```java
package com.example;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.Charset;
import java.security.Security;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Arrays;
import java.util.Locale;
import javax.net.ssl.SSLContext;

public final class MigrationProbe {

    public static void main(String[] args) throws Exception {
        Locale vietnamese = Locale.forLanguageTag("vi-VN");

        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("charset=" + Charset.defaultCharset().name());
        System.out.println("defaultLocale=" + Locale.getDefault());
        System.out.println("defaultZone=" + ZoneId.systemDefault());

        String date = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.LONG)
                .withLocale(vietnamese)
                .format(LocalDate.of(2026, 11, 29));
        String number = NumberFormat.getNumberInstance(vietnamese)
                .format(1_234_567.89);

        System.out.println("viDate=" + date);
        System.out.println("viNumber=" + number);

        String constraints = Security.getProperty(
                "jdk.tls.disabledAlgorithms");
        System.out.println("TLS policy=" + constraints);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, null, null);

        String[] defaults =
                tls.getDefaultSSLParameters().getCipherSuites();
        System.out.println("TLS defaults count=" + defaults.length);
        System.out.println("TLS_RSA enabled-by-default count="
                + Arrays.stream(defaults)
                        .filter(s -> s.startsWith("TLS_RSA_"))
                        .count());

        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean=" + bean.getName());
        }
    }
}
```

### Biên dịch một lần theo Java 21

```sh
# Trên JDK 24, chỉ dùng API và bytecode target Java 21.
mkdir -p out-21
javac --release 21 -d out-21 src/com/example/MigrationProbe.java

# Xem major version; Java 21 class bình thường là 65.0.
javap -verbose -classpath out-21 com.example.MigrationProbe
```

### Chạy **cùng thư mục `out-21`** trên các JVM

```sh
# Mỗi lệnh sau phải chạy bằng JDK binary đúng version:
java -cp out-21 com.example.MigrationProbe

# Khi cần log GC của JVM target:
java -Xlog:gc*=info -cp out-21 com.example.MigrationProbe
```

Trong một CI matrix thật, **JDK 21/23/24 là ba runtime executables khác nhau**. Thu thập stdout thành những artifacts có tên theo JDK/vendor/patch, sau đó so sánh.

| Dòng output | Diễn giải đúng |
| --- | --- |
| `java.version`, `java.vendor`, `os.arch` | Chứng minh runtime thực tế; không dùng làm business result |
| `viDate`/`viNumber` | Phát hiện thay đổi CLDR/localization có thể ảnh hưởng UI hoặc data export |
| `TLS policy` | Security property của **JDK hiện tại**, khác system property |
| `TLS_RSA enabled-by-default count` | Tín hiệu chính sách, **không thay cho TLS handshake** |
| `GC bean` | Collector JVM hiện có; tên có thể thay theo phiên bản |
| `charset`/`defaultLocale`/`defaultZone` | Environment inputs cần cố định để test có thể tái lập |

**Không viết test assert cứng** rằng mọi runtime phải in cùng `TLS policy` hoặc cùng `GC bean`: những giá trị đó **có lý do để thay đổi** theo version/vendor/config. Gate cần kiểm tra **chức năng và constraints mong muốn**, đồng thời lưu khác biệt để phân tích.

### Mở rộng thành golden tests cho nghiệp vụ

- Với dữ liệu ngày hoặc số trên wire/API: dùng formatter **explicit locale/format** theo contract, không phụ thuộc default locale trong JVM.
- Với tỷ lệ tiền: dùng `BigDecimal` và rounding mode rõ ràng, không dùng `double` nếu yêu cầu chính xác tiền tệ.
- Với log timestamps: dùng `Instant`/UTC hoặc zone theo policy; phân biệt display với persistent storage.
- Với TLS: kiểm tra **kết nối thật** tới test peer, cipher/protocol đã negotiate và certificate validation.
- Với service/API: snapshot **JSON schema, error responses, ordering, pagination, timestamps, encoding và Unicode**; không chỉ so các dòng diagnostic.

## 8. CI matrix: kiểm tra compile target và runtime target độc lập

Một CI test đúng phải tách **compile JDK**, **`--release` target**, **runtime JDK** và **artifact**.

| Job | Compile JDK | Compiler target | Runtime JDK | Ý nghĩa |
| --- | --- | --- | --- | --- |
| A — Baseline 21 | 21 | 21 | 21 | Xác nhận hành vi và artifacts trước nâng cấp |
| B — Binary 21→24 | **Không compile lại** | 21 từ job A | **24** | Kiểm tra JAR cũ chạy trên JVM mới |
| C — Recompile-target-21 | 24 | `--release 21` | 21 và 24 | Xác nhận source dùng được API 21, artifact còn backward-compatible |
| D — Baseline 23 | 23 | 23 | 23 | Xác nhận hành vi trước nâng cấp từ 23 |
| E — Binary 23→24 | **Không compile lại** | 23 từ job D | **24** | Kiểm tra binary/linked behavior |
| F — Recompile-target-23 | 24 | `--release 23` | 23 và 24 | Kiểm tra source/bytecode tương thích 23 |
| G — Use-JDK24-APIs | 24 | `--release 24` | **Chỉ 24+** | Chủ động chấp nhận Java 24 làm minimum runtime |
| H — Future production | 25 LTS hoặc JDK được bảo trì | Theo minimum support policy | 25 LTS/target | Kiểm tra các feature final và security patch hiện hành |

**Không chạy Job B/E bằng artifact vừa được rebuild trong Job C/F**: sẽ mất mục tiêu quan trọng là đo **tương thích binary của sản phẩm hiện tại**.

### Lựa chọn minimum runtime cho dependencies

Nếu sản phẩm vẫn phải hỗ trợ Java 21:

- Compile phần Java SE ổn định với `--release 21`.
- Pin dependencies còn tương thích JVM 21, đặc biệt bytecode tooling.
- Test runtime **21** và **24/25** thực sự, không chỉ một runtime 24.
- Không đưa các classes dùng Java 24-only APIs (như `java.lang.classfile.ClassFile`) trực tiếp vào đường code bắt buộc của Java 21, trừ khi thiết kế version-specific module/multi-release JAR có kiểm thử riêng.

Nếu chấp nhận minimum Java 24 trở lên, cập nhật manifest/build tool/README, Java agents và deployment images đồng nhất. Đối với production hiện nay, hãy xác định **minimum runtime 25 LTS** khi đó là target đã chọn, thay vì lấy Java 24 non-LTS làm default.

## 9. Đường nâng cấp theo giai đoạn: inventory → baseline → validation → rollout

Hãy coi nâng JDK là **thay đổi nền tảng chạy ứng dụng** với các gate cụ thể, không phải chỉ đổi `FROM eclipse-temurin:21` thành `:24` trong Dockerfile.

### Giai đoạn 0 — Chốt mục tiêu và phạm vi hỗ trợ

Ghi rõ:

- **JDK xuất phát**: 21 LTS hay 23 non-LTS, vendor/patch cụ thể.
- **JDK đích cần đánh giá**: 24 để học delta, hoặc 25 LTS/JDK còn bảo trì cho production.
- **Minimum runtime** của sản phẩm: vẫn phải chạy Java 21, hay được phép nâng lên 24/25?
- **JDK dùng để build**, **`--release` target** và **JDK dùng để chạy** có thể khác nhau.
- **Operating systems và CPU architectures** cần hỗ trợ; Windows x86 32-bit đã bị loại khỏi upstream JDK 24.
- **SLO và security contract**: startup, p99, throughput, TLS protocol/cipher, certificate validation, heap/RSS, image size.
- **Điều kiện rollback**: quay lại artifact/runtime nào có hỗ trợ; không giữ JDK đã hết bản vá vô thời hạn.

### Giai đoạn 1 — Inventory phiên bản và dependencies

Các nguồn cần kiểm kê: launcher, container image, `JAVA_HOME`, `PATH`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, JARs, JVM agents, annotation processors, JNI/JNA/FFM, TLS providers, database clients và application servers.

Lệnh trên môi trường kiểm thử:

```sh
java --version
javac --version
java -XshowSettings:properties -version
java -XX:+PrintFlagsFinal -version
```

`PrintFlagsFinal` có thể tạo output lớn và tiết lộ chi tiết runtime; dùng có chủ đích, không công khai nguyên config production.

Tổng hợp thành **BOM/SBOM** gồm thư viện, version, license, artifact checksum và native dependencies. Với các frameworks như Spring/Hibernate/Netty, theo **ma trận tương thích chính thức của bản framework đang dùng**; không giả định các bản cũ đều hỗ trợ JDK 24.

### Giai đoạn 2 — Baseline ứng dụng cũ

Trên JDK đang dùng:

- Chạy unit/integration/contract tests và lưu kết quả.
- Đo p50/p95/p99, throughput, CPU, heap/RSS, GC logs/JFR khi có.
- Ghi lại input, CPU/OS, JVM flags, heap limit, time zone, locale, environment variables.
- Snapshot hợp đồng JSON, database schema, file exports, chữ ký, serialized representation.
- Test các TLS handshake scenarios: certificate validation, negotiated cipher, mTLS nếu được dùng.
- Tách **cold startup, warm-up và steady-state** khi lấy số liệu.

### Giai đoạn 3 — Thử binary cũ trên runtime mới

Chạy **cùng artifact checksum** trên JDK 24:

```sh
# Thay bằng artifact thật đã build trên JDK 21 hoặc 23:
java -jar dist/service-baseline.jar
```

Nếu lỗi, phân loại thành **source/binary/behavior**, giữ stack trace và JVM config. Không bắt đầu bằng việc bật hàng loạt `--add-opens` hoặc gỡ TLS restrictions: chúng có thể che lỗi thực và giảm bảo mật.

### Giai đoạn 4 — Cập nhật dependencies và biên dịch lại

- Cập nhật compiler/build plugins để hiểu `javac` và class files JDK 24.
- Khai báo annotation processors rõ ràng, xác nhận generated sources/metadata.
- Chuyển JDK-internal APIs sang API chuẩn như `VarHandle`, FFM và Class-File API khi phù hợp.
- Chốt `--release 21`/`23`/`24` theo minimum runtime.
- Không đưa preview/incubator API vào production chỉ vì JDK 24 có phiên bản thử nghiệm.
- Kiểm tra JPMS, ServiceLoader, Java agents và native dependencies.
- Nếu từng dùng source preview 21/23, phải cập nhật theo JEP mới và **biên dịch lại**.

### Giai đoạn 5 — Đo behavioral differences và tối ưu sau khi đã đúng

**Thứ tự hợp lý:** chức năng và security → binary/runtime compatibility → ổn định → performance.

Khi phát hiện regression, cố gắng cô lập từng thay đổi:

- So **JDK khác nhau, cùng artifact** để hiểu binary/runtime migration.
- So **dependency versions, cùng JDK** để hiểu dependency migration.
- So **`--release` targets, cùng compiler** để hiểu source migration.
- So **collector/AOT/GC flags, cùng JDK và workload** để hiểu tối ưu hiệu năng.
- Đọc JFR/GC logs để giải thích chênh lệch, không gán mọi cải thiện cho một JEP.

### Giai đoạn 6 — Release gate và canary

```mermaid
flowchart TD
    A["Inventory và baseline"] --> B["Chạy binary cũ trên JDK mới"]
    B --> C["Recompile theo --release đã chốt"]
    C --> D["Functional + contract tests"]
    D --> E["TLS + security + native + packaging tests"]
    E --> F["Load/soak tests và JFR/GC metrics"]
    F --> G{"Tất cả tiêu chí đạt?"}
    G -->|Có| H["Canary / staged rollout"]
    G -->|Không| I["Block release, tìm nguyên nhân"]
    I --> B
    H --> J["Theo dõi p99, errors, CPU, RAM và rollback triggers"]
```

Mọi gate nên có **owner và bằng chứng**. Một khác biệt hợp lệ (ví dụ tên GC bean, security policy chặt hơn) có thể được chấp nhận có ghi nhận, chứ không cần ép output giống byte-for-byte.

## 10. Bảng kiểm thử tối thiểu theo ba trục

| ID | Trục | Test thực hiện | Gate/bằng chứng |
| --- | --- | --- | --- |
| **SRC-01** | Source | Compile source bằng `javac` JDK 24 `--release 21` | Không dùng API/feature vượt runtime 21 |
| **SRC-02** | Source | Compile với `--release 23` | Khi minimum runtime 23 được chấp nhận |
| **SRC-03** | Source | Annotation processors tạo code/metadata trong đúng phases | Generated classes/files có mặt và được test |
| **SRC-04** | Source | `-Xlint:deprecation,removal`, scan internal APIs | Không còn nợ API unsupported chưa được phê duyệt |
| **BIN-01** | Binary | JAR cũ 21 chạy JVM 24 không rebuild | Startup và flows chính đạt |
| **BIN-02** | Binary | JAR cũ 23 chạy JVM 24 không rebuild | Startup và flows chính đạt |
| **BIN-03** | Binary | Kiểm tra major/minor class files | 65/67/68 đúng target; không có preview cũ |
| **BIN-04** | Binary | Kiểm tra classpath/modules và ServiceLoader | Không linkage/SPI errors |
| **BIN-05** | Binary | Java agents/bytecode frameworks | Không unsupported major, verify errors |
| **BIN-06** | Binary | JNI DLL/SO, FFM native libraries | Đúng OS/ABI, test cả đường lỗi |
| **BEH-01** | Behavior | Golden tests number/date/time zone/locale | Data contracts không đổi ngoài chủ đích |
| **BEH-02** | Behavior | TLS 1.2/1.3, mTLS/cert chain | Không phải mở lại static RSA/bỏ xác minh hostname |
| **BEH-03** | Behavior | Authorization/sandbox sau Security Manager | Không còn phụ thuộc sandbox đã disable |
| **BEH-04** | Behavior | Unsafe `=debug` và `=deny` trong test | Biết legacy callers và failure paths |
| **BEH-05** | Behavior | Native access warning JEP 472 | Chỉ bật native access có kiểm soát |
| **BEH-06** | Behavior | G1/ZGC logs, memory headroom | Không stalls/Full GC/OOME ngoài ngưỡng |
| **BEH-07** | Behavior | Virtual threads + `synchronized` + I/O | Không starvation/deadlock; có baseline p99 |
| **BEH-08** | Behavior | Cold startup, warm-up, throughput, p99 | Đạt SLO và resource budgets |
| **OPS-01** | Operational | `jlink`/`jpackage` image | Đủ modules, đúng native architecture |
| **OPS-02** | Operational | CI runner vendor/patch và dependencies | Build reproducible; artifact provenance |
| **OPS-03** | Operational | Canary, health checks và telemetry | Rõ owner/rollback triggers |
| **OPS-04** | Operational | Chọn JDK còn nhận security updates | Không khóa sản phẩm vào JDK 24 non-LTS |

**Nguyên tắc:** dòng **PASS** phải kèm log/artifact/test evidence. Nếu tạm chấp nhận warning, hãy lưu **owner, risk level và hạn xử lý**.

### Ví dụ thu thập GC và JFR trong staging

```sh
# GC log (heap 512m chỉ là ví dụ test).
java -Xms512m -Xmx512m \
  -Xlog:gc*:file=gc-upgrade.log:time,uptime,level,tags \
  -jar dist/service.jar

# JFR cho JDK target.
java -Xms512m -Xmx512m \
  -XX:StartFlightRecording=filename=upgrade.jfr,settings=profile,dumponexit=true \
  -jar dist/service.jar

# Đọc recording với JDK đầy đủ có jfr.
jfr summary upgrade.jfr
```

**Không so kết quả từ hai JVM có heap/CPU quota và input khác nhau** rồi kết luận do Java 24.

### Chẩn đoán Unsafe và native warnings

```sh
# Tìm memory-access paths còn phụ thuộc sun.misc.Unsafe.
java --sun-misc-unsafe-memory-access=debug -jar dist/service.jar

# Gate compatibility: chặn những method Unsafe thuộc diện này.
java --sun-misc-unsafe-memory-access=deny -jar dist/service.jar

# Chỉ nếu đã review restricted JNI/FFM của classpath code:
java --enable-native-access=ALL-UNNAMED -jar dist/service.jar
```

`--enable-native-access` **không cấp quyền quản lý OS**, không sửa JNI DLL sai architecture và không thay thế process isolation. Với named modules nên cấp quyền chính xác cho module cần dùng, không mở rộng `ALL-UNNAMED` mặc định.

## 11. Hai chiến lược di trú nên phối hợp

### Chiến lược A — Đổi runtime trước, giữ artifact

**Mục tiêu:** đo rủi ro binary/runtime/behavior **trước khi thay source và dependencies**.

1. Build bản ổn định bằng JDK cũ; ghi checksum.
2. Chạy cùng artifact trên JDK 24, cùng tập dữ liệu và cấu hình nghiệp vụ.
3. Phân loại lỗi do JVM, TLS, GC, Security Manager, dependencies hoặc native environment.
4. Chỉ sau khi có baseline runtime mới, chuyển sang nâng compiler/dependencies.

**Lợi ích:** dễ phân biệt behavior changes của JDK với những thay đổi trong source hoặc compiler plugins. **Giới hạn:** thư viện quá cũ và JAR chứa preview bytecode cũ có thể không chạy được.

### Chiến lược B — Đổi compiler, giữ minimum runtime

**Mục tiêu:** dùng toolchain mới nhưng **vẫn hỗ trợ JVM 21 hoặc 23**.

1. Biên dịch bằng JDK 24 với `--release 21` hoặc `--release 23`.
2. Kiểm tra annotation processors, generated code và mọi dependencies không vượt mức class-file target.
3. Chạy tests trên **runtime cũ và runtime mới**, không chỉ trên build machine.
4. Nếu cần API chỉ có ở 24+, tách modules có chiến lược hoặc quyết định **nâng minimum runtime**.

**Lợi ích:** dùng compiler/tooling mới mà chưa buộc toàn bộ clients nâng runtime. **Giới hạn:** `--release 21` không tự làm JAR dependencies tương thích Java 21.

### Khi nào phải đổi cả artifact lẫn runtime?

Nếu sản phẩm thực sự cần **Stream Gatherers, Class-File API hoặc ML-KEM/ML-DSA provider** xuất hiện ở JDK 24, hay **KDF/ScopedValue API final ở JDK 25**, cần nâng **minimum runtime** đến phiên bản có khả năng này.

Đó là quyết định **product compatibility**, không chỉ một compiler switch. Không nên đưa preview source JDK 24 vào bản build dài hạn rồi kỳ vọng JVM 25/27 tự chạy nó.

## 12. Ba case study: xác định đúng trục khi có sự cố

### Case A — Compile Java 21 thành công trước đây, Java 24 thiếu generated class

**Triệu chứng:** repository có annotation processor trên classpath; `javac` 21 từng tạo các adapter/mapper, nhưng `javac` 24 không tự chạy processor, dẫn đến `cannot find symbol` hoặc `ClassNotFoundException` ở generated classes.

**Phân loại:** **source/build behavior compatibility**, liên quan thay đổi mặc định `javac` từ JDK 23. Đây **không** phải bằng chứng Java 24 bỏ cú pháp annotation.

**Cách xử lý:** cấu hình `--processor-path` và policy processor rõ ràng, cập nhật compiler plugins, kiểm tra generated source outputs trong CI. Không dựa vào processor bất kỳ xuất hiện ngẫu nhiên trên classpath.

### Case B — JAR Java 23 chạy được nhưng gọi HTTPS legacy bị lỗi khi chuyển JVM 24

**Triệu chứng:** ứng dụng load được class, vào nghiệp vụ, nhưng TLS handshake báo `SSLHandshakeException` khi kết nối tới server TLS 1.2 chỉ hỗ trợ static RSA key exchange.

**Phân loại:** **binary PASS, behavior/security FAIL**. JDK 24 đưa `TLS_RSA_*` vào `jdk.tls.disabledAlgorithms` mặc định; JAR không cần compile lại mới bị ảnh hưởng.

**Cách xử lý:** xác nhận lỗi bằng JSSE logs, negotiated capabilities và certificate validation; nâng server/peer sang ECDHE + AEAD hoặc TLS 1.3. Không tắt certificate validation, không tự gỡ bảo vệ TLS trên toàn JVM chỉ để nhận “test xanh”.

### Case C — Ứng dụng dùng ZGC hoặc Security Manager khi nâng từ Java 21

**Triệu chứng 1:** startup script cũ còn `-XX:-ZGenerational` để cố chọn ZGC non-generational. **JEP 490** trong JDK 24 đã xóa mode đó; tùy bản build JDK, flag cũ có thể được bỏ qua kèm warning hoặc sau này trở thành unknown option.

**Cách xử lý:** dùng **`-XX:+UseZGC`** và đánh giá Generational ZGC theo memory headroom, allocation stalls và p99; gỡ flag chọn mode cũ.

**Triệu chứng 2:** ứng dụng cũ dựa trên Security Manager để giới hạn quyền plugin. JVM JDK 24 chạy mà **sandbox không còn hoạt động như đã thiết kế**, hoặc lời gọi thao tác Security Manager bị từ chối.

**Cách xử lý:** đánh giá rủi ro security và chuyển sang **OS/container/process isolation** và những cơ chế quyền phù hợp. Không tìm lại cờ bật Security Manager đã bị disable.

## 13. Những nhầm lẫn cần tránh

| Nhận định | Kết luận đúng |
| --- | --- |
| “Source compile PASS nghĩa là binary/runtime cũng PASS.” | **Sai**: còn runtime major, dependencies, native ABI và behavior |
| “Java 21 class file sẽ không chạy trên Java 24 vì khác major.” | **Sai với class 65.0 bình thường**: JVM 24 hỗ trợ class files cũ |
| “Class file preview Java 23 chạy trên Java 24 nếu bật `--enable-preview`.” | **Sai**: preview class 67.65535 chỉ được load trên JVM 23 có preview |
| “`--release 21` làm TLS/GC/locale của JVM 24 giống JVM 21.” | **Sai**: flag kiểm soát compile-time language/API/bytecode |
| “Từ Java 21 lên 24 chỉ phải xem Java 24 release notes.” | **Sai**: cần rà những thay đổi 22 và 23 |
| “Annotation processors trên classpath tự chạy trên JDK 24 như JDK 21.” | **Sai**: JDK 23 thay default policy |
| “JDK 24 xóa toàn bộ `sun.misc.Unsafe`.” | **Sai**: JEP 498 đưa runtime warning cho memory-access methods |
| “`ZGenerational` cũ vẫn chọn non-generational ZGC ở JDK 24.” | **Sai**: mode đó đã bị xóa |
| “Security Manager chỉ bị deprecated nên còn sandbox trong JDK 24.” | **Sai**: JEP 486 vô hiệu hóa vĩnh viễn |
| “Java 24 có ML-KEM thì mọi TLS 1.3 handshake đều là post-quantum.” | **Sai**: primitive provider khác TLS hybrid protocol integration |
| “Stream Gatherers và Scoped Values đều final từ JDK 24.” | **Sai**: Gatherers final ở 24; Scoped Values còn preview ở 24 và final ở 25 |
| “Structured Concurrency final từ JDK 24.” | **Sai**: ở 24 fourth preview; tiếp tục kiểm tra bản JDK đích |
| “Compact Object Headers là default của mọi JDK 24.” | **Sai**: JEP 450 ở JDK 24 là experimental |
| “`jdeps` không in lỗi nghĩa là không có reflection/JNI.” | **Sai**: phân tích tĩnh không phủ hết đường code dynamic |
| “TLS_RSA_* bị disabled nghĩa chứng chỉ RSA hết dùng được.” | **Sai**: static RSA KEX khác RSA authentication với ECDHE/TLS 1.3 |
| “JDK 24 là bước đích dài hạn bắt buộc để dùng tính năng Java 24.” | **Sai**: nhiều tính năng vẫn có trong JDK 25 LTS/27; chọn dòng còn bảo trì |
| “Có thể bỏ qua vendor/patch nếu cùng major Java.” | **Sai**: security policies, bugfixes, backports và platform support khác nhau |

## 14. Câu hỏi ôn tập và lời giải

**Câu 1.** Tại sao cần kiểm tra source, binary và behavior riêng rẽ?

Bởi source có thể compile trên compiler mới nhưng class files mới không chạy JVM cũ; ngược lại JAR cũ có thể load trên JVM mới nhưng TLS, GC hoặc locale thay đổi. **Không có một phép thử đơn lẻ** bao phủ toàn bộ ba trục.

**Câu 2.** Java 21 class 65.0 có chạy trên JVM 24 không?

Thông thường **có**, nếu không dựa vào API/implementation đã thay đổi, dependencies/JPMS/native code không xung đột và runtime behavior hợp lệ. Nhưng Java 21 **preview class 65.65535 không chạy JVM 24**.

**Câu 3.** Lệnh `javac --release 21` có xác nhận các thư viện third-party cũng Java 21 compatible không?

Không. Nó kiểm soát **mã nguồn đang biên dịch và các Java SE APIs của release 21**, còn JAR dependencies có thể chứa class file major mới hơn hoặc có minimum runtime cao hơn. Phải kiểm tra dependency versions và chạy trên JVM 21.

**Câu 4.** Từ Java 21 sang Java 24, thay đổi build nào hay bị bỏ sót?

**Annotation processing không còn mặc định tự chạy** với `javac` kể từ JDK 23. Cần khai báo processor path, toolchain/plugin và test generated sources.

**Câu 5.** Khi có `SSLHandshakeException` sau nâng JDK, nên làm gì?

Xem JSSE debug, TLS version, cipher, certificate chain và named group; kiểm tra `TLS_RSA_*` disabled cùng các chính sách security. Ưu tiên **sửa peer/negotiation** thay vì gỡ bảo vệ hoặc dùng trust-all.

**Câu 6.** Preview API Java 24 có phải API sản xuất ổn định không?

Không. Ví dụ `ScopedValue` và `StructuredTaskScope` là preview tại Java 24; về sau `ScopedValue` final ở Java 25, nhưng Structured Concurrency còn preview ở JDK 27. Phải dùng **đúng API của phiên bản đích**.

**Câu 7.** Có nên đợi lên JDK 25 LTS rồi mới làm compatibility matrix?

Nếu production đích là 25, **ma trận đích phải là 25**; nhưng phân tích các delta 21/23 → 24 vẫn giúp nhận ra nguyên nhân lỗi. Không cần triển khai 24 production để có kiến thức về JEP 24.

## 15. Checklist thực tế trước khi tuyên bố đã tương thích

- [ ] Biết rõ **source JDK**, **build JDK**, **`--release` target** và **runtime JDK**.
- [ ] Đã baseline application **trước khi thay runtime** và giữ artifact checksum.
- [ ] Chạy **JAR cũ trên JVM 24** trước khi rebuild để tách binary/behavior issues.
- [ ] Nếu nâng từ 21, đã rà thay đổi ở **22 và 23**, không chỉ 24.
- [ ] Không có Java 21/23 **preview class files** được cố chạy trực tiếp trên JVM 24.
- [ ] Cấu hình annotation processors rõ, generated sources đầy đủ.
- [ ] `jdeps` và `jdeprscan` không còn vấn đề chưa được phân loại; nhớ giới hạn static analysis.
- [ ] Bytecode tools/agents hỗ trợ class major 68, module graph không thiếu dịch vụ.
- [ ] Các JNI/native libraries có ABI đúng với JVM và OS đích.
- [ ] Không tiếp tục dựa vào Security Manager để sandbox.
- [ ] Đã xử lý Unsupported Unsafe calls/JNI warnings trong CI thích hợp.
- [ ] Không giữ `-XX:-ZGenerational` để chọn mode ZGC đã bị xóa.
- [ ] TLS 1.2/1.3, mTLS, truststore và certificate validation có test thực tế.
- [ ] Locale/time zone/number/date formats được kiểm tra theo contract.
- [ ] GC/JIT/virtual thread/AOT regressions được đo trên input/cấu hình có thể so sánh.
- [ ] Không dùng `--enable-preview` hoặc incubator module khi không chủ động chấp nhận API chưa ổn định.
- [ ] Nếu dùng Java 24-only APIs, đã nâng minimum runtime tương ứng và thông báo cho consumers.
- [ ] Custom runtime images/installer có module graph và native architecture chính xác.
- [ ] CI có **source / binary / behavior / operations** gates riêng và báo cáo reproducible.
- [ ] Production đích còn nhận security patches; không giữ JDK 24 non-LTS làm default.
- [ ] Có canary, telemetry, rollback triggers và người chịu trách nhiệm phê duyệt.

**Kết luận:** **Ma trận tương thích Java 21 hoặc Java 23 → Java 24 là công cụ ra quyết định**, không phải chỉ một danh sách JEP. **Source compatibility** trả lời liệu code còn biên dịch với ngôn ngữ/API mục tiêu; **binary compatibility** trả lời class files, JARs và native libraries còn link/load được; **behavioral compatibility** trả lời service còn đúng nghiệp vụ, bảo mật và SLA. Một quy trình hiệu quả là **chạy artifact cũ trên JDK mới → sửa dependencies/compiler → kiểm tra ba trục → test hiệu năng/security → rollout có kiểm soát**. Với dự án ở cuối 2026, áp dụng cùng phương pháp cho **JDK 25 LTS hoặc target còn bảo trì**, không coi Java 24 là đích dài hạn chỉ vì nó là trọng tâm bài học.

## Nguồn tham khảo

- [Oracle JDK 24 — Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html) — các nhóm thay đổi, compatibility và hướng chuẩn bị nâng cấp.
- [Oracle JDK 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html) — **chạy app trước khi compile lại**, dependencies, `--release`, `jdeps` và locale.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — nguồn trạng thái JEP của Java 24.
- [Oracle JDK 24 — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) — các API đã bị xóa giữa Java 21 và 24.
- [Oracle JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-components.html) — các thay đổi VM/toolchain/platform không phải API.
- [Oracle JDK 24 — Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) — security policies và TLS changes.
- [Oracle JDK 24 — javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `--release`, `--enable-preview`, annotation processing và cảnh báo.
- [Oracle JDK 24 — jdeps](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — phân tích modules và JDK internal APIs.
- [Oracle JDK 24 — jdeprscan](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) — tìm APIs deprecated/for-removal.
- [Oracle JDK 24 — JAR Tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html) — thao tác JAR và module descriptor.
- [Java SE 24 — JVM Specification, Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) — major/minor version và quy tắc preview class files.
- [JEP 12 — Preview Features](https://openjdk.org/jeps/12) — preview ràng buộc theo release.
- [OpenJDK JDK 24](https://openjdk.org/projects/jdk/24/) — danh sách features/JEPs và release.
- [Oracle JDK 23 — Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — JDK-8321314 đổi mặc định annotation processing.
- [Inside Java — JDK 23 Annotation Processing Change](https://inside.java/2024/06/18/quality-heads-up/) — `-proc:full` và explicit processors.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — final từ JDK 22.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484) — final Java 24.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) — final Java 24.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — behavioral/security delta Java 24.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — ZGC generational-only.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — cải thiện JVM từ JDK 24.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings JDK 24.
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native access warnings.
- [JEP 496 — ML-KEM](https://openjdk.org/jeps/496) và [JEP 497 — ML-DSA](https://openjdk.org/jeps/497) — post-quantum cryptographic providers từ Java 24.
- [Oracle Java 25 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html) — các tính năng preview Java 24 trở thành final Java 25.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — `ScopedValue` và KDF final, Structured Concurrency còn preview.
- [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html) — đối chiếu thay đổi mới hơn.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn dòng JDK còn hỗ trợ.
