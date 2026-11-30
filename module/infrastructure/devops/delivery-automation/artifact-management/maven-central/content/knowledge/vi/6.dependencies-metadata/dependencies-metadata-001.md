# Phụ thuộc trực tiếp, phụ thuộc bắc cầu và vai trò của siêu dữ liệu (metadata)

Khi một ứng dụng Maven khai báo một thư viện JVM, nó thường cần nhiều hơn tệp JAR của thư viện đó. Thư viện có thể dùng những thư viện khác để ghi log, xử lý HTTP, mã hóa hoặc phân tích dữ liệu. Maven cần biết **các quan hệ phụ thuộc** ấy để dựng classpath, chọn phiên bản và tải đủ artifact phù hợp. Thông tin đó chủ yếu nằm trong **POM metadata** được công bố cùng bản phát hành.

Ví dụ, một ứng dụng chỉ khai báo dependency `com.example.sdk:order-client:2.0.0`, nhưng trong lúc build Maven còn tải `com.example.sdk:http-core:2.0.0` và `com.example.common:codec:1.4.0`. Đây không nhất thiết là lỗi hoặc thư viện thừa: hai module sau có thể là **phụ thuộc bắc cầu** được mô tả trong POM của các thư viện mà ứng dụng dùng.

Bài học thuộc chương **Phụ thuộc và siêu dữ liệu**, tập trung vào cách đọc đồ thị dependency, phân biệt phụ thuộc trực tiếp với bắc cầu, hiểu các trường trong POM và kiểm soát việc phân phối thư viện qua Maven Central, Maven, Gradle và CI/CD.

## 1. Phụ thuộc trực tiếp là gì?

**Phụ thuộc trực tiếp (direct dependency)** là module mà dự án khai báo trong phần `<dependencies>` của POM của chính nó (sau khi xét POM hiệu lực, bao gồm nội dung có thể kế thừa).

Ví dụ, ứng dụng `checkout-service` khai báo:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.sdk</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
~~~

Tọa độ ví dụ `com.example.sdk:order-client:2.0.0` gồm `groupId`, `artifactId` và `version`, thường gọi tắt là **GAV**. GAV định danh bản phát hành cụ thể mà Maven cần phân giải. Các tọa độ `com.example.*` trong bài chỉ dùng minh họa; chúng không được khẳng định là artifact có thật trên Maven Central.

Nếu mã nguồn `checkout-service` gọi trực tiếp các class thuộc `order-client`, việc khai báo dependency này cho biết ứng dụng cần thư viện đó. Tuy nhiên, khai báo một dependency **không đảm bảo** mọi class nó dùng đều nằm trong JAR ấy; một số class có thể thuộc những dependency khác do `order-client` yêu cầu.

### Điểm quan trọng khi đọc POM

- `<dependencies>` khai báo các dependency mà module tham gia sử dụng; chúng có thể có `version`, `scope`, `optional` và `exclusions`.
- `<dependencyManagement>` chủ yếu **quản lý giá trị** (như version/scope/exclusions) cho dependency được khai báo hoặc được phân giải phù hợp, nhưng **không tự thêm một dependency** vào classpath.
- `<repositories>` xác định nơi Maven có thể tìm artifact; nó không phải danh sách module phải tải.
- `<distributionManagement>` phục vụ điểm đến công bố artifact theo quy trình Maven deploy truyền thống, không tạo dependency cho consumer.

Đừng suy luận rằng nhìn thấy một tọa độ trong POM thì nó luôn là phụ thuộc trực tiếp. Vị trí và cơ chế kế thừa/quản lý của tọa độ đó quyết định ý nghĩa.

## 2. Phụ thuộc bắc cầu là gì?

**Phụ thuộc bắc cầu (transitive dependency)** là module Maven đưa vào đồ thị của dự án thông qua khai báo dependency của một module khác, theo quy tắc phạm vi và cơ chế phân giải.

Giả sử các POM liên quan mô tả:

