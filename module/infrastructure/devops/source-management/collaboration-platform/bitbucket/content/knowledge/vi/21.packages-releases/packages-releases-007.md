# Nhận diện quy trình package cho npm, NuGet và PyPI

Một nhóm phát triển thường chia sẻ **thư viện**, **SDK**, **contract API** hoặc **công cụ dùng chung** giữa nhiều ứng dụng. Thay vì buộc mọi dự án lấy mã từ Git rồi tự build, nhóm có thể xuất bản **package phiên bản hóa** lên một registry để các dự án khác cài đặt bằng package manager quen thuộc. JavaScript/TypeScript dùng **npm**, .NET dùng **NuGet**, Python dùng **PyPI-compatible package index**. Các hệ sinh thái có tên file, metadata, cú pháp phiên bản và lệnh phát hành khác nhau, nhưng đều cần một chuỗi kiểm soát: **xác định nguồn → kiểm thử → đóng gói → kiểm tra nội dung → publish → cài thử → truy vết**.

Từ năm 2026, **Bitbucket Cloud Packages** cung cấp các registry tích hợp cho **npm, NuGet và PyPI**, ngoài container và Maven; package được liên kết với repository và có thể xuất bản từ **Bitbucket Pipelines**. Điều này không có nghĩa một lệnh `git push` tự xuất bản package: người vận hành phải tạo package đích, cấu hình quyền/registry, chọn thời điểm phát hành và bảo vệ credential. Cũng không được nhầm **Bitbucket Packages** với **npmjs.com**, **nuget.org** hay **pypi.org**: chúng là những registry khác nhau.

Bài học thuộc chương **Gói và bản phát hành** của mô-đun **COLLABORATION_BITBUCKET**. Người học đặt hoạt động package vào quy trình cộng tác qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã, tạo phiên bản thư viện và phát hành theo nhóm.

> **Thông điệp trọng tâm:** Nên **đóng gói một lần từ commit đã được kiểm tra**, xác minh đúng nội dung gói, rồi xuất bản **đúng phiên bản vào đúng registry**. Chỉ một người hay một pipeline được ủy quyền có thể publish; PR chưa được review không được tự sử dụng secret phát hành. Khi phát hành bằng cơ chế xác thực tích hợp `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN`, Bitbucket Packages có thể hiển thị **Source Pipeline** liên kết một phiên bản gói với pipeline đã publish. Nhưng liên kết đó không tự thay thế kiểm tra chất lượng, checksum, provenance hay quyền phê duyệt release.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích các khái niệm **source repository**, **package**, **registry**, **package name**, **package version**, **artifact**, **dependency**, **publish** và **consume**.
2. Nhận diện ba hệ sinh thái bằng các file: `package.json`/`*.tgz`; `*.csproj`/`*.nupkg`; `pyproject.toml`/`*.whl`/`*.tar.gz`.
3. Nêu được quy trình chuẩn **test → build/pack → inspect/scan → publish → verify/install** cho npm, NuGet và PyPI.
4. Phân biệt **Bitbucket Cloud Packages** với các registry công cộng; biết ba endpoint `npm.apkg.io`, `nuget.apkg.io` và `pypi.apkg.io`.
5. Tạo package trong Bitbucket Cloud, gắn đúng repository và chọn **Private** hoặc **Internal**.
6. Hiểu quyền **Admin/Write/Read**, scopes `read:package:bitbucket`, `write:package:bitbucket` và giới hạn của native Pipelines credentials.
7. Dùng `npm pack --dry-run`, `dotnet pack` và `python -m build` để nhận biết nội dung bản phân phối trước khi phát hành.
8. Chọn cú pháp phiên bản tương ứng với **SemVer/npm**, **NuGet** và **PEP 440/PyPI**.
9. Lập pipeline phát hành có **manual gate**, không làm lộ token và không publish trùng/công bố nhầm.
10. Truy vết package version tới source commit, pipeline run, checksum, PR/Jira, rồi chẩn đoán lỗi phát hành phổ biến.

## 2. Package khác source code, build artifact và deployment thế nào?

| Đối tượng | Ví dụ | Vai trò | Lỗi nhầm thường gặp |
| --- | --- | --- | --- |
| **Git repository** | `commerce/checkout-contracts` | Lưu mã, lịch sử, PR, kiểm thử | Nghĩ có repo là có package để cài |
| **Git commit** | SHA 40 ký tự | Xác định revision mã | Nghĩ cùng SHA chắc chắn tạo ra bytes giống nhau |
| **Build artifact** | `dist/index.js`, `bin/Release/...dll` | Kết quả compiler/bundler | Đẩy trực tiếp mọi file build lên registry |
| **Package** | `checkout-contracts-1.4.0.tgz`, `Commerce.Contracts.1.4.0.nupkg`, `commerce_contracts-1.4.0-py3-none-any.whl` | Đơn vị phân phối chứa file + metadata | Bỏ sót license, README, dependency, runtime files |
| **Registry** | `npm.apkg.io/commerce/` | Lưu và phục vụ các package versions | Publish sai sang registry công cộng |
| **Consumer** | `npm install`, `dotnet add package`, `pip install` | Tải và sử dụng package | Cài bản cũ/cache mà tưởng bản mới |
| **Deployment** | Đưa ứng dụng tới Test/Production | Thay đổi phần mềm đang chạy | Xem package publish thành deploy production |

**Package release** là hoạt động cung cấp một phiên bản gói cho các dự án khác. **Application deployment** là hoạt động đưa một phiên bản ứng dụng tới môi trường. Một library NuGet được publish không đồng nghĩa dịch vụ .NET dùng nó đã cập nhật; dự án tiêu thụ vẫn phải chọn phiên bản mới, build/test và triển khai ứng dụng của mình.

### Sơ đồ từ source tới consumer

~~~mermaid
flowchart TD
    A["Feature branch, PR, review"] --> B["Merge vào nhánh được bảo vệ"]
    B --> C["Pipelines: tests + quality/security checks"]
    C --> D["Pack một package version"]
    D --> E["Inspect files, metadata, SHA256"]
    E --> F{"Release được phê duyệt?"}
    F -->|"Không"| X["Không publish"]
    F -->|"Có"| G["Publish tới đúng Bitbucket registry"]
    G --> H["Kiểm tra package/version và Source Pipeline"]
    H --> I["Consumer cài version được chỉ định"]
    I --> J["Consumer CI/PR kiểm tra tương thích"]
    J --> K["Ứng dụng có thể được triển khai riêng"]
~~~

Một gói có thể là **source distribution**, **binary assembly** hay **JavaScript tarball**. Mục tiêu của bài này là nhận diện đúng quy trình từng loại và các điểm kiểm soát chung, không bắt người học triển khai ba ngôn ngữ trong cùng repository.

## 3. So sánh nhanh npm, NuGet và PyPI

| Tiêu chí | npm (JavaScript/TypeScript) | NuGet (.NET) | PyPI (Python) |
| --- | --- | --- | --- |
| File khai metadata | `package.json` | `*.csproj` hoặc `*.nuspec` | `pyproject.toml` |
| Tên package ví dụ | `@commerce/checkout-contracts` | `Commerce.Checkout.Contracts` | `commerce-checkout-contracts` |
| Version ổn định | `1.4.0` | `1.4.0` | `1.4.0` |
| Version prerelease | `1.4.0-rc.1` | `1.4.0-rc.1` | `1.4.0rc1` |
| Tạo gói | `npm pack`, khi publish npm tự pack | `dotnet pack` / `nuget pack` | `python -m build` |
| File phát hành | `*.tgz` (tarball) | `*.nupkg`, tùy chọn `*.snupkg` symbols | `*.whl` và `*.tar.gz` sdist |
| Kiểm tra trước | `npm pack --dry-run`, test trong CI | `dotnet test`, xem metadata/contents | `python -m twine check dist/*` |
| Gửi lên registry | `npm publish` | `dotnet nuget push` | `python -m twine upload` |
| Tải về | `npm install` / `npm ci` | `dotnet restore`, `dotnet add package` | `python -m pip install` |
| Public registry | `registry.npmjs.org` | `api.nuget.org/v3/index.json` | `pypi.org` |
| Bitbucket Cloud registry | `https://npm.apkg.io/<workspace>/` | `https://nuget.apkg.io/<workspace>/index.json` | `https://pypi.apkg.io/<workspace>` |
| Lock/reproducibility | `package-lock.json` / `npm ci` | `packages.lock.json` / locked restore khi dùng | Lock của ứng dụng/tool; wheel/sdist cùng version |
| Lỗi quan trọng | Lệch `files`/`publishConfig` và dist-tag | Lệch `PackageId`/TFM, symbols, feed source | Lệch wheel/sdist, PEP 440, upload/index URL |

Các URL dùng `<workspace>` là **mẫu**, cần thay bằng workspace slug thật. **Không dùng API token thật làm ví dụ** và không copy URL registry của npm sang NuGet/PyPI. Tên lệnh cụ thể phụ thuộc CLI/version; tài liệu chính thức ở mục cuối.

## 4. Điều kiện dùng Bitbucket Cloud Packages năm 2026

### 4.1. Tính năng và điều kiện gói

Theo Atlassian, **Bitbucket Cloud Packages** dành cho workspace ở **Standard hoặc Premium**, theo giới hạn và cách tính phí của gói. Gói Free không có cùng quyền sử dụng Packages. Workspace cần được kết nối với **Atlassian organization** thích hợp để kích hoạt dịch vụ/billing.

Tại thời điểm đối chiếu **12/2026**, Bitbucket Packages hỗ trợ **container/OCI, Maven, npm, NuGet và PyPI**. Atlassian công bố bổ sung npm/Maven trước và **NuGet/PyPI ngày 24/06/2026**. Nếu tổ chức không thấy menu Packages, trước hết kiểm tra **gói, liên kết organization, quyền và khả năng cung cấp tính năng**, không kết luận Bitbucket chỉ hỗ trợ Git.

### 4.2. Các cấp hiển thị

