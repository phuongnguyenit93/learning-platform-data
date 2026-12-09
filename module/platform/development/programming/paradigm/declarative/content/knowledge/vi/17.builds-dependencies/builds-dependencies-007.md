# Đầu vào, đầu ra và điều kiện để build tăng dần chính xác

Build tăng dần (*incremental build*) chỉ chạy lại những phần công việc bị ảnh hưởng bởi thay đổi. Thay vì biên dịch, kiểm thử hoặc đóng gói toàn bộ dự án sau mỗi lần sửa, build system theo dõi quan hệ phụ thuộc và trạng thái đầu vào để quyết định task nào cần thực thi lại, task nào có thể dùng lại kết quả trước đó.

Tối ưu này chỉ có ích khi kết quả vẫn đúng. Một build tăng dần chính xác phải phát hiện mọi thay đổi có thể ảnh hưởng đến đầu ra, đồng thời tránh chạy lại công việc khi các đầu vào liên quan không đổi. Nếu task đọc một tệp nhưng không khai báo tệp đó là đầu vào, build system có thể coi kết quả cũ vẫn hợp lệ và trả về artifact lỗi thời. Ngược lại, nếu khai báo đầu vào quá rộng hoặc không ổn định, build có thể chạy lại không cần thiết.

Nguyên tắc cốt lõi là mô tả đầy đủ **đầu vào**, **đầu ra** và **quan hệ phụ thuộc** của mỗi công việc. Build engine dựa vào mô tả đó để xây dựng đồ thị, phát hiện thay đổi, lập lịch và quyết định có thể tái sử dụng kết quả hay không.

## 1. Build tăng dần chính xác nghĩa là gì?

Giả sử một dự án có các bước:

1. Sinh mã từ schema.
2. Biên dịch mã nguồn.
3. Chạy kiểm thử.
4. Đóng gói artifact.

Nếu chỉ một tệp schema thay đổi, build system nên chạy lại bước sinh mã và các bước phía sau phụ thuộc vào mã được sinh. Những bước độc lập với schema có thể được giữ nguyên.

Một tiêu chuẩn hữu ích để đánh giá tính đúng đắn là **kết quả của build tăng dần phải tương đương với kết quả của clean build trên cùng trạng thái đầu vào**. Có thể biểu diễn khái quát:

\[
IncrementalBuild(previous, changes) \equiv CleanBuild(currentInputs)
\]

Ký hiệu tương đương có thể là giống hệt byte nếu đầu ra được thiết kế xác định; trong các trường hợp có metadata thời gian hoặc artifact không tái lập từng byte, cần định nghĩa mức tương đương phù hợp với hợp đồng sản phẩm.

Tính chính xác có hai mặt:

- **Không bỏ sót thay đổi liên quan:** mọi đầu vào có thể làm đổi kết quả đều được theo dõi.
- **Không chạy lại vô ích:** thay đổi không ảnh hưởng đến kết quả không làm mất hiệu lực task hoặc cache một cách không cần thiết.

Mục tiêu thứ hai giúp hiệu năng; mục tiêu thứ nhất bảo vệ tính đúng. Nếu phải đánh đổi, không được giữ kết quả cũ khi không thể chứng minh nó còn hợp lệ.

## 2. Mô hình một build action

Có thể xem mỗi task hoặc build action như một phép biến đổi:

\[
Output = Action(DeclaredInputs, Toolchain, Configuration)
\]

Đầu vào có thể gồm:

- Tệp nguồn và tệp tài nguyên.
- Kết quả do task khác tạo ra.
- Dependency hoặc classpath.
- Compiler, generator, linker và phiên bản công cụ.
- Cờ biên dịch, tham số dòng lệnh và cấu hình.
- Biến môi trường có ảnh hưởng đến kết quả.
- Tệp schema, template, rule hoặc file cấu hình.
- Tài nguyên bên ngoài nếu action thực sự phụ thuộc vào chúng và có thể khai báo/đóng băng chúng.

Đầu ra có thể gồm:

- File `.class`, object file hoặc executable.
- Mã được sinh.
- Báo cáo, manifest hoặc metadata.
- Archive, package hoặc image.
- File kiểm thử, snapshot hoặc artifact trung gian.

Một task chỉ có thể được kiểm tra chính xác nếu build system biết những gì nó đọc và những gì nó tạo ra. Mọi dữ liệu ảnh hưởng đến kết quả nhưng nằm ngoài khai báo đều là đầu vào ẩn.

