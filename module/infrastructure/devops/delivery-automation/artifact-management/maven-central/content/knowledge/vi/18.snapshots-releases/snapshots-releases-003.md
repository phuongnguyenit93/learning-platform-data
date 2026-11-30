# Bật khả năng xuất bản SNAPSHOT cho namespace theo yêu cầu dịch vụ

Trong quá trình phát triển thư viện JVM, nhóm thường cần chia sẻ một bản build chưa phải release cuối cùng để ứng dụng khác thử nghiệm. Maven biểu diễn loại phiên bản này bằng hậu tố \x60-SNAPSHOT\x60, ví dụ \x601.4.0-SNAPSHOT\x60. Central Publisher Portal hỗ trợ lưu và phân phối SNAPSHOT qua một repository riêng, nhưng namespace phải được bật quyền xuất bản SNAPSHOT trước khi gửi artifact.

Việc bật tính năng được thực hiện trong Central Portal ở cấp **namespace**. Sau khi bật, nhóm vẫn phải cấu hình Maven hoặc Gradle gửi SNAPSHOT đến đúng endpoint. Đây là hai việc riêng: quyền namespace cho phép sử dụng dịch vụ, còn cấu hình build xác định nơi upload.

## 1. SNAPSHOT khác release như thế nào?

Release và SNAPSHOT phục vụ hai mục đích khác nhau:

| Thuộc tính | Release | SNAPSHOT |
| --- | --- | --- |
| Ví dụ version | \x601.4.0\x60 | \x601.5.0-SNAPSHOT\x60 |
| Mục đích | Bản phát hành ổn định để ứng dụng phụ thuộc lâu dài | Bản phát triển trước release để nhóm khác thử nghiệm |
| Nội dung theo cùng version | Bất biến sau khi publish | Có thể được cập nhật/ghi đè theo lần deploy |
| Repository | Maven Central release repository | Central Portal Snapshots repository |
| Validation release | Có quy trình validation của Central Portal | Không chạy validation component như release |
| Thời hạn lưu | Theo chính sách lưu trữ release của Central | SNAPSHOT hiện được dọn sau 90 ngày |
| Mức độ phù hợp | Dependency production cần tọa độ ổn định | CI, tích hợp liên tục, thử nghiệm giữa các nhóm |

Không phát hành version kết thúc bằng \x60-SNAPSHOT\x60 qua luồng release thông thường. Nếu đưa SNAPSHOT vào một deployment release, validation có thể trả lỗi \x60version cannot be a SNAPSHOT\x60. Hãy cấu hình đường xuất bản SNAPSHOT riêng.

## 2. Điều kiện trước khi bật SNAPSHOT cho namespace

Trước khi bật, xác nhận:

1. Tổ chức/cá nhân đã có tài khoản Central Portal.
2. Namespace đích đã được đăng ký và hiển thị trong trang Namespaces.
3. Namespace đó thuộc chủ thể phát hành và groupId của module nằm trong phạm vi namespace đã xác minh.
4. Người thao tác có quyền quản lý namespace trong Portal.
5. Nhóm đã quyết định rõ module nào sẽ publish SNAPSHOT và ai được phép chạy pipeline.

Nếu namespace chưa được đăng ký, hoàn tất đăng ký và xác minh namespace trước. Không chọn một namespace chỉ vì tên phù hợp với dự án; phải có quyền sử dụng namespace đó.

Tính năng SNAPSHOT được bật theo namespace. Bật cho một namespace không tự động bật cho mọi namespace khác trong cùng tài khoản hoặc tổ chức. Khi dự án dùng nhiều namespace, kiểm tra từng namespace sẽ phát hành SNAPSHOT.

## 3. Bật SNAPSHOT trong Central Portal

Theo tài liệu Sonatype hiện hành, đây là thao tác tự phục vụ trên trang Namespaces:

1. Đăng nhập tại \x60https://central.sonatype.com\x60 bằng tài khoản có quyền quản lý namespace.
2. Mở trang **Namespaces**.
3. Tìm đúng namespace sẽ phát hành SNAPSHOT.
4. Mở menu ba chấm ở hàng namespace đó.
5. Chọn **Enable SNAPSHOTs**.
6. Đọc hộp thoại xác nhận và chọn **Confirm**.
7. Kiểm tra hàng namespace xuất hiện badge cho biết SNAPSHOT publishing đã được bật.

