# Hành vi cảnh báo runtime và nhận diện nơi gọi trong thư viện phụ thuộc

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Cảnh báo sun.misc.Unsafe.
>
> **Mục tiêu:** hiểu JEP 498 cảnh báo thao tác bộ nhớ không được hỗ trợ của `sun.misc.Unsafe` như thế nào từ Java 24; phân biệt `warn`, `debug`, `allow`, `deny`; tìm đúng thư viện/JAR gây cảnh báo dù mã ứng dụng không gọi `Unsafe` trực tiếp; lập kế hoạch nâng cấp an toàn bằng `VarHandle` và Foreign Function & Memory API (FFM).

**Trạng thái áp dụng đến 29/11/2026:** **JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe** được đưa vào **JDK 24**. Từ đó, việc **thực thi** những phương thức truy cập bộ nhớ thuộc diện bị ảnh hưởng sẽ phát cảnh báo ở runtime. Đặc tả `java` của **JDK 24 và JDK 27** đều xác nhận mặc định hiện hành là `--sun-misc-unsafe-memory-access=warn`: cho phép lời gọi nhưng **cảnh báo tối đa một lần trong tiến trình JVM**. Không khẳng định “JDK 26 hoặc 27 đã mặc định `deny`” chỉ vì một lộ trình loại bỏ từng dự kiến điều đó.

**Khuyến nghị hiện hành:** **dùng `debug` khi điều tra; nâng thư viện hoặc thay implementation; chạy `deny` trong CI để kiểm tra khả năng loại bỏ; không giữ `allow` như một giải pháp lâu dài.** Tất cả tùy chọn trên tác động lên **JVM khi chạy**, không phải `javac` và không đòi `--enable-preview`.

## 1. Tại sao `sun.misc.Unsafe` xuất hiện trong log của ứng dụng?

`sun.misc.Unsafe` là API **không được hỗ trợ** đã được nhiều thư viện Java sử dụng để:

- Đọc/ghi trường object và phần tử mảng thông qua offset.
- Thực hiện compare-and-swap (CAS), volatile/ordered memory operations ở mức thấp.
- Cấp phát, đọc, ghi hoặc giải phóng **native/off-heap memory**.
- Tìm vị trí field bằng các lời gọi như `objectFieldOffset(...)`.
- Tối ưu bộ đệm, serialization, concurrent data structures hoặc nội bộ framework.

Những kỹ thuật này từng hữu ích khi Java chưa cung cấp đủ primitive chuẩn. Nhưng chúng khiến thư viện phụ thuộc vào chi tiết triển khai JVM, có rủi ro **memory safety**, khó bảo trì và thiếu bảo đảm qua các bản JDK.

Từ trước JDK 24, Java đã cung cấp các thay thế chuẩn:

| Nhu cầu | API nên xem xét | Mốc chuẩn hóa |
| --- | --- | --- |
| Đọc/ghi field/array theo kiểu, CAS, điều khiển ordering | **`VarHandle`** (`java.lang.invoke`) | JDK 9, JEP 193 |
| Cấp phát/quản lý vùng native memory có lifetime rõ ràng | **`Arena`, `MemorySegment`, `ValueLayout`** | JDK 22, JEP 454 |
| Gọi hàm native có cấu trúc/FFI | **FFM API** và linker phù hợp | JDK 22, JEP 454; một số thao tác native bị giới hạn quyền |
| Bộ đệm byte | **`ByteBuffer`** hoặc FFM khi cần vùng native cụ thể | Tùy yêu cầu xử lý dữ liệu |
| Concurrent counters/references | `AtomicInteger`, `AtomicReference`, `VarHandle` | Các API chuẩn có hợp đồng rõ |

**Không thể tự động thay mọi lời gọi `Unsafe` bằng một API chỉ vì tên nghe tương tự.** Cần đối chiếu *memory ordering*, tính nguyên tử, lifetime, thread confinement, căn lề và ranh giới heap/off-heap. Với thư viện bên thứ ba, **nâng bản đã hỗ trợ JDK mới** thường tốt hơn tự sửa bytecode hoặc giữ một bản fork lỗi thời.

## 2. Dòng thời gian cần phân biệt

| Java version | Thay đổi chính | Hệ quả cho ứng dụng |
| --- | --- | --- |
| **JDK 9** | **JEP 193** giới thiệu `VarHandle` | Có API chuẩn cho variable access/CAS |
| **JDK 22** | **JEP 454** hoàn thiện FFM API | Có mô hình vùng bộ nhớ native và lifetime thay cho nhiều cách dùng Unsafe |
| **JDK 23** | **JEP 471** deprecate for removal các memory-access methods của `sun.misc.Unsafe` | Biên dịch code gọi chúng có thể phát cảnh báo deprecation |
| **JDK 24** | **JEP 498** thêm **runtime warning** | Thư viện đã biên dịch vẫn có thể báo cảnh báo khi thực thi |
| **JDK 25–27** | Tùy chọn `--sun-misc-unsafe-memory-access` tiếp tục có hiệu lực; tài liệu JDK 27 vẫn ghi mặc định `warn` | Dùng `debug/deny` để chuẩn bị, không suy đoán thời điểm đổi mặc định |
| **Tương lai** | Một số phương thức có thể bị từ chối mặc định hoặc bị loại bỏ | Phải **loại phụ thuộc vào API không được hỗ trợ** trước khi nâng JDK |

