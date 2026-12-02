# Cấu hình tương ứng trong công cụ build và IDE

Annotation processing chạy trong lúc biên dịch. Trình biên dịch tìm processor, đưa vào các annotation và element phù hợp, rồi cho phép processor tạo source file, class file, resource hoặc diagnostic. Vì processor là mã được thực thi trong môi trường build, cấu hình cần chỉ rõ processor nào được phép chạy và processor nằm trên classpath hay module path.

**Từ JDK 23, javac không còn tự động quét classpath và chạy mọi processor tìm thấy nếu build không yêu cầu annotation processing một cách tường minh.** JDK 27 giữ quy tắc này. Vì vậy, chỉ thêm JAR của processor vào dependency thông thường không đủ để bảo đảm code được sinh ra. Hãy khai báo processor trong cấu hình riêng của Maven hoặc Gradle, đồng bộ cấu hình đó với IDE và chạy cùng build wrapper trên máy lập trình lẫn CI.

## 1. Phân biệt compile classpath và processor path

Một dự án có thể dùng annotation API trong source code và một processor đọc các annotation đó. Hai loại dependency có mục đích khác nhau:

| Thành phần | Mục đích | Nơi khai báo thường gặp |
|---|---|---|
| Annotation/API | Giúp source code biên dịch được khi tham chiếu annotation hoặc kiểu do thư viện cung cấp | Maven dependency với scope phù hợp; Gradle `compileOnly`, `implementation`, `testCompileOnly` hoặc `testImplementation` |
| Annotation processor | Mã chạy trong compiler để kiểm tra source và sinh thêm source/resource | Maven `annotationProcessorPaths` ở plugin 3.x hoặc dependency type `processor` ở plugin 4.x; Gradle `annotationProcessor` hoặc `testAnnotationProcessor` |
| Runtime library | Kiểu mà code đã biên dịch cần khi chạy | Maven dependency runtime/compile; Gradle `implementation`, `runtimeOnly` hoặc biến thể test |

Một artifact có thể đóng gói cả annotation API lẫn processor. Khi đó vẫn cần khai báo artifact ở hai nơi nếu source tham chiếu annotation nhưng processor phải chạy trong compile:

- Annotation/API ở compile classpath.
- Processor ở processor path.

Không đưa mọi processor vào `implementation` chỉ để compiler nhìn thấy nó. Làm vậy có thể đưa công cụ build vào runtime classpath của ứng dụng, làm tăng bề mặt phụ thuộc và khiến processor được phát hiện ngoài ý muốn.

## 2. Thay đổi quan trọng từ JDK 23

Trước JDK 23, javac mặc định tìm processor qua service provider configuration trên classpath và thực thi processor được phát hiện. Từ JDK 23, annotation processing phải được yêu cầu rõ ràng. JDK 27 mô tả các cách yêu cầu:

- `-processor` chỉ định tên class processor cần chạy.
- `--processor-path` hoặc `-processorpath` chỉ định classpath dành cho processor.
- `--processor-module-path` chỉ định module path dành cho processor.
- `-proc:full` yêu cầu vừa chạy annotation processing vừa biên dịch.
- `-proc:only` chỉ chạy annotation processing, không biên dịch source thành class.
- `-proc:none` tắt annotation processing.

Nếu không truyền `-proc`, javac chỉ chạy annotation processing khi có ít nhất một tùy chọn khác cấu hình rõ việc này. Vì thế, một build có thể vẫn biên dịch bình thường nhưng không sinh code nếu processor chưa được khai báo đúng.

Không nên chỉ đặt `-proc:full` rồi để javac tự quét toàn bộ classpath. Cách đó có thể chạy processor ẩn trong một dependency bắc cầu mà nhóm phát triển không chủ định cho phép. Hãy chỉ định processor cần thiết và đường dẫn riêng của chúng. `-proc:full` hữu ích khi muốn bật rõ chế độ processing, nhưng không thay thế việc kiểm soát danh sách processor.

Ví dụ javac trực tiếp:

~~~bash
javac --release 27 \
  --processor-path path/to/my-processor.jar \
  -processor com.example.codegen.MyProcessor \
  -s build/generated/sources/annotations \
  -d build/classes \
  @sources.txt
~~~

Đường dẫn trong `--processor-path` dùng dấu phân cách theo hệ điều hành. Với processor dạng module, dùng `--processor-module-path`; module processor cần khai báo service provider cho `javax.annotation.processing.Processor`. Khi dùng Maven hoặc Gradle, hãy để build tool sinh các tùy chọn javac tương ứng thay vì tự lặp lại cùng đường dẫn ở nhiều nơi.

## 3. Chọn phiên bản build tool phù hợp với JDK 27

Các phiên bản dưới đây là trạng thái phát hành tại thời điểm biên soạn bài học (29/11/2026). Phiên bản build tool, phiên bản compiler plugin và phiên bản JDK là ba thứ độc lập; không nên suy ra trạng thái ổn định của plugin từ số phiên bản của Maven hoặc Gradle.

| Công cụ | Phiên bản được đối chiếu | Trạng thái | Ghi chú cho annotation processing |
|---|---:|---|---|
| JDK | 27 | Java SE hiện hành trong phạm vi bài | Annotation processing cần được cấu hình tường minh |
| Maven core 3.x | 3.10.2 và 3.9.16 | GA, các dòng Maven 3 được duy trì | Dùng Maven Compiler Plugin 3.x |
| Maven Compiler Plugin 3.x | 3.16.0 | Stable release | Dùng `annotationProcessorPaths` và cấu hình processor cụ thể |
| Maven core 4.x | 4.0.0-rc-7 | Release candidate, chưa GA | Chỉ thử nghiệm trên nhánh riêng và pin wrapper |
| Maven Compiler Plugin 4.x | 4.0.0-beta-5 | Beta, chưa stable; yêu cầu Maven 4.x | Dùng dependency type `processor`, `classpath-processor` hoặc `modular-processor` |
| Gradle | 9.9.3 | Stable release hiện hành | Có cấu hình riêng theo source set; JDK 27 được hỗ trợ từ Gradle 9.8 |

**Khuyến nghị cho build ổn định:** nếu dự án đang dùng Maven 3, giữ Maven Compiler Plugin 3.x stable và khai báo processor bằng `annotationProcessorPaths`. Nếu dự án đã chủ động thử Maven 4, có thể đánh giá plugin 4.x beta trong nhánh thử nghiệm; không coi beta là bản phát hành production tương đương 3.16.0.

Maven 4 giới thiệu các artifact type mới cho processor. `processor` cho phép plugin chọn classpath hoặc module path theo heuristic; lựa chọn này không được bảo đảm luôn đúng. Nếu biết processor thuộc loại nào, dùng `classpath-processor` hoặc `modular-processor` để chỉ định rõ. Maven Compiler Plugin 4.x beta 5 yêu cầu Maven 4.x, không phải plugin có thể thay thế trực tiếp trong Maven 3.

## 4. Maven 3.x với Maven Compiler Plugin 3.x

Trong Maven 3, khai báo processor trong cấu hình của `maven-compiler-plugin`. Ví dụ dưới đây dùng Maven Compiler Plugin 3.16.0, biên dịch bằng JDK 27 và đưa processor vào processor path:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>27</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>example-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Thay tọa độ minh họa bằng artifact processor thực tế và pin đúng phiên bản đã kiểm thử. `annotationProcessorPaths` giới hạn nơi compiler tìm processor. Các dependency bắc cầu cần thiết của processor được giải quyết cùng processor path; có thể khai báo exclusion nếu một dependency bắc cầu không nên được nạp.

Nếu một JAR chứa nhiều processor nhưng chỉ muốn chạy một số class cụ thể, thêm `annotationProcessors`:

~~~xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>com.example</groupId>
            <artifactId>example-processor</artifactId>
            <version>1.2.3</version>
        </path>
    </annotationProcessorPaths>
    <annotationProcessors>
        <annotationProcessor>com.example.codegen.EntityProcessor</annotationProcessor>
        <annotationProcessor>com.example.codegen.MapperProcessor</annotationProcessor>
    </annotationProcessors>
