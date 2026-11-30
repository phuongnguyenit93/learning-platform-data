# Kiểm tra nội dung JAR, POM, nguồn và tài liệu sau xuất bản

## 1. Vì sao cần kiểm tra từ repository công khai?

Một deployment được Central Publisher Portal báo PUBLISHED cho biết quá trình publish đã hoàn tất ở phía Portal. Publisher vẫn cần kiểm tra những tệp mà consumer thực sự tải được từ Maven Central. Đây là bước xác nhận rằng tọa độ GAV, POM, JAR, Sources JAR, Javadoc JAR, checksum và chữ ký đã xuất hiện đúng ở repository công khai.

Kiểm tra hậu phát hành giúp phát hiện các lỗi mà build log hoặc Portal validation không thể phản ánh đầy đủ, chẳng hạn:

- JAR có mặt nhưng thiếu class hoặc resource cần cho runtime.
- POM được publish với sai GAV, dependency scope, license hoặc SCM URL.
- Sources JAR hoặc Javadoc JAR bị thiếu, rỗng hoặc không khớp với binary.
- Consumer tải nhầm version, classifier hoặc artifact cũ từ cache.
- Checksum không khớp với tệp tải về.
- Chữ ký tồn tại nhưng không xác minh được, hoặc fingerprint không phải khóa publisher đã công bố.
- Maven consumer resolve được nhưng Gradle consumer chọn sai variant, hoặc ngược lại.

Trong quy trình phân phối thư viện JVM lên Maven Central, release chỉ nên được ghi nhận hoàn tất sau khi publisher kiểm tra được bộ tệp công khai và thử resolve từ một môi trường consumer độc lập. Bài học này hướng dẫn kiểm tra trực tiếp repository, đọc nội dung archive và xác minh metadata/chữ ký từ góc nhìn người sử dụng.

Sau bài học, người học có thể:

1. Tạo URL repository chính xác từ GAV.
2. Kiểm tra sự hiện diện của POM, JAR chính, Sources JAR và Javadoc JAR.
3. Đọc metadata và dependency trong POM đã publish.
4. Kiểm tra class, resource, source code và trang Javadoc trong từng archive.
5. So sánh checksum và xác minh chữ ký GPG bằng public key đáng tin cậy.
6. Kiểm tra artifact bằng Maven và Gradle trong môi trường sạch.
7. Chẩn đoán lỗi do publish, propagation, cache hoặc cấu hình consumer.

## 2. Xác định đường dẫn artifact từ GAV

Maven Central dùng Maven repository layout. Đường dẫn thư mục được tạo từ groupId bằng cách thay dấu chấm bằng dấu gạch chéo; tiếp theo là artifactId và version.

Ví dụ với GAV:

```text
groupId    = com.example
artifactId = report-core
version    = 1.4.0
```

Đường dẫn version directory:

```text
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/
```

Trong thư mục đó, các tệp phổ biến gồm:

```text
report-core-1.4.0.pom
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

Với mỗi tệp phát hành, Central yêu cầu checksum và chữ ký tương ứng theo chính sách hiện hành. Tên tệp thường có các biến thể:

```text
<artifactId>-<version>.<extension>
<artifactId>-<version>-<classifier>.<extension>

Ví dụ:
report-core-1.4.0.jar
report-core-1.4.0-sources.jar
report-core-1.4.0-javadoc.jar
```

Không đưa classifier vào tọa độ dependency thông thường. Consumer khai báo GAV của module; IDE hoặc công cụ build có thể tải Sources/Javadoc artifact bổ sung dựa trên classifier.

### 2.1. Tạo URL cho từng tệp

Với ví dụ trên, URL trực tiếp:

| Thành phần | URL |
| --- | --- |
| POM | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom |
| JAR | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar |
| Sources | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar |
| Javadoc | https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar |

Các URL trên là ví dụ minh họa, không phải tọa độ đã phát hành. Khi kiểm tra release thật, thay groupId, artifactId và version bằng GAV thực tế.

### 2.2. Kiểm tra đường dẫn bằng HTTP

Có thể dùng HEAD request để kiểm tra server có trả metadata cho tệp:

```bash
curl --head --fail --show-error \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

