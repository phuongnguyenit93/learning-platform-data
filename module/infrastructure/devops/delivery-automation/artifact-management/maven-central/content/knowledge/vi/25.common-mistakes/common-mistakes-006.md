# Dùng hướng dẫn OSSRH cũ như quy trình Portal hiện hành

Nhiều bài hướng dẫn Maven Central trên Internet vẫn mô tả quy trình cũ: tạo ticket tại issues.sonatype.org, cấu hình tài khoản OSSRH, deploy lên oss.sonatype.org hoặc s01.oss.sonatype.org, tạo staging repository rồi chạy các bước close và release. Đây là quy trình của **OSSRH (Nexus Repository Manager 2)**. Dịch vụ OSSRH đã kết thúc vòng đời và ngừng hoạt động từ ngày **30-06-2025**.

Quy trình phát hành hiện hành dùng **Central Publisher Portal** tại central.sonatype.com. Portal quản lý namespace, quyền publisher, user token, deployment bundle, validation và publish. Vì thế, sao chép nguyên cấu hình từ một bài OSSRH cũ có thể dẫn tới endpoint không còn hoạt động, token bị từ chối, plugin không tạo deployment hiển thị trong Portal hoặc pipeline báo thành công nhưng component chưa được phát hành.

Có một ngoại lệ cần phân biệt: Sonatype vẫn cung cấp **Portal OSSRH Staging API** như một lớp tương thích cho một số plugin cũ. Đây là dịch vụ mới chuyển tiếp một phần API Nexus 2 sang Portal, không phải OSSRH cũ được mở lại. Lớp tương thích này cần Portal user token và URL mới; một số plugin kiểu Maven cần thêm thao tác thủ công để deployment xuất hiện trong Portal.

Bài học thuộc chương **Sai lầm thường gặp** trong module quản lý artifact Maven Central. Module hướng dẫn định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành. Bài này giúp nhận ra dấu hiệu của hướng dẫn lỗi thời, lựa chọn luồng migration phù hợp và kiểm tra release theo trạng thái thực tế của Central Publisher Portal.

Sau bài học, bạn có thể:

- Nhận diện endpoint, plugin, token và thao tác thuộc quy trình OSSRH đã ngừng hoạt động.
- Phân biệt OSSRH cũ với Portal OSSRH Staging API tương thích.
- Đăng nhập Central Publisher Portal và kiểm tra namespace đã được chuyển quyền.
- Đăng ký và xác minh namespace theo DNS hoặc code hosting.
- Tạo Portal user token và thay credentials cũ trong build/CI.
- Chuyển Maven sang Central Publishing Maven Plugin.
- Chọn tích hợp Gradle phù hợp, hiểu giới hạn của plugin cộng đồng và API tương thích.
- Phân biệt upload, validation, publish và trạng thái PUBLISHED.
- Lập checklist migration để tránh deploy nhầm endpoint hoặc tái sử dụng cấu hình cũ.

## 1. Nhận diện dấu hiệu của hướng dẫn OSSRH cũ

Một hướng dẫn có thể đã lỗi thời nếu yêu cầu một hoặc nhiều thao tác sau:

- Mở ticket đăng ký namespace tại issues.sonatype.org.
- Dùng JIRA key dạng OSSRH-xxxxx làm verification record cho quy trình đăng ký mới.
- Cấu hình server URL là https://oss.sonatype.org hoặc https://s01.oss.sonatype.org.
- Dùng OSSRH username/password hoặc OSSRH user token trong publishing plugin.
- Cấu hình nexus-staging-maven-plugin để tạo staging repository trên Nexus 2.
- Chạy các goal close/release/drop trên staging repository cũ.
- Trông chờ giao diện Nexus Staging Repository Manager để đóng và promote release.
- Dùng cấu hình Maven/Gradle từ bài viết không nhắc Central Publisher Portal, deployment bundle hoặc Portal user token.

