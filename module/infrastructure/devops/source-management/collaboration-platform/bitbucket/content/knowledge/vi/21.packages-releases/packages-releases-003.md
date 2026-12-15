# Tổ chức package theo workspace và repository liên kết trong Bitbucket Cloud

> **Chương:** Gói và bản phát hành  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** Bitbucket Cloud **Packages**: namespace ở cấp workspace, từng package liên kết một repository, quyền truy cập Private/Internal, cách publish và consume, tích hợp Pipelines, phiên bản, chi phí, quản trị vòng đời. Tất cả tên workspace, repository, package, domain ứng dụng và phiên bản nghiệp vụ trong ví dụ đều giả định. Phần thực hành được thiết kế cho repository sandbox, không xuất bản package production ngoài ý muốn.

Một workspace `commerce-team` có ba repository: `shared-utils` xây thư viện TypeScript dùng chung, `payment-api` triển khai dịch vụ thanh toán, `storefront-web` phát triển giao diện. Nhóm muốn phát hành thư viện dùng chung và container image để các dự án khác cài đặt hoặc triển khai. Nếu chỉ đính file build vào pull request hoặc dùng artifacts của Pipelines, nhiều câu hỏi vẫn chưa được giải đáp: **Gói do repository nào sở hữu? Ai có quyền đọc mà không cần xem source? Ai được publish phiên bản mới? Registry URL nào dùng để cài package? Nếu xóa repository gốc thì các gói có còn dùng được?**

Bitbucket Packages là package registry tích hợp trong Bitbucket Cloud. Thiết kế của nó có **hai trục khác nhau**:

1. **Workspace** cung cấp **namespace cho registry** và điểm tập trung liệt kê/quản lý các package.
2. **Repository được liên kết** là **nguồn thẩm quyền truy cập** của package: quyền Admin, Write, Read và lựa chọn Private/Internal chi phối ai được tạo, xuất bản, tải hoặc xóa.

Vì vậy, **package nằm trong namespace workspace nhưng không phải một “kho gói dùng chung không có chủ sở hữu”**. Cần chọn repository liên kết có chủ đích, định nghĩa quyền và vòng đời rõ ràng.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Mô tả quan hệ giữa **workspace → package registry namespace → repository liên kết → package → version/tag**.
2. Phân biệt Git repository, project, package, package version, container tag/digest và Pipelines artifact.
3. Giải thích **project/workspace/repository Packages views** và vì sao việc xem danh sách theo project không làm project thành registry độc lập.
4. Xác định repository owner của thư viện dùng chung, container image hoặc package do một monorepo tạo.
5. Tạo một package theo đúng loại và **liên kết repository trước khi publish**.
6. Phân biệt **Private** và **Internal**; hiểu Internal cho phép thành viên workspace đọc package mà **không cấp quyền đọc source repository**.
7. Áp dụng đúng quyền repository Admin/Write/Read cho tạo package, publish version, consume và xóa.
8. Dùng Atlassian API token với các scopes `read:package:bitbucket` và `write:package:bitbucket` theo nhu cầu.
9. Hiểu giới hạn `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN` của Pipelines: mặc định chỉ truy cập package **liên kết cùng repository**.
10. Đọc những URL và lệnh minh họa cho container, npm, Maven, PyPI, NuGet mà không nhầm workspace slug với repository slug.
11. Thiết kế versioning, release provenance, immutable container tags và phân phối nhiều repository.
12. Lập kế hoạch quota, storage/network billing, dọn gói cũ và ảnh hưởng khi xóa repository/workspace.
13. Phân tích lỗi 401/403/404, thiếu package link, cross-repository authentication hoặc publish sai registry.
14. Xây bảng quản trị package cho một workspace có nhiều nhóm phát triển.

**Điều kiện:** Workspace Bitbucket Cloud có quyền sử dụng Packages trên gói **Standard hoặc Premium** theo tài liệu hiện hành. Người thực hành cần tài khoản/role phù hợp và repository sandbox. Đừng tạo, publish, delete hoặc đổi visibility trên các package production chỉ để kiểm tra bài học.

## 2. Bức tranh tổng thể: một workspace, nhiều repository, nhiều package

```text
Bitbucket Cloud workspace: commerce-team
│
├── Package Registry Namespace: commerce-team
│   │
│   ├── npm: @commerce-team/shared-utils
│   │        └── linked repository: shared-utils
│   │              versions: 1.2.0, 1.3.0
│   │
│   ├── Container: payment-api
│   │        └── linked repository: payment-api
│   │              tags: 1.4.0, release-2026-12
│   │
│   ├── Container: storefront-web
│   │        └── linked repository: storefront-web
│   │              tags: 2.6.0
│   │
│   └── Maven: commerce-common
│            └── linked repository: shared-utils
│                  versions: 3.1.0
│
├── Repository: shared-utils
├── Repository: payment-api
└── Repository: storefront-web
```

Sơ đồ minh họa một workspace có registry chung, nhưng **quyền và chủ sở hữu của từng gói được xác định theo repository liên kết**, không phải mọi thành viên workspace tự nhiên đều có quyền viết mọi package.

### 2.1. Bốn thứ “nằm cùng chỗ” nhưng không phải một

| Đối tượng | Chứa gì? | Ai quản trị? | Đầu ra |
| --- | --- | --- | --- |
| **Workspace** | Repositories, projects, namespace Packages, nhóm người dùng | Workspace admins | Phạm vi tổ chức |
| **Repository** | Git commits/branches, PRs, Pipelines YAML và permissions | Repository admins | Source, CI definitions |
| **Package** | Một tên gói/image liên kết repo, có nhiều versions/tags | Quyền kế thừa linked repo | Package identity |
| **Package version/image digest** | Một nội dung đã publish tại một phiên bản | Publisher theo policy | Đầu vào cài đặt/deployment |

**Liên kết repository không có nghĩa package tự được xây dựng hay xuất bản từ Git.** Phải tạo package trước, rồi thực hiện `npm publish`, `mvn deploy`, `docker push` hoặc công cụ tương ứng. Cũng không có nghĩa package sẽ tự thay đổi khi repo nhận commit mới.

### 2.2. Mô hình cần nhớ

```text
Registry URL / workspace namespace   → tìm địa chỉ package
Linked repository                    → kiểm soát quyền và ownership
Package type + name                  → xác định package
Version / tag / digest               → xác định bản phát hành
Pipeline / build metadata            → truy vết lần tạo gói
```

**Điểm dễ nhầm:** Vì URL của container image dùng `crg.apkg.io/commerce-team/payment-api`, người đọc có thể cho rằng `payment-api` luôn là repository slug. Nhưng phần sau workspace slug là **tên image/package**, không phải bằng chứng về repo liên kết. Repo thực sự được chọn **lúc tạo package**.

## 3. Namespace cấp workspace: định danh và địa chỉ

Bitbucket Packages cung cấp **workspace-level namespace**. Các registry theo định dạng package có endpoint riêng.

| Định dạng | Endpoint trong ví dụ | Cách dùng |
| --- | --- | --- |
| Container OCI/Docker | `crg.apkg.io/commerce-team/payment-api:1.4.0` | `docker push` / `docker pull` |
| npm | `https://npm.apkg.io/commerce-team/` | `npm publish` / `npm install` |
| Apache Maven | `https://maven.apkg.io/commerce-team` | `mvn deploy`, Gradle publish |
| PyPI | `https://pypi.apkg.io/commerce-team` | `twine upload`, `pip install`, `uv`, Poetry |
| NuGet | Registry endpoint theo tài liệu NuGet của Bitbucket Cloud | `dotnet nuget` / package restore |

Các endpoint trên thuộc **package registries** tương ứng, không phải URL clone Git `bitbucket.org/...`, cũng không phải các endpoints Bitbucket Cloud REST API quản lý repository. NuGet và cú pháp client nên được lấy từ trang registry-specific mới nhất thay vì suy đoán URL.

### 3.1. Workspace slug là một phần của địa chỉ

Ví dụ workspace `commerce-team` chứa image `payment-api`:

```bash
docker pull crg.apkg.io/commerce-team/payment-api:1.4.0
```

Nếu package này liên kết với Git repository `backend-payments` chứ không phải repository tên `payment-api`, image reference **vẫn có thể là** `crg.apkg.io/commerce-team/payment-api:1.4.0`. Package name và linked repository là **hai trường khác nhau**.