## 3. Đồ thị phụ thuộc: quan hệ nào quyết định việc chạy lại?

Build system thường mô hình hóa công việc bằng đồ thị có hướng không chu trình (*directed acyclic graph*, DAG). Nút biểu diễn task hoặc artifact; cạnh biểu diễn quan hệ cần có trước khi một công việc chạy.

Ví dụ:

```mermaid
flowchart TD
    A[Schema files] --> B[Generate sources]
    B --> C[Compile]
    D[Application sources] --> C
    E[Dependency classpath] --> C
    C --> F[Unit tests]
    C --> G[Package]
    F --> H[Verification]
    G --> I[Release artifact]
```

Nếu schema thay đổi, task sinh mã bị mất hiệu lực. Compile phụ thuộc mã được sinh nên cũng cần chạy lại; test và package phía sau có thể cần chạy lại theo đồ thị. Một tác vụ độc lập không có đường phụ thuộc từ schema có thể giữ kết quả cũ.

### 3.1. Quan hệ dữ liệu và quan hệ thứ tự

Một cạnh trong đồ thị có thể biểu diễn rằng task B cần đầu ra của task A. Đây là quan hệ dữ liệu: B đọc artifact do A tạo.

Một số build system còn cho phép khai báo quan hệ thứ tự mà không truyền dữ liệu, chẳng hạn “A phải chạy trước B”. Quan hệ thứ tự không tự động mô tả rằng B đọc đầu ra của A. Nếu B thực sự dùng file do A sinh, hãy khai báo output của A như input của B để build system theo dõi thay đổi và có thể suy ra dependency.

Chỉ khai báo thứ tự có thể làm build chạy đúng trong một lần cụ thể nhưng không đủ để xác định tính hợp lệ của kết quả ở những lần sau.

### 3.2. Build graph phải thể hiện dependency gián tiếp

Nếu task `package` phụ thuộc vào `compile`, và `compile` phụ thuộc vào `generate`, graph phải thể hiện đường phụ thuộc đó. Khi một đầu vào của `generate` thay đổi, hệ thống có thể truyền trạng thái mất hiệu lực đến các task phía sau.

Không nên dựa vào thứ tự tình cờ của task, thứ tự tên file hoặc việc một task thường chạy trước trong máy developer. Đồ thị phải đủ thông tin để engine lập lịch đúng kể cả khi chạy song song hoặc trên máy khác.

## 4. Khai báo đầy đủ đầu vào

Đầu vào không chỉ là những file có phần mở rộng `.java`, `.kt` hoặc `.ts`. Bất cứ thông tin nào có thể làm thay đổi kết quả đều cần được mô hình hóa.

### 4.1. File nguồn và tài nguyên

Ví dụ task sinh tài liệu từ Markdown có thể đọc:

- Các file `.md` trong thư mục nội dung.
- File template HTML.
- File cấu hình navigation.
- Tệp chứa biến thay thế hoặc metadata.

Nếu task chỉ khai báo thư mục Markdown nhưng thực tế còn đọc template, sửa template sẽ không làm task chạy lại. Kết quả cũ có thể tiếp tục được sử dụng dù template mới đã thay đổi.

### 4.2. Classpath và dependency

Compiler không chỉ phụ thuộc file nguồn mà còn phụ thuộc thư viện dùng để phân giải kiểu và symbol. Nếu dependency thay đổi, kết quả biên dịch có thể thay đổi dù source không sửa.

Build system có thể cung cấp loại input chuyên biệt cho classpath để chuẩn hóa cách fingerprint. Ví dụ Gradle có các annotation như `@Classpath` hoặc `@CompileClasspath` cho các loại task phù hợp. Khai báo classpath như một danh sách file thông thường có thể khiến task mất hiệu quả cache hoặc nhận diện thay đổi không đúng mức cần thiết.

### 4.3. Toolchain và phiên bản công cụ

Đầu ra có thể thay đổi khi đổi:

- Phiên bản JDK hoặc compiler.
- Phiên bản code generator.
- Phiên bản linker hoặc native toolchain.
- Phiên bản formatter, linter hoặc minifier.
- Hệ điều hành hoặc kiến trúc CPU nếu công cụ tạo output phụ thuộc chúng.

