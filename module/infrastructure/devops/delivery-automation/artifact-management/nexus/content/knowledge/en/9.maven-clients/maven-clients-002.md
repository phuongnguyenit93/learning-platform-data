# Phân biệt repository tải thư viện và pluginRepository

> **Chương:** Maven client
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Bối cảnh:** Học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact Maven trong chuỗi build/phát hành, kết hợp repository hosted, proxy, group, quyền truy cập và tích hợp CI/CD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `<repositories>` và `<pluginRepositories>` trong Maven và mô tả **Maven tải loại artifact nào** từ mỗi danh sách.
2. Giải thích vì sao dependency ứng dụng tải thành công nhưng plugin build vẫn lỗi, dù đều có dạng artifact Maven.
3. Phân biệt các phần tử `<dependencies>`, `<build><plugins>`, `<distributionManagement>`, `<mirrors>` và `<servers>` để tránh cấu hình sai.
4. Cấu hình Maven dùng **Maven group repository trong Nexus** cho cả dependency và plugin, theo `pom.xml` hoặc `settings.xml`.
5. Xử lý khác biệt release/snapshot, Maven local cache, quyền truy cập, plugin prefix và metadata.
6. Áp dụng cấu hình có thể tái lập cho pipeline CI/CD và kiểm tra việc Maven có còn truy cập trực tiếp kho công cộng hay không.

## 2. Tại sao có hai danh sách repository?

Maven sử dụng các artifact dạng JAR/POM cho **hai mục đích khác nhau**:

- **Thư viện của dự án (project dependencies):** các thành phần ứng dụng cần để biên dịch, kiểm thử hoặc chạy. Ví dụ `org.apache.commons:commons-lang3:3.14.0`, `org.junit.jupiter:junit-jupiter-api:5.10.2`.
- **Plugin build (Maven plugins):** mã thực thi giúp Maven thực hiện một bước của vòng đời build. Ví dụ `org.apache.maven.plugins:maven-compiler-plugin:3.13.0` để biên dịch, `maven-surefire-plugin` để chạy unit test, `maven-deploy-plugin` để publish artifact.

Cả hai đều được lưu trong **Maven repository layout** với cấu trúc tọa độ `groupId:artifactId:version`, tệp `.pom`, `.jar` và metadata. Tuy nhiên, Maven có **hai tập cấu hình nguồn tải** riêng:

| Nhu cầu | Cấu hình trong POM | Cấu hình trong `settings.xml` | Ví dụ artifact |
| --- | --- | --- | --- |
| Tải dependency, parent POM và các artifact dùng để xây dựng mô hình/dự án | `<repositories><repository>...` | `<profiles><profile><repositories>...` | `commons-lang3-3.14.0.jar`, BOM/parent POM |
| Tìm và tải Maven build/reporting plugins và các thành phần cần để chạy plugin | `<pluginRepositories><pluginRepository>...` | `<profiles><profile><pluginRepositories>...` | `maven-compiler-plugin-3.13.0.jar` |
| Publish artifact do chính dự án tạo ra | `<distributionManagement><repository>...` và `<snapshotRepository>` | `<servers><server>...` để lấy credential | `orders-api-1.7.3.jar`, `orders-api-1.7.3.pom` |
| Thay thế endpoint tải của repository đã được khai báo/ kế thừa | Không khai báo `<mirrors>` trong `pom.xml` | `<mirrors><mirror>...` | Chuyển `central` sang Nexus group |

**Điểm quyết định:** `<repositories>` và `<pluginRepositories>` là **hai danh sách nguồn tải**. Chúng có thể trỏ tới **cùng URL Nexus group** nhưng không trở thành một phần tử XML duy nhất.

### 2.1. Ví dụ cụ thể trên một dự án

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
  </dependency>
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
    </plugin>
  </plugins>
</build>
```

Ở đây, `commons-lang3` là **dependency** của ứng dụng; `maven-compiler-plugin` là **plugin** Maven chạy để biên dịch dự án. Nếu công ty đặt một kho Nexus chỉ chứa thư viện ứng dụng mà không có các plugin Maven cần dùng, build vẫn có thể lỗi khi thực thi `mvn compile`.

Plugin cũng có **dependency của chính plugin**. Đó là thành phần cần để plugin hoạt động, không tự động trở thành dependency runtime/compile của ứng dụng. Khi chẩn đoán lỗi `PluginResolutionException`, phải kiểm tra **plugin repository và những artifact cần để giải quyết plugin**.

### 2.2. Sơ đồ luồng hai loại artifact

```mermaid
flowchart LR
    MVN["Maven CLI / CI"] --> ART["Resolve project dependencies"]
    MVN --> PLU["Resolve Maven build plugins"]
    ART --> RP["repositories / repository"]
    PLU --> PR["pluginRepositories / pluginRepository"]
    RP --> MIR["Mirror selection trong settings.xml"]
    PR --> MIR
    MIR --> GROUP["Nexus Maven group"]
    GROUP --> H["Hosted Maven"]
    GROUP --> P["Proxy Maven Central"]
    P --> CENTRAL["Upstream Maven Central"]
    MVN --> PUB["mvn deploy"]
    PUB --> DM["distributionManagement"]
    DM --> REL["Nexus Maven hosted (release/snapshot)"]
```

Sơ đồ thể hiện cấu hình logic. Trong thực tế, Maven còn dùng **local repository** ở máy chạy để cache artifact; một artifact đã có hợp lệ trong cache local có thể không phát sinh request HTTP tới Nexus.

## 3. Super POM: tại sao không khai báo gì mà Maven vẫn tải được?

Mỗi Maven POM kế thừa một **Super POM** phù hợp phiên bản Maven. Super POM khai báo Maven Central dưới **cả hai danh sách**:

```xml
<!-- Sơ đồ rút gọn các phần liên quan trong Super POM -->
<repositories>
  <repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
  </repository>
