# Liên kết publishingServerId với thông tin xác thực trong settings.xml

Khi dùng Maven để phát hành thư viện JVM, POM mô tả **đích xuất bản** và plugin phát hành xác định **server ID** cần dùng. Thông tin xác thực tương ứng được Maven lấy từ tệp cấu hình người dùng `settings.xml`. Mối liên kết giữa hai nơi là giá trị `id`: ID trong cấu hình publication phải khớp chính xác với ID của phần tử `<server>` trong settings.

Nếu hai ID không khớp, Maven có thể build và đóng gói thành công nhưng thất bại khi upload vì không tìm được credential phù hợp, hoặc gửi credential sai cho repository. Đặt username/password trực tiếp trong POM cũng tạo rủi ro vì POM thường được commit và phát hành công khai. Bài học này hướng dẫn cách cấu hình ID, lưu credential đúng chỗ và kiểm tra quá trình publish an toàn.

Bài học thuộc phần **Xuất bản với Maven** trong quy trình phân phối thư viện JVM lên Maven Central. Sau bài học, bạn có thể:

- Giải thích vai trò của `publishingServerId`, repository ID và `<server><id>`.
- Cấu hình Maven settings để cấp credential cho deploy plugin hoặc Central Publishing Maven Plugin.
- Phân biệt thông tin đăng nhập Central Portal với mật khẩu tài khoản và với khóa ký OpenPGP.
- Dùng Maven profile, mirror và settings riêng cho local/CI mà không đưa bí mật vào source code.
- Chẩn đoán lỗi xác thực, quyền truy cập và sai ID trước khi phát hành.

## 1. Ba nơi cấu hình và mối liên kết ID

Khi publish, thường có ba thành phần:

| Thành phần | Nơi cấu hình | Vai trò |
|---|---|---|
Đích publication | POM, thường trong `<distributionManagement>` hoặc cấu hình plugin | Cho biết artifact được gửi tới repository/dịch vụ nào |
Server ID | `<id>` của repository hoặc `<publishingServerId>` của plugin | Chọn mục credential tương ứng trong Maven settings |
Credential | `<servers><server>` trong `settings.xml` | Cung cấp username/password hoặc cơ chế xác thực được plugin hỗ trợ |

Ví dụ, nếu POM/plugin sử dụng ID `central-release`, Maven tìm một phần tử server có cùng ID trong settings:

```text
POM hoặc publishing plugin
  publishingServerId = central-release
               |
               v
Maven settings.xml
  <server>
    <id>central-release</id>
    ...
  </server>
               |
               v
Credential được dùng khi kết nối tới dịch vụ publish
```

**ID là khóa liên kết**, không phải URL, username, mật khẩu hoặc tên tài khoản. Hãy giữ nguyên chính tả và chữ hoa/chữ thường giữa hai cấu hình; không tự đổi ID ở một bên mà quên cập nhật bên còn lại.

## 2. Credential được lưu ở đâu?

Maven có hai loại settings chính:

- **User settings:** thường ở `${user.home}/.m2/settings.xml`, thuộc người dùng đang chạy Maven.
- **Global settings:** thường ở `${maven.home}/conf/settings.xml`, áp dụng ở phạm vi cài đặt Maven.

User settings thường phù hợp để lưu credential cá nhân hoặc credential mà CI cung cấp theo job. Có thể chỉ định file settings khác khi chạy Maven bằng tùy chọn `-s`:

```sh
mvn -s /secure/path/release-settings.xml deploy
```

Trên Windows, đường dẫn có thể là đường dẫn tuyệt đối phù hợp với máy chạy build. Không commit file settings có chứa bí mật vào repository. Nếu dùng file settings riêng trong CI, tạo file ở workspace tạm hoặc vị trí secret được kiểm soát, giới hạn quyền đọc và xóa sau job.

### Cấu trúc settings.xml

Một settings tối giản có thể chứa:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>central-release</id>
            <username>USERNAME_FROM_SECRET_STORE</username>
            <password>PASSWORD_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
