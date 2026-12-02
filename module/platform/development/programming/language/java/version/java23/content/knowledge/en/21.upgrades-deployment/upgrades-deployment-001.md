# Kiểm kê dependency, công cụ build và cấu hình JVM

Nâng cấp JDK không chỉ là đổi `JAVA_HOME` hoặc thay tag Docker. Một ứng dụng Java có thể dùng một JDK để chạy Maven/Gradle, một JDK toolchain khác để biên dịch, một JVM khác để chạy test, rồi một runtime image riêng trong production. Nếu chỉ ghi lại một con số “Java version”, nhóm vận hành rất dễ nâng cấp nhầm thành phần hoặc bỏ sót một dependency còn phụ thuộc API cũ.

Bài này xây dựng một inventory có thể dùng trước mỗi lần nâng cấp JDK, đặc biệt khi chuyển lên JDK 27. Phạm vi gồm JDK và vendor, toolchain, Maven/Gradle và plugin, dependency cùng annotation processor, preview/incubator, JDK internal API, JVM/GC flags, container/runtime image và môi trường CI. Mục tiêu là xác định **thành phần nào chạy bằng JDK nào, cấu hình được lấy từ đâu, ai sở hữu và bằng chứng nào chứng minh điều đó**.

## 1. Nguyên tắc: kiểm kê từng JVM, không ghi một phiên bản Java duy nhất

Trong một pipeline thực tế, các JVM sau có thể khác nhau:

```text
Máy developer / CI runner
       |
       +--> JVM chạy Maven hoặc Gradle
       |       |
       |       +--> JDK toolchain chạy javac
       |       +--> JDK/JRE chạy unit test và integration test
       |       +--> JDK chạy javadoc, jlink hoặc jpackage
       |
       +--> JDK tạo artifact / container build stage
                       |
                       v
              Production runtime image
                       |
                       +--> java runtime / jlink image
                       +--> JVM flags và environment thực tế
```

Ví dụ: CI có thể chạy Gradle bằng JDK 21, dùng toolchain JDK 27 để compile với `--release 17`, chạy test trên JDK 17 và đóng gói container dùng runtime JDK 21. Không có mâu thuẫn trong cấu hình này nếu nó được chủ động thiết kế và kiểm thử. Nhưng nếu nhóm chỉ ghi “project dùng Java 17”, thông tin đó chưa đủ để tái hiện build hay production.

### Các khái niệm phải tách biệt

| Thành phần | Câu hỏi cần trả lời | Bằng chứng điển hình |
| --- | --- | --- |
| JVM chạy build tool | Maven/Gradle được khởi động bằng Java nào? | `mvn -version`, `./gradlew --version`, `JAVA_HOME`, IDE setting. |
| JDK compiler toolchain | `javac` nào thực sự compile source? | Maven `toolchains.xml`, compiler plugin config, Gradle Java toolchain. |
| `--release` | Source/API/bytecode nhắm tới Java nào? | `maven.compiler.release`, `options.release`. |
| JVM chạy test | Unit test và integration test chạy trên Java nào? | Surefire/Failsafe toolchain, Gradle `Test.javaLauncher`, CI matrix. |
| JDK đóng gói | JDK nào chạy `jlink`, `jpackage`, signing hoặc packaging? | CI job, Docker build stage, toolchain config. |
| Production runtime | Image/runtime nào đang chạy artifact? | Image digest, `java --version` trong container, deployment manifest. |
| JVM flags | Heap, GC, module access và system property nào đang có hiệu lực? | Startup command, environment, `jcmd`, runtime logs. |

`--release 17` không có nghĩa build đang chạy JDK 17. Nó yêu cầu compiler tạo class file tương thích Java 17 và giới hạn source/API theo Java 17. Compiler vẫn có thể là `javac` của JDK 27.

## 2. Bảng inventory tổng thể

Hãy tạo một bản ghi cho từng service, worker, batch job hoặc executable riêng. Không gộp nhiều deployment có runtime khác nhau vào một hàng.

| Nhóm | Trường cần ghi | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| JDK cài đặt | Version đầy đủ, vendor/distribution, build, OS, architecture, `java.home` | Khác patch/vendor có thể khác security fix, provider hoặc native library. |
| Build launcher | JDK chạy Maven/Gradle, Maven/Gradle wrapper version, IDE JVM | Build local và CI có thể chạy bằng JDK khác. |
| Compiler | Toolchain JDK, compiler plugin version, `--release`, source set/module | Compile nhầm API hoặc tạo bytecode không chạy được ở runtime mục tiêu. |
| Test | Test launcher JDK, test JVM args, test framework/agent | Unit test pass trên một JVM nhưng production chạy JVM khác. |
| Dependency | Compile/runtime/test dependency, BOM, lockfile, native/JNI dependency | Thư viện hoặc transitive dependency chưa hỗ trợ JDK mới. |
| Build plugins | Maven plugin, Gradle plugin, build extension, wrapper | Plugin cũ có thể không chạy trên JDK hoặc build tool mới. |
| Annotation processor | Processor name/version/path, compiler option, generated source | Processor không được bật hoặc thực thi mã ngoài dự kiến trong build. |
| Preview/incubator | Preview flag, incubator module, source file/module sử dụng | Mã chỉ chạy trên đúng JDK preview hoặc phụ thuộc API chưa ổn định. |
| Internal API | `sun.*`, `com.sun.*`, `jdk.internal.*`, module opens/exports | API nội bộ có thể bị đóng, đổi hoặc loại bỏ. |
| JVM configuration | `-Xms`, `-Xmx`, GC, `-XX`, `-D`, logging, agents | Heap/GC không phù hợp workload hoặc cờ cũ bị bỏ qua/loại bỏ. |
| Container/runtime | Base image, digest, JDK/JRE/jlink, OS/arch/libc, entrypoint | Build image và runtime image không cùng giả định về JDK hoặc native dependency. |
| CI/deployment | Runner image, JDK setup, secrets, deployment manifest, environment | Pipeline xanh nhưng artifact được chạy trên môi trường khác. |
| Ownership | Team, người xác nhận, ngày kiểm tra, ticket nâng cấp | Không biết ai có thể xác minh hoặc xử lý một dependency rủi ro. |

