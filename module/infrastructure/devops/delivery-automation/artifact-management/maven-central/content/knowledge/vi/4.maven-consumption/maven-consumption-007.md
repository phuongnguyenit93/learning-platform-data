# Ảnh hưởng của settings.xml, mirror và proxy đến nguồn tải thực tế

## 1. Vì sao khai báo Maven Central nhưng Maven có thể tải từ một địa chỉ khác?

Một dự án Maven sử dụng thư viện `org.apache.commons:commons-lang3:3.17.0`. Lập trình viên nhìn vào `pom.xml` và nghĩ rằng Maven sẽ tải artifact trực tiếp từ Maven Central. Tuy nhiên, log của CI lại xuất hiện:

```text
Using mirror company-maven (https://packages.example.org/repository/maven-public/)
    for central (https://repo.maven.apache.org/maven2/).
Downloading from company-maven: https://packages.example.org/repository/maven-public/...
```

Đây là ví dụ log minh họa. Nó không nhất thiết là lỗi: Maven có thể đã thay repository `central` bằng một **mirror** do doanh nghiệp cấu hình trong `settings.xml`. Mirror này tiếp tục lấy artifact từ Maven Central, từ một repository khác, từ bộ đệm của nó hoặc từ những nguồn được quản trị viên cho phép. Nếu tệp đã có trong **local repository**, Maven thậm chí không cần yêu cầu tải artifact từ máy chủ nào trong lần build đang xét.

Để phân tích đúng, cần tách bốn câu hỏi:

1. **Repository logic được yêu cầu là gì?** Chẳng hạn `central`, `company-releases` hoặc `plugin-repository`.
2. **Maven chọn endpoint nào sau khi áp dụng mirror?** Đây là địa chỉ remote repository mà Maven dùng trong phiên build.
3. **Kết nối mạng đi qua đâu?** Có thể đi trực tiếp hoặc qua HTTP/HTTPS proxy của tổ chức.
4. **Byte của artifact thực sự đến từ đâu?** Có thể từ cache local, cache của repository manager, Maven Central hoặc upstream khác.

Bài học thuộc chương **Sử dụng với Maven** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Việc hiểu các lớp cấu hình này giúp sử dụng thư viện JVM, kiểm soát nguồn dependency và chuẩn bị pipeline CI/CD có thể truy vết: từ GAV, POM, namespace cho đến kiểm chứng các artifact được phân phối qua Maven Central.

Sau bài học, người học có thể giải thích thứ tự xử lý repository, đọc `settings.xml`, viết `mirrorOf` đúng mục đích, phân biệt mirror và network proxy, xác định URL tải thực tế trong log, đồng thời chẩn đoán những trường hợp CI tải khác máy cá nhân.

## 2. Mô hình tổng quan: từ dependency đến các lớp repository

```mermaid
flowchart TB
    A["pom.xml: dependency GAV"] --> B["Maven tổng hợp effective configuration"]
    B --> C["Repository logic: central, company-releases..."]
    C --> D{"Có artifact hợp lệ trong local repository?"}
    D -->|"Có và đủ điều kiện tái sử dụng"| L["~/.m2/repository"]
    D -->|"Cần truy cập remote"| M["Chọn mirror theo settings.xml"]
    M --> P{"Có network proxy phù hợp?"}
    P -->|"Không"| R["Remote endpoint đã chọn"]
    P -->|"Có"| X["HTTP/HTTPS proxy"]
    X --> R
    R --> C1["Repository manager/cache hoặc remote repository"]
    C1 -.-> U["Upstream: Central hoặc nguồn được cấu hình"]
    C1 --> L
    L --> Z["Classpath và tiến trình build"]
```

Đường dẫn này mô tả các quyết định thường gặp. Maven còn phải tính đến metadata, chính sách release/SNAPSHOT, plugin repositories, bản ghi trạng thái cache và quy tắc giải quyết dependency. Sơ đồ không có nghĩa mọi lệnh build đều thực hiện đầy đủ các nhánh.

| Khái niệm | Nhiệm vụ | Tác động tới nguồn tải |
| --- | --- | --- |
| **Repository khai báo** | Cho Maven biết nơi có thể tìm artifact theo GAV | Tạo danh sách repository logic trước khi chọn mirror |
| **Mirror** | Thay một hay nhiều repository logic bằng endpoint đã chỉ định | Thay đổi **URL remote** và thường thay đổi cả repository ID mà Maven dùng khi kết nối |
| **Network proxy** | Trung chuyển lưu lượng HTTP/HTTPS qua máy chủ mạng | Thay đổi **đường đi mạng**, thường không thay đổi repository logic hay URL mirror |
| **Local repository** | Lưu artifact và metadata trên máy chạy Maven | Có thể đáp ứng yêu cầu từ cache, không tải lại trong lần build |
| **Repository manager** | Proxy/cache, hosted hoặc tập hợp nhiều kho artifact | Có thể phục vụ bản sao đã cache hoặc tự lấy từ upstream |

