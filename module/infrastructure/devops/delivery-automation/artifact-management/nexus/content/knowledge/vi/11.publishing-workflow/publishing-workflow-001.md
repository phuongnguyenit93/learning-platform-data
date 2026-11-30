# Phân biệt tạo artifact, tải lên và công bố cho bên sử dụng

> **Chương:** Quy trình xuất bản  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Phạm vi:** Sonatype Nexus Repository 3 trong chuỗi build và phát hành cho Maven, npm, Docker/OCI; áp dụng tư duy hosted/proxy/group, quyền truy cập, kiểm thử, giữ bản, sao lưu và xử lý sự cố.  
> **Lưu ý:** Các hostname, tên repo, version và tên tổ chức bên dưới đều là ví dụ. Khi triển khai thực tế phải kiểm tra edition, Nexus version, quyền, cấu hình client và API của instance.

## 1. Ba hành động thường bị gọi chung là “publish”

Trong dự án phần mềm, một yêu cầu như “build xong rồi publish lên Nexus” thường nhập nhằng giữa **ba mốc độc lập về ý nghĩa vận hành**:

1. **Tạo artifact (build/package):** biên dịch, kiểm thử, đóng gói hoặc xây container image thành sản phẩm đầu ra có thể định danh.
2. **Tải lên Nexus (upload/deploy/push):** truyền artifact cùng metadata vào một **hosted repository** hoặc endpoint writable được hỗ trợ, để Nexus quản lý và phục vụ qua HTTP/registry API.
3. **Công bố cho bên sử dụng (release/expose/announce):** quyết định artifact nào **được phép tiêu thụ**, ở **URL/group/registry nào**, với **version hoặc digest nào**, quyền gì, sau khi những kiểm tra/phê duyệt nào và thông báo tới ai.

**Điểm mấu chốt:** ba mốc này phân biệt về *mục đích*, **không nhất thiết là ba nút bấm hoặc ba lệnh riêng biệt**. Ví dụ `mvn deploy` kích hoạt các phase build rồi deploy; `npm publish` có thể vừa đóng gói vừa upload; `docker build` và `docker push` là các lệnh khác nhau. Tùy cấu hình, artifact vừa tải lên hosted có thể **đã đọc được ngay** qua group. Một bước “công bố” riêng chỉ có hiệu lực kiểm soát nếu được thiết kế bằng repository/phân quyền/gate hoặc công cụ staging.

### 1.1. Bảng so sánh ngắn

| Khía cạnh | Tạo artifact | Tải lên Nexus | Công bố để sử dụng |
|---|---|---|---|
| **Câu hỏi chính** | “Đã tạo được sản phẩm nào?” | “Nexus đã nhận và lưu sản phẩm đó chưa?” | “Ai được dùng bản nào, vào lúc nào?” |
| **Nơi diễn ra** | Build agent, máy developer, Docker daemon/build service | Client giao tiếp với Nexus hosted hoặc writable group | Nexus repository/group, CI/CD release manager, hệ thống phê duyệt và thông báo |
| **Đầu ra** | JAR/POM, npm tarball, OCI image, metadata kiểm thử | Component/asset trong Nexus, version/tag/manifest, URL | Release được duyệt; endpoint đọc, version/digest, quyền, release notes |
| **Bằng chứng đạt** | Build/test thành công, checksum, SBOM/provenance theo policy | Upload thành công, Nexus Browse/API thấy đúng component; đọc lại trực tiếp được | Consumer được ủy quyền tải đúng binary; trạng thái release được ghi nhận |
| **Có đồng nghĩa với production ready?** | Không | Không | Chỉ khi quality gate và quy trình release xác nhận |
| **Nhóm chịu trách nhiệm** | Developer, build engineer | CI publisher, repository admin | Release manager, security/QA, CD owner |
| **Nếu thất bại** | Sửa source/build/test rồi tạo artifact mới | Kiểm tra credential, version, policy, network/storage | Giữ candidate cách ly, không công bố, rollback hoặc phát hành bản sửa mới |

Không dùng thông báo “BUILD SUCCESS” hoặc “HTTP 201 Created” làm bằng chứng cuối cùng rằng bên sử dụng đã nhận được đúng phiên bản.

## 2. Đường đi artifact qua Nexus Repository

```mermaid
flowchart LR
  SRC["Source + lockfile\ncommit SHA"] --> B["Build & test\nJAR / .tgz / OCI image"]
  B --> Q["Kiểm tra quality\nchecksum · SBOM · scan"]
  Q --> UP["Upload tới hosted\nNexus nhận binaries"]
  UP --> V["Xác minh đã lưu\nGAV · version · digest · API"]
  V --> GATE{"Đủ điều kiện release?"}
  GATE -->|Chưa| HOLD["Giữ candidate hạn chế quyền\nhoặc từ chối"]
  GATE -->|Có| REL["Promote / mở quyền / expose group\nhoặc công bố phiên bản"]
  REL --> C["Consumer: Maven / npm / Docker / CD"]
```

Sơ đồ là **workflow đề xuất**, không biểu thị một tính năng “publish approval” mặc định của mọi Nexus.

- **Hosted:** nơi tổ chức upload artifact nội bộ; có blob store, metadata, quyền và deployment/cleanup policy.
- **Proxy:** cache artifact từ remote public/private registry, **không** là đích publish sản phẩm nội bộ.
- **Group:** URL logic để client đọc từ nhiều hosted/proxy member theo thứ tự; **group không tạo bản copy đầy đủ** của binaries ở các thành viên.

Ví dụ:

```text
CI publisher --> maven-releases-incoming (hosted, private)
                         |
                         | QA + approval + promotion (nếu được hỗ trợ)
                         v
                 maven-releases-prod (hosted)
                         |
                         v
                 maven-prod (group, read)
                         |
                         v
                Consumer Maven/Gradle
```

Nếu `maven-releases-incoming` đã nằm trong `maven-prod` và consumer có quyền đọc, **candidate có thể đã lộ qua group trước khi được duyệt**. Để có gate thật, phải kiểm soát **group membership và quyền đọc** ngay từ thiết kế; “đặt tên incoming” không tự ngăn ai truy cập.

