# Kiểm kê thư viện native và lập kế hoạch cấu hình quyền khi nâng cấp

> **Chương:** Quyền truy cập native · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học xây dựng một quy trình **kiểm kê chính xác các thư viện JNI, Foreign Function & Memory (FFM), JNA, JavaCPP và các cầu nối native khác**, xác định **module nào cần quyền truy cập native**, rồi kiểm thử nâng cấp từ Java 24 lên các JDK mới mà không cấp quyền quá rộng. Đây là phần quan trọng của Java 24 bên cạnh Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử: sự thay đổi **chính sách toàn vẹn JVM** có thể khiến ứng dụng hoạt động trên JDK cũ phát cảnh báo hoặc thất bại trên JDK tương lai.

## 1. Trạng thái JDK hiện hành: JEP 472 cảnh báo trước khi siết quyền

**JEP 472 — Prepare to Restrict the Use of JNI** (JDK 24) thống nhất chính sách đối với thao tác native nguy hiểm của **JNI** và **FFM API**. Từ JDK 24, JVM cảnh báo khi một module **chưa được cấp native access** thực hiện thao tác như nạp thư viện native, liên kết phương thức `native` hoặc gọi một phương thức FFM bị hạn chế. Tính đến **JDK 27 (29/11/2026)**, chế độ mặc định vẫn là **`warn`**, chưa phải `deny`.

| Bản JDK | Trạng thái liên quan đến native access | Hướng dùng |
| --- | --- | --- |
| **22–23** | FFM API đã **chuẩn hóa theo JEP 454**; cơ chế hạn chế FFM có khác biệt trước JDK 24 | Không tái sử dụng giả định quyền của FFM cũ khi nâng cấp |
| **24 — JEP 472** | Thao tác JNI và FFM bị hạn chế theo chính sách thống nhất; mặc định **cảnh báo**, cho phép `--illegal-native-access=allow/warn/deny` | Bắt đầu kiểm kê, xem warning và thử `deny` |
| **25 (LTS), 26 và 27** | Chính sách JEP 472 tiếp tục; **`warn` vẫn là mặc định** ở JDK 27 | Cấp `--enable-native-access` tường minh, dùng `deny` trong CI |
| **Một release tương lai** | Đã lên kế hoạch đổi mặc định sang **`deny`**, có thể bỏ cơ chế chuyển tiếp `allow` | Không gắn kế hoạch vào **một số phiên bản cụ thể** khi chưa có xác nhận chính thức |

Ba chế độ của `--illegal-native-access`:

| Giá trị | Điều xảy ra khi module **chưa được cấp quyền** gọi thao tác restricted | Mục đích phù hợp |
| --- | --- | --- |
| `allow` | Cho phép, không phát cảnh báo | Chỉ là giải pháp chuyển tiếp; **không nên coi là chính sách lâu dài** |
| **`warn`** | Cho phép, cảnh báo tối đa **một lần cho mỗi module** | Mặc định JDK 24–27, giúp phát hiện ứng dụng cũ |
| **`deny`** | Ném **`IllegalCallerException`** tại thao tác bị hạn chế | **Kiểm thử readiness cho JDK tương lai** và cấu hình kiểm soát chặt |

**Hai loại cờ không thể thay thế nhau:** `--enable-native-access=...` **cấp quyền cho một số module**; `--illegal-native-access=deny` quyết định **xử lý các thao tác trái phép**. Để chuẩn bị nâng cấp đúng, nên chạy **cả hai**: cấp quyền hẹp cho các module đã kiểm kê, đồng thời `deny` mọi module khác.

```text
java --enable-native-access=com.example.bridge \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.app/com.example.app.Main
```

Các tên module và đường dẫn trong ví dụ là giả định; chỉ dùng tên xác nhận từ module graph thực tế.

**Lưu ý:** `--illegal-native-access=deny` có thể khiến code **bị lỗi thực sự**; thử trên môi trường kiểm thử trước. `--illegal-native-access=allow` và `warn` là chế độ chuyển tiếp, không nên đưa thành chính sách mặc định vĩnh viễn.

