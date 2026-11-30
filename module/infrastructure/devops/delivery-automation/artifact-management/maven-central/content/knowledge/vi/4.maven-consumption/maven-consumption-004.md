# Phân biệt tải phụ thuộc, cài vào kho cục bộ và xuất bản lên kho từ xa

Trong Maven, ba thao tác **tải phụ thuộc (resolve/download)**, **cài artifact vào kho cục bộ (install)** và **xuất bản artifact lên kho từ xa (deploy/publish)** có thể cùng liên quan đến một tệp JAR và POM, nhưng giải quyết ba nhu cầu hoàn toàn khác nhau. Sự nhầm lẫn thường xuất hiện khi dự án chạy được trên máy lập trình viên nhờ `mvn install` nhưng lại thất bại trên CI hoặc máy của thành viên khác.

Giả sử nhóm A phát triển thư viện JVM `com.example.libs:price-calculator:1.2.0`, còn nhóm B phát triển ứng dụng cần thư viện đó. Nếu nhóm A chỉ chạy `mvn install`, artifact có trong local repository **của máy nhóm A**. Nhóm B không thể tự động tải thư viện từ máy A qua Maven Central. Để phân phối thư viện cho các consumer độc lập, nhóm A phải xuất bản artifact đến một remote repository mà họ có quyền sử dụng và người tiêu thụ có thể truy cập.

Bài học thuộc chương **Sử dụng với Maven** và đặt ba thao tác vào quy trình phát hành thư viện JVM có định danh GAV, POM, chữ ký, quyền namespace và kiểm chứng phát hành trên Maven Central.

## 1. Phân biệt ba thao tác bằng mục đích

| Hoạt động | Ai thường thực hiện? | Câu hỏi cần giải quyết | Kết quả |
|---|---|---|---|
| **Resolve/download dependency** | Dự án tiêu thụ artifact | “Tôi cần thư viện nào, phiên bản nào và lấy ở đâu?” | Maven tìm artifact ở local repository, sau đó tải từ remote repository khi cần |
| **Install artifact** | Dự án tạo artifact hoặc người cài JAR thủ công | “Làm sao để dự án khác trên **cùng máy/môi trường** dùng bản build này qua GAV?” | Artifact và POM được cài vào local Maven repository |
| **Deploy/publish artifact** | Dự án phát hành thư viện và pipeline CI/CD | “Làm sao để những máy khác tải bản phát hành?” | Artifact và metadata được chuyển đến remote repository theo quyền và quy trình phát hành |

Ba lệnh tiêu biểu:

~~~bash
# Trong ứng dụng consumer: có thể kích hoạt resolve và tải dependency
mvn test

# Trong dự án thư viện: package và cài artifact vào kho cục bộ
mvn clean install

# Trong dự án thư viện: chạy lifecycle đến phase deploy
mvn clean deploy
~~~

`mvn deploy` trong lifecycle Maven có nghĩa là **triển khai artifact đến kho từ xa**, không có nghĩa triển khai một ứng dụng đang chạy trên máy chủ hay Kubernetes. Đặc biệt, việc phát hành lên **Maven Central** bằng Central Publishing Portal có công cụ và quy trình riêng, nên không thể giả định chạy `mvn deploy` mặc định sẽ tự đưa thư viện lên Central.

~~~mermaid
flowchart LR
    subgraph P["Publisher: dự án thư viện"]
      A["Mã nguồn + pom.xml"] --> B["Build/package"]
      B --> J["JAR + POM"]
    end
    J -->|install| L1["Local repository<br/>của publisher"]
    J -->|publish/deploy| R["Remote repository<br/>kho nội bộ hoặc Maven Central"]
    R -->|resolve/download| L2["Local repository<br/>của consumer"]
    L2 --> C["Ứng dụng Maven<br/>khai báo dependency"]
~~~

