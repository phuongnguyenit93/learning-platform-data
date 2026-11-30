# Phân biệt plugin cộng đồng với công cụ được Sonatype trực tiếp hỗ trợ

Khi dùng Gradle để phát hành thư viện JVM lên Maven Central, nhóm thường bắt gặp nhiều plugin có tên và cách cấu hình khá giống nhau. Một số plugin do cộng đồng phát triển, một số công cụ do Sonatype duy trì, còn Gradle có sẵn plugin maven-publish để gửi artifact đến repository Maven tương thích. Những lựa chọn này không có cùng chủ thể hỗ trợ, không nhất thiết dùng cùng API và cũng không có cùng quy trình phát hành.

Điểm cần xác định trước khi chọn công cụ là **ai chịu trách nhiệm hỗ trợ plugin, plugin nói chuyện trực tiếp với Central Publisher Portal hay đi qua lớp tương thích cũ, và ai xử lý khi release thất bại**. Theo tài liệu Sonatype tại thời điểm biên soạn (30/11/2026), Sonatype hiện chưa cung cấp Gradle plugin chính thức để publish trực tiếp lên Central Publisher Portal. Sonatype công bố các phương thức xuất bản được hỗ trợ như Maven plugin, Portal Publisher API và upload bundle; đồng thời duy trì OSSRH Staging API như một lớp tương thích cho một số plugin hiện có.

## 1. Ba lớp thường bị nhầm lẫn

Trước tiên, cần phân biệt ba khái niệm:

| Khái niệm | Ai duy trì? | Vai trò |
| --- | --- | --- |
| Gradle plugin cộng đồng | Tác giả hoặc tổ chức bên ngoài Sonatype | Tạo publication, ký artifact, giao tiếp với Central Portal hoặc API tương thích |
| Công cụ/API do Sonatype trực tiếp cung cấp | Sonatype | Nhận deployment, xác thực, kiểm tra, publish và quản lý trạng thái phát hành |
| Gradle maven-publish | Gradle | Tạo publication và gửi tệp theo giao thức Maven repository; không tự triển khai toàn bộ workflow của Central Portal |

Một plugin cộng đồng có thể hoạt động tốt với Central Portal, có tài liệu tốt và được sử dụng rộng rãi. Điều đó vẫn không biến plugin thành sản phẩm được Sonatype hỗ trợ. Ngược lại, một plugin có thể không do Sonatype viết nhưng dùng OSSRH Staging API mà Sonatype vận hành; khi đó cần tách việc hỗ trợ lớp API tương thích khỏi việc hỗ trợ mã plugin.

## 2. Tình trạng hỗ trợ Gradle theo tài liệu Sonatype

Trang hướng dẫn Gradle của Sonatype hiện ghi rõ rằng **chưa có Gradle plugin chính thức để xuất bản lên Maven Central thông qua Central Publishing Portal**. Trang này giới thiệu JReleaser và một danh sách lựa chọn do cộng đồng duy trì, đồng thời nêu rõ các dự án trong danh sách không được Sonatype hỗ trợ; khi có vấn đề với plugin, người dùng cần liên hệ tác giả hoặc nhóm duy trì plugin.

Điều đó có nghĩa:

- Không có plugin Gradle chính thức do Sonatype phát hành để cấu hình như plugin Maven Central chính thức.
- Sonatype vẫn hỗ trợ các giao diện xuất bản trực tiếp như Portal Publisher API và upload bundle.
- Sonatype duy trì một dịch vụ tương thích OSSRH Staging API để giúp một số quy trình/plugin cũ chuyển sang Portal.
- Plugin cộng đồng có thể tích hợp trực tiếp Portal API hoặc dùng lớp tương thích; cần đọc tài liệu plugin để biết chính xác đường đi.

Đây là trạng thái theo tài liệu Sonatype được kiểm tra ngày 30/11/2026. Trước khi bắt đầu dự án mới hoặc nâng plugin, hãy mở trang tài liệu Gradle chính thức để xác nhận trạng thái mới nhất vì hỗ trợ Gradle có thể thay đổi.

