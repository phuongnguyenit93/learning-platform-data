# Chọn endpoint đọc và endpoint xuất bản theo giao thức

> **Chương:** Mô hình repository  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Ngữ cảnh:** Sonatype Nexus Repository quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành qua hosted, proxy, group repository; hỗ trợ Maven, npm, Docker/OCI và các định dạng khác.  
> **Lưu ý:** Tên repo và hostname trong các ví dụ là giả định. Edition, phiên bản, routing và quyền được xác nhận trên từng instance trước khi cấu hình CI/CD.

## 1. Mục tiêu và quy tắc chọn endpoint

Khi đưa Nexus vào quy trình phát triển, hai nhóm thao tác phải có địa chỉ rõ ràng:

- **Đọc (consume):** Maven/Gradle tải dependency, npm install/ci, Docker pull, NuGet restore, pip install. Thông thường dùng **group repository** để tổng hợp hosted nội bộ và proxy upstream.
- **Xuất bản (publish):** Maven deploy, npm publish, Docker push, NuGet push, twine upload. Thông thường đích là **hosted repository** được phân quyền ghi và có chính sách version/retention phù hợp.

**Ngoại lệ có điều kiện:** Nexus Repository **Pro, Pro+ và Enterprise** có khả năng chọn **Writable Repository** cho **npm group** và **Docker group**. Khi đã bật và chọn hosted member làm đích ghi, client có thể publish/push qua group. **Maven group không có thiết lập writable tương tự**. Community Edition nên dùng hosted riêng cho npm/Docker publish. Đừng suy ra mọi group đều cho phép ghi.

Sau bài này, bạn có thể chọn URL đọc/ghi đúng giao thức, tách quyền service account, kiểm thử publish → consume và phát hiện sai URL, type, realm, group membership hoặc Docker routing.

## 2. Hiểu hosted, proxy và group

| Type | Chức năng | Đọc | Ghi |
|---|---|---|---|
| **Hosted** | Lưu package/image nội bộ, kiểm soát deployment và cleanup | Có | Có, khi version policy và quyền cho phép |
| **Proxy** | Cache package từ Maven Central, npmjs, Docker Hub hoặc registry upstream | Có | Không phải đích để CI publish |
| **Group** | Một điểm truy cập tổng hợp các repository cùng format | Có, thường nên dùng | Chỉ npm/Docker có **Writable Repository** trên edition được cấp entitlement |

Khi client gửi yêu cầu đọc tới group, Nexus tìm component theo **thứ tự member**; một package cùng tên/version có ở nhiều member có thể trả kết quả khác tùy thứ tự. Group tự nó không nhân đôi toàn bộ binaries. Với group chứa hosted trước proxy, dependency nội bộ có thể được ưu tiên theo thiết kế; vẫn phải kiểm soát **namespace collision** và policy.

```mermaid
flowchart LR
  C["Developer / CI: resolve, install, pull"] --> G["Group (read)"]
  G --> H["Hosted (internal artifacts)"]
  G --> P["Proxy (upstream cache)"]
  P --> U["Maven Central / npmjs / Docker Hub"]
  CI["Publisher CI"] -->|"Maven deploy / npm publish / Docker push"| H
  CI -. "Chỉ npm/Docker group\ncó Writable Repository" .-> G
```

**Phân biệt client URL và lưu trữ:** đọc từ group có thể lấy artifact từ hosted hoặc cache ở proxy. Khi publish vào hosted, dữ liệu được ghi vào blob store theo cấu hình hosted. Group không phải một thư mục storage dùng để nạp file tùy ý.

## 3. Ma trận chọn endpoint theo giao thức

Giả sử sử dụng `https://nexus.example.internal` và các repository theo quy ước của đội.