**Điểm quan trọng:** `mirror` của Maven là cơ chế lựa chọn **artifact repository**, còn `proxy` trong `settings.xml` là cơ chế định tuyến kết nối mạng. Một repository manager có thể đóng vai trò **mirror URL** đối với Maven và đồng thời là **proxy/cache** đối với Maven Central. Hai chữ “proxy” trong các ngữ cảnh này không hoàn toàn cùng nghĩa.

## 3. Maven lấy cấu hình từ đâu?

### 3.1. Hai cấp settings.xml

Maven hỗ trợ hai cấp cấu hình settings chính:

| Cấp | Đường dẫn thường gặp | Mục đích |
| --- | --- | --- |
| **Global settings** | `<maven-installation>/conf/settings.xml` | Cấu hình mặc định theo bản cài Maven, ví dụ mirror chung hoặc chính sách chặn HTTP |
| **User settings** | `~/.m2/settings.xml` trên Linux/macOS; `%USERPROFILE%\\.m2\\settings.xml` trên Windows | Cấu hình riêng của người dùng, máy build hoặc runner CI |

Maven tổng hợp cấu hình hiệu lực từ hai cấp này; khi các mục tương ứng có xung đột, cấu hình user có thể ghi đè cấu hình global theo cơ chế merge của Maven. Một số phiên bản Maven còn có những thiết lập mặc định trong file global `settings.xml`, vì vậy không nên khẳng định rằng “tôi chưa tạo settings.xml nên hoàn toàn không có mirror”.

Có thể chọn file settings bằng tùy chọn dòng lệnh:

```bash
mvn -s /path/to/ci-settings.xml verify

# Nếu cần sử dụng global settings do người vận hành chuẩn bị:
mvn -gs /path/to/global-settings.xml -s /path/to/user-settings.xml verify
```

`-s` tương đương `--settings`; `-gs` tương đương `--global-settings`. Trong môi trường Windows cần dùng đường dẫn phù hợp với shell và máy đó. Nếu CI sử dụng `-s`, việc sửa `~/.m2/settings.xml` của developer có thể không ảnh hưởng tới pipeline.

### 3.2. POM, Super POM và settings profile

Ba vị trí thường ảnh hưởng tới nơi Maven tìm dependency:

- **`pom.xml` của dự án và parent POM:** khai báo `<repositories>` cho dependency, `<pluginRepositories>` cho build plugin; có thể được kế thừa.
- **Super POM:** cấu hình ngầm của Maven, thông thường có repository `central` trỏ tới Maven Central và cấu hình plugin repository tương ứng.
- **Profiles trong `settings.xml`:** profile được kích hoạt có thể bổ sung repository và plugin repository bên cạnh các cấu hình như properties. Profile chưa được kích hoạt không tự có hiệu lực.

Ví dụ profile khai báo repository riêng trong `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>corp-repos</id>
      <repositories>
        <repository>
          <id>company-releases</id>
          <url>https://packages.example.org/repository/releases/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>corp-repos</activeProfile>
  </activeProfiles>
</settings>
```

Địa chỉ `packages.example.org` là tên miền minh họa. Thêm repository như trên **khác với tạo mirror**: Maven vẫn có các repository logic khác phù hợp với cấu hình hiệu lực, và mirror (nếu có) sẽ được áp dụng sau khi chúng được xác định. Tùy phiên bản Maven và chính sách, thứ tự repository cũng ảnh hưởng tới nơi thử tải artifact. Không nên chỉ nhìn thứ tự XML của một file mà kết luận chắc chắn URL cuối cùng.

### 3.3. Phân biệt effective POM và effective settings

- **Effective POM** thể hiện POM sau khi kế thừa, áp dụng profile và giá trị mặc định; giúp xác định dependency, repositories và pluginRepositories được khai báo.
- **Effective settings** thể hiện settings đã tổng hợp; giúp nhìn mirrors, proxies, servers và các profile của settings.
- **Log thực thi** cho thấy Maven đang dùng mirror nào và đang cố tải artifact từ endpoint nào. Đây mới là bằng chứng sát nhất cho một yêu cầu tải trong **lần build cụ thể**.

Ví dụ:

```bash
mvn help:effective-settings
mvn help:effective-pom
mvn -X dependency:resolve
```

Những lệnh `help:*` và `dependency:resolve` bản thân cũng dùng plugin Maven; trong máy chưa có cache, Maven có thể cần tải chính các plugin đó trước khi hiển thị kết quả. Không nên coi lỗi tải plugin ở bước chẩn đoán là bằng chứng dependency của ứng dụng đã sai.

**Lưu ý bảo mật:** effective settings hoặc log debug có thể chứa tên máy nội bộ, URL riêng, tên tài khoản hay thông tin nhạy cảm dù một số trường mật khẩu được che. Cần loại bỏ dữ liệu nhạy cảm trước khi chia sẻ ra ngoài.

## 4. Mirror trong settings.xml làm gì?

Một mirror là quy tắc nói với Maven: **khi một repository logic khớp tiêu chí này, hãy kết nối tới URL của mirror**. Các phần tử quan trọng:

| Phần tử | Ý nghĩa |
| --- | --- |
| `<id>` | ID của mirror; thường là khóa để ghép credentials trong `<servers>` |
| `<name>` | Tên hiển thị tùy chọn |
| `<url>` | Endpoint Maven dùng sau khi thay repository |
| `<mirrorOf>` | Chọn một hoặc nhiều repository ID mà mirror thay thế |
| `<mirrorOfLayouts>` | Tùy chọn lọc loại layout, hiếm khi cần chỉnh trong bài toán thông dụng |

### 4.1. Ví dụ thay riêng Maven Central

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-central</id>
      <name>Company mirror of Maven Central</name>
      <url>https://packages.example.org/repository/maven-central/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Khi Maven định truy cập repository có **ID** `central`, nó thay bằng `company-central` và kết nối tới URL mới. Tuy nhiên, một repository khác có ID `company-releases` không khớp `central`; nó sẽ không được thay bởi mirror này.

**`mirrorOf` khớp theo repository ID, không khớp theo chuỗi URL**. Một repository tùy biến có ID `backup` nhưng URL trùng Maven Central có thể không khớp quy tắc `<mirrorOf>central</mirrorOf>`. Ngược lại, repository có ID `central` và URL tùy biến vẫn bị quy tắc theo ID tác động. Vì vậy, tên ID và URL phải được xem đồng thời khi phân tích cấu hình.

### 4.2. Các cách viết mirrorOf phổ biến

| `mirrorOf` | Ý nghĩa thực tế |
| --- | --- |
| `central` | Chỉ khớp repository ID `central` |
| `repo-a,repo-b` | Khớp một trong hai ID `repo-a` hoặc `repo-b` |
| `*` | Khớp tất cả repository theo quy tắc mirror của Maven |
| `external:*` | Khớp repository bên ngoài, loại trừ các repository cục bộ như `file:` hoặc localhost theo quy tắc Maven |
| `external:http:*` | Khớp repository HTTP bên ngoài; thường được dùng trong chính sách chặn HTTP không an toàn |
| `*,!company-releases` | Khớp mọi repository, trừ repository ID `company-releases` |
| `external:*,!trusted-internal` | Khớp repository bên ngoài, trừ ID `trusted-internal` |

Ví dụ gom nguồn tải qua repository manager của doanh nghiệp:

```xml
<mirrors>
  <mirror>
    <id>company-maven</id>
    <name>Managed Maven endpoint</name>
    <url>https://packages.example.org/repository/maven-public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
</mirrors>
```

Với cấu hình này, các repository bên ngoài có thể bị thay bằng endpoint chung. Repository manager phải được cấu hình để **thực sự biết tìm artifact ở đâu** và áp dụng chính sách release, SNAPSHOT, hosted hoặc upstream; chỉ viết `mirrorOf` không tự tạo ra khả năng gom nhiều repository.

### 4.3. Thứ tự chọn mirror và điểm dễ nhầm

Khi có nhiều mirror có thể khớp một repository, Maven ưu tiên tìm mirror có `mirrorOf` **khớp chính xác repository ID**; nếu không có, nó dùng quy tắc mirror phù hợp theo thứ tự khai báo. Vì vậy:

```xml
<mirrors>
  <mirror>
    <id>central-only</id>
    <url>https://packages.example.org/repository/central/</url>
    <mirrorOf>central</mirrorOf>
  </mirror>
  <mirror>
    <id>external-common</id>
    <url>https://packages.example.org/repository/public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
</mirrors>
```

Repository ID `central` sẽ được xử lý theo mirror khớp chính xác `central-only`, trong khi một repository HTTP(S) khác nằm ngoài máy có thể khớp `external-common`. Các quy tắc chồng lấn cần được kiểm tra bằng log thực tế.

**Maven không tự cân bằng tải hoặc thử lần lượt mọi mirror khớp cùng một repository.** Một repository logic thông thường được chọn một mirror phù hợp; muốn kết hợp nhiều upstream, nên dùng repository manager có cấu hình grouping/proxy phù hợp. Một mirror URL không hoạt động có thể khiến build lỗi ngay cả khi Maven Central vẫn hoạt động bình thường.

### 4.4. HTTP blocker cũng là một mirror

Trong các bản Maven 3.8.1 trở lên, cấu hình mặc định thường có mirror chặn những repository **HTTP bên ngoài** theo chính sách bảo mật, dùng `mirrorOf=external:http:*` và `blocked=true`. Vì vậy thông báo kiểu:

```text
Blocked mirror for repositories:
  [legacy-repo (http://repo.example.org/maven2/, default, releases+snapshots)]
```

không có nghĩa Maven Central bị gián đoạn. Nó cho thấy cấu hình bảo mật đang chặn repository dùng HTTP theo quy tắc hiệu lực. Hướng xử lý đúng thường là chuyển sang endpoint HTTPS được publisher hoặc tổ chức hỗ trợ, sửa repository ID/URL đúng và rà soát dependency; tránh tự tắt chính sách bảo mật chỉ để build chạy.

