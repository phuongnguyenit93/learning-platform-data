# Tách cấu hình ví dụ Java 23 khỏi ví dụ Java 24, 25 hoặc 27

## 1. Mục tiêu thực hành và vì sao cần tách phiên bản

Khi học **Java 23**, người học thường muốn chạy lại các ví dụ trong thời điểm ra mắt JDK 23, đồng thời so sánh với cách viết trên **Java 24, Java 25 hoặc Java 27**. Nếu sử dụng một JDK duy nhất và chỉ đổi một tham số `--release`, kết quả rất dễ sai: một tính năng **preview ở Java 23** có thể **trở thành chính thức từ Java 24/25**, hoặc **vẫn preview trên Java 27 nhưng có đặc tả mới**.

Chủ đề trực tiếp của bài thuộc chương **Môi trường thực hành** trong module **`JAVA_VERSION_JAVA23`**, với mục tiêu hiểu các xu hướng cải tiến quanh Java 23 **còn giá trị cho Java hiện đại** — đặc biệt **Javadoc Markdown, Stream Gatherers, Class-File API, module import**, cùng cách tổ chức toolchain, thư viện và công cụ hỗ trợ. Bài sẽ:

1. Xác định **JDK dùng để biên dịch và JDK dùng để chạy** mỗi ví dụ.
2. Tách **mã nguồn**, **bytecode**, **Javadoc output**, **cờ preview** và cấu hình build.
3. Nắm **quy tắc preview là theo phiên bản**, không phải một tùy chọn bật chung cho tất cả JDK.
4. Thiết lập kiểm thử có thể tái lập trên Java 23/24/25/27, ưu tiên API **đã chính thức** ở JDK hiện đại.
5. Tránh sử dụng API/cú pháp đã thay đổi hoặc legacy như một khuyến nghị production mới.

> **Tại thời điểm tháng 11/2026:** JDK 23 và 24 là các bản **non-LTS đã hết chu kỳ cập nhật thông thường**. Có thể dùng chúng để tái hiện hành vi và học chuyển đổi, nhưng với ứng dụng mới hãy chọn **JDK đang được hỗ trợ**, ví dụ **JDK 25 LTS** hoặc bản JDK mới mà tổ chức đã kiểm chứng. **JDK 27** là bản phát hành mới hơn nhưng không nên mặc nhiên coi mọi preview của 23 đã trở thành final.

## 2. Ma trận tính năng: Java 23 khác 24, 25 và 27 thế nào?

| Tính năng liên quan bài học | **Java 23** | **Java 24** | **Java 25** | **Java 27** |
| --- | --- | --- | --- | --- |
| **Markdown Javadoc `///`** | **Chính thức** — JEP 467 | Chính thức | Chính thức | Chính thức |
| **Stream Gatherers** | **Second Preview** — JEP 473 | **Final** — JEP 485 | Final | Final |
| **Class-File API `java.lang.classfile`** | **Second Preview** — JEP 466 | **Final** — JEP 484 | Final | Final |
| **Module Import Declarations `import module ...`** | **Preview** — JEP 476 | Second Preview — JEP 494 | **Final** — JEP 511 | Final |
| **Implicitly Declared Classes / instance `main`** | Third Preview — JEP 477 | Fourth Preview (tên *Simple Source Files*) — JEP 495 | **Final**, tên *Compact Source Files* — JEP 512 | Final |
| **Scoped Values** | Third Preview — JEP 481 | Fourth Preview — JEP 487 | **Final** — JEP 506 | Final |
| **Primitive types in patterns** | Preview — JEP 455 | Second Preview — JEP 488 | Third Preview — JEP 507 | **Fifth Preview** — JEP 532 |
| **Vector API** | **Eighth Incubator** — JEP 469 | Ninth Incubator — JEP 489 | Tenth Incubator — JEP 508 | **Twelfth Incubator** — JEP 537 |

**Cách đọc bảng:**

- **Final/chính thức**: được dùng với compiler/runtime tương ứng mà **không cần `--enable-preview`** cho chính tính năng ấy.
- **Preview**: phải bật `--enable-preview` ở **compile** và **run** nếu lớp được biên dịch dựa trên preview feature. **Đặc tả, cú pháp hoặc API có thể thay đổi theo từng phiên bản**.
- **Incubator**: thường nằm trong **module `jdk.incubator.*`**, cần cấu hình **`--add-modules`**, không được đồng nhất với preview; API incubator có thể thay đổi.
- Một chương trình có **cả tính năng chính thức và preview** sẽ phải bật preview **do phần preview**, không phải vì mọi tính năng được dùng đều cần cờ.

**Không copy-paste kết luận từ tài liệu Java 23 vào Java 27:** Ví dụ `Stream.gather(...)` là **preview ở JDK 23 nhưng chính thức từ JDK 24**, còn primitive patterns **vẫn preview ở JDK 27** và đã có thay đổi qua các vòng thử nghiệm.

### Đừng nhầm JEP của một phiên bản với trạng thái hiện tại

```text
                         Java 23            Java 24           Java 25        Java 27
Markdown Javadoc          FINAL  ─────────────────────────────────────────────►
Stream Gatherers          PREVIEW ─────────► FINAL ──────────────────────────►
Class-File API            PREVIEW ─────────► FINAL ──────────────────────────►
Module imports            PREVIEW ─────────► PREVIEW ───────► FINAL ──────────►
Compact source files      PREVIEW ─────────► PREVIEW ───────► FINAL ──────────►
Primitive patterns        PREVIEW ─────────► PREVIEW ───────► PREVIEW ───────►
Vector API                INCUBATOR ─────────────────────────────────────────►
```

