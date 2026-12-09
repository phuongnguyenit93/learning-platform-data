# Chọn phần cần mô tả bằng mô hình và phần cần thuật toán tường minh

Một build hiện đại gồm hai loại công việc khác nhau. Có những điều ta muốn khai báo như quan hệ và kết quả: module nào phụ thuộc module nào, task nào tạo artifact nào, đầu vào nào làm đầu ra mất hiệu lực, phiên bản thư viện nào tương thích, và bước nào phải hoàn tất trước bước khác. Cũng có những việc cần thuật toán cụ thể: phân tích cú pháp, chuyển đổi dữ liệu, sinh mã, nén tài nguyên, tính checksum hoặc xử lý một định dạng đặc thù.

Chọn đúng ranh giới giúp build engine hiểu được cấu trúc công việc để lập kế hoạch, chạy song song, bỏ qua task không cần thiết và dùng cache. Thuật toán tường minh vẫn cần thiết ở nơi có logic tuần tự, vòng lặp, nhánh điều kiện hoặc tương tác với một định dạng cụ thể. Mục tiêu không phải biến mọi dòng lệnh thành DSL, mà là mô tả phần quan hệ mà engine có thể tối ưu và giữ phần tính toán trong một đơn vị thực thi có hợp đồng rõ.

## 1. Hai câu hỏi khác nhau: cần kết quả nào và tính kết quả ra sao?

Lập trình khai báo thường trả lời câu hỏi **muốn trạng thái hoặc kết quả nào**. Lập trình mệnh lệnh trả lời câu hỏi **thực hiện những bước nào để tạo kết quả đó**.

Trong build:

- Khai báo: module service cần thư viện json-core; task compileJava cần source set và classpath; task packageApp cần output của compileJava; artifact cuối là file JAR.
- Thuật toán: đọc từng file source, phân tích cú pháp, kiểm tra kiểu, sinh bytecode, ghi archive theo định dạng ZIP/JAR.

Build tool hiểu được phần khai báo và dùng nó để tạo đồ thị thực thi. Công cụ compiler hoặc task action thực hiện thuật toán cụ thể bên trong từng node.

### Ví dụ cùng một ý tưởng

Mệnh lệnh mô tả trình tự:

~~~text
1. Tìm tất cả file Java.
2. Gọi compiler cho từng file.
3. Chép class vào thư mục output.
4. Nén thư mục output thành JAR.
~~~

Mô hình khai báo mô tả quan hệ:

~~~text
compile:
  inputs: Java sources, compile classpath
  outputs: compiled classes

package:
  inputs: compiled classes, resources
  outputs: application.jar
  dependsOn: compile
~~~

Mô hình thứ hai cho build engine biết task package tiêu thụ output của compile. Engine có thể xác định task nào cần chạy, task nào đã up-to-date và task nào có thể chạy đồng thời. Cách compiler xử lý từng file vẫn là thuật toán của compiler.

### Mô hình không loại bỏ thuật toán

Một task khai báo không tự biết cách biến JSON thành Java class hoặc nén ảnh. Nó cần một implementation: plugin, compiler, executable hoặc code do nhóm phát triển viết. Khai báo và thuật toán bổ sung cho nhau:

| Câu hỏi | Mô hình khai báo | Thuật toán tường minh |
|---|---|---|
| Task cần chạy khi nào? | Điều kiện và dependency graph | Không nên tự dò toàn bộ build graph |
| Dữ liệu nào ảnh hưởng kết quả? | Inputs, classpath, options | Đọc và xử lý các input đó |
| Tạo ra artifact nào? | Outputs và artifact metadata | Ghi bytes hoặc file cụ thể |
| Thư viện nào cần dùng? | Coordinates, constraints, variants | Code sử dụng API của thư viện |
| Chuyển đổi một định dạng ra sao? | Mô tả input/output và task type | Parse, validate, transform, serialize |

## 2. Vì sao cần mô hình thay vì một chuỗi shell command?

Một script shell có thể chạy build từ đầu đến cuối, nhưng build engine chỉ nhìn thấy những gì script khai báo. Nếu script ẩn các file được đọc hoặc ghi, engine khó xác định tính phụ thuộc, tính hợp lệ của cache và khả năng chạy song song.

Ví dụ:

~~~bash
find src -name '*.java' -print0 |
  xargs -0 javac -d build/classes
jar --create --file build/app.jar -C build/classes .
~~~

Script này mô tả cách chạy. Engine có thể không biết class nào phụ thuộc source nào, thư mục nào là output, compiler version nào ảnh hưởng kết quả hoặc task nào có thể chạy độc lập.

Khi khai báo:

- Inputs được liệt kê để engine biết dữ liệu ảnh hưởng task.
- Outputs được liệt kê để engine biết sản phẩm do task sở hữu.
- Dependencies mô tả quan hệ giữa các task và artifact.
- Toolchain và options mô tả môi trường có ảnh hưởng đến kết quả.
- Cache key có thể được tính từ các thuộc tính đã khai báo.

Engine có thể so sánh trạng thái hiện tại với lần chạy trước, bỏ qua công việc không đổi hoặc lấy output từ build cache. Điều đó chỉ đúng nếu mô hình mô tả đủ các yếu tố ảnh hưởng và task thực sự tuân thủ hợp đồng.

