# Phân biệt bản thử nghiệm thay đổi được với release bất biến

Trong quá trình phát triển thư viện JVM, nhóm thường cần công bố một bản build để ứng dụng khác thử nghiệm trước khi phát hành chính thức. Maven dùng hậu tố **-SNAPSHOT** để biểu thị loại phiên bản phát triển này. Các lần publish tiếp theo có thể thay nội dung của cùng một phiên bản SNAPSHOT, giúp consumer tiếp tục dùng tọa độ ổn định trong lúc mã nguồn thay đổi. Ngược lại, một release như **1.6.0** là phiên bản đã công bố và phải giữ nguyên nội dung sau khi phát hành.

Với Maven Central, hai loại này còn đi qua hai luồng khác nhau: SNAPSHOT được phân phối qua snapshot repository của Central Portal, còn release được gửi qua quy trình validation và publication thông thường. Nhóm cần hiểu khác biệt về version, metadata, lưu trữ, xác minh và cách consumer cập nhật cache để tránh dùng nhầm artifact thử nghiệm như một release ổn định.

Bài học thuộc chương **SNAPSHOT và release** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, tập trung vào cách lựa chọn phiên bản, publish và consume đúng loại artifact.

## 1. SNAPSHOT và release giải quyết hai nhu cầu khác nhau

| Đặc điểm | SNAPSHOT | Release |
| --- | --- | --- |
| Mục đích | Chia sẻ bản build đang phát triển để tích hợp và kiểm thử. | Phân phối phiên bản đã được duyệt cho người dùng. |
| Cách đặt version | Kết thúc bằng hậu tố **-SNAPSHOT**, ví dụ 1.6.0-SNAPSHOT. | Version cố định, không kết thúc bằng **-SNAPSHOT**, ví dụ 1.6.0. |
| Nội dung | Có thể được publish lại và cập nhật theo thời gian. | Không được sửa/ghi đè sau khi đã publish lên Maven Central. |
| Cơ chế lưu | Repository metadata trỏ tới bản snapshot có timestamp/build number mới nhất. | Mỗi version là một tọa độ phát hành cố định. |
| Validation trên Central Portal | Luồng SNAPSHOT không chạy component validation. | Bundle release đi qua validation trước khi publish. |
| Thời gian lưu | Snapshot trên Central Portal hiện được dọn sau 90 ngày. | Release đã công bố được giữ theo chính sách repository; không có vòng đời xóa tự động giống SNAPSHOT. |
| Người tiêu thụ | Developer, CI và nhóm tích hợp đang thử nghiệm. | Ứng dụng production hoặc người dùng cần phiên bản ổn định. |
| Mức tin cậy | Có thể thay đổi giữa hai lần resolve; cần ghi nhận build cụ thể khi điều tra. | Tọa độ version xác định cùng nội dung đã phát hành. |

Ví dụ cùng một thư viện có thể đi qua các phiên bản:

~~~text
1.6.0-SNAPSHOT    Bản đang phát triển, có thể publish nhiều lần
1.6.0             Release chính thức
1.7.0-SNAPSHOT    Nhánh phát triển tiếp theo
1.7.0             Release kế tiếp
~~~

Maven xem SNAPSHOT là phiên bản phát triển trước release. Khi release 1.6.0 được tạo, nhóm thường chuyển version dự án từ 1.6.0-SNAPSHOT sang 1.6.0, sau đó tăng version phát triển thành 1.7.0-SNAPSHOT.

Không dùng SNAPSHOT cho dependency production nếu ứng dụng cần hành vi ổn định và có thể tái tạo. Một build hôm nay và build tuần sau cùng khai báo 1.6.0-SNAPSHOT có thể tải hai nội dung khác nhau.

## 2. Vì sao release bất biến còn SNAPSHOT có thể thay đổi?

Release là một cam kết đối với consumer: cùng GAV phải đại diện cho cùng artifact. Nếu một nhóm ghi đè JAR tại tọa độ 1.6.0, người dùng có thể nhận nội dung khác nhau tùy thời điểm tải hoặc cache. Điều này làm mất khả năng tái lập build, điều tra sự cố và xác minh checksum/chữ ký.

