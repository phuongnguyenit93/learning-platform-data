# Xác minh checksum và chữ ký của tệp thực tế tải về

## 1. Vì sao phải xác minh file sau khi tải?

Khi dùng một thư viện JVM từ Maven Central, người tiêu thụ thường khai báo tọa độ GAV trong Maven hoặc Gradle. Công cụ sẽ tải POM, JAR và các dependency liên quan. Tuy nhiên, việc tải file thành công chỉ cho biết client đã nhận được dữ liệu từ repository; nó chưa tự chứng minh rằng từng byte của file khớp với bản phát hành mà nhà duy trì đã ký.

Để kiểm tra file thực tế đã tải, cần hai cơ chế:

- **Checksum**: tính giá trị băm của file trên máy người dùng rồi so sánh với checksum đi kèm. Cách này phát hiện file bị hỏng hoặc thay đổi so với giá trị băm được công bố.
- **Chữ ký OpenPGP/PGP**: dùng public key để xác minh chữ ký detached có phần mở rộng .asc của file. Khi chữ ký hợp lệ và fingerprint của key được xác minh độc lập, người tiêu thụ có bằng chứng mạnh hơn về nguồn gốc và tính toàn vẹn của file.

Hai cơ chế bổ sung cho nhau. Checksum không xác định ai tạo artifact; chữ ký chỉ xác nhận đúng khóa đã ký đúng nội dung, nên người dùng còn phải xác minh khóa đó thuộc maintainer hoặc tổ chức phát hành.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, quy trình này là bước kiểm chứng sau publish: tải đúng GAV từ Maven Central, kiểm tra POM/JAR và các file đi kèm, xác minh checksum/chữ ký, rồi mới đưa artifact vào môi trường sử dụng theo chính sách của tổ chức.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt checksum với chữ ký số và giải thích giới hạn của từng cơ chế.
2. Tải artifact cùng file checksum và chữ ký tương ứng từ Maven Central.
3. Tính hash trên đúng file đã tải và so sánh với checksum công bố.
4. Nhập public key, kiểm tra fingerprint và xác minh detached signature bằng GPG.
5. Phân biệt chữ ký hợp lệ về mặt mật mã với danh tính signer đã được tin cậy.
6. Xử lý các tình huống checksum sai, chữ ký sai, thiếu public key, key hết hạn hoặc bị thu hồi.

## 2. Những file cần có để xác minh

Ví dụ thư viện có tọa độ:

~~~text
groupId:    com.example
artifactId: telemetry-core
version:    1.5.0
~~~

Maven Repository Layout ánh xạ GAV thành đường dẫn:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Với một release library JAR, các file thường gặp:

~~~text
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.pom.asc
telemetry-core-1.5.0.pom.md5
telemetry-core-1.5.0.pom.sha1
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
telemetry-core-1.5.0.jar.md5
telemetry-core-1.5.0.jar.sha1
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-sources.jar.asc
telemetry-core-1.5.0-sources.jar.md5
telemetry-core-1.5.0-sources.jar.sha1
telemetry-core-1.5.0-javadoc.jar
telemetry-core-1.5.0-javadoc.jar.asc
telemetry-core-1.5.0-javadoc.jar.md5
telemetry-core-1.5.0-javadoc.jar.sha1
~~~

Đây là ví dụ về nhóm file của một component. Theo yêu cầu xuất bản hiện hành của Sonatype:

- Mỗi artifact file được deploy (ví dụ POM, JAR, sources JAR và Javadoc JAR) cần checksum .md5 và .sha1 hợp lệ.
- .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc.
- Mỗi file được deploy cần chữ ký GPG/PGP .asc tương ứng.
- File .asc không cần checksum; file checksum không cần chữ ký .asc.

Vì vậy, khi xác minh một JAR, cần tải đúng JAR, checksum của JAR và chữ ký của JAR. Không dùng checksum hoặc chữ ký của POM để kiểm tra nội dung JAR. Nếu cần xác minh toàn bộ release, lặp lại quy trình cho POM, JAR chính, sources JAR, Javadoc JAR và các artifact khác được phát hành.

