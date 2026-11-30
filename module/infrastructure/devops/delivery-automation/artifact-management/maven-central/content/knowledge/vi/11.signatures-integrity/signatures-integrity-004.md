# Công bố khóa công khai và kiểm tra khả năng xác minh chữ ký

Khi phát hành thư viện JVM lên Maven Central, nhà phát hành cần giúp người tiêu thụ kiểm tra artifact có đúng là nội dung đã được ký bởi khóa phát hành dự kiến hay không. Cơ chế phổ biến trong hệ sinh thái Maven là **chữ ký số OpenPGP** đi kèm artifact dưới dạng chữ ký tách rời. Để kiểm tra được chữ ký, người nhận phải có khóa công khai tương ứng và phải xác minh rằng khóa đó thực sự thuộc về nhà phát hành.

Vì vậy, công việc không dừng ở việc chạy lệnh ký. Nhóm cần tạo và bảo vệ cặp khóa, công bố khóa công khai ở nơi có thể truy xuất, xác minh fingerprint qua một kênh đáng tin cậy, ký đúng các tệp release và thử xác minh từ môi trường độc lập. Đây là một phần của quy trình bảo đảm tính toàn vẹn và nguồn gốc artifact.

## 1. Chữ ký số, khóa công khai và checksum

OpenPGP sử dụng một cặp khóa có quan hệ mật mã:

- **Khóa riêng (private key):** được giữ bí mật và dùng để tạo chữ ký. Chỉ người hoặc hệ thống được ủy quyền mới được sử dụng.
- **Khóa công khai (public key):** được phân phối cho người nhận để kiểm tra chữ ký tạo bởi khóa riêng tương ứng.
- **Fingerprint:** dấu vân tay của khóa công khai, dùng để nhận diện khóa và đối chiếu qua kênh độc lập.

Khi ký một tệp, công cụ tạo chữ ký từ nội dung tệp và khóa riêng. Người nhận dùng khóa công khai để kiểm tra chữ ký có khớp với nội dung đang có hay không.

~~~text
Nhà phát hành
    |
    | 1. Tạo artifact
    v
date-kit-1.2.0.jar
    |
    | 2. Ký bằng private key
    v
date-kit-1.2.0.jar.asc

Người tiêu thụ
    |
    | 3. Lấy public key và đối chiếu fingerprint
    v
Public key của nhà phát hành
    |
    | 4. Xác minh chữ ký với artifact đã tải
    v
Kết quả xác minh
~~~

### Chữ ký khác checksum như thế nào?

| Cơ chế | Kiểm tra điều gì? | Giới hạn |
| --- | --- | --- |
| SHA-256/SHA-512 checksum | Nội dung tệp có khớp giá trị hash được cung cấp hay không | Nếu kẻ tấn công thay được cả artifact và checksum ở cùng nguồn, checksum không chứng minh ai phát hành tệp |
| OpenPGP signature | Nội dung tệp có khớp chữ ký được tạo bởi khóa riêng tương ứng hay không | Cần xác minh fingerprint và mối liên hệ giữa khóa công khai với nhà phát hành |

Checksum hữu ích để phát hiện lỗi truyền tải hoặc thay đổi dữ liệu. Chữ ký số bổ sung bằng chứng mật mã về khóa đã ký nội dung. Hai cơ chế bổ trợ nhau, không thay thế nhau.

Một chữ ký hợp lệ cũng **không tự chứng minh phần mềm an toàn**. Nó chứng minh nội dung phù hợp với chữ ký của một khóa; người nhận vẫn phải xác định khóa đó có thuộc nhà phát hành đáng tin cậy và phiên bản đó có phù hợp nhu cầu hay không.

## 2. Tạo và nhận diện cặp khóa OpenPGP

Nhóm phát hành có thể sử dụng GnuPG (GPG) để tạo và quản lý khóa OpenPGP. Ví dụ lệnh tương tác:

~~~bash
gpg --full-generate-key
~~~