Nếu task dùng một executable bên ngoài, đường dẫn hoặc phiên bản của công cụ có thể là đầu vào. Build tái lập nên cố định phiên bản toolchain hoặc khai báo rõ môi trường thực thi.

### 4.4. Cấu hình và biến môi trường

Ví dụ task tạo endpoint client có thể đọc `API_SCHEMA_VERSION`, chế độ tương thích hoặc biến môi trường chọn template. Nếu giá trị đó ảnh hưởng đầu ra, nó cần được khai báo như input.

Không nên để task âm thầm đọc `System.getenv()` hoặc property toàn cục mà build engine không biết. Thay đổi biến môi trường khi đó có thể không làm task mất hiệu lực. Thay vào đó, đưa giá trị vào property của task hoặc cấu hình build được fingerprint.

### 4.5. Đầu vào bên ngoài

Một task gọi HTTP để tải schema mới phụ thuộc vào phản hồi mạng, thời điểm tải, cache phía server và trạng thái dịch vụ. Nếu mỗi lần build có thể nhận nội dung khác nhau mà không có version hoặc checksum cố định, build khó xác định và khó tái lập.

Nên tải artifact có version/checksum rõ ràng ở một bước riêng, lưu nó thành input được quản lý, rồi để các task sau chỉ đọc artifact đó. Nếu cần phụ thuộc dữ liệu động, phải định nghĩa cơ chế refresh và cách làm mất hiệu lực kết quả.

## 5. Khai báo đầy đủ đầu ra

Build system cần biết task tạo ra những gì để:

- Kiểm tra đầu ra có còn tồn tại và còn hợp lệ không.
- Truyền artifact cho task phụ thuộc.
- Xác định vùng output mà task sở hữu.
- Lưu hoặc khôi phục kết quả từ build cache.
- Dọn kết quả cũ khi task chạy lại theo quy tắc của engine.

Nếu task tạo `build/generated/client/Client.java` nhưng không khai báo file hoặc thư mục đó là output, task phụ thuộc có thể không nhận được dependency chính xác. Cache cũng không thể quản lý artifact theo cách mong đợi.

### 5.1. Một task có thể có nhiều đầu ra

Ví dụ generator có thể tạo:

- Mã nguồn Java.
- File metadata JSON.
- Báo cáo cảnh báo.
- Manifest liệt kê file đã sinh.

Mỗi đầu ra có ý nghĩa riêng. Nếu các file được sinh cùng nhau, có thể khai báo một output directory do task sở hữu; nếu độc lập, có thể khai báo các output file riêng. Cần tránh hai task cùng ghi vào một vùng output mà không có quy tắc phối hợp.

### 5.2. Đầu ra phụ và side effects

Task có thể tạo thêm file tạm, log hoặc cache phụ ngoài output được khai báo. Nếu những file này ảnh hưởng đến kết quả task khác hoặc được coi là artifact chính, chúng phải được đưa vào mô hình output. Side effect không được khai báo khiến build graph thiếu thông tin.

Một task nên giới hạn quyền ghi vào vùng output thuộc sở hữu của nó. Không ghi vào source directory, thư mục home của developer hoặc thư mục dùng chung không được quản lý, trừ khi cơ chế build đã mô tả rõ những tác động đó.

## 6. Thay đổi nào làm task mất hiệu lực?

Build engine cần so sánh trạng thái đầu vào hiện tại với trạng thái đã dùng để tạo output trước đó. Cách so sánh tùy build system.

### 6.1. Timestamp-based checking

Các công cụ như Make truyền thống thường dùng timestamp và quan hệ prerequisite để quyết định target có cũ hơn input hay không. Nếu một prerequisite mới hơn target, recipe có thể chạy lại.

Ưu điểm là đơn giản và nhanh. Tuy nhiên, timestamp có thể gây vấn đề:

- File được thay nội dung nhưng timestamp không thay đổi.
- Đồng hồ hệ thống hoặc độ phân giải timestamp khác nhau.
- File được checkout hoặc giải nén với timestamp cũ.
- Một file bị xóa nhưng graph không thể hiện rõ tập file đã từng tồn tại.
- Nội dung thay đổi trong khi timestamp được bảo toàn bởi một công cụ đồng bộ.

Timestamp hữu ích nhưng không phải bằng chứng hoàn chỉnh rằng nội dung không đổi.

