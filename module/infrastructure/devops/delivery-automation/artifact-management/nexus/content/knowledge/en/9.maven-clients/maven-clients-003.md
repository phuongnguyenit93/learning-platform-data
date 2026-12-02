# Đặt thông tin xác thực trong server theo đúng id

## 1. Mục tiêu: Maven phải chọn đúng credentials cho đúng Nexus repository

Một hệ thống Sonatype Nexus Repository thường có ba điểm truy cập Maven khác nhau:

- `maven-public`: **group** phục vụ tải dependency từ hosted/proxy.
- `maven-releases`: **hosted** nhận các phiên bản release đã phát hành.
- `maven-snapshots`: **hosted** nhận các phiên bản `-SNAPSHOT`.

Để Maven tự động tải, build và publish artifact, mỗi request cần dùng **đúng địa chỉ** và **đúng thông tin xác thực**. Maven không chọn username/password vì URL “trông giống” tên kho. Nó tra trong `settings.xml` theo **`<server><id>...</id></server>`** khớp với ID của repository hoặc mirror đang thực sự được truy cập.

Sau bài học thuộc chương **Maven client**, bạn có thể:

1. Xác định ID nào được dùng khi tải dependency qua `<mirrors>`, repository và plugin repository.
2. Xác định ID nào được dùng khi `mvn deploy` tới hosted release hoặc snapshot.
3. Viết `settings.xml` bảo mật, tách tài khoản đọc với tài khoản phát hành.
4. Kiểm tra đúng settings file được Maven nạp ở máy local và runner CI/CD.
5. Điều tra lỗi HTTP 401/403, sai server ID, sai mirror và thay đổi bảo mật của Maven 3.10+.
6. Hiểu lý do không lưu token trong `pom.xml` hoặc repository Git.

> **Ý chính:** `server.id` là **khóa tra cứu credential** của Maven; nó phải khớp với **ID endpoint được Maven dùng**, không nhất thiết khớp tên tài khoản, hostname hay tên repository trong Nexus UI.

## 2. Ba cấu hình: địa chỉ, cách chuyển hướng và credentials

| Vị trí | Vai trò | Ví dụ ID | Có nên chứa bí mật? |
|---|---|---|---|
| `pom.xml / distributionManagement / repository` | URL đích phát hành release | `nexus-releases` | **Không** |
| `pom.xml / distributionManagement / snapshotRepository` | URL đích phát hành snapshot | `nexus-snapshots` | **Không** |
| `settings.xml / mirrors / mirror` | Thay thế endpoint resolve dependency bằng một mirror | `nexus-public` | **Không** ở chính `<mirror>` |
| `settings.xml / profiles / repositories` | Khai báo remote repository cho dependency | `company-repo` | Không ở định nghĩa repository |
| `settings.xml / profiles / pluginRepositories` | Khai báo nguồn tải Maven plugin | `company-plugins` | Không ở định nghĩa pluginRepository |
| `settings.xml / servers / server` | Credential gắn với một ID repository/mirror | `nexus-public`, `nexus-releases`, `nexus-snapshots` | **Có**, nhưng lấy từ secret an toàn hoặc cơ chế mã hóa thích hợp |

Trong Maven, `<server>` là đối tượng lưu **username/password hoặc phương thức xác thực được hỗ trợ**, chứ **không phải định nghĩa một remote repository**. Riêng `<mirror>` chỉ định một endpoint thay thế khi tải dependency hoặc plugin; mirror không trực tiếp làm thay đổi đích xuất bản trong `distributionManagement`.

### 2.1. Cơ chế chọn credentials

~~~mermaid
flowchart TD
  A["Maven cần truy cập một repository"] --> B{"Tải artifact hay publish?"}
  B -->|Tải dependency/plugin| C{"Có mirror được chọn?"}
  C -->|Có| D["Dùng mirror.id làm khóa tra settings.servers"]
  C -->|Không| E["Dùng id của repository đang được truy cập"]
  B -->|Publish release/snapshot| F["Dùng id trong distributionManagement tương ứng"]
  D --> G{"Tìm server.id khớp và credential được phép dùng?"}
  E --> G
  F --> G
  G -->|Có| H["Gửi credential qua kết nối phù hợp khi server yêu cầu"]
  G -->|Không| I["Request không có credential phù hợp; có thể trả 401"]
~~~

**Lưu ý Maven hiện đại:** khớp ID là điều kiện nền tảng nhưng từ **Maven 3.10.0** và các bản Maven 4 hỗ trợ, trình resolver còn giới hạn nơi được cung cấp credential theo **origin (scheme, host, port)**. Phần 8 giải thích cơ chế này.

### 2.2. ID là chuỗi định danh, không phải URL hay username

Ví dụ:

~~~text
Nexus username:       ci-publisher
Nexus hostname:       nexus.example.org
Hosted repository:    maven-releases
Maven repository.id:  nexus-release-deploy
Maven server.id:      nexus-release-deploy
~~~

