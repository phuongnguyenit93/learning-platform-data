# Tạo chữ ký tách rời dạng asc cho các tệp cần ký

## 1. Chữ ký tách rời dùng để làm gì?

Khi phát hành thư viện JVM, nhóm không chỉ cung cấp JAR để người dùng tải. Người tiêu thụ còn cần cách kiểm tra rằng tệp nhận được đúng là nội dung đã được người phát hành ký, không bị thay đổi sau khi ký và chữ ký gắn với một khóa công khai cụ thể.

**Chữ ký tách rời** (*detached signature*) là chữ ký được lưu trong một tệp riêng, không gắn trực tiếp vào nội dung artifact. Với OpenPGP/GPG, chữ ký dạng ASCII-armored thường có phần mở rộng `.asc`.

Ví dụ một bản phát hành:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Mỗi tệp trên có một chữ ký tương ứng:

~~~text
slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Tên file chữ ký được tạo bằng cách giữ nguyên tên artifact rồi nối thêm `.asc`. Ví dụ `slugify-core-1.2.0.jar.asc` là chữ ký của `slugify-core-1.2.0.jar`.

Sonatype yêu cầu các tệp được deploy lên Maven Central có chữ ký GPG/PGP tương ứng. Chữ ký `.asc` không cần checksum riêng; các file checksum cũng không cần file chữ ký `.asc`. Xem [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/).

**Chữ ký không mã hóa artifact.** Người dùng vẫn đọc được JAR/POM bình thường; `.asc` chỉ chứa dữ liệu chữ ký để xác minh nội dung và khóa đã ký.

~~~mermaid
flowchart LR
    A["Artifact cuối cùng<br/>JAR / POM / sources / Javadoc"] --> B["GPG dùng private key"]
    K["OpenPGP private key<br/>và passphrase"] --> B
    B --> C["Detached signature<br/>artifact.ext.asc"]
    A --> D["Publish cùng artifact"]
    C --> D
    D --> E["Consumer tải artifact + .asc"]
    P["Public key đã xác minh"] --> F["GPG verify"]
    E --> F
    F --> G["Chữ ký khớp"]
~~~

## 2. Phân biệt private key, public key, checksum và chữ ký

| Thành phần | Mục đích | Có được công bố? |
| --- | --- | --- |
| Private/secret key | Tạo chữ ký | **Không**; phải được bảo vệ |
| Passphrase | Mở khóa private key khi ký | **Không**; lưu trong secret store hoặc dùng agent |
| Public key | Cho phép người khác xác minh chữ ký | Có; có thể phân phối qua keyserver và kênh dự án |
| Fingerprint | Định danh đầy đủ một public key | Có; nên công bố qua kênh tin cậy |
| Checksum (SHA-256/SHA-512, v.v.) | Phát hiện bytes khác với giá trị checksum | Có; thường phân phối cạnh artifact |
| Detached signature `.asc` | Kiểm tra dữ liệu có khớp chữ ký được tạo bằng private key tương ứng | Có; phải đi cùng artifact được ký |

Checksum và chữ ký không có cùng ý nghĩa:

- **Checksum** chỉ cho biết dữ liệu có khớp giá trị hash được công bố hay không. Nếu kẻ tấn công thay cả artifact lẫn checksum trên cùng một kênh, checksum không tự phát hiện được nguồn giả mạo.
- **Chữ ký số** gắn dữ liệu với một khóa ký. Người dùng có thể kiểm tra chữ ký bằng public key tương ứng.
- **Danh tính chủ khóa** cần được xác minh riêng. Một chữ ký hợp lệ với một public key chưa chứng minh public key đó thực sự thuộc nhà phát hành mà người dùng mong đợi.

Quy trình tin cậy gồm cả ba bước: tải artifact và chữ ký, lấy public key từ nguồn đáng tin, rồi kiểm tra fingerprint trước khi xác minh chữ ký.

## 3. Các tệp cần ký

