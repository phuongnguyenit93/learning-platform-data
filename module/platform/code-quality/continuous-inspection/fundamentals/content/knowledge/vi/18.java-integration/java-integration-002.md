# Khai báo plugin kiểm tra và dependency chỉ dành cho phân tích

Trong dự án Java, công cụ kiểm tra chất lượng thường được tích hợp thông qua build tool như Gradle hoặc Maven. Cần phân biệt plugin của build với dependency của ứng dụng: plugin và thư viện phân tích phục vụ quá trình build, kiểm tra hoặc phân tích mã; chúng thường không cần xuất hiện trong runtime classpath hay gói triển khai của ứng dụng. Khai báo đúng vị trí giúp pipeline chạy được các rule cần thiết mà không làm tăng dependency runtime, gây xung đột phiên bản hoặc đưa công cụ phát triển vào sản phẩm.

Trong quy trình đánh giá chất lượng mã liên tục, nhóm có thể tích hợp Checkstyle, PMD, SpotBugs, Error Prone hoặc scanner như SonarScanner. Mỗi công cụ có cách khai báo plugin, engine, rule set và extension riêng. Điều quan trọng là quản lý riêng phiên bản plugin và phiên bản engine, hiểu dependency được phân giải vào classpath nào, đồng thời gắn kết quả phân tích với đúng commit, test report và quality gate.

## 1. Phân biệt plugin build, engine phân tích và dependency ứng dụng

Một dự án Java có thể chứa nhiều nhóm thành phần:

| Thành phần | Mục đích | Ví dụ vị trí khai báo |
|---|---|---|
| Build plugin | Thêm task hoặc tích hợp công cụ vào vòng đời build | `plugins {}` trong Gradle; `<build><plugins>` trong Maven |
| Analysis engine | Thực hiện kiểm tra mã hoặc cung cấp bộ phân tích cho plugin | Configuration riêng như `checkstyle`, `pmd`, `errorprone`; dependency trong plugin của Maven |
| Rule set hoặc analyzer extension | Bổ sung quy tắc hoặc detector cho engine | Plugin-specific configuration như `spotbugsPlugins` hoặc `<plugin><dependencies>` |
| Dependency ứng dụng | Cung cấp API và thư viện mà mã sản phẩm sử dụng | `implementation`, `api`, `runtimeOnly` trong Gradle; `<dependencies>` trong Maven |
| Dependency chỉ cần lúc biên dịch | Cung cấp kiểu hoặc annotation cho compiler nhưng không cần khi chạy ứng dụng | `compileOnly` trong Gradle; `provided` trong Maven |
| Dependency của bộ kiểm thử | Dùng khi biên dịch hoặc chạy test | `testImplementation`, `testRuntimeOnly` trong Gradle; scope `test` trong Maven |

Không phải cứ một thư viện được dùng bởi công cụ phân tích là phải khai báo trong dependency của ứng dụng. Plugin có thể tạo classpath riêng và tự tải engine hoặc extension. Nếu đưa nhầm thư viện phân tích vào `implementation` hoặc dependency mặc định của Maven, nó có thể đi vào classpath runtime hoặc artifact triển khai, dù ứng dụng không cần đến nó.

### Ba lớp cần nhận diện

1. **Plugin:** tích hợp công cụ vào Gradle hoặc Maven, tạo task, goal hay gắn kiểm tra vào lifecycle.
2. **Engine và rule:** thực hiện phân tích, ví dụ bộ kiểm tra Checkstyle hoặc engine SpotBugs.
3. **Mã ứng dụng:** source code và dependency thực sự cần để biên dịch, kiểm thử hoặc chạy sản phẩm.

Một plugin có thể quản lý engine ở classloader riêng. Một số plugin lại cần dependency bổ sung để nhận diện annotation hoặc mở rộng rule. Hãy xem tài liệu của plugin cụ thể để biết configuration nào được tạo ra và classpath nào nhận dependency.

## 2. Quy tắc chọn vị trí khai báo dependency

