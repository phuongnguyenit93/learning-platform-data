# Kiểm tra tệp tạm và phạm vi thao tác thay đổi dữ liệu

> **Chương:** Đánh giá script
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chỉ có vài dòng có thể làm mất dữ liệu nhiều hơn một chương trình lớn. Ví dụ: script tạo tệp tạm trong thư mục dùng chung với tên đoán được, ghi ra tệp đó, sau đó dùng `mv` thay tệp cấu hình hiện tại; lỗi giữa chừng khiến tệp cấu hình bị thay bằng dữ liệu chưa đầy đủ. Một script khác tính đường dẫn đích bằng phép nối chuỗi, kiểm “bắt đầu bằng thư mục workspace” rồi gọi `rm -rf`; chuỗi `/srv/jobs-old` vẫn bắt đầu bằng `/srv/jobs` nhưng **không nằm trong root được cho phép**. Ngay cả khi file nguồn được đọc đúng, redirection `>` có thể xóa nội dung file đích **trước khi** command tạo dữ liệu chạy thành công.

Trong review script, câu hỏi không chỉ là “code có chạy được không?” mà là **“script có thể thay đổi chính xác những đối tượng nào, vào thời điểm nào, bằng quyền của ai và làm gì khi thất bại?”**. Đối với các tệp tạm, reviewer phải xét tên, nơi tạo, owner/permissions, dữ liệu bên trong, việc chống va chạm và link attacks, thứ tự ghi/commit, cleanup, retention và recovery. Đối với phạm vi thay đổi dữ liệu, reviewer phải xét mọi write operation, redirection, wildcard, current working directory, symlink/junction/mount, thư mục cha có thể bị sửa đồng thời, quyền của process, race giữa kiểm tra và sử dụng, và phạm vi hậu quả khi operation bị gián đoạn.

Bài viết hướng dẫn phương pháp đọc và đánh giá script bằng POSIX sh/Bash, PowerShell, CMD và Python; có sơ đồ, ví dụ trước/sau, các lab trên dữ liệu giả, ma trận lỗi, checklist và câu hỏi có đáp án. Mục tiêu là tự xây dựng một **review có chứng cứ**: chỉ ra đường tác động thực tế, xác định bất biến phải giữ, đề xuất bản sửa tối thiểu và xác minh bằng test an toàn. Những snippet về xóa/di chuyển chỉ dùng trong một workspace tạm riêng, **không yêu cầu thử trên dữ liệu thật**, không tự chỉnh ACL hệ thống hoặc nâng quyền.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả vòng đời tệp tạm: allocate, populate, validate, publish, cleanup và recover.
2. Phân biệt tệp tạm do app quản lý với temp directory dùng chung và staging file để publish.
3. Nhận diện tất cả write side effects trong shell script, kể cả redirection diễn ra trước command.
4. Lập “write-set” gồm những file, directory, symlink, mount, cache và log mà script có thể thay đổi.
5. Phân biệt `mktemp`, filename hard-code và tempfile API với mức bảo đảm khác nhau.
6. Giải thích rủi ro tệp tạm tên dự đoán được, symlink attacks và TOCTOU.
7. Dùng `umask 077` đúng mục đích, không nhầm với authorization tổng thể.
8. Phân biệt file permissions, directory permissions và quyền truy cập thư mục cha.
9. Kiểm tính an toàn của `TMPDIR`, HOME, workspace và writable directories.
10. Thiết kế cleanup với `trap`/`finally`/context manager và nêu rõ giới hạn của cleanup.
11. Không xóa theo một biến rỗng, đường dẫn root hoặc path chưa được xác minh.
12. Phân biệt path prefix với quan hệ ancestor theo thành phần đường dẫn.
13. Nhận diện `..`, absolute paths, drive-relative paths và canonicalization.
14. Kiểm quy tắc đi theo symlink/junction/reparse point và qua mount boundary.
15. Phân biệt kiểm lexical scope và kiểm object identity tại thời điểm thao tác.
16. Phân tích race giữa kiểm tra path và bước ghi/xóa thực tế.
17. Giải thích vì sao rename cùng filesystem khác move copy-then-delete qua filesystem.
18. Kiểm các thao tác overwrite, append, truncate, delete và recursive traversal.
19. Phát hiện nguy cơ wildcard quá rộng, option parsing và filename có spaces/newline/dấu `-`.
20. Đánh giá bảo vệ secrets trong temp files và debug logs.
21. Đánh giá tính an toàn của backup, staging, rollback và chính sách giữ dữ liệu.
22. Kiểm hỏng giữa chừng: exit nonzero, signal, disk full, permission denied và process crash.
23. Viết review comment có điều kiện tái hiện, mức độ rủi ro và đề xuất sửa cụ thể.
24. Dùng test harness tạo dữ liệu giả, không dựa vào filesystem production.
25. Phân biệt review source với runtime tracing, và ranh giới của static checks.
26. Đánh giá script trên CI, container, service account và Windows PowerShell/CMD.
27. Kiểm status/hậu điều kiện thực tế thay vì tin dòng log “SUCCESS”.
28. Tạo checklist và quyết định chấp nhận/chặn thay đổi dữ liệu có thể giải thích.

## 2. Câu hỏi trung tâm: script sẽ thay đổi những gì?

Một reviewer nên mô tả **tập tác động ghi dự kiến** (*write-set*) trước khi đọc sâu từng lệnh. Ví dụ:

```text
Allowed workspace:
  /work/report-job-42/

Inputs (read only):
  /work/report-job-42/source.csv

Temporary outputs:
  /work/report-job-42/.stage-<random>/

Published outputs:
  /work/report-job-42/results/report.json

Forbidden:
  /work/report-job-41/
  /work/report-job-42/source.csv
  /work/report-job-42/.. (workspace parent)
  /etc/, /home/other-user/, /srv/production/
```

Đường dẫn ví dụ chỉ biểu đạt **policy**, không phải đường dẫn thật cần tạo. Review phải biết ai xác lập allowed root, mục tiêu nào được tạo mới, mục tiêu nào được phép ghi đè, loại file nào được chấp nhận và điều kiện nào khiến script phải dừng an toàn.

Nếu không thể trả lời “**script có thể sửa gì**”, đừng duyệt chỉ vì code ngắn hoặc có câu lệnh `set -e`.

## 3. Sơ đồ review an toàn

```mermaid
flowchart TD
    A["Đọc mục tiêu nghiệp vụ\nvà phạm vi được ủy quyền"] --> B["Lập read-set/write-set\nkể cả stdout redirection, logs, cache"]
    B --> C["Xác định trusted root,\nuser/permissions và runtime"]
    C --> D["Theo dõi path từ input\nqua expansion và resolution"]
    D --> E{"Path/identity/link\nnằm trong policy?"}
    E -->|Không hoặc chưa rõ| F["FAIL CLOSED\nkhông chạy thao tác"]
    E -->|Có| G["Kiểm temp creation\nmode, uniqueness, content"]
    G --> H["Kiểm staging/validation\nvà thời điểm publish"]
    H --> I["Kiểm cleanup,\nfailure recovery và concurrency"]
    I --> J["Test trong workspace tạm\nvới dữ liệu giả"]
    J --> K{"Status + hậu điều kiện\nđúng và giới hạn?"}
    K -->|Không| L["Sửa rồi review lại"]
    K -->|Có| M["Ghi evidence + residual risks\nphê duyệt theo quyền"]
```

Sơ đồ là quy trình review, không phải bảo đảm rằng chỉ một lần kiểm canonical path sẽ chống được mọi race. Với untrusted concurrent writers, kiến trúc thao tác theo object handles/dirfds và kiểm soát quyền có thể là yêu cầu bắt buộc.

## 4. Phân loại thao tác theo tác động lên dữ liệu

| Dấu hiệu trong code | Có thể thay đổi gì? | Câu hỏi review |
| --- | --- | --- |
| `>` hoặc `1>` | Tạo hoặc **truncate** file. | File đích có được overwrite không? |
| `>>` | Tạo hoặc append vào file. | Có race/concurrent writers/log rotation không? |
| `2>`, `&>` | Ghi file lỗi; có thể truncate. | Log có secrets, path an toàn không? |
| `cp`, `install` | Tạo/ghi đè/copy metadata. | Từ đâu đến đâu; preserve ACL? |
| `mv`, `rename` | Đổi tên; có thể overwrite. | Atomic trong cùng filesystem hay cross-device? |
| `rm`, `find -delete` | Xóa entries/trees. | Exact target, link/mount policy, restore? |
| `sed -i`, editor in-place | Viết lại nội dung, có thể tạo temp/backup. | Tool version, symlinks, metadata? |
| `tar`, `unzip`, archive extract | Tạo nhiều files/dirs. | `..`, absolute paths, symlinks trong archive? |
| `git clean`, `git reset --hard` | Loại files/thay working tree. | Scope repository, untracked dữ liệu? |
| `rsync --delete` | Xóa entries ở destination. | Source/dest trailing slash và allowlist? |
| `chmod`, `chown`, `Set-Acl` | Thay metadata/authorization. | Quyền được phép và blast radius? |
| `tee`, `Out-File`, `Set-Content` | Ghi hoặc overwrite. | Redirect thật tới đâu, encoding nào? |
| `mktemp`, `New-TemporaryFile` | Tạo tệp tạm. | Path/ACL/cleanup có đúng? |
| `touch`, `mkdir` | Tạo đối tượng hoặc đổi mtime. | Có tác động lên tree ngoài scope không? |
| `pip install`, `npm`, build tools | Cache/build artifacts ngoài cwd. | HOME/temp/cache có bị ghi không? |

**Ngay cả script “đọc dữ liệu” vẫn có thể ghi logs, caches, lock files và tệp tạm.** Review phải theo dõi side effects của tools được gọi chứ không chỉ các dòng trực tiếp trong script.

## 5. Bốn loại path cần phân biệt

Trong một job chuyển đổi dữ liệu:

1. **Trusted root:** directory boundary từ cấu hình deployment; không lấy trực tiếp từ user raw string.
2. **Input path:** file được đọc; có thể từ user nhưng cần xác minh ACL, existence và type.
3. **Temporary/staging path:** chỗ ghi trung gian, nằm trong quyền quản lý của job và có cleanup/retention.
4. **Publish path:** nơi output cuối được commit; cần conflict/overwrite policy.

Thêm một số paths dễ bỏ sót: `TMPDIR`, `TEMP`, HOME, XDG cache, log destination, debug dumps, lock/pid files, backup directory, archive extraction root và symlink target.

**“Tất cả đường dẫn có chung một tiền tố” không đồng nghĩa “cùng phạm vi dữ liệu được cho phép”.**

## 6. Vòng đời tiêu chuẩn của một file tạm

| Giai đoạn | Bất biến cần giữ | Lỗi cần thử |
| --- | --- | --- |
| Allocate | Tên không va chạm, owner/mode đúng, parent tin cậy. | Name collision, permission denied. |
| Populate | Chỉ writer được phép; dữ liệu không lộ trước publish. | Disk full, IO error, partial write. |
| Validate | Nội dung đạt schema/checksum/count. | Invalid output, empty output bất thường. |
| Publish | Destination được phép, overwrite có policy. | Destination exists, cross-volume. |
| Cleanup | Chỉ file/dir do job tạo được dọn. | Missing temp, signal, concurrent change. |
| Recover | Nêu rõ stage/partial data còn gì sau lỗi. | Crash, kill -9, host reboot. |
| Audit | Kết quả phản ánh đúng hậu điều kiện. | Log SUCCESS trước commit, mất status. |

**Một lệnh `rm` ở cuối script không tự hoàn thành toàn bộ lifecycle**, bởi script có thể thoát trước đó, bị kill hoặc publish đã thay đổi trạng thái.

## 7. File tạm khác staging file và backup

**File tạm:** file trung gian không có giá trị nghiệp vụ sau khi job kết thúc, ví dụ output của parser.

**Staging file:** kết quả chưa công bố, được ghi/kiểm đầy đủ trước khi chuyển thành output chính thức.

**Backup:** bản dùng để khôi phục trước sự cố, có retention, access và consistency requirements.

Ba loại có thể cùng nằm trong một directory nhưng **không nên chung chính sách xóa tự động**.

### Ví dụ

```text
results/report.json       ← published output
results/.report.tmp-XYZ   ← staged file
backups/report-v3.json    ← recoverable backup
```

Nếu cleanup function xóa cả `backups`, bạn không còn quy trình rollback dù đã từng có bản sao.

## 8. Tên tệp tạm dễ đoán là dấu hiệu đỏ

Mẫu đáng nghi:

```sh
temp_file=/tmp/mytool.tmp
printf '%s\n' "$content" > "$temp_file"
```

Vấn đề không chỉ là collision khi hai jobs cùng chạy. Một attacker hoặc process khác có thể tạo entry trước, thay symlink hoặc lợi dụng directory permissions, tùy hệ điều hành và policy.

Mẫu khác cũng có vấn đề:

```sh
temp_file="/tmp/mytool-$$"
```

PID chỉ là thành phần dễ đoán; PID có thể tái sử dụng và không cấp quyền sở hữu độc quyền tên file. Thêm timestamp/RANDOM cũng không thay cơ chế atomic exclusive creation.

**Cần một API tạo file/dir atomically với tên không va chạm và kiểm permissions**, như `mktemp`, `tempfile.NamedTemporaryFile`, `tempfile.TemporaryDirectory` hoặc hệ thống equivalent phù hợp.

## 9. `mktemp` phải được kiểm đúng implementation

Trên nhiều Unix-like systems:

```sh
umask 077
workdir=$(mktemp -d "${TMPDIR:-/tmp}/review-lab.XXXXXXXX") || exit 1
```

`mktemp -d` tạo directory duy nhất, thất bại thì trả nonzero. Nhưng:

- Exact options/template rules phụ thuộc implementation (GNU/BSD/BusyBox).
- `TMPDIR` có thể là path không tin cậy, symlink hoặc mount khác.
- Shell command substitution không bảo đảm path đã được cấp bởi user/owner đúng nếu launcher/trust boundary lỏng lẻo.
- `umask 077` áp dụng cho file mới do process tạo theo cơ chế honoring umask, nhưng không sửa ACL/mode của file đã tồn tại.
- Kiểm directory thực sự được tạo và ownership/permissions nếu môi trường có shared writers.
- Nếu script dùng một template hard-coded dưới một root production chưa được phê duyệt thì `mktemp` vẫn ở sai scope.
- Tạo directory thành công chưa quyết định cleanup/retention.

**Không dùng `mktemp -u` như cách giữ chỗ an toàn**: option tạo tên mà không tạo object khiến thao tác sau dễ bị race.

## 10. `umask 077` và mode tệp tạm

Trên POSIX-like systems, `umask 077` thường ngăn group/others có các permission bits mặc định khi tạo file/directory theo mode thông thường.

Ví dụ, process yêu cầu tạo file mode `0666` sẽ chịu umask; nhiều APIs tạo tempfile vốn đã dùng permissions hạn chế hơn.

### Giới hạn

- ACL/default ACL và security modules có thể cần kiểm riêng.
- File đã tồn tại không được “bảo vệ” chỉ bằng umask.
- `chmod` sau khi tạo tên dễ đoán không khắc phục khoảng thời gian file đã mở công khai.
- Directory parent có thể bị thay bởi actor khác.
- File contents có thể lộ qua stdout/logs, swap, crash dumps hoặc backup tools.
- Windows permissions dùng ACL/token, không áp dụng y nguyên POSIX umask.
- Mode nghiêm ngặt không thay dữ liệu at-rest encryption nếu threat model cần.

**Tạo atomically với permissions đúng ngay từ đầu**, không tạo public rồi mới sửa sau.

## 11. `TMPDIR`, `TMP`, `TEMP`: giá trị environment phải có hợp đồng

Các biến phổ biến:

```text
TMPDIR          Unix-like, nhiều tools dùng
TMP / TEMP      Windows, cũng có tools POSIX-like sử dụng
XDG_RUNTIME_DIR Unix user session-specific runtime area
```

Chúng không tương đương trên mọi OS, interpreter hay service manager.

### Review

- Biến lấy từ deployment trust source hay raw user input?
- Temp root có tồn tại và writable?
- Temp root có phù hợp filesystem để staging/publish không?
- Có directory permissions và owner đúng không?
- Nơi này có retention/cleanup quota hoặc disk limits không?
- Có nguy cơ file tạm chứa secret bị backup/logged không?
- CI/container có mount volume riêng hoặc read-only filesystem không?
- Nếu app không có temp dir, lỗi được xử lý rõ hay fallback sang path nguy hiểm?

**Không dùng fallback `TMPDIR=/` hoặc production root chỉ vì `/tmp` không có quyền.**

## 12. Temp directory riêng cho mỗi job tốt hơn temp file chia sẻ

Mô hình thường dễ review:

```text
trusted workspace/
  job-42/
    .temp-unique/
      data.part
      diagnostics.redacted
    published/
      result.json
```

Lợi ích:

- Có boundary rõ cho staging data.
- Giảm collision giữa các jobs.
- Có thể kiểm owner/permissions của cả directory.
- Các paths con được tạo trong namespace job.
- Cleanup ít có nguy cơ quét các file của job khác.
- Có thể đặt quota, retention, lock và temp directory theo job.

Nhưng **không tự động an toàn** nếu directory name được tạo bằng raw user input, parent có writable attackers, recursion đi theo mount/link, hoặc có untrusted concurrent writers.

## 13. Directory parent và sticky bit không giải quyết mọi rủi ro

`/tmp` trên Unix thường có sticky bit, giới hạn ai được unlink/rename entries tùy owner/permissions. Tuy nhiên:

- Sticky bit không che nội dung file có permissions quá rộng.
- Nó không chứng minh temp path thuộc đúng job.
- Nó không kiểm symlink trong đường dẫn con.
- Nó không cấm process cùng user sửa entry nó sở hữu.
- Nó không bảo vệ trước mọi local attacker/privileged process.
- Service chạy root có threat model khác process ít quyền.

Đừng viết “file trong `/tmp` chắc chắn an toàn” trong review. Cần đọc **mode, owner, type, parent policy và timing**.

## 14. Symlink, hard link và tệp tạm

Symlink có thể đưa một path trong temp directory trỏ ra file ngoài scope. Hard link có thể làm nhiều directory entries trỏ cùng file object trên filesystem cho phép.

### Phân biệt

- Ghi **qua symlink** có thể tác động target tùy API/open flags.
- `unlink` symlink entry thường không xóa nội dung target; đừng nhầm với recursive traversal qua symlink ancestor.
- Hard link đến cùng file làm thay đổi nội dung nhìn thấy qua các tên khác.
- Directory symlink trong ancestor có thể làm path lexical dưới root thực tế ra ngoài.
- Windows có junctions và reparse points tương tự ở một số khía cạnh nhưng semantics khác.
- Container bind mounts/mount points có thể đưa dữ liệu filesystem khác vào tree lexical.

**Kiểm path theo chuỗi không đủ nếu threat model có link hoặc parent directory có thể thay đổi.**

## 15. TOCTOU: từ check sang use là một khoảng trống

Một script dễ xuất hiện:

```sh
if [ -f "$target" ]; then
    printf '%s\n' "$content" > "$target"
fi
```

Giữa test `-f` và redirection `>`, một actor khác có thể thay entry, đổi symlink hoặc permission. Ngay cả khi actor không độc hại, concurrent job có thể replace file.

### Hệ quả

- Có thể ghi vào object khác object đã kiểm.
- Có thể truncate dữ liệu không mong muốn.
- File đã kiểm tồn tại có thể biến mất.
- File chưa tồn tại có thể xuất hiện bởi job khác.
- Một lần gọi `realpath` cũng chỉ là snapshot.

### Biện pháp theo threat model

- Hạn chế writable ancestors và quyền actor khác.
- Dùng object/dir-handle-based APIs và flags không đi qua link khi có.
- Tạo file atomically exclusive, không “test tồn tại rồi mới create”.
- Dùng transactional/conditional write và version/identity checks.
- Với concurrent writers, có lock/compare-and-swap hoặc service orchestration phù hợp.
- Fail closed nếu không chứng minh object identity và authorization.

**Không hứa chỉ một câu lệnh `test -f` là đủ chống race.**

## 16. Prefix của chuỗi khác quan hệ ancestor

Giả sử trusted root:

```text
/var/work/jobs
```

Và target từ input:

```text
/var/work/jobs-backup/important.csv
```

Chuỗi thứ hai bắt đầu bằng `/var/work/jobs`, nhưng là **sibling**, không phải descendant.

Một `startswith(root)` hoặc PowerShell `-like "$root*"` là **sai** làm boundary authorization.

### Cần xác minh

- Đường dẫn được parse theo components của OS.
- Target không bằng root nếu operation chỉ được tác động children.
- Target không là filesystem root hoặc workspace parent.
- `..` và absolute inputs được xử lý theo ID contract.
- Symlink/junction/mount không bị bỏ qua khi policy cấm crossing.
- Authorization xét user/tenant/job, không chỉ path containment.

Đừng sửa bằng cách chỉ thêm dấu `/` cuối root mà coi đã chống mọi symlink/case/drive race.

## 17. `.`/`..`, absolute path và component normalization

Một API chỉ cần nhận `job_id` nên dùng contract chặt:

```text
Accept:
  task-42
  build_2026

Reject:
  ../task-42
  /etc
  task-42/../../secrets
  .
  ..
  (empty string)
```

Một pattern hợp lý là **validate identifier một thành phần**, rồi xây path dưới trusted root. Nó giảm đáng kể số tình huống xử lý path phức tạp.

Nhưng một ID hợp lệ về cú pháp **vẫn cần authorization**: một user có ID `task-42` không có nghĩa được sửa job `task-42` của người khác.

## 18. Canonicalization không có nghĩa mọi lúc đều an toàn

Các APIs như:

```text
Python: Path.resolve()
Python: os.path.commonpath()
PowerShell: [IO.Path]::GetFullPath()
PowerShell: Resolve-Path
Unix: realpath
```

có semantics khác:

- Một số kiểm **lexical components** mà không theo symlink.
- Một số truy filesystem để resolve existing links.
- Nonexistent destination chưa có object để resolve final path.
- Windows case/drive/share rules khác POSIX.
- Cùng path name có thể map object khác sau check do concurrency.
- Mount/bind mounts làm logical descendant không có nghĩa cùng data boundary.

Chúng là **công cụ hỗ trợ kiểm** chứ không thay policy/object-level operation. Khi reviewer thấy code `resolve()` và một `if`, cần hỏi tiếp “**thao tác sau đó dùng cùng object identity hay lại tra path string từ đầu?**”

## 19. File cuối và thư mục cha phải kiểm khác nhau

Một destination chưa tồn tại là bình thường khi ghi output mới.

### Cần tách

- Trusted root: phải có identity và quyền rõ.
- Parent directory: phải tồn tại, đúng type/owner/ACL, không đi qua link bị cấm.
- Leaf target: có thể chưa tồn tại, nhưng cần policy về create vs replace.
- Existing leaf: có thể là symlink, directory, regular file, device hoặc reparse point.
- Race giữa resolve parent và open leaf: cần API/permission design phù hợp.

Chỉ kiểm “file chưa tồn tại” trước khi tạo là pattern check-then-create race; dùng **exclusive creation** nếu không được overwrite. Với output replacement, dùng staging/verify/commit strategy có contract riêng.

## 20. Redirection mở file trước khi command viết nội dung

Ví dụ rủi ro:

```sh
expensive_export --format json > "$destination"
```

Shell thường mở/truncate `$destination` trước khi external exporter chạy; nếu exporter fail, file đích có thể **rỗng hoặc chưa đầy đủ**.

Cả trường hợp:

```sh
unknown_command > "$destination"
```

cũng có thể làm file được tạo/truncate nếu redirection được thực hiện thành công trước command lookup/execution.

### Review hướng thay thế

- Ghi vào staging file trong trusted directory.
- Kiểm exit status của exporter **ngay**.
- Kiểm nội dung/schema/checksum/hậu điều kiện.
- Publish theo overwrite/conflict policy được phê duyệt.
- Giữ bản cũ nếu chưa xác nhận mới hợp lệ.
- Có rollback/recovery khi commit thất bại.

**Đừng kết luận “lệnh không tìm thấy nên file đích vẫn an toàn”.**

## 21. `>>` append cũng có hậu quả lâu dài

Dòng:

```sh
printf '%s\n' "$message" >> "$log_path"
```

có thể hợp lệ, nhưng review cần xét:

- Log path nằm trong allowed root không?
- Dữ liệu có token/PII không?
- File được tạo với permission nào?
- Có nhiều processes append đồng thời không?
- Log rotation/mount/disk full ảnh hưởng ra sao?
- Symlink/junction có thể chuyển ghi ra ngoài không?
- Có flush/durability requirement không?
- Dữ liệu chứa newline/control characters có làm log giả một record khác không?

Append không phải “read-only operation” và **không tự là append atomic toàn bộ record** trong mọi filesystem/tool/runtime.

## 22. Tạo temp và ghi phải là một chuỗi có kiểm soát

Một workflow kỳ vọng:

```text
1. Trusted root, unique private temporary directory.
2. Tạo staged file trong directory do job sở hữu.
3. Viết dữ liệu; thu status/lỗi.
4. Validate staged content.
5. Xác minh destination và policy overwrite/rename.
6. Publish/commit.
7. Cleanup temp objects còn lại.
8. Report success hoặc partial/unknown có căn cứ.
```

Reviewer nên tìm các trường hợp ngược:

- Script `mv` vào output trước khi kiểm đầy đủ.
- Ghi trực tiếp vào file cũ.
- Cleanup chạy bất kể file đó có phải do job tạo không.
- Chỉ kiểm `$?` sau một lệnh `echo` làm mất status của exporter.
- Report SUCCESS trước `fsync`/commit cần thiết.
- Xóa source trước khi đích đã được xác minh.

## 23. Publish bằng rename và tính nguyên tử

Trên nhiều filesystem, rename của file trong **cùng filesystem** có thể là thao tác nguyên tử ở mức thay tên directory entry, tùy API/flags và loại đích. Tuy nhiên **atomic visibility** khác với **durability sau mất điện**.

### Cần hỏi

- Staging và destination có cùng filesystem không?
- Đích có tồn tại và policy cho phép replace không?
- API/tool rename có semantics overwrite thế nào trên target OS?
- File đã được flush/sync đủ trước rename chưa, nếu cần crash durability?
- Directory metadata có được sync theo yêu cầu durability không?
- Có concurrent writers đang publish cùng target không?
- Reader cần consistency của một file hay một tập nhiều files?
- Quyền/owner/ACL và metadata mới có đúng không?

**Một lệnh `mv` không tự bảo đảm transaction cho cả thư mục và mọi hậu điều kiện**.

## 24. Move qua filesystem khác có thể là copy rồi xóa

Khi source và destination nằm trên filesystem/volume khác, move utility có thể phải **copy dữ liệu rồi xóa source**; không còn semantics như rename nguyên tử trong cùng filesystem.