Mỗi dòng inventory nên có thêm bốn cột vận hành: **giá trị hiện tại**, **giá trị mục tiêu**, **nguồn bằng chứng** và **owner**. Nếu chưa xác minh được, ghi `UNKNOWN` cùng người chịu trách nhiệm và hạn hoàn thành; không tự suy đoán từ tên file hoặc version của source code.

## 3. Kiểm kê JDK cài đặt và môi trường shell

Trước tiên, xác định những executable mà terminal thực sự tìm thấy. Trên Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java, javac, mvn, gradle -All |
    Format-Table Name, Source -AutoSize
where.exe java
where.exe javac

java --version
javac --version
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.vendor|java.version|java.runtime.version|java.vm.name|os.arch'
```

Trên Linux/macOS hoặc shell POSIX:

```bash
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
command -v javac
type -a java javac

java --version
javac --version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.vendor|java.version|java.runtime.version|java.vm.name|os.arch'
```

Ghi lại tối thiểu:

- `java.version` và `java.runtime.version`: version feature/update/build đang chạy.
- `java.vendor`: vendor hoặc distribution; tên này không luôn giống tên thương mại của bản phân phối.
- `java.vm.name`: VM implementation, ví dụ HotSpot hoặc VM khác.
- `java.home`: thư mục runtime thực sự được launcher sử dụng.
- `os.arch`, OS và kiến trúc container/runner: `x86_64`, `aarch64` hoặc giá trị tương ứng.
- Đường dẫn thực tế của `java` và `javac`: tránh trường hợp `java` và `javac` đến từ hai JDK khác nhau trong `PATH`.

`java --version` chỉ xác nhận executable được shell gọi trong môi trường hiện tại. Nó chưa chứng minh compiler toolchain, test launcher hay production runtime cũng dùng cùng JDK.

### Ghi nhận patch và vendor

Đừng chỉ lưu `27`. Hãy ghi version đầy đủ, ví dụ `27.0.1.1+4`, vendor, architecture và nguồn phân phối. Oracle công bố JDK 27.0.1.1 GA ngày 17/11/2026; các vendor khác có lịch build và cách đánh version riêng. Khi nâng cấp, dùng security baseline và bản cập nhật còn được vendor hỗ trợ tại thời điểm triển khai, không pin vào bản GA đầu tiên rồi bỏ quên update.

## 4. Xác định JDK compiler và `--release`

JDK compiler quyết định compiler implementation và những công cụ sẵn có. `--release` quyết định source language, API platform và class-file target mà source được phép sử dụng.

```bash
# Compile bằng javac JDK 27, nhưng chỉ dùng ngôn ngữ/API Java 17
javac --release 17 -d out src/main/java/com/example/App.java
```

Lệnh trên vẫn chạy `javac` JDK 27 nếu executable trong `PATH` thuộc JDK 27. Bytecode đầu ra nhắm tới Java 17 và compiler không cho phép vô tình gọi API Java mới hơn mức release được chọn.

Ưu tiên `--release` cho cross-compilation thay vì chỉ đặt `-source` và `-target`. Cặp `-source`/`-target` không tự bảo đảm compile chống lại đúng API của JDK cũ; có thể tạo class file mang version cũ nhưng tham chiếu API chỉ có ở JDK mới. Oracle JDK 27 Migration Guide cũng khuyến nghị dùng `--release`.

Kiểm kê các mục sau:

- `maven.compiler.release`, `maven.compiler.source`, `maven.compiler.target` trong POM hoặc parent POM.
- `options.release`, `sourceCompatibility`, `targetCompatibility` trong Gradle build script và convention plugin.
- Compiler JDK thực tế được chọn qua Maven/Gradle toolchain.
- Mỗi module/source set có target riêng hay dùng chung.
- Multi-release JAR có `META-INF/versions/<n>` và cấu hình compile riêng cho từng release không.
- Test source, generated source và annotation processor có cùng target với main source không.

Ví dụ Maven:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Ví dụ Gradle Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

Nếu dùng preview feature của JDK 27, phải compile với JDK 27 cùng `--enable-preview --release 27`, rồi chạy bằng JDK 27 cùng `--enable-preview`. Preview class không phải cách tạo artifact portable cho runtime Java cũ hơn. Nếu dùng incubator module, kiểm kê module và cờ `--add-modules` riêng; incubator không đồng nghĩa với preview.

## 5. Kiểm kê Maven: launcher, wrapper, toolchain và plugin

### 5.1. Xác minh Maven đang chạy bằng JDK nào

```bash
mvn --version
./mvnw --version
```

Trên Windows:

```powershell
mvn --version
.\mvnw.cmd --version
```

`mvn -version` hoặc `mvnw.cmd -version` hiển thị Maven version, Java version, Java home và OS. Đây là JVM khởi động Maven. Maven Toolchains có thể chọn JDK khác cho compiler, test, Javadoc hoặc plugin toolchain-aware.

Kiểm tra wrapper:

```text
.mvn/wrapper/maven-wrapper.properties
mvnw
mvnw.cmd
```

Ghi `distributionUrl`, `wrapperUrl` nếu có, checksum của Maven distribution và wrapper version. Wrapper giúp cố định Maven distribution; nó **không tự cố định JDK compiler hoặc JDK production**.

### 5.2. Xác định JDK Maven Toolchains chọn

Maven Toolchains cho phép build dùng một JDK độc lập với JDK chạy Maven. Hai thành phần cần kiểm tra là cấu hình `maven-toolchains-plugin` trong POM và file `toolchains.xml` trên máy build, thường ở `${user.home}/.m2/toolchains.xml`.

Ví dụ cấu hình yêu cầu JDK 27 từ vendor đã chọn:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-toolchains-plugin</artifactId>
  <version>3.3.0</version>
  <executions>
    <execution>
      <goals>
        <goal>toolchain</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <toolchains>
      <jdk>
        <version>27</version>
        <vendor>temurin</vendor>
      </jdk>
    </toolchains>
  </configuration>
</plugin>
```

