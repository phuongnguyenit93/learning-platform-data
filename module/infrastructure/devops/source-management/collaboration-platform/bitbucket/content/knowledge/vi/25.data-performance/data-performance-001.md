# Chọn Git LFS cho tệp lớn và cấu hình quy tắc theo dõi

Trong một repository Bitbucket, Git phù hợp để lưu **mã nguồn và tệp văn bản** vì có thể nén, so sánh và hợp nhất các thay đổi. Nhưng Git thường không xử lý hiệu quả nhiều phiên bản **tệp nhị phân lớn**: chỉ một ảnh thiết kế, tệp âm thanh, gói dữ liệu thử nghiệm hoặc video được sửa nhiều lần cũng có thể làm Git history tăng đáng kể. Người mới thường giải quyết bằng cách đẩy mọi thứ lên Git hoặc xóa file ở commit hiện tại rồi tin rằng repository đã nhẹ; cả hai có thể không giải quyết được vấn đề lưu trữ lâu dài.

**Git Large File Storage (Git LFS)** đưa **nội dung tệp lớn** ra khỏi Git object store và lưu nó trên **LFS storage server**; Git history chỉ ghi một **pointer text nhỏ** tham chiếu tới nội dung đó bằng SHA-256 và kích thước. Với Bitbucket Cloud, LFS tích hợp với quyền truy cập repository và có **quota lưu trữ riêng theo gói**. Nhờ vậy mã nguồn, branch và pull request (PR) vẫn được quản lý bằng Git, nhưng việc tải những bytes lớn có thể được kiểm soát riêng.

Bài học thuộc chương **Dữ liệu và hiệu năng** của mô-đun **COLLABORATION_BITBUCKET**: người học quản lý cộng tác Bitbucket qua workspace, Git repository, quyền, branch, PR/code review và áp dụng merge checks, Bitbucket Pipelines, webhook, runner, bảo mật khi xử lý các tài nguyên lớn phục vụ kiểm thử và phát hành.

> **Nguyên tắc:** Chỉ chọn Git LFS khi **tệp thực sự cần được version cùng mã nguồn** và nhu cầu truy xuất phiên bản cũ quan trọng. Bắt đầu bằng **`git lfs track` và commit `.gitattributes`**; kiểm tra tệp đã được lưu dưới dạng LFS pointer thay vì Git blob. Những file đã có trong lịch sử Git **không tự biến mất** khi chỉ thêm tracking pattern. Nếu muốn giảm Git history cũ, cần **dự án migration riêng**, có sao lưu, đóng băng push, đánh giá PR/forks và phê duyệt viết lại lịch sử.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác biệt giữa **Git blob**, **LFS pointer**, **LFS object** và working-tree file thực.
2. Phân loại file nên đưa vào Git bình thường, Git LFS, `.gitignore` hoặc kho artifact/object storage riêng.
3. Nhận diện các yếu tố quyết định: **kích thước, tần suất thay đổi, khả năng diff/merge, nhu cầu version và giới hạn lưu trữ**.
4. Cài/kiểm tra Git LFS client và thiết lập `git lfs install`.
5. Cấu hình `git lfs track` bằng pattern đúng, hiểu và commit `.gitattributes`.
6. Xác minh bằng `git check-attr`, `git lfs ls-files` và nội dung pointer trong Git history.
7. Chọn cách chuyển file đang được Git quản lý bằng `git add --renormalize` mà **không viết lại lịch sử cũ**.
8. Biết khi nào cần `git lfs migrate import`/BFG, và vì sao **history rewrite + force push** đòi hỏi kế hoạch thay đổi cấp nhóm.
9. Cấu hình **Bitbucket Pipelines `clone: lfs: true`** khi CI thực sự cần bytes LFS, và tải có chọn lọc khi muốn giảm thời gian/mạng.
10. Dự báo **quota Git LFS**; hiểu các giới hạn **fork, transfer, archives và LFS file locking** hiện hành của Bitbucket Cloud.
11. Gỡ lỗi LFS object missing/404, lỗi credentials, quota, missing client, pointer-only checkout và CI không tải asset.
12. Xây dựng policy vận hành và bài thực hành an toàn trong repository sandbox.

## 2. Git lưu tệp như thế nào và vì sao file nhị phân gây khó?

Git lưu snapshot các file qua những **Git objects** và sử dụng history để mô tả các thay đổi. Với source code, các lần thay đổi text thường được Git đóng gói/nén hiệu quả; việc diff và merge cũng dễ quan sát.

Với file nhị phân:

- Một video `demo.mp4` 150 MB sửa 10 lần có thể tạo nhiều phiên bản dữ liệu lớn trong lịch sử.
- Một file Photoshop `design.psd` thường khó merge từng dòng như code.
- Xóa `design.psd` ở commit mới **không xóa** bản cũ khỏi những commits đã tồn tại.
- Mỗi clone/fetch Git thông thường phải xử lý lượng object history phù hợp, kể cả những bytes mà developer không cần ở phiên bản làm việc.
- Browser diff của PR không thể cung cấp code review có ý nghĩa cho mọi định dạng binary.

**Đừng áp một con số cố định như “mọi file trên 5 MB phải vào LFS” cho mọi dự án.** Kích thước là một biến; mức độ thay đổi, người tiêu thụ và chi phí lưu trữ cũng quan trọng. Một CSV 4 MB có thể cần diff/merge thông thường; một mô hình nhị phân 3 MB thay đổi 100 lần có thể đáng dùng LFS.

### Ví dụ tăng trưởng history

Giả sử một video training được sửa tám lần, mỗi bản khoảng 125 MB và Git không nén trùng hiệu quả:

~~~text
Version 1 : 125 MB
Version 2 : 125 MB
...
Version 8 : 125 MB
Tổng dữ liệu thô của 8 versions ≈ 1.000 MB
~~~

Đây là ví dụ xấp xỉ, **không phải công thức chính xác tính Git repository size hay LFS bill**: hệ thống có thể nén/deduplicate, giữ các refs khác nhau và tính quota theo cách riêng. Nhưng nó cho thấy vấn đề cốt lõi: **history vẫn phải bảo tồn phiên bản**, không chỉ file của HEAD.

## 3. Git LFS hoạt động như thế nào?

### 3.1. Hai nơi lưu, hai đối tượng

~~~mermaid
flowchart LR
    W["Working tree: assets/hero.psd (file thật 80 MB)"] --> ADD["git add qua LFS clean filter"]
    ADD --> P["Git repository: pointer text rất nhỏ"]
    ADD --> O["LFS storage: bytes file 80 MB, object SHA-256"]
    P --> BB["Bitbucket Cloud Git repository/commits"]
    O --> L["Bitbucket Cloud Git LFS store"]
    BB --> CL["git clone / git checkout"]
    L --> SM["Git LFS smudge / pull: tải file thật"]
    CL --> SM
    SM --> LOCAL["Working tree checkout: assets/hero.psd (80 MB)"]
~~~

Khi thêm file khớp một LFS tracking pattern:

1. **`git add`** đưa nội dung file qua **LFS clean filter**.
2. Git index/commit nhận một **pointer** có SHA-256 (`oid`) và `size`.
3. Git LFS giữ/lưu nội dung thực thành một đối tượng có thể upload lên remote LFS storage.
4. Khi `git push`, Git và LFS upload các phần dữ liệu tương ứng qua cơ chế/hook của Git LFS.
5. Khi `clone/checkout/pull` trên máy có Git LFS client và quyền, LFS có thể **smudge/download** nội dung thật về working tree.

### 3.2. Ví dụ cấu trúc pointer

~~~text
version https://git-lfs.github.com/spec/v1
oid sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
size 83886080
~~~

Pointer mẫu trên đại diện cho một tệp **80 MiB** và dùng SHA-256 giả. Trong repository thật, `oid sha256` có **64 ký tự hex được tính từ đúng file bytes**. Git LFS không lưu nguyên file 80 MiB làm blob Git mới cho commit đó; Git chỉ chứa mấy dòng text.

**Phải phân biệt:**

| Nơi quan sát | Nội dung khi LFS hoạt động đúng |
| --- | --- |
| File đang mở trong working tree | Bytes thật của file nhị phân |
| `git show HEAD:assets/hero.psd` | Pointer text, không phải PSD thật |
| Bitbucket Git commit | Pointer của revision |
| Git LFS remote object store | File thật theo OID/digest |
| CI không tải LFS | Có thể chỉ thấy pointer, build/test sẽ sai hoặc thất bại |

Pointer **không phải dữ liệu được mã hóa**. Nó tiết lộ rằng có đối tượng LFS, hash và size; ai có quyền đọc Git và LFS theo cấu hình thực tế có thể truy xuất bytes.

### 3.3. Git LFS không phải gì?

- **Không phải một Git branch** hay một Git submodule.
- **Không phải `.gitignore`**: file vẫn được version, chỉ đổi nơi lưu bytes.
- **Không phải compression tool** bảo đảm giảm dung lượng của từng file: dữ liệu binary vẫn tồn tại trong LFS.
- **Không phải backup độc lập**: mất object LFS thì pointer cũ có thể trở nên vô dụng.
- **Không phải secret vault hoặc mã hóa end-to-end**; repository access và xử lý secret vẫn cần chính sách riêng.
- **Không phải artifact repository** thích hợp cho mọi bản build, image, npm/NuGet/PyPI package.
- **Không phải hệ thống lock nhị phân trên Bitbucket Cloud**: tài liệu Atlassian nêu **LFS file locking hiện chưa được hỗ trợ**.

## 4. Quyết định nên dùng Git thường, Git LFS, Ignore hay registry

| Loại dữ liệu | Cách lưu thường phù hợp | Lý do |
| --- | --- | --- |
| `src/index.ts`, `pom.xml`, `Dockerfile`, YAML | **Git bình thường** | Nhỏ, diff/merge tốt |
| `README.md`, tài liệu text/Markdown | **Git bình thường** | Review thay đổi theo dòng |
| Bản vẽ PSD/AI/CAD binary cần đi cùng release | **Git LFS** | Cần version theo commit, binary lớn |
| Video/audio/media gốc được cập nhật theo dự án | **Git LFS** nếu phù hợp quota | Binary và cần lịch sử |
| Dataset thử nghiệm cố định 30 MB dùng CI | **Cân nhắc LFS** | Cần commit-specific fixture |
| Dataset nhiều TB, ML training datasets thay đổi thường xuyên | **Object storage/data versioning** | LFS quota/mạng/clone không tối ưu |
| `dist/`, `node_modules/`, `target/`, `bin/`, cache | **`.gitignore`** | Generated outputs, build lại được |
| `app.jar` tạo từ CI để deploy | **Artifact/Packages registry** | Cần build provenance, retention và version độc lập |
| OCI/Docker image | **Container registry** | Tải/publish image theo digest |
| Database dump production | **Kho backup được bảo vệ** | Chứa dữ liệu nhạy cảm, retention/DR riêng |
| `.env`, API token, private key | **Secret manager** | Không commit vào Git/LFS |
| File lớn chỉ dùng để gửi khách một lần | **Object storage hoặc file sharing được duyệt** | Không cần Git history |