### 3.2. Đổi workspace ID có thể ảnh hưởng clients

Atlassian nêu rằng **đổi workspace ID làm thay đổi URLs** của repositories, snippets, packages và các tài nguyên liên quan. Điều này ảnh hưởng:

- Docker image references trong manifests và deployment scripts.
- `package.json` / `.npmrc`, Maven/Gradle repositories, pip/Poetry config.
- GitOps manifests và Helm values.
- Build caches/lockfiles có chứa registry URL.
- Hệ thống monitoring, allowlist và runbooks có nhắc workspace slug.

Trước khi đổi workspace ID, kiểm kê các package consumers và kế hoạch cập nhật đường dẫn. **Không đổi namespace production chỉ vì muốn tên đẹp hơn.**

## 4. Repository liên kết: nơi kế thừa quyền truy cập

Khi tạo một package, người quản trị chọn một **repository trong workspace** để liên kết. Bitbucket dùng quyền của repo đó để xác định thao tác quản lý package.

```text
package: @commerce-team/shared-utils
linked_repository: commerce-team/shared-utils

Alice: Admin trên shared-utils  → tạo/xóa package
Bob:   Write trên shared-utils → publish/delete phiên bản
Carol: Read trên shared-utils  → cài/đọc phiên bản
Dave:  không có quyền repo     → không đọc private package
```

Đây là cấu trúc quyền **nếu package là Private**. Nếu package được đặt **Internal**, Dave có thể đọc package **khi Dave là thành viên workspace**, nhưng không tự được xem Git source trong `shared-utils`.

### 4.1. Repository link có phải một remote Git?

Không. Một “linked repository” trong Packages là mối liên hệ **ownership/access-control**, không phải `git remote`, submodule, fork hoặc bản sao code.

- Package **không** sinh ra Git commit.
- Package **không** tự là PR hoặc Git release tag.
- Package không tự publish khi branch đổi.
- Repository không tự có quyền đọc package của repository khác chỉ vì nằm cùng workspace.

### 4.2. Project trong Bitbucket đóng vai trò gì?

Workspace có thể chứa Projects để nhóm repositories theo domain/team. Packages có thể được **xem từ workspace, project và repository**:

```text
Workspace Packages → các gói mà người xem được phép thấy
Project Packages   → các gói gắn với repositories thuộc project
Repository Packages→ các gói liên kết với repository hiện tại
```

Project view là **lăng kính lọc/điều hướng**, không nên hiểu nó là registry riêng hoặc ACL thay thế quyền repository liên kết. Một package thuộc namespace workspace và liên kết tới một repo; nhìn thấy nó từ Project không làm Project sở hữu bản phát hành theo nghĩa permission riêng.

## 5. Cách chọn repository liên kết đúng

Khi có nhiều repositories, vấn đề quan trọng nhất là **gói thuộc quyền sở hữu của ai**.

### 5.1. Quy tắc chọn

Chọn repository liên kết theo bốn tiêu chí:

1. **Nguồn phát hành:** repo nào chứa mã, Dockerfile, package manifest hoặc build logic có liên quan?
2. **Owner thực tế:** nhóm nào chịu trách nhiệm sửa lỗi bảo mật, publish version, rotate credential và xử lý khách hàng tiêu thụ?
3. **Quyền phát hành:** ai có Write/Admin; có phù hợp để họ publish/delete package không?
4. **Vòng đời:** nếu repository bị đổi tên, lưu trữ, chuyển nhóm hoặc xóa, package có bị ảnh hưởng không?

Tốt nhất thường là liên kết package với **repo chịu trách nhiệm tạo và bảo trì package**, không phải repo đầu tiên tải nó.

### 5.2. Ma trận quyết định minh họa

| Package | Repository liên kết phù hợp | Lý do |
| --- | --- | --- |
| npm `@commerce-team/shared-utils` | `shared-utils` | Source và owner của library |
| OCI image `payment-api` | `payment-api` | Release CI của dịch vụ |
| OCI image `storefront-web` | `storefront-web` | Ownership của frontend |
| Maven `commerce-common` | `shared-utils` hoặc repo JVM library chuyên biệt | Owner của artifact JVM thực |
| Python wheel `reporting-sdk` | `reporting-sdk` | Source và release pipeline của SDK |
| NuGet `Commerce.Contracts` | `contracts-dotnet` | Team quản lý .NET contract |

Nếu một monorepo tạo nhiều packages, **nhiều package có thể cùng liên kết một repository**. Nhưng mỗi package vẫn có tên, định dạng, versions/tags và policy riêng. Cần ghi rõ **subdirectory/build job** nào chịu trách nhiệm phát hành từng package.

### 5.3. Không liên kết nhầm consumer

Một lỗi quản trị:

```text
Package: shared-utils
Producer repository: shared-utils
Consumer repository: payment-api
Package lại được link: payment-api
```

Hậu quả có thể gồm:

- Write users của `payment-api` có khả năng publish/delete version dù không sở hữu library.
- Review/source owner của `shared-utils` không tự kiểm soát package theo quyền chính repo.
- Khi xóa `payment-api`, package dùng chung có thể bị gián đoạn.
- Pipeline provenance và quyền nguồn bị khó lý giải.

Nên liên kết với **producer owner**, rồi thiết kế quyền **read** cho consumers đúng nhu cầu.

## 6. Phạm vi quyền: Admin, Write, Read

Atlassian quy định quyền Packages kế thừa role repository liên kết.

| Quyền trên linked repository | Thao tác Packages | Ví dụ nhân sự |
| --- | --- | --- |
| **Admin** | Tạo package liên kết repo, xóa toàn bộ package và các quyền admin tương ứng | Repo administrator, package owner |
| **Write** | Publish/push versions; xóa các phiên bản/tags theo khả năng registry | Release engineer, service account |
| **Read** | Consume: cài đặt, pull hoặc download published package | Consumer app developer |
| **Không có quyền repo** | Không đọc được **Private** package | Team ngoài repo |
| **Thành viên workspace nhưng không có quyền repo** | Có thể **đọc Internal** package | Team dùng shared library |

**Bảng không thay thế quyền token.** Một API token có `write:package:bitbucket` không thể cho một user vốn không có quyền repo trở thành package publisher. Cần **đủ cả quyền tài khoản và scope của token**.

### 6.1. Đổi quyền repository ảnh hưởng package

Vì quyền package gắn với repository, khi nhân sự:

- được cấp Read/Write/Admin;
- chuyển nhóm và bị thu hồi Write;
- nghỉ việc và bị vô hiệu hóa tài khoản;
- bị chuyển khỏi workspace;

thì quyền với package cần được **đánh giá lại theo linked repo và visibility**.

Cần kiểm tra token của service account đã được cấp scope gì và ai vẫn giữ credential. Đừng giả định xoá khỏi nhóm developer đã lập tức vô hiệu hóa mọi token nằm trong CI nếu token thuộc tài khoản khác.

### 6.2. Internal không cho quyền ghi

Đặt package Internal **không** khiến toàn bộ workspace có quyền publish. Thành viên workspace ngoài repo được **đọc/tải/cài đặt**, còn push/publish/delete và thay access vẫn phải theo quyền phù hợp của repository liên kết.

Một người dùng `npm publish` vào Internal package nhưng chỉ có quyền đọc sẽ bị từ chối — hành vi này là thiết kế đúng, không phải lỗi registry.

## 7. Private và Internal: hai chiến lược chia sẻ

### 7.1. Private — mặc định

**Private là mặc định.** Người muốn consume cần quyền trên **linked repository** và xác thực client phù hợp.

Phù hợp cho:

- Internal tool chỉ một service team sử dụng.
- Package có cấu trúc hoặc metadata không nên được chia sẻ rộng.
- Security-sensitive components hoặc builds trước release.
- Gói chỉ dành cho nhóm duy trì source.

### 7.2. Internal — mở quyền đọc trong workspace

Khi repository admin chọn **Internal**:

- Thành viên Bitbucket Cloud workspace có thể **view, pull, download và install** package.
- Người đó **không tự có quyền xem linked repository**.
- Quyền publish/delete/đổi access không mở rộng theo Internal.
- Package Internal có thể hiển thị không kèm biểu tượng khóa Private.
- Với người không có quyền source repo, các đường dẫn/breadcrumb/link repo gốc có thể được **ẩn** để không lộ thêm thông tin repo.