Trong trình hướng dẫn, chọn loại khóa, độ dài hoặc tham số theo chính sách bảo mật và khả năng tương thích của công cụ phát hành. Tạo user ID phản ánh danh tính phát hành phù hợp; thiết lập passphrase mạnh cho khóa riêng nếu quy trình sử dụng yêu cầu. Thông tin tên/email trong user ID là metadata nhận diện, không tự nó chứng minh quyền sở hữu namespace Maven.

Sau khi tạo khóa, liệt kê khóa bí mật:

~~~bash
gpg --list-secret-keys --keyid-format LONG
~~~

Xem fingerprint của khóa:

~~~bash
gpg --fingerprint YOUR_KEY_ID
~~~

Thay YOUR_KEY_ID bằng key ID hoặc fingerprint thực tế. Khi ghi nhận khóa, nên lưu **fingerprint đầy đủ**, thuật toán, ngày tạo, ngày hết hạn (nếu có), chủ thể chịu trách nhiệm và trạng thái khóa. Không chỉ lưu vài ký tự cuối của key ID vì giá trị ngắn có thể gây nhầm lẫn.

### Chọn khóa cho quy trình phát hành

Trước khi sử dụng khóa trong CI/CD, thống nhất:

1. Ai sở hữu và quản lý khóa phát hành?
2. Khóa được lưu ở đâu, ai có quyền sử dụng?
3. Có passphrase hay cơ chế bảo vệ tương đương nào?
4. Khóa có thời hạn và lịch rà soát hay không?
5. Ai có thể thu hồi khóa khi nghi ngờ bị lộ?
6. Fingerprint được công bố ở những kênh nào để người tiêu thụ đối chiếu?

Đối với tổ chức, nên có quy trình bàn giao khi maintainer rời nhóm hoặc thay đổi người phụ trách release. Không để khóa phát hành chỉ tồn tại trên máy cá nhân mà không có kế hoạch duy trì và khôi phục.

## 3. Xuất và công bố khóa công khai

Khóa công khai có thể được xuất ở dạng ASCII-armored để dễ trao đổi và tải lên dịch vụ phân phối khóa:

~~~bash
gpg --armor --export YOUR_KEY_ID > public-key.asc
~~~

Tệp public-key.asc chứa khóa công khai; nó không chứa khóa riêng. Có thể cung cấp tệp này trong tài liệu phát hành hoặc đưa khóa lên keyserver công khai theo yêu cầu của quy trình Maven Central.

Ví dụ gửi khóa lên một keyserver OpenPGP:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys YOUR_KEY_ID
~~~

Địa chỉ trên là ví dụ về keyserver công khai. Hãy kiểm tra hướng dẫn Maven Central và chính sách của tổ chức để chọn dịch vụ được chấp nhận ở thời điểm phát hành. Keyserver có thể đồng bộ chậm; việc gửi khóa thành công không đảm bảo mọi máy nhận có thể truy xuất ngay lập tức.

### Công bố khóa không đồng nghĩa xác minh danh tính

Keyserver chủ yếu phân phối dữ liệu khóa. Việc một khóa xuất hiện trên keyserver **không tự chứng minh** người sở hữu khóa là tổ chức có tên trong user ID. Một người khác cũng có thể tạo khóa với tên hoặc email giống nhau.

Người tiêu thụ cần đối chiếu fingerprint từ một kênh độc lập và đáng tin cậy, ví dụ:

- Tài liệu bảo mật hoặc trang phát hành chính thức của dự án.
- Trang tổ chức có quyền quản trị namespace.
- Kênh thông báo release được tổ chức kiểm soát.
- Hồ sơ nội bộ được duyệt và công bố cho người tiêu thụ.

Không lấy fingerprint từ chính tệp khóa vừa tải rồi xem đó là bằng chứng độc lập. Nếu artifact, khóa công khai và fingerprint đều lấy từ cùng một nguồn đã bị xâm nhập, người nhận chưa có căn cứ để phân biệt khóa thật và khóa giả.

