# Chẩn đoán chữ ký không khớp hoặc khóa công khai không thể xác minh

Maven Central yêu cầu artifact được ký bằng OpenPGP. Mỗi file nội dung được publish cần một chữ ký detached dạng ASCII-armored có đuôi .asc để consumer kiểm tra file đó được ký bằng khóa tương ứng. Vì vậy, lỗi chữ ký có thể xuất hiện ở nhiều thời điểm: GPG không tạo được chữ ký trong CI, chữ ký không khớp với JAR đã đóng gói, Central không tìm thấy public key, key đã hết hạn hoặc chữ ký được tạo bằng signing subkey mà Central không xác minh theo cách mong đợi.

Cần phân biệt hai câu hỏi:

- **Chữ ký có khớp với byte của file không?** Đây là kiểm tra mật mã bằng GPG.
- **Public key đó có thực sự thuộc publisher mà consumer tin cậy không?** Đây là kiểm tra danh tính bằng fingerprint lấy từ một kênh đáng tin cậy.

Thông báo Good signature chỉ trả lời câu hỏi thứ nhất. Nếu fingerprint chưa được xác minh, người kiểm tra vẫn chưa biết ai kiểm soát khóa đã ký artifact.

Bài học thuộc chương **Chẩn đoán lỗi** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, tập trung vào việc khoanh vùng lỗi chữ ký, xác minh public key, kiểm tra keyserver, sửa cấu hình Maven/Gradle và chuẩn bị lại bundle phát hành.

## 1. Hiểu đúng cặp artifact và chữ ký detached

GPG tạo chữ ký detached: file chữ ký được phân phối riêng, không sửa nội dung artifact. Ví dụ:

~~~text
retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
~~~

File .asc chứa dữ liệu chữ ký cho đúng byte của retry-client-1.6.0.jar. Nếu JAR thay đổi dù chỉ một byte sau khi ký, phép xác minh sẽ thất bại.

Với một Java library thông thường, các file nội dung/metadata cần chữ ký gồm:

~~~text
retry-client-1.6.0.pom
retry-client-1.6.0.jar
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
~~~

Mỗi file trên cần chữ ký tương ứng:

~~~text
retry-client-1.6.0.pom.asc
retry-client-1.6.0.jar.asc
retry-client-1.6.0-sources.jar.asc
retry-client-1.6.0-javadoc.jar.asc
~~~

Central yêu cầu chữ ký GPG/PGP cho từng file được triển khai. File checksum không cần chữ ký; file .asc cũng không cần checksum sidecar. Parent POM/BOM vẫn là artifact POM và phải có chữ ký của chính POM.

### Ba thành phần không thay thế nhau

| Thành phần | Vai trò | Không chứng minh điều gì? |
| --- | --- | --- |
| SHA-256/SHA-1 checksum | Phát hiện byte của file khác với digest đã ghi nhận. | Không xác nhận ai tạo file. |
| GPG/PGP signature | Xác nhận byte của file khớp với chữ ký được tạo bởi private key tương ứng. | Không tự xác nhận danh tính chủ sở hữu khóa. |
| Public key fingerprint | Định danh chính xác public key cần tin cậy. | Không chứng minh artifact được build an toàn hoặc không có lỗi. |

Một checksum đúng không thay thế chữ ký. Một chữ ký mật mã hợp lệ cũng không đủ nếu fingerprint của public key không được đối chiếu với publisher đã xác minh.

## 2. Nhận diện triệu chứng trước khi sửa khóa

| Triệu chứng | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| GPG báo Good signature | Chữ ký khớp với file và public key đã có trong keyring. | Đối chiếu fingerprint với nguồn tin cậy; xem trạng thái trust riêng. |
| GPG báo BAD signature | File không khớp chữ ký hoặc đang dùng nhầm file .asc. | Kiểm tra cặp file, thời điểm ký và mọi bước sửa artifact sau khi ký. |
| No public key / Can't check signature | Máy xác minh chưa có public key tương ứng. | Lấy key ID từ thông báo, tải public key từ keyserver được hỗ trợ và xác minh fingerprint. |
| No valid OpenPGP data found | File .asc rỗng, bị cắt, sai định dạng hoặc không phải chữ ký OpenPGP. | Kiểm tra kích thước, encoding, đường dẫn và nội dung file .asc. |
| Signature expired / key expired | Chữ ký hoặc khóa đã hết thời hạn. | Kiểm tra ngày ký, ngày hết hạn và cập nhật public key theo hướng dẫn. |
| Key revoked | Khóa đã bị thu hồi. | Dừng dùng khóa đó; xác định lý do thu hồi và chuyển sang key pair hợp lệ theo quy trình. |
| Central báo thiếu hoặc không xác minh được signature | Bundle thiếu .asc, sai tên, sai nội dung, keyserver không có public key hoặc key không phù hợp. | Kiểm tra staging inventory, xác minh từng cặp file và public key trên keyserver. |
| Local verify thành công nhưng Portal validation thất bại | Máy local và Central có thể đang dùng keyring/public key khác nhau; cũng có thể vướng signing subkey hoặc keyserver. | Ghi fingerprint signer, kiểm tra public key được phân phối và đọc lỗi validation chi tiết. |

