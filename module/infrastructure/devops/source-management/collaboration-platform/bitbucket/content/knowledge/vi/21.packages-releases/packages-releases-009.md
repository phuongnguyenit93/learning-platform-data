# Truy vết package tới pipeline và kiểm tra ảnh hưởng trước khi xóa trong Bitbucket Cloud

Khi một nhóm phát hành thư viện hoặc container image từ Bitbucket Cloud, việc thấy một package tên `orders-api` và tag `v2.4.1` mới chỉ trả lời **“đang lưu gói gì?”**. Để quyết định gói có đáng tin hoặc có thể xóa, nhóm còn phải biết **repository nào sở hữu**, **pipeline nào publish**, **commit/PR nào tạo ra**, **artifact chính xác nào đã được dùng**, **hệ thống nào còn phụ thuộc** và **còn đường rollback hay không**.

Bài thuộc chương **Gói và bản phát hành** của mô-đun **COLLABORATION_BITBUCKET**. Kỹ năng này nối workspace, repository Git, quyền truy cập, branch, pull request, code review và merge checks với Bitbucket Pipelines, runner, webhook và hoạt động phát hành. Trọng tâm là **truy vết provenance của package version rồi đánh giá tác động trước khi xóa**, không phải thực hiện xóa package production.

> **Phạm vi:** **Bitbucket Cloud Packages / package registry**. Atlassian hỗ trợ các loại như container (OCI/Docker), Maven, npm, NuGet và PyPI; hành vi phiên bản, tag và giao diện xóa có thể khác giữa các loại. Tên workspace, repository, build number, version và hash dưới đây đều giả định. Không chạy lệnh publish/xóa trên tài nguyên thật khi chưa được phép và chưa được phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **package**, **package version**, **container image/tag/digest**, **Git tag**, **Pipelines artifact** và **Deployment**.
2. Tìm package ở trang **Packages** cấp workspace, project hoặc repository và xác định repository liên kết.
3. Truy từ **package version** tới **pipeline đã publish** khi dùng **xác thực Pipelines tích hợp** của Bitbucket.
4. Từ pipeline lấy **commit SHA, branch/tag, build number, logs, build status, pull request và thông tin review**.
5. Đối chiếu version/tag với **digest hoặc checksum** để xác minh đúng binary/image, không chỉ đúng nhãn.
6. Phân biệt quyền **Read / Write / Admin**, quyền đọc của package **Internal** và bảo vệ **immutable container tags**.
7. Tự lập **ma trận ảnh hưởng** khi xóa một version/tag so với xóa toàn package.
8. Kiểm tra các bên phụ thuộc: CI, repository khác, deployment, cluster, môi trường chạy, registry cache và kế hoạch rollback.
9. Hiểu vì sao thao tác xóa có thể **vĩnh viễn đối với tên version/tag** nhưng **chưa giải phóng storage ngay**.
10. Viết phiếu đề xuất KEEP / DEPRECATE / DELETE kèm bằng chứng và phương án xử lý, không thực hiện thao tác phá hủy khi chưa duyệt.

## 2. Package Registry là gì, nằm ở đâu?

Bitbucket Cloud Packages cung cấp **registry ở cấp workspace**, trong đó package được **liên kết với từng repository** để kế thừa chính sách quyền. Người dùng có thể xem danh sách Packages từ:

- **Workspace → Packages**: danh sách package trong workspace mà tài khoản có thể xem.
- **Project → Packages**: các package thuộc các repository liên quan đến project.
- **Repository → Packages**: package liên kết trực tiếp với repository đang mở.

Từ danh sách, chọn **tên package**, rồi chọn **version** (hoặc **container tag**) để xem chi tiết tương ứng. Giao diện và các trường cụ thể có thể khác theo loại registry.

### Phân biệt các tài nguyên

| Đối tượng | Ví dụ giả định | Mục đích | Xóa nhầm gây gì? |
| --- | --- | --- | --- |
| **Git repository** | `acme-dev/orders-api` | Mã nguồn, PR, lịch sử Git và Pipelines config. | Không đồng nghĩa xóa package; xóa repository có tác động riêng tới package liên kết. |
| **Git tag** | `v2.4.1` | Tham chiếu tới commit trong Git. | Xóa Git tag không phải thao tác xóa image/package version trong registry. |
| **Pipeline run** | Build `#418`, commit `a1b2c3d` | Lần chạy build/test/publish. | Rerun không tự khôi phục version đã xóa. |
| **Pipeline artifact** | `dist/app.tgz` | Tệp chuyển giữa các steps hoặc tải từ build. | Có thời hạn lưu riêng, không tự là package registry version. |
| **Package** | npm `@acme/order-client` | Tên gói chung, có thể có nhiều versions. | Xóa **toàn package** có thể xóa mọi version. |
| **Package version** | `@acme/order-client@2.4.1` | Một phiên bản có thể được hệ thống khác cài đặt. | Lần cài đặt phiên bản đó sau này sẽ thất bại. |
| **Container image** | `crg.apkg.io/acme-dev/orders-api` | Kho image với nhiều tag/manifests. | Xóa image loại bỏ những tag gắn với image. |
| **Container tag** | `v2.4.1` hoặc `prod` | Nhãn trỏ tới manifest/digest. | Pull theo tag bị hỏng sau khi xóa; tag có thể bị thay đổi nếu không được bảo vệ. |
| **Image digest** | `sha256:...` | Nội dung manifest cụ thể trong registry. | Cần biết tham chiếu và thời gian retention; không nhầm với tag. |
| **Deployment** | Production #510 | Thao tác đưa artifact lên môi trường. | Không tự là bản lưu trữ artifact để rollback. |

