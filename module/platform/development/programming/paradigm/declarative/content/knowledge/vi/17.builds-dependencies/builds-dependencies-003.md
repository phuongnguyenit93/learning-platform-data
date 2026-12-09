# Cấu hình build khác thực thi tác vụ ở giai đoạn nào?

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt ba giai đoạn chính của Gradle: initialization, configuration và execution.
- Giải thích vì sao build script có thể chạy trong lúc cấu hình dù task chưa được thực thi.
- Phân biệt khai báo task, cấu hình task và task action.
- Hiểu cách Gradle xây dựng task graph từ các quan hệ dependency và yêu cầu chạy.
- Dùng API đăng ký task lazy để tránh tạo và cấu hình những task không cần thiết.
- Dùng Provider và Property để truyền dữ liệu mà không buộc phải tính giá trị quá sớm.
- Phân biệt dependsOn với các quy tắc chỉ sắp xếp thứ tự task.
- Hiểu task input/output, incremental build, up-to-date check, build cache và configuration cache.
- Nhận diện side effect đặt sai giai đoạn và những nguyên nhân làm build khó tái lập.
- Quan sát, kiểm thử và tối ưu build theo đúng giai đoạn xảy ra công việc.

## 1. Câu hỏi cốt lõi: cấu hình khác thực thi như thế nào?

Một build script mô tả những việc build system có thể làm: biên dịch mã nguồn, chạy test, đóng gói artifact, tạo tài liệu hoặc phát hành sản phẩm.

Nhưng khi đọc một build script, cần phân biệt ít nhất ba loại hoạt động:

1. **Khai báo và cấu hình**: mô tả task, plugin, dependency, input, output và quan hệ giữa các task.
2. **Lập kế hoạch**: xác định task nào cần chạy và thứ tự phụ thuộc hợp lệ.
3. **Thực thi**: chạy các action thực sự làm công việc như biên dịch, sao chép file hoặc chạy test.

Trong Gradle, các hoạt động này được tổ chức thành ba giai đoạn chính:

~~~text
Initialization
     |
     v
Configuration
     |
     v
Task graph is ready
     |
     v
Execution
~~~

Một câu lệnh nằm trong build script không mặc nhiên là công việc của task. Phần thân build script thường được đánh giá trong giai đoạn configuration. Task action chỉ chạy trong execution khi task được đưa vào graph và không bị bỏ qua.

Đây là khác biệt quan trọng giữa **mô tả cách build được cấu thành** và **thực hiện công việc của build**.

## 2. Ba giai đoạn của Gradle build lifecycle

### 2.1. Initialization

Initialization xác định build nào và project nào tham gia vào lần chạy.

Gradle đọc settings script, xác định root project, các subproject và các included build theo cấu hình. Với multi-project build, giai đoạn này hình thành cấu trúc project để các giai đoạn sau xử lý.

Ví dụ settings.gradle.kts:

~~~kotlin
rootProject.name = "shop-platform"

include("catalog")
include("orders")
include("web")
~~~

Kết quả là một build có root project và ba subproject. Gradle chưa chạy compile hoặc test chỉ vì các project đã được khai báo.

Initialization cũng liên quan đến việc xác định build logic và plugin cần thiết. Chi tiết nạp plugin và included build phụ thuộc cấu trúc build, nhưng ý nghĩa chính của giai đoạn này là xác định phạm vi build.

### 2.2. Configuration

Configuration đánh giá build scripts của các project tham gia, đăng ký và cấu hình task, đọc các thiết lập cần thiết, đồng thời xây dựng task graph cho yêu cầu hiện tại.

Ví dụ build.gradle.kts:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0"

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.register("hello") {
    group = "help"
    description = "In lời chào khi task được chạy"

    doLast {
        println("Hello from task execution")
    }
}
~~~

Trong configuration:

- Plugin Java được áp dụng.
- Group và version của project được thiết lập.
- Repository và dependency được khai báo.
- Task hello được đăng ký.
- Các thuộc tính của task được cấu hình khi task được realize.

Task action bên trong doLast chưa chạy chỉ vì build script đã được đánh giá. Nó được chạy ở execution nếu task hello nằm trong task graph.

Cũng cần lưu ý rằng một số thao tác cấu hình có thể buộc Gradle resolve dependency hoặc đọc dữ liệu ngay trong configuration. Dependency declaration không đồng nghĩa mọi artifact được tải ngay lập tức; việc resolve thường xảy ra khi một configuration được tiêu thụ, nhưng build logic có thể chủ động ép resolve sớm.

### 2.3. Execution

Execution chạy các task trong graph theo quan hệ phụ thuộc và các quy tắc lập lịch.

Ví dụ task hello được yêu cầu:

~~~text
gradle hello
~~~

Gradle thực hiện các bước khái quát:

1. Initialization xác định project.
2. Configuration đánh giá build logic và lập task graph.
3. Execution chạy task hello nếu task được chọn và không bị bỏ qua.

Đối với task có action, các action được chạy theo thứ tự mà task đã đăng ký. Task khác trong graph được điều phối theo dependency và scheduling policy.

