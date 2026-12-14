# Tệp nhạy cảm, symbolic link và đường dẫn không tin cậy

## 1. Một đường dẫn nhìn vô hại có thể chạm tới dữ liệu ngoài dự kiến

Một dịch vụ trong container cho phép người dùng tải tệp lên thư mục `/app/uploads` và tải tệp theo tên. Developer tin rằng chỉ cần ghép `/app/uploads/` với tên người dùng cung cấp là đủ. Kẻ tấn công gửi tên chứa `../` hoặc tạo được một **symbolic link** trong thư mục được ứng dụng đọc. Nếu ứng dụng mở file theo đường dẫn chưa kiểm tra, nó có thể đọc tài liệu nội bộ, cấu hình hoặc dữ liệu nhạy cảm ngoài phạm vi cho phép.

Trong một hệ thống khác, CI tạo image đã ký hợp lệ nhưng vô tình `COPY` một private key vào layer; sau đó xóa file trong lệnh Dockerfile kế tiếp. Layer cũ vẫn có thể chứa bytes nhạy cảm. Ở Kubernetes, quản trị viên nhìn thấy các symlink `..data` trong Secret volume và xóa chúng vì tưởng là tấn công, vô tình làm hỏng cơ chế cập nhật Secret hợp lệ.

Ba tình huống thể hiện nguyên tắc quan trọng của **DEVSECOPS_CONTAINER_SECURITY**: an toàn lưu trữ không chỉ là “đặt file trong container” hay “chmod 600”. Cần kiểm soát **người quyết định đường dẫn**, **cách kernel phân giải symlink/mount**, **dữ liệu được đóng gói và lưu ở đâu**, **quyền chạy thực tế của tiến trình** và **bằng chứng khi có sự cố**.

> **Quy tắc cốt lõi:** Một đường dẫn là *tên* trong namespace có thể thay đổi; nó không tự chứng minh đối tượng mà chương trình mở là file được phép. Với dữ liệu nhạy cảm, hãy phân biệt nguồn đường dẫn, đối tượng sau khi phân giải, quyền truy cập và thời điểm kiểm tra/sử dụng.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt regular file, directory, symbolic link, hard link, mount point và file descriptor.
2. Nhận diện path traversal, symlink following, TOCTOU race, archive extraction, bind mount và log/config secret leaks.
3. Giải thích giới hạn của `realpath`, prefix string check, `O_NOFOLLOW`, directory file descriptor, `openat` và Linux `openat2`.
4. Thiết kế API xử lý tên file từ người dùng mà không ghép tùy tiện thành đường dẫn hệ điều hành.
5. Bảo vệ secrets trong Dockerfile/image layers, runtime mounts, tmpfs và Kubernetes Secret/PersistentVolume.
6. Giải thích vì sao Kubernetes projected Secret volume thường dùng các symlink nội bộ và vì sao mount bằng `subPath` không nhận cập nhật Secret tự động.
7. Áp dụng non-root, quyền UID/GID, read-only rootfs, capabilities, RBAC, NetworkPolicy và hạn chế mount nguy hiểm.
8. Thực hành kiểm tra đường dẫn bằng fixture an toàn, không truy cập hoặc phát tán secrets thật.
9. Tạo checklist phát hành và runbook khi nghi file bị đọc/ghi ngoài phạm vi.

## 2. Threat model: ai kiểm soát tên file, đối tượng file và filesystem?

### 2.1. Nguồn dữ liệu không tin cậy

Đường dẫn có thể đến từ:

- Tham số HTTP như `filename`, `objectKey`, `template`, `documentId`.
- Tên file trong ZIP/TAR hoặc manifest do bên ngoài gửi.
- Plugin, package, artifact build, CI checkout, shared workspace.
- Tên file trên PVC hoặc bind mount do workload khác tạo.
- Cấu hình người dùng, environment variables hoặc metadata database bị thao túng.
- Trường YAML/JSON dùng tham chiếu host path, secret path hoặc file upload.

Không đồng nhất **giá trị cấu hình** với dữ liệu đáng tin: một biến môi trường hay record database vẫn có thể chịu ảnh hưởng từ upstream không đáng tin.

### 2.2. Tài sản phải bảo vệ

| Tài sản | Ví dụ | Nguy cơ nếu sai đường dẫn/quyền |
|---|---|---|
| Credentials | API key, service token, SSH key, signing key | Lộ, bị tái sử dụng, push image trái phép |
| Cấu hình | Registry auth, DB connection config, TLS CA/client key | Mất bí mật hoặc bị thay cấu hình |
| Dữ liệu nghiệp vụ | Hồ sơ khách hàng, tài liệu, uploads | Đọc/ghi trái thẩm quyền |
| Runtime sockets | Docker/containerd socket, Unix sockets | Có thể tạo quyền điều khiển runtime quá mức |
| Host paths | `/etc`, `/proc`, `/sys`, node logs | Rủi ro truy cập host và container escape nếu thiếu kiểm soát |
| CI/cache | Artifacts, build context, workspace mounts | Secret leak, cache poisoning, supply-chain compromise |
| Image layers | Từng layer OCI, build history, cache | Secret vẫn tồn tại dù file đã bị xóa ở layer sau |
| Backup/snapshot | PV snapshots, object store versions, archives | Retention ngoài vòng đời tệp hiện hành |

### 2.3. Ba tác động cần phân biệt

- **Unauthorized read:** đọc file ngoài thư mục được cấp hoặc đọc secrets không thuộc quyền.
- **Unauthorized write/replace:** ghi đè cấu hình, đổi nội dung data, làm hỏng file, tạo symlink để ghi sang đối tượng khác.
- **Confused deputy:** một process có quyền cao thực hiện thao tác file thay người gọi không có quyền, do tin tên đường dẫn từ người gọi.

Thiết kế phải kiểm soát cả **đọc**, **ghi** và **thay thế**; một biện pháp chỉ chặn đọc không mặc định chặn ghi.

### 2.4. Ranh giới tin cậy

~~~mermaid
flowchart TD
  USER["HTTP/API input: untrusted file name"] --> APP["App process: UID/GID"]
  APP --> VFS["Linux VFS path resolution"]
  VFS --> RO["Image read-only layers"]
  VFS --> RW["Writable container layer"]
  VFS --> MNT["Bind mount / volume / PVC / tmpfs"]
  MNT --> HOST["Node or remote storage boundary"]
  SA["Kubernetes Secret/CSI projection"] --> MNT
  CI["CI build context/artifacts"] --> RO
~~~

Các quyền và namespace của kernel giúp hạn chế một process, nhưng nếu cấp `privileged`, hostPath nhạy cảm, root UID với capabilities quá rộng hoặc Docker socket, mức độ ảnh hưởng có thể tăng rất mạnh.

## 3. Nền tảng Linux: path, inode và file descriptor

### 3.1. Path là tên, inode đại diện đối tượng

Ví dụ:

~~~text
/srv/data/reports/2027-summary.txt
       |       |             |
    directory directory    filename
~~~

Kernel tra cứu từng thành phần của đường dẫn trong namespace filesystem và mount hiện tại. Một pathname có thể trỏ tới inode khác theo thời gian do rename, unlink, bind mount hoặc symlink changes. Một **file descriptor (FD)** đã mở thường tham chiếu một đối tượng đã chọn và không tự chuyển sang inode khác chỉ vì tên file bị đổi.

Điều đó tạo khác biệt quan trọng giữa:

~~~text
Check name → filesystem may change → open name again
Open trustworthy FD → validate/use that same FD
~~~

### 3.2. Symlink là gì?

Symbolic link là một directory entry có nội dung biểu thị đường dẫn tới đối tượng khác. Nó có thể dùng target **tương đối** hoặc **tuyệt đối**.

~~~text
/safe/uploads/latest.txt -> report-27.txt
/safe/uploads/config    -> /etc/sensitive.conf
/safe/uploads/escape    -> ../../restricted/target
~~~

Đây chỉ là ví dụ giả. Symlink không cần target tồn tại tại thời điểm tạo; liên kết đứt (*dangling link*) cũng có thể tồn tại.

### 3.3. Hard link khác symlink

Hard link là tên thứ hai trỏ tới **cùng inode** trên filesystem cho phép; nó không lưu một chuỗi target path như symlink. Một `O_NOFOLLOW` không loại bỏ hard links vì file đích vẫn là regular file. Thông thường hard link không vượt filesystem; Linux có các quy tắc bảo vệ tạo hard link theo ownership và quyền.

**Hệ quả:** một file có thể xuất hiện ngay trong thư mục cho phép nhưng vẫn cùng inode với dữ liệu ngoài đó qua hard link. Nếu vùng ghi do attacker kiểm soát, đừng nghĩ chặn symlink tự động giải quyết mọi dạng alias/ownership problem.

### 3.4. Mount point là một ranh giới khác

Bind mounts, volumes và Kubernetes PVCs có thể khiến đường dẫn trong container dẫn tới storage thực ở node hoặc hệ thống ngoài. Một path nhìn giống `/app/data` không cho biết data nằm ở overlay writable layer, tmpfs, PVC hay host directory.

Không sử dụng thao tác `realpath` trong container rồi suy rằng đã nhìn thấy cấu trúc host storage vật lý. Path namespace và mounts có thể khác giữa host, container và Kubernetes node.

## 4. Path traversal: nguy cơ từ `..`, separator và normalization

### 4.1. Ví dụ dễ mắc

~~~python
# ANTI-PATTERN — chỉ để phân tích, không dùng trong ứng dụng thật.
def unsafe_get_path(root: str, requested_name: str) -> str:
    return root + "/" + requested_name

# requested_name = "../../private/config.json"
~~~

Nếu endpoint đọc/gửi file theo chuỗi trên, `..` có thể đưa đường dẫn ra khỏi thư mục dự kiến. Khi thao tác trên URL, API path decoding, Unicode normalization và platform-specific separators có thể tạo biến thể. Không dựa trên việc cấm một chuỗi thô duy nhất như `../`.

### 4.2. Prefix string check là anti-pattern

~~~python
# ANTI-PATTERN — chỉ so chuỗi, có thể bị nhầm prefix.
def weak_guard(base, requested):
    candidate = base + "/" + requested
    return candidate.startswith(base)
~~~

Nếu `base=/srv/data` thì `/srv/data-evil/file` cũng bắt đầu bằng cùng chuỗi, nhưng không thuộc directory đó. Một thao tác `normpath` có thể sửa tình huống `..` đơn giản nhưng **không khóa đối tượng** nếu symlink hoặc rename thay đổi.

### 4.3. Check `realpath` có giới hạn

`realpath`/`Path.resolve` có ích cho **phân tích và validation tĩnh**, nhưng mô hình:

~~~text
realpath(candidate) nằm trong root?
  → trước lúc open: attacker đổi symlink/rename
  → open(candidate) chọn file khác
~~~

có thể mắc **time-of-check to time-of-use (TOCTOU)**. Do đó không coi `realpath + startswith` là bảo vệ hoàn chỉnh khi thư mục có thể bị ghi bởi đối thủ.

### 4.4. Ưu tiên identifier thay đường dẫn tùy ý

Thay vì để người dùng nhập:

~~~text
GET /download?path=../../sensitive
~~~

API nên dùng:

~~~text
GET /documents/8d4f...      (opaque document ID)
~~~

Server ánh xạ ID tới record được cấp quyền và một **storage key do server sinh**, áp authorization theo tenant/user, rồi truy cập storage qua API/bound directory không chấp nhận đường dẫn tùy ý. **Đổi tên thành ID không tự thay authorization check**.

### 4.5. Các lớp validation cần có

1. Chuẩn hóa ở đúng tầng (URL decode tại biên, Unicode policy, route parsing).
2. Quy định tên file được phép, giới hạn độ dài, reject `/` và `\\` nếu API chỉ nhận basename.
3. Không chấp nhận `.`, `..`, absolute paths hoặc embedded NUL.
4. Không dùng user input để chọn root storage hoặc path tới secret.
5. Dùng filesystem API có ranh giới tin cậy, không reopen bằng path sau khi đã check.
6. Authorization gắn với **object ID và principal**, không chỉ nằm trong thư mục.
7. Đặt giới hạn file size, file type/content và quotas theo threat model.

## 5. Symbolic link: nhận diện, sử dụng hợp lệ và rủi ro

### 5.1. Symlink có thể xuất hiện hợp lệ

Linux, package managers, container images và Kubernetes projected volumes đều sử dụng symlink. **Không thể kết luận mọi symlink đều độc hại**:

- Một symlink được tạo trong read-only image bởi publisher được kiểm tra.
- Symlink bản phát hành hiện hành trong directory do root/ops sở hữu.
- Kubernetes Secret/ConfigMap projection dùng `..data` cho atomic updates.
- Một symlink trong workspace được quản lý bởi tooling tin cậy.

Việc có được **theo** symlink hay không phụ thuộc origin, quyền sửa và phạm vi truy cập.

### 5.2. Symlink attack trong thư mục attacker có thể ghi

Giả sử process privilegi­ged ghi file kết quả theo basename do người dùng chọn trong một directory mà user có quyền thay entries. Nếu file đích bị thay thành symlink đến một cấu hình quan trọng, chương trình mở `O_TRUNC` có thể ghi sai đối tượng.

Không cần khởi tạo attack thật để hiểu: **vấn đề là chương trình giải quyết một tên có thể bị thay đổi, không phải symlink có tên “đáng ngờ”**.

### 5.3. `lstat` khác `stat`

| API | Thường xem đối tượng gì? | Điểm cần lưu ý |
|---|---|---|
| `stat(path)` | Theo symlink tới target | Có thể trả metadata target |
| `lstat(path)` | Bản thân symlink entry | Không khóa kết quả khỏi race |
| `readlink(path)` | Chuỗi target của symlink | Không tự xác minh target đáng tin |
| `open(path)` | Mở đối tượng sau path resolution | Có thể theo symlink nếu không hạn chế |
| `fstat(fd)` | Inode/object của FD đã mở | Gắn với cùng FD thay vì check một path rồi reopen |

### 5.4. Chặn symlink cuối đường dẫn chưa đủ

Trên Linux, `O_NOFOLLOW` trong `open` ngăn **thành phần cuối** là symlink được theo, trong các tình huống chuẩn. Nó **không tự ngăn** một symlink nằm ở directory trung gian:

~~~text
/safe/root/link-dir/report.txt
           ^
       intermediate symlink
~~~

Muốn kiểm soát đường đi cần xác minh/khóa **từng directory component** bằng directory FDs, hoặc dùng API như Linux `openat2` với flags resolution thích hợp.

### 5.5. Hard links, mount points và special files

Chặn symlinks không đủ để kiểm soát:

- Hard link alias tới inode nhạy cảm.
- Mount point/bind mount dẫn ra storage khác.
- FIFO, Unix socket, device node hoặc procfs file với semantics không phải regular file.
- `/proc/self/fd/...` là các *magic links* trên Linux, có hành vi đặc biệt.

