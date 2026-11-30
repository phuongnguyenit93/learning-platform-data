# Vai trò của chữ ký GPG/PGP đối với artifact xuất bản

## 1. Vì sao một JAR cần chữ ký?

Một nhóm phát hành thư viện JVM lên Maven Central. Người dùng tải được JAR có đúng tọa độ GAV và checksum khớp với tệp đi kèm. Nhưng còn một câu hỏi quan trọng: **ai đã tạo và ký bản phát hành này?** Nếu chỉ có một giá trị hash được đặt cạnh JAR, người dùng có thể phát hiện dữ liệu bị thay đổi so với giá trị hash đã nhận, nhưng không thể chỉ từ hash biết ai chịu trách nhiệm cho nội dung đó.

Chữ ký số OpenPGP (thường được gọi là chữ ký GPG/PGP trong hệ sinh thái Maven) bổ sung lớp xác minh bằng cặp khóa bất đối xứng. Nhà phát hành dùng **khóa bí mật** để ký nội dung; người nhận dùng **khóa công khai** tương ứng để kiểm tra chữ ký. Khi chữ ký hợp lệ, người nhận có bằng chứng rằng nội dung đang kiểm tra khớp với nội dung đã được ký bằng khóa bí mật tương ứng.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, chữ ký là một phần của quy trình xuất bản thư viện JVM có nguồn gốc rõ ràng. Nó hỗ trợ người tiêu thụ kiểm tra tính toàn vẹn và liên kết artifact với khóa ký của publisher; đồng thời giúp pipeline phát hành tạo ra một bộ tệp có thể kiểm chứng sau khi tải xuống.

Sau bài học, bạn có thể:

- Phân biệt checksum với chữ ký số và hiểu giới hạn của từng cơ chế.
- Giải thích vai trò khóa bí mật, khóa công khai, User ID, key ID và fingerprint.
- Tạo chữ ký tách rời .asc, công bố khóa công khai và xác minh chữ ký bằng GnuPG.
- Hiểu yêu cầu chữ ký của Maven Central và cách kiểm tra tệp trong một release.
- Tích hợp ký artifact vào Maven GPG Plugin hoặc Gradle Signing Plugin.
- Quản lý khóa, passphrase và secret trong CI/CD mà không để lộ khóa bí mật.

## 2. Chữ ký số hoạt động như thế nào?

GPG là cách gọi thông dụng của **GnuPG**, một triển khai của chuẩn OpenPGP. OpenPGP định nghĩa định dạng dữ liệu và cơ chế mật mã; GnuPG cung cấp công cụ tạo khóa, ký, xác minh và quản lý khóa.

Một quy trình ký và xác minh đơn giản:

```mermaid
flowchart TD
    A["Publisher hoàn tất JAR và POM"] --> B["GPG dùng khóa bí mật để ký"]
    B --> C["Tạo chữ ký tách rời .asc"]
    C --> D["Phân phối JAR/POM và chữ ký"]
    E["Consumer lấy khóa công khai"] --> F["Xác minh fingerprint và danh tính khóa"]
    D --> G["GPG kiểm tra chữ ký trên đúng tệp"]
    F --> G
    G --> H{"Chữ ký hợp lệ?"}
    H -->|"Có"| I["Nội dung khớp với chữ ký của khóa này"]
    H -->|"Không"| J["Từ chối hoặc điều tra artifact"]
```

Ở mức khái niệm, phần mềm ký tính toán thông tin băm của dữ liệu rồi dùng khóa bí mật để tạo chữ ký mật mã trên giá trị đó. Người nhận dùng khóa công khai để kiểm tra. Nếu chỉ một byte của tệp đã ký bị thay đổi, phép xác minh sẽ thất bại.

Chữ ký OpenPGP **không mã hóa JAR** và không che nội dung. Bất kỳ ai có artifact đều có thể đọc nó; chỉ thao tác xác minh chữ ký mới cần khóa công khai tương ứng. Đây là cơ chế kiểm tra nguồn gốc và tính toàn vẹn, không phải cơ chế giữ bí mật.

### Ba khái niệm không nên nhầm lẫn

