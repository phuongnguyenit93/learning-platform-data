# Thay thông tin xác thực OSSRH bằng Portal user token

Một dự án từng phát hành thư viện JVM qua OSSRH thường lưu username/password hoặc OSSRH user token trong Maven settings, Gradle properties và secret của CI. Khi chuyển sang Central Publisher Portal, thay một biến môi trường là chưa đủ nếu token, endpoint và plugin đang dùng thuộc các dịch vụ khác nhau.

OSSRH đã kết thúc hoạt động ngày 30/06/2025. Các namespace OSSRH đã được chuyển sang Central Publisher Portal. Tài khoản dùng để đăng nhập Portal có thể vẫn là tài khoản username/password cũ, nhưng thông tin xác thực để publish phải là **Portal user token được tạo trong Portal**. OSSRH token cũ không xác thực được với Portal OSSRH Staging API và có thể trả HTTP 401.

Bài thuộc chương **Chuyển đổi OSSRH**, tập trung vào cách tạo Portal user token, thay credential cũ trong Maven và Gradle, chọn đường publish tương thích hay chuyển thẳng sang Portal, bảo vệ token trong CI và xác minh lần phát hành sau migration.

## 1. Phân biệt ba loại thông tin xác thực

Trước khi thay cấu hình, hãy phân biệt tài khoản Portal, Portal user token và credential OSSRH cũ.

| Loại | Dùng để làm gì? | Có dùng trực tiếp trong build publish hiện tại không? |
|---|---|---|
| Portal account username/password | Đăng nhập Central Publisher Portal và quản lý namespace/tài khoản | Không nên dùng làm publishing credential |
| Portal user token username/password | Xác thực plugin Maven/Gradle hoặc tạo Authorization header cho Portal API | Có |
| OSSRH token cũ | Xác thực với OSSRH/Nexus Staging trước khi dịch vụ đóng | Không; Portal OSSRH Staging API từ chối token cũ bằng HTTP 401 |

Portal user token là một cặp credential riêng được sinh từ trang User Tokens. Khi cấu hình plugin, thường đặt token username vào trường username và token password vào trường password. Không thay hai giá trị này bằng email, mật khẩu đăng nhập Portal hoặc chuỗi Base64.

### 1.1. Tài khoản đăng nhập cũ có thể vẫn được dùng để vào Portal

Publisher OSSRH cũ có thể đăng nhập Central Publisher Portal bằng tài khoản username/password đã dùng trước đây để đăng nhập OSSRH. Việc đăng nhập được không có nghĩa credential đó còn được phép dùng trong Maven/Gradle để publish.

Nếu đăng nhập thành công nhưng không nhìn thấy namespace cũ, hãy kiểm tra tài khoản/organization và liên hệ Central Support để khôi phục quyền publish. Không giải quyết vấn đề thiếu namespace bằng cách tạo một namespace mới có tên gần giống; việc đó có thể làm sai quyền sở hữu và định danh GAV.

### 1.2. OSSRH đã đóng, nhưng vẫn có dịch vụ tương thích

Tên **OSSRH Staging API** dễ gây nhầm lẫn. Đây là dịch vụ tương thích do Central Publisher Portal cung cấp để chuyển một phần API Nexus Repository Manager 2 cũ sang Portal. Nó không phải máy chủ OSSRH cũ và không làm OSSRH hoạt động trở lại.

Vì vậy, có hai hướng migration:

- Giữ plugin cũ trong thời gian chuyển tiếp và đổi endpoint sang Portal OSSRH Staging API, đồng thời thay OSSRH token bằng Portal user token.
- Chuyển sang cơ chế publish trực tiếp của Central Publisher Portal, ví dụ Central Publishing Maven Plugin, upload bundle hoặc Publisher API.

Không trộn endpoint của OSSRH cũ, endpoint compatibility và endpoint Portal trực tiếp trong cùng một cấu hình.

## 2. Tạo Portal user token

Token được tạo từ Central Publisher Portal. Thực hiện bằng tài khoản có quyền publish namespace của dự án.