### 6.2. Content fingerprint và hash

Một số build system tính fingerprint từ nội dung file, thuộc tính task, dependency và toolchain. Hash giúp nhận biết thay đổi nội dung ngay cả khi timestamp không đổi.

Một cache key có thể được hình dung:

\[
K = H(Inputs, Parameters, Toolchain, Environment)
\]

Nếu key hiện tại giống key đã lưu, hệ thống có thể tái sử dụng output theo hợp đồng cache. Thành phần chính xác của key phụ thuộc build system và loại task.

Hash không tự giải quyết đầu vào ẩn. Nếu task đọc một biến môi trường nhưng biến đó không có trong key, hash vẫn có thể giống nhau trong khi output đúng ra phải khác.

### 6.3. Up-to-date checking và build cache là hai quyết định liên quan nhưng khác nhau

Up-to-date checking xác định output tại workspace hiện tại có còn hợp lệ so với input đã khai báo không. Build cache tìm kết quả đã tạo ở lần chạy khác hoặc workspace khác có cùng key và có thể khôi phục output.

Task có thể up-to-date mà không cần tải cache. Task có thể không up-to-date tại workspace nhưng vẫn tìm được cache hit từ nơi khác. Cả hai cơ chế đều cần input/output declaration chính xác.

## 7. File bị thêm, xóa hoặc đổi tên cũng là thay đổi đầu vào

Theo dõi nội dung từng file là chưa đủ nếu tập file có thể thay đổi. Giả sử generator đọc mọi file `.schema` trong một thư mục:

- Thêm file mới có thể tạo thêm output.
- Xóa file có thể yêu cầu xóa output tương ứng.
- Đổi tên file có thể thay đổi tên hoặc nội dung output.
- Di chuyển file có thể thay đổi đường dẫn tương đối được ghi vào artifact.

Task cần khai báo tập file hoặc thư mục đầu vào theo cách engine có thể fingerprint cả membership của tập. Nếu chỉ khai báo các file được tìm thấy ở lần đầu mà không theo dõi thư mục hoặc file collection động, file mới có thể không được phát hiện.

### 7.1. Dọn output cũ

Giả sử lần trước generator tạo `A.java`, `B.java`, `C.java`. Lần sau schema chỉ còn A và B. Nếu task chỉ ghi đè A và B mà không xóa C, output cũ có thể tiếp tục được compiler sử dụng.

Đây là lỗi stale output. Một task tạo cả thư mục nên quản lý toàn bộ thư mục output của chính nó và bảo đảm trạng thái cuối phản ánh chính xác tập file hiện tại. Nếu cần dọn thư mục trước khi ghi, chỉ dọn vùng mà task sở hữu; không xóa thư mục dùng chung hoặc file do task khác tạo.

### 7.2. Directory snapshot và file sensitivity

Một số build system cho phép chọn cách fingerprint đường dẫn file: tuyệt đối, tương đối hoặc chỉ nội dung. Lựa chọn ảnh hưởng việc đổi vị trí workspace có làm mất cache hay không.

Ví dụ Gradle có `@PathSensitive(PathSensitivity.RELATIVE)` cho file input. Nếu output chỉ phụ thuộc đường dẫn tương đối bên trong source root, dùng relative sensitivity có thể giúp cache tái sử dụng giữa các workspace khác nhau. Nếu đường dẫn tuyệt đối thực sự ảnh hưởng kết quả, không được bỏ nó khỏi fingerprint.

## 8. Ví dụ khai báo task có input và output trong Gradle

Một custom task nên khai báo rõ property thay vì đọc file tùy ý từ `project` trong thân action. Ví dụ Kotlin DSL với Gradle API:

```kotlin
@CacheableTask
abstract class GenerateIndex : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceDirectory: DirectoryProperty

    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val root = sourceDirectory.get().asFile.toPath()
        val files = Files.walk(root).use { paths ->
            paths
                .filter { Files.isRegularFile(it) }
                .filter { it.fileName.toString().endsWith(".md") }
                .sorted(
                    Comparator.comparing { path ->
                        root.relativize(path).toString()
                            .replace(File.separatorChar, '/')
                    }
                )
                .collect(Collectors.toList())
        }

        val content = buildString {
            append(title.get()).append('\n')
            for (path in files) {
                val relativePath = root.relativize(path).toString()
                    .replace(File.separatorChar, '/')
                append(relativePath).append('\n')
                append(Files.readString(path, StandardCharsets.UTF_8))
                append('\n')
            }
        }

        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(content, Charsets.UTF_8)
    }
}
```