Đây là **sơ đồ trạng thái**, không có nghĩa tất cả cú pháp/binary đều giống hệt giữa các bản. Cần đọc tài liệu **JEP/Javadoc của phiên bản mình đang dùng** khi chạy ví dụ preview/incubator.

## 3. Thiết kế thư mục thực hành tách biệt

Ví dụ **cấu trúc dự án đề xuất** (không phải các tệp được tạo tự động khi đọc bài):

```text
java-version-labs/
├── README.md
├── samples/
│   ├── java23/
│   │   ├── standard/
│   │   │   └── DocMarkdownExample.java
│   │   └── preview/
│   │       ├── GatherersExample.java
│   │       └── ModuleImportExample.java
│   ├── java24/
│   │   └── stable/
│   │       └── GatherersExample.java
│   ├── java25/
│   │   └── stable/
│   │       └── ModuleImportExample.java
│   └── java27/
│       └── stable/
│           └── ModuleImportExample.java
├── out/
│   ├── 23-standard/
│   ├── 23-preview/
│   ├── 24-stable/
│   ├── 25-stable/
│   └── 27-stable/
└── docs/
    └── 23/
```

**Hai nguyên tắc quan trọng:**

1. **Đầu ra khác thư mục**: không biên dịch JDK 23 preview rồi để `.class` lẫn với bản JDK 24 final. Luôn đặt `-d` tường minh và làm sạch output của từng profile khi rebuild.
2. **Nguồn có thể giống, điều kiện build không giống**: một file `GatherersExample.java` có thể giữ nguyên nội dung nhưng cần preview flags ở JDK 23, trong khi bản JDK 24 dùng API final.

Nếu muốn lưu ít tệp hơn, có thể đặt `samples/shared/GatherersExample.java` cho **đoạn API tương thích giữa hai version** rồi tạo **hai build targets riêng**. Không bắt buộc nhân bản source khi giống nhau; **phải tách profile compiler/runtime**.

### Không trộn build cache và output của các toolchains

Hạn chế:

- Chạy `javac` hai phiên bản vào **cùng** `classes/` mà không clean.
- Đặt Java 23 preview code chung `src/main/java` với phần build mục tiêu Java 25 production.
- Dùng chung Javadoc cache/artifacts cho output được sinh từ các bản doclet khác nhau.
- Đổi `JAVA_HOME` nhưng IDE/Gradle daemon/test runner vẫn dùng JDK khác.
- Đặt `--enable-preview` trong **global JVM flags** cho mọi ứng dụng thay vì profile riêng của bài thử.

## 4. Kiểm tra toolchain trước khi chạy bất kỳ ví dụ nào

### 4.1. Kiểm tra JDK trong terminal

```bash
java -version
javac -version
javadoc --version
java -XshowSettings:properties -version
```

`java -version` cho biết **runtime launcher**, `javac -version` cho biết **compiler**, `javadoc --version` là phiên bản generator tài liệu. **Ba công cụ có thể đến từ ba JDK khác nhau** nếu PATH/JAVA_HOME thiết lập không thống nhất.

**Linux/macOS:**

```bash
command -v java
command -v javac
command -v javadoc
```

**Windows PowerShell:**

```powershell
Get-Command java -All
Get-Command javac -All
Get-Command javadoc -All
```

**Không suy ra compiler version từ IDE project language level**. IDE có thể hiển thị “Java 23” cho language level nhưng chạy test trên JDK 25 hoặc build tool đang dùng daemon của JDK 27.

### 4.2. Chọn bằng đường dẫn tuyệt đối khi có nhiều JDK

Giả sử quản trị viên đã cài các JDK hợp lệ và thiết lập biến môi trường `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, `JDK27_HOME` trỏ đến **thư mục gốc của từng JDK**. Đây là **tên biến minh họa tự đặt**, không phải biến do Java chuẩn tự tạo.

**Bash trên Linux/macOS:**

```bash
"$JDK23_HOME/bin/java" -version
"$JDK23_HOME/bin/javac" -version

"$JDK24_HOME/bin/java" -version
"$JDK25_HOME/bin/java" -version
"$JDK27_HOME/bin/java" -version
```

**PowerShell trên Windows:**

```powershell
& "$env:JDK23_HOME\bin\java.exe" -version
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK24_HOME\bin\java.exe" -version
& "$env:JDK25_HOME\bin\java.exe" -version
& "$env:JDK27_HOME\bin\java.exe" -version
```

Nếu biến môi trường chưa được định nghĩa hoặc JDK chưa cài, hãy **cài từ nhà cung cấp tin cậy**, xác minh vendor/build và update policy trước khi chạy. Không tải JDK 23 archive không rõ nguồn từ link tổng hợp bên thứ ba chỉ để làm bài. Với JDK 23/24 cũ, ưu tiên **môi trường thử nghiệm cô lập**, không vận hành hệ thống production Internet-facing trên một runtime không còn nhận bản vá.

### 4.3. Kiểm tra module/runtime đi kèm

Với API nằm trong JDK modules:

```bash
"$JDK23_HOME/bin/java" --list-modules
"$JDK23_HOME/bin/javac" --help
```

Một **custom runtime image** tạo bằng `jlink` có thể thiếu các module JDK-specific (ví dụ module incubator hoặc `jdk.javadoc` khi chạy công cụ tài liệu). Đừng nghĩ có đúng version major là chắc chắn có tất cả công cụ; kiểm tra runtime image và đầy đủ compiler nếu bài thực hành cần `javac/javadoc`.

## 5. Quy tắc compiler: `--release`, preview và class-file version

### 5.1. `--release N` làm gì?

`javac --release N` chọn **cú pháp/ngôn ngữ được phép**, **API nền tảng phù hợp mục tiêu** và **class-file target** của release `N`. Nó **không**:

- Chuyển compiler JDK 27 thành compiler JDK 23.
- Tạo runtime JDK 23 trên máy.
- Bật lại **preview features cũ** của Java 23.
- Chứng minh JAR tương thích với mọi provider/OS hoặc mọi dữ liệu Unicode/TZDB.

**Ví dụ**, từ JDK 27 bạn có thể biên dịch **source Java tiêu chuẩn** về release 23 nếu compiler vẫn hỗ trợ target đó:

```bash
"$JDK27_HOME/bin/javac" --release 23 -d out/23-standard \
    samples/java23/standard/DocMarkdownExample.java
