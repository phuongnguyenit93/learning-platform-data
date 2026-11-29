# Phân biệt `--enable-preview` với `--add-modules` cho incubator

## 1. Vấn đề khi thực hành Java 23 trên các JDK hiện đại

Trong Java 23, một số cải tiến đang ở trạng thái **preview**, trong khi các thư viện thực nghiệm khác được phân phối dưới dạng **incubator module**. Cả hai thường cùng được gọi là “tính năng thử nghiệm”, nhưng **có vòng đời và cách bật khác nhau**. Nếu chọn sai cờ, bạn có thể gặp lỗi biên dịch, lỗi khởi động, hoặc vô tình chạy ứng dụng trên JDK không hỗ trợ API mong muốn.

**Ví dụ tiêu biểu trên JDK 23:**

- **Module Import Declarations** — **JEP 476 (Preview)**: cú pháp `import module java.base;` được **bật bằng `--enable-preview`** ở bước biên dịch và chạy khi dùng preview.
- **Vector API** — **JEP 469 (Eighth Incubator)**: các lớp `jdk.incubator.vector.IntVector`, `VectorSpecies` thuộc module **`jdk.incubator.vector`**, được đưa vào **module graph bằng `--add-modules jdk.incubator.vector`** với chương trình đặt trên classpath.

Bài thuộc chương **Môi trường thực hành**, module **`JAVA_VERSION_JAVA23`**. Mục tiêu của module là khảo sát các cải tiến Java 23 **vẫn có ích với Java hiện đại**, đặc biệt công cụ, thư viện, Javadoc Markdown và xu hướng tiến hóa ngôn ngữ. Vì vậy bài vừa hướng dẫn cách **tái hiện JDK 23**, vừa chỉ rõ **trên Java 24, 25 hoặc 27 nên thay đổi cấu hình thế nào** để không duy trì cờ hoặc code cũ không cần thiết.

> **Trạng thái đến tháng 11/2026:** JDK 23 và 24 đã qua chu kỳ hỗ trợ thông thường của bản non-LTS; dùng cho **thực hành tái hiện/migration**, không làm nền tảng triển khai production mới. Với dự án mới, ưu tiên JDK còn được hỗ trợ, chẳng hạn **Java 25 LTS**. Cú pháp module imports đã **final từ Java 25**; **Vector API vẫn là incubator ở Java 27 (JEP 537)**. Không xem incubator là API đã ổn định chỉ vì nó xuất hiện qua nhiều bản JDK.

## 2. Câu trả lời ngắn: hai cờ giải quyết hai việc khác nhau

| Tiêu chí | `--enable-preview` | `--add-modules jdk.incubator.vector` |
| --- | --- | --- |
| **Mục đích** | Cho phép **preview language/VM features** và **preview APIs** của **JDK hiện tại** | Yêu cầu Java **resolve một hoặc nhiều module** thêm vào module graph |
| **Ví dụ trên Java 23** | `import module java.base;` (JEP 476), `Stream.gather` (JEP 473) | `jdk.incubator.vector.IntVector` (JEP 469) |
| **Áp dụng lúc compile** | `javac --enable-preview --release 23 ...` hoặc `-source 23` trên **javac 23** | `javac --add-modules jdk.incubator.vector ...` với classpath project |
| **Áp dụng lúc run** | `java --enable-preview ...` với **JVM đúng phiên bản preview** | `java --add-modules jdk.incubator.vector ...` để module có mặt khi chạy |
| **Cơ chế cốt lõi** | Cho phép tính năng chưa final của ngôn ngữ/VM hoặc API preview | **Module resolution** (JPMS), không thay đổi language level |
| **Có tự bật cờ còn lại?** | **Không**: preview không tự resolve incubator module | **Không**: resolve incubator không tự bật preview |
| **Dùng cùng lúc được không?** | **Có**, khi một chương trình sử dụng **cả hai nhóm** | **Có**, phải cấp đúng hai quyền riêng biệt |
| **Có cần mãi mãi không?** | Không, khi tính năng đã final thì bỏ preview nếu không dùng feature preview khác | Chừng nào code còn dùng incubator module và chạy trên JDK có module đó, vẫn cần cấu hình module |

**Không đánh đồng `--add-modules` với “chế độ thử nghiệm”.** Nó là một tùy chọn **module resolution tổng quát**: có thể dùng với module chính thức của JDK hoặc module trên module path. Trong bài này ta dùng nó **để resolve incubator module `jdk.incubator.vector`**, chứ bản thân `--add-modules` không tuyên bố API incubator đã được chấp nhận là chính thức.

### Sơ đồ quyết định

```text
          Source / dependency của ví dụ
                       |
             Có dùng preview JDK N?
                    /      \
                  có       không
                  |          |
       javac/java --enable-preview   (không cần cờ preview)
       javac --release N
                  \          /
                   \        /
          Có dùng module incubator trên classpath?
                    /     \
                  có      không
                   |        |
       --add-modules <tên module>   (không cần add riêng)
                   \        /
                    \      /
       Compile + run bằng đúng JDK/API tương thích
```

**Nếu cả hai câu trả lời đều “có”, dùng cả hai cờ.** Đừng thêm `--enable-preview` chỉ vì compiler in cảnh báo `using incubating module(s)`: đó là **cảnh báo incubator**, không phải preview language error.

## 3. Preview theo JEP 12: chỉ mở tính năng của chính JDK đó

Một **preview feature** đã có thiết kế và triển khai đủ dùng để cộng đồng thử nghiệm, nhưng **chưa có cam kết ổn định vĩnh viễn**. Trong các bản Java sau, feature có thể được **final**, thử nghiệm lại với thay đổi hoặc bị rút.

