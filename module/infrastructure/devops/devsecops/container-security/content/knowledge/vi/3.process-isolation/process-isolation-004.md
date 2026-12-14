# User namespace và ánh xạ UID, GID

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container theo vòng đời từ thiết kế image, build, quét lỗ hổng và SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Kubernetes, giám sát runtime đến ứng phó sự cố.  
> **Chương:** Cách ly tiến trình.  
> **Trọng tâm:** Cơ chế Linux user namespace, cách ánh xạ UID/GID giữa các không gian danh tính, giới hạn của “root trong container” và cách vận dụng khi triển khai container có đặc quyền tối thiểu.

## 1. Bài toán: cùng là UID 0 nhưng có phải cùng quyền root?

Giả sử bạn chạy ứng dụng trong container rồi thực hiện lệnh:

```bash
id
```

Kết quả hiển thị `uid=0(root) gid=0(root)`. Điều đó có nghĩa tiến trình được xem là root **trong ngữ cảnh danh tính của nó**, nhưng **chưa đủ** để kết luận nó có UID 0 hoặc toàn quyền trên hệ điều hành host.

Trong một cấu hình có **user namespace**, UID 0 bên trong có thể được ánh xạ thành một UID không đặc quyền ở namespace cha, chẳng hạn UID 100000. Một tiến trình có thể trông như root với chương trình bên trong container, trong khi kernel kiểm tra quyền truy cập tài nguyên host theo UID tương ứng ở bên ngoài và theo những quy tắc khác có liên quan.

Ngược lại, một container chạy dưới UID 1000 mà **không** sử dụng user namespace cũng thường có UID 1000 trong không gian danh tính host. Đây là hai cách kiểm soát khác nhau:

- **Chạy non-root:** chọn UID/GID không phải root làm danh tính tiến trình trong container.
- **Dùng user namespace:** tạo ranh giới giữa danh tính bên trong và bên ngoài bằng ánh xạ UID/GID, có thể cho phép UID 0 bên trong tương ứng với UID không phải root ở namespace cha.

Để bảo vệ workload DevSecOps, phải hiểu rõ cả hai cơ chế; không thể nhìn mỗi kết quả của `id` rồi kết luận container đã hoặc chưa được cô lập an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích user namespace là gì, khác gì với PID, mount và network namespace.
2. Đọc và tính được ánh xạ trong `/proc/<pid>/uid_map` và `gid_map`.
3. Phân biệt UID/GID thực, hiệu lực, danh tính nhìn thấy trong namespace và quyền trên filesystem.
4. Giải thích vì sao UID 0 trong user namespace không tự trở thành root ở initial user namespace của host.
5. Nhận diện vai trò của `/etc/subuid`, `/etc/subgid`, `newuidmap`, `newgidmap` và `setgroups`.
6. So sánh chạy non-root, user namespace remapping, rootless container engine và cấu hình user namespace cho Pod.
7. Dự đoán lỗi quyền truy cập file/volume do ánh xạ UID/GID và đưa ra cách xử lý an toàn.
8. Tự quan sát user namespace trên một môi trường thử nghiệm mà không cần mở rộng quyền truy cập host.

## 2. UID, GID và quyền của tiến trình trong Linux

Trước khi bàn đến user namespace, cần hiểu các con số mà kernel dùng trong kiểm soát truy cập.

- **UID (User ID):** mã định danh người dùng; UID 0 thường là danh tính root trong một user namespace.
- **GID (Group ID):** mã định danh nhóm; nhiều cơ chế kiểm tra quyền dựa trên owner, group và các nhóm bổ sung.
- **Real UID/GID:** thường biểu thị danh tính gốc của tiến trình.
- **Effective UID/GID:** tham gia nhiều kiểm tra quyền và quyết định đặc quyền theo ngữ cảnh.
- **Saved set-user-ID/set-group-ID:** hỗ trợ một số cơ chế chuyển đổi danh tính hợp lệ.
- **Filesystem UID/GID (fsuid/fsgid):** các giá trị mà Linux sử dụng trong nhiều kiểm tra quyền filesystem; thường trùng effective UID/GID, nhưng không nên mặc định trong mọi chương trình.
- **Supplementary groups:** danh sách nhóm bổ sung có thể cấp quyền đọc/ghi một số tệp hoặc thư mục.

Lệnh `id` cho biết danh tính và nhóm mà tiến trình nhìn thấy ở ngữ cảnh hiện tại. Để xem thêm trạng thái credential của tiến trình trên Linux, có thể quan sát:

```bash
id
grep -E '^(Uid|Gid|Groups|Cap)' /proc/self/status
```

Bốn cột số của dòng `Uid:` và `Gid:` trong `/proc/self/status` lần lượt thể hiện real, effective, saved set và filesystem ID. Kết quả hiển thị chịu ảnh hưởng của không gian danh tính đang áp dụng.

### 2.1. Kiểm tra quyền không chỉ dựa trên UID

Linux thường kết hợp:

| Thành phần | Ý nghĩa khi đánh giá quyền |
|---|---|
| UID/GID và nhóm bổ sung | Quyền sở hữu file, thư mục, danh tính của tiến trình |
| Permission bits/ACL | Cho phép đọc, ghi, thực thi đối với owner, group và người khác |
| Linux capabilities | Chia một phần đặc quyền truyền thống của root thành các quyền cụ thể |
| User namespace | Xác định phạm vi mà credential/capability có hiệu lực và cách ánh xạ ID |
| Mount và filesystem | Quy định đường dẫn, mount options và quyền truy cập dữ liệu thực tế |
| SELinux/AppArmor | Áp thêm kiểm soát truy cập bắt buộc nếu được bật và cấu hình |
| Seccomp | Giới hạn system call tiến trình có thể thực hiện |
| Kernel/runtime/host policy | Tác động tới thao tác được phép và khả năng cô lập |

Vì vậy, **UID 0 không phải “tấm vé toàn quyền” trong mọi trường hợp**. Đặc biệt, capability thuộc một user namespace có thể không có hiệu lực đối với tài nguyên được quản lý bởi initial user namespace của host.

## 3. User namespace là gì?

**Linux user namespace** là cơ chế kernel cho phép một nhóm tiến trình có góc nhìn riêng về **UID, GID và một phần đặc quyền/capabilities**. Kernel lưu mối quan hệ ánh xạ giữa ID trong namespace con và namespace cha.

Ở cách nhìn đơn giản:

```mermaid
flowchart TB
    subgraph CHILD["User namespace của container"]
        U0["UID 0: root (bên trong)"]
        U1["UID 1000: app (bên trong)"]
    end
    subgraph PARENT["User namespace cha của node"]
        H0["UID 0: root host"]
        H100["UID 100000: tài khoản không đặc quyền"]
        H101["UID 101000: tài khoản không đặc quyền"]
    end
    U0 -->|"uid_map"| H100
    U1 -->|"uid_map"| H101
    H0 -. "Không được ánh xạ từ UID 0 của ví dụ" .-> CHILD
```

Trong sơ đồ này, tiến trình nhìn thấy UID 0 bên trong, nhưng UID tương ứng ở namespace cha là 100000, **không phải UID 0 của host**.

User namespace thường được tạo bằng cơ chế như `clone`, `clone3` hoặc `unshare` với tùy chọn liên quan đến `CLONE_NEWUSER`. Container engine/runtime sẽ thực hiện các thao tác cần thiết theo thiết kế của nó. Người học không cần tự viết một runtime mới để tận dụng cơ chế này.

### 3.1. User namespace khác các namespace khác ở điểm nào?

| Cơ chế | Tách biệt điều gì? | Có tạo kernel riêng không? |
|---|---|---|
| User namespace | Góc nhìn về UID/GID, phạm vi hiệu lực của capability | Không |
| PID namespace | Góc nhìn về PID và cây tiến trình | Không |
| Mount namespace | Góc nhìn cây mount, đường dẫn mount | Không |
| Network namespace | Interface, route và nhiều trạng thái mạng | Không |
| IPC namespace | Một số cơ chế IPC như System V IPC/POSIX message queue | Không |
| UTS namespace | Hostname và một số thuộc tính UTS | Không |
| cgroups (không phải namespace quản lý danh tính) | Giám sát/giới hạn tài nguyên tiến trình | Không |

**Namespace khác nhau không tự ngăn mọi tương tác.** Ví dụ, user namespace riêng không thay thế NetworkPolicy, giới hạn mount, phân quyền dữ liệu hoặc vá kernel. User namespace và PID namespace giải quyết hai nhóm vấn đề độc lập.