1. Đăng nhập tại [Central Publisher Portal](https://central.sonatype.com/).
2. Mở trang User Tokens tại https://central.sonatype.com/usertoken.
3. Chọn **Generate User Token**.
4. Nhập tên hiển thị để nhận biết mục đích, ví dụ `order-client-release-ci`.
5. Chọn thời hạn hết hạn phù hợp với chính sách vận hành.
6. Tạo token và lưu lại cả token username lẫn token password vào secret manager.

Portal chỉ hiển thị credential khi tạo token; sau khi đóng hộp thoại, bạn không thể xem lại cặp giá trị đó. Nếu thất lạc, hãy tạo token mới thay vì tìm token trong log hoặc file cấu hình cũ.

### 2.1. Đặt tên và thời hạn token có chủ đích

Tên token nên cho biết hệ thống sử dụng và mục đích, chẳng hạn:

- `library-release-github-actions`;
- `company-maven-release`;
- `gradle-publisher-prod`.

Nếu tổ chức có nhiều repository hoặc môi trường, nên tạo token riêng theo publisher/CI pipeline khi chính sách token và quyền namespace cho phép. Điều này giúp thu hồi một token mà không làm gián đoạn tất cả dự án.

Chọn expiration để phù hợp chu kỳ rotation. Token có thời hạn ngắn hơn giúp giới hạn thời gian credential bị lộ, nhưng pipeline phải có quy trình thay token trước khi hết hạn. Không chọn ngày hết hạn mà không có người chịu trách nhiệm theo dõi.

### 2.2. Lưu token ngay sau khi tạo

Lưu cặp credential vào secret manager hoặc vùng lưu trữ bí mật được kiểm soát. Không:

- commit token vào Git;
- ghi token vào pom.xml, build.gradle hoặc gradle.properties trong repository;
- gửi token qua issue, chat, email hoặc pull request;
- lưu trong artifact hoặc cache CI;
- chụp ảnh màn hình hộp thoại token để chia sẻ;
- in token hoặc giá trị Base64 của token vào log.

Base64 chỉ là encoding, không phải mã hóa. Nếu ai đó có chuỗi Base64 của cặp token, họ có thể giải mã lại credential.

## 3. Thay credential trong Maven settings.xml

Với Maven, plugin publish lấy credential từ phần server trong settings.xml. Server ID phải khớp với ID mà plugin sử dụng.

Ví dụ khi dùng Central Publishing Maven Plugin trực tiếp:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Trong ví dụ này:

- CENTRAL_TOKEN_USERNAME là token username do Portal sinh.
- CENTRAL_TOKEN_PASSWORD là token password do Portal sinh.
- central phải khớp với publishingServerId trong plugin. Nếu không khai báo publishingServerId, plugin hiện hành mặc định dùng ID central.

Không đặt literal token vào file settings được commit. File settings có thể nằm trong user home của developer hoặc được tạo tạm trong CI từ secret manager.

### 3.1. Cấu hình Central Publishing Maven Plugin

Cơ chế publish trực tiếp qua Portal dùng plugin org.sonatype.central:central-publishing-maven-plugin. Cấu hình tối thiểu minh họa:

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
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

0.12.0 là phiên bản ví dụ theo tài liệu plugin hiện hành tại thời điểm biên soạn. Hãy pin một phiên bản cụ thể đã được kiểm thử với Maven/JDK của dự án và đọc release notes trước khi nâng cấp.

Khi chạy mvn deploy, plugin tạo deployment bundle và gửi lên Portal để validation. Với autoPublish=false, deployment thường chờ publisher review và bấm Publish trên Portal. Chỉ bật autoPublish=true khi release gate và quy trình phê duyệt của dự án đã được kiểm tra.

### 3.2. Nếu vẫn dùng Nexus Staging Maven Plugin qua compatibility API

Nếu dự án chưa chuyển plugin và đang dùng org.sonatype.plugins:nexus-staging-maven-plugin, có thể dùng Portal OSSRH Staging API trong giai đoạn chuyển tiếp. Khi đó, giữ server ID mà plugin tham chiếu, ví dụ ossrh, nhưng thay endpoint và credential.

Ví dụ cấu hình plugin:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>1.7.0</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>ossrh</serverId>
        <nexusUrl>https://ossrh-staging-api.central.sonatype.com/service/local/</nexusUrl>
    </configuration>
</plugin>
~~~

Đây là cấu hình minh họa cho plugin tương thích. Hãy kiểm tra phiên bản plugin đang dùng và các tính năng cụ thể mà dự án cần. Trong settings.xml, ID ossrh vẫn phải khớp với serverId của plugin:

~~~xml
<settings>
    <servers>
        <server>
            <id>ossrh</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Điểm thay đổi là giá trị credential và URL server. Giữ ID ossrh trong cấu hình plugin không có nghĩa credential vẫn là OSSRH token; cặp giá trị phải là Portal user token.

### 3.3. Không nhầm ID server với token username

server.id là tên liên kết giữa Maven settings và plugin. Nó không phải token username, namespace hoặc groupId.

Ví dụ, nếu plugin có publishingServerId là central, settings phải chứa server có ID central. Nếu plugin cũ có serverId là ossrh, settings phải có server ID ossrh, kể cả khi username/password bên trong đã được thay bằng Portal token.

## 4. Thay credential trong Gradle

Gradle Nexus Publish Plugin thường lấy credential từ project properties sonatypeUsername và sonatypePassword. Có thể cung cấp qua environment variables theo quy ước ORG_GRADLE_PROJECT_...:

~~~bash
export ORG_GRADLE_PROJECT_sonatypeUsername="$CENTRAL_TOKEN_USERNAME"
export ORG_GRADLE_PROJECT_sonatypePassword="$CENTRAL_TOKEN_PASSWORD"
~~~

Trên PowerShell:

~~~powershell
$env:ORG_GRADLE_PROJECT_sonatypeUsername = $env:CENTRAL_TOKEN_USERNAME
$env:ORG_GRADLE_PROJECT_sonatypePassword = $env:CENTRAL_TOKEN_PASSWORD
~~~

Các biến nguồn CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD phải được cấp từ secret manager hoặc CI protected variables. Không ghi chúng thành giá trị cố định trong project gradle.properties.

### 4.1. Cập nhật endpoint của Gradle Nexus Publish Plugin

Nếu tiếp tục dùng io.github.gradle-nexus.publish-plugin qua Portal OSSRH Staging API, cấu hình repository cần trỏ đến URL compatibility:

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

Tên property sonatypeUsername và sonatypePassword là quy ước mà plugin này tìm kiếm. Plugin khác có thể dùng tên property khác; đọc tài liệu đúng plugin version trước khi thay biến.

Sau khi cấu hình endpoint và Portal token, các task close/release của plugin tương thích sẽ chuyển staging repository lên Portal theo quy trình của dịch vụ. Theo dõi deployment trên Central Publisher Portal để xác nhận trạng thái.

### 4.2. Gradle maven-publish thuần cần bước chuyển deployment

Gradle maven-publish chỉ gửi các file bằng những request PUT theo Maven repository layout. Nó không tự mô tả ranh giới giữa hai deployment. Khi dùng Portal OSSRH Staging API, cần dùng endpoint compatibility và bổ sung bước manual upload để đưa repository đã nhận file vào Portal.

Ví dụ khai báo repository:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.environmentVariable("CENTRAL_TOKEN_USERNAME").orNull
                password = providers.environmentVariable("CENTRAL_TOKEN_PASSWORD").orNull
            }
        }
    }
}
~~~

