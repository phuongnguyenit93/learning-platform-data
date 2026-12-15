# Chẩn đoán clone chậm, vượt dung lượng hoặc thiếu đối tượng LFS

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review. Người học áp dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Xử lý sự cố.  
> **Phạm vi:** Chẩn đoán clone/fetch chậm, Git repository vượt giới hạn, Git LFS upload/download lỗi trên Bitbucket Cloud; phần riêng cho Bitbucket Data Center được đánh dấu rõ. Repository, branch, hash, đường dẫn và log trong bài là dữ liệu giả định.  
> **Ngày tham chiếu:** 15/12/2026. Giới hạn plan, giao diện và hành vi có thể thay đổi; kiểm tra usage/settings thực tế của workspace và tài liệu Atlassian đúng phiên bản trước khi thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Git repository storage, Git LFS storage, Pipelines artifacts và package storage.
2. Thu thập bằng chứng để xác định clone chậm do client/network, repository size, refs/tags, LFS hay hạ tầng Bitbucket.
3. Đo Git object database bằng **git count-objects -vH**, phân tích object lớn và xác định lịch sử chứa binary.
4. Hiểu giới hạn repository của Bitbucket Cloud, mức dung lượng khuyến nghị và push file size control.
5. Giảm repository size bằng cách loại bỏ generated artifacts, chuyển binary sang LFS hoặc rewrite history có kiểm soát.
6. Hiểu vì sao xóa file khỏi working tree hoặc thêm .gitignore không làm giảm dung lượng lịch sử Git đã push.
7. Kiểm tra Git LFS client, .gitattributes, pointer files, object IDs và LFS storage quota.
8. Chẩn đoán lỗi 404 Object does not exist on the server khi tải LFS object.
9. Khôi phục LFS object bị thiếu khi còn file gốc và xác định giới hạn khi file gốc đã mất.
10. Xử lý LFS upload timeout, lựa chọn HTTPS/SSH và điều chỉnh activity timeout.
11. Tối ưu clone trong Bitbucket Pipelines bằng clone depth và tải LFS có chọn lọc.
12. Phân biệt lỗi cache/storage của Bitbucket Data Center với vấn đề clone trên Cloud.
13. Thực hiện runbook điều tra từ triệu chứng đến remediation và xác minh sau sửa.
14. Thiết kế biện pháp phòng ngừa để repository không tăng dung lượng bất thường.

## 1. Phân loại đúng sự cố trước khi xử lý

Ba triệu chứng trong đề bài thường liên quan nhau nhưng có nguyên nhân và cách khắc phục khác nhau:

- **Clone/fetch chậm:** dữ liệu Git phải truyền quá nhiều, nhiều tags/refs, LFS download nặng, network hoặc cache gặp vấn đề.
- **Vượt dung lượng:** Git repository chạm giới hạn repository storage, hoặc workspace hết quota Git LFS.
- **Thiếu LFS object:** Git chứa pointer file nhưng binary tương ứng không tồn tại hoặc không thể tải từ LFS storage.

Đừng gộp Git repository và LFS vào cùng một con số. Git LFS giữ pointer trong Git object database, còn binary thực tế nằm ở LFS object storage. Dung lượng Git và quota LFS được quản lý riêng.

### 1.1. Bốn loại dung lượng cần phân biệt

| Loại dữ liệu | Nội dung | Tác động khi tăng |
| --- | --- | --- |
| Git repository | Commits, trees, blobs, tags, refs và packfiles | Clone/fetch nặng, tăng Git repository size, có thể chạm giới hạn repo |
| Git LFS storage | Binary được tham chiếu bằng LFS pointer, ví dụ model, video, archive | LFS download/upload chậm, hết quota LFS, lỗi object missing |
| Pipelines artifacts/cache | Build outputs, test reports, dependency caches | Tăng dung lượng lưu artifacts/cache và thời gian pipeline |
| Packages/container registry | Docker images, npm/Maven/PyPI/NuGet packages | Tăng package storage, pull/push image/package chậm |

Một repository có thể nhỏ về Git object database nhưng dùng nhiều LFS storage. Ngược lại, repository có thể rất lớn dù không dùng LFS vì các file binary đã được commit trực tiếp vào history.

### 1.2. Cây quyết định triage

```mermaid
flowchart TD
    A["Clone/fetch chậm, push bị từ chối hoặc file LFS thiếu"] --> B{"Thao tác nào lỗi?"}
    B -- "Clone/fetch chậm" --> C["Đo thời gian, bytes, protocol và phạm vi user/repo"]
    B -- "Push vượt dung lượng" --> D{"Git repo hay LFS quota?"}
    B -- "File LFS thiếu" --> E["Kiểm tra pointer, Git LFS client và object ID"]
    C --> F{"Repo nhiều tags/objects hoặc clone tải nhiều LFS?"}
    F -- "Có" --> G["Đếm tags, đo Git objects, tối ưu clone depth/LFS"]
    F -- "Không" --> H["Kiểm tra network, cache, disk và node"]
    D -- "Git repo" --> I["Kiểm tra ngưỡng repository và lịch sử chứa file lớn"]
    D -- "LFS" --> J["Kiểm tra Workspace settings > Git LFS"]
    E --> K{"LFS server trả 404?"}
    K -- "Có" --> L["Xác minh object có được upload; khôi phục từ file gốc nếu còn"]
    K -- "Không" --> M["Kiểm tra filter, .gitattributes, auth và network"]
    I --> N["Chọn LFS, history rewrite hoặc lưu artifacts ngoài Git"]
    J --> O["Giải phóng/mua quota hoặc điều chỉnh LFS usage"]
```

## 2. Thu thập bằng chứng trước khi sửa

Một clone chậm chỉ ở một máy có thể là lỗi client hoặc network. Nếu mọi developer và CI cùng gặp lỗi trên một repository, cần kiểm tra repository data và dịch vụ Bitbucket. Nếu nhiều repository trên cùng Data Center node cùng chậm, cần kiểm tra node, cache, disk và storage.

### 2.1. Thông tin cần thu thập

