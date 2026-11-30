# Đối chiếu thuật toán checksum và quy tắc tệp đi kèm theo yêu cầu Central

Khi phát hành một thư viện JVM lên Maven Central, mỗi artifact cần có những tệp đi kèm để người tiêu dùng kiểm tra dữ liệu tải về. Hai cơ chế quan trọng là **checksum** và **chữ ký số OpenPGP (GPG/PGP)**. Chúng cùng liên quan đến tính toàn vẹn nhưng trả lời hai câu hỏi khác nhau:

- Checksum: nội dung tệp hiện tại có tạo ra đúng digest được công bố hay không?
- Chữ ký số: nội dung tệp có khớp chữ ký được tạo bởi khóa riêng tương ứng với khóa công khai nào hay không?

Central hiện yêu cầu sidecar checksum **.md5** và **.sha1**, đồng thời yêu cầu chữ ký **.asc** cho các tệp được phát hành. **.sha256** và **.sha512** được hỗ trợ nhưng không bắt buộc. Vì MD5 và SHA-1 không còn phù hợp để bảo vệ chống va chạm trong các tình huống bảo mật, quy trình release nên tạo thêm SHA-256 hoặc SHA-512 để người dùng có digest mạnh hơn, đồng thời vẫn đáp ứng các sidecar tương thích mà Central yêu cầu.

Bài học tập trung vào việc chọn đúng thuật toán, xác định tệp nào cần sidecar, tạo và xác minh checksum/chữ ký, rồi kiểm tra bundle trước khi upload.

## 1. Checksum và chữ ký số bảo vệ điều gì?

Checksum là giá trị băm có độ dài cố định được tính từ byte của một tệp. Khi tải artifact, người dùng tính lại digest và so sánh với giá trị đã công bố. Nếu hai giá trị khác nhau, tệp tải về không giống dữ liệu được dùng để tạo checksum.

Chữ ký số OpenPGP dùng khóa riêng của publisher để ký dữ liệu. Người tiêu dùng dùng khóa công khai tương ứng để xác minh chữ ký. Nếu chữ ký hợp lệ và khóa công khai đã được xác thực đúng danh tính publisher, người dùng có thêm bằng chứng về nguồn phát hành và việc dữ liệu không bị thay đổi kể từ khi ký.

| Tiêu chí | Checksum (MD5/SHA-1/SHA-256/SHA-512) | Chữ ký OpenPGP (.asc) |
| --- | --- | --- |
| Đầu vào | Byte của tệp | Byte của tệp và khóa riêng ký |
| Đầu ra | Digest dạng hex | Tệp chữ ký detached |
| Xác minh bằng | Tính lại digest và so sánh | Dùng khóa công khai xác minh chữ ký |
| Phát hiện lỗi tải/corruption | Có | Có |
| Chứng minh dữ liệu do khóa publisher ký | Không | Có, nếu xác thực đúng danh tính khóa |
| Có bí mật không? | Không; digest công khai | Private key và passphrase phải được bảo vệ |
| Tệp đi kèm | Ví dụ library.jar.sha256 | Ví dụ library.jar.asc |

**Checksum không thay thế chữ ký.** Nếu kẻ tấn công có thể thay cả JAR lẫn tệp checksum được lưu cạnh nó, họ có thể tạo digest mới cho JAR giả mạo. Checksum chỉ giúp phát hiện sai khác so với giá trị tham chiếu mà người dùng tin cậy.

**Chữ ký cũng không tự xác thực danh tính ngoài đời thực.** Lệnh gpg --verify có thể xác nhận chữ ký khớp với khóa công khai đang có, nhưng người dùng vẫn cần kiểm tra fingerprint của khóa đó qua một kênh đáng tin cậy (ví dụ trang dự án hoặc tài liệu release độc lập). Tải khóa từ keyserver chỉ giúp phân phối khóa; không tự chứng minh khóa thuộc đúng publisher.