### 4.1. Ma trận quyết định nhanh

~~~mermaid
flowchart TD
    A["Có file lớn cần quản lý?"] --> B{"Là secret, PII hoặc DB dump?"}
    B -->|"Có"| SEC["Kho bảo mật/backup, KHÔNG Git/LFS"]
    B -->|"Không"| C{"Generated output có thể build lại?"}
    C -->|"Có"| I["Ignore + artifact/Packages registry khi cần"]
    C -->|"Không"| D{"Cần version bám chặt Git commit?"}
    D -->|"Không"| O["Object storage/data/artifact registry"]
    D -->|"Có"| E{"Text và diff/merge tốt?"}
    E -->|"Có"| G["Git bình thường"]
    E -->|"Không, binary hoặc rất lớn"| L["Đánh giá Git LFS quota, fork, CI, backup"]
~~~

### 4.2. Tự đặt ngưỡng theo dự án

Ví dụ một chính sách **nội bộ**, không phải hạn mức Atlassian:

~~~text
Text file:
  Cho phép Git thường nếu review/diff phù hợp.
Binary file < 10 MB:
  Có thể dùng Git thường tùy tần suất sửa.
Binary file 10–100 MB:
  Review Git LFS nếu cần version theo commit.
Binary file > 100 MB:
  Yêu cầu owner quyết định LFS hay object store.
Generated artifact:
  Không commit dù lớn hay nhỏ.
Secret/production data:
  Cấm Git và LFS.
~~~

Những mốc `10 MB`, `100 MB` chỉ là **ngưỡng đánh giá minh họa**. Với nhóm có nhiều nhân sự dùng mobile network hoặc fork ngoài workspace, ngưỡng có thể nhỏ hơn; với dataset được quản lý riêng, thậm chí file 2 MB cũng nên ở data registry theo yêu cầu tuân thủ.

## 5. Điều kiện tiên quyết trước khi cấu hình

### 5.1. Quyền và kho mã

1. Có một **Bitbucket Cloud repository** đã được tạo.
2. Người học có **Read/Write** theo bài thực hành trên repository sandbox.
3. Có máy local đã cài **Git** và **Git LFS client**.
4. Có quyền clone/push theo SSH hoặc HTTPS/API token hiện hành, không dùng mật khẩu SAML web làm Git CLI password.
5. Git LFS storage quota của workspace còn đủ hoặc đã có phương án mua/di chuyển dữ liệu.
6. Có `.gitignore` hợp lý và không chứa secret trong tài nguyên chuẩn bị upload.
7. Đối với repository nhóm, thay đổi `.gitattributes` được review qua PR.

**Một developer có quyền Write không có nghĩa được force-push hoặc sửa protected `main`**. Luồng thử nghiệm nên thực hiện trên feature branch rồi tạo PR.

### 5.2. Kiểm phiên bản Git, Git LFS

~~~bash
git --version
git lfs version
git status --short --branch
git remote -v
~~~

Nếu `git lfs version` trả “git: 'lfs' is not a git command”, máy chưa cài Git LFS hoặc PATH sai. Tải Git LFS từ nguồn chính thức/hệ quản lý gói tin cậy:

- **Windows:** Git for Windows thường có tích hợp hoặc cài Git LFS riêng qua installer phù hợp.
- **macOS:** package manager được tổ chức phê duyệt, ví dụ `brew install git-lfs` khi Homebrew có sẵn.
- **Linux:** package manager theo distro, ví dụ `apt install git-lfs` trong môi trường Ubuntu/Debian với quyền admin thích hợp.

Sau khi cài:

~~~bash
git lfs install
git lfs version
~~~

`git lfs install` cấu hình filters/hook cho user Git của máy. Nếu không muốn thay cấu hình user toàn cục, trong repository riêng có thể dùng:

~~~bash
git lfs install --local
~~~

**Đừng chạy cả hai chỉ để làm cho “chắc”.** Chọn scope cài đặt theo quản trị máy và nhu cầu của team. Với CI container hoặc runner khác, **cần cài Git LFS riêng trong môi trường đó** khi script phải gọi client.

### 5.3. Kiểm tra repository root

~~~bash
git rev-parse --show-toplevel
git status --short
git branch --show-current
~~~

Thực hiện `git lfs track` tại **root repository** là cách dễ quản lý một `.gitattributes` thống nhất. Nếu repository đã có `.gitattributes` với rules khác (line endings, linguist, export-ignore, merge driver...), **review rồi thêm rule** chứ không xóa nội dung cũ.

## 6. Cấu hình `git lfs track` cho các định dạng cụ thể

### 6.1. Cú pháp cơ bản

~~~bash
# Trong root của repository sandbox.
git lfs track "*.psd"
git lfs track "*.mp4"
git lfs track "*.wav"

# Kiểm các patterns đang theo dõi.
git lfs track
~~~

**Dấu nháy quanh wildcard rất quan trọng.** Nếu viết `git lfs track *.psd`, shell có thể mở rộng `*.psd` thành những file có sẵn ở thư mục hiện tại, làm quy tắc theo dõi khác ý định hoặc không theo dõi các file tương lai.

### 6.2. File `.gitattributes` được tạo/sửa

~~~gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
*.wav filter=lfs diff=lfs merge=lfs -text
~~~

Ý nghĩa:

- `*.psd`: pattern file cần quản lý bằng LFS.
- `filter=lfs`: clean/smudge filter chuyển đổi giữa file thật và pointer.
- `diff=lfs`: diff driver cho LFS.
- `merge=lfs`: merge driver cho LFS.
- `-text`: không thực hiện text normalization với binary như thể nội dung là source code.

Không tự chỉnh sửa chuỗi attributes khi chưa hiểu; `git lfs track` giúp tạo cú pháp thống nhất. Một số Git attributes khác có thể ghi đè theo vị trí/quy tắc; kiểm **từng file thực tế** sau khi thêm.

### 6.3. Theo dõi một tên file hoặc thư mục

~~~bash
# Tên cụ thể, không theo toàn bộ *.bin.
git lfs track "assets/brand/logo-original.psd"

# Các file wav trực tiếp trong thư mục recordings.
git lfs track "assets/recordings/*.wav"

# Nếu tên file chứa ký tự glob như [ hoặc ], dùng:
git lfs track --filename "assets/design/project [final].psd"
~~~

Đối với thư mục có nhiều cấp con, **đừng mặc định wildcard `*` khớp mọi mức**. Tài liệu Git attributes/Git LFS có các quy tắc pattern riêng; sau khi cấu hình, luôn dùng `git check-attr` với các đường dẫn **thực ở mỗi cấp** để xác nhận.

**Tránh `git lfs track "*.*"` hoặc theo dõi cả repository không chọn lọc.** Điều đó có thể đẩy `.js`, `.md`, `.yml` vào LFS, làm mất khả năng diff/review và tăng lưu trữ không cần thiết.

### 6.4. Commit `.gitattributes`

~~~bash
git status --short
git diff -- .gitattributes
git add .gitattributes
git diff --cached -- .gitattributes
git commit -m "Configure Git LFS for versioned design and media files"
~~~

Với codebase cộng tác, push lên **feature branch**, tạo PR và review trước khi merge. Nếu file asset được thêm trong cùng branch, có thể commit `.gitattributes` và file mới trong cùng PR, nhưng quy tắc phải có hiệu lực trước khi `git add` file lớn.

**Một `.gitattributes` chỉ nằm trên máy người A mà chưa commit/push sẽ không tự tới máy người B**, dễ khiến người B commit binary dưới dạng Git blob thường.

## 7. Thêm một tệp mới có quy tắc LFS

Giả sử repo có file được cấp phép sử dụng `assets/design/hero.psd`. Sau khi `.gitattributes` đã có `*.psd filter=lfs ...`:

~~~bash
git check-attr filter diff merge -- assets/design/hero.psd
git add assets/design/hero.psd
git status --short
git lfs status
git commit -m "Add versioned hero design asset via Git LFS"
git lfs ls-files
~~~

Output dự kiến của `git check-attr`:

~~~text
assets/design/hero.psd: filter: lfs
assets/design/hero.psd: diff: lfs
assets/design/hero.psd: merge: lfs
~~~

Lệnh `git lfs ls-files` liệt kê các file đang được index/history quản lý qua LFS; nó **không cần tải lại toàn bộ object** để chỉ xem danh sách.

Đẩy branch:

~~~bash
git push -u origin feature/lfs-design
~~~

Chỉ chạy khi branch thực sự tồn tại và user có quyền push. Trong luồng thực tế, xem LFS upload status trong output rồi mở PR; đừng push file binary trực tiếp vào protected branch chỉ để kiểm tra Git LFS.

### 7.1. Kiểm chứng bytes và pointer

~~~bash
# Xem file trong working tree, không in binary ra terminal.
ls -lh assets/design/hero.psd

# Xem pointer Git đang lưu (lệnh này KHÔNG in toàn bộ file PSD).
git show HEAD:assets/design/hero.psd

# Xem thông tin các file LFS của commit.
git lfs ls-files
~~~

Với đúng file LFS, `git show HEAD:...` in ra **ba dòng pointer**. Trong working tree, `ls -lh` sẽ báo kích thước file thực nếu LFS đã download/checkout thành công. **Không dùng `cat assets/design/hero.psd` để thử**, bởi file có thể là binary lớn.

### 7.2. Không phải mọi file có extension là LFS

`git check-attr filter -- assets/design/hero.psd` trả `lfs` nghĩa là **rule áp trên đường dẫn đó**, nhưng **chưa tự chứng minh revision đã commit là LFS pointer**. Muốn kết luận, kết hợp:

1. `git check-attr` đúng.
2. `git lfs ls-files` có đường dẫn sau khi index/commit.
3. `git show HEAD:<path>` hiển thị pointer khi commit đã tồn tại.
4. Clone/checkout test lấy được bytes thật.

Đặc biệt khi thay rule trên repository cũ, điều (1) đúng nhưng (2)/(3) chưa đúng là một lỗi cấu hình thường gặp.

## 8. `.gitattributes`, `.gitignore` và `.lfsconfig`: phân biệt