Không phải mọi task đã khai báo trong build đều chạy. Chỉ những task được yêu cầu trực tiếp hoặc được đưa vào graph qua dependency, finalizer và các quan hệ phù hợp mới được xét để thực thi.

## 3. Build script chạy trong configuration, task action chạy trong execution

Ví dụ:

~~~kotlin
println("Evaluating build script")

tasks.register("report") {
    println("Configuring report task")

    doFirst {
        println("First execution action")
    }

    doLast {
        println("Generating report")
    }
}
~~~

Có thể phân loại:

| Dòng hoặc khối | Giai đoạn | Ý nghĩa |
|---|---|---|
| println ở cấp build script | Configuration | Chạy khi build script được đánh giá |
| tasks.register | Configuration | Đăng ký task provider |
| Khối cấu hình task | Khi task được realize trong quá trình cấu hình | Thiết lập thuộc tính và action |
| doFirst | Execution | Action chạy trước các action khác của task |
| doLast | Execution | Action chạy sau các action đã đăng ký trước đó |

Một chi tiết quan trọng: tasks.register dùng cơ chế lazy. Task được đăng ký mà chưa nhất thiết được tạo và cấu hình ngay. Khối cấu hình gắn với TaskProvider được áp dụng khi task được realize. Với task cần thực thi, Gradle thường realize task trong quá trình chuẩn bị graph, trước khi chạy action.

Vì vậy, không nên kết luận mọi dòng bên trong khối register chạy ngay tại thời điểm gọi register. Cần phân biệt việc đăng ký provider với thời điểm task được realize.

### 3.1. Kiểm chứng bằng cách chạy task khác

Giả sử build có hai task:

~~~kotlin
tasks.register("alpha") {
    println("Configure alpha")
    doLast {
        println("Execute alpha")
    }
}

tasks.register("beta") {
    println("Configure beta")
    doLast {
        println("Execute beta")
    }
}
~~~

Khi chỉ chạy alpha, Gradle có thể không cần realize beta. Vì vậy, thông báo cấu hình beta có thể không xuất hiện với cấu hình lazy phù hợp.

Điều này giúp build lớn không phải tạo và cấu hình toàn bộ task chỉ để chạy một mục tiêu nhỏ.

## 4. Task graph: build system lập kế hoạch trước khi chạy

Task graph là đồ thị có hướng biểu diễn những task cần thực hiện và quan hệ giữa chúng trong lần build hiện tại.

Ví dụ:

~~~text
compileJava
       \
        +--> classes --> jar --> assemble
       /
processResources
~~~

Đồ thị thực tế có thể có nhiều nhánh:

~~~text
compileJava --------\
                     +--> classes --> jar --> assemble
processResources ---/

classes ------------------\
compileTestJava -----------+--> testClasses --> test --> check
processTestResources -----/
~~~

Task graph được xây dựng dựa trên yêu cầu chạy và quan hệ giữa các task. Nó không phải bản sao thứ tự dòng trong build script.

### 4.1. Task dependency

Một task có thể khai báo phụ thuộc vào task khác:

~~~kotlin
tasks.register("preparePackage") {
    dependsOn("compileJava")
}
~~~

Nếu chạy preparePackage, Gradle đưa compileJava vào graph và bảo đảm dependency được thực hiện trước task phụ thuộc theo quy tắc task dependency.

Trong thực tế, nên ưu tiên dùng các task provider hoặc output provider khi có thể, để quan hệ được thể hiện bằng dữ liệu và vẫn giữ tính lazy.

### 4.2. dependsOn khác với thứ tự khai báo

Đặt task A trước task B trong file không tự tạo dependency A trước B.

~~~kotlin
tasks.register("first")
tasks.register("second")
~~~

Hai dòng này chỉ đăng ký task. Nếu không có dependency hoặc ordering rule, không có hợp đồng rằng first phải chạy trước second.

Nếu second cần output của first, hãy biểu diễn dependency và dữ liệu output tương ứng.

### 4.3. Ordering rule không tự đưa task vào graph

Gradle có các cơ chế sắp xếp như:

- mustRunAfter: nếu cả hai task đã có trong graph, yêu cầu task hiện tại chạy sau task được chỉ định.
- shouldRunAfter: đề xuất thứ tự, nhưng Gradle có thể bỏ qua nếu cần để tránh chu trình hoặc để lập lịch.
- finalizedBy: chỉ định task finalizer cần chạy sau task được hoàn tất theo ngữ nghĩa của Gradle.

Các ordering rule không giống dependsOn. Chẳng hạn, mustRunAfter không có nghĩa task được nhắc tới sẽ tự động được thêm vào graph.

Dùng dependsOn khi một task thực sự cần task khác được thực hiện. Dùng ordering rule khi cả hai đã được chọn nhưng cần một thứ tự tương đối.

### 4.4. Finalizer task

Một task có thể khai báo task dọn dẹp hoặc thu thập kết quả sau khi nó chạy:

~~~kotlin
val cleanup = tasks.register("cleanupTemp") {
    doLast {
        println("Remove temporary resources")
    }
}

tasks.register("integrationTest") {
    finalizedBy(cleanup)
    doLast {
        println("Run integration tests")
    }
}
~~~

