# Bộ nhớ đệm tác vụ và khả năng tái lập kết quả

## 1. Một tác vụ khai báo có thể được chạy lại mà không cần thực hiện lại mọi bước

Trong hệ thống build, người dùng thường mô tả các tác vụ cần hoàn thành: biên dịch mã nguồn, sinh mã, chạy kiểm thử, đóng gói artifact hoặc tạo tài liệu. Build engine xây đồ thị phụ thuộc, xác định tác vụ nào cần chạy và điều phối thứ tự thực hiện.

Ví dụ:

~~~text
Source files
    |
    v
Compile
    |
    v
Classes
    |
    +----------+
    |          |
    v          v
Unit tests   Package
                |
                v
             Artifact
~~~

Nếu mã nguồn, compiler, tham số và các đầu vào khác không thay đổi, kết quả biên dịch có thể đã tồn tại từ lần chạy trước. Engine có thể bỏ qua việc thực thi hoặc khôi phục kết quả từ cache.

Đây là ý nghĩa của bộ nhớ đệm tác vụ (task cache): lưu kết quả của một tác vụ cùng với danh tính của các đầu vào ảnh hưởng đến kết quả, để lần chạy sau có thể tái sử dụng.

Khả năng tái lập kết quả (reproducibility) là điều kiện sâu hơn. Với cùng một tập đầu vào và môi trường được xác định, tác vụ phải tạo ra cùng kết quả theo tiêu chí đã công bố. Nếu tác vụ phụ thuộc vào thời gian hiện tại, một file không khai báo, biến môi trường ẩn hoặc dữ liệu mạng thay đổi, cache có thể trả về kết quả cũ dù tác vụ lẽ ra phải chạy lại.

Vì vậy, cache đúng không chỉ là một kỹ thuật tăng tốc. Nó dựa trên hợp đồng chính xác giữa tác vụ và engine.

## 2. Hợp đồng của một tác vụ: đầu vào, đầu ra và phụ thuộc

Một tác vụ khai báo nên mô tả ít nhất:

- **Inputs:** dữ liệu, file, tham số, toolchain hoặc cấu hình ảnh hưởng đến kết quả.
- **Outputs:** artifact hoặc trạng thái mà tác vụ tạo ra.
- **Dependencies:** tác vụ hoặc tài nguyên phải có trước khi chạy.
- **Action:** quy trình thực hiện để tạo đầu ra từ đầu vào.

Ví dụ tác vụ biên dịch:

| Thành phần | Ví dụ |
| --- | --- |
| Input files | Java source files |
| Input parameters | Compiler flags, source/target version |
| Toolchain | JDK compiler và phiên bản |
| Dependencies | Annotation processor, compile classpath |
| Outputs | Class files, generated source |
| Action | Gọi compiler với cấu hình đã khai báo |

Engine cần biết đầy đủ những yếu tố ảnh hưởng đầu ra. Nếu tác vụ đọc thêm một file cấu hình nhưng file đó không được khai báo là input, engine có thể kết luận sai rằng tác vụ chưa thay đổi.

Một hợp đồng có thể biểu diễn:

~~~text
Task = (Inputs, Parameters, Toolchain, Dependencies)
       -> Outputs
~~~

Khi các thành phần ở vế trái được nhận diện đầy đủ và ổn định, engine có thể tính danh tính tác vụ. Nếu thiếu một yếu tố, cache key có thể không phản ánh đúng điều kiện tạo ra output.

## 3. Task graph và quan hệ phụ thuộc

Build engine thường xây một đồ thị có hướng không chu trình (DAG) từ các tác vụ và phụ thuộc. Một node là tác vụ; một cạnh biểu diễn quan hệ cần hoàn tất trước.

~~~text
resolveDependencies
       |
       v
compileJava --------+
       |            |
       v            v
processResources  compileTestJava
       |            |
       +------v-----+
              |
              v
           test
              |
              v
           package
~~~

Đồ thị cho phép engine:

- Chỉ chạy các tác vụ nằm trên đường phụ thuộc của mục tiêu được yêu cầu.
- Chạy song song các tác vụ độc lập.
- Sắp xếp thứ tự dựa trên dependency thay vì thứ tự dòng trong file build.
- Xác định những tác vụ có đầu vào hoặc đầu ra cần kiểm tra.
- Tái sử dụng kết quả ở từng node thay vì chỉ cache toàn bộ build.

Phụ thuộc phải được khai báo đúng. Nếu package đọc output của compile nhưng không có dependency tới compile, build có thể chạy sai thứ tự hoặc không nhận ra output mới. Nếu khai báo dependency thừa, engine có thể phải chạy lại nhiều tác vụ không cần thiết.

Trong Gradle, nên nối task output với task input bằng Provider hoặc TaskProvider để Gradle suy ra quan hệ phụ thuộc. Chỉ dùng mustRunAfter hoặc shouldRunAfter để sắp xếp thứ tự không tự động tạo dependency cần thiết.

## 4. Task cache hoạt động bằng cách nào?

Một mô hình khái quát:

~~~text
Đặc tả tác vụ
      |
      v
Thu thập input và toolchain
      |
      v
Chuẩn hóa metadata
      |
      v
Tính cache key / action key
      |
      v
Tra cứu cache
      |
      +---- Có kết quả ----> Khôi phục outputs
      |
      +---- Không có ------> Thực thi action
                                  |
                                  v
                           Thu thập outputs
                                  |
                                  v
                              Lưu cache