- `checkout-service` khai báo trực tiếp `order-client:2.0.0`.
- `order-client:2.0.0` khai báo `http-core:2.0.0`.
- `http-core:2.0.0` khai báo `codec:1.4.0`.

~~~mermaid
flowchart TD
    A["checkout-service<br/>ứng dụng consumer"]
    B["order-client:2.0.0<br/>dependency trực tiếp"]
    C["http-core:2.0.0<br/>dependency bắc cầu cấp 1"]
    D["codec:1.4.0<br/>dependency bắc cầu cấp 2"]
    A -->|"khai báo trong POM ứng dụng"| B
    B -->|"khai báo trong POM order-client"| C
    C -->|"khai báo trong POM http-core"| D
~~~

Từ góc nhìn của `checkout-service`, chỉ có `order-client` là dependency trực tiếp; `http-core` và `codec` là những dependency bắc cầu. Maven dùng metadata của các module lần lượt tải về để xác định những cạnh tiếp theo của đồ thị.

Mô hình này có lợi vì thư viện tự mô tả nhu cầu cần thiết của nó. Nếu `order-client` thật sự cần `http-core` khi chạy, publisher nên khai báo đúng dependency trong POM xuất bản, thay vì yêu cầu mọi consumer nhớ tự bổ sung bằng tay.

Tuy nhiên, **không phải mọi dependency được khai báo trong POM của thư viện đều tự động truyền sang mọi consumer**. `scope`, `optional`, `exclusions` và luật chọn phiên bản ảnh hưởng đến đồ thị kết quả.

### Ví dụ POM bên phía thư viện

Trong `pom.xml` của `order-client`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.sdk</groupId>
            <artifactId>http-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Một POM đầy đủ để phát hành Maven Central còn cần metadata dự án, giấy phép, SCM, thông tin nhà phát triển và những thành phần khác theo yêu cầu của quy trình xuất bản. Đoạn trên chỉ minh họa quan hệ dependency.

Nếu `http-core` cũng khai báo `codec` ở phạm vi có tính bắc cầu, consumer `checkout-service` có thể phân giải cả ba JAR mà không cần thêm hai tọa độ sau vào POM của ứng dụng.

## 3. Maven dùng POM metadata để dựng đồ thị như thế nào?

Một bản phát hành thường có JAR chính và một POM tương ứng tại đường dẫn suy ra từ GAV:

~~~text
com/example/sdk/order-client/2.0.0/
  order-client-2.0.0.pom
  order-client-2.0.0.jar
  order-client-2.0.0-sources.jar
  order-client-2.0.0-javadoc.jar
  ... các tệp chữ ký/kiểm chứng liên quan
~~~

JAR chứa bytecode và tài nguyên. **POM mô tả artifact đó là gì, phụ thuộc vào gì và thông tin dự án liên quan**. Khi Maven phân giải `order-client:2.0.0`, nó có thể đọc POM để biết rằng cần thêm `http-core:2.0.0`, rồi tiếp tục đọc POM của `http-core`.

Một mô hình đơn giản hóa:

~~~mermaid
flowchart LR
    A["Ứng dụng<br/>khai báo GAV"] --> B["Maven resolver"]
    B --> C{"Đã có ở local<br/>repository?"}
    C -->|"Đủ và dùng được"| D["Đọc artifact/POM"]
    C -->|"Cần tải"| E["Remote repository<br/>ví dụ Maven Central"]
    E --> D
    D --> F["Đọc POM dependencies,<br/>scope và version"]
    F --> G["Giải đồ thị phụ thuộc"]
    G --> H["Classpath phù hợp<br/>compile/test/runtime"]
~~~

Maven còn phải xét parent POM, `dependencyManagement`, dependency bắc cầu, repository/mirror và các quy tắc liên quan. Vì vậy đồ thị thực tế không nhất thiết bằng phép hợp đơn giản của tất cả các thẻ `<dependency>` nhìn thấy ở từng POM.

### Vai trò của các nhóm metadata

