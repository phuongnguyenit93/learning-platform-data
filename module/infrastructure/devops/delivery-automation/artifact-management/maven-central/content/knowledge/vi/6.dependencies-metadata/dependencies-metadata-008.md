# Kiểm chứng metadata bằng dự án Maven và Gradle độc lập

Một thư viện JVM có thể build thành công, tạo được JAR và được Maven Central chấp nhận phát hành nhưng người sử dụng vẫn gặp lỗi: Maven không kéo đủ phụ thuộc bắc cầu, Gradle chọn sai biến thể, API không xuất hiện trên compile classpath, hoặc chương trình chạy lỗi `NoClassDefFoundError`. Nguyên nhân thường nằm ở **metadata của artifact đã xuất bản** hoặc ở cách công cụ tiêu thụ diễn giải metadata, thay vì ở mã nguồn thư viện đang nằm trong workspace của tác giả.

Trong chương **Phụ thuộc và siêu dữ liệu** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài này hướng dẫn kiểm chứng một bản phát hành qua **hai dự án tiêu thụ hoàn toàn độc lập**: một dự án Maven và một dự án Gradle. Cách thực hành kết nối định danh GAV, POM, Gradle Module Metadata, chữ ký và quá trình kiểm chứng phát hành với CI/CD, giúp thư viện JVM được phân phối với nguồn gốc và hành vi phân giải rõ ràng.

Mục tiêu là trả lời bằng bằng chứng: *Một người chưa có mã nguồn thư viện, chỉ biết tọa độ và repository phát hành, có khai báo dependency, biên dịch và chạy được trên Maven lẫn Gradle không? Metadata thực sự công bố đúng những gì nhà phát hành dự định không?*

## 1. Vì sao phải thử bằng consumer độc lập?

Ở trong repository của thư viện, một bài test có thể vô tình dùng class từ module khác hoặc dependency đã được cấu hình sẵn trong build. Maven `reactor`, Gradle `project(...)`, `includeBuild(...)`, `mavenLocal()`, cache hoặc file JAR chép tay đều có thể làm bài kiểm tra vượt qua mà chưa chứng minh được artifact trong Maven Central dùng được.

Dự án tiêu thụ độc lập cần có các đặc điểm:

- Nằm **ngoài** multi-module build của nhà phát hành; không được khai báo `project` dependency, composite build hay đường dẫn tương đối tới source/JAR của thư viện.
- Chỉ biết **GAV của bản phát hành**, repository được phép dùng và API công khai cần kiểm tra.
- Tải POM/metadata và artifact từ nơi người dùng thực tế sẽ tải. Với bản đã phát hành công khai, dùng Maven Central; với bản chưa phát hành, dùng repository thử nghiệm có quyền truy cập phù hợp rồi **lặp lại bài thử sau khi xuất hiện trên Central**.
- Dùng JDK, Maven/Gradle Wrapper và hệ điều hành đã xác định để ghi lại kết quả.
- Chạy cả kiểm tra **phân giải dependency**, **biên dịch gọi API** và **thực thi ít nhất một hành vi** của thư viện.
- Không dựa vào `mavenLocal()` hay một artifact đã `install` từ source của dự án xuất bản.

**Một build xanh trong repository của nhà phát hành chỉ cho thấy mã ở trạng thái đó có thể build.** Consumer độc lập giúp kiểm tra nội dung đã **phân phối** và các dependency mà công cụ thực sự tìm được.

~~~mermaid
flowchart LR
    A["Mã nguồn thư viện"] --> B["Build & publication"]
    B --> C["Repository phát hành"]
    C --> D["Maven consumer độc lập"]
    C --> E["Gradle consumer độc lập"]
    D --> F["So sánh graph, API, runtime và metadata"]
    E --> F
    F --> G["Xác nhận hoặc sửa publication"]
~~~

## 2. Phạm vi metadata cần kiểm chứng

Một bản phát hành thư viện thường gồm nhiều tệp liên quan; chúng không có cùng vai trò:

| Thành phần | Dùng để làm gì? | Kiểm chứng chính |
| --- | --- | --- |
| `groupId:artifactId:version` | Định danh module và phiên bản (GAV) | Tọa độ khớp POM, tài liệu, dependency khai báo và đường dẫn repository |
| `artifactId-version.pom` | Metadata Maven, phụ thuộc, thông tin dự án | Dependencies, scope, optional, exclusions, `dependencyManagement`, parent, license, SCM |
| `artifactId-version.jar` | Binary chính của thư viện Java (nếu có) | Class/API dự kiến, bytecode, khả năng chạy |
| `artifactId-version.module` | Gradle Module Metadata, nếu được phát hành | Variants, attributes, capabilities, dependency constraints và dependency của từng variant |
| `-sources.jar`, `-javadoc.jar` | Artifact phụ phục vụ mã nguồn và tài liệu | Cùng GAV, classifier và nội dung phù hợp binary |
| Tệp `.asc` hoặc checksum, nếu có | Kiểm tra chữ ký/tính toàn vẹn từng tệp | Chữ ký khớp tệp, khóa công khai được xác minh; checksum đối chiếu đúng nguồn |
| `maven-metadata.xml` | Thông tin phiên bản/đường dẫn metadata cấp repository | Phiên bản đang được liệt kê; không thay thế POM của từng phiên bản |

