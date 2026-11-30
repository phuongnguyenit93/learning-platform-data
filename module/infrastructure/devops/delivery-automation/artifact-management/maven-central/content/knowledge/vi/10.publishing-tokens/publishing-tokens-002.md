# Tạo và sử dụng Portal user token theo hướng dẫn hiện hành

## 1. Portal user token dùng để làm gì?

Khi xuất bản thư viện JVM lên Maven Central qua **Central Publisher Portal**, hệ thống build cần thông tin xác thực để chứng minh request đến từ tài khoản có quyền phát hành. Sonatype yêu cầu dùng **Portal user token** cho quy trình xuất bản này.

User token được sinh từ tài khoản Central Portal và cung cấp thành một cặp thông tin:

- **Username**: tên người dùng của token.
- **Password**: mật khẩu tương ứng của token.

Đây là credentials dành cho máy build hoặc client xuất bản. Chúng khác với mật khẩu đăng nhập tài khoản Central Portal. Không dùng email/mật khẩu đăng nhập thông thường để thay thế cặp token.

Ví dụ, pipeline Maven lấy cặp credentials từ biến bí mật của CI rồi cung cấp cho Maven qua `settings.xml`. Khi plugin xuất bản gọi Portal, Maven dùng đúng server ID được cấu hình để lấy token.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, token là một phần của chuỗi phát hành có nguồn gốc rõ ràng: tài khoản có quyền với namespace, token xác thực request, chữ ký PGP xác minh artifact và Portal kiểm tra deployment trước khi publish.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Tạo Portal user token từ giao diện Central Publisher Portal theo quy trình hiện hành.
2. Phân biệt token username/password với mật khẩu tài khoản và khóa ký PGP.
3. Lưu token an toàn trên máy phát triển và trong CI/CD.
4. Cấu hình Maven plugin sử dụng token qua `settings.xml`.
5. Giải thích cách Portal Publisher API dùng token trong HTTP Authorization header.
6. Nhận diện giới hạn hỗ trợ Gradle hiện tại và xử lý lỗi xác thực, quyền namespace, hết hạn token.

## 2. Điều kiện trước khi tạo token

Trước khi tạo token để phát hành, cần:

- Có tài khoản đăng nhập được vào Central Publisher Portal.
- Tài khoản có quyền phát hành đối với namespace dự định sử dụng.
- Namespace đã được xác minh theo quy trình của Sonatype.
- Biết pipeline sẽ dùng token ở đâu: máy phát triển, CI của repository, CI của tổ chức hay một client gọi Publisher API.
- Có nơi lưu secret phù hợp, chẳng hạn secret manager của CI hoặc kho bí mật dành cho người dùng.

**Có token không đồng nghĩa tài khoản có quyền xuất bản mọi groupId.** Portal vẫn kiểm tra quyền của tài khoản và trạng thái namespace. Nếu tài khoản không được cấp quyền đối với namespace, thay token mới cũng không tự giải quyết được lỗi phân quyền.

### User token không thay thế chữ ký PGP

| Thành phần | Mục đích | Nơi được sử dụng |
| --- | --- | --- |
| Portal user token | Xác thực tài khoản gửi deployment hoặc gọi Portal API | Maven settings, CI secrets, HTTP Authorization |
| Khóa riêng PGP/GPG | Ký artifact để người tiêu thụ có thể kiểm tra chữ ký | Plugin ký trong quá trình build |
| Namespace đã xác minh | Chứng minh quyền phát hành dưới một phạm vi định danh | Central Publisher Portal |
| GAV | Xác định chính xác artifact và version | POM, Gradle publication, repository |

Không đưa khóa riêng PGP vào trường username/password của token. Cũng không dùng token làm chữ ký artifact.

## 3. Tạo Portal user token trên giao diện hiện hành

Theo hướng dẫn Sonatype, thực hiện các bước sau:

1. Đăng nhập vào **Central Publisher Portal** tại https://central.sonatype.com/.
2. Mở trang quản lý user token tại https://central.sonatype.com/usertoken.
3. Chọn **Generate User Token**.
4. Nhập tên hiển thị để nhận biết token và chọn ngày hết hạn (*expiration*).
5. Xác nhận tạo token.
6. Lưu lại đầy đủ hai giá trị **Username** và **Password** được hiển thị.

Tên hiển thị nên cho biết token được dùng ở đâu, ví dụ:

~~~text
telemetry-core-release-ci
telemetry-core-maintainer-workstation
central-publisher-staging-pipeline
~~~

Đây là ví dụ về cách đặt tên, không phải tên token có sẵn. Nếu có nhiều pipeline hoặc môi trường, nên dùng tên riêng để dễ nhận diện mục đích và thời hạn của từng token.

### Điều quan trọng khi lưu token

**Portal chỉ hiển thị credentials tại thời điểm tạo. Khi đóng hộp thoại, token không thể được truy xuất lại từ hộp thoại đó.** Vì vậy, trước khi đóng:

- Lưu cả username và password vào nơi quản lý bí mật được phê duyệt.
- Kiểm tra hai giá trị đã được lưu đầy đủ, không mất ký tự hoặc khoảng trắng.
- Ghi lại tên hiển thị và ngày hết hạn ở nơi quản lý vòng đời token, không ghi giá trị bí mật vào tài liệu.
- Không chụp ảnh màn hình, gửi qua chat, email hoặc ghi vào issue tracker nếu có nguy cơ lộ credentials.

Nếu đã đóng hộp thoại mà không lưu được credentials, hãy tạo token thay thế theo giao diện Portal và cập nhật nơi sử dụng. Không thể lấy lại token cũ bằng cách mở lại hộp thoại.

## 4. Lưu token an toàn

Token là bí mật có thể cho phép thực hiện thao tác xuất bản dưới quyền của tài khoản. Cần xử lý như một credential có quyền ghi:

- Không commit token vào Git, POM, Gradle build file, README, release notes hoặc script được chia sẻ.
- Không đặt token trực tiếp trong câu lệnh Maven/Gradle trên terminal nếu lệnh có thể được lưu trong shell history hoặc log.
- Không in token, Base64 token hoặc HTTP Authorization header ra log.
- Chỉ cấp token cho pipeline và người cần thực hiện công việc phát hành.
- Ưu tiên token riêng cho từng pipeline/môi trường thay vì chia sẻ một token không phân biệt.
- Đặt expiration phù hợp với chu kỳ vận hành; tránh để token tồn tại vô thời hạn khi không cần.
- Không gửi token cho người hỗ trợ. Sonatype nêu rõ Central Support sẽ không yêu cầu username/password hoặc publishing token.

### Máy phát triển

Với Maven, user settings thường nằm tại:

~~~text
~/.m2/settings.xml
~~~

Đây là file cấu hình cá nhân, không nên đặt trong thư mục mã nguồn rồi commit. Nếu cần chia sẻ cấu hình cho nhóm, chỉ chia sẻ cấu trúc XML với placeholder; mỗi người hoặc CI cung cấp credentials riêng.

### CI/CD

Trong CI, lưu token username và password thành **hai secret riêng**. Ví dụ tên secret:

~~~text
CENTRAL_TOKEN_USERNAME
CENTRAL_TOKEN_PASSWORD
~~~

Tên này do nhóm tự đặt. Có thể sử dụng secret cấp repository hoặc cấp organization tùy chính sách CI. Cần giới hạn job có quyền đọc secret, đặc biệt với workflow chạy từ pull request bên ngoài hoặc mã nguồn chưa được tin cậy.

Không đưa token vào artifact build, cache chia sẻ, file kết quả test hoặc log. Nếu pipeline tạo tạm file settings, cần đặt file ở vị trí có quyền truy cập hạn chế và dọn sau khi job kết thúc.

## 5. Dùng Portal user token với Maven

Sonatype hỗ trợ xuất bản trực tiếp qua `central-publishing-maven-plugin`. Plugin lấy credentials từ `settings.xml` thông qua ID được cấu hình trong `publishingServerId`.

