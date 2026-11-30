# Kiểm tra phụ thuộc trực tiếp và phụ thuộc bắc cầu từ máy sạch

> **Chương:** Maven client  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phụ thuộc trực tiếp** (direct dependency) và **phụ thuộc bắc cầu** (transitive dependency) trong đồ thị Maven.
2. Giải thích vì sao dự án build được trên laptop nhưng có thể thất bại khi chạy bằng **máy sạch**.
3. Cấu hình Maven client tải dependency, parent POM và plugin qua **Nexus Maven group**.
4. Chạy `dependency:tree`, `dependency:resolve`, `clean verify` với **local Maven repository tách biệt, ban đầu rỗng**, rồi xác minh kết quả.
5. Phân tích version conflict, scope, exclusions, dependency management, snapshot, mirror, lỗi 401/403/404 và cache; thiết kế một kiểm thử có thể lặp lại trong CI.

## 1. Phụ thuộc trực tiếp và bắc cầu là gì?

Trong Maven, dự án khai báo những thư viện cần dùng trong phần `<dependencies>` của `pom.xml`. Đây là các **phụ thuộc trực tiếp**. Mỗi thư viện thường có POM riêng; các thư viện được khai báo trong POM của dependency lại có thể dẫn đến **phụ thuộc bắc cầu**. Maven dựng đồ thị phụ thuộc và áp dụng quy tắc scope, optional, exclusion, dependency management và chọn phiên bản.

Ví dụ giả định:

- `com.example:order-service:1.0.0` khai báo trực tiếp `com.example:checkout-client:2.1.0`.
- `checkout-client` khai báo tiếp `com.example:shared-model:1.3.0`.
- `order-service` cũng khai báo trực tiếp `org.slf4j:slf4j-api:2.0.12`.

~~~mermaid
flowchart TD
    A["order-service:1.0.0"] -->|"Trực tiếp"| B["checkout-client:2.1.0"]
    A -->|"Trực tiếp"| D["slf4j-api:2.0.12"]
    B -->|"Bắc cầu"| C["shared-model:1.3.0"]
~~~

Trong `order-service/pom.xml`, đoạn khai báo có thể là:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>checkout-client</artifactId>
    <version>2.1.0</version>
  </dependency>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.12</version>
  </dependency>
</dependencies>
~~~

Các tọa độ `com.example` chỉ là dữ liệu minh họa; muốn thực hành thật, hãy publish POM/JAR tương ứng lên repository được phép sử dụng.

| Nhóm | Nguồn khai báo | Vai trò trong graph |
| --- | --- | --- |
| **Trực tiếp** | POM hiệu lực của ứng dụng, bao gồm dependency kế thừa/cấu hình profile có hiệu lực | Dự án yêu cầu thư viện |
| **Bắc cầu** | POM của dependency trên đường đi mà Maven xét tới | Thư viện đến gián tiếp |
| **Parent POM, BOM** | `<parent>`, `<dependencyManagement>`, BOM import | Maven cần tải POM để xác định cấu hình/phiên bản; BOM không tự thêm mọi dependency vào classpath |
| **Build plugin** | `<build><plugins>` và lifecycle | Maven phải resolve plugin cùng dependency của plugin, nhưng chúng không phải dependency ứng dụng thông thường |

Một thư viện có thể xuất hiện trong graph ở nhiều nhánh. Maven chọn phiên bản có hiệu lực theo quy tắc của nó; vì vậy **không phải mọi phiên bản được đề cập trong POM nguồn đều có mặt trong classpath cuối**.

### Đọc cây phụ thuộc

Một kết quả `dependency:tree` minh họa:

~~~text
[INFO] com.example:order-service:jar:1.0.0
[INFO] +- com.example:checkout-client:jar:2.1.0:compile
[INFO] |  \- com.example:shared-model:jar:1.3.0:compile
[INFO] \- org.slf4j:slf4j-api:jar:2.0.12:compile
~~~

- Hai dòng ngay bên dưới root (`checkout-client`, `slf4j-api`) là dependency trực tiếp.
- `shared-model` ở nhánh con của `checkout-client` là dependency bắc cầu với `order-service`.
- `compile` là scope hiệu lực trong đồ thị; Maven có thể tính scope khác với khai báo gốc của nhánh.