</repositories>

<pluginRepositories>
  <pluginRepository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
  </pluginRepository>
</pluginRepositories>
```

Các thuộc tính khác như chính sách release/snapshot tùy Super POM của bản Maven cụ thể không được thể hiện đầy đủ trong đoạn rút gọn.

Điều này giải thích một tình huống hay gặp:

1. Developer thêm `<repositories>` trỏ đến Nexus group nhưng **không** thêm `<pluginRepositories>`.
2. Project dependency bắt đầu tải qua Nexus.
3. Plugin build có thể vẫn tải theo **plugin repository mặc định từ Super POM**, thường là Maven Central, nếu chưa có mirror hoặc cấu hình riêng.
4. Ở laptop có Internet, build có vẻ thành công; ở runner CI bị chặn Internet, plugin có thể không resolve được.

**Không nên kết luận rằng vì hai URL mặc định giống nhau nên hai danh sách có chung cấu hình.** Phải kiểm tra effective POM, effective settings và mirror đang áp dụng.

## 4. Định nghĩa XML: repository và pluginRepository

### 4.1. Khai báo trực tiếp trong `pom.xml`

Một project dùng Nexus có thể khai báo tường minh:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">

  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>orders-api</artifactId>
  <version>1.7.3</version>

  <!-- Nguồn tải dependency và POM của dự án -->
  <repositories>
    <repository>
      <id>nexus-dependencies</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <releases><enabled>true</enabled></releases>
      <snapshots><enabled>false</enabled></snapshots>
    </repository>
  </repositories>

  <!-- Nguồn tìm/tải Maven build plugins -->
  <pluginRepositories>
    <pluginRepository>
      <id>nexus-plugins</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <releases><enabled>true</enabled></releases>
      <snapshots><enabled>false</enabled></snapshots>
    </pluginRepository>
  </pluginRepositories>

  <dependencies>
    <dependency>
      <groupId>org.apache.commons</groupId>
      <artifactId>commons-lang3</artifactId>
      <version>3.14.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Đây là **ví dụ rút gọn về cấu hình repository**, không phải project production hoàn chỉnh. Giả sử `maven-public` có Maven Central proxy và các hosted cần thiết, đồng thời người dùng có quyền read. Cả hai danh sách trỏ đến **cùng group** vì group chứa cả thư viện và plugin tương thích Maven layout.

Có thể cấu hình **hai endpoint khác nhau** nếu doanh nghiệp quản trị plugin được phép sử dụng chặt hơn dependency, nhưng mỗi endpoint cần có toàn bộ thành phần phục vụ loại request của nó. Ví dụ `maven-dependencies-group` cho thư viện, `maven-approved-plugins` cho plugin đã kiểm tra. Phải cân nhắc cả các dependency mà chính plugin sử dụng và metadata phục vụ tìm version/prefix.

### 4.2. Vì sao chỉ thêm `<pluginRepositories>` vẫn chưa đủ?

Nếu chỉ khai báo `<pluginRepositories>` mà không cấu hình `<repositories>` hoặc mirror, dependency dự án có thể tiếp tục lấy từ mặc định Central. Điều đó tương tự lỗi cấu hình đảo chiều: plugin đi qua Nexus, thư viện đi trực tiếp Internet.

Một hệ thống có yêu cầu mọi lượt tải phải qua Nexus nên dùng **`settings.xml` với mirror** để kiểm soát tập trung, hoặc bảo đảm các danh sách được khai báo/kế thừa một cách đầy đủ và kiểm tra effective configuration.

### 4.3. Thuộc tính release/snapshot

`<repository>` và `<pluginRepository>` đều có thể có:

```xml
<releases>
  <enabled>true</enabled>
  <updatePolicy>daily</updatePolicy>
  <checksumPolicy>fail</checksumPolicy>
</releases>
<snapshots>
  <enabled>false</enabled>
