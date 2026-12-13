# Dùng JMH và JFR để kiểm chứng một thay đổi bố trí dữ liệu

Trong chương **Bài thực hành** của module **DATA_ORIENTED_PROGRAMMING**, chúng ta sẽ làm một thí nghiệm có thể tái lập để trả lời câu hỏi: **đổi dữ liệu từ Array of Structures (AoS) sang Structure of Arrays (SoA) có thật sự mang lại lợi ích trên JVM không?** Đây là phép thử cụ thể cho mục tiêu của module: biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi ẩn, tách xử lý khỏi biểu diễn dữ liệu và cân nhắc tính cục bộ, xử lý theo lô, ECS và SIMD **bằng số đo**, không bằng khẩu hiệu.

Hai công cụ chính của lab:

- **JMH — Java Microbenchmark Harness:** chạy microbenchmark với warm-up, measurement iterations, fork JVM và các profiler, giúp so các *kernel* trong điều kiện kiểm soát hơn vòng `System.nanoTime()` tự viết.
- **JFR — Java Flight Recorder:** ghi lại một số sự kiện của JVM/ứng dụng như CPU sampling, allocation sampling, garbage collection và thread events tùy cấu hình. JFR giúp **giải thích hành vi**; không tự chứng minh một layout tối ưu chỉ từ một recording.

Chúng ta sẽ thiết kế **hai câu hỏi độc lập**. Thứ nhất, khi dữ liệu đã được bố trí sẵn, `scanSoA` có nhanh hơn `scanAoS` không? Thứ hai, nếu dữ liệu đầu vào vốn là AoS và phải **chuyển AoS→SoA mỗi lần**, tổng `convert+scan` còn tốt hơn không? Hai câu hỏi không được dùng chung một kết luận.

**Điều kiện tiên quyết:** biết Java cơ bản, vòng lặp, mảng, object/record; biết chạy Maven và một JDK có `javac`, `java`, `jfr`. Lab dùng **JDK 17 trở lên**, Maven và dependency **JMH 1.37** được cố định để minh họa khả năng tái lập. Các lệnh là hướng dẫn người học tự chạy trong workspace riêng; số đo không được tạo sẵn và **không có lời khẳng định cấu trúc nào luôn nhanh hơn**.

## 1. Kết quả cần bàn giao sau lab

Hoàn thành lab nghĩa là tạo được:

1. Một dự án Maven có JMH benchmarks cho **AoS**, **SoA**, và **AoS→SoA→scan**.
2. Một bộ dữ liệu cùng nghĩa ở hai layout và **kiểm tra kết quả giống nhau trước benchmark**.
3. Báo cáo JMH ở ít nhất hai kích thước dữ liệu, nhiều mật độ `active` và pattern.
4. Báo cáo `-prof gc` để tham khảo **allocation bytes/op**, đặc biệt khác biệt giữa quét sẵn và chuyển đổi mỗi lần.
5. Ít nhất hai recording JFR thu riêng cho baseline và candidate, cùng hướng đọc GC/allocation/CPU events.
6. Một bảng so sánh có **đơn vị, số run, phạm vi đo, giới hạn của số liệu**.
7. Một quyết định có điều kiện: **giữ AoS, thử SoA ở hot path, hoặc cần đo thêm**.

**Không cần** chứng minh SoA thắng. **Nếu SoA chậm hơn**, một thí nghiệm đúng cũng hoàn thành mục tiêu: người học đã kiểm chứng được giả thuyết thay vì áp dụng một “quy tắc tối ưu” không có cơ sở.

## 2. Bối cảnh nghiệp vụ và câu hỏi kỹ thuật

Giả sử một simulation giữ nhiều thực thể chuyển động. Mỗi bản ghi có:

| Trường | Kiểu logic | Hot loop có đọc? | Vai trò |
|---|---|---|---|
| `entityId` | Số nguyên không âm | Không trong phép tổng mẫu | Nhận dạng thực thể |
| `x, y` | `double` | Có | Vị trí |
| `vx, vy` | `double` | Có | Vận tốc |
| `active` | boolean/0–1 | Có | Chọn thực thể xử lý |
| `category, health` | Số nguyên | Không | Field lạnh minh họa |

Kernel tính **tổng tọa độ sau một bước chuyển động giả lập**:

\[
S=\sum_{i:active_i}\big((x_i+vx_i\Delta t)+(y_i+vy_i\Delta t)\big).
\]

Với `\Delta t = 0{,}125`, chọn số là bội số lũy thừa của 2 để các phép tính trong fixture thường có biểu diễn nhị phân chính xác, giảm nhiễu khi kiểm tra kết quả. Đây là **phép tổng minh họa**, không phải bộ mô phỏng vật lý hoàn chỉnh.

Điều kiện đúng đắn:

- Cùng `N`, ID, giá trị, mask, thứ tự ở AoS/SoA.
- Chỉ entity có `active=true` đóng góp.
- Có thể đặt `NaN` ở field inactive; kernel không đọc/nhân field inactive để tạo output.
- Kết quả tính theo **cùng thứ tự quét**; không dùng kết quả sai số khác để đo nhanh hơn.
- Không mutate input; bench chạy nhiều lần trên cùng dữ liệu.
- Mỗi benchmark dùng một cấu trúc lưu trữ đã chuẩn bị sẵn **trong pha kernel-only**.

### Vì sao có hai representation?

```text
AoS: Row[] trên heap
    Row(id, x, y, vx, vy, active, category, health)
    Row(id, x, y, vx, vy, active, category, health)
    ...

SoA: một nhóm các mảng primitive
    ids      [ id0, id1, id2, ... ]
    x        [  x0,  x1,  x2, ... ]
    y        [  y0,  y1,  y2, ... ]
    vx       [ vx0, vx1, vx2, ... ]
    vy       [ vy0, vy1, vy2, ... ]
    active   [   1,   0,   1, ... ]
    category [  c0,  c1,  c2, ... ]
    health   [  h0,  h1,  h2, ... ]
```

SoA có thể giúp quét cột nóng liên tục và tránh một số pointer indirection. Tuy nhiên, nó cũng cần quản lý đồng bộ các cột, chi phí import/export và có thể không có lợi với truy cập chủ yếu theo từng object. **Đó là giả thuyết cần kiểm tra, không phải kết luận sẵn có.**

## 3. Thiết kế thí nghiệm và các giả thuyết

Viết trước khi chạy:

**H1 — kernel locality:** ở working set lớn, `scanSoA` có thể giảm thời gian/operation so với `scanAoS` vì CPU quét các mảng primitive liên tục.

**H2 — mức độ tái sử dụng:** khi dữ liệu đã tồn tại dưới dạng AoS mà chỉ quét **một** lần, `convertThenScan` có thể chậm hơn `scanAoS` vì thêm allocation và copy.

**H3 — mật độ và pattern:** khi active chỉ 10% hoặc 90%, chi phí đọc field và dự đoán nhánh khác trạng thái 50%; mask `periodic` có thể khác `hashed` dù active count gần giống.

**H4 — allocation:** kernel quét mảng đã có có thể cấp phát rất ít hoặc bằng 0 bytes/op trong một cấu hình JIT nhất định; `convertThenScan` phải tạo các mảng cột, vì vậy có thể có allocation đáng kể hơn.

| Biến | Mức thử | Cố định khi so |
|---|---|---|
| Layout | AoS, SoA, convert+scan | Semantics, giá trị và order |
| Số phần tử N | `4096, 65536, 262144` | N giữa hai phiên bản |
| Active % | `10, 50, 90` | Cùng luật sinh mask |
| Pattern | `periodic, hashed` | Cùng seed/quy tắc sinh |
| Kiểu số | `double` | Không tự đổi sang float |
| Runtime | JDK/GC/flags | Cùng môi trường cho cùng nhóm so |
| Measurement | JMH avgt µs/op | Không so nhầm score với throughput |
| Fork | Nhiều JVM độc lập | Không dùng một lần chạy đơn lẻ để kết luận |

Giá trị `N` và mật độ là **gợi ý thí nghiệm**, có thể giảm trên máy ít RAM. Không chạy ma trận khổng lồ trong một môi trường bị giới hạn tài nguyên mà không kiểm soát. Một run có thể cần ít trường hợp hơn để giảm chi phí; quan trọng là **ghi rõ những gì đã thử**.

### Sơ đồ quan hệ giữa đo và giải thích

```mermaid
flowchart TD
    A["Cùng hợp đồng dữ liệu và golden tests"] --> B["Tạo AoS và SoA tương đương"]
    B --> C["JMH: scanAoS vs scanSoA"]
    B --> D["JMH: convertThenScan"]
    C --> E["Latency/operation qua nhiều fork"]
    D --> E
    E --> F["-prof gc: allocation/operation"]
    F --> G["JFR: CPU, allocations, GC (sampled)"]
    G --> H["Diễn giải có điều kiện"]
    H --> I["Đo end-to-end của ứng dụng thật"]
```

**JMH không thay JFR; JFR không thay JMH.** JMH là công cụ thu timing theo thiết kế benchmark, còn JFR cung cấp chứng cứ về **hành vi runtime**, với instrumentation overhead và event availability riêng.

## 4. Chuẩn bị JDK, Maven và công cụ JFR

Trước khi xây dự án, ở máy của người học kiểm tra:

```bash
java -version
javac -version
mvn -version
jfr --help
```

Các lệnh cần dùng đúng JDK, không chỉ JRE. Nếu `java` và `javac` thuộc hai phiên bản khác nhau, hoặc Maven dùng JDK khác với `java` chạy benchmark, kết quả khó tái lập. Ghi **version thực tế, vendor, CPU, số core, RAM, OS, heap flags và GC** vào báo cáo.

**Trên Windows PowerShell:** các lệnh `java`, `javac`, `mvn`, `jfr` có cú pháp tương tự khi đã nằm trên `PATH`; nếu tên lệnh không được tìm thấy, kiểm tra `JAVA_HOME` và cài đặt Maven, không tự thay bằng một runtime ngẫu nhiên. Có thể dùng Windows Terminal/PowerShell; các ví dụ `bash` trong bài chỉ hiển thị phần lệnh chung, không yêu cầu Bash-specific syntax trừ khi được ghi chú.

### Tạo cấu trúc thư mục

```text
layout-lab/
  pom.xml
  src/
    main/
      java/
        lab/
          LayoutBenchmark.java
  target/                 # Maven sinh sau khi build.
  measurements/           # Tự tạo khi lưu kết quả, không phải source code.
```

Đây là **cấu trúc dự án người học sẽ tạo bên ngoài tài liệu**, không phải các tệp được worker sinh trong module. Lab không yêu cầu tải dataset cá nhân hoặc dữ liệu nhạy cảm; dữ liệu fixture được sinh xác định trong Java.

## 5. Cấu hình Maven: JMH và annotation processor