File `toolchains.xml` ánh xạ tiêu chí version/vendor sang thư mục cài JDK:

```xml
<toolchains>
  <toolchain>
    <type>jdk</type>
    <provides>
      <version>27</version>
      <vendor>temurin</vendor>
    </provides>
    <configuration>
      <jdkHome>/opt/jdks/temurin-27</jdkHome>
    </configuration>
  </toolchain>
</toolchains>
```

Giá trị `version` và `vendor` trong toolchains là token để match, không phải cơ chế xác minh chữ ký hay chứng thực thư mục JDK. Nhóm build vẫn phải xác minh nội dung `jdkHome`, vendor, patch và architecture. File toolchains thường nằm ngoài repository nên cần ghi nhận cách CI provision file đó.

Lưu ý cách match version: nếu file toolchains được tạo tự động với version đầy đủ như `27.0.1.1+4`, yêu cầu `<version>27</version>` có thể không khớp vì Maven so sánh token version. Dùng version range như `<version>[27,28)</version>` nếu muốn chấp nhận mọi bản trong feature release 27; vẫn phải xác minh patch/vendor thực tế từ JDK được cài.

Compiler plugin, Surefire, Failsafe và Javadoc plugin có thể có cấu hình toolchain riêng tùy phiên bản. Kiểm tra xem toolchain được chọn ở cấp build có bị một plugin ghi đè bằng `jdkToolchain` hay không.

### 5.3. Kiểm kê dependency và plugin

Các lệnh hữu ích:

```bash
# Effective POM: parent, profile, property và plugin sau khi Maven hợp nhất
./mvnw help:effective-pom -Doutput=target/effective-pom.xml

# Dependency tree; kiểm tra cả dependency bắc cầu
./mvnw dependency:tree -Dverbose

# Chỉ xem dependency runtime
./mvnw dependency:tree -Dscope=runtime

# Xem plugin/dependency build trong POM đã hiệu lực
./mvnw help:effective-pom
```

Đọc cả parent POM, BOM, Maven profiles, pluginManagement, build extensions và plugin được khai báo trực tiếp. `dependency:tree` không thay thế kiểm kê Maven plugin: compiler plugin, Surefire, Failsafe, Enforcer, Shade/Assembly, Javadoc, Jib và plugin nội bộ có lifecycle riêng.

Ghi lại:

- Maven version và wrapper distribution.
- Compiler plugin version, compiler JDK, release target và compiler arguments.
- Surefire/Failsafe version, test JVM/toolchain, fork mode và `argLine`.
- Annotation processor dependency, processor class và processor path.
- Maven extensions trong `.mvn/extensions.xml`.
- Parent POM/BOM và dependency versions được quản lý tập trung.
- Plugin version được pin hay để Maven tự chọn phiên bản mặc định.

Đừng lấy phiên bản plugin từ một ví dụ cũ rồi mặc định nó phù hợp JDK 27. Kiểm tra compatibility matrix và release notes của từng plugin đang dùng.

## 6. Kiểm kê Gradle: wrapper, client JVM, daemon JVM và toolchain

Gradle có thể sử dụng nhiều JVM ngay trong một lần build:

| JVM | Vai trò | Nguồn chọn |
| --- | --- | --- |
| Gradle client JVM | Chạy wrapper/client khi gọi `gradlew` | `JAVA_HOME`, `PATH` hoặc IDE. |
| Gradle daemon JVM | Chạy build engine, cấu hình project và task | Daemon JVM criteria, `org.gradle.java.home`, Tooling API hoặc JVM khởi động client. |
| Java compiler toolchain | Chạy `javac` cho task `JavaCompile` | `java.toolchain` hoặc `JavaCompiler` theo task. |
| Test/JavaExec launcher | Chạy test hoặc ứng dụng trong task | `Test.javaLauncher`, `JavaExec.javaLauncher`. |
| Javadoc toolchain | Chạy `javadoc` | `Javadoc.javadocTool`. |