</configuration>
~~~

Khi khai báo `annotationProcessors`, plugin chuyển danh sách class name sang tùy chọn `-processor` của javac. Chỉ dùng tên class thực sự có trong processor artifact. Không thêm tên annotation API vào danh sách này.

### Processor dành riêng cho test

Maven có hai compiler goal mặc định: `compile` cho source production và `testCompile` cho source test. Cả hai goal đều hỗ trợ `annotationProcessorPaths`; test goal cũng có thư mục generated source riêng là `generatedTestSourcesDirectory`.

Nếu cùng một processor cần chạy cho cả main và test, có thể dùng một processor path chung ở cấp plugin. Nếu processor chỉ dành cho test hoặc hai source set cần danh sách khác nhau, cấu hình theo execution `default-compile` và `default-testCompile`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <release>27</release>
    </configuration>
    <executions>
        <execution>
            <id>default-compile</id>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>main-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </execution>
        <execution>
            <id>default-testCompile</id>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.example</groupId>
                        <artifactId>test-processor</artifactId>
                        <version>1.2.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Execution `default-compile` và `default-testCompile` cấu hình hai goal đã được Maven gắn vào lifecycle mặc định. Không thêm một execution testCompile thứ hai với id tùy ý nếu mục đích chỉ là thay cấu hình của goal mặc định, vì điều đó có thể khiến test compiler chạy hai lần.

Nếu processor tạo source cho test, kiểm tra `target/generated-test-sources/test-annotations` sau `mvn test-compile`. Không chuyển generated test source vào `src/test/java` và không commit file sinh ra như source thủ công.

## 5. Maven 4 và Maven Compiler Plugin 4.x

Maven 4 bổ sung artifact type để mô tả rõ dependency là thư viện ứng dụng hay processor:

| Maven dependency type | Vị trí | Cách dùng |
|---|---|---|
| `processor` | Processor classpath hoặc module path do plugin suy luận | Dùng khi chấp nhận heuristic của plugin |
| `classpath-processor` | Processor classpath | Dùng cho processor chạy trên classpath |
| `modular-processor` | Processor module path | Dùng cho processor được đóng gói như module Java |

Ví dụ với processor chạy trên classpath:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>example-processor</artifactId>
        <version>1.2.3</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
~~~

Nếu processor được đóng gói thành Java module và đăng ký service provider trong `module-info.java`, dùng:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>example-processor</artifactId>
    <version>1.2.3</version>
    <type>modular-processor</type>
</dependency>
~~~

Khi chỉ dùng processor trong test compilation, khai báo dependency với `<scope>test</scope>` để không đưa nó vào compile processor path của production:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>test-processor</artifactId>
    <version>1.2.3</version>
    <type>classpath-processor</type>
    <scope>test</scope>
</dependency>
~~~

Maven Compiler Plugin 4.x vẫn hỗ trợ `annotationProcessors`, nhưng `annotationProcessorPaths` và `annotationProcessorPathsUseDepMgmt` đã bị đánh dấu deprecated và được thay bằng dependency type mới. Khi chuyển từ plugin 3.x, không chỉ đổi số phiên bản plugin; cần kiểm tra Maven core, POM dependency type, processor module/classpath, test scope và IDE import.

## 6. Gradle: annotationProcessor và testAnnotationProcessor

Java Plugin của Gradle tạo processor configuration riêng cho từng source set. Với source set mặc định:

- `annotationProcessor` là processor path cho `compileJava` (source production).
- `testAnnotationProcessor` là processor path cho `compileTestJava` (source test).
- Với source set tên `integrationTest`, cấu hình tương ứng là `integrationTestAnnotationProcessor`.

Processor dependency không tự xuất hiện trong compile classpath hoặc runtime classpath. Nếu source code cần tham chiếu annotation API, khai báo API riêng bằng `compileOnly` hoặc `testCompileOnly`.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

