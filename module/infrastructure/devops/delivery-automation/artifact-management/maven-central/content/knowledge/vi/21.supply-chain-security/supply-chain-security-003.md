# Quản lý phiên bản được chọn và tránh phụ thuộc thay đổi ngoài dự kiến

Một thư viện JVM không chỉ phụ thuộc vào các thư viện được khai báo trực tiếp trong POM hoặc build.gradle.kts. Maven và Gradle còn phân giải dependency bắc cầu, BOM, plugin build, plugin của plugin và metadata từ các repository. Nếu build dùng version động, SNAPSHOT hoặc repository không được kiểm soát, cùng một commit có thể nhận các dependency khác nhau ở những lần chạy khác nhau.

Quản lý phiên bản là một phần của an toàn chuỗi cung ứng phần mềm. Nhóm cần biết **dependency nào được chọn, phiên bản đến từ quy tắc nào, artifact được tải từ repository nào và cách xác minh byte đã tải**. Ghim version giúp kiểm soát lựa chọn; lockfile hoặc dependency verification giúp cố định và xác minh kết quả phân giải; quy trình cập nhật có kiểm soát giúp dependency không bị đóng băng ở phiên bản lỗi thời.

## 1. Những nguồn làm thay đổi dependency graph

Một build có thể thay đổi dù source code không đổi:

| Nguồn thay đổi | Ví dụ | Rủi ro |
| --- | --- | --- |
| Version động | 1.+, latest.release, LATEST | Lần build sau có thể chọn version khác |
| Version range | [1.2,2.0) | Kết quả phụ thuộc metadata và các version hiện có |
| SNAPSHOT | 2.4.0-SNAPSHOT | Cùng tọa độ có thể trỏ tới nội dung mới |
| Dependency bắc cầu | Thư viện A kéo theo B và C | Version được chọn có thể thay đổi khi graph thay đổi |
| BOM hoặc parent POM | BOM được nâng hoặc profile thay đổi | Nhiều dependency có thể đổi version cùng lúc |
| Plugin build | Compiler, test, packaging, signing plugin | Công cụ tạo artifact hoặc quy tắc build thay đổi |
| Repository | Thêm repository mới hoặc đổi thứ tự | Có thể tải artifact từ nguồn ngoài dự kiến |
| Toolchain | JDK, Maven/Gradle Wrapper hoặc plugin khác | Bytecode, generated file và kết quả build có thể khác |

Ví dụ, ứng dụng khai báo thư viện A ở version cố định. Nếu A có dependency B theo version range, dependency graph cuối cùng vẫn có thể thay đổi. Vì vậy, chỉ ghim các dependency trực tiếp chưa đủ để kiểm soát toàn bộ graph.

## 2. Phân biệt version cố định, version động và SNAPSHOT

| Cách khai báo | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Version cụ thể | 2.4.1 | Chỉ định một version yêu cầu rõ ràng |
| Version range | [2.4,3.0) | Cho phép resolver chọn một version trong khoảng |
| Dynamic selector | 2.+ hoặc latest.release | Cho phép resolver tìm version phù hợp tại thời điểm build |
| SNAPSHOT | 2.5.0-SNAPSHOT | Bản phát triển có thể được cập nhật dưới cùng tọa độ |

Với release, khai báo version cụ thể và tránh version range/dynamic selector. Không dùng SNAPSHOT cho dependency production hoặc cho build release cần tái lập. Dành SNAPSHOT cho luồng phát triển và thử nghiệm có kiểm soát.

Version cụ thể vẫn chưa khóa toàn bộ kết quả build: dependency bắc cầu, plugin, profile, repository metadata và toolchain vẫn có thể ảnh hưởng. Cần kết hợp version pinning với BOM, dependency locking, kiểm tra graph và xác minh artifact.

## 3. Quản lý dependency trực tiếp bằng Maven

