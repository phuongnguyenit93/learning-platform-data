# Quản lý phiên bản, quyền hiển thị và tag bất biến khi hỗ trợ

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển dùng Bitbucket Cloud để phối hợp trên workspace, repository Git, phân quyền, branch, pull request, code review, merge checks và Pipelines. Sau khi mã đã được review và build thành công, nhóm cần lưu **đầu ra có thể phân phối**: container image, thư viện npm/Maven, gói Python hoặc .NET. Các đầu ra này phải có **phiên bản rõ ràng, quyền truy cập phù hợp và bằng chứng liên kết về commit/pipeline**.

**Bitbucket Packages** là hệ thống quản lý gói tích hợp vào Bitbucket Cloud: gói được tổ chức trong một namespace của workspace và **liên kết với repository**. Tính năng này được cung cấp cho workspace dùng **gói Standard hoặc Premium** theo giới hạn dịch vụ hiện hành. Tài liệu Atlassian hiện có hướng dẫn cho **container/OCI, npm, Maven, NuGet và PyPI**.

Bài học đi sâu vào ba câu hỏi:

1. **Phiên bản:** Làm sao phân biệt Git tag, package version, container image tag và immutable digest để phát hành có thể tái lập?
2. **Quyền hiển thị:** Khi nào dùng **Private** và khi nào dùng **Internal**, ai được xem/tải/publish/xóa?
3. **Tag bất biến:** Với **Bitbucket Packages container registry**, làm sao dùng **immutable tag rules** để tránh người có quyền push vô tình hoặc cố ý trỏ một tag release sang image khác?

Sau bài học, bạn có thể:

- Chọn quy ước SemVer và ánh xạ từ Git commit tới package version/image digest.
- Tạo và kiểm kê package liên kết với repository, kiểm tra loại registry và quyền.
- Phân biệt Private/Internal và áp dụng nguyên tắc quyền tối thiểu cho producer/consumer.
- Biết giới hạn của API token và cơ chế xác thực có sẵn trong Pipelines.
- Thiết kế tag version bất biến cho container image khi workspace có hỗ trợ.
- Kiểm thử RE2 pattern trước khi lưu rule, biết phạm vi áp dụng toàn workspace và giới hạn số rule.
- Đọc lịch sử package version, kiểm tra provenance từ pipeline, xử lý xóa/retention và rollback.
- Thực hành an toàn bằng dữ liệu sandbox, không đưa bí mật hay artifact production vào ví dụ.

> **Phạm vi:** Hướng dẫn áp dụng cho **Bitbucket Cloud Packages**, không phải Bitbucket Data Center hoặc mọi registry Docker bên ngoài. Tên workspace `team-platform`, repository `orders-api`, package `orders-service`, version và hash trong ví dụ đều giả lập. Thay đổi immutable tag settings phải do **workspace admin** có thẩm quyền thực hiện sau khi kiểm tra tác động trên toàn workspace. Không push hoặc xóa package production chỉ để thực hành.

## 1. Hiểu các đối tượng và phạm vi quản lý

### 1.1. Repository, package, version, tag và digest

| Đối tượng | Dùng để | Ví dụ | Có tự bảo đảm bất biến không? |
| --- | --- | --- | --- |
| **Repository Git** | Lưu source, cấu hình CI, lịch sử và pull request | `team-platform/orders-api` | Commit hash định danh nội dung Git; branch là tham chiếu di chuyển |
| **Git commit** | Chỉ đúng một trạng thái mã nguồn | `a1b2c3...` | SHA gắn với nội dung Git; cần lưu full hash |
| **Git tag** | Gắn tên release vào một Git object/commit | `v1.4.0` | **Không** được bảo vệ bởi container immutable tag settings |
| **Package** | Đơn vị được publish trong Bitbucket Packages | `@team/orders-sdk`, `orders-service` | Là tên/định danh gói, không phải một phiên bản |
| **Package version** | Một bản cụ thể theo quy ước registry | `1.4.0`, `1.4.1-rc.1` | Hành vi sửa/xóa tùy loại registry và quyền |
| **Container tag** | Nhãn tham chiếu tới image/manifest | `v1.4.0`, `latest` | **Mặc định mutable** trong Bitbucket container registry |
| **Container digest** | Định danh theo nội dung image manifest | `sha256:<digest>` | Tham chiếu mạnh nhất để pin đúng image |
| **Deployment** | Một lần đưa artifact lên môi trường | `staging → sha256:...` | Bằng chứng trạng thái triển khai, khác trạng thái publish |

Ví dụ tên giống nhau không làm hai đối tượng trở thành một:

~~~text
Git repository: team-platform/orders-api
Git commit:     a1b2c3d4e5f6...
Git tag:        v1.4.0 -> commit a1b2c3d4e5f6...

Package:        orders-service (Container)
Container tag:  crg.apkg.io/team-platform/orders-service:v1.4.0
Image digest:   crg.apkg.io/team-platform/orders-service@sha256:<FULL_DIGEST>

Environment:    staging
Deployed image: sha256:<FULL_DIGEST>
~~~

**Quan trọng:** Git tag và container image tag **không tự liên kết** chỉ vì đều tên `v1.4.0`. Pipeline/release process phải lưu mối liên hệ giữa commit, build run và digest.

### 1.2. Quy trình phát hành đủ truy vết

~~~mermaid
flowchart TD
    A["Developer: feature branch"] --> B["Pull request + code review"]
    B --> C["Merge checks + CI tests"]
    C --> D["Merge vào branch được phép"]
    D --> E["Chốt commit SHA và version"]
    E --> F["Build artifact một lần"]
    F --> G["Publish package version / container tag"]
    G --> H["Xác nhận digest + quyền hiển thị"]
    H --> I["Deployment theo approval và môi trường"]
    I --> J["Smoke test, release notes và audit"]
    J --> K["Khôi phục đúng digest nếu cần"]
~~~

Một build `Successful` chưa đủ chứng minh package đã được publish, có quyền đúng hoặc production đã deploy thành công. Cần có **artifact identity** và **deployment evidence** tách riêng.

### 1.3. Các định dạng Bitbucket Packages được hỗ trợ

Theo danh mục tài liệu Atlassian trong năm 2026:

| Registry | Nội dung | Ví dụ tên phiên bản | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Container/OCI** | Docker/OCI images | Tag `v1.4.0`, digest `sha256:...` | Có tính năng **immutable container tags** |
| **npm** | Gói JavaScript/TypeScript | `@team/orders-sdk@1.4.0` | npm version khác **npm dist-tag** |
| **Apache Maven** | Java/JVM artifacts | `com.example:orders-sdk:1.4.0` | GAV gồm groupId, artifactId, version |
| **NuGet** | .NET packages | `Orders.Client 1.4.0` | Quản lý package ID + version |
| **PyPI** | Python distributions | `orders-sdk 1.4.0` | Wheel/sdist và version theo ecosystem |

**Giới hạn quan trọng:** Tính năng **immutable tag rules** của Bitbucket hiện được tài liệu hóa **chỉ cho Bitbucket Packages container registry**. Không áp đặt rule này lên npm, Maven, NuGet, PyPI hay Git tags và không hứa cùng chính sách bất biến cho mọi loại artifact.

## 2. Điều kiện và mô hình sở hữu trong Bitbucket Packages

### 2.1. Kiểm tra gói dịch vụ và quyền

Trước khi áp dụng:

1. Kiểm tra workspace đang dùng **Standard hoặc Premium** và có quyền truy cập Packages.
2. Xác định **workspace slug** đúng và repository sẽ gắn package.
3. Kiểm tra người tạo package có **Admin** trên repository đích.
4. Nếu cần chỉnh **immutable tag rules**, người thao tác phải là **workspace admin**.
5. Kiểm tra giới hạn storage/network/cost và chính sách giữ artifact trước khi đẩy image lớn.
6. Xác nhận repository build có Pipelines và người phụ trách release đã được chỉ định.