Finalizer thường hữu ích cho việc dọn tài nguyên tạm, thu thập báo cáo hoặc giải phóng môi trường test. Cần bảo đảm cleanup an toàn khi task chính thất bại hoặc bị hủy theo chính sách thực thi.

## 5. Khai báo task eager và lazy

Gradle cung cấp API đăng ký task theo hai cách khái quát.

### 5.1. Eager task creation

~~~kotlin
tasks.create("generateDocs") {
    group = "documentation"
}
~~~

Cách tạo eager làm task được tạo ngay khi đoạn build logic được thực thi. Nếu build có nhiều plugin và task, việc tạo tất cả task sớm có thể làm configuration chậm.

Một số API eager như getByName hoặc all cũng có thể khiến task được realize sớm.

### 5.2. Lazy task registration

~~~kotlin
tasks.register("generateDocs") {
    group = "documentation"
}
~~~

register trả về TaskProvider. Task có thể chưa được tạo cho đến khi cần.

Lợi ích:

- Task không được chọn có thể không cần realize.
- Plugin có thể đăng ký task mà không ép project tạo mọi task.
- Gradle có thêm cơ hội tối ưu configuration.
- Build lớn có thể giảm thời gian cấu hình và bộ nhớ.

### 5.3. Tìm task theo cách lazy

Dùng named để nhận provider:

~~~kotlin
val compileTask = tasks.named("compileJava")
~~~

Dùng configureEach để cấu hình các task cùng loại khi chúng được realize:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

Tránh gọi get hoặc getByName khi không cần lấy instance ngay, vì việc đó có thể làm task được realize sớm.

### 5.4. Task avoidance

Task avoidance là nguyên tắc tránh tạo hoặc cấu hình task không cần thiết.

Ví dụ plugin nên đăng ký task bằng register thay vì tạo eager tất cả task. Khi một task khác cần output, nên nối provider thay vì gọi get để lấy giá trị ngay trong configuration.

Task avoidance không có nghĩa bỏ qua cấu hình cần thiết của task được chạy. Nó chỉ trì hoãn việc tạo và cấu hình cho tới khi có lý do thực sự cần.

## 6. Provider và Property: giữ dữ liệu ở dạng lazy

Gradle cung cấp Provider API để mô tả giá trị có thể được tính hoặc lấy từ nguồn khác ở thời điểm phù hợp.

Một Provider biểu diễn giá trị có thể chưa được xác định ngay. Property là một dạng provider có thể được cấu hình và có thể nhận giá trị từ nguồn khác.

Ví dụ:

~~~kotlin
val appVersion = providers.gradleProperty("appVersion")
    .orElse("dev")

tasks.register("printVersion") {
    inputs.property("appVersion", appVersion)

    doLast {
        println("Version: " + appVersion.get())
    }
}
~~~

Giá trị được khai báo dưới dạng provider. Task action đọc giá trị khi thực thi. Không cần resolve nó ngay khi build script được đánh giá.

### 6.1. Tránh gọi get quá sớm

~~~kotlin
val versionValue = providers.gradleProperty("appVersion").get()
~~~

Nếu gọi get trong configuration, Gradle cần resolve giá trị ngay tại thời điểm đó. Điều này có thể làm mất tính lazy, buộc phải đọc nguồn cấu hình sớm và ảnh hưởng đến khả năng configuration cache.

Không phải mọi lời gọi get đều sai. Hãy gọi khi thực sự cần giá trị, thường là trong task action hoặc tại điểm API yêu cầu giá trị đã resolve.

### 6.2. Nối output task này vào input task khác

Giả sử GenerateManifest tạo file và PublishManifest cần file đó.

~~~kotlin
abstract class GenerateManifest : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("manifest-version=1")
    }
}

abstract class PublishManifest : DefaultTask() {
    @get:InputFile
    abstract val manifestFile: RegularFileProperty

    @TaskAction
    fun publish() {
        val file = manifestFile.get().asFile
        println("Publishing " + file.name)
    }
}

val generateManifest = tasks.register<GenerateManifest>("generateManifest") {
    outputFile.set(layout.buildDirectory.file("generated/manifest.txt"))
}

tasks.register<PublishManifest>("publishManifest") {
    manifestFile.set(generateManifest.flatMap { it.outputFile })
}
~~~

Output provider từ task tạo manifest được nối vào input property của task publish. Gradle có thể suy ra producer dependency từ output provider được truyền sang input, đồng thời biết file nào là input và output của từng task.

Cách này rõ hơn việc tự ghép đường dẫn và gọi task khác bằng logic thủ công.

## 7. Task action là nơi thực hiện công việc

Một task có thể có một hoặc nhiều action. Các action được chạy trong execution khi task thực sự được thực thi.

~~~kotlin
tasks.register("packageInfo") {
    doFirst {
        println("Prepare package")
    }

    doLast {
        println("Write package metadata")
    }
}
~~~

Task action có thể:

- Đọc input đã khai báo.
- Biến đổi dữ liệu.
- Ghi output đã khai báo.
- Gọi compiler hoặc tool bên ngoài.
- Tạo báo cáo.
- Thực hiện một thao tác triển khai nếu task có trách nhiệm đó.

