# Mô tả sản phẩm đầu ra, đầu vào và quan hệ phụ thuộc khi dựng dự án

Một hệ thống build nhận mã nguồn, tài nguyên, công cụ và cấu hình rồi tạo ra sản phẩm như class file, thư viện, gói ứng dụng hoặc image triển khai. Khi dự án lớn dần, việc liệt kê các lệnh cần chạy theo thứ tự không còn đủ rõ ràng. Ta cần mô tả **đầu vào**, **đầu ra** và **quan hệ phụ thuộc** để build engine xác định công việc nào cần thực hiện, công việc nào có thể chạy song song và kết quả nào có thể được tái sử dụng.

Đây là cách nhìn khai báo về build: mô tả trạng thái hoặc sản phẩm cần có cùng các quan hệ cần thiết để tạo ra chúng. Gradle biểu diễn rõ task graph; Maven tổ chức việc thực thi qua lifecycle, phase, plugin và goal. Cả hai đều dựa trên mô tả dự án và dependency để điều phối quá trình dựng.

Một khai báo build tốt giúp hệ thống trả lời được: sản phẩm này được tạo từ những gì, thay đổi đầu vào nào làm nó cần dựng lại, phụ thuộc nào phải có trước, và kết quả có thể tái lập hoặc dùng lại an toàn trong điều kiện nào.

## 1. Build là quá trình biến đổi đầu vào thành sản phẩm

Xét một ứng dụng Java đơn giản. Để tạo file JAR, build cần:

- Mã nguồn Java.
- Tài nguyên như file cấu hình hoặc template.
- JDK và compiler tương thích.
- Các thư viện mà mã nguồn sử dụng.
- Cấu hình compiler, encoding và phiên bản ngôn ngữ.
- Các bước biên dịch, xử lý tài nguyên, kiểm thử và đóng gói.

Đầu ra có thể gồm class file, test report và JAR. Có thể mô tả quá trình ở mức khái niệm:

```text
Java source + dependencies + compiler options
                    |
                    v
                Compile
                    |
                    v
                 Classes
                    |
          +---------+---------+
          |                   |
          v                   v
       Unit tests          Package JAR
          |                   |
          v                   v
       Test report        Application artifact
```

Sơ đồ cho thấy một sản phẩm có thể phụ thuộc vào nhiều đầu vào, còn một đầu ra trung gian có thể được nhiều công việc phía sau sử dụng.

### 1.1. Đầu vào (inputs)

Đầu vào của một công việc build có thể là:

- File nguồn và file tài nguyên.
- Dependency đã được phân giải.
- File cấu hình hoặc schema.
- Phiên bản compiler, JDK hoặc công cụ sinh mã.
- Tham số build như target platform, feature flag hoặc encoding.
- Biến môi trường nếu chúng thật sự ảnh hưởng đến kết quả.
- Dữ liệu được sinh bởi task trước đó.

Một đầu vào quan trọng cần được khai báo hoặc được build tool quản lý để engine biết khi nào kết quả cũ không còn hợp lệ.

### 1.2. Đầu ra (outputs)

Đầu ra là sản phẩm mà công việc tạo ra, ví dụ:

- Class file trong `build/classes` hoặc `target/classes`.
- File JAR/WAR.
- Tài liệu API hoặc mã nguồn được sinh.
- Báo cáo kiểm thử.
- File nén, gói cài đặt hoặc container image.

Đầu ra cần có vị trí và chủ sở hữu rõ ràng. Nếu hai task cùng ghi vào một file mà không có quan hệ phối hợp, build có thể bị race condition hoặc tạo kết quả phụ thuộc thứ tự chạy.

### 1.3. Quan hệ phụ thuộc

Nếu task B cần đầu ra của task A, B phụ thuộc A. Build engine có thể suy ra rằng A phải hoàn tất trước khi B sử dụng sản phẩm đó.

```text
compileJava -----> processResources
      \                 /
       \               /
        +-----> classes
                  |
                  v
                jar
```

Quan hệ phụ thuộc biểu đạt yêu cầu dữ liệu hoặc công việc cần có. Nó không nhất thiết có nghĩa mọi task được chạy theo đúng thứ tự dòng khai báo trong file build.

## 2. Task và artifact là hai khái niệm khác nhau

