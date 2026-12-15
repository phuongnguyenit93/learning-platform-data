# Theo dõi dung lượng repository và giới hạn hiển thị diff

## 1. Mục tiêu bài học

Bitbucket Cloud lưu repository Git để các nhóm cộng tác qua workspace, branch, pull request (PR), code review, merge checks và Bitbucket Pipelines. Khi repository tích lũy binary, file build, dependency hoặc dữ liệu sinh tự động, dung lượng có thể tăng nhanh. Khi PR chứa quá nhiều thay đổi, giao diện review có thể không hiển thị toàn bộ diff cùng lúc.

Bài học thuộc chương **Dữ liệu và hiệu năng** của module `COLLABORATION_BITBUCKET`. Trọng tâm là hai vấn đề liên quan nhưng độc lập: **dung lượng repository** và **giới hạn hiển thị diff**.

Sau bài, bạn có thể:
- Phân biệt working tree, Git object store, repository trên server, Git LFS, pipeline artifacts và package registry.
- Hiểu mốc khuyến nghị **dưới 2 GB**, giới hạn repository mặc định **4 GB** và hạn mức **1 GB tổng repository storage của workspace Free** theo tài liệu Atlassian.
- Hiểu cài đặt chặn push file lớn **100 MB** và vì sao nó khác giới hạn tổng repository.
- Dùng `git count-objects`, `git ls-tree` và Git object history để tìm nguyên nhân repository tăng dung lượng.
- Hiểu vì sao xóa file ở commit mới không làm mất binary khỏi các commit lịch sử.
- Chọn `.gitignore`, Git LFS, Packages, artifact repository hoặc object storage cho đúng loại dữ liệu.
- Hiểu history rewrite, mirror backup, BFG và rủi ro ảnh hưởng commit SHA, tag, PR, clone của đồng đội.
- Nắm giới hạn PR diff của Bitbucket Cloud: **2.000 changed lines hoặc 102.400 bytes/file; 8.000 changed lines/toàn diff; tối đa 200 files**.
- Phân biệt giới hạn render với giới hạn push, merge hoặc quyền truy cập.
- Cấu hình **Excluded files** để ẩn nội dung diff của file sinh tự động mà không nhầm với xóa file.
- Tổ chức PR nhỏ, có ngữ cảnh, kiểm tra bằng Git local và kết hợp CI/merge checks.

> **Phạm vi:** Bitbucket **Cloud**, không áp dụng máy móc giới hạn của Bitbucket Data Center. Mốc quota và giao diện có thể thay đổi theo plan/thời điểm. History rewrite và force push có thể phá lịch sử dùng chung; chỉ thực hiện trong maintenance window được phê duyệt, có backup và kế hoạch đồng bộ.

## 2. Phân biệt các loại dung lượng

### 2.1. Repository Git chứa lịch sử, không chỉ file hiện tại

Khi mở repository trên Bitbucket, file tree thường cho thấy trạng thái của commit hiện tại. Git còn lưu **nhiều phiên bản của file trong lịch sử**. Nếu commit một file JAR 300 MB rồi xóa ở commit sau, file vẫn tồn tại trong object history và có thể được checkout từ commit cũ.

```text
Commit A: source code
    |
Commit B: thêm build/app.jar (300 MB)
    |
Commit C: xóa build/app.jar khỏi working tree
    |
Commit D: sửa README

Working tree hiện tại: không còn app.jar
Git history:           vẫn chứa blob app.jar ở Commit B
Repository storage:    vẫn có thể chứa blob đó
```

Vì vậy **xóa file trong Explorer hoặc commit xóa file không đủ để giảm repository size**. Muốn loại bỏ blob cũ phải xóa khỏi các revision cần thiết bằng history rewrite, sau đó garbage-collect object không còn được tham chiếu.

### 2.2. Những vùng lưu trữ không được cộng nhầm

| Loại dữ liệu | Nơi lưu | Đặc điểm |
| --- | --- | --- |
| Git repository objects | Repository Git trên Bitbucket | Commit, tree, blob, tag và lịch sử; blob cũ có thể còn dù file đã xóa khỏi HEAD |
| Working tree | Thư mục dự án trên máy developer | File hiện tại sau checkout; không phản ánh toàn bộ lịch sử |
| Local `.git` object store | Clone local | Object/pack/ref được clone và cache; kích thước có thể khác server |
| Git LFS objects | LFS storage của Bitbucket | Binary lớn được tham chiếu bằng pointer file trong Git |
| Pipeline artifacts | Bitbucket Pipelines | Đầu ra step CI; lưu ngắn hạn theo chính sách artifacts |
| Bitbucket Packages | Package registry | Maven/npm/NuGet/PyPI/OCI packages và versions |
| Downloads/object storage | Repository Downloads hoặc dịch vụ ngoài | File phát hành, media hoặc archive theo policy riêng |

**Không tối ưu sai đối tượng:** chuyển file build từ Git sang Packages/artifacts có thể giảm Git repository size; chuyển file media cần version cùng mã sang Git LFS có thể phù hợp; chỉ bật `.gitignore` không tự xóa object lịch sử.

## 3. Các ngưỡng repository size của Bitbucket Cloud

### 3.1. Mốc khuyến nghị và giới hạn

Theo tài liệu Atlassian hiện hành:

| Mốc | Ý nghĩa | Hành động quản trị |
| --- | --- | --- |
| Dưới **2 GB** | Mức Atlassian khuyến nghị để cải thiện hiệu năng và tốc độ download | Theo dõi xu hướng, giữ binary ngoài Git |
| Từ **2 GB** | Repository details có cảnh báo đã vượt nửa giới hạn 4 GB | Tìm object lớn và lập kế hoạch giảm dung lượng |
| **4 GB** | Giới hạn repository mặc định | Push thêm dữ liệu có thể bị chặn; cần quy trình recovery phù hợp |
| Free workspace: **1 GB tổng** | Hạn mức tổng repository storage trong workspace Free theo tài liệu Free plan | Theo dõi cả workspace, không chỉ một repo |