Sau khi mọi artifact của một release đã upload xong, CI phải gọi POST /manual/upload/defaultRepository/<namespace> từ cùng IP đã upload các file. <namespace> là namespace hiển thị trong Central Publisher Portal, không phải tên deployment tùy ý. Nếu bỏ bước này, các file có thể nằm trong compatibility service mà chưa xuất hiện trong danh sách Deployments của Portal.

Nếu không muốn tự quản lý manual endpoint và ranh giới upload, cân nhắc dùng plugin hỗ trợ staging API hoặc chuyển sang giải pháp publish trực tiếp Portal.

## 5. Dùng Portal user token với Publisher API

Khi gọi Publisher API trực tiếp, token được gửi trong HTTP Authorization header. API yêu cầu Base64 encoding của hai giá trị token nối bằng dấu hai chấm:

~~~text
tokenUsername:tokenPassword
~~~

Sau đó dùng header dạng:

~~~text
Authorization: Bearer <base64(tokenUsername:tokenPassword)>
~~~

Ví dụ minh họa với giá trị giả:

~~~bash
printf '%s' 'example_username:example_password' | base64
~~~

Không dùng ví dụ này với credential thật trong tài liệu, log hoặc shell history. Khi chạy thật, lấy hai giá trị từ secret manager và tránh bật shell tracing. Base64 không bảo vệ bí mật; nó chỉ chuyển dữ liệu sang dạng biểu diễn khác.

