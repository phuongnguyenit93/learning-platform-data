# Kiểm chứng quy trình release và SNAPSHOT riêng sau khi chuyển đổi

Sau khi chuyển từ OSSRH sang Central Publisher Portal, nhóm cần chứng minh cả hai luồng phát hành đang hoạt động đúng: release chính thức và SNAPSHOT phục vụ thử nghiệm. Hai luồng dùng repository, quy tắc version, cách xác nhận kết quả và cam kết lưu trữ khác nhau. Một lệnh deploy kết thúc thành công hoặc một log ghi “upload complete” chưa đủ để kết luận migration hoàn tất.

Với release, cần xác minh bundle được Portal nhận, validation đạt, deployment được publish và các tệp có thể tải từ Maven Central. Với SNAPSHOT, cần xác minh namespace đã bật tính năng, build gửi đúng endpoint snapshot, consumer lấy được bản mới và nhóm hiểu rằng SNAPSHOT không qua component validation, có thể bị ghi đè và được dọn sau 90 ngày.

## 1. Hai luồng có tiêu chí nghiệm thu khác nhau

| Tiêu chí | Release | SNAPSHOT |
| --- | --- | --- |
| Version | Version ổn định, không kết thúc bằng -SNAPSHOT | Kết thúc bằng -SNAPSHOT |
| Endpoint | Central Publisher Portal / Maven Central release workflow | https://central.sonatype.com/repository/maven-snapshots/ |
| Điều kiện namespace | Namespace đã verified và tài khoản có quyền publish | Namespace đã verified và đã bật SNAPSHOT publishing |
| Validation | Có component validation trên Portal | Không chạy component validation như release |
| Trạng thái hoàn tất | Portal deployment đạt PUBLISHED và artifact tải được | Artifact SNAPSHOT mới resolve được từ snapshot repository |
| Có thể thay nội dung cùng version | Không được sửa/ghi đè component đã publish | Có thể cập nhật cùng tọa độ SNAPSHOT |
| Thời hạn | Release artifact không bị dọn theo chính sách 90 ngày của deployment UI | SNAPSHOT hiện được dọn sau 90 ngày |
| Cách kiểm chứng | Status API, Validation Results, URL artifact, checksum/chữ ký, consumer test | Namespace badge, snapshot metadata/artifact URL, Maven/Gradle consumer test |

Không dùng một checklist chung cho cả hai. Nếu SNAPSHOT không xuất hiện trong Deployment tab hoặc không có Validation Results thì điều đó không tự động có nghĩa là lỗi; đây là luồng repository riêng. Ngược lại, release không được xem là hoàn tất chỉ vì file đã được upload vào staging.

## 2. Chuẩn bị môi trường kiểm chứng sau migration

Trước khi chạy thử, thống nhất một bộ thông tin:

- Namespace và GAV thử nghiệm thuộc quyền quản lý của tổ chức.
- Central Portal user token được lưu trong secret store.
- Plugin ID/version và loại API mà pipeline đang dùng.
- Endpoint release hoặc endpoint SNAPSHOT tương ứng.
- Git tag/commit và build toolchain đã ghim.
- Public GPG key/fingerprint được công bố qua kênh tin cậy.
- Artifact store hoặc nơi lưu log, bundle, checksum và release manifest.

Không sử dụng GAV release đã tồn tại để thử upload lại. Artifact release trên Maven Central là bất biến. Dùng một version mới dành riêng cho bài thử migration; nếu cần kiểm tra lại nội dung sau khi publish, tạo version khác.

### Kiểm tra endpoint và token

Rà soát các vị trí sau:

| Thành phần | Release | SNAPSHOT |
| --- | --- | --- |
| Maven/Gradle plugin | Central Publishing Maven Plugin, Portal API client hoặc plugin cộng đồng đã chọn | Central Publishing Maven Plugin từ 0.7.0 trở lên, Maven Deploy Plugin hoặc Gradle maven-publish |
| Repository đích | Central Publisher Portal | Central Portal Snapshots |
| Credentials | Central Portal user token | Central Portal user token |
| Endpoint cũ | Không còn oss.sonatype.org/s01.oss.sonatype.org | Không dùng OSSRH snapshots endpoint cũ |
| Bước xác nhận | Validation và publish | Xác nhận file có thể tải từ snapshot repository |