JEP 498 đặt định hướng **cảnh báo → hạn chế → loại bỏ** cho những lời gọi không được hỗ trợ, nhưng **mốc áp dụng thực tế phải lấy từ release đang dùng**, không lấy một ngày dự kiến trong tài liệu lịch sử rồi coi đó là hiện trạng.

**JDK 24 không xóa toàn bộ `sun.misc.Unsafe` ngay lập tức.** Sự xuất hiện của lớp này trong code hoặc trên classpath cũng **không tự phát cảnh báo runtime**; cảnh báo ở đây gắn với **thực thi phương thức memory-access thuộc phạm vi JEP 498**.

## 3. Phạm vi cảnh báo: phương thức nào, thời điểm nào?

Ví dụ các nhóm thường liên quan:

- `objectFieldOffset(...)` và các thao tác tính offset trường.
- `getInt(...)`, `putInt(...)`, `getObject(...)`, `putObject(...)` với object/offset hoặc raw memory theo overload.
- `compareAndSwapObject(...)`, `compareAndSwapInt(...)` và những phương thức cập nhật nguyên tử thấp.
- `allocateMemory(...)`, `freeMemory(...)` và thao tác truy cập bộ nhớ off-heap.

Danh sách và các overload cụ thể do **JEP 471/498** và JDK implementation xác định; **không phải mọi phương thức** trong `sun.misc.Unsafe` đều có cùng trạng thái deprecation. Khi phân loại một lời gọi, kiểm tra đúng signature và JDK Javadoc thay vì kết luận “mọi Unsafe call đều bị chặn”.

Hai tình huống khác nhau:

```text
Biên dịch thư viện             Khởi động và vận hành ứng dụng
       │                                    │
   javac thấy lời gọi                       │
   API @Deprecated(forRemoval)             │
       │                                    │
   compiler warning                         │
                                            │
                                thực thi một memory-access method
                                            │
                                   JEP 498 runtime warning
```

- **Compile-time warning**: xuất hiện khi bạn biên dịch nguồn tham chiếu đến API bị deprecated.
- **Runtime warning**: xuất hiện khi code đã đóng gói trong một JAR khác **thực sự gọi** phương thức bị ảnh hưởng trên JDK 24+.

Vì vậy **build thành công hoặc project không import `Unsafe` trực tiếp không chứng minh an toàn**. Ví dụ một thư viện JSON/concurrency/networking có thể chứa mã `Unsafe`, được gọi gián tiếp qua nhiều lớp.

## 4. Bốn giá trị `--sun-misc-unsafe-memory-access`

Đặt tùy chọn **trước** `-jar`, tên main class hay `--module`:

```bash
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

| Giá trị | Cảnh báo | Có cho phép gọi memory-access methods không? | Mục đích |
| --- | --- | --- | --- |
| **`warn`** | **Tối đa một cảnh báo cho một process** khi có lần sử dụng đầu tiên | **Có** | Mặc định trên JDK 24–27 theo manual hiện hành |
| **`debug`** | Một dòng cảnh báo **và stack trace cho mỗi lần gọi** | **Có** | Tìm nhiều call sites và dependency gián tiếp |
| **`allow`** | Không xuất cảnh báo này | **Có** | Giảm nhiễu tạm thời khi đã đánh giá rủi ro |
| **`deny`** | Từ chối bằng `UnsupportedOperationException` tại mỗi lời gọi bị cấm | **Không** | **Kiểm thử trước tương lai bị hạn chế**; phát hiện đường chức năng sẽ hỏng |

**Cực kỳ quan trọng:** `debug` có thể sinh **rất nhiều stack traces** ở ứng dụng tải cao; không bật tràn lan trên production traffic. `deny` có thể làm thư viện khởi tạo thất bại hoặc một code path ít dùng bắt đầu lỗi. Chạy ở môi trường kiểm thử/CI với bộ test đủ rộng trước khi cân nhắc thay đổi policy.

### 4.1. Thử từng mode một cách có kiểm soát

```bash
# 1. Quan sát lần gọi đầu tiên (mặc định hiện hành).
java --sun-misc-unsafe-memory-access=warn -jar app.jar

# 2. Tìm call stack cho mọi lần sử dụng trong tập test nhỏ.
java --sun-misc-unsafe-memory-access=debug -jar app.jar

# 3. Kiểm thử giả lập việc API bị chặn trong tương lai.
java --sun-misc-unsafe-memory-access=deny -jar app.jar

# 4. Chỉ tình thế cần giữ hệ thống chạy trong lúc chờ bản sửa.
java --sun-misc-unsafe-memory-access=allow -jar app.jar
```

Không có mode nào làm `Unsafe` trở thành **API được bảo đảm lâu dài**. `allow` chỉ **tắt cảnh báo**; một JDK tương lai loại bỏ hẳn method sẽ không thể được “khôi phục” bằng `allow`.

### 4.2. `deny` khác “JVM luôn crash ngay khi startup”

Khi một lời gọi memory-access bị chặn, **`UnsupportedOperationException` phát sinh tại lời gọi đó**. Nếu code không bắt được, exception có thể đi ra tới startup thread hoặc request handler; một số framework có thể **bắt exception và tự fallback** sang implementation khác.

Vì vậy:

- `deny` + application startup **thành công** chỉ chứng minh **những đường đã chạy** không gây lỗi không xử lý được.
- `deny` + một request/test nào đó **thất bại** giúp xác định đường phụ thuộc.
- Test cần kiểm tra cả **kết quả chức năng**, logs, latency và hiệu năng của fallback, không chỉ exit code.

## 5. Cảnh báo runtime trông như thế nào?

Ví dụ dạng log thực tế từ một thư viện đồng bộ hóa dùng Guava; **tên và đường dẫn chỉ để minh họa**, không được dùng làm kết luận rằng Guava của mọi phiên bản đều có vấn đề:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by
         com.example.concurrent.LegacyAtomicHelper
         (file:/opt/app/lib/legacy-concurrency.jar)
WARNING: Please consider reporting this to the maintainers of class
         com.example.concurrent.LegacyAtomicHelper
WARNING: sun.misc.Unsafe::objectFieldOffset will be removed in a future release
```