**Chốt khái niệm:** “Tôi còn Git tag `v2.4.1`” **không chứng minh** registry vẫn có package version hoặc image tương ứng. “Tôi còn Docker image trong cache của một node” cũng **không chứng minh** người khác vẫn có thể pull image từ registry.

## 3. Mô hình truy vết từ source đến runtime

Một chuỗi cung ứng phần mềm đầy đủ có dạng:

```mermaid
flowchart TD
    A["Jira issue / yêu cầu thay đổi"] --> B["Commit SHA + PR"]
    B --> C["Review + merge checks + kiểm thử"]
    C --> D["Bitbucket Pipelines run"]
    D --> E["Publish qua native Pipelines authentication"]
    E --> F["Bitbucket Packages: package version/tag"]
    F --> G["Package details: link publishing pipeline"]
    D --> H["Build logs + test/scan results"]
    F --> I["Version, digest/checksum, metadata"]
    I --> J["Consumer: CI, app, runtime, deployment"]
    J --> K["Production/Staging và rollback dependencies"]
    G --> L["Đề xuất DELETE hoặc KEEP"]
    H --> L
    K --> L
```

Đường liên kết **package version → pipeline** là chức năng Bitbucket có điều kiện, không phải bằng chứng tự động của **mọi** package được tải lên từ mọi nguồn. Nếu publish bằng máy cá nhân, script tự dùng Atlassian API token hoặc ứng dụng bên ngoài không dùng cơ chế **native Bitbucket Pipelines authentication**, liên kết “Published by pipeline” có thể **không hiện**; khi đó phải dùng provenance do nhóm tự lưu.

### Bốn tầng bằng chứng

1. **Identity:** workspace, package type/name, repository liên kết, version/tag/digest.
2. **Origin:** publisher và lần chạy Pipelines; commit SHA, source ref, PR, build number.
3. **Validation:** test, scan, build status, image/package digest, người đã review và approvals.
4. **Usage:** consumer dependencies, bản triển khai, release notes, runtime hiện tại và rollback plan.

Chỉ khi có đủ tầng phù hợp mới có cơ sở đánh giá **xóa an toàn**.

## 4. Cách tìm và xác minh package cụ thể

**Tình huống giả định:** Người vận hành báo muốn xóa `orders-api:v2.3.0` để tiết kiệm storage. Không nên tìm theo một tên package rồi xóa ngay; cùng tên có thể nằm trong nhiều workspaces hoặc repository.

### Quy trình đọc trên giao diện

1. Xác nhận **workspace** (`acme-dev`) và **repository liên kết** (`orders-api`) từ yêu cầu.
2. Mở **Packages** ở workspace hoặc repository.
3. Lọc/chọn đúng **package type**, ví dụ **Container**; không nhầm với npm package trùng tên.
4. Chọn **package name** rồi mở **versions/tags**.
5. Xác nhận **version/tag chính xác**, ngày publish, kích thước, visibility và các metadata có sẵn.
6. Chọn version/tag để mở **trang chi tiết**; ghi lại link, digest/version identifier và **publishing pipeline link** nếu được hiển thị.
7. Ghi lại **repository UUID** nếu tổ chức cần khóa nhận diện ổn định; không tự suy từ slug.
8. **Chưa chọn Delete**, kể cả khi bạn có quyền Write/Admin.

### Bảng ghi nhận identity

| Trường | Giá trị giả định | Bằng chứng lấy từ |
| --- | --- | --- |
| Workspace | `acme-dev` | URL và Packages workspace. |
| Linked repository | `orders-api` | Package details. |
| Package type | Container | Registry type. |
| Image/package name | `orders-api` | Package list/details. |
| Tag đang xét | `v2.3.0` | Image tags list. |
| Digest | `sha256:8aa...` | Chi tiết image/registry tooling, không tự tạo. |
| Publish time | `2026-10-15T09:20:00Z` | Metadata/log được kiểm chứng. |
| Publishing pipeline | Build `#418` (nếu có) | Liên kết ở trang version/tag. |
| Runtime consumers | Chưa xác minh | Deployment/infra/config inventory. |

**Lưu ý:** URL và digest trong bảng chỉ là ví dụ. Không copy giá trị giả định vào audit thật.

## 5. Truy từ package version đến Bitbucket Pipeline

Atlassian xác nhận: **khi publish package qua Bitbucket Pipelines bằng luồng native Pipelines authentication**, trang package version có thể hiển thị **pipeline đã xuất bản**. Đây là tính năng truy vết tích hợp, không đòi người vận hành tự suy từ tên tag.

### Quy trình từng bước

1. Mở **Packages → package → version/tag**.
2. Tìm **pipeline link / publishing pipeline** trong trang chi tiết nếu có.
3. Mở link đó để tới **Pipelines → pipeline result view**.
4. Ghi **build number**, **pipeline UUID** nếu có, thời gian, actor/trigger, branch hoặc tag.
5. Đối chiếu **commit SHA** trong pipeline với Git commit, PR và review liên quan.
6. Mở **step publish** để xác nhận script và log upload thành công, registry đích và tên version/tag.
7. Mở bước **test/build/scan** của **cùng run/commit**, phân biệt Passed với Skipped/Failed.
8. Xem **artifact digest/checksum** từ registry và đối chiếu bản được dùng cho deployment.
9. Nếu có PR/issue liên quan, mở PR để kiểm tra approvals, discussion, merge checks và issue key.
10. Lưu permalink tới package version, pipeline run, commit/PR và release/deployment record trong phiếu đánh giá.

