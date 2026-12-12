# Khác biệt giữa máy cá nhân và CI do phiên bản, classpath hoặc thuộc tính

## 1. Hiện tượng: cùng một commit nhưng kết quả khác nhau

Một bài contract test chạy xanh trên máy developer nhưng thất bại trên CI là tình huống phổ biến trong dự án Java/Spring. Ngược lại, CI có thể báo lỗi trong khi máy cá nhân vẫn chạy được. Những khác biệt nhỏ về JDK, dependency resolution, classpath, plugin, system properties hoặc environment variables có thể làm hai môi trường thực thi code theo cách khác nhau.

Ví dụ:

- Máy cá nhân dùng JDK 21, CI dùng JDK 17.
- Developer chạy Maven Wrapper, CI lại gọi Maven cài sẵn trên agent.
- Máy cá nhân resolve Spring Cloud Contract theo BOM hiện tại, CI dùng dependency cũ do version override.
- Generated contract tests chạy trong IDE nhưng không được Maven Surefire/Failsafe phát hiện.
- Local có SPRING_PROFILES_ACTIVE=dev, còn CI không có nên tải cấu hình khác.
- Consumer test đọc stub artifact mới từ local Maven repository, trong khi CI lấy một version khác từ remote repository.
- Pact provider verification cần Broker URL/token mà CI chưa cấu hình hoặc service account thiếu quyền.

Các khác biệt này không nhất thiết xuất phát từ lỗi nghiệp vụ. Cần xác định **hai môi trường đã biên dịch, resolve dependencies, khởi chạy test và đọc cấu hình như thế nào** trước khi sửa test hoặc thay contract.

Bài này thuộc chương **Chẩn đoán sự cố** của module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, quản lý phiên bản và CI/CD. Trọng tâm là chẩn đoán khác biệt local/CI do phiên bản, classpath và thuộc tính cấu hình trong các workflow đó.

Sau bài học, bạn có thể:

1. Phân loại lỗi theo JDK/build tool, dependency, classpath, test discovery và cấu hình.
2. Thu thập bằng chứng so sánh local với CI mà không lộ secrets.
3. Kiểm tra dependency tree và phiên bản plugin thực sự được sử dụng.
4. Phát hiện lỗi do profile, system property, environment variable hoặc config precedence.
5. Tái lập môi trường CI trên máy cá nhân bằng wrapper và toolchain phù hợp.
6. Làm cho contract test và stub resolution có tính tái lập.
7. Phân biệt lỗi môi trường với incompatibility thực sự giữa consumer và provider.

## 2. Nguyên tắc điều tra: so sánh bằng chứng, không đoán nguyên nhân

Khi local và CI khác kết quả, đừng bắt đầu bằng cách nâng version hàng loạt, xóa cache hoặc nới matcher. Hãy thu thập cùng một nhóm thông tin ở cả hai nơi.

| Nhóm | Cần so sánh | Ví dụ |
|---|---|---|
| Source | Commit, working tree, generated files | SHA của commit, thay đổi chưa commit |
| Java | JDK vendor, version, runtime và compiler | JDK 17 so với 21 |
| Build tool | Maven/Gradle version, wrapper | mvnw -v, gradlew --version |
| Dependencies | Resolved versions và conflict resolution | Pact JVM, SCC, Spring Boot |
| Plugins | Compiler, Surefire/Failsafe, SCC plugin | Plugin version và execution |
| Classpath | Compile/test/runtime classpath | JUnit engine, duplicate libraries |
| Configuration | Profile, env, system properties | SPRING_PROFILES_ACTIVE, user.timezone |
| Runtime | OS, architecture, locale, timezone | Linux CI và Windows local |
| External systems | Repository, Broker, broker credentials | Maven repository, Pact Broker |
| Test execution | Task/goal, filters, parallelism | mvn test so với verify |

Một khác biệt chỉ có ý nghĩa khi có liên hệ tới lỗi. Ví dụ CI chạy Linux và local chạy Windows có thể không quan trọng với một unit test thuần Java, nhưng rất quan trọng nếu script dùng path separator hoặc file name case-sensitive.

### Bằng chứng tối thiểu

Với mỗi môi trường, ghi lại:

- Commit SHA và trạng thái source.
- JDK version/vendor.
- Maven/Gradle version thực tế.
- Các dependency/plugin versions liên quan.
- Lệnh test chính xác.
- Test nào được phát hiện và test nào thực sự chạy.
- Spring profile và tên các property có liên quan (không ghi secret values).
- Lỗi đầu tiên có ý nghĩa, stack trace đầy đủ và thời điểm xuất hiện.

Không so sánh chỉ dòng cuối BUILD SUCCESS hoặc BUILD FAILURE; cần biết cùng một test có được chạy ở hai môi trường hay không.

## 3. JDK, Java toolchain và compiler khác nhau

Java version ảnh hưởng tới compilation, bytecode, reflection, test runtime và một số thư viện.

Ví dụ local:

~~~text
java version: 21
Maven Wrapper: 3.9.x
compiler release: 17
test runtime: JDK 21
~~~

CI:

~~~text
java version: 17
Maven Wrapper: 3.9.x
compiler release: 17
test runtime: JDK 17
~~~

Dù cả hai build ra bytecode Java 17, test runtime vẫn khác nhau. Một dependency hoặc plugin có thể yêu cầu runtime mới hơn; một code path dùng API mới có thể chỉ chạy được trên máy developer.

### 3.1. Kiểm tra JDK thực tế

Các lệnh hữu ích:

~~~bash
java -version
javac -version
./mvnw -v
./gradlew --version
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd -v
.\gradlew.bat --version
~~~

