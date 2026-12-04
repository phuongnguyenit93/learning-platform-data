# Xác minh phạm vi đường dẫn trước thao tác xóa hoặc di chuyển

> **Chương:** Bảo mật
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một job dọn dẹp build nhận `workspace=/srv/jobs/task-42` và có ý định xóa thư mục con `cache`. Khi kết hợp chuỗi đường dẫn thiếu kiểm tra, nó có thể nhận một giá trị `../` để thoát khỏi workspace. Cách sửa đầu tiên thường là xác minh rằng `target` **bắt đầu bằng** `/srv/jobs`; điều đó vẫn chấp nhận `/srv/jobs-backup`, nơi hoàn toàn không thuộc root được phép. Cách sửa thứ hai là gọi `realpath` rồi kiểm tra; cách này tốt hơn ở một số tình huống nhưng **chưa tự giải quyết race**: người khác có thể đổi symlink hoặc directory giữa lúc kiểm tra và lúc thao tác.

**Xóa và di chuyển là hành động có tác dụng lâu dài, nên phải xác minh đúng đối tượng, đúng phạm vi, đúng quyền và đúng thời điểm.** Lỗi có thể làm mất dữ liệu, làm lộ file qua nơi nhận không được bảo vệ, thay đổi ownership/ACL khi copy hoặc xóa bản nguồn, hoặc gây gián đoạn dịch vụ. Một lệnh được quote đúng vẫn có thể xóa **đúng đường dẫn được truyền nhưng sai đường dẫn nghiệp vụ**.

Bài học này hướng dẫn thiết kế **ranh giới đường dẫn an toàn** trong Bash/POSIX shell, PowerShell, CMD và API của Python. Nội dung nhấn mạnh *root allowlist*, phân biệt kiểm tra lexical và filesystem, xử lý symbolic link/junction, `..`, Windows drive/UNC, path traversal, race condition, và chính sách **fail closed**. Các lab thực hành chỉ tạo dữ liệu giả trong thư mục tạm do người học sở hữu, mặc định **preview/không xóa**. Không có yêu cầu chạy `sudo`, đổi quyền hệ thống hay thử lệnh xóa trên dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu rõ **root được phép** và loại thao tác trước khi nhận đường dẫn.
2. Phân biệt **user input**, workspace root, nguồn, đích và kết quả.
3. Chỉ ra vì sao kiểm tra tiền tố bằng `startswith`/`-like "$root*"` có thể sai.
4. Phân biệt kiểm tra **thành phần đường dẫn** với so sánh chuỗi tùy ý.
5. Nhận diện đường dẫn tuyệt đối, tương đối, `.` và `..`.
6. Phân biệt *lexical normalization* với *filesystem canonicalization*.
7. Hiểu symlink, hard link, junction và Windows reparse point ở mức bảo mật.
8. Biết trailing slash và cách tool xử lý symlink có thể ảnh hưởng đối tượng.
9. Phân biệt **xóa symlink** với **đi theo symlink để tác động dữ liệu đích**.
10. Hiểu lý do không tin `realpath`/`Resolve-Path` như một phép authorization đầy đủ.
11. Xác minh **target không chính là allowed root** trước thao tác recursive.
12. Chọn đường dẫn đích có parent, filesystem và policy phù hợp.
13. Phân biệt `rename` trong cùng filesystem với **copy rồi xóa** qua volume.
14. Hiểu đổi tên atomic ở cấp directory entry không đồng nghĩa transaction đa file.
15. Chọn *least privilege* cho user chạy cleanup/migration.
16. Thực hiện dry-run và preflight manifest để review phạm vi.
17. Không parse đường dẫn tùy ý bằng `ls`, `for f in $(find ...)` hoặc newline text.
18. Sử dụng quote, `--` và options đúng tool, không hiểu nhầm chúng là path authorization.
19. Biết giới hạn của `rm -rf`, `mv`, `find -delete`, `Remove-Item` và `Move-Item`.
20. Kiểm tra path bằng Python `pathlib`/`os.path` ở mức phù hợp.
21. Kiểm tra đường dẫn trong PowerShell mà không chỉ so prefix string.
22. Nhận diện bẫy parser và expansion khi thao tác trong CMD/batch.
23. Hiểu TOCTOU giữa lúc kiểm tra và lúc xóa/di chuyển.
24. Biết khi nào cần API thao tác dựa trên directory handle/file descriptor.
25. Chọn fail closed khi không xác minh được symlink, permission hoặc volume.
26. Thiết kế quyền ghi, backup, rollback và audit trước thay đổi quan trọng.
27. Kiểm thử các đường dẫn biên, khoảng trắng, unicode, symlink, race và lỗi I/O.
28. Viết checklist bảo mật cho script dọn dẹp và chuyển file chạy qua CI/cron.

## 2. Bắt đầu từ một chính sách, không từ một lệnh

Một câu lệnh không tự cho biết đâu là nơi hợp lệ:

```sh
rm -r "$path"
```

Nếu `$path` là `/`, một directory gốc hệ thống hoặc đường dẫn sai do biến rỗng, hậu quả nghiêm trọng. Dù quote đúng giúp dữ liệu không bị split thành nhiều arguments, nó **không kiểm tra `$path` có được phép xóa không**.

Thay vào đó, viết một policy:

```text
Operation: delete generated cache only
Allowed root: /srv/myapp/jobs
Allowed type: leaf directory "cache" dưới một job ID hợp lệ
Forbidden: chính allowed root, parent, home, mount point,
           symlink/junction hoặc path không xác minh được
Identity: service account chỉ có quyền trên workspace này
Mode: preview mặc định; apply cần authorization rõ
Expected effect: xóa đúng một cache directory của một job
```

Một công cụ tốt có thể từ chối thao tác **dù đường dẫn hợp lệ về mặt cú pháp** nếu nó ngoài chính sách nghiệp vụ.

## 3. Sơ đồ phòng vệ nhiều lớp

```mermaid
flowchart TD
    A["Nhận job ID và yêu cầu"] --> B["Validate schema, loại operation, allowlist"]
    B --> C["Tạo path từ root đáng tin\nkhông nhận raw absolute path tùy ý"]
    C --> D["Kiểm tra lexical components\n.., absolute, root-equality"]
    D --> E["Kiểm tra filesystem thật\nsymlink, junction, kind, parent, volume"]
    E --> F{"Phạm vi chắc chắn hợp lệ?"}
    F -->|Không| G["Dừng an toàn\nkhông xóa/di chuyển"]
    F -->|Có| H["Preview danh sách đối tượng và tác dụng"]
    H --> I["Áp policy quyền/approval, concurrency guard"]
    I --> J["Operation bằng API phù hợp\nthu status và lỗi"]
    J --> K["Kiểm hậu điều kiện, audit\nrecovery/backup policy"]
```

Đây là **mô hình tư duy**, không phải lời hứa rằng hai lệnh kiểm tra rồi một lệnh xóa là race-free. Nếu dữ liệu bị một process khác kiểm soát đồng thời, có thể cần primitive an toàn hơn ở tầng hệ điều hành.

## 4. Các nguồn đường dẫn có mức tin cậy khác nhau

| Giá trị | Nguồn | Rủi ro |
| --- | --- | --- |
| Allowed root | Cấu hình do operator/deployment quản lý. | Nếu root bị sửa, mọi phép kiểm tra phía sau sai. |
| Job ID | API, CLI, scheduler, tên nhánh Git. | Có thể chứa separator, `..`, metacharacters. |
| File name | Artifact manifest hoặc danh sách người dùng. | Có thể chứa spaces, newline, Unicode, leading `-`. |
| Source path | Dữ liệu đã tồn tại. | Có thể là symlink, mount, file type bất ngờ. |
| Destination path | Workflow tạo mới hoặc user chọn. | Có thể ghi đè dữ liệu khác, vượt root khác. |
| Environment | `HOME`, `TMPDIR`, `WORKSPACE`, `PATH`. | Có thể rỗng, sai hoặc bị caller thay. |
| Discovered path | `find`, file watcher, API filesystem. | Có thể đổi sau khi tìm thấy. |

**Không tự nâng mức tin cậy** chỉ vì một giá trị đến từ biến môi trường hoặc tên file trên disk. Tin cậy phải gắn với *ai có quyền kiểm soát nguồn*, không chỉ định dạng dữ liệu.

## 5. Định nghĩa rõ “nằm bên trong root”

Giả sử root được cấp quyền là:

```text
/srv/jobs
```

Một số candidates:

| Candidate | Thuộc root về mặt thành phần? | Ghi chú |
| --- | --- | --- |
| `/srv/jobs/task-42` | Có | Còn phải xét symlink, ownership, file type. |
| `/srv/jobs` | **Không được xóa** nếu chỉ cho xóa child. | Root bằng target. |
| `/srv/jobs-backup/task-42` | Không | Prefix string giống nhưng khác component. |
| `/srv/jobs/../secrets` | Không sau xử lý `..`. | Có thể thoát root. |
| `/srv/jobs/task-42/../task-43` | Có về lexical sau normalization. | Nhưng job policy có thể chỉ cho task-42. |
| `/srv/jobs/task-42/link/file` | Không kết luận từ text. | `link` có thể trỏ ra ngoài. |
| `task-42/cache` | Chưa đủ thông tin. | Phụ thuộc base directory được chốt. |

**Phạm vi filesystem** và **phạm vi nghiệp vụ** là hai lớp riêng: đường dẫn của task-43 có thể nằm trong `/srv/jobs` nhưng không thuộc job được phép thao tác.

## 6. Vì sao `startswith(root)` không đủ?

Mã giả dễ gặp:

```text
if candidate.startswith("/srv/jobs"):
    delete(candidate)
```

Nó cho phép:

```text
/srv/jobs-archive
/srv/jobs-old
/srv/jobs2
```

Lỗi là đang so **chuỗi**, không so **cấu trúc đường dẫn**.

### Cải thiện ở mức lexical

Cần phân tích root/candidate theo API path của OS, xác minh:

- Root và target được chuẩn hóa theo rules cùng platform.
- Root đúng là **ancestor theo thành phần**, không phải tiền tố ký tự.
- Target **khác root** nếu hành động chỉ được phép trong các child.
- Absolute/relative paths và drive/UNC được xử lý đúng.
- Không có đường đi qua symlink/reparse point ngoài policy.
- Target cuối không đổi giữa check/use nếu adversarial concurrency tồn tại.

So sánh lexical là bước cần nhưng chưa đủ để bảo vệ thao tác trên filesystem có link/race.

## 7. Chuẩn hóa lexical không tự truy cập filesystem

*Lexical normalization* xử lý các ký hiệu đường dẫn:

```text
root/a/./b        → root/a/b
root/a/../b       → root/b
```

Nó có thể thực hiện **không cần file tồn tại**. Nhưng kết quả chỉ là cấu trúc chuỗi path.

### Bẫy symlink

Giả sử:

```text
root/a → symlink tới /etc
root/a/../b
```

Việc filesystem thực tế xử lý từng thành phần với symlink có thể không tương đương một phép rút gọn `a/..` bằng chuỗi đơn giản.

**Đừng nhầm `normpath`, `GetFullPath`, `abspath` với bảo đảm đường dẫn thực đang ở trong root.**

## 8. Canonicalization và giới hạn

*Filesystem canonicalization* thường đi theo các thành phần đã tồn tại để giải quyết symlinks, xác định path thật hoặc inode/file ID tương ứng.

Ví dụ các API:

- Python `Path.resolve(strict=True)` hoặc `os.path.realpath` với semantics theo version.
- POSIX `realpath` utility khi có và behavior phù hợp.
- .NET/Windows APIs xử lý reparse point và final path từ handle.
- Java `Path.toRealPath` với link options được chỉ định.

### Nhưng chưa giải quyết

