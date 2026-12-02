# Giải nén JAR với `--keep-old-files` và `--dir` trong công cụ `jar` của JDK 24

## 1. Vì sao hai tùy chọn giải nén này quan trọng?

Một file **JAR** (*Java Archive*) là một archive dựa trên định dạng ZIP, thường chứa file `.class`, resources, metadata trong `META-INF/` và đôi khi cả module descriptor `module-info.class`. Khi điều tra một dependency, kiểm tra resources, giải nén bản build để so sánh hoặc chuẩn bị bản phân phối, chúng ta thường cần dùng **công cụ `jar`** đi kèm JDK.

Trước đây, khi giải nén bằng `jar -xf app.jar`, các entries được đưa về **thư mục làm việc hiện tại**; nếu một file đã tồn tại cùng đường dẫn, bản từ archive có thể **ghi đè** nó. Điều này không thuận tiện khi bạn muốn bảo vệ file đã chỉnh tay hoặc đưa archive vào **một thư mục đích riêng** mà không đổi working directory.

**JDK 24** bổ sung hai khả năng cho thao tác giải nén:

1. **JDK-8335912:** `-k` hoặc `--keep-old-files` — **không ghi đè file đã tồn tại** ở đích.
2. **JDK-8173970:** `--dir DIR` hoặc `-C DIR` **trong chế độ extract** — đưa các entries vào **DIR**, thay vì buộc giải nén vào working directory.

Đây là bài học **“Giải nén JAR với --keep-old-files và --dir trong công cụ jar của JDK 24”** thuộc chương **Công cụ và quan sát runtime** của module **JAVA_VERSION_JAVA24**. Dù đề mục thuộc chương công cụ, `jar` là **tool thao tác archive**, không phải hệ thống giám sát runtime như JFR hoặc JMX. Nó giúp kiểm tra nội dung trước/sau giải nén và phục vụ điều tra hoặc deployment tooling.

> **Trạng thái cập nhật ngày 29/11/2026:** Cả `--keep-old-files` và `--dir` đã có chính thức trong **JDK 24**, tiếp tục được tài liệu hóa ở **JDK 25–27**. Chúng **không phải tính năng preview** và không cần `--enable-preview`. Khi build workflow mới, ưu tiên cú pháp dài rõ nghĩa; cú pháp ngắn `jar -xkf file.jar -C out` vẫn hợp lệ. **`--keep-old-files` không phải cơ chế xác thực nguồn JAR, kiểm tra toàn vẹn hay triển khai bản cập nhật có tính nguyên tử**.

Nguồn: [Oracle JDK 24 Consolidated Release Notes — JDK-8335912 và JDK-8173970](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 24 `jar` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html) và [Oracle JDK 27 `jar` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html).

**Sau bài này**, bạn có thể chọn chính xác khi nào overwrite hoặc keep; giải nén vào folder tách biệt; giải nén một entry cụ thể; phân biệt ý nghĩa `-C` khi tạo với khi giải nén; kiểm tra kết quả trên nhiều hệ điều hành; và tránh nhầm lẫn giữa bảo vệ file hiện có với bảo vệ khỏi archive không đáng tin cậy.

## 2. Tổng quan những chế độ `jar` liên quan

### 2.1. `jar` là chương trình đi kèm **JDK**

Để xác định đang dùng công cụ của bản JDK nào:

```bash
java --version
jar --version
jar --help
```

Nếu `java` đến từ JDK 24 nhưng `jar` trong `PATH` đến từ JDK 21 hoặc một bản phân phối khác, tùy chọn mới có thể không tồn tại hoặc khác hành vi. Trên môi trường quản lý nhiều JDK, nên gọi **`$JAVA_HOME/bin/jar`** (Bash/Linux/macOS) hoặc đường dẫn `%JAVA_HOME%\bin\jar.exe`/`$env:JAVA_HOME\bin\jar.exe` theo shell Windows để cùng toolchain.

| Thao tác | Lệnh cơ bản | Ý nghĩa |
| --- | --- | --- |
| **Create** | `jar --create --file demo.jar -C classes .` | Tạo JAR từ files trong `classes`; `-C` lúc này xử lý **nguồn input** |
| **List** | `jar --list --file demo.jar` | Liệt kê **tên các entries** mà không giải nén |
| **Extract** | `jar --extract --file demo.jar` | Giải nén **tất cả entries vào working directory**, có thể ghi đè |
| **Extract vào đích** | `jar --extract --file demo.jar --dir out` | Đưa entries vào `out`, mặc định vẫn ghi đè file trùng |
| **Extract không ghi đè** | `jar --extract --keep-old-files --file demo.jar` | Giải nén vào working directory, giữ files có sẵn |
| **Kết hợp** | `jar --extract --keep-old-files --file demo.jar --dir out` | Giải nén vào `out` và **bảo toàn những file đã tồn tại** |
| **Xem rõ entries đang xử lý** | `jar --extract --verbose --file demo.jar --dir out` | In thông tin giải nén cho việc chẩn đoán |