Theo yêu cầu publish của Sonatype, các tệp nội dung được deploy cần có chữ ký riêng. Với thư viện Java phổ biến:

| Tệp được publish | Tệp chữ ký tương ứng |
| --- | --- |
| `slugify-core-1.2.0.pom` | `slugify-core-1.2.0.pom.asc` |
| `slugify-core-1.2.0.jar` | `slugify-core-1.2.0.jar.asc` |
| `slugify-core-1.2.0-sources.jar` | `slugify-core-1.2.0-sources.jar.asc` |
| `slugify-core-1.2.0-javadoc.jar` | `slugify-core-1.2.0-javadoc.jar.asc` |
| `slugify-core-1.2.0.module` (nếu được publish) | `slugify-core-1.2.0.module.asc` |
| Artifact đính kèm khác | Cùng tên tệp cộng thêm `.asc` |

Lưu ý:

- POM phải được ký, không chỉ JAR chính.
- Sources/Javadoc JAR phải được ký nếu chúng nằm trong bundle.
- Gradle Module Metadata hoặc artifact đính kèm khác cũng cần được ký nếu được deploy.
- File `.asc` không cần ký thêm thành `.asc.asc`.
- File checksum như `.sha256` hoặc `.sha512` không cần file chữ ký `.asc` theo yêu cầu của Sonatype.
- Một artifact không có JAR chính, chẳng hạn BOM với packaging `pom`, vẫn cần chữ ký cho POM được publish.

Đừng ký một file duy nhất rồi cho rằng toàn bộ release đã ký. Hãy đối chiếu danh sách tệp cuối cùng của bundle với danh sách chữ ký tương ứng.

## 4. Tạo và chuẩn bị khóa OpenPGP

### 4.1. Cài đặt GnuPG

GnuPG (GPG) là một triển khai OpenPGP phổ biến. Sau khi cài đặt, xác nhận chương trình có thể chạy:

~~~bash
gpg --version
~~~

Lệnh cho biết phiên bản GnuPG và thư mục keyring đang sử dụng. Trong môi trường CI, cần biết rõ GPG home để tránh trường hợp máy build dùng nhầm keyring mặc định hoặc khóa cá nhân không có trong runner.

### 4.2. Tạo key pair

Tạo một cặp khóa OpenPGP dành cho việc ký release:

~~~bash
gpg --full-generate-key
~~~

Làm theo các câu hỏi tương tác của GPG để chọn loại khóa/thuật toán, kích thước phù hợp, thời hạn, tên và email nhận diện. Chọn passphrase mạnh để bảo vệ secret key. Tuân thủ thuật toán và cấu hình được tổ chức chấp thuận cũng như hướng dẫn hiện hành của Sonatype.

Tên và email trong User ID sẽ xuất hiện khi người dùng xem thông tin chữ ký. Nên chọn danh tính nhất quán với vai trò phát hành, ví dụ địa chỉ liên hệ của dự án hoặc người phát hành được tổ chức công nhận.

Liệt kê secret key:

~~~bash
gpg --list-secret-keys --keyid-format LONG
~~~

Xem fingerprint của khóa:

~~~bash
gpg --fingerprint YOUR_KEY_FINGERPRINT
~~~

Thay `YOUR_KEY_FINGERPRINT` bằng fingerprint thực tế. Fingerprint đầy đủ phù hợp để đối chiếu danh tính hơn key ID ngắn. Không công bố private key khi chia sẻ fingerprint.

### 4.3. Bảo vệ và sao lưu private key

Private key là thông tin quan trọng nhất của quy trình ký. Nếu bị lộ, người khác có thể tạo chữ ký giả dưới khóa đó. Một số nguyên tắc:

- Giữ private key trong keyring/secret manager được bảo vệ bằng quyền truy cập tối thiểu.
- Luôn đặt passphrase mạnh; không để private key không bảo vệ trong runner dùng chung.
- Không commit private key, file export secret key hoặc passphrase vào Git.
- Không in key/passphrase ra CI log hoặc đưa vào command line có thể lưu trong shell history.
- Có bản backup mã hóa và kế hoạch phục hồi đã được kiểm soát.
- Có quy trình thu hồi khóa khi nghi ngờ bị lộ.
- Chỉ cấp quyền sử dụng khóa cho pipeline release đã được bảo vệ.

Public key có thể được chia sẻ; private key và passphrase thì không.

### 4.4. Công bố public key

Người dùng cần public key để kiểm tra chữ ký. Sonatype hướng dẫn phân phối public key qua keyserver OpenPGP. Ví dụ:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys YOUR_KEY_FINGERPRINT
~~~

Một số keyserver được Sonatype liệt kê gồm `keyserver.ubuntu.com`, `keys.openpgp.org` và `pgp.mit.edu`. Dịch vụ keyserver có chính sách và trạng thái hoạt động riêng; hãy chọn endpoint được Sonatype hỗ trợ tại thời điểm phát hành.

Có thể xuất public key dạng ASCII để công bố trên trang dự án:

~~~bash
gpg --armor --export YOUR_KEY_FINGERPRINT > publisher-public-key.asc
~~~

Chỉ export public key. Không dùng `--export-secret-keys` cho file công khai.

Người dùng có thể lấy public key từ keyserver:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_KEY_FINGERPRINT
~~~

Sau khi import, họ vẫn cần kiểm tra fingerprint qua kênh độc lập đáng tin cậy như trang phát hành chính thức hoặc tài liệu của tổ chức.

## 5. Tạo chữ ký tách rời bằng GPG

### 5.1. Ký một file

Cú pháp rõ ràng:

~~~bash
gpg --armor --detach-sign \
  --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.jar.asc \
  slugify-core-1.2.0.jar
~~~

Ý nghĩa:

- `--armor`: xuất chữ ký dạng ASCII-armored, có thể lưu thành file văn bản `.asc`.
- `--detach-sign`: tạo chữ ký tách rời, không chèn chữ ký vào artifact.
- `--local-user`: chọn khóa ký cụ thể; nên dùng fingerprint đã xác minh khi máy có nhiều khóa.
- `--output`: chỉ định tên file chữ ký.
- Tham số cuối là file dữ liệu cần ký.

Có thể dùng dạng ngắn `gpg -ab file` theo hướng dẫn Sonatype; lệnh đầy đủ ở trên làm rõ loại chữ ký và output path.

Nếu private key có passphrase, GPG sẽ yêu cầu mở khóa thông qua cơ chế agent/pinentry hoặc cấu hình batch đã được thiết lập. Không bỏ passphrase chỉ để CI chạy thuận tiện.

### 5.2. Ký các file của một release

Sau khi build và hoàn tất mọi chỉnh sửa artifact, ký từng file cần publish:

~~~bash
gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.pom.asc \
  slugify-core-1.2.0.pom

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.jar.asc \
  slugify-core-1.2.0.jar

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0-sources.jar.asc \
  slugify-core-1.2.0-sources.jar

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0-javadoc.jar.asc \
  slugify-core-1.2.0-javadoc.jar
~~~

Có thể lặp qua danh sách file trong Bash:

~~~bash
for file in \
  slugify-core-1.2.0.pom \
  slugify-core-1.2.0.jar \
  slugify-core-1.2.0-sources.jar \
  slugify-core-1.2.0-javadoc.jar
do
  gpg --armor --detach-sign \
    --local-user "$SIGNING_FINGERPRINT" \
    --output "$file.asc" "$file" || exit 1
done
~~~

`SIGNING_FINGERPRINT` là biến môi trường chứa fingerprint của khóa đã chọn. Nếu release có Gradle Module Metadata hoặc artifact đính kèm khác, hãy thêm chúng vào danh sách. Không thêm file checksum hoặc file `.asc` vào danh sách cần ký.

### 5.3. Ký sau khi nội dung đã cố định