Để tải tệp:

```bash
curl --fail --location --show-error --output report-core-1.4.0.pom \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

HTTP 200 xác nhận endpoint trả tệp tại URL đó. Nó chưa xác nhận nội dung tệp đúng. Hãy tải và kiểm tra nội dung, checksum, chữ ký ở các bước tiếp theo.

Nếu vừa nhận trạng thái PUBLISHED nhưng URL chưa truy cập được, đừng lập tức kết luận bundle sai. Quá trình đồng bộ và cache của repository có thể cần thời gian. Thử lại sau một khoảng hợp lý, kiểm tra chính xác path và đối chiếu Central Portal. Nếu vẫn không xuất hiện, ghi lại URL, thời điểm, HTTP status và deployment ID để điều tra.

## 3. Kiểm tra bộ tệp được công bố

Với component có packaging khác POM, Sonatype yêu cầu JAR chính, Sources JAR và Javadoc JAR. Mỗi tệp được publish cần checksum hợp lệ và chữ ký GPG/PGP detached; checksum file không cần chữ ký riêng.

Ví dụ cấu trúc kỳ vọng cho release:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.pom.md5
report-core-1.4.0.pom.sha1
report-core-1.4.0.pom.sha256
report-core-1.4.0.pom.sha512

report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0.jar.md5
report-core-1.4.0.jar.sha1

report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Danh sách trên rút gọn một số checksum để dễ đọc. Khi kiểm tra thực tế, đối chiếu mọi tệp đã publish và checksum tương ứng. Theo tài liệu requirements của Sonatype, MD5 và SHA-1 được liệt kê là bắt buộc, SHA-256 và SHA-512 được hỗ trợ; plugin Central Publishing Maven hiện có thể tạo tất cả checksum mặc định. Chính sách và cấu hình tool có thể thay đổi, vì vậy hãy kiểm tra yêu cầu hiện hành tại thời điểm release.

### 3.1. Kiểm tra bằng trình duyệt hoặc danh sách thư mục

Mở version directory trên repository để xem tên các tệp đã được publish. Đối chiếu:

- Đúng group path, artifactId và version.
- Có POM và artifact chính.
- Có Sources JAR và Javadoc JAR với classifier chính xác.
- Có chữ ký .asc cho từng tệp nội dung cần ký.
- Có checksum file theo yêu cầu.
- Không có tệp thừa, classifier sai hoặc version khác lọt vào release.

Không suy luận rằng một tệp tồn tại chỉ vì deployment bundle local có tệp đó. Kiểm tra URL công khai hoặc tải trực tiếp để xác nhận.

### 3.2. Tải toàn bộ tệp về thư mục kiểm tra

Ví dụ với shell POSIX:

```bash
mkdir -p release-check
cd release-check

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar

curl --fail --location --show-error --remote-name \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar
```

Lặp lại cho các tệp .asc và checksum. Nếu dùng PowerShell, có thể tải từng URL bằng Invoke-WebRequest hoặc curl.exe. Giữ nguyên tên tệp để dễ ghép với chữ ký và checksum cùng basename.

## 4. Đọc POM sau xuất bản

POM là metadata chính mà Maven consumer dùng để nhận diện component và phân giải dependency. Tải POM từ Central rồi mở bằng editor hoặc công cụ XML.

### 4.1. Xác nhận tọa độ và thông tin dự án

Kiểm tra các trường:

| Trường | Điều cần xác nhận |
| --- | --- |
| groupId | Nằm trong namespace publisher đã xác minh |
| artifactId | Đúng tên thư viện |
| version | Đúng version release, không phải version RC/SNAPSHOT ngoài dự kiến |
| packaging | Phù hợp loại component |
| name/description/url | Mô tả đúng dự án và URL còn truy cập được |
| licenses | License được công bố chính xác |
| developers | Thông tin publisher phù hợp |
| scm | Repository source đúng và truy cập được theo chính sách dự án |

Ví dụ trích đoạn:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Nếu POM có parent, BOM hoặc relocation, kiểm tra thêm các tọa độ đó. Đảm bảo parent/BOM cũng có thể được consumer resolve và không trỏ về repository riêng không công khai.

### 4.2. Kiểm tra dependency

Đọc từng dependency và xác định:

- Dependency nào cần cho compile API công khai?
- Dependency nào chỉ cần ở runtime?
- Có dependency nào bị thiếu do khai báo nhầm implementation, compileOnly hoặc cấu hình tương đương không?
- Có dependency nội bộ hoặc snapshot không thể resolve từ Central không?
- Có version range hoặc version động khiến kết quả resolve thay đổi theo thời gian không?
- Scope, optional và exclusions có phản ánh đúng hợp đồng consumer không?

POM được tạo từ Gradle có thể ánh xạ variant thành các scope Maven. Không giả định POM là bản sao đầy đủ của Gradle Module Metadata. Hãy thử consumer Maven thực tế để xác nhận dependency tree.

### 4.3. Kiểm tra tính nhất quán với release candidate

Nếu pipeline đã lưu POM trước upload hoặc release provenance, so sánh POM tải từ Central với bản đã duyệt:

- GAV phải trùng.
- Dependency và version phải trùng.
- License, SCM và developer metadata không bị thay đổi ngoài dự kiến.
- Không có repository URL nội bộ hoặc credential bị đưa vào POM.
- Không có thông tin môi trường build hoặc đường dẫn máy cá nhân.

POM đã publish là metadata công khai gắn với release bất biến. Nếu phát hiện lỗi, chuẩn bị version mới theo chính sách versioning thay vì cố ghi đè POM hiện có.

## 5. Kiểm tra nội dung JAR chính

### 5.1. Liệt kê nội dung archive

Dùng JDK jar:

```bash
jar tf report-core-1.4.0.jar
```

Hoặc dùng unzip -l:

```bash
unzip -l report-core-1.4.0.jar
```

Kiểm tra package/class:

- Class công khai mà tài liệu API mô tả có trong archive.
- Package name và cấu trúc class đúng như API mong đợi.
- Resource cần cho runtime có mặt.
- File META-INF/services có provider đúng nếu dùng ServiceLoader.
- Manifest có thông tin phù hợp.
- module-info.class có mặt nếu phát hành module Java và module descriptor đã được dự kiến.
- Không có test class, file tạm, secret, private key, token hoặc cấu hình máy cá nhân.

Đặc biệt kiểm tra các tài nguyên như schema, template, native library, logging configuration hoặc file properties mà thư viện cần khi chạy. Một JAR có đủ .class vẫn có thể thiếu resource khiến consumer gặp lỗi runtime.

### 5.2. Kiểm tra Java bytecode target

Nếu thư viện cam kết hỗ trợ một phiên bản Java tối thiểu, hãy kiểm tra class file version bằng:

```bash
javap -verbose -classpath report-core-1.4.0.jar com.example.report.ReportClient
```

Trong output, xem major version. Đối chiếu với JDK target mà dự án công bố. Ví dụ major version 52 tương ứng Java 8, 61 tương ứng Java 17. Chọn một class đại diện; nếu JAR có multi-release entries, kiểm tra thêm các thư mục META-INF/versions/.

Có thể dùng jdeps để xem dependency bytecode:

```bash
jdeps --summary report-core-1.4.0.jar
```

Kết quả giúp phát hiện dependency module không mong đợi hoặc tham chiếu tới package JDK không tương thích. Đây là bước phân tích bổ sung; consumer test vẫn cần thiết để xác nhận hành vi.

### 5.3. So sánh với binary đã duyệt

Nếu release pipeline lưu SHA-256 của JAR trước upload, tính lại checksum trên tệp tải từ Central và so sánh. Hai giá trị bằng nhau chứng minh nội dung byte-for-byte giống nhau giữa candidate đã ghi nhận và artifact đang kiểm tra.

Nếu checksum khác, kiểm tra:

- Có đúng version và URL không?
- Có tải nhầm tệp redirect hoặc HTML lỗi không?
- Có bước repackage/transform nào xảy ra sau khi ghi checksum không?
- Release candidate được ghi nhận có đúng artifact đã gửi không?

Không chấp nhận mismatch chỉ vì chữ ký GPG vẫn có mặt. Chữ ký và checksum phải được xác minh trên chính tệp đã tải.

## 6. Kiểm tra Sources JAR

Sources JAR phải tương ứng với binary cùng GAV và classifier sources. Dùng:

```bash
jar tf report-core-1.4.0-sources.jar
```

Kiểm tra:

- Source file của class công khai có trong archive.
- Package và đường dẫn source khớp với class trong JAR chính.
- Source được tạo từ cùng commit/version với binary.
- Không vô tình đưa test source, generated source không được phép, file .env, token hoặc private key vào archive.
- Không thiếu source set cần thiết của dự án.

Nếu muốn kiểm tra một class cụ thể, giải nén Sources JAR vào thư mục tạm và đối chiếu tên package/class. Không chỉnh sửa archive đã tải; nếu phát hiện thiếu hoặc sai source, ghi nhận bằng chứng và chuẩn bị bản phát hành mới.

Sources JAR không nhất thiết chứa toàn bộ mã nguồn build system hoặc test suite. Điều cần xác nhận là source được công bố đủ để consumer hiểu/debug các API và implementation mà dự án cam kết cung cấp.

## 7. Kiểm tra Javadoc JAR

Javadoc JAR phải cùng version và classifier javadoc. Liệt kê nội dung:

```bash
jar tf report-core-1.4.0-javadoc.jar
```

Kiểm tra các tệp thường gặp:

- index.html hoặc trang landing page tương đương.
- index-all.html nếu phiên bản Javadoc tạo trang chỉ mục này.
- Trang package, class, interface, enum và annotation công khai.
- Trang module và các liên kết nếu dự án dùng Java modules.
- CSS, JavaScript và tài nguyên cần để render tài liệu.

Mở trang HTML trong trình duyệt để kiểm tra hiển thị và link nội bộ. Xem các class API quan trọng có mô tả, tham số, giá trị trả về và exception như dự kiến. Một Javadoc JAR tồn tại nhưng rỗng hoặc chỉ chứa trang lỗi không đáp ứng mục đích tài liệu.

Không yêu cầu Javadoc phải mô tả mọi chi tiết nội bộ. Tập trung vào API công khai và thông tin consumer cần để sử dụng thư viện đúng cách.

## 8. Xác minh checksum

Checksum giúp phát hiện tệp tải về bị thay đổi hoặc truyền không đầy đủ. Sonatype requirements mô tả MD5 và SHA-1 là checksum bắt buộc cho các file được deploy; SHA-256 và SHA-512 được hỗ trợ. Plugin xuất bản có thể tạo thêm các thuật toán mạnh hơn theo cấu hình.

### 8.1. So sánh checksum SHA-256

Trên Linux/macOS:

```bash
sha256sum report-core-1.4.0.jar
cat report-core-1.4.0.jar.sha256
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\report-core-1.4.0.jar -Algorithm SHA256
Get-Content .\report-core-1.4.0.jar.sha256
```

So sánh chuỗi hex trong checksum file với kết quả tính trên artifact. Một số checksum file có thể chứa thêm tên file sau giá trị hex; hãy đọc đúng định dạng thay vì so sánh toàn bộ dòng một cách máy móc.

### 8.2. Tính lại bằng công cụ khác

Có thể dùng OpenSSL:

```bash
openssl dgst -sha256 report-core-1.4.0.jar
```

Nếu checksum từ hai công cụ không giống nhau, kiểm tra lại thuật toán, file đầu vào và cách đọc output. Không tự sửa checksum file để làm cho phép so sánh đạt.

### 8.3. Checksum không thay thế chữ ký

Checksum tải từ cùng repository giúp phát hiện lỗi truyền hoặc sai lệch so với checksum được publish. Nếu attacker có thể thay cả artifact và checksum trên một kênh không đáng tin, checksum không chứng minh nguồn gốc. Chữ ký số và fingerprint public key đã xác minh cung cấp thêm bằng chứng về khóa đã ký nội dung.

## 9. Xác minh chữ ký GPG/PGP

Mỗi tệp nội dung được publish cần có chữ ký detached .asc. Checksum files không cần chữ ký riêng. Tải public key của publisher từ keyserver hoặc nguồn chính thức, rồi đối chiếu fingerprint đầy đủ qua kênh độc lập đáng tin cậy trước khi tin cậy chữ ký.

### 9.1. Kiểm tra chữ ký

Ví dụ:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

GPG cần có public key tương ứng trong keyring. Nếu chưa có, import public key theo quy trình của tổ chức hoặc tải từ keyserver được publisher công bố.

### 9.2. Xác minh fingerprint

Liệt kê fingerprint:

```bash
gpg --fingerprint YOUR_KEY_ID
```

So sánh fingerprint đầy đủ với website dự án, tài liệu release hoặc kênh công bố độc lập do publisher kiểm soát. Tên UID hoặc email trong output không đủ để xác nhận danh tính khóa.

Một thông báo Good signature chỉ xác nhận chữ ký khớp với public key trong keyring. Nó không tự chứng minh public key thuộc đúng publisher nếu fingerprint chưa được xác thực.

### 9.3. Nếu chữ ký không hợp lệ

Phân biệt các trường hợp:

- Không tìm thấy public key: keyring chưa có khóa cần thiết.
- Không tìm thấy file .asc: bundle thiếu chữ ký hoặc URL classifier/file sai.
- BAD signature: tệp không khớp chữ ký, bị thay đổi hoặc ghép nhầm cặp tệp.
- Good signature nhưng fingerprint không đúng: khóa ký không khớp với publisher đã công bố.
- Khóa hết hạn hoặc bị thu hồi: cần xem thời điểm ký, trạng thái khóa và thông báo của publisher; không tự động bỏ qua cảnh báo.

Không kết luận artifact đáng tin chỉ vì file .asc tồn tại. Phải xác minh chữ ký và danh tính public key.

## 10. Kiểm tra Gradle Module Metadata nếu có

Một publication Gradle có thể công bố thêm file .module bên cạnh POM. File này mô tả variant, attributes, dependency constraints và artifacts cho Gradle consumer.

Kiểm tra URL .module trong cùng version directory nếu publication dự kiến có Gradle Module Metadata. Đọc:

- Component group/module/version.
- Variant names và attributes như usage, category, library elements.
- Dependencies và constraints trong từng variant.
- Danh sách artifact và classifier.
- Marker trong POM cho biết Gradle Module Metadata có sẵn.

Maven consumer chủ yếu sử dụng POM và không tiêu thụ đầy đủ mô hình variant của Gradle. Vì vậy, kiểm tra cả POM lẫn .module nếu thư viện hỗ trợ cả Maven và Gradle.

Không phải publication nào cũng có .module. Nếu build không publish Gradle Module Metadata theo cấu hình, sự vắng mặt của file này không tự động là lỗi. Điều quan trọng là metadata mà dự án dự định cung cấp phải thực sự có trên repository và được consumer tương ứng đọc đúng.

Nếu file .module được publish, kiểm tra cả checksum và chữ ký detached tương ứng với file đó như các tệp nội dung khác. Không bỏ qua metadata này khi đối chiếu inventory chỉ vì POM và JAR chính đã có mặt.

## 11. Kiểm tra bằng consumer Maven độc lập

Kiểm tra trực tiếp file là cần thiết, nhưng thử resolve từ project consumer xác nhận Maven có thể đọc POM và lấy dependency như người dùng thực tế.

Tạo project consumer riêng với dependency:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Chạy trong một local repository Maven sạch để tránh artifact cũ che lỗi:

```bash
mvn -Dmaven.repo.local=./target/verification-m2 dependency:tree
mvn -Dmaven.repo.local=./target/verification-m2 test
```

Trong project consumer, kiểm tra:

- Dependency resolve được từ Maven Central.
- Dependency tree có các thư viện bắc cầu mong đợi.
- Code consumer compile được khi gọi API công khai.
- Test runtime hoạt động và resource được tìm thấy.
- Không phải khai báo thủ công dependency mà POM đã cam kết cung cấp.

Nếu project có BOM hoặc parent POM, thử import đúng BOM/parent trong consumer độc lập. Việc chỉ tải được JAR không chứng minh BOM, parent hoặc dependency metadata đã publish đúng.

## 12. Kiểm tra bằng consumer Gradle độc lập

Tạo project Gradle mới và khai báo:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.4.0")
}
```