## 3. Những phương thức xuất bản Sonatype trực tiếp hỗ trợ

Sonatype cung cấp một số phương thức có tài liệu và đầu mối hỗ trợ trực tiếp:

| Phương thức | Cách hoạt động | Khi nào phù hợp |
| --- | --- | --- |
| Central Publishing Maven Plugin | Plugin chính thức tạo bundle từ Maven project, gửi lên Portal để validation và publish | Dự án dùng Maven hoặc có thể dùng Maven làm bước release |
| Portal Publisher API | CI hoặc client tự gửi bundle, truy vấn trạng thái, publish hoặc drop deployment qua API | Dự án muốn kiểm soát workflow trong Gradle hoặc hệ thống tự động hóa riêng |
| Upload bundle qua Central Portal | Build tạo ZIP/TAR.GZ theo Maven Repository Layout; người phát hành upload qua giao diện Portal | Quy trình release cần review thủ công hoặc số lượng release ít |
| Portal OSSRH Staging API | Dịch vụ tương thích một phần với API staging Nexus Repository Manager 2 cũ | Dự án muốn tiếp tục dùng plugin Gradle/Nexus cũ trong khi chuyển sang Portal |

### 3.1. Maven plugin chính thức

Sonatype cung cấp central-publishing-maven-plugin với tọa độ plugin:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

Đây là plugin dành cho Maven, không phải Gradle plugin. Maven sử dụng user token được khai báo trong settings.xml. Khi chạy lifecycle deploy, plugin tạo bundle và tải lên Portal để validation. Plugin hỗ trợ trực tiếp bởi Sonatype nhưng không tự tạo mọi điều kiện để bundle hợp lệ: dự án vẫn cần chuẩn bị metadata POM, source/Javadoc JAR, chữ ký GPG và kiểm tra nội dung artifact.

Nếu một dự án dùng Gradle để compile/test nhưng chọn Maven làm bước publish, nhóm cần xác định rõ cách chuyển artifact và POM sang Maven publication. Không nên chạy song song hai cơ chế publish cho cùng GAV.

### 3.2. Portal Publisher API

Portal Publisher API là giao diện HTTP do Sonatype tài liệu hóa. Client gửi deployment bundle lên endpoint upload, nhận deployment ID, truy vấn trạng thái và yêu cầu publish hoặc drop theo quyền được cấp.

Luồng tổng quát:

~~~text
Gradle build
    |
    v
Tạo JAR, POM, sources, Javadoc, chữ ký và checksum
    |
    v
Đóng gói theo Maven Repository Layout
    |
    v
POST bundle lên Portal Publisher API
    |
    v
Nhận deployment ID và kiểm tra trạng thái
    |
    v
Validation thành công
    |
    v
Publish hoặc yêu cầu người quản lý publish trên Portal
~~~

API sử dụng Central Portal user token. Với API, cặp token username/password được ghép theo quy tắc xác thực và gửi trong Authorization header. Không hard-code token vào build.gradle.kts hoặc script được commit. Tài liệu API chính thức là nguồn tham chiếu cho endpoint, header, kiểu dữ liệu và trạng thái deployment.

Nếu nhóm tự viết task Gradle hoặc client gọi API, nhóm chịu trách nhiệm bảo trì client, xử lý lỗi mạng, retry, polling trạng thái và cập nhật khi API thay đổi. Sonatype hỗ trợ API theo tài liệu; Sonatype không tự hỗ trợ mã Gradle client do nhóm viết.

### 3.3. Upload bundle

Central Portal cho phép upload archive chứa nhiều component và các tệp đi kèm. Archive phải tuân theo Maven Repository Layout, bao gồm đường dẫn group/artifact/version, POM, artifact, chữ ký và checksum theo yêu cầu.

Một bundle ZIP có thể được tạo từ Gradle task hoặc pipeline. Người phát hành upload qua giao diện Portal; nếu tự động hóa, dùng Publisher API với loại publishing phù hợp. Cách này không cần một Gradle plugin publish chuyên biệt, nhưng dự án phải chịu trách nhiệm tạo bundle đúng cấu trúc và kiểm tra mọi tệp trước upload.