Nên giữ phần cấu hình task ở mức khai báo và chuyển công việc thực tế vào task action hoặc service phù hợp.

### 7.1. Không làm công việc nặng trong configuration

Ví dụ không tốt:

~~~kotlin
val sourceText = file("src/main/resources/data.json").readText()
val remoteVersion = URL("https://example.invalid/version").readText()

tasks.register("generate") {
    doLast {
        println(sourceText)
        println(remoteVersion)
    }
}
~~~

Các thao tác đọc file và mạng ở cấp build script chạy trong configuration. Điều đó có thể làm mỗi lần build đều phải thực hiện I/O, kể cả khi task generate không được yêu cầu.

Cách tổ chức tốt hơn là đưa các file và tham số thành input của task, rồi đọc trong task action. Nếu cần dữ liệu từ dịch vụ ngoài, hãy xử lý trong task hoặc plugin/service chuyên biệt với timeout, retry và cache policy rõ ràng.

### 7.2. Configuration không phải nơi đặt side effect tùy tiện

Tránh:

- Gọi API bên ngoài khi chỉ đang cấu hình project.
- Tạo tài nguyên cloud trong lúc đánh giá build script.
- Ghi file kết quả ở thư mục nguồn.
- Thay đổi database hoặc gửi thông báo.
- Đọc dữ liệu không ổn định mà không khai báo input.
- Thực hiện công việc phụ thuộc vào task được chọn.

Configuration nên xác định mô hình build. Execution mới thực hiện các công việc được graph yêu cầu.

## 8. Inputs và outputs làm cho task có thể được đánh giá

Gradle cần biết task đọc gì và tạo ra gì để quyết định task có cần chạy lại, có thể bỏ qua hay có thể lấy kết quả từ cache.

Với custom task, có thể khai báo:

- Input property bằng @Input.
- Input file bằng @InputFile hoặc @InputFiles.
- Output file bằng @OutputFile.
- Output directory bằng @OutputDirectory.
- Input directory bằng @InputDirectory.
- Các annotation khác tùy loại dữ liệu và semantics.

Ví dụ:

~~~kotlin
@CacheableTask
abstract class RenderTemplate : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val templateFile: RegularFileProperty

    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun render() {
        val template = templateFile.get().asFile.readText()
        val result = template.replace("{{title}}", title.get())

        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(result)
    }
}
~~~

Các thuộc tính input/output giúp Gradle hiểu dữ liệu mà task phụ thuộc và kết quả task tạo ra.

### 8.1. Vì sao cần khai báo đầy đủ?

Nếu task đọc một file nhưng không khai báo file đó là input, Gradle có thể không phát hiện nội dung đã thay đổi.

Nếu task ghi file nhưng không khai báo output, Gradle không thể quản lý output đó theo cách mong đợi cho incremental build hoặc build cache.

Một task khai báo input/output không đầy đủ có thể bị đánh dấu UP-TO-DATE sai hoặc trả về output cache không còn phù hợp.

### 8.2. Task phải xác định được từ input

Để task có thể cache an toàn, kết quả nên được xác định bởi:

- Implementation của task.
- Các input đã khai báo.
- Toolchain hoặc tool dependency đã được quản lý.
- Các tham số môi trường được mô tả rõ nếu chúng ảnh hưởng kết quả.

Nếu task đọc biến môi trường, thời gian hiện tại, file ngoài project hoặc dữ liệu mạng mà không khai báo tương ứng, kết quả có thể thay đổi dù Gradle nghĩ input không đổi.

## 9. Incremental build và trạng thái task

Gradle có thể tránh thực thi lại task khi input và output không thay đổi theo mô hình task.

Một số trạng thái thường gặp:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| EXECUTED | Task action đã chạy |
| UP-TO-DATE | Input/output không thay đổi theo kiểm tra của Gradle nên không cần chạy lại |
| FROM-CACHE | Output được lấy từ build cache |
| NO-SOURCE | Không có source input phù hợp để xử lý |
| SKIPPED | Task bị bỏ qua theo điều kiện hoặc cấu hình |
| FAILED | Task thực thi và thất bại |

Tên trạng thái hiển thị có thể phụ thuộc phiên bản và cách báo cáo. Ý nghĩa quan trọng là task không phải lúc nào cũng chạy action trong mọi build.

### 9.1. Up-to-date check

Gradle so sánh snapshot input và output đã biết với trạng thái hiện tại. Nếu task có input/output được khai báo và không có thay đổi cần xử lý, task có thể được đánh dấu UP-TO-DATE.

Điều này khác với việc task không nằm trong graph. Task không được yêu cầu thì không cần tham gia thực thi; task UP-TO-DATE có trong graph nhưng không cần chạy action.

### 9.2. Incremental task

Một task có thể hỗ trợ incremental input để chỉ xử lý phần thay đổi. Điều này cần task API và logic phù hợp, không tự động xảy ra chỉ vì có @InputFiles.

Với task xử lý tập file lớn, có thể dùng incremental input API để biết file mới, thay đổi hoặc bị xóa. Tuy nhiên, task phải xử lý đúng các trường hợp xóa và thay đổi quan hệ giữa file.

## 10. Build cache và configuration cache là hai thứ khác nhau