| File | Điều khiển | Có commit? | Bí mật được lưu? |
| --- | --- | --- | --- |
| `.gitattributes` | Git filters, diff/merge/text attributes, LFS patterns | **Có** để team cùng dùng | Không |
| `.gitignore` | File chưa track nào bị Git bỏ qua khi thêm | **Có** | Không |
| `.lfsconfig` | LFS endpoint/config có thể version theo repo khi cần | **Chỉ khi có lý do rõ và review** | **Không được chứa credential** |
| `.git/config` | Cấu hình local repository/remote | Thông thường **không** | Tránh nhúng token |
| Git credential manager/SSH agent | Credentials truy cập remote | Không | Lưu theo chính sách bảo mật |

### 8.1. Hai quy tắc có thể cùng tồn tại

~~~gitignore
# Generated outputs không đưa vào Git hay LFS.
dist/
build/
node_modules/
.env
*.log
~~~

~~~gitattributes
# Versioned binary assets đưa vào Git LFS.
*.psd filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
~~~

Nếu `build/render.mp4` bị ignore, nó **không nên được commit**, mặc dù extension `*.mp4` được theo dõi bởi LFS. `.gitignore` ngăn file chưa được track tham gia index; `.gitattributes` quyết định **cách lưu file khi nó đã được add**.

### 8.2. File đã theo dõi không tự bị ignore

Nếu `build/app.zip` đã nằm trong Git history, thêm `build/` vào `.gitignore` **không tự xóa file khỏi Git**. Muốn ngừng theo dõi file generated cần thay đổi index/commit có chủ đích; muốn xóa bản cũ khỏi history là một bài toán **history rewrite khác** với chỉ thêm ignore.

## 9. Chuyển tệp đã có ở HEAD sang LFS mà không đổi lịch sử cũ

### 9.1. Vấn đề thường gặp

Repository đang chứa file `assets/archive/scene.psd` 120 MB đã commit theo Git thường. Nhóm thêm:

~~~bash
git lfs track "*.psd"
git add .gitattributes
git commit -m "Add LFS rule for PSD"
~~~

**Điều này không tự chuyển Git blob 120 MB cũ thành pointer**. File hiện hữu có thể vẫn ở Git storage; Git LFS/Git attributes trên working tree còn có thể báo modified không mong đợi.

### 9.2. Chuyển nội dung ở commit mới bằng renormalize

Git LFS FAQ hướng dẫn, trên Git hỗ trợ `--renormalize`:

~~~bash
# Phải ở working tree sạch và đã có LFS client.
git status --short
git lfs track "*.psd"
git add .gitattributes

# Chỉ với đường dẫn dự kiến, tránh stage mọi file khác.
git add --renormalize assets/archive/scene.psd
git diff --cached --stat
git diff --cached -- .gitattributes
git status --short

# Sau khi đã review những file được stage:
git commit -m "Convert current design asset to Git LFS"
git lfs ls-files
git show HEAD:assets/archive/scene.psd
~~~

**Đây là thao tác có thay đổi commit mới**, không phải chỉ đọc. Chỉ làm trong branch sandbox/feature được phê duyệt; kiểm những files staged trước `git commit`. Nếu có nhiều extensions, một phương án được tài liệu nêu là `git add --renormalize .` nhưng nó có thể stage nhiều file hơn dự kiến do line endings/other attributes; hãy review toàn bộ diff.

### 9.3. Nó giải quyết được gì và chưa giải quyết gì?

| Kết quả | Có? |
| --- | --- |
| Revision mới của `scene.psd` là pointer LFS | **Có**, nếu attributes/filter chạy đúng |
| Những commit sau dùng LFS khi chỉnh file này | **Có**, theo rule hiện hành |
| SHA của mọi commit cũ được giữ nguyên | **Có**, không rewrite history |
| Git blob 120 MB trong commit cũ bị xóa | **Không** |
| Git repository history lập tức giảm hàng GB | **Không thể kỳ vọng** |
| Cần force push vào main | **Không**, nếu chỉ tạo commit mới/PR |

Đây là lựa chọn an toàn nếu mục tiêu **chặn tăng trưởng mới** mà không chấp nhận rủi ro thay đổi hash lịch sử. Nếu repository đã gần vượt giới hạn Git storage và phải **loại binary blobs khỏi toàn bộ history**, cần phần migration ở mục 10–11.

## 10. Migration history sang LFS: phân biệt với thêm tracking

### 10.1. Khi nào xem xét?

- Repository có **nhiều phiên bản binary lớn** đã commit trước khi có Git LFS.
- Bitbucket Git repo tăng quá nhanh, clone/fetch chậm; cần giảm Git objects cũ.
- Gói Git repo đã gần giới hạn mặc định trên Cloud, không chỉ LFS quota.
- Tổ chức muốn có chính sách mới và chấp nhận **lập lại toàn bộ lịch sử refs**.

**Không rewrite Git history production nếu chỉ cần đưa một asset mới vào LFS.** Cách ở mục 6–7 đã đủ.

### 10.2. Hai công cụ và tác động

| Cách làm | Thay đổi gì? | Ảnh hưởng |
| --- | --- | --- |
| `git add --renormalize` trong commit mới | Chỉ chuyển snapshot hiện tại sang LFS | Giữ commit SHA cũ; Git blobs cũ vẫn còn |
| `git lfs migrate import --everything` | Convert các blobs khớp pattern trong reachable history | **Viết lại Git commit SHAs**, cần coordinated push |
| **BFG Repo-Cleaner** | Di chuyển/làm sạch history theo chức năng | Rewrite Git history; phải kiểm BFG version/rules |
| Xóa file khỏi HEAD | Tạo commit xóa file hiện hành | **Không xóa** Git blob cũ |
| Xóa LFS object từ giao diện Bitbucket | Loại bytes trên LFS remote | Có thể **phá checkout các commit cũ** |

### 10.3. Tại sao rewrite lịch sử nguy hiểm?

Ví dụ:

~~~text
TRƯỚC:
  A -- B -- C -- D (main)
         \
          E -- F  (feature)

SAU migrate:
  A'-- B'-- C'-- D' (main)
         \
          E'-- F' (feature)
~~~

Sau migrate:

- SHA của commits có thể đổi, thậm chí nhiều commits không trực tiếp chứa binary.
- Các PR đang mở dựa trên SHAs/refs cũ có thể conflict, mất context hoặc cần tạo lại.
- Tags và CI statuses gắn commits cũ có thể không còn ánh xạ như trước.
- Clones/forks cũ có thể push lại lịch sử lỗi thời, tái đưa Git blobs lớn vào repo.
- Branch restrictions có thể chặn force push; không được tự bypass bằng token admin không được phê duyệt.
- Các tham chiếu cũ có thể vẫn tồn tại trên server/ref nội bộ/PR metadata; dọn Git objects sau rewrite có thể cần **Atlassian Support**, và có rủi ro mất PR metadata.

### 10.4. Checklist trước migration

1. Xác định **repo owner, security owner, change approver** và lý do bắt buộc.
2. Thống kê **các branches, tags, forks, open PRs, bots, pipelines, webhooks**, release references.
3. Xác định chính xác patterns cần chuyển; tránh cả `*.js`/`*.py` hoặc các asset ngoài ý định.
4. Dự báo **Git LFS storage của toàn bộ phiên bản lịch sử**, không chỉ working tree hiện tại.
5. **Đóng băng push** và thông báo mọi contributors phải gửi/backup unpushed changes.
6. Tạo **mirror backup của Git** và lưu đầy đủ LFS objects hiện có theo runbook.
7. Thực hiện **migration thử trong repository sandbox mới**; đo size, commits/tags và checkout các revisions đại diện.
8. Chốt branch protection/force push window và ai được thực hiện thay đổi.
9. Chuẩn bị kế hoạch re-clone và hướng dẫn phục hồi local branches của team.
10. Có rollback plan khả thi từ backup trước khi sửa remote thật.

## 11. `git lfs migrate` và BFG: mẫu tham khảo, không chạy production ngay

### 11.1. Khảo sát trước với `git lfs migrate info`

Trong **clone thử đã backup**:

~~~bash
# Xem thống kê loại file trong tất cả refs có thể truy cập.
git lfs migrate info --everything
~~~

Lệnh `info` là phương án **kiểm tra** trước khi biến đổi; nó có thể tốn CPU/disk trên repo lớn. Cần xác minh clone thực sự có đủ refs mà tổ chức muốn đánh giá.

### 11.2. Lệnh import chỉ để hiểu cú pháp

~~~bash
# KHÔNG CHẠY TRÊN REPOSITORY PRODUCTION KHÔNG CÓ PHÊ DUYỆT.
# Lệnh này viết lại lịch sử trong bản sao làm việc / migration clone.
git lfs migrate import --include="*.psd,*.mp4" --everything
~~~

- `import`: chuyển Git blobs khớp pattern thành LFS pointers.
- `--include`: danh sách patterns cần chuyển, **không phải mọi file**.
- `--everything`: xét toàn bộ refs mà công cụ thấy, trong phạm vi tài liệu mô tả; cần kiểm branches/tags đã fetch và những refs thực sự được cập nhật.
- Chạy lệnh **không tự thay remote**; để đưa history mới lên Bitbucket thường phải force push refs được phê duyệt.

**Không cung cấp một lệnh `git push --force --all` trần làm “bước tiếp theo” trong bài thực hành.** Mọi thay đổi remote đòi hỏi change window, scope refs/tags, backup, thử nghiệm, branch restriction và approver. Đừng force-push `main` của dự án thật để “dọn file cho nhẹ”.

### 11.3. Atlassian hướng dẫn BFG

Atlassian có tài liệu **Use BFG to migrate a repo to Git LFS**. Hướng dẫn gồm các bước chuyển file blobs trong lịch sử, khai báo tracking mới và **để tất cả collaborators thay local clones theo history mới**.

BFG và `git lfs migrate` không phải những script có thể copy vào bất cứ repo mà không cần review. Với large repo có lỗi BFG do giới hạn bộ nhớ, Atlassian còn có KB minh họa sử dụng `git lfs migrate` thay thế.

### 11.4. Sau migration thành công

~~~text
1. Xác minh main/tags refs trỏ đúng history đã migrate.
2. Kiểm có LFS pointers và bytes tải được ở commit HEAD và tag cũ.
3. So sánh source code (ngoài assets chuyển đổi) với backup.
4. Xem quota LFS và Git repo size thực tế.
5. Yêu cầu collaborators cài Git LFS và re-clone theo runbook.
6. Kiểm CI clone, PR review, merges, forks, release/build references.
7. Xác nhận không có bot nào đẩy lại refs cũ.
8. Lưu mapping old SHA → new SHA khi cần traceability.
9. Giữ backup đến hết cửa sổ rollback/audit.
~~~

## 12. Hạn mức Git repository khác hạn mức Git LFS

