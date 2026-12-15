# Xác thực client và giới hạn quyền đọc hoặc xuất bản package

Trong Bitbucket, mã nguồn nằm trong **Git repository**, còn sản phẩm phân phối như Docker image, npm library, Maven artifact, NuGet và PyPI package có thể nằm trong **Bitbucket Packages registry**. Developer cần **đọc và cài** các package; một pipeline phát hành mới cần **ghi hoặc publish**; quản trị viên đôi khi cần tạo, xóa package hoặc thay chế độ hiển thị. Gộp các quyền này vào một credential chung làm tăng rủi ro đánh cắp token, phát hành nhầm phiên bản hoặc ghi đè artifact đã được kiểm thử.

Bài học thuộc chương **Gói và bản phát hành** của mô-đun **`COLLABORATION_BITBUCKET`**. Mục tiêu là hướng dẫn **xác thực client và giới hạn quyền đọc hoặc xuất bản package** trong bối cảnh workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và kiểm soát bảo mật. Bài có ví dụ Docker, npm, Maven và hướng dẫn áp dụng cho PyPI/NuGet.

> **Phạm vi:** Sử dụng **Bitbucket Cloud Packages**, không nhầm với Git tags, Repository Downloads, Pipelines artifacts hoặc registry bên ngoài. Theo tài liệu Atlassian đối chiếu tháng 12/2026, Packages hiện hỗ trợ container, npm, Maven, NuGet và PyPI, yêu cầu workspace thuộc gói Standard/Premium đủ điều kiện. Các địa chỉ, danh tính, tên package và version dưới đây là **minh họa**; phải xác minh plan, URL và phiên bản client theo tài liệu Atlassian hiện hành trước khi chạy thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **workspace namespace**, **repository liên kết**, **package**, **version/tag** và **client registry endpoint**.
2. Hiểu vai trò **Read, Write, Admin** trên repository khi truy cập package.
3. Giải thích **Private** khác **Internal**: Internal mở rộng quyền đọc cho thành viên workspace, không công khai source repository hoặc cấp quyền publish.
4. Tạo **Atlassian API token** với `read:package:bitbucket` và chỉ thêm `write:package:bitbucket` khi thực sự cần xuất bản.
5. Phân biệt **scope của token** với **quyền repository**: cả hai đều cần phù hợp.
6. Xác thực Docker, npm, Maven và nhận diện những điểm riêng của PyPI/NuGet mà không ghi secret vào Git.
7. Sử dụng `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` trong Pipelines, hiểu giới hạn **chỉ cùng repository**.
8. Thiết kế quy trình publish qua nhánh được bảo vệ, PR review, merge checks, pipeline và release approval.
9. Giảm rủi ro từ credential ở runner, config file, cache, Docker layer, log và artifact.
10. Chẩn đoán lỗi đọc/publish bị từ chối, package chưa tạo, sai URL hoặc policy immutable tag.

## 2. Bitbucket Packages trong luồng phát triển

Một package là sản phẩm để **phân phối và tái sử dụng**, khác với repository chứa source code. Ví dụ:
- `payments-api` tạo Docker image `crg.apkg.io/acme-engineering/payments-api:1.7.0`.
- `payments-shared` tạo npm library `@payments/shared-utils@1.7.0`.
- `payments-contracts` tạo Maven artifact `com.example.payments:contracts:1.7.0`.
- Team .NET phân phối NuGet, team Python phân phối PyPI.

~~~mermaid
flowchart LR
    G["Git commit + PR"] --> Q["Review + tests + merge checks"]
    Q --> B["Build version cụ thể"]
    B --> P["Publisher có quyền write"]
    P --> R["Bitbucket Packages registry"]
    R --> C["Consumers có quyền read"]
    A["Repo permission + token scope"] --> P
    A --> C
~~~

**Không nhầm ba loại địa chỉ:**

| Đối tượng | Ví dụ | Mục đích |
| --- | --- | --- |
| Git SSH clone | `git@bitbucket.org:acme-engineering/payments-api.git` | Clone/push mã nguồn. |
| Trang web repository | `https://bitbucket.org/acme-engineering/payments-api` | Review, browse, settings. |
| Container registry | `crg.apkg.io/acme-engineering/payments-api:1.7.0` | Pull/push image. |
| npm registry | `https://npm.apkg.io/acme-engineering/` | Cài/publish npm. |
| Maven registry | `https://maven.apkg.io/acme-engineering` | Tải/deploy Java artifact. |

Đăng nhập Git không đồng nghĩa đã đăng nhập package registry. Một người có quyền đọc package Internal cũng không tự có quyền clone source repository.

### 2.1. Package phải liên kết repository

Registry có **namespace ở cấp workspace**, nhưng từng package **liên kết với một repository** và lấy quyền từ repository đó. Cần phân biệt:
- **Package:** đối tượng được admin tạo và liên kết repository.
- **Package version:** phiên bản đã xuất bản, ví dụ `1.7.0`.
- **Image tag:** tên tham chiếu container image, có thể mutable theo chính sách.
- **Package owner:** nhóm chịu trách nhiệm package, policy release và bảo mật.
- **Consumer:** người hoặc CI chỉ cần install/pull.

Trước khi thử `npm publish` hoặc `docker push`, package phải được **tạo đúng loại, đúng tên và đúng repository** trong giao diện Bitbucket. Không giả định registry tự động tạo package chỉ vì push lần đầu.

## 3. Hai lớp quyền cần khớp: token scope và quyền repository

