# Phân biệt artifact truy cập được với thông tin đã xuất hiện trên trang tìm kiếm

Một thư viện có thể đã được Central Publisher Portal xác nhận phát hành và tải được trực tiếp bằng tọa độ Maven, trong khi trang Central Search vẫn chưa hiển thị kết quả. Hai hiện tượng này không mâu thuẫn: **repository phân phối tệp artifact**, còn **dịch vụ tìm kiếm lập chỉ mục thông tin component** để người dùng tra cứu. Chúng là hai đường phục vụ khác nhau và có thể cập nhật ở thời điểm khác nhau.

Khi kiểm chứng release Maven Central, cần tách ít nhất bốn câu hỏi: Portal đã báo PUBLISHED chưa, POM/JAR có tải được từ repository không, Maven/Gradle có resolve và sử dụng được dependency không, và Central Search đã hiển thị component/version chưa. Không dùng một kết quả tìm kiếm trống để kết luận artifact chưa phát hành; cũng không dùng trạng thái PUBLISHED để bỏ qua kiểm tra tệp và consumer.

Bài học thuộc chương **Kiểm chứng phát hành** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Nội dung hướng dẫn kiểm tra theo GAV, phân biệt các hệ thống tra cứu, chẩn đoán độ trễ indexing và thu thập bằng chứng khi cần liên hệ Sonatype.

## 1. Bốn lớp kiểm chứng sau khi phát hành

Với GAV ví dụ:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Có bốn lớp bằng chứng độc lập:

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Portal deployment | Central Portal đã hoàn tất publication chưa? | Deployment state là PUBLISHED. |
| Repository file | POM, JAR và các tệp liên quan có thể được tải trực tiếp không? | HTTP response từ URL Maven Repository Layout, nội dung và checksum đúng. |
| Dependency resolution | Build consumer có thể resolve và sử dụng artifact không? | Maven/Gradle tải dependency, dependency bắc cầu và test compile/runtime đạt. |
| Search/index | Central Search đã lập chỉ mục và hiển thị component/version chưa? | Kết quả tra cứu trên Central Search hoặc Search API. |

Các lớp này trả lời những câu hỏi khác nhau:

- PUBLISHED cho biết Portal đã hoàn tất bước đưa deployment lên Central.
- HTTP GET thành công cho biết một URL repository cụ thể đang phục vụ tệp.
- Consumer test cho biết một công cụ build có thể dùng dependency trong cấu hình đã thử.
- Search result cho biết component/version đã xuất hiện trong chỉ mục tìm kiếm.

Có thể kiểm tra tệp trực tiếp trước khi kết quả tìm kiếm xuất hiện. Ngược lại, một kết quả tìm kiếm có thể còn lưu metadata trong lúc một request tải tệp cụ thể gặp sự cố mạng, CDN, proxy hoặc URL sai.

## 2. Central Publisher Portal, Maven Central repository và Central Search

Ba thành phần thường bị gọi chung là “Maven Central”, nhưng chúng có vai trò riêng:

| Thành phần | Vai trò | Cách kiểm tra |
| --- | --- | --- |
| Central Publisher Portal | Nhận bundle, validation, manual/automatic publishing và quản lý deployment. | Mở Deployments hoặc gọi Publisher API status. |
| Central Repository | Phục vụ POM, JAR, metadata và checksum theo Maven Repository Layout để build tool tải xuống. | GET/HEAD URL của tệp trong repository. |
| Central Search | Tra cứu component, version và metadata đã được lập chỉ mục. | Tìm GAV hoặc tên component trên giao diện Central Search. |

Central Search hiện được cung cấp tại **central.sonatype.com**. Trang **search.maven.org** trên trình duyệt đã chuyển hướng người dùng sang Central Search; Sonatype cho biết API cũ của search.maven.org vẫn tiếp tục hoạt động cho các client sử dụng API. Vì vậy, khi nói “không tìm thấy trên trang tìm kiếm”, cần ghi rõ đang kiểm tra giao diện Central Search, API cũ hay chỉ mục cục bộ của IDE.