**Internal không đồng nghĩa Public.** Người bên ngoài workspace không mặc nhiên đọc được package, và client vẫn cần authentication thích hợp.

### 7.3. Cách chọn Private hay Internal

| Câu hỏi | Chọn Private | Chọn Internal |
| --- | --- | --- |
| Chỉ owner repo sử dụng? | Có | Không cần |
| Nhiều teams trong workspace cần cài library dùng chung? | Cần cấp Read từng repo | Thường thuận tiện hơn |
| Muốn consumer dùng binary nhưng không xem source? | Không phù hợp nếu phải cấp Read source | Phù hợp với Internal |
| Gói chứa dữ liệu không nên phổ biến trong workspace? | Có | Không |
| Muốn mọi người được publish? | Không | Cũng không |
| Cần chia sẻ ra ngoài workspace? | Không tự hỗ trợ public qua 2 lựa chọn này | Internal không đáp ứng |

### 7.4. Ví dụ cross-team chia sẻ npm

```text
Workspace: commerce-team

Producer repository: shared-utils
  Package: @commerce-team/shared-utils
  Visibility: Internal

Consumer repository: payment-api
  Developer Minh: workspace member; no source Read on shared-utils
  Outcome: Minh can consume package with a supported authenticated client.
  Minh cannot automatically browse private Git source of shared-utils.
```

Một điểm cần lưu ý ở đây là **Pipeline authentication khác user authentication**. Nếu pipeline của `payment-api` muốn cài package từ `shared-utils`, token Packages native của pipeline sẽ có giới hạn repository; xem phần 11.

## 8. Những định dạng package được Bitbucket Cloud hỗ trợ

Atlassian hiện mô tả container registry và các language registries: **npm, Apache Maven, PyPI, NuGet**. Các gói này đều theo mô hình workspace namespace và liên kết repository khi tạo.

| Loại | Artifact | Công cụ điển hình | Điều cần chú ý |
| --- | --- | --- | --- |
| **Container/OCI** | Container image layers, manifests | Docker/OCI clients | Tag khác digest; registry hostname `crg.apkg.io` |
| **npm** | JS/TS package tarball | npm, Yarn | Scoped name `@scope/package`; SemVer |
| **Apache Maven** | JAR/POM hoặc artifacts tương ứng | Maven, Gradle | `groupId:artifactId:version` và metadata |
| **PyPI** | Python wheel/source distribution | twine, pip, uv, Poetry | Python project name/version, build wheels |
| **NuGet** | `.nupkg` | dotnet/NuGet | Package ID, version và feed configuration |

Việc Bitbucket hỗ trợ format không có nghĩa mọi phiên bản package-manager đều được chính thức hỗ trợ. Ví dụ, tài liệu npm nêu npm đi kèm Node.js v20+ và Yarn v2+; tài liệu PyPI liệt kê twine, pip, uv, Poetry. Khi triển khai, đối chiếu compatibility theo registry và tool version.

### 8.1. Cùng workspace nhưng không dùng chung cú pháp

Không dùng lệnh `npm publish` để tạo Maven JAR; không lấy `docker pull` để tải Python wheel. Mỗi registry có:

- Package naming conventions.
- Upload/download protocol.
- Versioning/tag semantics.
- Authentication configuration.
- Khả năng xóa/version retention riêng.

Quyền liên kết repository là quy tắc chung, nhưng **đường dẫn và CLI phải theo định dạng**.

## 9. Tạo package và chọn repository liên kết qua UI

Tạo đối tượng package trong Bitbucket **trước khi publish version** là bước bắt buộc theo tài liệu các registry.

### 9.1. Quy trình sandbox

1. Xác nhận workspace có Standard/Premium và tính năng Packages được truy cập.
2. Xác định repository producer, ví dụ `commerce-team/shared-utils`, và owner.
3. Kiểm tra tài khoản có quyền **Admin** với repo cần liên kết.
4. Trong Bitbucket Cloud, chọn **Create** ở thanh điều hướng.
5. Chọn **Package**.
6. Chọn **Package type**, ví dụ npm hoặc Container.
7. Nhập tên package hợp lệ, ví dụ `@commerce-team/shared-utils` với npm.
8. Tại **Repository**, chọn `shared-utils` là repo chịu trách nhiệm package.
9. Chọn **Private** hoặc **Internal** theo ma trận audience đã được duyệt.
10. Kiểm tra lại name, type, workspace, linked repo và visibility.
11. Chọn **Create** để tạo package.
12. Mở trang package để xác minh link/visibility trước khi thực hiện publish.

Nếu tài khoản là repository admin nhưng không phải workspace admin, danh sách repository được phép tạo package có thể chỉ gồm các repo mà tài khoản đó quản trị, theo hành vi UI được Atlassian mô tả.

### 9.2. Tại sao “tạo trước, publish sau”?

```text
Create package metadata
  ├── choose type
  ├── choose name
  ├── link source repository
  └── set Private/Internal
                  │
                  ▼
Configure registry credentials
                  │
                  ▼
Build and publish version/tag
                  │
                  ▼
Verify package details/version
                  │
                  ▼
Consumer installs/pulls with authorized credentials
```

Nếu client push ngay image/tag chưa có package metadata phù hợp, nó có thể không tìm thấy đúng đối tượng/không có quyền. Đừng chẩn đoán mọi HTTP 404 là lỗi DNS: kiểm tra **package đã được tạo và liên kết đúng repo chưa**.

### 9.3. Không tự động đổi linked repo bằng suy luận

Không giả định repository link có thể được chuyển tùy ý sau khi tạo. Nếu ownership thay đổi, hãy kiểm tra chức năng UI/chính sách hiện hành hoặc tổ chức kế hoạch tạo package mới, chuyển versions/consumers và quyền tương ứng. Không tự ý xóa package cũ để “sửa link” nếu nó đang có người sử dụng.

## 10. Xem danh sách Packages từ workspace, project hoặc repository

Bitbucket Cloud có thể hiển thị Packages ở nhiều nơi:

| Vị trí | Danh sách phản ánh | Công việc hữu ích |
| --- | --- | --- |
| **Workspace → Packages** | Package namespace ở workspace với quyền người xem | Kiểm kê shared packages, versioning |
| **Project → Packages** | Packages của repos thuộc project mà người xem được phép thấy | Review sản phẩm/domain |
| **Repository → Packages** | Các package liên kết repository | Kiểm tra ownership, release history |
| **Package details** | Version/tag và thông tin package | Kiểm tra quyền, metadata, provenance |

### 10.1. Điều hướng chính

1. Mở workspace, chọn **Packages** từ sidebar để xem các package có thể truy cập.
2. Có thể mở một project rồi chọn Packages để lọc theo nhóm repo.
3. Vào repository producer và chọn Packages để xem những package được liên kết.
4. Chọn package name rồi xem danh sách **versions** hoặc **tags**.
5. Với một version, kiểm tra thông tin publish/provenance nếu có.
6. Với package Internal, xác nhận visibility không làm lộ quyền Git ngoài dự kiến.

UI có thể thay đổi cách đặt vị trí menus; căn cứ vào hiện trạng tài khoản thay vì suy đoán một screenshot cũ.

### 10.2. Vì sao người khác thấy danh sách khác bạn?

Các nguyên nhân thường gặp:

- Người xem không có quyền Read trên linked repo của Private package.
- Người xem chưa là workspace member để đọc Internal package.
- Package thuộc project hoặc repository khác.
- Tài khoản đang mở workspace khác.
- Package chưa tạo, chưa publish version hoặc UI chưa cập nhật.
- Package bị xóa hoặc linked repo không còn truy cập được.

Đừng vội đổi Private → Internal chỉ để “cho UI hiện ra” nếu việc đó phá policy; trước tiên xác định đối tượng đọc cần được cấp quyền nào.

## 11. Authentication: tài khoản, scope token và native Pipelines

### 11.1. Atlassian API token có scopes

Theo trang Set up and use packages, để xác thực CLI có thể tạo **Atlassian API token with scopes** tại trang quản lý API tokens:

- `read:package:bitbucket`: đọc/tải/cài package.
- `write:package:bitbucket`: cần khi publish/push package (cùng quyền trên linked repo).

API token phải gắn với tài khoản có quyền **thực** trên package theo private/internal visibility và repository role.

```text
Can consume package =
  account has visibility/repository access
  AND token has required read package scope
  AND client uses correct registry credentials
```