## 3. Checksum xác nhận điều gì?

Checksum là giá trị băm được tính từ byte của một file. Với cùng thuật toán và cùng nội dung, kết quả phải giống nhau. Chỉ cần file thay đổi một byte, kết quả băm gần như chắc chắn sẽ khác.

Ví dụ, file telemetry-core-1.5.0.jar.sha1 chứa giá trị SHA-1 của telemetry-core-1.5.0.jar. Nếu release có file telemetry-core-1.5.0.jar.sha256, file đó chứa giá trị SHA-256 của JAR.

Khi tải file, người dùng tự tính hash từ **chính file đã lưu trên máy** rồi so sánh với giá trị trong sidecar checksum.

### Checksum không chứng minh nguồn gốc

Giả sử một máy chủ hoặc mirror bị xâm nhập và kẻ tấn công thay cả JAR lẫn file .sha1. Hai file có thể vẫn khớp checksum với nhau. Vì thế:

- Checksum hữu ích để phát hiện lỗi truyền tải, file hỏng hoặc khác biệt so với sidecar.
- Checksum tải cùng repository không tự xác nhận tác giả hoặc maintainer.
- Chữ ký PGP được xác minh bằng public key có fingerprint tin cậy mới giúp liên kết nội dung với khóa ký đã xác định.

MD5 và SHA-1 hiện không phù hợp làm cơ chế chống giả mạo trước đối thủ có chủ đích do các điểm yếu về collision. Sonatype vẫn yêu cầu sidecar .md5 và .sha1 cho file publish; nếu release có .sha256 hoặc .sha512, nên kiểm tra thêm thuật toán mạnh hơn. Dùng chữ ký PGP để xác minh nguồn gốc, không coi checksum yếu là bằng chứng xác thực signer.

## 4. Tải đúng artifact và các file xác minh

Trước tiên, kiểm tra tọa độ GAV và tên file. Với ví dụ trên, URL repository Maven Central là:

~~~text
https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0/
~~~

### Tải JAR, checksum và chữ ký bằng curl

Trên Linux/macOS hoặc môi trường có curl:

~~~bash
BASE="https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0"
FILE="telemetry-core-1.5.0.jar"

curl --fail --location --remote-name "$BASE/$FILE"
curl --fail --location --remote-name "$BASE/$FILE.sha1"
curl --fail --location --remote-name "$BASE/$FILE.md5"
curl --fail --location --remote-name "$BASE/$FILE.asc"
~~~

Nếu repository cung cấp SHA-256, tải thêm:

~~~bash
curl --fail --location --remote-name "$BASE/$FILE.sha256"
~~~

Các tùy chọn --fail và --location giúp lệnh báo lỗi HTTP và theo redirect. Kiểm tra mã thoát của từng lệnh; không tiếp tục xác minh nếu file tải về thực ra là trang lỗi HTML hoặc file rỗng.

### Tải POM và các artifact bổ trợ

Nếu cần xác minh metadata và các classifier, tải từng file cùng sidecar tương ứng:

~~~bash
for FILE in \
  telemetry-core-1.5.0.pom \
  telemetry-core-1.5.0-sources.jar \
  telemetry-core-1.5.0-javadoc.jar
do
  curl --fail --location --remote-name "$BASE/$FILE"
  curl --fail --location --remote-name "$BASE/$FILE.sha1"
  curl --fail --location --remote-name "$BASE/$FILE.asc"
done
~~~

Đoạn lệnh giả định các file nêu trên tồn tại ở cùng thư mục version. Nếu một classifier không được phát hành, không tự tạo file giả để thay thế; kiểm tra nội dung publication và yêu cầu áp dụng cho component đó.

**Điểm quan trọng:** xác minh file vừa tải xuống từ repository. Không lấy file trong thư mục target/ hoặc build/ của máy producer làm dữ liệu thay thế cho file đã tải; hai file có thể khác nhau nếu build, ký, upload hoặc phân phối gặp sự cố.