Với client ngoài Pipelines sử dụng Atlassian API token, hãy kiểm tra hai yếu tố:

1. **Credential có quyền thực hiện hành động không?** Token có scope read hay write package?
2. **Danh tính có quyền đối với package được chọn không?** Repo Read/Write/Admin hoặc cơ chế Internal đọc trong workspace?

Một token có `write:package:bitbucket` **không trao quyền ghi vào mọi repository**; người dùng chỉ có Read vẫn không được publish. Ngược lại, người dùng có repo Write nhưng chỉ đưa token read-only vào client thì không nên có khả năng publish qua token ấy.

### 3.1. Bảng quyền repository với Packages

| Quyền trên repository liên kết | Consume / pull / install | Publish version / push tag | Xóa version/tag | Tạo/xóa nguyên package |
| --- | --- | --- | --- | --- |
| **Read** | Có | Không | Không | Không |
| **Write** | Có | Có | Có, theo chính sách registry | Không tự có quyền tạo/xóa toàn package |
| **Admin** | Có | Có | Có | Có |
| **Workspace member không có repo access** | Có thể đọc nếu package **Internal** | Không do Internal | Không | Không |
| **Người ngoài workspace, không có repo access** | Không được tự đọc Internal | Không | Không | Không |

Tài liệu Atlassian xác định **Read** để consume, **Write** để publish và xóa versions, **Admin** để tạo/xóa cả package. Quyền xóa version và xóa nguyên package **khác nhau**; tránh cấp Admin cho một bot chỉ để publish.

### 3.2. Hành động khác nhau cần phân quyền khác nhau

- **Tạo package mới**: repository admin tạo và gắn package vào đúng repository.
- **Đọc package Private**: user phải có quyền tương ứng trên repository liên kết.
- **Đọc package Internal**: thành viên workspace có thể pull/install mà không cần đọc source repo.
- **Publish/push**: phải có quyền **Write** repository và credential có package write scope phù hợp.
- **Xóa version**: ít nhất repo Write; cần policy kiểm soát vì có thể phá vỡ consumers.
- **Xóa cả package**: repo Admin, không thuộc công việc build thông thường.
- **Đổi access Private/Internal**: thao tác quản trị package; không dành cho publisher hàng ngày.