## 4. Plugin Gradle cộng đồng: ví dụ và ranh giới hỗ trợ

Sonatype liệt kê một số lựa chọn cộng đồng trong tài liệu Gradle. Danh sách và mức độ hoạt động của dự án có thể thay đổi; ví dụ thường gặp gồm:

| Công cụ/plugin | Mô tả | Ranh giới hỗ trợ |
| --- | --- | --- |
| Vanniktech Gradle Maven Publish Plugin | Tự động cấu hình publication cho Java, Kotlin, Android và tích hợp Central Portal | Plugin do cộng đồng duy trì; vấn đề plugin liên hệ tác giả |
| JReleaser | Công cụ tự động hóa release, có tích hợp Gradle và hỗ trợ Central Publisher Portal | Dự án JReleaser duy trì công cụ; không phải Gradle plugin chính thức của Sonatype |
| Gradle Nexus Publish Plugin | Tương tác với Nexus staging API; có thể dùng Portal OSSRH Staging API tương thích | Plugin do cộng đồng duy trì; Sonatype hỗ trợ dịch vụ tương thích theo phạm vi công bố |
| GradleUp NMCP và các plugin Portal khác | Các lựa chọn cộng đồng kết nối với Central Portal hoặc workflow riêng | Kiểm tra tác giả, release, tài liệu, license và kênh hỗ trợ của từng dự án |

Tài liệu Sonatype có thể liệt kê một plugin trong nhóm alternatives nhưng đồng thời tuyên bố những plugin đó **không được Sonatype hỗ trợ**. Việc được liệt kê chỉ giúp người dùng biết lựa chọn tồn tại; không phải chứng nhận bảo mật, đảm bảo tương thích hoặc cam kết hỗ trợ.

### 4.1. Ví dụ Vanniktech plugin

Vanniktech Gradle Maven Publish Plugin là một lựa chọn cộng đồng phổ biến. Tài liệu của dự án hướng dẫn cấu hình Central Portal, chữ ký GPG và metadata POM. Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "YOUR_VERIFIED_PLUGIN_VERSION"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

Thay YOUR_VERIFIED_PLUGIN_VERSION bằng phiên bản cụ thể đã kiểm tra. Không dùng placeholder trong build thực tế. Plugin có thể tự nhận diện một số loại project và cấu hình source/Javadoc publication; vẫn cần đọc hướng dẫn cho Java, Kotlin, Android hoặc Kotlin Multiplatform mà dự án đang dùng.

Plugin cần user token của Central Portal và khóa ký GPG. Tài liệu plugin hướng dẫn dùng Gradle properties ở cấp người dùng hoặc biến môi trường trong CI. Username/password xuất bản là user token được tạo trong Central Portal, không phải mật khẩu đăng nhập Portal.

Ví dụ tên property:

~~~properties
mavenCentralUsername=TOKEN_USERNAME_FROM_SECRET_STORE
mavenCentralPassword=TOKEN_PASSWORD_FROM_SECRET_STORE
~~~

Các giá trị thật phải được nạp từ secret store hoặc cấu hình cá nhân không thuộc Git. Không commit token hay private key vào repository. Cần xem tài liệu plugin đang ghim để xác nhận chính xác tên property, cấu hình ký, hành vi publish và tùy chọn automatic release.

### 4.2. Ví dụ JReleaser

JReleaser là công cụ release độc lập có tích hợp Gradle. Sonatype ghi nhận JReleaser trong mục community plugins của tài liệu Gradle và chỉ ra khả năng publish qua Central Publisher Portal. Đây là lựa chọn khi nhóm muốn quản lý nhiều bước release ngoài riêng thao tác upload Maven artifact.

Khi đánh giá JReleaser, kiểm tra:

- Phiên bản Gradle plugin và phiên bản JReleaser core có tương thích không.
- Cấu hình Central Portal dùng user token hay cơ chế xác thực nào.
- Cách chuẩn bị bundle, ký artifact và cung cấp metadata.
- Cách kiểm tra deployment status và chọn manual/automatic release.
- Kênh issue, release notes và license của dự án.