## 5. So sánh checksum trên Linux và macOS

File checksum Maven Central thường chứa giá trị băm dạng hex. Để không phụ thuộc vào việc sidecar có thêm tên file ở cuối hay không, lấy token đầu tiên rồi so sánh.

### Kiểm tra SHA-1

~~~bash
FILE="telemetry-core-1.5.0.jar"
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-1 checksum mismatch"
  exit 1
fi

echo "SHA-1 checksum matches"
~~~

Trên macOS, nếu không có sha1sum, thay dòng gán ACTUAL ở trên bằng lệnh sau rồi chạy phần so sánh:

~~~bash
ACTUAL="$(shasum -a 1 "$FILE" | awk '{print tolower($1)}')"
~~~

### Kiểm tra SHA-256 nếu sidecar tồn tại

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha256")"
ACTUAL="$(sha256sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-256 checksum mismatch"
  exit 1
fi

echo "SHA-256 checksum matches"
~~~

Nếu hệ thống không có sha256sum, macOS có thể dùng shasum -a 256. Không dùng SHA-256 khi sidecar không được công bố; khi đó có thể kiểm tra SHA-1 theo yêu cầu hiện hành rồi tiếp tục xác minh chữ ký PGP.

### Kiểm tra MD5

Sonatype yêu cầu .md5 bên cạnh .sha1. Có thể đối chiếu thêm:

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.md5")"
ACTUAL="$(md5sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "MD5 checksum mismatch"
  exit 1
fi
~~~

Trên macOS, lệnh tương ứng thường là md5 -q "$FILE". MD5 chủ yếu phục vụ tương thích và phát hiện sai lệch ngoài ý muốn; không dùng nó làm bằng chứng chống giả mạo.

## 6. So sánh checksum trên Windows PowerShell

PowerShell có Get-FileHash, hỗ trợ MD5, SHA1, SHA256 và SHA512.

~~~powershell
$file = "telemetry-core-1.5.0.jar"

$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha1").Trim() -split "\s+"
)[0].ToLowerInvariant()

$actual = (
    Get-FileHash -Algorithm SHA1 -LiteralPath $file
).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-1 checksum mismatch"
}

Write-Output "SHA-1 checksum matches"
~~~

Nếu có sidecar SHA-256, thay tên file và thuật toán:

~~~powershell
$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha256").Trim() -split "\s+"
)[0].ToLowerInvariant()

$actual = (
    Get-FileHash -Algorithm SHA256 -LiteralPath $file
).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-256 checksum mismatch"
}
~~~

Đoạn mã lấy phần tử đầu tiên của sidecar để hỗ trợ cả nội dung chỉ có hash và nội dung có thêm tên file. Nếu file sidecar rỗng, bị cắt hoặc không phải chuỗi hex đúng độ dài, phải coi phép kiểm tra là thất bại và kiểm tra lại file tải xuống.

## 7. Chữ ký PGP detached .asc hoạt động như thế nào?

Chữ ký .asc là chữ ký detached (tách rời). Nó không chứa nội dung JAR; nó chứa chữ ký được tạo từ nội dung file và khóa riêng của signer.

Ví dụ:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
~~~

Để xác minh:

1. Lấy public key tương ứng với khóa đã ký.
2. Xác minh fingerprint public key qua một nguồn tin cậy độc lập.
3. Dùng GPG xác minh chữ ký .asc trên đúng file JAR.
4. Đọc kết quả và xác nhận signer fingerprint khớp fingerprint đã tin cậy.

Chỉ tải public key từ keyserver rồi thấy chữ ký hợp lệ là chưa đủ. Keyserver phân phối khóa; nó không tự chứng minh khóa thuộc đúng tổ chức hoặc maintainer.

### Vì sao cần public key?

Signer dùng private key để tạo chữ ký. Người tiêu thụ dùng public key tương ứng để kiểm tra chữ ký. Nếu nội dung file thay đổi sau khi ký, phép xác minh phải thất bại.