Trước khi thêm một dependency, hãy xác định nó được dùng ở giai đoạn nào:

- Nếu nó thêm task hoặc tích hợp build tool, khai báo plugin ở cấu hình plugin.
- Nếu nó là engine hoặc extension chỉ được công cụ phân tích nạp, dùng configuration riêng của plugin hoặc dependency nằm bên trong khai báo plugin của Maven.
- Nếu mã nguồn trực tiếp tham chiếu kiểu hoặc annotation trong thư viện, dùng scope phù hợp với nhu cầu biên dịch và runtime; thường là `compileOnly` hoặc `provided` nếu không cần thư viện khi chạy.
- Nếu nó chỉ được test sử dụng, đặt trong cấu hình test.
- Nếu ứng dụng thực sự gọi API của thư viện khi chạy, khai báo dependency runtime phù hợp.

Ví dụ, một dự án dùng SpotBugs để phân tích bytecode có thể cần plugin SpotBugs và một detector bổ sung. Detector đó thuộc môi trường của SpotBugs, không phải thư viện nghiệp vụ của ứng dụng. Trong khi đó, nếu source code có sử dụng annotation từ `spotbugs-annotations`, compiler cần nhìn thấy annotation đó; dependency có thể được khai báo `compileOnly` nếu annotation không cần ở runtime.

Không nên chọn scope chỉ để làm dependency tree ngắn hơn. Scope phải phản ánh cách mã hoặc công cụ thực sự sử dụng thư viện.

## 3. Gradle: khai báo plugin kiểm tra

Gradle cung cấp Plugin DSL để khai báo plugin build với ID và phiên bản rõ ràng. Plugin chuẩn `java`, `checkstyle` và `pmd` được Gradle cung cấp; các plugin ngoài như SpotBugs, Error Prone hoặc SonarQube cần được khai báo theo ID và phiên bản tương thích.

Ví dụ với `build.gradle.kts`:

```kotlin
plugins {
    java
    checkstyle
    pmd
    id("com.github.spotbugs") version "<spotbugs-gradle-plugin-version>"
    id("net.ltgt.errorprone") version "<errorprone-gradle-plugin-version>"
    id("org.sonarqube") version "<sonarqube-gradle-plugin-version>"
}
```

Các chuỗi trong dấu ngoặc nhọn là chỗ thay bằng phiên bản đã được dự án lựa chọn và kiểm tra tương thích. Không dùng `latest.release` hoặc bỏ phiên bản trong cấu hình build cần tái hiện kết quả. Plugin DSL giúp việc quản lý plugin rõ ràng hơn so với khai báo thủ công trong `buildscript`.

### Quản lý nguồn plugin

Trong `settings.gradle.kts`, có thể khai báo nơi Gradle tìm plugin:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Chỉ thêm repository mà tổ chức cho phép sử dụng. Nếu dùng repository nội bộ, cần bảo đảm plugin và dependency được proxy hoặc kiểm soát theo chính sách chuỗi cung ứng phần mềm.

### Dự án nhiều module

Với multi-project build, có thể khai báo phiên bản plugin tập trung ở root bằng `apply false`, sau đó áp dụng tại module cần kiểm tra. Cách tổ chức này tránh mỗi module tự chọn một phiên bản khác nhau.

```kotlin
plugins {
    id("com.github.spotbugs") version "<spotbugs-gradle-plugin-version>" apply false
    id("org.sonarqube") version "<sonarqube-gradle-plugin-version>" apply false
}
```

Module con áp dụng plugin bằng ID đã được quản lý ở root. Nếu toàn bộ module đều phải tuân theo cùng rule, nên dùng convention plugin hoặc cấu hình tập trung để giảm trôi lệch. Nếu module có ngôn ngữ, loại artifact hoặc rủi ro khác nhau, hãy xác định phạm vi áp dụng rõ ràng thay vì áp plugin toàn repository một cách máy móc.

## 4. Gradle: khai báo engine và dependency chỉ dành cho phân tích

Các plugin Gradle thường tạo configuration riêng để tải engine hoặc extension. Những configuration này tách biệt với `implementation` và `runtimeOnly` của ứng dụng.