Thông tin có ích:

| Phần cảnh báo | Suy ra điều gì? | Chưa suy ra điều gì? |
| --- | --- | --- |
| `sun.misc.Unsafe::objectFieldOffset` | **Phương thức Unsafe thực sự bị gọi** | Không nhất thiết mọi request đang dùng phương thức này |
| `called by com.example...` | Class trực tiếp gọi Unsafe | Không nhất thiết class này là application code |
| `file:/.../legacy-concurrency.jar` | Vị trí class ở runtime, giúp tìm artifact JAR | Không tự xác định version Maven chính xác nếu JAR đã bị shaded/renamed |
| Dòng khuyến nghị báo maintainer | Cần nâng/migrate thư viện | Không có nghĩa JVM đã ngừng hỗ trợ ứng dụng ngay |
| `will be removed in a future release` | Rủi ro compatibility rõ ràng | Không nêu **ngày** hay **JDK mặc định deny** ở hiện tại |

**JDK sẽ cảnh báo khi code được thực thi, không phải khi JAR chỉ nằm trong thư mục `lib`.** Một số call sites chỉ xuất hiện khi traffic đi vào đường TLS, buffer cleanup, codec, cache hoặc serialization nhất định.

### 5.1. Cảnh báo một lần có thể che các nơi gọi khác

Mặc định `warn` chỉ xuất **tối đa một thông báo**. Nếu thư viện A chạm `Unsafe` lúc khởi động, thư viện B gọi `Unsafe` về sau có thể **không tạo thêm cảnh báo** trong cùng process.

```text
Startup:
    library A -> Unsafe.objectFieldOffset  → warning (lần đầu)
    library C -> Unsafe.getInt              → không có warning mới

Sau vài phút:
    library B -> Unsafe.allocateMemory      → không có warning mới

Kết luận sai: "Chỉ library A dùng Unsafe".
```

Muốn tìm nhiều đường, chạy lại với **`debug`** và kích hoạt các workload đại diện. Một log chỉ có một dòng **không phải inventory đầy đủ**.

## 6. Truy nguồn người gọi trong thư viện phụ thuộc bằng `debug`

### Bước 1 — Xác nhận JVM đang chạy thực tế

```bash
java --version
java --sun-misc-unsafe-memory-access=warn -version
```

Chạy trong **container/JVM runtime thực tế**, không chỉ môi trường build. Nếu một service dùng launcher riêng, phải đặt flag vào JVM **được launcher thực sự tạo**; đặt cờ ở terminal khác không có tác dụng.

### Bước 2 — Thu stack traces trong môi trường test

```bash
# Linux/macOS: ghi stderr riêng; không chạy trên traffic nhạy cảm.
java --sun-misc-unsafe-memory-access=debug -jar app.jar 2> unsafe-debug.log
```

Trên PowerShell:

```powershell
java --sun-misc-unsafe-memory-access=debug -jar app.jar 2> unsafe-debug.log
```

Trong bài thực hành, thay `app.jar` bằng chính artifact của ứng dụng và kích hoạt các đường chức năng cần khảo sát. Tệp log là **artifact điều tra cục bộ**, phải quản lý quyền truy cập và xóa theo chính sách bảo mật vì stack traces có thể tiết lộ tên class, đường dẫn nội bộ và topology ứng dụng.

### Bước 3 — Đọc stack trace theo hướng từ bên trong ra ngoài

```text
WARNING: sun.misc.Unsafe::getLong called by
         com.vendor.buffer.NativeMemoryAccessor
         (file:/srv/app/lib/buffer-utils-2.7.jar)
    at com.vendor.buffer.NativeMemoryAccessor.read(...)
    at com.vendor.buffer.BufferDecoder.decode(...)
    at com.example.payment.PaymentHandler.process(...)
    at ...
```

Trong ví dụ:

1. **Unsafe method:** `getLong` — thao tác cần thay.
2. **Caller trực tiếp:** `NativeMemoryAccessor` — class thực thi API không được hỗ trợ.
3. **Artifact:** `buffer-utils-2.7.jar` — ứng viên cần nâng cấp.
4. **Điểm ứng dụng đi vào:** `PaymentHandler.process` — code path cần đưa vào regression tests.

Khi class bị **shaded**, repackaged hoặc nhúng vào **fat JAR**, package có thể đã bị đổi, location chỉ trỏ tới `app.jar`. Khi đó cần xem dependency lockfile, build metadata, source của thư viện hoặc bản đồ artifact mà đội ngũ sở hữu để tìm origin. **Không** đoán tên dependency chỉ từ một class name gần giống.

### Bước 4 — Điều tra dependency chain

