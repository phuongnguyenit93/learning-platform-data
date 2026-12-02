# Tạo Maven hosted dành cho release trong Sonatype Nexus Repository

> **Chương:** Kho Maven  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Phạm vi:** Tạo và vận hành repository Maven 2 loại **hosted** dành riêng cho bản phát hành ổn định trên Sonatype Nexus Repository 3; liên hệ với Maven/Gradle, hosted/proxy/group, phân quyền CI/CD, lưu giữ artifact, sao lưu và xử lý sự cố.  
> **Ngữ cảnh thực hành:** Host `nexus.example.internal` và tên repository trong ví dụ là giả định. Mốc tham khảo: 30/11/2026; luôn kiểm tra phiên bản, edition và API của Nexus đang dùng.

## 1. Mục tiêu và kết quả mong đợi

Sau bài học, người học có thể:

1. Giải thích tại sao **release artifact** phải được lưu trong Maven **hosted** với cấu hình chống ghi đè.
2. Kiểm tra repository mặc định có thể sử dụng lại và xác định khi nào cần một hosted repo mới.
3. Tạo repo qua Nexus One UI hoặc Classic UI, chọn đúng **Format, Type, Blob Store, Version Policy, Layout Policy và Deployment Policy**.
4. Tạo role publisher/reader theo nguyên tắc quyền tối thiểu, tích hợp Maven/Gradle và kiểm chứng luồng publish → resolve/download.
5. Tính đến dung lượng, chính sách lưu giữ, backup/restore và giải quyết các lỗi HTTP, quyền, version collision thường gặp.

**Kết quả thực hành:** một repository Maven hosted cấu hình **Release + Strict + Disable redeploy**, URL publish đã xác minh, publisher CI chỉ có quyền cần thiết và artifact test có thể tải lại bằng tài khoản đọc.

## 2. Maven release hosted nằm ở đâu trong kiến trúc?

Sonatype Nexus Repository quản lý artifact trong chuỗi build và phát hành. Với hệ Java, các sản phẩm build có thể là JAR, WAR, POM, ZIP; mỗi release được nhận diện theo tọa độ **GAV**:

```text
groupId    = com.acme.billing
artifactId = billing-client
version    = 1.4.2
packaging  = jar
```

Maven chuyển tọa độ thành đường dẫn trong repository:

```text
com/acme/billing/billing-client/
├── maven-metadata.xml
└── 1.4.2/
    ├── billing-client-1.4.2.jar
    ├── billing-client-1.4.2.pom
    ├── billing-client-1.4.2-sources.jar   (nếu tạo source JAR)
    └── ... checksum, signature và asset khác nếu có
```

**Một Maven component** gắn với tọa độ GAV/version, có thể bao gồm nhiều asset/file. Dung lượng dự trù nên dựa trên **tổng bytes các asset** và retention, không lấy số component nhân kích thước một JAR.

### 2.1. Phân vai hosted, proxy và group

| Type | Ví dụ | Làm gì? | Maven deploy tới đây? |
|---|---|---|---|
| **Hosted (Release)** | `maven-releases-team` | Lưu release nội bộ do CI phát hành | **Có**, khi version/role hợp lệ |
| **Hosted (Snapshot)** | `maven-snapshots` | Lưu version phát triển có hậu tố `-SNAPSHOT` | Không dành cho release |
| **Proxy** | `maven-central` | Cache Maven Central/upstream | **Không** |
| **Group** | `maven-public` | Cung cấp URL đọc hợp nhất từ hosted và proxy | **Không**; Maven group không phải publish target |

```mermaid
flowchart LR
  CI["CI release pipeline"] -->|"mvn deploy / Gradle publish"| H["maven-releases-team\nhosted · release"]
  B["Build / Developer / CD"] -->|"GET dependencies"| G["maven-public\ngroup"]
  G --> H
  G --> S["maven-snapshots\nhosted"]
  G --> P["maven-central\nproxy"]
  P --> C["Maven Central"]
```

**Dấu hiệu chọn đúng:** client **publish vào hosted**, còn client **resolve qua group** nếu hosted được bổ sung vào group. Group không tạo bản sao thứ hai của tất cả artifact member, nhưng thứ tự member có thể ảnh hưởng kết quả khi một tọa độ trùng nhau ở nhiều nguồn.

