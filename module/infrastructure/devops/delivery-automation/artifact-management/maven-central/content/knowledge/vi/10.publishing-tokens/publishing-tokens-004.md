# Phân biệt token xuất bản với khóa riêng dùng ký artifact

## 1. Hai cơ chế bảo vệ hai bước khác nhau

Khi phát hành thư viện JVM lên Maven Central qua Central Publisher Portal, publisher cần xác thực với Portal để được phép gửi deployment. Đồng thời, các tệp artifact phải có chữ ký OpenPGP/PGP để người nhận kiểm tra chữ ký và nguồn ký. Hai yêu cầu này thường xuất hiện trong cùng một pipeline, nhưng dùng hai loại bí mật khác nhau:

- **Publishing token (user token):** credential do Central Portal cấp để xác thực tài khoản khi upload bundle hoặc gọi publishing API.
- **Khóa riêng PGP/GPG (private signing key):** phần bí mật của cặp khóa OpenPGP, dùng tạo chữ ký số cho POM, JAR và các tệp được phát hành.

Token trả lời câu hỏi **“ai được phép gửi yêu cầu xuất bản lên Portal?”**. Khóa riêng trả lời câu hỏi **“ai đã ký nội dung của những tệp này?”**. Một loại không thể thay thế loại kia.

Đây là kiến thức cốt lõi của phần Token xuất bản trong quy trình Maven Central. Người học cần hiểu rõ mục đích, vòng đời, nơi lưu trữ và cách sử dụng từng credential để thiết kế CI/CD an toàn, tránh lộ quyền xuất bản hoặc làm mất khả năng kiểm chứng chữ ký.

## 2. So sánh nhanh

| Tiêu chí | Publishing token của Central Portal | Khóa riêng PGP/GPG |
| --- | --- | --- |
| Mục đích | Xác thực yêu cầu upload/publish với Central Publisher Portal | Ký mật mã lên nội dung artifact |
| Cấp phát | Sinh trong tài khoản Central Portal tại trang User Tokens | Tạo từ cặp khóa OpenPGP bằng GnuPG hoặc công cụ tương thích |
| Thành phần | Portal cấp credential gồm token username và token password | Cặp khóa gồm private key và public key; private key có thể được bảo vệ bằng passphrase |
| Được sử dụng bởi | Maven publishing plugin, Portal Publisher API hoặc công cụ publishing tương thích | GnuPG và plugin build tạo chữ ký .asc |
| Kết quả | Yêu cầu được xác thực để Portal xử lý deployment theo quyền tài khoản | Tệp chữ ký detached .asc tương ứng với tệp được ký |
| Bên cần biết | Portal nhận credential; publisher/CI giữ bí mật | Publisher giữ private key; consumer nhận public key để xác minh |
| Vòng đời | Có display name và expiration; có thể tạo token thay thế khi mất hoặc cần luân chuyển | Có thời hạn hiệu lực, fingerprint, khả năng gia hạn hoặc thu hồi theo chính sách khóa |
| Nếu bị lộ | Người khác có thể dùng credential để gửi yêu cầu trong phạm vi quyền publisher | Người khác có thể tạo chữ ký giả mang danh tính khóa đó |
| Không thể làm thay | Không ký artifact và không chứng minh tệp chưa bị sửa | Không cấp quyền đăng nhập Portal và không upload artifact |

Ngoài hai loại trên còn có các giá trị dễ nhầm:

- **Passphrase của private key:** mật khẩu mở khóa phần private key khi cần ký; nó không phải publishing token.
- **Public key:** phần được chia sẻ để kiểm tra chữ ký; không dùng để tạo chữ ký.
- **Verification Key của namespace:** giá trị chứng minh quyền kiểm soát namespace trong bước đăng ký; không phải token xuất bản hay khóa ký.
- **Mật khẩu tài khoản Central Portal:** thông tin đăng nhập tài khoản; khi publishing qua Central Portal phải sử dụng user token theo hướng dẫn hiện hành, không dùng mật khẩu đăng nhập thay thế.

## 3. Publishing token: xác thực với Central Publisher Portal

### 3.1. Token được tạo ở đâu?

Với Central Publisher Portal, người dùng phải dùng **user token** để publish artifact lên Central Repository. Quy trình hiện hành:

1. Đăng nhập tại https://central.sonatype.com.
2. Mở trang User Tokens tại https://central.sonatype.com/usertoken.
3. Chọn **Generate User Token**.
4. Nhập display name và thời hạn (expiration) phù hợp.
5. Tạo token và lưu lại credential được hiển thị ngay trong cửa sổ kết quả.

