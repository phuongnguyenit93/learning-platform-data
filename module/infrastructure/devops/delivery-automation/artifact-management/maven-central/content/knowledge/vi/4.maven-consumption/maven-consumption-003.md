# Phân biệt repositories, pluginRepositories và distributionManagement

## 1. Ba cấu hình, ba câu hỏi khác nhau

Trong dự án Maven, một lệnh như `mvn package` có thể cần tải thư viện của ứng dụng, tải plugin dùng để biên dịch/đóng gói và tạo artifact để sử dụng sau này. Nếu dự án còn phát hành thư viện ra một kho lưu trữ từ xa, Maven cần biết **địa chỉ nhận bản phát hành**. Ba nhu cầu này liên quan đến ba cấu hình dễ bị nhầm:

| Phần tử trong POM | Câu hỏi được giải quyết | Tác động chính |
| --- | --- | --- |
| `<repositories>` | **Tải dependency dự án ở đâu?** | Chỉ định các remote repository để phân giải dependency và metadata của thư viện mà dự án sử dụng. |
| `<pluginRepositories>` | **Tải Maven build plugin ở đâu?** | Chỉ định các remote repository để phân giải plugin Maven và những artifact phục vụ plugin. |
| `<distributionManagement>` | **Xuất bản artifact đã build tới đâu?** | Cung cấp đích triển khai cho các công cụ phát hành phù hợp, điển hình là Maven Deploy Plugin. |

**Hai phần tử đầu phục vụ chiều tải về (*consumption*); phần tử thứ ba phục vụ chiều đưa artifact lên (*publication*).** Cả ba đều có thể chứa URL trông giống nhau, nhưng ý nghĩa khác nhau vì Maven dùng chúng cho các tác vụ khác nhau.

Trong module Maven Central, phân biệt chính xác các phần tử này giúp người học khai báo dependency theo GAV, chuẩn bị POM, xử lý plugin build và cấu hình CI/CD công bố thư viện JVM mà không lẫn lộn giữa nơi **đọc** và nơi **ghi**.

### Minh họa các luồng

```mermaid
flowchart LR
    P["Dự án Maven / pom.xml"]
    R["repositories"]
    PR["pluginRepositories"]
    DM["distributionManagement"]
    C["Kho dependency (ví dụ Maven Central)"]
    PL["Kho Maven plugin"]
    DEST["Kho nhận bản phát hành"]
    P -->|"resolve dependency"| R
    R -->|"download POM/JAR"| C
    P -->|"resolve build plugin"| PR
    PR -->|"download plugin"| PL
    P -->|"mvn deploy hoặc quy trình publish tương thích"| DM
    DM -->|"upload artifact"| DEST
```

Sơ đồ minh họa các hướng dữ liệu ở mức khái niệm. Thực tế Maven còn sử dụng repository cục bộ, cấu hình `settings.xml`, parent POM, Super POM và mirror khi xác định remote repository có hiệu lực.

## 2. `repositories`: nguồn tải dependency của dự án

### 2.1. Dependency được phân giải từ đâu?

Giả sử một ứng dụng khai báo:

```xml
<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.16</version>
  </dependency>
</dependencies>
```

Maven sử dụng tọa độ `org.slf4j:slf4j-api:2.0.16` để tìm POM và JAR tương ứng, sau đó đọc POM để xử lý dependency bắc cầu nếu có. Những remote repository dành cho quá trình này được xác định qua cấu hình repository có hiệu lực.

Trong một dự án Maven thông thường, **Maven Central đã được định nghĩa mặc định qua Super POM**. Vì thế, khi thư viện công khai có sẵn trên Maven Central, chỉ khai báo dependency thường đã đủ; không cần chép lại cấu hình repository Central vào mọi `pom.xml`.

Nếu dự án sử dụng thư viện tại repository riêng của công ty, POM có thể khai báo thêm:

```xml
<repositories>
  <repository>
    <id>company-releases</id>
    <name>Company release repository</name>
    <url>https://repo.example.org/repository/maven-releases/</url>
    <releases>
      <enabled>true</enabled>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </repository>
</repositories>
```

URL `https://repo.example.org/...` ở đây chỉ là địa chỉ minh họa; cần thay bằng endpoint thực tế khi triển khai. `<id>` là tên nhận diện repository trong cấu hình Maven, không phải `groupId` của thư viện.

Các nhánh `<releases>` và `<snapshots>` quy định repository có được xem xét cho từng loại phiên bản hay không. Nếu bật cả hai ở một repository không hỗ trợ snapshot, Maven vẫn không thể tự tạo tệp snapshot chưa tồn tại.

### 2.2. `repositories` không có nghĩa là đăng tải thư viện

Khai báo `company-releases` trong `<repositories>` giúp **consumer tìm và tải** dependency từ địa chỉ đó. Nó **không** cấp quyền đẩy artifact lên repository và không biến một lần chạy `mvn package` thành bản phát hành.

Ngược lại, nếu bạn chỉ cấu hình `<distributionManagement>` trỏ đến một kho riêng, một dự án tiêu thụ thư viện ở nơi khác **không tự biết** phải tải dependency từ kho đó. Phía consumer vẫn cần cấu hình repository giải quyết được dependency, trừ khi endpoint tương ứng đã có sẵn trong cấu hình hiệu lực.

### 2.3. Cơ chế tra cứu không chỉ có một URL

Maven có **local repository** (thường là `~/.m2/repository`) để giữ artifact tải về, cùng các artifact do `mvn install` tạo. Khi một artifact chưa có trong local repository hoặc cần kiểm tra cập nhật theo chính sách, Maven mới truy vấn remote repository phù hợp. Quá trình này chịu ảnh hưởng của:

- `pom.xml` hiện tại, parent POM và Super POM.
- Các profile đang hoạt động trong `settings.xml` hoặc POM.
- Thứ tự/chính sách repository và mirror.
- Chính sách lưu cache, kiểm tra bản phát hành hoặc snapshot.

Đối với thư viện công khai trên Maven Central, không nên thêm nhiều repository không rõ nguồn gốc vì chúng có thể thay đổi địa điểm Maven tìm artifact và làm tăng rủi ro sử dụng dependency ngoài dự kiến.

## 3. `pluginRepositories`: nguồn tải plugin dùng để build

### 3.1. Plugin là artifact khác với dependency ứng dụng

Maven build plugin thực hiện những tác vụ như biên dịch, kiểm thử, đóng gói, sinh mã hay deploy. Một ứng dụng có thể dùng thư viện `slf4j-api` để ghi log, trong khi Maven sử dụng `maven-compiler-plugin` để biên dịch mã nguồn. Cả hai đều có thể là artifact trong Maven repository, nhưng được phân giải theo hai cơ chế khác nhau:

- Dependency khai báo dưới `<dependencies>` tham gia classpath và đồ thị phụ thuộc của **dự án** theo scope.
- Build plugin khai báo dưới `<build><plugins>` thực hiện goal trong **vòng đời build**, có classpath và dependency phục vụ plugin riêng.

Ví dụ cấu hình plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>17</release>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Khi Maven cần plugin biên dịch, nó phân giải plugin theo nhóm repository dành cho **plugin**. `<repositories>` chỉ dành cho dependency dự án nên không phải cách khai báo nguồn plugin một cách trực tiếp.

### 3.2. Cấu hình kho plugin riêng

Nếu tổ chức sử dụng plugin nội bộ như `com.example.build:quality-maven-plugin:1.0.0` và artifact này chỉ có trên kho riêng, có thể thêm:

```xml
<pluginRepositories>
  <pluginRepository>
    <id>company-build-plugins</id>
    <name>Company Maven plugin repository</name>
    <url>https://repo.example.org/repository/maven-plugins/</url>
    <releases>
      <enabled>true</enabled>
    </releases>
    <snapshots>
      <enabled>false</enabled>
    </snapshots>
  </pluginRepository>
</pluginRepositories>
```