Nếu API mong đợi regular file, **kiểm tra loại inode bằng `fstat` trên FD đã mở**; mở với các flags hạn chế, trong một root do server kiểm soát.

## 6. TOCTOU: vì sao “kiểm tra trước khi dùng” có thể thất bại

### 6.1. Trình tự không an toàn

~~~text
T0: App kiểm tra /data/request/report.json bằng lstat/realpath
T1: Tác nhân có quyền ghi thay entry/symlink bằng rename
T2: App mở lại /data/request/report.json bằng open
T3: FD không còn trỏ tới inode app đã kiểm tra
~~~

Không cần timing cố định để mô hình race nguy hiểm. Một process đối thủ có thể thay đổi names trong directory mà nó sở hữu trong khoảng giữa check và use.

### 6.2. Chuyển từ path-based sang FD-based

Ý tưởng tốt hơn:

~~~text
Open trusted directory FD
  → resolve tên tương đối theo directory FD với các flags giới hạn
  → fstat chính FD đó
  → read/write qua FD đã xác nhận
~~~

Không reopen bằng pathname sau khi đã kiểm tra FD. Có thể dùng `openat`/`openat2` trên Linux hoặc API tương đương theo OS/runtime.

### 6.3. File descriptor giúp gì, không giúp gì?

FD giúp tránh đổi mục tiêu do rename của **tên file sau khi mở**, nhưng nó **không ngăn** tác nhân có quyền ghi **trực tiếp vào cùng inode** thông qua FD/hard link khác, và không tự bảo vệ dữ liệu khỏi các race application-level. Muốn dữ liệu bất biến cần trusted ownership, quyền truy cập, version/etag/digest hoặc snapshot strategy thích hợp.

### 6.4. Không coi testing race là bằng chứng an toàn tuyệt đối

Một test nhỏ có thể không tái hiện TOCTOU vì scheduler/CPU tình cờ không xen kẽ đúng lúc. Security design dựa vào ranh giới ở **system call**, không vào xác suất “chưa thấy race trong 1.000 vòng”.

## 7. Linux APIs: chặn đường dẫn vượt ranh giới an toàn

### 7.1. Phân loại biện pháp

| Biện pháp | Tác dụng | Giới hạn |
|---|---|---|
| Basename allowlist | Từ chối `/`, `..`, chars không hợp lệ | Không chống directory entry đã bị thay |
| `realpath` / resolve | Quan sát canonical path tại thời điểm check | TOCTOU nếu open lại path |
| `open(..., O_NOFOLLOW)` | Ngăn theo symlink ở **final component** | Không chặn intermediate symlink |
| `O_DIRECTORY` | Yêu cầu FD trỏ directory | Không tự khóa parent trust boundary |
| `openat(dirfd, name, flags)` | Resolve tương đối directory FD | Phải giới hạn traversal trên từng thành phần |
| `openat2` resolution flags | Kernel-enforced path resolution constraints | Linux/kernel/library support và semantics phải được chọn đúng |
| `fstat(fd)` | Kiểm tra đối tượng FD đang dùng | Không thay quyền/ACL, không ngăn ghi vào cùng inode từ bên khác |
| POSIX UID/GID/ACL, mount flags | Giảm quyền đọc/ghi và tác động | Không sửa logic authorization sai ở application |

Các API không phải “một hàm thần kỳ” khiến mọi đường dẫn an toàn. Chúng cần **thư mục gốc đáng tin**, ownership đúng và threat model về những tiến trình có thể sửa directory tree.

### 7.2. Mở basename tương đối directory FD

Ví dụ Python trên Linux/POSIX có `dir_fd`:

~~~python
import os
import stat


def open_regular_file_by_basename(directory_fd: int, name: str) -> int:
    # Chỉ cho phép một basename, không có path separators.
    if not name or name in {".", ".."}:
        raise ValueError("invalid basename")
    if "/" in name or "\\" in name or "\x00" in name:
        raise ValueError("path separators or NUL forbidden")

    # Fail closed trên platform không hỗ trợ O_NOFOLLOW.
    if not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError("O_NOFOLLOW not supported")

    flags = os.O_RDONLY | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    fd = os.open(name, flags, dir_fd=directory_fd)
    try:
        mode = os.fstat(fd).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError("not a regular file")
        return fd
    except BaseException:
        os.close(fd)
        raise
~~~

Trong ví dụ, `directory_fd` **phải được mở và sở hữu từ một trusted directory**. Người gọi đóng FD trả về sau khi đọc xong. Code minh họa **không thay thế** authorization theo document ID/principal, không tự loại hardlinks và không xác minh loại filesystem. Nếu directory có quyền ghi bởi đối thủ, cần chiến lược ownership/khóa riêng cho nghiệp vụ.

### 7.3. Nhiều thành phần thư mục

Nếu policy cần nhận paths tương đối sâu, có thể xử lý từng component:

1. Reject absolute path, empty components, `.`, `..`, NUL và separators lạ theo OS.
2. Mở root directory được tin, có `O_DIRECTORY` và `O_NOFOLLOW` ở vị trí phù hợp.
3. Duyệt từng subdirectory bằng `openat(parent_fd, component, O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)`.
4. Mở component cuối bằng flags phù hợp với loại file và read/write mode.
5. Kiểm tra inode bằng `fstat` và xử lý trên **FD đã mở**, không open path lại.

**Cẩn trọng:** trusted root có thể được cung cấp qua FD của supervisor thay vì resolve một chuỗi absolute path chứa ancestors không kiểm soát. Nếu một thư mục bị đối thủ đổi tên/di chuyển trong lúc duyệt, FDs vẫn trỏ đối tượng cũ; với yêu cầu “mọi traversal luôn ở dưới root tại thời điểm resolve” và mount boundary nghiêm ngặt, xem `openat2` và chiến lược quản trị directory permissions.

### 7.4. Linux `openat2`

Linux `openat2` (kernel 5.6 trở lên) cho phép giới hạn resolution bằng `open_how.resolve`, ví dụ:

- `RESOLVE_BENEATH`: hạn chế path resolution thoát ra ngoài directory FD gốc.
- `RESOLVE_IN_ROOT`: xử lý directory FD như root cho lookup, với semantics riêng.
- `RESOLVE_NO_SYMLINKS`: cấm phân giải symlink trong path.
- `RESOLVE_NO_MAGICLINKS`: cấm magic-link resolution (ví dụ một số `/proc/.../fd`).
- `RESOLVE_NO_XDEV`: không vượt mount points trong lookup (bao gồm bind mounts); có thể gây lỗi cho các cấu trúc mount hợp lệ.

Đừng tự ghép `RESOLVE_BENEATH` và `RESOLVE_IN_ROOT` mà chưa xem tài liệu/kernel version; chúng có ý nghĩa khác nhau và khả năng kết hợp bị giới hạn. Dùng một thư viện/wrapper được audit và có tests cho openat2 nếu language runtime không expose API ổn định.

### 7.5. Error handling phải fail closed

Kernel có thể trả `ELOOP` khi link resolution bị chặn, `EXDEV` khi policy cấm escape/mount crossing, `EAGAIN` trong một số tình huống race resolution và `ENOENT` khi entry không tồn tại. App nên **từ chối hoặc retry có giới hạn theo thiết kế**, không fallback sang `open(path)` không có bảo vệ. Không đưa raw internal paths hoặc inode metadata vào response công khai.

## 8. Quyền POSIX: owner/group/mode, ACL và UID mapping

### 8.1. `chmod 600` không phải câu trả lời đầy đủ

Trên Linux, `0600` cho phép owner đọc/ghi và chặn nhóm/người khác ở lớp mode bits thường dùng. Nhưng bảo mật thực phụ thuộc:

- User/group ID của process **trong namespace** và mapping tới host/storage.
- Ownership UID/GID của file trên mount.
- ACLs, LSM rules, capabilities và quyền của các process đặc quyền.
- Quyền execute/search trên từng directory ancestor.
- Bind mount, NFS/CSI filesystem semantics, mount flags và storage provider.

Ví dụ root trong container có thể có khả năng khác root host, tùy user namespaces, capabilities và cấu hình runtime. Đừng coi mỗi file mode là boundary độc lập với toàn bộ deployment.

### 8.2. Directory permissions

Để mở `/safe/secret.txt`, process cần khả năng search/execute qua các directories liên quan. Một directory mode `0700` với owner riêng là lựa chọn phổ biến cho app-private storage. Directory dùng chung có sticky bit có thể hạn chế unlink/rename của tên do người khác sở hữu, nhưng **không giải quyết toàn bộ symlink TOCTOU hoặc application authorization**.

### 8.3. `umask` và creation mode

Khi tạo tệp nhạy cảm, ưu tiên creation mode `0600` hoặc chặt hơn, trong directory do app sở hữu, với `umask 077` nếu thích hợp. Nếu tạo file rộng quyền rồi mới `chmod`, có thể có một khoảng thời gian lộ dữ liệu. Cần đặt mode **ngay khi tạo** theo filesystem API và verify quyền hiệu lực.

### 8.4. Non-root + file ownership

Một app chạy UID `10001` không thể tự đọc mọi Secret file root-owned mode `0400`. Trước khi đặt mode chặt, phải xác minh cơ chế phân phối secret và quyền của app; có thể dùng nhóm/`fsGroup` theo môi trường/kubelet/CSI. Không phản ứng bằng cách đổi toàn bộ secret volume thành `0777` hoặc chạy Pod privileged.

### 8.5. `fsGroup` và CSI không đồng nhất

Kubernetes `fsGroup` có thể làm kubelet/storage driver điều chỉnh quyền group cho những volume types phù hợp, nhưng hiệu lực và chi phí tùy CSI driver, `fsGroupPolicy`, mount settings và Kubernetes version. Một volume Secret projected hoặc CSI-managed secret cũng có behavior riêng. **Phải kiểm tra file mode/UID/GID trên Pod lab và hỗ trợ của driver**, không coi `fsGroup` là bảo đảm mọi file đều readable.

## 9. Tạo, ghi và thay thế file nhạy cảm an toàn

### 9.1. Tránh tên cố định trong thư mục dùng chung

Không nên tạo file qua pattern:

~~~text
/tmp/secret-current
/tmp/output.json
/tmp/import-result
~~~

nếu nhiều tiến trình có thể tạo entry cùng tên và application không dùng flags an toàn. Một attacker có thể đặt symlink hoặc thay entry trước lúc app ghi.

### 9.2. File tạm riêng, tên ngẫu nhiên

Python `tempfile.TemporaryDirectory` hoặc `NamedTemporaryFile` sử dụng cơ chế tạo tên ngẫu nhiên và tạo tệp an toàn theo khả năng platform, thích hợp hơn tự tạo `/tmp/file-$PID`. Nhưng:

- Kiểm tra temp root do ai quản trị và được mount thế nào.
- Không đưa secret filename/content vào logs.
- Không tin rằng xóa file bằng `unlink` luôn xóa bytes khỏi SSD/snapshot/swap.
- Không truyền FD/tên temp file cho process không thuộc quyền.

### 9.3. Exclusive creation

Ở tầng POSIX/Linux, kết hợp `O_CREAT|O_EXCL` giúp tránh ghi đè entry đã tồn tại, kể cả symlink cùng tên trong các semantics phù hợp; bổ sung `O_NOFOLLOW` khi cần và dùng `dir_fd` từ directory được tin.

Không tạo file với `O_TRUNC` từ một user-controlled path trừ khi đã định nghĩa rõ quyền ghi, confinement và race behavior.

### 9.4. Atomic rename không đồng nghĩa durability

Việc ghi file mới trong cùng filesystem và `rename`/`os.replace` có thể thay thế tên atomically theo semantics filesystem tương ứng. Điều đó không bảo đảm bytes đã bền vững sau mất điện. Với dữ liệu cần durability, có thể phải `fsync` file và directory theo yêu cầu hệ thống/filesystem.

Atomic rename cũng **không sửa** một thiết kế cho phép attacker chọn directory hoặc file cần thay. Sử dụng trusted directory FD, kiểm soát ownership và object IDs.

### 9.5. Dữ liệu nhạy cảm vẫn có thể tồn tại ngoài file

File đã xóa có thể còn trong snapshots, block-storage replicas, backups, page cache, swap hoặc filesystem journal theo môi trường. `shred` không bảo đảm xóa an toàn trên mọi SSD, CoW filesystem hoặc cloud block volume.

Đối với credentials, **revoke/rotate** thường quan trọng hơn việc chạy một lệnh xóa; với data retention, áp chính sách mã hóa/lifecycle của storage provider.

## 10. Docker image layers: secret bị xóa vẫn có thể tồn tại

### 10.1. Layer và build context

Dockerfile mẫu **cố ý sai**:

~~~dockerfile
# ANTI-PATTERN — không dùng credential thật.
FROM alpine:3.22
COPY training-marker-not-secret.txt /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

File có thể biến mất khỏi **merged final filesystem**, nhưng bytes của file ở layer do `COPY` tạo ra vẫn thuộc image blob. Nếu là credential thật, việc `RUN rm` ở layer khác **không đảo ngược** dữ liệu đã đóng gói.

### 10.2. `ARG`/`ENV` và build history

Tránh:

~~~dockerfile
# ANTI-PATTERN — không sử dụng giá trị thật.
ARG TOKEN=LAB_ONLY_NOT_A_SECRET
ENV APP_TOKEN=$TOKEN
RUN echo "$TOKEN"
~~~

Thông tin có thể xuất hiện trong image config, command history, build outputs hoặc provenance tùy cơ chế. Không đồng nhất “build arg không phải runtime env” với “build arg an toàn để chứa secret”.

### 10.3. BuildKit secret mounts

Với Docker BuildKit và Dockerfile syntax hỗ trợ, dùng secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=private_feed_token \
    test -s /run/secrets/private_feed_token \
 && echo "Private feed credential available to build step" >/dev/null
~~~

Đây là ví dụ giải thích cơ chế, **không yêu cầu tạo credential**; build step sẽ thất bại nếu không cung cấp secret. Secret mount không tự bảo đảm build script không copy nội dung secret sang output/layer hay gửi qua mạng. Cần review command, disable unsafe logging và scan final image/layers.

### 10.4. `.dockerignore` và context hygiene

Tránh gửi vào build context: `.env`, SSH keys, kubeconfig, registry credentials, backup database, local cloud tokens, SSH agent sockets, Docker configuration. `.dockerignore` giảm accidental context inclusion nhưng không thay secret scanning hoặc việc phân quyền repo/CI.

~~~text
.git
.env
**/.env
*.pem
*.key
*.p12
.kube/
.docker/
id_rsa
backups/
~~~

Pattern là template; phải cân nhắc project thật, không xóa các file cần build một cách mù quáng.

### 10.5. SBOM, signatures và secret scanning có vai trò khác

Chữ ký OCI image chứng minh artifact/digest và signer identity theo policy; nó không tìm secret trong blobs. SBOM xác định software components nhưng không bắt buộc liệt kê raw tokens. Phải sử dụng **layer-aware secret scanning**, review Dockerfile/context và có incident response khi phát hiện secret đã push.