HTTPS bảo vệ đường truyền tới repository, checksum hỗ trợ so sánh byte, còn chữ ký OpenPGP giúp kiểm tra nguồn ký ở cấp artifact. Kết hợp các lớp này giúp kiểm chứng bản phát hành tốt hơn.

## 2. Đối chiếu bốn thuật toán checksum

Checksum sidecar chứa chuỗi digest được mã hóa bằng ký tự hex. Mỗi thuật toán tạo digest có độ dài cố định:

| Thuật toán | Độ dài digest | Độ dài chuỗi hex | Yêu cầu Central | Đánh giá sử dụng |
| --- | ---: | ---: | --- | --- |
| **MD5** | 128 bit | 32 ký tự | Bắt buộc (.md5) | Không dùng làm cơ chế bảo mật chống giả mạo; giữ để tương thích yêu cầu Central |
| **SHA-1** | 160 bit | 40 ký tự | Bắt buộc (.sha1) | Đã có tấn công va chạm; không dùng cho mục tiêu xác thực bảo mật |
| **SHA-256** | 256 bit | 64 ký tự | Hỗ trợ, không bắt buộc (.sha256) | Lựa chọn mạnh, phù hợp cho kiểm tra toàn vẹn hiện đại |
| **SHA-512** | 512 bit | 128 ký tự | Hỗ trợ, không bắt buộc (.sha512) | Lựa chọn mạnh; digest dài hơn SHA-256 |

Central công bố quy tắc hiện hành như sau:

- Mỗi tệp được deploy cần sidecar checksum có giá trị hex hợp lệ.
- **.md5** và **.sha1** là bắt buộc.
- **.sha256** và **.sha512** được hỗ trợ, nhưng không bắt buộc.
- Tệp **.asc** không cần checksum; tệp checksum không cần chữ ký **.asc**.

