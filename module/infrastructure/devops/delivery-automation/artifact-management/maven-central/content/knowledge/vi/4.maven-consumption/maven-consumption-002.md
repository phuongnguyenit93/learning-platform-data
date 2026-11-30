# Hiểu vai trò của Central trong cấu hình kho của Maven

## 1. Maven Central xuất hiện trong quy trình build như thế nào?

Khi xây dựng ứng dụng hoặc thư viện JVM bằng Apache Maven, ta khai báo dependency trong `pom.xml`. Maven cần tìm và tải JAR, POM và các dependency gián tiếp để có đủ đầu vào cho quá trình biên dịch, kiểm thử và đóng gói. **Maven Central** là kho artifact công khai được dùng phổ biến trong công việc đó.

Ví dụ khai báo một thư viện:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
~~~

Tọa độ GAV của dependency là `org.slf4j:slf4j-api:2.0.16`. Maven dùng các thành phần `groupId`, `artifactId` và `version` để xác định tệp artifact và metadata liên quan. Trong một dự án Maven thông thường, ta không phải khai báo URL của Central vì Maven đã có cấu hình kho mặc định.

**Phân biệt vai trò:** Apache Maven là công cụ build và resolve dependency; Maven Central là kho từ xa chứa release công khai; Central Publisher Portal là hệ thống quản lý quy trình phát hành của người sở hữu thư viện. Việc khai báo dependency để **tải** artifact khác với việc có quyền **xuất bản** artifact lên Central.

Bài học thuộc chương **Sử dụng với Maven**, hướng đến việc sử dụng thư viện JVM có nguồn gốc rõ ràng và làm nền tảng cho các bước tích hợp Maven, Gradle và CI/CD trong toàn bộ quy trình Maven Central.

### Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt local repository, Maven Central và repository nội bộ.
2. Giải thích vì sao Maven thường truy cập Central dù POM không có `<repositories>`.
3. Xác định vai trò của Super POM, `pom.xml`, `settings.xml` và mirror.
4. Phân biệt repository tải dependency với repository tải plugin và đích deploy.
5. Kiểm tra đường đi của một dependency và xử lý các lỗi resolve thường gặp trong máy cá nhân hoặc CI.

## 2. Các repository tham gia khi Maven tìm dependency

| Loại | Vị trí | Vai trò | Ví dụ |
| --- | --- | --- | --- |
| **Local repository** | Trên máy lập trình viên hoặc máy CI | Lưu các artifact đã tải; nhận artifact sau `mvn install` | `~/.m2/repository` |
| **Maven Central** | Máy chủ repository công khai | Phân phối các bản release của thư viện và plugin | `https://repo.maven.apache.org/maven2/` |
| **Remote repository khác** | Máy chủ của tổ chức hoặc nhà cung cấp | Phân phối thư viện nội bộ, snapshot hoặc proxy/cache cho Central | `https://repo.example.org/maven/` |

Địa chỉ dùng `example.org` trong các ví dụ là **giả định**, cần thay bằng địa chỉ repository thật nếu thực hành trong tổ chức.

### Local repository có ý nghĩa gì?

Giả sử Maven vừa tải thư viện `slf4j-api`. Tệp có thể nằm dưới:

~~~text
~/.m2/repository/
└── org/slf4j/slf4j-api/2.0.16/
    ├── slf4j-api-2.0.16.pom
    └── slf4j-api-2.0.16.jar
~~~

Đường dẫn ở trên chỉ minh họa các tệp chính; Maven còn có thể lưu checksum, metadata và thông tin truy vết repository. Local repository giúp giảm số lần tải qua mạng, nhưng **không phải kho công khai mà đồng nghiệp tự động truy cập được**.

`mvn install` chép artifact của dự án vào local repository của **máy đang chạy lệnh**. Nếu máy khác cần sử dụng thư viện đó, phải có một repository từ xa phù hợp hoặc một cách phân phối artifact riêng. `mvn install` không tải lên Central.

### Luồng resolve khái niệm