Nếu pipeline còn dùng OSSRH Staging API compatibility service, ghi rõ plugin đang dùng Nexus Staging API hay Maven-like PUT API. Với Nexus Staging plugin, thao tác close chuyển staging repository lên Portal; với Maven-like API cần manual upload. Dù dùng cách nào, cần kiểm tra deployment Portal sau khi chuyển.

## 3. Kiểm chứng thông tin tài khoản và namespace

Đăng nhập Central Portal bằng tài khoản có quyền publish. Kiểm tra:

1. Namespace xuất hiện trong danh sách và có trạng thái verified.
2. GAV thử nghiệm thuộc namespace đó.
3. User token mới đã được tạo trong Portal.
4. Secret CI được ánh xạ đúng token username/password.
5. Server ID trong Maven settings.xml khớp publishingServerId hoặc repository ID của plugin.
6. Gradle properties/credentials lấy từ secret store và không được commit.
7. Pipeline không còn dùng OSSRH token cũ.

Với SNAPSHOT, mở trang Namespaces, kiểm tra namespace có badge SNAPSHOTs enabled. Nếu chưa có, người quản lý namespace bật bằng menu ba chấm > Enable SNAPSHOTs > Confirm. Tính năng này được bật riêng theo namespace.

Không suy ra quyền publish chỉ từ việc người dùng có thể đăng nhập Portal. Nếu namespace không hiển thị hoặc tài khoản thiếu quyền, xử lý quyền truy cập trước khi kiểm tra pipeline.

## 4. Kiểm chứng luồng release bằng plugin Nexus Staging tương thích

Nếu migration giữ plugin cũ dùng Nexus Repository Manager 2 Staging API, endpoint base cần trỏ tới:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/
~~~

Sau khi build và upload, plugin thực hiện thao tác close. Trong compatibility service, close là sự kiện chuyển repository lên Central Publisher Portal; nó không đồng nghĩa release đã được publish.

Quy trình kiểm chứng:

1. Chạy release với GAV thử nghiệm mới.
2. Xác nhận plugin upload đầy đủ POM, JAR/classifier, chữ ký và checksum.
3. Chạy close theo workflow của plugin.
4. Mở Central Portal > Deployments và tìm deployment mới.
5. Lưu Portal deployment ID; không nhầm nó với compatibility repository key.
6. Kiểm tra publishing type: user_managed, automatic hoặc portal_api.
7. Theo dõi deployment đến trạng thái cuối.

Nếu dùng user_managed, deployment phải đạt VALIDATED trước khi người có quyền bấm Publish hoặc gọi API publish. Nếu dùng automatic, Portal tự bắt đầu publish sau validation. Nếu dùng portal_api, CI tiếp tục điều khiển status/publish qua Publisher API.

Nếu close không tạo deployment, kiểm tra repository key, log plugin, namespace và trạng thái compatibility service. Không kết luận publish thành công chỉ từ exit code của close.

## 5. Kiểm chứng luồng release bằng Maven-like PUT API

Nếu pipeline dùng Maven maven-deploy hoặc Gradle maven-publish qua compatibility endpoint, repository URL có dạng:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Sau khi tất cả request PUT hoàn tất, CI cần gọi manual upload endpoint từ cùng egress IP:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
~~~

CENTRAL_AUTH là Bearer token tạo từ Central Portal user token. Không ghi token thật vào script hoặc log.

Nếu CI không gọi manual upload ngay sau PUT, có thể tìm repository key bằng endpoint search rồi gọi manual upload/repository/<key>. Khi tìm thấy, ghi riêng:

- Compatibility repository key.
- Portal deployment ID nếu đã được chuyển.
- Namespace/GAV của release.
- Egress IP và CI run tạo staging repository.

Không dùng repository key để gọi Portal Publisher API status. Sau khi manual upload tạo deployment, kiểm tra deployment ID và status trên Portal như luồng release bình thường.

## 6. Kiểm chứng release qua Portal Publisher API trực tiếp