**Task** là một đơn vị công việc trong quá trình build: biên dịch, kiểm thử, tạo tài liệu hoặc đóng gói. **Artifact** là sản phẩm được tạo ra hoặc được cung cấp để task khác sử dụng: JAR, class file, metadata hoặc gói phân phối.

Ví dụ:

| Thành phần | Loại | Ví dụ |
| --- | --- | --- |
| `compileJava` | Task | Biên dịch file Java thành class file. |
| `test` | Task | Chạy bộ kiểm thử. |
| `jar` | Task | Đóng gói class và resource thành JAR. |
| `library-1.2.0.jar` | Artifact | Thư viện đã được đóng gói. |
| `test-results.xml` | Artifact/output | Báo cáo kết quả kiểm thử. |

Một task có thể tạo nhiều artifact; một artifact có thể là đầu vào cho nhiều task khác. Khi mô hình hóa, cần chỉ ra mối quan hệ giữa task và sản phẩm thay vì chỉ đặt tên một chuỗi lệnh.

## 3. Đồ thị phụ thuộc (dependency graph)

Build engine thường biểu diễn các công việc và quan hệ phụ thuộc thành một đồ thị có hướng. Một node là task hoặc mục tiêu công việc; một cạnh A → B thể hiện B cần A hoàn tất trước.

Đối với các task phụ thuộc thông thường, đồ thị phải không có chu trình (*directed acyclic graph*, DAG). Nếu A cần B, B cần C và C lại cần A, không có thứ tự thực thi hợp lệ.

```mermaid
flowchart TD
    S[Source files] --> C[Compile]
    D[Dependencies] --> C
    C --> T[Test]
    C --> P[Package]
    R[Resources] --> P
    P --> I[Integration test]
    T --> V[Verification]
    I --> V
```

Task `Compile` chỉ có thể bắt đầu khi source và dependencies cần thiết đã sẵn sàng. `Test` và `Package` có thể chạy song song nếu không có thêm quan hệ phụ thuộc hoặc tranh chấp tài nguyên. `Verification` chờ các đầu ra kiểm tra cần thiết.

### 3.1. Build engine chọn thứ tự khả thi

Đồ thị cho biết những ràng buộc thứ tự bắt buộc. Engine có quyền chọn một thứ tự thực thi hợp lệ và có thể chạy các node độc lập song song.

Do đó, không nên dựa vào thứ tự khai báo task hoặc thứ tự xuất hiện trong file cấu hình để ngầm điều phối công việc. Hãy khai báo dependency hoặc ordering constraint phù hợp với quan hệ thật.

### 3.2. Build chỉ cần thực hiện phần đồ thị liên quan

Khi yêu cầu một task đích, engine thường chỉ lập kế hoạch cho task đó và các dependency cần thiết. Ví dụ, yêu cầu chạy task đóng gói có thể kéo theo biên dịch và xử lý resource nhưng không nhất thiết chạy mọi task kiểm thử độc lập, trừ khi task đích hoặc lifecycle được cấu hình phụ thuộc chúng.

Điều này giúp build lớn không phải thực hiện toàn bộ công việc mỗi lần. Nó cũng có nghĩa tên task đích và quan hệ phụ thuộc của nó phải phản ánh đúng yêu cầu sản phẩm.

### 3.3. Chu trình phụ thuộc là lỗi mô hình

Ví dụ:

```text
generateSources -> compileJava
compileJava     -> generateSources
```

`generateSources` cần class đã biên dịch, trong khi `compileJava` cần source được sinh. Nếu không có một giai đoạn trung gian độc lập, đồ thị bị chu trình.

Hướng xử lý thường là tách công việc thành các giai đoạn có đầu vào/đầu ra rõ ràng, hoặc sửa dependency để biểu diễn đúng luồng dữ liệu. Không nên thêm ordering rule tùy tiện để che một chu trình dữ liệu thực.

## 4. Mô tả task bằng inputs và outputs trong Gradle

Gradle là ví dụ rõ về task model khai báo. Task có thể khai báo file đầu vào, file đầu ra và các thuộc tính ảnh hưởng kết quả. Gradle dùng thông tin này để xác định task có cần chạy lại hay có thể dùng kết quả trước.

Ví dụ Kotlin DSL minh họa một task tạo file tổng hợp:

```kotlin
abstract class CreateSummary : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun create() {
        val content = sourceFiles.files
            .sortedBy { it.name }
            .joinToString("\n") { it.readText() }

        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText("# ${title.get()}\n$content")
        }
    }
}

tasks.register<CreateSummary>("createSummary") {
    sourceFiles.from(fileTree("src/docs") { include("**/*.md") })
    title.set("Project documentation")
    outputFile.set(layout.buildDirectory.file("reports/summary.md"))
}
```

Đây là ví dụ rút gọn về khai báo input/output. Trong dự án thật, task nên dùng các API Gradle phù hợp, khai báo đầy đủ mọi thuộc tính ảnh hưởng kết quả và tránh truy cập file ngoài mô hình input/output.

### 4.1. `@Input`, `@InputFiles` và `@OutputFile`

- `@Input` đánh dấu một giá trị scalar hoặc property có ảnh hưởng đến kết quả.
- `@InputFiles` khai báo tập file đầu vào.
- `@InputDirectory` mô tả thư mục đầu vào theo hợp đồng task.
- `@OutputFile` khai báo một file được tạo.
- `@OutputDirectory` khai báo thư mục đầu ra.
- `@Nested` có thể mô tả một object chứa các input property khác.

Gradle cần biết những gì ảnh hưởng đến task. Nếu task đọc thêm một file nhưng không khai báo, thay đổi file đó có thể không làm task được chạy lại như mong đợi.

### 4.2. Input không được khai báo làm kết quả incremental sai

Giả sử task sinh mã đọc `schema.json`, nhưng chỉ khai báo thư mục source Java là input. Khi schema thay đổi, Gradle có thể cho rằng task vẫn up-to-date vì input đã khai báo không đổi.

Hậu quả là output được giữ lại dù đáng lẽ phải sinh lại. Đây là lỗi mô hình hóa dependency, không nhất thiết là lỗi của engine.

Nguyên tắc: mọi dữ liệu có thể làm thay đổi kết quả phải được khai báo như input hoặc được quản lý bằng một cơ chế tương đương mà build tool nhận biết.

### 4.3. Output phải có chủ sở hữu duy nhất hoặc quan hệ phối hợp rõ

Nếu hai task cùng ghi `build/generated/config.json`, engine có thể chạy chúng song song hoặc theo thứ tự không được bảo đảm. Kết quả cuối phụ thuộc vào task nào ghi sau.

Nên cho mỗi task sở hữu output riêng, sau đó dùng task tổng hợp để kết hợp các file. Nếu thật sự cần nhiều task cập nhật cùng một tài nguyên, cần một cơ chế phối hợp được thiết kế rõ ràng.

## 5. Khai báo quan hệ task trong Gradle

Gradle cung cấp các cơ chế khác nhau để biểu đạt dependency và thứ tự.

```kotlin
tasks.register("generateConfig") {
    outputs.file(layout.buildDirectory.file("generated/config.json"))
}

tasks.register("packageApp") {
    dependsOn("generateConfig")
    // Package consumes the generated configuration.
}
```

`dependsOn` nói rằng task đích cần task phụ thuộc hoàn tất trước khi thực hiện. Đây là quan hệ dữ liệu/công việc thực sự.

Một số ordering rule có ý nghĩa khác:

- `mustRunAfter`: nếu cả hai task đều nằm trong execution graph, task hiện tại phải chạy sau task được chỉ định; nó không tự thêm task đó vào graph.
- `shouldRunAfter`: gợi ý thứ tự nếu có thể; không phải dependency bắt buộc.
- `finalizedBy`: khai báo task finalizer được chạy sau task được finalize trong các trường hợp Gradle hỗ trợ.

Không dùng `mustRunAfter` để thay `dependsOn` khi task sau thực sự cần output của task trước. Nếu chỉ có ordering rule, task tạo dữ liệu có thể không được đưa vào graph khi người dùng gọi task tiêu thụ.

### 5.1. Dependency và ordering không giống nhau

Giả sử `test` cần class đã biên dịch. Quan hệ phù hợp là `test` phụ thuộc `classes` hoặc task compile tương ứng. Chỉ khai báo `test.mustRunAfter(compileJava)` không đủ: nếu `compileJava` không có trong graph, Gradle không tự thêm nó chỉ vì ordering rule.

### 5.2. Tránh phụ thuộc vào side effect không được mô tả

Nếu task A tạo file rồi task B đọc file đó, hãy khai báo output của A và input của B theo cách build tool có thể theo dõi. Đừng dựa vào việc A tình cờ chạy trước vì một task khác hoặc vì thứ tự trong file build.