Chạy các lệnh sau:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration annotationProcessor
./gradlew buildEnvironment
```

Trên Windows dùng `gradlew.bat` thay cho `./gradlew`.

Kiểm tra các file:

```text
gradle/wrapper/gradle-wrapper.properties
gradle/gradle-daemon-jvm.properties
gradle/libs.versions.toml
gradle.lockfile (nếu bật dependency locking)
gradle/verification-metadata.xml (nếu dùng dependency verification)
gradle.properties
build.gradle / build.gradle.kts
settings.gradle / settings.gradle.kts
```

`gradlew --version` xác nhận Gradle distribution và môi trường JVM của lần gọi hiện tại. `javaToolchains` liệt kê các toolchain Gradle nhận diện. Với Gradle hiện hành, `gradle/gradle-daemon-jvm.properties` có thể cố định version/vendor của daemon JVM và nên được commit để developer/CI dùng cùng tiêu chí. File này khác với `java { toolchain { ... } }`, vốn điều khiển compiler/test/Javadoc theo task.

Ví dụ Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Trong ví dụ này, compiler toolchain là JDK 27, bytecode/API target là Java 17, còn test launcher là Java 21. Đây là ba giá trị độc lập và phải được ghi rõ trong inventory.

Đối với plugin, kiểm tra `plugins {}`, plugin marker/version, `buildscript` classpath, convention plugin trong `buildSrc` hoặc included build và version catalog. Các lệnh `dependencies` không phải lúc nào cũng thể hiện đầy đủ plugin resolution; `buildEnvironment` giúp kiểm tra buildscript classpath. Dùng `dependencyInsight` để truy ra vì sao một dependency bắc cầu được chọn:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

## 7. Kiểm kê annotation processor và code generator

Annotation processor, compiler plugin và code generator là một phần của **build toolchain**. Chúng có thể chạy mã trong tiến trình build và tạo source/resource. Không coi chúng là dependency runtime thông thường.

Kiểm tra:

- Maven 3 / Compiler Plugin 3.x: `annotationProcessorPaths`, `annotationProcessors`, compiler arguments và `proc`.
- Maven 4 / Compiler Plugin 4.x: processor dependencies với type `processor`, `classpath-processor` hoặc `modular-processor`.
- Gradle: `annotationProcessor`, `testAnnotationProcessor`, processor path của từng source set.
- Các generator ngoài compiler: OpenAPI/Swagger, protobuf, gRPC, Avro, QueryDSL, MapStruct, Lombok, Kotlin KAPT/KSP và plugin sinh source nội bộ.

JDK 23 trở lên không còn mặc định quét classpath rồi tự chạy mọi annotation processor. Cần cấu hình rõ processor. Nên pin version, chỉ định processor được phép chạy và kiểm tra processor có tương thích compiler JDK mục tiêu hay không. Trên Maven 4/Compiler Plugin 4.x, processor dependency types là cơ chế mới; cấu hình `annotationProcessorPaths` cũ của plugin 3.x đã bị đánh dấu deprecated trong plugin 4.x.

Inventory processor nên có cột: tên class processor, artifact/version, processor path, main/test source set, compiler JDK, output directory, owner và lý do cần thiết. Ghi nhận cả source generated được commit vào Git hay sinh trong mỗi build.

## 8. Preview feature, incubator module và cờ module

Không gom mọi cờ “thử nghiệm” vào một nhóm. Preview feature và incubator API có vòng đời và cách bật khác nhau.

| Loại | Dấu hiệu trong source/build | Cách bật điển hình | Rủi ro |
| --- | --- | --- | --- |
| Preview language/API feature | JEP ghi Preview; compiler báo dùng preview feature | `javac --enable-preview --release 27`; runtime `java --enable-preview` | Gắn với đúng JDK release; có thể thay đổi hoặc bị rút lại. |
| Incubator module/API | Package/module `jdk.incubator.*`, JEP ghi Incubator | `--add-modules jdk.incubator.<name>` khi compile/run; module descriptor có thể `requires` module đó | API có thể đổi lớn hoặc bị loại bỏ trước khi final. |
| API Java SE ổn định | Có trong Java SE API specification | Không cần preview flag | Vẫn cần kiểm tra deprecated/removed API và behavior change. |
| JDK internal API | `sun.*`, `com.sun.*` hoặc `jdk.internal.*` không được export công khai | Có thể gặp `--add-exports`/`--add-opens` tạm thời | Không phải hợp đồng API; có thể bị đóng hoặc đổi. |

Tìm trong repository và pipeline:

```bash
grep -RInE -- '--enable-preview|--add-modules|jdk\.incubator\.|--add-exports|--add-opens|--patch-module' \
  pom.xml .mvn gradle build.gradle* settings.gradle* src .github Dockerfile* 2>/dev/null
```

Trên PowerShell:

```powershell
Get-ChildItem -Recurse -File |
  Select-String -Pattern '--enable-preview|--add-modules|jdk\.incubator\.|--add-exports|--add-opens|--patch-module'