~~~

Cache key thường là fingerprint được tạo từ các yếu tố như:

- Nội dung file đầu vào.
- Đường dẫn tương đối hoặc quy tắc path sensitivity.
- Giá trị tham số.
- Classpath hoặc dependency artifacts.
- Compiler, toolchain và phiên bản công cụ.
- Command line hoặc cấu hình tác vụ.
- Môi trường được khai báo.
- Các input metadata khác mà engine đưa vào khóa.

Định dạng và thành phần chính xác của key tùy build engine. Không nên tự giả định một cache key chỉ là hash của file source.

Nếu hai lần chạy có cùng key, engine coi chúng là cùng một phép tính theo hợp đồng. Điều đó chỉ an toàn khi task thực sự không phụ thuộc vào dữ liệu ẩn và tạo output xác định.

## 5. Cache key và fingerprint đầu vào

Fingerprint là dấu vân tay được tính từ một đầu vào. Với file, engine có thể dùng nội dung, metadata đường dẫn hoặc kết hợp nhiều thuộc tính.

Ví dụ:

~~~text
Input A: src/main/java/Order.java
Input B: compiler version 21
Input C: --release 21
Input D: dependency classpath fingerprint

Task key = HASH(A, B, C, D, task implementation)
~~~

Nếu nội dung Order.java thay đổi, fingerprint của input A thay đổi và task key thay đổi. Nếu compiler version đổi, task key cũng phải phản ánh khác biệt vì bytecode có thể khác.

### Path sensitivity

Đường dẫn có thể ảnh hưởng kết quả. Ví dụ compiler hoặc generator có thể ghi tên file nguồn vào output. Khi đó đường dẫn là một phần của input.

Nhưng nếu tác vụ chỉ cần nội dung file, việc đưa absolute path của workspace vào key có thể làm cache miss khi cùng repository được checkout ở thư mục khác.

Một số mức thường gặp:

- Absolute path: đường dẫn đầy đủ ảnh hưởng fingerprint.
- Relative path: đường dẫn tương đối theo một root được xác định ảnh hưởng fingerprint.
- Name only: chỉ tên file ảnh hưởng.
- None: chỉ nội dung file được xem xét, đường dẫn không ảnh hưởng.

Không có một lựa chọn đúng cho mọi task. Chọn mức path sensitivity thấp hơn thực tế có thể tạo cache hit sai; chọn cao hơn cần thiết có thể làm giảm tỷ lệ cache hit.

## 6. Cache hit, up-to-date và incremental build là ba khái niệm khác nhau

Các thuật ngữ này thường bị dùng lẫn nhau:

| Khái niệm | Câu hỏi | Hành vi |
| --- | --- | --- |
| Up-to-date | Outputs hiện tại có còn khớp với inputs và lịch sử task không? | Bỏ qua action vì output tại workspace đã hợp lệ |
| Build cache hit | Có output đã lưu cho cùng cache key không? | Khôi phục output từ local hoặc remote cache |
| Incremental build | Có thể chỉ xử lý phần đầu vào thay đổi không? | Chỉ tính lại phần bị ảnh hưởng nếu task hỗ trợ incremental |

Một task có thể up-to-date mà không cần tải output từ cache. Nếu output bị xóa nhưng cache có kết quả, task có thể được khôi phục từ cache. Một compiler incremental có thể chạy và chỉ biên dịch một phần thay đổi, thay vì bỏ qua hoàn toàn task.

### Ví dụ trạng thái task trong Gradle

Gradle có thể báo các outcome như:

- UP-TO-DATE: output tại workspace đã được xem là còn hợp lệ.
- FROM-CACHE: output được lấy từ build cache.
- SUCCESS: task thực thi và hoàn tất.
- NO-SOURCE: không có source phù hợp để xử lý.
- SKIPPED: task bị bỏ qua theo điều kiện hoặc cấu hình.

Outcome cụ thể còn phụ thuộc loại task và phiên bản Gradle. Điểm cần nhớ là FROM-CACHE không đồng nghĩa với UP-TO-DATE.

## 7. Local cache và remote cache

**Local cache** lưu kết quả trên máy developer hoặc runner hiện tại. Nó giúp lần build sau trên cùng máy không phải thực hiện lại task đã có kết quả.

**Remote cache** cho phép nhiều máy hoặc CI runner chia sẻ kết quả:

~~~text
Developer A --------+
                    |
CI runner ----------+----> Remote Build Cache
                    |
Developer B --------+
~~~

Nếu CI đã biên dịch một commit và lưu outputs, developer khác có thể lấy lại kết quả khi input key khớp. Ngược lại, kết quả từ máy developer có thể được CI dùng lại nếu chính sách tin cậy cho phép.

Remote cache đặc biệt hữu ích trong môi trường runner ngắn hạn, nơi local disk có thể bị xóa sau mỗi job.

### Đọc và ghi cache

Một cache có thể cho phép:

- Read-only: chỉ tải kết quả.
- Write-only: chỉ upload kết quả.
- Read-write: cả tải và ghi.

CI chính thức có thể được cấp quyền ghi; pull request từ fork không đáng tin cậy thường chỉ nên đọc cache công khai hoặc cache được giới hạn riêng. Việc ai có quyền upload cần được xem như một quyết định bảo mật.

## 8. Gradle: khai báo input và output cho task