## 6. Dependency của dự án: thư viện và artifact bên ngoài

Build dependency là quan hệ giữa module hiện tại và thư viện hoặc module khác cần để biên dịch, kiểm thử hoặc chạy ứng dụng.

Trong hệ sinh thái Maven, một dependency thường được định danh bằng tọa độ:

```text
groupId:artifactId:version
```

Ví dụ:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>catalog-client</artifactId>
    <version>2.4.1</version>
</dependency>
```

Tọa độ cho biết artifact nào được yêu cầu. Repository cung cấp metadata và file artifact. Build tool giải quyết dependency graph để xác định những module và phiên bản cần có.

### 6.1. Dependency trực tiếp và bắc cầu

Dependency trực tiếp là thư viện được khai báo trong dự án. Dependency bắc cầu (*transitive dependency*) là thư viện mà dependency trực tiếp lại cần.

```text
application
    |
    v
catalog-client
    |
    +----> http-client
    |
    +----> json-library
```

Ứng dụng khai báo `catalog-client`, còn build tool có thể tự giải quyết `http-client` và `json-library` theo metadata của artifact đó.

Dependency bắc cầu giúp tái sử dụng module thuận tiện, nhưng cũng làm graph lớn hơn và có thể xuất hiện xung đột phiên bản. Cần biết dependency nào được đưa vào runtime thực tế, không chỉ đọc những dòng khai báo trực tiếp.

### 6.2. Dependency scope/configuration

Không phải mọi thư viện đều cần ở mọi giai đoạn.

| Nhu cầu | Maven scope thường gặp | Gradle configuration thường gặp |
| --- | --- | --- |
| Biên dịch và runtime | `compile` (legacy; trong Maven hiện đại thường dùng `compile` mặc định) | `implementation` hoặc `api` tùy khả năng lộ kiểu ra API |
| Chỉ cần lúc chạy | `runtime` | `runtimeOnly` |
| Chỉ cần biên dịch | `provided` trong một số môi trường | `compileOnly` |
| Kiểm thử | `test` | `testImplementation`, `testRuntimeOnly` |
| Xử lý annotation | Phụ thuộc cấu hình compiler/plugin | `annotationProcessor` hoặc `testAnnotationProcessor` |

Tên và semantics cụ thể phụ thuộc build tool, plugin và phiên bản. Chọn scope đúng giúp classpath gọn hơn, tránh đưa thư viện test hoặc compile-only vào gói runtime không cần thiết.

### 6.3. `api` và `implementation` trong Gradle

Với Java Library plugin, `api` dùng cho dependency có kiểu cần được consumer nhìn thấy qua API công khai của thư viện. `implementation` dành cho dependency nội bộ triển khai, không cần lộ trên compile classpath của consumer.

Ví dụ:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("org.example:public-model:1.3.0")
    implementation("org.example:internal-engine:4.2.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
```

Nếu một kiểu từ `internal-engine` xuất hiện trong public method signature, dependency có thể cần được chuyển sang `api` hoặc thiết kế API được điều chỉnh. Dùng `implementation` đúng cách giúp tránh truyền dependency nội bộ sang mọi consumer.

## 7. Xung đột phiên bản và quy tắc phân giải dependency

Hai thư viện có thể yêu cầu các phiên bản khác nhau của cùng một dependency bắc cầu.

```text
application
  |
  +--> library-A --> json-core: 2.1
  |
  +--> library-B --> json-core: 2.4
```

Build tool cần chọn phiên bản hoặc báo xung đột tùy quy tắc và cấu hình. Maven có các quy tắc mediation như nearest definition; Gradle có dependency resolution và có thể dùng constraint, platform/BOM hoặc rule để điều khiển lựa chọn.

Không nên chỉ dựa vào việc build thành công để kết luận phiên bản được chọn là phiên bản tương thích về mặt hành vi. Cần kiểm tra dependency tree/insight và chạy test phù hợp.

### 7.1. Dependency management và BOM

Maven `dependencyManagement` cho phép quản lý phiên bản tập trung mà không tự thêm mọi dependency vào classpath. BOM (*Bill of Materials*) cung cấp tập phiên bản đã được phối hợp.

Gradle cũng hỗ trợ platform/BOM và dependency constraints để giữ các module liên quan ở phiên bản tương thích.

