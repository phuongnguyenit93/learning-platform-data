# Gradle DSL kết hợp phần khai báo với mã mệnh lệnh

Gradle build script thường trông giống một file cấu hình: ta khai báo plugin, repository, dependency, task và quan hệ giữa các task. Nhưng build script thực chất là chương trình được Gradle đánh giá để xây dựng mô hình build. Nó có thể chứa biểu thức, biến, hàm, điều kiện, vòng lặp và các đoạn mã chạy khi task thực thi. Vì vậy, Gradle DSL kết hợp cách mô tả kết quả mong muốn với khả năng viết mã mệnh lệnh khi cần.

Phần khai báo giúp người đọc mô tả build cần có gì và những quan hệ nào phải được bảo đảm. Gradle engine phân tích mô hình đó, giải quyết dependency, xây task graph và chọn thứ tự thực thi. Phần mệnh lệnh cho phép tùy biến cách tính toán hoặc thực hiện một hành động cụ thể. Chìa khóa là đặt mã ở đúng giai đoạn: cấu hình build để mô tả mô hình, task action để thực hiện công việc khi task chạy.

## 1. Gradle DSL là gì?

DSL (Domain-Specific Language) là ngôn ngữ được thiết kế cho một miền vấn đề cụ thể. Gradle cung cấp DSL để mô tả quá trình build phần mềm: plugin, dependency, source set, task, artifact và quan hệ giữa các bước.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.example:core-library:1.2.3")
    testImplementation("org.example:test-library:1.2.3")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Đoạn script mô tả:

- Dự án dùng Java plugin.
- Dependency được tìm từ Maven Central.
- Thư viện core thuộc compile/runtime classpath của main source set theo configuration implementation.
- Thư viện test chỉ thuộc test classpath theo testImplementation.
- Task test dùng JUnit Platform.

Người viết không phải tự gọi javac, tìm file JAR, tạo classpath và chạy test theo từng lệnh. Plugin và Gradle engine hiểu các khai báo rồi thiết lập task cùng quan hệ cần thiết.

Tuy vậy, đây vẫn là một build script có thể thực thi. Kotlin DSL là Kotlin được biên dịch và đánh giá trong ngữ cảnh Gradle; Groovy DSL là Groovy chạy trong ngữ cảnh Gradle. Các lời gọi như plugins, dependencies và tasks là API/DSL mà Gradle cung cấp, không phải cú pháp khai báo thuần của YAML.

## 2. Phần khai báo và phần mệnh lệnh khác nhau thế nào?

**Phần khai báo** mô tả trạng thái hoặc quan hệ cần có:

- Plugin nào được áp dụng.
- Dependency nào thuộc configuration nào.
- Task nào cần được đăng ký.
- Task nào phụ thuộc task khác.
- Input và output của task là gì.
- Điều kiện nào quyết định một thành phần được cấu hình.

**Phần mệnh lệnh** mô tả chuỗi thao tác cụ thể:

- Đọc từng file rồi xử lý nội dung.
- Gọi một tiến trình bên ngoài.
- Ghi file theo một thuật toán riêng.
- Duyệt dữ liệu và tính kết quả.
- Thực hiện một tác vụ trong task action.

Hai cách tiếp cận thường cùng xuất hiện trong một build:

~~~kotlin
tasks.register("reportBuild") {
    group = "reporting"
    description = "In thông tin build khi task được chạy"

    doLast {
        println("Build version: " + project.version)
    }
}
~~~

Phần group và description khai báo metadata của task. doLast đăng ký một action mệnh lệnh sẽ chạy ở execution phase khi task được chọn. Dòng println không chạy chỉ vì task được đăng ký; nó chạy khi task action thực thi.

Gradle DSL không buộc mọi build phải hoàn toàn khai báo hoặc hoàn toàn mệnh lệnh. Mục tiêu là khai báo những gì engine có thể hiểu và tối ưu, chỉ dùng logic mệnh lệnh ở nơi cần một thuật toán hoặc hành động cụ thể.

## 3. Hai DSL chính: Groovy và Kotlin

Gradle cung cấp hai cách viết build script phổ biến:

| Đặc điểm | Groovy DSL | Kotlin DSL |
|---|---|---|
| File build | build.gradle | build.gradle.kts |
| Ngôn ngữ nền | Groovy | Kotlin |
| Kiểu | Linh hoạt, thiên về dynamic typing. | Static typing, tận dụng compiler và IDE. |
| Cú pháp | Có thể ngắn, nhiều quy ước closure. | Dấu ngoặc và lambda thường tường minh hơn. |
| Lỗi tên/API | Một số lỗi chỉ xuất hiện khi script được đánh giá. | Nhiều lỗi được phát hiện sớm hơn khi biên dịch script. |
| Hỗ trợ IDE | Có completion và navigation, tùy mức độ suy luận kiểu. | Thường có completion và navigation dựa trên kiểu tốt hơn. |

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:core-library:1.2.3'
    testImplementation 'org.example:test-library:1.2.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Kotlin DSL:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.example:core-library:1.2.3")
    testImplementation("org.example:test-library:1.2.3")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

Cả hai DSL đều thao tác trên Gradle model. Chọn Kotlin không biến build thành cấu hình thuần khai báo; chọn Groovy cũng không khiến build tự động mệnh lệnh hơn. Khác biệt chủ yếu nằm ở ngôn ngữ, type checking, cú pháp và trải nghiệm phát triển.

Không nên trộn cú pháp Groovy vào file Kotlin DSL hoặc ngược lại. Ví dụ dấu nháy đơn và cách gọi closure trong Groovy không phải cách viết Kotlin tương đương.

## 4. Gradle build lifecycle

Gradle xử lý một build theo ba giai đoạn khái quát:

1. **Initialization:** xác định build, đọc settings, nhận diện project và included build.
2. **Configuration:** đánh giá build script, áp dụng plugin, đăng ký/cấu hình task và tạo mô hình dependency.
3. **Execution:** chạy task action của những task thuộc task graph đã chọn.

~~~text
Initialization
  - đọc settings
  - xác định root project và subprojects
  - nhận diện included builds
          |
          v
Configuration
  - chạy build scripts
  - áp dụng plugins
  - khai báo dependency và task
  - xác định task graph
          |
          v
Execution
  - chạy task actions theo graph
  - kiểm tra up-to-date / build cache
  - tạo outputs
~~~

Một câu lệnh ở top-level của build script thường chạy trong configuration phase. Vì thế, nếu viết lệnh đọc file lớn, gọi HTTP hoặc chạy process ngay ở top-level, công việc đó có thể diễn ra mỗi lần Gradle cần cấu hình project, kể cả khi task tương ứng không được chạy.

Ngược lại, nội dung trong doLast hoặc @TaskAction thuộc execution phase. Hãy phân biệt việc đăng ký action với việc thực hiện action.

## 5. Khai báo plugin và cấu hình project

Plugin mở rộng mô hình Gradle bằng cách thêm task, configuration, extension, convention hoặc quy tắc build.

~~~kotlin
plugins {
    java
    application
}

application {
    mainClass = "com.example.Main"
}
~~~

Java plugin thêm các source set, dependency configurations và task như compileJava, processResources, classes, jar và test. Application plugin bổ sung khả năng chạy ứng dụng và đóng gói distribution. Khai báo plugin cho engine biết dự án cần những năng lực nào.

Plugin DSL ở đầu build script có quy tắc riêng và được Gradle xử lý sớm để phân giải plugin. Plugin được áp dụng có thể thay đổi model mà các khối DSL phía sau sử dụng. Trong build logic dùng lại, nên ưu tiên plugin có tên và phiên bản rõ ràng, tránh các script ngầm phụ thuộc vào thứ tự import khó theo dõi.

### Plugin DSL và apply plugin

Với dự án mới, khối plugins thường là cách ưu tiên:

~~~kotlin
plugins {
    id("org.example.quality") version "1.0"
}
~~~

Cách apply plugin qua API vẫn tồn tại:

~~~kotlin
apply(plugin = "java")
~~~

Plugin DSL hỗ trợ phân giải plugin và version theo cơ chế plugins block, trong khi apply(plugin = ...) chỉ áp dụng plugin đã có sẵn trên classpath. Hai cách không hoàn toàn thay thế nhau trong mọi tình huống; hãy theo hướng dẫn của plugin và cấu trúc build đang dùng.

## 6. Khai báo dependency khác với khai báo task dependency

