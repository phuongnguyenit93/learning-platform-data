# Giảm tệp sinh tự động và dữ liệu nhị phân trong lịch sử Git

> **Mô-đun:** `COLLABORATION_BITBUCKET` — quản lý cộng tác phát triển trên Bitbucket bằng workspace, repository Git, phân quyền, nhánh, pull request/code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để kiểm soát thay đổi mã và phát hành nhóm.  
> **Chương:** Dữ liệu và hiệu năng.  
> **Nền tảng:** **Bitbucket Cloud** và Git. Không áp dụng nguyên xi cách quản trị garbage collection trên Bitbucket Data Center. Tên workspace, repo, file, số liệu đo, commit SHA đều là ví dụ **giả định**, không phải thao tác trên repository thật.  
> **Cảnh báo:** Viết lại lịch sử Git là thay đổi **có tính phá vỡ**: thay commit SHA, ảnh hưởng PR, tags, chữ ký, clone/fork và CI. Các lệnh rewrite/force push chỉ dành cho **bản sao lab hoặc quy trình được owner phê duyệt và sao lưu**, tuyệt đối không thử tùy tiện trên production.  
> **Mốc tài liệu tham khảo:** tháng 12/2026. Giới hạn dung lượng, Git LFS quota và tính năng plan có thể thay đổi; đối chiếu **Repository settings**, plan/billing và tài liệu Atlassian hiện hành trước khi xử lý.

## Mục tiêu học tập

Học xong bài này, người học có thể:

1. Giải thích vì sao file build, dependency caches và binary nặng **làm tăng repository, fetch/clone, CI và chi phí**, dù sau đó đã được xóa khỏi nhánh chính.
2. Phân biệt **working tree**, **index (staging)**, **commit history**, **Git objects/packs**, **refs**, **remote Bitbucket storage** và **Git LFS storage**.
3. Nhận diện đối tượng nên bỏ tracking (ví dụ `dist/`, `target/`, `node_modules/`, `*.log`) và ngoại lệ nên giữ (lockfile, source, test fixtures, một số wrapper binaries).
4. Viết và kiểm tra `.gitignore` phù hợp từng stack; hiểu rằng `.gitignore` **không xóa file đã tracked** và **không xóa lịch sử**.
5. Dùng `git ls-files`, `git status`, `git check-ignore`, `git rm --cached` để **ngừng theo dõi** file ở các commit tương lai mà không xóa file khỏi working tree hiện tại.
6. Đo kích thước bằng `git count-objects -vH`, `git ls-tree -r --long HEAD`, phân tích large blobs trong **toàn bộ lịch sử** với `git filter-repo --analyze` và không nhầm kích thước local với kích thước remote.
7. Lựa chọn đúng giữa **ngừng tracking**, **sửa commit chưa push**, **rewrite lịch sử**, **Git LFS**, **Pipelines artifacts**, **Bitbucket Packages**, registry/container store hoặc object storage bên ngoài.
8. Chuẩn bị kế hoạch rewrite có **freeze, owner approval, mirror backup, dry-run lab, branch/tag inventory, kiểm tra kết quả và phối hợp đồng đội re-clone**.
9. Hiểu cách `git filter-repo`, BFG Repo-Cleaner hoặc `git lfs migrate` thao tác với historical blobs; các điểm cần kiểm chứng của từng công cụ.
10. Giải thích vì sao Bitbucket Cloud giữ **internal PR refs**, có thể cần Atlassian Support hỗ trợ **server-side garbage collection**, và vì sao không được hứa chắc remote size giảm ngay.
11. Tối ưu Pipelines mà không chuyển các generated files thành source, không làm mất artifacts phục vụ release, kiểm toán và rollback.
12. Thiết kế prevention gates, checklist giám sát, troubleshooting, runbook recovery, bài lab và tiêu chí nghiệm thu có thể kiểm chứng.

## 1. Vấn đề: file hiện tại nhỏ nhưng Git repository vẫn lớn

Git là **hệ quản lý phiên bản**. Nó ghi nhận nhiều phiên bản file bằng **objects** (blob, tree, commit, tag) và các mối quan hệ giữa chúng. Xóa một binary khỏi commit mới nhất không đồng nghĩa Git tự xóa binary khỏi **lịch sử các commit trước**.

Ví dụ repo `checkout-api-training` có lịch sử:

```text
Commit A: source code 3 MB
    |
Commit B: commit nhầm target/service.jar (250 MB)
    |
Commit C: sửa service.jar, commit phiên bản mới (260 MB)
    |
Commit D: xóa target/service.jar, thêm .gitignore

Ở HEAD của D:
    target/service.jar không còn trong tree hiện tại.

Nhưng trong history:
    B và C vẫn tham chiếu các blob JAR cũ.
    clone đầy đủ vẫn có thể tải những objects đó.
```

Kể cả `git status` sạch và tree hiện tại không có JAR, repository vẫn có thể cồng kềnh do **các commit đã có**.

### 1.1. Các nguồn tăng dung lượng phổ biến

| Nhóm | Ví dụ | Vì sao không nên commit tùy tiện |
| --- | --- | --- |
| Build output | `dist/`, `build/`, `target/`, `out/`, `*.class`, `*.o` | Tạo lại được từ source và toolchain; mỗi lần build có thể sinh blob mới |
| Dependency installs/cache | `node_modules/`, `.venv/`, `__pycache__/`, `.gradle/caches/`, `.m2/repository/` | Nhiều file, version biến động, làm clone/PR nặng |
| IDE/local state | `.idea/workspace.xml`, `.vscode/settings.local`, `*.iml`, `.DS_Store` | Máy cá nhân khác nhau; diff không có giá trị review |
| Log/report tạm | `*.log`, `coverage/`, `test-results/`, `*.tmp` | Sinh lại từng lần CI; nên lưu dưới artifact retention hợp lý |
| Packages phát hành | `*.jar` (bản đã build), `*.whl`, `*.nupkg`, `*.tgz` | Nên đưa vào package registry có version và quyền |
| Docker image/archive | `app-image.tar`, `*.oci` | Đưa vào container registry, không Git history |
| Dataset/media lớn | `training-video.mp4`, `full-dataset.csv`, `*.psd` | LFS hoặc object storage theo nhu cầu versioning, privacy |
| Database dump/backup | `db-backup.sql.gz`, `dump.bak` | Dữ liệu nhạy cảm; backup store có encryption, retention, IAM |
| Secrets/config local | `.env`, `service-account.json`, key files | **Vấn đề bảo mật**; cần revoke nếu từng commit, không chỉ cleanup |

**Không xóa theo đuôi file một cách mù quáng.** File `gradle/wrapper/gradle-wrapper.jar` có thể là thành phần của Gradle Wrapper cần commit; thư viện test fixture `fixtures/reference-image.png` có thể cần có trong Git/LFS; `package-lock.json`, `pnpm-lock.yaml`, `poetry.lock` thường **nên track** để build tái lập.

### 1.2. Ba biểu hiện hiệu năng bị ảnh hưởng

- **Developer:** clone/fetch lâu, disk cao, checkout/rebase chậm và review nhầm noise generated files.
- **CI/CD:** Pipelines phải fetch nhiều dữ liệu, lãng phí thời gian/mạng; scanner mất thời gian trên output và caches vô nghĩa.
- **Quản trị:** Bitbucket Cloud repo gần hạn mức; người dùng gặp lỗi push; chuyển đổi repo/fork/backup khó; duplicate storage ở nhiều forks và clones.

Dữ liệu nhị phân không tự “xấu”; vấn đề là **đặt sai storage và lifecycle**. LFS/artifact/package registry giải quyết các nhu cầu khác nhau.

## 2. Bốn lớp lưu trữ phải phân biệt

```mermaid
flowchart TD
    WORK["Working tree: file trên máy developer"] --> INDEX["Git index: file đang staged"]
    INDEX --> HEAD["Git commits/trees: snapshot phiên bản"]
    HEAD --> OBJECT["Git objects/packs: blobs lịch sử"]
    OBJECT --> BB["Bitbucket Cloud Git storage"]
    HEAD --> PTR["Git LFS pointer (text nhỏ)"]
    PTR --> LFS["Git LFS object store riêng"]
    CI["Pipelines build + test"] --> ART["Pipelines artifacts/CI reports"]
    CI --> PKG["Packages / container registry"]
    CI --> OBJ["External object storage/backup"]
```

| Lớp | Chứa gì | Lệnh/chính sách ảnh hưởng |
| --- | --- | --- |
| Working tree | File hiện hữu trong thư mục local | Xóa file, build lại, checkout |
| Index | Những gì sẽ vào commit tiếp theo | `git add`, `git rm --cached` |
| HEAD/current tree | Trạng thái file tại commit mới nhất | Commit xóa file khỏi cây hiện tại |
| Historical Git objects | Blob của **mọi commit còn reachable** | Rewrite refs/history, GC khi unreferenced |
| Git LFS | Binary objects và pointer text trong Git | `git lfs track`, `git lfs migrate`, LFS quota |
| CI artifacts | File từ một Pipeline run, có retention | `artifacts`, storage/TTL policy |
| Package registry | Phiên bản thư viện/image để consumers pull | Publish/retention/auth/permissions |
| External object store | Datasets, backups, media hoặc model assets | Versioning, encryption, IAM/retention |

### 2.1. File bị ignore khác file đã tracked

- `.gitignore` quy định **untracked file nào Git nên bỏ qua**.
- Nếu file đã nằm trong index/commit, `.gitignore` **không tự bỏ tracking**.
- `git rm --cached` xóa khỏi **index**, nhưng giữ file trên máy đang thao tác.
- Commit thay đổi này làm file **không còn ở tree commit mới nhất**, nhưng **old commits vẫn chứa blob**.
- Muốn xóa một blob khỏi **mọi commit liên quan**, phải cân nhắc **rewrite Git history** và xử lý mọi refs.

### 2.2. "Giảm size" cần xác định size nào

```text
Working directory          800 MB   (node_modules + build output)
Local .git directory       1.6 GB   (objects, packs, refs, reflogs)
Bitbucket reported repo    2.4 GB   (Git refs + hidden PR refs)
Git LFS storage            3.0 GB   (bộ đếm dung lượng riêng)
Pipelines artifacts        theo run/retention riêng
```

Tất cả số liệu là **ví dụ**; không được cộng/mặc định bằng nhau.

- `git count-objects` đo local object database, **không** đo tổng LFS hay toàn bộ remote refs.
- `git ls-tree` đo file snapshot HEAD, **không** đo lịch sử.
- Bitbucket Cloud có internal refs giữ PR diffs mà local clone không thấy.
- LFS storage/cost có quota và cơ chế dọn riêng; giảm Git objects không tự giảm LFS usage.

## 3. Lập danh mục trước khi dọn

Chia dữ liệu thành bốn nhóm theo **khả năng tái tạo** và **yêu cầu kiểm toán**:

| Quyết định | Loại dữ liệu | Nơi lưu phù hợp |
| --- | --- | --- |
| **Ignore / rebuild** | Transpiled output, cache, coverage tạm | Local working tree/Pipelines cache |
| **Artifact per run** | JUnit XML, coverage HTML, release candidate ZIP phục vụ build | Pipelines artifacts với retention/permissions |
| **Package / image release** | JAR/WHL/npm/NuGet, Docker OCI image | Bitbucket Packages hoặc registry đã duyệt |
| **Binary phải version cùng source** | Fixture ảnh/media cần kiểm thử tái lập | Git LFS (nếu quota/compatibility phù hợp) |
| **Large independent data / backup** | Video lớn, dataset, DB backups | S3/Blob/Nexus/Artifactory/object store đã duyệt |

### 3.1. Bộ câu hỏi cho từng file

1. File do người viết hay **tool tự sinh**? Sinh lại được từ source và lockfile không?
2. Có cần **code review diff** của nó không?
3. Nếu xóa khỏi Git history, có làm mất dữ liệu duy nhất hoặc chứng cứ release không?
4. Binary có cần **gắn version với commit** hay chỉ cần artifact của một build?
5. Có chứa secrets, customer data hoặc intellectual property hạn chế chia sẻ không?
6. Consumer nào đang dùng URL/path hiện tại?
7. Chi phí storage, bandwidth, retention và backup của lựa chọn thay thế?
8. Có cần hỗ trợ build offline hoặc khả năng tái tạo trong 5 năm không?
9. Có branch/fork/tag nào còn giữ binary không?
10. Release/artifact phải đạt policy ký số, SBOM, vulnerability scan hay immutable digest không?