</snapshots>
```

- `enabled` kiểm soát Maven có xem nguồn đó cho **release** hoặc **snapshot** hay không.
- `updatePolicy` kiểm soát việc kiểm tra cập nhật metadata/artifact từ **phía Maven client**: ví dụ `always`, `daily`, `interval:X`, `never`.
- `checksumPolicy` điều chỉnh phản ứng với vấn đề checksum, chẳng hạn `fail` hoặc `warn`; cần xem cách phiên bản Maven/Nexus và upstream cung cấp checksum.

**Chính sách của Maven client khác cache của Nexus proxy.** Đổi `updatePolicy` ở client không tương đương với **Maximum Metadata Age** hay **Negative Cache TTL** trên Nexus. Nếu client đã chọn refresh nhưng Nexus vẫn giữ negative cache, package mới vẫn có thể chưa thấy.

## 5. Cách khuyến nghị khi tổ chức dùng Nexus: Maven mirror

### 5.1. Tại sao mirror hữu ích?

Thay vì sửa `pom.xml` của hàng trăm dự án, quản trị viên có thể tạo một Maven group như:

```text
maven-releases        hosted: artifact release nội bộ
maven-snapshots       hosted: snapshot nội bộ
maven-central-proxy   proxy: Maven Central
maven-public          group: endpoint đọc cho Maven clients
```

Sau đó cấu hình **`settings.xml` của Maven trên developer machine và runner CI**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <name>Company Nexus Maven Group</name>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Maven dùng `mirrorOf=*` để chuyển các yêu cầu tới **repository từ xa được áp dụng** sang endpoint mirror, bao gồm các nguồn của dependency và plugin. `nexus-public` phải là group có đủ các thành viên chứa artifact cần thiết. Cấu hình mirror có thể làm cho request plugin chạy qua Nexus ngay cả khi Super POM có `<pluginRepositories>` mặc định trỏ đến Central.

**Điểm dễ nhầm:** một Maven `mirror` là quy tắc **thay thế endpoint**. Nó không tự tổng hợp nội dung từ nhiều URL. Nếu cần gộp hosted và proxy, phải cấu hình **Nexus group**, sau đó trỏ mirror vào group.

### 5.2. Quy tắc `mirrorOf` thường gặp

| Giá trị | Phạm vi được match | Khi nào dùng |
| --- | --- | --- |
| `central` | Repository có ID `central` | Chỉ muốn thay Central; repo tùy chỉnh có thể vẫn đi trực tiếp |
| `*` | Các repository ID | Yêu cầu toàn bộ remote downloads theo một Nexus group |
| `external:*` | Repository ngoài local host và không phải `file:` | Muốn để nguyên các repository phục vụ tích hợp local |
| `*,!internal-special` | Phần lớn repository, trừ ID `internal-special` | Có nhu cầu ngoại lệ được phê duyệt |
| `external:http:*` | Các remote HTTP bên ngoài (Maven 3.8.0+) | Thường dùng để chặn/kiểm soát nguồn HTTP không bảo mật |

Khi có nhiều mirror rule, Maven ưu tiên match repository ID chính xác rồi đến các rule phù hợp theo thứ tự; tránh cấu hình chồng chéo khó hiểu. Với cú pháp nhiều điều kiện, viết `*,!internal-special` **không có khoảng trắng tùy tiện** giữa các token.

**Không dùng `mirrorOf=central` rồi khẳng định tất cả yêu cầu đã đi qua Nexus** nếu dự án/parent POM còn khai báo repository khác. Dùng `external:*` hoặc `*` theo chính sách mạng, kết hợp quan sát log/request thực tế.

### 5.3. Snapshot cần hai lớp cấu hình

Ngay cả khi `maven-public` trong Nexus chứa `maven-snapshots`, một Maven client **có thể không tải snapshot** nếu repository tương ứng trong effective POM/settings đang để `<snapshots><enabled>false</enabled>`. Mirror thay URL, **không tự động bật một chính sách snapshot bị tắt**.

Ví dụ Sonatype cho trường hợp cần **đọc release và snapshot từ một group** sử dụng mirror kết hợp profile ghi đè định nghĩa `central` của Super POM và bật snapshots cho cả hai loại nguồn.

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <profiles>
    <profile>
      <id>use-nexus</id>
      <repositories>
        <repository>
          <id>central</id>
          <url>https://invalid.example/placeholder</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>central</id>
          <url>https://invalid.example/placeholder</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>use-nexus</activeProfile>
  </activeProfiles>
</settings>
```

Trong ví dụ trên, URL `https://invalid.example/placeholder` cố ý là **giá trị không dùng để kết nối**: mirror `*` phải thay nó bằng Nexus group. Nếu mirror không áp dụng, build thất bại và cần sửa settings, không kết nối trực tiếp tới URL này.

Chỉ bật snapshot plugin nếu quy trình phát triển thực sự cần; với production nên ưu tiên plugin release có version rõ ràng. Nếu không yêu cầu snapshot, ví dụ mirror đơn giản ở mục 5.1 là cấu hình ít rủi ro hơn.

### 5.4. Mirroring và những trường hợp không nên áp dụng máy móc

- Nếu integration test cần repository `file:` hoặc localhost, `mirrorOf=*` có thể redirect ngoài ý muốn; xem xét `external:*` theo chính sách tổ chức.
- Nếu parent POM hoặc plugin khai báo remote repository đặc biệt mà Nexus group không proxy, build có thể lỗi dù trên Internet package tồn tại.
- Một vài artifact/plugin nằm trên repository của đối tác cần credentials upstream: Nexus proxy phải được quản trị viên cấu hình đúng, hoặc ngoại lệ được phê duyệt.
- Settings của developer machine có thể khác runner CI. Việc có `~/.m2/settings.xml` trên laptop không chứng minh runner cũng dùng cùng mirror.
- Nếu sử dụng repository manager khác, mirror phải trỏ tới đúng repository group của hệ thống đó; không trỏ thẳng vào hosted chỉ chứa sản phẩm nội bộ.

## 6. `settings.xml`, `servers` và quyền truy cập Nexus

**`settings.xml`** nằm ở phạm vi user (`~/.m2/settings.xml`) hoặc global Maven installation; CI thường cung cấp file riêng bằng tham số `-s`. Với Nexus private group, Maven cần credential để đọc dependency và plugin.

### 6.1. Chứng thực khi sử dụng mirror

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

**`server.id` phải khớp với `mirror.id`** khi request đã được mirror chuyển đến Nexus. Trong trường hợp không dùng mirror, `server.id` khớp với repository ID tương ứng của `<repository>` hoặc `<pluginRepository>`.

`${env.NEXUS_READ_USER}` và `${env.NEXUS_READ_PASSWORD}` dùng cú pháp nội suy biến môi trường mà Maven hỗ trợ trong settings. Chỉ dẫn **không chứa secret thực** trong template; CI phải inject biến từ secret manager vào process Maven. File settings đã có mật khẩu thực hoặc đã được điền secret vẫn cần bảo vệ quyền truy cập và không được đưa vào Git.

