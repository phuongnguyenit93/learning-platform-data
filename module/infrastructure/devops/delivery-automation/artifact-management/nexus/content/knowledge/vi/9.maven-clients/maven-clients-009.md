# Chẩn đoán endpoint, profile và thông tin cấu hình Maven hiệu lực khi dùng Sonatype Nexus Repository

## 1. Mục tiêu và tình huống thực tế

Trong hệ thống dùng **Sonatype Nexus Repository** để quản lý và phân phối artifact, Maven có thể đọc dependency qua một **group repository** như `maven-public`, Nexus proxy truy xuất Maven Central hoặc kho ngoài, còn pipeline CI/CD đẩy JAR lên **hosted repository** `maven-releases` hay `maven-snapshots`. Khi các cấu hình này được sử dụng cùng nhau, câu hỏi “Maven đang gọi URL nào?” không thể trả lời chỉ bằng cách mở `pom.xml`.

Một project có thể khai báo Maven Central trong POM nhưng được mirror về Nexus qua `settings.xml`. Một profile chỉ được kích hoạt trên laptop nhưng không active trên CI khiến Maven dùng repository khác. Hoặc người dùng có password đúng nhưng `<server><id>` không khớp mirror ID, dẫn đến HTTP 401.

Bài học trong chương **Maven client** giúp bạn:

1. Tìm đúng các nguồn cấu hình Maven đang sử dụng, kể cả trong CI.
2. Đọc `help:effective-settings`, `help:effective-pom` và `help:active-profiles`.
3. Phân biệt endpoint đọc dependency/plugin, mirror, credential và endpoint deploy.
4. Tái hiện request bằng local Maven repository riêng để loại trừ cache cũ.
5. Chẩn đoán sai profile, URL, 401/403, 404, lỗi TLS, offline mode và lỗi plugin.

Các URL `nexus.example.org` và tên kho/tài khoản trong bài là ví dụ giả định. Hãy thay bằng cấu hình thực và kiểm tra hành vi tương ứng với Maven, Maven Help Plugin và Nexus Repository version đang chạy.

## 2. Bản đồ các nguồn cấu hình Maven

| Nguồn | Vị trí thường gặp | Có thể thay đổi gì? |
| --- | --- | --- |
| **Project POM** | `pom.xml`, các module | Dependencies, plugin, repositories, pluginRepositories, profile, distributionManagement |
| **Parent POM / Super POM** | Từ quan hệ kế thừa và mặc định của Maven | Dependency/plugin management và repository mặc định |
| **Global settings** | Thư mục cài Maven `conf/settings.xml` | Mirror, server, HTTP proxy, profile |
| **User settings** | `~/.m2/settings.xml` | Mirror, server, proxy, profile của user |
| **Settings tùy chọn** | `-s /path/to/settings.xml`, `-gs /path/to/global-settings.xml` | Thay đường dẫn settings mặc định tương ứng |
| **Cấu hình project** | `.mvn/maven.config`, `.mvn/jvm.config`, Maven Wrapper | Các CLI/JVM options và Maven distribution |
| **CLI / môi trường** | `-P`, `-D`, `-o`, `-U`, `JAVA_HOME`, môi trường CI | Profile, properties, offline/update flags, JDK |
| **Local repository** | Thường `~/.m2/repository` hoặc `-Dmaven.repo.local=...` | Artifact/plugin đã tải và metadata cache cục bộ |

Maven hợp nhất settings toàn cục và settings người dùng; với các trường xung đột, **user settings thường có ưu tiên cao hơn**. Còn POM inheritance, active profiles, mirror matching và plugin resolution có quy tắc riêng. Không nên suy ra một thứ tự ưu tiên tuyến tính duy nhất áp dụng cho mọi trường.

**Maven Wrapper** `./mvnw` có thể gọi phiên bản khác `mvn` trên PATH. `.mvn/maven.config` có thể chèn tùy chọn vào mọi lần chạy dự án. Vì vậy hai máy chạy cùng commit vẫn có thể dùng settings, JDK, active profiles và local cache khác nhau.

### 2.1. Chuỗi từ POM tới URL gọi thực tế

