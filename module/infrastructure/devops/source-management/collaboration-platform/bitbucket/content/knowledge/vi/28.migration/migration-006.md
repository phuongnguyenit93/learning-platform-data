# Di chuyển LFS, wiki, tệp phân phối và dữ liệu package theo công cụ

> **Chương:** Di chuyển  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã, phát hành theo nhóm.  
> **Phạm vi:** Di chuyển các nhóm dữ liệu thường không nằm trọn trong luồng chuyển repository chính: Git Large File Storage (LFS), wiki, tệp phân phối (Downloads/build artifacts) và package registry. Bài học phân biệt hai tuyến chính: Bitbucket Data Center sang Data Center và Data Center sang Bitbucket Cloud. Ví dụ lệnh dùng placeholder; thay bằng URL, workspace, project, repository và token đã được phê duyệt. Nội dung đối chiếu tài liệu Atlassian ngày **15/12/2026**.

Một nhóm phát triển chuẩn bị chuyển Bitbucket Data Center sang một instance Data Center mới hoặc Bitbucket Cloud. Repository Git đã có kế hoạch di chuyển, nhưng vẫn còn nhiều dữ liệu ngoài Git: file thiết kế lớn được theo dõi bằng LFS, wiki chứa hướng dẫn triển khai, bộ cài đặt nằm trong Downloads, image container và package Maven/npm được lưu ở registry.

Nếu chỉ chuyển Git commits và branches, người dùng có thể nhìn thấy repository ở đích nhưng không tải được file LFS; wiki bị mất; link tải bản phát hành trả về 404; pipeline vẫn trỏ tới registry cũ. Đây là lỗi thường gặp khi xem tất cả tài sản phát triển như thể chúng đều nằm trong một Git repository.

**Nguyên tắc cốt lõi:** Không có một thao tác “copy repository” nào bảo đảm chuyển mọi dữ liệu Bitbucket. Hãy lập inventory theo loại dữ liệu, chọn đúng công cụ cho từng loại, giữ manifest/checksum, chuyển theo thứ tự và xác minh từ góc nhìn của người tiêu dùng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt Git objects, Git LFS objects, wiki, pull request attachments, Downloads và package artifacts.
2. Chọn đúng công cụ theo tuyến Data Center-to-Data Center hoặc Data Center-to-Cloud.
3. Giải thích vì sao Data Center Migration tool và Bitbucket Cloud Migration Assistant không tự chuyển toàn bộ LFS, wiki, downloads và package registry.
4. Dùng `git lfs fetch --all` và `git lfs push --all` để chuyển LFS objects.
5. Clone và đẩy wiki như một Git repository độc lập.
6. Dùng Bitbucket Cloud REST API 2.0 để liệt kê, tải và upload Downloads.
7. Phân biệt Downloads lâu dài với pipeline artifacts có thời hạn lưu trữ.
8. Chọn công cụ/package manager phù hợp cho container, Maven, npm, NuGet và PyPI.
9. Bảo vệ token, package visibility, checksum, signatures và provenance.
10. Lập kế hoạch freeze, cutover, kiểm tra và rollback.
11. Điều tra lỗi thường gặp như LFS pointer không tải được, wiki 403, Downloads trùng tên hoặc package publish thất bại.
12. Hoàn thành một bài lab di chuyển các tài sản ngoài Git và lập biên bản nghiệm thu.

## 2. Nhận diện đúng loại dữ liệu

Các thành phần sau có thể xuất hiện cạnh một repository nhưng được lưu trữ và quản lý khác nhau:

| Loại dữ liệu | Ví dụ | Nơi lưu/đặc điểm | Công cụ thường dùng |
| --- | --- | --- | --- |
| Git repository | Source code, commits, branches, tags | Git object database | Data Center Migration tool, BCMA, Git |
| Git LFS | Video, model, file thiết kế, binary lớn | LFS object store; Git chỉ lưu pointer | Git LFS client |
| Wiki | Hướng dẫn dự án, runbook, sơ đồ | Một Git repository riêng | `git clone`, `git push` |
| Pull request attachment | Ảnh, log, file đính kèm trong PR | Attachment storage và metadata | Migration tool theo tuyến; kiểm tra riêng |
| Downloads | Bộ cài, checksum, file phát hành tải trực tiếp | Repository Downloads của Bitbucket Cloud | REST API 2.0, `curl` |
| Build artifacts | File tạo ra trong Jenkins, Bamboo hoặc Pipelines | CI artifact storage; có thể có retention | API/export của CI, `curl`, storage CLI |
| Package | Maven artifact, npm package, wheel, NuGet, container image | Package registry | Maven/npm/NuGet/twine/Docker hoặc công cụ registry |
| Pipeline artifact | File chia sẻ giữa các step của một pipeline | Vùng lưu trữ tạm của pipeline | Pipeline artifact mechanism |

**Không đồng nhất các khái niệm:**

- LFS pointer là một file văn bản nhỏ được commit vào Git; binary LFS tương ứng nằm ở LFS store.
- Wiki là repository riêng, không phải thư mục `wiki/` trong source repository.
- Downloads là file phân phối được upload riêng; không phải file trong commit hay file archive được tạo từ source.
- Pipeline artifacts thường phục vụ trao đổi giữa các step và có thời hạn lưu trữ; không nên xem là kho lưu release lâu dài.
- Package có định danh và phiên bản, thường kèm metadata, manifest, checksum, signature và quyền truy cập riêng.

## 3. Chọn đúng tuyến migration và công cụ

### 3.1. Data Center sang Data Center

Dùng **Data Center Migration** để export/import project và repository qua REST API. Công cụ có thể chuyển Git data, pull request metadata, comments và attachment history theo phạm vi được hỗ trợ. Tuy nhiên:

- Git LFS objects phải chuyển riêng.
- Wiki phải được xử lý như repository riêng.
- Dữ liệu của Marketplace apps không tự được chuyển.
- Webhooks, access keys, tokens, branch permissions, merge checks và một số thiết lập khác cần lập kế hoạch riêng.
- Attachment được tham chiếu từ một repository khác có thể không được import đúng.

LFS setting có thể được giữ ở repository đích, nhưng điều đó **không có nghĩa LFS binary objects đã được chuyển**.

### 3.2. Data Center sang Bitbucket Cloud

**Bitbucket Cloud Migration Assistant (BCMA)** là phương pháp Atlassian khuyến nghị để chuyển repositories và pull requests từ Bitbucket Server/Data Center sang Cloud.

