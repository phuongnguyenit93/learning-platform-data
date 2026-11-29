# Nạp module incubator với `--add-modules jdk.incubator.vector`

## 1. Bối cảnh: Java 24 có Vector API, vì sao vẫn phải nạp module?

Trong Java 24, **Vector API** (JEP 489, **lần incubator thứ chín**) nằm trong module `jdk.incubator.vector`. API này cung cấp các phép tính trên nhiều phần tử cùng kiểu trong một lần thao tác, giúp JVM có cơ hội biên dịch các phép tính sang chỉ thị **SIMD** (Single Instruction, Multiple Data) trên CPU phù hợp. Đây là hướng tối ưu có ích cho xử lý ảnh, dữ liệu số, chỉ số tìm kiếm và các vòng lặp tính toán lớn.

Tuy nhiên, `jdk.incubator.vector` là **module ươm tạo** (incubator), chưa thuộc API ổn định của Java SE. Với chương trình chạy trên **classpath** (unnamed module), module incubator không được đưa vào tập module gốc mặc định. Vì vậy, dù tệp JDK có chứa module, mã `import jdk.incubator.vector.*` thường **không thể biên dịch** nếu chưa yêu cầu trình biên dịch nạp module tương ứng. Khi chạy, JVM cũng cần resolve module đó.

Cú pháp trọng tâm:

```bash
javac --add-modules jdk.incubator.vector VectorAddDemo.java
java  --add-modules jdk.incubator.vector VectorAddDemo
```

> **Mốc thời gian (29/11/2026):** trên **JDK 24**, Vector API là *Ninth Incubator* (JEP 489). Trên **JDK 25** là *Tenth Incubator* (JEP 508), **JDK 26** là *Eleventh Incubator* (JEP 529) và **JDK 27** vẫn là *Twelfth Incubator* (JEP 537). Do đó, hướng dẫn nạp module này **vẫn còn phù hợp trên JDK 27**, nhưng không thể giả định API sẽ giữ nguyên chữ ký hoặc luôn có sẵn ở các bản tương lai. Khi triển khai dự án mới, nên cân nhắc baseline **JDK 25 LTS** cùng chính sách hỗ trợ của nhà cung cấp; ví dụ dưới đây lấy JDK 24 để học đúng nội dung chương.

### Sau bài học, bạn sẽ làm được gì?

1. Hiểu sự khác nhau giữa **module tồn tại trong JDK** và **module đã được resolve** vào đồ thị module của ứng dụng.
2. Sử dụng `--add-modules jdk.incubator.vector` đúng ở giai đoạn biên dịch và chạy, bao gồm chương trình trên classpath, JAR và ứng dụng modular.
3. Viết một ví dụ `IntVector` có xử lý phần tử cuối mảng và biết vì sao SIMD chưa chắc nhanh hơn vòng lặp thông thường.
4. Xác định lỗi do thiếu module, khác phiên bản JDK, cấu hình IDE/CI hoặc runtime image tùy chỉnh; chọn cách kiểm thử và nâng cấp phù hợp.

## 2. Hiểu đúng cơ chế `--add-modules`

Java Platform Module System (JPMS) xác định những module được **quan sát** (observable), được chọn làm **module gốc** (root modules), và được **resolve** cùng các phụ thuộc của chúng. Tồn tại trong JDK không đồng nghĩa mọi module đều được resolve khi chạy chương trình.

| Thành phần | Vai trò |
| --- | --- |
| `jdk.incubator.vector` | Tên module do JDK cung cấp, xuất package `jdk.incubator.vector` chứa `IntVector`, `FloatVector`, `VectorSpecies`, `VectorMask`... |
| `--add-modules jdk.incubator.vector` | Bổ sung module này vào danh sách **root modules** cần resolve, bên cạnh tập module gốc ban đầu. |
| `javac --add-modules ...` | Giúp trình biên dịch resolve module để nhìn thấy các lớp của Vector API khi biên dịch chương trình trên classpath. |
| `java --add-modules ...` | Giúp Java launcher resolve module lúc chạy chương trình trên classpath/JAR thông thường. |
| `requires jdk.incubator.vector;` | Khai báo **phụ thuộc trực tiếp** trong `module-info.java` của **named module**; JPMS tự resolve dependency khi biên dịch/chạy module đó, miễn runtime có module tương ứng. |
| `--module-path` / `-p` | Chỉ đường dẫn tìm **module ứng dụng**, chẳng hạn JAR modular; không phải đường dẫn mặc định bắt buộc để tìm module incubator đã có trong JDK. |
| `--enable-preview` | Cơ chế dành cho **preview feature**; **không phải cờ cần dùng** để kích hoạt Vector API incubator. |

