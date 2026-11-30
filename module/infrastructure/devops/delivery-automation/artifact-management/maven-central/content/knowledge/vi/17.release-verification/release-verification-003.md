# Tải artifact từ đúng kho bằng tọa độ đầy đủ

Khi tích hợp một thư viện JVM, biết tên file hoặc tìm thấy một trang kết quả tìm kiếm chưa đủ để tải đúng artifact. Cần xác định **repository nguồn**, **tọa độ Maven**, **classifier** (nếu có) và **extension** của file cần dùng. Từ các thông tin đó, Maven, Gradle hoặc HTTP client mới có thể lấy đúng phiên bản từ đúng kho.

Bài học hướng dẫn chuyển tọa độ thành đường dẫn Maven Repository Layout, tải trực tiếp từ Maven Central, khai báo dependency bằng Maven/Gradle, phân biệt Central với kho nội bộ hoặc mirror, và kiểm chứng file sau khi tải.

## 1. Repository và tọa độ trả lời hai câu hỏi khác nhau

Một artifact Maven được định danh bằng tọa độ, thường viết tắt là GAV:

- **groupId**: nhóm dự án hoặc namespace, thường dựa trên domain ngược.
- **artifactId**: tên module/thư viện.
- **version**: phiên bản cụ thể.

Ví dụ:

```text
org.slf4j:slf4j-api:2.0.16
```

Tọa độ này xác định module và phiên bản. Nó **không tự xác định repository** mà client phải truy cập. Cùng một GAV có thể tồn tại trong hai repository khác nhau; nếu nội dung ở hai nơi khác nhau, build có thể nhận nhầm artifact mà không nhận ra. Maven mô tả GAV là duy nhất trong phạm vi một repository, không phải định danh toàn cục cho mọi kho.

| Thông tin | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Repository URL | Tải file từ kho nào? | `https://repo.maven.apache.org/maven2` |
| groupId | Artifact thuộc nhóm/namespace nào? | `org.slf4j` |
| artifactId | Module nào? | `slf4j-api` |
| version | Phiên bản nào? | `2.0.16` |
| classifier | Biến thể nào? | `sources`, `javadoc`, `tests` |
| extension | Định dạng file nào? | `jar`, `pom`, `zip`, `tar.gz` |

Một project có thể phát hành nhiều file cho cùng GAV: POM, binary JAR, sources JAR, Javadoc JAR hoặc archive khác. Classifier và extension giúp phân biệt các file đó.

## 2. Chọn đúng repository nguồn

Với thư viện công khai đã phát hành trên Maven Central, hai endpoint HTTPS chính thức thường dùng là:

- `https://repo.maven.apache.org/maven2`
- `https://repo1.maven.org/maven2`

Đây là endpoint phân phối artifact. Trang tìm kiếm và chi tiết component tại `https://central.sonatype.com` giúp tra cứu metadata, nhưng không phải base URL để ghép đường dẫn Maven Repository Layout.

Central không còn hỗ trợ tải qua HTTP thường. Hãy dùng HTTPS và một trong hai hostname chính thức ở trên.

### Maven Central có phải lúc nào cũng là nguồn tải?

Không. Một tổ chức có thể dùng repository manager như Nexus Repository hoặc Artifactory để proxy/cache Maven Central, đồng thời lưu artifact nội bộ. Khi đó, build tải từ URL của repository manager; repository manager mới chuyển tiếp yêu cầu tới Central hoặc kho upstream phù hợp.

| Trường hợp | Repository cần dùng |
| --- | --- |
| Thư viện công khai trên Central | Maven Central |
| Artifact nội bộ của công ty | Repository nội bộ đã được cấp quyền |
| Thư viện vendor chỉ phát hành trên kho riêng | URL repository do vendor công bố |
| Build công ty cấu hình proxy/mirror | Mirror hoặc repository manager được tổ chức chỉ định |
| Artifact đã tải trong Maven local/Gradle cache | Bản cache trên máy; chưa chứng minh được lần tải hiện tại đến từ repository nào |

Không nên tự thêm repository không rõ nguồn gốc chỉ vì URL Central trả lỗi. Trước tiên xác định artifact có phải public release không, sau đó kiểm tra mirror/proxy đang được cấu hình.