### Cấu hình plugin

Ví dụ POM:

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

Version `0.12.0` là ví dụ theo tài liệu plugin Sonatype tại thời điểm biên soạn. Trước khi dùng trong dự án thật, kiểm tra phiên bản hiện hành và tương thích với Maven đang chạy.

`publishingServerId` có giá trị `central`. ID này phải khớp chính xác với `<server><id>` trong Maven settings.

### Cấu hình credentials trong settings.xml

Ví dụ settings sử dụng biến môi trường:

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

Maven hỗ trợ nội suy biến môi trường theo cú pháp `env.NAME` trong `settings.xml`. Máy phát triển hoặc CI cần cung cấp hai biến tương ứng trước khi chạy Maven. Cặp giá trị được điền là **username/password của Portal user token**, không phải thông tin đăng nhập tài khoản Portal.

Nếu muốn dùng ID khác, chẳng hạn `central-release`, phải đổi cả hai nơi:

- `<publishingServerId>central-release</publishingServerId>` trong plugin.
- `<id>central-release</id>` trong phần `<servers>`.

### Thực hiện publish

Khi cấu hình đã sẵn sàng, lệnh:

~~~bash
mvn deploy
~~~

sẽ gọi quy trình build/deploy của dự án và plugin Central tạo bundle rồi upload lên Portal. Với `autoPublish=false`, deployment mặc định cần thao tác Publish thủ công sau khi validation đạt. Việc lệnh build kết thúc thành công hoặc bundle được upload **chưa đồng nghĩa artifact đã xuất hiện công khai trên Maven Central**.

Nếu muốn CI tự publish sau validation, plugin hỗ trợ `autoPublish=true`. Chỉ bật khi chính sách release cho phép tự động công bố và các bước kiểm tra trước publish đã được kiểm soát. Token chỉ xác thực request; nó không tự quyết định deployment là manual hay automatic.

### Cấu hình CI minh họa

Pipeline cần:

1. Lấy `CENTRAL_TOKEN_USERNAME` và `CENTRAL_TOKEN_PASSWORD` từ secret store.
2. Cung cấp chúng dưới dạng biến môi trường cho tiến trình Maven.
3. Tạo hoặc cung cấp `settings.xml` có server ID khớp `publishingServerId`.
4. Chạy build, test, ký artifact và `mvn deploy` theo quy trình release.
5. Kiểm tra deployment trong Portal, xử lý validation và xác nhận trạng thái publish.

Không in nội dung settings hoặc biến môi trường ra log để “kiểm tra” token. Nếu xác thực thất bại, xem ID server, trạng thái token và quyền namespace trước khi thay đổi cấu hình.

## 6. Dùng token với Portal Publisher API

Nếu tích hợp một client tự viết hoặc cần gọi API trực tiếp, Portal Publisher API dùng HTTP Authorization header.

Giả sử token có hai giá trị:

~~~text
username = CENTRAL_TOKEN_USERNAME
password = CENTRAL_TOKEN_PASSWORD
~~~

Theo tài liệu Sonatype, client ghép hai giá trị bằng dấu hai chấm:

~~~text
username:password
~~~

sau đó mã hóa Base64. Header chuẩn được khuyến nghị có dạng:

~~~http
Authorization: Bearer <BASE64(username:password)>
~~~

**Base64 không phải mã hóa bảo mật.** Người có chuỗi Base64 có thể giải mã để lấy lại username và password; phải bảo vệ chuỗi này như token gốc.

Portal API cũng từng chấp nhận scheme không chuẩn `UserToken`, nhưng Sonatype khuyến nghị dùng scheme chuẩn `Bearer` và có thể loại bỏ hỗ trợ cũ trong các phiên bản API tương lai.

### Tạo header trong shell

Trên môi trường Unix-like có lệnh `base64`:

~~~bash
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"
~~~

Biến `AUTH_B64` chứa cặp credentials đã mã hóa Base64. Không in biến này ra console, không bật shell tracing (`set -x`) khi chạy request và không lưu vào log.

