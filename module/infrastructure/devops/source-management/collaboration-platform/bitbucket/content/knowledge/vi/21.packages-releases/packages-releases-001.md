# Phân biệt tag Git, Downloads, pipeline artifact và package registry

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, cùng một bản phát hành `v1.4.0` có thể xuất hiện ở bốn nơi: một **Git tag** trong repository, một tệp `api-service-1.4.0.zip` trong **Downloads**, một JAR ở **Pipelines artifacts**, và một gói có phiên bản trên **package registry**. Chúng liên quan tới release, nhưng **lưu trữ các đối tượng khác nhau**, có vòng đời, định danh và phân quyền khác nhau.

Bài học thuộc chương **Gói và bản phát hành**, module `COLLABORATION_BITBUCKET`: tổ chức cộng tác qua workspace/repository Git, branch, pull request, code review, merge checks, Pipelines, webhook, runner và phát hành an toàn. Sau bài, người học:

- Phân biệt **mốc mã nguồn**, **tệp tải về theo repository**, **đầu ra tạm của CI** và **gói version hóa cho package manager**.
- Biết tạo, kiểm tra và đẩy annotated Git tag gắn đúng commit.
- Biết Downloads API list/upload/get/delete, đặc biệt nguy cơ **ghi đè khi trùng filename**.
- Khai báo artifacts trong `bitbucket-pipelines.yml` và hiểu thời hạn lưu **14 ngày**.
- Nhận diện registry tích hợp **Bitbucket Packages** và registry ngoài, quyền truy cập, tên/version và digest.
- Không nhầm **Git tag** với **OCI image tag** hoặc **npm dist-tag**.
- Thiết kế luồng `commit → Git tag → CI → artifact → Downloads/registry → deployment` có bằng chứng kiểm thử và checksum.
- Chọn nơi lưu trữ phù hợp với tình huống, điều tra lỗi thiếu package, sai phiên bản và artifact hết hạn.

> **Phạm vi:** Bitbucket **Cloud**, không tự áp dụng cho Bitbucket Data Center. Packages là tính năng theo plan; loại gói, giá và giao diện có thể thay đổi. Ví dụ workspace/repo và tên artifact giả định. Không chạy lệnh ghi Git ref, upload/publish package hoặc deploy lên môi trường thật khi chưa được ủy quyền.

## 2. Bốn lớp dữ liệu trong một release

Giả sử nhóm phát triển Java `api-service` trên repository `nhom-san-pham/api-service`, đã review PR và merge vào `main`. Nhóm phát hành `1.4.0`:

```text
Git repository
    |
    +-- Commit C (source code đã review)
    |        |
    |        +-- Git tag v1.4.0 ----------- ĐÁNH DẤU SOURCE REVISION
    |        |
    |        +-- Bitbucket Pipelines theo tag
    |                 |
    |                 +-- compile / test / package
    |                 +-- target/api-service-1.4.0.jar
    |                              |
    |                       PIPELINE ARTIFACT
    |                       (lưu 14 ngày)
    |                              |
    |                    +---------+----------+
    |                    |                    |
    |                    v                    v
    |               DOWNLOADS             PACKAGE REGISTRY
    |               JAR / ZIP             Maven / OCI / npm...
    |               SHA256SUMS            version + metadata
    |                    |                    |
    +--------------------+--------------------+
                         |
                 Consume / Deploy
                 xác minh digest + provenance
```

Đặt bốn câu hỏi riêng:

1. **Git tag:** Phiên bản này xuất phát từ **commit mã nguồn nào**?
2. **Downloads:** Người dùng cần **tải tệp cụ thể nào**?
3. **Pipeline artifact:** Bước CI vừa tạo **file nào** để step sau sử dụng hoặc người phát triển điều tra?
4. **Package registry:** Ứng dụng/package manager sẽ **install/pull gói nào theo version hoặc digest**?

Không có cơ chế nào tự động thay thế cơ chế khác. Tag Git **không chứa binary đã build**; artifact CI **không tự trở thành package version**; Downloads **không là Maven registry**; package registry **không tự tạo Git tag**.

## 3. Bảng so sánh trung tâm

| Tiêu chí | Git tag | Repository Downloads | Pipeline artifact | Package registry |
| --- | --- | --- | --- | --- |
| Lưu gì? | Git ref trỏ tới commit hoặc annotated tag object | Tệp theo tên, gắn với repository | Tệp/thư mục sinh ra từ pipeline step | Package/image, version, manifest/metadata |
| Ví dụ | `v1.4.0` → commit C | `api-service-1.4.0.zip` | `target/api-service-1.4.0.jar` | Maven `com.example:api-client:1.4.0` |
| Mục đích | Mốc source release | Phân phối file tải thủ công | Truyền build output và debug CI | Consume gói qua Maven/npm/Docker/... |
| Định danh | Tag name + Git SHA | Repository + filename | Run/step + artifact name/path | Package name + version hoặc image digest |
| Có tự tạo khi CI pass? | Không | Không | Chỉ khi step khai báo artifacts | Không; cần bước publish |
| Thời gian lưu | Theo quản trị Git refs | Cho tới khi xóa/ghi đè hoặc theo policy | **14 ngày** sau step tạo | Theo registry plan/retention |
| Tự cài từ package manager? | Không | Không | Không | **Có** |
| Rủi ro | Gắn nhầm SHA, di chuyển/xóa tag | Upload trùng tên **ghi đè** | Hết hạn/sai path/không truyền step | Scope thiếu, mutable tag, version không khớp |
| Phù hợp lưu bản phát hành lâu dài? | Mốc nguồn mã: có | Tệp đơn giản, tùy retention | **Không** | Có, nếu registry/retention đáp ứng |

**Đừng nhầm ba chữ “tag”:** `refs/tags/v1.4.0` trong Git, `image:1.4.0` trong container registry và npm `dist-tag latest` là **những đối tượng độc lập**.