Vì vậy, Maven Central không cho phép sửa hoặc ghi đè component đã publish. Nếu phát hiện lỗi trong release 1.6.0, cách xử lý là sửa source, kiểm thử và phát hành version mới như 1.6.1. Không upload một JAR khác dưới cùng GAV 1.6.0.

SNAPSHOT có mục đích khác. Consumer muốn lấy bản mới nhất của nhánh phát triển mà không cần sửa dependency version sau mỗi lần build. Repository cập nhật metadata để trỏ tới bản snapshot mới. Điều này tiện cho tích hợp liên tục, nhưng cũng có nghĩa:

- Hai lần resolve cùng version SNAPSHOT có thể tải hai binary khác nhau.
- Build cache hoặc local repository có thể giữ lại bản cũ.
- Một test pass hôm nay không đảm bảo cùng dependency sẽ cho kết quả y hệt ngày mai.
- Nếu cần tái hiện một lỗi, phải ghi nhận timestamp/build number hoặc checksum của snapshot thực tế.

**Không dùng cùng một version SNAPSHOT như một mốc release.** Khi đã chọn một binary làm ứng viên phát hành, hãy tạo release version riêng, chạy lại quy trình kiểm tra và publish theo luồng release.

## 3. Cách Maven biểu diễn snapshot timestamped

Trong POM của dự án, developer thường khai báo base version:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>retry-client</artifactId>
<version>1.6.0-SNAPSHOT</version>
~~~

Khi deploy lên snapshot repository, Maven thường tạo một phiên bản có timestamp và build number. Ví dụ minh họa:

~~~text
Base version:       1.6.0-SNAPSHOT
Timestamp:          20261130.091530
Build number:       4
Resolved version:   1.6.0-20261130.091530-4
~~~

Tệp trên repository có thể mang tên:

~~~text
retry-client-1.6.0-20261130.091530-4.jar
retry-client-1.6.0-20261130.091530-4.pom
~~~

Đường dẫn thư mục vẫn dựa trên base version:

~~~text
com/acme/platform/retry-client/1.6.0-SNAPSHOT/
~~~

Trong thư mục đó, repository metadata mô tả timestamp/build number và mapping giữa từng classifier/extension với version thực tế. Tệp metadata quan trọng là **maven-metadata.xml**.

Ví dụ rút gọn:

~~~xml
<metadata>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261130.091530</timestamp>
            <buildNumber>4</buildNumber>
        </snapshot>
        <snapshotVersions>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.6.0-20261130.091530-4</value>
                <updated>20261130091530</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.6.0-20261130.091530-4</value>
                <updated>20261130091530</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
~~~

Đây là ví dụ minh họa cấu trúc metadata; giá trị thực do repository tạo và có thể có các entry riêng cho sources, Javadoc hoặc classifier khác.

Khi consumer khai báo 1.6.0-SNAPSHOT, Maven đọc metadata để tìm timestamped artifact hiện hành. Developer thông thường không phải tự viết timestamp/build number vào POM consumer. Cơ chế metadata giúp version base tiếp tục ổn định trong file cấu hình, trong khi binary thực tế được cập nhật theo từng lần deploy.

## 4. Bật quyền publish SNAPSHOT cho namespace trên Central Portal

Trước khi publish SNAPSHOT lên Central Portal, namespace cần được bật quyền SNAPSHOT riêng. Namespace đã Verified chưa đồng nghĩa SNAPSHOT publishing đã bật.

Thực hiện:

1. Đăng nhập Central Publisher Portal bằng account có quyền quản lý namespace.
2. Mở trang Namespaces.
3. Tìm namespace muốn dùng để publish SNAPSHOT.
4. Mở menu hành động của namespace.
5. Chọn **Enable SNAPSHOTs**.
6. Xác nhận thao tác trong hộp thoại.
7. Kiểm tra badge cho biết SNAPSHOT publishing đã được bật.

Ví dụ namespace:

~~~text
Namespace: com.acme
GroupId:   com.acme.platform
Version:   1.6.0-SNAPSHOT
~~~