Ví dụ `pom.xml` tối giản dưới đây dùng Java 17, JMH 1.37, Maven Compiler và Shade Plugin. Các số phiên bản được **pin để tái lập ví dụ**, không phải tuyên bố đó là phiên bản mới nhất.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>layout-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <jmh.version>1.37</jmh.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.openjdk.jmh</groupId>
      <artifactId>jmh-core</artifactId>
      <version>${jmh.version}</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <annotationProcessorPaths>
            <path>
              <groupId>org.openjdk.jmh</groupId>
              <artifactId>jmh-generator-annprocess</artifactId>
              <version>${jmh.version}</version>
            </path>
          </annotationProcessorPaths>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.5.3</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <finalName>benchmarks</finalName>
              <createDependencyReducedPom>false</createDependencyReducedPom>
              <transformers>
                <transformer implementation=
                  "org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>org.openjdk.jmh.Main</mainClass>
                </transformer>
              </transformers>
            </configuration>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

Khi biên dịch, **JMH annotation processor** tạo metadata và mã hỗ trợ từ `@Benchmark`. Chỉ import JMH rồi viết `main()` gọi method vài lần là **không phải** cách chạy một benchmark chuẩn JMH. Nếu project thực tế đã có JMH Maven archetype/plugin được tổ chức quản lý, có thể dùng cấu hình đó thay vì copy mọi chi tiết POM; cần giữ tương thích JDK/JMH và ghi lại phiên bản.

Để build và liệt kê benchmarks, sau khi thêm tệp Java ở mục kế tiếp:

```bash
mvn -q clean package
java -jar target/benchmarks.jar -l
```

Nếu không tìm thấy benchmark, hãy kiểm tra annotation processing, package/source path và xem log Maven **không dùng chế độ `-q`** khi chẩn đoán. Nếu một phiên bản plugin cần cấu hình khác do toolchain cập nhật, điều chỉnh có kiểm soát và ghi lại vào report.

## 6. Tệp Java: ba benchmark cho cùng phép tính

Tạo `src/main/java/lab/LayoutBenchmark.java` với **toàn bộ** mã sau. Cả ba phép đo đều dùng kiểu `double`, một công thức cập nhật và một thứ tự cộng. Chỉ các entity active được đọc dữ liệu chuyển động. Dữ liệu inactive giữ `NaN` làm sentinel để lỗi “bỏ nhánh rồi nhân mask 0” có thể lộ ra trong các bài mở rộng.

```java
package lab;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class LayoutBenchmark {
    private static final double DT = 0.125;

    // Dữ liệu logic ở dạng một object cho mỗi thực thể.
    private static final class Row {
        final long id;
        final double x, y, vx, vy;
        final boolean active;
        final int category, health;

        Row(long id, double x, double y, double vx, double vy,
            boolean active, int category, int health) {
            this.id = id;
            this.x = x;
            this.y = y;
            this.vx = vx;
            this.vy = vy;
            this.active = active;
            this.category = category;
            this.health = health;
        }
    }

    // Một nhóm các cột nguyên thủy có quan hệ qua cùng dense index.
    private static final class Columns {
        final long[] ids;
        final double[] x, y, vx, vy;
        final byte[] active;
        final int[] category, health;

        Columns(int n) {
            ids = new long[n];
            x = new double[n];
            y = new double[n];
            vx = new double[n];
            vy = new double[n];
            active = new byte[n];
            category = new int[n];
            health = new int[n];
        }
    }

    // Hash xác định: tạo mẫu mask có ít quy luật dễ thấy.
    private static int mix32(int value) {
        int x = value + 0x9e3779b9;
        x ^= x >>> 16;
        x *= 0x7feb352d;
        x ^= x >>> 15;
        x *= 0x846ca68b;
        return x ^ (x >>> 16);
    }

    private static boolean activeAt(
        int i, int activePercent, String pattern
    ) {
        int bucket;
        if ("periodic".equals(pattern)) {
            bucket = (i * 73) % 100;
        } else if ("hashed".equals(pattern)) {
            bucket = Integer.remainderUnsigned(mix32(i), 100);
        } else {
            throw new IllegalArgumentException("Unknown pattern");
        }
        return bucket < activePercent;
    }

    private static Row[] generateRows(
        int n, int activePercent, String pattern
    ) {
        if (n < 0 || n > 1_000_000 ||
            activePercent < 0 || activePercent > 100) {
            throw new IllegalArgumentException("Dataset outside lab budget");
        }
        Row[] rows = new Row[n];
        for (int i = 0; i < n; i++) {
            boolean active = activeAt(i, activePercent, pattern);
            // Mọi số active là bội của 1/16, 1/8 hoặc 1/4.
            double x = active ? (i % 97) * 0.125 : Double.NaN;
            double y = active ? (i % 67) * 0.0625 : Double.NaN;
            double vx = active ? ((i % 9) - 4) * 0.25 : Double.NaN;
            double vy = active ? ((i % 11) - 5) * 0.125 : Double.NaN;
            rows[i] = new Row(
                i, x, y, vx, vy, active, i % 8, 100 - (i % 50)
            );
        }
        return rows;
    }

    private static Columns toColumns(Row[] rows) {
        Columns c = new Columns(rows.length);
        for (int i = 0; i < rows.length; i++) {
            Row r = rows[i];
            c.ids[i] = r.id;
            c.x[i] = r.x;
            c.y[i] = r.y;
            c.vx[i] = r.vx;
            c.vy[i] = r.vy;
            c.active[i] = (byte) (r.active ? 1 : 0);
            c.category[i] = r.category;
            c.health[i] = r.health;
        }
        return c;
    }

    private static double scanRows(Row[] rows) {
        double sum = 0.0;
        for (Row r : rows) {
            if (!r.active) continue;
            sum += (r.x + r.vx * DT) + (r.y + r.vy * DT);
        }
        return sum;
    }

    private static double scanColumns(Columns c) {
        double sum = 0.0;
        for (int i = 0; i < c.active.length; i++) {
            if (c.active[i] != 1) continue;
            sum += (c.x[i] + c.vx[i] * DT)
                 + (c.y[i] + c.vy[i] * DT);
        }
        return sum;
    }

    // Setup: kiểm tra mọi field, mask và checksum 2 biểu diễn.
    private static void verifyPair(Row[] rows, Columns c) {
        int n = rows.length;
        if (c.ids.length != n || c.x.length != n ||
            c.y.length != n || c.vx.length != n ||
            c.vy.length != n || c.active.length != n ||
            c.category.length != n || c.health.length != n) {
            throw new AssertionError("Column length mismatch");
        }
        for (int i = 0; i < n; i++) {
            Row r = rows[i];
            if (c.ids[i] != r.id ||
                c.active[i] != (r.active ? 1 : 0) ||
                c.category[i] != r.category ||
                c.health[i] != r.health ||
                Double.doubleToLongBits(c.x[i])
                    != Double.doubleToLongBits(r.x) ||
                Double.doubleToLongBits(c.y[i])
                    != Double.doubleToLongBits(r.y) ||
                Double.doubleToLongBits(c.vx[i])
                    != Double.doubleToLongBits(r.vx) ||
                Double.doubleToLongBits(c.vy[i])
                    != Double.doubleToLongBits(r.vy)) {
                throw new AssertionError("Mismatch at entity " + r.id);
            }
        }
        if (Double.doubleToLongBits(scanRows(rows)) !=
            Double.doubleToLongBits(scanColumns(c))) {
            throw new AssertionError("AoS/SoA result mismatch");
        }
    }

    // Golden fixture độc lập, không cần framework test khác.
    private static void verifyGolden() {
        Row[] tiny = new Row[] {
            new Row(7, 0, 0, 0, 0, true, 1, 100),
            new Row(8, Double.NaN, Double.NaN,
                       Double.NaN, Double.NaN, false, 0, 99),
            new Row(9, 2, 3, 4, 5, true, 1, 98)
        };
        // Entity 7 đóng góp 0; entity 8 bị bỏ qua;
        // entity 9: (2+4*0.125)+(3+5*0.125)=6.125.
        double expected = 6.125;
        verifyPair(tiny, toColumns(tiny));
        if (scanRows(tiny) != expected) {
            throw new AssertionError("Golden result mismatch");
        }
        verifyPair(new Row[0], new Columns(0));

        Row[] activeZero = new Row[] {
            new Row(11, 0, 0, 0, 0, true, 0, 100)
        };
        verifyPair(activeZero, toColumns(activeZero));
        if (scanRows(activeZero) != 0.0) {
            throw new AssertionError("Active-zero singleton mismatch");
        }

        Row[] inactiveOnly = new Row[] {
            new Row(12, Double.NaN, Double.NaN,
                       Double.NaN, Double.NaN, false, 0, 100)
        };
        verifyPair(inactiveOnly, toColumns(inactiveOnly));
        if (scanRows(inactiveOnly) != 0.0) {
            throw new AssertionError("Inactive singleton mismatch");
        }
    }

    @State(Scope.Thread)
    public static class AoSState {
        @Param({"4096", "65536", "262144"})
        public int n;
        @Param({"10", "50", "90"})
        public int activePercent;
        @Param({"periodic", "hashed"})
        public String pattern;

        Row[] rows;

        @Setup(Level.Trial)
        public void prepare() {
            verifyGolden();
            rows = generateRows(n, activePercent, pattern);
            // Kiểm tra tương đương trước khi JMH lấy mẫu timing.
            verifyPair(rows, toColumns(rows));
        }
    }

    @State(Scope.Thread)
    public static class SoAState {
        @Param({"4096", "65536", "262144"})
        public int n;
        @Param({"10", "50", "90"})
        public int activePercent;
        @Param({"periodic", "hashed"})
        public String pattern;

        Columns columns;

        @Setup(Level.Trial)
        public void prepare() {
            verifyGolden();
            Row[] rows = generateRows(n, activePercent, pattern);
            columns = toColumns(rows);
            verifyPair(rows, columns);
            // Sau prepare(), State chỉ giữ Columns;
            // đối tượng Row[] tạm đủ điều kiện được GC sau đó.
        }
    }

    @Benchmark
    public double scanAoS(AoSState state) {
        return scanRows(state.rows);
    }

    @Benchmark
    public double scanSoA(SoAState state) {
        return scanColumns(state.columns);
    }

    @Benchmark
    public double convertThenScan(AoSState state, Blackhole bh) {
        Columns copied = toColumns(state.rows);
        double sum = scanColumns(copied);
        // Cho phép JMH quan sát đối tượng vừa tạo, giảm nguy cơ
        // JIT loại bỏ các mảng/copy không được trả trực tiếp.
        bh.consume(copied);
        return sum;
    }
}
```

### Giải thích ba đường benchmark

| Benchmark | `@State` giữ gì? | Pha nằm trong điểm đo | Pha không nằm trong điểm đo |
|---|---|---|---|
| `scanAoS` | `Row[]` | Quét và cộng theo object | Sinh fixture, JSON, I/O |
| `scanSoA` | `Columns` chứa mảng primitive | Quét và cộng theo cột | Chuyển AoS→SoA trong setup |
| `convertThenScan` | `Row[]` | Tạo cột + copy toàn bộ field + quét | Parse nguồn, serialize kết quả, I/O |

