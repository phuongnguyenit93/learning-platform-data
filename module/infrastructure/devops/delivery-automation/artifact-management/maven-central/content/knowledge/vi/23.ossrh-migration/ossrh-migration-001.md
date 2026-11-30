# Nhận diện cấu hình OSSRH cũ và lý do cần chuyển sang Central Portal

## 1. Bối cảnh và trạng thái dịch vụ

OSSRH (OSS Repository Hosting) là dịch vụ xuất bản Maven Central dựa trên Nexus Repository Manager 2 và Staging API. Quy trình cũ thường dùng nexus-staging-maven-plugin, gradle-nexus/publish-plugin, Maven deploy hoặc Gradle maven-publish, kèm OSSRH username/token và các endpoint như oss.sonatype.org hoặc s01.oss.sonatype.org.

Sonatype đã công bố OSSRH kết thúc vòng đời và tắt dịch vụ vào **ngày 30/06/2025**. Các namespace OSSRH đã được chuyển sang Central Publisher Portal. Từ thời điểm đó, endpoint OSSRH cũ không còn là đích publish hoạt động. Publisher cần cập nhật cách xác thực và quy trình upload để gửi release tới Central Publisher Portal. [Thông báo OSSRH Sunset của Sonatype](https://central.sonatype.org/publish/publish-manual/).

Central Publisher Portal là hệ thống quản lý namespace, tiếp nhận deployment, validation và publish release lên Maven Central. Để giảm gián đoạn cho publisher đang dùng plugin cũ, Sonatype vẫn cung cấp **Portal OSSRH Staging API Service**. Đây là lớp tương thích triển khai một phần Nexus Repository Manager 2 Staging API và chuyển deployment sang Portal; nó không phải máy chủ OSSRH cũ được bật lại.

Vì vậy, migration có hai hướng:

- **Chuyển trực tiếp sang Portal Publisher:** dùng Central Publishing Maven Plugin, bundle upload hoặc Portal Publisher API; với Gradle, chọn plugin cộng đồng tương thích Portal hoặc tự tích hợp API.
- **Dùng OSSRH Staging API compatibility service:** giữ plugin cũ trong giai đoạn chuyển tiếp, thay endpoint và token, rồi bổ sung bước đưa staging repository lên Portal.

Hướng tương thích có thể giảm thay đổi ban đầu, nhưng chỉ hỗ trợ một phần API cũ và có các giới hạn về user/IP. Với hệ thống phát hành dài hạn, nên lên kế hoạch chuyển dần sang Portal API hoặc công cụ hỗ trợ Portal trực tiếp.

Sau bài học, người học có thể:

1. Xác định các thành phần OSSRH cũ cần thay đổi.
2. Kiểm tra quyền publisher và namespace trên Central Publisher Portal.
3. Chọn đường migration phù hợp với Maven, Gradle và CI hiện có.
4. Thay OSSRH token bằng Portal user token và cập nhật endpoint.
5. Hiểu cách đưa deployment từ compatibility service lên Portal.
6. Thử nghiệm cutover an toàn và xác minh release sau publish.
7. Xử lý lỗi 401, deployment không hiển thị, staging repository lỗi và vấn đề IP.

## 2. Phân biệt OSSRH cũ, Portal và compatibility service

| Thành phần | Vai trò | Trạng thái/cách sử dụng |
| --- | --- | --- |
| OSSRH server cũ (oss.sonatype.org, s01.oss.sonatype.org) | Nexus Repository Manager 2 Staging API và hosting cũ | Đã EOL và shutdown từ 30/06/2025 |
| Central Publisher Portal | Quản lý namespace, validation, deployment và publish lên Central | Đích publish hiện hành |
| Portal OSSRH Staging API Service | Tương thích một phần Nexus 2 Staging API để plugin cũ có thể chuyển deployment sang Portal | Vẫn được tài liệu Sonatype hướng dẫn như một phương án migration |
| Central Portal User Token | Credential dùng cho Portal và compatibility service | Thay thế OSSRH token cũ |
| Central Publishing Maven Plugin | Plugin Maven chính thức tạo bundle và upload trực tiếp Portal | Hướng trực tiếp cho Maven |
| Plugin Gradle cộng đồng/Portal API | Cách publish Gradle trực tiếp Portal | Sonatype hiện chưa cung cấp Gradle plugin chính thức; kiểm tra mức hỗ trợ của plugin cộng đồng |

Compatibility service chỉ là một phần triển khai Nexus 2 Staging API. Không giả định mọi endpoint, tính năng, staging profile hoặc plugin OSSRH đều hoạt động giống hệt trước đây. Sonatype liệt kê các plugin đã kiểm tra tương thích gồm gradle-nexus/publish-plugin, nexus-staging-maven-plugin, Gradle maven-publish và Maven maven-deploy (hai plugin Maven-like cần gọi manual endpoint). [Danh sách plugin và giới hạn compatibility service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. Lập inventory trước khi thay đổi

Không bắt đầu bằng việc sửa endpoint trong một file build. Trước tiên, lập danh sách tất cả nơi có thể thực hiện publish để không bỏ sót credential hoặc job release.

### 3.1. Inventory cấu hình

Kiểm tra:

- pom.xml, parent POM và profile release.
- settings.xml của developer, runner và CI.
- build.gradle, build.gradle.kts, gradle.properties.
- Cấu hình nexus-staging-maven-plugin, central-publishing-maven-plugin, maven-deploy hoặc plugin Gradle.
- GitHub Actions, GitLab CI, Jenkinsfile và pipeline nội bộ.
- Script gọi curl/API hoặc lệnh đóng/promote staging repository.
- Repository URL, serverId, staging profile ID và snapshot repository URL.
- Maven Wrapper, Gradle Wrapper và version JDK/Maven/Gradle.

Tìm các chuỗi endpoint OSSRH cũ:

```text
https://oss.sonatype.org
https://s01.oss.sonatype.org
https://oss.sonatype.org/service/local/staging/deploy/maven2/
https://s01.oss.sonatype.org/service/local/staging/deploy/maven2/
```

Đồng thời tìm tên secret hoặc biến môi trường như OSSRH_USERNAME, OSSRH_PASSWORD, SONATYPE_USERNAME, SONATYPE_PASSWORD, NEXUS_USERNAME và NEXUS_PASSWORD. Tên biến có thể khác theo dự án; mục tiêu là tìm đúng mọi credential đang được dùng.

### 3.2. Inventory namespace và publisher

Ghi lại:

| Thông tin | Cần xác nhận |
| --- | --- |
| Namespace/groupId | Namespace OSSRH nào được dùng để publish |
| Tài khoản | Tài khoản OSSRH gắn với namespace |
| Publisher list | Ai còn cần quyền publish |
| Artifact/version | Những GAV đã công bố và các release đang phát triển |
| Plugin | Plugin nào đang gọi Nexus 2 Staging API |
| CI egress IP | Runner có IP cố định hay IP thay đổi |
| Release flow | Upload, close, release và cleanup được thực hiện ở bước nào |
| Signing key | Fingerprint, nơi lưu private key và người quản lý |
| Consumer | Các project Maven/Gradle nào cần thử sau migration |

Không ghi token hoặc private key vào inventory. Chỉ ghi tên secret, nơi quản lý, owner và ngày dự kiến rotate.

### 3.3. Phân loại workflow

Nhóm các project theo cách publish:

1. Maven dùng nexus-staging-maven-plugin.
2. Maven dùng maven-deploy hoặc thao tác PUT Maven repository.
3. Gradle dùng gradle-nexus/publish-plugin.
4. Gradle dùng maven-publish.
5. Tool khác gọi Nexus Staging API trực tiếp.
6. Project đã có thể tạo bundle hoặc gọi Portal Publisher API.

Phân loại này quyết định có thể dùng compatibility service trong ngắn hạn hay cần thay đổi build logic nhiều hơn.

## 4. Xác nhận tài khoản và namespace trên Portal

### 4.1. Đăng nhập bằng tài khoản OSSRH hiện có

Sonatype hướng dẫn publisher cũ đăng nhập Central Publisher Portal bằng **cùng username/password account** đã dùng với OSSRH. Sau khi đăng nhập, mở trang Namespaces và kiểm tra namespace/groupId dự án sở hữu.

Một số tài khoản cũ chỉ hỗ trợ username/password của OSSRH. Đăng nhập bằng Google/GitHub social login hoặc một tài khoản Portal mới có thể đưa người dùng vào một account khác, khiến namespace cũ không hiển thị. Hãy kiểm tra đúng account trước khi kết luận namespace bị mất.

Nếu đã dùng đúng tài khoản nhưng vẫn không thấy namespace dự kiến, liên hệ Central Support tại central-support@sonatype.com và cung cấp namespace cùng thông tin tài khoản publisher. Không tự đăng ký namespace trùng để thay thế namespace cũ.

### 4.2. Không đăng ký lại namespace cũ

Namespace gắn với quyền sở hữu groupId và lịch sử component đã publish. Sonatype không cho một namespace hoạt động đồng thời theo cả luồng OSSRH cũ và luồng Portal mới nhằm duy trì tính bất biến của component.

Đối với namespace OSSRH hiện có, kiểm tra trạng thái trong Portal và xử lý quyền truy cập theo hướng dẫn của Sonatype. Nếu namespace thiếu hoặc tài khoản không có quyền, dùng Central Support để khôi phục/quy chiếu quyền. Không thay groupId trong POM chỉ để vượt qua lỗi xác thực.

### 4.3. Kiểm tra quyền và namespace con

Xác nhận:

- Namespace gốc xuất hiện trong tài khoản đúng.
- Publisher còn hoạt động có quyền truy cập.
- Namespace con hoặc groupId bổ sung được quản lý đúng.
- Tài khoản có thể tạo user token.
- POM release đang dùng groupId thuộc namespace đã xác minh.

Nếu một nhóm quản lý nhiều namespace hoặc publisher, ghi rõ account sở hữu, người quản trị và ai chịu trách nhiệm rotate token. Không dùng chung một token cá nhân giữa nhiều pipeline nếu có thể tách theo publisher/CI owner.

## 5. Tạo Portal user token và thay credential

### 5.1. Tạo token mới

Central Publisher Portal yêu cầu user token để publish. Trên Portal:

1. Đăng nhập bằng tài khoản có quyền publish namespace.
2. Mở trang User Tokens tại https://central.sonatype.com/usertoken.
3. Chọn Generate User Token.
4. Đặt tên nhận diện theo project hoặc pipeline và chọn thời hạn phù hợp.
5. Lưu token username/password vào secret manager ngay khi được hiển thị.
6. Kiểm tra quyền truy cập secret chỉ cấp cho job phát hành.

Portal không cho xem lại secret sau khi đóng hộp thoại tạo token. Nếu mất token, cần tạo token mới và cập nhật secret. [Hướng dẫn tạo Portal token](https://central.sonatype.org/publish/generate-portal-token/).

### 5.2. Phân biệt token với Bearer header

Đối với Maven plugin, đặt token username/password trong settings.xml; plugin sẽ lấy credential theo serverId. Không tự Base64 token khi cấu hình Maven server.

Đối với Portal Publisher API hoặc manual endpoint của compatibility service, HTTP request dùng header Authorization: Bearer ..., trong đó giá trị là Base64 của chuỗi tokenUsername:tokenPassword.

Ví dụ tạo giá trị Bearer trong shell:

```bash
printf '%s' "$PORTAL_TOKEN_USERNAME:$PORTAL_TOKEN_PASSWORD" | base64
```

Sau đó truyền giá trị đã tạo vào header Authorization: Bearer. Không in token username/password hoặc header thật ra log CI. Không dùng OSSRH token cũ; compatibility service sẽ trả HTTP 401 nếu request dùng OSSRH token thay vì Portal token.

### 5.3. Cập nhật secret trong CI

Đặt credential trong secret manager của nền tảng CI. Ví dụ tên secret mới:

```text
CENTRAL_PORTAL_TOKEN_USERNAME
CENTRAL_PORTAL_TOKEN_PASSWORD
```

Đây chỉ là tên gợi ý. Cập nhật mọi workflow, settings file tạm và secret reference. Sau khi cutover thành công, loại bỏ OSSRH credential khỏi pipeline và thu hồi/rotate credential cũ theo quy trình nội bộ.

## 6. Chọn đường migration

| Tình trạng hiện tại | Đường phù hợp | Thay đổi chính |
| --- | --- | --- |
| Maven dùng nexus-staging-maven-plugin | Compatibility service trước, hoặc chuyển thẳng Central Publishing Maven Plugin | Thay token và endpoint; hoặc thay plugin |
| Gradle dùng gradle-nexus/publish-plugin | Compatibility service | Thay nexusUrl, token và snapshot URL; giữ flow close staging |
| Gradle dùng maven-publish | Compatibility service với manual endpoint, hoặc plugin cộng đồng/Portal API | Thay URL, token và thêm bước transfer deployment |
| Maven dùng maven-deploy | Compatibility service với manual endpoint, hoặc Maven plugin Portal | Thay URL/token; bổ sung bước đưa repository lên Portal |
| Tool tự gọi Nexus 2 API | Compatibility service nếu endpoint cần dùng được hỗ trợ; nếu không, chuyển Portal API | Đánh giá từng endpoint và thay client |
| Cần kiểm soát hoàn toàn bundle/status | Portal Publisher API hoặc bundle upload | Tạo bundle, upload, lưu deployment ID và theo dõi trạng thái |

Compatibility service giúp giữ lại một phần cách gọi cũ, nhưng Sonatype khuyến khích plugin dần chuyển sang Portal API. Sonatype hiện chưa có Gradle plugin chính thức cho Portal; tài liệu Gradle liệt kê các plugin cộng đồng và khuyến nghị người dùng plugin OSSRH cũ có thể dùng compatibility service. [Tài liệu Gradle publishing hiện hành](https://central.sonatype.org/publish/publish-portal-gradle/).

## 7. Phương án A — chuyển Maven sang Central Publishing Maven Plugin

Đây là hướng trực tiếp cho project Maven. Plugin tạo bundle, sinh checksum và upload lên Portal để validation.

### 7.1. Thay plugin OSSRH

Ví dụ cấu hình plugin theo tài liệu Sonatype hiện hành:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>${project.artifactId}-${project.version}</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Phiên bản 0.12.0 là phiên bản được tài liệu Sonatype liệt kê tại thời điểm soạn bài. Khi migration thực tế, kiểm tra release note và known issues mới nhất trước khi pin version. Tài liệu hiện cũng ghi nhận known issue với Maven 4.x; không giả định plugin hoạt động với Maven 4 cho tới khi Sonatype xác nhận đã khắc phục.

Plugin không tự tạo mọi điều kiện cần thiết của bundle. Project vẫn phải chuẩn bị Sources JAR, Javadoc JAR, GPG signatures và POM metadata theo publishing requirements. Plugin mặc định tạo checksum MD5, SHA-1, SHA-256 và SHA-512 cho các file trong bundle.

### 7.2. Thay credentials trong settings.xml

Khai báo server ID trùng với publishingServerId:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Các giá trị trên là placeholder. Trong CI, sinh settings.xml tạm từ secret environment hoặc secret manager; không commit token vào repository.

### 7.3. Build và upload

Chạy:

```bash
./mvnw -B clean deploy
```

Plugin sẽ tạo bundle và upload lên Portal. Mặc định plugin chờ deployment đạt trạng thái VALIDATED; publish vẫn cần thao tác trên Portal nếu autoPublish chưa bật.

Trong giai đoạn pilot, giữ chế độ manual publish để reviewer kiểm tra deployment. Chỉ bật autoPublish khi policy release, approval và hậu kiểm đã được thiết lập. Nếu cần CI chờ đến khi artifact thực sự được publish, dùng autoPublish=true cùng waitUntil=published.

Ví dụ:

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
```

Không bật tự động publish chỉ để làm pipeline xanh nhanh hơn. Trước hết phải xác nhận version, GAV, POM, signature và bundle đúng.

## 8. Phương án B — giữ plugin Nexus staging qua compatibility service

Nếu dự án đang dùng plugin đã kiểm tra tương thích với OSSRH Staging API, có thể giữ cấu trúc release hiện tại trong giai đoạn chuyển tiếp.

### 8.1. Thay endpoint

Thay OSSRH server URL cũ:

```text
https://s01.oss.sonatype.org
https://oss.sonatype.org
```

bằng compatibility endpoint:

```text
https://ossrh-staging-api.central.sonatype.com
```

Với plugin Nexus 2 Staging API, ví dụ cấu hình gradle-nexus/publish-plugin:

```kotlin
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
```

Sau khi thay endpoint và Portal token, các lệnh publish/close repository cũ có thể tiếp tục hoạt động theo phần API tương thích. Repository được chuyển sang Central Publisher Portal khi staging repository được close.

### 8.2. Thay token và server ID

Nếu plugin dùng serverId để đọc credential từ Maven settings, giữ ID đó nếu plugin vẫn yêu cầu, nhưng thay username/password bằng Portal user token. Nếu plugin dùng Gradle properties hoặc CI variables, thay nguồn credential tương ứng.

Không giữ cả OSSRH token lẫn Portal token dưới cùng tên biến mà không phân biệt. Đặt tên rõ để tránh pipeline mới vô tình dùng credential cũ.

### 8.3. Kiểm tra hành vi close/release

Trong flow cũ, thao tác close staging repository có thể được hiểu như bước chuẩn bị release. Qua compatibility service, close sẽ đưa repository lên Central Publisher Portal; trạng thái publish cuối cùng được quản lý tại Portal.

Sau khi close:

1. Mở Central Publisher Portal Deployments.
2. Xác định deployment tương ứng.
3. Kiểm tra namespace, GAV và tên deployment.
4. Chờ validation.
5. Publish hoặc drop deployment theo kết quả và approval.

Không giả định lệnh release cũ đồng nghĩa artifact đã xuất hiện công khai trên Maven Central. Kiểm tra trạng thái Portal tới PUBLISHED và xác minh URL artifact.

## 9. Phương án C — Maven-like API và manual endpoint

Một số plugin chỉ gửi các lệnh PUT tới đường dẫn Maven repository như Maven maven-deploy hoặc Gradle maven-publish. Các request này không báo rõ lúc nào một deployment bắt đầu và kết thúc. Compatibility service phân nhóm staging repository theo IP client; vì vậy phải thêm bước transfer thủ công.

### 9.1. Thay URL repository

Ví dụ Gradle maven-publish:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("portalTokenUsername").orNull
                password = providers.gradleProperty("portalTokenPassword").orNull
            }
        }
    }
}
```

Đây là repository URL để upload file theo Maven layout. Nó chưa tự đưa deployment vào Portal.

### 9.2. Đưa default repository lên Portal

Sau khi upload hoàn tất, CI gọi:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <base64-token-username:token-password>
```

namespace là namespace hiển thị trong trang Namespaces của tài khoản đã tạo Portal token. Request này cần được gọi từ cùng IP đã upload các artifact. Đặt ngay sau lệnh publish trong cùng job/runner để tránh khác egress IP.

Endpoint hỗ trợ publishing_type:

- user_managed (mặc định): chuyển deployment vào Portal để người dùng kiểm tra và publish/drop trên UI.
- automatic: chuyển deployment và yêu cầu Portal tự publish nếu validation thành công.
- portal_api: chỉ chuyển deployment lên Portal; workflow tiếp tục dùng Publisher API để đọc trạng thái.

Trong lần migration đầu, ưu tiên user_managed hoặc portal_api để giữ quyền kiểm tra trước khi publish.

### 9.3. Tìm repository nếu không gọi defaultRepository ngay trong job

Nếu CI không gọi được default endpoint sau upload, tìm staging repository:

```http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <base64-token-username:token-password>
```

Response chứa repository key và có thể có portal_deployment_id. Dùng repository key để gọi:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/<repository-key>
Authorization: Bearer <base64-token-username:token-password>
```

Nếu repository bị lỗi và không định upload, cleanup bằng:

```http
DELETE https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/<repository-key>
Authorization: Bearer <base64-token-username:token-password>
```

Chỉ drop repository sau khi xác định đúng repository key và chắc chắn không cần chuyển nội dung lên Portal. Drop staging repository ở compatibility service không tự drop deployment đã chuyển sang Central Publisher Portal; đây là hai dịch vụ khác nhau.

### 9.4. Giới hạn IP và user

Compatibility service hiện có các giới hạn cần tính vào thiết kế CI:

- Staging repository là per-user; không hỗ trợ nhiều tài khoản cùng upload vào một staging repository.
- Với Maven-like API, staging repository được phân biệt theo IP.
- Deployment chỉ xuất hiện trong Portal sau khi staging repository được close hoặc được upload thủ công bằng manual endpoint.
- Sau khi chuyển lên Portal, deployment không thể chỉnh sửa; cần drop và tạo deployment mới nếu bundle sai.

Vì vậy, dùng một publisher account và một runner/egress IP ổn định cho một lần upload. Không chia các module của cùng release qua nhiều runner có IP khác nhau nếu plugin đang dựa trên Maven-like API.

## 10. Phương án D — chuyển thẳng sang Portal Publisher API

Nếu cần kiểm soát rõ ràng deployment lifecycle hoặc plugin hiện tại không tương thích, có thể build bundle rồi gọi Portal Publisher API.

Luồng tổng quát:

1. Build POM, JAR, Sources, Javadoc, signatures và checksums.
2. Đóng các file theo Maven repository layout thành central-bundle.zip.
3. Upload bundle qua POST /api/v1/publisher/upload.
4. Lưu deployment ID ngay khi nhận HTTP 201.
5. Gọi POST /api/v1/publisher/status?id=<deployment-id> để theo dõi.
6. Khi VALIDATED, publish bằng API hoặc Portal UI theo publishing type.
7. Chờ PUBLISHED và kiểm tra artifact công khai.

Ví dụ upload:

```bash
curl --fail --show-error \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0"
```

Ví dụ status:

```bash
curl --fail --show-error \
  --request POST \
  --header "Authorization: Bearer $PORTAL_BEARER" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Kết quả status có các trạng thái PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED và FAILED. Nếu upload timeout sau khi gửi body nhưng trước khi nhận ID, tìm deployment trong Portal trước khi retry; không gửi lại bundle một cách mù quáng.

## 11. Kế hoạch thử nghiệm migration

### 11.1. Chọn project pilot

Chọn một thư viện có:

- Namespace và publisher access đã xác nhận.
- Ít module và dependency bắc cầu.
- Build có thể chạy độc lập trong CI.
- Consumer test có sẵn.
- Một version test/release candidate chưa được publish.

Tránh chọn ngay project lớn nhất hoặc release production quan trọng nhất làm lần thử đầu.

### 11.2. Kiểm tra trước upload

Trước khi gọi Portal:

- Xác nhận GAV và namespace.
- Kiểm tra POM, license, SCM, developer metadata.
- Tạo JAR, Sources JAR và Javadoc JAR.
- Kiểm tra chữ ký và fingerprint.
- Kiểm tra checksum.
- Đảm bảo không có SNAPSHOT dependency ngoài chính sách.
- Lưu bundle và checksum để đối chiếu.
- Ghi commit SHA, CI run ID và tên deployment.

### 11.3. Thử ở chế độ manual

Với Maven plugin, để autoPublish mặc định false. Với compatibility service, dùng user_managed hoặc portal_api. Với API, upload rồi chờ VALIDATED.

Kiểm tra:

1. Deployment xuất hiện trong Central Publisher Portal.
2. Namespace và GAV đúng.
3. Validation không có lỗi.
4. Bundle chứa đúng artifact và metadata.
5. Consumer test có thể resolve từ manual testing endpoint nếu cần thử candidate trước publish.

Không dùng autoPublish trong lần thử đầu nếu chưa có approval gate. Không chọn version đã publish trước đó để thử lại với nội dung khác.

### 11.4. Publish có kiểm soát và hậu kiểm

Sau khi reviewer duyệt:

1. Publish deployment đã VALIDATED.
2. Theo dõi đến PUBLISHED.
3. Kiểm tra POM/JAR/Sources/Javadoc trên Maven Central.
4. Xác minh checksum/chữ ký.
5. Chạy consumer Maven/Gradle trong môi trường sạch.
6. Lưu deployment ID, checksum, fingerprint và release record.

Nếu validation FAILED, đọc lỗi và sửa build. Giữ deployment FAILED nếu cần Central Support điều tra; không drop trước khi lưu bằng chứng.

## 12. Cutover production

Sau pilot thành công, chuyển từng project hoặc nhóm project theo một lịch có kiểm soát.

### 12.1. Trước cutover

- [ ] Tất cả endpoint OSSRH cũ đã được inventory.
- [ ] Namespace và publisher access trên Portal đã xác nhận.
- [ ] Portal user token đã được tạo và lưu an toàn.
- [ ] Build plugin/compatibility path đã được thử trên pilot.
- [ ] Manual endpoint đã được thêm nếu dùng Maven-like API.
- [ ] Runner/IP cố định nếu compatibility service yêu cầu.
- [ ] Release version và artifact candidate đã được kiểm tra.
- [ ] Có người chịu trách nhiệm theo dõi Portal deployment.
- [ ] Có kế hoạch dừng phát hành nếu upload hoặc validation gặp lỗi.

### 12.2. Trong cutover

1. Tạm dừng các release job song song cho cùng namespace/GAV.
2. Cập nhật endpoint và credential trong một thay đổi đã review.
3. Chạy preflight xác nhận server ID, token secret reference và version.
4. Chạy release job cho candidate được chọn.
5. Xác nhận deployment xuất hiện trong Portal.
6. Theo dõi validation và chỉ publish sau approval.
7. Kiểm tra artifact công khai và consumer resolution.
8. Ghi lại kết quả, thời gian và deployment ID.

### 12.3. Rollback có kiểm soát

OSSRH đã shutdown nên không có phương án rollback về OSSRH server cũ. Nếu migration lỗi:

- Dừng job publish và giữ release ở trạng thái chưa công bố.
- Quay lại cấu hình Portal đã biết hoạt động tốt hoặc chuyển tạm sang upload bundle/API.
- Không gửi cùng GAV bằng nhiều đường khác nhau khi chưa rõ deployment trước đã được tạo hay chưa.
- Nếu deployment đã được tạo, truy vấn status và xử lý chính deployment đó.
- Nếu deployment đã PUBLISHED, không cố ghi đè; sửa bằng version mới theo chính sách versioning.

Rollback ở đây là quay về một đường publish Portal đã kiểm chứng hoặc tạm dừng phát hành, không phải quay lại endpoint OSSRH.

## 13. Những lỗi thường gặp sau migration

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| HTTP 401 | Vẫn dùng OSSRH token hoặc token Portal sai | Tạo Portal user token và thay secret |
| Namespace không xuất hiện | Đăng nhập sai account, dùng social login khác hoặc thiếu publisher access | Dùng username/password OSSRH cũ; nếu vẫn thiếu, liên hệ Central Support |
| HTTP 403 khi upload | Account không có quyền namespace hoặc endpoint/config sai | Kiểm tra namespace và quyền publisher |
| Build thành công nhưng không có deployment trong Portal | Maven-like API chưa gọi manual upload endpoint | Gọi POST /manual/upload/defaultRepository/<namespace> hoặc search repository key rồi upload |
| Deployment bị chia thành nhiều phần | Runner dùng nhiều egress IP khi upload qua Maven-like API | Dùng một IP ổn định cho toàn bộ lần publish |
| Staging repository bị kẹt | Repository cũ ở compatibility service chưa được xử lý | Tìm repository theo namespace/IP; chỉ drop đúng repository lỗi |
| Drop Portal deployment nhưng staging vẫn còn | Hai dịch vụ có lifecycle riêng | Cleanup staging repository và Portal deployment độc lập |
| Plugin cũ gọi endpoint không hỗ trợ | Compatibility service chỉ tái triển khai một phần Nexus 2 API | Đổi plugin hoặc tích hợp Portal Publisher API |
| Validation lỗi sau khi transfer | Bundle thiếu POM, signature, checksum hoặc metadata | Sửa build và tạo deployment mới |
| Upload timeout không có deployment ID | Response bị mất sau khi Portal nhận bundle | Tìm deployment trong Portal trước khi retry |
| Maven plugin không chạy với Maven 4 | Known issue của phiên bản plugin hiện được tài liệu liệt kê | Dùng Maven version tương thích đã xác minh hoặc chờ bản plugin sửa lỗi |

Khi báo lỗi cho Sonatype, gửi tên plugin, cấu hình pom.xml/build.gradle, thông báo lỗi và log đã loại bỏ credential. Không gửi Portal token, OSSRH token, private key hoặc passphrase.

## 14. Sau cutover: dọn dẹp và vận hành

Sau khi project đã publish ổn định qua Portal:

- Xóa endpoint OSSRH cũ khỏi build script và CI variables.
- Loại bỏ OSSRH token khỏi secret store hoặc đánh dấu đã retired.
- Giữ Portal token theo rotation/expiration policy.
- Cập nhật tài liệu release, runbook và onboarding cho maintainer.
- Ghi nhận plugin version, Maven/Gradle version và compatibility path đang dùng.
- Xem xét chuyển từ compatibility service sang Portal API/plugin cộng đồng được đánh giá.
- Kiểm tra quyền publisher định kỳ và loại bỏ tài khoản không còn cần thiết.
- Lưu deployment ID, GAV, checksum, signing fingerprint và release provenance.
- Giữ consumer repository config trỏ tới Maven Central; consumer thông thường không cần thay đổi chỉ vì publisher đổi hệ thống upload.

Compatibility service là cầu nối migration. Theo thời gian, hãy giảm phụ thuộc vào các giả định Nexus 2 như staging profile, IP-based grouping và lệnh close/release cũ.

## 15. Sơ đồ migration

```mermaid
flowchart TD
    A["Inventory OSSRH endpoint, plugin, token, namespace"] --> B["Xác nhận namespace và publisher trên Portal"]
    B --> C["Tạo Portal user token"]
    C --> D{"Chọn đường migration"}
    D --> E["Portal Maven plugin / API / bundle"]
    D --> F["OSSRH Staging API compatibility"]
    E --> G["Pilot: upload và validation"]
    F --> H["Thay endpoint + token + manual transfer nếu cần"]
    H --> G
    G --> I{"Deployment VALIDATED?"}
    I -- "No" --> J["Sửa cấu hình/bundle và thử lại"]
    J --> G
    I -- "Yes" --> K["Approval và publish"]
    K --> L["Hậu kiểm Maven Central"]
    L --> M["Cutover và retire OSSRH secrets"]
```

## 16. Checklist migration tổng thể

### Tài khoản và namespace

- [ ] Đăng nhập Portal bằng đúng account OSSRH.
- [ ] Namespace cũ xuất hiện và publisher access hợp lệ.
- [ ] Không đăng ký namespace trùng.
- [ ] Portal user token đã được tạo, lưu và cấp đúng quyền.
- [ ] Central Support đã được liên hệ nếu namespace/user bị thiếu.

### Build và CI

- [ ] Đã inventory Maven/Gradle plugins và endpoint cũ.
- [ ] Đã chọn đường Portal trực tiếp hoặc compatibility service.
- [ ] Đã thay token OSSRH bằng Portal token.
- [ ] Đã thay URL OSSRH cũ.
- [ ] Nếu dùng Maven-like API, đã thêm manual upload endpoint.
- [ ] Nếu dùng compatibility service, đã kiểm soát IP và publisher account.
- [ ] Signing, checksum, Sources/Javadoc và POM metadata vẫn được tạo đúng.
- [ ] Release job chỉ nhận credential trong môi trường được bảo vệ.

### Pilot và cutover

- [ ] Đã chạy pilot với candidate chưa publish.
- [ ] Deployment hiển thị trong Portal.
- [ ] Validation đạt và reviewer đã kiểm tra.
- [ ] Đã publish đúng deployment.
- [ ] Artifact truy cập được từ Maven Central.
- [ ] Consumer Maven/Gradle resolve và test thành công.
- [ ] Release record có deployment ID, GAV, checksum và fingerprint.
- [ ] Endpoint/secret OSSRH cũ đã được retire.

## 17. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — inventory project OSSRH

Một project Maven dùng nexus-staging-maven-plugin, còn project Gradle dùng maven-publish. Lập inventory endpoint, server ID, token, namespace, CI runner/IP và các bước close/release. Phân loại đường migration cho từng project.

### Bài 2 — chuyển plugin Nexus staging

Thay endpoint OSSRH cũ bằng https://ossrh-staging-api.central.sonatype.com/service/local/, thay credential bằng Portal token, chạy upload/close và xác nhận deployment xuất hiện trong Portal. Giải thích tại sao thao tác close không tự chứng minh release đã PUBLISHED.

### Bài 3 — bổ sung manual endpoint

Với Gradle maven-publish, cấu hình repository compatibility service và thêm POST /manual/upload/defaultRepository/<namespace> sau khi upload. Mô tả cách dùng search endpoint nếu CI không thể gọi default endpoint trong cùng job.

### Bài 4 — xử lý IP và repository bị kẹt

Một pipeline upload các module từ hai runner có IP khác nhau và không thấy một deployment duy nhất. Giải thích cách compatibility service phân nhóm staging repository, cách tìm repository bằng ip=any và cách chuyển đúng repository key lên Portal.

### Bài 5 — migration trực tiếp bằng Maven plugin

Thay plugin OSSRH bằng central-publishing-maven-plugin, cấu hình Portal token trong settings.xml, tạo Sources/Javadoc/signatures và chạy mvn deploy. Kiểm tra trạng thái VALIDATED, publish có approval và xác minh artifact công khai.

### Câu hỏi tự đánh giá

1. OSSRH kết thúc hoạt động vào ngày nào?
2. Central Publisher Portal khác OSSRH Staging API compatibility service ở điểm nào?
3. Vì sao Portal token không thể thay bằng OSSRH token cũ?
4. Vì sao cần kiểm tra đúng account trước khi kết luận namespace bị mất?
5. Plugin nào phù hợp để publish Maven trực tiếp Portal?
6. Vì sao Gradle maven-publish cần manual endpoint khi dùng compatibility service?
7. Tại sao Maven-like staging repository được phân nhóm theo IP?
8. portal_deployment_id có thể dùng để làm gì sau khi upload?
9. Drop staging repository và drop Portal deployment khác nhau như thế nào?
10. Vì sao rollback không thể quay về OSSRH endpoint cũ?
11. Những kiểm tra nào cần hoàn tất trước khi bật autoPublish?
12. Consumer đang dùng Maven Central có phải đổi repository URL sau migration không?

Migration hoàn tất khi publisher đã xác nhận namespace và quyền truy cập, pipeline dùng Portal token/endpoint hợp lệ, deployment xuất hiện và qua validation, release được publish và consumer tải được artifact đúng. Compatibility service có thể giúp giảm thay đổi trước mắt; kế hoạch dài hạn nên hướng tới quy trình Portal trực tiếp, có deployment ID, validation và provenance rõ ràng.

## 18. Tài liệu tham khảo chính thức

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/): ngày OSSRH kết thúc hoạt động, namespace đã chuyển và các lựa chọn publish qua Portal.
- [Sonatype — Publishing By Using the Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): endpoint compatibility, plugin đã kiểm tra, manual endpoints, IP/user limitations.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, credentials, bundle và validation.
- [Sonatype — Publishing By Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle, plugin cộng đồng và compatibility API.
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token và lưu credential.
- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/): namespace OSSRH hiện có, publisher account và xác minh namespace.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, deployment status, publish/drop và manual testing.
- [Sonatype — What Happened To issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): Central Support và thay đổi quy trình hỗ trợ.

Các plugin và endpoint có thể thay đổi. Khi triển khai migration thực tế, kiểm tra tài liệu Sonatype mới nhất, plugin release notes và known issues theo đúng phiên bản Maven/Gradle đang dùng.