| Bằng chứng | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Nền tảng | Bitbucket Cloud hay Data Center | Giới hạn và nơi kiểm tra khác nhau |
| Repository | Workspace/project/repository slug | Xác định phạm vi |
| Thao tác | Clone, fetch, pull, checkout LFS, push LFS | Phân biệt Git transfer và LFS transfer |
| Protocol | HTTPS hay SSH | So sánh TLS/proxy và SSH route |
| Git client | git --version | Xác định version client |
| Git LFS client | git lfs version | Xác định filter/client |
| Thời gian | Bắt đầu, kết thúc, timezone | Ghép với incident/service logs |
| Dữ liệu truyền | Pack size, LFS file count/bytes | Xác định payload lớn |
| Kết quả | Exit code, HTTP status, LFS 404/EOF | Nhận diện lỗi cụ thể |
| Phạm vi ảnh hưởng | Một user, một vùng mạng, toàn workspace | Phân biệt client và service |
| Git repository size | git count-objects -vH hoặc UI | Phát hiện object database lớn |
| LFS usage | Workspace Git LFS meter | Phát hiện quota hết |
| Tags/refs | Số lượng tags và refs | Phát hiện metadata nhiều bất thường |

### 2.2. Tái hiện có kiểm soát

Thực hiện trên máy thử nghiệm hoặc thời điểm tải thấp:

```bash
# Record client versions
git --version
git lfs version

# Measure a normal clone
time git clone --progress <repository-url> repo-test

# In the clone, inspect object storage
cd repo-test
git count-objects -vH

# Inspect LFS-tracked files across refs
git lfs ls-files --all
```

Nếu cần debug HTTP, có thể bật Git trace trong một lần thử có kiểm soát. Trước khi chia sẻ trace, kiểm tra và loại bỏ thông tin nhạy cảm như URL có credential, Authorization header, token hoặc private paths. Không bật verbose tracing kéo dài trong môi trường có dữ liệu nhạy cảm.

### 2.3. Xác định điểm nghẽn theo phạm vi

- Chỉ một user chậm: kiểm tra DNS, VPN, proxy, Wi-Fi, Git version, disk local và credential.
- Một mạng chậm, mạng khác bình thường: kiểm tra firewall, proxy inspection, TLS termination và route.
- Chỉ một repository chậm: kiểm tra Git size, tags/refs, binary history và LFS usage.
- Nhiều repository Cloud cùng lỗi: kiểm tra Atlassian Status và thời điểm sự cố.
- Nhiều repository trên một Data Center node cùng chậm: kiểm tra disk/cache/network của node đó.
- Git clone nhanh nhưng checkout file LFS chậm: điều tra LFS endpoint, LFS object size, quota và network path tới media storage.

## 3. Chẩn đoán clone/fetch chậm trên Bitbucket Cloud

### 3.1. Repository lớn và history chứa binary

Git truyền object cần thiết để cập nhật local repository. Nếu history từng chứa nhiều binary lớn, xóa binary khỏi working tree ở commit mới không làm biến mất các object cũ. Một clone mới vẫn có thể phải nhận những object còn reachable từ branches/tags.

Kiểm tra:

- Repository size trong Repository settings/Repository details.
- git count-objects -vH trên clone hoặc mirror có đủ refs.
- Các file lớn trong toàn bộ history, không chỉ ở HEAD.
- Số branches, tags và refs.
- LFS tracking và lượng binary LFS cần checkout.
- Các build artifacts, archives, generated files đã bị commit nhầm.

Atlassian khuyến nghị giữ repository dưới **2.0 GB** để clone/download nhanh. Repository Bitbucket Cloud có giới hạn **4.0 GB**. Khi chạm giới hạn, push thông thường bị chặn cho tới khi giảm dung lượng theo quy trình phù hợp. Đây là Git repository limit; LFS quota được tính riêng. [Tài liệu giảm repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/).

### 3.2. Quá nhiều tags và refs

Một nguyên nhân riêng của clone/UI slowness trên Bitbucket Cloud là số lượng tags và empty directories trong Refs folder quá lớn.

Atlassian ghi nhận ngưỡng tham khảo khoảng **3.000 tags** hoặc hơn **3.000 empty refs directories** có thể làm trang repository tải chậm và gây timeout. Đây là chẩn đoán chuyên biệt theo KB Cloud, không phải ngưỡng Git chung áp dụng cho mọi host.

Trên local clone, kiểm tra số tags:

```bash
git tag | wc -l
```

Nếu số tags rất lớn:

1. Phân loại tags theo release, CI-generated tags, temporary tags và tags không còn được dùng.
2. Xác nhận với release owner những tags có thể archive/xóa.
3. Backup tag refs trước khi thay đổi.
4. Xóa tags cũ theo change plan và thông báo cho người dùng.
5. Kiểm tra clone/UI performance sau khi thay đổi.

Không xóa tags chỉ vì số lượng lớn. Tags có thể là bằng chứng phát hành, phục vụ deployment hoặc được công cụ bên ngoài tham chiếu. Trên Cloud, người dùng không truy cập trực tiếp thư mục refs nội bộ của server; nếu cần điều tra empty refs directories, làm theo Atlassian Support KB hoặc mở ticket để được hướng dẫn. [KB về clone/pull/UI chậm do tags và refs](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/).

### 3.3. Kiểm tra protocol và network

Nếu repository không quá lớn:

- Thử HTTPS và SSH từ cùng một mạng, cùng máy để so sánh.
- So sánh kết quả qua VPN và ngoài VPN nếu policy cho phép.
- Kiểm tra DNS resolution và proxy.
- Xác minh firewall không reset kết nối hoặc giới hạn long-lived transfer.
- Đảm bảo Git client hiện hành và credential helper không lặp authentication.
- Kiểm tra clone có chậm ở bước enumerating/counting/compressing/receiving objects hay ở bước LFS smudge.

Nếu Git object transfer hoàn tất nhanh nhưng checkout kéo dài, kiểm tra Git LFS filters và tải LFS. Nếu thời gian chủ yếu nằm ở bước receiving objects, kiểm tra repository history/pack size và đường truyền.

## 4. Chẩn đoán clone/pull chậm trên Bitbucket Data Center

Phần này áp dụng cho Bitbucket Data Center self-managed. Không áp dụng ngưỡng cache Data Center như thể đó là cấu hình của Bitbucket Cloud.

### 4.1. SCM cache bị tắt do thiếu disk

Atlassian có KB ghi nhận SCM caching có thể tạm thời bị disable khi dung lượng trống trong BITBUCKET_HOME thấp hơn ngưỡng mặc định **5 GB**. Khi cache không hoạt động, clone/pull có thể chậm hơn; application log có thể có thông báo tương tự:

```text
caching has been temporarily disabled because there is not enough space left
on /<bitbucket-home>/caches/scm/<repository-id>
```

Cách điều tra:

1. Xác định app node đã xử lý request.
2. Kiểm tra dung lượng trống trên filesystem chứa BITBUCKET_HOME.
3. Kiểm tra thư mục cache SCM trên node đó.
4. Tìm warning tương ứng trong atlassian-bitbucket.log.
5. So sánh disk free và cache behavior trên các node khác.
6. Xác định log/tmp/cache hoặc dữ liệu cũ nào có thể dọn theo runbook.

Trong Data Center, SCM caches nằm trên **local filesystem của từng node**, không nằm trong shared home. Vì vậy cần kiểm tra node thực sự phục vụ request. Giải pháp ưu tiên là tăng dung lượng trống và điều tra disk growth. Hạ plugin.bitbucket-scm-cache.minimum.free.space có thể khiến filesystem cạn dung lượng và chỉ nên cân nhắc khi hiểu rõ rủi ro, theo change procedure và hướng dẫn Atlassian. [KB clone/pull chậm do thiếu disk cho SCM cache](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/).

### 4.2. Kiểm tra các lớp hạ tầng khác

| Lớp | Chỉ số/dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| App node | CPU, heap, GC, thread pools | Xác định node saturation hoặc request queue |
| SCM cache | Cache disabled, cache miss, disk free | Kiểm tra local cache directory |
| Repository storage | Disk latency, IOPS, NFS errors | Làm việc với storage owner |
| Load balancer/proxy | Timeout, connection reset, 502/504 | Kiểm tra request duration và upstream health |
| Git process | CPU/RSS, pack generation time | Kiểm tra repository object count và concurrent clones |
| Mesh (nếu dùng) | Mesh RPC latency, node health | Đối chiếu Mesh access/application logs và storage |
| Network | Throughput, retransmits, packet loss | So sánh client-to-LB và node-to-storage |

Dùng access log để xác định request ID, node, protocol và response time; đối chiếu application log và Mesh logs nếu Git operation được thực thi qua Mesh. Không suy ra repository hỏng chỉ từ một lần clone chậm.

## 5. Đo Git repository size và tìm object lớn

### 5.1. Dùng git count-objects

Trên local clone hoặc mirror:

```bash
git count-objects -vH
```

Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| count | Số loose objects |
| size | Dung lượng loose objects |
| in-pack | Số objects trong packfiles |
| packs | Số packfiles |
| size-pack | Tổng dung lượng packfiles |
| prune-packable | Objects có thể được repack |
| garbage / size-garbage | Object/file không hợp lệ hoặc rác mà Git nhận diện |

git count-objects đo Git object database của bản clone hiện tại; nó không đo Git LFS storage ở server, Pipelines artifacts, packages hoặc toàn bộ server-side metadata. Bản clone local có thể nhỏ hơn dung lượng server do server còn objects phục vụ pull requests hoặc chờ garbage collection.

### 5.2. Phân tích file lớn trong lịch sử

Nếu đã cài git-filter-repo, có thể tạo báo cáo phân tích:

```bash
git filter-repo --analyze
```

Công cụ tạo báo cáo trong .git/filter-repo/analysis/ để xác định paths/extensions chiếm nhiều dung lượng trong lịch sử. Chỉ dùng chức năng analyze khi điều tra; không chạy history rewrite trên repository production trước khi có backup và phê duyệt.

Đối với clone bare/mirror, kiểm tra packfiles và object counts. Với Data Center, repository ID là internal ID, không phải repository slug. Chỉ platform administrator mới nên đo filesystem trực tiếp trên server theo runbook được hỗ trợ.

### 5.3. Đo dung lượng local trên Windows

PowerShell có thể đo kích thước thư mục Git metadata:

```powershell
Get-ChildItem -LiteralPath .git -Recurse -File |
  Measure-Object -Property Length -Sum
```

Kết quả là tổng byte trong thư mục .git tại local. Nó không bao gồm LFS object store toàn workspace hoặc server-only metadata. Nếu repository là bare clone, Git metadata nằm ngay tại thư mục repository, không có thư mục con .git.

### 5.4. Đếm tags và LFS-tracked paths

```bash
# Number of tags
git tag | wc -l

# List all LFS-tracked paths reachable from refs
git lfs ls-files --all

# Inspect the Git attributes applied to one path
git check-attr filter -- path/to/model.bin
```

Nếu .gitattributes không áp dụng filter lfs cho file cần theo dõi, file đó có thể đang được lưu trực tiếp trong Git history.

## 6. Xử lý Bitbucket Cloud repository vượt giới hạn

### 6.1. Phân biệt giới hạn Git repository

Theo tài liệu Atlassian hiện hành tại thời điểm soạn bài:

- **Dưới 2.0 GB:** mức khuyến nghị để clone/download nhanh.
- **Từ 2.0 GB:** Repository details có thể hiển thị cảnh báo đã vượt nửa ngưỡng 4 GB.
- **4.0 GB:** giới hạn repository Cloud; khi vượt giới hạn, push commits mới bị từ chối cho tới khi giảm dung lượng.
- **Free plan:** workspace có giới hạn tổng repository storage 1 GB.
- **Standard/Premium:** giới hạn tổng repository storage của workspace khác với giới hạn từng repository; kiểm tra plan/billing hiện tại.
- **Git LFS:** dùng quota LFS riêng, không cộng chung vào Git repository limit.

Ngoài giới hạn tổng repository, Bitbucket Cloud có setting **Block pushes with files over 100 MB** trong Repository settings → Advanced. Setting này được bật mặc định và chặn file đơn lẻ vượt ngưỡng; nó khác với hard limit 4 GB của toàn repository và quota Git LFS của workspace. Nếu file cần được version, cấu hình Git LFS và commit .gitattributes trước khi thêm file. Không tắt guard chỉ để đưa binary lớn vào Git history.

Khi nhận lỗi:

```text
Repository is over the size limit (4 GB) and will not accept further additions.
pre-receive hook declined
```

hãy xác nhận đây là Git repository size limit trước khi xóa hoặc chuyển LFS objects. Tăng LFS quota không giải quyết được Git repository vượt 4 GB.

### 6.2. Xác định nguyên nhân tăng dung lượng

Các nguồn tăng dung lượng phổ biến:

- File .zip, .jar, .war, .exe, .mp4, .psd, model hoặc database dump được commit nhiều lần.
- Build outputs và dependency caches.
- Binary lớn đã xóa ở HEAD nhưng còn trong history.
- Các nhánh/tag cũ còn giữ object lớn.
- File đã được chuyển sang LFS nhưng blob cũ vẫn còn trong Git history.
- Repository bị fork/branch nhiều và chứa history riêng.

Xóa file khỏi working tree hoặc thêm vào .gitignore chỉ ngăn file xuất hiện ở commit sau; nó không xóa blob đã được commit trước đó.