Không tạo key pair mới ngay khi thấy BAD signature hoặc No public key. Trước tiên cần biết lỗi thuộc file, chữ ký, public key, trust hay thời hạn khóa.

## 3. Kiểm tra GPG và keyring trên máy tạo chữ ký

Bắt đầu bằng việc xác nhận GnuPG có sẵn:

~~~bash
gpg --version
~~~

Liệt kê public key và fingerprint:

~~~bash
gpg --list-keys --keyid-format long
gpg --fingerprint FULL_KEY_FINGERPRINT
~~~

Liệt kê secret key mà build có thể dùng:

~~~bash
gpg --list-secret-keys --keyid-format long
~~~

Kiểm tra các chữ ký/key subkey:

~~~bash
gpg --list-signatures --keyid-format 0xshort
~~~

Đối chiếu các thông tin:

- Public key có tồn tại trong keyring không?
- Secret key tương ứng có sẵn trên runner ký không?
- Fingerprint đầy đủ có trùng với fingerprint mà tổ chức đã xác nhận không?
- UID name/email có đúng publisher identity đã công bố không?
- Key hoặc signing capability có hết hạn/thu hồi không?
- GPG có nhiều key và đang tự chọn nhầm key mặc định không?
- Có signing subkey được chọn thay cho primary key không?

Không chỉ dựa vào short key ID gồm 8 ký tự cuối. Key ID ngắn có thể gây nhầm lẫn; dùng fingerprint đầy đủ để đối chiếu và quản lý danh tính khóa.

## 4. Xác minh chữ ký với đúng file

Giả sử đã có artifact và chữ ký tương ứng:

~~~bash
gpg --verify \
  retry-client-1.6.0.jar.asc \
  retry-client-1.6.0.jar
~~~

Đối với POM, Sources JAR và Javadoc JAR, xác minh từng cặp riêng:

~~~bash
gpg --verify retry-client-1.6.0.pom.asc retry-client-1.6.0.pom
gpg --verify retry-client-1.6.0-sources.jar.asc retry-client-1.6.0-sources.jar
gpg --verify retry-client-1.6.0-javadoc.jar.asc retry-client-1.6.0-javadoc.jar
~~~

Kết quả cần có:

- GPG đọc được file chữ ký.
- Chữ ký được xác minh thành công đối với đúng artifact.
- GPG hiển thị key ID/fingerprint của signer.
- Signer khớp với public key đã được xác minh qua kênh tin cậy.
- Khóa không ở trạng thái hết hạn hoặc thu hồi tại thời điểm cần xác minh theo policy.

Nếu chỉ chạy:

~~~bash
gpg --verify retry-client-1.6.0.jar.asc
~~~

GPG có thể suy ra tên file dữ liệu từ tên chữ ký. Khi điều tra lỗi, nên truyền rõ cả hai đường dẫn để tránh xác minh nhầm artifact cùng tên hoặc thư mục khác.

### Xác minh với keyring sạch

Máy developer có thể đã import sẵn public key từ trước, trong khi CI hoặc Central không có cùng keyring. Tạo một GPG home tạm để kiểm tra độc lập:

~~~bash
mkdir -p verify-gnupg
chmod 700 verify-gnupg

gpg --homedir verify-gnupg \
  --keyserver keyserver.ubuntu.com \
  --recv-keys FULL_KEY_FINGERPRINT

gpg --homedir verify-gnupg \
  --fingerprint FULL_KEY_FINGERPRINT

gpg --homedir verify-gnupg \
  --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
~~~