Không nhầm Central Search với website bên thứ ba như mvnrepository.com. Các website bên thứ ba có thể có lịch thu thập dữ liệu và quy tắc hiển thị riêng; Sonatype không quản lý chỉ mục hoặc thời gian cập nhật của chúng.

## 3. Tạo URL trực tiếp từ tọa độ GAV

Maven Repository Layout tạo đường dẫn bằng cách đổi dấu chấm trong groupId thành dấu gạch chéo, sau đó ghép artifactId và version.

Công thức:

~~~text
<repository-root>/<groupId-with-slashes>/<artifactId>/<version>/<artifactId>-<version>[-<classifier>].<extension>
~~~

Với:

~~~text
groupId:    com.acme.platform
artifactId: retry-client
version:    1.6.0
~~~

Đường dẫn thư mục phiên bản:

~~~text
com/acme/platform/retry-client/1.6.0/
~~~

Một số URL có thể kiểm tra:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-sources.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-javadoc.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc
~~~

Classifier chỉ xuất hiện khi artifact đó được attach và phát hành. Không tự giả định mọi thư viện đều có sources hoặc Javadoc JAR.

Hãy kiểm tra từng file cần thiết thay vì chỉ mở trang thư mục hoặc POM. POM tải được nhưng JAR thiếu vẫn khiến dependency không thể sử dụng. Nếu JAR tải được nhưng POM thiếu hoặc sai, dependency bắc cầu có thể không được resolve như dự kiến.

## 4. Kiểm tra khả năng truy cập bằng HTTP

Trên Linux/macOS, có thể gửi HEAD request để kiểm tra URL:

~~~bash
curl --head --location --show-error \
  https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
~~~

Để kiểm tra một lần GET thực tế và lưu POM:

~~~bash
curl --fail --location --show-error \
  --output retry-client-1.6.0.pom \
  https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
~~~

Trên Windows PowerShell:

~~~powershell
$uri = "https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom"
Invoke-WebRequest -Method Head -Uri $uri
~~~

Các dấu hiệu cần đọc:

| Kết quả HTTP | Cách hiểu ban đầu | Bước kiểm tra |
| --- | --- | --- |
| 200 OK | URL đã trả về tệp. | Kiểm tra nội dung, kích thước và checksum. |
| 301/302 | URL chuyển hướng. | Theo redirect; xác nhận đích vẫn thuộc repository dự kiến. |
| 404 Not Found | Tệp chưa có ở URL này, sai GAV/path hoặc chưa được phân phối tới endpoint đang truy cập. | Kiểm tra GAV, version, classifier, file extension, state Portal và thử lại sau khoảng chờ hợp lý. |
| 403 Forbidden | Request bị từ chối. | Kiểm tra network policy, proxy, egress IP hoặc thông báo chặn; artifact công khai không cần publishing token để tải. |
| 429 Too Many Requests | Request bị rate limit. | Giảm tải, cache qua repository manager và kiểm tra hướng dẫn 429 của Sonatype. |
| 5xx | Máy chủ hoặc lớp phân phối gặp lỗi tạm thời. | Kiểm tra status page, retry có backoff và lưu response headers. |

Một HEAD response thành công chỉ kiểm tra khả năng truy cập metadata HTTP của URL. Nên thực hiện GET ít nhất một lần cho POM và JAR quan trọng để xác nhận nội dung tải xuống có thể đọc được. Nếu server hoặc proxy xử lý HEAD khác GET, GET là bằng chứng trực tiếp hơn.

Không đưa Central publishing user token vào request tải dependency công khai. Token dùng để xác thực thao tác publish trên Portal; Maven Central consumption thông thường không yêu cầu token đó.

## 5. Kiểm tra nội dung và tính toàn vẹn của file đã tải