## 11. Runtime storage: writable layer, volumes, bind mounts và tmpfs

### 11.1. Container writable layer

Container thường có image read-only layers và writable layer riêng (tùy storage driver/OCI runtime). Dữ liệu ghi ở writable layer không phải chiến lược lưu trữ lâu dài đáng tin khi container bị thay; dữ liệu vẫn có thể còn trong node storage/forensic snapshots theo chính sách.

Không đưa credential hoặc data nghiệp vụ cần durability vào writable layer rồi trông chờ `docker restart` bảo toàn mãi.

### 11.2. Docker named volume

Named volume cho phép dữ liệu tồn tại ngoài vòng đời một container và được runtime quản lý. Nhưng nó không tự mã hóa hoặc cô lập hoàn toàn khỏi host/admin. Với file nhạy cảm:

- Phân quyền mount và UID/GID.
- Dùng read-only mount nếu app chỉ cần đọc.
- Mã hóa storage/snapshot/backups theo policy.
- Gán owner/retention và audit volume lifecycle.
- Tránh share cùng volume giữa workloads không cần chia sẻ.

### 11.3. Bind mount

Bind mount đưa một path host vào container. Nếu writable, process trong container có thể tác động lên data host trong phạm vi được mount và quyền thực tế cho phép. Ví dụ trong **Docker lab riêng**:

~~~bash
# PSEUDO-COMMAND: chỉ dùng với thư mục lab do bạn sở hữu.
docker run --rm \
  --mount type=bind,source=/path/to/lab-readonly,target=/mnt/input,readonly \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  local/approved-tool:lab
~~~

Không bind mount `/`, `/etc`, `/var/run/docker.sock` hoặc thư mục chứa credential host để thử truy cập. Với container có quyền cao, bind mount sai có thể vượt mục đích cô lập.

### 11.4. Tmpfs

Tmpfs lưu dữ liệu trong memory-backed filesystem, thường phù hợp file tạm nhạy cảm ngắn hạn, nhưng **không đồng nghĩa bí mật tuyệt đối**: root/privileged processes, memory dumps, swap/settings và snapshots của VM có thể ảnh hưởng security model.

Không đặt dữ liệu lớn vào tmpfs mà không kiểm tra memory budget: file tạm trong tmpfs có thể góp vào OOM. Dữ liệu cần persistence phải dùng volume/storage phù hợp.

### 11.5. Read-only root filesystem

Kubernetes `readOnlyRootFilesystem: true` hoặc Docker `--read-only` giảm cơ hội thay đổi image rootfs runtime. Nhưng:

- Volume/tmpfs vẫn có thể writable.
- App có thể cần writable `/tmp`, cache, PID file hoặc Unix socket path.
- Không ngăn process đọc secrets đã có quyền.
- Không khắc phục thư mục volume có symlink attacker-controlled.

Thiết kế writable paths **tối thiểu, có giới hạn và do process/owner hợp lệ quản lý**.

## 12. Kubernetes Secret projection: symlink hợp lệ và cập nhật nguyên tử

### 12.1. Secret được đưa vào Pod như thế nào?

Kubernetes có thể cung cấp Secret dưới dạng environment variables hoặc **volume projection**. Khi mount Secret như volume trên Linux, kubelet thường dùng một cơ chế cập nhật nguyên tử dựa vào các directories theo phiên bản và symlink **`..data`**.

Một bố cục minh họa **không đại diện mọi driver/version**:

~~~text
/run/app-secrets/
├── client.crt -> ..data/client.crt
├── client.key -> ..data/client.key
├── ..data -> ..2027_04_01_10_20_30.xxxxxx/
└── ..2027_04_01_10_20_30.xxxxxx/
    ├── client.crt
    └── client.key
~~~

Kubelet có thể tạo versioned directory mới, rồi cập nhật target `..data` để các lần **mở file mới** thấy dữ liệu mới. Đây là **symlink do thành phần tin cậy quản trị**, không tự là tấn công.

### 12.2. Không xóa symlink chỉ vì tên `..data`

Nếu container app hoặc script bảo mật tự xóa `..data`/các links của projected Secret, ứng dụng có thể mất khả năng đọc credential, và có thể phá cơ chế rotation. Secret volume được thiết kế như read-only; không sửa trực tiếp các files trong đó.

### 12.3. Khi nào ứng dụng thấy Secret mới?

Với projected Secret volume thông thường, sau khi kubelet đồng bộ cập nhật, **mở đường dẫn lại** có thể đọc bytes mới. Nếu app giữ **FD cũ**, cache nội dung trong RAM hoặc chỉ đọc file khi startup, nó có thể tiếp tục dùng nội dung cũ.

Cập nhật volume cũng **không đồng thời cập nhật secrets đã nạp qua environment variables**. Với env var, thường phải thay/restart Pod theo cơ chế rollout phù hợp để process nhận giá trị mới.

### 12.4. `subPath` có ngoại lệ quan trọng

Một container mount Secret/ConfigMap file qua Kubernetes `subPath` thường **không nhận cập nhật tự động** của Secret/ConfigMap như khi mount nguyên projected volume. Vì vậy đừng mặc định “cứ sửa Secret là mọi container thấy ngay”. Cần biết method mount và thiết kế reload/rollout.

### 12.5. `O_NOFOLLOW` trên projected Secret có thể gây lỗi

Một app mở `/run/app-secrets/client.key` với `O_NOFOLLOW` sẽ từ chối nếu entry cuối là symlink hợp lệ do kubelet tạo. Đó **không nhất thiết là lỗ hổng**. Thiết kế đúng:

- Đối với user-upload area **không tin cậy**: từ chối/khóa symlink theo threat model.
- Đối với Secret projection **được kubelet quản lý**: tin vào nguồn mount/kubelet theo boundary đã duyệt, đọc bằng API phù hợp và reload.
- Không cho người dùng sửa projected directory hoặc chọn tùy ý path tới Secret.
- Không tắt policy chống symlink của upload area chỉ để sửa lỗi đọc projected Secret.

Hai vùng dữ liệu phải được thiết kế và xử lý **riêng**.

## 13. Cấu hình Kubernetes Secret volume và file permissions

### 13.1. PodSpec minh họa

~~~yaml
# TEMPLATE, không apply khi chưa có Secret/image hợp lệ và approval.
apiVersion: v1
kind: Pod
metadata:
  name: sensitive-file-consumer
  namespace: training
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: consumer
      image: registry.example.invalid/training/consumer@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: credentials
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: approved-consumer-secret
        defaultMode: 0440
        items:
          - key: client.crt
            path: client.crt
          - key: client.key
            path: client.key
~~~

**Giới hạn:** `VERIFIED_DIGEST` là placeholder, `approved-consumer-secret` chưa tồn tại trong ví dụ. `defaultMode: 0440` là octal trong YAML được parser Kubernetes hỗ trợ; với JSON representation, số nguyên phải được khai báo ở **dạng thập phân tương đương** (0440 octal = 288 decimal). Không đưa `defaultMode` dạng chuỗi tùy ý rồi giả định mọi toolchain hiểu giống nhau.

### 13.2. Read-only projection vẫn cần quyền đúng

Projected Secret volume chủ yếu phục vụ **read-only** cho ứng dụng. Nhưng:

- File không nhất thiết có UID/GID app mong đợi.
- `fsGroup` và quyền thực tế phụ thuộc hỗ trợ/runtime/driver.
- `0440` có thể vẫn khiến UID 10001 không đọc được nếu group mapping chưa đúng.
- Read-only mount không ngăn process có quyền **đọc/lộ secret** qua logs, network hoặc memory.
- Một app không cần access Kubernetes API có thể đặt `automountServiceAccountToken: false` để giảm credential exposure, nếu phù hợp.

Trước khi vào production, kiểm tra effective ownership và mode **chỉ bằng metadata** trong môi trường test được phê duyệt, không in nội dung private key.

### 13.3. Không đưa raw secret vào Git

Ví dụ:

~~~yaml
# CHỈ LÀ DỮ LIỆU GIẢ, không chứa token có thể sử dụng.
apiVersion: v1
kind: Secret
metadata:
  name: dummy-training-secret
  namespace: training
type: Opaque
stringData:
  marker: "LAB_ONLY_NOT_A_CREDENTIAL"
~~~

Secret object YAML hoặc Kubernetes `data` mã hóa Base64 **không phải encryption**. Không commit Secret chứa giá trị thật, kể cả dưới dạng Base64. Dùng secret manager, encryption at rest, RBAC và cơ chế delivery được tổ chức phê duyệt.

### 13.4. Rotation: hợp đồng ứng dụng phải rõ

Đội ứng dụng cần biết:

1. Secret được phát hành qua env var hay volume?
2. Nếu là volume, có dùng `subPath` không?
3. Kubelet/CSI sẽ refresh theo cơ chế nào, độ trễ ra sao?
4. App có **mở lại file** hay giữ FD/cache từ startup?
5. Có cần reload TLS context, connection pools, client certs hoặc DB connections?
6. Có graceful rotation overlap giữa old/new credentials không?
7. Có audit/alert khi secret hết hạn nhưng app vẫn dùng bản cũ không?

Rotation “đã cập nhật Kubernetes Secret object” không tự chứng minh **process đã nạp key mới**.

## 14. Kubernetes Secret, etcd, RBAC và encryption at rest

### 14.1. Secret không mặc định có tất cả bảo vệ

Kubernetes Secret là API object chứa dữ liệu nhạy cảm; định dạng `data` thường biểu diễn bằng Base64. Dữ liệu có thể được lưu ở control-plane datastore `etcd`. **Cấu hình encryption at rest của Kubernetes phải được bật/quản trị đúng**, không suy chỉ từ resource kind `Secret` rằng data tự được mã hóa đủ an toàn trong mọi cluster.

### 14.2. Quyền đọc Secrets ở API

Principal có quyền `get`, `list` hoặc `watch` Secrets trong một namespace có thể tiếp cận nội dung theo quyền được cấp. Một principal có quyền tạo Pod trong namespace cũng có thể, dưới những điều kiện nhất định, tạo Pod tham chiếu Secret và làm ứng dụng đọc Secret — vì vậy security model phải xem **cả quyền Pod/workload**, không chỉ role `get secret`.

Thiết kế:

- RBAC theo namespace/service account, least privilege.
- Không cấp `cluster-admin` hoặc wildcard read Secrets để “debug nhanh”.
- Chặn workload có quyền hostPath/privileged không cần.
- Bảo vệ etcd snapshots, backups, encryption keys và admin accounts.
- Audit việc truy cập/đổi Secrets và Pod specs chứa reference.

### 14.3. Immutable Secrets

Kubernetes có khả năng `immutable: true` đối với Secrets; khi đã immutable, dữ liệu không thể được sửa trực tiếp như Secret mutable. Với rotation, có thể tạo resource mới và cập nhật refs/rollout theo quy trình. Không đặt `immutable: true` khi workflow kỳ vọng update cùng Secret resource rồi Pod tự nhận bản mới.

### 14.4. CSI/external secret providers

Secrets Store CSI Driver và external secret controllers có khả năng/rotation behavior phụ thuộc version, provider và cách cấu hình. Một CSI volume có thể triển khai hoặc đồng bộ nội dung khác native Secret projection.

Không dùng giả định rằng **mọi** secret provider đều tạo `..data` symlinks, có độ trễ đồng bộ giống nhau hoặc tuân cùng `fsGroup` policy. Đọc documentation đúng driver và test thực tế.

### 14.5. Node là một phần trust boundary

Kubelet/node runtime cần quyền triển khai volume cho Pod. Node bị compromise hoặc một privileged workload có quyền host phù hợp có thể đe dọa secrets của các Pods cùng node. Do đó storage controls phải kết hợp:

- Node isolation, kernel patches và runtime hardening.
- Seccomp/LSM, capabilities, non-root, `allowPrivilegeEscalation: false`.
- Không mount runtime sockets hoặc host filesystem nhạy cảm.
- Workload identity và network policy/egress limits.
- Cluster audit, pod scheduling/taints khi workload nhạy cảm.

## 15. PersistentVolumes/PVC: tính bền vững, chia sẻ và cô lập

### 15.1. Access mode không phải authorization theo file

Kubernetes PVC access modes như `ReadWriteOnce`, `ReadOnlyMany` và `ReadWriteMany` xác định những khả năng gắn mount được CSI/backend hỗ trợ; chúng **không tự tạo isolation theo tenant, user hay inode**.

Một PVC `ReadWriteMany` dùng chung giữa những Pods ở nhiều trust domains có thể trở thành kênh lưu trữ không tin cậy, nơi symlink, hardlink hoặc tên file bị thay đổi nếu các processes có quyền ghi vào cùng directory.

### 15.2. Những quyết định quan trọng

| Quyết định | Câu hỏi |
|---|---|
| Volume ownership | Team/principal nào được mount và đọc/ghi? |
| StorageClass/CSI | Driver, topology, encryption, snapshots hỗ trợ thế nào? |
| Access modes | Có cần share trên nhiều nodes không? |
| UID/GID/ACL | File mode và effective permissions kiểm tra ở đâu? |
| At-rest encryption | Ai giữ keys, rotation/backup policy? |
| Snapshots/clones | Có copy secrets tới vùng/tenant khác không? |
| Data lifecycle | Khi app xóa file, snapshots/retention còn bao lâu? |
| Disaster recovery | Restore có giữ access controls và ownership đúng không? |

### 15.3. Volume mount read-only

Nếu workload chỉ cần đọc chứng thư/cấu hình, chọn read-only mount để giảm accidental writes. Điều này không biến file thành bí mật với chính process được quyền đọc, và cũng không ngăn một process khác có quyền backend sửa nội dung mà ứng dụng đọc.

### 15.4. Mã hóa không thay authorization

Encryption at rest bảo vệ một số trường hợp mất storage media, snapshot leak hoặc truy cập backend trái phép, nhưng app đã giải mã và được cấp quyền đọc vẫn có thể làm lộ dữ liệu. Cần encryption in transit (TLS cho remote storage), RBAC/ACL, secrets rotation, runtime confinement và audit.

### 15.5. Một PVC có thể chứa symlinks/hardlinks do app khác tạo

Nếu process A có quyền ghi directory và process B có quyền cao hơn đọc pathname trong cùng directory, **không mặc định tin contents** chỉ vì PVC là “do công ty quản lý”. Thiết kế quyền write tối thiểu và API file access có ranh giới FD/identity; tốt nhất tách volumes theo owner/trust domain.

## 16. HostPath, subPath và các đường xuyên ranh giới container

### 16.1. HostPath có rủi ro lớn

Kubernetes `hostPath` đưa một đường dẫn trên **node filesystem** vào Pod. Dù Pod image được ký và scan, một container có hostPath nhạy cảm có thể đọc/ghi data của node theo mode và privileges.

~~~yaml
# ANTI-PATTERN, KHÔNG triển khai.
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

Đừng tạo Pod hostPath `/`, `/var/run/docker.sock`, `/proc` hoặc `/etc` để “thử cách symlink hoạt động”. Chỉ cần review policy và PodSpec để chứng minh cấu hình này đáng bị chặn trong phần lớn workload thông thường.