Hai cơ chế cache thường bị nhầm lẫn.

### 10.1. Build cache

Build cache lưu output của task cacheable dựa trên key được tính từ implementation và input liên quan.

Khi một task có input tương đương với lần chạy trước và output có thể tái sử dụng, Gradle có thể lấy output từ local hoặc remote build cache.

~~~text
Task implementation + declared inputs
                |
                v
            Cache key
                |
        +-------+-------+
        |               |
        v               v
   Cache hit         Cache miss
        |               |
        v               v
 Restore outputs    Execute task
                        |
                        v
                    Store outputs
~~~

Không phải mọi task đều tự động cache. Task cần có contract phù hợp và thường được đánh dấu @CacheableTask nếu implementation có thể tái sử dụng output an toàn.

### 10.2. Configuration cache

Configuration cache lưu kết quả cấu hình build để những lần chạy sau có thể tái sử dụng mô hình cấu hình và tránh đánh giá lại build scripts khi các điều kiện liên quan không thay đổi.

Có thể thử bật bằng:

~~~text
gradle build --configuration-cache
~~~

Configuration cache nhắm vào chi phí configuration. Nó không phải kho lưu output biên dịch hoặc test của task.

Task và plugin cần tuân thủ các yêu cầu tương thích configuration cache. Ví dụ, không nên giữ hoặc truy cập tùy tiện Gradle Project model từ task action; hãy chuyển dữ liệu cần thiết thành task property hoặc dùng service API được hỗ trợ.

### 10.3. So sánh hai loại cache

| Tiêu chí | Build cache | Configuration cache |
|---|---|---|
| Tái sử dụng | Output task | Kết quả cấu hình và task graph |
| Giảm chi phí | Thực thi task | Đánh giá build scripts và cấu hình |
| Điều kiện quan trọng | Input/output và task implementation xác định | Build logic và plugin tương thích |
| Khi thay đổi input task | Có thể cache miss | Có thể vẫn tái sử dụng configuration nếu thay đổi không ảnh hưởng cấu hình |
| Khi thay đổi build logic | Có thể ảnh hưởng task cache key | Thường làm configuration cache entry không còn phù hợp |

Một build có thể hưởng lợi từ cả hai cơ chế, nhưng chúng giải quyết hai loại chi phí khác nhau.

## 11. Configuration cache thay đổi cách viết build logic

Khi bật configuration cache, Gradle cần lưu và khôi phục trạng thái cấu hình. Vì vậy, build logic phải mô tả rõ dữ liệu cần thiết và tránh các tương tác không được hỗ trợ với Gradle model.

Một số thực hành tốt:

- Đăng ký task bằng API lazy.
- Dùng Property và Provider cho giá trị cấu hình.
- Đưa input/output vào task property.
- Không truy cập Project hoặc các model object không được hỗ trợ từ task action.
- Tránh giữ mutable global state giữa các project.
- Dùng Gradle services được hỗ trợ thay cho truy cập ngẫu nhiên.
- Kiểm tra cảnh báo configuration cache trong build.

Ví dụ, thay vì task action đọc project directory qua closure giữ Project:

~~~kotlin
tasks.register("showBuildDir") {
    doLast {
        println(layout.buildDirectory.get().asFile)
    }
}
~~~

hãy đưa giá trị cần dùng thành property của task khi thiết kế custom task. Khi đó task action phụ thuộc vào dữ liệu tường minh và dễ được Gradle quản lý hơn.

Cú pháp ví dụ đơn giản không bao quát mọi quy tắc tương thích. Với plugin thực tế, cần dùng API được Gradle hỗ trợ cho phiên bản mục tiêu và xử lý diagnostic mà configuration cache đưa ra.

## 12. Dependency declaration và dependency resolution

Khai báo dependency cũng có sự khác biệt giữa mô tả và lấy artifact thực tế.

Ví dụ:

~~~kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Đoạn này thêm dependency vào các configuration. Nó chưa nhất thiết tải tất cả artifact ngay tại dòng khai báo.

Khi task cần compile classpath hoặc test runtime classpath, Gradle resolve configuration tương ứng. Việc resolve có thể xảy ra trong lúc cấu hình nếu build logic yêu cầu giá trị ngay, hoặc muộn hơn khi task cần sử dụng configuration.

### 12.1. Configuration là gì?

Trong Gradle dependency management, configuration là một tập dependency có mục đích và thuộc tính cụ thể.

Ví dụ:

- implementation: dependency cần cho compile/runtime của module theo semantics Java plugin.
- compileOnly: dependency cần khi biên dịch nhưng không đóng gói vào runtime classpath theo cách thông thường.
- runtimeOnly: dependency chỉ cần lúc chạy.
- testImplementation: dependency cho compile/test code.
- annotationProcessor: dependency dành cho annotation processor.

Các configuration có thể có vai trò declarable, resolvable hoặc consumable tùy cách sử dụng. Không nên coi mọi configuration là một danh sách dependency có thể resolve tùy ý.

### 12.2. Dependency graph

Gradle resolve dependency thành đồ thị các module và phiên bản:

~~~text
application
    |
    +--> library-a:2.1
    |       |
    |       +--> common:1.4
    |
    +--> library-b:3.0
            |
            +--> common:2.0
~~~

Nếu hai nhánh yêu cầu các phiên bản khác nhau, Gradle áp dụng conflict resolution và các quy tắc constraint, platform hoặc resolution strategy để chọn phiên bản phù hợp theo mô hình đã cấu hình.

Dependency graph là graph artifact/module. Task graph là graph các công việc build. Hai đồ thị có liên hệ nhưng không đồng nhất.

### 12.3. Không resolve dependency tùy tiện trong configuration

Các thao tác buộc resolve sớm có thể làm configuration chậm và giảm hiệu quả configuration cache.

Nên để task khai báo configuration hoặc file collection cần dùng, sau đó Gradle resolve tại thời điểm phù hợp. Tránh đọc toàn bộ dependency file collection ở cấp build script chỉ để in hoặc kiểm tra một giá trị.

## 13. Maven và Gradle: hai cách tổ chức lifecycle khác nhau

Maven thường được mô tả qua các build lifecycle và phase. Ví dụ default lifecycle có các phase như:

Sơ đồ dưới đây chỉ liệt kê một số phase tiêu biểu và lược bỏ các phase trung gian.

~~~text
validate
   |
   v
compile
   |
   v
test
   |
   v
package
   |
   v
verify
   |
   v
install
   |
   v
deploy
~~~

Khi gọi một phase như package, Maven thực hiện các phase trước đó trong cùng lifecycle và chạy các plugin goal được bind vào các phase tương ứng.

Gradle có mô hình initialization, configuration và execution, trong đó task graph được xây dựng từ task được yêu cầu và dependency/ordering rules.

| Khía cạnh | Maven | Gradle |
|---|---|---|
| Đơn vị công việc | Plugin goal gắn với lifecycle phase | Task có action và dependency |
| Mô hình lập kế hoạch | Lifecycle phase và goal binding | Task graph |
| Cấu hình | POM, plugin configuration, profiles | Build scripts, plugins, properties, providers |
| Thứ tự | Theo lifecycle và cấu hình goal | Theo dependency graph và ordering rules |
| Tối ưu lazy task | Không cùng mô hình task avoidance của Gradle | register, TaskProvider, configureEach |
| Cache | Có cơ chế riêng theo plugin/build ecosystem | Build cache và configuration cache |

Không nên áp dụng tên phase Maven để mô tả trực tiếp giai đoạn configuration/execution của Gradle. Cả hai đều là build system khai báo ở mức nào đó, nhưng cách lập kế hoạch và thực thi khác nhau.

## 14. Những thao tác nên nằm ở từng giai đoạn

| Công việc | Giai đoạn phù hợp | Lý do |
|---|---|---|
| Đặt group/version của project | Configuration | Thuộc mô hình build |
| Khai báo plugin và repository | Initialization/configuration tùy loại | Xác định build logic và dependency source |
| Đăng ký task | Configuration | Tạo mô tả công việc |
| Cấu hình input/output của task | Configuration khi task được realize | Mô tả contract của task |
| Xây dựng task graph | Cuối configuration | Lập kế hoạch dependency |
| Đọc source để biên dịch | Execution | Là công việc của compile task |
| Chạy test | Execution | Là task action |
| Ghi JAR | Execution | Tạo output của task |
| Đọc file input trong task action | Execution | Dùng dữ liệu thực thi |
| Gọi API deploy | Execution của deploy task | Side effect gắn với công việc được yêu cầu |
| Lấy giá trị provider | Tại nơi thực sự cần giá trị | Tránh resolve sớm không cần thiết |

Có những hoạt động như plugin resolution hoặc dependency resolution có thể xuất hiện sớm hơn dự kiến tùy cách build logic sử dụng chúng. Điều quan trọng là không gán mọi I/O hoặc network activity vào execution một cách máy móc.

## 15. Những lỗi thường gặp khi nhầm configuration và execution

### 15.1. Task không được yêu cầu nhưng vẫn làm việc

Nếu đọc file, gọi mạng hoặc ghi output ở cấp build script, thao tác có thể xảy ra ngay cả khi task liên quan không nằm trong graph.

Cách sửa: chuyển công việc vào task action và khai báo input/output.

### 15.2. Task được cấu hình quá sớm

Dùng create, getByName hoặc API eager ở plugin có thể làm nhiều task được realize dù không cần chạy.

Cách sửa: dùng register, named và configureEach khi phù hợp.

### 15.3. Dependency không được thể hiện trong graph

Nếu task B cần output của task A nhưng build logic chỉ giả định A đã chạy trước, Gradle có thể lập lịch sai hoặc không đưa A vào graph.

Cách sửa: nối output provider vào input property hoặc khai báo dependency rõ ràng.

### 15.4. Dùng ordering rule thay cho dependency

mustRunAfter không tự thêm task vào graph. Nếu B bắt buộc cần A, dùng dependsOn hoặc liên kết producer/consumer phù hợp.

### 15.5. Build không up-to-date dù input không đổi

Nguyên nhân có thể là output không khai báo, task luôn ghi file mới, hoặc task có input ẩn không được mô tả đúng.

