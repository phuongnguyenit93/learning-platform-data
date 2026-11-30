# Tìm thư viện theo tên, tọa độ và phiên bản trên Maven Central

Khi cần bổ sung thư viện JVM vào ứng dụng, lập trình viên thường biết **chức năng cần dùng** hoặc **tên thư viện** trước khi biết cách khai báo dependency. Ví dụ: nhóm phát triển muốn thêm thư viện logging, nghe đến tên SLF4J nhưng chưa rõ `groupId`, `artifactId`, phiên bản cần chọn và tệp tương ứng đã có trên Maven Central hay chưa.

Bài này hướng dẫn cách tra cứu artifact trên **Maven Central** bằng từ khóa, tọa độ GAV (*Group – Artifact – Version*) và phiên bản; sau đó kiểm tra trực tiếp bản phát hành trước khi sử dụng trong Maven, Gradle hoặc quy trình CI/CD. Đây là bước thiết yếu để phân phối và tiêu thụ thư viện JVM có nguồn gốc rõ ràng.

## 1. Hiểu đối tượng đang tìm

Maven Central là repository công khai dùng rộng rãi để phân phối thư viện và metadata trong hệ sinh thái JVM. Một thư viện được xác định bằng tọa độ:

```text
groupId:artifactId:version

Ví dụ:
org.slf4j:slf4j-api:2.0.16
```

Ví dụ trên là một tọa độ SLF4J đã được phát hành; nó dùng để minh họa quy trình, **không hàm ý đây là phiên bản mới nhất tại thời điểm đọc bài**.

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| `groupId` | `org.slf4j` | Artifact thuộc namespace nào? |
| `artifactId` | `slf4j-api` | Đúng module nào trong namespace đó? |
| `version` | `2.0.16` | Đúng bản phát hành nào? |
| `packaging` / loại tệp | `jar`, `pom` | Module được đóng gói như thế nào? Đây là thông tin bổ sung, không thuộc ba thành phần GAV. |

Ba kiểu tra cứu thường gặp:

| Đã biết gì? | Cách tìm hữu ích | Kết quả cần xác nhận |
| --- | --- | --- |
| Chỉ biết chức năng hoặc tên phổ biến, như “SLF4J” | Tìm theo **từ khóa** | Danh sách module ứng viên và namespace của chúng. |
| Biết `groupId` và `artifactId` | Tìm theo **GA** | Đúng một module và danh sách phiên bản của nó. |
| Biết đủ `groupId:artifactId:version` | Tìm theo **GAV** | Có bản phát hành cụ thể, POM và tệp cần dùng hay không. |

**Phân biệt ba thành phần của quá trình tra cứu:**

- **Giao diện tra cứu** (ví dụ Central Portal) giúp tìm và khám phá artifact.
- **Chỉ mục tìm kiếm** (search index) chứa thông tin được thu thập về artifact; chỉ mục có thể cập nhật chậm hơn repository.
- **Repository chứa artifact** cung cấp các tệp POM, JAR và metadata để Maven/Gradle tải về. Sự có mặt của tệp ở repository là phép kiểm tra trực tiếp hơn so với việc chỉ nhìn kết quả tìm kiếm.

## 2. Tra cứu qua giao diện web

Các địa chỉ thường dùng:

- **Central Portal:** https://central.sonatype.com/ — giao diện khám phá artifact và thông tin xuất bản.
- **Maven Central Search:** https://search.maven.org/ — giao diện/tìm kiếm lịch sử của Maven Central; cách trình bày và điều hướng có thể thay đổi.
- **Maven Central Repository:** https://repo.maven.apache.org/maven2/ — nơi truy xuất trực tiếp tệp theo cấu trúc repository Maven.

### 2.1. Khi chỉ biết tên hoặc chức năng

Giả sử cần thư viện API logging SLF4J:

1. Mở giao diện tìm kiếm Maven Central, nhập từ khóa `slf4j` hoặc tên module `slf4j-api`.
2. Quan sát các kết quả; cùng một từ khóa có thể trả về **API**, **provider/binding**, module tích hợp và module do bên thứ ba phát hành.
3. Tìm kết quả có `groupId=org.slf4j` và `artifactId=slf4j-api` khi nhu cầu là API SLF4J.
4. Mở thông tin module, xem các phiên bản khả dụng và metadata POM.
5. Đối chiếu tài liệu chính thức của dự án để biết module nào phù hợp với framework, phiên bản Java và cách sử dụng dự kiến.

Tìm được tên giống mong muốn **không bảo đảm** đó là thư viện do bên phát triển gốc phát hành. Hai nhà phát hành có thể dùng cùng `artifactId` nhưng `groupId` khác nhau. Vì vậy, luôn ghi lại **cặp GA**, không chỉ sao chép tên JAR.

### 2.2. Khi đã biết `groupId` và `artifactId`

Với `org.slf4j:slf4j-api`, việc tra cứu cụ thể hơn:

1. Tìm chuỗi `slf4j-api` và lọc hoặc đối chiếu `groupId=org.slf4j`.
2. Chọn đúng trang chi tiết của module có cả hai thành phần trùng khớp.
3. Mở danh sách **Versions** hoặc phần thể hiện các bản phát hành.
4. Đánh giá từng phiên bản theo nhu cầu tương thích, chính sách dự án và thông báo bảo mật; tránh chọn chỉ vì nó đứng đầu danh sách.

Tên nhãn, vị trí bộ lọc và cú pháp tìm kiếm có thể khác nhau theo phiên bản giao diện. Nếu UI không hỗ trợ biểu thức truy vấn chính xác, dùng API tìm kiếm hoặc kiểm tra repository trực tiếp như các phần dưới.

### 2.3. Khi biết đầy đủ GAV

Với tọa độ `org.slf4j:slf4j-api:2.0.16`, mục tiêu là xác minh một phiên bản cụ thể. Một trang “project” trả về `slf4j-api` chưa đủ chứng minh phiên bản `2.0.16` đã tồn tại: phải nhìn thấy bản ghi phiên bản hoặc kiểm tra URL của POM/JAR tương ứng.

## 3. Xác định đúng phiên bản nên sử dụng

Danh sách phiên bản không có nghĩa phiên bản đứng đầu luôn phù hợp với ứng dụng.

| Dạng phiên bản | Điều cần hiểu khi tra cứu |
| --- | --- |
| `2.0.16` | Một bản phát hành được định danh cụ thể. Tải đúng bản này để có dependency ổn định hơn phiên bản động. |
| `3.0.0-RC1` | Tên minh họa cho bản ứng viên (*release candidate*). Không tự xem là bản ổn định chỉ vì số phiên bản cao. |
| `3.0.0-M1` | Tên minh họa cho bản milestone; cần xem chính sách của dự án. |
| `3.0.0-SNAPSHOT` | Bản đang phát triển, có thể thay đổi theo lần build. Thường được phân phối qua snapshot repository riêng, không phải quy trình release bất biến của Maven Central. |

Khi chọn phiên bản, kiểm tra đồng thời:

1. **Khả năng tương thích:** yêu cầu Java/JDK, phiên bản Kotlin/Scala nếu có, API và framework đang sử dụng; xem release notes hoặc tài liệu của nhà phát hành.
2. **Trạng thái phát hành:** bản ổn định, milestone, beta hay release candidate.
3. **Tính bảo mật và bảo trì:** changelog, thông báo lỗ hổng, ngày phát hành và tình trạng hỗ trợ của nhánh phiên bản.
4. **Quan hệ phụ thuộc:** POM mô tả những dependency bắc cầu và version mà công cụ build có thể xét đến.
5. **Chính sách dự án:** dùng phiên bản đã qua thử nghiệm; khi nâng cấp cần xác nhận lại test và dependency resolution.