Cách này giúp phân biệt public key đã được cài sẵn trong keyring cá nhân với public key thực sự có thể lấy từ keyserver. Sau khi kiểm tra, thư mục verify-gnupg chỉ là dữ liệu public/verification tạm thời; không đưa private key vào đó.

## 5. Đọc kết quả GPG: hợp lệ không đồng nghĩa đã tin cậy

### Good signature

Ví dụ:

~~~text
gpg: Signature made ...
gpg:                using RSA key FULL_FINGERPRINT
gpg: Good signature from "Acme Release <release@acme.example>"
~~~

Điều này cho biết chữ ký khớp với file đang kiểm tra theo public key được tìm thấy. Tiếp theo phải đối chiếu fingerprint với fingerprint publisher đã công bố qua kênh đáng tin cậy.

### Good signature nhưng key chưa được trust

GPG có thể hiển thị Good signature cùng cảnh báo kiểu:

~~~text
WARNING: This key is not certified with a trusted signature!
There is no indication that the signature belongs to the owner.
~~~

Đây không phải BAD signature. Nó có nghĩa phép kiểm tra mật mã thành công nhưng trust database của máy chưa xác nhận danh tính UID. Kiểm tra fingerprint đầy đủ từ kênh độc lập như website chính thức của dự án, tài liệu phát hành hoặc kênh liên hệ đã xác thực.

Không đánh dấu signer đã được xác minh chỉ vì tên/email trong UID giống tên dự án. UID có thể được tạo bởi bất kỳ người nào; fingerprint mới là định danh khóa cần đối chiếu.

### BAD signature

Ví dụ:

~~~text
gpg: BAD signature from "Acme Release <release@acme.example>"
~~~

Các nguyên nhân phổ biến:

- JAR/POM đã thay đổi sau khi ký.
- Chữ ký được tạo cho artifact version khác.
- Đang ghép nhầm .asc của main JAR với Sources JAR hoặc classifier khác.
- CI lấy .asc từ cache/build cũ.
- File được copy, transform hoặc đóng gói lại sau khi ký.
- File tải xuống bị hỏng hoặc không đầy đủ.

Tạo lại artifact từ source đã chốt, ký lại đúng file cuối cùng và xác minh ngay sau ký.

### No public key

Ví dụ:

~~~text
gpg: Signature made ...
gpg:                using RSA key FULL_FINGERPRINT
gpg: Can't check signature: No public key
~~~

Chữ ký cho biết key ID/fingerprint của signer, nhưng keyring hiện tại chưa có public key tương ứng. Lấy public key từ keyserver được Central hỗ trợ, sau đó kiểm tra fingerprint trước khi xác minh lại.

### File chữ ký hỏng hoặc không đúng định dạng

Nếu GPG báo không tìm thấy dữ liệu OpenPGP hợp lệ, kiểm tra:

- File .asc có rỗng hoặc bị truncate không?
- Có upload nhầm log text hoặc public key thay vì detached signature không?
- File có bị đổi tên nhầm giữa .asc và .asc.pub không?
- Build script có ghi đè chữ ký bằng output của task khác không?
- Archive upload có chứa đúng .asc đã được kiểm tra local không?

## 6. Đối chiếu fingerprint và phân phối public key

Sonatype yêu cầu publisher tạo key pair và phân phối public key lên keyserver để người dùng có thể xác minh artifact. Các keyserver được Sonatype liệt kê là:

- keyserver.ubuntu.com
- keys.openpgp.org
- pgp.mit.edu

Ví dụ lấy public key:

~~~bash
gpg --keyserver keyserver.ubuntu.com \
  --recv-keys FULL_KEY_FINGERPRINT

gpg --fingerprint FULL_KEY_FINGERPRINT
~~~

Ví dụ gửi public key lên keyserver:

~~~bash
gpg --keyserver keyserver.ubuntu.com \
  --send-keys FULL_KEY_FINGERPRINT
~~~

Chỉ gửi **public key** lên keyserver. Không gửi secret/private key hoặc passphrase.

### Xác minh fingerprint từ nguồn độc lập

Quy trình đáng tin cậy:

1. Lấy fingerprint mà release team công bố trên website hoặc tài liệu chính thức.
2. Lấy public key từ keyserver.
3. Chạy gpg --fingerprint trên public key vừa import.
4. So sánh toàn bộ fingerprint, không chỉ 8 ký tự cuối.
5. Kiểm tra UID và trạng thái key.
6. Chạy gpg --verify với artifact và .asc.