| Nhóm metadata | Ví dụ trường trong POM | Tác dụng |
|---|---|---|
| **Định danh** | `groupId`, `artifactId`, `version`, `packaging` | Cho Maven/Gradle biết module và loại artifact cần phân giải |
| **Quan hệ phụ thuộc** | `dependencies`, `scope`, `optional`, `exclusions` | Quy định những module liên quan có thể đi vào đồ thị consumer |
| **Quản lý phiên bản** | `dependencyManagement`, BOM import, `properties` | Giúp quản lý/đồng bộ phiên bản và các thuộc tính liên quan |
| **Mô tả dự án** | `name`, `description`, `url` | Giúp người dùng hiểu thư viện và nguồn dự án |
| **Giấy phép và chủ thể** | `licenses`, `developers`, `organization` | Hỗ trợ đánh giá trách nhiệm và điều kiện sử dụng |
| **Nguồn mã** | `scm` | Liên kết phát hành với nơi lưu source và lịch sử thay đổi |
| **Phát hành** | `distributionManagement` | Có thể chỉ nơi gửi artifact theo mô hình Maven deploy truyền thống |

Một thư viện có JAR đúng nhưng POM sai vẫn có thể làm consumer thất bại. Chẳng hạn, JAR gọi class từ `http-core` lúc chạy nhưng publisher quên dependency đó trong POM. Ứng dụng có thể biên dịch trong một môi trường đã vô tình có sẵn `http-core`, rồi gặp `NoClassDefFoundError` ở môi trường khác.

## 4. `scope` quyết định dependency được dùng và truyền đi thế nào

Trong Maven, `scope` mô tả ngữ cảnh sử dụng một dependency và tác động đến tính bắc cầu của nó. Các scope thông dụng:

| Scope | Ý nghĩa chính khi khai báo trực tiếp | Tác động đáng chú ý đến consumer |
|---|---|---|
| `compile` (mặc định) | Có trong classpath compile, test và runtime | Thường có thể lan truyền bắc cầu |
| `runtime` | Cần khi chạy hoặc test; không cần trên classpath biên dịch chính của module khai báo | Có thể lan truyền đến runtime/test classpath của consumer theo quy tắc Maven |
| `provided` | Cần khi biên dịch/test nhưng dự kiến môi trường cung cấp lúc chạy | Không lan truyền như một dependency compile thông thường tới consumer |
| `test` | Chỉ cần trong quá trình kiểm thử của module khai báo | Không được đưa vào dependency transitive thông thường của consumer |
| `system` | Tệp được chỉ định bằng đường dẫn cục bộ | Không được khuyến nghị cho thư viện phân phối; gây khó tái lập và không phù hợp cơ chế repository thông thường |
| `import` | Chỉ dùng với dependency kiểu `pom` trong `dependencyManagement` | Nhập các khai báo dependency management từ BOM; không tự thêm JAR vào classpath |

Ví dụ, thư viện `order-client` dùng JUnit để chạy test:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
~~~

Một ứng dụng khai báo `order-client` không vì thế mà tự được thêm JUnit như một dependency runtime thông thường. Ngược lại, nếu `order-client` thực sự dùng `http-core` trong API và runtime, scope `compile` thường thích hợp hơn.

### Phụ thuộc bắc cầu không có scope giống hệt trong mọi ngữ cảnh

Với những cạnh nối tiếp, Maven kết hợp scope của cạnh cha và cạnh con để xác định dependency có được đưa vào classpath consumer hay không. Ví dụ, một thư viện dependency `compile` của ứng dụng lại cần một dependency `runtime`; module runtime đó thường có mặt khi ứng dụng chạy, nhưng không nhất thiết có mặt trong compile classpath của ứng dụng.

Để xác nhận đồ thị đã được Maven tính toán, dùng `mvn dependency:tree` trong chính dự án consumer. Không nên chỉ đọc một POM đơn lẻ rồi đoán toàn bộ kết quả.

## 5. `optional`: thư viện hỗ trợ tính năng phụ nhưng không áp đặt cho consumer

Một thư viện có thể hỗ trợ tích hợp với nhiều công nghệ mà không muốn tất cả consumer phải tải mọi công nghệ đó. Ví dụ `order-client` có adapter hỗ trợ một thư viện JSON nâng cao nhưng không cần nó cho mọi trường hợp.