BCMA hỗ trợ chọn project/repository, chạy pre-migration checks và xem warnings/errors. Tuy nhiên, không nên coi BCMA là công cụ đồng bộ mọi loại tài sản:

- Git LFS objects cần chuyển thủ công sau migration.
- Wiki không được BCMA chuyển như dữ liệu repository thông thường.
- Wiki và Issue Tracker tích hợp không được hỗ trợ trong workspace do `admin.atlassian.com` quản lý; các tính năng này sẽ bị vô hiệu hóa ở workspace đích thuộc loại đó.
- Pull request attachments và activity feed không nằm trong danh sách dữ liệu được chuyển.
- Repository Downloads và package registry cũng không được liệt kê trong danh sách dữ liệu BCMA chuyển; lập bước export/upload riêng cho các tài sản này.
- Marketplace app data không tự chuyển.
- Repository settings, branch restrictions, webhooks và các dữ liệu khác cần kiểm tra theo pre-migration report hiện hành.

Dùng **pre-migration report** của BCMA làm nguồn kiểm tra cuối cùng. Giới hạn kích thước repository, loại dữ liệu và khả năng migration có thể thay đổi theo phiên bản; không dựa vào một con số cũ được sao chép từ runbook.

### 3.3. Chọn công cụ theo tài sản

| Tài sản | Data Center → Data Center | Data Center → Cloud |
| --- | --- | --- |
| Git history/PR | Data Center Migration REST API | BCMA |
| LFS objects | Git LFS client | Git LFS client sau BCMA |
| Wiki | Clone/push wiki repository | Clone/push nếu workspace đích hỗ trợ wiki; nếu không, chuyển sang docs repository/Confluence |
| PR attachments | Kiểm tra phạm vi Data Center Migration | Chuẩn bị phương án ngoài BCMA |
| Downloads | Xác định nơi file thực sự được lưu | Upload bằng Downloads REST API hoặc kho phân phối khác |
| CI build artifacts | Dùng API/export của CI artifact store | Dùng API/export của CI artifact store rồi upload tới đích |
| Package registry | Registry vendor API/replication hoặc package client | Package manager/registry-specific client |
| Marketplace app data | Công cụ riêng của app/vendor | Công cụ riêng của app/vendor |

Không chạy một lệnh `git push --mirror` để thay thế mọi bước trên. Lệnh đó chỉ tác động Git refs; nó không chuyển LFS binary, wiki, Downloads, package metadata hay CI artifacts.

## 4. Inventory trước khi di chuyển

Inventory là tài liệu đối chiếu giữa nguồn và đích. Hãy thu thập thông tin trước khi chọn công cụ.

### 4.1. Repository và Git LFS

Với mỗi repository, ghi lại:

- Project key, repository slug, clone URL và repository owner.
- Default branch, danh sách branches và tags.
- Repository size, commit count và fork relationship.
- LFS enabled hay không.
- Các LFS paths, số object và tổng dung lượng.
- Branch nào có LFS pointers.
- Submodules và các URL cần cập nhật.
- User/group, permissions, deploy keys và automation account.

Lệnh kiểm tra:

```bash
git lfs ls-files --all --long
git branch -a
git tag --list
git count-objects -vH
```

`git lfs ls-files` giúp nhận diện pointer/file được quản lý bằng LFS. Nó không thay thế bước xác minh object đã tồn tại ở đích.

### 4.2. Wiki

Ghi lại:

- Repository nào bật wiki.
- Clone URL của wiki.
- Số trang, số ảnh/file đính kèm.
- Wiki home page và mục lục.
- Liên kết tương đối, link tới source code, pull request hoặc Jira.
- Người có quyền đọc/ghi wiki.
- Workspace Cloud đích có hỗ trợ wiki hay không.

### 4.3. Downloads và build artifacts

Với mỗi file phân phối:

- Repository/workspace liên quan.
- Tên file, version, kích thước, ngày phát hành.
- SHA-256 hoặc checksum chính thức.
- URL hiện tại được pipeline hoặc người dùng tham chiếu.
- Nơi lưu nguồn: Bitbucket Cloud Downloads, Jenkins, Bamboo, S3, CDN hay hệ thống khác.
- File có phải bản phát hành được ký hay không.
- Có file cùng tên nhưng khác version hay không.

Không mặc định Data Center có cùng khu vực Downloads như Bitbucket Cloud. Với Data Center, các artifact thường đến từ hệ thống CI hoặc kho file bên ngoài; hãy truy ngược link build để tìm nguồn dữ liệu thực tế.

### 4.4. Packages

Lập inventory riêng cho từng registry:

| Trường | Ví dụ |
| --- | --- |
| Registry | Nexus, Artifactory, Docker registry, Bitbucket Packages |
| Package type | Maven, npm, NuGet, PyPI, OCI image |
| Package name | `com.example:billing-api` |
| Version/tag | `2.4.1`, `latest` |
| File/manifest | `.jar`, `.pom`, `.tgz`, `.whl`, `.nupkg`, OCI manifest |
| Digest/checksum | SHA-256, image digest |
| Signature/provenance | `.asc`, SBOM, attestation |
| Consumer | CI pipeline, deployment, developer workstation |
| Permission | Reader, publisher, maintainer |

Ghi nhận cả phiên bản cũ còn được consumer sử dụng. Không chỉ chuyển `latest` hoặc version mới nhất nếu hệ thống vẫn cần cài đặt/rebuild một release cũ.

### 4.5. Tạo manifest kiểm chứng

Ví dụ trên Linux:

```bash
find ./migration-assets -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum > SHA256SUMS
```

Trên Windows PowerShell:

```powershell
Get-ChildItem .\migration-assets -File -Recurse |
  Get-FileHash -Algorithm SHA256
```

Lưu manifest cùng change record. Với container image, lưu cả tag và digest; tag có thể được trỏ sang digest khác trong tương lai.

## 5. Chuẩn bị và bảo vệ dữ liệu nguồn

Trước khi bắt đầu:

1. Xác định migration owner và người duyệt thay đổi.
2. Chọn maintenance/cutover window.
3. Chụp backup hoặc snapshot nguồn theo chính sách.
4. Kiểm tra source và destination có đủ dung lượng.
5. Tạo destination project/repositories/packages trước khi upload.
6. Chuẩn bị service account/token có quyền tối thiểu cần thiết.
7. Xác minh TLS, DNS, firewall và kết nối giữa migration host với cả hai đầu.
8. Chạy thử trên một repository có đủ LFS, wiki, Downloads và package mẫu.
9. Lập manifest và ghi checksum trước migration.
10. Thông báo thời điểm freeze writes.