Với pipeline tự tạo bundle, upload qua:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request multipart chứa phần bundle. Khi upload được chấp nhận, API trả HTTP 201 và deployment ID. Lưu ID vào release record trước khi chạy bước tiếp theo.

Truy vấn trạng thái bằng POST:

~~~bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
~~~

Các trạng thái:

| State | Ý nghĩa | Kết quả kiểm chứng |
| --- | --- | --- |
| PENDING | Deployment chờ validation | Portal đã nhận bundle; tiếp tục polling |
| VALIDATING | Đang validation | Chờ kết quả |
| VALIDATED | Validation thành công | Có thể publish nếu user_managed |
| PUBLISHING | Đang đồng bộ lên Maven Central | Tiếp tục polling |
| PUBLISHED | Đã publish thành công | Chuyển sang kiểm tra file từ repository |
| FAILED | Validation hoặc publishing thất bại | Lưu errors và Validation Results, phân loại nguyên nhân |

HTTP 200 khi gọi status chỉ có nghĩa API trả được response. Nếu deploymentState là FAILED, pipeline vẫn phải báo release thất bại. Khi VALIDATED với user_managed, gọi POST:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Sau HTTP 204, tiếp tục polling cho tới PUBLISHED. Với automatic, không gọi publish thủ công lần nữa.

## 7. Kiểm tra nội dung release trước publish

Trước khi bấm Publish hoặc để automatic publishing chạy, kiểm tra toàn bộ component trong deployment:

- GAV đúng namespace và release version không có hậu tố SNAPSHOT.
- POM có name, description, project URL, license, developers và SCM.
- POM cha/BOM mà consumer cần có thể resolve.
- Module có packaging khác pom có JAR chính, sources JAR và Javadoc JAR.
- File được deploy có checksum .md5 và .sha1 hợp lệ; .sha256/.sha512 có thể bổ sung.
- Artifact được ký OpenPGP theo yêu cầu; fingerprint khóa ký được xác minh qua nguồn tin cậy.
- Maven Repository Layout và tên file khớp GAV/version/classifier.
- Không có placeholder, secret hoặc file build tạm trong bundle.

Nếu validation thất bại, đọc từng lỗi trong Validation Results, sửa build và tạo deployment mới. Không sửa một deployment đã upload bằng cách thay file trong staging. Nếu deployment FAILED đang cần Central Support điều tra, giữ deployment và dữ liệu lỗi.

## 8. Xác minh release sau PUBLISHED

PUBLISHED là điều kiện cần, nhưng pipeline nên còn bước kiểm tra nội dung từ repository công khai.

Ví dụ GAV:

~~~text
com.example.platform:runtime-api:2.4.0
~~~

Đường dẫn POM:

~~~text
https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.pom
~~~

Đường dẫn JAR:

~~~text
https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.jar
~~~

Có thể kiểm tra HTTP và tải file:

~~~bash
curl --fail --show-error --location \
  --output runtime-api-2.4.0.jar \
  https://repo.maven.apache.org/maven2/com/example/platform/runtime-api/2.4.0/runtime-api-2.4.0.jar
~~~

Sau khi tải:

1. So GAV và metadata trong POM với release manifest.
2. Tính SHA-256 file tải về và đối chiếu với artifact đã được duyệt.
3. Xác minh chữ ký detached bằng public key đã tin cậy.
4. Tải sources/Javadoc nếu publication yêu cầu.
5. Kiểm tra tất cả module trong release set, không chỉ artifact root.
6. Chạy consumer smoke test với local Maven repository mới.

Không dựa riêng vào kết quả tìm kiếm Central vì chỉ mục tìm kiếm có thể cập nhật chậm hơn repository. Nếu PUBLISHED nhưng URL artifact chưa có ngay, kiểm tra trạng thái, thử lại có giới hạn và lưu thời điểm. Nếu sau thời gian hợp lý artifact vẫn không khả dụng hoặc nội dung không nhất quán, dùng deployment ID để liên hệ Central Support.

## 9. Consumer smoke test cho release bằng Maven

Tạo một POM consumer độc lập:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.verification</groupId>
    <artifactId>release-smoke-test</artifactId>
    <version>1.0.0</version>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>runtime-api</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Chạy trong thư mục ngoài checkout thư viện, với local repository mới:

~~~bash
rm -rf /tmp/m2-release-smoke
./mvnw -f consumer/pom.xml \
  -Dmaven.repo.local=/tmp/m2-release-smoke \
  -B -ntp dependency:tree
~~~

Phép thử này xác nhận Maven có thể lấy POM/JAR và phân giải parent/dependency metadata từ repository từ xa, không dựa vào ~/.m2 của máy build. Nếu POM child trỏ tới parent chưa publish, smoke test sẽ phát hiện lỗi Non-resolvable parent POM.

## 10. Kiểm chứng quyền và endpoint SNAPSHOT riêng

SNAPSHOT không dùng release upload endpoint. Trước khi test:

1. Mở Central Portal > Namespaces.
2. Xác nhận namespace đã verified.
3. Xác nhận badge SNAPSHOTs enabled xuất hiện.
4. Kiểm tra version kết thúc bằng -SNAPSHOT.
5. Xác nhận build trỏ tới https://central.sonatype.com/repository/maven-snapshots/.
6. Dùng Central Portal user token mới.
7. Ghi lại commit, thời điểm và GAV thử nghiệm.

Nếu namespace chưa bật SNAPSHOT, người có quyền bật trong menu namespace. Không gửi version SNAPSHOT vào release deployment để mong Portal xử lý như một bản release.

## 11. Publish SNAPSHOT bằng Maven

Central Publishing Maven Plugin hỗ trợ SNAPSHOT từ version 0.7.0 trở lên. Khi version kết thúc bằng -SNAPSHOT, plugin tự gửi component tới snapshot repository phù hợp.

Ví dụ POM:

~~~xml
<version>2.5.0-SNAPSHOT</version>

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

Thay placeholder bằng version cụ thể đã kiểm chứng, tối thiểu 0.7.0. Credentials server ID central phải trùng settings.xml và chứa Portal token.

Nếu dùng Maven Deploy Plugin mặc định, cấu hình snapshotRepository:

~~~xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Chạy:

~~~bash
./mvnw -B -ntp clean deploy
~~~

Không dùng kết quả task deploy để kết luận SNAPSHOT đã qua validation. Luồng này không chạy component validation như release.

## 12. Publish SNAPSHOT bằng Gradle

Gradle maven-publish có thể gửi SNAPSHOT trực tiếp tới repository:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example.platform"
version = "2.5.0-SNAPSHOT"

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
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
~~~

Nạp Gradle properties từ user-level configuration hoặc CI secret store. Không commit credentials.

Chạy task publish phù hợp với publication/repository đã cấu hình:

~~~bash
./gradlew publish
~~~

Sau khi task hoàn tất, kiểm tra repository có metadata và artifact cho đúng GAV. Vì SNAPSHOT có thể cập nhật, kiểm tra timestamp/build number mới hơn thay vì chỉ kiểm tra tên version logic.

## 13. Kiểm tra SNAPSHOT từ repository và consumer

Đường dẫn thư mục snapshot có dạng:

~~~text
https://central.sonatype.com/repository/maven-snapshots/com/example/platform/runtime-api/2.5.0-SNAPSHOT/
~~~

Kiểm tra metadata:

~~~text
maven-metadata.xml
runtime-api-2.5.0-<timestamp>-<buildNumber>.pom
runtime-api-2.5.0-<timestamp>-<buildNumber>.jar
~~~

Tên timestamp/build number là ví dụ; không tự tạo hoặc đổi tên các file này. Repository quản lý mapping từ version logic -SNAPSHOT tới bản cụ thể.

### Maven consumer

Khai báo repository SNAPSHOT:

~~~xml
<repositories>
    <repository>
        <id>central-portal-snapshots</id>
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
    <groupId>com.example.platform</groupId>
    <artifactId>runtime-api</artifactId>
    <version>2.5.0-SNAPSHOT</version>
</dependency>
~~~

Chạy với local repository sạch và cập nhật SNAPSHOT:

~~~bash
rm -rf /tmp/m2-snapshot-smoke
./mvnw -f consumer/pom.xml \
  -Dmaven.repo.local=/tmp/m2-snapshot-smoke \
  -U -B -ntp dependency:tree