### 12.1. Hai vùng lưu trữ

Trên Bitbucket Cloud, cần đo **Git repository storage** và **Git LFS storage** riêng:

| Thành phần | Chứa gì? | Ví dụ cách tính và giới hạn |
| --- | --- | --- |
| **Git repository** | Commits, trees, Git blobs/pointers, refs/history | Bitbucket khuyến nghị repo dưới **2 GB** và tài liệu nêu giới hạn **4 GB** cho repository theo các gói được hỗ trợ |
| **Git LFS storage** | Nội dung thật của các LFS objects | Có quota **1/5/10 GB** theo Free/Standard/Premium |
| **Pipelines artifacts** | File build/report truyền giữa CI steps | Retention/dung lượng riêng, **không phải LFS** |
| **Packages Storage/Network** | OCI image, npm/NuGet/PyPI packages | Meters riêng, **không cộng vào LFS quota như cùng loại dữ liệu** |
| **Object storage ngoài** | Dataset, releases, backups | Phí/retention/quyền do provider riêng quyết định |

### 12.2. Giới hạn Git repository thường

Tài liệu **Reduce repository size** của Atlassian nêu:

- Khuyến nghị giữ repository **dưới 2 GB** để clone/fetch và thao tác server ổn định.
- Khi repository khoảng **2 GB**, Bitbucket có thể cảnh báo.
- Giới hạn **4 GB Git repository** được mô tả trên tài liệu Cloud đối với các gói Standard/Premium; khi vượt, một số push thêm lịch sử có thể bị từ chối cho tới khi giảm kích thước.
- Với **Free workspace**, có quy định riêng **1 GB tổng repository storage trong workspace** theo tài liệu đã cập nhật.

**Không lấy 4 GB Git repo limit làm “mỗi LFS file chỉ được 4 GB”.** Git history chứa **pointer vài dòng**, còn LFS binary ở quota/endpoint khác.

### 12.3. Giới hạn một file LFS: tài liệu Atlassian có điểm chưa nhất quán

Hai trang Atlassian Cloud hiện cùng tồn tại:

- **Storage policy for Git LFS** và **Current limitations for Git LFS** nêu rằng không có giới hạn kích thước đơn file LFS được push.
- **Manage large files with Git LFS** lại cảnh báo **media upload có giới hạn 5 GB**, file lớn hơn có thể lỗi.

Vì các hướng dẫn này **chưa thống nhất**, không được cam kết một file **6 GB, 10 GB hay 20 GB** chắc chắn upload được. Với tài nguyên gần/vượt 5 GB:

1. Kiểm điều kiện API, plan và endpoint thực tế của workspace.
2. Thử upload không chứa dữ liệu nhạy cảm ở repository sandbox.
3. Kiểm liên hệ Atlassian Support để xác nhận giới hạn áp cho trường hợp đó.
4. Cân nhắc object storage/data registry cho file rất lớn.

**Quota tổng GB và giới hạn kích thước file đơn lẻ là hai vấn đề khác nhau.**

## 13. Quota LFS theo gói, cách xem usage và phí bổ sung

### 13.1. Hạn mức tham khảo

Theo tài liệu **Storage policy for Git LFS with Bitbucket**:

| Gói Cloud | LFS storage được cấp tham khảo |
| --- | ---: |
| **Free** | **1 GB** |
| **Standard** | **5 GB** |
| **Premium** | **10 GB** |
| **Academic** (nếu có entitlement riêng) | **5 GB**, kiểm điều kiện áp dụng |

Đây là **lưu trữ LFS**, không phải số lượng file, số commits, số phút CI hoặc kích thước Git repository thường. Nhiều versions của cùng asset **đều có thể tiêu thụ storage**.

### 13.2. Xem usage ở Bitbucket

Với quyền admin phù hợp:

~~~text
Bitbucket Cloud
  → chọn workspace
  → Workspace settings
  → Git LFS (nếu menu hiện theo mô hình workspace)
  → xem storage used/available và repository LFS files
~~~

Ở mô hình organization billing mới:

~~~text
https://admin.atlassian.com
  → chọn organization
  → Billing and subscriptions / Usage
  → Meters → Git LFS Storage
~~~

Vì Atlassian đang thay cách quản lý/đo usage, **scope hiển thị và menu có thể khác**. Đối chiếu cả số đo workspace và organization invoice; không tự suy đoán mọi workspace đều nhận quota độc lập giống nhau.

### 13.3. Phí lưu trữ bổ sung

Theo trang storage policy/management hiện hành, một mức tham khảo là **10 USD/tháng cho mỗi khối 100 GB LFS bổ sung** trên các gói/cơ chế mua được hỗ trợ. **Không tự làm tròn theo 0,1 GB rồi tính 0,01 USD** nếu cơ chế tính dùng **khối 100 GB**.

Ví dụ:

~~~text
Workspace Standard có 5 GB LFS allowance.
Đang dùng 5,4 GB, vượt 0,4 GB.
Chi phí thực phụ thuộc kỳ billing và cách cấp thêm 100 GB.
Không lấy 0,4 / 100 × 10 USD làm invoice chắc chắn.
~~~

Mọi con số phí là **tham khảo theo nguồn Atlassian đối chiếu tháng 12/2026**, có thể thay theo hợp đồng, plan, billing engine, khuyến mãi hoặc thuế.

### 13.4. Điều gì xảy ra khi quota LFS hết?

Atlassian troubleshooting ghi Bitbucket Cloud có thể **từ chối push LFS objects** nếu việc đó vượt quota workspace. Các biện pháp đúng:

1. Kiểm repo/workspace và lượng LFS storage thực.
2. Kiểm file mới có thật sự cần version bằng LFS.
3. Điều chỉnh chính sách, giảm version churn từ future commits.
4. Mua thêm dung lượng nếu plan/hợp đồng cho phép.
5. Di chuyển sang kho phù hợp nếu cần data lớn lâu dài.
6. Không xóa objects lịch sử chưa backup chỉ để cho push tiếp.

## 14. Quản trị phiên bản LFS và chi phí tăng trưởng

### 14.1. Một file sửa nhiều lần có ý nghĩa gì?

Giả sử thiết kế `assets/main.psd` 200 MB được lưu thành 12 revisions:

~~~text
Current file size                   : 200 MB
Giả sử 12 revision bytes độc lập   : 12 × 200 MB = 2.400 MB
Chi phí lưu trữ dài hạn            : tùy objects unique/dedup và quota
~~~

LFS pointer trong Git mỗi revision chỉ vài dòng, nhưng **đối tượng media thật vẫn phải lưu** nếu cần checkout lịch sử. Git LFS không tự làm cho 12 revisions trở thành 200 MB.

### 14.2. Chính sách giảm tăng trưởng

- Chỉ đưa **asset gốc cần cộng tác và version** vào LFS.
- Tránh commit exports đã render sau mỗi thử nghiệm; lưu ở artifact/object store.
- Dùng quy trình release asset có owner và quy định thời điểm tạo revision.
- Review nếu một file LFS bị thay nhiều lần chỉ vì metadata/timestamp không cần thiết.
- Không tạo cùng một file video nặng ở nhiều đường dẫn vì thiếu chiến lược reuse.
- Theo dõi quota trên workspace/organization và dự báo theo tháng.
- Dùng hashes để xác định file thật có thay bytes hay chỉ đổi tên/path.
- Đặt kế hoạch lưu trữ dài hạn ngoài Bitbucket cho asset quan trọng phục hồi sự cố.

### 14.3. Có nên dọn file LFS cũ để giảm quota?

**Rất thận trọng.** Xóa một file hiện hành từ Git không xóa mọi phiên bản cũ; xóa **LFS object trên Bitbucket** là hành động có thể khiến **mọi branch/tag/commit chứa pointer đó không checkout được**.

Atlassian nhấn mạnh remote LFS object deletion **không có cơ chế phục hồi giống `git rm`**. Phải xác định đầy đủ refs phụ thuộc, có backup bytes, chính sách retention, xác nhận legal/compliance và approval trước khi xóa remote.

## 15. Bitbucket Pipelines: phải bật tải LFS khi step dùng binary

### 15.1. Mặc định Pipelines không tải LFS

Theo tài liệu **Git clone behavior**, trong Bitbucket Pipelines:

~~~yaml
clone:
  lfs: false
~~~

là mặc định nếu không khai báo khác. Do đó một step có thể thấy pointer của `assets/fixture.bin` thay vì nội dung binary thật.

**Đây là lỗi rất phổ biến:** local developer có LFS nên test pass, nhưng Pipelines chỉ clone pointer nên test báo archive invalid, image decoder fail hoặc dữ liệu thiếu.

### 15.2. Bật cho một step cụ thể

~~~yaml
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify versioned media fixture
          clone:
            lfs: true
          script:
            - git check-attr filter -- assets/test-data/fixture.bin
            - test -f assets/test-data/fixture.bin
            - sha256sum assets/test-data/fixture.bin
            - echo "Compare computed digest to an approved fixture checksum"
~~~

Ví dụ yêu cầu repository có **`assets/test-data/fixture.bin`** đã được LFS track. Nó **không tự so hash với giá trị tin cậy**; trong pipeline thật phải thêm check có expected checksum và test xử lý fixture. Không đưa binary nhạy cảm hoặc token vào logs/artifacts.

**Bật `clone.lfs: true` ở step**, thay vì global, khi chỉ một số bước cần asset. Điều này giúp không tải media nặng ở mỗi lint/unit test step.

### 15.3. Bật global khi mọi step đều cần

~~~yaml
clone:
  lfs: true

pipelines:
  default:
    - step:
        name: Test with LFS data
        script:
          - echo "All steps using inherited clone option can download LFS"
~~~

Ưu điểm là đơn giản; nhược điểm là **mỗi step có thể tải LFS** và tăng thời gian/network/cost. Tài liệu Atlassian **khuyến nghị chỉ bật trên những steps cần** hoặc tải chọn lọc.

### 15.4. Thư mục thực và artifacts khác nhau

| Thời điểm | Nguồn file |
| --- | --- |
| Clone LFS enabled | Git pointer + tải bytes từ LFS remote |
| Step chạy tests | Working tree có file thật khi download thành công |
| Step tạo build output | File mới trong working tree/build container |
| `artifacts` upload | Lưu file build/report được liệt kê theo quy tắc Pipelines |
| Step khác tải artifacts | Lấy outputs từ Pipelines artifact storage, **không phải LFS storage** |

Nếu file là **CI build artifact**, không nên đưa file vào Git LFS chỉ để giúp bước sau đọc được. Dùng **Pipelines artifacts** hoặc registry thích hợp.

## 16. Tải LFS chọn lọc trong Pipelines và máy local