### Không thấy publishing pipeline link thì sao?

Đây **không phải bằng chứng package bị làm giả hoặc không thuộc Bitbucket**. Có thể:

- Gói được push từ máy phát triển, hệ thống CI khác hoặc script ngoài Bitbucket.
- Pipeline dùng một credential khác thay vì **native Pipelines authentication**.
- Người xem thiếu quyền hiển thị hoặc giao diện/type chưa cung cấp metadata mong đợi.
- Quá trình publish không hoàn thành hoặc metadata chưa xuất hiện; một số registry có độ trễ hiển thị sau push.

**Cách xử lý:** Ghi “**pipeline provenance chưa xác minh**”; truy qua registry push logs, build logs, release manifest, artifact checksum và người phụ trách. Không tự gán commit SHA chỉ từ version `v2.3.0`.

## 6. Xác thực native Pipelines và những giới hạn

Bitbucket Cloud Pipelines cung cấp sẵn hai biến cho package registry:

- `BITBUCKET_PACKAGES_USERNAME`
- `BITBUCKET_PACKAGES_TOKEN`

Theo Atlassian, các credential này **chỉ có quyền đối với packages liên kết cùng repository đang chạy pipeline**. Chúng hữu ích để publish/consume trong pipeline và để Bitbucket có thể ghi nhận **package-version provenance** từ luồng publish tích hợp.

### Không nhầm với các loại token khác

| Loại xác thực | Công dụng | Lưu ý truy vết |
| --- | --- | --- |
| **Native Pipelines package credentials** | Publish/consume package cùng repository. | Atlassian có thể hiển thị link tới publishing pipeline ở version. |
| **Atlassian API token** | Dùng cho package manager ở máy cá nhân/automation theo scopes. | Không mặc định xuất hiện link publishing pipeline. |
| **OAuth/API token cho REST** | Gọi REST endpoints được cấp quyền. | Không tự thay thế cách package manager đăng nhập registry. |
| **Docker credentials hoặc cached login** | Pull/push OCI image theo quyền. | Không đủ để chứng minh image thuộc pipeline cụ thể. |
| **Git SSH key** | Xác thực Git operations. | Không tự cấp quyền package registry. |

Với Atlassian API token dùng cho registry, tài liệu yêu cầu scope như `read:package:bitbucket` để đọc/consume, và thêm `write:package:bitbucket` nếu cần publish. Người dùng còn phải có **repository role phù hợp**.

**Bảo mật:** Không in hai biến package credential, không lưu vào artifact/log, không đưa vào PR hoặc Slack. Dùng các biến đã được Bitbucket cấp trong môi trường Pipelines, không hard-code mật khẩu trong YAML.

## 7. Ví dụ publish container image có truy vết

Ví dụ **minh họa** cho repository sandbox `acme-dev/orders-api`, đã tạo package container liên kết đúng repository, có quyền publish, Dockerfile và Pipelines chạy Docker service. Tên image/tag và scripts cần được nhóm xét duyệt.

```yaml
image: atlassian/default-image:4

pipelines:
  tags:
    'v*':
      - step:
          name: Build and publish OCI image
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - echo "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin
            - IMAGE="crg.apkg.io/${BITBUCKET_WORKSPACE}/orders-api:${BITBUCKET_TAG}"
            - docker build --label "org.opencontainers.image.revision=$BITBUCKET_COMMIT" --tag "$IMAGE" .
            - docker push "$IMAGE"
            - echo "Image published; verify actual digest in registry and logs"
```

**Giải thích:**

1. `'v*'` là **Git tag selector**; chỉ tag phù hợp đã được push mới kích hoạt cấu hình này.
2. Image reference thuộc **workspace** ở registry `crg.apkg.io` và package đã liên kết repository.
3. `--password-stdin` tránh đưa token vào Docker CLI argument/log; đây là biện pháp giảm rò rỉ, không thay thế bảo mật runner và credential.
4. Lệnh build thêm OCI label `org.opencontainers.image.revision` chứa commit SHA để hỗ trợ truy vết.
5. Chỉ khi `docker push` thành công mới có cơ sở tra package tag trong registry. Vẫn phải mở **Package version/tag detail** để kiểm tra pipeline link và digest.
6. Tags container **mutable theo mặc định**; bản sau có thể đẩy lại cùng tag trỏ digest khác nếu không cấu hình bảo vệ.
7. Một pipeline được kích hoạt trên tag **không tự đảm bảo** commit đã qua code review hoặc được phép deploy production.

Để tái lập được package, quy trình thật còn cần **lock dependencies, pin base image, scan vulnerabilities, SBOM, artifact signing/attestation, test và phát hành qua phê duyệt**. Câu lệnh mẫu không tự tạo các bằng chứng đó. Không chạy nếu chưa có quyền và môi trường thử nghiệm.

### Khi xác thực hoặc provenance không như mong đợi

- Nếu `docker login` lỗi: kiểm tra token cấp cho **repository liên kết**, không đăng credential vào log.
- Nếu `docker push` trả permission denied: kiểm tra scope, role Write và package đã được tạo/liên kết.
- Nếu image xuất hiện nhưng không có link pipeline: xác minh thực sự dùng native credentials, xem logs và phiên bản/chi tiết package.
- Nếu Pipeline xanh mà image chưa thấy: kiểm tra registry, workspace slug, tag, publish step/log và độ trễ hiển thị.
- Nếu tag trùng đã tồn tại: kiểm tra immutable rules; đừng tự ghi đè release tag để “sửa nhanh”.

