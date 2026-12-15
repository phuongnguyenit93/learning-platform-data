# Đưa tệp đã có sang LFS và phối hợp khi viết lại lịch sử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Git LFS** lưu nội dung nhị phân ở đâu, Git repository giữ pointer ra sao và vì sao clone/fetch có thể nhẹ hơn khi dự án có nhiều tệp lớn.
2. Phân biệt **track tệp cho commit tương lai**, chuyển nội dung của commit hiện tại sang LFS và **di chuyển toàn bộ lịch sử đã có** sang LFS.
3. Kiểm kê file types, kích thước, nhánh, tags, PRs, forks, LFS objects và dung lượng cần thiết trước khi migration.
4. Sử dụng `git lfs install`, `git lfs track`, `.gitattributes`, `git lfs migrate info` và các công cụ migration được phê duyệt.
5. Hiểu quy trình **BFG Repo-Cleaner** được Atlassian mô tả cho Bitbucket Cloud, những rủi ro của `--no-blob-protection` và tác động của force-push.
6. Lập kế hoạch **đóng băng thay đổi, sao lưu, thử migration, rewrite refs, push lại và xác minh** với sự tham gia của toàn nhóm.
7. Phối hợp developer có clone cũ, nhánh chưa push, tags/release, PR đang mở, fork và CI để không đưa lịch sử cũ trở lại remote.
8. Xác minh LFS pointer, object, checksum, dung lượng, checkout, build và các bản sao trước khi mở lại quyền push.
9. Nhận diện giới hạn Git LFS của **Bitbucket Cloud** về fork, archive, repository transfer và file locking.
10. Hoàn thành một bài diễn tập migration trên repository sandbox, có backup, tiêu chí Go/No-go và phương án phục hồi.

Bài thuộc chương **Dữ liệu và hiệu năng** của mô-đun **COLLABORATION_BITBUCKET**. Khi cộng tác phát triển trên Bitbucket, repository Git chứa mã nguồn, lịch sử commit, branch, tags, pull request và cấu hình Pipelines. Các file nhị phân lớn như ảnh thiết kế, video, mô hình 3D hoặc dữ liệu kiểm thử có thể khiến Git history phình to, làm tăng thời gian clone/fetch và chi phí lưu trữ. **Git LFS (Large File Storage)** giúp đưa nội dung các file được chọn sang kho LFS, còn Git giữ pointer để quản lý phiên bản.

> **Cảnh báo quan trọng:** Di chuyển file đã tồn tại trong Git history sang LFS có thể **viết lại lịch sử toàn repository**. Commit SHA thay đổi; các clone cũ, nhánh, tag, PR, chữ ký commit, CI, webhook và quy trình phát hành có thể bị ảnh hưởng. Không chạy migration trên repository production khi chưa có người phụ trách, bản sao đầy đủ, cửa sổ đóng băng và kế hoạch phối hợp. Ví dụ trong bài là giả định; không tự áp dụng lệnh force-push vào repository đang dùng.

## 1. Vì sao dùng Git LFS?

### 1.1. Git thông thường lưu file như thế nào?

Khi một file lớn được commit bằng Git thông thường, Git tạo object blob chứa nội dung file. Khi file thay đổi nhiều lần, lịch sử có thể giữ nhiều phiên bản blob. Ví dụ một file video 800 MB được cập nhật 6 lần có thể tạo ra nhiều blob lớn trong lịch sử, kể cả khi branch hiện tại chỉ còn phiên bản mới nhất.

Hệ quả thường thấy:

- `git clone` và `git fetch` phải tải nhiều Git objects hơn.
- Repository packfiles tăng kích thước và thời gian xử lý.
- Developer mới phải tải lịch sử chứa những file không cần thiết cho công việc hiện tại.
- CI runner phải clone/fetch nhiều dữ liệu, kéo dài thời gian pipeline.
- Backup/mirror và lưu trữ Git tốn dung lượng.
- Một file lớn bị xóa khỏi HEAD vẫn có thể còn trong commit cũ.

**Xóa file ở commit mới không làm blob lịch sử biến mất.** Nếu muốn loại các blob cũ khỏi Git history, cần rewrite lịch sử và phối hợp cập nhật mọi bản sao.

### 1.2. Git LFS thay đổi mô hình lưu trữ

Git LFS giữ **pointer file nhỏ** trong Git repository và lưu nội dung thật trong LFS object storage:

```mermaid
flowchart TD
    A["Developer git add / commit file lớn"] --> B["Git LFS filter"]
    B --> C["Git commit chứa pointer nhỏ"]
    B --> D["LFS object chứa nội dung thật"]
    C --> E["Bitbucket Git repository"]
    D --> F["Bitbucket LFS storage"]
    E --> G["Clone / fetch Git refs"]
    F --> H["Git LFS download khi cần"]
    G --> I["Working tree"]
    H --> I
```