## 3. Giai đoạn 1 — Tạo artifact đúng và có thể kiểm chứng

Tạo artifact là hoạt động của **toolchain build**, không phải thao tác “lưu trữ lên Nexus”. Đầu vào cần được quản lý: source revision, dependency lock/pinning, JDK/Node/Docker toolchain, environment, build flags và các bí mật cần thiết.

### 3.1. Maven/Gradle: tạo JAR và POM

Với Maven:

```bash
# Build và chạy các kiểm tra gắn trong Maven lifecycle.
mvn -B -ntp clean verify
# Artifact thường nằm trong target/, tùy packaging/plugins.
```

Các phase chính của Maven:

| Phase | Ý nghĩa |
|---|---|
| `compile` | Biên dịch source |
| `test` | Chạy unit tests theo cấu hình |
| `package` | Đóng gói JAR/WAR hoặc artifact tương ứng |
| `verify` | Chạy các kiểm tra chất lượng và integration checks được gắn với lifecycle |
| `install` | Cài artifact vào **local Maven repository** (`~/.m2/repository`), không phải Nexus |
| `deploy` | Gửi artifact tới **remote repository** đã cấu hình, ví dụ Nexus hosted |

**Lưu ý:** lệnh `mvn deploy` sẽ chạy các phase đứng trước trong cùng default lifecycle nếu chưa được thực hiện theo cách phù hợp; không có nghĩa chỉ có một hành động upload. `mvn install` thành công chỉ xác nhận artifact vào **.m2 của runner**, chưa được chia sẻ qua Nexus. Với multi-module, release cần POM và metadata/classifier đầy đủ, không chỉ mỗi JAR.

Ví dụ ghi nhận bằng chứng:

```text
GAV: com.acme.platform:billing-api:1.4.2
Source commit: <git-sha>
JDK / Maven version: <toolchain>
Build job/run: <ci-run>
POM + JAR SHA-256: <checksum>
Tests/quality policy: <pass/fail và link report>
```

**Tính bất biến phải được thiết kế từ đây:** cùng một version release phải biểu thị **cùng một nội dung**. Nếu sửa source, cấu hình hoặc dependency làm bytes thay đổi, phát hành version khác, không âm thầm ghi đè release cũ.

### 3.2. npm: pack khác publish

Build ứng dụng Node.js hoặc library rồi xem nội dung package:

```bash
npm ci
npm run build
npm pack --dry-run
npm pack
```

- `npm run build` là script của project, chưa tự tạo bản publish nếu chưa cấu hình.
- `npm pack --dry-run` giúp thấy file nào **dự kiến** nằm trong package (theo rules `files`, `.npmignore` và mặc định npm).
- `npm pack` tạo file tarball `.tgz` trên máy, **chưa tải lên Nexus**.
- `npm publish` có thể tự chạy lifecycle scripts và đóng gói trước khi upload, tùy package/CLI; không coi “publish” là thao tác thuần truyền file.

Cần bảo đảm không vô tình đóng gói `.env`, secret, khóa ký hoặc file build chứa credentials. Kiểm tra package scope `@acme/*`, version SemVer và `publishConfig.registry` để tránh publish nhầm npm public.

### 3.3. Docker/OCI: build, tag, push là ba thao tác khác nhau

```bash
# Tạo image ở môi trường build (chưa nằm trong Nexus).
docker build --tag billing-api:1.4.2 .

# Tag image với registry đích (vẫn chưa gửi dữ liệu).
docker tag billing-api:1.4.2 \
  nexus.example.internal/docker-hosted/team/billing-api:1.4.2
```

`docker build` tạo image/layers/manifest trong local daemon hoặc build service, `docker tag` gán một tham chiếu khác vào image đã có. Chỉ **`docker push`** mới truyền dữ liệu tới registry. Với BuildKit/buildx, một số chế độ builder có thể build **và push** trong cùng invocation như `docker buildx build --push`; đó là automation gộp bước chứ không làm mất khác biệt giữa “tạo” và “tải lên”.

Nên lưu version, image digest, SBOM và kết quả scan. Image tag có thể được trỏ lại nếu policy cho phép; **digest** (`sha256:...`) là định danh nội dung phù hợp cho triển khai cần độ chính xác cao.

## 4. Giai đoạn 2 — Upload: Nexus nhận được những gì?

Một artifact được coi là upload xong khi client gửi đúng endpoint, server chấp nhận và hoàn tất metadata/binaries mà format yêu cầu. Upload không đơn thuần là `cp` file vào filesystem của Nexus.

### 4.1. Endpoint ghi là hosted (thông thường)

| Format | Client thao tác ghi | Đích ví dụ | Lưu ý |
|---|---|---|---|
| Maven | `mvn deploy`, Maven Deploy Plugin hoặc Gradle `publish` | `https://nexus.example.internal/repository/maven-releases/` | Chọn hosted **Release** hay **Snapshot** theo version |
| npm | `npm publish` hoặc `npm publish <tgz>` | `https://nexus.example.internal/repository/npm-hosted/` | Registry đúng, scope/version/credential đúng |
| Docker | `docker push` hoặc buildx push | `nexus.example.internal/docker-hosted/team/billing-api:1.4.2` | Cú pháp **image reference** phụ thuộc Docker routing |
| NuGet | `dotnet nuget push` | NuGet hosted v3 endpoint | API/authorization khác Maven |
| PyPI | `twine upload` | PyPI hosted | Upload endpoint khác Simple API của `pip` |

Các tên repository là ví dụ; không khẳng định chúng có trên mọi Nexus. **Đừng push vào proxy**. Với edition được cấp phép, **npm/Docker group** có thể cấu hình **Writable Repository** để nhận ghi và chuyển vào hosted member. **Maven group không có cơ chế writable tương đương**. Phải kiểm tra version/edition, endpoint và quyền trước khi cho CI sử dụng.

### 4.2. Maven deploy: repo trong POM và credential trong settings