Chữ ký được tính từ bytes của file. Nếu sửa nội dung POM, nén lại JAR, thay resource, đổi manifest hoặc regenerate artifact sau khi ký, chữ ký cũ không còn hợp lệ.

Thứ tự nên là:

1. Checkout tag/commit release.
2. Build, test và đóng gói toàn bộ artifact.
3. Tạo POM, Gradle metadata, sources/Javadoc và checksum theo cấu hình.
4. Kiểm tra tên, version, GAV và nội dung.
5. Ký từng tệp cần ký.
6. Xác minh tất cả chữ ký bằng public key.
7. Đóng bundle và upload đúng những bytes đã ký.

Nếu có bất kỳ thay đổi nào sau bước ký, tạo lại chữ ký cho tệp bị thay đổi và kiểm tra bundle lần nữa.

## 6. Xác minh chữ ký detached

### 6.1. Kiểm tra một cặp artifact/signature

Sau khi import public key đúng, xác minh:

~~~bash
gpg --verify slugify-core-1.2.0.jar.asc slugify-core-1.2.0.jar
~~~

Với detached signature, truyền rõ **cả file chữ ký lẫn file dữ liệu**. Cách này tránh việc GPG phải tự đoán tên file dữ liệu từ suffix của chữ ký.

Nếu chữ ký hợp lệ, GPG sẽ báo chữ ký khớp với dữ liệu và chỉ ra khóa đã ký. Nếu dữ liệu bị thay đổi dù chỉ một byte, việc xác minh sẽ thất bại.

Lặp lại cho POM và các artifact khác:

~~~bash
gpg --verify slugify-core-1.2.0.pom.asc slugify-core-1.2.0.pom
gpg --verify slugify-core-1.2.0-sources.jar.asc slugify-core-1.2.0-sources.jar
gpg --verify slugify-core-1.2.0-javadoc.jar.asc slugify-core-1.2.0-javadoc.jar
~~~

### 6.2. “Good signature” không tự chứng minh danh tính

Kết quả `Good signature` cho biết chữ ký hợp lệ với public key được dùng để kiểm tra. Nó không tự chứng minh public key đó thuộc nhà phát hành mà người dùng mong đợi.

Trước khi tin khóa:

1. Lấy fingerprint đầy đủ từ tài liệu phát hành hoặc kênh chính thức độc lập.
2. So sánh fingerprint đó với khóa import từ keyserver.
3. Xác minh người/tổ chức công bố fingerprint có thẩm quyền.
4. Sau đó mới dùng khóa đó để xác minh các file `.asc`.

Một keyserver giúp phân phối public key, nhưng không phải lúc nào cũng chứng minh được quyền sở hữu tên/email trong User ID. Người dùng cần xác minh mối liên hệ giữa fingerprint và publisher theo kênh tin cậy.

### 6.3. Chữ ký hợp lệ và checksum đúng là hai phép kiểm tra riêng

Nếu repository cung cấp `.sha256`, có thể kiểm tra checksum:

~~~bash
sha256sum -c slugify-core-1.2.0.jar.sha256
~~~

Sau đó xác minh chữ ký:

~~~bash
gpg --verify slugify-core-1.2.0.jar.asc slugify-core-1.2.0.jar
~~~

Checksum kiểm tra bytes với hash; GPG kiểm tra chữ ký với public key. Nên làm cả hai nếu chính sách release yêu cầu.

## 7. Tích hợp ký tự động với Maven

### 7.1. Maven GPG Plugin

Apache Maven GPG Plugin ký project artifact, POM và các artifact được đính kèm. Goal `gpg:sign` được gắn mặc định với lifecycle phase `verify`; có thể cấu hình rõ ràng trong `pom.xml`.

Ví dụ dùng phiên bản plugin `3.2.8`:

~~~xml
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
        </execution>
      </executions>
      <configuration>
        <bestPractices>true</bestPractices>
        <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