Từ dependency xuất hiện trong hai ngữ cảnh khác nhau:

- **Library dependency:** thư viện mà source code hoặc runtime cần dùng.
- **Task dependency:** một task phải chạy trước hoặc cung cấp đầu vào cho task khác.

Khai báo thư viện:

~~~kotlin
dependencies {
    implementation("org.example:core-library:1.2.3")
    runtimeOnly("org.example:database-driver:2.0.0")
    testImplementation("org.example:test-library:1.2.3")
}
~~~

Khai báo quan hệ task:

~~~kotlin
val generateMetadata = tasks.register<Copy>("generateMetadata") {
    from("src/metadata")
    into(layout.buildDirectory.dir("metadata"))
}

tasks.register<Zip>("packageDistribution") {
    from(layout.buildDirectory.dir("metadata"))
    dependsOn(generateMetadata)
}
~~~

implementation không có nghĩa là task có tên implementation cần chạy trước. Nó là dependency configuration dùng để xây classpath và tham gia dependency resolution. Plugin Java dùng các configuration này để cấu hình task compile/test/runtime tương ứng.

dependsOn biểu diễn quan hệ giữa task. Khi packageDistribution được chọn, Gradle cũng đưa generateMetadata vào task graph và thực thi trước task phụ thuộc theo quan hệ đó.

### Thứ tự task không giống quan hệ phụ thuộc

Các API thường gặp:

- dependsOn: khai báo task cần thiết để task hiện tại hoàn thành; task dependency được đưa vào graph.
- mustRunAfter: nếu cả hai task đều có trong graph, task hiện tại phải chạy sau task được chỉ định; nó không tự thêm task kia vào graph.
- shouldRunAfter: gợi ý thứ tự khi có thể, nhưng có thể bị bỏ qua để giải quyết xung đột hoặc tối ưu.
- finalizedBy: đăng ký task finalizer chạy sau task được finalize theo quy tắc của Gradle.

Ví dụ:

~~~kotlin
val integrationTest = tasks.register("integrationTest")
val startTestServer = tasks.register("startTestServer")
val stopTestServer = tasks.register("stopTestServer")

integrationTest.configure {
    dependsOn(startTestServer)
    finalizedBy(stopTestServer)
}
~~~

Ở đây startTestServer là dependency thật. stopTestServer là finalizer được gắn với integrationTest. Nếu chỉ dùng mustRunAfter(stopTestServer), Gradle sẽ không tự thêm stopTestServer vào task graph.

## 7. Task là mô tả công việc và các action thực thi

Task là đơn vị công việc trong Gradle. Một task có thể khai báo:

- group và description để người dùng khám phá.
- input files, input properties và output files.
- dependency với task khác.
- action thực hiện công việc.
- điều kiện hoặc quy tắc chỉ định task có nên chạy không.

Ví dụ task đơn giản:

~~~kotlin
tasks.register("printEnvironment") {
    group = "help"
    description = "In môi trường build"

    doLast {
        println("Gradle task đang chạy")
        println("Java version: " + System.getProperty("java.version"))
    }
}
~~~

Khi chạy:

~~~bash
./gradlew printEnvironment
~~~

Gradle cấu hình project, xây task graph có printEnvironment rồi thực thi action đã đăng ký.

Một task có thể có nhiều action. doFirst và doLast thêm action vào danh sách thực thi. Tuy nhiên, với công việc có input/output rõ ràng và có khả năng tái sử dụng, nên tạo task type thay vì nhồi nhiều logic vào một closure doLast.

## 8. Configuration action và task action

Đây là ranh giới quan trọng khi kết hợp khai báo với mệnh lệnh:

~~~kotlin
tasks.register("buildReport") {
    // Configuration action: cấu hình task model
    group = "reporting"
    description = "Tạo báo cáo build"

    // Execution action: chạy khi task được thực thi
    doLast {
        println("Đang tạo báo cáo")
    }
}
~~~

Khối ngoài tasks.register là configuration action dùng để cấu hình task khi task được realize. doLast là task action được thực thi trong execution phase.

Không nên làm việc nặng trong configuration action:

~~~kotlin
// Không nên: đọc file hoặc gọi process trong lúc cấu hình build
val generated = file("input.txt").readText()

tasks.register("processInput") {
    doLast {
        println(generated)
    }
}
~~~