Ví dụ `pom.xml` cho release và snapshot:

```xml
<project>
  <!-- Các trường POM khác -->
  <distributionManagement>
    <repository>
      <id>nexus-release-publisher</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshot-publisher</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Trong `settings.xml` do CI cấp bằng secrets:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-release-publisher</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshot-publisher</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

`server.id` **phải trùng** `distributionManagement.repository.id` hoặc `snapshotRepository.id`; Maven `mirrorOf` dành cho dependency **đọc**, không biến group thành điểm publish.

```bash
# Chạy trên build runner đã có POM/settings hợp lệ và quyền phát hành.
mvn -B -ntp -s ci-settings.xml deploy
```

Khi Maven deploy thành công, Nexus hosted nhận POM, artifact chính và các classifier/metadata do project phát hành. **Tình trạng Nexus lưu thành công** cần được kiểm tra bằng Browse hoặc GET artifact; dòng log của plugin không thay thế kiểm tra đầu cuối.

### 4.3. npm publish tới hosted

Có thể khai báo cố định trong `package.json`:

```json
{
  "name": "@acme/billing-client",
  "version": "1.4.2",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Hoặc override trực tiếp:

```bash
# Có tác động GHI, chỉ chạy với quyền và version được phép.
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

**Quan trọng:** nếu `.npmrc` trỏ tới `npm-group` để install, điều đó không có nghĩa `npm publish` mặc nhiên sẽ được chuyển vào hosted. Trên CE, dùng hosted URL. Trên Pro/Pro+/Enterprise, phải bật tùy chọn **Writable Repository** của npm group nếu muốn một endpoint chung. Sau upload, package có thể được truy cập **ngay** qua group nếu hosted đã là member và quyền cho phép.

### 4.4. Docker push tới registry

Trên Nexus bản hỗ trợ **Docker path-based routing** (từ 3.83.0) và đã cấu hình chế độ này:

```bash
# Registry host dùng cho login, không có /repository/ ở đây.
docker login nexus.example.internal

# Image đã được build và tag ở bước 3.
docker push nexus.example.internal/docker-hosted/team/billing-api:1.4.2
```

Đường `nexus.example.internal/docker-hosted/team/billing-api:1.4.2` là **image reference**, không phải HTTP URL `https://nexus.example.internal/repository/docker-hosted/...`. Triển khai self-hosted cũ có thể dùng port connector, ví dụ `nexus.example.internal:5002/team/billing-api:1.4.2`; xác nhận port và TLS trên Nexus.

Với Docker, push có thể gửi nhiều layers và manifests; khi hoàn tất, cần kiểm tra image reference **và digest**. Một push thành công lên hosted không đồng nghĩa group dùng cho CD có hosted đó trong member list.

### 4.5. Xác minh Nexus đã lưu đúng

Trước khi gọi release manager phê duyệt, ghi rõ:

- **Format/repo:** đúng hosted (không phải proxy hoặc group sai).
- **Tọa độ:** Maven GAV, npm scope/name/version hoặc Docker repo/image/tag/digest.
- **Binaries và metadata:** Browse/API hoặc GET thành công; Maven POM/JAR, npm package version, Docker manifest/layers.
- **Checksum/integrity:** so SHA-256/digest khi có cách đo và chuẩn hóa; không so size để kết luận chính xác nội dung.
- **Danh tính CI:** upload bằng service account đúng role; bí mật không xuất hiện trong log.
- **Policy:** release immutable, không vô tình redeploy cùng version; blob store writable và còn dung lượng.
- **Trạng thái kiểm thử:** test/scan/signature/SBOM và release candidate ID được ghi lại bên ngoài hoặc bằng cơ chế metadata/tag hỗ trợ.

**Không chỉnh sửa trực tiếp blob store bằng filesystem command** để “upload” hoặc thay binary; Nexus cần metadata/database phù hợp và hỗ trợ thao tác qua API/protocol.

## 5. Giai đoạn 3 — “Công bố” nghĩa là gì trên Nexus?

**Công bố** là một quyết định sử dụng: một consumer xác định được phiên bản đã duyệt và tải đúng nội dung từ **endpoint đọc** hợp lệ. Nó có thể bao gồm **thay đổi trạng thái release**, **chuyển artifact giữa hosted repositories**, **mở quyền đọc**, **bổ sung repository vào group**, **chuyển dist-tag**, **phát hành release notes** hoặc cập nhật manifest/deployment.

Nhưng không phải tất cả các hành động đó đều cần hoặc đều nên thực hiện trong một hệ thống.

### 5.1. Upload có thể đã khiến artifact đọc được ngay

Nếu `maven-public` đã chứa `maven-releases`, và build/CD có quyền đọc `maven-public`, Maven release vừa deploy vào `maven-releases` **có thể resolve ngay**. Tương tự, package npm mới publish lên `npm-hosted` sẽ có thể được lấy từ `npm-group` khi hosted là member, và Docker image mới push vào `docker-hosted` có thể pull qua `docker-group` nếu cấu hình đúng.

Vì vậy ba khái niệm **không tự tạo ba lớp cách ly**. Nếu bắt buộc candidate chưa được phê duyệt không được người dùng tiêu thụ, hãy thiết kế repository/role/group theo các **giai đoạn visibility** ngay từ đầu.

### 5.2. “Công bố” có thể chỉ là ghi nhận release

Một team không có yêu cầu staging riêng có thể dùng:

```text
Build/test thành công
    -> mvn deploy release vào maven-releases (hosted)
    -> verify checksum + GET qua maven-public
    -> release approval / tạo changelog, version tag, thông báo
    -> CD đổi version sử dụng
```

**Rủi ro:** khi upload ở bước hai, artifact đã có khả năng được nhìn thấy qua group. Phê duyệt sau đó là một **quy tắc quy trình** và yêu cầu consumer không tự dùng version chưa duyệt, **không phải rào kỹ thuật của Nexus**. Nếu cần bảo vệ nghiêm ngặt, đừng cấu hình group production chứa repository incoming.

### 5.3. Công bố có kiểm soát bằng hosted và group tách biệt

Kiến trúc có cổng chất lượng thật có thể dùng:

| Giai đoạn | Nơi lưu trữ | Endpoint đọc | Ai được đọc? |
|---|---|---|---|
| **Incoming / candidate** | `maven-incoming` hosted | `maven-qa` group riêng hoặc direct hosted | CI/QA/nhóm thử nghiệm |
| **Accepted / UAT** | `maven-uat` hosted | `maven-uat-public` group | Tester/staging deployments |
| **Production release** | `maven-prod-releases` hosted | `maven-prod` group | Consumer/CD production |

Thứ tự group member, quyền và content selectors phải đủ để **QA chỉ thấy candidate còn production chỉ thấy accepted**. Quyền đọc group áp dụng cho member khi truy cập **qua group**; direct hosted URL phải được bảo vệ riêng. Không công bố toàn bộ incoming chỉ bằng cách thêm nó vào group production vì sẽ lộ cả candidate chưa duyệt.

### 5.4. Staging/promotion tích hợp cần edition có license

Nexus Repository **Pro/Pro+/Enterprise** cung cấp chức năng **Staging** hỗ trợ quy trình upload candidate vào hosted, kiểm thử, **move/promote** theo component tags thông qua REST API, sau đó đưa tới hosted production. Các format được Sonatype mô tả có hỗ trợ staging gồm Maven, npm, Docker, Helm, NuGet, PyPI, Raw và một số format khác.

Điều kiện và giới hạn quan trọng:

- Phải có **entitlement/license**; đừng viết pipeline gọi staging API rồi giả định CE hỗ trợ.
- Staging dùng các **hosted repositories** và có thể gắn **component tags** để gom asset của một build; chính CI/release manager thường điều phối approval/gates.
- **Chỉ move giữa repository có cùng version policy**: không move trực tiếp từ hosted Snapshot sang hosted Release. Vì thế release candidate kiểu Maven phải được đóng gói với version phù hợp cho workflow dự định.
- Sonatype không hỗ trợ staging move khi hosted là **writable member của Docker group** theo điều kiện đã công bố.
- Move/promotion không nên được hiểu là build lại: cần bảo toàn định danh và kiểm tra bytes/digest cùng metadata sau mỗi lần chuyển.

Tham khảo [Staging](https://help.sonatype.com/en/staging.html) và [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html). Tài liệu Sonatype có ví dụ luồng **incoming → UAT → production**. Trên CE, hãy **thiết kế quy trình riêng** bằng hosted/role/group và CI approval; không mô tả nhầm thao tác move tích hợp như tính năng có sẵn.

### 5.5. Điểm công bố khác nhau theo giao thức

| Format | Bản đã upload | Hành động công bố bổ sung thường dùng | Bẫy |
|---|---|---|---|
| **Maven** | GAV release trong hosted | Chuyển vào repo production (nếu dùng staging), mở qua group production, thông báo GAV | Đừng redeploy cùng GAV; `mvn install` chỉ cục bộ |
| **npm** | Package/version đã publish trong hosted | Công bố version, cập nhật dist-tag như `latest` sau phê duyệt hoặc mở nhóm consumer | **dist-tag không phải ACL**: version có thể install trực tiếp nếu repo đã truy cập được |
| **Docker** | Manifest/layers + image tag trong hosted | Promote image, kiểm tra digest, đưa image vào registry/group production, cập nhật deployment digest | **Tag không bảo đảm bất biến**; lưu digest để CD dùng đúng bytes |
| **NuGet** | Package ID/version trên hosted | Expose qua NuGet group/source v3 và release notes | NuGet client cần endpoint v3 phù hợp |
| **PyPI** | Wheel/sdist trên hosted | Expose qua PyPI group Simple API; thông báo version/requirements | `pip` đọc `/simple`; `twine` upload sang endpoint hosted khác |

Ví dụ chuyển npm dist-tag **sau approval**, chỉ trên môi trường và package được phép:

```bash
npm dist-tag add @acme/billing-client@1.4.2 latest \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

Thay đổi dist-tag là **thay đổi metadata về version mặc định**, không che giấu version cũ hoặc chặn `npm install @acme/billing-client@1.4.2` nếu consumer đã có quyền đọc. Quy trình cần cách ly bằng role/repository nếu yêu cầu “chưa duyệt thì tuyệt đối không được đọc”.

## 6. Tính nhất quán: một artifact, nhiều môi trường

Một lỗi kiến trúc thường gặp là **mỗi giai đoạn tự build lại** từ cùng commit:

```text
dev: docker build --> :1.4.2 (digest A)
qa:  docker build --> :1.4.2 (digest B)
prod: docker build --> :1.4.2 (digest C)
```

Dù tên version giống nhau, thời gian build, dependency không pin, base image mutable và compiler environment có thể tạo ra ba binary khác nhau. Các bài test QA không chắc đã kiểm thử đúng bytes đang chạy production.

**Nguyên tắc ưu tiên:** *build once, verify once, promote the same content*. Nếu hệ thống bắt buộc tái build để phát hành, phải có chính sách reproducible builds và đối chiếu checksum/digest trước khi chấp nhận.

### 6.1. Bằng chứng định danh cần lưu

| Định dạng | Định danh logic | Định danh nội dung nên giữ |
|---|---|---|
| Maven | `groupId:artifactId:version[:classifier]` | SHA-256 của POM/JAR/asset chính và signature nếu có |
| npm | `@scope/name@version` | Tarball SHA-256/integrity trong metadata/lockfile, provenance nếu có |
| Docker | `registry/repository/image:tag` | Manifest/index digest `sha256:...`, cân nhắc platform-specific manifest |
| NuGet | Package ID + version | Package checksum và chữ ký nếu áp dụng |
| PyPI | Distribution name + version + wheel tag | Hash của từng wheel/sdist |

Không so sánh Docker image digest với SHA-256 của file tar tải thủ công như hai đại lượng mặc định tương đương; mỗi hệ thống định nghĩa object/digest riêng. Với OCI multi-platform image, **manifest list/index digest** có thể khác digest manifest của từng architecture. CD nên dùng đúng digest có ý nghĩa cho nguồn registry và platform.

### 6.2. Các quality gate nên có trước khi công bố

- Unit/integration tests, kiểm tra API compatibility và migration.
- SCA/container vulnerability scan theo policy và license compliance; không giả định Nexus Repository mặc định thực hiện mọi bước security scan.
- SBOM, chữ ký, provenance/attestation phù hợp với tiêu chuẩn tổ chức.
- Đủ metadata release: source SHA, build ID, version, owner, changelog, checksum/digest.
- Kiểm tra checksum và **readback** trực tiếp từ Nexus bằng danh tính được cấp quyền.
- Đối chiếu retention/backup và khả năng rollback; không xóa candidate quá sớm.
- Approval từ QA, product owner hoặc release manager tùy tác động.

Nếu quality gate không đạt, **dừng công bố**. Không tự đổi policy hosted để chấp nhận upload trùng version; phải xử lý nguyên nhân hoặc tạo release candidate mới.

## 7. Phân quyền theo ba giai đoạn

| Danh tính | Build | Upload candidate | Đọc candidate | Công bố production |
|---|---|---|---|---|
| Developer | Được tạo artifact local | Không nhất thiết được publish prod | Theo repo dev/QA | Không |
| CI builder | Build/test | Chỉ `add` vào hosted incoming/test | Theo nhu cầu test | Không tự động |
| QA / tester | Không cần xây lại | Không cần ghi | Read group QA | Chỉ xác nhận gate |
| Release manager / promotion job | Không cần build lại | Quyền move/promote có kiểm soát (edition hỗ trợ) hoặc thao tác quy trình | Có quyền kiểm tra | Quyền phát hành đã được phê duyệt |
| CD consumer | Không cần build | Không cần ghi | Read group production | Pull/install version/digest được duyệt |
| Nexus admin | Quản trị theo nhiệm vụ | Có quyền cấu hình | Theo nhiệm vụ | Không nên dùng tài khoản admin cho pipeline thường ngày |

Trong Nexus, quyền repository thường bao gồm `browse`, `read`, `add`, `edit`, `delete` và quyền quản trị. Tên quyền thực tế cần kiểm tra theo format, repository và content selector. **Không dùng tài khoản `admin` cho CI build**; tách credential theo role, môi trường và tự động thu hồi/rotate theo quy trình.

**Cẩn trọng với anonymous access:** một hosted candidate có thể vô tình truy cập được nếu anonymous role được cấp read/browse rộng. Để có embargo/release gate, thử cả quyền direct hosted URL lẫn group URL bằng tài khoản **được** và **không được** phép.

## 8. Ví dụ end-to-end: Maven release từ CI tới consumer

Một team xây thư viện Java `com.acme.platform:billing-api:1.4.2`.

### 8.1. Tạo artifact

Build/test trong CI:

```bash
mvn -B -ntp -s ci-settings.xml clean verify
```

Lưu báo cáo unit/integration tests, POM, JAR, SHA-256 và source commit. Nếu kiểm thử chất lượng chưa đạt, không tiếp tục upload.

### 8.2. Upload đến Maven hosted

Khi pipeline dùng `distributionManagement` phù hợp, chạy `mvn deploy`. Cần nhớ: chạy `mvn deploy` sau `verify` có thể **thực hiện lại các phase trước deploy**, tùy cấu hình build. Để thực hành “build once”, nên thiết kế cùng build job/chuỗi lifecycle hoặc dùng cơ chế deploy đúng artifact đã kiểm chứng; không tự lấy mỗi file JAR deploy rời khỏi POM/SBOM.

```xml
<distributionManagement>
  <repository>
    <id>nexus-release-candidate</id>
    <url>https://nexus.example.internal/repository/maven-incoming/</url>
  </repository>
</distributionManagement>
```

Trong `ci-settings.xml`, `servers/server/id = nexus-release-candidate` phải khớp với `repository/id`. Secret lấy từ CI secret store. `maven-incoming` trong ví dụ là **hosted có Version Policy Release**, không phải snapshot; điều đó cho phép staging chuyển sang hosted release khác **cùng version policy** nếu entitlement hỗ trợ.

Sau upload, kiểm tra một POM đã có bằng tài khoản read-only của QA:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_QA_NETRC" \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} bytes=%{size_download}\n' \
  "$NEXUS_URL/repository/maven-incoming/com/acme/platform/billing-api/1.4.2/billing-api-1.4.2.pom"
```

Chỉ thành công khi repo đã chứa đúng artifact và account có quyền. Nếu GET 200 nhưng checksum khác bản đã build, phải điều tra ngay, không công bố.

### 8.3. Công bố sau approval

Trên **licensed edition có Staging**, một pipeline promotion có thể chuyển components được tag từ `maven-incoming` sang `maven-prod-releases` sau khi QA duyệt; việc cấu hình và REST request thực tế phải dựa trên Swagger/tài liệu phiên bản đang chạy.

Với workflow không có staging tích hợp, đừng giả định có một lệnh `promote` mặc định của Maven/Nexus CE. Có thể giữ release trong **hosted đã được duyệt** và chỉ công bố tọa độ + quyền/group consumer sau approval, hoặc xây workflow riêng có kiểm soát. Nếu bản candidate đã nằm trong group production trước approval, không gọi việc đổi trạng thái trong ticket là “cách ly an toàn”.

Ví dụ group đọc chính thức:

```text
https://nexus.example.internal/repository/maven-prod/
```

Sau phê duyệt, consumer thử lại Maven resolution bằng account CD và một **local Maven repository mới** hoặc kiểm chứng HTTP GET đối với đúng POM/JAR. Ghi rõ version release và SHA-256 đã duyệt trong release record.

## 9. Ví dụ ngắn cho npm và Docker

### 9.1. npm: package → upload → chọn version chính thức

```bash
# 1) Tạo và kiểm tra gói
npm ci
npm run build
npm pack --dry-run

# 2) Upload tới hosted theo policy (CHỈ môi trường được phép)
npm publish --tag next \
  --registry=https://nexus.example.internal/repository/npm-hosted/
```

`--tag next` có thể cập nhật dist-tag `next` mà không đổi `latest` ngay. Sau QA/approval, release manager có thể chuyển `latest` sang version đã duyệt, nhưng hãy lưu ý **version đã upload vẫn có thể install trực tiếp** nếu repo accessible. Dist-tag chỉ là định hướng tiêu thụ version, không phải một security gate.

Nếu cần cách ly package chưa duyệt, dùng repository incoming/production với quyền và visibility riêng; tính năng staging move phụ thuộc license và format/policy theo tài liệu Sonatype.

### 9.2. Docker: image → push → công bố digest

```bash
# 1) Build image local
docker build --tag billing-api:1.4.2 .

# 2) Tag và push vào hosted (path-based routing đã cấu hình)
docker tag billing-api:1.4.2 \
  nexus.example.internal/docker-incoming/team/billing-api:1.4.2
docker login nexus.example.internal
docker push nexus.example.internal/docker-incoming/team/billing-api:1.4.2
```

Đường image reference trên dùng Docker **path-based routing** của Nexus 3.83.0+ (cần bật đúng trên self-hosted). Triển khai dùng port connector sẽ có tham chiếu khác; không dùng `/repository/docker-incoming/` như image prefix.

Sau khi qua gate và image được đưa vào nguồn prod phù hợp, CD pull bằng tham chiếu chính xác, ưu tiên digest đã kiểm chứng:

```bash
# <digest> thay bằng giá trị do registry trả sau khi phát hành.
docker pull nexus.example.internal/docker-prod/team/billing-api@sha256:<digest>
```

Đây là ví dụ **placeholder**, không chạy trực tiếp nếu chưa có digest thật. Không coi thao tác `docker tag` là công bố lên Nexus: nó chỉ gán nhãn local. Nếu staging Docker dùng writable member của Docker group, phải kiểm tra hạn chế staging move của Sonatype trước khi thiết kế promotion.

## 10. Thiết kế pipeline CI/CD có cổng rõ ràng

Pipeline có thể được tổ chức theo các stage logic sau:

| Stage | Điều kiện vào | Kết quả | Khi lỗi |
|---|---|---|---|
| **Checkout & resolve** | Source SHA đã chọn, dependencies pin | Build context xác định | Dừng, không release |
| **Build** | Compiler/Node/Docker toolchain hợp lệ | JAR/tarball/image và metadata | Dừng |
| **Verify** | Tests, scan, SBOM/signature theo policy | Quality evidence và hash | Dừng hoặc mở ticket |
| **Upload candidate** | Verify pass, publisher role | Nexus hosted chứa candidate | Retry có kiểm soát nếu tải chưa hoàn tất; không ghi đè release bất biến |
| **Readback** | Artifact có URL/coordinates | Đọc được đúng bytes từ Nexus | Dừng, khoanh vùng URL/quyền/checksum |
| **Approval** | QA/security/release manager đồng ý | Release decision được ghi nhận | Giữ candidate cách ly |
| **Promote / expose** | Có quyền và entitlement hỗ trợ phương án đã chọn | Artifact có ở hosted/group production dự kiến | Dừng CD, không tự mở quyền rộng |
| **Consumer smoke test** | Reader role, môi trường CD test | Maven/npm/Docker tải đúng version/digest | Rollback thay đổi visibility hoặc giữ consumer bản trước |
| **Announce / deploy** | Gate cuối đạt, release notes sẵn sàng | Người dùng/CD biết tọa độ chính thức | Theo dõi và rollback triển khai nếu cần |

**Đây là flow độc lập với vendor CI**. Jenkins/GitLab/GitHub Actions có lệnh và approval semantics khác nhau; Nexus không tự biến một job CI thành được phê duyệt. Tính năng staging tích hợp không thay thế kiểm tra chất lượng hoặc quyết định kinh doanh.

### 10.1. Biểu đồ trình tự và visibility

```mermaid
sequenceDiagram
  participant Dev as Git/Developer
  participant CI as CI Builder
  participant QA as QA/Approver
  participant In as Nexus Incoming Hosted
  participant Pr as Nexus Production Hosted/Group
  participant CD as Consumer/CD
  Dev->>CI: Source commit + version
  CI->>CI: Build, test, scan, hash
  CI->>In: Upload artifact + metadata
  In-->>CI: Accepted, artifact location
  CI->>In: Readback and verify checksum
  CI->>QA: Candidate + evidence
  QA-->>CI: Approve / reject
  alt Approved
    CI->>Pr: Promote/make visible via authorized workflow
    CD->>Pr: Resolve version/digest
    Pr-->>CD: Verified artifact
  else Rejected
    CI->>In: Keep isolated or clean up by policy
  end
```

Thao tác “Promote/make visible” có thể là **move** bằng Staging licensed, hoặc một quy trình có kiểm soát tại hệ thống khác. **Không tự viết script delete/copy blob files**. Với quy trình dùng cùng hosted cho mọi trạng thái, visibility đã tồn tại trước approval và biểu đồ phải được hiểu là gate **theo quy trình**, không phải ACL vật lý.

### 10.2. Thông tin phải đưa vào release record

```text
Product / environment: _____________________________________
Source repo + immutable commit SHA: ________________________
CI job/run ID, toolchain version: ___________________________
Artifact format (Maven/npm/Docker/...): _____________________
Artifact name / GAV / package version / image reference: _____
Build test / scan / SBOM / signature links: _________________
SHA-256 / registry manifest digest: _________________________
Nexus incoming hosted URL/name: ____________________________
Upload timestamp (timezone) / publisher identity: ___________
Readback result + checksum / identity used: _________________
Approval decision / who / when: _____________________________
Promotion method / entitlement / REST job link: _____________
Production hosted + consumer group/registry URL: ____________
Consumer smoke test, resolved version/digest: _______________
Release notes / changelog / team announcement: ______________
Rollback target and last known good artifact: _______________
Backup/retention policy and owner: __________________________
```

## 11. Release, rollback và retention sau khi công bố

**Công bố không phải kết thúc vòng đời artifact.** Nexus hosted giữ dữ liệu để consumer tiếp tục tải, CI/CD cần monitor và backup; cleanup phải tránh xóa release đang dùng.

- **Release immutable:** không dùng cùng một GAV/version/npm version để thay bytes; với Docker, đừng chỉ dựa vào mutable tag cho production.
- **Rollback:** ưu tiên deploy lại **bản version/digest cũ còn được bảo toàn**, không tạo “release cũ” bằng cách re-build source cũ rồi gán lại cùng version.
- **Retention:** candidate có thể dọn ngắn hạn nếu đã được copy/move và không còn cần; bản production, SBOM, signatures và dữ liệu phục hồi có thể phải giữ lâu hơn.
- **Backup và restore:** backup đồng bộ database metadata, blob store, cấu hình và thông tin cần thiết; kiểm thử restore, không coi việc thấy file JAR trên đĩa là đủ.
- **Monitoring:** theo dõi số component, dung lượng blob, rate upload/download, lỗi 401/403/404/409/5xx, certificate, backend latency, kết quả promotion và consumer smoke test.
- **Governance:** thay đổi group membership, quyền và cleanup policy đều có thể ảnh hưởng nhiều người tiêu thụ cùng một lúc, nên cần đánh giá và audit.

Nếu bản sai đã được công bố, lựa chọn sửa phù hợp có thể là **rút quyền truy cập** đến candidate, dừng release hoặc đưa consumer trở lại version/digest đã duyệt. Không chỉnh trực tiếp blob store và không tái sử dụng version release bất biến.

## 12. Sai lầm và cách nhận diện

| Phát biểu/sự cố | Nhận định chính xác | Cách sửa |
|---|---|---|
| “Maven `package` thành công nên người khác đã dùng được.” | `package` tạo file ở local build agent | Cần upload và cấp đường tiêu thụ |
| “Đã chạy `mvn install` nên artifact nằm trên Nexus.” | `install` ghi vào `~/.m2/repository` | Dùng `deploy` vào remote hosted |
| “Nexus Browse thấy artifact tức đã approved.” | Browse cho biết dữ liệu đã lưu, không chứng minh gate | Kiểm tra release decision/quality evidence |
| “Upload vào hosted thì chưa ai đọc được.” | Có thể đọc ngay nếu ACL/group cho phép | Thiết kế repo candidate tách biệt nếu cần embargo |
| “Đặt tên repo incoming đủ để cấm dùng sớm.” | Tên repo không phải cơ chế phân quyền | Phân quyền direct URL và group members |
| “Maven group là đích upload release.” | Maven group phục vụ resolve; hosted nhận deploy | Sửa `distributionManagement` vào hosted |
| “npm `pack` đã gửi tarball cho mọi người.” | `pack` tạo gói ở local | Chạy `npm publish` đúng registry khi được phép |
| “npm dist-tag `next` che được gói chưa duyệt.” | Người có quyền vẫn cài version cụ thể | Cách ly repository/role nếu cần |
| “`docker tag` đưa image lên Nexus.” | Tag chỉ tạo reference local | Phải `docker push` |
| “Docker tag là immutable digest.” | Tag có thể trỏ lại, digest xác định nội dung | Record digest và dùng khi CD |
| “Có license Pro thì tự động có approval workflow.” | Staging cung cấp thao tác; gate do CI/quy trình thiết kế | Tạo phê duyệt rõ ràng và audit |
| “CE có thể gọi staging move API như Pro.” | Staging tích hợp là licensed feature | Dùng phương án được hỗ trợ, không tự thao tác blob |
| “Staging tự đổi Maven SNAPSHOT thành Release.” | Không move giữa hosted khác Version Policy | Tạo version release hợp lệ, thiết kế luồng riêng |
| “Promote Docker image nào cũng được.” | Docker group writable hosted có hạn chế staging move | Kiểm tra topology và entitlement |
| “Cần fix lỗi deploy trùng thì bật Allow redeploy.” | Có thể phá build reproducibility | Sửa version/idempotency, giữ immutable |
| “Consumer pull được nhưng bytes khác cũng coi là đạt.” | Status 200 không chứng minh integrity | So checksum/digest, version và provenance |
| “Xóa candidate ngay sau approval luôn an toàn.” | Có thể còn cần audit, rollback và restore | Áp retention theo vòng đời đã duyệt |

## 13. Các tình huống đánh giá thực tế

### Tình huống A — Maven artifact chưa xuất hiện ở downstream

CI tạo `billing-api-1.4.2.jar`, `mvn verify` pass và artifact có trong `target/`, nhưng team khác không resolve được.

Cách phân tích:

1. Kiểm tra có chạy `mvn deploy` (khác `install`) không?
2. Xác minh `distributionManagement` trỏ hosted, account có `add` và version Release hợp lệ.
3. Trong Nexus Browse/API, artifact có đúng GAV, POM/JAR và checksum không?
4. Hosted có là member của group client dùng không? Có quyền đọc qua group không?
5. Có approval/visibility gate nào chưa hoàn tất không?
6. Thử resolve bằng account consumer từ local Maven repo mới, ghi lại dependency version và checksum.

Kết luận: nếu artifact chỉ nằm trong `target/` hoặc `.m2`, đó là **chưa upload**. Nếu đã ở hosted nhưng không có trong group production, đó là **chưa công bố tới endpoint tiêu thụ** hoặc group/permission sai.

### Tình huống B — npm version được cài trước khi duyệt

CI publish `@acme/ui@2.0.0-rc.1` vào `npm-hosted`, repo nằm trong `npm-group` và cả team có quyền đọc. Release manager chưa duyệt nhưng developer chạy `npm install @acme/ui@2.0.0-rc.1` thành công.

Đây không phải bug: version đã **truy cập được**. `--tag next` chỉ ngăn thay đổi dist-tag `latest` trong một số luồng mặc định, không chặn cài version cụ thể. Nếu quy định cấm hoàn toàn, phải tách incoming group hoặc ACL để chưa duyệt không truy cập được.

### Tình huống C — Docker push xong nhưng Kubernetes deploy sai bytes

CI push `team/api:1.4.2`; QA kiểm thử manifest digest `sha256:A`. Sau đó tag `1.4.2` được push lại và trỏ tới `sha256:B`. Kubernetes pull theo tag nên có thể chạy ảnh khác với QA.

Khắc phục: chính sách tag immutable cho release khi phù hợp, ghi digest approved, trỏ deployment đến `registry/group/team/api@sha256:<digest>` và xác minh digest trên registry production sau promotion. Không coi “tên tag giống nhau” là bằng chứng content giống nhau.

### Tình huống D — Promotion không khả dụng

Team dùng Nexus Community Edition và mong đợi workflow `incoming → UAT → prod` tự move components bằng API staging. Chức năng này thuộc **licensed entitlements**. Team phải xác định license/edition, chọn quy trình được hỗ trợ hoặc dùng một hosted riêng cùng **gate ngoài**. Không tự viết script di chuyển blob files vì database và blob metadata sẽ mất nhất quán.

## 14. Bài thực hành

**Bài lab — một release đi qua ba mốc**

Giả sử hai team dùng Maven và Docker, Nexus có hai môi trường logic candidate và production.

1. **Thiết kế:** vẽ sơ đồ hosted incoming/prod và group đọc cho QA/CD, kiểm tra role đọc/ghi và khả năng staging theo edition.
2. **Build:** từ commit cố định, build Java library `com.acme.training:demo-api:0.1.0` và Docker image `demo-api:0.1.0`; lưu test result, Maven asset SHA-256 và Docker digest.
3. **Upload:** dùng Maven Deploy Plugin tới Maven hosted **lab** và Docker push tới registry **lab**; không đụng repo production. Kiểm tra Browse, manifest/POM và identity upload.
4. **Quality gate:** viết checklist QA, security scan, SBOM, license và người phê duyệt; thử case bị reject và chứng minh consumer production chưa thấy candidate.
5. **Công bố:** trên licensed edition có Staging, dùng luồng staging được tài liệu phiên bản hỗ trợ; nếu không có, mô phỏng approval/visibility bằng repo và quyền trong lab, **không** giả lập API Pro.
6. **Đọc lại:** bằng account CD read-only, resolve Maven từ group production và Docker pull image prod; so tọa độ và checksum/digest với bản QA đã duyệt.
7. **Rollback:** mô tả cách đổi CD về release/digest trước còn tồn tại, và cách tránh republish bytes lên cùng version.
8. **Bàn giao:** điền release record mục 10.2, ghi rõ thành công của từng mốc, không chỉ ghi “publish OK”.

### Câu hỏi tự kiểm tra

1. `mvn package`, `mvn install` và `mvn deploy` khác nhau ở đâu? Tại sao `deploy` có thể bao gồm những phase trước?
2. Artifact được thấy trong Nexus Browse nhưng không trong group consumer. Nó đã upload chưa? Đã công bố chưa?
3. Khi hosted incoming nằm trong group production, liệu tên “incoming” đủ bảo đảm embargo không?
4. npm `pack` so với `publish` khác nhau thế nào? `--tag next` có phải cơ chế hạn chế quyền không?
5. Vì sao `docker tag` không thay thế `docker push`? Khi nào Docker build có thể push luôn?
6. Maven `distributionManagement` nên trỏ hosted hay group? Tại sao?
7. Nêu cách xác minh consumer đã nhận **đúng binary** chứ không chỉ nhận HTTP 200.
8. Khi nào chức năng Staging tích hợp của Nexus dùng được? Giới hạn chuyển SNAPSHOT/Release là gì?
9. Vì sao không được coi Docker writable member group là điểm có thể staging move tùy ý?
10. Nếu release đã publish nhưng QA fail, cách ngăn CD dùng version đó là gì trong hai mô hình: cùng hosted/group và hosted riêng?
11. Vì sao “build once, promote same content” có giá trị hơn rebuild theo môi trường?
12. Bạn sẽ ghi những trường nào trong release record để hỗ trợ audit, rollback và khôi phục?
13. Vì sao không nên bật Allow redeploy để sửa nhầm một release đã được tiêu thụ?
14. Cho một pipeline có ba thông báo `BUILD SUCCESS`, `Upload OK`, `Release Approved`: mỗi thông báo chứng minh điều gì và chưa chứng minh điều gì?

## 15. Nguồn chính thức

Các URL sau dùng để đối chiếu khái niệm và thao tác theo phiên bản, đặc biệt vì staging, Docker routing và writable group phụ thuộc edition/entitlement.

1. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle) — khác biệt `package`, `verify`, `install` và `deploy`.
2. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — `distributionManagement`, Maven Deploy Plugin và deploy-file.
3. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — hosted/proxy/group và thao tác tạo repo.
4. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — group member/order và quyền truy cập qua group.
5. [Sonatype — Staging](https://help.sonatype.com/en/staging.html) — licensed staging, incoming/UAT/prod, component tagging, move và giới hạn.
6. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — chuyển trạng thái artifact và quyền theo môi trường.
7. [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html) — npm hosted/group writable, registry và publish.
8. [Sonatype — Pushing Images](https://help.sonatype.com/en/pushing-images.html) — Docker tag/push tới hosted.
9. [Sonatype — Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html) — điều kiện licensed writable group và hạn chế staging move.
10. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html) — routing Docker registry.
11. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — version/write policy, group membership và quyền.
12. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — release/snapshot, cleanup và quản trị kho.

> **Tiêu chí hoàn thành:** Phân biệt được **artifact đã tạo**, **artifact đã có trong Nexus**, và **artifact được cho phép bên tiêu thụ sử dụng**. Mỗi mốc phải có bằng chứng, owner và xử lý khi thất bại. Một release chỉ được coi là hoàn thành sau khi consumer dùng đúng endpoint/role và xác minh đúng version/digest đã phê duyệt.