### 3.2. Namespace có thể lồng nhau

Một user namespace có thể là **con của user namespace khác**. Với ánh xạ lồng nhau, cột “outside ID” trong `uid_map` biểu thị ID ở **user namespace cha trực tiếp**, không nhất thiết là UID trên initial namespace của host.

Ví dụ:

- Namespace A là con của initial namespace.
- Namespace B là con của A.
- UID 0 trong B ánh xạ sang UID 2000 trong A.
- UID 2000 trong A ánh xạ sang UID 102000 của initial namespace.

Khi đó UID 0 trong B tương ứng UID 102000 ở initial namespace; phải **ghép hai phép ánh xạ** để suy ra ID cuối cùng.

Không nên suy trực tiếp “cột thứ hai là UID host” khi bạn chưa xác định vị trí của namespace trong cây cha–con.

## 4. Đọc `uid_map` và `gid_map`

Linux cung cấp hai tệp ảo quan trọng cho tiến trình:

- `/proc/<pid>/uid_map`: bản đồ ánh xạ UID của **user namespace chứa tiến trình**.
- `/proc/<pid>/gid_map`: bản đồ ánh xạ GID tương ứng.

Một dòng có ba số nguyên:

```text
ID_bên_trong  ID_ở_namespace_cha  Độ_dài_dải
```

Ví dụ đơn giản:

```text
0 100000 65536
```

Cách đọc: dải **65536 UID liên tiếp**, bắt đầu từ UID 0 trong namespace hiện tại, tương ứng dải bắt đầu từ UID 100000 ở namespace cha.

### 4.1. Công thức ánh xạ một dải

Với một dòng `inside_start outside_start length`, nếu:

\[
inside\_start \leq uid < inside\_start + length
\]

thì:

\[
uid_{\text{parent}}=outside\_start+(uid_{\text{inside}}-inside\_start)
\]

Tương tự đối với GID. Đây là phép ánh xạ **một-một trên dải đã khai báo**, không phải phép cộng tùy ý ngoài dải.

### 4.2. Ví dụ tính toán đầy đủ

Giả sử:

```text
/proc/self/uid_map:
         0     100000      65536

/proc/self/gid_map:
         0     200000      65536
```

Và namespace cha là initial user namespace của host. Ta tính được:

| UID/GID trong container | UID tương ứng trên host | GID tương ứng trên host |
|---:|---:|---:|
| 0 | 100000 | 200000 |
| 1 | 100001 | 200001 |
| 1000 | 101000 | 201000 |
| 65535 | 165535 | 265535 |
| 65536 | Không được ánh xạ | Không được ánh xạ |

Điểm cuối dải là **65535**, vì bắt đầu từ 0 và có 65536 phần tử. UID 65536 không nằm trong dải này.

Nếu bạn xem một owner có UID/GID không có ánh xạ vào namespace đang quan sát, kernel có thể hiển thị một giá trị **overflow** (thường là 65534 theo cấu hình hệ thống) thay cho ID gốc. Đừng kết luận rằng file đó thật sự thuộc UID 65534 trên host chỉ vì thông tin nhìn thấy bên trong namespace như vậy.

### 4.3. Ánh xạ không nhất thiết bắt đầu từ 0

Một user namespace có thể có nhiều dải hợp lệ. Ví dụ giả định:

```text
0       100000   1
1000    200000   100
```

- UID 0 trong namespace → UID 100000 ở cha.
- UID 1000 → UID 200000.
- UID 1050 → UID 200050.
- UID 1 hoặc UID 500 không thuộc hai dải đã nêu.

Trong thực tế, kernel đặt quy tắc về số dòng, phạm vi, không chồng lấn và quyền ghi mapping. Một runtime phải tạo mapping hợp lệ theo kernel đang sử dụng, không thể tùy ý kê khai cùng một ID ở nhiều dải.

### 4.4. UID và GID là hai bản đồ độc lập

Không được suy GID từ UID. Hai bản đồ có thể khác nhau về dải và offset.

Ví dụ, tiến trình có `uid=1000 gid=1000` bên trong nhưng ánh xạ tương ứng ra UID 101000 và GID 201000 ở namespace cha. **Kiểm tra quyền filesystem** còn liên quan cả owner, group, ACL, nhóm bổ sung và các điều kiện khác.

## 5. Ai được phép thiết lập ánh xạ UID/GID?

Một yêu cầu phổ biến là: “Nếu bất kỳ tiến trình nào được khai báo UID 0 → UID 0 của host thì cơ chế này có vô nghĩa không?”

Câu trả lời là **kernel không cho phép tiến trình không đặc quyền tùy ý gán mọi UID/GID**. Các thao tác tạo/sửa mapping chịu quy tắc cấp quyền và kiểm tra quan hệ namespace; với trường hợp không có đặc quyền cần thiết, việc ánh xạ thường bị giới hạn vào danh tính mà tiến trình được phép dùng.

### 5.1. Tệp mapping chỉ là giao diện, không phải file cấu hình tùy ý

Runtime hoặc công cụ quản lý có thể ghi vào:

```text
/proc/<pid>/uid_map
/proc/<pid>/gid_map
/proc/<pid>/setgroups
```

Kernel sẽ kiểm tra điều kiện trước khi chấp nhận. User namespace còn tuân theo các quy tắc như **không thể thay thế nhiều lần mapping đã thiết lập** cho cùng namespace theo cách tùy tiện.

Không nên chỉnh `uid_map`/`gid_map` thủ công trên tiến trình sản xuất. Mục đích của bài thực hành sau là **đọc** mapping được kernel/runtime tạo để hiểu mô hình quyền.

### 5.2. Vai trò của `/etc/subuid` và `/etc/subgid`

Linux có cơ chế **subordinate UID/GID**: quản trị viên có thể phân bổ những dải ID phụ cho một tài khoản người dùng, thường được khai báo ở các tệp:

```text
/etc/subuid
/etc/subgid
```

Ví dụ **dữ liệu minh họa**, không yêu cầu bạn sửa hệ thống:

```text
# Dạng điển hình: user:start:count
devuser:100000:65536
```

Trong ví dụ, tài khoản `devuser` được phân bổ một dải gồm 65536 ID phụ bắt đầu từ 100000. Một entry tương tự có thể tồn tại trong `/etc/subgid` cho nhóm. Các dải được quản lý để không vô tình chồng lấn giữa các chủ thể theo chính sách hệ thống.

**Điểm cần hiểu:** việc có entry trong `/etc/subuid` không có nghĩa tài khoản `devuser` trở thành owner của mọi file có UID 100000 trên host. Đây là cấu hình hỗ trợ các công cụ tạo mapping có kiểm soát; quyền truy cập thực tế vẫn do kernel, filesystem, namespace và các cơ chế khác quyết định.

### 5.3. Vì sao có `newuidmap` và `newgidmap`?

Các công cụ như `newuidmap` và `newgidmap` có thể hỗ trợ thiết lập mapping nhiều ID cho một tiến trình/user namespace mới theo những dải subordinate được cấu hình hợp lệ. Chúng phải tuân thủ quyền truy cập, quy tắc của kernel và chính sách phân bổ ID.

Một tiến trình không có đặc quyền thường có thể lập **một ánh xạ đơn** từ UID hiện tại của nó sang một UID trong namespace con dưới những điều kiện cụ thể; để dùng một dải subordinate ID, môi trường thường cần helper hoặc cơ chế cấp mapping được hỗ trợ.

**Không cài hoặc bật setuid helper chỉ để vượt chính sách bảo mật của máy.** Trong môi trường tổ chức, quản trị viên nên quản lý subordinate ID, công cụ hỗ trợ và chính sách tạo user namespace.

## 6. Vì sao GID mapping liên quan `setgroups`?

Bảo vệ GID phải tính đến **supplementary groups**. Trên Linux, khả năng thay đổi danh sách nhóm có thể ảnh hưởng kiểm soát truy cập filesystem: một chương trình có thể mất hoặc thay đổi membership để tác động cách kernel đánh giá quyền theo owner/group/other ở một số tình huống.

Vì vậy, đối với một số trường hợp ghi `gid_map` từ ngữ cảnh không có đặc quyền đầy đủ ở user namespace cha, kernel yêu cầu vô hiệu hóa khả năng dùng `setgroups()` trong namespace trước khi chấp nhận mapping.