dependencies {
    // Annotation API được source production tham chiếu.
    compileOnly("com.example:example-annotations:1.2.3")

    // Processor chỉ chạy trong compileJava.
    annotationProcessor("com.example:example-processor:1.2.3")

    // Annotation API và processor dành riêng cho source test.
    testCompileOnly("com.example:test-annotations:1.2.3")
    testAnnotationProcessor("com.example:test-processor:1.2.3")
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
}
~~~

Ví dụ Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    compileOnly 'com.example:example-annotations:1.2.3'
    annotationProcessor 'com.example:example-processor:1.2.3'

    testCompileOnly 'com.example:test-annotations:1.2.3'
    testAnnotationProcessor 'com.example:test-processor:1.2.3'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
}
~~~

Nếu một artifact chứa cả annotation API và processor, có thể khai báo cùng tọa độ trong `compileOnly` và `annotationProcessor`. Với test, dùng `testCompileOnly` và `testAnnotationProcessor` nếu hai phần cũng nằm trong cùng artifact. Processor không cần xuất hiện trong `implementation` hoặc `testImplementation` trừ khi ứng dụng thực sự dùng chính thư viện đó lúc runtime.

Mỗi source set có `annotationProcessorPath` mặc định trỏ tới configuration có tên `<sourceSetName>AnnotationProcessor`. Nếu tạo source set riêng, hãy khai báo processor đúng configuration của source set đó; không thêm tất cả processor vào `annotationProcessor` rồi hy vọng chúng tự chạy trong mọi compile task.

## 7. Incremental annotation processing trong Gradle

Gradle hỗ trợ incremental annotation processing, nhưng processor phải khai báo và tuân thủ hợp đồng incremental. Nếu processor không opt-in, Gradle có thể phải biên dịch lại toàn bộ source set khi có thay đổi.

Hai loại phổ biến:

| Loại | Đặc điểm | Ví dụ |
|---|---|---|
| `isolating` | Mỗi output phụ thuộc vào một annotated element cùng thông tin có thể truy cập từ element đó | Một entity tạo một repository |
| `aggregating` | Output tổng hợp dữ liệu từ nhiều source element không liên quan trực tiếp | Nhiều service tạo một registry |
| `dynamic` | Processor chỉ quyết định loại incremental sau khi chạy | Khai báo dynamic trong descriptor và công bố loại thực tế bằng supported option theo hợp đồng Gradle |

Processor opt-in bằng file:

~~~text
META-INF/gradle/incremental.annotation.processors
~~~

Nội dung ví dụ:

~~~text
com.example.EntityProcessor,isolating
com.example.ServiceRegistryProcessor,aggregating
~~~

Để Gradle quản lý output đúng cách, processor phải tạo file qua `Filer` API và cung cấp originating element phù hợp. Processor không được tự ghi file ra thư mục tùy ý hoặc phụ thuộc vào compiler-specific API như `com.sun.source.util.Trees` nếu muốn hỗ trợ incremental processing theo cơ chế Gradle. Nếu processor đọc resource ngoài source như file cấu hình, build cần khai báo resource đó là input của compile task.

Gradle ghi generated source trong `build/generated/sources/annotationProcessor/java/main` và các thư mục tương ứng theo source set. Không chỉnh sửa trực tiếp file trong `build/`, không đưa thư mục generated vào VCS và không tự tạo thêm source root nếu Java Plugin đã quản lý nó.

Khi xem log, dùng `./gradlew compileJava --info` để biết processor nào làm mất incremental compilation. Nếu build luôn chạy lại toàn bộ source, kiểm tra metadata incremental của processor, cách dùng `Filer`, originating element và việc compile task có đang dùng custom `executable` hoặc `javaHome` thay cho toolchain hay không.

## 8. Cấu hình tùy chọn của processor

Processor có thể nhận option riêng qua `-Akey=value`. Ví dụ:

~~~text
-Amapper.defaultComponentModel=spring
-Amapper.suppressGeneratorTimestamp=true
~~~

Trong Maven, truyền option qua `compilerArgs`:

~~~xml
<configuration>
    <compilerArgs>
        <arg>-Amapper.defaultComponentModel=spring</arg>
        <arg>-Amapper.suppressGeneratorTimestamp=true</arg>
    </compilerArgs>
</configuration>
~~~

Trong Gradle:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add(
        "-Amapper.defaultComponentModel=spring"
    )
}
~~~

Các option là hợp đồng riêng của processor, không phải tùy chọn javac chung. Kiểm tra tên option và giá trị hợp lệ trong tài liệu của processor; không truyền một option cho tất cả compiler task nếu chỉ một source set cần nó.

## 9. IDE: giữ cấu hình đồng nhất với build

IDE có thể dùng compiler riêng để hiển thị generated code khi gõ, nhưng build chính thức nên lấy processor path và option từ Maven hoặc Gradle. Nếu IDE tự khai báo một processor path khác với build file, code có thể biên dịch trong editor nhưng thất bại ở CI hoặc ngược lại.

### IntelliJ IDEA

IntelliJ IDEA 2026.3 có trang cấu hình tại:

`Settings > Build, Execution, Deployment > Compiler > Annotation Processors`

Khi import Maven hoặc Gradle project có khai báo processor trong build script, IntelliJ IDEA tự bật annotation processing và lấy processor path từ cấu hình build. Chỉ dùng cấu hình profile thủ công khi processor nằm ngoài dependency model của dự án hoặc cần cấu hình IDE riêng.

Với Gradle project, nên chọn Gradle làm nơi thực thi build và run:

`Settings > Build, Execution, Deployment > Build Tools > Gradle`

Đặt `Build and run using` thành `Gradle`. Nếu chọn IntelliJ IDEA compiler, một số bước xử lý của Gradle có thể không được thực hiện giống build thật, dẫn đến generated source hoặc task phụ không đồng nhất.

Sau khi thay đổi POM hoặc Gradle script, reimport/sync project trước khi đánh giá lỗi generated code. Đường dẫn processor hiển thị trong Annotation Processors settings cần khớp dependency đã khai báo trong build.

### Eclipse IDE

Với Java project dùng JDT compiler trực tiếp:

1. Mở `Project > Properties > Java Compiler > Annotation Processing`.
2. Bật `Enable project specific settings` và `Enable annotation processing`.
3. Mở `Factory Path`, bật project-specific settings và thêm processor JAR cần thiết.
4. Chọn generated source directory riêng, chỉ dùng cho file do processor tạo.

`Enable processing in editor` cho phép processor chạy khi sửa code để hiển thị diagnostic ngay trong editor. Nếu processor chậm, tắt lựa chọn này; processor vẫn chạy khi build project.

Khả năng chạy trong editor phụ thuộc loại processor và hỗ trợ của JDT; một số processor chỉ chạy trong lúc build. Không dùng việc editor chưa sinh code ngay khi gõ làm bằng chứng rằng processor path của Maven hoặc Gradle bị sai.

Với Maven project, dùng tích hợp m2e-apt hoặc cơ chế tự cấu hình annotation processing từ Maven nếu phiên bản Eclipse đang dùng hỗ trợ. Với Gradle project dùng Buildship, sau khi đổi dependency trong build script, chọn `Gradle > Refresh Gradle Project`. Không duy trì Factory Path thủ công khác với processor path trong POM hoặc Gradle nếu không có lý do cụ thể.

### Visual Studio Code

Với Java extension, project import từ Gradle có tùy chọn:

~~~json
{
    "java.import.gradle.annotationProcessing.enabled": true
}
~~~

Tùy chọn này bật annotation processing cho Gradle project và giao việc xử lý cho JDT APT. Sau khi đổi `annotationProcessor` hoặc `testAnnotationProcessor`, refresh/reimport Gradle project để extension đọc lại model. Với Maven, giữ POM là nguồn cấu hình và reload Maven project.

## 10. Đồng bộ local và CI

Build phải cho cùng một kết quả khi chạy từ terminal của lập trình viên, IDE và CI. Hãy thống nhất tối thiểu bốn yếu tố:

1. **JDK dùng để chạy build và JDK dùng để biên dịch.** Chọn JDK 27 cho toolchain/compiler nếu dự án cần Java 27. Phân biệt JDK chạy Maven/Gradle daemon với JDK mà compiler task sử dụng.
2. **Build tool và compiler plugin.** Pin Maven Wrapper hoặc Gradle Wrapper; pin `maven-compiler-plugin` trong POM hoặc plugin version trong build logic.
3. **Processor và dependency bắc cầu.** Pin version processor, annotation API và runtime library cần thiết; không dùng version range hoặc `LATEST`.
4. **Processor options và source set.** Giữ cùng danh sách processor, module/classpath, option `-A...`, generated source behavior và test processor giữa local và CI.

Với Maven, commit wrapper và chạy:

~~~bash
./mvnw -B -ntp clean verify
~~~

`.mvn/wrapper/maven-wrapper.properties` pin phiên bản Maven distribution. Nếu dùng Maven 3 stable, pin cả compiler plugin 3.x. Nếu thử Maven 4 RC và compiler plugin 4.x beta, wrapper phải pin đúng Maven 4 RC tương thích; không để máy developer dùng Maven 3 cài toàn cục trong khi CI chạy Maven 4.

Với Gradle, commit wrapper và chạy:

~~~bash
./gradlew --no-daemon clean check
~~~

`gradle/wrapper/gradle-wrapper.properties` pin distribution Gradle. Gradle 9.8 bổ sung hỗ trợ JDK 27 cho cả daemon và Java toolchain; Gradle 9.9.3 là bản stable hiện hành tại thời điểm biên soạn. Dùng toolchain trong build script để compile không phụ thuộc JDK mặc định trên PATH.

CI nên chọn đúng JDK 27, chạy wrapper từ repository và không bỏ qua test compilation. Ví dụ, chỉ chạy `compileJava` không xác nhận processor dành riêng cho test; hãy chạy `test` hoặc `check` để thực thi cả `compileTestJava` và test task. Trong Maven, `verify` đi qua `test-compile` và `test`; trong Gradle, `check` phụ thuộc vào `test`.

Generated sources nên nằm trong thư mục build như `target/generated-sources/annotations`, `target/generated-test-sources/test-annotations` hoặc `build/generated/sources/annotationProcessor/...`. Các thư mục này phải được clean và tái tạo từ đầu trên CI. Không commit generated file như nguồn chính thức trừ khi dự án có một quy trình phát hành yêu cầu cụ thể.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Annotation có trong source nhưng không sinh code | JDK 23+ không tự chạy processor khi chưa cấu hình | Kiểm tra `annotationProcessorPaths`, processor dependency type hoặc Gradle `annotationProcessor` |
| Terminal build được nhưng IDE báo không tìm thấy generated type | IDE chưa sync build model hoặc đang dùng compiler khác | Reimport Maven/Gradle; delegate build về Gradle khi phù hợp |
| Main compile được nhưng test compile thiếu generated type | Processor chỉ khai báo cho main source set | Kiểm tra `testAnnotationProcessor` hoặc Maven `testCompile` configuration |
| IDE sinh code nhưng CI không sinh | IDE có Factory Path/profile thủ công không có trong build file | Đưa processor vào POM/Gradle và bỏ cấu hình thủ công không cần thiết |
| Build chạy processor không mong muốn | Dùng `-proc:full` nhưng không giới hạn processor hoặc đặt processor trên classpath ứng dụng | Chỉ định processor path và processor class; loại processor khỏi runtime dependency |
| Gradle full recompilation sau mỗi thay đổi | Processor không incremental hoặc metadata/originating element không hợp lệ | Xem `--info`, descriptor `incremental.annotation.processors`, và cách dùng `Filer` |
| Maven 4 không nhận processor dependency type | Đang dùng Maven 3 hoặc Compiler Plugin 3.x | Dùng Maven 4 cùng plugin 4.x beta tương thích; nếu cần stable, quay về Maven 3 và plugin 3.x |
| Generated source cũ còn tồn tại sau khi xóa annotation | File được ghi ngoài generated source directory hoặc build chưa clean | Chỉ ghi qua `Filer`, kiểm tra output directory và chạy clean build |