Publisher có thể khai báo:

~~~xml
<dependency>
    <groupId>com.example.integrations</groupId>
    <artifactId>advanced-json</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
~~~

Đối với **chính module khai báo**, Maven vẫn có thể dùng dependency này để build theo scope của nó. Nhưng khi dự án khác phụ thuộc vào `order-client`, dependency được đánh dấu `optional` **không tự đi theo đường bắc cầu thông thường**. Nếu consumer muốn dùng chức năng yêu cầu `advanced-json`, consumer cần khai báo dependency phù hợp.

Điểm quan trọng là `optional` không khiến một tính năng tự trở nên an toàn khi thiếu thư viện. Publisher cần thiết kế đường thực thi/API sao cho consumer không dùng tính năng ấy sẽ không gặp lỗi thiếu class, hoặc phải hướng dẫn rõ các module cần khai báo bổ sung.

## 6. Xung đột phiên bản và cách Maven chọn một bản

Đồ thị bắc cầu có thể có nhiều nhánh cùng yêu cầu **một GA** nhưng với **version khác nhau**. Đây là vấn đề **version mediation**.

Ví dụ:

~~~text
checkout-service
├── order-client:2.0.0
│   └── auth-core:1.4.0
│       └── codec:3.1.0
└── metrics-client:1.2.0
    └── codec:2.9.0
~~~

Giả sử các artifact tương ứng đều có cùng `groupId:artifactId` của `codec`. Với cơ chế **nearest definition** thông thường của Maven, nhánh yêu cầu `codec:2.9.0` nằm gần dự án gốc hơn (2 cạnh so với 3 cạnh), vì thế phiên bản đó có thể được chọn. Nếu hai ứng viên cách gốc số cạnh bằng nhau, thứ tự khai báo dependency liên quan có thể quyết định kết quả.

Đây **không phải thuật toán “chọn version mới nhất”**. Một phiên bản cũ hơn có thể thắng vì nằm gần hơn. Maven cũng không mặc nhiên chứng minh các bản được chọn tương thích với tất cả thư viện trong đồ thị.

### 6.1. Quan sát đồ thị thực tế

Trong dự án consumer, chạy:

~~~bash
# Xem cây dependency
mvn dependency:tree

# Giới hạn cây ở module có groupId/artifactId cần điều tra
mvn dependency:tree -Dincludes=com.example.common:codec

# Xem POM hiệu lực sau khi kế thừa/profile được xử lý
mvn help:effective-pom
~~~

Đầu ra `dependency:tree` cho biết dependency nào đang được phân giải và scope/version cuối cùng tương ứng. Khi điều tra xung đột, có thể cần thêm thông tin từ plugin hoặc công cụ build ở phiên bản cụ thể về các nhánh bị loại; tránh kết luận chỉ dựa vào một đoạn log rút gọn.

### 6.2. Chủ động quản lý phiên bản với `dependencyManagement`

Nếu consumer đã kiểm thử và quyết định dùng `codec:3.1.0`, họ có thể quản lý version đó:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.common</groupId>
            <artifactId>codec</artifactId>
            <version>3.1.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Khai báo quản lý này **không tự đưa `codec` vào classpath**. Nếu một nhánh dependency phù hợp cần `codec`, Maven có thể dùng version được quản lý theo quy tắc dependency management. Nếu ứng dụng trực tiếp dùng API của `codec`, cũng nên cân nhắc khai báo nó như dependency trực tiếp.

Quản lý version không thay thế kiểm thử tương thích: ép `codec:3.1.0` có thể làm `metrics-client` gặp lỗi nếu nó chỉ tương thích với `2.9.0`. Trong thực tế phải kiểm tra cả compile, test và runtime, đặc biệt khi có thay đổi lớn về API hoặc binary compatibility.

### 6.3. BOM (Bill of Materials) quản lý tập phiên bản