Những thuật ngữ này vẫn có thể xuất hiện trong tài liệu migration, bởi Portal OSSRH Staging API cố ý giữ một phần giao diện tương thích Nexus 2. Hãy kiểm tra URL và token thực tế trước khi kết luận plugin đang nói về hệ thống nào.

Sonatype xác nhận OSSRH đã EOL và shutdown từ 30-06-2025. Tài khoản OSSRH cũ đăng nhập Central Publisher Portal bằng cùng tài khoản username/password; nếu thiếu namespace đã từng được cấp, cần liên hệ Central Support để kiểm tra quyền. Xem [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) và [thông báo OSSRH EOL](https://central.sonatype.org/news/20250326_ossrh_sunset/).

## 2. OSSRH cũ và Central Publisher Portal khác nhau ở đâu?

| Thành phần | Quy trình OSSRH/Nexus 2 cũ | Central Publisher Portal hiện hành |
| --- | --- | --- |
| Dịch vụ phát hành | OSSRH server trên Nexus Repository Manager 2 | Central Publisher Portal |
| Giao diện | Nexus Staging Repository Manager | central.sonatype.com |
| Đăng ký namespace | Quy trình ticket/hỗ trợ kiểu cũ | Namespace request và verification trong Portal |
| Bằng chứng sở hữu | Ticket key, DNS/SCM theo hướng dẫn cũ | Verification Key trong Portal, DNS TXT hoặc code-hosting proof |
| Xác thực build | OSSRH credentials/token | Portal user token |
| Endpoint | oss.sonatype.org hoặc s01.oss.sonatype.org | Portal Maven plugin/API hoặc OSSRH Staging API compatibility endpoint |
| Maven integration | nexus-staging-maven-plugin và legacy deploy setup | central-publishing-maven-plugin |
| Gradle integration | gradle-nexus/publish-plugin hoặc Maven-like PUT workflow tới OSSRH | Tích hợp Portal trực tiếp qua giải pháp được đánh giá, hoặc OSSRH Staging API |
| Quản lý release | Staging repository, close, release/promote | Deployment, validation, publish |
| Kết quả cuối | Release được promote khỏi OSSRH staging | Deployment đạt PUBLISHED và có trên Maven Central |

OSSRH cũ và Portal không phải hai tên gọi cho cùng một endpoint. Plugin vẫn có thể giữ tên nexus-staging hoặc gradle-nexus vì chúng được dùng với lớp tương thích; tên plugin không chứng minh nó đang kết nối tới OSSRH server cũ.

Cũng cần phân biệt namespace với groupId. Namespace là phạm vi quyền xuất bản gắn với publisher/domain hoặc source hosting. GroupId là một phần tọa độ artifact. Trước khi publish, groupId của artifact phải thuộc namespace mà tài khoản được cấp quyền.

Nguồn: [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) và [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/).

## 3. Những phần của hướng dẫn cũ cần bỏ hoặc thay thế

| Hướng dẫn cũ | Vấn đề hiện tại | Thay bằng |
| --- | --- | --- |
| Đăng ký tại issues.sonatype.org | JIRA intake cũ đã bị decommission | Tạo tài khoản và namespace trong Central Publisher Portal |
| Tạo OSSRH staging profile | Không còn là cách quản lý namespace của Portal | Kiểm tra namespace và publisher access trong Portal |
| Upload tới oss.sonatype.org hoặc s01.oss.sonatype.org | OSSRH đã shutdown | Portal Maven plugin/API hoặc compatibility endpoint được Sonatype chỉ định |
| OSSRH user token | Không dùng được với Portal; request có thể trả 401 | Tạo Portal user token |
| nexus-staging-maven-plugin tới OSSRH | Plugin vẫn nhắm vào API cũ nếu giữ nguyên URL | Dùng central-publishing-maven-plugin hoặc chuyển endpoint sang OSSRH Staging API nếu cần tương thích |
| Close staging repository | Không phải trạng thái validation của Portal | Theo dõi deployment state VALIDATING/VALIDATED |
| Release staging repository | Không phải thao tác publish Portal | Publish deployment trong Portal hoặc dùng AUTOMATIC |
| Chờ Nexus staging repository biến mất | Không phải bằng chứng Portal đã publish | Xác nhận deployment state PUBLISHED và kiểm tra artifact trên Central |

Các tài liệu cũ có thể còn đúng về một số yêu cầu artifact như POM, sources/Javadoc, GPG/PGP signature và checksum. Không nên bỏ các yêu cầu này chỉ vì tài liệu có nhắc OSSRH. Hãy đối chiếu chúng với yêu cầu publication hiện hành của Central.

## 4. Đăng nhập Portal và kiểm tra namespace đã chuyển quyền

OSSRH Sunset hướng dẫn publisher cũ đăng nhập central.sonatype.com bằng cùng tài khoản username/password đã dùng cho OSSRH. Sau khi đăng nhập:

1. Mở menu tài khoản ở góc trên bên phải.
2. Chọn View Namespaces.
3. Kiểm tra danh sách namespace của tài khoản/organization.
4. Đối chiếu groupId prefix của các artifact đang phát hành với namespace tương ứng.
5. Kiểm tra publisher users có quyền phát hành.
6. Nếu namespace cũ không hiển thị, xác minh đang dùng đúng tài khoản đã sở hữu namespace trước đây.
7. Nếu vẫn thiếu namespace hoặc không có quyền publish, liên hệ Central Support tại central-support@sonatype.com và cung cấp namespace cùng tài khoản cần kiểm tra.

Không tạo namespace mới chỉ vì không thấy namespace cũ. Namespace có thể đã gắn với tài khoản khác, đã được đăng ký theo luồng OSSRH hoặc cần Sonatype khôi phục quyền. Tạo namespace trùng có thể gây nhầm lẫn quyền sở hữu và groupId.

Sonatype thông báo các OSSRH namespaces đã được chuyển sang Central Publisher Portal. Tài liệu namespace cũng hướng dẫn kiểm tra khu vực Central Portal Namespaces và OSSRH Namespaces; nếu namespace dự kiến không có, hãy kiểm tra tài khoản trước rồi mới yêu cầu hỗ trợ. Nguồn: [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) và [Register a Namespace — Existing OSSRH Namespaces](https://central.sonatype.org/register/namespace/).

## 5. Đăng ký namespace mới theo quy trình Portal

Đối với publisher mới, namespace được đăng ký trong Central Publisher Portal. Một namespace thường dựa trên domain hoặc code-hosting account:

| Quyền sở hữu | Ví dụ namespace |
| --- | --- |
| Domain example.com | com.example |
| Domain springframework.org | org.springframework |
| GitHub user myusername | io.github.myusername |
| GitLab user myusername | io.gitlab.myusername |
| Gitee user myusername | io.gitee.myusername |
| Bitbucket user myusername | io.bitbucket.myusername |

Các bước cơ bản:

1. Tạo hoặc đăng nhập tài khoản tại central.sonatype.com.
2. Mở View Namespaces trong menu tài khoản.
3. Chọn Add Namespace và nhập namespace theo domain hoặc code-hosting identity.
4. Portal tạo request ở trạng thái Unverified.
5. Mở Verify Namespace để xem Verification Key.
6. Thực hiện bước chứng minh quyền sở hữu theo loại namespace.
7. Chỉ xác nhận verification sau khi DNS TXT record hoặc repository proof đã sẵn sàng.
8. Chờ trạng thái chuyển thành Verified.

### Xác minh bằng DNS TXT

Nếu groupId bắt đầu từ domain do tổ chức sở hữu, Portal cung cấp Verification Key. Tạo DNS TXT record với giá trị chính xác này tại domain tương ứng.

Ví dụ, namespace com.example được kiểm tra ở domain example.com. Sonatype cảnh báo không đặt record nhầm ở com.example.com hoặc một subdomain tùy ý. Kiểm tra DNS record đã được publish và có thể resolve trước khi nhấn Confirm; nếu xác nhận quá sớm, kết quả NXDOMAIN có thể bị cache và làm chậm lần kiểm tra tiếp theo.

### Xác minh bằng code hosting

Với namespace cá nhân như io.gitlab.myusername, Portal yêu cầu tạo một repository public tạm thời có tên đúng bằng Verification Key. Repository này chỉ dùng làm bằng chứng quyền sở hữu tài khoản code hosting và có thể xóa sau khi namespace đã được xác minh.

Nếu đăng nhập Portal bằng GitHub, Sonatype có thể tự cấp namespace io.github.<github-username> trong nhiều trường hợp. Tự động cấp này áp dụng cho username GitHub đã dùng đăng nhập; không mặc định áp dụng cho namespace của GitHub organization.

Nguồn: [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/) và [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/).

## 6. Tạo Portal user token và thay credentials cũ

Một lỗi migration phổ biến là đổi URL nhưng giữ OSSRH token cũ. Portal yêu cầu user token được tạo từ trang Account của Central Publisher Portal. OSSRH token và Portal token là hai credentials khác nhau; dùng OSSRH token với Portal Staging API có thể trả HTTP 401.

Quy trình:

1. Đăng nhập central.sonatype.com bằng tài khoản publisher có quyền trên namespace.
2. Mở Account.
3. Chọn Generate User Token.
4. Lưu token username và password vào secret manager hoặc user-level build settings.
5. Thay credentials cũ trong CI, Maven settings hoặc Gradle secret configuration.
6. Xác nhận publishing server ID của build trỏ tới đúng credentials.
7. Không commit token vào Git và không in token trong build log.

Ví dụ Maven user settings:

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

Ví dụ trên là placeholder; thay bằng token username/password được Portal cấp. Server ID phải khớp với publishingServerId trong Maven plugin.

Đối với Publisher API, tài liệu Sonatype yêu cầu Authorization Bearer header được tạo từ Base64 của chuỗi token username, dấu hai chấm và token password. Không tự tạo Basic Auth bằng tài khoản đăng nhập Portal; hãy sử dụng user token theo hướng dẫn API.

Nguồn: [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) và [Publisher API Authentication](https://central.sonatype.org/publish/publish-portal-api/).

## 7. Chuyển Maven từ OSSRH plugin sang Central Publishing Maven Plugin

Một dự án Maven cũ thường có cấu hình nexus-staging-maven-plugin, distributionManagement trỏ tới OSSRH và server credentials ID như ossrh. Khi chuyển sang Portal trực tiếp, thay publishing integration bằng central-publishing-maven-plugin.

Ví dụ plugin:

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

Version 0.12.0 là phiên bản trong tài liệu Maven plugin hiện hành tại thời điểm biên soạn. Khi cập nhật dự án, kiểm tra release notes chính thức để chọn version phù hợp với Maven/JDK/toolchain đang dùng.

Maven settings phải có server ID central như phần token ở trên. Khi cấu hình xong, chạy:

~~~bash
mvn clean deploy
~~~

Plugin sẽ stage các artifact, tạo checksum và deployment bundle rồi upload lên Central Publisher Portal. Plugin không tự tạo mọi prerequisite: dự án vẫn phải chuẩn bị POM, sources/Javadoc JAR và chữ ký GPG/PGP theo yêu cầu.

### Phân biệt validation với publish

Mặc định autoPublish là false. Build có thể kết thúc sau khi bundle được upload và validation đạt, trong khi deployment vẫn chờ người dùng nhấn Publish trong Portal.

Nếu chính sách CI cho phép tự động phát hành, cấu hình:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

waitUntil=published yêu cầu plugin đợi deployment được upload, validate và publish xong. Không bật autoPublish chỉ để tránh thao tác tay; quyết định này phải khớp quy trình review, release approval và quyền truy cập token.

Không tiếp tục dùng `nexus-staging:close` hoặc `nexus-staging:release` như các bước mặc định của Portal Maven plugin. Hãy theo lifecycle do Central Publishing Maven Plugin quản lý.

Nguồn: [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 8. Chuyển Gradle và các plugin Maven-like

Gradle có nhiều cách publish khác nhau, vì vậy migration cần xem plugin và request protocol mà build đang dùng.

### Portal integration trực tiếp

Sonatype hiện ghi rõ chưa có Gradle plugin chính thức do Sonatype phát hành cho Central Publisher Portal. Tài liệu Portal liệt kê JReleaser và một số plugin cộng đồng như các lựa chọn; publisher cần tự đánh giá độ tin cậy, bảo trì, token handling và cách tạo bundle.

Nếu chọn plugin cộng đồng, kiểm tra:

- Plugin đang phát triển và có release tương thích với Gradle version của dự án.
- Có hỗ trợ Central Publisher Portal API hoặc upload bundle đúng định dạng không.
- Token được đọc từ secret manager hay file local được bảo vệ.
- Có thể chọn manual publishing hoặc automatic publishing theo chính sách không.
- Có cách lấy deployment ID và theo dõi trạng thái cuối cùng không.
- Có test được bundle trước upload và xử lý lỗi validation không.

### Portal OSSRH Staging API cho plugin cũ

Nếu cần giảm thay đổi cho plugin Nexus 2 cũ, Sonatype có Portal OSSRH Staging API. Đây là compatibility service chuyển một phần request Nexus Repository Manager 2 sang Central Publisher Portal.

Ví dụ Gradle Maven Publish Plugin có thể được cấu hình repository URL:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").get()
                password = providers.gradleProperty("centralTokenPassword").get()
            }
        }
    }
}
~~~