```

Các giá trị username/password ở đây là **placeholder**, không phải credential dùng được. Khi cấu hình thật, lấy chúng từ nguồn bí mật được tổ chức phê duyệt. Với Maven Central Portal, credential thường là cặp username/password được sinh từ **user token** của Portal; không mặc định dùng mật khẩu đăng nhập tài khoản Portal.

POM không nên chứa các trường username/password cho deployment. POM mô tả artifact và quy trình build; settings giữ thông tin xác thực theo môi trường và người chạy.

## 3. Trường hợp dùng Maven Central Publishing Plugin

Với quy trình Maven Central Portal hiện nay, dự án Maven thường dùng **Central Publishing Maven Plugin** để đóng gói publication và gửi lên Portal. Trong plugin, trường `publishingServerId` xác định server ID mà plugin sẽ dùng để lấy credential từ settings.

Ví dụ cấu hình trong `pom.xml`:

```xml
<properties>
    <central-publishing-maven-plugin.version>PLUGIN_VERSION_APPROVED_BY_PROJECT</central-publishing-maven-plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>${central-publishing-maven-plugin.version}</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central-release</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`PLUGIN_VERSION_APPROVED_BY_PROJECT` là placeholder: thay bằng version plugin cụ thể đã được dự án phê duyệt và cố định. `autoPublish=false` trong ví dụ giữ publication ở trạng thái chờ review/publish theo quy trình Portal; quyết định tự động publish phụ thuộc chính sách release của tổ chức.

Phần credential tương ứng trong `settings.xml`:

```xml
<settings>
    <servers>
        <server>
            <id>central-release</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Ở đây `publishingServerId` và `server/id` cùng là `central-release`. Username/password là cặp thông tin từ user token của Central Portal. Tạo token theo hướng dẫn Portal và lưu trong secret manager; không dùng password đăng nhập tài khoản thay cho token nếu quy trình yêu cầu token.

Chạy mục tiêu phát hành theo plugin và phiên bản đang cấu hình:

```sh
mvn -s /secure/path/release-settings.xml clean deploy
```

Plugin Central sẽ tạo publication/bundle và gửi tới Portal theo cấu hình. Sau đó cần kiểm tra trạng thái validation/publish trên Portal; lệnh Maven kết thúc thành công không có nghĩa artifact đã được xác minh và đồng bộ công khai trên Maven Central.

**Không nhầm hai cách publish:** Central Publishing Maven Plugin dùng `publishingServerId` để tìm credential của Portal; cấu hình deploy repository truyền thống dùng repository ID trong `distributionManagement`. Hãy làm theo hướng dẫn của plugin đang sử dụng, không trộn hai mô hình chỉ vì cả hai đều có thẻ `<server>` trong settings.

## 4. Trường hợp dùng Maven Deploy Plugin với distributionManagement

Khi deploy lên một Maven repository hỗ trợ giao thức deploy thông thường, POM có thể khai báo:

```xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <name>Internal Releases</name>
        <url>https://repo.example.org/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <name>Internal Snapshots</name>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

Đây là ví dụ repository nội bộ, không phải URL để deploy trực tiếp lên Maven Central. ID của release repository là `internal-releases`; ID của snapshot repository là `internal-snapshots`.

Trong `settings.xml`, cấu hình server tương ứng:

```xml
<settings>
    <servers>
        <server>
            <id>internal-releases</id>
            <username>RELEASE_USER_FROM_SECRET_STORE</username>
            <password>RELEASE_PASSWORD_FROM_SECRET_STORE</password>
        </server>
        <server>
            <id>internal-snapshots</id>
            <username>SNAPSHOT_USER_FROM_SECRET_STORE</username>
            <password>SNAPSHOT_PASSWORD_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
```

Khi chạy:

```sh
mvn -s /secure/path/release-settings.xml deploy
```

Maven dùng repository phù hợp theo version của project: bản release đi tới `repository`, còn version snapshot đi tới `snapshotRepository` nếu được cấu hình. Credential được chọn bằng ID khớp với repository tương ứng.

### Bảng đối chiếu hai mô hình