Quản lý tập trung giúp giảm tình trạng mỗi module tự chọn phiên bản khác nhau, nhưng vẫn cần cập nhật và kiểm thử theo chu kỳ.

### 7.2. Tránh phiên bản động khi cần build tái lập

Khai báo như `1.+`, `latest.release` hoặc snapshot có thể phân giải ra phiên bản khác theo thời điểm. Điều này khiến cùng một commit có thể build với tập dependency khác nhau vào ngày khác.

Với build phát hành cần tái lập, nên dùng version cụ thể hoặc cơ chế locking/verification phù hợp. Nếu cần cập nhật tự động, hãy để công cụ quản lý dependency update tạo thay đổi có thể review và kiểm thử.

## 8. Maven: lifecycle, phase và goal

Maven tổ chức build bằng lifecycle. Một phase như `compile`, `test`, `package`, `verify` hoặc `install` gọi các goal của plugin đã được gắn vào lifecycle.

Ví dụ:

```xml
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
    </plugins>
</build>
```

Khi gọi phase `package`, Maven chạy các phase trước đó trong lifecycle tương ứng và các goal được gắn vào chúng. Plugin goal thực hiện công việc cụ thể như compile hoặc tạo JAR.

### 8.1. Phase không đồng nghĩa với task Gradle

Phase là một điểm trong lifecycle Maven; goal là công việc của plugin được bind vào phase. Maven thường điều phối theo lifecycle tuyến tính cho một project/module, kết hợp dependency giữa các module trong reactor.

Gradle biểu diễn task graph tổng quát hơn, trong đó task có thể phụ thuộc task khác và engine lập kế hoạch theo DAG. Hai mô hình có điểm chung là mô tả công việc và dependency, nhưng không nên coi phase Maven và task Gradle là cùng một abstraction.

### 8.2. Multi-module Maven

Một project reactor có thể chứa nhiều module. Quan hệ module và dependency giúp Maven xác định thứ tự build phù hợp. Nếu module `web` phụ thuộc module `domain`, reactor có thể build `domain` trước `web`.

Khai báo module trong `<modules>` đưa module vào reactor; dependency giữa module thể hiện quan hệ sử dụng artifact. Hai khái niệm này liên quan nhưng không đồng nghĩa.

## 9. Gradle: configuration, task graph và execution

Gradle có các giai đoạn chính thường được mô tả là initialization, configuration và execution.

- **Initialization:** xác định build và project tham gia.
- **Configuration:** đánh giá build script, cấu hình project/task và xây dựng mô hình thực thi.
- **Execution:** thực hiện các task cần thiết theo graph.

Ví dụ:

```kotlin
plugins {
    java
}

tasks.register("verifyPackage") {
    dependsOn(tasks.named("jar"))
}
```

Khi yêu cầu `verifyPackage`, dependency khiến `jar` được đưa vào graph và chạy trước. Task graph có thể chứa nhiều task khác được plugin hoặc build script thêm vào.

### 9.1. Khai báo task khác với thực hiện ngay

Trong Gradle, `tasks.register` đăng ký task theo kiểu lazy. `tasks.named` tham chiếu task theo tên mà không nhất thiết buộc cấu hình toàn bộ task ngay tại thời điểm gọi. Cách viết lazy configuration giúp build lớn tránh cấu hình các task không cần thiết.

Không nên thực hiện công việc nặng hoặc side effect trực tiếp khi cấu hình build script. Hãy đặt công việc vào action của task để engine có thể lập kế hoạch và quyết định task có cần chạy hay không.

### 9.2. Configuration avoidance

Các API lazy như `register`, `named`, `configureEach` giúp giảm công việc cấu hình không cần thiết. Việc gọi API eager hoặc truy cập quá nhiều task có thể làm chậm configuration phase, ngay cả khi các task đó không được thực thi.

## 10. Incremental build: chỉ dựng lại khi cần

Build incremental cố gắng tránh thực hiện lại công việc nếu đầu vào không thay đổi và đầu ra vẫn hợp lệ.

Với Gradle, task có thể được xem là up-to-date khi trạng thái input/output được khai báo và so sánh cho thấy không có thay đổi liên quan. Với Maven, nhiều plugin có cơ chế incremental riêng; mức độ theo dõi không đồng nhất cho mọi goal.

Ví dụ:

```text
Lần build 1:
  source A.java thay đổi -> compileJava chạy
  jar phụ thuộc classes -> jar chạy

Lần build 2:
  không có input thay đổi -> task phù hợp có thể UP-TO-DATE

Lần build 3:
  source A.java thay đổi -> compileJava và task phụ thuộc cần chạy lại
```

### 10.1. Khai báo đầy đủ input/output

Để incremental build đúng, task phải mô tả mọi đầu vào ảnh hưởng kết quả và những đầu ra do nó sở hữu. Thiếu input có thể làm output cũ được tái sử dụng sai; thiếu output khiến engine không thể quản lý trạng thái task đầy đủ.

### 10.2. Tránh output không xác định

Task tạo file có thể bị ảnh hưởng bởi:

- Timestamp hiện tại.
- Thứ tự duyệt file không ổn định.
- Locale hoặc timezone của máy build.
- Đường dẫn tuyệt đối của workspace.
- Biến môi trường không được khai báo.
- Phiên bản tool khác nhau.

Nếu các yếu tố này ảnh hưởng kết quả nhưng không được mô hình hóa, build có thể không tái lập hoặc cache hit sai.

## 11. Build cache và khả năng tái sử dụng kết quả

Build cache cho phép tái sử dụng output của task nếu build tool xác định task có cùng inputs và cấu hình liên quan với một lần thực thi đã lưu.

Điều này khác với up-to-date check cục bộ:

- **Up-to-date:** output hiện có trong workspace được xem là còn hợp lệ.
- **Build cache hit:** output có thể được lấy từ cache thay vì chạy lại task.

### 11.1. Task cacheable phải xác định được đầu vào và đầu ra

Task không nên phụ thuộc vào trạng thái ẩn như file ngoài workspace, biến môi trường không khai báo hoặc dịch vụ từ xa thay đổi mà engine không biết. Nếu kết quả phụ thuộc những yếu tố đó, cần khai báo chúng hoặc không bật cache cho task.

### 11.2. Path sensitivity và tính di động

Nếu nội dung output không phụ thuộc vị trí tuyệt đối của file input, có thể dùng path sensitivity phù hợp để cache không bị vô hiệu hóa chỉ vì workspace ở đường dẫn khác. Nhưng nếu đường dẫn thật sự ảnh hưởng nội dung output, phải mô hình hóa điều đó; không khai báo sensitivity quá rộng để ép cache hit.

### 11.3. Cache không thay thế kiểm tra tính đúng

Cache chỉ an toàn khi key/identity phản ánh đủ đầu vào và task tuân thủ hợp đồng. Một task khai báo thiếu input có thể nhận cache hit cho kết quả không còn đúng. Vì vậy, cần kiểm thử task với input thay đổi, chạy sạch và so sánh output.

## 12. Build tái lập (reproducible builds)

Một build tái lập là build mà cùng source, dependency và môi trường được kiểm soát tạo ra kết quả tương đương theo tiêu chí đã xác định; với reproducible artifact nghiêm ngặt, byte output cũng phải giống nhau.

Các yếu tố cần kiểm soát:

- Phiên bản JDK, compiler, build tool và plugin.
- Dependency được khóa hoặc phân giải xác định.
- Locale, timezone và encoding.
- Timestamp trong archive hoặc metadata.
- Thứ tự file và thứ tự phần tử khi đóng gói.
- Biến môi trường và tham số build.
- Công cụ sinh mã và dữ liệu đầu vào bên ngoài.

### 12.1. Dependency locking

Dependency locking ghi nhận phiên bản thực tế được phân giải để lần build sau dùng cùng lựa chọn, thay vì giải quyết lại theo trạng thái repository mới nhất.

Gradle hỗ trợ dependency locking theo configuration. Các hệ thống Maven thường dùng version cụ thể, BOM, enforcer rules hoặc công cụ bổ trợ để kiểm soát phiên bản. Cơ chế cụ thể phụ thuộc hệ sinh thái.

### 12.2. Dependency verification và checksum

Locking xác định phiên bản; verification có thể xác minh artifact tải về đúng checksum hoặc chữ ký đã tin cậy. Hai mục tiêu khác nhau:

- Locking: chọn đúng phiên bản mong muốn.
- Verification: kiểm tra nội dung artifact có khớp thông tin tin cậy.

Điều này giúp giảm rủi ro artifact bị thay đổi hoặc repository cung cấp nội dung không mong đợi.

### 12.3. Toolchain