Không chỉ nhìn JAVA_HOME. PATH có thể trỏ tới một java khác; IDE có thể dùng JDK riêng; Maven/Gradle daemon có thể được khởi động bằng runtime khác. Kết quả version từ chính build tool là bằng chứng hữu ích.

### 3.2. Compiler release không phải runtime version

Ví dụ Maven:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Thuộc tính này hướng compiler tạo bytecode/API target Java 17. Nó không tự bảo đảm Maven, plugin hoặc test JVM đang chạy bằng JDK 17.

Gradle toolchain có thể khai báo:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Toolchain giúp chọn JDK cho compile/test tasks theo cấu hình, nhưng vẫn cần kiểm tra Gradle version, toolchain provisioning và runtime thực tế của task.

### 3.3. Dấu hiệu lỗi do JDK

| Triệu chứng | Khả năng liên quan |
|---|---|
| Unsupported class file major version | Runtime hoặc bytecode không tương thích |
| release version not supported | JDK compiler thấp hơn target release |
| Plugin lỗi khi khởi động trên CI | Plugin yêu cầu JDK mới hơn |
| Test dùng API có trên local nhưng không có trên CI | Runtime JDK khác |
| Reflection/module access warning hoặc failure | Khác biệt Java runtime/module behavior |

Không nâng target Java chỉ để làm CI xanh. Xác định baseline Java của dự án, toolchain được hỗ trợ và version mà môi trường deployment sẽ chạy.

## 4. Maven/Gradle Wrapper và build tool version

Máy developer có thể dùng Maven/Gradle cài toàn hệ thống; CI có thể dùng wrapper hoặc ngược lại. Các phiên bản khác nhau có thể thay đổi dependency resolution, plugin behavior, test discovery và task execution.

### Maven Wrapper

Tệp mvnw, mvnw.cmd và .mvn/wrapper/maven-wrapper.properties xác định cách project tải và dùng Maven Wrapper.

Chạy:

~~~bash
./mvnw -v
./mvnw test
./mvnw verify
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd -v
.\mvnw.cmd test
.\mvnw.cmd verify
~~~

### Gradle Wrapper

Tệp gradle/wrapper/gradle-wrapper.properties xác định distribution được wrapper tải.

Chạy:

~~~bash
./gradlew --version
./gradlew test
./gradlew check
~~~

Không thay wrapper bằng version cài sẵn chỉ vì lệnh ngắn hơn. Wrapper giúp developer và CI dùng cùng build tool version, miễn là cả hai thực sự gọi wrapper.

### Dấu hiệu build tool mismatch

- Plugin chạy khác behavior dù source không đổi.
- Một goal/task không tồn tại ở một môi trường.
- Dependency metadata được resolve khác.
- Gradle daemon giữ JDK cũ sau khi JAVA_HOME đã đổi.
- Build local dùng IDE task, còn CI chạy lifecycle khác.

Ghi lại lệnh đầy đủ và wrapper version khi tạo issue. mvn test và mvn verify không tương đương: verify đi qua thêm các lifecycle phases và có thể chạy Failsafe hoặc plugin executions khác.

## 5. Dependency version: khai báo khác với phiên bản thực sự được resolve

Một file pom.xml hoặc build.gradle có thể không thể hiện trực tiếp mọi version cuối cùng. Dependency management, BOM, transitive dependencies, constraints, exclusions và conflict resolution quyết định classpath thực tế.

Ví dụ project khai báo:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-wiremock</artifactId>
</dependency>
~~~

Không có version vì project dựa vào Spring Cloud BOM. Nếu local và CI import BOM khác nhau hoặc một property override bị kích hoạt ở CI, resolved SCC version có thể khác.

### 5.1. Maven dependency tree

~~~bash
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.cloud
./mvnw dependency:tree -Dincludes=au.com.dius.pact
~~~

Có thể xuất tree ra file để so sánh giữa hai môi trường:

~~~bash
./mvnw dependency:tree -DoutputFile=dependency-tree.txt
~~~

Đọc các nhánh để phát hiện:

- Cùng library xuất hiện nhiều version.
- Một dependency bị loại bởi conflict mediation.
- Version bị override bởi dependency management.
- Exclusion loại mất module cần thiết.
- Pact/SCC module không cùng release line.

### 5.2. Gradle dependency insight

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-contract --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency pact-jvm --configuration testRuntimeClasspath
~~~

dependencyInsight giúp hiểu vì sao một version được chọn, ví dụ do constraint, platform/BOM hoặc dependency khác kéo vào.

### 5.3. Những dependency cần chú ý trong contract testing

| Nhóm | Ví dụ thành phần | Vì sao cần so |
|---|---|---|
| Spring Boot | Test starter, auto-configuration | Test context và JUnit integration |
| Spring Cloud | Release train/BOM | SCC và Spring Cloud Stream compatibility |
| Spring Cloud Contract | Maven/Gradle plugin, verifier, stub runner | Generation, provider verification, stub resolution |
| Pact JVM | Consumer DSL, provider verifier, JUnit integration | Pact format/verification behavior |
| JUnit | Jupiter, Platform, Vintage engine | Test discovery và lifecycle |
| Mock server | WireMock hoặc adapter tương ứng | Stub mapping/runtime behavior |
| JSON | Jackson và converters | Serialization/deserialization |
| Messaging | Spring Cloud Stream, binder, test binder | Binding và message conversion |

Không nâng riêng một module Pact/SCC lên version mới nếu các module liên quan chưa được kiểm tra compatibility.

## 6. BOM, dependencyManagement và version override

Một BOM quản lý một tập version đã được phối hợp. Với Spring, release train BOM giúp các module Spring Cloud tương thích với Spring Boot baseline tương ứng.