GroupId phải nằm trong namespace đã xác minh và tài khoản publish cần có quyền phù hợp. Nếu menu Enable SNAPSHOTs không xuất hiện, kiểm tra account, namespace ownership và quyền organization/namespace trước khi yêu cầu hỗ trợ.

Việc bật SNAPSHOT là một thiết lập theo namespace. Không cần tạo namespace riêng cho mỗi SNAPSHOT version, và không nên dùng groupId ngoài phạm vi được cấp quyền chỉ để né thiết lập này.

## 5. Publish SNAPSHOT bằng central-publishing-maven-plugin

Central Publishing Maven Plugin hỗ trợ publish version kết thúc bằng -SNAPSHOT trực tiếp tới đúng snapshot location. Tính năng này có từ plugin **0.7.0** trở lên; nên dùng phiên bản hiện hành phù hợp với Maven/JDK của dự án và kiểm tra release notes trước khi nâng cấp.

Ví dụ cấu hình:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Cấu hình này minh họa plugin và server ID. Credential Portal được đặt trong Maven settings, không lưu trong POM:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username><!-- Central Portal token username --></username>
            <password><!-- Central Portal token password --></password>
        </server>
    </servers>
</settings>
~~~

POM dự án có version SNAPSHOT:

~~~xml
<version>1.6.0-SNAPSHOT</version>
~~~

Chạy:

~~~bash
mvn clean deploy
~~~

Plugin nhận diện version SNAPSHOT và tự gửi component tới snapshot location phù hợp. Đây là luồng snapshot publishing; không tạo release deployment bundle để validation theo cách của version cố định. Tài liệu plugin cũng có tùy chọn **centralSnapshotsUrl** để chỉ định URL snapshot riêng; nếu không khai báo, plugin có thể fallback sang cấu hình Maven distributionManagement.

Nếu tổ chức muốn lưu SNAPSHOT tại repository riêng, cấu hình snapshotRepository hoặc repository có bật snapshots trong distributionManagement. Không cấu hình nhầm snapshot URL thành release repository.

## 6. Publish SNAPSHOT bằng Maven Deploy Plugin

Có thể dùng Maven Deploy Plugin thông thường với snapshot repository trong distributionManagement. Cách này hữu ích khi muốn giữ cấu hình deploy Maven chuẩn hoặc đang dùng một repository manager riêng.

Ví dụ POM:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Server ID phải khớp với server trong Maven settings. Credential publishing cần lấy từ Portal user token theo hướng dẫn Central Portal:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-snapshots</id>
            <username><!-- Central Portal token username --></username>
            <password><!-- Central Portal token password --></password>
        </server>
    </servers>
</settings>
~~~

Sau khi version dự án kết thúc bằng -SNAPSHOT, chạy:

~~~bash
mvn clean deploy
~~~

Maven chọn snapshotRepository theo distributionManagement. Nếu POM có cả release repository và snapshotRepository, Maven dựa vào hậu tố version để chọn đích tương ứng.

Không dùng URL repository tải artifact công khai như repo.maven.apache.org/maven2 làm nơi deploy. Đích SNAPSHOT của Central Portal là:

~~~text
https://central.sonatype.com/repository/maven-snapshots/
~~~

Nếu publish tới Nexus/Artifactory riêng, dùng URL snapshot repository của chính repository manager và credential tương ứng; không dùng token Portal cho một máy chủ khác nếu chính sách máy chủ không yêu cầu.

## 7. Publish SNAPSHOT bằng Gradle maven-publish

Gradle có thể publish SNAPSHOT qua plugin maven-publish tới snapshot repository của Central Portal.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.6.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "centralSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")

            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Đưa token username/password vào Gradle user properties hoặc secret store của CI. Ví dụ key trong user-level gradle.properties:

~~~properties
centralTokenUsername=TOKEN_USERNAME_FROM_PORTAL
centralTokenPassword=TOKEN_PASSWORD_FROM_PORTAL
~~~

Không commit các giá trị thật vào gradle.properties của repository. Với CI, inject chúng từ protected secrets và không bật debug có thể in credential.

Publish bằng task:

~~~bash
./gradlew publish
~~~