### Kiểm tra mirror trong Maven

Maven truy cập Central theo mặc định. Tuy nhiên, file `settings.xml` có thể thay Central bằng một mirror qua `mirrorOf`:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven-proxy</id>
      <name>Company Maven proxy</name>
      <url>https://repo.example.com/repository/maven-public</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Trong ví dụ, build khai báo dependency bình thường nhưng request Central được chuyển sang URL proxy của công ty. Vì vậy, khi cần kiểm tra file trực tiếp từ Central, hãy dùng URL Central bằng HTTP client hoặc kiểm tra cấu hình mirror để biết build thực sự đi qua đâu.

Không chia sẻ file settings có thông tin đăng nhập ra ngoài tổ chức. Credential của repository nội bộ cần được giữ trong cấu hình bảo mật hoặc secret manager.

### Kiểm tra repository trong Gradle

Gradle tìm dependency theo thứ tự các repository được khai báo. Khi tìm thấy metadata của một module ở một repository, Gradle lấy các artifact của module đó từ chính repository đã cung cấp metadata. Vì vậy, thứ tự và bộ lọc nội dung có ý nghĩa đối với tính đúng đắn và bảo mật.

Ví dụ cấu hình Central:

```kotlin
repositories {
    mavenCentral()
}
```

Nếu có cả kho nội bộ và Central, hãy giới hạn group mà kho nội bộ được phép phục vụ:

```kotlin
repositories {
    maven {
        url = uri("https://repo.example.com/repository/releases")
        content {
            includeGroup("com.example")
        }
    }

    mavenCentral()
}
```

Bộ lọc giúp dependency thuộc namespace nội bộ chỉ được truy vấn ở kho nội bộ, giảm nguy cơ dependency confusion và tránh gửi tên package riêng tư tới repository công khai. Không thêm nhiều repository tùy tiện rồi giả định Gradle sẽ tự chọn file đúng.

## 3. Chuyển GAV thành đường dẫn tải

Maven Repository Layout quy định cách chuyển tọa độ thành đường dẫn:

```text
repository-root/
  groupId (thay dấu chấm bằng dấu /)/
    artifactId/
      version/
        artifactId-version.extension
```

Nếu artifact có classifier, tên file có dạng:

```text
artifactId-version-classifier.extension
```

Ví dụ với GAV `org.slf4j:slf4j-api:2.0.16`:

- `groupId` = `org.slf4j` → thư mục `org/slf4j`.
- `artifactId` = `slf4j-api`.
- `version` = `2.0.16`.
- Artifact JAR chính có extension `jar` và không có classifier.

Đường dẫn đầy đủ:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
```

Các file cùng phiên bản có thể gồm:

| Nội dung | Tên file |
| --- | --- |
| Maven POM | `slf4j-api-2.0.16.pom` |
| Binary JAR | `slf4j-api-2.0.16.jar` |
| Source JAR | `slf4j-api-2.0.16-sources.jar` |
| Javadoc JAR | `slf4j-api-2.0.16-javadoc.jar` |
| Chữ ký detached của JAR | `slf4j-api-2.0.16.jar.asc` |
| Checksum SHA-1 nếu repository cung cấp | `slf4j-api-2.0.16.jar.sha1` |

Sources và Javadoc chỉ tải được nếu publisher đã phát hành các classifier tương ứng. Không phải mọi artifact đều có mọi classifier.

### Classifier và extension không giống nhau

- Classifier phân biệt biến thể của cùng artifact, ví dụ `sources`, `javadoc` hoặc `tests`.
- Extension cho biết định dạng file, ví dụ `jar`, `pom`, `zip` hoặc `tar.gz`.

Ví dụ `org.example:tool:1.0.0:bin:zip` có thể tương ứng với file `tool-1.0.0-bin.zip`. Khi dependency dùng file có classifier hoặc extension đặc biệt, cần biết đúng cả hai thông tin. Maven dependency có phần tử `type` và `classifier`; `type` được ánh xạ qua artifact handler sang extension và đôi khi classifier mặc định.

### Tọa độ chính xác giúp tránh tải nhầm

Các lỗi thường gặp khi tự ghép URL:

- Giữ dấu chấm trong groupId thay vì đổi thành thư mục con.
- Bỏ sót một đoạn namespace, ví dụ dùng `org/slf4j-api` thay vì `org/slf4j`.
- Đặt sai artifactId hoặc chữ hoa/thường.
- Dùng phiên bản theo trí nhớ thay vì version cụ thể.
- Quên classifier `sources` hoặc `javadoc`.
- Dùng extension `jar` cho artifact thực tế là `pom` hoặc `zip`.
- Nhầm tên file POM với tên file binary.

Maven Repository Layout không yêu cầu server hiển thị danh sách thư mục qua HTTP. Client truy cập trực tiếp đường dẫn file theo tọa độ; do đó URL thư mục không nhất thiết trả về trang liệt kê.

## 4. Tải trực tiếp artifact từ Maven Central

Khi đã biết repository, GAV, classifier và extension, có thể tải bằng trình duyệt, `curl` hoặc `wget`.

Ví dụ tải POM, JAR chính và source JAR:

```bash
BASE="https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16"