### 16.1. Vì sao cần tải chọn lọc?

Giả sử repo có:

~~~text
assets/design/hero.psd       80 MB
assets/videos/tutorial.mp4  900 MB
test/fixtures/sample.zip     30 MB
src/                         source code vài MB
~~~

Một step chỉ chạy integration test trên `sample.zip` **không cần tải tutorial.mp4**. Nếu luôn bật clone LFS toàn bộ, job có thể mất nhiều thời gian và băng thông cho dữ liệu không liên quan.

### 16.2. Dùng `git lfs pull --include`

Tài liệu Atlassian mô tả cách clone không tải toàn bộ LFS rồi tải những đường dẫn cần:

~~~bash
# Yêu cầu host/container đã có git-lfs và quyền đọc LFS remote.
git lfs version
git lfs pull --include="test/fixtures/sample.zip" --exclude=""

# Sau đó chạy bài test thật trên bytes đã được tải.
ls -lh test/fixtures/sample.zip
~~~

`--include` chọn paths, còn `--exclude=""` bỏ các exclude filters đã có trong config khi muốn cho phép đường dẫn chỉ định. Chỉ **một file thực** được yêu cầu theo ví dụ, không mặc định fetch toàn bộ lịch sử.

### 16.3. Ví dụ Pipeline selective pull

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    fixture-smoke-test:
      - step:
          name: Fetch one fixture and validate
          clone:
            lfs: false
          script:
            - git lfs version
            - git lfs pull --include="test/fixtures/sample.zip" --exclude=""
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Compare against trusted checksum, then run tests"
~~~

**Điều kiện:** image phải có Git LFS CLI. Nếu `git lfs version` lỗi, dùng **build image được phê duyệt đã cài Git LFS** hoặc cài bằng package manager của image đúng với chính sách. Không giả định mọi image của CI có Git LFS CLI, và không chạy `curl | bash` từ nguồn ngẫu nhiên trong release pipeline.

### 16.4. Clone tối giản trên local

Trên máy có Git LFS client, khi muốn clone nhanh mà chưa cần binary:

~~~bash
# Ví dụ biến môi trường này tắt tải LFS tự động trong bước clone.
GIT_LFS_SKIP_SMUDGE=1 git clone git@bitbucket.org:commerce/checkout-api.git
cd checkout-api

# Khi thật sự cần các fixture:
git lfs pull --include="test/fixtures/*.bin" --exclude=""
~~~

Các đường dẫn và workspace chỉ minh họa. **`GIT_LFS_SKIP_SMUDGE=1` không làm file LFS biến mất khỏi Git** — working tree có thể chứa pointer cho những file chưa download. Không dùng làm cấu hình chung cho các job bắt buộc xử lý nội dung binary mà quên bước pull.

## 17. Code review, PR và merge checks khi có file LFS

### 17.1. Reviewer nên xem gì?

Trong PR thay đổi binary:

- `.gitattributes` có đúng pattern không? Có vô tình track cả source code không?
- Commit thực sự chứa **pointer**, không phải blob Git lớn?
- File lớn có license, nguồn gốc, dữ liệu nhạy cảm hoặc phần mềm độc hại không?
- Có người chịu trách nhiệm **binary validation** bằng công cụ chuyên dụng không?
- Quy mô asset có phù hợp quota và impact tới clone/CI consumers không?
- Cần file locking nhưng Bitbucket Cloud **không hỗ trợ** thì nhóm xử lý xung đột thế nào?

**Diff pointer chỉ cho biết OID/size đã đổi; nó không đủ để reviewer hiểu nội dung ảnh, audio, 3D hoặc model.** Bổ sung preview/validation, test, chữ ký hoặc kiểm định binary theo loại dữ liệu và chính sách.

### 17.2. Quy trình PR thay đổi rule

~~~text
Feature branch: feature/lfs-rules
  1. Developer thêm LFS patterns.
  2. Commit .gitattributes và chỉ những assets dự định.
  3. Chạy git check-attr + git lfs ls-files + git show HEAD:path.
  4. Pipeline bật clone.lfs true ở step cần binary.
  5. Reviewer duyệt .gitattributes, file types, quota, security.
  6. Merge theo quyền và merge checks của workspace.
~~~

Nếu Bitbucket Cloud Free/Standard chỉ **cảnh báo built-in merge checks**, người có quyền merge vẫn có thể bỏ qua checks tùy cấu hình; Premium có thể enforce khi admin bật **Prevent a merge with unresolved merge checks**. **LFS tracking không tự thay đổi merge permissions hay quality gates.**

### 17.3. Binary conflicts và nhiều người cùng sửa

~~~text
Developer A sửa assets/brand.psd ở branch A.
Developer B sửa cùng file ở branch B.
Hai branch đều push LFS objects hợp lệ.
Khi merge, Git có thể gặp conflict cho pointer/file.
Git LFS KHÔNG tự merge nội dung Photoshop/CAD.
~~~

Giải pháp là **quy trình sở hữu file/đặt lịch edit**, tạo variants hoặc giải conflict thủ công bằng công cụ chuyên dụng. Đừng quảng cáo `git lfs lock` là cách sửa mặc định trên Bitbucket Cloud vì **server locking chưa được hỗ trợ** theo tài liệu hiện hành.

## 18. Các giới hạn Bitbucket Cloud: fork, chuyển repo, archive và locking

Tài liệu **Current limitations for Git LFS with Bitbucket** mô tả các giới hạn đáng cân nhắc **trước khi chọn LFS**:

| Tình huống | Giới hạn Cloud được tài liệu hóa | Hệ quả |
| --- | --- | --- |
| **Transfer repository** đã có LFS | Transfer thông thường có thể bị chặn | Cần migration/thay repo được quản trị |
| **Fork repository** có LFS | LFS objects **không tự được copy** vào fork | Fork clone có thể thiếu bytes/404 |
| **Download archive** từ branch/tag/repo | ZIP/archive chứa **LFS pointers**, không chứa file LFS thật | Archive không dùng làm full backup |
| **LFS file locking** | **Chưa hỗ trợ** trên Bitbucket Cloud | Không dựa vào `git lfs lock` để phân quyền edit |
| **Xóa LFS object** | Deletion không giống `git rm`, có thể không recover | Checkout các revisions cũ có thể hỏng |

**Các giới hạn này có thể thay đổi** khi Atlassian cải tiến tính năng; đánh giá tài liệu và tenant hiện hành trước khi migration/fork/transfer lớn.

### 18.1. Nếu workflow dùng fork + PR

Một fork có thể chứa **pointers** trỏ tới LFS bytes ở upstream mà fork chưa có. Theo Atlassian, hướng khắc phục được mô tả là:

1. Clone fork của repository.
2. Thêm upstream remote mà người dùng có quyền đọc.
3. `git lfs fetch` objects từ upstream.
4. Push những objects cần thiết vào LFS store của fork theo quyền/quota.
5. `git lfs pull` để xác minh working tree có file thật.

**Không chạy `git lfs push --all` bừa bãi trên một fork công cộng**: nó có thể upload nhiều bytes lớn, cần quyền/quota, và có thể vi phạm quy định dữ liệu. Nếu hợp tác open-source qua fork là workflow chính, **đánh giá rào cản fork-LFS trước khi áp dụng**.

### 18.2. Tại sao archive URL không đủ để backup?

~~~text
Download ZIP of main branch
  ├── src/main.py                  (source text thật)
  ├── README.md                    (text thật)
  └── assets/hero.psd              (3 dòng pointer, KHÔNG có PSD 80 MB)
~~~

Nếu quy trình lưu release dựa vào ZIP archive từ UI, nó có thể **thiếu asset quan trọng**. Cần clone đúng ref + download LFS objects, kiểm SHA/size và tạo archive **từ working tree đã hydrate** (và không gửi nhầm bí mật).

### 18.3. Data Center và Cloud không hoàn toàn giống

Bitbucket Data Center có phiên bản/plugin/tích hợp Git LFS và chính sách storage/permission riêng. **Không tự áp hạn mức Free/Standard/Premium, Cloud forks, Cloud locking hoặc UI Cloud** cho Data Center instance. Khi migration DC → Cloud, phải chuyển **cả Git refs và LFS bytes**; Atlassian KB lưu ý **Migration Assistant không tự chuyển mọi LFS objects** trong một số quy trình, phải lên bước fetch/push LFS riêng.

## 19. Sao lưu Git repository có LFS đúng cách

### 19.1. Hai phần cần bảo toàn

~~~mermaid
flowchart TD
    G["Git refs, commits, trees, .gitattributes/pointers"] --> B["Backup đầy đủ"]
    L["LFS objects chứa bytes thật"] --> B
    B --> V["Verify restore: checkout commit/tag đại diện"]
    V --> R["Compare LFS SHA-256 and file sizes"]
    R --> O["Recovery runbook + retention"]
~~~

Chỉ `git clone --mirror` lấy Git refs/objects **không mặc định chứa mọi LFS media objects**. Chỉ `git lfs fetch --all` lấy LFS cũng **không thay cho Git history/refs backup**. Phải kết hợp cả hai và kiểm khả năng restore.

### 19.2. Runbook backup ở mức khái niệm

~~~text
1. Phê duyệt thời điểm backup và xác định scope repository/branches/tags.
2. Tạo mirror của Git refs/objects bằng credential Read hợp lệ.
3. Lấy LFS objects của tất cả refs cần lưu (git lfs fetch --all khi phù hợp).
4. Lưu dữ liệu ở kho backup bảo mật có đủ dung lượng/retention.
5. Ghi metadata: repo UUID, source timestamp, refs, Git object hashes.
6. Kiểm LFS count, SHA-256/size cho assets mẫu và toàn bộ khi policy yêu cầu.
7. Restore thử trong repository sandbox, không ghi đè origin.
8. Giữ bằng chứng/restore instructions, kiểm tra định kỳ.
~~~

Không xem đây là hướng dẫn dùng `git clone --mirror` rồi xóa repo gốc ngay: **clone có LFS có thể thiếu data nếu chưa fetch tất cả refs hoặc quyền LFS khác**.

### 19.3. Phân biệt backup với migration

| Hoạt động | Có thay đổi origin? | Mục đích |
| --- | --- | --- |
| `git clone --mirror` | Không | Sao lưu Git objects/refs |
| `git lfs fetch --all` | Không thay remote; tải rất nhiều bytes | Thu thập LFS objects mà tool thấy |
| Restore test sang sandbox mới | Có thể ghi **sandbox** | Kiểm khả năng phục hồi |
| `git lfs migrate import` | Viết lại local Git history | Chuyển storage format trong refs |
| Force push history mới lên origin | **Có, rủi ro cao** | Áp migration đã được phê duyệt |
| Delete LFS remote objects | **Có thể phá lịch sử** | Chỉ thực hiện theo cleanup policy rất chặt |