### 6.2. Quyền publish: cấu hình riêng

Đường đi **download** khác **publish**. Plugin `maven-deploy-plugin` có thể được tải qua `pluginRepositories` hoặc mirror, nhưng **đích mà nó publish** lấy từ `distributionManagement` hoặc cơ chế deploy được cấu hình tương ứng.

Ví dụ `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Phần credential bổ sung trong `settings.xml` của pipeline release:

```xml
<servers>
  <server>
    <id>nexus-releases</id>
    <username>${env.NEXUS_PUBLISH_USER}</username>
    <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
  </server>
  <server>
    <id>nexus-snapshots</id>
    <username>${env.NEXUS_PUBLISH_USER}</username>
    <password>${env.NEXUS_PUBLISH_PASSWORD}</password>
  </server>
</servers>
```

Đây là **đoạn XML bổ sung**, không phải một `settings.xml` độc lập đầy đủ. Nếu kết hợp với mục 6.1, đặt tất cả `<server>` trong **một** `<servers>` của file hợp lệ.

Maven chọn `snapshotRepository` cho version kết thúc bằng `-SNAPSHOT`, còn bản release dùng `repository`. Tài khoản publish chỉ cần quyền ghi vào hosted tương ứng và quyền đọc phù hợp; không cấp quyền quản trị Nexus để giải quyết lỗi plugin download.

## 7. Trường hợp sử dụng `settings.xml` profile thay cho mirror

Trong một số hệ thống, quản trị viên muốn **chọn riêng** endpoint cho project dependencies và build plugins thay vì áp dụng mirror chung. Có thể cấu hình profile trong settings:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>company-repositories</id>
      <repositories>
        <repository>
          <id>company-dependencies</id>
          <url>https://nexus.example.internal/repository/maven-dependencies-group/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>company-plugins</id>
          <url>https://nexus.example.internal/repository/maven-approved-plugins/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>

  <activeProfiles>
    <activeProfile>company-repositories</activeProfile>
  </activeProfiles>
</settings>
```

**Cảnh báo vận hành:** việc chỉ thêm hai repository trong profile **không loại bỏ mọi nguồn kế thừa** từ POM, parent và Super POM. Nếu cần bảo đảm mọi request đều qua kho nội bộ, hãy thiết kế mirror phù hợp và kiểm tra effective model/network. Cũng phải chắc chắn các group `maven-dependencies-group` và `maven-approved-plugins` đã được tạo và chứa đầy đủ nội dung cần thiết; chúng chỉ là tên giả định.

Profile chỉ có hiệu lực khi được kích hoạt bằng `<activeProfiles>`, `-Pcompany-repositories` hoặc cơ chế activation phù hợp. Một profile có mặt trong file nhưng không active sẽ không cấp thêm repository cho build.

## 8. Quy trình Maven giải quyết dependency và plugin trong CI

### 8.1. Vòng đời build tiêu biểu

```mermaid
sequenceDiagram
    autonumber
    participant CI as CI runner
    participant MVN as Maven
    participant LOC as Local ~/.m2/repository
    participant NEX as Nexus Maven group
    participant UP as Upstream (qua proxy)
    CI->>MVN: mvn -B -s settings-nexus.xml verify
    MVN->>LOC: Kiểm tra project dependencies
    opt Chưa có hoặc cần refresh
        MVN->>NEX: GET dependency/POM/metadata
        NEX->>UP: Truy vấn khi proxy miss/stale
        UP-->>NEX: Artifact
        NEX-->>MVN: Artifact
        MVN->>LOC: Lưu artifact
    end
    MVN->>LOC: Kiểm tra compiler/surefire plugins
    opt Chưa có hoặc cần refresh
        MVN->>NEX: GET plugin/POM/dependencies
        NEX->>UP: Truy vấn khi proxy miss/stale
        UP-->>NEX: Artifact
        NEX-->>MVN: Artifact plugin
        MVN->>LOC: Lưu plugin
    end
    MVN-->>CI: Kết quả build/test
```

Sơ đồ rút gọn: trong thực tế Maven có thể tải parent POM, BOM, plugin prefix metadata, extension và artifact khác trước khi chạy goal; Maven chọn repository từ effective settings/POM rồi áp dụng mirror trước khi truy cập remote.

### 8.2. Vì sao cache “ấm” che giấu cấu hình lỗi?

Maven lưu dependency và plugin trong **local repository** (mặc định thường là `~/.m2/repository`). Trên laptop đã build nhiều lần, compiler plugin có thể sẵn trong cache. Dù `pluginRepositories` hoặc mirror đang sai, build vẫn thành công nếu không cần fetch thêm.

Để kiểm tra đường tải thực sự, dùng một **local repository trống riêng cho bài test**, chẳng hạn:

```bash
# Chạy trong project thử nghiệm; thư mục /tmp/maven-nexus-test
# phải là nơi pipeline có quyền ghi và có thể xóa sau bài test.
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
```

Lệnh gọi một **plugin có tọa độ/version rõ ràng** và giải quyết dependency của project. Đây là bài kiểm tra kết hợp: Maven phải tải plugin và dependency mà nó cần, sau đó tải project dependencies. Chọn version plugin phù hợp với Maven/JDK của lab; nếu công cụ đang nằm trong cache local thử nghiệm, kết quả không phản ánh lần fetch mới.

Một lệnh có thể kiểm tra compile/test thực tế:

```bash
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-test-verify \
  verify
```

Nếu trong project có plugin version chưa pin hoặc plugin/snapshot từ kho ngoài, việc fail có thể do định nghĩa build chứ không chỉ do Nexus. Phải đọc lỗi theo **tọa độ artifact và repository được Maven chọn**.