Lưu ý:
- Mốc **2 GB là khuyến nghị/cảnh báo**, không phải lúc Git lập tức chuyển sang read-only.
- Mốc **4 GB là giới hạn mặc định mỗi repository** được Atlassian mô tả. Khi vượt, Bitbucket từ chối push thêm dữ liệu. Luồng khôi phục có thể cho phép push thay đổi undo commit gần nhất để đưa repo xuống dưới giới hạn và thực hiện cleanup.
- Free workspace còn có **1 GB tổng storage repository**; không nhầm với 4 GB per-repository.
- Khách hàng Premium cần repository lớn hơn giới hạn mặc định có thể liên hệ Atlassian Support để xem xét theo từng trường hợp; không mặc định được tăng giới hạn.

### 3.2. Giới hạn file đơn lẻ 100 MB là một cài đặt khác

Bitbucket Cloud có cài đặt repository để chặn push file từ **100 MB trở lên**. Tài liệu Atlassian mô tả cài đặt này **được bật mặc định** và repository/workspace admin có thể xem/chỉnh:

**Repository → More actions (…) → Settings → Repository details → Advanced → Block pushes with files over 100 MB.**

| Giới hạn | Đo gì? | Ví dụ |
| --- | --- | --- |
| 100 MB file push setting | Kích thước file mới đưa vào Git push | Một ZIP 150 MB trong commit |
| 2 GB warning/recommendation | Tổng repository size | Nhiều commit và blob tích lũy |
| 4 GB repository limit | Tổng dung lượng repository trên Bitbucket | Git history lớn dù working tree hiện tại nhỏ |
| Git LFS allowance | Dung lượng LFS objects | File PSD/MP4 được quản lý ngoài Git objects |

Nếu file cần lưu trong repository, hãy đánh giá **Git LFS** thay vì tắt chặn 100 MB. Tắt setting có thể cho phép file lớn đi vào Git history và làm repository phình to.

## 4. Xem repository size trên Bitbucket Cloud

### 4.1. Kiểm tra từ giao diện

1. Mở đúng repository.
2. Chọn **More actions (…) → Settings**.
3. Vào **Repository details**.
4. Xem size và cảnh báo tại khu vực chi tiết repository; nếu cần, mở **Advanced** để kiểm tra file-size push setting.
5. Ghi lại repository slug, thời điểm chụp số liệu, size và workspace/plan để so sánh.

Giao diện có thể thay đổi theo phiên bản. Nếu chỉ nhìn dung lượng thư mục clone trên máy, không kết luận đó là số chính xác Bitbucket đang báo.

### 4.2. Đo local object store bằng Git

Trong thư mục clone:

```bash
# Loose objects, pack files và dung lượng object store:
git count-objects -vH

# Không dùng -H thì size-pack được hiển thị theo KiB:
git count-objects -v

# Dung lượng .git trên Linux/macOS/Git Bash:
du -sh .git
```

Output minh họa:

```text
count: 0
size: 0 bytes
in-pack: 478
packs: 1
size-pack: 92.00 KiB
prune-packable: 0
garbage: 0
size-garbage: 0 bytes
```

Ý nghĩa:
- `count`/`size`: loose objects chưa đóng gói.
- `in-pack`/`packs`: số object và pack files.
- `size-pack`: dung lượng packed objects.
- `garbage`: object không còn được tham chiếu tại clone hiện tại.

**Giới hạn:** số đo mô tả object store **của clone local**, không phải số chính xác trên Bitbucket. Server có thể giữ references không được công bố trong clone để bảo toàn diff của PR đã merge/declined. Mirror clone đầy đủ giúp ước lượng gần hơn, nhưng vẫn có thể không bao gồm server-side references.

### 4.3. Đo kích thước file trong HEAD

Lệnh sau liệt kê file trong **commit HEAD hiện tại** cùng kích thước blob:

```bash
git ls-tree -r --long HEAD
```

Lọc các file lớn nhất trên Linux/macOS/Git Bash:

```bash
git ls-tree -r --long HEAD | sort -k 4 -n -r | head -20
```

Lệnh này **không tìm được file đã xóa khỏi HEAD nhưng còn trong lịch sử**. Nó phù hợp để phát hiện file build/media đang nằm trong tree hiện tại.

### 4.4. Tìm blob lớn trong lịch sử các refs local

Để rà soát blob reachable từ branches/tags có trong clone:

```bash
git rev-list --objects --all |
  git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' |
  awk '$1 == "blob" {print $3 "\t" $2 "\t" substr($0, index($0, $4))}' |
  sort -nr |
  head -20
```

Các cột là kích thước bytes, blob SHA và đường dẫn do Git trả về. Đây là công cụ điều tra, không phải phép đo billing chính thức:
- Chỉ phản ánh objects reachable từ refs được clone.
- Không nhất thiết bao gồm mọi object server đang giữ cho PR history.
- Tên file có khoảng trắng hoặc ký tự đặc biệt cần kiểm tra kỹ trước khi dùng output trong script xóa.

Khi cần ước lượng remote gần hơn, tạo **mirror clone**:

```bash
git clone --mirror <repository-clone-url> api-service.git
cd api-service.git
git count-objects -vH
```

Mirror clone chứa nhiều refs hơn clone làm việc thông thường, nhưng **không bảo đảm có refs ẩn phía server**. Không ghi token/password trực tiếp vào URL clone.

## 5. Tìm nguyên nhân repository tăng dung lượng

Repository có thể tăng bởi:
- JAR/WAR/EXE, binary hoặc file build được commit nhiều lần.
- Thư mục dependency như `node_modules`, `.venv`, `.gradle`, Maven local cache.
- IDE folders, logs, coverage, test reports và generated code.
- Media lớn, video, dataset, design assets được version trong Git thay vì LFS.
- Archive/backup hoặc file export chứa bản sao repository.
- Git history từ repository import giữ lại nhiều object cũ.
- File nhạy cảm đã xóa khỏi HEAD nhưng vẫn còn trong history.
- Một file thay đổi liên tục, mỗi phiên bản tạo blob khác nhau.

### 5.1. Phân biệt file lớn hiện tại và file lớn lịch sử

| Kết quả điều tra | Diễn giải | Hướng xử lý |
| --- | --- | --- |
| File lớn xuất hiện trong HEAD | File đang được track hiện tại | Xem có nên chuyển sang LFS/registry/storage |
| File không còn trong HEAD nhưng có trong object history | Blob còn trong lịch sử refs local | Đánh giá history rewrite hoặc giữ vì cần audit |
| File có trong `.gitignore` nhưng vẫn xuất hiện | Đã được track/commit trước khi ignore | Bỏ track ở hiện tại; lịch sử vẫn còn |
| Local `size-pack` giảm nhưng Bitbucket size không giảm | Server có thể giữ thêm refs/objects hoặc GC chưa hoàn tất | Đọc hướng dẫn maintenance và liên hệ Support nếu cần |
| Repo lớn do nhiều file nhỏ | Tổng history/commit/metadata tích lũy | Rà soát cấu trúc, binary, dependency và lịch sử |