## 4. Git tag: mốc của lịch sử mã nguồn

### 4.1. Tag trỏ vào commit, không phải tệp JAR

Git tag đánh dấu một điểm trong lịch sử repository. Khác với branch `main` tiến lên sau push mới, tag release **nên giữ nguyên** theo chính sách để việc kiểm toán truy ngược về cùng một mã nguồn.

```text
main: A --- B --- C --- D
                  |
                  +-- refs/tags/v1.4.0
```

Commit `D` được thêm vào `main` không làm tag `v1.4.0` tự dịch theo. Tuy nhiên Git ref vẫn **có thể bị xóa hoặc bị force-update** nếu quyền/policy cho phép; tính bất biến cần kiểm soát ở quy trình và quyền.

### 4.2. Annotated, lightweight và signed tags

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Annotated** | `git tag -a v1.4.0 -m "Release v1.4.0" <sha>` | Git tag object lưu message, tagger, thời gian; nên dùng cho release có audit. |
| Lightweight | `git tag v1.4.0 <sha>` | Ref đơn giản, ít metadata. |
| Signed annotated | `git tag -s v1.4.0 -m "Release v1.4.0" <sha>` | Chữ ký hỗ trợ xác minh nguồn tạo tag. |

Bitbucket Cloud hỗ trợ tạo/hiển thị **annotated tags** qua giao diện; Git hỗ trợ lightweight tags nhưng cách hiển thị trong UI có thể khác. Khi phát hành chính thức, nên ưu tiên annotated tag.

### 4.3. Kiểm tra và đẩy tag đúng commit

```bash
# Các lệnh đọc có thể chạy tại clone được phép:
git fetch origin
git log -5 --oneline origin/main
git tag --list 'v1.*'
git show --no-patch --format=fuller <approved-commit-sha>

# Tạo local annotated tag (thao tác ghi local):
git tag -a v1.4.0 <approved-commit-sha> -m "Release v1.4.0"
git show --no-patch v1.4.0
git rev-parse v1.4.0^{commit}

# Chỉ thực hiện khi được cấp quyền ghi ref remote:
git push origin refs/tags/v1.4.0
```

`git push origin main` không mặc nhiên đẩy mọi tag. Nếu release `v1.4.0` đã publish, đừng force-update tag để “sửa bản cũ”: tạo `v1.4.1` từ commit đã được sửa/review là hướng thường an toàn hơn.

### 4.4. Tag có thể kích hoạt Pipelines nhưng không tự publish

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  tags:
    "v*":
      - step:
          name: Verify tagged Java release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - java -version
            - mvn -B -ntp clean verify
```

Cấu hình `tags: "v*"` chọn **lúc chạy CI**. Nó **không tự upload JAR lên Downloads**, không tạo package registry entry và không chứng minh chính sách phê duyệt release đã đạt. Để có binary, cần bước build/artifact/publish riêng.

## 5. Downloads: kho tệp tải xuống gắn với repository

### 5.1. Downloads khác Git Source và tag

Repository **Downloads** lưu những tệp mà người dùng hoặc hệ thống muốn tải trực tiếp: `.zip`, `.tar.gz`, `.jar`, installer, checksum, release notes. Nó nằm ở khu vực riêng của repository, không phải Git commit/tree.

```text
Repository nhom-san-pham/api-service
  Tags:
    v1.3.0
    v1.4.0

  Downloads:
    api-service-1.3.0.zip
    api-service-1.4.0.zip
    SHA256SUMS-v1.4.0.txt
    RELEASE_NOTES-v1.4.0.md
```

**Source → Open Raw** lấy nội dung file nằm trong Git tree tại revision đang xem; **Downloads** lấy tệp được upload riêng. Một tệp trong Downloads không tự có dependency metadata cho `mvn install` hoặc `npm install`.

### 5.2. Upload trùng tên sẽ **thay file cũ**

Theo REST API của Atlassian, **POST Downloads với filename đã tồn tại thì tệp đang có bị thay thế**. Đây là rủi ro release lớn nếu dùng tên cố định `latest.jar`. Do đó:

- Đặt tên chứa version/kiến trúc và thêm checksum: `api-service-1.4.0-linux-amd64.tar.gz`.
- Trước khi upload, kiểm tra tệp đã tồn tại và so digest nếu policy yêu cầu bất biến.
- Phân quyền upload/xóa tối thiểu; không cho mọi PR branch tự động publish vào Downloads.
- Không dùng Downloads để chứa secrets, bản dump production hoặc file không được phép chia sẻ.
- Với retention/backup/immutability nghiêm ngặt, đánh giá thêm registry hoặc object storage chuyên dụng.

### 5.3. REST API Downloads

```text
GET    /2.0/repositories/{workspace}/{repo_slug}/downloads
POST   /2.0/repositories/{workspace}/{repo_slug}/downloads
GET    /2.0/repositories/{workspace}/{repo_slug}/downloads/{filename}
DELETE /2.0/repositories/{workspace}/{repo_slug}/downloads/{filename}
```

- `GET` list trả danh sách có thể phân trang.
- `POST` nhận `multipart/form-data`, trường `files` chứa một hoặc nhiều file; đây là **thao tác ghi thật**.
- `GET` theo filename có thể trả **HTTP 302 redirect** tới nội dung file thực.
- `DELETE` xóa tệp theo tên; chỉ dùng khi được ủy quyền.

Ví dụ **chỉ đọc danh sách**:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/downloads"
```

Ví dụ **upload** (không chạy trừ khi đã được cấp phép; file `api-service-1.4.0.zip` phải có thật trong working directory):

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  --form "files=@api-service-1.4.0.zip" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/downloads"
```

Ví dụ đường tải:

```text
GET https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/downloads/api-service-1.4.0.zip
    -> có thể HTTP 302 -> storage URL chứa file