## 3. Đồ thị build là phần nên khai báo

### Task và artifact là các node/edge

Một build có thể được mô hình hóa như đồ thị có hướng không chu trình (DAG):

~~~mermaid
flowchart TD
    A[Java source] --> C[compile]
    B[Compile dependencies] --> C
    C --> E[package JAR]
    D[Resources] --> E
    E --> F[Integration test]
    F --> G[Publish artifact]
~~~

Mũi tên thể hiện dữ liệu hoặc điều kiện phụ thuộc. package JAR cần output compile và resources. Integration test cần artifact đã package. Publish artifact chỉ nên chạy sau khi kiểm tra cần thiết thành công.

Build engine lập kế hoạch từ graph:

1. Xác định task được yêu cầu trực tiếp.
2. Tìm các task phụ thuộc cần thiết.
3. Xác định dependency graph và thứ tự hợp lệ.
4. Kiểm tra inputs/outputs của từng task.
5. Chạy task cần thiết theo giới hạn tài nguyên và quan hệ phụ thuộc.

### Dependency là quan hệ dữ liệu, không chỉ là thứ tự

Nếu task B cần output của task A, hãy khai báo B tiêu thụ output do A cung cấp. Khi đó engine có thể biết cả producer lẫn artifact.

Một yêu cầu “B phải chạy sau A” có thể chỉ là ordering constraint, không phải data dependency. Nếu B không dùng output của A, ép B phụ thuộc A có thể làm build tuần tự hóa không cần thiết.

Phân biệt:

- **Dependency edge:** B cần kết quả của A; A được đưa vào graph khi B cần.
- **Ordering constraint:** nếu cả A và B cùng được chọn, B phải chạy sau A; quan hệ này không nhất thiết kéo A vào build.
- **Finalizer:** task cleanup/report được lên lịch sau task được chỉ định theo semantics của build tool.

Trong Gradle, dependsOn, mustRunAfter và finalizedBy có ý nghĩa khác nhau. Không thay dependsOn bằng mustRunAfter nếu task B thật sự cần output A.

### Tránh phụ thuộc ngầm

Nếu task đọc file do task khác tạo nhưng không khai báo dependency hoặc input provider, build có thể chỉ chạy đúng khi thứ tự tình cờ thuận lợi. Khi chạy song song hoặc từ cache, lỗi sẽ xuất hiện.

Ví dụ sai về ý tưởng:

~~~kotlin
tasks.register("generateReport") {
    doLast {
        // Đọc build/generated/schema.json do task khác tạo,
        // nhưng không khai báo producer hoặc input.
    }
}
~~~

Mô hình đúng phải kết nối output producer với input consumer. Đường dẫn file tự nó chưa mô tả ai tạo file và khi nào file sẵn sàng.

## 4. Inputs, outputs và hợp đồng của task

### Task là một phép biến đổi có hợp đồng

Có thể mô tả một task bằng công thức:

~~~text
Output = f(Inputs, Toolchain, Options)
~~~

Hợp đồng nên nêu:

- Tập file hoặc dữ liệu đầu vào.
- Các tham số và option ảnh hưởng kết quả.
- Compiler, runtime hoặc tool version liên quan.
- Tập output do task sở hữu.
- Hành vi khi input không hợp lệ.
- Các side effect được phép.

Nếu một yếu tố ảnh hưởng kết quả nhưng không được khai báo, engine có thể dùng kết quả cũ không còn đúng.

### Inputs không chỉ là file source

Inputs có thể gồm:

- Source files và resource files.
- Dependency classpath hoặc artifact đã resolve.
- Compiler/toolchain version.
- Encoding, locale và timezone nếu ảnh hưởng output.
- Feature flag, schema version hoặc generator options.
- File cấu hình và template.
- Environment variable được cho phép.

Không phải mọi biến môi trường của máy đều nên trở thành input. Hãy chỉ định rõ những giá trị thực sự làm thay đổi output và cố định các yếu tố còn lại.

### Outputs phải được khai báo chính xác

Output là những file hoặc artifact task tạo ra và chịu trách nhiệm quản lý. Nếu task ghi thêm một file không khai báo, engine không thể đầy đủ kiểm tra up-to-date, cache, cleanup hoặc xung đột output.

Mỗi task nên có vùng output riêng. Hai task ghi vào cùng một file hoặc cùng một thư mục mà không có quan hệ đồng bộ rõ ràng sẽ tạo race condition và làm cache khó tin cậy.

### Task không nên phụ thuộc vào thứ tự file system ngẫu nhiên

Nếu thuật toán duyệt file theo thứ tự không xác định và output phụ thuộc thứ tự đó, hai lần build có thể tạo artifact khác nhau dù declared inputs không đổi. Khi thứ tự có ý nghĩa, hãy sắp xếp input một cách tường minh trong implementation hoặc mô hình hóa ordering phù hợp.

### Danh sách input động vẫn có thể được mô hình hóa