1. Nếu target **chưa tồn tại**, không phải API nào cũng canonicalize đến cuối.
2. Link có thể được thay **sau khi kiểm tra**.
3. Filesystem có bind mounts, junctions, hard links và mount points.
4. Case sensitivity/normalization khác giữa volumes.
5. Authorization còn gồm **job ID và action policy**.
6. Đã xác minh path nhưng một command khác có thể nhận và parse path khác.

**Canonicalization là công cụ để hiểu đối tượng, không phải authorization protocol hoàn chỉnh.**

## 9. `..` không chỉ xuất hiện ở đầu path

Một input:

```text
task-42/cache/../../task-99
```

có thể thoát khỏi root job dù **không bắt đầu** bằng `../`.

### Phương án mạnh hơn

Nếu một tham số **chỉ là job ID**, không cho phép nó chứa slash/backslash/dot components ngay từ đầu. Ví dụ cho phép:

```text
[a-zA-Z0-9_-]+
```

với độ dài và namespace được chốt.

Nếu input thật sự là **relative path nhiều thành phần**, dùng path parser, xử lý mọi `..` theo policy và kiểm tra resolved target dưới root. Đừng chỉ làm một regex “không bắt đầu bằng `..`”.

**Giảm mức tự do của input theo nhu cầu nghiệp vụ giúp giảm bề mặt tấn công.**

## 10. Đường dẫn tuyệt đối phải có chính sách riêng

Nếu API chỉ cho phép xóa file trong một workspace, không nên để client chỉ định một absolute path bất kỳ:

```text
/etc
/home/another-user
C:\Windows
\\server\share
```

### Thiết kế an toàn

- Client gửi **ID/relative name** thay vì raw absolute path.
- Server lấy root từ cấu hình tin cậy.
- Construct path bằng API, không ghép shell command text.
- Reject input là absolute path khi contract chỉ nhận relative.
- Kiểm tra component/ancestor và link policy.
- Không cho phép user chọn drive/share khác thông qua một chuỗi “tưởng là tương đối”.

Một system admin tool thực sự cần absolute path nên có allowlist/capability/approval phù hợp, không dùng cùng policy với routine cleanup.

## 11. Không bao giờ cho một giá trị rỗng đổi nghĩa root

Các tình huống:

```sh
target="$WORKSPACE/$JOB"
```

Nếu `WORKSPACE` hoặc `JOB` rỗng, target có thể thành `/`, đường dẫn gần root hoặc một đường dẫn vẫn tồn tại nhưng **quá rộng**.

### Kiểm tra trước khi xây path

```sh
: "${WORKSPACE:?WORKSPACE must be set}"
: "${JOB:?JOB must be set}"
```

Mẫu POSIX parameter expansion này giúp fail khi biến unset/empty, nhưng **không xác minh giá trị hợp lệ hoặc được phép**.

Tiếp tục validate `JOB` như một identifier, xác định `WORKSPACE` từ policy tin cậy, và từ chối target bằng root. Đừng coi “không rỗng” là đủ cho lệnh phá dữ liệu.

## 12. Symlink: tên nằm trong root, đối tượng có thể ở ngoài

Giả sử:

```text
/workspace/build/cache -> /home/operator/documents
```

Nếu một tool đi theo symlink trước khi thao tác recursive, hậu quả có thể nằm ở `/home/operator/documents`, dù tên link bắt đầu bằng `/workspace`.

### Đặt câu hỏi

- Target là symlink hay directory thật?
- Có symlink ở **một thành phần cha** không?
- Lệnh sẽ unlink link, đi theo link hay từ chối?
- Có trailing slash làm thay đổi cách resolve không?
- Tool có options như `-L`, `-H`, `-P` hoặc recursive semantics riêng?
- Có process khác thay link giữa check và delete không?

Không có một quy tắc symlink chung áp cho tất cả `rm`, `find`, PowerShell, Windows reparse points và API languages.

## 13. Không đánh đồng unlink symlink với xóa nội dung target

Trên nhiều Unix-like systems, xóa **chính symbolic link** khác với đi theo nó vào directory đích.

Ví dụ conceptual:

```text
link → /outside
unlink(link)            → bỏ directory entry "link"
recursive_delete(target) → xóa dữ liệu thực tại /outside
```

Điểm nguy hiểm là API/tool có thể resolve link và thực hiện recursive operation trên **đích**, hoặc path có link ở **parent** và phần cuối là real directory bên ngoài.

### Quy tắc

- Nêu rõ policy: có cho xóa symlink entry không, hay reject tất cả links?
- Phân biệt target symlink và ancestor symlink.
- Nếu cần recursive delete bên trong root, cân nhắc **không follow links**.
- Không dựa vào hành vi của một tool để suy cho tool khác.
- Với threat model cạnh tranh, cần API descriptor-relative thay vì chỉ kiểm trước bằng path string.

## 14. Hard link không giống symlink

Hard link là nhiều directory entries trỏ tới cùng inode/file object trên filesystem hỗ trợ. Nó không có chuỗi target như symlink.

### Tại sao vẫn cần xem?

- Một file có hard link khác ngoài root; xóa một entry có thể không phá object nếu entry khác còn tồn tại.
- Nếu app **ghi đè nội dung qua hard link**, nó có thể làm thay đổi nội dung nhìn thấy qua entry khác.
- Permission/ownership vẫn áp ở object level.
- Đếm link, loại filesystem, policy backup có thể cần xem.

**Chặn symlink không có nghĩa chặn mọi quan hệ cùng object với dữ liệu ngoài root.** Đối với vùng untrusted writable, cần kiểm soát quyền và thao tác hard link theo threat model.

## 15. Bind mount và mount point

Trên Linux/Unix, một thư mục có thể là **mount point** hoặc bind mount dẫn tới filesystem khác, vẫn hiện dưới prefix hợp lệ:

```text
/workspace/external-mounted-data
```

Một recursive deletion không nhất thiết biết “đây là dữ liệu ngoài workspace quản trị” nếu chỉ xét path prefix.

### Cần chính sách

- Có cho đi qua filesystem boundary không?
- Có cho xóa mount point hoặc dữ liệu gắn vào không?
- Có cần hạn chế theo device ID không?
- `find -xdev`/tùy chọn tương đương có ý nghĩa gì trên target?
- Network mount có semantics khác?
- Ai có quyền mount/thay mount trong namespace?
- Dữ liệu có backup/retention không?

**Resolved path vẫn ở dưới root nhưng storage thật có thể thuộc vùng quản trị khác.**

## 16. Windows drive, UNC và root khác Unix

Các dạng đường dẫn Windows:

```text
C:\Workspace\jobs\task-42
D:\Archive
\\fileserver\share\project
C:relative-to-drive-cwd
\relative-to-current-drive-root
```

Phân biệt `C:\path` với `C:path`: dạng thứ hai có tính tương đối theo working directory của drive trong Windows path semantics.

### Những điểm quan trọng

- So root và target phải tôn trọng **drive/volume** và path parser Windows.
- UNC share có identity và permission riêng.
- Một folder có thể là junction/symlink/reparse point.
- Case-insensitive không đồng nghĩa mọi filesystem đều cùng rules.
- `\\?\` extended-length paths và namespaces đặc biệt cần chính sách rõ.
- Không kết hợp path Windows bằng cách thay `\` thành `/` đơn giản rồi tự nhận đã chuẩn hóa.
- WSL paths (`/mnt/c/...`) và Win32 paths không có quan hệ 1:1 bảo đảm cho mọi tool.

Không port nguyên phép so sánh path POSIX sang PowerShell/CMD.

## 17. Windows junction và reparse point

Windows có các cơ chế reparse point, trong đó junction và symbolic links có thể chuyển quá trình truy cập đến target khác.

### Threat model

```text
C:\Workspace\jobs\task-42\cache
    → junction tới D:\CompanyData
