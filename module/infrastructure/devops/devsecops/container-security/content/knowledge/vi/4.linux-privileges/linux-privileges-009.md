# Kiểm chứng danh tính cùng capabilities của tiến trình

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container từ thiết kế image, build, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Đặc quyền Linux.  
> **Mục tiêu chính:** Biết **quan sát, diễn giải và đối chiếu bằng chứng thực tế** về UID, GID, user namespace, các tập Linux capabilities và những cơ chế ngăn tăng đặc quyền của một **tiến trình đang chạy**, thay vì chỉ tin rằng Dockerfile hoặc manifest đã được cấu hình an toàn.

## 1. Vì sao phải kiểm chứng thay vì chỉ đọc cấu hình?

Nhóm phát triển bàn giao image cho dịch vụ `billing-api` với dòng `USER 10001` trong Dockerfile. Tập tin Deployment cũng ghi `runAsNonRoot: true` và `capabilities.drop: ["ALL"]`. Nhóm vận hành kết luận “dịch vụ chắc chắn không có quyền cao”.

Kết luận này chưa đủ bằng chứng. Một workload có thể:

- Chạy một image hoặc digest khác bản đã review.
- Được runtime hoặc admission biến đổi cấu hình trước khi chạy.
- Có nhiều container, init container hoặc tiến trình con với các credential khác nhau.
- Dùng một chương trình có setuid bit hay file capabilities, làm thay đổi đặc quyền ở một bước `execve` nếu điều kiện cho phép.
- Có UID 0 **trong user namespace con**, nhưng được ánh xạ tới UID không đặc quyền ở namespace cha.
- Có UID không phải root nhưng vẫn được cấp capability cụ thể hoặc credential mạnh của Kubernetes/cloud/DB.
- Được mount socket, device hoặc filesystem host nhạy cảm, khiến rủi ro không chỉ phụ thuộc UID/capabilities.

**Kiểm chứng** nghĩa là nối được ba loại bằng chứng:

1. **Ý định cấu hình:** image metadata, Dockerfile, manifest, chính sách triển khai.
2. **Trạng thái thực thi:** PID thực, UID/GID, user namespace mapping, các tập capabilities, `NoNewPrivs`, seccomp và đường mount.
3. **Quyền với tài nguyên mục tiêu:** quyền file/volume, cơ chế kernel, chính sách MAC, khả năng gọi Kubernetes/cloud/DB API và các đường network.

Bài học này cung cấp quy trình quan sát **chỉ đọc** ở Linux, Docker và Kubernetes; tránh tự tăng đặc quyền chỉ để làm thí nghiệm.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Đọc bốn giá trị `Uid`/`Gid` trong `/proc/<pid>/status` và phân biệt real, effective, saved, filesystem IDs.
2. Kiểm tra primary/supplementary groups, user namespace và ánh xạ `uid_map`/`gid_map`.
3. Giải thích chính xác `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb` và đọc bitmask khả năng có đặc quyền.
4. Phân biệt quyền **đang hiệu lực** với quyền **có thể được nhận sau `execve`**.
5. Xác định vai trò của `NoNewPrivs`, seccomp và AppArmor/SELinux trong đánh giá quyền thực tế.
6. Phân biệt các lệnh kiểm tra trên host, trong container và trong một shell tạo bằng `kubectl exec`.
7. Đối chiếu Docker/Kubernetes security context với trạng thái **đúng tiến trình cần đánh giá**.
8. Đề xuất cách giảm đặc quyền, bằng chứng kiểm thử và phản ứng khi phát hiện sai lệch.

## 2. Mô hình tư duy: từ danh tính đến thao tác được phép

Một tiến trình muốn thực hiện hành động phải vượt qua nhiều phép kiểm tra. Ví dụ, API muốn mở một file, bind cổng hoặc cấu hình giao diện mạng.

```mermaid
flowchart TB
    A["Tiến trình đang chạy"]
    B["Credential: UID/GID + supplementary groups"]
    C["User namespace và ánh xạ ra namespace cha"]
    D["Capabilities: effective/permitted/bounding/..."]
    E["Điều kiện thao tác: quyền tệp, namespace, device, mount"]
    F["Seccomp + LSM + no_new_privs + chính sách runtime"]
    G{"Kernel và tài nguyên đích chấp nhận?"}
    H["Thao tác được phép"]
    I["Từ chối / lỗi quyền"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Có"| H
    G -->|"Không"| I
```

Sơ đồ là cách nghĩ tổng quan, **không mô tả thứ tự kernel kiểm tra tất cả điều kiện trong từng syscall**. Tùy thao tác, kernel sử dụng tập điều kiện khác nhau; một số chính sách không liên quan tới một loại syscall cụ thể.

### 2.1. Quyền không chỉ là “root” hay “không root”

| Tín hiệu | Có ý nghĩa gì? | Điều chưa thể kết luận |
|---|---|---|
| `id -u` trả `0` | Effective UID trong namespace quan sát là 0 | Tiến trình có quyền root toàn host |
| `id -u` trả `10001` | Effective UID không phải 0 | Tiến trình không có bất kỳ capability nào |
| `CapEff` khác 0 | Có bit capability đang hiệu lực trong ngữ cảnh liên quan | Có thể dùng bit đó với mọi tài nguyên host |
| `CapEff` bằng 0 | Không có capability đang hiệu lực tại thời điểm quan sát | Không thể nhận capability qua cơ chế hợp lệ về sau |
| `CapBnd` có một bit | Capability đó không bị loại khỏi bounding set | Capability chắc chắn đang hiệu lực |
| `NoNewPrivs: 1` | Có giới hạn nhận thêm đặc quyền qua `execve` theo quy tắc kernel | Không có quyền hiện hữu hoặc không thể gọi dịch vụ khác |
| `Seccomp: 2` | Tiến trình đang chạy trong chế độ seccomp filter | Policy lọc đã đầy đủ hoặc không thể khai thác ứng dụng |
| Dockerfile `USER 10001` | Image thiết lập danh tính khởi chạy mặc định | Pod thực tế vẫn dùng danh tính đó |

**Một chỉ số đơn lẻ không đủ** để ký duyệt security baseline.

## 3. “Đúng tiến trình” nghĩa là gì?

Khi dùng `kubectl exec` hoặc `docker exec`, bạn thường tạo **một tiến trình shell mới** trong container. Tiến trình đó không nhất thiết có credential giống hoàn toàn tiến trình ứng dụng:

- Có thể có UID/GID khác nếu runtime hỗ trợ override hoặc cấu hình đặc biệt.
- Có thể có tập capabilities khác do cách runtime thực hiện exec.
- Có thể không phải PID 1 hoặc không kế thừa mọi thuộc tính được tiến trình ứng dụng thiết lập sau khởi chạy.
- Những giá trị `/proc/self/...` của shell phản ánh **shell đang đọc**, không phải đương nhiên là ứng dụng.

Ví dụ:

```bash
# Trong môi trường Linux/container được phép truy cập:
id
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/self/status
```

Kết quả này nói về **tiến trình thực hiện lệnh**. Nếu bạn cần kiểm chứng ứng dụng:

1. Xác định PID của tiến trình ứng dụng trong **PID namespace mà bạn đang quan sát**.
2. Đọc `/proc/<PID>/status` và `/proc/<PID>/uid_map`/`gid_map` của **PID đó**.
3. Nếu ứng dụng có nhiều worker hoặc child processes, kiểm tra các PID quan trọng.
4. Ghi thời điểm quan sát vì credential có thể thay đổi theo vòng đời tiến trình.
5. So sánh với security context và image **đã thực sự chạy**, không chỉ với file ở repository.

**PID 1 không luôn là ứng dụng.** Nó có thể là init wrapper, supervisor hoặc entrypoint script; trong Pod có `shareProcessNamespace` hoặc mô hình runtime khác, PID 1 lại có ý nghĩa khác. Xác định tiến trình trước khi đọc.

### 3.1. Một PID có thể có nhiều cách gọi

- **PID trong container:** số PID mà tiến trình nhìn thấy qua PID namespace của container.
- **PID quan sát từ host:** số PID trong namespace của host, có thể khác.
- **Tên Pod/container:** định danh orchestration; không phải PID Linux.

Khi một lệnh in lỗi vì PID không tồn tại, trước tiên hỏi “đang xem từ PID namespace nào?” thay vì cho rằng kernel đã thay đổi.

## 4. Kiểm chứng UID và GID: real, effective, saved, filesystem

Trong Linux, credential của một tiến trình không chỉ có một UID. Một nguồn quan sát phổ biến là `/proc/<pid>/status`:

```text
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001 20000
```

Bốn giá trị trên dòng `Uid` và `Gid` theo thứ tự:

1. **Real ID**: danh tính thực, tham gia một số quyết định tín hiệu và hệ thống.
2. **Effective ID**: danh tính hiệu lực dùng trong nhiều kiểm tra quyền.
3. **Saved set-ID**: giá trị được lưu để một số chương trình có thể đổi quyền trong khuôn khổ cho phép.
4. **Filesystem ID** (fsuid/fsgid): giá trị được kernel dùng trong nhiều kiểm tra quyền filesystem.

`Groups` liệt kê các supplementary groups nhìn thấy trong namespace đang quan sát. Không suy rằng nhóm chỉ có một phần tử chỉ vì `id -g` cho một GID.