Các import cần thiết gồm Gradle task/property annotations và types, `java.io.File`, `java.nio.file.Files`, `java.nio.charset.StandardCharsets`, `java.util.Comparator` và `java.util.stream.Collectors`. Ví dụ dùng `Files.readString`, yêu cầu JDK 11 trở lên; kiểm tra phiên bản wrapper và JDK của dự án trước khi dùng nguyên mẫu.

Task mô tả:

- `sourceDirectory` là đầu vào thư mục; membership và nội dung file được theo dõi.
- `title` là đầu vào scalar; đổi tiêu đề làm task mất hiệu lực.
- `outputFile` là đầu ra duy nhất được khai báo.
- Danh sách file được sắp xếp theo đường dẫn tương đối chuẩn hóa để kết quả không phụ thuộc thứ tự duyệt file của hệ thống.
- Nội dung được đọc và ghi bằng UTF-8.

Đầu ra cần nằm ngoài `sourceDirectory`; nếu đặt output bên trong input directory, lần chạy sau có thể vô tình coi output là input. Nếu task cần thêm tool hoặc biến môi trường, hãy khai báo chúng thành input thay vì đọc ngầm trong `@TaskAction`.

### 8.1. Nối task producer với task consumer

Giả sử task `generateSchema` tạo một thư mục mã nguồn và task `compileJava` sử dụng thư mục đó. Hãy nối output provider của producer vào source set hoặc input của consumer theo API Gradle phù hợp. Khi provider được truyền đúng cách, Gradle có thể suy ra dependency giữa task và theo dõi output file.

Chỉ viết `dependsOn(generateSchema)` thể hiện thứ tự thực thi nhưng chưa mô tả đầy đủ file nào được tiêu thụ. Dùng output provider làm input giúp quan hệ dữ liệu rõ hơn và hỗ trợ incremental build chính xác.

## 9. Hermetic build: không phụ thuộc vào trạng thái ẩn của máy

Một build action được xem là *hermetic* khi kết quả của nó chỉ phụ thuộc vào các đầu vào được khai báo và môi trường thực thi được kiểm soát. Hermeticity giúp cùng một input tạo cùng một kết quả ở máy developer, CI hoặc remote worker.

Các nguồn phụ thuộc ẩn thường gặp:

- File nằm ngoài workspace nhưng task đọc bằng đường dẫn tuyệt đối.
- Biến môi trường không được khai báo.
- Công cụ lấy từ `PATH` mà không cố định phiên bản.
- Locale, timezone hoặc encoding mặc định của máy.
- Thời gian hiện tại hoặc random seed.
- Network response hoặc repository artifact thay đổi theo thời gian.
- Nội dung thư mục home, cache người dùng hoặc file cấu hình cá nhân.
- Thứ tự duyệt file phụ thuộc filesystem.
- Trạng thái của service hoặc database bên ngoài.

### 9.1. Kiểm soát môi trường

Để tăng hermeticity:

- Khai báo và cố định toolchain version.
- Dùng dependency có version và checksum phù hợp.
- Truyền cấu hình cần thiết qua input property.
- Chọn encoding và locale tường minh.
- Chuẩn hóa timezone hoặc truyền timestamp cố định khi cần.
- Tránh đọc file bên ngoài workspace nếu chúng không được khai báo.
- Hạn chế network trong task tạo artifact hoặc đóng băng response thành input versioned.
- Dùng sandbox/container hoặc execution environment được kiểm soát khi cần.

Hermeticity là thuộc tính của toàn bộ đường đi từ input đến output. Một task riêng lẻ có thể sạch nhưng build vẫn không hermetic nếu dependency resolution hoặc công cụ ở bước khác thay đổi theo môi trường.

## 10. Determinism: cùng input phải cho kết quả ổn định

Hermeticity và determinism có liên quan nhưng khác nhau:

- **Hermeticity:** action không đọc những nguồn ngoài hợp đồng input đã khai báo.
- **Determinism:** với cùng trạng thái input và môi trường được mô tả, action tạo kết quả ổn định.