Không để password/token trong shell history, Git repository, wiki, log CI hoặc file manifest. Dùng secret manager hoặc biến môi trường được bảo vệ. Token migration phải có expiry và scope tối thiểu; thu hồi sau cutover.

## 6. Data Center Migration: export/import project và repository

Phần này áp dụng cho tuyến **Data Center-to-Data Center**. Công cụ migration được điều khiển bằng REST API; xem tài liệu đúng version trước khi chạy.

### 6.1. Preview phạm vi export

Ví dụ chỉ export một project:

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"repositoriesRequest":{"includes":[{"projectKey":"PROJ","slug":"*"}]}}' \
  "$SOURCE_URL/rest/api/1.0/migration/exports/preview" \
  | jq .
```

Dùng `.netrc` hoặc cơ chế credential an toàn cho Basic authentication. Không đặt mật khẩu trực tiếp trong command line.

Preview giúp xác định repositories sẽ được đưa vào export. Nếu chọn một repository thuộc fork hierarchy, các repository trong hierarchy có thể được đưa vào phạm vi export; hãy xem kết quả preview trước khi thực hiện.

### 6.2. Thực hiện export

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"repositoriesRequest":{"includes":[{"projectKey":"PROJ","slug":"*"}]}}' \
  "$SOURCE_URL/rest/api/1.0/migration/exports" \
  | jq .
```

Response trả về job ID. Theo dõi trạng thái:

```bash
curl -u "$BB_ADMIN" -sS -n \
  "$SOURCE_URL/rest/api/1.0/migration/exports/$JOB_ID" \
  | jq .
```

Đọc warnings/errors:

```bash
curl -u "$BB_ADMIN" -sS -n \
  "$SOURCE_URL/rest/api/1.0/migration/exports/$JOB_ID/messages" \
  | jq .
```

Chỉ tiếp tục khi job hoàn tất và archive dùng được. Archive export thường được đặt trong:

```text
$BITBUCKET_SHARED_HOME/data/migration/export/
```

### 6.3. Chuyển archive sang target và import

Copy archive tới:

```text
$BITBUCKET_HOME/shared/data/migration/import/
```

Sau khi copy, kiểm tra checksum archive ở nguồn và đích. Ví dụ:

```bash
md5sum Bitbucket_export_JOB.tar
```

MD5 ở đây chỉ dùng để phát hiện lỗi copy theo hướng dẫn migration; dùng SHA-256 cho manifest bảo vệ tính toàn vẹn dài hạn.

Khởi chạy import trên target:

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"archivePath":"Bitbucket_export_JOB.tar"}' \
  "$TARGET_URL/rest/api/1.0/migration/imports" \
  | jq .
```

Theo dõi job và messages tương tự export. Kiểm tra `COMPLETED`/`completed`, warnings và errors; không mở traffic chỉ dựa trên việc import API đã trả về job ID.

### 6.4. Các điều kiện quan trọng

- Source và target nên được kết nối cùng user directory theo hướng dẫn Atlassian.
- Permission được đối chiếu theo username; username trùng nhưng thuộc hai danh tính khác nhau có thể dẫn đến cấp quyền sai.
- Marketplace app data không tự chuyển.
- Git LFS objects phải chuyển riêng.
- Một số thiết lập như webhooks, merge checks, branch permissions, access keys và tokens cần tái tạo.
- Attachment tham chiếu chéo repository có thể không được import đầy đủ.

**Không dùng quy trình Data Center Migration cho Bitbucket Cloud.** Tuyến Cloud dùng BCMA hoặc quy trình Git/API phù hợp.

## 7. Di chuyển Git LFS objects

### 7.1. Hiểu dữ liệu LFS

Khi một file được thêm bằng Git LFS:

1. Git commit chứa một pointer file.
2. Pointer ghi OID (thường là SHA-256) và kích thước file.
3. Binary thực tế nằm trong LFS object storage.
4. Clone thông thường có thể lấy pointer nhưng không lấy được binary nếu LFS object store ở đích chưa có dữ liệu.

Vì vậy, nhìn thấy file trong source tree chưa chứng minh migration LFS thành công.

### 7.2. Quyền cần có

Migration host cần:

- Read access tới từng source repository.
- Write access tới repository tương ứng ở target.
- Git và Git LFS client đã cài.
- Network access tới cả source và target.
- Dung lượng local đủ cho full clone và LFS objects.

### 7.3. Chuyển LFS giữa hai Data Center instances

Dùng full clone để giữ toàn bộ history:

```bash
git clone "$SOURCE_REPO_URL" repo-lfs
cd repo-lfs

git lfs install --local
git lfs fetch --all origin

git remote add target "$TARGET_REPO_URL"
git lfs push --all target
```

Data Center Migration tool xử lý Git repository và metadata theo phạm vi được hỗ trợ; các LFS binaries được fetch và push riêng. Không xóa source clone cho tới khi đã kiểm tra target.

### 7.4. Chuyển LFS sau BCMA

BCMA chuyển Git history/refs theo phạm vi được hỗ trợ nhưng không chuyển LFS objects. Sau khi repository xuất hiện ở Cloud:

1. Clone source repository hoặc dùng dedicated clone đã có đủ history.
2. Fetch toàn bộ LFS objects.
3. Thêm remote tới repository đích.
4. Push LFS objects tới đích.
5. Kiểm tra checkout và tải file trên target.

Ví dụ:

```bash
git clone --mirror "$SOURCE_REPO_URL" repo-mirror.git
cd repo-mirror.git

git lfs install --local
git lfs fetch --all origin

git remote add target "$TARGET_REPO_URL"
git lfs push --all target
```

Nếu `target` đã có Git refs do BCMA tạo, chỉ đẩy LFS objects. Không chạy `git push --mirror target` để ghi đè refs đã được BCMA migrate.

### 7.5. Branch nào có LFS?

Không chỉ kiểm tra default branch. Một repository có thể lưu LFS objects ở release branch, feature branch hoặc tag cũ.

- Dùng full clone nếu cần toàn bộ lịch sử.
- `git lfs fetch --all` để tải objects theo các refs có trong clone.
- Đối chiếu branch/tag inventory trước và sau migration.
- Checkout từng branch quan trọng và kiểm tra file LFS có thể tải từ target.
- Nếu chỉ dùng shallow clone, phải ghi rõ lịch sử cũ nào không được chuyển.

Một số hướng dẫn migration mô tả chỉ chuyển LFS files từ main branch trong luồng được hỗ trợ; vì vậy phải kiểm tra các branch khác và dùng quy trình thủ công khi cần đủ objects.

### 7.6. Xác minh LFS

Trên migration clone:

```bash
git lfs ls-files --all --long
git lfs fsck
```

Trên target, clone/fetch repository bằng một client sạch và thử checkout các branch quan trọng:

```bash
git clone "$TARGET_REPO_URL" target-check
cd target-check