### 4.1. Phân biệt các lệnh

```bash
id
id -u
id -ru
id -g
id -rg
id -G

grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

- `id -u` cho effective UID, `id -ru` cho real UID.
- `id -g` cho effective GID, `id -rg` cho real GID.
- `id -G` cho danh sách group IDs có thể liên quan quyền truy cập.
- `/proc/self/status` cung cấp cả real/effective/saved/filesystem IDs và nhóm.

**Lưu ý:** `id` và `whoami` chỉ là công cụ hiển thị; cách hiện tên người dùng phụ thuộc `/etc/passwd`/dịch vụ tên người dùng trong môi trường. Quyền kernel kiểm tra dựa vào IDs và các thuộc tính credential, không chỉ chuỗi “root” hay “appuser”.

### 4.2. Vì sao fsuid/fsgid quan trọng?

Hầu hết chương trình thông thường có filesystem IDs trùng effective IDs, nhưng không phải mọi tiến trình. Nếu một công cụ có hành vi đổi fsuid/fsgid hoặc dùng cơ chế đặc biệt, chỉ nhìn `id -u` có thể không giải thích được quyền file.

Khi debug `Permission denied`, kiểm tra đồng thời:

- Các cột `Uid/Gid` và `Groups`.
- Owner/mode/ACL của file và **mọi thư mục cha**.
- Mount options, read-only rootfs/volume.
- User namespace mapping và idmapped mount nếu áp dụng.
- SELinux/AppArmor và các quyền bổ sung.

### 4.3. Credential có thể khác giữa tiến trình trong cùng container

Một ứng dụng có thể chạy master process với danh tính khởi động, rồi tạo worker process và chuyển UID/GID theo thiết kế. Các tiến trình đó có thể có tập capabilities khác nhau.

Không nên kiểm tra một PID “đại diện” rồi suy ra toàn bộ cây process có credential giống hệt. Với dịch vụ nhiều worker, hãy xác định **những tiến trình thực thi code nhận dữ liệu không tin cậy** và các tiến trình có quyền cao nhất.

## 5. User namespace: UID 0 bên trong ứng với ai bên ngoài?

Một container Linux có thể sử dụng **user namespace** để ánh xạ UID/GID trong container sang ID ở user namespace cha.

Kiểm tra:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
readlink /proc/self/ns/user
```

Một dòng mapping có ba cột:

```text
inside_start    parent_start    length
```

Giả sử:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

Trong phạm vi dải ánh xạ:

\[
ID_{\mathrm{parent}} = parent\_start + (ID_{\mathrm{inside}} - inside\_start)
\]

Ví dụ UID 0 trong namespace hiện tại tương ứng UID 100000 ở namespace cha; UID 10001 tương ứng UID 110001. GID 10001 tương ứng GID 210001.

### 5.1. Không suy namespace cha luôn là host vật lý

Nếu user namespaces lồng nhau, cột thứ hai là ID ở **namespace cha trực tiếp**. Muốn suy ra ID ở initial user namespace của host, phải ghép ánh xạ qua từng cấp.

```mermaid
flowchart LR
    A["Tiến trình trong user namespace C<br/>UID 0"]
    B["Namespace cha B<br/>UID 2000"]
    C["Initial namespace của host<br/>UID 102000"]
    A -->|"C uid_map: 0 2000 1"| B
    B -->|"B uid_map chứa 2000 → 102000"| C
```

**Không phải lúc nào cột ngoài cũng mang ý nghĩa “host UID”.** Trên Docker Desktop cho Windows/macOS, Linux container còn có thể được chạy bên trong VM Linux.

### 5.2. UID 0 và capability trong namespace con

UID 0 trong user namespace con có thể mang các capability **có hiệu lực trong phạm vi namespace đó**, nhưng không tự có quyền tương ứng đối với những tài nguyên do initial namespace host quản lý.

Một cách đọc hợp lý cần ghép:

1. `Uid/Gid` trong `/proc/<pid>/status`.
2. `uid_map/gid_map`.
3. Các tập `Cap*`.
4. Namespace sở hữu tài nguyên đích, mount và MAC policy.

Không thể kết luận “root container có quyền host” hoặc “root container hoàn toàn vô hại” chỉ từ một dòng.

## 6. Linux capabilities: vì sao cần quan sát nhiều tập?

**Linux capabilities** là những đơn vị đặc quyền được kernel phân chia thay cho một khối quyền root duy nhất.

Ví dụ:

| Capability | Thao tác thường liên quan | Ý nghĩa trong review container |
|---|---|---|
| `CAP_CHOWN` | Thay owner file trong phạm vi quyền | Có thể thay đổi ownership vùng dữ liệu đã được phép |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền DAC | Tăng quyền đối với file/dir trong phạm vi có hiệu lực |
| `CAP_FOWNER` | Vượt qua một số phép kiểm tra owner | Cần đánh giá khi container ghi volume chia sẻ |
| `CAP_NET_BIND_SERVICE` | Bind cổng được kernel coi là đặc quyền | Thường không cần nếu ứng dụng nghe cổng 8080 |
| `CAP_NET_RAW` | Một số thao tác raw socket | API HTTP thông thường ít cần |
| `CAP_NET_ADMIN` | Quản lý nhiều thuộc tính network | Quyền nhạy cảm trong network namespace |
| `CAP_SYS_PTRACE` | Theo dõi/điều khiển tiến trình theo điều kiện kernel | Có thể ảnh hưởng confidentiality của tiến trình được quan sát |
| `CAP_SYS_ADMIN` | Rất nhiều thao tác quản trị kernel | Nên tránh với workload ứng dụng thông thường |
| `CAP_SYS_MODULE` | Quản lý kernel module trong phạm vi áp dụng | Đặc biệt nguy hiểm nếu có quyền trên host kernel |
| `CAP_SETUID`, `CAP_SETGID` | Một số thao tác chuyển UID/GID | Có thể làm phức tạp phạm vi danh tính |
| `CAP_SETPCAP` | Điều chỉnh một số thuộc tính capability theo quy tắc kernel | Cần biết nếu ứng dụng động thay capability |

Tên capability không đủ xác định quyền thực tế trên host. Vẫn phải biết **tiến trình được cấp capability trong namespace nào** và tài nguyên đích thuộc phạm vi nào.

## 7. Năm trường `Cap*` trong `/proc/<pid>/status`

Đọc một tiến trình:

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
```

Ví dụ đầu ra minh họa cho một tiến trình được cấu hình hạn quyền:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
```

Mỗi giá trị là một **bitmask hexadecimal**. Mỗi bit ứng với một capability đã được kernel định nghĩa.

### 7.1. `CapInh` — inheritable

Là tập capability có thể tham gia vào quá trình xác định quyền sau khi tiến trình thực thi chương trình mới, tùy tập file capabilities và các điều kiện kernel.

**Không được hiểu** một capability có trong `CapInh` là đang hiệu lực. Nó là một đầu vào của quy tắc kế thừa/`execve`.

### 7.2. `CapPrm` — permitted

Là tập capability mà tiến trình **được phép dùng làm cơ sở để đặt vào tập effective** theo cơ chế tương ứng.

Nếu bit không nằm trong permitted set, tiến trình thông thường không thể tự đưa bit đó vào effective set chỉ bằng thao tác thay đổi flags nội bộ. Tuy nhiên, thay đổi credential qua `execve` và các cơ chế được kernel cho phép cần đánh giá riêng.

### 7.3. `CapEff` — effective

Là tập capability **đang được xem là có hiệu lực** tại thời điểm quan sát khi kernel thực hiện các phép kiểm tra tương ứng.

Ví dụ nếu `CapEff` có bit `CAP_NET_RAW`, tiến trình có thể được phép thực hiện một số thao tác raw socket **trong phạm vi namespace, policy và resource mà kernel cho phép**.

**CapEff khác 0 không có nghĩa quyền đó tác động được mọi tài nguyên host.**

### 7.4. `CapBnd` — bounding

Giới hạn tập capabilities có thể được lấy qua một số con đường khi thực thi tệp mới, đặc biệt là file-permitted capabilities trong phép tính qua `execve`.

**Không phải danh sách các capability đang hiệu lực.** Một bit xuất hiện trong `CapBnd` chưa chứng minh bit đó có trong `CapPrm` hoặc `CapEff`.

Khi drop một bit khỏi bounding set, giới hạn đó hữu ích để hạn việc nhận bit qua các lần thực thi tiếp theo. Việc thu hẹp bounding set cần tuân thủ quy tắc kernel và không nên cố chỉnh động trên hệ thống production để “kiểm thử”.

### 7.5. `CapAmb` — ambient

Tập **ambient capabilities** giúp một số capability được giữ qua `execve` của chương trình **không được đánh dấu đặc quyền**, theo các điều kiện kernel. Ambient set chịu ràng buộc: bit phải phù hợp với permitted/inheritable sets và bị xóa trong một số tình huống thực thi chương trình đặc quyền.

**Lưu ý:** Ambient capabilities là một lý do tiến trình chạy UID không phải root vẫn có thể mang quyền đặc biệt. Khi review không nên bỏ qua trường này.

### 7.6. Bảng đọc nhanh