```

Một thao tác recursive có thể tác động khác nhau tùy API, PowerShell version, filesystem provider và flags.

### Quy tắc

- Không giả định directory-looking entry là regular directory.
- Cần phát hiện/reject link-like entries nếu policy yêu cầu.
- Kiểm tra tất cả ancestor components có thể bị user đổi.
- Không dùng `-Force` như một phép “không follow junction”.
- Dùng API an toàn với handle/final path checks nếu cần chống kẻ tấn công đồng thời.
- Test trên đúng Windows build/PowerShell/filesystem version.

Không thực nghiệm hành vi recursive delete qua junction trên thư mục thật để đoán tool semantics.

## 18. Case sensitivity và Unicode normalization

Path comparison có thể bị ảnh hưởng bởi:

- Case-sensitive filesystem trên Linux.
- Case-insensitive volume theo cấu hình trên Windows/macOS.
- Case-sensitive directories hoặc mounted shares đặc biệt.
- Unicode normalization của filesystem.
- Alternate Data Streams và naming rules Windows.
- Unicode confusables trong tên hiển thị.

### Điều cần tránh

```text
lowercase(path).startswith(lowercase(root))
```

như một “hàm check an toàn chung”. Unicode case folding, separators và volume rules có thể khác.

**Hãy dùng API path/file identity của đúng platform** và xác định authorization dựa trên object thực khi yêu cầu cao. Đừng tự thay logic filesystem bằng string lowercasing.

## 19. Dấu `/`, `\`, trailing slash và leading hyphen

Một target có thể là:

```text
-name
folder with spaces
folder/
folder\name
```

Trên Unix, `-name` có thể được utility hiểu là option nếu không có `--` hoặc path prefix phù hợp. Trên Windows, backslash là separator chính; trong POSIX path thông thường, backslash có thể là ký tự tên file.

### Cẩn thận

- `--` là option terminator của nhiều GNU/BSD utilities, **không được tất cả công cụ bảo đảm hỗ trợ**.
- Dùng `./-name` khi command không có `--` và việc đưa path tương đối phù hợp.
- Dấu trailing slash có thể làm API resolve directory/symlink khác cách bạn nghĩ.
- Quote giữ một argument nguyên vẹn; nó không cấm root path hoặc traversal.
- Không đưa raw input vào command string qua `eval`, `sh -c`, `cmd /c` hoặc `Invoke-Expression`.

**Quoting, option parsing và path authorization là ba bước khác nhau.**

## 20. `rm -rf`: một công cụ đúng mục đích, không phải validator

Trên Unix-like, `rm -r`/`rm -rf` có thể xóa cây thư mục. Nếu input sai, tác dụng là mất dữ liệu. `-f` có thể khiến tình huống không tồn tại được bỏ qua, nhưng **không có nghĩa thao tác hợp lệ**.

### Checklist tối thiểu trước khi cân nhắc

- Root được phép lấy từ config trusted.
- Target không rỗng, không bằng root, không bằng `/`.
- Target là **đúng loại object** theo policy.
- Không follow symlink/junction/mount bất ngờ.
- Không vượt scope nghiệp vụ dù nằm dưới root.
- Có preview/backup/approval khi cần.
- Identity chạy job chỉ có quyền cần thiết.
- Có error handling, audit và recovery plan.
- Nếu đối tượng bị adversary sửa đồng thời, không dùng chỉ check-then-`rm`.

**Không nên copy một đoạn `rm -rf "$target"` vào script production rồi tin rằng quote giải quyết bảo mật.**

## 21. `rm -rf -- "$target"` có bảo vệ gì?

Trên nhiều GNU/BSD implementations:

```sh
rm -rf -- "$target"
```

- Quotes giúp giữ một argument.
- `--` thường kết thúc option parsing, hữu ích nếu target bắt đầu bằng `-`.

Nhưng nó **không**:

- Xác minh target dưới allowed root.
- Ngăn target trỏ nhầm root.
- Kiểm chứng owner/mount/symlink.
- Chống target thay giữa check và use.
- Cung cấp backup/rollback.
- Bảo đảm `rm` version cụ thể hỗ trợ `--` trên mọi hệ nhúng.

**Đừng đánh đồng argument safety với authorization.** Trong bài học, ví dụ này chỉ phân tích flags, không được thực thi trên dữ liệu thật.

## 22. `find -delete`: thứ tự traversal và link policy rất quan trọng

`find` có thể lọc object trước khi thao tác xóa, nhưng cách dùng:

```text
find ROOT ... -delete
```

có thể gặp các vấn đề:

- Quá rộng khi ROOT chọn sai.
- Nhầm loại file, pattern và precedence của `-o`, `-a`.
- Khác biệt option/behavior giữa implementations.
- Symlink/mount traversal policy.
- Đối tượng đổi giữa lúc enumerate và delete.
- File names có newline làm preview dạng text khó audit.
- Kết quả không còn đúng nếu có process khác tạo file cùng lúc.

### Hướng xử lý

- Dùng `find` ở **chế độ chỉ liệt kê** trước.
- Kiểm tra root và traversal policy của chính tool.
- Không dùng `-delete` trong giai đoạn xác minh.
- Không dựa chỉ trên danh sách xem trước như một transaction.
- Nếu cần xóa có kiểm soát với concurrent adversaries, chuyển sang API an toàn hơn.
- Không đưa `find` output qua `xargs rm` với word splitting tùy ý.

## 23. Di chuyển file cũng là thao tác bảo mật

`mv` hoặc `Move-Item` có thể trông vô hại hơn xóa, nhưng:

- File nguồn có thể biến mất khỏi nơi đang được sử dụng.
- Đích có thể bị overwrite hoặc thành file ở thư mục sai.
- Quyền/ACL/owner thay khi di chuyển qua volume hoặc copy.
- Relative path đích phụ thuộc cwd.
- Symlink/junction ở source hoặc destination có thể chuyển hướng.
- Một directory tree move có thể bao gồm file ngoài phạm vi dự kiến.
- Nếu move qua filesystem, tool có thể **copy rồi xóa nguồn**.
- Crash giữa chừng có thể để dữ liệu ở cả hai nơi hoặc mất tính nhất quán.

**Cần kiểm tra cả source scope lẫn destination scope**, không chỉ đường dẫn nguồn.

## 24. `rename` cùng filesystem và move khác volume

Trên nhiều filesystem hỗ trợ POSIX rename, đổi tên một directory entry trong cùng filesystem có thể có tính **atomic visibility** với những điều kiện nhất định.

Nhưng:

```text
source: /volume-A/jobs/task-42
target: /volume-B/archive/task-42
```

có thể không dùng một atomic rename duy nhất. Utility `mv` có thể fallback thành copy rồi remove ở một số tình huống.

### Những điều cần contract

- Có cho phép cross-device move không?
- Có cần giữ ACL/xattrs/owner/timestamps?
- Có cho overwrite target không?
- Khi copy thất bại giữa chừng, giữ source hay rollback?
- Khi source là symlink, copy link hay nội dung?
- Khi destination có link hoặc directory, path cuối chính xác là gì?
- Consumer có cần thấy trạng thái nhất quán ngay tức thì không?

**Không quảng bá `mv` như transaction an toàn cho mọi filesystem và mục tiêu.**

## 25. Không dùng target existence làm bằng chứng

Nếu một script thấy:

```text
archive/task-42 exists
```

và xóa source ngay, nó có thể xóa bản dữ liệu duy nhất nếu đích đang chứa bản copy **không đầy đủ** hoặc thuộc một phiên bản cũ.

### Trình tự logic cho move có xác minh

1. Xác định source và destination từ identifiers trusted.
2. Xác minh cả hai nằm đúng allowed roots.
3. Kiểm tra **đúng object/version** của source.
4. Kiểm tra destination conflict/overwrite policy.
5. Thực hiện copy/move theo cơ chế được chọn.
6. Verify hậu điều kiện: size/checksum/schema/manifest và permissions.
7. Chỉ xóa source sau khi contract về bản sao đã đạt (nếu là copy-then-delete).
8. Thu lỗi và trạng thái phục hồi khi gián đoạn.

Đây là **thiết kế cấp workflow**; không phải hướng dẫn tự viết một transaction từ `cp`, `cmp` và `rm` mà bỏ qua races.

## 26. Directory root phải được bảo vệ khỏi bị thay

Cho dù target đã được validate, nếu untrusted user có thể sửa **parent directory entry** của root hoặc đổi một ancestor thành symlink, phép kiểm tra có thể lỗi thời.

### Biện pháp

- Root được tạo/quản lý bởi trusted service/administrator.
- Parent directories không writable bởi untrusted actors.
- Service account tối thiểu quyền.
- Không dùng workspace root lấy trực tiếp từ request.
- Nếu có untrusted concurrent writers, dùng API thao tác tương đối với directory handle.
- Dùng version/object identity để phát hiện thay thế khi platform hỗ trợ.
- Log root identity vừa đủ để chẩn đoán; không dump path nhạy cảm ra log công khai.

**Trusted path string mà parent entries không đáng tin vẫn là một ranh giới yếu.**

## 27. File owner, ACL và service identity

Đường dẫn có thể hợp lệ nhưng process không được phép xóa. Điều này là **chính sách**, không phải lý do để tự tăng quyền.

### Hãy hỏi

- Job đang chạy dưới UID/GID nào trên Unix, token/identity nào trên Windows?
- Ai sở hữu directory cha?
- ACL có cho delete object/delete child không?
- Đường dẫn có mounted volume với permission đặc biệt không?
- File có immutable/readonly/system attributes không?
- Có background process giữ file handle không?
- Policy retention/compliance có cấm xóa dù permission cho phép không?

Không dùng `sudo`, `chmod -R 777`, `takeown` hoặc sửa ACL tràn lan chỉ để ép lệnh cleanup chạy thành công.

## 28. Preview và dry-run phải đọc được

Một phép preview tối thiểu nên nêu:

```text
operation = DELETE_CACHE
job_id = task-42
trusted_root = /srv/myapp/jobs
selected_target = /srv/myapp/jobs/task-42/cache
target_kind = directory
link_policy = reject symlink ancestors
expected_count / bytes = computed if feasible
apply_mode = false
```

### Những điểm thường thiếu

- Đường dẫn hiển thị có thể chứa control characters/newline làm log lẫn lộn.
- Preview chỉ là snapshot; dữ liệu có thể đổi khi apply.
- Preview không chứng minh permission/space/durability.
- Dry-run của từng utility có giới hạn và không nhất thiết tránh mọi side effect.
- Với hành động nguy hiểm, cần approval dựa trên **operation ID + object identity/version**, không phải một ảnh chụp màn hình tùy ý.

**Preview giúp con người review, nhưng không thay runtime authorization.**

## 29. Encoding và tên file khó hiển thị

Tên file có thể chứa:

- Spaces và tabs.
- Newline (ở nhiều Unix filesystems).
- Dấu quote và dấu `&`, `;`, `$`.
- Leading hyphen.
- Unicode và ký tự nhìn gần giống nhau.
- Các ký tự điều khiển terminal.
- Windows path components có rules riêng.

Nếu preview liệt kê “mỗi dòng một file”, newline bên trong filename có thể **đánh lừa số lượng và nội dung hiển thị**.

### Quy tắc

- Dùng structured manifest hoặc escape an toàn khi log.
- Không dùng `ls` output làm danh sách truyền cho lệnh xóa.
- Nếu cần binary-safe stream filenames, dùng toolchain NUL-delimited đã kiểm chứng hoặc API filesystem.
- Không bao giờ `eval` nội dung log/manifest để tái tạo command.
- Hiển thị và kiểm tra path thuộc namespace/volume cụ thể.

**Tên file là dữ liệu, không phải source code cho shell.**

## 30. Fail closed khi không xác minh được

Một số trạng thái cần từ chối ngay:

```text
root path không tồn tại / không thuộc trusted config
target trùng root
target nằm ngoài root
target là link/reparse point không được cho phép
ancestor có thể bị thay bởi untrusted actor
không xác định được file kind
destination đã tồn tại trái policy
source và destination không cùng namespace mong muốn
permission/volume identity không thể xác minh
preview không khớp apply object identity
```

### Thất bại rõ ràng

Một thông báo tốt:

```text
DENIED: target is outside allowed job workspace.
Requested job ID: task-42
Operation: delete-cache
No files were modified by this request.
```

Chỉ khẳng định “No files were modified” khi thực sự dừng **trước operation**. Nếu đã bắt đầu copy/delete và thất bại giữa chừng, phải báo trạng thái **partial/unknown** trung thực.

## 31. Python `pathlib`: kiểm tra cấu trúc đường dẫn trước khi làm gì khác

Đối với ứng dụng đã viết bằng Python, không cần tạo shell command bằng cách ghép path. `pathlib.Path` giúp làm rõ root, child và path components:

```python
from pathlib import Path

root = Path("/srv/jobs")
job_id = "task-42"

if not job_id or not all(
    c.isascii() and (c.isalnum() or c in "_-")
    for c in job_id
):
    raise ValueError("Invalid job ID")

candidate = root / job_id / "cache"
print("Candidate:", candidate)
```

### Điều ví dụ thực hiện

- Chỉ xây **một đối tượng path** và in giá trị.
- Không xóa/di chuyển file.
- Không nhận absolute path tùy ý từ user.
- Giới hạn job ID thành một thành phần với tập ký tự rõ.
- **Chưa** xác minh root, symlink, permissions hoặc đối tượng thật.

**Path construction là bước dữ liệu, không phải authorization cuối cùng.**

## 32. Python `Path.resolve` và `is_relative_to`

Trong một workspace được kiểm soát, ta có thể cần phân biệt:

```python
from pathlib import Path

trusted_root = Path("/srv/jobs")
target = Path("/srv/jobs/task-42/cache")

root_real = trusted_root.resolve(strict=True)
target_real = target.resolve(strict=True)

if target_real == root_real:
    raise ValueError("Refuse root itself")

if not target_real.is_relative_to(root_real):
    raise ValueError("Target resolves outside allowed root")
```

### Giới hạn quan trọng

- `is_relative_to` khả dụng từ Python 3.9; behavior là **so sánh thành phần path object**, không tự chống race.
- `resolve(strict=True)` yêu cầu path thực tồn tại, và thường đi theo symlinks.
- Sau kiểm tra, symlink/directory có thể bị thay.
- Đối với **symlink entry cần unlink**, resolving tới target làm đổi ngữ nghĩa: bạn phải xét chính entry, không tự thay operation thành xóa resolved target.
- Root/candidate phải thuộc cùng filesystem namespace mà operation sẽ dùng.
- Nếu target **chưa tồn tại**, phải kiểm parent có thể tạo trong một protocol thích hợp, không giả vờ `strict=True` đã chứng minh future object.

**Đây là ví dụ phân tích phạm vi, không phải một hàm xóa production race-free.**

## 33. Python: `relative_to` lexical không phải symlink-proof

Một phép kiểm tra:

```python
from pathlib import Path

root = Path("/srv/jobs")
target = Path("/srv/jobs/task-42/cache")

try:
    relative = target.relative_to(root)
    print("Relative path:", relative)
except ValueError:
    print("Not under lexical root")
```

`relative_to()` trong ví dụ không tự truy cập filesystem hoặc giải quyết symlink. Nếu `task-42` là link tới `/home/user`, một đường dẫn lexical dưới root có thể trỏ ra ngoài ở thời điểm filesystem lookup.

### Điều cần phân biệt

- `relative_to` trên raw paths: chủ yếu kiểm **cấu trúc lexical**.
- `resolve(strict=True)` trước khi kiểm: cố nhìn nơi các links đang dẫn tới.
- API thao tác **directory-handle-relative**: có thể cung cấp cơ chế mạnh hơn trước adversarial concurrent changes trên platform hỗ trợ.
- Authorization theo job ID/file ID: vẫn là một lớp khác.

Không viết `try: candidate.relative_to(root)` rồi cho phép recursive delete mọi trường hợp.

## 34. Python `os.path.commonpath` so với `commonprefix`

Một anti-pattern:

```python
import os