- **Workspace → Packages:** duyệt danh sách packages trong không gian làm việc.
- **Project → Packages:** xem packages liên quan tới project.
- **Repository → Packages:** xem những packages được liên kết với repository nguồn.

**Namespace registry thuộc workspace, nhưng package cụ thể được gắn với repository**. Việc package hiển thị trong workspace không tự cấp quyền ghi/publish cho mọi thành viên.

### 4.3. Private và Internal

| Thuộc tính | Private | Internal |
| --- | --- | --- |
| Ai được đọc/install? | Người có quyền đọc repository được liên kết | **Các thành viên workspace** có thể đọc package, kể cả không được đọc repo nguồn |
| Ai được publish? | Người có quyền ghi repository (và auth/scopes phù hợp) | **Vẫn** cần Write/Admin trên repository nguồn |
| Có lộ mã nguồn repo cho consumer? | Theo quyền repo | **Không tự cấp quyền đọc source repo** |
| Mục đích | Dependency của riêng một nhóm | Thư viện dùng chung nội bộ workspace |
| Có công khai Internet? | Không | **Không**; Internal không đồng nghĩa Public |

Internal packages cho phép **chia sẻ bản phân phối mà không cần mở quyền đọc mã nguồn repo** cho mọi người trong workspace. Điều này vẫn cần xem xét thông tin nhạy cảm nằm **bên trong package**: package consumers sẽ nhận được nội dung được publish.

### 4.4. Không nhầm Cloud với Data Center

Các endpoint `*.apkg.io`, menu **Create → Package** và cặp biến `BITBUCKET_PACKAGES_*` trong bài thuộc **Bitbucket Cloud Packages**. **Bitbucket Data Center** không được giả định có cùng dịch vụ package registry Cloud hoặc cùng YAML Pipelines; tổ chức Data Center có thể dùng **Artifactory, Nexus, Azure Artifacts, GitLab Package Registry hoặc registry bên thứ ba** và tích hợp Jenkins/Bamboo.

## 5. Tạo package đúng loại trong Bitbucket Cloud

Thao tác tạo **package record** là bước riêng trước khi gửi phiên bản đầu tiên lên native registry.

1. Đăng nhập Bitbucket Cloud, xác định **workspace** có tính năng Packages.
2. Ở thanh điều hướng, chọn **Create → Package**.
3. Trong **Package type**, chọn chính xác **npm**, **NuGet** hoặc **PyPI**.
4. Nhập **package name** đúng metadata dự án; với npm nên dùng scope như `@commerce/checkout-contracts`.
5. Chọn repository nguồn trong dropdown **Repository**. Repo này là nơi package **kế thừa quyền truy cập**.
6. Chọn **Private** (mặc định an toàn) hoặc **Internal** khi thư viện cần dùng chung trong workspace.
7. Chọn **Create**.
8. Mở **Packages** ở repository/workspace, kiểm tra tên, loại, repository liên kết và access mode.
9. Chỉ sau đó cấu hình công cụ CLI ở đúng registry và phát hành phiên bản.

**Quyền:** tạo package thuộc vai trò **Repository Admin** (và workspace admin phù hợp); user chỉ có Write không mặc nhiên được tạo package mới, dù có thể publish **phiên bản của package đã tồn tại**. Các gói không nằm cùng repository với pipeline có thể cần một Atlassian API token thích hợp thay vì dựa vào native token mặc định.

### Ví dụ sơ đồ quản lý

~~~text
Workspace: commerce
  Repository: checkout-contracts
    Package type: npm
      Name: @commerce/checkout-contracts
      Access: Internal
      Versions: 1.3.0, 1.4.0

  Repository: payments-sdk-dotnet
    Package type: NuGet
      Name: Commerce.Payments.Client
      Access: Private
      Versions: 2.0.0, 2.1.0

  Repository: analytics-utils-python
    Package type: PyPI
      Name: commerce-analytics-utils
      Access: Internal
      Versions: 0.9.0, 1.0.0
~~~

Tên repo, package, version và workspace chỉ để minh họa. **Không chọn Internal** nếu binary chứa thuật toán hoặc dữ liệu chỉ nhóm sở hữu được phép xem.

## 6. Quyền publish và cách xác thực Packages

### 6.1. Bảng quyền

| Quyền trên repository liên kết | Khả năng với Bitbucket Packages |
| --- | --- |
| **Admin** | Tạo package mới, quản lý/xóa package, có quyền publish theo cấu hình |
| **Write** | Publish phiên bản, có thể xóa package **version** |
| **Read** | Đọc, cài, tải package Private được quyền truy cập |
| **Thành viên workspace với Internal** | Đọc/install Internal package theo workspace access; **không tự có Write** |

Hành động **xóa version** khác **xóa package hoàn toàn**. Hai việc có ảnh hưởng khác nhau tới consumer, không nên dùng làm cách “sửa nhanh version publish sai”.

### 6.2. API token khi thao tác từ máy cá nhân

Atlassian hướng dẫn tạo **Atlassian API token with scopes** ở trang bảo mật tài khoản:

~~~text
Đọc/cài package:     read:package:bitbucket
Xuất bản package:    write:package:bitbucket
                    (và quyền repository tương ứng)
~~~

Token từ Atlassian account có user/email và scopes tương ứng, **khác** Git SSH key, webhook secret, NuGet.org API key hoặc npmjs.com access token. Người sử dụng phải cấu hình credentials theo **registry client** (npm, NuGet, Twine/uv/Poetry), tránh thử dùng một loại token cho cả registry khác nhà cung cấp.

### 6.3. Native Pipelines authentication

Trong Bitbucket Pipelines Cloud, Atlassian cung cấp hai default environment variables:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

Hai giá trị cho phép pipeline xác thực tới **Bitbucket Packages**. Tài liệu nêu credential này **giới hạn trong cùng repository nơi pipeline đang chạy**; nếu muốn consume/publish package liên kết với repository khác, phải dùng cơ chế token được cấp quyền riêng theo chính sách.

Khi package version được publish bằng cơ chế native Pipelines authentication, Bitbucket có thể hiển thị liên kết **Source Pipeline** ngay trong chi tiết phiên bản, giúp điều tra pipeline nào tạo/publish artifact. **Không kỳ vọng publish thủ công bằng Atlassian API token thông thường luôn có cùng liên kết provenance tự động.**

### 6.4. Checklist bảo vệ token

- Không commit token vào `.npmrc`, `nuget.config`, `.pypirc`, `pyproject.toml` hoặc YAML.
- Trong CI, tạo **tệp config tạm bên ngoài clone dir** khi cần, đặt quyền hạn chế và xóa sau khi dùng.
- Không dùng `set -x`, `echo $TOKEN`, dump `env` hoặc upload toàn bộ home folder làm artifact.
- Không chèn token vào URL để copy vào ticket/log; URL có credential có thể bị ghi trong shell history, proxy hoặc error output.
- Không cấp token publish trong step chạy code từ PR chưa tin cậy.
- Ưu tiên native Pipelines credentials cho **cùng repo**, token riêng/scoped cho nhu cầu cross-repo.
- Kiểm tra authorization trên **repository và package visibility**, không chỉ token có vẻ hợp lệ.

## 7. Quy trình chuẩn dùng chung cho cả ba hệ sinh thái

### 7.1. Các bước

| Bước | Npm | NuGet | PyPI |
| --- | --- | --- | --- |
| **1. Chọn version** | `package.json: version` | `Version/PackageVersion` | `pyproject.toml: version` |
| **2. Cài/restore dependencies** | `npm ci` | `dotnet restore` | `python -m pip install` hoặc tool tương ứng |
| **3. Kiểm chất lượng** | `npm test`, lint/typecheck | `dotnet test`, analyzers | `pytest`, lint/typecheck |
| **4. Build/pack** | `npm run build` rồi `npm pack` | `dotnet pack` | `python -m build` |
| **5. Kiểm package** | `npm pack --dry-run`, nội dung tgz | Metadata/nupkg files và SHA256 | `twine check`, wheel/sdist, SHA256 |
| **6. Chọn đích** | npm registry URL | NuGet feed `index.json` | PyPI-compatible upload endpoint |
| **7. Publish** | `npm publish` | `dotnet nuget push` | `twine upload` |
| **8. Hậu kiểm** | `npm view`/install version | `dotnet restore` trong consumer test | `pip install` trong venv sạch |
| **9. Truy vết** | Package, SHA, Source Pipeline | PackageId/Version, SHA, pipeline | Distribution/Version, SHA, pipeline |

**Không gộp bước build/pack của ngôn ngữ này cho gói của ngôn ngữ khác.** Ví dụ một `*.whl` không thể đưa lên NuGet chỉ bằng đổi extension, và `*.nupkg` không phải tarball npm.

### 7.2. Kiểm soát trước publish

1. **Nguồn tin cậy:** release commit thuộc nhánh/tag được bảo vệ; PR đã review và đạt merge checks.
2. **Version hợp lệ:** chưa bị dùng cho nội dung khác; release notes và SemVer/PEP 440 thống nhất.
3. **Dependency ổn định:** lockfile/restore và build toolchain được kiểm soát.
4. **Test đạt:** unit/integration, security scan/license scan theo chính sách.
5. **Nội dung gói đúng:** có runtime files, metadata, license; không kèm secret, test fixture nhạy cảm, cache hoặc `.env`.
6. **Registry đúng:** đích là `*.apkg.io/<workspace>` cho Bitbucket Packages, không phải registry công cộng.
7. **Quyền đúng:** identity chỉ có quyền publish package dự kiến.
8. **Đã ghi release record:** source SHA, pipeline run, package version, checksum/digest, người phê duyệt.

### 7.3. Fail closed và không “xanh giả”

Nếu test fail, thiếu dependency, checksum không khớp, version đã tồn tại hoặc token bị từ chối, **không dùng `|| true` để bỏ qua**. Bước publish cần **dừng trước khi ghi** khi không chứng minh được một điều kiện release bắt buộc.

## 8. npm: nhận diện package từ `package.json`

Một package JavaScript/TypeScript thường có cấu trúc:

~~~text
checkout-contracts/
  package.json
  package-lock.json
  src/
    index.ts
  dist/
    index.js
    index.d.ts
  README.md
  LICENSE
  bitbucket-pipelines.yml
~~~

### 8.1. Metadata tối thiểu

~~~json
{
  "name": "@commerce/checkout-contracts",
  "version": "1.4.0",
  "description": "Shared checkout API contracts",
  "main": "./dist/index.js",
  "types": "./dist/index.d.ts",
  "files": ["dist", "README.md", "LICENSE"],
  "scripts": {
    "build": "tsc -p tsconfig.build.json",
    "test": "node --test"
  },
  "publishConfig": {
    "registry": "https://npm.apkg.io/commerce/"
  }
}
~~~

Đây là **cấu hình minh họa**, chỉ chạy đúng khi repository có TypeScript, `tsconfig.build.json`, `src`, test suite và dependency cần thiết. Không dùng mẫu trên cho package JavaScript không biên dịch nếu không sửa scripts.

**Ý nghĩa:**

- `name` có dạng **@scope/package**, giúp tránh tên quá chung và quản lý package nội bộ.
- `version` là SemVer hiện hành; bản phát hành cùng tên/version phải được xem là cố định.
- `main/types` cho biết lối vào runtime/type declarations.
- `files` giới hạn file đưa vào tarball, giảm nguy cơ lộ `.env`/test fixtures.
- `publishConfig.registry` chỉ định **registry đích**; tránh publish vô tình lên npmjs.com.

Không đưa `"private": true` vào package được dự định publish: npm dùng thuộc tính này để **ngăn publish**. **Bitbucket Packages Private/Internal** là quyền truy cập **trên registry**, không đồng nghĩa thuộc tính `private` trong `package.json`.

### 8.2. Kiểm tra và đóng gói trước khi publish

~~~bash
set -eu
npm ci
npm test
npm run build

# Xem các file sẽ xuất hiện trong tarball, chưa gửi registry.
npm pack --dry-run