**POM là trung tâm tương tác với Maven**, còn Gradle có thể sử dụng **Gradle Module Metadata** khi bản phát hành cung cấp và metadata đó được nhận diện. Vì vậy, hai consumer có thể nhìn thấy các quy tắc dependency khác nhau nhưng đều hoạt động theo đúng metadata mà chúng nhận được. Phải xem sự khác biệt đó có được thiết kế chủ đích hay không.

Một POM có đầy đủ trường `name`, `description`, `url`, `licenses`, `developers` và `scm` giúp nhận diện nguồn gốc, nhưng các trường này là thông tin được khai báo. Kiểm tra chúng bằng cách đối chiếu đường dẫn repository/tag phát hành và chính sách xác minh namespace; đừng coi URL hay chữ ký xuất hiện trong kho là bằng chứng chất lượng tuyệt đối.

## 3. Chuẩn bị mẫu kiểm chứng có thể chạy

### 3.1. Hai mức kiểm tra

Để người học có thể thực hành ngay cả khi chưa phát hành thư viện riêng, ta dùng artifact công khai làm mẫu kỹ thuật:

~~~text
GAV mẫu: org.apache.commons:commons-lang3:3.14.0
API mẫu: org.apache.commons.lang3.StringUtils.isBlank(String)
Repository: Maven Central
JDK giả định: 17
~~~

`3.14.0` là **phiên bản minh họa để thực hành**, không phải lời khuyên lựa chọn phiên bản mới nhất hay an toàn nhất. Lúc kiểm tra thư viện tự xuất bản, thay GAV bằng tọa độ chính xác của thư viện và thay chương trình smoke test bằng API thật của chính thư viện đó.

Quy trình gồm hai lượt:

1. **Lượt mẫu:** chạy dự án Maven và Gradle với `commons-lang3` để bảo đảm cấu trúc consumer và công cụ hoạt động.
2. **Lượt phát hành:** thay bằng GAV cần kiểm chứng, kiểm tra POM/`.module` và gọi API công khai đã được hứa hẹn. Đặt kỳ vọng về dependency graph dựa trên thiết kế publication, rồi đối chiếu kết quả thực tế.

Việc mẫu chạy được không chứng nhận một thư viện khác sẽ chạy được; nó chỉ loại trừ một số lỗi ở môi trường và cách dựng dự án kiểm tra.

### 3.2. Tổ chức thư mục

Đặt hai thư mục thử nghiệm **ngoài repository của thư viện**; ví dụ:

~~~text
verification-workspace/
├── verify-maven/
│   ├── pom.xml
│   └── src/main/java/verify/ConsumerSmoke.java
└── verify-gradle/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew                  # nếu đã tạo Gradle Wrapper
    ├── gradlew.bat              # nếu đã tạo Gradle Wrapper
    ├── gradle/wrapper/          # nếu đã tạo Gradle Wrapper
    └── src/main/java/verify/ConsumerSmoke.java
~~~

Hai consumer có cấu hình build riêng. Chúng có thể cùng dùng đoạn mã smoke test để việc so sánh công bằng hơn; không chia sẻ thư mục build, repository local và quy tắc dependency substitution của nhà phát hành.

## 4. Dự án Maven độc lập: tải artifact và kiểm chứng POM

### 4.1. Tệp `verify-maven/pom.xml`

Tạo một dự án Maven nhỏ, `packaging` mặc định là `jar`. Dự án này **tiêu thụ** thư viện công khai; `groupId` của consumer không cần trùng với `groupId` của thư viện.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example.verification</groupId>
    <artifactId>verify-maven</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`dependency` này không khai báo `scope`, vì vậy Maven sử dụng `compile` mặc định. Khi kiểm chứng thư viện phát hành thực tế, dùng đúng phiên bản đã xuất bản; đừng dùng version range hoặc đổi phiên bản trong lúc so sánh kết quả.

### 4.2. Tệp `src/main/java/verify/ConsumerSmoke.java`

~~~java
package verify;

import org.apache.commons.lang3.StringUtils;

public final class ConsumerSmoke {
    public static void main(String[] args) {
        if (!StringUtils.isBlank("   ")) {
            throw new IllegalStateException("Unexpected behavior");
        }
        System.out.println("OK: resolved, compiled and executed");
    }
}
~~~

Đoạn này buộc compiler phân giải **class được cung cấp bởi dependency đã tải**, rồi gọi một hành vi thực tế khi chạy. Với thư viện cần kiểm chứng, đổi `import`, lời gọi phương thức và kỳ vọng đầu ra để khớp API công bố. Tạo một bài test chỉ in chuỗi `OK` mà không gọi thư viện sẽ bỏ qua mục tiêu xác thực API.

### 4.3. Chạy Maven và đọc kết quả

Thực thi trong `verify-maven/`:

~~~bash
mvn -version
mvn -B -ntp -Dmaven.repo.local=.m2-verification dependency:tree
mvn -B -ntp -Dmaven.repo.local=.m2-verification clean package dependency:copy-dependencies -DoutputDirectory=target/deps
~~~