root = "/srv/jobs"
target = "/srv/jobs-backup"

# Sai khi dùng cho authorization:
print(os.path.commonprefix([root, target]))
```

`commonprefix` so theo **ký tự**, có thể trả `/srv/jobs`.

Một API tốt hơn về lexical path components:

```python
import os

root = os.path.abspath("/srv/jobs")
target = os.path.abspath("/srv/jobs-backup")

print(os.path.commonpath([root, target]) == root)
```

### Không coi đây là kết luận hoàn chỉnh

- `abspath`/`commonpath` không tự giải quyết symlinks.
- `commonpath` có thể báo lỗi với paths trên drives khác ở Windows.
- Case-sensitivity/path normalization có thể khác theo OS/volume.
- Cần chặn root equality và job-level authorization.
- Cần xử lý TOCTOU nếu có untrusted concurrent writers.

**`commonpath` sửa lỗi so tiền tố ký tự; nó không tự sửa mọi lỗi path traversal.**

## 35. Python: xem trước candidates bằng thư mục lab

Ví dụ này **tạo dữ liệu giả trong một TemporaryDirectory**, nhưng không gọi `unlink`, `rmtree` hoặc `move` lên các candidates:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="scope-lab-") as temporary:
    allowed = Path(temporary, "jobs")
    allowed.mkdir()

    valid = allowed / "task-42"
    valid.mkdir()

    sibling = Path(temporary, "jobs-backup")
    sibling.mkdir()

    real_root = allowed.resolve(strict=True)

    for candidate in (valid, sibling, allowed):
        real = candidate.resolve(strict=True)
        within = real != real_root and real.is_relative_to(real_root)

        print({
            "candidate": str(candidate),
            "within_child_scope": within,
        })
```

### Kỳ vọng

- `task-42`: `True`.
- `jobs-backup`: `False`.
- Root `jobs` tự nó: `False`.

Dùng temp context để giới hạn lab; lúc kết thúc, Python có thể **dọn toàn bộ directory tạm mà lab vừa tạo**. Không chuyển `allowed` thành đường dẫn production hoặc thêm lệnh recursive delete từ ví dụ này.

## 36. Python: nếu path chưa tồn tại thì kiểm cái gì?

Trong quy trình move hoặc tạo output, destination có thể **chưa tồn tại**, nên `target.resolve(strict=True)` sẽ lỗi.

Một cách nghĩ:

1. Chốt trusted destination root, xác minh nó đang tồn tại và đúng identity.
2. Parse relative path, cấm absolute path và `..` theo contract.
3. Xác minh các **parent directory thực** đã có hoặc tạo chúng bằng cơ chế an toàn.
4. Kiểm tra link/reparse policy ở từng component.
5. Dùng create-exclusive/rename/transaction API tùy operation.
6. Kiểm tra xem destination có bị process khác tạo trước không.
7. Xử lý conflict thay vì overwrite mù quáng.
8. Kiểm hậu điều kiện.

**Không dùng `resolve(strict=False)` một mình rồi xem future path là đã được authorization.** Khi path chưa tồn tại, API không thể xác minh một đối tượng chưa có.

## 37. Python: `shutil.move` không phải atomic rename phổ quát

Python có:

```python
import shutil

# Không chạy với dữ liệu thật trong lab:
# shutil.move(source, destination)
```

Tùy source, destination, filesystem và platform, `shutil.move` có thể dùng `os.rename` hoặc fallback sang copy rồi xóa.

### Cần tự quyết định

- Có cho phép cross-filesystem move?
- Có cần giữ metadata và ACL?
- Destination tồn tại thì xử lý thế nào?
- Source/destination là symlink/dir/file gì?
- Có phải operation **atomic** không?
- Nếu copy fail, dữ liệu nào còn nguyên?
- Có cần checksum/manifest và recovery không?

Khi yêu cầu move là transaction nhiều bước, hãy thiết kế workflow riêng thay vì giả định `shutil.move` đã xử lý mọi failure mode.

## 38. Python: tránh xóa recursive chỉ dựa vào `resolve`

Python có:

```python
from pathlib import Path
import shutil

# Không đưa các lệnh sau vào production nếu thiếu guard:
# shutil.rmtree(target)
# target.unlink()
```

### Rủi ro khác nhau

- `unlink` thường xóa một directory entry (file hoặc symlink tùy platform), không xóa recursive tree của regular directory.
- `rmtree` duyệt/xóa cây; nhiều ranh giới hơn.
- Một số Python builds hỗ trợ `shutil.rmtree` implementation chống symlink attack tốt hơn trên platform có FD APIs. Có thể xem attribute `shutil.rmtree.avoids_symlink_attacks` nếu cần, nhưng nó không chứng minh **path root đã được ủy quyền**.
- `rmtree` vẫn có thể gây mất dữ liệu nếu caller truyền sai target.
- Cấu trúc có symlink/junction trên Windows cần đối chiếu Python/platform version.

**Không coi việc sử dụng API ngôn ngữ tự động giải quyết authorization.** Cần policy và tests như khi dùng CLI.

## 39. POSIX/Bash: quote và arguments không thay phạm vi

Đoạn shell:

```sh
printf 'Candidate: <%s>\n' "$candidate"
```

dùng `"$candidate"` để tránh word splitting và pathname globbing của **shell hiện tại**.

Nếu viết:

```sh
some_tool "$candidate"
```

cần bảo đảm:

- Tool không nhận `candidate` làm option.
- Command đã được chọn đúng từ PATH.
- Giá trị path thuộc allowed root.
- Tool xử lý symlinks theo policy.
- Tool có semantics phù hợp với hành động.
- File object không bị đổi giữa các bước.

**Quoting là điều kiện cần cho argument safety, không phải xác minh phạm vi.**

## 40. POSIX shell: chặn identifier tùy tiện ngay ở đầu

Một ví dụ kiểm **ID nghiệp vụ**, không chạm filesystem:

```sh
#!/bin/sh
set -u

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s JOB_ID\n' "$0" >&2
    exit 2
fi

job_id=$1

case $job_id in
    '' | *[!A-Za-z0-9_-]*)
        printf 'Invalid job ID\n' >&2
        exit 2
        ;;
esac

printf 'Accepted job ID: %s\n' "$job_id"
```

### Ý nghĩa

- Cấm separators, whitespace, quotes và dấu `.` trong ID.
- Tránh `..` ngay từ nguồn bằng contract đơn giản hơn.
- Không cần `eval` hoặc regex tool ngoài.
- Không chấp nhận raw path thay vì ID.

### Giới hạn

- `case` character ranges có thể phụ thuộc locale; nếu yêu cầu ASCII nghiêm ngặt, cần pin/test locale và encoding.
- Một ID hợp lệ không có nghĩa caller **được phép thao tác job ID đó**.
- Cần namespace/authorization check của server.
- Không xóa hoặc di chuyển tệp trong lab này.

## 41. POSIX shell: đường dẫn thật cần API phù hợp

Người viết thường dùng:

```sh
cd "$candidate" && pwd -P
```

để tìm physical directory path. Điều này có thể hữu ích trong một số trường hợp **candidate là directory đang tồn tại**.

### Nhưng không phải hàm validate xóa

- `cd` thay cwd nếu không được bọc trong subshell.
- `pwd -P` xem physical directory theo shell/OS, không xác minh file path cuối là symlink gì.
- Candidate có thể chưa tồn tại.
- Shell path resolution khác giữa implementations.
- Cwd/dir có thể bị đổi bởi tác nhân khác.
- Nếu path có data không tin cậy, phải phân biệt nó có phải allowed ID.
- Không có race-free guarantee.

Nếu cần xem path directory vì mục đích debug, dùng subshell:

```sh
if physical=$(cd "$candidate" 2>/dev/null && pwd -P); then
    printf '%s\n' "$physical"
else
    printf 'Directory could not be resolved\n' >&2
fi
```

Dù lệnh trên không xóa gì, **kết quả chỉ là thông tin tại thời điểm quan sát**.

## 42. Bash arrays giúp giữ ranh giới arguments

Trong Bash, một danh sách filenames có spaces có thể được giữ bằng array:

```bash
candidates=(
  "task-42/cache"
  "task-43/cache files"
)

for relative in "${candidates[@]}"; do
    printf 'Candidate: <%s>\n' "$relative"
done
```

### Nhưng chưa là kiểm tra bảo mật

- Array giữ mỗi entry nguyên vẹn, không kiểm scope.
- Không loại `../` nếu user nhập vào.
- Không xác minh symlink/mount.
- Không kiểm job ownership.
- Không được tự chuyển thành các arguments cho `rm -rf`.
- Bash array không có trong POSIX sh baseline.

**Dùng cấu trúc dữ liệu giữ ranh giới là bước cần, không thay policy cho hành động.**

## 43. Không parse `ls` hoặc `find` theo dòng rồi xóa

Một pattern không an toàn khi filenames tùy ý:

```sh
for file in $(find "$root" -type f); do
    printf '%s\n' "$file"
done
```

Shell command substitution, word splitting và pathname expansion có thể:

- Chia một tên file có space thành nhiều words.
- Làm sai tên có newline/tab.
- Mở rộng glob characters trong dữ liệu.
- Bỏ trailing newlines.
- Trộn lỗi vào output nếu không kiểm stream.

### Hướng tốt hơn

- `find -exec` khi semantics phù hợp.
- NUL-delimited producer/consumer khi cả hai hỗ trợ.
- Filesystem API giữ file name như object/string, không qua line protocol.
- Không tự chuyển danh sách preview thành command source.
- Với recursive delete, hạn chế traversal theo root và link policy từ đầu.

**Một preview không chính xác có thể khiến con người duyệt sai danh sách.**

## 44. `find` với symbol links: hiểu `-P`, `-H`, `-L`

Nhiều implementations của `find` có chế độ duyệt:

- `-P`: không đi theo symbolic links theo chính sách của tool.
- `-H`: khác biệt cho link được liệt kê ở command line trong một số trường hợp.
- `-L`: đi theo symbolic links trong traversal.

### Cảnh báo

- Các options có quy tắc vị trí/order riêng.
- Symlink parent có thể đã bị shell/OS resolve trước.
- Mounted filesystems có quy tắc traversal khác.
- `-xdev`/`-mount` giúp giới hạn filesystem theo tool nhưng không là authorization chính thức.
- Không nên ghép `find` với `-delete` chỉ vì danh sách preview trông đúng.
- Với untrusted concurrent writers, traversal theo tên có thể bị race.

Đọc manual của **đúng find implementation** và thử trên lab, không tin một snippet copy chung mọi hệ.

## 45. PowerShell: kiểm tra lexical bằng .NET Path API

Trên PowerShell 7+ / .NET hỗ trợ `[IO.Path]::GetRelativePath`, có thể dùng để **sàng lọc lexical**:

```powershell
$root = 'C:\Workspace\jobs'
$candidate = 'C:\Workspace\jobs-old'

$rootFull = [IO.Path]::GetFullPath($root)
$targetFull = [IO.Path]::GetFullPath($candidate)

try {
    $relative = [IO.Path]::GetRelativePath($rootFull, $targetFull)
}
catch {
    throw 'Could not compare paths in the current platform context'
}

$sep = [IO.Path]::DirectorySeparatorChar
$alt = [IO.Path]::AltDirectorySeparatorChar

$isRoot = ($relative -eq '.')
$isOutside = (
    [IO.Path]::IsPathRooted($relative) -or
    $relative -eq '..' -or
    $relative.StartsWith("..$sep") -or
    $relative.StartsWith("..$alt")
)

Write-Output "IsRoot=$isRoot; LexicallyOutside=$isOutside"
```

### Điều mẫu này **không** làm