## 12. Checklist trước khi hợp nhất thay đổi build

- JDK compiler/toolchain được xác định rõ và phù hợp với `--release 27`.
- Maven/Gradle wrapper và plugin version được pin, không dựa vào bản cài global.
- Annotation API nằm trên compile classpath phù hợp; processor nằm trên processor path riêng.
- Từ JDK 23 trở lên, processor được khai báo tường minh; không dựa vào classpath auto-discovery.
- Maven 3 dùng Compiler Plugin 3.x stable và `annotationProcessorPaths`.
- Maven 4 chỉ dùng dependency type `processor`, `classpath-processor`, `modular-processor` khi đã chọn rõ Maven 4 và Compiler Plugin 4.x pre-release tương thích.
- Gradle khai báo processor theo source set: `annotationProcessor`, `testAnnotationProcessor` và cấu hình tương ứng cho source set riêng.
- Processor dành riêng cho test chỉ chạy ở test compile.
- IDE được reimport/sync từ POM hoặc Gradle build; không có processor path thủ công lệch cấu hình.
- CI chạy wrapper với JDK đúng, có cả main compile, test compile và test.
- Generated sources nằm trong output directory được quản lý và có thể tái tạo từ clean checkout.
- Version processor và các option `-A...` được kiểm soát, có thể tái hiện giữa local và CI.

## Kết luận

Với JDK 27, annotation processing phải được cấu hình rõ ràng và processor phải nằm trên processor path riêng. Maven 3 stable dùng Maven Compiler Plugin 3.x với `annotationProcessorPaths`; Maven 4 và Compiler Plugin 4.x beta chuyển sang dependency type `processor`, `classpath-processor` hoặc `modular-processor`, nhưng vẫn là nhánh pre-release tại thời điểm biên soạn. Gradle dùng configuration theo source set, đặc biệt tách `annotationProcessor` và `testAnnotationProcessor`. IDE nên đồng bộ từ build file, còn CI phải chạy wrapper và cùng JDK/toolchain để bảo đảm generated code giống môi trường local.

## Tài liệu tham khảo

- [Java SE 27 — javac Command, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Apache Maven — Maven Releases History](https://maven.apache.org/docs/history.html)
- [Apache Maven — Available Plugins](https://maven.apache.org/plugins/index.html)
- [Apache Maven Compiler Plugin 3.x — Download và stable release](https://maven.apache.org/plugins/maven-compiler-plugin/download.cgi)
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Apache Maven Compiler Plugin 4.x — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html)
- [Apache Maven Compiler Plugin 4.x — compiler:testCompile](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/testCompile-mojo.html)
- [Apache Maven — What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [Gradle 9.9.3 User Manual — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle User Manual — Java Library Plugin and annotationProcessor](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle 9.8 Release Notes — Java 27 support](https://docs.gradle.org/9.8.0/release-notes.html)
- [Gradle Releases — Current and maintenance versions](https://gradle.org/releases/)
- [IntelliJ IDEA 2026.3 — Configure annotation processors](https://www.jetbrains.com/help/idea/annotation-processors-support.html)
- [IntelliJ IDEA 2026.3 — Gradle projects and delegated builds](https://www.jetbrains.com/help/idea/work-with-gradle-projects.html)
- [Eclipse JDT — Annotation Processing Preferences](https://help.eclipse.org/latest/topic/org.eclipse.jdt.doc.user/reference/ref-apt-config.htm)
- [Gradle — Troubleshooting IDE integration and Buildship refresh](https://docs.gradle.org/current/userguide/troubleshooting.html)
- [Red Hat Java Language Support for VS Code — Gradle annotation processing setting](https://github.com/redhat-developer/vscode-java)
- [Apache Maven Compiler Plugin 4.0.0-beta-5 — Release notes](https://github.com/apache/maven-compiler-plugin/releases/tag/maven-compiler-plugin-4.0.0-beta-5)