Nếu project có nhiều task và nhiều project con, code top-level như trên có thể chạy trong mỗi lần cấu hình, kể cả khi processInput không được chọn. Hơn nữa, dữ liệu bị đọc sớm và có thể không phản ánh đúng thời điểm task thực thi.

Hãy chuyển việc đọc và xử lý vào task action hoặc custom task type, khai báo file đó là input để Gradle theo dõi.

## 9. Lazy configuration và TaskProvider

Gradle hỗ trợ đăng ký task một cách lazy để chỉ tạo/configure task khi cần.

~~~kotlin
val verifyApi = tasks.register("verifyApi") {
    group = "verification"
    description = "Kiểm tra API contract"
    doLast {
        println("API contract verified")
    }
}
~~~

tasks.register trả về TaskProvider. Việc đăng ký không yêu cầu tạo task ngay lập tức. Gradle có thể giữ provider và chỉ realize task khi task được yêu cầu hoặc khi một API cần instance thực tế.

So sánh:

~~~kotlin
// Ưu tiên đăng ký lazy
tasks.register("generateDocs")

// Có thể realize task ngay khi gọi
tasks.create("legacyDocs")
~~~

Khi cấu hình task đã được đăng ký:

~~~kotlin
tasks.named("test") {
    // cấu hình task test nếu nó tồn tại
}
~~~

Khi muốn áp dụng cấu hình cho mọi task cùng type mà vẫn giữ lazy behavior:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

Hạn chế gọi get() trên TaskProvider trong configuration phase nếu không cần. Việc lấy object trực tiếp có thể làm task được realize sớm và giảm lợi ích của configuration avoidance.

Lazy configuration không chỉ là tối ưu hiệu năng. Nó còn giúp build script diễn đạt ý định: đăng ký task và quan hệ của nó, để Gradle quyết định khi nào cần tạo đối tượng thực.

## 10. Provider API và giá trị được tính lười

Gradle Provider API biểu diễn một giá trị có thể được cung cấp sau, có thể chưa biết ngay trong configuration phase. Provider thường được dùng cho property, directory, file hoặc giá trị được dẫn xuất từ cấu hình khác.

~~~kotlin
val generatedDirectory = layout.buildDirectory.dir("generated")

tasks.register<Copy>("copyGeneratedDocs") {
    from("src/docs")
    into(generatedDirectory)
}
~~~

generatedDirectory là Provider<Directory>. Task Copy nhận provider làm đầu vào/đích thay vì buộc script gọi get() sớm để lấy File/Directory cụ thể.

Một ví dụ khác:

~~~kotlin
val releaseLabel = providers.gradleProperty("releaseLabel")
    .orElse("development")

tasks.register("printReleaseLabel") {
    doLast {
        println("Release: " + releaseLabel.get())
    }
}
~~~

Gradle property có thể được truyền qua dòng lệnh:

~~~bash
./gradlew printReleaseLabel -PreleaseLabel=1.4.0
~~~

Provider giúp nối dữ liệu giữa các thành phần mà không cần đọc giá trị ngay trong lúc cấu hình. Hãy ưu tiên API nhận Provider/Property khi Gradle cung cấp, đặc biệt cho input/output và task configuration.

## 11. Khai báo input/output giúp Gradle hiểu task

Nếu task chỉ có doLast và không khai báo input/output, Gradle khó biết khi nào kết quả cũ còn hợp lệ. Một task type tốt khai báo rõ:

- @Input cho scalar hoặc giá trị cấu hình ảnh hưởng kết quả.
- @InputFile hoặc @InputFiles cho file đầu vào.
- @OutputFile hoặc @OutputDirectory cho artifact được tạo.
- @Internal cho property không tham gia fingerprint task.
- @TaskAction cho logic thực thi.

Ví dụ task type bằng Kotlin:

~~~kotlin
abstract class GenerateGreeting : DefaultTask() {
    @get:Input
    abstract val recipient: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("Hello, " + recipient.get() + "!")
    }
}

tasks.register<GenerateGreeting>("generateGreeting") {
    recipient.set("Gradle")
    outputFile.set(layout.buildDirectory.file("generated/greeting.txt"))
}
~~~