MD5 và SHA-1 vẫn xuất hiện trong yêu cầu tương thích của Central, nhưng không nên hiểu chúng là lựa chọn an toàn để chống đối thủ cố ý thay đổi artifact. IETF RFC 6151 khuyến cáo không dùng MD5 khi cần collision resistance; NIST cũng khuyến nghị chuyển khỏi SHA-1 sang SHA-2/SHA-3 cho các ứng dụng cần bảo mật. Vì vậy, nên tạo SHA-256 và/hoặc SHA-512 ngoài hai sidecar bắt buộc. Tham khảo [RFC 6151 về MD5](https://www.rfc-editor.org/rfc/rfc6151) và [chính sách hash của NIST](https://csrc.nist.gov/projects/hash-functions/nist-policy-on-hash-functions).

## 3. Quy tắc tệp đi kèm theo Central

Với một project có packaging khác pom, Central yêu cầu JAR chính cùng JAR chứa source và Javadoc. Với mỗi tệp dữ liệu được phát hành, tạo chữ ký detached .asc và checksum theo quy tắc nêu trên.

Ví dụ tọa độ minh họa:

```text
groupId:    com.example.tools
artifactId: invoice-client
version:    1.2.0
```

Các tệp payload chính:

- invoice-client-1.2.0.pom
- invoice-client-1.2.0.jar
- invoice-client-1.2.0-sources.jar
- invoice-client-1.2.0-javadoc.jar

Với mỗi payload trên, phải có:

- tên-tệp.asc — chữ ký OpenPGP detached.
- tên-tệp.md5 — checksum MD5.
- tên-tệp.sha1 — checksum SHA-1.

Có thể thêm:

- tên-tệp.sha256 — checksum SHA-256.
- tên-tệp.sha512 — checksum SHA-512.

Ví dụ tên đầy đủ cho JAR chính:

```text
invoice-client-1.2.0.jar
invoice-client-1.2.0.jar.asc
invoice-client-1.2.0.jar.md5
invoice-client-1.2.0.jar.sha1
invoice-client-1.2.0.jar.sha256
invoice-client-1.2.0.jar.sha512
```

Các ngoại lệ quan trọng:

| Tệp | Có cần .asc? | Có cần .md5 và .sha1? | Có cần .sha256/.sha512? |
| --- | --- | --- | --- |
| POM | Có | Có | Có thể thêm |
| JAR chính | Có | Có | Có thể thêm |
| Sources JAR | Có | Có | Có thể thêm |
| Javadoc JAR | Có | Có | Có thể thêm |
| Artifact bổ sung/classifier được deploy | Có | Có | Có thể thêm |
| Tệp .asc | Không ký tiếp | Không | Không |
| Tệp checksum .md5/.sha1 | Không | Không | Không |
| Tệp checksum .sha256/.sha512 | Không | Không | Không |

Nói cách khác, không tạo .asc cho tệp checksum và không tạo checksum cho tệp .asc. Không ký một tệp .asc khác như thể nó là payload ban đầu. Chữ ký detached của một payload đã bao phủ đúng byte của payload đó.

### Trường hợp packaging là pom

Các dự án chỉ phát hành POM, chẳng hạn BOM hoặc parent POM có packaging=pom, không thuộc yêu cầu cung cấp source JAR và Javadoc JAR dành cho project có packaging khác pom. Tuy nhiên, POM được phát hành vẫn cần chữ ký và checksum theo quy tắc Central. Nếu dự án có artifact bổ sung khác, áp dụng quy tắc tương ứng cho từng tệp đó.

### Artifact có classifier hoặc nhiều module

Nếu publication có thêm -sources, -javadoc, -tests, -all, native archive hoặc classifier khác, hãy kiểm tra từng tệp được đưa vào bundle. Đừng chỉ ký JAR chính rồi bỏ qua POM hoặc tệp đính kèm. Quy tắc áp dụng cho **tệp thực sự được deploy**, không chỉ một file có đuôi .jar.

## 4. Cấu trúc Maven Repository Layout trong bundle

Central Publisher Portal nhận archive bundle chứa component và các tệp metadata/checksum/signature. Archive phải giải nén theo cấu trúc Maven Repository Layout:

- groupId được chuyển dấu chấm thành dấu /.
- Sau đó là artifactId.
- Tiếp theo là version.
- Trong thư mục phiên bản là POM, artifact và sidecar tương ứng.

Ví dụ rút gọn:

```text
com/
└── example/
    └── tools/
        └── invoice-client/
            └── 1.2.0/
                ├── invoice-client-1.2.0.pom
                ├── invoice-client-1.2.0.pom.asc
                ├── invoice-client-1.2.0.pom.md5
                ├── invoice-client-1.2.0.pom.sha1
                ├── invoice-client-1.2.0.pom.sha256
                ├── invoice-client-1.2.0.jar
                ├── invoice-client-1.2.0.jar.asc
                ├── invoice-client-1.2.0.jar.md5
                ├── invoice-client-1.2.0.jar.sha1
                ├── invoice-client-1.2.0.jar.sha256
                ├── invoice-client-1.2.0-sources.jar
                ├── invoice-client-1.2.0-sources.jar.asc
                ├── invoice-client-1.2.0-sources.jar.md5
                ├── invoice-client-1.2.0-sources.jar.sha1
                ├── invoice-client-1.2.0-javadoc.jar
                ├── invoice-client-1.2.0-javadoc.jar.asc
                ├── invoice-client-1.2.0-javadoc.jar.md5
                └── invoice-client-1.2.0-javadoc.jar.sha1
```

Đây là ví dụ rút gọn: trong bundle thực tế có thể bổ sung SHA-256/SHA-512 cho từng payload, và các tệp metadata khác nếu publication sinh ra. Đừng đặt tất cả file vào một thư mục gốc tùy ý rồi kỳ vọng Portal tự suy ra GAV. Hãy kiểm tra archive sau khi giải nén để chắc chắn đúng đường dẫn.

## 5. Tạo và xác minh checksum

Checksum phải được tính trên **tệp cuối cùng sẽ phát hành**. Nếu JAR/POM bị thay đổi sau khi tính digest, sidecar cũ không còn khớp. Tương tự, chữ ký được tạo trước khi file bị sửa sẽ không còn hợp lệ.

### Linux/macOS và CI shell

Các lệnh sau ghi riêng phần digest hex vào sidecar:

```bash
FILE="invoice-client-1.2.0.jar"

md5sum "$FILE" | awk '{print $1}' > "$FILE.md5"
sha1sum "$FILE" | awk '{print $1}' > "$FILE.sha1"
sha256sum "$FILE" | awk '{print $1}' > "$FILE.sha256"
sha512sum "$FILE" | awk '{print $1}' > "$FILE.sha512"
```

Lặp lại cho POM, sources JAR, Javadoc JAR và mọi artifact khác được deploy. Đảm bảo nội dung sidecar là digest hex, không phải toàn bộ dòng kết quả có thêm tên tệp nếu công cụ/validator yêu cầu giá trị hex thuần.

Để kiểm tra SHA-256:

```bash
FILE="invoice-client-1.2.0.jar"
EXPECTED="$(tr -d '[:space:]' < "$FILE.sha256")"
ACTUAL="$(sha256sum "$FILE" | awk '{print $1}')"

if [ "$EXPECTED" = "$ACTUAL" ]; then
  echo "SHA-256 OK"
else
  echo "SHA-256 MISMATCH"
  exit 1
fi
```

Nếu có mismatch, không tiếp tục upload. Hãy tạo lại artifact và sidecar từ cùng một đầu ra release đã cố định, rồi xác định bước nào đã sửa file sau khi checksum được sinh.

### Windows PowerShell

Có thể dùng Get-FileHash và chỉ ghi chuỗi hex vào sidecar:

```powershell
$file = ".\invoice-client-1.2.0.jar"

foreach ($algorithm in @("MD5", "SHA1", "SHA256", "SHA512")) {
    $extension = $algorithm.ToLowerInvariant()
    $digest = (Get-FileHash -Algorithm $algorithm -LiteralPath $file).Hash.ToLowerInvariant()
    [System.IO.File]::WriteAllText("$file.$extension", $digest)
}
```

Để xác minh:

```powershell
$file = ".\invoice-client-1.2.0.jar"
$expected = (Get-Content -Raw -LiteralPath "$file.sha256").Trim().ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()

if ($expected -ne $actual) {
    throw "SHA-256 mismatch: $file"
}

"SHA-256 OK: $file"
```

Các ví dụ trên tạo cả bốn sidecar để minh họa. Nếu release policy chỉ cần SHA-256 mạnh hơn ngoài hai định dạng bắt buộc, có thể chỉ tạo .sha256 hoặc .sha512 theo chính sách nội bộ.

## 6. Tạo và xác minh chữ ký GPG/PGP

Chữ ký .asc là chữ ký detached ở dạng ASCII-armored. Nó được phân phối cạnh file gốc và có thể xác minh độc lập.

Ví dụ ký một JAR:

```bash
gpg --armor --detach-sign \
  --output invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

Hoặc cách viết ngắn theo tài liệu GnuPG/Sonatype:

```bash
gpg -ab invoice-client-1.2.0.jar
```

Lệnh sẽ tạo file .asc bên cạnh file gốc. Lặp lại cho POM, JAR chính, sources, Javadoc và mọi payload khác được deploy. Nếu dùng plugin Maven/Gradle để ký publication, kiểm tra danh sách file đầu ra thay vì giả định plugin đã ký đủ mọi artifact tùy chỉnh.

### Xác minh chữ ký

Người tiêu dùng cần có file gốc, file .asc và khóa công khai tương ứng:

```bash
gpg --verify \
  invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

Thông báo Good signature cho biết chữ ký khớp với file và khóa công khai đang được dùng. Nó **không tự chứng minh** người đứng tên UID là publisher thật. Hãy kiểm tra fingerprint đầy đủ của public key với nguồn tin cậy độc lập, ví dụ tài liệu phát hành chính thức của dự án.

### Phân phối public key

Publisher có thể đưa public key lên keyserver được Sonatype hỗ trợ để consumer tìm thấy khóa. Tài liệu GPG của Central liệt kê các keyserver như:

- keyserver.ubuntu.com
- keys.openpgp.org
- pgp.mit.edu

Ví dụ:

```bash
gpg --keyserver keyserver.ubuntu.com --send-keys FULL_KEY_ID
```

Người tiêu dùng có thể lấy public key:

```bash
gpg --keyserver keyserver.ubuntu.com --recv-keys FULL_KEY_ID
gpg --fingerprint FULL_KEY_ID
```

Keyserver chỉ giúp phân phối public key. Trước khi tin khóa, so sánh fingerprint với giá trị được công bố qua kênh khác mà người dùng đã tin cậy. Không chia sẻ private key hoặc passphrase; chỉ public key được phân phối.

## 7. Cấu hình ký và checksum với Maven

### GPG Plugin

Apache Maven GPG Plugin có goal gpg:sign để ký project artifact, POM và các artifact đính kèm. Một cấu hình phổ biến gắn goal này vào phase verify:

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
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Chạy mvn verify sẽ build và thực thi bước ký trong lifecycle. Khi release, kiểm tra các file .asc được tạo cho đúng POM và artifacts đã attach. Quản lý passphrase bằng gpg-agent hoặc cơ chế bí mật dành cho CI; không đặt private key/passphrase dạng rõ trong POM, source control hoặc command history.

### Central Publishing Maven Plugin

central-publishing-maven-plugin tạo bundle và upload lên Central Portal. Theo tài liệu hiện hành, plugin tự tạo checksum cho các file thuộc bundle nhưng **không tự tạo tất cả điều kiện cần cho bundle hợp lệ**: publisher vẫn phải cấu hình sources/Javadoc, chữ ký GPG và metadata POM cần thiết.

Tùy chọn checksums có các giá trị:

| Giá trị | Kết quả |
| --- | --- |
| all | Tạo MD5, SHA-1, SHA-256 và SHA-512 |
| required | Chỉ tạo MD5 và SHA-1 |
| none | Không tạo checksum; validation có thể thất bại nếu không có công cụ khác tạo sidecar |

Mặc định hiện hành là all. Nếu dùng cấu hình mặc định, hãy kiểm tra bundle có cả các sidecar mong muốn. Nếu đặt none, phải có bước khác tạo đủ .md5 và .sha1 trước khi upload.

## 8. Cấu hình với Gradle

Gradle có maven-publish để tạo publication và signing để ký artifact cùng metadata. Với Java library, có thể yêu cầu tạo sources và Javadoc JAR:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    signing
}