### 5.2. Đánh giá trước khi xóa

Trước khi cleanup, ghi lại:
- Blob SHA, đường dẫn, kích thước và các commit chứa blob.
- Branches/tags/release nào còn tham chiếu commit đó.
- File có phải dependency cần tái lập build, test fixture hay tài liệu audit không.
- Có đang được đồng đội dùng trong branch chưa merge, fork hoặc pipeline không.
- Có yêu cầu lưu trữ pháp lý/bảo mật/retention không.

**Không xóa chỉ vì file không còn ở thư mục hiện tại.** Git history có thể cần để điều tra incident, khôi phục release hoặc xem PR cũ.
## 6. Ngăn file không phù hợp đi vào Git

### 6.1. Dùng tệp ignore cho file sinh tự động

Ví dụ cho dự án Java/Node:

```gitignore
# Java / build outputs
target/
build/
*.class
*.jar
*.war

# Node.js dependencies and build outputs
node_modules/
dist/
coverage/

# IDE and local environment
.idea/
.vscode/
.env
*.log
.DS_Store
```

Chỉ thêm pattern khi file **thực sự không phải source cần version**. Một thư mục `dist/` có thể là output build, nhưng cũng có dự án lưu file phân phối đã kiểm duyệt; quyết định theo kiến trúc repository.

**Tệp ignore không bỏ track file đã commit.** Nếu file đã được Git theo dõi, thêm pattern không làm file biến mất khỏi index/history.

Để ngừng track một file/thư mục hiện có nhưng giữ file trên máy:

```bash
git rm --cached path/to/generated-file.zip
git rm -r --cached path/to/generated-directory/
git status
```

Commit thay đổi này chỉ bỏ file khỏi tree tương lai; **blob cũ vẫn nằm trong lịch sử** cho tới khi history rewrite/GC phù hợp.

### 6.2. Bật giới hạn push file 100 MB

Repository admin kiểm tra:
1. Repository → Settings.
2. **Repository details → Advanced**.
3. Xác nhận **Block pushes with files over 100 MB** đang bật.
4. Chỉ thay đổi nếu có lý do nghiệp vụ, đánh giá ảnh hưởng và owner phê duyệt.

Cài đặt này ngăn file mới quá lớn vào Git. Nó **không giảm kích thước repository đã có** và không thay thế quota Git LFS.

### 6.3. Pre-commit check bổ sung

Nhóm có thể bổ sung local pre-commit hook hoặc CI check để cảnh báo file quá lớn trước khi push. Ví dụ kiểm tra staged files bằng Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

MAX_BYTES=$((50 * 1024 * 1024))

git diff --cached --name-only -z |
while IFS= read -r -d '' path; do
  if [ -f "$path" ]; then
    bytes=$(wc -c < "$path")
    if [ "$bytes" -gt "$MAX_BYTES" ]; then
      printf 'File too large for Git review: %s (%s bytes)\n' "$path" "$bytes"
      exit 1
    fi
  fi
done
```

Ví dụ kiểm tra **file staged trong clone**, không thay thế server-side push limit; cần kiểm tra path/OS và cài hook đúng cách. Local hooks có thể bị bỏ qua hoặc không tự chia sẻ cho mọi clone, nên policy quan trọng cần được enforce bằng cài đặt server hoặc CI phù hợp.

## 7. Chọn đúng nơi lưu cho file lớn

| Loại dữ liệu | Nơi phù hợp | Lý do |
| --- | --- | --- |
| Source code, config, migration script | Git repository | Diff, merge và review |
| Design assets/media lớn cần version cùng source | **Git LFS** | Git lưu pointer, binary ở LFS storage |
| JAR/WAR, executable build | **Package registry / artifact repository** | Phân phối version hóa, không kéo dài Git history |
| Docker/OCI image | Container registry | Pull theo version/digest |
| Test report/temporary build output | Pipelines artifacts | Gắn với pipeline run, lưu ngắn hạn |
| Video, dataset hoặc backup lớn | Object storage như S3 hoặc dịch vụ được tổ chức duyệt | Tách file sharing/retention khỏi Git |
| Dependency cache | Pipeline cache hoặc package manager cache | Không cần commit vào repository |

**Không dùng Git LFS cho mọi file lớn một cách tự động.** Nếu binary là output build, package registry thường phù hợp hơn. Nếu asset phải version đồng bộ với commit source, LFS có thể là lựa chọn tốt. Nếu file là backup/media lớn và không cần diff theo Git, object storage thường phù hợp hơn.

### 7.1. Thiết lập LFS cho file mới

```bash
git lfs install
git lfs track "*.psd"
git lfs track "*.mp4"