Chạy với Gradle user home tạm để tránh cache cũ:

```bash
GRADLE_USER_HOME=./.gradle-verification ./gradlew dependencies --configuration runtimeClasspath
GRADLE_USER_HOME=./.gradle-verification ./gradlew test
```

Trên Windows PowerShell, có thể đặt biến môi trường cho tiến trình hiện tại rồi chạy Gradle Wrapper:

```powershell
$env:GRADLE_USER_HOME = "$PWD\.gradle-verification"
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat test
```

Kiểm tra:

- Gradle resolve đúng module/version.
- Variant được chọn phù hợp với usage.
- Dependency constraints và transitive dependencies đúng.
- Code consumer compile và test thành công.
- Không phải khai báo repository nội bộ hoặc dependency thủ công để bù metadata thiếu.

Với project Java library có tách API/runtime, kiểm tra cả compile classpath và runtime classpath. Nếu Gradle chọn variant sai, xem dependencyInsight và file .module đã publish.

## 13. Chẩn đoán lỗi sau xuất bản

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Portal báo PUBLISHED nhưng URL chưa có tệp | Repository propagation hoặc cache chưa cập nhật, URL/path sai | Kiểm tra deployment PURL/central path, đợi rồi thử lại và ghi HTTP status |
| POM trả 404 nhưng JAR có mặt | Sai tên/version path hoặc publication không hoàn chỉnh | Đối chiếu Maven layout và file list |
| POM có GAV sai | Publication metadata sai từ build | Ghi nhận release bị lỗi và chuẩn bị version mới |
| JAR thiếu resource | Packaging hoặc source set/resource configuration sai | So sánh archive với candidate; sửa build và phát hành version mới |
| Sources JAR không có source tương ứng | Source set không được attach hoặc sai classifier | Kiểm tra archive và cấu hình Sources publication |
| Javadoc JAR rỗng hoặc lỗi | Javadoc task không sinh nội dung đúng | Kiểm tra archive, doc generation và phát hành version mới |
| Checksum không khớp | Tệp tải lỗi, nhầm file hoặc artifact thay đổi | Tải lại, tính lại checksum và so sánh với provenance |
| BAD signature | Artifact bị thay đổi hoặc chữ ký không khớp | Xác minh đúng cặp file, tải lại và kiểm tra fingerprint |
| Good signature nhưng sai fingerprint | Đã ký bằng khóa khác publisher công bố | Dừng xác nhận release, kiểm tra hồ sơ signing và thông báo nhóm phát hành |
| Maven consumer thiếu dependency | POM scope/metadata sai hoặc dependency không được publish | Kiểm tra dependency tree và phát hành bản sửa |
| Gradle consumer chọn sai variant | Gradle Module Metadata hoặc attributes không đúng | Kiểm tra file .module và component variants |
| Máy developer resolve được nhưng máy sạch thất bại | Maven Local/Gradle cache che thiếu artifact hoặc repository riêng | Dùng local repository/cache mới và kiểm tra Central trực tiếp |