Tương tự, để publish cần đủ quyền Write/Admin tương ứng và scope write.

### 11.2. Native Pipelines variables

Khi chạy Bitbucket Pipelines, mỗi step có thể dùng:

```text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
```

Các biến này hỗ trợ xác thực native với Bitbucket Packages. **Giới hạn trọng yếu:** chúng được scope theo **cùng repository đang chạy pipeline**, chỉ cấp quyền cho packages **liên kết với repository đó**.

**Không hiểu nhầm** rằng native token có thể đọc mọi Internal package của workspace. “Internal cho workspace members đọc” là chính sách theo danh tính người dùng; token native của một pipeline tại repo khác vẫn có **repository scope riêng**.

### 11.3. Ma trận cross-repository

| Tình huống | Native Pipelines token có phù hợp? | Cách thiết kế |
| --- | --- | --- |
| Pipeline `shared-utils` publish package liên kết `shared-utils` | **Có** | Native variables + publish permissions |
| Pipeline `payment-api` publish image liên kết `payment-api` | **Có** | Native variables |
| Pipeline `payment-api` đọc private package liên kết `shared-utils` | **Không mặc định** | API token của account có quyền Read source repo + read package scope |
| Pipeline `payment-api` đọc internal package liên kết `shared-utils` | **Không mặc định** | API token của workspace member có quyền đọc Internal + read scope |
| Developer cài internal package trên laptop | Native token pipeline không liên quan | Atlassian API token cá nhân đúng scope |
| Consumer ở workspace khác | Không tự mở quyền qua cùng tên registry | Xác định danh tính/quyền được hỗ trợ; không giả định cross-workspace access |

### 11.4. Hướng dẫn cho service account tiêu thụ cross-repo

Đối với `payment-api` cài thư viện Internal từ `shared-utils`:

1. Xác định service account **là workspace member** và được phép tiêu thụ gói.
2. Tạo Atlassian API token **read-only scope** `read:package:bitbucket`.
3. Lưu email/token trong repository secured variables hoặc secret manager theo policy.
4. Cấu hình npm/pip/Maven client theo endpoint của workspace chứa package.
5. Xác minh chỉ `install` hoặc `pull`, không `publish`/`delete`.
6. Rotate và revoke token theo vòng đời và nhân sự.
7. Không đưa token vào Git, YAML, artifacts, cache hoặc logs.

Một scoped token **không nên** là token của workspace/repo admin có mọi quyền chỉ vì dễ triển khai. Chọn nguyên tắc least privilege.

## 12. Ví dụ container image: workspace URL khác linked repository

Giả định:

```text
Workspace slug: commerce-team
Package type: Container
Package name: payment-api
Linked repo: commerce-team/payment-api
Visibility: Private
Image version: 1.4.0
Registry: crg.apkg.io
```

### 12.1. Tạo metadata trước

Repository admin tạo Container package `payment-api` tại UI và liên kết với `payment-api`. Việc chỉ tồn tại Dockerfile trong repo **không tự tạo** package trên registry.

### 12.2. Push image với Docker

Đây là quy trình mẫu **sau khi đã tạo package và được cấp quyền**:

```bash
# Thực hiện trên môi trường được ủy quyền;
# biến phải có giá trị thực, không dùng trong chat/log.
printf '%s' "$BITBUCKET_PACKAGES_TOKEN" |
  docker login crg.apkg.io \
    --username "$BITBUCKET_PACKAGES_USERNAME" \
    --password-stdin

docker build -t crg.apkg.io/commerce-team/payment-api:1.4.0 .
docker push crg.apkg.io/commerce-team/payment-api:1.4.0

docker logout crg.apkg.io
```

**Yêu cầu:** Docker CLI và daemon có sẵn, image đã build đúng, account/identity có quyền Write với linked repo, token có quyền tương ứng. Đoạn lệnh minh họa cú pháp registry; **không chạy production push nếu không được ủy quyền**.

### 12.3. Pull từ một consumer

```bash
docker pull crg.apkg.io/commerce-team/payment-api:1.4.0
```

`docker pull` cũng cần authentication và quyền đọc khi package là Private/Internal; không giả định tag public trên Internet.

### 12.4. Phân biệt tag và digest

```text
crg.apkg.io/commerce-team/payment-api:1.4.0
                           └──────────┘ version tag

crg.apkg.io/commerce-team/payment-api@sha256:<manifest-digest>
                           └─────────────────────────────┘ exact content
```

Tag có thể thay đổi nếu chưa được bảo vệ; digest định danh nội dung image. Trong release/rollback, nên ghi digest đã kiểm thử và deploy **đúng digest**.

Không dùng `latest` làm bằng chứng image tương ứng commit mới nhất. `latest` chỉ là một tag bình thường có thể được ghi lại.

## 13. Immutable container tags: bảo vệ bản phát hành

Theo trang **Set up and use immutable tags in the container registry**, tag container image trong Bitbucket Packages **mặc định có thể thay đổi**. Workspace admins có thể chọn:

- Không bảo vệ tag nào.
- Bảo vệ tất cả tags.
- Chỉ bảo vệ tags khớp các quy tắc tùy chỉnh.

Khi một tag được bảo vệ:

1. Push đầu tiên của tag có thể thành công.
2. Sau đó không thể ghi đè tag sang image khác.
3. Việc xóa tag được kiểm soát nghiêm ngặt, chỉ workspace admins theo cơ chế Atlassian.

### 13.1. Khi nào nên bật?

- `v1.4.0`, `v2.0.0` đã phát hành.
- Tags dùng để xác định production release.
- Những nhánh release có yêu cầu audit/reproducibility.
- Các image base dùng chung được quản trị tập trung.

**Quy tắc có phạm vi workspace** và ảnh hưởng nhiều container packages, dù mỗi image liên kết repo riêng. Workspace admins cần thẩm định ảnh hưởng trước khi chỉnh quy tắc.

### 13.2. Immutable tags không áp dụng mọi định dạng

Tính năng immutable container tags nói trên **chỉ áp dụng cho container registry**; không tự bảo vệ npm/Maven/PyPI/NuGet bằng cùng cấu hình. Các định dạng ngôn ngữ cần chính sách versioning, quyền publish, deletion và lockfile riêng.

### 13.3. Bảo vệ tag nhưng không lược bỏ scan

Dù tag bất biến, vẫn cần:

- Vulnerability/dependency/license scanning.
- PR approvals và CI status phù hợp.
- Image signing/attestation nếu tổ chức áp dụng.
- Artifact digest và nguồn build.
- Kiểm soát người có quyền Publish hoặc xóa package.

Tag immutable chỉ bảo vệ một lớp **không bị ghi đè sau phát hành**, không tự chứng minh image không có lỗ hổng.

## 14. Ví dụ npm: package của library repository

Giả định:

```text
Workspace: commerce-team
Package type: npm
Package name: @commerce-team/shared-utils
Linked repo: shared-utils
Visibility: Internal
Version: 1.3.0
Registry URL: https://npm.apkg.io/commerce-team/
```

### 14.1. Manifest `package.json`

Trong repository producer, package manifest có thể là:

```json
{
  "name": "@commerce-team/shared-utils",
  "version": "1.3.0",
  "main": "dist/index.js",
  "files": ["dist"],
  "publishConfig": {
    "registry": "https://npm.apkg.io/commerce-team/"
  }
}
```

Package name, scope và registry URL phải khớp cấu hình package đã tạo. `dist/` phải thực sự chứa các file cần publish; hãy kiểm tra gói bằng `npm pack --dry-run` trước.

### 14.2. Cấu hình npm registry trong client

Theo tài liệu Atlassian, `.npmrc` có thể chứa cấu hình dạng:

```ini
@commerce-team:registry=https://npm.apkg.io/commerce-team/
//npm.apkg.io/commerce-team/:username=<atlassian-email>
//npm.apkg.io/commerce-team/:_password=<base64-encoded-api-token>
```

Đây là **cú pháp minh họa**, không phải file credential được phép commit. Base64 **không phải mã hóa bảo mật**; bất kỳ ai đọc được chuỗi có thể giải mã token. Hãy tạo cấu hình chứa credentials trong file tạm, biến bí mật hoặc cơ chế package-manager đã được tổ chức duyệt. Không đưa token thực vào `package.json`, `.npmrc` tracked hoặc PR logs.

### 14.3. Consumer install

Trong repository `payment-api`, consumer có thể phụ thuộc:

```json
{
  "dependencies": {
    "@commerce-team/shared-utils": "1.3.0"
  }
}
```

Sau khi client có credentials và scope phù hợp:

```bash
npm install @commerce-team/shared-utils@1.3.0
```

Dùng lockfile để cố định phiên bản. Việc `payment-api` cùng workspace với `shared-utils` **không tự làm** native Pipelines token của `payment-api` đọc được package liên kết `shared-utils`; cần xem phần 11.

## 15. Ví dụ Bitbucket Pipelines publish npm từ chính repo owner

Ví dụ chỉ dành cho **repo producer `shared-utils`** và package đã tạo/link đúng repo. Để tránh tự xuất bản trên mọi push, dùng **custom pipeline** khởi chạy có kiểm soát.

```yaml
image: node:24

pipelines:
  custom:
    publish-shared-utils:
      - step:
          name: Publish owner-repository npm package
          script:
            - npm ci
            - npm test
            - npm run build
            - npm pack --dry-run
            - |
                set -eu
                registry="https://npm.apkg.io/commerce-team/"
                test -n "${BITBUCKET_PACKAGES_USERNAME:-}"
                test -n "${BITBUCKET_PACKAGES_TOKEN:-}"
                cfg="$(mktemp)"
                chmod 600 "$cfg"
                trap 'rm -f "$cfg"' EXIT
                encoded="$(printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | base64 | tr -d '\n')"
                printf '%s\n' \
                  "@commerce-team:registry=$registry" \
                  "//npm.apkg.io/commerce-team/:username=$BITBUCKET_PACKAGES_USERNAME" \
                  "//npm.apkg.io/commerce-team/:_password=$encoded" \
                  > "$cfg"
                npm publish --userconfig "$cfg" --registry "$registry"
```

### 15.1. Vì sao dùng các biến native ở đây?

Pipeline chạy ngay trong `shared-utils`; package cũng **liên kết `shared-utils`**, nên các biến `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` phù hợp với phạm vi được Atlassian công bố.

### 15.2. Những kiểm tra còn cần trong dự án thật

- Quyền publish thực sự của service identity, không chỉ việc biến tồn tại.
- Package version **chưa publish** trước đó theo quy tắc registry.
- Chỉ nhánh/tag đã duyệt được release.
- CI/test/security checks bắt buộc đã pass.
- `npm pack --dry-run` không đưa secret/test fixture vào package.
- Không để command debug in token/base64.
- Artifact provenance và release note được ghi.
- Không cho một PR chưa tin cậy tự chạy custom publish pipeline có đủ quyền.

Nếu tổ chức có yêu cầu signing/attestations, bổ sung các bước được kiểm soát; không xem ví dụ này là release policy hoàn chỉnh.

### 15.3. Không lạm dụng `BITBUCKET_PACKAGES_TOKEN`

Token native là lựa chọn tốt cho publish từ **repo sở hữu package**. Nếu cùng pipeline cố publish vào package liên kết một repo **khác**, giới hạn repo scope có thể khiến thao tác bị từ chối. Đừng sửa bằng cách nới visibility toàn bộ workspace hoặc dùng token admin quyền rộng mà chưa đánh giá; nên tổ chức release pipeline tại owner repo hoặc dùng một service identity được cấp quyền đúng.

## 16. Maven, Gradle, PyPI và NuGet trong cùng mô hình

### 16.1. Maven

Một Maven package có thể được liên kết với repository `commerce-common`. Địa chỉ registry theo workspace:

```xml
<distributionManagement>
  <repository>
    <id>bitbucket-packages</id>
    <name>Bitbucket Packages</name>
    <url>https://maven.apkg.io/commerce-team</url>
  </repository>
</distributionManagement>
```

Sau khi credentials được cấu hình an toàn qua Maven `settings.xml` hoặc Pipelines variables theo tài liệu:

```bash
mvn -B deploy
```

Đừng commit password vào `pom.xml` hoặc `settings.xml` trong repo. Package versions phụ thuộc `groupId`, `artifactId`, `version`; tên Maven artifact không có cùng cú pháp với npm scope.

### 16.2. Gradle

Gradle publishing plugin có thể dùng Maven registry:

```kotlin
publishing {
    repositories {
        maven {
            name = "BitbucketPackages"
            url = uri("https://maven.apkg.io/commerce-team")
            credentials {
                username = providers.gradleProperty("atlassianEmail").orNull
                password = providers.gradleProperty("atlassianApiToken").orNull
            }
        }
    }
}
```

Các properties cần được đưa vào Gradle user home hoặc environment/secret mechanism phù hợp, **không commit giá trị token**. Nhiệm vụ `gradle publish` chỉ hoạt động khi project có publishing configuration và quyền registry đúng.

### 16.3. PyPI

Với Python wheel/source distribution:

```text
Registry: https://pypi.apkg.io/commerce-team
Tools: twine, pip, uv, Poetry
```

Tạo PyPI package trong UI, chọn linked repo và visibility trước. Sau khi build wheels, sử dụng twine/Poetry theo tài liệu Bitbucket để upload. Người tiêu thụ phải cung cấp authentication phù hợp cho pip/uv. Chú ý không nhầm `--index-url` dùng cài đặt với repository endpoint dùng upload; mỗi tool có cách cấu hình riêng.

### 16.4. NuGet

NuGet package cũng được xem trong Packages ở workspace/project/repository theo quyền. Cần:

- Tạo NuGet package trong Bitbucket và chọn repository link.
- Xác định đúng feed URL theo trang **Working with the NuGet registry**.
- Dùng scoped Atlassian API token hoặc native Pipelines flow theo khả năng hỗ trợ.
- Cấu hình dotnet/NuGet feed và permissions an toàn.
- Cố định package ID/version và kiểm chứng restore/publish.

Không suy luận endpoint NuGet bằng cách đổi `npm.apkg.io` thành một hostname chưa được xác minh; dùng nguồn chính thức và version tool hiện hành.

## 17. Quản trị nhiều package: naming, ownership và tài liệu hóa

Một workspace lớn cần quy ước đặt tên thống nhất để package không bị “mồ côi”.

### 17.1. Ma trận inventory đề xuất

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Workspace | `commerce-team` | Namespace/đơn vị billing |
| Type | `npm` | Registry format |
| Package name | `@commerce-team/shared-utils` | Tên client cài đặt |
| Linked repo | `shared-utils` | Owner và ACL |
| Project | `platform` | Nhóm tổ chức/điều hướng |
| Visibility | `Internal` | Đối tượng đọc |
| Maintainer | Platform Libraries team | Trách nhiệm release |
| Publisher identity | CI service user | Ai đưa version lên |
| Latest approved version | `1.3.0` | Version được phép tiêu thụ |
| Retention policy | Stable/LTS versions retained | Chi phí và rollback |
| Consumers | `payment-api`, `storefront-web` | Đánh giá thay đổi ảnh hưởng |
| Release evidence | Pipeline run + source SHA | Audit |
| Support/rollback | Runbook link | Xử lý sự cố |

Bảng này là **quy ước quản trị**, không khẳng định Bitbucket UI có sẵn mọi trường ở trên. Có thể quản lý trong tài liệu nội bộ hoặc inventory riêng nếu cần.

### 17.2. Naming recommendations

- Container: tên dựa trên dịch vụ/component, tránh `temp` hoặc tên quá chung.
- npm: dùng scoped name như `@commerce-team/shared-utils`.
- Maven: `groupId` phản ánh tổ chức/domain, `artifactId` có nghĩa.
- PyPI/NuGet: theo quy tắc tên của package manager.
- Tránh đổi tên package sau khi nhiều consumers đã phụ thuộc.
- Không dùng `latest` làm duy nhất nguồn quyết định release.
- Không để repo consumer tự giành quyền publish package của repo producer.

### 17.3. Một monorepo nhiều packages

Nếu repo `platform-libraries` có nhiều packages, có thể liên kết:

```text
platform-libraries (Git monorepo)
├── packages/telemetry      → npm @commerce-team/telemetry
├── packages/http-client    → npm @commerce-team/http-client
└── java/common-logging     → Maven commerce-common-logging
```

Tất cả có thể liên kết một repository, nhưng cần per-package ownership, versioning, CI publish conditions và compatibility rules. Repository Write có thể là quyền rộng hơn mong muốn đối với tất cả packages liên kết — cần cân nhắc trước khi gộp mọi thành phần vào cùng repo.