Khi nhiều module thuộc cùng hệ sinh thái phải dùng phiên bản tương thích, publisher có thể cung cấp một **BOM dạng POM** chứa `dependencyManagement`. Consumer import BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

Ví dụ chỉ hợp lệ nếu BOM `platform-bom:2.4.0` **thực sự quản lý version** của `order-client`. Nếu không, consumer vẫn cần khai báo version bằng cơ chế khác.

BOM giúp quản lý phiên bản theo tập; nó **không tự thêm các module được liệt kê trong BOM vào ứng dụng**. BOM cũng không chứng minh tất cả dependency có thể kết hợp an toàn nếu publisher không kiểm thử tổ hợp đó.

## 7. `exclusions`: bỏ một cạnh phụ thuộc khi có lý do rõ ràng

Đôi khi một dependency bắc cầu không phù hợp với ứng dụng, gây xung đột hoặc được thay thế bằng giải pháp khác. Consumer có thể cấu hình `<exclusions>` ở cạnh dependency:

~~~xml
<dependency>
    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example.common</groupId>
            <artifactId>codec</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Về bản chất, exclusion áp dụng cho **đường đi bắc cầu qua dependency đã khai báo**. Nó không phải quy tắc cấm toàn bộ module trên mọi nhánh: nếu một dependency khác cũng kéo `codec` vào, artifact đó vẫn có thể xuất hiện.

Nếu mã của `order-client` thật sự cần `codec` tại runtime, loại bỏ `codec` mà không có phương án thay thế có thể gây `ClassNotFoundException`, `NoClassDefFoundError` hoặc lỗi khi chạy. Vì vậy nên xem đồ thị trước và sau khi exclusion, rồi kiểm thử chức năng liên quan.

### Khác nhau giữa `optional` và `exclusions`

| Cơ chế | Ai thường quyết định? | Ý nghĩa |
|---|---|---|
| `optional=true` | **Publisher** của module đang khai báo | Nói rằng dependency đó không tự truyền sang consumer như phụ thuộc bắc cầu mặc định |
| `exclusions` | **Consumer** tại một cạnh dependency cụ thể (hoặc POM của publisher cho quan hệ của mình) | Loại một GA ra khỏi các đường bắc cầu đi qua cạnh đã cấu hình |
| `dependencyManagement` | Parent/BOM/consumer hoặc publisher tùy mô hình | Chọn/quản lý thông số dependency, không tự thêm module |
| Dependency trực tiếp | Consumer/publisher cho chính module của họ | Thể hiện module thực sự cần một artifact trong build của mình |

Một cấu hình tốt thể hiện rõ vì sao dependency tồn tại và ai chịu trách nhiệm quản lý nó. Loại bớt nhiều dependency để “làm cây gọn hơn” mà không hiểu chức năng thường tạo lỗi khó phát hiện.

## 8. Metadata ảnh hưởng đến cả build lẫn chất lượng bản phát hành

### 8.1. POM là hợp đồng để consumer giải dependency

Một thư viện `order-client:2.0.0` đã được publish lên Maven Central nhưng POM thiếu dependency `http-core` có thể gây hiện tượng:

- Dự án thư viện build thành công vì môi trường producer có dependency trong reactor hoặc classpath do cấu hình khác.
- Dự án consumer tải được JAR chính, nhưng không tải `http-core` do thiếu khai báo trong POM.
- Lỗi xuất hiện khi compile hoặc runtime tùy vị trí sử dụng class.

Bởi vậy, **đúng JAR nhưng sai POM vẫn là một bản phát hành có vấn đề**. Khi phát hành thư viện JVM, cần kiểm tra **POM đã tạo và được xuất bản**, không chỉ `pom.xml` ban đầu trong repository. Việc kế thừa parent POM, profile và cấu hình plugin có thể ảnh hưởng đến thông tin cuối cùng.

### 8.2. Metadata mô tả và xác minh nguồn gốc

Ngoài dependency graph, POM còn chứa thông tin giúp người dùng đánh giá thư viện:

~~~xml
<name>Order Client</name>
<description>JVM client for order service APIs</description>
<url>https://example.org/order-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
</licenses>