```mermaid
flowchart TD
    A["pom.xml + parent POM + active profiles"] --> B["Repositories / pluginRepositories"]
    S["Global/user settings + CLI + .mvn config"] --> C["Maven effective configuration"]
    B --> C
    C --> D{"Có mirror khớp repository ID?"}
    D -- Có --> E["Dùng mirror endpoint, ví dụ Nexus group"]
    D -- Không --> F["Dùng URL repository gốc"]
    E --> G["Credential theo mirror ID"]
    F --> H["Credential theo repository ID nếu cần"]
    G --> I["Maven local cache + network request"]
    H --> I
```

Đây là sơ đồ khái niệm. Tại một thời điểm Maven có thể cần resolve dependency, parent POM, plugin hoặc metadata; request thực tế còn phụ thuộc cache và chính sách release/snapshot.

### 2.2. Phân biệt các phần tử thường bị nhầm

| Phần tử | Vai trò | Ví dụ |
| --- | --- | --- |
| `<repositories>` | Nguồn tải dependency | Repository ID `central` hoặc `company-maven` |
| `<pluginRepositories>` | Nguồn tải Maven build plugins | Plugin repository ID `company-plugins` |
| `<mirrors>` | Chuyển hướng repository khớp `mirrorOf` | Central được mirror về Nexus group |
| `<servers>` | Credential gắn với ID endpoint được chọn | `nexus-public` hoặc `nexus-releases` |
| `<profiles>` | Cấu hình chỉ hoạt động khi profile được kích hoạt | `company-nexus` |
| `<distributionManagement>` | Khai báo đích deploy release/snapshot | Hosted `maven-releases` |
| Local repository | Nơi Maven lưu artifact/plugin cục bộ | `~/.m2/repository` |

**Mirror không tự thay đích deploy**; `distributionManagement` và account publish vẫn cần được cấu hình riêng. Cũng không nên nhầm **Maven local repository** với **Nexus repository** hoặc proxy cache của Nexus.

## 3. Chọn đúng endpoint trong Nexus

| URL minh họa | Loại Nexus repository | Mục đích |
| --- | --- | --- |
| `https://nexus.example.org/repository/maven-public/` | Maven group | Đọc dependency, parent POM và plugin qua tập member |
| `https://nexus.example.org/repository/maven-central-proxy/` | Maven proxy | Proxy tới Maven Central và lưu cache theo yêu cầu |
| `https://nexus.example.org/repository/maven-releases/` | Maven hosted | Publish hoặc đọc release nội bộ |
| `https://nexus.example.org/repository/maven-snapshots/` | Maven hosted | Publish hoặc đọc snapshot nội bộ |

Maven client có thể dùng group để **resolve**, còn CI dùng hosted để **deploy**. Group thường tập hợp các hosted/proxy member, không phải một bản sao dữ liệu riêng. Nếu group thiếu hosted hoặc proxy phục vụ tọa độ cần dùng, Maven có thể nhận 404 dù URL group hoàn toàn hợp lệ.

Ba nơi cần quan sát khi điều tra:

- **Client → Nexus:** URL trong log Maven, mirror, credentials và local cache.
- **Nexus group → member:** hosted/proxy nào chứa artifact? Repository online, policy release/snapshot, quyền và thứ tự member ra sao?
- **Nexus proxy → upstream:** remote storage, TLS, auth, DNS, cache và trạng thái Maven Central/vendor.

Nếu developer truy cập Maven Central được nhưng Maven qua Nexus thất bại, lỗi có thể nằm ở **server Nexus → upstream**, không phải Internet của laptop.

## 4. Thu thập chứng cứ về Maven đang chạy

### 4.1. Phiên bản Maven và Java

Trong thư mục dự án:

```bash
mvn -version
```

Nếu dự án dùng Maven Wrapper:

```bash
./mvnw -version
```

Trên Windows có thể dùng `mvnw.cmd`. Ghi Maven version, Java version, working directory và lệnh Maven đầy đủ (bỏ credential). Nếu CI dùng `mvnw` còn developer dùng `mvn`, hãy đối chiếu trước khi sửa repository settings.

### 4.2. Settings nào thực sự được dùng?