Khi publisher và consumer chạy trên cùng một máy, chúng có thể cùng dùng một local repository. Tuy nhiên, điều đó **không chứng minh artifact đã có trên remote repository**.

## 2. Ba nơi chứa artifact và phạm vi sử dụng

### 2.1. Thư mục kết quả build `target/`

Trong dự án có `<packaging>jar</packaging>`, chạy:

~~~bash
mvn clean package
~~~

sẽ thực hiện các bước phù hợp trong lifecycle và thông thường tạo:

~~~text
price-calculator/
  pom.xml
  src/
  target/
    classes/
    price-calculator-1.2.0.jar
~~~

Tệp `target/price-calculator-1.2.0.jar` là kết quả đóng gói. Nó chưa mặc nhiên trở thành dependency có thể phân giải bằng GAV cho một dự án ở máy khác. Maven vẫn cần metadata POM, nơi lưu artifact và cấu hình repository thích hợp.

### 2.2. Local Maven repository

Local repository thường nằm ở:

- Linux/macOS: `~/.m2/repository`.
- Windows: `%USERPROFILE%\.m2\repository`.
- Có thể đổi bằng cấu hình Maven hoặc tùy chọn `-Dmaven.repo.local=<duong-dan>`.

Với GAV `com.example.libs:price-calculator:1.2.0`, một cấu trúc thường gặp là:

~~~text
.m2/repository/
  com/example/libs/price-calculator/1.2.0/
    price-calculator-1.2.0.pom
    price-calculator-1.2.0.jar
    ... metadata/tracking files
~~~

Local repository lưu các dependency **đã tải từ remote** và những artifact **được cài bởi lệnh install**. Cùng thấy tệp trong `.m2` chưa đủ để xác định nguồn gốc: có thể là bản tải từ Central, bản build vừa cài local hoặc một JAR được cài thủ công.

Local repository thông thường gắn với tài khoản và môi trường đang chạy Maven. Một runner CI ngắn hạn có thể có cache riêng hoặc cache bị xóa sau job. Vì thế `mvn install` trên máy của tác giả không có nghĩa máy CI hoặc máy người dùng khác có cùng GAV.

### 2.3. Remote artifact repository

Remote repository là kho phân phối artifact qua mạng. Ví dụ:

- **Maven Central:** nơi dùng để tải các thư viện JVM công khai và công bố các release theo quy trình của Central.
- **Kho nội bộ doanh nghiệp:** Nexus Repository, Artifactory hoặc repository tương thích Maven dành cho module nội bộ.
- **Kho snapshot:** nơi có chính sách cho các phiên bản đang phát triển, tách biệt với release ổn định tùy tổ chức.

Remote repository dùng **đọc dependency** và remote repository dùng **ghi artifact** có thể khác nhau về URL, thông tin xác thực, quyền và chính sách. Cấu hình nơi tìm dependency không tự động cấp quyền publish.

## 3. Tải phụ thuộc khi Maven đóng vai consumer

### 3.1. Khai báo dependency trong `pom.xml`

Giả sử ứng dụng `checkout-service` cần thư viện `price-calculator`. Trong POM của ứng dụng:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.libs</groupId>
        <artifactId>price-calculator</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
~~~

Tọa độ chỉ là ví dụ, không khẳng định artifact này đang tồn tại trên Maven Central.

Khi chạy `mvn test`, Maven xác định tập dependency cần thiết từ POM, parent POM, `dependencyManagement`, BOM và các phụ thuộc bắc cầu rồi phân giải artifact. Ở mức khái quát, Maven:

1. Xem tọa độ và phiên bản cần sử dụng.
2. Kiểm tra artifact/metadata sẵn có ở local repository.
3. Nếu cần, tra cứu remote repository hiệu lực theo cấu hình, mirror, proxy và chính sách update.
4. Tải các tệp cần thiết về local repository, rồi sử dụng chúng trong quá trình build.