~~~mermaid
flowchart TD
    A["POM khai báo dependency GAV"] --> B["Maven Resolver"]
    B --> C{"Local repository có bản phù hợp?"}
    C -->|Có, không cần cập nhật| D["Dùng artifact đã lưu"]
    C -->|Chưa có hoặc cần kiểm tra mới| E["Xem cấu hình remote repository"]
    E --> F["Maven Central"]
    E --> G["Repository nội bộ hoặc mirror"]
    F --> H["Tải POM/JAR/metadata"]
    G --> H
    H --> I["Lưu local repository"]
    I --> J["Resolve dependency gián tiếp và build"]
    D --> J
~~~

Đây là sơ đồ khái niệm. Maven không nhất thiết gọi mọi remote repository trong một lần build; nếu cấu hình mirror thay thế Central, truy vấn có thể đi qua mirror. Chính sách cập nhật, trạng thái cache và danh sách repository hiệu lực quyết định hành vi cụ thể.

## 3. Central mặc định được khai báo ở đâu?

Maven dùng một **Super POM** tích hợp sẵn, cung cấp những thiết lập mặc định mà dự án kế thừa. Trong cấu hình Maven thông dụng, Super POM định nghĩa repository có ID `central` để tải artifact release công khai, cùng cấu hình dành cho plugin repository.

Có thể hình dung cấu hình repository mặc định dưới dạng rút gọn:

~~~xml
<repositories>
    <repository>
        <id>central</id>
        <url>https://repo.maven.apache.org/maven2</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

Đoạn này **minh họa các thuộc tính quan trọng**, không phải bản sao nguyên vẹn của Super POM. `central` là ID logic mà Maven dùng để nhận biết repository; URL là địa chỉ HTTP(S) của kho.

Nhờ cấu hình kế thừa này, POM của dự án có thể chỉ khai báo dependency mà vẫn tải từ Central. Ngược lại, việc POM không nhắc đến URL của Central **không chứng minh dự án không dùng mạng hoặc không dùng Central**.

### Kiểm tra POM hiệu lực

Trong thư mục dự án:

~~~bash
mvn help:effective-pom
~~~

Lệnh sử dụng Maven Help Plugin để hiển thị POM đã tổng hợp sau các lớp kế thừa và profile. Hãy tìm `<repositories>` và `<pluginRepositories>`. Nếu môi trường có mirror trong settings, POM hiệu lực vẫn chưa cho thấy toàn bộ đường truy cập mạng thực tế.

## 4. Những nguồn cấu hình repository của Maven

| Nguồn | Vị trí thông thường | Trách nhiệm |
| --- | --- | --- |
| Super POM | Tích hợp trong Maven | Khai báo repository và cấu hình nền mặc định |
| POM dự án | `pom.xml` | Dependency, plugin, repository bổ sung, profile |
| Parent POM | Dự án cha được kế thừa | Chia sẻ cấu hình cho nhiều module |
| User settings | `~/.m2/settings.xml` | Mirror, proxy, server credentials, profile theo người dùng |
| Global settings | Thư mục `conf/settings.xml` của bản cài Maven | Chính sách chung theo bản cài |
| Tham số Maven | Lệnh CLI/CI | Chọn settings/profile, chế độ offline, kiểm tra cập nhật |

Trong `settings.xml`, có thể khai báo repository thông qua **profile** được kích hoạt; mirror, proxy và thông tin đăng nhập thuộc về settings. Không nên đặt token hay mật khẩu truy cập kho nội bộ vào `pom.xml` rồi commit lên Git.

Xem settings hiệu lực:

~~~bash
mvn help:effective-settings
~~~

Hãy kiểm tra nội dung trước khi chia sẻ đầu ra lệnh hoặc log debug, vì các thông tin cấu hình, địa chỉ nội bộ hoặc secret có thể cần được che.

### Thêm một repository phát hành nội bộ

Giả sử thư viện chỉ có trong kho của tổ chức:

~~~xml
<repositories>
    <repository>
        <id>company-releases</id>
        <name>Company Releases</name>
        <url>https://repo.example.org/releases</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
~~~

Cấu hình này bổ sung **nguồn tải dependency**, không upload artifact vào đó. Central mặc định có thể vẫn xuất hiện trong danh sách repository hiệu lực, tùy kế thừa, profile và mirror. Nếu một GAV tồn tại ở nhiều kho, chính sách danh sách repository, cache và metadata ảnh hưởng việc chọn artifact; nhóm vận hành cần có chính sách thống nhất về nguồn được phép sử dụng.

