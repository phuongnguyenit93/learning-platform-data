# Kiểm kê API nội bộ bằng jdeps và deprecation bằng jdeprscan

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Nâng cấp ứng dụng lên Java 24.
>
> **Mục tiêu:** sử dụng hai công cụ có sẵn trong JDK là `jdeps` và `jdeprscan` để phát hiện sự phụ thuộc vào **JDK internal APIs** và các **Java SE APIs đã deprecated** trong ứng dụng và thư viện, xác định artifact sở hữu, ưu tiên xử lý, rồi kết hợp kiểm thử runtime để nâng từ JDK cũ lên JDK 24 hoặc bản JDK mới được bảo trì.

**Hiện trạng (29/11/2026):** `jdeps --jdk-internals` và `jdeprscan` vẫn là công cụ phân tích tĩnh hữu ích trên **JDK 24–27**. `jdeps` phát hiện tham chiếu bytecode tới **các API nội bộ của JDK**; `jdeprscan` phát hiện tham chiếu tới **Java SE API có đánh dấu deprecated**, kể cả nhóm **deprecated for removal**. Chúng trả lời **hai câu hỏi khác nhau**. Không có công cụ nào tự chứng minh toàn bộ ứng dụng tương thích khi chạy: reflection, bytecode sinh động, JNI, runtime flags và thay đổi hành vi vẫn phải kiểm thử.

**Nguyên tắc:** kiểm kê **JAR của ứng dụng, runtime dependencies, agents, plugin và các multi-release class variants** bằng công cụ từ đúng JDK mục tiêu. Không chỉ quét một `app.jar` rồi tuyên bố sạch; không dùng `--add-opens`, `--add-exports` hay flags tắt cảnh báo làm giải pháp lâu dài. Chuyển sang API chuẩn hoặc bản dependency được nhà cung cấp bảo trì, sau đó chạy integration tests trên JVM triển khai thật.

## 1. Rủi ro khi nâng cấp không chỉ là lỗi biên dịch

Khi ứng dụng chuyển từ Java 8/11/17/21 lên Java 24 hoặc JDK mới hơn, có thể gặp nhiều lớp vấn đề:

| Loại | Ví dụ | Nơi phát hiện |
| --- | --- | --- |
| **JDK internal API** | `sun.misc.Unsafe`, `jdk.internal.*` | `jdeps --jdk-internals` |
| **Java SE deprecated API** | `System.getSecurityManager()` | `jdeprscan` |
| **Deprecated for removal** | Java SE API có `@Deprecated(forRemoval=true)` | `jdeprscan --for-removal` |
| **Runtime option không được hỗ trợ** | `-Djava.security.manager=allow` | JVM startup + release notes |
| **Runtime warning** | JEP 498 cho phương thức Unsafe memory-access | Runtime logs, `debug`/`deny` tests |
| **Restricted native access** | JNI/FFM, `System.loadLibrary` | JEP 472 và runtime permissions |
| **Thay đổi hành vi** | CLDR, timezone, GC, charset | Regression tests theo JDK build |
| **Vendor API deprecation** | `com.vendor.LegacyApi` | Vendor docs, compiler/source audit |
| **Dynamic dependencies** | `Class.forName`, agents, generated classes | Test có workload và runtime inspection |

**Cần phân biệt:**

- **Internal**: không thuộc hợp đồng API ổn định của Java SE. Có thể vẫn được export từ module `jdk.unsupported` nhưng **không có cam kết tương thích**.
- **Deprecated**: API công khai vẫn có thể dùng được ở một phiên bản nhưng không được khuyến khích sử dụng.
- **Deprecated for removal**: mức cảnh báo nghiêm trọng hơn, có thể bị xóa trong tương lai; không đồng nghĩa đã bị xóa ngay.
- **Disabled**: API còn hiện diện ở bytecode nhưng hành vi đã vô hiệu. Security Manager trong JDK 24 là ví dụ quan trọng.
- **Removed**: phương thức/lớp/VM flag không còn khả dụng hoặc bị JVM từ chối.

## 2. Vai trò của hai công cụ

~~~text
             Source + application artifacts
                          │
                       .class
                          │
           ┌──────────────┴──────────────┐
           │                             │
           ▼                             ▼
  jdeps --jdk-internals            jdeprscan
           │                       --for-removal
           ▼                             ▼
  JDK internal API refs         Java SE deprecated refs
           │                             │
           └──────────────┬──────────────┘
                          │
             Findings theo JAR + owner
                          │
           Đối chiếu JDK release notes
                          │
       Thay API / nâng dependency / sửa config
                          │
       Compile + startup + integration/load tests
~~~

