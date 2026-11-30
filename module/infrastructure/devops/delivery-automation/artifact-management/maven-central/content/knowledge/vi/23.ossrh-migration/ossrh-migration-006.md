# Rà soát plugin, địa chỉ dịch vụ và các bước close hoặc release kiểu cũ

Nhiều dự án Maven/Gradle vẫn giữ cấu hình phát hành được viết cho OSSRH: plugin Nexus Staging, repository URL trỏ tới oss.sonatype.org hoặc s01.oss.sonatype.org, user token cũ và các bước close/release staging repository. Những cấu hình này không còn gửi artifact tới dịch vụ phát hành cũ. OSSRH đã kết thúc hoạt động ngày 30/06/2025; các namespace OSSRH đã được chuyển sang Central Publisher Portal.

Khi di chuyển, cần xác định plugin đang dùng loại API nào. Plugin gọi Nexus Repository Manager 2 Staging API có thể dùng OSSRH Staging API compatibility service. Plugin chỉ gửi PUT theo Maven repository layout cần thêm thao tác manual để chuyển các tệp đã upload thành deployment trên Portal. Một lựa chọn khác là chuyển thẳng sang Central Publishing Maven Plugin, Portal Publisher API hoặc bundle upload.

Điểm quan trọng nhất là **close trong workflow Nexus cũ không còn đồng nghĩa với artifact đã được publish trên Maven Central**. Trong compatibility service, thao tác close có thể chuyển repository sang Central Publisher Portal; deployment sau đó vẫn phải validation và được publish theo publishing type đã chọn.

## 1. OSSRH đã dừng hoạt động

Sonatype thông báo OSSRH kết thúc vòng đời vào ngày 30/06/2025. Dịch vụ Nexus Repository Manager 2 staging cũ đã bị shutdown và các namespace OSSRH được chuyển sang Central Publisher Portal.

Hệ quả đối với pipeline:

- Không tiếp tục upload release tới oss.sonatype.org hoặc s01.oss.sonatype.org.
- Không dùng OSSRH user token cũ để xác thực dịch vụ Portal.
- Không giả định thao tác close/release của Nexus Staging tương đương trạng thái PUBLISHED của Portal.
- Không dựa vào bài hướng dẫn cũ nếu hướng dẫn vẫn cấu hình endpoint OSSRH.
- Cần kiểm tra namespace, user token, plugin và đường đi xuất bản trên Central Portal.

Tài khoản đăng nhập Central Portal có thể dùng cùng thông tin tài khoản đã sử dụng với OSSRH. Tuy nhiên, publishing credentials phải là Central Portal user token được tạo trong Portal. Nếu namespace không hiển thị sau khi đăng nhập, kiểm tra quyền và liên hệ Central Support.

## 2. Kiểm kê cấu hình OSSRH trước khi thay đổi

Trước khi sửa pipeline, tìm tất cả nơi có thể chứa cấu hình cũ:

| Vị trí | Nội dung cần rà soát |
| --- | --- |
| pom.xml | nexus-staging-maven-plugin, distributionManagement, repository URL, serverId, profile release |
| build.gradle/build.gradle.kts | gradle-nexus/publish-plugin, maven-publish, nexusUrl, snapshotRepositoryUrl |
| settings.xml | server ID, username/password OSSRH, mirror và profile |
| gradle.properties | nexus username/password, signing properties, repository URL |
| Maven/Gradle Wrapper | Phiên bản runtime và plugin tương thích |
| CI workflow | Task close/release, shell curl, endpoint, environment variables và approval gate |
| CI secrets | OSSRH token, Portal token mới, GPG key/passphrase |
| Release script | Request tới staging, close, promote, release hoặc drop repository |
| Tài liệu nội bộ | Hướng dẫn release, runbook, dashboard và quy trình xử lý lỗi |

Lập bảng cho mỗi pipeline: plugin ID/version, loại API, endpoint hiện tại, server ID, loại token, thao tác sau upload và người chịu trách nhiệm. Đừng chỉ tìm chuỗi oss.sonatype.org trong POM; URL có thể được đặt trong property, secret hoặc script CI.