## 5. Mirror là gì, và vì sao doanh nghiệp thường dùng?

Repository manager của tổ chức như Sonatype Nexus Repository hoặc JFrog Artifactory có thể đóng vai trò **proxy/cache** cho Maven Central. Maven gọi máy chủ của công ty; máy chủ đó truy cập và lưu cache các bản phát hành công khai theo chính sách đã cấu hình.

Ví dụ trong `~/.m2/settings.xml`:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <name>Company Maven Proxy</name>
            <url>https://repo.example.org/repository/maven-public/</url>
            <mirrorOf>central</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

`mirrorOf=central` có nghĩa: các truy vấn lẽ ra đi tới repository có **ID central** sẽ chuyển sang URL của `company-mirror`. Central vẫn là nguồn artifact công khai đằng sau cơ chế phân phối nếu mirror được cấu hình proxy tới đó; client Maven có thể chỉ kết nối tới mirror.

Lưu ý:

- `<mirrorOf>central</mirrorOf>` nhắm tới repository có ID `central`.
- `<mirrorOf>*</mirrorOf>` có phạm vi rộng hơn, có thể thay thế các repository khác; dùng chỉ khi mirror cung cấp tất cả nguồn mà dự án cần.
- Một mirror có `<id>` riêng; nếu mirror cần xác thực, server credential tương ứng phải dùng **ID mirror**.
- Mirror **thay điểm truy cập** của repository khớp điều kiện. Nó khác với việc thêm một mục `<repository>` thông thường.

Ví dụ mối liên hệ giữa ID mirror và server trong settings:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-mirror</id>
            <username>build-user</username>
            <password>REPLACE_WITH_SECURE_CREDENTIAL_SOURCE</password>
        </server>
    </servers>
</settings>
~~~

Đây chỉ là mẫu minh họa, **không chứa credential thật**. Hãy để CI cung cấp secret qua hệ thống quản lý bí mật phù hợp; không commit nội dung xác thực vào repository mã nguồn.

Mirror giúp kiểm soát **tiêu thụ** artifact. Việc dùng mirror không tự cấp quyền xuất bản lên Maven Central.

## 6. Dependency repositories và plugin repositories

Maven phân biệt cấu hình **tìm dependency** và cấu hình **tìm plugin**:

| Đầu vào Maven cần tải | Khai báo repository | Ví dụ |
| --- | --- | --- |
| Thư viện dependency và dependency gián tiếp | `<repositories>` | `org.slf4j:slf4j-api` |
| Plugin Maven và các phần phụ thuộc của plugin | `<pluginRepositories>` | `maven-compiler-plugin` |

Chẳng hạn, dự án dùng plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Khi cần chạy plugin này, Maven phải resolve nó từ plugin repositories phù hợp. Với cấu hình thông thường, Central được khai báo mặc định cho cả dependency lẫn plugin. Nếu một plugin **nội bộ** chỉ tồn tại trên kho riêng, thêm `<repositories>` có thể vẫn không giải quyết lỗi; cần cấu hình:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/plugins</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
~~~

Khi xử lý thông báo lỗi, hãy xác định Maven đang thiếu dependency, plugin hay dependency của plugin. Cấu hình sai nhóm repository có thể khiến Maven vẫn không tải được tệp cần thiết.

## 7. Release trên Central và snapshot ở kho khác

Maven Central là repository công khai dành cho **release**. Một version như `1.2.3-SNAPSHOT` là phiên bản đang phát triển và thường nằm trong **snapshot repository** được cấu hình riêng.

Ví dụ:

~~~xml
<repositories>
    <repository>
        <id>team-snapshots</id>
        <url>https://repo.example.org/snapshots</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

Ở đây URL chỉ là minh họa. Thuộc tính `releases.enabled=false` và `snapshots.enabled=true` thể hiện kho dành cho snapshot, khác với Central mặc định. Một repository có thể lưu nhiều bản dựng timestamp của cùng version SNAPSHOT; metadata và cache quyết định Maven đang dùng bản nào.

Một số lệnh hữu ích:

~~~bash
# Yêu cầu Maven kiểm tra snapshot mới và các release từng bị đánh dấu thiếu
mvn -U verify