Ngoài thư viện của dự án, Maven cũng có thể phải tải **plugin** và các dependency của plugin. Vì vậy thấy log “Downloading” khi chạy một lệnh Maven không có nghĩa lệnh đó đang phát hành thư viện.

### 3.2. Các lệnh giúp kiểm tra dependency

~~~bash
# Xem cây dependency hiệu lực của dự án
mvn dependency:tree

# Thử phân giải một GAV cụ thể
mvn dependency:get -Dartifact=com.example.libs:price-calculator:1.2.0

# Chạy test và để Maven tự phân giải dependency cần thiết
mvn test
~~~

`dependency:get` yêu cầu tải/phân giải artifact có tọa độ đã chỉ định và có thể lưu các tệp vào local repository. Nó **không cài một bản build mới của dự án hiện tại** và **không upload thư viện lên remote**.

Nếu Maven không tìm thấy GAV, hãy kiểm tra: `groupId`, `artifactId`, `version`, URL repository, mirror, mạng, credentials và chính sách offline. Không nên lập tức chạy `mvn install` để “khắc phục” lỗi của CI vì có thể chỉ đang che giấu một release chưa hề được phân phối.

### 3.3. Khi nào Maven không tải qua mạng?

~~~bash
# Chỉ dùng artifact và plugin đã có ở local
mvn -o verify

# Kiểm tra cập nhật snapshot và các release trước đó bị báo thiếu
mvn -U verify
~~~

`-o` (offline) yêu cầu Maven không truy cập remote. Lệnh thất bại nếu một dependency hoặc plugin cần thiết chưa có ở local. `-U` có tác dụng liên quan đến chính sách cập nhật snapshot và bản release từng không tìm được; đây **không phải lệnh cưỡng bức thay thế mọi JAR release đang cache**.

Nếu muốn kiểm tra dự án thật sự lấy được dependency từ remote, có thể dùng một local repository tách biệt:

~~~bash
mvn -Dmaven.repo.local=./.m2-consumer-check clean verify
~~~

Lần chạy đầu sẽ cần tải các plugin và dependency thích hợp. Với cách đặt thư mục trong dự án, hãy đưa thư mục cache thử nghiệm này vào `.gitignore` hoặc chọn một đường dẫn ngoài repository. Việc kiểm tra chỉ có ý nghĩa khi các remote repository/credentials cần thiết đã được cấu hình.

### 3.4. Ngoại lệ quan trọng: build nhiều module trong reactor

Giả sử một project có parent/aggregator cùng hai module:

~~~text
workspace/
  pom.xml
  price-calculator/pom.xml
  checkout-service/pom.xml
~~~

Nếu `checkout-service` phụ thuộc `price-calculator` và chúng cùng tham gia reactor, Maven có thể cung cấp artifact giữa các module ngay trong **cùng lần build**:

~~~bash
mvn -pl checkout-service -am verify
~~~

`-pl` chọn project cần build; `-am` chọn thêm các module reactor cần thiết. Khi cấu hình đúng, không nhất thiết phải chạy `mvn install` cho thư viện trước và cũng chưa có thao tác publish đến remote. Đó là một lý do khác khiến “monorepo build thành công” không chứng minh thư viện đã có trên Maven Central.

## 4. Cài artifact vào local repository với `mvn install`

`install` là một phase thuộc lifecycle Maven. Với dự án thư viện JAR thông thường:

~~~bash
mvn clean install
~~~

Maven thực hiện các phase cần thiết trước `install` theo lifecycle và cấu hình plugin (chẳng hạn compile, test, package), sau đó cài artifact cùng POM vào local repository.

~~~text
Dự án thư viện
  target/price-calculator-1.2.0.jar
             |
             | mvn install
             v
Local repository
  ~/.m2/repository/com/example/libs/price-calculator/1.2.0/
    price-calculator-1.2.0.jar
    price-calculator-1.2.0.pom
~~~

Sau đó, một ứng dụng Maven khác **trên cùng môi trường** có thể khai báo GAV đó và dùng artifact đã cài, kể cả khi GAV chưa tồn tại trên remote.