Ví dụ CI chạy:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml clean verify
```

Khi đó Maven dùng đường dẫn settings đã chỉ định tương ứng với **working directory của job**, không mặc định dùng file `~/.m2/settings.xml` mà developer vừa sửa. Kiểm tra xem:

1. Script CI truyền `-s` hoặc `-gs` không?
2. Đường dẫn tới file có đúng theo thư mục hiện tại?
3. File này do repository, job template, secret manager hay image runner cung cấp?
4. Có tùy chọn Maven từ `.mvn/maven.config` hay môi trường thực thi không?
5. Có profile `-P`, `-D`, `-o` hoặc `-U` được thêm ở một bước khác không?

Không in toàn bộ biến môi trường CI để kiểm tra, vì có thể lộ token/password. Với secrets, chỉ xác nhận nguồn inject và tên biến.

### 4.3. Bảng chứng cứ chẩn đoán

| Cần thu thập | Câu hỏi cần trả lời |
| --- | --- |
| Lệnh thực chạy | Maven/Wrapper? `-s`? `-P`? `-D`? Offline? |
| Effective settings | Mirror, server ID, proxy, activeProfiles nào? |
| Effective POM | Repo, pluginRepo, version và profile nào sau khi hợp nhất? |
| Active profiles | Điều kiện kích hoạt thực tế có đúng không? |
| URL request | Maven thực gọi Nexus hay Central/vendor? |
| Loại request | Dependency, plugin, parent POM, deploy hay script ngoài Maven? |
| HTTP status | 401/403, 404, timeout, TLS, cached failure? |
| Cache | Artifact đã nằm trong local Maven repository hay proxy cache chưa? |

## 5. Xem cấu hình hiệu lực với Maven Help Plugin

### 5.1. Effective settings

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-settings \
  -Doutput=./effective-settings.xml
```

Kết quả giúp kiểm tra mirror, server IDs, proxy và các profile từ settings. Bảo vệ tệp này như dữ liệu **có thể nhạy cảm**: một số cấu hình hay plugin có thể hiển thị thông tin nội bộ hoặc credential; không commit hoặc đăng log đầy đủ công khai.

Ví dụ cần tìm:

```xml
<mirrors>
  <mirror>
    <id>nexus-maven-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.org/repository/maven-public/</url>
  </mirror>
</mirrors>
<activeProfiles>
  <activeProfile>company-nexus</activeProfile>
</activeProfiles>
```

Nếu mirror mong muốn không xuất hiện, kiểm tra lại đúng file settings, tham số `-s/-gs` và Maven version. Nếu mirror xuất hiện, điều đó chỉ xác nhận **cấu hình được nhận**, chưa chắc nó khớp repo ID trong request bị lỗi.

### 5.2. Effective POM

Trong project có POM hợp lệ:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-pom \
  -Doutput=./effective-pom.xml
```

Khi plugin version hỗ trợ, có thể bật verbose để tìm nguồn của một số khai báo:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  help:effective-pom -Dverbose \
  -Doutput=./effective-pom-verbose.xml
```

Kiểm tra `repositories`, `pluginRepositories`, `distributionManagement`, dependency management và plugin versions. **Effective POM có thể vẫn ghi Central** dù Maven thực gọi Nexus nhờ mirror: mirror được chọn ở tầng resolution, vì vậy phải kiểm chứng bằng effective settings và log request.

### 5.3. Active profiles

```bash
mvn -B -ntp -s ./ci/maven-settings.xml help:active-profiles
```

Hoặc kích hoạt profile theo chủ đích:

```bash
mvn -B -ntp -s ./ci/maven-settings.xml \
  -Pcompany-nexus help:active-profiles
```

Profile có thể được kích hoạt qua `-P`, `<activeProfiles>` trong settings, hoặc `<activation>` theo property/JDK/OS/file và các điều kiện hỗ trợ. Nếu ID không tồn tại trong nguồn mà Maven đọc, chỉ truyền `-P` không thể tạo repository mới; hãy xem warning và danh sách active profiles thực tế.

**Lưu ý:** Các goal Help Plugin cũng phải được Maven resolve như plugin bình thường. Nếu plugin chưa có trong local cache, một Maven client đang lỗi mạng/mirror có thể không tải được cả `help:effective-settings`. Khi đó bắt đầu từ file cấu hình và log request đầu tiên thay vì kết luận nội dung POM sai.

## 6. Chẩn đoán mirrorOf và credential server ID