# Kiểm tra .gitattributes được tạo/chỉnh:
git status
git diff -- .gitattributes
git lfs track
```

Commit `.gitattributes` để mọi thành viên nhận cùng quy tắc. Khi track đúng, Git tree chứa pointer file thay cho binary lớn; binary được truyền tới LFS storage. Dung lượng LFS có allowance riêng và phải theo dõi độc lập.

### 7.2. LFS không tự chuyển file lịch sử đã commit

Nếu một file 500 MB đã có trong 30 commit lịch sử, chạy `git lfs track "*.zip"` hôm nay chỉ áp dụng cho thay đổi mới; **không tự chuyển các blob cũ**. Muốn giảm Git object history cần migration có rewrite lịch sử, đồng thời bảo đảm LFS storage đủ chứa các phiên bản cần chuyển.

## 8. History rewrite: quy trình có kiểm soát

### 8.1. Vì sao phải thận trọng?

History rewrite thay đổi commit object. Vì mỗi commit tham chiếu parent commit, thay đổi một commit thường làm thay đổi SHA của các commit descendants. Điều đó ảnh hưởng:
- Branches, tags và release refs.
- Pull requests, comments và liên kết commit.
- Clone local của mọi developer.
- Pipeline history, release provenance và deployment records.
- Forks, mirrors và automation đang dùng SHA cũ.

Atlassian cảnh báo thao tác này có tính phá hủy và có thể gây gián đoạn. BFG là tiện ích **bên thứ ba, không được Atlassian hỗ trợ**; tài liệu Atlassian chỉ cung cấp hướng dẫn tham khảo.

### 8.2. Checklist trước maintenance

1. Xác định owner và mục tiêu cleanup: blob nào, dung lượng bao nhiêu, lý do xóa.
2. Đánh giá branches/tags/forks/PRs và dữ liệu cần giữ.
3. Thông báo toàn bộ người dùng repository; yêu cầu push/commit các thay đổi còn giữ.
4. Lên lịch maintenance window và tạm dừng hoạt động ghi theo quy trình quản trị.
5. Tạo **mirror clone** để giữ refs có thể truy cập: `git clone --mirror <repository-url>`.
6. Backup toàn bộ mirror clone; xác minh backup có thể đọc/phục hồi.
7. Xác nhận Git/LFS storage còn đủ nếu migration sang LFS.
8. Chọn công cụ/phiên bản và người thực hiện; review command trước khi chạy.
9. Chuẩn bị kế hoạch force push, đồng bộ clone mới và xử lý forks/bots.
10. Xác định cách liên hệ Atlassian Support nếu size server không giảm do references ẩn.

### 8.3. Minh họa BFG migration sang Git LFS

Atlassian có hướng dẫn dùng BFG để chuyển lịch sử file hiện có sang LFS. Đây là **ví dụ tham khảo**, không chạy nguyên văn trên repository production:

```bash
# Clone mirror để lấy refs được quảng bá:
git clone --mirror <repository-url> api-service.git

# Backup thư mục api-service.git trước khi rewrite.
# Đảm bảo mọi người đã push và repository đang freeze.

# Ví dụ chuyển file PNG/MP4 trong lịch sử sang LFS:
java -jar bfg-x.x.x.jar \
  --convert-to-git-lfs "*.{png,mp4}" \
  --no-blob-protection api-service.git

# Khởi tạo LFS hooks trong mirror:
cd api-service.git
git lfs install

# Push rewritten history chỉ trong maintenance window
# và sau khi có approval của repository owner/admin:
git push --force
```

BFG sẽ **rewrite toàn bộ lịch sử** theo pattern đã chọn. Kiểm tra kỹ file types, kết quả conversion, LFS allowance và references trước khi push. Không chạy trên clone làm việc cá nhân có thay đổi chưa backup.

### 8.4. Sau history rewrite

- Thông báo mọi thành viên rằng commit SHA đã thay đổi.
- Yêu cầu bỏ clone cũ theo runbook và clone lại repository mới.
- Kiểm tra branches/tags/PRs, pipelines, webhooks, bots, mirrors và forks.
- Kiểm tra LFS pointer và tải object thực tế.
- Chạy build/test trên clone mới.
- So sánh local size và repository size trên Bitbucket.
- Ghi lại commit mapping nếu tổ chức cần audit.

**Rủi ro server-side:** Bitbucket Cloud lưu thêm references tới commits để bảo toàn diff của PR đã merge. Những refs này có thể không xuất hiện trong clone, kể cả mirror clone. Vì vậy history rewrite có thể giảm local size nhưng **không làm giảm ngay size hiển thị trên Bitbucket**. Atlassian Support có thể cần xử lý refs phía server; việc xóa chúng có thể làm mất dữ liệu PR lịch sử. Không yêu cầu Support xóa refs nếu chưa đánh giá ảnh hưởng.

## 9. Garbage collection: vì sao git gc local không đủ?

Git garbage collection dọn objects không còn được refs/reflogs sử dụng và tối ưu pack files. Nhưng:
- `git gc` chạy trong clone local chỉ tác động **clone local**.
- Server Bitbucket quản lý object storage và GC theo cơ chế riêng.
- Nếu blob vẫn được branch/tag/ref hoặc reflog giữ lại, GC không thể loại bỏ.
- Nếu Bitbucket giữ hidden references cho PR diff, clone local không nhìn thấy và không thể tự xóa.
- Khi undo commit lớn gần nhất để khôi phục push sau khi vượt 4 GB, Bitbucket có thể tự chạy GC theo quy trình Atlassian mô tả.

Lệnh local chỉ để bảo trì clone:

```bash
git reflog expire --expire=now --all
git gc --prune=now
git count-objects -vH
```

**Cảnh báo:** Các lệnh trên có thể làm mất khả năng khôi phục object unreachable trong local reflog. Chỉ dùng khi đã hiểu refs và có backup; không thể dùng chúng để ép server Bitbucket giảm dung lượng.
## 10. Giới hạn hiển thị PR diff của Bitbucket Cloud

### 10.1. Ba giới hạn chính thức

Bitbucket Cloud đặt các giới hạn cho **pull request diffs** để xử lý yêu cầu trong thời gian hợp lý:

| Phạm vi | Giới hạn |
| --- | ---: |
| Diff của **mỗi file** | Không vượt quá **2.000 changed lines** hoặc **102.400 bytes (100 KB) raw diff data** |
| Toàn bộ diff của PR | Không vượt quá **8.000 changed lines** |
| Số file trong một diff | Tối đa **200 files** |

Đây là giới hạn **hiển thị/render diff**, không phải:
- Giới hạn tổng dung lượng repository.
- Giới hạn kích thước file được lưu trong Git.
- Số file tối đa có thể commit/push.
- Số file tối đa có thể merge.
- Giới hạn số dòng trong file source hiện tại.

Khi các ngưỡng được chạm, PR chuyển sang **load files individually** để reviewer điều hướng từng file bằng file tree hoặc nút điều hướng. Một file có diff vượt ngưỡng riêng vẫn có thể không hiển thị nội dung như mong đợi; khi đó reviewer cần dùng Git local hoặc chia PR nhỏ hơn.

### 10.2. Ví dụ cách đọc giới hạn

| PR | Tình huống | Kết quả có thể gặp |
| --- | --- | --- |
| A | 40 file, tổng 1.500 changed lines, mỗi file nhỏ | Trong các ngưỡng tổng/file |
| B | Một file có 2.200 changed lines | Vượt giới hạn diff riêng của file |
| C | 10 file, tổng 9.000 changed lines | Vượt giới hạn tổng PR |
| D | 240 file, mỗi file chỉ 5 dòng thay đổi | Vượt giới hạn số file |
| E | Một file tạo raw diff 150 KB nhưng chỉ 300 changed lines | Vượt ngưỡng 100 KB raw diff |
| F | 210 file và 8.500 changed lines | Vượt nhiều ngưỡng cùng lúc |

Không chỉ đếm số dòng source mới: Bitbucket đo **changed lines/raw diff data**, nên file minified, generated hoặc thay đổi whitespace lớn có thể làm diff nặng dù logic thực tế ít.

### 10.3. Vượt ngưỡng có bị cấm merge không?

Đây là **giới hạn render diff**, không phải merge check mặc định. PR vẫn có thể tồn tại và được quản lý; reviewer cần mở file riêng, dùng local Git hoặc yêu cầu chia nhỏ thay đổi để review đầy đủ.

**Không dùng giới hạn diff làm lý do bỏ review.** Nếu giao diện không hiển thị được nội dung, nhóm phải có phương án kiểm tra bằng Git local/IDE, chạy test và ghi nhận bằng chứng review.

## 11. Thiết lập tải file riêng lẻ cho PR

Khi PR đạt giới hạn, Bitbucket tự chuyển sang tải file riêng lẻ. Bạn cũng có thể chọn chế độ này làm mặc định:

1. Mở một PR, vào tab **Files changed**.
2. Chọn **Settings** ở góc trên bên phải khu vực diff.
3. Trong phần **Load files**, chọn **Individually**.
4. Chọn **Save**.

Khi cần so sánh:
- Chọn file trong file tree ở sidebar.
- Dùng navigation buttons ở header để chuyển file.
- Chọn diff view unified hoặc side-by-side.
- Lọc **All changes**, **changes since last review** hoặc commit cụ thể để giảm nhiễu.

Tùy chọn này cải thiện cách tải/duyệt diff; **không giảm repository size, không xóa file, không thay đổi Git commit và không giảm số changed lines của PR**.

## 12. Excluded files: ẩn nội dung diff của file sinh tự động

### 12.1. Khi nào nên dùng?

Repository admin có thể khai báo **Excluded files** để file phù hợp không hiển thị nội dung diff trong PR. Ví dụ:
- File minified JS/CSS được build từ source.
- Generated code được tái tạo từ schema.
- Vendor bundle có nguồn gốc từ dependency.
- Lockfile lớn nếu quy trình review dependency có công cụ/bằng chứng riêng.

Đường dẫn:
**Repository → More actions (…) → Settings → Pull Requests → Excluded files.**

Ví dụ patterns:

```text
# Minified bundles
*.min.js
*.min.css