# Tạo tarball cục bộ để lưu chứng cứ.
npm pack
sha256sum ./*.tgz
~~~

`npm pack --dry-run` giúp phát hiện **file thiếu hoặc file bí mật bị lọt vào gói**. `npm pack` thường tạo tarball `<name>-<version>.tgz`, với scoped name được chuyển thành dạng tên file phù hợp. **Nên kiểm tra manifest/file list thay vì đoán chính xác basename tarball**.

Không ngộ nhận `npm pack` đã publish: nó mới tạo package cục bộ. `npm publish` là **lệnh ghi ra registry**, cần quyền và phê duyệt rõ.

### 8.3. Kiểm tra trước khi phát hành

| Tình huống | Điều cần kiểm |
| --- | --- |
| Có file `dist` trong Git nhưng không trong package | `files`, `.npmignore`, lifecycle scripts và pack list |
| `main` trỏ tới file chưa tồn tại | `npm run build`, `npm pack --dry-run` |
| Package cần TypeScript types | `types` và `*.d.ts` có trong tarball |
| Publish sai registry | `publishConfig.registry`, `.npmrc` và flag `--registry` |
| Phiên bản 1.4.0 đã tồn tại | Quyết định version mới, **không đè bản cũ** |
| Xuất bản prerelease | `npm publish --tag next` hoặc dist-tag phù hợp |
| Có postinstall script | Review tác động trong consumer CI; không chạy shell tùy ý |
| Package private trên npmjs.com vs Bitbucket Private | Cần chọn registry và mô hình quyền **riêng**, không đánh đồng |

## 9. npm trong Bitbucket Packages: auth và publish

Theo hướng dẫn Atlassian, native npm endpoint có dạng:

~~~text
https://npm.apkg.io/<workspace-slug>/
~~~

Trong môi trường local, `.npmrc` thường chứa mapping:

~~~ini
@commerce:registry=https://npm.apkg.io/commerce/
//npm.apkg.io/commerce/:username=<atlassian-email>
//npm.apkg.io/commerce/:_password=<base64-of-Atlassian-API-token>
~~~

**Đây là mẫu định dạng, tuyệt đối không commit file chứa dòng `_password`.** Base64 **không phải encryption**; ai đọc được giá trị base64 thường có thể giải mã token. Trong Pipelines, dùng các biến `BITBUCKET_PACKAGES_*` do nền tảng cung cấp.

### 9.1. Ví dụ pipeline npm dùng native auth

Đây là **custom pipeline chạy thủ công** trong repository sandbox; chỉ dùng để publish package **đã tạo sẵn trong Bitbucket** và thuộc **cùng repository**, sau khi admin đã phê duyệt release. Nó yêu cầu có `npm test` và `npm run build` trong `package.json`.

~~~yaml
image: node:24-bookworm

pipelines:
  custom:
    publish-npm:
      - step:
          name: Verify and publish npm
          script:
            - |
              set -eu
              test "$BITBUCKET_BRANCH" = "main"
              test -n "$BITBUCKET_PACKAGES_USERNAME"
              test -n "$BITBUCKET_PACKAGES_TOKEN"
              npm ci
              npm test
              npm run build
              npm pack --dry-run

              # Lưu auth ngoài repository clone, xóa khi step kết thúc.
              umask 077
              export NPM_CONFIG_USERCONFIG="$(mktemp)"
              trap 'rm -f "$NPM_CONFIG_USERCONFIG"' EXIT
              REGISTRY="https://npm.apkg.io/$BITBUCKET_WORKSPACE/"
              ENCODED_TOKEN="$(printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | base64 | tr -d '\r\n')"
              printf '@commerce:registry=%s\n' "$REGISTRY" > "$NPM_CONFIG_USERCONFIG"
              printf '//npm.apkg.io/%s/:username=%s\n' "$BITBUCKET_WORKSPACE" "$BITBUCKET_PACKAGES_USERNAME" >> "$NPM_CONFIG_USERCONFIG"
              printf '//npm.apkg.io/%s/:_password=%s\n' "$BITBUCKET_WORKSPACE" "$ENCODED_TOKEN" >> "$NPM_CONFIG_USERCONFIG"

              # HÀNH ĐỘNG GHI THẬT: chỉ chạy sau approval trên sandbox.
              npm publish --registry "$REGISTRY"
              npm view "@commerce/checkout-contracts" version --registry "$REGISTRY"
~~~

**Giới hạn phải nhớ:**

- Trong ví dụ, `@commerce` là scope **cố định** phải trùng với `name` trong `package.json`. Nếu workspace hoặc npm scope khác, sửa cả mapping lẫn metadata một cách nhất quán.
- `NPM_CONFIG_USERCONFIG` là tệp người dùng tạm **bên ngoài clone dir**, tránh đưa secret vào artifact Git. Không bật shell tracing khi ghi token.
- Bitbucket Packages yêu cầu **package record đã tạo** và phù hợp tên/repository/access.
- `npm view ... version` chỉ là smoke check sau publish; để xác nhận **đúng version vừa phát hành** nên kiểm `name@version` cụ thể và tiêu thụ từ project sạch.
- `npm publish` có thể kích hoạt **npm lifecycle scripts**; phải review scripts, dependencies và source branch trước khi cấp quyền.
- `test "$BITBUCKET_BRANCH" = "main"` là lớp kiểm tra bổ sung, **không thay thế branch restrictions hay release approvals**; custom pipeline có thể được khởi động bằng UI bởi người có quyền.

### 9.2. Phân biệt npm dist-tag với package version

~~~text
@commerce/checkout-contracts@1.4.0
  version bất biến 1.4.0

latest  -> 1.4.0
next    -> 1.5.0-rc.1
~~~

Dist-tag như `latest`, `next` là **nhãn trỏ tới version**, không phải một package binary khác. Thay đổi dist-tag có thể khiến consumer dùng `npm install @commerce/checkout-contracts@latest` tải version khác, dù không publish thêm file.

Đối với prerelease, dùng `npm publish --tag next` có chủ đích. Không tự thêm `--tag latest` vào bản thử chỉ để “kiểm tra publish”.

## 10. NuGet: nhận diện package từ `*.csproj`

NuGet phục vụ các thư viện/SDK .NET và một số gói công cụ. Với SDK-style project, metadata thường nằm trong `.csproj`:

~~~xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <PackageId>Commerce.Checkout.Contracts</PackageId>
    <Version>1.4.0</Version>
    <Authors>Commerce Team</Authors>
    <Description>Shared contracts for checkout services</Description>
    <PackageReadmeFile>README.md</PackageReadmeFile>
    <RepositoryType>git</RepositoryType>
    <RepositoryUrl>https://bitbucket.org/commerce/checkout-contracts-dotnet</RepositoryUrl>
  </PropertyGroup>
  <ItemGroup>
    <None Include="README.md" Pack="true" PackagePath="\" />
  </ItemGroup>
</Project>
~~~

Đây là **mẫu dự án**, không mặc định có file/solution hoặc code biên dịch. Thay `net8.0` bằng target framework được hỗ trợ trong sản phẩm; kiểm tra **TFM compatibility** với consumers, metadata dependencies, license/readme và symbols.

### 10.1. Ý nghĩa các trường

- `PackageId` là tên người dùng sẽ thêm vào `PackageReference`.
- `Version` hoặc `PackageVersion` là phiên bản gói, không phải tên Git branch.
- `TargetFramework` quy định môi trường .NET mà assembly được build cho.
- `Authors`, `Description`, `RepositoryUrl` giúp người tiêu thụ biết xuất xứ.
- `PackageReadmeFile` trỏ tới file README **được đưa vào package**, không chỉ tồn tại trên repository.
- `*.nupkg` chứa assemblies và metadata; `*.snupkg` (nếu tạo) dùng cho symbols/source debugging, **không phải bản library chính**.

### 10.2. Restore, test rồi pack

~~~bash
set -eu

# Thay tên file bằng project thật trong repository.
dotnet restore src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj
dotnet build src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj \
  --configuration Release --no-restore

# Thay project test bằng test suite hiện có.
dotnet test tests/Commerce.Checkout.Contracts.Tests/Commerce.Checkout.Contracts.Tests.csproj \
  --configuration Release

# Chỉ pack thư viện đã build/test, không pack toàn bộ solution không chọn lọc.
dotnet pack src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj \
  --configuration Release --no-build --output dist

test -f dist/Commerce.Checkout.Contracts.1.4.0.nupkg
sha256sum dist/Commerce.Checkout.Contracts.1.4.0.nupkg
~~~

**Lưu ý:** nếu build và test có compiler flags khác nhau, hãy chuẩn hóa cấu hình Release/target/version giữa các lệnh. Muốn bật `dotnet restore --locked-mode` phải có `packages.lock.json` được tạo/quản lý phù hợp; không thêm flag này vào project chưa dùng NuGet lock file rồi mặc định mọi thứ sẽ chạy.

### 10.3. Những điều cần kiểm trong nupkg

| Kiểm tra | Mục đích |
| --- | --- |
| PackageId/Version đúng | Consumer không tải nhầm product/version |
| TFM và assembly | Gói tương thích ứng dụng .NET mục tiêu |
| Dependencies | Không thiếu `PackageReference` hoặc framework dependencies |
| README/license | Có metadata phân phối theo quy định |
| Symbols/source link | Debug/trace build khi chính sách yêu cầu |
| SHA-256 của `.nupkg` | Gắn package bytes với release record |
| Chỉ xuất bản `.nupkg` cần dùng | Không vô tình đưa `*.snupkg` vào feed không hỗ trợ |

**`dotnet pack` chỉ tạo tệp cục bộ.** Bước `dotnet nuget push` mới là publish thực sự.

## 11. NuGet trong Bitbucket Packages: feed và publish

Endpoint theo tài liệu Atlassian:

~~~text
https://nuget.apkg.io/<workspace-slug>/index.json
~~~

Đây là **NuGet v3 service index/feed URL**, không phải URL npm hay PyPI.

### 11.1. File `nuget.config` để chọn feed

Mẫu **chỉ chứa URL nguồn** (không có password):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="bitbucket" value="https://nuget.apkg.io/commerce/index.json" />
  </packageSources>
</configuration>
~~~

File cấu hình chứa credential như `ClearTextPassword` là **secret**; không commit vào repository. Việc dùng `<clear />` giúp tránh vô tình dùng thêm feed có sẵn trên máy, nhưng có thể làm mất khả năng restore public NuGet packages. Trong consumer project thật, phải thiết kế **approved public/private source mapping** có kiểm soát.

### 11.2. CLI publish sau khi đã cấu hình auth

Atlassian hướng dẫn:

~~~bash
# HÀNH ĐỘNG GHI THẬT. Thực hiện chỉ khi package/version/feed đã được duyệt.
dotnet nuget push "dist/Commerce.Checkout.Contracts.1.4.0.nupkg" \
  --source "bitbucket" \
  --api-key "$BITBUCKET_PACKAGES_TOKEN"
~~~

Lệnh này giả định nguồn tên `bitbucket` đã được cấu hình với URL `nuget.apkg.io/.../index.json` và identity phù hợp; dùng built-in token chỉ khi publish package thuộc **repository đang chạy Pipelines**. **Không truyền API key lên nuget.org** bằng cách quên `--source`.

**Cảnh báo vận hành:** `--api-key` đặt giá trị vào argument của process, có thể bị quan sát trên host/log tùy runtime. Trên NuGet/.NET SDK phiên bản hỗ trợ, cân nhắc **`NUGET_API_KEY` environment variable** hoặc cơ chế credentials an toàn do tổ chức kiểm thử; tuyệt đối không in token, dùng `set -x` hoặc chia sẻ process diagnostics chứa secret.

### 11.3. Pattern tạo config tạm trong CI

~~~bash
set -eu
test -n "$BITBUCKET_PACKAGES_USERNAME"
test -n "$BITBUCKET_PACKAGES_TOKEN"

# Bản config tạm KHÔNG thuộc thư mục source/CI artifacts.
umask 077
NUGET_CFG="$(mktemp)"
trap 'rm -f "$NUGET_CFG"' EXIT
printf '%s\n' '<?xml version="1.0" encoding="utf-8"?>' \
  '<configuration><packageSources /></configuration>' > "$NUGET_CFG"

# Lệnh add source ghi credential vào file tạm. Không log file này.
dotnet nuget add source \
  "https://nuget.apkg.io/$BITBUCKET_WORKSPACE/index.json" \
  --name bitbucket \
  --username "$BITBUCKET_PACKAGES_USERNAME" \
  --password "$BITBUCKET_PACKAGES_TOKEN" \
  --store-password-in-clear-text \
  --configfile "$NUGET_CFG"

# Đã có nupkg được test/đóng gói từ bước phía trên.
# GHI THẬT: không chạy trên repo thực chỉ để thử cú pháp.
dotnet nuget push "dist/Commerce.Checkout.Contracts.1.4.0.nupkg" \
  --source bitbucket \
  --api-key "$BITBUCKET_PACKAGES_TOKEN" \
  --configfile "$NUGET_CFG"
~~~

Đây là **pattern minh họa trên container Linux dùng dotnet CLI**, không phải runbook universal. Cần kiểm tra CLI/.NET SDK thực tế, quyền repo và khả năng registry; **ClearTextPassword chỉ được chấp nhận trong tệp tạm có quyền hạn chế rồi xóa**, không đưa vào source Git. Sau publish, cài lại package trong **consumer project thử** để xác minh feed thực trả nội dung đúng.

### 11.4. NuGet package version và symbols

NuGet có các điểm khác npm:

- Tên package thường dạng `Company.Product.Component`, không có cú pháp `@scope/name`.
- Package version ổn định `1.4.0`, prerelease `1.5.0-rc.1`, không dùng `1.5.0rc1` của PEP 440 làm nguyên tắc chung.
- `.nupkg` là gói chính; `.snupkg` dùng symbols/source debugging nếu được sản xuất và feed hỗ trợ.
- NuGet feed có thể cần `nuget.config`, `packageSources`, `packageSourceCredentials`/credential provider.
- Một `PackageReference` mới phải được restore/build/test ở **dự án consumer**, không đủ nếu chỉ nhìn file upload.

## 12. PyPI: nhận diện source distribution và wheel

Trong Python, một **distribution package** không giống module import. Ví dụ tên phân phối `commerce-analytics-utils` có thể được import dưới tên `commerce_analytics`. Tên phân phối thường được **chuẩn hóa** (dấu `-`/`_`/`.` có quy tắc), cần kiểm tra để tránh trùng/typosquatting.

### 12.1. Cấu trúc Python project

~~~text
analytics-utils/
  pyproject.toml
  README.md
  LICENSE
  src/
    commerce_analytics/
      __init__.py
      helpers.py
  tests/
    test_helpers.py
  bitbucket-pipelines.yml
~~~

### 12.2. Metadata PEP 621 và backend

~~~toml
[build-system]
requires = ["hatchling>=1,<2"]
build-backend = "hatchling.build"

[project]
name = "commerce-analytics-utils"
version = "1.4.0"
description = "Internal analytics helpers"
readme = "README.md"
requires-python = ">=3.10"
dependencies = []

[project.urls]
Repository = "https://bitbucket.org/commerce/analytics-utils"
~~~

**Đây là ví dụ metadata**, không phải dự án đã được tạo. Với backend Hatchling, phải bảo đảm **package discovery/path** tương ứng thư mục thật trong `src`; nếu tên phân phối và tên module khác nhau, cần cấu hình target rõ ràng theo backend. Có thể dùng setuptools, Flit, Hatchling, Poetry, uv tùy tổ chức.

### 12.3. Tạo wheel và sdist

~~~bash
set -eu
python -m pip install --upgrade build twine pytest
python -m pytest

# Tạo source distribution (.tar.gz) và wheel (.whl).
python -m build
python -m twine check dist/*
sha256sum dist/*
~~~

Trong CI production, **pin versions của build/test tools** và kiểm soát dependency resolution; lệnh `--upgrade` ở ví dụ giúp học cú pháp, không phải tiêu chuẩn reproducible release. Một project có native extensions cần wheel phù hợp **Python ABI / OS / CPU architecture**, không đơn giản là mọi nơi đều dùng được `py3-none-any.whl`.

### 12.4. Hai file phân phối

| File | Bản chất | Consumer cài ra sao? |
| --- | --- | --- |
| `commerce_analytics_utils-1.4.0.tar.gz` | **sdist**: source package (build tại máy tiêu thụ nếu cần) | pip/build backend tạo wheel khi cài |
| `commerce_analytics_utils-1.4.0-py3-none-any.whl` | **wheel**: bản phân phối sẵn sàng cài cho Python thuần | pip giải nén/install wheel |

**Tên file thực tế phụ thuộc chuẩn normalization và backend**, không đoán cố định. `twine check` kiểm metadata/readme của distributions; nó **không thay thế unit/security tests**, cũng không chứng minh một wheel native tương thích mọi máy.

### 12.5. PyPI version theo PEP 440

Ví dụ cùng ý nghĩa “1.5 release candidate 1”:

~~~text
npm/NuGet:  1.5.0-rc.1
PyPI:       1.5.0rc1
~~~

Python tuân **PEP 440** về version ordering/normalization; không copy nguyên quy tắc SemVer npm rồi giả định PyPI sẽ hiểu mọi chuỗi. Cần kiểm tra `packaging.version` hoặc công cụ chuẩn và nhất quán giữa package metadata, Git tags và release notes.

## 13. PyPI trong Bitbucket Packages: upload an toàn

Endpoint Bitbucket:

~~~text
https://pypi.apkg.io/<workspace-slug>
~~~

Atlassian mô tả **twine**, **pip**, **uv**, **Poetry** là các clients được hỗ trợ cho registry PyPI. Khi publish, có thể dùng `.pypirc` với một mục registry Bitbucket; **không lưu plaintext token thật trong file được commit**.

### 13.1. Mẫu `.pypirc` chỉ để giải thích

~~~ini
[distutils]
index-servers =
    bitbucket

[bitbucket]
repository = https://pypi.apkg.io/commerce
username = <atlassian-email>
password = <atlassian-api-token>
~~~

Trong CI, thay bằng **environment variables của Twine** hoặc một file tạm an toàn, không ghi `<atlassian-api-token>` thật vào repository. **Registry upload URL không phải trang web pypi.org**; không dùng `twine upload dist/*` trần nếu mục đích là Bitbucket, vì lệnh mặc định có thể gửi tới **PyPI công cộng**.

### 13.2. Publish bằng Twine và native Pipelines credentials

~~~bash
set -eu
test -n "$BITBUCKET_PACKAGES_USERNAME"
test -n "$BITBUCKET_PACKAGES_TOKEN"
test -d dist

python -m twine check dist/*
sha256sum dist/*

# Environment variables được Twine hỗ trợ, tránh tạo .pypirc có token.
export TWINE_USERNAME="$BITBUCKET_PACKAGES_USERNAME"
export TWINE_PASSWORD="$BITBUCKET_PACKAGES_TOKEN"

# GHI THẬT: chỉ publish sau approval đến Bitbucket, không phải pypi.org.
python -m twine upload \
  --repository-url "https://pypi.apkg.io/$BITBUCKET_WORKSPACE" \
  dist/*
~~~

Ví dụ giả định `dist/` chỉ chứa **đúng version đã qua kiểm tra**. Không dùng `dist/*` nếu thư mục đang chứa **nhiều phiên bản từ builds cũ**; cần dọn dist trước build hoặc dùng paths rõ ràng. `TWINE_PASSWORD` vẫn là secret trong runtime, không echo/log nó.

### 13.3. Không nhầm Bitbucket PyPI với TestPyPI và PyPI công khai

| Đích | URL chính | Khi nào dùng? |
| --- | --- | --- |
| **Bitbucket Packages PyPI** | `pypi.apkg.io/<workspace>` | Thư viện nội bộ liên kết với Bitbucket repository |
| **PyPI public** | `pypi.org` / `upload.pypi.org` | Package công khai cho cộng đồng |
| **TestPyPI** | `test.pypi.org` | Thử quá trình xuất bản public trước khi lên PyPI thật |

**PyPI Trusted Publishing** dùng OIDC với **các CI provider được PyPI hỗ trợ**; không tự giả định Bitbucket Pipelines là trusted publisher được PyPI chấp nhận. Đối với Bitbucket native registry, sử dụng cơ chế `BITBUCKET_PACKAGES_*` được Atlassian tài liệu hóa; đối với **pypi.org** chọn token/Trusted Publishing theo provider và cấu hình thực tế.

### 13.4. Kiểm thử cài package trong môi trường sạch

Một project Python tiêu thụ package:

~~~bash
python -m venv .venv
. .venv/bin/activate

# ĐÃ CẤU HÌNH AUTH/INDEX BITBUCKET AN TOÀN trong môi trường thử.
python -m pip install "commerce-analytics-utils==1.4.0"
python -m pip show commerce-analytics-utils
python -c "import commerce_analytics; print('import ok')"
~~~

Ví dụ `pip install` giả định index/auth đã cấu hình để lấy đúng package Private/Internal; nếu không, pip có thể dùng **public PyPI** hoặc từ chối. **Không nhúng token trong command line hoặc `requirements.txt`**.

## 14. Chọn đúng registry đích để không rò package

### 14.1. “Publish succeeded” chưa chứng minh đăng đúng nơi

| Nếu chạy... | Đích có thể bị chọn | Rủi ro |
| --- | --- | --- |
| `npm publish` không có config | npm registry mặc định, thường npmjs.com | Thư viện nội bộ có thể ra công cộng |
| `dotnet nuget push` không `--source` rõ | NuGet source/default config | Publish sai feed hoặc lỗi auth |
| `twine upload dist/*` không `--repository(-url)` | PyPI công cộng theo Twine mặc định | Đăng nhầm package public |
| `pip install` không kiểm `index-url` | Public PyPI | Dependency confusion nếu tên trùng |

**Trước khi gửi dữ liệu**, in ra **URL registry không chứa secret** và xác nhận hostname, workspace slug, package name/version. Tốt nhất để publish config được code review và ràng buộc hostname trong release script; việc pass token đúng nhưng gửi nhầm server vẫn là lỗi nghiêm trọng.

### 14.2. Dependency confusion

Một hệ thống vừa cấu hình private registry vừa fallback public có thể cài một package **trùng tên ở registry khác** nếu resolver/priority cấu hình không rõ. Điều này đặc biệt nguy hiểm với những gói nội bộ đặt tên phổ biến.

Biện pháp:

- Dùng npm scopes có mapping chính xác.
- NuGet `packageSourceMapping` hoặc chính sách nguồn đã phê duyệt.
- Với Python, dùng index rõ ràng theo dependency/tool; cân nhắc `explicit` sources trong uv/Poetry.
- Pin versions/hashes/lockfiles theo công cụ hỗ trợ.
- Không để CI tự động ưu tiên public package thay package nội bộ cùng tên.
- Xác minh **download URL/source** khi consumer lần đầu cài.

### 14.3. Private/Internal là quyết định bảo mật

Internal cho phép workspace members cài **binary/sdist/tarball**, dù họ không đọc Git repo. Nếu sdist chứa source code proprietary hoặc npm tarball chứa source map, Internal vẫn có thể lộ phần không mong muốn. **Review nội dung package chính là review những gì consumer được thấy**, không chỉ review quyền repo.

## 15. Phiên bản và quy trình release

### 15.1. SemVer và PEP 440

Ví dụ thay đổi:

| Loại thay đổi | npm/NuGet minh họa | PyPI minh họa | Diễn giải |
| --- | --- | --- | --- |
| Bugfix tương thích | `1.4.1` | `1.4.1` | Patch |
| Thêm API tương thích | `1.5.0` | `1.5.0` | Minor |
| Thay đổi không tương thích | `2.0.0` | `2.0.0` | Major |
| Bản thử trước phát hành | `2.0.0-rc.1` | `2.0.0rc1` | Prerelease |
| Bản dev Python | Không có một quy tắc chung | `2.0.0.dev1` | Dev release theo PEP 440 |

**SemVer là chính sách phiên bản**, không thể đảm bảo tương thích nếu nhóm không kiểm API contract. Đặc biệt, thay đổi JSON schema, CLI behavior, dependency hoặc Python supported versions có thể là breaking change dù code build thành công.

### 15.2. Version nằm ở đâu?

~~~text
npm:
  package.json → version

NuGet:
  .csproj → Version hoặc PackageVersion

PyPI:
  pyproject.toml → project.version
  (hoặc backend dynamic version, theo cấu hình)
~~~

Nếu Git tag `v1.5.0` không trùng package metadata `1.4.0`, pipeline nên **dừng trước publish**. Tag Git là một dấu mốc source code; **không tự kiểm chứng package version**.

### 15.3. Release candidate và “latest”

Với npm, nên dùng `--tag next` cho `1.5.0-rc.1` để consumer mặc định không vô tình nhận prerelease. Với NuGet và PyPI, prerelease được phân biệt theo version ordering/consumer flags; không có npm `latest` dist-tag tương đương hoàn toàn.

### 15.4. Version không nên bị ghi đè

Một package name/version đã publish nên được xem là **release identity cố định**. Nếu có lỗi:

1. Điều tra gói đã công bố và người tiêu thụ bị ảnh hưởng.
2. Sửa code và tạo **version mới** với bằng chứng test.
3. Đánh dấu deprecated/unlist/yank khi registry và policy cho phép, thay vì cố ghi đè cùng version.
4. Ghi sự cố vào release notes và audit.

Đối với npm public registry, tên/version đã xuất bản **không được tái sử dụng ngay cả sau unpublish** theo npm docs; Bitbucket Packages có thao tác xóa version riêng, nhưng **không suy diễn cơ chế tái sử dụng từ public npm cho tất cả registry**. Thiết kế release an toàn vẫn là version mới khi bytes khác.

## 16. Liên kết package với commit nguồn và pipeline

### 16.1. Release manifest được khuyến nghị

Một file release evidence (do nhóm quản lý) có thể ghi:

~~~json
{
  "workspace": "commerce",
  "repository": "checkout-contracts",
  "source_commit": "1111111111111111111111111111111111111111",
  "pipeline_build_number": 841,
  "package_type": "npm",
  "package_name": "@commerce/checkout-contracts",
  "package_version": "1.4.0",
  "registry": "https://npm.apkg.io/commerce/",
  "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "test_result": "PASSED",
  "release_approval": "CHG-2026-041"
}
~~~

Đây là **mẫu minh họa, không phải payload API chuẩn** của Bitbucket. Repo/commit/digest thực phải lấy từ **pipeline và bytes đã build**, còn `test_result`, `release_approval` từ nguồn đáng tin cậy có quyền. Không để người đóng góp tùy ý sửa JSON thành `PASSED` rồi coi là security gate.

### 16.2. Các biến nguồn có sẵn

~~~text
BITBUCKET_WORKSPACE
BITBUCKET_REPO_SLUG
BITBUCKET_COMMIT
BITBUCKET_BUILD_NUMBER
BITBUCKET_PIPELINE_UUID   (khi được cung cấp ở runtime)
~~~

`BITBUCKET_COMMIT` là revision kích hoạt pipeline, `BITBUCKET_BUILD_NUMBER` là số lần build. **Source Pipeline link** trong Packages có ích để mở log CI, nhưng khi cần chứng minh bytes, vẫn lưu **checksum/digest của file thực tế được publish** và metadata package/version.

### 16.3. Kiểm tra Source Pipeline trên UI

1. Mở **Packages** tại workspace/project/repository.
2. Chọn package đã publish, rồi chọn **version** cần kiểm tra.
3. Xem metadata package type, name, version, thời gian và người/identity publish.
4. Nếu phát hành bằng native Pipelines credentials, tìm **Source Pipeline**.
5. Mở pipeline, xác minh **repository, branch/commit SHA, test/build steps và release gate**.
6. Đối chiếu package version và checksum từ release manifest với consumer install.

Không xem “Package có link Source Pipeline” là chứng nhận đã pass mọi vulnerability check; pipeline có thể publish **dù script bỏ qua test** nếu cấu hình sai. Muốn release đáng tin, quy tắc test, branch và quyền publish phải độc lập với link.

## 17. Bitbucket Pipelines: tách PR checks và publish release

### 17.1. Không publish từ mọi PR

Ví dụ cấu trúc:

~~~yaml
image: node:24-bookworm

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate package content on PR
          script:
            - npm ci
            - npm test
            - npm run build
            - npm pack --dry-run

  custom:
    publish-npm:
      - step:
          name: Authorized npm release
          script:
            - echo "Use the guarded native-auth publish script from section 9"
~~~

Đây là **khung mô tả cấu trúc**, không tự publish trong custom step chỉ có `echo`. Nhánh PR **không cần publish token** để chạy pack/dry-run. Release custom pipeline cần **được chạy từ commit đã phê duyệt**, được bảo vệ bằng quyền/branch restrictions và có script thật kiểm tra mọi preconditions.

### 17.2. Vì sao không chỉ dùng `tags: 'v*'`?

Tag `v1.4.0` là tín hiệu thuận tiện, nhưng nếu người dùng có thể tạo tag ở commit chưa được review, pipeline phát hành tự động có thể đưa package chưa kiểm tra lên registry.

Quy trình cứng hơn:

- Giới hạn ai được tạo/sửa release tags; ưu tiên signed/protected tags theo khả năng công cụ.
- Xác minh tag trỏ tới commit hợp lệ trên nhánh phát hành được bảo vệ.
- So version trong tag với `package.json`/`.csproj`/`pyproject.toml`.
- Chạy lại test/pack hoặc kiểm chứng **đúng artifact đã test**.
- Cần approval/permission trước publish thực.
- Không để job release tự đẩy tag quay lại repository rồi kích hoạt vòng lặp builds nếu chưa kiểm soát.

### 17.3. Build once và chuyển artifact

Đối với pipeline nhiều bước, nên giữ **đúng tarball/nupkg/wheel/sdist đã kiểm tra** làm shared artifacts và dùng chúng trong publish step sau, không build lại trong publish:

~~~text
Step 1: Build + Test + Pack
  → package files + checksum + metadata

Step 2: Approve/manual publish
  → verify checksum và release identity
  → upload chính package file đã kiểm tra

Step 3: Consumer smoke test
  → install đúng registry/version ở môi trường sạch
~~~

Lưu ý: `npm publish` mặc định **đóng gói lại thư mục**, do đó nếu yêu cầu **chính xác cùng tarball bytes**, publish **tarball đã tạo bằng `npm pack`** (`npm publish <tarball-file>`) theo khả năng npm. NuGet `dotnet nuget push` nhận chính `.nupkg`; Twine upload nhận đúng `dist/*.whl`/`*.tar.gz`. Đây là khác biệt cần nhận diện khi xây release pipeline nghiêm ngặt.

**Pipelines shared artifacts** là cơ chế chuyển file trong pipeline, có thời hạn lưu trữ; không dùng nó làm kho package lâu dài thay cho registry.

## 18. Package publishing và CI/CD khác deployment

### 18.1. Luồng thư viện

~~~text
Library PR → Merge → Build/test → Package v1.4.0 → Publish registry
                                      ↓
                              Consumer chọn v1.4.0
                                      ↓
                         Consumer build/test qua PR
                                      ↓
                          Application deployment riêng
~~~

Một **package version đã publish** không làm các repository consumer tự sửa `package-lock.json`, `PackageReference` hoặc `requirements.txt`. Cần quy trình dependency update/automation có review và CI.

### 18.2. Tác động lên merge checks

- CI kiểm package contents/test của PR là **build status** hỗ trợ review.
- **Merge checks** trên Bitbucket Cloud đánh giá approvals, tasks, build statuses... theo gói và cấu hình.
- Free/Standard có thể chỉ cảnh báo với built-in checks; Premium cần bật cơ chế enforcement để chặn khi chưa đạt.
- Một pipeline publish thành công **không phải** là bằng chứng PR đã được review hoặc ứng dụng consumer đã được triển khai.
- Đừng dùng quyền publish package để bypass branch restrictions hoặc ép tự merge PR.

### 18.3. Runner và third-party registries

Pipelines có thể chạy trên hạ tầng Atlassian hoặc self-hosted runner. Với runner:

- **Linux Docker** thường thuận tiện khi dùng Node/.NET/Python build images.
- **Linux Shell/Windows/macOS shell** cần công cụ thật trên host và quản lý state riêng.
- Runner có thể nhìn thấy network nội bộ; không cấp quyền registry production rộng cho mọi PR.
- Native Packages credentials vẫn chịu **repository scope**; việc runner có nhãn `pool.release` **không tự cấp quyền publish package khác**.
- Nếu publish ra **npmjs.com/nuget.org/pypi.org**, sử dụng credentials và quy trình riêng của nhà cung cấp, không tự dùng Bitbucket Packages token như public registry token.

## 19. Tiêu thụ package và thử nghiệm sau publish

Publish thành công chưa đủ nếu package thiếu file hoặc consumer không thể restore. Bước smoke test nên chạy trong **môi trường sạch**:

### 19.1. npm consumer

~~~bash
# Đã cấu hình scope registry + auth an toàn.
npm view "@commerce/checkout-contracts@1.4.0" version \
  --registry "https://npm.apkg.io/commerce/"

# Trong consumer test project đã có dependency khai báo:
npm ci
npm test
~~~

Nếu `npm ci` lấy dependency từ lockfile cũ, hãy cập nhật lockfile trong PR consumer một cách có kiểm soát, không sửa package version ở cache rồi tin rằng `npm ci` đã cài bản mới.

### 19.2. NuGet consumer

~~~bash
# Trong project sandbox đã cấu hình source bitbucket/credentials.
dotnet add src/ConsumerApp/ConsumerApp.csproj package \
  Commerce.Checkout.Contracts --version 1.4.0 --source bitbucket
dotnet restore src/ConsumerApp/ConsumerApp.csproj
dotnet test tests/ConsumerApp.Tests/ConsumerApp.Tests.csproj
~~~

Tên project chỉ mang tính ví dụ. Nếu project sử dụng central package management/locked restore, cần cập nhật `Directory.Packages.props`/lockfile đúng workflow; không sửa package references trùng nhau.

### 19.3. PyPI consumer

~~~bash
# Trong venv test đã cấu hình Bitbucket PyPI index/auth.
python -m pip install "commerce-analytics-utils==1.4.0"
python -m pip show commerce-analytics-utils
python -c "import commerce_analytics; print('OK')"
~~~

**Không tự động kết luận package đến từ Bitbucket** chỉ vì `pip install` thành công. Kiểm tra resolved index/download URL và metadata, tránh dependency confusion.

### 19.4. Bằng chứng hậu kiểm

| Kiểm chứng | Bằng chứng |
| --- | --- |
| Đúng registry | URL `*.apkg.io/<workspace>` trong log/config đã ẩn token |
| Đúng package | Name/PackageId/distribution name |
| Đúng version | Metadata + package listing |
| Đúng bytes | Hash/checksum/trusted release record |
| Đúng pipeline | Source Pipeline link hoặc release audit |
| Consumer cài được | npm ci / dotnet restore / pip install thành công |
| API tương thích | Consumer tests/contract checks thành công |

## 20. Quản lý vòng đời: version, xóa, deprecate và chi phí

### 20.1. Version mới thay vì overwrite

Trong phát hành có kiểm soát, một version phải đại diện cho **nội dung có thể truy vết**. Nếu file version 1.4.0 sai, cách an toàn là **tạo version mới 1.4.1**, đồng thời cảnh báo consumer của 1.4.0. Việc xóa trực tiếp có thể phá builds cũ chưa có cache hoặc môi trường mới đang restore.

### 20.2. Thao tác xóa trên Bitbucket Cloud

Tài liệu Atlassian ghi:

- Người có **repository Write/Admin** có thể xóa **package version**.
- **Repository Admin** có thể xóa **toàn bộ package** và các versions.
- Sau xóa, consumer không còn tải bản đã xóa; lưu trữ có thể được giải phóng sau đó.
- Với package private/internal, thay đổi visibility cũng cần được quản trị có quyền.

**Không dùng xóa version như một thao tác tự động mỗi lần publish lỗi 409.** Cần đánh giá impact, record usage, kế hoạch thay version và phê duyệt theo chính sách.

### 20.3. Storage và network billing

Atlassian tính **Packages Storage** theo GB lưu trữ và **Packages Network** theo GB truyền ra (downloads/egress). Những lượt tải thường xuyên từ CI hoặc tạo vô số versions có thể làm tăng chi phí dù Git repository dung lượng nhỏ.

Theo thông tin gói/usage **thời điểm 12/2026**, Standard/Premium có phần allowance và overages; giá cụ thể có thể thay đổi. Cần kiểm tra **Workspace settings / Organization billing → Usage/Meters** và chính sách retention trước khi publish tự động mọi commit.

### 20.4. Xóa repository và workspace

Atlassian lưu ý xóa **repository hoặc workspace** khiến những packages được liên kết **không còn truy cập được**; dữ liệu có thể được giữ trong hệ thống tới **30 ngày** theo chính sách xóa, với ảnh hưởng billing khác nhau. **Không được coi package registry là kho lưu trữ lâu dài độc lập với repository/workspace nguồn** khi thiết kế business continuity.

## 21. Bảo mật chuỗi cung ứng phần mềm (supply chain)

### 21.1. Có thể tấn công ở những đâu?

~~~mermaid
flowchart LR
    S["Source + PR"] --> C["CI runner + dependencies"]
    C --> P["Pack + signing"]
    P --> R["Package registry"]
    R --> I["Consumer installs"]
    I --> A["Application release"]
    S -. "unreviewed change" .-> C
    C -. "compromised dependency/runner" .-> P
    P -. "secret in package" .-> R
    R -. "wrong registry/version" .-> I
~~~

### 21.2. Các biện pháp cần có

1. **Branch/PR protection:** release source phải qua review; CI bắt buộc theo gói/cấu hình.
2. **Dependency hygiene:** lockfiles, allowed registries, scanner, SBOM và license compliance.
3. **Release identity:** source commit, pipeline UUID, package version, SHA256/digest, khi cần có signing/attestation.
4. **Registry permissions:** Admin tạo/xóa, Write publish, Read consume; token chỉ đủ phạm vi.
5. **No secret in package:** kiểm `npm pack --dry-run`, inspect nupkg/wheel/sdist, kiểm config files.
6. **Least privilege runner:** không đưa credentials production vào untrusted PR pipeline.
7. **Package integrity:** kiểm consumer download/hash/signature theo công cụ và nguồn trusted.
8. **Audit:** ai publish, pipeline nào, artifact nào, version nào, commit nào và incident nào.

### 21.3. Artifact provenance khác Source Pipeline link

Một link tới pipeline chứng minh **Bitbucket biết workflow đã publish version đó**. Nó không tự chứng minh pipeline chạy trên host đáng tin, toàn bộ unit/integration tests đạt, hoặc artifact không bị đổi trước upload. Với phát hành nhạy cảm, nên thêm:

- SHA-256 của file `.tgz/.nupkg/.whl/.tar.gz` sau khi đóng gói.
- Kết quả quality/security checks gắn với **đúng revision và artifact**.
- Identity CI/release approval không do tác giả PR tự giả lập.
- Kho/tài liệu audit bất biến hoặc chữ ký theo chính sách.

## 22. Ma trận kiểm thử quy trình package

| Tình huống | Kết quả mong muốn |
| --- | --- |
| npm `package.json` version 1.4.0 nhưng tag v1.5.0 | **BLOCK**, sửa version/tag phù hợp |
| npm pack thiếu `dist/index.js` | **BLOCK** trước publish |
| NuGet PackageId khác package đã tạo trong Bitbucket | **BLOCK**, kiểm tra metadata |
| NuGet tạo `.snupkg` nhưng feed không hỗ trợ | Không gửi nhầm symbols package |
| Python wheel thiếu module import được | **BLOCK** sau smoke test |
| PyPI version `1.4.0-rc.1` không hợp policy PEP 440 | Chuẩn hóa version và kiểm tra trước publish |
| Registry URL trỏ npmjs.com thay Bitbucket | **BLOCK**, không gửi nội dung/tokens |
| Local Atlassian API token thiếu `write:package:bitbucket` | Dừng, yêu cầu credential đúng quyền |
| Native Pipelines token muốn ghi package repo khác | Dừng, dùng token/scopes được cấp riêng |
| Private package có consumer không được đọc repo | Cài bị từ chối, không chia sẻ token công khai |
| Internal package trong cùng workspace | Workspace member có thể đọc, không tự được publish |
| Pipeline test fail | **Không publish** |
| Version đã tồn tại với digest khác | **Không overwrite**, điều tra/tạo version mới |
| Publish timeout, chưa biết thành công không | Tra cứu registry/name/version/checksum trước retry |
| Chạy lại pipeline cùng commit/build | Không publish một version khác nội dung |
| npm prerelease bị gán `latest` | Sửa dist-tag policy, đánh giá tác động consumer |
| Consumer cài từ public index trùng tên | **BLOCK dependency confusion**, sửa source mapping |
| Source Pipeline link không có | Kiểm tra dùng native auth hay token ngoài; không giả bằng chứng |
| Xóa version đang được consumer dùng | Dừng, review impact và release migration |

## 23. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Không thấy menu Packages | Workspace Free, chưa liên kết org, quyền hoặc rollout | Kiểm gói Standard/Premium, organization và admin |
| Create Package bị từ chối | Không có Repository Admin | Nhờ admin tạo record, không tự bypass |
| `npm publish` trả 401/403 | Auth npmrc, token/scopes hoặc repo permissions | So hostname/workspace/scope, native vs API token |
| npm cảnh báo `private` | `package.json private:true` | Xem ý định: package publish cần bỏ chặn có kiểm soát |
| npm gửi sai lên npmjs | `publishConfig`/`.npmrc`/flag chưa đúng | Chặn, kiểm target registry trước lệnh ghi |
| npm tarball thiếu mã | `files`, `.npmignore`, build chưa chạy | `npm pack --dry-run` và kiểm `dist` |
| npm version đã dùng | Tên/version đã publish | Tạo version mới, không đè |
| npm prerelease thành latest | Dist-tag mặc định hoặc cấu hình sai | `--tag next` và chính sách tags |
| `dotnet pack` không tạo nupkg | Sai project, SDK, `IsPackable` hoặc build fail | Kiểm `.csproj`, SDK, output path |
| NuGet `PackageId`/version không khớp | Metadata build khác release record | Chốt version từ nguồn tin cậy |
| NuGet 401 với feed | Chưa add source/credentials, token sai | Kiểm `nuget.config` tạm, source URL, scopes |
| NuGet push tới nuget.org | Source mặc định/alias sai | Dùng `--source bitbucket` và verify URL |
| NuGet restore thiếu dependency | `<clear />` xóa public feed cần thiết | Thiết kế source mapping có kiểm soát |
| Python `No module named build` | Chưa cài build backend/tool | Pin/cài build trong CI |
| `twine check` fail | README/metadata không hợp lệ | Sửa `pyproject.toml`, build lại version chưa publish |
| Twine upload ra PyPI public | Quên `--repository-url` | Hủy thao tác, xử lý incident nếu đã lộ |
| Python wheel install được nhưng import fail | Package discovery sai, file thiếu | Test venv sạch, xem wheel contents |
| PEP 440 version không hợp lệ | Copy SemVer prerelease sang Python | Sử dụng `1.5.0rc1` và PEP 440 |
| Consumer nhận public package thay internal | Index config/mapping/lock không rõ | Ràng buộc registry và kiểm download source |
| Consumer không cài được Internal | Không phải workspace member/thiếu token đọc | Xác minh visibility và identity |
| Publish từ native Pipelines mà không thấy Source Pipeline | Không dùng native auth hoặc UI dữ liệu chưa hiển thị | Kiểm version details, pipeline và tài liệu hiện hành |
| Publish timeout rồi retry bị conflict | Lần đầu có thể đã thành công | Query package/version/digest trước retry |
| CI logs lộ token hoặc config | Echo env, shell trace, upload file config | Thu hồi/rotate, redaction và audit |
| Storage/network tăng mạnh | Mỗi commit publish package hoặc consumer tải liên tục | Giảm trigger, retention/consumption strategy |
| Repo bị xóa, package không tải được | Package liên kết với repository | Lập kế hoạch migration, không xem registry tách biệt |

### Thứ tự chẩn đoán

1. **Registry type:** npm, NuGet hay PyPI? Đã tạo đúng package record?
2. **Workspace/repository:** đúng nơi, đúng tên và access Private/Internal?
3. **Client/version:** npm/Node, .NET SDK/NuGet, Python/Twine có tương thích?
4. **Metadata:** package name và version có đúng theo ngôn ngữ?
5. **Build/pack:** nội dung file đủ và test/scan đạt không?
6. **Auth:** native token repo-scoped hay scoped Atlassian API token, quyền phù hợp?
7. **Target URL:** có thực là `npm.apkg.io`, `nuget.apkg.io` hoặc `pypi.apkg.io`?
8. **Publish:** timeout/conflict/permission; kiểm registry trước retry mutation.
9. **Consumer:** đã cài từ đúng registry trong môi trường sạch, đúng version/digest?
10. **Audit:** Source Pipeline, commit SHA, file checksum, release approval và logs đã che secret?

## 24. Tình huống thực hành: ba nhóm, ba loại package

**Bối cảnh:** workspace `commerce` có ba nhóm cùng phát hành thư viện nội bộ cho các ứng dụng khác.

### 24.1. Nhóm Frontend: npm

~~~text
Repo             : commerce/checkout-contracts
Package          : @commerce/checkout-contracts
Version          : 1.4.0
Registry         : https://npm.apkg.io/commerce/
Access           : Internal
Release gate     : PR reviewed, tests/typecheck pass
Pack verification: npm pack --dry-run + SHA256
Publish action   : npm publish
Consumer test    : npm install / npm ci qua scope registry
~~~

**Bài tập:** cố tình bỏ `dist` khỏi `files`, chạy `npm pack --dry-run` để thấy thiếu file; sửa metadata, rerun tests, rồi chỉ **publish trên sandbox** nếu được quyền.

### 24.2. Nhóm Backend: NuGet

~~~text
Repo             : commerce/payments-sdk-dotnet
PackageId        : Commerce.Payments.Client
Version          : 2.1.0
Registry         : https://nuget.apkg.io/commerce/index.json
Access           : Private
Release gate     : dotnet test + analyzers
Pack verification: dotnet pack + inspect .nupkg + SHA256
Publish action   : dotnet nuget push --source bitbucket
Consumer test    : dotnet restore/test qua feed có quyền
~~~

**Bài tập:** kiểm tra phiên bản trong `.csproj`, quan sát file `.nupkg`, mô tả khác biệt giữa PackageId với namespace .NET. Nếu có file `.snupkg`, giải thích mục đích symbol package.

### 24.3. Nhóm Data: PyPI

~~~text
Repo             : commerce/analytics-utils-python
Distribution     : commerce-analytics-utils
Import package   : commerce_analytics
Version          : 1.4.0
Registry         : https://pypi.apkg.io/commerce
Access           : Internal
Release gate     : pytest + metadata validation
Pack verification: python -m build + twine check + SHA256
Publish action   : twine upload --repository-url <Bitbucket URL>
Consumer test    : pip install trong venv sạch, import module
~~~

**Bài tập:** so file wheel/sdist, sửa một cấu hình khiến wheel không chứa module, quan sát smoke import thất bại; sau đó sửa build config và kiểm lại.

### 24.4. Bằng chứng nghiệm thu

| Yêu cầu | npm | NuGet | PyPI |
| --- | --- | --- | --- |
| Nhận biết metadata | `package.json` | `.csproj` | `pyproject.toml` |
| Nhận biết output | `.tgz` | `.nupkg` | `.whl` + `.tar.gz` |
| Có pre-publish tests | Có | Có | Có |
| Có package inspection | `npm pack --dry-run` | Kiểm nupkg | `twine check` |
| Đúng registry URL | npm.apkg.io | nuget.apkg.io | pypi.apkg.io |
| Token không ở Git/log | Đạt | Đạt | Đạt |
| Name/version được đối chiếu | Đạt | Đạt | Đạt |
| Consumer install test | Đạt | Đạt | Đạt |
| Truy vết về commit/pipeline | Đạt | Đạt | Đạt |

## 25. Câu hỏi tự kiểm tra

1. **Ba công cụ đóng gói chính là gì?** `npm pack`, `dotnet pack` và `python -m build`.
2. **Ba file phân phối thường gặp?** npm `.tgz`, NuGet `.nupkg`, Python `.whl`/`.tar.gz`.
3. **File chứa tên/version npm?** `package.json`.
4. **File chứa PackageId/Version NuGet?** SDK-style `.csproj` hoặc metadata NuGet tương ứng.
5. **File metadata Python theo chuẩn hiện đại?** `pyproject.toml`.
6. **Bitbucket Packages Cloud cần gói nào?** Standard/Premium theo tài liệu.
7. **Package được gắn với gì?** Một repository nguồn trong workspace.
8. **Private khác Internal?** Private theo quyền đọc repo; Internal cho các thành viên cùng workspace đọc binary/package, không cấp quyền đọc source repo.
9. **Ai tạo package mới?** Repository Admin được ủy quyền.
10. **Ai publish version?** Repository Write/Admin với auth/scopes tương ứng.
11. **Native Pipeline credentials tên gì?** `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN`.
12. **Native token dùng thoải mái cho package ở repo khác?** Không; mặc định scoped cùng repository.
13. **Npm registry endpoint?** `npm.apkg.io/<workspace>/`.
14. **NuGet feed có đuôi gì?** `nuget.apkg.io/<workspace>/index.json`.
15. **PyPI endpoint?** `pypi.apkg.io/<workspace>`.
16. **Tại sao `npm pack --dry-run` quan trọng?** Kiểm chính xác file có thể phát hành, tìm lộ secret/thiếu dist.
17. **NuGet `.snupkg` là gì?** Symbols package, không phải thư viện chính.
18. **PyPI `1.5.0rc1` có tương đương `1.5.0-rc.1` npm?** Về ý nghĩa prerelease có thể tương đương, nhưng cú pháp/chuẩn khác nhau.
19. **`npm publish` và `npm pack` khác nhau?** Publish gửi lên registry; pack chỉ đóng gói cục bộ.
20. **Nếu Twine không chỉ định đích, rủi ro gì?** Có thể publish nhầm lên PyPI công cộng.
21. **Nếu version đã publish nhưng bytes sai?** Điều tra, tạo version mới/deprecate theo policy; không ghi đè mù.
22. **Publish successful có đồng nghĩa ứng dụng consumer cập nhật?** Không, consumer phải nâng dependency và test/deploy riêng.
23. **Source Pipeline link là bằng chứng đầy đủ của security scan?** Không, chỉ là một phần provenance/audit.
24. **Vì sao dùng lockfile/registry mapping?** Hạn chế thay dependency bất ngờ và dependency confusion.
25. **Có nên publish từ PR của người ngoài với secret?** Không, phải kiểm source/review và trust boundaries.

## 26. Checklist trước khi publish package thật

**Định danh, registry và quyền**

- [ ] Xác định đúng **npm, NuGet hoặc PyPI** theo stack và công cụ consumer.
- [ ] Bitbucket workspace đã bật Packages theo gói Standard/Premium.
- [ ] Đã tạo đúng package record, name, repository và Private/Internal access.
- [ ] Registry URL trỏ tới đúng `*.apkg.io/<workspace>`, không phải public registry.
- [ ] Identity có repository Write/Admin và token scopes phù hợp.
- [ ] Native Pipelines token chỉ dùng cho package cùng repository, trừ khi có phương án auth riêng.

**Build và quality**

- [ ] Version chuẩn, khớp metadata, Git tag/release record và chưa bị dùng sai.
- [ ] PR đã review, merge checks/build tests được thực thi theo policy.
- [ ] Đã khóa/kiểm dependencies, dùng toolchain image được phê duyệt.
- [ ] `npm pack --dry-run` hoặc NuGet/Python package inspection đạt.
- [ ] Không có `.env`, token, secrets, file customer hoặc dump nhạy cảm trong package.
- [ ] SHA256/digest và metadata package được ghi vào release audit.
- [ ] SBOM/security/license scans theo mức rủi ro của package.

**Publish**

- [ ] Pipeline publish được kích hoạt bởi người/job được ủy quyền.
- [ ] Không đưa secret vào repo, YAML, log, artifact hoặc command output.
- [ ] Đã kiểm version tồn tại và xử lý trạng thái conflict/timeout có kiểm soát.
- [ ] Không dùng `|| true` để nuốt lỗi test/pack/upload.
- [ ] Trên npm không gán prerelease vào `latest` ngoài ý định.
- [ ] Trên NuGet chọn đúng source, kiểm package/symbols.
- [ ] Trên PyPI chỉ định đúng upload URL, không dùng public default.

**Hậu kiểm và vòng đời**

- [ ] Mở package version trên Packages UI; nếu native auth, kiểm **Source Pipeline**.
- [ ] Đối chiếu source commit, package version, checksum, pipeline/test evidence.
- [ ] Cài thử trong consumer project sạch từ đúng registry, không dùng package cached từ feed khác.
- [ ] Consumer tests/contract checks thành công; có kế hoạch nâng dependency.
- [ ] Có retention/version deletion policy, theo dõi storage/network usage.
- [ ] Có runbook thu hồi token, thay version sai và thông báo consumers.

## 27. Tổng kết và tài liệu tham khảo

**Nhận diện quy trình package** là xác định **metadata → build/pack tool → file đầu ra → registry URL → auth/permissions → publish command → consumer verification** của từng hệ sinh thái:

- **npm:** `package.json` → `npm test/build` → `npm pack` (`.tgz`) → `npm publish` → `npm view/install`.
- **NuGet:** `.csproj` → `dotnet test` → `dotnet pack` (`.nupkg`) → `dotnet nuget push` → `dotnet restore`.
- **PyPI:** `pyproject.toml` → `pytest` → `python -m build` (`.whl`/`.tar.gz`) → `twine check/upload` → `pip install`.

Trên **Bitbucket Cloud Packages**, phải **tạo package liên kết repository trước**, cấu hình **Private/Internal** và chọn đúng registry. Dùng native Pipeline credentials để hỗ trợ truy vết **Source Pipeline**, nhưng vẫn cần quản lý release identity, artifact digest, scan/approval, quyền tối thiểu và consumer smoke tests. **Publish package không đồng nghĩa deploy application.**

**Nguồn chính thức đã đối chiếu:**

1. [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — điều kiện Standard/Premium, tạo package, Private/Internal, quyền Admin/Write/Read, tokens và native Pipelines credentials.
2. [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/) — `npm.apkg.io`, scope, `.npmrc`, publish/consume, versions và Source Pipeline.
3. [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/) — `nuget.apkg.io`, `nuget.config`, `dotnet nuget push`, versions.
4. [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/) — `pypi.apkg.io`, Twine/uv/Poetry, upload/consume và version management.
5. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — `BITBUCKET_PACKAGES_USERNAME/TOKEN`, `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`.
6. [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/) — shared/scoped artifacts và chuyển đúng bytes giữa các bước CI.
7. [Atlassian — Deploy to npm](https://support.atlassian.com/bitbucket-cloud/docs/deploy-to-npm/) — mẫu publish từ Pipelines; ví dụ cũ phải điều chỉnh image/pipe/version.
8. [Atlassian — Packages adds PyPI and NuGet (24/06/2026)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support) — thời điểm hỗ trợ các registry.
9. [Atlassian — Trace packages back to their source pipeline (24/06/2026)](https://www.atlassian.com/blog/bitbucket/trace-packages-back-to-their-source-pipeline) — liên kết Source Pipeline cho package version.
10. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — Packages Storage/Network meters và overages.
11. [npm Docs — npm pack](https://docs.npmjs.com/cli/commands/npm-pack/) — dry-run, tarball/package files.
12. [npm Docs — npm publish](https://docs.npmjs.com/cli/commands/npm-publish/) — publish, version identity, file inclusion và dist-tags.
13. [Microsoft Learn — Create and publish NuGet using dotnet CLI](https://learn.microsoft.com/en-us/nuget/quickstart/create-and-publish-a-package-using-the-dotnet-cli) — `dotnet pack`, `dotnet nuget push`, API key practices.
14. [Microsoft Learn — dotnet pack](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-pack) — output `.nupkg`, config và flags.
15. [Python Packaging User Guide — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/) — `pyproject.toml`, wheel/sdist, build, upload.
16. [Python Packaging User Guide — Tool recommendations](https://packaging.python.org/en/latest/guides/tool-recommendations/) — build/upload tools và caveat Trusted Publishing.
17. [Python Packaging User Guide — Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/) — PEP 440 version semantics.
18. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR quality gates và Cloud plan enforcement.

*Lưu ý phiên bản và phạm vi:* Bài được biên soạn theo nguồn chính thức đối chiếu vào **tháng 12/2026**; Bitbucket Packages đã mở rộng hỗ trợ trong năm 2026. Tính năng, URL/CLI, loại token và giới hạn phí có thể thay đổi; luôn xác nhận với workspace và documentation thực tế. **Những lệnh `npm publish`, `dotnet nuget push` và `twine upload` là hành động ghi thật** — chỉ thực hành khi có **package sandbox, registry đúng, credentials phù hợp và quyền phát hành được phê duyệt**, không gửi thử thư viện nội bộ lên registry công cộng.
