# Tối ưu clone cho máy cá nhân, CI và nhóm phân tán

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển cộng tác qua workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật. Mỗi developer cần lấy source code về máy; mỗi pipeline cần checkout đúng commit để build/test; các nhóm ở nhiều địa điểm cần clone và fetch ổn định dù repository có lịch sử dài, nhiều refs hoặc chứa file lớn.

**Clone chậm** làm tăng thời gian onboarding, chờ CI, tiêu thụ băng thông và tạo áp lực lên hạ tầng. Nhưng giảm thời gian clone không có nghĩa luôn lấy ít lịch sử nhất. Một build cần tính release notes, merge base hoặc tái chạy commit cũ có thể cần lịch sử đầy đủ; một bước chỉ lint file hiện tại có thể không cần Git clone hoặc LFS.

Sau bài học, bạn có thể:

1. Giải thích các giai đoạn clone: kết nối/xác thực, quảng bá refs, truyền Git pack, checkout và tải Git LFS.
2. Chọn chiến lược clone cho máy cá nhân: clone một lần, fetch định kỳ, shallow clone, sparse checkout và Git worktree.
3. Cấu hình Bitbucket Pipelines với `clone.depth`, `clone.enabled` và `clone.lfs` ở cấp pipeline hoặc step.
4. Biết khi nào cần full history, tags, merge base và commit cũ.
5. Giảm repository size bằng cách ngăn file lớn, dùng Git LFS, artifact registry và dọn history có kiểm soát.
6. Nhận diện ảnh hưởng của số lượng tags/refs và các vấn đề mạng/xác thực.
7. Phân biệt Smart Mirroring trên Data Center với Smart Mirroring Cloud đã ngừng nhận cài đặt mới.
8. Đo trước/sau, xác định bottleneck và xây runbook clone performance mà không làm mất lịch sử hoặc bảo mật.

> **Phạm vi:** Bài tập trung vào Git và Bitbucket Cloud Pipelines; phần Smart Mirroring được tách riêng cho Bitbucket Data Center và các cài đặt Bitbucket Cloud legacy. Ví dụ repository, URL, branch và số liệu đều giả lập. Không rewrite history, force push, thay mirror hoặc sửa cấu hình CI production chỉ để thực hành.

## 1. Clone gồm những gì và vì sao có thể chậm?

### 1.1. Clone tạo ra bản sao Git có thể làm việc độc lập

Khi chạy `git clone`, Git tạo thư mục làm việc và metadata cần thiết:

~~~text
orders-api/
├── .git/
│   ├── objects/       # commit, tree, blob và packfiles
│   ├── refs/          # branch/tag references
│   ├── config         # remote và cấu hình local
│   └── ...
├── src/
├── tests/
└── docs/
~~~

- **Object database:** nội dung file (blob), cấu trúc thư mục (tree), commit và tag objects.
- **Refs:** tên nhánh/tag trỏ tới commit hoặc object.
- **Working tree:** các file được checkout để chỉnh sửa.
- **Remote tracking refs:** theo dõi nhánh từ remote, thường là `origin`.
- **LFS objects:** file lớn được lưu trong Git LFS, còn Git repository giữ pointer files.

Clone thông thường không chỉ tải source hiện tại; nó còn nhận lịch sử commit và refs theo cấu hình, sau đó checkout working tree.

### 1.2. Năm giai đoạn cần phân biệt

~~~mermaid
flowchart LR
    A["Kết nối + xác thực"] --> B["Lấy refs"]
    B --> C["Đàm phán và tải Git pack"]
    C --> D["Checkout working tree"]
    D --> E["Tải Git LFS nếu bật"]
~~~

| Giai đoạn | Có thể bị chậm bởi | Dấu hiệu cần xem |
| --- | --- | --- |
| **Kết nối/xác thực** | DNS, TLS, proxy, VPN, SSH key, credential manager, SSO | Chờ lâu trước khi thấy remote refs |
| **Refs** | Quá nhiều branches/tags, hook/authorization | Quảng bá refs lâu |
| **Pack transfer** | Repository/history lớn, binary files, băng thông, RTT | Receiving objects chậm |
| **Checkout** | Nhiều file nhỏ, antivirus/indexer, disk chậm | Pack đã tải xong nhưng checkout còn lâu |
| **LFS** | Nhiều binary lớn, nhiều LFS objects, network/storage quota | Clone xong nhưng tải file LFS lâu |

Đo tổng thời gian clone là cần thiết nhưng chưa đủ. Nếu chậm do xác thực, tăng shallow depth không giúp. Nếu checkout tạo hàng trăm nghìn file nhỏ, giảm history có thể không cải thiện nhiều.

### 1.3. Clone, fetch, pull và checkout khác nhau

- `git clone`: tạo local repository mới từ remote.
- `git fetch`: tải refs/objects mới và cập nhật remote-tracking refs, không tự thay đổi working tree hiện tại.
- `git pull`: fetch rồi tích hợp thay đổi vào branch hiện tại (merge/rebase tùy cấu hình).
- `git checkout`/`git switch`: chuyển branch hoặc revision trong local clone.

**Clone thường là việc một lần trên máy developer.** Sau đó nên fetch/pull trên bản clone đang dùng thay vì xóa thư mục rồi clone lại liên tục.

## 2. Chọn cách clone cho máy developer

### 2.1. Clone đầy đủ cho công việc dài hạn

~~~bash
git clone git@bitbucket.org:team-platform/orders-api.git
cd orders-api
git status
git remote -v
~~~

Dùng URL chính xác từ **Bitbucket → Repository → Clone**. Trước khi clone qua SSH, thiết lập public key; với HTTPS, dùng Git Credential Manager hoặc phương thức xác thực Bitbucket hiện được hỗ trợ.

Không đặt token/mật khẩu trực tiếp trong URL, shell history hoặc script commit vào Git. SSH hay HTTPS chủ yếu là lựa chọn giao thức/xác thực; không mặc định giao thức nào luôn nhanh hơn.

### 2.2. Shallow clone: chỉ lấy một phần lịch sử

Khi chỉ cần mã hiện tại của một branch và không cần lịch sử cũ:

~~~bash
git clone --depth 1 --single-branch --branch main \
  git@bitbucket.org:team-platform/orders-api.git orders-api
~~~