Ví dụ Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Nếu local có property spring-cloud.version được đặt trong profile nhưng CI không kích hoạt profile đó, BOM được import có thể khác.

Kiểm tra:

- Parent POM version.
- Imported BOM versions.
- Active Maven profiles.
- Gradle platforms/BOMs.
- Dependency constraints.
- Explicit versions ghi đè BOM.
- Plugin dependency versions.

### Đừng nhầm dependency version với plugin version

Maven plugin được cấu hình trong build/plugins và có dependency graph riêng. Một project có thể dùng SCC library version đúng nhưng SCC Maven plugin version khác giữa hai cấu hình hoặc bị kế thừa từ parent POM khác.

Kiểm tra cả plugin spring-cloud-contract-maven-plugin và version của nó. Plugin generation và runtime verifier dependencies cần tương thích. Đừng chỉ so spring-cloud-contract dependency trong tree rồi kết luận plugin đã giống nhau.

## 7. Classpath: compile, test và runtime không giống nhau

Classpath quyết định JVM nạp class nào. Cùng source code có thể chạy khác nếu local và CI có classpath khác.

Một project Java thường có các classpaths:

- Compile classpath: dependency cần để compile source.
- Runtime classpath: dependency khi chạy ứng dụng.
- Test compile classpath: dependency để compile test source.
- Test runtime classpath: dependency khi chạy test.

Contract tests phụ thuộc nhiều vào test runtime classpath: JUnit engine, Spring test, generated test classes, WireMock, Pact verifier, SCC verifier và các message/broker adapters.

### 7.1. Duplicate classes và version collision

Một số lỗi:

- NoSuchMethodError: code compile với API version này nhưng runtime nạp class version khác.
- NoClassDefFoundError: class không có trên runtime classpath hoặc khởi tạo class thất bại.
- ClassNotFoundException: code cố nạp class theo tên nhưng classloader không tìm thấy.
- LinkageError: các binary/API không tương thích.
- ClassCastException giữa hai class cùng tên từ classloader khác nhau.

Không xử lý các lỗi này bằng cách thêm dependency ngẫu nhiên. Tìm class nào được nạp và dependency nào cung cấp nó.

### 7.2. Xem test runtime classpath

Maven:

~~~bash
./mvnw dependency:build-classpath -Dmdep.outputFile=test-classpath.txt
~~~

Goal trên mặc định có thể tạo classpath theo scope được cấu hình; cần chọn scope/test classpath phù hợp với Maven Dependency Plugin version. Kết quả nên được xem như bằng chứng hỗ trợ, không phải lúc nào cũng thay thế classpath mà Surefire thực sự dùng.

Gradle:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Khi cần điều tra sâu, bật log class loading của JVM theo Java version và chỉ trong một lần chạy giới hạn. Log có thể rất lớn; không bật trong mọi CI run.

## 8. JUnit engine và test discovery

Một test có thể chạy trong IDE nhưng không chạy trong CI vì test engine hoặc test provider khác nhau.

Ví dụ:

- Test dùng JUnit 5 nhưng CI chỉ có JUnit 4 provider.
- JUnit Platform engine không có trên test runtime classpath.
- Surefire version cũ không hỗ trợ discovery/configuration đang dùng.
- Failsafe chạy integration tests ở phase integration-test/verify, nhưng CI chỉ gọi test.
- Generated SCC tests có tên class không khớp include/exclude patterns.

### Maven Surefire và Failsafe

Surefire thường chạy unit tests trong test phase. Failsafe thường chạy integration tests trong integration-test và verify phases theo convention/plugin configuration.

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>...</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Nếu generated provider verification tests được cấu hình chạy qua Failsafe, mvn test có thể không chạy chúng; mvn verify mới đi qua phase cần thiết.

### Kiểm tra số test được chạy

So sánh:

- Tổng tests discovered.
- Tests run, skipped, failures và errors.
- Report Surefire/Failsafe.
- Test class names.
- JUnit engine được resolve.
- Include/exclude patterns và tags/groups.

Build xanh với Tests run: 0 không phải bằng chứng contract verification đã pass.

## 9. Generated Spring Cloud Contract tests không được tạo hoặc không được chạy

SCC có thể generate provider tests từ contract DSL trong build lifecycle. Khác biệt giữa local và CI có thể xuất phát từ:

- Contract files không được commit hoặc bị ignore.
- Source contract directory khác.
- Plugin goal không được execute trong CI.
- Profile chứa plugin execution chỉ được bật local.
- Generated source directory không được thêm vào test compilation.
- Generated test naming không khớp Surefire/Failsafe patterns.
- Base test class không nằm trong module/test classpath.
- Test filter loại bỏ generated tests.

### Dấu hiệu

| Quan sát | Cần kiểm tra |
|---|---|
| Local có generated tests, CI không có | Plugin execution, source path, build profile |
| Generated files có nhưng không compile | Generated source registration, dependency/classpath |
| Compile pass nhưng không có test run | Test discovery, naming, engine, filters |
| Test class không tìm được base class | Package/name/configuration và test compile classpath |
| CI chạy test cũ | Clean lifecycle, stale generated output, cache |

Không tự sửa generated test output. Sửa contract source, plugin configuration hoặc base class theo đúng nguyên nhân rồi để build regenerate.

## 10. Pact JVM version và provider verification runtime

Pact JVM có nhiều module theo loại test và JUnit integration. Một project có thể dùng consumer DSL, provider verifier và JUnit support. Nếu version của chúng không được quản lý nhất quán, có thể gặp compile/runtime mismatch hoặc khác biệt behavior.

Các điểm so sánh:

- Pact JVM release line và các module cùng version.
- JUnit 4/JUnit 5 integration module.
- Java runtime baseline.
- Pact specification version được tạo/đọc.
- Provider verifier configuration.
- Pact Broker client/plugin version nếu dùng.

Ví dụ dependency tree cần tập trung vào group au.com.dius.pact:

~~~bash
./mvnw dependency:tree -Dincludes=au.com.dius.pact
~~~

Với Gradle:

~~~bash
./gradlew dependencyInsight --dependency au.com.dius.pact --configuration testRuntimeClasspath
~~~

Nếu local dùng Pact JVM 4.x nhưng CI resolve một module cũ do transitive dependency, provider verification có thể khác. Dùng dependency management để căn các module cùng release line và kiểm tra Java/JUnit compatibility theo version đang chọn.

### Pact Broker configuration

Một số lỗi chỉ xuất hiện trên CI vì Broker URL/token khác:

- Local đọc Pact từ file hoặc môi trường dev.
- CI tải Pact từ Broker.
- Local dùng token developer, CI dùng service token thiếu quyền.
- CI không có network route tới Broker.
- CI dùng consumer/provider version hoặc branch/tag selector khác.

Không in token hoặc toàn bộ authorization header vào log. Chỉ ghi URL host, tên profile/credential reference và trạng thái HTTP an toàn.

## 11. Spring Cloud Contract version và Stub Runner resolution

Với SCC, cần phân biệt:

- SCC DSL/runtime library version.
- Maven/Gradle plugin version.
- Stub Runner version.
- WireMock version hoặc adapter đi kèm.
- Spring Boot/Spring Cloud release train.
- Message verifier và binder integration versions.

Một bộ version không tương thích có thể gây lỗi compile, generated tests, stub mappings hoặc test context startup.

### Stub Runner lấy artifact khác nhau

Ví dụ consumer cấu hình:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Local có thể dùng LOCAL và lấy stub JAR cũ từ ~/.m2/repository; CI dùng REMOTE và tải JAR khác từ artifact repository. Dù ids giống nhau, nội dung stub có thể khác nếu repository cho phép overwrite hoặc snapshot được cập nhật.

Để chẩn đoán:

1. Ghi lại đầy đủ group, artifact, version, classifier.
2. Ghi mode LOCAL/REMOTE và repository root (không ghi credentials).
3. Xác nhận resolved artifact file/version.
4. Kiểm checksum/build metadata nếu có.
5. Xác nhận provider build nào đã publish stub.
6. Kiểm test thực sự khởi động stub trên đúng port.

Không giả định 1.8.0-SNAPSHOT bất biến. Với regression gate cần tái lập, ưu tiên release artifact bất biến và pin version.

## 12. Spring profiles và config precedence

Spring Boot có thể đọc cấu hình từ nhiều nguồn. Một môi trường có thể bật profile hoặc đặt property override mà môi trường kia không có.

Ví dụ:

~~~yaml
spring:
  profiles:
    active: contract-test
stubrunner:
  stubs-mode: LOCAL
~~~

Trong CI:

~~~text
SPRING_PROFILES_ACTIVE=ci
STUBRUNNER_STUBS_MODE=REMOTE
~~~

Property từ command line, system properties, environment variables, config files và các nguồn khác có precedence khác nhau theo Spring Boot version. Một giá trị trong application.yml không nhất thiết là giá trị cuối cùng.

### Các nguồn cấu hình thường gặp

- application.yml / application.properties.
- application-{profile}.yml.
- Environment variables.
- JVM system properties (-D...).
- Command-line arguments (--...).
- External config hoặc config server.
- Test annotations và @DynamicPropertySource.
- Test property sources.

### Cách điều tra

1. Xác nhận active profiles trong cả local và CI.
2. Ghi tên property quan trọng và nguồn cung cấp.
3. Kiểm tra property override từ command line hoặc environment.
4. Kiểm tra test annotations có ghi đè property.
5. Không dump toàn bộ Environment nếu có secret.

Ví dụ property cần so:

| Property | Local | CI |
|---|---|---|
| spring.profiles.active | contract-test | ci |
| stubrunner.stubs-mode | LOCAL | REMOTE |
| server.port | random | random |
| spring.jackson.time-zone | UTC | chưa đặt |
| pactbroker.url | dev broker | CI broker |

Các giá trị trên là ví dụ minh họa. Khi lập bảng thực tế, không điền token/password.

## 13. Environment variables và system properties

Một số property ảnh hưởng trực tiếp đến contract test:

- JAVA_HOME, PATH.
- SPRING_PROFILES_ACTIVE.
- SPRING_CONFIG_LOCATION hoặc SPRING_CONFIG_ADDITIONAL_LOCATION.
- TZ, locale-related variables.
- MAVEN_OPTS, GRADLE_OPTS.
- JAVA_TOOL_OPTIONS.
- Pact Broker URL hoặc credential references.
- Artifact repository configuration.

JAVA_TOOL_OPTIONS hoặc MAVEN_OPTS có thể thêm -D properties mà developer không thấy trong command line của project. Gradle daemon cũng có thể giữ runtime/environment từ thời điểm được khởi động.

### Không dump environment nguyên trạng

Environment variables có thể chứa secrets. Khi debug, chỉ truy xuất các key đã biết là an toàn; với credential keys, chỉ báo có/không hoặc tên secret reference.

Ví dụ báo cáo an toàn:

~~~text
Pact Broker URL configured: yes
Pact Broker token configured: yes
Pact Broker token value: [REDACTED]
SPRING_PROFILES_ACTIVE: ci
JAVA_HOME version: 21
~~~

Không đưa output của env, set, Get-ChildItem Env: hoặc printenv nguyên vẹn vào issue nếu chưa lọc secrets.

## 14. Timezone, locale, encoding và OS differences

