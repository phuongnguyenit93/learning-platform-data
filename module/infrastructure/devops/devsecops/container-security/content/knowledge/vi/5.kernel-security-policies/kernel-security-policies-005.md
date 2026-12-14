# SELinux, nhãn bảo mật và truy cập volume

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY — bảo mật container xuyên suốt build, phân phối và vận hành workload.  
> **Chương:** Chính sách kernel  
> **Chủ đề:** SELinux, nhãn bảo mật và truy cập volume  
> **Trọng tâm:** cách SELinux quyết định một tiến trình container có được đọc/ghi volume, vì sao quyền Unix đúng vẫn có thể bị từ chối, cách thiết kế nhãn và gỡ lỗi an toàn trên Docker/Kubernetes.

## 1. Mục tiêu học tập

Trong Linux, một container có thể đang chạy bằng đúng UID, sở hữu đúng thư mục và vẫn gặp lỗi `Permission denied` khi đọc hoặc ghi một volume. Nguyên nhân có thể đến từ **SELinux**: kernel kiểm tra không chỉ quyền sở hữu file mà cả **nhãn bảo mật của tiến trình và tài nguyên**, đối chiếu với policy đang áp dụng.

Sau bài học, người học có thể:

1. Phân biệt kiểm soát truy cập tùy ý **DAC** (UID/GID, quyền `rwx`, ACL) với kiểm soát truy cập bắt buộc **MAC** của SELinux.
2. Đọc và giải thích nhãn `user:role:type:level`; nhận diện **process domain**, **file type**, **MLS/MCS level**.
3. Giải thích cách **Type Enforcement (TE)** và **MCS categories** tác động đến khả năng container truy cập volume.
4. Phân biệt ba trạng thái **Enforcing**, **Permissive**, **Disabled** và cách kiểm tra trạng thái thực.
5. Giải thích khác biệt của Docker/Podman bind mount **`:z` và `:Z`**, cùng hậu quả của relabel dữ liệu host.
6. Phân biệt **bind mount**, **named volume**, **emptyDir/PVC/CSI volume**, **hostPath** và các điều kiện SELinux áp dụng.
7. Đọc Kubernetes `securityContext.seLinuxOptions`, phân biệt SELinux labels với `runAsUser`, `fsGroup`, `readOnlyRootFilesystem` và `volumeMounts.readOnly`.
8. Đọc một bản ghi **AVC denial**, xác định subject, object, permission, class, trạng thái enforcement và nguyên nhân khả dĩ.
9. Thực hành quan sát, thử nghiệm mount **trên đường dẫn lab riêng**, xác minh quyền, nhãn và kết quả, không tắt SELinux toàn cục để vượt lỗi.
10. Thiết kế quy trình hardening, giám sát, xử lý sự cố volume và kiểm soát ngoại lệ trong DevSecOps.

**Thông điệp chính:** *container isolation không chỉ là PID namespace và user không phải root*. Khi Linux host có SELinux đang enforce và policy phù hợp, SELinux là một lớp kernel giúp giới hạn những tài nguyên mà process đã bị chiếm quyền vẫn có thể truy cập. Tuy nhiên, SELinux cũng không thay thế cập nhật image/kernel, bảo vệ secrets, RBAC, NetworkPolicy hoặc quyền của container runtime.

## 2. Vấn đề thực tế: UID đúng mà vẫn không ghi được volume

Giả sử dịch vụ `upload-api` dùng container chạy UID 10001, mount thư mục host `/srv/uploads` tại `/uploads`, cần tạo file mới để xử lý ảnh. Quản trị viên đã xác nhận thư mục đủ quyền ghi theo UID/GID, nhưng ứng dụng vẫn nhận:

```text
open /uploads/item.tmp: permission denied
```

Có ít nhất **bốn nhóm nguyên nhân** cần tách riêng:

| Lớp kiểm soát | Câu hỏi cần xác minh | Ví dụ |
|---|---|---|
| **DAC** | UID/GID, ACL, quyền directory có cho phép ghi/tìm kiếm không? | Directory thuộc UID khác, mode `0755` |
| **Mount** | Volume được mount read-only, filesystem read-only hoặc có lỗi backend không? | `readOnly: true`, bind `:ro`, NFS export |
| **SELinux MAC** | Process label và file label có được policy cho phép tương tác không? | `container_t` bị từ chối ghi file có type `user_home_t` |
| **Môi trường runtime** | Container có user namespace mapping, mount namespace, CSI driver hoặc policy khác ảnh hưởng không? | UID mapping, volume permissions, storage driver |

Lỗi cuối cùng hiển thị cho ứng dụng có thể giống nhau. Đổi mode thành `777` không khắc phục một **SELinux denial**; ngược lại, sửa SELinux label không làm một user không có quyền DAC tự nhiên ghi được.

### 2.1. Mô hình hai cửa kiểm soát

```mermaid
flowchart TD
    A["Process container muốn đọc/ghi file volume"] --> B["Kiểm tra đường dẫn, mount, DAC/ACL và các điều kiện kernel"]
    B --> C{"Các điều kiện này cho phép?"}
    C -->|"Không"| X["Từ chối, điều tra DAC/mount"]
    C -->|"Có"| D["SELinux: subject label + object label + permission + policy"]
    D --> E{"MAC policy cho phép?"}
    E -->|"Không trong Enforcing"| Y["Từ chối, có thể sinh AVC audit"]
    E -->|"Có"| Z["Thao tác có thể tiếp tục"]
```

Sơ đồ mang tính khái niệm; trong kernel có nhiều kiểm tra và thứ tự chính xác tùy đường thực thi. Một truy cập thành công phải thỏa **tất cả** điều kiện liên quan. Do vậy không nên chỉ nhìn một lớp rồi kết luận ranh giới đã an toàn.

## 3. SELinux là gì?

### 3.1. Security-Enhanced Linux và MAC

**SELinux (Security-Enhanced Linux)** là một Linux Security Module (LSM) triển khai **Mandatory Access Control**. Chính sách SELinux được kernel dùng để xác định hành động của một chủ thể (subject) đối với một đối tượng (object) có được cho phép hay không.

- **Subject** thường là một tiến trình, mang một **security context**.
- **Object** có thể là file, directory, socket, filesystem object hoặc tài nguyên khác được kernel gán nhãn/kiểm soát.
- **Policy** mô tả quan hệ được phép giữa domain/type/permission/level.
- **Kernel** thực thi kiểm soát, kể cả khi process đang chạy UID 0, nếu process đó nằm trong domain bị giới hạn.

SELinux kiểm soát cả các hành động không liên quan volume; bài này nhấn vào **quyền truy cập dữ liệu từ container**, nơi sai nhãn thường tạo ra sự cố phổ biến.

### 3.2. Phân biệt SELinux với AppArmor, seccomp và namespaces

| Cơ chế | Trả lời câu hỏi | Có thay thế SELinux không? |
|---|---|---|
| **SELinux** | Domain/nhãn nào được phép thao tác loại tài nguyên nào, với permission nào? | Chính cơ chế đang học |
| **AppArmor** | Profile/path-based policy giới hạn những hành vi được phép của process | Là một phương án MAC khác; cách biểu diễn policy khác |
| **Seccomp** | Process được thực hiện những system call nào? | Không kiểm soát đầy đủ quan hệ process-label ↔ file-label |
| **UID/GID + DAC/ACL** | Danh tính và permission theo chủ sở hữu/group/others là gì? | Cần cùng thỏa điều kiện với MAC |
| **Namespaces** | Process nhìn thấy namespace/mount/process/network nào? | Không tự kiểm soát mọi file được mount |
| **Cgroups** | Workload sử dụng CPU/RAM/PIDs ở mức nào? | Không quyết định file access |
| **User namespace/rootless** | UID/GID trong container ánh xạ ra host và daemon chạy với quyền nào? | Không tạo SELinux allow rule |
| **NNP** | `execve()` có thể mang lại đặc quyền mới không? | Không quyết định process được ghi một type file |

**Ví dụ:** một process `container_t` với UID 0 và capability phù hợp có thể vẫn bị SELinux ngăn ghi một file chứa nhãn ngoài phạm vi policy. Ngược lại, nếu process không có DAC write, cho phép trong SELinux policy **không cấp thay** quyền DAC.

### 3.3. Vì sao SELinux quan trọng đối với DevSecOps?

- Giới hạn phạm vi file/volume mà ứng dụng bị RCE có thể truy cập.
- Tách biệt dữ liệu của các workload ngay cả khi host có chung kernel và chúng dùng các thư mục bind mount.
- Giúp phát hiện **đường truy cập file** vượt policy mong đợi qua audit/AVC.
- Buộc pipeline/deployment mô tả rõ các yêu cầu volume, dữ liệu và policy runtime.
- Tăng sức mạnh mô hình **defense in depth** cùng non-root, capabilities, seccomp, signed image, SBOM, registry và runtime monitoring.

**Không nên coi SELinux là “bảo vệ tuyệt đối khỏi container escape”**. Những lỗi kernel, đặc quyền được cấp rộng, daemon socket, Kubernetes token, policy thiếu chặt hoặc SELinux bị vô hiệu hóa vẫn tạo rủi ro.

## 4. Cấu trúc nhãn bảo mật SELinux

### 4.1. `user:role:type:level`

Một security context thường có dạng:

```text
SELinux user : role : type/domain : MLS/MCS level
  system_u   : system_r : container_t : s0:c123,c456
```

Đối với file/volume, ví dụ minh họa:

```text
system_u:object_r:container_file_t:s0:c123,c456
```

Các tên type và category trong ví dụ mang tính **minh họa theo một số policy container phổ biến**. Tên thực tế có thể khác theo distro, phiên bản `container-selinux`, runtime và chính sách custom.