# Chỉ dùng nội dung local đã có, không truy cập remote repository
mvn -o verify
~~~

`-U` không tự upload bản snapshot mới và không biến Central thành kho snapshot. `-o` thường thất bại nếu máy chưa có dependency hoặc plugin cần cho build. Trong CI muốn kiểm chứng build tái lập, hãy chốt version dependency thích hợp và quản lý cấu hình repository rõ ràng.

## 8. Phân biệt repository để tải với đích xuất bản

Trong POM, `<repositories>` cung cấp danh sách **nơi Maven tìm dependency**. Còn `<distributionManagement>` có thể mô tả **đích triển khai** cho một cơ chế deploy. Chúng phục vụ hai mục đích khác nhau:

| Thao tác | Vai trò | Có làm artifact xuất hiện trên Maven Central không? |
| --- | --- | --- |
| Khai báo `<dependency>` | Maven đi tìm artifact cần dùng | Không |
| Khai báo `<repositories>` | Thêm nguồn tải dependency | Không |
| `mvn package` / `mvn verify` | Build, kiểm thử tại máy hoặc CI | Không |
| `mvn install` | Lưu artifact vào local repository | Không |
| `mvn deploy` | Thực hiện bước triển khai theo plugin/cấu hình đã thiết lập | Không tự bảo đảm; phụ thuộc đích và quy trình |
| Upload tới Central Publisher Portal | Tạo deployment để Portal kiểm tra | Chưa; còn validate và publish |
| Publish release và kiểm tra tải từ Central | Công bố và xác minh phân phối công khai | Có nếu đã xuất hiện trong kho công khai |

Để đưa **thư viện JVM do mình viết** lên Maven Central, người phát hành cần có namespace được xác minh, POM đủ metadata, bộ artifact cần thiết (JAR, sources/Javadoc khi áp dụng), chữ ký và tích hợp xuất bản theo Central Publisher Portal. Cài đặt Maven Central làm repository tải dependency **không cấp quyền upload** vào Central.

### Hai luồng dữ liệu tách biệt

~~~mermaid
flowchart LR
    A["Ứng dụng người tiêu thụ"] --> B["Maven Resolver"]
    B --> C["Cache local / mirror"]
    C --> D["Maven Central: các release công khai"]
    E["Mã nguồn của publisher"] --> F["Build, POM, sources/Javadoc và chữ ký"]
    F --> G["Central Publisher Portal"]
    G --> H["Validate và Publish"]
    H --> D
~~~

Trong nhánh bên trái, Maven chỉ cần tìm và tải phiên bản được khai báo. Trong nhánh phát hành, quyền sở hữu định danh GAV và kết quả kiểm tra của Portal mới quyết định artifact có được công bố hay không.

## 9. Thực hành tiêu thụ thư viện công khai qua Maven

Tạo một dự án Maven với POM minh họa sau:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.demo</groupId>
    <artifactId>central-consumer</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>
</project>
~~~

Ở đây `com.example.demo:central-consumer:1.0.0-SNAPSHOT` là định danh **dự án đang build**, còn `org.slf4j:slf4j-api:2.0.16` là định danh **dependency cần tải**. Dự án mang hậu tố SNAPSHOT không làm cho thư viện release đang dùng trở thành SNAPSHOT.

Chạy:

~~~bash
mvn --batch-mode --no-transfer-progress dependency:tree
mvn --batch-mode --no-transfer-progress verify
~~~

Lệnh `dependency:tree` gọi Maven Dependency Plugin để liệt kê cây dependency. Plugin cũng có thể cần được tải từ plugin repository trong lần chạy đầu. `verify` chạy lifecycle build và các bước test tương ứng. Vì thế, một build Maven có thể tải **nhiều artifact hơn** những thư viện được khai báo trực tiếp trong `<dependencies>`.

Để kiểm chứng:

1. So GAV hiển thị trong cây dependency với cấu hình POM.
2. Tìm JAR và POM trong local repository ở đường dẫn tương ứng GAV.
3. Dùng `mvn help:effective-pom` và `mvn help:effective-settings` để xem nguồn cấu hình.
4. Nếu có mirror, xác định Maven thực tế kết nối tới URL mirror hay Central trực tiếp.
5. Chạy kiểm thử ứng dụng để xác nhận dependency phù hợp; riêng việc Maven tải thành công chưa chứng minh API chạy đúng.