### 6.3. Khôi phục push khi commit cuối chứa file lớn

Nếu commit mới nhất chứa file lớn chưa được merge sang branch khác và chưa cần giữ trên remote:

1. Dừng các push vào branch bị ảnh hưởng.
2. Thông báo cho contributor và repository owner.
3. Tạo backup branch giữ commit hiện tại.
4. Xác định commit tốt cuối cùng trước khi thêm file lớn.
5. Reset branch về commit tốt theo kế hoạch.
6. Loại file lớn khỏi staging/history hoặc chuyển file sang LFS.
7. Push lại theo change plan.
8. Xác minh Git repository size và clone.

Ví dụ minh họa cho một commit cuối chưa được chia sẻ rộng rãi:

```bash
# Keep a reference to the current local state
git branch backup/before-large-file-cleanup

# Inspect recent history before selecting the safe target
git log --oneline --decorate -10

# Move the branch back while retaining local changes for review
git reset --soft <last-good-commit>

# Inspect staged and unstaged files
git status
```

Không chạy git reset --hard một cách máy móc; nó có thể làm mất thay đổi chưa backup. Không force push nếu commit đã được người khác dùng hoặc branch đã được merge vào nhánh khác.

### 6.4. Xóa binary khỏi toàn bộ history

Nếu file lớn đã tồn tại trong nhiều commits:

1. Xác định chính xác path/pattern và tất cả branches/tags có chứa object.
2. Chọn công cụ rewrite như git filter-repo hoặc BFG theo runbook.
3. Tạo mirror backup offline và kiểm tra restore.
4. Thông báo lịch sử commit sẽ thay đổi.
5. Freeze writes trong cửa sổ bảo trì.
6. Rewrite toàn bộ refs cần xử lý; kiểm tra tags và branches.
7. Force push theo quy trình có phê duyệt.
8. Để Bitbucket hoàn tất garbage collection phía server.
9. Yêu cầu mọi contributor tạo clone mới; clone cũ có thể đẩy lại objects đã loại bỏ nếu tiếp tục dùng và push.
10. Xác minh repository size, history và CI sau rewrite.

History rewrite thay đổi commit IDs và có thể ảnh hưởng PRs, tags đã ký, release references và downstream repositories. Nếu repository vẫn không giảm dung lượng sau khi rewrite và GC, liên hệ Atlassian Support để kiểm tra server-side objects/GC. [Atlassian hướng dẫn giảm repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/).

### 6.5. Chọn đúng nơi lưu file lớn

| Loại dữ liệu | Nơi lưu phù hợp |
| --- | --- |
| Source code và cấu hình cần review | Git repository |
| Binary lớn cần version theo commit | Git LFS |
| Build outputs, release bundles | Artifact repository hoặc Packages |
| Docker images | Container registry |
| Dataset/video/media lớn ít cần Git diff | Object storage hoặc media storage |
| Dependency caches | CI cache hoặc package manager cache |
| Temporary test files | Không commit vào repository |

## 7. Git LFS: kiểm tra client, pointer và quota

### 7.1. Git LFS hoạt động như thế nào?

Khi một file được track bằng Git LFS:

- Git repository lưu một pointer file nhỏ.
- Pointer chứa LFS version, SHA-256 object ID và kích thước file thật.
- Binary được lưu trong LFS object storage.
- Khi clone/checkout, Git LFS filter tải binary theo pointer và thay pointer bằng nội dung thật trong working tree.

Ví dụ pointer file:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:ee62792aacdfe08a6f5437abcdef1234567890
size 104857600
```

Nếu người dùng mở file và thấy nội dung dạng pointer trên thay vì binary, cần kiểm tra LFS filter/download. Pointer file không chứa đủ dữ liệu để tái tạo binary.

### 7.2. Kiểm tra Git LFS client và tracking

```bash
# Confirm Git LFS is installed
git lfs version

# Install filters for the current user
git lfs install

# List LFS-tracked paths in the repository
git lfs ls-files --all

# Confirm a path is assigned to the LFS filter
git check-attr filter -- path/to/model.bin