## 8. Tag, version, digest và checksum: cái nào xác định đúng artifact?

Một tên `v2.4.1` có thể tồn tại đồng thời dưới nhiều hệ thống:

```text
Git tag:                 refs/tags/v2.4.1
npm version:             @acme/order-client@2.4.1
OCI container tag:       crg.apkg.io/acme-dev/orders-api:v2.4.1
OCI manifest digest:     sha256:<digest>
Pipeline build number:   #418
Commit SHA:              a1b2c3d...
```

Các giá trị này có **ý nghĩa khác nhau**. Chúng chỉ liên hệ với nhau khi nhóm có cơ chế publish và lưu provenance được xác minh.

### Đánh giá mức độ tin cậy

| Dấu hiệu | Nó chứng minh điều gì? | Còn thiếu gì? |
| --- | --- | --- |
| **Git tag** | Một tham chiếu Git tới commit được gắn tag. | Không tự chứng minh package đã publish hoặc artifact đã build từ commit ấy. |
| **Package version** | Registry có bản với tên version đó ở thời điểm kiểm tra. | Chưa chứng minh origin, integrity hay consumer nào đang dùng. |
| **Container tag** | Tên tag hiện trỏ tới manifest. | Tag có thể chuyển sang digest khác nếu mutable. |
| **Manifest digest / package checksum** | Nhận diện dữ liệu đã băm theo thuật toán tương ứng. | Chưa xác nhận ai publish, build có được review hoặc an toàn không. |
| **Publishing pipeline link** | Liên kết origin automation do Bitbucket ghi nhận theo native auth. | Còn cần kiểm tra tests, commit, push log, digest và quyền. |
| **Signature / attestation** | Có thể chứng thực nguồn hoặc thuộc tính build khi được xác minh. | Phụ thuộc bên ký, policy tin cậy và validation của verifier. |
| **Deployment record** | Có quy trình triển khai ghi nhận bản/commit. | Chưa chứng minh runtime đang pull/đang chạy artifact đó. |

**Ví dụ quan trọng:** Nếu `prod` là tag mutable, một deployment lần trước dùng `prod` có thể chạy digest A, còn lần pull kế tiếp lấy digest B. Khi kiểm tra tác động xóa hoặc rollback, **phải đối chiếu digest** thay vì giả định tag tên `prod` luôn là cùng image.

## 9. Immutable container tags và khả năng xóa

Atlassian cung cấp **immutable tags** cho **Bitbucket Packages container registry**. Workspace admin có thể chọn **không bảo vệ tag**, **bảo vệ tất cả** hoặc **bảo vệ một tập tag theo quy tắc**. Các rule chỉ áp dụng cho container registry, không mặc nhiên bảo vệ Maven, npm, NuGet hoặc PyPI.

Nếu tag khớp chính sách immutable:

- Sau khi push lần đầu, tag **không thể bị ghi đè** bằng digest khác.
- Việc xóa tag bị **chặn đối với người không phải workspace admin**.
- Workspace admin vẫn có thể thực hiện tác vụ theo quyền; đây **không phải** bảo đảm một tag được giữ vĩnh viễn.
- Cấu hình có thể tác động **nhiều images trong cùng workspace**; đổi rule cần đánh giá các workflow hiện hữu.

### Mục đích chính

| Loại tag | Rủi ro nếu mutable | Cách kiểm soát |
| --- | --- | --- |
| `v2.4.1` | Ghi đè bản phát hành đã được xác minh. | Bảo vệ immutable theo quy tắc phát hành. |
| `production` | Người khác push tag mới rồi lần pull sau chạy digest mới. | Cân nhắc immutable hoặc chuyển sang deploy bằng digest/manifest được phê duyệt. |
| `latest` | Luôn có thể trỏ sang nội dung mới theo quy ước. | Không dùng làm bằng chứng artifact bất biến; pin digest cho production. |
| `rc-*` | Candidate thay đổi, khó tái lập kiểm thử. | Chính sách riêng giữa release candidate và final release. |

**Điểm then chốt:** Immutable tag giúp hạn chế **ghi đè/xóa trái chính sách**, nhưng vẫn phải kiểm tra package liên kết, quyền registry, build provenance và deployment retention. Không dựa duy nhất vào immutable để bỏ qua review.

## 10. Quyền xóa: version khác toàn package

Theo tài liệu Atlassian, package registry thừa hưởng quyền repository liên kết.

| Vai trò | Quyền package thông thường | Ranh giới cần nhớ |
| --- | --- | --- |
| **Read** | Đọc/cài/pull package được phép truy cập. | Không đủ để publish hoặc delete. |
| **Write** | Publish package version; có thể **xóa version** hoặc container **tag**. | Không đồng nghĩa quyền xóa toàn package. |
| **Admin** | Tạo package liên kết repository, quản lý và có thể **xóa cả package**. | Xóa toàn package ảnh hưởng tất cả versions/tags. |
| **Workspace admin** | Quản lý quy tắc immutable container tags cấp workspace. | Có thể có quyền đặc biệt khi xóa tag immutable; không bỏ qua change approval. |

Tài liệu riêng cho Maven còn phân biệt **version cụ thể**, **base version** và **toàn package**. Với Maven snapshot, xóa một base version có thể xóa **nhiều snapshot versions** liên quan. Không dùng cùng một thao tác UI cho tất cả loại registry.

### Phạm vi các lệnh xóa