- `--depth 1` lấy lịch sử giới hạn tới commit gần nhất.
- `--single-branch` chỉ theo dõi branch được chọn.
- `--branch main` chọn branch cần checkout.

Shallow clone hữu ích cho repository có lịch sử dài, tác vụ chỉ cần snapshot hiện tại hoặc checkout trong môi trường dùng một lần. Nó **không làm nhỏ cây file hiện tại**; tất cả file cần cho branch/commit được checkout vẫn phải có.

### 2.3. Khi cần lịch sử sâu hơn

~~~bash
# Mở rộng lịch sử thêm 100 commits cho branch đang theo dõi.
git fetch --deepen=100 origin main

# Hoặc lấy toàn bộ lịch sử còn thiếu.
git fetch --unshallow origin
~~~

Kiểm tra:

~~~bash
git rev-parse --is-shallow-repository
git log --oneline --decorate -20
~~~

Nếu `git rev-parse --is-shallow-repository` trả `true`, repository vẫn shallow. Không mặc định một lệnh deepen đã tải toàn bộ history.

### 2.4. Giới hạn và rủi ro

Shallow clone có thể gây khó khăn khi chạy `git log`/`git blame` cần lịch sử xa, dùng `git describe` để tính version từ tag cũ, tính merge base, tạo changelog, build commit cũ, push shallow history sang remote không nhận shallow update hoặc phân tích regression/bisect.

Atlassian ghi nhận Bitbucket Pipelines mặc định dùng depth 50; rerun build cũ hơn 50 commits hoặc force push làm commit trở nên unreachable có thể gây lỗi không tìm thấy commit. Tăng depth giúp khi thiếu lịch sử; nhưng nếu force push đã xóa commit khỏi mọi refs và remote không còn object đó, **full clone không thể tự khôi phục commit đã mất**.

### 2.5. Clone một branch và bỏ tags khi không cần

~~~bash
git clone --depth 1 --single-branch --no-tags \
  --branch release/2.x \
  git@bitbucket.org:team-platform/orders-api.git orders-release
~~~

`--no-tags` tránh tự động lấy tags trong quá trình clone. Nếu tool sau đó cần tag, phải fetch tags có chủ đích:

~~~bash
git fetch --tags origin
git tag --list
~~~

Không dùng `--no-tags` cho tác vụ release cần tìm tag gần nhất hoặc tính version bằng Git tags.

### 2.6. Sparse checkout cho monorepo

~~~bash
git clone --no-checkout git@bitbucket.org:team-platform/mono-repo.git
cd mono-repo

git sparse-checkout init --cone
git sparse-checkout set services/orders shared/contracts docs
git checkout main
~~~

Working tree chỉ hiển thị các đường dẫn được chọn. Điều này giúp giảm số file cần mở/index và dung lượng working tree ở một số workflow.

**Giới hạn:** Sparse checkout tiêu chuẩn không đồng nghĩa partial clone. Nếu server/client vẫn tải toàn bộ Git objects, lượng dữ liệu mạng có thể không giảm tương ứng. Không khẳng định `git sparse-checkout` tự giảm bytes truyền trong mọi Bitbucket workflow. Partial clone/filtered fetch cần hỗ trợ tương ứng ở server, client và cấu hình; kiểm tra khả năng thực tế trước khi thiết kế.

### 2.7. Git worktree để làm nhiều nhánh mà không clone lại

~~~bash
git fetch --prune origin
git worktree add -b feature/order-export ../orders-export origin/main
git worktree add -b hotfix/order-timeout ../orders-timeout origin/main
git worktree list
~~~

Mỗi worktree có working tree và HEAD riêng, nhưng chia sẻ object store, tránh tải lại toàn bộ repository cho từng nhánh.

Dọn một worktree khi đã sạch và không còn dùng:

~~~bash
git worktree remove ../orders-export
git worktree prune
~~~

Không xóa thư mục thủ công khi chưa hiểu trạng thái worktree. Một branch thông thường không thể được checkout đồng thời ở nhiều worktrees nếu Git đang bảo vệ branch đó khỏi việc dùng song song.

### 2.8. Quy tắc chọn cho developer

| Nhu cầu | Phương án |
| --- | --- |
| Phát triển dài hạn, review, debug | Clone bình thường, fetch định kỳ |
| Đọc snapshot/branch nhanh | Shallow + single branch |
| Repo lớn, chỉ sửa một phần monorepo | Sparse checkout; đánh giá partial clone nếu được hỗ trợ |
| Nhiều nhánh công việc cùng lúc | Git worktree |
| Clone local mới do bản cũ hỏng | Backup/chốt thay đổi local rồi clone mới |
| Phân tích regression hoặc release history | Full history và tags cần thiết |

## 3. Tối ưu Bitbucket Pipelines clone

### 3.1. Mặc định Pipelines clone 50 commits

Theo **Git clone behavior**, Bitbucket Pipelines chạy Git clone khi bắt đầu mỗi step nếu không tắt. Mặc định:

~~~yaml
clone:
  depth: 50
~~~

- `depth` chấp nhận số nguyên dương hoặc `full`.
- Default là **50 commits**.
- Có thể cấu hình ở cấp toàn pipeline hoặc ghi đè ở cấp step.
- `enabled` bật/tắt clone cho step hoặc toàn pipeline.
- `lfs` bật/tắt việc tải Git LFS files trong clone.

Mặc định 50 thường là cân bằng giữa tốc độ và một phần lịch sử. Không cần đặt `full` cho mọi pipeline chỉ vì “đầy đủ thì an toàn hơn”.

### 3.2. Dùng depth ngắn cho build/test thông thường

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - test -f README.md
          - echo "Run unit tests for the checked-out commit"
~~~

Đây là cấu hình minh họa. Build thực tế cần lệnh test của dự án. Depth 2 chỉ là ví dụ; hãy chọn depth đủ cho yêu cầu so sánh commit hoặc công cụ kiểm tra đang dùng.

### 3.3. Full clone chỉ ở step cần toàn bộ history

~~~yaml
clone:
  depth: 2

pipelines:
  default:
    - step:
        name: Fast validation
        script:
          - echo "Run tests that only need current source"

    - step:
        name: Generate release notes
        clone:
          depth: full
        script:
          - git fetch --tags
          - git describe --tags --always
          - git log --oneline -50
~~~