Sơ đồ cấu hình điển hình:

```mermaid
flowchart TD
    A[Ứng dụng sử dụng Vector API] --> B{Có module-info.java?}
    B -->|Không: classpath / unnamed module| C[javac --add-modules jdk.incubator.vector]
    C --> D[java --add-modules jdk.incubator.vector]
    B -->|Có: named module| E[requires jdk.incubator.vector]
    E --> F[Biên dịch và chạy theo JPMS]
    D --> G[Runtime JDK phải chứa module]
    F --> G
    G --> H[Thử nghiệm API và benchmark trên JDK đích]
```

Một khác biệt quan trọng: `--add-modules` **không cài đặt hay tải xuống** module từ Maven hoặc mạng. Cờ chỉ yêu cầu công cụ Java đưa **module đã có và có thể quan sát được** vào đồ thị module. Nếu runtime image đã bị cắt module này, cờ sẽ không tự khôi phục nó.

## 3. Kiểm tra môi trường trước khi bắt đầu

Đảm bảo `java` và `javac` trỏ tới JDK dự định sử dụng:

```bash
java -version
javac -version
```

Kiểm tra module thực sự có trong bản phân phối JDK:

```bash
java --list-modules
java --describe-module jdk.incubator.vector
```

Kết quả `--list-modules` cần có dòng bắt đầu bằng `jdk.incubator.vector@` (số phiên bản theo JDK). Lệnh `--describe-module` giúp xem các package và module dependency. Trên Windows có thể lọc danh sách bằng `findstr jdk.incubator.vector`; trên Linux/macOS có thể dùng `grep jdk.incubator.vector`.

Đừng suy ra JDK đúng chỉ từ `JAVA_HOME`: IDE, Maven, Gradle, CI, container và terminal có thể dùng các đường dẫn `java` khác nhau. Trong pipeline, nên ghi lại `java -version`, `javac -version` và tên bản phân phối để chẩn đoán dễ dàng.

## 4. Ví dụ hoàn chỉnh: chạy Vector API trên classpath

Tạo tệp **`VectorAddDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAddDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] add(int[] left, int[] right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        if (left.length != right.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int[] result = new int[left.length];
        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        // Xử lý các nhóm phần tử đủ kích thước vector.
        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Xử lý các phần tử còn dư, không đọc vượt cuối mảng.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
        return result;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        int[] b = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110};
        System.out.println(Arrays.toString(add(a, b)));
    }
}
```

Chạy trong thư mục chứa file bằng **JDK 24** (hoặc thay bằng JDK mới hơn có Vector API incubator):

```bash
# Bước 1: biên dịch, đưa module incubator vào đồ thị module của javac.
javac --add-modules jdk.incubator.vector -d out VectorAddDemo.java

# Bước 2: chạy, đưa module đó vào đồ thị module của JVM.
java --add-modules jdk.incubator.vector -cp out VectorAddDemo
```

Kết quả ứng dụng:

```text
[11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121]
```

Bạn có thể đồng thời thấy cảnh báo kiểu:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

Đó là **cảnh báo có chủ đích của JDK**: mã đang dựa vào module incubator, **không đồng nghĩa quá trình biên dịch hoặc chạy thất bại**. Nên giữ cảnh báo hữu hình trong quá trình phát triển để mọi người biết phụ thuộc chưa final.

### Vì sao mã ví dụ xử lý phần dư?

- `IntVector.SPECIES_PREFERRED` chọn dạng vector có số lane phù hợp với nền tảng; không cố định số phần tử mỗi vector theo một CPU cụ thể.
- `SPECIES.loopBound(left.length)` tìm giới hạn trên có thể xử lý bằng từng khối vector đủ lane.
- Vòng lặp scalar cuối xử lý các phần tử còn dư khi độ dài mảng không chia hết cho `SPECIES.length()`, tránh đọc/ghi vượt mảng.
- Các lane thực hiện cộng `int` giống biểu thức Java `int`: tràn số học theo quy tắc Java, không có xử lý saturating tự động.

Một phương án khác là dùng **`VectorMask`** với `SPECIES.indexInRange(i, length)` và các biến thể `fromArray(..., mask)`, `intoArray(..., mask)`. Cách đó thường tiện khi muốn xử lý đuôi ngay trong vòng lặp vector; không có một cách tối ưu tuyệt đối cho mọi workload.