### 6.1. Mirror đến Nexus group

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Với `mirrorOf=*`, Maven thay các repository phù hợp bằng endpoint Nexus này khi resolve. Nó có thể phục vụ cả dependency và plugin nếu group có đúng member; không tự thêm upstream vendor còn thiếu vào Nexus group.

| Mẫu mirrorOf | Ý nghĩa |
| --- | --- |
| `*` | Match các repository Maven |
| `central` | Match repository **ID** `central` |
| `external:*` | Match các remote repo ngoài loại localhost/file |
| `*,!special-repo` | Match đa số, trừ repository ID `special-repo` |

Pattern liên quan HTTP external repositories phụ thuộc Maven version. **mirrorOf so khớp ID, không phải URL**. Với nhiều mirror, quy tắc chọn phải được kiểm tra theo phiên bản Maven đang chạy; tránh chồng các rule mơ hồ.

### 6.2. Server ID phải khớp endpoint Maven đã chọn

Với mirror ID `nexus-maven-public`, khai báo credentials tương ứng:

```xml
<servers>
  <server>
    <id>nexus-maven-public</id>
    <username>${env.NEXUS_READ_USER}</username>
    <password>${env.NEXUS_READ_PASSWORD}</password>
  </server>
</servers>
```

Hai biến môi trường là placeholder cho secret được cấp an toàn. Nếu chỉ có `<server><id>central</id>` trong settings nhưng Maven chọn mirror `nexus-maven-public`, credential có thể không được áp dụng dù username/password đúng.

Với repository **không có mirror**, credential được tra theo repository ID. Với **deploy**, credential cần khớp ID của `distributionManagement` (xem phần 8), không phải mirror đọc.

## 7. Chẩn đoán Maven profiles có chứa repository

Có thể dùng một profile settings để bổ sung nguồn Maven. Đây là **phương án cấu hình riêng** với mirror wildcard ở phần 6:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>company-nexus</id>
      <repositories>
        <repository>
          <id>company-maven</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>company-plugins</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases><enabled>true</enabled></releases>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>company-nexus</activeProfile>
  </activeProfiles>
</settings>
```

Profile được khai báo trong `<profiles>` **chưa chắc active**; ở ví dụ trên, `<activeProfiles>` kích hoạt nó. Cấu hình profile bổ sung repository, **không ép mọi URL đi qua Nexus như mirrorOf wildcard**. Khi tổ chức yêu cầu kiểm soát hoàn toàn nguồn tải, cần đánh giá mirror và egress policy.

Những nguyên nhân profile khác nhau giữa laptop và CI:

- Job không truyền `-Pcompany-nexus`, hoặc dùng settings không có `<activeProfiles>` tương ứng.
- `<activation>` phụ thuộc JDK, OS, property hoặc file khác giữa máy.
- Parent POM và POM project khai báo profile cùng ID/khác nguồn; phải kiểm tra cách Maven hợp nhất.
- `activeByDefault` không đồng nghĩa luôn active khi có profile khác được kích hoạt.
- Maven version, `.mvn/maven.config` hoặc tham số CI khác.

Nếu profile `company-nexus` xuất hiện trong effective settings nhưng vắng trong `help:active-profiles`, cần kiểm tra **cơ chế kích hoạt**; việc profile có định nghĩa không đồng nghĩa Maven đã đưa nội dung của nó vào mô hình dùng để build.

## 8. Phân biệt dependency resolution, plugin resolution và deploy

### 8.1. Dependency khác plugin ở nguồn truy xuất

Một Maven project thường khai báo dependencies trong `<dependencies>`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
  </dependency>
</dependencies>
```

Dependencies có thể lấy từ `<repositories>` sau khi Maven áp dụng active profiles, mirror và các policy. **Build plugins** như Maven Compiler Plugin hoặc Maven Surefire Plugin thường được resolve theo `<pluginRepositories>`; plugin cũng có dependencies riêng.

Một tình huống điển hình: Maven tải JAR bình thường nhưng lỗi `PluginResolutionException` hay “No plugin found for prefix”. Khi đó không nên chỉ xem `repositories`; cần đối chiếu `pluginRepositories`, mirror, group membership, version plugin và cache. Nếu `mirrorOf=*` đúng, cả nguồn dependency và plugin thường được chuyển qua cùng Nexus group, nhưng group đó vẫn cần phục vụ đủ artifact plugin liên quan.

