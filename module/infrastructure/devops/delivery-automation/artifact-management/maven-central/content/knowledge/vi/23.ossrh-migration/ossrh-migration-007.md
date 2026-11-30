# Đối chiếu bước chuyển deployment khi dùng công cụ chỉ gửi tệp theo giao thức Maven

OSSRH (OSS Repository Hosting) từng cung cấp endpoint staging dựa trên Nexus Repository Manager 2. Nhiều dự án Maven và Gradle dùng các công cụ chỉ gửi từng tệp theo Maven repository layout: POM, JAR, sources, Javadoc, chữ ký và checksum được gửi bằng các request PUT. Cách làm này không gửi một tín hiệu rõ ràng cho máy chủ biết khi nào một deployment bắt đầu hoặc kết thúc. Khi chuyển sang Central Publisher Portal, chính khác biệt đó khiến bước upload và bước tạo deployment phải được xử lý riêng.

Trong chương **Chuyển đổi OSSRH** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này đối chiếu cách chuyển deployment khi dùng công cụ chỉ gửi tệp theo giao thức Maven. Người học sẽ phân biệt giao thức Maven-like với Nexus Staging API, thay endpoint và credential, chuyển staging repository vào Portal, theo dõi deployment, xử lý IP và repository state, đồng thời đánh giá khi nào nên giữ compatibility service và khi nào nên chuyển sang cơ chế publish trực tiếp. Mục tiêu là duy trì một quy trình phát hành có thể kiểm chứng sau khi OSSRH ngừng hoạt động.

## 1. OSSRH đã kết thúc và Central Publisher Portal là nơi quản lý phát hành

Sonatype thông báo OSSRH kết thúc vòng đời vào **ngày 30-06-2025**. Các endpoint OSSRH cũ như:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

không còn là nơi để tiếp tục gửi release mới. Các namespace đã được chuyển sang Central Publisher Portal; publisher đăng nhập bằng tài khoản OSSRH cũ để kiểm tra namespace và quyền truy cập. Nếu namespace bị thiếu, cần liên hệ Central Support để khôi phục quyền.

Điều cần thay đổi trong pipeline không chỉ là hostname. Central Publisher Portal quản lý một deployment như một đơn vị upload, validation và publish. Một công cụ chỉ PUT từng tệp lên Maven layout không tự tạo ranh giới deployment như Portal cần. Sonatype vì vậy cung cấp **OSSRH Staging API compatibility service** như một lớp chuyển tiếp cho các plugin cũ, đồng thời hỗ trợ publish trực tiếp bằng Maven plugin, bundle upload hoặc Publisher API.

Tài liệu nền tảng:

