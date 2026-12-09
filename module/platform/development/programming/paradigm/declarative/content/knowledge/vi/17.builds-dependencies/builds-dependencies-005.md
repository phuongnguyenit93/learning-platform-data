# Cấu hình lười và tránh tạo tác dụng phụ trong giai đoạn cấu hình

Một build script Gradle vừa mô tả công việc cần làm, vừa được thực thi để tạo mô hình build. Nếu script tạo tất cả task ngay lập tức, đọc file, resolve dependency, gọi mạng hoặc chạy process trong lúc cấu hình, một lệnh chỉ muốn chạy một task nhỏ vẫn có thể kích hoạt nhiều công việc không liên quan. Build trở nên chậm, khó dự đoán và khó tái sử dụng kết quả cấu hình.

Gradle cung cấp mô hình cấu hình lười (lazy configuration) để trì hoãn việc tạo và cấu hình task đến khi thực sự cần. Provider API cho phép nối giá trị, đầu vào và đầu ra mà chưa phải đọc chúng ngay. Task Configuration Avoidance giúp build chỉ hiện thực hóa các task liên quan đến task graph. Khi kết hợp với việc khai báo input/output rõ ràng, build có thể tránh tác dụng phụ ngoài ý muốn trong giai đoạn cấu hình và hỗ trợ incremental build, build cache cùng configuration cache.

Bài viết tập trung vào cách tổ chức build theo hướng khai báo: hiểu các giai đoạn của Gradle, đăng ký task lười, truyền dữ liệu qua Provider và Property, nối task bằng dependency provider, trì hoãn dependency resolution, và đặt thao tác có side effect vào đúng giai đoạn thực thi. Ta cũng sẽ phân biệt configuration cache với build cache, nhận diện các mẫu code làm mất tính lười và kiểm thử hành vi của build logic.

## 1. Giai đoạn cấu hình và giai đoạn thực thi

Gradle thường làm việc qua ba giai đoạn chính:

1. **Initialization:** đọc settings, xác định build và các project tham gia.
2. **Configuration:** đánh giá build script và plugin, tạo project model, đăng ký task, thiết lập dependency và xác định task graph cần chạy.
3. **Execution:** thực thi các task trong graph theo quan hệ phụ thuộc và thứ tự đã khai báo.

~~~mermaid
flowchart TD
    A["Initialization"] --> B["Configuration"]
    B --> C["Chọn task graph"]
    C --> D["Execution"]
    D --> E["Task actions"]
~~~

Một lệnh như ./gradlew test vẫn cần Gradle đọc cấu hình để biết task test là gì và nó phụ thuộc vào những task nào. Trong mô hình thông thường, các project build script được đánh giá để hình thành model; configuration cache có thể giúp bỏ qua việc chạy lại các script khi cấu hình trước đó còn dùng được.

### 1.1. Configuration không phải Execution

Đoạn sau thực hiện ghi file ngay khi build script được đánh giá:

~~~kotlin
val generated = file("$buildDir/generated/version.txt")
generated.parentFile.mkdirs()
generated.writeText("1.0.0")
~~~

Nếu đoạn này nằm ở top-level build script, nó có thể chạy ngay cả khi người dùng chỉ yêu cầu help, tasks hoặc một task không cần file đó. Việc ghi file là side effect của configuration.

Ta nên mô tả một task có output file, rồi để task action tạo file khi task được đưa vào graph và cần thực thi:

~~~kotlin
tasks.register("writeVersion") {
    val output = layout.buildDirectory.file("generated/version.txt")
    outputs.file(output)

    doLast {
        val target = output.get().asFile
        target.parentFile.mkdirs()
        target.writeText("1.0.0")
    }
}
~~~

Ví dụ trên minh họa ranh giới cơ bản. Trong build thực tế, nên dùng task type có property @OutputFile thay vì chỉ khai báo output thủ công trong script; task type giúp Gradle hiểu hợp đồng của công việc và dễ kiểm thử hơn.

### 1.2. Task graph quyết định công việc cần chạy

Task không được thực thi chỉ vì nó đã được khai báo. Task phải được yêu cầu trực tiếp hoặc được đưa vào graph qua dependsOn, finalizer hay một quan hệ phù hợp khác.

Ví dụ:

~~~kotlin
tasks.register("verifyRelease") {
    dependsOn("test", "checkLicense")
}
~~~

Khi chạy verifyRelease, Gradle thêm các dependency task vào graph. Nếu chỉ chạy help, verifyRelease, test và checkLicense không tự chạy.

## 2. Vì sao cần cấu hình lười?

Một build lớn có thể chứa hàng trăm hoặc hàng nghìn task được tạo từ plugin, source set, module con và công cụ sinh code. Nhiều lệnh chỉ dùng một phần nhỏ của mô hình đó.

Cấu hình lười giúp:

- Tránh tạo object task không cần thiết.
- Tránh chạy logic cấu hình cho task không được sử dụng.
- Giảm thời gian và bộ nhớ ở giai đoạn configuration.
- Giữ dependency graph dễ dự đoán.
- Trì hoãn đọc giá trị hoặc resolve file đến khi cần.
- Hỗ trợ configuration cache và các tối ưu của Gradle.

Điều quan trọng là phân biệt hai mức:

- **Lazy registration:** task được đăng ký nhưng chưa có instance.
- **Lazy value:** giá trị được mô tả bằng Provider và chỉ được tính hoặc đọc khi có consumer cần.

Một task có thể được đăng ký lười nhưng build script vẫn đọc file hoặc gọi mạng ngay tại top-level. Chỉ dùng tasks.register không tự làm mọi thứ trong build script trở nên lười.

## 3. Đăng ký task bằng TaskProvider

Gradle cung cấp TaskProvider<T> để đại diện cho task mà chưa cần tạo instance ngay.

### 3.1. Cách eager

~~~kotlin
tasks.create("generateDocs") {
    group = "documentation"
    description = "Generate project documentation"
}
~~~

create tạo task ngay khi dòng lệnh được đánh giá. Với nhiều task, cách này có thể làm tăng lượng công việc configuration dù task không nằm trong graph.

### 3.2. Cách lazy

~~~kotlin
val generateDocs = tasks.register("generateDocs") {
    group = "documentation"
    description = "Generate project documentation"
}
~~~

register trả về TaskProvider. Gradle chỉ tạo task khi cần hiện thực hóa nó, ví dụ khi task được yêu cầu hoặc một thao tác cần truy cập instance task.

### 3.3. Đăng ký task có kiểu

Với task type, kiểu được khai báo ngay:

~~~kotlin
val packageApp = tasks.register<Jar>("packageApp") {
    archiveClassifier.set("application")
}
~~~

TaskProvider giữ kiểu Jar, giúp IDE hỗ trợ completion và cho phép truy cập property theo kiểu an toàn mà không cần cast.

### 3.4. So sánh các API thường gặp

| API | Hành vi | Khuyến nghị |
|---|---|---|
| tasks.create(name) | Tạo task ngay | Tránh trong build logic mới |
| tasks.register(name) | Đăng ký task lười | Ưu tiên |
| tasks.getByName(name) | Lấy instance và hiện thực hóa task | Tránh nếu chỉ cần nối provider |
| tasks.named(name) | Lấy TaskProvider cho task đã đăng ký | Ưu tiên |
| tasks.all { } | Áp dụng action và có thể hiện thực hóa toàn bộ task | Tránh |
| tasks.configureEach { } | Cấu hình lười cho task hiện có và được đăng ký sau | Ưu tiên |
| withType<T>().all { } | Có thể hiện thực hóa các task cùng kiểu | Tránh |
| withType<T>().configureEach { } | Cấu hình lười các task cùng kiểu | Ưu tiên |

Tên API có thể giống nhau nhưng khác về thời điểm hiện thực hóa. Hãy chọn API giữ được provider thay vì lấy object task sớm.

## 4. Task Configuration Avoidance

Task Configuration Avoidance là nhóm API và quy tắc giúp Gradle tránh hiện thực hóa task không cần thiết.

### 4.1. tasks.register

Đăng ký task và nhận provider:

~~~kotlin
val verifySchema = tasks.register("verifySchema") {
    group = "verification"
    description = "Verify configuration schemas"
}
~~~

Không cần gọi get() chỉ để lưu task vào biến. Biến verifySchema đã là một handle lười.

### 4.2. tasks.named

Khi task đã được đăng ký bởi plugin hoặc build script khác:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.encoding = "UTF-8"
}
~~~

named yêu cầu task có tên đó tồn tại trong task container và trả provider để cấu hình nó. Không cần gọi getByName chỉ để đặt một property.

### 4.3. configureEach

Khi muốn áp dụng cấu hình cho tất cả task cùng kiểu:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

Action được áp dụng khi từng task phù hợp được hiện thực hóa. Task không liên quan có thể không cần được tạo chỉ vì rule này tồn tại.

### 4.4. Tránh all

~~~kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
~~~

all có thể buộc task hiện có cùng kiểu được hiện thực hóa để áp dụng action. Với build lớn, điều này làm mất lợi ích của task configuration avoidance.

### 4.5. Không gọi get() nếu chưa cần instance

~~~kotlin
val jarTask = tasks.named<Jar>("jar")

// Không cần jarTask.get() ở giai đoạn configuration.
tasks.register<Copy>("copyJar") {
    from(jarTask.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("distribution"))
}
~~~

jarTask vẫn là provider. flatMap nối provider của task với provider output của task đó. Khi output được sử dụng, Gradle có thể giữ thông tin quan hệ task để đưa task tạo file vào graph.

## 5. Provider API: mô tả giá trị thay vì đọc ngay

Provider API là nền tảng của cấu hình lười. Provider<T> mô tả một giá trị có thể được cung cấp trong tương lai. Giá trị có thể đến từ property, environment variable, Gradle property, output của task hoặc phép biến đổi từ một provider khác.

### 5.1. Provider và Property

- Provider<T> là nguồn giá trị chỉ đọc.
- Property<T> là property có thể nhận giá trị hoặc được nối với provider khác.
- DirectoryProperty và RegularFileProperty mô tả thư mục và file.
- ConfigurableFileCollection mô tả tập file có thể được cấu hình dần.

Ví dụ:

~~~kotlin
val appVersion: Provider<String> =
    providers.gradleProperty("appVersion").orElse("1.0.0")