### Kiểm tra khóa đã được công bố

Tải khóa theo fingerprint từ keyserver:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_FULL_FINGERPRINT
~~~

Sau đó xem fingerprint:

~~~bash
gpg --fingerprint YOUR_FULL_FINGERPRINT
~~~

So sánh toàn bộ fingerprint nhận được với giá trị đã công bố qua kênh độc lập. Nếu không khớp, không tiếp tục tin cậy khóa đó để xác minh release.

## 4. Ký artifact bằng chữ ký OpenPGP tách rời

Với một artifact phát hành, chữ ký tách rời thường có đuôi .asc. Ví dụ:

~~~text
date-kit-1.2.0.jar
date-kit-1.2.0.jar.asc
~~~

Chữ ký tách rời cho phép phân phối chữ ký riêng với tệp gốc. Người nhận cần có cả hai tệp để xác minh.

### Ký thủ công bằng GPG

Ví dụ tạo chữ ký ASCII-armored:

~~~bash
gpg --armor --detach-sign \
  --output date-kit-1.2.0.jar.asc \
  date-kit-1.2.0.jar
~~~

Không sửa nội dung JAR sau khi ký. Nếu artifact thay đổi dù chỉ một byte, chữ ký cũ không còn xác minh được.

Trong một release thực tế, cần ký các tệp mà quy trình phát hành yêu cầu, thường gồm POM, JAR chính, sources JAR, Javadoc JAR và các artifact liên quan. Hãy kiểm tra danh sách tệp cuối cùng trong publication/staging thay vì chỉ ký JAR chính rồi giả định toàn bộ release đã được ký.

### Kiểm tra chữ ký ngay sau khi tạo

~~~bash
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

Lệnh phải báo chữ ký hợp lệ với khóa tương ứng. Sau đó xem fingerprint của khóa đã dùng và so sánh với fingerprint release đã được công bố. Kết quả Good signature chỉ xác nhận quan hệ mật mã giữa chữ ký và khóa; nó không tự xác nhận danh tính con người hoặc tổ chức sở hữu khóa.

## 5. Tích hợp ký artifact trong Maven

Maven có thể sử dụng maven-gpg-plugin để ký các artifact được tạo trong lifecycle. Ví dụ cấu hình:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>YOUR_APPROVED_PLUGIN_VERSION</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Thay YOUR_APPROVED_PLUGIN_VERSION bằng phiên bản đã được dự án phê duyệt và ghim. Cấu hình khóa, GPG executable, agent và passphrase phụ thuộc môi trường; tham khảo tài liệu plugin đang sử dụng. Không đặt passphrase hoặc nội dung khóa riêng dạng rõ trong pom.xml.

Chạy lifecycle:

~~~bash
mvn clean verify
~~~

Nếu execution được gắn vào phase verify, Maven sẽ chạy goal ký ở phase đó sau các phase trước. Kiểm tra thư mục target để xác nhận các tệp .asc được tạo cho đúng artifact. Nếu dự án có nhiều module, kiểm tra từng publication/module thay vì chỉ kiểm tra thư mục root.

### Dùng GPG agent hoặc bí mật từ CI

Maven GPG plugin có thể gọi GnuPG trên máy build. Trong CI, cấu hình agent hoặc cơ chế nhập khóa riêng/passphrase từ secret store theo hướng dẫn của plugin và hệ điều hành. Không truyền passphrase qua tham số dòng lệnh dễ lộ trong process list hoặc log. Không commit khóa riêng vào repository.

Nếu Central Publishing Maven Plugin thực hiện đóng gói và upload, việc ký vẫn cần được cấu hình và kiểm tra theo quy trình được hỗ trợ. Không mặc định rằng chỉ cài plugin publish là tự động tạo chữ ký hợp lệ.

## 6. Tích hợp ký artifact trong Gradle

Gradle cung cấp Signing Plugin để ký publication. Với Maven Publish, có thể ký MavenPublication:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "org.example.tools"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "date-kit"
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