Khai báo Java toolchain giúp build yêu cầu một phiên bản JDK cụ thể thay vì phụ thuộc JDK mặc định trên máy người chạy. Tuy nhiên, cần quản lý cách cài đặt/tải toolchain, vendor, patch level và môi trường CI nếu byte reproducibility là yêu cầu.

## 13. Build nhiều module và quan hệ giữa các sản phẩm

Một dự án có thể gồm nhiều module:

```text
application
    |
    +----> service
    |          |
    |          +----> domain
    |
    +----> adapter
               |
               +----> domain
```

`domain` là module được `service` và `adapter` sử dụng. `application` phụ thuộc vào các module cần để đóng gói sản phẩm cuối.

Một dependency graph module tốt thường hướng theo kiến trúc: module lõi không phụ thuộc ngược vào module triển khai bên ngoài. Nếu xuất hiện chu trình module, có thể cần tách interface, chuyển abstraction sang module trung tâm hoặc xem lại ranh giới trách nhiệm.

### 13.1. Module inclusion và module dependency

Trong build nhiều module, cần phân biệt:

- **Inclusion:** module nào thuộc build hiện tại.
- **Dependency:** module nào cần artifact của module khác.
- **Task dependency:** task nào cần output của task nào.

Một module có thể được include nhưng không phải dependency của task đang chạy. Một task có thể phụ thuộc task khác trong cùng module mà không tạo dependency giữa hai module ở mức API.

## 14. Dependency graph cũng là một phần của chuỗi cung ứng phần mềm

Thư viện bên ngoài ảnh hưởng trực tiếp đến mã được biên dịch và chạy. Dependency graph vì thế liên quan đến bảo mật và khả năng duy trì.

Nên:

- Dùng repository đáng tin cậy và tránh repository không rõ nguồn gốc.
- Pin hoặc lock phiên bản theo chính sách.
- Kiểm tra checksum/chữ ký khi phù hợp.
- Theo dõi dependency bắc cầu, không chỉ dependency trực tiếp.
- Quét lỗ hổng và license theo yêu cầu tổ chức.
- Cập nhật dependency có review, test và changelog.
- Tránh tải script hoặc plugin tùy tiện trong build vì build script có thể thực thi mã trên máy/CI.

Không nên coi dependency resolution chỉ là tải một file JAR. Build tool đang xác định tập mã sẽ được đưa vào quá trình build hoặc runtime.

## 15. Chẩn đoán build graph và dependency

Khi build chạy sai thứ tự, bỏ qua task hoặc dùng phiên bản thư viện bất ngờ, hãy kiểm tra mô hình trước khi thêm lệnh thủ công.

### 15.1. Task không chạy

Các khả năng:

- Task không nằm trong graph của task đích.
- Chỉ có ordering rule nhưng không có dependency.
- Task được cấu hình nhưng không được yêu cầu.
- Task bị bỏ qua do điều kiện hoặc trạng thái up-to-date.
- Plugin chưa đăng ký task như mong đợi.

### 15.2. Task chạy lại quá nhiều

Các khả năng:

- Input thay đổi liên tục hoặc được khai báo không ổn định.
- Output không được khai báo đúng.
- Task ghi timestamp hoặc dữ liệu biến động.
- Path sensitivity làm cache miss khi workspace đổi vị trí.
- Task không phù hợp để incremental hoặc cacheable.

### 15.3. Dependency phiên bản không mong muốn

Kiểm tra dependency tree, resolved configuration, BOM/platform, constraint, exclusion và repository metadata. Đừng đoán chỉ từ file khai báo trực tiếp vì phiên bản cuối có thể đến từ dependency bắc cầu hoặc rule resolution.

### 15.4. Chu trình dependency

Tìm đường đi khép kín trong graph. Xác định task nào thật sự cần output của task kia, rồi tách bước hoặc chuyển output trung gian. Một chu trình thường báo hiệu ranh giới sản phẩm hoặc trách nhiệm chưa rõ.

## 16. Ví dụ Maven và Gradle cạnh nhau

### 16.1. Maven: dependency và compiler plugin

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId>
  <artifactId>catalog-app</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>catalog-client</artifactId>
      <version>2.4.1</version>
    </dependency>
  </dependencies>