Ví dụ Maven, trong project có `pom.xml`:

```bash
mvn dependency:tree
```

Ví dụ Gradle, trong project có cấu hình Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Đây là **lệnh tham khảo cho người học**, không phải hướng dẫn bắt buộc chạy trên production. Với Gradle trên Windows có thể dùng `gradlew.bat`. Nếu một dependency transitive kéo bản thư viện cũ:

```text
service
  └── framework A
        └── transport B
              └── unsafe-helper C  ← class trực tiếp gọi Unsafe
```

Nên cập nhật **tầng quản lý version đúng nơi**: dependency management/BOM của framework hoặc module sở hữu dependency, tránh thêm một version override có thể gây xung đột ABI.

## 7. `jdeps --jdk-internals`: quét tĩnh để bổ sung runtime logs

`jdeps` có thể tìm những **static references** từ class files tới JDK internal APIs:

```bash
# Dùng jdeps của JDK phù hợp, ví dụ JDK 24.
jdeps --jdk-internals --recursive --multi-release 24 \
      --class-path "lib/*" app.jar
```

Có thể quét từng dependency JAR nếu chúng được đóng gói riêng:

```bash
for jar in lib/*.jar; do
  echo "=== $jar ==="
  jdeps --jdk-internals --multi-release 24 "$jar"
done
```

`--multi-release 24` giúp phân tích các phiên bản class tương ứng của **multi-release JAR**. Nếu artifact dùng classpath/module path phức tạp, cấu hình đúng dependency để jdeps tìm được các class cần thiết.

**Ưu và nhược điểm của quét tĩnh:**

- Có thể phát hiện dependency **tham chiếu `sun.misc.Unsafe`** dù code path chưa chạy.
- Có thể dùng để **rà JAR dự định đưa vào sản phẩm** trước deploy.
- **Không** chứng minh một method nguy hiểm **thực sự được gọi** ở runtime.
- Có thể **bỏ sót reflection, MethodHandles, bytecode generation, native bridge hoặc thư viện được tải động**.
- `jdeps --jdk-internals` tìm internal API references nói chung; **không tự phân loại** mỗi reference có thuộc danh sách memory-access của JEP 498 không.

Một inventory đáng tin nên kết hợp **static scanning + runtime debug + dependency graph + test workload**, không dựa vào một lệnh duy nhất.

### 7.1. Lỗi thường gặp khi chỉ quét `app.jar`

Một Spring Boot/fat JAR có thể chứa **nested JARs** bên trong. `jdeps` không nhất thiết tự mở và phân tích mọi JAR lồng nhau như classpath thực tế của framework. Muốn có kết quả đầy đủ, hãy quét **các dependency JAR riêng** từ build artifacts hoặc runtime classpath có cấu trúc phù hợp.

Không lấy `jdeps` “không có output” làm bảo đảm ứng dụng không dùng `Unsafe`. Quét tĩnh không quan sát các lớp/đoạn code sinh ra hoặc tải sau khi JVM chạy.

## 8. Ví dụ dependency thực tế và cách diễn giải đúng

### 8.1. Maven và Guava: warning không nằm trong mã ứng dụng

Trong issue **Apache Maven MNG-8399**, Maven **3.9.9** chạy với JDK 24 phát cảnh báo về:

```text
sun.misc.Unsafe::objectFieldOffset
com.google.common.util.concurrent.AbstractFuture$UnsafeAtomicHelper
.../maven/lib/guava-33.2.1-jre.jar
```

Maven ghi nhận sửa trong **3.9.10**. Trường hợp này dạy ba điều:

1. Cảnh báo có thể đến từ **build tool itself**, trước cả khi application JAR được chạy.
2. Đường dẫn `maven/lib/...` cho biết đây là **dependency của Maven runtime**, không nhất thiết là Guava trong app.
3. Cần nâng **Maven/tool distribution tương ứng**, không sửa `pom.xml` để đổi Guava của một ứng dụng không liên quan.

Nếu ứng dụng Maven build hiện đại vẫn có cảnh báo, đọc **tên class/JAR hiện tại** và bản Maven thực tế. Ví dụ lịch sử trên không chứng minh Maven hoặc Guava ở mọi phiên bản mới vẫn dùng Unsafe.

### 8.2. Netty: tình trạng khác theo major/minor

Theo tài liệu Netty được cập nhật năm 2026:

- **Netty 4.1** có trường hợp còn dùng `sun.misc.Unsafe` để truy cập/giải phóng native/off-heap memory; đội ngũ Netty có tài liệu flag tương thích cho nhánh này.
- **Netty 4.2** đã bổ sung các đường sử dụng **`MemorySegment`/FFM**. Trên Java 25+ với cấu hình phù hợp, tài liệu Netty hướng dẫn dùng **native access** để tránh `Unsafe` mặc định.
- Việc chuyển implementation có thể làm thay đổi hiệu năng và cách giải phóng direct buffers; cần xem **đúng bản Netty**, JDK và transport đã chọn.

Ví dụ hướng dẫn **của Netty 4.2 trên Java 25+**, khi app chạy với classpath/unnamed module:

```bash
java --enable-native-access=ALL-UNNAMED -jar app.jar
```

Nếu Netty nằm ở module path, tài liệu Netty gợi ý cấp quyền cho module `io.netty.common` thay vì `ALL-UNNAMED`.

**Hai cờ hoàn toàn khác nhau:**