`-B` bật chế độ batch, `-ntp` giảm thông báo tiến độ và `-Dmaven.repo.local=.m2-verification` yêu cầu Maven dùng repository local riêng trong dự án kiểm chứng. Điều này hạn chế việc build dùng nhầm artifact đã được cài vào repository local mặc định. Nó **không vô hiệu hóa hoàn toàn** mirror, proxy hay credential từ `settings.xml` của Maven; nếu cần chứng minh URL nguồn tải, phải kiểm tra cả effective settings và cấu hình CI.

Sau khi bước package/copy hoàn tất, chạy chương trình trên Linux/macOS:

~~~bash
java -cp "target/classes:target/deps/*" verify.ConsumerSmoke
~~~

Trên Windows PowerShell hoặc CMD, phân tách hai mục classpath bằng dấu chấm phẩy:

~~~powershell
java -cp "target/classes;target/deps/*" verify.ConsumerSmoke
~~~

Kết quả mong đợi:

~~~text
OK: resolved, compiled and executed
~~~

**Ý nghĩa các bước:** `dependency:tree` cho biết các dependency Maven đã giải quyết; `package` xác thực class compile được; `dependency:copy-dependencies` gom JAR được phân giải để có thể chạy smoke test; kết quả `OK` cho biết API mẫu hoạt động trên runtime đang dùng. Nếu gặp lỗi, giữ lại thông báo và graph để xác định lớp nguyên nhân.

Với thư viện có phụ thuộc bắc cầu quan trọng, có thể lọc đường phụ thuộc:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-verification dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Khi phân tích lỗi xung đột, luôn chạy thêm `dependency:tree` **không lọc** để xem toàn cảnh; một graph chỉ gồm dependency được chọn có thể làm mất ngữ cảnh về phiên bản và scope.

## 5. Dự án Gradle độc lập: kiểm chứng cả POM và biến thể khi có

### 5.1. Tệp `verify-gradle/settings.gradle.kts`

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "verify-gradle"
~~~

Cấu hình này đặt Maven Central làm kho cho dependency của project. `FAIL_ON_PROJECT_REPOS` làm build báo lỗi nếu build script hoặc plugin cố thêm một repository ở phạm vi project; nhờ đó consumer không âm thầm tìm artifact từ một nguồn khác. Đây là quy tắc quản lý repository của Gradle hiện đại; dự án cần Wrapper hỗ trợ cú pháp tương ứng.

Phạm vi `pluginManagement.repositories` phục vụ Plugin DSL là một phạm vi khác. Ví dụ dưới dùng plugin lõi `application` của Gradle nên không phải tải một plugin bên ngoài; với plugin bên thứ ba, cần cấu hình repository của plugin riêng khi cần.

### 5.2. Tệp `verify-gradle/build.gradle.kts`

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("verify.ConsumerSmoke")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Dự án Gradle dùng **cùng GAV** với Maven. `implementation` cung cấp dependency cho việc biên dịch và chạy module này; chương trình kiểm chứng không phụ thuộc vào source của thư viện.

Nếu chưa có Gradle Wrapper trong dự án kiểm chứng, có thể tạo Wrapper bằng một bản Gradle đã được tổ chức chấp nhận rồi lưu script và `gradle-wrapper.properties` trong dự án. Dùng Wrapper giúp các thành viên/CI cố định phiên bản Gradle khi đối chiếu. Java toolchain yêu cầu có JDK 17 có thể tìm thấy hoặc có cơ chế provisioning đã được cấu hình; không phải cứ viết `toolchain` là Gradle tự tải được JDK trên mọi máy.

Chép cùng nội dung `ConsumerSmoke.java` ở mục 4.2 vào `verify-gradle/src/main/java/verify/`.

### 5.3. Thực thi và đọc dependency graph

Trên Linux/macOS:

~~~bash
./gradlew --version
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration compileClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration runtimeClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification clean run
~~~

Trên Windows, thay `./gradlew` bằng `.\gradlew.bat`. `--gradle-user-home .gradle-verification` tạo vùng cache/cấu hình Gradle riêng cho consumer, giúp hạn chế ảnh hưởng của cache mặc định. Nó vẫn chịu tác động của các biến môi trường, network, init script hoặc chính sách máy chạy nếu các cơ chế đó được áp dụng; cần ghi lại môi trường khi điều tra nguồn tải.

`compileClasspath` cho biết những gì Gradle cho phép compiler nhìn thấy; `runtimeClasspath` cho biết dependency phục vụ chạy ứng dụng; `dependencyInsight` chỉ ra đường phụ thuộc và lý do một phiên bản được chọn. Lệnh `run` của plugin `application` phải in:

~~~text
OK: resolved, compiled and executed
~~~

Nếu test Maven thành công nhưng Gradle thất bại, **chưa đủ cơ sở kết luận Maven Central hoặc Gradle có lỗi**. Hãy xem Gradle chọn Gradle Module Metadata hay POM, biến thể nào được chọn, tên configuration và phiên bản runtime. Ngược lại, Gradle xanh nhưng Maven đỏ có thể do POM thiếu dependency mà chỉ metadata dành cho Gradle mới khai báo.

## 6. Lấy và đọc metadata đã xuất bản

### 6.1. Truy xuất POM theo đường dẫn Maven

Với Maven Central và mẫu `commons-lang3`, đường dẫn tuân theo quy tắc:

~~~text
https://repo.maven.apache.org/maven2/
  org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