<developers>
    <developer>
        <id>example-team</id>
        <name>Example Team</name>
    </developer>
</developers>

<scm>
    <connection>scm:git:https://example.org/order-client.git</connection>
    <developerConnection>scm:git:https://example.org/order-client.git</developerConnection>
    <url>https://example.org/order-client</url>
</scm>
~~~

Các URL, tên và giấy phép ở đây chỉ minh họa cách khai báo. Publisher phải ghi **thông tin đúng với dự án và quyền sử dụng thực tế**, không sao chép tùy tiện giấy phép từ một ví dụ.

Maven Central yêu cầu metadata dự án và chữ ký phù hợp trong quy trình công bố đang được sử dụng. Publisher còn phải xác minh quyền namespace, tạo đúng bộ artifact và theo dõi trạng thái phát hành qua công cụ tương thích Central Publishing Portal.

**POM metadata là lời khai của publisher.** Metadata hữu ích cho truy vết và công cụ tự động, nhưng một trường `<license>` hoặc `<scm>` có mặt không tự chứng minh mọi tuyên bố là chính xác. Chữ ký/checksum hỗ trợ kiểm chứng tính toàn vẹn và bên ký trong mô hình tin cậy phù hợp; chúng không thay thế review mã nguồn, kiểm thử và đánh giá lỗ hổng.

### 8.3. Tại sao Maven Central giữ release bất biến?

Khi consumer khai báo `com.example.sdk:order-client:2.0.0`, họ kỳ vọng cùng GAV dẫn đến cùng nội dung artifact và metadata đã phát hành. Nếu publisher âm thầm sửa POM để thêm dependency mới mà không đổi version, hai môi trường với cache khác nhau có thể dựng đồ thị khác nhau.

Vì vậy nếu phát hiện một POM release đã công bố sai dependencies, cách xử lý chuẩn là **sửa cấu hình, kiểm thử và phát hành version mới**, chẳng hạn `2.0.1`, rồi thông báo người dùng nâng cấp. Không lập kế hoạch ghi đè JAR/POM release cũ trên Maven Central.

## 9. Maven và Gradle tiêu thụ metadata ra sao?

### Maven consumer

Trong ứng dụng Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.sdk</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
~~~

Maven dựa vào POM của artifact được tải để phân giải dependency bắc cầu và những thông tin phù hợp. Nếu publisher đã công bố một JAR mà thiếu POM hợp lệ hoặc sai scope, consumer không thể dựa vào Maven để tự đoán tất cả dependency cần thiết.

### Gradle consumer

Trong `build.gradle.kts`:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.sdk:order-client:2.0.0")
}
~~~

Gradle cũng phân giải dependency bắc cầu từ metadata của các module trong Maven repository. Khi có **Gradle Module Metadata** bên cạnh POM, Gradle có thể nhận thêm thông tin về variant và các thuộc tính riêng; Maven thường sử dụng POM. Vì vậy publisher sử dụng Gradle `maven-publish` cần kiểm tra rằng **POM mà Maven consumer nhận được** vẫn khai báo dependencies đúng, bên cạnh các metadata Gradle có thể xuất bản.

Không nên kết luận cấu hình publish ổn chỉ vì một dự án Gradle consumer build thành công; nên thử cả Maven và Gradle nếu thư viện dành cho cả hai hệ sinh thái.

## 10. Kiểm tra dependency và metadata trong CI/CD

Một pipeline phát hành thư viện JVM có thể kiểm tra các tầng sau:

| Thời điểm | Kiểm tra | Lý do |
|---|---|---|
| Trước build | Rà soát GAV, scope, BOM, optional/exclusions | Giảm nguy cơ khai báo thiếu/thừa dependency |
| Trong build | Compile, unit test, integration test phù hợp | Phát hiện việc dùng class mà POM chưa mô tả đúng |
| Trước publish | Xem POM được tạo/hiệu lực và nội dung artifact | Xác nhận metadata phản ánh dependency thực sự của release |
| Publish | Xác minh namespace, POM, artifact đi kèm, chữ ký và trạng thái Central | Đảm bảo release được tiếp nhận theo quy trình phù hợp |
| Sau publish | Dự án consumer Maven và Gradle dùng GAV cố định từ repository đích | Chứng minh dependency bắc cầu có thể phân giải trong môi trường độc lập |
| Vận hành/bảo trì | Kiểm kê version, cập nhật lỗ hổng, license và nguồn gốc | Quản trị rủi ro ở cả nhánh trực tiếp và bắc cầu |