Maven cho phép khai báo version trực tiếp trong dependencies hoặc tập trung version trong dependencyManagement. Với dự án nhiều module, POM cha thường quản lý version để các module con dùng cùng một lựa chọn.

Ví dụ:

~~~xml
<properties>
    <jackson.version>2.18.2</jackson.version>
    <junit.version>5.11.4</junit.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Module con khai báo dependency mà không lặp lại version:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các version 2.18.2 và 5.11.4 chỉ minh họa cú pháp. Khi áp dụng, chọn version đã được nhóm kiểm tra với JDK và các dependency khác.

dependencyManagement quản lý version/scope/metadata của dependency khi dependency đó được khai báo trong POM hiện tại hoặc POM con kế thừa. Nó không tự thêm dependency vào classpath và không phải một cơ chế khóa toàn bộ dependency graph của mọi thư viện được kéo theo.

### Không dùng property làm version động

Property giúp tập trung quản lý version, nhưng giá trị của property vẫn cần là một version cụ thể đã được duyệt. Không đặt giá trị kiểu 2.+ hoặc LATEST vào property rồi xem như đã pin.

## 4. Dùng BOM để quản lý một tập version tương thích

BOM (Bill of Materials) là POM có packaging pom, dùng dependencyManagement để công bố một tập version đã được lựa chọn cùng nhau. Ứng dụng có thể import BOM thay vì tự chọn version cho từng thư viện trong một hệ sinh thái.

Ví dụ import BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Sau khi import, module có thể khai báo các dependency Jackson mà không lặp version. BOM giúp các module dùng một tập version được duy trì đồng bộ.

Khi chọn BOM:

1. Dùng BOM từ dự án/nhà cung cấp có nguồn gốc rõ ràng.
2. Ghim version BOM cụ thể.
3. Đọc release notes và compatibility matrix trước khi nâng.
4. Kiểm tra dependency graph thực tế sau khi import.
5. Tránh nhiều BOM cùng quản lý một dependency mà không hiểu thứ tự và quy tắc ưu tiên.

Import BOM không có nghĩa toàn bộ graph đã bất biến. Dependency bắc cầu ngoài phạm vi BOM vẫn cần được kiểm soát. Parent POM và BOM cũng là hai cơ chế khác nhau: parent dùng kế thừa POM; BOM được import trong dependencyManagement để quản lý version dependency.

## 5. Kiểm soát dependency bắc cầu trong Maven

Maven phân giải nhiều version của cùng một artifact bằng cơ chế dependency mediation, trong đó quy tắc nearest definition có thể quyết định version được chọn. Điều này có thể khiến version cuối khác với version mà một dependency bắc cầu khai báo.

Xem graph:

~~~bash
./mvnw dependency:tree -Dverbose
~~~

Xem POM hiệu lực sau khi kết hợp parent, properties, profiles và dependencyManagement:

~~~bash
./mvnw help:effective-pom -Doutput=effective-pom.xml
~~~

Nếu cần khóa một dependency bắc cầu về version đã duyệt, có thể quản lý nó trong dependencyManagement của POM cha/BOM. Chỉ làm vậy sau khi kiểm tra compatibility; ép một version mới hơn không đảm bảo API tương thích với thư viện kéo dependency đó.

### Dùng Maven Enforcer để phát hiện xung đột

Maven Enforcer Plugin có thể áp dụng các rule kiểm soát dependency:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>enforce-dependency-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                    <requireUpperBoundDeps/>
                    <requireReleaseDeps/>
                    <requirePluginVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Các rule có mục đích khác nhau:

- dependencyConvergence phát hiện trường hợp graph kéo nhiều version khác nhau của cùng một dependency.
- requireUpperBoundDeps phát hiện version được chọn thấp hơn version cao nhất được yêu cầu trong graph.
- requireReleaseDeps ngăn dependency SNAPSHOT trong cấu hình được kiểm tra.
- requirePluginVersions yêu cầu plugin build có version xác định theo chính sách Enforcer.