Gradle có thể cache output của task khi task được đánh dấu phù hợp và khai báo input/output chính xác. Ví dụ một task sinh file cấu hình từ template:

~~~kotlin
@CacheableTask
abstract class GenerateConfig : DefaultTask() {

    @get:Input
    abstract val environmentName: Property<String>

    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val templateFile: RegularFileProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val template = templateFile.get().asFile.readText()
        val result = template.replace(
            "{{environment}}",
            environmentName.get()
        )

        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(result)
        }
    }
}
~~~

Task khai báo:

- environmentName là input scalar.
- templateFile là input file, sử dụng relative path sensitivity.
- outputFile là file được tạo.
- @CacheableTask cho Gradle biết output của task có thể được lưu trong build cache khi hợp đồng task đáp ứng yêu cầu.

Action đọc những input đã khai báo và tạo output. Nếu template hoặc environmentName thay đổi, task key thay đổi. Nếu chúng không đổi và output có trong cache, Gradle có thể phục hồi file thay vì chạy lại generate().

### Đăng ký task

~~~kotlin
tasks.register<GenerateConfig>("generateStagingConfig") {
    environmentName.set("staging")
    templateFile.set(layout.projectDirectory.file("config/app.template"))
    outputFile.set(layout.buildDirectory.file("generated/app.conf"))
}
~~~

Trong build thực tế, environmentName thường đến từ cấu hình đã được xác định và kiểm soát. Không nên lấy giá trị ngẫu nhiên hoặc biến môi trường không khai báo bên trong TaskAction.

## 9. Vì sao khai báo input/output trong Gradle rất quan trọng?

Gradle cần mô tả đầu vào và đầu ra để:

- Xác định task có up-to-date hay không.
- Tính cache key.
- Lên kế hoạch task dependency.
- Khôi phục output từ cache.
- Phân biệt task có thể cache và task có side effect.

Nếu TaskAction đọc một file mà không khai báo @InputFile, thay đổi của file đó không nhất thiết làm task key thay đổi. Gradle có thể trả output cũ.

Nếu task ghi ra một file nhưng không khai báo @OutputFile hoặc @OutputDirectory, engine không thể quản lý output đúng cách cho up-to-date checking và build cache.

Nếu một task gửi email, cập nhật ticket hoặc deploy trực tiếp lên server, việc coi nó như task thuần có output cacheable thường sai. Cache hit có thể khiến side effect không được thực hiện ở lần chạy mới dù người dùng yêu cầu gửi hoặc deploy lại.

## 10. Gradle task cacheability và side effect

Task phù hợp với build cache thường có đặc điểm:

- Kết quả được xác định từ các input khai báo.
- Output có thể được tái tạo hoặc khôi phục.
- Không phụ thuộc trạng thái bên ngoài không được khai báo.
- Không có side effect cần lặp lại mỗi lần task được yêu cầu.
- Output không chứa dữ liệu ngẫu nhiên hoặc thời điểm chạy không được mô hình hóa.

Ví dụ phù hợp:

- Biên dịch source thành class files.
- Sinh source từ schema đã khai báo.
- Tạo archive từ file đầu vào.
- Chuyển đổi tài liệu từ nội dung xác định.

Ví dụ thường không nên cache như một phép tính thuần:

- Gửi email.
- Deploy phiên bản lên production.
- Tạo ticket trên hệ thống bên ngoài.
- Ghi dữ liệu vào database dùng chung.
- Gửi thông báo cần được gửi mỗi lần workflow chạy.

Có thể tách workflow thành hai phần: task thuần tạo artifact có thể cache, và task triển khai có side effect được chạy theo chính sách riêng.

## 11. Gradle build cache được bật như thế nào?

Build cache có thể được bật trong gradle.properties:

~~~properties
org.gradle.caching=true
~~~

Hoặc dùng tùy chọn dòng lệnh:

~~~bash
./gradlew build --build-cache
~~~

Tùy cấu hình, Gradle có thể dùng local build cache và remote build cache. Remote cache cần được cấu hình trong build logic hoặc settings, bao gồm endpoint, quyền truy cập và chính sách push/pull.

Một số task không cache theo mặc định vì không bảo đảm an toàn hoặc vì chưa khai báo cacheable. Không nên đánh dấu @CacheableTask chỉ để tăng số cache hit; trước hết cần xác minh action có thuần và mọi input đều được khai báo.

## 12. Bazel: action cache và content-addressable storage

Bazel mô hình hóa build dưới dạng actions. Một action nhận input artifacts, command, arguments, environment và toolchain, rồi tạo output artifacts.

Hai khái niệm quan trọng:

- **Action cache:** ánh xạ action key tới metadata của kết quả đã thực hiện.
- **Content-addressable storage (CAS):** lưu nội dung artifact theo digest của nội dung.

Mô hình:

~~~text
Rule
 |
 v
Action (command + inputs + environment + toolchain)
 |
 v
Action key
 |
 +----> Action Cache ----> output digests
                           |
                           v
                    Content Addressable
                         Storage
                           |
                           v
                     Output bytes
~~~

Action cache cho biết action key đã có kết quả nào. CAS lưu bytes của các artifact theo digest. Tách hai lớp giúp metadata action và nội dung output có thể được chia sẻ, tải xuống và kiểm tra bằng hash.

### Rule Bazel và input/output tường minh

Ví dụ rule khái niệm:

~~~python
def _generate_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name + ".txt")

    ctx.actions.run(
        executable = ctx.executable.generator,
        tools = [ctx.executable.generator],
        inputs = [ctx.file.template],
        outputs = [output],
        arguments = [
            ctx.file.template.path,
            output.path,
        ],
        mnemonic = "GenerateText",
    )

    return [DefaultInfo(files = depset([output]))]

generate_text = rule(
    implementation = _generate_impl,
    attrs = {
        "template": attr.label(allow_single_file = True),
        "generator": attr.label(executable = True, cfg = "exec"),
    },
)
~~~

Rule khai báo file template, executable và output. Thuộc tính generator được cấu hình để chạy trong execution configuration; tools đưa executable vào tập công cụ của action. Bazel có thể xây action graph và xác định các artifact cần thiết. Một rule thực tế còn phải khai báo environment cần thiết theo API phù hợp, đồng thời bảo đảm generator không đọc file ẩn ngoài inputs.

### Remote cache và remote execution

Remote cache cho phép tải kết quả action đã được thực hiện ở nơi khác. Remote execution đi xa hơn: build system gửi action cùng inputs tới worker từ xa để worker thực thi.

Hai khả năng có thể cùng sử dụng nhưng không đồng nghĩa:

- Remote cache: tìm và tái sử dụng kết quả có sẵn.
- Remote execution: phân phối việc thực thi action tới máy khác.

Build có thể dùng remote cache mà vẫn thực thi task cache miss trên máy local. Cũng có thể dùng remote execution và lưu kết quả vào remote cache để các build sau dùng lại.

## 13. So sánh Gradle và Bazel

| Khía cạnh | Gradle | Bazel |
| --- | --- | --- |
| Đơn vị thực thi | Task | Action do rule tạo |
| Đồ thị | Task graph | Action/target graph |
| Mô tả input/output | Task properties và annotations | Rule khai báo artifacts, tools, arguments |
| Cache | Local và remote build cache | Action cache và CAS |
| Incremental | Up-to-date checks, incremental task API | Phân tích lại action graph và reuse action outputs |
| Mở rộng | Plugin và custom task | Rule và toolchain |
| Trọng tâm | Build automation linh hoạt, task-oriented | Build graph có tính xác định và hermetic cao |

Hai hệ thống có thuật ngữ và chi tiết implementation khác nhau. Nguyên tắc chung là kết quả chỉ được tái sử dụng khi engine xác định danh tính tác vụ và đầu vào tương đương theo hợp đồng.

## 14. Reproducible build là gì?

Một build tái lập được khi cùng source, dependency, toolchain và môi trường được xác định tạo ra kết quả tương đương theo tiêu chí đã đặt ra.

Có hai mức thường được nhắc đến:

- **Functional reproducibility:** artifact hoạt động tương đương, dù bytes có thể khác vì metadata hoặc timestamp.
- **Bit-for-bit reproducibility:** output bytes giống hệt, thường kiểm tra bằng checksum.

Ví dụ:

~~~text
Build A: app.jar -> SHA-256 = abc...
Build B: app.jar -> SHA-256 = abc...

Hai artifact có checksum giống nhau.
~~~

Bit-for-bit reproducibility hữu ích cho supply chain security, audit và xác minh artifact. Functional reproducibility vẫn có giá trị khi định dạng output chứa metadata không ổn định nhưng không làm thay đổi hành vi.

## 15. Determinism là nền tảng của cache an toàn

Một phép tính deterministic tạo cùng output khi các input liên quan giống nhau.

~~~text
f(input) = output

Nếu input giống nhau:
f(input) luôn trả cùng output
~~~

Một tác vụ có thể không deterministic nếu nó:

- Đọc thời gian hiện tại.
- Sinh UUID hoặc random value không có seed khai báo.
- Dựa vào thứ tự duyệt file không ổn định.
- Đọc dữ liệu từ mạng có thể thay đổi.
- Dựa vào biến môi trường không khai báo.
- Ghi đường dẫn tuyệt đối của workspace.
- Dùng locale hoặc timezone của máy chạy.
- Phụ thuộc vào thứ tự thread hoàn tất.

Nếu những yếu tố này ảnh hưởng output, chúng phải được loại bỏ, cố định hoặc đưa vào input contract. Nếu không thể, task không nên được cache như một phép tính thuần.

## 16. Hermetic task: giới hạn tác động của môi trường bên ngoài

Hermetic task là tác vụ được cô lập để chỉ phụ thuộc vào những đầu vào đã khai báo và công cụ được xác định. Mục tiêu là cùng inputs tạo cùng kết quả, bất kể task chạy trên máy developer hay CI worker.

Một tác vụ kém hermetic:

~~~bash
#!/usr/bin/env bash
curl https://example.com/latest-schema.json -o schema.json
generator schema.json output.java
~~~

URL latest có thể trả nội dung khác nhau ở hai thời điểm. File tải về cũng không được khai báo trong build graph trước khi thực thi.

Một cách tốt hơn là tải schema trong một bước dependency có phiên bản hoặc checksum cố định, lưu thành artifact đã xác định rồi khai báo file đó làm input cho generator:

~~~text
Pinned schema artifact
        |
        v
Generate source task
        |
        v
Generated Java files
~~~

Task sinh source lúc này có thể chạy offline với inputs đã có.

## 17. Các nguồn nondeterminism thường gặp

