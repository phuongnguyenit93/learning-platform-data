# Module jdk.incubator.vector và điều kiện CPU hỗ trợ SIMD

> **Chương:** Vector API · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học hướng dẫn xác định trạng thái module Vector API, kiểm tra mức hỗ trợ SIMD của CPU và JDK, chọn `VectorSpecies`, xử lý phần cuối mảng và xác minh hiệu năng. Kiến thức ưu tiên các quy tắc **còn áp dụng trên JDK 27**; Vector API vẫn là **incubator**, không được giới thiệu nhầm là API Java SE chuẩn.

## 1. Vector API trong JDK 24 và trạng thái cuối năm 2026

**JEP 489 — Vector API (Ninth Incubator)** là vòng ươm tạo thứ chín của Vector API, được phát hành cùng **JDK 24**. Đến **JDK 27**, tính năng này vẫn là **JEP 537 — Twelfth Incubator**, không phải preview đã final hoặc API chuẩn. Java 24 là bản non-LTS, không nên chọn làm runtime dài hạn cho dịch vụ sản xuất vào cuối năm 2026.

| JDK | JEP | Trạng thái của Vector API | Cách kích hoạt khi dùng classpath |
| --- | --- | --- | --- |
| **24** | [JEP 489](https://openjdk.org/jeps/489) | **Ninth Incubator** | `--add-modules jdk.incubator.vector` |
| 25 (LTS) | [JEP 508](https://openjdk.org/jeps/508) | Tenth Incubator | `--add-modules jdk.incubator.vector` |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | Eleventh Incubator | `--add-modules jdk.incubator.vector` |
| **27** | [JEP 537](https://openjdk.org/jeps/537) | **Twelfth Incubator** | `--add-modules jdk.incubator.vector` |

[Release notes JDK 24](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) và [release notes JDK 27](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) đều ghi rõ incubator. Javadoc [module ở Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) và [Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html) cũng cảnh báo API có thể bị loại bỏ ở một bản phát hành tương lai.

Vector API tiếp tục ươm tạo trong khi thiết kế chờ các khả năng phù hợp của **Project Valhalla**. Sự tồn tại của module qua nhiều phiên bản không đồng nghĩa hợp đồng API bất biến; khi cập nhật JDK phải đối chiếu Javadoc và biên dịch/kiểm thử lại.

**Incubator và preview dùng hai cơ chế khác nhau:** `--enable-preview` không resolve được `jdk.incubator.vector`. Khi biên dịch/chạy trên **classpath**, cần `--add-modules jdk.incubator.vector`. Với **named module**, khai báo phụ thuộc bằng `requires jdk.incubator.vector;`. Cảnh báo “Using incubator modules” khi kích hoạt module là bình thường. JDK 25 LTS vẫn có thể chứa Vector API incubator, nhưng **LTS không biến module thành một API chuẩn**.

## 2. SIMD là gì, phù hợp với bài toán nào?

**SIMD (Single Instruction, Multiple Data)** cho phép một instruction xử lý nhiều giá trị trong các **lane** của vector. Ví dụ, vector 256 bit chứa **8 số `float` 32 bit**; một phép nhân vector có thể xử lý tám cặp phần tử khi JIT sinh được instruction tương ứng.

```text
Scalar: c[0] = a[0] * b[0]
        c[1] = a[1] * b[1]
        c[2] = a[2] * b[2]
        ...

Vector: [a0, a1, a2, a3, ...] * [b0, b1, b2, b3, ...]
        = [a0*b0, a1*b1, a2*b2, a3*b3, ...]
```

Đây là **song song dữ liệu trên CPU**, không phải:

- **Virtual threads**: tối ưu chi phí chờ của nhiều công việc I/O; không làm vòng tính toán tự thành SIMD.
- **`Stream.parallel()`**: phân chia công việc giữa các worker threads/CPU cores, khác với các lane của một vector instruction.
- **Stream Gatherers (JEP 485)**: tạo phép biến đổi Stream trung gian, không bảo đảm SIMD.
- **GPU**: Vector API không tự chuyển phép tính sang GPU.
- **AOT, Class-File API hoặc thuật toán mật mã hậu lượng tử**: các khả năng Java 24 độc lập với module này.

Ứng dụng có thể hưởng lợi: biến đổi mảng ảnh/âm thanh, xử lý tín hiệu số, lọc mảng cảm biến, toán trên dữ liệu số liên tục, khoảng cách vector và một phần suy luận AI. Mã chủ yếu chờ database/HTTP, nhiều nhánh dữ liệu hoặc xử lý mảng rất ngắn thường khó thu được lợi ích.

### Những lớp nền tảng

| Kiểu API | Vai trò |
| --- | --- |
| `Vector<E>` | Mô hình vector gồm các lane đồng kiểu; khác hẳn collection `java.util.Vector` |
| `ByteVector`, `ShortVector` | Lane kiểu `byte` và `short` |
| `IntVector`, `LongVector` | Lane kiểu số nguyên |
| `FloatVector`, `DoubleVector` | Lane kiểu dấu phẩy động |
| `VectorSpecies<E>` | Kết hợp loại lane với shape, cho biết số lane |
| `VectorShape` | Độ rộng vector, như 128/256/512 bit hoặc shape do JVM lựa chọn |
| `VectorMask<E>` | Chỉ định lane có hiệu lực, đặc biệt ở phần đuôi mảng |
| `VectorShuffle<E>` | Hoán vị vị trí lane |
| `VectorOperators` | Các toán tử cho phép tính lane-wise, comparison, reduction |

Các lane chứa giá trị primitive, không tạo boxing riêng cho mỗi `Integer`/`Float`. Đừng dựa vào object identity hoặc `synchronized(vector)` cho các lớp vector mang đặc tính **value-based**.

Nguồn: [`jdk.incubator.vector` package Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html), [Vector Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

## 3. Điều kiện để thực sự nhận được acceleration

Có **ba tầng điều kiện độc lập**:

```mermaid
flowchart TD
    A["Ứng dụng sử dụng jdk.incubator.vector"] --> B{"JDK đóng gói module và đã resolve?"}
    B -- "Không" --> C["Lỗi compile/link; dùng JDK thích hợp hoặc code scalar"]
    B -- "Có" --> D{"CPU + OS/VM có ISA SIMD tương ứng?"}
    D -- "Không hoặc hạn chế" --> E["API vẫn có thể thực thi bằng scalar fallback"]
    D -- "Có" --> F["Chọn species phù hợp"]
    F --> G{"JIT tối ưu phép toán và truy cập dữ liệu?"}
    G -- "Có" --> H["Có khả năng sinh SIMD; xác minh bằng benchmark/profiler"]
    G -- "Không" --> E
```

1. **Module:** phải có trong **JDK/runtime image đang chạy** và được thêm vào module graph. Thiếu module là lỗi phân giải/nạp lớp, không phải do CPU thiếu AVX.
2. **CPU và OS:** CPU có ISA như AVX2/NEON; hệ điều hành phải cho phép dùng thanh ghi/trạng thái CPU. Guest VM hoặc container có thể che bớt CPU features.
3. **JVM/JIT:** mã phải có hình dạng mà JIT biết ánh xạ sang vector instructions; các phép toán và truy cập bộ nhớ không phải lúc nào cũng được tối ưu. API có **scalar fallback** khi không sinh được SIMD.

**Có CPU SIMD chưa chắc code dùng SIMD.** **Dùng Vector API chưa chắc chạy nhanh hơn scalar.** JVM HotSpot cũng có thể **auto-vectorize** vòng lặp Java thường, nên cần benchmark công bằng.

### 3.1. Ma trận CPU và các giới hạn hiện có

Theo phần *Hardware platform dependencies and limitations* của [Javadoc Vector JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) và [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html):

| Nền tảng | Khả năng đáng kiểm tra | Giới hạn hiện hành trong Javadoc |
| --- | --- | --- |
| **x64/x86_64** | CPU hỗ trợ **AVX2**; nhiều CPU hỗ trợ thêm **AVX-512** | Đường tối ưu chính được mô tả cho **Intel x64, ít nhất AVX2 tới AVX-512**; instruction dùng **native AVX-512 mask register** chưa được hỗ trợ đầy đủ |
| **AArch64/arm64** | **NEON / Advanced SIMD** | Đường tối ưu chính cho **NEON**; thiết kế API có tính đến **SVE** nhưng Javadoc 27 vẫn ghi **chưa có triển khai SVE tổng quát và masking tương ứng** |
| x86/x64 cũ, ít tính năng | SSE hoặc ISA hạn chế, tùy CPU/JDK | Có thể dùng API mà **không nhận được tối ưu tốt**, phải đo |
| RISC-V/CPU khác | JDK vendor/build, intrinsics, extension thực sự hiện diện | Không suy từ sự tồn tại của ISA rằng JDK đã hỗ trợ tối ưu mọi phép vector |
| VM/container | CPU flags mà **guest nhìn thấy** | Cấu hình ảo hóa có thể ẩn AVX2/AVX-512 hoặc giới hạn shape |

Không suy rằng AVX-512 có mask registers thì API chắc chắn dùng native mask instruction. Tương tự, không khẳng định SVE acceleration chỉ từ việc CPU AArch64 có SVE. Có thể có thay đổi trong các JDK tương lai; luôn dựa vào tài liệu và build của **phiên bản đích**.

### 3.2. Kiểm tra CPU/OS trước khi tối ưu

**Linux (ưu tiên chạy bên trong container nếu ứng dụng chạy container):**

```bash
uname -m
lscpu
grep -m1 '^flags' /proc/cpuinfo     # x86: tìm avx2, avx512f...
grep -m1 '^Features' /proc/cpuinfo  # một số ARM Linux
java -version
```

Trên một số distro, `lscpu` hoặc các trường của `/proc/cpuinfo` có thể thiếu/đổi tên; tra nguồn tin cậy của OS/vendor. Cờ `avx2` chỉ là **bằng chứng ban đầu**, chưa khẳng định HotSpot JIT sử dụng vector intrinsics.

**Windows PowerShell:**

```powershell
Get-CimInstance Win32_Processor |
    Select-Object Name, Architecture, AddressWidth
java -version
```

Những lệnh này cho biết tên CPU/kiến trúc, **không xác nhận AVX2**. Muốn kiểm chứng tập chỉ thị thực sự, dùng công cụ phát hiện CPU features đáng tin cậy như **Microsoft Sysinternals Coreinfo** nếu tổ chức cho phép.

**macOS:**

```bash
uname -m
sysctl -n machdep.cpu.features       # Chủ yếu macOS trên Intel, nếu tồn tại
sysctl -n machdep.cpu.leaf7_features # Intel: đôi khi ghi avx2/avx512
java -version
```

Các key `machdep.cpu.*` có thể không tồn tại trên Apple Silicon. Với macOS ARM64 hãy chạy **JDK native AArch64** và kiểm tra species/runtime; đừng đánh đồng bản x64 chạy qua Rosetta với khả năng ARM native.

### 3.3. Kiểm tra JDK có module hay không

```text
java --list-modules
```

Tìm `jdk.incubator.vector` trong output. Nếu module không có, thêm `--add-modules` **không thể** tự tạo module đã bị loại khỏi runtime image. Một số runtime đóng gói tối giản bằng `jlink` không có module này dù JDK đầy đủ có. Luôn kiểm tra `java` **thực chạy** trong IDE/CI/container chứ không chỉ `JAVA_HOME` của shell khác.

## 4. Bật module đúng cách, không nhầm với preview

### 4.1. Chạy bằng classpath

Tạo `VectorPlatformInfo.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorPlatformInfo {
    static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("OS/arch: " + System.getProperty("os.name")
                + " / " + System.getProperty("os.arch"));
        System.out.println("Species: " + SPECIES);
        System.out.println("Lane count: " + SPECIES.length());
        System.out.println("Shape: " + SPECIES.vectorShape());
    }
}
```

Biên dịch và chạy bằng đúng JDK mục tiêu (24 hoặc 27):

```text
javac --add-modules jdk.incubator.vector VectorPlatformInfo.java
java --add-modules jdk.incubator.vector VectorPlatformInfo
```

Có thể thấy warning kiểu `using incubating module(s): jdk.incubator.vector`. Nó chỉ xác nhận **trạng thái thử nghiệm của API**, không phải lỗi hoặc bằng chứng đã có acceleration.

Nếu `SPECIES` rộng **256 bit**, `FloatVector` có **8 lane**; nếu 128 bit thì **4 lane**. Đây là ví dụ tính toán đơn giản `bits / 32`, không phải giá trị mặc định trên tất cả CPU. Số lane có thể khác theo phần cứng/JDK.

### 4.2. Named module trong JPMS

Trong `module-info.java`:

```java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
```

Khi module resolver thấy phụ thuộc rõ ràng và module có mặt trong runtime image, ứng dụng modular có thể dùng API. Nếu thư viện công khai của bạn expose `FloatVector`/`VectorSpecies` trong method signature, khách hàng cũng chịu phụ thuộc vào incubator và vòng đời phiên bản.

| Cấu hình | Tác dụng | Có đủ để dùng Vector API? |
| --- | --- | --- |
| `--add-modules jdk.incubator.vector` | Resolve incubator khi dùng classpath | **Có**, nếu JDK chứa module |
| `requires jdk.incubator.vector;` | Phụ thuộc JPMS trong named module | **Có**, khi module graph tương ứng được resolve |
| `--enable-preview` | Bật preview API/ngôn ngữ theo đúng bản Java | **Không**, vì Vector API ở đây là incubator |
| `--release 24` | Định dạng class file, API Java SE target, mức ngôn ngữ | **Không** tự đưa incubator vào API target; không thay flag module |
| `-Xmx` và cờ CPU/JIT khác | Thay đổi bộ nhớ/chính sách VM (tùy build) | **Không** tự resolve module |

Đối với mã sử dụng module thử nghiệm, nên biên dịch trên **JDK có module thật**, thiết lập `--add-modules` ở cả compile/run. Không mặc định `--release 24` trên JDK 27 có thể cung cấp API incubator tương ứng với JDK 24: `--release` chủ yếu nhắm phần API Java SE chuẩn.

## 5. `VectorSpecies`: phần quyết định khả năng portable

Một **species** kết hợp **element type** và **vector shape**. Ví dụ:

```text
FloatVector.SPECIES_128   -> 128 bit / 32 bit = 4 float lanes
FloatVector.SPECIES_256   -> 256 bit / 32 bit = 8 float lanes
FloatVector.SPECIES_512   -> 512 bit / 32 bit = 16 float lanes
FloatVector.SPECIES_PREFERRED -> do JVM chọn theo nền tảng
```

Ưu tiên `SPECIES_PREFERRED` (hoặc `VectorSpecies.ofPreferred(...)`) khi ứng dụng chạy trên nhiều CPU. Không dùng `SPECIES_512` cứng chỉ vì laptop có AVX-512: một máy khác thiếu instruction tương ứng có thể phải dùng scalar implementation và không cải thiện hiệu năng.

Các toán tử vector thường yêu cầu tất cả operand có **cùng species**; kiểm tra độ dài/shape khi ghép vector khác nguồn. `VectorSpecies.loopBound(length)` tính giới hạn vùng chứa đủ số lane; phần đuôi ít hơn species.length phải xử lý bằng scalar hoặc masked operations. Không thay `loopBound` bằng phép bit-twiddling giả định lane count luôn là lũy thừa của hai cho mọi shape.

### 5.1. Ví dụ hoàn chỉnh: nhân từng cặp phần tử của hai mảng float

Tạo `VectorMultiply.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void validate(float[] a, float[] b, float[] out) {
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Các mảng phải cùng độ dài");
        }
    }

    static void scalar(float[] a, float[] b, float[] out) {
        validate(a, b, out);
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    static void vector(float[] a, float[] b, float[] out) {
        validate(a, b, out);
        int i = 0;
        int limit = SPECIES.loopBound(a.length);

        for (; i < limit; i += SPECIES.length()) {
            FloatVector left = FloatVector.fromArray(SPECIES, a, i);
            FloatVector right = FloatVector.fromArray(SPECIES, b, i);
            left.mul(right).intoArray(out, i);
        }

        // Tail: các phần tử còn lại sau vòng vector.
        for (; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        float[] b = {9, 8, 7, 6, 5, 4, 3, 2, 1};
        float[] expected = new float[a.length];
        float[] actual = new float[a.length];

        scalar(a, b, expected);
        vector(a, b, actual);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Kết quả vector khác scalar");
        }

        System.out.println("Species: " + SPECIES);
        System.out.println(Arrays.toString(actual));
        // [9.0, 16.0, 21.0, 24.0, 25.0, 24.0, 21.0, 16.0, 9.0]
    }
}
```

```text
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
```

Vòng vector xử lý các khối đủ số lane; vòng scalar đảm nhiệm phần **tail**. Nếu mảng rỗng hoặc ngắn hơn một vector, vòng SIMD có thể không chạy, nhưng kết quả vẫn đúng. Đoạn code **không giả định** SIMD instruction chắc chắn được sinh. HotSpot có thể auto-vectorize cả nhánh scalar, nên không dùng ví dụ chín phần tử này làm benchmark.

### 5.2. Phương án masked tail

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

// Đặt các phần dưới trong một class.
static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static void multiplyMasked(float[] a, float[] b, float[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Khác độ dài");
    }
    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> m = SPECIES.indexInRange(i, a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, m);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, m);
        va.mul(vb).intoArray(out, i, m);
    }
}
```

Mask đánh dấu lane đang nằm trong mảng; overload `fromArray(..., mask)` và `intoArray(..., mask)` tránh truy cập vượt biên. Các lane không hợp lệ được nạp mặc định và không được ghi xuống mảng. **Masked loop chưa chắc nhanh hơn vector + scalar tail**: triển khai mask ở JDK 27 có thể dùng chuỗi phép `blend` hoặc các lệnh bổ sung.

## 6. Fallback: phân biệt máy thiếu SIMD và runtime thiếu module

**Tình huống A — JDK có module nhưng CPU/JIT không tạo SIMD:** Vector API vẫn có thể chạy bằng default scalar implementation cho các phép toán không tối ưu được. Dữ liệu phải cho kết quả đúng; hiệu năng có thể bằng hoặc thấp hơn vòng scalar.

**Tình huống B — JDK/runtime image không chứa hoặc không resolve module:** chương trình **trực tiếp liên kết** với `jdk.incubator.vector` sẽ không thể sử dụng các class cần thiết. Bản scalar trong cùng class có tham chiếu Vector API **không đủ bảo đảm** ứng dụng khởi động thành công trên runtime thiếu module.

Thiết kế thực tế khi cần portability:

```text
Application (API Java chuẩn, ví dụ float[] -> float[])
    |
    +-- ScalarImplementation (không import jdk.incubator.vector)
    |
    +-- VectorImplementation (ở module/artifact riêng, có incubator dependency)
           |
           +-- Chỉ chọn khi runtime có module và benchmark chứng minh lợi ích
```

Ứng dụng nên expose **giao diện Java chuẩn** cho phần còn lại hệ thống; giữ lớp sử dụng `FloatVector` trong adapter tùy chọn để dễ thay thế khi JDK đổi incubator API. Cấu hình deployment tự quyết định sử dụng adapter nào; không dùng `Class.forName(...)` hay giá trị `SPECIES.length()` như bằng chứng CPU đang chạy SIMD.

## 7. Gradle, Maven và container/CI

### Gradle Kotlin DSL

Chọn JDK mà môi trường thực sự đóng gói Vector API và chuyển flag đến compiler lẫn JVM test/app. Ví dụ với **JDK 25 LTS nhưng Vector API vẫn incubator**:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
```

Đây là ví dụ cấu hình theo **JDK 25**; nếu tái hiện JDK 24, chọn toolchain 24. Cờ compile/test trong Gradle **không tự lan** sang lệnh `java -jar` của production. Đừng tự động đặt `options.release.set(24)` trong project đang compile bằng JDK 25 rồi giả định mọi incubator module của JDK 24 có thể được truy cập: cần xây theo **đúng phiên bản JDK có module ngoài chuẩn**.

### Maven

Maven Compiler Plugin:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <compilerArgs>
      <arg>--add-modules</arg>
      <arg>jdk.incubator.vector</arg>
    </compilerArgs>
  </configuration>
</plugin>
```

Maven Surefire:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <argLine>--add-modules jdk.incubator.vector</argLine>
  </configuration>
</plugin>
```

Nếu `argLine` đã có cờ JaCoCo/agents, cần **hợp nhất** thay vì ghi đè. Đảm bảo `mvn -version`, Java toolchain và JVM chạy tests cùng policy phiên bản.

### Container, `jlink`, CI

- Kiểm tra **JDK distribution/update và architecture** của image; nếu dùng `jlink`, xác nhận runtime image thực sự chứa `jdk.incubator.vector`.
- Với image `linux/amd64` và `linux/arm64`, chạy smoke/integration test cho từng nền tảng và quan sát species. CI x64 không chứng minh hỗ trợ hay tốc độ NEON trên AArch64.
- Khả năng vector hóa phụ thuộc cờ CPU mà **guest/container** có thể thấy; không chỉ nhìn model CPU của host.
- Nếu cần chạy Java 21 hoặc runtime không có incubator tương ứng, dùng adapter scalar Java chuẩn hoặc build/runtime thích hợp. Không tự suy binary API incubator từ bản 24/27 tương thích các vòng trước.
- Ghi lại version của `java` và `javac`, hardware target, CPU flags, output `SPECIES`, kết quả unit test và benchmark trong báo cáo phát hành.

## 8. Benchmark và tính đúng số học

Để xác định CPU đã hưởng lợi từ Vector API, phải đo. Chỉ in ra `SPECIES_PREFERRED = 256-bit` **không đủ**, vì JIT có thể dùng scalar fallback.

### 8.1. Quy trình đo hiệu năng đáng tin cậy

1. Viết **baseline scalar đơn giản** trên mảng primitive (không boxing, không log trong vòng nóng).
2. So **kết quả** với nhánh Vector API ở kích thước 0, 1, `lanes-1`, `lanes`, `lanes+1` và mảng lớn; kiểm tra length mismatch.
3. Dùng [JMH](https://openjdk.org/projects/code-tools/jmh/) để warmup, nhiều fork/iteration và giữ cho phép tính không bị JIT loại bỏ vì không dùng output. Không benchmark bằng một lần `System.nanoTime()` trên mảng ngắn.
4. Chạy trên **cùng JVM vendor/update, CPU allocation, OS và dữ liệu**. Giữ các biến ổn định để so scalar/vector.
5. Nếu cần chứng minh instruction SIMD đã sinh, dùng profiler/hardware counters và disassembly phù hợp nền tảng; `-XX:+PrintCompilation` **không** chứng minh có SIMD.
6. Chạy lại trên x64/AVX2, x64/AVX-512, AArch64/NEON và guest VM theo mục tiêu thực. So cả CPU usage, latency và GC.

| Tình huống | Cơ hội tăng tốc | Giới hạn |
| --- | --- | --- |
| Mảng primitive lớn, truy cập tuần tự, phép toán lane-wise | Tốt | JVM có thể auto-vectorize scalar |
| Mảng cực ngắn | Thường thấp | Overhead vòng lặp và thiết lập |
| Nhiều phép transcendental `SIN`/`LOG` | Không bảo đảm | Javadoc ghi tối ưu các phép này còn hạn chế |
| Code chứa nhiều điều kiện/mask | Phụ thuộc ISA | Native AVX-512 masking còn hạn chế ở JDK 27 |
| Truy cập ngẫu nhiên, cache miss nhiều | Có thể thấp | Memory latency và bandwidth |
| Dot product/reduction số thực | Có thể tốt | Đổi thứ tự cộng làm thay đổi rounding |

### 8.2. Kết quả số thực có thể khác thứ tự scalar

Các phép lane-wise độc lập thường dễ kiểm chứng; nhưng reduction và phép fused như FMA có thể **thay đổi thứ tự tính toán/làm tròn** so với vòng scalar. Với `float`/`double`, cần định nghĩa **absolute/relative/ULP tolerance** phù hợp, kiểm thử `NaN`, ±Infinity, `+0.0/-0.0` và overflow/underflow. Với tiền tệ cần chính xác decimal, không chuyển sang `float` chỉ để dùng SIMD; đánh giá `BigDecimal` hoặc fixed-point.

Không coi AVX-512 hoặc width 512 luôn nhanh hơn width 256; tùy CPU, độ lớn dữ liệu, register pressure và khả năng giảm xung. Dùng `SPECIES_PREFERRED` làm điểm xuất phát và đo để quyết định.

## 9. Sự cố thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` | Module không được resolve khi compile | Thêm `--add-modules jdk.incubator.vector`, kiểm tra JDK |
| `Module jdk.incubator.vector not found` | Runtime image không có module hoặc khác JDK | Kiểm tra `java --list-modules`, đúng binary `java` |
| Có warning incubating | API thử nghiệm | Bình thường; ghi nhận rủi ro tương thích |
| Code chạy đúng nhưng không nhanh hơn scalar | JIT dùng scalar fallback hoặc scalar đã auto-vectorized | Dùng preferred species, đo JMH, xem instruction thực |
| Máy có AVX-512 nhưng mask không nhanh | Native mask instructions chưa đầy đủ theo Javadoc | Benchmark masked tail so với scalar tail |
| Kết quả sai ở cuối mảng | Không xử lý tail hoặc mask sai | Dùng `loopBound`/`indexInRange` và test length biên |
| `IndexOutOfBoundsException` | Dùng `fromArray` không mask khi còn ít hơn số lane | Masked load/store hoặc tail scalar |
| Sai kết quả reduction ở vài chữ số cuối | Thứ tự cộng, rounding, FMA | Xác định tolerance hoặc thuật toán số phù hợp |
| Khác biệt giữa x64 và ARM64 | Preferred species, intrinsics và CPU khác nhau | Benchmark và test trên cả hai nền tảng |
| `--enable-preview` không giúp compile | Nhầm preview với incubator | Dùng `--add-modules` và JDK có module |

## 10. Checklist lựa chọn trong dự án mới

- [ ] Đã ghi nhận Vector API **JEP 489 trong JDK 24** và **JEP 537 trong JDK 27**, đều ở trạng thái incubator.
- [ ] JDK/runtime image có module `jdk.incubator.vector` và đã bật đúng trong compiler/JVM.
- [ ] Có một triển khai scalar độc lập nếu sản phẩm cần hoạt động cả ở nơi không có module.
- [ ] Xác định CPU/ISA mà runtime thật thấy; không suy từ nhãn x64/arm64 chung.
- [ ] Chọn `SPECIES_PREFERRED`; xử lý mảng rỗng, phần đuôi, mismatch lengths, masked operations.
- [ ] Kiểm tra điều kiện AVX2/AVX-512/NEON và giới hạn native masking/SVE theo tài liệu đúng JDK.
- [ ] Đo bằng JMH trên workload thật, đối chiếu scalar do JIT có thể đã tối ưu.
- [ ] Định nghĩa chính sách độ chính xác float/double, kể cả reduction và giá trị đặc biệt.
- [ ] Không expose incubator types trong API ổn định nếu không bắt buộc; dùng adapter riêng.
- [ ] Chạy lại compile, unit/integration test và benchmark khi đổi JDK/vendor/CPU.
- [ ] Với hệ thống cần API Java SE ổn định, chọn Java chuẩn hoặc thư viện đã được kiểm chứng thay vì phụ thuộc mặc định vào incubator.

## Tài liệu tham khảo chính thức

1. [JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): trạng thái trong **JDK 24**.
2. [JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537 — Twelfth Incubator](https://openjdk.org/jeps/537): các vòng ươm tạo đến **JDK 27**.
3. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) và [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): xác nhận tình trạng chưa final.
4. [Javadoc JDK 24 — module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) và [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).
5. [Javadoc JDK 24 — package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): masked loads, `loopBound` và scalar fallback.
6. [Javadoc JDK 27 — `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): nền CPU được tối ưu, giới hạn AVX-512 masking và SVE.
7. [Javadoc JDK 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): lựa chọn preferred species và shape.
8. [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): quy tắc đối với module chưa chuẩn hóa.
9. [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/): đo vi hiệu năng dưới JIT.

> **Ghi nhớ:** `jdk.incubator.vector` vẫn ở trạng thái **incubator đến JDK 27**. Việc CPU có SIMD là điều kiện cần cho tối ưu phần cứng, nhưng **chưa đủ**: cần JDK có module, CPU/OS phù hợp, species thích hợp, JIT sinh được instruction và benchmark trên workload thật. Mã phải có xử lý tail, kiểm chứng số học và phương án scalar khi cần sự tương thích lâu dài.