### 2.2. Khi nào không cần tạo repo mới?

Một cài đặt Nexus một node thông thường có sẵn `maven-releases` (hosted, Release) và `maven-snapshots` (hosted, Snapshot). Nếu repo release hiện hữu có blob store, permission, retention và owner phù hợp, nên **sử dụng lại**. Tạo `maven-releases-team` mới khi cần phân tách namespace, quyền publish, thời hạn lưu giữ, dữ liệu backup hoặc nhóm vận hành.

Với triển khai HA khởi tạo mới, repository và blob store mặc định có thể không được tạo tự động. Do đó phải xem **danh sách thực tế trên instance** thay vì dựa vào tên mặc định trong tài liệu.

## 3. Chuẩn bị trước khi tạo

| Đầu vào | Điều phải xác minh |
|---|---|
| Nexus URL | Hostname/HTTPS, certificate, reverse proxy và môi trường đúng (dev/staging/prod) |
| Edition/version | Nexus Repository 3; giao diện và định dạng API phù hợp phiên bản |
| Admin role | Quyền tạo repository, thường là `nx-repository-admin-*-*-add`, và quyền đọc thông tin |
| Tên mới | `maven-releases-team` chưa tồn tại, mô tả rõ owner |
| Blob store | Đã tồn tại, đủ capacity/IOPS, backup và phục hồi có kiểm thử |
| GAV namespace | Ví dụ `com.acme.billing.*`; quy định version release |
| Publisher | Service account CI có secret và role riêng, không sử dụng `admin` |
| Consumer | Dev/CI/CD có role đọc tại group hoặc hosted phù hợp |
| Retention | Xác nhận release đang chạy, rollback, yêu cầu kiểm toán và cleanup |
| Kịch bản thử | Project/version test không trùng; không dùng release production để kiểm tra ghi đè |

Tên repository trở thành một phần URL; khi chọn `maven-releases-team`, URL Maven HTTP thường là:

```text
https://nexus.example.internal/repository/maven-releases-team/
```

**Tên repo và groupId là hai thứ độc lập:** `com.acme.billing` không tự tạo quyền từ tên `maven-releases-team`. Nếu nhiều đội dùng chung repo, cần thiết kế phân quyền theo team và namespace/content selector.

## 4. Cấu hình chuẩn cho Maven hosted release

| Cấu hình | Giá trị khuyến nghị | Ý nghĩa |
|---|---|---|
| **Format / Type** | `maven2` / `hosted` | Đúng Maven repository được Nexus quản lý |
| **Name** | `maven-releases-team` | Duy nhất trong instance |
| **Online** | Enabled | Cho phép client kết nối theo quyền |
| **Storage → Blob Store** | Blob store đã duyệt, ví dụ `default` trong lab | Lưu các binary; phải có kế hoạch capacity/backup |
| **Strict Content Type Validation** | Enabled nếu bộ artifact phù hợp | Kiểm tra MIME theo format, không phải malware scanning |
| **Version Policy** | **Release** | Nhận version release; chặn `-SNAPSHOT` |
| **Layout Policy** | **Strict** | Buộc tên/path đúng cấu trúc Maven chuẩn |
| **Deployment Policy** | **Disable redeploy** | Không cho triển khai lại component/asset đã tồn tại |
| **Content Disposition** | `Inline` hoặc theo quy tắc tổ chức | Cách trình duyệt xử lý nội dung tải về |
| **Cleanup Policies** | Chưa gắn cho repo mới nếu chưa có retention được duyệt | Tránh xóa nhầm release phục vụ rollback |

**Release không đồng nghĩa bất biến nếu chỉ chọn Version Policy.** Hai thiết lập có vai trò riêng:

- **Version Policy = Release:** kiểm soát loại version. `1.4.2` phù hợp; `1.5.0-SNAPSHOT` thuộc hosted snapshot.
- **Deployment Policy = Disable redeploy:** kiểm soát overwrite. Một release cùng version không được ghi lại bằng dữ liệu khác.