| Trường | Câu hỏi trả lời | Sai lầm thường gặp |
|---|---|---|
| `CapInh` | Capability nào có thể tham gia kế thừa theo quy tắc? | Coi là quyền đang dùng |
| `CapPrm` | Tiến trình được phép bật effective những capability nào? | Coi luôn bằng effective |
| `CapEff` | Capability nào đang hiệu lực lúc quan sát? | Coi chắc chắn dùng được trên mọi namespace/resource |
| `CapBnd` | Những capability nào chưa bị chặn bởi giới hạn bounding cho cơ chế liên quan? | Coi là toàn bộ quyền hiện hữu |
| `CapAmb` | Capability ambient nào có thể được mang qua `execve` thông thường? | Bỏ qua vì tiến trình đang non-root |

### 7.7. Một ví dụ có một capability

`CAP_NET_BIND_SERVICE` có số bit 10 trên Linux, nên bitmask của riêng capability này là \(2^{10}=1024=\texttt{0x400}\).

Giả sử một tiến trình có:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000400
CapEff: 0000000000000400
CapBnd: 0000000000000400
CapAmb: 0000000000000000
```

Đọc đúng:

- Bit `CAP_NET_BIND_SERVICE` có trong permitted, effective và bounding sets.
- Chưa có ambient capability.
- Đó là một ví dụ về **tập quyền Linux đã cấp**, không chứng minh tiến trình đã bind cổng thấp, hay có quyền khác trên host.

Nếu `CapEff` bằng 0 nhưng `CapPrm` chứa `0x400`, tiến trình **không đang dùng** bit đó trong effective set; tùy chính sách và cơ chế kernel, nó có thể có khả năng kích hoạt lại mà không cần nhận capability mới.

## 8. Giải mã bitmask mà không phán đoán bằng mắt

Bitmask capability có thể rất dài, và số lượng capability được kernel hỗ trợ thay đổi theo phiên bản.

### 8.1. Công cụ phù hợp

Nếu môi trường có `libcap` utilities:

```bash
# In tập capability của một PID mà người dùng có quyền xem.
getpcaps <pid>

# Giải mã một mặt nạ mẫu (chỉ NET_BIND_SERVICE).
capsh --decode=0x0000000000000400

# Xem cách công cụ mô tả credentials/capabilities của chính shell hiện tại.
capsh --print
```

Có thể dùng `/proc/sys/kernel/cap_last_cap` (nếu có) để biết số index capability cao nhất được kernel hỗ trợ:

```bash
cat /proc/sys/kernel/cap_last_cap
```

**Đây không phải** capability lớn nhất đang được cấp cho tiến trình; nó chỉ liên quan tập capability mà kernel nhận biết.

### 8.2. Khi không có `capsh`

Bạn vẫn đọc được raw hex từ `/proc/<pid>/status`. Một cách giải thích thủ công:

- `CAP_CHOWN` có index 0 → mask `0x1`.
- `CAP_DAC_OVERRIDE` có index 1 → mask `0x2`.
- `CAP_NET_BIND_SERVICE` có index 10 → mask `0x400`.
- `CAP_NET_RAW` có index 13 → mask `0x2000`.
- `CAP_SYS_ADMIN` có index 21 → mask `0x200000`.

Ví dụ `0x2400` bằng `0x2000 + 0x400`, nên chứa hai bit `CAP_NET_RAW` và `CAP_NET_BIND_SERVICE`.

Trong kiểm chứng thực tế, nên dùng công cụ và định nghĩa capability của kernel tương thích; đừng tự xây bảng giải mã không được duy trì. Khi copy giá trị để giải mã, kiểm tra đúng cột trường mình muốn, ví dụ đừng vô tình dùng `CapBnd` thay `CapEff`.

### 8.3. Công cụ `capsh` cũng cần hiểu ngữ cảnh

`capsh --print` hiển thị trạng thái của tiến trình `capsh` đang chạy và một số thuộc tính liên quan, **không tự đọc toàn bộ cây tiến trình của ứng dụng**.

Để xem đúng một PID, ưu tiên `/proc/<pid>/status` hoặc `getpcaps <pid>` khi có quyền. Một số công cụ có thể không có trong image tối giản; không cần cài `libcap` vào image production chỉ để kiểm tra, có thể dùng môi trường thử nghiệm hoặc cơ chế quan sát do platform hỗ trợ.

## 9. Vì sao capabilities có thể thay đổi qua `execve`?

Một tiến trình có thể thực thi binary khác bằng `execve`. Kernel tính các tập capability sau exec dựa trên nhiều thành phần:

- Capabilities hiện tại của tiến trình.
- Inheritable, permitted, effective, bounding và ambient sets.
- **File capabilities** được gắn vào executable khi được hỗ trợ.
- Thuộc tính setuid/setgid và cách kernel xử lý chương trình có đặc quyền.
- Cờ `no_new_privs`, mount `nosuid`, user namespace và các chính sách bảo mật khác.

Do đó, **đo một tiến trình trước `execve` không đảm bảo tiến trình sau exec vẫn có tập quyền y hệt**.

### 9.1. Ba giai đoạn cần tách riêng

```mermaid
flowchart LR
    A["Image / binary<br/>owner, mode, file caps"]
    B["Runtime khởi chạy tiến trình<br/>UID/GID, capability sets, no_new_privs"]
    C["Tiến trình gọi execve<br/>kernel tính lại credentials"]
    D["Tiến trình mới<br/>CapInh/Prm/Eff/Bnd/Amb thực tế"]
    A --> B --> C --> D
```

Ví dụ: một tiến trình có `CapEff=0` vẫn có thể nhận một quyền cụ thể khi thực thi tệp mang file capability **nếu** các điều kiện kernel cho phép; ngược lại, `NoNewPrivs=1` có thể ngăn đường nhận thêm quyền đó qua exec.

### 9.2. Cẩn thận với chương trình setuid và file capabilities

Một tệp executable có setuid bit hoặc `security.capability` extended attribute có thể tác động quyền khi chạy. Khi review, cần biết:

- Image có executable có đặc quyền không?
- Mount có `nosuid` hoặc filesystem/LSM chặn cơ chế đó không?
- Bounding set có loại quyền nhạy cảm không?
- `NoNewPrivs` đã được đặt chưa?
- Quyền trên user namespace và file capability có tương thích không?

Nếu có `getcap` trên môi trường thử nghiệm:

```bash
# Chỉ kiểm tra metadata; thay bằng đường dẫn executable thực sự cần đánh giá.
getcap /usr/local/bin/my-application
```

Không chạy `setcap` hay thay mode/setuid trên host/production chỉ để tạo một ví dụ; đó là thao tác thay đổi quyền thật, không cần thiết cho mục tiêu kiểm chứng.

## 10. `NoNewPrivs`: xác minh một lớp chống tăng đặc quyền

Cờ `no_new_privs` của Linux khiến `execve` không trao thêm đặc quyền theo những cơ chế như setuid/setgid và file capabilities, theo quy tắc của kernel.

Đọc:

```bash
grep '^NoNewPrivs:' /proc/self/status
```

Diễn giải thường gặp:

| Kết quả | Ý nghĩa cơ bản |
|---|---|
| `NoNewPrivs: 0` | Tiến trình chưa bật cờ này |
| `NoNewPrivs: 1` | Cờ đã bật, ảnh hưởng đến việc nhận thêm đặc quyền qua exec |

Cờ này khi đã đặt không được tắt lại bởi tiến trình đó và con của nó theo cơ chế kernel tương ứng.

### 10.1. Kết nối với Docker

```bash
docker run --rm \
  --security-opt=no-new-privileges \
  alpine:3.20 \
  sh -c "grep '^NoNewPrivs:' /proc/self/status"