- [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/)
- [Thông báo ngày kết thúc OSSRH](https://central.sonatype.org/news/20250326_ossrh_sunset/)
- [OSSRH Staging API compatibility service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)

## 2. Đầu tiên, xác định công cụ đang dùng giao thức nào

Không phải mọi plugin có chữ “Nexus” đều gửi dữ liệu theo cùng một cách. Hãy phân loại theo API mà plugin gọi:

| Loại công cụ | Cách gửi dữ liệu | Có biết ranh giới deployment không? | Bước chuyển tiếp |
| --- | --- | --- | --- |
| Maven Deploy Plugin | PUT từng tệp theo Maven 2 repository layout | Không | Dùng OSSRH Staging API compatibility service và gọi manual upload endpoint |
| Gradle maven-publish | PUT POM, artifact và metadata theo Maven layout | Không | Dùng compatibility service và gọi manual upload endpoint |
| nexus-staging-maven-plugin | Dùng Nexus Repository Manager 2 Staging API | Có các thao tác close/release/drop | Đổi Nexus endpoint và Portal token; close repository sẽ chuyển nội dung sang Portal |
| gradle-nexus/publish-plugin | Dùng Nexus Repository Manager 2 Staging API | Có các thao tác close/release/drop | Đổi Nexus endpoint và snapshot endpoint; close repository sẽ chuyển nội dung sang Portal |
| central-publishing-maven-plugin | Tạo bundle và gửi trực tiếp tới Central Publisher Portal | Có | Cấu hình Portal token và chạy Maven deploy |
| HTTP client / bundle uploader | Gửi bundle tới Publisher API | Có | Tự quản lý upload, status, publish/drop qua Portal API |

Maven Deploy Plugin và Gradle maven-publish là ví dụ điển hình của **Maven-API-like clients**: chúng chỉ tạo một chuỗi request PUT đến các đường dẫn như group/artifact/version/file. Chúng không báo cho máy chủ biết request cuối cùng của một release đã được gửi. Vì vậy, chỉ đổi URL sang compatibility service là chưa đủ để deployment xuất hiện trong danh sách của Central Publisher Portal.

## 3. Vì sao chuỗi PUT không tự tạo deployment trong Portal?

Một Maven repository lưu file theo cấu trúc:

~~~text
com/acme/libs/acme-core/4.2.0/
    acme-core-4.2.0.pom
    acme-core-4.2.0.jar
    acme-core-4.2.0-sources.jar
    acme-core-4.2.0-javadoc.jar
    acme-core-4.2.0.jar.asc
    acme-core-4.2.0.pom.asc
    acme-core-4.2.0.jar.sha256
~~~

Client có thể gửi từng tệp bằng PUT theo thứ tự bất kỳ. Server không thể biết chắc một thư mục version đã đủ mọi file cần thiết, hay client còn định gửi classifier, signature hoặc checksum nào nữa. OSSRH/Nexus RM2 từng giải quyết việc này bằng staging repository và thao tác close/release. Các Maven-like clients không có thao tác close tương đương.

Compatibility service của Sonatype giữ cách nhận file cũ, nhưng bổ sung bước **manual upload** để đóng gói staging repository và chuyển thành deployment của Central Publisher Portal. Với Maven-like API, dịch vụ hiện phân biệt staging repository theo IP của client; vì vậy pipeline phải quản lý IP egress và bước chuyển tiếp cẩn thận.

## 4. Hai lớp staging cần phân biệt

Khi dùng compatibility service, có hai hệ thống liên quan:

| Lớp | Vai trò | Đơn vị quản lý |
| --- | --- | --- |
| OSSRH Staging API compatibility service | Nhận các PUT theo Maven layout, giữ staging repository tạm thời | Repository key / staging repository |
| Central Publisher Portal | Nhận deployment bundle, validation, publish hoặc drop | Deployment ID |

Một staging repository chưa được chuyển vào Portal chưa phải là một deployment có thể publish trên Central. Khi manual upload thành công, Portal tạo deployment riêng và có thể trả deployment ID. Sau đó trạng thái Portal được quản lý theo quy trình Portal.

Hai hệ thống có thao tác dọn riêng. **Drop một deployment trong Central Publisher Portal không tự drop staging repository của compatibility service; drop repository trong compatibility service cũng không xóa deployment đã chuyển vào Portal.** Hãy xác định đúng lớp và đúng ID trước khi dọn.

## 5. Thay OSSRH token bằng Central Portal user token

Publisher cần tạo **Central Portal user token** từ tài khoản Central Publisher Portal. Token gồm username và password riêng dành cho publishing. Token OSSRH cũ không còn hợp lệ với OSSRH Staging API compatibility service; dùng token cũ sẽ nhận HTTP 401.

Trong Maven hoặc Gradle, credential của repository thường được truyền dưới dạng username/password của Portal user token. Với các manual HTTP API endpoint, Sonatype yêu cầu header Authorization theo dạng Bearer, trong đó giá trị là Base64 của chuỗi username:password.

Ví dụ minh họa:

~~~text
username: example_username
password: example_password
base64(username:password): ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
~~~

Các giá trị trên chỉ minh họa định dạng. Base64 là encoding, không phải mã hóa. Lưu token trong secret store hoặc biến môi trường CI; không commit token vào POM/build.gradle, không in token ra log và không bật shell tracing khi tạo header.

Tài liệu: [Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/) và [Portal Publisher API authentication](https://central.sonatype.org/publish/publish-portal-api/).

## 6. Đổi endpoint cho Maven Deploy Plugin

Nếu pipeline dùng Maven Deploy Plugin để gửi từng tệp, thay endpoint OSSRH cũ bằng Maven 2 deployment URL của compatibility service:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Ví dụ cấu hình trong POM:

~~~xml
<distributionManagement>
    <repository>
        <id>ossrh-staging-api</id>
        <name>Central Portal OSSRH compatibility service</name>
        <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
    </repository>

    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Trong Maven settings.xml, server ID phải trùng với ID trong distributionManagement:

~~~xml
<settings>
    <servers>
        <server>
            <id>ossrh-staging-api</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Thay placeholder bằng tham chiếu secret phù hợp với môi trường CI; không điền token thật vào file được commit. Khi chạy:

~~~bash
./mvnw -B -ntp clean deploy
~~~

Maven Deploy Plugin gửi POM và artifact lên compatibility service. Bước này mới đưa các file vào staging repository; cần thêm bước manual upload để chuyển staging repository sang Central Publisher Portal. Không đánh dấu release đã được chuyển thành công chỉ vì lệnh deploy kết thúc với exit code 0.

## 7. Đổi endpoint cho Gradle maven-publish

Với Gradle maven-publish, thay URL repository OSSRH cũ bằng URL Maven 2 compatibility service:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )

            credentials {
                username = providers.environmentVariable(
                    "CENTRAL_TOKEN_USERNAME"
                ).get()
                password = providers.environmentVariable(
                    "CENTRAL_TOKEN_PASSWORD"
                ).get()
            }
        }
    }
}
~~~