| Mục | Central Publishing Maven Plugin | Maven Deploy Plugin truyền thống |
|---|---|---|
ID để lấy credential | `publishingServerId` | `<id>` của repository trong `distributionManagement` |
Đích | Central Portal | Maven repository hỗ trợ deploy, ví dụ Nexus/Artifactory |
Credential | User token/credential theo yêu cầu Portal | Credential do repository đích cấp |
Kiểm tra sau upload | Kiểm tra validation và trạng thái publication trên Portal | Kiểm tra repository nhận artifact và consumer tải được |
Ý nghĩa `mvn deploy` thành công | Plugin đã hoàn tất bước gửi theo cấu hình; vẫn cần xem trạng thái Portal | Repository đã nhận deploy theo phản hồi của server |

Nếu dự án dùng plugin khác, ví dụ plugin staging hoặc plugin do nhà cung cấp repository cung cấp, hãy đọc cấu hình server ID của plugin đó. Không mặc định rằng mọi plugin đều đặt tên trường là `publishingServerId`.

## 5. Dùng biến môi trường và secret trong CI/CD

CI không nên lưu token trực tiếp trong POM hoặc file settings được commit. Một cách phổ biến là để secret manager cung cấp biến môi trường cho job, sau đó settings tham chiếu các biến đó:

```xml
<settings>
    <servers>
        <server>
            <id>central-release</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Tên biến là ví dụ. Maven hỗ trợ interpolation từ biến môi trường trong settings; xác nhận tên biến được cấu hình trong CI và không in giá trị ra log.

Luồng CI điển hình:

```text
Protected release tag / approved release job
                  |
                  v
        CI secret manager
                  |
       token username/password
                  |
                  v
        settings.xml tạm thời
                  |
                  v
       Maven Central publishing plugin
                  |
                  v
        Central Portal validation
                  |
                  v
          Review / publish
```

Nguyên tắc bảo vệ:

- Chỉ job release đã được bảo vệ mới được đọc token.
- Không cấp token cho build pull request từ fork hoặc mã chưa được tin cậy.
- Không dùng chế độ debug nếu có thể làm lộ request header, token hoặc cấu hình xác thực.
- Không echo biến môi trường, không ghi nội dung settings có credential vào log.
- Giới hạn thời gian và phạm vi token nếu dịch vụ hỗ trợ; định kỳ rotate và thu hồi token không còn dùng.
- Xóa settings tạm và workspace chứa credential theo chính sách CI sau khi job kết thúc.
- Phân quyền người có thể sửa workflow release và người có thể tạo tag phát hành.

Nếu job chạy song song cho nhiều project, tránh dùng chung một file settings có quyền truy cập rộng. Tạo credential scope phù hợp với project/namespace và runner cần thiết.

### Mẫu gọi Maven trong CI

Khi settings đã được tạo tại một đường dẫn bảo vệ:

```sh
mvn -B -s "$MAVEN_SETTINGS_FILE" clean deploy
```

`MAVEN_SETTINGS_FILE` là đường dẫn tới settings tạm do CI chuẩn bị. Lệnh không chứa username, password hay token. Không bật `-X` chỉ để chẩn đoán xác thực trên job release vì debug log có thể chứa thông tin nhạy cảm.

## 6. Phân biệt repository ID, mirror ID và plugin ID

Maven settings có thể chứa nhiều loại ID. Chúng không phải lúc nào cũng trỏ tới cùng một cấu hình:

| ID | Được khai báo ở đâu? | Khi nào dùng để tìm server credential? |
|---|---|---|
Deployment repository ID | `distributionManagement/repository/id` hoặc `snapshotRepository/id` | Khi Maven deploy tới repository đó |
Central plugin server ID | `publishingServerId` trong plugin | Khi Central Publishing Plugin kết nối Portal |
Mirror ID | `mirrors/mirror/id` trong settings | Khi request được chuyển qua mirror và cần xác thực với mirror |
Repository ID dùng tải dependency | `repositories/repository/id` | Khi truy cập repository dependency cần xác thực |

Ví dụ mirror:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven-all/</url>
    </mirror>
</mirrors>
<servers>
    <server>
        <id>company-mirror</id>
        <username>MIRROR_USER</username>
        <password>MIRROR_PASSWORD</password>
    </server>
</servers>
```