| Tiêu chí | `jdeps --jdk-internals` | `jdeprscan` |
| --- | --- | --- |
| **Mục tiêu** | Tham chiếu tới API **nội bộ JDK** | Tham chiếu tới API **Java SE bị deprecated** |
| **Đầu vào** | Class, JAR, directory, module | Class, JAR, directory, tên class |
| **Thông tin đầu ra** | Class nào tham chiếu internal class nào | Class nào dùng deprecated type/method/field |
| **Release argument** | `--multi-release 24` chọn variant class của **multi-release JAR** | `--release 24` chọn danh mục deprecation của **Java SE 24** |
| **Tùy chọn sàng lọc** | `--jdk-internals`, `--recursive` | `--for-removal` |
| **Dependency resolution** | Classpath và module path | Classpath (đúng cú pháp riêng của tool) |
| **Third-party deprecation** | Không phải nhiệm vụ | **Không báo** `@Deprecated` của thư viện ngoài Java SE |
| **Reflection/runtime** | Không quan sát toàn bộ | Không quan sát toàn bộ |

**Chú ý:** `jdeps --multi-release 24` **không giống** `jdeprscan --release 24`; hai flags có ý nghĩa khác nhau, và `jdeprscan` không có tùy chọn `--multi-release` tương đương trong JDK 24.

## 3. Chuẩn bị bộ dữ liệu kiểm kê

Hãy xác định trước **JDK đang chạy thực tế** và **tất cả artifacts triển khai**, không chỉ nguồn code.

~~~text
Application deployment
├── app.jar hoặc thư mục classes/
├── lib/
│   ├── framework.jar
│   ├── codec.jar
│   ├── database-driver.jar
│   └── third-party-transitive.jar
├── Java agents (-javaagent)
├── optional plugins / runtime-loaded modules
├── generated bytecode
└── JVM runtime + OS/container startup options
~~~

Trên bản **full JDK** của mục tiêu:

~~~bash
java --version
javac --version
jdeps --version
jdeprscan --version
jdeps --help
jdeprscan --help
~~~

- Dùng **JDK 24 tools** để lập baseline Java 24; khi target là JDK 27, dùng **JDK 27 tools** và chạy tests thực tế trên JVM 27.
- `jdeprscan --release 27` chỉ hợp lệ khi **phiên bản scanner** có hỗ trợ release 27, **không** chạy được từ `jdeprscan` thuộc JDK 24.
- Trong **jlink runtime image** tối giản, các công cụ `jdeps`/`jdeprscan` có thể không được đóng gói; chạy scan tại CI stage có **đủ JDK tools**.
- `java.version` và `java.runtime.version`, vendor, update level, OS, kiến trúc CPU và image digest nên có trong report. JDK 24 không phải bản LTS, nên baseline chỉ dùng để học và chuẩn bị migration; production dùng JDK còn được nhà cung cấp bảo trì.

### 3.1. Truy ra ai đưa dependency vào ứng dụng

Trong project Maven:

~~~bash
mvn dependency:tree
~~~

Trong project Gradle dùng Wrapper:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Hai lệnh trên là **ví dụ cho người học**, không phải bước mà worker thực thi trên kho bài giảng này. Dữ liệu dependency graph dùng để ánh xạ **JAR bị báo** về **direct dependency** hoặc **transitive owner** và phiên bản cần nâng.

**Fat JAR và nested JAR:** công cụ JDK không nhất thiết tự duyệt các JAR nhúng trong `BOOT-INF/lib/`. Hãy chuẩn bị classpath từ **các dependency JAR riêng của build** hoặc tách artifact trong bước audit. Không coi việc chỉ quét vỏ `app.jar` là đã quét đủ mọi lớp mà runtime tải.

## 4. Dùng `jdeps --jdk-internals` trên một ứng dụng

Giả sử đã chuẩn bị:

~~~text
target/app.jar
target/lib/transport.jar
target/lib/serialization.jar
target/lib/database.jar
~~~

Lệnh minh họa trong Bash (một dòng để tránh lỗi sao chép shell):

~~~bash
jdeps --jdk-internals --multi-release 24 --class-path "target/lib/*" target/app.jar
~~~

Ý nghĩa:

- `--jdk-internals`, hay `-jdkinternals`: yêu cầu hiển thị **class-level JDK internal dependencies**.
- `--multi-release 24`: chọn code variant phù hợp khi thư viện là **multi-release JAR**.
- `--class-path "target/lib/*"`: cung cấp dependencies cho scanner phân giải tham chiếu; dấu ngoặc kép tránh shell mở rộng wildcard ngoài dự kiến.
- `target/app.jar`: artifact đầu vào.

Một output **minh họa**:

~~~text
app.jar -> jdk.unsupported
   com.example.buffer.FastBuffer -> sun.misc.Unsafe  JDK internal API (jdk.unsupported)

JDK Internal API      Suggested Replacement
-------------------   --------------------------------
sun.misc.Unsafe       Supported Java APIs where possible
~~~

Đọc **class trực tiếp tham chiếu**, **internal class** và **artifact chứa class**. Khi cần biết chính xác phương thức Unsafe nào được gọi, xem source/decompiler có kiểm soát hoặc runtime stack trace. `jdeps` phân tích **bytecode-level class references**, không xác minh thao tác Unsafe đã thực thi ở production.

### 4.1. Recursive dependencies

~~~bash
jdeps --jdk-internals --recursive --multi-release 24 --class-path "target/lib/*" target/app.jar
~~~

`--recursive` mở rộng duyệt các dependencies mà scanner có thể phân giải. Theo tài liệu `jdeps`, chế độ `--jdk-internals` mặc định cũng có thể xem các class được đưa qua classpath, tùy phạm vi `-include`; vì vậy kết quả cần được **gắn với artifact đầu vào rõ ràng** để không tính sai ownership.

### 4.2. Quét từng JAR để ghi đúng owner

Bash trên Linux/macOS:

~~~bash
for jar in target/lib/*.jar; do
  echo "===== $jar ====="
  jdeps --jdk-internals --multi-release 24 --class-path "target/lib/*" "$jar"
done
~~~

PowerShell trên Windows:

~~~powershell
Get-ChildItem .\target\lib -Filter *.jar -File | ForEach-Object {
    Write-Host "===== $($_.Name) ====="
    & jdeps --jdk-internals --multi-release 24 --class-path "target/lib/*" $_.FullName
}
~~~

Trên Windows, nếu tự viết danh sách đường dẫn classpath, phân cách bằng **`;`**. Trên Linux/macOS, phân cách bằng **`:`**. Các lệnh trên cần được điều chỉnh theo vị trí JAR thực tế trong hệ thống.

### 4.3. Một số option hữu ích và xung đột

| Option | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| `--jdk-internals` | Tìm JDK internal class refs | **Không kết hợp** với `-p`, `-e` hoặc `-s` |
| `--recursive` | Duyệt transitive dependencies | Cần đầy đủ classpath/module path |
| `--multi-release 24` | Chọn class variant Java 24 | Không phải cách kiểm tra deprecation version |
| `--module-path` | Nơi tìm named modules | Dùng cho ứng dụng JPMS |
| `--module` | Chỉ định module gốc | Đảm bảo module graph được giải quyết |
| `--print-module-deps` | In danh sách modules phục vụ `jlink` | **Không thay** `--jdk-internals` |
| `--ignore-missing-deps` | Bỏ qua unresolved dependencies | **Không được** dùng để kết luận audit đầy đủ |
| `--missing-deps` | Tìm các tham chiếu chưa resolve | Có ích khi báo lỗi audit |

**Khác biệt quan trọng:** `--ignore-missing-deps` thuộc `jdeps`, không phải lựa chọn chuẩn của `jdeprscan`. Bỏ qua dependency chưa resolve chỉ phù hợp để tìm hiểu ban đầu, không phải release gate.

## 5. Multi-release JAR: chọn đúng class variant

Một JAR có thể chứa các class cho nhiều JDK:

~~~text
library.jar
├── com/example/FastAccess.class
├── META-INF/versions/17/com/example/FastAccess.class
└── META-INF/versions/24/com/example/FastAccess.class
~~~

Thử:

~~~bash
jdeps --jdk-internals --multi-release 17 library.jar
jdeps --jdk-internals --multi-release 24 library.jar
~~~

Nếu biến thể Java 17 dùng `sun.misc.Unsafe` nhưng biến thể Java 24 chuyển sang `VarHandle`, kết quả quét có thể khác. Đây là **bằng chứng static dependency theo variant**, không phải cam kết runtime trong mọi môi trường.

Với ứng dụng phải chạy cả JDK 21 và JDK 24, cần phân tích theo **hai runtime targets**. Với `jdeprscan`, vì không có `--multi-release` tương đương, hãy kiểm tra riêng các **versioned classes/source** nếu thư viện phức tạp; không tin một lệnh `--release 24` sẽ tự chọn đúng variant.

## 6. Named modules và modular applications

Với JPMS, lệnh `jdeps` có thể đặt **module path** và **root module**:

~~~bash
# Linux/macOS, dấu ":" phân cách module paths:
jdeps --jdk-internals --multi-release 24 --module-path "mods:external-mods" --module com.example.app
~~~

Trong Windows, thay `:` bằng `;` cho danh sách module paths. Nếu ứng dụng có cả classpath và module path, audit phải phản ánh mô hình triển khai thực tế.

Một lệnh khác thường gặp:

~~~bash
jdeps --print-module-deps --multi-release 24 --class-path "target/lib/*" target/app.jar
~~~

`--print-module-deps` giúp xác định JDK modules cần đưa vào custom runtime qua `jlink`. Nó **không thay thế** việc tìm JDK internal APIs. Một runtime có đủ modules vẫn có thể hỏng do reflection, service providers, native access hoặc thay đổi hành vi.

## 7. `jdeprscan`: quét deprecations của Java SE

`jdeprscan` chỉ báo các API deprecated **thuộc Java SE**. Nó **không** báo những deprecated APIs của thư viện bên thứ ba, dù thư viện có annotation `@Deprecated`.

Trên **JDK 24**:

~~~bash
# Kiểm tra mọi Java SE deprecated APIs có thể phát hiện theo release 24:
jdeprscan --release 24 --class-path "target/lib/*" target/app.jar

# Chỉ các Java SE APIs được đánh dấu for removal:
jdeprscan --for-removal --release 24 --class-path "target/lib/*" target/app.jar
~~~

`--release 24` chọn **bộ thông tin deprecated API của Java SE 24**, không chọn versioned bytecode trong multi-release JAR. Khi muốn kiểm kê Java SE deprecated APIs mới đến JDK 27, dùng scanner của JDK 27 và `--release 27`.

### 7.1. Option tham khảo

| Option | Chức năng |
| --- | --- |
| `--class-path PATH` | Đường dẫn giải quyết phụ thuộc của lớp/JAR được quét |
| `--for-removal` | Chỉ các APIs có `forRemoval=true` |
| `--release N` | Chọn bộ Java SE deprecated APIs theo release N mà tool hỗ trợ |
| `--list` | Liệt kê API deprecated **không quét một JAR** |
| `--list --for-removal` | Liệt kê các APIs flagged for removal |
| `--verbose` | Thêm thông tin chẩn đoán |
| `--help` | Xem danh sách releases/options hợp lệ với JDK đang chạy tool |

Ví dụ:

~~~bash
jdeprscan --release 24 --for-removal --list
~~~

Không truyền `app.jar` sau `--list`. Lệnh này liệt kê **metadata API**, không phải findings của application.

### 7.2. Đọc JVM descriptors trong báo cáo

Một dạng output minh họa:

~~~text
class com/example/LegacyPolicy uses deprecated method
    java/lang/System::getSecurityManager()Ljava/lang/SecurityManager;
~~~

Nó cho biết:

1. Class tham chiếu: `com/example/LegacyPolicy`.
2. Java SE method: `System.getSecurityManager()`.
3. `Ljava/lang/SecurityManager;`: kiểu trả về theo JVM descriptor, là reference type.

Một ví dụ trong tài liệu Oracle:

~~~text
class org/apache/commons/math3/util/MathUtils uses deprecated method
    java/lang/Double::<init>(D)V
~~~

`<init>` là constructor; `D` là `double`, `V` là `void`. JVM descriptors quan trọng khi Java class có **nhiều overload**: hãy thay đúng signature được scanner báo, không chỉ tìm theo tên method.

### 7.3. Quét tất cả dependencies chứ không chỉ ứng dụng

Bash:

~~~bash
for jar in target/lib/*.jar; do
  echo "===== $jar ====="
  jdeprscan --for-removal --release 24 --class-path "target/lib/*" "$jar"
done
~~~

**`--class-path` phục vụ phân giải class**, không đồng nghĩa mỗi JAR có mặt trong classpath đã được báo cáo đầy đủ. Để ghi kết quả cho thư viện A, hãy đưa **JAR A vào danh sách đối tượng scan**.

Nếu xuất hiện:

~~~text
error: cannot find class com.vendor.OptionalCodec
~~~

thì scan **không đầy đủ**. Hãy bổ sung JAR thiếu, kiểm tra path/module dependencies hoặc class file version; **không đánh dấu PASS** chỉ vì không thấy deprecated finding.

## 8. Fixture thực hành để thấy hai báo cáo khác nhau

**Chỉ phục vụ bài tập nhận diện API lỗi thời. Không đưa mã này vào production.**

**Tệp:** `MigrationScanFixture.java`

~~~java
// CỐ Ý dùng JDK internal API và deprecated API để thử scanner.
import sun.misc.Unsafe;

public final class MigrationScanFixture {
    // Chỉ là type reference; không tạo instance và không gọi Unsafe.
    private Unsafe unusedInternal;

    public static boolean legacyManagerPresent() {
        // JDK 24+: luôn false; không thể làm permission guard.
        return System.getSecurityManager() != null;
    }
}
~~~

Biên dịch bằng **JDK 24 javac** trong môi trường thực hành:

~~~bash
javac -Xlint:removal MigrationScanFixture.java
~~~

**Vì đây là một fixture cố tình nhắc tới `sun.misc.Unsafe`**, ví dụ không dùng `javac --release 24` để tránh biến việc truy cập internal API thành một công thức build production. Với code ứng dụng thật, dùng `javac --release <mức Java SE được hỗ trợ>` để hạn chế dùng APIs ngoài bản public target.

Quét:

~~~bash
jdeps --jdk-internals --multi-release 24 MigrationScanFixture.class
jdeprscan --for-removal --release 24 MigrationScanFixture.class
~~~

Kỳ vọng khái niệm:

| Tool | Finding |
| --- | --- |
| `jdeps` | `sun.misc.Unsafe` vì field có type tham chiếu API nội bộ, **dù không thực thi** |
| `jdeprscan` | `System.getSecurityManager()` / `SecurityManager` thuộc Java SE deprecated for removal |
| Runtime | Fixture không có `main`; không cần thực thi để chứng minh **static references** |

Không khẳng định hai công cụ sẽ luôn có đúng cùng định dạng output ở mọi vendor. Sau bài thực hành, **xóa các references** khỏi mã dự án; đừng chọn `@SuppressWarnings` để ẩn rủi ro trong production.

## 9. Ưu tiên JDK 24: các thay đổi gây lỗi thực tế

### 9.1. Unsafe memory access — JEP 471 và JEP 498

- Từ **JDK 23**: các phương thức **memory-access** của `sun.misc.Unsafe` được **deprecated for removal** (JEP 471).
- Từ **JDK 24**: gọi chúng ở runtime có cảnh báo (JEP 498). Mặc định `--sun-misc-unsafe-memory-access=warn`.
- Khi cần truy vị trí gọi, dùng `--sun-misc-unsafe-memory-access=debug` **trong test**; khi mô phỏng hạn chế tương lai, dùng `=deny` với integration tests.
- API thay thế: `VarHandle` cho variable access/CAS, FFM `MemorySegment`/`Arena` cho off-heap memory.
- **`jdeprscan` không thay thế `jdeps`** khi theo dõi những API **không thuộc Java SE** như `sun.misc.Unsafe`.

~~~bash
# Những lệnh dưới đây chỉ nên chạy với workload kiểm thử phù hợp:
java --sun-misc-unsafe-memory-access=debug -jar target/app.jar
java --sun-misc-unsafe-memory-access=deny -jar target/app.jar
~~~

Không dùng `=allow` làm giải pháp lâu dài: nó chỉ che warning, không làm API trở thành supported.

### 9.2. Security Manager — JEP 486

Trên JDK 24:

- `System.getSecurityManager()` luôn trả `null`.
- `System.setSecurityManager(...)` luôn ném `UnsupportedOperationException`.
- `-Djava.security.manager=allow`/`default`/custom manager dẫn tới **JVM startup failure**.
- Java `.policy` file cũ không còn tạo sandbox hay cưỡng chế permission.

Vì thế, nếu `jdeprscan` báo những APIs này, phải **thay mô hình bảo mật**, không chỉ tắt cảnh báo: tách code không tin cậy sang process/container/VM với quyền OS khác nhau, đồng thời áp dụng authorization nghiệp vụ.

### 9.3. Native access warnings — JEP 472

JDK 24 có thêm cảnh báo về một số thao tác JNI/FFM restricted nhằm chuẩn bị cho mô hình integrity by default. Đây là **một nguồn thay đổi runtime riêng**: `--enable-native-access` phục vụ cấp quyền native theo chính sách, không phải cờ sửa `sun.misc.Unsafe`; `--sun-misc-unsafe-memory-access=allow` cũng không thể sửa mọi JNI warnings.

## 10. Kiểm kê theo artifact và chủ sở hữu

Một bảng quản lý finding có thể có:

| Field | Nội dung |
| --- | --- |
| Target JDK | Java version, vendor, update build, OS/architecture |
| Artifact | `app.jar` hoặc tên/tham chiếu version JAR cụ thể |
| Dependency origin | Direct, transitive, shaded, agent, plugin |
| Class/caller | Class dùng API được báo |
| Referenced API | Tên package/class/method và descriptor |
| Tool | `jdeps` hay `jdeprscan`, flags, scan date |
| Severity | Internal, deprecated, for-removal, startup failure |
| Runtime reachability | Startup, request hot path, optional, chưa biết |
| Owner | Team/source/maintainer liên quan |
| Replacement | Nâng library, `VarHandle`/FFM, supported API, OS policy |
| Evidence | Output scanner, runtime warnings/test results |
| Remediation | Ticket, bản sửa, deadline, owner và trạng thái kiểm thử |

Ví dụ:

~~~text
F-001  transport-old.jar -> sun.misc.Unsafe
  Owner: transport framework maintainer
  Plan: upgrade lên release hỗ trợ VarHandle/FFM
  Check: integration test với unsafe mode=deny

F-002  app.jar -> System.getSecurityManager()
  Owner: application security team
  Plan: bỏ in-JVM policy assumption
  Check: startup JDK24+ và negative authorization tests
~~~

**Không xóa bừa một dependency** chỉ vì scanner thấy một reference ở code path không còn dùng. Trước hết xác định bản thư viện, reachability, chính sách bảo mật và sự tồn tại của version mới được duy trì. Nhưng cũng **không** giữ nguyên một JAR lỗi thời chỉ vì JVM hiện tại chưa crash.

## 11. Vì sao scanner sạch vẫn có thể không an toàn?

Một số đường dẫn không được static scan quan sát đầy đủ:

1. **Reflection:** `Class.forName("jdk.internal...")` có thể chỉ là chuỗi và được gọi động.
2. **MethodHandles/dynamic proxies:** target class/method được resolve khi chạy.
3. **Runtime-generated bytecode:** code chỉ tồn tại sau bước tạo lớp động.
4. **JNI/native libraries:** scanner Java không phân tích binary native và quyền của chúng.
5. **Java agents:** chạy trong tool/test/production JVM nhưng không nằm trong `app.jar`.
6. **Optional services/plugins:** chỉ được tải khi kích hoạt một tính năng.
7. **Nested/shaded JARs:** scanner có thể không tìm đúng class origin.
8. **API bị xóa:** danh sách deprecation không thay thế kiểm tra actual linkage.
9. **Thay đổi hành vi:** định dạng locale, timezone, GC, mã hóa, security policy không được chứng minh bằng static references.

**Runtime test vẫn bắt buộc**: chạy đúng JVM image/flags và workload đại diện, xem warnings, startup errors, authentication/authorization, class loading và performance.

## 12. Lựa chọn giải pháp thay thế API được hỗ trợ

| Phụ thuộc cũ | Hướng nên dùng hiện nay | Lưu ý |
| --- | --- | --- |
| `Unsafe` CAS/field offsets | `VarHandle`, `java.util.concurrent.atomic` | Memory ordering và nguyên tử phải tương đương |
| `Unsafe.allocateMemory/freeMemory` | FFM `Arena`, `MemorySegment` | Lifetime, bounds, alignment, thread safety |
| `sun.misc.BASE64Encoder` | `java.util.Base64` | Chọn đúng URL/MIME/basic variant |
| `System.getSecurityManager()` và Java permissions | App authZ + OS/process/container isolation | Security Manager không thể khôi phục |
| Reflection tới `jdk.internal.*` | Public Java SE API hoặc library update | `--add-opens` chỉ là workaround tạm |
| Deprecated wrapper constructors | Primitives hoặc `valueOf` theo semantics | Kiểm tra boxing, null/identity |
| Restricted JNI/FFM operations | Quyền native chính xác và API đúng chuẩn | Không cấp broad permission tùy tiện |

**\`--add-exports\` không biến JDK internal API thành public API được hỗ trợ.** **\`--add-opens\` không làm một API bị xóa xuất hiện trở lại.** Nếu cần workaround ngắn hạn để chưa ngắt dịch vụ, phải có owner, deadline, kiểm thử và điều kiện gỡ; đừng dùng làm đề xuất kiến trúc mới.

## 13. CI/CD: biến findings thành release gate

~~~text
         Build artifact + dependency locks
                       │
                 Xác định JDK target
                       │
          Tập hợp tất cả runtime JARs
                       │
          ┌────────────┴──────────────┐
          │                           │
 jdeps --jdk-internals       jdeprscan --for-removal
          │                           │
          └────────────┬──────────────┘
                       │
             Normalize findings
                       │
       Map artifact → owner → policy
                       │
       Chặn findings mới / xử lý debt cũ
                       │
          Compile + startup + integration
                       │
           Benchmark + canary + rollout
~~~

**Đề xuất tiêu chí PASS:**

1. Scanner dùng đúng JDK và đúng artifact set.
2. Classpath/module path được giải quyết đủ; không có `cannot find class` chưa xử lý.
3. Không có **internal API reference mới** ngoài danh sách ngoại lệ có owner rõ.
4. Không có **for-removal finding mới**, hoặc phải có quyết định chấp nhận rủi ro có thời hạn.
5. Những findings cũ có kế hoạch nâng library và kiểm thử thực tế.
6. JVM mục tiêu **khởi động thành công** với startup flags đã được dọn.
7. Chạy security negative tests, integration tests và ít nhất các optional code paths quan trọng.
8. Kiểm tra native/Unsafe warnings và hành vi fallback, không chỉ exit status.
9. Không có regression nghiêm trọng về latency, memory, CPU, GC.
10. Artifact của CI ghi đúng version, vendor, commands, findings và thay đổi so baseline.

**Đừng coi exit code 0 của `jdeprscan` nghĩa là không có deprecated API.** Scanner có thể chạy thành công **và in findings**; quy tắc CI phải dựa vào **nội dung report** và tách lỗi scanner khỏi code violations.

### 13.1. Chạy scanner ở những JDK nào?

- Với **bài học Java 24**: dùng `jdeps`/`jdeprscan` JDK 24 làm baseline.
- Với **JDK đích mới hơn**, ví dụ 25/27: dùng scanner của JDK đó; `jdeprscan --release <target>` phát hiện Java SE deprecated APIs đã được đánh dấu tại release mới.
- Nếu hỗ trợ nhiều runtime, lập matrix theo từng **JDK + vendor/update**; dùng runtime thật cho tests.
- `javac --release 21` hay `--release 24` kiểm soát public APIs/class file target; **không làm các runtime warnings và removed flags biến mất**.

## 14. Tránh nhầm JVM của build tool với JVM ứng dụng

Một log có thể đến từ:

~~~text
Terminal
  ├── Maven/Gradle JVM
  │     └── bundled tool dependencies
  ├── Test fork JVM
  │     └── application + test libraries
  └── Production application JVM
        └── deployment runtime dependencies
~~~

Ví dụ từ **Apache Maven MNG-8399**, Maven **3.9.9** có thể phát cảnh báo `sun.misc.Unsafe::objectFieldOffset` từ Guava nằm trong **`maven/lib`** khi chạy với JDK 24; Maven đã xử lý trong **3.9.10**.

- Cảnh báo khi khởi động **Maven** không tự chứng minh app có cùng lỗi.
- Quét **`app.jar`** không bao gồm các JAR nằm trong **Maven distribution** nếu chúng không được đưa vào scan.
- Cần nâng **Maven/tool distribution** đúng origin, chứ không sửa vô căn cứ version Guava trong `pom.xml`.
- Ngược lại, nâng Maven **không** đảm bảo production dependency đã hết dùng Unsafe.

Với JEP 498, mặc định runtime chỉ cảnh báo **một lần trên một JVM process**. Để biết nhiều call sites, dùng `--sun-misc-unsafe-memory-access=debug` trong kiểm thử, không lấy một warning làm inventory đầy đủ.

## 15. Những lỗi công cụ thường gặp

| Lỗi | Hậu quả | Sửa thế nào |
| --- | --- | --- |
| Dùng JDK 21 scanner trên class file mới hơn | Không đọc được class version hoặc thiếu dữ liệu | Dùng scanner JDK phù hợp hoặc mới hơn |
| Quét chỉ `app.jar`, quên dependencies | Bỏ sót internal API trong thư viện | Quét runtime libs/agent/plugin riêng |
| Nhầm `jdeps --multi-release` và `jdeprscan --release` | Sai mô hình audit | Ghi rõ hai mục đích khác nhau |
| `jdeprscan --class-path` thiếu JAR | Báo `cannot find class` | Hoàn thiện runtime classpath |
| Gắn `--ignore-missing-deps` vào `jdeprscan` | Option không có | Đọc `--help` của tool, sửa resolution |
| `jdeps --jdk-internals -s` | Các flags xung đột | Bỏ `-s`, xem class-level dependencies |
| `jdeps --jdk-internals -p ...` hoặc `-e` | Flags không tương thích | Dùng lệnh phân tích riêng |
| `jdeprscan --list app.jar` | `--list` không quét đầu vào | Dùng `--list` không JAR, hoặc `jdeprscan app.jar` |
| Scan sạch nhưng runtime dùng reflection | Static analyzer bỏ sót | Runtime tests và dependency audit |
| `jdeprscan` không nhắc Unsafe | Không phải Java SE API | `jdeps` và JEP 498 runtime tracing |
| `SecurityManager` vẫn nằm trong JDK nên chắc còn sandbox | JEP 486 đã vô hiệu | Phân tách OS/tenant/process |
| Dùng `--add-opens` hoặc tắt warning là “fix” | Che dấu rủi ro, không bền vững | Nâng library hoặc thay implementation |
| Cho CI dump toàn bộ env khi debug | Có thể lộ token | Chỉ lưu thông tin JDK/artifact/findings |

## 16. Thực hành và câu hỏi tự kiểm tra

**Bài 1 — phân biệt:** Giải thích vì sao `sun.misc.Unsafe` thuộc finding của `jdeps` nhưng `System.getSecurityManager()` thuộc finding của `jdeprscan`.

**Bài 2 — fixture:** Biên dịch `MigrationScanFixture.java` với `-Xlint:removal`, chạy cả hai scanner, giải thích vì sao field không dùng lúc runtime vẫn có finding.

**Bài 3 — transitive:** Ứng dụng có 12 JAR, `jdeps app.jar` sạch nhưng runtime log báo Unsafe từ codec. Cần quét artifacts nào để tìm đúng owner?

**Bài 4 — multi-release:** So sánh `jdeps --multi-release 17` và `--multi-release 24` trên một MR-JAR; `jdeprscan --release 24` có mục đích gì khác?

**Bài 5 — deprecation mức độ:** Phân biệt `jdeprscan --release 24` và `--for-removal --release 24`. Thế nào là một báo cáo “đã kiểm tra hết” so với báo cáo chỉ các APIs for removal?

**Bài 6 — missing deps:** `jdeprscan` báo `cannot find class com.vendor.Provider`. Có được đánh dấu PASS không? Cần sửa classpath thế nào?

**Bài 7 — process:** Cảnh báo xuất từ `maven/lib/guava`, nhưng không xuất trong production runtime. Chủ sở hữu nào cần nâng? Vì sao nâng `pom.xml` chưa đủ?

**Bài 8 — Security Manager:** Một JAR còn dùng `System.getSecurityManager()` nhưng JVM chạy JDK 24 báo startup failure do flag. Vì sao chỉ sửa Java source chưa đủ?

**Bài 9 — runtime warnings:** Thiết kế kiểm thử sử dụng `--sun-misc-unsafe-memory-access=debug` và `deny` trên JDK 24+, phân biệt warnings với ngoại lệ do code paths đã chạy.

**Bài 10 — CI:** Thiết kế baseline cho new internal API usages, new for-removal references, missing classes, exceptions có deadline, startup và performance tests.

**Bài 11 — nâng lên JDK mới:** Khi một ứng dụng compile theo Java 21 nhưng triển khai trên JDK 27, nên chạy `jdeps --multi-release` và `jdeprscan --release` theo target nào? Vì sao test trên JVM 27 vẫn bắt buộc?

## 17. Nguồn tham khảo chính thức còn áp dụng

1. [Oracle JDK 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html): kế hoạch nâng ứng dụng, `jdeps -jdkinternals`, cập nhật third-party libraries và kiểm tra runtime.
2. [Oracle JDK 24 — The jdeps Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--jdk-internals`, `--multi-release`, `--recursive`, `--module-path` và các flags xung đột.
3. [Oracle JDK 24 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html): Java SE API deprecations, `--for-removal`, `--release`, `--list`, xử lý `cannot find class`.
4. [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): quy trình quét/nâng cấp vẫn còn giá trị ở bản JDK mới.
5. [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): deprecations, JDK internals, Security Manager và native warnings.
6. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): các thay đổi đặc biệt JEP 472, 486, 490 và 498.
7. [OpenJDK JEP 471 — Deprecate Unsafe Memory-Access Methods for Removal](https://openjdk.org/jeps/471): nguồn gốc deprecation JDK 23.
8. [OpenJDK JEP 498 — Warn upon Use of sun.misc.Unsafe Memory-Access Methods](https://openjdk.org/jeps/498): runtime warnings từ JDK 24.
9. [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): Java 24 không còn Security Manager sandbox.
10. [OpenJDK JEP 193 — Variable Handles](https://openjdk.org/jeps/193) và [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): APIs chuẩn thay thế các trường hợp dùng Unsafe.
11. [Apache Maven MNG-8399](https://issues.apache.org/jira/browse/MNG-8399): minh họa warning trong build tool JVM, sửa trong Maven 3.9.10.
12. [Oracle JDK 27 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): tra đúng options và release values của scanner theo JDK mới.

**Ghi nhớ:** `jdeps --jdk-internals` xác định class/JAR phụ thuộc **JDK internal API**; `jdeprscan --for-removal` xác định class/JAR tham chiếu **Java SE APIs có nguy cơ bị loại bỏ**. Chỉ có ý nghĩa khi **classpath, runtime libraries, agents, multi-release variants và JDK version** được xác định rõ. Kết quả cần được phân loại theo **owner, severity, replacement và test evidence**. Từ JDK 24, Security Manager đã bị vô hiệu, Unsafe có runtime warnings và JNI/FFM có chính sách native access riêng. **Không lấy báo cáo tĩnh “sạch” thay cho startup, security và integration tests trên JVM thực tế.**