```

Lệnh không mount thiết bị hoặc tài nguyên host và chỉ đọc trạng thái tiến trình.

### 10.2. Kết nối với Kubernetes

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Kubernetes triển khai ý định này đối với tiến trình container qua cơ chế runtime trên Linux. Tuy nhiên, khi một container được cấp `privileged` hoặc `CAP_SYS_ADMIN`, không nên coi thuộc tính này bảo đảm chặn tăng đặc quyền theo mô hình mong muốn; cần tránh những cấu hình đó cho ứng dụng thông thường.

**Không đánh đồng:** `NoNewPrivs=1` không có nghĩa `CapEff=0`. Nó hạn đường **nhận thêm** đặc quyền trong những tình huống nhất định; quyền đã có vẫn cần được kiểm soát riêng.

## 11. Seccomp và LSM: kiểm tra quyền theo nhiều chiều

Capabilities trả lời **“tiến trình có quyền đặc biệt nào”**; seccomp và LSM (AppArmor/SELinux) giúp kiểm soát **“tiến trình được thực hiện syscall hoặc truy cập đối tượng nào”**.

### 11.1. Kiểm tra seccomp

```bash
grep -E '^(Seccomp|Seccomp_filters):' /proc/self/status
```

Diễn giải trạng thái `Seccomp` trên Linux:

- `0`: không bật seccomp cho tiến trình đó.
- `1`: strict mode.
- `2`: filter mode.

`Seccomp_filters` (nếu kernel cung cấp) cho biết số bộ lọc đang áp, không cho biết nội dung của từng rule.

**Không kết luận “an toàn” chỉ từ `Seccomp: 2`**: profile cụ thể, syscall cho phép và khả năng ứng dụng sử dụng các syscall đó mới quyết định hiệu quả giảm bề mặt tấn công.

### 11.2. Kiểm tra AppArmor/SELinux khi môi trường hỗ trợ

Trên một số hệ thống có thể xem nhãn/profile tiến trình qua:

```bash
cat /proc/self/attr/current
```

Ý nghĩa đầu ra phụ thuộc LSM đang bật và cách kernel/runtime trình bày. Một nhãn `unconfined` cho thấy trạng thái khác với việc có profile hạn chế; không được suy mọi distro đều dùng AppArmor hoặc SELinux.

Kubernetes có thể cấu hình seccomp và các cơ chế LSM phù hợp theo phiên bản/runtime, nhưng **giá trị manifest không thay thế quan sát chính sách thực thi**.

### 11.3. Một ví dụ về các lớp độc lập

Tiến trình có:

- UID 10001, `CapEff=0`.
- `NoNewPrivs=1`.
- Seccomp filter bật.
- Root filesystem chỉ đọc.
- Mount volume `/tmp` có quyền ghi.
- Token Kubernetes API được mount do cấu hình ứng dụng.

Tiến trình này vẫn có thể gọi Kubernetes API **nếu token được cấp và network/RBAC cho phép**. Vì thế việc “không có capability” **không** thay thế quyền workload identity hoặc bảo mật dữ liệu.

## 12. Kiểm chứng từ bốn nguồn: image, manifest, runtime, host

Để đưa một kết luận có thể kiểm toán, hãy nối dữ liệu từ các nguồn sau:

| Nguồn | Thông tin quan sát | Những gì chưa chứng minh |
|---|---|---|
| **Dockerfile/image config** | `USER` mặc định, entrypoint, file ownership, layers, digest | UID và capabilities thực tế nếu runtime override |
| **Docker run / Kubernetes Pod spec** | `--user`, `runAsUser`, `runAsNonRoot`, `capabilities`, `privileged`, seccomp, volumes | Tiến trình nào thực sự đang dùng quyền gì sau khởi chạy |
| **`/proc/<pid>` và runtime telemetry** | UID/GID, capability sets, userns mapping, `NoNewPrivs`, seccomp, PID và hành vi | Quyền API/DB/cloud và trạng thái host nếu không quan sát thêm |
| **Node/host, RBAC, IAM, storage** | Kernel/runtime, mount, policy, tài nguyên và quyền dịch vụ đích | Chương trình không có lỗ hổng nghiệp vụ hay image không có mã độc |

### 12.1. Nối artifact với tiến trình đang chạy

Một image đã quét CVE và ký theo digest vẫn có thể chạy với cấu hình Pod `privileged`; chữ ký image không bảo đảm process least privilege.

Ngược lại, một Pod non-root chưa chắc dùng image/nguồn đã được kiểm tra. Phải xác nhận **digest thực chạy** cùng cấu hình Pod/runtime và vulnerability inventory cho kernel/node.

### 12.2. Sự khác nhau giữa trạng thái mong muốn và quan sát

`runAsNonRoot: true` là một yêu cầu cấu hình quan trọng. Tuy nhiên báo cáo kiểm chứng nên nêu:

- Pod nào, container nào, image digest nào?
- Manifest nào được admission chấp nhận?
- Tiến trình ứng dụng có UID/GID nào trong runtime?
- Có user namespace remap không?
- Các tập capabilities có đúng baseline không?
- Có child processes hoặc sidecars có quyền khác không?

**Không ghi “verified” khi mới kiểm tra YAML trong Git.**

## 13. Thực hành Docker A: quan sát tiến trình mặc định

> **Môi trường:** máy thử nghiệm có Docker Engine/CLI do bạn được phép truy cập. Các ví dụ không dùng `--privileged`, không mount socket/host directory, không tạo file hay thay quyền trên host.

Chạy image Linux nhỏ có shell:

```bash
docker run --rm alpine:3.20 sh -c '
  echo "Identity:"
  id
  echo "Credential status:"
  grep -E "^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
  echo "UID mapping:"
  cat /proc/self/uid_map
  echo "GID mapping:"
  cat /proc/self/gid_map
'
```

### 13.1. Cần ghi lại điều gì?

- UID/GID của **shell trong container**.
- Các hex mask của năm tập capabilities.
- Giá trị `NoNewPrivs`, `Seccomp`.
- Dải UID/GID mapping.
- Cấu hình Docker Engine có áp dụng userns remap/rootless hay không nếu cần đánh giá.

Đây là baseline **của tiến trình shell kiểm tra**, không khẳng định mọi image hoặc ứng dụng trên node giống hệt.

### 13.2. Kết quả nào là “đúng”?

Không nên ghi cố định một chuỗi hex “mặc định Docker”, vì các tập capability và seccomp thay đổi theo engine/runtime/version, userns, policy, tùy chọn khởi chạy và nền tảng.

Hãy dùng **kết quả thật** làm dữ liệu quan sát, rồi so sánh với chính sách đã định. Với image demo có `sh`, tiến trình có thể khởi chạy dưới UID 0, nhưng điều này không chứng minh nó có quyền root toàn host.

## 14. Thực hành Docker B: non-root + drop ALL + no-new-privileges

Chạy cùng image với giới hạn rõ ràng:

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  alpine:3.20 sh -c '
    id
    grep -E "^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
    cat /proc/self/uid_map
    cat /proc/self/gid_map
  '
```

**Dự kiến theo cấu hình thông dụng:** UID/GID khác 0, các tập capability không có bit được cấp qua cấu hình đang dùng, `NoNewPrivs=1`. Cần **đọc kết quả thực tế**, vì runtime và policy có thể khác; nếu không khớp, đây là tín hiệu để điều tra.

### 14.1. Bảng so sánh cần tự điền

| Tiêu chí | Demo mặc định | Demo hardening | Kết luận có thể rút ra |
|---|---|---|---|
| Effective UID | … | … | `--user` thay đổi danh tính tiến trình |
| Effective GID | … | … | `--user` có thể chọn nhóm |
| `CapPrm` | … | … | Drop ALL giảm khả năng được cấp |
| `CapEff` | … | … | Quan sát quyền đặc biệt đang hiệu lực |
| `CapBnd` | … | … | Kiểm tra giới hạn capability sau exec |
| `CapAmb` | … | … | Có ambient capability không |
| `NoNewPrivs` | … | … | Kiểm tra cờ không tăng đặc quyền |
| `Seccomp` | … | … | Xác minh chế độ, không suy nội dung rule |
| `uid_map/gid_map` | … | … | `--user` không tự tạo user namespace |

### 14.2. Tại sao thêm `--read-only`?

Root filesystem chỉ đọc hạn khả năng sửa file trong filesystem gốc. Nhưng đây là **cơ chế tách biệt** khỏi UID/capabilities: một writable volume được cấp riêng vẫn có thể ghi; một ứng dụng cần ghi cache có thể cần `tmpfs`/volume có phạm vi phù hợp.

Nếu demo chỉ đọc dữ liệu như `/proc`, không cần mount vùng ghi. Không cấp toàn quyền ghi vào host để vượt lỗi permission.

### 14.3. Đây có phải bằng chứng container không thể bị khai thác?

Không. Một ứng dụng có lỗi RCE vẫn có thể bị chạy lệnh trong quyền non-root; nếu ứng dụng có DB credential, token cloud hoặc network egress phù hợp, tác nhân vẫn có thể dùng các quyền đó.

**Hardening Linux giảm hậu quả**, không thay thế secure coding, xác minh artifact, RBAC/IAM và incident response.

## 15. Thực hành Docker C: một capability được cấp có chủ đích

Để hiểu khác biệt giữa các tập capability, thử một cấu hình chỉ cấp capability `NET_BIND_SERVICE` cho demo. Không cần thực sự bind cổng thấp.

```bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt=no-new-privileges \
  alpine:3.20 sh -c '
    id
    grep -E "^(CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs):" /proc/self/status
  '
```

Giá trị `CapEff`/`CapPrm`/`CapBnd` có thể cho thấy bit `0x400` theo cấu hình và hành vi runtime. Nếu được cấp như kỳ vọng, bạn có thể giải mã bằng `capsh --decode=0x400` ở môi trường có công cụ này.

**Giải thích đúng:** một capability được cấp không đồng nghĩa chương trình đã dùng nó. Để biết chương trình có thực sự thực hiện thao tác nhạy cảm, cần telemetry/hệ thống ghi nhận hành vi phù hợp.

### 15.1. Có nên cấp `NET_BIND_SERVICE` để chạy cổng 80?

Không mặc định. Trên Linux, ý nghĩa cổng đặc quyền còn phụ thuộc cấu hình `net.ipv4.ip_unprivileged_port_start` của network namespace. Nhiều môi trường container cho phép bind cổng thấp theo cấu hình kernel mà không cần capability đó; triển khai theo cổng 8080 rồi ánh xạ qua Service/ingress cũng thường đơn giản hơn.

Chỉ thêm capability sau khi xác định **thực tế** cần nó và đã đánh giá lựa chọn ít quyền hơn.

### 15.2. Vì sao không dùng `CAP_SYS_ADMIN` để thử?