Không phải lúc nào danh sách file đầu vào cũng cố định. Một generator có thể xử lý tất cả schema trong một thư mục hoặc compile source được thêm trong quá trình phát triển. Hãy khai báo tập file hoặc thư mục làm input; thuật toán có thể duyệt các file bên trong tập đã khai báo.

~~~kotlin
abstract class GenerateCatalog : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val schemaFiles: ConfigurableFileCollection

    @get:OutputFile
    abstract val catalogFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val orderedFiles = schemaFiles.files.sortedBy { it.path }
        CatalogGenerator.write(orderedFiles, catalogFile.get().asFile)
    }
}
~~~

Ở ví dụ này, tập file là input của task; thuật toán sắp xếp và đọc nội dung để tạo catalog. Trong custom task thực tế, nên tránh truy cập Project model từ task action nếu mục tiêu là configuration cache và isolation tốt; hãy đưa base directory hoặc các giá trị cần thiết thành task property. Đoạn mã tập trung minh họa ranh giới input collection và thuật toán.

Nếu mỗi schema là một đơn vị độc lập cần cache riêng, có thể mô hình hóa thành nhiều task nhỏ với output riêng. Nếu tất cả schema luôn được xử lý cùng nhau, một task nhận cả file collection có thể đơn giản hơn. Chọn granularity theo tính độc lập của output và chi phí lập kế hoạch, không chỉ theo số lượng file.

Nếu danh sách file phụ thuộc vào dữ liệu remote, hãy đưa thao tác resolve/download vào một bước có output được khai báo; task sau tiêu thụ snapshot đã tải. Không nên gọi network tùy ý trong configuration phase để quyết định graph cho mỗi lần cấu hình.

## 5. Phần nào nên khai báo trong dependency model?

Dependency model mô tả thư viện và artifact mà module cần để biên dịch, chạy, kiểm thử hoặc đóng gói.

Các thuộc tính nên được khai báo:

- Tọa độ dependency: group, name, version hoặc module coordinate.
- Scope/configuration: compile, runtime, test hoặc plugin classpath.
- Version constraint và platform/BOM.
- Exclusions có chủ đích.
- Variant/attributes cần resolve.
- Dependency locking và verification metadata.
- Repository được phép sử dụng.

Ví dụ Gradle:

~~~kotlin
dependencies {
    implementation("com.example:json-core:2.4.0")
    runtimeOnly("com.example:json-engine:2.4.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Đoạn khai báo cho biết dependency thuộc phạm vi nào. Build tool giải quyết graph phiên bản và variant; source code sử dụng API của thư viện đã resolve.

### Version constraint là quy tắc, không phải thuật toán tự viết

Nếu một nhóm module phải dùng cùng dòng version hoặc cấm một version dễ lỗi, hãy diễn đạt constraint bằng cơ chế của build tool hoặc platform. Không nên viết script riêng quét dependency rồi tự sửa file build trong lúc build đang chạy.

Các khái niệm thường gặp:

- **Required version:** phiên bản cần thiết hoặc tối thiểu theo chính sách.
- **Strict version:** giới hạn chặt, không cho resolver tự nâng/hạ ngoài phạm vi.
- **Preferred version:** phiên bản ưu tiên nhưng có thể thay đổi để thỏa graph.
- **Rejected version:** phiên bản bị loại trừ.
- **Platform/BOM:** nhóm constraint được quản lý tập trung.
- **Locking:** ghi lại phiên bản đã resolve để build lặp lại có kiểm soát.

Ví dụ Gradle constraint:

~~~kotlin
dependencies {
    implementation("com.example:client")
    constraints {
        implementation("com.example:client") {
            version {
                strictly("2.4.0")
            }
            because("Các module cần dùng chung API tương thích")
        }
    }
}
~~~

Syntax và semantics chi tiết phụ thuộc Gradle version. Nguyên tắc là để resolver thực hiện thuật toán giải quyết graph theo constraint đã khai báo, không tự viết một resolver con trong task.

### Dependency scope thể hiện mục đích

| Scope/configuration | Mục đích điển hình |
|---|---|
| api | Dependency cần xuất hiện trên compile API của consumer trong mô hình Java Library |
| implementation | Dependency dùng nội bộ khi compile/đóng gói theo cấu hình tương ứng |
| compileOnly | Cần lúc compile nhưng không đưa vào runtime classpath thông thường |
| runtimeOnly | Chỉ cần lúc chạy |
| testImplementation | Chỉ cần cho source/test runtime tương ứng |
| annotationProcessor | Processor chạy trong quá trình compile |

Chọn scope đúng giúp classpath rõ ràng, giảm dependency truyền qua consumer và tránh đóng gói thư viện không cần thiết.

## 6. Phần nào nên mô tả bằng thuật toán tường minh?

Một task implementation cần code cụ thể khi công việc có logic chuyên biệt mà build DSL không nên cố biểu diễn thành hàng loạt cấu hình.

Ví dụ:

- Parse một schema hoặc file nguồn.
- Chuyển đổi XML/JSON/Protocol Buffer sang mã nguồn.
- Sinh index, manifest hoặc metadata.
- Nén, mã hóa hoặc tối ưu ảnh.
- Kiểm tra quy tắc nghiệp vụ riêng của repository.
- Gọi compiler hoặc công cụ bên ngoài với arguments được xác định.
- Chuẩn hóa nội dung và tạo checksum.

Thuật toán nên nằm trong function/class/plugin có thể kiểm thử độc lập. Build declaration chịu trách nhiệm cung cấp input, option, toolchain và output; task action gọi thuật toán.

### Ví dụ task sinh mã trong Gradle

Kotlin DSL minh họa:

~~~kotlin
abstract class GenerateClient : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val schemaFile: RegularFileProperty

    @get:Input
    abstract val packageName: Property<String>

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun generate() {
        val schema = schemaFile.get().asFile.readText()
        val generated = ClientGenerator.generate(
            schema = schema,
            packageName = packageName.get()
        )

        val output = outputDirectory.get().asFile
        output.mkdirs()
        generated.writeTo(output)
    }
}

tasks.register<GenerateClient>("generateClient") {
    schemaFile.set(layout.projectDirectory.file("api/schema.json"))
    packageName.set("com.example.generated")
    outputDirectory.set(layout.buildDirectory.dir("generated/client"))
}
~~~

Phần khai báo xác định input file, option và output directory. ClientGenerator.generate là thuật toán tường minh. Build engine không cần hiểu thuật toán parse schema; nó cần biết mọi yếu tố ảnh hưởng kết quả và vùng output.

Ví dụ rút gọn, bỏ qua xử lý lỗi và chi tiết API của generator. Trong dự án thật, cần xử lý input không hợp lệ, ghi file an toàn và tránh để output cũ sót lại khi schema xóa một định nghĩa.

### Không nhét toàn bộ thuật toán vào build script

Một đoạn doLast dài hàng trăm dòng thường khó kiểm thử, tái sử dụng và mô tả input/output. Nên chuyển logic thành:

- Hàm thuần nếu chỉ biến đổi dữ liệu.
- Class/service riêng nếu có dependency hoặc cấu hình.
- Custom task type nếu cần lifecycle và task properties.
- Plugin nếu nhiều module cùng dùng quy ước.
- Công cụ riêng nếu thuật toán có vòng đời độc lập với build.

Build script nên mô tả task và nối các task. Implementation nên tập trung vào công việc chuyên biệt.

## 7. Gradle: khai báo task graph, đóng gói action

### Configuration phase và execution phase

Gradle tách việc cấu hình build và thực thi task. Trong configuration phase, Gradle đánh giá build scripts, tạo task model và xác định graph cần thiết. Trong execution phase, task actions chạy theo graph đã lập.

Tránh thực hiện công việc nặng hoặc side effect khi cấu hình:

~~~kotlin
// Không nên: đọc file và gọi network ngay khi cấu hình project.
val remoteVersion = URL("https://example.invalid/version").readText()

tasks.register("printVersion") {
    doLast {
        println(remoteVersion)
    }
}
~~~

Cách này làm configuration phụ thuộc network và có thể chạy dù task không được yêu cầu. Thay vào đó, đưa việc đọc dữ liệu cần thiết vào task action hoặc một provider có semantics phù hợp; khai báo input rõ và dùng repository/dependency resolution cho artifact.

### Đăng ký task theo cách lazy

Ưu tiên tasks.register và provider thay vì tạo task eager hoặc gọi get quá sớm:

~~~kotlin
val compileTask = tasks.named("compileJava")

tasks.register("verifyCompiledOutput") {
    dependsOn(compileTask)
}
~~~

Provider giúp Gradle giữ quan hệ và trì hoãn việc lấy giá trị đến thời điểm phù hợp. Truy cập sớm mọi task/property có thể làm cấu hình nặng, giảm khả năng configuration cache và khiến build graph khó tối ưu.

### Khai báo producer-consumer

Khi task tạo file mà task khác sử dụng, nối provider output thay vì chỉ viết đường dẫn cứng:

~~~kotlin
val generateSchema = tasks.register<GenerateSchema>("generateSchema") {
    outputFile.set(layout.buildDirectory.file("generated/schema.json"))
}

tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(generateSchema.flatMap { it.outputFile })
}
~~~

Provider từ task producer cho consumer biết nguồn output và dependency cần thiết. Đây là mô hình dữ liệu mạnh hơn việc tự gọi task theo tên hoặc giả định một file đã tồn tại.

### dependsOn, mustRunAfter và finalizedBy

~~~kotlin
tasks.register("publishDocs") {
    dependsOn("generateDocs")
}

tasks.named("integrationTest") {
    mustRunAfter("unitTest")
}

tasks.named("integrationTest") {
    finalizedBy("collectTestDiagnostics")
}
~~~

- dependsOn: yêu cầu dependency task được đưa vào graph.
- mustRunAfter: chỉ ràng buộc thứ tự nếu cả hai task được đưa vào graph.
- finalizedBy: đăng ký finalizer task để chạy sau task được finalize theo semantics của Gradle.

Finalizer phù hợp với thu thập diagnostics hoặc cleanup được thiết kế an toàn. Không dùng nó như một cách thay thế dependency dữ liệu.

## 8. Maven: mô tả lifecycle và plugin execution

Maven dùng POM để khai báo project coordinates, dependencies, dependency management, plugin và cấu hình. Maven lifecycle cung cấp các phase chuẩn như validate, compile, test, package, verify và install. Plugin goals được gắn vào phase để Maven thực thi theo lifecycle.