**Không coi “file lớn hơn 100 MB thì xóa khỏi Git” là quy tắc tuyệt đối**; có thể file là đầu vào độc nhất có compliance retention. Trước tiên xác định trách nhiệm và điểm lưu thay thế.

## 4. Bước đo: repository lớn do đâu?

### 4.1. Kiểm tra Bitbucket Cloud UI và limits

Ở **Repository settings / Repository details** (nhãn UI có thể thay đổi), xem repository size, cảnh báo và giới hạn file push.

Theo [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/):

| Điều kiện Atlassian công bố | Ý nghĩa |
| --- | --- |
| Nên giữ mỗi repository **dưới 2 GB** | Khuyến nghị hiệu năng, không phải hard cap |
| Bitbucket Cloud repository **4 GB limit** | Khi đạt/vượt giới hạn, push bị hạn chế/chặn |
| Cảnh báo từ khoảng **2 GB** | Repo đã đạt một nửa hard limit |
| **Block pushes with files over 100 MB** | Repository Advanced setting, **bật mặc định** theo Atlassian |
| Workspace **Free 1 GB total repository storage** | Giới hạn cấp workspace khác với riêng repo; đối chiếu plan |

Các mức này là thông tin tài liệu hiện hành được kiểm tra, không phải lời hứa không đổi vĩnh viễn. **Đừng tắt giới hạn file 100 MB để bypass policy** khi chưa xem liệu LFS/artifact store là giải pháp đúng hơn.

Khi trên **4 GB**, một số lệnh thêm dữ liệu sẽ bị từ chối; Atlassian hướng dẫn trường hợp cần **undo last push** để quay lại dưới ngưỡng, rồi mới cleanup. Không tự áp dụng `git reset --hard`/force-push vào nhánh production mà chưa xác định phạm vi commit và đồng đội.

### 4.2. Lệnh đo chỉ đọc

Chạy trong **clone làm việc đã được phép**, không cần token quyền admin:

```bash
# Repo có sạch hay không (đặc biệt trước thao tác bảo trì):
git status --short
git branch --show-current

# Dung lượng object database tại máy này, KHÔNG phải remote size:
git count-objects -vH

# Đếm các tracked files và xem file build có bị lẫn:
git ls-files
git ls-files -- 'dist/' 'build/' 'target/' 'node_modules/'

# File, kích thước blob (bytes) trong HEAD hiện tại, KHÔNG phải mọi history:
git ls-tree -r --long HEAD

# Kiểm tra .gitignore rule (không sửa file):
git check-ignore -v --no-index 'build/app.jar'
```

**Lưu ý:**

- Với `git check-ignore -v`, nếu có quy tắc `!` phủ định, việc match không nhất thiết nghĩa file đang bị ignore; đọc cả rule.
- `--no-index` giúp kiểm tra ignore pattern **ngay cả khi file hiện tracked**, một tình huống mặc định `check-ignore` có thể không hiển thị.
- `git ls-tree -r --long HEAD` cho thấy file/tree hiện tại; Git chưa cho biết 250 MB JAR ở commit hai năm trước chỉ bằng lệnh này.
- `git count-objects -vH` trên clone thường không tính đầy đủ remote-only/hidden PR refs; khi cần so sánh, mirror clone có thể lấy thêm branch/tag refs.
- Tránh in nội dung file nhạy cảm bằng `git show` hoặc gửi full object paths vào ticket công khai.

### 4.3. Phân tích lịch sử có thể chứa large blobs