Đây là capability rất rộng, tăng nguy cơ và có thể thay đổi bề mặt tiếp xúc với kernel. Mục tiêu của bài là **đo và giải thích quyền**, không tăng đặc quyền để khám phá khả năng thao tác host.

## 16. Kiểm chứng tiến trình mục tiêu bằng `/proc/<pid>`

Trên Linux, một tài khoản có quyền quan sát tiến trình có thể đọc thông tin từ `/proc`:

```bash
# Thay PID bằng PID thực của ứng dụng trong namespace bạn đang quan sát.
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/<pid>/status

cat /proc/<pid>/uid_map
cat /proc/<pid>/gid_map
readlink /proc/<pid>/ns/user
readlink /proc/<pid>/ns/pid
```

Lưu ý:

- `/proc/<pid>/status` cung cấp thông tin có thể nhìn thấy theo quyền và namespace của nơi quan sát.
- `/proc/<pid>/uid_map` cho biết mapping của **user namespace chứa PID đó**.
- `readlink /proc/<pid>/ns/user` có thể cho biết định danh namespace ở dạng inode như `user:[...]` để so sánh tiến trình.
- Hai tiến trình có cùng user namespace không nhất thiết có UID/GID và capability giống nhau.
- Quyền đọc/quan sát `/proc` có thể bị giới hạn bởi mount options, user ID, LSM hoặc policy host; nếu bị từ chối, không vượt rào.

### 16.1. Vì sao PID 1 không luôn là ứng dụng?

`/proc/1/status` là PID 1 **trong PID namespace bạn đang quan sát**. Trong container, có thể là init wrapper hoặc shell entrypoint; ứng dụng nằm ở PID khác. Trong một Pod chia sẻ process namespace, cây process còn có thể chứa các container khác.

Muốn báo cáo đúng, hãy ghi **container ID, process name, PID và dòng command/executable** theo cách an toàn; không tự coi PID 1 luôn chứa code nhận request.

### 16.2. Kiểm chứng quyền cho một cây tiến trình

Với ứng dụng có master/worker model:

1. Xác định master và worker PIDs.
2. Đọc mỗi `/proc/<pid>/status` cần thiết.
3. So sánh `Uid/Gid/Groups` cùng năm `Cap*`.
4. Tìm tiến trình nào có quyền **cao hơn mức cần**.
5. Đối chiếu thời gian và thao tác `execve` hoặc đổi credential có chủ đích.

Đừng chỉ ghi “container non-root” nếu worker thực thi dữ liệu không tin cậy lại mang capability hoặc group khác ngoài chính sách.

## 17. Kubernetes: mẫu baseline để kiểm chứng

Dưới đây là Pod minh họa cho dịch vụ HTTP cổng 8080. Nó dùng non-root, không có capability bổ sung, không tự mount service account token và hạn filesystem.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-capabilities-demo
  namespace: demo-security
  labels:
    app: identity-capabilities-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Ví dụ; thay bằng digest thật của image đã xác minh.
      image: registry.example.com/demo/api@sha256:<verified-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

Manifest chỉ dùng cho học tập, **chưa triển khai nguyên xi**: namespace và image/digest là giá trị ví dụ, ứng dụng phải hỗ trợ UID/GID, đường ghi, readiness/liveness, storage và chính sách mạng phù hợp.

### 17.1. Ý định bảo mật được mã hóa ở đâu?

| Trường Kubernetes | Ý định | Bằng chứng runtime nên so sánh |
|---|---|---|
| `runAsUser: 10001` | Chọn UID tiến trình | `Uid` và `id` của đúng PID |
| `runAsGroup: 10001` | Chọn primary GID | `Gid` và supplementary groups |
| `runAsNonRoot: true` | Ngăn chạy UID root theo điều kiện kubelet | UID thực chạy, trạng thái Pod/Events |
| `capabilities.drop: ["ALL"]` | Bỏ capability bổ sung | `CapInh/Prm/Eff/Bnd/Amb` trong `/proc/<pid>/status` |
| `allowPrivilegeEscalation: false` | Hạn nhận thêm quyền qua exec | `NoNewPrivs` và cấu hình thực tế |
| `seccompProfile: RuntimeDefault` | Yêu cầu profile syscall mặc định runtime | `Seccomp` cùng profile/telemetry runtime khi có |
| `readOnlyRootFilesystem: true` | Hạn ghi root filesystem | Mount state, phép thử ghi an toàn trong lab |
| `automountServiceAccountToken: false` | Không tự mount token K8s API | Pod spec/volumes và cấu hình token thực tế |
| `resources` | Giới hạn/đặt yêu cầu tài nguyên | Trạng thái cgroup/resource và monitoring |

### 17.2. Kết hợp Pod và container securityContext

Một số trường có thể được thiết lập tại Pod hoặc từng container và có quy tắc kế thừa/ghi đè tương ứng. Khi Pod có nhiều containers, cần kiểm tra **từng container**, kể cả init containers, thay vì chỉ nhìn securityContext cấp Pod.

### 17.3. Admission policy không thay thế quan sát

Pod Security Standards/Pod Security Admission có thể chặn cấu hình như privileged hoặc yêu cầu giới hạn tương ứng tùy policy của namespace. Tuy vậy:

- Policy chỉ kiểm tra đối tượng trong phạm vi nó được thiết kế để áp dụng.
- Hệ thống có thể có admission mutations hoặc exception cho workload hệ thống.
- Các phiên bản runtime và kernel có khác biệt về triển khai.
- Quyền của ứng dụng ở DB/Kubernetes/cloud còn cần kiểm soát riêng.

Do đó, kết quả “Pod đã được admission chấp nhận” **không đồng nghĩa** mọi tiến trình runtime chắc chắn không có capability nhạy cảm.

## 18. Quy trình kiểm chứng Pod bằng lệnh chỉ đọc

Với cluster **mà bạn được cấp quyền xem**, trước tiên xác định đúng Pod/container/node.

```bash
kubectl get pods -n demo-security -o wide

kubectl get pod identity-capabilities-demo \
  -n demo-security -o yaml

kubectl describe pod identity-capabilities-demo \
  -n demo-security
```

Đọc các trường:

- Image spec và `status.containerStatuses[].imageID` nếu được báo cáo.
- `securityContext` của Pod, containers và initContainers.
- `serviceAccountName`, token automount và volumes.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`.
- Node, container ID, restart count, trạng thái admission/runtime.

### 18.1. Khi được phép exec và image có shell

```bash
kubectl exec -n demo-security \
  identity-capabilities-demo -c api -- sh -c '
  echo "Shell identity:"
  id
  grep -E "^(Name|Pid|PPid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):" /proc/self/status
  echo "User namespace mapping:"
  cat /proc/self/uid_map
  cat /proc/self/gid_map
'
```

**Bằng chứng quan trọng:** Đây là kết quả của **shell mà `kubectl exec` khởi tạo**. Để kết luận về ứng dụng, cần xác định PID ứng dụng và đọc `/proc/<PID>/status` tương ứng trong namespace.

### 18.2. Image tối giản không có shell thì sao?

Không cài shell vào image production chỉ để có lệnh kiểm tra. Thay vào đó cân nhắc:

- Runtime/host telemetry, process inventory từ nền tảng quan sát.
- Công cụ debug đã được tổ chức phê duyệt và quyền phù hợp.
- Môi trường staging có build debug tương đương để kiểm chứng logic.
- Sử dụng cơ chế ephemeral debug container khi chính sách cho phép, nhưng **không tự giả định debug container có cùng UID/capabilities/namespace với tiến trình mục tiêu**.

### 18.3. Khi thiếu quyền `pods/exec`

Không yêu cầu admin chỉ để hoàn thành bài học. Quyền `pods/exec` là quyền nhạy cảm trong RBAC và có thể bị tổ chức giới hạn. Có thể review manifest, events, metrics, logs đã được phân quyền và đề xuất nhóm platform thu bằng chứng runtime theo quy trình.

### 18.4. Đừng đọc Secret để chứng minh UID

Cần kiểm chứng UID/capabilities, không cần in token, env chứa mật khẩu hoặc nội dung secret lên terminal. Thu thập bằng chứng đủ để kiểm tra chính sách, không tạo thêm rủi ro lộ credential.

## 19. Đọc container process và host process: tránh suy sai phạm vi quyền

Khi quan sát một container từ host Linux, có thể thấy một PID khác với PID trong container. Ngoài ra, user namespace mapping có thể khiến các con số UID/GID nhìn thấy từ host và trong container khác nhau.

```mermaid
flowchart LR
    POD["Ứng dụng trong container<br/>PID 1, UID 0 trong namespace con"]
    PARENT["Host quan sát tiến trình<br/>PID 34821, UID ánh xạ 100000"]
    MAP["uid_map:<br/>0 100000 65536"]
    POD --> MAP --> PARENT