**Cây dependency giúp nhìn đồ thị Maven đã tính**, nhưng để biết từng JAR/POM thật sự có thể tải từ Nexus, phải kết hợp kiểm tra từ một local repository rỗng và quan sát nguồn tải.

## 2. Vì sao cần thử trên máy sạch?

Maven mặc định cache artifact, plugin, POM và metadata trong `~/.m2/repository`. Cache giúp build nhanh nhưng có thể **che giấu việc artifact chưa xuất hiện trên Nexus**.

Ví dụ, người phát triển chạy `mvn install` cho `checkout-client` trên máy mình. Artifact được đưa vào local Maven repository và `order-service` có thể compile dù `checkout-client` hoặc dependency bắc cầu `shared-model` chưa được publish đúng lên Nexus. Trên một CI runner mới, lệnh tương tự lại báo `Could not find artifact`.

Còn những nguồn khác có thể khiến kết quả giữa hai máy không giống nhau:

- Máy cũ có `settings.xml`, mirror, profile hoặc credentials khác.
- Máy cũ đang dùng bản `-SNAPSHOT` đã cache, trong khi metadata trên Nexus đã thay đổi.
- Một parent POM, BOM hay plugin chỉ có trong cache hoặc được tải trực tiếp từ Internet.
- Maven/JDK khác phiên bản, profile khác hoạt động hoặc nguồn dependency có version range.
- Build dùng `systemPath`, file cục bộ, công cụ bên ngoài hoặc artifact do reactor vừa build, chưa từng publish.

| Mức kiểm tra | Điều kiện | Giá trị |
| --- | --- | --- |
| **Local repository cô lập** | `-Dmaven.repo.local` trỏ tới thư mục mới, rỗng | Phát hiện vấn đề bị local cache che khuất |
| **Runner/container mới** | Image chuẩn hóa JDK/Maven; không gắn cache cũ | Phát hiện khác biệt môi trường và cấu hình |
| **Chỉ cho phép kết nối Maven qua Nexus** | Mirror và network policy theo thiết kế | Xác nhận Nexus cung cấp được các package/plugin mà build cần |

Để có phép thử sạch, **không cần xóa `~/.m2` trên máy thật**. Một thư mục Maven local mới cho mỗi lần kiểm tra vừa an toàn vừa dễ tái hiện.

## 3. Nexus phục vụ dependency như thế nào?

Với module Sonatype Nexus Repository, mô hình Maven thường gồm:

| Repository ví dụ | Format/type | Mục đích |
| --- | --- | --- |
| `maven-releases` | `maven2 + hosted` | CI publish JAR/POM bản release nội bộ |
| `maven-snapshots` | `maven2 + hosted` | Publish bản phát triển có hậu tố `-SNAPSHOT` |
| `maven-central-proxy` | `maven2 + proxy` | Tải/cache dependency từ Maven Central |
| `maven-public` | `maven2 + group` | Một URL để Maven đọc từ các hosted/proxy thành viên |

~~~mermaid
flowchart LR
    CI["CI publish"] -->|"deploy"| H["Maven hosted"]
    DEV["Máy sạch / CI consumer"] -->|"resolve"| G["Maven group"]
    G --> H
    G --> P["Maven proxy"]
    P --> UP["Maven Central upstream"]
~~~

**Publish** vào hosted, còn **resolve** thường qua group. Group không tạo một bản sao riêng vĩnh viễn của mọi gói từ các member.

Trước khi thử, kiểm tra rằng group có các hosted và proxy cần thiết; artifact nội bộ **và POM của nó** đã được publish; các thư viện bắc cầu cũng tồn tại ở một nguồn thích hợp; snapshot được cho phép khi cần. Tên repository ở bảng chỉ là quy ước ví dụ.

Đôi khi một artifact tồn tại trong `maven-releases` nhưng Maven vẫn không tải được qua `maven-public` vì group chưa chứa hosted ấy hoặc tài khoản không có quyền đọc. Lỗi này chỉ xuất hiện rõ khi loại bỏ local cache.

## 4. Cấu hình `settings.xml` để Maven tải qua Nexus

Maven có thể lấy repository definitions từ POM, parent, profile, `settings.xml` và Super POM. Để một phép thử thực sự đánh giá **khả năng cấp dependency của Nexus**, dùng mirror thích hợp trong `settings.xml` của runner.

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>CI_READ_USER_FROM_SECRET</username>
      <password>CI_READ_TOKEN_FROM_SECRET</password>
    </server>
  </servers>