### Nhận diện loại plugin qua cách nó giao tiếp

| Loại tích hợp | Dấu hiệu | Cách chuyển đổi thường gặp |
| --- | --- | --- |
| Nexus Repository Manager 2 Staging API | Có thao tác open/close/release/drop staging repository | Thay endpoint sang OSSRH Staging API compatibility service và dùng Portal token |
| Maven-like API | Gửi các request PUT tới đường dẫn group/artifact/version, không có tín hiệu kết thúc deployment | Thay repository URL, sau upload gọi manual upload endpoint hoặc tìm repository key rồi chuyển |
| Central Publisher Portal trực tiếp | Dùng Central Publishing Maven Plugin, Publisher API hoặc bundle upload | Cập nhật cấu hình/token theo tài liệu Portal; bỏ thao tác Nexus cũ |
| Plugin cộng đồng tích hợp Portal | Plugin có DSL riêng để tạo deployment Portal | Kiểm tra tài liệu và support owner của chính plugin |

Sonatype đã kiểm tra compatibility service với gradle-nexus/publish-plugin, nexus-staging-maven-plugin, Gradle maven-publish và Maven maven-deploy. Hai plugin Maven/Gradle built-in thuộc nhóm Maven-like và cần manual endpoint để deployment hiển thị trên Portal. Danh sách tested compatibility không có nghĩa Sonatype là maintainer của plugin bên thứ ba.

## 3. Bảng ánh xạ endpoint cũ sang endpoint mới

| Cấu hình cũ | Thay thế/đích mới | Ghi chú |
| --- | --- | --- |
| https://oss.sonatype.org | Không còn dùng để publish | OSSRH đã shutdown |
| https://s01.oss.sonatype.org | Không còn dùng để publish | OSSRH đã shutdown |
| Nexus Staging API cũ | https://ossrh-staging-api.central.sonatype.com/service/local/ | Dành cho plugin dùng Nexus Repository Manager 2 Staging API |
| Maven-like deploy endpoint cũ | https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/ | Sau PUT phải chuyển repository thủ công theo hướng dẫn |
| OSSRH snapshots endpoint | https://central.sonatype.com/repository/maven-snapshots/ | Endpoint SNAPSHOT riêng; namespace cần bật SNAPSHOT |
| Release publish trực tiếp | Central Publisher Portal Maven Plugin, Publisher API hoặc bundle upload | Đây là workflow Portal, không phải Nexus staging cũ |

Địa chỉ dùng để tiêu thụ artifact release từ Maven Central vẫn là repository consumer thông thường, ví dụ https://repo.maven.apache.org/maven2/. Không thay repository download của ứng dụng thành endpoint publishing compatibility service.

### Phân biệt hai endpoint compatibility

Với plugin dùng Nexus Staging API, cấu hình base URL thường kết thúc ở service/local/:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/
~~~

Với plugin Maven-like, repository URL có thêm đường dẫn deploy/maven2:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Không tráo hai URL này. Kiểm tra tài liệu plugin đang dùng để xác nhận plugin gọi Nexus staging API hay chỉ PUT artifact theo Maven layout.

## 4. Thay OSSRH token bằng Central Portal user token

Compatibility service là một dịch vụ của Central Publisher Portal. Nó yêu cầu Central Portal user token, không chấp nhận OSSRH token cũ. Nếu dùng token OSSRH đã di chuyển, request có thể trả HTTP 401.

Quy trình:

1. Đăng nhập Central Portal.
2. Mở trang Account và tạo user token.
3. Lưu token username/password trong secret manager của CI.
4. Cập nhật secret mapping của pipeline.
5. Đảm bảo plugin/server ID tham chiếu đúng secret mới.
6. Thu hồi hoặc xóa secret OSSRH cũ sau khi không còn workflow nào sử dụng.

Với Maven, credentials thường nằm trong settings.xml:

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

Với Gradle, nạp token qua Gradle user properties hoặc secret store:

~~~properties
centralUsername=PORTAL_TOKEN_USERNAME
centralPassword=PORTAL_TOKEN_PASSWORD
~~~

Các giá trị trên là placeholder. Không commit token thật, không dùng mật khẩu đăng nhập Portal và không in credentials trong log. Authorization cho manual API dùng Bearer token được tạo bằng Base64 của chuỗi token username, dấu hai chấm và token password:

~~~bash
printf '%s' "$CENTRAL_TOKEN_USERNAME:$CENTRAL_TOKEN_PASSWORD" | base64
~~~

Header có dạng:

~~~text
Authorization: Bearer <base64-token>
~~~

## 5. Chuyển plugin dùng Nexus Repository Manager 2 Staging API

Nếu plugin đang thực hiện thao tác kiểu Nexus staging như create/open, close, release và drop, compatibility service là đường chuyển đổi ít thay đổi nhất. Sonatype đã kiểm tra compatibility với:

- nexus-staging-maven-plugin.
- gradle-nexus/publish-plugin.

Đây là một partial reimplementation của một phần Nexus Repository Manager 2 Staging API, không phải một Nexus server đầy đủ. Mục tiêu là cho plugin cũ tiếp tục giao tiếp trong khi artifact được chuyển sang Portal.

### Ví dụ Gradle Nexus Publish Plugin

Cấu hình repository Sonatype:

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

Credentials cần dùng Portal user token theo cách plugin đang ghim yêu cầu. Không chỉ thay nexusUrl mà giữ nguyên OSSRH token cũ.

Sau khi upload, repository được chuyển sang Central Publisher Portal khi repository được close. Từ thời điểm đó, kiểm tra deployment trong Portal và xử lý validation/publish theo publishing type. Không cho rằng plugin báo close thành công nghĩa là artifact đã ở trạng thái PUBLISHED.

### Ví dụ Maven Nexus Staging Plugin

Với nexus-staging-maven-plugin, rà soát cấu hình plugin đang có và thay endpoint Nexus cũ bằng compatibility service theo hướng dẫn của đúng phiên bản plugin. Ví dụ cấu hình endpoint ở mức minh họa:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>central</serverId>
        <nexusUrl>https://ossrh-staging-api.central.sonatype.com/</nexusUrl>
    </configuration>
</plugin>
~~~

Thay YOUR_VERIFIED_PLUGIN_VERSION bằng version cụ thể đã kiểm tra. Tên cấu hình, URL base và hành vi close/release cần được đối chiếu với tài liệu phiên bản plugin đang dùng; không sao chép cấu hình cho plugin khác loại API. Server ID central phải trùng với ID trong settings.xml.

## 6. Hiểu đúng thao tác close trong compatibility service

Trong OSSRH cũ, một staging repository được tạo, nhận artifact, sau đó được close để chạy kiểm tra và release/promote để đưa nội dung lên Maven Central.

Trong compatibility service:

1. Plugin gửi artifact tới service tương thích.
2. Các tệp được tập hợp vào staging repository theo quy tắc của dịch vụ.
3. Khi repository được close, nội dung được chuyển thành deployment trên Central Publisher Portal.
4. Portal thực hiện validation.
5. Deployment được publish tự động hoặc chờ người dùng xác nhận tùy publishing type.

Do đó:

| Thao tác kiểu cũ | Ý nghĩa trong đường tương thích | Việc cần kiểm tra tiếp |
| --- | --- | --- |
| Deploy/upload | Đưa artifact vào staging repository của compatibility service | Xác nhận đủ tệp và đúng GAV |
| Close | Chuyển repository đã tập hợp lên Central Publisher Portal | Tìm deployment trong Portal, kiểm tra validation |
| Release/promote | Không nên xem là bằng chứng publish cuối cùng | Kiểm tra publishing type và deploymentState trên Portal |
| Drop staging repository | Dọn repository chưa chuyển sang Portal | Chỉ tác động repository ở compatibility service |