### 5.1. Ưu tiên Bearer authorization

Portal API tài liệu hóa header chuẩn Bearer. Dịch vụ compatibility cũng yêu cầu Bearer token cho các manual endpoint. Có một scheme UserToken không chuẩn được hỗ trợ vì tương thích, nhưng tài liệu khuyến nghị dùng Bearer; không thiết kế tích hợp mới dựa vào scheme cũ.

### 5.2. Plugin và API nhận credential theo hai hình thức khác nhau

Đây là khác biệt quan trọng:

| Cách tích hợp | Giá trị truyền |
|---|---|
| Maven/Gradle plugin dùng repository credentials | Token username và token password ở hai trường riêng |
| Publisher API hoặc manual endpoint | Một Base64 string từ tokenUsername:tokenPassword, đặt sau Bearer |

Không dán chuỗi Base64 vào trường username hoặc password của Maven/Gradle. Không gửi cặp username/password tách rời trong Authorization header nếu endpoint yêu cầu Bearer token.

## 6. Chọn đường migration phù hợp

Không phải mọi dự án phải thay plugin cùng lúc. Chọn đường chuyển đổi dựa trên plugin, mức độ thay đổi build và khả năng kiểm soát CI.

| Đường đi | Thay đổi chính | Khi phù hợp |
|---|---|---|
| Portal OSSRH Staging API | Thay token, đổi URL compatibility, giữ phần lớn plugin Nexus staging | Muốn giảm thay đổi ban đầu hoặc plugin hiện tại đã được kiểm thử tương thích |
| Central Publishing Maven Plugin | Dùng plugin Portal trực tiếp, server ID và Portal token | Dự án Maven muốn dùng cơ chế Portal được Sonatype hỗ trợ |
| Portal Publisher API / upload bundle | Tự tạo bundle, upload và theo dõi deployment | Pipeline cần kiểm soát chi tiết hoặc đã có công cụ release riêng |
| Gradle community plugin hỗ trợ Portal | Thay plugin/cấu hình theo tài liệu plugin | Dự án Gradle muốn publish trực tiếp qua Portal |

Portal OSSRH Staging API là lớp tương thích một phần với Nexus Repository Manager 2 Staging API. Nó giúp các plugin cũ tiếp tục hoạt động trong giới hạn được hỗ trợ, nhưng không phải bản sao đầy đủ của OSSRH.

### 6.1. Khi nào nên chuyển thẳng sang Portal?

Nếu dự án Maven có thể cập nhật plugin và release pipeline, Central Publishing Maven Plugin là đường tích hợp trực tiếp được Sonatype tài liệu hóa. Cách này loại bỏ sự phụ thuộc vào các giả định staging cũ và dùng deployment bundle của Portal.

Với Gradle, tài liệu Sonatype hiện chưa cung cấp plugin Gradle chính thức cho Portal. Có thể dùng OSSRH Staging API với plugin cũ hoặc chọn community plugin có hỗ trợ Portal. Kiểm tra trạng thái duy trì, phiên bản, issue và phạm vi hỗ trợ của plugin trước khi đưa vào release pipeline.

### 6.2. Không trộn hai đường publish trong cùng một release

Không chạy đồng thời Central Publishing Maven Plugin và Nexus Staging Plugin cho cùng publication nếu không có thiết kế rõ ràng. Điều đó có thể gửi hai deployment hoặc tạo kết quả khác nhau giữa Portal trực tiếp và compatibility service.

Chọn một cơ chế upload cho mỗi release pipeline. Sau upload, theo dõi deployment ở Portal và chỉ công bố sau khi validation thành công.

## 7. Cập nhật CI/CD secrets