```

Với private repo, token cần scope và repo permissions phù hợp. Tài liệu REST hiện ghi ví dụ API Token scopes **`read:repository:bitbucket`** để đọc và **`write:repository:bitbucket`** để upload/xóa. Vì GET Downloads redirect sang storage host khác, **không gửi Authorization header sang domain lạ một cách không kiểm soát**; dùng HTTP client tuân thủ quy tắc redirect an toàn.

### 5.4. Downloads có hết hạn sau 14 ngày không?

Quy tắc **14 ngày** là của **Pipelines artifacts**, **không phải quy tắc mặc định của Downloads**. Downloads tồn tại theo chính sách repository/storage và có thể bị xóa hoặc ghi đè. Không gọi nó là kho bất biến vô thời hạn, và không bỏ qua retention/backup nếu cần lưu phần mềm nhiều năm.

## 6. Pipeline artifacts: đầu ra tạm của CI

### 6.1. Dùng artifacts để làm gì?

**Pipeline artifact** là tệp/thư mục mà một **step** tạo ra và khai báo cho Bitbucket lưu sau step để:

- Step sau dùng chính output build trước (không cần build lại).
- Developer/reviewer tải JAR, kết quả test, báo cáo hoặc log qua **Pipelines → run → Artifacts**.
- Truy vết run/commit khi debug một PR hoặc một bản phát hành.

Artifact gắn với **pipeline run/step**, không phải một bản phát hành dài hạn và không có Maven/npm/OCI package coordinates.

### 6.2. YAML minh họa: build một lần, chuyển file sang step sau

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
            - sha256sum target/*.jar > SHA256SUMS
          artifacts:
            - "target/*.jar"
            - "SHA256SUMS"
            - "target/surefire-reports/**"
      - step:
          name: Inspect exact build output
          script:
            - ls -lh target
            - test -s SHA256SUMS
            - sha256sum -c SHA256SUMS
```

Ví dụ giả định Maven project có **đúng một JAR chính** dưới `target/` và image có `sha256sum`. Với multi-module, classifier hoặc nhiều JAR, cần chọn tệp chính xác thay vì glob quá rộng. Đường dẫn checksum phải khớp file được chuyển sang step tiếp.

**Khác nhau giữa cache và artifact:**

| Cache | Artifact |
| --- | --- |
| Tăng tốc dependency download/build sau này | Chuyển **output được tạo** giữa steps hoặc tải từ CI |
| Ví dụ `~/.m2/repository` | `target/api-service-1.4.0.jar` |
| Có thể rỗng/hết hạn/được làm mới | Được tạo theo `artifacts` của step |
| Không phải nguồn binary release | Cũng **không** là kho release dài hạn |

### 6.3. Shared, scoped và named artifacts

Bitbucket hỗ trợ **shared artifacts** để step sau dùng theo quy tắc pipeline; **scoped artifacts** tập trung vào kết quả gắn với step và không chia sẻ tương tự; named artifacts giúp phân loại output. Các step parallel không mặc nhiên nhìn thấy artifact của nhau trước khi hoàn thành.

Nếu step kế tiếp không tìm thấy file, kiểm tra:

1. File thực sự tồn tại trước khi step build kết thúc?
2. `artifacts` có đúng glob/đường dẫn tương đối từ clone directory?
3. Artifact là shared hay scoped?
4. Step sau đã yêu cầu download hay tắt download?
5. Steps chạy tuần tự hay trong cùng nhóm parallel?

### 6.4. Artifacts chỉ giữ 14 ngày

Theo Atlassian, **artifact bị xóa sau 14 ngày kể từ khi step tạo nó**. Manual step cần artifact đã hết hạn **không thể được tiếp tục** trong pipeline run cũ.

```text
Ngày 1 : CI tạo JAR -> artifact lưu tại Bitbucket Pipelines
Ngày 3 : Manual deploy -> còn artifact, có thể dùng
Ngày 16: Manual deploy -> artifact đã hết hạn, run cũ không dùng được
```

Với yêu cầu retention lâu dài và rollback sau nhiều tuần/tháng, hãy xuất bản binary được xác minh sang **package registry hoặc storage có version bất biến và retention phù hợp**. Không phụ thuộc vào Pipelines artifact 14 ngày làm bản release production duy nhất.

## 7. Package registry: gói có tên/version theo hệ sinh thái

### 7.1. Registry không chỉ là một thư mục file

**Package registry** cung cấp API/protocol dành cho package managers và container runtimes: Maven/Gradle lấy JAR/POM theo `groupId:artifactId:version`; npm lấy package có scope/version; Docker/OCI lấy image theo tên/tag hoặc digest. Registry có metadata và quy tắc quyền riêng.

Nơi lưu có thể là **Bitbucket Packages** tích hợp hoặc hệ thống bên ngoài như Artifactory, Nexus, ECR, GHCR, Azure Artifacts. Bitbucket Pipelines có thể làm client **publish** vào registry được cấu hình; chạy CI thành công không tự gửi package.

### 7.2. Bitbucket Packages đã hỗ trợ nhiều định dạng

Theo tài liệu hiện hành của Atlassian, Bitbucket Cloud Packages hỗ trợ:

- **Container (Docker/OCI)** images.
- **Apache Maven** packages.
- **npm** packages.
- **NuGet** packages.
- **PyPI** packages.

Đây là tính năng theo plan **Standard và Premium**, với giới hạn dung lượng/lưu lượng và điều kiện workspace/billing cụ thể. Không mặc định có trên Free; trước khi thiết kế CI, kiểm tra workspace có tab **Packages**, điều kiện Atlassian organization, plan và quota thực tế. Atlassian đã mở rộng Maven/npm trong năm 2026; kiến thức cũ cho rằng Bitbucket Cloud không có registry không còn chính xác.

### 7.3. Quyền Private/Internal và token scopes