Dùng full history khi cần tìm tag/commit release cũ, tính changelog, chạy công cụ cần merge base, rerun build cũ vượt shallow depth hoặc thực hiện tác vụ Git yêu cầu lịch sử đầy đủ.

Không đặt full clone toàn pipeline nếu chỉ một step release cần history.

### 3.4. Tắt clone ở step không cần source

~~~yaml
pipelines:
  default:
    - step:
        name: Build from source
        script:
          - test -f README.md
          - echo "Build and test"

    - step:
        name: Notify release channel
        clone:
          enabled: false
        script:
          - echo "Send notification using an approved integration"
~~~

`clone.enabled: false` có thể đặt ở cấp global hoặc step. Chỉ tắt clone khi step thực sự không cần file source; nếu script vẫn cần đọc YAML, chạy Git hoặc đọc file không có trong artifact, step sẽ thất bại.

### 3.5. Không tải toàn bộ LFS ở mọi step

Bitbucket Pipelines không tự tải tất cả LFS objects nếu `clone.lfs` không bật. Atlassian khuyến nghị bật LFS ở **step cần dùng**, hoặc tải riêng các file cần thiết để giảm build time và resource usage.

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Unit tests without large assets
        clone:
          lfs: false
        script:
          - echo "Test source that does not require large assets"

    - step:
        name: Test model integration
        clone:
          lfs: true
        script:
          - echo "This step needs the repository LFS files"
~~~

Nếu chỉ cần một số file LFS, có thể cài Git LFS trong step và dùng include filter:

~~~bash
git lfs install
git lfs pull --include="models/orders/**"
~~~

Kiểm tra đường dẫn và LFS pointer thực tế; không giả định tất cả runner images đều có Git LFS cài sẵn.

### 3.6. Clone behavior theo workload

| Step | Depth | LFS | Clone enabled | Lý do |
| --- | --- | --- | --- | --- |
| Unit test | 2–50 | false nếu không cần | true | Chỉ cần source hiện tại và chút lịch sử |
| Integration test dùng binary | 2–50 | true hoặc include cụ thể | true | Cần assets |
| Release notes/version | full | thường false | true | Cần tags/lịch sử |
| Notify-only | Không liên quan | false | false | Không cần Git working tree |
| Deploy từ artifact đã publish | Theo yêu cầu | false nếu artifact đầy đủ | Có thể false | Không build lại source |

### 3.7. Caches và artifacts không thay thế clone

- **Cache** giảm việc tải dependencies/build tools lặp lại (ví dụ Maven/Gradle/npm cache).
- **Artifacts** truyền đầu ra giữa các steps của cùng pipeline theo cơ chế lưu trữ.
- **Clone depth** quyết định lượng Git history được checkout.
- **LFS** quyết định có tải các binary objects ngoài Git object database hay không.

Không tạo cache Git repository như một giải pháp chung nếu không hiểu invalidation và consistency. Tối ưu clone depth, LFS, step boundaries và dependency cache riêng biệt dễ quản lý hơn.

### 3.8. Cẩn thận với shallow update và Git pull trong CI

Atlassian có KB về lỗi `shallow update not allowed` khi Pipelines đẩy từ shallow clone sang một số Git providers bên ngoài. Nếu pipeline phải push history tới remote khác, đánh giá full clone:

~~~yaml
clone:
  depth: full

pipelines:
  default:
    - step:
        name: Publish to external Git remote
        script:
          - git remote -v
          - echo "Authenticate securely and push only the approved refs"
~~~

Atlassian cũng có KB về việc `git pull` trong Pipelines có thể lấy commit từ branch khác với branch kích hoạt build khi cấu hình full clone. CI nên dựa trên **commit đã kích hoạt pipeline** và dùng fetch/checkout ref tường minh khi cần so sánh branch. Tránh `git pull` không chỉ định branch để “lấy bản mới nhất” trong build đã gắn với một commit cụ thể.

## 4. Tối ưu Git LFS và các file lớn

### 4.1. Vì sao file nhị phân làm repository phình nhanh?

Git lưu snapshots và history. Khi một file binary lớn thay đổi nhiều lần, các phiên bản cũ có thể tiếp tục nằm trong object database. Xóa file khỏi working tree hoặc thêm vào `.gitignore` ở commit mới **không xóa blob đã tồn tại trong lịch sử**.

Ví dụ:

~~~text
models/model.bin   450 MB
assets/video.mp4   900 MB
build/output.zip   600 MB
~~~

Nếu các file này được commit qua nhiều phiên bản, repository có thể tăng nhanh và mỗi clone/fetch phải tải object history liên quan.

### 4.2. Git LFS lưu pointer trong Git

Git LFS thay nội dung file lớn bằng **pointer file** trong Git repository; file thật được lưu trong LFS storage. Khi clone/fetch, client có thể tải các LFS objects theo cấu hình.

~~~text
Git repository:
  models/model.bin -> LFS pointer
  assets/video.mp4 -> LFS pointer

LFS storage:
  actual model.bin (binary content)
  actual video.mp4 (binary content)
~~~

LFS có thể rút ngắn clone/fetch Git vì Git repository không phải truyền các binary blobs lớn trong history. Nhưng nếu mọi pipeline đều tải toàn bộ LFS objects, tổng thời gian và network usage vẫn cao. Chỉ tải những gì thực sự cần.

### 4.3. Theo dõi loại file bằng Git LFS

~~~bash
git lfs install
git lfs track "*.psd"
git lfs track "*.mp4"
git add .gitattributes
git add assets/design.psd assets/demo.mp4
git commit -m "Track large design assets with Git LFS"
~~~

Kiểm tra:

~~~bash
git lfs ls-files
git check-attr filter -- assets/design.psd
~~~

`.gitattributes` là một phần cấu hình source và nên được review cùng PR. Không tự track mọi file nếu chúng là text source hoặc dependency cần build tái lập.

### 4.4. Git LFS không phải nơi lưu mọi artifact

| Dữ liệu | Nơi lưu phù hợp |
| --- | --- |
| Source code, config, scripts | Git repository |
| Binary asset cần version cùng source | Git LFS nếu phù hợp |
| Build output, ZIP, installer | Artifact/package registry |
| Container image | Container registry |
| Dataset rất lớn | Object storage/data platform phù hợp |
| Dependency packages | Package manager/cache/registry |
| Logs và test reports | CI artifacts/logging system |