Sonatype hỗ trợ Portal API theo tài liệu của mình; các lỗi trong cấu hình hoặc mã tích hợp JReleaser cần được xử lý theo kênh hỗ trợ của JReleaser.

## 5. Gradle maven-publish không đồng nghĩa có tích hợp Central Portal

Gradle có sẵn plugin maven-publish để tạo MavenPublication và gửi artifact đến một Maven repository. Plugin này là thành phần của Gradle, không phải plugin cộng đồng. Tuy nhiên, nó **không tự triển khai đầy đủ workflow Central Publisher Portal** như tạo deployment, quản lý trạng thái, validation và publish.

Ví dụ cấu hình repository Maven thông thường:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("library") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "releaseRepository"
            url = uri("https://repo.example.org/maven/releases")
        }
    }
}
~~~

Đoạn này có thể publish đến repository Maven tương thích. Nếu thay URL bằng endpoint OSSRH cũ, điều đó không làm nó trở thành client Central Portal hiện hành. OSSRH đã kết thúc hoạt động ngày 30/06/2025; các quy trình cũ cần chuyển sang Portal hoặc dịch vụ tương thích được Sonatype công bố.

### Dùng maven-publish qua OSSRH Staging API

Sonatype duy trì Portal OSSRH Staging API như một dịch vụ tương thích một phần với API staging Nexus Repository Manager 2. Tài liệu Sonatype liệt kê Gradle maven-publish trong nhóm đã được thử tương thích, nhưng cách tích hợp có bước thủ công để deployment được chuyển vào Central Publisher Portal.

Với loại plugin “Maven-API-like” chỉ gửi các lệnh PUT đến cấu trúc Maven repository, URL repository được thay bằng endpoint tương thích:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "portalOssrhStaging"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

Credentials phải là Central Portal user token. OSSRH token cũ sẽ không xác thực được với dịch vụ này và có thể nhận HTTP 401. Tên property trong ví dụ là do dự án tự quy ước; cung cấp chúng qua Gradle user properties hoặc secret store.

### Bước bổ sung để deployment xuất hiện trong Portal

Các lệnh PUT theo Maven layout không cho dịch vụ biết rõ khi nào một deployment bắt đầu và kết thúc. Theo tài liệu Sonatype, với loại API này, dịch vụ hiện phân biệt staging theo IP. Sau khi tải đủ artifact, CI cần gọi endpoint manual upload của OSSRH Staging API từ **cùng IP** đã upload:

~~~text
POST /manual/upload/defaultRepository/<namespace>
~~~

Hoặc dùng endpoint tìm repository để lấy repository key rồi gửi yêu cầu upload tương ứng. Vì vậy, chỉ chạy task publish của maven-publish có thể chưa đủ để deployment xuất hiện trong Portal. Cần triển khai đúng bước chuyển deployment và kiểm tra trạng thái trong Central Portal.

Đây là một compatibility path có giới hạn, không phải Portal Publisher API trực tiếp. Đọc phần known limitations của Sonatype trước khi chọn cách này cho CI phân tán hoặc nhiều người cùng publish.

## 6. Dùng Gradle Nexus Publish Plugin qua lớp tương thích

Nếu dự án đã dùng Gradle Nexus Publish Plugin để quản lý staging repository theo workflow OSSRH cũ, Sonatype công bố cách chuyển endpoint sang Portal OSSRH Staging API.

Ví dụ cấu hình:

~~~kotlin
nexusPublishing {
    repositories {
        sonatype {
            nexusUrl.set(
                uri("https://ossrh-staging-api.central.sonatype.com/service/local/")
            )
            snapshotRepositoryUrl.set(
                uri("https://central.sonatype.com/repository/maven-snapshots/")
            )
        }
    }
}
~~~