Task action dùng giá trị đã được resolve khi thực thi. Gradle biết file output và recipient là input, nên có thể xác định task có up-to-date hay không và có đủ điều kiện dùng build cache hay không.

Task type trong ví dụ cần import các API Gradle tương ứng nếu đặt trong plugin source; build script Kotlin DSL có thể dùng các type trong Gradle API khi chúng nằm trên script classpath.

### Vì sao khai báo input/output quan trọng?

- Up-to-date checking: nếu input và output không đổi, Gradle có thể bỏ qua task action.
- Build cache: kết quả task có thể được tái sử dụng khi fingerprint phù hợp và task được cấu hình cacheable.
- Task graph: output của task này có thể được nối với input của task khác.
- Incremental build: Gradle có thể chỉ thực hiện công việc cần thiết.
- Configuration cache: build logic cần tuân thủ quy tắc để cấu hình được lưu và tái sử dụng.

Không đánh dấu @Internal cho dữ liệu thực sự ảnh hưởng kết quả. Nếu input bị bỏ khỏi fingerprint, Gradle có thể dùng output cũ dù đầu vào logic đã thay đổi.

## 12. Khi nào dùng doLast và khi nào tạo custom task type?

doLast phù hợp với tác vụ nhỏ, đơn giản, mang tính cục bộ trong build script, ví dụ in thông báo hoặc gọi một thao tác phụ trợ rất nhỏ.

Custom task type phù hợp khi:

- Logic có thể được dùng ở nhiều project.
- Có input/output cần Gradle theo dõi.
- Cần test riêng.
- Có cấu hình phức tạp hoặc cần validation.
- Muốn dùng build cache hoặc incremental execution.
- Muốn đóng gói build logic thành plugin.

Không nên đặt một quy trình lớn trong nhiều closure doLast. Các closure thường dễ truy cập Project hoặc biến bên ngoài, làm task khó cô lập và khó tương thích với configuration cache.

Với custom task, đưa cấu hình qua Property, RegularFileProperty, DirectoryProperty và ConfigurableFileCollection. Giữ task action tập trung vào công việc thực thi, tránh truy cập Project model tùy tiện từ execution phase.

## 13. Điều kiện và logic mệnh lệnh trong build script

Gradle DSL cho phép điều kiện để quyết định cấu hình nào được thêm vào:

~~~kotlin
val includeDocs = providers.gradleProperty("includeDocs")
    .map { it.toBoolean() }
    .orElse(false)

if (includeDocs.get()) {
    tasks.register("generateDocs") {
        group = "documentation"
        doLast {
            println("Generating documentation")
        }
    }
}
~~~

Đoạn này đọc property trong configuration phase để quyết định có đăng ký task hay không. Đây là logic mệnh lệnh dùng để xây dựng model. Nó không giống task action và không chạy ở execution phase.

Với một số trường hợp, có thể đăng ký task luôn rồi dùng onlyIf để quyết định task action có chạy hay không:

~~~kotlin
val publishDocsEnabled = providers.gradleProperty("publishDocs")
    .map { it == "true" }
    .orElse(false)

tasks.register("publishDocs") {
    onlyIf("Tài liệu được bật") {
        publishDocsEnabled.get()
    }

    doLast {
        println("Publishing documentation")
    }
}
~~~

Khác biệt:

- Conditional registration có thể khiến task không tồn tại trong model nếu điều kiện false.
- onlyIf giữ task trong model/task graph nhưng bỏ qua task action khi predicate false.

Chọn cách phù hợp với ý nghĩa mong muốn. Nếu task không phải là một phần của build trong cấu hình đó, conditional registration có thể rõ hơn. Nếu task tồn tại nhưng đôi khi không cần chạy, onlyIf phù hợp hơn.

## 14. Task graph và khả năng chạy song song

Khi người dùng yêu cầu một task, Gradle tìm các dependency và tạo task graph. Những task không phụ thuộc lẫn nhau có thể chạy song song nếu build cho phép và task/plugin không tạo xung đột tài nguyên.

~~~text
compileJava --------+
                    +----> classes ----> jar
processResources ---+
~~~

Đây là ví dụ khái niệm: classes cần các đầu ra compile và resource processing; jar đóng gói đầu ra classes. Task graph không nhất thiết chạy theo thứ tự dòng khai báo trong build script. Gradle dựa vào dependency và ordering constraints.