# Vendor libraries
/vendor/**

# Generated files
/generated/**
/dist/*.map
```

Pattern hỗ trợ filename, path tương đối repository root và wildcards. Match **không phân biệt hoa/thường**, đường dẫn dùng dấu `/`, UTF-8 hỗ trợ ký tự non-ASCII.

### 12.2. Excluded files không xóa file khỏi PR

Khi một file khớp pattern:
- File vẫn xuất hiện trong **file tree** và danh sách **files changed**.
- Nội dung thay đổi của file không xuất hiện trong diff view.
- Pattern chỉ ảnh hưởng **giao diện diff**, không bỏ file khỏi Git, không ngăn commit/push, không giảm storage.
- Người có quyền vẫn có thể checkout repository và đọc file bằng Git/IDE.

**Excluded files không phải biện pháp bảo mật** và không được dùng để che secrets. Nếu phát hiện secret trong file, xử lý credential/secret incident, không chỉ thêm pattern để ẩn diff.

### 12.3. Pattern format và giới hạn

- Mỗi dòng chứa **một pattern hoặc một comment**, không gộp comment sau pattern.
- Dòng trống và comment bắt đầu bằng `#` được phép.
- **Không cho phép trailing spaces**.
- **Không có cách negate pattern** để loại trừ một file khỏi pattern đã match.
- Pattern match **case-insensitive**.
- Dùng `/` cho directory separator; `\` để escape ký tự đặc biệt.

Ví dụ:
- `/package-lock.json`: file ở repository root.
- `package-lock.json`: mọi file cùng tên ở mọi thư mục.
- `/minified/`: mọi file trong thư mục minified ở root.
- `minified/`: thư mục tên minified ở mọi nơi.
- `*.min.js`: file minified có tên phù hợp.
- `my/path/**`: mọi file trong cây thư mục đó.

**Không thêm `/src/**` hoặc `*.java` chỉ để làm PR “nhẹ”.** Pattern quá rộng có thể làm reviewer không thấy code quan trọng, trong khi file vẫn được commit và merge.

### 12.4. Chính sách quản trị Excluded files

Chỉ **repository administrators** có thể thêm patterns. Trước khi lưu:
1. Liệt kê file nào sẽ match.
2. Chứng minh file có thể tái tạo hoặc được review qua nguồn khác.
3. Bảo đảm CI kiểm tra nội dung sinh ra/diff hash nếu phù hợp.
4. Thông báo reviewer rằng nội dung sẽ không hiển thị trong PR.
5. Định kỳ rà soát pattern và gỡ quy tắc không còn cần.

Lockfile cần được cân nhắc kỹ: dù diff rất dài, nó có thể chứa thay đổi dependency ảnh hưởng bảo mật. Nếu ẩn nội dung, nhóm cần công cụ review dependency/lockfile thay thế và bằng chứng rõ ràng.

## 13. Chia nhỏ PR để giữ ngữ cảnh review

PR tốt cần đủ nhỏ để review, nhưng đủ ngữ cảnh để hiểu mục đích. Atlassian đề xuất một PR cho từng mối quan tâm như feature, bug fix, dependency upgrade hoặc API change.

Ví dụ một PR lớn gồm 80 file source, 150 file generated, 3 dependency upgrades, 2 API changes và 1.500 dòng test fixture. Có thể chia thành:
1. PR 1: schema/API contract.
2. PR 2: implementation backend.
3. PR 3: UI integration.
4. PR 4: generated artifacts nếu thực sự phải version.
5. PR 5: dependency update độc lập.

Không chia theo kiểu PR đầu không build được hoặc tạo trạng thái source không hợp lệ. Dùng branch dependency hoặc feature flag để từng PR vẫn có thể review/test trong bối cảnh rõ ràng.

### 13.1. Kiểm tra diff bằng Git local

Nếu Bitbucket UI không tải được toàn bộ diff, clone repository và dùng:

```bash
# So sánh source branch với target branch theo merge base:
git diff <target-branch>...<source-branch>

# Tóm tắt số file/dòng thay đổi:
git diff --shortstat <target-branch>...<source-branch>

# Liệt kê file thay đổi:
git diff --name-status <target-branch>...<source-branch>

# Xem một file cụ thể:
git diff <target-branch>...<source-branch> -- path/to/file
```

Dùng đúng branch names/SHA của PR. Dấu `...` so sánh từ merge base, phù hợp để xem thay đổi source branch kể từ điểm phân nhánh; không nhầm với `..` là phép so sánh hai endpoints khác.

Với PR đã merge bằng merge commit, có thể so sánh hai parent commits của merge commit bằng `git diff <parent1>...<parent2> --shortstat` theo hướng dẫn troubleshooting Atlassian. Nếu nghi browser extension gây lỗi, thử cửa sổ riêng tư hoặc browser khác sau khi xác nhận diff không vượt ngưỡng.

## 14. Kết hợp diff limits với code review và CI

Một file bị loại khỏi diff hoặc không render được **không có nghĩa file đó được miễn kiểm tra**. Nhóm có thể:
- Chạy format/lint/compiler và unit tests.
- Tạo checksum hoặc build report cho generated output.
- Dùng dependency scanning/SBOM/license checks cho lockfiles và dependency bundles.
- Dùng code owners/reviewer chuyên trách cho schema, migration và generated code.
- Kiểm tra binary/image digest trong pipeline.
- Gắn build status/Code Insights report vào PR để reviewer có thêm bằng chứng.

Ví dụ kiểm tra generated files có được tạo từ source hiện tại:

```yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Verify generated files are up to date
          script:
            - ./scripts/generate-client.sh
            - git diff --exit-code -- generated/
```

Ví dụ giả định repository có script `generate-client.sh` và thư mục `generated/`. Nếu script tạo lại file khác với phiên bản đã commit, `git diff --exit-code` làm step thất bại. Điều này giúp phát hiện generated output bị stale; nó **không thay thế review source schema/generator** và không chứng minh file generated an toàn nếu generator không đáng tin.

### 14.1. Merge checks không tự giải quyết PR quá lớn

Merge checks có thể yêu cầu approvals, build status hoặc task resolution theo policy. Nhưng:
- Build xanh không chứng minh reviewer đã xem mọi file.
- Approvals không chứng minh diff render đầy đủ.
- Excluded files không tự đánh dấu file là safe.
- Giới hạn diff không tự tạo reviewer bổ sung hoặc cấm merge.

Khi PR vượt ngưỡng, cần điều phối review: chia PR, tải file individually, kiểm tra local diff và yêu cầu reviewer xác nhận phạm vi đã xem.
## 15. Quy trình vận hành khi repository tiến gần giới hạn

### 15.1. Mốc theo dõi nội bộ

Các ngưỡng dưới đây là **ví dụ chính sách nội bộ**, không phải cảnh báo mặc định của Bitbucket:

| Repository size | Mức theo dõi | Hành động |
| --- | --- | --- |
| Dưới 1 GB | Bình thường | Theo dõi định kỳ, giữ quy tắc ignore phù hợp |
| 1–1,5 GB | Theo dõi | Đo xu hướng tăng, kiểm tra binary/dependencies |
| 1,5–2 GB | Cảnh báo nội bộ | Lập kế hoạch LFS/Packages/storage, owner và deadline |
| Từ 2 GB | Theo mốc cảnh báo Atlassian | Rà soát object lớn, tránh thêm binary vào history |
| Gần 4 GB | Khẩn cấp | Freeze push không thiết yếu, chuẩn bị recovery với admin |

Mốc 2 GB/4 GB phản ánh khuyến nghị và giới hạn Atlassian; các ngưỡng 1 GB/1,5 GB là ví dụ nội bộ có thể điều chỉnh theo growth rate.

### 15.2. Runbook xử lý repository tăng nhanh

1. Xác nhận repository size trên Bitbucket và thời điểm đo.
2. Đo local/mirror clone bằng `git count-objects -vH`.
3. Liệt kê blob lớn ở HEAD và trong history.
4. Xác định commit/branch/tag chứa blob.
5. Phân loại source, LFS candidate, generated output, build artifact, dependency, media và dữ liệu nhạy cảm.
6. Đề xuất tệp ignore, LFS, Packages hoặc object storage phù hợp.
7. Nếu cần rewrite, tạo backup mirror, freeze hoạt động và phê duyệt maintenance.
8. Sau rewrite, kiểm tra size local và remote; nếu remote vẫn lớn, liên hệ Atlassian Support do hidden refs/GC.
9. Yêu cầu mọi developer clone lại và xác minh branch/PR/pipeline.
10. Ghi số đo trước/sau, commit mapping, quyết định giữ/xóa và owner.

### 15.3. Runbook PR diff vượt giới hạn

1. Xác định vượt ngưỡng file, tổng changed lines hay số file.
2. Mở **Files changed** và chọn **Individually** để tải từng file.
3. Dùng file tree để đi tới từng khu vực.
4. Nếu một file vẫn quá lớn, kiểm tra bằng `git diff` local.
5. Chia PR theo concern nếu phạm vi hợp lý.
6. Nếu file generated/minified, đánh giá Excluded files và kiểm tra thay thế qua CI.
7. Reviewer ghi nhận đã kiểm tra source, generator, test và các file ẩn khỏi diff.
8. Không merge chỉ vì build xanh nếu code review chưa đủ bằng chứng.

## 16. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Repository cảnh báo từ 2 GB | Đã vượt mốc cảnh báo/khuyến nghị | Tìm blob lớn, xem history và lựa chọn storage |
| Push bị từ chối vì 4 GB | Repository chạm/vượt giới hạn mặc định | Làm theo quy trình undo commit gần nhất/maintenance; không spam push |
| Push file 120 MB bị chặn | Cài đặt 100 MB đang bật | Chuyển file sang LFS/registry/storage; không tắt limit tùy tiện |
| Xóa file khỏi HEAD nhưng repo không giảm | Blob vẫn nằm trong history | Đánh giá history rewrite và GC |
| Tệp ignore đã thêm nhưng file vẫn xuất hiện | File đã được Git track | Dùng `git rm --cached` và commit; lịch sử vẫn còn |
| Local `.git` nhỏ nhưng Bitbucket size lớn | Server có hidden PR references hoặc object khác | So mirror clone và hỏi Support nếu cần |
| `git gc` chạy xong nhưng remote không giảm | GC chỉ chạy local hoặc server refs còn giữ object | Không nhầm local GC với server-side GC |
| PR báo quá lớn để hiển thị | Vượt một trong các diff thresholds | Load files individually, chia PR, dùng Git local |
| Một file không render được | Per-file changed lines/raw diff vượt ngưỡng | Dùng `git diff` local và reviewer kiểm tra file đầy đủ |
| PR có hơn 200 file | Vượt giới hạn file trong một diff | Chia PR theo concern hoặc load individually |
| Excluded file vẫn hiện trong file list | Đó là hành vi thiết kế | Nội dung diff bị ẩn nhưng file vẫn nằm tree/list |
| Excluded files không giảm repo size | Pattern chỉ thay đổi diff UI | Xử lý Git history/storage riêng |
| Reviewer bỏ sót lockfile | Diff bị ẩn hoặc quá dài | Dependency scan/SBOM, kiểm tra lockfile có kiểm soát |
| PR tạo nhiều file minified | Commit output build/generated | Đưa output khỏi Git hoặc dùng Excluded files có kiểm soát |
| BFG chuyển LFS nhưng remote size không giảm | Hidden refs của PR history | Liên hệ Support; lưu ý có thể mất historical PR data nếu xóa refs |
| Sau rewrite đồng đội push bị rejected | Local clone còn history SHA cũ | Yêu cầu clone mới; không merge branch cũ tùy tiện |
| Pipeline build fail sau khi chuyển LFS | Runner/clone không lấy LFS payload hoặc Git LFS chưa cài | Cài Git LFS, xác minh auth và fetch LFS objects |
| Git repo dưới 2 GB nhưng LFS hết quota | Git size và LFS storage là hai meters | Kiểm tra LFS usage riêng và retention |
| UI báo diff lỗi nhưng diff local bình thường | Có thể browser extension hoặc cache | Thử browser khác sau khi xác nhận thresholds |

## 17. Bài thực hành: phân tích repository và PR diff trong lab

### 17.1. Bối cảnh

Nhóm giả định có repository `nhom-san-pham/api-service-lab` chứa source Java, thư mục `target/`, dependency output, file media lớn và generated API client. Có một PR thay đổi nhiều file.

**Điều kiện an toàn:** Dùng repository lab hoặc clone cá nhân; không rewrite history/force push vào repository đang có người làm việc. Số liệu dưới đây chỉ để luyện phân tích.

### 17.2. Phần A — Đo repository size

1. Mở **Repository settings → Repository details**, ghi size hiện tại.
2. Chạy `git count-objects -vH` trong clone local.
3. Chạy `git ls-tree -r --long HEAD` để xem file lớn ở snapshot hiện tại.
4. Chạy `git rev-list --objects --all` và kiểm tra blob lớn trong lịch sử.
5. Ghi rõ khác biệt giữa local size, server size và working tree size.
6. Xác định file nào là source, binary, artifact, dependency hoặc media.

Mẫu ghi nhận:

```text
Repository: api-service-lab
Bitbucket size: [GB / thời điểm]
Local size-pack: [MiB]
Working tree: [MiB]
Top blobs:
  1. [path, bytes, blob SHA, commit]
  2. [path, bytes, blob SHA, commit]
  3. [path, bytes, blob SHA, commit]
Các refs chứa commit: [branches/tags]
Kết luận: [HEAD file hay historical blob]
```

### 17.3. Phần B — Chọn phương án cho từng file

| File | Dung lượng | Loại | Quyết định gợi ý |
| --- | ---: | --- | --- |
| `src/main/java/Api.java` | 12 KB | Source code | Giữ trong Git |
| `target/api-service.jar` | 85 MB | Build artifact | Tệp ignore, Pipelines artifact/Packages |
| `assets/demo.psd` | 180 MB | Design asset cần version | Đánh giá Git LFS |
| `node_modules/` | 650 MB | Dependency output | Tệp ignore, package manager |
| `generated/client.ts` | 2 MB | Generated source | Giữ nếu policy yêu cầu; kiểm tra generator |
| `logs/build.log` | 40 MB | Log tạm | Không commit; lưu theo CI |

Giải thích vì sao `target/api-service.jar` và `assets/demo.psd` không nên tự động cùng chuyển sang LFS: JAR là build output phù hợp artifact/package registry; PSD là asset cần version theo lịch sử source có thể phù hợp LFS.

### 17.4. Phần C — Đọc giới hạn diff

Cho bốn PR giả định:

| PR | Changed lines | Raw diff/file | Số file | Kết quả |
| --- | ---: | ---: | ---: | --- |
| PR-A | 3.500 | Tối đa 40 KB | 80 | Trong các ngưỡng tổng/file |
| PR-B | 8.300 | Tối đa 20 KB | 60 | Vượt 8.000 changed lines tổng |
| PR-C | 2.000 | Một file 110 KB | 25 | File đó vượt 100 KB raw diff |
| PR-D | 1.000 | Tối đa 10 KB | 230 | Vượt 200 files |

Với từng PR:
1. Chỉ ra ngưỡng bị vượt.
2. Chọn load individually hay chia PR.
3. Nếu file minified/generated, quyết định có thể thêm Excluded files không.
4. Nêu bằng chứng review thay thế cần có nếu nội dung diff bị ẩn.
5. Xác định lệnh Git local để kiểm tra file.

### 17.5. Phần D — Mô phỏng quản trị Excluded files

Trên repository lab, đề xuất pattern:

```text
# Minified bundles
*.min.js
*.min.css

# Generated maps
/dist/*.map

# Vendor
/vendor/**
```

Trước khi lưu, xác minh:
- Pattern có match nhầm source file không?
- Lockfile có cần review dependency riêng không?
- File vẫn hiện trong file tree/list sau khi exclude chứ?
- Có CI check để xác minh generated output không?
- Reviewer biết nội dung diff bị ẩn và có thể tải/đọc file bằng Git local không?

### 17.6. Phần E — Biên bản đánh giá

```text
Repository / workspace: [lab]
Bitbucket repository size: [value]
Local count-objects size-pack: [value]
Top historical blobs: [path, SHA, size]
Current HEAD large files: [list]
Repository plan/limit: [Free/Standard/Premium; verify]
100 MB push setting: [enabled/disabled]
Git LFS candidates: [list + reason]
Packages/artifacts/object-storage candidates: [list + reason]

Pull request:
  PR ID: [id]
  Changed files: [count]
  Changed lines: [count]
  Per-file raw diff: [max bytes]
  Threshold exceeded: [yes/no, which]
  Display mode: [all/individual]
  Excluded patterns: [if any]
  Review evidence: [local diff, tests, generated checks]

Maintenance decision:
  [no rewrite / LFS migration / history rewrite]
Backup: [mirror location + verification]
Freeze window: [start/end]
Approver/owner: [role]
Post-change validation: [clone, LFS fetch, PR, pipeline]
```

## 18. Câu hỏi tự kiểm tra

1. Vì sao xóa file khỏi HEAD không làm blob lịch sử tự biến mất?
2. Mốc 2 GB và 4 GB của Bitbucket Cloud có ý nghĩa gì?
3. Free workspace có tổng repository storage allowance nào theo tài liệu?
4. Cài đặt chặn file 100 MB khác giới hạn tổng repository ra sao?
5. `git count-objects -vH` đo phần nào và vì sao khác remote size?
6. `git ls-tree -r --long HEAD` có phát hiện file đã xóa khỏi HEAD nhưng còn trong lịch sử không?
7. Vì sao mirror clone vẫn có thể không bao gồm mọi reference phía server?
8. Tệp ignore của Git có tự bỏ track file đã commit không?
9. Khi nào nên chọn Git LFS thay vì Packages/artifact repository?
10. Vì sao BFG migration cần freeze repository và backup mirror?
11. History rewrite thay đổi những đối tượng nào?
12. Tại sao remote repository size có thể không giảm sau BFG migration?
13. Server-side hidden PR refs có thể ảnh hưởng dữ liệu nào nếu bị xóa?
14. Giới hạn diff của mỗi file là bao nhiêu changed lines/raw bytes?
15. Tổng changed lines và số file tối đa của PR diff là bao nhiêu?
16. Khi PR vượt diff thresholds, Bitbucket có tự cấm merge không?
17. Tải files individually khác với ẩn nội dung diff bằng Excluded files như thế nào?
18. Excluded files có xóa file khỏi Git hoặc ngăn người có quyền đọc file không?
19. Vì sao cần thận trọng khi exclude lockfiles/minified/generated files?
20. Nếu PR UI không hiển thị diff, reviewer có thể dùng lệnh Git nào?
21. Vì sao `git gc` trên máy developer không tự giảm server repository size?
22. Sau history rewrite, vì sao các thành viên cần clone lại repository?

## 19. Checklist hoàn thành

- [ ] Tôi phân biệt repository Git size, working tree, local `.git`, LFS, artifacts và Packages.
- [ ] Tôi hiểu khuyến nghị dưới 2 GB, 4 GB repository limit và 1 GB tổng Free workspace storage.
- [ ] Tôi biết cài đặt chặn push file trên 100 MB và cách kiểm tra Advanced settings.
- [ ] Tôi biết đo local object store bằng `git count-objects -vH`.
- [ ] Tôi biết tìm file lớn trong HEAD và blob lớn trong history.
- [ ] Tôi hiểu file đã xóa khỏi HEAD vẫn có thể tồn tại trong commit cũ.
- [ ] Tôi biết tệp ignore chỉ ngăn file chưa track bị thêm, không xóa history.
- [ ] Tôi chọn Git LFS, Packages, Pipeline artifacts hoặc object storage theo loại dữ liệu.
- [ ] Tôi biết BFG rewrite history, cần backup mirror, freeze và đồng bộ lại clone.
- [ ] Tôi hiểu hidden server references có thể khiến remote size không giảm và cần Support.
- [ ] Tôi biết diff limit per file: 2.000 changed lines hoặc 100 KB raw diff.
- [ ] Tôi biết toàn PR: 8.000 changed lines và tối đa 200 files.
- [ ] Tôi phân biệt diff display limit với push/merge/repository size limit.
- [ ] Tôi biết bật load files individually trong PR settings.
- [ ] Tôi hiểu Excluded files chỉ ẩn nội dung diff; file vẫn nằm file tree/list.
- [ ] Tôi không dùng Excluded files như biện pháp bảo mật hoặc xóa storage.
- [ ] Tôi chia PR theo concern và có bằng chứng review khi diff không render.
- [ ] Tôi kết hợp PR review với tests, merge checks, generated-file checks và Code Insights.
- [ ] Tôi biết cleanup cần backup, approval, freeze và post-change verification.
- [ ] Tôi hoàn thành bài lab bằng số liệu giả định mà không rewrite repository thật.

**Kết luận:** Quản lý hiệu năng Bitbucket Cloud cần theo dõi **cả dữ liệu Git tích lũy qua lịch sử và khối lượng diff trong PR**. Giữ repository dưới mốc khuyến nghị, chặn file build lớn, chuyển binary sang LFS/Packages/storage phù hợp và chỉ rewrite history khi có backup cùng kế hoạch đồng bộ. Với PR, hiểu đúng ngưỡng 2.000 dòng/100 KB mỗi file, 8.000 dòng toàn diff và 200 files giúp nhóm tổ chức review hiệu quả. **Excluded files chỉ thay đổi cách hiển thị**, còn chất lượng review vẫn phải được bảo đảm bằng kiểm tra source, CI và reviewer có trách nhiệm.

## Tài liệu tham khảo chính thức

- [Reduce repository size — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/)
- [What are the repository and file size limits? — Atlassian Documentation](https://confluence.atlassian.com/bbkb/what-are-the-repository-and-file-size-limits-1167700604.html)
- [Check repository size and identify large files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-check-your-repositorys-size-and-identify-large-files/)
- [Maintain a Git repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/)
- [Use BFG to migrate a repo to Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Storage policy for Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/)
- [Limits for viewing content and diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/)
- [Exclude files from pull request diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/exclude-files-from-pull-request-diffs/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and use Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Git count-objects — Git Documentation](https://git-scm.com/docs/git-count-objects)
- [Git rev-list — Git Documentation](https://git-scm.com/docs/git-rev-list)
- [Git cat-file — Git Documentation](https://git-scm.com/docs/git-cat-file)
- [Git diff — Git Documentation](https://git-scm.com/docs/git-diff)
