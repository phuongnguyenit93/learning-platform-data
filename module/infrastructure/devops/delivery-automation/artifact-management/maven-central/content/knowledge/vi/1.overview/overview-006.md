# Phân biệt quản lý artifact với lưu mã nguồn và triển khai ứng dụng

Trong một dự án JVM, lập trình viên có thể đưa mã lên Git, tạo tệp JAR, xuất bản thư viện lên Maven Central rồi dùng thư viện đó trong ứng dụng. Bốn hành động này liên quan với nhau nhưng giải quyết **những vấn đề khác nhau**. Một commit tồn tại trên Git không có nghĩa là người dùng đã tải được thư viện; một bản phát hành trên Maven Central cũng không có nghĩa là có ứng dụng đang chạy trong môi trường production.

Bài học này đặt **quản lý artifact** vào đúng vị trí trong chuỗi phát triển và phân phối phần mềm, đặc biệt với thư viện Java/Kotlin dùng Maven, Gradle và CI/CD.

## 1. Ba việc khác nhau trong vòng đời phần mềm

### 1.1. Lưu mã nguồn: quản lý cách phần mềm được tạo ra

Kho mã nguồn (source repository), thường được quản lý bằng Git, lưu lịch sử thay đổi của mã, cấu hình build, bài kiểm thử, tài liệu và các tệp cần thiết để phát triển dự án.

- **Đơn vị định danh:** repository, branch, commit hash và tag.
- **Câu hỏi cần trả lời:** Ai thay đổi gì, khi nào, vì sao? Mã nguồn của phiên bản này nằm ở commit nào?
- **Hoạt động chính:** commit, push, pull request, review, merge, tạo tag.
- **Người sử dụng trực tiếp:** lập trình viên, hệ thống kiểm thử và pipeline build.

Ví dụ, tag `v1.3.0` trỏ đến commit `a1b2c3d` của thư viện Java. Tag giúp xác định một trạng thái mã nguồn, nhưng tự nó **không tạo JAR, không ký JAR và không công bố JAR lên Maven Central**.

Git là công cụ phù hợp để cộng tác và theo dõi lịch sử mã nguồn. Việc đưa tệp JAR đã build vào một commit Git không thay thế quy trình phát hành dependency: người dùng vẫn thiếu cơ chế phân giải phiên bản, metadata phụ thuộc và xác thực bản phát hành như khi lấy thư viện từ kho artifact.

### 1.2. Quản lý artifact: quản lý kết quả có thể phân phối của build

**Artifact** là sản phẩm do quá trình build hoặc đóng gói tạo ra để lưu trữ, kiểm chứng và sử dụng ở bước tiếp theo. Với thư viện JVM, artifact thường là tệp `.jar` đi kèm tệp `.pom`, đôi khi có `-sources.jar`, `-javadoc.jar`, chữ ký và checksum.

**Artifact repository** là nơi người dùng hoặc công cụ build tìm và tải các sản phẩm đó. **Maven Central** là kho artifact công khai phổ biến cho hệ sinh thái JVM. Các kho nội bộ như Nexus hoặc Artifactory cũng có thể phục vụ vai trò này trong tổ chức.

- **Đơn vị định danh:** tọa độ Maven **GAV** gồm `groupId`, `artifactId` và `version`, kết hợp với extension/classifier khi cần xác định tệp cụ thể.
- **Câu hỏi cần trả lời:** Thư viện phiên bản nào có thể tải được? Metadata, dependency, bản phát hành và chữ ký có khớp nhau không?
- **Hoạt động chính:** đóng gói, kiểm tra metadata, ký, publish, lưu phiên bản, phân phối và kiểm chứng artifact.
- **Người sử dụng trực tiếp:** Maven, Gradle, pipeline CI/CD và các dự án khai báo dependency.

Ví dụ, tọa độ minh họa `com.example:currency-parser:1.3.0` định danh một phiên bản thư viện. Các thành phần có ý nghĩa khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| `groupId` | `com.example` | Nhóm hoặc namespace sở hữu thư viện; khi công bố lên Central phải có quyền với namespace tương ứng |
| `artifactId` | `currency-parser` | Tên module/thư viện trong nhóm |
| `version` | `1.3.0` | Phiên bản cụ thể mà consumer có thể yêu cầu |
| `packaging` | `jar` | Kiểu đóng gói; quyết định loại artifact chính |
| POM | `currency-parser-1.3.0.pom` | Metadata như tên, mô tả, license, nhà phát triển và khai báo dependency |
| Artifact chính | `currency-parser-1.3.0.jar` | Bytecode và tài nguyên để ứng dụng khác sử dụng |

