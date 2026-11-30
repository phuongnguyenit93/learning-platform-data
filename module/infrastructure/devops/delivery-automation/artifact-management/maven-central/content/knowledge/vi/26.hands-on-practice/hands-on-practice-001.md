# Bài tập định hướng: lần theo một tọa độ từ trang tìm kiếm đến các tệp artifact

Một tọa độ Maven không chỉ là ba chuỗi groupId, artifactId và version. Nó còn cho phép người dùng suy ra vị trí của POM, JAR, các biến thể classifier, metadata, checksum và chữ ký trong repository. Bài thực hành này đi theo một component công khai từ trang tìm kiếm đến các file thực tế, sau đó dùng chính tọa độ đó trong Maven hoặc Gradle.

Bạn sẽ làm việc với Central Search tại central.sonatype.com và repository công khai tại repo.maven.apache.org. Search giúp tìm component và đọc thông tin mô tả; repository lưu các file có thể tải. Hai địa chỉ phục vụ hai mục đích khác nhau, vì vậy cần xác minh artifact bằng URL repository trực tiếp thay vì chỉ dựa vào kết quả tìm kiếm.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Tìm một component bằng groupId/artifactId trên Central Search.
2. Chọn chính xác một version và ghi lại GAV.
3. Chuyển groupId thành đường dẫn thư mục Maven Repository Layout.
4. Tạo URL trực tiếp cho POM, artifact chính và file có classifier.
5. Phân biệt file nội dung, POM, Gradle module metadata, checksum và chữ ký.
6. Tải file trực tiếp, kiểm tra HTTP response, checksum và chữ ký.
7. Đọc POM để nhận biết dependency và metadata.
8. Khai báo đúng tọa độ trong Maven hoặc Gradle và xác nhận consumer resolve được.
9. Lưu một bản ghi evidence đủ để người khác lặp lại việc kiểm tra.

Thời lượng gợi ý: 45–60 phút. Bạn cần trình duyệt, curl hoặc PowerShell, Java và Maven hoặc Gradle. Nếu chưa cài GPG, vẫn có thể hoàn thành phần tìm kiếm, tải file và kiểm tra checksum; phần xác minh chữ ký có thể thực hiện sau khi cài GnuPG.

## 2. Chuẩn bị một tọa độ mẫu

Dùng component JUnit Jupiter API với tọa độ:

~~~text
groupId:    org.junit.jupiter
artifactId: junit-jupiter-api
version:    5.10.2
GAV:        org.junit.jupiter:junit-jupiter-api:5.10.2
~~~

Đây là một release version cụ thể, không phải SNAPSHOT. Khi làm bài, hãy ghi lại version chính xác hiển thị trên Central Search; không tự thay bằng latest vì latest có thể thay đổi theo thời gian.

Mở trang chính thức:

- Central Search: https://central.sonatype.com
- Tài liệu Central Search: https://central.sonatype.org/search/

Từ giao diện Central Search, nhập junit-jupiter-api vào ô tìm kiếm. Có thể tìm chính xác hơn bằng groupId org.junit.jupiter nếu có nhiều kết quả cùng artifactId. Chọn kết quả có cả groupId và artifactId khớp, sau đó mở trang component.

Lưu ý: search.maven.org đã chuyển hướng người dùng trình duyệt sang central.sonatype.com. Khi làm bài, dùng Central Search hiện hành thay vì dựa vào ảnh chụp giao diện cũ.

## 3. Từ kết quả tìm kiếm đến đúng component và version

Trên trang component, kiểm tra lần lượt:

- Tên component.
- groupId và artifactId.
- Phiên bản đang xem.
- Mô tả và thông tin dự án nếu có.
- POM hoặc dependency snippet mà trang cung cấp.
- Các tab như Overview, Versions, Dependencies hoặc Dependents nếu giao diện hiển thị.

Không nhầm ba tình huống sau:

| Tình huống | Ý nghĩa |
| --- | --- |
| Tìm thấy artifactId nhưng groupId khác | Đây có thể là component khác; phải đối chiếu cả hai trường. |
| Component đúng nhưng đang mở version khác | GAV chưa khớp yêu cầu; chọn đúng version. |
| Trang tìm kiếm chưa hiển thị version vừa phát hành | Search index có thể chưa cập nhật; kiểm tra trạng thái publish và URL repository trực tiếp. |

Ghi lại tọa độ đầy đủ:

~~~text
groupId:    org.junit.jupiter
artifactId: junit-jupiter-api
version:    5.10.2
packaging:  jar
classifier: (không có đối với artifact chính)
~~~

Nếu trang component cung cấp dependency snippet, so sánh snippet với GAV bạn ghi. Nếu POM hiển thị packaging khác jar hoặc có classifier/metadata đặc biệt, ghi lại đúng giá trị thực tế.

**Checkpoint 1:** bạn phải có đúng ba giá trị groupId, artifactId, version và biết mình đang mở trang component nào.

## 4. Tính đường dẫn repository từ GAV

Maven Repository Layout chuyển tọa độ thành đường dẫn theo quy tắc:

1. Thay mỗi dấu chấm trong groupId bằng dấu gạch chéo.
2. Giữ nguyên artifactId.
3. Thêm thư mục version.
4. Tên file bắt đầu bằng artifactId-version.
5. Nếu có classifier, thêm dấu gạch ngang và classifier trước extension.
6. Thêm extension của file, ví dụ pom, jar hoặc tar.gz.

Với GAV mẫu:

~~~text
org.junit.jupiter:junit-jupiter-api:5.10.2
~~~

groupId:

~~~text
org.junit.jupiter
~~~

được chuyển thành:

~~~text
org/junit/jupiter
~~~

Đường dẫn tương đối của version:

~~~text
org/junit/jupiter/junit-jupiter-api/5.10.2/
~~~

Repository root công khai:

~~~text
https://repo.maven.apache.org/maven2/
~~~

Ghép hai phần lại, thư mục version cần kiểm tra là:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/
~~~

Maven Repository Layout không bắt buộc máy chủ HTTP phải cung cấp directory listing. Vì vậy, nếu mở URL thư mục mà trình duyệt không hiện danh sách file, điều đó không có nghĩa artifact không tồn tại. Hãy tạo URL cho tên file cụ thể dựa trên tọa độ và classifier.

## 5. Suy ra tên các file artifact

Mẫu tên file:

~~~text
artifactId-version.extension
artifactId-version-classifier.extension
~~~

Với component mẫu, các file nội dung thường gặp gồm:

| File | Vai trò |
| --- | --- |
| junit-jupiter-api-5.10.2.pom | POM mô tả GAV, packaging, metadata và dependencies. |
| junit-jupiter-api-5.10.2.jar | Artifact JAR chính. |
| junit-jupiter-api-5.10.2-sources.jar | Sources JAR nếu publisher phát hành file này. |
| junit-jupiter-api-5.10.2-javadoc.jar | Javadoc JAR nếu publisher phát hành file này. |
| junit-jupiter-api-5.10.2.module | Gradle Module Metadata nếu publisher phát hành metadata này. |

Classifier sources và javadoc không phải hai component GAV riêng. Chúng là các biến thể gắn với cùng groupId, artifactId và version. Extension module là metadata cho Gradle, không phải JAR có thể đưa trực tiếp vào classpath.

Không giả định mọi version đều có đủ mọi file trong bảng. Dùng URL cụ thể để xác nhận file có thực sự được publish. Một component packaging=pom có thể chỉ có POM; một library JAR thông thường thường có POM và JAR chính, cùng các file bổ trợ tùy publisher.

### Tạo URL cho file chính

POM:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.pom
~~~

JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.jar
~~~

Sources JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2-sources.jar
~~~

Javadoc JAR:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2-javadoc.jar
~~~

Gradle module metadata:

~~~text
https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2/junit-jupiter-api-5.10.2.module
~~~

Nếu một URL trả 404, ghi nhận file đó không có ở tọa độ/version đang thử. Không đổi GAV hoặc classifier một cách ngẫu nhiên để làm URL trả 200.
## 6. Phân biệt artifact với checksum và chữ ký

Trong repository, ngoài file nội dung còn có các sidecar:

| Hậu tố | Nội dung | Cách dùng |
| --- | --- | --- |
| .md5 | Digest MD5 | Kiểm tra file theo checksum sidecar. |
| .sha1 | Digest SHA-1 | Kiểm tra file theo checksum sidecar. |
| .sha256 | Digest SHA-256 | Có thể được publish như checksum bổ sung. |
| .sha512 | Digest SHA-512 | Có thể được publish như checksum bổ sung. |
| .asc | Chữ ký OpenPGP detached | Xác minh file được ký bằng private key tương ứng. |

Theo yêu cầu hiện hành của Sonatype, file nội dung/metadata được triển khai cần checksum .md5 và .sha1 cùng chữ ký .asc. .sha256 và .sha512 là tùy chọn. File .asc không cần checksum; file checksum không cần chữ ký .asc.