git lfs pull
git checkout release/2.x
git lfs pull
```

So sánh:

- Danh sách pointer/OID.
- Kích thước file.
- SHA-256 của binary mẫu hoặc toàn bộ file quan trọng.
- Số file có thể tải trên từng branch.
- Log LFS server nếu client nhận 404/403.

### 7.7. Lưu ý riêng với Bitbucket Cloud

Bitbucket Cloud có giới hạn storage theo plan đối với LFS; kiểm tra quota hiện tại trước khi di chuyển. Không dùng tính năng Transfer repository cho repository có LFS khi tài liệu hiện hành cảnh báo thao tác transfer có thể làm pointer mất quyền truy cập tới LFS store. Nếu phải chuyển theo cách thủ công, tạo repository đích mới, push Git data và LFS objects, sau đó tái cấu hình quyền/người dùng và kiểm tra metadata vì phương án clone/push không mang theo toàn bộ PR/settings.

## 8. Di chuyển wiki như một Git repository riêng

### 8.1. Vì sao wiki cần bước riêng?

Wiki của Bitbucket được lưu như một repository độc lập. Nội dung trang, lịch sử và file ảnh có thể được clone/push bằng Git. Wiki không đồng nghĩa với source repository; export project/repository không nên được xem là bằng chứng wiki đã được chuyển.

### 8.2. Lấy clone URL

- Ở Data Center, mở Wiki của repository và dùng URL clone mà Bitbucket hiển thị.
- Ở Bitbucket Cloud, wiki có clone URL riêng; tài liệu Cloud minh họa URL dạng `https://bitbucket.org/<workspace>/<repository>/wiki`.
- Không tự đoán URL nếu instance dùng context path hoặc cấu hình SSH/HTTPS tùy chỉnh.

### 8.3. Clone và push wiki

Ví dụ target là một wiki trống:

```bash
git clone --mirror "$SOURCE_WIKI_URL" wiki.git

git -C wiki.git fsck --full

git -C wiki.git push --mirror "$TARGET_WIKI_URL"
```

`--mirror` giữ refs/history của wiki nhưng có thể xóa hoặc thay refs trên remote đích. Chỉ dùng với wiki mới/trống đã được phê duyệt. Nếu target đã có nội dung, dừng và chọn quy trình merge/reconcile thay vì ghi đè.

### 8.4. Workspace Cloud do tổ chức quản lý

Bitbucket Cloud wiki và Issue Tracker tích hợp không được hỗ trợ trong workspace do `admin.atlassian.com` quản lý; BCMA sẽ vô hiệu hóa các tính năng đó ở đích.

Nếu workspace đích thuộc loại này:

- Không cố push wiki vào một endpoint wiki không được hỗ trợ.
- Chọn Confluence hoặc một documentation repository làm nơi lưu trữ.
- Giữ lịch sử bằng Git khi chuyển wiki thành repository tài liệu.
- Rà soát liên kết tới wiki cũ trong README, source comments, pull requests và pipeline.
- Ghi lại mapping URL cũ → URL mới.

### 8.5. Kiểm tra nội dung wiki

- [ ] Wiki Home hiển thị đúng.
- [ ] Số trang khớp inventory.
- [ ] Lịch sử commit được giữ.
- [ ] Ảnh/file đính kèm hiển thị.
- [ ] Table of contents và navigation hoạt động.
- [ ] Relative links và anchor links không bị hỏng.
- [ ] Link tới source/PR/Jira được cập nhật.
- [ ] Quyền đọc/ghi đúng nhóm.
- [ ] Không có secret hoặc thông tin nhạy cảm bị vô tình công khai.

Wiki có thể dùng cú pháp markup riêng. Nếu chuyển sang Confluence hoặc Markdown repository, phải kiểm tra lại macro, bảng, link và định dạng; Git push thành công không bảo đảm rendering tương đương.

## 9. Di chuyển tệp phân phối trong Downloads

### 9.1. Phân biệt Downloads và CI artifacts

Repository Downloads trên Bitbucket Cloud là nơi upload file riêng gắn với repository, ví dụ installer, release archive, checksum hoặc tài liệu phát hành.

CI build artifacts là output do Jenkins, Bamboo hoặc Bitbucket Pipelines tạo ra. Chúng có thể nằm trong artifact storage của CI, không phải Downloads.

Bitbucket Pipelines step artifacts chủ yếu phục vụ truyền file giữa các step và có thời hạn lưu trữ (tài liệu hiện hành mô tả thời hạn 14 ngày). Không dùng chúng làm kho release lâu dài nếu yêu cầu lưu trữ vượt thời hạn đó.

Trước migration, tìm nơi thực sự lưu file:

- Cloud Downloads → dùng Downloads REST API.
- Jenkins/Bamboo → dùng artifact API hoặc export của CI.
- S3/CDN/object storage → dùng công cụ của storage provider.
- Data Center build links → kiểm tra CI server đang cung cấp artifact.
- PR attachments → xử lý theo giới hạn migration của PR attachment; không coi chúng là Downloads.

### 9.2. Liệt kê Downloads bằng REST API

Bitbucket Cloud REST API 2.0 cung cấp endpoint:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/downloads
```

Ví dụ:

```bash
curl -fsS \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/downloads" \
  | jq .
```

Response có thể được phân trang. Đọc `next` cho tới khi hết trang; không chỉ lấy `values` của trang đầu tiên.

Ghi lại tên file, size, link tải và checksum. Nếu có file cùng tên ở nhiều nguồn, xác định rõ file nào là bản phát hành chính thức.

### 9.3. Tải file từ Downloads

```bash
curl -fsSL \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/downloads/$FILENAME" \
  --output "$DEST_DIR/$FILENAME"