Sau khi tạo Portal token, thay secret trong CI. Không dùng tên biến cũ để giữ lại giá trị OSSRH cũ; hãy đổi cả tên hoặc ít nhất cập nhật nội dung và tài liệu để tránh nhầm lẫn.

Ví dụ GitHub Actions:

~~~yaml
- name: Publish to Maven Central
  run: ./mvnw --batch-mode -Prelease deploy
  env:
    CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
    CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
~~~

Trong settings.xml được dùng bởi Maven, các biến môi trường này được tham chiếu như ví dụ ở phần trước. Nếu dùng Gradle, map chúng sang project properties mà plugin yêu cầu.

Ví dụ GitLab CI:

~~~yaml
publish:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./mvnw --batch-mode -Prelease deploy
~~~

Trong GitLab, tạo CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD dưới dạng protected CI/CD variables. Giới hạn chúng cho protected tag/branch và chỉ để publish job sử dụng. Job kiểm tra pull request không cần Central token.

### 7.1. Thay token theo thứ tự có kiểm soát

Một quy trình rotation an toàn:

1. Tạo Portal user token mới.
2. Lưu token mới vào secret manager.
3. Cập nhật môi trường test hoặc pipeline release được bảo vệ.
4. Kiểm tra cấu hình server ID, tên biến và endpoint.
5. Chạy build/package và review bundle trước khi thực hiện publish thật.
6. Thực hiện một release có kiểm soát và xác nhận deployment xuất hiện trong Portal.
7. Thu hồi token cũ sau khi xác nhận không còn job nào dùng nó.

Nếu token cũ đã bị lộ, thu hồi ngay và chấp nhận cần cập nhật các pipeline đang dùng nó. Không giữ token bị lộ chỉ để duy trì khả năng rollback.

### 7.2. Không đưa secret vào artifact/cache

Không cache Maven settings chứa token, Gradle properties có token, GPG keyring hoặc thư mục home của release runner. Không upload các file đó làm CI artifact. Cache dependency có thể được dùng riêng, nhưng phải tách khỏi credential.

## 8. Kiểm chứng migration trước lần publish thật

Một migration chỉ hoàn tất khi build sử dụng Portal token và gửi deployment đến đúng dịch vụ. Việc thay biến môi trường nhưng giữ endpoint OSSRH cũ không chứng minh tích hợp đã chuyển đổi.

Kiểm tra lần lượt:

- Portal account nhìn thấy namespace cần phát hành.
- Token được tạo từ trang User Tokens và còn hiệu lực.
- Maven server ID khớp publishingServerId hoặc serverId.
- Gradle property names đúng với plugin đang dùng.
- Endpoint không còn là oss.sonatype.org hoặc s01.oss.sonatype.org.
- Compatibility API được cấu hình đúng URL và có bước manual upload nếu dùng Maven-like plugin.
- Central Publishing Maven Plugin tạo bundle và gửi deployment đến Portal.
- POM, JAR, sources/Javadoc, checksum và chữ ký đã được kiểm tra.
- Deployment xuất hiện trong Portal và đi đến trạng thái mong đợi.

Không dùng mvn deploy trên tag release thật chỉ để thử xem token có đúng hay không. Hãy review cấu hình, tạo bundle cục bộ nếu plugin hỗ trợ, xác nhận GAV và file trước khi cấp quyền publish cho job release.

### 8.1. Hiểu đúng kết quả BUILD SUCCESS

Với Central Publishing Maven Plugin, mvn deploy có thể kết thúc thành công sau khi bundle được upload và validation hoàn tất, trong khi deployment vẫn chờ người dùng bấm Publish. Vì vậy:

- BUILD SUCCESS không nhất thiết đồng nghĩa artifact đã xuất hiện trên Maven Central.
- VALIDATED có nghĩa bundle đã qua validation, chưa chắc đã được publish.
- PUBLISHED mới là trạng thái xác nhận Portal đã công bố deployment.

Sau publish, kiểm tra GAV trên repository public và chạy consumer verification độc lập.