**`-x` và `--extract` là cùng một mode**, `-f`/`--file` xác định file nguồn; `-t`/`--list` chỉ đọc bảng nội dung; `-v`/`--verbose` thêm thông tin. **`-k` và `--dir` là tùy chọn của extract**, không làm đổi cách `jar --create` hay `java -jar` hoạt động.

### 2.2. Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A[Cần inspect hay trích xuất JAR?] --> B{Chỉ xem danh sách entries?}
    B -->|Có| L[jar --list --file archive.jar]
    B -->|Không| C{Có thư mục đích riêng?}
    C -->|Có| D[Thêm --dir OUT]
    C -->|Không| E[Đích là working directory]
    D --> F{Giữ file đang tồn tại?}
    E --> F
    F -->|Có| K[Thêm --keep-old-files]
    F -->|Không| O[Mặc định: cho phép ghi đè]
    K --> V[Giải nén và kiểm tra kết quả]
    O --> V
```

## 3. `--keep-old-files`: không ghi đè các file ở đích

### 3.1. Hành vi chính xác theo JDK 24 manual

`--keep-old-files` viết ngắn là `-k` và **chỉ có hiệu lực với extract**. Khi một entry tương ứng với file đã tồn tại trong thư mục đích, tool **bỏ qua việc ghi đè** file đó. Các entries **chưa tồn tại** vẫn được giải nén bình thường.

Giả sử `app.jar` chứa:

```text
META-INF/
META-INF/MANIFEST.MF
config/app.properties        -> "FROM_ARCHIVE"
docs/readme.txt              -> "README_IN_ARCHIVE"
docs/new.txt                 -> "NEW_IN_ARCHIVE"
```

Và thư mục đích đã có:

```text
out/
└── config/
    └── app.properties       -> "LOCAL_EDIT"
```

| Lệnh | `out/config/app.properties` sau extract | `out/docs/new.txt` |
| --- | --- | --- |
| `jar --extract --file app.jar --dir out` | **`FROM_ARCHIVE`** — bị ghi đè | Được tạo từ JAR |
| `jar --extract --keep-old-files --file app.jar --dir out` | **`LOCAL_EDIT`** — giữ nguyên | Được tạo từ JAR |

Đây là ví dụ lý tưởng với **file thông thường**, không có race với tiến trình khác và không có lỗi permission. Kết quả thực tế còn phụ thuộc quyền filesystem, case sensitivity, path collision và trạng thái thư mục.

### 3.2. Trùng tên **ngay bên trong JAR** cũng bị ảnh hưởng

Một archive được tạo từ các công cụ ZIP khác có thể chứa **nhiều entries có cùng tên**. Oracle `jar` manual nêu:

- **Không có `-k`:** mỗi bản copy được giải nén; **bản xuất hiện sau** có thể thay thế bản xuất hiện trước.
- **Có `-k`:** sau khi entry đầu tiên đã tạo file đích, những entries trùng tên đến sau **không ghi đè** được bản đầu tiên.

Tuy nhiên, JAR có duplicate entry names **có thể gây khác biệt cách đọc giữa nhiều thư viện/runtime**, nên **không** dựa vào thứ tự duplicate để lưu nhiều phiên bản cấu hình hợp lệ. Thay vào đó, **sửa hoặc từ chối archive bất thường**, chọn artifact tin cậy và sử dụng tên entries duy nhất.

**Case sensitivity:** Một filesystem có thể xem `Config/App.properties` và `config/app.properties` là cùng file (thường gặp ở cấu hình mặc định của Windows, một số macOS), trong khi filesystem khác xem đó là hai files. `--keep-old-files` phải được đánh giá theo **quy tắc filesystem đích**. Đừng tạo một bản phát hành dựa vào việc hai đường dẫn chỉ khác chữ hoa/thường sẽ luôn được phân biệt.

### 3.3. Không nhầm “giữ cũ” với “chỉ giải nén nếu an toàn”

`-k` chỉ thực hiện chính sách **bảo toàn đường dẫn đã tồn tại**. Nó **không**:

- Xác thực ai tạo JAR, chữ ký điện tử của JAR hoặc SHA-256 checksum.
- Kiểm tra nội dung có mã độc, cấu hình bí mật hay class nguy hiểm.
- Bảo đảm rằng **đường dẫn do archive cung cấp** không có vấn đề an toàn trong mọi trường hợp.
- Cam kết toàn bộ thao tác **atomic** hoặc rollback nếu xảy ra lỗi giữa chừng.
- Bảo đảm tất cả files trong archive đều đã được cập nhật đồng bộ.

Một hệ thống đã có `app.properties` bản cũ có thể **không nhận một thay đổi cấu hình bắt buộc** trong archive mới vì `-k` giữ bản cũ. Do đó, sử dụng `-k` cho **merge resources có kiểm soát**, không mặc định coi nó là chiến lược upgrade/patch application đầy đủ.

## 4. `--dir`: giải nén vào folder mong muốn

### 4.1. Cú pháp rõ ràng

```bash
# Giải nén toàn bộ archive vào một đích riêng.
jar --extract --file app.jar --dir extracted