### Rủi ro

- Destination chỉ được copy một phần do disk full.
- Source bị sửa trong khi đang copy.
- Permissions/ACL, timestamps, sparse extents và symlink handling khác.
- Copy báo thành công nhưng content/schema không đúng.
- Xóa source trước khi destination được verify.
- Crash giữa copy và delete tạo duplicate/partial states.
- Retry không idempotent hoặc overwrite dữ liệu của job khác.

Khi review, cần **đối soát bản sao trước khi xóa nguồn** và có recovery/state machine cho partial failures. Đừng gọi “move” là atomic nếu chưa chốt cùng filesystem và API cụ thể.

## 25. Backup phải khôi phục được, không chỉ tồn tại

Một dòng:

```sh
cp "$destination" "$destination.bak"
```

có thể tạo backup nhưng không chứng minh:

- Backup là snapshot nhất quán với concurrent writer.
- Backup path không bị overwrite bởi run sau.
- Metadata/ACL/owner cần thiết đã được giữ.
- Backup có quyền truy cập phù hợp.
- Có đủ disk space/retention.
- Restore được trên target runtime.
- Recovery process biết chọn version nào.

**Review cần nêu rollback procedure và một phép thử restore trên fixture**, không chỉ yêu cầu “thêm `.bak`”.

## 26. Shell `trap`: cleanup khi thoát có điều kiện

Một mẫu thực hành **chỉ dùng với thư mục tạm mà chính script tạo**, không phải template bảo mật tuyệt đối:

```sh
#!/bin/sh
set -eu
umask 077

temp_root=${TMPDIR:-/tmp}
case $temp_root in
    /*) ;;
    *) printf 'TMPDIR must be absolute\n' >&2; exit 2 ;;
esac

lab_dir=$(mktemp -d "$temp_root/review-lab.XXXXXXXX") || exit 1

cleanup() {
    original_status=$?
    trap - 0
    case $lab_dir in
        "$temp_root"/review-lab.*)
            if [ -d "$lab_dir" ] && [ ! -L "$lab_dir" ]; then
                if ! rm -r "$lab_dir"; then
                    printf 'Cleanup failed; inspect temporary artifacts\n' >&2
                    [ "$original_status" -ne 0 ] || original_status=1
                fi
            fi
            ;;
        *)
            printf 'Refusing cleanup of unrecognized path\n' >&2
            [ "$original_status" -ne 0 ] || original_status=1
            ;;
    esac
    exit "$original_status"
}

trap cleanup 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'a sample record\n' > "$lab_dir/data.txt"
printf 'Lab created and used a private temporary directory\n'
```

### Review mẫu này

- Chỉ được dùng khi `temp_root` là root **đã được deployment chấp thuận**, không chỉ một path tuyệt đối.
- `mktemp` tạo directory; không dự đoán tên trước.
- Cleanup nhận path do `mktemp` trả về; không dùng `rm -r "$TMPDIR"`.
- `trap` chạy khi shell thoát theo đường đi thông thường; `SIGKILL`, host crash hay mất điện có thể để lại artifacts.
- Trên các shells/OS khác, signal/exit-trap behavior có thể khác; cần test target implementation.
- Nếu có untrusted actor sửa tree/parent, kiểm `-d` và `-L` trước `rm` vẫn có race; cần bảo vệ parent, giới hạn permission và APIs thích hợp.
- Đoạn ví dụ thao tác **chỉ với data thử nghiệm**; với dữ liệu thật, cleanup cần ownership manifest và review riêng.

Đừng biến `trap` thành lý do để duyệt recursive delete một target do user đưa vào.

## 27. Đừng để cleanup xóa hoặc che lỗi quan trọng

Hai lỗi hay gặp:

```sh
# Ví dụ không an toàn:
# trap 'rm -rf "$target"' 0
# trap 'cleanup; echo SUCCESS' 0
```

Lỗi thứ nhất dùng target có thể không được xác minh. Lỗi thứ hai có thể in `SUCCESS` dù operation chính thất bại hoặc cleanup lỗi.

### Khi review

- Cleanup có nhận **chỉ path do job tạo** không?
- Có kiểm target bằng manifest/ownership hay chỉ bằng tiền tố string?
- Có bảo toàn exit status lỗi chính không?
- Cleanup lỗi có được báo nhưng không che lỗi nguyên nhân gốc?
- Script có thể bị abort trước khi gắn trap không?
- Có signal handler cho các interruption dự kiến không?
- Có policy dọn orphan temp khi process bị kill/host reboot không?
- Có retention phù hợp khi cần giữ artifacts để điều tra?

**Cleanup fail có thể làm trạng thái thành PARTIAL/UNKNOWN**, không phải success.

## 28. `trap EXIT`, `trap 0` và các đường thoát bất thường

Trong POSIX sh, trap action cho exit có thể được gắn với condition `0`; trong Bash nhiều ví dụ dùng `EXIT`. Không nên mặc định cùng cú pháp trên Fish, PowerShell, CMD.

### Giới hạn thực tế

- SIGKILL không bắt được.
- `exec` thay process image có thể thay đổi lifecycle cleanup; cần thiết kế trước.
- Subshell/pipeline behavior có thể khác.
- Trap command có thể vô tình chạy code khi biến thay đổi.
- Exit code của cleanup có thể ghi đè nguyên nhân gốc nếu handler không quản lý rõ.
- Dùng signals trong CI/services có thể có grace period rồi force kill.
- Khi ứng dụng crash giữa ghi và commit, phải có recovery policy chứ không chỉ trap.

Một review tốt phân biệt **best-effort cleanup** với **guaranteed rollback**. Trong filesystem ngoài transactional context, không nên hứa rollback tuyệt đối.

## 29. Ghi tệp tạm: stdout, stderr và dữ liệu nhạy cảm

Một script có:

```sh
process_data > "$temp_output" 2> "$temp_error"
```

### Cần xét

- Cả hai paths có thuộc private temporary directory không?
- Quyền truy cập temp outputs/logs thế nào?
- `temp_error` có chứa secrets, database URLs, tokens hoặc file paths nhạy cảm không?
- Parser/exporter có ghi dữ liệu một phần trước khi exit nonzero không?
- Output có thể rất lớn gây hết disk/quota không?
- Process khác có thể đọc tệp trước khi validate không?
- Có xóa debug logs khi thành công nhưng giữ thông tin scrubbed khi thất bại không?
- Có nhu cầu bảo toàn diagnostic evidence khi cleanup không?
- Có phân biệt thư mục forensic/retention với ordinary temp không?

**Không chỉ bảo vệ tệp dữ liệu; stderr và logs cũng là write-set và có thể chứa bí mật.**

## 30. Pipeline và lỗi ghi ra tệp

Ví dụ:

```sh
generate | transform > "$staged"
```

Trong nhiều POSIX shells, exit status pipeline phản ánh command cuối. Nếu `generate` fail nhưng `transform` exit 0, script có thể báo thành công và publish output thiếu.

### Hướng review

- Nếu target là Bash có `pipefail`, cân nhắc bật và test đúng behavior.
- Với POSIX sh thuần, tách stages hoặc dùng orchestration thu từng status riêng khi cần.
- Không thêm `|| true` cho job cần đảm bảo output.
- Đừng in `SUCCESS` chỉ vì file staged tồn tại.
- Trước publish, kiểm status, schema, size và checksum phù hợp.
- Không pipe arbitrary paths qua `xargs` word splitting; dùng structured data/NUL-safe tools khi cần.
- Kiểm cả lỗi mở redirection đích (permission, disk full).

**Một file đã được tạo không chứng minh producer hoàn tất.**

## 31. Kịch bản overwrite bằng redirect trực tiếp

Mẫu cần chặn khi không có policy overwrite:

```sh
# Reviewer thấy:
# export_report > "/srv/reports/current.json"
```

### Các rủi ro

- Truncate output cũ trước khi exporter chạy.
- Output mới có thể rỗng/partial.
- Đường dẫn có thể là symlink.
- Concurrent readers thấy trạng thái chuyển tiếp.
- Quyền mới do shell tạo có thể khác yêu cầu.
- Permission denied có thể tạo lỗi nhưng code wrapper vẫn báo PASS.
- Nếu user có thể điều khiển path, có nguy cơ sửa file ngoài scope.

**Bản sửa nên có staging cùng filesystem, validation và commit có kiểm soát**, hoặc database/object-store atomic transaction nếu môi trường hỗ trợ. Không thay bằng một lệnh `mv` trần rồi cho rằng mọi race được giải quyết.

## 32. Python: temp workspace được quản lý bằng context manager

Một ví dụ thực hành hoàn toàn trong thư mục tạm do Python tạo:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="review-scope-lab-") as temp:
    root = Path(temp)
    stage = root / "stage"
    stage.mkdir()

    output = stage / "result.txt"
    output.write_text("records=3\n", encoding="utf-8")

    assert output.is_file()
    assert output.read_text(encoding="utf-8") == "records=3\n"

    print("Temporary output validated")
```

### Tại sao tốt cho lab?

- Không dùng path production.
- `TemporaryDirectory` cấp workspace unique và dọn theo context.
- Không phải dùng `rm -rf` từ user input.
- Dữ liệu giả, không credential.
- Assertions diễn ra trước cleanup.
- Có thể test `PermissionError`, `OSError` trong sandbox nếu cần.

### Giới hạn

- `TemporaryDirectory` vẫn có thể cleanup lỗi (permissions/handles/antivirus hoặc process crash).
- Nếu file bị leak ra bên ngoài qua symlink/mount hoặc untrusted actor cùng quyền, không thể chỉ dựa vào context manager.
- Assertions trong Python có thể bị vô hiệu khi chạy interpreter với optimization; production validation nên dùng explicit checks/exceptions.
- Đây là **test fixture code**, không phải toàn bộ publish algorithm production.

## 33. Python staging và `os.replace` trong chính temp workspace

Để minh họa “ghi mới rồi thay bản cũ” **chỉ trên dữ liệu giả**:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile
import os

with TemporaryDirectory(prefix="publish-lab-") as base:
    output_dir = Path(base) / "results"
    output_dir.mkdir()

    destination = output_dir / "report.txt"
    destination.write_text("old\n", encoding="utf-8")

    staged = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=".report-",
            suffix=".tmp",
            dir=output_dir,
            delete=False,
        ) as handle:
            staged = Path(handle.name)
            handle.write("new\n")

        if staged.read_text(encoding="utf-8") != "new\n":
            raise ValueError("staged content invalid")

        os.replace(staged, destination)
        staged = None

        assert destination.read_text(encoding="utf-8") == "new\n"
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)

print("Published inside disposable test workspace")
```

### Điều minh họa

- `NamedTemporaryFile` tạo tên và file atomically theo API của platform.
- Staged file nằm **cùng output directory/filesystem** với destination.
- File được đóng trước `os.replace`, quan trọng cho Windows file sharing semantics.
- Content được kiểm trước publish.
- `os.replace` có semantics replace hiện có; ở lab đó là **chủ đích**.
- Cleanup chỉ dành cho staged file do job tạo.

### Không được suy cho production

- `os.replace` không tự chứng minh authorization đối với destination.
- Tính nguyên tử phụ thuộc filesystem/API và không đồng nghĩa crash durability; nếu cần phải có sync/transaction design.
- Không có concurrency/version check trong ví dụ.
- `staged.unlink(missing_ok=True)` là Python 3.8+; chốt runtime.
- Không kiểm owner/ACL, backup hoặc rollback.
- Không chạy đoạn này với destination được ghép từ raw user path.

## 34. Python `tempfile` và permission nuances

Các API đáng biết:

| API | Đặc điểm | Lưu ý |
| --- | --- | --- |
| `TemporaryFile` | Thường tạo temp handle, có thể không có tên ổn định. | Behavior/platform khác; thuận lợi khi không cần reopen by name. |
| `NamedTemporaryFile` | Có tên để dùng bởi process/tool khác. | Close/reopen behavior đặc biệt trên Windows; xóa/ACL cần kiểm. |
| `TemporaryDirectory` | Workspace unique, cleanup theo context. | Không bảo đảm cleanup khi crash/kill. |
| `mkstemp` | Tạo file descriptor và path atomically. | Caller chịu trách nhiệm close/delete. |
| `mkdtemp` | Tạo directory path atomically. | Caller chịu trách nhiệm cleanup. |

Đừng dùng `tempfile.mktemp()` để chọn tên rồi mở sau: đó là **name-only** workflow có race. Khi chạy trên temp root shared/untrusted, vẫn cần xem ACL/parent/object identity.

## 35. PowerShell `New-TemporaryFile` và `try/finally`

Một mẫu trên PowerShell có cmdlet phù hợp:

```powershell
$temp = New-TemporaryFile

try {
    [IO.File]::WriteAllText(
        $temp.FullName,
        "records=3`n",
        [Text.Encoding]::UTF8
    )

    $content = [IO.File]::ReadAllText(
        $temp.FullName,
        [Text.Encoding]::UTF8
    )

    if ($content -ne "records=3`n") {
        throw 'Unexpected temporary output'
    }

    Write-Output 'Temporary output validated'
}
finally {
    if (Test-Path -LiteralPath $temp.FullName) {
        Remove-Item -LiteralPath $temp.FullName `
            -Force -ErrorAction Stop
    }
}
```

### Review

- `New-TemporaryFile` tạo file temp, không chỉ sinh tên.
- `-LiteralPath` tránh wildcard expansion cho exact target.
- `try/finally` chạy cleanup khi có lỗi thông thường; không bảo đảm sau force kill/host crash.
- API `WriteAllText` mở theo path lần nữa, tạo cơ hội path race nếu untrusted actor có quyền thay entry; lab giả định temp directory và identity được quản lý.
- `-Force` **không phải authorization guard**, chỉ thay hành vi cmdlet theo provider.
- Việc xóa một temp file do chính lệnh tạo khác xa `Remove-Item -Recurse` trên root do user cung cấp.
- Temp path có thể thuộc OS temp root khác nhau; cần xem ACL và secret policy.
- PowerShell editions khác nhau có encoding/default/command availability khác; dùng API/runtime đúng target.

## 36. PowerShell `-Path` vs `-LiteralPath`

Ví dụ:

```powershell
Remove-Item -Path 'C:\work\report[old].txt'
```

Một cmdlet có thể diễn giải `[]` như wildcard pattern khi dùng `-Path`. Nếu muốn nhắm **chính xác entry có tên đó**, dùng `-LiteralPath` ở cmdlet hỗ trợ.

### Nhưng đừng hiểu sai

- `-LiteralPath` không kiểm file thuộc allowed root.
- Nó không kiểm owner/permissions/authorization.
- Nó không chống tất cả symlink/junction/reparse point races.
- Nó không đảm bảo process không xóa nhầm khi leaf path do user đưa sai.
- `-Force` và `-Recurse` tăng phạm vi tác động; cần review riêng.
- Khi gọi utility không phải PowerShell cmdlet, argument parsing có thể khác.

**Literal path xử lý wildcard semantics, không thay quy tắc bảo vệ dữ liệu.**

## 37. Windows temp roots, ACL và reparse points

Trên Windows, temp root thường phụ thuộc `TEMP`/`TMP`, user account và profile/session.

### Các câu hỏi

- Service chạy bằng account nào, temp path lấy ở đâu?
- Có chắc directory writable và không chia sẻ với principal ngoài policy?
- ACL kế thừa cho temp file có phù hợp không?
- Có reparse points/junctions ở ancestor path?
- Có UNC/share volume nằm ngoài backup/retention scope?
- File đang mở có chia sẻ delete access không?
- `Move-Item` giữa volumes có copy-delete behavior/partial failures không?
- Long path/case/drive-relative semantics có cần xét không?
- Temp data có bị antivirus/indexer/backup đọc không?
- Cleanup có chạy với quyền vừa đủ và được log đúng không?

Không copy nguyên các câu lệnh `/tmp`/`mktemp` từ POSIX sang CMD native rồi coi cùng bảo đảm.

## 38. CMD/batch: temp filename và delayed expansion

CMD không cung cấp một API built-in tổng quát có mức bảo đảm như `mkstemp` cho arbitrary temporary files.

Các pattern dễ lỗi:

```bat
set "TEMPFILE=%TEMP%\job-%RANDOM%.tmp"
```

hoặc:

```bat
set "TEMPFILE=%TEMP%\job-%PID%.tmp"
```

Tạo một **tên** không đồng nghĩa đã tạo atomically với quyền đúng. `%RANDOM%` có không gian giá trị hạn chế; `%PID%` không phải biến chuẩn CMD trong mọi môi trường. Hai jobs có thể va chạm, và `%`/`!` expansions có thể tạo kết quả không mong muốn.

### Hướng tốt

- Dùng PowerShell/.NET/Python secure tempfile API trong job nếu được phép.
- Tạo private workspace per job qua launcher được quản lý.
- Dùng quoted variable assignments và kiểm delayed expansion nếu vẫn có batch glue code.
- Không dùng `del /q "%TEMP%\job*"` làm cleanup “các tệp của tôi” khi những jobs khác có thể trùng.
- Không dùng `cmd /c` trên raw user string để tạo/temp/delete path.
- Test trong một Windows sandbox với dữ liệu giả và kiểm ACL/side effects.

## 39. `sed -i` và “in-place” không có nghĩa ghi đúng một file

Một script có:

```sh
sed -i 's/old/new/g' config.ini
```

có thể dùng temporary file/rename hoặc mechanism khác tùy GNU/BSD/BusyBox implementation. `-i` không phải chuẩn POSIX cho sed và syntax backup suffix có khác biệt.

### Review

- Có làm thay đổi file source trực tiếp không?
- Có giữ ownership/permissions/ACL/xattrs/symlinks đúng yêu cầu không?
- Có backup/recovery trước thao tác không?
- Có mất hard-link relationship hoặc đổi inode không?
- Có thể tạo temp file ở directory nào?
- Có chạy khi disk full và file không ghi đủ không?
- Có file path là symbolic link đến nơi khác không?
- Code có được test trên đúng sed implementation không?

Đối với cấu hình quan trọng, staging + validation + controlled publish thường dễ lý giải hơn một lệnh in-place thiếu kiểm soát.

## 40. Archive extraction cũng là write-set

Ví dụ `tar -xf archive.tar -C "$outdir"` có thể tạo rất nhiều entries, không chỉ một file.

### Rủi ro

- Archive entries có `../` hoặc absolute paths.
- Symlink trong archive khiến bước xử lý sau đi ra ngoài extraction root.
- Overwrite files đã có.
- Path/case collisions trên Windows.
- Device files, permissions, owner metadata và extended attributes.
- Zip bomb/file count/quota exhaustion.
- Concurrent extraction jobs tranh chấp.
- Extractor-specific safety behavior khác theo versions/options.

**Không chỉ validate destination directory; cần xem nội dung archive manifest và extractor safeguards**. Dùng sandbox private, quota và input trust policy; không giải nén archive không tin cậy thẳng vào directory production.

## 41. `find ... -delete` và recursive traversal

Một dòng như:

```sh
find "$workspace" -type f -name '*.tmp' -delete
```

là destructive operation trên phạm vi file tree được duyệt.

### Cần hỏi

- `$workspace` lấy từ đâu? Rỗng/`/`/parent path có được reject không?
- `find` có theo symlink không, theo options nào, trong directory ancestor nào?
- Có mount points/bind mounts đi vào tree không?
- Có file `.tmp` của job khác cùng trong workspace không?
- Có dry-run preview và manifest ownership không?
- Có race giữa `find` liệt kê và xóa không?
- `-delete` có làm thay đổi traversal order/semantics theo tool không?
- Nếu user yêu cầu retention 7 ngày, test `mtime` theo timezone/tool semantics như thế nào?

**Không dùng extension `.tmp` đơn độc làm bằng chứng file do script hiện tại tạo.**

## 42. `rsync --delete` và dấu `/` cuối đường dẫn

`rsync` có semantics về source/destination roots và trailing slashes; `--delete` còn xóa các destination entries không được giữ lại theo sync policy.

### Review bắt buộc

- Source/destination đã được in trong preview có escaping rõ?
- Root nào là sync source, root nào là destination?
- Có remote path hoặc user-controlled destination không?
- Có exclude/include patterns ảnh hưởng delete scope không?
- Có backup/snapshot trước khi sync destructive không?
- Có version của rsync và transfer protocol được chốt không?
- Có khả năng partial transfer/network interruption không?
- Có concurrent writers ở destination không?
- Dry-run có thể lệch actual state do concurrency không?

Một lệnh `rsync --dry-run` là bằng chứng **xem trước có điều kiện**, không là bằng chứng bất biến rằng apply sẽ chỉ chạm đúng các entries đó.

## 43. Git cleanup cũng có thể xóa dữ liệu cá nhân

Những commands như:

```text
git clean -fd
git clean -fdx
git reset --hard
```

có thể ảnh hưởng untracked/ignored files hoặc thay working tree tùy flags và state.

### Reviewer cần xét

- Repository root có chứa generated assets hoặc dữ liệu local không?
- Có đang chạy trong working tree của developer hay ephemeral CI checkout?
- Có submodules/worktrees không?
- Lệnh có được giới hạn vào disposable checkout không?
- Có preview/backup/approval không?
- Có đổi source revision giữa test và cleanup không?
- Script có chạy dưới service account với writable repository ngoài scope không?

**Không copy destructive cleanup từ CI ephemeral checkout sang laptop mà không thay policy.** Ở bài lab này chỉ phân tích cú pháp, không thực thi các commands trên repository.

## 44. Lock file, PID file và chạy song song

Script có thể dùng:

```text
workspace/.job.lock
workspace/.job.pid
```

để ngăn hai jobs ghi cùng output.

### Rủi ro

- Chỉ kiểm “file tồn tại” rồi tạo không atomic.
- PID tái sử dụng làm nhận nhầm owner.
- Lock bị stale khi process crash.
- Lock nằm trên network filesystem với semantics khác.
- Một job dọn lock của job khác.
- Lock path là symlink.
- Locks không bảo vệ được khỏi external process không tuân protocol.
- Cleanup lock trong trap bị bỏ lỡ do kill/host reboot.

### Hướng review

Dùng OS lock hoặc exclusive-create API phù hợp, gắn owner/job identity, timeout và stale-lock recovery policy. Đừng `rm -f "$lock"` từ một biến không kiểm tra khi chưa xác nhận lock đó thuộc job.

## 45. Idempotency: retry không được làm phạm vi tác động phình ra

Một CI/service job có thể được retry tự động sau timeout.

### Cần xem

- Lần đầu đã tạo staging file nào?
- Đích có bị ghi một phần không?
- Lần sau có tìm lại đúng run ID hoặc tạo workspace mới?
- Có version/conditional replace để tránh overwrite kết quả mới hơn không?
- Có xóa tệp thuộc job hiện đang chạy không?
- Backup/manifest có đủ để phục hồi/đối soát?
- Operation có thể bị thực hiện hai lần (đặc biệt append/charge/send) không?
- Status `UNKNOWN` có được đối soát trước retry không?

**Idempotency là thuộc tính nghiệp vụ và state transition**, không phải một flag shell.

## 46. Disk full và lỗi ghi một phần

Trong khi ghi staged file, có thể xảy ra:

- Disk full/quota exceeded.
- I/O error trên network mount.
- Permission thay đổi.
- Process bị kill.
- Output command thất bại sau khi ghi một phần.
- File handle flush/close thất bại.
- Không đủ capacity cho copy+backup cùng lúc.

### Test kỳ vọng

- Không publish file chưa validate.
- Giữ bản output cũ nếu có thể và policy yêu cầu.
- Báo nonzero/partial status đúng.
- Cleanup chỉ own temp objects.
- Có quota/size guard cho input không tin cậy.
- Không in secret partial data vào lỗi.
- Có recovery state nếu staging còn lại.

Đừng chỉ kiểm exit code của thao tác cuối `mv`; producer có thể đã fail từ trước.

## 47. Crash durability, consistency và atomicity

Ba từ này thường bị đánh đồng:

| Thuật ngữ | Câu hỏi |
| --- | --- |
| **Atomic visibility** | Reader thấy bản cũ hoặc bản mới, hay thấy file đang ghi dở? |
| **Crash durability** | Sau mất điện, dữ liệu/metadata đã commit có tồn tại không? |
| **Consistency** | Schema và nhiều files có cùng version/transaction không? |
| **Isolation** | Concurrent writers/readers có can thiệp trạng thái nhau không? |

`os.replace` hoặc rename cùng filesystem có thể giúp atomic visibility của **một entry**, nhưng không tự đảm bảo durability/consistency của tập files. Với dữ liệu cần crash durability, cần có giải pháp `fsync` file và directory khi OS/filesystem/API hỗ trợ, hoặc transaction của database/object store.

**Review phải ghi rõ guarantee nào thực sự cần**, không yêu cầu một atomic rename giải quyết mọi vấn đề.

## 48. Shell quoting là bắt buộc nhưng chưa đủ

Một command:

```sh
rm -r -- "$target"
```

giữ `$target` thành một argument khi shell expansion và có option terminator ở tools hỗ trợ, nhưng **không kiểm target là gì**.

### Bẫy thường gặp

- `target` rỗng hoặc chưa set.
- Target trỏ tới root/workspace parent.
- `--` không được utility implementation hỗ trợ.
- Target là symlink, mount hoặc directory được thay sau check.
- User khác cung cấp path nhưng không được authorization.
- Filename chứa newline/control chars làm preview khó đọc.
- Script dùng `for f in $(find ...)` làm vỡ argument boundaries.
- Glob mở rộng quá nhiều files ngoài dự kiến.

Quoting giải quyết **parsing dữ liệu thành arguments**, không tự giải quyết authorization hoặc TOCTOU.

## 49. Cleanup theo manifest ownership, không theo tên đuôi

Thay vì dọn:

```text
mọi file *.tmp trong shared workspace
```

hãy thiết kế:

```text
operation_id
trusted_root_identity
allocated_temp_directory_identity
created_entries / exact handles
creation_time
owner/job identity
expected output artifact
cleanup_status
```

### Ý nghĩa

- Chỉ những objects được job tạo mới thuộc cleanup.
- Orphan scanner có thể có retention/quarantine riêng.
- Một file có đuôi `.tmp` của job khác không bị xóa.
- Nếu job crash, manifest giúp recovery/inspection.
- Log không cần lộ secret filenames nếu các identifiers được ánh xạ nội bộ.

Manifest vẫn là **dữ liệu cần xác minh**, không nên được `eval` hoặc dùng làm danh sách raw paths đưa vào destructive commands mà không kiểm object identity tại apply time.

## 50. Review process exit status và hậu điều kiện

Một script có thể in:

```sh
printf 'SUCCESS\n'
```

sau khi ghi file, dù không kiểm command ghi có trả lỗi.

### Acceptance criteria tốt

- Command tạo dữ liệu thực sự exit theo contract.
- Stage content đã được kiểm.
- Operation publish/rename hoàn tất.
- Destination đúng object/path/identity và schema.
- Backup/rollback state hợp lệ nếu cần.
- Cleanup thành công hoặc report rõ artifacts còn sót.
- Không có out-of-scope writes.
- Không có secret leakage trong logs.
- Exit status của wrapper phản ánh failure/partial state.
- Monitoring/audit record giữ được operation ID và revision.

**Một thông báo SUCCESS là output của chương trình, không phải bằng chứng độc lập về hậu điều kiện.**

## 51. Bước 1 review: xác định tài sản và quyền

Trước khi xem shell syntax, lập mô hình:

| Câu hỏi | Ví dụ câu trả lời đạt | Nếu chưa rõ |
| --- | --- | --- |
| Công việc có mục đích gì? | Tạo báo cáo từ input read-only. | Không thể đánh giá write-set. |
| Ai chạy script? | Service account riêng cho job. | Cần identity/permission mapping. |
| Trusted root ở đâu? | Workspace root từ deployment config. | Không chấp nhận path input tùy ý. |
| Có được overwrite không? | Chỉ report artifact của cùng job, nếu version khớp. | Yêu cầu conflict policy. |
| Có được xóa không? | Chỉ temp objects do job tạo. | Không chấp nhận recursive cleanup. |
| Có được đổi metadata? | Không `chmod`/`chown` data source. | Phải review permission delta. |
| Dữ liệu nhạy cảm? | Chỉ synthetic; production output có classification. | Không log/dump temp tùy tiện. |
| Phải khôi phục gì? | Bản report cũ còn khi validation fail. | Yêu cầu recovery design. |

Một `allowed root` được định nghĩa rõ giúp reviewer kiểm **scope**; một “thư mục bất kỳ mà người dùng chọn” không phải policy đủ chặt.

## 52. Bước 2 review: tìm tất cả ghi/xóa gián tiếp

Đọc code theo các loại nguồn:

- Shell redirections, here-docs vào file, process substitutions.
- `tee`, `cp`, `mv`, `rm`, `install`, `mkdir`, `touch`, `chmod`, `chown`.
- `find -exec`, `find -delete`, `xargs`, archive extraction.
- `sed -i`, Perl/Python in-place helpers, code generator.
- PowerShell `Set-Content`, `Out-File`, `Copy-Item`, `Move-Item`, `Remove-Item`.
- CMD `del`, `erase`, `rmdir`, `copy`, `move`, output redirection.
- Python `open(..., "w")`, `Path.write_text`, `shutil.rmtree`, `os.replace`.
- Dependency managers, build tools, compilers, package caches.
- Debug logging, temp files, crash dumps và lock files.

### Quan trọng

Static keyword search chỉ là **bước hướng dẫn điều tra**. Lệnh có thể nằm trong variable, function, wrapper hoặc tool được gọi; ngược lại, một từ như `rm` có thể chỉ là comment. Cần theo dataflow và execution paths.

## 53. Bước 3 review: lần theo nguồn của mỗi đường dẫn

Một path từ code có thể đến từ:

```text
CLI argv → shell expansion → variable assignment
        → normalize → join root → command invocation
```

Hoặc:

```text
Environment variable → config fallback → relative path
        → cwd → redirection
```

### Điểm cần đánh dấu

- Input có thuộc user trust boundary nào?
- `root` do ai cung cấp; có thể bị override bởi env/CI không?
- Đã reject empty/missing input chưa?
- Có xử lý absolute path/`..`/drive-relative path không?
- Có dùng wildcard/glob hoặc string concatenation thay parser không?
- Có kiểm existence/type/owner/ACL trước write không?
- Có chính sách symlink/junction/mount rõ không?
- Có kiểm lại trong transaction/object handle khi có concurrency không?
- Command cuối có nhận exact args hay bị shell parse lại qua `eval`/`sh -c`?

**Review phải xét đường đi của path đến operation**, không chỉ một hàm validate riêng lẻ.

## 54. Bước 4: phân biệt quyền đọc, ghi file và unlink entry

Trên Unix-like:

- Quyền đọc nội dung file thường liên quan read permission của file và traverse permissions trên thư mục cha.
- Ghi nội dung file thường liên quan write permission của file và path resolution.
- Tạo/xóa/rename entry thường liên quan quyền trên **directory cha**.
- Một file read-only có thể bị unlink nếu directory policy cho phép (với các điều kiện bổ sung như sticky bit).
- `chmod`, ACL, MAC/SELinux/AppArmor và mount settings có thể hạn chế tiếp.
- Root/capabilities hoặc Windows token/ACL có semantics riêng.

### Kết luận

Đừng review bằng cách hỏi “file có write bit không?” duy nhất. Một thao tác **xóa tên file** không giống mở file để ghi nội dung; quyền directory và identity là yếu tố quan trọng.

## 55. Bước 5: xác minh object type trước operation

Một path nhìn giống file có thể là:

```text
regular file
directory
symbolic link
hard-link entry
FIFO/socket/device
mount point
Windows junction/reparse point
```

### Hỏi trong review

- Script chỉ được phép thao tác regular files hay cả directories?
- Nếu leaf là symlink, operation xử lý entry hay follow target?
- Nếu parent là link, canonical target có nằm trong allowed root không?
- Nếu target là directory, một lệnh overwrite có thể cư xử khác?
- Nếu là mount point, có được đụng đến data của filesystem khác không?
- Có race giữa type check và open/delete không?

**Không dùng `-e`/`Test-Path` như bằng chứng đủ cho loại object**, đặc biệt khi concurrent actor có quyền thay tree.

## 56. Bước 6: review glob và ranh giới arguments

Một script:

```sh
for f in "$workspace"/*.tmp; do
    ...
done
```

có thể match nhiều file hơn dự tính hoặc xử lý literal pattern nếu không match tùy shell/options.

### Những tình huống phải test

- Workspace có 0, 1 hoặc nhiều matches.
- Tên file chứa spaces, tabs, newline, quotes, backslashes.
- Tên bắt đầu bằng dấu `-`.
- Unicode và case collisions.
- Hidden files có được match không.
- Directory/links có tên kết thúc `.tmp`.
- Symlink entry xuất hiện sau khi glob expanded.
- Tập files thay đổi giữa expand và thao tác.

Nếu mục tiêu chỉ là files do job tạo, **ưu tiên exact names/handles từ manifest**, không quét mọi `*.tmp` trong shared workspace.

## 57. Bước 7: preview phải rõ phạm vi và hậu quả

Một bản preview tốt không chỉ in:

```text
Will delete 17 files
```

mà có thể nêu:

```text
Operation: CLEANUP_JOB_TEMP
Job identity: job-42
Authorized workspace: <trusted-root-id>
Temporary workspace: <validated-object-id>
Objects eligible: 17 entries created by this job
Symlink/junction policy: no traversal
Cross-filesystem policy: prohibited
Backup/retention: none for temp, versioned for published output
Apply status: NOT STARTED
```

### Giới hạn

- Preview là snapshot.
- Không nên in raw paths chứa secrets/control chars ra terminal công khai.
- Count/bytes có thể đổi sau preview.
- Nếu apply cần authorization riêng, preview không thay approval.
- Executor phải tái kiểm identity và policy ở thời điểm thực hiện.

**Không truyền manifest dạng shell string rồi `eval` để apply.**

## 58. Bước 8: error handling có phân loại trạng thái

Một job ghi staged output và publish có thể có:

| Kết quả | Ý nghĩa |
| --- | --- |
| `VALIDATED` | Stage đã hoàn tất và qua checks nhưng chưa commit. |
| `COMMITTED` | Published output đạt các hậu điều kiện đã định. |
| `DENIED` | Authorization/scope không phù hợp, chưa được phép thao tác. |
| `FAILED_PRECOMMIT` | Lỗi trước publish; bản cũ có thể còn theo design. |
| `PARTIAL` | Một số side effects đã xảy ra, chưa hoàn tất. |
| `UNKNOWN` | Bị crash/network timeout, chưa đối soát được. |
| `CLEANUP_PENDING` | Artifacts tạm còn, phải dọn theo policy. |

### Phân loại thực tế

Một command line exit `0` không nên tự được gọi `COMMITTED` nếu checksum/hậu điều kiện không đạt. Một process bị kill không nên được log “No changes made” khi có thể đã ghi partial output.

## 59. Bước 9: concurrency và dữ liệu thuộc nhiều job

Đặt hai jobs chạy đồng thời:

```text
job A → .tmp-A → output/report.json
job B → .tmp-B → output/report.json
```

Hai staging files riêng không tự bảo vệ destination chung.

### Review

- Có ownership rule chọn job nào được publish không?
- Có lock/conditional revision check không?
- Nếu A publish sau B, có làm mất kết quả mới hơn không?
- Có object-store conditional write hoặc DB transaction không?
- Nếu hai jobs cùng cleanup một shared temp dir, một job có thể xóa file của job kia không?
- Nếu job retry, idempotency key/operation ID nào giữ tính nhất quán?
- Có test interleavings có thể xảy ra không?

**An toàn của temp directory và an toàn của publish là hai bài toán khác nhau.**

## 60. Bước 10: chọn runtime test phù hợp threat model

Một testcase trên laptop có quyền admin **không đại diện** một service account trong container hoặc Windows service.

### Test nên chốt

- Shell/interpreter version, execution flags.
- UID/GID hoặc Windows account/token.
- CWD và environment (`HOME`, `TMPDIR`, `PATH`, `TEMP`).
- Filesystem type và mount options.
- Symlink/reparse point support.
- Source/destination cùng filesystem hay không.
- Quyền trên directories cha.
- Input files và output conflicts.
- Cleanup behavior sau exit code khác 0.
- Concurrent writers khi có.
- CPU/disk quota/timeout.
- Logging policy và secret exposure.

Một test PASS chỉ có giá trị trong **ma trận đã chạy**, không chứng minh tất cả target systems.

## 61. Test fault injection thay vì chờ production hỏng

Nên có một tập lỗi được mô phỏng bằng dữ liệu giả:

| Injection | Hậu điều kiện mong muốn |
| --- | --- |
| Input file không tồn tại. | Không tạo output mới, báo nonzero. |
| Output parent không writable. | Không ghi một phần ở nơi khác; báo lỗi. |
| Stage ghi lỗi. | Không publish; file cũ còn theo contract. |
| Validation fail. | Stage không được commit; cleanup/quarantine đúng. |
| Destination exists trái policy. | Denied, không overwrite. |
| Source thay trong lúc copy. | Detect mismatch hoặc báo UNKNOWN, không xóa nguồn. |
| Publish rename fail. | Stage/old output trạng thái rõ, không SUCCESS giả. |
| Cleanup fail. | Report cleanup pending và chỉ giữ own artifacts. |
| Timeout/process killed. | Recovery scanner xác định orphan artifacts. |
| Hai jobs cạnh tranh. | Không mất update hoặc lộ job data. |
| Symlink trỏ ra ngoài. | Không ghi/xóa object ngoài root. |
| Mount boundary bất ngờ. | Denied hoặc policy handling rõ. |

**Dùng sandbox tạm để test**, không dùng permission errors hoặc disk full thật trên production mount làm fixture.

## 62. Static inspection giúp định vị nhưng không thay runtime evidence

Có thể tìm các dấu hiệu:

```text
redirections >
mktemp / tempfile / New-TemporaryFile
rm / del / Remove-Item / shutil.rmtree
mv / Move-Item / os.rename / os.replace
find -delete / rsync --delete / git clean
archive extraction / sed -i
chmod / chown / Set-Acl
trap / finally / cleanup
```

### Giới hạn

- Linter không biết user/tenant policy nếu chưa mô hình hóa.
- Code dynamic có thể dựng operation string sau khi linter đọc.
- Symlink/TOCTOU xảy ra tại runtime.
- Tool subcommands có thể ghi caches ngoài source.
- `set -e` và pipeline status có exceptions.
- Pre-commit hook có thể bị bỏ qua; CI cần gate.
- Tool config/plugins có thể chạy code/ghi cache và cần trust boundary.

Kết luận review cần kết hợp **dataflow, policy và tests**, không chỉ kết quả ShellCheck/PSScriptAnalyzer.

## 63. Đánh giá script Bash/POSIX theo lớp

| Lớp | Ví dụ kiểm | Điều chưa được chứng minh |
| --- | --- | --- |
| Parse | `/bin/sh -n file.sh`. | Runtime commands/paths. |
| Static rules | `shellcheck -s sh file.sh`. | Object authorization. |
| Quoting | Review `"$@"`, `"$path"`, globs. | Symlink/TOCTOU. |
| Error handling | Capture status/pipe behavior. | Durability khi crash. |
| Temp creation | `mktemp -d`, `umask`. | Trusted root/cleanup hoàn toàn. |
| Publish | Stage/validate/replace. | Race-free multi-file transaction. |
| Cleanup | `trap` + ownership guard. | SIGKILL/crash cleanup. |
| Runtime | Temp fixture và injection. | Production đầy đủ. |

Nếu target cần Bash, dùng Bash parser/semantics. Nếu target POSIX sh, tránh Bash-specific `[[ ]]`, arrays, `source` và `pipefail` trừ khi contract nói rõ.

## 64. Đánh giá PowerShell theo lớp

PowerShell thêm một số nguồn nhầm lẫn:

- Pipeline truyền **objects**, không chỉ text.
- `-Path` có thể mở rộng wildcard; `-LiteralPath` dành cho exact path ở cmdlets hỗ trợ.
- `-Force` không phải security review.
- `Remove-Item -Recurse` có blast radius lớn.
- `$ErrorActionPreference` và nonterminating errors ảnh hưởng control flow.
- `try/catch/finally` không bảo đảm khi bị kill.
- `Move-Item`/provider paths có semantics và errors riêng.
- `Set-Content`/`Out-File` có encoding/newline defaults tùy edition.
- ACL/reparse points/long paths/UNC cần chính sách Windows.
- Native commands và cmdlets có exit status khác (`$LASTEXITCODE` và PowerShell errors).

**Không viết test chỉ kiểm `$?` một cách mù quáng**, bởi cách xử lý lỗi của cmdlet/native process khác nhau và lệnh sau có thể thay status.

## 65. PowerShell: lỗi không kết thúc và `-ErrorAction Stop`

Một mẫu review:

```powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    # Chưa thực hiện ghi; đây chỉ là bước đọc metadata.
}
catch {
    Write-Error "Cannot inspect target safely"
    throw
}
```

### Ý nghĩa

- Với cmdlet hỗ trợ, `-ErrorAction Stop` giúp chuyển một số nonterminating errors thành terminating errors để `catch` xử lý.
- `$item` phản ánh object tại thời điểm gọi, **không khóa object identity cho thao tác sau**.
- Message ra log nên redact path/secret nếu cần.
- Native executable có cách báo lỗi khác; `-ErrorAction Stop` trên một cmdlet không tự bắt exit code của mọi native process.
- Không tự xử lý mọi error bằng `Continue` hoặc `SilentlyContinue` nếu ảnh hưởng dữ liệu.
- Nếu kiểm xong rồi `Remove-Item` theo path string, TOCTOU vẫn cần giải pháp kiến trúc.

## 66. Python: `try/finally` và lỗi phát sinh khi cleanup

Một ứng dụng có thể:

```python
temporary = allocate_temporary_resource()
try:
    run_stage(temporary)
    validate_stage(temporary)
    publish_stage(temporary)
finally:
    cleanup_own_temporary_resource(temporary)
```

Đây là **pseudocode thiết kế**, không phải API cụ thể để copy-paste.

### Reviewer cần kiểm

- Cleanup có thể raise exception và che original error không?
- Nếu publish thành công, cleanup có xóa nhầm output đích không?
- Nếu validate fail, stage được quarantine hay xóa?
- Có thể cleanup resource do process khác tạo không?
- Có open file handles chưa close không?
- TemporaryDirectory có chứa mount/symlink đến nơi khác không?
- Process bị SIGKILL/host reboot thì orphan scan hoạt động ra sao?

**Cleanup failure cũng là failure có ý nghĩa**, không nên im lặng và không nên che lỗi gốc.

## 67. CI: ephemeral checkout không phải sandbox tuyệt đối

Trong CI, script có thể chạy với:

- Checkout writable.
- Git credentials hoặc token.
- Network access.
- Shared cache/working directories.
- Mounted service credentials.
- Artifact upload permissions.
- Container volumes hoặc host sockets.

### Review trước khi chạy destructive script

- Job chỉ có quyền `contents: read` nếu không cần ghi repo?
- Untrusted PR có được cấp secrets không?
- `TMPDIR` và artifacts có bị chia sẻ qua jobs không?
- Output stage có nằm trong một temp workspace riêng không?
- Có cleanup chỉ exact owned paths không?
- Có operation nào ghi vào cache keys dùng bởi trusted jobs?
- Có action/plugin do PR kiểm soát chạy code trong setup không?
- Có cần tách quality checks khỏi publish/deploy job không?

**CI không làm lệnh xóa tự động trở nên an toàn**; chỉ giảm một số hậu quả nếu runner/credentials/volumes được cô lập tốt.

## 68. Container, rootless mode và volume mounts

Trong container:

- UID/GID mapping có thể làm files thuộc owner khác trên host.
- `/tmp` có thể nằm trên layer ephemeral, tmpfs hoặc mount riêng.
- Bind mount đưa data host vào directory lexical trong container.
- Container có thể chạy root trong namespace và vẫn có quyền đáng kể trên mounted volumes.
- Image `WORKDIR` có thể khác cwd scripts mong đợi.
- Filesystem có thể readonly trừ một vài writable mounts.
- Mount points có thể chứa production data dù nằm dưới `/app`.
- Environment/secret mounts có lifecycle riêng.

### Câu hỏi bắt buộc

**Script được phép xóa toàn `/app/cache` không?** Chỉ trả lời được sau khi xác minh `/app/cache` là private cache của job và **không phải bind mount chứa dữ liệu bên ngoài**.

## 69. Khi nào phải chặn merge/publish?

Một reviewer nên yêu cầu sửa trước khi triển khai nếu:

- Không rõ trusted root hoặc user được phép chỉ định absolute target bất kỳ.
- Cleanup dùng wildcard hoặc recursive delete trên shared directory.
- Temp file name đoán được và có thể bị attacker/peer tạo trước.
- Dữ liệu nhạy cảm được ghi vào world-readable temp file.
- Source bị xóa trước khi destination được verify trong cross-volume move.
- `>` trực tiếp overwrite tài sản quan trọng mà không có rollback/atomicity policy.
- Lỗi exporter bị che bởi pipeline/`|| true`.
- Symlink/junction/mount boundary không được xử lý theo threat model.
- Concurrent writers có thể overwrite nhau.
- Script tự dùng `sudo`/`chmod 777` để vượt quyền.
- Preview không phù hợp apply hoặc không có review approval cho destructive changes.
- Test chỉ chạy trên production data.
- Báo SUCCESS dù hậu điều kiện chưa được chứng minh.

**Blocker phải mô tả rủi ro và điều kiện khắc phục**, không chỉ nói “code chưa sạch”.

## 70. Viết nhận xét review có thể hành động được

Mẫu nhận xét tốt:

> Dòng ghi trực tiếp vào `report.json` bằng `>` có thể truncate báo cáo cũ trước khi exporter hoàn tất. Đề nghị tạo staged file bằng API cấp tên tạm duy nhất **trong cùng thư mục output đã được cho phép**, kiểm exit status và schema, rồi publish qua replace có kiểm soát. Thêm test exporter nonzero/disk-full để xác minh bản cũ còn và wrapper trả nonzero.

Mẫu thứ hai:

> Cleanup hiện quét `*.tmp` dưới một directory dùng chung, nên có thể xóa file tạm của job khác. Hãy ghi nhận exact temp directory được tạo riêng bởi job và chỉ cleanup các objects thuộc operation ID đó. Thêm test hai jobs chạy đồng thời và orphan-temp recovery.

### Khuôn review

1. **Vị trí source** và đường đi input→operation.
2. **Tài sản bị ảnh hưởng** và điều kiện kích hoạt.
3. **Hậu quả** và mức độ nghiêm trọng có lý do.
4. **Đề xuất sửa** phù hợp platform, quyền, concurrency.
5. **Test nghiệm thu** (kể cả failure).
6. **Giới hạn còn lại** cần theo dõi khi triển khai.

Một nhận xét tốt giúp người viết script biết **cần thay đổi gì để được duyệt**.

## 71. Lab 1 — Lập write-set trước khi đọc lệnh xóa

**Đề bài:** Một script trong CI có các tác vụ:

```text
1. Reads input.csv.
2. Creates .stage/<random>/output.json.
3. Writes build.log using stdout redirection.
4. Copies output.json to results/current.json.
5. Deletes .stage after publish.
6. Runs a package manager that may update its cache.
```

### Yêu cầu

- Xác định **read-set** và **write-set**.
- Chỉ ra một thao tác ghi gián tiếp dễ bị bỏ sót.
- Nêu thông tin còn thiếu trước khi duyệt.

### Đáp án gợi ý

**Read-set:** `input.csv`, script/config, dependencies. **Write-set:** stage directory/file, `build.log`, `results/current.json`, package cache, lock/temp metadata nếu tools tạo. Chưa rõ root/owner của stage, log/cache; chưa rõ policy overwrite `current.json`, identity của CI runner, concurrency và cleanup khi bước 4 fail. Chưa đủ bằng chứng để duyệt nếu những đường dẫn này có thể đụng dữ liệu ngoài scope.

**Bài học:** Một dòng “tạo báo cáo” có thể tạo nhiều filesystem side effects.

## 72. Lab 2 — Nhận diện tệp tạm không an toàn

Đọc mã giả:

```sh
#!/bin/sh
temp_file="/tmp/run-$$.txt"

printf '%s\n' "sample" > "$temp_file"
process_temp "$temp_file"
rm "$temp_file"
```

### Câu hỏi

1. PID có bảo đảm tên chưa tồn tại không?
2. Cleanup cuối có luôn chạy không?
3. File được tạo với permissions nào?
4. Nếu process khác tạo symlink trước thì sao?
5. Đề xuất cách sửa tối thiểu?

### Đáp án

(1) Không. (2) Không khi early exit/crash/signal. (3) Phụ thuộc mode/umask/ACL và redirection, chưa kiểm. (4) Có thể ghi qua symlink đến mục tiêu ngoài ý muốn tùy OS/open behavior. (5) Dùng secure tempfile creation API (`mktemp` với root tin cậy hoặc `mkstemp`), tạo riêng dưới private directory và quản lý lifecycle/cleanup có kiểm, tuyệt đối không dùng `mktemp -u` như lock.

Không chạy snippet này trên host chia sẻ; chỉ là ví dụ để review.

## 73. Lab 3 — Kiểm câu hỏi “target nằm dưới root” ở mức lexical

Python lab chỉ xử lý chuỗi, **không đọc hoặc xóa file**:

```python
from pathlib import PurePosixPath

root = PurePosixPath("/srv/jobs")
targets = (
    PurePosixPath("/srv/jobs/task-42"),
    PurePosixPath("/srv/jobs-archive"),
    PurePosixPath("/srv/jobs"),
    PurePosixPath("/srv/jobs/../secret"),
)

for target in targets:
    # PurePath checks components; does not access real filesystem.
    try:
        relative = target.relative_to(root)
    except ValueError:
        lexical_child = False
    else:
        # A lexical child check must also normalize/reject '..'
        # components according to the input ID contract.
        lexical_child = (
            relative != PurePosixPath(".")
            and ".." not in relative.parts
        )

    print(str(target), lexical_child)
```

### Đáp án cần nắm

- `/srv/jobs/task-42`: lexical child.
- `/srv/jobs-archive`: sibling; reject.
- `/srv/jobs`: root itself; reject nếu policy chỉ cho child.
- `/srv/jobs/../secret`: reject theo component `..` dù path có tiền tố root.

**Giới hạn:** `PurePosixPath` không resolve symlink/mount, không kiểm authorization hoặc TOCTOU. Không dùng riêng phép này để cho phép xóa production.

## 74. Lab 4 — Symlink khiến lexical scope chưa đủ

Trong một Python temp workspace do bài lab tự tạo:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="link-review-") as tmp:
    base = Path(tmp)
    jobs = base / "jobs"
    outside = base / "other"
    jobs.mkdir()
    outside.mkdir()

    link = jobs / "shortcut"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        print("symlink unavailable:", type(exc).__name__)
    else:
        print("link entry in jobs:", link.parent == jobs)
        print("resolved target in jobs:",
              link.resolve().is_relative_to(jobs.resolve()))
```

### Dự đoán

Link entry nằm lexical trong `jobs`, nhưng resolved target thuộc `other`. Không có command `rm`, `rmtree` hoặc ghi vào link target.

### Giới hạn

- `Path.is_relative_to` có trong Python 3.9+.
- Một số Windows/filesystems cần quyền tạo symlink.
- `resolve` là snapshot, không bảo đảm không có TOCTOU sau đó.
- Với code production, dùng policy/hardening theo actual object/file handles nếu threat model cho phép người khác thay tree.

## 75. Lab 5 — Dùng tempfile API trong workspace riêng

Lab Python không phụ thuộc `/srv`, `/etc` hay source data thật:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile

with TemporaryDirectory(prefix="temp-lifecycle-") as tmp:
    root = Path(tmp)
    with NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=root,
        prefix="stage-",
        suffix=".txt",
        delete=False,
    ) as output:
        output.write("records=3\n")
        staged_path = Path(output.name)

    assert staged_path.parent == root
    assert staged_path.read_text(encoding="utf-8") == "records=3\n"
    print("Stage validated; root is disposable test workspace")
```

### Đánh giá

- Temp workspace và file được tạo bằng dedicated APIs.
- Nội dung được validate trước khi kết thúc.
- Context của `TemporaryDirectory` dọn test objects khi bình thường.
- Không tự dùng `rm -rf` với raw user input.
- Một production app cần explicit error handling thay `assert`, checksum/schema và retention policies.
- Nếu stage bị người khác thay bằng link, name-based reopening có race; private directory ACL/ownership vẫn quan trọng.

## 76. Lab 6 — Lỗi trước commit không được thay output cũ

Dùng Python fixture, chỉ ghi vào temp workspace:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile

with TemporaryDirectory(prefix="stage-failure-") as tmp:
    root = Path(tmp)
    dest = root / "report.txt"
    dest.write_text("old-good\n", encoding="utf-8")

    stage = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=root,
            delete=False,
        ) as handle:
            stage = Path(handle.name)
            handle.write("invalid-content\n")

        # Simulate validation failure before commit.
        valid = stage.read_text(encoding="utf-8") == "new-good\n"
        if not valid:
            print("Rejected staged content; no publish performed")

        assert dest.read_text(encoding="utf-8") == "old-good\n"
    finally:
        if stage is not None and stage.exists():
            stage.unlink()