Để task có thể chạy song song an toàn:

- Tránh hai task ghi cùng một output file/directory.
- Khai báo input/output chính xác.
- Không dùng biến global mutable làm kênh trao đổi dữ liệu giữa task.
- Dùng file hoặc provider làm hợp đồng đầu ra/đầu vào.
- Đảm bảo plugin/task không phụ thuộc thứ tự thực thi ngầm.

Task độc lập có thể được engine sắp lịch song song; không cần tự tạo thread trong build script để chạy các task.

## 15. Dependency resolution là một đồ thị khác task graph

Gradle xử lý ít nhất hai loại đồ thị thường bị nhầm:

1. **Dependency graph:** mô tả thư viện/module mà một configuration cần và các phụ thuộc bắc cầu của chúng.
2. **Task graph:** mô tả task nào cần chạy và quan hệ phụ thuộc/thứ tự giữa các task.

Ví dụ khai báo:

~~~kotlin
dependencies {
    implementation("org.example:service-client:2.1.0")
}
~~~

Gradle phân giải module service-client cùng các dependency bắc cầu để tạo classpath. Java plugin nối classpath phù hợp vào compileJava, test và runtime task theo cấu hình source set.

Trong khi đó:

~~~kotlin
tasks.named("check") {
    dependsOn("verifyApi")
}
~~~

Đây là task dependency: khi check được chạy, verifyApi cũng được đưa vào task graph.

Một dependency graph thư viện có thể ảnh hưởng đến task graph thông qua plugin và configuration, nhưng khai báo thư viện không phải cú pháp trực tiếp để tạo một task dependency tùy ý.

## 16. Quản lý version và khả năng tái lập

Một build đáng tin cậy cần cùng đầu vào tạo kết quả có thể dự đoán. Các nguồn không ổn định như version động, repository thay đổi, biến môi trường không được kiểm soát hoặc tải artifact không xác minh có thể làm kết quả khác nhau giữa máy developer và CI.

Các cơ chế nên cân nhắc:

- Gradle Wrapper để chuẩn hóa phiên bản Gradle được sử dụng.
- Plugin version rõ ràng hoặc plugin version catalog.
- Dependency version catalog để quản lý version và alias tập trung.
- Dependency locking để khóa phiên bản được resolve.
- Dependency verification để kiểm tra checksum/signature theo cấu hình.
- Repository được khai báo rõ và có chính sách nguồn đáng tin cậy.
- Không dựa vào file hoặc biến môi trường cục bộ không được tài liệu hóa.

Ví dụ version catalog có thể khai báo trong libs.versions.toml:

~~~toml
[versions]
serviceClient = "2.1.0"

[libraries]
service-client = { module = "org.example:service-client", version.ref = "serviceClient" }
~~~

Sau đó dùng trong build script:

~~~kotlin
dependencies {
    implementation(libs.service.client)
}
~~~

Catalog tập trung cách đặt tên và version, nhưng bản thân nó không khóa dependency graph đã resolved. Dependency locking và verification giải quyết các khía cạnh khác của tính tái lập và tính toàn vẹn.

## 17. Build cache, up-to-date và configuration cache

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Tối ưu phần nào? | Điều kiện khái quát |
|---|---|---|
| Up-to-date checking | Bỏ qua task nếu input/output không đổi. | Task khai báo input/output đúng và output còn hợp lệ. |
| Build cache | Tái sử dụng output task từ cache cục bộ hoặc từ xa. | Task cacheable, input fingerprint giống và output có thể tái sử dụng. |
| Configuration cache | Tái sử dụng kết quả cấu hình build giữa các lần chạy. | Build logic tuân thủ yêu cầu configuration cache và không dùng trạng thái không được hỗ trợ. |

Build cache không phải cache dependency download. Dependency cache lưu artifact/module đã tải; build cache lưu output của task có thể tái sử dụng.

Configuration cache cũng không phải task output cache. Nó lưu mô hình cấu hình cần thiết để tránh chạy lại phần configuration phase ở các lần build phù hợp.

Để hỗ trợ các cơ chế cache:

- Không đọc thời gian hiện tại hoặc biến môi trường không khai báo như input của task.
- Không để task phụ thuộc vào trạng thái ngoài mà Gradle không thể fingerprint.
- Khai báo output ổn định và không ghi file ngoài vùng được quản lý nếu không có lý do.
- Tránh dùng Project hoặc Gradle object không được hỗ trợ bên trong task action.
- Dùng Provider API và service được Gradle hỗ trợ.
- Đảm bảo task action không phụ thuộc vào thứ tự chạy ngầm.

## 18. Configuration cache và ranh giới của build logic

Configuration cache yêu cầu Gradle có thể lưu và khôi phục kết quả cấu hình. Một số pattern cũ có thể không tương thích, ví dụ giữ Project trong closure task action, truy cập model cấu hình từ execution phase hoặc đọc trạng thái mutable không được Gradle quản lý.

Ví dụ, task action không nên truy cập trực tiếp Project:

~~~kotlin
tasks.register("badTask") {
    doLast {
        // Tránh truy cập Project model tùy tiện từ task action
        println(project.name)
    }
}
~~~

Hãy chuyển thông tin cần thiết thành property của task trong configuration phase:

~~~kotlin
abstract class PrintProjectName : DefaultTask() {
    @get:Input
    abstract val projectName: Property<String>

    @TaskAction
    fun printName() {
        logger.lifecycle("Project: " + projectName.get())
    }
}

tasks.register<PrintProjectName>("printProjectName") {
    projectName.set(project.name)
}
~~~

Ví dụ này đưa dữ liệu cần dùng vào task property. Trong plugin thực tế, cần kiểm tra toàn bộ task type, service và provider có tuân thủ configuration cache hay không; chỉ chuyển một giá trị không bảo đảm toàn bộ build đã tương thích.

Có thể thử:

~~~bash
./gradlew build --configuration-cache
~~~

Gradle sẽ báo các vấn đề configuration cache có thể phát hiện. Cần xử lý diagnostic thay vì tắt cache để che lỗi build logic.

## 19. Tổ chức build logic có thể tái sử dụng

Khi nhiều project lặp lại cùng cấu hình compiler, test, lint, packaging hoặc dependency policy, không nên sao chép cùng một khối script ở nhiều nơi.

Các cách tổ chức thường gặp:

- Convention plugin: đóng gói quy ước build của tổ chức hoặc nhóm dự án.
- Precompiled script plugin: dùng một script Gradle như plugin có ID.
- Included build dành cho build logic: tách plugin nội bộ thành một build riêng, thường dùng thư mục build-logic.
- Binary plugin: viết plugin bằng Kotlin/Java/Groovy khi cần API, test và logic phức tạp hơn.

Ví dụ cấu trúc khái niệm:

~~~text
root/
  settings.gradle.kts
  build.gradle.kts
  build-logic/
    settings.gradle.kts
    build.gradle.kts
    src/main/kotlin/
      company.java-conventions.gradle.kts
  service-a/
    build.gradle.kts
  service-b/
    build.gradle.kts
~~~

Trong settings.gradle.kts của root build, included build chứa plugin có thể được thêm vào plugin resolution:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "example"
include("service-a", "service-b")
~~~

Các project con có thể áp dụng cùng convention plugin:

~~~kotlin
plugins {
    id("company.java-conventions")
}
~~~

Convention plugin giúp chuẩn hóa quy tắc mà vẫn giữ build script của từng project ngắn và có ý nghĩa. Nó cũng tạo một nơi để kiểm thử, version hóa và thay đổi build logic.

Hạn chế cấu hình chéo project kiểu allprojects/subprojects khi có thể. Những block cấu hình toàn cục có thể làm project phụ thuộc ngầm vào root build và gây khó khăn cho configuration cache hoặc việc tách project. Convention plugin với hợp đồng rõ ràng thường dễ mở rộng hơn.

## 20. Kiểm thử build logic

Build logic cũng là mã phần mềm và cần được kiểm thử. Các mức kiểm tra có thể gồm:

### Kiểm tra cấu hình

- Chạy tasks hoặc help để xác nhận script được đánh giá và task được đăng ký.
- Chạy với các property/profile khác nhau để kiểm tra conditional registration.
- Dùng --dry-run để xem task graph dự kiến mà không thực thi task action.
- Kiểm tra dependency insight khi cần hiểu vì sao một phiên bản thư viện được chọn.

### Kiểm thử task