### 13.1. Phân biệt propagation với lỗi release

Nếu URL chưa xuất hiện ngay sau publish:

1. Xác nhận deployment ID đã đạt PUBLISHED.
2. Đối chiếu PURL và central path trong Portal/API nếu có.
3. Kiểm tra URL có đúng group path, artifactId, version và filename.
4. Thực hiện lại GET/HEAD request sau một khoảng chờ, không thay đổi version.
5. Thử từ một mạng hoặc môi trường khác nếu nghi ngờ proxy/cache cục bộ.
6. Nếu vẫn không có tệp, lưu deployment ID, URL, thời điểm, HTTP response và liên hệ Central Support.

Không tạo version mới chỉ vì một lần HTTP request trả 404 ngay sau publish; trước hết phải xác định đây là propagation delay hay bundle/path thực sự sai.

### 13.2. Release đã publish không thể sửa trực tiếp

Central Repository là release repository bất biến. Sau khi component được publish, publisher không thể sửa hoặc ghi đè nội dung của cùng version. Nếu POM, JAR, Sources hoặc Javadoc có lỗi:

- Giữ lại bằng chứng và ghi rõ GAV bị ảnh hưởng.
- Xác định tác động tới consumer.
- Sửa build/publishing configuration.
- Tạo version mới theo chính sách versioning và compatibility.
- Công bố release note nêu lỗi đã sửa và version thay thế.