Không dùng Git repository như kho lưu backup, video, build outputs hoặc thư mục dependencies.

### 4.5. Lưu ý dung lượng Bitbucket Cloud

Atlassian khuyến nghị repository nên **dưới 2 GB** để server và downloads hoạt động nhanh. Bitbucket Cloud có **giới hạn repository 4 GB**; khi vượt, push mới có thể bị từ chối cho đến khi giảm dung lượng. Workspace Free có giới hạn tổng repository storage riêng theo tài liệu gói.

Tài liệu cũng mô tả setting **Block pushes with files over 100 MB** được bật mặc định trong cấu hình repository hiện hành; admin có thể kiểm tra ở **Repository settings → Repository details → Advanced**. Đừng tắt giới hạn này chỉ để cho phép commit một file binary lớn mà chưa có giải pháp lưu trữ.

### 4.6. Ngăn file lớn trước khi push

- Duy trì `.gitignore` cho build artifacts, IDE settings, dependencies, caches và files tạm.
- Dùng `.gitattributes` để xác định file LFS.
- Bật giới hạn push file lớn.
- Thêm kiểm tra ở CI hoặc local hook để phát hiện file vượt ngưỡng policy.
- Review PR có thay đổi binary hoặc file generated.
- Tách artifact ra khỏi source repository.
- Theo dõi repository size trước khi tiến gần giới hạn.

Ví dụ `.gitignore`:

~~~gitignore
# Build outputs
target/
dist/
build/
out/

# Dependencies and local environments
node_modules/
.venv/
vendor-cache/

# IDE and OS
.idea/
.vscode/
.DS_Store
Thumbs.db

# Local secrets
.env
.env.*
!.env.example
~~~

Điều chỉnh theo stack; đừng ignore source hoặc file lock cần cho build tái lập.

### 4.7. Xóa file lớn khỏi lịch sử là thao tác phá hủy

Nếu file lớn đã tồn tại trong nhiều commits, xóa ở HEAD chưa làm repository nhỏ đi đáng kể. Cần rewrite Git history bằng công cụ như BFG hoặc Git filter-repo theo hướng dẫn Atlassian.

Trước khi rewrite:

1. Xác định file/object cần loại bỏ và lý do.
2. Nếu file chứa credential/secret, **rotate/revoke secret trước**; rewrite history không thu hồi bản đã clone.
3. Tạo backup/mirror clone và xác minh có thể phục hồi.
4. Thông báo mọi người dùng repository; dừng pushes trong maintenance window.
5. Lập kế hoạch xử lý branches/tags và forks.
6. Rewrite trên bản kiểm soát, kiểm tra refs/object size.
7. Push lịch sử mới theo kế hoạch đã duyệt; force push có thể cần thiết và có thể ghi đè thay đổi đồng thời.
8. Yêu cầu mọi contributor làm **fresh clone** hoặc reset có hướng dẫn, tránh push lại object cũ.
9. Kiểm tra repository size sau garbage collection.
10. Ghi post-change evidence và khôi phục workflow.

Không chạy `git push --force` một cách tùy tiện trên repository đang hoạt động. Đây là thay đổi toàn đội, không phải thao tác tối ưu clone đơn lẻ.

## 5. Giữ repository khỏe mạnh theo thời gian

### 5.1. Kiểm tra repository size và object database

~~~bash
git count-objects -vH
git rev-list --count --all
git for-each-ref --format="%(refname)" | wc -l
git tag --list | wc -l
~~~

Các lệnh đo local clone hiện tại, không tự trả về chính xác repository size trong Bitbucket Cloud. Đối chiếu với Repository details và dashboard. Nếu local clone shallow, `git rev-list --all` chỉ phản ánh history hiện có, không phải toàn bộ lịch sử remote.

Trên Windows PowerShell, có thể đếm tags:

~~~powershell
(git tag --list | Measure-Object -Line).Lines
~~~

### 5.2. Nhiều tags/refs cũng có thể làm chậm

Atlassian có KB về Bitbucket Cloud clone/UI slowness khi số tags và empty directories trong Refs vượt một ngưỡng; tài liệu nêu **trên khoảng 3.000 tags** là dấu hiệu đáng điều tra. Đây là mốc chẩn đoán trong KB, **không phải giới hạn Git phổ quát**.

Thực hành tốt: tạo tags cho releases thực sự, không tag mọi branch/build; dọn refs/tags theo retention và approval; giữ release tags có giá trị audit; không xóa tag còn được deployment tooling tham chiếu.

### 5.3. Không chạy garbage collection tùy tiện trên remote

Git có cơ chế pack và garbage collection để tổ chức object database. Trên local clone, có thể để Git tự bảo trì hoặc dùng các lệnh phù hợp phiên bản Git. Với Bitbucket Cloud, server-side garbage collection do nền tảng quản lý; sau khi rewrite history cần theo hướng dẫn Atlassian và liên hệ Support nếu dung lượng không giảm như dự kiến.

Không truy cập filesystem server hoặc chạy lệnh GC thủ công trên dịch vụ Cloud. Với Data Center, mọi thao tác repository maintenance phải theo runbook admin và backup/cluster procedures.

## 6. Nhóm phân tán: mạng, cache và Smart Mirroring

### 6.1. Phân biệt Cloud và Data Center

| Nền tảng | Phương án mirror |
| --- | --- |
| **Bitbucket Data Center** | Smart Mirroring và mirror farms là tính năng cho Data Center, phục vụ clone/fetch gần site và offload CI/CD |
| **Bitbucket Cloud** | Smart Mirroring Cloud đã bị deprecated cho cài đặt mới từ **21/04/2021**; cài đặt cũ tiếp tục hoạt động nhưng Atlassian không còn hỗ trợ |
| **Cloud team chưa có mirror** | Ưu tiên tối ưu repo, shallow Pipelines clone, Git LFS có chọn lọc, local reuse/cache và đường truyền |
| **Cloud có mirror legacy** | Kiểm tra tình trạng/độ tin cậy, lập kế hoạch thay thế; không coi đây là kiến trúc mới được hỗ trợ |

**Không khuyến nghị cài mới Smart Mirroring cho Bitbucket Cloud.** Tài liệu Atlassian ghi rõ từ 21/04/2021 không còn hỗ trợ cài đặt mới và các cài đặt cũ không còn được hỗ trợ.