# Vẫn chọn đích riêng, nhưng không ghi đè những file đã tồn tại.
jar --extract --file app.jar --dir extracted --keep-old-files

# Tương đương bằng short options:
jar -xf app.jar -C extracted
jar -xkf app.jar -C extracted
```

Thư mục `extracted` được dùng làm **gốc của cây file được giải nén**. Nếu JAR chứa `assets/icons/logo.png`, đích là `extracted/assets/icons/logo.png` — **không** phải `extracted/logo.png`. Tool không có khái niệm “strip leading directories” như một số archive tools khác.

Để quy trình dễ kiểm soát trên nhiều môi trường, **tạo/kiểm tra thư mục đích trước khi chạy**, đặt quyền phù hợp và ưu tiên một thư mục **riêng biệt**, không chứa files quan trọng. `--dir` không có nghĩa đây là một sandbox bảo mật.

### 4.2. `-C` có ý nghĩa khác nhau giữa create và extract

| Mode | `-C DIR` làm gì? | Ví dụ |
| --- | --- | --- |
| **Create** (`-c`) | Chuyển tới `DIR` để **lấy input files**; phần đường dẫn bên ngoài DIR không được đưa nguyên vào entries | `jar --create --file app.jar -C classes .` |
| **Extract** (`-x`) | Chọn **directory nhận output**, tương đương `--dir DIR` | `jar --extract --file app.jar -C extracted` |

Trong **extract mode**, `-C` **chỉ được chỉ định một lần** (Oracle JDK 24 manual). Đừng giả định những cú pháp áp dụng cho `create` — như nhiều nhóm `-C source1 . -C source2 .` — cũng sẽ có nghĩa hợp lệ khi `extract`.

Một điểm dễ sai: `--dir` chọn **đích**, không thay thư mục dùng để tìm **file JAR nguồn**. Với:

```bash
jar --extract --file build/output/app.jar --dir extracted
```

`build/output/app.jar` được tìm theo **working directory của command**, còn `extracted` là đường dẫn đích. Trong automation, dùng **đường dẫn tuyệt đối hoặc đường dẫn relative rõ ràng**, đặc biệt khi shell/script đang chạy ở thư mục không cố định.

### 4.3. Vì sao không dùng `cd` thay cho `--dir`?

Trước khi có cờ mới, nhiều script làm:

```bash
# KIỂU LỊCH SỬ: phải thay đổi working directory và dễ sai đường dẫn nguồn.
cd extracted
jar -xf ../app.jar
```

Ngày nay, cú pháp sau rõ hơn, đặc biệt trong CI/CD:

```bash
jar --extract --file app.jar --dir extracted
```

Nó tránh cần đổi **working directory của shell** cho việc giải nén. Điều này giúp giảm lỗi nếu những lệnh tiếp theo còn phụ thuộc vào đường dẫn hiện tại. Kiểu `cd` **không phải API bị cấm**, chỉ không cần thiết khi dùng JDK 24+.

## 5. Lab ngắn dùng Bash: chứng minh file cũ được bảo toàn

Ví dụ dưới đây dành cho **Linux/macOS Bash**, chạy trong **một thư mục thực hành riêng** và chủ động tạo files giả. Nó không đòi một JAR tải từ Internet.

```bash
# Bước 1: tạo nguồn và thư mục đích riêng.
mkdir -p jar-demo/source/config jar-demo/dest/config
cd jar-demo

# Bước 2: file sẽ được đóng gói vào JAR.
printf 'FROM_JAR\n' > source/config/app.properties
printf 'NEW_FILE\n' > source/config/new.properties
jar --create --file demo.jar -C source .

# Bước 3: giả lập một file đã chỉnh tay trong đích.
printf 'LOCAL_EDIT\n' > dest/config/app.properties

# Bước 4: giải nén bằng hai tùy chọn mới của JDK 24.
jar --extract --file demo.jar --dir dest --keep-old-files

# Bước 5: kiểm tra. File hiện có phải được giữ; file mới được tạo.
cat dest/config/app.properties
cat dest/config/new.properties