`bestPractices` được bật để plugin từ chối một số cách xử lý secret không an toàn. Plugin 3.2.x khuyến nghị dùng GPG agent hoặc biến môi trường cho passphrase trong chế độ batch. Mặc định tên biến passphrase là `MAVEN_GPG_PASSPHRASE`; ví dụ khai báo tường minh để nhóm dễ nhận biết.

Key phải có sẵn trong GPG home của user chạy Maven, hoặc được cung cấp bằng cơ chế signer mà plugin hỗ trợ. Nếu có nhiều key, cấu hình lựa chọn key cụ thể theo hướng dẫn plugin thay vì phụ thuộc vào thứ tự keyring.

Chạy lifecycle:

~~~bash
mvn -B -ntp clean verify
~~~

Lệnh trên hữu ích để kiểm tra build và signing trước khi publish. Trong release pipeline đã cấu hình Central Publishing Plugin, thường chạy một lifecycle từ đầu đến deploy:

~~~bash
mvn -B -ntp clean deploy
~~~

`deploy` đi qua các phase trước đó, trong đó có `verify` và goal ký đã gắn vào lifecycle; nhờ vậy các artifact và chữ ký được tạo trong cùng lần chạy trước khi gửi đi. Kiểm tra thư mục output để thấy file artifact và các file `.asc` tương ứng. Nếu pipeline tách build và publish thành hai job, hãy chuyển giao chính xác bộ artifact đã ký làm đầu vào cho job publish; không build lại làm thay đổi bytes rồi upload file không còn khớp chữ ký.

### 7.2. Quản lý passphrase và key trong CI

Trong CI:

- GPG key được import vào GPG home cô lập của job hoặc được cung cấp theo cơ chế signer phù hợp.
- Passphrase được lưu trong protected secret/variable và cấp vào job đúng lúc ký.
- Không đặt passphrase trực tiếp trong POM hoặc truyền qua command line có thể bị ghi vào history/log.
- Không lưu private key vào repository.
- Chỉ release job từ tag/branch được bảo vệ mới có quyền đọc secret ký.

Maven GPG Plugin 3.2.8 có chế độ `bestPractices` và các tham số để lấy passphrase từ environment variable. Tài liệu plugin khuyến cáo tránh các tham số passphrase cũ vì chúng có thể làm lộ secret. Nếu dùng Bouncy Castle signer, plugin hỗ trợ cung cấp key material qua biến môi trường theo định dạng TSK; cần đọc đúng hướng dẫn của phiên bản plugin đang pin.

## 8. Tích hợp ký tự động với Gradle

### 8.1. Signing Plugin ký publication

Gradle có core plugin `signing` hỗ trợ chữ ký OpenPGP. Khi ký một Maven publication, plugin tạo task ký và tự gắn các file chữ ký vào publication để publish cùng artifact.

Ví dụ Kotlin DSL với `maven-publish`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "com.example.libs"
            artifactId = "slugify-core"
            version = "1.2.0"
        }
    }
}

signing {
    val signingKey = findProperty("signingKey") as String?
    val signingPassword = findProperty("signingPassword") as String?

    useInMemoryPgpKeys(signingKey, signingPassword)
    setRequired {
        gradle.taskGraph.hasTask("publish")
    }
    sign(publishing.publications["mavenJava"])
}
~~~

Ví dụ này minh họa publication và signing. Trong project thực tế, cần cấu hình repository publish/Central Portal, POM metadata, credentials và version từ nguồn quản lý release.

`sign(publishing.publications["mavenJava"])` yêu cầu ký toàn bộ artifact thuộc publication, bao gồm POM và artifact phụ. Các file signature được tự động thêm vào publication. Task có tên dạng `signMavenJavaPublication`.

### 8.2. Cấp key/passphrase qua secret của CI

Gradle hỗ trợ in-memory PGP keys. Có thể lưu ASCII-armored private key và passphrase trong secret store rồi ánh xạ vào project properties bằng các biến môi trường:

~~~text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
~~~