Hai benchmark đầu cùng thực hiện phép tính, nhưng **trạng thái đã chuẩn bị khác layout**. Benchmark thứ ba cho thấy chi phí khi cần chuyển layout **mỗi lần xử lý**. Nó **chưa phải end-to-end request** vì không bao gồm validation từ input thực, networking, persist hoặc xây domain response.

`bh.consume(copied)` trong `convertThenScan` giúp tránh JIT loại bỏ kết quả chuyển đổi mà phiên bản production có thể phải giữ. Tuy vậy, JMH và JIT vẫn có quyền tối ưu hóa theo semantics; **không khẳng định mọi object/mảng đều được cấp phát đúng một lần như source code**. Dùng `-prof gc` và JFR để quan sát thực tế.

### Vì sao `@State(Scope.Thread)`?

Mỗi thread benchmark có state riêng, tránh chia sẻ cùng mảng mutable khi dùng `-t` lớn hơn 1. Trong lab này mặc định đo **một thread**, vì mục tiêu đầu tiên là so layout, không phải contention hoặc memory bandwidth đa core. Khi thay thread count, memory footprint tăng theo số state/worker và câu hỏi nghiên cứu cũng thay đổi.

### Tại sao có trường lạnh và inactive NaN?

- Các field `category`, `health` và `entityId` tồn tại trong cả hai representation nhưng **hot scan không đọc** chúng, giúp nghiên cứu lợi ích của việc tách field hot/cold.
- Với inactive entity, `x/y/vx/vy` là `NaN`. Một tối ưu nhân giá trị với mask 0 mà vẫn đọc field này có thể tạo `NaN` thay vì 0 — **không tương đương** với phép bỏ qua inactive.
- Golden test bảo vệ **entity active có đóng góp bằng 0**, nên không được dùng truthiness của giá trị để lọc.

**Giới hạn của fixture:** mảng AoS là mảng tham chiếu tới object Java và các giá trị `double`; SoA là các mảng primitive riêng. JIT, alignment, object header, compressed references, GC và cache quyết định footprint/hiệu năng thực. Đừng coi tổng byte field logic là tổng RSS hoặc luôn giả định SoA thắng.

## 7. Kiểm tra trước khi benchmark chính thức

Build:

```bash
mvn clean package
java -jar target/benchmarks.jar -l
```

Nếu lệnh thứ hai liệt kê các phương thức `scanAoS`, `scanSoA`, `convertThenScan` thì metadata benchmark đã được tạo. Chạy smoke test JMH với **một cấu hình nhỏ và thời gian measurement ngắn**:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 1 -wi 1 -i 2 -w 200ms -r 300ms \
  -p n=4096 -p activePercent=50 -p pattern=periodic \
  -t 1
```

**Cú pháp trên nhiều dòng sử dụng dấu `\` để nối dòng của shell kiểu POSIX.** Trong **PowerShell**, nên dùng một dòng:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 1 -wi 1 -i 2 -w 200ms -r 300ms -p n=4096 -p activePercent=50 -p pattern=periodic -t 1
```

Smoke test chủ yếu để xác minh benchmark **chạy được, không ném lỗi và report có đơn vị đúng**. Nó **không đủ** để kết luận hiệu năng do cỡ mẫu/warm-up quá nhỏ. Nếu code ném `AssertionError` ngay tại `@Setup`, đó là tín hiệu tốt: **tối ưu bị chặn bởi correctness**, không được sửa test bằng cách bỏ assert.

### Trường hợp biên phải xét thêm

| Trường hợp | Vì sao |
|---|---|
| N=0, 1 | Kết quả trung lập, không vượt index; Java code có golden cho rỗng và singleton active/inactive |
| Active=0%, 100% | Branch đặc biệt và sentinel inactive |
| N=31,32,33 | Biên khi thử SIMD/chunk sau lab |
| Active zero | Không nhầm zero với missing |
| Inactive NaN | Không đọc/nhân field inactive |
| Duplicate ID hoặc mất mapping | Phát hiện sai schema nếu thêm compaction/structural change |
| Giá trị lớn/overflow | Không đánh đổi precision để tối ưu |

Ma trận chính của JMH chọn active 10/50/90%; bài tập mở rộng có thể khai báo thêm `@Param({"0","1","50","99","100"})` rồi build lại, hoặc dùng `-p` để override tham số theo cú pháp JMH đang sử dụng. Luôn kiểm tra output xác nhận giá trị thực của `activePercent` và test các ca biên trước khi so hiệu năng.

## 8. Chạy phép so JMH chính và lưu kết quả

Để đo ba biến thể trên **cùng một cấu hình** (một N, density và pattern), dùng lệnh:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 \
  -p n=65536 -p activePercent=50 -p pattern=hashed \
  -rf json -rff jmh-n65536-half.json
```

**PowerShell một dòng:**

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -rf json -rff jmh-n65536-half.json
```

Ý nghĩa các tùy chọn:

| Tùy chọn | Ý nghĩa |
|---|---|
| `-f 2` | Hai JVM fork độc lập cho mỗi benchmark/cấu hình |
| `-wi 4` | Bốn warm-up iterations |
| `-i 8` | Tám measurement iterations |
| `-w 1s` | Mỗi warm-up iteration chạy khoảng một giây |
| `-r 1s` | Mỗi measurement iteration khoảng một giây |
| `-t 1` | Một benchmark thread; trước mắt không nghiên cứu đa core |
| `-p n=65536` | Cùng số entity với mọi biến thể |
| `-p activePercent=50` | Mục tiêu ~50% active theo luật sinh fixture |
| `-p pattern=hashed` | Pattern giả ngẫu nhiên xác định |
| `-rf json -rff ...` | Lưu report machine-readable để đối chiếu |

Số lượng fork/iteration nêu trong lệnh là cấu hình thực hành, **không phải tiêu chuẩn thống kê đủ cho mọi hệ**. Nếu kết quả biến động nhiều, tăng số run và kiểm soát môi trường; nếu máy có giới hạn tài nguyên, giảm N hoặc thử ít cấu hình trước.

### Mở rộng ma trận

Chạy lần lượt cùng command với những giá trị khác:

```text
N ∈ {4096, 65536, 262144}
activePercent ∈ {10, 50, 90}
pattern ∈ {periodic, hashed}
benchmark ∈ {scanAoS, scanSoA, convertThenScan}
```

Không cần chạy toàn bộ ma trận ngay lần đầu. Một bộ tối thiểu dễ diễn giải là:

1. `N=4096, active=50, hashed` — working set tương đối nhỏ.
2. `N=262144, active=50, hashed` — working set lớn hơn.
3. `N=262144, active=10, hashed` — ít bản ghi active.
4. `N=262144, active=90, hashed` — gần như mọi bản ghi active.
5. `N=262144, active=50, periodic` — thay đặc tính pattern.

Từ đây, nếu thực tế có thêm CPU cache / NUMA / SIMD concerns, có thể thay đổi N và layout chi tiết. Ghi lại dữ liệu và kết quả sau mỗi cấu hình.

## 9. Đọc JMH score: không nhầm đơn vị

Ở đây sử dụng:

```java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
```

Vì vậy JMH report giá trị chính theo **microseconds/operation (µs/op)**: **score càng thấp** nghĩa là một lần gọi benchmark hoàn thành càng nhanh trong cấu hình đang xét. Nó **không tự là request latency p99**, cũng không tự là thông lượng request/s.

Ví dụ cách trình bày **SỐ LIỆU GIẢ ĐỊNH, KHÔNG PHẢI KẾT QUẢ ĐÃ CHẠY**:

| Cấu hình N=65536, active=50%, hashed | Score giả định | Đơn vị |
|---|---:|---|
| `scanAoS` | 100 | µs/op |
| `scanSoA` | 75 | µs/op |
| `convertThenScan` | 280 | µs/op |

Chỉ dựa trên số liệu giả định này, `scanSoA` có kernel time thấp hơn `scanAoS` khoảng 25%, **nhưng** import+scan lớn hơn nhiều so với AoS kernel. Do đó kết luận đúng là **“SoA đáng kiểm tra khi dữ liệu có thể được giữ dạng cột và tái sử dụng; không nên chuyển layout cho mỗi lần chỉ quét một lượt nếu chi phí conversion vượt lợi ích”**.

### Chuyển đổi đơn vị để so đúng work unit

Nếu một operation quét N slot và JMH báo `t_{\mu s}` µs/op:

\[
\text{slots/s}=\frac{N}{t_{\mu s}\times10^{-6}}.
\]

Đây là **số slot được duyệt mỗi giây**, không phải số entity active xử lý mỗi giây, không phải request/s production. Nếu cần `active entity/s`, dùng **số active thực tế** thay cho N; với pattern hashed, density chính xác có thể hơi khác 50% ở N hữu hạn.

### Sai lầm khi diễn giải

- Không gọi `Score Error` là độ trễ p99; JMH dùng nó để diễn đạt sai số/độ tin cậy theo phương pháp của harness.
- Không tính “nhanh hơn 25%” bằng `(100-75)/75` rồi gọi là giảm thời gian 25%: đó là **33,3% nhiều operations/s hơn** trong ví dụ, khác với **25% giảm time/op**.
- Không so `avgt µs/op` với một bảng `thrpt ops/s` mà không đổi đơn vị.
- Không xem **một iteration** là một request hoàn chỉnh của dịch vụ.
- Không cộng/trung bình các kết quả ở các N khác nhau thành một “điểm hiệu năng chung” nếu không có trọng số theo workload sản phẩm.

## 10. Đo allocation với `-prof gc`

JMH có GC profiler cung cấp các metric liên quan đến GC và cấp phát khi runtime hỗ trợ. Chạy một cấu hình nhỏ của ba benchmark:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 2 -wi 3 -i 5 -w 1s -r 1s -t 1 \
  -p n=65536 -p activePercent=50 -p pattern=hashed \
  -prof gc
```

**PowerShell:**

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 2 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -prof gc
```

Những metric thường gặp (tùy runtime và phiên bản JMH):

| Metric | Đơn vị thường dùng | Ý nghĩa |
|---|---|---|
| `gc.alloc.rate.norm` | **B/op** | Bytes cấp phát chuẩn hóa trên một lần benchmark operation |
| `gc.alloc.rate` | MB/sec theo công cụ | Tốc độ cấp phát ước tính |
| `gc.count` | Số sự kiện GC | Số lần GC trong phạm vi công cụ ghi nhận |
| `gc.time` | ms | Thời gian GC được công cụ ghi nhận |

**Đừng suy từ `gc.count=0` trong một run ngắn rằng không có allocation.** Garbage collector có thể chưa cần chạy dù chương trình đã cấp phát nhiều byte. `gc.alloc.rate.norm` phản ánh phép đo runtime/thread allocation có điều kiện; công cụ có thể báo N/A nếu không được hỗ trợ, hoặc có một ít overhead của harness.

### Kỳ vọng định tính