> **Lưu ý về “latest”:** Thông tin `latestVersion` trong một dịch vụ tìm kiếm là giá trị tại thời điểm chỉ mục được cập nhật. Nó không thay thế bước kiểm tra release notes, mức độ ổn định và khả năng tương thích. Maven cũng không bắt buộc mọi nhà phát hành phải tuân theo Semantic Versioning.

Trường `version` là phần bắt buộc trong địa chỉ release cụ thể. Nếu bỏ qua version, ta mới chỉ xác định **module**, chưa chọn được **phiên bản** cần tải.

## 4. Kiểm tra trực tiếp đường dẫn artifact trong Maven Central

Repository Maven chuẩn ánh xạ tọa độ thành đường dẫn:

```text
groupId:artifactId:version
                  |
                  v
groupId.thay.dau.cham.bang.slash/artifactId/version/
```

Với `org.slf4j:slf4j-api:2.0.16`:

```text
org/slf4j/slf4j-api/2.0.16/
├── slf4j-api-2.0.16.pom
└── slf4j-api-2.0.16.jar
```

Ví dụ cây thư mục chỉ hiển thị hai tệp chính để dễ đọc. Một bản phát hành thực tế có thể bao gồm thêm `-sources.jar`, `-javadoc.jar`, chữ ký, checksum và metadata khác.

Đường dẫn kiểm tra:

```text
POM:
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.pom

JAR:
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar

Metadata phiên bản của module:
https://repo.maven.apache.org/maven2/org/slf4j/slf4j-api/maven-metadata.xml
```

Khi xem file POM, cần chú ý `groupId`, `artifactId`, `version`, `packaging`, metadata dự án và các dependency. Với POM có quan hệ kế thừa, một số giá trị có thể nằm ở `parent`; công cụ build sẽ giải quyết POM cha để xác định metadata hiệu lực.

**Không phải module nào cũng có JAR chính.** Một BOM (*Bill of Materials*) hoặc parent POM thường được xuất bản với `packaging=pom`. Khi đó, việc URL `.jar` không tồn tại **không phải bằng chứng** bản phát hành bị lỗi: hãy xem loại module và POM.

### Cách diễn giải kết quả kiểm tra URL

| Quan sát | Diễn giải phù hợp |
| --- | --- |
| URL POM của đúng GAV trả về nội dung hợp lệ | Repository có POM của phiên bản được yêu cầu. |
| URL JAR của module Java trả về tệp | Có thể xác minh rằng tệp JAR chính đang được phục vụ. |
| POM có nhưng JAR không có | Có thể là module `pom` hoặc cách đóng gói đặc biệt; cần xem POM trước khi kết luận. |
| URL trả `404` | Kiểm tra lỗi viết GAV, đường dẫn, loại artifact và trạng thái xuất bản; tránh vội kết luận toàn bộ module không tồn tại. |
| Search UI chưa thấy bản vừa xuất bản | Có thể do độ trễ lập chỉ mục; kiểm tra repository trực tiếp và trạng thái release trong hệ thống xuất bản. |

Đối với một release vừa công bố, trạng thái triển khai/đồng bộ và chỉ mục tìm kiếm có thể không cập nhật cùng lúc. Đừng nhầm **khả năng tìm kiếm** với **khả năng tải artifact**.

## 5. Tra cứu bằng Maven Central Search API

Khi cần tra cứu lặp lại, tạo công cụ nội bộ hoặc tự động kiểm tra release trong CI/CD, có thể dùng endpoint tìm kiếm Solr của Maven Central tại:

```text
https://search.maven.org/solrsearch/select
```

Các ví dụ HTTP dưới đây minh họa giao diện Search API thường được sử dụng. Vì dịch vụ công khai và hợp đồng API có thể thay đổi, khi triển khai tự động lâu dài cần đối chiếu tài liệu đang được nhà cung cấp hỗ trợ và xử lý lỗi mạng, giới hạn truy vấn, độ trễ chỉ mục.