| Thành phần | Ý nghĩa | Cách đọc khi điều tra |
|---|---|---|
| SELinux **user** | Danh tính trong hệ thống SELinux, không nhất thiết trùng Linux UID | `system_u`, `unconfined_u` theo policy |
| **Role** | Vai trò trong mô hình SELinux, tham gia ràng buộc chuyển domain | `system_r` thường thấy ở process hệ thống; `object_r` ở file |
| **Type / domain** | Thành phần trung tâm của Type Enforcement | `container_t` của process, `container_file_t` của object là ví dụ |
| **Level** | Mức sensitivity và tập category (MLS/MCS) | `s0` hoặc `s0:c123,c456` |

Đối với workload container, cần ưu tiên xem **type/domain** và **level/categories**. Tuy nhiên không bỏ qua user/role nếu đang điều tra policy có ràng buộc theo role hoặc MLS.

### 4.2. Process domain và file type

Trong SELinux Type Enforcement:

- **Domain** là type được dùng cho subject/process.
- **File type** là type gắn cho file/directory/socket/object.
- Policy quyết định domain có thể thực hiện permission như `read`, `write`, `create`, `search`, `getattr`, `append`, `execute` đối với class object tương ứng hay không.

Ví dụ mô hình:

```text
Process: system_u:system_r:container_t:s0:c123,c456
File A:  system_u:object_r:container_file_t:s0:c123,c456
File B:  unconfined_u:object_r:user_home_t:s0
```

Policy container của host có thể cho phép process đọc File A và từ chối thao tác với File B. Không nên xem hai nhãn type trên là bảo đảm kết quả khi chưa biết **policy và DAC đang có hiệu lực**.

### 4.3. MCS categories giúp tách workload

**MCS (Multi-Category Security)** thường được container runtimes sử dụng để tạo thêm ranh giới giữa các container có cùng domain/type.

Ví dụ:

| Workload | Nhãn process minh họa | Nhãn volume riêng |
|---|---|---|
| A | `container_t:s0:c101,c202` | `container_file_t:s0:c101,c202` |
| B | `container_t:s0:c303,c404` | `container_file_t:s0:c303,c404` |
| Volume được chia sẻ | Phụ thuộc chính sách/runtimes | Nhãn chia sẻ được phép tương ứng |

Hai process đều có type `container_t` nhưng thuộc **category set khác nhau**. Policy MCS có thể ngăn workload A truy cập tài nguyên chỉ dành cho B dù type file là kiểu dành cho container.

**Điều cần nhớ:** category không phải đường dẫn; nó là một phần security label được kernel/policy dùng để phân định. Các số `c101,c202` là ví dụ, không phải số cần gán thủ công cho mọi Pod.

### 4.4. MLS khác MCS như thế nào?

- **MLS (Multi-Level Security):** mô hình phân cấp độ nhạy và category, có quy tắc kiểm soát luồng thông tin theo policy MLS.
- **MCS:** thường dùng category để phân tách miền dữ liệu/đối tượng ở cùng sensitivity, đặc biệt trong mô hình container phổ biến.

Nhiều host chạy SELinux **targeted policy** và container runtimes sử dụng mức `s0` kèm categories MCS. Không mặc định mọi cài đặt SELinux đều dùng cùng policy hoặc cấp category theo cùng thuật toán.

## 5. SELinux đang hoạt động ở chế độ nào?

### 5.1. Enforcing, Permissive, Disabled

| Trạng thái | Hành vi | Ý nghĩa khi điều tra |
|---|---|---|
| **Enforcing** | SELinux policy được thực thi; truy cập bị policy từ chối sẽ không được cho qua | Môi trường phù hợp để kiểm chứng enforcement |
| **Permissive** | Thường ghi nhận vi phạm policy nhưng không chặn vì SELinux; các lớp kiểm soát khác vẫn có hiệu lực | Hữu ích trong điều tra có kiểm soát, không phải trạng thái production nên để mặc định |
| **Disabled** | SELinux không thực thi chính sách; khả năng label/audit có thể không sẵn có theo môi trường | Không được tuyên bố isolation từ SELinux đang hoạt động |

Một số hệ thống có thể cấu hình **permissive cho domain cụ thể** trong khi toàn hệ thống đang enforcing. Vì thế `getenforce` trả `Enforcing` chưa đủ kết luận **mọi domain** đều bị enforce theo cùng cách; cần xem policy thực tế khi có nghi vấn.

### 5.2. Lệnh quan sát trên host Linux

```bash
getenforce
sestatus
```

Đầu ra ví dụ:

```text
Enforcing
```

`sestatus` có thể hiển thị trạng thái hiện tại, mode trong config và loại policy. Nếu lệnh không tồn tại hoặc báo disabled, hãy xác minh distro/host. Trên Docker Desktop/WSL2, **máy nơi bạn chạy shell không nhất thiết là Linux host của Docker daemon**; không được coi kết quả thiếu SELinux ở Windows là bằng chứng workload Linux đang được SELinux bảo vệ.

### 5.3. Vì sao không nên dùng `setenforce 0` để sửa lỗi volume?

Chuyển toàn host sang Permissive có thể làm nhiều denial không còn chặn, che đi sai nhãn, giảm bảo vệ của các workload khác và tạo sai khác lớn với production. Nó cũng không sửa nguyên nhân gốc là policy, label hay mount.

Thứ tự xử lý đúng:

1. Kiểm tra DAC, ACL, mount mode và path.
2. Kiểm tra SELinux state, process/file context.
3. Đọc AVC để biết **quyền nào** bị từ chối đối với **object nào**.
4. Kiểm tra cấu hình relabel volume và policy hợp lệ.
5. Sửa đúng nhãn/kiến trúc/policy trong phạm vi nhỏ rồi kiểm chứng.

Không khuyến nghị tắt SELinux, chạy `--privileged`, `--security-opt label=disable` hoặc `chmod 777` như cách chữa chung.

## 6. SELinux quyết định quyền truy cập một volume thế nào?

### 6.1. Hai nhãn cần ghép

Khi process container truy cập file được mount, kernel xét nhiều điều kiện, trong đó có:

- **Subject context**: process domain và MCS category.
- **Target context**: nhãn của file hoặc directory trong volume.
- **Object class**: `file`, `dir`, `lnk_file`, `sock_file` hoặc class khác.
- **Requested permission**: ví dụ `open`, `read`, `write`, `create`, `search`.
- **SELinux policy** và trạng thái enforcement.
- **DAC/ACL/mount/namespace** cùng các điều kiện kernel khác.

Ví dụ dữ liệu trên một directory có thể cần cả quyền `search` trên directory cha và quyền `read` đối với file. Vì vậy AVC báo denied `search` trên `dir` không đồng nghĩa file đích có type sai; cần kiểm tra **cả cây đường dẫn**.

### 6.2. Bảng kết quả khái niệm

| Process label | Volume/file label | DAC/mount | SELinux | Kết quả khái niệm |
|---|---|---|---|---|
| `container_t:s0:c10,c20` | `container_file_t:s0:c10,c20` | Đủ quyền | Policy cho phép | Có thể đọc/ghi theo operation |
| `container_t:s0:c10,c20` | `container_file_t:s0:c30,c40` | Đủ quyền | MCS không cho phép | Bị từ chối do MAC |
| `container_t:s0:c10,c20` | `user_home_t:s0` | Đủ quyền | Type policy không cho phép | Bị từ chối do MAC |
| `container_t:s0:c10,c20` | `container_file_t:s0:c10,c20` | Không đủ DAC write | Policy cho phép write | Vẫn không ghi được |
| `container_t:s0:c10,c20` | Nhãn phù hợp | Mount `ro` | Policy cho phép | Vẫn không ghi được |
| Domain không bị confinement hiệu lực | Nhãn bất kỳ | Phụ thuộc | Có thể lỏng hơn | Không được suy ra đã an toàn |

Các kết quả là **ví dụ giả định về policy**. Trên host thật, cần xác minh policy và điều kiện operation tương ứng.

### 6.3. Vì sao `chmod 777` không sửa SELinux denial?

`chmod` thay đổi Unix permission bits; nó không đổi SELinux security context. Nếu SELinux vẫn từ chối `container_t` ghi `user_home_t`, việc cấp world-writable chỉ mở rộng DAC mà **không giải quyết MAC**.

Tương tự, `chown` làm thay UID/GID chứ không thay type/categories. Khi thấy Permission denied, hãy xác định **lớp nào đã từ chối** trước khi chỉnh.

## 7. Quan sát SELinux context của tiến trình và file

### 7.1. Host: xem process và đường dẫn

Trên Linux host đã cài công cụ SELinux:

```bash
getenforce
sestatus
ps -eZ | head
ls -Zd /tmp
ls -Zd /var
```

Trong đầu ra `ps -eZ`, context thường ở cột đầu. Với đường dẫn, `ls -Zd` hiển thị nhãn của **chính directory**, thay vì liệt kê mọi nội dung.

Có thể cần đọc thêm:

```bash
# Ví dụ thay bằng đường dẫn lab hiện có.
ls -Z /path/to/lab-directory
stat -c '%U:%G %a %n' /path/to/lab-directory
```

Trong thực hành, không chọn thư mục hệ thống để đổi label; chỉ **quan sát** khi chưa xác nhận quyền quản trị và phạm vi thay đổi.

### 7.2. Trong container: xem nhãn process

Khi SELinux/LSM interface sẵn có, có thể kiểm tra:

```bash
id
cat /proc/self/attr/current
grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):' /proc/self/status
```

Ví dụ context trả về có thể giống:

```text
system_u:system_r:container_t:s0:c101,c202
```

Tùy kernel/runtime, file `/proc/self/attr/current` có thể biểu thị context LSM theo hình thức khác, hoặc không đọc được. **Không nên hardcode** tên type/category làm giá trị mong đợi trên mọi distro.

### 7.3. Kiểm tra cả hai đầu của đường truy cập

Để hiểu một denial, ghi lại tối thiểu:

| Bằng chứng | Ví dụ lệnh/nguồn | Mục đích |
|---|---|---|
| SELinux mode | `getenforce`, `sestatus` | Policy đang enforce hay không |
| Process context | `ps -eZ`, `/proc/<pid>/attr/current` | Subject domain/category |
| File/directory context | `ls -Zd`, `ls -Z` | Target type/category |
| DAC/ACL | `id`, `stat`, `getfacl` khi có | Quyền sở hữu và ACL |
| Mount mode | Docker inspect, `findmnt`, Pod volumes | Read-only, bind, PVC, hostPath |
| Denial audit | `ausearch`/`journalctl` | Permission và object bị từ chối |
| Runtime/policy | Docker/Pod inspect, SELinux policy version | Nguồn cấu hình và hạn chế |
| Kết quả thử lại | Lệnh đọc/ghi hợp lệ trên lab | Kiểm chứng hiệu quả thay đổi |

## 8. Docker/Podman bind mount và cơ chế relabel

### 8.1. Vì sao bind mount dễ gặp lỗi?

Bind mount đưa một **đường dẫn host có sẵn** vào container. File trên host đã có nhãn SELinux riêng phù hợp với mục đích ban đầu của nó, ví dụ nhãn file trong home directory. Policy của container có thể không cho phép domain container truy cập loại dữ liệu đó.

Cấu hình mount đúng theo Docker **chưa bảo đảm** SELinux label phù hợp; engine có thể yêu cầu relabel hoặc người triển khai phải chọn cơ chế volume khác.

### 8.2. `:z` — nhãn dùng chung cho nhiều container

Ví dụ cú pháp Docker/Podman:

```bash
docker run --rm \
  -v /path/owned-by-lab:/data:ro,z \
  busybox:1.36 cat /data/hello.txt
```

`:z` yêu cầu runtime **relabel nội dung nguồn** theo hướng chia sẻ, để các container có chính sách phù hợp có thể sử dụng volume đó.

**Khi cân nhắc `:z`:**

- Thư mục thật sự được thiết kế để nhiều container đáng tin cậy cùng truy cập.
- Có quyền filesystem/ownership và mount mode phù hợp.
- Chấp nhận rằng SELinux label được thay đổi trên **host**, không chỉ trong container.
- Dữ liệu không nằm trong đường dẫn hệ thống hoặc dữ liệu nhạy cảm chưa được phê duyệt để relabel.
- Chấp nhận bề mặt chia sẻ rộng hơn so với nhãn riêng.

`:z` không tự tạo authorization ứng dụng; nếu các container được phép đọc volume chung, cần bảo vệ dữ liệu và quyền ứng dụng bổ sung.

### 8.3. `:Z` — nhãn riêng theo workload/container

```bash
docker run --rm \
  -v /path/owned-by-lab:/data:ro,Z \
  busybox:1.36 cat /data/hello.txt
```

`:Z` yêu cầu runtime relabel theo hướng **riêng tư**, thường gắn type dành cho container và categories phù hợp với context của container đích.

Hệ quả đáng chú ý:

- Một container khác có category khác có thể bị từ chối truy cập cùng nội dung, ngay cả khi **DAC cho phép**.
- Nếu cùng đường dẫn bị relabel lại cho một container khác bằng `:Z`, container trước đó có thể **mất quyền SELinux** truy cập volume.
- Việc chia sẻ cùng một volume giữa nhiều container/Pod cần được thiết kế theo ngữ cảnh vận hành; không cứ thêm `:Z` vào mọi nơi là đúng.

### 8.4. Bảng so sánh `:z`, `:Z`, mount chỉ đọc

| Tùy chọn / cơ chế | Điều thay đổi | Khi nên dùng | Cảnh báo |
|---|---|---|---|
| Không relabel | Giữ nhãn hiện có của nguồn | Dữ liệu đã có label/policy phù hợp, hoặc volume được driver quản lý | Có thể bị SELinux deny khi host label không phù hợp |
| **`:z`** | Relabel nguồn theo hướng chia sẻ | Nhiều container tin cậy cùng dùng dữ liệu | Tăng phạm vi chia sẻ theo nhãn, vẫn cần DAC và policy |
| **`:Z`** | Relabel nguồn theo nhãn riêng của container/workload | Dữ liệu chỉ dành cho một nhóm runtime được thiết kế chung context | Reuse/relabel lại có thể phá truy cập của container khác |
| **`:ro` / `readOnly`** | Ngăn ghi theo mount | Dữ liệu chỉ cần đọc | Không tự sửa nhãn SELinux và không ngăn đọc nhạy cảm |
| **`:rw`** | Mount có khả năng ghi | Workload thật sự cần sửa dữ liệu | Không tự cấp DAC hoặc MAC write |
| **Volume driver riêng** | Driver/runtime quản lý data path | Dữ liệu bền vững | Quyền SELinux tùy driver, filesystem, host và cách mount |

Có thể phối hợp read-only với relabel, ví dụ `:ro,Z` hoặc `:ro,z` trên cơ chế hỗ trợ. **Lưu ý đặc biệt:** dù mount *bên trong container* là read-only, quá trình runtime **relabel nguồn host trước khi mount** vẫn có thể thay đổi SELinux extended attributes trên host.

### 8.5. Phân biệt Docker named volume

Docker **named volume** thường được engine quản lý tại khu vực lưu trữ của daemon. Nó có cơ chế ownership/labeling khác bind mount trực tiếp từ thư mục tùy ý. Không nên mặc định mọi named volume đã sẵn sàng cho mọi UID/container.

Kiểm tra:

```bash
docker volume ls
docker volume inspect <volume-name>
```

Nhớ thay placeholder bằng tên volume lab thực. Ngoài SELinux, permission của dữ liệu mới/tái sử dụng và cách ứng dụng ghi vẫn cần phù hợp.

### 8.6. Môi trường không hỗ trợ relabel

Một số filesystem, network filesystem, Docker Desktop setup, rootless engine hoặc cấu hình driver có thể:

- Không lưu được extended attribute `security.selinux`.
- Dùng nhãn cố định bởi mount context hoặc driver.
- Từ chối relabel vì thiếu quyền hoặc filesystem read-only.
- Có cách ánh xạ path giữa host và VM khiến lệnh host `ls -Z` không phản ánh đúng nơi daemon hoạt động.

**Không cố khắc phục bằng `--privileged` hoặc vô hiệu hóa SELinux ngay lập tức.** Hãy kiểm tra filesystem/volume driver, nơi engine chạy, hỗ trợ security label và phương án quản lý dữ liệu tương thích.

## 9. Rủi ro từ việc relabel sai thư mục host

### 9.1. Relabel là thay đổi bền trên nguồn dữ liệu

Cơ chế `:z` và `:Z` trên bind mount có thể thay **SELinux label của file và thư mục trên host**, bao gồm các mục con theo cách runtime thực hiện. Các nhãn đó có thể tồn tại sau khi container dừng.

Khi relabel đường dẫn hệ thống như `/etc`, `/var`, `/home` toàn bộ hoặc đường dẫn có ứng dụng host đang sử dụng, dịch vụ host có thể mất quyền truy cập dữ liệu do type bị thay đổi. Đây là hậu quả vận hành nghiêm trọng, **ngay cả khi mục tiêu chỉ là làm cho container đọc được file**.

### 9.2. Nguyên tắc an toàn khi chọn source path

- Chỉ dùng **thư mục lab riêng, rỗng hoặc chứa dữ liệu giả** cho thử nghiệm relabel.
- Không dùng thư mục gốc, system directories, home directory nguyên cây hoặc dữ liệu production làm source `:Z`.
- Xác nhận chính xác đường dẫn trước khi chạy container; tránh biến shell rỗng dẫn tới mount nhầm.
- Tách dữ liệu **share** và **private** thành đường dẫn/volume khác nhau.
- Tài liệu hóa ai sở hữu source directory, loại dữ liệu, container nào được phép dùng.
- Khi cần khôi phục label, đối chiếu file-context policy trước khi dùng `restorecon`; không xóa bừa nhãn của dữ liệu được quản lý bởi runtime.

### 9.3. `chcon`, `semanage fcontext` và `restorecon` khác nhau

| Công cụ | Vai trò | Điểm cần lưu ý |
|---|---|---|
| `chcon` | Thay SELinux context của file/directory hiện tại | Thay đổi thủ công có thể bị `restorecon` ghi đè nếu không khớp file-context policy |
| `semanage fcontext` | Đăng ký rule file-context bền vững cho đường dẫn theo policy host | Cần quyền quản trị, nên review phạm vi regex |
| `restorecon` | Áp lại context mặc định theo các rule file-context đang có | Có thể thay nhãn MCS được runtime cấp cho volume đang sử dụng |
| Relabel `:z` / `:Z` | Runtime điều chỉnh label cho bind mount được yêu cầu | Có thể ảnh hưởng nhãn trên host và các container cùng dùng đường dẫn |

Ví dụ mang tính **minh họa quản trị lâu dài**, không chạy trên host chưa được phép quản lý:

```bash
# Ví dụ cho thư mục dữ liệu chuyên dụng, KHÔNG áp dụng lên hệ thống chung.
sudo semanage fcontext -a -t container_file_t '/srv/my-container-data(/.*)?'
sudo restorecon -RFv /srv/my-container-data
```