## 20. Security và confidentiality khi dùng LFS

### 20.1. Git LFS không được dùng cho secrets

Không commit:

- `.env` chứa API keys.
- RSA/SSH private keys, TLS private key, production kubeconfig.
- Database dumps chứa PII/customer data.
- File cấp phép/license key nhạy cảm, tokens trong archive ZIP.
- Dữ liệu cá nhân/datasets chưa có quyền chia sẻ.

LFS **không mã hóa hoặc ẩn dữ liệu chỉ vì Git chỉ chứa pointer**. Người có quyền đọc LFS object theo security model có thể tải file thật, và một asset được fork/download có thể được sao chép ngoài Bitbucket.

### 20.2. Quyền truy cập

- Repository **Read** theo mô hình Bitbucket quyết định mức truy cập clone/download các asset liên quan.
- **Write** cần cho push các LFS objects/refs và chịu branch restrictions.
- Nhóm có quyền Admin không nên dùng quyền rộng để bypass scanning hoặc rewrite history.
- Git qua SSH/HTTPS và LFS transfers có thể sử dụng những cơ chế auth/credential riêng của Git LFS client; phải kiểm token scope/expiry và quyền thực tế.
- **App passwords Bitbucket Cloud đã bị vô hiệu hóa trong 2026** theo chính sách chuyển sang scoped API tokens; không tiếp tục dùng app password cũ trong automation.
- Nếu workspace dùng Premium IP allowlist, runner/host phải có egress phù hợp cho Git/LFS operations.

### 20.3. Quét an toàn dữ liệu nhị phân

Code review và scanner chạy trên Git diff có thể chỉ nhìn thấy **LFS pointer**. Nếu tổ chức cần malware/license/secret scanning trên binary content:

1. Bật tải đúng LFS objects trong CI job.
2. Scan **bytes thật** với tool phù hợp loại file.
3. Đối chiếu SHA-256 object đang scan với commit/manifest.
4. Không in binary hoặc secret trong CI logs.
5. Đặt check chính xác tại commit SHA mới nhất của PR.
6. Chặn merge/release khi scan không chạy được theo policy tổ chức.

**Scanner báo “No findings” trên pointer 130 bytes không chứng minh file ZIP 900 MB an toàn.**

## 21. Hiệu năng: khi nào LFS thực sự giúp nhanh hơn?

### 21.1. Các điểm thường được cải thiện

- **Git clone/fetch** không cần kéo toàn bộ binary history vào Git pack như trước.
- Developer checkout revision chỉ cần những LFS objects của snapshot đó khi có cấu hình thích hợp.
- Git operations trên nhiều versions của file binary tránh việc Git object store chứa full binary blobs mới.
- CI có thể chỉ lấy fixtures cần thiết khi đã cấu hình selective pull.

### 21.2. Những điều LFS không tự giải quyết

- Repo vẫn chậm nếu Git history cũ chứa binary blobs chưa được migrate.
- Clone mặc định có LFS smudge có thể **vẫn tải nhiều GB** của snapshot.
- Network chậm sẽ làm `git lfs pull` chậm, dù Git pack nhỏ.
- Nhiều CI steps tải cùng objects có thể nhân bandwidth.
- LFS server quota/auth/404 có thể làm checkout/test thất bại.
- Binary merge conflicts vẫn cần xử lý.

### 21.3. Bảng đo trước/sau

| Chỉ số | Trước LFS | Sau LFS | Cách đo |
| --- | --- | --- | --- |
| Git repository size | Nhiều binary blobs | Có thể giảm **sau history migration** | Bitbucket repo details, git tools |
| Clone Git history | Có thể dài | Thường giảm nếu blobs cũ đã chuyển | Đo thời gian với cùng network |
| LFS download | Chưa có separate transfer | Có, phụ thuộc snapshot và selective pull | Git LFS logs, bytes/time |
| Working tree disk | File thật luôn | **Vẫn chứa file thật** khi hydrate | `du -sh assets` |
| CI pipeline time | Phụ thuộc download + test | Có thể giảm nếu không tải toàn bộ | Pipelines per-step durations |
| LFS storage quota | 0 hoặc ít | Tăng theo objects | Workspace/org meters |
| PR review | Text diff Git | Binary pointer/diff hạn chế | PR Files changed |

**Benchmark hợp lệ** phải dùng cùng commit/nội dung, cùng mạng, cùng policy cache, cùng runner và số lần đo đủ đại diện; không so máy mới mạnh với máy cũ yếu rồi gán mọi cải thiện cho LFS.

## 22. Theo dõi LFS usage, cache và local cleanup

### 22.1. Lệnh quan sát trên máy dev

~~~bash
git lfs version
git lfs env
git lfs track
git lfs ls-files
git lfs status
git status --short --branch
~~~

**Lưu ý bảo mật:** `git lfs env` và `git remote -v` có thể hiển thị thông tin endpoint/config nhạy cảm nếu remote URL chứa credential do cấu hình sai. **Ẩn token và đường dẫn nội bộ trước khi đưa logs vào PR/ticket**.

### 22.2. `git lfs prune` là local cleanup

~~~bash
# Xem phiên bản/help trước khi dọn local cache.
git lfs prune --dry-run
~~~

Sau khi kiểm kết quả và bảo đảm các local objects không cần cho offline work/backup, `git lfs prune` có thể dọn **local cache** theo quy tắc Git LFS. **Lệnh này không phải cách giải phóng Bitbucket Cloud remote LFS quota.**

Không chạy `git lfs prune` trên máy đang giữ **bản backup duy nhất của một LFS object chưa upload**; cần kiểm refs/remote và khả năng restore.

### 22.3. Kiểm thay đổi file không chủ ý

Nếu một file binary bị tool tự cập nhật timestamps/metadata khi mở, Git LFS có thể cho thấy file modified:

~~~bash
git status --short
git lfs status
~~~

Review file/tool trước khi `git add`. Không dùng `git checkout -- <file>` bừa bãi vì có thể xóa thay đổi local chưa backup; hãy trao đổi với chủ sở hữu file và lưu bản làm việc nếu cần.

## 23. Troubleshooting: 25 lỗi hay gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `git: 'lfs' is not a git command` | Git LFS chưa cài/PATH sai | Cài client từ nguồn được duyệt, `git lfs version` |
| `git lfs track "*.psd"` rồi file vẫn Git blob | File đã commit trước đó | `git add --renormalize` cho HEAD hoặc migration history riêng |
| `git check-attr filter` không ra `lfs` | Pattern không khớp/attributes chưa đúng | Kiểm chính xác path/pattern và `.gitattributes` |
| `.gitattributes` không xuất hiện trên clone khác | Quên commit/push file | Commit thay đổi trên branch rồi merge |
| Không thể clone file LFS | Client thiếu, auth, network hoặc quota | Xác minh `git lfs version/env/pull` |
| Sau clone mở file thấy 3 dòng pointer | LFS smudge/pull chưa chạy | Cài client, `git lfs pull` và kiểm quyền |
| CI mở file ZIP và báo invalid | Pipeline `clone.lfs` mặc định false | Bật ở đúng step hoặc selective pull |
| CI `git lfs pull` báo command not found | Build image không có git-lfs | Dùng image có Git LFS client |
| CI push báo Git LFS not found | Pre-push hook cần Git LFS CLI | Cài Git LFS vào job/runner image |
| `git push` LFS trả 403 | Quyền token/remote/repo | Kiểm auth/scope, không in secret |
| `git lfs pull` trả 404 missing object | Pointer còn nhưng LFS bytes không có trên server | Kiểm upload/backup, liên hệ repo owner/Support |
| Push thất bại do quota | LFS workspace hết hạn mức | Xem usage, plan, mua thêm/đổi kiến trúc |
| Repo size không giảm dù thêm LFS | History cũ còn Git blobs | Đánh giá migration có kiểm soát |
| Repo >4GB và bị từ chối push | Git repository size limit | Áp tài liệu reduce repo size/Support, không force push bừa |
| Free workspace vượt repository storage | Free total repo quota riêng | Kiểm workspace storage/plan |
| Fork thiếu LFS bytes | LFS objects không tự copy khi fork | Theo hướng dẫn Atlassian fetch/push refs phù hợp |
| Download ZIP của branch chỉ có pointer | Archives không bao gồm LFS media | Clone + hydrate rồi tạo archive kiểm chứng |
| Transfer repo có LFS không khả dụng | Hạn chế Bitbucket Cloud | Thiết kế migration vào repo mới, kiểm metadata |
| `git lfs lock` không hoạt động | Cloud không hỗ trợ file locking | Quy trình ownership/coordination khác |
| LFS binary được scan nhưng scan quá nhanh | Scanner chỉ thấy pointer | Bật download và xác nhận file size/digest |
| Git LFS được dùng cho `dist/` và repo đầy | Generated outputs bị version hóa | Dùng `.gitignore` và artifact registry |
| History migration làm PR hỏng | SHAs bị rewrite | Dùng backup/mapping/reclone và phối hợp PR owners |
| File cũ checkout fail sau “dọn quota” | Remote LFS object bị xóa | Restore bytes từ backup nếu có, xem Support |
| Download LFS chậm hơn kỳ vọng | Network và quá nhiều snapshot assets | Selective pull, đo bandwidth/CI steps |
| LFS local cache chiếm disk | Nhiều objects downloaded | `git lfs prune --dry-run` và dọn có kiểm soát |

### 23.1. Chẩn đoán theo thứ tự

1. **Đường dẫn/phiên bản:** File nào, branch/commit nào, Git/LFS version nào?
2. **Attributes:** `git check-attr filter -- path` có là `lfs` không?
3. **Pointer:** `git show HEAD:path` có phải 3 dòng pointer không?
4. **Client:** `git lfs version` và `git lfs env` có hoạt động?
5. **LFS objects:** `git lfs ls-files`, `git lfs pull` có báo missing không?
6. **Access:** Repository permissions, Git token/SSH, HTTPS, proxy và IP allowlist?
7. **Quota:** Workspace/organization LFS storage có đủ?
8. **CI:** `clone.lfs` true/false, image có client, step cần file nào?
9. **History:** Asset đã commit trước khi track? Có rewrite refs không?
10. **Platform limits:** Fork/transfer/archive/locking có nằm trong danh sách hạn chế?
11. **Backups:** Còn bytes gốc đáng tin để phục hồi chưa?
12. **Audit:** Ghi issue, root cause và tác động đến collaborators/PRs, không lộ secrets.

## 24. Bài thực hành 1: track một file mới trong repository sandbox