Version plugin 3.5.0 chỉ là ví dụ. Ghim một version đã kiểm chứng trong dự án. Một số rule có thể phát hiện xung đột hợp lệ do tương thích ngược hoặc cấu hình đặc thù; hãy xử lý bằng dependencyManagement, exclusions có lý do hoặc điều chỉnh dependency graph, không tắt toàn bộ Enforcer để pipeline xanh.

## 6. Ghim version của Maven plugin riêng với dependency

Build plugin cũng là dependency của chuỗi cung ứng. Maven plugin có thể tải thư viện riêng và ảnh hưởng compiler, test, archive, signing hoặc publishing.

Quản lý plugin version trong build/pluginManagement:

~~~xml
<build>
    <pluginManagement>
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
    </pluginManagement>
</build>
~~~

Plugin cần được khai báo/áp dụng trong build/plugins hoặc được kích hoạt bởi cấu hình phù hợp. pluginManagement quản lý version/cấu hình mặc định; nó không có nghĩa mọi plugin tùy chọn sẽ tự chạy.

Kiểm soát cả plugin trong settings/build:

- Ghim Maven Wrapper version và xác minh checksum distribution.
- Ghim version của compiler, test, source, Javadoc, signing, enforcer và publishing plugin.
- Review plugin transitive dependencies và release notes.
- Không dùng plugin version động.
- Kiểm tra effective POM để tìm plugin version bị kế thừa hoặc ghi đè.

## 7. Quản lý version bằng Gradle Version Catalog

Gradle Version Catalog tập trung tọa độ và version trong file gradle/libs.versions.toml:

~~~toml
[versions]
jackson = "2.18.2"
junit = "5.11.4"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

Trong build.gradle.kts:

~~~kotlin
dependencies {
    implementation(libs.jackson.databind)
    testImplementation(libs.junit.jupiter)
}
~~~

Catalog giúp dùng alias thống nhất giữa nhiều module và giảm việc lặp tọa độ/version. Tuy nhiên, catalog không phải lockfile: nó không ghi lại toàn bộ kết quả phân giải dependency bắc cầu và không thay thế dependency locking hoặc verification metadata.

Có thể quản lý plugin version trong cùng catalog:

~~~toml
[plugins]
spotless = { id = "com.diffplug.spotless", version = "6.25.0" }
~~~

Các version trong ví dụ chỉ minh họa cú pháp. Kiểm tra phiên bản plugin thực tế, tương thích Gradle/JDK và release notes trước khi ghim.

## 8. Dùng Gradle constraints và platform

Khi cần ràng buộc version cho dependency bắc cầu hoặc áp dụng một quy tắc chặt hơn catalog, Gradle hỗ trợ dependency constraints:

~~~kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("2.18.2")
            }
            because("Use the version reviewed for this release")
        }
    }
}
~~~

strictly đặt giới hạn version nghiêm ngặt. Nếu một dependency khác yêu cầu version không tương thích với ràng buộc này, Gradle có thể báo lỗi giải quyết thay vì âm thầm chọn version ngoài chính sách.

Có thể import BOM:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.18.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

platform đưa constraints từ BOM vào graph. enforcedPlatform ép version mạnh hơn và có thể ảnh hưởng consumer khi thư viện được publish; chỉ dùng khi thực sự cần và hiểu hệ quả. Với thư viện công khai, thường ưu tiên platform hoặc constraints có phạm vi phù hợp thay vì vô tình áp đặt version cho ứng dụng tiêu thụ.

## 9. Bật Gradle dependency locking

Version Catalog định nghĩa version mong muốn, còn dependency locking ghi lại version thực tế được Gradle chọn cho các configuration được khóa.

Trong build.gradle.kts của từng project cần khóa:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Với multi-project build, áp dụng cấu hình này cho các project cần khóa, ví dụ qua convention plugin hoặc cấu hình allprojects phù hợp với cấu trúc build.

Tạo/cập nhật lock state bằng một lần build có chủ đích:

~~~bash
./gradlew --write-locks build
~~~

Gradle tạo file gradle.lockfile cho project/configuration có dependency được resolve. Commit lockfile vào source control. Trong các lần build bình thường, Gradle dùng locked versions; khi dependency graph thay đổi, cập nhật lockfile bằng một thay đổi được review.

Một số điểm cần nhớ:

- Lockfile phản ánh dependency graph đã resolve cho các configuration được khóa.
- Configuration chưa được resolve có thể chưa có entry.
- Thay đổi version catalog hoặc BOM không tự động thay thế quy trình review lockfile.
- Khi nâng dependency, cập nhật lockfile có chủ đích rồi xem diff.
- Nếu project dùng nhiều subproject, kiểm tra lock state của từng project.

## 10. Xác minh artifact bằng Gradle dependency verification

Gradle có dependency verification để kiểm tra artifact được tải có khớp checksum hoặc chữ ký đã được tin cậy. Metadata nằm trong gradle/verification-metadata.xml.

Có thể khởi tạo metadata bằng:

~~~bash
./gradlew --write-verification-metadata sha256 build
~~~

Lệnh này thu thập metadata cho các dependency được resolve trong lần chạy. Sau đó review verification-metadata.xml và commit file vào source control.

### Trust-on-first-use cần được review

Không chấp nhận mù quáng checksum vừa được sinh ra từ cùng repository mà build đang kiểm tra. Nếu repository hoặc đường truyền đã bị xâm nhập ở lần tải đầu, checksum được ghi lại có thể khóa nhầm artifact độc hại.

Để thiết lập metadata đáng tin:

1. Tạo metadata trong môi trường sạch và nguồn repository đã được phê duyệt.
2. Đối chiếu checksum với nguồn độc lập hoặc artifact đã xác minh.
3. Với PGP signature, xác minh fingerprint public key qua kênh đáng tin cậy.
4. Review các entry mới, thay đổi hoặc bị xóa trong verification-metadata.xml.
5. Chạy build CI với verification bật để phát hiện artifact không khớp.

Checksum xác nhận byte có khớp digest đã lưu; nó không tự chứng minh ai tạo artifact. Chữ ký xác nhận artifact được ký bởi khóa tương ứng; cần xác minh fingerprint của khóa đó trước khi tin người ký.

## 11. Kiểm soát repository và nguồn tải dependency

Ngay cả version cố định cũng có thể bị rủi ro nếu artifact được tải từ repository không đáng tin cậy. Dự án nên:

- Chỉ cấu hình Maven Central và repository nội bộ đã được phê duyệt.
- Dùng repository manager/proxy tập trung nếu tổ chức có chính sách đó.
- Hạn chế mavenLocal trong release build vì nội dung local có thể khác repository công khai.
- Không thêm repository lạ chỉ để khắc phục nhanh lỗi resolve.
- Phân biệt repository cho dependency với repository cho build plugin.
- Dùng content filter/exclusive repository trong Gradle khi cần giới hạn group được phép đến từ một nguồn.
- Kiểm tra mirror, profiles và settings.xml trên CI; cấu hình của máy cá nhân không được là điều kiện ẩn để build thành công.

### Maven mirror

Tổ chức có thể cấu hình mirror trong settings.xml để buộc Maven lấy dependency từ repository manager đã duyệt:

~~~xml
<mirrors>
    <mirror>
        <id>approved-repository-manager</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven-proxy/</url>
    </mirror>
</mirrors>
~~~

URL là ví dụ. Repository manager cần có chính sách proxy, cache, kiểm soát namespace và audit phù hợp. Không dùng mirrorOf * nếu endpoint đó không thực sự proxy các repository cần thiết hoặc chưa được vận hành đáng tin cậy.

### Gradle repository allowlist

Gradle có thể giới hạn module/group mà một repository được phép cung cấp:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/maven-proxy/")
        content {
            includeGroupByRegex("org\\.example(\\..*)?")
        }
    }
    mavenCentral()
}
~~~