curl --fail --location --show-error --output slf4j-api-2.0.16.pom "$BASE/slf4j-api-2.0.16.pom"
curl --fail --location --show-error --output slf4j-api-2.0.16.jar "$BASE/slf4j-api-2.0.16.jar"
curl --fail --location --show-error --output slf4j-api-2.0.16-sources.jar "$BASE/slf4j-api-2.0.16-sources.jar"
```

Các tùy chọn:

- `--fail`: trả mã lỗi khi HTTP status là lỗi thay vì lưu trang lỗi như thể đó là artifact.
- `--location`: đi theo redirect nếu repository trả chuyển hướng.
- `--show-error`: hiện thông báo lỗi để dễ chẩn đoán.
- `--output`: lưu nội dung vào tên file đã chọn.

Với PowerShell, có thể dùng:

```powershell
$base = "https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16"

Invoke-WebRequest "$base/slf4j-api-2.0.16.pom" -OutFile "slf4j-api-2.0.16.pom"
Invoke-WebRequest "$base/slf4j-api-2.0.16.jar" -OutFile "slf4j-api-2.0.16.jar"
```

Kiểm tra kích thước và loại file sau khi tải. File có đuôi .jar nhưng nội dung là HTML thông báo lỗi không phải JAR hợp lệ; `curl --fail` giúp tránh lưu response HTTP lỗi theo cách dễ gây nhầm lẫn.

### Tải classifier cụ thể

Ví dụ tải Javadoc JAR:

```bash
curl --fail --location --show-error --output slf4j-api-2.0.16-javadoc.jar "https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16-javadoc.jar"
```

Nếu nhận HTTP 404, có thể publisher không phát hành classifier đó hoặc tên classifier/extension bị sai. Hãy xem POM, tài liệu release và file đã công bố trước khi kết luận GAV chính không tồn tại.

## 5. Khai báo dependency bằng Maven

Maven có Central trong cấu hình mặc định, vì vậy dependency public thông thường không cần khai báo repository riêng.

```xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.app</groupId>
  <artifactId>payment-service</artifactId>
  <version>1.0.0</version>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>
  </dependencies>
</project>
```

Khi chạy:

```bash
mvn clean verify
```

Maven đọc tọa độ dependency, tìm artifact trong local repository trước, rồi truy cập remote repository khi cần. Các dependency bắc cầu được khai báo trong POM của thư viện cũng được giải quyết theo dependency graph.

### Tải một tọa độ cụ thể bằng dependency:get

Nếu chỉ muốn lấy một artifact để kiểm tra mà không thêm nó vào project, dùng Maven Dependency Plugin:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16 -Dtransitive=false
```

`-Dtransitive=false` yêu cầu chỉ lấy artifact được chỉ định, không tải toàn bộ dependency bắc cầu của nó. Cú pháp đầy đủ của tham số artifact có thể có dạng:

```text
groupId:artifactId:version:packaging:classifier
```