| Nguồn | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Thời gian hiện tại | Timestamp khác nhau giữa các lần chạy | Chuẩn hóa timestamp hoặc khai báo thời gian như input |
| Random/UUID | Output khác dù source không đổi | Seed cố định hoặc tách khỏi task cacheable |
| File system order | Thứ tự file không ổn định | Sort danh sách theo quy tắc rõ |
| Locale | Format số/ngày khác | Cố định locale |
| Timezone | Timestamp hoặc ngày khác | Cố định timezone, thường UTC |
| Environment variables | Máy có biến khác nhau | Khai báo và truyền input tường minh |
| Network | Nội dung remote thay đổi | Pin version, checksum và tải trước |
| Parallel execution | Race condition hoặc thứ tự ghi | Loại bỏ shared mutable state, đồng bộ rõ |
| Absolute path | Artifact chứa đường dẫn workspace | Dùng relative path hoặc chuẩn hóa |
| Archive metadata | Timestamp, owner, permission khác | Chuẩn hóa metadata khi đóng gói |
| Toolchain | Compiler hoặc linker khác | Pin toolchain và version |

Không phải mọi yếu tố môi trường đều cần cố định giống nhau. Điều cần làm là xác định yếu tố nào thực sự ảnh hưởng output và mô hình hóa nó trong contract.

## 18. Dependency locking và tính tái lập

Khai báo dependency với version range có thể khiến hai lần build resolve ra các phiên bản khác nhau:

~~~kotlin
dependencies {
    implementation("org.example:library:1.+")
}
~~~

Ở thời điểm khác, version 1.8 có thể được thay bằng 1.9. Source không đổi nhưng classpath và kết quả build có thể đổi.

Dependency locking ghi lại phiên bản đã resolve để lần build sau dùng cùng phiên bản theo lock state. Với Gradle, dependency locking có thể được bật theo configuration hoặc theo project.

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Sau khi resolve và ghi lock state theo quy trình của dự án, commit các lockfile cần thiết để developer và CI dùng cùng dependency graph.

Locking không tự bảo đảm artifact repository luôn cung cấp đúng bytes. Có thể bổ sung dependency verification bằng checksum hoặc signature để kiểm tra nội dung artifact.

## 19. Pin toolchain và plugin version

Build phụ thuộc cả compiler, runtime, plugin và tool được gọi bên ngoài:

- JDK version.
- Kotlin/Scala compiler version.
- Gradle wrapper version.
- Gradle plugin version.
- Node, Python hoặc native compiler version nếu build dùng chúng.
- Container image hoặc toolchain image.

Nếu toolchain thay đổi, output có thể thay đổi dù source không đổi. Build nên pin version và dùng wrapper hoặc toolchain resolver có cấu hình rõ.

Ví dụ Gradle Java toolchain:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

Đoạn cấu hình xác định major Java toolchain. Để tăng khả năng tái lập, môi trường CI cũng cần có quy tắc phân giải JDK cụ thể và không để mỗi máy tự chọn một bản cài tùy ý.

## 20. Environment variables và system properties

Một task có thể vô tình đọc:

~~~kotlin
val region = System.getenv("DEPLOY_REGION")
val buildLabel = System.getProperty("build.label")
~~~

Nếu các giá trị này ảnh hưởng output nhưng không được khai báo, Gradle có thể không đưa chúng vào fingerprint. Cache có nguy cơ trả output được tạo với region hoặc build label khác.

Hãy truyền các giá trị cần thiết thành task properties:

~~~kotlin
@get:Input
abstract val deployRegion: Property<String>
~~~

và gán giá trị từ cấu hình đã kiểm soát. Đối với secret, không nên đưa giá trị bí mật trực tiếp vào cache key hoặc output; cần xem xét liệu task có nên cache không, và dùng cơ chế secret phù hợp.

Nếu secret ảnh hưởng output, bỏ qua nó khỏi input contract có thể gây cache hit sai. Đưa secret thô vào key có thể làm lộ hoặc tạo rủi ro lưu trữ. Giải pháp thường là không cache task phụ thuộc secret hoặc dùng một fingerprint an toàn theo thiết kế bảo mật của hệ thống.

## 21. Đường dẫn tuyệt đối và workspace portability

Một build có thể chạy ở:

~~~text
/home/runner/work/project
D:\agent\_work\project
/workspace/project
~~~

Nếu output chứa absolute path của máy tạo artifact, bytes có thể khác nhau. Nếu cache key cũng chứa absolute path, các máy không dùng chung kết quả dù source giống nhau.

Các cách giảm phụ thuộc:

- Dùng relative path trong metadata khi có thể.
- Chuẩn hóa root workspace.
- Tránh ghi absolute path vào generated source hoặc archive.
- Truyền source root rõ ràng và chuẩn hóa trước khi sinh output.
- Chọn PathSensitivity đúng với ngữ nghĩa task.

Không nên loại path khỏi fingerprint nếu path thực sự ảnh hưởng nội dung output. Trong trường hợp đó, path cần được mô hình hóa theo dạng ổn định, chẳng hạn relative path trong project.

## 22. Archive và timestamp

Một file JAR hoặc ZIP có thể chứa timestamp, file order, permission và metadata của từng entry. Hai lần đóng gói cùng nội dung nhưng khác timestamp vẫn có thể tạo checksum khác.

Để có output tái lập:

- Sắp xếp entry theo thứ tự xác định.
- Chuẩn hóa timestamp.
- Chuẩn hóa owner/group/permission nếu định dạng lưu các thuộc tính này.
- Không đưa thời gian build hiện tại vào manifest trừ khi được chủ động cố định.
- Dùng phiên bản công cụ đóng gói ổn định.

Ví dụ, build có thể ghi Build-Time vào manifest. Khi đó hai artifact từ hai thời điểm khác nhau không thể giống byte-for-byte. Nếu timestamp phục vụ audit, hãy cân nhắc lưu nó ở metadata phát hành bên ngoài artifact hoặc chấp nhận rằng tiêu chí reproducibility không phải byte-identical.

## 23. Cache invalidation: khi nào kết quả cũ không còn hợp lệ?

Cache invalidation xảy ra khi engine xác định một entry không còn phù hợp hoặc không nên dùng.

Một cache key mới sẽ được tạo nếu input có liên quan thay đổi. Ví dụ:

- Source file thay đổi.
- Compiler version thay đổi.
- Build flag thay đổi.
- Dependency classpath thay đổi.
- Toolchain thay đổi.
- Environment input đã khai báo thay đổi.

Ngoài key mismatch, cache có thể bị xóa do eviction, TTL, dung lượng hoặc chính sách quản trị. Remote cache có thể bị vô hiệu hóa theo namespace hoặc version.

Không nên dùng thao tác xóa toàn bộ cache như cách sửa mặc định cho mọi lỗi. Nếu cache key thiếu input, xóa cache chỉ che vấn đề trong một thời gian; lần chạy sau vẫn có thể tái sử dụng sai.

## 24. False cache hit và false cache miss

Hai lỗi thiết kế quan trọng:

**False cache hit:** engine nghĩ input giống nhau nhưng thực tế có một yếu tố ảnh hưởng output đã thay đổi. Kết quả cũ được dùng sai.

Ví dụ task đọc file settings.local nhưng không khai báo file này. Người dùng sửa file; cache key không đổi; engine khôi phục output cũ.

**False cache miss:** engine nghĩ input khác dù kết quả thực tế tương đương. Tác vụ chạy lại không cần thiết.

Ví dụ cache key chứa absolute workspace path dù task chỉ dùng nội dung file. Developer A và CI có cùng source nhưng path khác, nên không dùng chung cache.

| Trường hợp | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| False hit | Output sai hoặc stale | Khai báo mọi input ảnh hưởng |
| False miss | Mất hiệu quả cache | Chuẩn hóa input và path sensitivity |

False hit ảnh hưởng correctness; false miss chủ yếu ảnh hưởng hiệu năng. Khi phải lựa chọn, ưu tiên tính đúng đắn.

## 25. Cache poisoning và ranh giới tin cậy

Remote cache có thể được nhiều developer và CI runner dùng chung. Nếu một actor không đáng tin có quyền ghi output dưới cache key mà build chính thức sẽ sử dụng, họ có thể làm build nhận artifact không đúng.

Đây là rủi ro cache poisoning.

Biện pháp giảm rủi ro:

- Phân tách cache theo mức độ tin cậy hoặc repository.
- Chỉ cấp quyền ghi cho CI đáng tin cậy.
- Pull request từ fork không được ghi vào cache release.
- Bảo vệ credential remote cache.
- Dùng digest để xác minh bytes của artifact.
- Kiểm soát toolchain và build definition.
- Ghi log nguồn tạo cache entry nếu hệ thống hỗ trợ.
- Có quy trình thu hồi hoặc xóa entry đáng ngờ.

Hash bảo đảm nội dung khớp digest, nhưng không chứng minh người tạo artifact có thẩm quyền. Integrity và provenance là hai vấn đề khác nhau.

## 26. Cache có thể chứa dữ liệu nhạy cảm

Outputs có thể chứa:

- Generated config có secret.
- File test chứa dữ liệu khách hàng.
- Debug symbols hoặc metadata nội bộ.
- Build artifact chứa credential do cấu hình sai.

Không upload những outputs nhạy cảm lên remote cache dùng chung. Kiểm tra quyền đọc cache cũng quan trọng như quyền ghi vì người dùng có thể tải output từ một build khác.

Task tạo output phụ thuộc secret thường cần được xem xét riêng. Có thể cần tắt cache, cô lập cache theo môi trường hoặc tạo artifact đã loại bỏ secret.

## 27. Remote cache và CI pipeline

Một pipeline điển hình:

~~~text
Pull request
    |
    v
Resolve pinned dependencies
    |
    v
Build with remote cache (read)
    |
    v
Run tests
    |
    v
Trusted main branch build
    |
    +--> Read remote cache
    |
    +--> Execute cache misses
    |
    +--> Upload trusted outputs
~~~

Chính sách có thể khác giữa pull request và branch chính:

- PR từ contributor đáng tin có thể được cấp read cache.
- PR từ fork chỉ đọc cache được phép công khai.
- Branch chính có quyền upload sau khi build và kiểm tra thành công.
- Release pipeline có thể dùng cache namespace riêng.

Không nên để mọi job cùng có quyền write chỉ vì cấu hình tiện lợi. Quyền cache cần phù hợp với quyền của source code và runner.

## 28. Cache versioning và namespace

Khi thay đổi quy tắc build, toolchain hoặc cách serialize output, có thể cần thay namespace hoặc cache version để tránh tái sử dụng entry cũ theo hợp đồng đã lỗi thời.

Một cache namespace có thể gắn với:

- Project hoặc repository.
- Branch hoặc trust domain.
- Toolchain generation.
- Phiên bản build logic.
- Hệ điều hành/kiến trúc nếu output phụ thuộc nền tảng.

Không cần đưa mọi thông tin vào namespace nếu build engine đã đưa chúng vào key. Nhưng khi có thay đổi semantics mà key cũ không phản ánh được, versioning namespace có thể là lớp bảo vệ bổ sung.

## 29. Khi nào nên dùng cache và khi nào không?

| Loại tác vụ | Cache? | Lý do |
| --- | --- | --- |
| Compile source với toolchain cố định | Thường có | Output xác định từ source và cấu hình |
| Generate code từ schema đã pin | Thường có | Input rõ và output có thể tái tạo |
| Package artifact có timestamp chuẩn hóa | Có thể | Có thể tái lập byte-for-byte |
| Unit test thuần, input rõ | Có thể | Kết quả có thể tái sử dụng nếu test không phụ thuộc môi trường ẩn |
| Integration test phụ thuộc service ngoài | Cân nhắc | Trạng thái ngoài có thể thay đổi |
| Gửi email hoặc notification | Không | Side effect cần thực hiện theo lần gọi |
| Deploy production | Thường không cache như output thuần | Cần thực hiện hành động triển khai và theo dõi trạng thái |
| Đọc dữ liệu thời gian thực | Không nếu dữ liệu không được snapshot | Kết quả thay đổi ngoài build graph |
| Sinh artifact chứa secret | Không dùng remote cache chung | Rủi ro rò rỉ |

Test caching là một quyết định riêng. Một test có thể được xem như tác vụ xác định nếu tất cả inputs và môi trường được mô hình hóa, nhưng nhiều integration test phụ thuộc service, clock, network hoặc dữ liệu dùng chung.

## 30. Debug khi cache không hoạt động

Khi task luôn chạy lại dù không có thay đổi:

1. Kiểm tra task có được đánh dấu cacheable không.
2. Kiểm tra inputs và outputs đã khai báo đầy đủ chưa.
3. Xem log để biết input property nào thay đổi.
4. Kiểm tra absolute path, timestamp và environment.
5. Kiểm tra task action có tạo output khác nhau mỗi lần không.
6. Kiểm tra dependency hoặc toolchain có version trôi nổi không.
7. Kiểm tra remote cache có truy cập được và có entry không.

Khi task lấy cache nhưng output có vẻ cũ:

1. Xác định file, env, system property hoặc network input nào chưa khai báo.
2. So sánh cache key giữa hai lần chạy.
3. Kiểm tra output có phụ thuộc working directory hoặc clock không.
4. Tắt cache trong một lần chạy kiểm chứng.
5. So sánh output từ clean build với output lấy cache.
6. Sửa contract trước khi xóa hoặc đổi namespace cache.

## 31. Công cụ chẩn đoán trong Gradle

Một số lệnh hữu ích:

~~~bash
./gradlew build --build-cache --info
./gradlew build --no-build-cache
./gradlew generateConfig --rerun-tasks
~~~

- --build-cache bật sử dụng build cache.
- --no-build-cache tắt cache cho lần chạy để so sánh.
- --rerun-tasks yêu cầu chạy lại các task được chọn thay vì dựa vào trạng thái up-to-date thông thường.
- --info cung cấp thêm thông tin để điều tra task outcome và lý do chạy.

Các tùy chọn có thể khác về chi tiết theo phiên bản Gradle. Hãy đọc log của task cụ thể, không chỉ nhìn tổng thời gian build.

Nếu muốn kiểm tra cache thực sự tái sử dụng, hãy chạy cùng task hai lần trong điều kiện tương đương, quan sát FROM-CACHE hoặc UP-TO-DATE và xác minh output. Xóa output giữa hai lần có thể giúp kiểm tra đường khôi phục từ cache, nhưng phải thực hiện trong workspace thử nghiệm phù hợp.

## 32. Kiểm thử tính tái lập

Một quy trình kiểm tra có thể:

1. Dùng checkout sạch ở workspace A.
2. Dùng cùng commit và toolchain ở workspace B.
3. Resolve dependency từ lockfile và xác minh checksum.
4. Chạy build với cache tắt ở cả hai workspace.
5. So sánh checksum các artifact quan trọng.
6. Nếu khác, so sánh file archive entries, timestamp, path và metadata.
7. Chạy lại với cache bật để xác minh output được khôi phục giống clean build.

Ví dụ so sánh:

~~~bash
sha256sum build/libs/app.jar
~~~

Trên Windows có thể dùng Get-FileHash trong PowerShell:

~~~powershell
Get-FileHash .\build\libs\app.jar -Algorithm SHA256
~~~

Nếu output không thể giống byte-for-byte vì chứa metadata có chủ đích, hãy xác định tiêu chí functional equivalence và kiểm tra theo tiêu chí đó.

## 33. Build cache, dependency cache và compiler incremental cache

Không phải mọi cache trong build đều là task output cache:

| Cache | Lưu gì? | Tác dụng |
| --- | --- | --- |
| Dependency cache | Artifact dependency đã tải và metadata resolve | Giảm tải mạng và resolve |
| Task/build cache | Outputs của task theo input fingerprint | Không thực thi lại tác vụ có kết quả tương ứng |
| Compiler incremental state | Thông tin phân tích hoặc phần đã biên dịch | Chỉ xử lý phần source bị ảnh hưởng |
| Configuration cache | Mô hình cấu hình build đã lưu theo điều kiện phù hợp | Giảm chi phí cấu hình Gradle |
| Operating system/page cache | Nội dung file hoặc page trong bộ nhớ | Giảm I/O vật lý |