| Tác vụ trong UI | Thực thể bị ảnh hưởng | Hệ quả chính |
| --- | --- | --- |
| **Delete version** (npm/PyPI/NuGet/Maven tương ứng) | Một version được chọn. | Không cài được version đó từ registry nữa. |
| **Delete Maven base version** | Base release/snapshot và versions dưới nó. | Có thể xóa nhiều builds trong nhóm snapshot. |
| **Delete container tag** | Một tag image. | Không pull được **theo tag đó**; dữ liệu/layer có thể còn được tham chiếu bởi tag khác. |
| **Delete container image** | Image và **mọi tag** thuộc nó. | Các consumer pull theo bất kỳ tag nào của image đều bị ảnh hưởng. |
| **Delete package** (registry khác) | Package và **tất cả versions**. | Tác động rộng hơn xóa một version. |
| **Delete Git tag** | Tham chiếu ở Git repository. | Không tự xóa artifact/package khỏi registry. |

Không có lựa chọn “undo” chung được bảo đảm cho thao tác xóa registry. Theo Atlassian, xóa npm/PyPI/Maven package version là **xóa vĩnh viễn từ Bitbucket Cloud**, version đó **không còn được cài đặt**. Với container, xóa tag/image cũng làm việc pull theo tham chiếu bị xóa không còn hoạt động. **Không xem `docker pull` thành công từ cache là bằng chứng có thể phục hồi registry.**

## 11. Vì sao phải kiểm tra ảnh hưởng trước khi xóa?

Package có thể là dependency của nhiều nhánh, ứng dụng, dịch vụ và hệ thống ngoài Bitbucket:

```mermaid
flowchart LR
    P["Package/tag đang cân nhắc xóa"] --> A["Build CI hiện tại"]
    P --> B["Lockfile ở branch hỗ trợ cũ"]
    P --> C["Runtime Production/Staging"]
    P --> D["Rollback / disaster recovery"]
    P --> E["Người dùng SDK nội bộ"]
    P --> F["Jobs định kỳ / IaC / scripts"]
    P --> G["Kho artifact và cache bên ngoài"]
```

Nếu một package version bị xóa:

- **Lần cài đặt mới** trên CI hoặc máy developer có thể thất bại khi dependency bị pin đúng version.
- **Build từ commit cũ** có thể không tái lập, kể cả khi Git history còn nguyên.
- **Scale-up/restart/rollout** ở production có thể cần pull một image không còn tag.
- **Rollback** về một release cũ có thể thất bại vì registry đã xóa package tương ứng.
- Tài nguyên **đang chạy** có thể tiếp tục hoạt động một thời gian nhờ image/dependency đã được cache; điều này **không bảo đảm các lần khởi động lại** sẽ thành công.
- Các consumer không cùng repository nhưng được cấp quyền **Internal** hoặc token Read có thể phụ thuộc package mà đội sở hữu không nhìn thấy ngay.

### Phân tích tác động theo loại

| Loại | Consumer điển hình | Nơi cần kiểm tra |
| --- | --- | --- |
| **npm** | Frontend, Node.js services, CLI packages. | `package.json`, lockfile, registry config, workflows và branches còn hỗ trợ. |
| **PyPI** | Python apps/jobs, notebooks, ML pipelines. | `requirements*.txt`, `pyproject.toml`, lockfile và image build. |
| **Maven** | Java/Kotlin services, plugins, builds. | `pom.xml`, Gradle build files, settings và snapshot policy. |
| **NuGet** | .NET apps, tools, shared libraries. | `.csproj`, `packages.lock.json`, `NuGet.Config` và pipelines. |
| **Container** | Kubernetes/VM/compose, CI job images. | Deployment specs, Helm values, Terraform, image digest, release manifests. |

**Không chỉ kiểm tra default branch.** Bản release đang được bảo trì, nhánh hotfix, workflow khôi phục và các project khác có thể còn pin phiên bản cũ.

## 12. Quy trình đánh giá tác động trước khi xóa

Đây là quy trình **chỉ đọc/thu thập bằng chứng**, trước khi có bất kỳ thao tác Delete nào.

### Bước 1 — Xác định đúng đối tượng

Ghi workspace, package type/name, linked repository, exact version/tag/digest và người yêu cầu xóa. Mở trang chi tiết và copy URL **từ UI**. Không suy đoán theo tên gần giống hoặc tag `latest`.

### Bước 2 — Truy vết origin

Mở publishing pipeline link nếu hiện. Ghi build number, commit SHA, thời gian, người khởi tạo, steps và kết quả test/scan. Nếu thiếu link, thu provenance qua build logs và release metadata; đánh dấu **chưa xác minh** các trường còn thiếu.

### Bước 3 — Kiểm tra package được dùng ở đâu

Đối chiếu deployment history, environment và runtime digest; tìm tham chiếu ở lockfiles, IaC, manifests, CI templates, scheduled jobs, release scripts và **các repository có quyền truy cập**. Với package Internal, tính cả consumer ngoài linked repository.

### Bước 4 — Phân tích đường khôi phục

Xác định **last known good**, các bản release cũ còn phải rollback, retention và kho artifact backup chính thức. Hỏi: “Nếu sau xóa hệ thống cần redeploy bản này, có nguồn artifact được xác minh và được phép sử dụng không?”

### Bước 5 — Kiểm tra phương án thay thế

Nếu version có lỗi bảo mật, đã có version mới được test và có quy trình migrate/rollback chưa? Nếu image chỉ bị gắn tag cũ, xóa tag có làm mất digest duy nhất được consumer dùng không? Có thể **deprecate và cập nhật consumers** trước thay vì xóa ngay không?