~~~

Đường dẫn thực tế là một chuỗi URL liên tục. Có thể lấy POM bằng:

~~~bash
curl -fLsS -o published.pom https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Khi kiểm tra bản phát hành riêng, thay group bằng đường dẫn dùng dấu `/` và thay artifact/version bằng GAV chính xác. Đối chiếu nội dung **POM đã tải từ repository**, vì POM được sinh lúc publish có thể khác nội dung file POM trong source hoặc file Gradle build script.

Trong POM, tìm và hiểu các thành phần:

| Trường | Câu hỏi kiểm chứng |
| --- | --- |
| `groupId`, `artifactId`, `version` | Có đúng GAV công bố và không bị thay bởi giá trị parent ngoài dự kiến? |
| `packaging` | Có đúng kiểu artifact chính: `jar`, `pom`, `war`, ...? |
| `dependencies` | Dependency dự định là bắt buộc có được công bố, với `version`/`scope` phù hợp? |
| `optional` | Dependency chỉ cần cho tính năng tùy chọn có tránh bị bắt buộc kéo vào consumer không? |
| `exclusions` | Các dependency bị loại trừ có được phản ánh đúng khi tiêu thụ? |
| `dependencyManagement` | Dependency/version được quản lý có đúng vai trò? Có BOM/parent cần giải quyết không? |
| `licenses`, `developers`, `scm`, `url` | Thông tin nhận diện, license và mã nguồn có nhất quán với phát hành không? |

Để so sánh với cách Maven thực sự hiểu cấu hình của **consumer**, có thể tạo effective POM:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-verification help:effective-pom -Doutput=effective-pom.xml
~~~

**Effective POM của consumer không phải bản sao POM của thư viện.** Nó kết hợp cấu hình của chính consumer, parent, dependency management, profile và các mặc định có liên quan. Đọc *published POM* để đánh giá thông tin nhà phát hành cung cấp, rồi đọc *dependency tree/effective POM* để thấy kết quả tiêu thụ.

### 6.2. Gradle Module Metadata (`.module`)

Một publication được tạo bằng Gradle có thể cung cấp tệp `.module` chứa thông tin giàu ngữ nghĩa hơn Maven POM, chẳng hạn:

- Các **variant** `apiElements`, `runtimeElements` (tên và thuộc tính cụ thể tùy component/plugin).
- Các **attributes** về cách sử dụng, loại thư viện, phiên bản JVM mục tiêu hoặc các thuộc tính riêng.
- **Capabilities**, dependency constraints và dependencies ứng với từng variant.
- Thông tin chọn biến thể cho các trường hợp khác nhau; một publication đa nền tảng có thể cần nhiều variant.

**Không phải mọi module trên Maven Central đều có `.module`.** Nhiều thư viện phát hành bằng Maven chỉ có POM/JAR; Gradle vẫn có thể tiêu thụ chúng qua mô hình Maven POM. Khi `.module` tồn tại và được Gradle nhận diện để sử dụng, dependency graph của Gradle có thể khác graph của Maven vì Maven không biểu diễn đầy đủ thuộc tính variant/capability.

Một POM do Gradle publish có thể chứa marker báo Gradle Module Metadata tồn tại. Hãy kiểm tra **tệp và cách công cụ phân giải thực tế**, không suy rằng chỉ thấy một URL `.module` là Gradle đã dùng chính xác dữ liệu đó trong mọi tình huống.

### 6.3. Kiểm tra sources, Javadoc, chữ ký và checksum

Nếu chính sách phát hành yêu cầu sources/Javadoc, kiểm tra:

~~~text
library-1.0.0.jar
library-1.0.0.pom
library-1.0.0-sources.jar
library-1.0.0-javadoc.jar
library-1.0.0.jar.asc       # ví dụ chữ ký riêng của binary
library-1.0.0.pom.asc       # ví dụ chữ ký riêng của POM
~~~

`sources` và `javadoc` là các **classifier** của artifact phụ; đuôi `.asc` là **chữ ký của tệp tương ứng**, không phải một classifier để dùng làm dependency.

Nếu cần kiểm chứng chữ ký OpenPGP, phải có tệp chữ ký, tệp gốc và khóa công khai **đã xác minh thuộc đúng nhà phát hành**, ví dụ cú pháp:

~~~bash
gpg --verify library-1.0.0.jar.asc library-1.0.0.jar
~~~

Một thông báo chữ ký hợp lệ chỉ xác nhận quan hệ giữa tệp và khóa đã sử dụng; không chứng minh nội dung không có lỗ hổng hay khóa thuộc đúng người nếu chưa xác minh chủ sở hữu khóa. Nếu bản phát hành dùng hệ thống attestation hoặc chữ ký khác, áp dụng đúng công cụ và nguồn tin cậy theo quy trình phát hành đó. Kiểm tra checksum giúp phát hiện tệp không khớp với giá trị tham chiếu, nhưng checksum được lấy từ cùng một nguồn không đáng tin thì chưa đủ chứng minh nguồn gốc.

## 7. So sánh những gì Maven và Gradle thực sự thấy

Sau khi hai consumer đã tải đúng phiên bản, lập bảng đối chiếu có thể tái hiện. Đây là **biểu mẫu**, các giá trị phải lấy từ lần chạy thực tế:

| Câu hỏi | Bằng chứng Maven | Bằng chứng Gradle |
| --- | --- | --- |
| Có phân giải đúng GAV không? | Đầu ra `dependency:tree`, local repository cô lập | `dependencies`, `dependencyInsight` |
| Dependency nào có mặt khi compile? | `compile` classpath, lỗi/thành công của `package` | `compileClasspath`, kết quả `classes`/`run` |
| Dependency nào cần lúc runtime? | `runtime` dependencies, kết quả smoke test | `runtimeClasspath`, kết quả `run` |
| Version xung đột được chọn như thế nào? | Cây dependency và dependency management | `dependencyInsight`, constraints/platforms/selection rules |
| POM/variant có đúng không? | Published POM và dependency tree | Published POM/`.module`, graph và thuộc tính được chọn |
| License/SCM/sources/chữ ký có đúng? | Kiểm tra tệp trong repository và nguồn tin cậy | Cùng bộ tệp đã phát hành; xác thực độc lập |
| Build có hoạt động ở môi trường sạch không? | Maven với local repository riêng, CI logs | Gradle với user home riêng, CI logs |

### 7.1. Khác biệt do thuật toán giải quyết xung đột

Maven và Gradle không dùng quy tắc chọn phiên bản giống nhau trong mọi trường hợp. Chẳng hạn, Maven thường dùng nguyên tắc **nearest definition** để phân xử dependency bắc cầu cùng tọa độ (với các quy tắc tie-break và `dependencyManagement` liên quan), trong khi Gradle mặc định thường chọn **phiên bản cao hơn** khi có xung đột phiên bản, trừ khi có constraints, platforms, forces hoặc quy tắc khác.

Vì thế, nếu cả hai consumer tải khác phiên bản của cùng một dependency bắc cầu, cần:

1. Kiểm tra bản phát hành thực tế của thư viện và POM/`.module` mà mỗi công cụ dùng.
2. Xem consumer có BOM, constraints, exclusions, version catalog, dependency management hay rules khác không.
3. Xem phiên bản được chọn có đáp ứng kỳ vọng API/runtime không.
4. Chỉnh publication hoặc chính sách tiêu thụ một cách có chủ đích; không chỉ sửa kết quả bằng cách copy JAR vào classpath.

**Chênh lệch dependency graph là tín hiệu để giải thích**, không phải tự động chứng minh metadata sai. Nhưng nếu thư viện chỉ chạy được khi consumer thêm thủ công một dependency mà tài liệu không nói tới, publication có thể thiếu thông tin quan trọng hoặc dùng phạm vi khai báo không phù hợp.

### 7.2. Maven `scope` và Gradle `api`/`implementation`

Một số khác biệt cần hiểu trước khi kết luận:

| Khái niệm | Vai trò khi tiêu thụ |
| --- | --- |
| Maven `compile` | Dependency mặc định được dùng khi biên dịch và thường mang theo cho consumer qua quan hệ bắc cầu |
| Maven `runtime` | Cần cho runtime, thông thường không xuất hiện trên compile classpath như dependency trực tiếp |
| Maven `provided` | Dành cho dependency được môi trường cung cấp; không tự đi cùng như runtime transitive thông thường |
| Maven `test` | Phục vụ test của module khai báo, không tự lan sang consumer |
| Maven `optional=true` | Ngăn dependency được mang theo tự động qua đường bắc cầu Maven thông thường |
| Gradle `api` của `java-library` | Dành cho dependency xuất hiện trong API công khai; có thể ảnh hưởng compile classpath của consumer |
| Gradle `implementation` của `java-library` | Dành cho implementation nội bộ; không có cùng yêu cầu phơi bày trên compile API variant |
| Gradle `runtimeOnly` | Có mặt khi chạy, không dùng để biên dịch mã nguồn của consumer |

Các cơ chế mapping từ configuration Gradle sang Maven POM có giới hạn vì POM không mô tả đầy đủ variant. Nếu thư viện dùng public API trả về class từ một dependency khác, cần kiểm tra consumer thực sự thấy loại class đó ở compile time **bằng cả Maven và Gradle**. Nếu thư viện chỉ dùng dependency nội bộ, cần bảo đảm runtime vẫn có dependency cần thiết.

## 8. Những trường hợp cần thử riêng

### 8.1. BOM và `dependencyManagement`

Một BOM Maven có `packaging=pom`; nó thường quản lý phiên bản thay vì cung cấp JAR chứa class.

Consumer Maven có thể nhập BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>demo-library</artifactId>
    </dependency>
</dependencies>
~~~

Một consumer Gradle có thể dùng:

~~~kotlin
dependencies {
    implementation(platform("com.acme:platform-bom:1.0.0"))
    implementation("com.acme:demo-library")
}
~~~

Các tọa độ `com.acme` trong hai ví dụ là **giả định**; chỉ chạy sau khi có BOM/library được phát hành thật và đúng nội dung quản lý phiên bản. Kiểm tra bản POM của BOM và phiên bản mà mỗi công cụ giải quyết cho `demo-library`. Nếu người dùng khai báo BOM nhưng vẫn phải chỉ định thủ công mọi phiên bản, cần xác minh BOM có thực sự quản lý những module dự kiến hay không.