### 16.2. `subPath` giúp mount một phần volume nhưng phải được kiểm soát

`subPath` yêu cầu kubelet mount một subdirectory/file cụ thể của volume vào container. Nếu tên do bên không tin cậy kiểm soát, việc resolve symbolic links và mount source là vùng cần đặc biệt thận trọng.

Kubernetes đã có những cải tiến/patches cho symlink/path traversal liên quan `subPath` qua các phiên bản. **Không tự kết luận mọi Kubernetes hiện đại đều dễ bị một exploit lịch sử**, cũng không coi feature tự động an toàn bất kể version/driver/runtime.

Nên:

- Patch kubelet/CRI/kernel và theo dõi advisories.
- Không cho user/workload kém tin cậy tạo symlinks trong volume mà kubelet của workload nhạy cảm sẽ mount với `subPath`.
- Không cho tùy ý chọn `hostPath`/`subPath` từ request không kiểm tra.
- Cấm unapproved hostPath/privileged qua Pod Security Admission/OPA/Kyverno tương đương.
- Giữ workloads có trust boundary khác nhau không share writable volume tùy tiện.

### 16.3. Mount propagation

Các cơ chế mount propagation có thể làm mounts phát sinh trong container được phản ánh giữa host/container hoặc các mounts, tùy setting. Đa số ứng dụng không cần khả năng này. Không cấp `Bidirectional` mount propagation trong Pod không đáng tin; yêu cầu privileged/mount permissions đặc thù có thể làm tăng blast radius.

### 16.4. Docker socket là “file” nhưng tác động là control plane

Một Unix domain socket như `/var/run/docker.sock` không phải text secret file; nhưng nếu app có quyền sử dụng Docker daemon API, nó có thể khởi tạo containers, mounts và thao tác trên host với quyền rộng. **Không xem chmod/readOnly mount lên socket là hàng rào đầy đủ** khi API vẫn có quyền điều khiển runtime.

### 16.5. Container PID 1, rootless và user namespace

Chạy non-root/rootless/userns giảm một số rủi ro, nhưng không làm symlink/path traversal biến mất. Một process non-root có thể đọc/ghi data mà **chính UID đó** được cấp quyền; nếu data thuộc tenant khác nhưng cùng UID hoặc share volume không tách biệt, authorization vẫn có thể sai.

## 17. Archive extraction: ZIP Slip, TAR links và special files

### 17.1. Không tin tên tệp nằm trong archive

Archive entries có thể chứa:

~~~text
reports/summary.csv
../outside.txt
/absolute/path.txt
folder/../../escape.txt
link-to-outside
~~~

Một implementation ghép `destination + member.name` rồi ghi có thể tạo path traversal (*ZIP Slip*). Một TAR archive còn có thể chứa symlinks, hardlinks và special file entries. Không cần tạo một archive độc hại thật để nhận diện.

### 17.2. Không mặc định `extractall` an toàn ở mọi version

Python `tarfile` có cơ chế extraction filters trong các phiên bản mới; Python 3.14 sử dụng `data` extraction filter làm mặc định, trong khi phiên bản cũ có hành vi khác. Khi dùng `tarfile.extractall` hoặc thư viện khác, **phải kiểm tra đúng version/filters**, đặc biệt khi archive do người dùng gửi.

Ngay cả với path traversal filter, vẫn phải giới hạn số lượng files, kích thước giải nén, độ sâu, file types, symlinks/hardlinks, recursion và dung lượng đĩa để tránh ZIP bombs/DoS.

### 17.3. Policy an toàn hơn cho importer

1. Tạo **private extraction directory** theo từng request/job, process non-root.
2. Chỉ chấp nhận regular files và directories nếu business workflow không cần links.
3. Từ chối absolute paths, `..`, NUL, separators khác quy định.
4. Giới hạn entry count, compressed/uncompressed sizes, depth và tổng bytes đã ghi.
5. Duyệt và tạo file thông qua trusted directory FDs, không theo untrusted symlinks.
6. Không extract device nodes/FIFOs/sockets hoặc preserve owner/mode setuid của archive.
7. Quét nội dung/virus/MIME khi phù hợp, không tin extension.
8. Sau extract, chuyển content sang storage object ID riêng; không publish đường dẫn tạm lên web.

### 17.4. ZIP và TAR có metadata khác nhau

Một thư viện ZIP có thể xử lý path separators khác TAR; metadata Unix file type trong ZIP thường nằm ở external attributes. **Không chỉ check filename** mà quên archive entry types và special file modes. Tránh tự viết unzip/unpack security bằng vài regex.

## 18. Path injection trong config, tools và shell

### 18.1. Injection qua đường dẫn có nhiều lớp

Một filename chưa được kiểm tra có thể tạo rủi ro:

- Path traversal trong filesystem.
- Shell command injection khi nội suy vào `sh -c`.
- Option injection khi filename bắt đầu bằng `-` và app gọi CLI không dùng `--`.
- Log injection khi tên file chứa newline/control chars.
- Unsafe URL encoding/decoding khi dùng filename làm object key.
- Multi-tenant authorization bypass khi path trỏ sang namespace của tenant khác.

Chặn `../` không đồng nghĩa đã chặn các lớp khác.

### 18.2. Không dựng lệnh shell từ user input

~~~python
# ANTI-PATTERN — không thực thi!
def bad_convert(user_filename):
    import os
    os.system("convert " + user_filename + " output.pdf")
~~~

Ưu tiên thư viện xử lý file hoặc `subprocess.run([...], shell=False)` với argument array, file paths trong private directory và `--` khi CLI hỗ trợ kết thúc options. **Argument array không sửa path traversal hoặc quyền filesystem**, phải có đường bảo vệ riêng.

### 18.3. Shell glob và ký tự lạ

Names chứa dấu cách, newline, glob chars, Unicode combining characters hay leading dashes cần được xử lý theo policy. Trong scripts lab dùng quotes và `--` phù hợp, không xuất các directory listings chứa secrets lên màn hình công cộng.

### 18.4. SSRF không phải filesystem traversal

Nếu ứng dụng đọc một remote URL hoặc object-store key dựa trên request, có thể có SSRF/URL path normalization issues **khác** với symlink filesystem. Cần allowlist endpoint, DNS/IP controls, authorization và TLS. Không dùng `O_NOFOLLOW` để giải quyết SSRF; đó là biện pháp cho local filesystem resolution.

## 19. Bảo vệ file nhạy cảm suốt vòng đời

### 19.1. Chuỗi kiểm soát

~~~mermaid
flowchart TD
  CREATE["Create / provision secret"] --> STORE["Encrypt & authorize storage"]
  STORE --> DELIVER["Deliver scoped file/token to runtime"]
  DELIVER --> READ["Process opens trusted path/FD"]
  READ --> USE["Use without logging/copying bytes"]
  USE --> ROTATE["Rotate / revoke / reload"]
  ROTATE --> RETIRE["Retire old credentials/artifacts"]
  RETIRE --> AUDIT["Audit retention/backups/snapshots"]
~~~

### 19.2. Secret minimization

Không cấp một admin registry key cho tất cả các Pods chỉ cần `pull`. Không cấp cloud root token cho job chỉ cần đọc một object. Không chia sẻ cùng private key giữa mọi services nếu PKI/identity model cho phép identity riêng.

### 19.3. Secret exposure channels

Ngoài file:

- Environment variables.
- Process arguments và debug commands.
- Application/stdout logs.
- Core dumps và crash reports.
- CI artifacts/cache/provenance.
- Image layers và historical build outputs.
- PV snapshots/backups/object-store versions.
- Support tickets/chat attachments.
- Metrics labels, traces và telemetry fields.

“Không có secret trong final `/run/secrets`” không chứng minh secret chưa từng bị lộ ở các kênh khác.

### 19.4. Rotation có dependency

Khi đổi client certificate/key:

- Secret manager cấp material mới.
- Kubelet/CSI cập nhật projection hoặc workload được restart/rollout.
- App mở lại file/refresh TLS context (không chỉ nhìn file mtime).
- Old connections và credentials được retire theo overlap policy.
- Monitoring xác minh app thực dùng credentials mới.
- Quản trị viên thu hồi key cũ theo SLA.

Sự kiện rotation thành công cần bằng chứng qua **application behavior**, không chỉ API update.

### 19.5. Khi có dấu hiệu compromise

Ưu tiên: khoanh vùng, bảo toàn logs/digests, xác minh principal/secret scope, revoke/rotate credential nếu có khả năng lộ, kiểm tra registry/CI/activity và tạo artifact sạch. Không xóa toàn bộ evidence vì “file đã bị xóa là xong”.

## 20. Thiết kế storage API theo trust domain thay vì theo pathname

### 20.1. Cấu trúc đề xuất

~~~mermaid
flowchart TD
  REQ["User request: document ID"] --> AUTH["Authentication + tenant authorization"]
  AUTH --> META["Trusted metadata: server-generated storage key"]
  META --> DIR["Private storage directory / object-store API"]
  DIR --> FD["Open confined file descriptor"]
  FD --> VERIFY["fstat + limits + content policy"]
  VERIFY --> APP["Return limited response / record audit"]
  SECRET["Secret manager / kubelet projection"] --> SAPP["Separate secret-reading code path"]
  SAPP --> APP
~~~

Không cho chung một handler xử lý `documentId` của người dùng và đường dẫn tới client certificate/registry credential. **Dữ liệu do user tạo** và **secrets do platform cung cấp** có owner, policy và cơ chế symlink khác nhau.

### 20.2. Storage key phải do server tạo

Server có thể tạo opaque random identifier và ánh xạ từ document ID đã được cấp quyền sang storage key. Tên hiển thị ban đầu có thể giữ trong metadata đã được escape/sanitize để phục vụ download; không để tên đó quyết định path trên disk.

~~~text
Principal → authorized document ID → storage key → trusted directory FD
~~~

Việc đổi path thành UUID **không tạo authorization**, bởi attacker vẫn có thể đoán/lấy UUID từ log, URL hoặc người dùng khác. Phải xác minh quyền trên object/tenant trước khi mở.

### 20.3. Separate storage roots

Một layout tham khảo cho ứng dụng container:

~~~text
/app/                 # code/image, read-only
/run/credentials/     # kubelet/CSI-managed secret projection, read-only
/var/lib/app/private/ # application-owned data volume, not shared with untrusted
/var/lib/app/uploads/ # intake/quarantine, owned by importer service
/tmp/                 # bounded tmpfs / ephemeral workspace
~~~

Đây là sơ đồ logic, không yêu cầu app phải dùng đúng mọi path. Đường `/run/credentials` không nên được đưa vào một endpoint download có thể truyền pathname. `/var/lib/app/uploads` nên có user/role/quota riêng và importer không được chạy với quyền đọc tất cả credentials nếu không cần.

### 20.4. Validate content, không chỉ path

Một file có path hợp lệ vẫn có thể là dữ liệu nguy hiểm: executable/script, malicious document, archive bomb, file kiểu nhầm hoặc payload khai thác parser. Kiểm tra:

- Authorization và ownership.
- Loại file thực, kích thước, content encoding.
- Antivirus/malware scanning khi cần.
- Dữ liệu input parsing trong sandbox với CPU/memory/PID limits.
- Không thực thi nội dung upload như mã ứng dụng.
- Không làm renderer/previewer chạy với quyền đọc secrets host/container.

### 20.5. Audit mà không lộ dữ liệu

Log nên có request ID, principal ID, object ID, decision (allow/deny), normalized error class, thời điểm và bytes count (nếu được phép). Tránh log toàn bộ user filename chưa escape, raw path tới credentials, token hoặc file content.

## 21. Chính sách runtime: filesystem và mounts trong Pod

### 21.1. Mẫu Pod an toàn hơn

~~~yaml
# TEMPLATE: chỉ áp sau khi thay image digest, Secret và quyền chính xác.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upload-reader
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: upload-reader
  template:
    metadata:
      labels:
        app: upload-reader
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/team/reader@sha256:VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: work
              mountPath: /tmp
            - name: credentials
              mountPath: /run/credentials
              readOnly: true
      volumes:
        - name: work
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
        - name: credentials
          secret:
            secretName: approved-client-cert
            defaultMode: 0440
~~~

Đây là **template không chạy được với digest/Secret giả**. Nó minh họa read-only root filesystem, non-root, quyền bị giới hạn, secret projection và temp space có ngân sách. Nếu app cần PVC, thêm riêng với StorageClass/access mode/ownership/RBAC được review; không tự mount hostPath.

### 21.2. Điều policy này không làm

- Không mã hóa mọi PVC hoặc object-store snapshots.
- Không ngăn app tiết lộ file mà nó đã được quyền đọc.
- Không ngăn attacker gửi filename độc hại vào API.
- Không quét files/layers trong OCI image.
- Không tự reload rotated Secret cho app.
- Không đảm bảo mọi Kubernetes nodes/CSI có cùng volume behavior.

Cần lớp kiểm soát ở code, storage backend, cluster, network và pipeline.

### 21.3. Quyền ghi nào cần tồn tại?

Không sử dụng `chmod -R 777 /app` để chữa lỗi. Khi app cần ghi:

1. Liệt kê đường dẫn bắt buộc write.
2. Chọn PVC/emptyDir/tmpfs với owner, size và retention rõ.
3. Tạo private directories và file modes tối thiểu.
4. Test non-root UID/GID trên node/driver được sử dụng.
5. Xác minh không vô tình cấp quyền sửa thư mục chứa secrets hay executable code.

## 22. Lab A — Xem symlink, hard link và inode bằng dữ liệu giả

### 22.1. Điều kiện và phạm vi

Lab dùng Python 3 trên Linux/POSIX trong môi trường được phép. Nó **chỉ tạo marker vô hại trong thư mục tạm của chính người học**, không đọc file nhạy cảm thật, không sửa `/etc` hoặc directories của người khác.

Mục tiêu là chứng minh:

- `stat` và `lstat` có thể nhìn đối tượng khác nhau.
- Symlink là tên tham chiếu.
- Hard link dùng cùng inode nên `O_NOFOLLOW` không tự loại nó.
- File descriptor được mở sau khi kiểm tra là đối tượng cụ thể cần dùng.

### 22.2. Tạo fixture và kiểm tra

~~~python
import os
import stat
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="secure-storage-005-") as folder:
    root = Path(folder)
    private = root / "private"
    private.mkdir(mode=0o700)

    target = private / "document.txt"
    target.write_text("LAB_ONLY_NOT_A_SECRET\n", encoding="utf-8")
    target.chmod(0o600)

    sym = private / "alias-symbolic.txt"
    sym.symlink_to("document.txt")

    hard = private / "alias-hard.txt"
    os.link(target, hard)

    print("symlink?", sym.is_symlink())
    print("lstat is link?", stat.S_ISLNK(sym.lstat().st_mode))
    print("stat target regular?", stat.S_ISREG(sym.stat().st_mode))

    original_stat = target.stat()
    hard_stat = hard.stat()
    print("same inode?", (
        original_stat.st_dev == hard_stat.st_dev
        and original_stat.st_ino == hard_stat.st_ino
    ))

    assert sym.is_symlink()
    assert original_stat.st_dev == hard_stat.st_dev
    assert original_stat.st_ino == hard_stat.st_ino