~~~

Đoạn code mô tả cách lấy appVersion từ Gradle property, nếu không có thì dùng 1.0.0. Nó chưa cần đọc giá trị thành String ngay.

### 5.2. map: biến đổi một giá trị

~~~kotlin
val normalizedVersion = appVersion.map { value ->
    value.trim()
}
~~~

map tạo provider mới. Phép biến đổi được thực hiện khi giá trị nguồn được yêu cầu, thay vì chạy ngay lúc khai báo.

### 5.3. flatMap: nối provider lồng nhau

~~~kotlin
val outputDirectory = providers.gradleProperty("outputDir")
    .orElse("build/generated")
    .map { file(it) }

val markerFile = outputDirectory.map { directory ->
    directory.resolve("marker.txt")
}
~~~

Trong ví dụ này, mỗi bước tạo một provider mới từ provider trước. Khi cần kết quả, Gradle lần theo chuỗi để tính giá trị.

Nếu phép biến đổi trả về một Provider<U>, dùng flatMap để tránh tạo Provider<Provider<U>>:

~~~kotlin
val archive = tasks.named<Jar>("jar")
    .flatMap { it.archiveFile }
~~~

### 5.4. Kết hợp nhiều provider

Có thể dùng zip hoặc các phép kết hợp tương đương để tạo giá trị từ nhiều nguồn:

~~~kotlin
val versionLabel = appVersion.zip(
    providers.gradleProperty("releaseChannel").orElse("stable")
) { version, channel ->
    "$version-$channel"
}
~~~

versionLabel chỉ là mô tả cách kết hợp hai giá trị. Chưa cần gọi get() trong configuration.

### 5.5. get() là điểm đọc tường minh

~~~kotlin
val versionNow = appVersion.get()
~~~

get() yêu cầu giá trị ngay tại điểm gọi. Nếu provider phụ thuộc vào task output hoặc nguồn dữ liệu được tính lười, việc gọi get() sớm có thể hiện thực hóa task hoặc làm mất cơ hội trì hoãn.

Không phải mọi get() đều sai. Trong task action, lúc task thực thi và cần giá trị để làm việc, đọc property là hợp lý. Vấn đề là đọc provider quá sớm trong giai đoạn configuration.

## 6. Property, convention và giá trị mặc định

Task type nên khai báo input và output bằng property của Gradle:

~~~kotlin
abstract class WriteVersion : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun write() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(version.get())
    }
}
~~~

Trong task action, get() được gọi khi công việc thực sự chạy. Trong configuration, ta nối provider vào property:

~~~kotlin
val writeVersion = tasks.register<WriteVersion>("writeVersion") {
    version.set(appVersion)
    outputFile.set(layout.buildDirectory.file("generated/version.txt"))
}
~~~

### 6.1. convention và set

convention đặt giá trị mặc định:

~~~kotlin
version.convention("1.0.0")
~~~

Giá trị được đặt bằng set có thể ghi đè convention:

~~~kotlin
version.set(providers.gradleProperty("appVersion"))
~~~

Quy tắc hữu ích:

- Convention cung cấp mặc định.
- Set cung cấp giá trị cấu hình cụ thể hoặc nối với nguồn khác.
- Property có thể chưa có giá trị; khi đó phải xác định nó là bắt buộc hay optional.

### 6.2. Không nhầm default với fallback ở mọi nơi

orElse tạo provider fallback khi nguồn không có giá trị. convention là default của Property. Chúng có semantics và vị trí áp dụng khác nhau; hãy chọn cách thể hiện phù hợp với API task.

### 6.3. Cố định property sau khi hoàn tất cấu hình

Gradle có các API như finalizeValueOnRead(), finalizeValue() và disallowChanges() để kiểm soát thời điểm property được chốt và ngăn thay đổi sau đó. Chỉ dùng khi lifecycle của property đã rõ; nếu chốt quá sớm, plugin khác có thể không còn cơ hội cung cấp giá trị hợp lệ.

## 7. Nối task với output của task khác

Một build khai báo các quan hệ giữa công việc thay vì tự gọi task như hàm.

~~~kotlin
val packageApp = tasks.named<Jar>("jar")

tasks.register<Copy>("stageArtifact") {
    dependsOn(packageApp)
    from(packageApp.flatMap { it.archiveFile })
    into(layout.buildDirectory.dir("staging"))
}
~~~

stageArtifact phụ thuộc vào task jar. Đầu vào của nó được lấy từ output archive của jar. Gradle biết quan hệ và có thể lập graph thực thi.

### 7.1. Truyền provider thay vì truyền giá trị đã đọc

Tránh:

~~~kotlin
val archiveFile = tasks.getByName("jar")
    .let { (it as Jar).archiveFile.get().asFile }
~~~

Đoạn này hiện thực hóa task và đọc output file ngay khi cấu hình. Dùng provider:

~~~kotlin
val archiveFile = tasks.named<Jar>("jar")
    .flatMap { it.archiveFile }
~~~

Khi task khác cần file đó, truyền provider cho property hoặc file collection của task tiêu thụ.

### 7.2. Phân biệt dependsOn và mustRunAfter