~~~

### Gradle consumer

~~~kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example.platform", "runtime-api")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:runtime-api:2.5.0-SNAPSHOT")
}
~~~

Kiểm tra:

~~~bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency runtime-api \
  --configuration runtimeClasspath
~~~

Refresh cache có chủ đích khi cần xác minh bản SNAPSHOT mới. Không bật refresh liên tục trong mọi build vì sẽ làm tăng request mạng.

## 14. Tách hai pipeline và hai acceptance gate

Không dùng cùng một điều kiện “publish task exit code 0” cho cả release và SNAPSHOT.

| Gate | Release acceptance | SNAPSHOT acceptance |
| --- | --- | --- |
| Identity | GAV ổn định, tag/commit được duyệt | GAV có -SNAPSHOT, commit xác định |
| Namespace | Verified, có quyền release | Verified và SNAPSHOTs enabled |
| Endpoint | Portal release workflow | Snapshot repository URL |
| Build evidence | Test, POM, sources/Javadoc, signature/checksum | Test CI, POM, artifact và source revision |
| Portal validation | Phải đạt VALIDATED | Không áp dụng |
| Publish completion | PUBLISHED | Artifact và metadata có thể tải |
| Consumer test | Resolve release từ Maven Central | Resolve SNAPSHOT từ snapshot repository |
| Immutability | Không ghi đè cùng GAV | Có thể cập nhật cùng SNAPSHOT |
| Retention | Release artifact ổn định | Dọn sau 90 ngày |

Nên tách job credentials và trigger:

- Release job chỉ chạy trên tag/release workflow được bảo vệ.
- SNAPSHOT job có thể chạy trên nhánh phát triển được cho phép.
- Không cấp release token cho pull request không tin cậy.
- Dùng secret scope phù hợp; cả hai luồng vẫn dùng Portal token nhưng quyền chạy job phải được giới hạn.
- Release job có approval gate nếu dùng user_managed.
- SNAPSHOT job phải chạy test vì Portal không validation component.

## 15. Bộ kiểm thử migration end-to-end

Thực hiện theo thứ tự để xác nhận cả hai luồng:

### Test A — Release qua plugin tương thích

1. Dùng GAV release thử nghiệm mới.
2. Xác nhận token mới và endpoint compatibility đúng loại plugin.
3. Build, ký, checksum và upload.
4. Close Nexus staging repository hoặc gọi manual upload nếu là Maven-like API.
5. Tìm Portal deployment và lưu deployment ID.
6. Theo dõi validation, sửa lỗi nếu cần.
7. Publish deployment đã VALIDATED.
8. Chờ PUBLISHED và tải file từ Maven Central.

### Test B — Release consumer

1. Tạo consumer project ngoài source checkout.
2. Dùng local Maven repository mới.
3. Resolve dependency theo GAV vừa publish.
4. Xác nhận POM, parent, dependency tree và JAR.
5. Xác minh checksum/chữ ký theo release manifest.

### Test C — SNAPSHOT publish

1. Xác nhận namespace có badge SNAPSHOTs enabled.
2. Dùng version kết thúc bằng -SNAPSHOT.
3. Publish tới snapshot repository URL.
4. Xác nhận metadata và artifact mới xuất hiện.
5. Ghi lại timestamp/build number và commit tạo SNAPSHOT.

### Test D — SNAPSHOT consumer

1. Dùng consumer Maven hoặc Gradle riêng.
2. Chỉ cấu hình snapshot repository cho module thử nghiệm.
3. Dùng cache mới hoặc refresh dependency có chủ đích.
4. Resolve đúng SNAPSHOT.
5. Publish lại cùng version SNAPSHOT với một thay đổi kiểm thử được.
6. Xác nhận metadata trỏ tới bản mới và consumer có thể tải bản mới sau refresh.

### Test E — Negative test

- Thử token OSSRH cũ để xác nhận pipeline không còn phụ thuộc secret cũ; request có thể bị 401.
- Thử release version có hậu tố SNAPSHOT qua release workflow và xác nhận bị từ chối.
- Thử consumer release chỉ dùng Maven Central, không khai báo snapshot repository.
- Kiểm tra pipeline không upload lại GAV release đã PUBLISHED.
- Kiểm tra release không thể pass chỉ vì upload/close command trả exit code 0.