Một bản phát hành Maven Central thường được tổ chức theo đường dẫn tương ứng với GAV, ví dụ minh họa:

~~~text
com/example/currency-parser/1.3.0/
  currency-parser-1.3.0.pom
  currency-parser-1.3.0.jar
  currency-parser-1.3.0-sources.jar
  currency-parser-1.3.0-javadoc.jar
  ... các chữ ký và tệp kiểm chứng liên quan
~~~

Cách tổ chức này giúp Maven/Gradle tìm đúng phiên bản và tải các thành phần cần thiết. Các tệp sources và Javadoc hỗ trợ tra cứu, gỡ lỗi và đáp ứng yêu cầu phát hành tương ứng; POM giúp công cụ biết những thư viện phụ thuộc nào cần được phân giải tiếp.

**Một release đã công bố lên Maven Central cần được xem là bất biến.** Nếu phát hiện lỗi, hãy sửa mã, build lại và phát hành phiên bản mới, ví dụ `1.3.1`. Không coi việc ghi đè JAR `1.3.0` bằng nội dung khác là cách cập nhật hợp lệ.

### 1.3. Triển khai ứng dụng: đưa phần mềm vào môi trường chạy

**Deployment** theo nghĩa vận hành là đưa một phiên bản ứng dụng tới nơi nó có thể thực thi, chẳng hạn máy ảo, máy chủ ứng dụng hoặc cụm Kubernetes.

- **Đơn vị định danh:** bản build hoặc image được triển khai, môi trường, release/deployment revision và thời điểm rollout.
- **Câu hỏi cần trả lời:** Phiên bản nào đang chạy ở staging hoặc production? Ứng dụng có khỏe không và có thể rollback không?
- **Hoạt động chính:** cấp cấu hình, triển khai, khởi chạy, health check, theo dõi, mở rộng và rollback.
- **Người sử dụng trực tiếp:** hệ thống vận hành, deployment pipeline và người sử dụng dịch vụ.

Ví dụ, ứng dụng `order-service` dùng `currency-parser:1.3.0` có thể được đóng gói thành container image rồi triển khai lên production. **Maven Central lưu thư viện để ứng dụng tải khi build; Maven Central không vận hành tiến trình `order-service`.**

Đối với một thư viện thuần túy, hành động phát hành lên Maven Central thường là đích đến của pipeline phân phối thư viện. Đối với một ứng dụng backend, deploy còn cần môi trường chạy, cấu hình và cơ chế kiểm tra hoạt động.

## 2. So sánh trực tiếp

| Khía cạnh | Lưu mã nguồn | Quản lý artifact | Triển khai ứng dụng |
|---|---|---|---|
| Đối tượng chính | Mã nguồn và lịch sử thay đổi | Bản đóng gói, POM, metadata, chữ ký | Phiên bản ứng dụng đang chạy và cấu hình môi trường |
| Công cụ tiêu biểu | Git, GitHub/GitLab | Maven Central, Nexus, Artifactory | Kubernetes, máy ảo, nền tảng hosting |
| Định danh cần ghi nhận | Commit hash, branch, tag | GAV, classifier/extension, checksum | Image digest hoặc build ID, môi trường, revision |
| Hành động tiêu biểu | `git push` | Publish một phiên bản JAR | Rollout ứng dụng sang staging/production |
| Bên tiêu thụ | Người phát triển, CI | Maven/Gradle, CI, dự án khác | Người dùng cuối, hệ thống gọi dịch vụ |
| Kiểm chứng | Review, test trên commit | Metadata, chữ ký, checksum, tải lại đúng GAV | Health check, metrics, log, smoke test |
| Kết quả mong muốn | Biết chính xác mã đã thay đổi | Tải được đúng artifact đã phát hành | Dịch vụ thực sự hoạt động |

Điểm chung là cả ba đều cần **khả năng truy vết**, nhưng chúng truy vết những thực thể khác nhau. Một quy trình tốt liên kết được commit tạo ra thư viện, GAV của artifact đã xuất bản và phiên bản ứng dụng thực sự triển khai.