```

Lệnh tìm kiếm chỉ là bước sàng lọc. Kiểm tra thêm workflow CI, shell script, Docker `ENTRYPOINT`, Helm values, Kubernetes `command`/`args`, systemd unit và biến môi trường ở môi trường triển khai. `--add-exports` mở quyền truy cập package ở mức module; `--add-opens` mở package cho deep reflection lúc runtime. Ghi rõ module nguồn, package, module đích và call site cần quyền truy cập.

Với preview của JDK 27, cờ cần xuất hiện ở cả compile và runtime, bao gồm test JVM nếu test chạy code preview. Preview từ JDK 26 không tự động dùng được khi chạy JDK 27; phải chuyển code theo JEP và compile lại bằng đúng JDK. Với incubator module, `--add-modules` không đồng nghĩa `--enable-preview`; không thêm preview flag nếu tính năng chỉ là incubator.

## 9. Kiểm kê JDK internal API và API sắp bị loại bỏ

Internal API có thể hoạt động ở một bản JDK rồi thất bại ở bản khác. Chúng không được cam kết tương thích như Java SE API. Tìm dependency tĩnh trong artifact đã compile bằng `jdeps`:

```bash
# Phân tích internal JDK API trong một JAR
jdeps --jdk-internals --recursive app.jar

# Xem dependency module có thể dùng để tạo runtime image
jdeps --print-module-deps --recursive app.jar

# Phân tích JAR đa phiên bản theo release cần kiểm tra
jdeps --multi-release 27 --jdk-internals --recursive app.jar
```

`jdeps` phân tích bytecode dependency; nó không thể tìm đầy đủ mọi đường gọi bằng reflection, tên class được tạo động, JNI hoặc cấu hình bên ngoài. Oracle JDK 27 Migration Guide nhấn mạnh rằng truy cập internal API bằng reflection có thể không được `jdeps` phát hiện. Vì vậy phải kết hợp tìm kiếm source, kiểm tra dependency và test runtime. Một số package `com.sun.*` có API được export; chỉ đánh dấu dependency là internal khi nó không được export/hỗ trợ trong JDK API tương ứng, không kết luận mọi package có tiền tố `com.sun` đều là internal.

Quét API Java SE deprecated, đặc biệt API được đánh dấu for removal:

```bash
# Quét artifact và dependency classpath phù hợp
jdeprscan --for-removal --class-path "lib/*" app.jar

# Liệt kê API được đánh dấu for removal trong Java SE 27
jdeprscan --release 27 -l --for-removal
```

`jdeprscan` chỉ báo deprecated API thuộc Java SE; nó không báo API deprecated của thư viện bên thứ ba. Cần xem changelog của dependency riêng. Khi nâng cấp, đối chiếu thêm mục Removed APIs của JDK 27 vì một số API đã bị loại bỏ trong JDK 26/27 chứ không chỉ deprecated.

Nếu còn `--add-exports` hoặc `--add-opens`, hãy ghi module/package, module đích, nơi sử dụng, lý do, người sở hữu và hạn loại bỏ. Đây là workaround có phạm vi hẹp, không phải cách biến internal API thành API ổn định. Cờ `--illegal-access` đã obsolete và bị bỏ qua; không giữ nó như giải pháp cho strong encapsulation.

## 10. Kiểm kê JVM flags và nguồn cấu hình

JVM flags có thể đến từ nhiều tầng. Đừng chỉ đọc Dockerfile hoặc lệnh `java` cuối cùng.

| Nguồn | Cấu hình cần kiểm tra |
| --- | --- |
| Command line | `-Xms`, `-Xmx`, `-XX:*`, `-D*`, `-Xlog`, `--add-opens`, `--enable-preview`. |
| Environment của Java launcher | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`. |
| Wrapper/service script | `JAVA_OPTS` nếu script tự mở rộng, tham số `exec java`, shell entrypoint. |
| Maven | `MAVEN_OPTS`, `.mvn/jvm.config`, `.mvn/maven.config`, `MAVEN_ARGS`. |
| Gradle | `GRADLE_OPTS`, `JAVA_OPTS`, `org.gradle.jvmargs`, `org.gradle.java.home`. |
| Gradle user home/IDE | `gradle.properties`, Gradle JVM trong IDE, Tooling API, daemon JVM criteria. |
| Container/orchestrator | Docker `ENTRYPOINT`/`CMD`, environment, Kubernetes `command`/`args`, Helm values, ConfigMap/Secret. |
| Service manager | systemd unit, environment file, Windows service wrapper hoặc cloud runtime configuration. |

JDK 27 launcher đọc `JDK_JAVA_OPTIONS` và chèn các đối số đó trước command line. `JAVA_TOOL_OPTIONS` cũng có thể thêm JVM options khi VM được tạo. Do đó, lệnh khởi động trong source control chưa chắc là toàn bộ cấu hình runtime thực tế.

Không ghi giá trị secret vào inventory hoặc log công khai. `-D` có thể chứa token/password do ứng dụng tự đặt; `jcmd VM.command_line` và `VM.system_properties` có thể làm lộ dữ liệu nhạy cảm. Lưu bản đã redacted và giữ artifact thô theo chính sách bảo mật.

### 10.1. Xem cờ của JVM đang chạy

Trên host hoặc trong container có JDK tools:

```bash
# Liệt kê JVM nhìn thấy được
jcmd -l

# Thay <pid> bằng PID của tiến trình cần kiểm tra
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
jcmd <pid> GC.heap_info
```

`VM.command_line` hiển thị lệnh khởi chạy, `VM.flags -all` hiển thị giá trị flag hiện tại, `VM.system_properties` hiển thị system properties và `GC.heap_info` cung cấp thông tin heap. `jcmd` phải chạy trên cùng máy và cùng effective user/group với JVM. Trong container, PID namespace có thể khác host; nếu không thấy process, chạy tool bên trong container hoặc dùng PID namespace phù hợp. Runtime image dạng tối giản có thể không chứa `jcmd`.