Negative test nên dùng namespace/version thử nghiệm và không làm bẩn tọa độ production. Không cố publish lại một GAV đã phát hành để kiểm tra immutability.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Close thành công nhưng release chưa PUBLISHED | Close chỉ chuyển staging repository lên Portal | Tìm deployment, theo dõi validation và publish theo publishing type |
| Không có deployment sau Maven-like PUT | Thiếu manual upload hoặc khác IP | Gọi manual endpoint sau PUT từ cùng IP; kiểm tra repository key |
| Portal báo FAILED | Bundle không đạt validation | Đọc Validation Results, sửa bundle và tạo deployment mới |
| HTTP 401 | Vẫn dùng OSSRH token hoặc header sai | Thay bằng Central Portal user token và kiểm tra Bearer auth |
| PUBLISHED nhưng consumer resolve lỗi | POM/parent/dependency metadata chưa resolve hoặc đang kiểm tra nhầm repository | Tải POM trực tiếp và dùng local Maven repository mới |
| Release artifact không có source/Javadoc | Plugin không tạo classifier hoặc bundle thiếu file | Kiểm tra build lifecycle/publication và requirements |
| Checksum/chữ ký không khớp | Artifact bị sửa sau ký hoặc bundle không phải bản đã review | Dừng xác nhận, đối chiếu manifest và ký lại bundle mới nếu chưa publish |
| SNAPSHOT bị từ chối | Namespace chưa bật hoặc sai endpoint | Kiểm tra badge và URL snapshot repository |
| SNAPSHOT không có Validation Results | Đang dùng snapshot workflow | Kiểm tra artifact URL và CI test; không chờ validation release |
| Consumer không nhận SNAPSHOT mới | Cache metadata/dependency | Maven dùng -U; Gradle dùng --refresh-dependencies |
| SNAPSHOT cũ biến mất | Đã quá thời hạn cleanup 90 ngày | Publish lại bản thử nghiệm hoặc chuyển sang release nếu đã ổn định |
| Tìm kiếm Central chưa thấy release | Chỉ mục tìm kiếm cập nhật chậm | Kiểm tra repository URL trực tiếp; theo dõi thời gian đồng bộ |

Khi mở ticket hỗ trợ, lưu namespace, GAV, plugin/version, endpoint, deployment ID, thời điểm, errors và log đã che bí mật. Không gửi user token, mật khẩu hoặc private key.

## 17. Checklist nghiệm thu migration

### Release

- [ ] Không còn release endpoint OSSRH cũ.
- [ ] Dùng Central Portal user token.
- [ ] Namespace verified và GAV thuộc namespace.
- [ ] Plugin/API được phân loại đúng.
- [ ] Nexus close hoặc manual upload tạo deployment Portal.
- [ ] Deployment ID được lưu và truy vấn bằng Publisher API.
- [ ] Validation đạt, không còn lỗi.
- [ ] USER_MANAGED đã được publish; AUTOMATIC đã được theo dõi.
- [ ] Deployment đạt PUBLISHED.
- [ ] POM/JAR/classifier tải được từ Maven Central.
- [ ] Checksum và chữ ký khớp artifact đã duyệt.
- [ ] Consumer test chạy với local Maven repository sạch.

### SNAPSHOT

- [ ] Namespace đã bật SNAPSHOTs.
- [ ] Version có hậu tố -SNAPSHOT.
- [ ] Endpoint đúng Central Portal Snapshots.
- [ ] Credentials dùng Portal user token.
- [ ] Maven/Gradle publish task gửi artifact thành công.
- [ ] Snapshot metadata và timestamped artifact có thể tải.
- [ ] Consumer test resolve được từ snapshot repository.
- [ ] Refresh cache cho thấy bản mới khi publish lại.
- [ ] Nhóm hiểu không có component validation và cleanup 90 ngày.
- [ ] Không có dependency production dài hạn vào SNAPSHOT.

## 18. Bài tập thực hành

### Bài tập 1: Nexus close đã thành công