Khi cấu hình Signing Plugin, Gradle tạo chữ ký cho artifact thuộc publication được chỉ định. Nếu publication có sources/Javadoc JAR được gắn vào Java component, các artifact liên quan cũng cần được kiểm tra trong kết quả ký.

### Nạp khóa trong bộ nhớ ở CI

Signing Plugin hỗ trợ sử dụng khóa PGP trong bộ nhớ. Ví dụ dưới đây lấy dữ liệu từ biến môi trường do secret store cấp:

~~~kotlin
val signingKey = providers.environmentVariable("SIGNING_KEY").orNull
val signingPassword = providers.environmentVariable("SIGNING_PASSWORD").orNull

signing {
    if (signingKey != null && signingPassword != null) {
        useInMemoryPgpKeys(signingKey, signingPassword)
        sign(publishing.publications["mavenJava"])
    }
}
~~~

SIGNING_KEY trong ví dụ là nội dung khóa riêng được bảo vệ theo định dạng mà Gradle Signing Plugin yêu cầu; SIGNING_PASSWORD là passphrase tương ứng. Không ghi hai giá trị này vào Git, log hoặc artifact. Cần xác định rõ hành vi của pipeline khi biến môi trường bị thiếu: release job nên thất bại nếu chữ ký là điều kiện bắt buộc, thay vì âm thầm publish không ký.

Với dự án nhiều publication, cần chỉ định rõ publication nào phải ký và xác nhận mỗi publication tạo ra đủ tệp chữ ký. Nếu dùng plugin chuyên biệt cho Central Portal, phối hợp Signing Plugin với plugin publish theo tài liệu của phiên bản đang dùng.

## 7. Xác minh chữ ký từ môi trường độc lập

Không chỉ kiểm tra chữ ký ngay trên máy đã tạo nó. Nên có bước kiểm chứng từ một thư mục hoặc máy sạch, nơi artifact và public key được tải như một người tiêu thụ thực tế.

### Quy trình xác minh

1. Tải artifact và tệp chữ ký .asc từ repository.
2. Lấy khóa công khai theo fingerprint đã công bố.
3. Kiểm tra fingerprint của khóa.
4. Xác minh chữ ký cho từng tệp được ký.
5. Đối chiếu checksum nếu release cung cấp.
6. Ghi nhận kết quả và fingerprint đã sử dụng.

Ví dụ với JAR:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_FULL_FINGERPRINT
gpg --fingerprint YOUR_FULL_FINGERPRINT
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
~~~

Lệnh nhận khóa chỉ là một ví dụ; hãy dùng keyserver được quy trình hiện hành chấp nhận. Trước khi tin kết quả, đối chiếu fingerprint in ra với giá trị được công bố từ kênh chính thức độc lập.

### Xác minh nhiều tệp

Với release có POM, JAR chính, source và Javadoc:

~~~bash
gpg --verify date-kit-1.2.0.pom.asc date-kit-1.2.0.pom
gpg --verify date-kit-1.2.0.jar.asc date-kit-1.2.0.jar
gpg --verify date-kit-1.2.0-sources.jar.asc date-kit-1.2.0-sources.jar
gpg --verify date-kit-1.2.0-javadoc.jar.asc date-kit-1.2.0-javadoc.jar
~~~

Danh sách phải khớp các artifact thực tế của module. Module dạng POM/BOM có thể không có JAR chính; không tạo một bước kiểm tra JAR giả định cho mọi loại publication.

### Xác minh checksum

Nếu repository cung cấp SHA-256:

~~~bash
sha256sum date-kit-1.2.0.jar
~~~

So sánh kết quả với giá trị checksum được công bố. Trên Windows có thể dùng Get-FileHash với thuật toán SHA256. Checksum giúp phát hiện sai khác nội dung; chữ ký vẫn là bằng chứng mật mã về khóa đã ký.