Đây là ví dụ cấu hình endpoint theo tài liệu Sonatype; các property credentials và staging profile có thể cần cấu hình thêm theo phiên bản plugin. Khi dùng plugin Nexus staging, repository được đưa vào Portal khi staging repository được đóng (close). Cần dùng Portal user token thay cho OSSRH token cũ.

### Giới hạn cần hiểu trước

- OSSRH Staging API là bản triển khai tương thích **một phần**, không phải bản Nexus Repository Manager 2 đầy đủ.
- Staging repository có phạm vi theo user; nhiều user cùng ghi vào một staging repository không được hỗ trợ theo giới hạn đã công bố.
- Với Maven-like API, staging repository được cô lập theo IP.
- Repository cần được đóng hoặc gửi thủ công sang Portal mới xuất hiện trong Deployments.
- Sau khi deployment được chuyển vào Portal, nội dung không thể tiếp tục sửa như staging repository mở cũ; nếu có lỗi cần xử lý theo workflow drop/redeploy.

Vì vậy, cần thử nghiệm với đúng plugin version, CI runner và mạng thực tế trước khi chuyển release production.

## 7. Phân biệt Portal API trực tiếp và OSSRH Staging API

Hai giao diện này đều do Sonatype vận hành nhưng mục tiêu và cách sử dụng khác nhau:

| Tiêu chí | Portal Publisher API | Portal OSSRH Staging API |
| --- | --- | --- |
| Mục tiêu | Giao diện xuất bản trực tiếp cho Central Publisher Portal | Lớp tương thích để hỗ trợ plugin/workflow staging Nexus cũ |
| Kiểu upload | Gửi deployment bundle qua API | Mô phỏng một phần API Maven/Nexus staging |
| Nhận diện deployment | API trả deployment ID rõ ràng | Có quy tắc gom request; Maven-like API phụ thuộc IP |
| Theo dõi trạng thái | Dùng endpoint status theo deployment ID | Có endpoint tìm repository và API upload thủ công |
| Đối tượng phù hợp | Client mới hoặc pipeline có thể tạo bundle | Plugin cũ cần chuyển đổi ít thay đổi |
| Giới hạn | Nhóm phải tự xây và duy trì client nếu không dùng plugin tích hợp | Có known limitations về user, IP, staging và thao tác chuyển Portal |

Nếu bắt đầu dự án mới và muốn tự động hóa bằng Gradle, ưu tiên đánh giá một plugin cộng đồng có tích hợp trực tiếp Portal API hoặc tự tạo bundle rồi dùng Publisher API. Chỉ chọn OSSRH Staging API khi cần duy trì plugin cũ hoặc khi các giới hạn của nó phù hợp với hạ tầng phát hành.

## 8. Tiêu chí chọn plugin cộng đồng

Vì plugin cộng đồng không được Sonatype hỗ trợ, nhóm cần tự đánh giá rủi ro và khả năng bảo trì.

### 8.1. Tình trạng dự án

- Có release gần đây và lịch sử thay đổi rõ ràng không?
- Có maintainer chịu trách nhiệm và quy trình xử lý security issue không?
- Có issue tồn đọng liên quan Central Portal, signing hoặc Gradle compatibility không?
- Plugin có được thử trên phiên bản Gradle/JDK mà dự án sử dụng không?
- License có phù hợp với chính sách của tổ chức không?

### 8.2. Đường đi xuất bản

- Plugin gọi Portal Publisher API trực tiếp, dùng OSSRH Staging API hay chỉ publish tới Maven repository tùy ý?
- Có tạo bundle đúng Maven Repository Layout không?
- Có hỗ trợ deployment ID, polling trạng thái và release/drop không?
- Có hỗ trợ user token mới của Central Portal không?
- Có phân biệt manual release và automatic release không?
- Có xử lý retry mà không tạo deployment trùng hoặc gửi thiếu artifact không?

### 8.3. Chất lượng publication

- POM có đủ name, description, URL, license, developers và SCM không?
- Có source JAR và Javadoc JAR phù hợp với loại project không?
- Tất cả artifact được ký theo yêu cầu không?
- Checksum và chữ ký có được tạo cho đúng tệp cuối cùng không?
- Multi-module publication có đúng GAV, classifier và dependency metadata không?