Build script đọc hai property này bằng `findProperty` và gọi `useInMemoryPgpKeys` như ví dụ trên. Không commit key hoặc passphrase vào `gradle.properties` của project. Nếu cần cấu hình local, đặt trong Gradle user home và bảo vệ quyền truy cập; CI nên dùng protected secret variables.

Nếu muốn dùng GPG agent thay vì in-memory key, Gradle Signing Plugin hỗ trợ `useGpgCmd()`. Khi đó GnuPG phải được cài đặt và GPG agent cần mở khóa key trong môi trường chạy phù hợp.

### 8.3. Kiểm tra task ký và publication output

Chạy task ký:

~~~bash
./gradlew signMavenJavaPublication
~~~

Sau đó kiểm tra thư mục publication/output xem có `.asc` cạnh POM, JAR, sources và Javadoc. Khi chạy task `publish`, Gradle tự đưa các chữ ký được tạo cho publication lên repository cùng artifact.

Đừng chỉ ký `configurations.runtimeElements` nếu mục tiêu là ký toàn bộ publication. Publication còn có POM, sources/Javadoc và metadata; hãy khai báo `sign(publications["mavenJava"])` để ký đúng đối tượng phát hành.

## 9. Khác biệt cần lưu ý về OpenPGP subkey

OpenPGP cho phép một primary key có các subkey phục vụ ký hoặc mã hóa. Subkey có thể được thu hồi riêng, giúp giảm việc phải dùng primary secret key thường xuyên.

Tài liệu hiện hành có hai hướng dẫn cần đọc cùng nhau:

- Trang GPG của Sonatype cảnh báo Maven/Nexus có thể chỉ xác minh được chữ ký bằng primary key và hướng dẫn dùng primary key khi ký artifact cho Central.
- Tài liệu Gradle Signing Plugin hiện tại ghi rõ plugin hỗ trợ OpenPGP subkey; có thể chỉ định subkey ID khi ký publication.

Đây là khác biệt giữa khả năng tạo chữ ký của build tool và khả năng chấp nhận/xác minh trong chuỗi phát hành/tiêu thụ. **Không mặc định rằng một subkey được Gradle ký thành công thì mọi verifier đều chấp nhận.**

Nếu tổ chức dùng subkey:

1. Kiểm tra hướng dẫn Sonatype hiện hành và yêu cầu verifier của consumer.
2. Xác minh chữ ký bằng public key đã công bố trên một môi trường độc lập.
3. Thử upload và validation bằng release candidate trước khi phát hành rộng.
4. Lưu fingerprint/key ID và bằng chứng xác minh của chữ ký.
5. Không xóa hoặc thu hồi subkey chỉ để thử sửa lỗi; thao tác đó ảnh hưởng keyring và chữ ký đã công bố. Nếu cần đổi cách ký, lập kế hoạch chuyển khóa và xác minh lại.

Nếu chưa có yêu cầu cụ thể về subkey, chọn cấu hình khóa tương thích đã được kiểm chứng với quy trình Central của tổ chức và giữ nguyên key material trong suốt một release.

## 10. Tích hợp bước ký vào CI/CD

Một release pipeline nên đặt bước ký **sau khi tạo xong tất cả file cần publish** và trước upload.

~~~mermaid
flowchart TD
    A["Checkout release tag"] --> B["Build / test"]
    B --> C["Tạo JAR, POM, sources, Javadoc, metadata"]
    C --> D["Kiểm tra GAV và danh sách file"]
    D --> E["Sinh checksum theo yêu cầu"]
    E --> F["Ký từng file nội dung bằng GPG"]
    F --> G["Verify tất cả .asc bằng public key"]
    G --> H{"Đủ file và chữ ký?"}
    H -->|Không| I["Dừng pipeline / sửa bundle"]
    I --> C
    H -->|Có| J["Upload Central Portal"]
    J --> K["Validate / publish"]
    K --> L["Tải lại và xác minh release công khai"]
~~~

Một số điều kiện cần đưa vào pipeline:

- Release job chỉ chạy từ tag đã bảo vệ và commit đã được review.
- Secret ký chỉ được cấp trong job phát hành, không cấp cho pull request từ fork.
- Tất cả file được ký phải có nguồn gốc từ cùng một build output đã kiểm thử.
- Sau ký không chỉnh sửa hoặc repack artifact.
- Pipeline kiểm tra số lượng và tên file `.asc` tương ứng.
- Có bước verify chữ ký độc lập trước upload.
- Lưu fingerprint, tag, commit, log ký và deployment ID trong release evidence.
- Nếu ký thất bại hoặc thiếu một chữ ký, pipeline dừng trước khi upload.

Không nên coi việc task ký chạy thành công là đủ. Pipeline cần xác nhận chữ ký thực sự tồn tại cạnh từng tệp và có thể xác minh bằng public key dự kiến.

## 11. Key lifecycle: hết hạn, thu hồi và thay khóa

### 11.1. Theo dõi ngày hết hạn

Key OpenPGP có thể có thời hạn. Theo dõi bằng:

~~~bash
gpg --list-keys --keyid-format LONG
gpg --list-secret-keys --keyid-format LONG
~~~

Nếu key còn hợp lệ và tổ chức muốn tiếp tục sử dụng, có thể gia hạn expiration bằng công cụ GPG, sau đó phân phối lại public key đã cập nhật. Đảm bảo CI, developer workstation và người dùng có public key mới.

Không đợi đến lúc release job thất bại mới kiểm tra hạn key. Nên có nhắc nhở trước ngày hết hạn và người chịu trách nhiệm gia hạn.

### 11.2. Thu hồi khi private key bị lộ

Nếu nghi ngờ private key bị lộ:

1. Dừng pipeline sử dụng key đó.
2. Dùng revocation certificate hoặc quy trình GPG phù hợp để thu hồi key.
3. Công bố thông tin thu hồi và fingerprint qua kênh dự án.
4. Tạo key mới, công bố public key/fingerprint và xác minh với người dùng.
5. Cập nhật secret store và signing configuration của Maven/Gradle/CI.
6. Phát hành version mới nếu artifact cần thay thế; không sửa bytes của release đã công bố.
7. Giữ hồ sơ thời điểm phát hiện, key bị ảnh hưởng và release nào đã ký bằng key đó.

Chữ ký được tạo trước thời điểm thu hồi cần được đánh giá theo timestamp, trạng thái key và chính sách xác minh. Không tự kết luận mọi chữ ký cũ đều hợp lệ hoặc đều vô hiệu mà không kiểm tra bối cảnh.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `gpg: signing failed: No secret key` | Key chưa được import hoặc GPG home sai | Kiểm tra `GNUPGHOME`, `gpg --list-secret-keys` |
| `No pinentry` hoặc CI bị treo khi ký | GPG agent cần tương tác nhưng runner không có terminal | Cấu hình agent/batch mode và passphrase secret theo plugin |
| Tạo được JAR nhưng không có `.asc` | Chỉ ký file chính hoặc task signing chưa gắn publication | Ký toàn bộ publication, kiểm tra output task |
| Có `jar.asc` nhưng thiếu `pom.asc` | Quy trình thủ công bỏ sót POM | Đối chiếu danh sách tất cả file deploy |
| `BAD signature` | Artifact bị thay đổi sau khi ký hoặc nhầm file dữ liệu | Build lại/khôi phục đúng file rồi ký lại |
| `Good signature` nhưng key không đáng tin | Public key chưa được xác minh danh tính | Đối chiếu fingerprint qua kênh độc lập |
| Chữ ký dùng nhầm khóa | Máy có nhiều key và chọn default key khác | Chỉ định fingerprint/key ID rõ ràng |
| Chữ ký bị từ chối do subkey | Verifier/chuỗi phát hành không chấp nhận subkey đó | Đối chiếu hướng dẫn Sonatype, thử primary key hoặc xác minh compatibility |
| Key hết hạn | Chưa gia hạn hoặc chưa cập nhật public key | Kiểm tra expiry, gia hạn và phân phối lại public key |
| Upload báo thiếu chữ ký | Một file deploy không có `.asc` tương ứng | So sánh bundle với manifest chữ ký |
| Upload thành công nhưng signature không verify khi tải lại | File trên máy khác với file đã ký hoặc artifact bị biến đổi | Tải lại đúng file và verify signature tương ứng |
| Secret xuất hiện trong log | Truyền passphrase qua command line hoặc debug output | Rotate secret/key khi cần, chuyển sang agent hoặc env secret và bật best practices |

