# Phụ thuộc dữ liệu khác yêu cầu thứ tự giữa các tác vụ

Trong một build, hai tác vụ có thể cần chạy theo một thứ tự vì nhiều lý do. Có lúc tác vụ sau cần **dữ liệu do tác vụ trước tạo ra**; có lúc chúng chỉ cần tránh chạy đồng thời vì cùng dùng một tài nguyên hoặc vì có ràng buộc vận hành. Hai trường hợp này không giống nhau.

Phụ thuộc dữ liệu (*data dependency*) mô tả quan hệ producer-consumer: tác vụ B tiêu thụ một đầu ra do tác vụ A tạo. Build engine cần biết cả đầu ra đó là gì và tác vụ nào sở hữu nó để lập kế hoạch chính xác. Ràng buộc thứ tự (*ordering constraint*) chỉ nói rằng một tác vụ phải chạy trước hoặc sau tác vụ khác khi cả hai cùng được đưa vào kế hoạch.

Phân biệt hai khái niệm giúp build chạy đúng khi thực thi song song, chỉ chạy một task đích, incremental build hoặc dùng cache. Nếu chỉ dựa vào thứ tự tình cờ, tác vụ tiêu thụ có thể chạy trước khi dữ liệu sẵn sàng hoặc dùng một file cũ mà không biết nó đã lỗi thời.

## 1. Phụ thuộc dữ liệu là quan hệ producer-consumer

Giả sử một dự án có hai tác vụ:

- `generateSchema` đọc file mô hình và tạo `build/generated/schema.json`.
- `validateSchema` đọc `schema.json` rồi kiểm tra nội dung.

Tác vụ kiểm tra cần chính file do tác vụ sinh tạo ra. Quan hệ thực tế là:

```text
model.yaml
    |
    v
generateSchema
    |
    | creates schema.json
    v
schema.json
    |
    v
validateSchema
    |
    v
validation-report.txt
```

Đây là phụ thuộc dữ liệu. Nếu gọi `validateSchema`, build engine cần biết `generateSchema` là producer của input mà `validateSchema` sử dụng. Khi đó engine có thể đưa producer vào graph và bảo đảm output sẵn sàng trước khi consumer chạy.

### 1.1. Mô hình hóa đủ ba phần

Một quan hệ producer-consumer đáng tin cậy cần xác định:

1. **Producer task:** tác vụ tạo dữ liệu.
2. **Output:** file, directory, artifact hoặc giá trị được tạo.
3. **Consumer input:** thuộc tính đầu vào nhận dữ liệu đó.

Chỉ biết tên hai task chưa đủ để mô tả dữ liệu nào được truyền. Chỉ biết đường dẫn file cũng chưa chắc giúp engine biết task nào tạo file đó.

### 1.2. Đầu ra trung gian cũng là sản phẩm

Một output không nhất thiết là sản phẩm cuối cùng như JAR. Nó có thể là:

- Source Java được sinh từ schema.
- File cấu hình được tạo từ template.
- Tập resource đã được xử lý.
- Báo cáo hoặc metadata.
- File index dùng cho bước đóng gói.
- Artifact của module được module khác sử dụng.

Nếu tác vụ sau đọc một output trung gian, output đó là một phần của hợp đồng giữa hai tác vụ và cần được khai báo rõ.

## 2. Phụ thuộc dữ liệu khác với ràng buộc thứ tự

Hãy so sánh hai trường hợp.

**Trường hợp A — phụ thuộc dữ liệu:** `packageApp` cần file manifest do `generateManifest` tạo. Nếu không có file đó, package không thể hoàn thành đúng.

**Trường hợp B — chỉ cần thứ tự:** `stopLocalServer` phải chạy trước `startLocalServer` vì hai tác vụ dùng cùng một cổng. Tác vụ sau không tiêu thụ output của tác vụ trước; chúng chỉ cần tránh xung đột tài nguyên.

