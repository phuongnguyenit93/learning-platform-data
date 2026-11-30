# Kiểm chứng chữ ký bằng tệp cuối cùng sẽ được tải lên

Chữ ký số chỉ có giá trị đối với **đúng những byte đã được ký**. Khi phát hành thư viện JVM lên Maven Central, việc kiểm tra chữ ký trên một JAR trong thư mục build là chưa đủ nếu sau đó pipeline còn đóng gói lại, thay POM, đổi metadata, tạo sources/Javadoc JAR hoặc sao chép artifact sang một thư mục khác trước khi upload. Cần xác minh chữ ký trên chính bộ tệp cuối cùng sẽ được gửi lên repository, rồi kiểm tra lại các tệp tải xuống sau khi publication hoàn tất.

Bài học thuộc phần **Ký và toàn vẹn** của quy trình phân phối thư viện JVM. Trọng tâm là giữ mối liên hệ giữa artifact, chữ ký tách rời, public key đã xác minh và nội dung thực tế được tải lên. Sau bài học, bạn có thể:

- Phân biệt kiểm tra chữ ký trên output build với kiểm tra chữ ký trên bộ artifact cuối cùng.
- Chuẩn bị một thư mục staging bất biến gồm POM, JAR chính và các artifact đính kèm.
- Ký và xác minh từng tệp bằng đúng public key/fingerprint.
- Dùng checksum để đối chiếu byte giữa máy phát hành, staging và repository.
- Xác minh lại artifact cùng chữ ký sau khi tải từ staging hoặc Maven Central.
- Xử lý lỗi do ký nhầm tệp, thay đổi nội dung sau ký, thiếu chữ ký hoặc dùng sai khóa.

## 1. Chữ ký gắn với nội dung byte của tệp

Với chữ ký OpenPGP dạng detached, người phát hành tạo một tệp chữ ký riêng, thường có đuôi `.asc`. Chữ ký được tính từ nội dung chính xác của artifact:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
```

Khi xác minh, GnuPG cần **cả hai tệp**: chữ ký và artifact gốc. Nếu nội dung artifact thay đổi dù chỉ một byte, chữ ký cũ không còn xác minh được với tệp mới.

```text
Artifact cuối cùng (byte A)
          |
          v
    Ký bằng private key
          |
          +------> file .asc
                       |
                       v
           Verify(.asc, artifact byte A)
                       |
                 chữ ký hợp lệ

Artifact bị sửa (byte B)
          |
          v
Verify(.asc, artifact byte B)
          |
       thất bại