Tên server ID **có thể khác** tên repository trên Nexus vì nó là tên định danh do Maven project/quản trị viên đặt. Điều bắt buộc là hai ID được Maven đối chiếu phải **khớp chính xác**.

Một sai lầm thường gặp:

~~~xml
<!-- POM sử dụng id này -->
<repository>
  <id>nexus-releases</id>
  <url>https://nexus.example.org/repository/maven-releases/</url>
</repository>
~~~

Nhưng trong `settings.xml`:

~~~xml
<!-- SAI: id này không khớp repository id phía trên -->
<server>
  <id>maven-release</id>
  <username>ci-publisher</username>
  <password>EXAMPLE_ONLY</password>
</server>
~~~

Maven **không tự sửa tên gần giống**; khi server ID không khớp, request có thể không mang credential và Nexus trả `401 Unauthorized`. Dấu hiệu tương tự cũng xuất hiện khi credential sai, hết hạn hoặc bị giới hạn origin, nên cần kiểm tra cả ba.

## 3. Hai vị trí settings.xml và cách Maven nạp cấu hình

Maven thường đọc:

- **Global settings:** `${maven.home}/conf/settings.xml` trong bản cài Maven.
- **User settings:** `${user.home}/.m2/settings.xml` của user chạy lệnh Maven.

User settings có độ ưu tiên cao hơn khi các cấu hình được hợp nhất. Trong CI, `${user.home}` là HOME của **runner/container service account**, không nhất thiết là home của developer đang xem log.

Có thể chọn một user settings file cụ thể:

~~~bash
mvn -s /run/secrets/maven-settings.xml -B -ntp verify
~~~

Ở ví dụ này `-s` yêu cầu Maven dùng file nêu rõ làm user settings. `-gs` cho phép chỉ định global settings khác khi cần. Hãy kiểm tra runner thật chạy Maven dưới account nào; cùng một workspace nhưng khác `HOME` có thể nạp khác `settings.xml`.

**Maven 4** còn hỗ trợ project settings ở `.mvn/settings.xml` nhưng bỏ qua các mục thuộc quyền riêng tư như **server credentials** trong tệp project. Vì vậy **đừng đặt token** ở tệp cấu hình version control với suy nghĩ Maven 4 sẽ dùng chúng.

### 3.1. Tại sao không ghi mật khẩu vào pom.xml?

`pom.xml` thường được commit, lưu tại registry, phân phối cùng source hoặc xuất hiện trong log build. Credential trong POM có thể bị lộ qua:

- Pull request, fork, repository history và build artifact.
- Báo cáo build hoặc file cấu hình được đính kèm khi điều tra.
- Developer có quyền đọc source nhưng không nên có quyền publish.
- Việc sao chép POM cho dự án khác.

Giữ POM tập trung vào **coordinate, URL, quy tắc build**. Giữ credentials ở **settings hoặc CI secret manager**, hạn chế quyền đọc file và bảo vệ logs.

## 4. Luồng tải dependency qua Nexus group: dùng mirror.id

Giả sử developer và CI cần tải thư viện từ Maven Central, plugin và thư viện nội bộ. Nexus có group:

~~~text
https://nexus.example.org/repository/maven-public/

maven-public (group)
  ├── maven-releases  (hosted)
  ├── maven-snapshots (hosted)
  └── maven-central-proxy (proxy tới Maven Central)
~~~

Cấu hình `settings.xml` dùng mirror:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

Ví dụ này giả định runner đã được **cấp hai biến môi trường từ kho secret**, không hardcode credential. Nếu tổ chức cho phép anonymous read thì có thể **không cần** `<server>` cho đường tải; tài khoản vẫn cần nếu group/endpoint bị bảo vệ.

Giải nghĩa các ID:

~~~text
Original repository id: central          (từ Maven super POM)
Mirror selector:        external:*       (các remote phù hợp)
Mirror id:              nexus-public
Credentials key:        nexus-public     <-- PHẢI KHỚP mirror.id
HTTP destination:       /repository/maven-public/
~~~

Khi Maven chọn mirror, credential được tìm theo **ID của mirror**, **không phải** `central` hoặc ID gốc của repository bị thay thế. Vì vậy một `<server><id>central</id>` có thể **không được sử dụng** cho request đã đi qua mirror `nexus-public`.

### 4.1. Phân biệt mirrorOf và mirror.id

| Trường | Nghĩa | Ví dụ |
|---|---|---|
| `mirror.id` | Danh tính endpoint thay thế, là khóa tra `servers` | `nexus-public` |
| `mirror.mirrorOf` | Chọn các repository gốc được mirror áp dụng | `central`, `*`, `external:*` |
| `mirror.url` | URL thật của Nexus group | `https://nexus.example.org/repository/maven-public/` |
| `server.id` | Khóa để lấy credential | **`nexus-public`** |