### 6.2. Smart Mirroring trên Bitbucket Data Center

Với Bitbucket Data Center có license phù hợp, Smart Mirroring cho phép đặt mirror/farm gần các địa điểm remote hoặc CI:

~~~text
Primary Bitbucket Data Center
        │
        ├── Mirror site Asia
        │      └── developers / CI in Asia
        ├── Mirror site Europe
        │      └── developers / CI in Europe
        └── Mirror site Americas
               └── developers / CI in Americas
~~~

- Mirror là bản sao **read-only** của primary.
- Clone/fetch từ mirror có thể nhanh hơn do người dùng ở gần mirror qua mạng nội bộ/site WAN.
- Authentication/authorization được ủy quyền về primary; mirror phản ánh users/groups/permissions.
- Push được chuyển/proxy về upstream/primary theo giao thức và cấu hình; mirror không phải nơi sở hữu độc lập một nhánh mới.
- Mirror tự đồng bộ; có cơ chế tự phục hồi/retry và kiểm tra consistency theo tài liệu.
- Mirror farm có thể phân phối tải clone cho CI và release systems để primary phục vụ UI/PR.

Đây là kiến trúc **Data Center**, cần đội Platform vận hành HTTPS certificates, network, capacity, synchronization health, licensing và DR.

### 6.3. Clone/fetch từ mirror, push về primary

1. Developer chọn mirror gần vị trí làm việc.
2. Clone/fetch từ mirror.
3. Push đi theo upstream/primary theo URL và cấu hình do Bitbucket cung cấp.
4. Pull requests, browsing và quản lý repo vẫn diễn ra trên primary.
5. Nếu mirror mất đồng bộ hoặc không khả dụng, dùng primary theo runbook.

Không tự viết lại remote URLs của toàn nhóm bằng URL mirror giả định. Dùng **clone URL chính thức** và hướng dẫn của administrator cho từng site.

### 6.4. Cloud Smart Mirroring legacy

Tài liệu Bitbucket Cloud nêu Smart Mirroring Cloud dùng một local install Bitbucket Data Center do khách hàng host để mirror repository trên Cloud; mirror read-only, push thực hiện tới Bitbucket Cloud primary, và có thể cải thiện clone/fetch cho team phân tán, bao gồm LFS. **Không còn cài mới từ 21/04/2021**; cài đặt hiện có tiếp tục chạy nhưng không được hỗ trợ.

Nếu tổ chức đang sử dụng mirror legacy, xác định owner/version/certificate/sync, có đường clone trực tiếp tới Cloud primary, không phụ thuộc mirror như điểm duy nhất để push/release và lập phương án chuyển kiến trúc.

### 6.5. Nếu không có mirror: cách làm cho nhóm phân tán

- Giữ repository nhỏ, loại build outputs và binary history.
- Dùng LFS cho binary cần version cùng source, tải chọn lọc.
- Dùng shallow clone cho CI jobs chỉ cần snapshot.
- Developer clone một lần và fetch, không xóa/clone lại mỗi ngày.
- Dùng worktree khi cần nhiều branches.
- Giảm số tags/refs không cần thiết.
- Đặt CI runners gần registry/artifact sources khi có thể và đo network.
- Cache dependencies ở đúng nơi; không nhầm cache với Git object mirror.
- Phân phối artifacts qua registry gần CI/deployment, tránh commit artifacts vào Git.
- Thống nhất thời gian bảo trì và hỗ trợ cho các site khác múi giờ.

## 7. Đo và chẩn đoán clone performance

### 7.1. Đo baseline có kiểm soát

Trên Linux/macOS/Git Bash:

~~~bash
time git clone git@bitbucket.org:team-platform/orders-api.git orders-api-test
~~~

Trên Windows PowerShell:

~~~powershell
Measure-Command {
  git clone git@bitbucket.org:team-platform/orders-api.git orders-api-test
}
~~~

Ghi lại thời điểm, site/region và loại mạng; phiên bản Git/hệ điều hành; clone URL/protocol (không ghi credential); clone depth và LFS; repository size và số refs/tags; thời gian kết nối/transfer/checkout/LFS; cache cold/warm và ổ đĩa local.

Chạy thử nhiều lần trong cùng điều kiện. Một lần mạng nghẽn không đủ kết luận cấu hình clone cần đổi.

### 7.2. Đọc Git object statistics

~~~bash
git count-objects -vH
git rev-list --count --all
git for-each-ref --format="%(refname)" | wc -l
git tag --list | wc -l
git lfs ls-files
~~~

Đối chiếu local output với Repository details/Bitbucket usage. Nếu local clone shallow, `git rev-list --all` chỉ phản ánh history hiện có, không phải toàn bộ lịch sử remote.

### 7.3. Trace Git khi cần tách thời gian

Git hỗ trợ Trace2 performance output. Trên Linux/macOS/Git Bash:

~~~bash
GIT_TRACE2_PERF=1 git clone git@bitbucket.org:team-platform/orders-api.git clone-trace
~~~

Trên PowerShell:

~~~powershell
$env:GIT_TRACE2_PERF = "1"
git clone git@bitbucket.org:team-platform/orders-api.git clone-trace
Remove-Item Env:GIT_TRACE2_PERF
~~~

Trace có thể chứa đường dẫn, username hoặc metadata môi trường. Rà soát trước khi gửi ra ngoài; **không gửi token, credential hoặc thông tin nhạy cảm** cho Atlassian Community.

### 7.4. Bảng chẩn đoán theo giai đoạn

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra tiếp |
| --- | --- | --- |
| Chờ lâu trước khi bắt đầu tải | DNS, SSH handshake, HTTPS/TLS, proxy, SSO/auth | Thử đường truyền được phép khác; xem credential manager/SSH |
| Lấy refs chậm | Nhiều branches/tags, server hooks, authorization | Đếm refs/tags; hỏi admin về KB refs |
| Receiving objects lâu | Repository/history/binary lớn, network RTT/băng thông | Size, LFS, depth, pack transfer |
| Resolving deltas lâu | CPU, object pack phức tạp, client version | Git version, CPU và trace |
| Checkout chậm | Nhiều file nhỏ, antivirus, disk I/O | So sánh disk/local, sparse working tree |
| LFS download lâu | Nhiều binary hoặc mạng tới LFS storage | Bật LFS theo step, pull include |
| Chỉ Pipelines chậm | Clone depth/LFS mỗi step, runner location, setup | Build setup log, step-level clone config |
| Chỉ một site chậm | VPN/WAN/proxy/route | So sánh site khác, network path |
| Clone nhỏ nhưng UI/refs chậm | Quá nhiều tags/empty refs directories | Đếm tags/refs và theo KB |
| DC clone chậm dù repo nhỏ | Auth/LDAP, cache/disk hoặc plugin hooks | Profiling/logs và KB Data Center |