| Cơ chế | Kiểm tra điều gì? | Cần gì để tin cậy? | Giới hạn |
| --- | --- | --- | --- |
| **Checksum** như SHA-256 | Byte hiện tại có cho ra giá trị băm mong đợi không? | Giá trị hash tham chiếu phải đến từ nguồn đáng tin hoặc được bảo vệ độc lập | Không chứng minh ai đã tạo artifact |
| **Chữ ký OpenPGP/GPG** | Nội dung có khớp với chữ ký được tạo bằng khóa bí mật tương ứng không? | Khóa công khai và fingerprint phải được xác thực là thuộc publisher mong đợi | Chữ ký hợp lệ không chứng minh mã an toàn hoặc không có lỗi |
| **HTTPS/TLS** | Kết nối tới máy chủ có được bảo vệ và xác thực theo chứng thư TLS không? | Chuỗi chứng thư và tên máy chủ hợp lệ | Không tự chứng minh người phát hành artifact là ai |
| **Provenance/SBOM** | Artifact được build từ nguồn, quy trình và dependency nào; chứa thành phần nào? | Bằng chứng cần được ký, lưu trữ và kiểm chứng đúng | Không thay thế việc xác minh chữ ký của artifact |

Ví dụ: nếu một JAR và tệp SHA-256 đều bị thay thế trên cùng một máy chủ bị xâm nhập, người tải có thể nhận JAR mới cùng checksum mới và phép so sánh vẫn khớp. Nếu chữ ký được tạo bằng khóa bí mật mà kẻ tấn công không có, chữ ký cũ sẽ không xác minh được với JAR đã thay đổi. Tuy nhiên, nếu khóa bí mật bị đánh cắp, kẻ tấn công có thể ký một artifact khác; vì thế quản lý khóa là một phần cốt lõi của bảo mật phát hành.

## 3. Khóa OpenPGP, User ID, key ID và fingerprint

### 3.1. Cặp khóa

Một cặp khóa gồm:

- **Khóa bí mật (secret/private key):** chỉ publisher được phép sử dụng để tạo chữ ký. Phải được bảo vệ bằng passphrase và quyền truy cập phù hợp.
- **Khóa công khai (public key):** có thể phân phối cho người tiêu thụ. Dùng để xác minh chữ ký và không thể dùng thay khóa bí mật để ký.

Khóa công khai và khóa bí mật có quan hệ mật mã. Người nhận dùng khóa công khai để xác minh chữ ký được tạo bằng khóa bí mật tương ứng.

### 3.2. User ID

User ID thường chứa tên, địa chỉ email và đôi khi có phần chú thích. Ví dụ minh họa:

```text
Example Library Maintainer <release@example.org>
```

User ID giúp con người đọc thông tin khóa. Tuy nhiên, một dòng tên/email trên khóa không tự chứng minh người đó là chủ sở hữu tên miền hoặc maintainer của dự án. Người dùng cần xác minh mối liên hệ này qua một kênh độc lập.

### 3.3. Key ID và fingerprint

**Key ID** là định danh rút gọn của khóa, thuận tiện khi nhập lệnh hoặc cấu hình plugin. **Fingerprint** là chuỗi định danh dài hơn được tính từ dữ liệu khóa công khai và là giá trị nên dùng để đối chiếu danh tính khóa.

Không nên xác nhận khóa chỉ bằng 8 ký tự cuối của key ID. Có thể có va chạm hoặc nhầm lẫn khi dùng short ID. Khi xác minh publisher, hãy đối chiếu toàn bộ fingerprint qua kênh tin cậy, ví dụ website chính thức của dự án, tài liệu phát hành đã ký hoặc thông báo release được công bố qua một kênh độc lập.

Các lệnh xem khóa:

```bash
# Liệt kê khóa bí mật mà tài khoản hiện tại có quyền sử dụng
gpg --list-secret-keys --keyid-format long

# Hiển thị fingerprint của một khóa công khai
gpg --fingerprint KEY_ID

# Xem fingerprint của tệp khóa công khai đã tải
gpg --show-keys --with-fingerprint publisher-public.asc
```

Thay KEY_ID bằng định danh khóa thực tế. Không đưa khóa bí mật hoặc passphrase vào lệnh ví dụ hay log.

## 4. Tạo và quản lý khóa ký

### 4.1. Cài GnuPG và xác nhận công cụ

Cài GnuPG từ nguồn chính thức hoặc trình quản lý gói đáng tin cậy của hệ điều hành. Sau đó xác nhận:

```bash
gpg --version
```