Task publish gửi publication tới repository SNAPSHOT đã khai báo. Nếu dự án có nhiều publication hoặc nhiều repository, kiểm tra task cụ thể được chạy để tránh publish nhầm component.

Gradle maven-publish dùng Maven repository protocol. Đây là cách phù hợp cho snapshot repository có hỗ trợ Maven-style publishing; không nhầm nó với Central Publisher API upload bundle dùng cho release workflow.

## 8. Consume SNAPSHOT bằng Maven

Consumer phải khai báo snapshot repository và bật snapshots. Có thể tắt releases trong repository này để tránh dùng nó như một nguồn release.

Ví dụ POM consumer:

~~~xml
<repositories>
    <repository>
        <id>central-portal-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
        </snapshots>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-client</artifactId>
        <version>1.6.0-SNAPSHOT</version>
    </dependency>
</dependencies>
~~~

Maven sẽ đọc snapshot metadata để resolve timestamped artifact. Khi nhóm publish bản SNAPSHOT mới, consumer có thể lấy bản mới khi kiểm tra repository theo chính sách update.

Để yêu cầu Maven kiểm tra lại SNAPSHOT thay vì dùng bản cache, chạy:

~~~bash
mvn -U clean verify
~~~

Tùy chọn -U yêu cầu Maven kiểm tra cập nhật cho snapshot và các release bị thiếu. Nếu repository policy hoặc local cache được cấu hình riêng, hãy xem log transfer để biết Maven đã tải metadata mới hay vẫn dùng artifact cũ.

Không nên bật snapshot repository toàn cục nếu chỉ một dependency cần dùng bản thử nghiệm. Có thể dùng profile Maven riêng để bật repository cho nhóm test/integration, giúp build production không vô tình resolve snapshot.

## 9. Consume SNAPSHOT bằng Gradle

Gradle cần khai báo snapshot repository riêng. Có thể giới hạn repository chỉ phục vụ đúng module đang thử nghiệm:

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.acme.platform", "retry-client")
        }
    }

    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:retry-client:1.6.0-SNAPSHOT")
}
~~~

Content filter giúp Gradle chỉ tìm module retry-client trong snapshot repository; các dependency khác vẫn có thể resolve từ Maven Central. Cách này hạn chế việc vô tình lấy một component không liên quan từ nguồn snapshot.

Khi cần buộc Gradle kiểm tra lại dependency:

~~~bash
./gradlew clean test --refresh-dependencies
~~~

Tùy cấu hình cache, Gradle có thể giữ metadata/artifact đã resolve. Nếu một SNAPSHOT vừa được cập nhật mà build vẫn dùng binary cũ, kiểm tra dependency report, repository order, content filter và cache refresh.

Không nên bật refresh dependencies trong mọi build production nếu không cần thiết; việc tải lại liên tục tăng lưu lượng và làm kết quả build phụ thuộc vào trạng thái repository tại thời điểm chạy.

## 10. Kiểm tra snapshot metadata và xác định chính xác binary đã dùng

Khi một test pass hoặc fail với SNAPSHOT, cần xác định binary thực tế. Có thể tải metadata từ đường dẫn base version:

~~~text
https://central.sonatype.com/repository/maven-snapshots/com/acme/platform/retry-client/1.6.0-SNAPSHOT/maven-metadata.xml
~~~

Kiểm tra các trường:

- **timestamp**: thời điểm snapshot được publish.
- **buildNumber**: số thứ tự của snapshot trong base version.
- **snapshotVersions**: mapping theo extension và classifier.
- **value**: timestamped version được dùng cho từng loại file.
- **updated**: thời điểm metadata của entry được cập nhật.

Có thể tải metadata:

~~~bash
curl --fail --location --show-error   https://central.sonatype.com/repository/maven-snapshots/com/acme/platform/retry-client/1.6.0-SNAPSHOT/maven-metadata.xml
~~~

Khi ghi bug report hoặc release evidence, không chỉ ghi “đã test 1.6.0-SNAPSHOT”. Nên ghi:

| Thông tin | Ví dụ |
| --- | --- |
| Base version | 1.6.0-SNAPSHOT |
| Timestamped version | 1.6.0-20261130.091530-4 |
| Build/CI run | pipeline 8421 |
| Commit | hash commit đã build |
| SHA-256 | digest của JAR thực tế |
| Thời điểm resolve | thời gian và timezone |
| Consumer | Maven/Gradle version, JDK và môi trường |

Maven metadata cho phép client tự resolve bản mới nhất, nhưng khi điều tra sự cố cần biết chính xác binary nào đã được tải. Ghi lại checksum và timestamp giúp tái tạo hoặc so sánh kết quả.

## 11. SNAPSHOT trên Central Portal không qua validation release

Một khác biệt quan trọng: Central Portal không chạy component validation đối với SNAPSHOT. Vì vậy, publish thành công SNAPSHOT không chứng minh bundle đã đạt toàn bộ yêu cầu validation của một release.

Cụ thể:

- SNAPSHOT được đưa lên snapshot repository bằng luồng tương thích Maven deploy.
- Không có deployment validation workflow giống release bundle.
- Consumer có thể dùng SNAPSHOT để tích hợp và thử nghiệm.
- Snapshot có thể bị cập nhật lại và bị dọn sau 90 ngày.
- Khi phát hành version cố định, nhóm vẫn phải tạo release bundle đầy đủ và đi qua validation.

Nếu cần thử nghiệm một candidate đã đi qua validation nhưng chưa publish công khai, Central Publisher API có tính năng manually testing a deployment bundle. Sau khi bundle đạt VALIDATED, build có thể cấu hình repository download để lấy file từ một deployment cụ thể hoặc từ bất kỳ validated deployment phù hợp. Cách này phù hợp khi muốn kiểm tra đúng release candidate trước khi bấm Publish; nó khác với việc publish SNAPSHOT lên snapshot repository.

Không dùng kết quả test SNAPSHOT thay cho release validation. SNAPSHOT có thể chứa binary mới nhất nhưng không chứng minh POM metadata, chữ ký và các điều kiện bundle của release đã đạt.

## 12. Chuyển từ SNAPSHOT sang release

Quy trình chuyển version thường diễn ra theo chu kỳ:

~~~mermaid
flowchart TD
    A[Phát triển trên 1.6.0-SNAPSHOT] --> B[Publish SNAPSHOT]
    B --> C[Consumer integration test]
    C --> D{Tính năng và API đạt?}
    D -- Chưa --> E[Sửa source và publish SNAPSHOT mới]
    E --> B
    D -- Đạt --> F[Chốt source commit và release notes]
    F --> G[Đổi version thành 1.6.0]
    G --> H[Build sạch, test và kiểm tra POM]
    H --> I[Tạo Sources/Javadoc và ký artifact]
    I --> J[Tạo release bundle và upload Portal]
    J --> K[Validation]
    K --> L{Validation đạt?}
    L -- Không --> M[Sửa source/bundle và xử lý version theo chính sách]
    M --> H
    L -- Có --> N[Publish release]
    N --> O[Consumer verification]
    O --> P[Đặt version phát triển tiếp theo 1.7.0-SNAPSHOT]
~~~

Các bước cần lưu ý:

1. Chốt commit source và kết quả test đã dùng cho candidate.
2. Cập nhật version từ 1.6.0-SNAPSHOT thành 1.6.0.
3. Kiểm tra POM không còn placeholder hoặc dependency SNAPSHOT ngoài chủ đích.
4. Build sạch trong môi trường release, tạo JAR, Sources/Javadoc và chữ ký theo yêu cầu.
5. Upload bundle qua Central Publisher Portal, chờ validation và publish.
6. Sau PUBLISHED, kiểm tra artifact công khai và chạy consumer test.
7. Chỉ sau khi release được ghi nhận, cập nhật nhánh phát triển thành 1.7.0-SNAPSHOT.

Không copy một JAR SNAPSHOT rồi đổi tên thành JAR release. Release cần được build từ source revision đã chốt với version release, kiểm tra metadata và ký đúng các tệp cuối cùng. Nếu candidate đã được kiểm thử bằng SNAPSHOT, hãy bảo đảm source commit và dependency đầu vào không thay đổi giữa candidate và release.

## 13. Tránh đưa SNAPSHOT vào dependency production