## 3. Một ví dụ xuyên suốt: phát hành thư viện rồi sử dụng

Giả sử nhóm A phát triển thư viện Java `currency-parser`; nhóm B phát triển ứng dụng `order-service` cần dùng thư viện này.

~~~mermaid
flowchart TD
    A["Nhóm A: Git repository<br/>commit + tag v1.3.0"] --> B["CI thư viện<br/>test + build + tạo POM + ký"]
    B --> C["Bản phát hành<br/>com.example:currency-parser:1.3.0"]
    C --> D["Maven Central<br/>lưu và phân phối artifact"]
    D --> E["Nhóm B: Maven/Gradle<br/>phân giải dependency"]
    E --> F["CI ứng dụng<br/>test + build order-service"]
    F --> G["Kho image/bản build ứng dụng"]
    G --> H["Deployment pipeline<br/>triển khai staging/production"]
~~~

Quy trình diễn ra như sau:

1. **Nhóm A lưu nguồn:** sửa mã, review, chạy test, merge và tạo tag `v1.3.0` trên commit đã chốt.
2. **CI của thư viện build:** biên dịch, chạy test, đóng gói JAR, tạo POM và các tài liệu/artifact đi kèm theo yêu cầu công bố.
3. **Nhóm A publish:** xác thực quyền namespace, cung cấp metadata POM đầy đủ, ký các tệp cần ký và gửi bundle qua quy trình phát hành Maven Central đang được sử dụng.
4. **Nhóm A verify:** kiểm tra trạng thái bản phát hành, phân giải lại GAV từ repository và xác nhận artifact, POM, dependency, chữ ký hoặc checksum phù hợp.
5. **Nhóm B khai báo dependency:** Maven/Gradle tải thư viện phiên bản `1.3.0` để biên dịch hoặc chạy ứng dụng.
6. **Nhóm B deploy ứng dụng:** pipeline riêng build `order-service`, tạo bản chạy/image và rollout lên staging hoặc production.

Giữa bước 4 và bước 6 có thể cách nhau vài ngày hoặc nhiều tháng. Một thư viện đã phát hành có thể được nhiều ứng dụng sử dụng, hoặc chưa được ứng dụng nào dùng. Vì vậy không được dùng trạng thái “published” của thư viện để suy ra trạng thái “deployed” của một ứng dụng.

### 3.1. Consumer dùng Maven

Trong file `pom.xml` của ứng dụng tiêu thụ:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>currency-parser</artifactId>
        <version>1.3.0</version>
    </dependency>
</dependencies>
~~~

Maven đọc tọa độ và metadata liên quan để tìm artifact trong các repository được cấu hình. Tọa độ trên chỉ là **ví dụ minh họa**, không khẳng định có thư viện thật mang tên đó trên Central.

### 3.2. Consumer dùng Gradle Kotlin DSL

Trong `build.gradle.kts`:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:currency-parser:1.3.0")
}
~~~

Lệnh build của consumer sử dụng artifact đã xuất bản. Việc khai báo `mavenCentral()` hoặc tải dependency **không phát hành** thư viện mới lên Central và cũng **không triển khai** ứng dụng.

### 3.3. Chỗ dễ nhầm: tên lệnh Maven `deploy`

Các mục tiêu trong vòng đời Maven có nghĩa cụ thể:

| Lệnh | Kết quả trong dự án thư viện |
|---|---|
| `mvn package` | Đóng gói artifact trong thư mục build của dự án |
| `mvn install` | Đưa artifact vào **local Maven repository** trên máy chạy lệnh, thường ở `~/.m2/repository` |
| `mvn deploy` | Chạy phase `deploy` của Maven, vốn dùng để đưa artifact tới remote repository đã cấu hình |

**`mvn deploy` ở đây là triển khai artifact đến một kho Maven, không phải deploy ứng dụng lên máy chủ sản xuất.** Quy trình công bố Maven Central hiện hành có thể dùng plugin và bước xác nhận bản phát hành riêng của Central Publishing Portal; không thể suy ra rằng gọi `mvn deploy` mặc định sẽ tự xuất bản thành công lên Central.

Để triển khai `order-service` trong Kubernetes, pipeline có thể dùng công cụ vận hành như `kubectl`, Helm hoặc hệ thống GitOps. Đây là một luồng công việc khác, dù cả hai luồng đều thường được tự động hóa bởi CI/CD.