### 8.4. Ranh giới hỗ trợ

Trước khi đưa plugin vào release pipeline, ghi rõ:

| Thành phần | Đầu mối xử lý khi lỗi |
| --- | --- |
| Plugin cộng đồng, DSL, task hoặc bug của plugin | Maintainer/tác giả plugin |
| Portal Publisher API theo hợp đồng API | Sonatype Central Support theo tài liệu API |
| OSSRH Staging API compatibility service | Sonatype trong phạm vi dịch vụ và known limitations |
| Gradle build logic do tổ chức tự viết | Nhóm build/release của tổ chức |
| GPG key, user token, CI secrets và quyền namespace | Chủ sở hữu quy trình phát hành của tổ chức |

Không mở ticket Sonatype cho lỗi logic bên trong plugin cộng đồng chỉ vì plugin gửi artifact đến Central. Tài liệu Sonatype yêu cầu liên hệ tác giả plugin đối với các dự án cộng đồng.

## 9. Quy trình thử nghiệm plugin trước release

Không kiểm tra plugin bằng cách phát hành ngay một version production. Dùng namespace đã xác minh và quy trình thử nghiệm phù hợp để xác nhận toàn bộ luồng.

1. **Ghim plugin version:** dùng version cụ thể, không dùng dynamic version hoặc latest.
2. **Ghim Gradle/JDK:** dùng Gradle Wrapper và JDK baseline mà CI sẽ sử dụng.
3. **Kiểm tra credentials:** dùng Central Portal user token trong secret store; không dùng OSSRH token cũ hoặc mật khẩu đăng nhập Portal.
4. **Kiểm tra signing:** cấu hình GPG key riêng và xác minh chữ ký trước khi upload.
5. **Kiểm tra bundle:** xác nhận POM, JAR, sources, Javadoc, chữ ký và checksum nằm đúng layout.
6. **Chạy publish thử:** chọn manual release nếu cần review deployment trước khi phát hành.
7. **Theo dõi trạng thái:** kiểm tra deployment ID, validation errors và trạng thái trên Central Portal.
8. **Kiểm tra artifact sau publish:** tải lại POM/JAR/classifiers/chữ ký và xác minh bằng một môi trường sạch.
9. **Ghi nhận support owner:** lưu plugin version, URL API, người duy trì và quy trình xử lý khi lỗi.

Một lần build thành công chỉ chứng minh task kết thúc. Nó không tự chứng minh deployment đã được Portal nhận, validation đã thành công hoặc artifact đã được publish và đồng bộ ra Maven Central.

## 10. Quyết định theo tình huống

| Bối cảnh | Lựa chọn nên đánh giá | Lý do |
| --- | --- | --- |
| Dự án Gradle mới, muốn thao tác Central Portal trực tiếp | Plugin cộng đồng có hỗ trợ Portal API, hoặc tự tạo bundle và gọi Publisher API | Không phụ thuộc giao thức OSSRH cũ |
| Dự án Java/Kotlin/Android cần cấu hình publication tự động | Vanniktech plugin hoặc JReleaser | Có DSL hỗ trợ các loại project và Central Portal; nhóm phải tự đánh giá plugin |
| Dự án đã dùng Gradle Nexus Publish Plugin | Portal OSSRH Staging API | Có đường chuyển đổi tương thích được Sonatype tài liệu hóa |
| Dự án chỉ dùng Gradle maven-publish | Bundle + Publisher API hoặc OSSRH Staging API với bước manual upload | maven-publish đơn thuần không quản lý lifecycle deployment của Portal |
| Dự án có thể dùng Maven làm bước publish | Central Publishing Maven Plugin | Đây là plugin publish Maven được Sonatype trực tiếp cung cấp |
| Tổ chức muốn kiểm soát chặt toàn bộ release client | Tạo bundle và dùng Portal Publisher API | Chủ động điều khiển upload, status, publish và drop; đổi lại phải tự bảo trì client |