Tại Bitbucket Packages:

- Package **liên kết với một repository** trong workspace.
- Mặc định là **Private**; truy cập theo quyền của repository liên kết.
- Có thể chọn **Internal**, cho các thành viên workspace đọc package mà **không cần được quyền đọc source repository**; điều này mở rộng phạm vi đọc binary/metadata và phải được phê duyệt.
- Quyền publish vẫn cần người dùng/identity và scope phù hợp, không tự đến từ việc được xem package.

API Token scopes thường dùng theo tài liệu Packages:

- `read:package:bitbucket`: đọc/cài/pull package.
- `write:package:bitbucket`: publish gói (cùng những quyền cần thiết).
- Trong Bitbucket Pipelines, biến native `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` được cung cấp trong ngữ cảnh được hỗ trợ để xác thực registry.

**Không nhầm** `read:repository:bitbucket` cho Git/Downloads với `read:package:bitbucket` cho Packages. Không đưa registry token vào Git, `.npmrc`, Maven settings chứa literal secret hoặc build artifact.

### 7.4. Bảng đối tượng package phổ biến

| Hệ sinh thái | Định danh | Lệnh dùng thông thường | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Maven | `com.example:api-client:1.4.0` | `mvn deploy`, `mvn dependency:get` | POM, repository URL, credentials |
| npm | `@team/ui-components@1.4.0` | `npm publish` / `npm install` | Scoped registry, version, token |
| OCI | `image:1.4.0` hoặc digest `sha256:...` | `docker push` / `docker pull` | Manifest, digest, tag immutability |
| NuGet | Package ID + version | `dotnet nuget push` / restore | Feed, credentials, namespace |
| PyPI | Distribution + version | `twine upload` / `pip install` | Index URL, distribution metadata |

Một `.zip` ở Downloads không tự được `npm install` hoặc `docker pull` tìm ra. Mỗi client dùng **protocol và endpoint** của loại registry tương ứng.
## 8. Maven registry: ví dụ package Java có version

### 8.1. Package coordinates và Git tag là hai dữ liệu độc lập

Trong Maven, package được định danh bằng `groupId`, `artifactId` và `version`, chẳng hạn:

```xml
<!-- Trích đoạn pom.xml minh họa -->
<groupId>com.example</groupId>
<artifactId>api-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Trong Git có thể có tag `v1.4.0`, nhưng **Git tag không tự sửa phiên bản trong POM**. Quy trình release nên kiểm tra `pom.xml` tại commit có tag khớp với bản sẽ publish. Nếu không, Maven package `1.4.0` có thể được tạo từ mã thực chất là `1.3.9`.

### 8.2. Registry endpoint Maven của Bitbucket Packages

Theo hướng dẫn Atlassian, URL Maven packages của một workspace dùng dạng `https://maven.apkg.io/<workspace-slug>`. Ví dụ snippet trong `pom.xml`:

```xml
<!-- Phần phân phối, không chứa username hoặc token -->
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/nhom-san-pham</url>
  </repository>
</distributionManagement>
```

Trong Maven, `settings.xml` xác định credential tương ứng với `server.id = bitbucket-packages`. Giá trị username/password phải được cấp **từ secret manager hoặc biến an toàn của CI**, không commit vào Git hay in ra log. Với Pipelines, tham khảo `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` trong tài liệu tích hợp.

Trước khi publish, Bitbucket hướng dẫn tạo **package entry** trong giao diện: **Create → Package → Maven**, điền `groupId`/`artifactId`, chọn linked repository và quyền **Private/Internal**. Các menu có thể thay đổi theo UI và plan.

Khi đã có package và credentials phù hợp, Maven dùng:

```bash
# GHI package/version lên remote Maven registry; chỉ chạy khi được cấp phép.
mvn -B -ntp -s settings.xml deploy
```

**Phân biệt hai chữ “deploy”:** `mvn deploy` là **đẩy artifact vào Maven repository** trong Maven lifecycle; `deployment: production` của Bitbucket Pipelines là step **triển khai ứng dụng tới một environment**. Publish JAR lên registry **không tự deploy** application.

### 8.3. Cài package vào ứng dụng khác

Một dự án tiêu thụ package khai báo repository Maven và dependency:

```xml
<!-- Các đoạn minh họa trong pom.xml của ứng dụng tiêu thụ -->
<repositories>
  <repository>
    <id>bitbucket-packages</id>
    <url>https://maven.apkg.io/nhom-san-pham</url>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>api-client</artifactId>
    <version>1.4.0</version>
  </dependency>
</dependencies>
```

Maven/Gradle đọc metadata của registry, không đọc thư mục Downloads. Nếu Bitbucket Packages báo package không thấy, kiểm tra **repository liên kết, package được tạo, Maven coordinates, URL workspace, scope token và quyền Private/Internal**.

### 8.4. Provenance khi publish từ Pipelines

Atlassian cho biết phiên bản gói publish bằng native Bitbucket Pipelines authentication có thể hiển thị liên kết đến **pipeline tạo phiên bản**. Đây là manh mối tốt để đối chiếu build/test, nhưng không đủ thay thế checksum, chữ ký hoặc mapping rõ ràng từ Git tag tới package version.

## 9. Docker/OCI tags, npm dist-tags và Git tags không giống nhau

Giả sử có ba chuỗi cùng nhìn như một bản phát hành:

```text
Git:
  refs/tags/v1.4.0 -> source commit C

OCI container:
  registry.example.invalid/team/api-service:1.4.0
  tag 1.4.0 -> image manifest digest D

npm:
  @team/ui-components@1.4.0
  dist-tag latest -> một version npm được chọn
```

**Không tự đồng bộ:** Một Git tag `v1.4.0` không đẩy image; một image tag `:1.4.0` không bảo đảm image được build từ Git commit C. Một npm `dist-tag latest` cũng không phải Git ref và có thể được thay đổi độc lập với phiên bản package.