Ví dụ minh họa trạng thái trước và sau:

~~~text
Trước:
com.acme.platform       Verified

Sau khi Enable SNAPSHOTs và Confirm:
com.acme.platform       Verified    SNAPSHOTs enabled
~~~

Tên badge có thể được trình bày khác đôi chút theo giao diện Portal, nhưng cần xác nhận trạng thái enabled trên đúng namespace.

### Có cần gửi yêu cầu cho Central Support không?

Thông thường không. Nếu namespace đã được đăng ký và tài khoản có quyền, người quản lý có thể bật trực tiếp bằng menu **Enable SNAPSHOTs**. Chỉ liên hệ Central Support khi:

- Namespace cần dùng không xuất hiện trong danh sách.
- Người thao tác không có quyền quản lý namespace hoặc quyền hiển thị không đúng.
- Menu bật SNAPSHOT không có dù namespace đã đăng ký.
- Portal báo lỗi khi xác nhận hoặc trạng thái enabled không xuất hiện.

Khi liên hệ hỗ trợ, cung cấp namespace, tài khoản/tổ chức liên quan, thời điểm thao tác và thông báo lỗi. Không gửi user token, mật khẩu hoặc khóa ký trong yêu cầu hỗ trợ.

## 4. Bật SNAPSHOT không tự động cấu hình pipeline

Sau khi bật namespace, Portal cho phép publish SNAPSHOT trong phạm vi đó. Việc này **không**:

- Tự sửa version trong POM hoặc Gradle build.
- Tự chuyển repository URL của pipeline.
- Tạo user token hoặc cấp quyền publish cho người chưa được ủy quyền.
- Tự tạo artifact JAR, source JAR, Javadoc hoặc chữ ký.
- Chạy validation như deployment release.
- Biến một SNAPSHOT thành release bất biến.

Vì vậy, cần kiểm tra cả trạng thái namespace và cấu hình publish. Nếu namespace đã bật nhưng build vẫn gửi version SNAPSHOT tới endpoint release, việc publish vẫn thất bại.

## 5. Xuất bản SNAPSHOT bằng Central Publishing Maven Plugin

Central Publishing Maven Plugin hỗ trợ xuất bản version SNAPSHOT trực tiếp. Theo tài liệu Sonatype, cần dùng plugin phiên bản **0.7.0 trở lên**. Khi plugin gặp version kết thúc bằng \x60-SNAPSHOT\x60, nó tự gửi component đến vị trí SNAPSHOT phù hợp.

Ví dụ cấu hình plugin trong \x60pom.xml\x60:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Thay \x60YOUR_VERIFIED_PLUGIN_VERSION\x60 bằng phiên bản cụ thể đã được dự án kiểm chứng và ghim, bảo đảm từ 0.7.0 trở lên. Không để placeholder trong POM thực tế.

Credentials dùng user token của Central Portal trong \x60settings.xml\x60:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Hai giá trị là user token do Central Portal cấp, không phải mật khẩu đăng nhập giao diện. Không commit file settings chứa giá trị thật vào Git; trong CI hãy nạp chúng từ secret store.

Đặt version trong POM:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>runtime-api</artifactId>
<version>2.2.0-SNAPSHOT</version>
~~~

Chạy:

~~~bash
./mvnw clean deploy
~~~

Trên Windows dùng \x60mvnw.cmd clean deploy\x60. Với version SNAPSHOT, plugin hỗ trợ sẽ chuyển artifact đến Central Portal Snapshots. Không dùng \x60mvn deploy\x60 để kết luận một release đã qua validation: SNAPSHOT không đi qua validation/deployment lifecycle như release.

### Khi cần dùng repository SNAPSHOT do nhóm tự quản lý