| Khía cạnh | Phụ thuộc dữ liệu | Ràng buộc thứ tự |
| --- | --- | --- |
| Quan hệ chính | B cần output do A tạo | A và B cần một thứ tự khi cùng chạy |
| Khai báo lý tưởng | Nối output của producer vào input của consumer | Khai báo ordering rule hoặc cơ chế tuần tự hóa phù hợp |
| Tự đưa producer vào graph | Có, khi build tool nhận diện quan hệ task dependency | Thường không; ordering rule không nhất thiết thêm task kia |
| Incremental build | Thay đổi input/output có thể làm consumer cần chạy lại | Không tự mô tả dữ liệu nào đã thay đổi |
| Ví dụ | Compile cần source được sinh; package cần classes | Dọn tài nguyên sau khi kiểm thử; khởi động server sau khi dừng server cũ |

### 2.1. `dependsOn` không nói rõ output nào được tiêu thụ

Trong Gradle, có thể viết:

```kotlin
tasks.named("validateSchema") {
    dependsOn("generateSchema")
}
```

Khai báo này bảo đảm task `generateSchema` được đưa vào graph trước task đích theo dependency. Nhưng nó chưa thể hiện rõ `validateSchema` đọc file nào, file đó được khai báo input ra sao hoặc path sensitivity nào áp dụng.

Nếu consumer thật sự đọc file được tạo, nên khai báo input property và nối nó với output property của producer. Khi đó build model vừa có quan hệ thứ tự, vừa có quan hệ dữ liệu.

### 2.2. Ordering rule không thay thế dependency

Gradle có `mustRunAfter` và `shouldRunAfter`:

```kotlin
tasks.named("validateSchema") {
    mustRunAfter("generateSchema")
}
```

`mustRunAfter` chỉ ràng buộc thứ tự nếu cả hai task đã có trong execution graph. Nó không tự thêm `generateSchema` vào graph khi người dùng chỉ gọi `validateSchema`.

`shouldRunAfter` là gợi ý thứ tự, có thể bị bỏ qua trong một số tình huống để giải quyết graph hoặc tránh deadlock. Nó không phải cam kết producer đã chạy.

Nếu consumer cần output của producer, hãy khai báo data dependency. Nếu chỉ có tài nguyên dùng chung cần tuần tự hóa, ordering constraint có thể là đúng công cụ.

## 3. Khai báo data dependency trong Gradle bằng Provider

Gradle hỗ trợ mô tả đầu ra và đầu vào qua task properties. Khi nối output provider của producer vào input property của consumer, Gradle có thể suy ra task dependency từ provider đó.

Ví dụ dưới đây dùng Kotlin DSL và custom task types. Các import Gradle API được lược bỏ để tập trung vào quan hệ dữ liệu.

### 3.1. Producer khai báo output

```kotlin
abstract class GenerateSchema : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val modelFile: RegularFileProperty

    @get:OutputFile
    abstract val schemaFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val model = modelFile.get().asFile.readText()
        val output = schemaFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(convertModelToSchema(model))
    }
}
```

Producer khai báo `modelFile` là input và `schemaFile` là output. Gradle có thể theo dõi các thuộc tính này khi xác định trạng thái task.

### 3.2. Consumer khai báo input

```kotlin
abstract class ValidateSchema : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val schemaFile: RegularFileProperty

    @get:OutputFile
    abstract val reportFile: RegularFileProperty

    @TaskAction
    fun validate() {
        val schema = schemaFile.get().asFile.readText()
        val report = validateSchemaContent(schema)
        val output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(report)
    }
}
```

Consumer khai báo file schema là input và report là output. `PathSensitivity.NONE` phù hợp trong ví dụ nếu nội dung file là yếu tố duy nhất ảnh hưởng kết quả và vị trí file không ảnh hưởng. Nếu path có ý nghĩa với validation, cần chọn sensitivity khác.

### 3.3. Nối output provider với input property