Khi cần xem các flag được chọn theo ergonomics lúc khởi động:

```bash
java -XX:+PrintCommandLineFlags -version
```

Đây là thông tin flag được JVM chọn theo ergonomics, không thay thế `jcmd` để đọc cấu hình của một tiến trình production đang chạy.

### 10.2. GC và bộ nhớ trong container

Ghi lại:

- Collector được chọn và các flag liên quan: G1, Parallel, ZGC hoặc collector khác mà bản JDK/runtime hỗ trợ.
- `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`, `-XX:InitialRAMPercentage` nếu có.
- `-XX:MaxMetaspaceSize`, direct memory, thread stack, code cache và native memory tracking nếu được cấu hình.
- GC logging, log rotation, JFR recording, heap dump path và `OnOutOfMemoryError` handler.
- CPU quota, memory limit/request, cgroup/container runtime và `-XX:ActiveProcessorCount` nếu có.

Trong HotSpot JDK 27, G1 là collector mặc định. Không thêm `-XX:+UseG1GC` theo thói quen nếu không có yêu cầu cụ thể; ghi nhận collector thực tế và chỉ ép lựa chọn khi benchmark cùng workload chứng minh cần thiết. `-XX` là HotSpot-specific option, không phải Java SE API và có thể đổi giữa các bản VM.

Trên Linux, container support của HotSpot được bật mặc định để JVM nhận biết lượng memory và processor được cấp cho container. JDK 27 ghi default `-XX:MaxRAMPercentage` là 25%. Đừng hiểu 25% là sizing tối ưu cho mọi service; hãy ghi giá trị hiệu lực và đo trong giới hạn container thực tế. Heap không được chiếm toàn bộ container memory vì JVM còn cần metaspace, code cache, direct/native buffer, thread stack, native library và memory-mapped region.

Để chẩn đoán nhận diện container:

```bash
java -Xlog:os+container=trace -version
```

Và để xem GC trong lúc chạy thử:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Ưu tiên unified logging `-Xlog` trên JDK hiện hành. Không sao chép các cờ GC cũ đã deprecated, obsolete hoặc removed từ script của JDK trước. Chạy ứng dụng với JDK 27 và kiểm tra warning khi khởi động; warning về obsolete option có nghĩa cấu hình có thể đang bị bỏ qua.

## 11. Kiểm kê container và production runtime image

Tách build image khỏi runtime image. Build stage có thể chứa JDK, Maven/Gradle, compiler, source và test tool; runtime stage chỉ cần runtime và artifact. Không giả định JDK trong build stage chính là runtime production.

Ví dụ cấu trúc multi-stage:

```dockerfile
ARG BUILD_IMAGE=eclipse-temurin:27-jdk
ARG RUNTIME_IMAGE=eclipse-temurin:27-jre

FROM ${BUILD_IMAGE} AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw --batch-mode verify

FROM ${RUNTIME_IMAGE} AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Đây là cấu trúc minh họa; khi triển khai cần pin image theo digest hoặc cơ chế immutable tag của tổ chức, chọn vendor/OS/architecture cụ thể và cập nhật digest theo security policy. Không dùng một tag động mà không ghi lại digest đã deploy.

Kiểm kê các trường sau:

- Image build stage và runtime stage, registry, tag và digest.
- JDK/JRE/custom `jlink` image; vendor, patch, OS, architecture và libc.
- Entrypoint, command, working directory, user UID/GID và environment.
- CPU/memory request/limit, filesystem writable/read-only, temporary directory và mounted volume.
- CA certificates, timezone data, locale, font, native library và agent cần trong runtime.
- Runtime flags, environment variables, secrets injection và health/readiness probes.
- SBOM, image scan, base-image update policy và cách rebuild image khi JDK có security update.

Một JRE/runtime image có thể không chứa `javac`, `jcmd`, `jmap` hoặc các công cụ chẩn đoán khác. Nếu production image không có tool, xác định trước cách thu thập chẩn đoán qua sidecar/ephemeral debug container, host tooling, JFR hoặc một image chẩn đoán tương thích. Không thêm toàn bộ JDK chỉ để giải quyết một lệnh kiểm tra mà không đánh giá chi phí và bề mặt tấn công.

### 11.1. Kiểm tra image và runtime thực tế

```bash
# Image metadata và architecture
docker image inspect registry.example.com/team/app:27

# Entrypoint, command và image ID của container đang chạy
docker inspect <container> --format '{{.Image}} {{json .Config.Entrypoint}} {{json .Config.Cmd}}'

# Xác minh Java bên trong container
docker exec <container> java --version
```

Nếu image không có shell hoặc không có `java` trên PATH, cần dùng đúng entrypoint/runtime path của image hoặc kiểm tra manifest và build metadata. Không kết luận runtime version chỉ từ Dockerfile vì deployment có thể override image, command, args hoặc environment.

### 11.2. Runtime image tùy biến bằng `jlink`

Với ứng dụng module hóa, `jdeps --print-module-deps` có thể giúp xác định module JDK cần cho runtime image. Sau khi xác minh cả service provider, reflection, resource bundle và module được nạp động, tạo image bằng `jlink`:

```bash
# Gợi ý danh sách module cần kiểm tra
jdeps --print-module-deps --recursive app.jar

# Ví dụ tạo runtime image sau khi đã xác nhận danh sách module
jlink \
  --add-modules java.base,java.logging,java.sql \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime-image