Trên máy build, bảo đảm gpg có trong PATH nếu plugin Maven hoặc Gradle được cấu hình để gọi GnuPG cài trên hệ thống. Ghi nhận phiên bản công cụ trong môi trường phát hành để có thể điều tra khi quy trình ký thay đổi.

### 4.2. Tạo cặp khóa

Lệnh tương tác:

```bash
gpg --full-generate-key
```

Trong trình hướng dẫn, publisher chọn loại khóa và độ dài phù hợp với chính sách bảo mật, nhập User ID có thể nhận diện, đặt thời hạn khóa và thiết lập passphrase mạnh. Sonatype có ví dụ RSA 3072-bit trong hướng dẫn GPG của họ; lựa chọn thuật toán thực tế cần tương thích với công cụ ký, bộ xác minh của Central và chính sách mật mã của tổ chức.

Không dùng tên hoặc email giả để tạo cảm giác xác thực. User ID nên nhất quán với danh tính phát hành của dự án; việc liên kết User ID với publisher vẫn cần được xác minh độc lập.

Sau khi tạo, liệt kê khóa và lưu fingerprint:

```bash
gpg --list-secret-keys --keyid-format long
gpg --fingerprint KEY_ID
```

Hãy lưu fingerprint trong hồ sơ phát hành hoặc tài liệu bảo mật của dự án để các maintainer và consumer có nguồn đối chiếu chính thức.

### 4.3. Bảo vệ khóa bí mật và passphrase

Khóa bí mật là năng lực tạo chữ ký đại diện cho publisher. Nếu khóa bị lộ, người khác có thể ký artifact giả mạo bằng khóa đó cho tới khi khóa bị thu hồi hoặc bị xem là không còn đáng tin.

Các nguyên tắc cần áp dụng:

- Không commit khóa bí mật, bản export secret key hoặc passphrase vào Git.
- Không đặt passphrase dạng rõ trong POM, settings.xml, gradle.properties được commit hoặc script phát hành.
- Bảo vệ thư mục GnuPG, bản sao lưu khóa và revocation certificate bằng quyền truy cập chặt chẽ.
- Dùng passphrase mạnh; cân nhắc thiết bị phần cứng hoặc agent phù hợp với mô hình vận hành.
- Giới hạn tài khoản, runner và job CI có quyền sử dụng khóa ký.
- Không bật debug hoặc in biến môi trường chứa secret ra log.
- Tách quyền ký artifact khỏi token dùng upload lên Central Portal; hai loại quyền phục vụ hai thao tác khác nhau.

GnuPG thường tạo revocation certificate khi tạo khóa. Lưu bản này ở nơi an toàn, tách khỏi máy build và chỉ sử dụng khi cần thu hồi khóa. Không xóa bản sao duy nhất của revocation certificate.

### 4.4. Công bố khóa công khai

Consumer phải có khóa công khai để kiểm tra chữ ký. Có thể xuất khóa công khai ở dạng ASCII-armored:

```bash
gpg --armor --export KEY_ID > publisher-public.asc
```

Publisher có thể phân phối khóa qua keyserver được hỗ trợ. Ví dụ theo hướng dẫn Central:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys KEY_ID
```

Consumer có thể lấy khóa:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys KEY_ID
gpg --fingerprint KEY_ID
```

Sonatype hiện liệt kê các keyserver như keyserver.ubuntu.com, keys.openpgp.org và pgp.mit.edu trong hướng dẫn GPG của Central. Chính sách và khả năng đồng bộ keyserver có thể thay đổi; hãy xem tài liệu hiện hành trước khi chọn nơi công bố.

**Keyserver chỉ phân phối khóa, không tự xác nhận người sở hữu khóa.** Kẻ tấn công cũng có thể tải một khóa mang tên hoặc email giống publisher lên keyserver. Vì vậy, sau khi nhận khóa, consumer phải so fingerprint với giá trị được công bố qua kênh chính thức độc lập. Nếu hai fingerprint không khớp, không tiếp tục tin khóa chỉ vì User ID trông quen thuộc.

## 5. Chữ ký tách rời .asc

### 5.1. Tạo chữ ký

Với một artifact đã hoàn tất, có thể tạo chữ ký tách rời ASCII-armored:

```bash
gpg --armor --detach-sign report-core-1.2.0.jar
```