</settings>
~~~

- `mirrorOf=*` hướng các Maven repository phù hợp qua mirror Nexus; trong bài thử, mục tiêu là tránh phụ thuộc trực tiếp vào registry ngoài.
- `id=nexus-public` là ID mirror; đoạn `<server>` dùng **cùng ID** để Maven chọn credentials.
- URL trên là địa chỉ minh họa; phải thay bằng Maven group thật, đúng TLS và quyền đọc.
- Các chuỗi `CI_READ_...` là **placeholder**. Không commit secret thật vào Git; CI nên tạo settings từ secret manager hoặc cơ chế credential được duyệt.
- Nếu group cho phép tải ẩn danh, có thể bỏ đoạn `servers`.

Với tổ chức có nhiều repository/mirror ngoại lệ, cần kiểm tra `mirrorOf` thực tế. Để xác nhận nguồn tải, xem log Maven có `Downloading from nexus-public: ...` hay không, đồng thời có thể dùng chính sách mạng để chặn tải trực tiếp từ ngoài Nexus.

### Các nơi cấu hình thường nhầm lẫn

| Cấu hình | Tác dụng |
| --- | --- |
| `pom.xml <dependencies>` | Khai báo dependency trực tiếp của module |
| `pom.xml <dependencyManagement>` | Quy định version/scope/exclusion theo cơ chế Maven; BOM không tự đưa mọi dependency vào classpath |
| `pom.xml <repositories>` | Nguồn tải dependency, có thể được mirror override |
| `pom.xml <pluginRepositories>` | Nguồn tải plugin |
| `pom.xml <distributionManagement>` | Đích **publish/deploy** artifact lên hosted |
| `settings.xml <mirrors>` | Chuyển yêu cầu tải qua endpoint Maven phù hợp |
| `settings.xml <servers>` | Credentials theo ID repository hoặc mirror |

**Plugin cũng quan trọng:** `mvn dependency:tree` cần Maven Dependency Plugin; `mvn clean verify` có thể cần compiler, surefire, jar và các plugin khác. Nếu plugin không tải được từ Nexus group, một máy sạch sẽ thất bại trước khi kịp in ra cây phụ thuộc dự án. Đây là lỗi phân phối artifact cần được điều tra, không phải dấu hiệu chắc chắn rằng dependency ứng dụng bị thiếu.

## 5. Thực hành trên Linux/macOS: cô lập local repository và kiểm tra toàn diện

Các lệnh sau chạy ở thư mục dự án có `pom.xml`. Tên file, đường dẫn settings và URL chỉ là ví dụ; yêu cầu máy có JDK/Maven phù hợp, quyền đọc group Nexus và mạng kết nối được endpoint.

### 5.1. Chuẩn bị

~~~bash
mvn -version

SETTINGS_FILE=/secure/path/nexus-read-settings.xml
CHECK_ROOT="$(mktemp -d)"
LOCAL_REPO="$CHECK_ROOT/m2"
mkdir -p "$LOCAL_REPO"

printf 'Local Maven repository: %s\n' "$LOCAL_REPO"
~~~

Dùng **cùng** `LOCAL_REPO` mới trong toàn bộ lượt kiểm tra để phân biệt lỗi tải lần đầu với lỗi build sau khi download; khi muốn lặp một phép kiểm tra **hoàn toàn mới**, hãy tạo một `CHECK_ROOT` khác. Không xóa cache Maven cá nhân để thử nghiệm.

### 5.2. In dependency tree

~~~bash
mvn -B -ntp -U \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree \
  -DoutputType=text \
  -DoutputFile="$CHECK_ROOT/dependency-tree.txt"
~~~

Ý nghĩa:

- `-B`: batch mode, `-ntp`: giảm output tiến trình tải cho CI.
- `-U`: yêu cầu Maven cập nhật kiểm tra snapshot/một số trạng thái cache khi phù hợp. Với repository rỗng, đa số artifact cần tải mới.
- `-s`: Maven settings dùng mirror Nexus.
- `-Dmaven.repo.local`: cache cô lập, ban đầu rỗng.
- `maven-dependency-plugin:3.7.1:tree`: gọi phiên bản plugin được cố định để phép thử ổn định; tổ chức có thể chọn phiên bản chuẩn khác.
- `-DoutputFile`: xuất cây ra tệp để đối chiếu và lưu làm chứng cứ CI.