# Thư mục TemporaryDirectory đã được dọn bởi context manager.
~~~

Nếu host filesystem không hỗ trợ tạo symlink/hardlink theo permissions hoặc platform khác, lab có thể báo không hỗ trợ; **không dùng sudo hoặc tắt security policies để ép pass**.

### 22.3. Đáp án mong đợi

| Đối tượng | `lstat` | `stat` | Có cùng inode như target? |
|---|---|---|---|
| `document.txt` | Regular file | Regular file | Có |
| `alias-symbolic.txt` | Symlink | Target regular file | `stat` thấy target; `lstat` thấy link khác |
| `alias-hard.txt` | Regular file | Regular file | Có, nếu hard link được tạo hợp lệ |

Không dùng `st_ino` một mình để so các filesystems khác nhau; cặp `(st_dev, st_ino)` có ý nghĩa hơn trong phạm vi filesystem tương ứng.

### 22.4. Tại sao phần này liên quan tới secrets?

Một chương trình kiểm tra `lstat` rồi bỏ qua vì entry là regular file vẫn có thể không phát hiện hardlink alias hoặc thay tên sau thời điểm check. Hãy kiểm tra **trusted directory ownership và access policy**, dùng FD, giới hạn nguồn tên file và avoid sharing writable storage giữa trust domains.

## 23. Lab B — Mở file qua trusted directory FD, chặn symlink

### 23.1. Mục tiêu

Thực hành `O_NOFOLLOW` + `dir_fd` + `fstat` với **basename**. Không thử dùng `../` để mở file host nhạy cảm; chỉ chứng minh validation từ chối chuỗi trước khi gọi OS.

### 23.2. Chương trình Python đầy đủ

~~~python
import errno
import os
import stat
import tempfile
from pathlib import Path

if not all(hasattr(os, key) for key in ("O_NOFOLLOW", "O_DIRECTORY")):
    raise SystemExit("Lab needs Linux/POSIX O_NOFOLLOW and O_DIRECTORY")

def validate_basename(name: str) -> None:
    if not isinstance(name, str) or not name or name in {".", ".."}:
        raise ValueError("invalid basename")
    if any(x in name for x in ("/", "\\", "\x00")):
        raise ValueError("basename only")

def read_regular(root_fd: int, basename: str) -> bytes:
    validate_basename(basename)
    flags = os.O_RDONLY | os.O_NOFOLLOW
    flags |= getattr(os, "O_CLOEXEC", 0)
    fd = os.open(basename, flags, dir_fd=root_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("not a regular file")
        # A production reader also enforces data size and authorization.
        return os.read(fd, 1024)
    finally:
        os.close(fd)

with tempfile.TemporaryDirectory(prefix="fd-lab-") as folder:
    root = Path(folder) / "owned"
    root.mkdir(mode=0o700)
    (root / "allowed.txt").write_bytes(b"LAB_MARKER_ONLY")
    (root / "link.txt").symlink_to("allowed.txt")
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        assert read_regular(root_fd, "allowed.txt") == b"LAB_MARKER_ONLY"
        try:
            read_regular(root_fd, "link.txt")
            raise AssertionError("symlink must be denied")
        except OSError as exc:
            assert exc.errno == errno.ELOOP, exc
        for candidate in ("../outside", "/absolute", "part/child", ".", "..", ""):
            try:
                read_regular(root_fd, candidate)
                raise AssertionError("bad name accepted")
            except ValueError:
                pass
    finally:
        os.close(root_fd)

print("LAB PASS: regular file opened by FD, symlink/nested paths rejected")
~~~

### 23.3. Giới hạn phải ghi trong kết quả

- `root_fd` đại diện thư mục do **quy trình lab tạo riêng**, không phải user-controlled upload share.
- Code chỉ chấp nhận **một basename**; nó không giải quyết nested relative paths.
- `os.read(fd, 1024)` chỉ đọc tối đa 1024 bytes trong demo; production cần size limits, streaming và application authorization.
- Nó từ chối symlink ở **final entry** nhưng không nên được quảng cáo như giải pháp cho mọi path resolution/mount/hardlink issue.
- `O_NOFOLLOW` không ngăn một process khác sửa **bytes của inode** nếu process đó có quyền write.

### 23.4. Kiểm chứng

Kết quả mong đợi: marker regular file đọc được, symlink bị chặn bằng lỗi tương ứng, mọi path có `..`/separator hoặc absolute path bị validation từ chối. Nếu OS không hỗ trợ flags, script kết thúc theo hướng **không chạy**, không tự fallback sang `open(path)` kém an toàn.

## 24. Lab C — TOCTOU bằng thay tên có kiểm soát, không tạo race tấn công

### 24.1. Mục tiêu

Minh họa vì sao kiểm tra `resolve` và **mở lại pathname** có thể thấy đối tượng khác. Lab chỉ thực hiện thay symlink **tuần tự**, không chạy thread, không đánh vào file thật và không tìm cách thắng một race trên filesystem dùng chung.

### 24.2. Chương trình

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="toc-lab-") as folder:
    root = Path(folder)
    (root / "A.txt").write_text("A-LAB\n", encoding="utf-8")
    (root / "B.txt").write_text("B-LAB\n", encoding="utf-8")

    alias = root / "current.txt"
    alias.symlink_to("A.txt")

    # CHECK: thấy A tại thời điểm này.
    checked_target = alias.resolve(strict=True)
    assert checked_target == (root / "A.txt").resolve()

    # Một actor có quyền ghi root thay tên alias giữa CHECK và USE.
    replacement = root / "replacement.txt"
    replacement.symlink_to("B.txt")
    replacement.replace(alias)

    # USE: mở lại cùng pathname nhưng đã trỏ sang B.
    observed = alias.read_text(encoding="utf-8")
    assert observed == "B-LAB\n"
    print("checked=", checked_target.name)
    print("opened_value=", observed.strip())

print("LAB PASS: path check and path use need not target same inode")
~~~

### 24.3. Bài học

Kết quả thể hiện `checked=A.txt` nhưng `opened_value=B-LAB`. Không có file nhạy cảm thật bị đọc. **Vấn đề nằm ở khoảng trống giữa check và use**, không cần tạo exploit race bằng scheduling.

### 24.4. Phương án đúng

Với vùng file do người dùng tạo, ưu tiên:

- Dùng opaque object ID và authorization.
- Mở directory FD từ trusted owner.
- Không đi theo symlink trong vùng không tin cậy; kiểm tra loại inode trên **FD dùng thật**.
- Nếu cần nested traversal, áp directory-FD walk hoặc `openat2` resolution policy.
- Không chia sẻ directory writable giữa principal có mức tin cậy khác nhau.

Không sửa bằng cách thêm một lần `realpath` thứ hai; điều đó vẫn có thể race trước khi open.

## 25. Lab D — Phân loại archive entries không giải nén

### 25.1. Mục tiêu

Kiểm tra **tên file và loại entry giả** từ một danh sách, không trích xuất TAR/ZIP, không tạo link thực và không đọc filesystem ngoài phạm vi. Kết quả chỉ minh họa preflight validation, chưa phải extractor an toàn hoàn chỉnh.

### 25.2. Fixture

~~~python
import re

members = [
    {"name": "reports/2027.csv", "type": "regular", "size": 100},
    {"name": "../outside.txt", "type": "regular", "size": 10},
    {"name": "/etc/not-real-secret", "type": "regular", "size": 15},
    {"name": "reports/../../outside", "type": "regular", "size": 5},
    {"name": "docs\\other.txt", "type": "regular", "size": 5},
    {"name": "reports/link", "type": "symlink", "size": 0},
    {"name": "reports/hard", "type": "hardlink", "size": 0},
    {"name": "reports/device", "type": "device", "size": 0},
    {"name": "reports/huge.bin", "type": "regular", "size": 999999999},
]

component = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
MAX_ENTRY_BYTES = 1024 * 1024
MAX_DEPTH = 3

def check_entry(member):
    name = member["name"]
    if not isinstance(name, str) or not name or "\x00" in name:
        return "REJECT_NAME"
    if name.startswith("/") or "\\" in name:
        return "REJECT_PATH"
    parts = name.split("/")
    if len(parts) > MAX_DEPTH or not all(component.fullmatch(p) for p in parts):
        return "REJECT_PATH"
    if any(p in {".", ".."} for p in parts):
        return "REJECT_PATH"
    if member["type"] != "regular":
        return "REJECT_NONREGULAR_ENTRY"
    if not 0 <= member["size"] <= MAX_ENTRY_BYTES:
        return "REJECT_SIZE"
    return "PASS_NAME_AND_TYPE_ONLY"

for member in members:
    print(member["name"], check_entry(member))

assert check_entry(members[0]) == "PASS_NAME_AND_TYPE_ONLY"
assert all(check_entry(member) != "PASS_NAME_AND_TYPE_ONLY"
           for member in members[1:])
~~~

### 25.3. Giới hạn cố ý của lab

- Một regex không bảo đảm no-TOCTOU khi thật sự tạo file.
- Một archive có thể khai báo size sai hoặc nén cực cao; phải đếm bytes **thực sự** đã giải nén.
- Phải giới hạn tổng bytes, entry count, decompression ratio, depth và CPU/memory.
- Hệ thống còn cần authorization, storage quota, file content scanning và chống tên trùng/case collision.
- ZIP/TAR types và link metadata cần được đọc bằng parser tương ứng.
- Không áp policy ASCII-only cho mọi doanh nghiệp nếu nghiệp vụ yêu cầu Unicode; khi đó phải thiết kế Unicode normalization và filename rules nhất quán.

### 25.4. Câu hỏi

1. Vì sao `../outside.txt` bị từ chối dù chỉ là một tên?
2. Vì sao symlink/hardlink entry bị từ chối khi importer chỉ chấp nhận regular files?
3. Nếu path hợp lệ nhưng object chứa malware thì policy path đã đủ chưa?
4. Tại sao một archive có 100.000 files nhỏ vẫn có thể gây DoS dù từng file dưới 1 MiB?
5. Tại sao test trên danh sách fixture không chứng minh rằng `extractall` an toàn trên mọi Python version?

## 26. Lab E — Kiểm tra metadata Kubernetes Secret mà không xem nội dung

### 26.1. Mục tiêu

Phân biệt **Secret volume path/permission** với raw Secret data, xác định `subPath` và rotation implications. Lab dùng **quyền đọc** trên namespace riêng hoặc phân tích PodSpec giả. Không chạy `kubectl get secret -o yaml` để in `data` hoặc `stringData` ra terminal/báo cáo.

### 26.2. Xem PodSpec theo quyền được cấp

~~~bash
# Pod và namespace là placeholders; chỉ chạy trên lab được cấp quyền.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.secret.secretName}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{"\t"}{.mountPath}{"\t"}{.subPath}{"\t"}{.readOnly}{"\n"}{end}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.fsGroup}{"\n"}'
~~~

Đây là **metadata only**; không in Secret bytes. Quyền `get pod` vẫn có thể làm lộ tên Secret, đường dẫn và thông tin vận hành, nên chỉ thu thập trong môi trường được phép.

### 26.3. Kiểm tra file type không tiết lộ secret content

Nếu có Pod lab chứa bộ công cụ phù hợp và **quyền exec được phê duyệt**, có thể kiểm tra metadata:

~~~bash
# Optional, chỉ Pod lab; không cần chạy nếu distroless không có stat/ls.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  ls -la /run/credentials
~~~

`ls -la` có thể hiển thị symlink `client.key -> ..data/client.key` và `..data -> ..timestamp`. Không dùng `cat`, `xxd`, `base64` hoặc `kubectl exec -- env` để lộ credentials. Không thay image của Pod chỉ để có `ls`/`sh` trong production.

### 26.4. Bảng phân tích

| Quan sát | Ý nghĩa hợp lý | Không được tự suy |
|---|---|---|
| Symlink `..data` | Có thể là native Secret/ConfigMap projection hợp lệ | Tất cả symlinks đều đáng tin |
| `volumeMount.readOnly=true` | App không được ghi theo mount mode thông thường | App không thể đọc/đưa secret ra ngoài |
| `subPath` có giá trị | Có mount subpath; phải xét auto-refresh limitation | Secret tự rotate ngay trong process |
| Mode `0440` | Mode file cần group/UID tương thích | Mọi runtime/CSI tự sửa owner |
| Không có `automountServiceAccountToken` explicit | Cần xem ServiceAccount/Pod policy default | Pod không có API credentials |
| Pod đang Ready | Probe/service state đạt tại thời điểm đó | Secret đã cập nhật hoặc không bị lộ |

### 26.5. Tình huống rotation

Giả sử `client.key` đã được thay trong Secret API object. App vẫn dùng TLS connection pool cũ. Cần kiểm tra:

1. Secret object mới có thực được kubelet/CSI đồng bộ tới volume không?
2. Pod dùng mount nguyên volume hay `subPath`?
3. Process đã mở lại file và nạp key vào TLS context chưa?
4. Cert/key mới có khớp pair, còn hiệu lực và được peer chấp nhận không?
5. Có cần rollout/restart có kiểm soát thay vì chỉ đổi `Secret`?

**Bài đạt** khi nêu được những giới hạn này mà không cần đọc byte nào của Secret thật.

## 27. Lab F — Read-only rootfs và tmpfs: nơi nào còn ghi được?

### 27.1. Mục tiêu

Chạy một container ngắn trên Docker lab với **read-only root filesystem**, non-root UID và bounded tmpfs. Chỉ tạo marker giả; không mount host filesystem, không truyền credential, không publish port.

Điều kiện: Docker trên máy được phép, Linux containers và một base image Alpine đã được tổ chức chấp thuận. Image tag minh họa cần được thay bằng approved immutable digest trong release thực.

### 27.2. Lệnh thực hành

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777,size=4m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 32 \
  --memory 64m \
  alpine:3.22 \
  sh -c 'umask 077; printf "LAB_ONLY_NOT_A_SECRET\n" > /tmp/lab-marker; ls -l /tmp/lab-marker'
~~~

**Kết quả kỳ vọng:** file marker được tạo trong `/tmp` nhờ tmpfs writable và mode được giới hạn; root filesystem vẫn read-only. Nếu runtime/daemon đang dùng không hỗ trợ flag hoặc image chưa có, ghi **NOT_EXECUTED** cùng lý do; không tăng quyền hoặc mount Docker socket để “sửa”.

### 27.3. Phân tích

- `--read-only` không cấm ghi lên `--tmpfs /tmp`.
- `--user 10001` hạn chế quyền so với image root default theo scope.
- `--network none` giảm khả năng kết nối ngoài container; loopback vẫn có thể tồn tại.
- `--cap-drop ALL` và `no-new-privileges` giảm quyền nhưng không thay seccomp/LSM và security updates.
- Tmpfs không bền vững khi container bị xóa nhưng không có nghĩa nội dung không thể bị đọc khi đang chạy.
- `size=4m` là giới hạn storage tmpfs theo Docker/Linux, nhưng memory accounting của cgroup vẫn cần được quan sát.

