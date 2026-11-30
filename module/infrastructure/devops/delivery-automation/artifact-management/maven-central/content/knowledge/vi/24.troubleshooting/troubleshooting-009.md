# Chẩn đoán artifact chưa tải được bằng cách phân biệt kho, cache và chỉ mục tìm kiếm

## 1. Ba lớp cần kiểm tra riêng

Khi một thư viện vừa được phát hành nhưng Maven, Gradle hoặc IDE chưa tìm thấy, nguyên nhân thường nằm ở một trong ba lớp:

1. **Repository chưa có artifact hoặc artifact chưa được publish:** deployment còn đang validation, sai GAV, sai đường dẫn file, thiếu classifier hoặc publisher chưa đưa đúng deployment lên Maven Central.
2. **Build client đang resolve qua repository khác hoặc dùng cache cũ:** Maven mirror, Nexus/Artifactory proxy, local repository, Gradle metadata cache, offline mode hoặc cache của CI có thể làm client nhìn thấy trạng thái khác với repository công khai.
3. **Chỉ mục tìm kiếm chưa cập nhật:** artifact đã tải được từ Maven Central nhưng Central Search, IDE autocomplete hoặc Lucene index chưa hiển thị kết quả.

Ba lớp này độc lập. Search không tìm thấy chưa chứng minh artifact không tồn tại; build không resolve được cũng chưa chứng minh Maven Central chưa nhận artifact. Chẩn đoán hiệu quả bắt đầu bằng cách kiểm tra trạng thái publish, sau đó thử URL Maven repository chính xác, rồi mới kiểm tra cache và search index.

Sau bài học, người học có thể xác định trạng thái deployment, tạo URL chính xác từ GAV, phân biệt lỗi repository/cache/search, dùng HTTP/Maven/Gradle để kiểm tra độc lập, làm mới cache có kiểm soát và ghi nhận bằng chứng để chuyển sự cố.

## 2. Bắt đầu từ trạng thái publish trên Central Publisher Portal

Nếu thư viện được phát hành qua Central Publisher Portal, mở Deployments và tìm deployment theo tên hoặc deployment ID. Trạng thái cho biết quy trình đã đi đến đâu:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| PENDING | Deployment đang chờ xử lý | Chờ và kiểm tra lại trạng thái |
| VALIDATING | Portal đang kiểm tra bundle | Chờ validation hoàn tất; xem lỗi nếu chuyển FAILED |
| VALIDATED | Bundle đã qua validation nhưng chưa được publish | Người có quyền cần publish deployment |
| PUBLISHING | Portal đang đưa nội dung lên Maven Central | Chờ đến PUBLISHED |
| PUBLISHED | Deployment đã được tải lên Maven Central thành công | Kiểm tra URL artifact trực tiếp |
| FAILED | Deployment gặp lỗi | Đọc errors, sửa bundle hoặc cấu hình rồi tạo deployment phù hợp |