Kiểm tra cây của **từng module cần đánh giá**, đặc biệt ở dự án multi-module. Parent/BOM, profile và scopes có thể khiến một artifact có mặt ở module này nhưng vắng mặt ở module khác.

Để xem cụ thể những đường kéo `shared-model` vào graph:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree \
  -Dincludes=com.example:shared-model
~~~

Output lọc giúp truy vết nguồn bắc cầu. Nó không thay thế output toàn bộ graph đã lưu trước đó.

### 5.3. Resolve thực tế các dependency

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
~~~

Goal `resolve` kiểm tra khả năng phân giải artifact dependency của dự án theo hành vi/scope plugin. Nếu POM của một dependency khai báo một JAR bắc cầu chưa tồn tại trên các repository được phép, Maven có thể lỗi `Could not resolve dependencies`.

Ví dụ lọc chỉ dependency phục vụ runtime theo tính năng của plugin:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve \
  -DincludeScope=runtime
~~~

Chỉ lọc runtime không chứng minh các dependency `test`, `provided` hoặc build plugin đều đã được kiểm tra. Muốn xác minh toàn bộ chu trình build cần chạy bước tiếp theo.

### 5.4. Build, test và xác minh vòng đời

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  clean verify
~~~

`clean verify` buộc Maven dùng plugin và dependency phục vụ lifecycle đã cấu hình. Thành công của `dependency:tree` nhưng thất bại ở `verify` có thể chỉ ra thiếu plugin, dependency test, annotation processor, lỗi compiler/JDK hoặc lỗi test thực tế.

Chỉ xem `BUILD SUCCESS` là bằng chứng những goal **được dự án cấu hình** đã chạy thành công; nếu test bị skip hoặc integration test không nối vào lifecycle, kết luận phải ghi rõ.

### 5.5. Đọc log và nội dung local repository

Khi Nexus mirror hoạt động, Maven có thể in:

~~~text
Downloading from nexus-public: https://nexus.example.com/repository/maven-public/...
Downloaded from nexus-public: https://nexus.example.com/repository/maven-public/...
~~~

Kết hợp log, local repo mới và graph để xác nhận cả artifact **trực tiếp lẫn bắc cầu** đã được tải từ đúng nguồn. Ví dụ local repo sau khi thành công:

~~~text
<LOCAL_REPO>/
  com/example/checkout-client/2.1.0/
    checkout-client-2.1.0.pom
    checkout-client-2.1.0.jar
  com/example/shared-model/1.3.0/
    shared-model-1.3.0.pom
    shared-model-1.3.0.jar
~~~

Đường dẫn này giả định packaging JAR thông thường và các artifact ví dụ đã tồn tại; một dependency kiểu POM, BOM hoặc plugin có thể khác. Maven có thể tạo thêm file metadata như `_remote.repositories` hoặc `.lastUpdated`. Đọc khi điều tra nhưng **không sửa thủ công** chúng để điều khiển resolver.

Khi báo cáo, cần ghi cả **Maven/JDK version**, `settings.xml` đang dùng (đã xóa bí mật), repository URL, timestamp, GAV thiếu, error message và artifact checksum khi quy trình yêu cầu.

### 5.6. Cách tạo local repository mới trên Windows PowerShell

Trên Windows, cũng có thể tạo đường dẫn kiểm tra mới mà không xóa cache người dùng:

~~~powershell
mvn -version
$settingsFile = "C:\secure\nexus-read-settings.xml"
$checkRoot = Join-Path $env:TEMP ("nexus-maven-check-" + [guid]::NewGuid().ToString("N"))
$localRepo = Join-Path $checkRoot "m2"
New-Item -ItemType Directory -Path $localRepo -Force | Out-Null

mvn -B -ntp -U -s "$settingsFile" "-Dmaven.repo.local=$localRepo" org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -DoutputType=text "-DoutputFile=$checkRoot\dependency-tree.txt"
mvn -B -ntp -s "$settingsFile" "-Dmaven.repo.local=$localRepo" org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
mvn -B -ntp -s "$settingsFile" "-Dmaven.repo.local=$localRepo" clean verify
~~~