### 27.4. Bài tập thay đổi

Một app cần ghi vào `/var/log/app` khi rootfs read-only. Những phương án nào an toàn hơn?

1. Gửi logs ra stdout/stderr theo logging pipeline có redaction.
2. Mount bounded writable volume vào đúng đường dẫn cần thiết.
3. Chạy container privileged và `chmod -R 777 /`.

**Đáp án:** thường ưu tiên 1; 2 nếu có yêu cầu và kiểm soát rõ; **không chọn 3** để xử lý permission errors.

## 28. Lab G — Policy fixture phân biệt symlink do ai quản lý

### 28.1. Mục tiêu

Một rule “mọi symlink đều BLOCK” có thể làm hỏng Secret rotation. Nhưng rule “mọi symlink đều ALLOW” có thể gây path traversal ở upload area. Mô phỏng **policy dựa vào trust domain và verified metadata**, không chỉ tên file.

### 28.2. Python fixture

~~~python
# LAB ONLY: các field đều là giả định từ test setup.
# Production không được tin values do chính requester tự khai.
files = [
    {
        "id": "upload-symlink",
        "origin": "untrusted_upload",
        "symlink": True,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "upload-regular",
        "origin": "untrusted_upload",
        "symlink": False,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "kubelet-projected-key",
        "origin": "kubernetes_secret_projection",
        "symlink": True,
        "readonly_mount": True,
        "platform_verified": True,
    },
    {
        "id": "fake-projection",
        "origin": "kubernetes_secret_projection",
        "symlink": True,
        "readonly_mount": False,
        "platform_verified": False,
    },
    {
        "id": "sensitive-hostpath",
        "origin": "unapproved_hostpath",
        "symlink": False,
        "readonly_mount": False,
        "platform_verified": False,
    },
]

def decide(record):
    if record["origin"] == "unapproved_hostpath":
        return "BLOCK_UNAPPROVED_HOSTPATH"
    if record["origin"] == "untrusted_upload":
        return "REJECT_LINK" if record["symlink"] else "REVIEW_FILE_AND_OWNER"
    if record["origin"] == "kubernetes_secret_projection":
        if record["platform_verified"] and record["readonly_mount"]:
            return "ALLOW_PROJECTION_PATH_WITH_SECRET_POLICY"
        return "BLOCK_UNVERIFIED_PROJECTION"
    return "BLOCK_UNKNOWN_SOURCE"

decisions = {f["id"]: decide(f) for f in files}
print(decisions)
assert decisions["upload-symlink"] == "REJECT_LINK"
assert decisions["upload-regular"] == "REVIEW_FILE_AND_OWNER"
assert decisions["kubelet-projected-key"] == (
    "ALLOW_PROJECTION_PATH_WITH_SECRET_POLICY"
)
assert decisions["fake-projection"] == "BLOCK_UNVERIFIED_PROJECTION"
assert decisions["sensitive-hostpath"] == "BLOCK_UNAPPROVED_HOSTPATH"
~~~

### 28.3. Hạn chế bắt buộc

`platform_verified=True` chỉ là giá trị mô phỏng. Trong production, verification phải dựa vào **Kubernetes API/runtime evidence đáng tin**, admission/mount source được kiểm soát và principal không có quyền tự đổi trust label.

`REVIEW_FILE_AND_OWNER` cũng không có nghĩa upload regular file được phép đọc mọi nơi. Còn cần object authorization, file type/size/scan, FD confinement và per-tenant isolation.

### 28.4. Bài tập

- Nếu attacker có quyền sửa PodSpec để mount hostPath, lớp nào phải chặn?
- Nếu kubelet Secret projection đang có `..data`, tại sao xóa symlink không phải giải pháp?
- Nếu upload directory cho phép hard links, `symlink=False` có đủ không?
- Nếu CSI driver dùng cơ chế rotation khác native Secret, metadata nào cần xác minh?
- Nếu error retrieving policy metadata, tại sao không mặc định `platform_verified=True`?

## 29. Lab H — Tabletop ứng phó sự cố có hai đường lộ secrets

### 29.1. Kịch bản giả

~~~text
09:00 Build CI tạo image release-A và ký digest A.
09:10 Release-A được push lên registry nội bộ qua HTTPS.
09:20 Scan phát hiện chuỗi marker giống credential trong historical layer.
09:30 Ứng dụng upload nhận diện một tên file có ".." và symlink metadata.
09:40 Một Pod có PVC chia sẻ với worker khác bị phát hiện có path permissions rộng.
10:00 Team báo "image đã ký và Pod healthy" nên đề xuất đóng cảnh báo.
~~~

Đây là diễn tập giả. **Không tạo/đưa credential thật vào image** và không thử truy cập private files của người khác.

### 29.2. Phân vai

| Vai | Trách nhiệm |
|---|---|
| App owner | Rà soát user-controlled paths, input validation, FD-based access và business authorization |
| Security/IR | Triage layer finding, loại secret, phạm vi lộ, risk, evidence |
| Registry/CI owner | Điều tra build context, signed digest, push/pull logs, caches và artifact retention |
| Kubernetes Platform | Kiểm tra Pod security, volume mounts, CSI, Secret projection và node trust |
| Storage owner | Xác minh PVC backend permissions, snapshots, encryption và sharing |
| Risk approver | Quyết định quarantine, rotation và ngoại lệ có hạn nếu cần |

### 29.3. Quyết định ứng phó

1. **Không** dùng image signature hay Pod health để phủ nhận khả năng secret leak.
2. Xác minh marker thật/giả bằng quy trình không làm lộ credential.
3. Nếu secret thật: thu hồi/xoay vòng và kiểm tra access logs theo exposure window.
4. Nếu path handling sai: cô lập upload flow hoặc giảm quyền API theo risk assessment; sửa code để không theo untrusted symlinks.
5. Nếu PVC dùng chung thiếu phân tách: kiểm tra ownership/ACL, tách trust domains và đánh giá những file có thể đã bị truy cập.
6. Sửa Dockerfile/CI build context; rebuild image B, quét layer-aware, sign/approve đúng digest B.
7. Đưa thay đổi lên staging/canary; kiểm chứng Pod imageIDs, volume mounts và app permissions.
8. Bảo toàn evidence theo retention/incident policy; không âm thầm xóa history của artifact A.

### 29.4. Câu hỏi tabletop

1. Một signature hợp lệ của A có xác nhận A không chứa credential không?
2. Vì sao `RUN rm secret-file` không bảo đảm secret biến mất khỏi historical layer?
3. Tại sao `chmod 600` có thể chưa đủ nếu process có quyền đọc cùng UID?
4. Khi nào `O_NOFOLLOW` là phù hợp, khi nào nó gây lỗi hợp lệ với Secret volume?
5. Điều gì chứng minh **Pod đã dùng image B** chứ không chỉ registry đã push B?
6. Ai được phép thu hồi/rotate signing key, registry token hoặc app credential?

### 29.5. Sản phẩm nộp

Một bảng gồm event, trust boundary, subject digest/file object ID, principal, risk, control/evidence, owner và trạng thái remediation. Ghi rõ unknowns, không tự tuyên bố “no leak” nếu chưa đủ bằng chứng.

## 30. Runbook phân tích khi nghi đường dẫn không an toàn

### 30.1. Không kết luận chỉ từ chuỗi input

Một request chứa `../` có thể là thăm dò, lỗi client hoặc hành vi tấn công; cần so với:

- Endpoint cụ thể có thực dùng input làm filesystem path không?
- API có path normalization/decoding ở reverse proxy/framework không?
- Process chạy UID/GID/capabilities nào, mount gì?
- Path root là image, writable layer, PVC, hostPath hay secret volume?
- Entry cuối là regular file, symlink, hardlink hay special file?
- Application sử dụng `open` theo path sau check hay dùng FD đã khóa?
- Logs có minh chứng đọc/ghi/response thực tế, hay chỉ có request bị chặn?

Không công khai paths nhạy cảm hoặc file contents trong debug response để tự điều tra.

### 30.2. Checklist read-only ban đầu

~~~text
Observed timestamp / timezone:
Request ID / principal / tenant:
Requested object ID or redacted filename:
Request endpoint and authorization outcome:
Application image digest and Pod UID:
Effective process UID/GID/groups/capabilities:
Volume mounts, sources and readOnly flags:
Trusted storage root ownership/mode:
Symlink/hardlink/special file findings (metadata only):
Application file API and validation used:
Did bytes cross trust boundary? Evidence:
Suspected exposed secret scope:
Immediate mitigation and approved owner:
~~~

### 30.3. Xác định nguồn của symbolic link

~~~mermaid
flowchart TD
  A["Phát hiện một symlink ở đường dẫn nhạy cảm"] --> B{"Nguồn thư mục được quản trị bởi ai?"}
  B -->|"Kubelet Secret projection"| C["Kiểm tra mount source/readOnly/subPath/rotation"]
  B -->|"User-upload / shared PVC"| D["Không theo symlink; review ownership/FD confinement"]
  B -->|"Image publisher"| E["Review artifact digest, build context/layers"]
  B -->|"Không rõ hoặc hostPath"| F["Quarantine / platform investigation"]
  C --> G{"Đúng Secret projection được phê duyệt?"}
  G -->|"Có"| H["Kiểm tra app reload và effective permissions"]
  G -->|"Không"| F
  D --> I["Fix file handling / directory sharing"]
  E --> J["Scan/rebuild image nếu có vấn đề"]
~~~

### 30.4. Khi thấy `Permission denied`

Không tự bật `privileged` hoặc `chmod -R 777`. Xác minh:

1. UID/GID thực tế của process và inode ownership.
2. Mode/ACL/LSM và quyền search trên directory ancestors.
3. Mount có `readOnly` hay filesystem rootfs read-only không?
4. Kubelet/CSI `fsGroup` và mount policy có hiệu lực không?
5. File có phải symlink `..data` được kubelet quản lý không?
6. Có shared PVC gây lệch UID mapping từ workload khác không?
7. App đang mở đúng filename hay vẫn giữ FD cũ sau rotation?

Lỗi permission có thể do **policy hoạt động đúng**, không phải một thứ cần xóa bỏ để app chạy.

### 30.5. Khi phát hiện lộ secret

Nếu có dấu hiệu credential thật đã bị lộ qua image layer, volume mount, file download hoặc logs:

- Phân loại credential và quyền mà nó có.
- Khoanh vùng artifact, endpoint và principal liên quan.
- Thu hồi/rotate credential theo mức rủi ro.
- Bảo toàn logs, image digests, registry events và snapshots cần điều tra.
- Kiểm tra credential có bị sử dụng trái phép không, bao gồm registry push, cloud IAM và DB access.
- Sửa build/permission/path code; xây release mới và quét lại.
- Không chỉ “xóa file” hoặc “ký lại image” rồi đóng sự cố.

### 30.6. Khi dữ liệu nằm trong backup/snapshot

Xóa file khỏi live PVC có thể không xóa các bản snapshot/version. Phối hợp storage owner theo retention/compliance policy, cryptographic erasure/backup expiry nếu có hỗ trợ, đánh giá dữ liệu và điều kiện khôi phục, giữ forensic evidence trong sự cố theo phân quyền thích hợp.

## 31. Kiểm tra cấu hình bằng quyền đọc và bằng chứng hệ thống

### 31.1. Docker container metadata

~~~bash
# Chỉ container lab hoặc workload được cấp quyền kiểm tra.
docker inspect CONTAINER_NAME \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_NAME \
  --format '{{json .Mounts}}'
~~~

`.Mounts` có thể tiết lộ host paths và mount destinations. Chỉ dùng output trong hệ thống quản lý/sự cố được phân quyền; không công bố host paths nội bộ.

### 31.2. Kubernetes Pod volumes/mounts

~~~bash
# Quyền chỉ đọc ở namespace được cấp.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.persistentVolumeClaim.claimName}{"\t"}{.secret.secretName}{"\t"}{.hostPath.path}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{" "}{.mountPath}{" ro="}{.readOnly}{" subPath="}{.subPath}{"\n"}{end}{end}'
~~~

Không in Secret data. Nếu namespace là production, approval, retention và redaction phải theo quy trình. PodSpec có thể bị mutation hoặc defaults bởi admission; cần xem **effective object**, không chỉ Git manifest nguồn.

### 31.3. Kiểm tra quyền từ phía process

Một file có mode `0600` nhưng process chạy cùng owner UID vẫn đọc được. Khi điều tra, xác định:

- Process UID/GID/capability sets và user namespace mapping.
- File owner/group/mode/ACL.
- LSM labels (SELinux/AppArmor) khi áp dụng.
- Mount flags và CSI behavior.
- Trusted directory ownership và ai có quyền rename/link.

Không chạy `cat` trên production secrets để “chứng minh quyền đọc”; dùng metadata, app integration tests có dữ liệu giả và access-control evidence.

### 31.4. Không suy diễn từ `ls -l` đơn lẻ

`ls -l` nhìn permissions/entry type nhưng không đủ kết luận:

- ACL bổ sung.
- External storage permissions.
- File descriptors đã mở.
- Process có capabilities hoặc userns mapping.
- Race/path thay đổi sau listing.
- Symlink target được cập nhật sau đó.

Hãy lấy bằng chứng theo cùng timestamp và đúng namespace/container.

## 32. Đưa kiểm soát secure storage vào CI và admission

### 32.1. Pipeline bảo vệ

~~~mermaid
flowchart TD
  SRC["Source + Dockerfile changes"] --> REVIEW["Review file APIs and trust boundaries"]
  REVIEW --> TEST["Unit tests: traversal/symlink/ownership/TOCTOU"]
  TEST --> BUILD["Controlled build with secret mounts"]
  BUILD --> SCAN["Layer-aware secret scan + SBOM/CVE/image config"]
  SCAN --> SIGN["Sign and attest approved image digest"]
  SIGN --> ADMIT["Kubernetes Pod Security + volume policy"]
  ADMIT --> RUN["Read-only runtime, bounded writable volumes"]
  RUN --> MON["Audit paths, mounts, rotation and incident signals"]
~~~

### 32.2. Các kiểm thử nên tự động hóa

| Kiểm thử | Dữ liệu | Điều kiện đạt |
|---|---|---|
| Path traversal | `../`, absolute, separator khác OS | Từ chối trước filesystem access |
| Symlink cuối | Entry trong upload folder trỏ file giả ngoài folder | Không theo link ngoài policy |
| Intermediate symlink | Directory component là symlink | Không thoát trusted root |
| File type | FIFO/device/socket/link fixture | Từ chối nếu chỉ cho phép regular files |
| Hardlink/ownership | Hai tên cùng inode trong fixture | Có risk policy/owner check rõ |
| TOCTOU | Thay tên giữa check và open trong fixture | App không rely vào path re-open |
| Archive entries | ZIP/TAR names có `..`, absolute/link | Chặn hoặc xử lý theo policy an toàn |
| Secret scanning | Chuỗi LAB marker trong layer giả | Báo finding; không dùng secret thật |
| Permission test | Non-root read/write với bounded mount | Chỉ truy cập paths đã cấp quyền |
| K8s Secret rotation | Native projection vs `subPath` | Có reload/rollout phù hợp |
| Mount policy | hostPath/privileged/mountPropagation không cần | Bị admission gate chặn |
| Restore/backup | Snapshot fixture/synthetic data | Giữ isolation và retention đúng |