```

Các giá trị trên chỉ minh họa.

### 19.1. Bốn câu hỏi cần trả lời

1. **Đang quan sát PID nào?** Container PID và host PID có tương ứng cùng tiến trình không?
2. **Đang nhìn UID/GID trong user namespace nào?** Có mapping không?
3. **Các capability là của tiến trình nào?** Shell test, wrapper hay worker nhận request?
4. **Tài nguyên đích thuộc namespace nào?** Capability hiệu lực không tự mở quyền trên mọi network/host object.

### 19.2. Trong VM hoặc Docker Desktop

Nếu Linux containers chạy trên Linux VM của Docker Desktop hoặc một Kubernetes VM node, “host” của container là Linux guest đó. Không thể suy rằng `/proc` trong container trực tiếp mô tả kernel hoặc UID của hệ điều hành desktop macOS/Windows.

### 19.3. Không nhầm user namespace với Kubernetes namespace

Namespace Kubernetes là phạm vi tài nguyên API, RBAC và một số policy; Linux user namespace là ánh xạ danh tính do kernel quản lý. Hai Pod ở các Kubernetes namespaces khác nhau vẫn có thể dùng cùng kernel node.

## 20. Những dấu hiệu kiểm chứng thất bại

### 20.1. `CapEff` bằng 0 nhưng ứng dụng vẫn có quyền nhạy cảm

Điều này **không nhất thiết mâu thuẫn**, vì:

- Ứng dụng có thể sử dụng credential/role của DB, cloud hoặc Kubernetes API.
- File permissions/ACL có thể cấp quyền đọc dữ liệu dù không có capability.
- Một dịch vụ khác có thể thực hiện thao tác theo request hợp lệ của ứng dụng.
- Tiến trình khác trong Pod/container có thể có capability cao hơn.
- Capabilities có thể thay đổi qua vòng đời, cần thời điểm và PID đúng.

### 20.2. UID non-root nhưng `CapEff` khác 0

Điều này **có thể hợp lệ về kỹ thuật**; một tiến trình non-root có thể được cấp capability cụ thể qua runtime/ambient/file capability hoặc những cơ chế phù hợp.

Hỏi: capability nào, do đâu được cấp, có cần cho chức năng không, có nằm trong danh sách ngoại lệ đã phê duyệt không?

### 20.3. `CapBnd` lớn hơn `CapEff`

Bounding set là giới hạn cho các cơ chế nhận quyền trong tương lai, không phải quyền đang hiệu lực. Chênh lệch này là điều có thể xảy ra; cần xác định policy có yêu cầu bounding set hẹp hơn không.

### 20.4. `CapEff` bằng 0 nhưng `CapPrm` khác 0

Một capability không đang hiệu lực có thể vẫn được phép kích hoạt lại bằng những cơ chế thích hợp. Cần kiểm tra tại sao permitted set không về 0 nếu baseline yêu cầu **không có capability nào**.

### 20.5. `NoNewPrivs=0` dù manifest có `allowPrivilegeEscalation: false`

Cần xác định bạn có đọc đúng tiến trình/container hay không, manifest đã được runtime áp dụng như kỳ vọng chưa, và có ngoại lệ như privileged/`CAP_SYS_ADMIN` hay không. Nếu trạng thái trái baseline, ghi nhận bằng chứng và mở issue cho platform thay vì tự sửa node.

### 20.6. `uid_map` hiển thị dải rộng bắt đầu từ 0

Điều này có thể cho thấy tiến trình đang ở initial user namespace hoặc mapping không tách danh tính theo kỳ vọng; cần xác định cấu trúc namespace thật và parent mapping, không kết luận chỉ từ một dòng nếu môi trường có nested namespaces.

## 21. Quy trình chẩn đoán khi gặp sai lệch

```mermaid
flowchart TB
    START["Phát hiện sai lệch UID/Cap/NoNewPrivs"]
    PID["Xác định đúng Pod, container, PID và thời điểm"]
    IMAGE["Đối chiếu image digest và lệnh khởi chạy"]
    CFG["Đọc Pod/container securityContext và admission"]
    PROC["Đọc /proc/PID/status, uid_map, gid_map"]
    NS["Kiểm tra namespaces, mounts, runtime/node"]
    DEC{"Có sai lệch thực tế hoặc quyền vượt nhu cầu?"}
    NO["Ghi bằng chứng, giải thích chênh lệch quan sát"]
    YES["Giảm quyền trong image/manifest/runtime; kiểm thử"]
    VERIFY["Xác minh lại đúng PID sau rollout"]
    START --> PID --> IMAGE --> CFG --> PROC --> NS --> DEC
    DEC -->|"Chưa xác nhận"| NO
    DEC -->|"Có"| YES --> VERIFY
```

**Nguyên tắc xử lý:** không chỉ sửa command test để “khớp số”; cần xác định liệu ứng dụng có đang nhận quyền quá mức hay việc quan sát đã nhầm tiến trình/namespace.

### 21.1. Ưu tiên điều tra trong thực tế

- Quyền có thể tác động node: privileged, host namespace, hostPath/socket, capability rộng.
- Quyền có thể tiếp cận credential: file/volume, service account token, cloud identity, DB credential.
- Quyền có thể ảnh hưởng các dịch vụ khác: network, RBAC/IAM/DB grants.
- Sai lệch giữa manifest đã được review và Pod/runtime.
- Mức phơi bày ứng dụng: Internet-facing, upload parser, code không đáng tin.

Một `CapEff` khác baseline ở workload nhận mã không tin cậy có thể cần ưu tiên hơn lỗi ghi log trong job nội bộ ít nhạy cảm; quyết định phải dựa trên threat model.

## 22. Ma trận “cấu hình → kiểm chứng → giảm rủi ro”

| Mục tiêu | Cấu hình thường dùng | Nơi kiểm chứng | Biện pháp bổ sung |
|---|---|---|---|
| Chạy non-root | Dockerfile `USER`, Docker `--user`, K8s `runAsUser`/`runAsNonRoot` | `Uid` của PID ứng dụng | File ownership/ACL đúng, không dùng host volume rộng |
| Giảm Linux capabilities | `--cap-drop ALL`, `capabilities.drop: ["ALL"]` | `CapInh/Prm/Eff/Bnd/Amb` | Không cấp privileged, hạn file capabilities |
| Chặn tăng quyền qua exec | `no-new-privileges`, `allowPrivilegeEscalation: false` | `NoNewPrivs` | Drop capabilities, tránh setuid binary |
| Giảm syscall interface | Seccomp `RuntimeDefault`/profile riêng | `Seccomp`, runtime policy | Cập nhật kernel/runtime, đánh giá syscall thật |
| Hạn truy cập filesystem | Read-only rootfs, volume tối thiểu | Mount state, quyền file, PID credential | SELinux/AppArmor, userns remap khi phù hợp |
| Giảm host identity overlap | User namespace/rootless phù hợp | `uid_map/gid_map` và runtime config | Kiểm tra mounts, subordinate IDs, storage |
| Hạn quyền Kubernetes API | Tắt automount nếu không cần, RBAC hẹp | Pod spec, RoleBindings, API audit | Token audience/lifetime, admission |
| Hạn di chuyển ngang | NetworkPolicy, service identity, DB ACL | CNI enforcement, network/DB audit | TLS/mTLS, workload identity least privilege |
| Tin cậy artifact | Digest, SBOM, quét lỗ hổng, provenance | Image ID/digest, CI/registry records | Admission policy, registry IAM |
| Phát hiện sai lệch runtime | Telemetry và policy reports | Pod/container UID, Cap*, events | Quy trình incident response có owner |

## 23. Quan hệ với user namespace, file ownership và group

Một lỗi phổ biến là ứng dụng chạy UID 10001 nhưng không ghi được vào volume. Người vận hành nghĩ thiếu capability nên đề nghị thêm `CAP_DAC_OVERRIDE`. Thực tế có thể chỉ là **owner/GID không khớp**.

Ví dụ:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536

Trong container:
uid=10001 gid=10001

Tương ứng ở namespace cha trực tiếp:
uid=110001 gid=210001
```

Nếu volume do UID 10001/GID 10001 ở host sở hữu, mode `0700`, tiến trình có danh tính ánh xạ trên có thể không ghi được.

### 23.1. Cách sửa phù hợp

- Xác định đường dẫn thực sự cần ghi.
- Tính mapping và kiểm tra owner/mode/ACL.
- Dùng volume phù hợp với quyền của workload, điều chỉnh có phạm vi hoặc cơ chế idmapped mount khi nền tảng hỗ trợ.
- Không mặc định `chmod 777` hoặc bật `privileged`.
- Tránh thêm `CAP_DAC_OVERRIDE` chỉ để che một lỗi ownership đáng ra có thể sửa được.

### 23.2. Supplementary groups và `fsGroup`

Trong Kubernetes, `runAsGroup` chỉ định primary GID, còn `fsGroup` liên quan truy cập một số volumes theo cơ chế Kubernetes/storage. Nhóm bổ sung có thể ảnh hưởng quyền đọc/ghi.

Kiểm tra `Groups` và `id -G`, sau đó đối chiếu group owner, ACL và volume behavior. Không suy từ `runAsUser` rằng group permissions đã đúng.

### 23.3. Quyền OS không quyết định quyền dịch vụ đích

UID 110001 ở host chưa nói gì về quyền Kubernetes service account hoặc cloud identity trong Pod. Nếu tiến trình có token hợp lệ và dịch vụ đích chấp nhận với RBAC/IAM rộng, quyền dịch vụ có thể là đường rủi ro chủ yếu ngay cả khi `CapEff=0`.

## 24. Khi nào nên cho một capability ngoại lệ?

Một số workload hệ thống (monitoring, networking, storage) có thể cần capability không phù hợp với ứng dụng web/batch thông thường. Ngoại lệ cần có **lý do kỹ thuật và kiểm chứng**.