### 8.2. Optional dependencies, exclusions và tính năng tùy chọn

Ví dụ một library parse dữ liệu có tích hợp `sql-driver` theo tính năng tùy chọn. Nếu bản thân consumer không dùng phần tích hợp SQL, nó không nên bị buộc tải driver ngoài ý muốn. Nếu consumer bật tính năng đó, cần khai báo thêm các artifact bắt buộc theo tài liệu.

Hãy thử hai consumer: một chỉ dùng API lõi, một dùng API mở rộng. Xem dependency graph cho mỗi trường hợp và kiểm tra lỗi class missing nếu chỉ thiếu dependency được tài liệu yêu cầu. Đừng tự động đánh giá `optional` là lỗi; điều quan trọng là metadata và tài liệu mô tả đúng cách sử dụng.

`exclusions` có thể xuất hiện ở POM hoặc cấu hình consumer để bỏ dependency bắc cầu. Mỗi lần loại dependency cần có lý do và thử runtime; việc build compile thành công chưa đảm bảo thư viện không gọi class bị loại ở một nhánh ít gặp.

### 8.3. Classifier, packaging và biến thể

Một publication có thể cung cấp `-sources.jar`, `-javadoc.jar`, `-tests.jar` hoặc JAR theo nền tảng. Nếu cần phân giải artifact phụ, khai báo đúng classifier và type/extension; không suy ra rằng tên tệp xuất hiện trên Central thì consumer sẽ tự chọn nó.

Tương tự, một module đa biến thể có thể dùng Gradle attributes/capabilities để chọn artifact khác nhau. Maven không đọc đầy đủ những quy tắc riêng của Gradle. Với thư viện đa nền tảng hoặc native, cần kiểm chứng hành vi riêng trên từng môi trường được hỗ trợ, thay vì chỉ thử consumer Java/JVM thông thường.

### 8.4. Artifact phát hành là POM hay JAR?

Nếu GAV trỏ tới parent POM/BOM với `packaging=pom`, không có `.jar` chính vẫn có thể hoàn toàn đúng thiết kế. Nếu nhà phát hành công bố đó là thư viện Java dùng trực tiếp, cần có binary phù hợp và thử import class. Đọc **vai trò module** trước khi đánh giá một tên tệp là thiếu.

## 9. Tránh kết luận sai do cache và repository

Hai consumer độc lập về cấu hình vẫn có thể bị ảnh hưởng bởi máy chạy. Các nguồn nhiễu thường gặp:

- Maven đã có artifact ở `~/.m2/repository`; Gradle có artifact trong cache mặc định.
- Maven `settings.xml` cấu hình mirror nội bộ; Gradle có init script, proxy, repository substitution hoặc chính sách doanh nghiệp.
- Dùng `mavenLocal()`, `flatDir`, `files(...)` hoặc `includeBuild(...)` khiến consumer nhận binary khác với bản trong Maven Central.
- Phiên bản snapshot có thể thay đổi; version range/dynamic version làm kết quả khác theo thời điểm.
- Gradle và Maven dùng JDK khác nhau, hoặc mỗi lần chạy trên một OS/CPU khác.
- CI có cache nóng nên không phát hiện artifact đã bị gỡ, thiếu metadata hoặc repository tạm thời không truy cập được.

Dùng repository local và Gradle user home riêng như các ví dụ giúp giảm một phần tác động cache, nhưng **không bảo đảm cách ly mọi nguồn ảnh hưởng**. Khi yêu cầu chứng minh “artifact tải từ Central”, cần kiểm tra cấu hình repository thực tế và log ở mức phù hợp, đồng thời bảo đảm không làm lộ credential. Nếu dùng mirror được tổ chức chấp nhận, ghi rõ mirror và chính sách đồng bộ; đó là đường phân phối thực tế của CI.

Một lần chạy `--offline` chỉ chứng minh cache có đủ dữ liệu để chạy lúc đó. Trong Gradle, `--refresh-dependencies` yêu cầu kiểm tra lại dependency theo cơ chế cache/resolution; nó không phải bằng chứng rằng Gradle luôn tải lại toàn bộ binary từ đầu. Để kiểm tra khả năng tải thực, ưu tiên môi trường thử nghiệm sạch, có mạng và các kho đã được phê duyệt.

## 10. Đọc lỗi và khoanh vùng nguyên nhân