Private key và passphrase không được tải về cùng artifact, không cần cho người tiêu thụ xác minh và không được yêu cầu từ maintainer.

## 8. Lấy public key và xác minh fingerprint

Sonatype hướng dẫn người phát hành phân phối public key lên keyserver để người dùng có thể xác minh chữ ký. Các keyserver được tài liệu Sonatype liệt kê gồm:

- keyserver.ubuntu.com
- keys.openpgp.org
- pgp.mit.edu

Ví dụ tải public key theo key ID:

~~~bash
gpg --keyserver hkps://keys.openpgp.org --recv-keys <KEY_ID>
~~~

Hoặc nếu dự án cung cấp public key file qua kênh chính thức:

~~~bash
gpg --import project-release-public-key.asc
~~~

Sau khi import, xem fingerprint:

~~~bash
gpg --fingerprint <KEY_ID>
~~~

Đối chiếu toàn bộ fingerprint với thông tin được công bố qua một kênh độc lập đáng tin cậy, ví dụ:

- Trang bảo mật hoặc trang phát hành chính thức của dự án.
- Tài liệu onboarding/release engineering được tổ chức quản lý.
- Thông báo release có chữ ký hoặc một kênh xác minh khác đã được thiết lập trước.
- Fingerprint đã được lưu trong trust store nội bộ từ một quy trình xác minh trước đó.

Không chỉ đối chiếu 8 ký tự cuối của key ID. Key ID ngắn có thể gây nhầm lẫn; fingerprint đầy đủ là định danh cần so sánh.

### Nguồn độc lập có ý nghĩa gì?

Nếu tải artifact, .asc và public key từ cùng một máy chủ không đáng tin, cả ba có thể bị thay thế cùng lúc. Fingerprint lấy từ kênh độc lập giúp xác nhận public key tải về chính là khóa mà dự án đã công bố trước đó.

Keyserver không phải cơ quan chứng thực danh tính. Việc tìm thấy một UID có tên/email giống maintainer không đủ để kết luận khóa thuộc người đó; cần so fingerprint với nguồn tin cậy.

## 9. Xác minh chữ ký detached bằng GPG

Khi public key đã có trong keyring và fingerprint đã được xác minh, chạy:

~~~bash
gpg --verify telemetry-core-1.5.0.jar.asc telemetry-core-1.5.0.jar
~~~

Thứ tự tham số rất quan trọng:

1. File chữ ký detached .asc.
2. File dữ liệu thực tế đã tải xuống.

Nên chỉ rõ cả hai file. Không dựa vào cách GPG tự đoán tên file dữ liệu khi chỉ truyền .asc; tài liệu GnuPG khuyến nghị chỉ rõ signed data khi xác minh detached signature.

Kết quả thành công thường có thông báo tương tự:

~~~text
gpg: Signature made ...
gpg:                using RSA key ...
gpg: Good signature from "Telemetry Release Team <release@example.com>"
~~~

Đây là ví dụ minh họa. Thuật toán, UID và cách hiển thị phụ thuộc key thực tế.

### Kiểm tra signer trong môi trường CI

Có thể yêu cầu GPG xuất status record:

~~~bash
gpg --status-fd 1 --verify \
  telemetry-core-1.5.0.jar.asc \
  telemetry-core-1.5.0.jar
~~~

CI cần kiểm tra:

- Exit code của GPG bằng 0.
- Có status VALIDSIG.
- Fingerprint signer trong status khớp với fingerprint đã cấu hình tin cậy.
- Không có trạng thái chữ ký lỗi, key bị thu hồi hoặc điều kiện policy bị vi phạm.

Chỉ kiểm tra chuỗi Good signature trong log là chưa đủ cho một pipeline bảo mật. Phải xác minh fingerprint cụ thể; không chấp nhận bất kỳ khóa nào chỉ vì nó tạo ra chữ ký hợp lệ.

## 10. Hiểu đúng thông báo GPG

