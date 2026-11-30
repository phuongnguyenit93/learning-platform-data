# Ánh xạ token vào server id của Maven hoặc cấu hình plugin Gradle

Khi phát hành thư viện lên Maven Central qua Central Publisher Portal, build tool cần xác thực với tài khoản Sonatype có quyền xuất bản. Sonatype cung cấp **user token** gồm một cặp username/password riêng cho publishing. Với Maven, cặp này được đặt trong phần server của **settings.xml** và được liên kết bằng **publishingServerId** của Central Publishing Maven Plugin. Với Gradle, plugin cộng đồng dùng các Gradle properties riêng, thường là **mavenCentralUsername** và **mavenCentralPassword**.

Bài học thuộc chương **Token xuất bản** trong quy trình phân phối thư viện JVM. Mục tiêu là đặt đúng cặp thông tin xác thực vào đúng cơ chế của công cụ, để CI/CD có thể upload deployment mà không đưa bí mật vào source code, POM, build script hoặc log.

Sau bài học, người học có thể:

- Tạo user token trên Central Publisher Portal và phân biệt nó với mật khẩu đăng nhập tài khoản.
- Ánh xạ token vào server ID của Maven và cấu hình publishingServerId tương ứng.
- Cấu hình token cho plugin Gradle phát hành lên Central Portal bằng Gradle properties hoặc biến môi trường.
- Phân biệt credentials của Sonatype Central với khóa GPG/PGP và API key của Gradle Plugin Portal.
- Chẩn đoán lỗi xác thực và thiết lập secret an toàn cho pipeline phát hành.

## 1. User token dùng để làm gì?

Central Publisher Portal yêu cầu dùng **user token** để xác thực khi publish artifact. Token được tạo từ trang quản lý token của tài khoản Central Portal, không phải mật khẩu mà người dùng sử dụng để đăng nhập giao diện.

Quy trình tạo token:

1. Đăng nhập Central Publisher Portal.
2. Mở trang [User Tokens](https://central.sonatype.com/usertoken).
3. Chọn **Generate User Token**.
4. Đặt tên hiển thị để nhận diện mục đích sử dụng và chọn thời hạn token.
5. Lưu lại hai giá trị username và password được hiển thị trong hộp thoại bảo mật.

Sonatype chỉ hiển thị thông tin token tại thời điểm tạo; sau khi đóng hộp thoại, không thể truy xuất lại giá trị cũ. Nếu thất lạc, hãy tạo token thay thế. Vì vậy, cần lưu token ngay vào password manager hoặc secret manager được tổ chức phê duyệt.

| Thông tin | Ý nghĩa | Dùng ở đâu? |
| --- | --- | --- |
| Central Portal account | Tài khoản đăng nhập giao diện và quản lý namespace | Đăng nhập website, quản lý quyền và token |
| User token username | Mã username được sinh cho token | Trường username của Maven/Gradle |
| User token password | Mã password được sinh cho token | Trường password của Maven/Gradle |
| GPG/PGP private key | Khóa ký nội dung artifact | Quy trình ký POM/JAR và các file phát hành |
| Gradle Plugin Portal API key | API key để publish plugin lên Gradle Plugin Portal | Plugin publishing của Gradle Plugin Portal |

**Không thay thế user token bằng mật khẩu đăng nhập Central Portal.** User token là cặp credentials dành cho công cụ publishing; tên và mật khẩu này có thể khác hoàn toàn thông tin đăng nhập web.

Token cũng không phải khóa ký. Xác thực cho biết ai được phép gửi deployment lên Portal; chữ ký GPG/PGP giúp người nhận kiểm tra tính xác thực và toàn vẹn của file đã ký. Hai cơ chế giải quyết hai vấn đề riêng biệt.

## 2. Ánh xạ token trong Maven bằng server id

Central Publishing Maven Plugin đọc credentials từ **settings.xml**. Trong POM, cấu hình **publishingServerId** cho biết plugin cần lấy cặp username/password ở server có ID nào.

Ví dụ plugin trong pom.xml:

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

Giá trị **central** là ID mà plugin sẽ tra cứu trong settings. Tài liệu Sonatype hiện đặt giá trị mặc định của publishingServerId là central; khai báo tường minh giúp người đọc thấy rõ liên kết credentials.

Trong file user settings của Maven, thường ở thư mục USER_HOME/.m2/settings.xml, tạo server có **ID trùng khớp**:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>USER_TOKEN_USERNAME</username>
            <password>USER_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Thay hai placeholder bằng giá trị user token đã sinh. Không đưa file settings có credentials vào Git hoặc đóng gói vào artifact.

### Mối liên hệ giữa hai cấu hình

| POM | Maven settings | Kết quả |
| --- | --- | --- |
| publishingServerId = central | server id = central | Plugin tìm được server chứa token |
| publishingServerId = sonatype-release | server id = sonatype-release | Plugin dùng server ID tùy chỉnh |
| publishingServerId = central | Chỉ có server id = sonatype-release | Không khớp; plugin không tìm thấy credentials theo ID yêu cầu |

**Tên ID phải giống nhau chính xác.** ID này chỉ là khóa liên kết cấu hình credentials giữa plugin và Maven settings; nó không phải GAV, namespace, username hay URL repository.

Nếu muốn dùng ID khác central, sửa cả hai nơi. Ví dụ:

~~~xml
<!-- pom.xml -->
<configuration>
    <publishingServerId>sonatype-release</publishingServerId>
</configuration>
~~~

~~~xml
<!-- settings.xml -->
<servers>
    <server>
        <id>sonatype-release</id>
        <username>USER_TOKEN_USERNAME</username>
        <password>USER_TOKEN_PASSWORD</password>
    </server>
</servers>
~~~

Maven user settings thường nằm trong USER_HOME/.m2/settings.xml; Maven cũng có global settings trong thư mục cài đặt. User settings được hợp nhất với global settings và có độ ưu tiên cao hơn. Nếu build được gọi với tham số -s, hãy kiểm tra xem Maven có đang đọc một file settings khác hay không.

Không đặt token trong pom.xml. POM là file dự án thường được commit và phát hành cùng artifact; credentials thuộc cấu hình môi trường của người chạy build.

## 3. Dùng biến môi trường trong Maven settings.xml

Để tránh ghi trực tiếp token vào file trên máy hoặc tạo file settings chứa bí mật trong CI workspace, Maven hỗ trợ nội suy biến môi trường trong settings. Apache Maven Settings Reference cho phép tham chiếu biến môi trường bằng biểu thức property có tiền tố env.

Ví dụ:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Trong môi trường chạy Maven, cấp hai biến CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD từ secret store. Đây là tên biến minh họa. Trong CI/CD, hãy cấu hình chúng dưới dạng secrets/secure variables của hệ thống pipeline. Không ghi giá trị thật vào YAML pipeline, script được commit, log hoặc tham số command line dễ bị hiển thị.

Cấu hình này tách rõ ba lớp:

- pom.xml giữ cấu hình plugin và publishingServerId.
- settings.xml giữ cấu trúc server và tham chiếu tên biến môi trường.
- Secret manager của CI giữ giá trị thực của token.

Maven đọc biến môi trường khi dựng effective settings. Nếu biến chưa được cấp, sai tên hoặc không có trong tiến trình chạy Maven, giá trị credentials sẽ không được phân giải đúng và request publish có thể bị từ chối.

### Vị trí settings và lưu ý Maven 4

| Vị trí | Mục đích | Có nên lưu token? |
| --- | --- | --- |
| USER_HOME/.m2/settings.xml | User settings của người chạy Maven | Có thể dùng, nhưng bảo vệ quyền truy cập file hoặc tham chiếu biến môi trường |
| MAVEN_HOME/conf/settings.xml | Global settings của bản cài Maven | Chỉ dùng khi quản trị máy build có chủ đích; hạn chế phạm vi người được đọc |
| .mvn/settings.xml | Project settings được Maven 4 hỗ trợ cho một số cấu hình dự án | Không dùng để lưu server credentials; Maven 4 bỏ qua credentials trong project settings |

Trong CI, có thể tạo user settings tạm thời từ secret store hoặc cung cấp file settings đã được quản lý an toàn. Bảo đảm file tạm không được upload thành artifact và được dọn theo chính sách runner sau khi job kết thúc.

## 4. Ánh xạ token trong Gradle

Sonatype hiện thông báo **chưa có Gradle plugin chính thức** để publish qua Central Publisher Portal. Sonatype liệt kê các lựa chọn do cộng đồng xây dựng, trong đó có JReleaser và các plugin khác. Một lựa chọn phổ biến là **com.vanniktech.maven.publish**; đây là plugin cộng đồng, không phải plugin được Sonatype hỗ trợ chính thức.

Ví dụ dưới đây dùng cách cấu hình của Gradle Maven Publish Plugin của Vanniktech. Cần chọn phiên bản plugin tương thích với Gradle và dự án; tài liệu hiện tại minh họa phiên bản 0.37.0.

Trong build.gradle.kts:

~~~kotlin
plugins {
    id("com.vanniktech.maven.publish") version "0.37.0"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

Hoặc Groovy DSL trong build.gradle:

~~~groovy
plugins {
    id "com.vanniktech.maven.publish" version "0.37.0"
}

mavenPublishing {
    publishToMavenCentral()
    signAllPublications()
}
~~~

Plugin dùng các Gradle properties có tên:

- **mavenCentralUsername**: username của user token Central Portal.
- **mavenCentralPassword**: password của user token Central Portal.

Hai giá trị này không phải tên đăng nhập và mật khẩu web của Central Portal.

### Cấu hình ở Gradle user properties

Trên máy phát triển, có thể đặt chúng trong file user-level ~/.gradle/gradle.properties:

~~~properties
mavenCentralUsername=USER_TOKEN_USERNAME
mavenCentralPassword=USER_TOKEN_PASSWORD
~~~

Trên Windows, thư mục user Gradle thường nằm dưới %USERPROFILE%\.gradle\gradle.properties. Trên Linux/macOS, thường là ~/.gradle/gradle.properties.

Đây là file ngoài repository dự án. Không đặt token trong gradle.properties ở thư mục gốc dự án nếu file đó được commit lên Git. Nếu tổ chức quản lý Gradle User Home tập trung, cần giới hạn quyền đọc file chứa token cho tài khoản chạy build.

### Cấu hình bằng biến môi trường trong CI/CD

Gradle hỗ trợ ánh xạ biến môi trường có tiền tố ORG_GRADLE_PROJECT_ thành project properties. Vanniktech plugin có thể đọc credentials qua hai tên biến:

~~~text
ORG_GRADLE_PROJECT_mavenCentralUsername=<user-token-username>
ORG_GRADLE_PROJECT_mavenCentralPassword=<user-token-password>
~~~

Trong pipeline, khai báo hai giá trị này bằng secrets được bảo vệ. Gradle sẽ nhận được các properties mavenCentralUsername và mavenCentralPassword khi tiến trình chạy.

Tên biến phải đúng cả tiền tố và phần tên property. Ví dụ, CENTRAL_USERNAME không tự động trở thành mavenCentralUsername nếu không có bước ánh xạ tương ứng trong pipeline.

### Khác biệt giữa Gradle plugin và server id của Maven

| Cơ chế | Nơi đặt token | Khóa liên kết |
| --- | --- | --- |
| Maven Central Publishing Maven Plugin | settings.xml trong server | publishingServerId ↔ server id |
| Vanniktech Gradle Maven Publish Plugin | Gradle user gradle.properties hoặc biến môi trường | mavenCentralUsername và mavenCentralPassword |
| JReleaser Gradle integration | Cấu hình credentials theo JReleaser | Theo cấu hình JReleaser, không dùng publishingServerId của Maven |

Không sao chép nguyên cấu hình settings.xml sang Gradle. Gradle plugin không tra cứu server id trong Maven settings theo cách Central Publishing Maven Plugin thực hiện.

## 5. Không nhầm token Maven Central với API key của Gradle Plugin Portal

Có hai hệ sinh thái xuất bản khác nhau:

- **Maven Central:** phân phối thư viện và artifact Maven/JVM thông qua Central Publisher Portal.
- **Gradle Plugin Portal:** phân phối plugin Gradle để các build khác có thể tìm và áp dụng plugin qua plugin DSL.

Plugin Gradle được xuất bản lên Gradle Plugin Portal dùng API key riêng, thường là gradle.publish.key và gradle.publish.secret hoặc các biến môi trường GRADLE_PUBLISH_KEY và GRADLE_PUBLISH_SECRET.

Đó **không phải** cặp credentials Sonatype Central. Đối với Vanniktech plugin publish Maven Central, tên properties là mavenCentralUsername và mavenCentralPassword. Nếu copy nhầm API key của Gradle Plugin Portal vào hai property này, xác thực Central Portal sẽ thất bại.

Tương tự, token Central không phải private key GPG/PGP. Một pipeline publish lên Central có thể cần cả:

1. User token để xác thực với Portal.
2. Private key và passphrase để ký artifact.
3. Thông tin namespace/quyền publish đã được xác minh trên Portal.

Mỗi thông tin phục vụ một mục đích riêng và cần được lưu trữ, phân quyền và luân chuyển riêng.

## 6. Phân biệt token với xác thực HTTP Basic của Publisher API

Khi cấu hình Maven hoặc Gradle plugin, thông thường cung cấp token username và password ở hai property riêng theo tài liệu plugin. Không tự mã hóa Base64 rồi dán chuỗi kết quả vào trường password.

Trong trường hợp tự xây dựng client gọi trực tiếp Portal Publisher API, tài liệu API yêu cầu HTTP Basic authentication: ghép username và password bằng dấu hai chấm, sau đó Base64 encode chuỗi ghép để tạo giá trị header Authorization. Đây là định dạng của HTTP header, không thay đổi cách cấu hình settings.xml hoặc Gradle properties.

Ví dụ minh họa về cấu trúc, không chứa token thật:

~~~text
username:password
        |
        v
Base64("username:password")
        |
        v
Authorization: Basic <encoded-value>
~~~

Chỉ triển khai client API riêng khi có nhu cầu rõ ràng và tuân theo tài liệu Publisher API. Với quy trình phát hành thông thường, ưu tiên Maven plugin hoặc plugin Gradle cộng đồng được dự án lựa chọn và kiểm soát.

## 7. Tách biệt token và khóa ký trong cấu hình phát hành

Một lỗi cấu hình dễ gặp là chỉ khai báo token rồi kỳ vọng publish thành công. Token chỉ giải quyết bước xác thực; yêu cầu ký artifact vẫn cần được cấu hình độc lập.

Với Maven, signing thường được thực hiện qua Maven GPG Plugin và khóa GPG/PGP. Với Vanniktech Gradle plugin, cấu hình signAllPublications() bật ký publication; các thông tin khóa ký được truyền qua Gradle Signing Plugin properties hoặc in-memory signing key theo hướng dẫn plugin.

Ví dụ Gradle properties minh họa việc tách credentials:

~~~properties
# Central Portal user token
mavenCentralUsername=USER_TOKEN_USERNAME
mavenCentralPassword=USER_TOKEN_PASSWORD

# GPG signing - values are separate from the Portal token
signing.keyId=GPG_KEY_ID
signing.password=GPG_KEY_PASSPHRASE
signing.secretKeyRingFile=/secure/path/to/secring.gpg
~~~

Trong CI, có thể dùng in-memory key thay cho file keyring nếu plugin và pipeline hỗ trợ. Private key là bí mật có mức độ nhạy cảm cao; không in nội dung key ra log, không lưu trong source repository và không chia sẻ cùng quyền truy cập mặc định với token nếu chính sách yêu cầu phân tách.

Không dùng password của user token làm passphrase GPG. Cũng không dùng GPG fingerprint hoặc key ID làm username token.

## 8. Quy trình thiết lập từ máy phát triển đến CI/CD

### Trên máy phát triển

1. Tạo user token tại Central Portal và lưu username/password vào password manager.
2. Chọn công cụ phát hành: Maven Central Publishing Maven Plugin hoặc plugin Gradle cộng đồng.
3. Nếu dùng Maven, đặt token trong ~/.m2/settings.xml hoặc tham chiếu biến môi trường từ settings.
4. Nếu dùng Gradle Vanniktech, đặt token trong ~/.gradle/gradle.properties.
5. Cấu hình signing key riêng và xác nhận khóa công khai đã được phân phối theo yêu cầu.
6. Kiểm tra GAV, namespace, POM, sources/Javadoc và bundle trước khi upload.
7. Chỉ chạy tác vụ publish khi đã chủ động thực hiện release; các tác vụ dưới đây gửi deployment lên Portal chứ không chỉ kiểm tra cấu hình.

Maven:

~~~bash
mvn deploy
~~~

Gradle với Vanniktech:

~~~bash
./gradlew publishToMavenCentral
~~~

Tùy cấu hình tự động publish, deployment có thể cần bước xác nhận Publish thủ công trên Central Portal sau khi validation thành công. Không đồng nhất việc upload/validation thành công với việc artifact đã được công bố và tải xuống từ Maven Central.

### Trên CI/CD

Pipeline nên nhận token từ kho secrets của nền tảng CI:

| Bước | Maven | Gradle |
| --- | --- | --- |
| Lưu secret | Secret variables như CENTRAL_TOKEN_USERNAME, CENTRAL_TOKEN_PASSWORD | Secret variables dùng để tạo ORG_GRADLE_PROJECT_mavenCentralUsername và ORG_GRADLE_PROJECT_mavenCentralPassword |
| Nơi ánh xạ | settings.xml tham chiếu biến CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD | Gradle nhận project properties từ biến môi trường |
| Cấu hình build | publishingServerId khớp server id | Vanniktech mavenPublishing và credentials properties |
| Ký artifact | GPG Plugin và secret/keyring phù hợp | Gradle Signing Plugin hoặc in-memory key |
| Thực hiện publish | mvn deploy | ./gradlew publishToMavenCentral |
| Kiểm tra kết quả | Central Publisher Portal, trạng thái validation/published | Central Publisher Portal, trạng thái validation/published |

Các biện pháp nên áp dụng:

- Chỉ cấp secret cho workflow/branch release đáng tin cậy; không đưa token vào pull request từ fork hoặc job chạy mã không tin cậy.
- Dùng secret masking của CI và không in biến môi trường, settings hoặc Gradle properties ra log.
- Tránh truyền token bằng tham số -D... trên command line vì có thể xuất hiện trong process list hoặc log.
- Hạn chế người và runner có quyền đọc secret; đặt thời hạn token phù hợp với lịch phát hành và kế hoạch luân chuyển.
- Không cache hoặc upload file chứa token như build artifact.
- Tách token xác thực khỏi private key ký artifact và passphrase của khóa.
- Khi token thất lạc, hết hạn hoặc có dấu hiệu lộ, tạo token thay thế và cập nhật secret store; kiểm tra trang quản lý token để xử lý token cũ theo chính sách tài khoản.

## 9. Chẩn đoán lỗi ánh xạ credentials

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Maven báo không tìm thấy credentials cho server ID | publishingServerId không khớp server id | So sánh chính xác hai chuỗi ID |
| Maven báo 401 Unauthorized | Dùng mật khẩu đăng nhập thay user token; token sai/hết hạn; biến môi trường không có giá trị | Tạo/kiểm tra token mới, xác nhận biến môi trường đã được truyền vào tiến trình Maven |
| Maven vẫn dùng settings khác | Maven được chạy với -s hoặc user home khác | Kiểm tra tham số chạy, Java user.home, global/user settings và vị trí file thực tế |
| Gradle báo thiếu mavenCentralUsername hoặc mavenCentralPassword | Sai tên property, thiếu tiền tố ORG_GRADLE_PROJECT_ hoặc CI chưa cấp secret | Kiểm tra tên property và môi trường job mà không in giá trị secret |
| Gradle báo 401 | Dùng credentials Gradle Plugin Portal, dùng tài khoản web hoặc token không còn hợp lệ | Thay bằng cặp username/password của Central user token |
| Gradle upload được nhưng signing thất bại | Token có nhưng GPG key/passphrase chưa cấu hình hoặc sai | Kiểm tra signing properties và khóa công khai tương ứng |
| 403 Forbidden | Tài khoản/token không có quyền publish namespace hoặc deployment bị từ chối theo chính sách | Kiểm tra quyền namespace và thông báo validation trên Portal |
| Local chạy được nhưng CI không chạy | Token chỉ có trong file cá nhân, không được cấp cho CI; runner chạy dưới user home khác | Cấu hình secrets trong CI và xác nhận biến môi trường ở đúng job |
| Publish tới endpoint OSSRH cũ thất bại | Dùng cấu hình legacy thay vì Central Publisher Portal hiện hành | Chuyển sang Central Publishing Maven Plugin hoặc giải pháp Gradle hỗ trợ Portal hiện tại |

### Cách kiểm tra an toàn

- Với Maven, xác nhận plugin báo đang đọc credentials từ server ID dự kiến. Không chia sẻ debug log đầy đủ nếu log có thể chứa thông tin nhận diện token hoặc đường dẫn nội bộ.
- Với Gradle, xác nhận tên property được truyền vào tiến trình; không dùng lệnh in toàn bộ project properties trong CI vì có thể làm lộ bí mật.
- Nếu cần kiểm tra settings, có thể xem cấu trúc server ID nhưng phải che username/password trước khi gửi log cho người khác.
- Khi xác thực thành công nhưng validation deployment thất bại, đọc lỗi validation trên Central Portal. Không tiếp tục thay token nếu nguyên nhân thực tế nằm ở POM, signature, namespace hoặc bundle.

## 10. Bài thực hành: đối chiếu server id và Gradle properties

Bài tập sử dụng placeholder, không cần đưa token thật vào tài liệu hoặc chat.

### Phần A — Maven

1. Trong pom.xml, đặt publishingServerId là central-release.
2. Trong user settings.xml, tạo một server có id central-release.
3. Thay trực tiếp username/password bằng tham chiếu env.CENTRAL_TOKEN_USERNAME và env.CENTRAL_TOKEN_PASSWORD.
4. Đối chiếu rằng hai tên biến được khai báo trong môi trường chạy Maven.
5. Thử đổi riêng ID trong POM thành central nhưng giữ ID settings là central-release. Dự đoán lỗi và giải thích vì sao credentials không được tìm thấy.
6. Đổi lại ID cho khớp. Không chạy mvn deploy nếu chưa có release được phê duyệt, vì lệnh này có thể upload deployment thật.

### Phần B — Gradle

1. Trong build.gradle.kts, áp dụng plugin Vanniktech và cấu hình publishToMavenCentral() cùng signAllPublications().
2. Tạo Gradle user properties mavenCentralUsername và mavenCentralPassword bằng placeholder.
3. Mô phỏng CI bằng hai biến ORG_GRADLE_PROJECT_mavenCentralUsername và ORG_GRADLE_PROJECT_mavenCentralPassword.
4. Giải thích vì sao CENTRAL_TOKEN_USERNAME và CENTRAL_TOKEN_PASSWORD không tự động ánh xạ vào Gradle properties nếu thiếu tiền tố hoặc bước chuyển đổi.
5. Xác định riêng cấu hình signing key; không sử dụng token password làm GPG passphrase.

### Câu hỏi tự kiểm tra

1. Vì sao publishingServerId phải trùng với server id?
2. User token có giống mật khẩu tài khoản Central Portal không?
3. Vanniktech plugin nhận token qua hai property nào?
4. Vì sao GRADLE_PUBLISH_KEY và GRADLE_PUBLISH_SECRET không thay thế Sonatype user token?
5. Nếu Maven báo 401 nhưng GAV và POM hợp lệ, những điểm nào trong chuỗi credentials cần kiểm tra?
6. Token và GPG private key giải quyết hai yêu cầu nào khác nhau?

## 11. Checklist trước khi bật publish trong CI

- [ ] Token được tạo từ Central Publisher Portal và không dùng mật khẩu đăng nhập web.
- [ ] Token username và password được lưu ở secret manager hoặc vị trí user-level an toàn.
- [ ] Maven publishingServerId khớp chính xác server ID trong settings.xml.
- [ ] Maven settings dùng user settings hoặc nguồn credentials được quản lý, không commit secret.
- [ ] Nếu dùng biến môi trường Maven, tên biến được tham chiếu đúng.
- [ ] Nếu dùng Gradle Vanniktech plugin, mavenCentralUsername và mavenCentralPassword được cung cấp đúng.
- [ ] Biến Gradle CI có tiền tố ORG_GRADLE_PROJECT_ chính xác.
- [ ] Không nhầm token Central với API key của Gradle Plugin Portal.
- [ ] GPG/PGP signing key và passphrase được cấu hình riêng.
- [ ] Namespace và tài khoản có quyền publish.
- [ ] Pipeline chỉ cấp secret cho job release đáng tin cậy.
- [ ] Log, cache và build artifacts không chứa token hoặc private key.
- [ ] Có kế hoạch thời hạn, luân chuyển và thay thế token khi cần.
- [ ] Deployment được kiểm tra trạng thái validation/published trên Central Portal.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token, đặt thời hạn và lưu credentials.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): publishingServerId, settings.xml, server ID và cách plugin dùng user token.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle và danh sách plugin cộng đồng.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): user settings, servers, ID và nội suy biến môi trường.
- [Vanniktech — Gradle Maven Publish Plugin: Maven Central](https://vanniktech.github.io/gradle-maven-publish-plugin/central/): mavenCentralUsername, mavenCentralPassword và biến môi trường Gradle.
- [Gradle — Supported Repository Protocols and Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): cơ chế credentials và Gradle properties.
- [Gradle — Publishing Plugins to the Gradle Plugin Portal](https://docs.gradle.org/current/userguide/publishing_gradle_plugins.html): API key dành riêng cho Gradle Plugin Portal.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): cách xác thực HTTP Basic khi tích hợp trực tiếp Publisher API.