runtime-image/bin/java --version
runtime-image/bin/java --list-modules
```

Danh sách module ở trên chỉ là ví dụ. Không sao chép nguyên danh sách mà chưa đối chiếu ứng dụng. `jdeps` không tự phát hiện mọi module được dùng qua reflection hoặc tên class động. `jlink` tạo runtime image gắn với JDK, OS và architecture cụ thể; nhóm triển khai phải cập nhật image khi JDK có bản vá bảo mật.

Nếu dùng `jpackage`, ghi lại JDK dùng để tạo package và runtime image được bundle. `jpackage` tạo package theo nền tảng; package Windows, Linux và macOS phải được build trên nền tảng tương ứng.

## 12. Kiểm kê CI và môi trường triển khai

CI có thể dùng image runner khác developer laptop và khác production. Mỗi job cần ghi:

- Runner/agent image, OS version, architecture và container digest.
- JDK distribution, version đầy đủ, patch, vendor và cách cài đặt.
- Maven/Gradle wrapper version, build tool JVM và project toolchain.
- Compiler release, preview/incubator flags, processor path và test runtime.
- Cache của JDK, dependency, Maven local repository hoặc Gradle user home.
- Environment variables ảnh hưởng JVM/build, secret injection và script khởi động.
- Artifact/container digest được tạo và digest được triển khai.

Ví dụ GitHub Actions dùng `setup-java` để cài JDK 27:

```yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '27'
          cache: maven
      - name: Show build JVM
        run: java --version && mvn --version
      - name: Verify
        run: ./mvnw --batch-mode verify
```

Ví dụ minh họa cách khai báo JDK, không thay thế policy pin action SHA, runner image và JDK patch của tổ chức. Nếu dùng `.java-version` hoặc `java-version-file`, kiểm tra nội dung file và đảm bảo setup action thật sự đọc đúng file.

Nếu cần kiểm tra nhiều runtime, dùng CI matrix theo các version đang hỗ trợ, ví dụ runtime thấp nhất được cam kết, runtime mục tiêu và JDK mới để phát hiện cảnh báo tương thích:

```yaml
strategy:
  matrix:
    runtime-java: ['17', '21', '27']
steps:
  - uses: actions/checkout@v7
  - uses: actions/setup-java@v6
    with:
      distribution: temurin
      java-version: ${{ matrix.runtime-java }}
  - run: java --version
  - run: ./mvnw --batch-mode verify