### 8.3. Pin phiên bản plugin và dependency

Nên khai báo version rõ ràng cho plugin build và dependency thiết yếu, trong `pom.xml` hoặc parent/bom/pluginManagement được kiểm soát:

```xml
<build>
  <pluginManagement>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
      </plugin>
    </plugins>
  </pluginManagement>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

`pluginManagement` định nghĩa version/config được kế thừa hoặc áp dụng cho plugin khi được dùng; không nên hiểu mọi plugin liệt kê trong `pluginManagement` đều tự chạy. Maven cũng có các plugin mặc định được ràng buộc bởi packaging/lifecycle; pin các plugin cần thiết giúp build có tính dự đoán hơn.

Nếu có yêu cầu artifact provenance/chữ ký và kiểm tra dependency, tích hợp CI với scanner/policy tương ứng; Nexus repository group chỉ tập trung **lưu/phân phối**, không tự bảo đảm plugin an toàn.

## 9. Quy trình kiểm tra effective repositories

Khi nghi ngờ Maven không sử dụng Nexus đúng cách, điều tra theo thứ tự:

1. **Xác định Maven thật sự dùng settings nào:** `-s path`, user settings, global settings, container/Jenkins tool config. Cẩn thận rằng CI và laptop có thể khác nhau.
2. **Xem effective settings:** xác nhận `mirrors`, `servers`, profile active, URL và repository IDs.
3. **Xem effective POM:** xác nhận `repositories`, `pluginRepositories`, release/snapshot policy và nguồn từ parent/Super POM.
4. **Chạy lại với local cache cô lập:** tránh trường hợp artifact tồn tại sẵn.
5. **Đối chiếu log phía Nexus:** request có tới group/proxy đúng không? Có 401/403/404/5xx, cache negative hoặc upstream offline không?
6. **Kiểm tra chính sách Nexus:** member group, version policy, quyền read của account, TLS, maven layout.
7. **Chỉ sửa đúng lớp:** POM/settings để thay nguồn; role/privilege để sửa quyền; proxy cache để xử lý stale; hosted/distributionManagement để sửa publish.

Ví dụ lệnh quan sát:

```bash
mvn -B -s settings-nexus.xml help:effective-settings
mvn -B -s settings-nexus.xml help:effective-pom -Dverbose
```

Hai lệnh trên sử dụng **maven-help-plugin**; do đó nếu plugin resolution đang hỏng và plugin chưa có trong local cache, chính lệnh kiểm tra có thể thất bại. Khi đó đọc thủ công các file settings/POM cùng parent và log hiện có, hoặc sử dụng môi trường đã có help plugin để kiểm kê.

**Không paste nguyên effective-settings hoặc log debug ra kênh công khai:** dù một số phiên bản Maven che secret, output vẫn có thể chứa endpoint nội bộ, tham số hay dữ liệu nhạy cảm. Thu gọn/phân loại thông tin trước khi chia sẻ.

## 10. Các lỗi phổ biến: hiểu đúng thông điệp

| Triệu chứng/log | Tài nguyên bị ảnh hưởng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| `Could not resolve dependencies for project ...` | Dependency ứng dụng | `<repositories>`, mirror, group, version, policy, auth, cache | Kiểm tra tọa độ dependency và nơi Maven tải |
| `PluginResolutionException` hoặc `Plugin ... could not be resolved` | Build plugin hoặc dependency của plugin | `pluginRepositories`, mirror, plugin version, auth, group members | Xác minh plugin POM/JAR và phụ thuộc qua Nexus |
| `No plugin found for prefix 'foo'` | Plugin prefix metadata/discovery | Plugin group chưa khai báo, metadata/plugin repo thiếu, tên goal sai | Dùng tọa độ đầy đủ; kiểm tra `pluginGroups` và plugin repositories |
| `Failed to execute goal ...` | Plugin đã được tìm thấy và bắt đầu chạy | Lỗi thực thi plugin, JDK, project/source/test | Đọc stack trace/goal; đừng tự kết luận Nexus lỗi |
| `401 Unauthorized` | Dependency hoặc plugin | Chưa cấp credential, `server.id` không khớp mirror/repository ID | Kiểm tra settings và quyền đọc Nexus |
| `403 Forbidden` | Dependency hoặc plugin | Account thiếu privilege, hoặc chính sách repository | Xem role/privilege, endpoint và policy đang bật |
| `404 Not Found` | Artifact/POM/metadata | Sai version/coordinate, group thiếu thành viên, upstream không có, negative cache | Kiểm tra upstream, cache, release/snapshot policy |
| `Plugin ... not found` chỉ trên CI | Plugin repository / cache | Laptop đã cache, CI không có mirror hoặc không ra Internet | So sánh effective settings và thử cache riêng |
| Snapshot dependency dùng được nhưng snapshot plugin không thấy | Plugin snapshot | `snapshots` bị tắt trong `pluginRepositories` | Bật có kiểm soát, kiểm tra group và TTL |
| Maven tải dependency qua Nexus nhưng plugin ra Internet | Plugin repository defaults | Mới khai báo `<repositories>`, chưa dùng mirror | Cấu hình `mirrorOf=*` hoặc plugin repository tương ứng |
| `Non-resolvable parent POM` | Parent POM | Parent không có local/relativePath, dependency repo/mirror sai | Kiểm tra parent tọa độ và nguồn tải project repository |
| `No plugin descriptor found` hoặc `Invalid plugin descriptor` | Nội dung plugin | Artifact sai packaging/corrupt, cache hỏng hoặc upload sai | Xác minh phiên bản plugin, POM/JAR và checksum |
| `PKIX path building failed` | HTTPS tới Nexus hoặc upstream | Truststore/CA/TLS chain | Cài CA được tin cậy theo policy; không tắt TLS verification |
| `Blocked mirror for repositories ...` | Repository HTTP không bảo mật | Maven block mặc định hoặc mirror blocked policy | Chuyển nguồn sang HTTPS và endpoint hợp lệ |
| Tải version mới vẫn báo thiếu dù đã `-U` | Local hoặc Nexus cache | `.lastUpdated` phía client, negative cache Nexus, upstream chưa có | Kiểm tra hai tầng cache; invalidate Nexus có kiểm soát nếu cần |

### 10.1. `-U` giúp gì, và không giúp gì?

Tham số `-U` yêu cầu Maven kiểm tra cập nhật snapshots và các release thiếu tùy cơ chế Maven/version; hữu ích khi metadata hoặc kết quả trước đó bị cache. **`-U` không buộc Nexus proxy xóa negative cache** và không làm upstream tự xuất bản artifact.

Ví dụ khi plugin vừa được publish lên upstream nhưng client báo thiếu:

1. Xác minh plugin tọa độ/version thực sự có trên upstream.
2. Kiểm tra repository group/hosted/proxy đang chứa plugin và chính sách release/snapshot.
3. Xem negative cache hoặc metadata cache trên Nexus; invalidate cache ở repository tương ứng khi có căn cứ.
4. Chạy lại client bằng `-U` hoặc local cache cô lập tùy tình huống.
5. Đọc log để phân biệt không có plugin, sai certificate, thiếu quyền hay lỗi runtime của plugin.

Không xóa cả `~/.m2` của CI fleet hoặc toàn bộ cache/blob Nexus chỉ để giải quyết một artifact thiếu.

## 11. So sánh với những cấu hình dễ bị nhầm

| Cấu hình | Điều được chỉ định | Tác động chính | Điều **không** tự làm |
| --- | --- | --- | --- |
| `<dependencies>` | Thư viện cụ thể của project | Tham gia classpath và dependency graph theo scope | Không chọn URL remote trực tiếp |
| `<repositories>` | Danh sách kho tải project dependencies/POM | Cho Maven nguồn để resolve dependency | Không buộc mọi plugin dùng cùng nguồn |
| `<build><plugins>` | Plugin nào và goal/config nào được thực thi | Build behavior | Không khai báo nguồn tải plugin |
| `<pluginManagement>` | Quản lý version/config plugin trong hệ POM | Quy ước plugin | Không tự thực thi tất cả plugin |
| `<pluginRepositories>` | Danh sách kho tìm/tải plugin Maven | Plugin resolution | Không tự quy định kho tải project dependencies |
| `<mirrors>` trong settings | Thay endpoint của repository được match | Có thể hướng cả dependency và plugin tới Nexus | Không gộp artifact hay bật snapshot policy |
| `<servers>` trong settings | Credential theo repository/mirror ID | Xác thực tải hoặc publish | Không chọn artifact/version |
| `<distributionManagement>` | Đích publish release/snapshot | `mvn deploy` và publishing | Không quyết định nơi lấy compiler plugin |
| `maven-public` (Nexus group) | Thành viên hosted/proxy cùng Maven format | Tập hợp nội dung phục vụ đọc | Không phải đích publish artifact thông thường |
| `maven-releases` (hosted) | Lưu bản release do CI publish | Phân phối artifact nội bộ | Không proxy mọi plugin trên Central |
| Maven local `~/.m2/repository` | Cache artifact ở máy build | Giảm request remote khi hợp lệ | Không thay thế Nexus trong tổ chức |

## 12. Quy hoạch bảo mật plugin trong chuỗi cung ứng phần mềm

Plugin Maven là **mã được chạy trong tiến trình build**; vì vậy plugin độc hại hoặc bị chiếm quyền có thể tác động trực tiếp đến mã nguồn, môi trường CI và thông tin nhạy cảm. Phân biệt repository giúp kiểm soát plugin có chủ đích:

- **Giới hạn nguồn plugin:** quản trị viên xét duyệt remote proxy/group phù hợp, tránh để runner tự kết nối Internet tùy ý.
- **Pin plugin versions:** sử dụng version cụ thể đã được kiểm thử, cân nhắc checksum/chữ ký/provenance và chính sách cho artifact được phê duyệt.
- **Tách tài khoản read/publish:** runner chỉ có quyền tải từ group; pipeline release được ghi vào hosted đúng đích. Không dùng tài khoản admin Nexus.
- **Bảo vệ secret của CI:** không cho plugin không tin cậy chạy với credential rộng; cô lập runner và cấp token ngắn hạn theo khả năng.
- **Duy trì audit:** lưu commit, build run, Maven/JDK version, plugin/dependency versions và tọa độ artifact đã publish.
- **Kiểm định dependency:** phần mềm phân tích thành phần, SBOM và chính sách quản lý lỗ hổng hỗ trợ rà soát, nhưng Nexus Repository cơ bản không mặc nhiên kiểm định và ký mọi plugin.
- **Kiểm soát repository IDs:** thư viện/parent có thể khai báo repository bổ sung; chính sách mirror phù hợp giúp hạn chế tải trực tiếp từ nguồn không được phép.
- **Không sử dụng plugin snapshot trên pipeline phát hành** trừ khi có quy trình version pinning, phê duyệt và rollback rõ ràng.

**Plugin repository là điểm kiểm soát rủi ro build**, không chỉ là chi tiết cấu hình XML. Cùng một dependency ứng dụng có thể chỉ được load lúc chạy, nhưng plugin Maven được thực thi ngay trong pipeline nơi có quyền đối với mã, artifact và credential.

## 13. Bài thực hành: tìm và sửa lỗi thiếu plugin trên Nexus

**Mục tiêu:** chứng minh `<repositories>` và `<pluginRepositories>` là hai nguồn tải độc lập; kiểm tra mirror chung sửa vấn đề và bảo đảm cả plugin lẫn thư viện được lấy qua Nexus.

**Điều kiện:** một Nexus Repository 3 chạy trên lab, Maven 3.x/4.x theo môi trường, một dự án Java nhỏ, một Maven group `maven-public` proxy Maven Central. Dùng hostname `nexus.example.internal` làm placeholder, thay bằng endpoint thật. Chỉ thực hành trên project/runner test.

### Bước 1 — Khai báo dependency và plugin

Trong `pom.xml` khai báo `commons-lang3` là dependency và `maven-compiler-plugin` là plugin như phần 2.1, pin version tương thích JDK. Cấu hình `<repositories>` trỏ tới Nexus group, **chưa** thêm `<pluginRepositories>`.

**Quan sát mong đợi:** dependency có thể tải qua Nexus; plugin có thể dùng mặc định từ Super POM và tiếp tục đi Central. Nếu plugin đã cache local, cần dùng local repository riêng để thấy lượt tải thật.

### Bước 2 — Đọc effective POM và log

Dùng lệnh `mvn help:effective-pom -Dverbose` nếu Help Plugin đã sẵn có hoặc được resolve. Quan sát `repositories` và `pluginRepositories` sau inheritance/profile. Kiểm tra log nơi tải `commons-lang3` và `maven-compiler-plugin`. Ghi rõ URL nào thực sự được dùng, thay vì chỉ đọc URL có trong POM.

Nếu runner bị hạn chế outbound và plugin chưa có trong local cache, có thể xuất hiện lỗi giải quyết plugin; đây chính là tình huống cần phân tích.

### Bước 3 — Thêm mirror qua `settings.xml`

Tạo `settings-nexus.xml` với `mirrorOf=*` và URL Nexus group như phần 5.1. Nếu group private, thêm `server` có ID khớp và secret lấy từ CI.

```bash
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-nexus-lab \
  verify