## 5. Network proxy khác gì mirror?

**Network proxy** trong `settings.xml` là thiết lập kết nối khi máy chạy Maven phải đi qua một máy chủ HTTP proxy để truy cập internet. Ví dụ một CI runner chỉ được phép ra ngoài qua `proxy.corp.example`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <proxies>
    <proxy>
      <id>corp-http-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.corp.example</host>
      <port>8080</port>
      <nonProxyHosts>localhost|127.0.0.1|*.corp.example</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Giải thích các trường:

- `<active>` cho biết proxy này có được dùng hay không.
- `<protocol>` mô tả kiểu proxy. Proxy HTTP thường có thể phục vụ lưu lượng HTTPS qua cơ chế tunneling, tùy khả năng máy chủ và client.
- `<host>` và `<port>` là địa chỉ và cổng **proxy**, không phải repository Maven.
- `<nonProxyHosts>` liệt kê các hostname bỏ qua proxy theo quy tắc khớp của Maven/Java; dấu `|` phân tách các pattern và có thể dùng dấu `*` cho nhóm host.
- Nếu proxy yêu cầu xác thực, còn có `<username>` và `<password>`; phải cấp qua cơ chế quản lý bí mật của tổ chức.

Nếu không cấu hình mirror, Maven có thể vẫn yêu cầu `https://repo.maven.apache.org/maven2/` nhưng **kết nối mạng** đi qua proxy của công ty. Nếu có mirror `https://packages.example.org/repository/maven-public/`, Maven chọn mirror trước; proxy phù hợp được dùng để kết nối đến mirror URL. Nếu hostname mirror nằm trong `nonProxyHosts` thì kết nối tới mirror có thể đi trực tiếp.

| Tình huống | URL Maven cố truy cập | Máy có thể đi qua |
| --- | --- | --- |
| Không mirror, không proxy | Maven Central (hoặc repository được khai báo) | Kết nối trực tiếp |
| Có mirror `central`, không proxy | URL mirror | Kết nối trực tiếp tới mirror |
| Không mirror, có proxy | URL Maven Central | Network proxy |
| Có mirror và proxy | URL mirror | Network proxy nếu hostname mirror không bị loại trừ |
| Đã có artifact hợp lệ trong local cache | Có thể không truy cập remote trong lần đó | Không nhất thiết có kết nối mạng |

**Proxy không tự sửa `groupId`, `artifactId` hay `version`**, và việc đi qua proxy không cho biết artifact cuối cùng được phục vụ từ Central hay cache nội bộ. Muốn biết upstream của repository manager, cần xem cấu hình/log hoặc thông tin vận hành của chính repository manager.

## 6. Credentials: cấu hình đúng ID nơi Maven thực sự kết nối

Một repository manager có thể yêu cầu tài khoản riêng. Trong Maven, phần `<servers>` của `settings.xml` lưu thông tin xác thực theo **server ID**.

Giả sử mirror có:

```xml
<mirror>
  <id>corp-public</id>
  <url>https://packages.example.org/repository/maven-public/</url>
  <mirrorOf>central</mirrorOf>
</mirror>
```

Thì mục credentials tương ứng thường phải dùng `<id>corp-public</id>`, vì Maven đang thực sự kết nối tới mirror này:

```xml
<servers>
  <server>
    <id>corp-public</id>
    <username>USER_FROM_SECRET_STORE</username>
    <password>PASSWORD_FROM_SECRET_STORE</password>
  </server>
</servers>
```

**Đây là placeholder hướng dẫn**, không phải mật khẩu có thể dùng. Trong CI, nên tạo `settings.xml` tạm bằng cơ chế secret của pipeline hoặc cơ chế cấu hình an toàn phù hợp; không commit mật khẩu/token thực vào repository, tránh in settings có credentials vào log. Nếu dùng tính năng mã hóa mật khẩu của Maven, phải hiểu phiên bản Maven và cách bảo vệ khóa giải mã; không xem mã hóa settings là sự thay thế cho secret manager.

Một lỗi thường gặp là khai credentials dưới ID `central` trong khi mirror thực tế có ID `corp-public`. Khi đó build có thể gặp `401 Unauthorized` vì Maven không chọn đúng server credentials cho endpoint đã kết nối. Tương tự, một `407 Proxy Authentication Required` thường liên quan tới **tài khoản của network proxy**, khác với `401` trả về bởi artifact repository.

### Sự khác biệt giữa settings và POM

| Loại thông tin | Nơi đặt thích hợp | Tại sao |
| --- | --- | --- |
| GAV, dependency, phiên bản plugin | `pom.xml` của dự án | Tham gia mô tả build và có thể lưu cùng source |
| Mirror, proxy mạng, token nội bộ | `settings.xml` của người dùng hoặc runner | Phụ thuộc môi trường và chứa thông tin vận hành/credential |
| URL repository công bố hợp lệ | POM, settings profile hoặc cấu hình quản trị thích hợp | Quyết định nguồn được phép tra cứu theo chính sách |
| Quy tắc CI được phép tải từ đâu | File cấu hình CI và repository manager của tổ chức | Bảo đảm chính sách chung giữa các máy build |