Credentials ở đây phải là Portal user token, không phải OSSRH token. Đưa giá trị qua Gradle user properties hoặc secret manager; không commit vào build.gradle.kts hoặc gradle.properties của project.

Với các plugin chỉ gửi các request PUT theo Maven repository layout, dịch vụ không tự biết ranh giới giữa các deployment. Vì vậy, cần thực hiện thêm manual API endpoint theo tài liệu Sonatype để chuyển deployment sang Portal và làm nó xuất hiện trong trang Deployments. Chỉ đổi URL mà không bổ sung các bước cần thiết có thể khiến người dùng tưởng rằng release đã được upload, trong khi Portal không hiển thị deployment.

Với Gradle `maven-publish`, sau khi upload xong toàn bộ artifact, CI có thể gọi:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_BEARER_TOKEN>" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example"
~~~

Thay `com.example` bằng namespace thực tế hiển thị trong Portal. Request này phải được thực hiện từ cùng IP đã dùng để upload artifact; vì vậy nên đặt ngay sau task publish trong cùng CI job/runner. Nếu cần tìm repository từ một bước khác, API hỗ trợ GET `/manual/search/repositories?ip=any&profile_id=<namespace>`, sau đó POST `/manual/upload/repository/<repository key>` để chuyển repository sang Portal. Các manual endpoint cũng yêu cầu Portal Bearer token. Không đưa token thật vào script được commit hoặc log.