Khi Maven tải dependency qua mirror, credential có thể cần gắn với **mirror ID** `company-mirror` thay vì ID repository ban đầu. Cấu hình mirror cho tải dependency không tự thay đổi `publishingServerId` của Central plugin hoặc ID repository deploy trong POM.

Vì vậy, khi gặp lỗi authentication, đừng chỉ tìm chuỗi ID trong POM. Hãy xác định request đang đi qua plugin nào, tới endpoint nào và ID nào thực sự được dùng.

## 7. Chọn profile và settings theo môi trường

Một dự án có thể có cấu hình release và snapshot khác nhau. Dùng Maven profile để bật cấu hình theo môi trường nếu cần, nhưng credential vẫn nên nằm trong settings:

```xml
<profiles>
    <profile>
        <id>release</id>
        <properties>
            <deployment.channel>release</deployment.channel>
        </properties>
    </profile>
    <profile>
        <id>snapshot</id>
        <properties>
            <deployment.channel>snapshot</deployment.channel>
        </properties>
    </profile>
</profiles>
```

Profile có thể được kích hoạt bằng `-Prelease` hoặc `-Psnapshot`, nhưng profile tự nó không tạo quyền publish. Phải đảm bảo plugin/repository ID được cấu hình đúng và credential tương ứng có trong settings của job.

Đối với Central Portal, release thường dùng Central Publishing Plugin và user token của Portal. Snapshot hoặc repository nội bộ có thể có endpoint và credential riêng. Không đưa snapshot URL hoặc credential nội bộ vào cấu hình publication Central nếu chúng không thuộc luồng phát hành đó.

## 8. Kiểm tra cấu hình mà không làm lộ bí mật

### Xem POM hiệu lực

```sh
mvn help:effective-pom
```

Dùng để xác nhận plugin, `publishingServerId`, profile và cấu hình deploy đã được Maven hợp nhất như mong đợi. Không chia sẻ output chưa rà soát nếu nó chứa URL nội bộ hoặc metadata nhạy cảm.

### Xem settings hiệu lực

```sh
mvn help:effective-settings
```

Lệnh giúp xem settings sau khi kết hợp user/global settings, mirror, profile và server. Khi kiểm tra, tránh đưa nội dung credential vào ticket, chat hoặc log. Nếu cần chứng minh ID khớp, chỉ ghi nhận tên ID và trạng thái có cấu hình, không ghi giá trị username/password/token.

### Kiểm tra trước release

1. Xác nhận plugin đúng với quy trình repository đang dùng.
2. Đối chiếu `publishingServerId` hoặc repository ID với `<server><id>`.
3. Xác nhận settings file đúng đường dẫn và được Maven thực sự sử dụng.
4. Xác nhận token còn hiệu lực và thuộc tài khoản có quyền với namespace.
5. Kiểm tra POM và artifact đã hoàn tất trước bước publish.
6. Chạy release từ job được bảo vệ, sau đó kiểm tra trạng thái Portal/repository.

Không nên dùng một lệnh publish thật chỉ để thử xem credential có đúng không. Hãy dùng môi trường thử hoặc một quy trình kiểm tra được nhà cung cấp hỗ trợ; nếu không có môi trường thử, xác nhận cấu hình và quyền trước khi chạy release chính thức.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
`401 Unauthorized` | Thiếu credential, token sai/hết hạn hoặc ID không khớp | So khớp ID hai nơi, kiểm tra token và settings file Maven đang dùng |
`403 Forbidden` | Tài khoản/token không có quyền, namespace chưa gắn với tài khoản hoặc chính sách từ chối | Kiểm tra quyền Portal, namespace và phạm vi token |
Maven không tìm thấy credential | `publishingServerId` hoặc repository ID không có `<server><id>` tương ứng | Dùng cùng một ID chính xác, kiểm tra cả chữ hoa/chữ thường |
Local thành công nhưng CI thất bại | CI dùng settings khác, thiếu secret hoặc biến môi trường không được inject | Kiểm tra đường dẫn `-s`, tên secret và quyền job mà không in giá trị |
Credential tải dependency được nhưng deploy thất bại | Credential gắn với mirror/repository tải, không phải ID deploy | Kiểm tra riêng ID trong `distributionManagement` hoặc plugin |
Deploy nhầm endpoint | URL hoặc profile được kích hoạt không đúng | Xem effective POM/settings, kiểm tra endpoint và profile trước khi chạy lại |
Token lộ trong log | Bật debug hoặc in biến/settings | Thu hồi/rotate token, kiểm tra lịch sử log và sửa pipeline |
Central Portal nhận bundle nhưng publication chưa public | Validation/review chưa hoàn tất hoặc auto-publish tắt | Kiểm tra trạng thái Portal và hoàn thành bước publish theo chính sách |