Sonatype nêu rõ API tương thích không có khái niệm close/release giống Nexus đầy đủ; nó cung cấp các endpoint thủ công để hoàn tất việc chuyển. Với plugin sử dụng Nexus Repository Manager 2 API, close là sự kiện khiến repository được upload lên Portal. Việc publish cuối cùng vẫn tuân theo quy trình Portal.

### Ba publishing type sau khi chuyển lên Portal

Manual upload endpoint hỗ trợ tham số publishing_type:

| Giá trị | Hành vi |
| --- | --- |
| user_managed | Mặc định; tạo deployment trên Portal để người dùng review, publish hoặc drop qua giao diện |
| automatic | Chuyển deployment lên Portal và yêu cầu tự động publish nếu validation thành công |
| portal_api | Chỉ upload deployment lên Portal; CI tiếp tục truy vấn và điều khiển bằng Portal Publisher API |

Với user_managed, cần người có quyền xác nhận Publish sau khi validation đạt. Với automatic, không gửi lệnh publish thủ công lần nữa; vẫn phải theo dõi trạng thái cuối. Với portal_api, cần lưu deployment ID và tiếp tục bằng status/publish API của Portal.

## 7. Chuyển plugin Maven-like: maven-deploy và Gradle maven-publish

Plugin Maven-like chỉ gửi các request PUT tới cấu trúc Maven repository. Nó không gửi tín hiệu cho service biết một deployment bắt đầu và kết thúc ở đâu. Sonatype compatibility service phân biệt các nhóm request theo IP, do đó cần bước manual upload sau khi tất cả artifact đã được gửi.

Sonatype đã kiểm tra:

- Maven built-in maven-deploy plugin.
- Gradle built-in maven-publish plugin.

Đây không phải Nexus Staging API plugin. Chỉ thay URL rồi chờ deployment xuất hiện trên Portal là chưa đủ.

### Cấu hình repository Maven-like

Ví dụ Gradle:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
~~~

Credentials phải là Portal token. Sau khi publish task gửi xong toàn bộ POM, JAR, classifier, chữ ký và checksum, CI phải gọi manual upload endpoint từ cùng IP đã gửi các PUT request.

### Gọi manual upload sau khi PUT hoàn tất

Endpoint:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
~~~

Namespace phải là namespace hiển thị trong Central Portal, ví dụ com.example. Ví dụ gọi:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
~~~

CENTRAL_AUTH được tạo từ Portal user token. Lệnh phải chạy trên cùng runner/egress IP đã upload artifact. Đặt bước này ngay sau publish task trong cùng CI job để tránh request bị gán vào staging repository khác.

Tham số publishing_type có thể là user_managed, automatic hoặc portal_api. Nếu không truyền, user_managed là mặc định.

## 8. Khi không thể thêm bước manual upload vào CI

Có thể tìm repository đã được tạo bằng endpoint:

~~~text
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
~~~

Các query parameter chính:

| Parameter | Ý nghĩa |
| --- | --- |
| profile_id | Namespace hoặc profile ID plugin đã dùng |
| state | Lọc open, closed hoặc released |
| ip=any | Tìm repository liên quan credentials bất kể IP |
| ip=client | Mặc định; chỉ tìm repository gắn với IP của client đang gọi |
| ip=<địa chỉ> | Lọc theo IP cụ thể |

Response có danh sách repository gồm key, state, portal_deployment_id và warnings nếu có. Lưu ý key của compatibility staging repository khác deployment ID của Central Publisher Portal.

Khi tìm đúng repository key:

- POST /manual/upload/repository/<repository key> để chuyển nội dung repository sang Portal.
- DELETE /manual/drop/repository/<repository key> để dọn repository compatibility không muốn chuyển.

Ví dụ truy vấn:

~~~bash
curl --request GET \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=com.example"
~~~

Ví dụ chuyển một repository cụ thể:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/$REPOSITORY_KEY?publishing_type=user_managed"
~~~

Sau khi chuyển, dùng portal_deployment_id để truy vấn trạng thái bằng Central Publisher API. Không dùng repository key của compatibility service làm deployment ID cho Portal.