```kotlin
val generateSchema = tasks.register<GenerateSchema>("generateSchema") {
    modelFile.set(layout.projectDirectory.file("model/model.yaml"))
    schemaFile.set(layout.buildDirectory.file("generated/schema.json"))
}

tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(generateSchema.flatMap { it.schemaFile })
    reportFile.set(layout.buildDirectory.file("reports/schema-validation.txt"))
}
```

Dòng nối quan trọng là:

```kotlin
schemaFile.set(generateSchema.flatMap { it.schemaFile })
```

`generateSchema` là `TaskProvider`; `flatMap` lấy output property từ task đó thành provider. Khi provider output của task được nối vào input của consumer, Gradle nhận diện producer và có thể thêm task dependency tương ứng. Vì vậy, gọi `validateSchema` cũng đưa `generateSchema` vào graph.

Đây là cách khai báo giàu thông tin hơn việc chỉ ghi một đường dẫn file và tự nhớ thêm `dependsOn` ở chỗ khác.

### 3.4. Nếu chỉ truyền đường dẫn tĩnh thì sao?

Ví dụ:

```kotlin
tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(layout.buildDirectory.file("generated/schema.json"))
}
```

Consumer biết đường dẫn sẽ đọc, nhưng build model chưa biết task nào tạo file đó. Nếu không có dependency khác, gọi `validateSchema` có thể chạy trước producer hoặc thất bại vì file chưa tồn tại.

Có thể thêm `dependsOn(generateSchema)` để sửa thứ tự, nhưng nối provider vẫn là cách tốt hơn khi có thể vì nó thể hiện nguồn gốc output ngay tại input.

## 4. FileCollection và `builtBy`

Với một tập file được tạo bởi task, Gradle có thể dùng `FileCollection` hoặc `ConfigurableFileCollection`. `builtBy` khai báo task chịu trách nhiệm tạo các file trong collection.

```kotlin
val generatedReports = files(
    layout.buildDirectory.file("reports/a.txt"),
    layout.buildDirectory.file("reports/b.txt")
).builtBy("generateReports")
```

Khi một task khác dùng collection này như input, metadata `builtBy` cho Gradle biết task nào tạo dữ liệu đó. Tuy nhiên, nếu có thể, dùng typed task properties và provider output thường dễ đọc, an toàn kiểu và thuận tiện hơn.

Không nên dùng `builtBy` để gắn một task không thật sự tạo ra các file đó. Metadata phải phản ánh quan hệ producer-consumer thật.

## 5. Data dependency cho source được sinh

Một ví dụ phổ biến là sinh Java source từ schema rồi biên dịch source đó.

```text
api-schema.yaml
       |
       v
generateApiSources
       |
       v
build/generated/sources/api/*.java
       |
       v
compileJava
       |
       v
build/classes/java/main/*.class
       |
       v
jar
```

Nếu source được sinh là input của compilation, task compile phải phụ thuộc vào producer. Gradle plugin hoặc source set có thể cung cấp cơ chế kết nối phù hợp; khi tự cấu hình, hãy đưa output provider của task sinh vào source collection mà `compileJava` tiêu thụ.

Ví dụ khái niệm:

```kotlin
val generateApiSources = tasks.register<GenerateApiSources>("generateApiSources") {
    schemaFile.set(layout.projectDirectory.file("api/api-schema.yaml"))
    outputDirectory.set(layout.buildDirectory.dir("generated/sources/api"))
}

sourceSets.named("main") {
    java.srcDir(generateApiSources.flatMap { it.outputDirectory })
}
```

Khi source directory được cung cấp qua provider của task, Gradle có thể theo dõi task producer. Không nên chỉ thêm đường dẫn cố định `build/generated/sources/api` nếu build model không biết task sinh source.

## 6. Phụ thuộc dữ liệu giúp engine lập lịch song song

Build engine cần biết những task nào thực sự chờ output của nhau. Những task không có quan hệ phụ thuộc và không tranh chấp tài nguyên có thể chạy song song.