```

Matrix này chạy build/test trên từng JDK trong ma trận. Nếu muốn cố định compiler JDK 27 nhưng chạy test trên từng runtime, hãy cài cả hai JDK trong job và cấu hình compiler/test toolchain tách biệt; đừng để việc đổi `JAVA_HOME` vô tình đổi luôn compiler. Ghi rõ test chạy trên JDK nào; không coi việc compile bằng JDK 27 là đã chứng minh production JDK 17/21 tương thích.

## 13. Bảng inventory mẫu để điền cho từng service

Sao chép bảng sau vào hồ sơ nâng cấp của service. Mỗi giá trị phải có bằng chứng và owner.

| Hạng mục | Hiện tại | Mục tiêu | Bằng chứng/đường dẫn | Owner | Rủi ro/trạng thái |
| --- | --- | --- | --- | --- | --- |
| JDK developer |  |  | `java --version`, `java.home` |  |  |
| JDK CI runner |  |  | Workflow/runner image |  |  |
| JDK chạy Maven/Gradle |  |  | `mvn -version`, `gradlew --version` |  |  |
| JDK compiler toolchain |  |  | `toolchains.xml` / Gradle toolchain |  |  |
| `--release` target |  |  | POM/build script |  |  |
| Test JVM |  |  | Surefire/Failsafe/Test launcher |  |  |
| Maven/Gradle wrapper |  |  | Wrapper properties |  |  |
| Build plugins |  |  | Effective POM/build files |  |  |
| Runtime dependencies |  |  | Dependency tree/lockfile |  |  |
| Annotation processors |  |  | Processor path/configuration |  |  |
| Preview features |  |  | Compiler args/runtime args |  |  |
| Incubator modules |  |  | Module descriptor/flags |  |  |
| JDK internal API |  |  | `jdeps --jdk-internals` |  |  |
| Deprecated for removal |  |  | `jdeprscan` |  |  |
| `--add-opens`/`--add-exports` |  |  | Startup config |  |  |
| JVM/GC flags |  |  | `jcmd VM.flags -all` |  |  |
| JVM properties/env |  |  | `jcmd VM.system_properties`, env |  |  |
| Container base image |  |  | Dockerfile/image digest |  |  |
| Production runtime |  |  | Runtime `java --version` |  |  |
| Production resources |  |  | CPU/memory limits |  |  |
| CI/deploy artifact |  |  | Build record/deploy manifest |  |  |

### Phân loại rủi ro

| Mức | Tiêu chí | Hành động |
| --- | --- | --- |
| Blocker | API đã bị xóa, processor không chạy, bytecode vượt runtime, preview không còn tương thích, JVM không khởi động. | Không phát hành cho tới khi có cách sửa và test chứng minh. |
| High | Internal API, `--add-opens` rộng, incubator/preview trong production, plugin/processor chưa xác nhận hỗ trợ. | Có owner, phương án thay thế, test matrix và hạn xử lý. |
| Medium | JDK/toolchain khác giữa CI và developer, plugin chưa pin, GC flags cũ, container base chưa cập nhật. | Chuẩn hóa trong đợt nâng cấp và theo dõi chênh lệch. |
| Low | Chênh lệch đã được chủ động thiết kế, có tài liệu và test bảo vệ. | Giữ lại, ghi lý do và kiểm tra định kỳ. |

## 14. Quy trình thực hiện inventory trước khi nâng cấp

1. **Chốt phạm vi runtime:** liệt kê từng service, job, CLI, test runner, worker và image đang triển khai.
2. **Thu thập version thật:** chạy các lệnh version ở developer, CI, build tool và production container; ghi cả vendor, patch và architecture.
3. **Đọc cấu hình build:** kiểm tra wrapper, POM/Gradle build, toolchains, compiler release, plugin, processor và lockfile.
4. **Quét rủi ro JDK:** chạy `jdeps`, `jdeprscan`, tìm preview/incubator/internal API và cờ module.
5. **Thu thập JVM flags:** xem nguồn cấu hình, command line và `jcmd` của process thật; xác minh GC, heap và container awareness.
6. **Kiểm tra runtime image:** xác nhận image digest, Java version bên trong, entrypoint, resources và native dependencies.
7. **Tạo ma trận kiểm thử:** compile với JDK/toolchain mục tiêu, test trên các runtime được hỗ trợ, chạy integration test trên image production tương đương.
8. **Ghi quyết định:** mỗi chênh lệch phải có owner, cách xử lý, bằng chứng kiểm thử và ngày xem lại.

Không bắt đầu bằng việc đổi tất cả JDK về cùng một version. Trước hết phải biết phiên bản nào đang thực thi từng công đoạn; sau đó mới quyết định có nên thống nhất chúng hay duy trì toolchain/runtime khác nhau vì lý do tương thích.

## 15. Checklist hoàn tất

- [ ] Đã ghi JDK vendor, version đầy đủ, patch, architecture và `java.home`.
- [ ] Đã xác định JVM chạy Maven/Gradle và JDK compiler toolchain.
- [ ] Đã ghi `--release` target và không nhầm nó với JDK compiler version.
- [ ] Đã kiểm tra JDK chạy unit test, integration test, Javadoc và packaging.
- [ ] Đã pin Maven/Gradle wrapper và version của build plugin.
- [ ] Đã kiểm kê dependency compile/runtime/test, BOM, lockfile và native dependency.
- [ ] Đã liệt kê annotation processor, code generator và processor path.
- [ ] Đã tìm `--enable-preview`, `jdk.incubator.*`, `--add-opens`, `--add-exports` và `--patch-module`.
- [ ] Đã chạy `jdeps --jdk-internals` và `jdeprscan` trên artifact phù hợp.
- [ ] Đã thu thập JVM flags, GC, heap, system properties và nguồn environment.
- [ ] Đã kiểm tra container memory/CPU detection và dự phòng native memory.
- [ ] Đã ghi build image, runtime image, digest, OS/architecture và entrypoint.
- [ ] Đã xác minh Java version thực tế trong production runtime.
- [ ] Đã ghi CI runner, JDK setup, matrix, cache và artifact digest.
- [ ] Mỗi rủi ro có owner, mức độ, kế hoạch và bằng chứng xử lý.

## Tài liệu tham khảo

- [Oracle Java SE 27 – JDK Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): quy trình nâng cấp, compatibility, third-party libraries, `--release`, internal API và `jdeps`.
- [Oracle Java SE 27 – `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--enable-preview`, annotation processing, processor path và `JDK_JAVAC_OPTIONS`.
- [Oracle Java SE 27 – `java`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): launcher options, `JDK_JAVA_OPTIONS`, container support, GC, heap và unified logging.
- [Oracle Java SE 27 – `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): dependency analysis, `--jdk-internals`, `--print-module-deps` và multi-release JAR.
- [Oracle Java SE 27 – `jdeprscan`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): scan deprecated Java SE APIs.
- [Oracle Java SE 27 – Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html): API đã bị loại bỏ và API deprecated/proposed for removal qua các bản JDK.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [JDK 27.0.1.1 Release Notes](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html) và [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): patch, compatibility changes và security update. Tại ngày 29/11/2026, Oracle công bố JDK 27.0.1.1+4 ngày 17/11/2026.
- [Apache Maven – Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): JDK toolchain độc lập với JVM chạy Maven và `toolchains.xml`.
- [Apache Maven – Maven Wrapper](https://maven.apache.org/tools/wrapper/): cố định Maven distribution trong project.
- [Apache Maven Compiler Plugin 4.x – Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): phân biệt Maven 3/Compiler Plugin 3.x và Maven 4/Compiler Plugin 4.x.
- [Gradle – Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): toolchain compiler, test launcher, Javadoc tool và `--release`.
- [Gradle – Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client JVM, daemon JVM và `gradle-daemon-jvm.properties`.
- [GitHub Actions – actions/setup-java](https://github.com/actions/setup-java): cài JDK, Java version file, matrix và Maven toolchains.
- [Oracle Java SE 27 – `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): kiểm tra command line, VM flags, properties, heap và native memory của process đang chạy.
- [Oracle Java SE 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, JMC và công cụ chẩn đoán production.
- [Oracle Java SE 27 – `jpackage`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): đóng gói ứng dụng cùng runtime image.
- [Docker – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách build environment khỏi runtime image để giảm kích thước và attack surface.
