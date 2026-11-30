# Cấu hình mirror trong settings.xml để tải qua Nexus

> **Chương:** Maven client. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý và phân phối artifact qua hosted/proxy/group repository, tích hợp Maven, npm, Docker, CI/CD, kiểm soát quyền, lưu trữ và xử lý sự cố.

## 1. Bài toán và mục tiêu học tập

Một doanh nghiệp có hàng chục dịch vụ Java. Các dịch vụ dùng thư viện nội bộ `com.acme:pricing-core:1.4.2` và dependency từ Maven Central. Nếu mỗi laptop hoặc runner CI truy cập trực tiếp nhiều repository trên Internet, công ty sẽ khó kiểm soát nguồn tải, caching, quyền truy cập và khả năng tái lập build khi upstream gặp sự cố.

**Mục tiêu:** sử dụng **Maven mirror** trong `settings.xml` để các yêu cầu tải dependency và build plugin đi qua một endpoint đọc của **Sonatype Nexus Repository**. Nexus phục vụ thư viện nội bộ từ hosted repository và cache thư viện công cộng qua proxy repository, sau đó gom các nguồn trong một Maven group repository. Maven client chỉ cần cấu hình địa chỉ group và thông tin xác thực nếu cần.

Sau bài học, người học cần:

1. Xác định đúng `settings.xml` được Maven sử dụng và vị trí cấu hình `<mirrors>`.
2. Hiểu `id`, `url`, `mirrorOf`, pattern `central`, `*`, `external:*` và ngoại lệ.
3. Gắn tài khoản đọc với **ID của mirror** qua `<servers>` mà không nhúng token vào source code.
4. Kiểm tra resolution của dependency thông thường, snapshot và Maven plugin.
5. Phân biệt mirror để **tải** với `distributionManagement` để **publish**, xử lý lỗi 401/403/404, TLS và cache.

Các tên như `nexus.example.internal` và `com.acme` chỉ là ví dụ; thay bằng domain, repository và tài khoản thực tế. Tất cả endpoint minh họa dùng HTTPS.

## 2. Maven tìm dependency ở đâu khi có Nexus?

Maven đọc dependency từ `pom.xml`, POM cha và dependency bắc cầu; đồng thời xem các repository trong cấu hình Maven, profile và Super POM. Maven có danh sách repository dành cho **dependency** và danh sách `pluginRepositories` dành cho **plugin**. Mirror thay **đích truy xuất** của repository gốc theo quy tắc khai báo trong `settings.xml`.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Maven client | Phân giải dependency/plugin và cache cục bộ | `mvn -B verify`, `~/.m2/repository` |
| Maven mirror | Chuyển các request tới URL thay thế | `mirrorOf=external:*` |
| Nexus hosted | Lưu artifact do tổ chức phát hành | `maven-releases`, `maven-snapshots` |
| Nexus proxy | Cache và lấy artifact từ upstream được phép | `maven-central-proxy` |
| Nexus group | Endpoint đọc hợp nhất hosted/proxy cùng định dạng | `maven-public` |

```mermaid
flowchart LR
    A["pom.xml + plugin resolution"] --> M["Maven chọn repository"]
    M --> F["settings.xml: mirrorOf"]
    F --> G["Nexus maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> S["maven-snapshots (hosted, nếu cần)"]
    G --> P["maven-central-proxy (proxy/cache)"]
    P --> U["Maven Central (upstream)"]
```

Trước khi cấu hình client, người vận hành phải xác nhận trong Nexus có `maven-public` chứa ít nhất `maven-releases` và `maven-central-proxy`. Nếu dự án cần snapshot, thêm `maven-snapshots` khi chính sách cho phép. Nếu có dependency vendor nằm ngoài Maven Central, cấu hình thêm proxy phù hợp và cho vào group (hoặc dùng ngoại lệ mirror có kiểm soát).

**Mirror không tự làm Nexus có đủ dữ liệu.** Khi group thiếu nguồn upstream, Maven vẫn có thể nhận lỗi `404`. Group Maven cũng không gộp npm hoặc Docker vì mỗi format dùng giao thức riêng.

## 3. Vị trí và độ ưu tiên của settings.xml