```

Điều này chỉ hợp lệ khi mã sử dụng **API/cú pháp chính thức trong Java 23**. Không thể dùng compiler JDK 27 để build **preview của Java 23** chỉ bằng `--enable-preview --release 23`.

### 5.2. Cách bật preview đúng phiên bản

**Trên JDK 23**, nếu ví dụ dùng feature preview của JDK 23:

```bash
"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview samples/java23/preview/ModuleImportExample.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview ModuleImportExample
```

**Trên JDK 24**, tính năng còn preview **phải dùng JDK 24 compiler và release 24**; nếu tính năng **đã final**, không thêm preview flag chỉ vì nguồn xuất phát từ Java 23.

```bash
# JDK 24: Module import vẫn preview.
"$JDK24_HOME/bin/javac" --enable-preview --release 24 \
    -d out/24-preview samples/java23/preview/ModuleImportExample.java
"$JDK24_HOME/bin/java" --enable-preview \
    -cp out/24-preview ModuleImportExample
```

**Trên JDK 25 và JDK 27**, module import **đã final**, nên compile/run **không cần preview**:

```bash
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-stable samples/java23/preview/ModuleImportExample.java
"$JDK25_HOME/bin/java" -cp out/25-stable ModuleImportExample

"$JDK27_HOME/bin/javac" --release 27 \
    -d out/27-stable samples/java23/preview/ModuleImportExample.java
"$JDK27_HOME/bin/java" -cp out/27-stable ModuleImportExample
```

**Lưu ý:** Hai lệnh compile vào `out/25-stable` và `out/27-stable` minh họa cách **dùng cùng source khi cú pháp tương thích**. Nếu cú pháp đã thay đổi sau một vòng preview, phải sửa source theo JEP của release đích trước khi compile.

### 5.3. Class-file major/minor và compatibility

| JDK | `.class` major version | Standard class file minor | Preview-dependent class file minor |
| --- | ---: | ---: | ---: |
| **23** | **67** | `0` | **65535** |
| **24** | **68** | `0` | **65535** |
| **25** | **69** | `0` | **65535** |
| **27** | **71** | `0` | **65535** |

Class file **preview-dependent** có minor `65535` và chỉ được chạy trên JVM **cùng major version** với preview đó, khi bật `--enable-preview`. Không được nghĩ một `.class` **Java 23 preview** sẽ chạy trên **Java 25** chỉ vì JDK 25 hỗ trợ API tương đương: phải **biên dịch lại từ source** trên JDK 25 với API đã final.

**Dùng công cụ để đọc class-file version:**

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-preview ModuleImportExample
```

Tìm các dòng `major version: 67` và `minor version: ...`. Không chỉnh các byte class file để “đổi version” thủ công; điều đó không cập nhật constant pool, bytecode, API hay các ngữ nghĩa preview.

## 6. Ví dụ chính thức từ Java 23: Markdown trong Javadoc

**JEP 467 — Markdown Documentation Comments** là **tính năng đã chính thức ngay từ Java 23** và vẫn sử dụng tốt trên JDK mới. Viết chú thích tài liệu bằng các dòng **`///`** liên tiếp. Đây **không phải preview**.

Tạo file **`samples/java23/standard/DocMarkdownExample.java`**:

```java
/// Một ví dụ nhỏ để kiểm tra **Markdown trong Javadoc**.
///
/// ## Mục tiêu
///
/// - Hỗ trợ danh sách và **nhấn mạnh** bằng Markdown.
/// - Giữ code Java tương thích từ Java 23.
///
/// Dùng {@link #twice(int)} để nhân đôi một số.
public final class DocMarkdownExample {

    private DocMarkdownExample() {}

    /// Nhân đôi giá trị đầu vào.
    ///
    /// @param number số nguyên cần tính
    /// @return số đầu vào nhân hai
    public static int twice(int number) {
        return Math.multiplyExact(number, 2);
    }

    public static void main(String[] args) {
        System.out.println(twice(21)); // 42
    }
}
```

Biên dịch, chạy và sinh tài liệu bằng **JDK 23**:

```bash
"$JDK23_HOME/bin/javac" --release 23 -d out/23-standard \
    samples/java23/standard/DocMarkdownExample.java
"$JDK23_HOME/bin/java" -cp out/23-standard DocMarkdownExample

"$JDK23_HOME/bin/javadoc" -d docs/23 -encoding UTF-8 \
    samples/java23/standard/DocMarkdownExample.java
```