Trong PowerShell, dấu ngoặc kép bao quanh đối số `-Dmaven.repo.local=...` giúp tránh lỗi đường dẫn chứa dấu cách. Lưu output và chỉ dọn đúng **thư mục thử nghiệm** sau khi hoàn tất xác minh.

## 6. Phân tích graph: scope, chọn version, optional và exclusions

### 6.1. Scope có ảnh hưởng đến tính bắc cầu

| Scope | Vai trò | Điều cần nhớ khi đọc graph |
| --- | --- | --- |
| `compile` | Dependency thường dùng khi compile/runtime | Thường xuất hiện trong graph compile/runtime |
| `runtime` | Cần lúc chạy nhưng không nhất thiết khi compile | Thường được tải cho runtime |
| `test` | Chỉ dùng trong phạm vi test module | Không tự truyền làm runtime dependency cho consumer |
| `provided` | Cần lúc compile; dự kiến môi trường chạy cung cấp | Không mặc định được đóng gói như runtime dependency |
| `system` | Chỉ đến một JAR ở đường dẫn cục bộ | Kém tái tạo; nên tránh trong pipeline |
| `import` | Dùng cho BOM POM trong `dependencyManagement` | Không phải classpath dependency thông thường |

Maven **tính scope bắc cầu theo quan hệ giữa các dependency**, chứ không chỉ sao chép mọi scope từ POM nguồn. Dựa vào graph của đúng module đang build để xác định hiệu lực thực tế.

### 6.2. Version mediation và dependencyManagement

Giả sử:

~~~text
order-service
  +- library-a:1.0 -> shared-core:1.0
  \- library-b:1.0 -> shared-core:2.0
~~~

Maven thông thường dùng **nearest definition wins**: version ở đường gần root hơn được ưu tiên; khi hai đường cùng độ sâu, thứ tự dependency có thể quyết định. `dependencyManagement` ở POM hiệu lực cũng có thể ép version được lựa chọn theo quy tắc của Maven.

Vì vậy, mặc dù hai nhánh nhắc đến `shared-core` phiên bản khác nhau, classpath thường chỉ có **một phiên bản được Maven chọn**. Muốn tìm chính xác, kiểm tra dependency tree, effective POM và các BOM import.

Ví dụ khai báo version trong `dependencyManagement`:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>shared-core</artifactId>
      <version>2.0.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Đoạn này **không tự thêm** `shared-core` vào classpath khi graph không có dependency yêu cầu. Nó chỉ cung cấp quy tắc quản lý được Maven áp dụng khi thích hợp.

### 6.3. Optional và exclusion

Một dependency `optional=true` trong POM thư viện thường **không tự truyền** cho dự án consumer. Nếu consumer cần tính năng gắn với dependency đó, hãy khai báo trực tiếp.

Exclusion chỉ loại một đường bắc cầu cụ thể:

~~~xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>checkout-client</artifactId>
  <version>2.1.0</version>
  <exclusions>
    <exclusion>
      <groupId>com.example</groupId>
      <artifactId>shared-model</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Nếu còn một nhánh khác kéo `shared-model`, artifact vẫn có thể tồn tại trong graph. Sau khi loại dependency, chạy lại `dependency:tree` và `verify` để phát hiện lỗi biên dịch hoặc runtime.

### 6.4. Tránh lệ thuộc vô tình vào thư viện bắc cầu

Nếu mã `order-service` **trực tiếp import class của `shared-model`** nhưng POM chỉ khai báo `checkout-client`, build có thể chạy hôm nay nhờ dependency bắc cầu. Ngày mai `checkout-client` thay đổi POM và bỏ `shared-model` thì consumer có thể gãy build.

Khi mã ứng dụng thực sự sử dụng API của `shared-model`, hãy **khai báo nó làm dependency trực tiếp**. Có thể dùng:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:analyze
~~~

Goal `analyze` có thể báo `used but undeclared` hoặc `declared but unused`. Tuy nhiên, phân tích bytecode có giới hạn với reflection, annotation processor và code generation. Không tự động xóa mọi dependency bị đánh dấu unused khi chưa hiểu code.

## 7. Online clean test khác offline test như thế nào?

Sau khi đã chạy online với local repository cô lập, có thể kiểm tra thêm:

~~~bash
mvn -B -ntp -o \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  verify
~~~

`-o` yêu cầu Maven chạy **offline**, chỉ sử dụng artifact/plugin đã có local.

| Thử nghiệm | Chứng minh | Chưa chứng minh |
| --- | --- | --- |
| **Online, local repo rỗng** | Các artifact mà build yêu cầu có thể được lấy qua Nexus tại thời điểm thử | Mọi version tương lai đều còn tồn tại |
| **Offline sau khi online thành công** | Các artifact/plugin được cache đủ cho lượt build đang xét | Nexus vẫn sẵn sàng cho yêu cầu mới |
| **Offline với local repo rỗng** | Thường lỗi do chưa có dependency/plugin | Không thể lấy đó làm bằng chứng Nexus hỏng |

**Không bắt đầu bài kiểm thử Nexus bằng `mvn -o` trên thư mục rỗng.** Mục tiêu là kiểm chứng đường tải online của dependency trực tiếp và bắc cầu từ Nexus group.

## 8. Lỗi thường gặp khi chạy từ máy sạch

| Biểu hiện | Khả năng nguyên nhân | Hướng điều tra |
| --- | --- | --- |
| Máy cũ build được, runner sạch báo `Could not find artifact` | Artifact có trong cache cũ nhưng chưa publish | Kiểm tra GAV trên hosted/group, quá trình CI deploy và local cache |
| Thiếu riêng dependency bắc cầu `shared-model` | POM của dependency tham chiếu artifact chưa publish hoặc group thiếu nguồn | Xem cây graph, POM upstream và member của group |
| `Non-resolvable parent POM` | Parent chưa có trên Nexus, version sai hoặc relativePath không phù hợp | Kiểm tra parent GAV, parent POM và repository group |
| BOM import thất bại | BOM POM không tải được | Kiểm tra tọa độ BOM và endpoint resolve |
| `PluginResolutionException` | Group/proxy không tải được Maven plugin hay plugin dependency | Xem pluginRepositories, proxy upstream và mirror |
| `401 Unauthorized` | Sai credentials, mirror ID không trùng server ID | Kiểm tra secret, settings và auth |
| `403 Forbidden` | Thiếu quyền read trên repository | Kiểm tra role/privilege Nexus |
| `404 Not Found` | GAV/version sai, repo/member thiếu, metadata hoặc negative cache | Kiểm tra URL, từng member, upstream và POM |
| `PKIX path building failed` | JDK không tin cậy CA/chứng chỉ TLS | Kiểm tra certificate chain, hostname và truststore |
| Tải SNAPSHOT cũ | Local cache, metadata và update policy | Thử `-U` trong môi trường sạch và đọc metadata |
| Version được chọn khác mong đợi | Conflict mediation, BOM, profile, dependencyManagement | Xem dependency tree và effective POM |
| `tree` pass nhưng `verify` lỗi | Thiếu plugin/test dependency hoặc lỗi build/test thực tế | Đọc compiler/surefire/plugin logs và test reports |
| Maven ra Internet thay vì Nexus | Settings/mirror không có hiệu lực hoặc công cụ tải ngoài Maven | Kiểm tra `-s`, `mirrorOf`, log download và network policy |
| Clean test lỗi nhưng cache cũ vẫn chạy | Cache che giấu sự cố repository/metadata | Giữ log hai lượt, dùng clean runner làm chuẩn điều tra |
| Lỗi timeout hoặc `502/503/504` | Nexus, upstream, mạng hay reverse proxy có vấn đề | Đối chiếu timestamp, log Nexus và trạng thái upstream |

Mã HTTP phụ thuộc đường đi auth, reverse proxy và phiên bản. Hãy thu thập **GAV, repository URL, HTTP status, response text, thời điểm và log** trước khi sửa cấu hình. Tránh cấp quyền quản trị cho CI để xử lý nhanh lỗi 401/403.

### Thứ tự điều tra

1. Xác định artifact đang thiếu: dependency chính, dependency bắc cầu, parent, BOM hay plugin?
2. Kiểm tra Maven đã gọi Nexus group hay nguồn khác; có dùng local cache vô tình không?
3. Kiểm tra đúng format `maven2`, group member, hosted có POM/JAR và proxy có upstream phù hợp.
4. Kiểm tra `settings.xml`, quyền đọc, TLS, JDK/Maven, active profiles và snapshot policy.
5. Phân tích scope, optional, exclusion, dependencyManagement và version mediation.
6. Thử lại trên local repository **mới**; kiểm tra `dependency:tree`, `resolve`, `verify`.
7. Ghi hành động sửa vào CI để lần release sau không tái diễn.