# Bước 6: nếu muốn xem cách overwrite mặc định hoạt động:
jar --extract --file demo.jar --dir dest
cat dest/config/app.properties
```

Kết quả logic của ba lệnh `cat` ở cuối:

```text
LOCAL_EDIT
NEW_FILE
FROM_JAR
```

**Chú ý:** bước 6 **cố tình ghi đè** `dest/config/app.properties` trong thư mục lab. **Không** thực hiện bước 6 trên thư mục cài đặt ứng dụng hoặc nơi lưu dữ liệu thật. `jar --create` có thể thêm metadata như `META-INF/MANIFEST.MF`; điều đó bình thường và không ảnh hưởng kết quả `config/`.

Với **PowerShell trên Windows**, có thể tạo cùng tình huống bằng:

```powershell
New-Item -ItemType Directory -Force -Path .\jar-demo\source\config, .\jar-demo\dest\config | Out-Null
Set-Content -Path .\jar-demo\source\config\app.properties -Value FROM_JAR
Set-Content -Path .\jar-demo\source\config\new.properties -Value NEW_FILE
Set-Location .\jar-demo
jar --create --file demo.jar -C source .
Set-Content -Path .\dest\config\app.properties -Value LOCAL_EDIT
jar --extract --file demo.jar --dir dest --keep-old-files
Get-Content .\dest\config\app.properties
Get-Content .\dest\config\new.properties
```

Với PowerShell, `-C` là **option riêng của `jar`**, không phải dấu chuyển directory của PowerShell. Nếu cần quay lại working directory cũ sau lab, dùng `Set-Location ..` hoặc mở một terminal riêng.

## 6. Lab Java 24 độc lập: tạo JAR, gọi `jar` và tự kiểm chứng kết quả

Trong automation cần hoạt động trên **Windows, Linux và macOS**, có thể tạo một **program Java chỉ dùng API chuẩn** để chuẩn bị archive thử nghiệm và gọi `jar` của **chính JDK đang chạy**. Ví dụ sau dùng `JarOutputStream`, `Files.createTempDirectory` và `ProcessBuilder`.

**Ưu điểm:** Code không phụ thuộc `printf`/`cat` hoặc cú pháp shell, tự tạo dữ liệu mẫu vào một **temporary directory mới**. Không giải nén vào thư mục source của dự án hoặc ghi đè files đang có trên máy người học.

Tạo file `JarExtractModes24.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;

public class JarExtractModes24 {
    private static void add(JarOutputStream out, String name, String value)
            throws IOException {
        out.putNextEntry(new JarEntry(name));
        out.write(value.getBytes(StandardCharsets.UTF_8));
        out.closeEntry();
    }

    private static void extract(Path archive, Path target, boolean keepOld)
            throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        String executable = windows ? "jar.exe" : "jar";
        Path jarTool = Path.of(
                System.getProperty("java.home"), "bin", executable);