Một task có thể hermetic nhưng vẫn không deterministic nếu duyệt map không có thứ tự ổn định hoặc sinh timestamp ngẫu nhiên. Một task có thể tình cờ deterministic trên máy developer nhưng không hermetic vì đọc file cấu hình cá nhân giống nhau ở nhiều lần chạy.

Các nguồn không xác định thường gặp:

- Timestamp nhúng trong archive.
- Random ID hoặc UUID sinh mỗi lần build.
- Thứ tự entry trong ZIP/JAR không ổn định.
- Hash map hoặc file traversal không được sắp xếp.
- Đường dẫn tuyệt đối của workspace được ghi vào artifact.
- Build number lấy từ biến môi trường không cố định.
- Thông tin người dùng hoặc hostname của máy build.

Nếu những thông tin đó không thuộc nội dung cần thiết của artifact, hãy loại bỏ hoặc chuẩn hóa chúng. Nếu bắt buộc phải có, hãy khai báo chúng là input để cache key phản ánh đúng sự thay đổi.

## 11. Build cache và tính đúng của cache key

Build cache lưu output gắn với một key được tạo từ các thuộc tính input và môi trường theo quy tắc của build system. Khi một action có cùng key, engine có thể khôi phục output thay vì chạy lại.

Một cache key khái quát:

\[
K = H(Source, Dependencies, Parameters, Toolchain, DeclaredEnvironment)
\]

Nếu thiếu một yếu tố ảnh hưởng kết quả, cache có thể trả output sai. Ví dụ task sinh mã có đọc `generator-config.yml` nhưng không khai báo file đó. Khi cấu hình đổi, key vẫn không đổi và cache trả mã được sinh theo cấu hình cũ.

### 11.1. Cache hit không phải bằng chứng độc lập rằng task được khai báo đúng

Cache chỉ đáng tin khi input declaration đầy đủ, action đủ xác định và output được quản lý. Một task sai hợp đồng có thể tạo cache hit rất nhanh nhưng kết quả vẫn sai.

Trước khi bật remote cache cho task tùy biến, cần kiểm tra:

- Mọi input ảnh hưởng kết quả đều được khai báo.
- Output nằm trong vùng được khai báo.
- Không có side effect không được mô hình hóa.
- Kết quả không phụ thuộc đường dẫn máy, user, thời gian hoặc môi trường ẩn.
- Task có thể chạy trên worker khác với cùng input.

### 11.2. Không cache task có tác dụng phụ không phù hợp

Task gửi email, deploy, cập nhật trạng thái bên ngoài hoặc tạo tài nguyên từ xa thường không phải phép biến đổi thuần có thể khôi phục an toàn từ cache. Không nên đánh dấu loại task này cacheable chỉ để tăng tốc.

Hãy tách phần tạo artifact xác định khỏi phần publish/deploy có tác dụng phụ. Artifact có thể được cache; hành động phát hành cần có semantics retry, idempotency và kiểm soát riêng.

## 12. Phụ thuộc động và dependency discovery

Một số công cụ không biết toàn bộ dependency trước khi bắt đầu. Ví dụ compiler đọc source rồi phát hiện các header được include; generator đọc schema rồi phát hiện file import; template engine phát hiện partial được tham chiếu.

Nếu dependency được phát hiện trong lúc chạy, build system cần một cơ chế ghi nhận để lần chạy sau có thể theo dõi các file đó. Một số hệ thống hỗ trợ dependency file, output manifest hoặc dynamic dependency discovery.

Ví dụ compiler C/C++ có thể sinh `.d` file liệt kê header đã dùng. Build tool đọc file này để biết thay đổi header nào cần biên dịch lại translation unit tương ứng.

Điều quan trọng là dependency discovery phải được cập nhật khi nội dung nguồn đổi. Nếu một source chuyển từ include `old.h` sang `new.h`, dependency cũ cần được thay bằng tập mới; nếu giữ cả hai hoặc bỏ sót dependency mới, build có thể chạy sai hoặc chạy thừa.

### 12.1. Generated inputs

Một task có thể tiêu thụ file được tạo bởi task khác. File đó phải được biểu diễn như output của producer và input của consumer. Khi producer thay đổi hoặc tạo tập file khác, consumer phải nhận biết trạng thái mới.

Không nên hardcode đường dẫn generated file mà không có quan hệ task rõ ràng. Điều đó dễ khiến build chạy trên máy có file cũ còn sót nhưng thất bại trên clean checkout.