Regex chỉ là ví dụ cho namespace org.example. Thiết kế repository order và content filter cần nhất quán giữa các module; không để một group nội bộ vô tình được tải từ public repository không phù hợp.

## 12. Kiểm tra dependency graph trong CI

CI nên kiểm tra dependency graph thay vì chỉ chạy compile:

### Maven

~~~bash
./mvnw -B -ntp dependency:tree -Dverbose
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
./mvnw -B -ntp verify
~~~

Kiểm tra version đã chọn, dependency bị omitted, profile đang active và plugin version cuối cùng. Enforcer nên chạy ở validate để phát hiện dependency conflict hoặc version SNAPSHOT theo chính sách.

### Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew check
~~~

dependencies hiển thị graph của configuration; dependencyInsight giải thích vì sao một version được chọn và rule nào ảnh hưởng đến lựa chọn. Chạy các lệnh trên trong CI khi cập nhật dependency hoặc khi graph thay đổi ngoài dự kiến.

### Lưu bằng chứng của lần build

Release record có thể lưu:

- Git tag và commit SHA.
- Maven/Gradle Wrapper version và JDK.
- POM effective hoặc Gradle lockfile.
- Dependency verification metadata.
- Dependency tree hoặc resolved dependency report.
- SBOM theo định dạng và chính sách tổ chức.
- Version của build/signing/publishing plugin.
- Checksum của artifact phát hành.

Không cần publish các file nội bộ này như Maven artifact nếu không có yêu cầu; lưu chúng trong CI artifact store hoặc release record có kiểm soát truy cập.

## 13. Cập nhật dependency có kiểm soát

Ghim version không có nghĩa là giữ nguyên mãi mãi. Dependency cũ có thể chứa lỗ hổng đã biết hoặc không còn tương thích với JDK mới. Nhóm nên có lịch cập nhật và quy trình review:

1. Theo dõi security advisory, CVE và thông báo từ maintainer.
2. Tạo pull request cập nhật một dependency hoặc một BOM có phạm vi rõ ràng.
3. Đọc release notes, migration guide và compatibility requirements.
4. Cập nhật version catalog/dependencyManagement/pluginManagement.
5. Cập nhật Gradle lockfile và verification metadata khi cần.
6. Chạy test, dependency convergence, vulnerability scan và kiểm tra SBOM diff.
7. Review checksum/signature của artifact mới từ nguồn tin cậy.
8. Merge sau khi kiểm tra đạt; ghi lại lý do và version đã duyệt.

Automation bot có thể tạo PR nâng version, nhưng không nên tự động merge thay đổi dependency production chỉ dựa vào số version mới. Bằng chứng tương thích, kiểm tra bảo mật và review vẫn cần thiết.

### Nâng theo nhóm tương thích

Một BOM có thể quản lý nhiều module liên quan. Khi nâng BOM, graph có thể thay đổi trên diện rộng. Review dependency tree/SBOM diff và test integration trước khi phát hành. Tránh cập nhật nhiều hệ sinh thái không liên quan trong một PR lớn vì sẽ khó xác định thay đổi nào gây lỗi.