| Giao thức | Endpoint đọc | Endpoint publish | Lưu ý |
|---|---|---|---|
| **Maven/Gradle** | `https://nexus.example.internal/repository/maven-public/` (group) | `.../repository/maven-releases/` hoặc `.../maven-snapshots/` (hosted) | Tách mirror/read và `distributionManagement`/publish |
| **npm** | `https://nexus.example.internal/repository/npm-group/` (group) | `https://nexus.example.internal/repository/npm-hosted/` (hosted) | Dùng `publishConfig.registry` hoặc `npm publish --registry` |
| **npm group writable** | `.../repository/npm-group/` | Cùng URL group **chỉ khi** đã chỉ định writable hosted và edition hợp lệ | Không mặc định áp dụng CE |
| **Docker/OCI path-based** | `nexus.example.internal/docker-group/team/api:1.2.0` | `nexus.example.internal/docker-hosted/team/api:1.2.0` | Cú pháp **image reference**, không chứa `/repository/` |
| **Docker/OCI port connector** | `nexus.example.internal:5001/team/api:1.2.0` | `nexus.example.internal:5002/team/api:1.2.0` | Port riêng theo repository/connector được cấu hình |
| **Docker group writable** | Group theo routing đang dùng | Cùng group khi Pro/Pro+/Enterprise có writable hosted | Cần kiểm tra entitlement và quyền |
| **NuGet v3** | `https://nexus.example.internal/repository/nuget-group/index.json` | `https://nexus.example.internal/repository/nuget-hosted/index.json` | NuGet v3 yêu cầu service index URL |
| **PyPI** | `https://nexus.example.internal/repository/pypi-group/simple` | `https://nexus.example.internal/repository/pypi-hosted/` | `pip` dùng Simple API, `twine` upload vào hosted |

Tên `npm-group`, `docker-hosted`, `pypi-group` chỉ minh họa. Nexus cài một node thường có repo mẫu Maven/NuGet; các repo npm/Docker/PyPI cần được người quản trị kiểm tra hoặc tạo mới theo nhu cầu.

**Một lỗi phổ biến:** lấy URL của repository hiển thị trong UI (`/repository/docker-hosted/`) rồi ghép vào `docker push` như thể đây là tên image. Docker dùng **registry routing** qua API `/v2/`; cấu trúc khác Maven/npm.

## 4. Maven: đọc qua maven-public, ghi riêng releases và snapshots

### 4.1. Tổ chức repository

Ví dụ hệ thống có:

- `maven-central` — proxy về Maven Central.
- `maven-releases` — hosted cho release bất biến, ví dụ `com.acme:billing:1.2.0`.
- `maven-snapshots` — hosted cho bản phát triển, ví dụ `com.acme:billing:1.3.0-SNAPSHOT`.
- `maven-public` — group của ba repository trên.

Developer và pipeline build chỉ cần một group URL để **resolve** Maven dependency, còn job publish phải biết URL của **hosted** đích.

### 4.2. Cấu hình Maven settings.xml cho đọc