### Bước 6 — Xác định quyền, approval và thời điểm

Chỉ người được phân công có Write/Admin phù hợp mới thực hiện theo policy; với immutable tags, kiểm tra workspace admin và change control. Chọn maintenance window nếu rủi ro ảnh hưởng CI/runtime.

### Bước 7 — Quyết định

Ghi một trong:

- **KEEP:** còn consumer hoặc rollback dependency quan trọng; chưa đủ bằng chứng.
- **DEPRECATE / MIGRATE:** có thể giảm sử dụng dần; thông báo và cập nhật consumer trước.
- **DELETE CANDIDATE:** đã chứng minh không còn dependency cần thiết, có approval và bằng chứng khôi phục/retention phù hợp.

### Bước 8 — Kiểm chứng sau thay đổi được duyệt

Nếu một người có quyền **đã thực hiện xóa theo quy trình riêng**, xác minh registry behavior, CI dependency install, pull/deploy ở sandbox, alerts và nhật ký change ticket. Không tự thực hiện xóa chỉ để thử “xem có sao không”.

## 13. Ma trận ra quyết định KEEP / DEPRECATE / DELETE

| Tình huống | Đánh giá | Quyết định đề xuất trước khi duyệt |
| --- | --- | --- |
| Package version là bản đang dùng ở Production. | Rủi ro cao, pull/rollback có thể gãy. | **KEEP**. |
| Gói không còn trong default branch nhưng còn trong maintenance branch. | Dependency vẫn sống. | **KEEP**, lập kế hoạch migrate. |
| Tag container `v1.0` trỏ digest được release rollback chuẩn dùng. | Mất đường khôi phục. | **KEEP** cho đến khi thay thế được xác minh. |
| Version chỉ dùng trong sandbox đã đóng, không còn consumer, có backup và approval. | Rủi ro thấp hơn nhưng vẫn cần xác nhận. | **DELETE CANDIDATE**. |
| Tag `latest` trỏ nhiều digest theo thời gian. | Không thể suy artifact từ tên tag. | **INVESTIGATE**, chốt digest/consumer trước. |
| Container tag immutable đang bảo vệ bản production. | Xóa có thể bị policy chặn; rủi ro bảo vệ release. | **KEEP**; thay đổi cần workspace admin và phê duyệt. |
| Package thuộc repo đã ngừng hoạt động nhưng workspace có Internal consumers. | Có consumer khó nhìn thấy. | **DEPRECATE + inventory**, chưa xóa. |
| Package bị phát hiện chứa mã độc/lộ secret. | Rủi ro bảo mật ưu tiên cao. | **ESCALATE incident**, cô lập/thu hồi theo runbook; không tự ý xóa làm mất bằng chứng. |

Đối với rủi ro bảo mật khẩn cấp, chính sách tổ chức có thể yêu cầu **ngăn phân phối ngay** và xử lý khác lịch thông thường. Bảo toàn bằng chứng, xoay vòng secret và phối hợp security/release manager là phần của quyết định, không phải bỏ qua đánh giá tác động.

## 14. Đặc biệt với container registry: tag, layers và storage

Container registry có **tags trỏ tới manifest**, manifest trỏ tới **blobs/layers**. Nhiều image/tag có thể dùng chung layers. Vì vậy:

1. **Delete tag** gỡ khả năng pull theo tên tag bị xóa.
2. Một **manifest/digest** có thể còn được tham chiếu bởi tag khác; không suy rằng delete tag xóa ngay mọi blob.
3. Bitbucket chạy **garbage collection** để dọn dữ liệu không còn được tham chiếu; dung lượng **không giảm ngay lập tức**.
4. Atlassian ghi container registry **không hỗ trợ đầy đủ mọi OCI API**, bao gồm direct `DELETE` API calls và tags APIs; với nhiệm vụ quản trị hãy dùng các workflow giao diện được hỗ trợ.
5. Xóa **entire image** khác với chỉ xóa **một tag** và cần quyền Admin.

### Minh họa quan hệ tag/digest

```text
orders-api:v2.4.0  ──→ manifest digest A ──→ layers X,Y,Z
orders-api:stable  ──→ manifest digest A ──→ layers X,Y,Z
orders-api:v2.5.0  ──→ manifest digest B ──→ layers X,Y,W
```

Nếu xóa tag `v2.4.0`, `stable` có thể vẫn trỏ digest A, và các layers X/Y/Z có thể vẫn còn tham chiếu. Nhưng một script pull **đúng tên** `orders-api:v2.4.0` sẽ không được đảm bảo thành công.

Đừng đưa ra quyết định xóa chỉ vì số GB trên dashboard chưa giảm ngay sau thao tác; garbage collection và shared layers có độ trễ. Cũng đừng xóa tag đang giữ manifest duy nhất phục vụ rollback để tiết kiệm một lượng storage chưa đo được.

## 15. Ảnh hưởng của việc xóa repository và workspace

Đây là **tác vụ khác xóa package**, nhưng cực kỳ quan trọng khi nhóm dọn dự án:

- **Xóa repository**: tất cả package **liên kết với repository** trở nên không truy cập được. Atlassian ghi dữ liệu package có thể còn trong hệ thống **tối đa 30 ngày**, đồng thời tổ chức có thể **vẫn bị tính storage** và không thể tái sử dụng các image names trong thời gian này.
- **Xóa workspace**: các package trong workspace không truy cập được, có thể còn trong hệ thống **tối đa 30 ngày**; tài liệu nêu không tính phí storage cho giai đoạn này.