Ví dụ tên sidecar của JAR:

~~~text
junit-jupiter-api-5.10.2.jar
junit-jupiter-api-5.10.2.jar.asc
junit-jupiter-api-5.10.2.jar.md5
junit-jupiter-api-5.10.2.jar.sha1
~~~

Một số mirror có thể thêm checksum SHA-256/SHA-512 hoặc file phụ riêng. Khi kiểm tra Maven Central, phân biệt yêu cầu của Central với file do mirror hoặc công cụ trung gian bổ sung.

Checksum trả lời câu hỏi byte có khớp digest không. Chữ ký trả lời câu hỏi byte có khớp với chữ ký được tạo bởi khóa tương ứng không. Để xác minh danh tính publisher, cần đối chiếu fingerprint public key với nguồn tin cậy; chỉ nhìn thấy file .asc chưa đủ.

## 7. Tải POM và JAR trực tiếp từ repository

Dùng curl để tải hai file chính. Lệnh dưới đây lưu response headers cùng file đã tải:

~~~bash
mkdir -p central-lab
BASE="https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2"

curl --fail --location --show-error \
  --dump-header central-lab/pom-headers.txt \
  --output central-lab/junit-jupiter-api-5.10.2.pom \
  "$BASE/junit-jupiter-api-5.10.2.pom"

curl --fail --location --show-error \
  --dump-header central-lab/jar-headers.txt \
  --output central-lab/junit-jupiter-api-5.10.2.jar \
  "$BASE/junit-jupiter-api-5.10.2.jar"
~~~

Các tùy chọn:

- --fail làm lệnh trả lỗi với HTTP response không thành công.
- --location theo redirect nếu repository/CDN chuyển hướng.
- --show-error hiển thị lỗi của curl.
- --dump-header lưu response headers.
- --output ghi nội dung vào file đích.

Kiểm tra file đã tải:

~~~bash
ls -lh central-lab
file central-lab/junit-jupiter-api-5.10.2.jar
unzip -t central-lab/junit-jupiter-api-5.10.2.jar
~~~

Nếu dùng PowerShell, có thể tải file bằng hai lệnh sau:

~~~powershell
$base = "https://repo.maven.apache.org/maven2/org/junit/jupiter/junit-jupiter-api/5.10.2"
Invoke-WebRequest -Uri "$base/junit-jupiter-api-5.10.2.pom" -OutFile ".\junit-jupiter-api-5.10.2.pom"
Invoke-WebRequest -Uri "$base/junit-jupiter-api-5.10.2.jar" -OutFile ".\junit-jupiter-api-5.10.2.jar"
Get-FileHash .\junit-jupiter-api-5.10.2.jar -Algorithm SHA256
~~~

Nếu lệnh tải trả 404, kiểm tra lại groupId path, artifactId, version, classifier và extension. Nếu trả 403 hoặc 429, ghi lại URL, status, response body và môi trường mạng; không retry liên tục.

## 8. Đối chiếu checksum của file tải xuống

Nếu repository cung cấp file .sha1, tải sidecar cùng thư mục version:

~~~bash
curl --fail --location --show-error \
  --output central-lab/junit-jupiter-api-5.10.2.jar.sha1 \
  "$BASE/junit-jupiter-api-5.10.2.jar.sha1"
~~~

Tính SHA-1 của file đã tải:

~~~bash
sha1sum central-lab/junit-jupiter-api-5.10.2.jar
cat central-lab/junit-jupiter-api-5.10.2.jar.sha1
~~~

So sánh chuỗi digest. Nếu muốn kiểm tra tự động trong Bash:

~~~bash
EXPECTED="$(tr -d '[:space:]' < central-lab/junit-jupiter-api-5.10.2.jar.sha1)"
ACTUAL="$(sha1sum central-lab/junit-jupiter-api-5.10.2.jar | cut -d ' ' -f 1)"
test "$EXPECTED" = "$ACTUAL"
~~~

Nếu repository có .sha256, ưu tiên SHA-256 cho kiểm tra bổ sung:

~~~bash
sha256sum central-lab/junit-jupiter-api-5.10.2.jar
~~~

Trong PowerShell:

~~~powershell
Get-FileHash .\junit-jupiter-api-5.10.2.jar -Algorithm SHA256
~~~

Nếu checksum không khớp:

1. Kiểm tra file sidecar có thuộc đúng version và đúng filename không.
2. Kiểm tra tải xuống có bị gián đoạn hoặc proxy trả trang HTML lỗi thay vì file không.
3. Tải lại một lần sau khi xác nhận endpoint và mạng.
4. So sánh với một nguồn repository/mirror được phép.
5. Giữ response headers, URL và digest để điều tra nếu sai lệch vẫn tồn tại.

Không sửa file để làm digest khớp. Nếu file tải về không khớp checksum sidecar, không dùng file đó làm dependency đáng tin cậy.

## 9. Xác minh chữ ký OpenPGP

Nếu file .asc tồn tại, tải public key của publisher theo hướng dẫn chính thức và xác minh fingerprint qua một kênh tin cậy. Sau đó kiểm tra cặp file:

~~~bash
gpg --verify \
  central-lab/junit-jupiter-api-5.10.2.jar.asc \
  central-lab/junit-jupiter-api-5.10.2.jar
~~~

Kết quả Good signature có nghĩa chữ ký khớp với file theo public key được GPG tìm thấy. Tiếp tục đối chiếu fingerprint đầy đủ của signer với fingerprint chính thức của publisher. Nếu GPG báo No public key, lấy public key từ keyserver được hỗ trợ rồi xác minh fingerprint trước khi tin cậy.

Nếu file .asc không tồn tại hoặc chữ ký không xác minh được:

- Kiểm tra bạn đã chọn đúng version và file chưa.
- Kiểm tra URL sidecar có đúng tên file và extension không.
- Kiểm tra keyserver và public key fingerprint.
- Không tự tạo chữ ký thay publisher.
- Không coi checksum là vật thay thế cho chữ ký.

Bài thực hành này dùng artifact công khai để học cách xác minh; không yêu cầu bạn có private key của publisher.

## 10. Đọc POM và hiểu thông tin trên trang component

Mở file POM vừa tải bằng editor hoặc lệnh:

~~~bash
cat central-lab/junit-jupiter-api-5.10.2.pom
~~~

Tìm các trường:

| Trường POM | Câu hỏi cần trả lời |
| --- | --- |
| groupId | Có trùng với groupId trên trang tìm kiếm không? |
| artifactId | Có trùng với artifactId không? |
| version | Có đúng version đang kiểm tra không? |
| packaging | Component được mô tả là jar, pom hay packaging khác? |
| parent | Có kế thừa tọa độ hoặc metadata từ parent không? |
| dependencies | Component cần những dependency nào để consumer dùng đúng? |
| licenses | License được công bố là gì? |
| scm/url/developers | Có thông tin nguồn dự án và người phát triển không? |

POM thực tế có thể kế thừa groupId hoặc version từ parent. Nếu trường không xuất hiện trực tiếp, không vội kết luận POM sai; hãy đọc parent và effective model.

Trên Central Search, dependency snippet giúp sao chép tọa độ cơ bản. POM là tài liệu repository consumer tải để hiểu dependency và metadata. Nếu snippet và POM khác nhau, kiểm tra version đang mở và POM file của đúng GAV trước khi dùng.
## 11. Dùng tọa độ trong Maven và Gradle

Sau khi xác nhận GAV, dùng nó trong consumer project.

### Maven

Thêm dependency vào POM của project consumer:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-api</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
~~~

Kiểm tra dependency được resolve:

~~~bash
mvn -U dependency:get \
  -Dartifact=org.junit.jupiter:junit-jupiter-api:5.10.2

mvn dependency:tree
~~~

JUnit Jupiter API chỉ cung cấp API; để chạy test JUnit Jupiter thường cần JUnit Jupiter Engine và cấu hình Surefire phù hợp. Việc resolve thành công một component không đồng nghĩa toàn bộ test runtime đã được cấu hình.

### Gradle Groovy DSL

Thêm vào build.gradle:

~~~groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:5.10.2")
}
~~~

Kiểm tra dependency graph:

~~~bash
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencyInsight \
  --dependency junit-jupiter-api \
  --configuration testCompileClasspath
~~~

Nếu project cần thực thi test JUnit Jupiter, khai báo engine tương ứng và cấu hình test task dùng JUnit Platform. Không thêm engine vào ví dụ resolve API nếu mục tiêu chỉ là kiểm tra tọa độ API.

## 12. Search result, repository file và cache không phải một thứ

Có ba lớp cần phân biệt:

| Lớp | Vai trò | Cách xác minh |
| --- | --- | --- |
| Central Search | Tìm component, xem version, POM snippet và thông tin chất lượng | Tìm đúng groupId/artifactId/version trên central.sonatype.com. |
| Maven Central repository | Cung cấp file POM/JAR/metadata/sidecar theo URL | GET file trực tiếp từ repo.maven.apache.org. |
| Local cache hoặc repository manager | Lưu bản tải trước để build nhanh và giảm traffic | Kiểm tra cache path, mirror URL và checksum của file đã lưu. |

Search index được cập nhật thường xuyên và thường hiển thị component mới trong vài phút sau khi publish, nhưng search không phải phép kiểm tra tải file. Nếu component vừa được phát hành, hãy xác nhận deployment đã PUBLISHED rồi thử direct GET. Nếu direct GET thành công nhưng Search chưa hiển thị, chờ indexing; nếu sau 4 giờ vẫn không nhất quán, tham khảo hướng dẫn Central Support.

Một HTTP directory listing cũng không phải điều kiện để Maven resolve. Build tool tạo URL từ tọa độ; người học nên tập trung vào quy tắc đặt path và tên file thay vì phụ thuộc việc máy chủ có hiển thị danh sách thư mục hay không.

Local cache có thể làm build thành công dù file remote đã không còn truy cập được hoặc consumer đang dùng version cũ. Để kiểm tra độc lập, dùng Maven local repository riêng hoặc Gradle refresh dependencies có kiểm soát.

### Metadata theo dõi version

Ở thư mục artifactId, Maven repository có thể cung cấp maven-metadata.xml để mô tả các version và thời điểm cập nhật. File này giúp build tool biết những version có trong repository. Nó không thay thế POM của một version cụ thể và không phải file JAR.

Ví dụ vị trí metadata:

~~~text
org/junit/jupiter/junit-jupiter-api/maven-metadata.xml
~~~

Thư mục version vẫn là nơi chứa POM, JAR, classifier và sidecar của version tương ứng. Không nhầm maven-metadata.xml ở cấp artifactId với POM của version.

## 13. Phiếu ghi nhận kết quả thực hành

Điền phiếu dưới đây cho component đã kiểm tra. Không ghi mật khẩu, token hoặc dữ liệu nhạy cảm.

| Trường | Kết quả cần ghi |
| --- | --- |
| Search URL | Trang Central Search của component/version |
| groupId | org.junit.jupiter |
| artifactId | junit-jupiter-api |
| version | 5.10.2 |
| GAV | org.junit.jupiter:junit-jupiter-api:5.10.2 |
| Repository root | https://repo.maven.apache.org/maven2/ |
| Group path | org/junit/jupiter |
| Version directory | org/junit/jupiter/junit-jupiter-api/5.10.2/ |
| POM direct GET | HTTP status và tên file đã tải |
| JAR direct GET | HTTP status, kích thước và SHA-256 |
| Sources/Javadoc | Có/không theo URL đã kiểm tra |
| Gradle metadata | Có/không theo URL đã kiểm tra |
| Checksum | Loại checksum, kết quả so sánh |
| Signature | Có/không, GPG result và fingerprint nếu xác minh |
| POM dependencies | Một vài dependency được khai báo |
| Consumer resolve | Maven hoặc Gradle, lệnh và kết quả |

Để bài làm có thể kiểm tra lại, lưu ngày giờ UTC, công cụ và phiên bản công cụ, URL đầy đủ, HTTP status, digest và kết luận. Nếu một file không có, ghi “không tìm thấy ở URL đã thử” cùng URL và status; không ghi “Central thiếu file” nếu mới chỉ thử sai đường dẫn.

## 14. Bài tập kiểm tra và hướng giải

### Bài 1 — Chọn đúng component

Bạn tìm thấy hai kết quả có artifactId giống nhau nhưng groupId khác nhau. Bạn cần kiểm tra trường nào trước khi chọn?

**Hướng giải:** đối chiếu groupId, artifactId và version. ArtifactId giống nhau không làm hai component trở thành cùng GAV.

### Bài 2 — Tính path

Cho tọa độ:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Hãy viết group path, version directory và tên file JAR chính.

**Hướng giải:**

~~~text
Group path:
com/acme/platform

Version directory:
com/acme/platform/retry-client/1.6.0/

JAR:
retry-client-1.6.0.jar
~~~

URL đầy đủ:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

### Bài 3 — Tìm Sources JAR

Với GAV ở Bài 2, tên file Sources JAR là gì?

**Hướng giải:**

~~~text
retry-client-1.6.0-sources.jar
~~~