Tên phần tử bên trong là **`<pluginRepository>`** (số ít), trong khi container là **`<pluginRepositories>`** (số nhiều). Tương tự, container `<repositories>` chứa những phần tử `<repository>`.

Maven Central cũng là nguồn plugin mặc định trong cấu hình Maven thông thường. Không cần thêm `pluginRepositories` chỉ để dùng những plugin Maven phổ biến có trên Central.

### 3.3. Dấu hiệu chẩn đoán khi phân giải plugin lỗi

Giả sử dự án tải được dependency ứng dụng từ kho riêng nhưng chạy `mvn package` lại báo:

```text
Plugin com.example.build:quality-maven-plugin:1.0.0
or one of its dependencies could not be resolved
```

Thông báo này cần được xem theo **luồng plugin**, bao gồm:

1. Có đúng tọa độ và phiên bản plugin không?
2. Plugin hoặc các dependency phục vụ plugin có trong kho mà Maven đang dùng để phân giải plugin không?
3. `pluginRepositories`, mirror, quyền truy cập hoặc cache có khiến Maven dùng nhầm endpoint không?

Thêm URL vào `repositories` rồi kỳ vọng chắc chắn giải quyết được plugin là nhầm phạm vi. Ngược lại, thêm URL vào `pluginRepositories` không làm dependency ứng dụng thông thường có thể được tải từ URL đó.

Nếu một lệnh được gọi bằng *plugin prefix*, chẳng hạn `mvn compiler:compile`, Maven còn có thể phải phân giải prefix sang tọa độ plugin; quá trình này cũng liên quan đến thông tin plugin và plugin repository.

## 4. `distributionManagement`: đích triển khai artifact do dự án tạo ra

### 4.1. Repository nhận bản phát hành

Với một dự án thư viện JVM, sau khi chạy `mvn package`, artifact nằm trong thư mục build như `target/`. `mvn install` cài artifact vào **local repository**. Để đưa artifact ra một remote repository dùng chung bằng Maven Deploy Plugin, dự án cần biết **đích deploy**.

Ví dụ minh họa:

```xml
<distributionManagement>
  <repository>
    <id>company-release-deploy</id>
    <name>Company release deployment</name>
    <url>https://repo.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>company-snapshot-deploy</id>
    <name>Company snapshot deployment</name>
    <url>https://repo.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

`<repository>` là đích cho phiên bản release, còn `<snapshotRepository>` là đích cho bản có phiên bản kết thúc bằng `-SNAPSHOT`. Việc repository có chấp nhận uploads hay không vẫn phụ thuộc quyền truy cập, chính sách server và công cụ phát hành.

Giả sử `pom.xml` có:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.3.0</version>
```

Với quy trình Deploy Plugin tương thích, `mvn deploy` sẽ tìm đích release `company-release-deploy`. Nếu chuyển sang `<version>1.4.0-SNAPSHOT</version>`, nó sẽ chọn đích `company-snapshot-deploy` khi được cấu hình. **Đây là hành động xuất bản**, nên chỉ thực hiện khi build, kiểm thử, thông tin phiên bản và quyền phát hành đã sẵn sàng.

### 4.2. Một URL có thể xuất hiện ở hai nơi nhưng phục vụ hai hướng

Nếu hệ thống repository manager của tổ chức dùng một endpoint cho cả đọc và ghi, URL đó có thể xuất hiện đồng thời trong:

- `<repositories>` của consumer: endpoint nơi **download** dependency.
- `<distributionManagement>` của publisher: endpoint nơi **upload** artifact.

Việc giống URL không làm hai phần tử trở thành tương đương. Thậm chí trong một hệ thống thực tế, tổ chức có thể cho consumer đọc qua **repository group/mirror** nhưng yêu cầu publisher upload trực tiếp vào **hosted repository** khác.