| Thông báo/kết quả | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Good signature | Chữ ký mật mã khớp với file và public key đang dùng | Tiếp tục kiểm tra fingerprint và trạng thái key |
| BAD signature | File không khớp chữ ký hoặc chữ ký không hợp lệ | Dừng sử dụng; tải lại file và signature từ nguồn chính thức, kiểm tra fingerprint |
| No public key | Keyring chưa có public key cần thiết | Lấy public key từ nguồn phù hợp, xác minh fingerprint rồi thử lại |
| Good signature nhưng [unknown] trust | Chữ ký hợp lệ, nhưng GPG chưa có đủ thông tin trust để xác nhận danh tính UID | Đối chiếu fingerprint độc lập; không nhầm unknown trust với BAD signature |
| Key expired | Khóa đã hết hạn theo metadata hiện tại | Kiểm tra thời điểm ký, trạng thái key và thông báo gia hạn/chuyển khóa của dự án |
| Key revoked | Khóa đã bị thu hồi | Dừng và kiểm tra thông báo thu hồi/chuyển khóa chính thức; không tự bỏ qua |
| Không tìm thấy file .asc | Thiếu chữ ký hoặc tải sai đường dẫn | Kiểm tra artifact/version và yêu cầu publication; không tuyên bố đã xác minh PGP |

Một chữ ký có thể hợp lệ về mặt toán học nhưng UID hiển thị [unknown]. Điều này có nghĩa GPG chưa xác nhận mức độ tin cậy của danh tính; người dùng vẫn cần xác minh fingerprint qua kênh độc lập.

Nếu khóa hết hạn hoặc bị thu hồi, không tự động chấp nhận chỉ vì file .asc vẫn tồn tại. Kiểm tra thời điểm ký, lý do thu hồi, khóa thay thế và hướng dẫn chính thức của maintainer.

## 11. Xác minh toàn bộ file của một release

Đừng chỉ kiểm tra JAR chính nếu release còn có POM, sources và Javadoc. POM ảnh hưởng dependency graph; một POM bị thay đổi có thể khiến consumer tải sai dependency dù JAR chính nguyên vẹn.

| File tải về | Checksum cần đối chiếu | Chữ ký cần xác minh |
| --- | --- | --- |
| telemetry-core-1.5.0.pom | .pom.md5, .pom.sha1 | .pom.asc |
| telemetry-core-1.5.0.jar | .jar.md5, .jar.sha1 | .jar.asc |
| telemetry-core-1.5.0-sources.jar | .sources.jar.md5, .sources.jar.sha1 | .sources.jar.asc |
| telemetry-core-1.5.0-javadoc.jar | .javadoc.jar.md5, .javadoc.jar.sha1 | .javadoc.jar.asc |

Nếu có .sha256/.sha512, xác minh thêm. File .asc và file checksum không cần chữ ký/checksum lồng theo yêu cầu Sonatype; không cố tìm .asc.asc hoặc .sha1.asc nếu chúng không được phát hành.

### Kiểm tra GAV trước khi xác minh

- GroupId trong POM phải khớp đường dẫn repository.
- ArtifactId và version phải khớp tên file.
- Classifier sources/javadoc phải đúng file được tải.
- Không lấy sidecar của version gần giống hoặc artifact khác.
- Kiểm tra URL/redirect để chắc rằng file tải xuống thuộc đúng repository và tọa độ mong muốn.

Nếu GAV hoặc tên file không khớp, dừng trước khi đưa artifact vào dependency cache hoặc hệ thống phát hành nội bộ.

## 12. Checksum và chữ ký có thể phát hiện những lỗi nào?