GnuPG tạo tệp:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
```

--detach-sign tạo chữ ký nằm trong tệp riêng, còn --armor chuyển chữ ký sang dạng văn bản ASCII để thuận tiện lưu trữ và phân phối. Tệp .asc không chứa bản sao của JAR; nó là chữ ký gắn với nội dung cụ thể của JAR đó.

### 5.2. Xác minh chữ ký

Sau khi tải JAR, tệp chữ ký và khóa công khai:

```bash
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
```

Đưa rõ cả hai tên tệp: tệp chữ ký đứng trước, dữ liệu đã ký đứng sau. Không dựa vào cơ chế tự đoán tên tệp khi chỉ truyền một tham số.

Kết quả hợp lệ thường có thông tin tương tự:

```text
gpg: Signature made ...
gpg:                using RSA key ...
gpg: Good signature from "Example Library Maintainer <release@example.org>"
```

Đây là output minh họa, không phải output cố định cho mọi phiên bản GnuPG. Nếu GPG báo Good signature nhưng đồng thời cảnh báo khóa không được xác nhận hoặc User ID chưa được tin cậy, điều đó có nghĩa phép kiểm tra mật mã thành công nhưng danh tính người ký chưa được xác thực theo mô hình tin cậy hiện tại.

**Hai việc phải hoàn thành:** (1) xác minh chữ ký hợp lệ với khóa công khai, (2) đối chiếu fingerprint của khóa đó với fingerprint publisher đã công bố qua kênh tin cậy. Chỉ bước đầu là chưa đủ để kết luận đúng nhà phát hành.

### 5.3. Chữ ký thay đổi khi artifact thay đổi

Nếu publisher ký JAR rồi tiếp tục sửa nội dung, đóng gói lại hoặc chạy một plugin làm thay đổi byte của JAR, chữ ký cũ sẽ không còn hợp lệ. Quy trình nên theo thứ tự:

1. Hoàn tất source, build, kiểm thử và đóng gói.
2. Kiểm tra các tệp JAR, POM, sources JAR và Javadoc JAR cuối cùng.
3. Sinh checksum và chữ ký cho đúng các tệp sẽ phát hành.
4. Không chỉnh sửa lại các tệp đã ký.
5. Xác minh chữ ký trên chính bundle cuối cùng trước khi upload.

Không ký một file trung gian rồi upload một file khác có cùng tên. Tên file giống nhau không có nghĩa nội dung byte giống nhau.

## 6. Yêu cầu chữ ký và checksum khi xuất bản lên Maven Central

Theo tài liệu yêu cầu công bố hiện hành của Sonatype, các tệp artifact được triển khai cần có chữ ký GPG/PGP đi kèm dưới dạng .asc. Với một thư viện JAR thông thường, bộ tệp có thể gồm:

```text
report-core-1.2.0.pom
report-core-1.2.0.pom.asc
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
report-core-1.2.0-sources.jar
report-core-1.2.0-sources.jar.asc
report-core-1.2.0-javadoc.jar
report-core-1.2.0-javadoc.jar.asc
```

Mỗi chữ ký .asc phải tương ứng với đúng tệp được ký. Chữ ký của JAR không thể dùng thay chữ ký POM hoặc sources JAR.

### 6.1. Checksum sidecar và chữ ký .asc

Sonatype hiện yêu cầu checksum .md5 và .sha1 cho các tệp triển khai; .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc theo trang requirements. Vì MD5 và SHA-1 không còn phù hợp để làm bằng chứng chống giả mạo trong môi trường có đối thủ chủ động, nên ưu tiên kiểm tra thêm SHA-256 hoặc SHA-512 khi có.

Ví dụ một phần bộ tệp:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.md5
report-core-1.2.0.jar.sha1
report-core-1.2.0.jar.sha256
report-core-1.2.0.jar.sha512
report-core-1.2.0.jar.asc
```

Phân biệt:

| Tệp | Vai trò |
| --- | --- |
| .md5, .sha1, .sha256, .sha512 | Giá trị băm của nội dung để phát hiện khác biệt byte |
| .asc | Chữ ký OpenPGP được tạo bằng khóa bí mật |

Theo yêu cầu Central, tệp .asc không cần checksum sidecar; các tệp checksum cũng không cần tệp chữ ký .asc. Checksum và chữ ký không thay thế cho nhau. Nếu plugin công bố tạo checksum tự động, publisher vẫn phải bảo đảm chữ ký được tạo và đi kèm với từng artifact/POM tương ứng.