Ví dụ giao diện có thể thấy:

```text
/proc/<pid>/setgroups:
deny
```

Ý nghĩa cơ bản:

- `allow`: kernel cho phép thao tác `setgroups` theo quyền phù hợp.
- `deny`: thao tác thay đổi supplementary groups bằng `setgroups` bị cấm trong namespace theo điều kiện đó.
- Với nhánh tạo mapping không đặc quyền thường gặp, công cụ có thể cần ghi `deny` **trước** khi thiết lập `gid_map`.

**Không suy rằng mỗi container có `setgroups: deny`**; trạng thái phụ thuộc cách namespace được tạo và mapping đã thiết lập. Khi debug lỗi GID mapping, hãy kiểm tra quy tắc kernel và runtime/helper đang dùng thay vì tự cho rằng quyền của UID và GID giống nhau.

### 6.1. Tại sao GID có thể gây lỗi dù UID đúng?

Một thư mục có thể có:

```text
drwxrwx--- owner:sharedgroup /data/reports
```

Nếu tiến trình không phải owner, quyền ghi có thể phụ thuộc **nhóm**. Nếu GID của `sharedgroup` không được ánh xạ, nhóm bổ sung không được cấp hoặc giá trị GID hiển thị khác kỳ vọng, ứng dụng có thể nhận `Permission denied` ngay cả khi UID bên trong nhìn có vẻ đúng.

Khi xử lý sự cố, cần quan sát **cả** `uid_map`, `gid_map`, `id -G`, owner/group, ACL và mount options.

## 7. Ba mô hình danh tính thường gặp khi chạy container

Ba tình huống sau có thể đều được gọi không chính xác là “chạy không phải root”. Chúng khác nhau về ranh giới.

### 7.1. Mô hình A — Chạy UID không phải root, không có user namespace riêng

Ví dụ ứng dụng chạy UID 1000 trong container; mapping không tách biệt đáng kể với host.

- Lợi ích: tiến trình không mang danh tính UID 0, giảm nhiều đặc quyền mặc định.
- Giới hạn: khi UID 1000 trong container có cùng định danh với host, phải bảo vệ volume/mount đúng cách; không có thêm lớp ánh xạ UID độc lập.
- Hành vi của filesystem và user permissions chịu kiểm soát host, các capabilities và mount options.

Chạy non-root là bước hardening quan trọng, **nhưng không đồng nghĩa user namespace đã được bật**.

### 7.2. Mô hình B — Container có user namespace remapping

Một runtime tạo namespace con và ánh xạ UID/GID bên trong sang các ID không đặc quyền ở bên ngoài.

- UID 0 bên trong → ví dụ UID 100000 của host.
- UID 1000 bên trong → ví dụ UID 101000 của host.
- Các ID đã mapping không phải root host.
- Root trong container có thể quản lý một số tác vụ bên trong namespace thuộc phạm vi cho phép, nhưng không mặc nhiên có quyền tương đương root trong initial namespace.

Mô hình này **giảm phạm vi quyền khi có sai sót trong ứng dụng/container**, nhưng không chống mọi loại lỗ hổng kernel, runtime, mount hoặc đánh cắp credential.

### 7.3. Mô hình C — Rootless container engine

**Rootless mode** ở một số container engine cho phép cả daemon/runtime và container vận hành chủ yếu dưới danh tính người dùng không đặc quyền, thường phối hợp với user namespaces và những cơ chế liên quan.

Khác với trường hợp chỉ **remap UID của container** trong khi daemon vẫn có quyền root, rootless hướng đến giảm đặc quyền của **thành phần quản lý**.

Bảng so sánh:

| Thuộc tính | Non-root app | Userns remap | Rootless engine |
|---|---|---|---|
| Ứng dụng chạy UID khác 0 bên trong? | Có | Có thể có hoặc không | Có thể có hoặc không |
| Có thể ánh xạ UID 0 bên trong sang UID không root ở ngoài? | Không tự có | Có | Thường có |
| Daemon quản lý container nhất thiết là root host? | Không xác định từ cấu hình này | Tùy engine; Docker userns-remap truyền thống vẫn có daemon root | Rootless engine hướng tới tránh daemon root |
| Giảm quyền truy cập host của root bên trong? | Có từ việc không dùng UID 0 | Có qua ánh xạ và policy | Có qua ánh xạ và daemon ít quyền |
| Thay thế seccomp, MAC, network policy, bản vá kernel? | Không | Không | Không |

**Không suy đoán cấu hình của một sản phẩm chỉ từ tên tùy chọn.** Container engine, version, driver mạng/storage và nền tảng host có các yêu cầu hỗ trợ riêng.

## 8. Ví dụ trực quan: root bên trong và UID bên ngoài

Giả sử một runtime tạo các mapping:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

Một ứng dụng chạy như:

```bash
id -u
id -g
```

và nhận kết quả:

```text
0
0
```

Trong namespace hiện tại, ứng dụng là UID 0/GID 0. Nhưng ở **namespace cha**, kernel ánh xạ danh tính thành UID 100000/GID 200000.

### 8.1. Từ danh tính đến quyền truy cập file

Giả sử trên host có:

| File host | Owner UID | Owner GID | Permission | Kết quả dự kiến với tiến trình ánh xạ |
|---|---:|---:|---|---|
| `/srv/app/data.txt` | 100000 | 200000 | `0600` | Có thể đọc/ghi nếu các kiểm soát khác cho phép và đường dẫn được mount đúng |
| `/srv/app/config.txt` | 0 | 0 | `0600` | Thông thường không thể đọc chỉ vì UID 0 bên trong container |
| `/srv/app/public.txt` | 0 | 0 | `0644` | Có thể đọc theo quyền “other” nếu đường dẫn được phép và không bị chặn bởi cơ chế khác |
| `/srv/app/team.txt` | 300000 | 200000 | `0640` | Có thể đọc theo group nếu GID/nhóm tương ứng được cấp hợp lệ |

Bảng này là minh họa permission bits cơ bản. Trong hệ thống thật cần kiểm tra ACL, MAC, quyền traversal trên thư mục cha, mount options, fsuid/fsgid, supplementary groups và cơ chế ownership mapping của mount.

### 8.2. UID 0 bên trong có `CAP_DAC_OVERRIDE` thì sao?

Một tiến trình có capability `CAP_DAC_OVERRIDE` **trong user namespace con** không mặc nhiên bỏ qua quyền truy cập của một filesystem do **initial user namespace** sở hữu hoặc các tài nguyên host nằm ngoài phạm vi đặc quyền của nó.

Để xác định có thể truy cập một file hay không, kernel đánh giá kết hợp namespace sở hữu tài nguyên, mapping credential, capability phù hợp và các chính sách khác.

Không được suy đơn giản “root trong namespace con đọc được mọi file mount từ host”. Đây chính là giới hạn quan trọng mà user namespace đặt ra.

## 9. Vấn đề với bind mount, volume và ownership

Một nguyên nhân phổ biến khiến ứng dụng sau khi bật user namespace không khởi động được là **Permission denied** khi ghi dữ liệu.

### 9.1. Vì sao trước khi bật remap ứng dụng ghi được, sau đó không?

Trước khi remap:

- Container có thể ghi vào thư mục được chia sẻ nhờ trùng UID/GID hoặc do cấu hình cấp quyền khác.
- Đội vận hành nhìn `id -u` trong container và thấy UID 0 hoặc 1000.

Sau khi remap:

- UID/GID trong container có thể vẫn **giữ nguyên khi hiển thị**.
- Nhưng kernel ánh xạ sang **UID/GID khác ở namespace cha**.
- Thư mục bind mount trên host vẫn có owner và permission cũ.
- Kết quả: tiến trình có danh tính bên ngoài mới không được phép ghi.

Ví dụ:

```text
Container: UID 1000, GID 1000
uid_map: 0 100000 65536
gid_map: 0 200000 65536

Danh tính tương ứng ở namespace cha:
UID 101000, GID 201000
```

Nếu host directory là owner UID 1000/GID 1000 với mode `0700`, tiến trình trong container có thể không ghi được vì UID tương ứng bên ngoài là 101000.

### 9.2. Đừng sửa bằng `chmod 777`

Cấp `0777` cho thư mục để “sửa nhanh” có thể khiến nhiều chủ thể ngoài dự kiến đọc/sửa dữ liệu, làm mất mục tiêu cô lập.

Quy trình an toàn hơn:

1. Xác định **user namespace thực tế** của tiến trình và đọc `uid_map`/`gid_map`.
2. Tính ID tương ứng tại namespace chứa mount/filesystem.
3. Kiểm tra owner, permission, ACL và mount options trên đường dẫn bị lỗi.
4. Xem workload cần quyền **read-only** hay **read-write**; tránh ghi nếu không cần.
5. Chọn cơ chế mount/ownership do runtime/Kubernetes hỗ trợ, hoặc điều chỉnh ownership **có phạm vi** cho volume dành riêng của workload.
6. Kiểm chứng trên dữ liệu thử nghiệm trước khi áp dụng cho dữ liệu production.

Không chạy `chown -R` bừa bãi trên thư mục dùng chung hoặc trên toàn bộ image/host. Việc thay owner có thể phá quyền của ứng dụng khác và tạo hậu quả ngoài ý muốn.

### 9.3. Idmapped mounts giúp gì?

Một số phiên bản Linux, filesystem và runtime hỗ trợ **idmapped mounts**, cho phép ánh xạ cách nhìn ownership ở một mount mà không cần chuyển ownership của toàn bộ dữ liệu trên đĩa.

Tư duy:

- User namespace giải quyết cách tiến trình được định danh theo namespace.
- Idmapped mount có thể giải quyết cách UID/GID của **inode/ownership tại một mount** được diễn giải.
- Hỗ trợ thực tế phụ thuộc kernel, filesystem, runtime và chính sách của nền tảng.

Idmapped mount **không cho phép tùy tiện truy cập file ngoài quyền đã thiết kế**; đó là công cụ để xây dựng ánh xạ quyền chính xác hơn. Không mặc định mọi loại volume/CSI/storage driver đều hỗ trợ.

### 9.4. Trường hợp image layer thuộc root

Một image có nhiều file do UID 0 sở hữu. Với user namespace remap, kernel/runtime phải quản lý việc diễn giải ownership đó sao cho UID 0 bên trong container tương ứng với ID ngoài đã được cấp. Việc này có thể kéo theo yêu cầu về storage driver và cơ chế chuẩn bị root filesystem.

Lỗi quyền truy cập không chỉ xảy ra ở volume: runtime storage, cache và shared directories cũng phải tương thích với mapping. Quá trình thay đổi cấu hình rootless/userns remap có thể làm các thư mục dữ liệu engine cũ không được nhìn thấy như trước; luôn dựa trên quy trình migration của engine cụ thể.

## 10. Capabilities trong user namespace: root có quyền ở đâu?

Linux chia một phần quyền truyền thống của root thành **capabilities**. Một tiến trình có thể được cấp capability trong phạm vi user namespace nơi nó hoạt động. Tuy nhiên, capability chỉ có hiệu lực đối với tài nguyên có quan hệ sở hữu namespace phù hợp và theo quy tắc kernel.

Ví dụ:

- Có capability quản lý một số hoạt động trong một namespace con **không đồng nghĩa** được quản lý network stack của host.
- Có `CAP_CHOWN` trong user namespace con **không đồng nghĩa** có thể đổi owner của mọi file trên host.
- Có `CAP_SYS_ADMIN` trong namespace con có thể mở rộng các thao tác nhất định thuộc phạm vi namespace, nhưng không tự trở thành `CAP_SYS_ADMIN` trong initial namespace.

Điều này cho phép một số ứng dụng bên trong container thực hiện công việc vốn cần root trong môi trường riêng, nhưng giới hạn quyền tác động host.

### 10.1. Vì sao vẫn nên drop capabilities?

Tạo user namespace có thể cấp một tập capability trong namespace mới theo quy tắc kernel. Các capability đó **vẫn có ý nghĩa trong phạm vi mà chúng có quyền**, và một số khả năng tiếp xúc với kernel có thể tăng nếu cho phép thao tác đặc biệt.

Do vậy, với ứng dụng thông thường nên cân nhắc:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

Kết hợp với UID non-root, seccomp và MAC khi phù hợp. User namespace là **một lớp bổ sung**, không phải lý do để cấp `privileged` hoặc bỏ qua giới hạn syscall.

### 10.2. Bề mặt tấn công kernel

Tạo user namespace cho phép tiến trình không phải root có thể tiếp cận một số hoạt động kernel mà trước đây chỉ các ngữ cảnh đặc quyền được thực hiện. Điều này có thể làm thay đổi bề mặt tấn công đối với những kernel có lỗi.

Vì vậy, quyết định cho phép tạo unprivileged user namespaces cần dựa trên:

- Phiên bản kernel và lịch sử bản vá.
- Chính sách của distro và môi trường triển khai.
- Seccomp/LSM và các giới hạn runtime.
- Loại workload (tin cậy nội bộ hay nhận mã đầu vào không tin cậy).
- Khả năng quan sát và phản ứng khi có hành vi bất thường.

**Không thể nói user namespace luôn tăng hoặc luôn giảm an toàn trong mọi cấu hình.** Nó thường giúp giảm quyền của UID 0 bên trong đối với host, đồng thời cần được bảo trì và giới hạn phù hợp với kernel thực tế.

## 11. Bảng phân biệt: runAsUser, USER, rootless và user namespace

Nhiều chỉ thị/cấu hình có tên gần nhau nhưng hoạt động ở các lớp khác nhau.

| Tùy chọn/cơ chế | Nằm ở đâu? | Giải quyết việc gì? | Không tự giải quyết |
|---|---|---|---|
| `USER 1000` | Dockerfile/image | Chọn UID mặc định cho tiến trình chạy từ image | Không tạo user namespace |
| `docker run --user 1000:1000` | Cấu hình khởi chạy Docker | Ghi đè UID/GID tiến trình | Không tạo mapping riêng nếu engine chưa cấu hình |
| `runAsUser: 1000` | Kubernetes `securityContext` | Chọn UID chạy tiến trình trong container | Không tạo user namespace |
| `runAsGroup: 1000` | Kubernetes `securityContext` | Chọn primary GID chạy tiến trình | Không thay thế cấu hình supplementary groups |
| `runAsNonRoot: true` | Kubernetes `securityContext` | Yêu cầu tiến trình không chạy với UID root theo ngữ cảnh container | Không ánh xạ UID/GID sang host |
| `fsGroup` | Kubernetes Pod security context | Ảnh hưởng quyền truy cập một số volume theo cơ chế Kubernetes/storage | Không tự tạo user namespace hay thay thế ACL toàn hệ thống |
| `hostUsers: false` (khi hỗ trợ) | Kubernetes Pod spec | Yêu cầu Pod dùng user namespace khác namespace host | Không tự vá kernel, không thay RBAC/NetworkPolicy |
| Userns remap | Container engine/runtime | Ánh xạ UID/GID container sang dải bên ngoài | Không biến daemon root thành rootless theo mặc định |
| Rootless engine | Mô hình vận hành engine | Giảm nhu cầu daemon/container engine chạy root host | Không bảo đảm image/ứng dụng/credential an toàn |
| `seccompProfile: RuntimeDefault` | Runtime/Kubernetes | Áp bộ lọc syscall mặc định | Không thay UID/GID hoặc tạo namespace |

Điểm dễ nhầm nhất: **`runAsNonRoot: true` và `hostUsers: false` không đồng nghĩa**. Một lựa chọn quyết định danh tính *trong* container; lựa chọn kia quyết định có dùng user namespace riêng *so với host* theo khả năng của nền tảng.

## 12. User namespace trong Docker và các container engine

Trong Docker và các engine khác, có thể gặp:

- **Daemon có đặc quyền với cơ chế user namespace remapping:** UID/GID của tiến trình container được ánh xạ sang subordinate IDs; daemon vẫn có thể là tiến trình root.
- **Rootless engine:** daemon và những thành phần vận hành được thiết kế để không đòi quyền root host thông thường; dùng user namespace và cơ chế hỗ trợ.
- **Container có cấu hình user namespace riêng:** tính khả dụng và tương tác với các tùy chọn khác phụ thuộc engine/version/runtime.

### 12.1. Hướng quan sát an toàn

Trên môi trường thử nghiệm có Docker CLI và quyền truy cập được cấp hợp lệ, có thể quan sát:

```bash
# In thông tin tùy chọn bảo mật engine (không in toàn bộ config).
docker info --format '{{json .SecurityOptions}}'

# Trong container thử nghiệm đã được phép truy cập:
docker exec <container-name> sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

**Không dùng kết quả `id` đơn lẻ** để xác định mapping. Bạn cần đọc `uid_map`/`gid_map` và hiểu namespace cha.

Lưu ý: nhiều image tối giản không có shell; muốn thử nghiệm `docker exec ... sh` cần chọn **container demo** có shell, không cài thêm tool vào image production chỉ để debug. Quyền truy cập Docker daemon thường có mức nhạy cảm cao; dùng tài khoản/môi trường do tổ chức cho phép.

### 12.2. Nguy cơ từ Docker socket

Ngay cả khi tiến trình bên trong container có UID được remap, việc cấp quyền truy cập tới **Docker socket** của daemon có đặc quyền có thể làm mất lợi ích cô lập: một chủ thể điều khiển được daemon có thể yêu cầu daemon thực hiện những thao tác có đặc quyền theo quyền daemon đó.

Vì vậy, không mount `/var/run/docker.sock` vào workload thông thường chỉ để “tiện build hoặc debug”. Nếu một hệ thống thực sự cần điều phối container, phải thiết kế identity và môi trường tách biệt, đánh giá quyền daemon/socket và phạm vi host.

### 12.3. Khi thay đổi chế độ engine, dữ liệu cũ có sao không?

Có thể phát sinh khác biệt về nơi lưu dữ liệu, filesystem ownership và network/storage drivers. Không nên tự kết luận rằng bật userns remap hoặc rootless là thao tác không ảnh hưởng volume.

Trước khi chuyển workload production, cần lập danh sách:

- Bind mounts và named volumes.
- Đường dẫn cần ghi của ứng dụng.
- Storage driver và cách quản lý ownership.
- UID/GID dự kiến của tiến trình.
- Kế hoạch backup, test, rollback.
- Khả năng tương thích với network/device/low ports và các dịch vụ hệ thống.

## 13. User namespace trong Kubernetes: `hostUsers` và `securityContext`

Trên những phiên bản/nền tảng **có hỗ trợ Pod user namespaces**, trường `spec.hostUsers: false` được dùng để yêu cầu Pod chạy với **user namespace khác** user namespace của host.

Điều này khác với Kubernetes namespace như `payments` hoặc `dev`. Kubernetes namespace là cơ chế tổ chức đối tượng API và quyền; **user namespace** là cơ chế của Linux kernel.

### 13.1. Ví dụ Pod minh họa

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: uidmap-demo
  namespace: demo-security
spec:
  # Chỉ dùng ở cluster Linux với kubelet/runtime và tính năng
  # Pod user namespace được hỗ trợ, cấu hình đúng.
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      # Thay bằng image digest thật đã được kiểm tra.
      image: registry.example.com/demo/app@sha256:<verified-digest>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
```

**Phân tích:**

- `hostUsers: false` yêu cầu ranh giới user namespace riêng cho Pod theo hỗ trợ của cluster.
- `runAsUser: 1000` và `runAsGroup: 1000` xác định danh tính **bên trong** container/namespace.
- UID/GID tương ứng ở host phụ thuộc mapping runtime tạo; **không lấy 1000 cộng một offset tự đoán** khi chưa đọc mapping thật.
- `runAsNonRoot: true` đảm bảo không khởi chạy ứng dụng bằng UID root bên trong theo kiểm tra của Kubernetes; có thể dùng đồng thời với user namespace.
- Seccomp, drop capabilities, không tự mount token, rootfs chỉ đọc và giới hạn tài nguyên là những lớp phòng vệ độc lập.

Đây là **ví dụ học tập**, chưa thể triển khai nguyên xi vì image digest là placeholder, namespace có thể chưa tồn tại và ứng dụng phải tương thích. Những cluster, runtime, hệ điều hành hoặc loại volume nhất định có thể **không hỗ trợ** Pod user namespaces hoặc có ràng buộc riêng. Cần kiểm tra tài liệu của **đúng phiên bản Kubernetes và container runtime**, tình trạng feature gate khi áp dụng, chế độ storage/volume và chính sách hạ tầng trước khi bật.

### 13.2. Có phải bật `hostUsers: false` là mọi volume đều hoạt động?

Không. Một số loại volume, storage driver, shared mount hoặc tính năng về quyền file có thể cần cơ chế mapping phù hợp. Tùy Kubernetes/runtime/version, những tổ hợp cụ thể có thể bị từ chối hoặc không hỗ trợ.

Trước khi đưa vào production:

1. Kiểm tra Pod được admission chấp nhận không.
2. Kiểm tra container khởi chạy thành công và `uid_map`/`gid_map` thực tế.
3. Kiểm tra ứng dụng đọc/ghi đúng volume bằng dữ liệu thử.
4. Đối chiếu ownership với storage backend, file permissions, CSI/kubelet handling.
5. Xác minh các cơ chế network, logging, metrics, backup và debugging không bị ảnh hưởng bất ngờ.

Không cố giải quyết lỗi volume bằng cách bật `privileged` hoặc mount toàn bộ host filesystem.

### 13.3. Có thể bật user namespace rồi cho UID 0 trong container?

Trong mô hình user namespace, UID 0 bên trong có thể được ánh xạ sang UID không root bên ngoài. Một số ứng dụng cần đặc quyền **trong namespace riêng** có thể vận hành theo cách đó nếu runtime và policy cho phép.

Tuy nhiên, đối với ứng dụng web, worker, batch job thông thường, nên ưu tiên UID non-root **bên trong** nếu ứng dụng hỗ trợ. Điều này loại bỏ thêm những thao tác không cần thiết, giúp defense in depth rõ ràng hơn.

`hostUsers: false` không bảo đảm rằng chạy UID 0 bên trong luôn được cho phép bởi **Pod Security Admission** hoặc tổ chức; các chính sách có thể yêu cầu non-root dù đã có mapping.

## 14. Chọn mô hình cô lập cho ba workload khác nhau

### 14.1. API web nhận request từ Internet

**Yêu cầu:** xử lý HTTP và gọi DB, không cần thay đổi file hệ thống hoặc quản trị node.

Biện pháp hợp lý:

- Chạy non-root, không bổ sung capabilities không cần thiết.
- Bật user namespace nếu nền tảng hỗ trợ và test tương thích.
- Rootfs read-only; chỉ mount volume cần thiết.
- Không tự mount Kubernetes API token nếu không dùng API.
- Seccomp/MAC, NetworkPolicy, DB credential tối thiểu, image digest/provenance và runtime monitoring.
- Vá kernel/container runtime trên node.

User namespace **giảm hậu quả của quyền UID**, nhưng không thay thế quyền DB hoặc bảo vệ logic của API.

### 14.2. Build job chạy toolchain phức tạp

**Yêu cầu:** build artifact từ source, có thể cần quyền ghi lớn trong workspace tạm thời.

- Ưu tiên CI runner cô lập, workload identity có phạm vi riêng và secrets ngắn hạn.
- Cân nhắc rootless builder/engine hoặc userns remap, tùy công cụ và hạ tầng.
- Không mount Docker socket host có đặc quyền vào Pod nếu có cách build an toàn hơn.
- Kiểm tra build cache, workspace, UID/GID mapping, ownership artifact và registry credential.
- Ký/provenance và SBOM cho artifact được phát hành.

Điểm rủi ro không chỉ là quyền kernel: **token push registry và quyền release** có thể ảnh hưởng nhiều workload nếu build job bị chiếm.

### 14.3. Daemon vận hành node cần truy cập host

**Yêu cầu:** đọc telemetry kernel hoặc một phần filesystem host.

- Xác định chính xác quyền, device, host namespace và mount cần sử dụng.
- Cân nhắc tách node, admission exception có owner và thời hạn, monitoring chặt.
- Không coi `hostUsers: false` là phép thay thế cho mọi quyền host: một số chức năng có thể không hoạt động do namespace isolation.
- Kiểm chứng chương trình cần capability nào và cơ chế đọc telemetry thích hợp.
- Hạn chế số lượng workload có ngoại lệ đặc quyền.

Đối với agent cần quan sát host, việc áp cùng profile với web API có thể không khả thi; **thiết kế ngoại lệ có kiểm soát** tốt hơn là vô hiệu hóa policy cho toàn namespace.

## 15. Bài thực hành 1 — Quan sát user namespace bằng `unshare`

> **Môi trường:** máy Linux thử nghiệm có công cụ `unshare` từ util-linux, shell và quyền tạo unprivileged user namespace theo chính sách hiện tại. Bài thực hành chỉ quan sát danh tính/mapping, không ghi/chỉnh quyền file hệ thống.