Khi GET thành công, kiểm tra POM có đúng GAV và dependency metadata không:

~~~bash
grep -E '<groupId>|<artifactId>|<version>' retry-client-1.6.0.pom
~~~

Có thể tính SHA-256 cho JAR:

~~~bash
sha256sum retry-client-1.6.0.jar
~~~

Trên Windows:

~~~powershell
Get-FileHash .\retry-client-1.6.0.jar -Algorithm SHA256
~~~

So sánh digest với checksum tương ứng được phát hành hoặc với checksum ghi trong release record. Checksum khớp giúp phát hiện nội dung tải về không giống file được dùng để tính digest. Nếu checksum và artifact cùng được tải từ một nguồn không độc lập, checksum không tự xác minh danh tính publisher; với release yêu cầu xác thực nguồn gốc, kiểm tra thêm chữ ký OpenPGP bằng public key có fingerprint đã xác minh.

Có thể kiểm tra chữ ký tách rời:

~~~bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
~~~

Một thông báo chữ ký hợp lệ cần được đối chiếu với fingerprint đã tin cậy. Chữ ký không thay thế việc kiểm tra POM, dependency hoặc hành vi runtime.

## 6. Kiểm tra bằng Maven và Gradle consumer độc lập

URL trực tiếp xác nhận một file tải được; consumer test xác nhận công cụ build có thể sử dụng artifact qua cơ chế repository thông thường. Hãy tạo một dự án độc lập ngoài reactor của thư viện, không dùng file JAR trong workspace hoặc local repository của người phát hành.

### Maven consumer

Khai báo dependency:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
~~~

Chạy trong một local repository mới:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=.m2-release-verification \
  dependency:tree
mvn -B -ntp \
  -Dmaven.repo.local=.m2-release-verification \
  clean verify
~~~

Một smoke test nên import một API công khai và gọi một hành vi đơn giản. Dependency tree giúp xác nhận các dependency bắc cầu được lấy từ POM đã phát hành.

### Gradle consumer

Với Kotlin DSL:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:retry-client:1.6.0")
}
~~~

Chạy:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
~~~

Nếu cần cách ly cache Gradle, chạy trong một môi trường CI mới hoặc cấu hình Gradle user home riêng cho job kiểm chứng. Mục tiêu là tránh việc cache cũ làm build thành công dù artifact mới chưa được tải.

Nếu consumer resolve thành công trong môi trường sạch, đó là bằng chứng mạnh hơn so với chỉ thấy JAR ở một URL. Tuy nhiên, cần thử đúng JDK, OS và dependency configuration mà dự án hỗ trợ.

## 7. Vì sao artifact có thể tải được nhưng chưa xuất hiện trên Central Search?

Repository phân phối file và Search index được cập nhật bằng các quy trình khác nhau. Sau khi deployment đạt PUBLISHED, các file có thể truy cập trực tiếp trong khi kết quả tra cứu trên Central Search chưa được cập nhật.

Sonatype mô tả chỉ mục đứng sau giao diện Central Search thường được cập nhật trong vòng vài phút sau khi component mới được publish. Đây là khoảng thời gian thông thường, không phải cam kết rằng mọi truy vấn sẽ phản ánh ngay lập tức.

Khi không thấy kết quả:

1. Xác nhận deployment thực sự ở trạng thái PUBLISHED.
2. Tạo URL trực tiếp từ GAV và GET POM/JAR.
3. Kiểm tra đúng artifactId và version trong query tìm kiếm.
4. Tìm bằng groupId, artifactId hoặc tọa độ đầy đủ; loại bỏ khoảng trắng và ký tự gõ nhầm.
5. Thử lại Central Search sau một khoảng chờ hợp lý.
6. Nếu sau **4 giờ kể từ khi release** kết quả vẫn không có trên central.sonatype.com hoặc metadata không nhất quán, thu thập bằng chứng và liên hệ Central Support.