## 5. Khi ứng dụng được đóng gói thành JAR

Nếu `app.jar` là **JAR trên classpath** hoặc executable JAR chạy bằng `-jar` và phụ thuộc trực tiếp vào Vector API, hãy truyền cờ cho Java launcher **trước** `-jar`:

```bash
java --add-modules jdk.incubator.vector -jar app.jar
```

Nếu ứng dụng được chạy qua classpath và class chính:

```bash
java --add-modules jdk.incubator.vector -cp app.jar com.example.Main
```

Lệnh sau **không đúng** cho mục đích bật module:

```bash
# SAI: đối số nằm sau tên class, JVM coi là đối số chương trình.
java -cp out VectorAddDemo --add-modules jdk.incubator.vector
```

Giả sử `main(String[] args)` nhận các đối số nghiệp vụ, chuỗi `--add-modules` ở cuối chỉ đi vào `args`; nó không điều khiển JPMS. Nguyên tắc là **cờ JVM đặt trước tên class, `-jar` hoặc `-m`**.

## 6. Trường hợp ứng dụng dùng `module-info.java`

Với **named module**, cách thể hiện phụ thuộc lâu dài trong chính project là:

```java
// src/com.example.vector/module-info.java
module com.example.vector {
    requires jdk.incubator.vector;
}
```

Ví dụ một class trong module này:

```java
// src/com.example.vector/com/example/vector/VectorApp.java
package com.example.vector;

import jdk.incubator.vector.IntVector;

public class VectorApp {
    public static void main(String[] args) {
        System.out.println("Number of int lanes: "
                + IntVector.SPECIES_PREFERRED.length());
    }
}
```

Biên dịch và chạy theo JPMS:

```bash
javac -d mods --module-source-path src -m com.example.vector
java --module-path mods -m com.example.vector/com.example.vector.VectorApp
```

`requires jdk.incubator.vector;` tạo phụ thuộc rõ ràng và JPMS **tự resolve** module này khi module ứng dụng được chọn để chạy. Vì vậy, **không nhất thiết** phải thêm `--add-modules jdk.incubator.vector` ở cả hai lệnh nếu `requires` đã có và JDK cung cấp module. Có thể bổ sung cờ một cách tường minh khi quy trình vận hành yêu cầu, nhưng không nên hiểu nó thay thế cho khai báo `requires` trong một named module.

Nếu JAR/ứng dụng của bạn đang nằm trên **classpath**, chỉ thêm `module-info.java` vào một ví dụ mẫu không khiến JAR cũ tự biến thành named module; cần cấu trúc và cách khởi chạy đúng theo JPMS. Đừng nhầm `--module-path` với `--add-modules`: hai tùy chọn giải quyết hai việc khác nhau.

## 7. Đưa cờ vào công cụ build, kiểm thử và triển khai

Đối với dự án classpath, điều quan trọng là cả compiler, JVM chạy unit/integration test lẫn JVM chạy ứng dụng đều nhận cấu hình cần thiết.

### 7.1. Maven (ví dụ phần cấu hình plugin)

Trong `pom.xml`, áp dụng cho dự án **không có `module-info.java`**; ghép vào cấu hình plugin đang có thay vì ghi đè cấu hình của project:

```xml
<build>
  <plugins>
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
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <argLine>--add-modules jdk.incubator.vector</argLine>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Trong dự án thực tế, quản lý **phiên bản plugin** theo parent POM hoặc plugin management; nếu `argLine` đang chứa tham số khác (ví dụ instrumentation cho coverage), **phải hợp nhất** các tùy chọn thay vì thay thế `argLine`. Riêng `maven-failsafe-plugin` cho integration test hoặc JVM do plugin khác khởi chạy cũng cần cấu hình tương ứng. Sau khi build ra JAR, quy trình triển khai vẫn phải dùng `java --add-modules ...` nếu chạy dạng classpath.

### 7.2. Gradle Kotlin DSL (mẫu cấu hình)

Với ứng dụng classpath và toolchain Java phù hợp:

```kotlin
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

Đây là **đoạn cấu hình tham khảo để đưa vào `build.gradle.kts`**, không yêu cầu chạy Gradle như một phần của bài học. Khi dùng named module, ưu tiên khai báo `requires` và cấu hình modular build đúng chuẩn. Kiểm tra riêng các lệnh chạy bên ngoài Gradle (container, service manager, IDE) vì chúng có thể không thừa hưởng cờ của tác vụ `JavaExec`.

### 7.3. CI và môi trường chạy