group = "com.example.tools"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Lệnh sign(publishing.publications["mavenJava"]) tạo task ký publication và gắn chữ ký vào các artifact/metadata của publication. Khi chạy publish, task ký được nối vào luồng xuất bản. Cấu hình thông tin khóa và passphrase theo tài liệu Gradle Signing Plugin; không commit secret vào build script.

Gradle có thể tạo checksum trong quá trình publish tới Maven repository. Các phiên bản Gradle hiện hành không còn tạo checksum sidecar cho chính các file chữ ký .asc, vì chữ ký đã là một dạng integrity artifact. Nếu dùng phiên bản hoặc plugin cũ tạo checksum cho .asc, các file đó không cần thiết cho yêu cầu Central; hãy rà soát cấu hình để tránh file thừa.

publishToMavenLocal hữu ích để kiểm tra publication nhưng không chứng minh bundle Central đã đủ checksum/chữ ký. Local repository có thể không chứa sidecar checksum giống bundle Portal. Hãy kiểm tra đầu ra của publication hoặc tạo một repository staging/file repository nếu cần xác minh chính xác các sidecar.

## 9. Kiểm tra bundle theo từng tệp

Giả sử release có bốn payload: POM, JAR, sources JAR và Javadoc JAR. Ma trận dưới đây cho thấy tập file sidecar tối thiểu và phần khuyến nghị:

| Payload | .asc | .md5 | .sha1 | .sha256 | .sha512 |
| --- | --- | --- | --- | --- | --- |
| invoice-client-1.2.0.pom | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Khuyến nghị |
| invoice-client-1.2.0.jar | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Khuyến nghị |
| invoice-client-1.2.0-sources.jar | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Khuyến nghị |
| invoice-client-1.2.0-javadoc.jar | Bắt buộc | Bắt buộc | Bắt buộc | Khuyến nghị | Khuyến nghị |

Quy trình release nên kiểm tra theo thứ tự:

1. Build artifact cuối cùng và POM đã hoàn thiện.
2. Tạo sources/Javadoc JAR và các classifier hợp lệ.
3. Ký từng payload bằng GPG/PGP để tạo .asc.
4. Tạo .md5 và .sha1 cho từng payload; thêm .sha256/.sha512 theo chính sách.
5. Xác minh lại digest và chữ ký từ file đã tạo.
6. Sắp xếp file vào đúng Maven Repository Layout.
7. Kiểm tra bundle giải nén được và không thiếu sidecar.
8. Upload bundle lên Central Portal, xử lý validation và theo dõi deployment đến trạng thái hoàn tất.

Có thể tạo checksum trước hoặc sau chữ ký, miễn là cả hai đều được tạo từ đúng payload cuối cùng và không có bước nào sửa payload sau đó. Khi file thay đổi, phải tạo lại cả checksum và chữ ký.