```

API trả redirect tới nội dung file; dùng `-L` để theo redirect. Với filename có khoảng trắng hoặc ký tự đặc biệt, encode URL hoặc dùng link đã được API trả về.

### 9.4. Upload file lên Downloads ở target

```bash
curl -fsS \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  -X POST \
  "https://api.bitbucket.org/2.0/repositories/$TARGET_WORKSPACE/$TARGET_REPO/downloads" \
  -F "files=@$DEST_FILE"
```

Upload sử dụng `multipart/form-data`. Token cần quyền ghi repository phù hợp, ví dụ scope `write:repository:bitbucket`; để liệt kê/tải cần quyền đọc repository như `read:repository:bitbucket`.

**Cảnh báo:** Upload file có cùng tên với artifact đã tồn tại sẽ thay thế file cũ. Không dùng tên chung như `latest.zip` nếu cần giữ nhiều release. Ưu tiên tên có version/build number và checksum manifest.

### 9.5. Upload bằng Bitbucket Pipelines

Có thể dùng `curl` trong pipeline step để upload file phát hành:

```bash
UPLOAD_URL="https://api.bitbucket.org/2.0/repositories/$BITBUCKET_REPO_OWNER/$BITBUCKET_REPO_SLUG/downloads"

curl -fsS \
  --user "$ATLASSIAN_ACCOUNT_EMAIL:$ATLASSIAN_API_TOKEN" \
  -X POST "$UPLOAD_URL" \
  --form "files=@dist/application-2.4.1.zip"
```

Đặt email/token trong secured repository/deployment variables. Không in token bằng `echo`, không ghi vào `bitbucket-pipelines.yml` dưới dạng literal.

### 9.6. Xác minh Downloads

Sau upload:

1. Liệt kê Downloads của target.
2. So sánh tên và số lượng file.
3. So sánh byte size.
4. Tải lại file từ target.
5. Chạy `sha256sum` hoặc `Get-FileHash`.
6. Thử truy cập bằng tài khoản có quyền Read.
7. Cập nhật link trong release notes, README, website và pipeline.
8. Xác minh file không bị ghi đè bởi tên trùng.

Nếu Downloads không phù hợp với dung lượng, băng thông hoặc chính sách phân phối, giữ file ở object storage/CDN hoặc package registry chuyên dụng và chỉ cập nhật link tham chiếu.

## 10. Di chuyển package registry

### 10.1. Packages không phải Git repository

Một package version có thể gồm nhiều file và metadata:

- Package name, namespace, version.
- Manifest hoặc POM/package metadata.
- Binary artifact.
- Checksums và signatures.
- Dependency metadata.
- Distribution tags hoặc container tags.
- Provenance, SBOM và attestation.
- Access policy.

BCMA không phải package registry migration tool. Nếu source dùng Nexus, Artifactory, Docker registry hoặc registry khác, hãy chọn công cụ export/replication của registry đó hoặc publish lại bằng package manager phù hợp.

Nếu tổ chức giữ nguyên registry bên ngoài sau khi chuyển Bitbucket, có thể không cần di chuyển binary package. Khi đó chỉ cần cập nhật credentials, CI variables, webhook và đường dẫn repository nếu có thay đổi.

### 10.2. Bitbucket Cloud Packages

Theo tài liệu hiện hành, Bitbucket Cloud Packages hỗ trợ các loại registry gồm:

- Container images.
- Apache Maven.
- npm.
- NuGet.
- PyPI.

Tính năng Packages yêu cầu plan Standard hoặc Premium. Package được liên kết với repository và kế thừa quyền repository. Package private là mặc định; có thể dùng internal package để workspace members đọc package mà không cần quyền đọc source repository.

Quyền thường được phân theo vai trò repository:

| Quyền repository | Khả năng |
| --- | --- |
| Admin | Tạo package và quản lý/xóa package |
| Write | Publish và quản lý version theo quyền được hỗ trợ |
| Read | Consume/pull/install package |

Trước khi publish:

1. Kiểm tra plan và package type được hỗ trợ.
2. Tạo package ở workspace/repository đích.
3. Chọn Private hoặc Internal đúng policy.
4. Tạo API token với scope tối thiểu cần thiết.
5. Dùng token qua secret manager hoặc secured variables.
6. Cấu hình package manager trỏ đến registry đích.
7. Publish từng version và xác minh install/pull.

API token có thể cần `read:package:bitbucket` và `write:package:bitbucket` tương ứng với thao tác consume và publish. Trong Pipelines, có thể dùng `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN` theo tài liệu của registry.

### 10.3. Container images

Đích Bitbucket Cloud container registry dùng hostname:

```text
crg.apkg.io
```

Ví dụ chuyển một tag:

```bash
docker pull registry-old.example.com/team/api:2.4.1

docker tag \
  registry-old.example.com/team/api:2.4.1 \
  crg.apkg.io/my-workspace/api:2.4.1

docker login crg.apkg.io

docker push crg.apkg.io/my-workspace/api:2.4.1
```

Lặp lại cho từng tag cần giữ. Ghi lại digest trước/sau migration; không chỉ so sánh tên tag.

Với multi-architecture image hoặc OCI artifacts, dùng công cụ registry-aware như `skopeo`/`oras` chỉ sau khi kiểm tra compatibility của nguồn và đích. Tài liệu Bitbucket Cloud ghi nhận container registry chưa hỗ trợ đầy đủ OCI; có giới hạn 32 GB cho mỗi layer và timeout upload 7 phút. Vì vậy, phải thử một image representative trước khi chuyển hàng loạt.

### 10.4. Maven packages

Bitbucket Cloud Maven registry dùng endpoint:

```text
https://maven.apkg.io/<workspace-slug>
```

Tạo Maven package trước, cấu hình credentials trong `settings.xml` và `distributionManagement` trong `pom.xml`, rồi publish:

```bash
mvn deploy
```

Nếu phải chuyển một artifact đã phát hành từ registry cũ, có thể dùng `mvn deploy:deploy-file` cùng POM tương ứng để publish từng GAV/version. Bảo đảm giữ đúng:

- Group ID, artifact ID, version.
- `.pom` và dependency metadata.
- Sources/Javadoc artifacts nếu có.
- Signatures/checksum theo quy trình tổ chức.
- Snapshot metadata nếu vẫn cần snapshot releases.

Không publish lại một binary đã thay đổi dưới cùng tọa độ/version nếu policy yêu cầu immutable releases.

### 10.5. npm packages

Bitbucket Cloud npm registry dùng endpoint:

```text
https://npm.apkg.io/<workspace-slug>/
```

Tạo package đích, cấu hình `.npmrc`/`publishConfig` và xác thực bằng API token. Có thể lấy từng version từ registry nguồn thành tarball rồi publish lên đích:

```bash
npm pack @example/library@2.4.1 --registry="$SOURCE_NPM_REGISTRY"