### Checklist chẩn đoán ID không khớp

| Kiểm tra | Ví dụ cần so sánh |
|---|---|
Plugin đang dùng | Central Publishing Plugin hay Maven Deploy Plugin? |
ID được plugin/repository yêu cầu | `publishingServerId=central-release` hoặc `repository/id=internal-releases` |
ID trong settings | `server/id` có khớp chính xác không? |
File settings Maven đang đọc | User settings mặc định hay file truyền bằng `-s`? |
Profile/mirror có thay đổi endpoint/ID không? | Effective settings và effective POM |
Credential có quyền đúng không? | User token Portal hoặc account repository được cấp quyền |

## 10. Bài tập tự kiểm tra

**Bài 1.** POM có `<publishingServerId>central-release</publishingServerId>`, nhưng settings có `<server><id>central</id>...</server>`. Maven có tự ghép hai cấu hình không?

**Đáp án:** Không. ID phải khớp. Đổi một bên để cùng dùng `central-release` hoặc một ID thống nhất khác.

**Bài 2.** Có nên đặt username/password Central Portal trong `pom.xml` để mọi maintainer dùng chung không?

**Đáp án:** Không. POM thường được commit và phát hành. Credential phải nằm trong settings hoặc secret manager theo môi trường; Central Portal nên dùng user token theo hướng dẫn.

**Bài 3.** Một dự án deploy tới repository nội bộ bằng `distributionManagement` có ID `internal-releases`. Settings chỉ có server ID `company-mirror`. Vì sao deploy có thể thiếu credential?

**Đáp án:** `company-mirror` phục vụ request đi qua mirror; nó không tự cung cấp credential cho deployment repository có ID `internal-releases`. Cần cấu hình server phù hợp với ID mà deploy plugin dùng.

**Bài 4.** Maven kết thúc lệnh deploy tới Central plugin thành công. Artifact đã public trên Maven Central chưa?

**Đáp án:** Chưa thể kết luận. Cần xem publication trong Central Portal, kết quả validation, bước review/publish và trạng thái đồng bộ ra repository công khai.

## 11. Quy trình chuẩn trước khi phát hành

1. **Chọn đúng plugin và endpoint.** Với Maven Central Portal, dùng plugin publishing phù hợp; với repository nội bộ, dùng cấu hình deploy tương ứng.
2. **Đặt server ID rõ ràng.** Chọn một ID có ý nghĩa, chẳng hạn `central-release`, rồi dùng đúng giá trị trong `publishingServerId` hoặc repository `id`.
3. **Đưa credential vào settings.** Tạo `<server>` có cùng ID và lấy token/password từ secret store.
4. **Cấu hình môi trường.** Dùng user settings trên máy phát triển hoặc settings tạm do CI tạo; không commit credential.
5. **Kiểm tra effective configuration.** Xem POM/settings hiệu lực, profile, mirror và endpoint mà Maven sẽ dùng.
6. **Bảo vệ job release.** Chỉ cấp secret cho workflow được phê duyệt, không in bí mật ra log và có quy trình rotate/revoke.
7. **Thực hiện publication và kiểm tra kết quả.** Xác nhận Portal/repository nhận artifact, validation đạt và bản phát hành được publish/synchronize.

Giữ đúng liên kết giữa **ID trong POM/plugin** và **ID trong settings.xml** giúp Maven tìm đúng credential cho đúng đích. Tách credential khỏi POM, quản lý token theo môi trường và xác minh trạng thái publication sau upload giúp quy trình phát hành thư viện JVM lên Maven Central an toàn và có thể truy vết.