Kỳ vọng chương trình in **`42`**, và trang Javadoc có **heading, danh sách, liên kết API**. Không cần `--enable-preview`; không cần `jdk.incubator.vector`.

**Mẹo tránh lỗi:** Các dòng `///` phải liền nhau. Một dòng trống trong documentation comment nên là **`///`** thay vì một dòng trống thuần túy; nếu không, trình xử lý có thể tách thành hai nhóm comment và chỉ nhận nhóm gần declaration.

**Điều cần phân biệt:** Markdown trong **documentation comments** (`///`) là tính năng của **javadoc tool**, không có nghĩa mọi chuỗi Markdown trong `/** ... */` sẽ được xử lý như CommonMark. Khi code cần hỗ trợ JDK thấp hơn 23, hãy xác định **phiên bản javadoc tool** phù hợp.

## 7. Ví dụ Stream Gatherers: preview ở 23, final từ 24

**JEP 473** đưa **Stream Gatherers** sang vòng **second preview** trên JDK 23. **JEP 485** chuẩn hóa tính năng từ JDK 24. `Gatherers.windowFixed(int)` tạo cửa sổ dữ liệu không giao nhau để xử lý dữ liệu theo nhóm, một nhu cầu có thể gặp khi xây pipeline hiện đại.

Tạo file **`samples/java23/preview/GatherersExample.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherersExample {
    public static void main(String[] args) {
        List<List<String>> windows = Stream.of(
                "A", "B", "C", "D", "E")
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
        // [[A, B], [C, D], [E]]
    }
}
```

### Chạy nguyên trạng bằng JDK 23

```bash
"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview samples/java23/preview/GatherersExample.java
"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview GatherersExample
```

### Chạy lại bằng JDK 24 (API đã final)

```bash
"$JDK24_HOME/bin/javac" --release 24 \
    -d out/24-stable samples/java23/preview/GatherersExample.java
"$JDK24_HOME/bin/java" -cp out/24-stable GatherersExample
```

**Không có cờ preview trên JDK 24 vì `Stream.gather`/`Gatherers` đã chính thức.** Nếu dùng JDK 25 hoặc 27 cho cùng đoạn mã thuộc API ổn định:

```bash
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-stable samples/java23/preview/GatherersExample.java
"$JDK25_HOME/bin/java" -cp out/25-stable GatherersExample
```

**Kỳ vọng** cả ba quy trình in **`[[A, B], [C, D], [E]]`**. Đây là **đầu ra lý thuyết theo hợp đồng API**, chưa phải kết quả đã chạy trên máy của người học.

**Chú ý tính tương thích nguồn:** Ví dụ này cố ý chỉ dùng phần API được giữ khi Gatherers final. Với **custom Gatherer** viết trên bản preview cũ, phải so sánh Javadoc/JEP của bản final trước khi copy source, không mặc định mọi API preview đều giữ nguyên chữ ký.

## 8. Ví dụ module imports: preview đến Java 24, final từ Java 25

**JEP 476 (Java 23)** cho phép nhập các package được export bởi một module thông qua cú pháp `import module ...`. **Java 24** tiếp tục preview theo **JEP 494**. Đến **Java 25**, **JEP 511** đưa cú pháp vào ngôn ngữ chính thức.

Tạo file **`samples/java23/preview/ModuleImportExample.java`**:

```java
import module java.base;

public class ModuleImportExample {
    public static void main(String[] args) {
        List<String> versions = List.of(
                "Java 23", "Java 24", "Java 25", "Java 27");
        System.out.println(versions);
    }
}
```

`List` đến từ package `java.util` mà `java.base` export. Khi viết `import module java.base;`, các kiểu public trong những package được export của module có thể được nhập theo quy tắc tương ứng. Đây **không phải** lệnh chạy `java --add-modules java.base` và cũng **không bắt buộc** file nguồn thuộc một named module.

### Bảng lệnh biên dịch và chạy

| JDK | Compile | Run |
| --- | --- | --- |
| **23** | `javac --enable-preview --release 23 ...` | `java --enable-preview ...` |
| **24** | `javac --enable-preview --release 24 ...` | `java --enable-preview ...` |
| **25** | `javac --release 25 ...` | `java ...` |
| **27** | `javac --release 27 ...` | `java ...` |

Các lệnh cụ thể với JDK 23/24/25/27 đã ở **mục 5.2**. Vì feature đã final từ Java 25, **không thêm `--enable-preview` cho Java 25/27 chỉ vì tên file còn nằm dưới thư mục `preview` của ví dụ gốc**.

### Khi nào nên dùng module import?

- Với bài học hoặc chương trình nhỏ, `import module java.base;` giúp giảm các dòng `import` thông thường.
- Với code lớn cần kiểm soát rõ dependency/type collision, `import java.util.List;` và `import` cụ thể vẫn là lựa chọn dễ đọc.
- Khi trộn nhiều module imports, tên kiểu có thể **xung đột** giữa packages; Java sẽ áp dụng quy tắc tên/độ ưu tiên của import, không cho phép lấy tùy ý.
- Không nhầm **module import declaration** với **module dependency**: module phải có mặt/được resolve đúng theo module graph khi cần, nhất là các module ngoài `java.base`.

## 9. Những tính năng Java 23 khác: giữ riêng preview/incubator

Không cần viết đầy đủ code cho mọi JEP mới thấy lý do **không dùng chung profile**:

### 9.1. Class-File API