Ở CI, cấu hình hai biến môi trường từ secret store:

~~~text
CENTRAL_TOKEN_USERNAME
CENTRAL_TOKEN_PASSWORD
~~~

Gradle gửi các file publication theo Maven repository layout. Cũng như Maven Deploy Plugin, việc các PUT hoàn tất chưa có nghĩa Central Publisher Portal đã nhận một deployment. Pipeline cần gọi manual upload endpoint sau khi tất cả module, classifier, POM, signature và checksum đã được gửi.

Đảm bảo tất cả request upload và manual upload được thực hiện từ cùng một IP egress công khai. Nếu runner được tạo ở nhiều vùng hoặc dùng NAT khác nhau, compatibility service có thể phân loại staging repository khác với dự kiến.

Tài liệu Gradle: [The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html).

## 8. Thêm manual upload vào cuối CI job

Đối với Maven-like clients, Sonatype cung cấp endpoint:

~~~http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <base64-token>
~~~

Tham số namespace là namespace đã được xác minh trong Central Publisher Portal, không phải tùy ý lấy từ tên artifact. Ví dụ minh họa với namespace com.acme.libs và chế độ user_managed:

~~~bash
set +x

CENTRAL_AUTH="$(printf '%s' "${CENTRAL_TOKEN_USERNAME}:${CENTRAL_TOKEN_PASSWORD}" | base64 | tr -d '\r\n')"

curl --silent --show-error --fail \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$CENTRAL_AUTH") \
  --request POST \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.acme.libs?publishing_type=user_managed"

unset CENTRAL_AUTH
~~~

Ví dụ này dùng Bash process substitution, phù hợp với runner Linux/macOS chạy Bash. Không bật set -x; không echo biến CENTRAL_AUTH; giữ bước này trong cùng job hoặc cùng runner có IP egress ổn định với bước upload file. Nếu CI dùng nhiều runner, kiểm tra cấu hình NAT/egress để cả hai bước đi qua cùng IP.

Endpoint có tham số publishing_type:

| Giá trị | Hành vi |
| --- | --- |
| user_managed | Mặc định. Chuyển deployment vào Portal để publisher review, sau đó publish hoặc drop trong Portal |
| automatic | Chuyển deployment và tự publish lên Maven Central sau khi validation thành công |
| portal_api | Chỉ chuyển deployment vào Portal; pipeline tiếp tục dùng Portal Publisher API để đọc trạng thái và publish/drop |

Đối với lần migration đầu tiên, user_managed giúp kiểm tra deployment trong Portal trước khi công khai. Chỉ chuyển sang automatic khi nhóm đã xác nhận toàn bộ preflight và cổng phê duyệt release.

## 9. Nếu không thể thêm manual upload vào CI

Có thể tìm staging repository đã được tạo bởi Maven-like API rồi chuyển một repository cụ thể. Gọi:

~~~http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <base64-token>
~~~

Tham số:

- ip=any: tìm repository thuộc credential đang dùng, không giới hạn IP của request hiện tại.
- ip=client: chỉ tìm repository liên quan IP hiện tại; đây là mặc định.
- profile_id: namespace hoặc profile ID được plugin sử dụng, theo cấu hình publisher.
- state: có thể lọc open, closed hoặc released.

Phản hồi có thể chứa:

~~~json
{
  "repositories": [
    {
      "key": "staging-repository-key",
      "state": "open",
      "portal_deployment_id": null,
      "warnings": []
    }
  ]
}
~~~

Các giá trị trong JSON chỉ là ví dụ. Dựa vào repository key để chuyển repository:

~~~http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/<repository-key>
Authorization: Bearer <base64-token>
~~~

Hoặc dọn staging repository chưa cần chuyển:

~~~http
DELETE https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/<repository-key>
Authorization: Bearer <base64-token>
~~~

Nếu response có portal_deployment_id, lưu ID này để theo dõi trạng thái trong Central Publisher Portal. Trước khi POST hoặc DELETE, đối chiếu repository key, namespace, IP, state và release version; không chọn repository chỉ vì nó là kết quả đầu tiên.

## 10. Phân biệt Maven-like clients với Nexus Staging API plugins

Nếu dự án dùng nexus-staging-maven-plugin hoặc gradle-nexus/publish-plugin, plugin đã biết khái niệm staging repository và thao tác close/release/drop. Trong trường hợp này, không cần áp dụng máy móc bước manual upload cho từng tệp như Maven Deploy Plugin.

Với gradle-nexus/publish-plugin, Sonatype hướng dẫn thay Nexus URL bằng:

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

Sau khi cấu hình, plugin tiếp tục thực hiện quy trình staging như trước. Khi repository được close, compatibility service chuyển repository đó vào Central Publisher Portal. Publisher tiếp tục validation và publish theo chính sách Portal.

Với nexus-staging-maven-plugin, cập nhật Nexus endpoint và credential theo hướng dẫn plugin/compatibility service tương ứng. Kiểm tra phiên bản plugin đang dùng và log của bước close; không giả định mọi plugin mang tên Nexus đều tương thích giống nhau.

Sonatype đã thử nghiệm compatibility service với gradle-nexus/publish-plugin, nexus-staging-maven-plugin, Gradle maven-publish và Maven maven-deploy (hai công cụ sau cần manual endpoints). Các plugin khác có thể hoạt động nhưng cần kiểm tra tài liệu hoặc thử nghiệm riêng.

## 11. Đường di chuyển trực tiếp bằng Central Publishing Maven Plugin

Compatibility service là lớp chuyển tiếp để giảm thay đổi cho plugin cũ. Với dự án Maven, có thể bỏ bước gửi từng tệp tới staging compatibility service và dùng plugin chính thức của Central Publisher Portal:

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
                <deploymentName>acme-core-4.2.0</deploymentName>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Trong settings.xml, khai báo server ID central với Portal token username/password:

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

Sau khi cấu hình, chạy:

~~~bash
./mvnw -B -ntp clean deploy
~~~