## 14. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Hai lần build chọn version khác nhau | Dynamic selector, range hoặc SNAPSHOT | Chuyển sang version cụ thể, cập nhật lockfile và kiểm tra metadata |
| Dependency trực tiếp đã pin nhưng transitive vẫn đổi | Chưa quản lý dependency bắc cầu hoặc graph thay đổi | Xem dependency tree/insight, quản lý version bằng BOM/constraints và lock |
| Maven báo dependency convergence | Nhiều nhánh yêu cầu version khác nhau | Xem cây dependency, chọn version tương thích và quản lý trong dependencyManagement |
| Enforcer báo requireUpperBoundDeps | Version được chọn thấp hơn một yêu cầu trong graph | Kiểm tra nhánh kéo version cao hơn, cập nhật BOM hoặc loại bỏ dependency xung đột có lý do |
| Gradle lockfile thay đổi ngoài dự kiến | Dependency mới được resolve hoặc configuration chưa khóa | Xem diff lockfile, dependencyInsight và áp dụng locking cho configuration cần thiết |
| Gradle báo checksum mismatch | Artifact tải về khác metadata đã tin cậy | Dừng build, kiểm tra repository/proxy và artifact; không cập nhật checksum để bỏ qua lỗi |
| PGP verification không hợp lệ | Chữ ký sai hoặc fingerprint chưa được tin cậy | Xác minh public key/fingerprint qua kênh độc lập và kiểm tra artifact |
| Plugin version thay đổi dù dependency không đổi | Plugin chưa được pin hoặc pluginManagement bị ghi đè | Ghim plugin version và kiểm tra effective POM/settings pluginManagement |
| Build local thành công nhưng CI thất bại | Local cache, mavenLocal, profile hoặc settings khác nhau | So toolchain, active profiles, repository và chạy CI từ môi trường sạch |
| Không tải được dependency sau khi siết repository | Content filter/mirror không cho phép group cần thiết | Kiểm tra allowlist và repository mapping; chỉ thêm nguồn đã được duyệt |
| Nâng BOM làm nhiều test thất bại | BOM đổi một nhóm version tương thích | Xem graph diff, release notes và nâng theo kế hoạch có test integration |
| Version đã pin nhưng artifact nguồn không đáng tin | Repository không được kiểm soát hoặc artifact bị thay | Dùng repository được duyệt, checksum/signature verification và audit provenance |

Không xử lý checksum/signature mismatch bằng cách xóa verification metadata hoặc tắt rule trên CI. Trước hết phải xác định artifact nào được tải, từ đâu và vì sao khác với bằng chứng đã duyệt.

## 15. Checklist quản lý version cho release

- [ ] Dependency trực tiếp dùng version cụ thể hoặc BOM đã ghim.
- [ ] Không có dynamic selector, version range hoặc SNAPSHOT ngoài chính sách.
- [ ] Dependency bắc cầu đã được kiểm tra bằng dependency tree/insight.
- [ ] Maven dependencyManagement/BOM được quản lý tập trung.
- [ ] Maven build plugin có version cụ thể trong pluginManagement.
- [ ] Gradle Version Catalog có version rõ ràng.
- [ ] Gradle dependency locking được bật và lockfile được commit.
- [ ] Gradle verification metadata được review và commit.
- [ ] PGP fingerprint được xác minh qua nguồn đáng tin.
- [ ] Repository/mirror/plugin repository nằm trong allowlist.
- [ ] Maven Wrapper/Gradle Wrapper và JDK được ghim.
- [ ] Enforcer hoặc CI rule phát hiện xung đột và SNAPSHOT không được phép.
- [ ] Dependency update PR có test, security review và SBOM/graph diff.
- [ ] Release record lưu commit, toolchain, resolved graph và checksum artifact.

## 16. Bài tập thực hành

### Bài tập 1: Version động trong release

Một POM khai báo dependency version là 3.+. Build hôm nay chọn 3.4.1, tuần sau chọn 3.5.0 mà source code không đổi.

**Câu hỏi:** Vì sao xảy ra và nên sửa thế nào?

**Đáp án:** 3.+ là version động, resolver có thể chọn version khác khi metadata repository thay đổi. Ghim version cụ thể đã được kiểm chứng, kiểm tra dependency graph và cập nhật theo PR có review.

### Bài tập 2: Dependency bắc cầu xung đột

Thư viện A kéo jackson-core 2.17.x, thư viện B kéo jackson-core 2.18.x. Maven chọn một version theo dependency mediation.

**Câu hỏi:** Làm sao xác định và kiểm soát version cuối?