Không có lựa chọn phù hợp cho mọi dự án. Quyết định nên dựa trên mức độ chấp nhận phụ thuộc cộng đồng, yêu cầu tự động hóa, khả năng bảo trì client và ranh giới hỗ trợ mà tổ chức có thể đảm nhận.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tưởng Sonatype có Gradle plugin chính thức nhưng không tìm được plugin | Tài liệu hiện hành chưa công bố Gradle plugin chính thức cho Central Portal | Kiểm tra trang Sonatype Gradle; chọn plugin cộng đồng, bundle/API hoặc compatibility service |
| Plugin Vanniktech publish thất bại nhưng Sonatype từ chối hỗ trợ plugin | Plugin là dự án cộng đồng, không thuộc phạm vi hỗ trợ plugin của Sonatype | Kiểm tra tài liệu/issue của Vanniktech; chỉ chuyển vấn đề API Portal cho Sonatype khi có bằng chứng phù hợp |
| Gradle maven-publish upload thành công nhưng Portal không có deployment | Maven-like API chưa được chuyển thủ công sang Portal hoặc request bị gom theo IP | Thực hiện manual upload endpoint theo hướng dẫn OSSRH Staging API, từ đúng IP |
| CI dùng OSSRH token và nhận HTTP 401 | OSSRH token cũ không dùng được với Central Portal compatibility service | Tạo Portal user token và cập nhật secret |
| Plugin Nexus staging không đóng được repository | Endpoint vẫn trỏ tới OSSRH cũ hoặc cấu hình plugin không phù hợp | Thay endpoint sang OSSRH Staging API và kiểm tra phiên bản plugin |
| Nhiều runner gửi cùng một deployment bị lẫn | Maven-like compatibility service phân biệt request theo IP | Giữ các bước upload và manual upload trên cùng runner/IP; hoặc dùng Portal API trực tiếp |
| Build xanh nhưng artifact chưa xuất hiện trên Central | Deployment mới được upload/validation, chưa publish hoặc chưa đồng bộ | Kiểm tra trạng thái deployment trong Portal và bước publish |
| Không có source/Javadoc hoặc chữ ký trong bundle | Plugin không tự tạo đầy đủ prerequisites hoặc publication cấu hình thiếu | Kiểm tra task tạo archive, Signing Plugin và danh sách tệp staging |
| Plugin nâng version làm thay đổi hành vi release | Thay đổi DSL, API hoặc mặc định của plugin | Đọc changelog, thử trong staging và ghim version sau khi kiểm chứng |
| Không rõ gửi ticket cho ai | Nhầm support boundary giữa plugin và dịch vụ | Plugin cộng đồng liên hệ maintainer; API/service do Sonatype cung cấp liên hệ Central Support |

Khi điều tra, ghi lại Gradle version, plugin ID/version, đường đi API, cấu hình endpoint, trạng thái deployment và thông báo lỗi đã loại bỏ bí mật. Không gửi user token, private key hoặc passphrase trong issue.

## 12. Bài tập thực hành

### Bài tập 1: Plugin nào được Sonatype hỗ trợ?

Một nhóm thấy Vanniktech plugin xuất hiện trong trang tài liệu Gradle của Sonatype và kết luận plugin được Sonatype hỗ trợ chính thức.

**Câu hỏi:** Kết luận đó đúng không?

**Đáp án:** Không. Sonatype liệt kê plugin trong nhóm community alternatives và ghi rõ các plugin đó không được Sonatype hỗ trợ. Plugin do tác giả cộng đồng duy trì; Sonatype hỗ trợ các dịch vụ/API của mình theo phạm vi tài liệu.

### Bài tập 2: Gradle maven-publish có tự publish Portal không?

Một dự án khai báo maven-publish và cấu hình một repository URL. Task publish chạy thành công, nhưng deployment không xuất hiện trong Central Portal.

**Câu hỏi:** Vì sao có thể xảy ra tình huống này?