```mermaid
flowchart TD
    A[model.yaml] --> G[Generate schema]
    G --> V[Validate schema]
    G --> C[Generate client]
    V --> R[Package validation report]
    C --> P[Compile client]
    P --> J[Build JAR]
```

Sau `Generate schema`, `Validate schema` và `Generate client` có thể chạy song song nếu chúng chỉ đọc output và có output riêng. `Compile client` chờ source được sinh; `Build JAR` chờ classes.

Nếu khai báo một chuỗi dependency tuần tự không cần thiết, build engine mất cơ hội chạy song song. Nếu bỏ sót dependency thật, build có thể chạy sai hoặc không ổn định khi bật parallel execution.

### 6.1. Đồ thị phải phản ánh luồng dữ liệu, không phản ánh thứ tự viết script

Thứ tự dòng trong `build.gradle.kts` là thứ tự cấu hình, không phải hợp đồng rằng task sẽ chạy theo dòng. Build engine lập graph từ dependency và ordering rules rồi chọn lịch thực thi phù hợp.

### 6.2. Không tạo dependency chỉ để “chắc chắn chạy trước”

Thêm `dependsOn` giữa hai task không liên quan dữ liệu có thể làm build chậm và làm graph khó hiểu. Nếu chỉ cần tránh chạy đồng thời, hãy chọn ordering hoặc resource coordination phù hợp và ghi rõ lý do.

Ngược lại, nếu task B thật sự đọc output của A, không nên chỉ dùng `mustRunAfter`: quan hệ đó không đảm bảo producer được đưa vào graph khi chỉ gọi consumer.

## 7. Thay đổi dữ liệu lan truyền qua graph như thế nào?

Data dependency cho phép engine xác định tác động của thay đổi.

Giả sử:

```text
model.yaml -> generateSchema -> schema.json -> validateSchema -> report.txt
```

- Nếu `model.yaml` thay đổi, `generateSchema` cần chạy lại.
- Nếu `schema.json` thay đổi, `validateSchema` cần chạy lại.
- Nếu input của producer không đổi và output vẫn hợp lệ, producer có thể được đánh dấu up-to-date hoặc lấy từ build cache.
- Nếu output không thay đổi về nội dung, consumer có thể vẫn up-to-date tùy cách Gradle fingerprint input và task metadata.

Build engine không nhất thiết chạy lại mọi task phía sau chỉ vì một task trước đó đã chạy. Nó so sánh inputs/outputs và trạng thái task để quyết định phần việc nào cần thực hiện.

### 7.1. Thiếu input làm incremental build sai

Nếu `validateSchema` đọc thêm `rules.json` nhưng không khai báo file đó là input, thay đổi quy tắc có thể không làm task chạy lại. Output report khi đó có thể cũ.

Nguyên tắc: khai báo mọi dữ liệu có thể ảnh hưởng kết quả của task. Điều này bao gồm file, tham số, toolchain hoặc dữ liệu khác theo hợp đồng task.

### 7.2. Output không ổn định làm mất khả năng tái sử dụng

Nếu producer ghi timestamp hiện tại hoặc thứ tự file ngẫu nhiên vào output, output có thể thay đổi dù dữ liệu logic không đổi. Điều này khiến consumer phải chạy lại và làm build cache kém hiệu quả.

Nếu timestamp hoặc môi trường thật sự ảnh hưởng kết quả, hãy khai báo chúng. Nếu không, hãy làm output xác định và ổn định.

## 8. Phụ thuộc dữ liệu giữa các module

Quan hệ producer-consumer cũng xuất hiện ở cấp module. Module `web` có thể tiêu thụ artifact JAR do module `domain` tạo.

### 8.1. Gradle project dependency

```kotlin
// settings.gradle.kts
include(":domain", ":web")
```

Trong module `web`:

```kotlin
dependencies {
    implementation(project(":domain"))
}
```

Project dependency nói rằng `web` sử dụng artifact/variant do project `domain` cung cấp. Gradle có thể chọn variant phù hợp và kết nối các task tạo artifact của `domain` với các task tiêu thụ ở `web`.