### 5.1. Tìm theo từ khóa

Ví dụ yêu cầu tìm các bản ghi liên quan đến `slf4j-api`:

```text
GET https://search.maven.org/solrsearch/select?q=slf4j-api&rows=20&wt=json
```

- `q`: biểu thức tìm kiếm.
- `rows`: giới hạn số bản ghi trả về mỗi lần.
- `wt=json`: yêu cầu nội dung phản hồi ở dạng JSON.

Kết quả có thể bao gồm nhiều namespace và nhiều module. **Không lấy bản ghi đầu tiên làm dependency** nếu chưa xác minh `g` và `a`.

### 5.2. Tìm chính xác cặp group và artifact

Biểu thức truy vấn:

```text
g:"org.slf4j" AND a:"slf4j-api"
```

Ví dụ chạy qua `curl.exe` trên Windows PowerShell hoặc `curl` trên hệ điều hành Unix (thay tên chương trình tương ứng):

```powershell
curl.exe -fL "https://search.maven.org/solrsearch/select?q=g%3A%22org.slf4j%22%20AND%20a%3A%22slf4j-api%22&rows=20&wt=json"
```

Trong đó, URL đã mã hóa các ký tự của biểu thức `g:"org.slf4j" AND a:"slf4j-api"`. Khi sử dụng terminal, đặt URL trong dấu nháy để ký tự `&` được truyền như một phần URL thay vì toán tử shell.

Trong JSON phản hồi, các trường thường gặp của bản ghi tìm kiếm gồm:

```json
{
  "g": "org.slf4j",
  "a": "slf4j-api",
  "latestVersion": "<giá trị do chỉ mục trả về>"
}
```

Đây là cấu trúc **minh họa các trường cần đọc**, không phải phản hồi trực tiếp tại thời điểm viết bài. Cần kiểm tra `response.numFound`, `response.docs` và nội dung thực tế. Không giả định `latestVersion` luôn là bản phù hợp nhất.

### 5.3. Liệt kê các phiên bản của một module

Với Search API dựa trên Solr, có thể truy vấn `core=gav`:

```powershell
curl.exe -fL "https://search.maven.org/solrsearch/select?q=g%3A%22org.slf4j%22%20AND%20a%3A%22slf4j-api%22&core=gav&rows=100&wt=json"
```

Ở truy vấn theo phiên bản, trường `v` cho biết version của từng bản ghi; `g` và `a` xác định module. `rows=100` **không đảm bảo lấy được toàn bộ phiên bản** nếu module có hơn 100 kết quả. Cần xét `numFound`, phân trang bằng `start` hoặc dùng cơ chế phân trang do API hiện hành khuyến nghị.

Nếu muốn đối chiếu chính xác `2.0.16`, thêm điều kiện `v`:

```text
g:"org.slf4j" AND a:"slf4j-api" AND v:"2.0.16"
```

### 5.4. Khi nào dùng metadata XML thay cho chỉ mục?

Tệp `maven-metadata.xml` ở cấp module có thể liệt kê các phiên bản đã công bố:

```xml
<metadata>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <versioning>
        <versions>
            <version>...</version>
            <version>...</version>
        </versions>
    </versioning>
</metadata>
```

Đoạn XML trên chỉ minh họa cấu trúc; dấu `...` **không phải giá trị version hợp lệ**. Metadata thực tế có thể còn các trường như `latest`, `release`, `lastUpdated`. Dữ liệu cần được đọc từ repository, không tự suy ra theo thứ tự chữ cái hay số phiên bản.

Search API phù hợp với việc khám phá và lọc nhiều module; metadata XML và URL của artifact phù hợp hơn với việc kiểm tra trực tiếp **một GA/GAV đã biết**. Nếu tự động hóa bước kiểm tra phát hành, cần xác minh tệp của phiên bản mục tiêu thật sự tồn tại, thay vì chỉ đợi kết quả tìm kiếm xuất hiện.