```

Kiểm tra request phía Nexus (nếu có quyền truy cập log/metrics), Maven log và kết quả build. Cả dependency và plugin tải mới phải qua group khi cấu hình mirror hợp lệ.

### Bước 4 — Kiểm tra lỗi snapshot được cấu hình sai

Trong lab riêng, thử một **snapshot plugin** chỉ có tại hosted snapshot được kiểm soát. Nếu `<pluginRepositories>`/effective policy không bật snapshots, plugin có thể không resolve dù group Nexus chứa nó. Bật snapshots theo chính sách phù hợp trong profile và quan sát khác biệt; không đưa snapshot plugin chưa được duyệt vào release production.

### Bước 5 — Viết báo cáo ngắn

| Thử nghiệm | Nguồn dependency Maven | Nguồn plugin Maven | Kết quả build | Giải thích |
| --- | --- | --- | --- | --- |
| Chỉ có `<repositories>` trong POM | Ghi từ log | Ghi từ log | Pass/Fail | Super POM có plugin repository riêng |
| Thêm `<pluginRepositories>` phù hợp | Ghi từ log | Ghi từ log | Pass/Fail | Hai danh sách được khai báo rõ |
| Dùng `mirrorOf=*` tới `maven-public` | Ghi từ log | Ghi từ log | Pass/Fail | Mirror thay endpoint cho cả hai |
| Tắt snapshot trong plugin repo | Ghi từ log | Ghi từ log | Pass/Fail | Snapshot policy của Maven |
| Bật snapshot trong plugin repo lab | Ghi từ log | Ghi từ log | Pass/Fail | Thay đổi effective policy |

Nếu không có plugin snapshot tự quản lý, có thể bỏ hai hàng cuối nhưng phải giải thích lý thuyết snapshot policy và nêu cách kiểm chứng khi có lab phù hợp.

## 14. Tình huống thường gặp ở doanh nghiệp

### Tình huống A: Laptop chạy được, Jenkins runner lỗi compiler plugin

Developer khai báo Nexus `maven-public` trong `<repositories>` của POM. Laptop build được. Trên Jenkins runner bị chặn Internet, `maven-compiler-plugin` chưa có cache nên Maven báo lỗi resolve plugin.

**Phân tích:** `<repositories>` cho dependency không bảo đảm plugin được tải qua cùng nơi. Super POM vẫn có plugin repository mặc định. Kiểm tra effective settings của Jenkins; cấu hình `mirrorOf=*` trỏ Nexus group hoặc `<pluginRepositories>` đúng, sau đó chạy trên local cache riêng. Kiểm tra group có Maven Central proxy và quyền read.

### Tình huống B: Plugin có trong hosted nhưng vẫn bị báo không tìm thấy

Team DevOps upload plugin phiên bản `2.0-SNAPSHOT` vào `maven-snapshots`. Maven group `maven-public` chứa hosted đó; dependency snapshots hoạt động nhưng plugin `2.0-SNAPSHOT` thất bại.

**Phân tích:** snapshot policy của nguồn plugin có thể vẫn tắt. Kiểm tra effective `<pluginRepositories>`, profile đang active, mirror, group member và metadata; chỉ bật plugin snapshots trên môi trường cần thiết. Tải được dependency snapshot không đồng nghĩa plugin snapshots được bật.

### Tình huống C: `mvn deploy` tải plugin qua Nexus nhưng upload thất bại

`maven-deploy-plugin` resolve thành công từ `maven-public`. Khi publish `orders-api:1.7.3`, Maven trả `401` hoặc `403` tại `maven-releases`.

**Phân tích:** plugin download dùng plugin repo/mirror. Publish lấy đích từ `distributionManagement` và credential theo `server.id` của `nexus-releases`. Kiểm tra tài khoản CI publish, role/privilege, version policy và tính bất biến của release. Không sửa pluginRepository để giải quyết quyền deploy.

### Tình huống D: Plugin prefix `foo:run` không được nhận diện

Một custom Maven plugin có tọa độ `com.acme.build:foo-maven-plugin:1.2.0` được lưu trong hosted. Lệnh `mvn foo:run` báo không có plugin cho prefix `foo`, nhưng gọi tọa độ đầy đủ có thể resolve.

**Phân tích:** prefix discovery sử dụng plugin group và metadata; `settings.xml` có thể cần `<pluginGroups><pluginGroup>com.acme.build</pluginGroup></pluginGroups>`, bên cạnh `pluginRepositories`/mirror phù hợp. Cũng cần xác minh plugin descriptor và prefix metadata. Để cô lập lỗi phát hiện prefix, thử lệnh dạng `mvn com.acme.build:foo-maven-plugin:1.2.0:run` và kiểm tra plugin có goal `run` thật.

### Tình huống E: Thêm mirror nhưng các SNAPSHOT vẫn lỗi

Admin thêm `mirrorOf=*` tới group chứa snapshot. Build release hoạt động, project yêu cầu `1.4-SNAPSHOT` vẫn báo không tìm thấy.

**Phân tích:** mirror chỉ thay endpoint; cần kiểm tra `<snapshots><enabled>true</enabled>` trong effective repository phù hợp, group membership, auth, version policy và negative/metadata cache Nexus. Không lấy `-U` làm giải pháp duy nhất.

## 15. Checklist cấu hình Maven client với Nexus

- [ ] Biết **repository tải thư viện** là `<repositories>/<repository>`; **plugin repository** là `<pluginRepositories>/<pluginRepository>`.
- [ ] Biết Maven Super POM có mặc định Central cho cả hai loại repository.
- [ ] Nexus Maven group có hosted/proxy cần thiết, các member cùng Maven format và chính sách rõ ràng.
- [ ] Dùng `settings.xml` với mirror phù hợp để hướng dependency và plugin tới Nexus trên cả laptop/CI, nếu tổ chức yêu cầu tập trung.
- [ ] `mirrorOf=*` đã được kiểm thử với các trường hợp repository nội bộ/file/local, có ngoại lệ nếu được phê duyệt.
- [ ] Release/snapshot policies trong effective POM/settings phù hợp nhu cầu dependency và plugin; không giả định mirror bật snapshot.
- [ ] Nếu group cần auth, `server.id` khớp `mirror.id`; credential được lấy từ secret store.
- [ ] `distributionManagement` publish vào hosted, tài khoản deploy có privilege tối thiểu; không publish vào group.
- [ ] Đã pin version plugin và dependency quan trọng, có review/provenance phù hợp với chính sách bảo mật.
- [ ] Đã kiểm tra `help:effective-settings`, `help:effective-pom` khi có thể và xác minh URL thực tế qua log.
- [ ] Đã thử local repository sạch để tránh Maven local cache che giấu lỗi cấu hình.
- [ ] Khi build lỗi, tách rõ dependency resolution, plugin resolution, plugin prefix, plugin execution và publish permission.
- [ ] Đã có quy trình kiểm tra Maven local cache, Nexus proxy cache, upstream và TLS/auth trước khi invalidate hoặc dọn dữ liệu.
- [ ] CI ghi nhận Maven/JDK version, POM/parent, settings được cung cấp và thông tin artifact/version cho audit.

## 16. Tài liệu tham khảo

1. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `<repositories>`, `<pluginRepositories>`, `<distributionManagement>` và các khai báo build.
2. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `<servers>`, `<mirrors>`, `<profiles>`, repository IDs và plugin repositories trong settings.
3. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `*`, `external:*` và cơ chế thay thế endpoint.
4. [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html): thứ tự nguồn tải, inheritance, effective settings/POM và mirror.
5. [Apache Maven — Super POM](https://maven.apache.org/ref/3-LATEST/maven-model-builder/super-pom.html): định nghĩa mặc định Central trong `repositories` và `pluginRepositories`.
6. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): cấu hình Maven group, proxy/hosted và `settings.xml` mirror cho Nexus Repository.

## 17. Kết luận

`<repositories>` trả lời **Maven tìm thư viện và project artifact ở đâu**; `<pluginRepositories>` trả lời **Maven tìm plugin phục vụ quá trình build ở đâu**. Hai loại artifact dùng Maven repository layout tương tự nhau và có thể được phục vụ qua cùng **Nexus Maven group**, nhưng Maven giữ hai tập nguồn tải riêng. Khi cần tập trung mọi request qua Nexus, `settings.xml` với mirror phù hợp là cơ chế quan trọng; cần kiểm tra thêm release/snapshot policy, credentials, local cache và effective POM để tránh build chỉ chạy được trên một máy.

Để vận hành chuỗi CI/CD tin cậy, hãy luôn tách **download dependency**, **download plugin** và **publish artifact** thành ba luồng cần kiểm tra. Phân biệt đúng luồng giúp chẩn đoán lỗi nhanh và giảm nguy cơ tải plugin trực tiếp từ nguồn không được quản lý.