- `scanAoS`, `scanSoA`: dữ liệu đã được cấp ở `@Setup(Level.Trial)`, nên kernel **có cơ hội** không cấp phát mỗi invocation. Đó là **giả thuyết** cần đọc metric.
- `convertThenScan`: `toColumns` tạo một object chứa nhiều mảng và copy field. Nếu các mảng thực sự được materialize, `B/op` dự kiến **cao hơn** kernel-only.
- `-prof gc` **không nói** object nào được giữ lại, vì sao GC xảy ra ở thời điểm cụ thể hoặc quá trình nhập/xuất dữ liệu của ứng dụng thực.

### Ước lượng payload tối thiểu của SoA

Mỗi entity có:

```text
long id            = 8 bytes
double x,y,vx,vy   = 4 × 8 = 32 bytes
byte active        = 1 byte
int category/health= 2 × 4 = 8 bytes
----------------------------------
Payload các cột   = 49 bytes/slot
```

Với `N=65536`:

\[
49\times65\,536=3\,211\,264\;\text{bytes}
\approx3{,}0625\;\text{MiB}.
\]

Đây chỉ là **payload nguyên thủy** của mảng, không tính header/array alignment, object `Columns`, allocation của harness/GC hoặc live data đang tồn tại. `gc.alloc.rate.norm` của `convertThenScan` **không bắt buộc bằng chính xác 49N**, vì JIT/escape analysis và runtime allocation có thể khác mô hình code nguồn. Nếu phép đo khác biệt đáng kể, hãy dùng JFR hoặc profiler để tìm nguyên nhân thay vì tự gán kết quả.

## 11. JFR trả lời câu hỏi nào trong lab?

JFR là recording theo sự kiện, giúp tìm **đầu mối**:

| Câu hỏi | Tín hiệu JFR có thể xem | Giới hạn quan trọng |
|---|---|---|
| CPU đang bận ở đâu? | Execution/CPU samples và call stacks khi được bật | Sampling, JIT inlining, stack visibility |
| Có churn allocation không? | Object allocation sample, loại class, stack | Sampling không liệt kê đầy đủ từng object |
| GC có ảnh hưởng? | GC events, pause, heap summaries khi thu | Thời gian GC của một recording không tự phân bổ chính xác cho từng operation |
| Có nhiều thread/scheduling? | Thread events nếu được cấu hình | Không trực tiếp là p99 request |
| Có nhu cầu giữ object lâu? | Kết hợp heap analysis, live set, GC và allocation profiles | Allocation sample **không** là retained heap size |

**JFR không mặc định đo L1/LLC cache misses hay bandwidth DRAM**. Nếu muốn các counter phần cứng, phải dùng profiler/PMU hỗ trợ và xác minh đúng sự kiện, quyền truy cập. Không suy ra “SoA giảm cache misses 40%” chỉ từ một recording JFR có ít allocation samples.

### Chọn recording “profile” hay “default”?

JDK thường cung cấp cấu hình `default` (ưu tiên overhead thấp) và `profile` (nhiều thông tin profiling hơn, overhead có thể tăng). Lab dùng `settings=profile` cho **đợt chẩn đoán**, sau đó nên chạy JMH timing **không bật JFR** để quyết định cuối. Event availability và tần suất sampling còn tùy JDK, bản build và file JFC.

Một recording có các sự kiện `jdk.ObjectAllocationSample` giúp tìm nơi cấp phát **tương đối**; nó không thay cho `B/op` từ `-prof gc` hoặc một profiler allocation đầy đủ. Nếu event không được thu, hãy ghi **không có dữ liệu**, không đặt “allocation=0”.

## 12. Thu JFR cho AoS và SoA trong JVM fork của JMH

Để giảm việc ghi đè recording, lab thu **hai lần riêng biệt**, mỗi lần `-f 1` và một tên file khác. Tùy chọn JMH `-jvmArgsAppend` chuyển JVM arguments tới **forked benchmark JVM**. Điều này quan trọng vì nếu bật JFR ở process khởi động JMH nhưng benchmark lại chạy trong fork, recording có thể không chứa workload mong muốn.

### 12.1. Ghi AoS

Trong thư mục gốc dự án, chạy lệnh một dòng:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanAoS" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-aos.jfr,settings=profile,dumponexit=true"
```

### 12.2. Ghi SoA

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanSoA" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-soa.jfr,settings=profile,dumponexit=true"
```

### 12.3. Ghi conversion + scan

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.convertThenScan" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-convert.jfr,settings=profile,dumponexit=true"
```

**Đây là lệnh mẫu, không phải recording đã được tạo trong cuộc hội thoại.** Với một JVM fork duy nhất mỗi lần và các tên file tách biệt, việc phân biệt baseline/candidate dễ hơn. Nếu muốn ghi nhiều fork, cần **tên file riêng cho từng fork** hoặc cơ chế recording do profiler quản lý; không để tất cả fork cùng ghi một đường dẫn.

### Vì sao phải quan tâm JMH fork?

```text
Shell
  |
  v
JMH launcher (chọn benchmark và điều phối)
  |
  +--> Forked JVM #1: @Setup → warm-up → measure → exit
            |
            +--> JFR recording (khi truyền JVM flag qua fork)

Không nên đọc recording của launcher rồi coi đó là code hot.
```

Recording trên bao gồm **startup, setup, warm-up và measurement**, không tự cô lập riêng các measurement iterations. Nếu một lần `@Setup` cấp phát rất nhiều Row/Columns, JFR có thể ghi allocation của pha setup. Cần đọc timeline, phase và stack khi có; không dùng tổng allocation events của recording để suy ra chính xác `bytes/op` của hot loop.

### Quyền và môi trường

JFR đi kèm nhiều bản phân phối OpenJDK 17+, nhưng **tool/flag có thể bị hạn chế** trong môi trường quản trị, container hoặc runtime tùy chỉnh. Nếu không tạo được recording, xác minh JVM `java -version`, quyền ghi file, dung lượng đĩa và thông báo lỗi; không tự giả định số liệu đã được thu.

## 13. Đọc recording bằng `jfr` CLI

JDK có chương trình `jfr` để kiểm tra tệp ghi. Sau khi JMH fork hoàn thành và file đã được tạo:

```bash
jfr summary recording-aos.jfr
jfr summary recording-soa.jfr
jfr summary recording-convert.jfr
```

`jfr summary` cho biết event types và số event được ghi trong recording, giúp xác minh **recording có dữ liệu** trước khi diễn giải. Một event không xuất hiện có thể vì cấu hình không bật nó, ít hoạt động, sampling không bắt được hoặc runtime không hỗ trợ; **không kết luận “không xảy ra”** chỉ vì không thấy một dòng.

### Xem các event thường có ích

```bash
jfr print --events jdk.GarbageCollection,jdk.CPULoad \
  recording-aos.jfr

jfr print --events jdk.ObjectAllocationSample \
  recording-convert.jfr