Tối thiểu, một pipeline nên có bước:

1. Xác nhận **cùng JDK/toolchain mong muốn** ở compile, test và runtime; ghi lại `java -version` cùng `--list-modules`.
2. Biên dịch thành công với module incubator; chạy unit tests cho kết quả đúng ở các kích thước mảng và dữ liệu biên.
3. Khởi chạy smoke test từ **chính lệnh runtime** dùng trong production, bao gồm `--add-modules` nếu ứng dụng chạy trên classpath.
4. Thử nâng JDK trên một nhánh hoặc job CI riêng để phát hiện thay đổi API incubator; khóa phiên bản JDK được kiểm thử cho bản phát hành chính.
5. Nếu tạo custom runtime image với `jlink`, kiểm tra image chứa `jdk.incubator.vector` bằng `<runtime>/bin/java --list-modules`; không suy ra module có mặt chỉ vì JDK build ban đầu có module đó.

Đối với custom runtime, có thể dùng `jlink --add-modules <app-module>,jdk.incubator.vector --output <image-dir>` **khi tất cả module cần thiết có sẵn và cách đóng gói ứng dụng tương thích**. Đây là bước **đóng gói một runtime image**, khác với `java --add-modules` lúc chạy. Cần thử lệnh trên JDK/vendor và sơ đồ module cụ thể của dự án.