- Java 23: **JEP 466, second preview**, package `java.lang.classfile`.
- Java 24: **JEP 484, API final**; sử dụng trong các công cụ sinh, đọc, chuyển đổi bytecode.
- Java 25/27: dùng API chính thức, nhưng các thay đổi API và class-file format ở các JDK mới vẫn phải kiểm tra theo Javadoc.

Nếu viết plugin để tạo `.class`, cần phân biệt **JDK API version** với **class file version được sinh**; JVM Java 23 không chạy lớp chỉ được thiết kế cho classfile major 71 của Java 27. Kiểm tra đầu ra bằng `javap -verbose` và chạy smoke tests trên runtime mục tiêu.

### 9.2. Compact source files / instance main

Java 23 dùng tên và đặc tả **JEP 477 (third preview)**; Java 24 có **JEP 495 (fourth preview)**; từ Java 25 có **JEP 512 final** với tên **Compact Source Files and Instance Main Methods**. Đừng dùng ví dụ `main()` tối giản thuộc phiên bản preview cũ làm contract source không thay đổi trên Java 25+.

Với code production cần có entry point ổn định trên nhiều JDK, vẫn có thể chọn:

```java
public class Main {
    public static void main(String[] args) {
        System.out.println("Portable entry point");
    }
}
```

Đoạn trên dùng ngôn ngữ Java chuẩn và không cần preview trên JDK 23/24/25/27.

### 9.3. Primitive patterns và Vector API

**Primitive patterns** bắt đầu preview tại Java 23 (**JEP 455**) và **vẫn là preview ở JDK 27 (JEP 532, fifth preview)**. Nên có **source/test profile riêng theo JDK** để kiểm tra kiểu chuyển đổi, exhaustiveness, dominance và syntax theo JEP của từng phiên bản. **Không biến `--enable-preview` của Java 23 thành một công tắc dùng chung cho JDK 27** rồi xem code chắc chắn tương thích.

**Vector API** là một **incubator module**: `jdk.incubator.vector`. Ví dụ **dành riêng cho JDK 23**:

```bash
"$JDK23_HOME/bin/javac" --add-modules jdk.incubator.vector \
    -d out/23-vector VectorDemo.java

"$JDK23_HOME/bin/java" --add-modules jdk.incubator.vector \
    -cp out/23-vector VectorDemo
```

`VectorDemo.java` ở đây là **tên minh họa**, không phải file có sẵn trong bài; cần tự tạo khi học module Vector. **Không tự thêm `--enable-preview` chỉ vì Vector API đang incubating.** Các vòng incubator JDK 24/25/27 có thể thay đổi API; phải đọc đúng JEP/Javadoc của từng release.

### 9.4. Structured Concurrency và Scoped Values

Java 23 thử nghiệm **Structured Concurrency** (JEP 480, third preview) và **Scoped Values** (JEP 481, third preview). **Scoped Values đã final từ Java 25 (JEP 506)**, trong khi **Structured Concurrency vẫn preview ở Java 27 (JEP 533, seventh preview)**.

Nếu nghiên cứu, **không gom hai API vào một nhóm “đều final từ 25”**. Đặc biệt các API `StructuredTaskScope` đã thay đổi giữa các lần preview, nên cần mã ví dụ **theo đúng release** và chạy tests riêng; chỉ đưa vào production khi đã chấp nhận ràng buộc preview và chính sách triển khai.

## 10. Cấu hình Maven: tách module/profile theo JDK

Với Maven, cấu hình nên cho biết **Java release** và **trạng thái preview** của từng module. Ví dụ một **`pom.xml` dành riêng cho bài thử Java 23 preview** có thể khai báo:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <maven.compiler.enablePreview>true</maven.compiler.enablePreview>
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
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Đây là đoạn cấu hình để đặt bên trong phần `project` của một POM**, không phải file XML độc lập. `enablePreview` của Maven Compiler Plugin được hỗ trợ từ **phiên bản 3.10.1**; `<argLine>` ở Surefire bảo đảm **test JVM** cũng bật preview khi có class preview.

**Không dùng đoạn cấu hình đó nguyên xi cho Java 24/25/27 ổn định.** Ví dụ nếu `Stream Gatherers` đã final trên Java 24, module chứa `GatherersExample` nên có `<release>24</release>` và **`<enablePreview>false</enablePreview>`** hoặc bỏ cấu hình preview. Với module import final trên Java 25/27 cũng vậy.

**Maven Toolchains:** thuộc tính `maven.compiler.release` **không tự chọn JDK binary**. Trong dự án nhiều JDK, cấu hình **Maven Toolchains Plugin** và toolchains của từng module/job, hoặc khởi chạy Maven với JDK phù hợp và kiểm tra compiler plugin đang thực sự sử dụng compiler nào. Đối với test, phải xác nhận **JVM của Surefire** theo toolchain; đừng suy rằng chỉ thay `<release>23</release>` đủ đảm bảo test chạy trên JDK 23.

**Khi dự án đã có JaCoCo/coverage hoặc `argLine` khác**, cần tích hợp `--enable-preview` vào tham số hiện có thay vì ghi đè mọi JVM args. **Chọn version plugin theo build policy và cập nhật bảo mật hiện tại của tổ chức**, không xem các version minh họa ở trên là “mới nhất mãi mãi”.

## 11. Cấu hình Gradle: dùng Java toolchains

Gradle cho phép chọn **JDK compiler** và cấu hình `--release`, cần phân biệt:

- **`java.toolchain.languageVersion`**: chọn **JDK toolchain** dùng cho compile/test/javadoc theo cấu hình.
- **`options.release`**: ràng buộc **ngôn ngữ/API/class-file target**.
- **`--enable-preview`**: chỉ bật khi ví dụ thuộc **preview của JDK thực đang compile**.