### 7.5. Lưu ý riêng về Data Center

Nếu Bitbucket Data Center clone chậm, đừng chỉ tối ưu lệnh client. Các nguyên nhân có thể nằm ở authentication/LDAP referral, server hooks/plugin xử lý Git operation, SCM cache bị tắt do BITBUCKET_HOME thiếu dung lượng, disk I/O, node resources, network hoặc mirror synchronization.

Tài liệu Atlassian có KB clone chậm do LDAP **Follow referrals**, và KB cache bị tắt khi BITBUCKET_HOME thiếu disk space. Chỉ Data Center administrator mới nên thay cấu hình LDAP/cache/server; không tự điều chỉnh tham số server từ client.

## 8. Lỗi thường gặp khi tối ưu clone

| Lỗi/triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Pipeline không tìm thấy commit | Shallow depth không đủ, force push làm commit unreachable hoặc build quá cũ | Kiểm tra commit/ref; tăng depth/full khi còn history |
| Push sang remote khác báo `shallow update not allowed` | Remote không nhận shallow history | Dùng full clone cho step push theo KB |
| Release notes thiếu tags | Clone không lấy tags hoặc depth nông | Fetch tags và full history cho release step |
| `git describe` trả version khác mong đợi | Không có tag/history cần thiết | Lấy full history/tags, xác minh tag |
| `git pull` lấy nhánh ngoài dự kiến | Không chỉ định ref/branch trong CI | Fetch và checkout ref tường minh |
| CI tốn thời gian tải LFS ở mọi step | Global `lfs: true` | Tắt global, bật theo step hoặc pull include |
| Tắt clone làm step lỗi | Script vẫn đọc source hoặc chạy Git | Chỉ tắt clone ở step không cần source |
| Sparse checkout nhưng network không giảm | Vẫn tải Git objects trước checkout | Phân biệt working tree với partial clone |
| Clone lại nhiều lần trên máy dev | Workflow xóa local clone thường xuyên | Reuse clone, fetch, worktree |
| Repo vượt 2 GB | Binary/build artifacts/history tích tụ | Git LFS, artifact registry, history maintenance |
| Push vượt 4 GB bị từ chối | Bitbucket Cloud repository limit | Giảm repository size theo runbook |
| Git LFS pull thất bại | Thiếu Git LFS/auth/storage hoặc path filter sai | Kiểm tra LFS installation, credential và pattern |
| Clone chậm khi tags tăng | Quá nhiều refs/tags | Kiểm kê và dọn theo retention |
| Mirror không đồng bộ | Network/certificate/primary connection | Kiểm tra mirror health và runbook |
| Cloud mirror legacy không còn được hỗ trợ | Tính năng deprecated cho cài đặt mới từ 2021 | Không tạo mới; đánh giá thay thế |
| Worktree không remove được | Worktree còn thay đổi chưa commit hoặc branch đang dùng | Kiểm tra `git status`, commit/stash rồi remove |
| Shallow clone thiếu blame history | Chỉ lấy ít commits | Deepen/unshallow hoặc dùng full clone cho phân tích |
| BFG rewrite nhưng size chưa giảm | Object vẫn còn refs hoặc GC chưa hoàn tất | Kiểm tra refs, theo Atlassian maintenance guidance |

## 9. Thiết kế chuẩn cho ba nhóm sử dụng

### 9.1. Developer workstation

| Nhu cầu | Baseline |
| --- | --- |
| Clone lần đầu | Full clone cho repo phát triển thường xuyên; shallow/single branch cho task ngắn |
| Nhiều branch song song | Git worktree |
| Monorepo | Sparse checkout theo thư mục cần; kiểm tra network impact |
| Binary assets | Git LFS và pull chọn lọc |
| Cập nhật hằng ngày | Fetch/prune và switch; không reclone vô cớ |
| Authentication | SSH key hoặc Git Credential Manager, không token trong URL |
| Disk | Kiểm tra object store, worktree và LFS local cache |
| Release/debug | Full history/tags cần thiết |

### 9.2. CI/CD trên Bitbucket Pipelines

| Nhu cầu | Baseline |
| --- | --- |
| Build/test thường | Depth 2–50 theo công cụ |
| Changelog/release | Full depth + tags ở step riêng |
| Không dùng source | `clone.enabled: false` |
| Binary cần cho test | LFS per-step hoặc include |
| Dependencies | Pipelines caches |
| Chuyển kết quả giữa steps | Artifacts |
| Push sang remote khác | Đánh giá shallow/full history |
| Rerun commit cũ | Kiểm tra force push và depth |
| Giảm chi phí | Không clone/LFS ở mọi step nếu không cần |

### 9.3. Nhóm phân tán theo site

| Nền tảng | Baseline |
| --- | --- |
| Bitbucket Cloud mới | Repo nhỏ, LFS đúng chỗ, CI shallow, local clone reuse |
| Bitbucket Cloud mirror legacy | Xác định unsupported status, owner và kế hoạch thay thế |
| Bitbucket Data Center | Đánh giá Smart Mirroring/mirror farms gần remote sites |
| CI nhiều site trên DC | Dùng mirrors cho clone/fetch load khi kiến trúc phù hợp |
| Mọi nền tảng | Đo network/auth/refs/pack/checkout riêng; có fallback và runbook |

## 10. Bài thực hành A — So sánh full clone và shallow clone

**Chỉ sử dụng repository sandbox hoặc bản clone công khai được phép.** Không tạo tải lớn lên repository production.

### Nhiệm vụ