Không lấy fingerprint từ chính file .asc đang cần xác minh rồi coi đó là bằng chứng độc lập. Chữ ký chỉ chỉ ra khóa nào đã ký; nó không tự chứng minh khóa thuộc đúng publisher.

### Keyserver chưa có public key

Nếu GPG báo No public key hoặc Central không thể tìm key:

- Xác nhận key đã được gửi lên keyserver được hỗ trợ.
- Kiểm tra fingerprint/key ID khi gửi và khi nhận.
- Thử lấy key từ một keyserver được hỗ trợ khác.
- Kiểm tra public key có bị thu hồi hoặc UID chưa được công bố đầy đủ hay không.
- Chờ keyserver đồng bộ nếu vừa cập nhật public key, rồi thử import lại.
- Lưu response và fingerprint để điều tra nếu Portal vẫn không xác minh được.

Không đổi sang một public key ngẫu nhiên chỉ để làm validation pass. Public key phải khớp với private key đã ký artifact.

## 7. Kiểm tra thời hạn, thu hồi và thay đổi khóa

### Key đã hết hạn

Liệt kê thời hạn:

~~~bash
gpg --list-keys --keyid-format long FULL_KEY_FINGERPRINT
gpg --list-secret-keys --keyid-format long FULL_KEY_FINGERPRINT
~~~

Nếu key hết hạn nhưng private key vẫn thuộc quyền kiểm soát của publisher, Sonatype hướng dẫn có thể gia hạn thời hạn key rồi phân phối lại public key lên keyserver.

Các bước ở mức khái quát:

1. Xác nhận đúng key pair và quyền kiểm soát private key.
2. Backup key theo quy trình bảo vệ khóa của tổ chức.
3. Gia hạn thời hạn key bằng GPG.
4. Lưu thay đổi.
5. Gửi lại public key đã cập nhật lên keyserver.
6. Import lại public key trên keyring kiểm chứng.
7. Xác minh fingerprint và ký thử một file trước release.

Không tạo key pair mới chỉ vì key hiện tại vừa hết hạn nếu publisher vẫn kiểm soát được key và có thể gia hạn an toàn.

### Key bị thu hồi hoặc nghi bị lộ

Nếu private key bị lộ, mất quyền kiểm soát hoặc bị thu hồi:

- Dừng dùng key đó để ký release mới.
- Giữ lại bằng chứng, public key và thông tin revocation.
- Tạo key pair mới theo quy trình quản lý khóa.
- Phân phối public key mới và công bố fingerprint qua kênh chính thức.
- Cập nhật Maven/Gradle/CI secrets để dùng key mới.
- Chạy thử signing và verification trước khi phát hành.

Không cố làm cho một key đã bị thu hồi trở thành trusted bằng cách bỏ qua cảnh báo. Nếu release cũ có vấn đề về trust, xử lý theo quy trình incident và thông báo người tiêu thụ.

## 8. Chẩn đoán signing subkey theo yêu cầu của Maven Central

OpenPGP cho phép một primary key có các subkey. Nhiều công cụ GPG có thể tự chọn signing subkey khi ký. Tuy nhiên, hướng dẫn GPG của Sonatype nêu rằng Maven và Nexus Repository Manager có thể chỉ xác minh theo primary key; signing subkey có thể khiến Central không xác minh được artifact như mong đợi.

Kiểm tra key structure:

~~~bash
gpg --list-keys --keyid-format long FULL_KEY_FINGERPRINT
gpg --list-secret-keys --keyid-format long FULL_KEY_FINGERPRINT
gpg --list-signatures --keyid-format 0xshort
~~~

Trong output:

- Dòng bắt đầu bằng **pub/sec** mô tả primary public/secret key.
- Dòng bắt đầu bằng **sub/ssb** mô tả subkey.
- Ký hiệu **S** biểu thị khả năng ký.
- Ký hiệu **E** biểu thị khả năng mã hóa.

Nếu có signing subkey, xác minh signer thực tế của file .asc:

~~~bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
~~~

Đối chiếu key ID/fingerprint mà GPG hiển thị với primary key và signing subkey trong keyring.