**Giới hạn:** rule này xử lý **type** mặc định của path theo policy; không tự giải quyết việc cần **MCS category riêng** cho từng workload. Nếu runtime đang sử dụng nhãn riêng `:Z`, chạy `restorecon` bất cẩn có thể làm mất category cần thiết. Tên type phải được xác nhận theo policy/distro.

### 9.4. Đừng dùng `audit2allow` như nút sửa lỗi tự động

`audit2allow` có thể giúp đọc và đề xuất rule từ AVC logs, nhưng nó cũng có thể tạo rule **quá rộng** nếu áp toàn bộ denial mà không hiểu mục đích.

Trước khi cân nhắc custom policy:

1. Xác nhận đây là truy cập được nghiệp vụ cho phép, không phải hành vi đáng ngờ.
2. Kiểm tra path, DAC, type, MCS, volume lifecycle.
3. Ưu tiên **nhãn đúng / mount đúng / workflow đúng** nếu cấu hình đã sai.
4. Chỉ mở rộng policy với quyền nhỏ nhất sau review bảo mật và kiểm thử.
5. Theo dõi audit để xác nhận rule không mở quyền cho dữ liệu ngoài phạm vi.

## 10. Kubernetes: SELinux context của Pod và volume

### 10.1. Vị trí `seLinuxOptions`

Kubernetes hỗ trợ cấu hình `seLinuxOptions` trong `securityContext` của **Pod** hoặc **container** theo API của môi trường Linux phù hợp.

Ví dụ trường liên quan:

```yaml
spec:
  securityContext:
    seLinuxOptions:
      type: container_t
  containers:
    - name: app
      image: example.invalid/app:illustration-only
```

Đây là **đoạn trích để đọc cấu trúc**, chưa phải Pod hoàn chỉnh và không nên triển khai nếu chưa xác minh policy/runtime của node hỗ trợ type đã chỉ định.

Các trường có thể gặp gồm:

- `user`
- `role`
- `type`
- `level`

Việc **gán thủ công** level/category, ví dụ `s0:c123,c456`, có thể gây trùng phạm vi, xung đột policy hoặc ảnh hưởng volume. Đối với workload thông thường, nên để cơ chế orchestrator/runtime phân bổ nhãn theo mặc định an toàn nếu không có yêu cầu chính sách cụ thể.

### 10.2. Nhãn process, nhãn volume và MCS trong Pod

Kubelet, container runtime và volume subsystem có thể phối hợp gán SELinux context phù hợp cho process và dữ liệu được mount. Khi nhiều container cùng Pod dùng cùng volume, mục tiêu là giữ quyền truy cập cần thiết trong Pod mà vẫn hạn chế tác động tới workload khác theo policy.

Cần phân biệt:

1. **Process securityContext:** domain/categories của tiến trình.
2. **Filesystem label:** nhãn hiện tại hoặc nhãn được áp khi mount volume.
3. **Mount access mode:** read-only, read-write, loại volume và lifecycle.
4. **DAC/`fsGroup`:** ownership/group permissions, khác với SELinux policy.
5. **Runtime/CSI support:** driver và phiên bản Kubernetes quyết định cách áp nhãn đối với từng loại volume.

Không mặc định `seLinuxOptions` tại Pod làm mọi PVC từ mọi CSI driver có cùng hành vi labeling.

### 10.3. `fsGroup` không thay thế SELinux

Kubernetes cho phép `fsGroup` để quản lý một phần quyền theo nhóm đối với volume được hỗ trợ. Nó giúp process có group tương ứng truy cập file khi DAC cho phép.

Ví dụ:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
```

Điều này **không đồng nghĩa** SELinux level và type đã phù hợp. Ngược lại, SELinux label đúng không sửa được tình huống volume không có quyền write cho group/UID theo DAC.

Hành vi `fsGroup` phụ thuộc loại volume/CSI driver; một số trường hợp kubelet đổi ownership/permissions, một số trường hợp CSI driver tự xử lý. Không dựa vào một phép kiểm tra đơn lẻ cho mọi driver.

### 10.4. SELinux labeling với CSI/PersistentVolume

Với PVC/CSI volumes, có thể tồn tại các cách áp SELinux label khác nhau: **relabel các file**, **dùng mount options hỗ trợ context**, hoặc cơ chế do storage driver và tính năng Kubernetes tương ứng quyết định.

Các yếu tố cần xem:

- Node chạy SELinux **enforcing** và policy phù hợp không?
- Volume có hỗ trợ lưu **SELinux xattrs** hoặc mount context không?
- CSI driver hỗ trợ các tính năng labeling liên quan không?
- Access mode của volume là gì, có nhiều Pod đồng thời dùng cùng dữ liệu không?
- Có xung đột **category/level** giữa các Pod cùng mount không?
- Hành vi relabel khi Pod được tạo/xóa/di chuyển node có được thử trên lab không?

**Rủi ro nổi bật:** một volume được chia sẻ giữa nhiều Pod cần thiết kế nhãn phù hợp với phạm vi chia sẻ. Đặt thủ công category riêng ở từng Pod hoặc relabel không có kế hoạch có thể gây denial, tăng thời gian mount hoặc phá quyền truy cập của Pod khác.

### 10.5. `hostPath` tăng rủi ro

`hostPath` gắn một đường dẫn host vào Pod, nên:

- Có thể làm lộ dữ liệu/node nếu quyền cho phép.
- Nhãn host có thể không phù hợp với process container.
- Các thay đổi nhãn trên host có thể ảnh hưởng tác vụ khác.
- Không phải giải pháp mặc định để chuyển dữ liệu giữa các Pod.

Ưu tiên volume đúng loại và quyền tối thiểu. Với môi trường production, policy admission thường cần **hạn chế hoặc cấm `hostPath`** cho workload nghiệp vụ.

### 10.6. SELinux và Pod Security Standards

**Pod Security Standards (PSS)** có các quy định liên quan một số giá trị SELinux type được phép, đồng thời giới hạn privileged, host namespaces và các quyền container khác theo profile. PSS **không thay** nội dung SELinux policy của host và cũng không tự bảo đảm volume label đúng.

Cần kiểm tra ba lớp độc lập:

- **Manifest/policy admission** có chấp nhận các trường `securityContext` không?
- **Runtime/host** có áp SELinux domain và category như thiết kế không?
- **Volume thực tế** có label, DAC, access mode cho phép hành động nghiệp vụ không?

Một manifest được admit vẫn có thể gặp lỗi `Permission denied` sau khi Pod chạy.

## 11. Ví dụ Pod ít đặc quyền với volume ghi tạm

Ví dụ dưới đây là Pod **lab** để phân biệt các lớp bảo vệ. Nó sử dụng `emptyDir`, tránh bind mount host vào container và để runtime áp SELinux labeling theo cấu hình mặc định:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: selinux-volume-lab
  namespace: lab
  labels:
    app: selinux-volume-lab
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
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          id
          cat /proc/self/attr/current 2>/dev/null || true
          touch /work/probe
          sleep 300
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: work
      emptyDir: {}
```

**Ý nghĩa:**

- `runAsUser` và `runAsGroup` đặt danh tính.
- `fsGroup` phục vụ quyền group trên volume được hỗ trợ; không phải SELinux context.
- `seccompProfile`, `allowPrivilegeEscalation` và capability drop giới hạn quyền kernel ở các chiều khác nhau.
- `readOnlyRootFilesystem` chặn ghi rootfs; **`/work` vẫn là volume writable**.
- `automountServiceAccountToken: false` loại bỏ token tự động mount khi ứng dụng không cần Kubernetes API.
- Không dùng hostPath, Docker socket hay privileged.
- SELinux context do node/runtime cấp theo policy; không cứng hóa category vào ví dụ.

**Điều cần kiểm chứng:** việc tạo file `/work/probe` có thể bị từ chối bởi DAC, SELinux, volume/driver hoặc policy của cluster. Đọc events/logs và kiểm tra nguyên nhân trước khi sửa cấu hình. Lệnh `cat /proc/self/attr/current` có thể không trả SELinux context trong môi trường không hỗ trợ.

## 12. Tương tác giữa các lớp quyền của volume

### 12.1. Ví dụ “đúng MAC, sai DAC”

Giả sử file trong volume có type/category SELinux hợp lệ, nhưng thuộc root với mode `0600`. Container chạy UID 10001 không phải owner và không nằm trong nhóm phù hợp.

Khi process muốn đọc file:

- SELinux có thể cho phép process domain đọc object type.
- DAC vẫn không cho UID 10001 quyền đọc.
- Thao tác thất bại.

Giải pháp phù hợp là xem **ownership/ACL hoặc thiết kế cách cấp file**, tránh tắt SELinux.

### 12.2. Ví dụ “đúng DAC, sai MAC”

File thuộc UID 10001, mode `0640` và process có quyền đọc theo DAC, nhưng file được gắn type `user_home_t` trong khi container domain bị policy cấm đọc.

- Quyền Unix phù hợp.
- SELinux có thể từ chối.
- `chmod 777` không giải quyết nguyên nhân MAC.

Hướng xử lý: chuyển dữ liệu sang volume được quản lý hoặc relabel **đúng thư mục lab/ứng dụng** theo policy, sau đó kiểm tra AVC và thử lại.

### 12.3. Ví dụ “đúng DAC/MAC, mount read-only”

File và process label phù hợp, permission đủ ghi, nhưng volume được mount `ro`.

- SELinux có thể cho phép ghi theo policy.
- Kernel mount vẫn không cho ghi.
- Kết quả có thể là lỗi filesystem read-only hoặc permission tùy đường gọi.