## 6. Đưa kết quả tìm kiếm vào Maven và Gradle

Sau khi xác nhận đúng tọa độ, sao chép **cả ba** thành phần GAV vào dự án tiêu thụ.

### 6.1. Maven — `pom.xml`

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
```

Trong dự án Maven đã được cấu hình hợp lệ, có thể kiểm tra quá trình giải dependency:

```bash
mvn dependency:tree
```

Nếu chỉ muốn thử tải một artifact mà không kéo dependency bắc cầu, có thể sử dụng Maven Dependency Plugin:

```bash
mvn dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.16 -Dtransitive=false
```

Lệnh cần môi trường Maven và cấu hình truy cập repository phù hợp. Kết quả có thể bị ảnh hưởng bởi `settings.xml`, proxy, mirror và bộ nhớ đệm của Maven, nên lỗi tải chưa chắc bắt nguồn từ tọa độ.

### 6.2. Gradle Kotlin DSL — `build.gradle.kts`

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

Kiểm tra dependency đã được giải trong một dự án Gradle có `runtimeClasspath`:

```bash
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

Trên Windows có thể chạy `gradlew.bat` thay cho `./gradlew`. Nếu dự án có nhiều biến thể, tên configuration cần chọn theo cấu trúc dự án.

**Điểm cần phân biệt:** search trả về một danh sách phiên bản được công bố; Maven/Gradle thực tế còn phải giải quyết dependency bắc cầu, quy tắc version và cấu hình repository. Phiên bản xuất hiện trong cây phụ thuộc có thể khác phiên bản được khai báo khi có quản lý version hoặc xung đột. Vì vậy, sau khi tra cứu cần kiểm tra **kết quả resolution trong chính dự án**.

## 7. Kiểm tra nguồn gốc và tính phù hợp của artifact

Maven Central chứa rất nhiều module do những nhà phát hành khác nhau cung cấp. Để hạn chế nhầm thư viện hoặc đưa phụ thuộc không phù hợp vào ứng dụng, nên đối chiếu thêm:

| Dữ liệu | Kiểm tra điều gì? | Ý nghĩa |
| --- | --- | --- |
| `groupId` và namespace | Có khớp với nhà phát hành hoặc tài liệu chính thức? | Giúp tránh chọn nhầm module có tên gần giống. |
| POM `name`, `description`, `url` | Mô tả và trang dự án có phù hợp mục đích sử dụng? | Giúp kiểm tra danh tính và công dụng. |
| `licenses`, `developers`, `scm` | Có thông tin giấy phép, nhóm phát triển và nguồn mã? | Hỗ trợ rà soát nguồn gốc và điều kiện sử dụng. |
| `dependencies` | Có kéo vào các module ngoài dự kiến? | Giúp đánh giá phạm vi phụ thuộc bắc cầu. |
| Chữ ký, checksum và các tệp liên quan | Có dữ liệu để kiểm chứng tính toàn vẹn và nguồn phát hành không? | Hữu ích khi thực hiện quy trình kiểm chứng artifact. |
| Release notes và chính sách hỗ trợ | Có thay đổi API, yêu cầu Java hoặc thông báo bảo mật? | Giúp chọn phiên bản phù hợp. |

Thông tin POM và giao diện tìm kiếm là **bằng chứng để kiểm tra**, không phải bảo đảm tuyệt đối về chất lượng hoặc độ tin cậy. Khi rủi ro chuỗi cung ứng quan trọng, cần kết hợp chính sách cho phép dependency, rà soát bảo mật và cơ chế kiểm chứng artifact theo quy định của tổ chức.

Những tình huống cần xem kỹ:

- **Thư viện trùng tên:** cùng `artifactId`, nhưng `groupId` khác thì là module khác.
- **Fork hoặc thư viện mô phỏng:** tên và mô tả gần giống dự án phổ biến không chứng minh quan hệ với dự án gốc.
- **Module cha hoặc BOM:** có POM nhưng không có JAR; dependency declaration dùng `type=pom`, `scope=import` trong Maven cho BOM theo đúng ngữ cảnh `dependencyManagement`, không nhầm BOM với JAR runtime.
- **Module chỉ dành cho một nền tảng:** có artifact đúng GAV nhưng yêu cầu classifier, biến thể Gradle hoặc phiên bản JVM không phù hợp.
- **Thư viện bị thay thế/di chuyển:** cần đọc POM relocation hoặc hướng dẫn migration thay vì tự đoán tọa độ mới.

## 8. Các lỗi tra cứu phổ biến và hướng xử lý

| Triệu chứng | Nguyên nhân có thể gặp | Cách kiểm tra |
| --- | --- | --- |
| Tìm `slf4j-api` ra nhiều kết quả | Từ khóa khớp nhiều module và namespace | Lọc hoặc đối chiếu cả `groupId` và `artifactId`; tham khảo nhà phát hành chính thức. |
| Search không thấy phiên bản vừa release | Độ trễ lập chỉ mục hoặc phiên bản chưa phát hành thành công | Kiểm tra trạng thái phát hành và URL POM/JAR của GAV trong repository. |
| Có trang module nhưng không thấy version mong muốn | Chọn nhầm module, version chưa tồn tại hoặc bản snapshot ở repository khác | Xác minh GA, danh sách version và nguồn repository. |
| Maven/Gradle báo không tìm thấy dependency | Sai GAV, cấu hình repository, mirror/proxy, kết nối mạng hoặc cache | Kiểm tra đường dẫn POM và cấu hình build; so sánh với repository được công cụ thực tế dùng. |
| POM tồn tại nhưng `.jar` báo 404 | Artifact có `packaging=pom` hoặc loại tệp khác | Mở POM, xem packaging và loại module. |
| Trên Central có `2.0.16` nhưng build dùng version khác | Dependency conflict, BOM, version catalog hoặc cơ chế quản lý version | Xem cây dependency và nguyên nhân chọn version của Maven/Gradle. |
| Tải được artifact nhưng gặp lỗi runtime | Chưa phù hợp phiên bản Java, dependency bắc cầu, API hoặc biến thể nền tảng | Xem POM, release notes và chạy thử trong môi trường đích. |
| Search API chỉ trả 100 bản ghi | `rows=100` là giới hạn một trang | Đọc `numFound` và truy vấn các trang tiếp theo. |

Khi lỗi phát sinh, nên xử lý theo chuỗi: **xác nhận GAV → xác nhận tệp tồn tại trên repository → kiểm tra repository build đang dùng → kiểm tra dependency resolution → kiểm tra khả năng tương thích runtime**. Chuỗi này giúp khoanh vùng nguyên nhân thay vì đổi phiên bản ngẫu nhiên.

## 9. Quy trình tra cứu áp dụng trong nhóm và CI/CD

Một quy trình gọn để chọn dependency trước khi đưa vào bản phát hành:

1. **Mô tả nhu cầu:** cần API logging, HTTP client, JSON parser hay thư viện khác; ghi rõ JDK và framework hiện hành.
2. **Tìm từ khóa:** ghi lại vài module ứng viên và đường dẫn đến tài liệu của nhà phát hành.
3. **Xác minh GA:** so khớp `groupId` và `artifactId` với tài liệu chính thức, kiểm tra nhà phát hành và mục đích module.
4. **Chọn phiên bản:** đọc release notes, điều kiện tương thích và thông tin bảo mật; ưu tiên một release cụ thể đã được dự án đánh giá.
5. **Kiểm tra artifact:** mở POM và tệp cần dùng trên repository, phân biệt module `jar` với `pom`.
6. **Khai báo phụ thuộc:** thêm GAV vào POM hoặc Gradle và cố định phiên bản theo chính sách của dự án.
7. **Xác minh build:** chạy dependency resolution và kiểm tra dependency bắc cầu, sau đó chạy test liên quan.
8. **Ghi nguồn gốc:** lưu lại GAV, link repository, link release notes và lý do chọn phiên bản; dùng dữ liệu này cho kiểm kê dependency, SBOM hoặc đánh giá về sau.