```

**PowerShell một dòng**, ví dụ:

```powershell
jfr print --events jdk.ObjectAllocationSample recording-convert.jfr
```

Khi recording có nhiều event, lệnh `jfr print` có thể xuất rất nhiều text; bạn có thể chỉ xem phần cần thiết bằng CLI, xuất sang file riêng hoặc dùng **Java Mission Control (JMC)** nếu có cài đặt và phù hợp môi trường. Để xuất JSON phục vụ phân tích:

```powershell
jfr print --json --events jdk.ObjectAllocationSample recording-convert.jfr > recording-convert-allocation.json
```

Tệp JSON này là **log chẩn đoán của người học**, không phải output được tạo sẵn trong module. Cần chú ý retention và dữ liệu nhạy cảm nếu dùng JFR cho ứng dụng thật; **không tự gửi recording production chứa thông tin nội bộ** lên dịch vụ ngoài.

### Bảng quan sát nên ghi

| File | Event cần kiểm | Câu hỏi |
|---|---|---|
| `recording-aos.jfr` | CPU/GC/allocation samples | Có workload nào ngoài scan chi phối recording không? |
| `recording-soa.jfr` | CPU/GC/allocation samples | Có hoạt động setup hay GC khác baseline không? |
| `recording-convert.jfr` | Allocation samples và GC | Stack nào tạo các mảng `double[]`/`long[]`/`byte[]`/`int[]`? |

**Không suy từ số lượng ObjectAllocationSample events rằng candidate đã cấp phát đúng từng ấy object.** Sampling có thể chỉ ghi một tập con đại diện; weight/sampling configuration quyết định cách ước lượng. Muốn so `bytes/op`, tham khảo thêm số đo JMH `gc.alloc.rate.norm` trong phép đo phù hợp.

## 14. JFR allocation: phân biệt “object được tạo” với “bộ nhớ còn sống”

Hai biểu diễn có thể có hình ảnh allocation khác nhau:

- **AoS:** trong `@Setup`, `generateRows` cấp `Row[]` và từng `Row`. Nhưng `scanAoS` lặp trên dữ liệu đã có, nên chưa chắc tạo allocation mỗi operation.
- **SoA:** trong `@Setup`, quá trình sinh `Row[]` tạm và `toColumns` tạo các primitive arrays. Khi `@Setup` kết thúc, AoS tạm **đủ điều kiện** được GC nhưng không nhất thiết GC đã chạy ngay.
- **convertThenScan:** `toColumns` chạy trong **mỗi benchmark invocation**; việc tạo nhiều primitive arrays có thể xuất hiện nổi bật trong allocation samples.

Đừng giải thích allocation ở `@Setup` của SoA là allocation của `scanSoA`. Ngược lại, không thấy allocation sample trong `scanAoS` **không chứng minh** toàn request AoS không cấp phát khi parse/serialize.

### Allocation, retained heap và RSS khác nhau

| Metric | Ý nghĩa | Phép đo phù hợp |
|---|---|---|
| Allocated bytes/op | Tổng byte mới cấp trong một operation được đo | `-prof gc`/allocation profiler nếu hỗ trợ |
| Object allocation samples | Những chỗ cấp phát được sampling nhìn thấy | JFR allocation events |
| Heap used/live set | Đối tượng đang được runtime giữ tại một thời điểm | GC/heap tools, snapshots |
| RSS | Resident memory của process theo OS | OS/container/process metrics |
| Peak RSS | Đỉnh resident quan sát trong khoảng | OS/cgroup monitoring với phương pháp lấy mẫu phù hợp |

Một object pool có thể làm `B/op` giảm nhưng giữ nhiều RAM. Một layout có một lần cấp phát lớn tại setup có thể dùng ít allocation ở steady state nhưng tăng footprint; bản chất của lab là **cân nhắc nhiều metric**, không tối thiểu số object ở mọi nơi.

## 15. JFR CPU samples và JIT: đọc tín hiệu theo ngữ cảnh

JFR có thể ghi execution/CPU samples nếu chúng được bật; stack trace và cách phân nhóm method giúp thấy hot path đang ở đâu. Tuy nhiên:

- **Sampling** không cung cấp thời gian chính xác của từng instruction.
- **Inlining** có thể khiến source method không xuất hiện độc lập như mong đợi.
- **JIT compilation, class loading, GC, allocation trong setup** có thể xuất hiện trong recording.
- Một benchmark chạy rất nhanh có thể ít samples; cần nhiều workload và thời gian đo thích hợp.
- Việc bật JFR profile cũng thay đổi overhead/timing, nên **không dùng timing của recording như phép đo cuối duy nhất**.

### Ghi nhật ký quan sát

Mẫu để người học điền sau khi mở recording:

```text
File: recording-soa.jfr
JDK + settings: <phiên bản, profile JFC>
Events hiện hữu: <tên và số lượng>
Hot stack(s): <...>
GC events: <...>
Allocation samples by class/stack: <...>
Pha xuất hiện: setup / warm-up / measure / shutdown / chưa xác định
Giới hạn: <sampling, missing stacks, mixed phases>
```

Đừng bịa CPU event hoặc allocation stack nếu chúng không xuất hiện. **JFR là bằng chứng điều tra**, không phải bảng “AoS luôn X misses, SoA luôn Y misses”.

## 16. JMH và JFR có thể cho kết luận khác nhau không?

Có, nhưng thường vì chúng trả lời **hai câu hỏi khác nhau**.

Ví dụ giả định:

1. JMH `scanSoA` nhỏ hơn `scanAoS` về µs/op.
2. `-prof gc` cho hai hot scans gần 0 B/op.
3. JFR `recording-soa.jfr` thấy nhiều allocation của `Row[]` trong setup, trong khi `recording-aos.jfr` cũng thấy `Row` từ setup.
4. JFR `recording-convert.jfr` thấy nhiều allocation của các mảng primitive khi scan+convert.

Không có mâu thuẫn: **JFR recording chứa nhiều pha hơn benchmark timing**, còn `-prof gc` đo allocation trên mỗi benchmark operation. Nếu không phân đoạn pha, “SoA phân bổ nhiều hơn trong JFR” có thể chỉ nói về dữ liệu được xây ở `@Setup`.

### Quy tắc đối chiếu

| Nếu quan sát... | Đừng kết luận vội... | Hãy làm... |
|---|---|---|
| SoA ít µs/op hơn | Tất cả request nhanh hơn | Đo conversion và end-to-end |
| JFR có nhiều `double[]` allocations | SoA kernel cấp phát ở mỗi loop | Xem stack/phase và `B/op` |
| Không thấy GC event | Không có allocation | Xem allocation rate và recording duration |
| JFR samples ít | Không có hotspot | Tăng dữ liệu mẫu/kiểm tra settings |
| JMH error bars overlap | Hai phương án chắc chắn bằng nhau | Tăng independent forks, xem size effect |
| JMH khác khi bật JFR | Benchmark không đáng tin | Xem profiling overhead, so timing không profiler |

**Chạy một benchmark cho timing và một đợt profiling để giải thích** thường là cách đơn giản và an toàn hơn việc cố diễn giải tất cả kết quả từ một recording JFR duy nhất.

## 17. Tránh kết luận “SoA chắc chắn cache-friendly hơn” chỉ từ allocation

JMH và JFR như dùng trong lab này **không đo trực tiếp L1D/LLC cache misses hay DRAM bandwidth**. Một vòng quét SoA nhanh hơn có thể liên quan locality, nhưng cũng có thể liên quan:

- Ít dereference/reference loads hơn.
- JIT inlining và instruction mix khác.
- Branch prediction khác do compiler xử lý khác.
- Loop optimization, range-check elimination hoặc vectorization.
- Cache/TLB, GC, heap layout và CPU frequency.
- Nhiễu môi trường, CPU scheduler, NUMA, fork-to-fork variability.

Nếu cần xác định microarchitectural cause, có thể dùng **Linux perf, async-profiler với hardware events hoặc công cụ CPU vendor** khi hỗ trợ. Nhưng phải:

1. Kiểm tra CPU/OS, quyền PMU và event semantics.
2. Đếm đúng event (L1 load misses? LLC demand misses?).
3. Chuẩn hóa theo `misses/record` hoặc MPKI trên **cùng phạm vi đo**.
4. Ghi multiplexing/time enabled/running.
5. Không dùng một event tổng quát để tính trực tiếp DRAM bandwidth.

**Lab này thành công ngay cả khi không có hardware counters.** Dữ liệu timing và allocation/GC cũng có thể đủ để quyết định một layout có lợi cho workload nào, miễn kết luận được giới hạn đúng phạm vi.

## 18. Thử working set và density: mở rộng phương pháp

Một thay đổi layout thường **không thắng/thua đồng đều theo N**:

```text
N nhỏ:
  Dữ liệu có thể nằm trong cache, overhead vòng lặp và JIT đáng kể.

N trung bình:
  Chênh lệch dereference, object shape và locality có thể rõ hơn.

N lớn:
  Working set, băng thông bộ nhớ, TLB và GC có thể chi phối.
```

Đây chỉ là mô hình định hướng, không biết cache size chính xác của máy. Nên lập bảng **time/op hoặc slots/s theo N**, giữ layout và workload tương ứng; tránh giả định ranh giới một cấp cache từ N đơn lẻ.

### Pattern và active density

Trong lab:

- `periodic` dùng một pattern xác định theo chỉ số.
- `hashed` dùng phép trộn bit cố định rồi lấy bucket.
- `activePercent=10/50/90` kiểm soát tỷ lệ active mục tiêu.

Khi so hai pattern, phải đo **K thực tế** vì với N hữu hạn, tỷ lệ 50% chỉ là mục tiêu gần đúng. Branch predictor có thể học pattern có quy luật; hashed khó dự đoán hơn ở một số cấu hình, **nhưng không bảo đảm** kết quả như vậy trên mọi CPU/JIT.

Mục tiêu của lab là kiểm chứng: **việc có cùng N nhưng K/N và trật tự mask khác có làm tỉ lệ AoS/SoA đổi không?** Đừng chỉ chốt một dữ liệu random do ngẫu nhiên thuận lợi cho phương án cần quảng bá.

## 19. Một ví dụ tính điểm hòa vốn theo số lần tái sử dụng

Tách các chi phí:

\[
T_{\mathrm{AoS}}(k)=kT_{\mathrm{scan,AoS}},
\]

\[
T_{\mathrm{SoA}}(k)=T_{\mathrm{convert}}+
kT_{\mathrm{scan,SoA}}+T_{\mathrm{export}}.
\]

Với số liệu **giả định hoàn toàn**:

| Chi phí | Số giả định |
|---|---:|
| Scan AoS một lượt | 110 µs |
| Scan SoA một lượt | 85 µs |
| Convert AoS→SoA một lần | 155 µs |
| Export cuối | 0 µs, chỉ để đơn giản hóa mô hình |

SoA hòa vốn khi:

\[
155+85k<110k
\iff k>6{,}2.
\]

Với `k` nguyên, từ `k=7` trở lên mô hình dự báo SoA nhanh hơn. Nhưng nếu export cần 70 µs hoặc dữ liệu phải chuyển lại mỗi tick, điểm hòa vốn sẽ thay đổi.

**Không lấy con số giả định làm kết quả JMH.** Người học nên dùng score của mình để ước lượng `T_{\mathrm{scan}}` và `T_{\mathrm{convert}} \approx T_{\mathrm{convertThenScan}}-T_{\mathrm{scanSoA}}`, nhưng đây chỉ là hiệu các số đo có nhiễu và có thể khác khi benchmark riêng; khi cần kết luận, thiết kế **phép đo tổng k lượt và output thực** sẽ đáng tin hơn.

### Câu hỏi bonus: bảo trì

Nếu SoA chỉ thắng khi k≥7 nhưng code production hầu hết request chỉ scan một lần, có đáng thêm lớp đồng bộ cột, mapping ID↔offset và buffer ownership không? Có thể **không**. Một phần nhỏ của hệ thống với k rất lớn có thể vẫn đáng tối ưu riêng.

## 20. Đọc kết quả bằng một bảng so sánh có thể tái lập

Đừng chỉ chụp một ảnh terminal. Ghi từng nhóm:

| Cột báo cáo | Giá trị cần lưu |
|---|---|
| `benchmark` | Tên phương thức JMH |
| `n` | Số entity/operation |
| `activePercent` | Tỷ lệ mục tiêu và K thực tế nếu được tính |
| `pattern` | periodic hay hashed; seed/quy tắc sinh |
| `mode` | avgt |
| `score` | Giá trị trung bình theo JMH |
| `scoreUnit` | µs/op |
| `scoreError` | Thông tin sai số JMH báo |
| `forks/iterations` | Số JVM fork và số vòng warm-up/measurement |
| `B/op` | Metric `gc.alloc.rate.norm` nếu có |
| `JFR` | Tên recording dùng khi điều tra |
| `JDK/CPU/OS` | Nền tảng thực thi |
| `correctness` | PASS/FAIL và loại oracle |

Ví dụ **dạng bảng trống cho người học điền**, không bịa kết quả:

| N | Active | Pattern | AoS (µs/op) | SoA (µs/op) | Convert+scan (µs/op) | B/op convert |
|---:|---:|---|---:|---:|---:|---:|
| 4096 | 50% | hashed | ... | ... | ... | ... |
| 65536 | 50% | hashed | ... | ... | ... | ... |
| 262144 | 10% | hashed | ... | ... | ... | ... |
| 262144 | 50% | hashed | ... | ... | ... | ... |
| 262144 | 90% | hashed | ... | ... | ... | ... |
| 262144 | 50% | periodic | ... | ... | ... | ... |

**Không lấy median của ba JMH scores để gọi là p50 request latency**: chúng mô tả khác nhau. Score là thống kê benchmark operations theo cấu hình JMH, còn p50/p95/p99 end-to-end cần instrument request từ lúc đến đến khi hoàn tất.

### Ghi mã nguồn và môi trường

Nếu chương trình sau này thay đổi `Row` hoặc số field cột, kết quả cũ không còn so trực tiếp được. Vì thế lưu code revision/tag, POM, JMH command, JSON output, JFR files và phần giải thích. Với dữ liệu sản xuất, cần chú ý quyền lưu, mã hóa và thời hạn retention.

## 21. Tính đúng là điều kiện tiên quyết, kể cả trong lab performance

Mặc dù lab sử dụng fixture sinh từ code, người học vẫn cần nghĩ tới các lỗi khi tích hợp layout vào hệ thống:

| Tình huống | Lỗi có thể gặp | Test thích hợp |
|---|---|---|
| N=0 | Truy cập phần tử đầu, chia 0 | Empty input, output trung lập |
| N=1, inactive | Tính trên NaN sentinel | Expected sum=0 |
| Active có value=0 | Nhầm 0 là missing | Golden active-zero |
| Các cột lệch N | Index sai/đọc nhầm | Reject tại trusted boundary |
| ID lớn | Tràn `int` hoặc cắt số | Long/persistent mapping theo domain |
| Hoán vị cột | Gắn vị trí của entity khác | Compare theo ID, không chỉ checksum |
| Float32 thay double | Sai độ chính xác | Tolerance contract và test tích lũy |
| Thay reduction order | Rounding khác | Hợp đồng exact/approx rõ |
| Buffer reuse | Đọc dữ liệu vừa bị ghi đè | Snapshot/lease tests |
| ECS swap-remove | Stale dense offset | Generation/world ID tests |
| Parallel scatter | Hai worker ghi cùng range | Prefix/barrier/no-overlap checks |

### Một mở rộng đáng làm

Thêm một phiên bản `scanMasked`:

```java
// Chỉ là ý tưởng phản ví dụ, KHÔNG tương đương với kernel gốc:
// double sum = 0;
// for (int i = 0; i < c.active.length; i++) {
//     sum += ((c.x[i] + c.vx[i] * DT)
//           + (c.y[i] + c.vy[i] * DT)) * c.active[i];
// }
```

Với dữ liệu inactive có `NaN`, `NaN*0` vẫn là `NaN`, làm hỏng tổng. Nếu biến thể “branchless” nhanh hơn nhưng sai, **không đưa nó vào báo cáo lựa chọn tối ưu**. Đừng sửa test bằng cách thay sentinel để che lỗi trừ khi đó là một **thay đổi hợp đồng dữ liệu** đã được duyệt.

## 22. Vì sao JMH phải dùng `@State` và `@Setup` đúng?

Một microbenchmark tự viết dễ trộn:

```java
long start = System.nanoTime();
Row[] data = generateRows(n, percent, pattern);
double result = scanRows(data);
long elapsed = System.nanoTime() - start;
```

Đường đó đo cả **fixture creation**, không phải riêng hot scan. Nó có thể là phép đo hữu ích nếu product thật tạo input mỗi operation, nhưng không so được với một benchmark chỉ scan SoA đã tồn tại.

JMH phân chia:

```text
JVM fork:
   @Setup(Level.Trial)
      └── tạo fixture và xác minh kết quả
   Warm-up iterations
      └── gọi @Benchmark nhiều lần
   Measurement iterations
      └── gọi @Benchmark nhiều lần, thu timing
   @TearDown (nếu có)
      └── giải phóng tài nguyên theo thiết kế