- Không xóa, không di chuyển.
- Không truy cập filesystem để phát hiện junction/symlink.
- Không chứng minh volume path canonical dưới Windows namespaces khác nhau.
- Không chứng minh user có quyền trên target.
- Không bảo đảm an toàn nếu path được đổi sau đó.

Mẫu nhằm **chứng minh lỗi so prefix**, không phải cung cấp validator xóa production hoàn chỉnh.

## 46. PowerShell: `Resolve-Path` có ích nhưng có giới hạn

Trong PowerShell:

```powershell
$resolved = Resolve-Path -LiteralPath $candidate -ErrorAction Stop
Write-Output $resolved.Path
```

Nó hữu ích khi path tồn tại và provider có thể resolve theo semantics của nó.

### Không nhầm

- `-LiteralPath` không thực hiện wildcard expansion như `-Path`.
- Resolved text không tự là **final object identity** trên filesystem khi có junction/reparse points.
- Khi target chưa tồn tại, `Resolve-Path` có thể thất bại; phải kiểm parent và creation policy.
- Provider `Registry:` hoặc `Cert:` khác filesystem; deletion API có semantics riêng.
- Một path được resolve có thể bị thay ngay sau check.
- `$PSVersionTable`/PowerShell edition ảnh hưởng API details.
- Nếu cần bảo vệ dữ liệu quan trọng trên NTFS, xem reparse point và handle-based APIs.

**`Resolve-Path` là một công cụ chẩn đoán và normalize, không phải phép cấp quyền thao tác.**

## 47. PowerShell: `-LiteralPath` không bảo đảm authorization

So sánh:

```powershell
Get-Item -Path $candidate
Get-Item -LiteralPath $candidate
```

Nếu path chứa wildcard characters (`*`, `?`, `[ ]` theo provider), `-Path` có thể mở rộng pattern và trả nhiều items.

`-LiteralPath` hữu ích để giữ nguyên giá trị path **như dữ liệu**, nhưng:

- Một literal path vẫn có thể ở ngoài root.
- Nó có thể chứa junction/symlink.
- Nếu literal là root system, operation vẫn nguy hiểm.
- `-Recurse` có hậu quả khác theo cmdlet/provider/version.
- `-Force` không thay policy hoặc bảo vệ khỏi races.

**Chọn `-LiteralPath` là đúng về ranh giới dữ liệu, nhưng còn cần scope/type/link/identity guards.**

## 48. PowerShell: xem trước không xóa

Một ví dụ **chỉ quan sát** trong đường dẫn do operator kiểm soát:

```powershell
$root = 'C:\Workspace\jobs'

try {
    $item = Get-Item -LiteralPath $root -ErrorAction Stop

    [pscustomobject]@{
        FullName    = $item.FullName
        IsDirectory = $item.PSIsContainer
        Attributes  = $item.Attributes.ToString()
        LinkType    = $item.LinkType
    }
}
catch {
    Write-Error "Cannot inspect configured root: $_"
}
```

### Ý nghĩa

- Không gọi `Remove-Item` hoặc `Move-Item`.
- Metadata giúp phát hiện loại item và một số link-like attributes.
- `LinkType` có thể không sẵn/đầy đủ như nhau trên mọi provider/version.
- Root là hard-coded example, không phải path cần tạo.
- Với dữ liệu sản xuất, phải kiểm tra **các ancestor và target** chứ không chỉ một item.
- Nếu directory không tồn tại, script report lỗi; đừng tự tạo root sai.

**Không đặt `Remove-Item -Recurse -Force` vào nhánh `catch` khi kiểm tra thất bại.**

## 49. PowerShell `Remove-Item`: thao tác recursive phải là bước cuối

Các mẫu thường thấy:

```powershell
# Chỉ minh họa cú pháp, KHÔNG THỰC THI trên path thật:
# Remove-Item -LiteralPath $target -Recurse -Force
```

### Các câu hỏi trước khi dùng

- `$target` có là đúng một đối tượng đã được authorization không?
- Tại sao phải `-Recurse`?
- Có links/reparse points trong cây không?
- Nếu `-Force`, file readonly/hidden/system sẽ bị ảnh hưởng thế nào?
- Có đang thao tác trên filesystem provider không?
- Có dữ liệu đang mở bởi process khác?
- Hai job có thể chạy song song không?
- Có backup/retention và audit không?
- Nếu cmdlet ghi **non-terminating error**, caller có hiểu success giả không?

Khi code thực sự cần fail khi lỗi, PowerShell có `-ErrorAction Stop` cho nhiều cmdlets. Điều đó làm lỗi dễ bắt hơn, **không làm thao tác xóa an toàn về phạm vi**.

## 50. PowerShell `Move-Item`: nguồn và đích đều cần kiểm

Ví dụ minh họa dạng comment:

```powershell
# Không chạy trước khi hoàn tất guard:
# Move-Item -LiteralPath $source -Destination $destination
```

### Cần xác định

- Source thực sự thuộc allowed source root.
- Destination thực sự thuộc allowed destination root.
- Không move root itself.
- Target destination không tồn tại hoặc overwrite theo policy.
- Move có làm biến đổi ACL/owner/attributes trên cross-volume không.
- Reparse points và links có được xử lý đúng không.
- Cmdlet đang dùng phiên bản/PSProvider nào.
- Khi move fail giữa chừng, bản nào còn nguyên.

**PowerShell cmdlet không thay nhu cầu thiết kế transaction/recovery cho workflow di chuyển dữ liệu.**

## 51. CMD: `%VAR%` và delayed expansion là rủi ro bổ sung

Batch script có thể viết:

```bat
set "ROOT=C:\Workspace\jobs"
set "JOB=task-42"
set "TARGET=%ROOT%\%JOB%"
```

Nhưng một job ID không tin cậy chứa `%`, `!`, `"`, `&`, `|`, `^` hoặc dấu ngoặc có thể làm thay đổi parsing khi được đưa thành **batch source**, nhất là qua `call` hoặc `cmd /c`.

### Cách nghĩ an toàn

- Đừng dùng CMD source string động cho thao tác xóa.
- Nhận **job ID với allowlist** hoặc dùng process API truyền args.
- Giữ path root từ config tin cậy.
- Không chạy `del`/`rmdir` từ input chưa kiểm đúng scope.
- Nếu dữ liệu phức tạp, chuyển sang PowerShell/.NET hoặc runtime library có API path.
- Không chỉ dùng `if exist` làm guard: vẫn có races và links.

**Giới hạn của CMD khiến việc xây một validator path production an toàn từ batch text thuần rất khó.**

## 52. `rmdir` trong CMD và `Remove-Item` trong PowerShell không đồng nghĩa

CMD có các lệnh như:

```text
rmdir /s
del
move
```

PowerShell có:

```text
Remove-Item -Recurse
Move-Item
```

Chúng khác nhau về parser, quoting, options, provider, error handling và filesystem semantics.

### Không thể chuyển máy móc

- Dấu nháy quote cho CMD không phải escape syntax PowerShell.
- `del` trong PowerShell có thể là alias khác `del` của CMD.
- Recursive handling với junctions/reparse points phụ thuộc implementation/version.
- Exit code trong CMD khác exception/non-terminating errors của PowerShell.
- Wildcards có thể mở rộng ở những tầng khác nhau.
- Directory/readonly behaviors khác.

Khi port script, kiểm tra **ngữ nghĩa thao tác** chứ không chỉ tên lệnh tương đương.

## 53. Không dùng wildcard cho một target đã định danh

Một code path định xóa đúng một cache của job có thể bị biến thành:

```text
root/task-*
```

Nếu command nhận wildcard, có thể match nhiều jobs ngoài phạm vi được cấp quyền.

### Hướng đúng

- Client cung cấp exact job ID.
- Server map ID → exact directory.
- Dùng API literal path khi có.
- Nếu thật sự cần xóa một tập hợp, định nghĩa selection query/manifest riêng.
- Preview từng object ID và đếm số lượng.
- Kiểm tra authorization **cho từng item**, không chỉ một prefix chung.
- Đừng cho wildcard được suy từ username hoặc git branch chưa validate.

**Một string có dấu `*` không còn là một exact target nếu tool/parser có globbing.**

## 54. Thao tác cùng filesystem chưa chắc được phép

Một relative target:

```text
/srv/jobs/task-42/cache
```

có thể nằm trong root về path nhưng là:

- Directory của task khác do symlink/permission.
- Volume mount của hệ khác.
- Thư mục output đang được một process khác sử dụng.
- Một directory được đặt legal hold/retention.
- Một artifact đang được object store/backup tham chiếu.

### Phạm vi nghiệp vụ

Ngoài root path, cần:

- Job ownership.
- State/version của task.
- Object type và provenance.
- Retention policy.
- Concurrency policy.
- Approval threshold.
- Access controls của account và service.

**Authorization đúng nghiệp vụ có thể từ chối một path về mặt filesystem đang ở trong root.**

## 55. TOCTOU: check thành công nhưng object thay

Một sơ đồ điển hình:

```text
Process A: kiểm tra /workspace/job/cache là directory bình thường
Process B: đổi cache hoặc parent thành symlink/junction
Process A: thao tác trên path string cũ
```

Nếu API của A thực hiện lookup mới theo path, nó có thể tác động **đối tượng khác** so với lúc kiểm.

### Rút ra

- `realpath`, `Resolve-Path`, `test -d`, `Get-Item` là quan sát một thời điểm.
- Lock advisory chỉ có ích nếu **mọi writer** tuân thủ.
- File descriptors/handles giữ đối tượng đã mở, giúp giảm phụ thuộc lookup path mới.
- Cần cấu trúc directory có ownership rõ, không cho untrusted actor đổi ancestors.
- Các operation nhiều bước vẫn cần transaction/protocol và error handling.

**Khi có đối thủ chủ động đổi filesystem đồng thời, không nên tuyên bố an toàn chỉ với một validator path text.**

## 56. Descriptor-relative APIs trên POSIX

Hệ điều hành có thể cung cấp APIs như:

```text
openat(...)
unlinkat(...)
renameat(...)
```

và trên Linux một số cơ chế mở path như `openat2` với resolution restrictions tùy kernel/API.

### Ý tưởng

Thay vì:

```text
check absolute path
later delete same string
```

một ứng dụng có thể:

1. Mở **trusted directory** và giữ file descriptor.
2. Resolve child components tương đối với descriptor.
3. Dùng flags hạn chế follow symlinks/mount traversal nếu có và phù hợp.
4. Kiểm file identity/type ngay trên descriptor.
5. Thực hiện unlink/rename tương đối với directory handles.
6. Kiểm status và cập nhật metadata/audit.

### Giới hạn

- `openat2` là Linux-specific và có yêu cầu kernel/version; không phải POSIX API chung.
- Các flags `O_NOFOLLOW`, `AT_SYMLINK_NOFOLLOW`, `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT` có phạm vi/semantics riêng.
- Một descriptor cho parent không tự chứng minh toàn bộ recursive tree an toàn.
- API cần xử lý permissions, filesystem races, mount behavior và hard links.
- Không nên tự viết một “secure delete” native library chưa được kiểm thử chỉ từ ví dụ khái niệm.

**Đây là hướng kiến trúc chống TOCTOU, không phải một câu lệnh shell thay thế trực tiếp.**

## 57. Windows: handle-based và final-path inspection

Với Windows NTFS/reparse points, các Win32 APIs có thể mở handle tới file/directory, kiểm attributes/object identity và lấy final path theo handle tùy cách mở và permissions.

### Vì sao quan trọng?

- Một chuỗi path có thể đi qua junction/reparse point.
- Một resolved path text có thể lỗi thời.
- Volume identity có thể quan trọng hơn so tiền tố drive letter.
- File may be reopened through different path aliases.
- Một handle giữ reference tới object, trong khi path name có thể bị đổi.

### Hướng lựa chọn