Với **thư viện do chính nhóm phát hành lên Maven Central**, có thể áp dụng quy trình ngược lại sau khi release: ghi GAV dự kiến, xác nhận metadata/POM và artifact đã xuất hiện tại đường dẫn repository, rồi dùng một dự án Maven/Gradle độc lập để thử tiêu thụ. Cách này kiểm tra được cả khả năng phát hành và khả năng sử dụng thực tế.

## 10. Bài tập thực hành có đáp án

### Bài tập 1 — Từ tên đến tọa độ

Bạn được giao thêm API logging SLF4J vào ứng dụng JVM. Khi tìm `slf4j` có nhiều kết quả chứa từ này.

**Yêu cầu:** Xác định tọa độ module API SLF4J được dùng trong bài; giải thích vì sao không chọn dựa trên `artifactId` đơn lẻ.

**Đáp án:** GA là `org.slf4j:slf4j-api`; phiên bản minh họa là `2.0.16`. Phải so cả `groupId` và `artifactId` vì những module khác có thể trùng hoặc gần giống tên, trong khi namespace xác định bên phát hành.

### Bài tập 2 — Tự suy ra đường dẫn của một bản phát hành

Cho GAV giả định `com.example.tools:validator-core:1.3.0`. Giả sử nhà phát hành có namespace hợp lệ và bản này được phân phối như JAR trên Maven Central.

**Yêu cầu:** Viết đường dẫn tương đối của POM và JAR.

**Đáp án:**

```text
com/example/tools/validator-core/1.3.0/validator-core-1.3.0.pom
com/example/tools/validator-core/1.3.0/validator-core-1.3.0.jar
```

Đây là **tọa độ và đường dẫn giả định**, không khẳng định artifact tồn tại. Muốn xác nhận thực tế cần truy cập repository, không chỉ suy ra đường dẫn.

### Bài tập 3 — Đánh giá kết quả tra cứu

Một nhóm muốn dùng `org.slf4j:slf4j-api:2.0.16` nhưng kết quả tìm kiếm hiển thị phiên bản mới hơn. Nhóm nên đổi lên bản mới ngay không?

**Đáp án:** Chưa đủ cơ sở để đổi. Cần kiểm tra khả năng tương thích JDK/framework, trạng thái release, thông báo bảo mật, dependency bắc cầu và test của ứng dụng. `latestVersion` phản ánh dữ liệu chỉ mục, không phải khuyến nghị tương thích cho mọi dự án.

### Bài tập 4 — Chọn bước kiểm tra khi không tìm thấy phiên bản

Sau khi xuất bản một thư viện nội bộ ra Maven Central, pipeline không tìm thấy nó trên trang tìm kiếm.

**Yêu cầu:** Nêu thứ tự xử lý ngắn gọn.

**Đáp án:** Xác minh release đã được hoàn tất ở hệ thống xuất bản, kiểm tra URL POM theo GAV trực tiếp trên repository, kiểm tra thêm artifact chính tùy packaging, sau đó mới xét độ trễ của chỉ mục tìm kiếm. Cuối cùng tạo một dự án Maven/Gradle tiêu thụ đúng GAV để kiểm tra thực tế.

Tra cứu hiệu quả kết thúc khi bạn có **GAV chính xác, phiên bản đã được xác minh trên repository và bằng chứng dependency giải được trong dự án**. Những thông tin đó cũng là cơ sở để kiểm chứng một bản phát hành JVM và truy vết nguồn gốc thư viện trong quy trình CI/CD.