Một số lệnh Maven hữu ích trong môi trường kiểm tra:

~~~bash
# Đọc cây dependency của dự án consumer
mvn dependency:tree

# Phân tích một số trường hợp dependency sử dụng nhưng chưa khai báo trực tiếp
mvn dependency:analyze

# Xem POM hiệu lực
mvn help:effective-pom

# Thử build consumer với một local repository tách biệt
mvn -Dmaven.repo.local=./.m2-check clean verify
~~~

`dependency:analyze` hữu ích để tìm các dependency trực tiếp không dùng hoặc class sử dụng mà không được khai báo đúng, nhưng kết quả phụ thuộc vào cách plugin phân tích bytecode; phản xạ, sinh mã, service loading và các cơ chế động có thể tạo ra cảnh báo chưa đầy đủ. Cần đánh giá theo hành vi chương trình.

Khi chạy kiểm thử từ local repository tách biệt, runner cần có cấu hình remote repository và thông tin đăng nhập hợp lệ. Đừng để thành công từ `mvn install` trên máy của publisher che khuất việc release thực tế chưa có trên Maven Central.

### Kiểm thử consumer cho một thư viện công khai

Một bài kiểm tra tối thiểu đáng tin cậy có thể thực hiện như sau:

1. Publisher tạo JAR, POM, sources/Javadoc và chữ ký theo yêu cầu của quy trình phát hành.
2. Pipeline sử dụng công cụ tương thích Central Publishing Portal để gửi và công bố bundle.
3. Chờ kết quả xác nhận release và khả năng truy cập qua Maven Central.
4. Tạo dự án Maven consumer độc lập, khai báo đúng GAV và chạy `mvn dependency:tree`, `mvn verify` trong môi trường không chứa bản `install` cục bộ của thư viện.
5. Thử thêm Gradle consumer nếu dự án tuyên bố hỗ trợ cả hai công cụ.
6. Ghi lại commit/tag, GAV, trạng thái publish và các kết quả kiểm thử để truy vết.

Nếu một dependency chỉ có trong kho nội bộ thì consumer phải được cấu hình repository tương ứng; `mavenCentral()` hoặc mặc định Maven Central không tự biết kho riêng của công ty.

## 11. Các lỗi thường gặp và cách đọc nguyên nhân

### Lỗi 1: Tải được JAR nhưng chạy thiếu class

Ứng dụng báo `NoClassDefFoundError` với một class thuộc `codec`. Kiểm tra xem POM publish của `order-client` và các thư viện trung gian có mô tả đủ dependency compile/runtime hay không; có `optional` hoặc `exclusions` nào khiến `codec` không đi vào đồ thị không; có xung đột phiên bản không.

Đừng chữa tạm bằng cách sao chép JAR vào một thư mục thủ công mà không làm rõ quan hệ dependency. Nếu mã ứng dụng **trực tiếp sử dụng API của `codec`**, cân nhắc khai báo dependency trực tiếp; nếu đây là thiếu sót của publisher, hãy sửa POM và phát hành version thư viện mới.

### Lỗi 2: Hai thư viện cần hai version khác nhau của cùng GA

Kiểm tra `mvn dependency:tree`, xác định đường đi từ consumer đến mỗi phiên bản và áp dụng quy tắc nearest definition/dependency management. Chọn phiên bản tương thích sau khi kiểm thử; đừng mặc định bản lớn nhất là bản an toàn nhất.

### Lỗi 3: Thêm BOM nhưng Maven vẫn báo thiếu version