Bài thực hành chỉ tiêu thụ một release công khai. Không cần đăng ký namespace hoặc tài khoản publisher.

## 10. Điều gì xảy ra nếu thêm Gradle vào cùng hệ thống?

**Maven Central là repository độc lập với công cụ build.** Ứng dụng Gradle cũng có thể dùng các artifact công khai đó bằng cấu hình:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
~~~

Ví dụ trên dùng Gradle Kotlin DSL. Maven và Gradle có **cơ chế cấu hình, cache và chính sách resolve riêng**, nên không thể lấy `~/.m2/settings.xml` làm bằng chứng Gradle đã áp dụng cùng mirror hoặc credential. Nhưng cả hai có thể truy xuất cùng tọa độ artifact công khai trên Central.

Trong CI/CD hỗn hợp Maven/Gradle, nên thống nhất nguồn repository được phép dùng và chính sách phiên bản, sau đó cấu hình mỗi công cụ theo cơ chế riêng của nó.

## 11. Chẩn đoán lỗi resolve dependency và plugin

| Hiện tượng | Khả năng thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `Could not find artifact` | Sai GAV, sai version, chưa publish hoặc kho không có artifact | Tra lại tọa độ và repository hiệu lực |
| `Could not transfer artifact` | Mạng/proxy/mirror/TLS gặp sự cố | Kiểm tra kết nối và URL thực tế |
| HTTP `401` hoặc `403` | Thiếu quyền đối với repository riêng/mirror | Kiểm tra server ID và credential trong settings/CI |
| Dependency tải được, plugin không tải được | `pluginRepositories` khác `repositories` | Xem cấu hình repository cho plugin |
| `-SNAPSHOT` không tồn tại trên Central | Central không phải snapshot repository | Dùng kho snapshot có quyền truy cập |
| Snapshot đã cập nhật nhưng build còn dùng bản cũ | Cache, metadata, update policy | Kiểm tra timestamp snapshot, `-U` và proxy cache |
| Máy cá nhân chạy được nhưng CI lỗi | Local cache hoặc settings khác | Thử build với môi trường sạch; so sánh repository/credential |
| Maven offline không build được | Chưa đủ artifact/plugin trong cache | Tải các dependency cần thiết khi có mạng |
| Version đã resolve nhưng chạy sai chức năng | Xung đột dependency hoặc vấn đề API | Xem cây dependency, version chọn và kiểm thử ứng dụng |

Các lệnh chẩn đoán hữu ích:

~~~bash
# Xem cây dependency đã resolve
mvn dependency:tree

# Xem POM sau kế thừa và profile
mvn help:effective-pom

# Xem settings hiệu lực
mvn help:effective-settings

# Kiểm tra cập nhật snapshot và các release từng bị ghi nhận thiếu
mvn -U verify

# Chỉ dùng artifact đã có trong local cache
mvn -o verify

# Log chi tiết để phân tích lỗi khó
mvn -X verify
~~~

Với `-X` và các lệnh xem settings, **không chia sẻ nguyên log nếu còn chứa dữ liệu nhạy cảm**. Cần che secret, token, URL nội bộ hoặc thông tin có thể giúp truy cập hệ thống.

### Tình huống: máy cá nhân chạy được, CI không tải nổi artifact trên Central

Giả sử CI của tổ chức không được truy cập Internet trực tiếp và chỉ có đường đến repository manager nội bộ:

1. Xác nhận CI có `settings.xml` với mirror `mirrorOf=central` trỏ đến repository manager được phép sử dụng.
2. Kiểm tra repository manager thực sự proxy được nội dung Central hoặc đã cache các bản cần thiết.
3. Nếu mirror có xác thực, kiểm tra `<server><id>` trùng với **ID mirror** và CI đã cấp credential đúng.
4. Tại CI, xem thông báo lỗi và HTTP status để xác định vấn đề ở mạng, quyền hay GAV.
5. Khi resolve thành công, chạy build/test trong môi trường sạch để chắc chắn dự án không vô tình dựa vào artifact chỉ có trên máy cá nhân.

Không nên khắc phục lỗi bằng cách commit mật khẩu vào POM hay đổi bừa version của thư viện.