Classifier sources được nối vào sau version và trước extension.

### Bài 4 — Phân biệt POM và JAR

Trang Central Search hiển thị dependency snippet. POM trực tiếp tải về có thêm dependencies. Vì sao?

**Hướng giải:** snippet thường chỉ minh họa cách khai báo GAV. POM chứa metadata và dependency declarations để Maven/Gradle resolve dependency bắc cầu. Consumer cần cả tọa độ lẫn metadata POM.

### Bài 5 — Search có kết quả nhưng GET trả 404

Bạn tìm thấy component trên Central Search nhưng URL JAR trả 404. Hãy liệt kê ít nhất bốn điểm cần kiểm tra.

**Hướng giải:**

1. groupId đã chuyển dấu chấm thành dấu gạch chéo đúng chưa?
2. artifactId và version có đúng trang đang xem không?
3. Tên file có classifier hoặc extension khác không?
4. Component đã được publish hoàn tất chưa?
5. Có nhầm repository root hoặc mirror không?
6. File đang thử có thực sự được publisher phát hành không?

### Bài 6 — Checksum khớp nhưng chữ ký chưa xác minh

Điều đó có đủ để khẳng định publisher là đúng tổ chức không?

**Hướng giải:** chưa. Checksum khớp xác nhận byte theo digest đã lấy. Cần xác minh chữ ký OpenPGP và đối chiếu fingerprint public key với kênh tin cậy để kiểm tra danh tính signer.

### Bài 7 — Central Search chưa có version mới

Deployment đã PUBLISHED và direct GET POM/JAR thành công, nhưng Search chưa hiển thị version. Nên làm gì?

**Hướng giải:** ghi lại direct GET và chờ search indexing cập nhật. Không upload lại cùng GAV chỉ để làm Search hiển thị; release component đã publish là bất biến.

### Bài 8 — Consumer resolve được JAR nhưng không chạy test

Điều đó có chứng minh dependency bị lỗi không?

**Hướng giải:** không. Resolve JAR chỉ chứng minh tọa độ và file có thể tải. Cần kiểm tra test engine, plugin, Java compatibility, dependency tree và test configuration. Với JUnit Jupiter API, project còn cần engine phù hợp để chạy test.

## 15. Checklist hoàn thành

| Hạng mục | Đạt khi |
| --- | --- |
| Central Search | Mở đúng component và version. |
| GAV | Ghi đủ groupId, artifactId, version. |
| Maven layout | Tính đúng group path và version directory. |
| Filename | Tạo đúng tên POM/JAR và classifier cần kiểm tra. |
| Direct GET | Tải POM và JAR từ repository công khai. |
| File inventory | Phân biệt file có thật, file tùy chọn và file không tồn tại. |
| POM inspection | Đọc được GAV, packaging và dependency declarations. |
| Checksum | Tính và so sánh digest với sidecar nếu có. |
| Signature | Biết cách xác minh .asc và fingerprint public key. |
| Maven/Gradle | Consumer khai báo và resolve được đúng GAV. |
| Evidence | Lưu URL, status, digest, tool version và kết quả. |
| Search vs repository | Giải thích được khác biệt giữa indexing và direct download. |

Bài thực hành hoàn tất khi người học có thể bắt đầu từ một kết quả Central Search, xác nhận chính xác GAV, tự dựng URL Maven Repository Layout, tải được file cụ thể và giải thích được vai trò của POM, JAR, classifier, metadata, checksum và chữ ký.

## Tài liệu chính thức

- [Sonatype – Central Search](https://central.sonatype.org/search/) — cổng tìm kiếm chính thức của Maven Central.
- [Sonatype – Example URLs](https://central.sonatype.org/search/example-urls/) — cách tìm groupId, artifactId, version và classifier trong Central Search.
- [Sonatype – What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — chuyển hướng giao diện search.maven.org và độ trễ cập nhật index.
- [Sonatype – Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, file phát hành, checksum và chữ ký.
- [Apache Maven – Maven Repository Layout](https://maven.apache.org/repository/layout.html) — quy tắc chuyển groupId/artifactId/version/classifier/extension thành đường dẫn file.
- [Apache Maven – Maven Artifacts](https://maven.apache.org/repositories/artifacts.html) — tọa độ artifact, GAVCE, classifier và extension.
- [Apache Maven – Repository Metadata](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html) — vai trò của maven-metadata.xml và thông tin version.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — hỗ trợ khi file không tải được hoặc kết quả Central Search không nhất quán.