| Dấu hiệu trong consumer | Khả năng cần điều tra | Kiểm tra tiếp |
| --- | --- | --- |
| Maven báo không tìm thấy POM/JAR | Sai GAV, phiên bản chưa được phát hành, sai URL repo, quyền truy cập hoặc lỗi mirror | Đối chiếu tệp trên repository, `settings.xml`, credentials và GAV |
| Gradle báo `No matching variant` | Metadata/attributes của variant không đáp ứng yêu cầu consumer | Xem `.module`, variant attributes, JDK/platform và Gradle version |
| Maven biên dịch được, Gradle không tìm class API | Metadata cho Gradle không công bố đúng API dependency/variant | So sánh compile classpath với POM và `.module`; kiểm tra `api`/`implementation` |
| Gradle chạy được, Maven `NoClassDefFoundError` | POM thiếu runtime dependency hoặc scope/mapping không phù hợp | Đọc POM đã xuất bản và Maven dependency tree; thử runtime của Maven consumer |
| Hai công cụ chọn khác phiên bản phụ thuộc | Cách phân xử conflict, BOM/constraints hoặc metadata khác nhau | So sánh `dependency:tree`, `dependencyInsight` và metadata gốc |
| JAR chính có nhưng imports thất bại | Thiếu class, sai classifier, binary khác bản mong đợi hoặc bytecode/JDK không tương thích | Kiểm tra API, nội dung JAR và JDK đã dùng |
| Sources/Javadoc tải được nhưng không tương ứng JAR | Bản build gắn nhầm classifier hoặc phiên bản | Đối chiếu package, API, commit/tag và quy trình tạo artifact |
| Chữ ký `.asc` không hợp lệ | Tệp đã thay đổi, sai chữ ký hoặc dùng sai khóa | Xác thực từng cặp tệp/chữ ký và danh tính khóa ký |
| Local thành công nhưng CI thất bại | Cache, proxy, secret, JDK, OS, mirrors, quyền namespace khác nhau | Lưu môi trường và thử lại trên CI sạch |

Để tránh sửa nhầm chỗ, hãy bắt đầu từ **triệu chứng cụ thể**: lỗi phân giải thuộc repository/GAV; lỗi compile thuộc API/compile classpath; lỗi runtime thường thuộc dependency runtime hoặc hành vi thư viện; lỗi metadata riêng của Gradle cần kiểm tra variant và attribute. Với một lỗi phát sinh sau khi đổi phiên bản, đối chiếu cả phiên bản trước và phiên bản mới trên cùng consumer.

## 11. Tự động hóa bài kiểm chứng trong CI/CD

Một pipeline kiểm chứng bản phát hành nên có đầu vào rõ ràng:

~~~text
RELEASE_GAV         = groupId:artifactId:version
EXPECTED_REPOSITORY = Maven Central hoặc repository thử nghiệm được cấp quyền
MAVEN_VERSION       = phiên bản Maven dùng trong job
GRADLE_VERSION      = phiên bản từ Gradle Wrapper
JAVA_VERSION        = JDK mục tiêu, ví dụ 17
EXPECTED_API        = lớp/hành vi tối thiểu cần hoạt động
~~~

Quy trình đề xuất:

1. **Sau khi tạo bản phát hành thử:** nếu có repository thử nghiệm cho phép consumer truy cập, chạy hai dự án độc lập để phát hiện sớm POM thiếu dependency hoặc variant sai. Chỉ dùng URL/credential hợp lệ cho quy trình đang áp dụng, không mặc định một endpoint staging công khai tồn tại.
2. **Sau khi phát hành lên Maven Central:** chạy lại với repository công khai, xác nhận đúng GAV/version và tệp đã công bố; không chỉ dựa vào kết quả test trước khi publish.
3. **Chạy từ môi trường sạch hoặc cache tách biệt:** ghi Maven/Gradle/JDK, repository và OS; không đặt credential ở source hoặc log.
4. **Lưu bằng chứng:** graph Maven, graph compile/runtime Gradle, kết quả compile/run, POM/`.module` đã kiểm tra, checksum/chữ ký nếu chính sách yêu cầu.
5. **Chặn hoặc đánh dấu phát hành:** nếu consumer độc lập không phân giải được dependency quan trọng, API không compile được, hoặc runtime gặp lỗi, ghi nhận blocker trước khi thông báo bản phát hành sẵn sàng cho người dùng.

Ví dụ một chuỗi lệnh kiểm tra trên Linux/macOS khi hai consumer và Gradle Wrapper đã tồn tại:

~~~bash
cd verify-maven
mvn -B -ntp -Dmaven.repo.local=.m2-verification clean package dependency:copy-dependencies -DoutputDirectory=target/deps
java -cp "target/classes:target/deps/*" verify.ConsumerSmoke

cd ../verify-gradle
./gradlew --no-daemon --gradle-user-home .gradle-verification clean run
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration runtimeClasspath
~~~

Ví dụ này là **bước smoke test**; pipeline thực tế nên bổ sung việc lưu dependency graph, thử các public API quan trọng, kiểm tra license và an ninh theo chính sách của tổ chức, kiểm chứng chữ ký/nguồn gốc và ma trận JDK/platform được hỗ trợ.

Lưu ý quan trọng: trong nhiều hệ thống xuất bản, artifact release đã phát hành lên Central được xem là bất biến. Nếu phát hiện metadata sai sau khi release, giải pháp thường là **sửa cấu hình xuất bản và phát hành phiên bản mới**, thay vì giả định có thể ghi đè trực tiếp artifact cũ. Cần theo chính sách của Maven Central và công cụ xuất bản đang dùng.

## 12. Bài thực hành có tiêu chí đạt rõ ràng

**Đề bài:** Một đội phát hành thư viện JVM `com.acme:demo-library:1.0.0` (tọa độ **giả định**) và tuyên bố rằng người dùng có thể dùng với Java 17, Maven và Gradle; thư viện sử dụng một dependency ở runtime nhưng không muốn người tiêu thụ khai báo thủ công dependency đó.

Thực hiện:

1. Tạo **hai dự án nằm ngoài repository thư viện** như mục 3, trước tiên chạy smoke test `commons-lang3` để kiểm tra môi trường.
2. Thay GAV mẫu bằng GAV phát hành thực và đổi `ConsumerSmoke.java` sang lời gọi API công khai theo tài liệu thư viện. Ghi version, JDK, hệ điều hành, repository và thời điểm thử.
3. Lấy POM đã phát hành; kiểm tra GAV, `packaging`, `dependencies`, `scope`, `optional`, exclusions và thông tin license/SCM.
4. Nếu có `.module`, xem các variant và dependencies ứng với compile/runtime. So sánh sự khác biệt với POM.
5. Chạy Maven `dependency:tree`, package và runtime smoke test; chạy Gradle `dependencies`, `dependencyInsight` và `run`.
6. Chứng minh runtime dependency thực sự đi vào classpath theo metadata, không cần copy JAR hoặc khai báo lại một dependency thiếu do lỗi publication.
7. Nếu kết quả khác nhau, viết giả thuyết và thử đúng một thay đổi cấu hình mỗi lần; ghi nguyên nhân và cách sửa tại publication hoặc consumer.
8. Tổng hợp bảng kết quả và quyết định có thể công bố bản phát hành như đã hứa hẹn hay chưa.

Biểu mẫu kết quả:

| Kiểm tra | Maven | Gradle | Bằng chứng |
| --- | --- | --- | --- |
| Phân giải đúng GAV và repository | PASS/FAIL | PASS/FAIL | GAV, URL nguồn đã xác minh, log |
| Metadata diễn giải đúng dependency | PASS/FAIL | PASS/FAIL | POM, `.module`, graph |
| API công khai compile được | PASS/FAIL | PASS/FAIL | Kết quả compiler |
| Chạy được hành vi smoke test | PASS/FAIL | PASS/FAIL | Exit code và kết quả |
| Runtime dependency tự được kéo vào | PASS/FAIL | PASS/FAIL | Runtime classpath |
| License/SCM/chữ ký theo yêu cầu | PASS/FAIL/N/A | PASS/FAIL/N/A | Tệp và đối chiếu nguồn tin cậy |

**Tiêu chí đạt:** Hai consumer tải từ repository được phép, dùng cùng version, compile và chạy được API đã công bố; metadata nhất quán với cách người dùng thực tế tiêu thụ; các khác biệt Maven/Gradle được giải thích và không gây lỗi so với phạm vi hỗ trợ đã cam kết.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao kiểm thử bằng `project(":library")` trong cùng Gradle multi-project build chưa đủ xác minh bản phát hành lên Central?

**Đáp án:** Vì build đang sử dụng trực tiếp sản phẩm của module trong workspace, có thể bypass POM, artifact, repository và metadata của phiên bản đã phát hành. Cần một consumer độc lập khai báo GAV của release.

**Câu 2.** Maven consumer chạy thành công nhưng Gradle consumer báo `No matching variant`. Cần xem gì đầu tiên?

**Đáp án:** Đối chiếu phiên bản thư viện, Gradle Module Metadata nếu có, attributes/variants và configuration của consumer cùng phiên bản Gradle/JDK. Trường hợp này có thể do metadata Gradle cung cấp ràng buộc mà POM Maven không diễn đạt được.

**Câu 3.** `dependency:tree` cho thấy một transitive JAR không xuất hiện nhưng chương trình vẫn compile. Có thể xác nhận release đúng không?

**Đáp án:** Chưa. Phải xác định JAR đó có cần ở runtime hoặc một nhánh chức năng khác hay không, rồi chạy smoke test đúng nhánh. Compiler không nhất thiết tải mọi dependency chỉ dùng khi thực thi.

**Câu 4.** `--refresh-dependencies` có chứng minh Gradle tải hoàn toàn mới mọi JAR từ Maven Central không?

**Đáp án:** Không. Nó yêu cầu kiểm tra dependency theo cơ chế cache/resolution và có thể tái sử dụng artifact không đổi. Cần môi trường sạch hoặc cache tách biệt, kiểm tra repository thực tế và log để có bằng chứng phù hợp.

**Câu 5.** Một thư viện dùng `packaging=pom`, không có `artifactId-version.jar`. Có phải bản phát hành lỗi?

**Đáp án:** Không nhất thiết. Đây có thể là BOM hoặc parent POM. Cần đối chiếu vai trò artifact và cách consumer được hướng dẫn khai báo, thay vì mặc định mọi GAV đều cung cấp JAR.

**Câu 6.** Nếu POM khai báo thông tin license và có chữ ký hợp lệ, có thể bỏ qua kiểm tra runtime và dependency bắc cầu không?

**Đáp án:** Không. Metadata và chữ ký có vai trò nhận diện, phân giải và kiểm tra tính nguyên vẹn/nguồn ký; chúng không xác nhận hành vi API, tương thích runtime hay mức độ an toàn của toàn bộ dependency graph.

---

**Nguyên tắc áp dụng:** Kiểm chứng một publication JVM cần xuất phát từ **đúng artifact người tiêu thụ nhận được**. Một dự án Maven và một dự án Gradle độc lập, cùng GAV, cùng kỳ vọng API và môi trường được ghi nhận, sẽ phơi bày những sai khác trong POM, Gradle Module Metadata, dependencies và runtime mà test nội bộ của thư viện có thể bỏ sót.