## 8. Hiểu đúng kết quả xác minh và mô hình tin cậy

GPG có thể đưa ra các thông báo như:

| Kết quả | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| Good signature | Chữ ký hợp lệ với khóa công khai đang được dùng | Đối chiếu fingerprint và nguồn tin cậy của khóa |
| BAD signature | Nội dung không khớp chữ ký hoặc chữ ký không tương ứng | Dừng sử dụng artifact; tải lại và điều tra thay đổi |
| No public key | Chưa có khóa công khai cần thiết trong keyring | Lấy khóa từ nguồn phù hợp, kiểm tra fingerprint rồi xác minh lại |
| Expired key/signature | Khóa hoặc chữ ký đã hết hạn theo metadata OpenPGP | Kiểm tra thời điểm ký, trạng thái khóa và chính sách chấp nhận |
| Revoked key | Khóa đã bị thu hồi | Kiểm tra thông báo thu hồi và xác định release có còn được tin cậy không |
| Good signature nhưng WARNING về trust | Chữ ký hợp lệ nhưng keyring chưa có mức tin cậy tương ứng | Xác minh fingerprint qua kênh độc lập; không bỏ qua bước xác minh danh tính |

Một khóa công khai được tải từ keyserver có thể có user ID ghi tên công ty, email hoặc tên maintainer. Dòng user ID đó không đủ để chứng minh chủ thể. Cần xác minh fingerprint qua kênh độc lập, đặc biệt khi cài đặt artifact vào hệ thống sản xuất.

**Tính hợp lệ của chữ ký và độ tin cậy của khóa là hai đánh giá riêng.** Một chữ ký có thể hợp lệ về mặt toán học nhưng được tạo bởi khóa không thuộc nhà phát hành mà người dùng mong đợi.

## 9. Quản lý hết hạn, thay đổi và thu hồi khóa

Khóa phát hành cần được quản trị xuyên suốt vòng đời:

- Theo dõi ngày hết hạn và gia hạn khóa trước thời điểm cần release.
- Công bố fingerprint mới qua kênh chính thức khi thay đổi khóa.
- Giữ hồ sơ liên kết giữa release, fingerprint và thời gian ký.
- Lưu khóa riêng trong môi trường có kiểm soát; giới hạn người được quyền ký.
- Có phương án thu hồi khi khóa bị lộ hoặc không còn được phép sử dụng.

### Khi khóa bị lộ

Nếu có bằng chứng hoặc nghi ngờ hợp lý rằng private key đã bị lộ:

1. Ngừng sử dụng khóa để ký release mới.
2. Thu hồi khóa bằng quy trình OpenPGP phù hợp; công bố chứng thư thu hồi qua các kênh phân phối khóa.
3. Thông báo fingerprint bị ảnh hưởng và thời điểm phát hiện cho các bên tiêu thụ.
4. Tạo hoặc cấp khóa mới theo chính sách tổ chức.
5. Công bố fingerprint mới và xác minh quyền quản lý khóa.
6. Cập nhật CI/CD, cấu hình Maven/Gradle và quy trình kiểm chứng.
7. Rà soát các release đã ký trong khoảng thời gian khóa có thể bị xâm phạm, đánh giá có cần phát hành lại hoặc thông báo cảnh báo.

Không chỉ xóa public key khỏi một keyserver và cho rằng khóa đã bị vô hiệu hóa. Keyserver có thể giữ dữ liệu khóa; chứng thư thu hồi giúp người nhận biết trạng thái khóa. Việc thu hồi không xóa lịch sử chữ ký đã tạo.

### Khi khóa hết hạn

Khóa hết hạn không nhất thiết có nghĩa mọi chữ ký được tạo trước thời điểm hết hạn đều mất giá trị. Cần xét thời điểm ký, metadata chữ ký, trạng thái thu hồi và chính sách xác minh của tổ chức/người tiêu thụ. Không tự kéo dài ngày hết hạn hoặc bỏ qua cảnh báo mà không có quyết định quản trị.