Ví dụ cấu trúc request upload bundle:

~~~bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer ${AUTH_B64}" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED"

unset AUTH_B64
~~~

`central-bundle.zip` là bundle đã được chuẩn bị đúng yêu cầu. Ví dụ dùng `publishingType=USER_MANAGED` để deployment chờ người dùng publish sau validation. API cũng hỗ trợ `AUTOMATIC`; hãy chọn theo chính sách release của tổ chức. Không dùng request upload thử với một release thật nếu chưa được phép phát hành.

### Kiểm tra trạng thái deployment

Sau khi upload, API trả về deployment ID. Có thể kiểm tra trạng thái bằng endpoint status:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <BASE64(username:password)>
~~~

Các trạng thái có thể gặp:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING` | Deployment đã upload và đang chờ validation xử lý |
| `VALIDATING` | Portal đang kiểm tra bundle |
| `VALIDATED` | Validation đạt, chờ Publish thủ công nếu dùng USER_MANAGED |
| `PUBLISHING` | Đang đồng bộ/công bố lên Maven Central |
| `PUBLISHED` | Đã publish thành công lên Maven Central |
| `FAILED` | Deployment gặp lỗi; response có thể kèm thông tin lỗi |

API upload/status là cách tích hợp cấp thấp. Nếu chỉ cần xuất bản thư viện của dự án Maven, Sonatype khuyến nghị cân nhắc Maven plugin để giảm phần client phải tự quản lý.

## 7. Dùng token trong quy trình Gradle

Gradle có thể tạo Maven publication bằng plugin `maven-publish`, nhưng cần phân biệt **tạo metadata Maven** với **gửi deployment đến Central Publisher Portal**.

Theo tài liệu Sonatype hiện hành, **chưa có Gradle plugin xuất bản chính thức do Sonatype cung cấp cho Central Publisher Portal**. Sonatype liệt kê một số giải pháp cộng đồng như JReleaser và các plugin khác, đồng thời nêu rõ các giải pháp đó không được Sonatype hỗ trợ trực tiếp. Cần đọc hướng dẫn của plugin được chọn để biết cách truyền token, cách ký artifact và cách xử lý trạng thái deployment.

Không nên giả định chỉ cần khai báo `maven-publish` với `url` của Maven Central là đã thực hiện đúng giao thức Portal. `maven-publish` là plugin xuất bản Maven repository; Portal Publisher API có quy trình upload bundle và quản lý deployment riêng.

### Ví dụ Gradle dùng token để kiểm thử một deployment đã validation

Portal API cho phép tải nội dung của deployment đã được validation để thử nghiệm consumer trước khi publish. Đây là **luồng kiểm thử tiêu thụ**, không phải cấu hình Gradle plugin xuất bản.

Ví dụ Groovy DSL theo hướng dẫn Portal API:

~~~groovy
repositories {
    maven {
        name = "centralManualTesting"
        url = uri("https://central.sonatype.com/api/v1/publisher/deployments/download/")
        credentials(HttpHeaderCredentials) {
            name = "Authorization"
            value = providers.gradleProperty("centralManualTestingAuthHeaderValue").get()
        }
        authentication {
            header(HttpHeaderAuthentication)
        }
    }
    mavenCentral()
}
~~~

Trong `gradle.properties` dành riêng cho người dùng hoặc file cấu hình được CI tạo từ secret:

~~~properties
centralManualTestingAuthHeaderValue=Bearer <BASE64(username:password)>
~~~

Không commit giá trị header thật vào `gradle.properties` của dự án. Giá trị header Base64 có thể giải mã, nên phải bảo vệ như token. Consumer có thể khai báo dependency từ deployment đã validation theo tọa độ của artifact để kiểm thử trước khi người phát hành bấm Publish.

Nếu dùng Gradle để **xuất bản**, hãy chọn plugin cộng đồng hoặc tự tích hợp Portal Publisher API theo tài liệu hiện hành. Không trộn cấu hình repository tiêu thụ với endpoint upload.

## 8. Quản lý vòng đời, expiration và rotation

Portal cho phép đặt **expiration** khi tạo user token. Hãy chọn thời hạn phù hợp với chu kỳ phát hành và khả năng vận hành của nhóm. Token dùng cho một pipeline có thể được đặt tên riêng để người quản trị nhận biết nguồn sử dụng.

Một quy trình rotation có thể gồm:

1. Xác định token sắp hết hạn hoặc cần thay thế.
2. Tạo token mới với tên hiển thị dễ nhận diện và expiration phù hợp.
3. Lưu cặp username/password mới vào secret store.
4. Cập nhật biến bí mật hoặc settings được pipeline sử dụng.
5. Thực hiện phép kiểm tra xác thực trong một quy trình được kiểm soát; không phát hành nhầm release chỉ để thử token.
6. Sau khi xác nhận pipeline dùng token mới, xử lý token cũ theo chức năng quản lý token của Portal và chính sách tổ chức.
7. Cập nhật hồ sơ vận hành: tên token, môi trường, người chịu trách nhiệm, ngày tạo và ngày hết hạn; không ghi giá trị bí mật.

Nếu token bị lộ:

- Coi token là đã bị xâm phạm và dừng sử dụng ở pipeline liên quan.
- Thay token, cập nhật secret ở tất cả nơi sử dụng và xử lý token cũ theo cơ chế quản lý/thu hồi của Portal.
- Rà soát lịch sử job, log và nơi token có thể đã bị sao chép.
- Kiểm tra các deployment không mong muốn trong Portal và thông báo cho người quản trị namespace.
- Nếu cần hỗ trợ thu hồi hoặc xử lý quyền truy cập, liên hệ Central Support qua kênh chính thức; không gửi token hoặc khóa riêng PGP cho bộ phận hỗ trợ.

Không chờ đến lúc token hết hạn mới bắt đầu rotation. Nếu token hết hạn, các job phụ thuộc vào nó có thể thất bại cho tới khi credentials mới được cập nhật.

## 9. Các lỗi thường gặp khi sử dụng Portal user token

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| HTTP `401 Unauthorized` | Token sai, thiếu một phần, hết hạn hoặc bị thay thế | Kiểm tra đúng username/password của Portal token; tạo token mới nếu cần |
| Maven plugin báo không tìm thấy credentials | `publishingServerId` không khớp server ID trong settings | So sánh hai ID ký tự một |
| Maven có server ID đúng nhưng vẫn bị 401 | Biến môi trường không được cấp hoặc settings không nội suy được | Kiểm tra tên biến, cách tạo settings và cấu hình job; không in secret |
| HTTP `403 Forbidden` | Tài khoản không có quyền namespace hoặc namespace chưa xác minh | Kiểm tra tài khoản đăng nhập, tổ chức, namespace và quyền publisher |
| API báo lỗi dù Maven plugin chạy được | Header không đúng format hoặc Base64 được tạo sai | Ghép username:password, mã hóa Base64, dùng `Bearer` |
| Header bị từ chối | Dùng scheme cũ hoặc token format sai | Dùng `Authorization: Bearer ...` theo tài liệu hiện hành |
| Pipeline cũ chạy được, pipeline mới thất bại | Secret chưa được thêm vào môi trường mới hoặc quyền workflow không được cấp | Kiểm tra secret scope và quyền đọc secret của job |
| Token không dùng được sau khi đóng hộp thoại | Credentials không được lưu khi tạo | Tạo token mới, cập nhật secret |
| Token Portal cũ từ OSSRH không hoạt động | Credentials của OSSRH và Portal là hai loại khác nhau | Tạo Portal user token mới và cập nhật quy trình |

### Lưu ý về OSSRH

OSSRH đã ngừng hoạt động từ ngày **30/06/2025**. Token Portal được tạo cho Central Publisher Portal là credentials cần dùng trong quy trình Portal hiện nay; không mặc định token cũ của OSSRH có thể dùng thay thế. Các dự án chuyển từ OSSRH phải cập nhật endpoint và cách xác thực theo tài liệu migration/Portal.

## 10. Kiểm tra trước khi cho phép pipeline publish

- [ ] Đăng nhập được Central Publisher Portal bằng tài khoản đúng.
- [ ] Namespace đã xác minh và tài khoản có quyền phát hành.
- [ ] Portal user token được tạo từ trang user tokens hiện hành.
- [ ] Username và password đã được lưu an toàn trước khi đóng hộp thoại.
- [ ] Token còn hạn và secret store chứa đúng hai giá trị.
- [ ] Maven server ID khớp `publishingServerId`, hoặc client API dùng đúng Bearer header.
- [ ] Token không nằm trong POM, Gradle build file, Git, artifact hay log.
- [ ] Khóa PGP/GPG được quản lý riêng với Portal user token.
- [ ] Bundle có POM, artifact, chữ ký và checksum theo yêu cầu.
- [ ] Deployment được kiểm tra trạng thái validation và publish.
- [ ] Consumer độc lập có thể resolve đúng GAV sau khi release được công bố.

Token hợp lệ chỉ giải quyết bước xác thực. Nó không thay thế kiểm tra metadata, chữ ký, quyền namespace, validation hay kiểm chứng sau publish.

## 11. Câu hỏi tự kiểm tra

**1. Portal user token có phải mật khẩu đăng nhập Central Portal không?**

*Đáp án:* Không. Token là cặp username/password riêng được tạo từ trang user tokens để dùng cho quy trình xuất bản và API.

**2. Đóng hộp thoại token rồi có thể mở lại để xem password không?**

*Đáp án:* Không. Sonatype nêu rõ token không thể truy xuất sau khi hộp thoại đóng; cần lưu credentials ngay lúc tạo hoặc sinh token thay thế.

**3. Vì sao `publishingServerId` phải trùng `<server><id>`?**

*Đáp án:* Plugin dùng ID đó để tìm credentials trong `settings.xml`. Nếu khác nhau, plugin có thể không lấy được token.

**4. Với Publisher API, Base64 có làm token an toàn khi ghi vào log không?**

*Đáp án:* Không. Base64 chỉ mã hóa biểu diễn, có thể giải mã dễ dàng; header Bearer vẫn là bí mật và không được log.

**5. Token có thay thế chữ ký PGP không?**

*Đáp án:* Không. Token xác thực người gửi request; khóa PGP ký artifact để hỗ trợ kiểm chứng tính xác thực và toàn vẹn.

**6. Dùng Gradle `maven-publish` có nghĩa đã xuất bản qua Portal không?**

*Đáp án:* Không. Sonatype hiện chưa cung cấp Gradle publishing plugin chính thức cho Portal; cần giải pháp cộng đồng hoặc tích hợp Publisher API theo tài liệu.

**7. Token hợp lệ nhưng namespace chưa được xác minh, pipeline có publish được không?**

*Đáp án:* Không thể dựa vào token để vượt qua điều kiện namespace. Tài khoản cần có quyền phát hành đối với namespace đã xác minh.

## 12. Tài liệu chính thức

- Sonatype — Generating a Portal Token for Publishing: https://central.sonatype.org/publish/generate-portal-token/
- Sonatype — Publishing by Using the Maven Plugin: https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype — Publishing by Using the Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype — Publishing by Using a Gradle Plugin: https://central.sonatype.org/publish/publish-portal-gradle/
- Sonatype — Central Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype — OSSRH Sunset: https://central.sonatype.org/publish/publish-maven/
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html

**Điều cần ghi nhớ:** Portal user token được tạo tại trang user tokens của Central Publisher Portal, có tên hiển thị và thời hạn, và credentials chỉ xem được khi vừa tạo. Maven dùng cặp username/password trong `settings.xml` với server ID khớp plugin; Publisher API dùng `Authorization: Bearer` với Base64 của `username:password`. Hãy bảo vệ token như một secret, quản lý expiration/rotation và phân biệt rõ token xác thực với khóa PGP ký artifact.