Sonatype nêu **Disable redeploy** là giá trị deployment policy mặc định. Các tùy chọn khác là **Allow redeploy** (cho phép overwrite) và **Read-only** (không nhận deploy). Trong quy trình phát hành, **Disable redeploy** phù hợp nguyên tắc artifact không thay đổi sau publish. Dù vậy, admin vẫn có thể thay đổi policy hoặc xóa component nếu có quyền; cần kết hợp audit, quyền tối thiểu và backup.

**Layout Policy = Strict** liên quan **quy ước đường dẫn/tên Maven**, khác **Strict Content Type Validation** kiểm MIME file. Không tắt cả hai chỉ vì một artifact bị từ chối; phải kiểm tra nguyên nhân ở plugin/package.

## 5. Các bước tạo qua giao diện Nexus Repository

Giao diện Sonatype có thể khác giữa **Nexus One UI** và **Classic UI**; phần thiết lập tương ứng đều mô tả ở [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html).

### 5.1. Nexus One UI

1. Đăng nhập bằng tài khoản quản trị repo, mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn **Format: Maven** (API dùng tên `maven2`) và **Type: Hosted**.
4. Nhập **Name: maven-releases-team**, bật **Online**.
5. Chọn Blob Store đã được chuẩn bị.
6. Chọn **Version Policy: Release** và **Layout Policy: Strict**.
7. Đặt **Deployment Policy: Disable redeploy**; xác nhận Strict Content Type Validation và Content Disposition theo chính sách.
8. Kiểm tra phần Cleanup Policy, Repository Health Check nếu có; không gắn policy xóa tự động khi chưa xác nhận.
9. Chọn **Create Repository**, sau đó mở lại repository mới để kiểm tra tên, type, URL, blob store và các field đã lưu.

### 5.2. Classic UI

1. Mở biểu tượng bánh răng **Settings → Repository → Repositories**.
2. Chọn **Create repository**.
3. Chọn recipe **maven2 (hosted)** (không chọn proxy/group).
4. Thiết lập các trường theo bảng mục 4.
5. Nhấn **Create repository**.
6. Mở chi tiết repository mới, ghi lại URL và chính sách. Browse có thể đang rỗng vì chưa có artifact nào được deploy.

**Bẫy nhận diện type:** form **hosted** không yêu cầu **Remote Storage URL**. Nếu được yêu cầu nhập upstream Maven Central, bạn đang tạo **proxy**, cần kiểm tra lại recipe.

### 5.3. Kiểm tra sau khi tạo

```text
Name:                    maven-releases-team
Format / type:           maven2 / hosted
Online:                  true
URL:                     https://nexus.example.internal/repository/maven-releases-team/
Blob Store:              <tên được phê duyệt>
Version Policy:          RELEASE
Layout Policy:           STRICT
Deployment Policy:       Disable redeploy / ALLOW_ONCE
Strict MIME Validation:  đúng chính sách
Cleanup Policies:        none hoặc retention đã duyệt
Owner / publisher role:  rõ ràng
```

Repo được tạo trong UI chưa chứng minh đã sẵn sàng cho CI. Các bước phân quyền, publish thử và đọc lại vẫn cần thực hiện.

## 6. Tạo bằng REST API để cấu hình có thể lặp lại

Nexus cung cấp endpoint:

```http
POST /service/rest/v1/repositories/maven/hosted
Content-Type: application/json
```

**Phân biệt:** tên package format trong cấu hình/privilege là `maven2` nhưng đường API cho repository Maven hosted là `/repositories/maven/hosted`. Kiểm tra Swagger/API Reference của đúng version để xác minh field.

### 6.1. Preflight GET để tránh tạo trùng

```bash
# Các biến được cấp từ cấu hình/secret store của môi trường.
# NEXUS_URL=https://nexus.example.internal, không có dấu / cuối.
# NEXUS_NETRC là file .netrc với quyền truy cập hạn chế.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories" |
jq -r '.[] | select(.name == "maven-releases-team") | [.name, .format, .type, .url] | @tsv'
```

Kết quả không có repository **chưa đủ để khẳng định** tên chưa tồn tại: danh sách có thể phụ thuộc quyền browse/read. Xác nhận bằng tài khoản có quyền quản trị. Nếu có repo cùng tên, hãy kiểm tra hiện trạng trước, không POST lại hoặc ghi đè bất ngờ.