### 15.1. Bước 1: ghi nhận danh tính bên ngoài

```bash
id -u
id -g
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Giả sử tài khoản đang dùng có UID 1000 và GID 1000. Các map ở **initial user namespace** hoặc môi trường cha thực tế có thể rất rộng; đừng mặc định tất cả host đều cho cùng một dòng mapping.

### 15.2. Bước 2: tạo user namespace con và ánh xạ root

```bash
unshare --user --map-root-user sh -c '
  echo "Inside identity:"
  id
  echo "UID map:"
  cat /proc/self/uid_map
  echo "GID map:"
  cat /proc/self/gid_map
  echo "setgroups:"
  cat /proc/self/setgroups
'
```

Nếu công cụ/host cho phép thao tác, bạn có thể thấy kết quả **tương tự**:

```text
Inside identity:
uid=0(root) gid=0(root) groups=0(root)
UID map:
         0       1000          1
GID map:
         0       1000          1
setgroups:
deny
```

Diễn giải:

1. `id` trong namespace mới hiển thị UID 0.
2. `uid_map` nói UID 0 **bên trong** tương ứng UID 1000 ở namespace cha.
3. Dải có độ dài 1, nghĩa là đây là ánh xạ **một UID**; không có dải UID 1, 2, 3,... tương ứng.
4. `gid_map` có logic tương tự cho GID.
5. `setgroups: deny` là kết quả có thể thấy khi công cụ dùng nhánh ánh xạ GID không đặc quyền theo quy tắc kernel.

Kết quả thực tế có thể khác tùy bản util-linux, chính sách kernel, tài khoản, nhóm và môi trường cha. Không cần cố tạo hoặc sửa mapping phức tạp hơn cho bài thực hành này.

### 15.3. Nếu bị `Operation not permitted` thì sao?

Một số môi trường giới hạn hoặc không cho phép người dùng thông thường tạo user namespace, hoặc áp seccomp/LSM/chính sách runtime.

Có thể xem một số trạng thái **chỉ đọc** nếu hệ thống có:

```bash
# Tệp này phụ thuộc distro/kernel; có thể không tồn tại.
cat /proc/sys/kernel/unprivileged_userns_clone

# Khi được hệ thống hỗ trợ:
cat /proc/sys/user/max_user_namespaces
```

Không có tệp hoặc bị từ chối không đủ kết luận duy nhất nguyên nhân. Cần kiểm tra tài liệu, cấu hình bảo mật và quyền của hạ tầng được phép sử dụng. **Không tự thay sysctl, bật feature gate hay xin quyền root chỉ để hoàn thành thí nghiệm.**

### 15.4. Câu hỏi sau bài thực hành

**Câu hỏi:** Bên trong hiển thị UID 0 nhưng `uid_map` cho `0 1000 1`. Có phải tiến trình mới là root của host không?  
**Đáp án:** Không. UID 0 của namespace con tương ứng UID 1000 của namespace cha. Quyền trên host còn phụ thuộc capability và tài nguyên được sở hữu bởi namespace nào.

**Câu hỏi:** Có thể dùng UID 5 trong namespace con với mapping này không?  
**Đáp án:** UID 5 không được ánh xạ bởi dải `0 1000 1`. Việc thiết lập/chuyển sang UID không được ánh xạ sẽ gặp những giới hạn của kernel; không được suy rằng UID 5 tương ứng host UID 1005.

**Câu hỏi:** Có thể kết luận host an toàn chỉ từ mapping này?  
**Đáp án:** Không. Còn phải kiểm tra kernel/runtime, mount, socket, capabilities, seccomp, MAC, network và credential.

## 16. Bài thực hành 2 — Kiểm tra mapping của container đã chạy

Trên môi trường container thử nghiệm do bạn được phép quản trị, chọn container có shell và công cụ `id`:

```bash
docker exec <demo-container> sh -c '
  id
  echo "uid_map:"
  cat /proc/self/uid_map
  echo "gid_map:"
  cat /proc/self/gid_map
'
```

Sau đó trả lời:

- Có thấy mapping đơn giản kiểu `0 0 ...` trong initial namespace hay dải remap khác?
- UID 0 bên trong, nếu có, tương ứng với UID nào ở namespace cha?
- Container là non-root vì cấu hình `USER`/`--user` hay có thêm user namespace?
- Nếu container dùng bind mount, owner trên host có phù hợp mapping chưa?

**Không dùng `docker exec` để chỉnh UID, đọc secrets hoặc thu thập dữ liệu của workload production ngoài nhiệm vụ được phép.** Với image không có shell, sử dụng công cụ debug được tổ chức phê duyệt thay vì sửa image đang chạy.

### 16.1. Đọc `uid_map` của một tiến trình từ host

Trên một Linux host thử nghiệm và với quyền đọc được cấp, có thể xem:

```bash
cat /proc/<pid>/uid_map
cat /proc/<pid>/gid_map
```

Giá trị `<pid>` là PID của tiến trình đích trong **PID namespace nơi bạn quan sát**. Nếu từ host, PID này có thể khác PID mà ứng dụng tự nhìn thấy bên trong container. `/proc/<pid>/uid_map` phản ánh user namespace của tiến trình đó; không nhầm nó với dữ liệu Kubernetes namespace.

**Lưu ý về quyền:** quyền xem thông tin tiến trình khác còn tùy mount `/proc`, chính sách hệ thống và UID của người quan sát. Nếu bị từ chối, không tìm cách vượt giới hạn.

## 17. Debug lỗi quyền file do UID/GID mapping: quy trình ra quyết định

Một ứng dụng báo:

```text
open /var/lib/app/cache/index.db: permission denied
```

Người vận hành thấy `id -u` bên trong là 1000, trong Dockerfile cũng có `USER 1000`, nhưng vẫn lỗi.

**Không đủ thông tin để kết luận nguyên nhân.** Dùng quy trình:

```mermaid
flowchart TB
    A["Ứng dụng bị Permission denied"]
    B["Xác định đường dẫn: image rootfs hay mounted volume?"]
    C["Đọc UID/GID và uid_map/gid_map thực tế"]
    D["Xác định owner/ACL/mode/mount options ở filesystem tương ứng"]
    E{"Có mapping và quyền phù hợp?"}
    F["Kiểm tra read-only mount/rootfs, LSM, file lock và policy khác"]
    G["Điều chỉnh có phạm vi: UID/GID, volume, ACL hoặc idmapped mount khi hỗ trợ"]
    H["Test với dữ liệu thử; kiểm tra hồi quy"]
    A --> B
    B --> C
    C --> D
    D --> E
    E -->|"Có"| F
    E -->|"Không"| G
    F --> G
    G --> H
```

### 17.1. Ví dụ chẩn đoán

Thông tin thu thập được:

```text
Inside container:
uid=1000 gid=1000

uid_map:
0 100000 65536

gid_map:
0 200000 65536