Một POM release công khai có dependency trỏ tới SNAPSHOT có thể khiến consumer production phụ thuộc vào một artifact thay đổi hoặc bị dọn sau 90 ngày.

Ví dụ dependency cần rà soát:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-core</artifactId>
    <version>1.7.0-SNAPSHOT</version>
</dependency>
~~~

Trước khi release, kiểm tra:

- POM được publish không chứa dependency SNAPSHOT ngoài chủ đích.
- Dependency management/BOM không ghim version SNAPSHOT.
- Plugin, extension hoặc build tool nội bộ không tự thêm snapshot dependency vào POM.
- Dependency bắc cầu không kéo SNAPSHOT từ repository riêng.
- Consumer production không bật snapshot repository hoặc profile thử nghiệm.

Có thể kiểm tra dependency tree:

~~~bash
mvn dependency:tree
~~~

Trong Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Nếu thấy SNAPSHOT, xác định dependency đến từ khai báo trực tiếp, dependency management hay dependency bắc cầu. Chỉ phát hành khi mọi dependency runtime cần thiết đều có version ổn định và có thể resolve từ repository mà consumer dự kiến sử dụng.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Publish SNAPSHOT bị từ chối | Namespace chưa bật SNAPSHOT hoặc tài khoản không có quyền. | Enable SNAPSHOTs trong namespace và kiểm tra publisher permission. |
| Maven báo version SNAPSHOT không hợp lệ khi upload release bundle | Đã gửi version -SNAPSHOT vào luồng release validation. | Dùng snapshot repository hoặc đổi sang release version cố định khi phát hành chính thức. |
| Consumer vẫn tải bản SNAPSHOT cũ | Local cache hoặc repository metadata chưa refresh. | Maven dùng -U; Gradle dùng --refresh-dependencies; kiểm tra maven-metadata.xml. |
| Không resolve được SNAPSHOT | Consumer chưa khai báo snapshot repository hoặc snapshots bị tắt. | Thêm repository đúng URL và bật snapshots. |
| Snapshot mất sau một thời gian | Snapshot cũ bị cleanup theo chính sách 90 ngày. | Publish lại bản cần dùng hoặc chuyển sang release version; không dựa vào SNAPSHOT làm kho lưu trữ lâu dài. |
| Build hai lần cho kết quả khác nhau | Cùng base version đã được publish lại với binary khác. | Ghi timestamped version, checksum và commit; dùng release cố định khi cần tái lập. |
| Release bị từ chối do dependency SNAPSHOT | POM release tham chiếu dependency chưa ổn định. | Publish dependency thành release trước hoặc dùng version release đã tồn tại. |
| Dùng snapshot URL làm release repository | Nhầm luồng publish. | Dùng release publishing qua Portal validation; chỉ dùng snapshot URL cho version -SNAPSHOT. |
| Dùng Central Search để xác minh SNAPSHOT | SNAPSHOT repository không phải luồng release/index public thông thường. | Kiểm tra snapshot repository trực tiếp và metadata theo GAV. |
| Test SNAPSHOT pass nhưng release validation fail | SNAPSHOT không trải qua component validation. | Kiểm tra bundle release, POM metadata, chữ ký, checksum và cấu trúc artifact. |

## 15. Bài thực hành: chọn đúng version và repository

Nhóm Acme đang phát triển thư viện:

~~~text
com.acme.platform:retry-client
~~~

Tình huống:

- Nhánh main đang ở version 1.6.0-SNAPSHOT.
- CI publish SNAPSHOT mỗi khi commit được merge.
- Nhóm tích hợp cần luôn thử bản mới nhất mà không đổi dependency version.
- Khi phát hành chính thức, nhóm muốn có tọa độ ổn định để production dùng lâu dài.
- Một developer báo Maven vẫn dùng JAR cũ dù CI vừa publish SNAPSHOT mới.
- Một tháng sau, nhóm cần kiểm tra lại lỗi đã gặp với SNAPSHOT cũ.

**Câu hỏi:**