VALIDATED không đồng nghĩa artifact đã có thể được consumer tải từ Maven Central. Nếu publisher chọn kiểu user-managed, deployment còn phải được publish. PUBLISHING cũng chưa phải trạng thái cuối. Chỉ khi trạng thái là PUBLISHED mới chuyển sang kiểm tra repository công khai. [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

Nếu deployment không xuất hiện trong Portal, kiểm tra đúng account/namespace, xác nhận pipeline upload đúng endpoint và nhận deployment ID. Một số Maven-like API cần bước transfer thủ công. Nếu request upload timeout, tìm deployment hiện có trước khi retry để tránh tạo bản trùng.

Portal dọn các deployment record cũ hơn 90 ngày. Khi cần audit release cũ, dùng deployment ID đã lưu trong release record hoặc liên hệ Central Support; không suy ra artifact đã bị xóa khỏi Maven Central chỉ vì deployment record không còn hiển thị. [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/).

## 3. Tạo URL artifact từ tọa độ Maven

### 3.1. Chuyển GAV thành repository path

Maven repository dùng layout:

```text
<repository-root>/<groupId-as-path>/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
```

- groupId: thay dấu chấm bằng dấu gạch chéo.
- artifactId: giữ nguyên tên artifact.
- version: dùng version đã publish.
- classifier: phần tùy chọn như sources hoặc javadoc.
- extension: loại file như pom, jar, war hoặc định dạng khác.

Ví dụ với tọa độ com.example:report-core:1.4.0:

```text
POM:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom

JAR:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.jar

Sources:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-sources.jar

Javadoc:
https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0-javadoc.jar
```

Các URL trên là ví dụ. Artifact thực tế có thể không publish Sources/Javadoc hoặc có extension/classifier khác. Không mặc định mọi GAV đều phải có đủ bốn file.

### 3.2. Kiểm tra POM và binary riêng

POM có thể tồn tại nhưng JAR không có nếu project chỉ publish POM packaging (parent POM/BOM), packaging khác jar, consumer yêu cầu classifier chưa publish, hoặc publisher upload thiếu file.

Kiểm tra POM để xác nhận GAV, packaging và dependency; sau đó kiểm tra đúng binary/classifier consumer yêu cầu. Maven repository qua HTTP không bắt buộc cung cấp directory listing. Không dùng việc mở URL thư mục version trong browser để kết luận thư mục rỗng; hãy yêu cầu đúng tên file. [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html).

### 3.3. SNAPSHOT dùng repository riêng

Không kiểm tra version -SNAPSHOT như một release trên Maven Central. SNAPSHOT thường được publish tới repository snapshot đã cấu hình riêng. Metadata maven-metadata.xml xác định timestamped snapshot hiện hành; tên file vật lý có thể có timestamp/build number.

Nếu consumer yêu cầu 1.4.0-SNAPSHOT, xác nhận repository snapshots được khai báo và bật snapshots. Đường dẫn release .../1.4.0/... không thể dùng để kiểm tra version SNAPSHOT.

## 4. Kiểm tra repository công khai bằng HTTP

### 4.1. Dùng HEAD và GET

Repository Maven Central công khai có root:

```text
https://repo.maven.apache.org/maven2/
```

Dùng curl --head để xem HTTP status và headers mà không tải toàn bộ JAR:

```bash
curl --head --location --show-error \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

Nếu cần xác nhận byte thực tế, tải file:

```bash
curl --fail --location --show-error \
  --output report-core-1.4.0.pom \
  https://repo.maven.apache.org/maven2/com/example/report-core/1.4.0/report-core-1.4.0.pom
```

HEAD là bước kiểm tra nhanh; GET xác nhận nội dung có thể tải. Một số proxy/gateway xử lý hai method khác nhau, vì vậy nếu HEAD trả kết quả bất thường hãy thử GET.

### 4.2. Kiểm tra nhiều file

Ví dụ Bash:

```bash
BASE="https://repo.maven.apache.org/maven2"
GROUP_PATH="com/example"
ARTIFACT="report-core"
VERSION="1.4.0"

for FILE in \
  "$ARTIFACT-$VERSION.pom" \
  "$ARTIFACT-$VERSION.jar" \
  "$ARTIFACT-$VERSION-sources.jar" \
  "$ARTIFACT-$VERSION-javadoc.jar"
do
  printf '%s ' "$FILE"
  curl --silent --output /dev/null --write-out '%{http_code}\n' \
    --head "$BASE/$GROUP_PATH/$ARTIFACT/$VERSION/$FILE"
done
```

Ví dụ PowerShell:

```powershell
$base = "https://repo.maven.apache.org/maven2"
$files = @("report-core-1.4.0.pom", "report-core-1.4.0.jar", "report-core-1.4.0-sources.jar")
foreach ($file in $files) {
  $uri = "$base/com/example/report-core/1.4.0/$file"
  try {
    $response = Invoke-WebRequest -Method Head -Uri $uri
    "$file $([int]$response.StatusCode)"
  }
  catch {
    $status = $_.Exception.Response.StatusCode.value__
    "$file $status"
  }
}
```

Nếu POM trả 200 còn JAR trả 404, kiểm tra packaging và tên artifact. Nếu file chính trả 200 nhưng Sources/Javadoc 404, xác nhận publisher có tạo và attach các classifier đó hay không.

## 5. Đọc HTTP status đúng cách

| HTTP/kết quả | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| 200 | File có thể truy cập ở URL đó | Tải file và kiểm tra nội dung/hash nếu cần |
| 301/302 | Repository hoặc gateway redirect | Theo redirect; xác nhận URL cuối cùng vẫn là nguồn mong đợi |
| 404 | Không tìm thấy file tại path đã hỏi | Kiểm tra GAV, classifier, extension, trạng thái publish và repository |
| 401 | Endpoint yêu cầu xác thực hoặc credential không hợp lệ | Kiểm tra có đang gọi private repository/Portal API thay vì Central public không |
| 403 | Bị từ chối quyền hoặc policy | Kiểm tra token, namespace, IP allowlist, proxy hoặc repository policy |
| 429 | Request vượt giới hạn/tần suất | Giảm polling, dùng cache hoặc repository manager nội bộ |
| 5xx | Lỗi tạm thời từ server/gateway/proxy | Thử lại có backoff, đối chiếu status và log proxy |
| DNS/TLS/connect timeout | Không kết nối được tới host | Kiểm tra DNS, proxy, firewall, certificate và egress |

Đừng kết luận mọi HTTP 404 đều là lỗi publish. Consumer có thể yêu cầu sai classifier/version trong khi artifact chính đã tồn tại. HTTP 200 trên URL proxy nội bộ chỉ chứng minh proxy trả file; nếu nghi ngờ nội dung stale, so sánh với URL Maven Central công khai.

## 6. Phân biệt Maven Central repository với chỉ mục tìm kiếm

### 6.1. Repository và Search là hai hệ thống khác nhau

Maven/Gradle resolve dependency bằng cách yêu cầu POM, metadata và artifact theo repository layout. Central Search tìm component bằng một chỉ mục được cập nhật riêng.

Do đó có thể xảy ra:

- Artifact tải được bằng URL chính xác nhưng chưa xuất hiện trong kết quả search.
- Search hiển thị component nhưng một classifier hoặc file cụ thể không tồn tại.
- IDE autocomplete chưa thấy artifact dù Maven/Gradle đã resolve được.
- Full Lucene index của IDE chưa được cập nhật dù Central Search đã thấy component.

Central Search thường cập nhật trong vòng vài phút sau khi component được publish. Full Maven Central Lucene index tải về cho IDE/tool offline được cập nhật theo chu kỳ khoảng hai tuần, không phản ánh component mới theo thời gian thực. Search index cũ không phải bằng chứng artifact bị thiếu. [Sonatype — What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) và [Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

### 6.2. Thứ tự kiểm tra

Khi artifact không xuất hiện trong search:

1. Kiểm tra deployment đã PUBLISHED chưa.
2. Thử GET URL POM/JAR chính xác từ repo.maven.apache.org.
3. Nếu GET thành công, dùng GAV trực tiếp trong Maven/Gradle để thử resolve.
4. Nếu build resolve được nhưng search chưa thấy, chờ chỉ mục cập nhật hoặc kiểm tra lại bằng Central Search.
5. Nếu IDE không gợi ý artifact, refresh index của IDE; không cần sửa dependency repository nếu build tool đã resolve được.

Không dùng Central Search làm health check duy nhất cho Maven Central repository.

### 6.3. Search result không thay thế kiểm tra classifier

Search thường trình bày component theo tọa độ GAV. Nó không đảm bảo mọi file phụ trợ đã được publish. Khi consumer báo thiếu sources, javadoc, native classifier hoặc extension cụ thể, hãy kiểm tra URL file chính xác.

## 7. Chẩn đoán Maven local repository và cache

### 7.1. Xác định local repository

Maven lưu artifact đã tải trong local repository, mặc định:

```text
Linux/macOS: ~/.m2/repository
Windows:     %USERPROFILE%\.m2\repository
```

Đường dẫn có thể bị đổi bằng settings.xml hoặc -Dmaven.repo.local. CI có thể cache thư mục này giữa nhiều job.

### 7.2. Làm mới kiểm tra remote

Dùng -U để yêu cầu Maven kiểm tra lại remote repository đối với release bị thiếu và snapshot được cập nhật:

```bash
mvn -U dependency:get \
  -Dartifact=com.example:report-core:1.4.0 \
  -Dtransitive=false
```

Nếu cần kiểm tra trong local repository sạch mà không ảnh hưởng cache hiện tại:

```bash
mvn -U \
  -Dmaven.repo.local=target/diagnostic-m2 \
  dependency:get \
  -Dartifact=com.example:report-core:1.4.0 \
  -Dtransitive=false
```

Lệnh thứ hai dùng local repository riêng cho lần chẩn đoán. Nếu resolve thành công ở đây nhưng thất bại với local repository mặc định, vấn đề có thể nằm ở cache cục bộ hoặc cấu hình repository khác nhau.

-U không có nghĩa luôn tải lại mọi byte của mọi release đã có. Nó yêu cầu cập nhật kiểm tra phù hợp; nếu artifact release đã có trong local repository, không nên mặc định rằng -U sẽ thay thế nó trong mọi tình huống.

### 7.3. Kiểm tra marker lỗi cached

Khi Maven từng nhận 404 cho artifact, Resolver có thể ghi marker .lastUpdated bên cạnh artifact path. Build sau có thể không hỏi remote lại cho tới khi update policy cho phép hoặc có yêu cầu cập nhật.

Kiểm tra đúng tọa độ dưới .m2/repository, sau đó thử -U hoặc một local repository chẩn đoán mới. Nếu xác nhận cache của đúng tọa độ bị lỗi, chỉ xử lý thư mục của artifact/version đó sau khi kiểm tra đường dẫn; không xóa toàn bộ .m2/repository như bước đầu tiên.

### 7.4. Kiểm tra repository và mirror hiệu lực

Maven có thể không hỏi Maven Central trực tiếp. settings.xml có thể định nghĩa mirror như mirrorOf=*, profile có thể bổ sung repository, và CI có thể inject settings khác developer local.

Chạy:

```bash
mvn help:effective-settings
mvn help:effective-pom
mvn dependency:tree -Dverbose
```

Kiểm tra mirror URL, repository ID, profile được kích hoạt và dependency version. Khi chia sẻ output, loại bỏ username, password, token và thông tin nội bộ nhạy cảm.

Nếu build dùng Nexus/Artifactory nội bộ:

1. Thử URL Maven Central công khai bằng curl.
2. Thử URL repository manager nội bộ.
3. So sánh status và checksum của cùng file.
4. Kiểm tra cache/proxy log của repository manager.
5. Kiểm tra mirror policy có chặn groupId hoặc release version không.

Nếu URL công khai trả 200 nhưng mirror nội bộ trả 404, lỗi nằm ở mirror/cache/routing chứ không phải Central Search.

## 8. Chẩn đoán Gradle dependency cache

### 8.1. Kiểm tra repository declaration

Đảm bảo project khai báo repository phù hợp:

```kotlin
repositories {
    mavenCentral()
}
```

Nếu dùng repository nội bộ hoặc private repository, kiểm tra đúng URL và credentials. Gradle có cache metadata riêng theo repository; cùng một tọa độ được hỏi qua repository URL khác có thể tạo kết quả resolution khác.

### 8.2. Xem dependency được resolve từ đâu

Dùng:

```bash
./gradlew dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Kết hợp log chi tiết hơn khi cần:

```bash
./gradlew --info dependencies
```

Kiểm tra version thực tế, configuration, repository được truy cập và lỗi HTTP trong log. Không bật debug logging hoặc chia sẻ log thô nếu có nguy cơ lộ credentials.

### 8.3. Làm mới cache

Dùng:

```bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Gradle sẽ làm mới kết quả resolve và kiểm tra remote. Nếu metadata/checksum cho thấy artifact không đổi, Gradle có thể giữ lại file đã cache thay vì tải lại toàn bộ.

Kiểm tra offline mode: --offline chỉ dùng dependency có trong cache và không hỏi remote. Nếu build chỉ lỗi trên một máy, xác nhận IDE hoặc CI không bật offline mode.

### 8.4. Kiểm tra trong Gradle User Home riêng

Gradle cache thường nằm dưới GRADLE_USER_HOME, mặc định là thư mục .gradle trong home của người dùng. CI có thể khôi phục cache từ một archive cũ.

Trên Linux/macOS có thể thử một Gradle User Home tạm:

```bash
GRADLE_USER_HOME="$(mktemp -d)" \
  ./gradlew --refresh-dependencies dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Trên Windows PowerShell:

```powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP "gradle-diagnostic-cache"
.\gradlew.bat --refresh-dependencies dependencyInsight --dependency report-core --configuration runtimeClasspath
```

Nếu cache mới resolve được nhưng cache cũ không, kiểm tra cache restore key, repository URL trước đây và metadata lỗi. Không xóa toàn bộ Gradle cache ngay; trước tiên lưu log và xác định đúng module/repository gây lỗi.

Gradle lưu metadata và artifact cache theo repository, đồng thời cache cả kết quả module/artifact không tồn tại. --refresh-dependencies yêu cầu kiểm tra lại; nó không có nghĩa luôn tải lại toàn bộ dependency. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 9. Ma trận xác định lớp gây lỗi

| Portal | URL Maven Central | Search | Build client | Nhận định ưu tiên |
| --- | --- | --- | --- | --- |
| Chưa PUBLISHED | 404 | Không thấy | Không resolve | Publish chưa hoàn tất hoặc chưa publish |
| VALIDATED | 404 | Không thấy | Không resolve | Chờ/hoàn tất thao tác publish; VALIDATED chưa đủ |
| PUBLISHED | 200 | Không thấy | Resolve được bằng URL/GAV | Search index chưa cập nhật |
| PUBLISHED | 200 | Có kết quả | Không resolve | Repository/mirror/cache/client configuration |
| PUBLISHED | 404 | Có kết quả | Không resolve | Sai file path/classifier/version hoặc cần kiểm tra propagation/status |
| PUBLISHED | 200 | Có kết quả | Máy A được, máy B lỗi | So sánh local cache, mirror, proxy, settings và offline mode |
| Không có Portal deployment | 200 | Có kết quả | Resolve được | Artifact có thể đã được publish trước đó hoặc thuộc publisher/deployment khác; xác minh provenance |
| PUBLISHED | 401/403 từ URL thử nghiệm | Không rõ | Không resolve | Có thể đã dùng nhầm endpoint private/Portal API hoặc proxy yêu cầu xác thực |

Ma trận là điểm bắt đầu, không thay thế việc kiểm tra URL và deployment ID. Khi Portal nói PUBLISHED nhưng file chính xác vẫn trả 404 từ repository công khai sau khi đã xác minh GAV/path, lưu thời điểm, URL, status và deployment ID rồi liên hệ Central Support nếu lỗi tiếp diễn.

## 10. Những lỗi path và metadata thường gặp

### 10.1. Sai groupId path

Ví dụ:

- GAV: io.acme.platform:report-core:1.4.0
- Path group đúng: io/acme/platform
- Path sai thường gặp: io.acme.platform

Maven repository path thay dấu chấm trong groupId thành dấu gạch chéo. Không viết URL bằng cách nối nguyên groupId.

### 10.2. Sai version hoặc chữ hoa/thường

Artifact path phụ thuộc chính xác vào version và tên artifact. Kiểm tra:

- Có tiền tố v bị nhầm đưa vào version không.
- Có khác biệt 1.4.0, 1.4.0.Final, 1.4.0-rc.1 không.
- artifactId có chữ hoa/thường khác nhau không.
- Consumer có dùng version cũ hoặc version SNAPSHOT không.

### 10.3. Sai classifier hoặc extension

Một dependency mặc định tìm JAR không classifier. Nếu publisher chỉ tạo report-core-1.4.0-all.jar, consumer yêu cầu report-core-1.4.0.jar sẽ không tự động nhận file all.

Kiểm tra cấu hình dependency type/classifier, Maven publication, Gradle publication và tên file được upload.

### 10.4. POM tồn tại nhưng dependency bắc cầu không resolve

Nếu JAR chính tải được nhưng một dependency con không tải được:

1. Đọc POM đã publish.
2. Xem dependency:tree (Maven) hoặc dependencyInsight (Gradle).
3. Tạo URL cho GAV của dependency con.
4. Kiểm tra repository chứa dependency con.
5. Kiểm tra version range, optional dependency, scope và exclusion.

Đừng kết luận artifact chính bị lỗi nếu chỉ một dependency bắc cầu không có trên repository được cấu hình.

## 11. Phân biệt local install, deploy và publish

mvn install đưa artifact vào local Maven repository của máy đang chạy. Nó không upload lên Maven Central.

mvn deploy thường là phase dùng để triển khai artifact tới deployment repository được cấu hình. Với Central Publishing Maven Plugin, build tạo bundle và upload lên Portal; deployment còn phải qua validation và publish theo publishing type.

Tương tự, Gradle publishToMavenLocal chỉ ghi vào Maven local repository. Gradle publish hoặc task publish theo repository mới gửi artifact tới remote repository đã khai báo.

Khi developer nói “publish thành công”:

- Hỏi lệnh thực tế là install, publishToMavenLocal, deploy hay Portal upload.
- Kiểm tra URL đích.
- Kiểm tra Portal deployment ID và state nếu dùng Portal.
- Kiểm tra trực tiếp file trên repository công khai.

Build xanh không đủ chứng minh artifact đã xuất hiện trên Maven Central.

## 12. Kiểm tra proxy, DNS và mạng

Nếu cả curl lẫn Maven/Gradle không kết nối được:

1. Xác nhận hostname repo.maven.apache.org phân giải DNS.
2. Kiểm tra runner có cần HTTP/HTTPS proxy không.
3. Kiểm tra firewall/egress policy cho HTTPS port 443.
4. Kiểm tra TLS certificate chain và trust store của JDK.
5. So sánh kết quả từ máy developer, runner CI và mạng khác được phép.
6. Kiểm tra proxy có trả trang lỗi HTML thay cho POM/JAR hay không.

Nếu response là HTML nhưng tên file kết thúc bằng .pom hoặc .jar, có thể proxy/WAF đã trả trang login/error. Kiểm tra content type và vài byte đầu của file tải về trước khi kết luận artifact hỏng.

Khi gặp 429, tránh vòng lặp polling liên tục hoặc tải lại full Maven Central index. Cache hợp lý và repository manager nội bộ giúp giảm request lặp lại. Sonatype có tài liệu riêng về giới hạn tải .index và khuyến nghị tránh tải lại index quá thường xuyên. [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

## 13. Quy trình chẩn đoán từng bước

Thực hiện theo thứ tự sau để tránh xóa cache hoặc đổi cấu hình khi chưa xác định nguyên nhân:

1. **Xác nhận tọa độ:** ghi groupId, artifactId, version, classifier, extension từ dependency thực tế.
2. **Xác nhận publisher:** kiểm tra Central Publisher Portal deployment ID và trạng thái.
3. **Tạo URL chính xác:** chuyển groupId thành path và ghép đúng tên file.
4. **Kiểm tra HTTP trực tiếp:** HEAD, sau đó GET file cần dùng từ repo.maven.apache.org.
5. **Kiểm tra Search riêng:** chỉ làm sau khi biết URL file có tồn tại hay không.
6. **Kiểm tra repository routing:** Maven mirror/profile hoặc Gradle repository URL/order; so sánh với Central trực tiếp.
7. **Kiểm tra offline/cache:** xem Maven .lastUpdated, local repo path, Gradle User Home và cache CI.
8. **Thử cache sạch cô lập:** dùng -Dmaven.repo.local hoặc Gradle User Home tạm.
9. **Kiểm tra dependency bắc cầu:** xem POM và dependency tree.
10. **Ghi bằng chứng:** deployment ID, GAV, URL, HTTP status, timestamp, build tool version, repository/mirror và log đã loại bỏ secret.

Nếu bước 4 trả 200 mà bước 8 vẫn lỗi, tập trung vào repository resolution, credentials, metadata hoặc cách build khai báo dependency. Nếu bước 4 trả 404, giải quyết path, publication state và publisher trước khi thay cache client.

## 14. Bảng lỗi và cách xử lý nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hành động đầu tiên |
| --- | --- | --- |
| Search không thấy nhưng URL trả 200 | Search index chưa cập nhật | Dùng GAV trực tiếp; chờ Central Search cập nhật |
| Portal VALIDATED nhưng URL trả 404 | Chưa publish deployment | Publish sau approval rồi kiểm tra lại |
| Portal PUBLISHED nhưng URL trả 404 | Sai GAV/path/file hoặc lỗi phân phối | Kiểm tra từng segment và deployment ID |
| Maven báo artifact not found sau khi publisher vừa sửa lỗi | .lastUpdated cache hoặc update policy | Thử mvn -U và local repository cô lập |
| Gradle vẫn báo module not found | Cache metadata/not-found hoặc offline mode | Thử --refresh-dependencies, kiểm tra --offline |
| Máy local tải được, CI không tải được | CI mirror, proxy, credentials hoặc cache archive | So sánh settings/repository URL và thử cache sạch trên CI |
| POM tải được, JAR không có | POM-only packaging hoặc thiếu binary/classifier | Kiểm tra packaging và inventory bundle |
| JAR chính tải được, Sources không có | Sources JAR chưa được publish | Kiểm tra classifier và build plugin |
| Central Search có kết quả nhưng consumer 404 | Search record không bảo đảm file/classifier được yêu cầu có mặt | Kiểm tra URL file cụ thể |
| 429 khi tải index | Tải Lucene index quá thường xuyên | Giảm tần suất, dùng incremental update hoặc search service |
| Proxy trả HTML thay vì JAR | Proxy/WAF/login page | Kiểm tra response body, content type và proxy policy |
| Resolve dependency con thất bại | POM kéo dependency không có trong repository | Kiểm tra dependency tree và URL của dependency con |

## 15. Checklist khi báo cáo sự cố

- [ ] GAV đầy đủ, bao gồm classifier và extension nếu có.
- [ ] Portal deployment ID và state (nếu publisher dùng Portal).
- [ ] URL chính xác của POM và artifact chính.
- [ ] HTTP status của từng URL.
- [ ] Thời điểm kiểm tra và khu vực/network/runner.
- [ ] Repository thực tế được Maven/Gradle sử dụng.
- [ ] Maven settings mirror/profile hoặc Gradle repositories đã kiểm tra.
- [ ] Local cache path, offline mode và kết quả thử cache cô lập.
- [ ] Dependency tree/insight nếu lỗi nằm ở dependency bắc cầu.
- [ ] Log đã loại bỏ token, password, private key và header Authorization.

## 16. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — Search không thấy artifact

Một release đã được publish, nhưng Central Search chưa hiển thị. Dùng URL Maven repository chính xác để kiểm tra POM và JAR. Giải thích vì sao kết quả search và khả năng tải file có thể khác nhau.

### Bài 2 — Maven cache lỗi 404

Một developer thử resolve artifact trước khi publisher publish xong và nhận lỗi not found. Sau khi Portal chuyển sang PUBLISHED, máy vẫn lỗi nhưng một local repository mới resolve được. Xác định vai trò của .lastUpdated, update policy và -U.

### Bài 3 — Gradle CI và local khác nhau

Local build resolve được nhưng CI báo module not found. Kiểm tra mavenCentral(), repository nội bộ, GRADLE_USER_HOME, --offline, cache restore key và --refresh-dependencies. Thiết kế thử nghiệm cache sạch không xóa cache đang dùng.

### Bài 4 — POM có nhưng JAR thiếu

Một URL POM trả 200, URL JAR trả 404, còn Search hiển thị GAV. Kiểm tra packaging, extension, classifier, publication task và file inventory.

### Bài 5 — Portal PUBLISHED nhưng proxy nội bộ trả 404

Thử cùng URL qua Maven Central công khai và repository manager nội bộ. Thu thập HTTP status, checksum, proxy log và thời điểm cache refresh. Xác định lỗi nằm ở Central hay mirror.

### Câu hỏi tự đánh giá

1. Vì sao Central Search không phải bằng chứng duy nhất về sự tồn tại của artifact?
2. Portal state VALIDATED khác PUBLISHED như thế nào?
3. Cách chuyển groupId thành Maven repository path là gì?
4. Vì sao POM có thể tồn tại trong khi JAR hoặc Sources JAR không tồn tại?
5. Maven local repository lưu những gì và .lastUpdated có vai trò gì?
6. mvn -U giúp gì và không đảm bảo điều gì?
7. Gradle --refresh-dependencies khác --offline ra sao?
8. Vì sao một artifact có thể resolve được qua Central trực tiếp nhưng không qua mirror nội bộ?
9. Lucene index và Central Search có cùng tốc độ cập nhật không?
10. Cần lưu bằng chứng nào trước khi chuyển sự cố cho repository operator?

## 17. Tài liệu tham khảo chính thức

- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): trạng thái deployment và thao tác publish.
- [Sonatype — What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/): chuyển hướng search.maven.org và tần suất cập nhật Central Search.
- [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/): full/incremental Lucene index và giới hạn tải.
- [Sonatype — What Happened To My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/): deployment record cũ hơn 90 ngày.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): cấu trúc đường dẫn GAV, classifier, extension và metadata.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local repository và remote repository.
- [Apache Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html): local cache, marker .lastUpdated và xử lý lỗi resolution.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): repository-specific cache, missing modules, offline mode và refresh.

Khi áp dụng vào một sự cố thực tế, luôn kiểm tra tài liệu và hành vi của phiên bản Maven/Gradle đang dùng. Ghi lại URL, status, thời điểm và repository nguồn trước khi xóa cache hoặc thay cấu hình.