### 24.1. Hồ sơ ngoại lệ tối thiểu

```text
Workload: node-network-observer
Owner: platform-observability
Capability đề xuất: CAP_NET_ADMIN
Chức năng cần thiết: thao tác mạng đã được mô tả rõ
Môi trường: node pool hoặc namespace được phân tách
Lựa chọn ít quyền hơn đã thử: ...
Phạm vi tài nguyên: ...
Seccomp/LSM/mount policy: ...
Thời hạn ngoại lệ: ...
Dữ liệu runtime dùng để xác minh: CapEff/CapPrm/CapBnd,
                                 process events và audit
Quy trình thu hồi: ...
```

Mẫu trên chỉ minh họa: không có lý do để tự cấp `CAP_NET_ADMIN` cho workload nếu chức năng không yêu cầu.

### 24.2. Khi nào từ chối ngoại lệ?

- Không chỉ ra được syscall/chức năng cụ thể cần capability.
- Yêu cầu `CAP_SYS_ADMIN` chỉ vì một lỗi permission của ứng dụng.
- Cần mount socket runtime root hoặc toàn bộ host filesystem để “dễ debug”.
- Không có owner chịu trách nhiệm, thời hạn, kiểm thử hoặc khả năng giám sát.
- Có phương án chạy non-root, cổng không đặc quyền, service API hoặc collector chuyên dụng ít quyền hơn.

### 24.3. Dùng `capabilities.add` đúng cách

Ví dụ **chỉ khi đã chứng minh nhu cầu** một capability cụ thể:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Sau triển khai, đọc `CapInh/Prm/Eff/Bnd/Amb` của **tiến trình ứng dụng** và xác minh rằng chỉ quyền dự kiến có hiệu lực; kết quả còn phụ thuộc user ID, runtime và những cơ chế thực thi khác.

## 25. Giám sát runtime: kiểm chứng liên tục thay vì chụp một lần

Trạng thái tại thời điểm deploy có thể không đại diện cho cả vòng đời. Một số ứng dụng đổi UID/capabilities sau khi khởi chạy, tạo child processes hoặc thực thi chương trình khác.

### 25.1. Dữ liệu nên được liên kết

- Cluster/namespace/Pod UID/container ID/node.
- Image digest và revision.
- PID/PPID và process name (không log dữ liệu nhạy cảm).
- Real/effective/fs UID/GID và supplementary groups.
- User namespace ID/mapping khi cần.
- `CapPrm/CapEff/CapBnd/CapAmb` và thời điểm quan sát.
- Seccomp/no-new-privileges/LSM profile.
- Truy cập hostPath, runtime socket, device, Kubernetes API và network bất thường.

### 25.2. Tín hiệu đáng chú ý

| Sự kiện | Vì sao cần xem | Cách xác minh |
|---|---|---|
| API worker chuyển từ non-root sang UID 0 | Sai khác baseline hoặc hành vi đáng ngờ | So sánh PID, image, exec, policy và user namespace |
| `CapEff` có capability mới không dự kiến | Tăng khả năng thao tác đặc quyền | Xác định bit, tiến trình, thời điểm và đường nhận |
| Pod chạy privileged hoặc có hostPath mới | Rủi ro ảnh hưởng node | Kubernetes audit, Pod diff, admission logs |
| Exec process không nằm trong image behavior | Có thể là debug hoặc dấu hiệu khai thác | Process tree, release change, user action |
| Process gọi thao tác đặc quyền bị từ chối | Có thể là application misconfiguration hoặc nỗ lực tấn công | Seccomp/LSM audit và ứng dụng log |
| Service account gọi API bất thường | Credential risk độc lập Linux UID | RBAC, API audit và network telemetry |
| Node có cảnh báo kernel/runtime | Tăng mức rủi ro vượt container | Node inventory, CVE status, các Pod cùng node |

Không nên đặt quy tắc “UID 0 = tấn công” cho mọi Pod, bởi một số system workloads có thể có quyền được phê duyệt. Điều quan trọng là **sai lệch khỏi policy cụ thể và hành vi bất thường**.

## 26. Phân tích sự cố: tiến trình chạy quyền cao hơn dự kiến

Giả sử cảnh báo cho biết `billing-api` có worker process mang `CapEff` chứa `CAP_NET_RAW`, trong khi manifest tổ chức yêu cầu drop ALL.

### Bước 1 — Xác minh sự kiện

- Xác nhận Pod UID, container ID, node, PID và timestamp.
- Đọc `/proc/<pid>/status` cho **đúng worker process**.
- Kiểm tra `CapEff` và các tập khác; dùng công cụ decode để xác nhận bit, không suy từ log tóm tắt.

### Bước 2 — Đối chiếu cấu hình

- Manifest Pod thực tế có `capabilities.drop: ["ALL"]` ở container tương ứng?
- Image digest, entrypoint và runtime có thay đổi không?
- Có quyền `capabilities.add`, privileged, file capabilities hoặc ngoại lệ được chấp thuận không?
- User namespace và scope quyền là gì?
- Có process khác trong container mang quyền tương tự không?

### Bước 3 — Đánh giá hành vi đã xảy ra

- Có process/network syscall liên quan capability đó không?
- Có outbound traffic, container exec hoặc truy cập tài nguyên không bình thường?
- Có token/secret/cloud identity liên quan?
- Kernel/runtime/node có dấu hiệu lỗi hoặc bị tác động không?

**Một capability tồn tại không chứng minh nó đã bị dùng để tấn công.** Cần bằng chứng hành vi và điều kiện khai thác.

### Bước 4 — Giảm rủi ro và bảo toàn bằng chứng

- Lưu trạng thái Pod, image digest, process metadata, runtime telemetry và API audit theo runbook.
- Nếu nguy cơ đang diễn ra, áp cách ly phù hợp mà vẫn cân nhắc bằng chứng và tính sẵn sàng.
- Hạn đặc quyền từ nguyên nhân gốc: manifest, image, runtime/admission hoặc code.
- Nếu có dấu hiệu host compromise, mở rộng đánh giá sang node và workload cùng node.
- Thu hồi/rotate credential nếu có dấu hiệu bị tiếp cận.

### Bước 5 — Khôi phục, kiểm chứng và hậu kiểm

- Rebuild/triển khai artifact đáng tin với policy phù hợp.
- Kiểm chứng `Uid/Gid`, năm `Cap*`, `NoNewPrivs` và seccomp trên PID ứng dụng sau rollout.
- Kiểm tra logs/telemetry sau thay đổi.
- Cập nhật policy as code, regression tests, exception records và hướng dẫn vận hành.

## 27. Bài tập tình huống có đáp án định hướng

### Tình huống A — UID không phải root, nhưng có `CapEff=0x400`

Một process có effective UID 10001, `CapEff=0000000000000400`. Một người nói “không phải root nên chắc chắn không có capability”.

**Phân tích:** Sai. Mask `0x400` là `CAP_NET_BIND_SERVICE`, cho thấy capability đang effective trong ngữ cảnh liên quan. Cần kiểm tra vì sao được cấp, có cần thiết không và namespace/resource áp dụng.

### Tình huống B — `CapEff=0` nhưng `CapBnd` có nhiều bit

Một Pod được xem là non-root và hiện không có effective capability, nhưng bounding set chứa nhiều bit.

**Phân tích:** Không đồng nghĩa quyền đó đang hiệu lực. Tuy vậy, cần kiểm tra cả `CapPrm/CapInh/CapAmb`, file capabilities và `NoNewPrivs` nếu chính sách yêu cầu không có cơ hội tăng quyền qua `execve`. Không dùng mỗi `CapEff` để kết luận “không thể nhận thêm capability”.

### Tình huống C — Hai lệnh cho kết quả khác nhau

Trong container, `kubectl exec ... -- sh` cho `CapEff` khác so với process ứng dụng đã chạy lâu.

**Phân tích:** Hai lệnh quan sát **hai PID khác nhau**. Runtime có thể tạo exec process với credential khác, hoặc ứng dụng đã chủ động giảm capabilities sau khởi động. Đọc PID ứng dụng và ghi nguồn/thời điểm; không suy app sai policy chỉ từ shell.

### Tình huống D — UID 0 trong user namespace

Một process có UID 0 và `uid_map: 0 100000 65536`. Nhóm triển khai kết luận “đây là host root”.

**Phân tích:** Nếu parent là initial user namespace, UID 0 bên trong tương ứng UID 100000 ở host. Cần xem scope capabilities, mounts và kernel. Chưa thể kết luận host root toàn quyền.

### Tình huống E — Rootfs read-only nhưng ứng dụng vẫn tạo file

Manifest đặt `readOnlyRootFilesystem: true` nhưng ứng dụng ghi được vào `/tmp`.

**Phân tích:** Có thể `/tmp` là writable volume hoặc tmpfs. Rootfs read-only không có nghĩa mọi mounted path đều chỉ đọc. Kiểm tra `volumeMounts` và mount state trước khi kết luận policy không hoạt động.

### Tình huống F — Kubernetes service account có quyền rộng

Tiến trình chạy UID 65532, `CapEff=0` và `NoNewPrivs=1`, nhưng được mount bearer token cho service account có quyền đọc Secrets.