`BOM` trong `dependencyManagement` chỉ quản lý phiên bản những module mà nó thực sự khai báo. Hãy kiểm tra BOM có chứa GA cần dùng không, đúng version BOM không và XML import có `<type>pom</type>`, `<scope>import</scope>` trong `dependencyManagement` không.

### Lỗi 4: Consumer Maven khác Gradle

Publisher có thể phát hành cả POM và Gradle Module Metadata, hoặc cấu hình mapping từ variant Gradle sang scope Maven chưa phù hợp. Kiểm tra POM đã được upload, các dependency ở `compile`/`runtime`, dependency optional và cách Gradle đọc metadata. Đừng chỉ kiểm tra trong dự án publisher.

### Lỗi 5: Phụ thuộc bắc cầu có lỗ hổng hoặc giấy phép chưa phù hợp

Dù consumer không khai báo trực tiếp, một thư viện bắc cầu vẫn có thể đi vào classpath runtime và làm tăng rủi ro. Nhóm phụ trách cần kiểm kê cây dependency thực tế, xem bản vá và thông tin giấy phép, thử nâng version hoặc đổi thư viện theo quy trình kiểm thử. Có thể sử dụng các công cụ SBOM, vulnerability scanning và policy kiểm soát thư viện với độ tin cậy phù hợp; không coi tên version hoặc metadata đơn lẻ là bằng chứng an toàn.

## 12. Bài tập thực hành

Giả sử POM các module mô tả:

~~~text
billing-service
├── com.example.billing:invoice-client:2.3.0       [trực tiếp, compile]
│   ├── com.example.net:http-core:4.0.0             [bắc cầu, compile]
│   │   └── com.example.common:codec:3.1.0          [bắc cầu, compile]
│   └── com.example.test:stub-engine:1.0.0          [test]
└── com.example.monitor:metrics-client:1.5.0       [trực tiếp, compile]
    └── com.example.common:codec:2.9.0              [bắc cầu, compile]
~~~

Hãy trả lời:

1. Module nào là **dependency trực tiếp** của `billing-service`? Vì sao `http-core` và `codec` là bắc cầu?
2. Vì sao `stub-engine` được khai báo `test` ở POM của `invoice-client` thường không trở thành dependency runtime của `billing-service`?
3. Nếu chưa có dependency management khác, phiên bản `codec` nào có thể được chọn theo nearest definition? Vì sao?
4. Nếu `billing-service` cần `codec:3.1.0`, có thể quản lý version thế nào, và vì sao vẫn phải kiểm thử tương thích với `metrics-client`?
5. Điều gì xảy ra nếu publisher quên ghi `http-core` trong POM đã đưa lên Maven Central, mặc dù JAR `invoice-client` vẫn gọi class của module đó?
6. Khi đã publish bản POM sai ở version `2.3.0`, nhóm có nên chỉnh POM của release đã tồn tại hay tạo version mới?

**Gợi ý đáp án:** `invoice-client` và `metrics-client` là trực tiếp. Các module còn lại được truy cập qua khai báo của dependency khác và bị chi phối bởi scope. `test` ở dependency trung gian thường không được truyền như runtime dependency. Nhánh `metrics-client → codec:2.9.0` cách gốc ít cạnh hơn nên có thể thắng; muốn chọn `3.1.0`, có thể quản lý version với `dependencyManagement` rồi kiểm thử. POM thiếu `http-core` có thể dẫn tới thiếu class ở consumer; một bản đã phát hành cần được sửa bằng **version mới**, đồng thời duy trì khả năng truy vết bản cũ.

Đối với người **tiêu thụ** thư viện, cần đọc và kiểm soát đồ thị dependency thực tế, bao gồm cả các module không khai báo trực tiếp. Đối với người **xuất bản** thư viện lên Maven Central, POM phải mô tả đúng quan hệ dependency, phiên bản, phạm vi và nguồn gốc của artifact, để consumer Maven/Gradle có thể tải được release một cách tái lập và tin cậy. Một bản phát hành thành công cần cả **JAR đúng** và **metadata đúng**.