Không có nghĩa repository trong POM luôn sai. Điểm cần nhận biết là **POM có thể công khai**, còn `settings.xml` phục vụ cấu hình cho máy và tổ chức đang chạy Maven.

## 7. Local repository có thể che khuất sự khác biệt về mirror

Maven thường lưu artifact trong thư mục `~/.m2/repository`. Sau khi thư viện đã được tải về, nhiều lần build tiếp theo có thể lấy dữ liệu từ cache. Tùy metadata, chính sách cập nhật và cách Maven theo dõi nguồn, Maven vẫn có thể cần hỏi remote về phiên bản hoặc artifact chưa có.

Ví dụ:

- Máy lập trình viên đã từng tải `commons-lang3:3.17.0` khi kết nối trực tiếp tới Central.
- Hôm nay doanh nghiệp bổ sung mirror `company-maven`.
- Lệnh build có thể thành công mà không hiển thị lượt tải mới của JAR trong log; kết quả này **chưa chứng minh** mirror hoạt động hoặc repository manager có chứa artifact.
- CI runner trống cache lại bị lỗi `404` hoặc `401` từ mirror. Hai hành vi có thể cùng xuất phát từ khác biệt cache.

Một lệnh chẩn đoán có thể dùng repository local tách biệt để quan sát lần tải mới:

```bash
mvn -s /path/to/ci-settings.xml \
    -Dmaven.repo.local=/path/to/isolated-m2 \
    -X dependency:resolve
```

**Đường dẫn chỉ là ví dụ.** Dùng một thư mục test riêng có thể ghi dữ liệu và đủ quyền truy cập; lệnh này phải được chạy trong một dự án Maven hợp lệ. Maven vẫn có thể cần tải plugin `dependency` và các dependency bắc cầu trước khi hoàn tất. Khi đã xác định được vấn đề, nên bỏ cấu hình chẩn đoán nếu không cần dùng lâu dài.

Maven còn có chế độ offline:

```bash
mvn -o verify
```

Chế độ `-o` chỉ sử dụng thành phần đã có cục bộ; nếu thiếu dependency, plugin hoặc metadata cần thiết, build có thể thất bại. Một lệnh offline thành công **không chứng minh** kết nối tới Central, mirror hoặc proxy đang hoạt động.

Với SNAPSHOT, chính sách cập nhật metadata và cài đặt repository ảnh hưởng tần suất hỏi remote. Tùy tình huống có thể dùng `-U` để yêu cầu kiểm tra cập nhật phù hợp, nhưng không coi `-U` là cách bỏ qua mirror, sửa credentials hoặc tự xác minh nguồn gốc artifact.

### Một số tệp trong cache cần biết

| Dạng tệp | Mục đích thường gặp |
| --- | --- |
| `group/path/artifact/version/*.jar` | Tệp artifact đã tải |
| `*.pom` | POM của artifact và dependency |
| `_remote.repositories` | Thông tin Maven dùng để ghi nhận nguồn repository liên quan tới artifact trong local cache |
| `*.lastUpdated` | Metadata liên quan đến trạng thái và thời điểm các nỗ lực truy cập remote |
| `maven-metadata-*.xml` | Metadata phiên bản và snapshot theo repository |

Các tệp này hữu ích khi điều tra cache nhưng **không thay thế log của lần build** hoặc bằng chứng độc lập về nơi artifact được phát hành. Không nên xóa toàn bộ `~/.m2/repository` của người dùng như bước chẩn đoán mặc định, vì có thể ảnh hưởng tới những dự án khác.

## 8. Điều tra nguồn tải thực tế theo từng bước

Khi thấy máy cá nhân và CI tải dependency khác nhau, một quy trình có bằng chứng sẽ giúp tránh phỏng đoán.

### Bước 1. Ghi nhận chính xác GAV và môi trường

Ví dụ khảo sát dependency:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
  </dependency>
</dependencies>
```

Ghi phiên bản Maven/JDK, OS, lệnh đang chạy, profile được bật, file settings có hiệu lực và trạng thái cache local. Không cần sửa version dependency để “thử may” nếu vấn đề có dấu hiệu đến từ mạng và cấu hình repository.

### Bước 2. Xem effective settings và effective POM

```bash
mvn -version
mvn -s /path/to/ci-settings.xml help:effective-settings
mvn -s /path/to/ci-settings.xml help:effective-pom
```

Tìm các vùng `mirrors`, `proxies`, `servers`, `profiles`, `activeProfiles`, `repositories` và `pluginRepositories`. Đặc biệt phân biệt cấu hình trong `settings.xml` và repository khai báo trong POM/parent POM. Nếu cấu hình CI được tạo động bằng secret manager, dùng bản đã che thông tin nhạy cảm để kiểm tra.

### Bước 3. Bật log và tìm dấu hiệu mirror được chọn

```bash
mvn -s /path/to/ci-settings.xml \
    -X dependency:resolve