Ví dụ:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>17</release>
      </configuration>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>
  </plugins>
</build>
~~~

POM khai báo compiler version/options và plugin. Plugin thực hiện thuật toán compile/test. Người dùng gọi phase, ví dụ mvn verify; Maven xác định các phase trước đó và thực thi goals được bind.

### Khi nào cần plugin riêng?

Nếu một dự án cần bước xử lý riêng như sinh client từ schema, hãy cân nhắc plugin goal có:

- Parameter được khai báo và có default rõ.
- Input/output ổn định.
- Phân loại thread-safety và incremental behavior nếu phù hợp.
- Quy tắc fail rõ ràng.
- Execution gắn với phase hợp lý.

Tránh dùng exec-maven-plugin gọi một chuỗi shell lớn cho mọi việc nếu logic có thể đóng gói thành plugin hoặc công cụ được kiểm soát. Shell script có thể phù hợp cho thao tác môi trường đơn giản, nhưng cần quản lý portability, quoting, exit code và inputs.

## 9. Bazel: rule và action

Bazel mô hình hóa build bằng target và rule. File BUILD khai báo target, source, dependency và output; rule implementation mô tả action mà engine có thể lập kế hoạch và sandbox.

Ví dụ BUILD ở mức khái niệm:

~~~python
java_library(
    name = "domain",
    srcs = glob(["src/main/java/**/*.java"]),
    deps = [
        "@maven//:com_example_json_core",
    ],
)

java_binary(
    name = "server",
    srcs = ["src/main/java/com/example/Main.java"],
    deps = [":domain"],
)
~~~

BUILD file khai báo target và dependency. Rule định nghĩa cách toolchain compile và artifact được tạo. Bazel có thể dùng action graph và sandbox để cache, chạy song song và cô lập công việc.

### Rule implementation vẫn cần thuật toán

Một rule Starlark có thể đăng ký action với executable, arguments, inputs và outputs. Action command là bước thực thi tường minh; rule cung cấp metadata để engine biết action phụ thuộc gì.

Khi viết rule tùy chỉnh, không được đọc tùy tiện file ngoài declared inputs hoặc ghi ra ngoài declared outputs. Làm vậy phá vỡ hermeticity và khiến cache result không đáng tin.

## 10. Make và các build tool lai

Makefile thường kết hợp dependency graph với recipe mệnh lệnh:

~~~make
build/app.jar: $(JAVA_SOURCES) config/build.properties
	mkdir -p build/classes
	javac -d build/classes $(JAVA_SOURCES)
	jar --create --file build/app.jar -C build/classes .
~~~

Target và prerequisite khai báo quan hệ; recipe mô tả cách tạo output. Make là ví dụ rõ về mô hình lai: dependency graph khai báo, recipe mệnh lệnh.

Timestamp-based build có giới hạn: thay đổi toolchain, environment hoặc dependency ngoài file prerequisite có thể không làm target được build lại. Cần thêm dependency phù hợp hoặc chọn công cụ có fingerprint inputs rộng hơn.

## 11. Chọn mức khai báo theo bản chất của công việc

Không phải cứ có thể viết bằng DSL là nên viết bằng DSL. Hãy xem công việc có cấu trúc ổn định, có thể mô tả input/output và có quan hệ rõ hay không.

### Dùng mô hình khai báo khi

- Quan hệ phụ thuộc giữa task/artifact có thể xác định trước.
- Inputs và outputs có thể liệt kê.
- Chính sách version, scope, variant hoặc compatibility là constraint.
- Engine có thể tối ưu graph, cache hoặc chạy song song.
- Quy tắc giống nhau được áp dụng nhất quán qua nhiều module.
- Muốn kiểm tra cấu hình trước khi thực thi.

### Dùng thuật toán tường minh khi

- Công việc cần parse, transform hoặc tính toán trên dữ liệu.
- Có vòng lặp, nhánh hoặc trạng thái trung gian phức tạp.
- Cần giao tiếp với định dạng/protocol chuyên biệt.
- Cần thuật toán tối ưu, tìm kiếm hoặc giải quyết vấn đề.
- Có quy tắc nghiệp vụ cần kiểm thử bằng unit test.
- DSL hiện tại không thể diễn đạt rõ mà không tạo abstraction khó hiểu.

### Dùng mô hình lai khi

- Engine cần biết task inputs/outputs/dependencies.
- Task cần một implementation riêng để biến đổi dữ liệu.
- Có thể đóng gói thuật toán trong plugin/task type và tái sử dụng.
- Một số bước là side effect có kiểm soát như publish, deploy hoặc upload.

Mô hình lai thường là lựa chọn phù hợp cho build: khai báo graph và hợp đồng; thực thi thuật toán trong task action hoặc tool chuyên dụng.

## 12. Bảng quyết định nhanh