### Quy tắc compile/run trên JDK 23

**Bật tại lúc biên dịch:**

```bash
javac --enable-preview --release 23 -d out/23-preview PreviewOnlyDemo.java
```

**Bật tại lúc chạy:**

```bash
java --enable-preview -cp out/23-preview PreviewOnlyDemo
```

Các lệnh giả định **`javac` và `java` thật sự thuộc JDK 23**, không chỉ project IDE được đặt source level 23. `-source 23` có thể thay `--release 23` khi dùng preview, nhưng `--release` còn giúp kiểm soát bộ API nền tảng được phép truy cập; **không dùng đồng thời `--release` với `-source/-target`**.

**Không thể** dùng `javac 27 --enable-preview --release 23` để “tái tạo preview của Java 23”. `--enable-preview` chỉ bật **preview của chính phiên bản compiler đang chạy**. Nếu muốn thử preview JDK 23, phải dùng **JDK 23 compiler và runtime** tương ứng.

### Preview API cũng cần kiểm tra phiên bản

Java 23 có cả các **preview library APIs**. Ví dụ:

- **Stream Gatherers** — **JEP 473, Second Preview**; **JEP 485, Final ở Java 24**.
- **Class-File API** — **JEP 466, Second Preview**; **JEP 484, Final ở Java 24**.
- **Scoped Values** — **JEP 481, Third Preview**; **JEP 506, Final ở Java 25**.

Vì vậy, source dùng `Stream.gather` ở JDK 23 cần xử lý theo preview của JDK 23; **JDK 24+ đã dùng API final** và không còn lý do bật preview chỉ vì Stream Gatherers. Một source dùng **cả Gatherers và tính năng preview khác** trên JDK 24 vẫn phải bật preview **vì tính năng còn preview**.

### Class-file preview có ràng buộc runtime đặc biệt

Khi sử dụng preview feature cần đánh dấu class file, compiler phát sinh **class-file minor version `65535`** cùng **major version tương ứng JDK** (Java 23: **67**). Những class files **phụ thuộc preview** chỉ được chạy trên **JDK cùng major version** với `--enable-preview`.

**Không suy rằng cứ chạy `javac --enable-preview` là mọi class file đều mang minor 65535**: compiler cần xác định class **thực sự phụ thuộc preview**. Với API/cú pháp cụ thể, hãy kiểm tra bằng `javap -verbose` thay vì đoán từ cờ.

## 4. Incubator theo JEP 11: thư viện nằm trong module tách biệt

**Incubator modules** là cơ chế để cung cấp các **API/tool chưa final** dưới namespace riêng. Với Vector API, module là **`jdk.incubator.vector`**; lớp thường được import qua `jdk.incubator.vector.*`.

### Module graph và vì sao phải resolve

Trong Java Platform Module System (JPMS), không phải **mọi module có trong JDK** đều mặc định tham gia module graph của ứng dụng classpath. `jdk.incubator.vector` **không tự được resolve** chỉ vì một file `.java` có `import jdk.incubator.vector.IntVector;`.

**Với chương trình trên classpath (unnamed module)**:

```bash
# Khi compile với JDK 23:
javac --add-modules jdk.incubator.vector \
    -d out/23-incubator VectorOnlyDemo.java

# Khi run với JDK 23:
java --add-modules jdk.incubator.vector \
    -cp out/23-incubator VectorOnlyDemo
```

Khi JDK cung cấp module tương ứng, các lệnh có thể in **cảnh báo incubator** như `using incubating module(s): jdk.incubator.vector`. Đây là **cảnh báo bình thường, có chủ đích**; **không cần `--enable-preview`** chỉ để làm cảnh báo này biến mất.

### Tại sao phải cấp cả lúc compile lẫn lúc run?

- **Compile:** `javac` cần resolve module để nhìn thấy package `jdk.incubator.vector` và các class `IntVector`, `VectorSpecies`.
- **Run:** JVM cần resolve module để load các class tương ứng; nếu module bị bỏ khỏi runtime graph, code có thể lỗi **`NoClassDefFoundError`/`ClassNotFoundException`** hoặc không khởi động đúng.
- **Có module trong JDK chưa đủ:** `java --list-modules` cho biết module **có trong runtime image**, **không** chứng minh nó đã nằm trong graph của lần chạy ứng dụng.

### Named module: `requires` thay vì chỉ dựa vào `--add-modules`

Nếu ứng dụng là **named module** (có `module-info.java`), module declaration nên khai báo rõ:

```java
module com.acme.vectorapp {
    requires jdk.incubator.vector;
}
```

Đây là **đoạn `module-info.java` minh họa** (không phải ví dụ classpath ở mục 7). `requires` khiến module system **resolve dependency** khi main module được resolve; với trường hợp đó, **không nhất thiết thêm `--add-modules jdk.incubator.vector`** vào mọi lệnh. Ngược lại, ứng dụng ở **classpath** không có `module-info.java`, nên thường cần `--add-modules` ở compile/run.

**Giới hạn quan trọng:** `--add-modules` **không** cấp quyền truy cập package nội bộ chưa export, **không** tương đương `--add-exports`, **không** tải Maven dependency ngoài JDK và **không** biến incubator module thành API Java SE chính thức.

## 5. Kiểm tra đúng JDK và incubator module trước khi chạy

### Bash trên Linux/macOS

```bash
java -version
javac -version
command -v java
command -v javac

# Kiểm tra module incubator có được đóng gói trong JDK hiện tại:
java --list-modules | grep '^jdk.incubator.vector@'
```

### PowerShell trên Windows