**Tối đa 30 ngày không phải cam kết khôi phục dữ liệu.** Không lập kế hoạch backup dựa trên giả định có thể lấy lại package vừa bị xóa, và không coi việc repository bị xóa là cách giải phóng registry ngay lập tức. Khi có kế hoạch xóa repository/workspace, phải **inventory packages trước** và trao đổi với quản trị viên về billing, retention và các consumer.

## 16. Checklist bằng chứng và phiếu yêu cầu xóa

### Mẫu phiếu chỉ để đề xuất

```text
Change ticket:
Requested by:
Business owner:
Workspace:
Linked repository (+ UUID nếu cần):
Registry type:
Package name:
Version / base-version / tag:
Digest / checksum (nếu áp dụng):
Package details URL:
Publishing pipeline URL:
Pipeline build number / pipeline UUID:
Commit SHA / Git tag / PR:
Test / scan / approvals:
Current consumers:
  - CI / lockfiles:
  - Staging / Production:
  - Runtime digest / deployment:
  - Maintenance / rollback:
  - External or Internal access:
Alternative version and migration plan:
Backup / recovery provenance:
Delete scope proposed:
Required permissions and approvers:
Risk rating:
Decision: KEEP / DEPRECATE / DELETE CANDIDATE
Verification plan:
Rollback / incident plan:
Date of review:
```

Nếu không có trường nào, ghi **“chưa xác minh”**. Không tự điền tên người phê duyệt, commit, pipeline link hoặc digest bằng suy đoán.

### Mẫu ghi nhận kiểm tra nguồn gốc

| Bằng chứng | Nguồn | Kết quả / link |
| --- | --- | --- |
| Package/version/tag chính xác | Packages details | ... |
| Repository liên kết | Package details + repo UI | ... |
| Pipeline publish | Version details nếu native auth | ... |
| Build/commit/ref | Pipeline result | ... |
| Test và security checks | Pipeline steps/Code Insights | ... |
| Artifact digest/checksum | Registry/manifest đã xác minh | ... |
| Deployment hiện hành | Deployments dashboard + runtime | ... |
| Consumer khác | Repo owners, dependency manifests, inventory | ... |
| Quyền và approval | Repository/workspace settings + change ticket | ... |

## 17. Khắc phục tình huống truy vết/xóa không rõ ràng

| Triệu chứng | Nguyên nhân khả dĩ | Điều cần làm |
| --- | --- | --- |
| Không thấy package trên repository Packages. | Package liên kết repository khác, quyền thiếu hoặc publish chưa thành công. | Mở đúng workspace/project, kiểm tra linked repo và quyền. |
| Version có package nhưng không có pipeline link. | Không dùng native Pipelines authentication hoặc metadata chưa khả dụng. | Xem publish logs, provenance tự lưu; ghi chưa xác minh. |
| Pipeline success nhưng không thấy tag/image. | Script không publish thực, sai registry/workspace hoặc lag hiển thị. | Xem step log, package name, registry và digest. |
| Container tag `v2.4.1` khác digest hôm trước. | Tag mutable và bị ghi đè. | So sánh digest, pipeline push events và chính sách immutable. |
| Người Write không xóa được cả package. | Toàn package cần Admin. | Xin duyệt đúng vai trò; không leo quyền. |
| Người Write không xóa được immutable tag. | Rule workspace bảo vệ tag. | Xem immutable policy và workspace admin; không tìm cách bypass. |
| Xóa tag rồi storage vẫn cao. | Shared layers/GC chưa xử lý xong. | Kiểm tra policy và chờ cơ chế GC theo tài liệu; không xóa bừa tag khác. |
| CI cũ không cài được version đã xóa. | Version không còn ở registry. | Đối chiếu lockfile/version, thông báo owner, khôi phục từ bản được xác minh nếu runbook cho phép. |
| Deployment hiện hành vẫn chạy sau xóa image tag. | Image đã được tải/cached. | Đánh giá lần restart/scale/pull mới, không kết luận xóa an toàn. |
| Gói Internal được dùng bởi team không có quyền repo. | Internal mở quyền đọc cho thành viên workspace. | Bổ sung dependency inventory xuyên team/workspace. |
| Xóa repository nhưng vẫn bị tính storage. | Retention tối đa 30 ngày theo chính sách repo deletion. | Kiểm tra inventory/billing và hướng dẫn Atlassian. |
| Không còn pipeline logs cũ. | Retention/quyền hoặc pipeline dữ liệu thiếu. | Tra release manifest, checksum, SBOM, external CI evidence; không bịa provenance. |

## 18. Thực hành tình huống

**Bối cảnh sandbox:** Workspace `acme-dev`, linked repository `orders-api`, container registry có các image tags giả định:

| Tag | Digest | Publishing pipeline | Consumer hiện tại |
| --- | --- | --- | --- |
| `v2.4.0` | `sha256:aaa...` | Build #401, commit `c111111` | Production rollback target |
| `v2.4.1` | `sha256:bbb...` | Build #418, commit `c222222` | Production hiện hành |
| `stable` | `sha256:bbb...` | Có thể trỏ từ pipeline khác | Deploy script ở nhánh release |
| `v2.5.0-rc1` | `sha256:ccc...` | Build #432, commit `c333333` | Sandbox QA |

Tổ chức muốn xóa hai tags `v2.4.0` và `v2.5.0-rc1` để giảm storage.

### Phần A — Truy vết