## 9. Phân biệt drop staging repository và drop Portal deployment

Đây là hai dịch vụ khác nhau:

| Thao tác | Đích | Ý nghĩa |
| --- | --- | --- |
| DELETE /manual/drop/repository/<repository key> | OSSRH Staging API compatibility service | Dọn staging repository chưa chuyển lên Portal |
| Drop deployment trong Portal/API | Central Publisher Portal | Drop deployment đã được chuyển lên Portal |

Sonatype lưu ý drop deployment trên Portal không drop repository ở compatibility service và ngược lại. Khi build lỗi, repository compatibility có thể ở trạng thái xấu; cần tìm đúng repository key và dọn nó để không ảnh hưởng lần deploy tiếp theo từ cùng IP.

Trước khi drop:

1. Xác nhận repository key thuộc đúng release đang xử lý.
2. Kiểm tra repository đã được chuyển sang Portal hay chưa.
3. Nếu cần giữ bằng chứng cho support, lưu log và trạng thái trước khi dọn.
4. Không dùng DELETE repository endpoint với deployment ID Portal.
5. Nếu deployment đã vào Portal, xử lý bằng giao diện hoặc Publisher API theo trạng thái deployment.

Không nhầm thao tác drop với việc xóa một component đã phát hành. Artifact đã publish lên Maven Central là bất biến; lỗi release cần xử lý bằng version mới.

## 10. Đọc deployment sau khi close hoặc manual upload

Khi repository được chuyển thành công, tìm deployment trong Central Publisher Portal. Có thể dùng portal_deployment_id trả về từ manual search hoặc upload response.

Central Publisher API status endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Các trạng thái thường gặp:

| State | Ý nghĩa |
| --- | --- |
| PENDING | Deployment đã được nhận và chờ validation |
| VALIDATING | Portal đang kiểm tra bundle |
| VALIDATED | Validation thành công, chờ publish nếu user_managed |
| PUBLISHING | Đang chuyển artifact lên Maven Central |
| PUBLISHED | Đã phát hành thành công |
| FAILED | Validation hoặc publishing gặp lỗi; response có errors |

Với user_managed, publish deployment VALIDATED qua giao diện Portal hoặc POST endpoint publish của Publisher API. Với automatic, tiếp tục polling tới PUBLISHED. Với portal_api, CI chịu trách nhiệm điều phối status và publish theo tài liệu API.

Không kết luận thành công dựa trên việc plugin báo close hoặc release command hoàn tất. Chỉ xác nhận release sau khi deployment đạt PUBLISHED và artifact có thể tải từ Maven Central.

## 11. Giới hạn của compatibility service

OSSRH Staging API là một partial reimplementation, không phải dịch vụ OSSRH được khôi phục nguyên trạng. Những giới hạn đã được Sonatype công bố:

- Staging repository thuộc về từng user; nhiều user cùng publish vào một repository không được hỗ trợ.
- Với Maven-like API, staging repository được cô lập theo IP.
- Repository cần được close hoặc manual upload mới xuất hiện trong Central Publisher Portal.
- Sau khi chuyển lên Portal, deployment không thể sửa nội dung; muốn thay bundle cần xử lý theo workflow drop/redeploy.
- Không phải mọi plugin hay mọi workflow Nexus cũ đều được hỗ trợ.

Đặc biệt, nếu CI chia các bước PUT qua nhiều runner có IP khác nhau, service có thể tạo staging repository khác nhau hoặc không tập hợp đúng release set. Giữ upload và manual upload trên cùng runner/IP, hoặc chuyển sang Portal Publisher API trực tiếp để có deployment ID rõ ràng.

## 12. Khi nào nên bỏ compatibility service?

Compatibility service phù hợp khi:

- Dự án đang dùng plugin Nexus Staging ổn định và cần giảm thay đổi ban đầu.
- Plugin chưa hỗ trợ Portal API trực tiếp.
- Nhóm chấp nhận giới hạn per-user/IP và có thể kiểm soát egress IP.

Nên đánh giá chuyển trực tiếp sang Portal khi:

- Dự án mới hoặc đang nâng cấp quy trình release lớn.
- CI phân tán nhiều runner/IP.
- Muốn điều khiển deployment ID, status, publish và drop rõ ràng.
- Muốn loại bỏ sự phụ thuộc vào API tương thích một phần.
- Cần workflow hỗ trợ chính thức trực tiếp hơn từ Sonatype.

Các lựa chọn trực tiếp:

| Phương thức | Đặc điểm |
| --- | --- |
| Central Publishing Maven Plugin | Plugin Maven do Sonatype cung cấp; tích hợp với Maven deploy lifecycle |
| Portal Publisher API | CI gửi bundle, nhận deployment ID, poll status và publish/drop |
| Upload bundle trên Portal | Tạo bundle theo Maven Repository Layout rồi upload qua giao diện |
| Plugin Gradle cộng đồng hỗ trợ Portal | Có thể dùng JReleaser hoặc plugin khác; kiểm tra maintainer/support boundary |

Sonatype hiện chưa cung cấp Gradle plugin chính thức để publish trực tiếp qua Central Publisher Portal theo tài liệu Gradle; plugin cộng đồng không tự động thuộc phạm vi hỗ trợ plugin của Sonatype.

## 13. Quy trình di chuyển theo từng bước

### Giai đoạn A: kiểm kê và chuẩn bị

1. Liệt kê plugin, version, endpoint, server ID và secret đang dùng.
2. Xác định plugin dùng Nexus Staging API hay Maven-like PUT API.
3. Đăng nhập Central Portal và xác minh namespace đã được chuyển.
4. Tạo Central Portal user token mới.
5. Ghi nhận release GAV thử nghiệm và người chịu trách nhiệm.

### Giai đoạn B: thay endpoint và credentials

1. Thay oss.sonatype.org hoặc s01.oss.sonatype.org bằng compatibility endpoint phù hợp.
2. Với Nexus Staging plugin, cấu hình service/local base URL.
3. Với Maven-like plugin, cấu hình deploy/maven2 URL và thêm manual upload step.
4. Thay OSSRH token bằng Portal user token.
5. Đảm bảo manual API dùng Bearer header và namespace chính xác.
6. Giữ endpoint SNAPSHOT riêng nếu dự án publish SNAPSHOT.

### Giai đoạn C: thử publish có kiểm soát

1. Dùng version thử nghiệm mới, không tái sử dụng GAV đã publish.
2. Chạy build, ký, checksum và upload.
3. Với Nexus Staging plugin, close repository rồi tìm deployment trên Portal.
4. Với Maven-like plugin, gửi manual upload từ cùng IP hoặc tìm repository key rồi chuyển.
5. Chọn user_managed để review trước trong lần thử đầu.
6. Kiểm tra Validation Results và trạng thái deployment.
7. Publish thủ công sau khi validation thành công.
8. Tải POM/JAR từ Central và kiểm tra GAV, checksum, chữ ký.

### Giai đoạn D: chuyển CI và dọn cấu hình cũ