```powershell
java -version
javac -version
Get-Command java -All
Get-Command javac -All

java --list-modules | Select-String '^jdk.incubator.vector@'
```

Kết quả của `--list-modules` có thể gồm số phiên bản sau dấu `@`, ví dụ `jdk.incubator.vector@23`. Nếu không thấy module:

1. Xác minh `java` thực chạy từ JDK/bản phân phối nào và có phải **custom `jlink` image** bị lược bỏ module hay không.
2. Kiểm tra phiên bản JDK có cung cấp Vector API incubator tương ứng không.
3. **Không** tải JAR tự đặt tên `jdk.incubator.vector.jar` rồi giả định thay được module JDK; incubator được build và liên kết chặt với JDK tương ứng.

### Trường hợp có nhiều JDK cùng cài

Có thể đặt biến môi trường `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, `JDK27_HOME` trỏ tới các bản JDK đã cài từ **nguồn đáng tin**. Đây là **biến tự đặt**, không phải cấu hình chuẩn do JDK tự sinh:

```bash
"$JDK23_HOME/bin/javac" -version
"$JDK23_HOME/bin/java" --list-modules | grep jdk.incubator.vector
"$JDK27_HOME/bin/java" -version
```

**Windows PowerShell** dùng cú pháp gọi file có dấu `&`:

```powershell
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK23_HOME\bin\java.exe" --list-modules | Select-String 'jdk.incubator.vector'
& "$env:JDK27_HOME\bin\java.exe" -version
```

Đừng dựa vào `JAVA_HOME` một mình: `PATH`, IDE, Maven/Gradle toolchains và JUnit test JVM có thể dùng **JDK khác**. Chỉ khi đã xác minh compiler/runtime thật, mới bắt đầu so sánh preview và incubator.

## 6. Thực hành A — Chỉ dùng preview, **không cần incubator**

Trong Java 23, **Module Import Declarations (JEP 476)** cho phép sử dụng `import module java.base;` để nhập các public top-level types từ những package được `java.base` export.

Tạo file **`PreviewOnlyDemo.java`**:

```java
import module java.base; // Preview trên JDK 23/24; final từ JDK 25

public class PreviewOnlyDemo {
    public static void main(String[] args) {
        List<String> versions = List.of("Java 23", "Java 25");
        System.out.println(versions);
    }
}
```

### Compile và run bằng JDK 23

```bash
mkdir -p out/23-preview

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview PreviewOnlyDemo.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview PreviewOnlyDemo
```

**Kết quả mong đợi**:

```text
[Java 23, Java 25]
```

**Không cần `--add-modules jdk.incubator.vector`**, vì ví dụ **không dùng Vector API**. `java.base` là module nền tảng được resolve mặc định; `import module java.base;` là **cú pháp preview** ở đây, không phải yêu cầu incubator module.

### Phải đổi cờ thế nào ở JDK mới?

| Java | Trạng thái `import module` | Cách biên dịch | Cách chạy |
| --- | --- | --- | --- |
| **23** | Preview — JEP 476 | `javac --enable-preview --release 23` | `java --enable-preview` |
| **24** | Second Preview — JEP 494 | `javac --enable-preview --release 24` | `java --enable-preview` |
| **25** | **Final** — JEP 511 | `javac --release 25` | `java` |
| **27** | Final | `javac --release 27` | `java` |

Với **JDK 25+**, xóa `--enable-preview` nếu ứng dụng **không** còn dùng một preview feature khác. Nếu cần hỗ trợ JDK thấp hơn 23, dùng các `import` chuẩn như `import java.util.List;`, không dùng `import module` mới.

## 7. Thực hành B — Chỉ dùng Vector API incubator, **không cần preview**

**Vector API** cho phép biểu diễn các phép tính **SIMD (Single Instruction, Multiple Data)** theo nhóm phần tử. API nằm trong module JDK-specific **`jdk.incubator.vector`**, không thuộc `java.base`.

Tạo file **`VectorOnlyDemo.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorOnlyDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        int[] input = {
                1, 2, 3, 4, 5, 6, 7,
                8, 9, 10, 11, 12, 13
        };
        int[] output = new int[input.length];

        int index = 0;
        int bound = SPECIES.loopBound(input.length);

        // Xử lý trọn từng vector, không đọc quá cuối mảng.
        for (; index < bound; index += SPECIES.length()) {
            IntVector values = IntVector.fromArray(
                    SPECIES, input, index);
            values.add(10).intoArray(output, index);
        }

        // Xử lý phần đuôi khi số phần tử không chia hết cho lanes.
        for (; index < input.length; index++) {
            output[index] = input[index] + 10;
        }

        System.out.println("lanes=" + SPECIES.length());
        System.out.println(Arrays.toString(output));
    }
}
```

### Compile và run trên JDK 23

**Bash (Linux/macOS):**

```bash
mkdir -p out/23-incubator

"$JDK23_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/23-incubator VectorOnlyDemo.java

"$JDK23_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/23-incubator VectorOnlyDemo
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out/23-incubator | Out-Null