Plugin tạo staging directory, tạo checksum, đóng gói bundle và upload bundle lên Portal. Mặc định autoPublish=false và waitUntil=validated; build chờ Portal validation rồi dừng để publisher review deployment. Nếu muốn tự publish sau validation, cấu hình autoPublish=true và waitUntil=published.

Ví dụ plugin version 0.12.0 là phiên bản trong tài liệu Sonatype tại thời điểm biên soạn; hãy kiểm tra release notes và chọn phiên bản đã được dự án phê duyệt khi nâng cấp.

**Plugin không tự tạo mọi prerequisite của bundle.** Dự án vẫn cần tạo sources JAR, Javadoc JAR, PGP signatures và metadata POM bắt buộc. Plugin tạo checksum cho các file trong bundle theo cấu hình mặc định, nhưng checksum không thay thế chữ ký GPG và kiểm tra nội dung POM.

Tài liệu: [Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 12. Dùng Portal Publisher API khi cần tự quản lý deployment

Nếu công cụ hiện tại có thể tạo bundle Maven layout nhưng không tương thích trực tiếp với Portal, có thể upload bundle bằng Publisher API thay vì gửi PUT từng file tới compatibility service.

Luồng cơ bản:

1. Tạo bundle ZIP theo Maven Repository Layout, chứa POM, JAR, sources/Javadoc, signatures và checksums.
2. Gửi bundle bằng POST /api/v1/publisher/upload với multipart/form-data.
3. Lưu deploymentId từ response.
4. Gọi POST /api/v1/publisher/status?id=<deploymentId> để theo dõi validation.
5. Khi state là VALIDATED, publish qua Portal UI hoặc POST /api/v1/publisher/deployment/<deploymentId>.
6. Chờ state PUBLISHED và kiểm tra artifact từ Maven Central.

Dùng USER_MANAGED khi cần cổng phê duyệt thủ công; dùng AUTOMATIC khi quy trình đã được kiểm soát và muốn Portal tự publish sau validation. Với deployment lớn, có thể chọn cách chỉ upload qua compatibility manual API bằng portal_api rồi tiếp tục bằng Publisher API.

Tài liệu: [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) và [Upload a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

## 13. Các giới hạn cần tính đến khi giữ compatibility service

Compatibility service là partial reimplementation của OSSRH/Nexus Repository Manager 2 Staging API, không phải một Nexus Repository Manager 2 đầy đủ. Sonatype công bố một số giới hạn:

- Staging repository gắn với user; nhiều user cùng publish vào một repository không được hỗ trợ.
- Repository tạo qua Maven-like API được cô lập theo IP.
- Staging repository phải được close hoặc manual upload mới xuất hiện trong Central Publisher Portal.
- Sau khi repository được chuyển vào Portal, publisher có thể manual test, publish hoặc drop deployment; không thể chỉnh sửa nội dung deployment đã chuyển.
- Drop staging repository và drop Portal deployment là hai thao tác ở hai dịch vụ khác nhau.

Vì Maven-like API phân loại theo IP, nhiều release chạy song song từ cùng egress IP có thể làm việc nhận diện repository trở nên khó khăn. Hãy tránh các pipeline release đồng thời dùng chung IP nếu chưa xác minh cách tách repository của cấu hình đó. Nếu quy trình yêu cầu nhiều publisher, nhiều runner hoặc kiểm soát deployment chính xác, cân nhắc chuyển sang direct Publisher API hoặc plugin Portal-aware.

## 14. Chẩn đoán lỗi trong quá trình migration

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| HTTP 401 | Đang dùng OSSRH token cũ hoặc token Portal sai | Tạo Portal user token mới, kiểm tra username/password và Bearer header |
| PUT thành công nhưng Portal không thấy deployment | Chưa gọi manual upload endpoint | Gọi POST manual upload từ cùng IP đã upload các file |
| Manual upload không tìm thấy repository | Khác IP, sai namespace/profile_id hoặc sai user token | Tìm với ip=any, kiểm tra profile_id và account |
| Nhiều file release bị gom vào một staging repository | Các pipeline Maven-like dùng chung IP | Tách egress IP hoặc tuần tự hóa release; kiểm tra repository key trước khi upload |
| Repository ở trạng thái lỗi hoặc không hoàn tất | Một phần file upload thất bại hoặc release bị ngắt | Search repository, kiểm tra state, drop staging repository lỗi nếu chưa chuyển Portal |
| Portal deployment đã tạo nhưng validation thất bại | Thiếu POM metadata, signature, checksum hoặc file bắt buộc | Xem Validation Results; sửa bundle và tạo deployment mới |
| Drop trong Portal nhưng staging repository vẫn còn | Đã thao tác ở sai lớp | Tìm repository compatibility service và dọn riêng nếu cần |
| Close staging repository nhưng chưa công khai trên Central | Close chỉ chuyển nội dung vào Portal; còn bước validation/publish | Kiểm tra deployment trong Portal và trạng thái của nó |
| Snapshot không đi vào release staging | Snapshot dùng repository URL riêng | Kiểm tra snapshotRepository hoặc centralSnapshotsUrl |

Khi build thất bại, staging repository có thể ở trạng thái không tốt và cản trở lần publish kế tiếp từ cùng IP. Tìm đúng repository key rồi dọn ở compatibility service nếu chưa cần chuyển. Nếu deployment đã chuyển vào Portal, xử lý theo trạng thái Portal; đừng giả định drop ở một dịch vụ tự đồng bộ sang dịch vụ kia.

## 15. Kế hoạch migration có kiểm soát

Có thể chia migration thành các bước sau:

1. **Kiểm kê:** ghi lại plugin, version, OSSRH endpoint, server ID, snapshot URL và bước close/release đang dùng.
2. **Xác minh tài khoản:** đăng nhập Central Publisher Portal, xác nhận namespace và quyền publish.
3. **Tạo credential mới:** tạo Portal user token, cập nhật secret store và thu hồi token cũ theo chính sách.
4. **Phân loại giao thức:** xác định plugin là Maven-like PUT client hay Nexus RM2 Staging API client.
5. **Đổi endpoint:** cấu hình compatibility service hoặc plugin Portal trực tiếp.
6. **Thêm bước chuyển tiếp:** với Maven-like clients, thêm manual upload sau khi toàn bộ file đã gửi thành công.
7. **Ổn định IP:** bảo đảm bước PUT và manual upload dùng cùng egress IP; tránh nhiều release cạnh tranh cùng staging identity.
8. **Chạy thử USER_MANAGED:** tạo một deployment có version thử nghiệm phù hợp, xác nhận Portal nhận đúng namespace/GAV và validation đạt.
9. **Kiểm tra artifact:** đối chiếu POM, JAR, sources, Javadoc, signature, checksum và dependency resolution.
10. **Chốt publish:** chỉ publish khi đã review đúng deployment và có phê duyệt release.
11. **Theo dõi Central:** chờ PUBLISHED, tải lại artifact và kiểm tra consumer resolve.
12. **Đánh giá direct migration:** khi compatibility path ổn định, lập kế hoạch chuyển sang central-publishing-maven-plugin hoặc Portal Publisher API để giảm phụ thuộc vào lớp tương thích.

Không dùng một version đã công khai trên Maven Central để thử lại cùng GAV. Component đã publish tuân theo chính sách bất biến; migration test nên dùng version mới chưa phát hành và chế độ user_managed để có thể review trước khi công khai.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một dự án Java dùng Maven Deploy Plugin để gửi POM, JAR, sources và Javadoc lên OSSRH. Sau ngày OSSRH kết thúc, nhóm đổi URL thành compatibility service và Maven deploy kết thúc thành công, nhưng không thấy deployment trong Central Publisher Portal.

Hãy:

1. Giải thích vì sao chuỗi PUT chưa tạo deployment trong Portal.
2. Xác định namespace chính xác trong Central Publisher Portal.
3. Cập nhật distributionManagement và settings.xml với compatibility endpoint và Portal user token.
4. Viết bước CI gọi POST manual upload/defaultRepository sau khi deploy hoàn tất.
5. Giải thích vì sao bước manual upload phải dùng cùng IP egress với bước PUT.
6. Mô tả cách tìm staging repository bằng GET manual/search/repositories?ip=any.
7. Phân biệt drop staging repository và drop Portal deployment.
8. Đưa ra phương án direct migration bằng central-publishing-maven-plugin.
9. Viết checklist xác minh deployment trước khi publish.

**Câu 1.** Vì sao Gradle maven-publish cần bước manual upload khi dùng OSSRH Staging API compatibility service?

**Đáp án:** Plugin chỉ gửi các PUT theo Maven repository layout và không thông báo khi deployment kết thúc. Manual upload tạo ranh giới chuyển staging repository sang Central Publisher Portal.

**Câu 2.** Đổi URL từ s01.oss.sonatype.org sang ossrh-staging-api.central.sonatype.com có đủ không?

**Đáp án:** Không với Maven-like clients. Cần thay OSSRH token bằng Portal user token và thêm manual upload hoặc search/upload repository step để deployment xuất hiện trong Portal.

**Câu 3.** Vì sao manual upload cần chạy từ cùng IP với bước upload file?

**Đáp án:** Compatibility service hiện phân biệt staging repository tạo bởi Maven-like API theo IP. Nếu manual request đi từ IP khác, service có thể không tìm đúng repository vừa nhận file.

**Câu 4.** Plugin Nexus Staging API có cần cùng manual upload step như Maven Deploy Plugin không?

**Đáp án:** Thông thường không. Plugin đã có khái niệm staging repository và close; khi chuyển sang compatibility service, close repository sẽ chuyển nội dung vào Central Publisher Portal. Vẫn cần theo dõi validation và publish trong Portal.

**Câu 5.** Portal user token có thể thay thế OSSRH token ở compatibility service không?

**Đáp án:** Có, và đây là credential bắt buộc. Dùng OSSRH token cũ sẽ nhận HTTP 401.

**Câu 6.** Nếu manual upload trả về deployment nhưng validation thất bại, có nên gửi lại cùng các PUT ngay lập tức không?

**Đáp án:** Không nên. Đọc Validation Results và xác định lỗi. Sửa bundle, tạo deployment mới theo chính sách release; tránh tạo repository trùng hoặc lặp dữ liệu chưa được xử lý.

**Câu 7.** Vì sao nên cân nhắc central-publishing-maven-plugin thay cho compatibility service về lâu dài?

**Đáp án:** Plugin Portal trực tiếp tạo bundle và upload theo mô hình deployment của Central Publisher Portal. Nó loại bỏ bước chuyển tiếp phụ thuộc IP của Maven-like PUT clients và giảm phụ thuộc vào partial reimplementation của Nexus Staging API.

---

## Tài liệu tham khảo chính thức

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/)
- [Sonatype — OSSRH Sunset Announcement](https://central.sonatype.org/news/20250326_ossrh_sunset/)
- [Sonatype — Publish Using the OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)
- [Sonatype — Publish Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Upload a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)

Tên endpoint, trạng thái, tham số và danh sách plugin tương thích có thể được Sonatype cập nhật. Trước khi thay đổi pipeline production, hãy đối chiếu tài liệu compatibility service và OpenAPI hiện hành. Các namespace, GAV, repository key, token và version trong ví dụ là dữ liệu minh họa.

**Nguyên tắc áp dụng:** Với công cụ chỉ PUT tệp theo Maven layout, upload file và tạo deployment Portal là hai bước riêng. Thay token, đổi endpoint, giữ IP egress ổn định và gọi manual upload sau khi toàn bộ file đã gửi thành công. Sau đó xác minh deployment trong Portal và chỉ publish khi validation cùng thông tin release đã được review.