- dependsOn đưa task phụ thuộc vào graph nếu task tiêu thụ được yêu cầu.
- mustRunAfter chỉ quy định thứ tự nếu cả hai task đã có trong graph; nó không tự thêm task kia.
- shouldRunAfter là gợi ý thứ tự mềm.
- finalizedBy khai báo task finalizer chạy sau task được finalize trong các trường hợp phù hợp.

Nếu task B cần output do task A tạo, dùng dependency và nối output provider. Không dùng mustRunAfter để giả lập dependency dữ liệu.

## 8. Cấu hình dependency mà chưa resolve dependency

Khai báo dependency và resolve dependency là hai việc khác nhau.

~~~kotlin
dependencies {
    implementation("org.example:parser:2.4.0")
    testImplementation("org.example:test-support:1.8.0")
}
~~~

Đoạn này thêm dependency declaration vào configuration. Gradle có thể trì hoãn việc chọn phiên bản, tải artifact và dựng classpath cho đến khi một task hoặc một consumer cần các file đó.

### 8.1. Configuration là một tập dependency có vai trò

Một số configuration quen thuộc trong Java plugin:

| Configuration | Vai trò khái quát |
|---|---|
| implementation | Dependency cần cho compile/runtime của module nhưng không nhất thiết lộ ra API consumer |
| api | Dependency thuộc API công khai của library |
| compileOnly | Cần khi compile nhưng không được đưa vào runtime classpath |
| runtimeOnly | Chỉ cần khi chạy |
| testImplementation | Dependency cho source set test |
| runtimeClasspath | File collection dùng cho runtime |

Các configuration có thể được nối với nhau bằng inheritance và được plugin tạo ra. Hãy dùng configuration có đúng ý nghĩa thay vì resolve mọi dependency vào một classpath chung.

### 8.2. Tránh resolve trong giai đoạn configuration

Các thao tác như:

~~~kotlin
val runtimeFiles = configurations
    .getByName("runtimeClasspath")
    .files
~~~

hoặc gọi resolve(), singleFile, resolvedConfiguration có thể kích hoạt dependency resolution ngay khi build script được đánh giá. Việc này có thể truy cập repository, tải metadata hoặc artifact và khiến mọi lệnh Gradle phải chờ mạng dù task hiện tại không cần classpath.

### 8.3. Truyền configuration vào task như file collection

Với custom task có ConfigurableFileCollection:

~~~kotlin
abstract class InspectRuntime : DefaultTask() {
    @get:Classpath
    abstract val classpath: ConfigurableFileCollection

    @TaskAction
    fun inspect() {
        classpath.files.forEach { file ->
            logger.lifecycle(file.name)
        }
    }
}

val inspectRuntime = tasks.register<InspectRuntime>("inspectRuntime") {
    classpath.from(configurations.named("runtimeClasspath"))
}
~~~

Task khai báo classpath là input. Việc truy cập classpath.files nằm trong task action, nên file được yêu cầu khi task thực thi. Trong build logic thực tế, nên cân nhắc annotation @Classpath hay @CompileClasspath theo cách task sử dụng file để Gradle fingerprint đúng.

## 9. Tác dụng phụ trong giai đoạn cấu hình

Configuration phase nên tập trung tạo model và nối quan hệ. Các side effect bên ngoài làm build khó tái lập và có thể chạy cả khi task không được yêu cầu.

Các ví dụ thường gặp:

- Ghi hoặc xóa file.
- Gọi HTTP API.
- Chạy process hoặc shell command.
- Resolve dependency hoặc đọc artifact.
- Thay đổi file ngoài build directory.
- Cập nhật database hoặc dịch vụ từ xa.
- Đọc trạng thái mutable của máy để quyết định cấu hình.
- Ghi dữ liệu vào biến static hoặc singleton dùng chung giữa các build.

### 9.1. Ghi file

Không ghi file ở top-level build script hoặc trong callback chỉ để cấu hình task. Hãy khai báo output và ghi file trong @TaskAction, doLast hoặc một API thực thi tương ứng.

### 9.2. Gọi mạng

Không tải phiên bản, gọi registry hoặc truy vấn API từ top-level build script nếu có thể khai báo dependency hay input một cách rõ ràng. Nếu dữ liệu bên ngoài là đầu vào của task, hãy lấy nó trong task execution, ghi nhận như input và xử lý lỗi theo chính sách retry/timeout.

Nếu một giá trị thực sự cần thiết để hình thành build model, hãy cân nhắc ValueSource hoặc một provider phù hợp và hiểu rõ khi nào nó được đọc, cách configuration cache theo dõi nó và việc truy cập nguồn có side effect hay không. Không dùng provider như cách che một thao tác mạng không xác định.

### 9.3. Chạy process

Đoạn exec ở top-level có thể khởi chạy process ngay khi cấu hình. Nếu mục tiêu là tạo artifact hoặc kiểm tra môi trường, hãy mô hình hóa nó thành task có input/output. Khi cần chạy process trong custom task, dùng API thực thi được inject phù hợp với Gradle thay vì giữ tham chiếu Project tùy tiện trong task action.

### 9.4. Đọc environment và file

Giá trị môi trường có thể thay đổi giữa máy developer và CI. Dùng ProviderFactory:

~~~kotlin
val ciMode = providers.environmentVariable("CI")
    .map { it.equals("true", ignoreCase = true) }
    .orElse(false)

