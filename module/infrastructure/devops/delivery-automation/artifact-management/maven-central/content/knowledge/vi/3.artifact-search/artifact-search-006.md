# Phân biệt Maven Central với trang tổng hợp thông tin của bên thứ ba

## 1. Vì sao cùng một thư viện lại xuất hiện trên nhiều website?

Khi tìm kiếm `slf4j-api Maven`, bạn có thể gặp trang chính thức của Maven Central, trang `mvnrepository.com`, trang dự án SLF4J, trang GitHub, một mirror hoặc website phân tích bảo mật. Các trang đều có thể hiển thị tên, phiên bản và đoạn cấu hình dependency giống nhau, nhưng **vai trò và mức độ thẩm quyền của chúng khác nhau**.

Ví dụ, thư viện có định danh Maven:

```text
org.slf4j:slf4j-api:2.0.13
```

Định danh này có thể xuất hiện ở cả [Central Search chính thức](https://central.sonatype.com/artifact/org.slf4j/slf4j-api/2.0.13) và những trang tổng hợp. Tuy nhiên, ứng dụng Maven/Gradle cần **tệp artifact trong repository đã cấu hình** để build, chứ không cần HTML của trang web đã giúp lập trình viên tìm ra GAV.

Để tra cứu đúng, cần phân biệt ít nhất bốn lớp:

1. **Repository thực sự lưu và phân phối tệp:** Maven Central Repository.
2. **Giao diện tìm kiếm chính thức:** Sonatype Central Search tại `central.sonatype.com`.
3. **Trang tìm kiếm/tổng hợp độc lập:** ví dụ `mvnrepository.com`, có thể lập chỉ mục nhiều repository.
4. **Trang của tác giả dự án:** website/GitHub nguồn, release notes, tài liệu API, chính sách tương thích.

Người mới thường gọi tất cả những nơi này là “Maven repository”. Tên gọi đó dễ gây nhầm lẫn khi xác minh một phiên bản có thật, giải quyết lỗi 404 hoặc chọn nguồn tin về lỗ hổng bảo mật.

## 2. Maven Central là gì?

**Maven Central** là repository công khai phân phối các thành phần JVM, do **Sonatype** vận hành. Repository dùng bố cục tệp chuẩn của Maven, cho phép Maven, Gradle và các công cụ khác tải trực tiếp POM, JAR, nguồn và metadata theo định danh artifact.

Các endpoint chính thức dùng để truy cập nội dung Central gồm:

- `https://repo.maven.apache.org/maven2/`
- `https://repo1.maven.org/maven2/`

Hai tên miền này dùng để phân phối nội dung của Maven Central. Khi cấu hình Gradle bằng `mavenCentral()` hoặc sử dụng Maven với repository `central` mặc định, công cụ build truy cập dịch vụ repository thích hợp, có thể thông qua proxy/mirror nội bộ nếu tổ chức đã cấu hình.

**Repository phân phối tệp**, không phải cỗ máy tìm kiếm toàn văn. Khi đã biết `groupId`, `artifactId` và `version`, công cụ có thể suy ra đường dẫn tệp theo Maven Repository Layout. Ví dụ:

```text
GAV:
  org.slf4j:slf4j-api:2.0.13

Đường dẫn tương đối trong repository:
  org/slf4j/slf4j-api/2.0.13/

Các tệp tương ứng:
  slf4j-api-2.0.13.pom
  slf4j-api-2.0.13.jar

URL tải POM:
  https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.pom

URL tải JAR:
  https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.jar
```

Lưu ý: cùng một GAV có thể có thêm `-sources.jar`, `-javadoc.jar`, chữ ký `.asc` và các checksum. Không phải mọi tọa độ đều có tệp `.jar`: BOM, parent POM hoặc một artifact với `packaging=pom` có thể chỉ dùng tệp POM.

Khi phát hành thư viện lên Central, tác giả sử dụng **Sonatype Central Portal** và công cụ/API publish được hỗ trợ, đồng thời đáp ứng yêu cầu về namespace, POM, chữ ký và các tệp liên quan. Trang tổng hợp bên thứ ba không cấp quyền publish vào Maven Central.

## 3. Trang Central Search chính thức làm gì?

**Central Search** ở [https://central.sonatype.com](https://central.sonatype.com/) là nơi Sonatype cung cấp giao diện tìm kiếm Maven Central. Giao diện có thể hiển thị GAV, phiên bản, mô tả, POM, thông tin license, dependency, số liệu liên quan và snippet Maven/Gradle.

Central Search là lớp **truy vấn và trình bày thông tin** bên trên hệ sinh thái Central. Vì thế, cần phân biệt:

- `central.sonatype.com`: nơi người dùng tra cứu thông tin và thao tác với Portal theo quyền.
- `repo.maven.apache.org/maven2` hoặc `repo1.maven.org/maven2`: nơi công cụ build tải các tệp đã phát hành.
- `search.maven.org`: địa chỉ lịch sử của dịch vụ tìm kiếm chính thức. Truy cập bằng trình duyệt có thể được chuyển hướng sang Central Search; API tìm kiếm cũ vẫn được Sonatype mô tả và duy trì.

Một địa chỉ đang thuộc Sonatype không đồng nghĩa với việc **mọi dữ liệu phụ trợ** trên trang đều là thuộc tính nguyên gốc của POM. Ví dụ, đánh giá rủi ro, số lượng bên sử dụng hoặc nhãn bảo mật thường được tính toán từ hệ thống phân tích/lập chỉ mục; chúng có quy tắc và thời điểm cập nhật riêng. GAV, POM và tệp thực tế vẫn cần được đối chiếu với artifact phát hành.

### 3.1. Tìm kiếm và kiểm tra phiên bản

Với ví dụ `org.slf4j:slf4j-api:2.0.13`:

1. Mở [trang artifact chính thức](https://central.sonatype.com/artifact/org.slf4j/slf4j-api/2.0.13).
2. Đối chiếu **groupId = `org.slf4j`**, **artifactId = `slf4j-api`**, **version = `2.0.13`**.
3. Xem danh sách phiên bản và chọn phiên bản phù hợp yêu cầu tương thích, thay vì mặc nhiên chọn giá trị “latest”.
4. Kiểm tra POM, license, dự án gốc và dependency trong trang chi tiết.
5. Khi cần khẳng định tệp có thể tải, mở URL `.pom` hoặc `.jar` tương ứng trên repository chính thức.

Tên dễ nhớ chỉ là gợi ý tìm kiếm. **GAV mới là định danh cần ghi vào dự án.** Hai thư viện có artifactId giống nhau nhưng groupId khác nhau là hai artifact khác nhau.

## 4. Trang tổng hợp bên thứ ba là gì?

Trang tổng hợp (aggregator/indexer) như [MVNRepository](https://mvnrepository.com/) do một đơn vị độc lập vận hành. MVNRepository mô tả chức năng là lập chỉ mục nhiều Maven repository và trình bày dữ liệu giúp lập trình viên tìm artifact, dependency và thông tin liên quan. Sonatype xác nhận **không có quan hệ chính thức** giữa Maven Central và `mvnrepository.com`, đồng thời khuyến nghị sử dụng Central Search khi cần thông tin chính thức về Maven Central.

Điều này **không có nghĩa trang bên thứ ba vô ích**. Các trang tổng hợp thường có giao diện tìm kiếm thuận tiện, danh sách phiên bản, snippet cấu hình cho nhiều build tool, nhóm dependency, số lượt dùng ước tính hoặc liên kết đến nguồn thông tin bảo mật. Chúng giúp **khám phá** thư viện nhanh.

Nhưng người học phải biết giới hạn:

- **Phạm vi:** có thể lập chỉ mục từ **nhiều repository**, không chỉ Maven Central. Vì thế, một version xuất hiện trên aggregator chưa chứng minh nó đã có trên Central.
- **Độ trễ:** dữ liệu lập chỉ mục có thể cập nhật muộn hơn tệp trong repository gốc hoặc ngược lại hiển thị thông tin chưa phản ánh sự thay đổi của upstream.
- **Nguồn dữ liệu:** nhãn “latest”, “used by”, số lượt tải, license hoặc CVE phụ thuộc thuật toán và dữ liệu mà website chọn.
- **Tính thẩm quyền:** aggregator không xác nhận quyền sở hữu namespace, không quyết định việc xuất bản thành công, không thay thế POM trong repository.
- **Snippet:** đoạn XML/Kotlin/Groovy có thể sao chép, nhưng người dùng phải kiểm tra lại GAV, packaging, scope và kho lưu artifact.
- **Mô hình tin cậy:** domain ngoài danh sách chính thức cần được đối chiếu trước khi làm nguồn download hoặc đưa vào CI.

Một số trang tổng hợp còn lập chỉ mục repository của công ty, vendor hoặc nhóm phát triển. Với artifact không ở Central, cần đọc chính xác **repository nguồn được liệt kê** và quy định truy cập của repository đó.

## 5. Bảng so sánh theo vai trò

| Tiêu chí | Maven Central Repository | Central Search chính thức | Trang tổng hợp độc lập (ví dụ MVNRepository) |
| --- | --- | --- | --- |
| Chủ thể | Sonatype vận hành repository Central | Sonatype vận hành công cụ tìm kiếm | Bên thứ ba vận hành |
| Mục đích chính | Lưu trữ, phục vụ POM/JAR/metadata | Tìm và xem thông tin artifact trên Central | Tìm kiếm/tổng hợp dữ liệu từ một hoặc nhiều repository |
| Địa chỉ ví dụ | `repo.maven.apache.org/maven2`, `repo1.maven.org/maven2` | `central.sonatype.com` | `mvnrepository.com` |
| Đầu ra chính | Tệp artifact thật và metadata | Trang chi tiết, kết quả tìm kiếm, snippet | Trang tổng hợp, snippet, thống kê/liên kết phụ |
| Maven/Gradle có dùng làm dependency repository? | Có | Không dùng trang tìm kiếm HTML làm repository | Không dùng trang HTML tổng hợp làm repository mặc định |
| Có chứng minh tệp được công bố trên Central? | Tệp được tải thành công theo GAV là bằng chứng trực tiếp | Có thể tra cứu, nhưng index có thể trễ | Không; phải xác minh Central hoặc repository gốc |
| Có quyền quản lý namespace và publish? | Là đích phân phối của release đã được duyệt | Central Portal hỗ trợ quy trình quản lý/publish | Không quản lý quyền phát hành vào Central |
| Có thể hiển thị CVE/thống kê? | Tệp và metadata gốc; không phải trang phân tích | Có thông tin tổng hợp từ hệ thống Sonatype | Có thể có đánh giá riêng |
| Khi dữ liệu mâu thuẫn | Xác minh trực tiếp tệp trong repository | Đối chiếu lại repo và trạng thái Portal | Xem như manh mối; tìm nguồn gốc để xác nhận |

**Điểm quyết định:** “Tìm thấy trên website” và “dependency có thể resolve từ Maven Central” là **hai phát biểu khác nhau**. Việc thứ hai cần có tệp tại repository chính thức hoặc repository được cấu hình phù hợp.

## 6. Sơ đồ đường đi của dữ liệu và artifact

```mermaid
flowchart TD
    A["Tác giả thư viện<br/>build + ký release"] --> B["Central Portal<br/>kiểm tra và publish"]
    B --> C["Maven Central Repository<br/>POM / JAR / metadata"]
    C --> D["Central Search<br/>chỉ mục chính thức"]
    C -. "chỉ mục/nguồn dữ liệu" .-> E["Aggregator bên thứ ba<br/>ví dụ MVNRepository"]
    D --> F["Người phát triển<br/>tra cứu GAV"]
    E --> F
    C --> G["Maven/Gradle<br/>resolve dependency"]
    C --> H["Proxy/cache nội bộ<br/>Nexus / Artifactory"]
    H --> G
    F --> I["pom.xml / build.gradle.kts<br/>khai báo GAV"]
    I --> G
    G --> J["Ứng dụng<br/>build/test/runtime"]
```

**Luồng dữ liệu thông tin:** Central Search và aggregator giúp con người **biết nên khai báo gì**. **Luồng tệp:** Maven/Gradle cần lấy dependency từ Maven Central hoặc proxy/repository đã cấu hình. Một trang tìm kiếm không tự nhiên trở thành nguồn tải chỉ vì nó có nút “Copy Maven”.

Trong thực tế, aggregator có thể lấy thêm thông tin từ nhiều nơi và không nhất thiết cập nhật trực tiếp từng tệp từ Central. Sơ đồ thể hiện quan hệ khái niệm, không khẳng định mọi website đều dùng cùng cơ chế lập chỉ mục.

## 7. Thực hành: từ một kết quả tìm kiếm đến dependency đã xác minh

Ta dùng artifact thực tế `org.slf4j:slf4j-api:2.0.13`. Đây là một **phiên bản cố định để học**, không phải lời khuyên dùng phiên bản mới nhất vào mọi dự án.

### Bước 1: Xác nhận GAV trên nguồn chính thức

Từ kết quả tìm kiếm, mở:

```text
https://central.sonatype.com/artifact/org.slf4j/slf4j-api/2.0.13
```

Ghi lại chính xác ba trường `groupId`, `artifactId`, `version`. Kiểm tra các trường đi kèm như POM, license, project URL và mốc phát hành; phân biệt artifact chính với BOM hoặc các module khác cùng group.

Khi nhìn thấy thông tin trên aggregator, bạn có thể dùng nó để đi tới bước này, nhưng **đừng giả định hai trang dùng cùng chuẩn cho “latest” hoặc có cùng tốc độ cập nhật**.

### Bước 2: Đối chiếu tệp POM trong repository

Với GAV này, đường dẫn chuẩn là:

```text
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.pom
```

Có thể dùng lệnh minh họa trên máy có `curl`:

```bash
curl --fail --location --silent --show-error \
  https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.pom
```

**Kết quả mong đợi:** nhận được XML POM của phiên bản `2.0.13` (định danh có thể được kế thừa từ parent POM). Nếu URL không tồn tại, cần kiểm tra lại từng phần GAV, repository, loại artifact, đường dẫn và khả năng sự cố mạng/đồng bộ trước khi kết luận “Maven Central thiếu thư viện”.

Kiểm tra thêm phần đầu phản hồi HTTP cho tệp JAR:

```bash
curl --head --fail --location \
  https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.jar
```

Phản hồi HTTP thành công chứng tỏ endpoint có thể phục vụ tệp tại thời điểm kiểm tra. Nó **không tự chứng minh** thư viện an toàn hoặc tương thích với ứng dụng.

### Bước 3: Sao chép GAV vào Maven hoặc Gradle

Maven (`pom.xml`):

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.13</version>
</dependency>
```

Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.13")
}
```

Nếu nhà phát triển đang dùng Gradle Groovy DSL thì cú pháp declaration khác một chút:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.13'
}
```

Các snippet trên mô tả **dependency cụ thể**, không có chỉ định download từ `mvnrepository.com`. Gradle/Maven tiếp tục dùng những repository đã cấu hình. Với tổ chức dùng mirror, đường truyền thực tế có thể đi qua Nexus/Artifactory hoặc cache doanh nghiệp.

### Bước 4: Thử resolve trong build tool

Với Maven, có thể thực hiện lệnh tra cứu artifact độc lập:

```bash
mvn -B -ntp dependency:get \
  -Dartifact=org.slf4j:slf4j-api:2.0.13 \
  -Dtransitive=false
```

Hoặc trong ứng dụng Maven đã khai báo dependency:

```bash
mvn -B -ntp dependency:tree
```

Với Gradle, sau khi khai báo dependency trong dự án có cấu hình tương ứng:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Khi resolve thành công, Maven thường cache artifact tại `~/.m2/repository`, còn Gradle lưu trong cache riêng dưới `~/.gradle/caches`. Kết quả này chứng minh build tool có thể tìm thấy dependency qua **hệ repository hiện được cấu hình**. Nếu muốn chứng minh đã tải trực tiếp từ Central thay vì mirror/cache, cần kiểm tra URL truy cập và cấu hình repository thực tế trong log và môi trường thử nghiệm.

### Bước 5: Ghi bằng chứng có thể lặp lại

Trong báo cáo kỹ thuật hoặc release checklist, nên ghi:

- GAV đầy đủ và phiên bản cố định.
- URL Central Search chính thức và URL repository/POM.
- Ngày kiểm tra và phản hồi của repository (nếu là kiểm tra phát hành).
- Maven/Gradle version, repository/mirror đang dùng và kết quả dependency resolution.
- Khi kiểm toán supply chain: checksum, chữ ký, nguồn khóa tin cậy, thông tin nhà phát hành, SBOM/provenance khi có.

Một trang tổng hợp có thể là **nguồn giúp phát hiện** artifact, nhưng chứng cứ phát hành nên trỏ đến artifact thực tế, metadata chính thức và tài liệu upstream.

## 8. Vì sao hai trang có thể cho kết quả khác nhau?

### 8.1. Lệch thời điểm lập chỉ mục

Giả sử nhà xuất bản vừa publish `3.1.0`. Tệp có thể đã truy cập qua repository chính thức, trong khi giao diện tìm kiếm hoặc aggregator chưa đưa vào chỉ mục. Sonatype cho biết Central Search thường cập nhật tương đối nhanh; tuy nhiên các chỉ mục bên ngoài có lịch trình riêng, và chỉ mục đầy đủ dùng bởi công cụ hỗ trợ tìm kiếm cũng có chu kỳ cập nhật.

**Cách xử lý:** nếu đã biết GAV, thử URL POM/JAR tại repository. Nếu repository trả thành công nhưng website chưa hiện, hãy coi đó là khác biệt về tìm kiếm/chỉ mục, không phải bằng chứng phát hành chưa có. Ngược lại, nếu aggregator hiện phiên bản nhưng Central không có tệp, có thể phiên bản ở một repository khác.

### 8.2. Khác phạm vi repository

Một trang tổng hợp có thể liệt kê artifact thuộc repository riêng của vendor, snapshot hoặc kho thử nghiệm. Tương tự, Maven/Gradle trong doanh nghiệp có thể được cấu hình thêm `repositories { maven(...) }`, làm cho dependency resolve thành công dù không có trên Maven Central.

Do đó, phát biểu “ứng dụng tải được GAV” cần đi kèm câu hỏi: **tải từ repository nào?** Đừng suy ra thư viện đã xuất bản lên Central chỉ từ việc IDE tìm thấy nó.

### 8.3. Nhãn phiên bản “latest”

Website có thể xếp phiên bản theo ngày publish, chuỗi phiên bản, dòng release, pre-release hoặc metadata khác nhau. “Mới nhất” về ngày đăng không nhất thiết là “ổn định nhất”, “tương thích nhất” hoặc “được khuyến nghị”.

Đặc biệt, `2.1.0-alpha1`, `2.0.20` và `2.0.13` là những phiên bản có ý nghĩa khác nhau. Cần đọc release notes, yêu cầu JDK, breaking changes và chính sách hỗ trợ của chính dự án. Sau đó chọn một **version cụ thể**, kiểm tra thực tế bằng test và dùng lock/BOM/constraints theo chuẩn nhóm khi cần.

### 8.4. Dependency và license hiển thị khác

POM trong repository là metadata Maven được phát hành cùng artifact, nhưng các trang hiển thị có thể:

- Diễn giải dependency theo `scope`, `optional`, profile hoặc phân nhóm khác nhau.
- Chỉ hiển thị dependency trực tiếp trong khi ứng dụng resolve thêm dependency bắc cầu.
- Không hiển thị đầy đủ thông tin được kế thừa từ parent POM hoặc BOM.
- Chuẩn hóa tên license từ POM hoặc suy diễn theo luật riêng.

Để kiểm tra **thứ thực sự được build sử dụng**, hãy đọc POM và dùng `mvn dependency:tree` hoặc `gradlew dependencies/dependencyInsight` trong dự án cụ thể. Để kiểm tra **quyền sử dụng**, xem license thực tế của project và các tệp license đi kèm thay vì chỉ dựa vào một nhãn tổng hợp.

### 8.5. Dữ liệu bảo mật và độ phổ biến

Một số giao diện, kể cả giao diện chính thức, có thông tin rủi ro hay mức độ sử dụng được tính từ cơ sở dữ liệu và quy trình riêng. Nhiều trang tổng hợp khác cũng hiển thị CVE, “used by”, số người dùng hoặc lượt tải.

Những con số này **là tín hiệu hỗ trợ đánh giá**, không phải cam kết artifact an toàn. Để đánh giá lỗ hổng trong ứng dụng, cần xác minh phiên bản, điều kiện ảnh hưởng, advisory từ upstream hoặc cơ sở dữ liệu có thể truy xuất, và ngữ cảnh dependency thực sự của ứng dụng. Không kết luận một phiên bản an toàn chỉ vì không thấy biểu tượng cảnh báo.

## 9. Phân biệt tên miền và nhận diện nguồn đáng tin cậy

| Bạn nhìn thấy | Vai trò cần hiểu | Hành động phù hợp |
| --- | --- | --- |
| `central.sonatype.com/artifact/...` | Trang tìm kiếm/chi tiết artifact chính thức | Lấy GAV, xem metadata và phiên bản |
| `repo.maven.apache.org/maven2/...` | Endpoint phân phối nội dung Maven Central | Kiểm tra/tải POM, JAR, checksum hoặc chữ ký |
| `repo1.maven.org/maven2/...` | Endpoint phân phối nội dung Maven Central | Dùng như URL nội dung chính thức |
| `search.maven.org` | Dịch vụ tìm kiếm chính thức trước đây; web có thể chuyển hướng | Tra cứu theo tài liệu Sonatype; không nhầm với repository tệp |
| `mvnrepository.com/artifact/...` | Trang lập chỉ mục độc lập | Khám phá GAV, đối chiếu thông tin bằng nguồn chính thức |
| `github.com/<chu-du-an>/...` | Trang mã nguồn/tác giả nếu đúng dự án | Đọc hướng dẫn dùng, release notes, issue và provenance |
| `nexus.noibo.example/repository/...` | Ví dụ repository manager của tổ chức | Xác minh chính sách proxy, cache và nguồn upstream |

Tên website chứa các chữ “maven”, “central”, “repository”, “official” hoặc có giao diện giống trang khác **không đủ** để kết luận nguồn chính thức. Kiểm tra domain thực sự trong thanh địa chỉ và so khớp với URL được Sonatype hoặc chính dự án công bố. Không nhập user token, mật khẩu Portal hoặc khóa ký vào biểu mẫu trên trang tổng hợp.

Nếu bạn thấy nút “Download”, hãy xem nó trỏ đến **đường dẫn nội dung nào** trước khi tải. Nút đó có thể dẫn về Maven Central, một mirror, trang vendor, hoặc một đích hoàn toàn khác. Khi làm việc với CI/CD, luôn cấu hình repository được tổ chức chấp thuận thay vì ghép URL tùy tiện từ kết quả tìm kiếm.

## 10. Các tình huống thực tế

### Tình huống A: “MVNRepository đã có 1.4.0 nhưng Maven Central trả 404”

Có ít nhất bốn khả năng:

1. Bản `1.4.0` thực ra nằm trong repository khác.
2. GAV, classifier, extension hoặc đường dẫn URL đã bị nhập sai.
3. Trang tổng hợp đang hiển thị dữ liệu từ thời điểm/nguồn không khớp.
4. Có sự cố truy cập hoặc quá trình đồng bộ chưa hoàn tất.

**Cách giải quyết:** xem repository nguồn của kết quả, kiểm tra GAV trên `central.sonatype.com`, thử POM/JAR từ endpoint Central, đối chiếu log resolve và Portal status nếu bạn là người phát hành. Tránh thêm repository lạ vào build chỉ để “cho tải được”.

### Tình huống B: “Trang bên thứ ba nói 1.5.0 mới nhất, Central Search hiển thị 1.5.1”

Hai giao diện có thể cập nhật chỉ mục khác lúc. Nếu tệp `1.5.1` đã có trong Central, bạn có thể kiểm tra nó bằng URL repository và metadata; sau đó vẫn phải xem release notes trước khi nâng phiên bản. Kết quả tìm kiếm chưa cập nhật không phải lý do ép downgrade hoặc sửa lại version đã publish.

### Tình huống C: “Copy snippet từ website rồi ứng dụng vẫn lỗi ClassNotFoundException”

Có thể snippet chỉ khai báo API mà thiếu implementation, artifact dành cho runtime khác, dependency bị exclude, scope sai hoặc dependency tree chọn phiên bản khác. Đây là vấn đề **cấu hình/khả năng tương thích của dependency**, không có nghĩa website đã cung cấp sai file. Xem yêu cầu của dự án gốc, POM, dependency graph và classpath runtime.

### Tình huống D: “Aggregator báo CVE nhưng website chính thức chưa cảnh báo”

Thông tin bảo mật có thể đến từ những nguồn dữ liệu khác nhau hoặc ánh xạ CVE vào package/phiên bản khác nhau. Nên kiểm tra advisory gốc, điều kiện ảnh hưởng và phiên bản đã được sửa; có thể dùng công cụ SCA trong pipeline. Không bỏ qua cảnh báo chỉ vì nguồn là bên thứ ba, cũng không xem mọi nhãn CVE là kết luận cuối cùng.

### Tình huống E: “Công ty có Nexus nên không biết đã dùng Central hay chưa”

Nexus/Artifactory có thể proxy Central và cache artifact. Build sẽ kết nối repository nội bộ; trang aggregator không tham gia luồng tải. Kiểm tra cấu hình `settings.xml` của Maven hoặc khối `repositories` trong Gradle, cùng log dependency resolution và upstream của repository manager. Nếu cần xác minh nguồn gốc, yêu cầu metadata/kiểm soát provenance từ quy trình quản lý artifact của tổ chức.

## 11. Quy trình tra cứu đáng tin cậy để dùng trong công việc

Với một thư viện JVM chưa quen thuộc, có thể áp dụng chuỗi quyết định:

1. **Khám phá:** dùng công cụ tìm kiếm, Central Search hoặc aggregator để thu hẹp tên và GAV.
2. **Xác nhận nguồn:** kiểm tra artifact ở Central Search và repository nội dung chính thức; nếu ở repository khác, xác định rõ chủ sở hữu và URL của kho đó.
3. **Xác nhận danh tính:** đối chiếu `groupId`, `artifactId`, `version`, `packaging` và classifier nếu có; cảnh giác tọa độ gần giống, namespace giả mạo hoặc phiên bản chưa ổn định.
4. **Xác nhận kỹ thuật:** đọc POM, tài liệu upstream, license, compatibility matrix và thông tin dependency; xem changelog cho bản muốn dùng.
5. **Xác nhận rủi ro:** kiểm tra advisory đáng tin cậy, nguồn gốc bản phát hành, checksum/chữ ký khi phù hợp. Chữ ký chỉ có giá trị nhận dạng khi khóa xác minh đã được tin cậy.
6. **Thử tiêu thụ:** khai báo GAV cụ thể trong Maven/Gradle, kiểm tra dependency tree và chạy test tại ứng dụng sử dụng.
7. **Ghi lại:** lưu GAV, repository, phiên bản, bằng chứng resolution, quyết định chấp thuận trong dependency management hoặc SBOM.

Luồng này phù hợp với mục tiêu của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**: sử dụng và phát hành thư viện JVM có định danh GAV rõ ràng, hiểu quyền namespace, metadata POM, chữ ký và kiểm chứng bản release trong Maven, Gradle và CI/CD. Khi đóng vai trò **nhà phát hành**, xác minh trạng thái publish qua Central Portal cùng tệp trên repository; khi đóng vai trò **người tiêu thụ**, xác minh artifact và dependency có thể resolve qua repository đã khai báo.

## 12. Câu hỏi tự đánh giá

1. `mvnrepository.com` có phải website chính thức do Sonatype vận hành Maven Central không? Vì sao?
2. Nếu bạn copy snippet từ aggregator, Maven có tải trực tiếp từ chính trang đó không? Cần kiểm tra cấu hình nào để biết thực tế tải từ đâu?
3. `central.sonatype.com` và `repo.maven.apache.org/maven2` có chức năng khác nhau như thế nào?
4. Một version chỉ có trên repository vendor có được mặc nhiên xem là đã xuất bản lên Maven Central không?
5. Vì sao dữ liệu phiên bản mới nhất, thông tin dependency hoặc nhãn CVE có thể khác nhau giữa Central Search và một trang lập chỉ mục?
6. Cho GAV `org.slf4j:slf4j-api:2.0.13`, hãy tự dựng URL POM/JAR, khai báo dependency Maven/Gradle và giải thích mỗi bước chứng minh được điều gì.
7. Nếu ứng dụng tải thư viện qua Nexus proxy, bạn sẽ ghi bằng chứng nào để truy ra artifact gốc và phiên bản đang dùng?

## Tài liệu tham khảo

- Sonatype — [Central Search](https://central.sonatype.org/search/): xác định dịch vụ tìm kiếm chính thức.
- Sonatype — [Is there any relationship with mvnrepository.com?](https://central.sonatype.org/faq/mvnrepository/): xác nhận MVNRepository là trang độc lập.
- Sonatype — [How to Consume Central](https://central.sonatype.org/consume/): các endpoint repository chính thức và cách cấu hình công cụ build.
- Sonatype — [What Happened To search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/): cơ chế chuyển hướng và API tìm kiếm lịch sử.
- Sonatype — [REST API Search](https://central.sonatype.org/search/rest-api-guide/): truy vấn dữ liệu tìm kiếm qua API.
- Apache Maven — [Maven Central Repository](https://maven.apache.org/repository/index.html): tài liệu repository của Maven.
- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): cách resolve dependency.
- Gradle — [Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): khai báo, cache và dependency resolution.
- MVNRepository — [About](https://mvnrepository.com/about): mô tả phạm vi lập chỉ mục của bên thứ ba.
- Sonatype — [Ví dụ: slf4j-api 2.0.13](https://central.sonatype.com/artifact/org.slf4j/slf4j-api/2.0.13): artifact thực tế dùng trong bài.