Với OCI, ưu tiên ghi lại **digest `sha256:...`** cho hệ triển khai. Nếu tổ chức muốn bảo đảm một image tag không bị đổi sau publish, kiểm tra **immutable tags** trên Bitbucket container registry và cấu hình phù hợp với policy; đây là kiểm soát **container tag**, không tự bảo vệ Git tag.

Ví dụ phân biệt cách tham chiếu:

| Nơi | Tham chiếu | Ý nghĩa |
| --- | --- | --- |
| Git | `refs/tags/v1.4.0` | Mốc nguồn mã |
| OCI | `api-service:1.4.0` | Alias đến manifest, có thể mutable tùy policy |
| OCI | `api-service@sha256:<digest>` | Nội dung image xác định bằng digest |
| npm | `@team/ui-components@1.4.0` | Package version |
| npm | `@team/ui-components@latest` | Phiên bản do dist-tag `latest` chỉ định |

Trong một release audit, phải lưu **cả commit SHA và binary digest** thay vì chỉ trông vào tên phiên bản.

## 10. Quy trình mẫu: từ PR đến package được phát hành

### 10.1. Các bước theo thứ tự

1. Developer tạo branch, mở PR, code review, sửa comment và đạt **merge checks** trên nhánh đích.
2. Chọn **full commit SHA** đã merge và kiểm thử; không chỉ ghi tên `main` đang di động.
3. Người/bot có quyền tạo **annotated Git tag** như `v1.4.0` tại commit đó.
4. **Tag pipeline** chạy compile, test, quality/security checks và tạo binary.
5. Pipeline tính **SHA-256 checksum** hoặc đọc container digest, gắn metadata commit/tag/build.
6. Lưu binary thành **Pipelines artifact** để truyền giữa steps và làm bằng chứng ngắn hạn.
7. Sau approval và quyền publish được xác minh, **chọn một đích chính thức**:
   - **Downloads** cho file cài đặt/ZIP cần người dùng tải.
   - **Package registry** cho Maven/npm/NuGet/PyPI/OCI cần package manager.
8. Ghi tên package, version/digest, URL, pipeline run, người publish và ticket release vào bản ghi phát hành.
9. Triển khai **đúng binary đã xuất bản** vào staging, test sức khỏe, rồi production qua manual gate/deployment permissions nếu chính sách yêu cầu.
10. Giám sát và chuẩn bị rollback bằng artifact/release version còn được lưu, không phụ thuộc file CI đã hết hạn.

```text
PR approved + merge checks
        |
        v
Approved commit C ---- annotated Git tag v1.4.0
        |                         |
        +-------------------------v
                           Pipelines tag trigger
                            build / test / scan
                                   |
                           CI artifact + digest
                                   |
                        Publish permission gate
                                   |
                    +--------------+--------------+
                    |                             |
                Downloads                   Package registry
                ZIP + SHA256                package v1.4.0
                    |                             |
                    +--------------+--------------+
                                   |
                         Deployment / consume
                         verify digest + audit
```

### 10.2. Pipeline YAML: build/test khi push Git tag, chỉ inspect artifact