Plugin tôn trọng cấu hình Maven \x60distributionManagement\x60. Nếu muốn gửi SNAPSHOT tới repository riêng, có thể khai báo \x60snapshotRepository\x60 hoặc một \x60repository\x60 có bật snapshots:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Đây là ví dụ repository nội bộ. Nếu cấu hình repository riêng, hãy kiểm tra URL và credentials theo hệ thống của tổ chức. Không vô tình chuyển SNAPSHOT khỏi Central Portal khi mục tiêu là chia sẻ bản build qua dịch vụ Central.

## 6. Xuất bản bằng Maven Deploy Plugin mặc định

Nếu chưa dùng Central Publishing Maven Plugin hỗ trợ SNAPSHOT, có thể dùng Maven Deploy Plugin mặc định với \x60distributionManagement\x60 trỏ tới endpoint snapshots của Portal:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Trong \x60settings.xml\x60, server ID phải khớp với \x60snapshotRepository/id\x60:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-portal-snapshots</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Sau đó chạy:

~~~bash
./mvnw clean deploy
~~~

Maven Deploy Plugin gửi artifact SNAPSHOT đến URL đã khai báo. Hãy kiểm tra rằng version thực sự kết thúc bằng \x60-SNAPSHOT\x60 và server ID trùng khớp. Nếu dùng Central Publishing Maven Plugin, ưu tiên theo cấu hình của plugin đó; không cấu hình hai đường upload khác nhau cho cùng một lần release nếu chưa hiểu rõ thứ tự và đích gửi.

## 7. Xuất bản SNAPSHOT bằng Gradle

Gradle có thể dùng plugin \x60maven-publish\x60 và khai báo repository SNAPSHOT riêng. Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "2.2.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "runtime-api"
        }
    }

    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Ví dụ này dùng Java component; với Kotlin, Android hoặc Kotlin Multiplatform, cần chọn publication/component phù hợp với plugin dự án.

Gradle properties phải được cấp từ user-level \x60gradle.properties\x60 hoặc secret store của CI. Không ghi token thật vào \x60gradle.properties\x60 trong repository, \x60build.gradle.kts\x60 hoặc log pipeline.

Chạy task publish tương ứng, ví dụ:

~~~bash
./gradlew publish
~~~

Với nhiều publication hoặc repository, có thể gọi task cụ thể do Gradle tạo ra để giới hạn module và đích publish. Sau khi chạy, xác minh tọa độ và version đã được gửi tới Central Portal Snapshots.

## 8. Cách tiêu thụ SNAPSHOT bằng Maven

Ứng dụng tiêu thụ phải khai báo repository SNAPSHOT. Ví dụ trong \x60pom.xml\x60:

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
~~~

Dependency:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>runtime-api</artifactId>
    <version>2.2.0-SNAPSHOT</version>
</dependency>
~~~

Khai báo repository chỉ bật SNAPSHOT và tắt release để Maven không tìm nhầm release ở nguồn này. Release dependency vẫn có thể được lấy từ Maven Central mặc định.

## 9. Cách tiêu thụ SNAPSHOT bằng Gradle

Trong \x60build.gradle.kts\x60 của ứng dụng:

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.acme.platform", "runtime-api")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:runtime-api:2.2.0-SNAPSHOT")
}
~~~

Content filter giới hạn repository SNAPSHOT cho đúng module, tránh để Gradle tìm mọi dependency ở repository này. Đặt \x60mavenCentral()\x60 riêng cho các dependency release thông thường.

### Vì sao cần repository riêng?

Central Portal Snapshots và Maven Central release repository phục vụ hai loại version khác nhau. Khai báo repository SNAPSHOT tường minh giúp người đọc build file biết dependency nào là bản thử nghiệm, đồng thời giảm nguy cơ resolve nhầm artifact.

## 10. Maven metadata và các bản SNAPSHOT được cập nhật

Một version như \x602.2.0-SNAPSHOT\x60 là tên version logic mà người tiêu thụ khai báo. Repository có thể lưu từng lần deploy bằng tên timestamp và build number, cùng metadata để ánh xạ version logic tới bản thực tế.

Ví dụ minh họa:

~~~text
com/acme/platform/runtime-api/2.2.0-SNAPSHOT/
├── maven-metadata.xml
├── runtime-api-2.2.0-20261130.063000-1.pom
├── runtime-api-2.2.0-20261130.063000-1.jar
├── runtime-api-2.2.0-20261130.063000-2.pom
└── runtime-api-2.2.0-20261130.063000-2.jar
~~~

Tên timestamp/build number ở trên chỉ minh họa cách Maven biểu diễn unique snapshot. Không tự đổi tên file hoặc sửa metadata thủ công. Build tool và repository quản lý mapping giữa version SNAPSHOT và bản timestamp cụ thể.

Nếu developer không nhận được bản SNAPSHOT mới nhất, có thể do cache ở máy tiêu thụ. Với Maven, có thể dùng:

~~~bash
./mvnw -U clean verify
~~~

\x60-U\x60 yêu cầu Maven kiểm tra cập nhật cho SNAPSHOT và metadata liên quan. Với Gradle, có thể làm mới dependency cache bằng:

~~~bash
./gradlew --refresh-dependencies build
~~~

Không chạy refresh liên tục trong mọi build vì sẽ tăng request mạng và thời gian build. Dùng khi cần xác nhận bản SNAPSHOT mới đã được publish.

## 11. Giới hạn và cách quản trị SNAPSHOT

SNAPSHOT được thiết kế cho phát triển và thử nghiệm, vì vậy có những giới hạn cần hiểu:

- **Có thể thay đổi:** cùng tọa độ SNAPSHOT có thể trỏ tới nội dung mới ở lần deploy tiếp theo.
- **Không có validation release:** Portal không thực hiện component validation như luồng release; nhóm phải tự kiểm tra chất lượng bundle.
- **Dọn sau 90 ngày:** SNAPSHOT hiện được làm sạch sau khoảng thời gian này. Không dùng repository này làm kho lưu trữ vĩnh viễn.
- **Không thay thế release:** khi cần dependency ổn định cho production, phát hành version không có hậu tố SNAPSHOT qua release workflow.
- **Cần bật namespace trước:** nếu chưa bật tính năng cho namespace, publish có thể bị từ chối dù cấu hình build đúng.
- **Dùng endpoint riêng:** không gửi SNAPSHOT vào endpoint release hoặc dùng luồng validation release để mong nhận trạng thái giống release.

### Không dùng SNAPSHOT làm bằng chứng release đã được kiểm chứng

Vì SNAPSHOT không chạy validation, việc upload thành công chỉ cho biết dịch vụ nhận artifact. Nếu muốn thử một bundle đã qua validation nhưng chưa công khai release, có thể dùng tính năng tải deployment đã VALIDATED để kiểm thử trước publish. Đây là luồng thử nghiệm deployment release, khác với repository SNAPSHOT.

## 12. Tích hợp SNAPSHOT vào CI/CD

Một pipeline SNAPSHOT có thể chạy khi commit vào nhánh phát triển hoặc theo lịch:

~~~text
Commit vào nhánh develop
          |
          v
Build + unit/integration test
          |
          v
Tạo POM và artifact
          |
          v
Publish version -SNAPSHOT
          |
          v
Central Portal Snapshots repository
          |
          v
Ứng dụng tích hợp tải bản mới để kiểm thử
~~~

Các nguyên tắc vận hành:

1. Chỉ publish từ nhánh hoặc tag được tổ chức cho phép; không cấp token cho mã từ pull request không tin cậy.
2. Dùng version có hậu tố SNAPSHOT và endpoint riêng.
3. Dùng Central Portal user token từ secret store; giới hạn job nào có thể đọc token.
4. Chạy test trước khi publish vì Portal không validation component.
5. Lưu commit SHA, thời điểm build và version để biết SNAPSHOT đến từ source nào.
6. Thông báo cho nhóm tiêu thụ khi có bản thử nghiệm mới.
7. Không để ứng dụng production phụ thuộc lâu dài vào SNAPSHOT.
8. Khi đạt chất lượng release, tạo version ổn định và dùng quy trình release riêng.

### Phân biệt pipeline SNAPSHOT và release