- Dùng library/SDK tin cậy hỗ trợ path traversal constraints.
- Kiểm `FILE_FLAG_OPEN_REPARSE_POINT`, final-path và delete/rename handle semantics theo tài liệu và target.
- Tránh tự xây native interop nếu nhóm không có năng lực review.
- Hạn chế quyền user/service trong workspace.
- Không dùng `Resolve-Path` như thay thế hoàn toàn cho OS-level object identity check.

**Không có một đường dẫn text duy nhất thể hiện mọi khía cạnh identity trên Windows.**

## 58. Khóa và concurrency: không xem check-then-delete là transaction

Hai process có thể cùng muốn move/delete task:

```text
A: path hợp lệ, chưa có archive
B: path hợp lệ, chưa có archive
A: bắt đầu move
B: bắt đầu delete
```

Dù cả hai check scope đúng, workflow có thể hỏng về trạng thái.

### Cách xử lý

- Khóa theo job ID/object ID trong một storage có semantics phù hợp.
- Dùng database transaction/unique constraint/lease khi workflow có metadata.
- Kiểm object version trước commit.
- Với same-host process có file lock, nhớ đó có thể là **advisory**, cần tất cả participants tuân thủ.
- Với nhiều hosts, không giả định local file lock đủ.
- Sau timeout, đối soát trạng thái trước retry.
- Không dùng PID text hoặc lock-file existence như primitive đồng bộ duy nhất.

**Path validation và concurrency control là hai cơ chế bổ sung cho nhau.**

## 59. Move qua filesystem: copy rồi xóa cần state machine

Một cách tiếp cận conceptual:

```mermaid
flowchart TD
    A["Source + destination được authorize"] --> B["Check conflict / free space / policy"]
    B --> C["Copy vào temp đích cùng vùng được phép"]
    C --> D{"Checksum/schema/metadata đúng?"}
    D -->|Không| E["Giữ source\nbáo partial, cleanup temp theo policy"]
    D -->|Có| F["Publish đích theo commit protocol"]
    F --> G{"Đích mới được xác minh?"}
    G -->|Không| H["Dừng và đối soát; chưa xóa source"]
    G -->|Có| I["Mark committed / bảo đảm source version"]
    I --> J["Xóa source khi policy và identity vẫn hợp lệ"]
    J --> K["Audit kết quả và recovery state"]
```

### Điều sơ đồ không bảo đảm

- “Copy” không tự atomic.
- Checksums không thay authorization.
- ACL/owner/xattrs có thể không được bảo toàn.
- Publish đích cần policy collision/atomicity riêng.
- Source có thể bị chỉnh sau checksum.
- Crash có thể tạo trạng thái partial cần đối soát.
- Nếu có object store/database, dùng transaction/versioned API thay vì giả lập bằng CLI.

**Không xóa source chỉ vì path đích tồn tại hoặc vì lệnh copy trả 0.**

## 60. Backup và rollback phải có trước hành động mạnh

Một job dọn dẹp nên xác định:

- Dữ liệu này có thực sự tái tạo được không?
- Có retention/backup nào phù hợp không?
- Thời gian khôi phục chấp nhận được?
- Restore có giữ permissions/ownership không?
- Snapshot có nhất quán khi service đang ghi không?
- Có phải giữ audit/approval trước khi xóa không?
- Có cần “quarantine” trước khi xóa vĩnh viễn?

### Quarantine/soft-delete

Thay vì xóa ngay, một số workflow di chuyển artifact vào một vùng cách ly được quản trị rồi dọn sau retention window.

**Nhưng quarantine cũng là một thao tác move**: phải xác minh source, destination, ACL, volume, symlinks, overwrite và concurrency. Đừng tuyên bố “chuyển vào trash thì luôn an toàn”.

## 61. Cơ chế xác nhận theo mức độ rủi ro

Không phải mọi thao tác cần người duyệt từng file. Có thể áp:

| Mức rủi ro | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Thấp | Xóa cache tạm có thể tái tạo trong workspace độc quyền. | Automated guard + logging. |
| Trung bình | Chuyển artifact giữa hai vùng có backup. | Manifest, checksum/version, retry/recovery. |
| Cao | Xóa nhiều dự án, source data, user documents. | Dry-run rõ, approval, backup, narrow privileges. |
| Rất cao | Xóa filesystem root/shared data hoặc thay system config. | Policy tách biệt, không dùng routine cleanup, review chuyên môn. |

Cần xét không chỉ độ lớn tree mà cả **khả năng phục hồi, quyền hạn và tác động nghiệp vụ**. Một file nhỏ chứa khóa khôi phục có thể quan trọng hơn hàng GB cache.

## 62. Audit log không được che lỗi thật

Một script:

```text
perform_delete
write_log_success
exit 0
```

có thể báo success sai nếu thao tác xóa thất bại nhưng logger thành công.

### Ghi status đúng

- Thu exit code/exception **ngay tại thao tác**.
- Ghi operation ID, account, job ID, root policy, object ID/version, scope decision.
- Không in toàn bộ secret/PII.
- Nếu thao tác partial, ghi `PARTIAL`/`UNKNOWN`, không `SUCCESS`.
- Kiểm hậu điều kiện theo hợp đồng.
- Nếu logger thất bại, chính sách phải nêu cách ưu tiên lỗi nghiệp vụ và lỗi audit.
- Tránh log path raw chứa control characters nếu không encode.

**Audit có giá trị khi phản ánh đúng trạng thái, không phải chỉ chứng minh lệnh đã được gọi.**

## 63. Lab 1 — So tiền tố chuỗi và thành phần path bằng Python

Lab chỉ tính toán chuỗi, **không đụng filesystem**:

```python
import os

root = "/srv/jobs"
samples = [
    "/srv/jobs/task-42",
    "/srv/jobs-archive",
    "/srv/jobs/../secrets",
    "/srv/jobs",
]

for raw in samples:
    normalized_root = os.path.normpath(root)
    normalized_target = os.path.normpath(raw)

    prefix_test = normalized_target.startswith(normalized_root)

    try:
        ancestor_test = (
            os.path.commonpath([normalized_root, normalized_target])
            == normalized_root
        )
    except ValueError:
        ancestor_test = False

    child_only = ancestor_test and normalized_target != normalized_root

    print({
        "input": raw,
        "prefix_only": prefix_test,
        "lexical_child": child_only,
    })
```

### Kỳ vọng

- `/srv/jobs/task-42` là child ở mức lexical.
- `/srv/jobs-archive` bị cách so thành phần loại bỏ.
- `/srv/jobs/../secrets` sau normalization không thuộc root.
- `/srv/jobs` không được chấp nhận nếu policy chỉ cho phép xóa child.

**Không dùng mã này làm hàm xóa production.** Ví dụ không kiểm symlink, mount, object identity, quyền, TOCTOU hoặc khác biệt Windows path. Mục tiêu là chứng minh **so tiền tố ký tự sai ngay cả trước khi xét filesystem**.

## 64. Lab 2 — Xây target từ ID, không nhận raw path

Một công cụ chỉ được phép thao tác cache của job do người dùng sở hữu. Đầu vào hợp lệ:

```text
task-42
feature_A
build_123
```

Đầu vào phải từ chối:

```text
../task-99
/var/log
task-42/../../home
C:\Windows
.
..
(empty string)
```

### Python mô phỏng validation

```python
import re

def valid_job_id(raw):
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", raw))

examples = [
    "task-42",
    "feature_A",
    "../task-99",
    "/var/log",
    "task-42/../../home",
    "C:\\Windows",
    ".",
    "..",
    "",
]

for item in examples:
    print(repr(item), valid_job_id(item))
```

### Bài học

- Đây là **validation của một identifier**, không phải sanitizer path tổng quát.
- ID hợp lệ vẫn phải được **authorization** theo user/tenant/job.
- Nếu hệ thống cho phép IDs chứa Unicode, phải có contract và Unicode security policy khác.
- Không tạo/xóa file trong ví dụ.

Giảm quyền tự do của input là cách thiết kế tốt hơn cố escape mọi path từ user.

## 65. Lab 3 — Symlink cho thấy lexical scope có thể sai

Lab Python sau tạo một workspace tạm và một link thử **chỉ khi platform cho phép tạo symlink**. Nó không dùng `shutil.rmtree` hoặc gọi lệnh xóa lên candidate:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="scope-links-") as tmp:
    base = Path(tmp)
    root = base / "jobs"
    outside = base / "outside"

    root.mkdir()
    outside.mkdir()

    link = root / "external"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        print("Symlink feature unavailable in this lab:", exc)
    else:
        lexical_inside = link.parent == root
        resolved = link.resolve(strict=True)
        physical_inside = (
            resolved != root.resolve(strict=True)
            and resolved.is_relative_to(root.resolve(strict=True))
        )

        print("Lexically inside:", lexical_inside)
        print("Resolves inside:", physical_inside)
        print("Link target:", resolved)
```

### Kết quả mong đợi

- Link entry nằm lexical trong `jobs`.
- Resolved target là `outside`, không nằm trong jobs root.
- Không xóa link hoặc nội dung đích bằng lệnh riêng; temp context dọn đúng **thư mục lab do nó tạo** khi kết thúc.

### Giới hạn

- Windows có thể cần quyền/tùy chọn developer mode để tạo symbolic links.
- Một số filesystem không hỗ trợ symlink.
- Trong môi trường có người khác sửa lab đồng thời, kết quả resolve chỉ là snapshot.
- Không đem cách dọn `TemporaryDirectory` áp vào một path root bất kỳ.

## 66. Lab 4 — Chặn chính allowed root

Giả sử policy chỉ cho phép **child** của workspace:

```python
from pathlib import PurePosixPath

root = PurePosixPath("/srv/jobs")
targets = [
    PurePosixPath("/srv/jobs"),
    PurePosixPath("/srv/jobs/task-42"),
]

for target in targets:
    try:
        relative = target.relative_to(root)
    except ValueError:
        allowed = False
    else:
        allowed = relative != PurePosixPath(".")

    print(target, "lexical child:", allowed)
```

### Câu hỏi

Vì sao phải có điều kiện `target != root` thay vì chỉ `target.relative_to(root)` thành công?

**Đáp án:** Vì root **tự nó cũng relative được với chính root**, nhưng routine cleanup chỉ được xóa child; không có guard equality có thể cho phép xóa toàn bộ workspace. `PurePosixPath` không truy cập filesystem, nên ví dụ vẫn chưa kiểm symlink hay quyền.

## 67. Lab 5 — PowerShell preview không xóa

Với PowerShell 7+ trên Windows hoặc phiên có .NET API phù hợp, kiểm hai paths *về mặt lexical*:

```powershell
$root = 'C:\Workspace\jobs'
$candidates = @(
    'C:\Workspace\jobs\task-42',
    'C:\Workspace\jobs-backup',
    'C:\Workspace\jobs'
)

$rootFull = [IO.Path]::GetFullPath($root)

foreach ($candidate in $candidates) {
    $full = [IO.Path]::GetFullPath($candidate)
    $rel  = [IO.Path]::GetRelativePath($rootFull, $full)

    $sep = [IO.Path]::DirectorySeparatorChar
    $alt = [IO.Path]::AltDirectorySeparatorChar

    $outside = (
        [IO.Path]::IsPathRooted($rel) -or
        $rel -eq '..' -or
        $rel.StartsWith("..$sep") -or
        $rel.StartsWith("..$alt")
    )

    $child = -not $outside -and $rel -ne '.'

    Write-Output "Candidate=$candidate; LexicalChild=$child"
}
```

### Không kết luận quá mức

- Mã không xóa/di chuyển file.
- Chạy trên platform có path semantics tương ứng, không dùng Linux PowerShell để kết luận về `C:\...`.
- `[IO.Path]::GetRelativePath` không tự resolve junctions/reparse points.
- Không dùng kết quả `$child` đơn độc để cấp phép `Remove-Item -Recurse`.
- Đối tượng có thể chưa tồn tại; phép thử không xét permissions.
- Nếu API không có trong .NET runtime, phải xử lý capability thiếu thay vì “giả định Windows mới”.

## 68. Lab 6 — Phân tích tác hại của move sai đích

Không thực thi command; phân tích workflow:

```text
Source root:
  /srv/jobs/task-42/outputs