Sonatype hướng dẫn dùng primary key để ký artifact trên Central. Nếu key đã có signing subkey và đang được phân phối, đừng tự ý xóa subkey trên máy build. Việc thay đổi key material ảnh hưởng tới public key đã công bố. Phối hợp với key owner, backup key theo chính sách, và nếu key đã được phân phối thì tài liệu Sonatype khuyến nghị revoke signing subkey thay vì xóa nó. Sau khi điều chỉnh, phân phối lại public key và ký thử để xác nhận signer là primary key.

Gradle Signing Plugin có hỗ trợ OpenPGP subkey ở cấp công cụ. Điều đó không tự đảm bảo Central chấp nhận mọi cấu hình subkey; hãy tuân theo yêu cầu xác minh của Central và kiểm tra signer trong file .asc thực tế.

## 9. Tìm nguyên nhân chữ ký không khớp

Khi local verify báo BAD signature, điều tra cặp file trước rồi mới kiểm tra keyserver.

| Nguyên nhân | Cách nhận biết | Cách sửa |
| --- | --- | --- |
| Artifact đổi sau khi ký | Hash của file trước/sau bước packaging khác nhau | Ký sau bước tạo artifact cuối cùng; không sửa JAR/POM sau ký. |
| Dùng nhầm .asc | Tên/version/classifier trong staging không khớp | Ghép chữ ký theo đúng GAV, classifier và extension. |
| Chữ ký cũ trong cache | Clean build tạo artifact mới nhưng .asc vẫn giữ timestamp cũ | Dọn staging/build output của đúng module rồi ký lại. |
| CI chọn nhầm key | GPG ký được nhưng fingerprint khác release policy | Cấu hình rõ keyname/key fingerprint và kiểm tra signer. |
| Keyserver không có public key | Local keyring verify được, keyring sạch không verify được | Publish public key lên keyserver được hỗ trợ và xác minh lại. |
| Key hết hạn/thu hồi | GPG hiển thị trạng thái expiry/revocation | Gia hạn key còn kiểm soát được hoặc rotate khỏi key đã bị compromise. |
| Signing subkey | GPG hiển thị signer là subkey, Central không xác minh được | Làm theo hướng dẫn Sonatype để ký bằng primary key. |
| File .asc bị cắt hoặc đổi encoding | GPG không đọc được OpenPGP packet | Tạo lại ASCII-armored detached signature và kiểm tra file sau copy. |
| Multi-module dùng nhiều key | Một số module verify được, một số module không | Chuẩn hóa key/signing configuration cho tất cả module được publish. |
| Upload khác staging đã kiểm tra | Hash bundle hoặc file giải nén không khớp | Tạo lại bundle từ staging đã verify và so sánh digest. |

### Artifact bị sửa sau khi ký

Thứ tự đúng:

1. Build JAR/POM/Sources/Javadoc.
2. Chạy shading, repackaging hoặc resource filtering nếu có.
3. Chốt file cuối cùng.
4. Tạo chữ ký detached cho từng file.
5. Xác minh từng cặp file.
6. Tạo checksum theo yêu cầu.
7. Đóng bundle và kiểm tra inventory.
8. Upload đúng bundle đã được kiểm tra.

Nếu chạy shading hoặc sửa manifest sau bước ký, chữ ký cũ không còn hợp lệ. Không copy .asc cũ sang artifact mới dù tên file giống nhau.

## 10. Ký file thủ công để khoanh vùng

Có thể tạo chữ ký detached ASCII-armored bằng GPG:

~~~bash
gpg --armor --detach-sign retry-client-1.6.0.jar
~~~

GPG tạo file:

~~~text
retry-client-1.6.0.jar.asc
~~~

Xác minh:

~~~bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
~~~

Lệnh này hữu ích để xác định key pair và file có thể ký/xác minh độc lập với Maven/Gradle. Nếu ký thủ công thành công nhưng build plugin thất bại, tập trung kiểm tra plugin configuration, key selection, GPG home, passphrase và thời điểm plugin chạy.

Không dùng file ký thủ công để ghi đè output release mà chưa kiểm tra toàn bộ Sources/Javadoc/POM. Mỗi file được publish cần đúng chữ ký riêng.

## 11. Cấu hình ký bằng Maven

Central Publishing Maven Plugin không tự tạo GPG signatures. Plugin hỗ trợ tạo bundle và checksum; publisher vẫn phải cấu hình bước tạo chữ ký và các prerequisite khác.

Apache Maven GPG Plugin có goal gpg:sign để ký project artifact, POM và các attached artifacts. Ví dụ:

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
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Khi chạy release:

~~~bash
mvn clean deploy
~~~

Maven chạy các phase trước deploy, trong đó verify tạo chữ ký cho artifact đã attach. Sau đó Central Publishing Maven Plugin stage bundle để upload.

Kiểm tra:

- maven-gpg-plugin được kích hoạt trong release profile.
- Plugin version được pin rõ ràng.
- GPG executable có trên PATH của runner.
- GPG home chứa đúng secret key.
- Key được chọn đúng; nếu có nhiều key, không dựa vào thứ tự mặc định.
- Sources/Javadoc đã attach trước khi signing goal chạy.
- Bundle staging có đủ .asc cho POM, JAR và các attached artifacts.

### Chọn key và passphrase an toàn

Apache Maven GPG Plugin hỗ trợ cấu hình keyname để chọn key cụ thể. Tránh lưu passphrase dạng rõ trong POM, command line hoặc repository.

Ưu tiên:

- GPG agent trong môi trường developer tương tác.
- Environment variable được inject từ secret store trong CI batch job.
- Cấu hình bestPractices để plugin từ chối các cách truyền secret không an toàn.
- Giới hạn quyền truy cập secret key và passphrase cho release job.

Maven GPG Plugin hiện dùng biến môi trường mặc định MAVEN_GPG_PASSPHRASE cho passphrase ở chế độ batch. Không in biến này hoặc debug output chứa secret ra log.

Nếu ký thủ công được nhưng Maven không ký đúng key, kiểm tra keyname, GPG home, default key selection và execution phase. Nếu Maven tạo chữ ký nhưng Portal không xác minh được, kiểm tra signer fingerprint, keyserver và signing subkey.

## 12. Cấu hình ký bằng Gradle

Gradle Signing Plugin hỗ trợ OpenPGP và có thể ký toàn bộ artifacts của Maven publication.

Ví dụ Kotlin DSL dùng GnuPG trên máy build:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.acme.platform"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    useGpgCmd()
    sign(publishing.publications["mavenJava"])
}
~~~

Signing Plugin tự gắn chữ ký vào publication. Khi chạy:

~~~bash
./gradlew publish
~~~

Kiểm tra output staging có .asc tương ứng với POM, JAR, Sources và Javadoc.

### Dùng in-memory key trong CI

Gradle cũng hỗ trợ truyền ASCII-armored private key và passphrase từ secret store qua project properties:

~~~kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
~~~

CI có thể inject các giá trị tương ứng qua environment variables theo quy ước Gradle project properties. Không commit private key/passphrase vào gradle.properties của repository.

Gradle Signing Plugin hỗ trợ subkey, nhưng Central có yêu cầu riêng về primary-key signing. Vì vậy, sau khi Gradle tạo .asc, luôn kiểm tra signer bằng GPG và đối chiếu với yêu cầu Sonatype trước khi upload.

## 13. Kiểm tra toàn bộ chữ ký trong staging trước upload

Tạo inventory các file nội dung được publish và xác minh từng file:

~~~bash
find target/central-staging -type f \
  \( -name "*.pom" -o -name "*.jar" -o -name "*.zip" \) \
  -print
~~~

Với mỗi file nội dung/metadata, kiểm tra có chữ ký .asc tương ứng. Ví dụ:

~~~bash
gpg --verify \
  target/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom.asc \
  target/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom

gpg --verify \
  target/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc \
  target/central-staging/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

Sau đó kiểm tra Sources/Javadoc và mọi classifier khác. Nếu bundle có nhiều module, không chỉ verify artifact chính; một POM hoặc Sources JAR thiếu signature cũng có thể khiến validation thất bại.

### Không ký file checksum hoặc ký file .asc

Central yêu cầu:

- .asc cho từng file nội dung/metadata được triển khai.
- .md5 và .sha1 cho từng file nội dung/metadata theo requirements hiện hành.
- Không cần checksum cho file .asc.
- Không cần .asc cho file checksum.

Không tạo chuỗi .asc.asc hoặc checksum cho .asc để cố khắc phục signature error. Kiểm tra đúng cặp file gốc.

## 14. Khi local verify thành công nhưng Central validation thất bại

Nếu local GPG báo Good signature nhưng Portal vẫn FAILED, đi theo thứ tự:

1. Lưu deployment ID và validation error đầy đủ.
2. Xác định component/file cụ thể bị lỗi.
3. So sánh SHA-256 của file trong staging với file đã giải nén từ bundle.
4. Chạy gpg --verify trên file đã giải nén từ bundle, không chỉ file trong target trước khi đóng gói.
5. Ghi fingerprint signer thực tế.
6. Xác minh public key cùng fingerprint đã được phân phối lên keyserver được Central hỗ trợ.
7. Kiểm tra key hết hạn, bị thu hồi hoặc dùng signing subkey.
8. Kiểm tra .asc có đúng tên và cùng thư mục với file tương ứng.
9. Tạo bundle mới sau khi sửa và kiểm tra lại trước upload.

Nếu cần Central Support điều tra FAILED deployment, giữ deployment đó và không drop trước khi được hướng dẫn. Các file gắn với deployment có thể hữu ích cho quá trình hỗ trợ.

## 15. Bảo vệ private key trong workstation và CI

Private key cho phép tạo chữ ký thay mặt publisher. Nếu bị lộ, người khác có thể tạo artifact mang chữ ký đó. Bảo vệ key quan trọng ngang với việc kiểm tra chữ ký.

Khuyến nghị:

- Chỉ lưu private key trong secret manager hoặc GPG home có quyền truy cập giới hạn.
- Dùng passphrase mạnh và không ghi vào source code.
- Không truyền passphrase bằng tham số command line nếu có thể xuất hiện trong process list hoặc terminal history.
- Không bật shell tracing khi chạy lệnh ký hoặc upload.
- Không in environment variables, GPG home dump hoặc secret settings vào CI log.
- Giới hạn release workflow có quyền sử dụng signing secret.
- Dùng key riêng cho signing; không dùng key mã hóa hoặc key cá nhân không thuộc release policy.
- Backup key theo chính sách bảo mật, mã hóa và kiểm soát quyền truy cập.
- Có quy trình revoke/rotate khi key bị lộ hoặc người quản lý key thay đổi.

Không upload private key lên keyserver. Chỉ public key được phân phối để consumer xác minh.

## 16. Ma trận chẩn đoán chữ ký

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| BAD signature | Artifact đổi sau khi ký hoặc ghép nhầm .asc | Rebuild file cuối, ký lại và verify cặp file. |
| No public key | Public key chưa được import hoặc chưa có trên keyserver | Lấy key theo fingerprint từ keyserver hỗ trợ và xác minh danh tính. |
| Good signature nhưng cảnh báo trust | Chữ ký hợp lệ, nhưng trust database chưa xác nhận UID | Đối chiếu fingerprint qua kênh độc lập; không bỏ qua danh tính. |
| Signature expired | Key hoặc signature hết hạn | Kiểm tra ngày ký, gia hạn key còn kiểm soát được và phân phối lại public key. |
| Key revoked | Key bị thu hồi | Dừng ký bằng key đó, điều tra và rotate theo policy. |
| No valid OpenPGP data | File .asc rỗng, sai định dạng hoặc bị cắt | Tạo lại ASCII-armored detached signature. |
| Central không tìm thấy public key | Key chưa được phân phối hoặc keyserver không phục vụ key | Publish public key lên keyserver hỗ trợ, kiểm tra lại fingerprint. |
| Local verify pass, Portal fail | Signer khác primary key, keyserver hoặc bundle khác file đã test | Verify file đã giải nén từ bundle và kiểm tra signer/key structure. |
| Maven ký bằng key khác | Có nhiều key và GPG chọn default key không mong muốn | Cấu hình keyname cụ thể, verify fingerprint sau ký. |
| Gradle không tạo .asc | Publication chưa được Signing Plugin ký hoặc task chưa chạy | Kiểm tra sign(publication), task graph và staging inventory. |
| Một module thiếu .asc | Multi-module plugin/execution không kế thừa hoặc module bị skip | Kiểm tra signing execution ở từng module được publish. |
| Signature sai sau shading | Artifact bị biến đổi sau signing | Đưa signing sau bước shading/repackaging cuối cùng. |

## 17. Bài thực hành: chữ ký local hợp lệ nhưng Central không xác minh được

Nhóm Acme chuẩn bị release:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Trong CI:

- Maven tạo JAR, Sources JAR, Javadoc JAR và POM.
- GPG tạo file .asc cho từng file.
- Local command gpg --verify báo Good signature.
- Central Publisher Portal validation FAILED và báo không thể xác minh một chữ ký.
- GPG keyring của runner có primary key và một signing subkey.
- Public key đã được gửi lên keyserver Ubuntu.