Nếu UI không hiển thị mục Packages, kiểm tra plan, quyền truy cập, khả năng được bật cho workspace và giao diện hiện hành. Không tự khẳng định Packages có sẵn trên mọi workspace Free.

### 2.2. Package thuộc namespace workspace nhưng gắn với repository

Bitbucket Packages có **workspace-level namespace**, nhưng mỗi package được liên kết với **một repository** để kế thừa mô hình quyền. Ví dụ:

~~~text
Workspace: team-platform
│
├── Repo: orders-api
│   ├── Source code + bitbucket-pipelines.yml
│   └── Packages:
│       └── orders-service (container image)
│           ├── v1.4.0 → sha256:AAA...
│           └── v1.4.1 → sha256:BBB...
│
└── Repo: shared-libraries
    └── Packages:
        └── @team/orders-sdk (npm)
            ├── 1.3.0
            └── 1.4.0
~~~

Đường dẫn container có workspace slug `crg.apkg.io/team-platform/orders-service`, nhưng quyền publish/xem còn phụ thuộc **repository liên kết** và mức hiển thị package.

### 2.3. Xem package ở đâu?

Atlassian hướng dẫn xem danh sách Packages từ:

- **Workspace → Packages:** thống kê gói thuộc workspace.
- **Project → Packages:** gói có liên kết với repository trong project.
- **Repository → Packages:** gói gắn với repository đang mở.

Chọn package để mở chi tiết và danh sách version/tag. Với container, chọn tên image và sau đó chọn tag. Với npm/PyPI/Maven/NuGet, chọn package rồi version tương ứng nếu UI hỗ trợ.

Đừng chỉ dựa vào một màn hình danh sách để khẳng định người dùng có quyền xem tất cả nguồn: mức hiển thị của package và quyền xem repository được xử lý riêng.

## 3. Quyền hiển thị: Private và Internal

### 3.1. Hai chế độ chính

Bitbucket Packages cho phép package **Private** hoặc **Internal**:

| Chế độ | Ai có thể đọc/tải/cài đặt? | Có mở quyền source repo không? |
| --- | --- | --- |
| **Private** (mặc định) | Danh tính đã xác thực và có quyền truy cập **repository liên kết** | Không; dùng quyền repository hiện có |
| **Internal** | Thành viên **workspace** có thể xem/pull/download/install package, kể cả khi không có quyền vào repo nguồn | **Không**, quyền đọc source repository không được cấp thêm |

**Internal không phải Public trên Internet.** Người ngoài workspace không mặc nhiên tải được package chỉ vì package được đặt Internal. Người tiêu thụ vẫn phải xác thực bằng tài khoản/token phù hợp với registry; Internal không đồng nghĩa anonymous access.

### 3.2. Một thành viên workspace không được xem source vẫn có thể dùng package Internal

Ví dụ:

~~~text
Workspace: team-platform

Repo orders-api (Private)
  DevOps team: Admin/Write
  Team Mobile: không có quyền đọc repo

Package orders-sdk (Internal)
  Team Mobile: thành viên workspace
  → Có thể cài đặt package (khi xác thực đúng)
  → KHÔNG được tự động xem source repo orders-api
  → KHÔNG được tự động publish/delete version
~~~

Atlassian lưu ý người chỉ được đọc package Internal nhưng không có quyền repo nguồn sẽ **không thấy chi tiết liên kết tới repository nguồn** trong breadcrumbs/URL/package details theo cùng cách như người có quyền.

Đây là mô hình hữu ích cho thư viện dùng chung mà mã nguồn phải giới hạn trong một đội. Nhưng nó cũng mở quyền đọc cho **toàn bộ thành viên workspace**; nếu workspace có nhà thầu hoặc nhóm không nên nhận package, cân nhắc giữ Private và cấp quyền repo/tách workspace theo ranh giới bảo mật.

### 3.3. Ma trận quyền theo repository

| Vai trò trên repo liên kết | Private package | Internal package |
| --- | --- | --- |
| **Read** | Có thể tiêu thụ package | Có thể tiêu thụ |
| **Write** | Được publish bản mới; có thể xóa **version/tag** theo loại registry | Vẫn cần Write để publish và thao tác ghi |
| **Admin** | Có thể tạo/xóa **toàn package** và quản trị liên quan | Có thể quyết định chia sẻ Internal theo UI/chính sách |
| **Workspace member không có repo access** | Không được đọc package Private | Có thể xem/pull/install nhưng **không có quyền publish** |
| **Người ngoài workspace** | Không được đọc trừ khi có quyền phù hợp theo cơ chế khác | Không trở thành người xem chỉ vì package Internal |

**Nguyên tắc:** Quyền **Write** dùng để cập nhật nội dung/versions, không đủ để tùy ý tạo/xóa toàn package; **Admin** có quyền cao hơn. Các thao tác thay đổi visibility cần người có quyền thích hợp; nên giao cho **repository admin/owner** vì thay đổi ảnh hưởng toàn bộ nhóm tiêu thụ.

### 3.4. Thiết kế theo nhu cầu

| Tình huống | Mức hiển thị khuyến nghị | Lý do |
| --- | --- | --- |
| Image backend chỉ dùng bởi pipeline của một repo | **Private** | Giữ phạm vi truy cập repo |
| Thư viện TypeScript nhiều đội trong cùng workspace dùng | **Internal**, nếu đã duyệt | Consumer không cần đọc source repo |
| Artifact có thuật toán/khóa/secret không được chia sẻ | Không publish dữ liệu nhạy cảm | Private không thay bảo mật nội dung |
| Gói dự kiến phát hành công khai ngoài Internet | Đánh giá registry/kênh phân phối hỗ trợ public phù hợp | Internal không có nghĩa public |
| Package chỉ dùng trong môi trường production | **Private** và token có quyền đọc tối thiểu | Giảm phạm vi truy cập |
| Mã phải cho nhà thầu cụ thể xem nhưng không cả workspace | Cân nhắc repository/đường phân phối có ACL hẹp hơn | Internal có thể quá rộng |

### 3.5. Tạo package và chọn visibility

Trên workspace đã có Packages:

1. Chọn **Create → Package**.
2. Chọn **Package type** tương ứng (Container, npm, Maven, NuGet, PyPI).
3. Nhập tên package đúng naming convention. Với npm có thể dùng scope, ví dụ `@team/orders-sdk`.
4. Chọn **Repository** mà package sẽ liên kết.
5. Chọn **Private** hoặc **Internal** dựa trên ma trận quyền đã duyệt.
6. Kiểm tra tên, loại, repo và visibility.
7. Chọn **Create**.
8. Xác nhận package xuất hiện trong danh sách phù hợp.
9. Sau đó mới publish version/image bằng client/CI có quyền Write.

**Tạo package không đồng nghĩa đã publish version đầu tiên.** Muốn người dùng cài package, cần có version được publish thực sự.

### 3.6. Đổi visibility sau khi tạo

Theo tài liệu cho các registry, từ **Repository → Packages**:

1. Mở package cần chỉnh.
2. Chọn **Edit access**.
3. Chọn **Private** hoặc **Internal**.
4. Xem lại tác động tới consumer/CI jobs.
5. Chọn **Save**.
6. Kiểm tra bằng người dùng thử có và không có quyền repository.

**Không dùng đổi visibility như cách xóa các bản copy đã được tải.** Nếu package từng là Internal, thành viên workspace có thể đã cài/pull về máy/CI cache. Chuyển lại Private không thu hồi được bản sao đã tải.

## 4. Xác thực để tiêu thụ và phát hành packages

### 4.1. Atlassian API token có scopes

Người dùng/client cần xác thực khi tương tác registry theo tài liệu:

- `read:package:bitbucket`: cần cho thao tác **đọc/tiêu thụ package**.
- `write:package:bitbucket`: cấp thêm khi **publish** package.
- Quyền thực tế của token còn phụ thuộc danh tính và repository/package visibility.