## 13. Thứ tự chạy, chạy song song và xung đột output

Build engine có thể chạy các task độc lập song song. Điều này chỉ an toàn nếu dependency graph và vùng output phản ánh đúng quan hệ dữ liệu.

Hai task cùng ghi một file hoặc cùng dọn một thư mục có thể tạo race condition. Nếu task B đọc file task A đang ghi nhưng graph không có cạnh phụ thuộc, kết quả có thể phụ thuộc thời điểm thực thi.

Các nguyên tắc:

- Mỗi output nên có một producer sở hữu rõ ràng.
- Task consumer phải khai báo input từ output của producer.
- Không dùng chung thư mục output có thể bị nhiều task dọn hoặc ghi đồng thời.
- Nếu có tài nguyên dùng chung, cần khóa hoặc serialize theo cơ chế được build system hỗ trợ.
- Không dựa vào thứ tự tình cờ của task khi không có dependency edge.

Một build chạy đúng khi `--max-workers=1` nhưng sai khi chạy song song thường là dấu hiệu graph thiếu dependency hoặc output bị chia sẻ không an toàn.

## 14. Tính đúng của incremental build qua các trường hợp thay đổi

Hãy xem một task sinh client từ schema, template và cấu hình:

| Thay đổi | Hành vi mong đợi |
|---|---|
| Sửa schema | Generator chạy lại và consumer dùng mã mới |
| Sửa template | Generator chạy lại dù schema không đổi |
| Sửa cấu hình generator | Generator chạy lại |
| Thêm schema mới | Tập output được bổ sung |
| Xóa schema | Output tương ứng cũ được loại bỏ |
| Đổi tên schema | Output cũ được xóa/đổi tên và output mới được tạo |
| Đổi phiên bản generator | Kết quả được tính lại nếu phiên bản ảnh hưởng output |
| Đổi encoding hoặc locale có khai báo | Task mất hiệu lực nếu những giá trị đó là input |
| Chỉ sửa file không liên quan | Generator không cần chạy lại |
| Xóa output thủ công | Build system phải khôi phục output hoặc chạy lại task |

Một bài kiểm tra chỉ sửa file nguồn hiện có là chưa đủ. Các thao tác thêm, xóa, đổi tên và thay đổi cấu hình thường làm lộ lỗi khai báo dependency.

## 15. Kiểm chứng bằng clean build và incremental build

Một chiến lược kiểm thử hữu ích:

1. Chạy clean build trên commit hoặc input snapshot ban đầu.
2. Lưu artifact và manifest output.
3. Thực hiện một thay đổi cụ thể.
4. Chạy incremental build.
5. Chạy clean build trên cùng trạng thái source sau thay đổi.
6. So sánh output theo hợp đồng: nội dung file, tập file, metadata quan trọng hoặc checksum đã chuẩn hóa.

Nếu kết quả incremental khác clean build, graph hoặc input declaration có thể thiếu thông tin, task có thể không deterministic hoặc output cũ chưa được dọn.

### 15.1. Kiểm tra cả trường hợp không thay đổi

Sau một build thành công, chạy lại build mà không thay đổi input. Task nên được nhận diện là up-to-date hoặc có cache hit theo cấu hình. Nếu task luôn chạy lại, kiểm tra input không ổn định, output không khai báo, timestamp hoặc property thay đổi liên tục.

Tuy nhiên, đừng tối ưu chỉ để đạt trạng thái `UP-TO-DATE`. Nếu task đọc dữ liệu bên ngoài chưa được khai báo, chạy lại mỗi lần có thể đang che giấu một dependency thiếu. Cần sửa hợp đồng trước khi tối ưu.

### 15.2. Kiểm thử khi output bị mất

Xóa một output do task sở hữu rồi chạy lại. Engine cần nhận ra output không còn và tạo lại nó. Nếu task vẫn bị xem là up-to-date dù file đầu ra đã mất, output declaration hoặc loại task có vấn đề.

Không xóa output thuộc task khác hoặc thư mục dùng chung trong bài kiểm thử này.

## 16. Chẩn đoán stale build và task chạy lại không cần thiết

Khi artifact không phản ánh source mới, hãy điều tra theo hướng:

- Task có thật sự chạy không?
- Input file mới có nằm trong tập input mà task nhìn thấy không?
- File cấu hình, template hoặc biến môi trường có được khai báo không?
- Producer có tạo output ở đúng vị trí và consumer có dùng output provider đó không?
- Dependency discovery có cập nhật file phụ thuộc sau lần chạy không?
- Output cũ có còn sót sau khi source bị xóa không?
- Build cache có dùng key thiếu input không?
- Toolchain hoặc executable thực tế có khác phiên bản khai báo không?

Khi task chạy lại không cần thiết, kiểm tra:

- Input collection có bao gồm file thay đổi thường xuyên nhưng không ảnh hưởng output không?
- Có đưa timestamp hoặc absolute path không cần thiết vào input không?
- Task có ghi output mới mỗi lần dù nội dung giống nhau không?
- Output directory có chứa file tạm hoặc file do task khác sở hữu không?
- Property có giá trị mặc định không ổn định hoặc được tạo mới mỗi lần cấu hình không?

Trong Gradle, thông tin `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE` hoặc lý do task không up-to-date giúp thu hẹp chẩn đoán. Build scan và task input/output inspection có thể hỗ trợ điều tra sâu hơn. Tên trạng thái và công cụ chẩn đoán phụ thuộc phiên bản và cấu hình.

## 17. Khác biệt giữa một số build system

Các build system có cách biểu diễn dependency và kiểm tra thay đổi khác nhau, nhưng cùng cần mô tả đúng quan hệ giữa đầu vào và đầu ra.

| Công cụ | Mô hình phổ biến | Cơ chế theo dõi thường gặp |
|---|---|---|
| Make | Target và prerequisite | Timestamp cùng dependency graph |
| Ninja | Build edge với explicit/implicit inputs và outputs | Dependency log, command/tool metadata và trạng thái file |
| Gradle | Task properties, input/output annotations và task graph | Up-to-date checking, file fingerprint và build cache |
| Bazel | Rule/action với declared inputs/outputs | Action key, content digest, sandbox và remote cache tùy cấu hình |

Không nên áp dụng chính xác quy tắc của công cụ này cho công cụ khác. Ví dụ, Make truyền thống dựa nhiều vào timestamp; Bazel nhấn mạnh action hermetic và khai báo input; Gradle cung cấp mô hình task property và cacheable task. Cần đọc tài liệu phiên bản đang dùng khi viết custom rule/task.

## 18. Checklist thiết kế build tăng dần chính xác

1. Mỗi task đọc những file, property, dependency và tool nào?
2. Có đầu vào nào được đọc ngầm từ môi trường, filesystem hoặc network không?
3. Tất cả đầu vào ảnh hưởng output đã được khai báo chưa?
4. Tập file động có theo dõi cả việc thêm, xóa và đổi tên không?
5. Mỗi task tạo ra những file hoặc thư mục nào?
6. Output có nằm trong vùng do task sở hữu và không chồng lấn task khác không?
7. Producer/consumer có nối bằng artifact provider hoặc dependency edge rõ ràng không?
8. Quan hệ dữ liệu có bị nhầm với quan hệ thứ tự đơn thuần không?
9. Toolchain, compiler flags, classpath và environment có được fingerprint không?
10. Task có hermetic và deterministic trong phạm vi hợp đồng không?
11. Cache key có bao gồm mọi yếu tố ảnh hưởng kết quả không?
12. Có side effect nào không phù hợp để cache hoặc chạy song song không?
13. Task có dọn stale output khi nguồn bị xóa không?
14. Có dependency discovery động và cơ chế cập nhật manifest đúng không?
15. Đã kiểm thử edit, add, delete, rename, đổi cấu hình, đổi toolchain và mất output chưa?
16. Incremental output có tương đương clean output trên cùng input snapshot không?
17. Chạy song song có cho kết quả giống chạy tuần tự không?

Build tăng dần chỉ đáng tin khi build system có đủ thông tin để biết một công việc phụ thuộc vào điều gì và tạo ra điều gì. Khai báo input đầy đủ giúp phát hiện thay đổi; khai báo output giúp quản lý artifact và dependency; graph chính xác giúp lập lịch; hermeticity và determinism giúp cache an toàn. Khi incremental build được kiểm chứng bằng clean build tương đương và các trường hợp thêm, xóa, đổi tên, thay cấu hình, ta có thể giảm thời gian build mà vẫn giữ kết quả đúng.