val releaseChannel = providers.gradleProperty("releaseChannel")
    .orElse("stable")
~~~

Provider giúp mô tả nguồn giá trị và trì hoãn đọc đến lúc cần. Với task, hãy gán provider vào input property để Gradle biết giá trị ảnh hưởng kết quả build.

## 10. Đặt công việc vào Task Action

Một task nên có hai phần rõ ràng:

- Configuration: khai báo property, input, output, dependency và option.
- Execution: đọc input và tạo output.

Ví dụ task sinh file phiên bản:

~~~kotlin
abstract class WriteVersion : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun writeVersion() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(version.get() + System.lineSeparator())
    }
}

val versionProvider = providers.gradleProperty("appVersion")
    .orElse("1.0.0")

tasks.register<WriteVersion>("writeVersion") {
    version.set(versionProvider)
    outputFile.set(layout.buildDirectory.file("generated/version.txt"))
}
~~~

Task type mô tả hợp đồng với Gradle:

- @Input cho giá trị ảnh hưởng kết quả.
- @InputFile hoặc @InputFiles cho file đầu vào.
- @OutputFile hoặc @OutputDirectory cho artifact tạo ra.
- @Classpath cho classpath được dùng theo semantics tương ứng.
- @Internal cho property không tham gia fingerprint input/output.

Khai báo đúng giúp Gradle biết khi nào task cần chạy lại, khi nào có thể đánh dấu up-to-date hoặc lấy kết quả từ build cache.

## 11. Lazy configuration không tự tạo incremental build

Đăng ký task lười giúp tránh hiện thực hóa task không cần thiết. Nhưng để Gradle bỏ qua task khi đầu vào không đổi, task phải khai báo input/output chính xác.

Ví dụ task có @TaskAction ghi file nhưng không khai báo @OutputFile sẽ không cung cấp đủ metadata cho Gradle để kiểm tra output như mong đợi.

### 11.1. Up-to-date checking

Gradle so sánh input và output của task với trạng thái lần chạy trước. Nếu input không đổi và output còn đúng, task có thể được bỏ qua với trạng thái UP-TO-DATE.

### 11.2. Build cache

Build cache có thể tái sử dụng output của task tương đương khi input fingerprint khớp và task được cấu hình cacheable phù hợp, thường bằng @CacheableTask cho custom task. Điều này yêu cầu task có tính tái lập: cùng input khai báo phải tạo cùng output.

### 11.3. Side effect không được khai báo làm mất tính đúng đắn

Nếu task ghi thêm file ngoài output đã khai báo, gửi request hoặc sửa trạng thái hệ thống từ xa, Gradle không thể suy ra toàn bộ tác động từ input/output metadata. Task có thể bị bỏ qua hoặc lấy cache trong khi side effect cần thiết chưa xảy ra.

Hãy để task tạo artifact xác định và tách việc publish/deploy có side effect thành task riêng với điều kiện chạy rõ ràng.

## 12. Configuration cache và build cache là hai cơ chế khác nhau

Hai loại cache này giải quyết hai chi phí khác nhau:

| Cơ chế | Tái sử dụng gì? | Mục tiêu |
|---|---|---|
| Configuration cache | Build model/task graph đã cấu hình | Tránh chạy lại build configuration |
| Build cache | Output của task dựa trên input fingerprint | Tránh thực thi lại task có thể tái sử dụng |

Configuration cache không thay thế build cache. Build cache không tự bỏ qua việc đánh giá build script.

### 12.1. Bật configuration cache

~~~shell
./gradlew test --configuration-cache
~~~

Lần đầu Gradle tạo cache entry; lần chạy sau có thể reuse nếu các input configuration còn phù hợp và build logic tuân thủ các yêu cầu của configuration cache.

### 12.2. Những mẫu code dễ làm configuration cache thất bại

- Giữ tham chiếu tới Project, Gradle hoặc Script object trong task action.
- Truy cập trạng thái mutable toàn cục không được Gradle quản lý.
- Dùng API hoặc callback không tương thích với configuration cache.
- Đọc dữ liệu bên ngoài mà không khai báo hoặc không có cơ chế theo dõi phù hợp.
- Dựa vào thứ tự callback hoặc trạng thái process giữa các lần chạy.

Task nên nhận dữ liệu qua property được khai báo và dùng service được Gradle hỗ trợ khi cần truy cập tài nguyên dùng chung.

### 12.3. Configuration cache không tự bảo đảm build script không có side effect

Nếu một script ghi file trong configuration, lần đầu nó vẫn có thể ghi file. Khi configuration cache được reuse, script có thể không chạy lại và side effect đó không được lặp. Vì vậy, side effect trong configuration vừa khó đoán vừa không tương thích với mô hình cache.

## 13. Thiết kế plugin để hỗ trợ cấu hình lười

Plugin nên đăng ký task bằng provider và cấu hình task khác qua API lười.

~~~kotlin
class DocumentationPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        val extension = project.extensions.create(
            "documentation",
            DocumentationExtension::class.java
        )

        project.tasks.register(
            "generateDocumentation",
            GenerateDocumentation::class.java
        ) { task ->
            task.sourceDirectory.set(extension.sourceDirectory)
            task.outputDirectory.set(extension.outputDirectory)
        }
    }
}
~~~