**Đáp án:** maven-publish là plugin Gradle để gửi tệp theo Maven repository protocol; nó không tự quản lý deployment lifecycle của Portal. Nếu dùng OSSRH Staging API, quy trình Maven-like cần bước manual upload sang Portal theo hướng dẫn, và request có thể được phân biệt theo IP.

### Bài tập 3: Chọn đường đi cho dự án mới

Một nhóm bắt đầu dự án Gradle mới, muốn publish trực tiếp Central Portal và không có nhu cầu giữ plugin OSSRH cũ.

**Câu hỏi:** Nên đánh giá những phương án nào trước?

**Đáp án:** Đánh giá plugin cộng đồng có tích hợp Portal API như Vanniktech/JReleaser, hoặc tự tạo bundle theo Maven Repository Layout rồi gọi Portal Publisher API. So sánh support owner, release notes, Gradle/JDK compatibility, signing, metadata và khả năng theo dõi deployment. Không giả định có Gradle plugin chính thức của Sonatype.

### Bài tập 4: Duy trì plugin Nexus cũ

Một dự án đang dùng Gradle Nexus Publish Plugin và muốn chuyển khỏi OSSRH.

**Câu hỏi:** Sonatype cung cấp cơ chế chuyển đổi nào và cần thay đổi gì?

**Đáp án:** Có thể dùng Portal OSSRH Staging API compatibility service. Thay endpoint OSSRH cũ bằng endpoint ossrh-staging-api.central.sonatype.com theo tài liệu, thay OSSRH token bằng Central Portal user token và kiểm tra quy trình close/upload repository. Cần thử các giới hạn của dịch vụ trước khi release.

### Bài tập 5: Phân biệt đầu mối hỗ trợ

Vanniktech plugin gặp lỗi khi tạo sources JAR; cùng lúc Portal Publisher API trả lỗi HTTP khi upload bundle.

**Câu hỏi:** Hai vấn đề nên được chuyển đến đâu?

**Đáp án:** Lỗi tạo sources JAR thuộc plugin/build logic, cần kiểm tra tài liệu và issue của Vanniktech. Lỗi giao tiếp với Portal Publisher API thuộc dịch vụ/API Sonatype; thu thập request ID, trạng thái và log đã che bí mật để liên hệ Central Support.

### Bài tập 6: Đánh giá rủi ro của Maven-like API

Hai CI runner ở hai IP khác nhau cùng upload artifact qua OSSRH Staging API bằng Gradle maven-publish. Deployment bị tách hoặc không hiển thị như mong đợi.

**Câu hỏi:** Nguyên nhân có thể là gì và cần xử lý ra sao?

**Đáp án:** Maven-like API hiện phân biệt request theo IP, vì giao thức PUT không mô tả rõ ranh giới deployment. Nên giữ upload và manual upload ở cùng IP/runner, tránh chia một deployment qua nhiều runner, hoặc chuyển sang Portal Publisher API trực tiếp để quản lý deployment ID rõ ràng.

## Tài liệu tham khảo chính thức

- [Sonatype: Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) — trạng thái Gradle plugin chính thức và danh sách lựa chọn cộng đồng.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility service, plugin đã thử tương thích, endpoint, xác thực và giới hạn.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin và cấu hình credentials.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload bundle, truy vấn deployment và publish.
- [Sonatype: Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/) — Maven Repository Layout và upload archive.
- [Vanniktech Gradle Maven Publish Plugin](https://github.com/vanniktech/gradle-maven-publish-plugin) — tài liệu của plugin cộng đồng.

Khi chọn công cụ Gradle cho Maven Central, hãy xác định rõ **plugin do ai duy trì, API nào được gọi và ai hỗ trợ khi có lỗi**. Sonatype trực tiếp cung cấp Portal API, upload bundle, Maven publishing plugin và compatibility service OSSRH Staging API; plugin Gradle cộng đồng có thể kết nối các dịch vụ này nhưng vẫn do maintainer riêng chịu trách nhiệm. Phân biệt đúng ranh giới đó giúp nhóm chọn được quy trình phát hành có thể kiểm soát, bảo trì và khắc phục sự cố lâu dài.