| Tình huống | Checksum | PGP signature |
| --- | --- | --- |
| File bị hỏng khi tải | Thường phát hiện | Phát hiện |
| File khác với sidecar checksum | Phát hiện | Phát hiện nếu chữ ký vẫn là chữ ký của file gốc |
| JAR và checksum bị thay đồng thời | Có thể không phát hiện | Phát hiện nếu không có private key hợp lệ |
| Artifact được ký bởi khóa khác | Không xác định signer | Phát hiện signer key khác fingerprint mong đợi |
| Chữ ký hợp lệ nhưng key chưa được xác minh danh tính | Không xử lý được | Chữ ký hợp lệ; danh tính vẫn chưa được xác nhận |
| POM sai dependency nhưng có chữ ký hợp lệ | Không phát hiện lỗi logic | Không phát hiện lỗi logic; chữ ký chỉ xác nhận nội dung do khóa ký tạo ra |

Checksum và chữ ký không thay thế review mã nguồn, kiểm thử hoặc đánh giá dependency. Một artifact có thể được ký hợp lệ nhưng vẫn chứa bug hoặc dependency không mong muốn. Việc xác minh chứng minh tính toàn vẹn/nguồn gốc theo khóa đã tin cậy, không chứng minh chất lượng chức năng.

## 13. Xử lý khi checksum hoặc chữ ký không khớp

Nếu checksum sai:

1. Dừng sử dụng file vừa tải.
2. Kiểm tra sidecar có đúng GAV và classifier không.
3. Xóa file tải dở hoặc file bị lỗi, tải lại qua HTTPS từ Maven Central.
4. Tính lại hash trên file mới.
5. Nếu vẫn sai, thử một nguồn mirror tin cậy khác để chẩn đoán và đối chiếu, nhưng vẫn cần xác minh PGP.
6. Ghi nhận URL, thời điểm, hash thực tế và hash công bố để điều tra.

Nếu chữ ký sai:

1. Không bỏ qua cảnh báo và không ép GPG trả thành công.
2. Xác nhận đã dùng đúng file .asc và đúng file dữ liệu.
3. Tải lại cả artifact và signature.
4. Kiểm tra fingerprint key và thông báo chuyển/thu hồi khóa từ maintainer.
5. Nếu lỗi tái diễn, không đưa artifact vào production; liên hệ maintainer hoặc nhà cung cấp qua kênh chính thức.

Nếu chỉ thiếu public key:

1. Lấy key từ keyserver hoặc file public key chính thức.
2. Đối chiếu fingerprint đầy đủ qua nguồn độc lập.
3. Import key vào keyring phù hợp.
4. Chạy lại xác minh detached signature.

Không gửi private key hoặc passphrase cho maintainer, Sonatype hay người hỗ trợ. Người tiêu thụ chỉ cần public key.

## 14. Tự động hóa xác minh trong CI hoặc quy trình tiêu thụ

Một job kiểm chứng có thể thực hiện theo trình tự:

~~~mermaid
flowchart TD
    A["Nhận GAV và URL repository"] --> B["Tải artifact + .md5/.sha1 + .asc"]
    B --> C["Đối chiếu tên file và GAV"]
    C --> D["Tính hash trên file đã tải"]
    D --> E{"Checksum khớp?"}
    E -->|Không| F["Dừng, tải lại và điều tra"]
    E -->|Có| G["Lấy public key và xác minh fingerprint"]
    G --> H{"Fingerprint tin cậy?"}
    H -->|Không| I["Dừng, xác minh signer"]
    H -->|Có| J["GPG verify detached signature"]
    J --> K{"Chữ ký hợp lệ?"}
    K -->|Không| L["Dừng, không sử dụng artifact"]
    K -->|Có| M["Lưu kết quả xác minh và cho phép bước tiếp theo"]
~~~

Kết quả nên được lưu cùng:

- GAV và classifier.
- URL nguồn tải và thời điểm tải.
- Hash thuật toán mạnh nhất đã kiểm tra và kết quả so sánh.
- Fingerprint signer được chấp nhận.
- Kết quả GPG verify và phiên bản GnuPG.
- CI run hoặc change request đã sử dụng artifact.

Không ghi private key, passphrase hoặc dữ liệu xác thực vào log. Nếu một pipeline dùng nhiều thư viện, nên có danh sách fingerprint tin cậy được quản lý/version-control riêng và quy trình cập nhật khóa có phê duyệt.