Không cấp Write cho ứng dụng chỉ cần `npm install` hoặc `docker pull`. Không nhầm scope package với `read:repository:bitbucket` hoặc Git access token: các quyền phục vụ những tài nguyên khác nhau.

Đối với công cụ CI bên ngoài Bitbucket:

1. Tạo token có scopes và thời hạn phù hợp qua trang Atlassian account.
2. Cấp quyền repository chính xác cho danh tính sử dụng token.
3. Lưu token trong secret manager/CI secret store.
4. Cấu hình client npm/Maven/Docker/Python/NuGet bằng phương pháp chính thức.
5. Không commit `.npmrc` chứa token, `settings.xml` có password hay `.pypirc` thật vào Git.

### 4.2. Bitbucket Pipelines có native credentials cho Packages

Khi một step Bitbucket Pipelines tương tác với Bitbucket Packages, Atlassian cung cấp:

- `BITBUCKET_PACKAGES_USERNAME`.
- `BITBUCKET_PACKAGES_TOKEN`.

Các biến này được dùng trong step và **chỉ cấp quyền với Packages thuộc repository mà pipeline đang chạy**. Không coi chúng là token có thể publish tự do sang mọi repo của workspace.

Nếu có workflow publish package **đã gắn với repository khác**, cần thiết kế quyền truy cập và integration theo chính sách, không đoán native credentials tự có quyền.

### 4.3. Không in bí mật vào logs

- Không dùng `echo "$BITBUCKET_PACKAGES_TOKEN"`.
- Không bật `set -x` trên script có lệnh xác thực.
- Không ghi credentials vào query string hoặc tag tên image.
- Không dùng `docker login --password TOKEN` nếu có thể dùng `--password-stdin`.
- Không chia sẻ log/ảnh chụp của `.npmrc`, Gradle properties hay Docker config chứa auth.
- Xoay vòng hoặc thu hồi token nếu lộ, xem lại các bản sao trong artifact/history.

**Base64 không phải mã hóa bảo mật.** Một số package clients cần đưa credential dạng base64 trong config; đầu ra đó vẫn phải được bảo vệ như secret gốc.

## 5. Quản lý phiên bản: đặt tên nhất quán và không publish mơ hồ

### 5.1. Dùng Semantic Versioning khi phù hợp

Một quy ước dễ hiểu là **SemVer**:

~~~text
MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD_METADATA]

1.4.0
1.4.1
2.0.0
1.5.0-rc.1
1.5.0+build.42
~~~

Ý nghĩa cơ bản:

| Thành phần | Khi thay đổi |
| --- | --- |
| **MAJOR** | Thay đổi không tương thích ngược trong API/hợp đồng |
| **MINOR** | Thêm khả năng tương thích ngược |
| **PATCH** | Sửa lỗi tương thích ngược |
| **Prerelease** | Bản thử nghiệm, ví dụ `-rc.1` |
| **Build metadata** | Thông tin bổ sung; không quyết định thứ tự SemVer |

Không phải mọi package ecosystem áp dụng hoàn toàn cùng quy tắc (Maven snapshots, npm prerelease, PyPI PEP 440, NuGet versioning). Hãy đọc quy tắc của **registry đích** và tránh tự động chuyển đổi tên phiên bản mà không kiểm tra.

**Đặc biệt với container tag:** Docker tag không chấp nhận mọi ký tự của chuỗi SemVer; dấu `+` trong build metadata không phải lựa chọn an toàn cho tên Docker tag. Có thể dùng `v1.5.0-rc.1` và lưu build metadata riêng trong provenance/OCI labels.

### 5.2. Git tag và container tag là hai mốc độc lập

Ví dụ:

~~~bash
# Trên local clone sandbox, sau khi xác minh đúng commit và review.
git log -1 --format='%H %s'
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

`git tag -a` tạo **annotated Git tag** trỏ tới Git object/commit. Bitbucket Cloud có trang Repository tags, nhưng **immutable tags của container registry không khóa Git tag**.

Để bảo đảm release an toàn, nhóm phải kiểm soát ai được tạo/sửa/xóa Git refs, review tag/release process và lưu full SHA. Không đẩy Git tag `v1.4.0` khi source chưa được kiểm thử/duyệt.

### 5.3. Versioning policy gợi ý

| Mục đích | Tên đề xuất | Nên bất biến? |
| --- | --- | --- |
| Bản phát hành chính thức | `v1.4.0` | **Có**, đối với container registry |
| Release candidate | `v1.5.0-rc.1` | Nên bất biến nếu dùng để phê duyệt/test |
| Build CI tạm | `ci-a1b2c3d` | Nên unique theo commit/run, có retention policy |
| Nhãn theo môi trường | `staging`, `prod` | Quyết định theo release policy; nếu immutable, không thể trỏ lại dễ dàng |
| Nhãn `latest` | `latest` | Hạn chế dùng để deploy; mặc định mutable |
| Hotfix | `v1.4.1` | **Có**, tạo mới thay vì ghi đè `v1.4.0` |

Một số đội muốn `prod`, `staging` hoặc `latest-release` là mutable pointer để người vận hành thay mục tiêu. Nhưng nếu chọn **All tags are protected**, ngay cả các nhãn này sẽ không thể cập nhật bằng cách push image mới. Hãy quyết định rõ **nhãn nào là danh tính bản phát hành bất biến** và **nhãn nào có thể di chuyển** trước khi bật rule.

### 5.4. Truy vết release tới commit và pipeline

Mỗi version nên có release record:

~~~text
Package: orders-service
Registry: crg.apkg.io
Workspace: team-platform
Linked repository: team-platform/orders-api

Version/tag: v1.4.0
Git commit: <FULL_GIT_SHA>
Git tag: v1.4.0
Pipeline run: <BITBUCKET_PIPELINE_URL>
Image digest: sha256:<FULL_MANIFEST_DIGEST>
Visibility: Private
Immutable rule: matches ^v[0-9]+\.[0-9]+\.[0-9]+$
Approval: <REVIEW_OR_CHANGE_REFERENCE>
Deployment: <STAGING_OR_PROD_RUN_URL>
~~~

Khi publish bằng **native Bitbucket Pipelines package authentication**, UI package version có thể liên kết **pipeline đã publish**, giúp truy vết từ artifact đến build. Với CI ngoài, không mặc định có link tự động; cần lưu provenance theo quy trình của nhóm.

## 6. Container images: tag mutable và image digest

### 6.1. Mặc định tag có thể ghi đè

Trong **Bitbucket Packages container registry**, image ref có dạng:

~~~text
crg.apkg.io/<workspace-slug>/<image-name>:<tag>
~~~

Ví dụ:

~~~text
crg.apkg.io/team-platform/orders-service:v1.4.0
crg.apkg.io/team-platform/orders-service:latest
~~~

Theo Atlassian, **mặc định container tags là mutable**. Một người có quyền push có thể đưa image khác lên **cùng tag**. Điều đó nguy hiểm với `v1.4.0`: cùng tên nhưng lần pull sau có thể nhận image khác bản đã duyệt.

### 6.2. Tag khác digest

~~~text
Tag:
  crg.apkg.io/team-platform/orders-service:v1.4.0
  -> có thể trỏ tới manifest khác nếu mutable

Digest:
  crg.apkg.io/team-platform/orders-service@sha256:<DIGEST>
  -> định danh một manifest theo nội dung
~~~

Một manifest digest không phải kết quả `git rev-parse HEAD`. Git SHA định danh commit; image digest định danh nội dung manifest OCI. Hai giá trị có vai trò khác nhau và nên được lưu cùng trong release record.

**Cách bảo vệ kép:** Dùng tag phiên bản được khóa bất biến **và** pin digest trong deployment manifest khi chính sách cho phép. Nếu tag rule bị thay đổi hoặc registry khác có cơ chế khác, digest vẫn giúp xác định artifact đã chọn.

### 6.3. Các lệnh Docker minh họa