## 10. Đưa xác minh chữ ký vào CI/CD

Một pipeline phát hành có thể chia thành các giai đoạn:

~~~text
Checkout đúng tag/revision
          |
          v
Build JAR, POM, sources, Javadoc
          |
          v
Test và kiểm tra nội dung artifact
          |
          v
Ký bằng khóa được bảo vệ
          |
          v
Xác minh chữ ký và fingerprint
          |
          v
Publish lên Central
          |
          v
Tải lại artifact và xác minh độc lập
~~~

### Những kiểm tra nên tự động hóa

1. Release job có khóa riêng và passphrase từ secret store.
2. Artifact và chữ ký được tạo từ cùng revision, cùng version.
3. Mỗi tệp thuộc danh sách phát hành đều có chữ ký theo chính sách.
4. GPG verify thành công trước khi upload.
5. Fingerprint dùng để ký khớp với fingerprint đã được cấu hình/duyệt cho release.
6. Sau khi publish, tải lại artifact và chữ ký từ repository rồi xác minh lại.
7. Lưu log kết quả, GAV, checksum và fingerprint; tuyệt đối không lưu token hoặc khóa riêng vào log.

CI có thể dùng keyring tạm thời trong job và xóa sau khi hoàn tất. Quyền truy cập secret nên giới hạn cho workflow release đã được bảo vệ; không cấp private key cho pull request từ fork hoặc mã chưa được review.

Nếu pipeline dùng Central Portal và có bước kiểm tra trạng thái publication, cần phân biệt lỗi ký với lỗi upload, validation hoặc publish. Chữ ký hợp lệ không đảm bảo metadata/POM đáp ứng mọi điều kiện phát hành; ngược lại, upload thành công không thay thế việc kiểm tra chữ ký và fingerprint.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không tìm thấy public key khi verify | Chưa nhập khóa hoặc keyserver chưa đồng bộ | Nhận khóa theo fingerprint đầy đủ từ keyserver được hỗ trợ, xem fingerprint rồi thử lại |
| Good signature nhưng không biết khóa thuộc ai | Chỉ dựa vào user ID trong khóa hoặc keyserver | Đối chiếu fingerprint với kênh chính thức độc lập |
| BAD signature | Artifact bị thay đổi sau ký, nhầm file chữ ký hoặc tải sai phiên bản | Kiểm tra tên tệp, GAV, thời điểm tải và ký lại từ artifact cuối cùng nếu chưa publish |
| Chữ ký của JAR chính hợp lệ nhưng release thiếu chữ ký POM | Pipeline chỉ ký một tệp | Kiểm tra toàn bộ danh sách artifact và cấu hình ký cho mọi publication |
| GPG yêu cầu passphrase trong CI rồi thất bại | Agent/keyring không được nạp đúng hoặc secret thiếu | Kiểm tra cấu hình GPG và secret mapping mà không in bí mật |
| Maven không tạo .asc | Plugin chưa chạy, execution/phase sai hoặc không tìm được khóa | Kiểm tra goal ký, phase verify, key ID và log đã che bí mật |
| Gradle publication thiếu chữ ký | Publication chưa được đăng ký với Signing Plugin hoặc khóa chưa được nạp | Kiểm tra sign(publication), khóa trong bộ nhớ và tệp đầu ra |
| Keyserver chưa trả khóa vừa gửi | Độ trễ đồng bộ hoặc sai fingerprint/keyserver | Kiểm tra lại sau, dùng keyserver phù hợp và đối chiếu fingerprint |
| Khóa hết hạn hoặc bị thu hồi | Quản lý vòng đời khóa chưa được thực hiện | Xem metadata khóa, thông báo thu hồi và quy trình thay khóa |
| Checksum đúng nhưng chữ ký sai | Checksum không chứng minh nguồn ký; artifact hoặc chữ ký có thể bị thay | Dừng sử dụng, xác minh lại nguồn artifact và khóa |