## 18. Producer–consumer workflow: một thư viện dùng cho nhiều repository

### 18.1. Ví dụ thực tế

```text
Workspace: commerce-team

Producer: shared-utils repository
  │
  ├── PR review
  ├── CI lint/test/build
  └── Publish npm @commerce-team/shared-utils@1.3.0
          │
          ▼
Package in workspace namespace
  Visibility: Internal
  Linked repo: shared-utils
          │
          ├── Consumer A: payment-api
          └── Consumer B: storefront-web
```

### 18.2. Trách nhiệm producer

- Xây API có backward compatibility phù hợp.
- Tăng version theo quy ước SemVer nếu dùng.
- Giữ changelog/migration instructions.
- Phát hành từ pipeline đáng tin và lưu commit/source SHA.
- Kiểm tra package contents, dependencies và security.
- Quản trị deprecation, support window và lifecycle.

### 18.3. Trách nhiệm consumer

- Dùng version/lockfile rõ ràng.
- Kiểm tra breaking changes trước upgrade.
- Cấu hình authenticated registry.
- Không đặt token dưới dạng plain text trong Git.
- Chạy CI sau khi nâng dependency.
- Đề xuất upgrade và rollback theo kiểm soát.

### 18.4. Internal và quyền đọc cross-repo

`Internal` phù hợp khi nhiều developers trong cùng workspace cần cài package mà không cần Read source repo. Nhưng CI ở consumer repo thường vẫn phải dùng **service identity/token** có quyền đọc Internal, bởi native Pipelines token bị giới hạn theo repository chứa run.

**Tách rõ hai câu hỏi:**

1. *Human account có quyền consume package không?* — dựa trên Private/Internal và linked repo.
2. *Credential do pipeline đang dùng có scope tới package không?* — native repo scope hoặc API token có quyền thích hợp.

## 19. Versioning và release governance

### 19.1. npm/Maven/PyPI/NuGet dùng version theo hệ sinh thái

Với một package library:

```text
1.2.0 → 1.3.0 → 2.0.0
```

SemVer thông thường biểu thị:

- Major: breaking API changes.
- Minor: thêm tính năng tương thích ngược.
- Patch: sửa lỗi tương thích ngược.

Đó là quy ước release cần quản trị, không phải bằng chứng tự động về compatibility. Có package manager cho phép đặc điểm versioning khác; hãy theo hợp đồng của từng hệ sinh thái.

### 19.2. Container tag có thể mutable

Đối với OCI image:

```text
payment-api:1.4.0
payment-api:release-2026-12
payment-api:latest
```

Tag chỉ là nhãn tham chiếu và có thể bị cập nhật nếu chưa bảo vệ. Khi triển khai, nên lưu **digest**. Nếu cần bảo đảm một release tag không thay đổi, cấu hình immutable tag protection ở workspace (chỉ container registry).

### 19.3. Định nghĩa “published” khác “deployed”

| Trạng thái | Ý nghĩa |
| --- | --- |
| Git commit tồn tại | Code được version-control |
| Pipeline CI passed | Các checks đã chạy thành công |
| Package version published | Gói đã được đưa vào registry |
| Staging deployment passed | Một bước deploy/verify staging đã hoàn tất |
| Production deployed | Runtime production đã được thay đổi theo release flow |
| Release approved | Người/policy có thẩm quyền chấp nhận |

Không kết luận **publish package là production deployment**. Container image có thể được publish để chờ release; npm package Internal có thể được chia sẻ mà chưa có dịch vụ nào deploy.

### 19.4. Nguồn bằng chứng release

Nên ghi tối thiểu:

```text
Workspace: commerce-team
Package: payment-api
Linked repo: payment-api
Version/tag: 1.4.0
Digest: sha256:...
Source commit: abc123
Pipeline run: #271
Build checks: passed
Publisher: approved CI identity
Release approval: recorded
```

Với native Bitbucket Pipelines authentication, Bitbucket có thể hiển thị **pipeline đã publish package version**, hỗ trợ truy vết source của release. Đây là tiện ích audit, không tự thay thế signature/attestation hoặc verification của artifact.

## 20. Package deletion và ảnh hưởng tới quyền truy cập

### 20.1. Xóa version khác xóa package

Theo tài liệu npm:

- **Write** trên linked repo có thể xóa từng **package version**.
- **Admin** trên linked repo có thể xóa toàn bộ **package** cùng versions.
- Xóa version có thể khiến consumer không còn tải phiên bản đó.
- Xóa package có thể phá nhiều build/rollback đang phụ thuộc.

Với container images, quyền tương ứng có thể quản lý image tags hoặc image package. Hãy đối chiếu hành vi từng registry trước khi xóa.

### 20.2. Xóa repository liên kết

Tài liệu Atlassian hiện mô tả:

- Khi **xóa repository**, các packages liên kết với repository đó **không còn truy cập được**.
- Package data có thể được giữ trên hệ thống Atlassian **tối đa 30 ngày**.
- **Storage vẫn có thể bị tính phí** trong giai đoạn này.
- Tên image liên quan có thể **không được tái sử dụng** trong 30 ngày.
- Muốn tránh chi phí tồn lưu sau xóa repo, cần xóa các packages liên kết **trước khi xóa repository**, theo quy trình và quyền hợp lệ.

Đây là lý do không chọn một repository tạm thời làm linked repo cho shared library quan trọng.

### 20.3. Xóa workspace

Atlassian mô tả khi **xóa workspace**:

- Tất cả packages trong workspace trở nên không truy cập được.
- Có thể được giữ tối đa 30 ngày trong hệ thống.
- **Không tính storage charges** trong giai đoạn này theo chính sách hiện hành.

**Đừng hiểu “giữ tối đa 30 ngày” là lời hứa có thể dễ dàng restore bằng một nút hoặc vẫn được download.** Hãy backup/migrate theo kế hoạch trước khi xóa workspace/repo.

### 20.4. Checklist trước khi xóa repository

1. Liệt kê packages liên kết repo từ Repository → Packages.
2. Liệt kê người dùng/consumers và các release đang phụ thuộc.
3. Xác định versions/digests phải giữ lại để rollback.
4. Quyết định migrate/publish lại package sang owner khác nếu cần.
5. Cập nhật package clients, Pipelines variables và registry references.
6. Xóa package/version không cần thiết theo quyền và policy.
7. Kiểm tra storage/network billing và tên image có thể bị giữ.
8. Chỉ sau đó mới xóa repository theo quy trình review.

## 21. Storage, network transfer và chi phí

Bitbucket Packages được nêu trong tài liệu billing ở hai loại usage meters:

| Meter | Đo điều gì? | Ví dụ |
| --- | --- | --- |
| **Packages Storage** | Dung lượng đã lưu của images/packages và các versions | Nhiều container layers/versions |
| **Packages Network** | Lưu lượng data transfer/egress khi packages được tải từ registry | CI install, Docker pull trên nhiều runners |

**Standard/Premium** có ngưỡng theo gói; có thể phát sinh overage charges khi vượt hạn mức. Giá và quota thay đổi theo thời gian, nên kiểm tra **Plans and pricing** hoặc billing của workspace trước khi quyết định retention.

### 21.1. Vì sao package versioning ảnh hưởng hóa đơn?

Nếu mỗi commit tạo một image tag mới nhưng không có retention policy, nhiều versions/images có thể tích lũy. Nếu mọi CI run tải một image lớn trên runner thiếu cache, network egress cũng tăng.

Ví dụ tính toán minh họa:

```text
20 retained versions × 250 MB ≈ 5 GB logical package data
100 pulls/month × 250 MB ≈ 25 GB data transfer
```

Số liệu **không phải billing thực**; registry có thể deduplicate layers và cách tính dung lượng phụ thuộc provider. Dùng metrics chính thức thay cho phép tính giản lược này.

### 21.2. Cách kiểm tra usage

Theo tài liệu billing, administrators có thể xem Packages Storage và Packages Network trong Atlassian Administration (Usage → Meters) hoặc workspace plans/billing views tùy quyền. Cần:

- Theo dõi storage tăng theo repo/package.
- Phân loại stable/LTS versions cần giữ.
- Kiểm tra image layers và tags không còn được deploy.
- Xem tần suất consumers pull packages.
- Không xóa artifact đang phục vụ production hoặc rollback.
- Rà thay đổi quota/gói và lịch billing.