| Bước | Pipeline SNAPSHOT | Pipeline release |
| --- | --- | --- |
| Version | Kết thúc bằng -SNAPSHOT | Version ổn định, không có -SNAPSHOT |
| Namespace | Phải bật SNAPSHOT publishing | Namespace đã xác minh và có quyền publish |
| Repository đích | Central Portal Snapshots URL | Central Publisher Portal/Maven Central release |
| Validation Portal | Không | Có |
| Có thể ghi lại cùng version | Có thể cập nhật SNAPSHOT | Không được ghi đè GAV đã publish |
| Mục đích | Thử nghiệm, tích hợp liên tục | Phân phối chính thức |

Giữ hai pipeline tách biệt giúp tránh việc một nhánh phát triển vô tình phát hành SNAPSHOT như release hoặc một release bị gửi vào repository thử nghiệm.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy Enable SNAPSHOTs | Namespace chưa đăng ký, không có quyền quản lý hoặc đang xem nhầm namespace | Kiểm tra trang Namespaces và quyền tài khoản; liên hệ Central Support nếu quyền hiển thị sai |
| Đã bấm Confirm nhưng chưa thấy badge | Thao tác chưa hoàn tất hoặc Portal chưa cập nhật giao diện | Tải lại trang, xác nhận đúng namespace và kiểm tra trạng thái; lưu thông báo lỗi nếu có |
| Publish SNAPSHOT bị từ chối | Namespace chưa bật hoặc token không có quyền | Kiểm tra badge enabled, Portal user token và quyền publish |
| Release validation báo version cannot be a SNAPSHOT | Đang gửi SNAPSHOT qua release deployment workflow | Chuyển sang snapshot repository endpoint và deploy-compatible workflow |
| Maven gửi SNAPSHOT vào repository nội bộ | distributionManagement trỏ tới snapshotRepository khác | Kiểm tra URL và ID trong POM/settings.xml |
| Gradle publish không tới Central Portal Snapshots | Repository URL hoặc credentials sai | Kiểm tra URL, user token và task publish cụ thể |
| HTTP 401 | Token sai, dùng mật khẩu Portal hoặc secret chưa được cấp | Tạo/kiểm tra Portal user token và secret mapping |
| HTTP 403 | Namespace chưa bật SNAPSHOT hoặc tài khoản không đủ quyền | Kiểm tra trạng thái namespace và quyền của chủ thể |
| Consumer không thấy bản mới | Cache SNAPSHOT/metadata ở Maven hoặc Gradle | Làm mới dependency có chủ đích bằng -U hoặc --refresh-dependencies |
| SNAPSHOT cũ biến mất | Repository đã dọn dữ liệu sau 90 ngày | Publish lại bản cần dùng hoặc chuyển sang release ổn định nếu đã sẵn sàng |
| Nhóm kỳ vọng validation results nhưng không thấy | SNAPSHOT không chạy validation như release | Chạy test/kiểm tra trong CI của nhóm; dùng deployment VALIDATED để thử release nếu cần |

Khi điều tra, ghi lại namespace, GAV, repository URL, công cụ/plugin version và thông báo lỗi. Không đưa user token hoặc khóa ký vào log hay ticket.

## 14. Bài tập thực hành

### Bài tập 1: Bật SNAPSHOT cho namespace

Nhóm đã xác minh namespace \x60com.acme.platform\x60 nhưng chưa từng publish SNAPSHOT.

**Câu hỏi:** Người quản lý namespace cần thao tác gì?

**Đáp án:** Đăng nhập Central Portal, mở Namespaces, tìm \x60com.acme.platform\x60, mở menu ba chấm, chọn Enable SNAPSHOTs và xác nhận. Sau đó kiểm tra badge SNAPSHOT enabled trên đúng namespace.

### Bài tập 2: Có cần gửi ticket để bật?

Namespace đã xuất hiện trong Portal và người thao tác có quyền quản lý namespace. Nhóm muốn bật SNAPSHOT.

**Câu hỏi:** Có cần mở ticket Central Support trước không?