Trước khi push, package `orders-service` phải được tạo và gắn đúng repo trong UI. Trên môi trường sandbox có Dockerfile hợp lệ:

~~~bash
# Chỉ thực hiện trên registry sandbox sau khi đã xác minh quyền.
docker build \
  --tag crg.apkg.io/team-platform/orders-service:v1.4.0 .

# Chỉ là lệnh tham khảo; cần xác thực bằng cơ chế an toàn trước.
docker push crg.apkg.io/team-platform/orders-service:v1.4.0

# Tiêu thụ một bản được phép đọc.
docker pull crg.apkg.io/team-platform/orders-service:v1.4.0
~~~

**Không chạy trên package production** để kiểm tra bài tập. Image/tag được tạo khi publish thật có thể chiếm storage và áp dụng rule immutable. Không dùng `latest` làm tiêu chí duy nhất để xác định phiên bản đang chạy.

### 6.4. Xem tag và thông tin digest

Từ **Repository → Packages → image**:

1. Mở danh sách tags của image.
2. Chọn tag cụ thể `v1.4.0`.
3. Ghi nhận metadata version/image, digest và pipeline đã publish nếu có.
4. Đối chiếu commit Git và tag từ release record.
5. Xác minh cùng digest được chọn trên staging/production.
6. Nếu dữ liệu không khớp, dừng promote và điều tra trước khi deploy.

Lưu ý có thể có khoảng trễ ngắn giữa khi `docker push` hoàn tất và image xuất hiện trong Packages UI. Không kết luận publish fail chỉ vì danh sách chưa cập nhật tức thì; kiểm tra log và refresh theo quy trình.

## 7. Immutable container tags: cơ chế và giới hạn

### 7.1. Ai được bật và áp dụng ở đâu?

Atlassian cung cấp **immutable tags** cho **Bitbucket Packages container registry**:

- Phải có Packages và quyền **workspace admin** để cấu hình.
- Quy tắc được cấu hình ở cấp **workspace**.
- Áp dụng cho container image tags trong **toàn bộ workspace**, bất kể image gắn với repository nào.
- **Không áp dụng cho** Git tags, npm dist-tags, npm/Maven/NuGet/PyPI package versions hoặc container registries khác.
- Mặc định là **No tags are protected**.

**Hạn chế bảo mật quan trọng:** “Immutable” ở đây nghĩa là không được **overwrite/update tag** sau lần push đầu khi rule đang bảo vệ; nó **không** mang nghĩa pháp lý rằng không ai có thể xóa được artifact mãi mãi.

### 7.2. Điều gì xảy ra khi một tag được bảo vệ?

| Hành động | Kết quả khi tag khớp immutable rule |
| --- | --- |
| Push lần đầu cho tag mới | **Thành công** nếu các quyền/điều kiện khác đạt |
| Push lần tiếp theo nhằm trỏ cùng tag tới image khác | **Bị từ chối** |
| Cố sửa/update tag đã bảo vệ | **Bị từ chối** |
| Repository Write user cố xóa tag đã bảo vệ | **Bị chặn** |
| Workspace admin xóa protected tag | Có **ngoại lệ quyền** theo tài liệu; phải theo quy trình được duyệt |
| Tag không khớp rule đang bật | Vẫn chịu hành vi mutable thông thường |

Đây là lý do chức năng có ích cho `v1.4.0` và release tags. Nhưng cần đặc biệt thận trọng với việc bật **All tags are protected** khi các pipeline hiện còn ghi đè `latest`, `staging` hoặc `prod`.

### 7.3. Ba chế độ bảo vệ

Workspace admin vào:

**Settings (biểu tượng bánh răng) → Workspace settings → Packages → Container → Immutable tags**

Các lựa chọn:

1. **No tags are protected:** mọi container tag có thể được cập nhật/xóa theo quyền thông thường; **đây là mặc định**.
2. **All tags are protected:** mọi container tag được bảo vệ sau lần push đầu, bao gồm `latest` và các alias động.
3. **Some tags are protected:** chỉ bảo vệ tag khớp một hoặc nhiều **custom rules**.

Sau khi chọn, lưu thay đổi. Quy định này áp dụng trên workspace, **không chỉ repository đang mở**.

### 7.4. Custom rule dùng biểu thức RE2

Khi chọn **Some tags are protected**, mỗi rule có:

- **Rule name:** tên phục vụ quản trị.
- **RE2 pattern:** regex so với **tên tag container** được push.
- **Pattern tester:** nhập tên tag thử và kiểm tra khớp trước khi lưu.

Giới hạn Atlassian công bố:

- Tối đa **7 custom rules cho một workspace**.
- Mỗi regex dài tối đa **100 ký tự**.
- Áp dụng dựa trên cấu hình rule **hiện hành**, kể cả với những tag đã tồn tại khi rule được thêm vào.

RE2 không đồng nghĩa PCRE; tránh dùng tính năng như lookbehind/backreference nếu RE2 không hỗ trợ. Dùng regex đơn giản, có dấu `^` và `$` để tránh match ngoài ý muốn.

### 7.5. Ví dụ pattern nên và không nên dùng

| RE2 pattern | Match | Không match | Mục đích |
| --- | --- | --- | --- |
| `^v[0-9]+\.[0-9]+\.[0-9]+$` | `v1.4.0` | `v1.4.0-rc.1`, `latest` | Bảo vệ release SemVer 3 phần |
| `^v[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+$` | `v1.5.0-rc.1` | `v1.5.0` | Bảo vệ release candidate theo quy ước |
| `^release-[0-9]{4}-[0-9]{2}$` | `release-2026-12` | `release-2026-12-hotfix` | Bảo vệ release tháng |
| `^(prod|staging)$` | `prod`, `staging` | `latest` | Khóa nhãn môi trường nếu có chủ đích |
| `^latest$` | `latest` | `latest-dev` | Khóa chính xác nhãn latest nếu muốn |

**Cảnh báo:** Regex match chuỗi **tên**, không xác nhận nội dung image là an toàn hay version thực sự tồn tại trong Git. Pattern tháng không xác minh tháng nằm trong 01–12. Chính sách CI/approval vẫn cần kiểm tra ngữ nghĩa.

### 7.6. Dùng Pattern tester trước khi bật rule

Quy trình được khuyến nghị:

1. Liệt kê các loại tag hiện có và cách pipeline đặt tên.
2. Chọn mục tiêu bảo vệ: release chính thức, release candidate hay tất cả.
3. Viết regex ngắn, dễ đọc; tránh pattern quá rộng như `.*` nếu chưa muốn khóa toàn bộ.
4. Trong **Pattern tester**, kiểm tra cả tag **nên khớp** và **không nên khớp**.
5. Kiểm tra ảnh hưởng đến mọi repository trong workspace.
6. Duyệt quy tắc với owner của các pipeline publish container.
7. Lưu rule theo quyền workspace admin.
8. Dùng package sandbox kiểm tra **push lần đầu thành công, overwrite lần sau bị từ chối** nếu có quyền và kế hoạch thử được phê duyệt.
9. Ghi lại quyết định, regex, ngày thay đổi, người duyệt và trường hợp rollback policy.

Đừng đợi một push production bị từ chối rồi mới phát hiện regex khóa nhầm `latest` hoặc `nightly`.

### 7.7. Khi thêm, sửa hoặc xóa rule

Immutable protection được xét theo **cấu hình hiện tại**:

- Thêm rule khớp một tag đã tồn tại có thể khiến tag cũ trở thành protected.
- Sửa regex có thể thay đổi tập tag được bảo vệ ở tất cả các repo.
- Xóa rule có thể khiến tag trước đây protected **không còn được bảo vệ bởi rule đó**.
- Chọn All thay cho Some có thể phá vỡ pipeline đang cần cập nhật alias động.

Vì vậy, mọi thay đổi rule là **workspace-level change**, cần impact assessment và rollback plan. Không sửa trực tiếp trên workspace sản xuất theo cảm tính.