Ví dụ rút gọn này minh họa việc plugin tạo extension để người dùng cấu hình và đăng ký task lười. Task type nên khai báo property bằng abstract Gradle managed property như DirectoryProperty, còn plugin nối property của extension vào task.

### 13.1. Extension mô tả cấu hình, task thực hiện công việc

Extension thường chứa các giá trị người dùng có thể thay đổi:

- source directory.
- output directory.
- tool version.
- feature flags.
- compiler options.

Task nhận các giá trị này qua property và thực hiện hành động khi được chạy. Extension không nên tự tải file, chạy process hoặc ghi output ngay khi property được đặt.

### 13.2. Tránh afterEvaluate để nối task

Một mẫu cũ là đợi tất cả project evaluation xong rồi mới tìm task và cấu hình:

~~~kotlin
afterEvaluate {
    tasks.getByName("compileJava") {
        // Cấu hình muộn.
    }
}
~~~

Cách này thường làm mất tính lười, tạo phụ thuộc vào thứ tự cấu hình và có thể xung đột với configuration cache hoặc plugin khác.

Ưu tiên:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.release.set(17)
}
~~~

Hoặc dùng configureEach nếu cần áp dụng cho nhiều task. Khi plugin cần phản ứng với plugin khác, dùng plugin callbacks và provider API thích hợp thay vì chờ toàn bộ project kết thúc configuration.

## 14. Đọc cấu hình từ nguồn bên ngoài

Build thường cần đọc:

- Gradle properties.
- Environment variables.
- System properties.
- Version catalog.
- File cấu hình.
- Secret hoặc credential được cung cấp bởi CI.

### 14.1. Gradle property

~~~kotlin
val artifactVersion = providers.gradleProperty("artifactVersion")
    .orElse("0.1.0-SNAPSHOT")
~~~

Giá trị có thể đến từ gradle.properties, command line -PartifactVersion=... hoặc nguồn property mà Gradle hỗ trợ.

### 14.2. Environment variable

~~~kotlin
val repositoryUrl = providers.environmentVariable("MAVEN_REPOSITORY_URL")
~~~

Nếu task cần URL này, gán provider vào input property. Nếu URL chứa credential, không log giá trị và không đưa secret vào output cache key theo cách làm lộ thông tin.

### 14.3. File input

~~~kotlin
val settingsFile = layout.projectDirectory.file("release.json")

tasks.register<SomeTask>("readReleaseSettings") {
    inputFile.set(settingsFile)
}
~~~

Task type nên đánh dấu property tương ứng bằng @InputFile và khai báo path sensitivity phù hợp. Nếu file chưa tồn tại, quyết định dùng @Optional hay fail phải thuộc hợp đồng task.

### 14.4. Đọc nguồn ngoài bằng ValueSource

Gradle ValueSource có thể mô hình hóa một giá trị được lấy từ nguồn bên ngoài và kết hợp với Provider API. Đây là lựa chọn khi giá trị cần được Gradle theo dõi trong quá trình cấu hình. Cần xác định rõ input của ValueSource, thời điểm nó được yêu cầu và tính tương thích configuration cache.

Không nên dùng ValueSource để thực hiện hành động nghiệp vụ có side effect như publish artifact, tạo tài nguyên cloud hoặc cập nhật database. Những hành động đó nên là task execution riêng.

## 15. Dependency resolution và repository access

Một dependency declaration không có nghĩa artifact được tải ngay. Gradle có thể trì hoãn resolution cho đến khi task cần configuration đó.

Các việc nên tránh ở configuration:

- Đọc configuration.files.
- Gọi configuration.resolve().
- Duyệt resolvedConfiguration.
- Đọc singleFile khi không cần giá trị ngay.
- Dùng API cũ buộc resolve để lấy metadata trong build script.

### 15.1. Vì sao resolve sớm gây vấn đề?

- Lệnh không liên quan vẫn cần mạng.
- Repository lỗi làm cả build dừng trước khi task cần dependency chạy.
- Dependency graph bị tính ở thời điểm không cần thiết.
- Configuration cache khó theo dõi dữ liệu phụ thuộc môi trường.
- Build logic khó kiểm thử offline.

### 15.2. Để task nhận classpath

Khi task compile hoặc test cần dependency, dùng configuration do plugin tạo và gán vào property của task. Java plugin đã nối các configuration chuẩn với task compile/test; không cần tự resolve classpath chỉ để chuyển file cho task.

## 16. Thứ tự task và tác dụng phụ

Khai báo quan hệ task giúp Gradle xây dựng graph, nhưng không nên dựa vào thứ tự ngẫu nhiên.

### 16.1. dependsOn biểu đạt quan hệ dữ liệu

Nếu publishDocs cần file do generateDocs tạo, hãy khai báo dependsOn và truyền output provider. Điều này biểu đạt rằng task publish cần kết quả task generate.

### 16.2. mustRunAfter chỉ biểu đạt thứ tự

Nếu hai task độc lập nhưng khi cả hai được yêu cầu thì cần chạy theo thứ tự, mustRunAfter có thể biểu đạt ràng buộc thứ tự. Nó không khiến task trước tự chạy.