Portal không cho xem lại credential sau khi đóng cửa sổ tạo token. Vì vậy, hãy lưu vào password manager hoặc secret manager của tổ chức ngay lúc tạo. Nếu bị mất, tạo token thay thế theo giao diện Portal và cập nhật cấu hình CI/CD; không tìm cách lấy lại từ log build hoặc file đã commit.

Token gắn với tài khoản và quyền publisher của tài khoản đó. Tạo token không tự cấp quyền cho namespace chưa được xác minh, không thêm người dùng vào tổ chức và không thay thế bước đăng ký namespace.

### 3.2. Maven sử dụng token như thế nào?

Khi dùng central-publishing-maven-plugin, cấu hình plugin có publishingServerId trỏ tới một server id trong Maven settings.xml. Ví dụ phần plugin:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
  </configuration>
</plugin>
```

Trong settings.xml, server id phải khớp với publishingServerId:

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

Hai giá trị PORTAL_TOKEN_USERNAME và PORTAL_TOKEN_PASSWORD là chỗ giữ chỗ minh họa, không phải credential thật. Trong môi trường CI, hãy tạo settings.xml từ secret manager hoặc dùng cơ chế secret injection của runner; không commit file chứa token vào Git.

Khi cấu hình đúng, lệnh mvn deploy kích hoạt plugin tạo bundle và gửi lên Portal để kiểm tra. Tùy autoPublish và cấu hình publishing, deployment có thể cần thao tác publish thủ công sau khi validation thành công. **Token hợp lệ và lệnh build thành công không đồng nghĩa artifact đã được publish công khai.**

### 3.3. Portal Publisher API sử dụng token

Nếu tự viết client gọi Portal Publisher API, tài liệu Sonatype mô tả user token gồm token username và token password. API nhận header Authorization: Bearer ..., trong đó phần sau Bearer là giá trị Base64 của chuỗi token-username:token-password.

Ví dụ minh họa với credential giả:

```text
token username: example_username
token password: example_password

Base64("example_username:example_password")
= ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk

Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
```

Không dùng chuỗi ví dụ để gọi API thật. Không in token hoặc header Authorization ra log. Nếu tự triển khai API client, hãy dùng đúng chuẩn xác thực được tài liệu Portal công bố và kiểm soát việc che dữ liệu nhạy cảm trong log HTTP.

### 3.4. Token Portal và token OSSRH cũ

Central Publisher Portal và dịch vụ OSSRH cũ là hai dịch vụ publishing khác nhau. Nếu sử dụng **Portal OSSRH Staging API** để tương thích với một plugin cũ, tài liệu hiện hành yêu cầu **Central Portal User Token**. Token OSSRH cũ không dùng thay thế được cho API này và có thể dẫn đến phản hồi 401.

Không nên sao chép credential từ một cấu hình OSSRH lịch sử sang Portal rồi giả định chúng tương đương. Hãy xác định đúng endpoint và dịch vụ đang dùng, sau đó tạo đúng loại token theo tài liệu của dịch vụ đó.

## 4. Khóa riêng PGP/GPG: ký và chứng minh tính xác thực của tệp

### 4.1. Cặp khóa gồm private key và public key

OpenPGP sử dụng cặp khóa có quan hệ mật mã:

- **Private key:** được giữ bí mật; người sở hữu dùng nó để tạo chữ ký.
- **Public key:** được chia sẻ; người nhận dùng nó để kiểm tra chữ ký tương ứng.
- **Passphrase:** bảo vệ private key khi lưu trữ hoặc khi công cụ cần mở khóa để ký.

Chữ ký số không mã hóa JAR và không che nội dung artifact. Nó cho phép người nhận kiểm tra rằng chữ ký được tạo bởi private key tương ứng với public key đã dùng xác minh, đồng thời phát hiện nội dung tệp đã bị thay đổi sau khi ký.

Sơ đồ luồng:

```mermaid
flowchart LR
    A["POM / JAR / Sources / Javadoc"] --> B["GPG ký bằng private key"]
    B --> C["Tệp .asc detached signature"]
    D["Public key được phân phối"] --> E["Consumer xác minh .asc"]
    C --> E
    A --> E
    E --> F["Chữ ký hợp lệ với public key"]