## 8. Không nhầm Git tags, npm dist-tags và container tags

### 8.1. Ba loại tag có mục tiêu khác nhau

| Tag | Đối tượng | Tình huống sử dụng | Có bị Container immutable rules khóa không? |
| --- | --- | --- | --- |
| **Git tag** | Git object/commit | `v1.4.0` đánh dấu source release | **Không** |
| **npm dist-tag** | Bí danh cho npm package version | `latest`, `next` trỏ tới `1.4.0` | **Không** |
| **Container tag** | Image manifest/digest | `orders-service:v1.4.0` | **Có**, nếu khớp rule trong Bitbucket registry |

Một `npm dist-tag latest` có thể được chuyển giữa các phiên bản qua npm CLI được registry hỗ trợ. Điều đó **không liên quan** đến container immutable tag rule.

### 8.2. Mỗi registry có cơ chế version/retention riêng

**npm:**

- Chốt `name` và `version` trong `package.json`.
- Dùng `npm publish` sau khi package đã được tạo và client xác thực.
- Khi cần kênh thử nghiệm, dùng version prerelease và npm dist-tags phù hợp.
- Không tự suy ra npm dist-tag là immutable vì container tags đã được bảo vệ.

**Maven:**

- Xác định `groupId`, `artifactId` và `version`.
- Đối chiếu dependency/artifact metadata và repository URL của Bitbucket Maven registry.
- Với SNAPSHOT/release semantics, theo đúng hướng dẫn Maven/Gradle và registry thay vì áp dụng luật tag Docker.

**PyPI/NuGet:**

- Version tuân quy tắc package manager (Python PEP 440, NuGet conventions).
- Có thể publish/cài đặt qua client được tài liệu Bitbucket hỗ trợ.
- Không có lý do suy ra workspace Container → Immutable tags bảo vệ các package versions này.

**Nguyên tắc chung:** Một registry có thể giới hạn việc tái publish cùng version nhưng điều đó là **quy định riêng của registry**, không phải bằng chứng rằng Bitbucket cung cấp cùng nút immutable-tag chung cho mọi loại package.

## 9. Từ Bitbucket Pipelines tới package version

### 9.1. Thiết kế pipeline phát hành an toàn

Mô hình đề xuất:

~~~text
Pull request
  -> Review source + Dockerfile + bitbucket-pipelines.yml
  -> Merge checks + automated tests
  -> Merge theo branch policy
  -> Release operator duyệt version / Git tag
  -> CI build image/compile package
  -> SBOM, scan, provenance nếu có
  -> Publish version mới vào Bitbucket Packages
  -> Xác nhận image digest + immutable rule
  -> Promote đúng artifact qua deployment environments
~~~

Dùng một **version tag duy nhất** cho release mới. Nếu có lỗi cần sửa sau phát hành, tạo `v1.4.1` hoặc version mới tương ứng, không overwrite `v1.4.0`.

### 9.2. Ví dụ Docker package publish từ tag pipeline

Ví dụ **tham khảo thiết kế** cho repository sandbox có Dockerfile và package `orders-service` đã tạo. Người có quyền phải review trước khi kích hoạt publish thật:

~~~yaml
image: atlassian/default-image:5

pipelines:
  tags:
    'v*':
      - step:
          name: Publish container image to Bitbucket Packages
          services:
            - docker
          script:
            - test -n "$BITBUCKET_TAG"
            - docker build --tag "crg.apkg.io/team-platform/orders-service:$BITBUCKET_TAG" .
            - printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - docker push "crg.apkg.io/team-platform/orders-service:$BITBUCKET_TAG"
~~~

Giải thích:

- `pipelines.tags.'v*'` chỉ chạy khi tag khớp selector; ví dụ không tự là bước duyệt release.
- `BITBUCKET_TAG` là biến của Pipelines khi run do tag; không dùng tùy tiện trên branch run.
- `BITBUCKET_PACKAGES_USERNAME/TOKEN` dùng native credentials của **repository hiện tại**.
- `services: docker` cung cấp Docker service cho bước cần build/push.
- `--password-stdin` tránh ghi token trực tiếp trong tham số shell lộ trên process list/log.
- Nếu `v1.4.0` khớp immutable rule, push đầu thành công; overwrite lần sau bị từ chối.

**Chưa đủ để dùng cho production:** Cần bổ sung kiểm tra tag naming chặt chẽ, quyền tạo Git tags, approval, signed artifacts/SBOM nếu policy yêu cầu, khả năng chống publish trùng, pin dependencies, scan, quản lý secrets/runner và lưu digest thực tế. Không tự động publish từ mọi PR hoặc mọi push nếu chưa có quy trình.

### 9.3. Khi Docker push bị từ chối do tag bất biến

Giả sử:

~~~text
Tag: crg.apkg.io/team-platform/orders-service:v1.4.0
Lần đầu: image digest sha256:AAA... -> push thành công

Pipeline chạy lại / re-build:
  cùng tag v1.4.0 nhưng manifest sha256:BBB...
  -> Bitbucket từ chối overwrite vì tag immutable
~~~

**Cách xử lý đúng:**

1. Kiểm tra tag `v1.4.0` đã publish trước đó chưa.
2. So SHA commit, build run và digest cũ/mới.
3. Nếu release cũ đã đúng: **không push lại**; promote digest cũ đã được duyệt.
4. Nếu thực sự có thay đổi: tạo phiên bản mới (`v1.4.1`), sau review/approval.
5. Nếu một bản sai đã được publish: xử lý theo quy trình incident/release correction với workspace admin, không tự xóa hoặc nới rule để overwrite.
6. Ngăn rerun tùy tiện làm lặp bước publish: pipeline nên **idempotent** hoặc phát hiện version đã tồn tại trước khi push.

Một lỗi “tag protected” có thể là **cơ chế an toàn hoạt động đúng**, không phải lỗi registry.

## 10. Giữ phiên bản và xóa gói

### 10.1. Delete version/tag khác Delete package

| Thao tác | Quyền tham khảo | Tác động |
| --- | --- | --- |
| **Delete container tag** | Repo Write, nhưng immutable tag có hạn chế bổ sung | Tag không còn pull được, storage không nhất thiết giảm ngay |
| **Delete container image** | Repo Admin | Xóa toàn image và các tags liên quan |
| **Delete npm/PyPI package version** | Repo Write | Version không còn install được; dữ liệu bị xóa theo registry |
| **Delete toàn npm/PyPI package** | Repo Admin | Mọi versions của package không còn dùng được |
| **Thay Private/Internal** | Người có quyền thích hợp | Đổi tập người xem/tải, không xóa bản sao đã pull |

**Lưu ý ngoại lệ immutable tag:** Repo Write **không thể xóa protected tag** nếu không có quyền workspace admin được tài liệu cho phép; quyền Write trên repository không ghi đè cơ chế bảo vệ container tag.

### 10.2. Không tự sửa lịch sử phát hành

Chính sách release tốt thường:

- Không tái sử dụng cùng một version cho artifact khác.
- Có retention cho `ci-*`/snapshot tags và bảo lưu bản release chính thức.
- Giữ ít nhất những version đang được production hoặc các môi trường hỗ trợ sử dụng.
- Lưu SHA, digest, timestamp, changelog, approval và dependency graph.
- Có quy trình xóa version với người chịu trách nhiệm và kiểm tra consumer.
- Không biến `latest` thành nguồn sự thật cho rollback.

Xóa một version có thể làm pipeline consumer hoặc hệ thống triển khai cũ thất bại. Không xóa chỉ vì “lâu không thấy dùng” mà không kiểm kê.

### 10.3. Xóa repository/workspace ảnh hưởng Packages

Theo tài liệu Bitbucket Cloud:

- **Xóa workspace:** packages thuộc workspace trở nên không thể truy cập; Atlassian có thể giữ trong hệ thống tối đa **30 ngày**, không tính storage charge trong khoảng này theo tài liệu.
- **Xóa repository:** packages liên kết với repo không còn truy cập được nhưng có thể lưu trong hệ thống tối đa **30 ngày**; trong giai đoạn đó **vẫn có thể tính phí storage** và **không thể tái sử dụng tên image**.
- Nếu muốn tránh chi phí giữ gói theo trường hợp xóa repository, cần kiểm tra và xóa packages liên kết **trước** khi xóa repository theo hướng dẫn.

Đừng xem “có thể được lưu tới 30 ngày” là cam kết khôi phục dữ liệu. Hãy backup/export artifact quan trọng theo chính sách trước các thao tác xóa.

### 10.4. Theo dõi chi phí

Bitbucket Packages tính quota/usage theo gói và có các chỉ số như **Packages Storage** và **Packages Network**. Ví dụ:

~~~text
3 container images
mỗi image khoảng 500 MB
mỗi image giữ 10 versions

Ước tính storage thô:
  3 × 500 MB × 10 = 15 GB
~~~

Chỉ là ví dụ để lập kế hoạch; thực tế layer sharing/deduplication, manifest, xóa tag và cách tính phí có thể khác. Xem **Manage your plan and billing** cho workspace đang dùng, không phỏng đoán từ số tag.

## 11. Bảo mật và supply-chain integrity

### 11.1. Visibility không phải kiểm định nội dung

Một package Private không tự bảo đảm:

- Không chứa secret hoặc file cấu hình production.
- Không có dependency độc hại.
- Không chứa lỗ hổng bảo mật trong OS/base image.
- Không bị build từ commit chưa review.
- Không bị một người có quyền Write publish bản giả.
- Không có bản copy đã được consumer tải về.

Vì vậy, trước publish cần kiểm tra source, dependency, SBOM/scans nếu chính sách yêu cầu và quyền của CI.

### 11.2. Immutable tag không thay image signing

Một tag bất biến giúp bảo đảm **tên tag không bị trỏ sang digest mới** khi rule bảo vệ. Nhưng điều đó không chứng minh:

- Ai đã tạo image.
- Build có được tái lập từ source đã duyệt.
- Image có được ký hay không.
- Registry/môi trường tiêu thụ có tin cậy.
- User có giữ token đọc/ghi đúng phạm vi.
- Workspace admin chưa làm thay đổi policy hoặc xóa tag được bảo vệ.

Dùng thêm provenance, signed artifacts, vulnerability scanning, digest pinning và audit trail tùy mức rủi ro.

### 11.3. Quyền write cho CI cần hạn chế

Không để mọi branch PR không tin cậy tự publish package vào workspace production. Nếu script publish nằm trong `bitbucket-pipelines.yml`, reviewer cần kiểm tra:

1. Ai có thể thay đổi YAML/Dockerfile?
2. Branch/tag nào kích hoạt publish?
3. Pipeline native credentials có scope đến package đúng repository không?
4. Package đang Private hay Internal?
5. Tag rule bảo vệ release version nào?
6. Có quá trình review/approval trước publish không?
7. Nếu rerun, pipeline có nguy cơ publish lại cùng tag không?
8. Secrets có được in vào logs/artifacts không?

**Không thêm một Git tag từ source chưa kiểm duyệt** chỉ để làm cho tag pipeline chạy. Git tag chỉ là trigger/marker, không phải quyết định phê duyệt thay cho chính sách của nhóm.

## 12. Tình huống thực tế

### 12.1. Thư viện chung nhưng không chia sẻ mã nguồn

Nhóm Payments viết `@team/payments-sdk` trong repo private. Nhóm Mobile cần tiêu thụ thư viện nhưng không được xem source repository.

**Thiết kế:**

- Package liên kết với repo Payments.
- Visibility **Internal** sau khi repo admin duyệt.
- Nhóm Mobile là thành viên workspace và xác thực bằng token có quyền read package.
- Nhóm Mobile chỉ install đúng version, **không có quyền publish hay xem source**.
- CI của Payments dùng quyền Write/repository-scoped native token để publish bản mới.
- Nếu cần chỉ cho **một vài** nhóm thấy, Internal có thể quá rộng; đánh giá lại trust boundary.

### 12.2. Một tag release bị overwrite

Cùng `orders-service:v1.4.0` từng chạy production với digest `sha256:AAA...`. Một người re-build rồi push digest `sha256:BBB...` lên tag đó, trong khi immutable rule chưa bật.

**Rủi ro:** Consumer dùng tag có thể pull image khác với bản đã được review. Quy trình giải quyết:

1. Dừng promote/deploy mới cho tag đang tranh chấp.
2. Đối chiếu pipeline runs, digest và môi trường đang dùng.
3. Ghi incident/change record, không xóa bằng chứng.
4. Tạo version hợp lệ mới nếu cần thay đổi code.
5. Bật immutable rule cho release tags sau đánh giá trên toàn workspace.
6. Pin digest cho deployment quan trọng.

### 12.3. Bật All tags protected và pipeline nightly thất bại

Workspace có pipeline nightly luôn push `:latest` hoặc `:nightly`. Admin bật **All tags are protected**.

**Kết quả:** Lần publish đầu thành công, những lần sau có thể bị từ chối vì muốn overwrite tag cũ. Đây là hệ quả đúng của rule, không phải mất quyền Write.

**Cách xử lý:** Trước khi bật, phân loại mutable aliases và immutable release tags. Có thể chọn **Some tags are protected** cho `^v[0-9]+\.[0-9]+\.[0-9]+$` và để những tag thực sự cần di chuyển ngoài rule, đồng thời không dùng alias mutable để pin production.

### 12.4. Package Internal bị xem bởi nhiều người hơn dự kiến

Repo admin đổi một package từ Private sang Internal với ý định cho riêng nhóm QA tải. Nhưng workspace có nhiều nhà thầu và đội không liên quan.

**Phân tích:** Internal mở khả năng đọc cho **mọi workspace member**, không có cơ chế tự hiểu “QA-only”. Cần xem lại yêu cầu bảo mật, chuyển về Private nếu phù hợp, cấp quyền repo chọn lọc hoặc dùng phương án phân phối có ACL phù hợp. Nếu dữ liệu đã được tải, đổi visibility không thể thu hồi các bản sao.

### 12.5. Package version bị xóa trước khi dự án cũ nâng cấp

Một nhóm dọn `@team/orders-sdk@1.2.0` vì đã có `1.5.0`. Một ứng dụng vẫn đang pin `1.2.0`.

**Hậu quả:** Build từ lockfile của ứng dụng có thể lỗi do không còn version đó để install. Retention policy cần dựa trên danh sách consumers và vòng đời hỗ trợ, không đơn thuần dựa trên version mới nhất.

## 13. Bài thực hành A — Thiết kế visibility và quyền

**Không cần publish package thật.** Dùng ma trận sau để thiết kế trước khi áp dụng:

~~~text
Workspace: team-platform
Repo A: backend-core (Private)
Repo B: mobile-client (Private)

Members:
  Backend maintainer: Admin/Write Repo A
  Mobile developer: Read Repo B, không có access Repo A
  Contractor: workspace member, không được xem backend source
  External user: không thuộc workspace

Package X: backend-sdk, linked to Repo A
~~~

### Nhiệm vụ

1. Chọn visibility **Private** hoặc **Internal** nếu Mobile cần cài `backend-sdk`.
2. Chỉ ra ai có quyền đọc package, ai có quyền publish.
3. Nêu điều kiện khiến Internal là lựa chọn **không phù hợp**.
4. Chọn loại API token cho Mobile và quyền tối thiểu.
5. Giải thích vì sao Mobile vẫn không được đọc Repo A.
6. Mô tả cách kiểm tra bằng hai tài khoản thử với quyền khác nhau.
7. Soạn một bản mô tả thay đổi visibility để owner duyệt.

### Bảng nghiệm thu