        List<String> command = new ArrayList<>(List.of(
                jarTool.toString(),
                "--extract", "--file", archive.toString(),
                "--dir", target.toString()));
        if (keepOld) {
            command.add("--keep-old-files");
        }

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();
        String output;
        try (var in = process.getInputStream()) {
            output = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        int code = process.waitFor();
        if (code != 0) {
            throw new IllegalStateException(
                    "jar extract failed (exit=" + code + "): " + output);
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("jdk24-jar-extract-");
        Path archive = root.resolve("demo.jar");

        // Tạo các entries hợp lệ có tên duy nhất, chỉ chứa dữ liệu giả.
        try (JarOutputStream out =
                new JarOutputStream(Files.newOutputStream(archive))) {
            add(out, "docs/readme.txt", "FROM_ARCHIVE");
            add(out, "docs/new.txt", "NEW_FROM_ARCHIVE");
        }

        Path keep = root.resolve("keep");
        Path overwrite = root.resolve("overwrite");
        for (Path target : List.of(keep, overwrite)) {
            Files.createDirectories(target.resolve("docs"));
            Files.writeString(target.resolve("docs/readme.txt"), "LOCAL_EDIT");
        }

        extract(archive, keep, true);        // Có --keep-old-files.
        extract(archive, overwrite, false);  // Mặc định ghi đè.

        String kept = Files.readString(keep.resolve("docs/readme.txt"));
        String replaced = Files.readString(overwrite.resolve("docs/readme.txt"));
        String added = Files.readString(keep.resolve("docs/new.txt"));

        if (!kept.equals("LOCAL_EDIT")
                || !replaced.equals("FROM_ARCHIVE")
                || !added.equals("NEW_FROM_ARCHIVE")) {
            throw new AssertionError("Unexpected jar extraction behavior");
        }

        System.out.println("keep/readme=" + kept);
        System.out.println("overwrite/readme=" + replaced);
        System.out.println("keep/new=" + added);
        System.out.println("sandbox=" + root);
    }
}
```

Chạy bằng **JDK 24+**:

```bash
javac --release 24 JarExtractModes24.java
java JarExtractModes24
```

Đầu ra logic (đường dẫn `sandbox` thay đổi theo OS/lần chạy):

```text
keep/readme=LOCAL_EDIT
overwrite/readme=FROM_ARCHIVE
keep/new=NEW_FROM_ARCHIVE
sandbox=<temporary-directory>
```

**Giới hạn của lab:**

- `java.home/bin/jar` chỉ tồn tại nếu chương trình đang chạy trên **JDK image có công cụ `jar`**, không phải custom runtime image đã cắt bỏ tools. Nếu không tìm thấy, chạy lab bằng một JDK đầy đủ.
- `JarOutputStream` tạo một archive JAR/ZIP hợp lệ từ entries **do ta kiểm soát**, không dùng JAR ngoài Internet. Không đưa arbitrary untrusted entry paths vào chương trình thực tế mà thiếu path validation.
- `Files.createTempDirectory` tạo directory tạm **thật** và ví dụ **giữ nó lại để người học kiểm tra**. Khi không cần, xóa folder này theo cách an toàn và đúng quyền; không chạy recursive delete trên đường dẫn không xác định.
- Ví dụ kiểm tra tính năng cơ bản, **không phải** performance benchmark hoặc kiểm thử file races/symlinks và mọi filesystem.

## 7. Giải nén **chọn lọc** thay vì toàn bộ JAR

Oracle `jar` manual cho phép mode `extract` lấy những **named entries** thay vì toàn bộ archive. Ví dụ khi `demo.jar` chứa `config/app.properties`:

```bash
# Xem đúng tên và đường dẫn của entry trước khi chọn.
jar --list --file demo.jar

# Chỉ giải nén một resource cụ thể vào folder review.
jar --extract --file demo.jar --dir review config/app.properties

# Nếu file review/config/app.properties đã tồn tại, giữ bản hiện tại.
jar --extract --keep-old-files --file demo.jar \
    --dir review config/app.properties
```

Lệnh chỉ có ý nghĩa nếu archive thật sự chứa `config/app.properties`. Chữ hoa/thường và dấu `/` trong tên entry **phải khớp** với nội dung JAR. `--dir review` không loại `config/` khỏi đường dẫn đích; file vẫn nằm ở `review/config/app.properties`.

**Giải nén chọn lọc không thay thế việc xem toàn archive** khi điều tra tính hợp lệ của artifact. JAR có thể chứa `META-INF/`, chữ ký, multi-release classes hoặc resources khác ảnh hưởng behavior runtime mà bạn chưa thấy nếu chỉ mở một file.

## 8. Đọc đúng cấu trúc JAR, bao gồm manifest và multi-release entries

### 8.1. Một JAR có thể chứa nhiều hơn files ứng dụng

```text
sample.jar
  ├── META-INF/
  │    ├── MANIFEST.MF
  │    └── versions/
  │         └── 24/com/example/Feature.class
  ├── module-info.class            (nếu là explicit modular JAR)
  ├── com/example/Main.class
  └── config/app.properties
```

**Multi-release JAR** lưu các class/resources chuyên cho một số JDK ở `META-INF/versions/N/`. `jar --extract` **giữ cấu trúc các entries** trên disk; nó **không tự chọn** một class version theo JDK rồi ghi đè `com/example/Main.class` tương ứng. Việc chọn class cho runtime là quy tắc **JAR class loading**, không phải quy tắc flatten folder của extraction.

**Manifest và chữ ký:** Các entries như `META-INF/MANIFEST.MF` và `META-INF/*.SF`/`*.RSA`/`*.EC` có thể liên quan tới cơ chế ký JAR. Việc giải nén **không tự xác minh** danh tính nhà phát hành hay certificate chain. Nếu audit artifact, xem thêm công cụ **`jarsigner`** và chính sách trust tương ứng.

### 8.2. `--keep-old-files` có thể tạo cây kết quả **trộn phiên bản**

Giả sử `out/` đã chứa `module-info.class` và một số `com/example/*.class` từ lần giải nén trước. Dùng `-k` để trích xuất bản mới sẽ giữ **các class cũ trùng tên**, đồng thời thêm những class mới chưa có. Kết quả là **một cây thư mục chưa chắc tương ứng với bất kỳ version nào của JAR**.

Điều này có thể gây lỗi khó thấy nếu dùng `out/` như một ứng dụng đã triển khai, build artifact hoặc classpath. **Khuyến nghị:** với release builds, **giải nén vào directory mới, trống và có version riêng**, kiểm tra/copy tài nguyên cần giữ theo chính sách rõ ràng. `-k` phù hợp với thao tác bảo vệ một vài files trong quá trình kiểm tra, **không phải merge semantically correct** cho binary application upgrade.

## 9. An toàn và toàn vẹn: không coi `-k` hay `--dir` là sandbox

Giải nén archive có nguồn không tin cậy có thể tạo rủi ro nếu file names, symlinks, kích thước hoặc nội dung được kiểm tra chưa đầy đủ. Các biện pháp phù hợp gồm:

1. **Xác định provenance trước khi giải nén:** artifact repository/đường phân phối đáng tin, checksum từ nguồn tin cậy hoặc chữ ký được xác minh đúng policy.
2. **Kiểm tra danh sách entries:** `jar --list --file archive.jar`; chú ý tên trùng, tên trống/bất thường, paths tuyệt đối, `..`, ký tự ngăn cách không phù hợp OS, files quá lớn. Việc liệt kê chỉ là **bước kiểm tra ban đầu**.
3. **Chọn đích mới nằm dưới quyền quản lý:** không dùng `--dir /`, home directory, thư mục cài đặt hệ thống, secrets hoặc source tree quan trọng. Kiểm tra parent directory và filesystem permissions.
4. **Không theo symlinks không tin cậy:** tạo staging directory **mới** và bảo đảm parent/descendant paths không bị tiến trình khác thay đổi trong lúc extract. `-k` **không phải bảo vệ tổng quát khỏi symlink/path attacks**.
5. **Đặt giới hạn tài nguyên:** tránh untrusted ZIP bombs/decompression exhaustion, giới hạn dung lượng, số entries, thời gian và disk quota bằng pipeline có công cụ thích hợp.
6. **Kiểm tra sau giải nén:** danh sách, hash/contents, quyền, cấu trúc và các files mới/cũ; chỉ phát hành artifact khi kết quả khớp manifest/kỳ vọng.
7. **Dùng staging và publish có kiểm soát:** tránh trực tiếp giải nén lên thư mục production đang chạy. Không tuyên bố một lệnh `jar --extract` bảo đảm transaction/rollback.

**Không nên khẳng định tool chắc chắn có/không có một lỗ hổng cụ thể trên mọi patch level.** Rủi ro path traversal khi giải nén ZIP nói chung đã được ghi nhận, nhưng mức bảo vệ phụ thuộc **jar implementation, JDK security updates, filesystem và cách pipeline tạo/cài files**. Dù tool có kiểm tra một số tên entry, vẫn nên cô lập thao tác với archive không tin cậy.

### 9.1. `jar --validate` trên JDK mới hơn

**Oracle JDK 25** đã **nâng cấp `jar --validate`** để phát hiện và cảnh báo các vấn đề như **duplicate entry names, paths tuyệt đối, backslashes, `.`/`..` path elements và bất nhất ZIP headers**. Oracle `jar` manual **JDK 25–27** ghi rõ hành vi kiểm tra này.

```bash
# Dùng JDK 25–27 có hỗ trợ --validate theo manual.
jar --validate --file archive.jar
```

Trong bài thực hành **JDK 24**, không dựa vào tập kiểm tra nâng cao của **JDK 25** như một tính năng đã có/chạy giống hệt trên JDK 24. Hãy đọc `jar --help` **của JDK đang sử dụng** và dùng một bước validation độc lập phù hợp nếu pipeline cần kiểm tra entry paths/duplicates trước khi extract.

**`--validate` không chứng minh code an toàn, không thay kiểm tra chữ ký, trust chain hoặc giới hạn decompression**. Việc lệnh kết thúc thành công (trên JDK hỗ trợ) chỉ nói rằng các hạng mục nó kiểm tra không phát hiện lỗi theo hợp đồng của tool.

### 9.2. Xác thực chữ ký và checksum là nhiệm vụ khác

```bash
# Liệt kê entries, không chứng minh authenticity.
jar --list --file release.jar

# Nếu JAR được ký và policy yêu cầu, kiểm tra signature/digest bằng jarsigner.
jarsigner -verify -verbose -certs release.jar
```

Kết quả của `jarsigner` cần được diễn giải theo **trust policy và certificate validation** của hệ thống. Không coi “JAR có signature entries” hoặc “một digest khớp do attacker tự cung cấp” là xác thực nhà phát hành.

Khi chỉ muốn kiểm tra SHA-256 trên artifact đã được phân phối:

```bash
# Linux/macOS (nếu có sha256sum):
sha256sum release.jar
```

Trên Windows PowerShell dùng `Get-FileHash -Algorithm SHA256 release.jar`. So với **digest đã nhận từ kênh đáng tin**, không so với một checksum tải cùng kênh không xác thực với JAR.

## 10. Hành vi ở các phiên bản JDK và khả năng tương thích script

| Phiên bản | `--keep-old-files` / `-k` | `--dir` / extract `-C` | Ghi chú |
| --- | --- | --- | --- |
| **JDK 24** | **Có, bổ sung JDK-8335912** | **Có, bổ sung JDK-8173970** | Hai tính năng cốt lõi của bài |
| **JDK 25** | **Còn được hỗ trợ** | **Còn được hỗ trợ** | `jar --validate` có kiểm tra nâng cao theo JDK-8345431 |
| **JDK 26** | **Còn được hỗ trợ** | **Còn được hỗ trợ** | Cần xác minh vendor/toolchain trong CI |
| **JDK 27** | **Còn được hỗ trợ** | **Còn được hỗ trợ** | Oracle `jar` manual tiếp tục mô tả cả hai |

Một dự án có thể dùng JDK 21 LTS hoặc các nhánh update đã được **backport** `-k`, nhưng **không suy từ số major version** rằng mọi nhánh JDK cũ đều có đủ hai cờ. **Yêu cầu `jar --help` trên chính runtime/toolchain mục tiêu** và ghi rõ minimum supported JDK build cho script. Với script **chỉ target JDK 24+**, cú pháp được dùng trong bài là phù hợp.

### 10.1. Lưu ý về `java -jar`

`java -jar app.jar` dùng JAR như **artifact để khởi chạy**. Nó **không** tự giải nén ra thư mục đích như `jar --extract` và không chấp nhận `--keep-old-files` hay `--dir` như option tương đương. Đừng đưa `-k` cho `java` với kỳ vọng bảo vệ files khi chạy ứng dụng.

### 10.2. Khác biệt giữa `jar`, `unzip`, `jlink` và `jpackage`

- `jar`: tạo/list/extract/update JAR (ZIP-based archive).
- `unzip`/các ZIP tools: có thể có các cờ overwrite/path khác nhau, **không dùng chung cú pháp như `jar` một cách mù quáng**.
- `jlink`: xây **custom runtime image** từ modules, không phải tùy chọn của `jar --extract`.
- `jpackage`: tạo **installer/app bundle**, có chính sách đóng gói/OS riêng.

Các công cụ này giải quyết **khác bài toán**. Một ứng dụng cần deployment an toàn không nên coi `jar --extract --keep-old-files` là thay thế cho package manager, installer, artifact repository hay rollout system.

## 11. Chẩn đoán lỗi thông dụng

| Dấu hiệu | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `Unrecognized option: --keep-old-files` / option không được hỗ trợ | `jar` trong `PATH` không đúng JDK hoặc bản build cũ | `jar --version` / `jar --help`; dùng tool của JDK 24+ |
| `--dir` không có tác dụng mong đợi | Nhầm nơi tìm JAR nguồn với folder output | Kiểm tra working directory, đường dẫn `--file` và `--dir` độc lập |
| Gọi `-C` hai lần khi extract | Trong extract mode chỉ chấp nhận một `-C` theo manual | Dùng một `--dir OUT` hoặc `-C OUT` |
| File đã chỉnh tay bị ghi đè | Thiếu `--keep-old-files` | Dùng `-k` nếu thật sự muốn giữ file cũ, hoặc staging mới |
| File cần update vẫn là bản cũ | Đang dùng `-k` nên file trùng tên **được giữ** | Dùng đích sạch khi cần bản mới đồng bộ |
| Mới extract nhưng file không nằm ở root folder | Archive chứa đường dẫn con như `config/app.properties` | Tìm `OUT/config/app.properties`, không đoán tool tự strip prefix |
| Giải nén chọn lọc không ra file | Tên entry không đúng, khác chữ hoa/thường hoặc không có entry | `jar --list --file archive.jar` và chọn tên chính xác |
| File trùng tên trên Windows/macOS nhưng khác trên Linux | Filesystem có quy tắc case sensitivity khác nhau | Tránh names chỉ khác hoa/thường, kiểm thử đa OS |
| JAR có duplicate entries và output khác nhau giữa hai mode | `-k` giữ bản đầu, mặc định có thể ghi bản sau | Từ chối/sửa archive không chuẩn thay vì phụ thuộc duplicate order |
| `java -jar` không hiểu `--dir` | Nhầm chương trình `java` và tool `jar` | Dùng `jar --extract` khi cần giải nén |
| `jar --validate` không kiểm tra đúng các paths trên JDK 24 | Các kiểm tra nâng cao thuộc JDK 25 | Dùng JDK 25+ phù hợp hoặc công cụ kiểm tra độc lập; không suy từ docs của bản mới |
| `AccessDeniedException` hoặc lỗi không ghi được đích | Filesystem permission, read-only directory, antivirus/quota | Chọn đích có quyền hợp lệ, kiểm tra disk và policy |
| JAR được giải nén nhưng app không chạy | Thiếu dependencies, classpath/module path/manifest, binary/resources chưa đúng | Không đồng nhất extract với build/deploy; xem metadata và pipeline build |
| `-k` không bảo vệ file khỏi quá trình khác sửa | Có concurrent writer/races hoặc symlinks | Dùng staging riêng và chính sách đồng bộ/cách ly filesystem |

## 12. Bài toán thực tế: phân tích một release archive mà không làm bẩn workspace

Giả sử pipeline cần xem một JAR mới nhận, so một resource `config/app.properties` với bản đang được chỉnh ở môi trường test, rồi xác nhận những entries mới. Quy trình nên:

1. **Lấy artifact đã xác minh nguồn** từ repository, kiểm tra version/hash/chữ ký theo chính sách.
2. **Liệt kê archive** và xem tên resources cần so: `jar --list --file release.jar`.
3. **Chuẩn bị đích mới** dưới `work/review-v24/`, không đụng đến installation directory.
4. **Dùng `--keep-old-files`** nếu mục đích chính là giữ file local để xem những resources mới được thêm vào.
5. **Dùng đích thứ hai sạch** và giải nén không `-k` để có bản đầy đủ thực tế của archive; **so sánh hai cây** và ghi nhận files cố tình bảo toàn.
6. **Không biến bản trộn từ `-k` thành artifact release** nếu các class/resources phải đồng phiên bản.
7. **Xuất kết quả** (files được thêm, files được giữ, file hashes) cho người review rồi **xóa staging có kiểm soát** khi xong.

Ví dụ lệnh Bash, trong **working directory thử nghiệm** đã có `release.jar` và `work`:

```bash
mkdir -p work/review-v24/config work/pristine-v24

# File này chỉ là một chỉnh sửa giả để mô phỏng local override.
printf 'LOCAL_OVERRIDE\n' > work/review-v24/config/app.properties

jar --list --file release.jar
jar --extract --file release.jar --dir work/review-v24 --keep-old-files
jar --extract --file release.jar --dir work/pristine-v24

# So sánh hai file (chỉ có nếu JAR thực sự có entry config/app.properties).
cat work/review-v24/config/app.properties
cat work/pristine-v24/config/app.properties
```

Phương án production nên có manifest liệt kê **chính xác những file nào được phép override** thay vì bảo toàn tất cả file trùng tên; nên phát hiện sai lệch và từ chối update nếu một file bắt buộc không được nâng cấp.

## 13. Checklist dùng `jar --extract` an toàn, tái lập

1. **Đúng toolchain:** xác nhận `jar --version`/`jar --help`, JDK 24+ hoặc bản JDK cũ đã kiểm chứng có hỗ trợ tùy chọn.
2. **Đúng source:** xác định archive từ `--file` dựa vào working directory hoặc absolute path.
3. **Đúng destination:** dùng `--dir OUT` hoặc một `-C OUT` khi extract, tạo/kiểm tra directory trước.
4. **Đúng overwrite policy:** dùng `-k` chỉ khi **muốn giữ file hiện có**; mặc định cho phép ghi đè.
5. **Hiểu duplicate behavior:** `-k` có thể giữ copy đầu; **không** hợp thức hóa JAR có tên entry trùng.
6. **Hiểu case sensitivity:** đường dẫn chỉ khác chữ hoa/thường có thể xung đột trên OS khác.
7. **Ưu tiên staging mới:** đừng giải nén một artifact chưa kiểm chứng vào source tree, production path hoặc host secrets.
8. **Xem trước entries:** `jar --list --file`, kiểm tra đường dẫn và quy mô archive; áp dụng validation nâng cao khi toolchain có.
9. **Không nhầm integrity:** `jar --extract` và `--keep-old-files` không xác thực chữ ký/digest, không chống mã độc/ZIP bombs.
10. **Không nhầm chức năng:** `--dir` không strip archive paths, `java -jar` không phải extract, `jlink`/`jpackage` có mục đích khác.
11. **Kiểm tra sau extract:** xác minh files cũ/mới, hash, permission, đồng phiên bản và những entry kỳ vọng.
12. **Đảm bảo rollback/atomic publish ở tầng pipeline**, không mặc định tool `jar` cung cấp transaction semantics.

## 14. Nguồn chính thức và tài liệu tham khảo còn áp dụng

1. [Oracle JDK 24 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), mục **JDK-8335912**: bổ sung `--keep-old-files`/`-k` khi extract và cách giữ file đích đã tồn tại.
2. [Oracle JDK 24 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), mục **JDK-8173970**: bổ sung `--dir`/`-C` trong **extract mode**, ví dụ hai cú pháp tương đương.
3. [Oracle Java 24 — `jar` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html): `--extract`, `--file`, `-k`, `--dir`, `-C`, `--list` và thao tác chọn named entries.
4. [Oracle Java 27 — `jar` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): xác minh **hai tùy chọn vẫn được hỗ trợ**, đồng thời mô tả `--validate`/archive integrity checks ở JDK mới.
5. [Oracle Java 25 — `jar` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html) và [Oracle JDK 25 Release Notes — JDK-8345431](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): các kiểm tra nâng cao `jar --validate` cho duplicate names, paths và ZIP headers.
6. [Oracle Java 24 — JAR File Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/jar/jar.html): cấu trúc `META-INF/`, manifest, cách đặt entries và multi-release JAR.
7. [Oracle Java 24 — `jarsigner` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jarsigner.html): ký/xác minh JAR, phân biệt chữ ký với việc chỉ trích xuất nội dung archive.
8. [GitHub CodeQL — Arbitrary file access during archive extraction (Zip Slip)](https://codeql.github.com/codeql-query-help/java/java-zipslip/): rủi ro chung của entry paths không được xác minh trong ZIP và giới hạn việc dùng extract như một sandbox.