Ví dụ file `settings.xml` được CI tạo từ template, với user/token đọc và ghi được cung cấp từ secret store:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Các biến `NEXUS_*` trong XML được Maven nội suy từ environment. `mirrorOf=*` điều hướng mọi repository thông thường qua mirror này, chỉ nên dùng khi group đã bao gồm tất cả nguồn được phê duyệt. Với build đặc thù (localhost, file:// hoặc integration test), có thể dùng `external:*` hoặc ngoại lệ theo cấu hình Maven.

**Tại sao ID quan trọng?** Maven tìm credential `server.id = nexus-read` khi kết nối mirror có `mirror.id = nexus-read`. Khi deploy, `server.id` phải tương ứng với ID trong `distributionManagement` bên dưới. Trùng hostname không làm Maven tự chọn đúng credential.

### 4.3. Cấu hình Maven POM cho publish

```xml
<project>
  <!-- ... -->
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
</project>
```

`mvn deploy` chọn `snapshotRepository` nếu project version kết thúc bằng `-SNAPSHOT`; version release chọn `repository`. Không deploy vào `maven-public` hay `maven-central`. `mirrorOf` chỉ ảnh hưởng đường **resolve**, không biến Maven group thành đích upload.

Tại hosted, kiểm tra:

- **Version Policy:** releases nhận bản phát hành ổn định; snapshots nhận version `-SNAPSHOT`.
- **Deployment Policy:** release thường không cho redeploy cùng version để bảo đảm tính bất biến và truy vết.
- **Quyền:** tài khoản publisher cần `add` trên đúng hosted và `edit` chỉ khi kịch bản thực sự cần cập nhật.
- **Retention:** snapshots có thể dọn theo vòng đời ngắn hơn releases; không xóa bản production hoặc rollback khi chưa có kế hoạch.

### 4.4. Gradle Kotlin DSL

Đối với `maven-publish`, `repositories` dùng để đọc và `publishing.repositories` dùng để ghi:

```kotlin
plugins {
    id("maven-publish")
}

repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").get()
            password = providers.environmentVariable("NEXUS_READ_TOKEN").get()
        }
    }
}

publishing {
    repositories {
        maven {
            val snapshot = project.version.toString().endsWith("-SNAPSHOT")
            url = uri(
                if (snapshot)
                    "https://nexus.example.internal/repository/maven-snapshots/"
                else
                    "https://nexus.example.internal/repository/maven-releases/"
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").get()
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").get()
            }
        }
    }
}
```

Cấu hình trên minh họa chọn endpoint; muốn publish còn phải định nghĩa publication/artifact theo Gradle. Nếu build không cần đọc dependency private, phần credentials đọc có thể cấu hình riêng.

**Kiểm tra:** đọc qua `maven-public` bằng build thực tế; publish test version vào hosted test với publisher account, sau đó resolve version đó qua group. Nguồn: [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html).

## 5. npm: npm-group để install, npm-hosted để publish

### 5.1. Đọc dependencies

Mô hình thường dùng:

- `npm-proxy` — proxy tới upstream npm được tổ chức phê duyệt.
- `npm-hosted` — hosted package nội bộ.
- `npm-group` — group của hai repository, ưu tiên đúng nguồn nội bộ.

Trong `.npmrc` của project:

```ini
registry=https://nexus.example.internal/repository/npm-group/
```

Kiểm tra:

```bash
npm config get registry
npm view lodash version --registry=https://nexus.example.internal/repository/npm-group/
npm ci
```

`npm ci` có thể còn tải tarball từ URL `resolved` cố định trong lockfile, nhất là file tạo trước khi chuyển sang Nexus. Khi audit “toàn bộ dependency qua Nexus”, phải đọc log network/lockfile và policy registry của CI, không chỉ kiểm tra giá trị `registry`.

### 5.2. Đường publish tách riêng

Dùng tham số khi chạy:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

Hoặc gắn cố định trong `package.json` để tránh publish nhầm npm public:

```json
{
  "name": "@acme/widget",
  "version": "1.2.0",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Nên chọn scope riêng như `@acme/*`; quy định version không trùng, role được cấp quyền publish và cách giữ release để rollback.

Với npm CLI đời mới, Sonatype hướng dẫn kích hoạt **npm Bearer Token Realm** và có thể đăng nhập tương tác theo cú pháp:

```bash
npm login --auth-type=legacy \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

CI nên dùng credential/token từ secret store, cấu hình auth **scoped theo đúng registry host/path**, tránh in token qua `npm config list` hoặc đưa token vào Git. Đăng nhập thành công với npm group không bảo đảm có quyền ghi vào npm hosted khác.

### 5.3. Ngoại lệ: publish qua npm group có license

[Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) cho phép **Pro/Pro+/Enterprise** chọn **Writable Repository** cho npm group. Khi `npm-group` có writable member là `npm-hosted`, các lệnh như:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-group/
```

có thể lưu package vào hosted được chỉ định. Phải kiểm tra **edition + quyền + writable member**, không áp dụng ngầm trên Community Edition. Thiết kế thông thường vẫn có thể dùng hosted URL làm điểm publish riêng để dễ audit.

**Không nhầm group có quyền đọc với group writable:** hai tính năng khác nhau. Group đọc tổng hợp cache/hosted; group writable có một đích ghi cụ thể, không được chọn tự do giữa các member. Nguồn: [Configuring npm](https://help.sonatype.com/en/configuring-npm.html), [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html), [npm Security](https://help.sonatype.com/en/npm-security.html).

## 6. Docker/OCI: đường đọc và ghi phụ thuộc cách định tuyến registry

Docker client sử dụng **Registry HTTP API V2**, cần xác định repository thông qua **path-based routing**, **subdomain**, **port connector** hoặc reverse proxy mapping. Không thể đưa tùy ý URL `/repository/docker-group/` vào `docker pull`.

Sonatype giới thiệu **path-based routing từ Nexus Repository 3.83.0** và khuyến nghị dùng cho triển khai mới; đây là **cách duy nhất trên Nexus Repository Cloud**.

| Routing | Image reference đọc qua group | Ghi chú |
|---|---|---|
| **Path-based (≥3.83)** | `nexus.example.internal/docker-group/team/api:1.0.0` | Tên repository nằm trong image path, **không** có `/repository/` |
| **Subdomain (self-hosted, entitlement)** | `docker-group.nexus.example.internal/team/api:1.0.0` | Tên subdomain mapping với Docker repo, cần DNS/TLS phù hợp |
| **Port connector (self-hosted cũ)** | `nexus.example.internal:5001/team/api:1.0.0` | Connector mỗi repo/cổng, cần firewall/TLS |
| **Reverse proxy mapping (self-hosted)** | `registry-read.example.internal/team/api:1.0.0` | Proxy map host/port đến đúng Nexus Docker repo |

**Không phối trộn các routing mode trong cùng cấu hình Docker theo kiểu ngẫu hứng.** Khi di chuyển từ port sang path-based cần chuyển các image reference, login target, Kubernetes manifests, cache và pipeline theo kế hoạch.

### 6.1. Ví dụ path-based: group pull, hosted push

Giả sử Nexus ≥3.83, đã bật path-based cho `docker-group` và `docker-hosted`, cả hai qua HTTPS. Đăng nhập vào **host registry**:

```bash
docker login nexus.example.internal
```

Đọc image qua group:

```bash
docker pull nexus.example.internal/docker-group/team/api:1.0.0
```

Build `api:1.0.0` và publish vào hosted có quyền:

```bash
docker tag api:1.0.0 nexus.example.internal/docker-hosted/team/api:1.0.0
docker push nexus.example.internal/docker-hosted/team/api:1.0.0
```

Nếu `docker-group` có `docker-hosted` là member và tài khoản được đọc, image vừa publish có thể pull lại bằng prefix group:

```bash
docker pull nexus.example.internal/docker-group/team/api:1.0.0
```

**Chú ý:**

- **Đúng image reference path-based:** `nexus.example.internal/docker-hosted/team/api:1.0.0`.
- **Không đúng image reference path-based:** `nexus.example.internal/repository/docker-hosted/team/api:1.0.0`. `/repository/` là đường HTTP repo thông thường, không phải Docker routing prefix.
- `docker login` nhận **registry host** (hoặc host:port với connector), không thêm path `/repository/...` vào login. Docker thường trao đổi auth qua `/v2/`.
- Khi cấu hình **proxy Docker từ Nexus này tới Nexus khác**, mục **Remote URL** của proxy lại có thể yêu cầu `https://other-nexus.example/repository/docker-repo/`; đây là **địa chỉ giữa các server**, khác image reference của Docker CLI.

### 6.2. Ví dụ port connector self-hosted

Giả định quản trị viên cấu hình:

- `docker-group`: TLS connector tại `nexus.example.internal:5001`.
- `docker-hosted`: TLS connector tại `nexus.example.internal:5002`.

Khi đó:

```bash
# Kênh đọc
docker login nexus.example.internal:5001
docker pull nexus.example.internal:5001/team/api:1.0.0

# Kênh ghi
docker login nexus.example.internal:5002
docker tag api:1.0.0 nexus.example.internal:5002/team/api:1.0.0
docker push nexus.example.internal:5002/team/api:1.0.0
```

Các cổng trên là ví dụ. Kiểm tra đúng port trong **Repository Connectors**; không tự giả định port ứng dụng web là port registry. Sonatype khuyến cáo hạn chế số lượng connector do ảnh hưởng tài nguyên.

### 6.3. Ngoại lệ Docker group writable

Theo [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html), edition **Pro/Pro+/Enterprise** có thể chọn một **Writable Repository** cho Docker group. Khi đó group nhận push và chuyển vào hosted đã chọn; Nexus cũng có thể kiểm tra layer đã tồn tại trong member để tránh gửi lặp. Tính năng có ràng buộc, chẳng hạn không hỗ trợ staging moves cho writable member theo tài liệu.

Với Community Edition hoặc group chưa có writable member, **push thẳng vào Docker hosted**, không push vào proxy. Pull qua group vẫn dùng bình thường nếu đủ quyền.

### 6.4. Xác thực và TLS

- Với self-hosted, kích hoạt **Docker Bearer Token Realm** theo hướng dẫn để Docker/OCI client xác thực; Cloud quản lý realm.
- Role `read` trên Docker group phục vụ pull; publisher cần quyền phù hợp vào endpoint/hosted đích.
- Dùng chứng chỉ HTTPS hợp lệ, registry hostname đúng DNS; không chọn bỏ xác minh TLS trên production vì một lỗi trust.
- `docker login` thường ghi thông tin vào `~/.docker/config.json`; cô lập trên runner, dùng secret manager và tránh upload file này vào build artifact.

Nguồn: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html), [Pushing Images](https://help.sonatype.com/en/pushing-images.html).

## 7. NuGet và PyPI: URL có phần đuôi theo API client

### 7.1. NuGet v3

Với NuGet v3, source thường yêu cầu **`/index.json`** để client biết service endpoints:

```bash
# Đọc qua NuGet group
dotnet restore --source \
  https://nexus.example.internal/repository/nuget-group/index.json

# Publish package thử tới NuGet hosted; key lấy từ secret manager
dotnet nuget push ./Acme.Lib.1.0.0.nupkg \
  --source https://nexus.example.internal/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"
```

Không thay `/index.json` của v3 bằng URL Maven hoặc endpoint root tùy ý; tài liệu Sonatype lưu ý thiếu `/index.json` có thể gây lỗi protocol mismatch/502 cho group. `dotnet nuget push --skip-duplicate` không luôn xử lý đúng trùng lặp trong Nexus: server có thể trả HTTP **400** khi package đã tồn tại, trong khi tùy chọn thường dựa trên **409**.

Nguồn: [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html), [NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html).

### 7.2. PyPI

`pip` sử dụng **Simple API** qua group; `twine` upload vào hosted:

```bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple \
  example-package

python -m twine upload \
  --repository-url https://nexus.example.internal/repository/pypi-hosted/ \
  dist/*
```

Hai URL khác nhau vì giao thức client khác nhau. Credential twine có thể cấp bằng `TWINE_USERNAME`/`TWINE_PASSWORD` trong secret manager. Trước khi cho pip hoạt động trong môi trường bị hạn chế egress, kiểm tra `extra-index-url` hoặc config kế thừa có thể khiến pip gọi trực tiếp registry công khai.

## 8. Phân quyền đúng với đường đọc/ghi

| Vai trò | Endpoint đọc | Endpoint ghi | Hạn chế |
|---|---|---|---|
| **Developer** | Group phục vụ resolve/install/pull | Không cần publish nếu chỉ phát triển | Không cấp delete/admin rộng |
| **CI build reader** | `read` và `browse` khi cần trên group | Không có | Không cần tài khoản quản trị |
| **CI publisher** | Có thể đọc group để build | `add` tới hosted đúng dự án, `edit` chỉ khi policy đòi hỏi | Không cấp mọi repo |
| **CD deployer** | Đọc release group/hosted được cho phép | Thường không cần | Không được sửa release |
| **Repository admin** | Theo nhiệm vụ vận hành | Theo nhiệm vụ quản trị | Không dùng credential admin trong pipeline |

Nexus áp dụng privilege của group tới các member **khi request đi qua group**. Một tài khoản có thể đọc thành công `maven-public` nhưng không đọc trực tiếp `maven-releases` nếu thiếu quyền ở member. Tương tự, việc đọc qua Docker group không tự cấp quyền push Docker hosted.

Với writable npm/Docker group, cần kiểm tra **quyền của group endpoint**, **writable member đích**, các quy tắc content selector và license. Không sửa role thành `nx-admin` để “đỡ bị 403”.

Token và mật khẩu lưu trong secret store, tách **reader** khỏi **publisher**, giới hạn credentials theo job/environment. Với npm, gắn auth với đúng registry host/path. Với Docker, bảo vệ `DOCKER_CONFIG`. Với Maven, bảo vệ `settings.xml` sinh tại CI.

## 9. Kiểm tra endpoint trong giao diện và API

Không đoán endpoint chỉ qua một ví dụ blog hoặc tên repository. Trước mỗi chuyển đổi pipeline, thực hiện:

1. Ghi **Nexus version, edition, Cloud/self-hosted, base URL, reverse proxy/TLS**.
2. Trong **Settings → Repository → Repositories** (hoặc mục tương đương Nexus One UI), đối chiếu **Name, Format, Type, Online, URL**.
3. Với **group**, đọc **member list theo thứ tự**; xem **Writable Repository** chỉ nếu group npm/Docker trên edition phù hợp.
4. Với **hosted**, kiểm tra **blob store, version policy, deployment policy, cleanup/retention** và role được phép publish.
5. Với **proxy**, kiểm tra remote upstream, proxy authentication, cache policy và tình trạng kết nối.
6. Với **Docker**, xác nhận **routing mode** và URL image trong thông tin Connector/Path-based; đối chiếu certificate/DNS/port, Docker Bearer Token Realm.
7. Lấy inventory read-only nếu cần qua REST API:

   ```http
   GET /service/rest/v1/repositories
   GET /service/rest/v1/repositories/{repositoryName}
   ```

8. Ghi lại URL đọc/ghi và kiểm thử trên **môi trường test**, rồi cập nhật config nguồn của CI/CD.

API `GET /service/rest/v1/repositories` có thể chỉ trả repository mà account **được browse**. Số lượng trả về ít hơn UI quản trị không đủ để khẳng định các repo khác không tồn tại. Xem [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) cho version cụ thể.

## 10. Smoke test trước khi phát hành

```mermaid
sequenceDiagram
  participant CI as CI build
  participant G as Group (read)
  participant H as Hosted (write)
  participant CD as CD deploy
  CI->>G: Maven resolve / npm ci / Docker pull
  G-->>CI: Dependencies
  CI->>CI: Build & test
  CI->>H: Maven deploy / npm publish / Docker push
  H-->>CI: Version / image digest
  CD->>G: Retrieve version / digest
  G-->>CD: Artifact vừa publish
```

Kiểm thử độc lập từng chiều:

| Giao thức | Test đọc | Test ghi (chỉ repository thử nghiệm) | Tiêu chí đạt |
|---|---|---|---|
| Maven | `mvn dependency:tree` qua Maven group | `mvn deploy` version mới đúng hosted | Build resolve lại được version đã deploy |
| npm | `npm view` hoặc `npm ci` qua npm group | `npm publish --registry=<hosted>` | Package/version được đọc qua group |
| Docker | `docker pull <group-image>` | `docker push <hosted-image>` | Cùng tag/digest xuất hiện từ group |
| NuGet | `dotnet restore --source <group>/index.json` | `dotnet nuget push` vào hosted | Restore được package mới |

Các lệnh **GET** đến proxy có thể tạo cache nếu xảy ra cache miss; không coi mọi smoke test là không biến đổi dữ liệu. Push/publish chỉ thực hiện với version/namespace đã được cấp quyền, không thử ghi ngẫu nhiên trên production.

Đối với Docker release quan trọng, CD nên tham chiếu image bằng **digest** (`@sha256:...`) để cố định nội dung; tag có thể được trỏ lại theo policy. Với Maven/npm nên phát hành version bất biến, không thay nội dung đã xuất bản.

## 11. Bảng xử lý lỗi chọn endpoint

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra trước |
|---|---|---|
| Maven resolve thành công nhưng deploy thất bại | `distributionManagement` trỏ group/proxy; thiếu credential ID; policy hosted | URL publish, ID, `versionPolicy`, `writePolicy` |
| Maven release bị từ chối khi publish lại | Component/version đã tồn tại, hosted không cho redeploy | Artifact hiện có và version mới thay thế |
| npm install được, publish 403/405 | Vẫn publish vào group CE; hosted thiếu `add`; auth scope sai | `publishConfig.registry`, writable group/edition, role |
| npm publish nhầm public npm | Không override publish registry, config kế thừa | `npm config get registry`, `publishConfig`, CI .npmrc |
| npm ci vẫn tải từ host ngoài | `package-lock.json` chứa URL cũ | Resolved URL và proxy/network logs |
| Docker login báo lỗi | Login kèm path, realm chưa bật, TLS/host/port sai | Host[:port], Docker Bearer Token Realm, HTTPS |
| Docker pull 404 trên path-based | Dùng `/repository/docker-group` trong image reference | Image prefix `host/docker-group/...` và path routing |
| Docker push 403/denied | Push vào proxy/group chưa writable, thiếu role | Hosted endpoint, group writable, write privilege |
| Docker push được nhưng CD pull 404 | Group thiếu hosted member, sai tag/path | Member list, image name/tag/digest, quyền đọc |
| NuGet v3 restore thất bại qua group | Thiếu `/index.json` hoặc trộn v2/v3 | NuGet service index, client configuration |
| HTTP 401 | Credential/realm hoặc auth scope | Đọc logs và thử identity đúng |
| HTTP 403 | Thiếu privilege, selector hoặc policy | Repo type, user roles, endpoint thực tế |
| HTTP 404 | Sai path/version/tag, artifact không có hoặc group thiếu member | URL, group membership, remote/cache |
| HTTP 400/405/409 khi publish | Method/policy/duplicate không phù hợp | Loại repo, version policy, nội dung response |
| UI healthy nhưng client vẫn lỗi | URL qua reverse proxy sai, quyền hoặc backend lỗi | Client request + server logs, networking, storage |

Không suy ra nguyên nhân tuyệt đối từ HTTP status. Ví dụ NuGet duplicate có thể trả **400**, còn Maven redeploy conflict có thể mang status khác theo plugin/version. Luôn dùng response body, Nexus logs và request thực tế để quyết định.

## 12. Tình huống thiết kế CI/CD trong doanh nghiệp

Giả sử tổ chức có 12 ứng dụng Java, 6 ứng dụng Node.js và 10 microservice Docker. Nexus self-hosted phiên bản từ 3.83 trở lên, được triển khai HTTPS; cấu hình Docker theo path-based routing.

**Chọn endpoint:**

| Pipeline | Đọc | Ghi |
|---|---|---|
| Build Java | `/repository/maven-public/` | Release `/repository/maven-releases/`; snapshot `/repository/maven-snapshots/` |
| Build Node.js | `/repository/npm-group/` | `/repository/npm-hosted/`, hoặc group writable nếu Pro+ cấu hình |
| Build Docker | `nexus.example.internal/docker-group/team/api:1.2.3` | `nexus.example.internal/docker-hosted/team/api:1.2.3` |
| CD Docker | `nexus.example.internal/docker-group/team/api@sha256:<digest>` | Không publish, chỉ pull |

Đội cần làm rõ thời hạn retention cho snapshots và images, chính sách release bất biến, tần suất backup blob/DB và cách khôi phục artifact đã publish. Chỉ khi readback thành công từ group và quyền được xác minh mới cập nhật pipeline production.

**Biểu mẫu bàn giao endpoint:**

```text
Environment / Nexus base URL: ______________________________
Nexus version / edition / Cloud hay self-hosted: _____________
Protocol + client version: __________________________________
Read repository name/type: __________________________________
Read URL hoặc image prefix: __________________________________
Write repository name/type: _________________________________
Write URL hoặc image prefix: _________________________________
Group members + order: _____________________________________
Writable group? (npm/Docker, entitlement, target): ____________
Docker routing, domain, port, realm: __________________________
Read role / publish role / secret source: _____________________
Version, immutable policy, cleanup, rollback: _________________
Read smoke test và kết quả: __________________________________
Publish test trên repository thử nghiệm: ______________________
CI/CD config owner và ngày kiểm tra: _________________________
```

## 13. Câu hỏi luyện tập

1. Maven `maven-public` tổng hợp hosted release, snapshot và proxy Central. Vì sao dùng group cho dependency nhưng không cho `mvn deploy`?
2. `mirrorOf=*` giúp gì, và có thể ảnh hưởng các repository đặc biệt ra sao?
3. `distributionManagement` khác `settings.xml` về vai trò read/write thế nào?
4. npm registry group dùng cho `npm ci`. Trên Community Edition, làm gì để publish `@acme/widget` đúng hosted?
5. Khi nào npm hoặc Docker có thể publish qua group, và cần xác minh những gì?
6. Vì sao Docker path-based dùng `host/docker-group/team/api:tag` thay vì `host/repository/docker-group/team/api:tag`?
7. Docker login dùng registry host/port nhưng pull có image path; hãy giải thích điều này.
8. NuGet v3 cần phần đuôi nào trong source URL? PyPI pip cần phần đuôi nào?
9. Developer có quyền read ở group nhưng không ở direct hosted; hai GET có thể khác nhau thế nào?
10. Nếu npm `package-lock.json` chứa URL tarball ngoài Nexus, thay `registry` trong `.npmrc` đã đủ chưa?
11. Một Docker image đã push vào hosted nhưng group pull báo 404, hãy nêu ít nhất ba nguyên nhân.
12. Thiết kế bảng endpoint cho dự án của bạn với role, version policy, routing mode, bước smoke test.

## 14. Tài liệu đối chiếu

1. [Sonatype Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, member order, quyền khi truy cập qua group.
2. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven group, `settings.xml` mirror, `distributionManagement` hosted.
3. [Configuring npm](https://help.sonatype.com/en/configuring-npm.html), [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) — npm group và hosted, writable group trên licensed editions.
4. [npm Security](https://help.sonatype.com/en/npm-security.html) — authentication, npm Bearer Token Realm.
5. [Docker Registry](https://help.sonatype.com/en/docker-registry.html) — path-based routing từ 3.83, subdomain, reverse proxy và port connectors.
6. [Pushing Images](https://help.sonatype.com/en/pushing-images.html), [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html) — Docker hosted/group writable.
7. [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — `docker login` và Docker Bearer Token Realm.
8. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Writable Repository chỉ dành cho npm/Docker group.
9. [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html), [NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html) — v3 `index.json`, restore và push.
10. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — inventory repository qua API.
11. [Apache Maven Settings Reference](https://maven.apache.org/settings.html), [Maven POM Reference](https://maven.apache.org/pom.html) — mirror, server ID, distribution management.
12. [Docker CLI image tag](https://docs.docker.com/reference/cli/docker/image/tag/), [Docker CLI image push](https://docs.docker.com/reference/cli/docker/image/push/) — image reference và thao tác push.

> **Tiêu chí đạt:** mỗi pipeline có **endpoint đọc, endpoint publish, repository type, role, routing mode, chính sách version và bằng chứng kiểm thử**. Artifact phát hành vào hosted (hoặc group writable hợp lệ) phải đọc lại được từ group dự kiến trước khi dùng cho triển khai.