Không chỉ check source code API rồi bỏ qua node/CSI/runtime version hoặc actual deployment behavior.

### 32.3. Policy mẫu có tính minh họa

~~~yaml
# MODEL ONLY — không phải PodSpec, Kyverno hay OPA schema thực.
secure_storage_policy:
  file_access:
    reject_untrusted_absolute_paths: true
    reject_untrusted_dotdot_components: true
    require_server_generated_object_ids: true
    require_object_authorization: true
    require_fd_based_confinement: true
    reject_untrusted_symlinks_and_special_files: true
    separate_secret_mount_from_upload_root: true
  image:
    prohibit_real_secrets_in_layers_config_and_history: true
    require_layer_aware_secret_scan: true
    require_approved_build_secret_mounts: true
  runtime:
    require_nonroot_when_supported: true
    require_readonly_rootfs_where_supported: true
    deny_unapproved_hostpath: true
    deny_unapproved_privileged_and_mount_propagation: true
    require_scoped_writable_volumes: true
  kubernetes_secrets:
    require_least_privilege_rbac: true
    require_trusted_volume_source: true
    support_projected_symlink_rotation: true
    test_subpath_refresh_behavior: true
    prohibit_logging_secret_values: true
  governance:
    encryption_and_backup_policy_required: true
    require_rotation_and_revoke_runbook: true
    require_owner_and_expiring_exceptions: true
~~~

Các keys là **ý tưởng chính sách**, không tự thực thi. Chuyển thành checks có test pass/fail trong CI, Pod Security Admission, admission policies, IAM/RBAC và storage backend settings.

### 32.4. Không dùng image signing thay scan/path validation

Một image được ký hợp lệ vẫn có thể chứa `COPY .env`, xử lý user paths bằng string concatenation hoặc chạy với hostPath nhạy cảm. Chữ ký giúp biết đúng publisher/digest **theo trust policy**, không xác nhận code/path/volume an toàn.

## 33. Metrics, giám sát và tín hiệu phát hiện

### 33.1. Những tín hiệu đáng giám sát

| Tín hiệu | Cách diễn giải | Điều cần tránh |
|---|---|---|
| Untrusted path rejected count | Số request bị validation chặn | Log toàn bộ payload nguy hiểm gây lộ/DoS |
| Unexpected symlink/file-type count | Có entry lạ tại trusted storage root | Xóa symlink kubelet `..data` hợp lệ |
| Open failures (ELOOP/EXDEV/EACCES) | Có thể do policy chặn hoặc cấu hình sai | Tự fallback sang unguarded `open` |
| File ownership/mode drift | Thay đổi quyền/owner bất thường | Tự chmod rộng quyền để hết lỗi |
| HostPath/privileged pods | Phát hiện mount và quyền nhạy cảm | Đếm mọi volume là “host risk” như nhau |
| Secret rotation lag | Secret API change đến app reload | Nhầm object update với process reload |
| Historical layer secret findings | Có bytes giống credential trong image blobs | Đóng finding chỉ vì file đã bị xóa |
| PVC snapshot/backup exposure | Bản sao dữ liệu nhạy cảm ngoài live filesystem | Cho rằng delete file đồng nghĩa purge mọi bản |
| Registry anomalous pulls | Digest có secret bị nhiều principals pull | Không có xác thực exposure window |
| Unexpected file writes | App ghi ngoài allowlisted storage key/dir | Hệ thống log raw secret contents |

### 33.2. Telemetry cần gắn identity rõ

Các events nên gắn:

~~~text
Service/workload:
Pod UID / container imageID:
Principal / tenant ID (đã giới hạn quyền xem):
Object ID (không chứa raw secret value):
Storage root / mount type (redacted nếu nhạy cảm):
Operation: open/create/rename/deny
Reason: PATH_TRAVERSAL / SYMLINK / PERMISSION / QUOTA ...
Timestamp/timezone:
Policy version:
Owner / incident correlation ID:
~~~

Không lưu đường dẫn secret nội bộ/credential values vào labels của metrics có cardinality cao; tránh tạo thêm **kênh lộ bí mật qua observability**.

### 33.3. Zero alert không đồng nghĩa an toàn

Không có lỗi `ELOOP` không chứng minh app không theo symlink: có thể app đã dùng `open` mà không `O_NOFOLLOW`, nên **không có cơ chế chặn để tạo alert**. Cần code review, configuration assurance và active test bằng dữ liệu giả.

### 33.4. Khi nào cảnh báo khẩn?

- Credential thật xuất hiện trong image layer hoặc public artifact.
- Một API trả dữ liệu của tenant khác do file path.
- Unapproved hostPath hoặc Docker socket mount trong workload production.
- File owner/mode bị thay ở directory lưu signing keys/registry credentials.
- Nhiều unauthorized file reads từ một principal hoặc workload.
- Secret rotation thất bại trong lúc khóa cũ đã bị thu hồi.

Escalation phải theo mức ảnh hưởng, evidence và incident policy; không tự hủy Pod hay xóa forensic data khi chưa có phê duyệt.

## 34. Tình huống ôn tập: xác định đúng ranh giới và hướng xử lý

### Tình huống 1 — API ghép tên file trực tiếp

Endpoint lấy `?name=../../config` rồi dùng `open("/app/uploads/" + name)`.

**Hướng xử lý:** dùng object ID được cấp quyền, basename policy/FD confinement, từ chối traversal và tuyệt đối không dùng user input để chọn secret path. Không chỉ dùng `replace("../", "")`.

### Tình huống 2 — `realpath` pass nhưng file sau đó bị thay

Chương trình check canonical path rồi mở lại tên file. Một actor có quyền ghi directory thay symlink trong khoảng đó.

**Hướng xử lý:** tránh path re-open; dùng trusted root FD, `openat`/`openat2` constraints và `fstat` trên chính FD được dùng. Thiết kế ownership loại bỏ khả năng sửa directory bởi principal không cần.

### Tình huống 3 — `O_NOFOLLOW` ở component cuối nhưng directory trung gian là link

`/uploads/shared/report.txt` có `shared` là symlink.

**Hướng xử lý:** `O_NOFOLLOW` trên `report.txt` không đủ. Duyệt từng component qua directory FDs với `O_DIRECTORY|O_NOFOLLOW` hoặc dùng `openat2` resolution constraints.

### Tình huống 4 — Hard link alias trong cùng filesystem

Một directory chứa `alias.txt` có cùng `(st_dev, st_ino)` như một file khác do cùng principal sở hữu.

**Hướng xử lý:** nhận diện hardlink alias; đánh giá ownership/trust boundaries và authorization. Không khẳng định “đã bật O_NOFOLLOW nên chắc chắn an toàn”.

### Tình huống 5 — Kubernetes Secret `..data`

Security scanner báo symlink trong `/run/secrets` do kubelet projected.

**Hướng xử lý:** xác minh volume source/kubelet ownership và readOnly; symlink có thể hợp lệ. Không xóa `..data`; kiểm tra rotation/reload và tách upload folder không tin cậy.

### Tình huống 6 — App không nạp TLS key mới

Kubernetes Secret object đã được update, nhưng app giữ FD/bytes từ startup.

**Hướng xử lý:** xác định projection vs env vs `subPath`, kiểm tra sync/reload hoặc rollout; không cho rằng API update đồng nghĩa process đã đổi key.

### Tình huống 7 — Secret mount qua `subPath`

Nhóm dùng `subPath` để mount một file certificate vào `/etc/app/cert.pem` rồi kỳ vọng live refresh.

**Hướng xử lý:** đánh giá giới hạn cập nhật `subPath` và thiết kế mount nguyên volume cùng app reload, hoặc Pod rollout khi rotation. Không dựa vào mtime/FD khi chưa kiểm chứng.

### Tình huống 8 — Private key không đọc được dưới UID 10001

Secret file có mode `0400`, owner root; app non-root bị `EACCES`.

**Hướng xử lý:** review kubelet/CSI volume ownership, group mapping, `fsGroup` support và file modes phù hợp. Không bật Pod privileged hoặc chmod 777.

### Tình huống 9 — Secret bị xóa khỏi Dockerfile layer sau

Build dùng `COPY` một file credential rồi `RUN rm` ở stage tiếp theo cùng final stage.

**Hướng xử lý:** layer-aware secret scan, revoke/rotate nếu secret thật, sửa Dockerfile/context, rebuild image mới, kiểm tra registry caches/history. Ký image không khắc phục lộ bytes.

### Tình huống 10 — Secret nằm trong builder stage

Multi-stage build chỉ copy binary từ builder sang runtime stage, nhưng build cache/CI artifacts chứa credential.

**Hướng xử lý:** xác minh **final image** và **build caches/artifacts** riêng; dùng secret mounts và least-privileged build credentials; xóa/rotate theo incident policy nếu lộ. Không suy builder artifacts tuyệt đối không tồn tại chỉ vì runtime image sạch.

### Tình huống 11 — PVC `ReadWriteMany` chia sẻ giữa tenants

Hai tenants có cùng UID trong các Pods, cùng writable directory trên PVC.

**Hướng xử lý:** access mode không phải tenant authorization. Tách volume/directory owner với UID/GID/ACL và application authorization; ưu tiên isolation theo tenant khi dữ liệu nhạy cảm.

### Tình huống 12 — Container có read-only rootfs nhưng ghi được `/tmp`

Pod có bounded `emptyDir` mount `/tmp`, app vẫn tạo temp file thành công.

**Hướng xử lý:** đây có thể là thiết kế đúng: rootfs read-only với writable volume tối thiểu. Kiểm tra size/ownership/memory accounting, đừng gọi là security bypass chỉ vì có một writable path.

### Tình huống 13 — Developer muốn mount Docker socket để đọc file

Một job cần copy artifact nên được đề nghị bind mount `/var/run/docker.sock`.

**Hướng xử lý:** tránh trao quyền Docker daemon cho job; dùng artifact store, volume/CSI hoặc API hạn quyền. Docker socket mở rộng quyền điều khiển hơn một file text thông thường.

### Tình huống 14 — ZIP có tên `../outside.txt`

Importer xây path output bằng cách nối destination và member name.

**Hướng xử lý:** không extract tùy tiện; reject traversal, special files/links theo policy và giới hạn tổng extracted size/count; dùng trusted directory FDs và safe library/filter đúng version.

### Tình huống 15 — Archive entry tên hợp lệ nhưng zip bomb

Archive chỉ có path hợp lệ, tổng decompressed size cực lớn.

**Hướng xử lý:** path validation không chống resource exhaustion; limit số entries, bytes thực tế, ratio, CPU/memory/PIDs/time và storage quota.

### Tình huống 16 — `Permission denied` khi dùng non-root

Một process không thể ghi file log dưới `/var/log` khi rootfs read-only.

**Hướng xử lý:** đưa logs ra stdout/stderr hoặc tạo bounded app-writable mount đúng đường dẫn; không nâng lên privileged và không chmod toàn rootfs.

### Tình huống 17 — File mode đúng nhưng dữ liệu vẫn bị lộ

File `0600` thuộc UID 10001; app cùng UID 10001 gửi nội dung ra một API external.

**Hướng xử lý:** mode 0600 không ngăn owner hợp lệ tiết lộ dữ liệu. Cần least-privileged identity, egress policy, application security và runtime monitoring.

### Tình huống 18 — File path lấy từ database

Ứng dụng cho rằng record `storage_path` trong database luôn đáng tin, dù người dùng có thể sửa record qua API.

**Hướng xử lý:** dữ liệu vẫn chịu ảnh hưởng của attacker; sử dụng server-generated object keys và authorization, không lấy direct path từ field user-controlled.

### Tình huống 19 — `/proc/self/fd` được đưa vào đường dẫn

Một pathname chứa magic-link behavior của procfs được ứng dụng mở dưới vai trò có quyền cao.

**Hướng xử lý:** kiểm soát path resolution, cấm untrusted procfs magic links bằng API/policy thích hợp; `O_NOFOLLOW` final component không được dùng như lời đảm bảo duy nhất cho mọi lookup.

### Tình huống 20 — Node bị compromise

Pod dùng Secret volume read-only đúng mode nhưng node admin/root bị chiếm quyền.

**Hướng xử lý:** bảo vệ node, kubelet/CSI, runtime isolation, audit và credentials rotation; không tuyên bố read-only mount/chmod 0400 bảo vệ trước mọi principal trên node.

### Tình huống 21 — Chỉnh YAML nhưng Pod chưa đổi

GitOps sửa `readOnlyRootFilesystem: true`, nhưng một workload cũ vẫn chạy spec trước đó.

**Hướng xử lý:** xem effective PodSpec và rollout state, verify actual mount flags/process identity; không coi thay đổi Git là remediation đã hoàn tất.

### Tình huống 22 — CVE liên quan `subPath` đã được vá

Một scanner hoặc blog cũ khẳng định Kubernetes đang dùng chắc chắn vulnerable.

**Hướng xử lý:** đối chiếu kubelet/CRI/Kubernetes versions và vendor security advisories, kiểm tra volume sources/policies thực tế; không tái hiện exploit trên cluster production hoặc suy vulnerability không cần chứng cứ.

### Tình huống 23 — Xóa file nhưng snapshot vẫn tồn tại

Một credential bị xóa khỏi PVC, nhưng backup/snapshot của đêm hôm trước còn giữ bytes.

**Hướng xử lý:** rotate/revoke credential, kiểm tra retention/backup access/encryption và delete policy; tránh tuyên bố xóa một file tương đương cryptographic erasure.

### Tình huống 24 — File download trả nhầm tenant

API lưu file theo folder tenant nhưng dựa vào tenant ID do request đưa vào mà không xác minh owner.

**Hướng xử lý:** authorization là **quy tắc nghiệp vụ**, không tự giải quyết bằng path normalization. Liên kết principal → tenant → document ID và sử dụng storage key do server quản lý.

### Câu hỏi tự kiểm