**Đáp án:** Không trong luồng thông thường. Tính năng có thể bật trực tiếp từ menu namespace. Chỉ liên hệ Support khi namespace hoặc tùy chọn không hiển thị, quyền sai hoặc thao tác gặp lỗi.

### Bài tập 3: Chọn endpoint đúng

POM có version \x602.3.0-SNAPSHOT\x60 nhưng distributionManagement đang trỏ tới endpoint release.

**Câu hỏi:** Cần sửa gì?

**Đáp án:** Cấu hình đường publish SNAPSHOT tới \x60https://central.sonatype.com/repository/maven-snapshots/\x60 bằng plugin hỗ trợ SNAPSHOT hoặc Maven Deploy Plugin. Không gửi version SNAPSHOT qua release deployment workflow.

### Bài tập 4: Plugin Maven quá cũ

Dự án dùng central-publishing-maven-plugin phiên bản 0.6.0 và muốn publish SNAPSHOT trực tiếp.

**Câu hỏi:** Cần kiểm tra điều gì?

**Đáp án:** Tài liệu Sonatype yêu cầu plugin hỗ trợ SNAPSHOT từ version 0.7.0 trở lên. Nâng lên một phiên bản cụ thể đã được dự án kiểm chứng, ghim version và chạy thử trên môi trường CI.

### Bài tập 5: Consumer không nhận bản mới

Nhà phát hành đã deploy \x602.3.0-SNAPSHOT\x60 lần thứ hai, nhưng Maven consumer vẫn dùng nội dung cũ.

**Câu hỏi:** Có thể kiểm tra bằng cách nào?

**Đáp án:** Kiểm tra repository metadata và dùng \x60mvn -U clean verify\x60 để yêu cầu Maven kiểm tra cập nhật SNAPSHOT. Nếu dùng Gradle, có thể chạy \x60--refresh-dependencies\x60. Chỉ refresh khi cần để tránh request mạng không cần thiết.

### Bài tập 6: Dùng SNAPSHOT trong production

Một ứng dụng production phụ thuộc vào \x602.3.0-SNAPSHOT\x60 vì nhóm muốn luôn nhận bản mới nhất.

**Câu hỏi:** Rủi ro là gì và nên chuyển thế nào?

**Đáp án:** Nội dung SNAPSHOT có thể thay đổi, không qua validation release và có thể bị dọn sau 90 ngày. Khi API đã ổn định, phát hành version release không có hậu tố SNAPSHOT, kiểm tra chữ ký/metadata và cập nhật dependency production sang GAV bất biến.

### Bài tập 7: Upload thành công nhưng không có Validation Results

Pipeline báo publish SNAPSHOT thành công nhưng nhóm không thấy deployment validation trên tab Deployments.

**Câu hỏi:** Có nhất thiết là lỗi không?

**Đáp án:** Không. SNAPSHOT được gửi qua repository tương thích deploy và không chạy component validation như release, nên không có Validation Results theo deployment workflow thông thường. Hãy kiểm tra artifact trong snapshot repository và kết quả test của CI.

Khả năng xuất bản SNAPSHOT chỉ nên được bật cho namespace có chủ thể quản lý rõ ràng và có nhu cầu chia sẻ bản thử nghiệm. Sau khi bật trong Central Portal, cấu hình đúng endpoint, credentials và version giúp Maven/Gradle gửi artifact đến repository riêng; pipeline cần tự chạy kiểm thử và lưu thông tin source revision vì SNAPSHOT không có validation và bảo đảm bất biến như release.

## Tài liệu tham khảo chính thức

- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — bật SNAPSHOT cho namespace, publish và consume bằng Maven/Gradle.
- [Sonatype: Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/) — phân biệt SNAPSHOT với release deployment workflow.
- [Sonatype: Register a Namespace](https://central.sonatype.org/register/namespace/) — đăng ký và xác minh namespace.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — cấu hình Central Publishing Maven Plugin và user token.

Tài liệu được đối chiếu với hướng dẫn Sonatype hiện hành ngày 30/11/2026. Kiểm tra tài liệu chính thức trước khi nâng plugin hoặc thay đổi quy trình vì endpoint, giao diện Portal và giới hạn dịch vụ có thể được cập nhật.