### 8.2. Deploy sử dụng endpoint riêng

Phát hành nội bộ bằng Maven Deploy Plugin thường sử dụng `<distributionManagement>` trong POM:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Trong `settings.xml`, thông tin xác thực publish cần có `<server>` ID `nexus-releases` hoặc `nexus-snapshots` tùy bản được deploy. **Mirror resolve không tự thay URL deploy**. Nếu `mvn verify` thành công nhưng `mvn deploy` báo 401/403, phải kiểm tra credential và quyền publish trên **hosted**, version policy và redeploy policy; không cấp quyền ghi vào group/proxy để khắc phục.

Maven `-SNAPSHOT` còn có cách quản lý metadata và tên tệp timestamped. Tọa độ snapshot khai báo trong POM có thể không trùng hoàn toàn tên file vật lý trong hosted repository; hãy kiểm tra metadata khi chẩn đoán lỗi snapshot.

## 9. Kiểm chứng endpoint thực bằng local Maven repository cô lập

Một lần build thành công trên laptop chưa chứng minh Nexus đang phục vụ gói: Maven có thể lấy artifact/plugin từ `~/.m2/repository` mà không gửi request mạng.

### 9.1. Tạo settings chẩn đoán tối thiểu

Ví dụ lưu tệp `settings-diagnostic.xml` tại thư mục làm việc, đã thay domain giả định bằng Nexus thật:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Đây là cấu hình đọc cho môi trường không yêu cầu đăng nhập. Nếu Nexus yêu cầu xác thực, thêm `<servers>` chứa ID mirror và secret phù hợp, theo quy trình bảo vệ mật khẩu. Tệp thử chỉ có mục đích chẩn đoán; trong CI, ưu tiên chính **settings hiệu lực của job** cần điều tra để không che giấu lỗi do settings khác nhau.

### 9.2. Dùng một plugin đã chỉ rõ phiên bản

```bash
mvn -B -ntp -s ./settings-diagnostic.xml \
  -Dmaven.repo.local=./.m2-diagnostic \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0 \
  -Dtransitive=false
```

Lệnh tải artifact demo `commons-lang3:3.14.0`. Maven cũng có thể tải Maven Dependency Plugin và dependencies của chính plugin, nên log không chỉ chứa một request POM/JAR.

- `-Dmaven.repo.local=./.m2-diagnostic` dùng local repository tạm riêng, giúp kiểm tra kết nối thực.
- `-Dtransitive=false` hạn chế lấy dependency bắc cầu của **artifact mục tiêu**, không loại bỏ dependency của Maven plugin đang chạy.
- `-B` chạy batch mode, `-ntp` tắt download progress.
- Chỉ chọn version plugin và thư viện đã được phê duyệt, có thực trong nguồn Nexus đang kiểm tra.

Không xóa local repository thực của developer hoặc proxy cache production để “bắt Maven tải lại”. Sau kiểm tra có thể dọn thư mục chẩn đoán nếu chắc chắn không có job khác sử dụng.

### 9.3. Đối chiếu ba loại bằng chứng

1. **Log Maven:** Có dòng tải từ `https://nexus.example.org/repository/maven-public/` không? Có chuyển sang Central ngoài ý muốn không?
2. **Nexus:** Repository group/member có phục vụ đúng package không? Nếu qua proxy, asset đã cache và log có thông tin upstream không?
3. **Nội dung:** Tệp POM/JAR được tải thành công, có thể xác minh checksum nếu mục tiêu kiểm tra tính toàn vẹn?

Để kiểm tra HTTP độc lập với Maven, có thể dùng GET tới một POM được biết là tồn tại:

```bash
curl --fail --location --show-error \
  --output commons-lang3-3.14.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

Nếu endpoint yêu cầu Basic Auth, có thể dùng `curl --user USERNAME` để nhập password tương tác (khi client hỗ trợ), tránh chèn password vào lệnh hoặc URL. Với PowerShell, dùng `curl.exe` nếu `curl` là alias khác. Không tắt kiểm tra TLS.

**HTTP 200 qua curl** chỉ chứng minh URL có thể trả nội dung; nó không chứng minh Maven đang dùng đúng settings, profile và server ID. Cần phối hợp với log và ba goal Help Plugin.

## 10. Dùng debug log có kiểm soát

Nếu các bước trên chưa làm rõ nguồn URL, có thể dùng Maven debug flag:

```bash
mvn -X -B -ntp -s ./settings-diagnostic.xml \
  -Dmaven.repo.local=./.m2-diagnostic \
  validate