Không cố upload lại cùng GAV với nội dung khác để sửa lỗi. Điều đó trái với mô hình bất biến của Maven Central và có thể làm consumer nhận các nội dung không nhất quán.

## 14. Hồ sơ kiểm chứng sau phát hành

Mỗi release nên lưu một báo cáo ngắn có thể truy vết:

| Trường | Nội dung |
| --- | --- |
| GAV | GroupId, artifactId, version |
| Deployment ID | ID từ Central Publisher Portal |
| PURL/central path | Đường dẫn package và repository công khai |
| Thời điểm kiểm tra | Timestamp UTC |
| HTTP result | Status code của từng tệp |
| File inventory | POM, JAR, Sources, Javadoc, signatures, checksums, module metadata nếu có |
| SHA-256 | Checksum tính từ tệp tải về |
| Signing fingerprint | Fingerprint public key đã xác minh |
| Consumer Maven | Resolve/compile/test pass hoặc lỗi |
| Consumer Gradle | Resolve/compile/test pass hoặc lỗi |
| Kết luận | VERIFIED hoặc cần xử lý |

Lưu cả phiên bản công cụ kiểm tra và môi trường JDK/Maven/Gradle nếu chúng ảnh hưởng kết quả. Không lưu publishing token, private key hoặc passphrase vào báo cáo.