### 4.1. Khi nào nên install?

`mvn install` phù hợp với việc thử một phiên bản thư viện đang phát triển, tích hợp hai repository trên cùng máy, hoặc kiểm tra sơ bộ một bản build trước khi phát hành. Ví dụ:

~~~bash
# Trong source repository của thư viện price-calculator
mvn clean install

# Trong source repository checkout-service trên cùng máy
mvn test
~~~

Nếu ứng dụng build thành công, kết quả chỉ chứng minh **cặp dự án dùng được với môi trường hiện tại**. Muốn chứng minh consumer ở máy khác tải được, cần publish rồi thử trong môi trường sạch chỉ dựa vào remote dự kiến.

### 4.2. `install:install-file` cho JAR ngoài Maven

Với một file JAR được nhận từ nguồn khác, Maven Install Plugin cho phép cài thủ công vào local repository:

~~~bash
mvn install:install-file -Dfile=./libs/vendor-sdk.jar -DgroupId=com.example.vendor -DartifactId=vendor-sdk -Dversion=3.0.0 -Dpackaging=jar
~~~

Đây là thao tác **gán tọa độ cục bộ** cho file cụ thể. Nó không bảo đảm GAV này là tọa độ do nhà cung cấp công bố, cũng không cung cấp đầy đủ thông tin dependency nếu thiếu POM thật. Một consumer bên ngoài sẽ không tự tải được JAR đó chỉ vì đã có lệnh install trên máy người phát triển.

### 4.3. Cùng nằm trong `.m2` nhưng khác nguồn gốc

| Vấn đề | Artifact Maven tải về | Artifact Maven install |
|---|---|---|
| Nguồn nội dung | Remote repository được cấu hình | Kết quả build hoặc file cài thủ công |
| Cách xuất hiện ở local | Resolve và download | Install plugin |
| Có chắc đã được publish? | Phụ thuộc remote nguồn tải | **Không** |
| Máy khác có tự lấy được không? | Có nếu truy cập được remote chứa artifact | Chỉ nếu artifact cũng được phân phối riêng |
| Nguy cơ | Cấu hình sai repository/phiên bản | Bản local che khuất release còn thiếu hoặc khác nội dung |

Việc cài một JAR được sửa thủ công bằng **cùng GAV** với release công khai có thể gây kết quả khác nhau giữa các máy. Khi debug, nên xem chính xác nguồn artifact và thử với cache riêng để bảo đảm khả năng tái lập.

## 5. Xuất bản artifact lên remote bằng `mvn deploy`

### 5.1. Phase `deploy` chạy sau `install`

Trong lifecycle Maven mặc định, thứ tự các giai đoạn chính của một dự án JAR có thể hình dung:

~~~mermaid
flowchart LR
    A["validate"] --> B["compile"]
    B --> C["test"]
    C --> D["package"]
    D --> E["verify"]
    E --> F["install"]
    F --> G["deploy"]
~~~

Khi chạy:

~~~bash
mvn clean deploy
~~~

Maven chạy lifecycle đến phase `deploy`; những bước cần thiết trước đó bao gồm cả install. Nếu dự án được cấu hình để dùng Maven Deploy Plugin với một remote repository nhận upload, plugin gửi artifact và metadata phù hợp lên kho đích.

Một lượt `mvn install` **không tự chạy phase `deploy`**. Ngược lại, một lượt `mvn deploy` thông thường đã đi qua phase install trong lifecycle trước khi thực hiện remote deployment.

Lưu ý: từng plugin, profile, packaging hay extension có thể thay đổi công việc trong các phase. Khi đánh giá release, cần xem cấu hình thực tế và trạng thái hoàn thành bước upload.

### 5.2. Cấu hình remote repository nội bộ

Trong POM của **dự án publisher**, ví dụ cấu hình điểm đến cho Maven Deploy Plugin:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://artifacts.example.org/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://artifacts.example.org/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