## 8. Chẩn đoán lỗi liên quan `jdk.incubator.vector`

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` và báo module chưa ở module graph | Biên dịch code trên classpath nhưng chưa resolve incubator module. | Thêm `javac --add-modules jdk.incubator.vector ...`, hoặc khai báo `requires` nếu đang biên dịch named module. |
| `package jdk.incubator.vector does not exist` | Compiler đang dùng bản JDK không có module hoặc bị giới hạn tập module. | Kiểm tra `javac -version`, `java --list-modules`, build toolchain và tham số `--release`/module limits. |
| `java.lang.NoClassDefFoundError: jdk/incubator/vector/IntVector` hoặc lỗi không tìm class thuộc module incubator | Module chưa được resolve lúc chạy, runtime thiếu module hoặc cấu hình classpath/module path không đúng. | Đặt `java --add-modules jdk.incubator.vector` **trước** tên class/`-jar`; kiểm tra runtime image. |
| `Module jdk.incubator.vector not found` | Runtime/JDK hoặc custom runtime image không cung cấp module theo tên đó. | Kiểm tra `--list-modules`; dùng bản JDK có module và kiểm tra quá trình `jlink` nếu có. |
| `WARNING: Using incubator modules: jdk.incubator.vector` | Cảnh báo về API chưa final. | Nếu lệnh vẫn có exit code thành công và kết quả đúng thì không phải lỗi; ghi nhận phụ thuộc incubator trong kế hoạch bảo trì. |
| `UnsupportedClassVersionError` | Bytecode được biên dịch cho phiên bản Java cao hơn runtime đang dùng. | Đồng bộ toolchain/target/runtime, build lại bằng phiên bản đích. |
| IDE chạy được nhưng CI lỗi (hoặc ngược lại) | Các run configuration và JVM test/build không nhận cùng cờ và JDK. | So sánh Java home, module list, compiler flags, test JVM flags, launcher và runtime image thực tế. |

Đặc biệt tránh hai cách “sửa” sai:

- **Không dùng `--enable-preview` thay `--add-modules`.** Vector API đang incubating, không được bật bởi preview switch. Chỉ cần `--enable-preview` nếu **mã khác** đồng thời dùng các tính năng preview của chính JDK đích.
- **Không dùng `--add-exports` để xử lý mọi lỗi package**. Package `jdk.incubator.vector` vốn được module export công khai ở cấp incubator; vấn đề thông thường là module **chưa được resolve**, không phải encapsulation. `--add-exports` dành cho tình huống khác và không làm module vắng mặt xuất hiện.

Lưu ý với `--release`: đây là công cụ xác định **phiên bản API/bytecode đích**, không phải cách cài đặt module mới vào JDK. Khi sử dụng API incubator vốn không thuộc Java SE, phải kiểm tra tổ hợp `--release`, bản `javac` và module hiện có trong **JDK thực tế**. Đặc biệt không kỳ vọng biên dịch target JDK cũ vẫn sử dụng được API chỉ có ở JDK mới.

## 9. Khi nào nên sử dụng Vector API trong hệ thống thực tế?

Vector API là một khả năng đáng thử nếu dữ liệu được lưu dưới dạng mảng số, thao tác lặp lại rất nhiều lần và benchmark cho thấy thao tác vector cho lợi ích đáng kể. Nhưng **nạp module thành công không đảm bảo tăng tốc**:

- **CPU và JVM:** JIT có thể dùng AVX/NEON trên nền tảng thích hợp; với thao tác hoặc hình dạng vector không được tối ưu, JVM có thể quay về đường thực thi scalar.
- **Dữ liệu và chi phí phụ:** khối dữ liệu nhỏ, nhiều nhánh điều kiện, truy cập bộ nhớ không liền mạch hoặc việc tạo/chuyển đổi dữ liệu có thể làm mất lợi ích SIMD.
- **Hành vi và tính đúng:** kiểm tra mảng rỗng, mảng một phần tử, độ dài lẻ, input không cùng độ dài, giá trị âm, tràn `int`; với `float`/`double`, cần đặc biệt đánh giá sai khác làm tròn/đặc tính phép toán.
- **Khả năng triển khai:** incubator có thể đổi API hoặc bị rút trong tương lai. Không nên để public contract của thư viện ổn định buộc mọi người dùng phải import trực tiếp `jdk.incubator.vector`.
- **Khả năng quay lui:** đối với sản phẩm cần nhiều vendor/JDK, cân nhắc tách phần tính toán vector thành implementation có điều kiện và giữ đường xử lý scalar tương đương. Cần bảo đảm JVM không tải các class phụ thuộc incubator khi module không khả dụng.

Ví dụ, một dịch vụ xử lý ảnh có thể benchmark hai implementation **scalar** và **vector** với dữ liệu 10.000, 1.000.000 và 20.000.000 phần tử, đo throughput, phân bổ bộ nhớ, thời gian warmup và latency trên phần cứng triển khai. Chỉ chọn vector khi có lợi ích ổn định trên cấu hình mục tiêu. **JDK 25 LTS** có thể thích hợp hơn JDK 24 non-LTS cho vận hành dài hạn, nhưng Vector API **vẫn ở trạng thái incubator** ngay cả trên JDK 25, 26 và 27; LTS không biến một API incubator thành final.

### Bài tập tự kiểm tra

1. Xóa cờ `--add-modules` khỏi lệnh **`javac`** rồi so sánh thông báo lỗi với trường hợp để nguyên. Sau đó, chỉ xóa cờ ở lệnh **`java`** và xem JVM báo gì.
2. Thay độ dài hai mảng ví dụ thành 0, 1, 7 và 1003 phần tử; đối chiếu với cách cộng scalar để bảo đảm phần dư được xử lý đúng.
3. Thử `IntVector.SPECIES_128` và `SPECIES_PREFERRED` trên CPU mục tiêu, kiểm tra khác biệt về lane count và hiệu năng qua benchmark phù hợp; không suy ra hiệu năng chỉ từ kết quả in ra màn hình.
4. Chuyển ví dụ thành named module với `module-info.java`, kiểm tra cách `requires jdk.incubator.vector;` khác với `--add-modules` dùng cho ứng dụng classpath.
5. Nếu có hai JDK trên máy (ví dụ JDK 24 và JDK 25/27), thử build/test theo cả hai phiên bản và ghi lại cảnh báo, hành vi, các thay đổi có thể cần trong API.

## 10. Tài liệu nguồn để đối chiếu

- [OpenJDK JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): mục tiêu và nguyên tắc cảnh báo của module incubator.
- [OpenJDK JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): trạng thái chính thức trong **JDK 24**.
- [OpenJDK JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529) và [JEP 537](https://openjdk.org/jeps/537): các vòng incubator tiếp theo ở **JDK 25, 26, 27**.
- [Oracle JDK 24 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) và [package API](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): package export, `IntVector`, `VectorSpecies`, masked operations và lưu ý hiệu năng.
- [Oracle JDK 27 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html), [JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): xác nhận trạng thái incubator tại thời điểm bài học.
- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) và [`java` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cú pháp và cách resolve module với `--add-modules`.
- [Oracle JDK 24 — `jlink` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): đóng gói runtime image tùy chỉnh.

**Ghi nhớ:** Với ứng dụng classpath, `--add-modules jdk.incubator.vector` thường cần có ở **cả `javac` và `java`**. Với named module, `requires jdk.incubator.vector;` là khai báo phụ thuộc trực tiếp phù hợp với JPMS. Trong cả hai trường hợp, runtime phải **thực sự chứa module** và project phải chấp nhận việc Vector API **chưa phải API final**, kể cả khi chạy trên JDK mới.