### 6.2. JSON cấu hình minh họa

```json
{
  "name": "maven-releases-team",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "ALLOW_ONCE"
  },
  "maven": {
    "versionPolicy": "RELEASE",
    "layoutPolicy": "STRICT",
    "contentDisposition": "INLINE"
  }
}
```

Đây là payload giáo dục; các field mở rộng có thể thay đổi theo Nexus version/schema. `blobStoreName` phải là blob store thực đã tồn tại. `ALLOW_ONCE` biểu diễn **Disable redeploy**; `RELEASE` và `STRICT` phải được xem lại sau tạo.

### 6.3. Lệnh tạo, chỉ chạy trên môi trường được phép

Giả định bạn lưu JSON vào file `repo-release.json` và có credential quản trị an toàn:

```bash
# Lệnh có tác động thay đổi cấu hình, không thực hiện trên production khi chưa được duyệt.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary @repo-release.json \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted"
```

Lệnh mẫu không được bài học thực thi. Khi áp dụng thực tế, đối chiếu Swagger và quy trình change management. Không copy các giá trị placeholder như `"policyNames": ["string"]` trong ví dụ của tài liệu Sonatype thành policy thật.

Đọc lại bằng GET:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/repositories/maven/hosted/maven-releases-team" |
jq '{name, online, storage, maven, cleanup}'
```

Giá trị cần thấy: `storage.writePolicy` tương ứng `ALLOW_ONCE`, `maven.versionPolicy` là `RELEASE`, `maven.layoutPolicy` là `STRICT`. Nếu API không trả một field, đối chiếu schema và UI trước khi đánh giá sai cấu hình.

## 7. Phân quyền đọc/ghi và bảo vệ credential

Để không cấp quyền rộng cho CI/CD, tách ít nhất hai danh tính:

| Danh tính | Quyền thường cần | Không cần |
|---|---|---|
| **CI publisher** | Quyền `add` lên hosted release; `read/browse` nếu cần verify | `delete`, admin; `edit` trừ khi có tác vụ được phê duyệt |
| **Build/CD reader** | `read` và có thể `browse` qua group được chỉ định hoặc direct hosted | `add/edit/delete` |
| **Repository administrator** | `repository-admin` cho cấu hình, cấp quyền quản trị theo phạm vi | Dùng làm token CI hàng ngày |

Ví dụ pattern quyền Nexus: `nx-repository-view-maven2-maven-releases-team-add` cho publisher; `nx-repository-view-maven2-maven-releases-team-read` cho reader. Kiểm tra chính xác privilege và role trong **Security → Roles/Privileges**, vì tổ chức có thể dùng content selector.

**Lưu ý:** cấp `read` trên Maven group như `maven-public` có thể cho phép đọc các member **thông qua URL group**; đọc trực tiếp URL hosted vẫn cần quyền riêng phù hợp. Với release nội bộ, cân nhắc tắt anonymous hoặc giới hạn rõ repo có thể đọc. Không cấp `nx-admin` để khắc phục lỗi upload 403.

Maven tra credential trong `settings.xml`; file này phải được CI cấp từ secret store. Không đưa token/password vào source code, POM, command arguments bị log hoặc artifact build. Chứng chỉ HTTPS của Nexus cần hợp lệ trên runner, tránh giải pháp tắt xác thực TLS.

## 8. Kết nối Maven với hosted release

### 8.1. Khai báo đích release trong `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.billing</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.4.2</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-release-publish</id>
      <url>https://nexus.example.internal/repository/maven-releases-team/</url>
    </repository>
  </distributionManagement>