### 4.3. Maven Central có quy trình xuất bản riêng

Maven Central là nơi **consumer tải** thư viện JVM công khai rất phổ biến; vì thế nó thường tham gia qua `repositories` mặc định. Để **publisher công bố** artifact lên Maven Central, ngoài GAV và POM hợp lệ, cần xác minh namespace, chuẩn bị các thành phần được yêu cầu, ký artifact và sử dụng **cơ chế xuất bản hiện hành của Sonatype Central Portal hoặc công cụ tương thích**.

Không nên tự cho rằng cấu hình `<distributionManagement>` trỏ vào URL `repo.maven.apache.org/maven2` sẽ cho phép upload lên Maven Central. Đây là endpoint phân phối cho consumer. Với những quy trình dùng **Central Publishing Maven Plugin**, plugin xuất bản có cấu hình và luồng upload của riêng nó; khi đó không thể suy ra toàn bộ hành vi phát hành chỉ từ `distributionManagement` của Maven Deploy Plugin.

Phân biệt hai quy trình rất hữu ích cho CI/CD: `mvn deploy` tới repository manager nội bộ có thể dựa vào `distributionManagement`, còn xuất bản qua Central Portal phải tuân theo hướng dẫn và plugin phù hợp với cổng công bố đang sử dụng.

## 5. POM xác định chính sách, `settings.xml` giữ cấu hình theo môi trường

### 5.1. Cấu hình kho dùng chung và mirror

Trong doanh nghiệp, `settings.xml` thường đặt ở `~/.m2/settings.xml` (theo người dùng) hoặc thư mục `conf/settings.xml` của Maven (toàn cục). Quản trị viên có thể tạo profile và mirror để các developer/CI sử dụng kho chung mà không phải thêm repository nội bộ vào từng dự án.

Ví dụ một mirror chỉ chuyển truy vấn tới Central qua proxy của tổ chức:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-central-proxy</id>
      <name>Internal proxy for Maven Central</name>
      <url>https://repo.example.org/repository/maven-central-proxy/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Đây là ví dụ minh họa, không phải endpoint có thật. `mirrorOf=central` yêu cầu Maven dùng mirror này khi truy cập repository có id `central`; nó có thể ảnh hưởng quá trình tải **cả dependency lẫn plugin** từ Central. Chính sách `mirrorOf=*` rộng hơn có thể chuyển hướng tất cả remote repository phù hợp; cần cấu hình có chủ đích.

Mirror dành cho **phân giải/tải remote artifact**; đừng dùng mirror như cách định nghĩa nơi upload của `mvn deploy`. Đích xuất bản thuộc cấu hình và công cụ deploy/publish tương ứng.

### 5.2. Giữ thông tin xác thực ngoài POM

POM có thể được commit và công bố công khai, nên không đặt username, password, token hoặc khóa riêng trong URL hoặc phần XML của POM. Thông tin xác thực cho các server Maven được liên kết qua `<id>` trong `settings.xml`.