```

Lệnh `validate` thường không bắt buộc tải dependency; nó chỉ giúp xem một phần quá trình startup/configuration. Khi cần debug download, chạy goal thật sự resolve dependency hoặc plugin (như ví dụ phần 9) trong môi trường bảo vệ log.

**Log `-X` có thể chứa dữ liệu nhạy cảm** từ URL, properties, plugin, header hoặc extension. Chỉ bật tại phạm vi phù hợp, kiểm duyệt log trước khi chia sẻ; không tự động đưa raw debug log vào artifact CI công khai.

Các dấu hiệu có ích:

| Dấu hiệu trong log | Phân tích ban đầu |
| --- | --- |
| `Using mirror nexus-maven-public for central` | Maven đã chọn mirror khi resolve repo ID `central` |
| Request tới Maven Central dù cần Nexus | Có thể mirror chưa áp dụng, settings sai hoặc plugin/script tự gọi ngoài Resolver |
| `401 Unauthorized` | Kiểm tra thông tin xác thực, `server id` và endpoint thực được gọi |
| `403 Forbidden` | Kiểm tra quyền read/publish, policy, repository/member và user |
| `404 Not Found` | Path, artifact version, group member, version policy hoặc cache âm |
| `PKIX path building failed` | Chứng chỉ/CA/JDK trust store của client hoặc upstream cần kiểm tra |
| `Unknown host` / `Connect timed out` | DNS, firewall, proxy và hướng kết nối |
| `Non-resolvable parent POM` | Kiểm tra parent coordinates, relativePath, profile và repository resolution |
| `No plugin found for prefix` | Kiểm tra pluginRepositories, plugin metadata và mirror |
| `was not found ... during a previous attempt` | Có thể liên quan cache kết quả tải thất bại của Maven |

Thông báo chỉ là dấu hiệu, không thay thế quan sát URL và request thật. Phân biệt **Maven → Nexus** với **Nexus → Maven Central/vendor upstream** để xác định đúng đầu mối xử lý mạng/TLS.

## 11. Lỗi do local cache, offline mode và update policy

### 11.1. Local Maven repository và kết quả thất bại đã cache

Khi Maven không tìm được artifact, local repository có thể lưu dấu trạng thái như tệp `.lastUpdated`. Những lần chạy tiếp theo có thể sử dụng kết quả cũ theo update policy, không lập tức gọi lại repository. Kiểm tra đúng `-Dmaven.repo.local`, path artifact và profile/endpoint trước khi kết luận Nexus không cập nhật.

### 11.2. Tác dụng của `-U`

`mvn -U` yêu cầu Maven kiểm tra cập nhật theo cơ chế của nó, đặc biệt liên quan snapshot, metadata và lần resolve thất bại; nó có thể hữu ích sau khi upstream phát hành package.

Tuy nhiên `-U`:

- Không biến artifact chưa tồn tại trên upstream thành artifact có thật.
- Không sửa quyền `401/403` hay cấu hình mirror sai.
- Không xóa/invalidate **negative cache tại Nexus proxy**.
- Không thay thế bước kiểm chứng Maven local repository và version policy.

Nếu proxy Nexus trước đó cache kết quả 404, cần kiểm tra TTL và dùng cơ chế invalidate/refresh **đúng repository** khi có lý do, quyền và đánh giá tác động.

### 11.3. Offline mode

Nếu CLI hoặc `.mvn/maven.config` vô tình thêm `-o`, Maven chạy **offline** và không yêu cầu remote repository dù URL Nexus đúng. Một runner có local cache đầy đủ có thể build thành công trong offline mode, nhưng runner mới thiếu plugin sẽ lỗi. Đây không phải bằng chứng rằng Nexus group hoặc proxy đang hoạt động.

### 11.4. Cùng commit, hai runner cho kết quả khác

Những khác biệt thường gặp: Maven/JDK version, `mvnw` vs `mvn`, settings file/secret injection, active profiles, DNS/TLS trust, local cache và update policy. Tái hiện trong môi trường có Maven/JDK, settings và local repo được kiểm soát thay vì chỉ so sánh nội dung `pom.xml`.

## 12. Bảng chẩn đoán lỗi endpoint, profile và cấu hình hiệu lực

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Developer gọi Nexus, CI gọi Central | CI đọc settings khác, mirrorOf không khớp, khác Maven wrapper | So sánh lệnh, `-s`, effective settings và URL trong log |
| Effective POM hiển thị Central nhưng log gọi Nexus | Mirror settings đang hoạt động | Bình thường nếu mirror/group hợp lệ |
| Profile repository có định nghĩa nhưng không active | Thiếu `-P`/activeProfiles hoặc activation không đạt | `help:active-profiles`, nguồn profile, JDK/OS/property |
| Dependency resolve được nhưng Maven plugin báo lỗi | pluginRepositories/mirror/plugin version/cache | Effective POM, log plugin resolution, group members |
| Maven nhận 401 khi đọc group | Mirror ID khác server ID hoặc credential không được inject | Effective settings, secrets source và user read |
| `mvn verify` thành công, `mvn deploy` bị 403 | Credential deploy hoặc policy hosted sai | DistributionManagement, server ID deploy, quyền publish/redeploy |
| Gói vừa xuất bản nhưng Maven vẫn 404 | Coordinates/path sai, snapshot policy, local cache, Nexus negative cache | Kiểm tra upstream/member, metadata TTL và update policy |
| TLS lỗi ở CI, developer không lỗi | JDK CA/trust store khác hoặc TLS proxy | `mvn -version`, cert chain, cấu hình mạng CI |
| Request báo timeout | Mạng từ client tới Nexus hoặc từ Nexus tới upstream lỗi | Kiểm tra DNS/route, proxy, log và health hai phía |
| Maven offline báo plugin thiếu | Có `-o` hoặc cache không đầy đủ | Lệnh, `.mvn/maven.config`, local repo |
| Group không tìm thấy package nội bộ | Hosted chưa là member, sai version, quyền không đủ | Group membership, endpoint, policy và asset thực |
| Cùng một project dùng version khác | Dependency management/BOM/profile/version range khác | Effective POM, active profiles, dependency tree |
| Log nhắc URL ngoài Nexus dù mirror đúng | Plugin, extension hoặc script riêng tự gọi URL | Phân biệt network call ngoài Maven Resolver với dependency resolution |

## 13. Tình huống thực hành có đáp án

**Tình huống A.** `pom.xml` không có URL Nexus, effective POM vẫn hiện Maven Central, nhưng log Maven tải từ `maven-public`. Cấu hình có mâu thuẫn không?

**Đáp án:** Không nhất thiết. Mirror từ effective settings có thể thay URL tại giai đoạn resolution. Xem `mirrorOf` và dòng Maven chọn mirror.

**Tình huống B.** Mirror ID là `nexus-maven-public`; phần `servers` chỉ có `id=central`. Maven trả 401.

**Đáp án:** Cần server ID phù hợp **mirror ID thực sự được chọn**. Đồng thời kiểm tra secret injection, user status và quyền read trên Nexus group.

**Tình huống C.** Profile `company-nexus` tồn tại trong settings, nhưng `help:active-profiles` không liệt kê nó trên CI.

**Đáp án:** Kiểm tra activeProfiles/`-P`, activation conditions, đúng settings file, Maven version và cấu hình CI. Profile chỉ được khai báo chưa đủ để Maven áp dụng repositories của nó.

**Tình huống D.** `mvn test` trên máy developer thành công; CI fresh runner không tìm được Maven Surefire Plugin.

**Đáp án:** Developer có thể có plugin cache. Cần so sánh pluginRepositories, mirror, Help Plugin output, plugin version và quyền Nexus; kiểm thử với local repo riêng.

**Tình huống E.** Maven `-U` vẫn 404 sau khi vendor vừa publish phiên bản mới qua Nexus proxy.

**Đáp án:** Kiểm tra artifact có thực ở upstream, Nexus negative cache/metadata cache và local Maven cache. `-U` không trực tiếp invalidate cache của Nexus.

**Tình huống F.** Maven đọc dependency từ `maven-public` thành công nhưng deploy release lên `maven-releases` bị 403.

**Đáp án:** Resolve và deploy có URL và privilege riêng. Kiểm tra distributionManagement, ID của server deploy, account publish và hosted policy. Không cấp quyền ghi cho group để sửa lỗi.

**Tình huống G.** CI chạy `mvn -o verify` thành công khi Nexus mất mạng.

**Đáp án:** Kết quả có thể hoàn toàn từ local cache; không chứng minh endpoint Nexus hay proxy upstream vẫn khả dụng.

## 14. Quy trình điều tra tuần tự

1. **Đọc lệnh chạy thật:** Maven/Wrapper/JDK version, working directory, `-s/-gs`, `-P`, `-o` và các option được nạp từ project/CI.
2. **Đọc cấu hình hiệu lực:** `help:effective-settings` để kiểm tra mirrors và server IDs; bảo vệ output.
3. **Xác minh profile:** `help:active-profiles` và điều kiện activation.
4. **Đọc POM hiệu lực:** `help:effective-pom` để xem repositories, pluginRepositories, deployment và phiên bản plugin/dependency.
5. **Xác định URL thật:** Phân biệt endpoint resolve (thường là Nexus group) với deploy (hosted), và với upstream của proxy.
6. **Tái hiện có kiểm soát:** Dùng Maven local repo cô lập để tải một artifact/plugin đã biết, quan sát request và log.
7. **Khoanh vùng lỗi:** Credential/permission, repository member/policy, local/negative cache, DNS/TLS/network, blob store hoặc upstream.
8. **Sửa đúng cấu hình và kiểm tra lại:** Lưu thay đổi trong nguồn cấu hình CI/hạ tầng được quản lý, thử cùng bản Maven/JDK và kiểm tra cả đọc dependency lẫn publish nếu nằm trong phạm vi.

Hạn chế xóa hàng loạt Maven cache hoặc Nexus proxy cache trước khi biết tầng lỗi. Một profile inactive hoặc mirror ID sai có thể tạo lỗi giống như repository đang hỏng.

## 15. Checklist trước khi bàn giao pipeline

- [ ] Maven/Wrapper và Java version được ghi nhận; working directory đúng.
- [ ] Đã xác minh file global/user/`-s`/`-gs` thực sự được Maven dùng.
- [ ] `help:effective-settings` xác nhận mirror và server IDs, output không lộ secrets.
- [ ] `help:active-profiles` liệt kê đúng profile cần dùng.
- [ ] `help:effective-pom` được đối chiếu repositories, pluginRepositories và distributionManagement.
- [ ] URL Maven resolve được điều hướng tới Nexus endpoint được duyệt, không gọi upstream ngoài ý muốn.
- [ ] Credentials read khớp mirror/repository ID; credentials deploy khớp distributionManagement ID.
- [ ] Đã thử request end-to-end bằng local Maven repository riêng khi cần.
- [ ] Đã phân biệt lỗi Maven local cache, Nexus negative cache và lỗi upstream.
- [ ] Các lỗi 401/403, 404, TLS, timeout, offline mode và plugin resolution có hướng chẩn đoán.
- [ ] Maven release/snapshot publish tới hosted phù hợp; group/proxy được dùng cho đọc.
- [ ] Settings, log và báo cáo chẩn đoán được bảo vệ khỏi lộ mật khẩu/token.

## 16. Ghi nhớ

Khi Maven chạy với Sonatype Nexus Repository, **endpoint thực tế** là kết quả của POM, global/user settings, CLI, active profiles, mirror selection và trạng thái local cache. Chỉ đọc `pom.xml` hoặc thấy profile tồn tại chưa đủ để kết luận Maven đang dùng đúng Nexus group.

Dùng ba goal `help:effective-settings`, `help:active-profiles` và `help:effective-pom` để quan sát cấu hình; sau đó xác minh bằng request tải thật với local repository riêng. Phân biệt mirror phục vụ **đọc dependency/plugin** với distributionManagement phục vụ **deploy lên hosted**, đồng thời bảo vệ credentials và log. Cách chẩn đoán có thứ tự này giúp pipeline Maven đáng tin cậy, dễ kiểm toán và dễ khắc phục sự cố.