### Gradle Groovy DSL cho Java 23 preview

Ví dụ **`build.gradle` cho một subproject demo JDK 23 preview**:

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
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

Gradle phải **hỗ trợ chạy với phiên bản JVM của Gradle daemon** và có khả năng tìm/cấp JDK 23 toolchain; dùng phiên bản **Gradle wrapper tương thích**. Một JDK toolchain **không tự xuất hiện** nếu chưa cài hoặc chưa cấu hình nguồn tải; build nên fail với thông báo rõ ràng thay vì fallback nhầm JDK.

### Gradle Groovy DSL cho ví dụ ổn định trên Java 25

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
    // KHÔNG thêm --enable-preview cho API đã final.
}
```

Với mục tiêu Java 24 ổn định, đổi **cả** `languageVersion` và `options.release` thành **24**. Với Java 27 ổn định, đổi thành **27** và xác nhận phiên bản **Gradle wrapper** đã hỗ trợ toolchain/daemon cần thiết. Đừng đổi thành 27 trong một build mà source vẫn dựa vào **preview Java 23 không còn khớp đặc tả**.

**Nếu một module Java 27 thực sự dùng primitive patterns preview**, tạo **profile riêng** với `options.release = 27` và `options.compilerArgs += ['--enable-preview']`; đồng thời truyền cờ vào `Test` và `JavaExec` tương ứng. Không bật preview cho mọi subproject.

Với **một tác vụ Gradle `JavaExec` riêng** cần runtime khác toolchain mặc định, có thể chỉ định rõ launcher qua **`javaToolchains.launcherFor { languageVersion = JavaLanguageVersion.of(27) }`**. Đó là cách chọn **JDK thực thi** theo từng tác vụ; **không** dùng nó để chạy class đã biên dịch bằng **preview Java 23** trên JDK 27. Với code nguồn final/portable, hãy biên dịch lại theo release mục tiêu hoặc giữ class file standard có compatibility phù hợp.

### IDE và Gradle/Maven chạy các JVM khác nhau

Trong IntelliJ IDEA, Eclipse hoặc VS Code, hãy phân biệt **Project SDK/JDK**, **language level**, **Gradle JVM/Maven runner**, **toolchain** và **JVM chạy test**. Một dự án hiển thị “Java 23” trong editor nhưng compilation task thực dùng JDK 25 có thể gây lỗi khó hiểu. Dùng `java -version`, thông tin build tool và terminal để xác minh **thực tế đang dùng JDK nào**, không chỉ xem setting UI.

## 12. Chương trình chẩn đoán môi trường: runtime nào đang chạy?

Đoạn mã thuần Java dưới đây không dùng preview, phù hợp tất cả các JDK mục tiêu. Tạo file **`VersionAudit.java`**:

```java
public final class VersionAudit {
    public static void main(String[] args) {
        System.out.println("java.version: "
                + System.getProperty("java.version"));
        System.out.println("java.vendor: "
                + System.getProperty("java.vendor"));
        System.out.println("java.home: "
                + System.getProperty("java.home"));
        System.out.println("java.vm.name: "
                + System.getProperty("java.vm.name"));
        System.out.println("Runtime.feature: "
                + Runtime.version().feature());
        System.out.println("os.arch: "
                + System.getProperty("os.arch"));
    }
}
```

Biên dịch và chạy **riêng từng profile**, ví dụ:

```bash
# JDK23:
"$JDK23_HOME/bin/javac" --release 23 -d out/23-standard \
    VersionAudit.java
"$JDK23_HOME/bin/java" -cp out/23-standard VersionAudit

# JDK27: cùng source, output riêng.
"$JDK27_HOME/bin/javac" --release 27 -d out/27-stable \
    VersionAudit.java