Không chỉnh label để “sửa” lỗi mount mode. Nếu ứng dụng thực sự cần ghi, thiết kế writable volume có phạm vi và quyền phù hợp.

### 12.4. Ví dụ “type đúng nhưng MCS không khớp”

Process A và process B dùng cùng domain `container_t` nhưng được cấp category khác nhau. Volume bị relabel `:Z` cho B, trong khi A vẫn cần dữ liệu đó.

- Type có thể đều là kiểu cho container.
- Category của volume giờ khớp B và không còn phù hợp với A.
- A bị denial dù DAC và mount vẫn unchanged.

Cách xử lý là **thiết kế lại nhu cầu chia sẻ volume**, không phải thêm capability hoặc privileged.

## 13. Gỡ lỗi AVC: đọc bằng chứng trước khi thay policy

### 13.1. AVC là gì?

**Access Vector Cache (AVC)** là cơ chế cache quyết định truy cập của SELinux. Khi có thao tác bị từ chối theo policy, hệ thống có thể ghi **AVC denial** vào audit logs nếu auditing và policy cho phép ghi nhận.

Một dòng log **minh họa**:

```text
type=AVC msg=audit(1700000000.123:501): avc: denied { write } for pid=2845 comm="upload-api" name="uploads" scontext=system_u:system_r:container_t:s0:c101,c202 tcontext=unconfined_u:object_r:user_home_t:s0 tclass=dir permissive=0
```

Không cần dùng timestamp/PID thật từ ví dụ làm dấu hiệu nhận diện.

### 13.2. Cách đọc một AVC denial

| Trường | Ý nghĩa |
|---|---|
| `denied { write }` | Operation/permission bị từ chối theo policy |
| `pid=2845` | PID ghi trong sự kiện, cần đối chiếu node và thời điểm |
| `comm="upload-api"` | Command/process name, không phải danh tính đủ để kết luận |
| `name="uploads"` | Object/directory liên quan; có thể cần path đầy đủ từ event khác |
| `scontext=...container_t...` | Context của subject/process |
| `tcontext=...user_home_t...` | Context của target object |
| `tclass=dir` | Object class là directory |
| `permissive=0` | Denial được thực thi theo ngữ cảnh log; đối chiếu mode thực tế |

Trường `scontext`, `tcontext`, `tclass` và denied permission là **bốn dữ kiện cốt lõi** khi phân tích rule. Đừng khẳng định đây là lỗi SELinux “sai file label” nếu chưa biết mục đích nghiệp vụ và chính sách đích.

### 13.3. Truy vấn audit trên Linux host được phép

Các lệnh tùy gói audit/permission của host:

```bash
getenforce
sestatus

# Có thể cần quyền đọc audit log.
sudo ausearch -m AVC,USER_AVC -ts recent

# Khi hệ thống dùng journal để ghi nhận sự kiện liên quan.
sudo journalctl -k --since "30 minutes ago"
```

Nếu không có log:

- SELinux có thực sự active không?
- Đường truy cập có bị **DAC hoặc mount** chặn trước không?
- Audit daemon/journald có ghi và còn giữ event trong khoảng thời gian đó không?
- Có rule `dontaudit` hoặc profile làm một số hành vi không sinh log không?
- Event có xảy ra trên **node khác** không?
- Có permission để đọc audit log không?

**Không có AVC log không chứng minh SELinux đã cho phép tất cả thao tác.** Cần ghép với kết quả syscall/app log và trạng thái nền tảng.

### 13.4. Quy trình chẩn đoán permission denied

```mermaid
flowchart TD
    A["Ứng dụng báo Permission denied với volume"] --> B["Ghi Pod/container ID, node, path, operation, thời gian"]
    B --> C["Kiểm tra UID/GID, DAC/ACL và mount ro/rw"]
    C --> D{"DAC/mount phù hợp?"}
    D -->|"Không"| E["Sửa ownership/ACL/volume mode đúng phạm vi"]
    D -->|"Có hoặc chưa rõ"| F["Kiểm tra getenforce, process label, file label"]
    F --> G["Đọc AVC audit và thông tin type/MCS/tclass"]
    G --> H{"Ranh giới nào có vấn đề?"}
    H -->|"Label/type/category"| I["Chọn relabel/volume phù hợp với policy"]
    H -->|"Truy cập ngoài thiết kế"| J["Giữ denial; sửa ứng dụng/quyền/kiến trúc"]
    H -->|"Không rõ"| K["Thu thêm logs, xác minh node/driver/runtime"]
    I --> L["Kiểm chứng lại, kiểm tra workload khác không bị ảnh hưởng"]
    E --> L
    J --> L
    K --> L
```

Đây là hướng dẫn triage trên hệ thống được phép quản trị. **Giữ nguyên bằng chứng và đánh giá phạm vi thay đổi** trước khi chỉnh SELinux policy production.

## 14. Lab 1 — Nhận diện SELinux và nhãn trên host

### 14.1. Điều kiện

Bài lab cần **Linux host có SELinux và công cụ CLI**, lý tưởng là máy/VM thử nghiệm với Enforcing và policy container phù hợp. Trên Windows, Docker Desktop hoặc distro Linux không chạy SELinux, học viên có thể chỉ đọc đầu ra minh họa; **không cần bật/cấu hình kernel mới chỉ để theo bài**.

Không thay nhãn hệ thống ở bài lab này.

### 14.2. Quan sát

```bash
getenforce
sestatus
id
ps -eZ | head -n 10
ls -Zd /tmp
ls -Zd "$HOME"
```

Ghi lại:

1. Mode Enforcing/Permissive/Disabled hoặc công cụ không khả dụng.
2. Policy type nếu `sestatus` cho biết.
3. Context process trong `ps -eZ`.
4. Context của `/tmp` và home directory.
5. Đâu là **SELinux type**, đâu là **MCS/MLS level**.

**Không giả định** home directory luôn mang `user_home_t` hoặc container process luôn mang `container_t` trên mọi host.

### 14.3. Phân tích

Nếu một process container `container_t` cần đọc dữ liệu trong home directory, tại sao mount đường dẫn thành công chưa đủ kết luận process sẽ đọc được? Hãy trả lời bằng các lớp **DAC, mount, SELinux type, MCS**.

## 15. Lab 2 — Bind mount riêng với `:Z` trên thư mục lab

### 15.1. Chuẩn bị an toàn

Chỉ chạy trên máy Linux lab mà bạn sở hữu và được phép thực hiện relabel. **Các lệnh dùng Bash**; PowerShell không có cú pháp `$(id -u)` tương đương. Docker Engine cần được cấu hình hỗ trợ SELinux labeling; nếu `docker info` không cho thấy hỗ trợ, không coi lab này là kiểm chứng SELinux.

Tạo **thư mục mới chuyên dụng**; chỉ chứa dữ liệu giả:

```bash
lab_root="$HOME/selinux-volume-lab"
mkdir -p "$lab_root/private"
printf 'hello from private lab\n' > "$lab_root/private/hello.txt"
chmod 700 "$lab_root/private"
chmod 600 "$lab_root/private/hello.txt"

getenforce
ls -Zd "$lab_root/private" "$lab_root/private/hello.txt"
```

Kiểm tra chính xác `lab_root` trước khi chạy mount. Nếu thư mục đã chứa dữ liệu trước đó, không tiếp tục relabel trước khi xác nhận đó là dữ liệu riêng dành cho lab.

### 15.2. Mount riêng và đọc file

```bash
docker run --rm \
  --name selinux-private-reader \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/private:/data:ro,Z" \
  busybox:1.36 \
  sh -c 'id; cat /data/hello.txt; cat /proc/self/attr/current 2>/dev/null || true'

ls -Zd "$lab_root/private" "$lab_root/private/hello.txt"
```

**Mong đợi trên host phù hợp:** runtime relabel source theo cách container được phép đọc dữ liệu; kết quả `ls -Z` trên host có thể thay đổi sau mount. Process container vẫn phải có quyền DAC, và user namespace/rootless mapping có thể làm UID thực tế khác giả định. Nếu lệnh thất bại, ghi lỗi và kiểm tra **DAC, xattrs, runtime support, AVC**, không cấp privileged.

**Điểm rất quan trọng:** `:ro,Z` vẫn có thể đổi SELinux label trên **source host**. Cờ `ro` bảo vệ mount trong container khỏi ghi dữ liệu, **không ngăn thao tác relabel chuẩn bị mount** của daemon.

### 15.3. Điều cần ghi chép

| Quan sát | Trước khi chạy | Sau khi chạy |
|---|---|---|
| `getenforce` | Giá trị thật | Giá trị thật |
| `ls -Zd private` | Type/level ban đầu | Type/level sau relabel |
| `ls -Z hello.txt` | Type/level ban đầu | Type/level sau relabel |
| `id` trong container | Không áp dụng | UID/GID thực tế |
| Đọc `hello.txt` | Không áp dụng | Thành công hoặc lỗi kèm log |
| AVC liên quan | Nếu có | Ghi lại denied operation/label |

### 15.4. Khôi phục dữ liệu lab

Dừng container (lệnh `--rm` đã làm container thoát) và **chỉ khôi phục trên thư mục lab đã xác nhận**. Trên host có rule file-context phù hợp, quản trị viên có thể dùng:

```bash
# Chỉ thực hiện sau khi xác nhận đường dẫn là dữ liệu lab.
ls -Zd "$lab_root/private"
sudo restorecon -RFv "$lab_root/private"
ls -Zd "$lab_root/private"
```