</project>
```

`distributionManagement/repository` là **địa chỉ publish release** của Maven Deploy Plugin. Project cũng xuất bản snapshot thì định nghĩa thêm `snapshotRepository` trỏ hosted snapshot riêng, không dùng hosted release để chứa `-SNAPSHOT`.

### 8.2. Đặt credentials trong `settings.xml`

Ví dụ file settings CI được render từ secret và environment variables:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publish</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`server.id = nexus-release-publish` phải khớp `distributionManagement.repository.id`, trong khi `nexus-read` khớp ID mirror. `mirrorOf=*` chuyển tải dependency qua group khi group chứa mọi nguồn được chấp thuận. **Mirror không thay đích upload** của `distributionManagement`.

### 8.3. Cách deploy từ CI

```bash
# Khi Maven project đã cấu hình POM và CI đã cấp secret.
mvn -B -ntp -s ci-settings.xml clean verify
mvn -B -ntp -s ci-settings.xml deploy
```

Phần `deploy` sẽ chạy Maven lifecycle cần thiết trước khi upload; với pipeline đã chạy `verify`, cần cân nhắc tránh chạy build/test hai lần tùy cache/chính sách, nhưng không được bỏ kiểm thử release tùy tiện.

**Không dùng group làm nơi triển khai Maven.** Nếu `mvn dependency:tree` đọc được nhưng `mvn deploy` thất bại, hãy kiểm tra `distributionManagement`, server ID/credential, privilege `add` và deployment policy. Đó là hai luồng có URL và role khác nhau.

### 8.4. Deploy file đã build sẵn trong lab

Khi cần smoke test đơn lẻ một JAR đã có, Maven Deploy Plugin hỗ trợ `deploy-file`:

```bash
# CHỈ chạy khi file JAR có thật và version test chưa tồn tại trên repo lab.
mvn -B -ntp -s ci-settings.xml \
  org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
  -Dfile=target/billing-client-0.0.1.jar \
  -DgroupId=com.acme.billing \
  -DartifactId=billing-client \
  -Dversion=0.0.1 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-release-publish \
  -Durl=https://nexus.example.internal/repository/maven-releases-team/
```

Lệnh mẫu **tạo dữ liệu** và chỉ dành cho repo test/namespace được cho phép. `-DgeneratePom=true` chỉ tạo POM đơn giản, không thay được POM thực của project có transitive dependencies, classifiers và metadata; release chính thức nên publish từ build thật. Với production, không phát hành một GAV chỉ để kiểm tra endpoint.

## 9. Kết nối Gradle Maven Publish

Gradle có thể publish JAR/POM lên Maven hosted tương tự Maven:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.billing"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-client"
        }
    }
    repositories {
        maven {
            name = "nexusRelease"
            url = uri("https://nexus.example.internal/repository/maven-releases-team/")
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").get()
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").get()
            }
        }
    }
}
```

Gradle `repositories` để tải dependencies có thể dùng group `maven-public`, còn `publishing.repositories` phải trỏ hosted. Sau khi build/test và định nghĩa đúng publication, có thể chạy `./gradlew publish` trên môi trường được phép. Gradle không tự sửa version hoặc chọn repo snapshot chỉ vì Nexus báo policy; cần tự định tuyến theo release process.

## 10. Smoke test xác nhận release publish → consume

Một repository được tạo thành công về mặt cấu hình chưa đủ để phục vụ CI/CD. Thử nghiệm trên **lab/staging** hoặc repo test được cấp quyền, sử dụng version không trùng bất kỳ release nào.

### Bước A — xác minh cấu hình, chưa ghi dữ liệu

- Đọc Name, Online, Format/Type, Blob Store, Version Policy, Layout Policy, Deployment Policy trong UI.
- Gọi GET API mục 6; ghi thời điểm/phiên bản/edition/hostname.
- Xác nhận account publisher chỉ có quyền cần thiết và reader không có quyền ghi.
- Kiểm tra dung lượng blob store và trạng thái writable của instance.

### Bước B — publish GAV thử nghiệm

Tạo một Maven project đơn giản, hoặc artifact JAR thử nghiệm hợp lệ theo quy trình, với GAV `com.acme.billing:billing-client:0.0.1` trên **repo lab**. Chạy Maven deploy/Gradle publish.

Kỳ vọng:

- CI báo publish thành công; account publisher không cần quyền admin.
- Browse repository thấy component có đúng **GAV** và các asset POM/JAR.
- Không thấy hậu tố `-SNAPSHOT`.
- Thời gian build, checksum, commit và người/tài khoản phát hành được lưu trong báo cáo.

### Bước C — đọc lại bằng tài khoản read-only