npm publish example-library-2.4.1.tgz \
  --registry="https://npm.apkg.io/<workspace-slug>/"
```

Tên tarball thực tế phụ thuộc package name/version. Lặp lại cho từng version. Sau đó kiểm tra và tái tạo distribution tags:

```bash
npm dist-tag ls @example/library --registry="$SOURCE_NPM_REGISTRY"

npm dist-tag add @example/library@2.4.1 latest \
  --registry="https://npm.apkg.io/<workspace-slug>/"
```

Cập nhật `.npmrc`, scoped registry và CI secrets. Không commit token đã mã hóa vào repository.

### 10.6. NuGet packages

Bitbucket Cloud NuGet registry hỗ trợ NuGet CLI theo tài liệu hiện hành. Tạo package ở target và cấu hình source trong `nuget.config`, sau đó push file `.nupkg`:

Endpoint registry có dạng `https://nuget.apkg.io/<workspace-slug>/index.json`; dùng đúng URL hiển thị trong hướng dẫn cấu hình NuGet của workspace.

```bash
dotnet nuget push ./Example.Library.2.4.1.nupkg \
  --api-key "$BB_PACKAGES_TOKEN" \
  --source bitbucket
```

Giữ cả `.snupkg` symbol package nếu workflow sử dụng. Kiểm tra version, package metadata, dependency và restore trên một agent không có cache cũ.

### 10.7. PyPI packages

Bitbucket Cloud PyPI registry dùng endpoint:

```text
https://pypi.apkg.io/<workspace-slug>
```

Tạo package trước, cấu hình `.pypirc` với credentials và publish các distribution:

```bash
twine upload --repository bitbucket dist/*
```

Bảo đảm `dist/` có đúng source distribution (`.tar.gz`) và wheel (`.whl`) của từng version. Kiểm tra install trong virtual environment sạch bằng index URL của target; không để pip âm thầm lấy package từ public PyPI khi package private chưa được chuyển.

### 10.8. Kiểm tra package sau migration

- [ ] Package name/namespace đúng.
- [ ] Đủ tất cả version còn được sử dụng.
- [ ] Container tags trỏ tới digest dự kiến.
- [ ] Maven POM và dependency metadata đúng.
- [ ] npm dist-tags được khôi phục.
- [ ] NuGet restore thành công.
- [ ] PyPI install được trong môi trường sạch.
- [ ] Signatures/checksum/provenance được giữ hoặc có kế hoạch tái phát hành.
- [ ] Private/Internal visibility đúng.
- [ ] Consumer có Read; publisher có Write.
- [ ] Pipeline có thể publish/consume bằng token mới.
- [ ] Không còn build/deploy job trỏ tới registry cũ ngoài kế hoạch.

## 11. Cập nhật pipeline và người tiêu dùng

Sau khi dữ liệu đã có ở đích, migration vẫn chưa hoàn tất nếu pipeline và developer workstation tiếp tục truy cập nguồn cũ.

Kiểm tra và cập nhật:

- `bitbucket-pipelines.yml`, Jenkinsfile, Bamboo specs và build scripts.
- Git submodule URLs và clone URLs.
- Git LFS endpoint.
- `.npmrc`, `.yarnrc.yml`, `settings.xml`, `gradle.properties`, `nuget.config`, `.pypirc`, `pip.conf`.
- Docker image names, Helm chart values và Kubernetes manifests.
- Artifact download URLs trong release scripts.
- Repository variables, deployment variables và secured variables.
- Webhooks, access tokens, deploy keys và service accounts.
- README, wiki, runbooks, release notes và link trong pull request templates.

Không xóa source ngay sau khi push xong. Giữ nguồn ở trạng thái read-only trong thời gian xác nhận theo cutover plan; thu hồi credential cũ sau khi đã xác nhận mọi consumer chuyển sang target.

## 12. Quy trình cutover tổng thể

### Giai đoạn A — Chuẩn bị

1. Hoàn thiện inventory và manifest.
2. Phân loại dữ liệu theo bảng ở mục 2.
3. Chọn tuyến Data Center Migration hoặc BCMA.
4. Kiểm tra pre-migration report.
5. Chuẩn bị destination repositories, wiki, Downloads và package registry.
6. Kiểm tra quota/plan, permissions và token scopes.
7. Thử migration một repository đại diện.

### Giai đoạn B — Seed dữ liệu

1. Chuyển Git repository/PR bằng công cụ chính của tuyến.
2. Chuyển LFS objects bằng Git LFS client.
3. Clone/push wiki hoặc chuyển sang hệ thống tài liệu mới.
4. Export/upload Downloads và build artifacts.
5. Republish package versions bằng package-specific clients.
6. Giữ manifest/checksum và migration logs.

### Giai đoạn C — Freeze và catch-up

1. Thông báo freeze writes ở source.
2. Tạm dừng pipeline publish package/release nếu cần.
3. Xác nhận không còn commit/tag hoặc LFS object mới.
4. Chạy lượt chuyển bổ sung cho dữ liệu phát sinh trong thời gian seed.
5. Đối chiếu inventory cuối cùng.

### Giai đoạn D — Kiểm chứng

1. Clone target từ một workstation/agent sạch.
2. Checkout các branch có LFS.
3. Mở wiki, kiểm tra trang và file.
4. Tải Downloads và kiểm tra checksum.
5. Cài package từ target.
6. Chạy build/test/deploy representative.
7. Kiểm tra quyền và visibility.
8. Xem logs, API errors, registry errors và audit events.

### Giai đoạn E — Cutover

1. Cập nhật clone URL, package endpoints và artifact URLs.
2. Bật pipeline publish/consume ở target.
3. Mở quyền người dùng theo nhóm.
4. Giữ source read-only theo thời hạn đã duyệt.
5. Theo dõi lỗi clone, LFS, downloads và package restore.
6. Thu hồi token/keys cũ sau khi hoàn tất.
7. Lưu manifest, checksums, warnings, sign-off và rollback evidence.

## 13. Kiểm chứng tính toàn vẹn và khả năng sử dụng

Migration thành công phải được xác minh ở hai mức:

**Mức lưu trữ:** dữ liệu đã có ở target và khớp manifest/checksum.

**Mức người dùng:** developer, reviewer, build agent và deployment có thể sử dụng dữ liệu bằng credential và URL mới.

| Loại dữ liệu | Kiểm chứng tối thiểu |
| --- | --- |
| Git | Branches, tags, commits và clone/push |
| LFS | Pointer/OID, object count, file hash, checkout nhiều branch |
| Wiki | Page count, commit history, ảnh, TOC, links và permission |
| PR attachments | Mở attachment quan trọng, kiểm tra link chéo repository |
| Downloads | File count, filename, size, checksum, download bằng Read user |
| Container | Tag, manifest/digest, pull từ agent sạch |
| Maven | GAV, POM, dependency resolution và signature |
| npm | Package/version, dist-tags và `npm install` |
| NuGet | Package/version và `dotnet restore` |
| PyPI | Wheel/sdist và install trong virtual environment sạch |
| Pipeline | Build, publish, consume và deploy với token mới |

Không chỉ kiểm tra bằng admin account. Hãy dùng ít nhất một tài khoản Read-only, một publisher và một build agent để xác minh quyền thực tế.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/xử lý |
| --- | --- | --- |
| Repository có pointer nhưng file LFS không tải | LFS objects chưa push | Chạy `git lfs fetch --all` ở source clone và `git lfs push --all` tới target |
| LFS trả 403 | Token/user thiếu quyền | Xác minh read/write trên cả source và target |
| LFS trả 404 | Object chưa có ở target hoặc URL sai | So sánh OID, endpoint và LFS config |
| Chỉ default branch tải được LFS | Branch khác chưa được fetch/push | Kiểm tra từng branch/tag và dùng full clone |
| Wiki clone thành công nhưng target trống | Chưa push wiki repository | Kiểm tra remote và `git push` |
| Wiki push trả 403 | Wiki bị disable hoặc user không có quyền | Kiểm tra loại Cloud workspace và wiki permission |
| Wiki target bị thay đổi ngoài dự kiến | Dùng mirror push vào remote đã có dữ liệu | Dừng, khôi phục backup và chỉ mirror vào target trống |
| Wiki page mở nhưng ảnh hỏng | Asset/link tương đối chưa được chuyển | Kiểm tra file trong wiki repo và link path |
| Downloads API trả 401 | Token sai/hết hạn | Tạo token mới với read/write repository scopes |
| Downloads API trả 403 | Không có quyền repository | Cấp quyền tối thiểu cho migration account |
| Downloads thiếu file | Chỉ đọc trang đầu | Theo `next` để xử lý hết pagination |
| Downloads file bị thay thế | Tên file trùng | Đối chiếu manifest và dùng tên version/build riêng |
| Downloads upload thành công nhưng checksum sai | Upload nhầm file hoặc file bị thay đổi | Tải lại target, so SHA-256 với manifest |
| Pipeline artifact biến mất | Artifact đã hết retention | Chuyển release asset sang Downloads/object storage/package registry |
| Container push timeout | Layer quá lớn hoặc upload vượt timeout | Kiểm tra giới hạn registry, chia nhỏ/lựa chọn registry phù hợp |
| Container tag đúng nhưng digest khác | Manifest/image khác architecture hoặc build | So digest; không dùng tag làm bằng chứng duy nhất |
| Maven dependency không resolve | POM/repository URL/credentials sai | Kiểm tra `settings.xml`, GAV và target registry |
| npm publish báo version tồn tại | Version đã có ở target | So checksum; không ghi đè version phát hành không kiểm soát |
| NuGet restore 401/403 | `nuget.config` thiếu token hoặc source sai | Kiểm tra source URL, API key và Read permission |
| PyPI install lấy nhầm public package | Index config không ưu tiên target | Dùng index URL rõ ràng, kiểm tra package name/version |
| Package thấy được nhưng không publish | Chỉ có Read/internal access | Cấp Write cho publisher và xác minh package được tạo |
| BCMA hoàn tất nhưng wiki/Downloads vắng | Dữ liệu ngoài phạm vi BCMA | Chạy các bước chuyển riêng tương ứng |
| Data Center import có warnings | User mismatch, conflict hoặc dữ liệu không hỗ trợ | Đọc import messages, sửa mapping và xử lý từng warning |

## 15. Bảo mật và kiểm soát thay đổi

- Dùng service account riêng cho migration.
- Chỉ cấp read source/write target đúng tài sản cần chuyển.
- Token có expiry; lưu trong secret manager hoặc secured variables.
- Không đặt token trong `.npmrc`, `.pypirc`, `settings.xml` hoặc `nuget.config` đã commit.
- Không upload artifact có secret, private key hoặc dữ liệu cá nhân không được phép.
- Kiểm tra package visibility trước khi publish.
- Bảo vệ signed artifacts; nếu phải republish, giữ lại signature/provenance hoặc tạo release evidence mới.
- Không xóa source LFS store, wiki hay registry trước khi hoàn thành restore/rollback window.
- Ghi lại người chạy, thời gian, source/target, command version, manifest, warnings và sign-off.
- Sau cutover, rotate/revoke token cũ và kiểm tra audit log.

## 16. Bài thực hành

### Bài A — Lập inventory

Tạo manifest cho một repository mẫu có:

- 3 branches.
- 2 tags.
- LFS object trên main và release branch.
- Wiki có ảnh đính kèm.
- 2 file phân phối.
- Một package npm hoặc Maven.

Ghi source URL, target URL, size, version, checksum và người chịu trách nhiệm.

### Bài B — Chuyển LFS

1. Tạo repository nguồn có ít nhất một LFS file.
2. Push file LFS ở main và một branch khác.
3. Clone full repository trên migration host.
4. Chạy `git lfs fetch --all`.
5. Tạo repository target trống hoặc target đã được BCMA migrate.
6. Chạy `git lfs push --all target`.
7. Clone target trên một máy sạch.
8. Checkout từng branch và kiểm tra file.

**Đạt khi:** tất cả file LFS cần thiết tải được và checksum khớp.

### Bài C — Chuyển wiki

1. Tạo wiki có trang Home, một trang con và một ảnh.
2. Clone wiki bằng URL hiển thị trên Bitbucket.
3. Chạy `git fsck --full`.
4. Push vào wiki target trống.
5. Mở target và kiểm tra history, ảnh, links và TOC.

**Đạt khi:** nội dung và lịch sử có thể truy cập; không có link quan trọng bị hỏng.