### Checkstyle và PMD

Plugin `checkstyle` và `pmd` của Gradle cung cấp các task kiểm tra và configuration tương ứng. Có thể đặt phiên bản engine, rule set và file cấu hình:

```kotlin
checkstyle {
    toolVersion = "<checkstyle-engine-version>"
    configFile = rootProject.file("config/checkstyle/checkstyle.xml")
}

pmd {
    toolVersion = "<pmd-engine-version>"
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

`toolVersion` xác định engine được task sử dụng. File cấu hình và rule set nên được quản lý cùng repository để reviewer biết tiêu chí áp dụng cho commit. Nếu cần module rule tùy chỉnh, hãy thêm nó vào configuration mà plugin Checkstyle hoặc PMD hỗ trợ, sau khi xác minh cơ chế nạp plugin của phiên bản đang dùng.

### SpotBugs và detector bổ sung

SpotBugs phân tích bytecode Java để tìm lỗi tiềm ẩn. Plugin Gradle tích hợp task SpotBugs vào build; phiên bản plugin Gradle và phiên bản engine SpotBugs là hai khái niệm riêng.

Ví dụ minh họa:

```kotlin
spotbugs {
    toolVersion.set("<spotbugs-engine-version>")
}

dependencies {
    // Extension được nạp bởi SpotBugs, không phải dependency runtime của ứng dụng.
    spotbugsPlugins("com.example:custom-spotbugs-detector:<detector-version>")
}
```

Configuration `spotbugsPlugins` được plugin SpotBugs cung cấp cho các extension detector. Tên configuration và cú pháp DSL có thể phụ thuộc phiên bản plugin; kiểm tra tài liệu tương ứng trước khi áp dụng. Nếu không có detector bổ sung, không cần khai báo dependency này.

### Error Prone

Error Prone kiểm tra mã Java trong quá trình biên dịch thông qua tích hợp compiler. Với plugin Gradle tương ứng, engine thường được khai báo trong configuration `errorprone`:

```kotlin
dependencies {
    errorprone("com.google.errorprone:error_prone_core:<errorprone-engine-version>")
}
```

Dependency này phục vụ compiler analysis. Nó không nên được đưa vào `implementation` chỉ để compiler có thể chạy Error Prone. Plugin sẽ cấu hình compiler task theo cơ chế của mình. Hãy kiểm tra ma trận tương thích giữa plugin, phiên bản Error Prone, JDK và Gradle trước khi nâng cấp.

### Annotation được source sử dụng

Nếu source code trực tiếp sử dụng annotation của thư viện phân tích, đó là nhu cầu compile-time của mã nguồn. Ví dụ:

```kotlin
dependencies {
    compileOnly("com.github.spotbugs:spotbugs-annotations:<annotations-version>")
}
```

`compileOnly` giúp compiler tìm thấy annotation mà không mặc định đưa thư viện vào runtime classpath. Nếu ứng dụng hoặc framework thực sự đọc annotation lúc chạy, scope này không phù hợp; cần đánh giá lại nhu cầu runtime. Dependency annotation cũng khác với engine SpotBugs: một cái cung cấp kiểu cho source, cái kia thực hiện phân tích.

## 5. Gradle: tích hợp task và báo cáo vào vòng đời build

Mục tiêu là để kiểm tra được gọi nhất quán ở local và CI. Các plugin Checkstyle và PMD thường tích hợp task vào lifecycle `check`; plugin SpotBugs có thể gắn task vào verification tùy phiên bản và cấu hình. Error Prone thường chạy khi compile. Scanner như SonarQube có task phân tích riêng.

Một số lệnh kiểm tra phổ biến:

```bash
./gradlew clean check
./gradlew <analysis-task>
```

Tên task phân tích phụ thuộc plugin và phiên bản. Hãy xác nhận task thực tế bằng danh sách task Gradle của dự án và tài liệu plugin. Nếu CI chỉ chạy `build` nhưng task phân tích không được nối với lifecycle đó, báo cáo có thể không được tạo. Có thể tạo một task verification tổng hợp hoặc gọi rõ các task cần thiết trong pipeline.

### Báo cáo và điều kiện thất bại

Mỗi công cụ có định dạng báo cáo và thuộc tính riêng. Nên cấu hình tối thiểu:

- Báo cáo máy đọc được như XML hoặc SARIF nếu công cụ hỗ trợ.
- Báo cáo HTML để reviewer xem thuận tiện khi cần.
- Vị trí file ổn định trong thư mục build để CI thu artifact.
- Quy tắc xử lý lỗi hoặc warning phù hợp với giai đoạn áp dụng.
- Baseline hoặc suppression có lý do và được review nếu công cụ hỗ trợ.

Không nên cấu hình tất cả cảnh báo thành lỗi chặn ngay khi mới đưa công cụ vào một codebase có nhiều nợ cũ. Có thể bắt đầu bằng việc thu baseline, áp gate cho mã mới, rồi tăng mức nghiêm ngặt theo dữ liệu và năng lực xử lý. Tuy nhiên, lỗi nghiêm trọng hoặc vấn đề bảo mật cần tuân theo chính sách rủi ro của dự án.

## 6. Maven: khai báo plugin kiểm tra trong build

Trong Maven, plugin build được khai báo bên trong `<build><plugins>`. Có thể quản lý phiên bản tập trung ở `<pluginManagement>` trong parent POM, sau đó khai báo plugin thực sự được áp dụng trong `<plugins>`.

Ví dụ với Checkstyle:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>${checkstyle-maven-plugin.version}</version>
      <configuration>
        <configLocation>config/checkstyle/checkstyle.xml</configLocation>
        <consoleOutput>true</consoleOutput>
        <failOnViolation>true</failOnViolation>
      </configuration>
      <executions>
        <execution>
          <id>check-source-style</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Ví dụ sử dụng property để quản lý phiên bản; property cần được định nghĩa ở phần `<properties>` hoặc parent POM. Gắn goal vào phase `verify` giúp lệnh `mvn verify` gọi kiểm tra theo lifecycle. Dự án cũng có thể gọi goal trực tiếp để chạy ở bước riêng.

### Phân biệt project dependency và plugin dependency

Maven có hai vị trí thường dễ nhầm:

```xml
<dependencies>
  <!-- Dependency của mã ứng dụng hoặc test -->
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>...</groupId>
      <artifactId>...</artifactId>
      <version>...</version>
      <dependencies>
        <!-- Dependency dành cho chính plugin và extension của nó -->
      </dependencies>
    </plugin>
  </plugins>