Đây là dependency dữ liệu ở cấp module và artifact, không chỉ là một dòng yêu cầu “chạy domain trước”. Nó còn mang metadata về variant, attributes, capabilities và dependency transitives.

### 8.2. Maven reactor dependency

Trong Maven multi-module, `web` khai báo dependency lên `domain` bằng tọa độ tương ứng:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>domain</artifactId>
    <version>${project.version}</version>
</dependency>
```

Khi cả hai module thuộc cùng reactor, Maven dùng quan hệ dependency để sắp xếp build module phù hợp. Tùy chọn `-am` (*also make*) khi chọn một project có thể yêu cầu Maven build cả các project trong reactor mà project đó phụ thuộc.

Khai báo module trong `<modules>` chỉ đưa module vào reactor; dependency mới thể hiện module consumer sử dụng artifact của module producer. Không nên nhầm hai khái niệm này.

## 9. Dependency của thư viện khác với dependency của task

Một dòng khai báo thư viện như `implementation("org.example:json:2.0")` nói rằng project cần artifact đó trên configuration tương ứng. Build tool giải quyết artifact và có thể nối các tác vụ cần thiết để tải, giải nén hoặc sử dụng artifact.

Task dependency lại mô tả công việc nào cần hoàn tất trước công việc khác. Hai loại quan hệ liên quan nhưng ở cấp khác nhau:

| Loại | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Library dependency | `implementation("org.example:json:2.0")` | Project cần thư viện/variant nào? |
| Project dependency | `implementation(project(":domain"))` | Module này tiêu thụ artifact từ module nào? |
| Task dependency | `dependsOn(generateSchema)` | Task nào phải được đưa vào graph trước task đích? |
| Data wiring | `input.set(producer.flatMap { it.output })` | Input cụ thể này do producer nào cung cấp? |
| Ordering constraint | `mustRunAfter(cleanTemp)` | Nếu cả hai task cùng chạy, thứ tự nào cần được tôn trọng? |

Mô hình tốt thường ưu tiên data wiring để biểu đạt input/output thực, dùng task dependency khi cần ràng buộc task rõ ràng và dùng ordering constraint khi vấn đề thực sự chỉ là thứ tự.

## 10. Những lỗi phổ biến khi mô tả phụ thuộc

### 10.1. Consumer dùng file nhưng không có producer dependency

Triệu chứng: chạy riêng consumer thì báo không tìm thấy file; chạy toàn bộ build lại thành công do một task khác tình cờ tạo file trước.

Nguyên nhân: đường dẫn file được hard-code nhưng producer không được nối vào graph.

Hướng sửa: khai báo input property và nối provider output; nếu không thể, khai báo producer dependency rõ ràng cùng input file.

### 10.2. Chỉ dùng ordering rule cho data dependency

Triệu chứng: task consumer chạy khi producer không có trong graph.

Nguyên nhân: `mustRunAfter` hoặc `shouldRunAfter` không tự thêm producer.

Hướng sửa: dùng `dependsOn` hoặc data wiring qua provider.

### 10.3. Producer output không được khai báo

Triệu chứng: task tạo file nhưng consumer không nhận ra nguồn gốc; up-to-date và cache behavior không đúng.

Nguyên nhân: task action ghi file tùy ý nhưng không khai báo `@OutputFile`/`@OutputDirectory` hoặc API output tương ứng.

Hướng sửa: khai báo output trên task type và kết nối với input consumer.

### 10.4. Input consumer không được khai báo

Triệu chứng: thay đổi file consumer đọc không làm task chạy lại.

Nguyên nhân: file chỉ được đọc bên trong `@TaskAction` mà không có input property tương ứng.

Hướng sửa: khai báo `@InputFile`, `@InputFiles` hoặc property thích hợp.

### 10.5. Hai producer ghi cùng một output

Triệu chứng: file kết quả thay đổi không ổn định, đặc biệt khi bật parallel execution.

Nguyên nhân: nhiều task cùng sở hữu một đường dẫn output.

Hướng sửa: tách output riêng rồi dùng task tổng hợp; hoặc thiết kế một producer duy nhất có trách nhiệm ghi file đó.

### 10.6. Tạo dependency vòng

Triệu chứng: build tool báo circular dependency hoặc không thể lập lịch.

Nguyên nhân: task A cần output của B trong khi B lại cần output của A.

Hướng sửa: tách bước, xác định artifact trung gian hoặc sửa ranh giới module để graph trở thành DAG.

## 11. Kiểm tra graph và chẩn đoán bằng công cụ

Khi nghi ngờ dependency chưa được mô tả đúng, hãy kiểm tra execution plan và hành vi khi chỉ gọi task consumer.

Với Gradle, có thể dùng:

```bash
./gradlew validateSchema --dry-run
./gradlew validateSchema --info
```

`--dry-run` giúp quan sát các task được lên kế hoạch mà không thực thi task action. `--info` cung cấp thêm thông tin về quá trình thực thi. Tùy phiên bản Gradle, có thể dùng build scan hoặc plugin hỗ trợ để xem task graph chi tiết hơn.

Với Maven, có thể xem dependency tree của module và chọn project trong reactor cùng các project phụ thuộc:

```bash
mvn -pl :web -am verify
mvn -pl :web dependency:tree
```

Lệnh đầu yêu cầu build project `web` cùng các project reactor mà nó phụ thuộc; lệnh thứ hai hiển thị dependency tree của module. Cú pháp và kết quả còn phụ thuộc cấu trúc reactor và plugin.

### 11.1. Các phép thử nên thực hiện

- Xóa output được sinh rồi chỉ gọi consumer: producer có được đưa vào graph không?
- Chạy build lần hai mà không đổi input: task nào được đánh dấu up-to-date hoặc lấy từ cache?
- Sửa input của producer: producer và các consumer cần thiết có chạy lại không?
- Chạy với parallel execution: có lỗi đọc file chưa tồn tại hoặc output bị ghi đè không?
- Chỉ gọi task đích trong một module: dependency từ module khác có được giải quyết không?
- Tạo một task graph có chu trình: thông báo có giúp xác định đường phụ thuộc khép kín không?

## 12. Khi nào dùng dependency, khi nào dùng ordering?

Hãy chọn theo quan hệ thực tế:

**Dùng data dependency khi:**

- Task B đọc file hoặc artifact do A tạo.
- Task B biên dịch source được sinh bởi A.
- Module consumer cần artifact từ module producer.
- Thay đổi output của A có thể ảnh hưởng kết quả của B.

**Dùng task dependency khi:**

- B phải yêu cầu A chạy trước như một phần của hợp đồng task, nhưng quan hệ output/input không thể biểu diễn trực tiếp hoặc cần một prerequisite rõ ràng.
- Một task tổng hợp cần kéo nhiều task kiểm tra vào graph.

**Dùng ordering constraint khi:**

- Hai task không truyền dữ liệu nhưng phải tránh chạy đồng thời.
- Một task cần chạy sau task khác nếu cả hai đã được yêu cầu.
- Có quy tắc vận hành hoặc vòng đời tài nguyên cần một thứ tự cụ thể.

Nếu không chắc, hãy hỏi: “B cần dữ liệu cụ thể nào do A tạo, hay chỉ cần A chạy trước vì lý do vận hành?” Câu trả lời giúp chọn abstraction phù hợp.

## 13. Liên hệ với lập trình khai báo

Trong cách viết build tuần tự, người viết có thể chỉ định từng lệnh: chạy generator, sau đó chạy compiler, rồi đóng gói. Trong mô hình khai báo, người viết mô tả producer, output, consumer input và dependency. Build engine tự lập graph và chọn lịch thực thi phù hợp.

Đồ thị dependency là một phần của đặc tả build. Nó nói cho engine biết dữ liệu đến từ đâu và những ràng buộc nào phải được bảo toàn. Khi metadata input/output đầy đủ, engine có thể:

- Chạy task theo thứ tự hợp lệ.
- Chạy song song các nhánh độc lập.
- Chỉ thực hiện phần graph cần thiết cho task đích.
- Phát hiện chu trình.
- Xác định task nào cần chạy lại khi input thay đổi.
- Tái sử dụng output từ cache khi hợp đồng task cho phép.

Nếu dependency chỉ tồn tại ngầm trong mã task hoặc trong thứ tự chạy tình cờ, engine không thể lập kế hoạch đáng tin cậy. Người viết build cần làm cho quan hệ dữ liệu hiển thị trong mô hình build.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| `mustRunAfter` tương đương `dependsOn`. | Ordering rule không tự thêm task kia vào graph; dependency có thể kéo producer vào graph. |
| Có đường dẫn file trong consumer là đủ. | Build engine còn cần biết producer nào tạo file và file là input được theo dõi. |
| `dependsOn` mô tả đầy đủ dữ liệu truyền giữa task. | Nó mô tả task dependency; nối output provider vào input thể hiện data flow cụ thể hơn. |
| Task chạy trước thì output chắc chắn mới. | Cần khai báo input/output và kiểm tra incremental/cache behavior. |
| Mọi task nên chạy tuần tự để an toàn. | Chỉ các nhánh có dependency hoặc tranh chấp tài nguyên mới cần ràng buộc; nhánh độc lập có thể chạy song song. |
| Một task tạo file có thể để output ở bất kỳ đâu. | Output cần được khai báo và có chủ sở hữu rõ để engine quản lý. |
| Project inclusion tự tạo dependency giữa các module. | Inclusion đưa module vào build; project dependency thể hiện module consumer dùng artifact của producer. |
| Build thành công một lần chứng minh graph đúng. | Cần kiểm tra gọi riêng consumer, build song song, thay đổi input và chạy incremental. |

## 15. Quy trình mô hình hóa producer-consumer

Khi thêm một bước build mới, hãy làm theo trình tự:

1. **Xác định sản phẩm cần tiêu thụ:** file, directory, artifact hay giá trị nào?
2. **Xác định producer:** task hoặc module nào chịu trách nhiệm tạo sản phẩm?
3. **Khai báo output:** dùng task output property hoặc artifact publication phù hợp.
4. **Khai báo consumer input:** đánh dấu đúng kiểu input và path sensitivity cần thiết.
5. **Nối provider hoặc artifact:** để build tool suy ra dependency dữ liệu.
6. **Tách ordering-only constraints:** chỉ dùng khi có lý do thứ tự độc lập với dữ liệu.
7. **Kiểm tra graph:** gọi riêng consumer và quan sát producer có được đưa vào không.
8. **Kiểm tra incremental:** sửa từng input và xác nhận task cần thiết chạy lại.
9. **Kiểm tra parallel:** bảo đảm output không bị nhiều task ghi cạnh tranh.
10. **Kiểm tra cycle và module boundaries:** giữ graph có thể lập lịch và phản ánh kiến trúc.

## Kết luận

Phụ thuộc dữ liệu mô tả việc một tác vụ tiêu thụ output do tác vụ khác tạo. Đây là quan hệ producer-consumer và nên được thể hiện bằng input/output properties, provider hoặc artifact dependency để build engine biết cả nguồn dữ liệu lẫn thứ tự cần thiết. Ràng buộc thứ tự chỉ điều khiển thứ tự giữa các tác vụ đã nằm trong graph; nó không tự chứng minh dữ liệu đã được tạo hoặc kéo producer vào graph.

Khi phân biệt rõ hai loại quan hệ, build có thể chạy song song ở những nhánh độc lập, tự đưa producer vào khi gọi consumer, phát hiện dependency thiếu hoặc vòng, và quyết định chính xác hơn việc chạy lại hay tái sử dụng kết quả. Mô tả đúng luồng dữ liệu là nền tảng để build nhanh, ổn định và có thể tái lập.