URL là địa chỉ minh họa, không phải repository đang hoạt động. Cấu hình trên phù hợp cho kho từ xa có hỗ trợ giao thức và plugin deploy tương ứng; không tự biến repository đó thành Maven Central.

Thông tin xác thực nên tách khỏi POM và lưu trong `settings.xml` của máy người phát hành hoặc runner CI:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Bộ biến môi trường trên chỉ minh họa cách tham chiếu secrets. Pipeline thực tế phải cấp thông tin đăng nhập qua cơ chế bảo mật phù hợp. **`id` trong `settings.xml` phải khớp `id` trong `distributionManagement`** để Maven tìm đúng credentials.

Release như `1.2.0` thường được gửi đến repository release; version có hậu tố `-SNAPSHOT` thường được gửi đến repository snapshot nếu được cấu hình. Các chính sách chấp nhận/ghi đè phụ thuộc kho đích, và bản release công khai nên được coi là bất biến.

### 5.3. Đọc remote và ghi remote là hai cấu hình khác nhau

- `<repositories>` và các mirror/profile tương ứng nói với Maven **tìm dependency cho consumer ở đâu**.
- `<distributionManagement>` cho biết **nơi Maven Deploy Plugin truyền thống gửi artifact của publisher**.
- `<servers>` trong `settings.xml` xác định thông tin xác thực liên quan đến server ID.
- `<pluginRepositories>` cấu hình nơi tải Maven plugin, không thay thế kho lưu artifact thông thường.

Ví dụ POM consumer có:

~~~xml
<repositories>
    <repository>
        <id>company-read</id>
        <url>https://artifacts.example.org/repository/public/</url>
    </repository>
</repositories>
~~~

Điều này giúp Maven biết kho nào có thể dùng để **đọc** dependency; nó **không** tự tạo quyền upload và không thay thế `distributionManagement` của publisher.

## 6. Phát hành lên Maven Central có gì riêng?

Maven Central đóng vai trò **remote repository công khai** cho dependency của dự án JVM. Tuy nhiên, quy trình xuất bản của Central có yêu cầu và hệ thống tiếp nhận riêng. Publisher không thể chỉ chọn một URL bất kỳ rồi tin rằng `mvn deploy` mặc định sẽ đưa JAR lên Central.

Đối với thư viện dự định publish lên Central, nhóm phát hành cần:

1. Chọn GAV rõ ràng; xác minh quyền sử dụng namespace tương ứng với `groupId`.
2. Chuẩn bị POM hợp lệ, metadata về tên, mô tả, URL dự án, license, developers, SCM và dependencies theo yêu cầu.
3. Đóng gói các artifact cần thiết như JAR chính, sources và Javadoc trong những trường hợp quy định.
4. Tạo chữ ký và chuẩn bị phương thức kiểm chứng artifact theo quy trình được áp dụng.
5. Cấu hình công cụ hỗ trợ **Central Publishing Portal** và gửi bundle/phát hành theo luồng tương thích.
6. Theo dõi kết quả tiếp nhận/xác minh/publish, sau đó thử tải GAV đã công bố bằng một **consumer sạch**.

Một công cụ Maven dùng với Central có thể tạo và gửi **deployment bundle**, thay vì chỉ gọi Maven Deploy Plugin truyền thống đến một Maven repository. Cách cấu hình cụ thể phụ thuộc plugin/công cụ publish và quy định hiện hành của Central. Vì vậy không suy ra “Central đã có release” chỉ từ tên phase `deploy` hoặc việc tạo được tệp trong `target/`.

### 6.1. Phân biệt trạng thái build và phát hành