```

Điều này dẫn tới một nguyên tắc quan trọng: **sau khi ký, không được sửa hoặc tạo lại artifact rồi giữ nguyên chữ ký cũ**. Nếu phải thay đổi POM, JAR, metadata hoặc nội dung đóng gói, cần tạo lại chữ ký cho đúng tệp mới.

Chữ ký detached không tự nhúng vào JAR và cũng không thay thế checksum. Nó là bằng chứng mật mã liên kết một nội dung cụ thể với khóa riêng tương ứng.

## 2. Xác định đúng bộ artifact cuối cùng

Một bản phát hành thư viện JVM có thể chứa:

```text
date-utils-1.2.0.pom
date-utils-1.2.0.jar
date-utils-1.2.0-sources.jar
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0.module
```

Tùy công cụ và cấu hình, tệp `.module` có thể được xuất bản cùng Gradle Module Metadata. Không phải dự án nào cũng có mọi tệp trong danh sách; hãy lấy **danh sách artifact thực tế của publication** làm chuẩn.

| Tệp | Vai trò | Kiểm tra trước ký |
|---|---|---|
`.pom` | Metadata Maven và dependency | Đúng GAV, dependency, scope, license, SCM, contact và parent/BOM reference |
JAR chính | Bytecode và tài nguyên runtime | Đúng version, class, resource và nội dung phát hành |
`-sources.jar` | Mã nguồn | Nguồn khớp với JAR chính, không chứa bí mật hoặc tệp ngoài ý muốn |
`-javadoc.jar` | Tài liệu API HTML | Đã sinh thành công, liên kết và encoding đúng |
`.module` nếu được publish | Metadata biến thể của Gradle | Dependencies, variants và constraints đúng với publication |

Một số plugin tạo hoặc chỉnh POM/metadata trong quá trình publish. Vì vậy, không mặc định rằng file `pom.xml` ở thư mục source chính là POM cuối cùng được upload. Phải xác định output mà publisher thực sự sẽ gửi.

### Tạo thư mục staging

Sau khi build và tạo đủ các artifact đính kèm, tập hợp chúng vào một thư mục staging riêng. Ví dụ:

```text
release-staging/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0.module
```

Đây là danh sách minh họa; bỏ các tệp không thuộc publication thực tế. Xác nhận từng tệp có đúng tên, đúng kích thước và thuộc cùng GAV. Nếu publisher tạo thêm metadata hoặc artifact khác, đưa chúng vào inventory và áp dụng yêu cầu ký tương ứng của quy trình phát hành.

**Staging phải đại diện cho đúng bộ tệp sẽ upload.** Nếu pipeline tạo POM cuối cùng sau khi ký, hoặc upload từ thư mục khác với thư mục đã kiểm tra, quy trình xác minh không còn bảo đảm.

## 3. Kiểm tra public key trước khi verify

Trước khi kiểm tra chữ ký, phải chắc chắn GnuPG đang dùng đúng public key của maintainer/khóa phát hành.

Import public key đã nhận qua kênh tin cậy:

```sh
gpg --import release-public.asc
```

Hiển thị fingerprint:

```sh
gpg --show-keys --with-fingerprint release-public.asc
gpg --list-keys --with-fingerprint
```

So sánh **fingerprint đầy đủ** với thông tin được dự án hoặc tổ chức công bố qua một kênh độc lập, đáng tin cậy. Không chỉ dựa vào tên user ID, email, key ID ngắn hoặc việc public key xuất hiện trên key server.

Trước release, kiểm tra thêm:

- Khóa hoặc signing subkey đúng là khóa được dự án phê duyệt.
- Khóa còn hiệu lực, chưa hết hạn hoặc bị thu hồi theo chính sách tin cậy.
- Public key có thể được consumer lấy và xác minh.
- Người hoặc CI đang ký đã chọn đúng fingerprint, không chọn nhầm khóa trong keyring có nhiều khóa.

Một thông báo `Good signature` chỉ cho biết chữ ký khớp với public key đang dùng. Nó không tự chứng minh public key thuộc đúng tổ chức. Việc xác thực danh tính khóa phải được thực hiện riêng qua fingerprint và kênh tin cậy.

## 4. Ký đúng tệp trong staging

Sau khi chốt nội dung staging, tạo chữ ký detached cho **từng artifact cần ký** theo chính sách phát hành. Ví dụ dùng GnuPG:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0.jar.asc release-staging/date-utils-1.2.0.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0.pom.asc release-staging/date-utils-1.2.0.pom
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0-sources.jar.asc release-staging/date-utils-1.2.0-sources.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0-javadoc.jar.asc release-staging/date-utils-1.2.0-javadoc.jar
```

Thay `FULL_FINGERPRINT` bằng fingerprint thực của khóa ký đã được xác nhận. Nếu publication có `.module` hoặc artifact bổ sung cần ký theo quy trình đang dùng, tạo chữ ký cho từng tệp đó nữa.

Kết quả dự kiến:

```text
release-staging/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.pom.asc
├── date-utils-1.2.0.jar
├── date-utils-1.2.0.jar.asc
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-sources.jar.asc
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0-javadoc.jar.asc
```

Các lệnh trên tạo file chữ ký cạnh artifact. Không ký file `.asc` một lần nữa như thể đó là artifact chính; hãy ký các thành phần của publication mà quy trình yêu cầu. Checksum và chữ ký có thể được tạo ở các bước khác nhau, nhưng chúng phải tương ứng với đúng tệp cuối.

### Tự động ký bằng Maven