`mirrorOf=*` có thể thay thế hầu như mọi repository mà Maven resolve; `external:*` loại trừ các repository local/file hoặc localhost theo quy tắc Maven. Với dự án có repository nội bộ đặc biệt, có thể cần danh sách loại trừ trong `mirrorOf`. Việc đặt mirror toàn cục phải được thử trên plugin repositories và các quy trình tích hợp, tránh vô tình chuyển hướng nguồn riêng.

### 4.2. Khi không dùng mirror

Nếu settings/POM khai báo trực tiếp một repository:

~~~xml
<repositories>
  <repository>
    <id>company-libs</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
</repositories>
~~~

Và **không có mirror nào khớp**, credential cần dùng ID `company-libs`:

~~~xml
<servers>
  <server>
    <id>company-libs</id>
    <username>${env.NEXUS_READ_USER}</username>
    <password>${env.NEXUS_READ_SECRET}</password>
  </server>
</servers>
~~~

Nếu mirror được chọn cho repository này, Maven sử dụng `mirror.id` thay vì ID `company-libs`. Đây là lý do phải kiểm tra **effective settings và log Maven** trước khi sửa nhầm thông tin trên Nexus.

### 4.3. Plugin repositories cũng cần xác thực

Build Maven có thể thất bại lúc tải **plugin** dù các dependency đã resolve thành công. Plugin có thể được tải theo `pluginRepositories`; một mirror được chọn tương ứng cũng dùng credential theo `mirror.id`.

Nếu dependency từ Nexus group thành công nhưng plugin không tải được, kiểm tra:

1. Plugin repository thực tế và mirror có áp dụng không.
2. ID endpoint đã được chọn.
3. Permission read/browse và định dạng repo trên Nexus.
4. Proxy cache, đường tới upstream và metadata của plugin.

## 5. Luồng publish release/snapshot: dùng distributionManagement id

Luồng đọc và luồng publish khác nhau. `mvn deploy` theo Maven lifecycle sử dụng URL đích trong `distributionManagement`. Mirror dùng cho download **không đổi** đích publish thành group.

Ví dụ `pom.xml` của một thư viện:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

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
</project>
~~~