Ví dụ lấy source classifier:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16:jar:sources -Dtransitive=false
```

Nếu không chỉ định classifier, Maven lấy artifact chính theo packaging mặc định `jar`. Sau khi tải, file thường nằm trong Maven local repository theo cấu trúc groupId/artifactId/version.

### Kiểm tra Maven local repository

Maven local repository mặc định thường nằm tại:

- Linux/macOS: `~/.m2/repository`.
- Windows: `%USERPROFILE%\.m2\repository`.

Với ví dụ trên, đường dẫn dự kiến là:

```text
~/.m2/repository/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
```

Maven local repository là cache và nơi lưu artifact đã cài cục bộ. Việc file xuất hiện ở đây chưa chứng minh lần tải gần nhất lấy từ Central; nó có thể đã tồn tại từ lần build trước hoặc được cài bằng `mvn install`.

Để kiểm tra trong một local repository mới, có thể chỉ định đường dẫn riêng:

```bash
mvn -Dmaven.repo.local=./.m2-release-check dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16 -Dtransitive=false
```

Cách này hữu ích khi muốn tránh kết quả bị che bởi cache cũ. Plugin Maven cũng cần được tải vào local repository mới, vì vậy lần chạy đầu có thể tải thêm các plugin phụ thuộc.

## 6. Khai báo dependency bằng Gradle

Gradle dùng tọa độ dạng `group:name:version`. Với Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Với Groovy DSL:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation "org.slf4j:slf4j-api:2.0.16"
}
```

Gradle tải metadata của module, giải quyết dependency graph rồi lấy artifact phù hợp với configuration/variant được yêu cầu. Ví dụ `implementation` là dependency dùng cho compile/runtime của module; `testImplementation` dành cho test.

Kiểm tra dependency được chọn:

```bash
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Lệnh này cho biết version được chọn và lý do lựa chọn. Để buộc Gradle làm mới việc kiểm tra dependency từ repository:

```bash
./gradlew --refresh-dependencies compileJava
```

Task `compileJava` cần resolve classpath và lấy các JAR tương ứng. `--refresh-dependencies` yêu cầu Gradle làm mới thông tin dependency; không có nghĩa mọi file luôn phải tải lại nếu Gradle xác định nội dung từ cache vẫn còn hợp lệ.

### Classifier trong Gradle

Gradle hỗ trợ notation mở rộng có classifier và extension:

```text
group:name:version:classifier@extension
```

Ví dụ `org.slf4j:slf4j-api:2.0.16:sources@jar` biểu thị source JAR. Sources/Javadoc thường được IDE hoặc tooling tải riêng để hỗ trợ điều hướng mã nguồn; không nên khai báo source JAR như dependency compile/runtime của ứng dụng.

## 7. Tại sao phải phân biệt Central, mirror và cache?

Một build thành công có thể tải được artifact mà không truy cập trực tiếp Maven Central. Cần hiểu luồng truy cập thực tế:

```mermaid
flowchart TD
  A["Build yêu cầu GAV đầy đủ"] --> B{"Có trong local cache?"}
  B -->|"Có"| C["Dùng artifact đã cache"]
  B -->|"Không"| D["Đọc repository và mirror configuration"]
  D --> E{"Repository nguồn"}
  E -->|"Maven Central"| F["HTTPS Central endpoint"]
  E -->|"Mirror/proxy nội bộ"| G["Repository manager"]
  E -->|"Kho vendor/private"| H["Repository riêng"]
  F --> I["Tải metadata và artifact"]
  G --> I
  H --> I
  I --> J["Lưu cache và đưa vào build"]