### 6.2. Central Publishing Maven Plugin không tự ký thay GPG Plugin

central-publishing-maven-plugin hỗ trợ tạo bundle và sinh các checksum được chấp nhận theo cấu hình mặc định, nhưng không tự tạo mọi tệp chữ ký GPG/PGP cần thiết. Publisher vẫn cần tích hợp công cụ ký riêng và kiểm tra bundle đầu ra.

Với dự án dùng Gradle, Gradle Signing Plugin có thể ký publication và thêm chữ ký vào các tệp được publish. Dù dùng công cụ nào, cần kiểm tra danh sách tệp thực tế trong bundle; đừng suy ra rằng chỉ vì task publish thành công thì toàn bộ chữ ký đã có và hợp lệ.

## 7. Tích hợp ký với Maven GPG Plugin

### 7.1. Cấu hình plugin

Maven GPG Plugin ký artifact chính, POM và các artifact đính kèm để triển khai. Ví dụ dưới đây dùng phiên bản 3.2.8 theo tài liệu plugin tại thời điểm biên soạn:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>3.2.8</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                    <configuration>
                        <bestPractices>true</bestPractices>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Plugin cần GnuPG được cài và có thể được gọi từ môi trường chạy Maven nếu dùng GPG Signer mặc định. Goal sign được gắn vào phase verify; khi chạy lifecycle tới phase đó, plugin tạo chữ ký cho artifact, POM và các tệp đính kèm đã được chuẩn bị.

### 7.2. Passphrase trên máy lập trình viên và trong CI

Trên workstation tương tác, nên dùng gpg-agent để quản lý việc mở khóa và nhập passphrase qua pinentry. Cách này giúp tránh đưa bí mật vào lệnh, lịch sử terminal hoặc tệp cấu hình dự án.

Trong CI không có giao diện tương tác, Maven GPG Plugin hỗ trợ truyền passphrase qua biến môi trường; mặc định tên biến là MAVEN_GPG_PASSPHRASE trong các phiên bản mới. Hãy đưa biến này vào secret store của CI và chỉ cấp cho job phát hành được bảo vệ.

Không dùng:

```bash
# Không làm theo: passphrase sẽ xuất hiện trong command line/history
mvn verify -Dgpg.passphrase=plain-text-secret
```

Không đặt passphrase dạng rõ trong POM hoặc settings.xml. Plugin phiên bản mới đánh dấu các cách cấu hình passphrase cũ là deprecated và khuyến nghị gpg-agent hoặc biến môi trường. Tùy chọn bestPractices giúp plugin từ chối một số cách xử lý secret không an toàn; nên bật và điều chỉnh pipeline tương ứng.

### 7.3. Xác định đúng khóa khi máy có nhiều keypair

Nếu tài khoản GPG có nhiều khóa, không nên để build tự chọn một khóa ngẫu nhiên hoặc phụ thuộc vào thứ tự keyring. Có thể chỉ định key name/key ID qua cấu hình plugin hoặc thuộc tính phù hợp, rồi kiểm tra log và chữ ký được tạo ra có fingerprint mong đợi.

Không lưu private key trong source repository chỉ để build có thể tìm thấy nó. Nếu CI cần dùng khóa, cung cấp vật liệu khóa qua secret manager hoặc môi trường ký cô lập, hạn chế quyền đọc và xóa khỏi runner sau khi hoàn tất theo chính sách tổ chức.

## 8. Tích hợp ký với Gradle Signing Plugin

Gradle có Signing Plugin tích hợp, hỗ trợ chữ ký OpenPGP và có thể ký các Maven publication. Ví dụ Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.example.platform"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Đây là ví dụ phần ký publication, chưa phải cấu hình hoàn chỉnh để publish lên Central Portal. Dự án vẫn cần cấu hình Maven publication, sources/Javadoc, metadata, checksum và dịch vụ upload phù hợp.

Trong CI, có thể cung cấp khóa ASCII-armored và passphrase qua secret store Gradle Project Property như:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

Không lưu các giá trị thật vào gradle.properties trong repository. Nếu muốn dùng GnuPG agent thay vì khóa PGP trong bộ nhớ, Gradle Signing Plugin có phương thức useGpgCmd(); cách cấu hình phụ thuộc môi trường và cần có GnuPG trên máy build.