| Tiêu chí | Kết quả cần có |
| --- | --- |
| Visibility | Phân biệt Private/Internal chính xác |
| Consumer | Biết nội bộ workspace nào được đọc |
| Producer | Chỉ danh tính có Write/Admin phù hợp được publish |
| Source repo | Quyền source không tự mở khi chuyển package Internal |
| Token | Read scope cho consumer; Write chỉ khi publish |
| Rủi ro | Nêu được nhà thầu/nhóm khác trong workspace |

## 14. Bài thực hành B — Kiểm thử immutable tag rules trên giấy

### Bối cảnh

Một workspace có các container tags:

~~~text
orders-service:v1.4.0
orders-service:v1.4.1
orders-service:v1.5.0-rc.1
orders-service:ci-a1b2c3
orders-service:latest
orders-service:prod
payments-service:v2.0.0
~~~

Workspace admin dự kiến dùng **Some tags are protected** với:

~~~text
^v[0-9]+\.[0-9]+\.[0-9]+$
~~~

### Nhiệm vụ

1. Chỉ ra tag nào sẽ được bảo vệ theo pattern.
2. Tag nào vẫn mutable? Vì sao?
3. Quy tắc có tác dụng với `payments-service:v2.0.0` không?
4. Nếu cần bảo vệ cả release candidate, viết pattern RE2 bổ sung (và kiểm thử).
5. Giải thích vì sao `latest` có thể được để mutable nhưng production vẫn phải pin digest.
6. Tại sao admin phải kiểm tra **mọi repo** trong workspace?
7. Nếu rule được thêm sau khi `v1.4.0` đã được publish, điều gì có thể xảy ra với tag đó?
8. Nếu một người Write cố delete protected tag, kết quả dự kiến là gì?
9. Nêu trường hợp workspace admin có ngoại lệ xóa và quy trình phê duyệt cần có.
10. Hoàn thành review checklist trước khi áp dụng rule.

### Đáp án kiểm tra

- Pattern trên bảo vệ `v1.4.0`, `v1.4.1` và `payments-service:v2.0.0` (rule dựa trên tên tag, áp dụng **toàn workspace**).
- `v1.5.0-rc.1` không khớp pattern; `ci-a1b2c3`, `latest` và `prod` cũng không khớp.
- Một pattern riêng cho RC là `^v[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+$`.
- Repository Write user không được xóa tag đang được bảo vệ; **workspace admin** có ngoại lệ quyền xóa theo tài liệu.
- Việc thêm rule có thể áp dụng bảo vệ cho **tag đã tồn tại**.

**Không chạy kiểm thử overwrite/xóa trên production.** Nếu có sandbox với quyền admin, dùng built-in **Pattern tester** trước; thao tác publish thử chỉ thực hiện khi owner chấp thuận và có kế hoạch dọn tài nguyên.

## 15. Bài thực hành C — Kiểm tra provenance và kế hoạch phát hành

Giả sử nhóm chuẩn bị phát hành `v1.6.0`:

~~~text
Repository: team-platform/orders-api
Git tag: v1.6.0
Commit SHA: a1b2c3... (minh họa)
Package: orders-service (Container)
Image tag: v1.6.0
Expected digest: sha256:<DIGEST_FROM_BUILD>
Visibility: Private
Container immutable rule: ^v[0-9]+\.[0-9]+\.[0-9]+$
Deployment target: staging trước production
~~~

### Các bước

1. Kiểm tra pull request đã review và merge checks đạt hay chưa.
2. Xác nhận Git tag được gắn vào **đúng full commit SHA**.
3. Đọc cấu hình pipeline build/publish, không tự chạy production publish.
4. Xác nhận image package liên kết repo đúng và visibility Private.
5. Xác nhận tên `v1.6.0` khớp immutable rule.
6. Tìm pipeline run đã publish, thời gian, author và build result.
7. So image digest hiển thị với release record.
8. Kiểm tra deployment staging dùng đúng digest, không chỉ tag mutable.
9. Nêu điều kiện mới được promote sang production.
10. Lập phương án khi chạy lại pipeline bị từ chối overwrite tag bất biến.

### Bảng ghi nhận

| Thông tin | Giá trị cần lưu |
| --- | --- |
| Workspace/repository | Slug chính xác |
| Package type/name | Container/`orders-service` |
| Visibility | Private/Internal và lý do |
| Version/tag | `v1.6.0` |
| Git commit | Full SHA |
| Pipeline | URL + build number |
| Digest | Full `sha256:...` |
| Immutable protection | Rule nào đang match |
| Checks | Test, scan, approvals |
| Deployment | Environment, run và health verification |
| Người chịu trách nhiệm | Release owner |

### Tiêu chí đạt

Người học giải thích được **source commit ↔ build pipeline ↔ package version ↔ digest ↔ deployment**, cùng giới hạn của từng bằng chứng và quyền hiển thị.

## 16. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy mục Packages | Plan chưa có tính năng, quyền hoặc workspace chưa đủ điều kiện | Kiểm tra Standard/Premium và quyền |
| Tạo package bị từ chối | Không có repo Admin hoặc repo/link sai | Nhờ owner tạo package, không yêu cầu quyền rộng không cần thiết |
| `docker push` bị 401 | Token sai/hết hạn, client chưa xác thực | Kiểm tra token trong secret store, không in ra log |
| `docker push` bị 403 | Thiếu `write:package:bitbucket` hoặc repo Write | Kiểm tra cả scope và quyền |
| `docker pull` không được | Thiếu read scope/repo access hoặc package Private | Kiểm tra visibility và quyền đọc |
| Package Internal nhưng user bên ngoài không tải được | Internal chỉ cho thành viên workspace | Mời/ủy quyền theo chính sách, không tự công khai |
| Package Internal mà không thấy repo nguồn | User không có quyền repo liên kết | Hành vi giới hạn metadata dự kiến |
| Không thấy image ngay sau push | UI cập nhật chưa kịp | Kiểm tra push log, thử refresh phù hợp |
| Push tag cũ bị từ chối | Tag khớp immutable rule | Không overwrite; xác minh digest, dùng version mới |
| Tag mới không bị khóa | Rule không khớp hoặc protection = No tags | Dùng Pattern tester, kiểm tra cấu hình workspace |
| `latest` không cập nhật | All tags protected hoặc rule khớp `latest` | Thiết kế lại alias/policy, không vô hiệu hóa bảo vệ vội |
| Rule thay đổi tác động nhiều repo | Cấu hình ở workspace level | Impact assessment, owner review |
| npm install không thấy version | Sai registry URL/scope, thiếu quyền hoặc version đã xóa | Kiểm tra config, provenance và retention |
| Xóa protected tag bị từ chối | Không phải workspace admin | Dùng quy trình admin, không workaround |
| `docker manifest DELETE` không hoạt động | Registry không hỗ trợ đầy đủ OCI DELETE API/tags APIs | Dùng UI/tính năng chính thức, kiểm tra docs |
| Pipeline push sang package repo khác thất bại | Native credentials chỉ có scope cùng repository | Thiết kế đúng identity/permissions |
| Pipelines báo Successful nhưng package chưa cập nhật | Job không publish, push lỗi bị bỏ qua hoặc metadata trễ | Mở log/pipeline link, đối chiếu digest |
| Xóa repo rồi vẫn có storage charge | Packages có thể lưu tới 30 ngày khi repo bị xóa | Kiểm kê/xóa package trước khi xóa repo nếu được duyệt |
| Consumer pull `latest` thấy nội dung khác | Mutable tag bị dịch chuyển | Pin digest, dùng immutable version tag |
| Một version có hai artifact khác nội dung | Publish/version policy không nhất quán | Dừng promote, điều tra, tạo version mới |

### Quy trình chẩn đoán nhanh

~~~text
Không thể dùng package?
├── Package đã được tạo + publish đúng version?
├── Registry URL / workspace slug / package name đúng?
├── Private hay Internal?
├── Consumer có read scope và quyền liên quan?
└── Version/tag còn tồn tại hay đã bị xóa?