Nguồn: [JEP 472](https://openjdk.org/jeps/472), [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle JDK 27 — Native Access Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html), [Oracle JDK 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. Hiểu đúng “truy cập native”: thư viện, phương thức và module là ba khái niệm khác nhau

Một ứng dụng Java có thể chạy native code theo nhiều cách:

1. **JNI:** một lớp Java dùng `System.loadLibrary`/`System.load` hoặc `Runtime.loadLibrary`/`Runtime.load`, khai báo phương thức `native`, và JVM liên kết phương thức đó với một hàm C/C++ (hoặc ngôn ngữ tạo ABI tương thích).
2. **FFM API:** code Java dùng API chuẩn `java.lang.foreign` (từ JDK 22) để tìm symbols, nạp thư viện và liên kết downcall/upcall handles; một số phương thức bị đánh dấu **restricted**.
3. **JNA, JavaCPP, frameworks native:** Java library cấp cao che thao tác JNI bên dưới, có thể tự giải nén `.dll`/`.so`/`.dylib` từ resource JAR hoặc tải thư viện phụ thuộc.
4. **Java agents/profilers hoặc embedded JVM:** agent, hệ thống quan sát, runtime native plugin, hoặc native process gọi JNI Invocation API có thể tạo đường truy cập native không nhìn thấy từ logic ứng dụng chính.

**Module nhận quyền** là **module chứa code thực hiện thao tác bị hạn chế**, không phải tên file native, package Java, hay module của lớp `main` một cách mặc định.

Ví dụ:

```text
com.example.app               (gọi API business bình thường)
       |
       v
com.vendor.imagecodec         (System.loadLibrary("codec") + native decode)
       |
       v
libcodec.so / codec.dll       (thư viện native, có thể còn phụ thuộc .so/.dll khác)
```

Trong tình huống này, **`com.vendor.imagecodec` cần native access**, không phải tự động cấp `com.example.app`. Nếu `com.example.app` trực tiếp gọi `Linker.downcallHandle(...)` của FFM, **nó cũng có thể cần** native access.

Một thao tác nạp thư viện và **binding phương thức native** có thể nằm ở **các module khác nhau**. Nếu thư viện A gọi `System.load` còn lớp `native` khai báo ở module B, **đừng chỉ cấp A rồi kết luận B đã được cho phép**. Kiểm kê theo **caller/module thực của từng restricted operation**.

### 2.1. Những thao tác bị hạn chế cần nhận diện

| Nhóm | Ví dụ API | Vì sao phải kiểm kê |
| --- | --- | --- |
| **JNI library loading** | `System.loadLibrary`, `System.load`, `Runtime.loadLibrary`, `Runtime.load` | Có thể chạy mã khởi tạo OS và `JNI_OnLoad` ngay khi thư viện được nạp |
| **JNI native binding** | Java method có modifier `native` | JVM liên kết native method sang hàm hệ điều hành lúc lần đầu gọi |
| **FFM library lookup** | `SymbolLookup.libraryLookup(String/Path, Arena)` | Nạp code bên ngoài JVM và kéo theo native dependencies |
| **FFM downcall** | `Linker.downcallHandle(...)` | JVM không thể xác minh đầy đủ ABI và chữ ký hàm native |
| **FFM upcall** | `Linker.upcallStub(...)` | Cấp function pointer cho native code, có thể vi phạm lifetime/ABI |
| **FFM memory manipulation** | `MemorySegment.reinterpret(...)`, `AddressLayout.withTargetLayout(...)` | Có thể làm sai ranh giới vùng nhớ hoặc lifetime |
| **Cấp quyền động** | `ModuleLayer.Controller.enableNativeAccess(Module)` | Bản thân thao tác **lan truyền quyền** là restricted |

**Không phải mọi API sử dụng bộ nhớ ngoài heap đều tự động restricted.** Ví dụ `ByteBuffer.allocateDirect` và các thao tác FFM an toàn với segment do Java sở hữu **không đồng nghĩa** việc load/link arbitrary native libraries. Hãy nhìn **chú thích `@Restricted` trong Javadoc** của đúng JDK.

**FFM đã là API chuẩn từ JDK 22 (JEP 454)**, nhưng chuẩn hóa **không** đồng nghĩa mọi thao tác FFM đều an toàn/không cần quyền. `--enable-preview`, `--add-opens` và `--add-exports` không thay thế `--enable-native-access`.

Nguồn: [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454), [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html), [Oracle `Runtime.loadLibrary` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html).

### 2.2. Tại sao yêu cầu quyền vẫn cần thiết dù chỉ dùng một thư viện uy tín?

Native code không tuân theo toàn bộ cơ chế an toàn bộ nhớ và xác minh của JVM. Khi đã nạp, nó có thể:

- Ghi nhầm native memory, làm hỏng dữ liệu hoặc crash JVM.
- Gọi hàm OS, mở file, truy cập mạng theo quyền của **tiến trình**.
- Gọi JNI để đọc/sửa object hoặc bỏ qua một phần kiểm soát Java-level.
- Chạy mã ngay tại `dlopen`/DLL initialization hoặc `JNI_OnLoad`, trước khi application gọi method nghiệp vụ.
- Tạo thread native, memory leaks hoặc xử lý tín hiệu OS không phù hợp với JVM.

**Native access là sự chấp thuận rủi ro**, **không phải sandbox** và không phải phương tiện kiểm soát thư viện được phép thao tác trên OS. Cần **xác minh supply chain, quyền tiến trình/container/OS và phiên bản native binary** riêng.

Từ **JDK 24 (JEP 486)**, Java Security Manager đã bị vô hiệu hóa vĩnh viễn; đừng dựa vào policy Security Manager cũ để “cho phép” JNI. `--enable-native-access` cũng không khôi phục Security Manager hoặc tạo permission model tương đương.

## 3. Ma trận phạm vi quyền: chọn hẹp nhất có thể

`--enable-native-access` có thể áp dụng cho **named modules** hoặc **ALL-UNNAMED** (tất cả code trên classpath).

| Kiểu triển khai | Ví dụ lệnh hoặc nơi cấu hình | Phạm vi |
| --- | --- | --- |
| **Named module** | `--enable-native-access=com.vendor.codec` | Chỉ module được nêu tên |
| **Nhiều named modules** | `--enable-native-access=com.vendor.codec,com.example.nativebridge` | Đúng các module đã xác định |
| **Classpath** | `--enable-native-access=ALL-UNNAMED` | **Mọi unnamed module** trên classpath; phạm vi rộng |
| **Tạm thời tìm code thiếu quyền** | `--illegal-native-access=warn` | Phát hiện warning; **không cấp quyền** |
| **Kiểm thử chặn trái phép** | `--illegal-native-access=deny` | Module không có quyền sẽ ném `IllegalCallerException` |
| **JAR executable** | `Enable-Native-Access: ALL-UNNAMED` trong main manifest | Cấp quyền cho toàn classpath khi chạy JAR theo cơ chế launcher |
| **Custom jlink image** | `jlink` plug-in `--add-options` | Có thể cấu hình options trong runtime/launcher theo khả năng của JDK; phải test output |
| **Dynamic module layers** | `ModuleLayer.Controller.enableNativeAccess(...)` | Cấp quyền cho module của layer khi module caller đã có quyền và contract cho phép |

**Lưu ý về JAR manifest:** `Enable-Native-Access` chỉ nhận giá trị **`ALL-UNNAMED`**, không thể nêu các named modules riêng trong manifest này. Hãy xem nó là lựa chọn deployment rõ ràng khi buộc chạy classpath, **không phải cách một dependency tùy ý tự yêu cầu quyền** từ manifest của chính nó.

**Ưu tiên:** Đưa thư viện native-using JAR vào **module path** và cấp native access **cho module đó**, giữ các thư viện Java thuần trên classpath/module path mà không được cấp thêm. Một JAR chưa modular hóa có thể trở thành **automatic module** khi đưa vào module path; phải xác định **tên module thực** và kiểm thử reflection, ServiceLoader, resources, class loading sau khi di chuyển.

### 3.1. Tìm tên module trước khi cấp quyền

Với JAR đã có:

```text
jar --describe-module --file libs/native-codec.jar
```

Nếu là **automatic module**, tên có thể đến từ `Automatic-Module-Name` trong manifest hoặc tên file JAR đã chuẩn hóa; đừng đoán `com.vendor.codec` từ package name. Tên tự động suy ra từ tên JAR có thể **đổi** khi artifact được rename, làm mất hiệu lực lệnh startup.

Trong ứng dụng, kiểm tra module ở đúng lớp bridge:

```java
public final class NativeAccessInfo {
    public static void printFor(Class<?> bridgeClass) {
        Module m = bridgeClass.getModule();
        System.out.println("named=" + m.isNamed());
        System.out.println("module=" +
                (m.isNamed() ? m.getName() : "ALL-UNNAMED"));
        System.out.println("nativeAccessEnabled=" + m.isNativeAccessEnabled());
    }
}
```

`Module.isNativeAccessEnabled()` cho biết **module đó** được phép gọi restricted methods. Không xem `true` là bằng chứng đã nạp một thư viện nào, và không suy từ kết quả trên class `main` sang các thư viện ở module khác.

### 3.2. Cấu hình quyền ở chỗ nào?

Đối với hệ thống thực tế, cờ phải nằm ở **lệnh khởi chạy JVM cuối cùng**, không chỉ ở `javac` hoặc test JVM của IDE:

- Shell launcher, systemd unit, Windows service wrapper, Kubernetes/container startup args.
- `JDK_JAVA_OPTIONS` hoặc `@java-args-file`; ghi rõ file/cờ nào đã được áp dụng.
- Gradle `Test`/`JavaExec` JVM args, Maven Surefire/Failsafe `argLine`, cấu hình IDE khi chạy tests.
- `java -jar app.jar`, `java --module-path ... -m ...`, embedded JVM qua `JNI_CreateJavaVM`, và launcher do `jpackage` tạo.
- Với runtime tùy chỉnh, có thể dùng `jlink --add-options`; kiểm tra `jlink --list-plugins` của **JDK thực tế** trước khi đưa vào pipeline.

**Bản JDK build/runtime và native access policy là hai vấn đề riêng.** Một image tạo bằng `jlink` có thể thiếu `java.instrument`/provider/modules phục vụ agent hoặc một thư viện; cấp native access sẽ không tự thêm các module đó. Tương tự, `-Djava.library.path` chỉ giúp tìm native library, **không cấp native access**.

## 4. Lập bảng kiểm kê toàn bộ đường gọi native

Một inventory hữu ích phải kết hợp **dependency artifact**, **Java module**, **native binary** và **use case**. Hãy tạo bảng cùng cấu trúc sau trong hệ thống theo dõi dự án:

| Trường | Dữ liệu cần ghi | Ví dụ giả định |
| --- | --- | --- |
| **Component/owner** | Service, team, đầu mối chịu trách nhiệm | `billing-api / platform team` |
| **Java artifact** | Maven GAV, version, checksum/digest, classpath/module path | `com.vendor:image-codec:3.2.1` |
| **Native-using module** | Tên module chứa `System.loadLibrary`, `native`, restricted FFM | `com.vendor.codec` |
| **Cơ chế** | JNI, FFM, JNA/JavaCPP bọc JNI, agent | `JNI via JNA` |
| **Native binary** | Tên `.so/.dll/.dylib`, ABI/architecture, source/provenance | `libcodec.so / linux-x86_64` |
| **Load/bind trigger** | Startup, first request, plugin activation, fallback path | `imageDecode() lần đầu` |
| **Dấu vết** | Scanner result, warning module, JFR library load, stack | `jnativescan + JFR` |
| **Quyền cần cấp** | Module list/`ALL-UNNAMED` và lý do | `com.vendor.codec` |
| **Platform matrix** | Linux glibc/musl, Windows, macOS, x64/arm64, container | `linux/arm64 chưa được hỗ trợ` |
| **Fallback** | Java thuần, tắt tính năng, alternate backend | `pure Java decoder` |
| **Rủi ro** | Security/ABI/runtime crash, thông tin nhạy cảm, kernel deps | `native memory bounds` |
| **Test gate** | `deny` pass, integration test, clean stderr, crash logs | `jdk27-linux-amd64: PASS` |
| **Lộ trình** | Upgrade version, tách module, chuyển FFM, loại bỏ legacy | `migration sprint 2` |

Chỉ ghi `yes/no` cho “có JNI” là **không đủ** để quyết định module nào được cấp quyền và deployment nào cần native binary.

### 4.1. Những loại dependency thường bị bỏ sót

- **JNA / JavaCPP / JNI frameworks**: phần Java được gọi từ app là một facade, chỗ load/bind thực ở thư viện cầu nối.
- **Netty transport hoặc TLS native**: một số cấu hình chọn epoll, kqueue, OpenSSL hoặc BoringSSL theo OS; test chạy trên Windows có thể không bao giờ đi vào nhánh Linux.
- **Database drivers, storage engines, compression, image/video codecs**: một số provider có accelerator hoặc codec native được chọn khi chạy.
- **RocksDB, LevelDB bindings, SQLite wrappers**: có thể tự unpack native libraries vào temp dirs.
- **ML/AI inference, vector/linear algebra libraries**: bindings đến native runtimes, tải file theo CPU/OS.
- **Security providers, PKCS#11, HSM SDK**: native code có thể xuất hiện qua driver/provider mà app chính không gọi JNI trực tiếp.
- **Profilers, tracers và instrumentation agents**: Java agent có thể gọi native; native agent `-agentpath/-agentlib` có quy trình load riêng và không được coi là “mọi agent đều cần ALL-UNNAMED”.
- **Các plugin được load theo yêu cầu**: code tồn tại trong JAR nhưng chỉ dùng ở luồng tính năng/khách hàng hiếm.

**Không đánh đồng** native access policy với việc **mọi call JVM nội bộ đến native code** đều phải cấp `ALL-UNNAMED`. Ràng buộc của JEP 472 nhắm tới các thao tác JNI/FFM được nêu trong đặc tả, theo **module caller/declaring module**; không phải mọi hàm Java `native` trong `java.base` đều khiến app phải nhận quyền rộng.

## 5. Kiểm kê tĩnh với jnativescan — nền tảng từ JDK 24

`jnativescan` là công cụ JDK dùng để phân tích các **JAR đã biên dịch**, phát hiện **lời gọi restricted methods** và **declarations của Java `native` methods**. Nó hỗ trợ **classpath**, **module path**, **root modules** và **target release** cho multi-release JARs.

### 5.1. Quét classpath

Trên Linux/macOS:

```bash
# Lệnh giả định app.jar và native-codec.jar đã tồn tại.
jnativescan --class-path app.jar:libs/native-codec.jar --release 27

# Chỉ in tên module cần xem xét, thường ALL-UNNAMED cho classpath:
jnativescan --class-path app.jar:libs/native-codec.jar \
    --release 27 --print-native-access
```

Trên Windows PowerShell, dấu phân cách classpath là **dấu chấm phẩy**:

```powershell
jnativescan --class-path "app.jar;libs\native-codec.jar" --release 27
jnativescan --class-path "app.jar;libs\native-codec.jar" --print-native-access
```

**Quan trọng:** `--release` là **release dự kiến chạy ứng dụng**, không phải chọn “Java version mới nhất có trong source”. Nếu chạy target JDK 25, dùng `--release 25`, đặc biệt khi dependency có **multi-release JAR** và thực thi các class khác nhau tùy JDK.

Ví dụ output thuộc dạng minh họa:

```text
native-codec.jar (ALL-UNNAMED):
  com.vendor.NativeBridge:
    com.vendor.NativeBridge::load()void references restricted methods:
      java.lang.System::loadLibrary(String)void
    com.vendor.NativeBridge::decode(byte[])byte[] is a native method declaration
```

Thông điệp cụ thể phụ thuộc bytecode/JDK và phiên bản scanner. **`ALL-UNNAMED` chỉ cho biết artifact trên classpath**, không đồng nghĩa Java app chính là nơi trực tiếp cần quyền.

### 5.2. Quét module path

```bash
jnativescan \
    --module-path "mods:libs" \
    --add-modules com.example.app \
    --release 27

jnativescan \
    --module-path "mods:libs" \
    --add-modules com.example.app \
    --release 27 \
    --print-native-access
```

Scanner xem **root module và những dependencies được resolve**; nó có thể xem service implementations theo quy tắc công cụ. Đối chiếu kết quả với **module graph của chính runtime**, tránh bỏ các plugin/layer chỉ được resolve động.

### 5.3. Giới hạn của kiểm kê tĩnh

**`jnativescan` là điểm khởi đầu, không phải chứng nhận “không có JNI”.** Nó có thể bỏ sót:

- Các JAR **không đưa vào classpath/module path được quét**, plugin được tải riêng, dynamic module layers hoặc optional backends.
- Code chỉ tồn tại trong native binary (`.so/.dll/.dylib`), native libraries gọi lẫn nhau hoặc callback và native threads.
- Một số đường gọi qua reflection, generated bytecode hoặc code load sau startup.
- Resource extraction của native libraries theo kiến trúc/OS, ví dụ `META-INF/native` hoặc file nhúng trong JAR; scanner **không xác minh ABI và supply chain**.
- Nhánh chỉ có trong runtime khi kích hoạt tính năng hoặc kết nối một thiết bị/HSM thực.

`jdeps` có ích để phát hiện phụ thuộc JDK internals, nhưng **không thay thế `jnativescan`** để phát hiện JNI/FFM native access. Một scanner thấy chữ `native` cũng **không chứng minh** method đó đã được gọi trên production.

Nguồn: [Oracle — The jnativescan Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html), [Oracle — JDK 27 jnativescan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html).

## 6. Kiểm kê động: warning, JFR và file native đã nạp

Static scan giúp tìm ứng viên; **runtime observation** xác nhận thao tác **thực sự được gọi**. Cần tạo workload vừa có cold startup vừa bao phủ các chức năng native lazy-load.

### 6.1. Warning trên stderr cho biết module nào cần được xem xét

Với `--illegal-native-access=warn` (mặc định hiện nay), một lời gọi restricted chưa có quyền có thể phát cảnh báo dạng:

```text
WARNING: A restricted method in java.lang.System has been called
WARNING: java.lang.System::loadLibrary has been called by com.vendor.NativeBridge
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning ...
WARNING: Restricted methods will be blocked in a future release ...
```

Đây là **mẫu rút gọn minh họa**, không phải output đầy đủ của một phiên JVM cụ thể. Cảnh báo xác thực đến từ **stderr của JVM**; do **tối đa một warning mỗi module**, một module có mười restricted operations có thể chỉ được báo **một lần**. Vì vậy:

- **Không đếm warning để ước lượng số restricted calls**.
- Lưu cả **module name, class/method, JAR path** khi log thể hiện được.
- Sau mỗi thay đổi code/flag, lặp thử ở cold start; một lần test không chạm native path có thể không phát hiện điều gì.
- Nếu bật `ALL-UNNAMED` ngay từ đầu, warning sẽ biến mất **trước khi bạn biết module/JAR nào thực sự cần quyền**.

**Ưu tiên quy trình:** đầu tiên kiểm kê với warn, sau đó **chỉ cấp quyền cho các module đã xác định và chạy với deny**.

### 6.2. JFR cho native library load/unload

JDK Flight Recorder có events:

- **`jdk.NativeLibraryLoad`**: thư viện native được nạp trong quá trình recording.
- **`jdk.NativeLibraryUnload`**: thư viện được unload.

Ví dụ launch workload bằng JFR:

```bash
java \
  -XX:StartFlightRecording=filename=native-access.jfr,settings=profile,dumponexit=true \
  --illegal-native-access=warn \
  -jar app.jar

# Chỉ in các event nếu chúng được ghi trong recording.
jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native-access.jfr
```

**Một số JFR event có thể chưa được bật trong `settings=profile` hoặc không ghi nếu không phát sinh trong cửa sổ recording.** Nếu output rỗng, kiểm tra event settings và timestamp thay vì kết luận không có native code. `jfr summary native-access.jfr` giúp xem metadata và số sự kiện. Với ứng dụng chạy lâu, có thể `jcmd <PID> JFR.start` và `JFR.dump` để thu thập khi path thực sự hoạt động.

**JFR library-load events không tự tiết lộ mọi restricted call hoặc module cần cấp quyền.** Phải ghép với warning và `jnativescan`: một event có thể cho biết `libfoo.so` đã được nạp, còn warning/stack/module mapping cho biết **ai nạp**.

### 6.3. Quan sát ở OS/container

Một số kiểm tra bổ trợ, thực hiện trên môi trường và tiến trình mà bạn có quyền:

| OS | Quan sát gợi ý | Giới hạn |
| --- | --- | --- |
| Linux | `/proc/<PID>/maps`, `lsof -p <PID>`, container process maps, package manager | Danh sách libraries đã map, không nói caller Java nào cấp quyền |
| Windows | Process Explorer/Process Monitor và danh sách loaded DLLs | Yêu cầu quyền phù hợp, không thay module inspection |
| macOS | `vmmap <PID>`, `lsof -p <PID>` và code-signing metadata | File được map không tự chứng minh một restricted FFM/JNI call |
| Container/Kubernetes | Exec vào đúng container hoặc dùng debug tooling theo chính sách; xác định base image/arch | Host và container có thể dùng khác library paths, glibc/musl và permissions |

**Không suy từ tên `libcrypto.so` rằng ứng dụng đang gọi JNI của OpenSSL**; nhiều libs có thể là thành phần của runtime/OS hoặc được load gián tiếp. Kết hợp dấu vết app, native stack/profiler, module mapping và nguồn artifact.

## 7. Lập chính sách cấp quyền từ kết quả kiểm kê

### 7.1. Đề xuất thay đổi theo nguyên tắc ít quyền nhất

```mermaid
flowchart TD
    A["Thu thập BOM/SBOM + runtime config"] --> B["Quét jnativescan mọi JAR/modules"]
    B --> C["Quan sát warnings + JFR dưới workload"]
    C --> D["Gán owner cho caller module + native binary"]
    D --> E{"Code cần native thật không?"}
    E -- "Không" --> F["Bỏ dependency hoặc chuyển Java thuần"]
    E -- "Có" --> G{"Đưa bridge lên module path được không?"}
    G -- "Có" --> H["Cấp --enable-native-access=M1,M2"]
    G -- "Chưa" --> I["Dùng ALL-UNNAMED tạm, kèm kế hoạch thu hẹp"]
    F --> J["Chạy --illegal-native-access=deny"]
    H --> J
    I --> J
    J --> K{"Tất cả workflows và OS/arch pass?"}
    K -- "Chưa" --> C
    K -- "Rồi" --> L["Canary, monitor, duy trì inventory"]
```

**Bản đề xuất phải là quyền theo module, không phải quyền theo tên native file.** Ví dụ bảng sau minh họa:

| Component | Nơi thực thi restricted operation | Cấu hình tạm thời | Đích sau cải tiến |
| --- | --- | --- | --- |
| `image codec` JAR đã modular | `com.vendor.codec` | `--enable-native-access=com.vendor.codec` | Giữ nguyên, cập nhật binary/vendor |
| `JNA` trong fat-JAR classpath | `ALL-UNNAMED` | `--enable-native-access=ALL-UNNAMED` | Tách JAR thành module/automatic module để thu hẹp |
| App tự dùng FFM | `com.example.nativebridge` | `--enable-native-access=com.example.nativebridge` | Đặt FFM calls trong bridge riêng, không lan tới app core |
| Thư viện chỉ dùng Java thuần | Không có restricted operation | Không cấp quyền | Duy trì không có quyền |
| Agent có JNI riêng | Phụ thuộc cơ chế load và module caller thật | Xác minh bằng scanner/log/docs vendor | Cấp đúng quyền/cấu hình agent và kiểm thử |

**Không tự động chuyển mọi thư viện classpath lên module path:** automatic modules có thể gây xung đột split packages, duplicate module names, khác biệt ServiceLoader, reflection/open packages, resource lookup hoặc không tương thích module descriptors. **Test trước khi đổi deployment layout.**

### 7.2. Hiểu đúng `ALL-UNNAMED`

`ALL-UNNAMED` áp dụng cho **tất cả unnamed modules** (code từ classpath), không cho phép một cách chọn lọc kiểu “chỉ JAR X”. Nếu bạn chạy fat JAR Spring Boot hoặc launcher tùy chỉnh, phải xem cách classloader tạo unnamed module và native code đang ở đâu.

**Không thể** tạo một cờ `--enable-native-access=path/to/libfoo.so` hay `--enable-native-access=package.name.*`: JVM yêu cầu **module names hoặc ALL-UNNAMED**. Nếu muốn cấp theo library, phải đổi **ranh giới module/deployment**, không tìm một wildcard quyền không tồn tại.

### 7.3. Những nơi thường bị nhầm giữa cấu hình runtime và build

| Cấu hình | Có giải quyết native access restriction? | Ý nghĩa khác |
| --- | --- | --- |
| **`--enable-native-access=M1,M2`** | **Có**, cho modules nêu tên | Xác nhận ý định cho module có thao tác restricted |
| **`--enable-native-access=ALL-UNNAMED`** | **Có**, nhưng phạm vi rộng | Cấp toàn classpath |
| **`--illegal-native-access=deny`** | **Không cấp**; chặn modules chưa được cấp | Test trạng thái tương lai |
| `-Djava.library.path=/path` | **Không** | Giúp `System.loadLibrary` tìm binary |
| `LD_LIBRARY_PATH`/`PATH`/`DYLD_LIBRARY_PATH` | **Không** | Điều khiển native loader của OS (tùy OS/chính sách) |
| `--add-opens` | **Không** | Cho phép reflective access vào packages |
| `--add-exports` | **Không** | Cho phép compile/runtime truy cập exported JDK internal packages |
| `--enable-preview` | **Không** | Bật preview features theo release; FFM final từ JDK 22 |
| `--add-modules` | **Không** | Resolve Java modules, không tự cấp quyền native |
| `-agentlib`/`-agentpath` | **Không tự cấp** quyền cho Java caller modules | Nạp native agents theo launcher contract |

## 8. Ví dụ thực nghiệm JNI với `--illegal-native-access=deny`

Ví dụ Java + C dưới đây giúp phân biệt **quyền module** với **native library path**. File Java nằm trên **classpath** (unnamed module). Mã C dùng JNI headers của JDK mục tiêu. Phần biên dịch C chỉ minh họa **Linux x86_64/AArch64 với compiler và header phù hợp**; phải điều chỉnh command/linker theo OS khác.

Tạo `NativeMath.java`:

```java
public final class NativeMath {
    static {
        System.loadLibrary("nativemath");  // Restricted operation từ JDK 24.
    }

    private static native int add(int left, int right);

    public static void main(String[] args) {
        Module owner = NativeMath.class.getModule();
        System.out.println("module=" +
                (owner.isNamed() ? owner.getName() : "ALL-UNNAMED"));
        System.out.println("nativeAccess=" + owner.isNativeAccessEnabled());
        System.out.println("2 + 3 = " + add(2, 3));
    }
}
```

Tạo `NativeMath.c`:

```c
#include <jni.h>

// NativeMath.add là static method; tham số thứ hai là jclass.
JNIEXPORT jint JNICALL Java_NativeMath_add(
        JNIEnv *env, jclass clazz, jint left, jint right) {
    (void) env;
    (void) clazz;
    return left + right;
}
```

Các bước để người học chạy trên **Linux**, dùng đúng `JAVA_HOME` trỏ tới JDK:

```bash
javac -h . NativeMath.java

cc -shared -fPIC \
  -I"$JAVA_HOME/include" \
  -I"$JAVA_HOME/include/linux" \
  -o libnativemath.so NativeMath.c

# Mục đích: chứng minh quyền bị từ chối; dự kiến IllegalCallerException.
java --illegal-native-access=deny \
  -Djava.library.path=. NativeMath

# Cấp quyền đúng cho unnamed module, vẫn giữ deny cho phần khác:
java --enable-native-access=ALL-UNNAMED \
  --illegal-native-access=deny \
  -Djava.library.path=. NativeMath
```

**Dự kiến ở lệnh thứ hai**: `nativeAccess=true` và kết quả `2 + 3 = 5`. Lệnh thử chặn sẽ lỗi ở `System.loadLibrary` trước khi có thể gọi `native add`. Nếu không build được `.so`, chưa chứng minh gì về chính sách native: cần xử lý compiler/ABI/headers/library path trước. Với Windows cần DLL và lệnh biên dịch tương ứng, với macOS cần dylib và option linker phù hợp.

### 8.1. Hai loại lỗi có thể quan sát nhưng không được đánh đồng

- **`IllegalCallerException`**: JVM từ chối **native access chưa được cấp** khi `--illegal-native-access=deny`; giải pháp là xác định module caller và quyết định cấp quyền theo policy.
- **`UnsatisfiedLinkError`**: không tìm/nạp được thư viện, sai kiến trúc, thiếu phụ thuộc OS, hoặc thiếu JNI symbol/binding; **cấp native access không sửa** bản thân library path/ABI.
- **Crash/SIGSEGV**: native code vi phạm memory safety; **đã cấp native access cũng không khiến mã native an toàn**.

Trong ví dụ JNI, lệnh `javac -h .` sinh header cho JNI. Không cần biên dịch `NativeMath.java` bằng `--enable-preview`: JEP 472 là thay đổi chính sách runtime, không phải syntax preview.

### 8.2. Đưa bridge vào named module

Sau khi đóng gói bridge thành module **`com.example.nativebridge`**, việc cấp quyền có thể thu hẹp:

```text
java --enable-native-access=com.example.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     -m com.example.app/com.example.app.Main
```

Giả định **native load và `native` declarations** đều nằm trong module `com.example.nativebridge`. Nếu code trong `com.example.app` cũng trực tiếp gọi restricted FFM methods, cần kiểm kê và cấp thêm quyền cho module đó — hoặc chuyển call vào bridge. Không copy tên module ví dụ cho sản phẩm trước khi dùng `jar --describe-module`, `jnativescan` và runtime stack.

## 9. FFM: thay JNI có thể tốt, nhưng không tự bỏ yêu cầu cấp quyền

FFM từ JDK 22 (JEP 454) cung cấp API chuẩn để gọi native code và quản lý foreign memory, giúp tránh nhiều boilerplate JNI. Tuy nhiên:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.SymbolLookup;
import java.nio.file.Path;

static void loadNativeLib(Path absoluteLibraryFile) {
    try (Arena arena = Arena.ofConfined()) {
        // libraryLookup là một restricted FFM method:
        SymbolLookup lookup =
                SymbolLookup.libraryLookup(absoluteLibraryFile, arena);

        // Các thao tác tiếp theo phải dùng ABI/signature/lifetime chính xác.
        // Không tự suy rằng lookup thành công nghĩa là call an toàn.
        System.out.println(lookup);
    }
}
```

Đây là **đoạn phương thức minh họa** (đặt trong class Java). Nó chỉ load library và tạo lookup, không gọi symbol cụ thể. Chỉ dùng đường dẫn library thực sự được tin cậy; code native có thể chạy **ngay lúc load**.

**Hai điểm cần tránh:**

1. `Linker.nativeLinker()` bản thân cung cấp linker cho platform; việc **tạo downcall/upcall handles hoặc load native library** mới thuộc các thao tác restricted tương ứng. Không suy “cứ import `java.lang.foreign` là phải cấp quyền”; xác định đúng lời gọi.
2. FFM có kiểm soát lifetime/bounds tốt hơn một số kiểu JNI/Unsafe truyền thống, nhưng **định nghĩa sai FunctionDescriptor, ABI hoặc `MemorySegment.reinterpret`** vẫn có thể crash JVM. Cấp quyền không chứng minh tính đúng.

Khi thay JNI bằng FFM, vẫn phải kiểm kê **module dùng restricted FFM** và cập nhật `--enable-native-access`. Cơ chế chuẩn hóa Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử trong Java 24 **độc lập** với chính sách native access này.

## 10. Kiểm thử nâng cấp: bắt đầu từ JDK đang chạy, không chỉ code đã compile

### 10.1. Giai đoạn A — Lập baseline trên JDK hiện hành

1. Xác nhận **JDK vendor/build/update**, OS, CPU architecture, container base image, ABI (`glibc/musl` nếu Linux).
2. Lấy **dependency tree/BOM/SBOM** và artifacts thực tế, cả transitive jars và native binaries.
3. Chạy `jnativescan` trên target release và lưu kết quả theo module/JAR.
4. Chạy workload với `--illegal-native-access=warn` **trước khi cấp phép đại trà**, lưu stderr và JFR native library events.
5. Ghi ai chịu trách nhiệm mỗi native path, requirement, platform coverage, fallback và bản vá bảo mật.
6. Không thay đồng thời JDK, library versions, container image và module layout nếu chưa có baseline.

### 10.2. Giai đoạn B — Test tương thích tương lai với `deny`

1. Chỉ cấp `--enable-native-access` cho các module đã xác định.
2. Chạy **`--illegal-native-access=deny`** trong unit/integration/E2E tests.
3. Bao phủ **cold start, startup agents, happy path, optional feature, first-call native binding, lỗi và failover**; warning ở JDK hiện tại có thể chỉ xuất hiện ở lần đầu.
4. Thử **đủ các OS/architectures** đã cam kết, đặc biệt native binaries khác nhau trong `linux/amd64`, `linux/arm64`, Windows và macOS.
5. Kiểm tra crash, library missing, ABI mismatch, memory pressure, resource cleanup và security auditing.
6. Nếu một path lỗi: xác minh **thao tác nào, module caller nào**; không tự động chuyển toàn bộ system sang `ALL-UNNAMED`.

### 10.3. Giai đoạn C — Nâng cấp JDK và thay dependency có kiểm soát

| Thay đổi | Điều cần kiểm tra |
| --- | --- |
| **JDK 21 → JDK 25 LTS** | FFM đã chuẩn từ 22; JNI restriction từ 24; provider/agent compat |
| **JDK 24 → 25** | Bỏ các giả định non-LTS, cập nhật thư viện native và test deny |
| **JDK 25 → 27** | `warn` vẫn mặc định (tính đến 11/2026), nhưng tiếp tục test `deny` |
| **Classpath → module path** | Automatic module names, split packages, reflection, ServiceLoader, resource lookup |
| **JNA/JNI → FFM** | ABI descriptors, memory lifetime, downcall permissions, hiệu năng và error handling |
| **Container architecture/OS** | Native library binary, libc/OS loader và file permissions |
| **Custom jlink/jpackage** | Launcher JVM args, module graph và native artifacts trong distribution |

Đừng xem `--enable-native-access` là **một cờ lúc compile**; nếu compiler/Gradle test passes nhưng Kubernetes image không mang cờ runtime thì ứng dụng có thể warning/exception ngoài production.

### 10.4. Đề xuất gate trong CI

Một CI gate hữu ích:

```text
Inventory: dependency/SBOM đầy đủ, có owner
  -> jnativescan scan theo target --release
  -> manual review quyền theo modules
  -> integration tests với --illegal-native-access=deny
  -> native library load/ABI/platform tests
  -> security & performance smoke tests
  -> approval + canary deployment
```

Kết quả nên lưu **module names, startup args, JDK version, native binary checksums, test matrix và exceptions đã phê duyệt**. Một test không chạy đến native path không được ghi “fully ready”.

## 11. Thực thi quyền ở Gradle, Maven, IDE và deployment

### 11.1. Gradle Kotlin DSL (JDK 25 LTS ví dụ)

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

// Tên module phải là tên thật, đã xác minh bằng jar/jnativescan.
val nativeAccessArgs = listOf(
    "--enable-native-access=com.example.nativebridge",
    "--illegal-native-access=deny"
)

tasks.withType<Test>().configureEach {
    jvmArgs(nativeAccessArgs)
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs(nativeAccessArgs)
}
```

Đoạn Gradle chỉ cấu hình **JVM test/JavaExec** trong Gradle, không tự đặt flags cho container/systemd/launcher Java ngoài Gradle. Nếu tests chạy classpath và native bridge chưa được modular hóa, mẫu `com.example.nativebridge` sẽ **không** cấp quyền cho unnamed module; cần đổi cấu trúc module hoặc tạm dùng `ALL-UNNAMED` với ràng buộc.

### 11.2. Maven Surefire

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <argLine>
      --enable-native-access=ALL-UNNAMED
      --illegal-native-access=deny
    </argLine>
  </configuration>
</plugin>
```

Đây là mẫu cho **tests chạy classpath**, không phải đề xuất dùng `ALL-UNNAMED` cho mọi deployment. Nếu có JaCoCo/agents sử dụng `argLine`, **hợp nhất** cấu hình thay vì ghi đè khiến mất instrumentation.

### 11.3. Runtime service/container

Ví dụ giả định khi **native bridge đã là named module**:

```text
java \
  --enable-native-access=com.vendor.codec \
  --illegal-native-access=deny \
  --module-path /opt/app/modules \
  -m com.example.app/com.example.app.Main
```

Ghi cờ đúng trong **Kubernetes Deployment/Helm values**, Docker entrypoint, launcher hoặc service config; kiểm tra `java` thực được dùng và module name ở đúng runtime. Với ứng dụng dựa classpath:

```text
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

Cấu hình classpath là một **ngoại lệ có phạm vi rộng**, phải được ghi nhận về security review; khi có thể, giảm quyền bằng module path.

### 11.4. Không hard-code cấu hình native cho mọi thư viện

Library developer nên **tài liệu hóa** rằng module cần quyền, nhưng **application developer/deployer** là bên quyết định cấp quyền. Một dependency không nên tự sửa launcher flags hoặc lặng lẽ cho phép mọi native access của cả JVM. Đây chính là nguyên tắc *integrity by default* của JEP 472.

## 12. Phân biệt các lỗi native access khi nâng cấp

| Triệu chứng | Nguyên nhân cần kiểm tra | Phương án đúng |
| --- | --- | --- |
| Warning `System.loadLibrary` tại JDK 24–27 | Module gọi restricted method chưa được cấp quyền | Xác định module từ warning/scan; cấp `--enable-native-access` thích hợp |
| `IllegalCallerException` ở `deny` | Module thiếu quyền | Không che exception; đưa module vào inventory và cấp có review |
| `UnsatisfiedLinkError: no X in java.library.path` | JVM không tìm native library | Kiểm tra file, `-Djava.library.path` và packaging, **khác** quyền |
| `UnsatisfiedLinkError: wrong ELF class` hoặc Win32 error | Binary sai 32/64-bit, arch hoặc platform | Chọn native artifact đúng target ABI |
| Lỗi thiếu `libstdc++`/`glibc`/DLL dependency | Phụ thuộc OS không được đóng gói | Kiểm tra loader paths, OS base image, dependencies |
| JNI symbol không tìm thấy | Sai tên exported symbol, signature hoặc header | Sinh header bằng `javac -h`, kiểm tra ABI, `JNI_OnLoad` |
| JVM crash/SIGSEGV sau khi cấp quyền | Native memory corruption hoặc ABI mismatch | Phân tích `hs_err_pid*.log`, native stack và version; không mở quyền rộng hơn |
| `InaccessibleObjectException` | Encapsulation/reflection, không phải native policy | Kiểm tra module opens/migrate JDK internals; không giải bằng `--enable-native-access` |
| FFM `WrongThreadException` / scope invalid | Arena confinement/lifetime | Sửa code memory ownership; không phải lỗi module permission |
| `NoClassDefFoundError` sau module-path migration | Sai module graph/classloader/dependency | Khôi phục mapping/resolve modules; không phải lỗi native permission |
| `jnativescan` rỗng nhưng runtime có JNI | Dynamic plugin/reflection/native-only/dependency chưa scan | Mở rộng inventory và workload, dùng JFR/OS |
| `--enable-native-access=M` mà warning vẫn có | Tên module sai hoặc load/bind nằm ở module khác | Kiểm tra `jar --describe-module`, `Module.getName` và warnings |
| CI chạy ổn, container fail | Startup args/toolchain khác hoặc native binary thiếu | So CLI, image, JDK version, arch, permissions |
| JDK 27 warning biến mất sau `ALL-UNNAMED` | Cấp quyền rộng đã che tín hiệu | Thu hẹp quyền dần; test deny với module path |

### Thứ tự điều tra đề xuất

1. **Loại lỗi:** `IllegalCallerException`, `UnsatisfiedLinkError`, `ExceptionInInitializerError` (bọc lỗi load trong static initializer), crash hay reflection error?
2. **Caller/module:** class và module tạo restricted call; xác minh dùng `Module.isNativeAccessEnabled`.
3. **Native binary:** đã tồn tại chưa, file type/arch/ABI, transitive dependencies, OS loader permissions?
4. **Bản JDK:** vendor/build/update, mode `--illegal-native-access` và startup args thực.
5. **Test path:** lỗi chỉ xuất hiện ở first invocation, plugin path, container platform hay độ tải cụ thể?
6. **Sửa đúng tầng**, chạy lại cùng workload với `deny` và lưu kết quả cho lần nâng cấp sau.

## 13. Biên giới bảo mật và lựa chọn kiến trúc dài hạn

### 13.1. Giảm rủi ro trước khi cấp quyền

**Có thể cân nhắc:**

- Thay native library chỉ dùng một phép toán đơn giản bằng **Java chuẩn** khi hiệu năng/khả năng triển khai đáp ứng.
- Chuyển từ JNI phức tạp sang FFM chuẩn để giảm boilerplate và sử dụng memory lifetimes/bounds chặt hơn — **không mất yêu cầu quyền cho restricted operations**.
- Đưa code thật sự cần native access vào **một named bridge module**, thay vì cấp quyền cho cả unnamed classpath.
- Chạy native-intensive/untrusted workload trong **process/container riêng** với OS limits và IPC có kiểm soát, nếu mô hình đe dọa yêu cầu.
- Pin và ký/verify native binary, SBOM, vulnerability scan, cập nhật kịp bản vá vendor, giới hạn temp extraction directories và quyền ghi.
- Audit callbacks, pointers, buffer lifetimes, thread confinement, crashes và error paths của JNI/FFM.

**Không thể suy:** “đã dùng named module ⇒ native code an toàn”; một module có quyền vẫn có thể nạp mã native nguy hiểm trong cùng process. `--enable-native-access` là quyết định **chấp nhận khả năng gọi native**, không phải security boundary chống native code đã được tải.

### 13.2. Các điểm cần tách khỏi JEP 472

| Cơ chế khác | Mục đích riêng | Có thay native permission? |
| --- | --- | --- |
| **`--enable-preview`** | Preview language/API của release tương ứng | **Không** |
| **`--add-opens`/`--add-exports`** | Java module encapsulation | **Không** |
| **JEP 498 / `sun.misc.Unsafe` warnings** | Chuẩn bị loại bỏ API memory-access không hỗ trợ | **Không**; rủi ro có thể đồng thời tồn tại |
| **JEP 486 — Security Manager** | Vô hiệu hóa vĩnh viễn Security Manager từ JDK 24 | **Không**; không là cơ chế grant JNI |
| **JEP 454 — FFM API** | API chuẩn thay thế nhiều trường hợp JNI | Vẫn có restricted methods |
| **JEP 491 — virtual threads + synchronized** | Thay đổi pinning/monitor trong JDK 24 | Không cấp native access; native frames vẫn ảnh hưởng behavior |
| **JEP 493 — jlink runtime-image linking** | Tạo runtime image không cần packaged JMODs trong bản build hỗ trợ | Không tự cấp native access |
| **JEP 483 — AOT class loading/linking** | Cải thiện startup trong JVM | Không sửa quyền native; test AOT/CDS riêng |
| **JEP 496/497 — ML-KEM/ML-DSA** | Thuật toán mật mã hậu lượng tử | Không phải quyền nạp arbitrary native code |

Khi nâng cấp JDK, một ứng dụng có thể gặp **nhiều loại warning riêng**. Không gộp warning từ `Unsafe` hay final-field mutation vào nhóm JNI rồi cấp `ALL-UNNAMED` như cách “sửa chung”.

## 14. Báo cáo migration và tiêu chí hoàn thành

Bảng đánh giá triển khai nên có **cả mức độ bao phủ và quyền đã cấp**:

| Tiêu chí | Bằng chứng cần lưu | Đạt khi |
| --- | --- | --- |
| **Artifact coverage** | BOM/SBOM, checksums, transitive JARs | Không còn dependency chưa có owner |
| **Static scan** | `jnativescan --release <target>` outputs | Các module native có người review |
| **Runtime coverage** | JFR/standard error từ workflows bao phủ | First-use native, optional paths và agents đã kiểm thử |
| **Module policy** | Danh sách `--enable-native-access=M...` | Có lý do theo từng module; không cấp quá rộng không giải thích |
| **Strict-mode gate** | Integration/E2E với `--illegal-native-access=deny` | Không có **unauthorized** `IllegalCallerException` |
| **Native artifact compatibility** | OS/arch/ABI/libc matrix | Load + function invocation thành công trên platform hỗ trợ |
| **Security** | Provenance, CVEs, signatures, KMS/HSM vendor docs | Native binary/agent đạt chính sách bảo mật |
| **Stability** | Crash logs, memory/CPU, latency/throughput | Không hồi quy vượt SLO |
| **Release** | Startup args, JDK version, deployment checks | Config của runtime thật giống policy đã duyệt |
| **Future maintenance** | Owner, dependency update policy, review date | Quyền được kiểm kê lại mỗi khi JDK/lib thay đổi |

**Ví dụ yêu cầu acceptance:** “Trên JDK 25 LTS và JDK 27 theo các build được phê duyệt, mọi integration tests trên linux/amd64 và linux/arm64 chạy với `--illegal-native-access=deny`; chỉ các module `com.vendor.codec` và `com.example.nativebridge` có quyền; không có IllegalCallerException, missing library hoặc native crash trong những workloads đã thử.”

Đây là **mục tiêu test có giới hạn rõ ràng**, không phải cam kết mọi platform hoặc mọi đường gọi hiếm đều đã được chứng minh.

## 15. Câu hỏi ôn tập

**1. Vì sao `--enable-native-access=ALL-UNNAMED` không phù hợp làm lời giải cuối cùng cho mọi app?** Vì nó cấp quyền cho **toàn bộ code trên classpath**, gồm những dependency không cần native; cách ít quyền hơn là tách đúng bridge lên named module rồi cấp riêng.

**2. Java 27 mặc định đã chặn JNI hay chưa?** Chưa. Theo tài liệu Java 27, mặc định là **`warn`**. Nhưng `deny` sẽ là mặc định ở release tương lai; cần kiểm thử từ bây giờ.

**3. `jnativescan --print-native-access` không in module nào, có thể xóa hết native tests không?** Không. Static scan có thể bỏ các plugin/JAR không quét, dynamically generated code, native binaries và các đường gọi chỉ xuất hiện trong runtime.

**4. Khi chạy `--illegal-native-access=deny` bị `IllegalCallerException`, thêm `-Djava.library.path` có sửa không?** Không. Library path giải quyết **tìm binary**; native access flag giải quyết **quyền thực hiện restricted call**.

**5. Thư viện tải bằng `System.loadLibrary` ở module A, phương thức `native` khai báo ở module B. Cấp module nào?** Phải xem **hai restricted operations**; có thể cả A và B cần quyền tương ứng.

**6. Đưa JAR lên module path có tự biến nó thành thư viện an toàn không?** Không. Automatic module chỉ cung cấp **tên và ranh giới cấp quyền rõ hơn**; native code và các ABI risks vẫn tồn tại.

**7. FFM API chuẩn hóa từ JDK 22 thì có cần `--enable-native-access` nữa không?** Có, với **restricted FFM methods** như `SymbolLookup.libraryLookup`, `Linker.downcallHandle` và `MemorySegment.reinterpret`. Những thao tác không restricted không nhất thiết cần.

**8. Bật quyền native cho module có làm lệnh `java -jar` tự nhận đúng `libfoo.so` không?** Không. Vẫn cần file native đúng OS/architecture, loader path và dependencies.

**9. Warning JNI chỉ xuất hiện một lần rồi biến mất; có thể coi lỗi đã tự hết không?** Không. JEP 472 có thể phát **tối đa một warning cho mỗi module**; những calls tiếp theo vẫn tồn tại và sẽ bị chặn nếu bật `deny` mà không cấp quyền.

**10. Trong CI có nên để `--illegal-native-access=allow` để giảm nhiễu warning?** Không nên. Nó che rủi ro nâng cấp; dùng **`deny` kèm những `--enable-native-access` đã được phê duyệt**.

## 16. Tài liệu chính thức và nguồn tham khảo

1. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): chính sách JDK 24, loading và binding JNI, warnings, permission scopes.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 472 và cảnh báo native access từ JDK 24.
3. [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): native restrictions, `allow/warn/deny`, `jnativescan`, JFR native-load events, module path.
4. [Oracle JDK 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): các option `--enable-native-access`, `--illegal-native-access` và thông báo kế hoạch thay mặc định.
5. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): danh sách restricted FFM methods, cấp quyền qua CLI/manifest/jlink/dynamic layers.
6. [Oracle JDK 24 — jnativescan command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html) và [JDK 27 — jnativescan command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): `--class-path`, `--module-path`, `--add-modules`, `--release` và `--print-native-access`.
7. [Oracle JDK 27 — `Module.isNativeAccessEnabled`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): xác định quyền trên **module cụ thể**.
8. [Java Native Interface Specification JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/index.html): nạp thư viện, native binding, JNI lifecycle và các rủi ro.
9. [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM được chuẩn hóa từ JDK 22 nhưng vẫn có restricted operations.
10. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): vì sao Security Manager cũ không giải quyết native policy từ JDK 24.
11. [Oracle JDK 27 — JFR](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) và [jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): quan sát thư viện native đã load và các bản ghi runtime.
12. [OpenJDK JAR File Specification — Enable-Native-Access](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html): manifest `Enable-Native-Access: ALL-UNNAMED` cho executable JAR.

> **Ghi nhớ:** Khi nâng cấp JDK, **không cấp `ALL-UNNAMED` chỉ để xóa warning**. Hãy **kiểm kê dependency/JAR/native binary → quét `jnativescan` → quan sát runtime/JFR → xác định đúng module thực hiện restricted calls → cấp `--enable-native-access` tối thiểu → chạy toàn bộ workflow với `--illegal-native-access=deny`**. Java 24–27 vẫn mặc định `warn`, nhưng tương lai sẽ chuyển sang `deny`; cấu hình ít quyền nhất hôm nay vừa giảm rủi ro vừa tránh lỗi khi nâng cấp.