Đây là **mẫu không publish**, phù hợp học cấu trúc an toàn trên repository Maven có `pom.xml` tại root và JAR được tạo trong `target`:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  tags:
    "v*":
      - step:
          name: Verify and package tagged release
          caches:
            - maven
          script:
            - test -n "$BITBUCKET_TAG"
            - echo "Checking release tag $BITBUCKET_TAG"
            - java -version
            - mvn -B -ntp clean verify
            - sha256sum target/*.jar > SHA256SUMS
          artifacts:
            - "target/*.jar"
            - "target/surefire-reports/**"
            - "SHA256SUMS"

      - step:
          name: Manual inspection only
          trigger: manual
          script:
            - ls -lh target
            - test -s SHA256SUMS
            - sha256sum -c SHA256SUMS
            - echo "Artifact verified; no external publish"
```

**Điều kiện ví dụ:** Cần đúng một JAR chính; nếu tạo nhiều tệp trong `target/*.jar`, hãy chọn đúng tên file để tránh trộn binary gốc, sources JAR, test JAR hoặc shaded JAR. Artifact chỉ xuất hiện nếu script thành công và path tồn tại. Với Git tag `v1.4.0`, `BITBUCKET_TAG` phản ánh tag; vẫn cần đối chiếu `BITBUCKET_COMMIT` và POM version.

Bước manual **không triển khai** và cũng **không upload Downloads/registry**. Nếu run đã quá 14 ngày và phụ thuộc artifact, không thể tiếp tục manual step cũ.

### 10.3. Publish phải là bước ghi được ủy quyền riêng

Ví dụ luồng production được tổ chức phê duyệt:

```text
Build step:
    - verify + test + scan
    - tạo JAR
    - ghi commit, image/toolchain version, checksum
    - export artifact cho step sau

Publish step:
    - kiểm tra tag / package version / source commit khớp nhau
    - kiểm tra binary và digest
    - dùng token Write ít quyền nhất
    - kiểm tra version/filename đã tồn tại
    - publish vào Downloads HOẶC đúng package registry
    - ghi kết quả upload và package URL

Deployment step:
    - lấy đúng package version/digest được approve
    - deployment variables + manual gate + IAM
    - smoke tests / health / rollback record
```

Không đặt `mvn deploy`, `npm publish` hoặc `curl POST downloads` trong `pipelines.default` chạy mọi PR khi chưa có bảo vệ, vì thao tác publish thay đổi sản phẩm mà các hệ thống khác có thể đang dùng.

## 11. Kiểm chứng checksum, provenance và tính bất biến

### 11.1. Cùng tên không bảo đảm cùng nội dung

```text
Git tag v1.4.0 -> commit C
CI run #101 -> api-service-1.4.0.jar -> SHA256 A
CI run #102 -> api-service-1.4.0.jar -> SHA256 B
```

Khi `A != B`, hai file khác bytes dù tên cùng `v1.4.0`. Nguyên nhân có thể gồm mã khác, dependency không pin, thay đổi môi trường build, timestamp hoặc quy trình đóng gói không reproducible. **Không ghi đè bản phát hành đã được dùng chỉ vì tên file giống nhau**.

| Thông tin provenance | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| Repository | `nhom-san-pham/api-service` | Nguồn Git |
| Git tag | `v1.4.0` | Mốc release |
| Commit | Full SHA commit C | Revision nguồn |
| Pipeline | Build #101 + run URL | Bằng chứng build |
| Toolchain | Maven/JDK và image digest | Tái lập |
| Artifact | `api-service-1.4.0.jar` | File xuất bản |
| SHA-256 | Digest của artifact | Integrity |
| Package | Maven `com.example:api-client:1.4.0` | Danh tính của gói |
| OCI digest | `sha256:...` | Nội dung container chính xác |
| Tests/review | Kết quả test, PR approvals, scan, SBOM | Bằng chứng chất lượng |
| Deployment | Environment, revision, người triển khai | Audit/hỗ trợ rollback |

Checksum giúp xác nhận bytes khớp với checksum đã tin cậy, **không tự xác thực ai đã build** hoặc file gốc không bị thay bằng một checksum giả. Nếu cần supply-chain assurance, phải kết hợp chữ ký/attestation, quyền publish, audit, chính sách registry và secret management.

### 11.2. Không dựa vào `latest` làm bằng chứng duy nhất

- `latest.zip` ở Downloads có thể bị upload lại cùng tên, **ghi đè**.
- `image:latest` trên OCI registry có thể trỏ tới image khác sau push mới.
- npm `dist-tag latest` là alias có thể thay đổi.
- Git branch `main` di chuyển theo commits, không là release ID bất biến.

Chỉ dùng `latest` như nhãn thuận tiện theo policy; đối với deploy/rollback và audit, cần **version cụ thể + digest + commit hash**.

## 12. Quyền truy cập và bảo mật: mỗi đích có phạm vi riêng

| Công việc | Kiểm soát phải kiểm tra | Nguy cơ nếu làm sai |
| --- | --- | --- |
| Đẩy Git tag | Quyền Git repo và quản trị refs/tags | Tag release bị thay/mở tag không được duyệt |
| Xem/tải Downloads | Repo Read và token scope đọc tương ứng | Tải/tiết lộ file private |
| Upload/xóa Downloads | Repo Write và scope ghi Downloads | Ghi đè hoặc xóa binary đã công bố |
| Xem pipeline artifacts | Quyền truy cập pipeline/repository | Rò rỉ logs, fixture, credentials |
| Publish package | Package Write scope và quyền package liên kết repo | Phiên bản không được phê duyệt xuất bản |
| Install/pull package | Package Read và Private/Internal ACL | Binary được đọc ngoài nhóm mong muốn |
| Deploy production | Deployment permissions, IAM dịch vụ đích | Dùng nhầm version hoặc vượt cổng xác nhận |

### 12.1. Tách credential theo nhiệm vụ

- Build/test thường chỉ cần **Read** dependencies và repository.
- Publish package phải có quyền **Write chỉ đúng registry/package**.
- Deployment production dùng **credential theo environment** và quyền provider tối thiểu.
- Dùng **secured variables** hoặc identity được Bitbucket tích hợp; không ghi token vào code, `.npmrc`, `settings.xml`, artifacts hoặc logs.
- Chặn CI từ PR chưa tin cậy truy cập token publish/deploy.
- Rà soát `bitbucket-pipelines.yml`, runner, script và pipes như mã có thể thực thi.

### 12.2. Packages Private/Internal không giống private Git repo

Một gói **Internal** có thể được thành viên workspace đọc mà họ **không có quyền xem mã nguồn** trong repository liên kết, nếu admin cấu hình như vậy. Đây là lựa chọn hợp lý cho thư viện dùng chung nhưng cần kiểm tra binary/metadata có chứa dữ liệu nhạy cảm không. Không tự mở Internal chỉ vì một người dùng không thể install package.

### 12.3. Quota, retention và chi phí registry

Bitbucket Packages có hạn mức storage và network theo Standard/Premium; registry ngoài có chính sách riêng. Theo dõi số phiên bản, kích thước ảnh OCI, dependency downloads, egress, cleanup và thay đổi plan. Xóa repository có thể ảnh hưởng đến packages liên kết và thời gian lưu dữ liệu theo chính sách Atlassian; không coi một kho package là backup duy nhất.

Không ghi giá cố định vào tài liệu vận hành dài hạn nếu chưa đối chiếu trang billing của workspace ở thời điểm thực tế.

## 13. Ma trận chọn nơi lưu theo mục tiêu

| Nhu cầu | Nên chọn | Vì sao |
| --- | --- | --- |
| Đánh dấu commit đã được phát hành | **Annotated Git tag** | Truy vết source revision |
| Người dùng tải một tệp ZIP/installer | **Downloads** hoặc object storage được quản lý | Có file và URL trực tiếp |
| Chuyển JAR giữa hai steps trong run CI | **Pipeline artifact** | Truyền output ngắn hạn |
| Lưu log/test XML để debug sau PR | **Pipeline artifact** | Gắn với step/run, không giữ mãi |
| Chia sẻ Java library cho nhiều dự án | **Maven registry** | Maven coordinates, dependency resolution |
| Chia sẻ component JavaScript | **npm registry** | Package manager và version |
| Phân phối container image cho Kubernetes | **OCI registry** | Digest/tag, manifest, pull |
| Phục hồi release sáu tháng trước | **Registry/storage có retention phù hợp** | Artifacts CI chỉ 14 ngày |
| Đảm bảo bản deploy từ commit nào | **Tag + CI provenance + package digest** | Liên kết source với bytes |
| Theo dõi binary đã phát đến ai | **Registry/storage với access/audit policy phù hợp** | Không chỉ dựa vào tên file |

## 14. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Tạo tag nhưng không có JAR | Tag chỉ đánh dấu commit, chưa build | Kiểm tra Pipelines tag trigger và lệnh package |
| `git push origin main` không hiện tag trên Bitbucket | Push branch không push tag | Đẩy ref tag riêng khi có quyền |
| Git tag trỏ commit khác binary | Tag nhầm SHA hoặc pipeline không chạy đúng revision | Đối chiếu full SHA, pipeline run và provenance |
| Downloads trống dù CI xanh | Chưa có bước upload rõ ràng | Phân biệt `artifacts` với Downloads |
| File Downloads bị đổi dù tên vẫn như cũ | Upload cùng filename thay file | Versioned filename, checksum và policy cấm overwrite |
| Downloads API trả 302 | Endpoint đang redirect tới file thực | Dùng client follow redirect an toàn, không gửi token sang host lạ |
| Downloads trả 403/404 | Thiếu quyền Repo Read, scope, tên/path sai | Xem token scopes và URL filename |
| Step sau không thấy JAR | Chưa khai báo artifacts, glob sai, scoped không share | Xem artifact logs, download và thứ tự steps |
| Không xem được artifact run cũ | Quá **14 ngày** | Dùng package registry hoặc storage retention dài |
| Manual deployment sau vài tuần không chạy | Artifact đầu run đã hết hạn | Thiết kế release mới với package/digest được lưu |
| Maven `deploy` báo 401 | Sai settings credential, scope hoặc ID | Kiểm tra server ID và token, không log secret |
| Không thấy package Maven `1.4.0` | Chưa tạo package, sai URL/coordinates | Xem Packages UI, repo liên kết, groupId/artifactId/version |
| npm install chọn public registry | Sai `.npmrc` hoặc package scope | Chỉnh registry URL và token theo docs |
| Pull image cùng tag mà bytes khác | Image tag đã đổi | Dùng digest, immutable tag policy |
| Tab Packages không có | Plan/workspace chưa đủ điều kiện | Xác nhận Standard/Premium và workspace setup |
| Người khác đọc package dù không đọc repo | Package được đặt **Internal** | Đánh giá lại scope quyền đọc |
| Release version không khớp source tag | POM/package version khác Git tag | Kiểm tra version mapping trước publish |
| CI xanh nhưng production vẫn cũ | Deploy lấy nhầm package/revision | So package digest và deployment records |
| Chi phí registry tăng | Storage nhiều phiên bản, nhiều downloads | Theo dõi usage, retention và cleanup |

**Thứ tự chẩn đoán:** (1) cần ref hay binary? → (2) build đã tạo file chưa? → (3) file ở artifacts, Downloads hay registry? → (4) còn hạn không? → (5) filename/version/digest đúng không? → (6) quyền/token phù hợp chưa? → (7) deployment dùng đúng bản không?

## 15. Bài thực hành: kiểm chứng mà không publish thật

### 15.1. Bối cảnh và chuẩn bị

Nhóm có repository lab `nhom-san-pham/api-service-lab`, đã bật Pipelines và có `pom.xml`. Người học chỉ có quyền Read/Write trên branch thử nghiệm, **không** được publish vào registry production.

**Mục tiêu:** Đọc và lập bản đồ một release, chạy CI tạo artifact nếu được phép, không tạo/cập nhật Git tag chính thức và không upload package.

### 15.2. Phần A — Ghép dữ liệu vào đúng hệ thống

```text
Source commit:    a1b2c3d... (full SHA)
Git tag:          v1.4.0
Pipeline run:     build #101 on v1.4.0
Pipeline file:    target/api-service-1.4.0.jar
Downloads:        api-service-1.4.0.zip
Maven package:    com.example:api-client:1.4.0
```

| Đối tượng | Lưu nội dung gì? | Nên truy cập ở đâu? |
| --- | --- | --- |
| Git tag | ... | ... |
| Pipeline artifact | ... | ... |
| Downloads file | ... | ... |
| Maven registry package | ... | ... |

**Đáp án:** Tag là ref/commit; artifact là output gắn run/step; Downloads là file theo repository; Maven package là version theo coordinates. Những đối tượng này không tự đồng bộ nội dung.

### 15.3. Phần B — Đọc giao diện, chỉ thao tác read-only

1. Mở repository lab, xem **Commits/Tags** để ghi tag và full commit hash nếu có.
2. Mở **Downloads** để ghi tên tệp hiện có, không upload.
3. Xem một **Pipelines run → Artifacts**, ghi commit, step và artifact paths.
4. Nếu workspace có **Packages**, xem package type, version, linked repository và access **Private/Internal**.
5. Nếu chưa có Packages do plan, ghi rõ điều kiện thiếu; **không mua gói hoặc tự bật quyền** để hoàn thành bài.
6. Đối chiếu tên version với SHA/checksum và xác minh đã đủ provenance chưa.

### 15.4. Phần C — Chạy build lab chỉ tạo artifact

Nếu được cấp quyền sử dụng CI trong repo lab:

1. Tạo branch thử nghiệm, sử dụng YAML mục 10.2 sau khi **đổi trigger sang `custom`** nếu bạn không được phép đẩy Git tag.
2. Chạy pipeline bằng quyền được cấp; xác nhận `mvn clean verify` đã chạy test.
3. Kiểm tra `target/*.jar` và `SHA256SUMS` thực sự xuất hiện trong artifacts.
4. Tải JAR và SHA256SUMS trong thời hạn được phép, đối chiếu checksum ở máy lab.
5. Giải thích tại sao file đó **không** xuất hiện trong Downloads/Packages.
6. Nếu JAR không có hoặc tests fail, sửa project/script; đừng bỏ tests để ép trạng thái xanh.
7. Không đưa dữ liệu khách hàng, token hoặc log chứa secret vào artifacts.

### 15.5. Phần D — Quyết định nơi lưu

| Nhu cầu | Chọn gì? | Lý do |
| --- | --- | --- |
| Một người dùng muốn tải installer | Downloads/storage phù hợp | URL trực tiếp tới tệp |
| Hai dịch vụ cùng dùng một Java library | Maven registry | Dependencies/versions |
| Một step build đưa JAR sang step kiểm thử | Pipeline artifact | Nội bộ run, ngắn hạn |
| Kiểm toán release về commit nguồn | Git annotated tag + provenance | Xác định mã nguồn |
| Rollback sau 90 ngày | Registry/storage có retention | Artifact 14 ngày không đủ |
| Deploy container tới production | OCI registry + digest | Tái lập binary chính xác |

### 15.6. Mẫu biên bản

```text
Repository / branch: [repo lab, branch]
Release version: [ví dụ 1.4.0]
Git tag: [tên, loại, full SHA]
Pipeline: [run URL, build number, status, commit SHA]
Artifacts: [file, checksum, step, thời gian tạo/hạn 14 ngày]
Downloads: [filename, scope quyền, có/không]
Package registry: [type, coordinates/version, Private/Internal]
Provenance: [commit -> pipeline -> artifact hash -> package digest]
Security: [token scope, không lộ secret, người được phép publish]
Kết luận: [đã chọn nơi lưu phù hợp và những thiếu sót cần sửa]
```

## 16. Câu hỏi tự kiểm tra

1. Git tag lưu binary JAR hay tham chiếu tới mã nguồn?
2. Annotated Git tag khác lightweight tag ở điểm nào?
3. Vì sao `git push origin main` không tự đẩy tag?
4. Tệp Downloads khác file đang xem trong Git Source như thế nào?
5. Khi POST Downloads có filename đã tồn tại, điều gì xảy ra?
6. Pipeline artifact có thời hạn lưu bao lâu?
7. Cache Maven có thay artifact để chuyển JAR giữa steps không?
8. Vì sao không thể dùng Downloads URL như Maven registry trực tiếp?
9. Bitbucket Packages có những loại package nào ở thời điểm bài học?
10. Private và Internal khác nhau ra sao?
11. Package scope Read khác repository scope Read thế nào?
12. Git tag `v1.4.0` và OCI image tag `:1.4.0` có tự đồng bộ không?
13. Vì sao nên deploy image theo digest thay vì chỉ `latest`?
14. Nếu manual gate chờ quá 14 ngày, cần thay đổi thiết kế lưu binary thế nào?
15. Khi cùng tên file có hai checksum khác nhau, phải điều tra gì?
16. Vì sao package registry phù hợp để phân phối thư viện Maven?
17. Pipeline SUCCESSFUL có tự tạo package version trên registry không?
18. Để audit bản production, bạn cần liên kết những đối tượng nào?

## 17. Checklist hoàn thành

- [ ] Tôi phân biệt Git tag, Downloads, Pipeline artifact và package registry.
- [ ] Tôi biết Git tag đánh dấu commit, không chứa JAR/ZIP đã build.
- [ ] Tôi biết tạo/đọc annotated tag, đẩy tag riêng và kiểm tra full commit SHA.
- [ ] Tôi biết Downloads lưu tệp theo repository và **cùng filename có thể ghi đè**.
- [ ] Tôi biết các Downloads REST endpoints và quyền Read/Write tương ứng.
- [ ] Tôi khai báo được `artifacts` và hiểu giới hạn lưu **14 ngày**.
- [ ] Tôi hiểu Pipeline artifact không tự trở thành Downloads/package.
- [ ] Tôi biết Bitbucket Packages hiện hỗ trợ OCI, Maven, npm, NuGet, PyPI theo plan.
- [ ] Tôi phân biệt Packages Private/Internal và scopes `read:package:bitbucket`/`write:package:bitbucket`.
- [ ] Tôi không nhầm Git tag, OCI image tag/digest, npm dist-tag và Maven version.
- [ ] Tôi biết chọn Maven registry cho dependency Java và OCI cho container.
- [ ] Tôi biết kiểm tra checksum, source commit, pipeline run, package digest và deployment.
- [ ] Tôi dùng secured variables và quyền publish/deploy tối thiểu.
- [ ] Tôi hiểu build xanh không tự chứng minh release đã publish an toàn.
- [ ] Tôi biết kế hoạch rollback không được phụ thuộc artifact chỉ tồn tại 14 ngày.
- [ ] Tôi có thể giải thích luồng tag → build/test → artifact → registry → deploy có audit.

**Kết luận:** **Git tag** trả lời “**nguồn mã nào?**”; **Downloads** trả lời “**tải tệp nào?**”; **Pipeline artifact** trả lời “**step CI tạo/chuyển file nào?**”; **package registry** trả lời “**gói có tên, version/digest nào được cài/pull?**”. Một release đáng tin cậy phải nối chúng bằng **commit hash, version, pipeline run, checksum/digest, test results, quyền publish và deployment history**, thay vì chỉ tin cùng một nhãn `v1.4.0`.

## Tài liệu tham khảo chính thức

- [Repository tags — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/)
- [Bitbucket Cloud REST API: Downloads — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/)
- [Download a file from repository Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/download-a-file-from-the-downloads-section-of-a-repository/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Publish and link your build artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/publish-and-link-your-build-artifacts/)
- [Set up and use packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the Apache Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Immutable tags in Bitbucket container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/)
- [Working with the NuGet registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Working with the PyPI registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Plans and billing, including Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Bitbucket Packages Maven and npm announcement — Atlassian, April 2026](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-now-supports-maven-and-npm/)