Ngưỡng 4 giờ là hướng dẫn hỗ trợ của Sonatype để báo cáo kết quả phát hành chưa xuất hiện hoặc không nhất quán trên Central Search. Không nên chờ tới mốc này nếu direct repository access đang trả lỗi nghiêm trọng, artifact sai nội dung hoặc có dấu hiệu phát hành nhầm; các lỗi đó cần được điều tra ngay.

## 8. Đừng nhầm Central Search với local Maven index của IDE

Một nguồn nhầm lẫn phổ biến là chỉ mục Maven Central mà IDE hoặc công cụ tải về để tìm kiếm offline.

Maven Central cung cấp Lucene-format repository index trong thư mục:

~~~text
https://repo.maven.apache.org/maven2/.index/
~~~

Index này phục vụ IDE, công cụ offline và các phần mềm xây dựng cơ sở dữ liệu artifact cục bộ. Tài liệu Sonatype hiện mô tả full index được cập nhật theo chu kỳ khoảng **hai tuần**; nó không phản ánh các component mới theo thời gian thực.

Vì vậy, có ba trải nghiệm tìm kiếm khác nhau:

| Cơ chế | Dữ liệu | Nhịp cập nhật/đặc điểm |
| --- | --- | --- |
| Central Search web | Chỉ mục dịch vụ Central Search. | Thường cập nhật trong vài phút sau publish theo tài liệu Sonatype; báo support nếu sau 4 giờ vẫn thiếu. |
| Local Maven/Lucene index | Bản index tải về và cache trong IDE hoặc tool. | Index Central full được cập nhật theo chu kỳ khoảng hai tuần; máy người dùng còn phụ thuộc thời điểm refresh. |
| Dependency resolution bằng GAV | Truy vấn trực tiếp POM/JAR qua repository URL. | Không cần full-text search index; cần tọa độ đúng và file truy cập được. |

Một IDE có thể không gợi ý artifact mới trong hộp thoại tìm kiếm vì local index chưa refresh, trong khi khai báo đầy đủ GAV trong POM vẫn resolve thành công. Đừng yêu cầu nhóm phát hành upload lại chỉ vì IDE autocomplete chưa hiển thị version mới.

Cũng không nên tải full Central index liên tục để kiểm tra một release. Full index lớn, được cập nhật theo chu kỳ; hãy dùng Central Search hoặc truy cập trực tiếp theo GAV cho phép kiểm chứng release đơn lẻ.

## 9. Quy trình chẩn đoán theo kết quả quan sát

Bảng dưới đây giúp chọn đúng nhánh điều tra:

| Portal | Direct GET POM/JAR | Consumer | Central Search | Diễn giải và hành động |
| --- | --- | --- | --- | --- |
| Chưa PUBLISHED | 404 | Fail | Không có | Release chưa hoàn tất hoặc đang chờ; kiểm tra deployment state và approval. |
| PUBLISHED | 200 | Pass | Chưa có | Artifact đã được phân phối và dùng được; chờ indexing, kiểm tra lại Search. |
| PUBLISHED | 404 | Fail | Không có | Kiểm tra GAV/path, CDN/repository propagation và trạng thái dịch vụ; retry có backoff, sau đó liên hệ support nếu kéo dài. |
| PUBLISHED | 200 | Fail | Có | File truy cập được nhưng POM/dependency/API có thể sai hoặc không tương thích; xem dependency tree và consumer log. |
| PUBLISHED | 200 | Pass | Không có sau 4 giờ | Thu thập GAV, URL, deployment ID và thời điểm publish; mở yêu cầu Central Support về Search results. |
| PUBLISHED | 403/429 | Fail | Có hoặc không | Điều tra network/rate limit/egress IP; kết quả Search không chứng minh mọi client đều tải được. |
| PUBLISHED | 200 | Pass | Có | Các lớp kiểm chứng chính đã đạt; lưu release evidence. |