`restorecon` sử dụng rule file-context host, **không phải thao tác tự động khôi phục mọi nhãn về chính xác chuỗi ký tự ban đầu** nếu host dùng rule custom hoặc runtime-managed category. Vì vậy phải ghi nhãn ban đầu, đọc policy và không chạy trên source production.

Sau đó có thể xóa các **file giả** bằng công cụ quản lý file thông thường trong phạm vi thư mục lab. Không dùng lệnh recursive delete với biến đường dẫn chưa được kiểm tra.

## 16. Lab 3 — Shared bind mount với `:z` và quyền giữa hai container

### 16.1. Tạo source riêng cho chia sẻ

Trên cùng host lab hỗ trợ SELinux:

```bash
lab_root="$HOME/selinux-volume-lab"
mkdir -p "$lab_root/shared"
printf 'shared lab data\n' > "$lab_root/shared/readme.txt"
chmod 755 "$lab_root/shared"
chmod 644 "$lab_root/shared/readme.txt"

ls -Zd "$lab_root/shared" "$lab_root/shared/readme.txt"
```

### 16.2. Hai container cùng đọc volume

```bash
docker run --rm \
  --name shared-reader-a \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/shared:/data:ro,z" \
  busybox:1.36 cat /data/readme.txt

docker run --rm \
  --name shared-reader-b \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -v "$lab_root/shared:/data:ro,z" \
  busybox:1.36 cat /data/readme.txt

ls -Zd "$lab_root/shared" "$lab_root/shared/readme.txt"
```

**Phân tích:** nếu cả hai container đọc được, điều đó phù hợp với mục tiêu một volume có nhãn được chia sẻ. Tuy nhiên, nó **không chứng minh** rằng chỉ hai container này có thể đọc dữ liệu. Đối với dữ liệu nhạy cảm, thiết kế chia sẻ cần kết hợp DAC/UID, policy, tách tenant, và danh tính ứng dụng.

### 16.3. So sánh với `:Z`

Tự trả lời:

1. Vì sao `:Z` trên **cùng một source** cho container khác có thể làm container trước mất quyền?
2. Vì sao `:z` không thích hợp cho dữ liệu cần tách giữa các tenant không tin cậy?
3. Nếu ứng dụng A và B chỉ cần **trao đổi một thông điệp**, có nên dùng chung đường dẫn host hay nên dùng dịch vụ/queue được xác thực?

**Không cần cố tạo denial bằng cách relabel lại source của container đang dùng.** Sự khác biệt có thể phân tích bằng nhãn/kiến trúc và tài liệu runtime, tránh gây lỗi không cần thiết.

## 17. Lab 4 — Đọc và phân loại một AVC denial

Sử dụng bản ghi **giả lập** dưới đây để thực hành phân tích; không cần cố tạo tấn công hoặc chạm vào dữ liệu production.

```text
type=AVC msg=audit(1700000000.456:609): avc: denied { create } for pid=3317 comm="writer" name="new.dat" scontext=system_u:system_r:container_t:s0:c111,c222 tcontext=system_u:object_r:container_file_t:s0:c333,c444 tclass=file permissive=0
```

### 17.1. Câu hỏi

1. Subject domain là gì?
2. Object type là gì?
3. Permission nào bị từ chối?
4. MCS của process và target có khác nhau không?
5. Có thể kết luận ngay nguyên nhân là **chỉ MCS mismatch** không?
6. Cần kiểm tra thêm dữ liệu nào trước khi thay nhãn hoặc policy?

### 17.2. Đáp án có giải thích

- `scontext`: subject là `container_t:s0:c111,c222`.
- `tcontext`: target là `container_file_t:s0:c333,c444`.
- `denied { create }`: thao tác tạo file bị policy từ chối tại object class `file`.
- Hai category set khác nhau, đây là **giả thuyết mạnh** về MCS isolation.
- **Chưa được kết luận nguyên nhân duy nhất**, vì policy có thể có rule khác, file-context/parent path, DAC, mount và runtime khác nhau.
- Cần kiểm tra Pod/container thực tế, đường dẫn, labels từng parent, mode/UID/GID, nguồn mount, AVC liên quan, trạng thái enforcing và mô hình chia sẻ dữ liệu.

### 17.3. Đề xuất xử lý theo nhu cầu

Nếu hai workload **không được phép chia sẻ dữ liệu**, denial là một tín hiệu tích cực: giữ ranh giới đó, sửa thiết kế ứng dụng không truy cập ngoài phạm vi.

Nếu cần chia sẻ hợp lệ, nên chọn một volume/shared-label/access pattern được thiết kế và kiểm soát từ đầu. **Không dùng rule cho phép mọi `container_t` đọc/ghi mọi `container_file_t`**, vì điều đó có thể vô hiệu một phần mục tiêu MCS isolation.

## 18. Lab 5 — Kiểm tra Pod và volume trên cluster SELinux lab

### 18.1. Yêu cầu

Một Kubernetes cluster **lab** có ít nhất một Linux worker node với SELinux và policy container được hỗ trợ. Namespace `lab` đã tồn tại và người học có quyền tạo/xóa Pod trong namespace đó. Nếu cluster không hỗ trợ SELinux, lab chỉ kiểm chứng **cấu trúc Pod và DAC**, không được trình bày như đã xác minh MAC enforcement.

Lưu ví dụ Pod `selinux-volume-lab` ở mục 11 vào file `selinux-volume-lab.yaml` trong **môi trường lab riêng** rồi chạy:

```bash
kubectl apply -f selinux-volume-lab.yaml
kubectl get pod selinux-volume-lab -n lab -o wide
kubectl describe pod selinux-volume-lab -n lab
kubectl logs selinux-volume-lab -n lab -c app
```

### 18.2. Xem trạng thái và kết quả

```bash
kubectl get pod selinux-volume-lab -n lab -o yaml

kubectl exec -n lab selinux-volume-lab -c app -- \
  sh -c 'id; cat /proc/self/attr/current 2>/dev/null || true'

kubectl exec -n lab selinux-volume-lab -c app -- \
  sh -c 'ls -l /work; test -f /work/probe && echo "probe exists"'
```

Ghi lại Pod UID, node, image, process identity, cấu hình volumes và kết quả truy cập. Nếu muốn xem label host của `emptyDir`/PVC, điều tra bằng công cụ node được phép, **không mount đường dẫn host vào Pod đặc quyền chỉ để đọc nhãn**.

### 18.3. Đối chiếu các lớp

| Thành phần | Trong manifest | Dữ liệu thực tế cần đối chiếu |
|---|---|---|
| Process UID/GID | `runAsUser: 10001`, `runAsGroup: 10001` | `id`, file ownership |
| Group access | `fsGroup: 10001` | Permission/driver behavior của volume |
| SELinux label | Runtime tự phân bổ trong ví dụ | `/proc/self/attr/current`, host labels nếu được phép |
| Volume mount | `emptyDir` tại `/work` | `kubectl describe`, mount, ghi `probe` |
| Root filesystem | `readOnlyRootFilesystem: true` | Thử ghi vào volume, không suy ra mọi thư mục writable |
| Seccomp/capabilities | `RuntimeDefault`, drop ALL | Process status và admission |
| API token | `automountServiceAccountToken: false` | Pod spec, quyền ứng dụng cần thiết |

### 18.4. Khi có lỗi

- `ImagePullBackOff`: xem nguồn image/registry, không tự gán cho SELinux.
- `CreateContainerConfigError` hoặc denied khi mount: xem Pod events, runtime/kubelet logs và policy.
- `touch /work/probe` thất bại: kiểm tra DAC/`fsGroup`, mount, SELinux label và AVC trên **node đúng**.
- `/proc/self/attr/current` không trả context: xác minh LSM/runtime và node host.
- SELinux label đúng nhưng ghi vẫn lỗi: kiểm tra mount read-only, storage backend và DAC.

Khi hoàn thành:

```bash
kubectl delete pod selinux-volume-lab -n lab
```

Không sửa cấu hình SELinux toàn cluster chỉ để chạy được một Pod lab.

## 19. Chính sách SELinux trong vòng đời build → deploy → runtime

### 19.1. Xác định lớp kiểm soát tương ứng

```mermaid
flowchart LR
    SRC["Mã nguồn, thư viện"] --> BUILD["Build image"]
    BUILD --> SBOM["SBOM / scan / ký artifact"]
    SBOM --> REG["Registry"]
    REG --> DEP["Deployment / admission"]
    DEP --> RUN["Process domain + MCS + volume labels"]
    RUN --> AUDIT["SELinux AVC + runtime telemetry"]
    AUDIT --> IR["Triaging / khắc phục / ứng phó"]
    DEP -. "Volume, seLinuxOptions, fsGroup, mount mode" .-> RUN
```

- **Build:** chọn base image và runtime dependencies phù hợp; không chép secrets vào layers.
- **Artifact:** quét dependency/CVE, tạo SBOM, kiểm tra provenance/digest và bảo vệ registry.
- **Deployment:** mô tả volume, access mode, UID/GID, `fsGroup` và `securityContext` phù hợp.
- **Runtime:** kernel thực thi SELinux, DAC và các policy; runtime/CSI áp nhãn theo khả năng nền tảng.
- **Monitoring:** audit AVC, process/file/mount activity và các thay đổi deployment.
- **Incident response:** xem một denial là hành vi hợp lệ bị cấu hình sai hay dấu hiệu process truy cập dữ liệu ngoài thiết kế.

SELinux là **kiểm soát runtime/node**, không tự “quét” image hay chứng minh SBOM an toàn.

### 19.2. Trách nhiệm của các vai trò