```

Trong log, tìm các dòng có ý nghĩa như:

```text
[DEBUG] Using mirror company-maven (...) for central (...).
Downloading from company-maven: https://packages.example.org/repository/maven-public/...
Downloaded from company-maven: https://packages.example.org/repository/maven-public/...
```

Đây là **ví dụ minh họa**, không phải output bảo đảm xuất hiện nguyên văn ở mọi phiên bản Maven. Nếu không có dòng `Downloading` cho artifact đang xét, kiểm tra khả năng nó đã được lấy từ local repository. Log có thể chứa tải plugin hoặc metadata của artifact khác; cần đối chiếu **đúng đường dẫn GAV** trước khi kết luận.

### Bước 4. Nếu URL là repository manager, tìm upstream

Một mirror URL kiểu `/repository/maven-public/` có thể trỏ vào repository manager của tổ chức. Từ log Maven chỉ biết Maven đã kết nối tới manager này. Muốn biết manager phục vụ bản cache hay tự tải từ Maven Central hoặc upstream khác, cần xem thiết lập grouping/proxy, log truy cập, trạng thái cache hoặc tài liệu vận hành được cung cấp bởi quản trị viên repository.

Ví dụ đường đi có thể là:

```mermaid
flowchart LR
    CI["CI runner"] -->|"mirrorOf=external:*"| RM["Repository manager: maven-public"]
    RM -->|"cache hit"| CACHE["Cache nội bộ"]
    RM -->|"cache miss nếu chính sách cho phép"| CENTRAL["Maven Central upstream"]
    RM -->|"nếu được cấu hình"| HOSTED["Hosted repository"]
```

Không suy ra Maven Central là upstream duy nhất chỉ từ tên `maven-public`: tổ chức có thể cho phép hoặc chặn nhiều nguồn, hoặc chứa artifact được upload nội bộ.

### Bước 5. Phân biệt lỗi lớp nào đang xảy ra

| Dấu hiệu | Giả thuyết ưu tiên | Cách kiểm tra |
| --- | --- | --- |
| `401 Unauthorized` từ mirror | Thiếu/sai repository credentials, sai server ID | So `mirror.id` với `servers.server.id` và quyền tài khoản |
| `407 Proxy Authentication Required` | Network proxy đòi xác thực | Kiểm tra `proxies`, secret và chính sách proxy |
| `404 Not Found` ở mirror | Mirror hoặc upstream không có artifact, sai URL/GAV, policy không cho phép | Xem endpoint, cấu hình repository manager, GAV và log phía server |
| `Connection timed out` | DNS, firewall, proxy, route hoặc remote không phản hồi | Kiểm tra host/cổng, `nonProxyHosts`, chính sách mạng và log kết nối |
| `PKIX path building failed` | Không xác thực được chuỗi chứng chỉ TLS | Kiểm tra truststore, CA của proxy/repository và chứng chỉ máy chủ |
| `Blocked mirror for repositories` | Một quy tắc mirror có `blocked=true` chặn nguồn, thường là HTTP ngoài | Đọc `mirrorOf`, URL HTTP/HTTPS và global settings |
| `Plugin ... could not be resolved` | Plugin repository hoặc mirror tương ứng không truy cập được | Xem `pluginRepositories`, log tải plugin và cấu hình mirror |
| Build máy A thành công, CI thất bại | Khác settings, mirror, credentials, proxy hoặc cache | So cấu hình hiệu lực, chạy thử với local repository tách biệt |

Thông báo lỗi thường chứa nhiều nguyên nhân tiềm năng. Đọc **repository ID, URL, mã HTTP và tên artifact** trong lỗi để chọn giả thuyết sát nhất; không coi một mã lỗi là bằng chứng duy nhất.

## 9. Ba kịch bản cấu hình thường gặp

### Kịch bản A: máy cá nhân dùng Maven Central trực tiếp

Điều kiện: dự án dùng Super POM mặc định, không có mirror có hiệu lực đối với `central`, không cần network proxy và thiếu artifact trong cache local.

```text
Maven (central) -> https://repo.maven.apache.org/maven2/
                   -> tải POM/JAR -> local repository
```

Sau khi artifact đã được cache, lần build tiếp theo không nhất thiết kết nối ra ngoài. Dù file `pom.xml` không ghi `<repositories>`, cấu hình mặc định của Maven vẫn có thể đưa Central vào danh sách repository.

### Kịch bản B: doanh nghiệp chỉ cho phép một repository manager

Một cấu hình user settings có thể trông như sau:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>corp-repository</id>
      <url>https://packages.example.org/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>corp-repository</id>
      <username>USER_FROM_SECRET_STORE</username>
      <password>PASSWORD_FROM_SECRET_STORE</password>
    </server>
  </servers>
</settings>
```

Luồng thường gặp:

```text
Maven central hoặc remote khác -> mirror corp-repository
                                  -> repository manager nội bộ
                                  -> cache/hosted/upstream do công ty cho phép
```