## 15. Checklist kiểm chứng release

Trước khi đánh dấu release đã kiểm chứng:

- [ ] Deployment đã đạt trạng thái PUBLISHED trong Central Publisher Portal.
- [ ] GAV và central path khớp release record.
- [ ] POM tải từ Central có tọa độ và metadata đúng.
- [ ] Dependency scopes, optional flags, exclusions và BOM/parent references đúng.
- [ ] JAR chính có class, resource, manifest và bytecode target mong đợi.
- [ ] Sources JAR có source tương ứng với binary.
- [ ] Javadoc JAR có trang API và tài nguyên hiển thị được.
- [ ] Gradle Module Metadata đã được kiểm tra nếu dự án dự kiến publish file .module.
- [ ] Checksum khớp với tệp tải về.
- [ ] Chữ ký .asc xác minh thành công cho từng tệp nội dung bắt buộc.
- [ ] Fingerprint public key được xác thực qua kênh publisher đáng tin cậy.
- [ ] Consumer Maven resolve, compile và test thành công từ repository công khai.
- [ ] Consumer Gradle resolve đúng variant, compile và test thành công.
- [ ] Báo cáo lưu deployment ID, checksum, fingerprint và kết quả kiểm tra.

## 16. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — kiểm tra một release đã publish

Chọn một GAV có thể truy cập trên Maven Central. Tạo URL version directory, tải POM, JAR, Sources JAR, Javadoc JAR, checksum và chữ ký. Lập bảng xác nhận HTTP status và sự hiện diện của từng tệp.