| Vai trò | Trách nhiệm chính |
|---|---|
| Developer | Khai báo đường dẫn đọc/ghi, quyền ứng dụng, tránh phụ thuộc root và host mount không cần |
| Platform/DevOps | Cấp volume/CSI, cấu hình node SELinux, policy, admission, kiểm tra relabel và lifecycle |
| Security/DevSecOps | Threat model, least privilege, review AVC/custom policy, kiểm thử isolation |
| SRE/Operations | Theo dõi lỗi mount, audit, hiệu năng relabel, rollback và runbook |
| Incident responder | Bảo toàn bằng chứng, xác định phạm vi lộ dữ liệu/host, phân biệt deny hợp lệ và xâm nhập |

## 20. Hardening volume và nhãn bảo mật theo mô hình đe dọa

### 20.1. Phân loại dữ liệu trước khi gán nhãn

Hãy xác định:

- **Dữ liệu private:** chỉ một workload/tenant cần truy cập; dùng nhãn/cơ chế riêng phù hợp.
- **Dữ liệu shared:** nhiều workload đáng tin cậy thực sự cần dùng chung; cần cho phép tối thiểu.
- **Dữ liệu bí mật:** password, key, token; nên sử dụng secret manager/Secret volume đúng cách, có vòng đời, RBAC, encryption phù hợp.
- **Dữ liệu host nhạy cảm:** socket runtime, kubelet config, SSH keys, kernel/host paths; không mount vào ứng dụng.
- **Dữ liệu chỉ đọc:** có thể mount read-only để giảm sửa đổi dù label cho phép đọc.

**Không gán chung nhãn chỉ vì thao tác relabel tiện**. Một đường dẫn dùng chung không đúng trust boundary có thể tạo đường đọc dữ liệu giữa workload.

### 20.2. Chọn loại volume

| Nhu cầu | Lựa chọn thường phù hợp | Rủi ro cần kiểm tra |
|---|---|---|
| Cache/temporary files trong Pod | `emptyDir` hoặc tmpfs nếu phù hợp | DAC, `fsGroup`, quota, lifetime, SELinux context |
| Dữ liệu bền vững của service | PVC với CSI driver phù hợp | Access mode, driver labeling, MCS, backup, encryption |
| Cấu hình không nhạy cảm chỉ đọc | ConfigMap volume hoặc artifact image | Không nhầm dữ liệu secret, mount mode, label |
| Secret runtime | Secret volume/secret manager | Quyền đọc, rotate, log leak, process access, context |
| File host thật sự cần truy cập | Bind mount/`hostPath` exception có phạm vi | Host exposure, relabel side effects, admission, audit |
| Dữ liệu trao đổi giữa dịch vụ | API/queue hoặc storage được thiết kế chia sẻ | AuthN/AuthZ, network, consistency, trust boundary |

SELinux không thay cơ chế **xác thực giữa các ứng dụng**, vì hai process cùng policy/volume vẫn có thể cần phân quyền ở mức nghiệp vụ.

### 20.3. Checklist trước khi dùng `:z`/`:Z`

1. Đường dẫn tuyệt đối có đúng **thư mục dành riêng cho ứng dụng/lab** không?
2. Dữ liệu có cần **chia sẻ giữa nhiều container/Pod** không?
3. Nhãn host hiện tại, type và MCS là gì?
4. SELinux đang Enforcing, Permissive hay Disabled?
5. Runtime/volume driver có hỗ trợ relabel không?
6. Runtime có chạy trong Docker Desktop/WSL/VM khác host đang quan sát không?
7. Ai còn dùng đường dẫn đó trên host? Relabel có phá dịch vụ khác không?
8. UID/GID/mount mode và storage ACL đã phù hợp chưa?
9. Có policy/admission/backup/runbook khi relabel thất bại hoặc phải rollback không?
10. Cách xác minh sau thay đổi có bao gồm **đọc/ghi hợp lệ**, **truy cập không được phép** và AVC audit không?

## 21. Kịch bản sự cố thường gặp

### 21.1. Trường hợp A — Relabel private làm container cũ mất quyền

Hai container độc lập được cấu hình `:Z` trỏ vào cùng một source directory. Container thứ hai làm runtime relabel source theo label/category của nó; container thứ nhất bắt đầu bị deny.

**Phân tích:** đây là xung đột thiết kế chia sẻ dữ liệu và **MCS labels**. Xử lý bằng cách phân tách source hoặc chọn cơ chế shared volume có chủ đích. Đừng áp một custom policy cho phép mọi category để xử lý sự cố nhỏ.

### 21.2. Trường hợp B — App chạy non-root không thể ghi emptyDir/PVC

Ứng dụng được gán đúng SELinux label, nhưng PVC thuộc UID/GID khác và không cho process ghi theo DAC.

**Phân tích:** phải kiểm tra `runAsUser`, `runAsGroup`, `fsGroup`, driver, mode và access ACL; relabel SELinux không tự sửa UID ownership.

### 21.3. Trường hợp C — AVC denied sau khi cập nhật image

Image mới đổi user, entrypoint hoặc đường dẫn ghi; process giờ truy cập thêm file ngoài phạm vi volume thiết kế.

**Phân tích:** không mặc định đây là “policy SELinux bị lỗi”. Xem sự khác biệt image, code path, user, mounts và permission; có thể ứng dụng đã tạo dependency mới cần thiết kế lại.

### 21.4. Trường hợp D — Container root/privileged làm tăng nguy cơ dữ liệu host

Workload có hostPath rộng và quyền cao. SELinux có thể vẫn bảo vệ một phần nếu domain/policy còn confinement, nhưng `privileged` hoặc tùy chọn vô hiệu labeling có thể làm suy yếu/loại bỏ các hạn chế quan trọng.

**Phòng vệ:** bỏ privileged/hostPath nếu không cần; giữ container domain được confined, non-root, drop capabilities, seccomp, admission policy và audit. Không coi SELinux đơn độc là tuyến phòng thủ duy nhất.

### 21.5. Trường hợp E — Relabel trên filesystem không hỗ trợ xattrs

Runtime cố relabel đường dẫn bind mount trên filesystem không hỗ trợ `security.selinux` hoặc không cho ghi xattrs và gặp lỗi mount/container startup.

**Phân tích:** vấn đề thuộc khả năng filesystem/driver/nền tảng. Cân nhắc volume driver/CSI phù hợp, mount labeling được hỗ trợ, đưa dữ liệu sang filesystem tương thích; không tự tắt SELinux toàn cục.

### 21.6. Trường hợp F — Denial là dấu hiệu của truy cập trái phép

Một ứng dụng không có chức năng đọc dữ liệu của tenant khác, nhưng AVC ghi nhận process cố đọc volume đã gắn nhãn MCS của tenant đó.

**Phân tích:** đây có thể là bug, config drift hoặc hành vi sau khai thác. Không tự sửa policy để “cho chạy được”. Bảo toàn log, đối chiếu process tree, app requests, mounts, credentials và node/runtime telemetry trước khi quyết định.

## 22. Giám sát runtime và ứng phó sự cố SELinux

### 22.1. Tín hiệu nên theo dõi

| Dấu hiệu | Nguồn dữ liệu | Ý nghĩa cần điều tra |
|---|---|---|
| AVC denial tăng sau deploy | Audit/journal trên node, deployment events | Image/user/volume label thay đổi hay process bất thường? |
| Denied `read`/`search` trên Secret/path lạ | Audit + mounts + process logs | Workload có đang truy cập dữ liệu ngoài thiết kế? |
| Denied `write` trên hostPath | Audit + Pod spec | Policy đang bảo vệ hay cấu hình mount sai? |
| Container được chạy với labeling disabled | Runtime config, admission/security review | Có ngoại lệ được chấp thuận và biện pháp bù không? |
| Volume label thay đổi bất thường | Host file metadata, deployment diff | Có relabel `:z`/`:Z` trên source dùng chung không? |
| Pod khác cùng PVC đột nhiên lỗi | Kubelet/CSI events, SELinux logs | MCS/context xung đột sau rollout? |
| Process tạo process con lạ rồi đọc volume | Runtime process telemetry, audit | Có dấu hiệu xâm nhập ban đầu không? |
| Audit im lặng nhưng app vẫn lỗi | App logs, DAC/mount, policy audit | Lỗi có thực sự đến từ SELinux không? |

### 22.2. Quy trình phản ứng

```mermaid
flowchart TD
    A["Cảnh báo permission/AVC/volume access"] --> B["Xác định Pod UID, container ID, node, thời gian, đường dẫn"]
    B --> C["Thu audit, process labels, file labels, DAC/mount metadata"]
    C --> D{"Truy cập có hợp lệ theo nghiệp vụ?"}
    D -->|"Có"| E["Sửa đúng ownership/label/driver hoặc chia sẻ volume"]
    D -->|"Không / nghi vấn"| F["Bảo toàn chứng cứ, cô lập workload theo runbook"]
    F --> G["Đánh giá secrets, mount, host, workload khác và nguồn RCE"]
    G --> H["Khắc phục nguyên nhân và thu hồi credential liên quan"]
    E --> I["Kiểm chứng truy cập cần thiết và isolation mong muốn"]
    H --> I
    I --> J["Cập nhật policy, kiểm thử CI/CD và cảnh báo"]
```

Nếu nghi **host node đã bị ảnh hưởng**, không chỉ sửa label rồi kết luận sạch; cần đánh giá runtime/daemon, kernel, secret trên node và các Pod cùng node.

### 22.3. Mẫu ghi nhận sự kiện

```text
Time UTC:            <timestamp>
Node:                <node name>
Pod UID/Container ID: <identifiers>
Image digest:        <sha256 digest>
Operation/path:      <read/write/create + path>
SELinux mode:        <Enforcing/Permissive/Disabled>
Subject context:     <scontext>
Target context:      <tcontext>
Object class:        <tclass>
DAC/ACL:             <uid/gid/mode/acl>
Mount:               <type + ro/rw + driver>
Audit reference:     <AVC event ID>
Business intent:     <allowed or unexpected>
Hypothesis:          <cause not yet proven>
Remediation/proof:   <change and verification>
```