```

### Câu hỏi

Vì sao output cũ vẫn đúng?

**Đáp án:** Staging nằm ở file riêng và **không có bước replace** khi validation fail. Đây là pattern preserve-old-before-commit. Test chưa chứng minh crash durability hoặc concurrent writer safety, nhưng minh họa điều kiện quan trọng: **fail trước commit không nên phá bản đã công bố**.

## 77. Lab 7 — Review cleanup khi job bị ngắt

Không thực thi lệnh xóa; xét timeline:

```text
00:00 job creates private temp directory A
00:01 job writes data.part
00:02 job begins validation
00:03 process receives SIGTERM
00:04 process may exit or be forcibly killed
00:05 stage A still exists or cleanup is incomplete
```

### Nhiệm vụ

1. `trap` hoặc `finally` giải quyết được mọi trường hợp không?
2. Có nên quét mọi `.tmp` trên shared disk để dọn không?
3. Recovery scanner cần những điều kiện nào?
4. Nếu stage còn chứa secret, cần làm gì?

### Đáp án

(1) Không với SIGKILL/crash/reboot và một số failure paths. (2) Không; cần ownership/manifest và trusted root. (3) Cần operation ID, root identity, owner, TTL/retention, object type/ACL, policy với concurrent job, quarantine/dry-run và audit. (4) Hạn chế quyền đọc, mã hóa/secure deletion policy theo threat model và hạn retention; không in stage contents vào logs.

## 78. Lab 8 — So sánh Windows `-Path` và `-LiteralPath` trên giấy

Một PowerShell script muốn dọn chính xác tệp:

```text
C:\workspace\lab\report[old].tmp
```

Reviewer thấy:

```powershell
Remove-Item -Path $candidate
```

### Câu hỏi

- Những ký tự `[]` có thể ảnh hưởng điều gì?
- `-LiteralPath` giải quyết được gì?
- Sau khi đổi sang `-LiteralPath`, còn cần review gì?

### Đáp án

`[]` có thể được xử lý như wildcard pattern với `-Path`; `-LiteralPath` ở cmdlets hỗ trợ truyền tên literal. Nhưng vẫn phải xác minh trusted root, exact job ownership, reparse points/junctions, account/ACL, concurrency, retention và scope của cleanup. **Đừng thực thi `Remove-Item` trên dữ liệu thật trong lab**.

## 79. Lab 9 — Cross-filesystem move không được coi atomic

Phân tích tình huống:

```text
Source:
  /workspace/job-42/export.part  (filesystem A)