& "$env:JDK23_HOME\bin\javac.exe" --add-modules jdk.incubator.vector -d out/23-incubator VectorOnlyDemo.java
& "$env:JDK23_HOME\bin\java.exe" --add-modules jdk.incubator.vector -cp out/23-incubator VectorOnlyDemo
```

**Đầu ra mong đợi:** số lanes phụ thuộc CPU/JVM; mảng kết quả **không đổi về mặt toán học**:

```text
lanes=<số lanes phụ thuộc CPU/JIT>
[11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]
```

Dòng `lanes=...` là **chỗ giữ chỗ**, không phải một số đã đo. `SPECIES_PREFERRED` chọn vector shape thích hợp cho CPU/JVM hiện tại; không mặc định `lanes` luôn bằng 4 hoặc 8. Vòng lặp scalar xử lý phần cuối nên code hoạt động đúng cả khi kích thước mảng nhỏ hơn vector được chọn.

**Không cần `--enable-preview`** vì source không dùng preview của Java 23. Cảnh báo incubator (nếu xuất hiện) là **dấu hiệu module thử nghiệm đã được resolve**, không phải lỗi cần che giấu.

### Dùng trên JDK 24, 25, 27

Ở các bản này, **Vector API vẫn incubator**, khác với Module Imports và Gatherers đã final. Ví dụ JDK 27:

```bash
mkdir -p out/27-incubator
"$JDK27_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/27-incubator VectorOnlyDemo.java

"$JDK27_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/27-incubator VectorOnlyDemo
```

JDK 27 ứng với **JEP 537, Vector API (Twelfth Incubator)**. Mặc dù API tương đối ổn định qua nhiều vòng, **không có cam kết compatibility vĩnh viễn** giống API Java SE final. Khi nâng JDK, kiểm tra Javadoc/JEP tương ứng, rebuild và benchmark trên CPU đích.

### Vì sao không cần `--release` trong lệnh Vector-only?

Ở đây ta chọn **chính `javac` thuộc JDK mục tiêu**, nên mặc định nó biên dịch cho release đó. Với bài dùng **JDK-specific incubator module**, cách này tránh lẫn lộn việc dùng `--release N` nhằm kiểm tra **API nền tảng của N** với **module JDK riêng có mặt ở bản build thực**. Nếu dự án cần `--release`, đặt **bằng chính release đang biên dịch** và kiểm tra rằng compiler vẫn nhìn thấy module incubator trong môi trường đó. **Không dùng một javac đời mới với `--release 23` để kỳ vọng tái tạo toàn bộ API incubator JDK 23**.

## 8. Thực hành C — Một chương trình dùng **cả preview và incubator**

Khi source vừa có cú pháp module import preview của **JDK 23** vừa dùng `IntVector`, phải kích hoạt **hai cơ chế độc lập**.

Tạo file **`BothModesDemo.java`**:

```java
import module java.base; // Preview trên JDK 23/24
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class BothModesDemo {
    public static void main(String[] args) {
        VectorSpecies<Integer> species =
                IntVector.SPECIES_PREFERRED;
        int[] input = new int[species.length()];
        int[] output = new int[input.length];

        Arrays.fill(input, 7);
        IntVector.fromArray(species, input, 0)
                .mul(2)
                .intoArray(output, 0);

        // List và Arrays được import nhờ "import module java.base".
        System.out.println("first=" + output[0]);
        System.out.println("elements=" + List.of(output.length));
    }
}
```

Kết quả **`first=14`** và `elements=[N]` với `N = species.length()` (phụ thuộc kiến trúc). Code chỉ sử dụng một array dài đúng số lanes nên không có truy cập vượt giới hạn.

### Biên dịch trên JDK 23: hai cờ được đặt cùng lúc

```bash
mkdir -p out/23-both

"$JDK23_HOME/bin/javac" \
    --enable-preview --release 23 \
    --add-modules jdk.incubator.vector \
    -d out/23-both BothModesDemo.java

"$JDK23_HOME/bin/java" \
    --enable-preview \
    --add-modules jdk.incubator.vector \
    -cp out/23-both BothModesDemo