Công cụ cộng đồng [git-filter-repo](https://github.com/newren/git-filter-repo) có chế độ **phân tích chỉ đọc**:

```bash
# Chỉ trong bản clone nghiên cứu/lab, đã được phép lưu metadata trên máy.
# Cần cài git-filter-repo theo hướng dẫn dự án trước.
git filter-repo --analyze
```

Lệnh sinh báo cáo dưới `.git/filter-repo/analysis/` trong clone; mô tả historical paths, renamed paths, sizes by path/extension/blob IDs. **Không xóa history** khi chỉ dùng `--analyze`. Về sau, nếu chọn rewrite, nên làm trên **một bản clone khác hoàn toàn đã backup**, không trên clone đang làm feature.

### 4.4. Điều cần đo và lưu báo cáo

| Chỉ số trước cleanup | Giá trị cần ghi | Dùng làm gì |
| --- | --- | --- |
| Repository size từ Bitbucket UI | MiB/GiB, timestamp, plan | So remote reported size sau cleanup |
| `git count-objects -vH` trên mirror/clone | size-pack, count, in-pack | So local object DB |
| Total tracked files hiện tại | Số path, top build dirs | Noise trong repo |
| Largest historical blobs | Path, blob ID, raw size, repo refs | Chọn target thật |
| Git LFS usage | Storage/quota hiện hành | Dự báo migration |
| Number of branches/tags | Ref inventory | Tránh sót lịch sử bị tham chiếu |
| PRs và release tags còn hoạt động | IDs và owners | Đánh giá blast radius rewrite |
| Clone/CI duration | Baseline và môi trường đo | Đánh giá hiệu năng sau |
| Dependencies on generated files | Build/release consumers | Tránh cleanup gây outage |

**Không** dùng số liệu “size giảm 80%” chỉ từ `du -sh .git` ở một clone shallow: clone shallow không chứa toàn bộ lịch sử nên không so sánh công bằng.

## 5. Ngăn commit mới bằng .gitignore

`.gitignore` là phương án **ít rủi ro nhất** để ngăn dữ liệu sinh mới lọt vào lịch sử. Nên đưa vào repo theo PR, giải thích ngoại lệ, chạy checks trước merge.

### 5.1. Ví dụ .gitignore cho repo nhiều ngôn ngữ

```gitignore
# JS/TS dependency installs and build outputs
/node_modules/
/dist/
/build/
/coverage/
*.tsbuildinfo

# Java/Maven/Gradle outputs and caches
/target/
.gradle/
/out/
*.class

# Python caches and virtual environments
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.mypy_cache/

# Logs, temporary files, local IDE state
*.log
*.tmp
.DS_Store
.idea/workspace.xml
.vscode/*.local.json

# Sensitive local overrides (do not rely on ignore as secret protection)
.env
.env.*
!.env.example

# Do NOT ignore lockfiles just because they are generated:
# package-lock.json, pnpm-lock.yaml, poetry.lock, Cargo.lock policy-specific.
```

**Quan trọng:** slash đầu `/dist/` chỉ khớp thư mục ở **cấp gốc** tương ứng file `.gitignore` đó, không khớp mọi `packages/web/dist/` trong monorepo. Nếu muốn bỏ qua ở các package con, thiết kế pattern dựa trên tree thật (ví dụ `dist/` không có dấu slash đầu và kiểm tra thử), tránh bỏ nhầm `docs/dist/` cố ý versioned.

### 5.2. Không dùng pattern quá rộng

| Pattern mạo hiểm | Rủi ro | Cách thay |
| --- | --- | --- |
| `*.jar` | Có thể bỏ `gradle-wrapper.jar` bắt buộc | Ignore `target/`, `build/libs/` cụ thể; exception được review |
| `*.json` | Bỏ `package.json`, lockfile, config | Chỉ exclude generated JSON theo folder |
| `*.png` | Bỏ test fixtures, documentation | Chọn thư mục output; file cần version dùng LFS |
| `**/*.yaml` | Mất IaC/config cần code review | Chỉ ignore manifest do build sinh theo path |
| `.env*` không có exception | Bỏ cả template `.env.example` | Dùng `!.env.example` đã kiểm tra |
| `/build/` | Không khớp `packages/a/build/` | Thiết kế theo monorepo |
| `*.bin` | Có thể bỏ binary fixture/firmware source | Tách folder có owner hoặc LFS |

**Không dùng `.gitignore` để “bảo vệ secret”**: nó không kiểm soát file đã tracked, không ngăn người có quyền chạy `git add -f` và không thay secret scanning, branch restrictions hay token governance.

### 5.3. Xác minh trước khi commit

```bash
# File đang được Git theo dõi dù đã thêm ignore rule?
git ls-files -- 'dist/' 'target/' 'node_modules/'

# Xem rule nào khớp một path, kể cả khi đang tracked:
git check-ignore -v --no-index -- 'dist/app.bundle.js'

# Xem những file Git đang ignore (có thể nhiều):
git status --ignored --short

# Xem file thay đổi trước khi tạo PR:
git diff -- .gitignore
```

Nếu `git ls-files` vẫn liệt kê binary, **file đang tracked**, hãy chuyển sang bước ngừng theo dõi bằng `git rm --cached`.

## 6. Ngừng track file đã commit, giữ file local

Với file build không cần version nữa, có thể bỏ khỏi index **ở commit mới**, không rewrite history.

### 6.1. Ví dụ có kiểm soát

Giả sử `dist/` và `target/` là **100% generated outputs** đã được owner xác nhận, không chứa dữ liệu duy nhất.

```bash
# Trước tiên sửa .gitignore và review những file sẽ bị ảnh hưởng.
git ls-files -- 'dist/' 'target/'
git status --short

# CHỈ trong branch lab và sau khi đã xác nhận paths:
git rm -r --cached -- dist/ target/

# Xem staged deletion; local file vẫn còn trong working directory hiện tại.
git diff --cached --stat
git diff --cached --name-status
git status --short

# Add file ignore và tạo commit trên branch làm việc:
git add .gitignore
git commit -m "Stop tracking generated build outputs"
```

**Không copy lệnh `git rm -r --cached -- dist/ target/` nếu trong các folder này còn file cần lưu.** Kiểm tra `git ls-files` và owner trước; nếu không có path được tracked, `git rm` có thể báo pathspec không khớp.

### 6.2. Vì sao --cached quan trọng?

- `git rm --cached path`: xóa path khỏi **index**, giữ bản file trong working tree hiện tại.
- `git rm path`: xóa khỏi **index lẫn working tree**, dễ gây mất dữ liệu chưa sao lưu.
- Sau khi commit và push PR được merge, **clone mới** sẽ không checkout file bị bỏ tracking; developer khác có thể thấy file tracked bị loại bỏ khi pull và phải build lại.
- `.gitignore` giữ generated file không quay lại trong những commit kế tiếp **trừ khi người dùng cố ý force-add hoặc rule bị đổi**.
- **Historical blobs vẫn còn**. Lệnh này chủ yếu giảm kích thước **current tree/noise tương lai**, không đảm bảo remote Git storage giảm.

### 6.3. Phân biệt ba trạng thái

| Tình huống | `.gitignore` | `git rm --cached` + commit | Rewrite history |
| --- | --- | --- | --- |
| File chưa từng commit | **Đủ** để bỏ qua | Không cần | Không |
| File tracked, muốn ngừng từ bây giờ | Không đủ một mình | **Đúng lựa chọn** | Không bắt buộc |
| File lớn trong các commit đã push từ lâu, muốn gỡ khỏi toàn history | Ngăn tái phát | Chỉ bỏ bản hiện tại | **Cần cân nhắc** |
| Secret đã lộ trong Git history | Không sửa leak | Không vô hiệu secret | Có thể cần sau khi **revoke issuer** |
| File phải được version cùng code | Không nên ignore | Không nên remove | Cân nhắc Git LFS với migration có kế hoạch |

## 7. Khi nào không nên rewrite Git history?

Không phải repo lớn nào cũng cần rewrite. Rewrite có chi phí rất cao với cộng tác Git.

**Nên ưu tiên không rewrite** khi:

- Repo vẫn dưới giới hạn và chi phí/clone time chấp nhận được.
- Generated files chủ yếu mới bắt đầu xuất hiện, có thể ngăn tái phát bằng ignore và review.
- Có nhiều PR mở, forks hoặc tags release được ký, CI/report/artifacts gắn SHA cũ.
- Không có đủ quyền/khả năng freeze development và backup/rollback.
- Có yêu cầu lưu chứng cứ/supply-chain provenance không cho phép đổi commit IDs tùy ý.
- Chưa biết chính xác blob nào gây lớn hoặc còn refs nào tham chiếu.
- Mục tiêu chỉ muốn clone nhanh hơn cho CI: có thể dùng shallow clone/caching phù hợp **mà không thay remote history**.

### 7.1. Chọn mức can thiệp nhỏ nhất

```mermaid
flowchart TD
   A["Repo chậm hoặc quá lớn"] --> B{"Chỉ do output untracked hiện tại?"}
   B -- "Có" --> IGNORE[".gitignore + local cleanup hợp lệ"]
   B -- "Không" --> C{"Generated files đang tracked?"}
   C -- "Có" --> UNTRACK["git rm --cached + PR"]
   C -- "Không/đã xử lý" --> D{"Lịch sử còn blobs lớn?"}
   D -- "Không" --> OTHER["Xem clone depth, caches, CI/network"]
   D -- "Có" --> E{"History rewrite có cần thiết/được duyệt?"}
   E -- "Không" --> ALT["Giữ history; đưa artifact mới ra storage khác"]
   E -- "Có" --> BACKUP["Freeze + mirror backup + trial clone"]
   BACKUP --> CHOOSE{"Giữ binary trong version control?"}
   CHOOSE -- "Có" --> LFS["LFS migration có kế hoạch"]
   CHOOSE -- "Không" --> REWRITE["filter-repo / BFG history cleanup"]
   LFS --> VERIFY["Verify refs, clones, LFS, Bitbucket remote"]
   REWRITE --> VERIFY
```

**Một cách sạch hơn để giải quyết vấn đề hiệu năng hiện tại** không đồng nghĩa đã xóa lịch sử nhạy cảm. Với incident **secret đã lộ**, revoke/rotate credential là nhiệm vụ bảo mật đầu tiên; history cleanup chỉ là một phần xử lý tiếp theo.

## 8. Chuẩn bị một đợt dọn lịch sử an toàn

**History rewrite** không phải thao tác vệ sinh thông thường. Đây là **migration** cần người chịu trách nhiệm, change window, rollback, đánh giá PR và CI.

### 8.1. Điều kiện phải PASS trước khi rewrite

| Hạng mục | Yêu cầu | Bằng chứng |
| --- | --- | --- |
| Owner/approval | Repo owner, release/DevOps owner duyệt phạm vi | Change ticket và approver |
| Baseline | Đã đo remote size, local object size, largest blobs | Metrics có timestamp |
| Scope | Biết path/file types phải xóa và path phải giữ | Danh sách đã review |
| Freeze | Devs và CI bots tạm dừng push vào refs liên quan | Change-window notice / permissions |
| Backup | **Mirror backup** độc lập, kiểm tra refs và lưu an toàn | Hash, backup path, access controls |
| Git LFS | Có backup cả LFS objects nếu đang dùng LFS | LFS object inventory/fetch backup |
| Open PRs | Owner của PR biết tác động, có kế hoạch tái tạo | PR IDs / source branch owner |
| Forks/clones | Có danh sách các clone/automation có thể push history cũ | Communication plan |
| Tags/release | Refs, signed tags và SHA phụ thuộc downstream | Release/artifact mapping |
| CI/deploy | Jobs chạy trên SHA nào, bị pause và restore ra sao | Run ID, last trusted SHA |
| Policy | Biết branch restrictions và quyền force push | Admin/approver plan |
| Trial | Rewrite được **test trên bản clone/repo lab**, không đụng origin production | Before/after metrics & tests |
| Rollback | Biết khi nào abort, ai rollback và restore từ đâu | Written recovery runbook |
| Support | Biết khi nào cần Atlassian Support GC/hidden PR refs | Ticket/escalation owner |

**STOP** khi backup chưa xác minh, có người chưa push thay đổi cần giữ, không xác định được PR refs/tags hoặc chưa có quyền thay protected branch. Không dùng `git push --force` để “xem có được không”.

### 8.2. Backup Git refs bằng mirror clone

Trong bài thực hành **không cần và không được sao chép một repository production** sang môi trường không được phê duyệt. Với repo lab đã được cấp quyền:

```bash
# URL LAB, tuyệt đối không nhúng token vào URL.
git clone --mirror \
  https://bitbucket.org/acme-lab/checkout-api-training.git \
  checkout-api-training-backup.git

# Bản mirror là bare repo. Kiểm tra ref inventory, object health và size.
cd checkout-api-training-backup.git
git show-ref
git count-objects -vH
git fsck --full
```

Sau đó **sao lưu nguyên vẹn thư mục mirror sang vị trí khác**, có version/backup manifest, restricted access, hash và chính sách bảo vệ. **Không chạy filter-repo hoặc BFG trực tiếp trên backup duy nhất**. Tạo một **bản clone làm việc riêng** để thử.

**Đặc biệt:** nếu repository đã dùng Git LFS, Git mirror **không tự đảm bảo mang theo mọi LFS object payloads** chỉ vì Git refs có đủ. Chủ trì migration phải kiểm tra cách sao lưu **LFS object store** riêng, chẳng hạn bằng LFS-aware client và `git lfs fetch --all` trong môi trường được phép, rồi thử phục hồi; không coi mỗi pointer trong Git là bản backup ảnh/dataset thực.

### 8.3. Ghi mốc trước và sau

```text
Change ID: GIT-SIZE-LAB-142
Workspace / repository:
Source URL (without credentials):
Last stable branch HEAD SHA:
Branch refs count / tag refs count:
Open PRs / release tags / fork owners:
Mirror backup location (restricted):
LFS object backup verified? Yes/No/Not applicable
Before size (Bitbucket UI, time UTC):
Before objects (git count-objects -vH):
Largest historical paths / sizes:
Excluded paths:
Required preserved paths:
Tool/version:
Dry-run clone location:
Lab test verdict:
Planned maintenance window:
Approver / rollback owner:
```

Cần backup cả **CI/build/release metadata** ở nơi policy yêu cầu: SHA sau rewrite có thể khác, URL commit cũ không còn truy cập được như trước.

### 8.4. Tại sao phải thông báo mọi người tạm dừng push?

Trong khi một bên đang rewrite:

- Developer khác có thể push commit trên graph cũ.
- Bot version bump có thể ghi tag/file mới.
- Fork có thể merge old-history vào branch mới.
- Open PR bị đổi base và diff hiển thị sai.
- CI webhook trigger có thể chạy trên SHA không còn hợp lệ.

**Không chỉ gửi một tin nhắn:** cần **tạm hạn chế quyền push và jobs tự động** trong change window theo quy trình, đồng thời lên kế hoạch mở lại sau khi fresh clones được xác minh.

## 9. git-filter-repo: xóa đường dẫn hoặc blobs không cần thiết trong lịch sử

**`git-filter-repo`** là công cụ cộng đồng để rewrite Git history; Atlassian có KB dùng nó khi file trùng tên nằm ở nhiều thư mục hoặc cần xóa **một path cụ thể**. Rewrite có thể phá vỡ SHA, tags, refs và branches. Phải có backup, sandbox và phiên bản công cụ được kiểm duyệt.

### 9.1. Chọn phạm vi xóa theo path, không theo suy đoán

Giả sử repo lab có:

```text
checkout-api-training/
├── src/
├── docs/
│   └── build-notes.md          (cần giữ)
├── target/
│   └── checkout.jar            (generated)
├── dist/
│   └── bundle.js               (generated)
├── fixtures/
│   └── reference-image.png     (cần giữ)
└── .gitignore
```

Yêu cầu: **xóa history của thư mục `target/` và `dist/` tại repo root**, giữ `docs/` và `fixtures/`. Không dùng `--strip-blobs-bigger-than 10M` khi muốn giữ test fixtures >10 MB; size threshold sẽ ảnh hưởng cả file hợp lệ.

### 9.2. Ví dụ chỉ thực thi trên bản clone rewrite LAB

```bash
# TRƯỚC KHI DÙNG: clone lab sạch, backup riêng, hiểu repo structure.
# Chạy trong bản clone dành riêng cho việc REWRITE, không trên backup.
# Đây là LỆNH PHÁ HỦY GIT HISTORY CỦA BẢN CLONE HIỆN TẠI:
git filter-repo \
  --path target/ \
  --path dist/ \
  --invert-paths
```

- `--path target/` và `--path dist/` xác định path cần loại.
- `--invert-paths` có nghĩa **giữ tất cả trừ các paths này**.
- Nếu bỏ nhầm `--invert-paths`, lịch sử mới **chỉ còn** các paths được liệt kê — rủi ro cực lớn.
- Paths được hiểu **từ repo root**, cần rà cả tên cũ sau rename (`target-old/`, `out/`).
- Toàn bộ commits có liên quan được viết lại, SHA đổi; một số tags/chữ ký có thể bị ảnh hưởng.
- `git-filter-repo` có **fresh-clone safety check** và mặc định có thể **xóa remote `origin`** sau rewrite để ngăn push nhầm. Đừng thêm `--force` chỉ để vượt safety check mà chưa hiểu vì sao nó dừng.

### 9.3. Phân tích kết quả trong clone rewrite

```bash
# Read-only checks sau rewrite trong CLONE lab:
git show-ref
git count-objects -vH
git fsck --full

# Liệt kê history còn nhắc path bị xóa hay không:
git log --all --name-only --format= -- target/ dist/

# HEAD vẫn có source cần giữ?
git ls-tree -r --name-only HEAD
```

Kỳ vọng `git log ... -- target/ dist/` không còn phản ánh file đó trong **refs được rewrite**. Tuy nhiên **không** xem output rỗng một lệnh như chứng cứ duy nhất: cần kiểm tra toàn bộ branches/tags, rename paths, commit/author identities, git notes, tree và tests.

### 9.4. Nếu chỉ xóa theo threshold kích thước

`git-filter-repo` có tùy chọn **strip large blobs** (xem tool manual), nhưng cần cẩn trọng:

- Loại object theo size có thể xóa cả dữ liệu hợp lệ cùng kích thước.
- Nếu nhánh nào vẫn reference blob lớn, cần kiểm tra toàn bộ history.
- Không nên đặt threshold đúng bằng mốc 100 MB của Bitbucket push policy mà không xem những file đó phục vụ việc gì.
- Nên dùng report `--analyze` để chọn paths/IDs chính xác, sau đó thử rewrite trong lab.

**Phương án khuyến nghị cho generated directories:** path-based rewrite với danh sách được review, thay vì xóa mọi blob lớn.

### 9.5. Lựa chọn git-filter-repo khi có file cùng tên

Ví dụ:

```text
generated/preview.png      (xóa khỏi lịch sử)
tests/fixtures/preview.png (giữ)
docs/preview.png           (giữ)
```

Công cụ dựa vào **basename** như BFG `--delete-files preview.png` có thể xóa không đúng phạm vi. Với `git-filter-repo --path generated/preview.png --invert-paths`, mục tiêu cụ thể hơn. Luôn kiểm tra rename history và các thư mục tương đương trước khi rewrite.

Nguồn: [How to remove a file from history when multiple files share a name](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-a-file-from-the-repository-history-when-there-are-multiple-files-with-the-same-name/), [git-filter-repo manual](https://github.com/newren/git-filter-repo/blob/main/Documentation/git-filter-repo.txt).

## 10. BFG Repo-Cleaner: khi muốn loại file lớn hoặc một nhóm basename

Atlassian có hướng dẫn **BFG Repo-Cleaner** cho việc giảm size và migration LFS. BFG là **công cụ bên thứ ba**, Atlassian nêu rõ **không hỗ trợ trực tiếp** công cụ này; người thực hiện chịu trách nhiệm backup và tác động rewrite.

### 10.1. Ví dụ trên bản clone lab riêng

```bash
# Java + BFG đã được cài/kiểm duyệt; KHÔNG chạy lên production.
# Chạy từ thư mục cha của một MIRROR CLONE DÀNH RIÊNG CHO REWRITE:
java -jar bfg.jar --strip-blobs-bigger-than 100M \
  checkout-api-training-rewrite.git
```

Điều này minh họa lựa chọn blob size threshold **100 MB**. Với BFG, **latest commit/HEAD có thể được bảo vệ** theo chế độ mặc định; nếu binary nặng vẫn còn ở tip tree, phải loại khỏi current tree theo quy trình trước, không nghĩ BFG chắc chắn xóa nó.

BFG còn có lựa chọn xóa theo basename (`--delete-files`). Cần cực kỳ cẩn thận với file cùng tên ở nhiều thư mục. Dùng `git-filter-repo` khi cần chỉ định một đường dẫn/nhóm path chi tiết.

### 10.2. Sau BFG, vì sao cần xử lý reflogs/GC?

Viết lại commits có thể để các objects cũ chưa được thu gom do local refs/reflogs. Khi đã **xác minh backup và rewrite lab**, tài liệu Atlassian đưa ra thao tác cleanup:

```bash
# CHỈ CHO BẢN REWRITE LAB SAU BACKUP; thao tác này prune objects cũ.
git reflog expire --expire=now --all
git gc --prune=now
```

**Không chạy `git gc --prune=now` trên bản backup duy nhất** hoặc một checkout đang chứa chứng cứ lịch sử. `git gc` trên local clone **không chạy GC trên Bitbucket Cloud remote**. Không dùng `--aggressive` mặc định khi không cần; có chi phí CPU/disk lớn.

### 10.3. Đánh giá BFG so với filter-repo

| Tiêu chí | BFG Repo-Cleaner | git-filter-repo |
| --- | --- | --- |
| Mục tiêu tốt | Loại big blobs theo size/basename, migration workflow | Lọc paths/globs/regex, rename, phân tích lịch sử |
| Yêu cầu môi trường | Java + JAR BFG | Git + tool git-filter-repo (cài theo docs) |
| Phân tích trước | Kết hợp lệnh Git/scripts ngoài | `git filter-repo --analyze` built-in |
| Latest commit | Có thể được bảo vệ, cần dọn current tree | Tùy filter options, phải kiểm tra tip tree |
| Tác động lịch sử | Viết lại, đổi SHA | Viết lại, đổi SHA |
| Kết quả remote | Vẫn cần xử lý refs/GC Bitbucket | Vẫn cần xử lý refs/GC Bitbucket |
| Phạm vi hỗ trợ | Third-party; Atlassian hướng dẫn có disclaimer | Third-party; Atlassian có KB áp dụng |
| Lời khuyên | Lab + backup + scope review | Lab + backup + scope review |

**Không thử hai công cụ cùng lúc trên một bản clone** rồi đoán thao tác nào gây thay đổi; tạo clone/lab riêng và ghi command/version ở mỗi thử nghiệm.

## 11. Git LFS: đưa binary cần giữ ra khỏi Git object history

**Git Large File Storage** giữ **pointer text** trong Git và lưu nội dung binary ở **object store LFS riêng**. LFS phù hợp khi cần **version binary cùng commit** nhưng không muốn mỗi binary version nặng nằm trong Git packfiles.

### 11.1. Ví dụ LFS tracking cho file mới

```bash
# Trong REPOSITORY LAB có Git LFS client:
git lfs install --local

# Chọn CHÍNH XÁC file types cần version:
git lfs track "*.psd"
git lfs track "tests/fixtures/*.mp4"

# Quy tắc được ghi vào .gitattributes.
git diff -- .gitattributes
git lfs track
git add .gitattributes
git commit -m "Track selected large binary assets with Git LFS"
```

Khi một file **mới** khớp pattern được add/commit sau đó, Git LFS clean filter thay binary bằng pointer trong Git:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:0123456789abcdef...    (ví dụ rút gọn, không phải hash thật)
size 34567890
```

`oid` là hash của nội dung LFS object và `size` là kích thước nội dung, khác với dung lượng pointer text. Developer/CI clone thường cần cài Git LFS và tải được LFS objects; chỉ nhận pointer mà không tải payload có thể làm test/build fail.

### 11.2. Điều Git LFS track KHÔNG làm

`git lfs track "*.psd"` **chỉ thiết lập xử lý cho file mới hoặc file được Git add lại phù hợp**, không tự chuyển **mọi commit cũ** sang LFS. Nếu PSD 1 GB đã được commit trong năm 2024, clone đầy đủ vẫn có thể chứa old Git blobs.

Theo [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/), để chuyển large files **đã có trong history** phải dùng công cụ **rewrite history**.

### 11.3. Git LFS migrate import cho lịch sử (LAB ONLY)

Atlassian có KB sử dụng `git lfs migrate import` thay BFG, đặc biệt khi BFG báo lỗi memory/buffer trên repository lớn.

```bash
# BẢN CLONE REWRITE LAB RIÊNG + BACKUP ĐÃ XÁC MINH:
# CẢNH BÁO: sẽ REWRITE LỊCH SỬ và thay commit SHAs.
git lfs migrate info --everything
git lfs migrate import \
  --include="*.psd,*.mp4" \
  --everything
```

- `--include` là **danh sách patterns** đã được owner phê duyệt; không dùng `*` để chuyển cả source code.
- `--everything` yêu cầu xử lý phạm vi refs lớn (branches/tags được client nhìn thấy); phải hiểu ảnh hưởng và pause writes.
- Lệnh rewrite **không tự xóa external LFS objects** đã upload trước đó; storage accounting riêng.
- Cần test với clone khác: `git lfs ls-files`, tải LFS contents, build/test, và xác minh Git packfile giảm.
- Trước khi push Git rewritten refs, đảm bảo LFS objects được upload đầy đủ qua client/permissions thích hợp, nếu không clone mới có pointer nhưng tải payload thất bại.
- Không chạy trên mirror backup **duy nhất** hoặc repo production không có maintenance window.

Nguồn: [Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/).

### 11.4. Git LFS không phải storage miễn phí vô hạn

Atlassian có **Git LFS storage allowance riêng theo plan**. Tài liệu [Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) liệt kê mức tham khảo **Free 1 GB, Standard 5 GB, Premium 10 GB** cho Git LFS và mua thêm theo đơn vị dung lượng. **Không tự cộng Git LFS allowance vào Git repository 4 GB hard limit**.

Lưu ý vận hành:

- Tính cả **những phiên bản binary lịch sử** khi ước lượng LFS migration.
- Kiểm tra LFS quota trong workspace/repository UI và billing plan hiện hành, **không chỉ tổng size binary đang checkout**.
- Git LFS cần endpoint/network/token có quyền; runner/cloud CI có thể cần proxy/CA riêng.
- Dọn LFS objects phải theo tài liệu chính thức: **xóa object LFS trên remote có thể làm các pointer Git cũ không tải được**, gây hỏng khả năng khôi phục lịch sử.
- LFS có giới hạn/client compatibility; không dùng nó thay object store cho mọi dataset/backup tùy ý.

### 11.5. So sánh Git LFS và artifact/registry

| Nhu cầu | Chọn | Vì sao |
| --- | --- | --- |
| Image fixture phải đổi theo source commit | **Git LFS** | Pointer trong commit liên kết version |
| JAR tạo từ CI mỗi commit | **Pipelines artifact hoặc package registry** | Sinh lại/phiên bản phát hành, không cần Git history |
| Docker image triển khai | **Container registry** | Digest/tag, pull/deploy, registry policies |
| Dataset rất lớn, độc lập với source | **Object storage** | IAM, lifecycle, capacity và cost kiểm soát riêng |
| Source JavaScript/Java/Python thông thường | **Git bình thường** | Text diff/review có giá trị |
| Dependency cache `node_modules` | **Ignore + CI cache** | Không cần versioned |
| DB backup chứa dữ liệu thật | **Backup/object store chuyên dụng** | Encryption, retention, restore testing |
| Product release cần reproducibility | Package registry + metadata SHA/digest/SBOM | Phân phối artifacts có kiểm soát |

**Packages** khác **Git LFS**: Packages quản lý một package/version theo protocol registry, không thay Git pointer semantic cho binary fixture. Với Bitbucket Cloud Packages, phải xác minh plan Standard/Premium, organization link và quota riêng theo tài liệu.

## 12. Push sau rewrite: không có lệnh một dòng an toàn cho mọi repo

**Tại sao không đưa ra `git push --mirror --force` như “bước cuối mặc định”?** Vì có thể thay/xóa refs trên remote theo mirror state; hosted provider có refs đặc biệt; branch restrictions/CI/deployments/PRs có thể bị ảnh hưởng. Quy trình phải do người được ủy quyền thiết kế theo từng repo.

### 12.1. Trước lúc push

1. **Xác nhận freeze còn hiệu lực** và không có người/bot push refs cũ.
2. So danh sách branches/tags trước-sau, verify **content cần giữ** và object history cần bỏ.
3. Build/test trên **bản checkout của lịch sử mới**, không phải chỉ trong bare clone.
4. Nếu dùng LFS, xác nhận **tất cả LFS payloads** cần thiết đã có backup và remote sẵn sàng nhận chúng.
5. Kiểm tra signed tags/commits, branch rules, merge checks, PRs mở, webhook trigger, CI status mapping và release SHA.
6. Xác minh có permission và **cơ chế exception theo change window** nếu protected branch không cho force-push.
7. Có người phê duyệt độc lập và rollback owner ở trạng thái sẵn sàng.
8. Với repo có hidden PR refs hoặc size gần 4 GB, **liên hệ Atlassian Support trước** nếu cần biết cách GC/storage accounting.
9. Chuẩn bị thông báo đến người dùng về fresh clone và old SHA mappings.
10. **Không** push bằng developer credential có scope Admin ngoài phạm vi cần thiết.

### 12.2. Lệnh được mô tả, không chạy đại trà

```text
CÁC THAO TÁC BÊN DƯỚI CHỈ LÀ THỨ TỰ THIẾT KẾ CHANGE:
- Push lại những branches đã rewrite được xác nhận trong change plan.
- Push lại những tags phải update một cách có kiểm soát.
- Không mirror-delete các refs chưa được đánh giá.
- Nếu remote policy chặn force update, dừng và nhờ repo admin xử lý
  theo exception được phê duyệt; không vô hiệu safeguards âm thầm.
- Test fresh clone từ Bitbucket sau khi push.
- Verify CI status, PR diffs, release tags và LFS payloads.
- Chỉ sau đó mới mở lại quyền push cho nhóm.
```

Atlassian có KB viết ví dụ `git push --force` sau BFG; đó là **minh họa workflow có backup và freeze**, không phải lệnh an toàn cho mọi repository. Với repo thực tế có nhiều refs, việc thao tác phải dựa vào change plan cụ thể.

### 12.3. Vì sao thường phải clone lại?

Mỗi commit sau điểm bị rewrite có **SHA mới**. Clone cũ của developer vẫn giữ:

- Local branches dựa trên graph cũ.
- Reflogs và unreachable objects cũ.
- Pull request refs, local tags hoặc commit SHAs cũ.
- Các scripts/CI caches tham chiếu old history.

Nếu developer chạy pull/merge/push từ clone cũ, **old history có thể được đưa trở lại remote**. Phải:

1. Thông báo “không merge old branches trực tiếp”.
2. Đóng/tái tạo PRs đang mở theo source SHA mới và diff đã review.
3. **Fresh clone** sau khi migration hoàn tất và LFS tải được.
4. Cherry-pick/rebase các **thay đổi còn cần** theo kế hoạch đã kiểm chứng, không mang back những blobs bị loại.
5. Cập nhật CI/bot clones, release references, signed tags và deployment manifests.
6. Đối soát old→new SHA mapping cho audit khi được phép.

### 12.4. Ký số và provenance bị ảnh hưởng

Rewriting Git commits thay hash vì commit content/parent khác. Hệ quả:

- Chữ ký commit/tag trước đó có thể không còn khớp.
- Build statuses/Code Insights gắn **old SHA** không tự chuyển sang SHA mới.
- Release note liên kết commit cũ có thể không mở được như trước.
- Artifact đã build có provenance trỏ SHA cũ; phải quyết định có rebuild/sign lại hay lưu mapping/audit evidence.
- PR merge checks, code owners approval và protected branch policy cần được kiểm chứng lại trên refs mới.

**Đừng sửa history nhạy cảm rồi âm thầm xem toàn bộ approvals cũ như đã được chuyển sang graph mới.** Việc tái xét cần có chủ sở hữu và bằng chứng.

## 13. Bitbucket Cloud: vì sao Git history sạch nhưng remote size không giảm?

Đây là **điểm khác biệt quan trọng nhất** giữa dọn một local Git clone và dọn repository **đã có pull requests trên Bitbucket Cloud**.

### 13.1. Hidden refs giữ merged pull request history

Theo [Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/) và [Use BFG to migrate to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/):

- Bitbucket Cloud có thể giữ **references đến old commits** không hiện ra trong local clone thông thường.
- Những internal refs này giúp giữ **diff của pull requests đã merge**.
- Sau khi developer rewrite các branch/tags nhìn thấy được, server vẫn có thể còn **old objects reachable** qua hidden PR refs.
- Do đó **local `.git` size có thể giảm** đáng kể trong khi **Bitbucket UI remote size chưa giảm tương xứng**.
- Atlassian Support có thể cần xác định và dọn **server-side references/garbage collection**.
- Việc xóa refs phục vụ lịch sử PR có thể **làm mất dữ liệu lịch sử PR diffs**. Cần xác nhận mức chấp nhận mất dữ liệu và người phê duyệt trước khi yêu cầu Support.

**Không xem “Git history rewrite thành công local” là tương đương “toàn bộ remote Git objects đã được xóa khỏi Bitbucket Cloud”.**

### 13.2. Quy trình đối soát local ↔ remote

| Bước | Cần xác minh | Ai thực hiện |
| --- | --- | --- |
| 1 | Branch/tag refs trong rewrite clone đã đúng phạm vi | Git maintainer |
| 2 | Large blobs không còn reachable trong rewritten refs | Git maintainer |
| 3 | LFS payloads (nếu migrate) pull được bằng fresh client | CI/LFS owner |
| 4 | Rewritten branches/tags đã được đẩy theo change plan | Repo Admin/maintainer |
| 5 | Fresh clone từ Bitbucket nhận được lịch sử đã cập nhật | Developer độc lập |
| 6 | CI build/scan và PR review hoạt động | CI/reviewer owner |
| 7 | Repo size trong Bitbucket UI theo thời gian | Workspace/Repo Admin |
| 8 | Nếu remote size không giảm, xem hidden refs/GC | Atlassian Support phối hợp Admin |
| 9 | Tác động tới historical PR diffs được phê duyệt | Governance/release owner |
| 10 | Log/ticket xác nhận kết quả và số đo cuối | Incident/change owner |

### 13.3. Git garbage collection local khác GC server

```text
Local rewrite clone:
  git filter-repo / BFG / git lfs migrate
  -> remove old refs/reflogs
  -> git gc (LOCAL)
  -> git count-objects size-pack giảm

Bitbucket Cloud remote:
  rewritten branches/tags được push
  -> server vẫn có thể có hidden PR refs
  -> old objects vẫn reachable từ hidden refs
  -> remote reported size có thể không đổi nhiều
  -> cần Support đánh giá GC/refs, có rủi ro mất historic PR diff
```

Atlassian mô tả một số trường hợp **garbage collection tự động** sau khi undo push vượt giới hạn hoặc khi repository vẫn trên ngưỡng sử dụng cao sau rewrite. Tuy vậy, cơ chế này **không bảo đảm** tất cả hidden references bị loại đúng mục tiêu; một số trường hợp cần **Support chạy GC**. Không chạy `git gc` trên máy developer rồi kết luận server-side đã thu dọn.

### 13.4. Khi nào liên hệ Atlassian Support?

- Đã rewrite đúng và **fresh clone đo nhỏ**, nhưng Bitbucket reported size còn cao.
- Server từ chối push do **4 GB repository limit** dù local đã loại blobs.
- Có PR diffs cũ, hidden refs hoặc recovery questions cần xác minh.
- Cần đánh giá lịch sử PR có thể mất nếu remove internal refs.
- Dung lượng/LFS storage accounting lệch sau migration.
- Chính sách branch/protected refs làm việc chuyển đổi không thực hiện được dù đã có approved change window.

Gửi ticket với **đủ thông tin, không lộ secrets**:

```text
Workspace/repository URL:
Bitbucket plan:
Repo size BEFORE and AFTER (UI + UTC timestamps):
Local mirror size before/after via git count-objects -vH:
History rewrite method and tool version:
Paths/blob size categories removed (redact sensitive filenames):
Whether LFS migrate was performed:
Branch/tag count, existing PR history:
Outcome of fresh clone and git fsck:
Exact push/GC errors (sanitized):
Business constraints regarding loss of historical PR diffs:
Approval and maintenance window:
```

Atlassian Support **không thể bảo đảm** lấy lại mọi PR metadata nếu tổ chức chọn xóa refs; phải hiểu trade-off trước khi thực hiện.

### 13.5. Dữ liệu cũ vẫn có thể tồn tại ngoài server

Ngay cả khi Bitbucket Cloud đã dọn Git objects:

- Developer có thể có **old clones**.
- Forks, mirrors, CI caches hoặc backup services có thể giữ history cũ.
- Đối tác đã tải source có thể giữ bản sao.
- Artifacts, package registries hoặc deployment images có thể chứa binary.
- Với secret đã lộ, attacker có thể đã ghi lại giá trị.

Vì vậy **rewrite + remote GC không phải công nghệ thu hồi mọi bản sao**, và tuyệt đối không thay revoke secret ở issuer. Việc xóa cứng phải có data-retention/privacy review theo chính sách.

## 14. Tối ưu Bitbucket Pipelines mà không nhét build output vào Git

Mục tiêu hợp lý là source repository **tinh gọn**, trong khi CI vẫn có đủ output để kiểm thử, release và điều tra sự cố.

### 14.1. Vai trò của Git, cache, artifact và registry

| Dữ liệu | Nên đặt ở đâu? | Thời hạn/điều kiện |
| --- | --- | --- |
| `package.json`, lockfile, `pom.xml`, source/tests | Git | Lịch sử nguồn được review |
| `node_modules/`, dependency downloads | CI cache/local build | Cache có thể mất, phải tạo lại được |
| `dist/` sau `npm run build` | Pipelines artifact theo run | Dùng trong steps khác, retention có hạn |
| JUnit XML, coverage | Test-report artifact / Code Insights | Lưu đủ cho review/audit policy |
| Release ZIP/JAR/Wheel/NPM | Packages/artifact registry | Versioning, permissions, retention |
| Container image | Container registry | Immutable digest, policy scan |
| Large fixture binary cần version cùng code | Git LFS | Quota riêng và LFS client availability |
| Database dump/prod backup | Backup/object store | Encryption, IAM, immutable backup, retention |

**Pipelines artifacts không phải Git storage.** Upload artifact giúp các steps hoặc người có quyền lấy output của build; không biến artifact thành file versioned Git. Ngược lại, Git LFS pointer không thay thế package manager protocol hoặc release registry.

### 14.2. Ví dụ pipeline Node.js không commit build folder

Giả định repo lab có `package-lock.json`, npm scripts `test` và `build`; chỉ dùng template sau khi biết phiên bản Node phù hợp và đã kiểm tra `bitbucket-pipelines.yml`:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Test source without tracking dist
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
            # Verify generated output is NOT tracked by Git.
            - |
              if [ -n "$(git ls-files -- 'dist/' 'node_modules/')" ]; then
                echo "Generated files are tracked; fix .gitignore/index" >&2
                exit 1
              fi
          artifacts:
            upload:
              - name: build-output
                type: shared
                paths:
                  - dist/**

  branches:
    main:
      - step:
          name: Build release candidate
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            upload:
              - name: build-output
                type: shared
                paths:
                  - dist/**
```

**Chú thích điều kiện:**

- `npm ci` yêu cầu lockfile; nếu repo Java/Python, thay bằng lệnh thích hợp.
- `git ls-files` kiểm tra **tracking ở HEAD/index hiện tại**, **không phát hiện JAR đã bị loại khỏi history cũ**.
- `dist/**` là artifact path minh họa; file thật phải tồn tại, pattern và quyền artifact cần xác minh.
- Cache dependency **không thay thế lockfile** và không là nguồn phát hành đáng tin.
- Trên Pipelines, step được xây dựng từ checkout Git; không tự đưa thư mục build vào repo chỉ để step kế tiếp đọc — dùng artifacts/shared mechanisms phù hợp.
- Không đưa secrets/config production, token files hoặc private keys vào artifacts.
- Kết quả một build thành công không chứng minh repository đã giảm size remote; hai chỉ số khác nhau.

### 14.3. Vì sao không commit coverage hoặc compiled code?

- Test/coverage được sinh lại theo commit và tool version; nếu commit cùng output, mỗi lần sửa mã lại có thêm diff noise.
- Generated output có thể phụ thuộc OS, timestamp, tool version và làm merge conflicts khó đọc.
- Các file nhị phân khó diff và Git khó nén giữa các phiên bản khác nhau.
- Security scanner có thể tốn thêm thời gian xử lý mã generated, gây findings trùng.
- Reviewer mất tập trung khỏi source thực.
- Commit JAR/ZIP tạo rủi ro **source và artifact không khớp**; artifact registry nên có SHA/build metadata.

Tuy nhiên **vẫn có ngoại lệ**: static-site repositories hoặc SDK có yêu cầu commit generated client code. Nếu output cố ý versioned để được consumer dùng, ghi rõ rationale, owner, regeneration script và policy size; không bỏ track máy móc.

### 14.4. Với Pipelines hoặc runner cần clone nhanh

Đôi khi vấn đề chính là **clone strategy**, không phải repo history:

- Sử dụng **shallow clone depth** phù hợp khi job chỉ cần HEAD, sau khi xác minh tool không cần full history (Sonar analysis, release versioning, changelog có thể cần commits cũ).
- Với submodule, kiểm tra `submodules`/auth/clone depth/paths riêng.
- Có thể cache dependencies hoặc Docker layers theo runner type nhưng tránh cache secrets.
- Không download dữ liệu lớn ở mọi job nếu có trusted artifact/cache hợp lệ.
- Git LFS có thể tải payload theo checkout/smudge; với job không cần binary, có thể sử dụng LFS download strategy phù hợp, **nhưng job cần file thật phải tải đủ**.
- Quan sát performance từ **cùng runner/network/Git version** trước-sau để so sánh công bằng.

**Shallow clone giảm dữ liệu một client phải tải, không làm giảm kích thước repository lưu trên Bitbucket Cloud.**

## 15. Ngăn generated files tái xuất hiện: chính sách và automation

### 15.1. Ba lớp bảo vệ

1. **Tại developer:** `.gitignore`, code review và pre-commit hooks hoặc IDE hygiene.
2. **Tại pull request:** CI check phát hiện generated files bị track và reviewer xác nhận ngoại lệ.
3. **Tại Bitbucket settings:** dùng **Block pushes with files over 100 MB** (mặc định bật theo docs), branch restrictions, merge checks và code owners theo plan.

Một hook ở `.git/hooks` là **local** và không tự được phân phối khi clone; mọi contributor phải cài hook qua script/hook manager nếu tổ chức dùng. Không coi pre-commit local là kiểm soát không thể bypass. **CI + branch restrictions/required merge checks** là lớp tập trung.

### 15.2. Kiểm tra tracked outputs trong CI (read-only)

```bash
#!/usr/bin/env bash
set -eu

# Chạy trên checkout LAB; không xóa file.
tracked="$(git ls-files -- 'dist/' 'target/' 'node_modules/' 'coverage/')"
if [ -n "$tracked" ]; then
  echo "Generated build/cache output is tracked in Git:" >&2
  printf '%s\n' "$tracked" >&2
  echo "Review .gitignore and git rm --cached on a feature branch." >&2
  exit 1
fi

echo "Tracked-output policy passed."
```

Lệnh này phù hợp với **repo có policy đã xác định các thư mục là generated**. Với monorepo, phải sửa pathspec để bao gồm các subprojects và tránh false positive cho output cố ý versioned.

**Không tự động `git rm -r` trong CI** khi phát hiện file bị track: CI nên **fail và báo feedback**, developer/owner đánh giá rồi sửa bằng PR.

### 15.3. Kiểm tra kích thước ở giai đoạn commit

Một pre-commit policy có thể chặn blob lớn ngoài LFS. Nên thiết kế:

- Chỉ xét file **được thêm/thay trong commit**, không scan cả `node_modules` chưa tracked.
- Dùng **Git index blob size** (chẳng hạn `git cat-file -s :<path>`) để đo đúng nội dung staged.
- Đặt threshold theo repository và loại file: 10 MB, 20 MB... là **quy ước nội bộ minh họa**, khác với giới hạn Bitbucket 100 MB.
- Tạo allowlist cho test fixtures/legitimate binaries, nhưng có owner và review.
- Nếu file cần version lớn, hướng dẫn Git LFS và LFS quota.
- Chặn tên/đuôi rất rủi ro theo policy, nhưng không dựa **duy nhất vào extension**.
- Nếu có secrets, dùng **secret scanning riêng**; size gate không phải security scanner.

### 15.4. Ví dụ kiểm tra staged file size cho local hook

Script **tham khảo để review**, không tự cài hook và không chạy trên repository thật trong W2. Cần Python 3, Git, và thực thi ở root repo; không gửi output ra ngoài.

```python
#!/usr/bin/env python3
"""Reject added/modified staged Git blobs larger than a training limit."""
import subprocess
import sys

LIMIT_MIB = 20  # Example policy; NOT Bitbucket's 100 MB push block.
LIMIT = LIMIT_MIB * 1024 * 1024

paths = subprocess.check_output(
    ["git", "diff", "--cached", "--name-only", "-z",
     "--diff-filter=ACMR"]
).split(b"\0")

violations = []
for raw in paths:
    if not raw:
        continue
    path = raw.decode("utf-8", errors="surrogateescape")

    # Prefer staged blob over working-tree file; handles renamed paths.
    result = subprocess.run(
        ["git", "cat-file", "-s", ":" + path],
        text=True, capture_output=True
    )
    if result.returncode != 0:
        # Never silently pass unreadable or unexpectedly missing blobs.
        print("Cannot inspect staged file:", repr(path), file=sys.stderr)
        sys.exit(2)

    size = int(result.stdout.strip())
    if size > LIMIT:
        violations.append((path, size))

for path, size in violations:
    print(
        f"File exceeds {LIMIT_MIB} MiB: {path!r} ({size} bytes)",
        file=sys.stderr,
    )
if violations:
    print("Use LFS or artifact storage after team review.", file=sys.stderr)
    sys.exit(1)

print("Staged file size check passed.")
```

**Giới hạn:**

- Đây là code mẫu có thể cần bổ sung test với **Git submodules, unusual filenames và index entries**. Không khẳng định nó xử lý mọi Git edge case.
- Nếu file đã chuyển sang LFS, staged blob trong Git chỉ là **pointer**; LFS object size phải được kiểm soát bằng policy LFS riêng.
- Tránh hard-code một ngưỡng áp dụng cho mọi repository của công ty.
- Một local hook có thể bị người dùng bỏ qua, nên cần CI/repository server enforcement theo mức rủi ro.
- Không đưa token vào stdout và không đọc file contents vô cớ.

### 15.5. Code review và ownership

Nhóm nên yêu cầu reviewer để ý các thay đổi:

| Tín hiệu PR | Điều hỏi người tạo |
| --- | --- |
| Hàng nghìn files mới | Có phải cache/dependencies/generated output? |
| Binary blob lớn | Source asset hay artifact? Có cần LFS không? |
| `package-lock.json` thay nhiều | Dependency update hợp lệ, scanner đã chạy? |
| `dist/` được commit | Có mục tiêu deliberate versioned dist không? |
| `*.jar` trong `target/` | CI artifact hay Gradle wrapper thật? |
| `.gitignore` sửa theo hướng nới | Có thể cho phép secrets/caches vào source? |
| `.gitattributes` thay LFS tracking | Người khác có Git LFS? quota và client support? |
| `git-lfs pointer` mới | LFS object upload và download thực tế có hoạt động? |
| `*.sql.gz` hoặc data dump | Dữ liệu nhạy cảm? backup policy và remediation? |
| Bất kỳ file `.env` | Secret value đã lộ? cần revoke? |

Có thể dùng code owners cho `.gitignore`, `.gitattributes`, `bitbucket-pipelines.yml` và release scripts theo khả năng Bitbucket Cloud. Không dùng `.gitignore` như công cụ thay thế permissions hoặc retention.

## 16. Case study: repository Java/Node.js phình to vì output đã commit

### 16.1. Bối cảnh giả định

Nhóm Commerce dùng Bitbucket Cloud repository `checkout-api-training`, chứa:

- Backend Java sinh `target/checkout-api.jar`.
- Frontend Node.js sinh `dist/app.js` và `node_modules/`.
- Hai binary test fixtures `tests/fixtures/sample-video.mp4` phải version cùng source.
- Git tags `v1.0.0` đến `v1.5.0`, PR đã merge, một số forks và Jenkins clone.
- Source code đang khoảng **30 MB**; Bitbucket UI reported repository size **3.2 GB**.
- CI clone trước cleanup khoảng 110 giây trên runner lab được kiểm soát.

**Mọi số liệu và tài nguyên ở đây là dữ liệu mô phỏng, không phải phép đo thực tế.**

### 16.2. Điều tra

```text
Repo size reported by Bitbucket UI: 3.2 GB
Local mirror size-pack: 2.9 GiB
Largest historical objects:
  target/checkout-api.jar versions ~ 1.3 GB total
  dist/*.js generated snapshots ~ 0.8 GB
  node_modules/ historical files ~ 0.7 GB
  tests/fixtures/*.mp4 valid fixtures ~ 0.3 GB
  Misc Git history ~ 0.1 GB

Business requirement:
  - JAR and dist are rebuilt/released via Packages/CI artifacts.
  - node_modules must never enter Git again.
  - MP4 fixture must remain versioned -> Git LFS candidate.
  - Existing release tags and PR history require owner approval.
```

**Con số cộng tổng chỉ minh họa phân bổ.** Git pack compression/deduplication, LFS pointers và Bitbucket hidden refs làm số đo từng nhóm không bằng đúng reported size.

### 16.3. Chọn biện pháp theo từng loại

| Dữ liệu | Quyết định | Lý do |
| --- | --- | --- |
| `target/` | `.gitignore` + `git rm --cached`; xem xét rewrite toàn history | Generated JAR, phát hành qua registry |
| `dist/` | `.gitignore`, bỏ tracking; artifact CI | Frontend output có thể build lại |
| `node_modules/` | Ignore/untrack, CI cache | Dependency copies nên tái tạo bằng lockfile |
| `tests/fixtures/*.mp4` | LFS tracking/migration có kế hoạch | Binary có giá trị test gắn commit |
| Source và lockfiles | Giữ Git bình thường | Review được, build reproducible |
| Release artifact JAR | Packages/artifact registry | Có version, permissions và retention |

### 16.4. Kế hoạch triển khai

**Giai đoạn 1 — prevention, không rewrite:**

1. Developer tạo PR thay `.gitignore`, đồng thời bỏ tracking output đã được xác nhận với `git rm --cached`.
2. Reviewer xem staged deletions, kiểm tra không xóa nguồn/fixture.
3. CI chạy build/test và kiểm tra không còn generated files trong `git ls-files`.
4. Merge theo branch restrictions và checks; đo noise và CI performance.
5. Đánh giá xem như vậy đã đủ đáp ứng nhu cầu chưa.

**Giai đoạn 2 — history migration nếu thật sự cần:**

1. Repository owner và governance phê duyệt downtime/rewrite, xác minh PR/tags/consumers.
2. Freeze pushes, tạo backup mirror và LFS object backup.
3. Thử `git-filter-repo` loại `target/`, `dist/`, `node_modules/` trên **clone lab**.
4. Với fixtures cần version, thử `git lfs migrate import` trên một **clone lab riêng** hoặc tích hợp vào **một kế hoạch rewrite đã test**; không chạy chuỗi lệnh không được kiểm chứng trực tiếp trên origin.
5. Verify source còn, branches/tags đúng, LFS tải được, Git fsck, build/test pass.
6. Review old→new commit mappings và tác động PR/CI/release.
7. Push rewritten refs **theo kế hoạch có quyền và rollback**, không blind mirror push.
8. Fresh clone, kiểm tra binary/CI/PR/release integrity.
9. So remote reported size; nếu chưa giảm, liên hệ Support về server GC/hidden PR refs và chấp thuận tác động PR history.
10. Developer/Jenkins/automation **fresh clone**, không merge lại old history.

### 16.5. Metrics trước và sau (giả lập)

| Chỉ số | Trước | Sau (giả lập) | Cách hiểu |
| --- | ---: | ---: | --- |
| Git objects trên mirror | 2.9 GiB | 0.6 GiB | **Chỉ local refs/objects** |
| Bitbucket Cloud reported size | 3.2 GB | 3.0 GB ngay sau push | Hidden refs/GC chưa xử lý; không coi là thất bại chắc chắn |
| Bitbucket Cloud reported size sau Support/GC | 3.0 GB | 0.9 GB | **Giả lập**, phụ thuộc refs và server |
| Git LFS storage | 0 GB | 0.5 GB | Giới hạn/billing riêng |
| Pipelines clone trên cùng runner | 110 s | 45 s | Kết quả ví dụ; phải đo ≥ nhiều lần thật |
| Tracked generated outputs | Hàng nghìn file | 0 | CI check xác nhận |
| Unit/integration test | PASS | PASS | Bắt buộc trước/sau |
| Artifact digest/version | Đã ghi | Đã đối soát | Tránh release drift |

Đây **không phải benchmark được bảo đảm**; số liệu thật sẽ thay đổi theo network, remote GC, runner, Git pack compression và lựa chọn LFS.

### 16.6. Điều gì làm kế hoạch phải dừng?

- Mirror backup không đầy đủ LFS payloads hoặc không restore được.
- BFG/filter-repo xóa nhầm file fixture, wrapper hoặc config.
- LFS quota không đủ cho toàn bộ historical versions.
- Một active PR có unrecoverable review state chưa được owner phê duyệt.
- Signed release tags/certification không chấp nhận thay SHA.
- Fresh clone không tải được LFS content hoặc tests không chạy.
- Có worker/bot vẫn push old graph trong maintenance window.
- Bitbucket remote chặn push/branch rules; cần admin/Support chứ không bypass.
- Đơn vị nghiệp vụ yêu cầu retention lịch sử PR nhưng Support cleanup có thể xóa phần dữ liệu đó.

**Kết luận case study:** Phải đo **đúng lớp dữ liệu**, tránh đưa generated outputs vào Git tiếp, và chỉ rewrite khi lợi ích đủ lớn để chấp nhận rủi ro thay lịch sử.

## 17. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/khắc phục |
| --- | --- | --- |
| Đã sửa `.gitignore` nhưng `dist/` vẫn hiện trong `git status` như tracked modifications | File đã tracked | `git ls-files`, sau review dùng `git rm --cached` |
| `git check-ignore` không in path | Path đang tracked nên mặc định không được kiểm tra | Thêm `--no-index`; xem rule/negation |
| `.gitignore` ignore cả lockfile | Pattern quá rộng | Bỏ ignore, chỉ áp dụng generated paths |
| Repo vẫn lớn sau `git rm --cached` | Historical blobs vẫn reachable | Đánh giá history rewrite, không hứa size giảm ngay |
| `git gc` local đã chạy nhưng Bitbucket size cao | Local GC không là remote GC | Xem hidden PR refs/Support |
| `git count-objects` khác Bitbucket UI | Refs/pack/LFS/hidden PR refs khác nhau | So mirror, UI và context đo |
| File build ở `packages/a/dist` vẫn tracked | Ignore `/dist/` chỉ ở root | Sửa path patterns theo monorepo |
| CI commit lại `target/*.jar` | Tool/script `git add -f` hoặc pattern sai | Rà YAML/scripts và CI gate |
| `git rm --cached` xóa output khỏi clone mới | Commit xóa path khỏi tree | CI build lại hoặc lấy artifact |
| `git rm` làm file biến mất local | Quên `--cached` | Khôi phục từ backup/commit nếu hợp lệ; dừng trước khi gây mất thêm |
| File binary cần cho test bị mất | Dọn theo extension thay vì phân loại | Restore fixture, dùng LFS nếu phù hợp |
| Git LFS track đã bật nhưng Git size không giảm | Old history chưa được migrate | `git lfs migrate`/BFG history rewrite có phê duyệt |
| LFS checkout chỉ còn pointer text | LFS client/network/token/objects thiếu | `git lfs env`, `git lfs ls-files`, fetch/pull ở client hợp lệ |
| LFS remote storage full | Quota/plan hoặc migration historical versions | Kiểm tra allowance/billing, giảm scope |
| Binary 5 GB upload thất bại | Giới hạn LFS upload hiện hành hoặc transport | Kiểm tra docs/client/version; cân nhắc object store |
| BFG bỏ qua big blob ở HEAD | Latest commit protection | Loại file khỏi current tree trước rewrite, kiểm tra tool output |
| BFG xóa nhiều file cùng tên | Filter theo basename | Dùng filter-repo path-specific |
| filter-repo không chạy vì not fresh clone | Safety check | Tạo fresh clone từ backup; không ép `--force` vô căn cứ |
| filter-repo mất remote `origin` | Mặc định có thể remove origin | Đây là safety behavior; xác minh trước cấu hình remote theo plan |
| filter-repo xóa toàn source, chỉ còn output | Quên `--invert-paths` | **Dừng**, bỏ clone thử; restore backup và sửa command |
| `git push` bị non-fast-forward từ chối | Rewrite đổi SHA | Chỉ admin theo plan có thể cho force update; không push bừa |
| Branch restriction chặn force push | Protected branch | Ngừng thao tác, dùng approved change window |
| Bitbucket trả lỗi trên 4 GB | Server repository cap | Xem hướng dẫn undo latest push hoặc Support, không cứ retry |
| `fatal: pack exceeds maximum allowed size` | Push pack quá lớn | Chia các thay đổi không cần lớn, LFS/artifacts; xem docs |
| PR diff/history biến mất sau cleanup | Hidden PR refs bị xử lý | Đối chiếu governance plan/Support và backup |
| Signed tag/commit verification fail | SHA/tag bị rewrite | Re-sign/re-release theo policy; lưu mapping |
| Build status không còn trên commit | Old SHA khác new SHA | Trigger CI mới, kiểm tra commit/ref đúng |
| Clone cũ làm repo phình lại | Old history được merge/push lại | Re-clone mọi consumer, không merge old graph |
| Migrate thành LFS, container size không giảm | CI vẫn build/tải binary khác nơi | Đo đúng Git vs LFS vs Docker/CI |
| `git fsck` local pass nhưng remote size cao | Integrity khác garbage collection | Tách verification và accounting |
| Sau cleanup, `git lfs fetch` lỗi 403 | Credential/repo LFS policy | Scopes, permissions, LFS endpoint |
| LFS object bị xóa nhưng pointer còn | Remote LFS deletion không sửa Git pointer | Restore LFS backup nếu có, không xóa tùy tiện |
| Generated output vẫn có trong PR diffs | Tracked output chưa bỏ đúng branch | Reviewer kiểm tra staging và HEAD |
| Binary release từ Git đã bị bỏ, deploy fail | Consumer dựa path cũ | Đưa artifact vào registry và sửa pipeline/release manifest |
| Giảm clone bằng shallow nhưng remote size không đổi | Shallow chỉ tối ưu client | Dùng storage migration nếu cần |
| Secret từng commit vẫn truy cập được ở fork | Rewrite không thu hồi bản sao | Revoke issuer, xử lý fork/remote/support theo policy |
| Repo rất lớn nhưng không có binary rõ | Git refs, caches, imported history, branch khác | Analyze full history/remote refs trước khi sửa |

### 17.1. Tách sai lớp trước khi chọn lệnh

```mermaid
flowchart TD
    FAIL["Repo/CI chậm hoặc push lỗi"] --> SIZE{"Bitbucket reported Git size cao?"}
    SIZE -- "Không" --> CI["Tối ưu clone depth, cache, network"]
    SIZE -- "Có" --> NOW{"Tracked output ở current HEAD?"}
    NOW -- "Có" --> CUR["Fix ignore/index qua PR"]
    NOW -- "Không/đã sửa" --> HIST{"Historical large blobs?"}
    HIST -- "Không" --> REFS["So refs, hidden PR refs, GC/Support"]
    HIST -- "Có" --> PLAN["Backup, freeze, review rewrite necessity"]
    PLAN --> TEST["Thử trên clone/repo lab"]
    TEST --> VALID{"History, refs, tests, LFS đều đúng?"}
    VALID -- "Không" --> BACK["Discard test clone; sửa plan"]
    VALID -- "Có" --> APPROVE["Approved migration/Support plan"]
```

## 18. Runbook phục hồi khi cleanup thất bại

### 18.1. Nếu chỉ sai .gitignore hoặc git rm --cached trên feature branch

1. **Không force-push** hoặc sửa history nếu chưa cần.
2. Xem `git status` và `git diff --cached --stat`; biết file nào thay đổi.
3. Nếu chưa commit, dùng cách khôi phục index/working tree phù hợp từ repository hoặc backup theo Git version và policy; tránh `git reset --hard` khi còn thay đổi chưa lưu.
4. Sửa `.gitignore` với pattern chính xác.
5. Tạo commit mới trên branch lab/feature, test và mở PR.
6. Nếu commit đã push và chỉ là file không nhạy cảm, thường có thể **revert hoặc commit sửa mới**, không cần rewrite toàn history.
7. Nếu secret đã lộ, **revoke issuer** dù có revert.

### 18.2. Nếu rewrite clone chứa lỗi

- **Dừng trước khi push**.
- Đối chiếu branch/tag inventory, paths đã xóa và những file cần giữ.
- Không cố sửa thủ công từng SHA trong một clone đã bị lọc sai.
- Bỏ clone thử, **restore từ mirror backup**, sửa filter arguments và chạy lại trial.
- Chạy Git integrity check, build/test và LFS verification.
- Nếu mất LFS payload trong backup, chưa thể tiếp tục migration; phải khôi phục LFS object backup trước.

### 18.3. Nếu lịch sử rewrite đã được đẩy lên Bitbucket rồi phát hiện lỗi

1. Tạm dừng pushes và deployments theo change/incident policy.
2. Ghi chính xác những branches/tags đã thay và timestamp.
3. Xác định phạm vi ảnh hưởng tới CI, PR, forks, LFS, releases và existing clones.
4. Dựa vào **backup mirror đã xác minh**, lập kế hoạch restore những refs được phép.
5. Phối hợp Repo Admin/Atlassian Support nếu branch rules, server GC hoặc hidden refs liên quan.
6. **Không** force-push backup lên origin theo phản xạ khi còn người/bot đang thay đổi refs; có thể ghi đè công việc hợp lệ.
7. Tái kiểm chứng PR/CI/release SHA, artifact digest, branch protections và permissions.
8. Gửi hướng dẫn fresh clone/sync cho mọi consumer và đóng sự cố khi đã có evidence.

### 18.4. Khi nào cần ngừng tối ưu và chấp nhận repository mới?

Có thể cân nhắc tạo repo mới với source clean history **sau approval** nếu:

- Repository cũ có quá nhiều signed tags, PR refs và retention obligations không thể rewrite an toàn.
- Dọn hidden refs có nguy cơ xóa lịch sử cần kiểm toán.
- Git history cũ có giá trị lưu trữ pháp lý nhưng không cần cho build mới.
- Cần tách monorepo lớn thành những repo với owner/security boundary độc lập.
- CI/consumers có thể chuyển sang URL mới theo kế hoạch, không làm gián đoạn release.

**Đây không phải “xóa repo cũ cho nhẹ”.** Phải xác định nơi lưu archive, retention, access controls, mappings, Git tags và cách xử lý dữ liệu nhạy cảm trong history cũ. Không dùng repo mới để trốn trách nhiệm audit/data privacy.

## 19. Bài thực hành: giảm build outputs an toàn trong repo lab

### 19.1. Điều kiện và giới hạn

**Chỉ dùng repo được tạo cho bài lab**, không copy thông tin nguồn của tổ chức ra chỗ khác, không push lên remote production. Các lệnh `git filter-repo`, BFG hoặc `git lfs migrate` **không bắt buộc thực hiện**; có thể hoàn thành bằng cách thiết kế kế hoạch và quan sát trên bản clone riêng.

Môi trường lý tưởng:

- Git CLI, Git Bash/macOS/Linux shell (ví dụ Bash bên dưới sử dụng `printf`, `mkdir -p`).
- Một thư mục local **mới** không chứa dữ liệu thật.
- Nếu thử optional history analysis: `git-filter-repo` được cài từ nguồn tin cậy.
- Nếu thử LFS: Git LFS client, không cần tài khoản cloud hay trả phí.
- Hai người có thể đóng vai developer và reviewer để xem trước-sau.
- Thời gian và số liệu lab độc lập với repo thật.

### 19.2. Lab A — Tạo repository có generated file bị commit nhầm

Chỉ chạy trong **đường dẫn lab** đã được xác nhận trống; lệnh sẽ tạo files và lịch sử Git trong thư mục mới của bài lab:

```bash
# Lab riêng, KHÔNG chạy tại thư mục repo làm việc thật.
mkdir git-size-training-lab
cd git-size-training-lab
git init

# Identity chỉ dùng trong local Git repository lab.
git config user.name "Training User"
git config user.email "training@example.invalid"

mkdir -p src target tests/fixtures
printf 'System.out.println("hello");\n' > src/Main.java

# File này giả làm output được generate, không là JAR thực.
printf 'generated demo version 1\n' > target/demo.jar
printf 'fixture belongs to tests\n' > tests/fixtures/demo.dat

git add src/Main.java target/demo.jar tests/fixtures/demo.dat
git commit -m "Lab: accidentally track generated output"

# Cập nhật generated output để tạo thêm historical blob.
printf 'generated demo version 2\n' > target/demo.jar
git add target/demo.jar
git commit -m "Lab: generated file changes"
```

Nhiệm vụ:

1. Chạy `git ls-files -- 'target/'`, xác nhận `target/demo.jar` đã tracked.
2. Xem `git log --oneline --all`, xác nhận có hai commits.
3. Chạy `git count-objects -vH` và `git ls-tree -r --long HEAD`.
4. Ghi lại file hợp lệ `tests/fixtures/demo.dat` cần được giữ.
5. Giải thích vì sao file `target/demo.jar` nhỏ trong lab nhưng tình huống tương tự với JAR 250 MB sẽ làm clone nặng.

### 19.3. Lab B — .gitignore và bỏ tracking

```bash
# Vẫn ở đúng git-size-training-lab, không có remote thật.
printf '/target/\n' > .gitignore

# Rule ignore có áp dụng dù file đang tracked?
git check-ignore -v --no-index -- target/demo.jar
git ls-files -- 'target/'

# REVIEW PATH TRƯỚC: file target/demo.jar là output lab giả.
git rm --cached -- target/demo.jar
git add .gitignore

# Quan sát staged deletion trước commit.
git diff --cached --stat
git status --short

git commit -m "Lab: stop tracking generated output"
```

Kiểm tra:

- File `target/demo.jar` **còn tồn tại tại working tree hiện tại**, nhưng không nằm trong `git ls-files`.
- `git check-ignore -v` giải thích vì sao Git không tự add lại file.
- `git ls-tree -r --name-only HEAD` không còn `target/demo.jar`.
- `git log --all -- 'target/demo.jar'` vẫn có thông tin commit cũ.

**Bài học:** `git rm --cached` + `.gitignore` giải quyết tracking **tương lai**, không làm toàn bộ Git history không còn binary.

### 19.4. Lab C — Phân tích lịch sử không rewrite

1. Chỉ ra khác biệt `git ls-tree -r --long HEAD` và `git log --all --name-only`.
2. Tạo một **clone riêng** để làm việc với `git-filter-repo --analyze` (nếu tool đã được cài).
3. Đọc reports về paths và size của `target/demo.jar`.
4. Xác định commits/refs nào chứa file cũ.
5. Thiết kế một backup mirror và separate rewrite clone; không sửa backup.
6. Trả lời: repo lab có hai commits generated file nhưng chỉ một file hiện tại; vì sao xóa file hiện tại không đủ xóa history?

Ví dụ **tạo clone chỉ để quan sát**, khi đang đứng tại thư mục **cha** của lab:

```bash
# Một clone local mới không phải bản backup duy nhất.
git clone --no-local --mirror \
  git-size-training-lab \
  git-size-training-analysis.git

cd git-size-training-analysis.git
git count-objects -vH

# Chỉ chạy nếu đã cài git-filter-repo; analyze KHÔNG rewrite.
git filter-repo --analyze
```

### 19.5. Lab D — Thiết kế rewrite chứ không push

Chọn một trong hai cách:

**Lựa chọn 1 — thiết kế trên giấy:**

1. Nêu lệnh `git filter-repo --path target/ --invert-paths` và phân tích đúng phạm vi.
2. Nêu vì sao `--invert-paths` quan trọng.
3. Ghi rõ tất cả commits đổi SHA, cần review tags, CI và PR.
4. Giải thích vì sao làm local GC không nhất thiết giảm remote Cloud.
5. Liệt kê các điều kiện freeze, backup và recovery.

**Lựa chọn 2 — thực hành trên clone lab thứ ba:**

1. Tạo một clone rewrite **riêng** từ `git-size-training-lab`, dùng `git clone --no-local --mirror`.
2. Giữ nguyên backup mirror/trial analysis clone.
3. Chạy `git filter-repo --path target/ --invert-paths` **chỉ trong clone rewrite lab**.
4. Dùng `git fsck --full`, `git log --all -- target/` và `git count-objects -vH` để so.
5. Xác minh `src/Main.java`, `tests/fixtures/demo.dat` vẫn tồn tại ở graph mới.
6. **Không cấu hình origin Bitbucket thật, không push bất kỳ ref nào lên remote.**
7. Tạo báo cáo old/new SHAs và những việc nhóm phải làm nếu đây là repo cộng tác.

Nếu `git-filter-repo` cảnh báo fresh clone check, **dừng và giải quyết điều kiện clone**; không thêm `--force` để vượt cảnh báo một cách máy móc.

### 19.6. Lab E — Phân loại nơi lưu binary

Cho sáu file:

```text
A. target/checkout-api.jar
B. tests/fixtures/reference-4k.png
C. node_modules/some-package/index.js
D. .env.production
E. dist/app.js
F. model-training-dataset.zip
```

Với mỗi file, ghi:

- Có cần commit không?
- Nếu có, Git text hay Git LFS?
- Nếu không, .gitignore hay artifact/registry/object store?
- Nếu đã commit ở history, cần rewrite hay chỉ stop tracking?
- Nếu chứa secret/PII, hành động an toàn đầu tiên là gì?
- Ai là owner/consumer cần phối hợp?

Không được trả lời “tất cả binary vào LFS”: JAR phát hành và dataset backup có lifecycle khác fixture versioned.

### 19.7. Lab F — Quality gate và Bitbucket Cloud

1. Soạn đoạn `bitbucket-pipelines.yml` fail khi `git ls-files -- 'dist/' 'target/'` còn trả files.
2. Giải thích vì sao local pre-commit hook không thay được branch restrictions/CI gate.
3. Xác định nơi trong repository settings bật **Block pushes with files over 100 MB**.
4. Mô tả hành động khi repo đã vượt **4 GB**: không cứ force-push, xem hướng dẫn/Support.
5. So sánh Git LFS quota với Git repository size, không cộng làm một.
6. Viết ít nhất ba lý do Bitbucket reported size có thể khác mirror local.
7. Nêu rủi ro của hidden PR refs nếu yêu cầu Support prune.
8. Mô tả tại sao tất cả developer/CI bots cần **fresh clone** sau rewrite.
9. Đặt ngưỡng theo dõi size và liên kết thay đổi với pull request.
10. Lập mẫu ticket maintenance có rollback/owner.

### 19.8. Mẫu nộp bài

```text
Repository lab:
Git version:
Optional git-filter-repo / Git LFS version:
Date UTC:
File types classified:
.gitignore rules chosen:
Tracked generated paths BEFORE:
Tracked generated paths AFTER:
Current HEAD tree BEFORE/AFTER:
Old historical blobs still reachable after untrack?:
Mirror clone or analysis readback:
Rewrite performed? (No / LAB ONLY)
If rewritten: scope and old/new SHA count:
Source/test fixtures preservation:
Local object size measurements:
Bitbucket Cloud remote GC caveat:
PR/branch/tag/CI migration plan:
Artifact/LFS/registry decision:
Negative tests: generated output blocked?:
Owner, reviewer, approval:
Rollback plan:
```

### 19.9. Rubric đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Mô hình Git | Phân biệt working tree, index, history, objects, remote |
| Quyết định dữ liệu | Đúng generated files, giữ lockfile/wrapper/fixtures |
| .gitignore | Pattern đúng, không ignore quá rộng |
| Untrack | Biết `--cached`, staged diff và ảnh hưởng tới clone mới |
| Đọc lịch sử | Không nhầm file trong HEAD với objects cũ |
| Size baseline | Đo local/remote/LFS đúng lớp và timestamp |
| Rewrite safety | Freeze, backup, lab trial, approvals, rollback |
| Filter selection | Hiểu `--invert-paths` và BFG basename caveat |
| LFS | Pointer/history migration/quota/payload test |
| Bitbucket Cloud | Hidden PR refs, GC/Support và PR data risk |
| CI | Artifacts/caches thay Git generated files, size gate |
| Governance | PR, signed tags, releases, fresh clones được xem xét |
| Security | Không nhầm xóa Git history với revoke secret |
| Evaluation | Metrics và kiểm tra positive/negative có bằng chứng |

## 20. Câu hỏi tự kiểm tra

1. Vì sao Git clone vẫn tải binary đã bị xóa khỏi HEAD?
2. `.gitignore` ảnh hưởng tới file **tracked** hay **untracked**?
3. `git rm --cached` khác `git rm` ở chỗ nào?
4. Sau khi untrack JAR, history có tự mất JAR không?
5. `git count-objects -vH` đo local hay remote?
6. `git ls-tree -r --long HEAD` kiểm tra hiện tại hay toàn bộ history?
7. Lệnh nào trong `git-filter-repo` dùng để tạo báo cáo mà không rewrite?
8. Vì sao mirror clone thuận tiện cho backup, và nó có đủ LFS payloads chưa?
9. Dung lượng LFS và Git repository size có được tính như một tổng chung không?
10. Nên lưu JAR do CI tạo ở đâu thay vì commit cùng source?
11. Có nên ignore mọi `*.jar` khi dự án dùng Gradle Wrapper không?
12. Lockfile do package manager sinh có nên ignore mặc định không?
13. File fixture binary cần version cùng commit nên đặt ở đâu?
14. `git lfs track "*.mp4"` có migrate file MP4 ở commit cũ không?
15. Tại sao `git lfs migrate import --everything` làm đổi SHA?
16. `--invert-paths` của git-filter-repo có ý nghĩa gì?
17. BFG `--delete-files preview.png` rủi ro gì khi có nhiều file cùng basename?
18. Vì sao BFG có thể không xử lý blob trong latest commit?
19. Khi repo vượt 4 GB, có nên cứ push thêm commits không?
20. Bitbucket Cloud khuyến nghị giữ repository dưới ngưỡng nào?
21. Bitbucket Cloud hard limit được tài liệu nêu là bao nhiêu?
22. Repository setting mặc định có thể chặn file push từ kích thước nào?
23. Vì sao `git gc` local không đảm bảo remote reported size giảm?
24. Hidden pull request refs của Bitbucket Cloud có nhiệm vụ gì?
25. Rủi ro gì nếu Support xóa hidden PR refs để giảm dung lượng?
26. LFS object bị xóa ở remote nhưng Git pointer còn gây chuyện gì?
27. Vì sao old clones/forks có thể mang dữ liệu cũ trở lại?
28. Vì sao cần re-clone CI bots sau history rewrite?
29. Signed tags, Code Insights, commit statuses và PR review bị ảnh hưởng bởi SHA mới như thế nào?
30. Shallow clone giúp gì và không giúp gì?
31. Vì sao generated output tracked gây khó cho code review?
32. Tại sao code review cần bảo vệ `.gitignore` và `.gitattributes`?
33. Có nên cài pre-commit hook rồi bỏ qua CI size gate không?
34. Thế nào là một phép đo trước/sau có thể so sánh công bằng?
35. Khi secret từng có trong Git history, bước đầu tiên là xóa Git hay revoke secret?
36. Trong trường hợp nào nên **không rewrite** history dù repo lớn?
37. Khi rewrite clone lỗi, tại sao nên tạo lại từ backup thay vì tự đoán command sửa?
38. Khi remote size vẫn cao sau migrate, cần cung cấp dữ liệu gì cho Atlassian Support?
39. Vì sao không dùng `git push --mirror --force` bừa bãi vào repo có PR/tags?
40. Khi nào nên chọn repository mới có archive/retention thay vì rewrite repo cũ?

## 21. Tài liệu tham khảo chính thức và công cụ

### Bitbucket Cloud — repository size, cleanup và remote GC

- [Atlassian — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): khuyến nghị 2 GB, giới hạn 4 GB, 100 MB push-file block, undo push, .gitignore, Git LFS, Packages và server-side GC.
- [Atlassian — Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/): backup mirror, BFG/filter-branch, history rewrite, reflogs, Git GC, hidden PR refs và nguy cơ mất historical PR diffs.
- [Atlassian — Check repository size and identify large files](https://support.atlassian.com/bitbucket-cloud/kb/how-to-check-your-repositorys-size-and-identify-large-files/): `git count-objects`, `git ls-tree` và large blob investigation.
- [Atlassian — How to remove files from commit history](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-files-from-the-commit-history-in-bitbucket-cloud/): BFG workflow trên Bitbucket Cloud, backup và Support GC.
- [Atlassian — Remove a file by path when multiple same-name files exist](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-a-file-from-the-repository-history-when-there-are-multiple-files-with-the-same-name/): `git filter-repo` path-based cleanup, tool third-party caveat.
- [Atlassian — Understanding changes in repository size after LFS conversion](https://support.atlassian.com/bitbucket-cloud/kb/understanding-the-changes-in-a-git-repository-size-after-converting-files-to-lfs-and-deleting-files/): khác biệt kích thước remote và thời gian cleanup/GC.

### Git LFS và các cách lưu binary khác

- [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/): LFS storage và cách bắt đầu.
- [Atlassian — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): `git lfs install`, tracking và `.gitattributes`.
- [Atlassian — Use Git LFS with existing repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): history migration và **destructive LFS remote deletion caveat**.
- [Atlassian — BFG to migrate repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/): quota, freeze, backup, cleanup và PR refs.
- [Atlassian — Moving large files to LFS using git lfs migrate](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/): `git lfs migrate import --everything` workflow và rewrite warnings.
- [Atlassian — Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): quota LFS theo plan và chi phí bổ sung.
- [Atlassian — Set up and use Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): native package registries và conditions.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): `artifacts.upload`, report/build outputs.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): protected branches và giới hạn write.

### Git và công cụ cộng đồng

- [Git — gitignore](https://git-scm.com/docs/gitignore): ignore rules chỉ ảnh hưởng untracked files.
- [Git — git-check-ignore](https://git-scm.com/docs/git-check-ignore): `--no-index` và `-v` để kiểm tra rules.
- [Git — git-rm](https://git-scm.com/docs/git-rm): `--cached` xóa index entry nhưng giữ working tree.
- [Git — git-count-objects](https://git-scm.com/docs/git-count-objects): local object store và pack size.
- [Git — git-rev-list](https://git-scm.com/docs/git-rev-list): reachable commits/objects.
- [Git — git-gc](https://git-scm.com/docs/git-gc): local garbage collection và cảnh báo prune.
- [Git — git-clone](https://git-scm.com/docs/git-clone): mirror, shallow và clone strategy.
- [git-filter-repo — Official project & manual](https://github.com/newren/git-filter-repo): `--analyze`, `--path`, `--invert-paths`, fresh-clone safety.
- [BFG Repo-Cleaner](https://rtyley.github.io/bfg-repo-cleaner/): công cụ bên thứ ba, yêu cầu backup và review.
- [Git LFS — Official project](https://git-lfs.com/): pointer-based binary versioning và client.

> **Ghi nhớ:** Để giảm generated files và binary trong Git history trên Bitbucket Cloud, hãy bắt đầu bằng **phân loại dữ liệu + đo đúng local/remote/LFS**. Dùng **`.gitignore`** để ngăn tái phát, **`git rm --cached`** để bỏ tracking từ commit hiện tại, **Pipelines artifacts/Packages** cho output có thể build lại, **Git LFS** cho binary cần version. Chỉ dùng **history rewrite** khi có lý do đủ mạnh, **freeze + backup + thử trên clone lab + kiểm tra toàn bộ branches/tags/PRs**. Bitbucket Cloud có thể giữ **hidden PR refs**, do đó remote size không nhất thiết giảm ngay và đôi khi cần **Atlassian Support** đánh giá garbage collection cùng rủi ro mất historical PR diffs. Không force-push bừa bãi, không để clone cũ tái đưa lịch sử vào repo, và không xem history cleanup thay cho thu hồi secret đã lộ.