Ví dụ, nếu đích deploy có id `company-release-deploy`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>company-release-deploy</id>
      <username>${env.RELEASE_REPO_USER}</username>
      <password>${env.RELEASE_REPO_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Maven hỗ trợ biểu thức biến môi trường trong `settings.xml`; ở ví dụ này CI/CD phải cung cấp `RELEASE_REPO_USER` và `RELEASE_REPO_TOKEN` thông qua cơ chế quản lý bí mật. Dấu `<id>` phải khớp với đích repository sử dụng credential. Nếu mirror có `id` riêng và cần xác thực để **tải** artifact, `settings.xml` cũng cần server credential tương ứng với id mirror đó.

Ví dụ trên chỉ minh họa mô hình cấu hình Maven thông thường. Các plugin hoặc cổng xuất bản chuyên biệt có thể yêu cầu tên server, token và quy trình xác thực khác, vì vậy cần đọc tài liệu của công cụ đang dùng.

### 5.3. Nguồn cấu hình hiệu lực

Trong Maven, cấu hình cuối cùng còn chịu ảnh hưởng bởi parent POM, active profiles, Super POM và `settings.xml`. Một số lệnh phục vụ quan sát:

```bash
# Xem mô hình POM có hiệu lực của dự án
mvn help:effective-pom

# Xem settings có hiệu lực trên máy đang chạy
mvn help:effective-settings

# Hiển thị dependency dự án sau phân giải
mvn dependency:tree
```

Những goal `help:*` cần Maven Help Plugin, còn `dependency:tree` cần Maven Dependency Plugin khả dụng. Khi chia sẻ log hoặc đầu ra trong môi trường công ty, hãy kiểm tra và che các URL nội bộ, tên tài khoản hoặc dữ liệu nhạy cảm có thể xuất hiện.

## 6. Ví dụ xuyên suốt: một công ty vừa sử dụng vừa phát hành thư viện

Nhóm A xây dựng `com.example:report-core:1.3.0`, sử dụng thư viện logging công khai từ Maven Central, cần build bằng một plugin nội bộ và phát hành ra repository manager của công ty.

POM dưới đây **chỉ là phần cấu hình liên quan đến ba cơ chế**, chưa phải một POM độc lập đầy đủ metadata release:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.3.0</version>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>
  </dependencies>

  <repositories>
    <repository>
      <id>company-releases</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
  </repositories>

  <pluginRepositories>
    <pluginRepository>
      <id>company-build-plugins</id>
      <url>https://repo.example.org/repository/maven-plugins/</url>
    </pluginRepository>
  </pluginRepositories>

  <build>
    <plugins>
      <plugin>
        <groupId>com.example.build</groupId>
        <artifactId>quality-maven-plugin</artifactId>
        <version>1.0.0</version>
      </plugin>
    </plugins>
  </build>

  <distributionManagement>
    <repository>
      <id>company-release-deploy</id>
      <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>company-snapshot-deploy</id>
      <url>https://repo.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Trong ví dụ này:

1. Maven tìm dependency `slf4j-api` từ Maven Central (đã có mặc định) và có thể tìm các dependency dự án khác từ `company-releases`.
2. Maven cần `quality-maven-plugin` từ `company-build-plugins`; plugin và phiên bản ví dụ được giả định tồn tại tại đó.
3. Khi nhóm A chạy deploy theo quy trình Maven Deploy Plugin và đã được cấp quyền, bản release `1.3.0` được gửi tới `company-release-deploy`.
4. Nhóm B muốn **tiêu thụ** `report-core:1.3.0` phải có quyền đọc và cấu hình một repository chứa bản đó; chỉ vì nhóm A đã deploy thành công không có nghĩa nhóm B tự động nhìn thấy endpoint.

URL phát hành và URL tải đều có dạng Maven repository. Khác biệt nằm ở **vai trò của phần tử POM và hướng giao dịch**.

## 7. Các nhầm lẫn thường gặp và cách xử lý

| Hiện tượng | Nhầm lẫn cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Dependency nội bộ báo `Could not find artifact` | Chỉ có `distributionManagement`, thiếu đường tải dependency ở phía consumer | Cấu hình `repositories` hoặc mirror/profile chứa repository có artifact; kiểm tra GAV, chính sách release/snapshot và quyền đọc. |
| Maven không tải được plugin nội bộ | Đã thêm repository vào `repositories` nhưng plugin không thuộc đường phân giải dependency dự án | Kiểm tra `pluginRepositories` và mirror/profile dành cho plugin; xác minh GAV plugin và quyền truy cập. |
| `mvn deploy` báo thiếu repository triển khai | Chỉ khai báo `repositories` hoặc `pluginRepositories` | Thiết lập đích deploy phù hợp trong `distributionManagement` hoặc tham số/cơ chế deploy được công cụ hỗ trợ. |
| `mvn deploy` trả `401 Unauthorized` hoặc `403 Forbidden` | URL có thể đúng nhưng server credential hoặc quyền ghi thiếu/sai | Kiểm tra `<id>` trong `distributionManagement` và `settings.xml`, token và quyền upload. |
| Build tải dependency từ URL khác POM | Mirror hoặc profile trong `settings.xml` thay đổi repository hiệu lực | Kiểm tra effective settings, mirror và profile đang hoạt động. |
| Phát hành `-SNAPSHOT` thất bại | Snapshot bị gửi vào kho chỉ cho phép release | Kiểm tra `snapshotRepository` và chính sách server. |
| Có thể đọc từ Maven Central nhưng không publish được | Nhầm endpoint phân phối thành endpoint nhận upload | Thực hiện quy trình xác minh namespace và xuất bản của Central Portal với plugin/công cụ phù hợp. |
| `mvn dependency:tree` không hiện build plugin | Đồ thị dependency dự án khác đồ thị plugin | Xem phần `build/plugins` và log phân giải plugin; `dependency:tree` không phải danh sách mọi build plugin. |

## 8. Bài thực hành

### Bài 1 — chọn phần tử đúng

Với mỗi yêu cầu dưới đây, chọn `repositories`, `pluginRepositories` hoặc `distributionManagement` và giải thích:

1. Dự án phải tải thư viện `com.example:domain-model:2.1.0` từ repository riêng.
2. Dự án phải thực thi `com.example.build:codegen-maven-plugin:1.2.0`, chỉ được lưu trữ tại kho plugin nội bộ.
3. Pipeline cần đẩy `com.example:domain-model:2.2.0` tới kho release của công ty.
4. Một ứng dụng đã tải được mọi dependency nhưng lỗi khi chạy goal của một plugin nội bộ.
5. Một nhóm dùng Maven Central để tải SLF4J và chuẩn bị phát hành thư viện riêng lên Maven Central.

Gợi ý: các đáp án tương ứng cho ba yêu cầu đầu là `repositories`, `pluginRepositories`, `distributionManagement`. Với yêu cầu thứ năm, cần phân biệt cấu hình **consume qua Central** với **publish qua Central Portal**.

### Bài 2 — phân tích lỗi CI/CD

Một job có `distributionManagement` trỏ đến `https://repo.example.org/repository/maven-releases/`, `pom.xml` có phiên bản `1.5.0` và CI chạy `mvn deploy`. Log báo `401 Unauthorized`, trong khi `mvn dependency:tree` chạy thành công.

Hãy giải thích vì sao tải dependency thành công không chứng minh quyền upload; tìm `<id>` của đích deploy; kiểm tra cấu hình `settings.xml` mà CI nạp và quyền của token. Không đưa token thật vào log hay bài nộp.

### Bài 3 — tự kiểm tra với dự án Maven mẫu

Trong một dự án Maven có thể truy cập Maven Central, khai báo `org.slf4j:slf4j-api:2.0.16` rồi chạy:

```bash
mvn dependency:tree
mvn help:effective-pom
```

Xác định dependency được tải từ repository nào khi không cấu hình `repositories` riêng; tìm danh sách plugin trong effective POM; giải thích vì sao chạy các goal Help/Dependency cần plugin nhưng **không cần viết `pluginRepositories` tùy chỉnh** nếu Maven Central đã đủ. Sau đó phác họa riêng phần `distributionManagement` cho một repository thử nghiệm giả định, chưa cần thực hiện upload.

Người học hiểu vững bài khi có thể giải thích ba phần tử theo đúng hành động **tải dependency – tải plugin – xuất bản artifact**, biết khi nào Maven Central mặc định đã đủ, biết cách dùng `settings.xml` và `<id>` để cấu hình quyền truy cập, và tránh dùng endpoint phân phối của Maven Central làm đích upload.