## 9. Lỗi thường gặp sau khi thay credential

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP 401 từ OSSRH Staging API | Vẫn dùng OSSRH token cũ hoặc dùng account password thay Portal token | Tạo Portal user token mới và cập nhật cặp username/password |
| HTTP 401 từ Publisher API | Base64 sai, thiếu dấu :, token hết hạn/đã thu hồi hoặc header sai | Tạo lại chuỗi từ token pair, dùng Bearer, kiểm tra secret |
| HTTP 403 | Tài khoản không có quyền với namespace hoặc token không thuộc publisher có quyền | Kiểm tra namespace/organization và quyền publish |
| Maven báo không tìm thấy server credentials | server.id không khớp serverId/publishingServerId | Đồng bộ ID trong plugin và settings.xml |
| Maven vẫn gọi s01.oss.sonatype.org | nexusUrl hoặc distributionManagement còn endpoint cũ | Cập nhật endpoint sang compatibility API hoặc plugin Portal trực tiếp |
| Gradle không nhận token | Tên project property sai hoặc environment variable không được export | Dùng đúng property names của plugin và kiểm tra job environment |
| Upload thành công nhưng Portal không thấy deployment | Gradle maven-publish chưa gọi manual upload endpoint | Gọi POST /manual/upload/defaultRepository/<namespace> sau khi upload, từ cùng IP |
| Deployment ở compatibility service không được chuyển | Staging repository chưa được close hoặc manual upload | Kiểm tra workflow close/manual endpoint và trạng thái repository |
| Portal hiển thị namespace thiếu | Tài khoản đăng nhập chưa được cấp quyền namespace | Liên hệ Central Support để khôi phục quyền |
| Plugin cũ báo lỗi endpoint/operation | Plugin gọi API Nexus 2 không nằm trong subset được hỗ trợ | Kiểm tra compatibility matrix, nâng plugin hoặc chuyển sang Portal API trực tiếp |

### 9.1. Đọc lỗi theo lớp xác thực

- **401 Unauthorized:** thường là credential không hợp lệ, token sai loại, hết hạn hoặc header không đúng.
- **403 Forbidden:** xác thực có thể đã qua nhưng publisher không có quyền thao tác namespace/resource.
- **404 Not Found:** có thể đang gọi sai endpoint, sai đường dẫn hoặc dịch vụ không còn tồn tại.
- **BUILD SUCCESS nhưng không có deployment:** kiểm tra quy trình upload/close/manual transfer, không chỉ credential.

Không thử lại liên tục với cùng token khi gặp 401. Kiểm tra loại token, server ID và endpoint trước; retry không sửa được credential sai.

## 10. Các điểm cần chú ý khi dùng OSSRH Staging API

Compatibility service hỗ trợ một phần API Nexus Repository Manager 2, nên có những khác biệt vận hành so với OSSRH trước đây.

### 10.1. Repository của Maven-like API được phân biệt theo IP

Với plugin chỉ gửi PUT đến Maven repository layout, service không nhận được tín hiệu rõ ràng khi một deployment kết thúc và deployment tiếp theo bắt đầu. Dịch vụ compatibility hiện phân biệt nhóm request theo IP client.

Vì vậy, nên gửi tất cả artifact của một release từ cùng một CI job/egress IP. Không chia upload của cùng một deployment ra nhiều runner hoặc nhiều IP khác nhau.

### 10.2. Manual upload phải dùng namespace đúng

Với Maven-like API, sau khi upload xong các file, CI gọi:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/service/local/manual/upload/defaultRepository/<namespace>
~~~

<namespace> phải là namespace đã được cấp quyền và hiển thị trong Central Publisher Portal. Theo tài liệu Sonatype, request cần thực hiện từ cùng IP đã gửi các file trước đó.

Nếu dùng API tìm staging repository thay thế, có thể truy vấn manual search endpoint rồi gọi upload hoặc drop theo repository key. Không dùng repository key của OSSRH cũ cho Portal deployment.

### 10.3. Staging API và Portal là hai dịch vụ khác nhau

Drop một repository trong compatibility service không có nghĩa deployment đã được drop trong Portal, và ngược lại. Sau khi repository được upload sang Portal, quản lý trạng thái tiếp tục theo deployment của Portal.

Lưu deployment ID trả về và dùng Portal Publisher API để theo dõi nếu quy trình cần kiểm tra trạng thái tự động.

## 11. Checklist migration