- `--sun-misc-unsafe-memory-access=...` điều khiển việc dùng **nhóm memory-access methods không được hỗ trợ của `sun.misc.Unsafe`**.
- `--enable-native-access=...` cấp quyền cho **các restricted native operations** trong JNI/FFM theo hợp đồng tương ứng.

**Không dùng `--enable-native-access` để “tắt” cảnh báo Unsafe.** Nếu đổi từ `Unsafe` sang FFM, chính các restricted operations có thể đòi native-access permissions, nhưng đó là **một quyết định/đánh giá bảo mật riêng**. Việc cấp quyền không phải hành động vô hại và nên giới hạn đúng module cần thiết.

### 8.3. Không gộp mọi cảnh báo Java 24 thành một lỗi

JDK 24 cũng có **cảnh báo về sử dụng JNI/FFM native access** theo JEP 472; Java sau này còn tăng cường các cảnh báo khác. Nếu log ghi:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe ...
```

đó là **JEP 498**. Nếu log liên quan `--enable-native-access`, native library loading hoặc `System.loadLibrary`, cần theo **cơ chế JEP 472/FFM**. Đừng đặt một cờ ngẫu nhiên để “tắt toàn bộ cảnh báo”.

## 9. Cách thay `Unsafe` bằng `VarHandle` cho thao tác heap

Giả sử thư viện cũ dùng **field offset và CAS** để cập nhật một biến trong object. Với Java hiện hành, `VarHandle` làm việc theo **tên trường và kiểu**, có hợp đồng về ordering và atomicity.

Ví dụ **hoàn chỉnh**, dùng được từ JDK 9+ và không tạo cảnh báo JEP 498:

**Tệp:** `VarHandleCounterDemo.java`

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleCounterDemo {
    private volatile int count;

    private static final VarHandle COUNT;

    static {
        try {
            COUNT = MethodHandles.lookup().findVarHandle(
                    VarHandleCounterDemo.class, "count", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public boolean compareAndSetCount(int expected, int newValue) {
        return COUNT.compareAndSet(this, expected, newValue);
    }

    public int getCount() {
        return (int) COUNT.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new VarHandleCounterDemo();
        System.out.println(counter.compareAndSetCount(0, 5)); // true
        System.out.println(counter.compareAndSetCount(0, 9)); // false
        System.out.println(counter.getCount());              // 5
    }
}
```

Chạy bằng JDK 24 hoặc một JDK mới hơn:

```bash
javac --release 24 VarHandleCounterDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleCounterDemo
```

Vì ví dụ **không dùng `Unsafe`**, `deny` không chặn những thao tác này. Đây là thử nghiệm khẳng định **một thay thế chuẩn có thể hoạt động khi các Unsafe memory-access bị chặn**, chứ không phải chứng minh toàn bộ project không dùng `Unsafe`.

**Vấn đề cần chú ý khi migration:**

- `VarHandle.compareAndSet` có **volatile**-style ordering; lựa chọn `get`, `getOpaque`, `getAcquire`, `getVolatile`, `setRelease`... phải theo **mô hình bộ nhớ** cần thiết.
- `VarHandle` có signature polymorphism và kiểm tra coordinate types/field type khi gọi; không dùng raw offset hoặc type-unsafe cast để “tái tạo Unsafe”.
- Với private fields ở **module khác**, lookup phải tôn trọng access checks và `module opens` phù hợp; giải pháp tốt nhất là thư viện chủ sở hữu cung cấp API ổn định, thay vì lạm dụng `--add-opens`.
- Có thể dùng `AtomicInteger` hoặc các lớp `java.util.concurrent.atomic` khi không cần tự tạo `VarHandle`.
- Chuyển CAS phải kiểm tra semantics **so sánh/nhận dạng**, ordering, invariants và retry logic, không thay tên hàm một cách cơ học.

## 10. Cách thay `Unsafe.allocateMemory/getLong/freeMemory` bằng FFM

Nếu thư viện dùng **native/off-heap memory**, `java.lang.foreign` cung cấp khả năng truy cập có bounds, alignment và lifetime rõ ràng. FFM API là **chuẩn từ JDK 22**, vì vậy ví dụ chạy JDK 24 **không cần preview**.