Destination:
  /archive/job-42/export.json   (filesystem B)

Events:
  copy starts → 70% bytes written → disk full
```

### Hỏi

1. File đích có thể tồn tại một phần không?
2. Nếu `mv` utility cố chuyển giữa devices, có chắc atomic rename không?
3. Khi nào mới được xóa source?
4. Retry cần ghi nhận state gì?

### Đáp án

(1) Có. (2) Không, có thể copy rồi delete. (3) Chỉ sau khi destination được validate theo content/version/metadata và policy cho phép bỏ nguồn. (4) Ghi operation ID, staged/destination status, checksum/bytes, owner, conflict/overwrite policy và partial failure. Nếu không xác minh được, báo `PARTIAL`/`UNKNOWN` và không tự xóa source.

## 80. Lab 10 — Bài review tổng hợp

**Bối cảnh:** Một job CI xử lý báo cáo, tạo temp bằng tên PID, ghi thẳng `report.json` bằng `>`, gọi lệnh xử lý qua pipeline `| tee log`, rồi dọn `*.tmp` trong shared workspace.

### Yêu cầu

Tạo nhận xét review gồm:

1. Trusted root/write-set.
2. Temp creation/ACL.
3. Truncate trước exporter.
4. Pipeline status handling.
5. Destination overwrite conflict.
6. Cleanup ownership.
7. Symlink/parent traversal policy.
8. CI secret/logging policy.
9. Negative tests và concurrency tests.
10. Điều kiện chấp nhận bản sửa.

### Đáp án định hướng

- **Block** nếu chưa có scope/authorization rõ.
- Dùng private temp directory được tạo atomically trong root được tin cậy.
- Ghi staged output, capture producer status, validate content, publish đúng replace/transaction policy.
- Không dùng shared wildcard cleanup; cleanup chính objects của job.
- Không cấp secrets/permissions không cần cho CI test.
- Thử exporter fail, destination exists, symlink out-of-root, disk-full simulation, two jobs race, SIGTERM và cleanup failure trong workspace giả.
- Nghiệm thu khi bản cũ không bị mất trước commit, file ngoài root không bị sửa, status/report chính xác và recoverable partial state được mô tả.

**Kết luận bài thực hành:** Review tốt không phải thêm `mktemp`/quote vào mọi dòng; nó là việc chứng minh các ranh giới dữ liệu vẫn đúng ở trạng thái thành công, thất bại và chạy đồng thời.

## 81. Bảng chẩn đoán review tệp tạm và phạm vi ghi

| Triệu chứng hoặc dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm/khắc phục |
| --- | --- | --- |
| Hai jobs ghi cùng `/tmp/export.tmp`. | Tên cố định va chạm. | Secure exclusive tempfile allocation, private dir/job. |
| Temp file world-readable. | Mode/ACL tạo file quá rộng. | Tạo atomically với permissions ngay từ đầu, `umask`/ACL. |
| Ghi nhầm file ngoài workspace. | Path lấy raw input hoặc symlink. | Trusted root, object authorization, link policy. |
| Target `/srv/jobs-old` được duyệt. | So prefix string với `/srv/jobs`. | So path components, không dùng startswith. |
| Script xóa cả allowed root. | Target empty/equal-root, thiếu guard. | Reject root equality/empty, child-only policy. |
| `mktemp -u` rồi ghi trúng object lạ. | Name-only check-then-open race. | `mktemp`/`mkstemp` atomically create. |
| Process crash để lại tệp tạm. | Cleanup không chạy khi crash/SIGKILL. | Manifest, orphan recovery, TTL/quarantine. |
| Cleanup của job A xóa stage job B. | Quét wildcard shared temp dir. | Exact ownership/operation-scoped cleanup. |
| `trap` in SUCCESS dù export fail. | Handler che exit status. | Preserve status, report partial/cleanup errors. |
| `rm -r` vượt khỏi temp root. | Path computed sai hoặc tree bị thay. | Trusted root + object-based policy, fail closed. |
| File đích rỗng khi exporter fail. | `>` truncate trước exporter. | Staging + validate + publish. |
| Script report success với file partial. | Bỏ qua producer status/schema. | Capture status/hậu điều kiện, test disk full. |
| `tee` làm pipeline status 0. | Status stage cuối che lỗi trước. | `pipefail` khi hỗ trợ, hoặc thu từng status. |
| Stage đúng nhưng publish sai version. | Concurrent writers ở destination. | Lock/conditional replace/version check. |
| Move giữa volumes làm mất file. | Copy-delete partial và xóa source sớm. | Stage/verify destination trước source cleanup. |
| “Atomic rename” nhưng crash mất output. | Nhầm atomic visibility với durability. | Thiết kế sync/transaction theo FS và yêu cầu. |
| Backup `.bak` bị ghi đè giữa runs. | Không version/retention/authorization. | Backup IDs, snapshot và restore test. |
| `sed -i` đổi inode/permissions. | Implementation dùng temp/rename. | Kiểm OS/tool semantics và metadata. |
| Archive extract viết ngoài root. | Path traversal/link entries trong archive. | Validate manifest, sandbox/quota/extractor safety. |
| `find -delete` xóa temp của job khác. | Filename extension không là owner identity. | Scoped manifest và no-cross-job cleanup. |
| `rsync --delete` xóa nhiều hơn dự kiến. | Sai source/dest root, trailing slash. | Preview exact paths, policy, backup. |
| `git clean` làm mất file local. | Cleanup áp lên working tree không disposable. | Giới hạn ephemeral checkout, approval riêng. |
| `-Path` xóa sai file có `[]`. | PowerShell wildcard expansion. | `-LiteralPath` khi phù hợp, vẫn kiểm scope. |
| Windows service không dọn được temp. | ACL/profile/temp root khác. | Xác định account, temp root, file handles. |
| Windows temp path trỏ ra share khác. | Junction/reparse point/UNC. | Platform-specific identity/volume policy. |
| Process treo khi cleanup. | Open file handles, lock, network mount. | Timeout, resource ownership, recovery. |
| Script dùng `sudo` để sửa lỗi ghi. | Permission model chưa đúng. | Service identity/least privilege theo policy. |
| File `.tmp` chứa token bị log. | Secret classification/cleanup thiếu. | Restrict ACL, redact logs, retention policy. |
| CI job qua lint nhưng xóa production mount. | Container mounts/quyền sai. | Sandbox, readonly mounts, scoped writable dir. |
| `chmod` sau create vẫn lộ vài milliseconds. | File tạo public trước khi hạn chế. | Secure creation/ACL từ đầu. |
| `Path.resolve` PASS nhưng write sai object. | TOCTOU giữa check/use. | Handle-relative APIs, permission design. |
| Preview đúng nhưng apply khác. | Mutable tree/concurrency. | Revalidate object identity tại apply. |
| Hard link khiến file khác cùng đổi nội dung. | Shared inode/object. | Type/link policy, file identity controls. |
| Disk full làm output corrupt. | Partial stage/commit không phân loại. | Validate write/close, fail precommit, recovery. |
| Retry gây append trùng. | Operation không idempotent. | Idempotency key/transaction/version. |
| Cleanup báo “đã dọn” nhưng còn file. | Không kiểm return status/hậu điều kiện. | Capture cleanup results và orphan scanner. |

**Bảng chỉ cung cấp giả thuyết và hướng kiểm chứng.** Reviewer phải đối chiếu quyền, runtime, filesystem và code thật trước khi kết luận nguyên nhân.

## 82. Ba mươi câu hỏi tự kiểm tra và đáp án

### Bài 1 — Phạm vi ghi

**Hỏi:** Vì sao phải lập write-set trước khi duyệt script?

**Đáp án:** Để biết mọi đối tượng có thể bị tạo/ghi/xóa/đổi metadata, kể cả logs, caches và temp; từ đó đối chiếu chính sách được ủy quyền.

### Bài 2 — Redirection

**Hỏi:** `exporter > report.json` có thể làm gì nếu exporter không chạy được?

**Đáp án:** Shell có thể truncate/tạo `report.json` khi mở redirection trước khi thực thi exporter; bản cũ có thể bị phá.

### Bài 3 — Tệp tạm

**Hỏi:** `temp=/tmp/job.tmp` có đủ an toàn khi nhiều jobs chạy không?

**Đáp án:** Không. Tên dễ đoán gây collision và có thể bị precreate/symlink attack tùy permissions.

### Bài 4 — PID

**Hỏi:** Thêm `$$` vào temp filename có bảo đảm độc quyền?

**Đáp án:** Không. PID đoán được, tái sử dụng; không atomically reserve file.

### Bài 5 — `mktemp -u`

**Hỏi:** Vì sao không dùng `mktemp -u` rồi mở file sau?

**Đáp án:** Nó chỉ chọn tên mà không tạo object; có race giữa chọn tên và open/create.

### Bài 6 — `umask`

**Hỏi:** `umask 077` có tự bảo vệ file đã tồn tại với mode quá rộng không?

**Đáp án:** Không. Umask ảnh hưởng quyền cấp khi tạo file theo API, không sửa ACL/mode của object đã có.

### Bài 7 — Temp root

**Hỏi:** Có nên mặc nhiên tin `$TMPDIR` từ mọi caller không?

**Đáp án:** Không. Phải xác minh root từ cấu hình đáng tin, tồn tại, owner/permissions/volume phù hợp.

### Bài 8 — Cleanup

**Hỏi:** `trap` hoặc `finally` có bảo đảm dọn sạch khi SIGKILL hay mất điện không?

**Đáp án:** Không. Cần orphan recovery/TTL và mô hình trạng thái còn sót.

### Bài 9 — Cleanup ownership

**Hỏi:** Có nên dọn mọi `*.tmp` trong shared directory?

**Đáp án:** Không. Extension không chứng minh object do job tạo; cleanup theo private workspace/manifest/identity.

### Bài 10 — Directory permissions

**Hỏi:** Quyền xóa file trên Unix chỉ phụ thuộc write bit của file?

**Đáp án:** Không. Unlink/rename liên quan quyền directory cha và các security policies khác.

### Bài 11 — String prefix

**Hỏi:** Vì sao `path.startswith("/srv/jobs")` không kiểm containment đúng?

**Đáp án:** Nó cho phép sibling `/srv/jobs-old`; cần so các path components.

### Bài 12 — Root equality

**Hỏi:** Vì sao path bằng trusted root thường phải reject trong child cleanup?

**Đáp án:** Vì cleanup chỉ được thao tác children riêng; xóa root có thể xóa toàn bộ workspace.

### Bài 13 — `..`

**Hỏi:** Input `task/../../secret` có nên được ghép thẳng với root?

**Đáp án:** Không. Nếu API chỉ cần job ID, reject path components và xác minh authorization.

### Bài 14 — Symlink

**Hỏi:** Path lexical dưới root có chắc nội dung target cũng dưới root?

**Đáp án:** Không. Symlink/junction trong ancestor có thể trỏ ra ngoài.

### Bài 15 — Hard link

**Hỏi:** Chặn symbolic links có loại bỏ mọi rủi ro cùng object ở tên khác không?

**Đáp án:** Không. Hard links có thể chia sẻ file object trên filesystem hỗ trợ.

### Bài 16 — TOCTOU

**Hỏi:** Một lần `realpath` PASS có chống được race trước `rm` không?

**Đáp án:** Không. Cần thiết kế quyền và API thao tác theo object/handle khi threat model có concurrent writers.

### Bài 17 — Literal path

**Hỏi:** PowerShell `-LiteralPath` giải quyết vấn đề gì?

**Đáp án:** Tránh wildcard interpretation theo parameter ở cmdlets hỗ trợ, không tự kiểm scope hay authorization.

### Bài 18 — Publish

**Hỏi:** Khi nào nên thay direct overwrite bằng staging?

**Đáp án:** Khi cần giữ bản cũ đến khi output mới ghi/validate xong, hoặc cần kiểm soát atomic visibility và failure recovery.

### Bài 19 — Rename

**Hỏi:** Rename cùng filesystem có tự bảo đảm multi-file transaction không?

**Đáp án:** Không. Nó thường chỉ tác động một entry theo API, không tự bảo đảm consistency của nhiều files.

### Bài 20 — Durability

**Hỏi:** Atomic visibility có đồng nghĩa an toàn sau mất điện không?

**Đáp án:** Không. Crash durability cần thiết kế sync/transaction và kiểm filesystem semantics.

### Bài 21 — Cross-device

**Hỏi:** Move giữa filesystem A và B có chắc atomic không?

**Đáp án:** Không. Tool có thể copy rồi xóa, để lại partial state khi lỗi.

### Bài 22 — Source deletion

**Hỏi:** File đích đã xuất hiện có đủ cho phép xóa nguồn không?

**Đáp án:** Không. Cần validate checksum/version/schema/metadata và hậu điều kiện theo contract.

### Bài 23 — Backup

**Hỏi:** Có `report.bak` nghĩa là rollback chắc chắn thành công?

**Đáp án:** Không. Cần consistency, retention, metadata và restore test.

### Bài 24 — Pipeline

**Hỏi:** `producer | tee log` có thể che status của producer không?

**Đáp án:** Có khi shell pipeline không dùng `pipefail` hoặc không thu status từng stage.

### Bài 25 — Archive

**Hỏi:** Vì sao archive extraction cần riêng một bước review phạm vi?

**Đáp án:** Entries có thể chứa `..`, absolute paths, links và rất nhiều files; phải kiểm nội dung archive, root và extractor behavior.

### Bài 26 — Shared temp

**Hỏi:** Một private temp dir có tự giải quyết hai jobs publish cùng `report.json` không?

**Đáp án:** Không. Destination cần concurrency/conditional-commit policy riêng.

### Bài 27 — Container

**Hỏi:** Script chạy trong container có chắc không thể sửa dữ liệu host?

**Đáp án:** Không. Bind mounts, sockets, identities và permissions có thể cấp quyền tác động dữ liệu host.

### Bài 28 — Error handling

**Hỏi:** Có nên in SUCCESS ngay sau lệnh ghi mà không kiểm return status/hậu điều kiện?

**Đáp án:** Không. Có thể có partial write, failure hoặc cleanup pending; success phải được chứng minh.

### Bài 29 — Review blocker

**Hỏi:** Khi nào cần chặn một script dọn data?

**Đáp án:** Khi chưa rõ trusted root/authorization, có recursive delete quá rộng, temp naming/ACL không an toàn, không kiểm recovery hoặc có khả năng vượt scope chưa được xử lý.

### Bài 30 — Quy trình tổng thể

**Hỏi:** Cách review toàn diện nhất cho temp và data mutations là gì?

**Đáp án:** Xác định quyền và write-set → theo path dataflow → kiểm temp allocation/permissions → kiểm symlink/mount/TOCTOU → staging/commit/backup → cleanup/recovery → fault-injection sandbox → xác minh hậu điều kiện và review evidence.

## 83. Checklist review trước khi duyệt script

- [ ] Đã mô tả mục tiêu nghiệp vụ và những gì script được phép thay đổi?
- [ ] Có trusted root rõ, lấy từ deployment config đáng tin?
- [ ] Có phân biệt read-set và write-set?
- [ ] Đã bao gồm stdout/stderr redirection, logs, cache, lock và temp files?
- [ ] Đã xác định process user/account/effective permissions?
- [ ] Không mặc nhiên dùng tài khoản root/admin để sửa lỗi quyền?
- [ ] Có reject input rỗng và path chưa set trước operation?
- [ ] Có reject target bằng root, filesystem root hoặc parent ngoài scope?
- [ ] Có validate user-supplied ID thay vì nhận raw absolute path khi không cần?
- [ ] Có xác minh job/tenant authorization độc lập path containment?
- [ ] Không dùng string-prefix check như security boundary duy nhất?
- [ ] Có xử lý `.`/`..`/absolute/drive-relative path theo đúng OS?
- [ ] Có kiểm symlink/junction/reparse point ở leaf và ancestors?
- [ ] Có chính sách mount/bind mount/other filesystem?
- [ ] Có phân biệt lexical vs resolved path và TOCTOU?
- [ ] Nếu có untrusted concurrent writers, có API/permission design phù hợp?
- [ ] Có xác định file type trước thao tác?
- [ ] Có kiểm file/directory owner, mode/ACL và permissions trên parent?
- [ ] Có kiểm effects của sticky bit, default ACL và service sandbox khi phù hợp?
- [ ] Không dùng tệp tạm tên cố định/dự đoán được trong shared directory?
- [ ] Không dùng `mktemp -u` hoặc `tempfile.mktemp()` để “reserve name”?
- [ ] Có dùng secure exclusive creation API cho temp objects?
- [ ] Temp root có thuộc khu vực được ủy quyền và writable/private?
- [ ] Có đặt permissions bảo vệ data ngay khi tạo?
- [ ] Có xét secrets trong temp, stderr, logs, crash dumps và artifacts?
- [ ] Có temp directory riêng từng job/operation khi phù hợp?
- [ ] Có ghi nhận exact temp files/dir do chính job tạo?
- [ ] Có lifecycle allocate → populate → validate → commit → cleanup?
- [ ] Có cleanup trên normal exit và lỗi phổ biến?
- [ ] Có giữ original error/status khi cleanup fail?
- [ ] Có recovery cho SIGKILL/reboot/partial states?
- [ ] Không cleanup bằng wildcard trên shared directory?
- [ ] Không xóa backups cùng temp files?
- [ ] Có phân biệt staging, published output và recoverable backup?
- [ ] Không ghi trực tiếp bằng `>` vào data quan trọng trước validation?
- [ ] Có capture đúng status của producer/pipelines?
- [ ] Có kiểm schema/bytes/checksum/metadata cần thiết trước publish?
- [ ] Có overwrite/conflict policy với existing destination?
- [ ] Có kiểm source/destination cùng filesystem trước khi giả định atomic rename?
- [ ] Có phân biệt atomic visibility với durability và multi-file consistency?
- [ ] Có kế hoạch disk full/quota/partial write/close error?
- [ ] Khi cross-filesystem copy+delete, có verify destination trước xóa source?
- [ ] Có rollback procedure và restore test trên dữ liệu giả?
- [ ] Có idempotency/operation ID cho retry/duplicate execution?
- [ ] Có concurrency/locking/conditional-replace strategy?
- [ ] Có test exact filenames chứa spaces, newline, Unicode và leading hyphen?
- [ ] Không parse `ls`/`find` output theo dòng cho arbitrary filenames?
- [ ] Có xử lý wildcard expansion của PowerShell `-Path` với `-LiteralPath` khi cần?
- [ ] Có xét PowerShell nonterminating errors và `$LASTEXITCODE`?
- [ ] Có kiểm CMD percent/delayed expansion và lệnh `del`/`rmdir`?
- [ ] Có xem `sed -i`, archive extraction, `rsync --delete` và `git clean` nếu xuất hiện?
- [ ] Có test source missing, permission denied, destination exists?
- [ ] Có test validation fail và đảm bảo published old data còn đúng?
- [ ] Có test cleanup fail/orphan recovery mà không phá dữ liệu thật?
- [ ] Có test symlink/junction/mount boundary theo target OS?
- [ ] Có test two-job race và retry behavior khi cần?
- [ ] Có test process interruption/timeout và kiểm trạng thái sau đó?
- [ ] Các lab có chỉ dùng temp workspace do test sở hữu?
- [ ] CI test job có quyền tối thiểu, không cấp production secrets?
- [ ] Container writable mounts có bị lẫn dữ liệu host/production không?
- [ ] Có manifest/preview trước destructive apply và approval khi cần?
- [ ] Có revalidate identity/policy ở apply time?
- [ ] Logs và reports có phân biệt SUCCESS, DENIED, PARTIAL, UNKNOWN, CLEANUP_PENDING?
- [ ] Có audit operation ID, source revision, tool version, outcome?
- [ ] Có ghi rõ những giới hạn chưa kiểm chứng?
- [ ] Reviewer đã xác minh bản sửa bằng test failure và hậu điều kiện, không chỉ lint PASS?

## 84. Tài liệu tham khảo

Tài liệu cần đối chiếu theo **đúng phiên bản shell, utility, OS, filesystem và security policy**:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): redirections, variables, command execution và exit status.
2. [POSIX `trap`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/trap.html): exit actions và signals theo shell standard.
3. [POSIX `rm`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/rm.html): semantics xóa file/dir.
4. [POSIX `mv`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/mv.html): rename/copy khi move.
5. [GNU Coreutils — `mktemp`](https://www.gnu.org/software/coreutils/manual/html_node/mktemp-invocation.html): temp creation và options.
6. [GNU Coreutils — `rm`](https://www.gnu.org/software/coreutils/manual/html_node/rm-invocation.html): recursive remove flags.
7. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): replace/cross-device behavior.
8. [GNU Findutils Manual](https://www.gnu.org/software/findutils/manual/html_mono/find.html): traversal, link handling và `-delete`.
9. [Python — `tempfile`](https://docs.python.org/3/library/tempfile.html): `mkstemp`, `TemporaryDirectory`, `NamedTemporaryFile`.
10. [Python — `os.replace`](https://docs.python.org/3/library/os.html#os.replace): replace semantics và atomic rename conditions.
11. [Python — `pathlib`](https://docs.python.org/3/library/pathlib.html): path objects, `resolve`, `is_relative_to`.
12. [Python — `shutil`](https://docs.python.org/3/library/shutil.html): move/copy/rmtree và platform behavior.
13. [PowerShell — `New-TemporaryFile`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/new-temporaryfile): temp file creation.
14. [PowerShell — `Remove-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item): literal paths, recursion và force.
15. [PowerShell — `Move-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/move-item): file/provider move semantics.
16. [PowerShell — `about_Try_Catch_Finally`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): error/cleanup control flow.
17. [Microsoft — Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points): Windows junction/link handling.
18. [Microsoft — GetFinalPathNameByHandle](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew): final path từ file handle.
19. [Linux — `openat2(2)`](https://man7.org/linux/man-pages/man2/openat2.2.html): Linux-specific resolution restrictions.
20. [Linux — `unlinkat(2)`](https://man7.org/linux/man-pages/man2/unlink.2.html): unlink relative to directory handle.
21. [Linux — `renameat2(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): rename atomicity và flags.
22. [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): untrusted filesystem paths.
23. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file storage, naming và permissions.
24. [Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): writable layers, ENV, WORKDIR và volumes.
25. [GitHub Actions Security](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): CI tokens và untrusted workflows.

**Giới hạn:** Không có một regex, `realpath` call hoặc `try/finally` đơn lẻ đảm bảo script không vượt phạm vi trong mọi filesystem/OS và threat model. POSIX, Windows, network filesystems, containers và concurrent actors có semantics khác nhau. Các code snippets ở đây là mẫu review/lab nhằm **minh họa invariants**, không phải một thư viện xóa/ghi production đã được audit. Đối với dữ liệu quan trọng, cần security review, permission design, integration tests, recovery/restore test và vận hành theo policy hiện hành.

## 85. Tổng kết

**Kiểm tra tệp tạm và phạm vi thao tác thay đổi dữ liệu là kiểm tra quyền, danh tính đối tượng và các trạng thái thất bại, không chỉ kiểm cú pháp shell.** Reviewer cần lập write-set cho mọi redirection, log, cache, file staging, overwrite, rename, delete và metadata change; đối chiếu từng mục với trusted root, job ownership và authorization. Tệp tạm phải được tạo bằng API an toàn với tên không va chạm và quyền đúng ngay lúc tạo, được validate trước publish, cleanup theo đúng các objects do job sở hữu và có recovery khi crash khiến cleanup không hoàn tất.

Không được nhầm prefix của chuỗi với descendant path, hay lexical scope với object identity. Symlink, hard link, Windows junction, mounts và TOCTOU có thể làm một tên file “trông nằm dưới root” nhưng thực tế tác động dữ liệu khác. Quoting, `-LiteralPath` và canonicalization là các lớp cần thiết trong phạm vi của chúng, nhưng không tự cấp quyền hoặc giải quyết mọi race. Với output quan trọng, tránh truncate trực tiếp; hãy staging, kiểm status/content, publish theo policy và phân biệt atomic visibility, crash durability cùng tính nhất quán khi nhiều writer tham gia. Move giữa filesystems có thể là copy-then-delete và cần đối soát trước khi xóa nguồn.

Một quyết định review đáng tin phải có **mục tiêu và quyền rõ → write-set → path dataflow/type/link/identity → temp/commit/cleanup design → fault-injection trên dữ liệu giả → verify hậu điều kiện và báo cáo chính xác**. Khi không chứng minh được phạm vi tác động hoặc rollback, hãy **fail closed và yêu cầu sửa** thay vì thêm `-Force`, `sudo` hoặc cho phép recursive cleanup rộng hơn. Đó là nền tảng để script tự động hóa thay đổi dữ liệu theo cách kiểm soát được, giải thích được và khôi phục được khi xảy ra sự cố.