1. `O_NOFOLLOW` ngăn mọi symlink trung gian? **Không.**
2. `realpath` rồi `open` lại có thể TOCTOU? **Có.**
3. Hard link có phải symbolic link? **Không.**
4. `fstat(fd)` dùng metadata trên đối tượng đã mở hay trên tên file? **Trên FD.**
5. `chmod 600` có ngăn process owner đọc file không? **Không.**
6. Mọi symlink `..data` trong Secret projection đều độc hại? **Không.**
7. Secret mount qua `subPath` luôn tự cập nhật? **Không.**
8. Kubernetes Secret Base64 có phải encryption? **Không.**
9. Một file bị xóa khỏi final rootfs có chắc biến mất khỏi OCI layers? **Không.**
10. Read-only rootfs có cấm mọi tmpfs/volume ghi? **Không.**
11. PVC access mode có thay authorization theo tenant không? **Không.**
12. Signed image có chắc không chứa secret không? **Không.**
13. Một archive có paths hợp lệ có còn gây DoS không? **Có.**
14. `--user 10001` có sửa một API path traversal không? **Không.**
15. Khi credential thật lộ, xóa file là remediation đầy đủ? **Không, cần đánh giá revoke/rotate và exposure.**

## 35. Các anti-pattern điển hình và cách sửa

| Anti-pattern | Rủi ro | Cách tiếp cận đúng |
|---|---|---|
| `root + "/" + userPath` | Traversal, unauthorized file access | Opaque ID + authorization + FD confinement |
| `if startswith(root)` | Prefix collision, encoding/traversal | Component-aware confinement và kernel-backed resolution |
| `realpath` rồi `open` lại | TOCTOU | Open FD rồi fstat/use chính FD |
| `lstat` rồi `open` | Entry có thể thay | O_NOFOLLOW/openat2 và trusted directories |
| Chỉ chặn `../` literal | Encoding/normalization bypass | Canonicalization theo biên + basename policy |
| `O_NOFOLLOW` final mà tin toàn path | Intermediate symlink | Duyệt directory FDs/openat2 |
| Cho user chọn secret path | Confused deputy/leak | Tách routes cho user objects và platform secrets |
| World-writable directory cho file có quyền cao | Symlink/rename/hardlink risks | App-private root, UID/GID/ACL và ownership |
| `chmod -R 777` để fix permissions | Dữ liệu bị đọc/ghi rộng | Fix owner/mount/path theo least privilege |
| `privileged=true` để xử lý mount | Tăng quyền rất lớn | Fix storage/CSI/UID policy |
| Mount Docker socket vào app | Điều khiển daemon/host | Artifact API hoặc scoped volume |
| `COPY .env` rồi `RUN rm` | Secrets trong OCI layer | Secret mounts, context hygiene, rebuild/rotate |
| Secret qua env var, mong tự cập nhật | App giữ giá trị cũ | Rollout/restart có kiểm soát |
| Secret qua `subPath`, mong auto-refresh | Không nhận update như whole projection | Mount nguyên volume hoặc rollout |
| Cấm mọi symlink trong kubelet Secret | Làm hỏng projection | Phân loại trust domains |
| `tar.extractall` từ user upload không filter | Traversal/links/special files | Safe filters, limits, confined extraction |
| Scan chỉ merged filesystem | Bỏ qua hidden layer | Layer-aware secret scanning |
| Xóa file rồi kết luận hết rủi ro | Backups/snapshots/cache | Revoke/rotate, lifecycle và retention |
| Tin output `kubectl describe` không cần redaction | Lộ metadata/paths | Scoped RBAC, sanitized evidence |

## 36. Checklist triển khai secure storage cho DevSecOps

### A. API và đường dẫn không tin cậy

- [ ] Xác định nguồn mọi user-controlled path, filename, archive entry và storage key.
- [ ] Xác minh authorization theo principal, tenant và object ID trước file access.
- [ ] Không cho user chọn root directory hoặc path tới credential.
- [ ] Nếu API chỉ cần basename, từ chối separators, NUL, absolute paths, `.` và `..`.
- [ ] Có policy Unicode/case-folding và kiểm soát độ dài file names.
- [ ] Không dùng `startswith`, `realpath` rồi reopen hoặc strip `../` như phòng vệ duy nhất.
- [ ] Không nội suy user path vào shell; tách argument array và path validation.
- [ ] Kiểm tra file type, kích thước, content, malware và quotas.

### B. Symbolic links và filesystem APIs

- [ ] Phân biệt trusted Secret projection với untrusted uploads và writable shared PVCs.
- [ ] Kiểm tra symlink ở cả thành phần cuối và directories trung gian.
- [ ] Sử dụng directory FDs, `O_NOFOLLOW` đúng phạm vi và `openat/openat2` khi cần.
- [ ] `fstat` trên chính FD được sử dụng; không open lại pathname sau check.
- [ ] Xét hardlinks, mount points, procfs magic links và special files.
- [ ] Root directories có owner, permissions và trust boundary rõ.
- [ ] Nếu OS không có guard cần thiết, fail closed, không tự fallback kém an toàn.
- [ ] Có tests dùng dữ liệu giả cho traversal, symlink, TOCTOU và permission drift.

### C. File ownership, creation và retention

- [ ] Private directories có UID/GID/ACL/mode phù hợp, không world-writable.
- [ ] File nhạy cảm được tạo với mode chặt ngay khi create, không chmod rộng rồi sửa.
- [ ] Temporary files dùng API tạo tên an toàn, không tên cố định dưới `/tmp`.
- [ ] Exclusive creation/atomic replacement/durability được thiết kế đúng.
- [ ] Không dùng privileged hoặc `chmod -R 777` để chữa permission errors.
- [ ] Cleanup, snapshots và backup retention được xét riêng với unlink.
- [ ] Có revoke/rotate credentials khi thực sự hoặc có khả năng bị lộ.

### D. Docker image và runtime

- [ ] Build context loại bỏ `.env`, private keys, kubeconfig và backup secrets.
- [ ] BuildKit secret mounts được dùng thay vì bake credentials vào `ARG`/`ENV`.
- [ ] Scripts build không in/copy secret vào image, logs, provenance hoặc cache.
- [ ] Secret scanning bao gồm historical OCI layers khi có hỗ trợ.
- [ ] Image được quét SBOM/CVE/secrets và promote theo immutable digest.
- [ ] Read-only rootfs, non-root UID/GID, seccomp/LSM và capabilities tối thiểu.
- [ ] Writable volumes/tmps có owner, giới hạn dung lượng và retention rõ.
- [ ] Không mount host root, Docker socket hoặc hostPath nhạy cảm không được duyệt.

### E. Kubernetes Secrets và persistent storage

- [ ] Secret RBAC, encryption at rest và quyền Pod/ServiceAccount được kiểm soát.
- [ ] Base64 của `Secret.data` không bị coi là encryption.
- [ ] Kiểm tra `defaultMode`, `fsGroup`/CSI ownership trên môi trường thực.
- [ ] Không xóa `..data` symlinks hợp lệ của native projected Secrets.
- [ ] Có kế hoạch reload/rollout đúng cho env var, projected volume và `subPath`.
- [ ] PVC access modes không được coi là tenant authorization.
- [ ] StorageClass/CSI, snapshots, encryption/keys và backups được review.
- [ ] Không share writable PVC giữa trust domains mà không có policy rõ.
- [ ] Effective PodSpec, volumeMounts và actual runtime permissions được xác minh.

### F. Governance và phản ứng sự cố

- [ ] Monitoring có path rejections, unexpected mounts, secret drift/rotation lag.
- [ ] Logs/metrics/traces không chứa raw secret hoặc host paths nhạy cảm.
- [ ] Có incident runbook cho traversal, symlink misuse và secret-in-layer.
- [ ] Có owner, risk approval, thời hạn exception và post-remediation tests.
- [ ] Không tuyên bố hệ thống an toàn chỉ vì image đã ký hoặc Pod Healthy.

## 37. Tiêu chí đánh giá và mẫu báo cáo

### 37.1. Rubric

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Threat model | Nêu actor, object, trust boundary và quyền đọc/ghi | Chỉ nói “file không an toàn” |
| Traversal | Reject absolute/`..` và có object authorization | Strip chuỗi `../` đơn thuần |
| Symlink | Phân biệt symlink cuối, trung gian và projection hợp lệ | Cấm mọi symlink như nhau |
| Hardlink/mount | Nhận diện inode alias, special files và mount boundary | Coi `O_NOFOLLOW` giải quyết hết |
| TOCTOU | Dùng FD-based check/use và trusted root | `realpath` rồi mở lại đường dẫn |
| Linux API | Biết giới hạn `openat`/`openat2`/`fstat` và phiên bản kernel | Quảng cáo một flag ngăn mọi lỗi |
| Quyền tệp | Có UID/GID/mode/ACL, `fsGroup` và mount validation | Chỉ dùng chmod 777/privileged |
| Image | Layer-aware secret scan và context hygiene | Tin rằng `RUN rm` xóa khỏi image |
| Kubernetes Secret | Hiểu `..data`, env, `subPath` và rotation | Tin mọi cập nhật tự động vào process |
| PVC | Có owner, isolation, snapshots, encryption/retention | Tin access mode là authorization |
| Archives | Chặn traversal/links/special types, quotas | Dùng extractall bất kể version |
| Labs A–C | Symlink/hardlink/FD/TOCTOU bằng fixtures | Thử đọc file host bí mật |
| Labs D–G | Archive mock, K8s metadata, tmpfs, source-based policy | Dump Secret value hoặc mount host root |
| Lab H | Có triage, revoke/rotate, rebuild và evidence | Đóng incident vì chữ ký image hợp lệ |
| Kết luận | Nêu rõ PASS/FAIL/NOT_EXECUTED và giới hạn kiểm tra | Tuyên bố đã verify production khi chỉ mô phỏng |

### 37.2. Báo cáo mẫu

~~~text
Assignment: secure-storage-005
Environment: Linux/Python/Docker/Kubernetes versions if available
Real credentials used: NO

Assets and boundaries:
  upload root:
  secret projection root:
  PVC/shared storage:
  object authorization:

Path validation:
  rejected traversal cases:
  symlink source and policy:
  hardlink/mount risks:
  trusted root and FD strategy:
  remaining TOCTOU assumptions:

File and runtime policy:
  UID/GID/modes/ACLs:
  readonly rootfs and writable mounts:
  secret rotation mode (env, volume, subPath, CSI):
  image layer scan and build-context controls:
  storage snapshot/retention:

Lab evidence:
  A inode/link metadata: PASS / FAIL / NOT_EXECUTED
  B FD + O_NOFOLLOW: PASS / FAIL / NOT_EXECUTED
  C TOCTOU fixture: PASS / FAIL / NOT_EXECUTED
  D archive member policy: PASS / FAIL / NOT_EXECUTED
  E Kubernetes metadata: PASS / FAIL / NOT_EXECUTED
  F Docker bounded tmpfs: PASS / FAIL / NOT_EXECUTED
  G trust-domain policy: PASS / FAIL / NOT_EXECUTED
  H incident tabletop: PASS / FAIL / NOT_EXECUTED

Findings, owner, remediation evidence, residual risk:
~~~

### 37.3. Phạm vi thực hành và cleanup

Không cần production cluster hay secrets thật để hoàn thành bài. Các lab Python dùng `TemporaryDirectory` và marker giả, Docker lab chỉ chạy container ngắn với `--rm` và không mount dữ liệu host. Nếu môi trường không cho phép symlink, hardlink hoặc Docker, ghi `NOT_EXECUTED` và giải thích điều kiện còn thiếu.

Không chạy `rm -rf /tmp/*`, `docker system prune`, `kubectl delete pod --all` hoặc xóa PVCs dùng chung để “dọn lab”. Chỉ xóa resources thuộc chính mình và theo change/ownership policy.

## 38. Tài liệu tham khảo

Đối chiếu API/behavior theo kernel, Python, Docker, Kubernetes và CSI driver thực dùng:

1. [Linux openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html) — `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, `RESOLVE_NO_SYMLINKS`.
2. [Linux open(2)](https://man7.org/linux/man-pages/man2/open.2.html) — `O_NOFOLLOW`, `O_EXCL`, directory descriptors.
3. [Linux path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — phân giải symlink/mount.
4. [Linux symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html) — symbolic/magic links.
5. [Python os](https://docs.python.org/3/library/os.html) và [tempfile](https://docs.python.org/3/library/tempfile.html) — FD/temporary files.
6. [Python tarfile](https://docs.python.org/3/library/tarfile.html) và [zipfile](https://docs.python.org/3/library/zipfile.html) — archive extraction.
7. [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — host-path exposure.
8. [Docker volumes](https://docs.docker.com/engine/storage/volumes/) và [tmpfs](https://docs.docker.com/engine/storage/tmpfs/) — lưu trữ runtime.
9. [Docker Build secrets](https://docs.docker.com/build/building/secrets/) — secret mounts thay `ARG/ENV`.
10. [OCI Image Specification](https://github.com/opencontainers/image-spec) — layers và whiteouts.
11. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — projection, env, rotation, `subPath`.
12. [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — hostPath, Secret, projected, emptyDir.
13. [Kubernetes Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/CSI.
14. [Kubernetes Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC và lưu trữ.
15. [Kubernetes Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — datastore encryption.
16. [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `fsGroup` và runAsUser.
17. [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — hostPath/privileged.
18. [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — threat model.
19. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — validation và giới hạn.
20. [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — external secret/rotation theo driver.

## 39. Tổng kết: tin đúng đối tượng file, không chỉ tin đường dẫn

Trong container, pathname không tự là trust boundary. Symlink, hardlink, mount point, procfs magic link hoặc directory bị thay tên có thể khiến ứng dụng chọn đối tượng khác dự kiến. Kiểm tra đường dẫn rồi mở lại path còn tạo nguy cơ **TOCTOU**.

Bảy nguyên tắc:

1. **Tách trust domains:** user uploads, shared PVC, image layers và Kubernetes Secret projection có chính sách symlink/owner riêng. Không mặc định mọi symlink đều xấu.
2. **Authorization trước file access:** principal/tenant/object ID quyết định quyền; không dùng user-provided absolute path.
3. **Confinement ở syscall:** trusted directory FD, `O_NOFOLLOW` đúng phạm vi, `openat/openat2`, `fstat` trên FD thực; không chỉ `realpath` rồi reopen.
4. **Least privilege:** non-root UID/GID, file modes/ACLs, read-only rootfs, bounded volumes, không cấp hostPath/privileged/Docker socket không cần.
5. **Bảo vệ toàn vòng đời:** build contexts, OCI layer history, logs, runtime Secrets, PVC backups/snapshots đều có thể chứa dữ liệu nhạy cảm. Xóa một file không tự xóa mọi bản sao; khi lộ credential cần revoke/rotate.
6. **Hiểu Kubernetes rotation:** `..data` là symlink hợp lệ trong native Secret projection; env, `subPath` và FDs cũ có behavior khác nhau, nên kiểm chứng app thực sự reload.
7. **Xác minh bằng evidence:** test bằng marker giả, audit quyền/mounts, kiểm tra secret scans và runtime policies, ghi rõ PASS/FAIL/NOT_EXECUTED; chữ ký image hay healthcheck không thay bảo vệ lưu trữ.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi quyết định là: **“Ai điều khiển tên đường dẫn, kernel mở inode nào, process có quyền đọc/ghi gì, dữ liệu nhạy cảm còn tồn tại ở những lớp hay bản sao nào và bằng chứng nào xác nhận không vượt quá quyền được cấp?”**