1. Với `v2.4.0`, hãy mở version/tag details và ghi link pipeline #401, commit, PR và bước test (nếu có thật).
2. Dùng history/manifest để xác minh nó có còn là **rollback target** ở Production không.
3. Với `v2.5.0-rc1`, kiểm tra tất cả consumer sandbox/CI/QA, lịch phát hành và quyền Internal.
4. Với `stable`, xác định nó trỏ **digest nào tại thời điểm kiểm tra**, không chỉ ghi tên tag.
5. Xác định quyền của người yêu cầu: Read, Write, repo Admin hay workspace Admin.

### Phần B — Quyết định

- **`v2.4.0`:** nên **KEEP** cho đến khi Production có một rollback target khác đã được xác minh. Việc nó cũ hơn không đủ để xóa.
- **`v2.5.0-rc1`:** có thể trở thành **DELETE CANDIDATE** nếu QA/CI xác nhận không dùng nữa, có backup/retention và approval; chưa đủ dữ kiện để thực hiện xóa ngay.
- **`stable`:** không nên xóa/chỉnh tag trước khi kiểm tra dependency của các deploy scripts và immutable policy.

### Phần C — Xử lý tình huống biến thể

1. Nếu `v2.4.0` đã được xóa nhưng node Production vẫn chạy, có nên ghi “không ảnh hưởng”? Vì sao?
2. Nếu `stable` là immutable tag, ai có quyền thay đổi quy tắc và quyền xóa theo tài liệu?
3. Nếu một package version Maven có nhiều snapshot builds, xóa **base version** ảnh hưởng ra sao?
4. Nếu image tag deletion không giảm storage ngay, có nên xóa tiếp cả image?
5. Nếu version publish từ máy cá nhân không có pipeline link, cần bằng chứng thay thế gì?
6. Nếu pipeline #418 là Successful nhưng scan step bị bỏ qua, có đủ cơ sở nói package an toàn không?
7. Nếu người Read có thể dùng gói Internal dù không được xem repo liên kết, điều đó ảnh hưởng inventory thế nào?

**Gợi ý:** (1) cache không bảo đảm lần pull tiếp theo; (2) workspace admin quản lý rule và quyền đặc biệt với immutable tag, vẫn cần approval; (3) có thể xóa tất cả snapshot versions thuộc base version; (4) không, xem GC và shared layers; (5) registry logs/release manifest/commit/digest; (6) không; (7) cần hỏi các consumer ngoài repo.

## 19. Checklist trước khi phê duyệt xóa

- [ ] Đã xác minh đúng workspace, package type/name và linked repository.
- [ ] Đã chọn **đúng version/base version/tag/image**, không nhầm thao tác Delete.
- [ ] Đã có package version URL và pipeline link nếu native authentication hiển thị.
- [ ] Đã đối chiếu build number, commit SHA, Git tag, PR và kết quả tests/scan.
- [ ] Đã kiểm tra digest/checksum thực tế và khả năng tag mutable.
- [ ] Đã inventory các consumers ở CI, lockfile, IaC, deployment và runtime.
- [ ] Đã kiểm tra các nhánh maintenance/hotfix và package Internal consumers.
- [ ] Đã giữ lại đường rollback, last-known-good và artifact phục hồi được xác minh.
- [ ] Đã kiểm tra immutable tag policy và quyền Write/Admin/workspace Admin.
- [ ] Đã nhận được owner approval và xác định change window/verification plan.
- [ ] Đã cân nhắc **DEPRECATE/MIGRATE** thay cho DELETE ngay.
- [ ] Đã hiểu rằng xóa version là vĩnh viễn và pull/install sau đó có thể fail.
- [ ] Đã hiểu container tag deletion **không giải phóng storage ngay**.
- [ ] Đã phân biệt xóa package với xóa repository/workspace và retention 30 ngày.
- [ ] Không công khai token/log nhạy cảm hoặc xóa bằng lệnh không được hỗ trợ.
- [ ] Phiếu thay đổi ghi rõ KEEP / DEPRECATE / DELETE CANDIDATE và bằng chứng.

## 20. Tài liệu Atlassian chính thức

- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): package registry, repository permissions, Internal access, native Pipelines credentials và liên kết provenance.
- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): tag/image, package UI, quyền xóa, giới hạn API và garbage collection.
- [Atlassian — Set up and use immutable tags](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): bảo vệ tag khỏi overwrite/delete và quyền workspace admin.
- [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/): xem version và khác biệt xóa npm version / package.
- [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/): xem/xóa Python package và versions.
- [Atlassian — Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/): Maven release, snapshot/base version và hậu quả xóa.
- [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/): publish/consume và thao tác phiên bản NuGet.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): pipeline result, commit, step logs và trạng thái.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): lịch sử deploy và liên kết phiên bản lên môi trường.

## Tổng kết

Để **truy vết package tới pipeline**, hãy bắt đầu từ **Packages → package → version/tag**, xác minh linked repository và mở **publishing pipeline link** khi package được publish bằng native Bitbucket Pipelines authentication. Từ đó đối chiếu **build number, commit SHA, PR/review, test/scan và digest/checksum**. Trước khi xóa, luôn điều tra **consumer hiện hành, môi trường Production/Staging, nhánh bảo trì và đường rollback**, đồng thời phân biệt xóa **một version/tag** với xóa **toàn package/image**. Xóa có thể khiến những lần cài đặt/pull sau thất bại và không tự giải phóng storage ngay; vì vậy chỉ đề xuất **DELETE** khi đã có bằng chứng, quyền, approval và kế hoạch xác minh. Màu xanh của pipeline hoặc tên tag cũ **không đủ** để khẳng định một package an toàn để xóa.