| Tệp | Đường dẫn phổ biến | Phạm vi |
| --- | --- | --- |
| User settings | Linux/macOS: `~/.m2/settings.xml`; Windows: `%USERPROFILE%\.m2\settings.xml` | User đang chạy Maven |
| Global settings | `${maven.home}/conf/settings.xml` | Bản cài Maven trên máy |
| User settings chỉ định khi chạy | `mvn -s /path/to/settings.xml ...` | Lần chạy hiện tại |
| Global settings chỉ định khi chạy | `mvn -gs /path/to/global-settings.xml ...` | Lần chạy hiện tại |

Maven gộp global và user settings, với **user settings ưu tiên hơn** khi cấu hình trùng. Đối với runner CI, `HOME` có thể khác laptop developer; nên dùng `-s` để chỉ định chính xác settings được cấp cho job. Maven 4 còn có project settings trong `.mvn/settings.xml` nhưng giới hạn các mục cá nhân/credential; không đưa thông tin đăng nhập vào file theo dự án.

Sử dụng `mvn -version` để xác định phiên bản Maven/JVM trước khi giải thích hành vi. Bản Maven có thể có thay đổi về chính sách HTTP và cơ chế bảo vệ credential.

## 4. Cấu hình mirror tối thiểu, đầy đủ

Ví dụ sau là **toàn bộ file `settings.xml` hợp lệ** nếu Nexus cho phép đọc anonymous. Khi cần đăng nhập, sử dụng biến thể ở phần 5:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <name>Company Nexus Maven Group</name>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

- `<id>nexus-maven-public</id>` là **ID mirror**; phải duy nhất và thường được dùng để tra credential trong `<servers>`.
- `<url>` là endpoint **Maven group** có thật trong Nexus, không phải link tới giao diện quản trị hoặc REST API.
- `<mirrorOf>external:*</mirrorOf>` bảo Maven dùng mirror này thay cho repository bên ngoài, ngoại trừ các repository local kiểu `file:` hoặc `localhost`.
- `<name>` giúp nhận diện; không tham gia thuật toán phân giải.

### 4.1. Hiểu các biểu thức mirrorOf

| `mirrorOf` | Repository được thay thế | Khi dùng |
| --- | --- | --- |
| `central` | Repository có **ID chính xác** là `central` | Chỉ chuyển Maven Central; repository khác vẫn có thể truy cập trực tiếp |
| `*` | Tất cả repository mà Maven đang phân giải | Khi muốn mọi yêu cầu qua một group đủ nguồn, kể cả repository local |
| `external:*` | Mọi repository ngoại trừ `file:` và localhost | Phổ biến để duy trì repository phục vụ integration test |
| `external:http:*` | Repository HTTP bên ngoài localhost | Chủ yếu dùng để định tuyến/chặn HTTP, **không bắt mọi HTTPS** |
| `*,!my-local-repo` | Mọi repository trừ ID `my-local-repo` | Cần một ngoại lệ rõ ràng |
| `central,vendor-public` | Hai repository có ID liệt kê | Chỉ mirror nhóm ID đã xác định |

**Quan trọng:** `mirrorOf` so với **repository ID**, không so hostname hay URL. Vì vậy `mirrorOf=central` không có nghĩa là “mirror mọi repository trên Internet”. Khi POM/parent POM khai báo thêm ID `vendor-repository`, Maven sẽ không chuyển repository đó sang Nexus trừ khi pattern khớp.

Không để khoảng trắng tùy tiện trong danh sách phân cách bằng dấu phẩy: dùng `*,!my-local-repo`; cách viết `!my-local-repo, *` có thể không match như mong muốn.

### 4.2. Nhiều mirror không phải danh sách fallback

Maven chọn **một mirror phù hợp cho mỗi repository**: ưu tiên `mirrorOf` khớp chính xác repository ID, sau đó chọn mirror đầu tiên khớp biểu thức wildcard/loại trừ. Nó không coi các mirror như các endpoint để tự động thử lần lượt khi server đầu lỗi.

Ví dụ chỉ cho repository vendor được đi qua proxy riêng:

```xml
<mirrors>
  <mirror>
    <id>nexus-vendor</id>
    <url>https://nexus.example.internal/repository/vendor-proxy/</url>
    <mirrorOf>vendor-special</mirrorOf>
  </mirror>
  <mirror>
    <id>nexus-maven-public</id>
    <url>https://nexus.example.internal/repository/maven-public/</url>
    <mirrorOf>external:*,!vendor-special</mirrorOf>
  </mirror>
</mirrors>
```