```

Kết quả xác minh chỉ chứng minh chữ ký hợp lệ theo public key đang sử dụng. Consumer vẫn cần kiểm tra fingerprint và độ tin cậy của public key để biết khóa đó thực sự thuộc publisher mong muốn.

### 4.2. Tạo và quản lý khóa ký

Publisher có thể dùng GnuPG (gpg) để tạo cặp khóa:

```bash
gpg --version
gpg --full-generate-key
gpg --list-keys --keyid-format long
```

Khi tạo khóa, cần xác định danh tính (UID), email, thuật toán và thời hạn phù hợp với chính sách dự án. Dùng passphrase đủ mạnh để bảo vệ private key. Sau khi tạo, ghi nhận fingerprint đầy đủ, ngày hết hạn, người/quy trình chịu trách nhiệm và nơi lưu backup mã hóa.

Không gửi private key vào repository công khai. Nếu pipeline cần ký tự động, chỉ đưa private key vào môi trường ký được kiểm soát thông qua secret manager hoặc key management phù hợp, và chỉ giải mã trong thời gian job cần sử dụng.

### 4.3. Ký một tệp và tạo chữ ký detached

Ví dụ tạo chữ ký dạng ASCII-armored tách rời:

```bash
gpg --armor --detach-sign report-core-1.4.0.jar
```

Lệnh tạo tệp report-core-1.4.0.jar.asc. Tệp .asc chứa chữ ký của JAR, không phải một bản JAR đã mã hóa.

Maven Central yêu cầu chữ ký PGP/GPG cho các tệp được publish. Với một release có POM, JAR chính, Sources JAR và Javadoc JAR, bộ tệp tương ứng thường gồm:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc

report-core-1.4.0.jar
report-core-1.4.0.jar.asc

report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc

report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Phải ký từng tệp cần phát hành theo yêu cầu hiện hành. Chỉ ký JAR chính nhưng bỏ POM hoặc Sources/Javadoc JAR sẽ khiến bundle không đáp ứng yêu cầu chữ ký cho các tệp còn lại.

### 4.4. Phân phối public key và xác minh

Người dùng cần lấy public key để xác minh chữ ký. Sonatype hướng dẫn phân phối public key qua các keyserver được hỗ trợ, ví dụ:

```bash
gpg --keyserver keyserver.ubuntu.com --send-keys YOUR_PUBLIC_KEY_ID
```

Consumer có thể tải public key:

```bash
gpg --keyserver keyserver.ubuntu.com --recv-keys YOUR_PUBLIC_KEY_ID
```

Sau đó xác minh chữ ký của artifact:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

Thông báo chữ ký hợp lệ là một phần của kiểm chứng. Trước khi tin cậy khóa, hãy đối chiếu **fingerprint đầy đủ** với thông tin publisher công bố qua một kênh độc lập đáng tin cậy (chẳng hạn website dự án hoặc tài liệu phát hành được kiểm soát). Tìm thấy public key trên keyserver không tự động chứng minh người sở hữu khóa là đúng tổ chức.

### 4.5. Thời hạn và thay đổi khóa

Private key có thể hết hạn, bị mất hoặc bị lộ. Nhóm phát hành cần:

- Theo dõi ngày hết hạn và kiểm tra khóa trước mỗi release.
- Gia hạn hoặc thay khóa theo kế hoạch; phân phối lại public key và công bố fingerprint mới.
- Lưu backup private key được mã hóa ở nơi có kiểm soát, kèm quy trình phục hồi.
- Nếu nghi ngờ private key bị lộ, thực hiện thu hồi khóa theo quy trình OpenPGP, ngừng dùng khóa đó và thông báo cho consumer.
- Giữ hồ sơ về khóa đã dùng để ký từng release để hỗ trợ điều tra sau này.

Sonatype có tài liệu riêng về khóa hết hạn và signing subkey. Một số cấu hình GPG có thể tự chọn signing subkey; hướng dẫn Central hiện hành nêu yêu cầu tương thích về khóa ký chính. Hãy kiểm tra key usage và chữ ký thực tế với quy trình đang dùng trước khi phát hành; không xóa hoặc thu hồi subkey một cách máy móc nếu chưa đánh giá tác động đến khóa đã phân phối và chính sách tổ chức.

## 5. Cách hai credential phối hợp trong một lần publish

Với Maven và Central Publisher Portal, có thể hình dung các bước:

1. Build source code và chạy test.
2. Tạo POM, JAR, Sources JAR, Javadoc JAR và các metadata cần thiết.
3. Dùng private signing key tạo .asc cho từng tệp cần ký.
4. Kiểm tra chữ ký, fingerprint, checksum và nội dung bundle.
5. Dùng Portal publishing token để xác thực yêu cầu gửi bundle lên Central Publisher Portal.
6. Portal kiểm tra bundle và trả trạng thái deployment; publisher thực hiện publish thủ công hoặc tự động theo cấu hình đã chọn.
7. Sau khi phát hành, consumer tải artifact và public key để xác minh chữ ký.

```mermaid
flowchart TD
    A["Build và test"] --> B["Tạo POM / JAR / Sources / Javadoc"]
    B --> C["Ký các tệp bằng PGP private key"]
    C --> D["Bundle + signatures + checksums"]
    D --> E["Xác thực upload bằng Portal user token"]
    E --> F["Central Portal validation"]
    F --> G["Publish deployment"]
    G --> H["Consumer tải artifact và public key"]
    H --> I["Xác minh chữ ký"]