- Tạo input tạm, chạy task và xác minh output.
- Thay đổi input để xác minh task chạy lại.
- Chạy lần hai với input không đổi để xác minh up-to-date.
- Xóa output để xác minh task tái tạo.
- Kiểm tra failure path và thông báo lỗi.

### Gradle TestKit

Gradle TestKit cho phép kiểm thử plugin hoặc build logic bằng cách tạo một Gradle build mẫu, chạy GradleRunner và kiểm tra kết quả:

~~~kotlin
val result = GradleRunner.create()
    .withProjectDir(testProjectDir.toFile())
    .withArguments("generateGreeting", "--stacktrace")
    .withPluginClasspath()
    .build()

assertThat(result.output)
    .contains("BUILD SUCCESSFUL")
~~~

TestKit hữu ích để xác minh plugin hoạt động trong một build thực tế, bao gồm plugin application, task registration, configuration và output. Test task type thuần vẫn có thể dùng unit test; không phải mọi test đều cần khởi động Gradle build.

## 21. Những lỗi thường gặp khi kết hợp DSL và mã mệnh lệnh

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Gọi HTTP hoặc đọc file lớn ở top-level | Mỗi lần configuration có thể lặp công việc. | Chuyển sang task action và khai báo input. |
| Dùng tasks.create hoặc realize task sớm | Mất lợi ích configuration avoidance. | Dùng tasks.register, named và configureEach. |
| Gọi TaskProvider.get() quá sớm | Task bị realize trong configuration phase. | Truyền provider và dùng API lazy. |
| Không khai báo task input/output | Up-to-date và cache có thể sai hoặc không hoạt động. | Dùng Property và annotation input/output. |
| Dùng doLast cho logic lớn | Khó test, tái sử dụng và quản lý dependency. | Tạo custom task type hoặc plugin. |
| Nhầm implementation với dependsOn | Classpath và task graph bị hiểu sai. | Phân biệt library dependency với task dependency. |
| Dùng mustRunAfter để kéo task vào graph | Task cần thiết có thể không chạy. | Dùng dependsOn khi thực sự cần task kia. |
| Hai task ghi cùng output | Race condition khi chạy song song. | Mỗi task sở hữu output riêng hoặc có quan hệ đồng bộ rõ. |
| Lấy giá trị môi trường không khai báo | Build khó tái lập và cache không chính xác. | Đưa giá trị thành input/property rõ ràng. |
| Cấu hình toàn cục ngầm | Project phụ thuộc lẫn nhau khó hiểu. | Dùng convention plugin và contract tường minh. |

## 22. Quy trình thiết kế một Gradle build

1. **Xác định kết quả:** build cần tạo artifact, chạy test, kiểm tra chất lượng hay publish gì?
2. **Chọn plugin:** dùng plugin chuẩn hoặc plugin nội bộ để bổ sung task và model.
3. **Khai báo dependency:** chọn configuration phù hợp như implementation, api, runtimeOnly, testImplementation; api thường được cung cấp khi áp dụng Java Library plugin.
4. **Đăng ký task:** dùng tasks.register và task type phù hợp.
5. **Khai báo quan hệ:** dùng dependsOn, input/output provider và ordering rule đúng semantics.
6. **Tách cấu hình khỏi thực thi:** giữ configuration action nhẹ; đưa công việc thật vào task action.
7. **Khai báo input/output:** giúp Gradle kiểm tra up-to-date và cache.
8. **Giữ build tái lập:** pin plugin/dependency, wrapper, locking và verification khi cần.
9. **Đóng gói logic dùng chung:** tạo convention plugin hoặc build-logic riêng.
10. **Kiểm thử:** xác minh task graph, output, cache behavior và configuration cache.

## Ghi nhớ

Gradle DSL là API khai báo được nhúng trong build script có thể thực thi. Phần khai báo mô tả plugin, dependency, task, input/output và quan hệ; Gradle engine dùng chúng để xây model, dependency graph và task graph. Phần mệnh lệnh vẫn cần thiết cho thuật toán và hành động cụ thể, nhưng phải đặt ở đúng thời điểm: configuration action để cấu hình model, task action để thực hiện công việc. Dùng lazy registration, Provider API, input/output rõ ràng và convention plugin giúp build dễ đọc, tái lập, kiểm thử và tận dụng cache.