```

Trong lab, không để `generateRows` chạy trong `scanAoS` hay `scanSoA`. Nó **có chủ đích** chạy trong `convertThenScan` ở phần `toColumns` vì biến thể ấy trả lời câu hỏi chi phí chuyển layout.

### `@State(Scope.Thread)` so với `@State(Scope.Benchmark)`

- `Scope.Thread`: mỗi thread có một instance state riêng. Hữu ích khi muốn tránh chia sẻ mutable input.
- `Scope.Benchmark`: một state có thể được nhiều benchmark threads chia sẻ. Nó phù hợp một số workload read-only hoặc contention test được thiết kế rõ.

Nếu tăng `-t` và chuyển sang state dùng chung để đo throughput đa thread, phải xét **read/write ownership, NUMA, GC và memory bandwidth**. Không dùng kết quả đó so trực tiếp với single-thread latency nếu chưa đổi nhãn mục tiêu.

## 23. Tại sao “không có allocation trong source” chưa chứng minh 0 B/op?

Một method có thể không chứa từ khóa `new` nhưng vẫn tạo các object tạm qua:

- Autoboxing, stream API, iterator, lambda capture.
- String concatenation/formatting.
- Conversion các kiểu.
- Exception/tracing trong đường nóng.
- Các helper được gọi bên trong.

Ngược lại, source có `new` nhưng JIT có thể loại bỏ allocation trong những trường hợp object không escape. Vì vậy `gc.alloc.rate.norm` và allocation profile là **bằng chứng đo runtime**, không phải kết quả đếm số `new` trong Java.

### Trường hợp `convertThenScan`

`toColumns` tạo:

```text
Columns object
 long[] ids
 double[] x
 double[] y
 double[] vx
 double[] vy
 byte[] active
 int[] category
 int[] health
```

Điều ta muốn kiểm tra là: **mỗi operation có thật sự materialize các mảng hay không, tốn khoảng bao nhiêu bytes, có GC pressure và thời gian vượt `scanAoS` không?** Việc dùng `Blackhole.consume(copied)` cho JMH quan sát dữ liệu được chuyển đổi, giúp giảm tối ưu hóa loại bỏ công việc không được dùng, nhưng **không tạo ra chứng cứ tuyệt đối về allocations**.

Nếu muốn so phương án không cần các trường lạnh, thay đổi schema của các cột một cách công khai và đo lại; đừng bỏ copy của `category/health` trong một phương án rồi gọi hai phiên bản là tương đương khi ứng dụng còn cần các field đó.

## 24. Mở rộng dùng JFR trên ứng dụng thực thay vì chỉ JMH

JMH giúp so một kernel. Khi đưa layout vào ứng dụng thật, cần quan sát theo pha:

```mermaid
flowchart LR
    A["Load/parse dữ liệu thật"] --> B["Validate schema + ID"]
    B --> C["Materialize AoS/SoA"]
    C --> D["K lần scan/update"]
    D --> E["Materialize output"]
    E --> F["Commit / response"]
    F --> G["End-to-end latency và success rate"]
```

Đo thêm:

- Thời gian chuyển đổi/serialization (nếu chạy mỗi request).
- Throughput thành công (records/s, requests/s hoặc ticks/s, theo work unit).
- p50/p95/p99 latency **từ đúng điểm bắt đầu đến hoàn thành**.
- Errors, timeout, retries, backlog, queue wait và rejected work.
- Allocation rate, GC pause và peak RSS.
- Memory giữ sau tải đỉnh, đặc biệt khi có pool hoặc double buffering.
- Tính đúng theo **entity ID và tất cả field**, không chỉ tổng.

**Một recording JFR trên process ứng dụng thực có thể chứa dữ liệu nhạy cảm hoặc stack/tham số nội bộ**. Chỉ thu và chia sẻ theo quyền, chính sách của tổ chức; tránh gửi file ra nơi không được phép.

### Không dùng JFR để suy ra trực tiếp p99

Một CPU sample có thời lượng hoặc tỷ lệ “busy” không giống latency của request. Để đo end-to-end p99, cần tracing/histogram trên mỗi request hoặc phép load test được thiết kế có mô hình arrival thích hợp. Nếu request timeout không nằm trong histogram thành công, một p99 nhỏ có thể che đi tỷ lệ lỗi tăng.

## 25. Những nhiễu cần ghi khi benchmark trên JVM

| Nhiễu | Dấu hiệu | Phòng tránh/ghi nhận |
|---|---|---|
| JIT warm-up/tiering | Run đầu chậm hơn | Warm-up đủ, nhiều forks, không trộn cold/warm |
| GC trong measurement | Spike/variability | `-prof gc`, JFR, heap budget và nhiều runs |
| Heap size/GC khác | B/op và thời gian khác | Ghi `-Xms`/`-Xmx`/GC flags, giữ ổn định |
| CPU turbo/throttle | Clock/time biến thiên | Máy ít tải, power profile, lặp lại |
| Background processes | Score dao động | Cô lập hoặc ghi load nền |
| Cache working set | N nhỏ/chạy lặp rất nhanh | Thử nhiều N và hot/cold-cache patterns |
| Page faults/NUMA | Run khác core/node khác | Xem placement và profile khi cần |
| JMH fork không giống production | So được kernel nhưng không end-to-end | Thử trên ứng dụng/traffic đại diện |
| JFR overhead | Timing thay khi bật recording | So timing không JFR; profile riêng |
| JIT loại công việc | Score “quá đẹp” bất thường | Quan sát output, Blackhole, golden tests |

### Không ép GC ở mỗi operation để “đo công bằng”

Ép `System.gc()` hay giảm heap quá nhỏ nhằm tạo nhiều GC có thể thay đổi đáng kể workload. Đó chỉ là một thí nghiệm **GC stress** riêng, không đại diện workload thông thường nếu ứng dụng production không hoạt động như vậy. Nên đo trên cấu hình JVM hợp lý cho mục tiêu, rồi thử heap/GC sensitivity trong một bộ thí nghiệm bổ sung.

## 26. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm |
|---|---|---|
| `javac` không tồn tại | JRE thay vì JDK hoặc PATH sai | `javac -version`, JAVA_HOME |
| `mvn` không tồn tại | Maven chưa cài/không nằm trên PATH | `mvn -version` |
| JMH không liệt kê methods | Annotation processor không chạy/đường package sai | Xem Maven build log, `META-INF/BenchmarkList` |
| `no main manifest attribute` | Shade/manifest chưa cấu hình đúng | Kiểm tra plugin và jar được tạo |
| `NoClassDefFoundError` | Dependencies không được đóng vào jar | Kiểm tra shaded jar và dependency tree |
| `@Setup` báo AssertionError | Fixture/columns/kết quả không tương đương | Sửa correctness, không bỏ assert |
| `-p` không nhận tham số | Sai tên `@Param` hoặc cấu hình JMH | `java -jar ... -h` và code annotation |
| `-prof gc` thiếu metric | Runtime thiếu hỗ trợ/profiler không khả dụng | Ghi N/A; kiểm tra phiên bản JDK/JMH |
| Không có `.jfr` | JVM flag không vào fork, không có quyền ghi, fork lỗi | Dùng `-jvmArgsAppend`, `-f 1`, log JVM, đường dẫn |
| `jfr summary` không thấy allocation | Event không bật/ít mẫu | Xem settings, recording timeline, không suy zero |
| JFR chỉ thấy setup/JIT | Recording gồm nhiều pha | Xem stack/timeline, tăng tỷ trọng hot work |
| Output JMH thay đổi nhiều | JIT, CPU scheduling, thermal, GC hoặc N quá nhỏ | Nhiều forks, giảm nhiễu, đo lại |
| SoA score nhỏ nhưng convert lớn | Copy/memory allocation chi phối | Tính amortization, tránh conversion mỗi request |
| Peak RSS quá cao | Hai layout cùng giữ, pool, setup GC chưa thu | Profile memory và lifetime; không suy từ B/op |

### Một tình huống sai kết luận điển hình

JMH `scanSoA` nhanh hơn `scanAoS` 15%, nhưng `convertThenScan` chậm hơn AoS hai lần. Nhóm vẫn tuyên bố “nên thay mọi DTO bằng SoA”. Đây là **ngoại suy không được chứng minh**. Câu hỏi cần đặt là: **production dữ liệu đã ở layout nào, được quét mấy lần, có phải xuất object lại không, và chi phí bảo trì thêm có đáng không?**

## 27. Bài mở rộng quan trọng: cùng dữ liệu được quét k lần

Một điểm yếu của benchmark một lượt là chưa phản ánh workload **simulation cập nhật nhiều tick trên cùng dữ liệu**. Nếu production có thể giữ các cột SoA qua k lượt, conversion chỉ phát sinh **một lần**.

Người học có thể thêm ba method sau **bên trong class `LayoutBenchmark`**, bên cạnh ba method `@Benchmark` ban đầu:

```java
@Benchmark
public double tenScansAoS(AoSState state) {
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanRows(state.rows);
    }
    return checksum;
}