Cách sửa: khai báo input/output đầy đủ và làm task xác định theo input.

### 15.6. Cache trả kết quả không phù hợp

Nếu task đọc biến môi trường hoặc file ngoài mà không khai báo, Gradle có thể không biết kết quả phụ thuộc vào dữ liệu đó.

Cách sửa: đưa mọi yếu tố ảnh hưởng kết quả vào input hoặc tắt caching cho task có side effect không thể tái sử dụng an toàn.

### 15.7. Configuration cache không được lưu

Plugin hoặc build script có thể giữ reference tới Gradle model, truy cập file hoặc trạng thái theo cách không tương thích.

Cách sửa: đọc diagnostic, dùng provider/property và API được hỗ trợ, tách dữ liệu cấu hình khỏi task action.

## 16. Quan sát và chẩn đoán theo giai đoạn

Khi build chậm hoặc hành vi không như mong đợi, hãy xác định giai đoạn nào tiêu tốn thời gian.

Một số công cụ hữu ích:

~~~text
gradle help --profile
gradle build --info
gradle build --scan
gradle build --dry-run
gradle build --configuration-cache
~~~

Ý nghĩa khái quát:

- help có thể dùng để quan sát chi phí configuration mà không yêu cầu task build nặng.
- --profile tạo báo cáo thời gian build theo khả năng của phiên bản Gradle.
- --info tăng mức log để quan sát task và dependency resolution.
- --scan tạo build scan nếu môi trường và chính sách cho phép.
- --dry-run hiển thị task dự kiến mà không thực thi task action như một lần build thông thường.
- --configuration-cache kiểm tra hoặc sử dụng configuration cache.

Build scan có thể chứa thông tin về môi trường, project và dependency. Chỉ publish hoặc chia sẻ theo chính sách bảo mật của tổ chức.

### 16.1. Phân biệt ba loại thời gian

- **Initialization time**: thời gian xác định build và project.
- **Configuration time**: thời gian đánh giá build logic, đăng ký/realize task và lập graph.
- **Execution time**: thời gian task action chạy, bao gồm compile, test, package hoặc deploy.

Nếu task không chạy mà build vẫn chậm, hãy xem configuration. Nếu task chạy lại dù input không đổi, hãy xem input/output và cache. Nếu task chờ dependency hoặc provider, hãy xem graph và dependency resolution.

### 16.2. Dry run không kiểm chứng toàn bộ hành vi

Dry run hữu ích để xem task graph và thứ tự dự kiến. Nó không chứng minh task action sẽ thành công, output đúng hoặc side effect an toàn.

Cần kết hợp với test, build thật trên môi trường phù hợp và quan sát task outcome.

## 17. Tính tái lập và an toàn của build

Build khai báo chỉ có thể cho kết quả đáng tin cậy khi các đầu vào được kiểm soát.

Một build có thể phụ thuộc vào:

- Phiên bản Gradle Wrapper.
- Phiên bản JDK và toolchain.
- Phiên bản plugin.
- Dependency module và artifact.
- Repository được phép truy cập.
- Build property và environment variable.
- Nội dung file đầu vào.
- Hệ điều hành hoặc kiến trúc nếu task có phụ thuộc nền tảng.

### 17.1. Khóa toolchain và dependency

Nên:

- Commit Gradle Wrapper và dùng wrapper để chạy build.
- Khai báo Java toolchain phù hợp.
- Khóa phiên bản plugin và dependency quan trọng.
- Dùng dependency locking khi cần cố định phiên bản đã resolve.
- Dùng dependency verification để xác minh checksum hoặc signature theo chính sách.
- Hạn chế dynamic version như 1.+ trong build cần tái lập.
- Quản lý repository rõ ràng.

Dependency locking và dependency verification giải quyết các vấn đề khác nhau: locking ghi nhận phiên bản được chọn; verification kiểm tra tính toàn vẹn hoặc tính xác thực của artifact theo metadata được cấu hình.

### 17.2. Task action nên có thể lặp an toàn

Một task có thể được chạy lại do input thay đổi, cache miss, retry hoặc người dùng yêu cầu rerun.

Task nên:

- Ghi output vào thư mục build do task sở hữu.
- Không sửa file nguồn ngoài hợp đồng.
- Xử lý file output cũ rõ ràng.
- Không phụ thuộc thứ tự chạy ngẫu nhiên.
- Không tạo side effect trùng khi retry.
- Không dùng timestamp hoặc random value nếu không khai báo và không cần thiết.

Với task deploy hoặc publish, cần xem đây là thao tác có side effect bên ngoài và thiết kế idempotency, kiểm soát quyền cùng điều kiện chạy.

## 18. Kiểm thử build logic

Kiểm thử build logic nên xác minh cả cấu hình và hành vi task.

### 18.1. Kiểm thử task graph

Tạo fixture nhỏ với hai task có dependency. Xác minh khi yêu cầu task consumer thì producer có mặt trong graph và được thực hiện trước.

Đồng thời xác minh task độc lập không bị đưa vào graph ngoài ý muốn.

### 18.2. Kiểm thử task input/output

Thay đổi input và kiểm tra:

- Lần đầu task chạy.
- Lần hai input không đổi có thể UP-TO-DATE.
- Input đổi thì task chạy lại.
- Output bị xóa hoặc thay đổi thì Gradle xử lý đúng.
- Cache hit trả đúng output nếu task cacheable.

### 18.3. Kiểm thử configuration avoidance

Với plugin có nhiều task, chỉ yêu cầu một task và quan sát task không liên quan có bị realize hay không. Tránh side effect trong cấu hình task để phép kiểm tra này có ý nghĩa.

### 18.4. Kiểm thử configuration cache

Chạy build lần đầu với configuration cache, sau đó chạy lại cùng yêu cầu và kiểm tra Gradle có thể reuse entry hay báo vấn đề tương thích.

Thay đổi input cấu hình có liên quan và xác minh entry được invalidated khi cần.

### 18.5. TestKit

Gradle TestKit hỗ trợ kiểm thử plugin và build logic bằng cách tạo build fixture, chạy Gradle và kiểm tra output/task outcome. Đây là cách phù hợp để xác minh plugin hoạt động trong một build thực tế thay vì chỉ unit test từng hàm.

## 19. Những hiểu lầm thường gặp

**"Viết task trong build script nghĩa là task chạy ngay."** Không đúng. Đăng ký task và cấu hình task khác với chạy task action.

**"Mọi dòng trong tasks.register đều chạy ngay khi register được gọi."** Không đúng. TaskProvider hỗ trợ lazy realization; cấu hình gắn với task được áp dụng khi task được realize.

**"Task viết trước sẽ chạy trước."** Không có bảo đảm như vậy. Dependency graph và ordering rules mới xác định quan hệ thực thi.

**"mustRunAfter tự chạy task được nhắc đến."** Không đúng. Ordering rule không thay thế dependsOn.

**"Khai báo dependency là tải artifact ngay."** Không nhất thiết. Dependency declaration thêm yêu cầu vào configuration; resolution xảy ra khi configuration được tiêu thụ hoặc bị buộc resolve.

**"Configuration cache và build cache là một."** Không đúng. Một cơ chế tái sử dụng kết quả configuration; cơ chế kia tái sử dụng task output.

**"Task có @Input là tự động incremental."** Không đúng. Annotation khai báo contract; incremental processing cần logic và API phù hợp.

**"UP-TO-DATE nghĩa là task không nằm trong graph."** Không đúng. Task có thể nằm trong graph nhưng action không cần chạy vì input/output không thay đổi.

**"Task action có thể đọc mọi thứ từ Project."** Không nên. Điều đó có thể làm task khó kiểm thử và không tương thích configuration cache. Hãy truyền dữ liệu qua property và service phù hợp.

**"Build thành công trên máy cá nhân là tái lập được."** Không đủ. Cần kiểm soát wrapper, toolchain, plugin, dependency, repository và các input môi trường.

## 20. Quy trình đọc và thiết kế build script

Khi đọc hoặc viết build logic, hãy đi theo trình tự:

1. **Xác định build structure**: root project, subproject và included build.
2. **Đọc phần plugin và project configuration**: xác định metadata được thiết lập trong configuration.
3. **Tìm task registration**: phân biệt create với register và eager với lazy.
4. **Tìm task action**: xác định code nào chỉ chạy trong execution.
5. **Vẽ task graph**: lần theo dependsOn, output/input provider, finalizer và ordering rules.
6. **Kiểm tra Provider/Property**: tránh resolve giá trị quá sớm.
7. **Kiểm tra input/output**: xác định task có đủ dữ liệu để up-to-date và cache an toàn không.
8. **Phân loại side effect**: chuyển I/O và thao tác bên ngoài vào đúng task hoặc service.
9. **Quan sát từng giai đoạn**: đo initialization, configuration và execution riêng.
10. **Kiểm thử task graph và outcome**: xác minh task cần chạy, thứ tự và điều kiện bỏ qua.
11. **Kiểm tra cache**: phân biệt configuration cache với build cache.
12. **Khóa đầu vào build**: wrapper, toolchain, plugin, dependency và repository để tăng khả năng tái lập.

## Kết luận

Trong Gradle, initialization xác định build và các project tham gia; configuration đánh giá build logic, đăng ký và cấu hình task, đồng thời xây dựng task graph; execution chạy action của những task được chọn. Khai báo task không có nghĩa task action được chạy ngay, và thứ tự dòng trong build script không thay thế dependency graph.

API lazy như register, named, configureEach, Provider và Property giúp trì hoãn việc tạo task và phân giải giá trị cho tới khi cần. Task graph thể hiện dependency và ordering; input/output contract giúp Gradle thực hiện up-to-date check, incremental build và build cache. Configuration cache tối ưu việc tái sử dụng kết quả cấu hình, còn build cache tái sử dụng output task.

Muốn build dễ dự đoán, hãy đặt mô tả và wiring ở configuration, đặt công việc thật trong task action, khai báo đầy đủ input/output và kiểm soát mọi nguồn dữ liệu ảnh hưởng kết quả. Khi phân biệt đúng giai đoạn, build script trở thành một mô hình khai báo có thể lập kế hoạch, tối ưu, kiểm thử và tái lập.