1. Thêm bước ghi lại repository key và Portal deployment ID.
2. Thêm bước status polling và xử lý FAILED.
3. Thêm xử lý drop đúng dịch vụ nếu compatibility repository lỗi.
4. Chạy release thử trên runner thực tế để xác nhận IP ổn định.
5. Xóa secret OSSRH cũ khi đã xác nhận không còn pipeline nào sử dụng.
6. Cập nhật runbook, dashboard và hướng dẫn nhóm.
7. Đánh giá kế hoạch chuyển trực tiếp Portal API nếu compatibility service không còn phù hợp.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| HTTP 401 sau khi đổi endpoint | Vẫn dùng OSSRH token cũ | Tạo Central Portal user token và cập nhật secrets |
| HTTP 404/không kết nối endpoint cũ | OSSRH đã shutdown | Thay endpoint theo loại plugin |
| Gradle maven-publish upload xong nhưng Portal không có deployment | Thiếu manual upload hoặc request được phân nhóm theo IP khác | Gọi manual upload/defaultRepository từ cùng IP hoặc search repository key |
| Nexus plugin close thành công nhưng chưa thấy PUBLISHED | Close chỉ chuyển repository lên Portal; deployment còn validation/publish | Tìm Portal deployment, poll status và publish theo publishing type |
| Plugin gọi sai đường dẫn | Nhầm base Nexus API với Maven-like deploy URL | Xác định loại plugin rồi dùng đúng endpoint |
| Repository bị kẹt sau build fail | Compatibility staging repository còn trạng thái xấu | Search repository theo namespace/IP, lưu key và drop đúng repository |
| Drop Portal deployment nhưng lần upload sau vẫn lỗi | Repository ở compatibility service vẫn còn | Dọn compatibility repository riêng; hai dịch vụ độc lập |
| Nhiều runner tạo deployment không đầy đủ | Maven-like API phân biệt repository theo IP | Giữ upload/manual upload cùng IP hoặc chuyển sang Portal API |
| Hai user dùng chung staging repository | Compatibility staging repository per-user | Dùng một publishing identity cho một lần upload hoặc chuyển workflow |
| Close xong nhưng deployment chưa có kết quả | Portal đang PENDING/VALIDATING | Poll status, không upload lại chỉ vì validation chưa hoàn tất |
| Release bị gửi vào snapshot endpoint | Cấu hình snapshotRepository bị dùng nhầm | Tách release/SNAPSHOT repository và kiểm tra version |
| Không biết plugin có được hỗ trợ không | Nhầm danh sách tested compatibility với ownership | Kiểm tra bảng plugin của Sonatype và support owner; cung cấp POM/build log khi báo lỗi |

Khi báo lỗi với Central Support, gửi plugin/version, phần cấu hình POM hoặc Gradle liên quan, endpoint, request path, thời điểm, repository key hoặc Portal deployment ID và log đã loại bỏ credentials. Không gửi token, mật khẩu hoặc private key.

## 15. Checklist rà soát migration

- [ ] Xác nhận OSSRH đã dừng và namespace có mặt trên Central Portal.
- [ ] Không còn release endpoint trỏ tới oss.sonatype.org hoặc s01.oss.sonatype.org.
- [ ] Đã phân loại plugin là Nexus Staging API hay Maven-like API.
- [ ] Endpoint mới đúng với loại plugin.
- [ ] Đã thay OSSRH token bằng Central Portal user token.
- [ ] Server ID và secret mapping được đồng bộ.
- [ ] Maven-like upload có manual endpoint và chạy cùng IP.
- [ ] Nexus plugin close được hiểu là chuyển repository lên Portal.
- [ ] Publishing type được chọn rõ: user_managed, automatic hoặc portal_api.
- [ ] CI lưu repository key và Portal deployment ID riêng biệt.
- [ ] Drop staging repository và drop Portal deployment không bị nhầm.
- [ ] Deployment được theo dõi tới PUBLISHED.
- [ ] Artifact tải từ Central đúng GAV, checksum và chữ ký.
- [ ] Release runbook và secrets đã được cập nhật.

## 16. Bài tập thực hành

### Bài tập 1: OSSRH endpoint cũ

POM vẫn khai báo staging URL là https://s01.oss.sonatype.org/service/local/ và pipeline trả lỗi kết nối.

**Câu hỏi:** Cần xác định điều gì trước khi sửa URL?

**Đáp án:** Xác định plugin đang dùng Nexus Repository Manager 2 Staging API hay Maven-like PUT API. Nếu là Nexus Staging plugin, chuyển base URL sang compatibility service theo cấu hình plugin. Nếu là Maven-like, dùng endpoint deploy/maven2 và bổ sung manual upload.

### Bài tập 2: Token cũ trả HTTP 401

Nhóm thay endpoint sang ossrh-staging-api.central.sonatype.com nhưng vẫn giữ OSSRH user token.

**Câu hỏi:** Vì sao request bị từ chối?