@Benchmark
public double tenScansSoA(SoAState state) {
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanColumns(state.columns);
    }
    return checksum;
}

@Benchmark
public double convertThenTenScans(
    AoSState state, Blackhole bh
) {
    Columns copy = toColumns(state.rows);
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanColumns(copy);
    }
    bh.consume(copy);
    return checksum;
}
```

**Lưu ý giới hạn:** đây là **10 lượt scan cộng một tổng**, không phải một simulation cập nhật trạng thái qua 10 tick. Nếu thuật toán production mỗi tick thay đổi tọa độ, phải thiết kế input/output cập nhật, ownership/double-buffer và validation phù hợp; không dùng benchmark read-only để suy luận về write-heavy workload.

### Đo trên cùng N/density/pattern

Sau khi build lại, so:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*(tenScans|TenScans).*" -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed
```

Regex trong lệnh đã bao gồm cả `tenScans...` và `...TenScans...` vì JMH benchmark name phân biệt hoa/thường. Dùng `-l` để kiểm tra những tên benchmark thực tế trước khi chạy; nếu các tên bạn đặt khác ví dụ, cập nhật filter cho đúng.

Điểm đo mỗi operation nay là **10 scans**, nên phải so **µs/10 scans** giữa ba phương án. Không lấy trực tiếp score này so với **µs/1 scan** từ benchmark cũ mà quên thay work unit. Nếu muốn ước tính thời gian trung bình của một lượt trong nhóm 10, chia score cho 10, nhưng còn chi phí vòng ngoài và JIT; quyết định end-to-end nên dùng nguyên cả group.

### Kết quả nên trình bày

| Phương án | Điểm đo | Ý nghĩa |
|---|---|---|
| `tenScansAoS` | tA, µs/10 scans | Đường baseline trên object đã có |
| `tenScansSoA` | tS, µs/10 scans | Dữ liệu đã ở dạng cột trước nhóm scan |
| `convertThenTenScans` | tC, µs/(convert+10 scans) | Chuyển một lần rồi tái sử dụng k lượt |

Nếu `tC < tA` ở một số N/density, đó là bằng chứng SoA **có thể** đáng giá với workload **có tái sử dụng 10 lượt**. Nếu `tC > tA`, không có lý do tổng quát để ép mọi request qua SoA chỉ nhờ kernel-only score.

## 28. Tăng thread count: câu hỏi mới, phải đổi cách diễn giải

Sau single-thread, có thể thử:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanSoA" -f 2 -wi 3 -i 5 -w 1s -r 1s -t 2 -p n=65536 -p activePercent=50 -p pattern=hashed
```

Vì `@State(Scope.Thread)`, mỗi thread **sở hữu bộ cột riêng**. Đây là phép thử **nhiều thread cùng quét các dataset riêng**, không phải song song xử lý **một dataset chung** theo các partition. Kết quả có thể bị giới hạn bởi CPU/memory bandwidth, GC, CPU scheduling hoặc NUMA.

**Không so đơn giản average time/op của một thread với throughput aggregate của hai thread**: cần nêu rõ mode, work unit và số thread. Với `Mode.AverageTime`, JMH vẫn báo thời gian mỗi benchmark invocation theo cấu hình của công cụ, nhưng tải và tranh tài nguyên đã thay đổi.

### Nếu muốn kiểm tra ECS/chunk parallelism

Cần thiết kế lab khác hoặc mở rộng có cấu trúc:

1. Partition ID/chunk thành các dải không chồng.
2. Mỗi worker chỉ đọc/ghi vùng có owner rõ.
3. Có barrier trước khi công bố kết quả.
4. So output với reference một thread theo contract.
5. Đo overhead scheduler/barrier và peak memory.

**Tăng thread count không tự chứng minh SoA có khả năng scale tốt** và không thay thế correctness testing khi dữ liệu được mutate.

## 29. Bài tập theo cấp độ: từ tái lập đến phân tích

### Bài tập A — Dựng dự án tối thiểu

Tạo cấu trúc `layout-lab`, POM và `LayoutBenchmark.java`, chạy `mvn clean package` và JMH `-l`.

> **Đạt:** JMH liệt kê ba benchmark, build không lỗi, JDK/Maven/JMH version được ghi. Nếu thất bại, báo nguyên nhân thực, không ghi “PASS” giả.

### Bài tập B — Kiểm tra đúng trên dữ liệu nhỏ

Chạy smoke test; giải thích vì sao golden có entity active đóng góp 0 và inactive field `NaN`.

> **Đạt:** mô tả được tại sao bỏ nhánh theo giá trị hoặc nhân mask 0 có thể làm sai kết quả. Kiểm tra N=0 và singleton.

### Bài tập C — So AoS và SoA ở N nhỏ

Chạy `N=4096, activePercent=50, pattern=hashed` với ít nhất hai JVM forks và lưu JSON.

> **Đạt:** bảng score ghi đúng µs/op, không suy từ kết quả nhỏ rằng SoA luôn thắng.

### Bài tập D — Thử working-set lớn

Chạy lại ở `N=262144` với cùng density và pattern.

> **Đạt:** so time/op **và** time/slot, giải thích vì sao N có thể làm kết quả thay đổi. Không gán chắc chắn nguyên nhân là cache khi thiếu PMU.

### Bài tập E — Mật độ sparse và dense

So `activePercent=10` và `activePercent=90` với N và pattern cố định.

> **Đạt:** phân biệt số slot duyệt với số entity active; nhận diện branch/read traffic có thể khác.

### Bài tập F — Thử pattern

So `periodic` và `hashed` ở `N=65536, activePercent=50`.

> **Đạt:** nói được vì sao branch predictability có thể khác; thừa nhận không chứng minh trực tiếp branch misses nếu chưa đo PMU.

### Bài tập G — Đo cấp phát bằng JMH

Chạy `-prof gc`, ghi `gc.alloc.rate.norm` cho ba benchmark.

> **Đạt:** nhận diện `convertThenScan` có chi phí materialization và giải thích vì sao `B/op` không bằng chênh lệch heap trước/sau.

### Bài tập H — Thu hai JFR recordings

Chạy một fork AoS và một fork SoA, mỗi fork có `-XX:StartFlightRecording` với filename khác nhau.

> **Đạt:** xác minh file tồn tại, `jfr summary` đọc được; ghi event nào xuất hiện và event nào không có.

### Bài tập I — Quan sát allocation stack trong JFR

Thu riêng `convertThenScan` và xem `jdk.ObjectAllocationSample` nếu có.

> **Đạt:** xác định được stack/type liên quan allocation **hoặc** báo vì sao sampling không có đủ dữ liệu. Không biến số event sample thành số object được cấp chính xác.

### Bài tập J — Phân biệt setup và hot loop

Trong recording SoA, tìm nơi `generateRows` và `toColumns` chạy; đối chiếu với `-prof gc` của `scanSoA`.

> **Đạt:** giải thích được vì sao setup có thể tạo object nhưng kernel-only `B/op` thấp.

### Bài tập K — Thêm k=10 lượt quét

Thêm ba benchmark `tenScansAoS`, `tenScansSoA`, `convertThenTenScans`, so trên cùng input.

> **Đạt:** nêu đúng work unit là 10 scans và tính điểm hòa vốn có điều kiện theo data reuse.

### Bài tập L — Tối ưu “sai nhưng nhanh”

Thử viết bản maskless sum lấy cả field inactive, hoặc bỏ record có value=0; **không benchmark để chọn triển khai**.

> **Đạt:** golden test hoặc differential test FAIL trước khi phép đo hiệu năng được dùng làm bằng chứng.

### Bài tập M — Quan sát GC với N lớn hơn

Tăng N theo ngân sách máy; giữ số run phù hợp, đo GC/allocation. Không ép JVM cấp bộ nhớ vô hạn.

> **Đạt:** ghi peak memory/heap/GC theo công cụ hiện có; tách logical payload bytes khỏi memory resident.

### Bài tập N — Review quyết định

Viết một đoạn quyết định 5–10 câu: khi nào AoS phù hợp, khi nào SoA có ích, và đâu là thiếu sót của lab hiện tại.

> **Đạt:** nhắc tới correctness, conversion amortization, time/op, B/op, JFR sampling, end-to-end và bảo trì.

### Bài tập O — Thiết kế test race/ownership

Giả định các cột SoA được đọc bởi một worker khác trong lúc owner cập nhật. Thiết kế test có barrier/double buffering.

> **Đạt:** định nghĩa thời điểm snapshot được công bố; không gọi một read-only benchmark là chứng cứ về thread safety.

### Bài tập P — Đề xuất bước triển khai production

Chọn một hot path thực tế, mô tả shadow/canary, error budget, p99, memory budget và kế hoạch rollback.

> **Đạt:** có stop conditions rõ và không nhân đôi side effects khi shadow. Nếu thay schema/precision, nêu khả năng rollback dữ liệu.

## 30. Những giả định khiến kết luận không còn áp dụng

Một benchmark có thể hợp lệ trên máy A nhưng kết luận không chuyển nguyên sang hệ B nếu:

- Hệ thật sử dụng **float32** thay double, làm đổi bandwidth/precision.
- Input của ứng dụng vốn đã là SoA hoặc columnar ở database, khác giả định ban đầu AoS.
- Dữ liệu có nhiều pointer relationships, object graph và string; fixture lab chỉ dùng primitive numbers.
- Kernel thực là **write-heavy**, trong khi lab chỉ quét read-only.
- System chỉ dùng ít field hay dùng hầu hết field của mỗi record.
- Active density và branch pattern khác fixture.
- Compiler/JVM phiên bản khác tối ưu vòng lặp khác.
- Object headers, compressed references, GC, NUMA và CPU cache khác.
- Hệ thật xử lý nhiều worker chia sẻ dữ liệu, có lock/barrier.
- Toàn request chủ yếu chờ DB/network, kernel chỉ chiếm phần nhỏ.

Do đó bài tập phải kết thúc bằng **giới hạn áp dụng** chứ không chỉ con số “SoA nhanh hơn x%”.

## 31. Mẫu báo cáo thí nghiệm để nộp

Mẫu dưới đây có thể được sao chép vào báo cáo của người học. Mọi dấu `<...>` phải thay bằng **kết quả thực của phép đo**, hoặc ghi rõ `NOT_MEASURED`; không tự điền số giả.

```text
LAB: Dùng JMH và JFR để kiểm chứng một thay đổi bố trí dữ liệu

Thông tin:
  Người thực hiện / ngày: <...>
  Source revision: <...>
  JDK vendor/version: <...>
  Maven/JMH version: <...>
  CPU/cores/RAM/OS: <...>
  GC/heap flags: <...>

Giả thuyết:
  H1: SoA scan có thể nhanh hơn AoS khi working set lớn.
  H2: Convert+scan có thể đắt hơn một lần AoS scan.
  H3: Active density/pattern có thể đổi kết quả.

Contract và correctness:
  Input fields + units: <...>
  N=0 / singleton / active-zero / inactive-NaN: <PASS/FAIL>
  AoS vs SoA result + field equality: <PASS/FAIL>
  Test thêm nếu có: <...>