## 10. Kiểm tra sau khi tải từ repository

Một pipeline tốt không dừng ở việc bundle được tạo. Sau khi release khả dụng trên Central, hãy kiểm tra tệp thực tế từ repository download:

```bash
BASE="https://repo.maven.apache.org/maven2/com/example/tools/invoice-client/1.2.0"

curl --fail --location --output invoice-client-1.2.0.jar \
  "$BASE/invoice-client-1.2.0.jar"

curl --fail --location --output invoice-client-1.2.0.jar.sha256 \
  "$BASE/invoice-client-1.2.0.jar.sha256"

curl --fail --location --output invoice-client-1.2.0.jar.asc \
  "$BASE/invoice-client-1.2.0.jar.asc"
```

Sau đó:

```bash
EXPECTED="$(tr -d '[:space:]' < invoice-client-1.2.0.jar.sha256)"
ACTUAL="$(sha256sum invoice-client-1.2.0.jar | awk '{print $1}')"
test "$EXPECTED" = "$ACTUAL"

gpg --verify \
  invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

Nếu Central release chỉ có .md5 và .sha1 do publisher không bật SHA-256, consumer có thể kiểm tra một trong hai theo quy tắc tương tự. Tuy nhiên, trong kiểm thử nội bộ nên giữ SHA-256 hoặc SHA-512 để so sánh mạnh hơn.

Nếu download sidecar trả 404, hãy kiểm tra tệp có được đưa vào bundle và publish hay không. Không kết luận artifact bị hỏng chỉ từ một sidecar thiếu; xem yêu cầu Central và deployment validation để xác định chính xác thành phần nào thiếu.

## 11. Sigstore và chữ ký bổ sung

Sonatype đã tích hợp khả năng kiểm tra chữ ký Sigstore trong Central Publisher Portal. Theo tài liệu hiện hành, việc **không cung cấp Sigstore signature không làm deployment thất bại**, còn chữ ký Sigstore không xác minh được có thể tạo cảnh báo trên trang deployment. Sonatype có thể thay đổi chính sách khi hệ sinh thái trưởng thành hơn.

Sigstore là lớp chữ ký/provenance bổ sung, không thay thế yêu cầu GPG/PGP .asc đang được mô tả trong publishing requirements của Central. Nếu dự án muốn dùng Sigstore, hãy làm theo plugin và hướng dẫn chính thức cho Maven/Gradle, sau đó kiểm tra trạng thái xác minh trên Portal. Không tự giả định một file Sigstore đã thay thế .asc.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Central báo thiếu checksum | Thiếu .md5 hoặc .sha1 cho một payload | Tạo sidecar cho POM, JAR, sources, Javadoc và mọi file deploy |
| Checksum không hợp lệ | Sidecar có tên file thừa, ký tự không phải hex, digest sai độ dài hoặc được tính từ file khác | Ghi đúng digest hex; tính lại từ payload cuối cùng |
| SHA-256 không khớp sau upload | File bị sửa sau khi tạo checksum hoặc bundle chứa phiên bản khác | Tạo lại sidecar từ đúng file trong bundle và kiểm tra trước upload |
| Thiếu chữ ký .asc | Plugin GPG không chạy, publication thiếu attached artifact hoặc file tùy chỉnh chưa được ký | Kiểm tra task sign, phase verify và danh sách payload |
| gpg --verify báo BAD signature | File đã đổi sau khi ký, dùng nhầm .asc hoặc file gốc khác | Ký lại đúng file cuối cùng; không dùng chữ ký cũ |
| Good signature nhưng không chắc publisher là ai | Chưa xác minh fingerprint của public key | So sánh fingerprint với nguồn độc lập đáng tin cậy |
| Keyserver không tìm thấy public key | Key chưa được publish, keyserver đồng bộ chậm hoặc dùng sai key ID | Kiểm tra fingerprint, phân phối public key trên keyserver được hỗ trợ và cung cấp kênh tải thay thế |
| GPG báo key expired/revoked | Khóa ký hết hạn hoặc bị thu hồi | Kiểm tra trạng thái khóa và kế hoạch thay/renew key; phát hành với chữ ký hợp lệ theo chính sách |
| Plugin tạo checksum cho .asc | Cấu hình/phiên bản plugin sinh file phụ không cần thiết | Rà soát cấu hình; .asc không cần checksum theo yêu cầu Central |
| Maven Central plugin tạo checksum nhưng thiếu .asc | Plugin Portal tạo checksum nhưng không thay thế bước ký GPG | Cấu hình Maven GPG Plugin hoặc công cụ ký tương ứng |
| Sources/Javadoc JAR thiếu | Chưa cấu hình tạo archive hoặc quên attach vào publication | Maven Source/Javadoc plugin hoặc Gradle withSourcesJar()/withJavadocJar() |
| Bundle giải nén nhưng Portal không nhận | Sai Maven repository layout hoặc thiếu thư mục GAV/version | Kiểm tra đường dẫn groupId/artifactId/version trong archive |

## 13. Bài tập thực hành có đáp án

**Tình huống A.** Một release có POM, JAR, sources và Javadoc. Team tạo đủ .md5, .sha1 và .asc cho từng file. Họ có cần tạo .md5 cho từng file .asc và ký từng file .sha1 không?

**Đáp án:** Không. Central nêu rõ .asc không cần checksum và checksum sidecar không cần chữ ký .asc. Chỉ ký payload thực tế; không tạo chữ ký cho checksum sidecar và không tạo checksum cho signature sidecar.

**Tình huống B.** Pipeline chỉ tạo .sha256 và .sha512, vì team cho rằng chúng mạnh hơn MD5/SHA-1. Bundle có đủ điều kiện checksum theo yêu cầu Central chưa?

**Đáp án:** Chưa. Central hiện vẫn yêu cầu .md5 và .sha1. Có thể tạo thêm SHA-256/SHA-512 để nâng mức kiểm tra, nhưng không bỏ hai sidecar bắt buộc khi chuẩn bị bundle.

**Tình huống C.** sha256sum cho thấy JAR tải về khớp .sha256. Có thể kết luận chắc chắn JAR do publisher chính thức phát hành không?

**Đáp án:** Không. Digest chỉ chứng minh byte hiện tại khớp với digest được so sánh. Nếu cả JAR và sidecar cùng bị thay, checksum vẫn có thể khớp. Cần xác minh chữ ký .asc bằng public key đã xác thực fingerprint của publisher.

**Tình huống D.** Maven build thành công và Central Publishing Maven Plugin đã tạo đủ checksum, nhưng bundle thiếu invoice-client-1.2.0-sources.jar.asc. Nguyên nhân có thể là gì?

**Đáp án:** Plugin Central tạo checksum nhưng không tự tạo tất cả prerequisites, đặc biệt là sources/Javadoc và GPG signatures. Cần cấu hình source plugin và Maven GPG Plugin để tạo/đính kèm JAR nguồn và chữ ký tương ứng.

**Tình huống E.** Một developer ký JAR rồi chạy bước làm sạch/obfuscate sửa bytecode trước khi upload. Chữ ký cũ còn hợp lệ không?

**Đáp án:** Không. Chữ ký được tạo trên byte của JAR tại thời điểm ký. Bất kỳ thay đổi nào sau đó đều làm xác minh chữ ký thất bại; phải ký lại và tạo lại checksum từ JAR cuối cùng.

**Tình huống F.** Portal cảnh báo không xác minh được Sigstore signature nhưng deployment có đủ .asc hợp lệ. Có thể xem GPG đã được thay thế bằng Sigstore chưa?

**Đáp án:** Chưa. Theo tài liệu hiện hành, Sigstore là hỗ trợ bổ sung và không bắt buộc để deployment thành công; GPG/PGP vẫn là yêu cầu ký của Central. Hãy xử lý cảnh báo Sigstore theo hướng dẫn riêng, đồng thời giữ chữ ký .asc.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): quy tắc checksum, chữ ký GPG/PGP, sources/Javadoc và metadata POM.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo khóa, ký tệp, xác minh chữ ký và phân phối public key.
- [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): cấu trúc Maven Repository Layout của bundle.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cấu hình Central Publishing Maven Plugin và tùy chọn checksum.
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): tránh file checksum dư thừa cho chữ ký và rà soát artifact.
- [Gradle — Signing Publications](https://docs.gradle.org/current/userguide/publishing_signing.html): ký POM và artifacts trong publication.
- [Apache Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): ký artifact, POM và các file đính kèm.
- [IETF RFC 6151](https://www.rfc-editor.org/rfc/rfc6151): giới hạn bảo mật của MD5.
- [NIST — Hash Functions](https://csrc.nist.gov/projects/hash-functions): khuyến nghị chuyển từ SHA-1 sang SHA-2/SHA-3 cho ứng dụng cần bảo mật.
- [Sonatype — Sigstore Signature Validation](https://central.sonatype.org/news/20250128_sigstore_signature_validation_via_portal/): tình trạng hỗ trợ xác minh Sigstore tại Portal.

Một bundle đạt yêu cầu cần có đúng payload, đúng sidecar checksum, đúng chữ ký và đúng Maven Repository Layout. Dùng MD5/SHA-1 để đáp ứng tương thích Central, thêm SHA-256/SHA-512 để tăng chất lượng kiểm tra digest, và xác minh .asc bằng public key có fingerprint đáng tin cậy. Chỉ upload sau khi kiểm tra các tệp được tạo từ cùng một bộ artifact cuối cùng.