</build>
```

`<dependencies>` ở cấp project tham gia vào classpath của ứng dụng theo scope đã chọn. `<dependencies>` nằm bên trong một khai báo plugin được phân giải cho plugin realm, phục vụ plugin đó và các extension của nó. Không nên chuyển dependency ứng dụng vào plugin dependencies chỉ để tránh runtime; cũng không nên đặt engine phân tích ở cấp project nếu plugin đã có cơ chế dependency riêng.

## 7. Maven: thêm extension cho công cụ phân tích

Một số công cụ cho phép thêm detector hoặc rule extension bằng cách khai báo dependency bên trong plugin. Ví dụ khái niệm với SpotBugs Maven Plugin:

```xml
<plugin>
  <groupId>com.github.spotbugs</groupId>
  <artifactId>spotbugs-maven-plugin</artifactId>
  <version>${spotbugs-maven-plugin.version}</version>
  <configuration>
    <effort>Max</effort>
    <threshold>Low</threshold>
  </configuration>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>custom-spotbugs-detector</artifactId>
      <version>${custom-spotbugs-detector.version}</version>
    </dependency>
  </dependencies>
  <executions>
    <execution>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

Dependency detector ở đây thuộc plugin SpotBugs, không phải project dependency. Ví dụ dùng tọa độ artifact minh họa; cần thay bằng extension thực tế mà phiên bản plugin hỗ trợ. Không phải mọi thư viện rule đều tương thích với mọi engine. Nếu công cụ không hỗ trợ extension theo cách này, hãy dùng cơ chế cấu hình chính thức của nó.