Trong dự án Maven, có thể dùng `maven-gpg-plugin` để ký artifact đã được gắn vào project. Ví dụ cấu hình tối giản:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.7</version>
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
```

Đặt plugin trong `build/plugins`. Nếu sources/Javadoc JAR được attach ở phase `package`, phase `verify` chạy sau đó và có thể ký các artifact đã attach. Cần xác nhận execution thực tế và output plugin để biết những tệp nào đã được ký; không chỉ dựa vào việc build kết thúc thành công.

### Tự động ký publication bằng Gradle

Với Gradle `maven-publish`, plugin `signing` có thể ký Maven publication:

```kotlin
plugins {
    id("maven-publish")
    id("signing")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Đây là ví dụ cấu hình cơ bản. Cách cung cấp khóa và passphrase cho CI cần dùng cơ chế secret được bảo vệ; không ghi trực tiếp bí mật vào build script. Sau khi chạy task ký, kiểm tra publication output và các file chữ ký thực tế để xác nhận đúng tập artifact được ký.

## 5. Xác minh chữ ký trên đúng cặp tệp

Với chữ ký detached, cú pháp GnuPG là:

```sh
gpg --verify signature-file.asc artifact-file
```

Ví dụ:

```sh
gpg --verify release-staging/date-utils-1.2.0.jar.asc release-staging/date-utils-1.2.0.jar
gpg --verify release-staging/date-utils-1.2.0.pom.asc release-staging/date-utils-1.2.0.pom
gpg --verify release-staging/date-utils-1.2.0-sources.jar.asc release-staging/date-utils-1.2.0-sources.jar
gpg --verify release-staging/date-utils-1.2.0-javadoc.jar.asc release-staging/date-utils-1.2.0-javadoc.jar
```

Không chạy `gpg --verify file.jar.asc` một mình rồi kết luận artifact đã được kiểm tra. Đối với detached signature, phải cung cấp đúng artifact tương ứng để GnuPG kiểm tra nội dung.

### Cách đọc kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
`Good signature` | Chữ ký phù hợp với nội dung file và public key đã dùng | Tiếp tục kiểm tra fingerprint, trạng thái khóa và danh tính qua kênh tin cậy |
`BAD signature` | Nội dung file không khớp chữ ký hoặc cặp file sai | Dừng phát hành, tìm file bị thay đổi hoặc ký lại đúng bản cuối |
`Can't check signature: No public key` | Keyring chưa có public key cần thiết | Lấy public key từ nguồn tin cậy, import và đối chiếu fingerprint |
Chữ ký hợp lệ nhưng cảnh báo trust | GnuPG chưa có đủ cơ sở tin cậy cho danh tính khóa | Xác minh fingerprint ngoài băng; không bỏ qua bước xác thực danh tính |
Khóa hết hạn/thu hồi | Trạng thái khóa không còn đáp ứng chính sách | Kiểm tra thời điểm, chính sách và dùng khóa hợp lệ theo quy trình |

Kết quả verify cần được ghi nhận cho **từng tệp**. Nếu POM và JAR chính xác minh thành công nhưng Javadoc JAR thiếu chữ ký, không thể kết luận toàn bộ publication đã đạt yêu cầu ký.

## 6. Đối chiếu checksum và inventory

Chữ ký kiểm tra quan hệ giữa nội dung và khóa ký. Checksum giúp đối chiếu byte của tệp ở các vị trí khác nhau. Hai kiểm soát bổ sung cho nhau.

Tạo SHA-256 manifest cho các artifact:

```sh
sha256sum release-staging/date-utils-1.2.0.pom
sha256sum release-staging/date-utils-1.2.0.jar
sha256sum release-staging/date-utils-1.2.0-sources.jar
sha256sum release-staging/date-utils-1.2.0-javadoc.jar
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\release-staging\date-utils-1.2.0.pom -Algorithm SHA256
Get-FileHash .\release-staging\date-utils-1.2.0.jar -Algorithm SHA256
```

Lưu kết quả vào manifest kiểm tra release theo chính sách nội bộ. Khi so sánh bản tải xuống, hash của file remote phải bằng hash của **chính file staging đã ký**.

Một checksum không được xác thực có thể bị thay cùng artifact. Vì vậy, hash bằng nhau là bằng chứng hai bản sao có cùng byte; chữ ký hợp lệ và fingerprint được tin cậy mới bổ sung bằng chứng về khóa ký.

### Bảng inventory mẫu

| Artifact | Có trong publication? | Chữ ký tương ứng | Verify | SHA-256 đã ghi nhận |
|---|---|---|---|---|
POM | Có | `.pom.asc` | PASS/FAIL | Giá trị hash của POM |
JAR chính | Có | `.jar.asc` | PASS/FAIL | Giá trị hash của JAR |
Sources JAR | Theo publication | `-sources.jar.asc` | PASS/FAIL | Giá trị hash của sources |
Javadoc JAR | Theo publication | `-javadoc.jar.asc` | PASS/FAIL | Giá trị hash của Javadoc |
Gradle metadata | Nếu được publish và cần ký | `.module.asc` | PASS/FAIL | Giá trị hash của metadata |

Không đánh dấu PASS cho một tệp chỉ vì file chữ ký có tồn tại. Phải chạy verify trên đúng cặp file và ghi nhận kết quả thực tế.

## 7. Đảm bảo publisher upload đúng những tệp đã xác minh

Sau khi verify toàn bộ staging, cần cố định bộ artifact đó. Từ thời điểm này đến lúc upload:

- Không rebuild, repackage hoặc sửa nội dung artifact.
- Không regenerate POM hay metadata sau khi ký.
- Không copy nhầm artifact từ thư mục build cũ.
- Không đổi version, classifier hoặc tên tệp nhưng giữ lại chữ ký cũ.
- Không chạy formatter, flattening hoặc bước biến đổi nào trên POM sau ký.
- Publisher phải lấy đúng các file đã kiểm tra và các chữ ký tương ứng.

Nếu quy trình upload tạo bundle hoặc ZIP trung gian, cần xác nhận các file thành phần bên trong bundle giống hệt file staging. Nếu một bước publish bắt buộc sửa metadata, hãy đặt bước đó **trước ký**, rồi ký và verify lại bộ output cuối cùng.

### Nếu phát hiện cần sửa một tệp sau khi ký

1. Dừng upload hoặc hủy publication chưa phát hành.
2. Sửa nguồn tạo artifact và sinh lại đúng phiên bản/tập file theo quy trình.
3. Tạo lại chữ ký cho tất cả tệp đã thay đổi; nếu không chắc tệp nào bị thay đổi, ký và verify lại toàn bộ tập phát hành.
4. Tạo lại checksum manifest.
5. Verify lần nữa trên thư mục staging mới.
6. Chỉ upload bộ tệp vừa được kiểm tra.

Không chép chữ ký cũ sang artifact mới. Chữ ký cũ không có giá trị cho nội dung mới dù tên file không đổi.

## 8. Tải lại từ staging hoặc Maven Central để xác minh

Kiểm tra local staging bảo đảm bộ file chuẩn bị upload là hợp lệ. Để chứng minh repository đang phục vụ đúng nội dung đó, cần **tải lại artifact và chữ ký từ chính URL publication** sau khi upload hoặc sau khi bản phát hành đã được đồng bộ.

Ví dụ đường dẫn Maven Central cho tọa độ:

```text
com.example.platform:date-utils:1.2.0
```

được ánh xạ thành thư mục:

```text
com/example/platform/date-utils/1.2.0/
```

Tên domain và URL cụ thể phụ thuộc repository endpoint được sử dụng. Sau khi artifact có thể tải, lấy cả JAR và chữ ký:

```sh
curl -fL -o date-utils-1.2.0.jar "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.jar"
curl -fL -o date-utils-1.2.0.jar.asc "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.jar.asc"
```

Sau đó xác minh:

```sh
gpg --verify date-utils-1.2.0.jar.asc date-utils-1.2.0.jar
sha256sum date-utils-1.2.0.jar
```

So sánh hash với manifest staging. Lặp lại cho POM, sources JAR, Javadoc JAR và các artifact khác trong publication. Với repository staging của nhà cung cấp, dùng URL staging thực tế trước; sau khi phát hành và đồng bộ tới Maven Central, kiểm tra lại URL Central.

**Lưu ý về thời gian đồng bộ:** ngay sau khi upload, artifact có thể chưa có sẵn trên mọi endpoint/cache. Nếu URL chưa trả file, kiểm tra trạng thái publication và đợi quá trình đồng bộ hoàn tất theo quy trình repository; không diễn giải một lỗi chưa đồng bộ thành lỗi chữ ký.

### Kiểm tra POM tải về

POM là một artifact phát hành và cần được kiểm tra như các file khác:

```sh
curl -fL -o date-utils-1.2.0.pom "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.pom"
curl -fL -o date-utils-1.2.0.pom.asc "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.pom.asc"
gpg --verify date-utils-1.2.0.pom.asc date-utils-1.2.0.pom
```

Không lấy POM từ workspace rồi dùng chữ ký tải từ Central để verify. Phải dùng **POM tải từ cùng publication URL** với chữ ký đi kèm.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
`BAD signature` sau khi đóng gói | JAR/POM đã bị thay đổi sau khi ký | Tạo lại chữ ký trên file cuối và verify lại |
Verify local PASS nhưng tải từ repository FAIL | Publisher upload file khác, metadata bị biến đổi hoặc chữ ký không khớp | Tải cả artifact và `.asc` từ cùng URL, so hash với staging và kiểm tra bundle |
`No public key` | Thiếu public key trong keyring | Import key từ nguồn tin cậy, đối chiếu fingerprint rồi verify |
`Good signature` nhưng không tin danh tính | Chưa xác minh fingerprint ngoài băng hoặc key đã hết hạn/thu hồi | Kiểm tra nguồn công bố fingerprint và trạng thái khóa |
POM có chữ ký nhưng JAR không có | Chỉ ký một phần publication | Đối chiếu inventory và ký đủ artifact theo yêu cầu |
Sources/Javadoc JAR không xác minh | Artifact đính kèm được tạo sau bước ký hoặc không được attach vào signing task | Đảm bảo attach trước khi ký; kiểm tra từng file chữ ký |
Checksum khác sau khi tải | File tải về khác byte với file staging hoặc tải nhầm version | Xác minh URL, GAV, classifier và nguồn publication |
Chữ ký tên đúng nhưng verify sai | File `.asc` thuộc artifact khác hoặc artifact bị thay | Kiểm tra cặp tên file, fingerprint và nội dung; ký lại bộ đúng |
Upload bundle thành công nhưng artifact bên trong sai | Bundle lấy từ thư mục khác hoặc có bước biến đổi sau ký | Kiểm tra inventory bên trong bundle trước upload |

## 10. Checklist xác minh cuối cùng

Trước khi cho phép upload, xác nhận:

- [ ] Đã chốt GAV, classifier và danh sách artifact cuối cùng.
- [ ] POM/metadata đã ở trạng thái cuối; không còn bước sửa sau ký.
- [ ] Public key đã import và fingerprint được xác nhận qua kênh tin cậy.
- [ ] Khóa ký còn hiệu lực, đúng capability và đúng người/job được ủy quyền.
- [ ] Mỗi artifact cần ký có file detached signature tương ứng.
- [ ] Đã chạy `gpg --verify signature.asc artifact` trên từng cặp tệp.
- [ ] Đã ghi SHA-256 cho từng artifact trong inventory.
- [ ] Publisher upload đúng thư mục/bundle đã kiểm tra.
- [ ] Sau khi repository đồng bộ, đã tải lại artifact và chữ ký từ URL publication.
- [ ] Chữ ký tải về xác minh thành công và checksum khớp với staging.

## 11. Bài tập tự kiểm tra

**Bài 1.** Bạn ký `date-utils-1.2.0.jar` thành công. Sau đó pipeline thêm một file cấu hình vào JAR bằng cách đóng gói lại. Có thể giữ file `date-utils-1.2.0.jar.asc` cũ không?

**Đáp án:** Không. Việc đóng gói lại làm thay đổi byte của JAR. Cần ký lại JAR mới và xác minh chữ ký trên đúng bản mới.

**Bài 2.** `gpg --verify` báo `Good signature`, nhưng fingerprint trong tài liệu dự án khác fingerprint của khóa đã dùng. Có thể upload không?

**Đáp án:** Không. Chữ ký chỉ khớp với khóa đang được dùng; cần xác định khóa nào là khóa phát hành được tin cậy, kiểm tra khả năng key bị thay thế hoặc cấu hình ký nhầm và xử lý trước khi publish.

**Bài 3.** Verify local staging PASS nhưng verify file tải từ Central FAIL. Cần kiểm tra gì đầu tiên?

**Đáp án:** Đảm bảo artifact và `.asc` được tải từ cùng GAV/version/classifier và cùng repository URL; so sánh SHA-256 file tải với staging. Nếu hash khác, publisher có thể đã upload file khác hoặc có bước biến đổi sau ký.

**Bài 4.** Chỉ có `date-utils-1.2.0.jar.asc` nhưng không có `date-utils-1.2.0.pom.asc`. Publication có đạt chưa?

**Đáp án:** Chưa thể kết luận đạt. Phải đối chiếu chính sách và inventory của publication; nếu POM thuộc tập artifact phải ký, cần có chữ ký và xác minh POM cuối cùng.

## 12. Nguyên tắc phát hành

Hãy coi thư mục staging đã xác minh là **nguồn duy nhất** cho bước upload. Hoàn tất build, tạo POM và các artifact đính kèm trước; ký từng tệp bằng khóa đã được xác thực; verify trên chính các tệp đó; ghi checksum; upload nguyên trạng; rồi tải lại từ repository để xác minh lần cuối. Quy trình này chứng minh rằng chữ ký gắn với nội dung thực tế consumer nhận được, thay vì chỉ chứng minh một bản build khác từng được ký thành công.