```

### Maven mirror có thể thay endpoint mặc định

Nếu `settings.xml` cấu hình `mirrorOf=central`, Maven chuyển request Central qua URL mirror. Nếu mirror là proxy công ty, file có thể được lấy từ cache nội bộ hoặc từ upstream theo chính sách của repository manager.

### Gradle repository order có ý nghĩa

Gradle tìm repository theo thứ tự khai báo. Nếu metadata module được tìm thấy trong một repository, Gradle lấy các artifact của module từ repository đó. Điều này giúp tránh trộn POM từ kho này với JAR cùng tọa độ từ kho khác.

Khi có cả repository nội bộ và public, dùng content filtering để chỉ rõ group nào được phép xuất hiện ở kho nào. Nếu không, build có thể lộ tên dependency nội bộ ra public repository hoặc tải nhầm artifact cùng tọa độ từ nguồn kém tin cậy.

### Cache không phải bằng chứng nguồn gốc

Maven local và Gradle dependency cache giúp build nhanh, hỗ trợ offline, nhưng làm khó việc xác định file vừa tải từ repository nào. Khi điều tra lỗi nguồn artifact, hãy kiểm tra cấu hình repository và dùng cache sạch/refresh phù hợp thay vì chỉ thấy build thành công rồi kết luận Central đã được truy cập.

## 8. Kiểm chứng artifact sau khi tải

Sau khi tải file, kiểm tra ít nhất bốn điểm:

1. **Đúng đường dẫn:** repository base URL, groupId path, artifactId, version, classifier và extension khớp yêu cầu.
2. **Đúng metadata:** POM bên cạnh binary khai báo đúng GAV; dependency được giải quyết từ repository dự kiến.
3. **Đúng nội dung:** JAR có cấu trúc ZIP/JAR hợp lệ và chứa class/resource mong đợi.
4. **Đúng tính toàn vẹn/nguồn ký:** so sánh checksum nếu có và xác minh chữ ký OpenPGP bằng public key đã xác thực fingerprint.

Kiểm tra danh sách entry của JAR:

```bash
jar tf slf4j-api-2.0.16.jar
```

Đọc POM vừa tải để đối chiếu `groupId`, `artifactId`, `version`, packaging và dependency metadata. POM là metadata để Maven/Gradle giải quyết graph; binary JAR là nội dung class/resource được ứng dụng sử dụng.

### Kiểm tra checksum

Nếu repository cung cấp SHA-256 sidecar, có thể so sánh digest:

```bash
FILE="slf4j-api-2.0.16.jar"
BASE="https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16"

curl --fail --location --show-error --output "$FILE.sha256" "$BASE/$FILE.sha256"

EXPECTED="$(tr -d '[:space:]' < "$FILE.sha256")"
ACTUAL="$(sha256sum "$FILE" | awk '{print $1}')"