Nguồn: [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 4. Private và Internal: mở rộng đọc không đồng nghĩa mở rộng ghi

### 4.1. Private — mặc định

Một package **Private** chỉ được tiêu thụ bởi những người có quyền đọc repository liên kết. Ví dụ `@payments/shared-utils` ở repo private `payments-shared`:
- Developer Payments có Read repo nguồn được đọc package khi auth hợp lệ.
- Developer Billing có quyền ở repo `billing-web` nhưng **không** có quyền repo nguồn thì **không tự được đọc** package Private.
- Token package read phải gắn với danh tính thật sự được phép đọc repo nguồn.

Đây là lựa chọn phù hợp cho package chỉ được chia sẻ trong nhóm có quyền xem source.

### 4.2. Internal — dành cho người trong workspace

Repo admin có thể đặt package thành **Internal**, cho phép **thành viên Bitbucket workspace** xem/pull/download/install package mà không cần mở quyền source repository cho họ.

Tình huống:
- `payments-shared` vẫn private.
- `billing-web` cần thư viện đã build, không cần đọc code nguồn.
- Admin của repo nguồn đặt package thư viện thành Internal.
- Member workspace Billing có thể **consume** package bằng credential phù hợp.
- Billing **không vì thế** có quyền clone source repo, sửa package, đổi visibility hay publish.

Atlassian lưu ý member không có repo access có thể không thấy đầy đủ breadcrumbs/URL/chi tiết package nguồn như người có quyền repo. Khả năng **consume Internal** và khả năng **browse repo/package metadata** không hoàn toàn giống nhau.

### 4.3. Internal không phải Public

| Tiêu chí | Private | Internal |
| --- | --- | --- |
| Người đọc | Người có quyền repo | Người có quyền repo **và workspace members đủ điều kiện** |
| Người ngoài workspace tự xem được? | Không | Không |
| Tự mở source repository? | Không | **Không** |
| Tự cấp quyền publish cho toàn workspace? | Không | **Không** |
| Dùng khi | Tài sản chỉ nhóm sở hữu đọc | Dependency dùng chung nhiều nhóm trong workspace |

**Bảo mật:** Một package Internal có thể chứa source map, binary, metadata, config hoặc thông tin nội bộ; Internal không phải lý do để bỏ qua quét secret hay review nội dung phát hành.

## 5. Tạo API token chỉ đọc hoặc được phép publish

### 5.1. Các bước chuẩn bị

1. Xác minh workspace có Packages trên gói được hỗ trợ, package đã tạo và liên kết đúng repository.
2. Xác định **read-only consumer** hay **publisher**.
3. Kiểm tra danh tính có quyền repo hoặc quyền Internal read.
4. Chuẩn bị credential manager/secret store được tổ chức phê duyệt.
5. Ghi owner, mục đích, expiry, phương án rotate/revoke và audit.

### 5.2. Atlassian API token có scopes cụ thể

Theo hướng dẫn chính thức:
1. Mở [Atlassian Account — API tokens](https://id.atlassian.com/manage-profile/security/api-tokens).
2. Chọn **Create API token with scopes**.
3. Đặt tên theo chức năng, ví dụ `payments-package-read`.
4. Chọn thời gian hết hạn.
5. Với consumer, chỉ chọn **`read:package:bitbucket`**.
6. Với publisher, chọn thêm **`write:package:bitbucket`**.
7. Lưu token trong hệ thống bí mật; không đưa vào tệp Git hoặc ticket.
8. Thử hành động đọc trước; chỉ thử publish trên package test có quyền phù hợp.

**Phân biệt rõ:** `read:package:bitbucket` và `write:package:bitbucket` là scope của **Atlassian API token cho Packages**, không phải OAuth `repository`/`repository:write` hay `read:repository:bitbucket` của REST API Git.

### 5.3. Phân quyền theo workload

| Workload | Credential đề xuất | Quyền repository/package | Chỉ được làm gì? |
| --- | --- | --- | --- |
| Developer local | API token read package | Read repo hoặc quyền Internal read | Pull/install |
| CI kiểm thử | Native Pipelines token cùng repo hoặc API token read được quản lý | Read đúng package | Cài dependency, test |
| Publisher | Token package read+write hoặc native token trong bước được bảo vệ | Write repo nguồn | Publish version sau kiểm thử |
| Repo admin | Credential quản trị theo policy | Admin repo | Tạo/xóa package, điều chỉnh visibility |
| Deployment consumer | Chỉ quyền đọc package/image | Read đúng registry asset | Tải artifact/digest để deploy |
| Bên ngoài workspace | Không có quyền nếu không được cấp | Không có repo access | Không được đọc Internal một cách mặc định |

API token cá nhân **gắn với chủ tài khoản tạo token**; nếu automation cần dùng dài hạn, lựa chọn danh tính và vòng đời credential theo khả năng Bitbucket hỗ trợ và quy định tổ chức. Không chia sẻ token cá nhân cho cả team.

## 6. Chọn đúng registry endpoint và client

| Loại package | URL registry minh họa | Công cụ tiêu biểu |
| --- | --- | --- |
| **Container** | `crg.apkg.io/acme-engineering/payments-api:1.7.0` | Docker CLI |
| **npm** | `https://npm.apkg.io/acme-engineering/` | npm, Yarn |
| **Maven** | `https://maven.apkg.io/acme-engineering` | Maven, Gradle |
| **NuGet** | `https://nuget.apkg.io/acme-engineering/index.json` | NuGet CLI |
| **PyPI** | `https://pypi.apkg.io/acme-engineering` | pip, Twine, uv, Poetry |

**Không đổi hostname tùy tiện**: `api.bitbucket.org/2.0` là REST API Cloud, `bitbucket.org/...git` là Git, trong khi `*.apkg.io` là package registry theo ecosystem.

Tài liệu Atlassian hỗ trợ npm đi cùng **Node 20+** và **Yarn v2+**, Maven/Gradle, NuGet CLI, pip/Twine/uv/Poetry theo từng registry. Một số package-manager khác có thể hoạt động nhưng chưa được chính thức hỗ trợ; kiểm tra client version và feature trước khi tích hợp CI.

## 7. Docker: dùng token read để pull, write mới push

Trước khi thao tác với container registry:
- Admin đã tạo container package liên kết repo nguồn.
- Tên image và tag thuộc đúng workspace/registry.
- Người thực thi có package token và repo permission thích hợp.

### 7.1. Chỉ đăng nhập và pull

Ví dụ shell trên **máy được phép**, với secret do môi trường cấp:

~~~bash
set -eu
test -n "$ATLASSIAN_EMAIL"
test -n "$BB_PACKAGES_READ_TOKEN"

# Dùng Docker config tạm để tránh lưu credential tại HOME lâu dài.
DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG
trap 'rm -rf "$DOCKER_CONFIG"' EXIT

printf '%s' "$BB_PACKAGES_READ_TOKEN" \
  | docker login crg.apkg.io \
      --username "$ATLASSIAN_EMAIL" \
      --password-stdin

docker pull crg.apkg.io/acme-engineering/payments-api:1.7.0
~~~

Đây là **hành động chỉ đọc** trên image đã tồn tại. Token nên chỉ có `read:package:bitbucket` và danh tính có quyền read thích hợp. Không cần `write:package:bitbucket` để pull.

Docker có thể lưu auth trong `config.json` hoặc credential helper; thư mục tạm giảm lưu trữ lâu dài. Không bật `set -x` hoặc in token ra log. Việc xóa file cấu hình không thu hồi token đã bị lộ trước đó.

### 7.2. Publish image cần quyền write

Ví dụ lệnh **chỉ dành cho publisher** sau khi đã login bằng credential được phép:

~~~bash
docker build \
  -t crg.apkg.io/acme-engineering/payments-api:1.7.0 .

docker push crg.apkg.io/acme-engineering/payments-api:1.7.0
~~~

Điều kiện:
1. Package đã được admin tạo.
2. Caller có repo **Write**.
3. Credential có package **write** scope hoặc native Pipelines authentication phù hợp.
4. Build/test/scan đã đạt, version/tag được duyệt.
5. Không có secret trong Dockerfile, build context hoặc image layer.

Docker push **không tự chứng minh** artifact là phiên bản đã được review. Lưu commit SHA, image digest, pipeline ID và checksum/attestation khi cần.

### 7.3. Immutable tags cho release

Mặc định container tags trong Bitbucket Packages có thể **mutable**. Workspace admin có thể bật **immutable tag rules** để những tag phát hành như `1.7.0` không bị ghi đè sau lần push đầu. Quy tắc này áp dụng cho **container registry**, không mặc định cho npm/Maven/NuGet/PyPI.

Khi một tag được bảo vệ:
- Push đầu tiên có thể thành công.
- Push sau nhằm ghi đè tag đó sẽ bị từ chối.
- Xóa tag bảo vệ bị hạn chế, có quyền quản trị cấp workspace theo policy.

**Đừng xử lý lỗi “immutable tag” bằng cách tắt policy để ghi đè một release đã dùng ở production.** Chọn version mới hoặc xử lý sự cố theo quy trình.

Nguồn: [Container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/), [Immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/).

## 8. npm: xác thực client mà không commit .npmrc có token

### 8.1. Phân biệt hai chữ scope

- **npm scope**: `@payments` trong `@payments/shared-utils` là namespace của package.
- **Token scope**: `read:package:bitbucket` quyết định quyền read; `write:package:bitbucket` liên quan quyền publish.

Hai loại scope không thay thế cho nhau.

### 8.2. Mẫu package.json

~~~json
{
  "name": "@payments/shared-utils",
  "version": "1.7.0",
  "private": false,
  "publishConfig": {
    "registry": "https://npm.apkg.io/acme-engineering/"
  }
}
~~~

`"private": false` là thuộc tính của **npm client**, **không** đặt chế độ visibility Private/Internal trong Bitbucket. Visibility phải được chọn ở package settings.

### 8.3. npm credential format

Theo Atlassian, `.npmrc` cho registry này chứa:
- Mapping `@payments:registry=https://npm.apkg.io/acme-engineering/`.
- Username là **Atlassian email**.
- `_password` là **API token được base64-encode**, không phải mật khẩu Atlassian account.

**Base64 có thể giải mã, không phải encryption.** Không đưa encoded token vào Git, ảnh màn hình hoặc artifacts.

Ví dụ đọc package metadata bằng **npm config tạm**:

~~~bash
set -eu
test -n "$ATLASSIAN_EMAIL"
test -n "$BB_PACKAGES_READ_TOKEN"

umask 077
NPM_CONFIG_USERCONFIG="$(mktemp)"
export NPM_CONFIG_USERCONFIG
trap 'rm -f "$NPM_CONFIG_USERCONFIG"' EXIT

ENCODED_TOKEN="$(printf '%s' "$BB_PACKAGES_READ_TOKEN" | base64 | tr -d '\r\n')"

printf '%s\n' \
  '@payments:registry=https://npm.apkg.io/acme-engineering/' \
  "//npm.apkg.io/acme-engineering/:username=$ATLASSIAN_EMAIL" \
  "//npm.apkg.io/acme-engineering/:_password=$ENCODED_TOKEN" \
  > "$NPM_CONFIG_USERCONFIG"

npm view @payments/shared-utils@1.7.0 version
~~~

Điều kiện: package đã có, npm phù hợp, base64/tr/mktemp sẵn có, token đúng quyền. Cấu hình tạm tránh tạo `.npmrc` có secret trong repo. Không in file config hoặc encoded token ra CI log.

### 8.4. Publish npm

Khi đã có **quyền Write repo** và package write token, trong job được duyệt:

~~~bash
npm ci
npm test
npm pack --dry-run
npm publish --registry https://npm.apkg.io/acme-engineering/
~~~

`npm pack --dry-run` giúp rà soát nội dung gói trước publish: source maps, `.env`, file bí mật, dữ liệu khách hàng và metadata. Không tự tăng version và publish lại chỉ để vượt qua lỗi do version đã tồn tại; điều tra nguyên nhân trước.

Nguồn: [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/).

## 9. Maven và Gradle: auth client độc lập với Git

### 9.1. Maven distributionManagement

Trong `pom.xml` của package Java:

~~~xml
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/acme-engineering</url>
  </repository>
</distributionManagement>
~~~

Trường `id` phải khớp `server.id` trong Maven settings; **không đặt token plaintext trong pom.xml**.

### 9.2. Maven settings dùng biến môi trường

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>bitbucket-packages</id>
      <username>PLACEHOLDER_ENV_USERNAME</username>
      <password>PLACEHOLDER_ENV_TOKEN</password>
    </server>
  </servers>
</settings>
~~~

Trong file cấu hình thật, thay placeholders bằng **tham chiếu biến môi trường theo Maven** (ví dụ `env.BITBUCKET_PACKAGES_USERNAME` và `env.BITBUCKET_PACKAGES_TOKEN` dưới dạng interpolation của Maven) hoặc tạo settings tạm từ secret manager. **Không thay bằng credential thật rồi commit file**.

Ví dụ command:

~~~bash
mvn --settings settings.xml --batch-mode test
# Chỉ trong publish job đã được phê duyệt:
mvn --settings settings.xml --batch-mode deploy
~~~

Maven có thể đọc dependency và publish artifact từ hai loại quyền khác nhau. Client chỉ cần download dependency không nên nhận token write.

### 9.3. Gradle

Gradle dùng Maven repository URL `https://maven.apkg.io/<workspace>` với credential theo hướng dẫn. Tách:
- `gradle build` hoặc dependency resolution: read.
- `gradle publish`: write và repository Write.

Không hard-code token trong `build.gradle` hoặc `gradle.properties` đã commit. Cẩn trọng với `--info`/`--debug` và log plugin có thể làm lộ credential nếu cấu hình kém.

Nguồn: [Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/).

## 10. PyPI và NuGet: khác cú pháp nhưng cùng mô hình quyền

### 10.1. PyPI

Registry `https://pypi.apkg.io/acme-engineering` hỗ trợ các client như pip/Twine/uv/Poetry theo tài liệu. Ví dụ Twine cho **publisher hợp lệ**:

~~~bash
set -eu
test -n "$TWINE_USERNAME"
test -n "$TWINE_PASSWORD"

python -m build

python -m twine upload \
  --repository-url https://pypi.apkg.io/acme-engineering \
  dist/*
~~~

`TWINE_USERNAME` và `TWINE_PASSWORD` phải đến từ credential store/token hoặc được map an toàn từ hai biến native Packages trong Pipelines. Không lưu secret trong `.pypirc` đã commit. Consumer chỉ cần pip/uv/Poetry auth có **read** package scope.

### 10.2. NuGet

NuGet source có dạng:

~~~text
https://nuget.apkg.io/acme-engineering/index.json
~~~

Tài liệu Atlassian hướng dẫn `nuget.config` với source, username và API token; publish qua NuGet CLI. Vì một số mẫu dùng `ClearTextPassword`, không commit config chứa token. Ưu tiên file config tạm từ secret store hoặc cách xác thực do tổ chức cho phép. Nếu dùng `--api-key`, hiểu nguy cơ lộ qua process arguments/log.

### 10.3. Quy tắc chung qua mọi client

- Consumer chỉ cần scope **read** và quyền đọc package hợp lệ.
- Publisher có scope **write** và **Write** trên repo nguồn.
- Admin tạo/xóa nguyên package; không dùng Admin token cho job build thường ngày.
- Không đưa secret vào URL, CLI history, Docker layers, cache hoặc artifacts.
- Registry của từng ecosystem có endpoint và format credential riêng.
- Xác minh trước package đã được tạo và liên kết đúng repository.

Nguồn: [PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/), [NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/).

## 11. Xác thực native ngay trong Bitbucket Pipelines

Bitbucket Pipelines cung cấp hai biến:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

Các biến này cho phép dùng registry mà không phải sao chép API token cá nhân vào YAML. Theo Atlassian, **chúng được scoped về cùng repository đang chạy pipeline**, tức chỉ cho phép truy cập những package liên kết với repo đó trong flow được hỗ trợ.

### 11.1. Ví dụ build và publish image theo branch bảo vệ

~~~yaml
# Mẫu cấu trúc, cần file Dockerfile và scripts thực.
image: docker:27-cli

pipelines:
  branches:
    main:
      - step:
          name: Test code before release
          script:
            - ./ci/test.sh
            - ./ci/check-release-metadata.sh

      - step:
          name: Publish version with native package auth
          trigger: manual
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - docker build -t "crg.apkg.io/acme-engineering/payments-api:$BITBUCKET_COMMIT" .
            - docker push "crg.apkg.io/acme-engineering/payments-api:$BITBUCKET_COMMIT"
~~~

**Lưu ý trước khi dùng:**
- `main` phải được bảo vệ bởi repository permissions, PR review và merge checks.
- `trigger: manual` không tự tạo quyền phê duyệt bảo mật; người được phép kích hoạt publish phải được kiểm soát bằng policy tương ứng.
- `./ci/test.sh` và `./ci/check-release-metadata.sh` chỉ là scripts **đội tự định nghĩa**, không phải lệnh có sẵn.
- `docker:27-cli` là image minh họa; production nên dùng phiên bản/digest đã kiểm tra, không để image tự trôi.
- Container package phải được tạo trước và gắn đúng repository.
- Tag SHA giúp truy vết revision; vẫn cần digest/checksum, policy immutable tag hoặc release metadata khi sử dụng sản xuất.
- Không đưa cặp token native vào log; runner tự quản cần giới hạn Docker socket, mạng, cache và artifact.

### 11.2. Điểm mạnh và giới hạn

**Điểm mạnh:**
- Không phải phân phối personal API token cho mỗi pipeline.
- Tránh cấp quyền package trên nhiều repo hơn nhu cầu thực.
- Package version xuất bản qua **native Pipelines authentication** có thể hiển thị đường dẫn ngược tới pipeline xuất bản.

**Giới hạn:**
- Không tự xuất hiện trên máy local hoặc CI bên ngoài Bitbucket.
- Không mặc định truy cập package của **repository khác**, kể cả trong cùng workspace.
- Không thay thế branch restrictions, merge checks, approval hoặc quy trình cấp quyền publisher.
- Script trong step có khả năng dùng credential được cấp; masking log không ngăn mã không tin cậy cố đọc token.

Nguồn: [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/).

## 12. Package dùng chung giữa hai repositories

Giả sử:
- Repository nguồn `payments-shared` chứa npm package `@payments/shared-utils`.
- Repository tiêu thụ `billing-web` phải cài package để build.
- Cả hai repo thuộc workspace `acme-engineering`.

### 12.1. Khi package Private

- Pipeline `billing-web` **không mặc nhiên** dùng native Packages token của chính repo `billing-web` để đọc package liên kết `payments-shared`.
- Một consumer danh tính hợp lệ có **read package scope** và **Read trên repo nguồn** có thể dùng API token theo cách client hỗ trợ.
- Không mở Write/Admin repo nguồn chỉ để chạy `npm ci`.

### 12.2. Khi package Internal

- Repo admin chuyển package thành Internal để members workspace có quyền tiêu thụ.
- Source repository **vẫn private**.
- Native token của pipeline `billing-web` vẫn có giới hạn **same repository**, không tự biến thành workspace-wide token.
- Khi cần cross-repo, dùng danh tính/token read package scope có quyền tiêu thụ Internal tương ứng.
- Kiểm tra negative case: consumer ngoài workspace không được đọc chỉ vì package có trạng thái Internal.

**Quyết định quan trọng:** Chỉ mở quyền *consume* của package nếu đủ; không mở source code hoặc quyền publish vì nhu cầu build dependency.

## 13. Quy trình phát hành với quyền tối thiểu

~~~mermaid
flowchart TD
    A["PR thay đổi source/package"] --> B["Code review + dependency checks"]
    B --> C["Merge checks + test/scan"]
    C --> D["Commit trên branch bảo vệ"]
    D --> E["Build package / verify contents"]
    E --> F{"Version + policy hợp lệ?"}
    F -->|"Không"| X["Dừng release"]
    F -->|"Có"| P["Publisher có Write package và Write repo"]
    P --> R["Publish đúng version"]
    R --> V["Digest/checksum + commit + pipeline"]
    V --> U["Consumers chỉ dùng Read"]
~~~

### 13.1. Phân tách trách nhiệm

| Vai trò | Hoạt động | Không nên được cấp |
| --- | --- | --- |
| Developer | Code, PR, test, install dependency | Publish token dùng chung cho mọi người |
| Reviewer | Kiểm tra code, lockfile, metadata, package content | Admin package nếu chỉ review |
| CI validation | Build/test với read-only dependency access | Publish/delete quyền production |
| Release publisher | Publish version từ commit đã được duyệt | Admin workspace hoặc token có quyền xóa mọi package |
| Repo admin | Tạo/delete package, visibility | Credential admin nằm trong CI PR |
| Deployment consumer | Pull image/package theo digest/version | Publish/re-tag release |

### 13.2. Không dùng một secret publisher cho mọi pipeline

Đặc biệt tránh:
- Cho PR từ fork/cộng tác viên chưa duyệt đọc publisher credential.
- Lưu publish token trong repo variable mà mọi branch/test script tùy ý sử dụng.
- Dùng workspace admin token thay vì scoped package write.
- Đưa Git SSH private key, npm token, Docker config vào cache dùng chung.
- Cho self-hosted shell runner vừa chạy untrusted PR vừa giữ permanent production credential.

Nếu cần phát hành tự động, hãy bảo vệ **nhánh/điều kiện khởi chạy, script, runner và credential**, không chỉ bảo vệ trang package.

### 13.3. Tính toàn vẹn của phiên bản phát hành

Một version/package đáng tin cần biết:
- Source commit SHA.
- Pipeline/run đã build và publish.
- Version/tag và image digest hoặc package checksum.
- Toolchain, dependency lockfile và test/scan kết quả.
- Người/phê duyệt phát hành nếu quy trình yêu cầu.
- Quyền đã dùng để publish.

Với container, deploy theo digest nếu cần bất biến; với ecosystem dùng package version, cài version đã kiểm chứng thay vì tự dùng `latest` không kiểm soát.

## 14. Bảo vệ credential trên client và runner

### 14.1. Những nơi dễ lộ token

| Vị trí | Rủi ro | Kiểm soát |
| --- | --- | --- |
| `.npmrc` hoặc `.yarnrc.yml` | Base64 token bị commit. | Config tạm, secret manager, không log file. |
| `settings.xml`/`gradle.properties` | Plaintext credential trong Git. | Env references hoặc config tạm. |
| `nuget.config` | `ClearTextPassword` bị lưu. | Không commit secret, quản lý file runtime. |
| `.pypirc` | API token plaintext. | Twine env/secret manager. |
| `~/.docker/config.json` | Docker login lưu credential. | Credential helper hoặc `DOCKER_CONFIG` tạm. |
| Docker build context/layers | Credential bị đóng gói vào image. | Không COPY secret; secret mounts đúng runtime. |
| Pipelines log | `set -x`, dump env, print auth config. | Tắt tracing và giảm output. |
| Artifacts/cache | Upload credential hoặc config ngoài dự kiến. | File glob tối thiểu, secret scan. |
| Self-hosted runner | Secret tồn dư giữa build hoặc container có host mount. | Trust-zone isolation, user ít quyền, tái tạo VM. |

**Secured variables có thể mask log, nhưng không làm credential không thể đọc bởi script** đã được cấp biến đó. Đừng đánh đồng ẩn log với ranh giới tin cậy.

### 14.2. Thu hồi và luân chuyển

Khi nghi ngờ bị lộ:
1. Ngừng các bước publish bị ảnh hưởng.
2. Thu hồi API token và thay token trong secret manager.
3. Kiểm tra runner, Docker config, npm config, artifact, log và Git history.
4. Đối chiếu những package versions/tags được publish trong khoảng thời gian nghi vấn.
5. Kiểm tra checksum/digest và những consumers đã tải package đáng ngờ.
6. Rà lại scopes, repo permissions và policy branch/runner.
7. Chỉ mở publish khi đã test lại quyền read/write và ghi biên bản.

Xóa token trong commit hiện tại **không đủ** nếu token đã bị đưa vào lịch sử Git hoặc artifact cũ.

## 15. Phân biệt Packages với Git, Downloads và Pipelines artifacts

| Kho hoặc giao diện | Mục đích | Quyền liên quan |
| --- | --- | --- |
| **Packages registry** | Chứa package có version qua Docker/npm/Maven/NuGet/PyPI | Package scopes + repo role/visibility |
| **Git repository** | Chứa source, branch, tags và PR | Git/REST repo permissions |
| **Repository Downloads** | Chứa file tải về qua repository Downloads | API/permissions riêng của Downloads |
| **Pipelines artifacts** | Truyền build output giữa steps, lưu tạm theo retention | Pipeline/artifact access |
| **Registry bên ngoài** | Docker Hub, ECR, npmjs, Maven Central... | Chính sách credential riêng của provider |

Không dùng `BITBUCKET_PACKAGES_TOKEN` như credential tổng quát cho REST API Git hoặc cloud deployment. Không nhầm quyền đọc package Internal với quyền repo clone.

## 16. Ma trận kiểm thử quyền

Dùng **repository và package test** có phê duyệt, không dùng production package để thử xóa.

| Ca | Danh tính / credential | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| **T1** | Repo Read + package read token | Install package Private | Thành công. |
| **T2** | Repo Read + package read token | Publish version | Bị từ chối. |
| **T3** | Repo Write + read-only token | Docker push | Bị từ chối. |
| **T4** | Repo Write + read+write token | Publish version mới | Thành công nếu package/config hợp lệ. |
| **T5** | Repo Read + token có write scope | Publish version | Bị từ chối do quyền repo thiếu. |
| **T6** | Member workspace, không có Read repo, package Internal + read token | Install package | Thành công theo quyền Internal. |
| **T7** | Cùng member, package Private | Install package | Bị từ chối. |
| **T8** | Người ngoài workspace, không repo access | Read Internal | Bị từ chối. |
| **T9** | Native Pipelines auth repo A | Read package repo A | Thành công khi package tồn tại và quyền hợp lệ. |
| **T10** | Native Pipelines auth repo A | Read package repo B | Không mặc định được cấp. |
| **T11** | Repo Write, không Admin | Xóa toàn package | Bị từ chối. |
| **T12** | Repo Admin | Tạo hoặc xóa package test | Thành công theo policy. |
| **T13** | Publisher đủ quyền | Push lại immutable container tag | Bị từ chối. |
| **T14** | Token hết hạn/sai email | Client login | Không xác thực thành công. |
| **T15** | PR chưa được review | Cố publish release | Bị chặn **khi workflow/credential policy được cấu hình đúng**. |

**Quan trọng:** T15 là một **mục tiêu kiểm thử**, không phải điều Bitbucket tự bảo đảm trong mọi cấu hình. Nếu PR script được cấp publisher token, người gửi PR có thể lợi dụng quyền đó; cần kiểm thử thật.

## 17. Chẩn đoán lỗi client

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Docker login thất bại | Sai `crg.apkg.io`, email, token hoặc token hết hạn. | Xác minh đúng host và credential type, không in token. |
| npm trả 401 | Thiếu `.npmrc` auth, base64 sai, email/token không hợp lệ. | Kiểm tra config/encoding/scope đã khử secret. |
| npm publish trả 403 | Thiếu package write scope hoặc repo Write. | Kiểm tra **cả hai lớp quyền**. |
| Pull Private thất bại | Caller thiếu Read repo nguồn. | Kiểm tra repo liên kết và visibility. |
| Internal không cài được | User không thuộc workspace, token thiếu read scope hoặc URL sai. | Kiểm tra membership và package access. |
| Cross-repo CI không đọc được | Native token bị scoped vào repo pipeline. | Dùng read token có phạm vi khác phù hợp. |
| Package 404/not found | Sai tên, tag, version, registry hoặc package chưa tạo. | Kiểm tra Packages UI/metadata và quyền. |
| Maven deploy lỗi auth | `distributionManagement.id` không khớp `server.id`. | Sửa ID, kiểm tra token và repo permission. |
| NuGet restore fail | Sai source URL hoặc auth. | Kiểm tra `nuget.apkg.io/.../index.json` và config. |
| PyPI/Twine upload fail | Sai registry, version hoặc quyền write. | Kiểm tra URL, scopes và repo Write. |
| Image tag không ghi đè được | Immutable tag rule được bật. | Tạo version mới, không vô hiệu policy tùy tiện. |
| Sau rotate token CI vẫn 401 | Runner/config còn token cũ. | Cập nhật secret và chạy lại có kiểm soát. |
| UI không hiện đủ chi tiết package Internal | Member không có quyền repo nguồn. | Phân biệt consume với browse metadata. |
| Package chứa secret | Build/publish mang theo file nhạy cảm. | Revoke, điều tra versions/consumers, phát hành bản sửa. |
| Vượt storage/network quota | Giới hạn theo gói/tải registry. | Kiểm tra plan, usage và retention. |

**Thứ tự chẩn đoán:** Feature/plan → package đã tạo → workspace/registry URL → loại token/expiry → token scopes → repo Read/Write/Admin → Private/Internal → version/tag → release policy/log.

Chỉ ghi credential **alias**, HTTP status, request ID và package name đã được phép vào log, không ghi token, Authorization hoặc toàn bộ file auth.

## 18. Bài tập tình huống: Payments Shared

### 18.1. Bối cảnh

Workspace `acme-engineering` có:
- `payments-shared`: repo chứa npm package `@payments/shared-utils`.
- `billing-web`: repo tiêu thụ package nhưng không cần xem source repo Payments.
- Developer Payments, Developer Billing, release bot và repository admin.
- Một contractor ngoài workspace không được đọc package.

### 18.2. Nhiệm vụ

1. Xác minh Packages khả dụng trên gói dịch vụ và package đã gắn đúng repo nguồn.
2. Thiết kế bảng người dùng với repo Read/Write/Admin và token read/write scopes.
3. Tạo package npm trong **repository test** bằng repo Admin, chế độ Private.
4. Developer Payments dùng token read để chạy `npm view`/`npm install`.
5. Kiểm thử token read-only không thể `npm publish`.
6. Cho release bot có repo Write và token read+write; publish một version mới **trong package test** sau khi chạy test.
7. Chứng minh chỉ có token write nhưng quyền repo Read vẫn không publish được.
8. Kiểm thử Billing member không có repo nguồn Read không đọc được package Private.
9. Admin chuyển package test sang Internal; kiểm tra Billing member có thể đọc mà không clone được repo nguồn.
10. Kiểm thử contractor ngoài workspace không đọc được package Internal.
11. Kiểm tra native token `billing-web` không tự có quyền cross-repository; chọn credential read đúng phạm vi nếu cần.
12. Thử publisher trong protected pipeline, dùng PR review và merge checks trước khi xuất bản.
13. Kiểm tra package file, version/tag, digest/checksum, pipeline link và commit SHA.
14. Thu hồi token thử nghiệm, xóa config tạm trên client và rà log/artifact.
15. Viết báo cáo: kết quả pass/fail, quyết định Private/Internal, quyền tối thiểu, rủi ro còn lại.

### 18.3. Tiêu chí đạt

| Tiêu chí | Kết quả |
| --- | --- |
| **Token** | Consumer chỉ read; publisher có write theo nhu cầu. |
| **Repo role** | Read consume, Write publish, Admin tạo/xóa package. |
| **Visibility** | Internal mở rộng đọc workspace, không mở source repo/publish. |
| **Native Pipelines** | Hiểu token bị scoped cùng repo, không tự cross-repo. |
| **Versioning** | Không ghi đè release sai chính sách, có SHA/digest. |
| **Bảo mật** | Không có token trong Git/log/artifact. |
| **Quality gate** | Code review/merge checks trước publish. |
| **Negative tests** | Read-only publish, sai repo, outsider Internal đều bị chặn. |

## 19. Checklist đưa vào vận hành

**Quyền và visibility**
- [ ] Workspace có Bitbucket Packages trên gói dịch vụ hỗ trợ.
- [ ] Package được liên kết đúng repository và có owner.
- [ ] Có danh sách consumers, publishers, admins.
- [ ] Private mặc định; Internal chỉ khi cần đọc chung workspace.
- [ ] Không mở source repo vì chỉ cần tiêu thụ package.
- [ ] Đã kiểm thử Read, Write, Admin và Internal member.

**Credential**
- [ ] Client ngoài Pipelines dùng API token có scopes đúng.
- [ ] Token chỉ đọc có `read:package:bitbucket`.
- [ ] Publisher chỉ thêm `write:package:bitbucket` khi cần.
- [ ] Không nhầm package scopes với Git/REST scopes.
- [ ] Token có owner, expiry, rotate/revoke procedure.
- [ ] Native Pipelines auth chỉ dùng đúng phạm vi cùng repo.
- [ ] Không lưu secret trong `.npmrc`/`settings.xml`/`.pypirc`/`nuget.config` đã commit.

**CI và release**
- [ ] Protected branch, PR review và merge checks đã được xác minh.
- [ ] PR chưa tin cậy không nhận publisher credentials.
- [ ] Mỗi version/tag có pipeline, commit và checksum/digest tương ứng.
- [ ] Image release có immutable tags khi policy yêu cầu.
- [ ] Artifacts/cache và Docker layers không chứa secret.
- [ ] Runner được cô lập, quyền tối thiểu.
- [ ] Có audit và phương án ứng phó package/token lộ.

## 20. Tài liệu Atlassian

1. [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — repo-linked packages; Read/Write/Admin; Private/Internal; token scopes; native Pipelines variables.
2. [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/) — `crg.apkg.io`, Docker pull/push, version/tag permissions.
3. [Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/) — workspace-admin rules cho container tags.
4. [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/) — npm/Yarn, `npm.apkg.io`, `.npmrc`, publish/install.
5. [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/) — Maven/Gradle và `maven.apkg.io`.
6. [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/) — NuGet CLI và auth.
7. [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/) — pip/Twine/uv/Poetry và auth.
8. [Bitbucket Cloud REST API — API tokens](https://developer.atlassian.com/cloud/bitbucket/rest/) — phân biệt credential types, scopes và least privilege.
9. [Bitbucket Pipelines — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — secret masking, environment và runner.
10. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — quality gates trước khi hợp nhất.

## 21. Ghi nhớ

**Xác thực thành công không đồng nghĩa được xuất bản.** Với **Bitbucket Cloud Packages**, client ngoài Pipelines dùng Atlassian API token có **`read:package:bitbucket`** khi chỉ cần tải gói và thêm **`write:package:bitbucket`** khi publish; còn phải có **quyền phù hợp ở repository liên kết**. Repo **Read** cho tiêu thụ, **Write** cho publish, **Admin** cho tạo/xóa package. Package **Private** chỉ dành cho người có repo access; **Internal** cho phép thành viên workspace tiêu thụ nhưng không mở source code hoặc quyền ghi. Trong Pipelines, `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` chỉ scoped vào **cùng repository**. Tách consumer/publisher credentials, giữ secret ngoài Git và log, bảo vệ nhánh/phê duyệt trước publish, gắn version với commit/pipeline và kiểm chứng digest giúp package phát hành an toàn, có thể truy vết.