Contract test có thể nhạy với format và môi trường:

### Timezone

Một service tạo timestamp theo system default timezone có thể cho kết quả khác local và CI. Hãy dùng Instant/UTC cho thời điểm tuyệt đối, hoặc quy định timezone rõ khi business contract cần local time.

### Locale

Formatting số/tiền/ngày có thể khác locale:

- 1,234.50 so với 1.234,50.
- Tên tháng/ngày theo ngôn ngữ.
- Decimal separator và grouping separator.

Không so sánh chuỗi tiền được format theo locale nếu API contract công bố JSON number hoặc decimal representation riêng.

### Encoding và line endings

Windows, Linux và editor có thể khác newline hoặc default charset. Nếu test đọc resource theo default charset, kết quả có thể khác. Ưu tiên khai báo UTF-8 rõ ràng.

### Filesystem

Linux thường phân biệt chữ hoa/chữ thường trong file names; Windows thường không. File Contracts/Inventory.groovy có thể được tìm thấy trên một máy nhưng không tìm thấy trên CI nếu source thực tế là contracts/inventory.groovy.

### Path separator

Không hard-code đường dẫn Windows hoặc giả định slash theo một OS trong mọi file system operation. Dùng Path/Paths của Java hoặc build tool APIs.

## 15. Test parallelism và shared state

Local có thể chạy test tuần tự; CI thường chạy parallel để tiết kiệm thời gian. Contract tests có thể thất bại do:

- Hai test dùng cùng stub port.
- Nhiều test ghi cùng database record.
- Message queue còn event từ test khác.
- Pact files bị ghi đồng thời vào cùng thư mục.
- Provider state handler dùng shared mutable state.
- Test order dependency bị lộ khi parallel.

Kiểm tra:

- Surefire/Failsafe fork count và parallel settings.
- Gradle maxParallelForks.
- JUnit parallel execution properties.
- Port allocation.
- Database schema/fixture isolation.
- Broker topic/queue/group isolation.
- Pact output directory và file naming.

Nếu lỗi chỉ xuất hiện khi chạy song song, thử tái hiện với cùng parallel settings trên local. Chỉ tạm tắt parallelism để khoanh vùng; sau đó sửa shared state hoặc resource collision thay vì giữ test suite chạy tuần tự vô thời hạn.

## 16. Clean build, cache và generated artifacts

Một local build có thể pass nhờ output cũ:

- Generated tests từ lần build trước.
- Stub JAR cũ trong local Maven repository.
- Gradle build cache.
- IDE output directory.
- Test report cũ bị đọc nhầm.

CI thường dùng workspace sạch hơn, vì vậy phát hiện lỗi phụ thuộc stale artifacts.

### Phân biệt cache hợp lệ và cache che lỗi

Cache dependency/build là cơ chế tối ưu, không tự động là lỗi. Cần xác định artifact nào được dùng và liệu nó có thể thay đổi ngoài source revision hay không.

Các bước kiểm tra có kiểm soát:

1. Chạy clean build trong một worktree/checkout sạch.
2. Kiểm tra generated source được tạo trong cùng build.
3. Xác định stub artifact thực tế được resolve.
4. Chạy test với dependency/cache policy giống CI.
5. Chỉ xóa một cache cụ thể khi có bằng chứng nó chứa artifact lỗi hoặc stale.

Không xóa toàn bộ ~/.m2 hoặc Gradle caches như phản xạ đầu tiên. Việc đó có thể làm build lâu hơn và che mất thông tin về artifact đã resolve.

## 17. So sánh local và CI theo từng lớp

Một ma trận điều tra giúp thu hẹp phạm vi:

| Bước | Local | CI | Kết luận cần rút ra |
|---|---|---|---|
| Checkout | Commit A | Commit A? | Cùng source không? |
| JDK | 21 | 17 | Runtime/compiler có giống? |
| Wrapper | Maven 3.9.x | Maven 3.9.x? | Cùng build tool? |
| Dependency | SCC 4.x | SCC 4.y | Có version drift? |
| Test discovery | 24 tests | 0 tests | Có cùng test chạy? |
| Profile | contract-test | ci | Property nào đổi? |
| Stub | LOCAL artifact X | REMOTE artifact Y | Có cùng stub content? |
| Broker | local/dev | CI endpoint | Credentials/network/permissions? |
| OS | Windows | Linux | Path/case/encoding? |
| Parallelism | 1 fork | 4 forks | Shared resource? |

Đừng thay đổi nhiều lớp trong cùng một lần. Nếu đổi JDK, BOM, plugin, profile và test parallelism đồng thời, sẽ khó biết thay đổi nào giải quyết lỗi.

## 18. Ví dụ 1: local pass, CI fail do Pact/JUnit classpath

**Triệu chứng:** Developer chạy provider verification trong IDE thành công. CI báo không tìm thấy test hoặc chạy 0 tests.

Local:

~~~text
JDK: 21
JUnit Jupiter engine: present
IDE runner: JUnit Platform
Provider verification: discovered
~~~

CI:

~~~text
JDK: 17
Surefire: older configured version
JUnit Platform engine: missing or not selected
Provider verification: 0 tests
~~~

### Cách điều tra

1. Đọc Surefire/Failsafe reports để xác nhận số test được chạy.
2. Kiểm dependency tree của JUnit API, engine và Pact JUnit integration.
3. So Surefire/Failsafe versions.
4. Kiểm tra CI gọi test, integration-test hay verify.
5. Xác nhận provider verification test có được generate/compile không.

### Hướng khắc phục