Điều kiện để kịch bản hoạt động: URL mirror là endpoint repository Maven hợp lệ; người dùng/CI có quyền; repository manager được phép lấy những artifact cần thiết; cấu hình giữ được release/SNAPSHOT và metadata. Không nên tự thêm repository ngoài vào POM để “vượt” mirror doanh nghiệp vì mirror wildcard vẫn có thể điều hướng tất cả truy cập từ Maven, và việc làm này có thể vi phạm chính sách nguồn dependency.

### Kịch bản C: runner CI ở mạng doanh nghiệp dùng cả mirror và proxy

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>corp-repository</id>
      <url>https://packages.example.org/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
  <proxies>
    <proxy>
      <id>corp-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.corp.example</host>
      <port>8080</port>
      <nonProxyHosts>localhost|*.example.org</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Do `packages.example.org` khớp `*.example.org` trong `nonProxyHosts`, Maven có thể nối **trực tiếp tới repository manager nội bộ** mà không đi qua network proxy. Nếu mirror đổi sang hostname không khớp `nonProxyHosts`, Maven có thể thử qua `proxy.corp.example`. Không nên khẳng định luồng mạng từ URL và cấu hình alone: còn có DNS, firewall, cấu hình JVM và chính sách proxy bên ngoài Maven.

Ở tầng repository manager, có thể tồn tại một proxy outbound khác từ manager ra Maven Central. Network proxy trên runner và outbound proxy của repository manager là hai thành phần vận hành khác nhau.

## 10. Ảnh hưởng đến chuỗi cung ứng và khả năng tái lập build

Việc dùng mirror/proxy không thay đổi tọa độ GAV của thư viện được khai báo, nhưng nó có thể thay đổi **nguồn phân phối thực tế**, metadata nhìn thấy, phiên bản được phân giải và khả năng truy vết trong từng lần build. Để xây dựng quy trình sử dụng và phát hành artifact JVM có nguồn gốc rõ ràng:

1. **Cố định phiên bản khi có thể.** Tránh phụ thuộc vào range, tag động hoặc SNAPSHOT cho bản build cần tái lập. Khóa plugin version và cấu hình parent/BOM phù hợp.
2. **Quản lý nguồn được phép.** Dùng repository manager hoặc chính sách Maven có chủ đích; kiểm tra `mirrorOf` và các trường hợp ngoại lệ, tránh truy cập ngầm tới kho không được phê duyệt.
3. **Bảo vệ kết nối.** Ưu tiên HTTPS và truststore được quản lý; không chấp nhận tắt kiểm chứng TLS hoặc HTTP blocker như cách khắc phục mặc định.
4. **Xác thực artifact.** Khi yêu cầu độ tin cậy cao, kiểm tra checksum mạnh, chữ ký đã xác thực khóa, SBOM, provenance hoặc metadata kiểm chứng dependency phù hợp. HTTPS tới mirror không tự chứng minh ai là tác giả mã.
5. **Ghi lại môi trường build.** Lưu phiên bản Maven/JDK, settings không chứa bí mật, repository/mirror IDs, URL tải, kết quả dependency tree và phiên bản plugin. Nếu dùng repository manager, có thể cần log upstream từ phía manager.
6. **Tách quyền đọc và quyền phát hành.** Credentials tải dependency không nên được quyền publish; token dùng phát hành lên Central Portal cần phạm vi quyền riêng và quản lý qua CI secrets.

### Tại sao cần phân biệt URL remote và nguồn gốc artifact?

Giả sử CI ghi nhận:

```text
Downloaded from corp-repository:
https://packages.example.org/repository/maven-public/org/example/core/1.0.0/core-1.0.0.jar
```

Điều chứng minh trực tiếp: **Maven đã nhận dữ liệu từ endpoint `corp-repository` trong lần tải đó**. Điều chưa được chứng minh chỉ từ dòng này: artifact đã được lấy từ Maven Central, do đúng chủ thể mong muốn phát hành, có hash/chữ ký khớp một nguồn đáng tin, hay đã được build từ commit được khai báo. Để trả lời các câu hỏi nguồn gốc đó, phải có thêm bằng chứng từ repository manager, publisher, chữ ký và quá trình build.

Maven Central là một **hệ thống phân phối artifact**, không phải cơ chế bảo đảm tự động mọi dependency đã an toàn. Mirror và proxy giúp vận hành/quản trị phân phối, nhưng trách nhiệm kiểm soát chuỗi cung ứng vẫn thuộc cả nhà phát hành, quản trị kho và nhóm sử dụng.

## 11. Bài tập thực hành có đáp án gợi ý

### Bài 1. Dự đoán endpoint Maven sẽ dùng

Cho cấu hình:

```xml
<mirrors>
  <mirror>
    <id>company-all</id>
    <url>https://packages.example.org/repository/public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
  <mirror>
    <id>central-dedicated</id>
    <url>https://packages.example.org/repository/central/</url>
    <mirrorOf>central</mirrorOf>
  </mirror>
</mirrors>
```