### 16.3. Tránh dùng thứ tự để điều phối side effect ẩn

Nếu task B chỉ hoạt động khi task A đã ghi một file không được khai báo, build graph không thể nhìn thấy quan hệ dữ liệu. Hãy khai báo output/input hoặc dependency rõ ràng để Gradle quản lý.

## 17. Cấu hình lười trong multi-project build

Trong build nhiều project, cấu hình lười giúp tránh hiện thực hóa task của module không liên quan.

~~~kotlin
subprojects {
    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
    }
}
~~~

Đây là cấu hình áp dụng cho task Test của các subproject khi chúng được hiện thực hóa. Tuy nhiên, callback subprojects vẫn là một phần của cấu hình project và không nên chứa thao tác I/O hoặc truy cập dịch vụ bên ngoài.

### 17.1. Dùng provider khi tham chiếu project khác

Với build nhiều project, nên dùng API Gradle phù hợp để tham chiếu task và output giữa project. Tránh truy cập trực tiếp task instance của project khác chỉ để đọc output. Những tham chiếu sớm có thể làm project khác bị cấu hình hoặc làm giảm khả năng cô lập project.

### 17.2. Isolated Projects

Gradle tiếp tục phát triển khả năng cô lập project để các project có thể được cấu hình độc lập và song song hơn. Build logic truy cập model mutable của project khác một cách tùy tiện có thể không tương thích với các chế độ cô lập. Provider và API plugin chính thức giúp thể hiện quan hệ rõ ràng hơn.

## 18. Kiểm tra build có thực sự lười không

Không nên chỉ nhìn build thành công. Cần quan sát task nào được hiện thực hóa và thời điểm side effect xảy ra.

### 18.1. dry-run

~~~shell
./gradlew verifyRelease --dry-run
~~~

Gradle hiển thị task graph dự kiến mà không thực thi task actions. Tuy nhiên, Gradle vẫn phải chạy hoặc reuse configuration để tạo graph. Nếu build script có side effect trong configuration, dry-run không bảo vệ khỏi side effect đó.

### 18.2. info và build scan

~~~shell
./gradlew test --info
~~~

Log chi tiết giúp xem task được thực thi, bỏ qua hay up-to-date. Build scan có thể cung cấp thêm thông tin về configuration, dependency resolution và task execution nếu môi trường cho phép sử dụng.

### 18.3. Configuration cache report

~~~shell
./gradlew test --configuration-cache
~~~

Chạy lần hai để xem Gradle có reuse configuration cache không. Khi không thể reuse, đọc report để tìm API hoặc state access gây incompatibility.

### 18.4. Đo configuration time

Với build lớn, theo dõi thời gian configuration trước và sau khi áp dụng task configuration avoidance. Đừng kết luận chỉ từ một lần chạy: cần phân biệt cold run, cache hit, daemon warm-up và dependency resolution.

## 19. Kiểm thử build logic

Build logic cũng là code và cần kiểm thử.

### 19.1. Functional test với Gradle TestKit

TestKit cho phép tạo project tạm, ghi build script và chạy Gradle để xác nhận plugin/task behavior.

Các trường hợp nên kiểm tra:

- Task không chạy khi không được yêu cầu.
- Task dependency được đưa vào graph đúng.
- Provider output được truyền sang task tiêu thụ.
- Input thay đổi làm task chạy lại.
- Input không đổi và output còn đúng thì task up-to-date.
- Configuration cache có thể reuse ở lần chạy sau.
- Dependency resolution không xảy ra khi task không cần configuration đó.

### 19.2. Kiểm tra side effect trong configuration

Có thể tạo một build fixture có task ghi marker file trong task action, sau đó chạy một lệnh chỉ cấu hình như help. Marker không nên xuất hiện nếu task không được thực thi.

Với network hoặc process, dùng fake service/process trong test và xác nhận chúng chỉ được gọi khi task execution cần.

### 19.3. Kiểm tra tính tái lập

Chạy task hai lần với cùng input, so sánh output và trạng thái task. Thay đổi từng input một để xác nhận fingerprint phản ánh đúng dữ liệu ảnh hưởng kết quả.

## 20. Các mẫu code làm mất tính lười

| Mẫu dễ gây eager behavior | Tác động | Cách thay thế |
|---|---|---|
| tasks.create(name) | Tạo task ngay | tasks.register(name) |
| tasks.getByName(name) | Hiện thực hóa task | tasks.named(name) |
| tasks.all { } | Có thể hiện thực hóa nhiều task | configureEach { } |
| withType<T>().all { } | Hiện thực hóa task cùng kiểu | withType<T>().configureEach { } |
| taskProvider.get() trong configuration | Lấy instance sớm | Giữ provider và dùng configure/flatMap |
| configuration.files ở top-level | Resolve dependency sớm | Truyền configuration vào task input |
| Ghi file ở build script | Side effect trong configuration | Task có output property |
| Gọi process ở top-level | Process chạy dù task không cần | Task execution |
| Gọi HTTP ở top-level | Mạng bị truy cập khi cấu hình | Task hoặc ValueSource có input rõ |
| afterEvaluate để tìm task | Cấu hình muộn, khó phối hợp | named, configureEach, provider |