Nếu cần `mvn -X` để xem chi tiết, chỉ bật trong môi trường có kiểm soát; kiểm tra và che thông tin xác thực trước khi chia sẻ log.

## 9. Đưa kiểm tra máy sạch vào pipeline CI/CD

Việc chạy phép thử trên một CI runner mới trước release giúp phát hiện gói bị thiếu ở Nexus khi vẫn còn đủ thời gian sửa pipeline publish.

~~~mermaid
flowchart TD
    A["Commit hoặc release request"] --> B["Runner mới, JDK/Maven cố định"]
    B --> C["Settings mirror Nexus + read secret"]
    C --> D["Local Maven repo rỗng"]
    D --> E["dependency:tree / dependency:resolve"]
    E --> F["clean verify"]
    F --> G{"Đạt yêu cầu?"}
    G -->|Có| H["Lưu graph, version và test report"]
    G -->|Không| I["Chặn release, ghi GAV/URL/lỗi"]
~~~

### Tiêu chí pass/fail

| Hạng mục | Pass khi | Fail khi |
| --- | --- | --- |
| Local repo | Mới, rỗng lúc bắt đầu; không dùng cache cũ | Reuse cache chung mà không ghi nhận |
| Nguồn tải | Dependency/plugin Maven đi qua Nexus group theo thiết kế | Có yêu cầu tải từ nguồn ngoài không được phép |
| Direct dependency | Từng GAV cần cho build resolve thành công | Thiếu trực tiếp ít nhất một artifact |
| Transitive dependency | Graph và artifact bắc cầu resolve thành công | Thiếu POM/JAR hoặc conflict dẫn tới build lỗi |
| Build/test | `clean verify` thành công, các bài test kỳ vọng chạy | Compile/plugin/test thất bại |
| Ghi nhận | Có JDK/Maven version, graph, settings đã che secret và log cần thiết | Không đủ dữ liệu tái hiện lỗi |

Lưu ý: `BUILD SUCCESS` trên runner sạch **chưa chứng minh build reproducible byte-for-byte**. Đầu ra còn có thể phụ thuộc JDK, plugin version, timestamp, SNAPSHOT, version range và môi trường. Phép thử chủ yếu xác nhận **nguồn cung artifact và khả năng resolve/build/test**.

Nếu producer và consumer là hai module trong **cùng một Maven reactor**, consumer có thể được Maven phục vụ bằng reactor artifact mà chưa từng tải từ Nexus. Để chứng minh artifact đã publish được sử dụng độc lập, hãy build consumer ở **job/checkout riêng**, với local repo rỗng và không chạy `mvn install` producer trước đó.

## 10. Bài thực hành có kết quả kiểm chứng

**Bối cảnh:** Công ty có `maven-releases`, `maven-snapshots`, `maven-central-proxy` và `maven-public`. Nhóm thư viện publish `checkout-client:2.1.0` có dependency bắc cầu `shared-model:1.3.0`. Team ứng dụng phát triển `order-service`.

### Nhiệm vụ A — phân tích graph

1. Đánh dấu dependency trực tiếp của `order-service` và phụ thuộc bắc cầu thông qua `checkout-client`.
2. Cho biết mỗi GAV do hosted hay proxy cung cấp và vì sao Maven client nên dùng group để tải.
3. Giải thích vì sao một bản `mvn install` trên laptop có thể làm phép kiểm tra phụ thuộc bị sai lệch.

### Nhiệm vụ B — kiểm chứng trên môi trường sạch

1. Xác nhận POM/JAR của `checkout-client` và `shared-model` đã có trên hosted, group có thành viên cần thiết.
2. Chuẩn bị Maven settings dùng mirror `maven-public` và credentials đọc lưu trong secret.
3. Tạo local repository rỗng, lưu `mvn -version`.
4. Chạy `dependency:tree`; lưu graph và chỉ ra nhánh `order-service → checkout-client → shared-model`.
5. Chạy `dependency:resolve`, rồi `clean verify`; xác minh log download qua `nexus-public`.
6. Thử lại trên **runner sạch thứ hai**; so sánh graph, nguồn tải và kết quả.
7. Dùng `dependency:analyze` để xem dự án có trực tiếp dùng API từ thư viện chỉ được khai báo bắc cầu không.