"$JDK27_HOME/bin/java" -cp out/27-stable VersionAudit
```

**Kỳ vọng** `Runtime.version().feature()` bằng **23** khi chạy bằng `$JDK23_HOME/bin/java`, và bằng **27** khi chạy bằng `$JDK27_HOME/bin/java`. Nếu không đúng, kiểm tra biến môi trường hoặc launcher thực tế.

**Giới hạn:** `Runtime.version().feature()` cho biết JDK runtime đang chạy, **không chứng minh file `.class` đã được biên dịch cho release nào**. Kiểm tra class-file version bằng `javap -verbose`.

## 13. Kiểm thử CI theo release: không chỉ một lần `mvn test`

### 13.1. Ma trận CI khuyến nghị

| Job / profile | Compiler và runtime | Ví dụ chính | Cờ yêu cầu |
| --- | --- | --- | --- |
| `java23-standard` | **JDK 23** | Markdown Javadoc, `VersionAudit` | `--release 23`; **không preview** |
| `java23-preview` | **JDK 23** | `GatherersExample`, `ModuleImportExample` | `--enable-preview --release 23`, và `java --enable-preview` |
| `java24-gatherers-final` | **JDK 24** | `GatherersExample` | `--release 24`; **không preview** |
| `java24-module-import-preview` | **JDK 24** | `ModuleImportExample` | `--enable-preview --release 24` và run với preview |
| `java25-final` | **JDK 25** | Gatherers, module import, Javadoc | `--release 25`; **không preview** |
| `java27-final` | **JDK 27** | Gatherers, module import, Javadoc | `--release 27`; **không preview** |
| `java27-primitive-preview` | **JDK 27** | Mã primitive-pattern riêng theo **JEP 532** | `--enable-preview --release 27` và run với preview |
| `java27-vector-incubator` | **JDK 27** | Mã Vector riêng theo **JEP 537** | `--add-modules jdk.incubator.vector`; API có thể đổi |

Các job **Java 23** nhằm tái hiện phiên bản cũ để học/kiểm thử migration, **không** nên là nền tảng deploy mới lâu dài. CI cho production phải có ít nhất **runtime JDK đang được hỗ trợ** mà sản phẩm nhắm đến.

### 13.2. Điều kiện PASS cho mỗi job

1. Log `java -version`, `javac -version`, `java.home` và **JDK vendor/build**.
2. Clean output của riêng job trước khi compile.
3. Compiler flags đúng feature status **của phiên bản đó**.
4. Lệnh run/test dùng **JDK tương thích**, không lấy binary từ PATH một cách mơ hồ.
5. Kiểm tra output chương trình và Javadoc HTML (nếu có).
6. Với preview, kiểm tra **class-file major/minor**, không dùng artifact preview để deploy trên JDK khác.
7. Quản lý dependency/plugin/toolchain version theo lockfile hoặc build policy, có cache key **gồm JDK major**.

### 13.3. Những test nên chạy thêm khi nâng từ 23 lên 25/27

- **Compile correctness:** mã preview cũ có còn compile trên API final không? Chú ý đặc biệt Class-File API, Structured Concurrency.
- **Runtime behavior:** custom Stream Gatherers, xử lý virtual threads, JFR, GC và native libraries có hoạt động theo kỳ vọng không?
- **Documentation:** `///` Markdown Javadoc render đúng trên doclet mới, links/`@param`/Unicode vẫn hợp lệ.
- **Library compatibility:** transitive dependencies có hỗ trợ Java 25/27, classfile major và annotation processors tương ứng không?
- **Native/FFM/JNI:** xác minh permissions như `--enable-native-access` của JDK hiện tại, không copy cờ của ví dụ không dùng native.
- **Security and data:** chuẩn Unicode/TZDB, TLS/JCA provider, warnings về `sun.misc.Unsafe` có thể đổi khi nâng JDK.

**Không copy tất cả JVM flags Java 23 lên Java 27**. Một số cờ hoặc workaround nhằm giải quyết hành vi cũ có thể trở thành vô nghĩa hoặc xung đột với runtime mới. Luôn đối chiếu release notes và kiểm thử theo JDK thực.

## 14. Phân biệt các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý hiện hành |
| --- | --- | --- |
| `preview features are disabled by default` trên JDK 23 | Chưa bật preview khi dùng `import module` hoặc Gatherers | `javac --enable-preview --release 23` + `java --enable-preview`, với **JDK 23** |
| `invalid source release 23 with --enable-preview` trên javac JDK 25/27 | Preview chỉ hỗ trợ **release của chính compiler** | Dùng compiler JDK 23 để tái hiện preview 23, hoặc chuyển source sang API final trên JDK mới |
| `UnsupportedClassVersionError` khi chạy `.class` JDK 27 trên JDK 23 | Major version 71 mới hơn 67 | Biên dịch lại với `--release 23` nếu source/API cho phép |
| `UnsupportedClassVersionError` với preview class JDK 23 trên JDK 25 | Preview class minor 65535 và major chỉ được chạy **đúng release** | Recompile bằng JDK 25 theo API final |
| `NoClassDefFoundError` hoặc lỗi preview API | Trộn output cũ với mới hoặc thiếu feature flag | Clean profile output, dùng JDK/flags tương ứng |
| `NoClassDefFoundError: java/util/stream/Gatherers` trên JDK 23 | Compile/run không đồng nhất preview/runtime | Xác minh JDK23 preview và module/API availability |
| `cannot find symbol: import module` | Chạy compiler JDK thấp hơn 23 hoặc preview chưa bật | Xác nhận `javac -version`, chọn JDK23/24 preview hoặc JDK25+ final |
| `module not found: jdk.incubator.vector` | Runtime image thiếu incubator module | Dùng JDK distribution hỗ trợ Vector API hoặc loại phụ thuộc incubator |
| Javadoc `///` không render đúng | Dùng `javadoc` từ JDK trước 23, comment bị tách, tool/doclet không tương thích | Chọn JDK23+ javadoc, giữ nhóm `///` liên tiếp |
| `mvn test` qua nhưng `java` chạy tay lỗi | Maven compiler/test JVM khác launcher local | Log toolchain, Surefire `argLine` và java executable thực |
| Gradle build dùng JDK lạ dù đã đổi `JAVA_HOME` | Daemon/toolchain/IDE Gradle JVM khác nhau | Kiểm tra Gradle toolchain và daemon JVM, không chỉ biến môi trường |
| Preview và incubator bị gộp vào một cờ | Hai cơ chế dùng flags khác nhau | Preview: `--enable-preview`; incubator: `--add-modules` |
| JDK 27 vẫn yêu cầu preview cho primitive patterns | Tính năng chưa final (JEP 532) | Dùng đúng JDK 27 preview source/flags, không dùng “final syntax” giả định |
| Java 23 non-LTS đưa vào production Internet-facing mới | Bản cũ không còn cập nhật thông thường | Chọn JDK được hỗ trợ, chuyển ví dụ học sang mô hình production ổn định |

## 15. Bài tập thực hành và checklist

### Bài tập 1 — Kiểm tra version thực sự