**Tệp:** `ForeignMemoryDemo.java`

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ForeignMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory = arena.allocate(ValueLayout.JAVA_LONG);
            memory.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = memory.get(ValueLayout.JAVA_LONG, 0);
            System.out.println(value); // 42
        } // Arena đóng: vùng native memory không còn được phép truy cập.
    }
}
```

Chạy:

```bash
javac --release 24 ForeignMemoryDemo.java
java --sun-misc-unsafe-memory-access=deny ForeignMemoryDemo
```

**Giá trị so với Unsafe:**

| Với Unsafe thường tự chịu trách nhiệm | FFM làm rõ qua API |
| --- | --- |
| Tính toán address/offset thủ công | `MemorySegment`, `ValueLayout`, index/offset có hợp đồng |
| Đọc/ghi vượt vùng cấp phát | Kiểm tra bounds theo `MemorySegment` |
| Quên giải phóng native allocation | `Arena` hỗ trợ lifetime rõ, `try-with-resources` |
| Dùng vùng nhớ sau khi free | Arena close làm segment trở nên không còn hợp lệ |
| Không rõ thread nào được phép dùng vùng nhớ | `Arena.ofConfined()` gắn với thread tạo; `Arena.ofShared()` cho mô hình nhiều thread |
| Không rõ alignment/representation | `ValueLayout` mô tả kiểu và alignment |

**Không suy rằng mọi lời gọi FFM đều tự động an toàn hoặc không cần quyền:** các thao tác **restricted** như một số native linker calls hoặc tạo segment từ địa chỉ tùy ý có thể cần `--enable-native-access`. Ví dụ allocate/read/write segment do `Arena` quản lý ở trên **không cần bật toàn bộ native access** chỉ để chạy.

### 10.1. Không sao chép nguyên semantics Unsafe sang FFM

Khi chuyển, cần rà:

- **Thread confinement:** `Arena.ofConfined()` không dùng để truy cập đồng thời tùy ý từ nhiều thread.
- **Byte order:** dữ liệu nhị phân giao tiếp qua mạng/file cần endian theo protocol; dùng layout phù hợp.
- **Alignment:** không đọc `JAVA_LONG` từ địa chỉ không thỏa alignment mà không có chủ ý.
- **Lifetime:** không giữ `MemorySegment` ra ngoài scope để dùng sau khi arena đóng.
- **Concurrency:** điều phối truy cập shared segments; đừng suy FFM tạo khóa đồng bộ tự động.
- **Native library integration:** FFM linker/calling conventions, permissions, hệ điều hành/ABI và latency khác với raw `Unsafe`.

## 11. Lộ trình khắc phục khi log chỉ ra thư viện phụ thuộc

Một trình tự hợp lý:

1. **Ghi nhận JDK và workload.** Chụp `java --version`, artifact version, provider/OS, flags và code path gây warning.
2. **Bật `debug` trong test** và thu class trực tiếp gọi, method `Unsafe`, JAR location cùng stack trace.
3. **Quét `jdeps --jdk-internals`** để tìm static references chưa chạy trong test; kiểm tra nested/transitive JARs.
4. **Lập inventory**: nhóm theo dependency, phiên bản, method, mức ảnh hưởng tới startup/request, owner/maintainer.
5. **Tìm bản thư viện được hỗ trợ** đã chuyển sang `VarHandle`/FFM hoặc loại bỏ use path; đọc changelog cụ thể.
6. **Nâng cấp trong BOM/dependency management** và kiểm tra không có version conflict hoặc shaded old classes.
7. **Regression test với `warn/debug`**, rồi chạy **`deny`** trên các code paths đại diện để phát hiện thay đổi hành vi.
8. **Benchmark** nếu thư viện thao tác memory/concurrency ở hot path: throughput, allocation, p95/p99 latency, CPU, native memory và GC.
9. **Đóng vòng tồn đọng** bằng PR/changelog/ticket upstream nếu không có bản sửa; đánh dấu deadline dựa vào chính sách hỗ trợ JDK.
10. **Không để `allow` trở thành điều kiện sống còn không được theo dõi** khi deploy JDK mới.

### 11.1. Ma trận ưu tiên xử lý thư viện

| Tình huống | Ưu tiên | Hành động |
| --- | --- | --- |
| Library gọi Unsafe ở startup và `deny` làm fail toàn service | **Rất cao** | Nâng library, thay module, hoặc giữ JDK được hỗ trợ cho đến khi sửa |
| Library chỉ gọi Unsafe trên route rất ít gặp | Cao | Tạo test route để tránh lỗi latent khi JDK thay đổi |
| Library có phiên bản mới dùng `VarHandle` | Cao | Nâng theo compatibility matrix |
| Library đã có FFM backend nhưng cần native access | Cao | Đánh giá permission theo module và benchmark |
| Chỉ có warning từ tool chạy ở **build time** | Trung bình, tách môi trường | Nâng Maven/Gradle/plugin/build tool, không gán nhầm ứng dụng |
| Không thể xác định caller vì fat JAR | Cao | Quét embedded artifacts, xem package relocation và stack |
| Ứng dụng không dùng code path nhưng JAR có static reference | Theo mức rủi ro | Xác minh runtime/deny test; lên kế hoạch loại dependencies |
| Đã tạm bật `allow` để giữ dịch vụ | Cao | Gắn thời hạn và owner, theo dõi upgrade JDK trong release plan |

### 11.2. Vì sao không nên tự sửa thư viện bằng `--add-opens`

`--add-opens` liên quan **reflective access** vào module/package bị đóng. Nó **không làm `sun.misc.Unsafe` memory-access trở thành API chuẩn** và **không tắt cảnh báo JEP 498**. Tương tự:

- `--illegal-access=permit` là tùy chọn lịch sử đã vô hiệu/obsolete từ JDK 17, không phải cách xử lý cảnh báo mới.
- `--enable-native-access=ALL-UNNAMED` dành cho native access theo JEP 472/FFM, không thay thế `--sun-misc-unsafe-memory-access`.
- `--enable-preview` chỉ liên quan preview APIs/language của đúng JDK, không tác động tới JEP 498.
- `--sun-misc-unsafe-memory-access=allow` **che triệu chứng**, không loại sự phụ thuộc vào phương thức có thể bị xóa.

## 12. Tách cảnh báo của tool, thư viện và ứng dụng

Một log chạy `mvn test` có thể có warning từ **ba JVM hoặc code paths khác nhau**:

```text
Terminal
    │
    ├── Maven JVM (tool + bundled Guava/plugins)
    │         └── warning khi Maven khởi động
    │
    ├── Test runner forked JVM (Surefire/Failsafe)
    │         └── warning từ dependency của ứng dụng trong test
    │
    └── App/server JVM (integration test/container)
              └── warning từ networking, logging, serialization, ...