Destination root:
  /srv/archive

User supplies:
  destination_relative = "../finance"
```

### Câu hỏi

1. Có được ghép destination root với relative string rồi gọi `mv` không?
2. Nếu source và destination khác filesystem, `mv` chắc là atomic rename?
3. Nếu archive path tồn tại, có đủ bằng chứng dữ liệu đã chuyển thành công?
4. Nếu copy thành công nhưng source đổi trong quá trình copy, phải làm gì?

**Đáp án:** (1) Không; phải validate relative components, root allowlist và nghiệp vụ. (2) Không; cross-device move có thể là copy+delete. (3) Không; cần version/checksum/schema và hậu điều kiện. (4) Cần đối soát object/version và policy concurrency; không xóa source dựa trên bản copy không thể xác minh.

## 69. Lab 7 — Nhận diện rủi ro symlink trong ancestor

Cho cây giả định:

```text
/safe/jobs/task-42/cache
/safe/jobs/task-42/logs
/safe/jobs/task-42/external -> /outside
```

Một process có ý định xóa:

```text
/safe/jobs/task-42/external/reports
```

### Hỏi

- Path string có bắt đầu bằng `/safe/jobs` không?
- `reports` có chắc thuộc filesystem root được ủy quyền không?
- Nếu `external` được thay sau một lần `realpath`, phép check còn giá trị không?
- Có nên chọn `rm -rf` chỉ vì path string đúng không?

**Đáp án:** (1) Có. (2) Không, ancestor là link ra ngoài. (3) Không bảo đảm vì TOCTOU. (4) Không. Nếu threat model cho phép người khác đổi tree, dùng quyền và API thao tác phù hợp, không check-then-delete bằng string.

## 70. Lab 8 — Thiết kế manifest preview

Một hành động dự kiến xóa ba cache directories. Thay vì in một chuỗi:

```text
rm -rf A B C
```

hãy thiết kế manifest:

| Thuộc tính | Ví dụ |
| --- | --- |
| Operation ID | `cleanup-2026-12-04-42` |
| Account/tenant | `team-alpha` |
| Operation | `DELETE_GENERATED_CACHE` |
| Root policy ID | `jobs-cache-v2` |
| Target IDs | `task-42`, `task-43`, `task-44` |
| File kinds | Directory, no link traversal |
| Root identity | Root managed by deployment |
| Preview time | Timestamp quan sát |
| Count/bytes | Số liệu ước tính, có thể đổi |
| Approval | Quyền/hạn mức theo policy |
| Apply result | Pending, success, partial hoặc denied |

### Câu hỏi

Manifest có thể được dùng làm lệnh thực thi trực tiếp không?

**Đáp án:** Không. Manifest là dữ liệu phục vụ authorization/audit. Runner phải parse schema, kiểm từng object ID và tái xác minh state khi apply. Không `eval`/`sh -c` các chuỗi trong manifest.

## 71. Lab 9 — Ma trận test với thao tác không phá dữ liệu

Thiết kế ma trận:

| Trường hợp | Dự kiến |
| --- | --- |
| `target == root` | Reject. |
| `target` dưới root một cấp | Accept **chỉ sau** các kiểm tra còn lại. |
| `root-old` hoặc `root2` | Reject. |
| Relative path chứa `..` | Reject theo ID contract. |
| Absolute path từ user | Reject nếu API chỉ nhận ID. |
| Symlink cuối trỏ ra ngoài | Reject khi link policy cấm. |
| Symlink ở parent | Reject hoặc xử lý bằng API an toàn. |
| Junction/reparse point Windows | Reject hoặc require platform adapter được test. |
| Mount point trong root | Áp cross-filesystem policy rõ. |
| Windows drive khác | Reject nếu destination/source volume không được phép. |
| Tên có spaces | Giữ đúng một argument nhưng vẫn kiểm scope. |
| Tên bắt đầu `-` | Không cho hiểu thành option. |
| Tên có newline/control char | Preview có escaping, không parse theo dòng. |
| Đích đã tồn tại | Apply conflict/overwrite policy rõ. |
| Quota hết | Fail/partial; không xóa source khi copy chưa đạt. |
| File biến mất sau preview | Fail/đối soát; không xóa path thay thế. |
| Hai job cùng thao tác | Có lock/transaction/ownership policy. |

**Không dùng production files làm fixture.** Với test tự động, tạo root tạm duy nhất, dữ liệu giả, dùng API preview là mặc định và cleanup chỉ đối với lab.

## 72. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Xóa nhầm `/srv/jobs-old` khi root `/srv/jobs`. | So `startswith` không xét path components. | Dùng path parser/ancestor check. |
| Rerun xóa toàn workspace. | Target rỗng hoặc bằng root. | Fail closed với empty/root equality. |
| Child nằm trong root nhưng data bên ngoài bị tác động. | Symlink/junction ở ancestor. | Link policy và API an toàn hơn. |
| Một link bị xóa nhưng target vẫn còn. | Unlink symlink entry, không follow. | Phân biệt semantics trước khi hành động. |
| Mount data bị cleanup duyệt vào. | Không có mount boundary policy. | Restrict filesystem traversal và ownership. |
| `realpath` PASS nhưng sau đó xóa sai. | TOCTOU / path bị thay. | Directory handles, hạn chế writable ancestors. |
| Windows path so sai chữ hoa. | String comparison không theo volume rules. | Platform path APIs và object identity. |
| `C:foo` bị coi absolute `C:\foo`. | Không hiểu drive-relative path. | Parse Win32 path đúng semantics. |
| UNC path được chấp nhận ngoài policy. | Không kiểm share/volume. | Allowlist root theo namespace. |
| `Remove-Item` chọn nhiều files. | Wildcard expansion với `-Path`. | Exact ID và `-LiteralPath` khi phù hợp. |
| `Move-Item` đích sai directory. | Relative destination/cwd hoặc path provider. | Resolve destination theo trusted root. |
| Move dừng giữa chừng và thiếu files. | Cross-filesystem copy-delete/partial failure. | Stage, verify, commit, recovery. |
| CLI coi file name bắt đầu `-` là option. | Không phân biệt data và options. | `--` khi có, path API và validated operands. |
| Script parse tên có spaces thành nhiều targets. | Unquoted expansion hoặc đọc line list sai. | Giữ structured data, `"$@"`, NUL-safe APIs. |
| Preview một dòng nhưng xóa hai items. | Filename chứa newline/control characters. | Structured escaped manifest. |
| Xóa thành công nhưng user không được phép. | Chỉ check path, không check object ownership. | Authorization per tenant/job. |
| “Permission denied” bị tự động sudo. | Nhầm policy với lỗi kỹ thuật. | Fix service account theo least privilege. |
| `rm -rf` trả success khi file không có. | `-f` che absent paths theo behavior tool. | Hậu điều kiện và status contract. |
| File đích tồn tại, source bị xóa sớm. | Chỉ check existence, không verify bản sao. | Checksum/version/manifest trước cleanup source. |
| Hai jobs cùng overwrite archive. | Thiếu concurrency control. | Lock/transaction/conditional commit. |
| `Resolve-Path` fail khi destination chưa có. | Target future object chưa tồn tại. | Kiểm parent và create policy. |
| Python `relative_to` pass nhưng link ra ngoài. | Lexical check không resolve symlink. | Không dùng một mình cho deletion. |
| `commonprefix` cho kết quả nguy hiểm. | So ký tự không so components. | `commonpath` cộng filesystem policy. |
| File readonly vẫn bị thay khi dùng `-Force`. | Hiểu nhầm Force là safety check. | Authorization và explicit apply policy. |
| Log cho thấy SUCCESS sau delete lỗi. | Logger/cleanup che status. | Capture status ngay, report partial đúng. |
| Backup không khôi phục được mode/ACL. | Không test restore. | Backup/restore rehearsal. |
| Xóa trên staging ổn, production lỗi. | Permission/filesystem/load khác. | Test representative environment, handle error. |

## 73. Bài tập tự kiểm tra và đáp án

### Bài 1 — Policy

**Hỏi:** Khi script cần xóa cache, root được phép nên đến từ đâu?

**Đáp án:** Từ cấu hình deployment/trusted policy; user thường chỉ nên cung cấp một ID được validate và được authorization.

### Bài 2 — Prefix

**Hỏi:** Vì sao `candidate.startswith("/srv/jobs")` không an toàn?

**Đáp án:** Nó cho phép các sibling như `/srv/jobs-old`; phải so thành phần đường dẫn và xem filesystem thật.

### Bài 3 — Root equality

**Hỏi:** Vì sao target bằng root phải bị từ chối trong job chỉ dọn child?

**Đáp án:** Root là boundary quản lý, không phải đối tượng được phép xóa; thiếu guard có thể xóa toàn workspace.

### Bài 4 — `..`

**Hỏi:** Chỉ reject input bắt đầu bằng `../` đã đủ chưa?

**Đáp án:** Chưa. `..` có thể nằm giữa path; tốt nhất chỉ nhận ID một thành phần nếu nghiệp vụ cho phép.

### Bài 5 — Absolute path

**Hỏi:** API chỉ nhận job ID có nên chấp nhận `/home/user` không?

**Đáp án:** Không. Đó là absolute path ngoài contract, phải reject.

### Bài 6 — Lexical normalization

**Hỏi:** `normpath` có giải quyết symlink không?

**Đáp án:** Không. Nó chủ yếu chuẩn hóa text/components, không xác minh target thực qua filesystem.

### Bài 7 — Canonicalization

**Hỏi:** `Path.resolve(strict=True)` PASS có làm việc xóa sau đó race-free không?

**Đáp án:** Không. Đối tượng/ancestor có thể bị thay sau khi kiểm tra.

### Bài 8 — Symlink

**Hỏi:** Link entry nằm dưới root có nghĩa file target cũng nằm dưới root không?

**Đáp án:** Không. Symlink có thể trỏ ra ngoài.

### Bài 9 — Unlink

**Hỏi:** Xóa symlink entry có giống recursive delete target không?

**Đáp án:** Không. Phải phân biệt operation semantics và tool options.

### Bài 10 — Hard link

**Hỏi:** Chặn symlink có bảo đảm không có object được tham chiếu ở nơi khác?

**Đáp án:** Không. Hard links có thể cùng trỏ tới một file object.

### Bài 11 — Mount

**Hỏi:** Resolved path nằm dưới root có bảo đảm dữ liệu không ở mounted volume khác?

**Đáp án:** Không. Bind mount/mount point có thể xuất hiện trong tree.

### Bài 12 — Windows drive

**Hỏi:** `C:foo` và `C:\foo` có cùng ý nghĩa không?

**Đáp án:** Không. `C:foo` có thể relative theo current directory của drive; `C:\foo` là rooted path.

### Bài 13 — UNC

**Hỏi:** Một UNC path nằm trong allowlist local drive `C:` có mặc nhiên được phép không?

**Đáp án:** Không. Share/volume là namespace khác; cần policy riêng.

### Bài 14 — Junction

**Hỏi:** `Resolve-Path` hoặc `GetFullPath` đủ chống mọi reparse point race trên Windows không?

**Đáp án:** Không. Phải xét link policy và API thao tác dựa trên object/handle khi cần.

### Bài 15 — Quoting

**Hỏi:** `rm -rf -- "$target"` có bảo đảm target nằm dưới root không?

**Đáp án:** Không. Quotes/`--` giúp argument/option parsing, không kiểm authorization.

### Bài 16 — Leading hyphen

**Hỏi:** Vì sao tên `-report` có thể gây lỗi khi đưa vào CLI?

**Đáp án:** Tool có thể coi nó là option; cần option terminator được hỗ trợ hoặc path API.

### Bài 17 — `find`

**Hỏi:** Có nên dùng `for f in $(find ...)` để xóa arbitrary filenames không?

**Đáp án:** Không. Word splitting và globbing phá ranh giới tên file.

### Bài 18 — PowerShell wildcard

**Hỏi:** `-LiteralPath` giải quyết vấn đề gì?

**Đáp án:** Ngăn cmdlet xem path như wildcard pattern theo parameter, nhưng không xác minh phạm vi.

### Bài 19 — PowerShell Force

**Hỏi:** `-Force` là một permission guard an toàn?

**Đáp án:** Không. Nó điều chỉnh hành vi cmdlet, không phải authorization.

### Bài 20 — Python relative

**Hỏi:** `Path.relative_to()` trên path chưa resolve là check vật lý hay lexical?

**Đáp án:** Chủ yếu lexical; không tự đi theo symlink.

### Bài 21 — `commonpath`

**Hỏi:** `commonpath` tốt hơn `commonprefix` ở điểm nào?

**Đáp án:** Nó xử lý thành phần đường dẫn thay vì tiền tố ký tự, nhưng vẫn phải xét symlink/TOCTOU.

### Bài 22 — Di chuyển

**Hỏi:** Move qua filesystem khác có chắc là một atomic rename không?

**Đáp án:** Không. Có thể copy rồi xóa, với trạng thái partial.

### Bài 23 — Đích tồn tại

**Hỏi:** File đích đã tồn tại có đủ cho phép xóa source không?

**Đáp án:** Không. Cần xác minh version/content/metadata theo contract và quyền.

### Bài 24 — TOCTOU

**Hỏi:** Một process khác đổi directory sau check gây lỗi loại gì?

**Đáp án:** Time-of-check-to-time-of-use race; cần API/concurrency policy phù hợp.

### Bài 25 — File descriptor

**Hỏi:** Vì sao directory-handle-relative API có thể tốt hơn check path string rồi xóa?

**Đáp án:** Nó làm thao tác tương đối với object đã mở, giảm lệ thuộc lookup path mới và giúp áp resolution flags khi platform hỗ trợ.

### Bài 26 — Backup

**Hỏi:** Có backup là đủ bảo đảm phục hồi không?

**Đáp án:** Không. Cần kiểm restore, ACL/metadata, consistency và recovery time.

### Bài 27 — Dry-run

**Hỏi:** Preview PASS có bảo đảm apply tác động đúng cùng file không?

**Đáp án:** Không. State có thể đổi; cần revalidation/object identity/version hoặc transaction.

### Bài 28 — Authorization

**Hỏi:** Một path nằm dưới allowed root có tự động được xóa nếu thuộc job người dùng khác không?

**Đáp án:** Không. Authorization phải xét tenant/job ownership và operation policy.

### Bài 29 — Status

**Hỏi:** Nếu move copy xong một phần rồi thất bại, có được báo “No changes made” không?

**Đáp án:** Không. Phải báo `PARTIAL`/`UNKNOWN` và trạng thái phục hồi trung thực.

### Bài 30 — Tổng hợp

**Hỏi:** Đâu là nguyên tắc quan trọng nhất trước khi xóa hoặc move dữ liệu?

**Đáp án:** Xác định đúng đối tượng/authorization/scope và failure behavior tại thời điểm thao tác; nếu không chứng minh được, **dừng an toàn**, không đoán hoặc nâng quyền để ép chạy.

## 74. Checklist trước khi cho phép xóa hoặc di chuyển

- [ ] Operation có tên và mục đích rõ: delete-cache, archive-artifact hay cleanup?
- [ ] Có trusted root allowlist/namespace được quản lý bởi deployment?
- [ ] Không nhận raw absolute path từ user khi chỉ cần một ID?
- [ ] Có validate ID từ đầu, bao gồm độ dài và allowed characters?
- [ ] Có kiểm authorization theo user/tenant/job, không chỉ filesystem prefix?
- [ ] Có reject empty/unset input?
- [ ] Có reject target bằng root hoặc filesystem root khi policy chỉ cho child?
- [ ] Có phân biệt absolute, relative và drive-relative path?
- [ ] Không dùng `startsWith`/`-like "$root*"` làm guard duy nhất?
- [ ] Có so đường dẫn theo components bằng đúng platform path APIs?
- [ ] Có kiểm `..` ở mọi vị trí theo policy?
- [ ] Có xác minh root và parent directory identity/ownership?
- [ ] Có kiểm target object type: file, directory, symlink, junction, mount?
- [ ] Có chốt policy cho symlink cuối và symlink ở ancestor?
- [ ] Có kiểm Windows reparse points và UNC path khi áp dụng?
- [ ] Có xem case-sensitivity/normalization theo filesystem thật?
- [ ] Có phân biệt lexical normalization với resolved/final path?
- [ ] Có chống TOCTOU khi untrusted actor được quyền thay tree?
- [ ] Có xem lock/transaction/directory handles khi cần?
- [ ] Có hạn chế user/service permissions theo least privilege?
- [ ] Không tự sửa ACL/`chmod 777`/dùng `sudo` vì thao tác bị từ chối?
- [ ] Có phân biệt option parsing, quoting và path authorization?
- [ ] Có dùng `-LiteralPath`/path API cho exact targets khi phù hợp?
- [ ] Có tránh wildcard để chọn một job định danh?
- [ ] Có tránh parse `ls`/`find` output theo dòng cho arbitrary filenames?
- [ ] Có preview/manifest rõ, encode path có newline/control characters?
- [ ] Có kiểm số lượng đối tượng/bytes/rủi ro trước apply?
- [ ] Có approval khi operation không phục hồi được hoặc phạm vi lớn?
- [ ] Source và destination đều thuộc allowed roots tương ứng?
- [ ] Destination conflict/overwrite policy rõ?
- [ ] Có xem source/destination cùng filesystem hay cross-volume?
- [ ] Nếu cross-volume, có tính tới copy-delete và partial state?
- [ ] Có verify checksum/schema/version trước khi xóa source?
- [ ] Có giữ ACL/owner/metadata đúng yêu cầu?
- [ ] Có backup/snapshot/quarantine/retention phù hợp?
- [ ] Có thử restore khi dữ liệu quan trọng?
- [ ] Có fail closed khi file kind/identity/link policy không xác minh được?
- [ ] Có thu exit status/exception ngay sau operation?
- [ ] Có kiểm hậu điều kiện và report `SUCCESS`/`DENIED`/`PARTIAL`/`UNKNOWN` đúng?
- [ ] Có tránh log secret, token và paths chứa control characters chưa escape?
- [ ] Có giới hạn race giữa preview và apply?
- [ ] Có test root equality, sibling prefix, `..`, symlink, mount và Windows junction?
- [ ] Có test tên file có spaces, quote, leading `-`, newline, Unicode?
- [ ] Có test permission denied, disk full, destination exists, process crash?
- [ ] Có test concurrent move/delete với dữ liệu giả?
- [ ] Có khả năng dừng/cancel và quy trình đối soát khi timeout?
- [ ] Có chạy trước trong **lab tạm**, không dùng production dữ liệu?
- [ ] Có review code riêng cho lệnh/xử lý recursive hoặc cross-filesystem?

## 75. Tài liệu tham khảo

Đối chiếu với **đúng phiên bản shell, utility, runtime và filesystem**:

1. [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): nguồn path không tin cậy và ranh giới truy cập file.
2. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): quản lý tên file, scope, storage và permissions.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): quoting, expansions, command execution và status.
4. [POSIX `rm`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/rm.html): removal semantics và recursion.
5. [POSIX `mv`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/mv.html): move và cross-filesystem behavior.
6. [GNU Coreutils — `rm`](https://www.gnu.org/software/coreutils/manual/html_node/rm-invocation.html): options và rủi ro recursive operations.
7. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): rename/copy behavior và options.
8. [GNU Findutils manual](https://www.gnu.org/software/findutils/manual/html_mono/find.html): traversal, symlink handling và actions.
9. [Python `pathlib`](https://docs.python.org/3/library/pathlib.html): `resolve`, `relative_to`, `is_relative_to`, path components.
10. [Python `os.path`](https://docs.python.org/3/library/os.path.html): `commonpath`, `commonprefix`, `realpath` và platform semantics.
11. [Python `shutil`](https://docs.python.org/3/library/shutil.html): `move`, `rmtree` và platform-specific behavior.
12. [Python `tempfile`](https://docs.python.org/3/library/tempfile.html): thư mục/file tạm và cleanup.
13. [Microsoft Learn — `Remove-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item): PowerShell remove parameters.
14. [Microsoft Learn — `Move-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/move-item): PowerShell move semantics.
15. [Microsoft Learn — `Resolve-Path`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/resolve-path): resolve filesystem/provider path.
16. [Microsoft Learn — `.NET Path.GetRelativePath`](https://learn.microsoft.com/en-us/dotnet/api/system.io.path.getrelativepath): lexical relative path resolution theo runtime.
17. [Microsoft Learn — Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points): cơ chế Windows links/junctions.
18. [Microsoft Learn — `GetFinalPathNameByHandle`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew): identity/final path từ handle.
19. [Linux man-pages — `openat2(2)`](https://man7.org/linux/man-pages/man2/openat2.2.html): Linux-specific path resolution restrictions.
20. [Linux man-pages — `unlinkat(2)`](https://man7.org/linux/man-pages/man2/unlink.2.html): thao tác unlink tương đối với directory FD.
21. [Linux man-pages — `renameat2(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): rename và các điều kiện atomicity.

**Giới hạn:** Không tồn tại một hàm string “isSafePath” dùng chung cho mọi Unix/Windows, filesystem, container và threat model. POSIX tools, PowerShell providers, Python versions, Windows reparse points, mounts và xử lý đồng thời có semantics khác nhau. Các lab phục vụ việc **hiểu ranh giới và thử trên dữ liệu giả**, không phải drop-in production deletion script. Với dữ liệu thật, cần review sâu khả năng chống TOCTOU, quyền, backup, transaction và thử phục hồi.

## 76. Tổng kết

**Xác minh phạm vi trước khi xóa hoặc di chuyển là bài toán authorization đối với đối tượng filesystem, không phải chỉ bài toán quote chuỗi.** Một path bắt đầu bằng root có thể là sibling khác tên; một path lexical dưới root có thể đi qua symlink hoặc Windows junction; một target đã resolve đúng vẫn có thể bị thay trong khoảng giữa check và use. Root phải được lấy từ policy trusted, input từ user nên là ID/relative name có contract rõ, target root itself phải bị từ chối nếu chỉ được thao tác child, và từng object cần được xác minh theo **job, account và operation**.

Về thao tác, hãy phân biệt **xóa link entry** với đi theo link, **atomic rename** với **copy rồi xóa** qua filesystem, và một preview với trạng thái thực tại thời điểm apply. Đối với nguy cơ race do untrusted concurrent writers, cần kiến trúc kiểm soát directory ownership và các API thao tác theo handle/descriptor khi platform cho phép; không tuyên bố một lần `realpath`, `Path.resolve` hay `Resolve-Path` là đủ chống mọi tình huống.

Quy trình đáng tin cậy gồm **allowed root → validate ID → kiểm components/type/link/volume → authorization → preview → concurrency/approval → operation có error handling → verify hậu điều kiện → audit/restore plan**. Nếu không xác minh được đúng đối tượng hoặc trạng thái phục hồi, hãy **fail closed và báo rõ** thay vì tự đoán, thêm `-Force`, chạy `sudo` hoặc cho phép recursive cleanup trên dữ liệu không chắc chắn. Đây là nền tảng để những tác vụ shell tự động hóa có thể kiểm tra, giải thích và bảo vệ dữ liệu trong thực tế.