Các cache này có vòng đời và điều kiện invalidation khác nhau. Xóa dependency cache không đồng nghĩa xóa task cache; tắt build cache không nhất thiết tắt compiler incremental processing.

## 34. Configuration cache không phải build cache

Gradle configuration cache lưu kết quả cấu hình build để giảm thời gian cấu hình ở lần chạy sau. Build cache lưu outputs của task.

Một build có thể:

- Có configuration cache hit nhưng task vẫn phải chạy.
- Có build cache hit nhưng phải cấu hình build lại.
- Có cả hai loại cache hit.
- Không có cache hit nào nhưng task vẫn UP-TO-DATE từ output trong workspace.

Phân biệt hai lớp này giúp điều tra đúng nút thắt: thời gian cấu hình, thời gian thực thi task hay thời gian tải artifact.

## 35. Theo dõi hiệu quả cache

Một hệ thống build nên theo dõi:

- Tỷ lệ cache hit theo task hoặc nhóm task.
- Tỷ lệ cache miss.
- Thời gian thực thi khi miss.
- Thời gian tải và giải nén output khi hit.
- Dung lượng cache và tốc độ eviction.
- Tỷ lệ lỗi upload/download.
- Số task không cache được và lý do.
- Thời gian build end-to-end.

Cache hit ratio cao chưa chắc build nhanh hơn. Một output rất lớn có thể tải từ remote chậm hơn chạy lại task nhẹ. Cần so sánh chi phí khôi phục với chi phí thực thi.

Đừng tối ưu chỉ theo phần trăm hit. Mục tiêu là giảm tổng thời gian và chi phí mà vẫn giữ correctness, bảo mật và khả năng tái lập.

## 36. Checklist thiết kế một task cacheable

Trước khi bật cache, hãy kiểm tra:

1. Task có mô tả đầy đủ inputs không?
2. Mọi file được đọc có được khai báo không?
3. Mọi tham số, dependency và toolchain ảnh hưởng output có được fingerprint không?
4. Outputs có được khai báo chính xác không?
5. Task có đọc dữ liệu ẩn từ environment, network, clock hoặc filesystem không?
6. Output có deterministic không?
7. Path sensitivity có phù hợp không?
8. Task có side effect cần chạy mỗi lần không?
9. Có thể khôi phục output từ cache mà không cần chạy action không?
10. Remote cache có phân quyền đọc/ghi đúng không?
11. Outputs có chứa secret hoặc dữ liệu nhạy cảm không?
12. Có thể tái lập build ở hai workspace sạch không?
13. Có log và công cụ để giải thích cache hit/miss không?
14. Cache invalidation và namespace có chính sách rõ không?

## 37. Ví dụ hoàn chỉnh: sinh tài liệu từ schema đã khóa phiên bản

Giả sử dự án sinh Java DTO và tài liệu API từ schema OpenAPI đã được lưu trong repository. Task generator có thể khai báo:

| Input | Vai trò |
| --- | --- |
| openapi.yaml | Schema nguồn |
| generator.jar | Công cụ sinh code đã pin |
| generator version | Phiên bản generator |
| packageName | Tham số sinh package |
| Java target | Phiên bản ngôn ngữ |

Outputs:

- Generated Java source.
- Generated API reference.
- Metadata của generator nếu cần.

Luồng:

~~~text
Pinned OpenAPI schema
        |
        +------> Generator JAR (pinned)
        |
        +------> packageName / Java target
                     |
                     v
                Cache key
                     |
                     v
                Code generation
                     |
                     v
           Generated source + docs
                     |
                     v
                 Build cache
~~~

Nếu schema, generator, packageName và Java target không đổi, output có thể được lấy từ cache. Nếu generator version đổi, key phải thay đổi. Nếu task đọc thêm một file config không khai báo, kết quả có thể sai khi file đó đổi.

Để tăng reproducibility:

- Pin generator artifact và checksum.
- Không tải schema từ URL latest trong lúc chạy task.
- Chuẩn hóa thứ tự output.
- Không ghi timestamp hiện tại vào source sinh ra.
- Dùng relative path ổn định.
- Kiểm thử clean build ở hai workspace.
- Chỉ upload output đã được tạo bởi runner đáng tin cậy.

## Kết luận

Bộ nhớ đệm tác vụ tái sử dụng output khi engine xác định một tác vụ có cùng danh tính đầu vào với lần chạy trước. Để kết luận đó đúng, task phải khai báo đầy đủ input, output, dependency, toolchain và môi trường ảnh hưởng kết quả. Gradle thể hiện hợp đồng này qua task properties và cache annotations; Bazel thể hiện qua action graph, action cache và content-addressable storage.

Cache hit, up-to-date và incremental build là các cơ chế khác nhau. Reproducible build đòi hỏi dependency được khóa, toolchain được pin, tác vụ deterministic và môi trường được kiểm soát. Khi có input ẩn, side effect hoặc nondeterminism, cache có thể trả kết quả sai. Khi thiết kế cache key, remote cache, quyền ghi và kiểm thử clean build một cách có hệ thống, build trở nên nhanh hơn mà vẫn giữ được tính đúng đắn và khả năng kiểm chứng.