test "$EXPECTED" = "$ACTUAL"
```

SHA-256 sidecar có thể không được publisher hoặc repository cung cấp cho mọi artifact. Nếu không có, kiểm tra sidecar khác theo chính sách repository và ưu tiên xác minh chữ ký số. Checksum chỉ xác nhận file khớp với digest tham chiếu; nếu cả file và checksum cùng bị thay, phép so sánh vẫn có thể khớp.

### Xác minh chữ ký OpenPGP

Nếu có file `.asc`, lấy public key của publisher từ nguồn được dự án công bố, sau đó xác minh:

```bash
gpg --verify slf4j-api-2.0.16.jar.asc slf4j-api-2.0.16.jar
```

Thông báo chữ ký hợp lệ chỉ cho biết file khớp với khóa công khai được dùng. Cần kiểm tra fingerprint của khóa qua kênh độc lập đáng tin cậy trước khi kết luận khóa thuộc publisher chính thức. Không tin một khóa chỉ vì nó được tải từ keyserver.

## 9. Tra cứu component và tải file là hai thao tác riêng

Central Portal Search giúp tra cứu component theo tên, groupId, artifactId, version và thông tin chất lượng. Tuy nhiên, kết quả tìm kiếm không thay thế việc tải file từ repository endpoint theo Maven layout.

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Tìm component/version và xem metadata | Central Portal Search |
| Tải POM/JAR/source/Javadoc theo GAV | Maven Central repository URL |
| Xem dependency graph trong Maven | `mvn dependency:tree` |
| Xem dependency được chọn trong Gradle | `./gradlew dependencyInsight` |
| Xem repository Maven build phụ thuộc | `mvn dependency:list-repositories` hoặc kiểm tra settings/mirrors |
| Xem module được resolve từ repository nào trong Gradle | Build scan/log resolution và cấu hình repository |

Sonatype cho biết search index tại Central Portal thường cập nhật trong vài phút sau khi publish. Tuy vậy, full Lucene repository index tại `/maven2/.index/` có chu kỳ rebuild riêng và không phản ánh release theo thời gian thực. Nếu vừa publish xong, hãy thử URL artifact trực tiếp theo GAV và kiểm tra trạng thái deployment trước khi kết luận component bị thiếu.

## 10. Lỗi thường gặp khi tải artifact

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| HTTP 404 | Sai groupId path, artifactId, version, classifier hoặc extension; artifact chưa có ở repository đó | Tạo lại URL từ tọa độ đầy đủ, kiểm tra POM và trang component |
| HTTP 403 | URL/hostname TLS không được hỗ trợ, proxy policy hoặc quyền truy cập kho riêng | Dùng endpoint HTTPS chính thức; kiểm tra proxy và quyền |
| HTTP 429 | Tải lặp quá mức, nhiều CI job dùng chung egress hoặc cache chưa được cấu hình | Dùng repository manager/cache, giảm tải lặp và xem hướng dẫn rate limit |
| HTTP 5xx/timeout | CDN, mạng, proxy hoặc repository manager tạm thời lỗi | Thử lại có backoff; kiểm tra endpoint và log proxy |
| File tải về là HTML | Client lưu trang lỗi thay vì dừng theo HTTP status | Dùng `curl --fail`, kiểm tra status và nội dung response |
| Maven build lấy artifact khác Central | `settings.xml` có mirror hoặc POM khai báo repository khác | Kiểm tra `mirrorOf`, repository ID và URL thực tế |
| Gradle lấy artifact từ kho không mong muốn | Repository order, metadata hoặc content filter không phù hợp | Kiểm tra thứ tự repository và thêm content filtering |
| Build thành công nhưng file local cũ | Maven/Gradle cache đã chứa artifact | Dùng local repository sạch hoặc `--refresh-dependencies` phù hợp |
| Không tìm thấy sources/Javadoc | Publisher chưa phát hành classifier tương ứng hoặc sai tên classifier | Kiểm tra tên file classifier; không mặc định mọi module đều có |
| POM tải được nhưng JAR 404 | Component chỉ có packaging POM hoặc binary không được phát hành ở extension dự kiến | Đọc POM và xác nhận loại artifact |
| Search chưa hiển thị release mới | Search indexing chưa cập nhật | Kiểm tra deployment state và thử URL repository trực tiếp sau một khoảng chờ hợp lý |
| Hai repository có cùng GAV nhưng nội dung khác | Cùng tọa độ được publish ở nhiều nguồn | Chốt repository tin cậy, kiểm tra checksum/chữ ký và loại bỏ nguồn trùng không kiểm soát |

Nếu gặp lỗi 429, không nên tăng số lần retry liên tục. Maven Central khuyến nghị cache dependency qua repository manager hoặc hạ tầng lưu trữ phù hợp thay vì tải lại cùng artifact từ nhiều job.

## 11. Quy trình thực hành từ GAV đến file đã xác minh

Giả sử ứng dụng cần dùng `org.slf4j:slf4j-api:2.0.16` từ Maven Central.

1. **Xác định repository:** chọn endpoint HTTPS chính thức `https://repo.maven.apache.org/maven2`.
2. **Kiểm tra tọa độ:** xác nhận `org.slf4j`, `slf4j-api`, `2.0.16`.
3. **Tạo group path:** đổi `org.slf4j` thành `org/slf4j`.
4. **Xác định file:** chọn `slf4j-api-2.0.16.jar`; nếu cần source thì dùng classifier `sources`.
5. **Tải POM và binary:** dùng URL đầy đủ, bật kiểm tra HTTP lỗi.
6. **Kiểm tra nội dung:** đọc POM, liệt kê JAR entries và đối chiếu GAV.
7. **Kiểm tra integrity:** so sánh checksum được cung cấp; xác minh `.asc` nếu có.
8. **Thử qua build tool:** khai báo dependency Maven/Gradle và build trong môi trường cache sạch nếu cần kiểm chứng nguồn.
9. **Ghi lại nguồn:** lưu repository URL, GAV, classifier/extension, checksum và kết quả kiểm chứng trong hồ sơ release.

Sơ đồ:

```mermaid
flowchart TD
  A["Nhận GAV đầy đủ"] --> B["Chọn repository tin cậy"]
  B --> C["Ánh xạ groupId thành đường dẫn"]
  C --> D["Thêm artifactId và version"]
  D --> E["Chọn classifier và extension"]
  E --> F["Tạo URL file chính xác"]
  F --> G["Tải POM và artifact qua HTTPS"]
  G --> H["Đối chiếu GAV và nội dung"]
  H --> I["Kiểm tra checksum/chữ ký"]
  I --> J["Dùng dependency trong Maven hoặc Gradle"]
```