- Quản lý JUnit API/engine và Pact integration versions nhất quán.
- Dùng Maven Wrapper.
- Cấu hình Surefire/Failsafe phù hợp với JUnit Platform và lifecycle mong muốn.
- Đảm bảo CI chạy đúng phase có generated provider tests.
- Thêm kiểm soát để build không xanh nếu contract verification bắt buộc nhưng không có test nào được phát hiện.

Không kết luận provider behavior đúng chỉ vì CI không có test failure; 0 tests là thiếu bằng chứng.

## 19. Ví dụ 2: consumer dùng stub khác nhau do LOCAL/REMOTE

**Triệu chứng:** Local consumer test pass, CI trả 404 từ stub cho một request.

Local:

~~~text
ids: com.example.platform:inventory-service:1.8.0:stubs:8085
mode: LOCAL
resolved: ~/.m2/.../inventory-service-1.8.0-stubs.jar
~~~

CI:

~~~text
ids: com.example.platform:inventory-service:1.8.0:stubs:8085
mode: REMOTE
resolved: corporate artifact repository
~~~

Hai JAR cùng tên có thể khác nội dung nếu release artifact bị overwrite hoặc cache cục bộ giữ file cũ.

### Cách điều tra

1. Ghi resolved artifact path, repository và checksum.
2. Xác nhận provider build đã publish artifact version đó.
3. So nội dung mappings giữa local và CI artifact.
4. Kiểm request thực tế có match mapping không.
5. Kiểm port/base URL của consumer client.

### Hướng khắc phục

- Không overwrite release version.
- Dùng version immutable cho regression tests.
- Publish stub sau provider verification.
- Ghi provider build/commit metadata cùng artifact.
- Làm rõ khi nào dùng LOCAL cho developer và REMOTE cho CI.

Không nới request matcher nếu nguyên nhân thực tế là CI tải nhầm artifact.

## 20. Ví dụ 3: Spring profile làm thay đổi Pact Broker hoặc provider URL

**Triệu chứng:** Local lấy Pact từ Broker dev và verify pass; CI báo 401/403 hoặc không kết nối được.

Khả năng:

- Profile contract-test bật local, CI dùng ci.
- Broker URL khác.
- CI secret chưa được cấp hoặc service account thiếu quyền.
- CI network không truy cập Broker.
- Consumer/provider version hoặc branch/tag selector khác.

### Cách điều tra

So sánh an toàn:

| Thuộc tính | Local | CI |
|---|---|---|
| Active profile | contract-test | ci |
| Broker host | broker-dev | broker-ci |
| Token configured | yes | yes/no |
| Token value | redacted | redacted |
| Provider version | local build id | CI build id |
| Consumer branch | feature branch | branch CI |

Phân loại:

- DNS/timeout: network hoặc host.
- 401: credentials thiếu/sai.
- 403: identity có thể đã xác thực nhưng thiếu quyền.
- Pact not found: selector/version/branch/tag hoặc publication.
- Verification mismatch: provider response/message không khớp Pact.

Không dùng token của developer trong CI. Dùng service credential có quyền tối thiểu, được lưu trong secret store.

## 21. Ví dụ 4: timezone và decimal làm contract mismatch

Provider response:

~~~json
{
  "createdAt": "2026-12-12T10:15:30+07:00",
  "amount": "1.234,50"
}
~~~

Consumer contract mong:

~~~json
{
  "createdAt": "2026-12-12T03:15:30Z",
  "amount": "1234.50"
}
~~~

Local profile có timezone/locale khác CI. Nếu provider dùng system defaults để format string, output có thể khác.

### Cách khắc phục

- Dùng Instant/UTC cho timestamp tuyệt đối.
- Dùng BigDecimal cho tiền và quy định rõ serialization/scale.
- Không format số theo default locale trong API payload.
- Đặt timezone/locale tường minh nếu behavior yêu cầu.
- Dùng test cases có boundary và kiểm cả type/value.

Không làm matcher quá rộng để chấp nhận mọi định dạng nếu API contract cần một format ổn định.

## 22. Tái lập CI trên máy cá nhân

Mục tiêu là chạy cùng commit, cùng toolchain, cùng lệnh và cùng cấu hình an toàn.

Một quy trình:

1. Checkout đúng commit SHA.
2. Dùng wrapper trong repository.
3. Dùng JDK/toolchain giống CI.
4. Dùng profile và non-secret properties giống CI.
5. Dùng cùng dependency repositories và resolution policy.
6. Chạy đúng Maven goal/Gradle task.
7. Chạy với cùng test filters và parallel settings.
8. Resolve cùng stub/Pact artifact versions.
9. Nếu cần, chạy trong container có OS tương đương CI.

Ví dụ:

~~~bash
git rev-parse HEAD
java -version
./mvnw -v
./mvnw -Pci -DskipTests=false verify
~~~

Tên profile ci chỉ là ví dụ. Không truyền secret trực tiếp vào command line vì shell history/process listings có thể làm lộ giá trị. Dùng secret manager hoặc file cấu hình bảo vệ theo quy trình của tổ chức.

### Container hóa môi trường

Một Docker image build có thể khóa JDK, OS libraries và build tools. Tuy nhiên:

- Image phải được pin bằng version hoặc digest.
- Maven/Gradle Wrapper vẫn nên được dùng.
- Không nhúng credentials vào image layer.
- Phải cân nhắc network/repository access.
- Volume cache có thể làm thay đổi behavior nếu chứa artifacts stale.

Container giảm khác biệt OS/toolchain nhưng không tự giải quyết dependency drift hoặc external service configuration.

## 23. Dependency locking và reproducible builds

Để giảm chênh lệch giữa các lần chạy:

- Dùng Maven/Gradle Wrapper.
- Dùng BOM/platform có version rõ.
- Pin plugin versions.
- Dùng dependency lockfiles nếu build tool/project áp dụng.
- Dùng artifact release bất biến.
- Kiểm tra dependency verification/checksum khi phù hợp.
- Không phụ thuộc dynamic versions hoặc floating snapshots trong release gate.
- Lưu resolved dependency reports trong CI.

### Maven

Maven thường dựa vào dependency management và explicit versions; có thể xuất dependency tree để ghi lại kết quả resolve. Dùng repository policy không overwrite release artifacts.

### Gradle

Gradle hỗ trợ dependency locking và dependency verification. Khi bật locking, cập nhật lock state có chủ đích và review trong pull request. Không regenerate lockfiles ngầm trong CI.

Reproducibility không chỉ là pin version. Còn phải kiểm soát JDK, wrapper, plugins, environment properties, generated inputs và external artifact immutability.

## 24. Cách thu thập diagnostic report an toàn

Một CI diagnostic artifact có thể chứa:

~~~text
Build metadata:
  commit: <sha>
  branch: <branch>
  java: <vendor + version>
  maven/gradle: <wrapper version>

Resolved dependencies:
  spring-boot: <version>
  spring-cloud: <version>
  spring-cloud-contract: <version>
  pact-jvm: <version>
  junit-platform: <version>

Test execution:
  command/task: <exact command>
  discovered: <count>
  passed/failed/skipped: <counts>

Configuration:
  active profiles: <names>
  broker configured: <yes/no>
  broker token configured: <yes/no; value redacted>
  stub mode: <LOCAL/REMOTE>
  stub coordinates: <GAVC>

Environment:
  OS: <name/version>
  timezone: <zone>
  locale: <locale>
  encoding: <charset>
~~~

Không đưa vào report:

- Password/token/API key.
- Authorization headers.
- Private key/certificate contents.
- Full environment dump.
- Production payload chứa PII hoặc dữ liệu nhạy cảm.
- Repository URLs có credential nhúng trong URL.

Giữ stack trace và dependency reports theo retention policy; chỉ chia sẻ cho người có quyền truy cập phù hợp.

## 25. Quy trình xử lý khi local pass nhưng CI fail

Áp dụng thứ tự sau để khoanh vùng:

### Bước 1: xác nhận cùng source và test

- Commit SHA có giống nhau không?
- Working tree local có thay đổi chưa commit không?
- Cùng test class/test method có được chạy không?
- CI có chạy đúng goal/task không?

### Bước 2: so toolchain

- JDK vendor/version.
- Compiler release/toolchain.
- Maven/Gradle Wrapper.
- OS/architecture khi có liên quan.

### Bước 3: so resolved dependencies và plugins

- Spring Boot/Cloud BOM.
- SCC plugin/verifier/Stub Runner.
- Pact JVM modules.
- JUnit API/engine/platform.
- Surefire/Failsafe hoặc Gradle test configuration.

### Bước 4: so configuration

- Active profiles.
- Environment/system properties.
- Config locations.
- Broker/repository URLs và quyền truy cập.
- Stub mode và GAVC.

### Bước 5: so runtime và external dependencies

- Timezone/locale/encoding.
- Port/network.
- Broker readiness và repository availability.
- Parallelism/shared state.

### Bước 6: tái lập và sửa một nguyên nhân

- Chạy local với cấu hình gần CI.
- Tạo thay đổi nhỏ, có mục tiêu.
- Chạy lại test bị ảnh hưởng.
- Xác nhận diagnostic evidence đã thay đổi đúng.
- Sau đó chạy lại pipeline phù hợp.

Không sửa contract expectation trước khi xác định actual provider behavior và resolved contract/stub version.

## 26. Bảng triệu chứng và hướng chẩn đoán nhanh

| Triệu chứng | Lớp cần kiểm tra đầu tiên |
|---|---|
| Unsupported class file major version | JDK/runtime và plugin bytecode compatibility |
| NoSuchMethodError | Resolved dependency/classpath |
| ClassNotFoundException | Test runtime classpath hoặc classloader |
| CI chạy 0 tests | JUnit engine, Surefire/Failsafe, filters, lifecycle |
| SCC generated tests không xuất hiện | Plugin execution, contract source path, profile |
| Pact verification không tìm thấy Pact | Broker URL, branch/version/tag selector, publication |
| Pact verifier 401/403 | CI credentials và Broker permissions |
| Stub Runner không tìm thấy artifact | GAVC, repository root, credentials, mode |
| Stub trả response cũ | Artifact immutability, cache, resolved version |
| Local pass, CI mismatch JSON | Config/profile, serialization, timezone/locale |
| Chỉ fail trên Linux | File case, path, permissions, shell behavior |
| Chỉ fail khi parallel | Shared state, ports, queues, test isolation |
| mvn test xanh, mvn verify fail | Failsafe hoặc plugin chạy ở phase sau |
| CI compile pass nhưng runtime fail | Runtime classpath, test JVM, environment properties |

## 27. Anti-pattern khi sửa lỗi môi trường

| Anti-pattern | Vì sao không nên | Thay thế |
|---|---|---|
| Nâng mọi dependency cùng lúc | Không xác định được version nào gây lỗi | So dependency tree và nâng có mục tiêu |
| Xóa toàn bộ Maven/Gradle cache ngay | Mất bằng chứng và tăng thời gian build | Xác định artifact/cache cụ thể |
| Chạy IDE test thay cho CI command | Có thể dùng runner/classpath khác | Chạy wrapper và task giống CI |
| Nới Pact/SCC matcher để pass | Che khác biệt behavior thật | Kiểm actual response và contract version |
| Dùng dynamic version trong regression gate | Mỗi lần có thể resolve artifact khác | Pin immutable version |
| In toàn bộ environment | Có thể lộ secrets | Allowlist key an toàn và redact |
| Tắt provider verification khi CI fail | Mất release evidence | Sửa toolchain/config/test setup |
| Tắt parallelism vĩnh viễn | Che shared-state bug | Cô lập resource và test data |
| Hard-code local path/port | Không portable | Dùng test config và dynamic allocation |
| Bỏ qua test count bằng 0 | Pipeline xanh giả | Kiểm soát expected test discovery |