Repository ID `vendor-special` đi tới `nexus-vendor`, các repository bên ngoài còn lại đi tới `nexus-maven-public`. Ưu tiên cấu hình nhiều nguồn ở **Nexus group** thay vì bổ sung vô số mirror trên từng client.

## 5. Xác thực: server.id phải khớp với mirror.id

Nếu Nexus yêu cầu đăng nhập để tải dependency, cấu hình `<servers>`. Đây là ví dụ **file hoàn chỉnh** với credential được CI cấp qua biến môi trường:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <name>Company Maven Group</name>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Maven nội suy environment bằng `${env.NAME}`. CI phải thực sự cấp `NEXUS_READ_USER` và `NEXUS_READ_TOKEN` từ secret manager. Không commit mật khẩu, token thật hoặc user settings có secret vào Git, cũng không in credential vào log.

| Định danh | Ví dụ | Chức năng |
| --- | --- | --- |
| ID repository gốc | `central` | `mirrorOf` so khớp ID này |
| ID mirror | `nexus-maven-public` | Được Maven chọn làm đích tải |
| `server.id` | `nexus-maven-public` | **Phải khớp mirror ID** khi truy cập mirror có auth |
| Tên Nexus repository | `maven-public` | Nằm trong URL; không bắt buộc trùng mirror ID |
| ID để publish | `nexus-maven-releases-publish` | Phải khớp `distributionManagement.repository.id` cho deploy |

Với Maven 3.x, dùng `<server><id>` trùng `<mirror><id>` khi tải qua mirror; đặt `server.id=central` sẽ **không** tự gửi credential đến mirror có ID `nexus-maven-public`. Các Maven đời mới bổ sung kiểm soát origin gửi credential, nhưng ID vẫn là cơ sở cấu hình cần kiểm chứng.

Tài khoản đọc nên chỉ có quyền read/browse cần thiết trên group/repository tương ứng. Tài khoản publish phải riêng và chỉ có quyền add/edit ở hosted theo định dạng. Không cấp tài khoản `admin` cho tất cả pipeline để giải quyết lỗi quyền.

### Khi doanh nghiệp có HTTP forward proxy

`<proxies>` trong Maven settings dùng để cấu hình **forward proxy mạng của Maven client**, khác với **Nexus proxy repository** cache artifact. Nếu máy CI phải đi qua corporate forward proxy, kiểm tra `nonProxyHosts`/quy tắc bypass cho Nexus nội bộ và chứng chỉ TLS. Không cấu hình `<proxies>` trỏ vào URL `/repository/maven-public/`: đây là Maven artifact repository, không phải forward proxy.

## 6. Snapshot, release và Maven plugin

### 6.1. Mirror không bật snapshot tự động

`mirrorOf=external:*` chỉ thay đổi endpoint dùng để tải; nó không tự thêm repository snapshot vào Nexus group hoặc bật `<snapshots><enabled>true</enabled></snapshots>` trong các repository mà Maven xem xét.

Muốn consumer dùng `com.acme:pricing-core:1.5.0-SNAPSHOT`, phải có:

1. Hosted `maven-snapshots` lưu bản SNAPSHOT, áp dụng version policy phù hợp.
2. Group `maven-public` chứa `maven-snapshots` nếu đó là endpoint đọc của consumer.
3. Cấu hình Maven cho phép tìm snapshot ở repository thích hợp, ví dụ thông qua active profile ở settings hoặc POM theo chính sách.
4. Quyền read và credential phù hợp; nếu plugin là snapshot thì kiểm tra `pluginRepositories` riêng.

Ví dụ đoạn profile **bổ sung vào bên trong root `<settings>`** để bật snapshot khi tổ chức cho phép:

```xml
<profiles>
  <profile>
    <id>allow-company-snapshots</id>
    <repositories>
      <repository>
        <id>company-snapshots</id>
        <url>https://nexus.example.internal/repository/maven-public/</url>
        <releases><enabled>true</enabled></releases>
        <snapshots><enabled>true</enabled></snapshots>
      </repository>
    </repositories>
  </profile>
</profiles>
<activeProfiles>
  <activeProfile>allow-company-snapshots</activeProfile>
</activeProfiles>
```