```

| Nếu bỏ cờ nào? | Hệ quả |
| --- | --- |
| Bỏ `--enable-preview` khi compile | Cú pháp `import module ...` không được phép với compiler 23. |
| Bỏ `--add-modules jdk.incubator.vector` khi compile | `IntVector`/`VectorSpecies` không nhìn thấy trong module graph classpath app. |
| Bỏ `--enable-preview` khi run | Có thể bị từ chối vì class phụ thuộc preview JDK 23, tùy class file được đánh dấu. |
| Bỏ `--add-modules` khi run | Không resolve module Vector API, có thể dẫn tới lỗi nạp lớp/module. |

**PowerShell** có thể dùng từng lệnh trên **một dòng**:

```powershell
New-Item -ItemType Directory -Force out/23-both | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 --add-modules jdk.incubator.vector -d out/23-both BothModesDemo.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview --add-modules jdk.incubator.vector -cp out/23-both BothModesDemo
```

### Khi chuyển ví dụ này lên JDK 25 hoặc 27

`import module` **đã final từ JDK 25**, vì vậy **bỏ `--enable-preview`** nếu không dùng preview feature khác. Tuy nhiên **giữ `--add-modules jdk.incubator.vector`** vì Vector API vẫn incubator:

```bash
mkdir -p out/25-both
"$JDK25_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/25-both BothModesDemo.java
"$JDK25_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/25-both BothModesDemo
```

**Bắt buộc biên dịch lại**, không copy `BothModesDemo.class` preview của Java 23 sang Java 25. Nếu ở Java 27 bạn thêm một preview feature **khác** (ví dụ một biến thể primitive patterns còn preview theo JEP 532), khi đó `--enable-preview` lại cần thiết **vì preview mới của Java 27**, không phải vì `import module` đã final.

## 9. Phân biệt cùng với Javadoc Markdown và API final

Để có điểm đối chiếu với hai cơ chế chưa final, **Javadoc Markdown** là ví dụ **đã chính thức ngay từ Java 23** theo **JEP 467**.

```java
/// Hàm tính tổng hai số.
///
/// - Dùng **Markdown** cho mô tả.
/// - Không cần preview hoặc incubator.
public final class StandardDocDemo {
    /// @param a số thứ nhất
    /// @param b số thứ hai
    /// @return tổng hai số
    public static int sum(int a, int b) {
        return Math.addExact(a, b);
    }
}
```

Với JDK 23+:

```bash
"$JDK23_HOME/bin/javac" StandardDocDemo.java
"$JDK23_HOME/bin/javadoc" -d docs/23 StandardDocDemo.java
```

**Không thêm `--enable-preview` hoặc `--add-modules jdk.incubator.vector`**. Chúng sẽ không làm tài liệu Markdown chuẩn hóa hơn. Tương tự, **Stream Gatherers đã final từ JDK 24 (JEP 485)** và **Class-File API final từ JDK 24 (JEP 484)**, nên những API này **không còn cần preview** nếu chạy trên JDK đủ mới và không kết hợp preview khác.

**Bài học quan trọng:** Cờ phải theo **trạng thái tính năng của JDK hiện tại**, không theo năm tính năng lần đầu xuất hiện. Cũng đừng dùng một “`--enable-experimental-all`” giả định: Java có các cơ chế **preview**, **incubator module**, **experimental JVM options** khác nhau, mỗi cơ chế có cờ và mức ổn định riêng.

## 10. Cấu hình Maven: compiler, tests và module resolution

Khi tổ chức bài Java 23 thành Maven project, hãy quản lý **compiler JDK**, **target release**, **compiler flags** và **test JVM flags** như bốn phần của một hợp đồng.

### 10.1. Maven module chỉ dùng Vector incubator

Ví dụ các đoạn dưới đây đặt **bên trong `<project>...` của `pom.xml`**, không phải một POM độc lập:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>23</release>
                <compilerArgs>
                    <arg>--add-modules</arg>
                    <arg>jdk.incubator.vector</arg>
                </compilerArgs>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--add-modules jdk.incubator.vector</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Đây là ví dụ về cách đặt cờ, không phải khuyến nghị cố định những version plugin mãi mãi.** Chọn Maven plugins cập nhật và tương thích chính sách dự án; quan trọng nhất là **Maven Compiler Plugin sử dụng JDK 23 toolchain** nếu bạn cần tái hiện Vector API JDK 23, không chỉ dùng `<release>23</release>` trên một compiler mới.

**Nếu module chỉ dùng Vector incubator:** `--enable-preview` **không cần**. Nếu dùng cả `BothModesDemo` trên Java 23, thêm `<enablePreview>true</enablePreview>` vào configuration của compiler và nối `--enable-preview` vào `argLine` của Surefire:

```xml
<!-- Chỉ bổ sung vào compiler configuration cho profile JDK23 BOTH -->
<enablePreview>true</enablePreview>

<!-- Chỉ đặt trong surefire configuration của profile JDK23 BOTH -->
<argLine>--enable-preview --add-modules jdk.incubator.vector</argLine>
```

**Không dùng lại cấu hình preview của JDK 23 cho Java 25** nếu source đã chuyển về API final. Nếu ứng dụng vẫn dùng Vector, **chỉ giữ cờ `--add-modules`** ở các JavaExec/test JVM tương ứng.

**Rất quan trọng với JaCoCo hoặc plugin khác:** `argLine` có thể đã chứa Java agents, JVM arguments hoặc biến do plugin cung cấp. **Hợp nhất** các cờ vào `argLine` hiện có, không ghi đè để rồi mất coverage/instrumentation. Kiểm tra cả Maven **Failsafe** nếu integration tests chạy trên JVM riêng.

### 10.2. Maven Toolchains không đồng nghĩa `--release`

`maven.compiler.release=23` kiểm soát source/API target, nhưng **không tự bảo đảm** JVM của Maven hoặc compiler là JDK 23. Khi tái hiện incubator:

1. Chọn **JDK 23** bằng Maven Toolchains hoặc chạy Maven bằng JDK đã chọn.
2. Xác minh compiler và test JVM thực thông qua Maven log và `java -version`.
3. Bảo đảm `jdk.incubator.vector` có mặt trên JDK và được resolve trong compile/test.
4. Dùng **profile riêng** cho Java 24/25/27 nếu API hoặc flags thay đổi.

Không sao chép một JDK 27 incubator JAR thành dependency để dùng với JDK 23: API này nằm trong **module thuộc bản JDK cụ thể**.

## 11. Cấu hình Gradle: tách compile/test/JavaExec

**Gradle Java Toolchains** lựa chọn JDK cho compile/test/Javadoc theo cấu hình; `options.release` quản lý source/API/class-file target. Cần chọn **Gradle wrapper** hỗ trợ chính bản JDK muốn dùng.

### 11.1. Gradle Groovy DSL dành cho Vector-only trên JDK 23

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(23)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
    options.compilerArgs += [
        '--add-modules', 'jdk.incubator.vector'
    ]
}

tasks.withType(Test).configureEach {
    jvmArgs '--add-modules', 'jdk.incubator.vector'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--add-modules', 'jdk.incubator.vector'
}
```

Mọi cờ **chỉ áp dụng khi sử dụng task tương ứng**. Chạy `gradle test` sẽ có JVM flags của `Test`, nhưng ứng dụng chạy bên ngoài Gradle bằng `java -jar` vẫn cần cờ module nếu ở classpath.

### 11.2. Nếu project còn dùng preview JDK 23

Thêm vào **profile/subproject riêng**:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

**Không bật preview toàn bộ multi-project build** khi chỉ một bài thực hành Java 23 preview. Ở JDK 25/27 với module imports final nhưng Vector vẫn incubating, bỏ các dòng `--enable-preview` của subproject dùng module imports.