### Các plugin khác

Maven có thể tích hợp PMD, Checkstyle, SpotBugs và các công cụ khác bằng plugin tương ứng. Khi chọn plugin:

- Khai báo phiên bản plugin tường minh.
- Xác định goal được gọi trực tiếp hay gắn vào phase.
- Đặt rule set trong repository và quản lý cùng mã.
- Cấu hình report output để CI có thể thu thập.
- Kiểm tra plugin có tự quản lý engine hay cần khai báo dependency riêng.
- Xem cách plugin xử lý finding cũ, baseline và lỗi khi phân tích.

Không nên giả định mọi plugin Maven có cùng cấu trúc XML hoặc cùng tên goal. Dùng tài liệu của đúng artifact và phiên bản đang khai báo.

## 8. Scope dependency Java: `implementation`, `compileOnly`, `annotationProcessor` và `test`

Trong Gradle, scope cho dependency ứng dụng quyết định nó có tham gia compile classpath, runtime classpath hay test classpath. Các scope này khác với configuration do plugin phân tích tạo ra.

| Configuration | Mục đích chính | Có nên dùng cho engine phân tích? |
|---|---|---|
| `implementation` | Dependency ứng dụng cần khi biên dịch và chạy | Chỉ khi ứng dụng thực sự sử dụng thư viện ở runtime |
| `api` | Dependency được công khai qua API của library module | Không dùng chỉ để chạy scanner |
| `runtimeOnly` | Dependency chỉ cần khi chạy ứng dụng | Không dùng cho công cụ chỉ chạy lúc build |
| `compileOnly` | Dependency cần khi biên dịch nhưng không có trên runtime classpath mặc định | Có thể dùng cho annotation/type được source tham chiếu nhưng không cần lúc chạy |
| `annotationProcessor` | Annotation processor chạy trong quá trình biên dịch | Dùng cho processor tạo hoặc kiểm tra mã ở compile-time |
| `testImplementation` | Dependency cần cho biên dịch và chạy test | Dùng nếu test trực tiếp sử dụng thư viện |
| Configuration của plugin | Dependency hoặc extension được plugin phân tích nạp | Đây thường là nơi phù hợp cho engine và detector của analyzer |

Trong Maven, các scope thường gặp gồm `compile`, `runtime`, `provided`, `test` và `annotationProcessorPaths` của Maven Compiler Plugin. Scope `provided` thường có mặt khi compile và test nhưng không được đóng gói như dependency runtime thông thường. Cần đọc cách đóng gói và classloader của dự án trước khi kết luận thư viện không thể xuất hiện trong sản phẩm.

### Annotation processor khác với analyzer plugin

Annotation processor có thể sinh source hoặc bytecode trong quá trình compile, ví dụ processor tạo mã từ annotation. Nó được khai báo trong `annotationProcessor` của Gradle hoặc cấu hình processor path của Maven Compiler Plugin. Một analyzer như SpotBugs thường chạy ở bước kiểm tra riêng trên bytecode. Dù cả hai đều phục vụ build, chúng có vòng đời và classpath khác nhau.

Nếu processor cũng được mã ứng dụng tham chiếu hoặc cần ở runtime, cần phân tích riêng từng vai trò. Không chuyển mọi dependency liên quan tới annotation vào `implementation` theo thói quen.

## 9. Quản lý phiên bản và khả năng tương thích

Plugin, engine, rule extension và JDK có thể có chu kỳ phát hành độc lập. Việc nâng một thành phần có thể làm thay đổi cách phân tích, số lượng finding hoặc khả năng chạy trên JDK hiện tại.

Nhóm nên quản lý riêng:

- Phiên bản Gradle hoặc Maven.
- Phiên bản plugin build.
- Phiên bản engine phân tích.
- Phiên bản rule extension hoặc custom detector.
- Phiên bản JDK dùng để chạy build và phiên bản source/target compatibility của ứng dụng.
- Phiên bản cấu hình rule set và quality profile.