## 13. Checklist trước khi upload Central Portal

### Khóa và danh tính

- [ ] GPG/GnuPG đã cài và phiên bản được ghi nhận.
- [ ] Key pair đã tạo, có passphrase mạnh và thời hạn phù hợp.
- [ ] Fingerprint đầy đủ đã được đối chiếu qua kênh tin cậy.
- [ ] Public key được phân phối theo hướng dẫn hiện hành.
- [ ] Private key không nằm trong Git hoặc log.
- [ ] Khóa/subkey được xác minh tương thích với verifier dùng cho Central.

### Artifact và chữ ký

- [ ] Danh sách file publish đã chốt.
- [ ] POM, JAR, sources, Javadoc và metadata cần publish đã được tạo xong.
- [ ] Mỗi file nội dung có đúng một file `.asc` tương ứng.
- [ ] Không có `.asc.asc` hoặc chữ ký của checksum.
- [ ] Không sửa artifact sau khi ký.
- [ ] Tất cả chữ ký đã verify bằng public key dự kiến.
- [ ] Checksum được tạo và kiểm tra riêng theo yêu cầu Central.

### Maven/Gradle và CI

- [ ] Maven GPG Plugin hoặc Gradle Signing Plugin đã được pin version phù hợp.
- [ ] Maven `bestPractices` đã bật khi dùng plugin hỗ trợ.
- [ ] Gradle ký đúng publication, không chỉ ký một JAR.
- [ ] Passphrase/private key được cấp qua secret manager hoặc GPG agent.
- [ ] Release pipeline dừng nếu thiếu chữ ký hoặc verify fail.
- [ ] Upload sử dụng đúng bytes đã được ký và kiểm tra.

## 14. Câu hỏi tự đánh giá

1. Vì sao chữ ký `.asc` được gọi là chữ ký tách rời? Nó khác checksum ở điểm nào?
2. Với một release gồm POM, JAR, sources và Javadoc, cần tạo những file chữ ký nào?
3. Vì sao phải ký sau khi hoàn tất đóng gói và không chỉnh sửa artifact sau đó?
4. Lệnh `gpg --verify signature.asc artifact.jar` kiểm tra điều gì? Vì sao cần xác minh fingerprint public key riêng?
5. Maven GPG Plugin và Gradle Signing Plugin tự động hóa bước ký ở đâu trong quy trình build/publish?
6. Vì sao Central yêu cầu POM và các artifact đính kèm đều có chữ ký?
7. Điều gì có thể xảy ra nếu dùng key hết hạn, nhầm key hoặc subkey không tương thích với verifier?
8. Nếu private key bị lộ, cần thu hồi, rotate và thông báo cho consumer như thế nào?

## Tài liệu tham khảo

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu chữ ký cho từng tệp deploy và quan hệ với checksum.
- Sonatype — [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo key pair, ký file, phân phối public key, key expiry và lưu ý subkey.
- GnuPG — [Operational GPG Commands](https://www.gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): detached signature và cú pháp verify.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): ký project artifact, POM và attached artifacts.
- Apache Maven — [gpg:sign parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): cấu hình signer, best practices và passphrase environment variable.
- Gradle — [The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP signing, in-memory keys, subkeys, ký publication và phân phối chữ ký.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): lý do artifact đã publish không được thay đổi.