Khi gọi sign(publishing.publications["mavenJava"]), Gradle tạo task ký publication và gắn chữ ký vào các artifact/metadata được publish. Sau khi build, kiểm tra tệp .asc nằm cạnh đúng JAR và POM; đồng thời xác minh ít nhất một bộ artifact bằng GPG trước khi phát hành.

## 9. Quản lý thời hạn, thay đổi và thu hồi khóa

Khóa ký cần có vòng đời được quản trị giống một credential quan trọng:

1. **Thời hạn:** đặt thời hạn khóa theo chính sách, theo dõi ngày hết hạn và lên lịch gia hạn hoặc chuyển khóa trước khi phát hành bị gián đoạn.
2. **Sao lưu:** bảo vệ khóa bí mật, bản sao lưu và revocation certificate ở nơi riêng biệt, có quyền truy cập hạn chế.
3. **Luân chuyển:** khi thay khóa, công bố fingerprint mới qua website/tài liệu chính thức và giữ thông tin về khóa cũ để consumer có thể kiểm tra release lịch sử.
4. **Thu hồi:** nếu khóa bị lộ hoặc không còn an toàn, dùng revocation certificate để thu hồi, công bố trạng thái thu hồi và dừng ký bằng khóa đó.
5. **Điều tra:** xác định những release nào được ký trong khoảng thời gian có khả năng khóa bị xâm phạm; phối hợp thông báo và phát hành bản thay thế nếu cần.

Không xóa khóa cũ khỏi mọi nơi mà không có kế hoạch. Người tiêu thụ có thể cần khóa công khai và trạng thái của nó để kiểm tra các bản phát hành trước đó. Việc thu hồi cần được truyền đạt rõ ràng để người dùng hiểu chữ ký nào còn được tin cậy theo chính sách.

### Lưu ý về signing subkey

OpenPGP hỗ trợ subkey để tách quyền ký, mã hóa và xác thực khỏi khóa chính. Gradle Signing Plugin hỗ trợ subkey theo tài liệu của Gradle. Tuy nhiên, tài liệu GPG hiện hành của Sonatype có ghi chú rằng một số luồng Maven/Central có thể không nhận diện chữ ký được tạo bởi signing subkey và hướng dẫn kiểm tra khả năng xác minh bằng khóa chính.

Vì vậy, khi chuẩn bị release cho Central, hãy kiểm tra chữ ký bằng chính công cụ và yêu cầu tương thích của luồng công bố đang dùng. Không tự ý xóa hoặc thu hồi subkey đang được sử dụng mà chưa hiểu tác động tới các chữ ký và khóa đã phân phối; nếu cần chuyển sang khóa khác, lập kế hoạch, kiểm tra thử và công bố fingerprint phù hợp.

## 10. Quy trình kiểm chứng một release từ góc nhìn consumer

Giả sử consumer tải:

```text
report-core-1.2.0.jar
report-core-1.2.0.jar.asc
report-core-1.2.0.jar.sha256
```

Một quy trình xác minh hợp lý:

### Bước 1. Lấy khóa công khai và đối chiếu fingerprint

Nhận khóa từ keyserver hoặc file do publisher phân phối, sau đó xem fingerprint:

```bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys KEY_ID
gpg --fingerprint KEY_ID
```

Đối chiếu toàn bộ fingerprint với giá trị đã được publisher công bố qua website hoặc kênh release độc lập. Không lấy fingerprint từ cùng một nguồn không xác minh rồi coi đó là bằng chứng độc lập.

### Bước 2. Kiểm tra chữ ký

```bash
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
```

Nếu chữ ký không hợp lệ, thiếu khóa công khai, khóa hết hạn hoặc đã bị thu hồi, dừng quá trình chấp nhận artifact và điều tra theo trạng thái GPG trả về. Nếu GPG báo chữ ký tốt nhưng khóa chưa được tin cậy, cần hoàn tất xác minh fingerprint trước khi kết luận danh tính publisher.

### Bước 3. So checksum mạnh

Trên Linux:

```bash
sha256sum report-core-1.2.0.jar
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.2.0.jar -Algorithm SHA256
```