Nếu đã publish version `0.0.1`, URL file POM theo Maven path:

```text
https://nexus.example.internal/repository/maven-releases-team/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom
```

Có thể kiểm tra bằng GET:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_READ_NETRC" \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-releases-team/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom"
```

Với URL hợp lệ và component đã publish, mong đợi HTTP 200 và bytes tải > 0. Nếu repo rỗng hoặc version khác, HTTP 404 là kết quả bình thường. GET kiểm chứng được nội dung trả về hơn HEAD (chỉ headers).

### Bước D — đưa release vào đường đọc group

Nếu nhóm phát triển cần consume từ `maven-public`, xem xét thêm `maven-releases-team` vào danh sách member group:

```text
maven-public (group)
  ├── maven-releases-team (hosted)
  ├── maven-releases      (hosted, nếu còn dùng)
  ├── maven-snapshots     (hosted)
  └── maven-central       (proxy)
```

Đây là sơ đồ **minh họa**, không phải thứ tự bắt buộc trên mọi instance. Khi điều chỉnh member list, kiểm tra trùng tọa độ GAV và ưu tiên hosted/proxy, vì thay thứ tự có thể ảnh hưởng dependency mà build nhận được.

Sau khi group chứa hosted mới, lặp GET với path:

```text
https://nexus.example.internal/repository/maven-public/com/acme/billing/billing-client/0.0.1/billing-client-0.0.1.pom
```

CI/CD reader nên dùng group theo chính sách. Nếu direct hosted GET thành công mà group GET lỗi, tập trung kiểm tra member list, quyền qua group, version/path và proxy/cache, không kết luận hosted bị lỗi.

### Bước E — kiểm tra chống redeploy trong lab

Lặp lại deploy cùng GAV/asset **chỉ trên repo test được cho phép**, quan sát Nexus từ chối overwrite khi `Disable redeploy` hoạt động. Đó là kết quả đạt đối với phép thử chính sách bất biến.

Tuyệt đối không kiểm tra bằng cách cố ghi đè một release production đang phục vụ hệ thống. Nếu pipeline trùng version, hướng xử lý là xác minh artifact đã tồn tại/đã phát hành hay chưa, sửa cách sinh version hoặc áp dụng idempotent release process; không đổi policy thành Allow redeploy chỉ để cho build chạy tiếp.

## 11. Release bất biến, retention và backup

### 11.1. Vì sao cần chống redeploy?

Giả sử production chạy `billing-client:1.4.2`. Nếu cùng GAV bị ghi lại bằng binary mới, hai pipeline cùng tọa độ có thể tải hai checksum khác nhau ở hai thời điểm, khiến rollback, SBOM, audit và tái lập build không đáng tin cậy.

Bộ ba **Release + Strict + Disable redeploy** hỗ trợ phát hành nhất quán, nhưng phải kết hợp:

- Quy trình version mới khi thay đổi artifact.
- Tách quyền admin và CI publish; không cấp delete/edit không cần thiết.
- Ghi commit, pipeline/build ID, checksum/signature/provenance theo yêu cầu.
- Phân tách snapshot và release.
- Backup dữ liệu metadata và blob store nhất quán.
- Giám sát lỗi publish, dung lượng, tốc độ tăng asset và task cleanup.

### 11.2. Không gắn cleanup vội vàng

Maven release thường phải giữ để chạy production hoặc rollback. Một policy “xóa phiên bản ít download” có thể loại bỏ artifact hiếm dùng nhưng vẫn cần khi xử lý sự cố. Trước khi đặt cleanup:

1. Xác nhận version đang chạy ở dev/stage/prod và rollback windows.
2. Xác định release phải giữ do kiểm toán/hợp đồng.
3. Ước lượng component/assets/bytes theo tốc độ phát hành, dung lượng dự phòng.
4. Xác nhận đã có backup và thử restore.
5. Thử cleanup trên lab, kiểm tra tác động đến Maven group và retention.

Xóa component không phải lúc nào cũng thu hồi ngay dung lượng vật lý cho tới bước compact blob store; không xóa thủ công file trong filesystem blob vì có nguy cơ lệch metadata.

## 12. Chẩn đoán sự cố thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra theo thứ tự |
|---|---|---|
| Không thấy Maven hosted khi Create | Chọn sai UI/thiếu quyền/admin, recipe không hiện | Quyền tạo repo và format/type |
| Báo tên repository tồn tại | Đã có repo cùng tên | GET inventory và so policy, không tạo trùng |
| Tạo repo thất bại vì blob store | Blob store không tồn tại/không hợp lệ | Storage → Blob Stores, volume, edition |
| Upload version `-SNAPSHOT` bị từ chối | Version Policy = Release | Sửa version release hoặc dùng hosted snapshot |
| Maven deploy vào group/proxy lỗi | `distributionManagement` sai URL | Chuyển đích upload tới hosted |
| HTTP 401 | Credential/token sai, Maven server ID không khớp | `settings.xml`, authentication logs |
| HTTP 403 | Thiếu `add`, content selector hoặc policy | Role/publisher privileges cho đúng repo |
| HTTP 400/409 khi deploy lại | GAV/path đã tồn tại, Disable redeploy chặn | Chọn version mới; không bật Allow redeploy tùy tiện |
| HTTP 404 khi đọc POM/JAR | Sai URL/path/GAV hoặc artifact chưa được publish | Browse, tọa độ GAV, tên repo/group members |
| HTTP 405/400 khi upload | Sai method, plugin hoặc repo type | Xác minh Maven hosted URL, plugin và log |
| Publish 5xx/timeout | Nexus/backend/database/blob store lỗi, disk đầy, proxy timeout | Logs, status, free space, storage latency |
| Direct hosted đọc được, group không đọc được | Group thiếu hosted, quyền read không phù hợp, trùng GAV | Member list, thứ tự, quyền qua group |
| Publish từ file JAR nhưng dependency transitively thiếu | POM tối thiểu do `generatePom=true` | Publish POM đầy đủ từ project |
| Release bị cleanup ngoài dự kiến | Policy và retention không phù hợp | Audit task, backup, khôi phục có kiểm soát |

HTTP status chỉ giúp phân nhóm nguyên nhân. HTTP 401/403 thường liên quan xác thực/quyền, 400/409 có thể là policy/duplicate, 404 có thể do path/member/absence, 5xx cần kiểm tra server/backend. Luôn đọc response body và Nexus logs trước khi thay đổi production.

### 12.1. Luồng kiểm tra nhanh khi `mvn deploy` lỗi

```mermaid
flowchart TD
  A["mvn deploy lỗi"] --> B{"Đúng Maven hosted URL?"}
  B -->|Không| C["Sửa distributionManagement"]
  B -->|Có| D{"Đúng settings.xml server.id và credential?"}
  D -->|Không| E["Sửa ID, token, TLS/auth"]
  D -->|Có| F{"GAV release mới, phù hợp Version/Write Policy?"}
  F -->|Không| G["Sửa version hoặc policy workflow, kiểm tra collision"]
  F -->|Có| H["Kiểm tra status, blob store, logs, DB, network"]
  H --> I["Thử lại trên môi trường được phép"]