## 12. Bài tập tình huống có đáp án

**Tình huống A.** Một nhóm cần tải `org.slf4j:slf4j-api:2.0.16`. URL nào thể hiện đúng Maven layout cho JAR chính?

**Đáp án:** `https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar`. `groupId` đổi dấu chấm thành dấu `/`, tiếp theo là `artifactId`, `version`, rồi tên file `artifactId-version.jar`.

**Tình huống B.** Nhóm dùng URL Central trực tiếp nhưng Maven build lại tải qua `repo.example.com`. Vì sao?

**Đáp án:** `settings.xml` có thể cấu hình mirror với `mirrorOf=central`, hoặc môi trường build được cấu hình repository manager. Maven dùng URL mirror thay cho Central mặc định. Kiểm tra mirror và repository ID trong settings.

**Tình huống C.** Gradle có hai repository: kho nội bộ và Maven Central. Một dependency cùng GAV có ở cả hai nơi nhưng binary khác nhau. Điều gì có thể xảy ra?

**Đáp án:** Thứ tự repository và nơi Gradle tìm thấy metadata ảnh hưởng nguồn tải. Khi metadata đã được chọn từ một repository, Gradle lấy artifact của module từ cùng repository đó. Hãy lọc group theo repository và không để cùng tọa độ có nội dung khác nhau ở nhiều nguồn.

**Tình huống D.** `mvn dependency:get` thành công nhưng người kiểm thử muốn chứng minh file được tải trực tiếp từ Central trong lần chạy này. Vì sao chỉ kiểm tra `~/.m2/repository` chưa đủ?

**Đáp án:** Maven local repository là cache và có thể đã chứa artifact từ trước hoặc do `mvn install` cài vào. Dùng local repository tạm mới, kiểm tra mirror settings và log repository nguồn để chứng minh luồng tải.

**Tình huống E.** URL JAR chính trả 200 nhưng URL `-sources.jar` trả 404. Có thể kết luận GAV không tồn tại không?

**Đáp án:** Không. Binary chính có thể được publish trong khi publisher không phát hành source classifier, hoặc classifier được đặt tên khác. Kiểm tra POM và metadata phát hành, rồi chỉ tải classifier đã được công bố.

**Tình huống F.** Checksum SHA-256 tải về khớp với JAR. Có thể kết luận file do publisher chính thức ký không?

**Đáp án:** Chưa. Checksum chứng minh byte khớp với digest tham chiếu. Muốn xác minh nguồn ký, cần kiểm tra chữ ký `.asc` bằng public key và đối chiếu fingerprint với kênh tin cậy độc lập.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — How to Consume Central](https://central.sonatype.org/consume/): endpoint HTTPS chính thức và hướng dẫn tiêu thụ Maven Central.
- [Sonatype — Consume Central with Apache Maven](https://central.sonatype.org/consume/consume-apache-maven/): Maven truy cập Central mặc định và cấu hình HTTPS.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): quy tắc ánh xạ groupId, artifactId, version, classifier và extension thành đường dẫn.
- [Apache Maven — Artifacts](https://maven.apache.org/repositories/artifacts.html): GAV, classifier, extension và phạm vi duy nhất của tọa độ trong repository.
- [Apache Maven — Dependency Plugin: dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): tải artifact theo tọa độ và classifier.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings): cấu hình mirror trong `settings.xml`.
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html): khai báo module dependency theo group/name/version.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): thứ tự repository và cách Gradle chọn nguồn artifact.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): content filtering và rủi ro dependency confusion.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache artifact và checksum trong quá trình resolve.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): artifact đã publish không thể sửa hoặc xóa.
- [Sonatype — 429 Too Many Requests](https://central.sonatype.org/faq/429-error/): xử lý giới hạn tải và sử dụng cache/repository manager.

Tải đúng artifact đòi hỏi xác định đồng thời repository và tọa độ đầy đủ. Hãy dùng Maven layout để tạo URL chính xác, kiểm tra mirror/proxy và cache của build tool, rồi xác minh POM, nội dung binary, checksum và chữ ký trước khi đưa artifact vào quy trình phát triển.