Với Gradle, có thể dùng version catalog để tập trung phiên bản plugin và dependency; dependency locking và dependency verification giúp kiểm soát resolution. Với Maven, có thể dùng properties hoặc parent POM để quản lý plugin version, đồng thời kiểm soát dependency qua dependency management. Các cơ chế này hỗ trợ tái hiện kết quả nhưng cần được cấu hình và cập nhật có chủ đích.

Trước khi nâng cấp, nên kiểm tra ma trận tương thích của nhà cung cấp, chạy thử trên nhánh riêng, so sánh báo cáo trước/sau và ghi nhận thay đổi rule hoặc cách tính metric. Không coi mọi finding mới sau nâng cấp là lỗi mới trong source nếu nguyên nhân có thể đến từ engine hoặc profile.

## 10. Tích hợp với CI và quality gate

Plugin được khai báo trong build chỉ có giá trị khi pipeline thực sự gọi các task hoặc goal tương ứng và thu được báo cáo. Một luồng Java có thể gồm:

1. Checkout đúng commit và chuẩn bị JDK cùng build tool.
2. Khôi phục dependency theo lockfile hoặc cấu hình đã quản lý.
3. Compile mã; Error Prone hoặc các kiểm tra gắn với compiler có thể chạy ở bước này.
4. Chạy unit test và tạo coverage report.
5. Chạy Checkstyle, PMD, SpotBugs và các task phân tích bổ sung theo cấu hình dự án.
6. Chạy scanner tổng hợp nếu có, nhập coverage và metadata Git.
7. Thu XML, HTML, SARIF hoặc định dạng mà công cụ hỗ trợ.
8. Đánh giá quality gate và công bố trạng thái PR.

Vị trí chính xác phụ thuộc công cụ. Ví dụ, Error Prone chạy cùng compile; SpotBugs thường cần bytecode đã build; scanner nhập coverage phải chạy sau khi report coverage được tạo. Có thể chạy song song các bước độc lập, nhưng tất cả kết quả phải gắn với cùng commit và configuration revision.

### Ví dụ lệnh CI

Gradle:

```bash
./gradlew clean check
./gradlew <sonar-analysis-task>
```

Maven:

```bash
mvn --batch-mode clean verify
mvn --batch-mode <analysis-plugin-prefix>:<analysis-goal>
```

Các placeholder cần thay bằng task hoặc goal thực tế của dự án. Nếu phân tích đã được gắn vào lifecycle `check` hoặc `verify`, có thể không cần gọi riêng. Hãy tránh chạy hai lần cùng một scanner với cấu hình khác nhau mà không có lý do rõ ràng.

### Secret và thông tin kết nối

Token của dịch vụ phân tích hoặc credential truy cập repository phải được cấp qua secret store của CI hoặc cơ chế bảo mật tương ứng. Không ghi token trực tiếp trong `build.gradle`, `pom.xml`, file rule set hoặc log. Các thuộc tính không nhạy cảm như project key, server URL và đường dẫn report có thể được quản lý bằng cấu hình dự án; secret nên được truyền ở thời điểm chạy với quyền tối thiểu.

## 11. Kiểm tra dependency tree và artifact đầu ra

Sau khi khai báo plugin và dependency, cần xác nhận chúng được phân giải đúng classpath. Với Gradle, các task như `dependencies` hoặc `dependencyInsight` giúp xem một configuration cụ thể. Hãy kiểm tra cả configuration của ứng dụng và configuration của analyzer.