</project>
```

Maven model mô tả tọa độ dự án, dependency và cấu hình compiler. Lifecycle cùng plugin goal xác định các bước thực hiện khi gọi phase.

### 16.2. Gradle: dependency và task graph

```kotlin
plugins {
    application
}

dependencies {
    implementation("org.example:catalog-client:2.4.1")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}

tasks.register("distributionCheck") {
    dependsOn(tasks.named("installDist"))
}
```

Gradle khai báo dependency theo configuration và task phụ thuộc `installDist`. Engine xây graph cần thiết khi task đích được yêu cầu.

Hai ví dụ không nhằm nói một công cụ tốt hơn công cụ còn lại. Chúng minh họa cách mỗi hệ thống mô tả artifact, dependency và công việc theo abstraction riêng.

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Build là chuỗi lệnh chạy theo thứ tự viết. | Build engine dùng dependency graph và có thể chạy task độc lập song song. |
| `mustRunAfter` tự thêm task trước vào graph. | Nó chỉ ràng buộc thứ tự nếu cả hai task đã có trong graph. |
| Task chỉ cần khai báo output. | Engine cần cả input ảnh hưởng kết quả để xác định khi nào chạy lại/cache an toàn. |
| Build thành công nghĩa là dependency đã đúng phiên bản mong muốn. | Cần xem quy tắc resolution, dependency tree và locking. |
| Dependency trực tiếp là toàn bộ classpath. | Dependency bắc cầu có thể bổ sung nhiều artifact khác. |
| `@Transactional` kiểu annotation cũng có thể thay cho task dependency. | Build dependency là quan hệ giữa công việc/sản phẩm; annotation runtime mô tả chính sách ứng dụng. |
| Cache luôn làm build nhanh và đúng. | Cache chỉ an toàn khi input/output được khai báo đầy đủ và task có thể tái sử dụng. |
| Cùng commit luôn tạo artifact giống nhau. | Toolchain, dependency, timestamp, môi trường và dữ liệu ẩn có thể làm kết quả khác. |
| Module được include đồng nghĩa mọi task của nó đều chạy. | Chỉ phần graph liên quan đến task đích mới cần được thực thi. |

## 18. Quy trình mô hình hóa một build có thể tin cậy

Khi thiết kế hoặc sửa build, hãy đi theo các bước:

1. **Xác định sản phẩm đích:** JAR, WAR, image, tài liệu hay báo cáo nào cần được tạo?
2. **Liệt kê đầu vào:** source, resource, dependency, toolchain, cấu hình và dữ liệu bên ngoài.
3. **Xác định đầu ra từng bước:** file nào do task nào sở hữu?
4. **Mô tả dependency thật:** task nào cần output của task nào; tránh dựa vào thứ tự tình cờ.
5. **Kiểm tra DAG:** phát hiện chu trình và tách bước nếu cần.
6. **Khai báo dependency thư viện:** chọn scope/configuration đúng và hiểu dependency bắc cầu.
7. **Kiểm soát phiên bản:** dùng BOM/constraint/lock theo yêu cầu; xác minh artifact khi cần.
8. **Bật incremental/cache có điều kiện:** bảo đảm input/output đầy đủ và task không có trạng thái ẩn.
9. **Kiểm soát môi trường:** toolchain, locale, timezone, encoding và biến môi trường.
10. **Kiểm tra tính tái lập:** build sạch, build lặp lại và so sánh output theo tiêu chí dự án.
11. **Quan sát graph và dependency resolution:** dùng báo cáo của build tool để giải thích task nào chạy và phiên bản nào được chọn.

## Kết luận

Mô tả đầu vào, đầu ra và quan hệ phụ thuộc biến build thành một mô hình mà engine có thể lập kế hoạch thay vì chỉ là một chuỗi lệnh thủ công. Task graph xác định công việc cần có và ràng buộc thứ tự; dependency graph xác định thư viện và module cần thiết; input/output model cho phép incremental build và cache tái sử dụng kết quả khi điều kiện phù hợp.

Để mô hình đáng tin cậy, cần khai báo đầy đủ mọi yếu tố ảnh hưởng kết quả, tránh output dùng chung không phối hợp, quản lý phiên bản dependency và kiểm soát môi trường build. Gradle thể hiện rõ task graph và input/output, trong khi Maven tổ chức công việc qua lifecycle, phase và plugin goal. Hiểu đúng các abstraction này giúp build nhanh hơn, dễ chẩn đoán hơn và có khả năng tái lập cao hơn.