### Bài D — Chuyển Downloads

1. Tạo hai file release có version khác nhau.
2. Ghi SHA-256 và kích thước.
3. Dùng REST API liệt kê Downloads.
4. Download về migration host.
5. Upload lên Downloads của target.
6. Tải lại bằng tài khoản Read.
7. So sánh checksum và filename.

**Đạt khi:** số file, kích thước và SHA-256 khớp; file cũ không bị ghi đè.

### Bài E — Chuyển package

Chọn một trong các loại npm, Maven, NuGet hoặc PyPI:

1. Tạo package ở registry nguồn.
2. Publish hai versions.
3. Tạo package tương ứng ở Bitbucket Cloud.
4. Publish từng version bằng package manager.
5. Cấu hình client trỏ tới target.
6. Cài package trong môi trường sạch.
7. Kiểm tra permission và token expiry.

**Đạt khi:** consumer tải đúng version từ target, không phụ thuộc cache hoặc source registry cũ.

### Bài F — Diễn tập cutover

Viết runbook gồm:

- Freeze time và owner.
- Data Center Migration/BCMA job ID.
- LFS clone và fetch/push record.
- Wiki source/target URL.
- Downloads manifest.
- Package version/digest manifest.
- Consumer URL changes.
- Validation evidence.
- Rollback trigger và người phê duyệt.

Thực hiện dry run trên môi trường thử nghiệm trước khi áp dụng production.

## 17. Câu hỏi tự đánh giá

1. Vì sao Git clone không tự chuyển LFS binary?
2. LFS pointer chứa thông tin gì?
3. `git lfs fetch --all` và `git lfs push --all` thực hiện việc gì?
4. Vì sao phải kiểm tra các branch ngoài main?
5. Data Center Migration tool có chuyển LFS objects không?
6. Khi nào dùng Data Center Migration REST API?
7. Khi nào nên dùng BCMA?
8. Vì sao phải xem pre-migration report?
9. Vì sao wiki được xem là repository riêng?
10. Có thể dùng wiki trong mọi loại Bitbucket Cloud workspace không?
11. Vì sao `git push --mirror` cần target trống?
12. Pull request attachments có giống repository Downloads không?
13. Bitbucket Cloud Downloads API có những thao tác chính nào?
14. Vì sao phải xử lý pagination khi liệt kê Downloads?
15. Điều gì xảy ra nếu upload artifact cùng tên đã tồn tại?
16. Pipeline artifacts khác release Downloads thế nào?
17. Vì sao package không nên được xem như file đính kèm Git?
18. Những package types nào được tài liệu Bitbucket Cloud hiện hành liệt kê?
19. Vì sao cần giữ POM, package metadata, signatures và digest?
20. Tại sao không nên copy trực tiếp thư mục blob của một registry sang registry khác?
21. Package private và internal khác nhau thế nào?
22. Token nào cần cho publish và consume package?
23. Làm sao kiểm tra container tag không bị trỏ sang digest khác?
24. Vì sao nên thử install từ một môi trường sạch?
25. Những URL nào cần cập nhật trong pipeline sau cutover?
26. Khi nào có thể giữ registry bên ngoài thay vì di chuyển package?
27. Tại sao không nên xóa source ngay khi migration job báo hoàn tất?
28. Những bằng chứng nào cần có trong biên bản nghiệm thu?

**Tiêu chí đạt:** Người học phân biệt được các loại tài sản; chọn đúng công cụ cho từng tuyến; chuyển và xác minh được LFS, wiki, Downloads và package; cập nhật consumer/pipeline; bảo vệ token và hoàn tất runbook cutover/rollback.

## 18. Checklist nghiệm thu production

### Migration route

- [ ] Đã xác định rõ Data Center-to-Data Center hay Data Center-to-Cloud.
- [ ] Dùng đúng Data Center Migration tool hoặc BCMA.
- [ ] Pre-migration report, export/import job và messages đã được lưu.
- [ ] Warnings/errors đã được xử lý hoặc chấp nhận có chủ đích.

### LFS và wiki

- [ ] Full clone hoặc clone phù hợp với phạm vi history yêu cầu.
- [ ] LFS objects đã fetch/push.
- [ ] Branch/tag có LFS đã được kiểm tra.
- [ ] Wiki đã clone/push riêng hoặc được chuyển sang docs platform.
- [ ] Page history, ảnh, links và permissions đã được xác minh.

### Downloads và packages

- [ ] Downloads inventory có đủ file và pagination.
- [ ] File đã được tải lại và checksum khớp.
- [ ] Không có filename collision/overwrite ngoài ý muốn.
- [ ] CI artifacts đã được chuyển khỏi storage có retention ngắn nếu cần.
- [ ] Package names/versions/digests đầy đủ.
- [ ] Maven/npm/NuGet/PyPI/container pull/install thành công.
- [ ] Package visibility và repository permissions đúng.

### Cutover và bảo mật

- [ ] Pipeline và consumer đã trỏ tới URL đích.
- [ ] Secured variables/tokens được cập nhật.
- [ ] Không có token trong Git/log.
- [ ] Source được giữ read-only trong rollback window.
- [ ] Có checksum manifest, migration logs và sign-off.
- [ ] Token cũ đã được thu hồi sau cutover.

## 19. Tài liệu tham khảo chính thức

- [Export and import projects and repositories — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/export-and-import-projects-and-repositories-957497834.html)
- [LFS Migration — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/lfs-migration-957497837.html)
- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [Create or edit a wiki page — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/)
- [Set up and use packages — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Bitbucket Cloud Downloads REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/)
- [Deploy build artifacts to Bitbucket Downloads](https://support.atlassian.com/bitbucket-cloud/docs/deploy-build-artifacts-to-bitbucket-downloads/)
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)

**Ghi nhớ:** Git, LFS, wiki, Downloads, CI artifacts và package registry là những nhóm dữ liệu khác nhau. Hãy dùng Data Center Migration/BCMA cho phần repository metadata mà công cụ hỗ trợ; dùng Git LFS client cho binary LFS; clone/push wiki riêng; REST API cho Cloud Downloads; package manager hoặc registry vendor tool cho package. Chỉ nghiệm thu khi dữ liệu ở target có checksum/digest đúng, quyền đúng và developer/build agent có thể tải, cài đặt, build hoặc deploy từ đích mà không còn phụ thuộc ngoài kế hoạch vào nguồn cũ.