Không phải mọi API eager đều sai trong mọi trường hợp. Vấn đề là có đang hiện thực hóa hoặc đọc dữ liệu sớm hơn mức cần thiết hay không.

## 21. Ví dụ tổng hợp: build task theo Provider API

Mục tiêu là tạo file manifest chứa phiên bản và channel. Giá trị được lấy từ Gradle properties, task chỉ chạy khi được yêu cầu và output nằm trong build directory.

~~~kotlin
abstract class GenerateManifest : DefaultTask() {
    @get:Input
    abstract val version: Property<String>

    @get:Input
    abstract val channel: Property<String>

    @get:OutputFile
    abstract val manifestFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = manifestFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            "version=" + version.get() + System.lineSeparator() +
            "channel=" + channel.get() + System.lineSeparator()
        )
    }
}

val versionProvider = providers.gradleProperty("appVersion")
    .orElse("1.0.0")

val channelProvider = providers.gradleProperty("releaseChannel")
    .orElse("stable")

tasks.register<GenerateManifest>("generateManifest") {
    version.set(versionProvider)
    channel.set(channelProvider)
    manifestFile.set(layout.buildDirectory.file("release/manifest.txt"))
}
~~~

Ở giai đoạn configuration, build chỉ đăng ký task và nối provider vào property. Task action chỉ chạy nếu generateManifest được yêu cầu trực tiếp hoặc qua dependency. Gradle biết version và channel là input, manifest là output; thay đổi input có thể khiến task chạy lại.

Nếu task publish cần manifest, hãy nối dependency và output:

~~~kotlin
val manifestTask = tasks.named<GenerateManifest>("generateManifest")

tasks.register<Copy>("stageManifest") {
    dependsOn(manifestTask)
    from(manifestTask.flatMap { it.manifestFile })
    into(layout.buildDirectory.dir("staging"))
}
~~~

Build graph thể hiện quan hệ giữa hai task. Không cần gọi manifestTask.get() hoặc đọc file manifest trong build script.

## 22. Checklist thiết kế cấu hình lười

Trước khi hoàn thiện build logic, hãy tự hỏi:

- Task đã được đăng ký bằng register chưa?
- Task khác được tham chiếu bằng named hoặc TaskProvider chưa?
- Có gọi get() hoặc getByName() trong configuration mà không thật sự cần không?
- Có dùng configureEach thay cho all khi áp dụng rule hàng loạt không?
- Provider có được nối qua map/flatMap thay vì đọc sớm không?
- Dependency configuration có bị resolve ở top-level không?
- File, process và network có bị truy cập trong configuration không?
- Task có khai báo đầy đủ input và output không?
- Task action có giữ tham chiếu Project hoặc state không được quản lý không?
- Build có chạy lại được với configuration cache không?
- Task có kết quả tái lập để dùng incremental build và build cache không?
- Các quan hệ dữ liệu có dùng dependsOn và output provider rõ ràng không?

## 23. Bài tập tự kiểm tra

### Bài 1: Eager hay lazy?

Phân loại tasks.create, tasks.register, tasks.getByName, tasks.named, tasks.all và tasks.configureEach. Giải thích API nào có thể làm task được hiện thực hóa sớm.

### Bài 2: Provider

Cho một Gradle property releaseVersion. Hãy tạo provider có fallback, chuẩn hóa khoảng trắng bằng map và gán vào Property<String> của task mà không gọi get() trong configuration.

### Bài 3: Task dependency

Task packageApp tạo archive và task copyArchive cần copy archive đó. Hãy nối TaskProvider, output provider và dependsOn để Gradle lập graph chính xác.

### Bài 4: Dependency resolution

Một build script đọc configurations.runtimeClasspath.files ở top-level. Hãy giải thích vì sao việc này có thể truy cập repository ngay cả khi người dùng chỉ chạy help; đề xuất cách chuyển classpath vào task input.

### Bài 5: Side effect

Một plugin gọi HTTP để lấy phiên bản mới nhất ngay khi apply() chạy. Hãy xác định vấn đề và đề xuất thiết kế dùng task hoặc nguồn giá trị được quản lý phù hợp.

### Bài 6: Configuration cache và build cache

Phân biệt hai cache theo loại kết quả được tái sử dụng. Nêu một ví dụ task có thể cache output nhưng build configuration vẫn phải chạy lại.

### Bài 7: Kiểm thử

Thiết kế một Gradle TestKit test chứng minh lệnh help không thực thi task generate file, trong khi lệnh task tương ứng có tạo output.

## 24. Ghi nhớ

Cấu hình lười giúp build mô tả task và quan hệ giữa chúng mà chưa phải tạo mọi task hoặc đọc mọi giá trị ngay lập tức. Hãy giữ TaskProvider và Provider cho đến khi có consumer cần instance hoặc value; dùng register, named, configureEach, map, flatMap và Gradle managed properties để nối cấu hình.

Giai đoạn configuration nên tạo model và task graph. Ghi file, chạy process, gọi mạng, resolve dependency hoặc cập nhật hệ thống thuộc công việc thực thi có input/output và điều kiện rõ ràng. Khi task khai báo đúng input/output và tránh side effect ẩn, Gradle có thể kiểm tra up-to-date, tái sử dụng build cache và configuration cache một cách đáng tin cậy hơn.