1. Clone branch `main` bình thường vào thư mục `clone-full`.
2. Clone cùng branch với `--depth 1 --single-branch` vào `clone-shallow`.
3. Đo thời gian từng lệnh trong cùng điều kiện.
4. So sánh `git count-objects -vH`, `git rev-list --count --all` và kích thước working tree.
5. Thử `git log --oneline -100` ở cả hai clone.
6. Dùng `git fetch --deepen=50 origin main` trên shallow clone.
7. Kiểm tra `git rev-parse --is-shallow-repository`.
8. Ghi rõ bytes/time/history có thay đổi ra sao.
9. Giải thích khi nào full clone vẫn cần thiết.
10. Không push/force push từ clone thử nghiệm.

### Bảng kết quả

| Chỉ số | Full clone | Shallow depth 1 |
| --- | --- | --- |
| Thời gian clone | Ghi số đo | Ghi số đo |
| Git objects | Ghi số đo | Ghi số đo |
| Commit có thể duyệt | Ghi số đo | Ghi số đo |
| Working tree size | Ghi số đo | Ghi số đo |
| `git log -100` | Đầy đủ nếu đủ history | Có thể thiếu |
| `is-shallow-repository` | false | true |

**Tiêu chí đạt:** Giải thích được shallow clone chủ yếu giảm lịch sử tải về, không làm mất các file hiện tại cần checkout.

## 11. Bài thực hành B — Tối ưu Pipelines clone theo từng step

### Cấu hình thử

~~~yaml
clone:
  depth: 2
  lfs: false

pipelines:
  default:
    - step:
        name: Source validation
        script:
          - test -f README.md
          - echo "Run unit tests here"

    - step:
        name: Release metadata
        clone:
          depth: full
        script:
          - git fetch --tags
          - git describe --tags --always
          - git log --oneline -20

    - step:
        name: Notification
        clone:
          enabled: false
        script:
          - echo "Notify using an approved integration"
~~~

### Nhiệm vụ

1. Giải thích depth 2 được áp dụng cho step nào.
2. Vì sao release metadata step dùng full depth?
3. Vì sao notification step tắt clone?
4. Nếu integration test cần LFS, cấu hình ở đâu?
5. Nếu release step không có tags, bổ sung hành động nào?
6. Vì sao không bật `clone.lfs: true` toàn cục theo thói quen?
7. Kiểm tra Pipelines build setup log để đo thời gian clone.
8. Ghi lại thời gian trước/sau, không so sánh run trên các điều kiện khác nhau.

### Tiêu chí đạt

- Không tắt clone ở step cần source.
- Không full clone tất cả steps chỉ vì một bước cần tags.
- Không bỏ qua LFS file mà integration test phụ thuộc.
- Hiểu cache dependency không giảm Git clone bytes.

## 12. Bài thực hành C — Lập kế hoạch cho nhóm phân tán

### Tình huống

~~~text
Bitbucket deployment: Data Center
Primary: Singapore
Remote engineering teams: Europe, North America
Repository: monorepo ~1.8 GB
LFS assets: ~8 GB
CI builds: tập trung ở cả ba vùng
Clone time từ site xa: 18 phút
Clone time trong LAN gần primary: 2 phút
~~~

### Nhiệm vụ

1. Phân tích clone chậm có thể đến từ RTT, repository size, LFS hay CI concurrency.
2. Đề xuất có nên thử Smart Mirroring ở site xa không và điều kiện license/HTTPS.
3. Vẽ primary/mirror topology.
4. Chỉ ra mirror là read-only và auth/permissions được delegate về primary như thế nào.
5. Xác định cách push về upstream.
6. Đề xuất monitor mirror sync, capacity và failover.
7. Tách CI load sang mirror/farm nếu phù hợp.
8. Đề xuất Git LFS, history cleanup và clone depth cho các Pipelines steps.
9. Nếu sản phẩm thực tế là Bitbucket Cloud mới, vì sao không cài Smart Mirroring Cloud mới?
10. Viết runbook fallback clone khi mirror không khả dụng.

### Tiêu chí đạt

- Không nhầm Smart Mirroring Data Center với tính năng Cloud legacy.
- Không xem mirror là nơi lưu trữ độc lập để push trực tiếp.
- Có đường fallback và monitoring.
- Có kế hoạch tối ưu repo/CI thay vì chỉ thêm hạ tầng.

## 13. Câu hỏi tự kiểm tra

1. Git clone tạo ra những thành phần nào trong local repository?
2. Năm giai đoạn chính của clone là gì?
3. Clone khác fetch và pull như thế nào?
4. Shallow clone giảm điều gì và không giảm điều gì?
5. `--single-branch` và `--no-tags` dùng để làm gì?
6. Làm thế nào lấy thêm history cho shallow clone?
7. Khi nào nên dùng full history?
8. Vì sao shallow clone có thể làm thiếu merge base hoặc release tags?
9. Mặc định Pipelines clone depth là bao nhiêu?
10. Những thuộc tính nào điều khiển Pipelines clone behavior?
11. Khi nào dùng `clone.enabled: false`?
12. `clone.lfs: true` toàn cục có thể gây vấn đề gì?
13. Cache và artifacts có thay thế Git clone không?
14. Vì sao `git pull` không chỉ định branch có thể gây nhầm trong pipeline?
15. Git LFS lưu gì trong Git và file thực ở đâu?
16. Xóa file lớn ở HEAD có làm repository history nhỏ ngay không?
17. Mức repository size Atlassian khuyến nghị và hard limit Cloud là bao nhiêu?
18. Vì sao số lượng tags/refs có thể ảnh hưởng clone?
19. Git worktree giúp gì khi làm nhiều branch?
20. Sparse checkout có tự giảm bytes truyền trong mọi trường hợp không?
21. Smart Mirroring Data Center hỗ trợ nhóm phân tán như thế nào?
22. Mirror có nhận push như một remote độc lập không?
23. Smart Mirroring Cloud có còn nhận cài đặt mới không?
24. Vì sao cần phân biệt authentication delay và pack transfer delay?
25. Khi rewrite history, vì sao phải thông báo và yêu cầu clone mới?
26. Nếu build cũ không tìm thấy commit do force push, full clone có tự khôi phục được không?

### Gợi ý đáp án trọng tâm