So sánh giá trị với checksum SHA-256 lấy từ nguồn tham chiếu đáng tin. Chữ ký và checksum là hai phép kiểm tra bổ sung; nếu chữ ký hợp lệ và fingerprint đúng, chữ ký đã cung cấp bằng chứng mạnh về nội dung được khóa đó ký. Checksum vẫn hữu ích để phát hiện lỗi tải, cache hoặc sao chép.

### Bước 4. Kiểm tra các tệp còn lại

Lặp lại quy trình với POM, sources JAR, Javadoc JAR và các artifact đính kèm khác. Một chữ ký hợp lệ của JAR chính không tự xác minh chữ ký của POM hoặc sources JAR.

### Bước 5. Ghi lại kết quả

Lưu GAV, URL tải, fingerprint, trạng thái chữ ký, checksum đã đối chiếu, phiên bản GPG và thời điểm xác minh trong hồ sơ build hoặc quy trình quản trị dependency. Điều này giúp tái hiện kết quả khi cần điều tra một bản phát hành sau nhiều tháng.

## 11. Lỗi thường gặp khi ký và xác minh

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| No public key | Máy chưa có khóa công khai tương ứng | Lấy khóa theo key ID/fingerprint và xác minh fingerprint qua kênh tin cậy |
| BAD signature | Tệp bị thay đổi, sai tệp đi kèm hoặc chữ ký không thuộc artifact đó | Kiểm tra đúng cặp .asc/artifact; tải lại từ nguồn tin cậy và điều tra nếu vẫn lỗi |
| Good signature nhưng báo trust chưa xác định | GPG chưa có đủ thông tin để xác nhận User ID thuộc người mong đợi | Đối chiếu fingerprint với nguồn độc lập; không chỉ dựa vào tên/email |
| No secret key khi ký | Máy build không có khóa bí mật hoặc plugin dùng sai key ID | Kiểm tra keyring/secret store, fingerprint và quyền truy cập của job |
| Bad passphrase hoặc agent không mở khóa | Passphrase sai, agent chưa được nạp hoặc CI chạy non-interactive | Kiểm tra GPG agent, biến môi trường secret và chế độ batch |
| Không có tệp .asc trong bundle | Plugin chưa được gắn vào lifecycle hoặc publication chưa được cấu hình ký | Kiểm tra task sign, phase verify hoặc cấu hình Signing Plugin |
| Central từ chối bundle vì thiếu signature | Một hoặc nhiều artifact/POM không có chữ ký tương ứng | Liệt kê mọi file sẽ upload và kiểm tra file .asc đi kèm từng file |
| Chữ ký đúng trước deploy nhưng sai sau đó | Artifact bị sửa sau khi ký hoặc bundle không dùng đúng output đã ký | Ký sau bước đóng gói cuối cùng và kiểm tra bundle cuối |
| Key expired/revoked | Khóa hết hạn hoặc đã bị thu hồi | Xác minh trạng thái khóa, cập nhật kế hoạch khóa và thông báo release |
| Chữ ký từ subkey không được luồng Central chấp nhận | Khác biệt tương thích giữa công cụ ký và bộ xác minh | Đối chiếu hướng dẫn Sonatype hiện hành, kiểm thử toolchain và chọn cấu hình tương thích |

Không tự bỏ qua lỗi chữ ký chỉ để hoàn tất phát hành. Nếu chưa xác định được nguyên nhân, giữ bundle ở trạng thái chưa publish và xử lý trước khi công bố.

## 12. Tình huống thực tế: ký một release trong CI/CD

Nhóm Example Platform phát hành report-core:1.2.0. Pipeline có các bước:

1. Checkout commit/tag đã được review.
2. Build JAR, sources JAR, Javadoc JAR và POM.
3. Chạy unit test, kiểm tra metadata và xác nhận GAV.
4. Dùng secret/agent của job release để ký từng artifact và POM.
5. Tạo hoặc kiểm tra checksum theo yêu cầu Central.
6. Xác minh chữ ký và fingerprint trong môi trường kiểm tra.
7. Đóng bundle, upload lên Central Portal và xử lý trạng thái validation.
8. Sau khi publish, tải một bản từ repository công khai và kiểm tra lại chữ ký/checksum như consumer.

```mermaid
flowchart TD
    A["Commit/tag được duyệt"] --> B["CI build + test"]
    B --> C["JAR, POM, sources, Javadoc"]
    C --> D["Kiểm tra GAV và metadata"]
    D --> E["Ký bằng khóa release"]
    E --> F["Checksum và kiểm tra bundle"]
    F --> G["Verify .asc + fingerprint"]
    G --> H["Upload Central Portal"]
    H --> I["Validation và publish"]
    I --> J["Consumer-side verification"]
```