Plugin Nexus Staging báo close thành công. Pipeline đánh dấu release complete mà không kiểm tra Portal.

**Câu hỏi:** Còn thiếu bằng chứng nào?

**Đáp án:** Cần xác nhận deployment đã xuất hiện trong Portal, lưu deployment ID, theo dõi validation và publish đến PUBLISHED. Close trong compatibility workflow chỉ chuyển repository lên Portal.

### Bài tập 2: Maven-like API không tạo deployment

Gradle maven-publish PUT artifact thành công nhưng Deployments tab trống.

**Câu hỏi:** Kiểm tra gì trước?

**Đáp án:** Xác định manual upload đã được gọi chưa và có chạy từ cùng IP với các PUT request không. Nếu chưa, gọi manual upload/defaultRepository hoặc search repository key rồi chuyển.

### Bài tập 3: Release đã PUBLISHED nhưng không resolve

Portal hiển thị PUBLISHED nhưng consumer Maven báo Non-resolvable parent POM.

**Câu hỏi:** Phép thử nào giúp phân biệt cache local và parent chưa publish?

**Đáp án:** Dùng consumer độc lập với -Dmaven.repo.local trỏ tới thư mục mới, tải POM child/parent trực tiếp và chạy dependency:tree. Kiểm tra toàn bộ ancestor chain.

### Bài tập 4: SNAPSHOT không có validation

Nhóm publish SNAPSHOT và không thấy Validation Results.

**Câu hỏi:** Có cần mở ticket vì thiếu validation không?

**Đáp án:** Không. SNAPSHOT không chạy component validation như release. Xác minh namespace enabled, endpoint, metadata/artifact và test CI của nhóm.

### Bài tập 5: Consumer không thấy SNAPSHOT mới

Publisher gửi lại cùng version 2.5.0-SNAPSHOT nhưng Maven consumer vẫn dùng bản cũ.

**Câu hỏi:** Nên kiểm tra và làm gì?

**Đáp án:** Kiểm tra maven-metadata.xml/timestamped artifact và chạy Maven với -U hoặc Gradle với --refresh-dependencies. Không refresh liên tục trong mọi build.

### Bài tập 6: Dùng nhầm token

Release qua compatibility endpoint trả HTTP 401 sau migration.

**Câu hỏi:** Cần xác minh gì?

**Đáp án:** Kiểm tra pipeline còn dùng OSSRH token cũ hay không. Tạo Central Portal user token, cập nhật secret, xác nhận server ID và Bearer header.

### Bài tập 7: Tiêu chí kết thúc hai luồng

Một release đạt VALIDATED nhưng chưa publish; một SNAPSHOT upload thành công và consumer resolve được.

**Câu hỏi:** Luồng nào đã hoàn tất?

**Đáp án:** SNAPSHOT đã đạt tiêu chí publish/consume thử nghiệm nếu metadata và artifact đúng. Release chưa hoàn tất vì VALIDATED chỉ có nghĩa validation đạt; cần publish và xác nhận PUBLISHED, sau đó kiểm tra artifact từ Maven Central.

Migration chỉ được nghiệm thu khi nhóm có thể chứng minh hai kết quả độc lập: **release đi qua Portal validation và kết thúc PUBLISHED, còn SNAPSHOT đi đúng repository riêng và được consumer resolve sau khi namespace bật tính năng**. Giữ hai pipeline, hai acceptance gate và hai cách kiểm tra riêng giúp tránh nhầm một lần upload thành phát hành chính thức hoặc kỳ vọng SNAPSHOT có cùng cam kết với release.

## Tài liệu tham khảo chính thức

- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility workflow, close/manual upload và giới hạn.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload bundle, status, publish và drop.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publish, immutability và deployment UI.
- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — bật namespace, publish/consume SNAPSHOT, không validation và cleanup.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM, sources/Javadoc, checksum và chữ ký.
- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — plugin Maven chính thức và cấu hình publish.

Tài liệu được đối chiếu với hướng dẫn Sonatype hiện hành ngày 30/11/2026. Kiểm tra tài liệu và phiên bản plugin trước khi triển khai vì endpoint, giao diện và giới hạn dịch vụ có thể được cập nhật.