| Tình huống | Phần nên khai báo | Phần nên tường minh |
|---|---|---|
| Module dùng thư viện nào | Dependency coordinates, scope, constraints | Code gọi API |
| Compile source | Source set, classpath, toolchain, output | Compiler implementation |
| Sinh mã từ schema | Schema input, options, output directory, task dependency | Parser và generator |
| Chạy test | Test source, runtime classpath, test task configuration | Test logic và assertions |
| Package artifact | Inputs, archive metadata, destination | Cách nén/serialize bên trong tool |
| Publish artifact | Repository, coordinates, credentials reference, task dependency | Giao thức upload trong plugin |
| Kiểm tra license | Dependency graph và policy configuration | Phân tích license metadata và ngoại lệ |
| Deploy | Target environment, artifact, prerequisites, policy | Điều phối API, retry và xử lý lỗi |
| Chọn version thư viện | Constraints, platform/BOM, lock | Thuật toán resolver của build tool |
| Tạo checksum | Input/output và task dependency | Hàm băm và xử lý file |

## 13. Determinism, hermeticity và cache

### Deterministic task

Task deterministic tạo cùng output khi các input được khai báo giống nhau và toolchain/semantics không đổi. Nếu task dùng timestamp hiện tại, số ngẫu nhiên, locale của máy hoặc thứ tự duyệt thư mục không xác định, output có thể khác nhau dù declared inputs không đổi.

Khi những yếu tố đó thật sự cần thiết, hãy đưa chúng thành input hoặc chuẩn hóa chúng. Ví dụ archive reproducible thường cần timestamp cố định, thứ tự entry ổn định và metadata được chuẩn hóa.

### Hermetic task

Task hermetic chỉ phụ thuộc vào những input được khai báo và môi trường được kiểm soát. Task đọc file trong thư mục home, gọi URL tùy ý hoặc dùng tool cài sẵn trên máy developer mà không khai báo dependency sẽ không hermetic.

Hermeticity giúp:

- Build trên máy khác cho kết quả tương đương.
- Remote execution có thể sandbox task.
- Cache dùng lại output an toàn hơn.
- Debug lỗi môi trường dễ hơn.

### Cache key phải bao gồm yếu tố ảnh hưởng kết quả

Cache key thường được tính từ input fingerprint, task implementation/classpath, options và một số metadata của toolchain. Nếu generator version đổi nhưng không được tính vào key, build có thể lấy output được sinh bởi generator cũ.

Ngược lại, nếu khai báo input không cần thiết hoặc thay đổi liên tục, cache hit giảm. Mục tiêu là mô tả đầy đủ nhưng không thừa những yếu tố không ảnh hưởng output.

### Cache không sửa được task có side effect ẩn

Một task gửi email, upload artifact hoặc cập nhật database không thể được coi như phép biến đổi file thuần nếu việc thực thi có tác dụng bên ngoài. Cache hit có thể bỏ qua action và khiến side effect không xảy ra; cache restore có thể ghi file output nhưng không lặp lại thao tác publish.

Tách:

- Task build artifact có output có thể cache.
- Task publish/deploy có side effect và cần policy riêng, thường không cache theo cách task compile được cache.

## 14. Side effect và ranh giới thực thi

Side effect gồm ghi file, sửa database, gọi API, gửi message, thay đổi môi trường, publish package hoặc cập nhật trạng thái bên ngoài.

Một task tốt nên:

1. Khai báo side effect nào được phép.
2. Có input/output rõ.
3. Không sửa file source hoặc file đầu vào.
4. Ghi output vào vùng riêng.
5. Có thể chạy lại an toàn hoặc có idempotency nếu tương tác bên ngoài.
6. Có hành vi lỗi và cleanup rõ ràng.

### Phân loại task theo khả năng cache

| Loại task | Ví dụ | Cache phù hợp? |
|---|---|---|
| Pure transform | Compile, generate source từ schema cố định | Có, nếu inputs/outputs đầy đủ |
| Validation | Kiểm tra schema/license/test | Có thể cache kết quả nếu mọi input được khai báo |
| Packaging | Tạo JAR/ZIP reproducible | Có |
| Publish | Upload artifact lên repository | Thường không cache như task tạo file |
| Deploy | Cập nhật môi trường chạy | Không cache như phép biến đổi thuần |
| Notification | Gửi thông báo | Không nên cache như task output thuần |

Task publish/deploy vẫn có thể được mô hình hóa trong graph để xác định prerequisites và thứ tự. Không có nghĩa build engine nên giả định side effect của nó có thể thay thế bằng cache output.

### Tách prepare và execute

Một thao tác publish có thể chia:

- preparePublication: tạo metadata/manifest có thể kiểm thử và cache.
- publishArtifact: thực hiện upload với credential và network.
- verifyPublication: kiểm tra artifact đã xuất hiện ở repository.

Việc chia này làm rõ phần nào là tính toán và phần nào là side effect. Đồng thời, task publish có thể phụ thuộc vào artifact đã được xác minh.

## 15. Đừng để build model trở thành một ngôn ngữ lập trình thứ hai

DSL có thể bị lạm dụng bằng cách tạo nhiều lớp abstraction, nested configuration hoặc expression khó hiểu. Khi một thuật toán cần hàng loạt biến tạm, vòng lặp và nhánh, việc nhồi tất cả vào build script không làm nó khai báo hơn; chỉ khiến khó đọc và khó test hơn.

Các dấu hiệu nên tách implementation:

- Build script có hàm dài xử lý chuỗi hoặc file.
- Nhiều module copy cùng một đoạn logic.
- Logic cần unit test độc lập.
- Việc evaluate cấu hình tạo network/file side effect.
- Task phụ thuộc vào biến global hoặc thứ tự execution ngầm.
- DSL phải dùng trick để biểu diễn vòng lặp/branch phức tạp.
- Người đọc không phân biệt được cấu hình với hành động.

Ngược lại, cũng không nên tạo plugin cho một task đơn giản chỉ có một input và một output nếu build tool đã có task type phù hợp. Abstraction nên giảm sự lặp lại hoặc làm rõ hợp đồng.

## 16. Dependency resolution là bài toán constraint

Khi nhiều module yêu cầu các version khác nhau của cùng một thư viện, resolver cần tìm tập version thỏa các constraint và quy tắc của ecosystem.

Ví dụ:

~~~text
service-a -> json-core >= 2.2
service-b -> json-core strictly 2.4
adapter  -> json-core < 3.0
~~~

Một resolver có thể tìm version 2.4 nếu các constraint tương thích. Nếu một module yêu cầu strictly 2.1, graph có thể xung đột và build phải báo lỗi hoặc áp dụng policy được định nghĩa.

Không nên giải quyết xung đột bằng cách tùy tiện xóa dependency khỏi classpath. Hãy xem dependency insight/tree, xác định ai yêu cầu version nào, rồi dùng platform, constraint, exclusion hoặc upgrade có chủ đích.

### Dependency graph không phải chỉ là danh sách thư viện

Một artifact có thể có:

- Dependencies bắc cầu.
- Variants cho compile/runtime hoặc platform.
- Attributes như target JVM, usage, category hoặc capability.
- Metadata về version và compatibility.
- Artifact transform.

Resolver chọn variant phù hợp theo attributes và constraints. Đây là phần nên để build system thực hiện; người phát triển khai báo yêu cầu và kiểm tra kết quả resolve.

### Khóa và xác minh dependency

Để build có thể tái lập:

- Khóa version đã resolve khi phù hợp.
- Dùng repository được kiểm soát.
- Xác minh checksum/signature hoặc dependency verification metadata.
- Tránh version động như latest trong build cần reproducibility.
- Ghi nhận toolchain và plugin version.
- Quản lý cập nhật dependency qua quy trình có review.

## 17. Kiểm thử ranh giới giữa mô hình và thuật toán

Không chỉ test task action. Cần kiểm tra cả build model có nối đúng inputs, outputs và dependencies hay không.

### Unit test cho thuật toán

Generator, parser, formatter hoặc validator nên có unit test:

- Input hợp lệ và không hợp lệ.
- Giá trị biên và file rỗng.
- Thứ tự output có ổn định.
- Nội dung output đúng.
- Không ghi ngoài output directory.
- Không sửa input.

Unit test giúp kiểm tra logic mà không cần khởi chạy toàn bộ build.

### Functional test cho task/plugin

Tạo một project mẫu tạm thời, chạy build tool và kiểm tra:

- Task được đăng ký đúng.
- Inputs/outputs được nhận diện.
- Producer-consumer dependency được nối.
- Task chạy khi input thay đổi.
- Task được bỏ qua khi không có thay đổi.
- Output được tạo ở đúng vị trí.
- Task thất bại với diagnostic rõ khi input lỗi.

Với Gradle, Gradle TestKit thường được dùng để kiểm thử plugin/build logic trong một project sample. Với Maven, có thể dùng plugin testing harness hoặc integration test project. Với Bazel, có thể test rule bằng analysis/execution tests theo hệ sinh thái tương ứng.

### Kiểm thử incremental và cache

Một ma trận hữu ích:

| Thay đổi | Kỳ vọng |
|---|---|
| Không đổi input | Task có thể up-to-date/cache hit |
| Sửa source | Task tiêu thụ source phải chạy lại |
| Sửa generator option | Output liên quan phải được tạo lại |
| Đổi toolchain | Task phụ thuộc toolchain phải invalidated |
| Xóa input | Output cũ không còn hợp lệ phải được dọn hoặc tái tạo |
| Đổi dependency classpath | Compile/test task phù hợp phải chạy lại |
| Chạy trên máy sạch | Không cần file ẩn trên máy developer |
| Chạy song song | Không có hai task ghi cùng output không được đồng bộ |

### Kiểm thử failure và retry

Mô phỏng:

- Network unavailable khi resolve dependency.
- Generator exit code khác 0.
- Disk full hoặc output path không ghi được.
- Một dependency bị thiếu.
- Publish timeout sau khi server có thể đã nhận artifact.
- Task bị hủy giữa chừng.

Kiểm tra build dừng ở trạng thái dễ hiểu, output dở dang không bị coi là thành công và retry không tạo artifact trùng hoặc side effect không mong muốn.

## 18. Quy trình ra quyết định khi thiết kế một build step

Với mỗi bước mới, hãy đi qua các câu hỏi:

1. **Kết quả mong muốn là gì?** File, artifact, validation result, message hay thay đổi bên ngoài?
2. **Inputs thực sự là gì?** File, classpath, version, toolchain, option, environment hay dữ liệu remote?
3. **Output nào do bước này sở hữu?** Có thể khai báo đường dẫn hoặc artifact ổn định không?
4. **Quan hệ với bước khác là gì?** Data dependency, ordering constraint hay finalizer?
5. **Engine có thể lập kế hoạch phần nào?** Có thể khai báo graph, constraint, variant hoặc lifecycle không?
6. **Thuật toán nào cần viết?** Có thể đóng gói thành function, task type, plugin hoặc executable riêng không?
7. **Có side effect nào?** Có idempotent, retry-safe và cache-safe không?
8. **Điều gì làm output thay đổi?** Có được đưa vào fingerprint/cache key không?
9. **Chạy song song và trên máy sạch có an toàn không?**
10. **Test nào chứng minh mô hình và thuật toán cùng đúng?**

Nếu chưa xác định được inputs/outputs, chưa nên bật incremental build hoặc remote cache. Nếu không thể xác định thứ tự phụ thuộc, hãy làm rõ contract giữa các task trước khi thêm workaround về thứ tự.

## 19. Các lỗi thiết kế thường gặp

**Khai báo mustRunAfter thay cho dependency dữ liệu.** Task consumer có thể chạy mà producer không được đưa vào graph. Dùng dependency khi output producer là yêu cầu thật.

**Gọi task khác trực tiếp bên trong task action.** Điều này tạo execution flow ẩn và làm build engine không nhìn thấy graph đầy đủ. Hãy nối task bằng provider/dependency API.

**Đọc environment hoặc file ngoài inputs.** Task có thể được coi là up-to-date dù kết quả lẽ ra phải đổi. Khai báo input hoặc loại bỏ phụ thuộc ẩn.

**Ghi nhiều task vào cùng output.** Có thể gây race, output bị ghi đè và cache không xác định. Mỗi task cần quyền sở hữu output rõ.

**Đặt network call trong configuration phase.** Làm cấu hình chậm, khó offline và có thể chạy khi task không được yêu cầu. Chuyển sang dependency resolution hoặc task execution phù hợp.

**Dùng cache cho publish/deploy.** Cache có thể bỏ qua side effect cần xảy ra. Tách artifact creation khỏi publication/deployment.

**Đưa thuật toán lớn vào DSL.** Làm build script khó đọc, khó test và phụ thuộc framework quá sâu. Chuyển thuật toán sang code riêng, giữ declaration làm hợp đồng.

**Tự viết dependency resolver.** Dễ bỏ sót version conflict, variants, metadata và transitive dependencies. Dùng resolver của build tool với constraints rõ ràng.

**Tưởng rằng build chạy thành công là build reproducible.** Build có thể thành công trên máy hiện tại nhờ cache, file ẩn hoặc tool cài sẵn. Kiểm thử máy sạch và môi trường được kiểm soát.

## 20. Checklist chọn mô hình và thuật toán

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| Có quan hệ phụ thuộc rõ giữa task/artifact? | Khai báo dependency graph |
| Inputs và outputs có thể liệt kê? | Khai báo task properties |
| Quy tắc là constraint/version/scope? | Dùng dependency model hoặc DSL |
| Engine có thể cache hoặc chạy song song? | Giữ task action thuần và hợp đồng đầy đủ |
| Cần parse/transform/tính toán phức tạp? | Viết thuật toán riêng |
| Logic được nhiều module dùng? | Đóng gói task type/plugin |
| Có side effect ngoài file? | Tách task và quy định idempotency/retry |
| Kết quả phụ thuộc môi trường? | Cố định hoặc khai báo môi trường đó |
| Task đọc/ghi file khác task? | Nối producer/consumer bằng API build tool |
| Không chắc thứ tự hoặc cache đúng? | Viết functional/incremental test trước khi tối ưu |

## 21. Tự kiểm tra mức độ hiểu

1. Phân biệt “task nào cần chạy” với “thuật toán bên trong task chạy ra sao”.
2. Vì sao build engine cần biết inputs và outputs thay vì chỉ biết một shell command?
3. Khi nào dependsOn phù hợp hơn mustRunAfter?
4. Dependency version constraint khác với thuật toán resolver như thế nào?
5. Vì sao custom generator nên khai báo schema, options và output directory?
6. Configuration phase của Gradle khác execution phase ở điểm nào?
7. Vì sao một task gọi network hoặc đọc file ẩn có thể phá incremental build/cache?
8. Khi nào nên tạo custom task type hoặc plugin thay vì viết nhiều dòng doLast?
9. Vì sao publish/deploy không nên được cache giống task compile thuần?
10. Cần những test nào để chứng minh mô hình khai báo và thuật toán cùng đúng?

Build tốt mô tả rõ quan hệ, ràng buộc, inputs và outputs để engine có thể lập kế hoạch. Thuật toán được giữ trong task implementation có hợp đồng cụ thể, kiểm thử độc lập và side effect được kiểm soát. Hãy khai báo những gì engine cần biết, viết tường minh những gì thực sự là phép tính hoặc thao tác, rồi kiểm tra rằng hai phần kết hợp thành một build xác định, tái lập và an toàn khi chạy song song.