| Dấu hiệu | Điều có thể kết luận |
|---|---|
| `mvn package` báo `BUILD SUCCESS` | Dự án đã đóng gói theo cấu hình build |
| `mvn install` báo `BUILD SUCCESS` | Artifact được cài vào local repository của môi trường chạy |
| Job upload/publish thành công | Kho/phương thức publish đã xử lý bước công bố theo trạng thái được báo |
| Một consumer sạch phân giải được GAV từ Maven Central | Có bằng chứng artifact đã được phân phối qua Central và có thể tải sử dụng |

Các bước trên không thay thế nhau. Với repository có thời gian xử lý hoặc đồng bộ metadata, nên đợi trạng thái publish xác nhận và kiểm chứng khả năng phân giải thực tế. Nếu release đã công bố có lỗi, tạo version mới như `1.2.1`; không dựa vào kế hoạch ghi đè `1.2.0`.

### 6.2. Ghi nhận nguồn gốc release trong CI/CD

Pipeline phát hành nên liên kết: commit/tag mã nguồn, GAV, POM, artifact và checksum/chữ ký, danh tính namespace được cấp quyền, job CI đã thực hiện build và trạng thái công bố. Những dữ liệu này giúp nhóm xác định consumer đang tải đúng phiên bản thư viện đã kiểm chứng, thay vì một file cài thử nghiệm chỉ tồn tại trên máy tác giả.

## 7. Những lỗi phổ biến và cách xác định nguyên nhân

### 7.1. “Works on my machine”: thư viện chỉ có trong local repository

**Hiện tượng:** Một lập trình viên build thư viện rồi chạy `mvn install`; ứng dụng khác trên cùng máy chạy thành công. CI độc lập báo:

~~~text
Could not find artifact com.example.libs:price-calculator:jar:1.2.0
~~~

**Nguyên nhân có thể:** GAV chỉ tồn tại trong local repository của lập trình viên, hoặc CI không truy cập đúng remote repository.

**Hướng kiểm tra:** So sánh GAV, repository URL, mirror/profile, quyền truy cập và tình trạng publish; sau đó thử từ môi trường sạch. Đừng sao chép cả `.m2` của một người lên runner để coi như thư viện đã được phát hành.

### 7.2. Consumer dùng một file có cùng GAV nhưng nội dung khác

**Hiện tượng:** Máy A có JAR được cài thủ công dưới GAV `1.2.0`, máy B có JAR tải từ repository chính thức cùng GAV; hành vi của ứng dụng khác nhau.

**Nguyên nhân:** Local repository của máy A bị ghi bản thử nghiệm cùng định danh với release. Cache local không tự chứng minh artifact có cùng byte với remote.

**Hướng kiểm tra:** Xác định nguồn artifact, kiểm chứng metadata/checksum/chữ ký khi phù hợp; thực hiện lại build bằng local repository mới và repository được cấp quyền. Không trông đợi `mvn -U` tự loại bỏ mọi tệp được cài local trước đó.

### 7.3. `mvn deploy` thất bại dù `mvn package` thành công

**Hiện tượng:** Deploy báo lỗi `401 Unauthorized` hoặc `403 Forbidden`.

**Nguyên nhân có thể:** Endpoint remote sai, `server id` không khớp, credential không hợp lệ, namespace hoặc quyền ghi chưa được cấp, hay chính sách repository từ chối version.

**Hướng kiểm tra:** Đối chiếu `distributionManagement` với `settings.xml`, xem log bước upload mà không để lộ bí mật, kiểm tra quyền tài khoản CI. Đối với Central còn cần xác minh quy trình Publishing Portal và quyền namespace.

### 7.4. Đã thêm `<repositories>` nhưng `mvn deploy` vẫn lỗi

**Nguyên nhân:** `<repositories>` chủ yếu điều khiển nguồn **đọc** dependency. Khi Maven Deploy Plugin publish, nó cần điểm đến **ghi** và quyền tương ứng. Cấu hình consumer và publisher có trách nhiệm khác nhau.

### 7.5. Monorepo build thành công nhưng người dùng ngoài không tải được