Hỏi: khi Maven xử lý repository `central`, endpoint nào được chọn? Khi xử lý một repository HTTPS bên ngoài có ID `vendor-releases`, endpoint nào được chọn?

**Gợi ý:** mirror có `mirrorOf=central` là quy tắc khớp ID chính xác cho `central`, nên dùng `central-dedicated`. `vendor-releases` không khớp chính xác `central` nhưng khớp `external:*`, nên thường dùng `company-all`.

### Bài 2. Chẩn đoán lỗi 401 sau khi thêm mirror

`settings.xml` có `<mirror><id>corp-maven</id>...<mirrorOf>central</mirrorOf></mirror>` và `<servers><server><id>central</id>...`. Maven báo `401` từ endpoint mirror.

**Gợi ý:** kiểm tra quyền tài khoản và đặt `server.id` khớp `corp-maven`, vì chính mirror đó là endpoint Maven truy cập. Không đưa mật khẩu thực vào POM hoặc gửi log chưa được lọc.

### Bài 3. Khác biệt giữa proxy và mirror

Máy A chạy Maven khi đi qua HTTP proxy công ty nhưng không có mirror. Máy B có mirror `corp-maven` nhưng mạng cho phép truy cập trực tiếp. Hãy so sánh nơi Maven **gửi HTTP request về mặt URL** và **đường đi mạng**.

**Gợi ý:** máy A vẫn nhắm tới URL repository gốc, kết nối có thể qua proxy; máy B nhắm tới URL mirror, kết nối có thể trực tiếp. Cả hai trường hợp vẫn cần kiểm tra cache local và upstream nếu muốn biết byte thực sự được phân phối từ đâu.

### Bài 4. Máy dev thành công, CI không tải được

Máy dev đã build dự án trong nhiều tháng, CI runner mới báo `404` ở mirror. Hãy đề xuất ba kiểm tra trước khi sửa dependency.

**Gợi ý:** (1) So effective settings và mirror IDs trên hai máy, (2) đối chiếu đúng URL/GAV và policy của repository manager, (3) dùng local repository tách biệt hoặc quan sát log debug để kiểm tra liệu máy dev đang dùng cache. Nếu là plugin không tải được, xem thêm `pluginRepositories`.

### Bài 5. Ảnh hưởng của mirror wildcard

Một dự án thêm repository `https://vendor.example.com/maven` với ID `vendor`, nhưng CI đã cấu hình `<mirrorOf>*</mirrorOf>` tới repository manager. Người viết POM kỳ vọng Maven tải trực tiếp từ vendor. Kỳ vọng này có chắc đúng không?

**Gợi ý:** không. Mirror wildcard khớp repository `vendor`, nên Maven có thể chỉ truy cập repository manager. Phải xem manager có proxy/hosted nguồn vendor hay không, hoặc sửa chính sách repository một cách có chủ đích.

### Checklist điều tra nhanh

```text
[ ] GAV và loại artifact (dependency hay plugin) đã được xác định.
[ ] Đã kiểm tra phiên bản Maven, lệnh -s/-gs và vị trí settings.xml.
[ ] Đã đọc effective settings và effective POM.
[ ] Đã kiểm tra mirrorOf, mirror.id và URL mirror được chọn.
[ ] Đã kiểm tra active proxy, host/cổng và nonProxyHosts.
[ ] Nếu có auth, server.id khớp ID endpoint cần xác thực.
[ ] Đã xem log của đúng artifact; phân biệt local cache với tải remote.
[ ] Nếu endpoint là repository manager, đã đối chiếu cache và upstream.
[ ] Đã ghi nhận nguồn/bằng chứng để phục vụ review và CI/CD.
```

## 12. Tài liệu tham khảo chính thức

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): cấu trúc `settings.xml` và các thành phần `mirrors`, `proxies`, `servers`, `profiles`.
- [Apache Maven — Guide to Mirror Settings](https://maven.apache.org/guides/mini/guide-mirror-settings.html): quy tắc `mirrorOf`, chọn mirror và các mẫu `external:*`.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local repositories, repository policy và cơ chế phân giải artifact.
- [Apache Maven — Guide to Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html): các tệp cấu hình Maven và vị trí user/global settings.
- [Apache Maven — Maven 3.8.1 Release Notes](https://maven.apache.org/docs/3.8.1/release-notes.html): chính sách chặn HTTP repository bên ngoài trong các bản Maven tương ứng.
- [Sonatype Central](https://central.sonatype.org/): quy trình và yêu cầu sử dụng, công bố thư viện JVM qua Maven Central.

Khi phân tích một dependency Maven, cần ghi nhận riêng **repository logic → mirror được chọn → proxy mạng → cache hoặc upstream**. `settings.xml` quyết định nhiều phần của đường đi này mà người đọc `pom.xml` không nhìn thấy. Chỉ kết luận nguồn tải thực tế khi đã đối chiếu cấu hình hiệu lực, đúng yêu cầu tải trong log và bằng chứng từ repository manager nếu nó đứng giữa Maven với Maven Central.