Khi điều tra, giữ lại tên artifact, GAV, fingerprint và thông báo lỗi không chứa bí mật. Không gửi private key, passphrase hoặc publishing token cho người hỗ trợ để yêu cầu họ kiểm tra.

## 12. Bài tập thực hành

### Bài tập 1: Chữ ký hợp lệ có đủ để tin cậy không?

Bạn tải JAR và file .asc từ repository. GPG báo Good signature, nhưng fingerprint của khóa không trùng với fingerprint được công bố trên trang dự án chính thức.

**Câu hỏi:** Có nên sử dụng artifact không?

**Đáp án:** Không nên. Chữ ký hợp lệ chỉ xác nhận nội dung khớp với khóa đã dùng. Fingerprint không khớp nghĩa là chưa xác minh được khóa thuộc nhà phát hành mong đợi. Cần dừng, điều tra nguồn khóa và artifact.

### Bài tập 2: Phân biệt checksum và chữ ký

Một mirror cung cấp JAR và file SHA-256; cả hai tải về khớp nhau. Không có chữ ký OpenPGP.

**Câu hỏi:** Có thể kết luận JAR được phát hành bởi tổ chức mong đợi không?

**Đáp án:** Không. Checksum cho thấy JAR khớp giá trị hash được cung cấp, nhưng nếu artifact và checksum cùng đến từ nguồn bị thay đổi thì không chứng minh được nhà phát hành. Cần chữ ký và fingerprint đã được xác minh độc lập.

### Bài tập 3: Ký nhiều artifact

Một release có POM, JAR chính, sources JAR và Javadoc JAR. Pipeline chỉ tạo file .asc cho JAR chính.

**Câu hỏi:** Có thể xem release đã có đầy đủ chữ ký không?

**Đáp án:** Không nếu chính sách release yêu cầu ký toàn bộ artifact. Cần kiểm tra danh sách publication và tạo/xác minh chữ ký cho từng tệp theo quy định phát hành.

### Bài tập 4: Keyserver có chứng minh danh tính không?

Một khóa có user ID ghi tên công ty và được tìm thấy trên keyserver công khai.

**Câu hỏi:** Có đủ bằng chứng để tin khóa thuộc công ty không?

**Đáp án:** Chưa. Keyserver phân phối khóa nhưng không tự chứng minh user ID là thật. Phải đối chiếu fingerprint qua kênh chính thức độc lập mà công ty kiểm soát.

### Bài tập 5: Khóa phát hành bị lộ

Nhóm phát hiện private key đã bị sao chép ra khỏi môi trường CI.

**Câu hỏi:** Những bước xử lý đầu tiên là gì?

**Đáp án:** Dừng dùng khóa, thu hồi và công bố trạng thái khóa, rà soát các release trong khoảng thời gian có thể bị xâm phạm, tạo khóa mới, xác minh/công bố fingerprint mới và cập nhật CI. Không chỉ xóa file private key khỏi máy build.

### Bài tập 6: Xác minh một release từ máy sạch

Bạn nhận GAV, URL artifact và fingerprint chính thức của nhà phát hành.

**Câu hỏi:** Nêu chuỗi kiểm tra cơ bản.

**Đáp án:** Tải artifact và chữ ký, nhận public key theo fingerprint, kiểm tra fingerprint đầy đủ với nguồn độc lập, chạy gpg verify cho từng tệp đã ký, so checksum nếu có và ghi lại kết quả cùng GAV/fingerprint. Nếu bất kỳ bước xác minh danh tính hoặc chữ ký thất bại, không tiếp tục tin cậy artifact.

Một bản phát hành có thể kiểm chứng khi người tiêu thụ truy xuất được **khóa công khai, fingerprint đã xác minh và chữ ký khớp với từng artifact**. Duy trì khóa riêng an toàn, công bố trạng thái khóa rõ ràng và tự động hóa bước verify trong CI giúp bảo vệ tính toàn vẹn và khả năng truy vết của thư viện JVM trên Maven Central.