**Câu hỏi:**

1. Good signature trên runner có chứng minh Central sẽ xác minh được không?
2. Cần xác định fingerprint nào trong file .asc?
3. Vì sao signing subkey có thể gây lỗi với Central?
4. Cần kiểm tra file nào sau khi bundle được tạo?
5. Nếu public key chưa có trên keyserver, cần làm gì?
6. Có nên xóa signing subkey ngay trên runner production không?

**Hướng giải:**

1. Không. Local keyring có thể đã có public key và trust data mà Central không lấy được; Portal cũng cần xác minh theo yêu cầu của Central.
2. Chạy gpg --verify trên từng cặp file và ghi fingerprint/key ID của signer thực tế.
3. Sonatype ghi rõ Maven/Nexus có thể chỉ xác minh primary key. Nếu GPG ký bằng subkey, chữ ký có thể không được Central xác minh như mong đợi.
4. Giải nén đúng bundle đã upload, verify .asc với POM/JAR/Sources/Javadoc bên trong và so sánh digest với staging đã kiểm tra.
5. Gửi public key lên một keyserver được Sonatype hỗ trợ, sau đó import lại từ keyserver sạch và xác minh fingerprint.
6. Không. Trước tiên backup và xác nhận key structure với key owner. Nếu key đã được phân phối, Sonatype khuyến nghị revoke signing subkey thay vì xóa. Sau điều chỉnh, phân phối lại public key và kiểm tra signer trước release tiếp theo.

## 18. Checklist trước khi publish

| Hạng mục | Điều kiện đạt |
| --- | --- |
| GPG tool | GnuPG có phiên bản hoạt động trên workstation/CI. |
| Key pair | Có private key đúng publisher và public key tương ứng. |
| Fingerprint | Fingerprint đầy đủ đã được đối chiếu qua kênh đáng tin cậy. |
| Keyserver | Public key được phân phối tới keyserver Sonatype hỗ trợ. |
| Key validity | Key còn hiệu lực, chưa bị revoke; xử lý signing subkey theo yêu cầu Central. |
| Artifact final | JAR/POM/Sources/Javadoc đã hoàn tất mọi bước biến đổi trước khi ký. |
| Signature | Mỗi file nội dung/metadata có .asc detached signature tương ứng. |
| Local verify | Tất cả cặp artifact/.asc đều qua gpg --verify. |
| Signer identity | Fingerprint signer khớp primary key được release policy chấp nhận. |
| Maven/Gradle | Signing task/goal chạy trong release lifecycle và ký mọi publication/module. |
| CI secret | Private key/passphrase được inject an toàn, không lộ trong log. |
| Bundle | File .asc trong archive khớp file đã verify từ staging. |
| Checksums | Checksum sidecar được tạo theo Central requirements; không checksum .asc. |
| Portal validation | Đọc validation result và giữ deployment evidence nếu FAILED. |
| Rotation | Có quy trình revoke/rotate khi key hết hạn, bị lộ hoặc thay đổi owner. |

Chữ ký chỉ đáng tin khi đúng file được ký, public key có thể được tìm thấy và fingerprint được xác minh độc lập. Khi chữ ký không khớp, hãy kiểm tra byte của artifact và cặp .asc trước; khi public key không xác minh được, kiểm tra fingerprint, keyserver, thời hạn và cấu trúc primary/subkey. Xác minh các file trong chính bundle phát hành giúp phát hiện sai lệch trước khi Central nhận release.

## Tài liệu chính thức

- [Sonatype – Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/) — tạo key pair, liệt kê key, ký file, phân phối public key, gia hạn key và xử lý signing subkey.
- [Sonatype – Publishing Requirements](https://central.sonatype.org/publish/requirements/) — yêu cầu chữ ký .asc cho từng file triển khai và ngoại lệ checksum/signature.
- [Sonatype – Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — plugin upload bundle, checksum và các prerequisite mà publisher tự chuẩn bị.
- [Apache Maven – GPG Plugin Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html) — ký project artifact, POM và attached artifacts; cấu hình key và passphrase an toàn.
- [Apache Maven – GPG Plugin sign goal](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html) — tham số signing, GPG executable, keyname và best practices.
- [Gradle – The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html) — ký Maven publication, in-memory keys và GnuPG command signer.
- [Sonatype – Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) — không thay đổi component sau khi đã publish.