Khóa ký chỉ được cung cấp cho job release đã được bảo vệ, không cho mọi pull request. Nếu job kiểm thử chạy từ nhánh ngoài hoặc mã không đáng tin có thể truy cập secret, kẻ tấn công có thể trích xuất khóa. Tách quyền ký và quyền publish, dùng runner có kiểm soát, yêu cầu phê duyệt release và giới hạn thời gian tồn tại của secret giúp giảm phạm vi rủi ro.

Chữ ký chứng minh nội dung khớp với khóa ký; provenance hoặc attestation có thể bổ sung bằng chứng về commit, workflow và môi trường tạo artifact. Kết hợp các cơ chế này giúp tăng khả năng truy vết nhưng không thay thế kiểm thử phần mềm, quét lỗ hổng hay review mã nguồn.

## 13. Bài tập tự kiểm tra

1. Vì sao checksum SHA-256 khớp vẫn chưa đủ để kết luận artifact do đúng publisher phát hành?
2. Một chữ ký .asc xác minh thành công, nhưng GPG cảnh báo khóa chưa được tin cậy. Bạn cần làm gì trước khi chấp nhận publisher?
3. Vì sao phải có chữ ký riêng cho POM, JAR, sources JAR và Javadoc JAR?
4. Nếu một plugin sửa JAR sau khi GPG ký, kết quả xác minh sẽ như thế nào? Quy trình build cần sắp xếp lại ra sao?
5. Trong CI, vì sao không nên truyền passphrase trực tiếp qua tham số dòng lệnh Maven?
6. Gradle Signing Plugin có thể ký một Maven publication bằng cách nào? Tại sao vẫn cần kiểm tra các file .asc sau khi build?
7. Nếu signing key bị lộ, nhóm phát hành cần làm gì với khóa, các release cũ và thông báo cho consumer?

**Gợi ý trả lời:** (1) Hash chỉ so sánh nội dung với giá trị băm; nó không gắn dữ liệu với danh tính publisher nếu nguồn hash không được xác thực. (2) Xác minh toàn bộ fingerprint qua kênh độc lập, rồi mới đánh giá danh tính khóa. (3) Mỗi tệp có nội dung khác nhau và cần chữ ký ràng buộc với đúng byte của tệp đó. (4) Chữ ký cũ sẽ không hợp lệ; phải hoàn tất đóng gói trước rồi ký lại và kiểm tra bundle cuối. (5) Passphrase có thể xuất hiện trong lịch sử lệnh hoặc log; dùng agent hoặc secret qua môi trường an toàn. (6) Dùng sign(publishing.publications["mavenJava"]); kiểm tra output để bảo đảm mỗi artifact/POM có chữ ký tương ứng. (7) Dừng sử dụng khóa, thu hồi khóa bằng revocation certificate, phát hành khóa thay thế và thông báo fingerprint/trạng thái release bị ảnh hưởng qua kênh chính thức.

## 14. Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu sources/Javadoc, checksum, chữ ký GPG/PGP và POM khi triển khai artifact.
- [Sonatype Central — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo khóa, ký file, phân phối khóa công khai, thời hạn khóa và lưu ý tương thích.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): tích hợp ký artifact vào lifecycle Maven, dùng gpg-agent và passphrase trong CI.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): tham số ký, bestPractices, signer và quản lý secret.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): ký OpenPGP, cấu hình khóa và ký Maven publication.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): cú pháp xác minh chữ ký tách rời và các lưu ý khi gọi gpg --verify.
- [Sonatype Central — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): vai trò của Central Publishing Maven Plugin và các bước cần chuẩn bị trước upload.

**Điểm cần nhớ:** checksum cho biết dữ liệu có khớp một giá trị băm; chữ ký OpenPGP cho biết dữ liệu có khớp với chữ ký của một khóa; fingerprint đã được xác minh mới giúp gắn khóa đó với publisher mong đợi. Trong quy trình Maven Central, hãy ký từng artifact và POM sau khi hoàn tất build, bảo vệ khóa bí mật, kiểm tra bundle cuối và xác minh lại từ góc nhìn consumer.