Chạy `VersionAudit` bằng JDK 23 và JDK 27. Các dòng `Runtime.feature` phải lần lượt bằng **23** và **27**. Nếu source giống hệt nhưng output khác, đó là **khác runtime**, không phải bug ngôn ngữ Java.

### Bài tập 2 — Phân biệt trạng thái tính năng

Chạy `GatherersExample` trên JDK 23 và 24, kiểm tra kết quả đều là `[[A, B], [C, D], [E]]`. Tại sao flags khác? **JDK 23 preview, JDK 24 final**.

### Bài tập 3 — Module import qua bốn JDK

Chạy `ModuleImportExample` trên JDK 23/24/25/27. Ghi lại compiler flags: **23/24 preview**, **25/27 final**. Nếu build JDK 25 có `--enable-preview`, kiểm tra xem cờ đó còn thực sự cần cho **tính năng khác** hay chỉ là cấu hình copy từ JDK 23.

### Bài tập 4 — Đọc class-file version

Dùng `javap -verbose` trên các output của `ModuleImportExample`. Lớp preview JDK 23 dùng major **67** và minor **65535** nếu phụ thuộc preview; lớp JDK 25 final dùng major **69**, minor **0**. Không copy artifact từ profile này sang profile khác.

### Bài tập 5 — Markdown Javadoc

Sinh tài liệu `DocMarkdownExample` trên JDK 23 rồi trên JDK 27, **dùng hai output folders khác nhau**. Kiểm tra heading, `{@link}` và `@param` được render đúng, so sánh HTML đã tạo mà không ép output phải giống byte-for-byte.

### Bài tập 6 — Một JDK 27 không đồng nghĩa hết preview

Primitive patterns trong Java 27 đã final chưa? **Chưa**, vẫn **fifth preview theo JEP 532**. Vector API đã final chưa? **Chưa**, vẫn incubator ở JDK 27 theo JEP 537.

### Checklist trước khi chạy bài học hoặc merge code

- [ ] Xác định đúng **JDK compiler, JDK runtime, Javadoc generator** và JDK build của CI.
- [ ] Tách `samples/java23/...` khỏi các nguồn `java24/25/27` khi cú pháp/API cần profile khác.
- [ ] Tách thư mục `out/23-preview`, `out/24-stable`, `out/25-stable`, `out/27-stable`.
- [ ] Dùng `--release N` để chặn API quá mới, **không** dùng nó thay JDK thật.
- [ ] Preview của **JDK N** phải compile với `javac` của **JDK N**, runtime đúng release và `--enable-preview`.
- [ ] Không bật preview cho **Markdown Javadoc**, **Stream Gatherers JDK24+**, **module imports JDK25+** chỉ vì bài học bắt đầu từ Java 23.
- [ ] Vector incubator dùng `--add-modules jdk.incubator.vector` đúng version và test API.
- [ ] Không cố chạy **class file preview của JDK 23** trực tiếp trên JDK 25/27.
- [ ] Maven/Gradle/IDE có toolchain rõ ràng và flags compile/test khớp nhau.
- [ ] CI có các jobs theo **JDK 23/24/25/27** với mục đích rõ ràng; production chạy trên JDK còn được hỗ trợ.
- [ ] Không coi “biên dịch thành công” là đủ; test Javadoc, preview semantics, provider, native và runtime behaviors.
- [ ] Không áp dụng ví dụ legacy/preview của Java 23 như hướng dẫn production mới khi API final đã có trên JDK hiện đại.

## Tài liệu chính thức còn áp dụng

1. [Oracle Java 23 — Preview Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): quy tắc bật preview ở compile/runtime và tương thích theo release.
2. [Oracle Java 23 — `javac`](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) và [Oracle Java 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`/`--enable-preview`/`-d`.
3. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): `///` final từ JDK 23; [Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html).
4. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) và [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): tình trạng preview/incubator và thay đổi qua từng release.
5. [Oracle — Preview API List for Java 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html): `ClassFile`, `Gatherers`, `ScopedValue` và các API preview của JDK 23.
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html), [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): trạng thái module imports, compact source files và primitive patterns.
7. [OpenJDK — JEP 467 (Markdown Javadoc)](https://openjdk.org/jeps/467), [JEP 473 (Gatherers, Preview)](https://openjdk.org/jeps/473), [JEP 485 (Gatherers Final)](https://openjdk.org/jeps/485).
8. [OpenJDK — JEP 466 (Class-File API Preview)](https://openjdk.org/jeps/466), [JEP 484 (Class-File API Final)](https://openjdk.org/jeps/484).
9. [OpenJDK — JEP 476 (Module Imports Preview)](https://openjdk.org/jeps/476), [JEP 494 (Second Preview)](https://openjdk.org/jeps/494), [JEP 511 (Module Imports Final)](https://openjdk.org/jeps/511).
10. [OpenJDK — JEP 512 (Compact Source Files Final)](https://openjdk.org/jeps/512), [JEP 506 (Scoped Values Final)](https://openjdk.org/jeps/506), [JEP 532 (Primitive Patterns Fifth Preview)](https://openjdk.org/jeps/532), [JEP 537 (Vector API Twelfth Incubator)](https://openjdk.org/jeps/537).
11. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html), [Gradle — Building Java Projects (Preview Features)](https://docs.gradle.org/current/userguide/building_java_projects.html): toolchain, `options.release`, flags trong compile/test/run.
12. [Apache Maven — Compiler Plugin `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): cách bật preview cho dự án Maven và yêu cầu phiên bản plugin.