### 21.3. Không nhầm Packages với Pipelines artifacts

Pipelines artifacts có vòng đời và giới hạn phục vụ chia sẻ output giữa steps; Packages registry được thiết kế để lưu, quản lý và phân phối **các phiên bản package**. Đưa bản release dài hạn vào Packages sẽ phù hợp hơn việc trông chờ artifacts tạm của Pipelines, nhưng vẫn cần retention, quyền, chi phí và khả năng khôi phục.

## 22. Bảo mật, supply-chain và tuân thủ

### 22.1. Tối thiểu hóa quyền

- Repo admins kiểm soát tạo/xóa package.
- Publishers chỉ có Write khi thật sự cần.
- Consumers chỉ có Read hoặc Internal read phù hợp.
- CI tokens dùng scopes read/write tối thiểu, có expiry/rotation.
- Không dùng token cá nhân admin của người sắp nghỉ việc làm credential production.
- Không dùng việc chuyển Private → Internal thay cho rà soát yêu cầu người đọc.

### 22.2. Kiểm soát nguồn build

Một package đáng tin cần:

- Source commit rõ ràng.
- PR review/merge checks phù hợp.
- CI tests, security/license scanning.
- Phiên bản và package contents được kiểm tra.
- Pipeline provenance, build logs và identity publisher.
- Digest/signature/attestation khi policy yêu cầu.
- Không bị secret hoặc file nhạy cảm nhúng vào artifact.

**Package đã publish thành công không đồng nghĩa “an toàn”.** Registry chỉ lưu nội dung và kiểm soát quyền; quy trình phát hành phải đảm bảo chất lượng.

### 22.3. Nguy cơ package confusion và dependency substitution

Một client cấu hình lẫn registry public/private có thể tải dependency sai nguồn nếu tên package, scope hoặc precedence bị thiết kế kém. Đề xuất:

- Dùng scoped npm names.
- Cấu hình registry URL chính xác theo workspace.
- Cố định lockfile và integrity checks.
- Đừng `npm install` một package tên giống nhau từ public registry khi dự định dùng Internal.
- Không tin packages ngoài tổ chức chỉ vì version bằng nhau.
- Kiểm tra nguồn download trong CI logs mà không lộ token.

### 22.4. Internal không phải license miễn điều kiện

Package Internal được đọc trong workspace, nhưng việc tiêu thụ vẫn phải tuân thủ license, data classification, export controls (nếu áp dụng), policy security và thời hạn hỗ trợ. Không dùng Internal để chia sẻ file chứa credentials hoặc dữ liệu khách hàng; **binary/package vẫn có thể bị tải và phân tích**.

## 23. Troubleshooting: chẩn đoán theo namespace, repo link và quyền

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Không thấy **Packages** | Plan/feature không phù hợp hoặc quyền | Standard/Premium, workspace settings | Kiểm tra entitlement |
| Package chưa xuất hiện ở repo view | Liên kết sai repo hoặc chưa tạo | Package details, selected repo | Tạo/link đúng theo quyền |
| `docker push` báo 404/denied | Package metadata chưa tạo; image name/workspace sai | UI package, registry URL | Tạo package trước, dùng reference đúng |
| npm publish 403 | User thiếu Write hoặc token không đủ scope | Repo ACL, `write:package:bitbucket` | Cấp đúng quyền/scope |
| npm install 401 | Token thiếu, hết hạn hoặc config sai | `.npmrc`, expiry, registry URL | Sửa credential an toàn |
| Developer Internal cài được nhưng CI repo khác không | Native token của consumer repo chỉ có same-repo scope | Linked repo, auth path | Dùng authorized read API token |
| Package không hiện với teammate | Private visibility và thiếu linked repo Read | Role, visibility | Cấp Read hoặc đánh giá Internal |
| Teammate đọc package nhưng không thấy source repo | Internal package được phép đọc mà không xem source | Workspace membership, link | Đây có thể là đúng thiết kế |
| Developer Internal không push được | Internal chỉ mở rộng Read, không Write | Linked repo role | Không nâng quyền bừa bãi |
| `npm publish` trùng version | Version đã tồn tại hoặc rule registry | Package version list | Tăng version theo release policy |
| Docker tag trỏ image ngoài dự kiến | Tag mutable/overwrite | Digest và tag history | Ghi digest, bật immutable rules |
| Immutable tag push bị chặn | Tag đã có và được bảo vệ | Workspace Container settings | Dùng tag mới, không tự tắt rule |
| Maven/Gradle 401 | Credentials/registry ID hoặc URL mismatch | `settings.xml`, distributionManagement | Sửa config, không commit token |
| PyPI upload vào sai endpoint | Nhầm index URL với repository upload URL | twine/pip settings | Dùng đúng cấu hình theo công cụ |
| NuGet feed không resolve | URL/tool compatibility hoặc token | Official NuGet registry doc | Cấu hình feed hợp lệ |
| npm package name conflict | Namespace/name đã được sử dụng | Workspace package list | Đặt tên package khác có chủ đích |
| Package đột ngột không tải được | Linked repo hoặc workspace đã bị xóa | Activity và ownership | Thực hiện migration/restore plan |
| Tên container image chưa tái sử dụng được | Repo xóa, ảnh hưởng 30 ngày | Repo deletion history | Chờ/thiết kế rename có kiểm soát |
| Storage billing tiếp tục sau xóa repo | Linked package còn giữ trong giai đoạn 30 ngày | Packages/billing docs | Xóa package trước khi xóa repo |
| Consumer vẫn dùng version lỗi thời | Lockfile/version pin cũ | Dependency manifests | Nâng version sau test |
| Pipeline native publish không có quyền | Package liên kết repo khác | Producer repo và linked repo | Chuyển publish về owner repo hoặc dùng authorized identity |
| Packages list không cập nhật ngay | Registry/UI indexing delay | CLI result, UI refresh | Kiểm tra lại sau và đọc logs |

### 23.1. Trình tự debug nhanh

1. Xác minh **đúng workspace slug** trong registry URL.
2. Xác minh **package type/name** và package metadata đã tồn tại.
3. Kiểm tra **linked repository** trên package details.
4. Kiểm tra **Private/Internal** visibility.
5. Kiểm tra account có Read/Write/Admin phù hợp.
6. Kiểm tra API token scopes, expiry, identity hoặc native Pipelines scope.
7. Xác minh version/tag đã được publish thành công.
8. Kiểm tra CLI endpoint, config và tool version.
9. Đối chiếu package details và pipeline provenance.
10. Nếu sắp xóa repo, kiểm tra lifecycle/retention/billing trước khi can thiệp.

Đừng sửa lỗi bằng việc biến mọi gói thành Internal hoặc cấp token workspace admin toàn quyền. Hãy xác định **bước nào trong chuỗi workspace → package → repo link → actor/token → version** không đạt.

## 24. Bài thực hành và tình huống

### Bài A — Vẽ bản đồ package ownership

Cho workspace `commerce-team`:

```text
Repositories:
  shared-utils
  payment-api
  storefront-web
  reporting-sdk

Packages:
  npm shared-utils
  OCI payment-api
  OCI storefront-web
  PyPI reporting-sdk
```

Hãy điền bảng:

| Package | Linked repo | Visibility | Publisher | Consumers |
| --- | --- | --- | --- | --- |
| npm shared-utils | ? | ? | ? | ? |
| OCI payment-api | ? | ? | ? | ? |
| OCI storefront-web | ? | ? | ? | ? |
| PyPI reporting-sdk | ? | ? | ? | ? |

**Gợi ý:** gói dùng chung có thể đặt Internal; package service riêng thường Private; linked repo nên là owner source/release pipeline.

### Bài B — Phân tích quyền

Alice là Admin trên `shared-utils`; Bob Write; Carol Read; Dave là workspace member nhưng không được cấp quyền repo. Package npm được đặt **Private**.

1. Ai tạo package?
2. Ai được publish/delete version?
3. Ai được consume?
4. Dave có install được không?
5. Nếu admin đổi sang Internal, quyền của Dave thay đổi thế nào?
6. Dave có xem private Git source `shared-utils` hoặc publish version không?

**Đáp án định hướng:** Admin tạo/xóa package; Write publish/delete version; Read consume; Internal mở quyền đọc package cho workspace members mà không cấp source repo permission.

### Bài C — Native Pipelines token và repo khác