### Nhiệm vụ C — thử lỗi có kiểm soát

Trong repository lab hoặc với version thử nghiệm:

- Cấu hình một dependency bắc cầu trỏ đến version **chưa được publish**; quan sát lỗi từ runner sạch. Không xóa artifact production.
- Thử settings thiếu quyền read; ghi lại phản hồi của Nexus và so sánh với trường hợp artifact không tồn tại.
- Khắc phục nguyên nhân, tạo **local repository mới** và lặp bài kiểm tra để chứng minh không phụ thuộc cache cũ.

### Mẫu biên bản

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Source | Tên module, commit SHA |
| Môi trường | OS/container, Maven và JDK version |
| Maven settings | Mirror ID, group URL, active profile, đã che bí mật |
| Local repository | Đường dẫn riêng, xác nhận ban đầu rỗng |
| Direct dependency | GAV, scope, kết quả resolve |
| Transitive dependency | GAV, đường dẫn trong tree, scope/version hiệu lực |
| Parent/BOM/plugin | Kết quả resolve |
| Build | Kết quả `clean verify`, test report |
| Remote source | Dòng `Downloading from ...`, URL liên quan |
| Kết quả cuối | Pass/fail, lỗi thực tế và hành động sửa |

## 11. Câu hỏi tự đánh giá

1. Một JAR đã có trong `~/.m2/repository` có chứng minh nó tồn tại trên Nexus không?
2. Trong graph `order-service → checkout-client → shared-model`, dependency nào là trực tiếp đối với `order-service`?
3. Vì sao một BOM trong `dependencyManagement` không tự thêm tất cả package BOM quản lý vào classpath?
4. Nếu Dependency Plugin không tải được từ Nexus, đã đủ căn cứ để kết luận `checkout-client` bị thiếu chưa?
5. Vì sao `mvn -o verify` thành công sau lần chạy online không chứng minh Nexus hiện còn sẵn sàng?
6. Khi hai dependency yêu cầu hai version khác nhau của `shared-core`, Maven quyết định bằng cách nào?
7. Vì sao exclusion trên một dependency chưa chắc loại artifact ra khỏi toàn bộ graph?
8. Khi source dùng API của `shared-model`, vì sao nên khai báo nó trực tiếp thay vì dựa vào dependency bắc cầu?
9. Vì sao kiểm tra producer và consumer trong cùng reactor có thể bỏ sót lỗi publish lên Nexus?
10. Với mirror ID `nexus-public`, đoạn `<server>` dùng ID nào để cung cấp credentials?
11. `dependency:tree` thành công có chứng minh mọi plugin và test dependency tải được chưa?
12. Nếu runner sạch báo 404 nhưng laptop build bình thường, những nguồn và trạng thái cache nào cần đối chiếu?

## 12. Ghi nhớ

- **Trực tiếp** là dependency ứng dụng yêu cầu trong POM hiệu lực; **bắc cầu** đến từ POM của dependency khác và chịu ảnh hưởng scope, optional, exclusion, dependency management và version mediation.
- **Máy sạch** cần local Maven repository ban đầu rỗng, JDK/Maven/settings xác định. Không dùng cache cá nhân làm bằng chứng artifact đã publish thành công.
- Maven client thường **tải từ Nexus group**, còn CI **publish vào hosted**. Mirror và quyền read giúp phép kiểm tra phản ánh đúng nguồn artifact.
- Kết hợp **`dependency:tree` → `dependency:resolve` → `clean verify`** trên cache cô lập; kiểm tra cả dependency trực tiếp, bắc cầu, parent, BOM và build plugin.
- Khi có lỗi, xác định GAV, nguồn request, scope, version, group members, cache, TLS và credentials trước khi sửa; thử lại bằng một cache mới.
- Thực hiện kiểm tra từ **consumer độc lập** trên runner mới sau publish và lưu graph cùng log đã che bí mật vào kết quả CI để bảo vệ chuỗi build/phát hành qua Sonatype Nexus Repository.