Nếu mirror `external:*` còn hoạt động, Maven vẫn có thể mirror repository ID `company-snapshots` đến cùng URL `maven-public`. Ý nghĩa chính của profile là **cho Maven biết snapshot được phép phân giải**; nguồn thực tế ở Nexus phải sẵn sàng. Chỉ bật ở môi trường/workflow cần snapshot, tránh kéo bản chưa ổn định vào release production.

### 6.2. Dependency của plugin cũng phải tải được

Maven phân giải `maven-compiler-plugin`, `maven-surefire-plugin`, `maven-deploy-plugin` và dependency của chúng. Plugin resolution sử dụng danh sách **plugin repositories**, khác với repository thông thường; wildcard mirror thường được áp dụng cho cả hai.

Nếu một plugin chỉ có ở repository vendor chưa được thêm vào Nexus group, build có thể lỗi ở `compile` hoặc `test` dù tải dependency chính thành công. Khi làm PoC, thử độc lập: artifact Maven public, release nội bộ, snapshot (nếu có), plugin công cộng và plugin nội bộ/vendored. Đừng “sửa” bằng cách thêm URL tải Internet trực tiếp vào POM nếu mục tiêu là kiểm soát tập trung.

## 7. Kiểm chứng Maven thực sự đi qua Nexus

### 7.1. Kiểm tra cấu hình và chạy với local cache riêng

Chạy bằng **đúng OS user** của developer hoặc runner CI:

```bash
mvn -version

# Kiểm tra effective settings; rà soát dữ liệu nhạy cảm trước khi chia sẻ log.
mvn -B -s ./ci-settings.xml help:effective-settings

# Chạy trên Linux với local Maven cache riêng để tránh cache cũ che lỗi.
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/nexus-maven-verify \
  dependency:resolve

# Thử build thật, bao gồm plugin resolution.
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/nexus-maven-verify \
  verify
```

`/tmp/nexus-maven-verify` là đường dẫn ví dụ cho lab Linux; trên Windows dùng thư mục lab có quyền ghi. Bản thân `help:effective-settings` cũng là plugin và có thể cần được tải qua mirror lần đầu. Không chia sẻ nguyên xi effective settings hoặc `-X` debug log khi có secret; cần lọc/masking và giữ log nội bộ theo chính sách.

Thông báo Maven có thể giống:

```text
Using mirror nexus-maven-public
  (https://nexus.example.internal/repository/maven-public/)
  for central (https://repo.maven.apache.org/maven2/).
```

Định dạng log và verbosity phụ thuộc Maven version. Để xác minh chắc hơn, đối chiếu request log ở Nexus, thành phần được cache tại proxy và mạng từ runner. **Build thành công với cache cũ trong `~/.m2/repository` không chứng minh request đã đi qua Nexus.** Không cần xóa cache Maven dùng chung; dùng thư mục cache riêng để thử.

### 7.2. Hiểu cache và chế độ offline

Maven có **local cache** trên client (`~/.m2/repository` hoặc đường dẫn `maven.repo.local`); Nexus proxy có **cache server-side**. Hai cache độc lập:

- Maven local cache có đủ dependency/plugin thì có thể build mà không liên lạc Nexus.
- Nexus có artifact trong proxy cache thì có thể trả khi upstream tạm mất kết nối, tùy chính sách và trạng thái metadata.
- Artifact chưa cache, metadata mới hoặc policy hết hạn có thể cần upstream.

`mvn -U` yêu cầu kiểm tra cập nhật snapshot và cached failures theo hành vi của Maven; lệnh này không giải quyết sai mirror URL, TLS hay RBAC. `mvn -o verify` sử dụng local Maven cache của client; thành công offline không chứng minh server Nexus đã cache toàn bộ dependencies. Trong quá trình thử, ghi rõ bạn đang kiểm tra **cache ở tầng nào**.

## 8. Mirror dùng để tải; publish dùng distributionManagement

Nhóm phát triển phát hành `pricing-core:1.4.2` vào **Maven hosted**. Trong `pom.xml` của producer:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases-publish</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots-publish</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Trong `<servers>` của settings dùng cho producer, khai báo **credential ghi** theo `id` của đích deploy:

```xml
<server>
  <id>nexus-maven-releases-publish</id>
  <username>${env.NEXUS_PUBLISH_USER}</username>
  <password>${env.NEXUS_PUBLISH_TOKEN}</password>
</server>
```