Producer `shared-utils` publish `@commerce-team/shared-utils` Internal. Consumer `payment-api` có `bitbucket-pipelines.yml` chạy `npm ci` nhưng nhận 403/401 với biến `BITBUCKET_PACKAGES_TOKEN`.

Hãy giải thích:

- Package gắn repo nào?
- Pipeline đang chạy ở repo nào?
- Tại sao Internal read permission không làm native pipeline token của repo khác tự truy cập được?
- Cần service identity/API token scope và quyền nào?
- Lưu token ở đâu và phải tránh log những giá trị gì?

### Bài D — Đọc container reference

Cho image:

```text
crg.apkg.io/commerce-team/payment-api:1.4.0
```

Xác định:

1. Registry hostname.
2. Workspace slug.
3. Package/image name.
4. Version tag.
5. Vì sao chuỗi không chứng minh linked repository tên là `payment-api`?
6. Khi release production, nên ghi tag hay digest? Vì sao?

### Bài E — Dọn gói trước khi xóa repo

Một repository `legacy-service` liên kết container image 40 GB và có ba consumers chưa được chuyển sang package mới. Repository sắp bị xóa.

Hãy lập kế hoạch:

- Kiểm kê packages, versions/digests và consumers.
- Chọn repository owner/package mới.
- Chuyển clients và pipelines sang địa chỉ mới có kiểm chứng.
- Giữ những artifacts phục vụ rollback.
- Đánh giá storage billing trong giai đoạn giữ tối đa 30 ngày sau xóa.
- Chỉ xóa source repo sau khi dependencies đã được xử lý.

### Bài F — Thiết kế versioning

Library `shared-utils` có versions `1.2.0`, `1.3.0`, `2.0.0`. Ứng dụng `payment-api` phụ thuộc `1.2.0`.

1. Có cần ép consumer nâng lên `2.0.0` ngay không?
2. Chính sách SemVer có nghĩa gì khi major đổi?
3. Vì sao lockfile và compatibility test quan trọng?
4. Khi xóa `1.2.0`, rủi ro với build cũ và rollback là gì?
5. Cần liên hệ owner nào trước khi delete?

## 25. Câu hỏi tự đánh giá

1. Bitbucket Packages là registry cấp workspace hay cấp repository?
2. Một package được liên kết với repository nhằm mục đích chính gì?
3. Package URL có luôn chứa repository slug không?
4. Workspace, Project và Repository Packages views khác nhau thế nào?
5. Project view có tạo registry/permission scope độc lập không?
6. Package mới có tự xuất hiện khi Git repo có Dockerfile không?
7. Vì sao phải tạo metadata package trước khi publish?
8. Ai có quyền tạo package trên linked repo?
9. Ai có quyền publish hoặc xóa version?
10. Ai có quyền consume một Private package?
11. Internal làm thay đổi quyền đọc của những ai?
12. Internal có đồng nghĩa public Internet không?
13. Người đọc Internal có tự được đọc source repository không?
14. API token cần scope gì để đọc Packages?
15. Publisher cần token scope và repository permission nào?
16. Native Pipelines Packages token có scope theo workspace hay repository hiện tại?
17. Làm sao để pipeline repo consumer cài package Internal từ repo producer?
18. `crg.apkg.io` dùng cho loại gói nào?
19. npm registry URL mang workspace slug thế nào?
20. Maven và PyPI có dùng chung lệnh publish không?
21. Container tag khác digest ở điểm nào?
22. Immutable tag rules được quản lý ở phạm vi nào?
23. Immutable container tag rules có áp dụng cho npm không?
24. Vì sao không coi một package publish thành công là đã deploy production?
25. Native Pipelines publish có thể hỗ trợ truy vết đến thông tin nào?
26. Xóa một package version khác xóa toàn bộ package thế nào?
27. Khi xóa linked repository, package có còn truy cập được không?
28. Giai đoạn giữ tối đa 30 ngày sau khi xóa repo có thể tính storage không?
29. Khi xóa workspace, policy storage billing khác gì?
30. Hai usage meters Packages chính là gì?
31. Vì sao đổi workspace ID cần cập nhật clients và pipeline config?
32. Khi package Internal cài được từ laptop nhưng không được từ CI, nên kiểm tra điều gì?
33. Vì sao không lưu base64-encoded token trong Git?
34. Một monorepo có thể sở hữu nhiều packages khác loại không?
35. Khi chọn linked repo cho shared package, yếu tố vòng đời nào quan trọng nhất?

**Tiêu chí đạt:** Người học vẽ được mô hình namespace workspace → package → linked repo → quyền; chọn đúng Private/Internal; tạo package sandbox và xác minh ownership; giải thích native Pipelines token giới hạn cùng repo; chọn đường publish/consume và thiết kế retention, permissions, versions mà không làm lộ secrets.

## 26. Checklist áp dụng vào workspace thật

### Tổ chức và ownership

- [ ] Workspace gói Standard/Premium đủ điều kiện Packages.
- [ ] Package type/name/namespace được quy định rõ.
- [ ] Từng package được liên kết với **repository producer phù hợp**.
- [ ] Repository owner và package release owner được ghi nhận.
- [ ] Project view chỉ dùng để điều hướng/kiểm kê, không nhầm là ACL riêng.
- [ ] Có danh sách consumers và những versions/digests họ đang dùng.
- [ ] Không chọn repo tạm thời để sở hữu shared package quan trọng.

### Quyền và bảo mật

- [ ] Private là mặc định trừ khi có nhu cầu Internal rõ ràng.
- [ ] Internal chỉ mở quyền đọc cho workspace members, không mở nguồn Git.
- [ ] Admin/Write/Read được cấp theo least privilege.
- [ ] API token scopes read/write tối thiểu.
- [ ] Cross-repo CI được cung cấp token service account đúng quyền, không lạm dụng native repo token.
- [ ] Không có credentials ở `.npmrc`, Docker config, Maven settings hoặc logs được commit.
- [ ] Tài khoản service publisher có owner, expiry và rotation.
- [ ] PR YAML/scripts và release workflows được review qua branch permissions.

### Build, release và phân phối

- [ ] Package metadata được tạo trước khi publish.
- [ ] Registry host/workspace slug và client configuration đúng.
- [ ] Phiên bản SemVer/tag/digest có quy ước ổn định.
- [ ] CI checks và package contents được xác nhận trước publish.
- [ ] Source commit/pipeline provenance được lưu.
- [ ] Immutable tags được xem xét cho container releases.
- [ ] Consumer dùng lockfile/digest thay vì floating tags không kiểm soát.
- [ ] Publish không tự bị nhầm là production deployment.

### Vòng đời và chi phí

- [ ] Có retention policy cho versions/tags cũ.
- [ ] Phân tích tác động trước delete version/package.
- [ ] Kiểm kê linked packages trước khi xóa repo.
- [ ] Biết repo deletion làm packages không truy cập được và có giai đoạn lưu 30 ngày có thể tính phí.
- [ ] Biết workspace deletion cũng làm packages không truy cập được, với policy billing khác.
- [ ] Theo dõi Packages Storage và Packages Network.
- [ ] Chuẩn bị kế hoạch đổi workspace slug và registry URLs nếu cần.
- [ ] Có runbook khi publisher token bị thu hồi hoặc package bị compromise.

## 27. Tài liệu tham khảo chính thức

Tất cả các liên kết Atlassian dưới đây dành cho **Bitbucket Cloud**; không dùng hướng dẫn Bitbucket Data Center để suy định registry/permission:

- [Set up and use packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Set up and use immutable tags in the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the Apache Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the PyPI registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Working with the NuGet registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Change a workspace ID — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/change-a-workspace-id/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [SemVer — Semantic Versioning specification](https://semver.org/)
- [Docker image digests — Docker documentation](https://docs.docker.com/dhi/core-concepts/digests/)

**Ghi nhớ:** Trong Bitbucket Cloud, Packages được tổ chức dưới **namespace workspace** nhưng **mỗi package phải được liên kết với một repository** để kế thừa ownership và quyền. **Private** chỉ cho người có quyền repo consume; **Internal** mở đọc cho workspace members mà không mở Git source. Khi dùng Pipelines, nhớ native Packages token **chỉ có phạm vi packages liên kết cùng repository**, nên cross-repo cần credential riêng được cho phép. Quản trị package đúng còn đòi hỏi version/digest, publisher identity, provenance, retention, billing và kế hoạch trước khi xóa repository hoặc workspace.