## 4. Quản lý artifact bao gồm những trách nhiệm nào?

Quản lý artifact có phạm vi rộng hơn “tạo ra một file JAR”. Một quy trình phát hành thư viện JVM đáng tin cậy cần xử lý các vấn đề sau.

### 4.1. Định danh và phiên bản

GAV phải ổn định, duy nhất trong namespace được sở hữu và được ghi rõ trong tài liệu. Một khi consumer phụ thuộc vào `com.example:currency-parser:1.3.0`, họ kỳ vọng mọi lần phân giải phiên bản này đều nhận cùng một nội dung phát hành.

- Dùng phiên bản release riêng cho từng lần thay đổi cần công bố.
- Tránh ghi đè một phiên bản đã phát hành.
- Phân biệt release ổn định với các bản `SNAPSHOT` phục vụ phát triển. Maven Central dùng để phân phối release; `SNAPSHOT` thường được giữ trong kho hỗ trợ snapshot riêng.

### 4.2. Metadata và dependency

POM không chỉ chứa tên file. Nó cung cấp thông tin nhận diện, mô tả, URL dự án, license, nhà phát triển, SCM và quan hệ phụ thuộc. Nếu POM thiếu hoặc khai báo sai dependency, consumer có thể tải được JAR nhưng build thất bại vì thiếu class hoặc chọn nhầm phiên bản.

Đối với Maven Central, nhóm phát hành cần bảo đảm quyền namespace và cung cấp bộ metadata, artifact, chữ ký theo quy định của quy trình xuất bản đang áp dụng.

### 4.3. Tính toàn vẹn và nguồn gốc

Checksum giúp phát hiện byte tải về không đúng với byte mong đợi. Chữ ký số cho phép kiểm chứng theo khóa ký tin cậy rằng artifact gắn với bên ký và nội dung chưa bị thay đổi sau khi ký; **chữ ký không tự chứng minh mã nguồn không có lỗ hổng**.

Khi điều tra sự cố, khả năng truy vết nên trả lời được các câu hỏi: bản phát hành được tạo từ commit nào, pipeline nào chạy, ai có quyền phát hành, bản build có được kiểm thử không và consumer đã tải GAV nào. Có thể bổ sung build provenance/SBOM theo mức độ quản trị của tổ chức.

### 4.4. Phân phối và kiểm chứng sau publish

Một job CI báo “build thành công” mới chứng minh bước build đã hoàn thành. Cần xác minh riêng việc bản phát hành được kho nhận và xuất hiện để consumer truy cập:

- Tọa độ GAV tồn tại và phiên bản đã được công bố.
- JAR, POM và các tệp đi kèm có thể được phân giải.
- Nội dung metadata phù hợp với release dự định.
- Thư viện có thể được thử dùng trong một dự án consumer sạch, thông qua repository phân phối thực tế.

Với Maven Central, có thể có giai đoạn xử lý và đồng bộ giữa thời điểm gửi bundle với lúc dependency phân giải được ở mọi nơi. Pipeline cần theo dõi kết quả xuất bản và kiểm chứng, thay vì chỉ tin vào kết quả đóng gói.

## 5. Tách trách nhiệm trong CI/CD

Pipeline có thể gồm các giai đoạn nối tiếp, nhưng tiêu chí thành công của mỗi giai đoạn khác nhau.

| Giai đoạn | Input | Output/điều kiện hoàn thành |
|---|---|---|
| Source | Commit hoặc tag đã chọn | Có revision chính xác để build |
| Build & test | Source, công cụ build, dependency | Test đạt; tạo JAR/POM và tệp liên quan |
| Publish library | Artifact đã kiểm tra, metadata, quyền namespace, khóa ký | Release được Maven Central chấp nhận và có thể kiểm chứng |
| Consume | GAV cố định, repository cấu hình | Ứng dụng tải được dependency để build |
| Deploy application | Bản build/image ứng dụng và cấu hình môi trường | Bản mới chạy đạt health check trong môi trường mục tiêu |

**Không phải pipeline nào cũng cần đủ năm giai đoạn.** Dự án thư viện có thể kết thúc ở publish/verify. Dự án ứng dụng có thể chỉ consume dependency rồi deploy. Một thư viện nội bộ có thể được publish lên kho riêng, không lên Maven Central.

Khi các nhóm phối hợp, nên ghi nhận quan hệ giữa các phiên bản:

~~~text
Git commit của thư viện
    a1b2c3d, tag v1.3.0
        |
        v
Artifact thư viện
    com.example:currency-parser:1.3.0
        |
        v
Ứng dụng sử dụng dependency
    order-service build 2026.11.30.1
        |
        v
Triển khai ứng dụng
    production, image digest sha256:..., revision N
~~~

Commit hash, GAV và image digest không hoán đổi cho nhau. Chúng liên kết các bước nhưng định danh các đối tượng khác nhau. Khi rollback ứng dụng, nhóm vận hành thường chọn lại bản build hoặc image đã biết chạy tốt; hành động đó **không yêu cầu sửa hoặc xóa release Maven Central**.

## 6. Những nhận định dễ nhầm và cách hiểu đúng

| Nhận định | Cách hiểu đúng |
|---|---|
| “Đã `git push` nghĩa là thư viện đã phát hành.” | Git chỉ nhận mã nguồn. Cần build, publish và verify artifact riêng. |
| “Tag `v1.3.0` chính là dependency phiên bản `1.3.0`.” | Tag là tham chiếu tới commit; dependency là tọa độ và nội dung artifact đã xuất bản. Pipeline phải liên kết chúng. |
| “JAR ở trong Git thì Maven/Gradle tự tìm được.” | Consumer cần artifact repository hoặc cấu hình phụ thuộc tệp riêng. Git repository không mặc nhiên cung cấp cơ chế phân giải Maven GAV. |
| “Chạy `mvn install` là public lên Maven Central.” | `install` chỉ ghi vào local repository của môi trường chạy lệnh. |
| “Chạy `mvn deploy` nghĩa là ứng dụng đã chạy trên server.” | Trong Maven, phase `deploy` nhằm đưa artifact tới remote repository; deploy runtime là quá trình khác. |
| “Publish thành công là production đã dùng version mới.” | Consumer phải chủ động cập nhật dependency, build và rollout ứng dụng tương ứng. |
| “Có checksum/chữ ký là thư viện chắc chắn an toàn.” | Chúng hỗ trợ kiểm chứng tính toàn vẹn và nguồn gốc theo cơ chế tin cậy phù hợp; vẫn cần kiểm thử và đánh giá bảo mật. |
| “Nếu phát hiện lỗi, thay nội dung JAR cùng version là đủ.” | Release công khai phải giữ tính bất biến; khắc phục bằng release mới và cho consumer cập nhật. |

## 7. Bài thực hành tư duy

Một dự án có repository Git `currency-parser`, pipeline build sinh ra `target/currency-parser-1.3.0.jar`, và một ứng dụng `order-service` chạy ở production. Hãy xác định bước cần làm trong từng trường hợp:

1. **Muốn biết ai sửa thuật toán làm tròn:** tra commit, diff, pull request và lịch sử review trong Git.
2. **Muốn nhóm khác khai báo `com.example:currency-parser:1.3.0`:** công bố đúng bộ artifact, POM và metadata lên Maven Central qua quy trình được ủy quyền; sau đó kiểm chứng consumer tải được.
3. **Muốn chứng minh bản tải về đúng bản release:** đối chiếu GAV, metadata, checksum/chữ ký theo chính sách tin cậy và nguồn gốc build.
4. **Muốn `order-service` dùng thư viện đã sửa:** tạo release mới (ví dụ `1.3.1`), cập nhật dependency của ứng dụng, chạy test, build lại và triển khai ứng dụng.
5. **Muốn biết production đang dùng phiên bản nào:** xem deployment revision hoặc image đang chạy, đối chiếu với build manifest và dependency đã khóa của bản build đó; không chỉ xem tag mới nhất trong Git.

Có thể tự kiểm tra bằng ba câu hỏi: *Đối tượng đang xét là mã nguồn, gói phân phối hay tiến trình đang chạy? Định danh nào chứng minh đúng phiên bản? Hệ thống nào lưu và kiểm chứng đối tượng đó?*

Khi phân biệt được ba lớp này, nhóm phát triển sẽ thiết kế pipeline Maven/Gradle rõ ràng hơn: Git quản lý lịch sử tạo ra thư viện, Maven Central phân phối phiên bản thư viện có metadata và nguồn gốc kiểm chứng được, còn hệ thống triển khai chịu trách nhiệm đưa ứng dụng thực sự hoạt động trong môi trường đích.