```

Nếu token sai, Portal có thể từ chối yêu cầu xác thực dù chữ ký PGP hoàn toàn hợp lệ. Nếu token đúng nhưng chữ ký thiếu hoặc không hợp lệ, bundle vẫn có thể bị validation từ chối. Đây là hai kiểm soát độc lập.

## 6. Cấu hình CI/CD an toàn

### 6.1. Tách secret theo mục đích

Trong secret manager của CI/CD, nên có các mục riêng, ví dụ:

| Secret hoặc dữ liệu | Dùng ở bước nào | Lưu ở đâu |
| --- | --- | --- |
| CENTRAL_TOKEN_USERNAME | Xác thực publishing request | CI secret store |
| CENTRAL_TOKEN_PASSWORD | Xác thực publishing request | CI secret store |
| PGP_PRIVATE_KEY hoặc dữ liệu import khóa | Ký artifact | Secret store/KMS hoặc môi trường ký riêng |
| PGP_PASSPHRASE | Mở khóa private key khi ký | CI secret store, chỉ cấp cho job ký |
| PGP_KEY_ID / fingerprint | Chọn và kiểm tra khóa | Có thể là cấu hình không bí mật, nhưng phải được kiểm soát |

Không gộp các giá trị trên thành một secret dùng chung. Token có thể luân chuyển độc lập với PGP key; khóa ký cũng có thể được giữ trong một signing environment riêng để giảm số job được tiếp cận.

### 6.2. Maven settings.xml

Với Maven plugin của Central Portal, settings.xml liên kết server id với token credentials. Có thể tạo file này trong runner từ secret store, giới hạn quyền đọc và xóa sau job. Ví dụ cấu trúc:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>INJECTED_TOKEN_USERNAME</username>
      <password>INJECTED_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Các chuỗi INJECTED_TOKEN_USERNAME và INJECTED_TOKEN_PASSWORD phải được thay bằng giá trị do secret manager inject lúc chạy; không lưu token thật trong POM hoặc tệp được commit.

Maven GPG Plugin hoặc công cụ ký tương đương cần truy cập GPG keyring/private key và passphrase trong job ký. Cấu hình chính xác phụ thuộc cách nhóm lưu khóa, GnuPG agent, plugin và runner. Hãy kiểm tra tệp .asc được sinh ra trước khi cho phép upload.

### 6.3. Gradle và tình trạng tích hợp Portal

Gradle có Signing Plugin để ký publication, nhưng **ký publication và xác thực upload Portal là hai cấu hình riêng**. Tài liệu Central Publisher Portal hiện nêu chưa có Gradle plugin chính thức cho Portal; có các community plugin như JReleaser và những lựa chọn khác, hoặc đường tương thích Portal OSSRH Staging API cho một số plugin hiện có.

Vì vậy, nếu dự án dùng Gradle:

1. Chọn plugin xuất bản tương thích với Central Portal và kiểm tra trạng thái hỗ trợ hiện hành.
2. Đọc đúng tài liệu plugin để biết cách truyền Portal user token.
3. Cấu hình Signing Plugin hoặc công cụ ký được plugin hỗ trợ để dùng PGP private key.
4. Kiểm tra publication thực tế có .asc cho từng tệp bắt buộc.
5. Thử upload/validation trong quy trình an toàn trước release chính thức.

Không nên giả định maven-publish hoặc Gradle Signing Plugin tự cấp quyền upload lên Central Portal. maven-publish mô tả publication, Signing Plugin tạo chữ ký; công cụ tích hợp Portal mới xử lý upload và xác thực.

## 7. Sự cố thường gặp

| Triệu chứng | Credential hoặc bước liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Portal trả 401 Unauthorized | Publishing token | Token username/password có đúng loại Portal không; token còn hạn không; server id/plugin có trỏ đúng settings.xml không |
| Portal trả 403 Forbidden | Quyền tài khoản/namespace hoặc trạng thái publish | Xác minh namespace, publisher permission và trạng thái deployment; token hợp lệ không tự cấp quyền namespace |
| Bundle báo thiếu .asc | Signing | Kiểm tra từng tệp POM/JAR/Sources/Javadoc có chữ ký tương ứng không |
| Chữ ký không hợp lệ | Private key, tệp sau ký hoặc public key | Kiểm tra đúng tệp được ký, key ID/fingerprint và kết quả gpg --verify |
| Consumer không tìm thấy public key | Phân phối public key | Kiểm tra keyserver, key ID và fingerprint công bố |
| Chữ ký hợp lệ nhưng không biết có đúng publisher không | Xác thực danh tính public key | Đối chiếu fingerprint qua kênh độc lập, không chỉ dựa vào tên UID hoặc kết quả tìm kiếm keyserver |
| Token bị mất sau khi tạo | Token management | Tạo token mới trong Portal và cập nhật secret store; không thể mở lại modal cũ để lấy credential |
| Token cũ của OSSRH trả 401 qua Portal | Nhầm dịch vụ/loại token | Tạo Central Portal user token và cấu hình cho đúng Portal API |
| GPG ký được local nhưng CI không ký được | Private key/passphrase/keyring | Kiểm tra key đã import trong môi trường job, passphrase, quyền tệp và GPG agent |
| Gradle upload thất bại dù chữ ký đã tạo | Portal publishing integration | Kiểm tra plugin Portal/community plugin và cách truyền token; Signing Plugin không tự upload |

## 8. Bài thực hành

### Bài 1 — phân loại credential

Với từng dữ liệu sau, xác định nó dùng cho bước nào và có thể công khai hay không:

- Portal token username/password.
- PGP private key.
- PGP public key.
- PGP passphrase.
- Public key fingerprint.
- Namespace Verification Key.

Giải thích điều gì xảy ra nếu publishing token bị lộ và điều gì xảy ra nếu private signing key bị lộ.

### Bài 2 — đọc cấu hình Maven

Cho một dự án Maven có central-publishing-maven-plugin với publishingServerId là central. Hãy:

1. Xác định server id tương ứng trong settings.xml.
2. Giải thích vì sao token username/password được đặt trong settings thay vì POM.
3. Chỉ ra phần cấu hình hoặc bước build nào tạo chữ ký .asc.
4. Nêu vì sao mvn deploy có thể upload bundle và validation thành công nhưng chưa có nghĩa artifact đã được publish công khai.

### Bài 3 — xác minh chữ ký

Trong một môi trường thử nghiệm, tạo một cặp khóa GPG riêng, ký một tệp mẫu và xác minh bằng public key:

```bash
gpg --list-keys --keyid-format long
gpg --armor --detach-sign sample.jar
gpg --verify sample.jar.asc sample.jar
```

Ghi lại key ID/fingerprint, xác định .asc tương ứng với tệp nào và mô tả cách consumer có thể lấy public key. Không đưa private key hoặc passphrase vào bài nộp hay repository.

### Bài 4 — thiết kế pipeline

Vẽ luồng CI/CD cho một release Maven Central, chỉ rõ job nào cần Portal token, job nào cần private signing key, secret nào được cấp ở thời điểm nào và log nào phải che. Đề xuất cách xử lý khi token hết hạn hoặc private key bị nghi ngờ lộ.

## 9. Câu hỏi tự đánh giá

1. Publishing token và private signing key chứng minh hai điều gì khác nhau?
2. Vì sao passphrase không phải publishing token?
3. Vì sao public key có thể công bố nhưng private key phải được bảo vệ?
4. Vì sao Central Portal chỉ cho xem token credentials ngay sau khi tạo?
5. Vì sao một bundle cần chữ ký cho từng tệp artifact được yêu cầu?
6. Chữ ký Good signature có tự chứng minh public key thuộc đúng tổ chức không?
7. Vì sao Portal token và token OSSRH cũ không thể được xem là cùng một credential?
8. Gradle Signing Plugin có tự cấp quyền upload lên Central Publisher Portal không?

## 10. Tài liệu tham khảo chính thức

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token, display name, expiration và lưu credential.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo cặp khóa, ký tệp, phân phối public key, kiểm tra thời hạn và cấu hình signing.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình central-publishing-maven-plugin, settings.xml và luồng upload/validation.
- [Sonatype — Publishing By Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): tình trạng tích hợp Gradle và các community plugin.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): các tệp và chữ ký cần có trong bundle phát hành.
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/): chính sách bảo vệ credential; support không yêu cầu publishing token hoặc PGP private key.
- [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): dùng Portal user token cho đường tương thích OSSRH Staging API.

Quy trình và plugin publishing có thể được cập nhật. Trước khi release thật, hãy đối chiếu tài liệu Sonatype và phiên bản plugin đang dùng; luôn giữ publishing token và private signing key ở hai vùng bí mật riêng biệt.