**Mục tiêu:** cấu hình LFS và xác minh một commit mới chứa pointer trong Git, trong khi working tree còn bytes thật. Thực hành trên **repository sandbox** và file không nhạy cảm.

### Chuẩn bị

- Một repository Git sandbox mới, có quyền Read/Write.
- Git và Git LFS client hoạt động.
- Thư mục `assets/design/` có **một file mẫu do bạn được phép sử dụng**, ví dụ `demo.psd` hoặc `demo.bin`.
- Quota LFS còn đủ.
- Branch feature dùng cho bài tập, không làm thay đổi production.

### Bước thực hiện

~~~bash
git --version
git lfs version
git lfs install
git switch -c feature/lfs-lab

# Chọn pattern theo file mẫu thật; ở đây *.psd.
git lfs track "*.psd"
git add .gitattributes
git diff --cached -- .gitattributes

# Nếu đã có file assets/design/demo.psd trong working tree:
git check-attr filter -- assets/design/demo.psd
git add assets/design/demo.psd
git status --short
git lfs status

# Commit, rồi kiểm pointer.
git commit -m "Lab: track versioned PSD with Git LFS"
git lfs ls-files
git show HEAD:assets/design/demo.psd
~~~

**Không cần tạo một file nhị phân nặng để học cú pháp.** Một file mẫu nhỏ có định dạng hợp lệ cũng đủ kiểm pointer; sử dụng file giả nhỏ có phần mở rộng `.psd` chỉ là kiểm kỹ thuật LFS, **không dùng nó như bằng chứng PSD hợp lệ**.

### Kỳ vọng

~~~text
.gitattributes:
  *.psd filter=lfs diff=lfs merge=lfs -text

git check-attr filter -- assets/design/demo.psd:
  assets/design/demo.psd: filter: lfs

git show HEAD:assets/design/demo.psd:
  version https://git-lfs.github.com/spec/v1
  oid sha256:<64 hex>
  size <byte count>
~~~

Khi push branch và tạo PR, reviewer kiểm được `.gitattributes`, đường dẫn file và sự tồn tại của pointer; CI cần thêm test tải bytes nếu muốn xác nhận file thật.

## 25. Bài thực hành 2: asset đã commit trước khi thêm LFS

**Mục tiêu:** phân biệt chuyển snapshot hiện tại với chuyển lịch sử.

1. Tạo repository sandbox có file `assets/design/old.psd` đã commit **trước** khi bật LFS.
2. Chạy `git lfs track "*.psd"` và commit `.gitattributes`.
3. Kiểm `git show HEAD:assets/design/old.psd`: nếu chưa renormalize, nó có thể vẫn là blob bình thường.
4. Trong feature branch, chạy:

~~~bash
git add --renormalize assets/design/old.psd
git diff --cached --stat
git status --short
git commit -m "Lab: migrate current PSD file without rewriting history"
git show HEAD:assets/design/old.psd
git lfs ls-files
~~~

5. So sánh SHA của commit trước khi chuyển với SHA của commit mới.
6. Trả lời vì sao Git blobs ở **commits cũ vẫn còn**, cho dù HEAD đã là pointer.
7. **Không chạy `git lfs migrate import --everything` trong bài thực hành này** nếu chưa có bài migration sandbox độc lập với backup.

**Kết luận đạt:** hiểu được rằng `.gitattributes` và renormalize có thể giảm tăng trưởng từ nay về sau mà không xoá lịch sử trước đó.

## 26. Bài thực hành 3: Pipeline sử dụng một LFS fixture

**Mục tiêu:** thấy rõ tác động của `clone.lfs` và không tạo false-green CI.

Giả định repo sandbox có một file `test/fixtures/sample.zip` hợp lệ được LFS track.

### Phương án A — download khi clone

~~~yaml
pipelines:
  custom:
    lfs-full-test:
      - step:
          name: Download LFS fixture on clone
          clone:
            lfs: true
          script:
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Add real archive checksum and integration test"
~~~

### Phương án B — chỉ tải file cần dùng

~~~yaml
pipelines:
  custom:
    lfs-selective-test:
      - step:
          name: Fetch selective LFS fixture
          clone:
            lfs: false
          script:
            - git lfs version
            - git lfs pull --include="test/fixtures/sample.zip" --exclude=""
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Compare hash against trusted fixture record"
~~~

**Điều kiện cho phương án B:** build image/runner phải cài Git LFS; cả hai phương án vẫn cần **fixture tồn tại, permissions hợp lệ và job thực sự kiểm checksum chuẩn**. Các đoạn `echo` là minh họa không có test nghiệp vụ; một pipeline chạy xanh với ví dụ này **chưa chứng minh software đúng**.

### Báo cáo kết quả

| Chỉ số | Full clone LFS | Selective pull |
| --- | --- | --- |
| File nào được tải? | Toàn bộ LFS theo policy clone | Chỉ file/pattern yêu cầu |
| Wall-clock download | Đo thực tế | Đo thực tế |
| Bytes downloaded | Đo thực tế | Đo thực tế |
| Git LFS CLI trong image | Không nhất thiết cho clone hook, nhưng cần nếu script dùng client | **Bắt buộc** |
| Kết quả SHA | So expected trusted checksum | So expected trusted checksum |
| CI test result | PASS/FAIL thật | PASS/FAIL thật |

Không tuyên bố selective luôn nhanh hơn nếu repo chỉ có một file LFS. Hiệu quả phụ thuộc snapshot, cache, mạng và runtime.

## 27. Tình huống lựa chọn công nghệ trong nhóm

### 27.1. Nhóm frontend có 15 PSD, mỗi file 80 MB

~~~text
Repository       : commerce/design-system
Assets           : 15 PSD × 80 MB, cập nhật theo release
CI               : chủ yếu lint/build web, đôi khi render previews
Collaborators    : nhóm Design + Frontend
Fork workflow    : ít dùng
Need history     : Có
~~~

**Khuyến nghị:** Git LFS cho `*.psd` nếu quota phù hợp; không bật `clone.lfs:true` ở mọi lint step. Dùng owner review binary, preview/render validation và backup LFS objects vì Cloud chưa hỗ trợ file locking.

### 27.2. Dịch vụ backend cần một fixture 25 MB

~~~text
Repository       : commerce/checkout-api
Fixture          : test/fixtures/transactions.bin, 25 MB
Use             : integration tests trên CI
Need Git linkage: Có, mỗi revision có contract riêng
CI frequency    : hàng trăm PR runs/tháng
~~~

**Khuyến nghị:** cân nhắc LFS cho `test/fixtures/*.bin`. Để giảm tải, chỉ bật `clone.lfs:true` cho integration step, hoặc selective pull. Giữ fixture sạch PII và có checksum chuẩn; loại bỏ những dữ liệu generated có thể tạo từ code test.

### 27.3. ML team có dataset 400 GB

~~~text
Repository         : commerce/fraud-research
Dataset            : 400 GB, đổi theo tuần
Model source code  : Python, vài MB
Collaborators      : nhiều người, nhiều vùng
Need old snapshots : Có, theo compliance
~~~

**Khuyến nghị:** **không đưa cả dataset vào Git LFS mặc định**. Dùng object storage + data version manifest/chỉ số digest, policy bucket/retention và quyền dữ liệu; để Git giữ scripts/manifest/metadata. LFS có thể phục vụ **fixtures nhỏ đại diện** nhưng không thay data lake hoặc hệ thống quản lý dataset.

### 27.4. CI tạo ZIP 600 MB sau mỗi build

~~~text
Repository     : commerce/mobile-app
Output         : dist/release.zip
Frequency      : 10 lần/ngày
Purpose        : phát hành/TestFlight/download
Need Git ref   : Có thể truy vết source SHA
~~~

**Khuyến nghị:** **không commit ZIP build vào Git LFS**. Dùng artifact/Packages/release registry với manifest ghi source SHA và checksum; Git lưu source, CI lưu build provenance. LFS chỉ phù hợp tài nguyên nguồn nhị phân cần version trong repo.

### 27.5. Repo open-source chủ yếu nhận PR qua forks

~~~text
Repository     : open-design-assets
Contributors   : nhiều người ngoài workspace
Workflows      : Fork → PR
Asset type     : PNG/PSD
~~~

**Khuyến nghị:** đánh giá rất kỹ vì **fork có LFS objects không được copy tự động** theo giới hạn Cloud. Nếu workflow fork quan trọng, cân nhắc asset registry công khai, layout khác hoặc quy trình fetch/push LFS rõ ràng. Không chuyển mọi images sang LFS chỉ vì dung lượng mà chưa thử fork PR từ account ngoài.

## 28. Ma trận kiểm thử kỹ thuật và quyền

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| File mới `hero.psd` khớp `*.psd` | Commit chứa pointer, local có bytes thật |
| File `app.ts` không khớp rule | Giữ Git blob text và diff hoạt động |
| File `dist/demo.mp4` bị ignore | Không được stage chỉ vì pattern LFS |
| User B clone khi `.gitattributes` đã commit | Quy tắc tracking có sẵn |
| User B chưa cài Git LFS | Báo thiếu client hoặc không tự có bytes; hướng dẫn cài |
| `git check-attr filter` báo lfs nhưng Git object là binary | Phát hiện file preexisting chưa renormalize |
| Renormalize ở HEAD | Snapshot mới pointer, SHAs cũ giữ nguyên |
| Migration `--everything` trên sandbox | Git history đổi SHAs, verify tất cả refs/bytes |
| LFS storage hết quota | Push bị từ chối, có kế hoạch quota/cleanup an toàn |
| Pointer SHA tồn tại nhưng remote object thiếu | LFS 404, không coi checkout thành công |
| Pipelines `clone.lfs:false` | Không kỳ vọng bytes được tải mặc định |
| Pipelines `clone.lfs:true` | Step cần binary có thể tải object thật |
| Pipeline chỉ xem pointer mà báo scan pass | **FAIL test design**, phải scan bytes thực |
| LFS binary đổi trong PR | Reviewer nhìn pointer/metadata và có kiểm tra binary |
| Fork repo có LFS | Xác nhận phải xử lý LFS data theo guidance |
| Download Bitbucket archive | Không coi pointer-only ZIP là backup |
| Delete remote LFS object | Chặn khi còn refs cần, backup/review trước |
| Free workspace có 1,5 GB Git repo tổng | Kiểm storage policy riêng, không nhầm với LFS |
| Git repo 3 GB Standard | Cảnh báo/tối ưu trước ngưỡng 4 GB |
| Media file 6 GB | Không cam kết upload; xác minh conflict docs/Support |
| CI runner Git LFS CLI missing | Cài đúng image/tool, không tắt hook tùy tiện |
| Token lộ trong LFS URL/log | Revoke/rotate, redaction/audit |
| Data fixture chứa PII | Không đưa vào LFS; dùng dữ liệu giả/được phép |
| Git LFS lock không khả dụng | Quy trình ownership/concurrent edit thay thế |