1. Vì sao 1.6.0-SNAPSHOT phù hợp cho nhánh phát triển?
2. Consumer cần cấu hình repository nào và bật chính sách nào?
3. Vì sao Maven có thể tiếp tục dùng JAR cũ?
4. Cần lưu dữ liệu nào để tái hiện lỗi với snapshot cũ?
5. Khi release, nhóm cần tạo version nào và đi qua quy trình nào?
6. Nếu snapshot cũ đã bị cleanup sau 90 ngày, nhóm có thể dựa vào Central Portal snapshot repository để tải lại không?

**Hướng giải:**

1. SNAPSHOT cho phép publish lại cùng base version và consumer resolve bản mới thông qua metadata.
2. Khai báo Central Portal Snapshots URL và bật snapshots; tắt releases trên repository này. Có thể giới hạn repository theo module.
3. Maven local repository hoặc repository metadata có thể chưa được refresh theo update policy. Dùng -U, kiểm tra metadata và log download để xác nhận binary thực tế.
4. Ghi timestamped version, build number, checksum, commit, CI run, thời điểm resolve và môi trường consumer.
5. Đổi version thành 1.6.0, build/test sạch, kiểm tra POM, tạo artifact bổ trợ/chữ ký, upload release bundle, chờ validation và publish. Sau đó cập nhật nhánh phát triển thành 1.7.0-SNAPSHOT.
6. Không nên kỳ vọng. SNAPSHOT trên Portal được cleanup sau 90 ngày. Muốn lưu lâu dài, cần phát hành version cố định hoặc lưu artifact/build evidence trong hệ thống lưu trữ nội bộ phù hợp.

## 16. Checklist nghiệm thu SNAPSHOT và release

| Hạng mục | SNAPSHOT | Release |
| --- | --- | --- |
| Version | Kết thúc bằng -SNAPSHOT. | Version cố định, không có hậu tố -SNAPSHOT. |
| Namespace | Đã Verified và bật SNAPSHOT publishing. | Đã Verified và account có quyền publish. |
| Repository | Central Portal Snapshots hoặc snapshot repository đã cấu hình. | Central Publisher Portal release workflow. |
| Validation | Không có component validation trên snapshot flow. | Bundle phải vượt qua validation. |
| Thay đổi nội dung | Có thể publish lại cùng base version. | Không ghi đè version đã publish. |
| Metadata | Snapshot metadata ánh xạ base version sang timestamp/build number. | GAV release cố định. |
| Consumer | Bật snapshot repository và có chính sách refresh phù hợp. | Dùng Maven Central release repository và GAV cố định. |
| Cache | Cần quản lý update policy/local cache. | Cache có thể dùng ổn định theo version bất biến. |
| Retention | Snapshot trên Central Portal hiện được cleanup sau 90 ngày. | Release theo chính sách lưu giữ của Central. |
| Bằng chứng | Lưu commit, timestamped version, checksum và CI run. | Lưu GAV, deployment ID, checksum, chữ ký, validation và consumer test. |

SNAPSHOT là công cụ chia sẻ bản build đang phát triển; release là cam kết phân phối một phiên bản cố định. Maven metadata giúp consumer tự tìm timestamped snapshot mới, còn release version giữ nguyên nội dung sau khi publish. Khi tách rõ hai luồng, nhóm có thể tích hợp liên tục mà vẫn bảo vệ tính tái lập, nguồn gốc và độ ổn định của thư viện phát hành.

## Tài liệu chính thức

- [Sonatype – Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — bật SNAPSHOT theo namespace, publish/consume bằng Maven và Gradle, cleanup 90 ngày và giới hạn validation.
- [Sonatype – Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — hỗ trợ SNAPSHOT, cấu hình centralSnapshotsUrl và distributionManagement.
- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — cách tham chiếu deployment đã VALIDATED để kiểm thử trước khi publish release.
- [Apache Maven – Getting Started](https://maven.apache.org/guides/getting-started/) — ý nghĩa SNAPSHOT và quy trình chuyển version sang release.
- [Apache Maven – Remote Repositories](https://maven.apache.org/repositories/remote.html) — timestamped snapshot và cách consumer resolve metadata.
- [Apache Maven – Repository Metadata](https://maven.apache.org/repositories/metadata.html) — metadata cấp version và snapshotVersions.