**Phân tích:** Hạn quyền Linux không kiểm soát trực tiếp quyền Kubernetes API. Cần thu hẹp RBAC, không mount token nếu không cần, giới hạn network và theo dõi API audit; đồng thời bảo vệ ứng dụng khỏi RCE.

### Tình huống G — Có `Seccomp: 2` nên không cần vá kernel?

**Phân tích:** Sai. Seccomp filter giúp hạn một số syscall, không chứng minh profile chặn mọi đường khai thác hay kernel không có lỗ hổng. Vẫn cần bản vá, giảm capabilities, user namespace và kiểm soát runtime.

### Tình huống H — Cần root để bind HTTP 80?

**Phân tích:** Không được khẳng định ngay. Xác định `ip_unprivileged_port_start`, network namespace và cách ingress/Service có thể chuyển lưu lượng tới cổng 8080. Chỉ cấp `CAP_NET_BIND_SERVICE` nếu nhu cầu thật đã được kiểm chứng.

## 28. Bài tự kiểm tra tính toán bitmask

### Câu 1. CapEff chỉ chứa `0x1`

**Hỏi:** Capability nào đang effective theo bit index Linux?

**Đáp án:** `CAP_CHOWN` (bit 0). Nhưng quyền thao tác trên file còn phụ thuộc namespace, mount và các cơ chế liên quan.

### Câu 2. CapEff là `0x2400`

**Hỏi:** Những bit nào có mặt?

**Đáp án:** `0x2000` + `0x400`: `CAP_NET_RAW` và `CAP_NET_BIND_SERVICE`. Không tự suy rằng tiến trình đang mở raw socket hoặc bind cổng thấp.

### Câu 3. CapEff và CapPrm đều bằng 0; CapBnd bằng `0x400`

**Hỏi:** Tiến trình đang có `CAP_NET_BIND_SERVICE` hiệu lực không?

**Đáp án:** Không, theo `CapEff` tại thời điểm quan sát. Bounding có bit đó chỉ nói nó không bị loại khỏi giới hạn liên quan; muốn biết có thể nhận qua exec hay không phải kiểm tra file capabilities, NoNewPrivs và quy tắc khác.

### Câu 4. `NoNewPrivs: 1` và `CapEff=0x400`

**Hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. `NoNewPrivs` ngăn một số đường tăng thêm đặc quyền qua exec; capability đã nằm trong effective set vẫn có thể tồn tại.

### Câu 5. `CapAmb=0x400`

**Hỏi:** Có thể bỏ qua chỉ vì ứng dụng là UID 10001?

**Đáp án:** Không. Ambient capabilities có vai trò duy trì quyền qua một số lần exec, cần xem các sets liên quan và nguồn cấp.

### Câu 6. UID 10001 trong container, mapping `0 100000 65536`

**Hỏi:** UID tương ứng ở namespace cha là bao nhiêu?

**Đáp án:** \(100000+10001=110001\). Nếu namespace cha không phải initial namespace, chưa thể khẳng định đó là UID cuối cùng của host.

### Câu 7. Manifest có drop ALL nhưng `CapEff` của một Pod khác xuất hiện bit

**Hỏi:** Kết luận nào hợp lý?

**Đáp án:** Kiểm tra **đúng Pod/container/PID**, trạng thái chạy, init/sidecar, manifest thực tế, runtime và exception. Không lấy dữ liệu Pod khác để phủ nhận cấu hình Pod đang đánh giá.

## 29. Checklist nghiệm thu cho một workload

Để hoàn thành một bản review, nên có bằng chứng cho những mục sau:

### Đúng danh tính và tiến trình

- [ ] Xác định đúng cluster/namespace/Pod UID/container ID/node hoặc container Docker.
- [ ] Xác định PID và process thực sự nhận request/chạy code quan trọng.
- [ ] Đọc `Uid/Gid/Groups`, kể cả filesystem ID và supplementary groups.
- [ ] Đọc `uid_map/gid_map`, xác định user namespace/parent phù hợp.
- [ ] Không nhầm kết quả shell `kubectl exec` với tiến trình ứng dụng.

### Đúng capability và chính sách

- [ ] Ghi nhận đủ `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb`.
- [ ] Giải mã các bit khác 0 bằng công cụ hoặc phép tính kiểm chứng được.
- [ ] Kiểm tra `NoNewPrivs` và cấu hình chặn privilege escalation.
- [ ] Kiểm tra seccomp và profile LSM nếu môi trường hỗ trợ.
- [ ] Không có privileged/host socket/hostPath/capability mạnh ngoài ngoại lệ.
- [ ] Nếu có file capabilities/setuid binary, đánh giá khả năng nhận quyền qua `execve`.
- [ ] So sánh trạng thái chạy với baseline của **đúng container**, không chỉ cấp Pod.

### Đúng vòng đời DevSecOps

- [ ] Image digest đang chạy khớp artifact đã review, có scan/SBOM/provenance theo chính sách.
- [ ] Runtime/kernel/node được bảo trì bản vá.
- [ ] Secrets, service account, RBAC, cloud/DB IAM và network được review riêng.
- [ ] Có kênh thu process/credential telemetry và audit đủ để điều tra sai lệch.
- [ ] Ngoại lệ quyền có owner, lý do, phạm vi, hạn dùng và cách thu hồi.
- [ ] Có thử nghiệm ứng dụng chạy non-root/drop capabilities không làm hỏng chức năng.
- [ ] Có bằng chứng sau rollout để xác nhận cấu hình **đã được thực thi**.

## 30. Thuật ngữ cần nắm

- **Credential (của tiến trình):** tập thuộc tính danh tính/quyền kernel dùng để quyết định truy cập.
- **Real UID/GID:** danh tính thực trong credential của tiến trình.
- **Effective UID/GID:** danh tính hiệu lực dùng cho nhiều phép kiểm tra quyền.
- **Saved set-ID:** danh tính lưu phục vụ một số chuyển đổi danh tính hợp lệ.
- **fsuid/fsgid:** danh tính filesystem được dùng trong nhiều kiểm tra quyền file.
- **Supplementary groups:** các nhóm bổ sung có thể ảnh hưởng quyền truy cập.
- **User namespace:** không gian định danh Linux riêng về UID/GID và phạm vi một phần đặc quyền.
- **`uid_map`/`gid_map`:** bản đồ ánh xạ ID giữa namespace con và cha.
- **Linux capability:** quyền đặc biệt được kernel tách khỏi khối đặc quyền root truyền thống.
- **`CapInh`:** inheritable capabilities set.
- **`CapPrm`:** permitted capabilities set.
- **`CapEff`:** effective capabilities set.
- **`CapBnd`:** bounding capabilities set.
- **`CapAmb`:** ambient capabilities set.
- **`execve`:** system call thực thi chương trình mới, có thể kích hoạt tính toán lại credential.
- **File capabilities:** metadata `security.capability` gắn với executable theo hỗ trợ của filesystem/kernel.
- **`no_new_privs`:** cờ ngăn chương trình nhận thêm đặc quyền theo các cơ chế tương ứng qua exec.
- **Seccomp:** cơ chế hạn syscall tiến trình được sử dụng.
- **LSM:** Linux Security Module; hạ tầng cho các chính sách như AppArmor hoặc SELinux.
- **Privilege escalation:** tăng quyền của tiến trình/chủ thể vượt mức trước đó.
- **Least privilege:** chỉ cấp đúng quyền cần để thực hiện chức năng.
- **Runtime drift:** sai lệch giữa trạng thái thực chạy và cấu hình/baseline đã định.
- **Blast radius:** phạm vi hệ thống/dữ liệu có thể bị ảnh hưởng khi xảy ra sự cố.

## 31. Tổng kết: một bản kiểm chứng đáng tin gồm gì?

Bảo mật Linux không thể rút gọn thành câu “ứng dụng có chạy root không?”. Một bản kiểm chứng đáng tin cần nối **người dùng/nhóm**, **user namespace mapping**, **cả năm tập capability**, **điều kiện thay đổi đặc quyền qua exec**, **seccomp/LSM** và **những tài nguyên mà tiến trình có thể tiếp cận**.

Hãy nhớ chuỗi câu hỏi:

1. **Đúng tiến trình chưa?** PID, container, Pod UID, image digest và thời điểm?
2. **Tiến trình là ai?** Real/effective/saved/fs UID/GID, supplementary groups, mapping?
3. **Nó có những đặc quyền Linux nào?** CapInh, CapPrm, CapEff, CapBnd, CapAmb?
4. **Quyền có thể thay đổi không?** NoNewPrivs, file capabilities, setuid, exec?
5. **Những lớp khác đang bảo vệ ra sao?** Seccomp, MAC, mount, runtime/node patch?
6. **Rủi ro ngoài Linux là gì?** Secrets, RBAC, workload identity, registry/CI, cloud/DB permissions và network?

**Kết luận cốt lõi:** **Image và manifest thể hiện ý định; `/proc` và runtime telemetry cho biết tiến trình đang thực thi với quyền gì.** Khi hiểu hai lớp bằng chứng này cùng ranh giới tài nguyên đích, đội DevSecOps có thể chứng minh nguyên tắc least privilege đã được áp dụng, phát hiện sai lệch và phản ứng sự cố có căn cứ — từ build image, phân phối artifact đến vận hành workload trong container và Kubernetes.