# Inspect the configured LFS endpoint
git lfs env
```

Mọi developer và CI runner cần Git LFS client khi workflow yêu cầu tải LFS content. .gitattributes phải có pattern đúng và được commit/push lên repository. Ví dụ:

```gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.model filter=lfs diff=lfs merge=lfs -text
datasets/** filter=lfs diff=lfs merge=lfs -text
```

Nếu .gitattributes không được commit hoặc pattern không match file, Git có thể lưu binary trực tiếp vào Git object database.

### 7.3. Kiểm tra local LFS objects

```bash
# Check local LFS object consistency
git lfs fsck

# Fetch LFS objects for the current refs/branch
git lfs fetch origin

# Pull and checkout LFS content for the current working tree
git lfs pull
```

git lfs fetch tải object về local LFS cache; git lfs pull fetch và checkout nội dung LFS cho working tree. Nếu cần kiểm tra tất cả LFS objects có thể truy cập từ các refs, dùng git lfs fetch --all origin trong một clone/mirror có đủ refs.

### 7.4. Kiểm tra LFS storage quota trên Cloud

LFS storage quota là quota cấp workspace/account theo plan, không phải giới hạn Git repository 4 GB. Tài liệu Atlassian hiện công bố các mức tham khảo:

| Plan | LFS storage được cấp |
| --- | ---: |
| Free (tối đa 5 users) | 1 GB |
| Academic | 5 GB |
| Standard (5+ users) | 5 GB |
| Premium (5+ users) | 10 GB |

Các mức plan/billing có thể thay đổi. Workspace admin kiểm tra tại **Workspace settings → Git LFS** hoặc meter trong khu vực billing. Nếu workspace đã dùng hết quota, Bitbucket sẽ chặn push LFS làm vượt storage limit. Mua thêm quota hoặc giải phóng LFS data theo quy trình; không xóa Git pointer file để mong tự động giải phóng LFS object. [Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/).

## 8. Chẩn đoán file LFS bị thiếu hoặc chỉ thấy pointer

### 8.1. Nhận biết lỗi 404

Một lỗi thường gặp:

```text
Git LFS: (0 of 1 files, 1 skipped) 0 B / 1024 B,
1024 B skipped [404] Object does not exist on the server
```

Ý nghĩa: Git pointer có chứa object ID, nhưng LFS storage ở remote không trả được object tương ứng.

Các nguyên nhân thường gặp:

- File gốc chưa được upload thành công.
- LFS endpoint/configuration sai khi upload.
- LFS server tạm thời không khả dụng.
- Repository được import/migrate nhưng LFS objects chưa được chuyển.
- Một contributor push Git refs nhưng upload LFS object bị lỗi giữa chừng.
- Client dùng remote/credential trỏ nhầm workspace hoặc endpoint.

### 8.2. Xác định object bị thiếu

1. Ghi lại object ID SHA-256 và file path từ pointer.
2. Xác định branch/tag/commit đang tham chiếu object.
3. Chạy git lfs ls-files --all để liệt kê các LFS paths.
4. Kiểm tra git lfs env để xác nhận endpoint.
5. Kiểm tra local LFS cache và backup/source workspace.
6. Hỏi contributor hoặc artifact owner xem file gốc còn không.
7. Nếu lỗi 404 xuất hiện với nhiều files/workspaces cùng lúc, kiểm tra Atlassian Status và thử lại sau khi service phục hồi.

Không sửa object ID hoặc size trong pointer bằng tay. Thay pointer không tạo ra binary bị thiếu.

### 8.3. Khôi phục khi còn file gốc

Nếu còn file gốc, có thể đưa file về working tree, đảm bảo .gitattributes áp dụng LFS filter, rồi upload object lại.

Ví dụ cho file data.bin trên branch main:

```bash
# Restore the original binary to the expected path
cp <original-location>/data.bin data.bin

# Confirm Git LFS tracking applies to this path
git check-attr filter -- data.bin

# Stage the file so the LFS clean filter creates the pointer
git add data.bin

# Upload LFS objects referenced by the branch
git lfs push origin main --all

# Check out the file again and verify the binary content
git checkout -- data.bin
```

Thực hiện trong clone có branch/ref phù hợp và theo runbook của repository. Kiểm tra file size/hash sau khi checkout. Nếu file gốc không còn ở local, backup, artifact store hoặc source platform, pointer chỉ cung cấp hash và size; không thể tái tạo nội dung gốc từ pointer.

### 8.4. Khi clone Data Center chỉ nhận pointer content

Đối với Bitbucket Data Center, Atlassian ghi nhận trường hợp clone qua HTTP/S chỉ nhận LFS pointer vì Git LFS filters không chạy.

Kiểm tra:

- Git LFS client đã cài chưa.
- git lfs install đã cấu hình filter trong user .gitconfig chưa.
- .gitattributes có pattern match file chưa.
- .gitattributes đã được commit lên repository chưa.

Ví dụ filter config cần được Git LFS client cài đặt:

```ini
[filter "lfs"]
    clean = git-lfs clean %f
    smudge = git-lfs smudge %f
    required = true
```

Ưu tiên chạy git lfs install để cấu hình chuẩn. Không chỉnh tay filter nếu chưa hiểu cấu hình Git toàn cục của user. Nếu repository chưa bật LFS trên Data Center, repository admin cần enable LFS theo hướng dẫn của phiên bản đang chạy. [KB Data Center về clone không có LFS content](https://support.atlassian.com/bitbucket-data-center/kb/cloned-repository-doesnt-contain-lfs-object-content/).

### 8.5. Không nhầm skip-download-errors với khôi phục dữ liệu

Git LFS có thể được cấu hình để không fail smudge khi download lỗi:

```bash
git config lfs.skipdownloaderrors true
```

hoặc đặt biến:

```bash
GIT_LFS_SKIP_DOWNLOAD_ERRORS=1
```

Cấu hình này có thể giúp một checkout tiếp tục chạy khi LFS server tạm lỗi, nhưng working tree có thể chứa pointer text thay cho binary thật và Git command có thể báo thành công. **Đây không phải cách sửa missing object.** Không dùng cho release/build cần nội dung binary đầy đủ nếu chưa có bước xác minh hash và file thật.

## 9. Chẩn đoán LFS upload timeout hoặc push thất bại

### 9.1. LFS upload timeout trên Cloud

Một file LFS rất lớn có thể timeout dù Git push phần refs đã chạy. Kiểm tra output có EOF, i/o timeout hoặc upload dừng ở một số bytes cố định.

Atlassian khuyến nghị thử tăng LFS activity timeout:

```bash
git config lfs.activitytimeout 60
```

Đây là ví dụ 60 giây; chọn timeout theo kích thước file, băng thông và độ trễ mạng. Không tăng timeout vô hạn để che lỗi network hoặc proxy.

### 9.2. Push nhiều file LFS qua SSH

Nếu upload một file rất lớn hoặc nhiều file LFS qua SSH bị timeout:

1. Thử dùng HTTPS remote cho LFS upload.
2. Kiểm tra credential/token có quyền ghi vào repository.
3. Điều chỉnh lfs.activitytimeout theo hướng dẫn.
4. Chia upload thành đợt hợp lý nếu workflow cho phép.
5. Theo dõi LFS upload progress và quota.
6. Xác minh object đã xuất hiện bằng clone/pull thử.

Atlassian thường khuyến nghị HTTPS khi push các file LFS rất lớn hoặc số lượng lớn, vì SSH transfer có thể timeout trong tình huống này. [Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/).

### 9.3. LFS push bị từ chối do hết quota

- Kiểm tra Workspace settings → Git LFS.
- Xác định LFS usage toàn workspace, không chỉ repo đang push.
- Kiểm tra workspace plan và additional storage.
- Xác định file LFS cũ nào không còn cần giữ.
- Nếu xóa LFS object, xác nhận không còn branch/tag/commit cần object đó.
- Backup Git repository và LFS objects cần lưu trữ trước khi xóa.
- Chỉ repository/workspace admin mới thực hiện cleanup theo policy.

Xóa một LFS pointer khỏi commit mới không nhất thiết xóa LFS object cũ khỏi storage. Dùng công cụ/quy trình xóa LFS object được Atlassian hỗ trợ và hiểu rằng các commit cũ còn tham chiếu object có thể không checkout được sau khi xóa.

### 9.4. Lỗi LFS push trên Data Center

Nếu Data Center trả lỗi:

```text
Git LFS is disabled
error: failed to push some refs
```

kiểm tra LFS đã được enable cho repository chưa. Atlassian cũng ghi nhận reverse proxy Nginx có thể ảnh hưởng upload LFS lớn; các directive cần xem xét gồm client_max_body_size và proxy_request_buffering. Thay đổi proxy phải do administrator/network owner thực hiện theo version và kiến trúc triển khai; không áp dụng cấu hình mẫu mà chưa xác định giới hạn upload hiện tại. [KB Data Center về LFS push thất bại](https://support.atlassian.com/bitbucket-data-center/kb/git-lfs-fails-with-error-failed-to-push-some-refs-to/).

## 10. Tối ưu clone trong Bitbucket Pipelines

Bitbucket Pipelines có thể clone repository ở đầu mỗi step. Nếu pipeline chỉ cần source code gần nhất, full history có thể làm tăng build time và network transfer.

### 10.1. Clone depth

Tài liệu Bitbucket Cloud hiện nêu mặc định clone depth của Pipelines là **50 commits**. Có thể cấu hình depth nhỏ hơn hoặc full nếu cần toàn bộ history.

Ví dụ chỉ cần hai commit gần nhất:

```yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Test current changes
        script:
          - npm ci
          - npm test
```

Dùng shallow clone khi build/test không cần tags cũ, merge-base sâu hoặc changelog từ toàn bộ lịch sử. Các công cụ versioning, release automation và git describe có thể cần full history/tags; hãy kiểm thử trước khi giảm depth.

### 10.2. Chỉ tải LFS ở step cần dùng

Trong Pipelines, LFS clone mặc định là **false**. Nếu bật clone lfs true ở cấp pipeline, mỗi step có thể tải tất cả LFS files và tăng thời gian build.

Chỉ bật LFS ở step thực sự cần binary:

```yaml
pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test

    - step:
        name: Build with model assets
        clone:
          lfs: true
        script:
          - ./scripts/build-with-models.sh
```

Nếu step chỉ cần một số LFS paths, cân nhắc cài Git LFS client và dùng include/exclude patterns để tải chọn lọc:

```bash
git lfs install
git lfs pull --include="models/release/model.bin"
```

Tải LFS có chọn lọc giúp step không cần binary tránh download toàn bộ LFS content. Đảm bảo các file được chọn thật sự tồn tại trong LFS storage và pipeline credential có quyền đọc.

### 10.3. Tránh clone lại trong nhiều step không cần thiết

- Tắt clone ở step không dùng source bằng clone enabled false.
- Dùng artifacts để truyền output giữa các step khi phù hợp.
- Dùng dependency cache cho package manager thay vì commit cache vào Git.
- Tránh đặt depth full toàn cục nếu chỉ một release step cần history sâu.
- Tách build step cần LFS khỏi unit test step không cần LFS.
- Đo thời gian clone, LFS download và script riêng để biết phần nào thực sự chậm.

Tài liệu cấu hình: [Git clone behavior in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/).

## 11. Phòng ngừa repository tăng dung lượng và clone chậm

### 11.1. Quy tắc commit

- Không commit build outputs, dependency folders, cache, temporary archives hoặc test datasets nếu không cần version control.
- Duy trì .gitignore phù hợp từng ngôn ngữ/toolchain.
- Dùng pre-commit hook hoặc CI check để phát hiện file quá lớn.
- Đặt owner cho repository size và LFS usage.
- Review các thay đổi .gitattributes khi thêm loại binary mới.
- Không commit secrets, credentials hoặc database dumps.

### 11.2. Chọn Git LFS cho đúng loại file

Dùng LFS khi binary cần được version cùng repository nhưng không cần Git diff line-by-line, ví dụ model, media, design assets hoặc dataset versioned.

Không chuyển mọi file lớn sang LFS mà không kiểm tra:

- File có cần version theo commit không?
- Workspace có đủ LFS quota không?
- CI có cần tải tất cả binary không?
- Developer có Git LFS client không?
- Backup/restore có bao gồm LFS objects không?
- Quy trình release có phụ thuộc object ID cụ thể không?

### 11.3. Kiểm soát tags và refs

- Không tạo tag CI cho mọi build nếu không có yêu cầu audit/release.
- Dùng naming convention và cleanup policy cho temporary tags.
- Không xóa release tags còn được dùng bởi deployment, package, changelog hoặc compliance.
- Theo dõi số tags theo thời gian.
- Với Cloud clone/UI slowness do refs, làm việc với Atlassian Support khi cần điều tra server-side refs.

### 11.4. Theo dõi chỉ số

| Metric | Cảnh báo gợi ý | Hành động |
| --- | --- | --- |
| Git repository size | Tiệm cận 2 GB khuyến nghị | Phân tích history và binary growth |
| Git repository hard limit | Tiệm cận 4 GB | Lập remediation trước khi push bị chặn |
| LFS storage usage | Tiến gần quota workspace | Dự báo growth, kiểm tra retention |
| Clone duration | p95 tăng so với baseline | Tách Git transfer và LFS download |
| Tags count | Tiến gần vài nghìn tags | Rà tag lifecycle và CI-generated tags |
| Pipelines clone time | Tăng theo số step | Giảm depth, clone selectively |
| DC local disk free | Gần ngưỡng SCM cache | Tăng disk và điều tra cache/log growth |
| LFS 404 count | Có object missing | Khôi phục binary và xác minh object IDs |

## 12. Runbook: clone chậm hoặc push bị từ chối

### 12.1. Tiếp nhận

Ghi nhận repository, nền tảng, client Git/LFS, protocol, thời gian, thao tác, error output, user/CI job và phạm vi ảnh hưởng.

### 12.2. Xác định lớp dữ liệu

1. Clone/fetch chậm ở Git transfer hay LFS smudge?
2. Push bị từ chối do Git repository size hay LFS quota?
3. Có file LFS pointer nhưng remote trả 404 không?
4. Chỉ một user/mạng bị ảnh hưởng hay nhiều user?
5. Cloud hay Data Center?

### 12.3. Kiểm tra Git repository

- Chạy git count-objects -vH.
- Đếm tags.
- Phân tích paths lớn trong history.
- Kiểm tra binary/artifacts đã commit.
- So sánh repo size với Cloud limit hoặc Data Center storage.
- Nếu Data Center, xác định repo ID và node/storage liên quan.

### 12.4. Kiểm tra LFS

- Chạy git lfs version.
- Chạy git lfs install.
- Kiểm tra .gitattributes.
- Chạy git lfs ls-files --all.
- Kiểm tra git lfs env.
- Kiểm tra LFS workspace quota.
- Với 404, xác minh original file và thử khôi phục/re-upload.
- Với timeout, thử HTTPS và điều chỉnh activity timeout theo tài liệu.

### 12.5. Remediation và xác minh

- Nếu Git repo lớn: chuyển binary sang LFS hoặc rewrite history sau backup/freeze.
- Nếu LFS quota hết: giải phóng/mua quota theo policy.
- Nếu LFS object missing: re-upload từ file gốc và xác minh checkout.
- Nếu Pipelines clone nặng: giảm depth, tắt clone ở step không dùng, tải LFS có chọn lọc.
- Nếu Data Center cache disabled: tăng disk free và kiểm tra từng node.
- Sau sửa, clone mới và checkout các LFS files quan trọng; không chỉ dựa vào push success.
- Ghi lại before/after metrics, commit OIDs nếu history rewrite và xác nhận CI/release workflow.

## 13. Case study: clone chậm, Git repo vượt 4 GB và model LFS bị thiếu

### 13.1. Bối cảnh giả định

Team ml-platform báo ba vấn đề trên repository vision-models:

- Clone mất hơn 8 phút.
- Git repository size hiển thị 4.2 GB và push bị từ chối.
- Một file models/production/model-v7.bin checkout ra nội dung pointer thay vì model.
- Workspace LFS usage gần quota.
- Repository có khoảng 3.500 tags do CI tạo cho mỗi build.
- Pipeline có 4 steps, tất cả đều bật LFS clone.

### 13.2. Phân tích

1. Git repository 4.2 GB vượt giới hạn Cloud 4 GB; đây là nguyên nhân push bị chặn.
2. Clone chậm có thể đến từ Git object database lớn và số lượng tags cao; KB Cloud mô tả hơn 3.000 tags/empty refs directories có thể làm clone/UI chậm.
3. File model là LFS pointer; cần kiểm tra remote LFS object có tồn tại hay không.
4. LFS workspace usage gần quota có thể khiến upload mới bị từ chối.
5. Pipeline tải toàn bộ LFS files ở cả bốn steps, làm build time và transfer tăng không cần thiết.

### 13.3. Kế hoạch khắc phục

1. Freeze push và backup mirror repository.
2. Dùng git-filter-repo --analyze để tìm binary lớn trong Git history.
3. Chọn generated files cần loại bỏ và model binaries cần chuyển sang LFS.
4. Rewrite history có phê duyệt; thông báo contributor phải clone lại.
5. Để Cloud hoàn tất garbage collection; liên hệ Atlassian Support nếu size không giảm.
6. Rà tags CI-generated, giữ release tags quan trọng và cleanup tags tạm theo owner approval.
7. Kiểm tra model-v7.bin pointer SHA-256; tìm file gốc trong artifact store.
8. Nếu file gốc còn, upload lại object vào LFS; nếu không còn, khôi phục từ backup/artifact source trước khi re-upload.
9. Kiểm tra quota LFS và dự báo growth.
10. Chỉnh Pipelines để chỉ build step cần model mới bật LFS.
11. Clone mới, checkout model và chạy model integrity test.

### 13.4. Tiêu chí hoàn tất

- Git repository dưới ngưỡng vận hành mục tiêu và push hoạt động.
- Clone time giảm về gần baseline.
- Tags không còn tăng vô hạn từ CI.
- LFS file checkout thành binary đúng hash/size, không phải pointer.
- LFS quota có headroom.
- Pipelines chỉ tải LFS ở steps cần thiết.
- Developer đã clone lại sau history rewrite.
- PR, tags/release references và CI đã được xác minh.

Đây là tình huống giả định để luyện tập; các số liệu không phải SLO hay giới hạn mặc định cho mọi workspace.

## 14. Bài thực hành: đo repository và khôi phục LFS object

### 14.1. Mục tiêu

Người học thực hành phân biệt Git storage/LFS storage, tìm nguyên nhân clone chậm, và khôi phục một LFS object thiếu trong lab.

### 14.2. Chuẩn bị

- Một repository lab nhỏ có nhiều commits và một file binary.
- Bitbucket Cloud workspace test.
- Git và Git LFS client đã cài.
- Quyền đọc/ghi repository lab.
- Một bản backup file gốc của LFS object.
- Không sử dụng repository production hoặc dữ liệu nhạy cảm.

### 14.3. Nhiệm vụ Git size

1. Clone repository lab.
2. Chạy git count-objects -vH.
3. Đếm tags bằng git tag | wc -l hoặc PowerShell tương đương.
4. Chạy git-filter-repo --analyze nếu công cụ đã cài.
5. Ghi nhận top paths/extensions chiếm dung lượng.
6. Phân loại file nào nên ở Git, LFS hoặc artifact storage.
7. Giải thích vì sao .gitignore không xóa binary trong history.

### 14.4. Nhiệm vụ LFS

1. Chạy git lfs version.
2. Kiểm tra .gitattributes và git check-attr.
3. Chạy git lfs ls-files --all.
4. Tạo một clone test không có LFS object local.
5. Thử tải file và ghi lại lỗi nếu object remote thiếu trong lab mô phỏng.
6. Khôi phục file gốc, stage và upload LFS object.
7. Clone lại từ remote và kiểm tra file size/hash.
8. Xác nhận workspace LFS usage tăng phù hợp.

### 14.5. Nhiệm vụ Pipelines

Tạo hai step thử nghiệm:

- Step test chỉ cần source code: dùng clone depth nhỏ, không tải LFS.
- Step build model: bật LFS hoặc tải đúng path bằng include pattern.

So sánh thời gian clone và LFS download của hai step.

### 14.6. Bài nộp

- Git repository size và git count-objects output.
- Số tags và top large paths.
- LFS file inventory, object ID, size và kết quả checkout.
- LFS workspace quota trước/sau.
- Pipeline clone configuration và thời gian đo.
- Root cause và remediation.
- Evidence xác nhận không còn pointer file thay cho binary.

### 14.7. Rubric

| Tiêu chí | Đạt khi |
| --- | --- |
| Phân loại storage | Phân biệt Git, LFS, artifacts và packages |
| Git size | Đọc đúng count, size-pack, packs |
| Large files | Xác định được binary trong history |
| Cloud limit | Phân biệt 2 GB khuyến nghị, 4 GB hard limit và LFS quota |
| LFS tracking | .gitattributes áp dụng đúng |
| Missing object | Nhận diện 404 và có file gốc để khôi phục |
| LFS verification | Checkout được binary đúng size/hash |
| Pipelines | Chỉ tải history/LFS cần thiết |
| Data Center | Hiểu SCM cache local per node và disk threshold |
| Evidence | Có before/after metrics và runbook |

## 15. Câu hỏi tự kiểm tra

1. Git repository storage khác Git LFS storage như thế nào?
2. Vì sao Git LFS pointer file nhỏ nhưng binary thực tế vẫn có thể chiếm nhiều GB?
3. Bitbucket Cloud khuyến nghị repository nên dưới dung lượng nào?
4. Giới hạn Git repository Cloud được Atlassian công bố là bao nhiêu?
5. Free workspace có tổng repository storage limit bao nhiêu theo tài liệu hiện hành?
6. LFS quota có được tính vào Git repository size limit không?
7. Khi repository vượt 4 GB, push mới bị xử lý như thế nào?
8. Vì sao xóa file khỏi working tree không giảm Git history size?
9. .gitignore có loại bỏ object đã commit trước đó không?
10. git count-objects -vH cho biết những thông tin gì?
11. size-pack và size khác nhau như thế nào?
12. Vì sao local clone có thể nhỏ hơn server repository?
13. Lệnh nào giúp phân tích các paths lớn trong history?
14. Tại sao phải kiểm tra tags khi clone/UI Bitbucket Cloud chậm?
15. Ngưỡng khoảng 3.000 tags/empty refs directories trong Atlassian KB có áp dụng cho mọi Git host không?
16. Vì sao Cloud user không nên giả định có thể truy cập server-side refs folder?
17. SCM cache Data Center có thể bị disable khi điều kiện disk nào xảy ra?
18. SCM cache trong Data Center cluster nằm trên shared home hay local filesystem từng node?
19. Vì sao không nên hạ cache free-space threshold chỉ để hết warning?
20. Làm sao phân biệt clone chậm ở Git object transfer với LFS checkout?
21. Git LFS client cần cài trên những máy nào?
22. .gitattributes có vai trò gì trong LFS tracking?
23. git check-attr filter giúp xác định điều gì?
24. git lfs ls-files --all liệt kê thông tin nào?
25. git lfs fetch khác git lfs pull như thế nào?
26. Lỗi 404 Object does not exist on the server có ý nghĩa gì?
27. Nếu LFS object 404 nhưng còn file gốc, có thể khôi phục ra sao?
28. Nếu chỉ còn pointer file và không còn binary gốc, có thể tái tạo nội dung không?
29. Vì sao không nên sửa SHA-256 object ID bằng tay trong pointer?
30. lfs.skipdownloaderrors=true có thể gây rủi ro gì cho build?
31. Vì sao LFS push có thể timeout dù Git refs push thành công?
32. Khi nào nên thử HTTPS thay cho SSH để upload nhiều LFS objects?
33. lfs.activitytimeout dùng để điều chỉnh điều gì?
34. LFS quota được kiểm tra ở đâu trong Bitbucket Cloud?
35. LFS quota được tính theo repository hay workspace/account?
36. Pipelines clone depth mặc định hiện tại là bao nhiêu commits theo tài liệu?
37. Pipelines clone depth full có thể làm tăng thời gian build vì sao?
38. Tại sao clone lfs true ở cấp pipeline có thể tải LFS không cần thiết ở mọi step?
39. Làm sao để một step chỉ tải một số LFS paths?
40. Khi nào nên chuyển file từ Git sang LFS hoặc artifact repository?
41. Vì sao history rewrite cần backup, freeze và thông báo contributor?
42. Sau history rewrite, vì sao developer nên tạo clone mới?
43. Khi nào cần liên hệ Atlassian Support để chạy server-side garbage collection?
44. Những chỉ số nào nên theo dõi để phòng ngừa clone chậm?
45. Tiêu chí nào chứng minh LFS object đã được khôi phục đúng?
46. Setting Block pushes with files over 100 MB khác hard limit 4 GB và LFS quota như thế nào?

## 16. Tài liệu tham khảo chính thức

### Bitbucket Cloud: repository size và clone performance

- [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): 2 GB recommendation, 4 GB repository limit, Free workspace storage, large commits, history rewrite và lưu artifacts ngoài Git.
- [Troubleshooting General UI, Cloning or Pulling Slowness](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/): số lượng tags và empty refs directories ảnh hưởng clone/pull/UI.
- [Git documentation — git-count-objects](https://git-scm.com/docs/git-count-objects): đo loose objects và packfiles.
- [Git documentation — git-filter-repo](https://github.com/newren/git-filter-repo): phân tích và rewrite Git history.

### Git LFS trên Bitbucket Cloud

- [Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/): thiếu object, 404, upload timeout, HTTPS và lfs.activitytimeout.
- [Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): LFS quota theo plan và kiểm tra usage.
- [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): cài client, thiết lập LFS tracking và workflow.
- [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): bật LFS cho repository có sẵn và quản lý LFS files.
- [Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs): tổng quan LFS và các giới hạn hiện hành.

### Bitbucket Pipelines

- [Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): clone depth, enabled và LFS option cho từng step/toàn pipeline.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cấu hình pipeline YAML.

### Bitbucket Data Center

- [Git clone or pull becoming slower for repositories](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/): SCM cache disabled do thiếu disk, cache local per node.
- [Bitbucket Data Center Repository Sizing and Health Check Guide](https://support.atlassian.com/bitbucket-data-center/kb/bitbucket-data-center-repository-sizing-and-health-check-guide/): object counts, packfiles, GC logs và repository health.
- [How to find the size of a repository hosted on Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-find-the-size-of-a-repository-hosted-on-bitbucket-datacenter/): UI approximate size, filesystem và khác biệt với local clone.
- [Cloned repository doesn't contain LFS object content](https://support.atlassian.com/bitbucket-data-center/kb/cloned-repository-doesnt-contain-lfs-object-content/): Git LFS filters và .gitattributes.
- [Git LFS fails with error: failed to push some refs to](https://support.atlassian.com/bitbucket-data-center/kb/git-lfs-fails-with-error-failed-to-push-some-refs-to/): LFS chưa enable và reverse proxy upload settings.
- [Moving Git large files to Git LFS in Bitbucket Server](https://support.atlassian.com/bitbucket-data-center/kb/moving-git-large-files-to-git-lfs-in-bitbucket-server/): chuyển binary lớn sang LFS.

> **Ghi nhớ:** Luôn xác định dữ liệu đang nằm ở Git repository hay LFS storage trước khi sửa. Git repository Cloud nên được giữ dưới 2 GB và có giới hạn 4 GB; LFS có quota riêng ở cấp workspace. Clone chậm cần tách thời gian Git transfer khỏi LFS checkout, đồng thời kiểm tra tags/refs, network và cache. Khi LFS trả 404, pointer không thể thay thế binary gốc: khôi phục object từ file/backup rồi upload lại và xác minh checkout. Với Data Center, kiểm tra disk free và SCM cache trên đúng app node. Sau history rewrite, yêu cầu contributor clone mới và xác nhận CI/release hoạt động.