```

`warn` giới hạn **một cảnh báo trong mỗi JVM process**, không phải một cảnh báo cho cả build pipeline. Nếu Maven dùng JVM A và test worker dùng JVM B, kết quả có thể khác nhau. `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS` cũng được đưa vào theo **quy tắc của launcher/VM**; không nên giả định một flag đặt ở Maven JVM đã vào forked test JVM, hoặc ngược lại.

**Phương pháp xác minh**: ghi version Java và effective args cho từng process, chạy smoke test đúng JVM deploy, và đối chiếu JAR location trong cảnh báo.

### 12.1. Phân biệt kiểm thử với thư viện dependency ở production

Khi thấy `Unsafe` warning trong IDE hoặc build tool:

- Kiểm tra **JAR path** trong warning: `/maven/lib/`, `/gradle/`, `/IDE/plugins/`, hay `/app/lib/`?
- Kiểm tra **PID/JVM** tạo stderr log.
- Không sửa dependency của production chỉ vì warning từ Maven distribution.
- Ngược lại, không tuyên bố “đã sửa bằng cách cập nhật Maven” khi **production** vẫn dùng version cũ của thư viện tương tự.

## 13. CI/CD: từ cảnh báo quan sát tới policy bền vững

Một pipeline nâng cấp JDK nên có các phép kiểm tra riêng:

```text
Source + dependency lockfile
          │
          ├── Compile trên target JDK
          │
          ├── Static scan: jdeps --jdk-internals
          │
          ├── Runtime smoke with =warn
          │      └── xác định warning/class/JAR đầu tiên
          │
          ├── Runtime integration with =debug
          │      └── thu nhiều call stacks và workloads
          │
          ├── Runtime regression with =deny
          │      └── tìm code path fail và fallback behavior
          │
          ├── Compatibility & performance tests
          │
          └── Release khi đã có thư viện sửa và exception policy rõ