```

## 13. Bài tập tình huống

**Đội Billing** có tám Java services, một thư viện `billing-client` và một pipeline release mỗi sprint. Hệ thống đã dùng `maven-public` để resolve dependencies. Bản production phải giữ ít nhất 90 ngày để rollback; đội chỉ được publish artifact thuộc namespace `com.acme.billing`.

Thực hiện trên môi trường lab:

1. Kiểm kê `maven-releases` hiện hữu; quyết định tái sử dụng hay tạo `maven-releases-billing` dựa trên owner, quyền và retention.
2. Tạo hosted mới nếu cần: format Maven 2, Online, Blob Store hợp lệ, Version Policy Release, Layout Policy Strict, Deployment Policy Disable redeploy.
3. Tạo publisher role giới hạn repo/namespace và reader role; tách secret CI khỏi account quản trị.
4. Tạo Maven project với release version mới; điền `distributionManagement`, `settings.xml` và kiểm tra ID trùng.
5. Publish artifact vào hosted test, xem tọa độ/asset trong Browse, tải lại POM bằng reader.
6. Nếu cần dùng group, thêm hosted vào `maven-public` sau khi kiểm tra trùng GAV và member order; xác nhận đọc được qua group.
7. Kiểm thử cơ chế ngăn redeploy chỉ trên dữ liệu test, lưu thông báo lỗi dự kiến.
8. Đề xuất retention, backup/restore, cảnh báo dung lượng, audit và owner thực hiện release.

**Tiêu chí đánh giá:** repo được tạo và đọc lại config đúng; bản release test được publish vào hosted rồi tải lại; account reader không có quyền ghi; overwrite bị từ chối; có tài liệu vận hành và kế hoạch bảo toàn release.

### Biên bản bàn giao mẫu

```text
Environment / URL: ________________________________________
Nexus version, edition, topology: __________________________
Repository Name: __________________________________________
Format / Type: maven2 / hosted
Hosted publish URL: ________________________________________
Online / Blob Store: _______________________________________
Version Policy / Layout Policy: RELEASE / STRICT
Deployment Policy: Disable redeploy (ALLOW_ONCE)
MIME validation / cleanup: _________________________________
Group đọc + member order: __________________________________
Publisher account/role: ____________________________________
Reader account/role: _______________________________________
POM distributionManagement.id / settings server.id: ________
Test GAV (chỉ lab) + build/commit ID: _______________________
GET POM/JAR readback: ______________________________________
Redeploy protection test: __________________________________
Backup/restore owner / retention: __________________________
Ngày kiểm tra / người phụ trách: ____________________________
```

## 14. Câu hỏi tự kiểm tra

1. Khi nào nên tạo Maven release hosted mới thay vì dùng `maven-releases` mặc định?
2. Version Policy = Release khác Deployment Policy = Disable redeploy ở điểm nào?
3. Nếu chọn `Allow redeploy` cho release, rủi ro tái lập build và rollback là gì?
4. Vì sao `Layout Policy = Strict` khác `Strict Content Type Validation`?
5. Tại sao `maven-public` là nơi lý tưởng để đọc dependency nhưng không phải nơi `mvn deploy`?
6. Maven dùng yếu tố nào để tìm credential của `distributionManagement` trong `settings.xml`?
7. Artifact `1.5.0-SNAPSHOT` được deploy tới Maven hosted Release thì điều gì xảy ra?
8. Một Maven component có cả POM, JAR và sources JAR; vì sao không nên đếm ba component?
9. Publish bằng `deploy-file -DgeneratePom=true` có thể làm mất metadata dependency theo cách nào?
10. Hosted GET thành công, group GET lỗi: cần kiểm tra những gì?
11. Vì sao không được gắn cleanup cho release khi chưa xác định retention/rollback?
12. Account CI có `nx-admin` dù repo đã chọn Disable redeploy: rủi ro gì vẫn tồn tại?

## 15. Tài liệu chính thức để đối chiếu

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven hosted/proxy/group, Release/Snapshot policy, layout và cấu hình Maven client.
2. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — cách tạo qua Nexus One UI và Classic UI, quyền quản trị.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Online, Blob Store, Strict Content Type Validation, Deployment Policy.
4. [Sonatype — Repositories API](https://help.sonatype.com/en/repositories-api.html) — endpoint tạo, GET và payload Maven hosted.
5. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — Swagger và schema theo phiên bản.
6. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — repo Maven mặc định và sự khác biệt hosted/proxy/group.
7. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html) — danh sách repo, cấu hình và quyền.
8. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html) — role/privilege cho publisher và reader.
9. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) và [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — retention, backup, quản lý blob.
10. [Apache Maven — POM Reference](https://maven.apache.org/pom.html) và [Settings Reference](https://maven.apache.org/settings.html) — `distributionManagement`, Maven credential/mirror.
11. [Apache Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html) — sử dụng `deploy-file` cho asset có sẵn.
12. [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publish Maven artifact từ Gradle.

> **Tiêu chí hoàn thành:** Maven hosted có **Release + Strict + Disable redeploy**, blob store/retention đã được xem xét, publisher có quyền ghi tối thiểu, Maven/Gradle deploy đúng hosted và consumer tải lại release qua endpoint đọc đã thống nhất.