Credentials trong user `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_SECRET}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

Ở ví dụ này một publisher được cấp quyền tới cả hai hosted; nếu cần tách đặc quyền, dùng **hai tài khoản hoặc token riêng** cho release và snapshot. Định danh `server.id` là tên khớp ID phát hành, không phải URL hoặc username.

~~~text
POM version = 1.4.0
  -> distributionManagement.repository.id = nexus-releases
  -> settings.servers.server.id = nexus-releases
  -> POST/PUT tới /repository/maven-releases/ theo Deploy Plugin

POM version = 1.5.0-SNAPSHOT
  -> distributionManagement.snapshotRepository.id = nexus-snapshots
  -> settings.servers.server.id = nexus-snapshots
  -> publish vào /repository/maven-snapshots/
~~~

Các lệnh thường gặp:

~~~bash
# Chạy Maven lifecycle, trong đó deploy upload artifact lên remote hosted:
mvn -B -ntp -s /run/secrets/maven-settings.xml clean deploy

# Chỉ install vào local repository; không publish lên Nexus:
mvn -B -ntp install
~~~

**Hosted** là đích publish phù hợp. Một Maven **group** thường phục vụ tải/read; **proxy** là bộ nhớ đệm cho upstream. Đừng trỏ `distributionManagement` tới `maven-public` hoặc `maven-central-proxy` chỉ vì URL đó dùng được khi tải dependency.

### 5.1. Bảng ánh xạ dùng để review

| Hành động | Cấu hình chứa URL | ID mà Maven tra credentials | Repo Nexus đích |
|---|---|---|---|
| Tải dependency với mirror | `settings.mirrors.mirror` | **`mirror.id = nexus-public`** | Group `maven-public` |
| Tải dependency trực tiếp, không mirror | `repositories.repository` | **`repository.id`** | Hosted/proxy phù hợp |
| Tải Maven plugin, có mirror | `pluginRepositories` và `mirror` | **`mirror.id`** | Group hoặc proxy theo mirror |
| `mvn deploy` bản release | `distributionManagement.repository` | **`repository.id = nexus-releases`** | Hosted `maven-releases` |
| `mvn deploy` snapshot | `distributionManagement.snapshotRepository` | **`snapshotRepository.id = nexus-snapshots`** | Hosted `maven-snapshots` |
| `deploy:deploy-file` | Tham số plugin `-Durl` | **`-DrepositoryId`** | URL hosted được chỉ định |

Lưu ý: Có thể đặt cùng ID cho cả release và snapshot **nếu** cùng credential và có chủ đích, nhưng tách ID như ví dụ giúp ranh giới trách nhiệm, logging và phân quyền rõ hơn.

### 5.2. Trường hợp deploy-file và override

Khi publish một JAR có sẵn mà không chạy toàn bộ lifecycle, Maven Deploy Plugin có goal `deploy-file`. Ví dụ cú pháp mang tính hướng dẫn:

~~~bash
mvn -B -ntp deploy:deploy-file \
  -DrepositoryId=nexus-releases \
  -Durl=https://nexus.example.org/repository/maven-releases/ \
  -Dfile=payment-sdk-1.4.0.jar \
  -DpomFile=pom.xml
~~~

Ở lệnh trên, `repositoryId=nexus-releases` là khóa tra `settings.servers`. Nếu bỏ `repositoryId`, plugin có thể sử dụng một ID mặc định khác, khiến credential mong muốn không được chọn. Goal `deploy-file`, dạng tham số và các ràng buộc upload cần đối chiếu với phiên bản Maven Deploy Plugin đang sử dụng.

Một số pipeline sử dụng `-DaltDeploymentRepository=id::url` của Maven Deploy Plugin. Khi đó **ID bên trái `::`** là khóa tra `server.id`. Với Maven Deploy Plugin 3.x, định dạng override là `id::url`; cú pháp `id::layout::url` thuộc các bản plugin cũ và không nên sao chép tùy tiện.

## 6. Bộ cấu hình đầy đủ cho Maven client dùng Nexus

Một cấu hình minh họa kết hợp **download** và **publish**, phù hợp khi Nexus có ba repo ở trên:

**`pom.xml`** (chỉ chứa metadata và URL, có thể commit):

~~~xml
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
~~~

**`settings.xml`** (tạo riêng cho người dùng/runner; credential lấy từ secret đã được cấp):

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_SECRET}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_SECRET}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_SECRET}</password>
    </server>
  </servers>
</settings>
~~~

**Giải thích:**

- `nexus-public` là ID **mirror tải dependency**; credential cho group có thể là tài khoản **chỉ đọc**.
- `nexus-releases` là ID publish **release**; credential chỉ có quyền thêm artifact tới hosted release theo chính sách.
- `nexus-snapshots` là ID publish **snapshot**; account có thể khác release và có retention/permission riêng.
- URL trong POM có thể được chia sẻ; **tên biến môi trường và giá trị thật** do CI secret manager cung cấp.
- Khi nhóm chọn dùng token theo định dạng Sonatype (chẳng hạn cặp user token name/pass), cần cấu hình các trường username/password **theo cơ chế phiên bản Nexus thực tế**; không suy rằng mọi token một chuỗi đều dùng chung cách nhập.

### 6.1. Điều kiện để ví dụ hoạt động

- Nexus đã có các Maven hosted/proxy/group và tài khoản/privilege phù hợp.
- Maven client có thể kết nối HTTPS, tin cậy chứng chỉ TLS của Nexus.
- Các biến môi trường được inject **trước khi Maven bắt đầu** và không rỗng.
- File settings được Maven thực sự đọc; đường dẫn `-s` hoặc user HOME đúng.
- `distributionManagement` ở effective POM vẫn chứa các ID dự kiến, không bị parent/profile/CI plugin override.
- Repo đích cho phép publish artifact mới; quy tắc cấm redeploy release không bị vi phạm.

Nếu Maven cũ hơn 3.10 và bản Maven 4 RC không hỗ trợ một số tính năng mới, dùng mô hình cơ bản trong `settings.xml` trước; phần nâng cao `repositoryOrigins` được giải thích riêng ở phần 8.

## 7. Cấp credentials an toàn trên local và CI/CD

### 7.1. Local developer

Trong môi trường developer, `~/.m2/settings.xml` có thể tham chiếu environment variables đã được cấp từ công cụ quản lý secrets của công ty:

~~~xml
<server>
  <id>nexus-public</id>
  <username>${env.NEXUS_READ_USER}</username>
  <password>${env.NEXUS_READ_SECRET}</password>
</server>
~~~

File user settings chỉ nên đọc được bởi chủ tài khoản:

~~~bash
# Trên Linux/macOS, điều chỉnh quyền file nếu đang dùng file này.
chmod 600 "$HOME/.m2/settings.xml"
~~~

Environment variables giúp không lưu literal secret trong XML và Git, **nhưng không tự biến giá trị thành bí mật tuyệt đối**: process, môi trường debug, crash dump hoặc plugin có quyền truy cập vẫn có thể thấy. Tránh đưa token vào câu lệnh command-line, bật shell tracing `set -x` hoặc ghi trực tiếp vào log.

### 7.2. CI runner: tách quyền read và publish

Một chiến lược có thể áp dụng:

1. Job **build/test** chỉ nhận token đọc từ `maven-public`.
2. Job **release** chỉ được chạy sau khi qua test/policy gate; job đó được cấp token publish đúng hosted.
3. Runner giữ user settings trong secret volume hoặc tạo file tạm từ secret store; không commit file chứa giá trị thật.
4. Khóa quyền truy cập secret theo pipeline, branch/tag, môi trường; rút lại token khi runner hoặc job kết thúc nếu nền tảng hỗ trợ.
5. Trước khi hiển thị log hoặc upload artifact, loại bỏ/redact credential và không in effective settings có chứa bí mật.

Pseudo pipeline thể hiện luồng cấu hình, **không phải YAML đầy đủ cho một nhà cung cấp CI cụ thể**:

~~~yaml
jobs:
  build:
    secrets:
      - NEXUS_READ_USER
      - NEXUS_READ_SECRET
    commands:
      - "mvn -B -ntp -s /run/secrets/maven-build-settings.xml clean verify"

  publish_release:
    only_after: ["build", "policy_gate"]
    secrets:
      - NEXUS_RELEASE_USER
      - NEXUS_RELEASE_SECRET
    commands:
      - "mvn -B -ntp -s /run/secrets/maven-publish-settings.xml deploy"
~~~

Đối với job publish, file settings có thể chứa cả mirror ID `nexus-public` và hosted ID `nexus-releases`, nhưng secret release chỉ nên tồn tại trong runner/job được cấp phép.

### 7.3. Mã hóa password: phân biệt Maven 3 và Maven 4

**Maven 3** hỗ trợ mã hóa password lưu trong `settings.xml` với file `${user.home}/.m2/settings-security.xml` và lệnh `mvn --encrypt-master-password`, `mvn --encrypt-password`. Cơ chế này **chỉ đạt mức che giấu (obfuscation-grade)**; tài liệu Maven cảnh báo không đủ chống kẻ tấn công có quyền đọc dữ liệu đã mã hóa và khóa. Không coi nó thay thế secrets vault, phân quyền file và xoay token.

**Maven 4** có hệ mã hóa nâng cấp với công cụ `mvnenc`, ví dụ `mvnenc init`, `mvnenc encrypt` và `mvnenc diag`; file an ninh mặc định là `~/.m2/settings-security4.xml`. Cần tham khảo đúng tài liệu Maven 4, không dùng quy trình mã hóa Maven 3 nguyên xi cho Maven 4.

Một số nguyên tắc áp dụng cho cả hai:

- Đừng đưa mật khẩu thật vào tùy chọn CLI; shell history/process list có thể ghi lại.
- Nếu người dùng không cần publish, đừng cấp token publish.
- Với artifact quan trọng, ưu tiên credential có thời hạn, scope tối thiểu và cơ chế rotation.
- Khi token bị thu hồi hoặc đổi, kiểm tra lại Maven runner; lỗi 401 có thể chỉ do token đã hết hạn.

## 8. Maven 3.10+ và Maven 4: ID đúng nhưng credentials vẫn bị từ chối

Từ **Maven 3.10.0** và các bản Maven 4 hiện đại, Maven Resolver bổ sung bảo vệ credential theo **repository origin**. Origin gồm **scheme, hostname và port**, ví dụ `https://nexus.example.org` hoặc `https://nexus.example.org:8443`.