Không đưa secret hoặc dữ liệu nhạy cảm thô vào báo cáo. Lưu bằng chứng theo policy lưu trữ, quyền truy cập và thời hạn thích hợp.

## 23. Những hiểu lầm cần tránh

| Nhận định sai/thiếu | Diễn giải đúng |
|---|---|
| “`chmod 777` sẽ sửa mọi `Permission denied`.” | DAC khác SELinux MAC, mount mode và storage policy. |
| “Đã chạy root trong container thì SELinux không cản được.” | UID 0 vẫn có thể bị chặn bởi SELinux domain/MLS/MCS policy nếu confinement có hiệu lực. |
| “SELinux chỉ áp dụng cho file của host, không liên quan container.” | Process container dùng chung kernel Linux và có thể chịu SELinux policy. |
| “`:Z` nghĩa chỉ đọc.” | `:Z` liên quan nhãn riêng; read-only do `:ro`/`readOnly`. |
| “`:z` luôn an toàn hơn vì dễ chia sẻ.” | Nhãn chia sẻ mở rộng phạm vi, phải phù hợp trust boundary. |
| “`:Z` chỉ đổi nhãn bên trong container.” | Relabel bind source có thể thay security xattrs **trên host**. |
| “Khi dừng container, SELinux label chắc tự phục hồi.” | Nhãn source host có thể tồn tại sau khi container dừng. |
| “`restorecon` luôn trả lại category do Docker chọn.” | `restorecon` áp rule file-context mặc định; có thể làm mất runtime MCS category. |
| “Có `fsGroup` là volume được SELinux cho phép.” | `fsGroup` liên quan DAC/group, không thay type/MCS policy. |
| “Đặt `seLinuxOptions` là mọi CSI driver sẽ relabel giống nhau.” | Phụ thuộc node, runtime, CSI và cơ chế labeling được hỗ trợ. |
| “Không có AVC nghĩa SELinux không liên quan.” | Cần xem audit, DAC, log availability, dontaudit, node đúng và mode. |
| “Bật Enforcing nghĩa mọi domain đã bị confined chặt.” | Còn policy, domain permissive/unconfined và exceptions. |
| “SELinux chặn toàn bộ container escape.” | Kernel/runtime vulnerabilities, privileged/socket/API và policy sai vẫn có thể tạo rủi ro. |
| “Kubernetes Pod Security Admission tự sửa SELinux label.” | Admission đánh giá một số cấu hình; labeling trên node/volume là lớp khác. |
| “Scan image đã kiểm tra SELinux của node.” | Image scan/SBOM không xác nhận MAC enforcement và label của volume đang mount. |

## 24. Checklist tự đánh giá

Chỉ đánh dấu khi có thể **giải thích và chỉ ra bằng chứng tương ứng**:

- [ ] Tôi phân biệt được DAC/ACL, mount read-only và SELinux MAC.
- [ ] Tôi hiểu subject process và target object đều có security context.
- [ ] Tôi đọc được `user:role:type:level`, nhận diện domain, type, MCS categories.
- [ ] Tôi giải thích được vì sao hai container có cùng type nhưng khác category có thể không đọc được volume của nhau.
- [ ] Tôi biết cách dùng `getenforce`, `sestatus`, `ls -Z` và `ps -eZ` khi host hỗ trợ.
- [ ] Tôi biết khi nào cần kiểm tra `/proc/self/attr/current` và giới hạn của phép thử.
- [ ] Tôi phân biệt `:z` và `:Z` khi bind mount, không nhầm với `:ro`/`:rw`.
- [ ] Tôi hiểu relabel `:z`/`:Z` có thể thay nhãn của **đường dẫn nguồn host**.
- [ ] Tôi không dùng thư mục hệ thống hoặc dữ liệu production để thử relabel.
- [ ] Tôi phân biệt named volume, bind mount, `emptyDir`, PVC/CSI và `hostPath`.
- [ ] Tôi biết `fsGroup` không tự giải quyết SELinux denial.
- [ ] Tôi đọc được `securityContext.seLinuxOptions` và hiểu hạn chế gán category thủ công.
- [ ] Tôi biết tìm AVC và đọc các trường `scontext`, `tcontext`, `tclass`, denied permission.
- [ ] Tôi biết phân biệt denial do cấu hình sai với denial do truy cập ngoài thiết kế.
- [ ] Tôi không tắt SELinux, cấp privileged hoặc `chmod 777` làm giải pháp mặc định.
- [ ] Tôi hoàn thành ít nhất hai lab và ghi lại **lệnh → đầu ra → nhận xét → giới hạn phép thử**.
- [ ] Tôi nối được SELinux với image integrity, secrets, Pod policy, runtime monitoring và ứng phó sự cố.

### Câu hỏi ôn tập có đáp án ngắn

1. **SELinux khác quyền Unix thế nào?** Quyền Unix/DAC dựa vào danh tính và permission; SELinux/MAC dựa vào policy, nhãn và operation, có thể chặn dù DAC cho phép.
2. **Nhãn SELinux gồm những phần nào?** `user:role:type:level`; với container, type và MCS categories thường đặc biệt quan trọng.
3. **MCS giải quyết vấn đề gì?** Hỗ trợ cô lập dữ liệu giữa các process/workload có cùng domain nhưng thuộc category khác nhau.
4. **Enforcing và Permissive khác nhau thế nào?** Enforcing thực thi từ chối của policy; Permissive thường ghi log nhưng không chặn do SELinux.
5. **`:z` khác `:Z`?** `:z` hướng tới nhãn chia sẻ; `:Z` hướng tới nhãn riêng của container/workload.
6. **`:Z,ro` có thể thay nhãn host không?** Có; relabel nguồn là thao tác chuẩn bị mount và khác với khả năng ghi từ bên trong container.
7. **Vì sao một volume có SELinux label đúng vẫn không ghi được?** DAC/ACL, UID mapping hoặc mount mode/storage driver có thể từ chối.
8. **Vì sao không relabel `/home` toàn bộ?** Làm thay nhãn file host ngoài phạm vi container, có thể gây lỗi bảo mật/vận hành cho người dùng/dịch vụ khác.
9. **`fsGroup` có phải SELinux category không?** Không; fsGroup liên quan group permission của volume, SELinux category là một phần security label.
10. **Một AVC ghi denied `search` trên directory nghĩa gì?** Policy từ chối thao tác search/traverse trên directory; cần kiểm tra context/class/path đầy đủ.
11. **Không tìm thấy AVC có chắc do DAC không?** Không; phải kiểm tra auditing, mode, dontaudit, node đúng và nguồn lỗi khác.
12. **Khi nào denial là tín hiệu tốt?** Khi process đang cố truy cập tài nguyên ngoài trust boundary mà policy đúng phải chặn.
13. **Image scan có phát hiện SELinux label sai của một PVC đang chạy không?** Không; cần kiểm tra runtime/volume trên node.
14. **SELinux có thay thế NetworkPolicy/RBAC không?** Không. Chúng bảo vệ các ranh giới quyền, API và mạng khác nhau.
15. **Một cách sửa phù hợp khi hai Pod cần dùng chung dữ liệu nhưng MCS mâu thuẫn?** Thiết kế volume/access và nhãn chia sẻ có chủ đích, theo hỗ trợ runtime/CSI và policy; tránh mở rule quá rộng.

## 25. Tài liệu tham khảo và hướng học tiếp

Các nguồn sau phục vụ tra cứu **theo phiên bản SELinux policy, Linux kernel, Docker/Podman và Kubernetes thực tế**; ví dụ type/context có thể khác giữa các distro:

- [SELinux Project](https://selinuxproject.org/) — nền tảng SELinux và tài liệu liên quan.
- [Red Hat — Using SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) — context, policy, troubleshooting và quản lý nhãn trên hệ Red Hat.
- [Linux manual — selinux(8)](https://man7.org/linux/man-pages/man8/selinux.8.html) — khái niệm và trạng thái SELinux.
- [Linux manual — getenforce(8)](https://man7.org/linux/man-pages/man8/getenforce.8.html), [restorecon(8)](https://man7.org/linux/man-pages/man8/restorecon.8.html) — kiểm tra mode và khôi phục file-context.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — cách gắn host paths và các tùy chọn SELinux `z`/`Z` theo engine.
- [Docker — Engine security](https://docs.docker.com/engine/security/) — bối cảnh các lớp bảo vệ runtime.
- [Podman — `podman run`](https://docs.podman.io/en/latest/markdown/podman-run.1.html) — relabel volumes và SELinux trên môi trường Podman.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `seLinuxOptions`, `fsGroup` và các thiết lập liên quan.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — vòng đời và semantics của volume.
- [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — driver và khả năng storage.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — giới hạn security context và loại workload.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — phòng thủ container theo vòng đời.

**Điểm chuyển tiếp:** SELinux bổ sung ranh giới **nhãn + policy** vào hệ thống quyền Linux, đặc biệt quan trọng với volume. Để kết luận một workload có thể đọc/ghi tài nguyên nào, cần nối **process context → volume/file context → MCS → DAC/ACL → mount mode → driver/runtime → policy hiệu lực**. Tư duy kiểm chứng này sẽ tiếp tục được sử dụng trong bài hardening host, bảo vệ secrets, thiết kế Pod/Kubernetes, giám sát runtime và ứng phó sự cố của DEVSECOPS_CONTAINER_SECURITY.