```

**Tránh build policy chỉ tìm một chuỗi warning rồi coi như tuyệt đối.** `allow` có thể làm mất warning, `warn` bỏ sót các call sites thứ hai, test thiếu workload, và lỗi có thể bị framework bắt để fallback chậm hơn.

Checklist kỹ thuật:

1. JVM target thực sự là JDK nào? `java --version` bên trong container/test runner.
2. Có truyền `--sun-misc-unsafe-memory-access=allow` từ base image hoặc `JAVA_TOOL_OPTIONS` làm mất cảnh báo không?
3. Class/JAR gọi trực tiếp và dependency chain được xác định chưa?
4. Đã kiểm tra **phương thức** bị gọi, không chỉ sự xuất hiện tên `Unsafe`?
5. Có đường code ít gặp (buffer cleanup, exception handler, TLS fallback) chưa được test không?
6. Có kiểm thử `deny` trước khi chuyển JDK mà không chỉ xem exit status không?
7. Có thay thế VarHandle/FFM hoặc thư viện được duy trì, và đo lại hiệu năng chưa?
8. FFM backend nếu cần native access đã được cấp **đúng module** thay vì tất cả không?
9. Có biết bản JDK hiện hành vẫn mặc định `warn`, không hứa cụ thể ngày mặc định chuyển `deny` không?
10. Có lưu test evidence mà **không lưu bí mật**, và có rollback/owner cho dependency chưa sửa không?

## 14. Lỗi chẩn đoán phổ biến

| Nhận định/triệu chứng | Phân tích đúng | Giải pháp |
| --- | --- | --- |
| “Không import Unsafe thì cảnh báo là lỗi của Java.” | Dependency có thể gọi gián tiếp | Đọc caller class và JAR trong warning |
| “Warning chỉ xuất một lần, chắc chỉ có một caller.” | `warn` tối đa một warning/process | Chạy `debug` để truy ra thêm đường |
| “Maven báo Unsafe, vậy code app dùng Unsafe.” | Có thể chỉ là Maven/plugin JVM | Nhìn JAR path và process |
| “Đổi `--add-opens` là hết warning.” | Đây là cơ chế encapsulation, không phải JEP 498 | Nâng thư viện hoặc thay API |
| “Dùng `--enable-native-access` để tắt Unsafe.” | Native access và Unsupported Unsafe là hai cơ chế khác | Chỉ cấp native access nếu FFM/JNI design đòi hỏi |
| “Đổi `--sun-misc-unsafe-memory-access=allow` thì hết rủi ro.” | Chỉ tắt log, lời gọi vẫn tồn tại | Có owner/deadline migration, dùng `deny` trong CI |
| “`deny` luôn làm JVM chết ngay ở startup.” | Exception xảy ra **khi phương thức bị gọi** | Tạo workload test và kiểm tra fallback |
| “JDK 26 đã chắc chắn mặc định deny.” | Manual JDK 27 vẫn ghi `warn` | Xác nhận đúng release/build, không dựa vào lịch dự kiến |
| “`jdeps` không thấy Unsafe = tất cả an toàn.” | Static scan bỏ sót reflection/dynamic code | Kết hợp `debug`, test và dependency audit |
| “Một JAR nằm trong lib là đủ phát warning.” | Runtime warning cần **invocation** của phương thức bị ảnh hưởng | Thử những code paths tương ứng |
| “`sun.misc.Unsafe` giống `jdk.internal.misc.Unsafe`.” | Tên/module, phạm vi API và cơ chế truy cập khác nhau | Tra đúng class, method, JDK docs |
| “Không cần test memory lifetime khi chuyển sang FFM.” | FFM có bounds/lifetime/thread checks khác | Viết integration và concurrency tests |

## 15. Thực hành kiểm thử

**Bài 1 — phân biệt bốn mode.** Trên JDK 24+ có dependency thật dùng `sun.misc.Unsafe`, chạy `warn`, `debug`, `deny`, `allow`. Lập bảng: số dòng cảnh báo, stack traces, exception và hành vi ứng dụng. **Không dùng mode `allow` làm kết quả cuối cùng.**

**Bài 2 — đọc log.** Nhận một log có `sun.misc.Unsafe::objectFieldOffset`, `called by com.vendor.Helper`, JAR path `lib/vendor.jar` và stack tới `com.example.AppService`. Xác định method lỗi, thư viện cần nâng, điểm code ứng dụng kích hoạt và owner sửa.

**Bài 3 — warning đầu tiên.** Giả sử application có thư viện A gọi Unsafe ở startup và thư viện B gọi khi request đến sau 10 phút. Vì sao `warn` không phát hiện B? Thiết kế workload cùng `debug` để ghi lại hai nơi gọi.

**Bài 4 — build tool khác runtime.** Nếu Maven 3.9.9 cảnh báo khi `mvn -version` nhưng app production không in cảnh báo, điều gì có thể xảy ra? Trình bày cách phân biệt Maven-bundled Guava với application dependency.

**Bài 5 — static vs runtime.** Chạy `jdeps --jdk-internals` trên từng dependency JAR, so sánh với stack traces của `debug`. Đưa ví dụ tại sao quét tĩnh bỏ sót reflection và tại sao runtime test bỏ sót code path chưa được kích hoạt.

**Bài 6 — VarHandle.** Chạy `VarHandleCounterDemo` với `--sun-misc-unsafe-memory-access=deny`; kiểm tra CAS thành công/thất bại, giải thích `getVolatile` và ý nghĩa memory ordering.

**Bài 7 — FFM.** Chạy `ForeignMemoryDemo`, thử truy cập `MemorySegment` sau khi `Arena` đóng trong một test riêng. Giải thích vì sao FFM quản lý lifetime khác `Unsafe.allocateMemory/freeMemory`.

**Bài 8 — Netty.** So sánh tài liệu Netty 4.1 và 4.2 cho JDK 25+, xác định đường dùng FFM/native access và giải thích tại sao không thể chỉ bật `--enable-native-access` trên mọi app rồi kết luận đã migrate xong.

**Bài 9 — CI policy.** Viết checklist nâng JDK 24→27 cho một service sử dụng nhiều libraries; chỉ rõ nơi đặt `debug`, `deny`, static scan, dependency tree, smoke tests và performance tests.

## 16. Nguồn chính thức và tài liệu theo phiên bản

1. [OpenJDK JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498): mục tiêu, các mode, cảnh báo và lộ trình loại API không được hỗ trợ.
2. [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): các nhóm method và tình trạng deprecation từ JDK 23.
3. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`, mặc định `warn`.
4. [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): **đến JDK 27 mặc định vẫn `warn`**; không lấy lộ trình dự kiến làm giá trị mặc định hiện tại.
5. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 498, thay thế bằng VarHandle/FFM.
6. [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): kế hoạch loại bỏ Unsafe và phân biệt các loại cảnh báo JDK internals.
7. [Oracle JDK 24 — VarHandle API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) và [JEP 193](https://openjdk.org/jeps/193): variable access, CAS, ordering.
8. [Oracle JDK 24 — Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/package-summary.html) và [JEP 454](https://openjdk.org/jeps/454): `Arena`, `MemorySegment`, lifetime và giới hạn.
9. [Oracle JDK 24 — `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--jdk-internals` và quét dependencies theo multi-release JAR.
10. [Apache Maven MNG-8399](https://issues.apache.org/jira/browse/MNG-8399): ví dụ cảnh báo từ Guava **bên trong Maven 3.9.9**, sửa trong Maven **3.9.10**.
11. [Netty — Java 24 and sun.misc.Unsafe](https://github.com/netty/netty/wiki/Java-24-and-sun.misc.Unsafe): tình trạng theo dòng Netty 4.1/4.2, FFM/native access và tương thích JDK 25+.
12. [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): **cảnh báo JNI/native access là phạm vi khác** JEP 498.

**Ghi nhớ:** JEP 498 làm **lộ ra những lời gọi `sun.misc.Unsafe` memory-access ở runtime** kể cả khi chúng nằm sâu trong JAR phụ thuộc. `warn` chỉ báo tối đa một lần; **`debug` chỉ ra class/JAR và stack trace của các call sites**; `deny` giúp kiểm tra sớm rủi ro loại bỏ; `allow` chỉ che warning tạm thời. Khi điều tra phải tách **JVM của build tool**, **JVM của test runner** và **JVM production**, kết hợp **jdeps + runtime tests**, rồi nâng thư viện hoặc chuyển sang **`VarHandle` / FFM** theo hợp đồng bộ nhớ đúng. Các API thay thế hiện đã chuẩn hóa; không nên xây một giải pháp mới phụ thuộc vào `sun.misc.Unsafe`.