### Ví dụ kiểm tra nhiều file bằng shell

Ví dụ sau minh họa kiểm tra sidecar SHA-1 và chữ ký cho danh sách file. Public key phải được import và fingerprint xác minh trước đó:

~~~bash
set -eu

FILES="
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
"

for FILE in $FILES; do
  EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
  ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

  if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "Checksum mismatch: $FILE"
    exit 1
  fi

  gpg --batch --verify "$FILE.asc" "$FILE"
done

echo "Checksum and detached signature checks completed"
~~~

Đây là ví dụ minh họa. Trong pipeline thực tế, bổ sung kiểm tra fingerprint signer cụ thể và xử lý từng lỗi để tạo báo cáo có thể audit. Không chỉ chấp nhận bất kỳ chữ ký nào mà keyring tình cờ có.

## 15. Bài tập tự kiểm tra

**Câu 1.** Checksum SHA-1 khớp với JAR đã tải có chứng minh JAR do maintainer chính thức phát hành không?

*Đáp án:* Không. Nó xác nhận file khớp giá trị hash được công bố; nếu cả JAR và checksum bị thay cùng lúc, phép so sánh vẫn có thể khớp. Cần xác minh chữ ký và fingerprint signer.

**Câu 2.** Vì sao nên tải artifact.jar.asc cùng với artifact.jar?

*Đáp án:* .asc là chữ ký detached của đúng file artifact; GPG dùng nó và public key để xác minh file đã tải.

**Câu 3.** Lệnh nào xác minh detached signature một cách tường minh?

*Đáp án:* gpg --verify artifact.jar.asc artifact.jar; tham số thứ nhất là chữ ký, thứ hai là dữ liệu được ký.

**Câu 4.** GPG báo Good signature nhưng UID có [unknown]. Có thể kết luận danh tính maintainer đã được xác minh không?

*Đáp án:* Chưa. Chữ ký hợp lệ về mặt mật mã, nhưng cần so fingerprint public key với nguồn tin cậy độc lập.

**Câu 5.** Sonatype yêu cầu sidecar checksum nào?

*Đáp án:* .md5 và .sha1 là bắt buộc; .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc theo yêu cầu hiện hành.

**Câu 6.** Có cần chữ ký .asc cho file .sha1 không?

*Đáp án:* Không. Sonatype nêu file .asc không cần checksum và file checksum không cần chữ ký .asc.

**Câu 7.** Nếu JAR xác minh thành công nhưng POM có dependency sai, chữ ký có phát hiện lỗi metadata đó không?

*Đáp án:* Không. Chữ ký xác nhận nội dung khớp với file được khóa ký; nó không đánh giá dependency có đúng về mặt chức năng hay không. Cần kiểm tra POM riêng.

**Câu 8.** Vì sao không nên chỉ xác minh file trong thư mục build của producer?

*Đáp án:* Vì mục tiêu là xác minh chính file người tiêu thụ nhận được từ repository; file local không chứng minh nội dung đã upload và phân phối là giống hệt.

## 16. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing Requirements (checksums, GPG signatures, POM): https://central.sonatype.org/publish/requirements/
- Sonatype Central — Working with PGP Signatures: https://central.sonatype.org/publish/requirements/gpg/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- GNU Privacy Guard — Operational GPG Commands (--verify): https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html
- GNU Privacy Guard — Integrity Check: https://gnupg.org/download/integrity_check.html

**Điều cần ghi nhớ:** Tải đúng artifact và sidecar của cùng GAV, tính checksum trên file thực tế đã tải, rồi xác minh .asc bằng GPG với public key có fingerprint được tin cậy độc lập. Checksum phát hiện sai lệch; chữ ký liên kết file với khóa ký. Chỉ khi hash khớp, chữ ký hợp lệ và signer fingerprint được xác nhận, người tiêu thụ mới có bằng chứng tốt về tính toàn vẹn và nguồn gốc của artifact.