**Thận trọng:** toolchain JDK 23 có thể khác **Gradle daemon JVM**; IDE cũng có thể chạy Gradle bằng JVM khác. Đọc phiên bản JDK thực dùng trong output build, không chỉ nhìn `JAVA_HOME`.

## 12. Cách chạy nhanh bằng `java File.java` và `jshell`

**Source-file mode** là lựa chọn hữu ích cho bài thực hành một file, tránh lẫn `.class` giữa các cấu hình. Launcher `java` của JDK hiện hành sẽ biên dịch source và chạy trực tiếp; phải đặt các tùy chọn **trước tên file**.

### Chạy source trực tiếp với JDK 23

```bash
# A: chỉ preview của JDK 23
"$JDK23_HOME/bin/java" --enable-preview PreviewOnlyDemo.java

# B: chỉ incubator
"$JDK23_HOME/bin/java" --add-modules jdk.incubator.vector \
    VectorOnlyDemo.java

# C: dùng đồng thời hai cơ chế
"$JDK23_HOME/bin/java" --enable-preview \
    --add-modules jdk.incubator.vector BothModesDemo.java
```

**Source-file mode không loại bỏ ràng buộc phiên bản.** Nếu chạy `PreviewOnlyDemo.java` bằng launcher Java 25, module import đã là final và không cần preview; Vector API vẫn cần module. Nếu chạy bằng JDK 23, `--enable-preview` là bắt buộc với module import.

### Dùng `jshell` với API và module thực

```bash
# Mở jshell của JDK 23 để thử preview language:
"$JDK23_HOME/bin/jshell" --enable-preview

# Mở jshell của JDK 23 để thử Vector API:
"$JDK23_HOME/bin/jshell" --add-modules jdk.incubator.vector

# Khi muốn vừa thử preview, vừa gọi incubator:
"$JDK23_HOME/bin/jshell" --enable-preview \
    --add-modules jdk.incubator.vector
```

Trong session `jshell` incubator, thử:

```java
import jdk.incubator.vector.*;
IntVector.SPECIES_PREFERRED.length()
```

**Không cần bật preview chỉ để import `IntVector`**; với module import cú pháp `import module java.base;` trên JDK 23 thì cần `--enable-preview`. Dùng chính `jshell` đi kèm JDK muốn thử; không lấy `jshell` JDK 27 để kết luận cú pháp preview JDK 23 hoạt động y hệt.

## 13. Xác minh class file và module graph

### 13.1. Kiểm tra class-file version

Sau khi biên dịch bằng `javac`:

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-preview PreviewOnlyDemo