### Bài 2 — kiểm tra nội dung archive

Dùng jar tf liệt kê JAR chính, Sources JAR và Javadoc JAR. Chọn một class API công khai, xác nhận class có trong binary, source tương ứng có trong Sources JAR và trang API có trong Javadoc JAR. Kiểm tra một resource quan trọng và Java bytecode target.

### Bài 3 — kiểm tra metadata và tính toàn vẹn

Đọc POM, ghi lại GAV, license, SCM và dependency tree. Tính SHA-256 cho JAR, so sánh checksum đã publish, sau đó chạy GPG verify với public key và đối chiếu fingerprint.

### Bài 4 — thử consumer độc lập

Tạo project Maven và Gradle riêng, chỉ khai báo dependency GAV của release. Dùng Maven local repository và Gradle user home tạm để resolve từ Central. Chạy compile/test và ghi lại dependency tree/variant được chọn.

### Bài 5 — phân tích lỗi hậu phát hành

Một release có POM và JAR truy cập được, nhưng Sources JAR trả 404 và Javadoc JAR rỗng. Hãy xác định bằng chứng cần thu thập, cấu hình build có thể gây lỗi và kế hoạch phát hành version mới mà không sửa version đã công bố.

### Câu hỏi tự đánh giá

1. Maven repository layout tạo path từ groupId, artifactId và version như thế nào?
2. Vì sao HTTP 200 chưa đủ chứng minh nội dung artifact đúng?
3. POM giúp consumer xác định dependency như thế nào?
4. Sources JAR và Javadoc JAR có vai trò gì sau khi publish?
5. Vì sao phải xác minh fingerprint ngoài việc nhận được thông báo Good signature?
6. Checksum khác chữ ký số ở mục đích và mức độ tin cậy ra sao?
7. Khi nào cần kiểm tra file Gradle Module Metadata .module?
8. Vì sao phải thử Maven và Gradle consumer trong môi trường sạch?
9. Phân biệt propagation delay với lỗi publication bằng những bằng chứng nào?
10. Vì sao không thể ghi đè một release đã publish trên Maven Central?

Kiểm chứng sau xuất bản khép lại vòng đời phát hành: publisher xác nhận đúng tệp, metadata và chữ ký mà consumer thực sự nhận được, đồng thời lưu bằng chứng đủ để truy vết và xử lý sự cố nếu có.

## 17. Tài liệu tham khảo chính thức

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): yêu cầu Sources/Javadoc JAR, checksum và chữ ký cho các tệp được publish.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): cách plugin tạo bundle/checksum và chờ trạng thái publish.
- [Sonatype — Publishing By Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven repository layout và cấu trúc bundle.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): quy tắc group path, artifactId, version, classifier, checksum và chữ ký .asc.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories và cách Maven resolve artifact.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): repository, dependency metadata và checksum policy.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): tính bất biến của component đã publish và dữ liệu bảo mật trong Central Repository.

Yêu cầu repository và công cụ có thể thay đổi. Khi kiểm tra release thực tế, đối chiếu tài liệu Sonatype hiện hành và giữ lại URL, checksum, fingerprint cùng kết quả consumer test của đúng version đã phát hành.