Lý do: trước đây Maven gắn credential đơn thuần theo `server.id`. Một POM bên ngoài có thể chỉ định cùng ID nhưng URL khác host và khiến Maven dùng sai credential. Bảo vệ mới giúp giới hạn credential vào những origin đã được người dùng khai báo/ủy quyền.

### 8.1. Tại sao điều này ảnh hưởng Nexus?

Giả sử:

~~~text
settings.xml:
  <server><id>nexus-releases</id> ... </server>
  mirror id "nexus-releases" trỏ https://mirror.example.org

pom.xml:
  distributionManagement.repository.id = nexus-releases
  distributionManagement.repository.url = https://nexus.example.org/repository/maven-releases/
~~~

Ở Maven mới, cùng ID nhưng **origin khác nhau** có thể khiến Maven **không gửi credentials** khi deploy; log cảnh báo về origin được phép và Nexus trả `401`.

Không phải mọi project đều gặp lỗi: nếu ID không có origin nào được khai báo trong settings, chế độ mặc định `origin` có thể duy trì hành vi cũ kèm warning; nhưng ở chế độ `strict` credential sẽ bị từ chối. Ngoài ra một ID liên kết nhiều endpoint có thể cần khai báo origin bổ sung.

### 8.2. Cấu hình repositoryOrigins đúng cách

Với **Maven 3.10.0+** hoặc bản Maven 4 hỗ trợ, có thể khai báo origin tại `<server>` trong **user settings** dùng model 1.3.0:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.3.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_SECRET}</password>
      <repositoryOrigins>
        <repositoryOrigin>https://nexus.example.org</repositoryOrigin>
      </repositoryOrigins>
    </server>
  </servers>
</settings>
~~~

`repositoryOrigin` chứa **origin**, không phải URL path đầy đủ như `/repository/maven-releases/`. Nếu dùng HTTPS khác cổng 443, phải ghi cổng tương ứng. Chỉ khai báo các host thực sự được phép dùng credential; **không mở rộng origin để “làm hết lỗi 401” khi chưa rõ endpoint**.

**Tương thích:** Maven 3.9.16 và các bản cũ hơn không hiểu `repositoryOrigins` và `aliases`; một số Maven 4 RC đời đầu cũng chưa hỗ trợ. Vì vậy cần xác định `mvn -version` và version schema trước khi áp dụng. Khi làm việc với môi trường nhiều phiên bản Maven, có thể giữ file settings tương thích cho runner cũ và một file khác cho Maven mới.