Không có một phép thử duy nhất thay thế toàn bộ các lớp. Ví dụ Search có kết quả nhưng JAR trả 404 có thể chỉ ra URL sai, version/classifier không tồn tại hoặc vấn đề phân phối; ngược lại, POM/JAR tải và consumer test thành công nhưng Search chưa có kết quả thường là độ trễ indexing.

## 10. Kiểm tra trạng thái dịch vụ và môi trường mạng

Nếu nhiều artifact không tải được, đừng mặc định release cụ thể có lỗi. Hãy kiểm tra trạng thái Central và môi trường mạng:

- Mở [Central Repository Status](https://status.maven.org/) để xem sự cố đang được báo cáo.
- Thử truy cập một artifact đã tồn tại và ổn định để phân biệt lỗi của release mới với lỗi kết nối chung.
- Kiểm tra proxy, firewall, DNS, TLS và egress IP của máy chạy build.
- Nếu gặp 429, giảm request lặp, cache dependency bằng repository manager và xem hướng dẫn rate limit.
- Nếu gặp 403, lưu full response, endpoint, egress IP và bối cảnh traffic để điều tra.
- Nếu chỉ IDE search thất bại nhưng Maven CLI resolve thành công, kiểm tra local index và cấu hình search service của IDE.

Tài liệu Central Status khuyến nghị kiểm tra status page trước, sau đó phân biệt mạng nội bộ chặn truy cập, Central thực sự không khả dụng hoặc IP bị hạn chế. Không dùng một request từ laptop để kết luận runner CI có cùng đường mạng; hãy kiểm tra từ chính môi trường phát sinh lỗi.

## 11. Chuẩn bị bằng chứng khi liên hệ Central Support

Sonatype hướng dẫn liên hệ Central Support nếu release đã công bố nhưng kết quả chưa xuất hiện trên central.sonatype.com sau 4 giờ hoặc có metadata không nhất quán. Khi gửi yêu cầu, chuẩn bị:

| Bằng chứng | Nội dung |
| --- | --- |
| GAV | groupId, artifactId, version chính xác. |
| Deployment | Deployment ID, deployment name và state PUBLISHED. |
| Thời điểm | Thời điểm Portal báo PUBLISHED và múi giờ. |
| Repository URL | URL trực tiếp của POM/JAR và kết quả HTTP. |
| Search | Truy vấn Central Search đã dùng, thời điểm tìm và ảnh chụp/kết quả. |
| Consumer | Maven/Gradle version, môi trường và log resolve/test nếu có. |
| Network | Egress IP, proxy và endpoint nếu direct access bị lỗi. |
| Integrity | Checksum đã tính và thông tin sai lệch nếu có. |

Không gửi Central user token, mật khẩu, Authorization header, GPG private key hoặc passphrase cho support. Sonatype nói rõ bộ phận hỗ trợ không yêu cầu các credential bí mật này; nếu gửi nhầm, token có thể bị thu hồi và phải tạo lại.

## 12. Bài thực hành: release tải được nhưng chưa tìm thấy

Một nhóm Acme phát hành:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

Central Publisher Portal hiển thị deployment PUBLISHED lúc 09:00. Lúc 09:08:

- URL POM trả HTTP 200.
- URL JAR trả HTTP 200.
- Maven consumer dùng local repository mới resolve được dependency và test thành công.
- Central Search chưa hiển thị version 1.6.0.
- IDE của một developer cũng chưa gợi ý version này trong hộp thoại tìm kiếm.

**Câu hỏi:**

1. Có đủ bằng chứng để kết luận artifact đã được phát hành và có thể tiêu thụ trong kịch bản thử nghiệm không?
2. Vì sao Central Search và IDE chưa hiển thị version mới?
3. Có nên chạy lại publish hoặc tăng version ngay không?
4. Nếu sau 4 giờ Central Search vẫn không hiển thị, cần gửi những thông tin gì cho Sonatype?
5. Nếu Maven consumer trên CI khác vẫn trả 403, điều đó có phủ nhận kết quả PUBLISHED không?

**Hướng giải:**

1. Có. Portal đã PUBLISHED, POM/JAR tải được và consumer test trong môi trường sạch đã thành công. Đây là bằng chứng cho publication và khả năng tiêu thụ trong môi trường đã thử.
2. Central Search có thể đang chờ cập nhật chỉ mục; IDE có thể đang dùng local Maven index cũ hoặc chưa refresh. Đây là hai cơ chế tìm kiếm riêng.
3. Không. Upload lại hoặc phát hành version khác không giải quyết độ trễ indexing và có thể tạo release trùng hoặc gây nhầm lẫn. Tiếp tục theo dõi Search và giữ bằng chứng hiện có.
4. Gửi GAV, deployment ID, thời điểm PUBLISHED, URL POM/JAR, truy vấn Search, kết quả HTTP và bằng chứng consumer. Không gửi token hoặc khóa riêng.
5. Không. PUBLISHED là trạng thái publication của Portal; 403 từ một consumer cho thấy request cụ thể bị từ chối ở lớp truy cập/mạng/chính sách. Kiểm tra egress IP, proxy, firewall và response từ chính CI runner.

## 13. Checklist nghiệm thu release

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Portal state | Deployment đạt PUBLISHED. |
| GAV | groupId, artifactId, version khớp release record. |
| Direct POM | GET URL POM thành công và nội dung đúng GAV/metadata. |
| Direct JAR | GET JAR thành công; file đọc được và kích thước hợp lý. |
| Classifier | Sources/Javadoc hoặc artifact bổ trợ được kiểm tra nếu đã phát hành. |
| Integrity | Checksum khớp; chữ ký được xác minh bằng fingerprint tin cậy nếu có yêu cầu. |
| Consumer | Maven/Gradle consumer độc lập resolve được dependency và chạy test. |
| Central Search | Ghi nhận kết quả tra cứu riêng; không dùng Search làm điều kiện thay thế direct GET. |
| Local index | Phân biệt cache/index của IDE với Central Search. |
| Delay/support | Nếu Search thiếu sau 4 giờ, có đủ bằng chứng để gửi Central Support. |
| Network | Nếu download fail, kiểm tra status page, proxy, firewall, egress IP và rate limit. |
| Release record | Lưu deployment ID, thời điểm, URL, checksum, log và consumer result. |

Một release được kiểm chứng tốt khi có bằng chứng từ Portal, repository và consumer; kết quả Central Search được ghi nhận như một lớp tra cứu riêng. Nếu artifact tải được theo GAV và consumer test thành công nhưng trang tìm kiếm chưa hiển thị, hãy xử lý như vấn đề indexing trước khi nghĩ tới upload lại. Khi quá thời gian hỗ trợ Sonatype công bố, gửi kèm GAV, deployment ID, thời điểm và kết quả truy cập để đội Central có thể điều tra chính xác.

## Tài liệu chính thức

- [Sonatype – What Happened to search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — Central Search thay thế giao diện search.maven.org và tần suất cập nhật chỉ mục.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — điều kiện liên hệ support khi kết quả chưa có sau 4 giờ và thông tin không được gửi như credential.
- [Sonatype – Central Status](https://central.sonatype.org/central-status/) — chẩn đoán lỗi truy cập repository, mạng nội bộ, CDN và egress IP.
- [Sonatype – 429 Maven Central Index Download Limits](https://central.sonatype.org/faq/429-maven-index/) — vai trò và chu kỳ cập nhật local Lucene index.
- [Apache Maven – Central Index](https://maven.apache.org/repository/central-index.html) — cấu trúc index và cách công cụ Maven sử dụng.
- [Sonatype – 429 Consumption Limits](https://central.sonatype.org/faq/429-error/) — chẩn đoán rate limit khi tải dependency từ Central.