Pointer file thường có dạng:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:<CONTENT_SHA256>
size <FILE_SIZE_IN_BYTES>
```

Trong Git history, pointer có `oid` xác định nội dung LFS và kích thước. File thật được tải từ LFS storage khi Git LFS smudge/filter hoặc lệnh LFS phù hợp được chạy. Nhờ vậy Git không phải giữ blob nhị phân lớn ở từng commit.

### 1.3. Git LFS không làm mọi thứ tự động nhẹ đi

| Thành phần | LFS giúp gì? | Điều vẫn cần quản lý |
| --- | --- | --- |
| **Git history** | Thay blob được chọn bằng pointer | Các file không được migrate vẫn ở Git; lịch sử chỉ nhẹ đi sau khi rewrite và dọn references phù hợp. |
| **Clone/fetch** | Tải pointer thay vì toàn bộ binary history | Checkout cần tải LFS objects theo branch/commit. |
| **CI** | Git pack nhỏ hơn, có thể chỉ lấy LFS objects cần thiết | Runner phải có Git LFS và network/quyền truy cập LFS. |
| **Storage** | Tách Git objects khỏi LFS objects | LFS có quota và có thể phát sinh chi phí lưu trữ. |
| **Code review** | Giữ version pointer trong Git | Binary diff vẫn không đọc như source code; cần quy trình review asset riêng. |
| **Backup** | Có thể quản lý Git refs và LFS objects riêng | Chỉ tải archive từ Bitbucket không phải bản backup đầy đủ LFS. |

LFS phù hợp với **file lớn, nhị phân, cần versioning cùng source**. Không phải nơi mặc định cho mọi artifact được tạo tự động, database dump thường xuyên thay đổi, dataset cực lớn hoặc tài nguyên đã có package/object storage chuyên dụng.

### 1.4. Khi nào nên chọn LFS?

| Loại file | Lựa chọn thường phù hợp |
| --- | --- |
| PSD, AI, Blender, CAD, ảnh/video nguồn | Git LFS nếu team cần version cùng repository. |
| Game assets, model nhị phân, audio sample | Git LFS nếu cần chia sẻ phiên bản qua Git. |
| Bộ test fixture nhỏ, JSON/YAML/SQL text | Git thường; LFS không cần thiết chỉ vì file được gọi là data. |
| Build output, package phát hành | Package registry hoặc artifact storage; tránh commit output build vào Git. |
| Dataset nhiều TB, dữ liệu thay đổi liên tục | Object/data lake/versioned dataset store; Git chỉ lưu manifest hoặc metadata. |
| File cấu hình nhạy cảm/secret | Secret manager; không dùng Git LFS để che giấu bí mật. |

Trước khi chọn, cân nhắc **kích thước, tần suất thay đổi, nhu cầu checkout lịch sử, dung lượng LFS, CI usage và cách nhóm làm việc với file**.

## 2. Phân biệt ba việc thường bị nhầm

### 2.1. Track file mới cho những commit sau

`git lfs track` cập nhật `.gitattributes` để Git LFS xử lý các file khớp pattern **từ các lần add/commit sau**. Lệnh này **không tự chuyển blob cũ trong lịch sử** sang LFS.

Ví dụ:

```bash
git lfs install
git lfs track "*.psd" "*.mp4"
git add .gitattributes
git commit -m "Track design and video assets with Git LFS"
```

Sau đó các file khớp pattern được thêm mới sẽ được xử lý qua LFS.

### 2.2. Chuyển file đã track trong working tree vào LFS từ commit hiện tại

Nếu file đã có trong repository nhưng nhóm chỉ muốn **commit mới trở đi** lưu pointer, có thể:

```bash
git lfs track "*.psd"
git add .gitattributes
git add --renormalize .
git status --short
git diff --cached --stat
git commit -m "Store current design assets through Git LFS"
```

`git add --renormalize .` áp dụng lại attributes cho các file đã track trong index; commit mới có thể chứa pointer thay vì blob ở snapshot mới. **Những commit trước vẫn giữ blob nhị phân trong Git history**. Vì vậy cách này không giải quyết đầy đủ vấn đề repository đã phình to bởi lịch sử cũ.

### 2.3. Di chuyển toàn bộ lịch sử đã có sang LFS

Nếu mục tiêu là giảm các Git blobs lớn đã tồn tại trong nhiều commits, cần **history migration**:

- Xác định file types/path cần chuyển.
- Chuyển những blobs tương ứng trong các commits được chọn thành LFS objects và pointer files.
- Tạo lịch sử commit mới.
- Cập nhật branches/tags/refs trên remote theo kế hoạch.
- Yêu cầu thành viên chuyển sang lịch sử mới.

**Mỗi commit được viết lại sẽ có SHA mới.** Pull request, links, signatures, CI cache và local branches có thể cần xử lý lại.

### 2.4. Bảng chọn phương pháp

| Mục tiêu | Phương pháp | Rewrite lịch sử cũ? |
| --- | --- | --- |
| Tệp lớn sẽ được thêm trong tương lai | `git lfs track` rồi commit `.gitattributes` | Không |
| Tệp đang có ở snapshot hiện tại, chỉ muốn từ nay lưu LFS | `git lfs track` + `git add --renormalize` | Không |
| Tệp lớn đã nằm trong nhiều commit, muốn loại blobs khỏi Git history | BFG `--convert-to-git-lfs` hoặc `git lfs migrate import --everything` | Có |
| Chỉ muốn xóa file khỏi HEAD | `git rm`/commit xóa file | Không; blobs cũ vẫn còn |
| Muốn giảm dung lượng Bitbucket báo cáo sau rewrite | Cần kiểm tra hidden refs, PR history và Support | Không bảo đảm chỉ bằng local GC |

## 3. Kiểm kê trước khi chọn tệp

### 3.1. Đừng migrate mọi file lớn một cách mù quáng

Trước hết cần trả lời:

1. File types nào chiếm nhiều dung lượng?
2. File nào là binary nguồn cần versioning, file nào chỉ là output có thể tạo lại?
3. Có file nào chứa secrets, dữ liệu cá nhân, license hoặc nội dung không được phép lưu lâu dài không?
4. File nào đã nằm trong branches, tags, release history và PRs?
5. Team có cần checkout các revision cũ thường xuyên không?
6. Có tool/CI nào giả định file luôn là Git blob bình thường?
7. Có ứng dụng downstream nào dùng commit SHA, tag hoặc archive URL không?
8. LFS storage hiện còn bao nhiêu, và toàn bộ phiên bản trong lịch sử cần bao nhiêu?

### 3.2. Xem file lớn trong Git history

Trên một **working clone có đủ refs**, Git LFS có lệnh phân tích:

```bash
git lfs migrate info --everything
```

Lệnh hiển thị thống kê các loại file có thể được chuyển, giúp nhóm xác định pattern. Với repository đã có LFS, có thể kiểm tra cả pointers hiện có theo tùy chọn của phiên bản Git LFS; hãy đọc `git lfs migrate info --help` trước khi sử dụng.

Một số lệnh Git hỗ trợ kiểm kê:

```bash
git count-objects -vH
git branch -a
git tag --list
git log --all --oneline --decorate -20
git lfs ls-files --all
```

Ý nghĩa:

- `git count-objects -vH`: thống kê Git objects/pack size local, không phải dung lượng LFS trên Bitbucket.
- `git branch -a`: xem local và remote-tracking branches đã fetch.
- `git tag --list`: kiểm kê tags hiện có.
- `git log --all`: kiểm tra các commit reachable qua refs local.
- `git lfs ls-files --all`: xem file đã được Git LFS quản lý trong các refs được biết.

**Không suy dung lượng repo remote chỉ từ `git count-objects`**: Bitbucket Cloud có thể lưu các refs nội bộ cho PR diffs và dữ liệu khác mà clone không thể hiện.

### 3.3. Xác định phạm vi file

Ví dụ inventory:

| Path/pattern | Kích thước/đặc điểm | Đề xuất |
| --- | --- | --- |
| `design/**/*.psd` | Nhiều bản thiết kế lớn | LFS |
| `media/**/*.mp4` | Video demo nhị phân | LFS hoặc media storage tùy retention |
| `assets/**/*.blend` | Blender source | LFS |
| `reports/*.csv` | CSV text nhỏ | Git thường |
| `build/**/*.zip` | Artifact có thể tạo lại | Package/artifact storage |
| `config/*.env` | Có thể chứa secret | Không commit; secret manager |

Pattern `--include` của `git lfs migrate` sử dụng cách khớp tương tự `.gitattributes` và phân biệt chữ hoa/chữ thường theo Git. Hãy kiểm tra file extensions như `.PNG` và `.png`, đường dẫn có dấu cách, thư mục lồng nhau và tên file bất thường trước khi migrate.

### 3.4. Dự trù LFS storage

LFS cần chứa **các phiên bản được giữ trong history**, không chỉ file hiện tại. Ví dụ một file PSD 300 MB được sửa 10 lần có thể cần nhiều LFS objects tương ứng với các phiên bản nội dung khác nhau. Việc thay đổi tên/path nhưng nội dung không đổi có thể tận dụng object content-addressed, nhưng không nên dự trù bằng cách chỉ cộng kích thước file HEAD.

Trước migration:

- Xem quota Git LFS của account/workspace theo gói đang dùng.
- Ước lượng tổng dung lượng object sau migration.
- Cộng thêm dung lượng cho lịch sử cũ, nhánh release và file đang thay đổi.
- Kiểm tra storage policy và billing/overage theo gói hiện hành.
- Để dư khoảng trống cho các lần upload và công việc phát sinh.
- Xác minh có thể tải các LFS objects lịch sử cần thiết về bản sao backup.

Atlassian công bố quota LFS theo plan và cho phép mua thêm dung lượng; mức phân bổ/giá có thể thay đổi. **Không nhầm “không giới hạn kích thước một file LFS” với “không giới hạn tổng dung lượng LFS”.**

## 4. Chuẩn bị môi trường và kế hoạch migration

### 4.1. Yêu cầu trên máy migration

Máy hoặc runner thực hiện migration cần:

- Git phiên bản được tổ chức hỗ trợ.
- **Git LFS** đã cài và lệnh `git lfs version` hoạt động.
- Quyền đọc toàn bộ refs repository và quyền ghi cần thiết để cập nhật remote sau khi được duyệt.
- Dung lượng đĩa đủ cho mirror clone, bản backup, LFS objects, packfiles và các bản sao trung gian.
- Kết nối tới Bitbucket Cloud Git endpoint và LFS endpoint.
- Công cụ migration đã được thẩm định: **BFG Repo-Cleaner** hoặc `git lfs migrate`.
- Người chịu trách nhiệm migration và người có quyền quyết định dừng/khôi phục.

Kiểm tra phiên bản:

```bash
git --version
git lfs version
git lfs env
```

`git lfs install` cài hooks/filters cho người dùng hiện tại. Có thể dùng `git lfs install --local` nếu chỉ muốn cấu hình cho repository cụ thể. Mỗi thành viên sẽ cần Git LFS client để checkout các nội dung LFS sau migration.

### 4.2. Chốt phạm vi và owner

Trước khi chạy:

| Hạng mục | Người phụ trách | Kết quả cần có |
| --- | --- | --- |
| Repository, workspace, URL | Repository owner | Định danh đúng remote và quyền truy cập. |
| File patterns | Developer/asset owner | Danh sách path/extension được duyệt. |
| Branches/tags/releases | Maintainer/release owner | Inventory đầy đủ refs và phụ thuộc. |
| PRs/open reviews | PR owners | Kế hoạch xử lý PR và review đang mở. |
| Local unpushed work | Từng contributor | Đã push hoặc export/backup riêng. |
| CI/Pipelines/webhooks | Platform/DevOps | Kế hoạch dừng automation ghi refs và xác minh sau. |
| LFS quota/storage | Workspace admin | Đủ dung lượng cho mọi phiên bản cần migrate. |
| Backup/restore | Repository owner | Bản sao Git + LFS objects và người xác minh. |
| Communication | Project lead | Lịch freeze, thời điểm mở lại và hướng dẫn clone mới. |

### 4.3. Cửa sổ đóng băng thay đổi

Migration rewrite history phải diễn ra trong một **maintenance window**:

1. Thông báo giờ bắt đầu/kết thúc, người thực hiện và kênh incident.
2. Yêu cầu tất cả developer push thay đổi đã hoàn tất lên remote **trước freeze**.
3. Những thay đổi chưa thể push phải được export/backup theo quy trình; ghi rõ owner và cách phục hồi.
4. Tạm dừng merges, pushes, bot updates, scheduled jobs và automation có thể ghi refs.
5. Dùng branch/repository permissions để ngăn pushes trong thời gian migration, chỉ cấp quyền cho migration owner.
6. Đánh dấu các PR đang mở, reviewer và trạng thái CI; thống nhất đóng/giữ và cập nhật sau rewrite.
7. Không cho phép developer tiếp tục commit/push lên clone cũ sau thời điểm freeze.
8. Chỉ mở lại repository sau khi kiểm tra remote refs, LFS objects và bản clone mới.

Atlassian nhấn mạnh tất cả thành viên phải push công việc trước migration; những thay đổi chưa push có thể **không thể merge lại dễ dàng** sau khi lịch sử bị viết lại.

### 4.4. Tạo bản sao đầy đủ

Với Bitbucket Cloud, Atlassian hướng dẫn dùng **mirror clone** để lấy toàn bộ branches và tags có thể truy cập:

```bash
git clone --mirror git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog.git
```

Mirror clone là bare repository, không có working tree thông thường. Nếu repository **đã có LFS objects từ trước**, cần tải toàn bộ LFS content theo refs:

```bash
cd asset-catalog.git
git lfs fetch --all origin
```

**Git mirror clone không tự bảo đảm mọi LFS objects đã được tải**. Bước fetch LFS riêng rất quan trọng nếu cần backup đầy đủ các objects hiện có.

Sao lưu mirror folder ra vị trí độc lập, có kiểm soát truy cập:

```powershell
# Windows PowerShell; chạy từ thư mục cha chứa asset-catalog.git.
Copy-Item -LiteralPath .\asset-catalog.git -Destination .\asset-catalog.git.backup -Recurse
```

Hoặc trên Linux/macOS:

```bash
cp -a asset-catalog.git asset-catalog.git.backup
```

Kiểm tra backup có thể mở/đọc và nằm trên storage khác hoặc snapshot được bảo vệ. **Không** chỉ giữ backup trong cùng ổ đĩa dễ bị đầy hoặc hỏng cùng bản gốc. Nếu repository đã có LFS, bảo đảm bản backup chứa các object đã tải về.

### 4.5. Kiểm tra refs và bản sao trước rewrite

Trong mirror clone:

```bash
git show-ref
git for-each-ref --format="%(refname) %(objectname)"
git count-objects -vH
```

Lưu inventory **ở nơi quản trị migration**:

- Ref name và SHA cũ.
- Danh sách branch/tag quan trọng.
- PR đang mở và PR đã merge có liên quan.
- Commit SHA được pipeline/deployment/release system tham chiếu.
- Các clone/fork hoặc mirrors downstream.
- Các file/path đã chọn chuyển sang LFS.
- Thời gian backup và người xác minh.

Không đăng công khai danh sách repository/branch nội bộ nếu đó là metadata nhạy cảm.

### 4.6. Thử trên bản sao trước

Trước production:

1. Tạo một repository sandbox hoặc bản sao cô lập từ backup.
2. Chạy cùng patterns và công cụ migration dự kiến.
3. So số refs/commits trước và sau, số file LFS, dung lượng Git/LFS.
4. Checkout branch/tag lịch sử và mở file thực tế.
5. Chạy build/test có sử dụng assets lớn.
6. Xác nhận commit SHA đổi như mong đợi và PR/test references cần cập nhật.
7. Kiểm tra thời gian thực hiện và dung lượng upload.
8. Ghi lại lỗi và chỉnh kế hoạch trước cửa sổ production.

**Không thử migration lần đầu trên remote production.**

## 5. Cài LFS tracking cho các commit mới

### 5.1. Cài Git LFS

Trên mỗi máy developer:

```bash
git lfs install
git lfs version
```

Lệnh `git lfs install` thường chỉ cần chạy một lần cho user. Nếu môi trường có policy riêng, dùng lệnh cài đặt chính thức theo OS và phân phối Git LFS được tổ chức phê duyệt.

### 5.2. Thêm pattern được nhóm duyệt

Ví dụ nhóm asset thiết kế:

```bash
git lfs track "*.psd" "*.blend" "*.mp4"
git lfs track
git diff -- .gitattributes
```

Lệnh cập nhật file `.gitattributes`. Các dòng có thể tương tự:

```gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.blend filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
```

`-text` phù hợp với các định dạng nhị phân trong ví dụ. Đừng áp dụng cùng pattern cho mọi file text chỉ vì muốn giảm dung lượng; pattern phải phản ánh loại file và workflow.

### 5.3. Commit `.gitattributes`

```bash
git add .gitattributes
git diff --cached -- .gitattributes
git commit -m "Track binary assets with Git LFS"
git push origin main
```

Commit `.gitattributes` sớm giúp các clone mới biết quy tắc xử lý file. Với repository nhiều team, đưa thay đổi này qua PR/code review, thống nhất patterns và cập nhật tài liệu onboarding.

### 5.4. Thêm file mới vào LFS

Sau khi tracking được commit:

```bash
git add assets/hero.psd
git status --short
git diff --cached --stat
git commit -m "Add hero artwork through Git LFS"
git push origin feature/add-hero-artwork
```

Git LFS hook sẽ upload object khi push. Nếu Git LFS client chưa được cài hoặc hook không hoạt động, có thể xảy ra tình trạng pointer/object không được upload đúng; xác minh trước khi merge.

### 5.5. Kiểm tra file đang được LFS quản lý

```bash
git check-attr filter diff merge -- assets/hero.psd
git lfs ls-files
git lfs status
```

Kết quả nên cho thấy file có filter `lfs` và xuất hiện trong danh sách LFS. Sau khi commit, có thể xem pointer trong Git:

```bash
git show HEAD:assets/hero.psd
```

Lệnh trên hiển thị nội dung pointer, không phải file binary đầy đủ. Không dùng lệnh này để in dữ liệu lớn hoặc dữ liệu nhạy cảm ra log công khai.

### 5.6. Chuyển snapshot hiện tại nhưng giữ lịch sử cũ

Nếu nhóm **chưa muốn rewrite toàn bộ history**, có thể dùng:

```bash
git lfs track "*.psd"
git add .gitattributes
git add --renormalize .
git diff --cached --stat
git commit -m "Move current PSD files to Git LFS"
git push origin main
```

Kết quả: snapshot mới lưu pointer cho file matching; **blob cũ vẫn nằm trong các commits trước**. Chỉ chọn cách này khi mục tiêu là tránh phát sinh blob mới và team chấp nhận kích thước history cũ chưa được giải quyết.

## 6. Viết lại lịch sử bằng BFG Repo-Cleaner

### 6.1. Khi nào dùng BFG?

Atlassian có hướng dẫn **Use BFG to migrate a repo to Git LFS** cho repository Bitbucket Cloud hiện có. BFG là công cụ bên thứ ba, có thể chuyển các file matching sang Git LFS và rewrite lịch sử. Tuy nhiên:

- BFG **không phải công cụ do Atlassian hỗ trợ**; bài hướng dẫn của Atlassian nêu nội dung chỉ mang tính giáo dục.
- BFG rewrite Git history của repository.
- Quá trình có thể mất thời gian; mọi thành viên cần ngừng làm việc trên repository cũ.
- Atlassian yêu cầu backup và đủ LFS storage cho file ở **mọi thời điểm trong lịch sử**, không chỉ phiên bản hiện tại.
- `--no-blob-protection` bỏ qua cơ chế bảo vệ blob mới nhất mặc định của BFG; cần hiểu rõ trước khi dùng.

Nếu nhóm chọn BFG, cần một người có kinh nghiệm Git chịu trách nhiệm, review command, patterns, refs và kết quả sandbox trước.

### 6.2. Bước 1 — Mirror clone và backup

Chỉ thực hiện sau khi đã freeze repository:

```bash
git clone --mirror git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog.git
```

Tạo bản backup độc lập như phần 4. Nếu repository đã có LFS objects, tải chúng bằng `git lfs fetch --all origin` trong mirror clone trước khi sao lưu.

Mirror clone giúp lấy các branches/tags và refs mà tài khoản có quyền đọc. Nó **không sao chép toàn bộ hidden refs do Bitbucket quản lý** hoặc các bản sao của thành viên; inventory PR/clone/fork vẫn phải làm riêng.

### 6.3. Bước 2 — Chạy BFG với patterns đã được duyệt

Ví dụ minh họa chuyển toàn bộ file PNG và MP4 trong lịch sử:

```bash
java -jar /tools/bfg/bfg.jar \
  --convert-to-git-lfs "*.{png,mp4}" \
  --no-blob-protection \
  asset-catalog.git
```

Trong ví dụ này:

- `--convert-to-git-lfs` yêu cầu BFG thay các file matching bằng LFS pointers.
- `*.{png,mp4}` là pattern ví dụ; chỉ chuyển đúng file types nhóm đã kiểm kê.
- `--no-blob-protection` cho phép BFG chuyển cả các blob mới nhất mà cơ chế bảo vệ mặc định có thể giữ lại.
- `asset-catalog.git` là bare mirror clone đã backup.

**Không copy nguyên patterns của ví dụ** nếu repository có file PNG/MP4 không nên đưa vào LFS. Xác nhận file types/paths, case-sensitive extensions và tổng dung lượng trước.

### 6.4. Bước 3 — Cài Git LFS hook trong mirror repository

Sau khi BFG hoàn tất:

```bash
cd asset-catalog.git
git lfs install
```

Trong bare repository, lệnh này cài cấu hình/hook cần thiết, gồm pre-push hook để chuyển LFS objects khi push. Kiểm tra output của công cụ và `.gitattributes` sau migration; đừng giả định mọi pattern cho file mới đã được cấu hình đúng chỉ vì lịch sử đã chuyển.

### 6.5. Bước 4 — Kiểm tra kết quả trước khi push

Trước khi cập nhật remote:

- Xem `git show-ref` và đối chiếu inventory refs.
- Xác định commit SHA cũ/mới, tags và branches bị rewrite.
- Kiểm tra các pointer files và `.gitattributes` trong các branch quan trọng.
- Kiểm tra công cụ báo file types nào đã migrate.
- Chạy checkout/test trên bản clone kiểm chứng riêng.
- Đảm bảo LFS objects được tải/đọc đúng và quota đủ.
- Kiểm tra signed commits/tags và release systems phụ thuộc SHA.

Không push nếu branch/tag quan trọng bị mất, pattern migrate quá rộng/hẹp hoặc object LFS chưa được tạo đúng.

### 6.6. Bước 5 — Force-push có kiểm soát

Hướng dẫn Atlassian cho BFG dùng:

```bash
git push --force
```

Trong bare mirror clone, cấu hình mirror push có thể cập nhật nhiều refs. Vì vậy:

1. Xác minh remote đúng repository và không có pushes trong freeze window.
2. Đối chiếu refs local/remote với inventory; xác định ref nào sẽ được cập nhật.
3. Người phụ trách xác nhận backup và thử nghiệm đã đạt.
4. Thực hiện **một lần push có kế hoạch** để upload LFS objects và thay lịch sử remote.
5. Theo dõi output, LFS upload errors và kết quả refs.
6. Nếu có lỗi, dừng; không lặp force-push hoặc thử các refspec ngẫu nhiên.

Với quy trình không dùng mirror push, có thể push **từng ref đã kiểm kê** bằng refspec chính xác và `--force-with-lease` với expected SHA đã ghi nhận. Ví dụ:

```bash
OLD_MAIN_SHA=REPLACE_WITH_FULL_OLD_SHA
git push --force-with-lease="refs/heads/main:$OLD_MAIN_SHA" \
  origin refs/heads/main:refs/heads/main
```

Thay `REPLACE_WITH_FULL_OLD_SHA` bằng SHA remote đã xác minh trước freeze; local ref phải là commit đã rewrite. Lặp cho từng branch/tag theo kế hoạch. `--force-with-lease` giúp từ chối ghi đè nếu remote đã thay đổi ngoài dự kiến, nhưng **không thay thế backup, freeze hay review ref list**.

**Không** dùng `git push --mirror` hoặc `--force --all` một cách máy móc: chúng có thể cập nhật/xóa nhiều refs hơn phạm vi dự kiến tùy cấu hình. Không cố ghi đè các refs nội bộ PR do Bitbucket quản lý.

### 6.7. BFG có thể không làm giảm dung lượng remote như mong đợi

Atlassian cảnh báo Bitbucket Cloud lưu **các references bổ sung** cho commit/PR để bảo toàn diff của những pull request đã merge. Các refs này có thể không xuất hiện trong clone thông thường. Vì vậy:

- Git history ở local có thể nhẹ hơn sau BFG.
- Dung lượng repository Bitbucket Cloud báo cáo **không nhất thiết giảm tương ứng**.
- Nếu muốn xác định/xóa hidden refs, cần liên hệ Atlassian Support.
- Việc xóa các refs nội bộ có thể làm mất **dữ liệu pull request lịch sử**.

Không yêu cầu Support xóa refs chỉ để giảm con số storage nếu chưa đánh giá tác động tới PR audit/history.

## 7. Phương án thay thế: Git LFS native migrate

### 7.1. Khi nào cân nhắc `git lfs migrate import`?

Git LFS có lệnh native `migrate import` để chuyển blobs trong Git history thành LFS pointers. Cách này phù hợp với đội muốn sử dụng công cụ Git LFS thay vì BFG. Cả hai cách đều rewrite commit IDs khi chuyển lịch sử cũ; **không chạy đồng thời BFG và native migrate trên cùng một bản sao rồi push kết quả lẫn lộn**.

### 7.2. Kiểm tra trước

Trên một **working clone riêng** đã fetch đầy đủ refs:

```bash
git fetch --all --tags
git lfs migrate info --everything
```

Chọn file patterns chính xác. Ví dụ:

```bash
git lfs migrate info --everything --include="*.psd,*.mp4,assets/models/*"
```

`--include` của `git lfs migrate` dùng quy tắc matching tương tự `.gitattributes`, phân tách nhiều patterns bằng dấu phẩy. Pattern đường dẫn dùng dấu `/`, không dùng dấu gạch chéo ngược của Windows. Kiểm tra file extension viết hoa/thường vì matching có thể phân biệt chữ hoa/chữ thường.

### 7.3. Chạy migration trên clone đã backup

Ví dụ:

```bash
git lfs migrate import \
  --everything \
  --include="*.psd,*.mp4,assets/models/*" \
  --object-map=../asset-catalog-commit-map.csv
```

Giải thích:

- `import` chuyển file blobs matching trong Git history sang LFS.
- `--everything` yêu cầu xử lý các refs local được công cụ nhận diện; remote refs trên Bitbucket **không tự cập nhật**.
- `--include` giới hạn patterns cần migrate.
- `--object-map` ghi mapping SHA cũ → SHA mới để hỗ trợ đối chiếu commit, PR, build và release records.

Lệnh này rewrite lịch sử của clone local. Chỉ thực hiện sau backup, freeze và thử nghiệm sandbox. Kiểm tra help của **phiên bản Git LFS đã cài** trước khi dùng tùy chọn cụ thể.

### 7.4. Push các refs đã rewrite

`git lfs migrate import --everything` không tự push lịch sử mới lên Bitbucket. Sau khi kiểm tra commit map và refs, push theo danh sách đã được duyệt. Với working clone, ví dụ cho một branch:

```bash
OLD_MAIN_SHA=REPLACE_WITH_FULL_OLD_SHA
git push --force-with-lease="refs/heads/main:$OLD_MAIN_SHA" \
  origin refs/heads/main:refs/heads/main
```

Với tags hoặc nhiều branches, lập refspec riêng và xác nhận SHA cũ/mới. Nếu tag được ký, rewrite có thể làm chữ ký cũ không còn hợp lệ; tag cần được tạo/ký lại theo release policy.

### 7.5. Chọn BFG hay native migrate?

| Tiêu chí | BFG | `git lfs migrate import` |
| --- | --- | --- |
| Hướng dẫn Bitbucket Cloud | Atlassian có bài hướng dẫn riêng | Git LFS có tài liệu chính thức |
| Cách làm | Công cụ bên thứ ba, thường dùng mirror clone | Lệnh tích hợp trong Git LFS trên clone |
| Phạm vi | Theo pattern được BFG hỗ trợ, hướng dẫn Atlassian rewrite toàn history | Có thể giới hạn theo include/exclude và refs |
| Mapping commit | Cần phương án ghi nhận/đối chiếu riêng theo tool | Có tùy chọn `--object-map` |
| Hỗ trợ Atlassian | BFG không được Atlassian support; tài liệu chỉ mang tính giáo dục | Git LFS là công cụ client; vẫn phải tự quản lý migration |
| Rủi ro chính | Rewrite history, no-blob-protection, force-push | Rewrite refs, sai phạm vi include, push thiếu branches/tags |

Chọn **một phương pháp**, thử trên bản sao và ghi lại phiên bản công cụ/command. Không trộn kết quả từ nhiều công cụ trên cùng bản migration.

## 8. Xác minh sau khi migrate

### 8.1. Kiểm tra `.gitattributes` và pointer

Trong clone đã rewrite:

```bash
git status --short
git check-attr filter diff merge -- assets/hero.psd
git lfs ls-files --all
git lfs status
git show HEAD:assets/hero.psd
```

Kỳ vọng:

- Working tree không có thay đổi ngoài dự kiến.
- File đã chọn có `filter: lfs` theo `.gitattributes`.
- `git lfs ls-files --all` liệt kê file LFS trong refs được kiểm tra.
- `git show HEAD:path` trả về **pointer** với `oid sha256` và `size`, không phải binary nguyên gốc.
- File working tree sau checkout có nội dung đầy đủ khi LFS object được tải thành công.

### 8.2. Kiểm tra LFS objects

```bash
git lfs fetch --all origin
git lfs fsck
git lfs ls-files --all
```

`git lfs fetch --all origin` tải các LFS objects theo refs từ remote trước; `git lfs fsck` sau đó kiểm tra consistency của objects đã có trong clone. Thứ tự và phạm vi kiểm tra phải phù hợp với trạng thái local/remote.

Để xác minh file thực tế:

1. Checkout một commit/tag quan trọng.
2. Chạy `git lfs pull` hoặc để Git LFS smudge tải nội dung theo cấu hình.
3. Mở file bằng ứng dụng phù hợp.
4. So checksum với bản backup hoặc nguồn chuẩn.
5. Kiểm tra build/test có sử dụng file đó.

Trên Windows PowerShell, có thể tính SHA-256 của file đã checkout:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\assets\hero.psd
```

Trên Linux/macOS:

```bash
sha256sum assets/hero.psd
```

So sánh với checksum từ bản sao trước migration nếu có. LFS pointer có `oid sha256` tương ứng với nội dung object; checksum file checkout giúp xác minh dữ liệu thực.

### 8.3. Kiểm tra branches, tags và commit map

So sánh:

| Trước migration | Sau migration |
| --- | --- |
| Branch refs/SHA cũ | Branch refs/SHA mới theo mapping |
| Tag names/SHA cũ | Tag targets mới và trạng thái chữ ký |
| PR source/destination SHA | PR cần cập nhật/recreate theo chính sách |
| Release manifests | Commit IDs, artifact provenance và source references mới |
| CI cache keys | Cache cần làm mới nếu dựa trên SHA/ref cũ |
| Webhook consumers | Các tích hợp không còn giả định SHA cũ |

Nếu dùng `--object-map`, lưu mapping ở nơi có phân quyền để hỗ trợ audit và cập nhật hệ thống downstream. Không xóa commit map trước khi PR/release/deployment owners xác nhận đã xử lý xong.

### 8.4. Clone sạch để kiểm chứng remote

Sau khi push thành công, tạo một **fresh clone** trong thư mục kiểm thử:

```bash
git clone git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog-verify
cd asset-catalog-verify
git lfs version
git lfs pull
git lfs fsck
git lfs ls-files
```

Fresh clone giúp kiểm tra dữ liệu mà một developer mới nhận được từ remote. Mở một số file lớn và chạy build/test có dùng asset. **Không dùng clone migration local đã có LFS objects cache** làm bằng chứng duy nhất rằng remote đã upload đầy đủ.

### 8.5. Phân biệt pointer đúng và lỗi tải object

Một pointer file hiển thị trong working tree có thể là:

- **Đúng chủ đích** khi LFS smudge bị tắt hoặc clone chỉ lấy pointer.
- **Dấu hiệu lỗi** khi Git LFS không tải được object do credential/network/permission hoặc object chưa upload.

Nếu script/build chạy mà không có nội dung file thật, không nên để hệ thống tiếp tục với pointer text. Kiểm tra:

- `git lfs version` trên máy/runner.
- LFS endpoint và authentication.
- `GIT_LFS_SKIP_SMUDGE` hoặc cấu hình skip-download-errors.
- `git lfs pull` và log lỗi.
- LFS object đã upload và được remote cấp quyền truy cập chưa.

Atlassian có tài liệu về tùy chọn skip download errors; **không bật tùy chọn này làm mặc định cho CI** vì Git command có thể báo thành công trong khi file thực chưa tải được.

## 9. Phối hợp toàn nhóm khi viết lại lịch sử

### 9.1. Vì sao không thể chỉ báo “đã force-push xong”?

Git là hệ phân tán. Mỗi developer có clone riêng với branch và commit IDs cũ. Nếu một clone cũ tiếp tục push sau migration, nó có thể:

- Đưa commit cũ trở lại lịch sử remote.
- Tạo nhánh phân kỳ hoặc conflict khó xử lý.
- Làm mất công sức đã rewrite hoặc làm lộ lại blobs lớn.
- Tạo PR dựa trên base SHA cũ.
- Kích hoạt CI/deploy với commit không còn là lịch sử chuẩn.

Vì vậy **team synchronization** là một phần của migration, không phải việc phụ sau khi công cụ chạy xong.

### 9.2. Timeline phối hợp mẫu

```mermaid
flowchart TD
    A["Thông báo migration<br/>owner + window + scope"] --> B["Contributors push mọi work<br/>hoặc backup riêng"]
    B --> C["Freeze pushes, merges,<br/>bots và scheduled writers"]
    C --> D["Mirror clone + LFS fetch<br/>+ backup"]
    D --> E["Dry run trên sandbox<br/>review refs/patterns"]
    E --> F{"Go / No-go"}
    F -- "No-go" --> R["Khôi phục từ backup<br/>điều tra và lên lịch lại"]
    F -- "Go" --> G["Rewrite history<br/>BFG hoặc native migrate"]
    G --> H["Upload LFS objects<br/>và cập nhật refs"]
    H --> I["Fresh clone + fsck<br/>build/test/checksum"]
    I --> J["Thông báo SHA/ref mới<br/>mọi người clone lại"]
    J --> K["Cập nhật PR/CI/tags<br/>và xác nhận downstream"]
    K --> L["Mở lại pushes/merges<br/>theo quyền bình thường"]
```

Các mốc thời gian cụ thể do project owner chọn; không dùng cùng một thời lượng cho repository nhỏ và repo có nhiều branches/PRs.

### 9.3. Trước freeze: xử lý công việc chưa push

Mỗi contributor phải:

1. Kiểm tra `git status`, local branches và commits chưa push.
2. Push các branch/commit đã được review và được phép.
3. Với công việc chưa hoàn chỉnh, trao đổi owner để chọn phương án backup.
4. Với code chưa push, có thể tạo patch/bundle theo quy trình Git của team.
5. Với binary lớn chưa push, lưu bản file gốc ngoài clone và checksum; sau migration add lại bằng LFS.
6. Ghi rõ owner, branch cũ, commit SHA và cách đưa thay đổi vào branch mới.

Không để một developer tiếp tục làm việc trên clone cũ trong lúc migration đang diễn ra.

### 9.4. Sau rewrite: không tiếp tục dùng clone cũ như bình thường

Atlassian hướng dẫn các thành viên **xóa clone cũ và clone lại repository đã chuyển LFS**. Trong vận hành thực tế, để tránh mất local work, có thể:

1. Đóng IDE/terminal đang sử dụng clone cũ.
2. Đổi tên hoặc di chuyển clone cũ vào vùng lưu tạm có backup, đánh dấu **READ-ONLY / DO NOT PUSH**.
3. Clone repository mới vào một thư mục mới.
4. Cài Git LFS và xác minh file LFS được checkout.
5. Chạy build/test và kiểm tra remote/branch.
6. Chuyển những thay đổi chưa push sang clone mới bằng patch/cherry-pick có kiểm tra.
7. Chỉ xóa clone cũ khi owner xác nhận không còn dữ liệu cần giữ.

**Không chỉ chạy `git pull` trong clone cũ** rồi nghĩ lịch sử đã được thay thế. Branch local, reflogs, tags và refs cũ có thể còn tồn tại; push nhầm có thể đưa history cũ trở lại.

### 9.5. Chuyển thay đổi chưa push sang lịch sử mới

Đối với thay đổi source code thuần, team có thể:

- Export patch từ commit chưa push và áp dụng lên branch mới sau khi review.
- Cherry-pick commit cần giữ nếu nội dung và parent phù hợp.
- Tạo branch mới trên base mới rồi sửa/re-apply thay đổi thủ công.

Ví dụ minh họa cho commit code:

```bash
# Thay bằng SHA đầy đủ của commit chưa push đã xác định
OLD_COMMIT_SHA=REPLACE_WITH_FULL_COMMIT_SHA
git format-patch -1 "$OLD_COMMIT_SHA" --stdout > ../local-work.patch

# Trong clone mới: áp dụng patch sau khi kiểm tra nội dung
git am ../local-work.patch
```

Lệnh patch không phải phương án hoàn hảo cho mọi binary. Với file LFS lớn, copy file thật từ backup, kiểm tra checksum, đưa vào clone mới và add theo `.gitattributes`. Không đưa pointer cũ vào working tree nếu object không còn được remote mới phục vụ.

### 9.6. PRs, reviewers và merge checks

History rewrite có thể làm PRs đang mở dựa trên source/base SHA cũ. Nhóm cần:

- Lưu PR IDs, source/destination refs và reviewer status trước freeze.
- Quyết định đóng, recreate hoặc cập nhật PR theo khả năng Bitbucket.
- Đọc lại diff trên lịch sử mới; không giả định approval cũ vẫn hợp lệ.
- Chạy lại Pipelines và merge checks trên commit mới.
- Xác minh các PR đã merge có cần giữ diff/audit history không.
- Không cố push các hidden PR refs hoặc sửa thủ công refs do Bitbucket quản lý.

Với merged PRs, Bitbucket Cloud có thể lưu refs bổ sung để giữ diff. Nếu cần xử lý những refs này, làm việc với Atlassian Support và đánh giá mất mát dữ liệu PR trước.

### 9.7. Tags, release và chữ ký

Rewrite commit làm SHA thay đổi, vì vậy:

- Tag annotated có thể trỏ tới object mới hoặc cần được tạo lại.
- Chữ ký commit/tag cũ không xác thực cho commit SHA mới.
- Release notes, manifests, artifact provenance và deployment records cần mapping.
- CI cache key dùng commit SHA cũ có thể không còn hiệu lực.
- Các hệ thống webhook/deployment có thể lưu SHA cũ; cập nhật hoặc đánh dấu lịch sử.
- Downstream repository/submodule pin commit cũ cần chuyển sang SHA mới.

Không xóa tags cũ hoặc ký lại hàng loạt khi chưa có release owner xác nhận. Lưu commit map để giữ truy vết.

## 10. Những giới hạn cần biết của Git LFS trên Bitbucket Cloud

### 10.1. Storage theo gói

Git LFS storage của Bitbucket Cloud phụ thuộc plan. Trang Storage policy của Atlassian hiện liệt kê mức phân bổ theo tier:

| Plan được tài liệu nêu | LFS storage |
| --- | ---: |
| Free (tối đa 5 users) | 1 GB |
| Academic | 5 GB |
| Standard (5+ users) | 5 GB |
| Premium (5+ users) | 10 GB |

Các mức và chính sách thương mại có thể thay đổi. Trước migration, kiểm tra quota thực tế trong **Bitbucket account settings → Git LFS** và pricing policy đang áp dụng. Atlassian hiện ghi không có giới hạn kích thước cho **một file LFS** được push, nhưng tổng LFS storage vẫn bị giới hạn theo plan và phần mua thêm.

### 10.2. Fork không tự sao chép LFS objects

Theo tài liệu giới hạn hiện tại của Atlassian, khi fork repository có Git LFS:

- Git pointer files được copy sang fork.
- LFS objects không được copy sang remote storage mới của fork.
- Pointer có thể vẫn tham chiếu storage gốc mà fork không có quyền truy cập.
- Cross-fork pull requests cũng bị ảnh hưởng nếu LFS objects chưa được chuyển.

Nếu cần tạo fork độc lập, làm theo hướng dẫn Bitbucket:

```bash
# Trong clone của fork:
git remote add old-origin git@bitbucket.org:acme-lab/asset-catalog.git
git lfs fetch --all old-origin
git lfs push --all origin
git lfs pull
```

Các bước này yêu cầu quyền đọc LFS objects từ repository gốc và quyền push LFS objects vào fork. Xác minh quyền/đối tượng sau khi chuyển; không giả định fork đã tự chứa toàn bộ file chỉ vì Git pointer files đã xuất hiện.

### 10.3. Repository archive không chứa LFS objects

Archive tải từ Bitbucket cho repository/branch/tag có LFS chỉ chứa **pointer references**, không chứa nội dung file LFS thực. Vì vậy archive tải từ giao diện **không phải full backup** của repository có LFS.

Để backup thủ công:

```bash
git clone git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog-backup
cd asset-catalog-backup
git fetch --all --tags
git lfs fetch --all origin
```

Sau khi tải đủ Git refs và LFS objects, archive thư mục clone bằng công cụ backup được phê duyệt. Nếu chỉ clone branch main và không fetch toàn bộ LFS history, archive chỉ đại diện cho dữ liệu đã lấy về; không tuyên bố đã backup mọi object lịch sử.

### 10.4. Repository có LFS không thể transfer theo cách thông thường

Atlassian hiện ghi **repository transfer bị vô hiệu hóa** đối với repo đã có LFS files, vì owner mới có thể không được cấp quyền tới LFS objects và một số metadata PR/issues không chuyển đúng.

Nếu cần chuyển workspace/owner, không bấm Transfer theo quy trình thông thường rồi kỳ vọng LFS hoạt động. Phương án được tài liệu mô tả là:

1. Clone repository cũ.
2. Fetch toàn bộ LFS objects bằng `git lfs fetch --all origin`.
3. Tạo repository mới ở workspace đích.
4. Thêm remote mới.
5. Push Git branches/tags theo kế hoạch.
6. Push LFS objects bằng `git lfs push --all new-origin`.
7. Cập nhật remotes trên clone mới.
8. Thiết lập lại users/permissions và chấp nhận rằng metadata như issues/PRs không tự được copy.

Đây là một **repository migration khác**, không phải chỉ đổi remote URL. Phải có owner chịu trách nhiệm metadata, access controls, webhooks và CI.

### 10.5. Git LFS locking không được hỗ trợ trên Bitbucket Cloud

Git LFS có cơ chế file locking trong một số hosting providers, nhưng Atlassian hiện ghi **Bitbucket Cloud không hỗ trợ Git LFS lock functionality**.

Với file nhị phân khó merge:

- Quy định owner/nhóm phụ trách asset.
- Dùng branch riêng cho thay đổi asset và PR review.
- Dùng công cụ quản lý file/asset bên ngoài nếu cần locking thật.
- Tránh hai người sửa cùng binary song song mà không trao đổi.
- Nếu cần cơ chế khóa, kiểm tra giải pháp được tổ chức phê duyệt thay vì giả định `git lfs lock` hoạt động trên Cloud.

### 10.6. Xóa LFS objects là thao tác phá hủy

Atlassian cảnh báo xóa LFS file khỏi remote storage là **destructive**:

- Git pointer files vẫn còn trong repository.
- Branch/tag/revision tham chiếu pointer có thể không checkout được.
- File LFS đã xóa có thể không khôi phục được nếu không có backup.
- Dùng BFG xóa pointer trong core repo không đồng nghĩa object LFS remote đã bị xóa.

**Không xóa LFS objects để thử giảm quota** trong migration. Trước khi reclaim storage, cần backup đầy đủ, xác định tất cả refs đang tham chiếu, hiểu retention và được repository owner phê duyệt.

### 10.7. Hidden refs và PR history

Sau khi rewrite, local Git size có thể giảm nhưng Bitbucket Cloud vẫn báo repository size cao vì service giữ thêm references cho merged PR diffs. Atlassian Support có thể giúp xác định/xóa những refs này, nhưng xóa có thể làm mất **historic pull request data**.

Tách hai mục tiêu:

- **Git LFS migration**: chuyển blobs trong refs được rewrite sang LFS pointers.
- **Remote repository storage cleanup**: xử lý các references/object còn được Bitbucket giữ theo service policy.

Không hứa với team rằng BFG chắc chắn làm con số repository size trên Bitbucket giảm ngay.

## 11. Tích hợp Git LFS với Bitbucket Pipelines và runner

### 11.1. CI phải lấy được nội dung thật

Sau migration, Git checkout có thể cần Git LFS để tải file thật. Build script không thể dùng pointer text thay cho asset. Kiểm tra trong runner:

```bash
git lfs version
git lfs ls-files
git lfs pull
```

Nếu runner image không có Git LFS, chọn image đã được duy trì/cập nhật có Git LFS hoặc cài đặt theo quy trình bảo mật. Không cài package từ nguồn không tin cậy trong mọi build chỉ để “chữa nhanh”.

### 11.2. Ví dụ pipeline dùng asset LFS

Ví dụ dưới đây giả định runner image đã cài Git LFS và repository có file `assets/hero.psd` được track:

```yaml
image: atlassian/default-image:4

pipelines:
  default:
    - step:
        name: Verify LFS assets before build
        script:
          - git lfs version
          - git lfs pull
          - test -s assets/hero.psd
          - ./scripts/build.sh
```

Đây là cấu hình minh họa. Hãy xác minh image version thực tế có Git LFS hay không, đường dẫn asset đúng và `build.sh` là script được review. `test -s` chỉ kiểm tra file tồn tại/không rỗng; cần thêm checksum hoặc kiểm thử ứng dụng nếu muốn xác minh nội dung.

### 11.3. LFS và self-hosted runner

Với self-hosted runner:

- Cần network/DNS/TLS truy cập Bitbucket Git và LFS endpoints.
- Runner identity cần quyền đọc repository và LFS content.
- Đảm bảo Git LFS client version và hooks/filters hoạt động.
- Không để LFS objects/cache chứa dữ liệu nhạy cảm trên host dùng chung mà không có retention/permissions.
- Theo dõi dung lượng đĩa và cache vì LFS objects có thể chiếm nhiều dung lượng local.
- Nếu dùng runner ephemeral, kiểm tra mỗi job có tải đủ objects cần thiết.
- Không bật skip-download-errors để build “xanh giả” khi thiếu assets.

### 11.4. Pipelines PR và fork

Bitbucket Cloud có giới hạn về việc LFS objects không tự copy sang fork. Do đó:

- PR từ fork có thể hiển thị pointer nhưng runner không tải được LFS object.
- Không cấp secret/runner nhạy cảm cho fork chỉ để giải quyết lỗi download.
- Xác minh fork đã có LFS objects hoặc dùng workflow branch nội bộ theo policy.
- Ghi rõ các PR cross-fork bị ảnh hưởng trước migration và cách xử lý.
- Merge PR từ fork không tự đảm bảo LFS object đã chuyển vào remote store đích.

### 11.5. Webhooks và automation

History rewrite thay đổi commit SHAs. Webhook consumers, deployment scripts, commit status, bot và external systems có thể giữ SHA cũ:

- Kiểm tra automation có pin commit SHA hoặc ref cụ thể.
- Xác minh build/deploy được kích hoạt trên commit mới.
- Xử lý duplicate/outdated webhook deliveries nếu hệ thống có lưu trạng thái.
- Không để bot push branch/tag cũ trong lúc freeze.
- Sau khi mở lại, kiểm tra event payload và audit cho PR/branch mới.

## 12. Troubleshooting Git LFS sau migration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| File mở ra chỉ thấy `version https://git-lfs.github.com/spec/v1` | Working tree giữ pointer vì smudge/checkout chưa tải object | Cài Git LFS, kiểm tra network/auth, chạy `git lfs pull`. |
| `git push` báo LFS upload failed | Pre-push hook không chạy, quota/permission/network lỗi | `git lfs version`, `git lfs env`, kiểm tra quota và endpoint. |
| `git lfs ls-files` không thấy file cần chuyển | Pattern `.gitattributes` không khớp hoặc file chưa được migrate | `git check-attr`, kiểm tra case/path và migration include patterns. |
| File hiện tại là pointer nhưng Git history vẫn lớn | Chỉ track/renormalize snapshot, chưa rewrite lịch sử | Kiểm tra `git lfs migrate info --everything`; lên kế hoạch rewrite nếu mục tiêu yêu cầu. |
| Clone mới fail ở một branch cũ | LFS object chưa upload, quyền hoặc pointer sai | `git lfs fetch --all origin`, `git lfs fsck`, kiểm tra refs/object access. |
| CI fail nhưng local chạy được | Runner thiếu Git LFS, credentials hoặc network khác | Kiểm tra image, runner permissions và `git lfs pull` trong step. |
| LFS storage tăng ngoài dự kiến | Migrate quá rộng hoặc nhiều phiên bản lịch sử | Xem inventory/object usage; không xóa object khi chưa kiểm tra refs. |
| Repository size trên Bitbucket không giảm | Hidden refs cho PR history hoặc object service còn giữ | Đối chiếu local/remote, liên hệ Atlassian Support nếu cần và đánh giá PR history. |
| Fork không tải được file LFS | Fork chỉ có pointer, LFS object chưa copy | Chuyển LFS objects bằng workflow `git lfs fetch --all` từ nguồn và `git lfs push --all` vào fork. |
| PR diff/approval bị thay đổi sau migration | Commit SHA mới làm PR revision thay đổi | Cập nhật/recreate PR và review lại theo policy. |
| Một developer vô tình push clone cũ | Local refs/history cũ còn tồn tại | Dừng pushes, freeze lại, đánh giá refs và khôi phục từ baseline mới. |
| Tag đã ký không còn hợp lệ | Rewrite commit target làm chữ ký không còn khớp | Tạo/ký lại tag theo release policy, lưu mapping cũ/mới. |

### 12.1. Kiểm tra LFS endpoint và môi trường

Các lệnh hỗ trợ chẩn đoán:

```bash
git lfs version
git lfs env
git remote -v
git config --show-origin --get-regexp '^lfs\.'
git lfs logs last
```

`git lfs env` và logs có thể chứa thông tin về endpoint/path; trước khi chia sẻ, redact usernames, URLs nội bộ, headers và credential. Không bật debug toàn bộ nếu có nguy cơ ghi token.

### 12.2. Kiểm tra pointer và attributes

```bash
git check-attr -a -- assets/hero.psd
git lfs ls-files --all
git show HEAD:assets/hero.psd
git lfs fsck
```

Nếu pointer có đúng định dạng nhưng object không có ở remote, kiểm tra upload logs và refs; không sửa pointer thủ công bằng cách đoán OID. Git LFS object được định danh bằng SHA-256 của nội dung, nên bất kỳ thay đổi bytes nào cũng tạo OID khác.

### 12.3. Không che lỗi tải bằng skip-download-errors

Bitbucket Support mô tả tùy chọn `lfs.skipdownloaderrors` hoặc `GIT_LFS_SKIP_DOWNLOAD_ERRORS` để bỏ qua lỗi smudge và cho phép checkout tiếp tục với pointer. Điều này có thể hữu ích cho một workflow điều tra đặc biệt, nhưng có rủi ro:

- Git command có thể báo thành công dù file thật không được tải.
- Build/test có thể chạy với pointer text và tạo output sai.
- CI/deployment có thể phát hành artifact thiếu nội dung.

Không bật mặc định trong Pipelines/runner. Nếu cần dùng trong một lần điều tra, ghi rõ phạm vi, bảo đảm không phát hành kết quả và khôi phục cấu hình sau đó.

## 13. Runbook xử lý sự cố trong migration

### 13.1. Trước khi bắt đầu: Go/No-go

Chỉ bắt đầu rewrite remote khi **tất cả** điều kiện sau đã đạt:

- [ ] Repository/workspace/remote được xác nhận.
- [ ] Owner và migration operator đã được chỉ định.
- [ ] File patterns, branch/tag scope và công cụ được review.
- [ ] Contributors đã push hoặc backup mọi thay đổi cần giữ.
- [ ] Pushes/merges/bots đã freeze theo kế hoạch.
- [ ] Mirror clone và backup có thể đọc/khôi phục.
- [ ] LFS objects cũ đã được fetch nếu repo đã dùng LFS.
- [ ] LFS quota đủ cho mọi phiên bản trong history.
- [ ] Dry run sandbox đã đạt: pointer, object, checkout, build/test.
- [ ] Kế hoạch refs, PRs, tags, signatures, CI và downstream đã được phê duyệt.
- [ ] Có người quyết định dừng và phương án khôi phục.

Nếu thiếu một mục quan trọng, **NO-GO**. Đừng dùng force-push để khám phá remote có đúng refs hay không.

### 13.2. Bước 1 — Nếu migration lỗi trước khi push

Nếu BFG/native migrate fail trên clone local:

1. Giữ repository remote ở trạng thái freeze.
2. Lưu logs/exit code và phiên bản công cụ.
3. Không push clone đang lỗi.
4. Kiểm tra dung lượng đĩa, backup và trạng thái local refs.
5. Tạo bản làm việc mới từ backup hoặc mirror clone sạch.
6. Sửa pattern/tool version trong sandbox rồi thử lại.

Remote chưa bị thay đổi nếu chưa push; **không cần force-push để “undo” một migration chỉ xảy ra local**.

### 13.3. Bước 2 — Nếu push đã bắt đầu nhưng bị lỗi

Khi LFS upload hoặc Git ref push bị gián đoạn:

1. Duy trì freeze; không để contributor push.
2. Ghi refs nào đã được cập nhật, refs nào chưa và LFS objects nào đã upload.
3. Kiểm tra object availability trên remote bằng fresh clone/checkout có kiểm soát.
4. Nếu có thể hoàn tất migration, chỉ tiếp tục sau khi xác nhận đúng object, refs và quota.
5. Nếu phải rollback, dùng backup mirror và ref inventory để khôi phục **các refs cũ** theo kế hoạch có phê duyệt.
6. Xác minh lại clone mới và LFS/Git contents trước khi mở quyền.

LFS objects đã upload nhưng chưa được tham chiếu có thể làm tăng storage; không xóa thủ công khi chưa xác định các refs khác có dùng chúng không.

### 13.4. Bước 3 — Nếu file không tải được sau migration

Không mở lại merges khi file cần thiết không thể checkout:

- Xác định pointer OID và size.
- Kiểm tra object có được upload hay không.
- Kiểm tra LFS permissions, quota và endpoint.
- Kiểm tra branch/tag đang tham chiếu pointer.
- Nếu object có trong backup, dùng quy trình upload được phê duyệt.
- Chạy fresh clone, `git lfs pull`, `git lfs fsck` và kiểm tra checksum.

Không sửa thủ công OID trong pointer để trỏ sang một file khác. OID phải phản ánh đúng SHA-256 của nội dung file.

### 13.5. Bước 4 — Nếu developer push lịch sử cũ sau migration

1. Dừng thêm pushes vào repository.
2. Xác định contributor, clone và ref đã push.
3. So commit SHA/branch với baseline mới và backup.
4. Không force-push ngược lại ngay; đánh giá xem ref nào bị đưa lịch sử cũ trở lại.
5. Tạo clone sạch từ remote hiện tại sau khi chốt kế hoạch.
6. Reapply các thay đổi hợp lệ trên baseline mới bằng patch/cherry-pick.
7. Owner cập nhật lại refs và kiểm tra LFS objects.
8. Thông báo toàn nhóm và nhắc không dùng clone cũ.

### 13.6. Bước 5 — Tiêu chí kết thúc maintenance window

Chỉ mở lại pushes/merges khi:

- Branches/tags quan trọng có refs mới đúng.
- LFS objects cần thiết đã upload và tải được.
- Fresh clone hoạt động.
- Build/test với asset lớn đạt.
- PRs/reviewers/merge checks được xử lý.
- Team biết clone cũ phải bỏ khỏi workflow.
- CI/webhooks/downstream đã cập nhật SHA/ref.
- Owner xác nhận backup và mapping đã lưu.

Nếu còn thiếu, giữ trạng thái freeze hoặc mở lại có giới hạn theo quyết định của incident/migration owner.

## 14. Case study: đưa asset catalog 2,4 GB sang LFS

### 14.1. Bối cảnh giả định

Nhóm Product Design có repository:

```text
Workspace:        acme-lab
Repository:       asset-catalog
Git size local:   2.4 GB
Contributors:     8
Branches:         main, develop, release/2.x, 3 feature branches
Tags:             v2.0.0, v2.1.0, v2.2.0
Large files:      PSD, MP4, Blender assets
Bitbucket Cloud:  Git LFS not configured for historical blobs
```

Các file thiết kế lớn đã được commit nhiều lần. Nhóm muốn giảm Git history để clone nhanh hơn và quản lý binary assets theo LFS.

### 14.2. Kiểm kê

Sau khi chạy `git lfs migrate info --everything` trên working clone và review inventory, nhóm chọn:

| Pattern | Lý do | Quyết định |
| --- | --- | --- |
| `*.psd` | File thiết kế nguồn, cần version cùng project | LFS |
| `*.mp4` | Video preview, dùng trong demo | LFS |
| `*.blend` | Blender project files | LFS |
| `*.json` | Manifest/config text | Git thường |
| `build/*.zip` | Artifact có thể tạo lại | Chuyển sang artifact storage, không LFS |
| `.env` | Có thể chứa secret | Không commit; xử lý theo security policy |

Nhóm kiểm tra LFS quota cho tất cả các phiên bản lịch sử và xác nhận đủ storage. Họ cũng xác minh không có file cần giữ nằm ngoài các patterns được chọn.

### 14.3. Lập kế hoạch phối hợp

- Project lead thông báo freeze window.
- Tám contributors push branch và ghi lại commit chưa hoàn chỉnh.
- PR owners xử lý PR đang mở theo quyết định của team.
- CI owner tạm dừng scheduled pipelines và bot cập nhật refs.
- Repository admin tạm giới hạn push chỉ cho migration operator.
- Migration operator tạo mirror clone, fetch LFS objects nếu có và backup.
- BFG/native migration được thử trên sandbox trước.

### 14.4. Thực hiện và xác minh

Giả sử nhóm chọn BFG theo tài liệu Atlassian:

1. Clone mirror và backup.
2. Chạy BFG với patterns được duyệt.
3. Kiểm tra commit SHA, branches, tags và pointer.
4. Cài Git LFS hook trong mirror repository.
5. Force-push có kế hoạch trong freeze window.
6. Tạo fresh clone từ Bitbucket.
7. Chạy `git lfs pull`, `git lfs fsck`, mở file PSD/MP4/Blend và chạy build.
8. So checksum một số file với backup.
9. Cập nhật commit references cho CI/release.

### 14.5. Đưa nhóm trở lại làm việc

- Mỗi contributor giữ clone cũ ở chế độ chỉ đọc trong thời gian chuyển tiếp.
- Tạo clone mới, xác nhận Git LFS đã cài và file tải được.
- Chuyển local work chưa push sang branch mới.
- Recreate/update PR theo quy trình và review lại diff.
- CI owner xác minh build runner tải đủ LFS objects.
- Project lead mở lại pushes/merges sau khi owner xác nhận.

### 14.6. Kết quả và giới hạn

Giả sử Git history trong clone mới giảm đáng kể, nhưng Bitbucket Cloud vẫn báo repository size cao. Nhóm không kết luận migration thất bại ngay: Atlassian có thể giữ hidden refs cho merged PR diffs. Owner liên hệ Support để tìm hiểu, đồng thời cân nhắc ảnh hưởng tới PR history trước khi yêu cầu xóa refs.

**Bài học:** Migration thành công được đánh giá bằng pointer/object đúng, clone/build hoạt động, refs được cập nhật và nhóm đồng bộ; con số repository size là một chỉ số khác, có thể chịu ảnh hưởng của references nội bộ.

## 15. Bài thực hành: migration một repository sandbox

**Điều kiện lab:** Tạo một repository Bitbucket Cloud riêng, ví dụ `devops-lab/lfs-migration-practice`. Dùng file nhị phân giả do giảng viên cung cấp, không chứa dữ liệu khách hàng, tài sản có bản quyền chưa được phép hoặc secret. **Không thực hành rewrite history trên repository của dự án thật.**

### Phần A — Tạo lịch sử có file nhị phân

Giảng viên cung cấp một file mẫu `assets/sample-design.bin`. Học viên:

1. Tạo repository sandbox và clone.
2. Tạo branch `main`.
3. Add file binary, commit lần đầu.
4. Thay đổi file mẫu bằng phiên bản giả thứ hai, commit lần nữa.
5. Tạo branch feature và tag `v0.1.0`.
6. Push branches/tags lên Bitbucket.
7. Ghi lại Git size, branch list, tags và commit SHAs.

Mục tiêu là tạo một lịch sử có nhiều phiên bản của cùng một file để thấy khác biệt giữa tracking hiện tại và history migration.

### Phần B — Kiểm tra khi chỉ dùng tracking

1. Cài Git LFS.
2. Chạy `git lfs track "*.bin"`.
3. Commit `.gitattributes`.
4. Chạy `git add --renormalize .` và xem staged diff.
5. Commit snapshot hiện tại.
6. Chạy `git lfs ls-files` và xem pointer ở HEAD.
7. Chạy `git lfs migrate info --everything` để quan sát các blob lịch sử còn lại.

Học viên giải thích vì sao file hiện tại có thể là LFS pointer trong khi những commit cũ vẫn giữ blob.

### Phần C — Chuẩn bị migration

1. Đảm bảo tất cả lab users đã push thay đổi.
2. Freeze pushes và ghi lại refs/SHAs.
3. Clone mirror sandbox.
4. Sao lưu mirror folder.
5. Chạy `git lfs migrate info --everything` trên working clone.
6. Chọn đúng pattern `*.bin`.
7. Kiểm tra quota LFS và quyền truy cập.
8. Xác nhận giảng viên cho phép tiếp tục rewrite remote sandbox.

Nếu chưa có approval hoặc backup, dừng ở bước mô phỏng, không force-push.

### Phần D — Thực hiện native migration trên clone dùng riêng

Trong clone sandbox đã backup:

```bash
git lfs migrate import --everything --include="*.bin" \
  --object-map=../lfs-lab-commit-map.csv
```

Sau khi lệnh hoàn tất:

- Ghi lại commit map.
- Kiểm tra branches/tags local.
- Kiểm tra `.gitattributes` và pointer.
- Chạy `git lfs fsck` trên objects local.
- Không push nếu pattern sai hoặc refs không đầy đủ.

### Phần E — Push và fresh clone

Chỉ khi giảng viên xác nhận:

1. Push các refs sandbox đã rewrite theo refspec được duyệt.
2. Xác minh upload LFS objects hoàn tất.
3. Tạo fresh clone từ Bitbucket.
4. Chạy `git lfs pull`, `git lfs ls-files` và `git lfs fsck`.
5. Checkout tag/branch quan trọng.
6. Mở file binary và so checksum với fixture.
7. Ghi lại source SHA mới và refs.

Không dùng force-push lên bất kỳ repository nào ngoài sandbox được chỉ định.

### Phần F — Diễn tập phối hợp team

Giả sử có ba developer:

- Developer A có commit chưa push trên clone cũ.
- Developer B có PR đang mở.
- Developer C chỉ clone repository sau migration.

Học viên viết hướng dẫn cho từng người:

1. A cần backup code/binary chưa push và reapply lên branch mới; không push clone cũ.
2. B cần kiểm tra PR source SHA mới, tạo lại/cập nhật PR theo chính sách và chạy lại checks.
3. C cần cài Git LFS, fresh clone, fetch/pull và kiểm tra asset.
4. Migration owner cần lưu commit map, refs cũ/mới, thời điểm freeze và xác nhận mọi người đã đồng bộ.

### Phần G — So sánh giới hạn Bitbucket Cloud

Học viên trả lời:

- Fork repository có tự copy LFS objects không?
- Archive tải từ Bitbucket có chứa binary LFS không?
- Repo có LFS có thể transfer trực tiếp sang workspace khác không?
- Bitbucket Cloud có hỗ trợ Git LFS file locks không?
- Nếu repo size remote không giảm sau BFG, cần kiểm tra gì?

Trả lời bằng tài liệu Atlassian và giải thích tác động tới quy trình team.

### Phần H — Báo cáo lab

Mẫu báo cáo:

```text
LAB: Bitbucket Git LFS migration
WORKSPACE/REPO: <SANDBOX_REPO>
MIGRATION_TOOL: <BFG_OR_GIT_LFS_MIGRATE>
GIT_LFS_VERSION: <VERSION>
PATTERNS: <APPROVED_PATTERNS>
OLD_REFS: <INVENTORY_LINK>
NEW_REFS: <INVENTORY_LINK>
BACKUP: <LOCATION_AND_VERIFIED_STATUS>
LFS_OBJECTS: <COUNT_OR_OBSERVED_RESULT>
FRESH_CLONE: <PASS/FAIL>
CHECKSUMS: <PASS/FAIL/NOT_TESTED>
PR_AND_CI: <UPDATED_OR_NOT_APPLICABLE>
TEAM_SYNC: <CONFIRMED/PENDING>
LIMITATIONS: <KNOWN_ISSUES>
NO_PRODUCTION_REPO_USED: YES
```

Không tự điền PASS khi chưa quan sát. Nếu chỉ mô phỏng, ghi **SIMULATED**.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Hiểu LFS** | Giải thích pointer và remote LFS object storage. |
| **Chọn đúng cách** | Phân biệt track, renormalize và history rewrite. |
| **Inventory** | Có file patterns, refs, tags, PRs và quota. |
| **Backup** | Mirror clone và LFS objects có bản sao xác minh được. |
| **Migration** | Chạy đúng một công cụ trên sandbox, có commit map/ref list. |
| **Verification** | Fresh clone tải được LFS objects và checksum đạt. |
| **Coordination** | Có freeze, hướng dẫn clone mới và xử lý unpushed work. |
| **Bitbucket Cloud** | Nêu đúng giới hạn fork/archive/transfer/locking/hidden refs. |
| **An toàn** | Không rewrite production và không dùng dữ liệu nhạy cảm. |




## 16. Checklist migration và phối hợp sau rewrite

### 16.1. Trước migration

- [ ] Đã xác nhận Bitbucket Cloud repository/workspace/remote đúng?
- [ ] Có owner, migration operator, người phê duyệt và lịch freeze?
- [ ] Đã xác định file types/path cần LFS và loại bỏ file không nên version trong Git?
- [ ] Đã kiểm tra refs, branches, tags, PRs, forks và downstream clones?
- [ ] Đã tính dung lượng LFS cho **mọi phiên bản lịch sử**?
- [ ] Mọi contributor đã push hoặc backup work chưa push?
- [ ] CI, bots, scheduled jobs và webhook writers đã có kế hoạch dừng?
- [ ] Đã tạo mirror clone và backup độc lập?
- [ ] Nếu repo đã dùng LFS, đã fetch all LFS objects vào backup?
- [ ] Đã dry-run migration trên sandbox?
- [ ] Đã kiểm tra BFG/native tool version, patterns và tùy chọn rewrite?
- [ ] Đã có kế hoạch refspec/force-push và phục hồi?

### 16.2. Trong migration

- [ ] Freeze vẫn được giữ; không có pushes/merges ngoài kế hoạch?
- [ ] Chỉ migration operator có quyền ghi cần thiết?
- [ ] Công cụ đang chạy trên clone đã backup, không chạy nhầm working repo?
- [ ] Patterns đúng, không chuyển nhầm secrets/text/build artifacts?
- [ ] Có mapping SHA cũ/mới hoặc inventory refs tương ứng?
- [ ] `.gitattributes` có quy tắc đúng cho file mới?
- [ ] LFS objects được tạo và upload đầy đủ?
- [ ] Không có lỗi upload, quota, permission hoặc missing object?
- [ ] Chỉ push refs đã được review và phê duyệt?
- [ ] Không cố ghi đè hidden PR refs do Bitbucket quản lý?

### 16.3. Sau migration

- [ ] Fresh clone từ Bitbucket hoạt động?
- [ ] Git LFS client có trên máy developer và CI runner?
- [ ] File tải được qua LFS checkout/pull?
- [ ] LFS fsck và checksum kiểm tra đạt?
- [ ] Branches/tags và commit map đã được đối chiếu?
- [ ] PRs/reviews/merge checks đã được xử lý?
- [ ] Chữ ký commit/tag và release references đã được đánh giá?
- [ ] CI/webhooks/deployment integrations đã cập nhật SHA/ref?
- [ ] Mọi developer được hướng dẫn clone lại và không push clone cũ?
- [ ] Fork/archive/transfer/locking limitations đã được truyền đạt?
- [ ] Owner xác nhận backup, maintenance window và audit record?
- [ ] Quyền pushes/merges chỉ mở lại sau khi xác minh đủ điều kiện?

### 16.4. Quy tắc khi có lỗi

- [ ] Dừng pushes khi trạng thái remote chưa rõ.
- [ ] Không force-push lặp để thử.
- [ ] Không xóa backup/mapping/logs trước khi kết thúc hậu kiểm.
- [ ] Không xóa LFS objects để reclaim quota khi chưa xác định refs.
- [ ] Không yêu cầu Support xóa hidden refs mà chưa đánh giá PR history.
- [ ] Không để developer push clone cũ sau khi đã phát hành lịch sử mới.
- [ ] Ghi rõ nguyên nhân, refs bị ảnh hưởng, người quyết định và phương án tiếp theo.

## 17. Câu hỏi tự kiểm tra

**1. Git LFS lưu file thật ở đâu?**  
Trong LFS object storage; Git repository giữ pointer file tham chiếu tới nội dung thật bằng OID và kích thước.

**2. Pointer file có chứa toàn bộ binary không?**  
Không. Nó là file text nhỏ có version, OID SHA-256 và size.

**3. `git lfs track` có chuyển blob cũ trong lịch sử không?**  
Không. Nó cập nhật `.gitattributes` cho các file được add/commit sau.

**4. `git add --renormalize .` giải quyết điều gì?**  
Áp dụng lại attributes cho các file đã track trong index để snapshot mới lưu pointer phù hợp; các commit cũ vẫn chứa blobs.

**5. Khi nào phải rewrite history?**  
Khi mục tiêu là chuyển những blobs lớn đã tồn tại trong các commits trước sang LFS, không chỉ xử lý snapshot hiện tại.

**6. Vì sao commit SHA thay đổi sau migration?**  
Commit chứa tree/parent mới khi blob được thay bằng pointer; hash commit phụ thuộc nội dung và metadata nên các commits reachable có thể nhận SHA mới.

**7. Vì sao cần mirror clone?**  
Để sao lưu/có phạm vi refs rộng hơn một clone branch thông thường, bao gồm branches/tags mà tài khoản có quyền đọc.

**8. Mirror clone có tự tải tất cả LFS objects không?**  
Không nên giả định như vậy. Nếu repo đã có LFS, chạy `git lfs fetch --all origin` để lấy object data theo refs.

**9. Vì sao phải freeze pushes và merges?**  
Để không có commit mới hoặc ref thay đổi trong lúc rewrite, tránh mất thay đổi và tránh ghi đè trạng thái ngoài kế hoạch.

**10. Vì sao cần backup trước khi chạy BFG?**  
BFG rewrite history và có thể thay đổi nhiều refs; backup giúp khôi phục khi patterns hoặc migration sai.

**11. BFG có được Atlassian hỗ trợ không?**  
Không. Atlassian có hướng dẫn giáo dục nhưng nêu BFG là công cụ bên thứ ba, không được Atlassian support.

**12. `--no-blob-protection` có ý nghĩa gì trong ví dụ BFG?**  
Nó bỏ qua cơ chế bảo vệ blob mới nhất của BFG để có thể chuyển cả phiên bản mới nhất; cần review kỹ vì tùy chọn giảm một lớp bảo vệ.

**13. Vì sao không force-push ngay sau khi BFG kết thúc?**  
Vì cần kiểm tra refs, pointer, LFS objects, backup, quota và kết quả sandbox trước khi cập nhật remote.

**14. `git lfs migrate import --everything` có tự cập nhật remote refs không?**  
Không. Nó rewrite các refs local được nhận diện; người vận hành phải push các refs đã được duyệt.

**15. Vì sao cần commit map SHA cũ/mới?**  
Để cập nhật PR, tags, release records, CI, webhooks và downstream systems vẫn tham chiếu SHA cũ.

**16. Sau rewrite, developer có thể chỉ `git pull` clone cũ không?**  
Không nên. Clone cũ vẫn có local branches/tags/refs cũ; fresh clone giúp bắt đầu từ baseline mới và tránh push lại lịch sử cũ.

**17. Làm sao chuyển code chưa push của developer?**  
Backup patch/bundle hoặc commit, rồi cherry-pick/reapply trên branch mới sau khi kiểm tra; với binary lớn cần copy file thật và add qua LFS.

**18. Vì sao cần fetch LFS objects trước backup nếu repo đã dùng LFS?**  
Git mirror chỉ bảo vệ Git refs/objects; LFS content là kho riêng và cần được tải/backup riêng.

**19. Làm sao kiểm tra file đã được track bằng LFS?**  
Dùng `git check-attr`, `git lfs ls-files`, `git lfs status` và xem pointer ở commit.

**20. Làm sao xác minh LFS object không bị thiếu?**  
Fresh clone, `git lfs pull`, `git lfs fsck`, mở file và so checksum với bản sao chuẩn.

**21. Vì sao repository size Bitbucket có thể không giảm sau BFG?**  
Bitbucket Cloud có thể giữ hidden refs cho merged PR diffs; xử lý cần Atlassian Support và có thể ảnh hưởng PR history.

**22. Fork repository có tự sao chép LFS objects không?**  
Theo giới hạn Bitbucket Cloud hiện tại, fork có thể copy pointer nhưng không copy LFS objects sang remote store của fork.

**23. Archive tải từ Bitbucket có đủ LFS binary không?**  
Không. Archive có thể chỉ chứa pointer references; backup đầy đủ cần clone và fetch LFS objects.

**24. Repository đã có LFS có thể transfer owner/workspace trực tiếp không?**  
Bitbucket Cloud hiện hạn chế transfer repository có LFS; cần workflow tạo repo mới, chuyển Git refs và LFS objects, rồi thiết lập lại metadata/quyền.

**25. Bitbucket Cloud có hỗ trợ Git LFS file locking không?**  
Theo tài liệu hiện tại, không. Team cần workflow ownership/branch hoặc công cụ locking bên ngoài.

**26. Vì sao không dùng LFS cho mọi file?**  
Vì LFS có quota, cần tải object, binary diff khó review và artifact/data lớn có thể phù hợp với package/object storage hơn.

**27. `git lfs fsck` kiểm tra điều gì?**  
Kiểm tra consistency/integrity của LFS objects có trong clone; cần kết hợp fetch/fresh clone để xác minh remote có đủ object.

**28. Vì sao không bật skip-download-errors cho CI?**  
Git checkout có thể báo thành công dù file thật không tải được, khiến build chạy với pointer text hoặc phát hành thiếu asset.

**29. Nếu một developer push clone cũ sau migration thì làm gì?**  
Dừng pushes, freeze lại, xác định refs đã bị ảnh hưởng, so với baseline/backup và reapply thay đổi hợp lệ trên lịch sử mới.

**30. Khi nào được mở lại repository sau migration?**  
Khi refs, LFS objects, fresh clone, build/test, PRs, CI, tags, downstream references và hướng dẫn team đã được xác minh bởi owner.

## Tài liệu tham khảo

1. [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — Cài Git LFS, `git lfs install`, tracking patterns và push file LFS mới.
2. [Use Git LFS with existing Bitbucket repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — Vì sao chỉ tracking không chuyển lịch sử cũ và cách bắt đầu migration repository đã có.
3. [Use BFG to migrate a repo to Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/) — Mirror clone, backup, BFG convert, force-push, freeze team và giới hạn hidden PR refs; tài liệu cũng nêu BFG là công cụ bên thứ ba không được Atlassian hỗ trợ.
4. [Current limitations for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — Fork không copy LFS objects, archive chỉ chứa pointers, repo transfer và file locking limitations.
5. [Storage policy for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — Quota Git LFS theo plan, cách xem storage và chính sách mua thêm.
6. [Manage large files with Git Large File Storage (LFS) — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/) — Tổng quan sử dụng Git LFS trên Bitbucket Cloud.
7. [git-lfs-migrate — Git LFS documentation](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-migrate.adoc) — Các chế độ import/export, include/exclude, `--everything`, object map và phạm vi refs.
8. [Git LFS FAQ — Git LFS documentation](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-faq.adoc) — Track file hiện có, `git add --renormalize`, pointer và lịch sử cũ.
9. [Git attributes — Git documentation](https://git-scm.com/docs/gitattributes) — Cách `.gitattributes` áp dụng filters và patterns.
10. [Git push — Git documentation](https://git-scm.com/docs/git-push) — Refspec, force push và `--force-with-lease`.
11. [BFG Repo-Cleaner](https://rtyley.github.io/bfg-repo-cleaner/) — Tài liệu công cụ bên thứ ba dùng để rewrite Git history.

## Tóm tắt

**Git LFS** lưu nội dung binary trong LFS object storage và giữ pointer trong Git repository. `git lfs track` chỉ thiết lập quy tắc cho các commit tương lai; `git add --renormalize` có thể chuyển snapshot hiện tại nhưng **không loại blobs khỏi các commit cũ**. Muốn đưa file đã tồn tại trong history sang LFS, cần **rewrite lịch sử** bằng một công cụ đã được kiểm chứng như BFG hoặc `git lfs migrate import --everything`. Việc này làm thay đổi commit SHA và yêu cầu **freeze pushes/merges, kiểm kê refs/PRs/tags, mirror backup gồm cả LFS objects, dry-run, force-push có kiểm soát và fresh clone cho mọi thành viên**. Sau migration phải kiểm tra pointer, LFS objects, checksum, build/test, CI và các hệ thống phụ thuộc SHA. Bitbucket Cloud có những giới hạn quan trọng: fork không tự copy LFS objects, archive không chứa binary LFS, repository transfer bị hạn chế và Git LFS locking chưa được hỗ trợ. **Không coi migration hoàn tất chỉ vì lệnh BFG hoặc migrate chạy xong**; chỉ mở lại workflow khi remote refs, LFS objects và toàn nhóm đã được xác minh trên lịch sử mới.