### 8.3. Credential scope: chọn hướng sửa an toàn

Maven 3.10+ có các chế độ `maven.repository.credentialScope`:

| Chế độ | Hành vi | Khuyến nghị |
|---|---|---|
| `origin` (mặc định) | Giới hạn về các origin đã biết; server chưa có origin có thể hoạt động với warning | Cấu hình origin rõ ràng |
| `strict` | Nếu không có origin hợp lệ, không dùng credential | Phù hợp khi có đầy đủ khai báo |
| `id` | Quay về tra credential chỉ theo ID như hành vi cũ | Chỉ dùng khi có lý do tương thích rõ ràng và quản lý rủi ro |

Không nên lấy `-Dmaven.repository.credentialScope=id` làm cách sửa thường trực. Cách sửa tốt hơn là **đặt ID hợp lý, khai báo URL đúng và chỉ định repositoryOrigins hợp lệ**.

### 8.4. Aliases cho nhiều ID dùng cùng credential

Maven hiện đại có `<aliases>` để dùng một server credential cho nhiều ID, nhưng **không nên mặc định coi release và snapshot có cùng phạm vi quyền**. Nếu muốn tách người dùng và audit, tạo các server riêng với token riêng là cách rõ ràng hơn.

Những bản Maven trước 3.10.0 không nhận `aliases`; nếu dùng vào runner cũ có thể dẫn đến 401 vì ID alias không được tạo. Đây là tính năng nâng cao, không cần để giải quyết bài học cơ bản.

## 9. Lỗi thường gặp và cách chẩn đoán

### 9.1. Bảng tra cứu nhanh

| Triệu chứng | Điểm cần kiểm tra | Cách xác minh |
|---|---|---|
| `401 Unauthorized` khi download qua group | `mirror.id` khác `server.id`, thiếu env secret, token hết hạn | Đọc effective settings (mật khẩu bị che), log Maven/Nexus |
| `401` khi `mvn deploy` | `distributionManagement.repository.id` hoặc `snapshotRepository.id` không khớp `server.id` | Đọc effective POM và user settings |
| `401` sau nâng cấp Maven 3.10 | Credential bị giới hạn origin, dù ID đúng | Tìm warning “Not using credentials ... origins” và khai báo `repositoryOrigins` |
| `403 Forbidden` khi deploy | Tài khoản xác thực nhưng thiếu privilege `add/edit` hoặc policy khác chặn | Kiểm tra role, privilege trên hosted và request log |
| `405` hoặc lỗi unsupported method khi deploy | URL trỏ group/proxy/read-only endpoint | So `distributionManagement.url` với repo hosted |
| `400`/conflict khi deploy release cũ | Version đã tồn tại, deployment policy cấm redeploy | Kiểm tra version và quy tắc hosted |
| `404` khi tải dependency | Sai group/repository URL, GAV, classifier, negative cache | Kiểm tra URL thực tế, Browse/Search, cache/upstream |
| Build chạy local nhưng CI 401 | CI dùng HOME/settings khác; secret hoặc scope chưa được cấp | `mvn -version`, đường `-s`, môi trường runner |
| Dependency tải được, Maven plugin tải không được | Mirror/pluginRepositories/privilege hoặc plugin metadata | Xem mirror selection và repository mà plugin dùng |
| `PKIX path building failed` | JVM không tin chứng chỉ TLS | Sửa trust chain/TLS; **không** tắt kiểm tra TLS để chữa 401 |
| Timeout/502/503 | Network, reverse proxy, Nexus, upstream hoặc storage | Quan sát trạng thái Nexus và log hạ tầng |

Mã HTTP không tự xác nhận nguyên nhân duy nhất. Ví dụ `403` có thể do permission hoặc một lớp policy, `401` có thể do thiếu credential hoặc proxy đứng trước Nexus yêu cầu auth riêng. Luôn đối chiếu request thực tế và log.

### 9.2. Quy trình điều tra theo thứ tự

~~~mermaid
flowchart TD
  A["Maven thất bại với Nexus"] --> B{"Download hay deploy?"}
  B -->|Download| C["Xác định mirror thực sự được chọn"]
  B -->|Deploy| D["Đọc id và url trong effective distributionManagement"]
  C --> E["So ID với settings.servers"]
  D --> E
  E --> F{"ID khớp?"}
  F -->|Không| G["Sửa ID trong cấu hình do mình quản lý"]
  F -->|Có| H["Kiểm tra Maven version, origin, env và token"]
  H --> I{"Có credential và được phép dùng?"}
  I -->|Không| J["Sửa secret/origin/scope"]
  I -->|Có| K["Kiểm tra HTTPS, quyền Nexus, repository type/policy"]
  K --> L["Chạy thử lại và đối chiếu log"]
~~~

**Bước 1 — Xác định Maven thực sự chạy bản nào và dùng settings nào:**