Ví dụ:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration errorprone
```

Tên configuration có thể khác tùy plugin. Nếu muốn xác minh dependency SpotBugs extension, kiểm tra configuration tương ứng do phiên bản plugin tạo ra.

Với Maven, có thể dùng dependency tree để xem dependency của project. Plugin dependency được quản lý trong plugin realm nên không nhất thiết xuất hiện trong dependency tree của ứng dụng. Hãy kiểm tra cấu hình plugin và log tải artifact khi cần.

Ngoài dependency tree, cần kiểm tra artifact cuối cùng:

- JAR/WAR của ứng dụng không chứa engine hoặc detector chỉ phục vụ phân tích nếu chúng không cần ở runtime.
- Các thư viện annotation ở `compileOnly` hoặc `provided` được xử lý đúng theo hợp đồng của ứng dụng.
- Báo cáo phân tích được lưu ở thư mục build hoặc artifact store, không được đóng gói nhầm vào sản phẩm.
- Dependency tree không có nhiều phiên bản engine xung đột do plugin và project cùng kéo vào một classpath.

## 12. Những lỗi khai báo thường gặp

| Lỗi | Hệ quả | Cách kiểm tra hoặc sửa |
|---|---|---|
| Thêm engine phân tích vào `implementation` | Engine có thể xuất hiện trong runtime classpath hoặc artifact | Chuyển sang configuration riêng của plugin nếu được hỗ trợ |
| Đặt plugin trong project dependency | Build tool không áp dụng plugin như mong muốn | Dùng Plugin DSL hoặc `<build><plugins>` |
| Nhầm plugin version với engine version | Plugin tải engine không tương thích hoặc kết quả khác dự kiến | Quản lý và ghi nhận hai phiên bản riêng |
| Dùng phiên bản động | Hai lần CI có thể phân giải phiên bản khác nhau | Pin phiên bản và dùng locking/verification khi phù hợp |
| Khai báo extension ở sai configuration | Analyzer không nạp được custom rule hoặc detector | Kiểm tra configuration/plugin realm trong tài liệu |
| Plugin không được gắn vào lifecycle | CI chạy build nhưng không tạo báo cáo phân tích | Xác minh task/goal và phase thực thi |
| Rule set không được commit hoặc version hóa | Local và CI có thể dùng tiêu chí khác nhau | Quản lý file cấu hình cùng repository |
| Token viết trực tiếp trong build file | Secret có thể bị lộ qua Git hoặc log | Dùng secret store và biến môi trường được bảo vệ |
| Tắt lỗi để pipeline luôn xanh | Cảnh báo quan trọng bị bỏ qua | Áp baseline, gate trên mã mới và ngoại lệ có lý do |

## 13. Checklist review cấu hình Java

- [ ] Plugin kiểm tra được khai báo trong đúng khu vực plugin của Gradle hoặc Maven.
- [ ] Phiên bản plugin, engine và extension được quản lý tường minh.
- [ ] Dependency chỉ phục vụ analyzer nằm trong configuration hoặc plugin realm tương ứng.
- [ ] Dependency source cần để biên dịch được phân biệt với engine chạy phân tích.
- [ ] `implementation`, `runtimeOnly`, `compileOnly`, `annotationProcessor` và test scope phản ánh đúng nhu cầu thực tế.
- [ ] Rule set và cấu hình analyzer được quản lý cùng repository.
- [ ] Task hoặc goal được gắn vào lifecycle hoặc được gọi rõ trong CI.
- [ ] Báo cáo có định dạng và đường dẫn để CI thu thập.
- [ ] Scanner chạy trên đúng commit và sau các bước phụ thuộc như build hoặc coverage.
- [ ] Secret được truyền an toàn, không lưu trong build file hoặc log.
- [ ] Dependency tree và artifact đầu ra đã được kiểm tra để phát hiện thư viện phân tích bị đóng gói nhầm.
- [ ] Quality gate áp dụng nhất quán và ngoại lệ có phạm vi, lý do cùng chủ sở hữu.

Khai báo đúng plugin kiểm tra và dependency chỉ dành cho phân tích giúp dự án Java giữ ranh giới rõ giữa công cụ build, engine phân tích và thư viện sản phẩm. Khi phiên bản được quản lý, classpath được tách đúng, task được tích hợp vào CI và báo cáo được gắn với commit, nhóm có thể áp dụng rule và quality gate ổn định mà không làm runtime của ứng dụng phụ thuộc vào công cụ phát triển.