**Tài khoản và token**

- [ ] Đăng nhập được Central Publisher Portal.
- [ ] Namespace cũ hiển thị và tài khoản có quyền publish.
- [ ] Đã tạo Portal user token riêng.
- [ ] Đã lưu token username/password vào secret manager.
- [ ] Đã ghi nhận expiration và người chịu trách nhiệm rotation.
- [ ] Không còn job dùng OSSRH token cũ.

**Cấu hình Maven/Gradle**

- [ ] Maven server.id khớp publishingServerId hoặc serverId.
- [ ] Settings dùng Portal token qua environment variables.
- [ ] Gradle property names khớp plugin.
- [ ] Endpoint cũ đã được thay bằng Portal compatibility URL hoặc Portal direct route.
- [ ] Maven-like Gradle publish có manual upload endpoint nếu dùng compatibility API.
- [ ] Không chạy đồng thời hai cơ chế publish cho cùng release.

**CI/CD và release**

- [ ] Secret chỉ được cấp cho protected release job.
- [ ] Không commit hoặc cache token.
- [ ] Runner release có cùng egress IP trong một compatibility upload.
- [ ] POM, GAV, artifact, checksum và chữ ký đã được kiểm tra.
- [ ] Deployment xuất hiện trên Central Publisher Portal.
- [ ] Đã xác nhận trạng thái PUBLISHED và consumer resolve được artifact.
- [ ] Token cũ được thu hồi sau migration hoặc ngay khi có dấu hiệu lộ.

## 12. Bài tập thực hành

Một dự án Java trước đây publish bằng nexus-staging-maven-plugin. Trong settings.xml, dự án có server ID ossrh với username/password cũ. POM trỏ nexusUrl tới https://s01.oss.sonatype.org/. CI dùng secret OSSRH_USERNAME và OSSRH_PASSWORD. Sau khi chuyển sang Portal, publish trả HTTP 401.

Hãy xác định:

1. Vì sao đăng nhập Central Portal bằng tài khoản cũ thành công nhưng publish vẫn thất bại?
2. Portal user token được tạo ở đâu và cần lưu những giá trị nào?
3. Có cần đổi server ID ossrh trong mọi trường hợp không?
4. Endpoint compatibility mới là gì?
5. Nếu dùng Central Publishing Maven Plugin trực tiếp, server ID nào cần khớp trong settings?
6. Vì sao không được dùng Portal account password thay token?
7. Nếu dự án dùng Gradle maven-publish thuần, cần bổ sung bước nào để deployment xuất hiện trên Portal?

**Gợi ý:** Account login và publishing token là hai credential khác nhau. Tạo Portal user token, thay username/password trong secret store, giữ server ID nếu plugin vẫn tham chiếu ossrh, cập nhật nexusUrl sang ossrh-staging-api.central.sonatype.com/service/local/. Nếu chuyển sang plugin Maven Portal, dùng publishingServerId khớp server ID trong settings. Với Gradle maven-publish, gọi manual upload endpoint sau khi gửi đủ artifact.

Migration hoàn tất khi build không còn dùng credential hoặc endpoint OSSRH cũ, Portal user token được cấp đúng phạm vi, plugin lấy đúng cặp username/password và deployment xuất hiện trong Central Publisher Portal. **Hãy thay token và endpoint cùng lúc, xác minh server ID theo plugin, rồi theo dõi deployment đến PUBLISHED trước khi coi lần phát hành đầu tiên sau migration là thành công.**

## Tài liệu tham khảo chính thức

- [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) — ngày đóng OSSRH, chuyển namespace và các hướng migration.
- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — tạo token, đặt tên/thời hạn và lưu credential.
- [Publish via the Central Publisher Portal Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — plugin Maven trực tiếp, server ID và settings.xml.
- [Publish via the OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — endpoint tương thích, xác thực Portal token và manual upload.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — Bearer authentication và API quản lý deployment.
- [Publish via Gradle](https://central.sonatype.org/publish/publish-gradle/) — tình trạng hỗ trợ Gradle và các lựa chọn migration.
- [Central Support](https://central.sonatype.org/pages/support/) — hỗ trợ khi namespace hoặc quyền publish không được chuyển đúng.