"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-incubator VectorOnlyDemo
```

Hãy xem:

- **`major version`**: Java 23 = **67**, Java 24 = **68**, Java 25 = **69**, Java 27 = **71**.
- **`minor version`**: `65535` dành cho **preview-dependent class files**; thường là `0` đối với các class standard.
- **Các class references**: Vector-only chứa tham chiếu tới `jdk/incubator/vector/*` dù **không có nghĩa phải là preview-dependent class file**.

**Không kết luận incubator = minor `65535`.** Vector API là **module-incubating**, không phải preview language/VM feature. Class file dùng API incubator có thể vẫn có **minor `0`**; chính **module dependency** mới là ràng buộc quan trọng khi chạy.

### 13.2. Kiểm tra module và phụ thuộc

```bash
"$JDK23_HOME/bin/java" --list-modules
"$JDK23_HOME/bin/java" --describe-module jdk.incubator.vector
```

Với JAR đã đóng gói, có thể thử:

```bash
jdeps --list-deps vector-demo.jar
```

`vector-demo.jar` là **tên minh họa**: phải tự đóng gói bằng `jar` trước khi dùng lệnh. `jdeps` có thể phân tích module dependency trong các classfiles, nhưng **không xác nhận mọi code path sẽ được chạy thành công** và không thay thế smoke test với cùng JDK/runtime image.

**Lưu ý về module path:** `--module-path` chỉ định vị trí chứa các **application modules**, còn `--add-modules` yêu cầu resolve các module gốc bổ sung. Hai tùy chọn này giải quyết **hai việc khác nhau**. Với incubator có sẵn trong JDK image, không cần đưa đường dẫn JAR tự tạo của incubator vào `--module-path`.

### 13.3. Không trộn đầu ra của nhiều profile

Ví dụ cấu trúc:

```text
labs/
├── PreviewOnlyDemo.java
├── VectorOnlyDemo.java
├── BothModesDemo.java
├── out/
│   ├── 23-preview/
│   ├── 23-incubator/
│   ├── 23-both/
│   ├── 24-preview/
│   ├── 25-stable/
│   └── 27-incubator/
└── docs/
    └── 23/
```

**Tách output theo JDK và tổ hợp flags**, tránh biên dịch preview JDK 23 rồi vô tình chạy lại `.class` cũ trên JDK 25. Với build tool, cache key nên chứa **JDK major, Gradle/Maven version và các compiler flags**.

## 14. Ma trận thực hành liên phiên bản và CI

**Ma trận này phản ánh trạng thái đến tháng 11/2026**, không giả định một câu lệnh Java 23 chạy nguyên xi ở Java 27.

| Job | JDK compiler/runtime | Source/feature | Compile flags | Runtime flags |
| --- | --- | --- | --- | --- |
| **JDK23 preview** | JDK 23 | `PreviewOnlyDemo` (`import module`) | `--enable-preview --release 23` | `--enable-preview` |
| **JDK23 incubator** | JDK 23 | `VectorOnlyDemo` | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **JDK23 combined** | JDK 23 | `BothModesDemo` | **Cả preview và add-modules** | **Cả preview và add-modules** |
| **JDK24 module import** | JDK 24 | `PreviewOnlyDemo` — JEP 494 | `--enable-preview --release 24` | `--enable-preview` |
| **JDK24 Gatherers final** | JDK 24 | `Stream.gather` — JEP 485 | Không preview do Gatherers | Không preview do Gatherers |
| **JDK25 module import final** | JDK 25 | `PreviewOnlyDemo` — JEP 511 | `--release 25`, không preview | Không preview |
| **JDK25 Vector incubator** | JDK 25 | `VectorOnlyDemo` | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **JDK27 module import final** | JDK 27 | `PreviewOnlyDemo` | `--release 27`, không preview | Không preview |
| **JDK27 Vector incubator** | JDK 27 | `VectorOnlyDemo` — JEP 537 | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **JDK27 preview khác** | JDK 27 | Ví dụ primitive patterns JEP 532 | `--enable-preview --release 27` | `--enable-preview` |

### Những điều kiện CI phải kiểm chứng

1. Log **`java -version`, `javac -version`, vendor/build** và đường dẫn launcher.
2. Kiểm tra module thực có tồn tại bằng `java --list-modules` trước job incubator.
3. Dọn sạch output của job/profile đang chạy.
4. Truyền flags **cho cả compiler và test/runtime**, không chỉ một phía.
5. Không cố chạy preview class file của **JDK 23 trên JVM 24/25/27**.
6. Dùng nguồn code/preview API **đúng JDK**; compiler mới không tái tạo preview cũ chỉ bằng `--release 23`.
7. Xem cảnh báo incubator là **tín hiệu cần theo dõi**, không gỡ cờ hoặc bỏ warning bằng cách tắt kiểm thử.
8. Đặt job legacy JDK 23 trong phạm vi thử nghiệm hạn chế; production trên JDK **đang được hỗ trợ**.

### Các plugin và profiler

- Với **JUnit/Surefire/Failsafe**, đảm bảo process chạy test có `--enable-preview` nếu test/classes thuộc preview version đó.
- Với **JMH/benchmark Vector API**, dùng cùng CPU, JDK và SIMD shape để đo; **không khẳng định API luôn nhanh hơn scalar** trên mọi bộ xử lý.
- Với **JaCoCo/bytecode instrumentation**, plugin cần hiểu class-file major/minor của JDK đang build; nếu lỗi, nâng plugin và kiểm tra toolchain trước khi bỏ preview hoặc incubator.
- Với **JFR/async-profiler**, một số build/tool cần khả năng hỗ trợ phiên bản JDK mới. **Không đổ mọi lỗi startup cho hai flags** khi vấn đề thực sự là agent hay thư viện.

## 15. Lỗi thường gặp: thông báo nào gắn với cơ chế nào?

| Triệu chứng | Nguyên nhân thực tế có thể | Cách xử lý |
| --- | --- | --- |
| `preview features are disabled by default` khi compile `import module` trên JDK 23 | Chưa bật preview **language feature** | Dùng `javac 23 --enable-preview --release 23` |
| `invalid source release 23 with --enable-preview` trên JDK 25/27 | Chỉ được bật preview **của compiler hiện tại** | Dùng compiler JDK 23 để tái hiện; hoặc port source sang final API JDK mới |
| JVM từ chối class có **minor 65535** | Preview class không được bật đúng version | Dùng `java --enable-preview` trên JVM **cùng major version** |
| `package jdk.incubator.vector is not visible` | Incubator module chưa được resolve lúc compile | `javac --add-modules jdk.incubator.vector` |
| `NoClassDefFoundError: jdk/incubator/vector/IntVector` | Runtime không resolve module Vector, hoặc image thiếu module | Kiểm tra `java --list-modules` và `java --add-modules` |
| `Module jdk.incubator.vector not found` | JDK/runtime image không chứa module đó | Chọn JDK distribution/image hỗ trợ, không chỉ thêm cờ |
| `WARNING: Using incubator modules` | Dùng một incubator module theo thiết kế | Không cần `--enable-preview`; lập kế hoạch nâng cấp/kiểm tra API |
| Dùng `--enable-preview` nhưng `IntVector` vẫn không tìm thấy | Preview không tự thêm module vào graph | Thêm `--add-modules jdk.incubator.vector` ở compile/run |
| Dùng `--add-modules` nhưng `import module java.base` không compile trên JDK 23 | Module resolution không bật preview syntax | Thêm `--enable-preview --release 23` |
| `--add-modules` báo lỗi với tên sai | Đưa tên package hoặc JAR thay vì **module name** | Dùng `jdk.incubator.vector`, kiểm tra `--list-modules` |
| `--enable-preview` không bật một tính năng preview cũ trên JDK 27 | Cú pháp/semantics preview được thay đổi hoặc rút | Dùng API final/JEP mới theo JDK 27, không copy nguyên source JDK 23 |
| `import module` đã final nhưng build JDK 25 vẫn có preview flag | Cấu hình cũ được tái sử dụng | Xóa cờ preview nếu không còn feature preview nào khác |
| Vector API vẫn có warning ở JDK 27 | **JEP 537** vẫn incubator | Tiếp tục module resolution, đánh giá mức rủi ro và API version |
| Gradle/Maven chọn JDK khác terminal | Daemon, runner, toolchain hoặc test JVM khác nhau | In JDK version ở mọi job, buộc toolchain rõ ràng |
| `ClassNotFoundException` dù compile thành công | Đường classpath/module path khi run sai | Kiểm tra `-cp`/`--module-path`, output folder và main class |
| Kết quả SIMD khác kỳ vọng giữa CPU | `SPECIES_PREFERRED` có số lanes khác | Test correctness độc lập vector length, dùng vòng tail hoặc masks |

**Ví dụ lỗi chỉ minh họa loại sự cố.** Text/stack trace cụ thể có thể khác theo bản JDK, compiler, module graph và hệ điều hành; đừng xây parser/log monitoring dựa trên một câu thông báo duy nhất.

## 16. Câu hỏi tự kiểm tra và checklist

### Câu hỏi

1. **Trên Java 23, `import module java.base;` dùng cờ nào?** `--enable-preview` khi compile/run; `javac` đúng JDK 23, kết hợp `--release 23` hoặc `-source 23`.
2. **Trên Java 23, `IntVector` cần cờ nào?** `--add-modules jdk.incubator.vector` để resolve module cho ứng dụng classpath, cả lúc compile và run.
3. **Một chương trình có cả hai loại tính năng thì sao?** Dùng **cả hai cờ**; không cờ nào tự thay thế cờ kia.
4. **Named module khai báo `requires jdk.incubator.vector;` có nhất thiết phải dùng `--add-modules` không?** Không, nếu dependency đã được resolve nhờ `requires` trong module graph.
5. **`--add-modules` có biến incubator thành API final không?** Không, nó chỉ bổ sung module vào graph.
6. **Một class preview Java 23 có dùng JDK 27 cùng flag `--enable-preview` được không?** Không được giả định; classfile preview phụ thuộc major version và cần recompile theo API/tính năng của JDK đích.
7. **Module imports ở Java 25 còn preview không?** Không, đã **final theo JEP 511**; bỏ `--enable-preview` nếu không dùng preview khác.
8. **Vector API ở Java 27 đã final chưa?** Chưa, vẫn **twelfth incubator theo JEP 537**.
9. **Cảnh báo `using incubating module(s)` có được xử lý bằng `--enable-preview` không?** Không; thông báo thuộc cơ chế incubator.
10. **Markdown Javadoc `///` của Java 23 cần cờ nào?** Không cần hai cờ trên; đây là **JEP 467 final**.

### Checklist thực hành

- [ ] Xác nhận rõ **JDK compiler/runtime đang chạy**, không chỉ IDE language level.
- [ ] Xác nhận `java --list-modules` có `jdk.incubator.vector` nếu cần.
- [ ] Với **preview JDK 23**, compile `--enable-preview --release 23` và run `--enable-preview`.
- [ ] Với **Vector incubator trên classpath**, compile/run có `--add-modules jdk.incubator.vector`.
- [ ] Với **source dùng cả hai**, truyền **cả hai flags** tại compile và run.
- [ ] Với **named module**, khai báo `requires jdk.incubator.vector` phù hợp, không dựa mù vào classpath.
- [ ] Tách thư mục `out/23-preview`, `out/23-incubator`, `out/23-both` và output của JDK khác.
- [ ] Không trộn class-file preview minor `65535` từ JDK 23 vào JDK 25/27.
- [ ] Khi chuyển JDK 23 → 25, bỏ preview flag của **module import final**, nhưng giữ incubator resolution cho **Vector**.
- [ ] Không dùng Vector API incubator như thể đã final; kiểm thử tính tương thích theo JEP/JDK và CPU.
- [ ] Maven/Gradle/CI truyền cờ cho đúng **compiler, tests, application runner**; kiểm tra launcher thật.
- [ ] Dùng JDK hiện còn được hỗ trợ cho ứng dụng mới và sản phẩm production.

## Tài liệu chính thức và còn giá trị

1. [Oracle Java 23 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): quy tắc `--enable-preview`, compiler release khớp và runtime preview cùng major version.
2. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12): cơ chế thử nghiệm tính năng ngôn ngữ/VM, class-file preview và chu kỳ final/re-preview.
3. [OpenJDK — JEP 11: Incubator Modules](https://openjdk.org/jeps/11): cách đưa API thử nghiệm vào các `jdk.incubator.*` modules và module graph.
4. [Dev.java — Using JDK Preview Features](https://dev.java/learn/first-steps/using-preview/): phân biệt preview/experimental/incubator, incubator classpath cần `--add-modules` và named module cần `requires`.
5. [Dev.java — Extending the Module Graph with `--add-modules`](https://dev.java/learn/modules/add-modules-reads/): bổ sung root modules khi compile/run và cách hiểu module resolution.
6. [Oracle Java 23 — The `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html), [The `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): `--release`, `--enable-preview`, `--add-modules`, `-cp` và source-file launcher.
7. [Oracle Java 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html), [OpenJDK — JEP 476](https://openjdk.org/jeps/476): preview language example; [JEP 511](https://openjdk.org/jeps/511) final từ Java 25.
8. [Oracle Java 23 — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.incubator.vector/module-summary.html), [Vector API package](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html), [OpenJDK — JEP 469](https://openjdk.org/jeps/469): Vector API incubating JDK 23.
9. [OpenJDK — JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537), [Oracle Java 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): JDK 27 vẫn incubator.
10. [OpenJDK — JEP 473 (Stream Gatherers, Preview)](https://openjdk.org/jeps/473), [JEP 485 (Final)](https://openjdk.org/jeps/485), [JEP 466 (Class-File API Preview)](https://openjdk.org/jeps/466), [JEP 484 (Final)](https://openjdk.org/jeps/484): preview library APIs đã chuẩn hóa trong JDK 24.
11. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): tính năng Javadoc final ngay từ Java 23, không cần hai cờ trên.
12. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html), [Apache Maven — Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): cấu hình compiler/toolchain, preview và additional module options.