**Đáp án:** Chạy dependency:tree -Dverbose để xem các nhánh và version bị bỏ qua. Chọn version tương thích, quản lý bằng dependencyManagement/BOM và dùng Enforcer dependencyConvergence để phát hiện xung đột ở các lần build sau.

### Bài tập 3: Catalog không phải lockfile

Gradle project có libs.versions.toml ghim jackson-databind 2.18.2 nhưng dependency graph vẫn thay đổi sau khi một thư viện khác được nâng.

**Câu hỏi:** Vì sao Version Catalog chưa đủ?

**Đáp án:** Catalog tập trung version khai báo, không lưu toàn bộ kết quả phân giải transitive dependency. Bật dependency locking, tạo và commit gradle.lockfile, rồi kiểm tra graph bằng dependencyInsight.

### Bài tập 4: Checksum được sinh trong lần tải đầu

Một developer chạy Gradle để tạo verification-metadata.xml từ artifact vừa tải trên repository. Không có bước đối chiếu checksum với nguồn độc lập.

**Câu hỏi:** Có thể tin metadata ngay không?

**Đáp án:** Chưa. Đây là trust-on-first-use; nếu artifact hoặc repository đã bị xâm nhập, checksum vừa ghi có thể xác nhận nhầm nội dung độc hại. Đối chiếu digest hoặc PGP fingerprint qua nguồn đáng tin, review metadata rồi mới commit.

### Bài tập 5: Nâng BOM

Một PR nâng BOM làm thay đổi version của mười dependency và một số integration test thất bại.

**Câu hỏi:** Nên xử lý như thế nào?

**Đáp án:** Xem dependency graph/SBOM diff và release notes của BOM, xác định module bị ảnh hưởng, kiểm tra compatibility và sửa integration test hoặc cấu hình. Không bỏ toàn bộ kiểm tra chỉ để chấp nhận BOM mới.

### Bài tập 6: Plugin chưa được pin

Dependency của ứng dụng đều có version cụ thể nhưng Maven plugin compiler không khai báo version.

**Câu hỏi:** Chuỗi cung ứng có còn biến động không?

**Đáp án:** Có. Plugin build cũng là công cụ bên ngoài và có thể thay đổi hành vi hoặc dependency riêng. Ghim plugin trong pluginManagement, kiểm tra effective POM và dùng Enforcer requirePluginVersions.

### Bài tập 7: Repository không được duyệt

Build thêm một repository lạ để tải được một dependency nội bộ có cùng groupId với một artifact công khai.

**Câu hỏi:** Rủi ro nào cần đánh giá?

**Đáp án:** Có nguy cơ dependency confusion hoặc tải artifact từ nguồn không đúng chủ sở hữu. Xác minh namespace, giới hạn group bằng repository content filter/exclusive repository, dùng repository manager đã duyệt và kiểm tra nguồn artifact.

Quản lý dependency an toàn cần kết hợp **version cụ thể, quy tắc điều phối dependency bắc cầu, lock/verification metadata, repository được kiểm soát và cập nhật có review**. Khi CI lưu được dependency graph và bằng chứng xác minh cùng release, nhóm có thể giải thích chính xác mỗi artifact được build từ tập thành phần nào và phát hiện sớm thay đổi ngoài dự kiến.

## Tài liệu tham khảo chính thức

- [Apache Maven: Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency mediation, dependencyManagement và version.
- [Apache Maven: POM Reference](https://maven.apache.org/pom.html) — properties, dependencyManagement, pluginManagement và profiles.
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/) — dependency convergence và rule kiểm soát build.
- [Gradle: Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — khai báo alias/version tập trung.
- [Gradle: Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — khóa version đã resolve.
- [Gradle: Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — checksum và chữ ký artifact.
- [Gradle: Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html) — version constraints và rich versions.

Các version trong ví dụ chỉ minh họa cách cấu hình, không phải danh sách phiên bản mới nhất hoặc khuyến nghị cho mọi dự án. Kiểm tra compatibility, release notes và advisory trước khi chọn version dùng trong release.