Đoạn `<server>` này phải nằm bên trong `<servers>`, có thể cùng file với credential đọc nếu pipeline cần cả hai. `mvn -B deploy` sử dụng `distributionManagement` để ghi vào **hosted**, còn mirror được dùng khi Maven resolve dependency/plugin. **Không hiểu `mirrorOf=*` là “maven deploy sẽ publish vào maven-public group”.** Tách tài khoản read và publisher theo nguyên tắc quyền tối thiểu.

## 9. Đưa mirror vào pipeline CI/CD

Một job chạy Maven cần settings được quản lý tập trung, đường mạng đến Nexus và secret được inject an toàn. Ví dụ lệnh:

```bash
# Runner nhận ci-settings.xml từ cấu hình được quản lý;
# NEXUS_READ_USER/NEXUS_READ_TOKEN do CI secret manager cấp.
mvn -B -ntp \
  -s /workspace/ci-settings.xml \
  -Dmaven.repo.local=/workspace/.m2-cache \
  clean verify
```

Ở đây `-B` tắt tương tác, `-ntp` giảm log progress và `-s` chỉ định đúng settings. Đường dẫn `/workspace` là ví dụ cho Linux CI, không phải quy định. Maven cache dùng chung có thể khiến build nhanh nhưng cũng che giấu lỗi cấu hình; trong PoC nên thử runner mới/cache mới ít nhất một lần. Không chạy các test bằng cách xóa `~/.m2` của mọi user.

Các nguyên tắc cần giữ:

1. **HTTPS và CA:** JVM phải tin CA của Nexus; cấu hình truststore đúng thay vì bỏ xác minh SSL.
2. **Secret:** token được cấp bởi CI vault/secret manager, không in trong console hoặc lưu mã nguồn.
3. **RBAC:** consumer đọc group, publisher ghi hosted đúng phạm vi, administrator có tài khoản riêng.
4. **Nguồn dependency:** group chứa đúng các upstream được phê duyệt; không cấu hình fallback trực tiếp Internet để vượt policy.
5. **Tái lập:** hạn chế dynamic versions; ghi version, commit, checksum, build ID, plugin version khi cần kiểm toán.
6. **Quan sát:** theo dõi 401/403/404, thời gian build, traffic/cache hit, lỗi upstream và dung lượng Nexus.

## 10. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và sửa |
| --- | --- | --- |
| Maven vẫn tải trực tiếp từ Internet | Sai settings user, `-s` không được truyền, `mirrorOf=central` bỏ sót repo khác | Kiểm tra Maven config thực tế, mirror ID/matching, log và request đến Nexus |
| `401 Unauthorized` | Token không được cấp hoặc `server.id` không trùng **mirror ID** | Kiểm tra `<mirror><id>` và `<server><id>`, secret injection và auth realm |
| `403 Forbidden` | Có xác thực nhưng thiếu quyền read | Kiểm tra role/quyền repository-view ở group và phạm vi artifact |
| `404 Not Found` cho artifact nội bộ | Sai tọa độ/version, hosted chưa được thêm vào group hoặc chưa publish | Kiểm tra `pom.xml`, Nexus Browse, group members, release policy |
| `404` hoặc metadata public không cập nhật | Proxy URL/upstream sai, negative cache hoặc TTL | Kiểm tra proxy config, logs/upstream và invalidate cache đúng mục tiêu |
| SNAPSHOT không tải được | Maven chưa cho phép snapshot, group không có hosted snapshot | Kiểm tra profile `snapshots.enabled` và cấu hình member |
| Plugin lỗi dù dependency bình thường | Thiếu plugin repository/proxy, plugin artifact chưa cache | Kiểm tra `pluginRepositories`, mirror, group và chạy `verify` với cache sạch |
| `PKIX path building failed` | JVM không tin CA, chain thiếu hoặc hostname không khớp | Kiểm tra TLS certificate/SAN/truststore; không tắt SSL verification |
| `Blocked mirror for repositories` | HTTP blocker của Maven hoặc mirror `blocked` | Đổi endpoint sang HTTPS, kiểm tra effective settings và policy HTTP |
| Timeout hoặc DNS lỗi | Runner không tới Nexus, reverse proxy, firewall, DNS sai | Thử DNS/TLS/connectivity từ chính runner |
| Build vẫn thành công khi Nexus lỗi | Tất cả artifact/plugin đã nằm trong local cache | Thử cache riêng mới, đối chiếu request log của Nexus |
| `mvn -U` vẫn lỗi | Lỗi URL, permission, TLS hoặc group, không phải stale metadata | Sửa nguyên nhân; `-U` không thay thế cấu hình hợp lệ |