Host directory:
owner_uid=1000 owner_gid=1000 mode=0700
```

Tính:

- UID 1000 bên trong → UID 101000 ở namespace cha.
- GID 1000 bên trong → GID 201000 ở namespace cha.
- Directory host do UID 1000 sở hữu, mode `0700`.
- UID 101000 không trùng UID 1000; theo permission bits cơ bản, tiến trình không được owner quyền ghi trong thư mục đó.

**Hướng khắc phục:** thiết lập vùng dữ liệu dành riêng có owner/ACL phù hợp theo mapping và cơ chế storage được hỗ trợ. Không mở quyền của toàn bộ thư mục hoặc thay đổi owner mọi file một cách mù quáng.

### 17.2. Nếu ánh xạ đúng mà vẫn không ghi được?

Một số nguyên nhân khác:

- Container rootfs được đặt read-only.
- Volume được mount `readOnly: true`.
- SELinux/AppArmor từ chối.
- Thiếu quyền execute/traverse trên thư mục cha.
- Filesystem, NFS/root squash, ACL hoặc CSI driver có chính sách riêng.
- Quota/tài nguyên hết hoặc storage backend trả lỗi.

Lỗi quyền phải được phân tích theo **toàn bộ đường truy cập**, không chỉ ID mapping.

## 18. Quan hệ giữa user namespaces và bảo mật container xuyên suốt vòng đời

Cơ chế user namespace được áp dụng tại **runtime**, nhưng quyết định về khả năng tương thích cần bắt đầu từ thiết kế ứng dụng và image.

| Giai đoạn | Quyết định liên quan UID/GID |
|---|---|
| Thiết kế | Ứng dụng có thực sự cần UID 0 hay quyền ghi đặc biệt? |
| Dockerfile/image | Chọn `USER` phù hợp, tạo directory cần ghi, không gắn mặc định quyền quá rộng |
| CI/build | Thử build và test dưới danh tính ít quyền, tránh để token/secret trong image |
| Image scan/SBOM | Xác định dependency; **không** thay thế kiểm tra UID mapping/runtime policy |
| Registry/phân phối | Pin digest, kiểm tra provenance và quyền push; đảm bảo image được triển khai đúng |
| Kubernetes deploy | Chọn `runAsNonRoot`, `runAsUser`, `runAsGroup`, `hostUsers` khi có hỗ trợ; thử volume |
| Node/runtime | Duy trì kernel/runtime, subordinate ID allocation, storage driver và policy |
| Giám sát | Liên kết container UID/GID với namespace, Pod, node và host identity khi phân tích event |
| Ứng phó sự cố | Xác định tiến trình thật sự có quyền ở đâu; kiểm tra credential, volume và dấu hiệu container escape |

### 18.1. SBOM có cho biết user namespace đã bật chưa?

Không phải thông thường. SBOM là danh mục thành phần phần mềm của artifact mà công cụ tạo ra; chế độ user namespace và mapping là **trạng thái/cấu hình runtime**. Muốn biết container dùng user namespace, cần xem **manifest, runtime configuration và `uid_map`/`gid_map` thực tế**.

### 18.2. Image ký hợp lệ có bảo đảm không bị lạm dụng quyền host?

Không. Chữ ký/provenance giúp xác minh nguồn và tính toàn vẹn artifact; quyền kernel/host và cơ chế mount vẫn phải do runtime/node kiểm soát. Một ứng dụng hợp lệ có thể chứa lỗ hổng hoặc bị cấu hình đặc quyền quá mức.

## 19. Nguy cơ và giới hạn không được bỏ qua

### 19.1. Container vẫn chia sẻ kernel

User namespace **không phải VM**. Các tiến trình vẫn gọi vào cùng kernel Linux của node (hoặc kernel VM node nếu host là VM). Lỗ hổng kernel hoặc container runtime có thể tạo đường vượt cô lập tùy điều kiện.

Phòng vệ gồm cập nhật kernel, giới hạn syscall, MAC, giảm capabilities, hạn mount và lựa chọn sandbox/node isolation theo độ tin cậy workload.

### 19.2. Không tự ngăn đánh cắp secret

Nếu tiến trình ứng dụng có quyền đọc một API token hoặc DB password được cấp cho chính nó, user namespace không tự ngăn tiến trình bị chiếm đọc dữ liệu đó. Hạn quyền ở **hệ thống đích**, scopes/audience, secrets lifecycle, network và giám sát vẫn cần thiết.

### 19.3. Không tự ngăn kết nối mạng không mong muốn

Ánh xạ UID/GID không tự tạo NetworkPolicy. Nếu container có thể kết nối tới DB, Kubernetes API hoặc cloud metadata/identity endpoint, quyền truy cập còn phụ thuộc các điều kiện khác.

### 19.4. Không làm an toàn một mount/socket quá mạnh

Một mount cung cấp dữ liệu nhạy cảm cho UID được ánh xạ đúng vẫn có thể gây lộ dữ liệu. Socket điều khiển daemon có đặc quyền có thể mở ra quyền lớn hơn quyền tiến trình bình thường.

### 19.5. Không thay thế kiểm soát cloud IAM và Kubernetes RBAC

Kubernetes service account, RoleBinding và cloud workload identity thuộc **các cơ chế định danh và ủy quyền khác**, không được suy từ UID/GID của tiến trình trong Linux.

Một tiến trình UID 1000 có thể được cấp token cloud mạnh; ngược lại một tiến trình UID 0 trong user namespace có thể không có quyền gọi Kubernetes API nếu không có credential hợp lệ.

## 20. Tình huống mô hình đe dọa: “root trong container đã bị chiếm”

**Giả định:** một API bị khai thác RCE. Tiến trình là UID 0 bên trong container. Từ runtime inventory biết:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

Không có privileged container, hostPath hay runtime socket được mount; capabilities đã drop ở mức phù hợp; rootfs read-only. Tuy vậy, ứng dụng được cấp DB credential để gọi dịch vụ dữ liệu.

### 20.1. Điều có thể kết luận

- UID 0 bên trong ánh xạ sang UID 100000 ở namespace cha trực tiếp.
- Không thể chỉ từ việc nhìn thấy UID 0 mà kết luận kẻ tấn công có UID 0 trên host.
- Một số đường tác động lên host bị hạn chế nhờ mapping, mount và cấu hình runtime.
- Việc ứng dụng bị RCE vẫn nguy hiểm, đặc biệt đối với **credential và DB** mà ứng dụng được phép dùng.

### 20.2. Điều chưa thể kết luận

- Chưa đủ bằng chứng nói không có container escape hoặc host kernel luôn an toàn.
- Chưa biết runtime/host có lỗ hổng đang khai thác được không.
- Chưa biết DB credential có bị sử dụng bất thường không.
- Chưa biết network và API permissions ngoài host bị giới hạn ra sao.

### 20.3. Hướng ứng phó

1. Xác định điểm RCE, image digest, Pod/container ID, node và thời điểm.
2. Thu thập runtime process/network/file events, credential inventory và logs tương ứng.
3. Đánh giá data access của DB identity và rotate credential nếu có nguy cơ lộ.
4. Xác nhận `uid_map`/`gid_map` cùng host namespace, mounts, capabilities và kernel/runtime version.
5. Nếu có dấu hiệu vượt cô lập, mở rộng điều tra node và workload cùng node.
6. Sửa lỗi ứng dụng, build/deploy image được xác minh, kiểm tra lại policy và tiếp tục giám sát.

Bài tập này nhấn mạnh: **user namespace làm thay đổi ranh giới quyền**, nhưng không làm mất các rủi ro về dữ liệu/danh tính của ứng dụng.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Giải thích đúng |
|---|---|
| “`id` báo root thì đó là root của host.” | UID 0 là danh tính trong user namespace đang quan sát; cần xem mapping ra namespace cha. |
| “Chạy `USER 1000` nghĩa là đã bật user namespace.” | Chỉ chọn UID tiến trình; mapping là cơ chế riêng. |
| “Bật user namespace thì không cần chạy non-root nữa.” | Hai biện pháp có thể bổ sung nhau; ứng dụng thông thường vẫn nên hạn quyền bên trong. |
| “`uid_map` cột 2 luôn là UID host vật lý.” | Cột 2 là UID ở namespace cha trực tiếp; namespace có thể lồng nhau. |
| “UID map và GID map luôn giống nhau.” | Hai bản đồ được khai báo độc lập, có thể khác offset/dải. |
| “`setgroups: deny` là lỗi bảo mật cần tắt.” | Trong một số trường hợp mapping không đặc quyền, đây là biện pháp kernel yêu cầu để bảo vệ kiểm soát nhóm. |
| “Bật remap thì volume cũ tự động ghi được.” | Ownership, ACL, idmapped mount và storage compatibility phải được kiểm tra. |
| “Chạy rootless có nghĩa app không thể đọc secret.” | Tiến trình vẫn có thể đọc credential được cấp cho nó và gọi dịch vụ theo quyền tương ứng. |
| “Có user namespace thì không cần vá kernel.” | User namespace vẫn dùng kernel host và phải duy trì bản vá, policy. |
| “`hostUsers: false` và Kubernetes namespace khác nhau là một.” | Một cái là cơ chế kernel về danh tính; cái kia là phạm vi quản lý tài nguyên API. |
| “`hostUsers: false` là luôn hỗ trợ trên mọi cluster.” | Phụ thuộc phiên bản Kubernetes, Linux node, runtime, storage và cấu hình nền tảng. |
| “Không ghi được volume thì cứ `chmod 777`.” | Cấp quyền quá rộng gây lộ dữ liệu; phải chẩn đoán mapping và sửa có phạm vi. |

## 22. Bài tập tính ánh xạ có lời giải

### Bài tập 1. Một dải liên tiếp

Giả sử:

```text
uid_map: 0 500000 65536
gid_map: 0 600000 65536
```

Hãy tìm host UID/GID tương ứng nếu parent namespace là initial host namespace:

| Bên trong | UID ở parent | GID ở parent |
|---:|---:|---:|
| 0 | 500000 | 600000 |
| 999 | 500999 | 600999 |
| 1000 | 501000 | 601000 |
| 65535 | 565535 | 665535 |
| 65536 | Không được ánh xạ | Không được ánh xạ |

**Lời giải:** dùng `outside = outside_start + (inside - inside_start)` trong dải 0..65535.

### Bài tập 2. Dải mapping rời

Giả sử:

```text
uid_map:
0    100000  1
100  200000  100
```

Hỏi UID 150 và UID 50 ở namespace con tương ứng ID nào ở cha?

**Đáp án:** UID 150 thuộc dải thứ hai, tương ứng UID 200050. UID 50 nằm ngoài cả hai dải, **không được ánh xạ**.

### Bài tập 3. Namespace lồng nhau

Giả sử B là con của A:

- `B uid_map: 0 2000 1`.
- `A uid_map: 0 100000 10000`.
- A là con của initial namespace.

UID 0 trong B tương ứng UID nào tại host?

**Đáp án:** UID 0 của B → UID 2000 của A → UID 102000 của initial namespace. Không phải 2000 trên host.

### Bài tập 4. Quyền file

Một tiến trình trong container có UID 1000, mapping `0 100000 65536`. Một thư mục host có owner UID 1000, mode `0700`, và host là namespace cha.

**Hỏi:** chỉ dựa trên permission bits, tiến trình có quyền ghi không?

**Đáp án:** UID ngoài của tiến trình là 101000, không trùng owner UID 1000; thông thường không có quyền ghi theo các bit `0700`. Cần xem thêm các cơ chế khác nếu muốn kết luận về hệ thống thật.

### Bài tập 5. Thiết kế Kubernetes

Một Pod chạy UID 1000, có `runAsNonRoot: true` và `seccompProfile: RuntimeDefault`. Manifest **không có** `hostUsers: false`.

**Hỏi:** có thể khẳng định Pod đã bật user namespace không?

**Đáp án:** Không. Các trường đã nêu không chứng minh Pod dùng user namespace riêng. Cần kiểm tra nền tảng hỗ trợ, Pod spec và mapping thực tế.

### Bài tập 6. Sự cố đăng nhập dữ liệu

Một container có UID0 được remap sang UID100000 host, nhưng bị lộ mật khẩu DB có quyền ghi nhiều bảng. User namespace có giải quyết rủi ro đó không?

**Đáp án:** Không trực tiếp. Phải giới hạn DB role, secrets lifecycle, network và khắc phục điểm xâm nhập; remap UID giúp giới hạn một phần quyền lên host chứ không thay authorization ở DB.

## 23. Checklist review user namespace cho workload

Khi xem xét áp dụng user namespace, hãy điền đủ câu trả lời có bằng chứng:

- [ ] Xác định Linux host/VM node, kernel version, runtime và phiên bản Kubernetes/engine.
- [ ] Biết user namespace có thực sự được bật không; có bằng chứng từ runtime và `uid_map`/`gid_map`.
- [ ] Biết namespace cha là gì và mapping có cần ghép qua nhiều cấp hay không.
- [ ] Tính được UID/GID thực tế tương ứng đối với các tiến trình quan trọng.
- [ ] Kiểm tra `runAsNonRoot`, `runAsUser`/`runAsGroup` hoặc `USER` của image.
- [ ] Đánh giá capabilities, seccomp, MAC và khả năng privilege escalation.
- [ ] Không có privileged container hoặc host socket/hostPath không cần thiết.
- [ ] Các bind mounts, volumes, cache, shared directories tương thích mapping; không dùng giải pháp mở quyền toàn bộ.
- [ ] Đã rà soát supplementary groups, `fsGroup` và cơ chế `setgroups` khi liên quan.
- [ ] Đã xác định cơ chế subordinate UID/GID được quản trị và không xung đột theo chính sách.
- [ ] Đã xác minh rootless engine/userns remap cần những điều kiện và driver nào trên hạ tầng cụ thể.
- [ ] Kubernetes `hostUsers`, khi sử dụng, được version/runtime/storage hỗ trợ và đã test ứng dụng.
- [ ] Đã xác nhận user namespace không bị nhầm với network isolation, RBAC hoặc workload identity.
- [ ] Node/kernel/runtime có quy trình cập nhật và giám sát bảo mật.
- [ ] Có playbook phân tích mapping, host resource và dữ liệu khi nghi ngờ container escape.
- [ ] Đã chạy thử read/write volume, health checks và rollback trong môi trường kiểm soát.

## 24. Thuật ngữ cần nắm

- **User namespace:** không gian định danh Linux riêng cho UID/GID và phạm vi một phần đặc quyền.
- **UID/GID mapping:** quy tắc ánh xạ số định danh giữa user namespace con và cha.
- **`uid_map` / `gid_map`:** giao diện `/proc` mô tả dải ID đang ánh xạ cho namespace của tiến trình.
- **Initial user namespace:** user namespace gốc của Linux host.
- **Subordinate UID/GID:** dải định danh phụ được phân bổ để công cụ tạo mapping nhiều ID có kiểm soát.
- **`newuidmap` / `newgidmap`:** helper hỗ trợ thiết lập các ánh xạ hợp lệ theo quyền được cấp.
- **`setgroups`:** system call thay đổi supplementary groups; có thể bị hạn chế vì lý do an toàn khi tạo mapping GID.
- **Linux capabilities:** các quyền đặc biệt được tách khỏi khái niệm root truyền thống.
- **Rootless engine:** chế độ chạy hệ thống quản lý container với ít đặc quyền host hơn thay vì daemon root truyền thống.
- **User namespace remapping:** ánh xạ UID/GID của workload sang các ID khác ở namespace cha.
- **Bind mount:** cho tiến trình nhìn thấy một đường dẫn filesystem qua một mount; quyền truy cập phụ thuộc ánh xạ ID và chính sách.
- **Idmapped mount:** mount cho phép trình bày ownership theo ánh xạ ID phù hợp khi kernel/filesystem/runtime hỗ trợ.
- **`runAsUser` / `runAsNonRoot`:** cấu hình danh tính tiến trình trong Pod/container; khác với việc tạo user namespace.
- **`hostUsers`:** trường Pod spec trên các Kubernetes hỗ trợ để chọn sử dụng user namespace host hay namespace riêng.
- **Least privilege:** chỉ cấp danh tính, quyền và khả năng truy cập thật sự cần thiết.
- **Container escape:** vượt ranh giới cô lập dự kiến của container, có thể tác động tài nguyên ngoài phạm vi.

## 25. Kết luận: hiểu đúng UID/GID để giới hạn quyền đúng chỗ

User namespace giải quyết một vấn đề rất cụ thể: **không buộc danh tính UID/GID bên trong container phải trùng danh tính ở namespace cha**. Khi ánh xạ UID 0 trong container sang UID không đặc quyền trên host, Linux có thể hỗ trợ những ứng dụng cần góc nhìn root trong môi trường riêng mà không tự cấp quyền root ở initial namespace.

Nhưng bảo mật container hoàn chỉnh cần hơn một phép ánh xạ:

1. **Danh tính tiến trình:** chạy non-root khi có thể; dùng mapping chính xác và giới hạn supplementary groups.
2. **Quyền trên kernel và filesystem:** drop capabilities, seccomp/MAC, mount đúng phạm vi, cập nhật kernel/runtime.
3. **Danh tính ở hệ thống khác:** secrets, Kubernetes service account, DB role và cloud IAM cần nguyên tắc least privilege riêng.
4. **Vòng đời phát hành:** image sạch, SBOM, quét lỗ hổng, registry/provenance và manifest được xác minh.
5. **Vận hành:** kiểm chứng quyền volume thực tế, giám sát runtime và sẵn sàng điều tra khi có dấu hiệu vượt cô lập.

**Cách nhớ:** `id` cho bạn biết tiến trình **trông là ai trong namespace hiện tại**; `uid_map`/`gid_map` cho biết **ID đó tương ứng ai trong namespace cha**; quyền thực tế còn được quyết định bởi filesystem, capabilities, mount, policy và kernel. Hiểu đủ ba tầng này giúp DevSecOps cấu hình container an toàn mà không làm ứng dụng mất khả năng hoạt động.