## 28. Bài tập thực hành: chẩn đoán CI fail

**Bối cảnh:** order-service có consumer tests dùng Pact JVM và SCC Stub Runner. Developer báo tất cả test pass trên laptop, nhưng CI thất bại.

Thông tin ban đầu:

| Thuộc tính | Local | CI |
|---|---|---|
| Commit | a1b2c3d | a1b2c3d |
| JDK | 21 | 17 |
| Build | Maven Wrapper 3.9.x | Maven Wrapper 3.9.x |
| Spring profile | contract-test | ci |
| Stub mode | LOCAL | REMOTE |
| Stub version | 1.8.0-SNAPSHOT | 1.8.0-SNAPSHOT |
| Pact Broker token | configured | configured |
| Test result | 42 passed | 38 passed, 4 errors |

CI error đầu tiên:

~~~text
NoSuchMethodError:
  org.springframework.cloud.contract....
~~~

### Yêu cầu

1. Vì sao cùng commit vẫn có thể khác kết quả?
2. Vì sao JDK khác chưa chắc là nguyên nhân trực tiếp của NoSuchMethodError?
3. Cần xuất dependency tree nào để kiểm tra SCC version?
4. Vì sao cùng 1.8.0-SNAPSHOT có thể tải nội dung khác nhau ở LOCAL và REMOTE?
5. Cần kiểm tra profile ci khác contract-test ở property nào?
6. Làm thế nào xác minh cả hai môi trường chạy cùng test set?
7. Vì sao không nên in Pact Broker token để debug?
8. Đề xuất thứ tự điều tra trước khi nâng dependency.
9. Sau khi tìm ra dependency conflict, làm sao khóa version để CI tái lập?
10. Những test nào cần chạy với broker thật thay vì chỉ Test Binder/Stub Runner?

### Gợi ý phương pháp

Không chọn một nguyên nhân chỉ từ bảng ban đầu. NoSuchMethodError ưu tiên kiểm tra classpath/version; JDK, profile và stub source là các khác biệt cần được ghi nhận và loại trừ theo bằng chứng.

## 29. Checklist trước khi kết luận lỗi do môi trường

- [ ] Local và CI đang dùng cùng commit SHA.
- [ ] Working tree local không chứa thay đổi chưa commit ảnh hưởng test.
- [ ] Cùng JDK vendor/version hoặc toolchain đã được kiểm soát.
- [ ] Compiler release và test runtime được phân biệt rõ.
- [ ] Cả hai dùng Maven/Gradle Wrapper.
- [ ] Cùng build goal/task và test filters.
- [ ] Surefire/Failsafe hoặc Gradle test task versions/configuration tương thích.
- [ ] Cùng JUnit API/engine/platform dependencies.
- [ ] Cùng Spring Boot/Cloud BOM và resolved SCC versions.
- [ ] Các Pact JVM modules dùng version tương thích.
- [ ] Test runtime classpath không có duplicate/conflicting libraries.
- [ ] Generated SCC tests được tạo, compile và thực sự chạy.
- [ ] Số test discovered/passed/failed được so sánh.
- [ ] Active Spring profiles được xác nhận.
- [ ] System properties và environment variables liên quan được so sánh an toàn.
- [ ] Stub mode, GAVC, repository và resolved artifact được ghi nhận.
- [ ] Pact Broker URL/permissions được kiểm tra mà không lộ token.
- [ ] Timezone, locale, encoding, filesystem behavior được xem xét.
- [ ] Parallelism, ports, queues và shared state được kiểm tra.
- [ ] Cache chỉ bị xóa khi có bằng chứng cụ thể.
- [ ] Release tests dùng version/artifact bất biến khi cần tái lập.
- [ ] Có diagnostic report an toàn cho lần chạy tiếp theo.

## 30. Tổng kết

Khác biệt giữa máy cá nhân và CI thường đến từ một hoặc nhiều lớp: JDK/toolchain, Maven/Gradle Wrapper, dependency/BOM, plugin, test runtime classpath, test discovery, Spring profiles, system properties, environment variables, OS hoặc external artifacts. Với contract testing Java/Spring, các khác biệt này có thể làm SCC generated tests không được chạy, Pact verifier dùng dependency khác, Stub Runner tải nhầm stub hoặc message tests đọc cấu hình khác nhau.

Điều tra hiệu quả bắt đầu bằng việc xác nhận cùng source và cùng test, sau đó so toolchain, resolved dependencies/plugins, classpath, configuration và runtime. Dùng dependency tree/dependency insight, test reports, wrapper versions và diagnostic report đã lọc secrets để tìm nguyên nhân. Chỉ thay đổi một yếu tố có bằng chứng liên quan; không nới contract matcher hoặc nâng hàng loạt dependency để che dấu khác biệt.

Khi pin JDK/build tool, quản lý BOM và plugin versions, khóa dependencies khi phù hợp, dùng artifact release bất biến, ghi nhận resolved Pact/stub versions và tái lập lệnh CI trên local, contract test trở nên dễ chẩn đoán và đáng tin cậy hơn. Build xanh chỉ có ý nghĩa khi đúng tests đã được phát hiện và chạy trên đúng contracts, dependencies và cấu hình mà pipeline dự định xác minh.