JMH configuration:
  Command: <nguyên văn lệnh>
  Mode/scoreUnit: avgt / us/op
  Warm-up/measurement/forks/threads: <...>
  Dataset: n=<...>, activePercent=<...>, pattern=<...>
  Raw JSON result: <đường dẫn>
  AoS score +/- error: <...>
  SoA score +/- error: <...>
  Convert+scan score +/- error: <...>
  Repeated-scan group score (nếu đo): <...>

GC profiler:
  gc.alloc.rate.norm AoS: <...> B/op hoặc N/A
  gc.alloc.rate.norm SoA: <...> B/op hoặc N/A
  gc.alloc.rate.norm Convert: <...> B/op hoặc N/A
  GC count/time: <...>

JFR:
  recording-aos.jfr: <tồn tại/không>
  recording-soa.jfr: <tồn tại/không>
  recording-convert.jfr: <tồn tại/không>
  Event types hiện diện: <...>
  Allocation samples/stack đáng chú ý: <...>
  GC/CPU events đáng chú ý: <...>
  Scope: fork JVM, gồm setup/warm-up/measure
  Limitations: <event missing / sampling / JIT / overhead>

So sánh với yêu cầu ứng dụng:
  Dữ liệu nguồn ban đầu là AoS/SoA/khác: <...>
  Số lượt tái sử dụng trung bình k: <...>
  Có import/export mỗi request không: <...>
  End-to-end metric đã đo: <... hoặc NOT_MEASURED>
  Memory budget và peak RSS: <... hoặc NOT_MEASURED>
  Maintainability impact: <...>

DECISION: KEEP_AOS / TRY_SOA_HOT_PATH / NEED_MORE_EVIDENCE
REASON: <chính xác, dựa số liệu và contract>
FOLLOW-UP: <thí nghiệm tiếp theo hoặc triển khai có kiểm soát>
```

### Cách viết một kết luận có căn cứ

Ví dụ cách diễn đạt **không đòi số đo giả**:

> “Với dữ liệu 65.536 thực thể và một thread, `scanSoA` có score µs/op thấp hơn `scanAoS` qua các fork đã thử; `convertThenScan` lại mất nhiều thời gian và bytes/op hơn. Vì pipeline hiện tại đang nhận AoS rồi chỉ quét một lần, tôi **chưa đề xuất** thay mọi request sang SoA. Bước tiếp theo là đo số lượt tái sử dụng thực tế và end-to-end latency ở tải production đại diện.”

Hoặc:

> “Trong cấu hình đã thử, không thấy cải thiện lặp lại được của SoA sau khi xét độ biến thiên. Tôi giữ AoS ở hiện tại; cần profile bottleneck lớn hơn trước khi thêm độ phức tạp layout.”

**Không có áp lực phải kết luận candidate thắng**. Năng lực đo và giải thích trung thực quan trọng hơn việc chọn một kết quả có vẻ hấp dẫn.

## 32. Tiêu chí đánh giá bài lab

| Tiêu chí | Mức đạt |
|---|---|
| **Tái lập cấu hình** | Có version, commands, source, ma trận input |
| **Đúng chức năng** | Golden fixture và SoA/AoS equivalence PASS |
| **Đúng phạm vi** | Tách kernel-only, convert+scan và end-to-end |
| **Đúng đơn vị** | µs/op, B/op, slots/s với định nghĩa rõ |
| **JMH hợp lệ** | Có warm-up, measurement, forks, state ngoài hot path |
| **JFR hợp lệ** | Recording của fork đúng, hiểu sampling và setup |
| **So sánh có trách nhiệm** | Ghi variability, không dùng một score đơn lẻ làm chân lý |
| **Bộ nhớ** | Phân biệt allocation với live heap/peak RSS |
| **Bài tập mở rộng** | N, active density, pattern và reuse có ý nghĩa |
| **Quyết định** | Giải thích tradeoff correctness, conversion, performance, maintenance |

**Tự đánh giá:**

- *Chưa đạt:* chỉ ghi “SoA nhanh hơn” mà không có lệnh, input hoặc correctness; hoặc lấy JFR sample count làm tổng allocations.
- *Đạt:* có bộ benchmark chạy được, tối thiểu hai N, JMH score có đơn vị, JFR recording đọc được, giải thích conversion.
- *Tốt:* thêm density/pattern/reuse, đối chiếu allocation và nguồn gây sai lệch, báo nhiều fork và giới hạn suy luận.
- *Rất tốt:* kết nối thí nghiệm với end-to-end SLO, phân tích memory/GC và đưa ra quyết định triển khai có điều kiện và regression plan.

## 33. Checklist trước khi gọi thí nghiệm hoàn thành

1. **Đúng JDK**: `java`, `javac` và `mvn` dùng cùng JDK/toolchain dự kiến.
2. **JMH được build với annotation processor** và có benchmark list.
3. **POM/dependencies được pin phiên bản** để người khác có thể lặp lại.
4. **Có ba đường đo**: AoS hot scan, SoA hot scan, conversion+scan.
5. **Ghi đúng scope** của mỗi benchmark, không gọi conversion+scan là request end-to-end.
6. **Fixture sinh xác định** từ N, density, pattern.
7. **AoS/SoA có cùng field và data semantics**.
8. **Các cột SoA có độ dài bằng nhau**, ID theo đúng slot.
9. **Các inactive values không được cộng**, dù là NaN.
10. **Golden active-zero và empty cases PASS**.
11. **@Setup chạy correctness trước benchmark timing**.
12. **Không đưa generation/copy vào hot scan vô tình** nếu chỉ đo kernel-only.
13. **Kết quả benchmark được quan sát**, không để phép tính chết bị loại.
14. **Mode là AverageTime**, báo đúng `µs/op`.
15. **Work unit rõ:** một scan hay mười scans.
16. **Có warm-up, measurement iterations và nhiều forks**.
17. **Không đổi data N/density/pattern giữa baseline/candidate**.
18. **Có output JSON và lưu câu lệnh** cho ít nhất một nhóm đo.
19. **Có nhiều N** để khảo sát working set.
20. **Có thử density và pattern** hoặc nêu vì sao chưa làm.
21. **Ghi score và variability** thay vì chọn lần nhanh nhất.
22. **Không xem JMH score là p99 request**.
23. **Chạy `-prof gc` nếu khả dụng**; ghi `B/op` hoặc N/A.
24. **Không dùng heap delta như tổng allocation bytes**.
25. **Tính payload logic 49N bytes có đơn vị** nhưng không gọi là RSS.
26. **Có JFR recording cho AoS và SoA ở fork riêng**.
27. **Không dùng một filename JFR cho nhiều fork đồng thời**.
28. **Xác minh recording bằng `jfr summary`** trước khi phân tích.
29. **Phân biệt allocation sampling với actual allocations**.
30. **Nhận biết JFR recording gồm startup/setup/warm-up/measure**.
31. **Không đo timing cuối cùng chỉ bằng run có JFR profile**.
32. **Không gọi JFR allocation event là cache miss/DRAM bandwidth**.
33. **Kiểm tra GC/timing/CPU trong phạm vi từng tool hỗ trợ**.
34. **Đặt giả thuyết về reuse và conversion amortization**.
35. **Nếu có scan k lượt, so cùng k**, không trộn µs/1 scan với µs/10 scans.
36. **Đánh giá heap/RSS/GC pressure** trước khi đề xuất pool/chunk lớn.
37. **Không suy kết quả đa thread từ single-thread benchmark**.
38. **Ghi giới hạn của fixture và JIT/GC/hardware**.
39. **Giữ data contract và ownership** khi chuyển sang ECS/SoA trong thực tế.
40. **Đưa ra quyết định có thể bác bỏ** dựa trên evidence và workload đích.
41. **Đính kèm raw results, versions và source revision** để người khác kiểm chứng.
42. **Đề xuất test regression/end-to-end** trước khi triển khai production.

## 34. Những hướng mở rộng sau lab

Lab lõi tập trung một kernel read-only trên JVM. Sau khi có dữ liệu, có thể thiết kế những thí nghiệm riêng:

### 34.1. Đo update in-place vs double buffering

So bản ghi `x += vx * dt` trên mảng SoA có quyền sở hữu rõ với bản tạo `nextX` mới; ghi allocation, GC, p99 tick và khả năng đọc snapshot. **Đừng thay đổi output contract trong cùng một phép so**: nếu bản cũ immutable và bản mới mutate, phải có quy tắc ownership được phê duyệt.

### 34.2. ECS chunk và archetype

Tách entity theo chunk, chạy query `Position+Velocity+Active`, đo:

- thời gian xây/match query;
- số entity thực sự duyệt;
- thời gian system hot loop;
- structural changes và compaction;
- barrier wait, memory footprint;
- ID mapping/generation correctness.

Không coi `scanSoA` ở lab này là toàn bộ chi phí một ECS tick.

### 34.3. SIMD/Vector API

Nếu JDK/ISA hỗ trợ, thử Java Vector API hoặc compiler vectorization theo công cụ đang có, rồi kiểm tra mã sinh/benchmark. Phải xử lý tail `N mod vectorWidth`, mask và numeric semantics. Một mảng liên tục **không bảo đảm** đã có SIMD.

### 34.4. Memory pressure của nhiều worker

Thử số thread có chủ đích, kiểm tra memory controller bandwidth khi có PMU và so throughput/GC. Với `Scope.Thread`, mỗi worker có bản dữ liệu riêng; nếu muốn một dataset được chia partition, phải viết benchmark mới và bảo đảm không có race.

### 34.5. Schema và serialization

Đo chi phí chuyển dữ liệu có schema từ HTTP/JSON/Protobuf/database sang AoS/SoA và chiều ngược lại; kiểm tra schema version, missing/null, ID và precision. Ở đường này, **tối ưu conversion** có thể quan trọng hơn thay hot loop.

## Kết luận

**Dùng JMH và JFR để kiểm chứng một thay đổi bố trí dữ liệu** là bài thực hành về **phương pháp ra quyết định** hơn là về một cấu trúc “thắng” mọi trường hợp. JMH giúp đo **time/op và allocation/op** có kiểm soát cho AoS, SoA và chuyển đổi dữ liệu; JFR giúp quan sát **allocation, GC, CPU events và hành vi runtime** với giới hạn sampling/cấu hình cần ghi rõ. Khi dùng cùng fixture và golden tests, người học mới có cơ sở giải thích chênh lệch mà không đánh đổi tính đúng đắn.

Từ góc nhìn **DATA_ORIENTED_PROGRAMMING**, hãy giữ rõ **hợp đồng dữ liệu, phép xử lý và ranh giới mutation**. Từ góc nhìn **DOD**, hãy đo **mẫu truy cập, locality, conversion, ECS, batch, SIMD và tài nguyên bộ nhớ** trước khi lựa chọn layout. **Kết quả của lab không phải “SoA luôn nhanh hơn AoS”, mà là biết khi nào, ở workload nào và với chi phí nào một thay đổi bố trí dữ liệu thật sự có ích.**