- **Câu 4:** Giảm lịch sử Git tải về; không bỏ file hiện tại cần checkout.
- **Câu 7:** Release notes, tags, merge base, blame/bisect, lịch sử đầy đủ.
- **Câu 9:** 50 commits.
- **Câu 11:** Step không cần source repository.
- **Câu 13:** Không; cache giảm dependency downloads, artifacts truyền output giữa steps.
- **Câu 15:** Git giữ pointer; binary lưu ở LFS storage.
- **Câu 17:** Khuyến nghị dưới 2 GB, hard limit 4 GB theo tài liệu Bitbucket Cloud hiện hành.
- **Câu 20:** Không; sparse checkout chủ yếu giảm working tree, không mặc định là partial clone.
- **Câu 21:** Mirror gần site remote để clone/fetch, offload CI, sync với primary.
- **Câu 22:** Mirror là read-only; push được route/proxy về upstream theo cấu hình.
- **Câu 23:** Không; ngừng cài đặt mới từ 21/04/2021, cài đặt cũ không còn được hỗ trợ.
- **Câu 26:** Không; nếu commit không còn reachable ở remote, cần khôi phục ref/commit từ nguồn đáng tin.

## 14. Checklist trước khi thay đổi chiến lược clone

- [ ] Đã đo baseline clone trên cùng máy/site/network.
- [ ] Đã tách thời gian auth, refs, pack transfer, checkout và LFS.
- [ ] Developer clone một lần và fetch thay vì reclone liên tục.
- [ ] Shallow clone chỉ dùng cho workflow không cần history sâu.
- [ ] Có kế hoạch deepen/unshallow khi cần tags, merge base hoặc release history.
- [ ] Không dùng `--no-tags` cho tác vụ phụ thuộc release tags.
- [ ] Sparse checkout không bị nhầm với partial clone/network savings.
- [ ] Worktree được dùng khi cần nhiều branches thay cho nhiều clones độc lập.
- [ ] Pipelines depth được đặt phù hợp theo từng step.
- [ ] Full history chỉ bật ở step thực sự cần.
- [ ] Clone disabled chỉ cho step không cần source.
- [ ] LFS chỉ được tải ở steps cần binary assets.
- [ ] Dependency cache và build artifacts được thiết kế riêng với Git clone.
- [ ] Không dùng `git pull` ngầm định để thay đổi commit mà pipeline đang build.
- [ ] Repo không lưu build artifacts, dependencies hoặc media không phù hợp.
- [ ] File lớn được xử lý bằng LFS/artifact registry và push-size controls.
- [ ] History rewrite có backup, freeze, approval, communication và fresh-clone plan.
- [ ] Tags/refs được kiểm kê, không xóa release tags còn được sử dụng.
- [ ] Cloud Smart Mirroring legacy được nhận diện đúng trạng thái hỗ trợ.
- [ ] Data Center Smart Mirroring có owner, HTTPS, monitoring, sync và fallback.
- [ ] Có thời gian clone mục tiêu và theo dõi CI build setup sau thay đổi.

## Tài liệu Atlassian chính thức

- [Bitbucket Cloud — Clone a repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-repository/): clone qua SSH/HTTPS và SourceTree.
- [Bitbucket Cloud — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): Pipelines depth, enabled, lfs, global/step-level behavior và mặc định depth 50.
- [Atlassian Git tutorial — Git clone](https://www.atlassian.com/git/tutorials/setting-up-a-repository/git-clone): shallow clone, branch, tags và các lựa chọn Git clone.
- [Atlassian Git tutorial — Handle big repositories](https://www.atlassian.com/git/tutorials/big-repositories): shallow clones và repository history lớn.
- [Bitbucket Cloud — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): khuyến nghị dưới 2 GB, giới hạn 4 GB, large commits, Git LFS và artifact storage.
- [Bitbucket Cloud — Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/): backup và rewrite history an toàn.
- [Bitbucket Cloud — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): pointer files, storage và quy trình LFS.
- [Bitbucket Cloud — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs): clone/fetch performance và storage.
- [Atlassian KB — Pipeline shallow update not allowed](https://support.atlassian.com/bitbucket-cloud/kb/pushing-to-a-remote-git-repository-from-a-bitbucket-pipeline-build-fails-with-error-shallow-update-not-allowed/): full clone khi push tới remote không nhận shallow updates.
- [Atlassian KB — Commit not found in Pipelines shallow clone](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-cloud-pipelines-build-with-the-error-message-the-commit-could-not-be-found-in-the-cloned-repository-this-can-be-caused-by-using-force-push-or-not-having-a-deep-enough-clone/): force push, build cũ và depth 50.
- [Atlassian KB — Bitbucket Cloud clone/pull slowness](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-general-ui-cloning-or-pulling-slowness/): tags/empty refs và chẩn đoán clone chậm.
- [Bitbucket Cloud — Use Smart Mirroring](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-mirroring-for-bitbucket-cloud/): Smart Mirroring Cloud deprecated cho cài đặt mới từ 21/04/2021.
- [Bitbucket Cloud — Work with Smart Mirroring](https://support.atlassian.com/bitbucket-cloud/docs/work-with-bitbucket-smart-mirroring/): clone/fetch từ mirror legacy và push về primary.
- [Bitbucket Data Center — Smart Mirroring](https://confluence.atlassian.com/bitbucketserver/smart-mirroring-776640046.html): mirrors, mirror farms, clone/fetch từ site gần và tải CI.
- [Bitbucket Data Center — Set up a mirror](https://confluence.atlassian.com/bitbucketserver/set-up-a-mirror-776640052.html): license, HTTPS, cấu hình mirror.
- [Atlassian KB — Git clone taking a long time in Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-is-taking-a-long-time-to-complete/): xác thực/LDAP referral có thể gây chậm.
- [Atlassian KB — Git clone/pull becoming slower in Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-clone-or-pull-becoming-slower-for-repositories/): SCM cache và dung lượng BITBUCKET_HOME.

> **Ghi nhớ:** Tối ưu clone hiệu quả bắt đầu bằng **đo đúng bottleneck**. Developer nên tái sử dụng local clone, dùng worktree và chỉ giới hạn history khi phù hợp. CI nên dùng **depth/LFS/clone enabled theo từng step**. Repository cần tránh binary và artifacts không phù hợp; dùng Git LFS hoặc artifact storage khi cần. Với nhóm phân tán, **Smart Mirroring là lựa chọn cho Bitbucket Data Center**, còn Smart Mirroring Cloud là tính năng legacy đã ngừng nhận cài đặt mới từ năm 2021. Không hy sinh lịch sử, khả năng tái lập hay quyền truy cập chỉ để giảm vài phút clone.