### Những giới hạn của lớp tương thích

- Đây là partial reimplementation của OSSRH/Nexus 2 Staging API, không phải bản sao hoàn chỉnh.
- Một số plugin được Sonatype kiểm tra tương thích; plugin khác có thể chưa được kiểm thử.
- Maven-like deployment được phân tách theo IP trong một số luồng.
- Staging repository cần được đóng hoặc gọi manual upload endpoint để xuất hiện trong Portal.
- Sau khi deployment được chuyển vào Portal, không thể tiếp tục sửa nội dung deployment đó; nếu cần thay đổi, tạo deployment mới.
- Portal user token là bắt buộc; OSSRH token cũ bị từ chối.

Ưu tiên tích hợp Portal trực tiếp khi plugin và quy trình của dự án hỗ trợ. Dùng compatibility API như một bước chuyển tiếp có chủ đích và ghi rõ ai chịu trách nhiệm gọi manual endpoints, kiểm tra validation và publish.

Nguồn: [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) và [Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 9. Hiểu trạng thái deployment thay cho close/release của Nexus

OSSRH staging thường hướng dẫn publisher đóng staging repository rồi release/promote. Central Publisher Portal dùng deployment lifecycle riêng:

| Trạng thái Portal | Ý nghĩa |
| --- | --- |
| PENDING | Bundle đã upload và chờ validation service xử lý |
| VALIDATING | Portal đang kiểm tra deployment |
| VALIDATED | Validation đạt; deployment chờ publisher nhấn Publish nếu dùng USER_MANAGED |
| PUBLISHING | Deployment đã được publish thủ công hoặc tự động và đang đồng bộ lên Maven Central |
| PUBLISHED | Artifact đã được đưa lên Maven Central |
| FAILED | Deployment gặp lỗi; xem errors và validation results |

Không dùng trạng thái VALIDATED như bằng chứng release đã hoàn tất. Nếu deployment dùng USER_MANAGED, phải nhấn Publish trong Portal hoặc gọi Publisher API publish endpoint. Nếu dùng AUTOMATIC, Portal sẽ tự chuyển sang publish sau khi validation đạt.

Một pipeline chỉ nên báo release hoàn tất khi nhận được trạng thái PUBLISHED. Nếu log chỉ nói bundle uploaded hoặc validated, đó là các bước trung gian.

### API upload và kiểm tra trạng thái

Publisher API upload bundle tại endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Request dùng multipart/form-data với part tên bundle và Portal token trong Authorization Bearer header. API trả deployment ID để theo dõi trạng thái.

Kiểm tra status qua endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
~~~

Nếu deployment được upload với USER_MANAGED và đã VALIDATED, publisher có thể gọi publish endpoint hoặc dùng Portal UI. AUTOMATIC yêu cầu Portal tự publish khi validation đạt.

Không copy token thật vào ví dụ, log hoặc ticket. API docs có ví dụ đầy đủ về upload, status, publish và drop; hãy dùng tài liệu hiện hành khi triển khai client.

Nguồn: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) và [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

## 10. Vì sao không nên sao chép nguyên bài OSSRH cũ?

Một bài cũ có thể khiến publisher sửa sai nhiều lớp cùng lúc:

1. Tạo ticket namespace theo quy trình đã ngừng.
2. Tạo credentials sai loại.
3. Cấu hình endpoint OSSRH đã shutdown.
4. Dùng plugin chỉ hiểu staging repository cũ.
5. Chờ thao tác close/release không tồn tại trong Portal trực tiếp.
6. Xem log upload thành công như bằng chứng component đã public.
7. Không kiểm tra deployment trong Central Publisher Portal.

Hãy đánh giá hướng dẫn theo ngày cập nhật và URL được nhắc tới, không dựa vào việc bài viết vẫn nằm trên một blog phổ biến hoặc plugin vẫn có thể resolve từ Gradle Plugin Portal/Maven Central.

Đặc biệt, không nhầm ba khái niệm:

- **OSSRH**: dịch vụ Nexus 2 cũ, đã EOL và shutdown.
- **Central Publisher Portal**: dịch vụ publishing hiện hành.
- **Portal OSSRH Staging API**: lớp tương thích cho một phần Nexus 2 Staging API, chuyển request sang Portal.

Tên “OSSRH” còn xuất hiện trong tên compatibility API không có nghĩa endpoint OSSRH cũ vẫn hoạt động.

## 11. Bảng migration theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| URL oss.sonatype.org hoặc s01.oss.sonatype.org không truy cập được | Pipeline còn gọi endpoint OSSRH đã shutdown | Chuyển sang Portal plugin/API hoặc compatibility endpoint được tài liệu chỉ định |
| HTTP 401 khi gọi Portal | Đang dùng OSSRH token hoặc credentials sai | Tạo Portal user token và cập nhật secret |
| Không thấy namespace cũ | Đăng nhập nhầm tài khoản hoặc quyền chưa được chuyển đúng | Kiểm tra tài khoản OSSRH cũ, liên hệ Central Support |
| Không tạo được namespace mới | Namespace đã tồn tại hoặc chưa xác minh ownership | Kiểm tra namespace hiện có và hoàn tất DNS/code-hosting verification |
| Gradle publish chạy nhưng Portal không có deployment | Maven-like plugin chỉ PUT artifact, thiếu manual upload endpoint | Làm theo hướng dẫn OSSRH Staging API hoặc chuyển sang tích hợp Portal trực tiếp |
| nexus-staging:close không tìm thấy staging repo | Đang dùng logic Nexus 2 với Portal trực tiếp | Chuyển sang deployment lifecycle Portal |
| Portal báo VALIDATED nhưng Central chưa có artifact | Deployment vẫn chờ publish thủ công | Nhấn Publish hoặc cấu hình AUTOMATIC theo release policy |
| Plugin cũ báo lỗi không tương thích | Compatibility API chỉ hỗ trợ một phần Nexus 2 API | Kiểm tra plugin trong danh sách tương thích, cung cấp config/log cho Central Support hoặc chuyển API |
| Bundle bị validation fail | POM, signature, sources/Javadoc hoặc file layout không đáp ứng | Đọc Validation Results, sửa build và upload deployment mới |
| Token xuất hiện trong log | Debug hoặc plugin cũ ghi credentials | Rotate token, giảm debug, cập nhật plugin và rà soát log |

## 12. Bài thực hành: nhận diện và chuyển một cấu hình OSSRH cũ

Giả sử một dự án có cấu hình cũ:

~~~xml
<plugin>
    <groupId>org.sonatype.plugins</groupId>
    <artifactId>nexus-staging-maven-plugin</artifactId>
    <version>1.6.13</version>
    <extensions>true</extensions>
    <configuration>
        <serverId>ossrh</serverId>
        <nexusUrl>https://s01.oss.sonatype.org/</nexusUrl>
        <autoReleaseAfterClose>true</autoReleaseAfterClose>
    </configuration>
</plugin>
~~~

Thực hành:

1. Đánh dấu endpoint s01.oss.sonatype.org là endpoint OSSRH cũ.
2. Xác định server ID ossrh đang lấy credentials loại nào.
3. Đăng nhập Central Publisher Portal và kiểm tra namespace đã được chuyển quyền.
4. Tạo Portal user token.
5. Thay credentials server trong user settings bằng token mới.
6. Thay publishing integration Maven bằng central-publishing-maven-plugin.
7. Cấu hình publishingServerId là central.
8. Chọn manual publish hoặc autoPublish theo chính sách release.
9. Chạy build tạo bundle trong môi trường thử nghiệm và kiểm tra nội dung bundle trước upload.
10. Nếu upload để kiểm tra Portal, theo dõi deployment ID và trạng thái VALIDATED/PUBLISHED; không coi BUILD SUCCESS là hoàn tất.
11. Với Gradle plugin cũ, tra cứu OSSRH Staging API và xác định có cần manual upload endpoint không.
12. Ghi lại URL, token source, plugin version, deployment ID và kết quả migration vào release runbook.

Không cần publish một artifact thử nghiệm công khai để hoàn thành bài tập. Có thể tạo bundle với skipUpload, review file và mô tả các bước cần thực hiện trong Portal.

### Câu hỏi tự kiểm tra

1. OSSRH đã kết thúc hoạt động vào ngày nào?
2. Vì sao issues.sonatype.org không còn là nơi đăng ký namespace mới?
3. Tại sao không thể giữ nguyên URL s01.oss.sonatype.org sau khi migration?
4. OSSRH token và Portal user token khác nhau như thế nào?
5. Portal OSSRH Staging API có phải OSSRH server cũ không?
6. Vì sao Gradle maven-publish có thể cần manual upload endpoint khi dùng compatibility API?
7. Namespace và groupId có quan hệ gì?
8. DNS TXT verification cho namespace com.example phải được đặt tại domain nào?
9. GitHub namespace tự động thường gắn với username hay organization?
10. Maven Central Publishing Maven Plugin thay thế phần nào của nexus-staging-maven-plugin?
11. VALIDATED khác PUBLISHED ở điểm nào?
12. Khi nào nên dùng Portal API trực tiếp thay vì lớp OSSRH Staging API?

## 13. Checklist migration khỏi hướng dẫn OSSRH cũ

### Tài khoản và namespace

- [ ] Đăng nhập Central Publisher Portal bằng tài khoản publisher đúng.
- [ ] Namespace OSSRH cũ hiển thị và có quyền publish.
- [ ] Nếu namespace thiếu, đã kiểm tra tài khoản và liên hệ Central Support.
- [ ] Namespace mới đã được đăng ký và xác minh bằng DNS TXT hoặc code hosting.
- [ ] GroupId của artifact nằm trong namespace được cấp quyền.

### Credentials và endpoint

- [ ] Đã tạo Portal user token mới.
- [ ] Đã thay OSSRH token cũ trong Maven/Gradle/CI.
- [ ] Không còn publishing request tới oss.sonatype.org hoặc s01.oss.sonatype.org.
- [ ] URL Portal API hoặc OSSRH Staging API đúng theo phương án migration.
- [ ] Credentials không được commit vào Git hoặc in trong log.

### Build integration

- [ ] Maven đã chuyển sang central-publishing-maven-plugin khi publish trực tiếp qua Portal.
- [ ] Gradle đã chọn tích hợp Portal hoặc compatibility API phù hợp.
- [ ] Plugin community đã được đánh giá về bảo trì, token handling và trạng thái deployment.
- [ ] Nếu dùng Maven-like plugin qua compatibility API, manual endpoints đã được thêm.
- [ ] Không còn giả định close/release của Nexus 2 là trạng thái Portal.

### Release verification

- [ ] Bundle chứa đúng POM, JAR, sources/Javadoc và signature.
- [ ] Validation Results không còn lỗi.
- [ ] Deployment đã được publish thủ công hoặc automatic theo policy.
- [ ] Trạng thái cuối là PUBLISHED.
- [ ] Artifact có thể được resolve từ Maven Central bằng GAV dự kiến.
- [ ] Runbook migration đã ghi lại plugin, endpoint, token source và cách xử lý lỗi.

## Tài liệu tham khảo chính thức

- [Sonatype Central — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): ngày shutdown OSSRH và hướng migration.
- [Sonatype — Announcement of OSSRH End-of-Life](https://central.sonatype.org/news/20250326_ossrh_sunset/): thông báo lịch EOL.
- [Sonatype Central — Register a Namespace](https://central.sonatype.org/register/namespace/): chọn, đăng ký và xác minh namespace.
- [Sonatype Central — What Happened To issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): JIRA decommission và kênh hỗ trợ hiện tại.
- [Sonatype Central — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): tạo Portal user token.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình Maven plugin, credentials, upload, validation và autoPublish.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): tình trạng Gradle support và community plugins.
- [Sonatype Central — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility endpoint, token mới, manual endpoints và giới hạn.
- [Sonatype Central — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, deployment ID, status và publish.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): quy trình validation và publish trong Portal.