**Đáp án:** Compatibility service yêu cầu Central Portal user token. Tạo token mới trong Portal, cập nhật secret và dùng Bearer header cho manual API.

### Bài tập 3: Gradle upload không hiện deployment

Gradle maven-publish gửi các PUT request thành công nhưng Central Portal không có deployment.

**Câu hỏi:** Còn thiếu bước nào?

**Đáp án:** Maven-like API không biết ranh giới deployment. Sau khi upload đủ artifact, gọi POST /manual/upload/defaultRepository/<namespace> từ cùng IP. Hoặc search repository để lấy key rồi gọi manual/upload/repository/<key>.

### Bài tập 4: Close có phải Published?

Gradle Nexus Publish Plugin báo close thành công và nhóm cho rằng artifact đã xuất hiện trên Maven Central.

**Câu hỏi:** Cần xác minh điều gì?

**Đáp án:** Close chuyển repository sang Central Publisher Portal. Cần tìm deployment, theo dõi PENDING/VALIDATING/VALIDATED/PUBLISHING/PUBLISHED và thực hiện publish nếu dùng user_managed.

### Bài tập 5: Drop nhầm dịch vụ

CI gọi DELETE /manual/drop/repository/<key> nhưng Portal deployment vẫn còn hiển thị.

**Câu hỏi:** Đây có phải lỗi API?

**Đáp án:** Không nhất thiết. Endpoint đó dọn repository của OSSRH Staging API compatibility service. Portal deployment là đối tượng riêng và cần được drop bằng Portal UI/API nếu trạng thái cho phép.

### Bài tập 6: Runner thay đổi IP

Job upload chạy trên runner A, job manual upload chạy trên runner B với egress IP khác.

**Câu hỏi:** Vì sao deployment có thể không được chuyển đúng?

**Đáp án:** Maven-like compatibility API phân nhóm repository theo IP. Chạy upload và manual upload trên cùng runner/IP hoặc chuyển sang Portal Publisher API trực tiếp để tránh giới hạn này.

### Bài tập 7: Chọn hướng migration dài hạn

Một tổ chức có nhiều pipeline phân tán trên nhiều runner, thường xuyên cần truy vấn deployment và xử lý publish tự động.

**Câu hỏi:** Có nên giữ compatibility service làm kiến trúc lâu dài?

**Đáp án:** Có thể giữ tạm nếu đáp ứng giới hạn, nhưng nên đánh giá chuyển trực tiếp sang Portal Publisher API hoặc Central Publishing Maven Plugin. API trực tiếp cung cấp deployment ID và thao tác status/publish rõ ràng, phù hợp hơn với CI phân tán; cần tính đến chi phí tự bảo trì client nếu không dùng Maven plugin.

Migration OSSRH hoàn tất khi pipeline **không còn phụ thuộc endpoint/token cũ, biết rõ close chỉ chuyển staging repository lên Portal, và xác minh được deployment cuối cùng ở trạng thái PUBLISHED**. Việc kiểm kê plugin, thay đúng endpoint theo loại API, bổ sung manual upload cho Maven-like workflow và phân biệt hai loại thao tác drop giúp chuyển đổi có kiểm soát mà không nhầm một lần upload thành một bản phát hành hoàn tất.

## Tài liệu tham khảo chính thức

- [Sonatype: OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) — ngày shutdown và các hướng migration.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — endpoint compatibility, plugin đã kiểm tra, manual upload/search/drop và giới hạn.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment ID, status, publish và drop trên Portal.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin và credentials.
- [Sonatype: Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) — lựa chọn Gradle và ranh giới hỗ trợ.
- [Sonatype: OSSRH Sunset Announcement](https://central.sonatype.org/news/20250326_ossrh_sunset/) — thông báo kết thúc vòng đời OSSRH.

Các URL và hành vi nêu trên được đối chiếu với tài liệu Sonatype hiện hành ngày 30/11/2026. Compatibility service chỉ triển khai một phần API staging cũ; trước khi nâng plugin hoặc thay workflow, kiểm tra tài liệu phiên bản plugin và OpenAPI hiện hành.