Không thể publish?
├── Producer có write scope + repo Write?
├── Package có gắn đúng repository?
├── Tag đã tồn tại?
│   ├── Có immutable protection? → Không overwrite.
│   └── Không protected? → Kiểm tra release policy trước thay đổi.
└── Pipeline log / OCI client error / storage quota?

Lo ngại release bị đổi?
├── Đối chiếu Git SHA.
├── Đối chiếu pipeline run.
├── Đối chiếu package version/tag và full digest.
└── Kiểm tra immutable rule và deployed digest.
~~~

## 17. Câu hỏi tự kiểm tra

1. Package và repository Git khác nhau về mục đích như thế nào?
2. Git tag `v1.4.0` và container tag `v1.4.0` có tự là cùng một đối tượng không?
3. Container image digest dùng để làm gì?
4. Vì sao nên giữ full Git commit SHA và image digest cùng release record?
5. Private package được ai xem và pull?
6. Internal package có public trên Internet không?
7. Người chỉ có workspace membership và không có repo access có thể làm gì với Internal package?
8. Đổi Private → Internal có cho consumer xem source repo không?
9. Repo Read/Write/Admin khác nhau về quyền package như thế nào?
10. Một consumer chỉ cần `docker pull` nên có quyền token gì?
11. Native `BITBUCKET_PACKAGES_TOKEN` từ Pipelines dùng được với mọi repo trong workspace không?
12. Khi nào nên tăng MAJOR của SemVer?
13. Git tag, npm dist-tag và container tag khác nhau ở đâu?
14. Container tags Bitbucket mặc định mutable hay immutable?
15. Ai được cấu hình immutable tag rules?
16. Immutable protection áp dụng ở cấp repository hay workspace?
17. Có bao nhiêu RE2 rules tối đa và mỗi pattern giới hạn bao nhiêu ký tự theo tài liệu hiện hành?
18. Điều gì xảy ra khi push lần đầu và khi overwrite tag đã protected?
19. Người repo Write có thể xóa protected tag không? Workspace admin có ngoại lệ gì?
20. Tại sao **All tags protected** có thể làm hỏng pipeline push `latest`?
21. Thêm rule mới có thể bảo vệ tag đã publish trước đó không?
22. Immutable container rule có bảo vệ npm version và Git tag không?
23. Xóa version và xóa toàn package khác nhau thế nào?
24. Vì sao không nên xóa version cũ chỉ vì đã có version mới?
25. Cần kiểm tra gì trước khi xóa repository chứa Packages?
26. Một package Internal bị xem bởi quá nhiều người thì đổi lại Private có thu hồi bản đã tải không?
27. Vì sao successful pipeline và immutable tag chưa đủ chứng minh artifact an toàn?
28. Khi `v1.4.0` bị từ chối overwrite, hành động release nào an toàn hơn?

### Gợi ý đáp án chính

- **Câu 2:** Không; Git ref và container tag là hai đối tượng khác nhau.
- **Câu 3:** Pin đúng nội dung image/manifest, không chỉ tên tag.
- **Câu 6:** Không; Internal chỉ mở đọc cho workspace members.
- **Câu 7:** Có thể view/pull/install, không tự có quyền publish hoặc đọc repo nguồn.
- **Câu 11:** Không; native credentials gắn với repository nơi pipeline chạy.
- **Câu 14:** Mặc định mutable.
- **Câu 16:** Workspace-wide đối với Bitbucket Packages container registry.
- **Câu 17:** Tối đa 7 rules, tối đa 100 ký tự/rule.
- **Câu 18:** Push đầu được phép khi đủ quyền; overwrite protected tag bị từ chối.
- **Câu 20:** `latest` không thể trỏ sang digest mới sau lần push đầu.
- **Câu 22:** Không; chỉ container tags của registry Bitbucket.
- **Câu 28:** Xác minh artifact cũ rồi tạo phiên bản mới đã được duyệt thay vì ghi đè.

## 18. Checklist áp dụng cho đội phát hành

- [ ] Workspace có Packages trên Standard/Premium và đã kiểm tra quota/storage/network.
- [ ] Package được tạo đúng loại và liên kết đúng repository.
- [ ] Đã chọn Private/Internal dựa trên phạm vi người được phép tiêu thụ, không nhầm Internal thành Public.
- [ ] Người tiêu thụ có Read, người publish có Write, người quản trị có Admin phù hợp.
- [ ] Chỉ cấp token `read:package:bitbucket` cho consumer; thêm Write khi thật sự cần.
- [ ] Native Pipelines credentials chỉ được dùng theo phạm vi repository được tài liệu hỗ trợ.
- [ ] Versioning policy ghi rõ SemVer/prerelease, package type và release owner.
- [ ] Git tag, package version, container tag và image digest được phân biệt và liên kết bằng provenance.
- [ ] Mọi release có full Git SHA, pipeline URL và artifact digest.
- [ ] Đã chọn tag immutable cho container release chính thức khi được hỗ trợ.
- [ ] Workspace admin duyệt policy No/Some/All tags protected trước khi áp dụng.
- [ ] RE2 rules đã được thử bằng Pattern tester với cả positive/negative cases.
- [ ] Đã đánh giá ảnh hưởng trên toàn workspace, bao gồm `latest`/`nightly`/`prod` aliases.
- [ ] Không giả định immutability áp dụng cho npm, Maven, NuGet, PyPI hoặc Git tags.
- [ ] Không xóa version đang được consumer sử dụng; retention có owner và review.
- [ ] Delete tag/package có phê duyệt, chú ý ngoại lệ workspace admin với protected tags.
- [ ] Đã kiểm tra Packages trước khi xóa repo/workspace và tác động tới storage billing.
- [ ] Source/YAML của pipeline publish đi qua PR/review và merge checks.
- [ ] Không có credential trong Dockerfile, registry config được commit, log hoặc artifact.
- [ ] Nếu publish bị từ chối do immutable tag, không tự nới rule để vượt kiểm soát.
- [ ] Production deployment pin digest hoặc artifact identity bất biến, không chỉ `latest`.
- [ ] Có audit trail cho release, quyền hiển thị và các thay đổi immutable rules.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): điều kiện Standard/Premium, Private/Internal, quyền kế thừa repository và native Pipelines credentials.
- [Atlassian Support — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): tạo container package, `crg.apkg.io`, push/pull, danh sách tags và xóa tag/image.
- [Atlassian Support — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): cấu hình No/All/Some, RE2, giới hạn rules, bảo vệ update/delete và phạm vi workspace.
- [Atlassian Support — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): publish/install, version, dist-tags, permission và visibility.
- [Atlassian Support — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven/Gradle, artifact version và quyền.
- [Atlassian Support — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): Python package upload/install và versioning.
- [Atlassian Support — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): .NET packages, publish/consume và access.
- [Atlassian Support — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/): tạo/so sánh Git tags và annotated tags, khác container tags.
- [Atlassian Support — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): Packages Storage/Network và chi phí/giới hạn.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): quản lý secret trong Pipelines.
- [Atlassian Support — Use Docker images as build environments](https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/): pin Docker image bằng digest và dùng image build tin cậy.
- [Atlassian Blog — Prevent container image overwrites with immutable tags](https://www.atlassian.com/blog/bitbucket/prevent-container-image-overwrites-with-immutable-tags-in-bitbucket-packages): thông báo tính năng immutable tags phát hành tháng 6/2026.

> **Ghi nhớ:** **Private** giới hạn người tiêu thụ theo quyền repo nguồn; **Internal** mở quyền đọc package cho thành viên workspace nhưng không mở source; **immutable container tag** giúp bảo vệ tên phiên bản khỏi bị trỏ sang digest khác sau publish đầu tiên. Luôn giữ riêng các khái niệm Git tag, package version, container tag và image digest, dùng provenance + review + quyền tối thiểu, và chỉ áp dụng các rule bất biến cho registry/định dạng được Bitbucket thực sự hỗ trợ.