## 29. Câu hỏi tự kiểm tra

1. **Git LFS thay đổi gì khi commit binary lớn?** Git lưu pointer; bytes thật ở LFS store.
2. **LFS pointer chứa thông tin gì?** Spec version, SHA-256 OID và size.
3. **Có nên cho `src/main.py` vào Git LFS?** Thường không vì cần text diff/merge.
4. **Tại sao không đưa `dist/app.zip` vào LFS?** Là generated artifact, nên lưu artifact registry hoặc ignore.
5. **`git lfs install` dùng làm gì?** Thiết lập Git LFS filters/hooks cho user/repo theo scope.
6. **`git lfs track "*.psd"` ghi cấu hình ở đâu?** `.gitattributes`.
7. **Vì sao cần dấu nháy quanh `*.psd`?** Tránh shell mở rộng wildcard trước khi Git LFS xử lý.
8. **Vì sao phải commit `.gitattributes`?** Để collaborators có cùng rule.
9. **`git check-attr filter -- file.psd` trả `lfs` có đủ kết luận file đã convert không?** Không; xem pointer trong Git và `git lfs ls-files`.
10. **`git show HEAD:file.psd` hiện gì khi LFS đúng?** Pointer text, không phải bytes PSD.
11. **`git lfs track` có tự chuyển mọi file trong Git history không?** Không.
12. **Muốn convert current snapshot mà giữ lịch sử?** Dùng `git add --renormalize` đúng paths rồi commit.
13. **`git add --renormalize` có làm Git blobs cũ biến mất không?** Không.
14. **`git lfs migrate import --everything` ảnh hưởng gì?** Rewrite commits/SHAs, cần backup/coordinated force push.
15. **Vì sao không force-push production sau migrate ngay?** Có thể phá PR, tags, CI và clones.
16. **LFS quota Free/Standard/Premium?** 1/5/10 GB theo tài liệu Atlassian tham khảo.
17. **Giới hạn Git repo có bằng quota LFS không?** Không, là hai vùng lưu trữ khác nhau.
18. **Tại sao không khẳng định file LFS 6 GB được upload?** Tài liệu hiện có chỗ nói không giới hạn, chỗ ghi media upload cap 5 GB.
19. **`clone.lfs` mặc định trong Pipelines?** `false`.
20. **Khi nào dùng `clone.lfs:true`?** Chỉ step thực sự cần bytes của LFS objects.
21. **Làm sao tải một file?** `git lfs pull --include="path" --exclude=""` khi có client/quyền.
22. **`git lfs prune` có giải phóng quota remote?** Không, chủ yếu dọn local cache.
23. **Repository archive chứa file LFS thật?** Theo giới hạn Cloud, không; thường chỉ pointer.
24. **Git LFS object có tự được copy khi fork Bitbucket Cloud không?** Không theo tài liệu hiện hành.
25. **Bitbucket Cloud có LFS file locking không?** Không theo tài liệu hiện hành.
26. **Nếu xóa remote LFS bytes nhưng giữ pointer thì sao?** Checkout revisions cũ có thể fail.
27. **LFS có mã hóa secret giúp commit an toàn không?** Không; đừng dùng LFS để lưu secrets.
28. **Vì sao scanner pointer 130 bytes chưa đủ?** Chưa xem nội dung binary thật.
29. **Git LFS có làm working tree file 80 MB nhẹ thành pointer không?** Khi hydrate, working tree vẫn chứa 80 MB thật.
30. **Đánh giá hiệu năng cần đo gì?** Git repo size, clone/download time, bytes/step, quota và CI results.

## 30. Checklist áp dụng Git LFS an toàn

**Chọn công nghệ**

- [ ] File được version theo Git commit thực sự, không phải generated/ephemeral output.
- [ ] Không chứa secrets, PII hoặc database production dumps.
- [ ] Binary/text classification rõ ràng, vẫn giữ source code dạng Git thường.
- [ ] Đã ước lượng số lần sửa/phiên bản và chi phí LFS storage.
- [ ] Đã so LFS với object storage, artifact registry, data registry.
- [ ] Fork/transfer/archive/locking limitations không phá workflow nhóm.

**Chuẩn bị và tracking**

- [ ] Git và Git LFS client cài trên contributor hosts.
- [ ] `git lfs install` ở scope được phê duyệt, `git lfs version` hoạt động.
- [ ] `git lfs track` dùng patterns có dấu nháy và đủ hẹp.
- [ ] `.gitattributes` được commit/review, không xóa attributes cũ.
- [ ] `.gitignore` vẫn loại generated/cache/secrets đúng cách.
- [ ] `git check-attr` xác nhận từng path quan trọng.
- [ ] `git lfs ls-files` và `git show HEAD:path` xác nhận đúng pointer.
- [ ] Clone test tải bytes thật và sử dụng được file.

**Nếu repository đã có file lớn**

- [ ] Phân biệt renormalize ở current HEAD với rewrite history.
- [ ] Không coi `git lfs track` là lịch sử tự được dọn.
- [ ] Không chạy `git lfs migrate import --everything` trên production không approval.
- [ ] Có mirror Git + LFS backup và kế hoạch restore.
- [ ] Có freeze pushes và kiểm contributors, tags, PRs, CI bots trước rewrite.
- [ ] Đã thử migration ở sandbox và chuẩn bị re-clone.
- [ ] Có old/new SHA mapping, kiểm lại Git/LFS objects và permissions.

**Pipelines, tài nguyên và bảo mật**

- [ ] Chỉ những CI steps cần asset mới bật `clone.lfs:true`.
- [ ] Nếu selective pull, image/runner đã có Git LFS CLI.
- [ ] Scanner/validator làm việc trên binary bytes thật, không chỉ pointer.
- [ ] Không in token, remote credentials hoặc dữ liệu nhạy cảm vào logs.
- [ ] Kiểm LFS quota theo workspace/organization và giới hạn file khi cần.
- [ ] Có kế hoạch nâng quota/đổi storage khi forecast tăng.
- [ ] Không xóa remote LFS objects không có backup/impact review.
- [ ] PR checks, branch restrictions và reviewer ownership vẫn áp dụng.
- [ ] Quy trình backup và test restore chứa **cả Git history và LFS data**.

## 31. Tổng kết và tài liệu tham khảo

**Git LFS là lựa chọn đúng khi cần quản lý nhiều phiên bản tệp nhị phân lớn cùng source commit**, nhưng nó cần thiết kế cả **tracking rules, storage quota, clone/CI behavior, collaboration và backup**:

1. Chọn đúng loại file và dùng `git lfs track "<pattern>"` để ghi `.gitattributes`.
2. Commit `.gitattributes` để mọi thành viên dùng cùng quy tắc; kiểm `git check-attr`, `git lfs ls-files` và Git pointer.
3. File đã commit trước đây cần **renormalize** nếu chỉ chuyển snapshot mới, hoặc migration history được phê duyệt khi cần giảm Git objects cũ.
4. Bitbucket Pipelines **`clone.lfs` mặc định false**; tải đúng LFS bytes ở steps cần thiết.
5. LFS storage **1/5/10 GB theo Free/Standard/Premium**, khác Git repo size, build artifacts và Packages.
6. Kiểm **fork, transfer, archive và locking restrictions** trên Bitbucket Cloud trước khi triển khai.
7. Không dùng LFS làm secret vault, CI artifact registry hay backup duy nhất.
8. Luôn có backup **Git refs + LFS objects**, kiểm khả năng restore và giám sát dung lượng.

### Nguồn chính thức đã đối chiếu

1. [Atlassian — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — giới thiệu pointer, cài client, `git lfs track`, commit `.gitattributes`.
2. [Atlassian — Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — sự khác biệt giữa tracking và history migration; cảnh báo xóa LFS objects.
3. [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/) — storage options và cảnh báo giới hạn media upload 5 GB.
4. [Atlassian — Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — 1/5/10 GB quota, mua bổ sung, thông tin giới hạn khác trang trên.
5. [Atlassian — Current limitations for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — repo transfer, fork copy, repository archives, locking chưa hỗ trợ.
6. [Atlassian — Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/) — missing objects, quota, client và attributes.
7. [Atlassian — Use BFG to migrate a repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/) — rewrite history, requirements và phối hợp contributors.
8. [Atlassian — Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/) — `git lfs migrate`, mirror backup, freeze/rewrite history.
9. [Atlassian — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/) — khi chọn LFS/Packages/object store, repository size limits.
10. [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/) — Pipelines `clone.lfs`, mặc định `false` và selective downloads.
11. [Atlassian — Pipelines git-lfs client missing](https://support.atlassian.com/bitbucket-cloud/kb/pipelines-failing-with-this-repository-is-configured-for-git-lfs-but-git-lfs-was-not-found-on-your-path/) — xử lý image không có Git LFS CLI khi push.
12. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — organization usage meters, Git LFS billing.
13. [Atlassian — Limits for viewing content and diffs](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/) — PR diff limits và tác động file lớn.
14. [Atlassian — Data Center to Bitbucket Cloud LFS migration](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/) — cần di chuyển LFS objects riêng với Git refs.
15. [Git LFS official project](https://git-lfs.com/) — overview và install/track workflow.
16. [Git LFS official git-lfs-track manpage](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-track.adoc) — pattern syntax, `--filename` và behaviors.
17. [Git LFS official git-lfs-migrate manpage](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-migrate.adoc) — info/import, `--everything`, `--include`, `--renormalize`.
18. [Git LFS official FAQ](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-faq.adoc) — pre-existing files, renormalize và history không tự được convert.
19. [Git reference — gitattributes](https://git-scm.com/docs/gitattributes) — matching rules và filter/diff/merge attributes.
20. [Git reference — gitignore](https://git-scm.com/docs/gitignore) — ignore patterns và files đã được track.

*Lưu ý thời điểm, rủi ro và phiên bản:* Nội dung được xây dựng theo tài liệu Bitbucket Cloud/Git LFS đối chiếu **tháng 12/2026**. Atlassian hiện có **tài liệu không nhất quán về ngưỡng kích thước một file LFS** (không giới hạn so với media upload 5 GB); trước khi cam kết hỗ trợ file cực lớn cần kiểm dịch vụ thực tế hoặc hỏi Support. Những quy tắc khác như fork/transfer/archive/locking, giá/quota và UI có thể thay đổi. **Không thực hiện history rewrite, force push, xóa LFS objects hoặc chỉnh chính sách repository production chỉ để hoàn thành bài thực hành**; mọi bài tập nên ở sandbox có dữ liệu được phép và backup đầy đủ.