Điều tra theo thứ tự **Maven settings → mạng/TLS client → Nexus auth/RBAC → group members/proxy/hosted → cache và blob store**. Tránh chữa lỗi bằng cách cấp quyền admin cho CI, bật anonymous read toàn hệ thống, vô hiệu hóa HTTPS hoặc xóa thủ công toàn bộ cache/blob.

## 11. Bài thực hành có tiêu chí nghiệm thu

**Bối cảnh lab:** Nexus đã có `maven-public` chứa `maven-releases` và `maven-central-proxy`, một thư viện nội bộ `com.acme:pricing-core:1.4.2` đã publish, một dự án Maven phụ thuộc vào thư viện nội bộ lẫn thư viện public, một tài khoản `ci-reader` chỉ đọc group.

**Thực hiện theo thứ tự:**

1. Xác định Maven version, `settings.xml` dùng thật, URL group, members và quyền read.
2. Viết `settings.xml` dùng `mirrorOf=external:*`, `id=nexus-maven-public` và `server.id` trùng mirror ID nếu cần auth.
3. Chạy `help:effective-settings` với đầu ra được kiểm soát; đối chiếu mirror ID/URL.
4. Chạy `dependency:resolve` với cache trống, xác nhận dependency nội bộ và public đi qua Nexus.
5. Chạy `verify` để tải plugin và plugin dependency; xác minh luồng qua request logs.
6. Thử `mirrorOf=central` rồi so với `external:*` ở dự án có repository vendor; ghi lại nguồn nào không bị mirror.
7. Nếu tổ chức dùng snapshot, cấu hình profile cho phép snapshot và thêm hosted vào group, sau đó thử artifact snapshot.
8. Kiểm tra consumer không thể publish vào hosted bằng credential đọc; lưu log đã loại bỏ token.

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| `MAV-01` | Maven đọc đúng settings được chỉ định | `mvn -version`, effective settings được kiểm tra |
| `MAV-02` | Mirror pattern, URL, ID đúng | `<mirrors>` và log chọn mirror |
| `MAV-03` | Credential dùng mirror ID và chỉ có quyền read | `<servers>`, RBAC, log auth đã lọc |
| `MAV-04` | Dependency nội bộ và public tải qua Nexus | Runner cache mới, log Nexus, checksum |
| `MAV-05` | Build plugin phân giải thành công | `mvn verify` hoàn tất |
| `MAV-06` | Tách được tải với publish | Credential đọc không deploy được lên hosted |
| `MAV-07` | Snapshot hoạt động đúng nếu cần | Policy/profile/group member và kết quả build |
| `MAV-08` | Có kết quả quan sát và hướng xử lý sự cố | Log, bảng kiểm và kết luận ngắn |

**Câu hỏi tự kiểm tra:** Vì sao `mirrorOf=central` chưa chắc chặn mọi tải trực tiếp ra Internet? `<server><id>` phải khớp `central` hay `nexus-maven-public` khi tải qua mirror? Mirror có làm `mvn deploy` ghi vào group không? Vì sao build thành công với local cache cũ không chứng minh đã đi qua Nexus? Tại sao snapshot vừa cần cấu hình Maven vừa cần group chứa hosted?

Người học đạt yêu cầu khi từ một local cache mới có thể **tải thư viện nội bộ, phụ thuộc công cộng và plugin qua Nexus**, đồng thời chứng minh quyền read, routing và tài liệu cấu hình đúng.

## 12. Tài liệu tham khảo chính thức

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): pattern `mirrorOf`, loại trừ và thứ tự chọn mirror.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): vị trí user/global settings, credential, mirrors, profiles.
- [Apache Maven — Settings Descriptor](https://maven.apache.org/ref/3-LATEST/maven-settings/settings.html): schema và thuộc tính của các thẻ cấu hình.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): tích hợp Maven với Nexus, mirror, hosted/proxy/group và deploy.
- [Sonatype Support — Repository: Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures): lỗi tải dependency, release/snapshot, repository configuration.