**Nguyên nhân:** Maven reactor có thể cung cấp artifact giữa các module ngay trong một lượt build. Build không chứng minh release đã có trên kho công khai.

**Hướng kiểm tra:** Kiểm thử một project consumer tách biệt, local repository riêng, không có module producer trong reactor và chỉ khai báo đúng remote repository dự kiến.

## 8. Chọn hành động đúng trong từng tình huống

| Mục tiêu | Lệnh hoặc cách làm | Điều cần kiểm chứng |
|---|---|---|
| Tạo JAR từ mã nguồn thư viện | `mvn clean package` | Artifact được tạo trong `target/` |
| Xem dependency của ứng dụng | `mvn dependency:tree` | Cây phụ thuộc và GAV được chọn |
| Thử khả năng phân giải GAV trên remote | `mvn dependency:get -Dartifact=group:artifact:version` | Maven tìm và tải được GAV theo cấu hình |
| Cho ứng dụng trên cùng máy dùng bản thư viện đang phát triển | `mvn clean install` | Artifact và POM hiện diện trong local repository |
| Cài thử một JAR có sẵn chưa được quản lý bằng Maven | `mvn install:install-file ...` | Tọa độ và POM phù hợp; tác dụng chỉ local |
| Publish lên kho Maven nội bộ | Cấu hình remote nhận deploy, credentials, chạy `mvn clean deploy` | Artifact/metadata thực sự có trên remote |
| Publish lên Maven Central | Dùng quy trình Central Publishing tương thích, đầy đủ namespace/POM/chữ ký | Central xác nhận phát hành và consumer sạch tải được |
| Kiểm tra khả năng tái lập của consumer | Dùng local repository riêng với cấu hình repository thực tế | Build không phụ thuộc JAR cài tay trước đó |

## 9. Bài tập tình huống

Một dự án thực hiện các bước:

1. Chạy `mvn clean package`, thu được `target/price-calculator-1.2.0.jar`.
2. Chạy `mvn clean install`, thấy file trong `~/.m2/repository`.
3. Chỉnh `pom.xml` của `checkout-service` trên cùng máy để sử dụng `com.example.libs:price-calculator:1.2.0`. Ứng dụng build được.
4. Đồng nghiệp clone riêng `checkout-service`, chạy `mvn test` và gặp lỗi dependency không tìm thấy.
5. Nhóm publish thư viện lên kho nội bộ có quyền, sau đó đồng nghiệp phân giải được GAV.

Hãy tự giải thích: **Sau bước 1 và 2 artifact đã ở đâu? Vì sao bước 3 không chứng minh đã có release trên Maven Central? Bước 4 có thể do nguyên nhân nào? Làm thế nào xác nhận ở bước 5 rằng consumer thật sự tải từ kho nội bộ? Nếu thay kho nội bộ bằng Central thì cần những điều kiện bổ sung gì?**

Gợi ý kiểm tra: sau `package` chỉ có output trong dự án; `install` thêm artifact vào local repository; `test` của ứng dụng có thể dùng artifact cài local. Ở bước 4, hãy kiểm tra GAV, repository và quyền đọc, trạng thái offline/cache, POM và dependency bắc cầu. Ở bước 5, hãy dùng môi trường sạch với repository mong muốn, sau đó kiểm tra nguồn và nội dung artifact. Với Maven Central, thêm quyền namespace, metadata, chữ ký, quy trình Publishing Portal và xác nhận bản phát hành.

Trong hệ sinh thái Maven, **tải phụ thuộc** là cách consumer sử dụng một bản phân phối đã có, **install** là cách dự án đặt bản build vào local repository của môi trường đang chạy, còn **publish/deploy** là cách publisher phân phối artifact lên remote để các consumer độc lập truy cập. Phân biệt đúng ba thao tác giúp tránh lỗi “chạy được trên máy tôi”, xây dựng CI/CD tái lập và chứng minh thư viện JVM đã thực sự sẵn sàng để người khác tải từ Maven Central.