## 12. Gợi ý vận hành Maven trong CI/CD

Một quy trình tiêu thụ dependency đáng tin cậy cần kiểm soát đồng thời **tọa độ artifact**, **nguồn repository** và **môi trường build**:

- Chốt GAV cụ thể cho các bản build phát hành; hạn chế SNAPSHOT và version range/dynamic version nếu không được quản lý.
- Cung cấp cấu hình repository/mirror của tổ chức bằng settings phù hợp, kiểm thử trên runner sạch và tránh phụ thuộc vào cache cá nhân.
- Đưa credentials vào hệ thống quản lý secret của CI; phân tách tài khoản chỉ đọc với tài khoản có quyền publish.
- Ghi lại cây dependency, version plugin, kết quả kiểm thử và thông tin build để truy vết sự cố.
- Sử dụng HTTPS và chính sách kho đáng tin cậy; khi cần, kiểm tra checksum, chữ ký, nguồn gốc và tình trạng bảo mật của dependency.
- Trong pipeline **xuất bản thư viện**, bổ sung bước ký, upload/validate/publish qua Central Publisher Portal và kiểm chứng tiêu thụ bằng GAV công khai.

**GAV cố định chưa bảo đảm toàn bộ build tái lập tuyệt đối**: JDK, phiên bản plugin, nội dung mirror, cấu hình hệ điều hành và những đầu vào khác cũng có thể ảnh hưởng kết quả.

## 13. Câu hỏi tự kiểm tra

**1. Không khai báo `<repositories>` thì Maven vẫn tải dependency được bằng cách nào?**

*Đáp án:* Maven kế thừa Central mặc định từ Super POM (trong cấu hình thông dụng); môi trường có thể dùng mirror để thay đường kết nối.

**2. Chạy `mvn install` ở máy A, vì sao máy B không nhìn thấy artifact vừa build?**

*Đáp án:* `install` chỉ thêm artifact vào local repository của máy A. Máy B cần artifact tại repository từ xa hoặc cách chia sẻ phù hợp.

**3. `mirrorOf=central` có xóa vai trò của Maven Central không?**

*Đáp án:* Không. Nó điều hướng yêu cầu dự định gửi đến repository ID `central` qua mirror. Mirror có thể proxy/cache Central.

**4. Có thể dùng `<repositories>` thay thế hoàn toàn `<pluginRepositories>` không?**

*Đáp án:* Không. Plugin Maven có nhóm repository riêng; phải kiểm tra đúng cấu hình khi thiếu plugin.

**5. Chỉ có Central mặc định thì có thể tải mọi `-SNAPSHOT` không?**

*Đáp án:* Không. Phải cấu hình một repository hỗ trợ snapshot và nơi đó thực sự có artifact mong muốn.

**6. `<distributionManagement>` và `<repositories>` khác nhau thế nào?**

*Đáp án:* Distribution management mô tả đích triển khai cho cơ chế deploy, còn repositories cung cấp nguồn tìm/tải dependency.

**7. Có được coi một thư viện an toàn chỉ vì đã xuất hiện trên Maven Central không?**

*Đáp án:* Không. Việc xuất hiện trên repository công khai không thay thế đánh giá giấy phép, nguồn gốc, khả năng tương thích hay an ninh dependency.

## 14. Tài liệu tham khảo chính thức

- Apache Maven — Introduction to Repositories: https://maven.apache.org/guides/introduction/introduction-to-repositories.html
- Apache Maven — POM và Super POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html
- Apache Maven — Using Mirrors for Repositories: https://maven.apache.org/guides/mini/guide-mirror-settings.html
- Apache Maven — Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Apache Maven — Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Sonatype Central — About the Central Repository: https://central.sonatype.org/pages/about/
- Sonatype Central — Publisher Portal Guide: https://central.sonatype.org/publish/publish-portal-guide/

**Điểm cần nhớ:** Maven Central là một nguồn **tải các release công khai** cho Maven; Super POM thường cung cấp cấu hình Central mặc định. Local repository lưu các tệp đã tải, còn settings và mirror có thể đổi đường kết nối thực tế. Việc xuất bản lên Central là một quy trình riêng yêu cầu namespace, POM, artifact, chữ ký và sự chấp nhận của Central Publisher Portal.