~~~bash
mvn -version
mvn -s /run/secrets/maven-settings.xml -B -ntp help:effective-settings
~~~

Goal `help:effective-settings` mặc định **che mật khẩu**; không bật `-DshowPasswords=true` và không tự ý đăng toàn bộ kết quả lên issue công khai. Trong CI, các thuộc tính và plugin tùy biến cũng có thể chứa thông tin nhạy cảm, nên review log trước khi chia sẻ.

**Bước 2 — Kiểm tra ID và URL publish trong effective POM:**

~~~bash
mvn -s /run/secrets/maven-settings.xml -B -ntp help:effective-pom
~~~

Cần xem `distributionManagement` sau khi tính inheritance/profiles, thay vì chỉ đọc một file `pom.xml`. Với build nhiều module hoặc profile, module/parent có thể thay đổi cấu hình kỳ vọng.

**Bước 3 — Kiểm tra mirror selection:** log Maven thường hiển thị thông tin về mirror đã chọn hoặc repository dùng để tải. Nếu mirror `nexus-public` đã thay `central`, hãy so `server.id` với `nexus-public`.

**Bước 4 — Kiểm tra credential availability và security scope:** token có được inject không? Maven 3.10+ có cảnh báo origin không? Có sự khác biệt hostname, scheme, port hoặc reverse proxy?

**Bước 5 — Kiểm tra Nexus:** account có quyền đọc group hay ghi hosted không? Version release đã tồn tại? Có proxy/Firewall/quarantine hoặc lỗi TLS/ngăn truy cập không?

**Bước 6 — Thử lại trong môi trường kiểm soát:** dùng test coordinate hoặc version mới, bảo đảm không ghi đè artifact release có sẵn; ghi lại log đã redact và kết quả trước/sau.

## 10. Bài thực hành: cấu hình đúng ID và đọc lỗi có chủ đích

**Môi trường lab giả định:** Nexus Repository 3 với ba repo `maven-public` (group), `maven-releases`, `maven-snapshots` (hosted). Có user read, user publish và một Maven project thử. Dữ liệu, URL và account trong các ví dụ đều là giả định.

### Bài A — Lập bảng ID trước khi viết settings

Điền bảng:

| Mục | ID mong đợi | URL | Credential |
|---|---|---|---|
| Mirror tải dependency | `nexus-public` | `/repository/maven-public/` | Read-only |
| Deploy release | `nexus-releases` | `/repository/maven-releases/` | Publisher release |
| Deploy snapshot | `nexus-snapshots` | `/repository/maven-snapshots/` | Publisher snapshot |

Viết `settings.xml` bằng cấu trúc trong phần 6, nhưng dùng secret của lab. Dùng `mvn -s ... help:effective-settings` để xác minh ba server ID; không gửi giá trị bí mật vào tài liệu.

### Bài B — Kiểm tra tải dependency

Với settings đúng:

~~~bash
mvn -B -ntp -s /run/secrets/maven-settings.xml \
  dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.13
~~~

Nếu Maven đã cache artifact trong `~/.m2/repository`, không thể kết luận Nexus đã được gọi chỉ từ kết quả thành công. Dùng **local repository tách riêng trong lab**, hoặc quan sát request log của Nexus, để chứng minh client tải từ endpoint mong đợi. Không xóa cache dùng chung trong CI production chỉ để thử.

Sau đó, trong một bản settings **dùng riêng cho lab**, cố ý đổi server ID `nexus-public` thành `nexus-pubic` nhưng giữ nguyên mirror ID; với Nexus group bắt buộc auth, request sẽ không tìm thấy credential tương ứng và thường trả 401. Đổi lại đúng ID và thử lại.

### Bài C — Kiểm tra publish release và snapshot

Với project thử dùng `distributionManagement` trong phần 5:

1. Đặt version `0.1.0-SNAPSHOT`, chạy `mvn -s ... -B -ntp deploy` vào hosted snapshots.
2. Xác minh các asset POM/JAR xuất hiện trong `maven-snapshots` và tài khoản chỉ đọc tải được.
3. Đặt version release mới `0.1.0` (chưa tồn tại), chạy publish vào `maven-releases`.
4. Xóa hoặc đổi **chỉ cấu hình server ID trong settings của lab** từ `nexus-releases` sang `nexus-release`, giữ URL trong POM. Chạy với **version lab mới chưa tồn tại**, quan sát lỗi xác thực nếu hosted yêu cầu auth.
5. Khôi phục ID đúng, xác minh publish thành công và kiểm tra người dùng đọc lại artifact.

Không cố deploy lại một release production đã tồn tại để tạo lỗi 401: deploy policy có thể trả 400/403 do bất biến version và che mất nguyên nhân thực nghiệm.

### Bài D — Maven 3.10+ (nếu đang dùng)

Trên một runner Maven 3.10+:

1. Quan sát origin của mirror hoặc server ID trong settings; ghi rõ scheme/host/port.
2. Nếu log cảnh báo không dùng credential vì origin khác, bổ sung `repositoryOrigins` vào **user settings** phiên bản hỗ trợ.
3. Thử lại với chính origin được phê duyệt; không chuyển chế độ `credentialScope=id` chỉ để qua test.
4. So sánh lỗi thiếu ID, thiếu token, không đúng origin và thiếu privilege trên Nexus.

### Tiêu chí PASS

Bài thực hành đạt khi người học:

- Giải thích chính xác vì sao **server ID cho download qua mirror là `mirror.id`**.
- Chỉ đúng hai khóa **`distributionManagement.repository.id`** và **`snapshotRepository.id`** dùng khi publish.
- Phân biệt được lỗi thiếu credentials, sai origin, quyền Nexus và URL repo không phù hợp.
- Chứng minh read/publish bằng Maven client và log đã che bí mật.
- Có cấu hình giữ credential ngoài source và giới hạn quyền cho từng pipeline.

## 11. Checklist trước khi đưa vào CI/CD

| Điều cần xác nhận | Cách kiểm tra |
|---|---|
| POM không chứa password/token | Review `pom.xml`, Git diff và template CI |
| Đúng ID cho mirror download | `mirror.id == server.id` dành cho group đọc |
| Đúng ID cho release deploy | `distributionManagement.repository.id == server.id` |
| Đúng ID cho snapshot deploy | `distributionManagement.snapshotRepository.id == server.id` |
| URL publish là hosted | Không dùng URL group/proxy để upload |
| Runner nạp đúng settings | Đường `-s`, user HOME, effective settings |
| Secret an toàn | Secret manager, access scope, masking, rotation |
| Maven version được ghi rõ | `mvn -version`; đối chiếu `repositoryOrigins` khi ≥ 3.10 |
| Nexus có đúng privileges | User read cho group; user publish cho hosted |
| End-to-end test có bằng chứng | Resolve trong môi trường sạch, publish bản lab mới, tải lại |
| Log được kiểm soát | Không lộ token, password, effective settings có secrets |

## 12. Câu hỏi tự kiểm tra

1. Maven dùng mirror `nexus-public` cho repository gốc `central`. `server.id` nào được dùng? **`nexus-public`**, vì đó là ID của mirror đã được chọn.
2. POM khai báo publish release với `<id>releases-prod</id>`, Nexus repository thật tên `maven-releases`. ID trong settings là gì? **`releases-prod`**; ID Maven không cần trùng tên kho Nexus.
3. Vì sao `mvn install` không cần server publish? Nó ghi vào **local Maven repository**; `mvn deploy` mới dùng `distributionManagement` để ghi remote.
4. Vì sao `mvn deploy` vẫn 401 dù server ID đúng sau nâng cấp Maven 3.10? Có thể **origin của URL deploy không nằm trong phạm vi được phép**; kiểm tra warning và `repositoryOrigins`.
5. Có nên cấp tài khoản Nexus admin cho job CI publish? **Không**; cấp quyền tối thiểu cho hosted đích.
6. Tại sao không lưu token trong POM? POM có thể bị commit/phân phối; secret nên nằm trong cấu hình người dùng hoặc CI secret store.
7. Maven tải dependency được nhưng publish release 403. Có cần sửa mirror không? Không nhất thiết; kiểm tra quyền publisher, hosted đích, URL và deployment policy.
8. Maven 3 sử dụng mã hóa password trong settings có thay thế secret vault không? **Không**; tài liệu Maven 3 mô tả mức che giấu, vẫn phải bảo vệ file và secret.

## Tài liệu tham khảo chính thức

- [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): `servers`, ID, `mirrors`, interpolation và credential origin.
- [Apache Maven – Guide to Mirror Settings](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `external:*`, ID của mirror.
- [Apache Maven – Deployment and Security Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html): khai báo bảo mật khi deploy.
- [Apache Maven – Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html): giới hạn cơ chế mã hóa và `settings-security.xml`.
- [Apache Maven – Password Encryption (Maven 4)](https://maven.apache.org/guides/mini/guide-encryption-4.html): `mvnenc` và `settings-security4.xml`.
- [Apache Maven Help Plugin – effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): nạp cấu hình và chế độ che password mặc định.
- [Apache Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): `deploy-file` và `repositoryId`.
- [Sonatype Nexus Repository – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): cấu hình mirror, `distributionManagement` và `settings.xml` với Nexus.
- [Sonatype Support – Maven 3.10 credentials not used on deploy (2026)](https://support.sonatype.com/hc/en-us/articles/56412784401043-Apache-Maven-3-10-Not-using-credentials-of-server-during-deploys-leading-to-401-server-response): lỗi `401` do credential origin và cách khai báo `repositoryOrigins`.

*Toàn bộ hostname, đường dẫn, GAV, người dùng và biến môi trường trong ví dụ đều mang tính minh họa. Khi triển khai thật, hãy dùng đúng phiên bản Maven/Nexus, chính sách RBAC của tổ chức và secret manager của môi trường CI/CD.*
