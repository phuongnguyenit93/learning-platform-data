# Người dùng root trong container và trên host

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt thiết kế image, build, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Đặc quyền Linux.  
> **Câu hỏi trọng tâm:** Khi một tiến trình hiển thị `uid=0(root)` bên trong container, nó có những quyền nào đối với container, host và cụm Kubernetes? Cần giới hạn quyền ở những đâu để giảm thiệt hại nếu ứng dụng bị khai thác?

## 1. Tình huống: root bên trong có phải root của máy chủ?

Một nhóm triển khai API xử lý thanh toán vào container. Ứng dụng chạy ổn định, nhưng khi kiểm tra:

```bash
id
# Ví dụ kết quả:
# uid=0(root) gid=0(root) groups=0(root)
```

Một thành viên nhận định: “Ứng dụng đang là root của cả máy chủ, có thể đọc mọi dữ liệu”. Người khác phản đối: “Container được cô lập hoàn toàn, root trong container chẳng nguy hiểm”.

**Cả hai nhận định đều quá tuyệt đối.** Cần biết thêm:

- Container có dùng **user namespace** để ánh xạ UID/GID sang ID khác trên host không?
- Runtime đã bỏ những **Linux capabilities** nào? Có bật `--privileged` hay cấp quyền đặc biệt không?
- Container có gắn **hostPath/bind mount**, thiết bị, hoặc **socket điều khiển container runtime** không?
- Tiến trình nhìn thấy những tài nguyên nào qua **mount, PID, network namespace**?
- **Seccomp, AppArmor/SELinux, no-new-privileges** và các policy khác có hiệu lực không?
- Kernel, runtime và host có được cập nhật bản vá không?
- Ứng dụng có **secrets, service account token, cloud identity** hoặc quyền DB mà kẻ tấn công có thể lạm dụng không?

Bản chất là: **root** chỉ là một phần của mô hình quyền Linux. Quyền thực tế là kết quả phối hợp của **danh tính, user namespace, capabilities, tài nguyên được chia sẻ và các chính sách bảo mật đang áp dụng**.

### Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt UID 0 trong container, UID 0 trên host, root trong user namespace và quyền của container daemon.
2. Giải thích vì sao root trong container thường **có giới hạn hơn root toàn quyền trên host**, nhưng vẫn là rủi ro đáng quản trị.
3. Đọc được `id`, `/proc/self/uid_map`, `/proc/self/status` và ý nghĩa của capability/namespace.
4. Nhận diện điều kiện làm suy yếu ranh giới: privileged container, capability mạnh, hostPath, host namespaces, runtime socket, kernel/runtime vulnerability.
5. Phân biệt cấu hình `USER` trong Dockerfile, `--user` trong Docker, `runAsUser` và `runAsNonRoot` trong Kubernetes, cùng rootless và user namespace remapping.
6. Đọc, điều chỉnh và kiểm thử cấu hình Pod chạy non-root, bỏ capabilities, chặn nâng quyền và hạn chế quyền ghi.
7. Phân tích ảnh hưởng của một sự cố RCE từ ứng dụng đến container, host hoặc Kubernetes API dựa trên bằng chứng thực tế.

## 2. Root trong Linux được định nghĩa thế nào?

Trong Linux, tài khoản **root** thường được gắn với **User ID (UID) 0**. Các kiểm tra quyền có thể dựa vào UID, GID, quyền tệp, capabilities và chính sách liên quan.

Ở cách hiểu truyền thống, root là tài khoản quản trị có nhiều khả năng thay đổi hệ thống. Tuy nhiên, trên Linux hiện đại, nên phân biệt:

| Khái niệm | Vai trò | Vì sao phải phân biệt? |
|---|---|---|
| **UID/GID** | Danh tính người dùng/nhóm của tiến trình | UID 0 là root trong ngữ cảnh user namespace hiện tại |
| **Real / effective / filesystem UID** | Các giá trị danh tính tham gia những kiểm tra khác nhau | `id -u` đơn lẻ không cho thấy toàn bộ credential |
| **Linux capabilities** | Các quyền đặc biệt được chia thành nhiều capability | UID 0 có thể bị hạn khả năng thực hiện tác vụ đặc quyền |
| **User namespace** | Phạm vi UID/GID mapping và quyền liên quan | UID 0 bên trong có thể tương ứng UID khác ở namespace cha |
| **Mount namespace** | Cây filesystem/mount mà tiến trình nhìn thấy | Không nhìn thấy hoặc không mount dữ liệu host sẽ hạn đường truy cập |
| **Seccomp** | Lọc các system call tiến trình được phép sử dụng | Hạn một phần giao diện tiếp xúc kernel |
| **AppArmor/SELinux** | Kiểm soát truy cập bắt buộc | Áp chính sách bổ sung ngay cả với tiến trình có UID 0 |
| **No new privileges** | Hạn các đường tăng đặc quyền qua `execve` | Giảm rủi ro từ chương trình setuid/file capabilities |
| **Kernel, runtime, host config** | Nền dùng chung thực thi các ranh giới | Lỗ hổng hoặc cấu hình sai có thể làm suy yếu cô lập |

### 2.1. UID 0 không đồng nghĩa có mọi capability

Kernel Linux có tập **capability** đại diện cho các quyền đặc biệt, ví dụ:

- `CAP_CHOWN`: thay owner file trong phạm vi quyền liên quan.
- `CAP_DAC_OVERRIDE`: bỏ qua một số kiểm tra quyền file tùy ngữ cảnh.
- `CAP_NET_BIND_SERVICE`: cho phép bind cổng đặc quyền nếu cơ chế yêu cầu.
- `CAP_NET_ADMIN`: thay đổi nhiều cấu hình network được quản lý bởi namespace tương ứng.
- `CAP_SYS_ADMIN`: capability có phạm vi rộng, đặc biệt cần thận trọng.
- `CAP_SYS_PTRACE`: cho phép một số thao tác theo dõi tiến trình theo điều kiện kernel.
- `CAP_SYS_MODULE`: thao tác kernel module, thường là quyền cực kỳ nhạy cảm đối với host.

Container runtime thường **không cấp mọi capability** cho container dù tiến trình chạy UID 0. Mức quyền cụ thể còn tùy runtime, cấu hình, kernel và policy.

### 2.2. Tại sao UID 0 vẫn cần được giảm?

Một chương trình bị khai thác có thể thao tác với **tập quyền và tài nguyên đã cấp cho chính tiến trình**. Nếu chạy UID 0, chương trình có thể:

- Có quyền đọc/ghi nhiều file trong filesystem của container hơn ứng dụng thực sự cần.
- Thay đổi ownership và permission ở phạm vi được phép.
- Sử dụng các capability chưa bị bỏ, làm tăng các thao tác có đặc quyền.
- Làm sai lệch dữ liệu trong writable volume hoặc truy cập các đường host đã mount nếu mapping/permission cho phép.
- Tận dụng lỗi kernel/runtime nếu điều kiện khai thác phù hợp.

Mặt khác, ngay cả tiến trình **không phải root** vẫn có thể đọc credential được cấp cho nó, gửi yêu cầu DB hoặc gọi API. Chạy non-root giúp **giảm một nhóm nguy cơ**; bảo mật ứng dụng và quyền dịch vụ đích vẫn phải được quản trị riêng.

## 3. Kernel, container và host: các lớp nào thực sự tách biệt?

Một container Linux thông thường là nhóm tiến trình dùng **kernel Linux của host**; nó không khởi động một kernel riêng như VM. Kernel áp dụng các namespaces, cgroups và policy để tạo góc nhìn/giới hạn tương ứng cho tiến trình.

```mermaid
flowchart TB
    subgraph HOST["Node Linux / VM worker node"]
        K["Một kernel Linux dùng chung"]
        D["Container runtime + kubelet/engine"]
        subgraph A["Container A"]
            A1["Ứng dụng UID 0 hoặc UID khác"]
            A2["Filesystem + namespace + policy"]
            A1 --> A2
        end
        subgraph B["Container B"]
            B1["Ứng dụng + filesystem riêng"]
        end
        A2 -->|"system calls"| K
        B1 -->|"system calls"| K
        D --> K
    end
```

Sự cô lập giúp container A không mặc nhiên nhìn thấy mọi tiến trình/file/network của B hoặc host. Nhưng:

- **Namespace** giới hạn góc nhìn một số tài nguyên, không thay thế kiểm tra quyền mọi dịch vụ.
- **cgroups** theo dõi và hạn tài nguyên, không phải ranh giới chống tất cả khai thác kernel.
- **Container runtime** vẫn là thành phần tin cậy cao đối với việc tạo và vận hành container.
- Lỗ hổng **kernel/runtime** hoặc quyền cấp quá rộng có thể tạo cơ hội vượt ranh giới.
- Những tài nguyên cố ý chia sẻ, như volume/hostPath/socket/network, tạo các đường kết nối có thật.

**Host** ở đây là môi trường Linux trực tiếp chạy container. Nếu Kubernetes node là VM, “host kernel của container” là **kernel Linux của VM node**; không nhất thiết là kernel máy vật lý bên dưới.

## 4. Ba tình huống UID 0 hoàn toàn khác nhau

### 4.1. Trường hợp A — UID 0 trong container, không remap user namespace

Khi container không dùng user namespace riêng, UID 0 của tiến trình thường tương ứng UID 0 trong **initial user namespace** của host về mặt định danh.

Điều này **không tự biến container thành host root toàn quyền**, bởi nó vẫn có thể bị hạn bởi:

- Namespaces tách tiến trình, mạng, mount.
- Tập capabilities đã bị giảm.
- Seccomp và AppArmor/SELinux.
- Cấu hình devices, mounts, read-only filesystem.
- Quyền điều khiển daemon, policy runtime và hệ điều hành.

Tuy nhiên, **UID 0 trùng danh tính trong initial namespace** là rủi ro cần xem xét, nhất là khi:

- Gắn đường dẫn host vào container mà quyền owner/permission cho phép truy cập.
- Cấp thêm capabilities mạnh.
- Mở host namespaces hoặc devices nhạy cảm.
- Runtime/kernel có lỗ hổng khai thác được.

Vì vậy, không thể nói “root trong container là root toàn host ngay lập tức”, cũng không nên nói “root container chỉ là root giả không đáng lo”.

### 4.2. Trường hợp B — UID 0 trong user namespace, ánh xạ sang ID không đặc quyền

Giả sử container có mapping:

```text
/proc/self/uid_map:
         0     100000      65536

/proc/self/gid_map:
         0     200000      65536
```

Nếu namespace cha là initial namespace host:

- UID 0 trong container → UID 100000 trên host.
- UID 1000 trong container → UID 101000 trên host.
- GID 0 trong container → GID 200000 trên host.
- GID 1000 trong container → GID 201000 trên host.

```mermaid
flowchart LR
    C0["UID 0 trong container"] -->|"uid_map"| H100["UID 100000 trên host"]
    C1000["UID 1000 trong container"] -->|"uid_map"| H101["UID 101000 trên host"]
    HROOT["UID 0 của host"] -. "Không phải ảnh xạ của C0" .-> C0
```

Trong ví dụ này, “root” bên trong **không phải UID 0 của host** về mặt ánh xạ. Nhưng phạm vi quyền còn phụ thuộc tài nguyên/mount có thuộc user namespace nào và các cơ chế kernel khác. Các capability trong user namespace con không mặc nhiên áp dụng đối với tài nguyên được quản lý bởi initial namespace của host.

> **Lưu ý về namespace lồng nhau:** Cột thứ hai của `uid_map` là ID ở **user namespace cha trực tiếp**, không nhất thiết là ID cuối cùng trên host vật lý. Khi có nhiều cấp, phải ghép phép ánh xạ để suy ra danh tính ở initial namespace.

### 4.3. Trường hợp C — Ứng dụng chạy UID không phải root

Container có:

```dockerfile
USER 65532:65532
```

hoặc runtime yêu cầu UID 65532.

Điều này hạn đặc quyền của tiến trình **bên trong container**. Nếu không có user namespace mapping riêng, UID 65532 vẫn thường tương ứng UID 65532 trên host; nếu có remap, ID bên ngoài khác.

**Hai chiều cần kiểm soát độc lập:**

1. **UID trong container:** ứng dụng có cần chạy UID 0 hay không?
2. **Ánh xạ ra host:** user namespace có tạo ranh giới danh tính thêm không?

Với API và worker thông thường, lựa chọn tốt là **non-root bên trong**, cộng với user namespace khi nền tảng hỗ trợ và đã kiểm thử. Cùng lúc phải giảm capabilities, chặn privilege escalation và hạn mounts.

## 5. Đọc quyền thực tế: đừng chỉ chạy `whoami`

Để biết một container đang chạy với quyền gì, cần nhiều quan sát thay vì một lệnh.

### 5.1. Lệnh kiểm tra chỉ đọc

Trong container thử nghiệm được phép quan sát:

```bash
id
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Ý nghĩa:

- `id`: UID, GID và nhóm theo góc nhìn của tiến trình.
- `Uid/Gid` trong `/proc/self/status`: thông tin về real, effective, saved và filesystem IDs.
- `CapEff`: tập capability đang hiệu lực, biểu diễn dưới dạng bitmask hex.
- `CapBnd`: capability bounding set; giới hạn tập capability có thể được nhận theo các cơ chế liên quan.
- `NoNewPrivs`: có bật chế độ “không thêm đặc quyền” hay không.
- `Seccomp`: trạng thái chế độ lọc syscall đang áp dụng.
- `uid_map/gid_map`: phép ánh xạ UID/GID của user namespace hiện tại.

**Cách diễn giải thận trọng:** một bitmask `CapEff` khác 0 **không tự cho biết** capability cụ thể nào được cấp; cần công cụ phân tích phù hợp nếu muốn liệt kê. Giá trị `Seccomp: 2` chỉ cho biết có filter ở chế độ seccomp, chưa chứng minh filter đủ chặt hoặc chính sách đúng nhu cầu.

### 5.2. Lệnh `whoami` có thể gây hiểu nhầm

`whoami` thường dựa trên effective UID và tên tài khoản trong cơ sở dữ liệu user của môi trường. Tên `root` chủ yếu là **cách ánh xạ UID 0 sang chuỗi dễ đọc**.

- Container có `/etc/passwd` riêng với user space của image.
- UID có thể không có tên trong `/etc/passwd` nhưng vẫn hợp lệ để chạy.
- Tên tài khoản không cho biết user namespace mapping ra host.
- Quyền filesystem liên quan ID số, groups, ACL và các cơ chế chính sách, chứ không chỉ chuỗi tên.

Vì vậy, `uid=0` cộng với `uid_map` và capabilities có ý nghĩa hơn câu “tôi thấy shell hiển thị root”.

## 6. Capabilities: root có thể làm gì trong phạm vi đã cấp?

Linux capabilities chia quyền đặc biệt thành nhiều loại để tránh phải cấp mọi khả năng của root. Chúng rất quan trọng trong container vì runtime có thể **drop** những capability không cần.

| Capability | Ví dụ chức năng | Vì sao nên hạn chế? |
|---|---|---|
| `CAP_CHOWN` | Thay đổi owner file theo điều kiện kernel | Có thể tác động ownership dữ liệu được mount |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra permission bits/ACL | Tăng khả năng đọc/ghi file trong phạm vi áp dụng |
| `CAP_FOWNER` | Bỏ qua một số kiểm tra owner đối với thao tác file | Tăng quyền xử lý file ngoài nhu cầu |
| `CAP_NET_BIND_SERVICE` | Bind cổng đặc quyền nếu kernel yêu cầu | Chỉ giữ nếu ứng dụng thật sự cần |
| `CAP_NET_RAW` | Một số thao tác raw socket | Tăng khả năng tương tác network không cần cho API thông thường |
| `CAP_NET_ADMIN` | Quản lý nhiều cấu hình network trong namespace có quyền | Có thể thay đổi cấu hình mạng và đường lưu lượng |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị, tùy tài nguyên/namespace | Quyền rộng, dễ mở thêm bề mặt tấn công; tránh nếu không bắt buộc |
| `CAP_SYS_PTRACE` | Một số thao tác kiểm tra/điều khiển tiến trình | Có thể ảnh hưởng dữ liệu tiến trình khác trong phạm vi quyền |
| `CAP_SYS_MODULE` | Thao tác module kernel ở phạm vi được cho phép | Đặc biệt nhạy cảm với kernel host |
| `CAP_SETUID` / `CAP_SETGID` | Một số thao tác đổi danh tính người dùng/nhóm | Có thể làm phức tạp ranh giới identity |

### 6.1. Drop ALL là điểm xuất phát hợp lý

Trong Docker:

```bash
docker run --rm --cap-drop=ALL \
  --user 65532:65532 \
  --security-opt=no-new-privileges \
  alpine:3.20 id
```

Ví dụ chỉ chạy lệnh `id`, sử dụng image demo và không mount host directory hay socket. Mục đích là quan sát cách cấu hình **giảm đặc quyền**, không chứng minh mọi application đều chạy được với cấu hình đó.

Trong Kubernetes:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
  allowPrivilegeEscalation: false
```

Nếu chức năng yêu cầu capability cụ thể, hãy xác minh nhu cầu và **chỉ thêm lại capability đó**, không chọn privileged mode như lối tắt.

### 6.2. Một capability có luôn có hiệu lực trên host không?

Không. Capability chịu quy tắc liên quan **user namespace sở hữu tài nguyên**. Ví dụ, có một capability trong user namespace con không tự đồng nghĩa được điều khiển network interface hoặc mount của initial namespace host.

Vì vậy, cần hỏi đồng thời:

- Tiến trình có capability đó trong phạm vi nào?
- Tài nguyên mục tiêu thuộc namespace nào?
- Có đường mount/device/socket tới tài nguyên đó không?
- Seccomp, MAC và các policy khác có cho phép thao tác không?

### 6.3. Bỏ capability không sửa lỗ hổng ứng dụng

Nếu API có lỗi authorization cho phép người dùng đọc dữ liệu người khác, drop capabilities không tự sửa logic nghiệp vụ. Nếu API nắm DB credential có quyền rộng, kẻ tấn công có thể sử dụng quyền DB dù tiến trình chỉ là UID 65532 và không có capability đặc biệt.

**Capability hardening** giúp thu hẹp tác động hệ điều hành; cần kết hợp bảo mật ứng dụng, secrets và quyền dịch vụ đích.

## 7. Quyền tăng thêm qua setuid, file capabilities và `no_new_privs`

Trong Linux, một chương trình có setuid bit hoặc file capabilities có thể tạo thay đổi quyền khi tiến trình thực thi tệp đó, nếu các điều kiện kernel/filesystem/chính sách cho phép.

Vì thế, chỉ nhìn UID lúc container khởi chạy chưa mô tả hết những đường **tăng đặc quyền** có thể tồn tại.

### 7.1. `no_new_privs` làm gì?

Cờ Linux `no_new_privs` yêu cầu `execve` không trao thêm đặc quyền theo các cơ chế như setuid/setgid và file capabilities vượt quyền đang có, theo quy tắc kernel. Đây là một lớp giảm thiểu hữu ích trong container.

Ví dụ Docker:

```bash
docker run --rm --user 65532:65532 \
  --security-opt=no-new-privileges \
  alpine:3.20 id
```

Trong Kubernetes, cấu hình tương ứng thường được yêu cầu bằng:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

**Giới hạn:** `allowPrivilegeEscalation: false` không tự chặn mọi hình thức tấn công, đánh cắp credential hoặc lỗi kernel. Theo hành vi Kubernetes/Linux, thuộc tính này không mang lại bảo đảm mong muốn khi container privileged hoặc được cấp `CAP_SYS_ADMIN`; cần tránh những quyền đó với ứng dụng thông thường.

### 7.2. `nosuid` trên mount có liên quan gì?

Mount option `nosuid` hạn các cơ chế đặc quyền qua setuid/file capabilities ở filesystem theo quy tắc tương ứng. Nó là một lớp riêng so với `no_new_privs`. Với volume tạm của ứng dụng, còn có thể cân nhắc `noexec`/`nodev` nếu hạ tầng và chức năng hỗ trợ; các tùy chọn này cũng có giới hạn và không thay thế quyền tối thiểu.

**Điểm học:** không nên chỉ dựa vào một tùy chọn; cần ghép **UID non-root + capabilities tối thiểu + không tăng quyền + mount và syscall policy**.

## 8. `--privileged`: tại sao đây là một ngoại lệ rất lớn?

`docker run --privileged` hoặc `securityContext.privileged: true` thường mở rộng đáng kể đặc quyền của container, khả năng truy cập thiết bị và loại bỏ/giảm hiệu lực của nhiều kiểm soát bảo mật runtime.

Nhiều người dùng privileged chỉ để xử lý lỗi như:

- Ứng dụng không ghi được vào thư mục.
- Không bind được cổng.
- Không thấy một thiết bị.
- Công cụ build không hoạt động do thiếu khả năng kernel.
- Một thao tác mạng thất bại.

Đây thường là dấu hiệu **chưa xác định chính xác quyền cần thiết**, không phải chứng minh container phải chạy privileged.

### 8.1. So sánh các lựa chọn

| Nhu cầu | Cách xác minh | Điều nên ưu tiên trước privileged |
|---|---|---|
| Ghi file cache | Owner/mode/ACL/mapping, đường dẫn, rootfs/volume | Volume ghi đúng đường dẫn, quyền tối thiểu |
| Nghe cổng HTTP | Cổng thực, service routing, kernel behavior | Lắng nghe cổng 8080 và dùng Service/ingress |
| Gọi thiết bị | Thiết bị thực cần dùng, driver, interface | Cấp đúng thiết bị và quyền phù hợp theo platform |
| Công cụ cần capability | Syscall/capability nào thất bại? | Thêm đúng capability được review, không cấp ALL |
| Quan sát host | Dữ liệu nào cần thu, cách thu hỗ trợ | Agent hệ thống riêng, quyền giới hạn và node isolation |
| Build image | Builder cần daemon nào, credential gì? | Rootless builder/remote builder hoặc pipeline chuyên dụng |

Một workload hệ thống đặc biệt **có thể thực sự cần** một số đặc quyền. Khi đó cần ngoại lệ có chủ sở hữu, phạm vi namespace/node, lý do kỹ thuật, kiểm thử, audit và chính sách bổ sung.

### 8.2. Privileged không phải điều kiện duy nhất để gặp rủi ro host

Container **không privileged** vẫn có thể rủi ro nếu được cấp:

- Host mount nhạy cảm với quyền ghi.
- Socket điều khiển container daemon có quyền cao.
- Service account có quyền tạo/sửa tài nguyên rộng.
- Credential cloud/DB quá mức.
- Capabilities mạnh không cần thiết.
- Network rộng tới các dịch vụ quan trọng.

Do đó review phải **liệt kê tài nguyên và quyền thực cấp**, thay vì chỉ kiểm tra mỗi trường `privileged`.

## 9. HostPath, bind mount và Docker socket: cầu nối tới host

Các cơ chế chia sẻ dữ liệu và quản lý là nơi sự khác biệt giữa root container và root host trở nên đặc biệt quan trọng.

### 9.1. Bind mount/hostPath tạo đường truy cập trực tiếp

Khi một đường dẫn host được mount vào container:

- Tiến trình có thể tương tác với đường dẫn đó qua góc nhìn filesystem của nó.
- Quyền đọc/ghi phụ thuộc UID/GID mapping, permissions, ACL, capabilities trong phạm vi áp dụng, mount options và MAC.
- Mount read-only giúp hạn ghi ở mount đó nhưng không chứng minh toàn bộ dữ liệu host an toàn.
- Nếu gắn thư mục rất nhạy cảm của host, quyền truy cập sai có thể làm vượt phạm vi container mong muốn.

Ví dụ **cần tránh trong ứng dụng thông thường**: mount toàn bộ thư mục cấu hình hệ thống của host vào container để “dễ debug”. Lựa chọn hợp lý hơn là chỉ cấp file/volume cụ thể, read-only nếu đủ chức năng, với policy kiểm soát ai được phép tạo Pod chứa hostPath.

### 9.2. Vì sao `chmod 777` không phải cách sửa quyền?

Nếu ứng dụng không ghi được bind mount, có thể do UID/GID container **không trùng** owner bên ngoài, đặc biệt khi bật user namespace remapping. Mở `0777` có thể cho nhiều chủ thể không mong muốn đọc/sửa dữ liệu.

Quy trình đúng:

1. Xác định tiến trình có UID/GID nào bên trong.
2. Đọc `uid_map`/`gid_map` để biết ID tương ứng ở namespace cha.
3. Kiểm tra owner/mode/ACL của đường dẫn trên storage tương ứng.
4. Kiểm tra mount đang read-only hay read-write.
5. Xác định có SELinux/AppArmor hoặc storage backend đặc thù không.
6. Cấp đúng quyền cho đường dữ liệu **dành riêng** và kiểm thử trên môi trường thử.

Không thay ownership hàng loạt trên dữ liệu dùng chung khi chưa đánh giá các workload khác.

### 9.3. Socket container runtime nguy hiểm ở đâu?

Giả sử container được phép truy cập `/var/run/docker.sock` của một Docker daemon chạy với đặc quyền root host. Nếu tiến trình gửi được lệnh tới daemon, **daemon sẽ hành động với quyền của chính daemon** và có thể tạo/quản lý container theo khả năng của nó.

Điều đó khác với câu hỏi “process bên trong có UID 0 hay không”:

- Tiến trình non-root có thể vẫn rủi ro **nếu được cấp quyền truy cập socket**.
- User namespace remapping không tự bảo đảm quyền của daemon root bị hạn.
- Runtime API có thể trở thành một đường kiểm soát host độc lập với capability của tiến trình caller.

**Nguyên tắc:** Không mount runtime socket vào Pod ứng dụng hoặc CI job theo mặc định; nếu công cụ build cần quyền quản lý container, dùng kiến trúc builder và danh tính có phạm vi phù hợp.

## 10. User namespace: một lớp giảm quyền của root bên trong

User namespace cho phép **UID/GID trong container không nhất thiết trùng UID/GID ở host**. Đây là cơ chế quan trọng đối với threat model khi ứng dụng hoặc công cụ phải hoạt động với UID 0 trong môi trường riêng.

### 10.1. Đọc mapping đúng

Một dòng `uid_map` có dạng:

```text
inside_start outside_start length
```

Ví dụ:

```text
0 100000 65536
```

Trong dải 0..65535:

\[
UID_{\text{cha}} = 100000 + UID_{\text{trong}}
\]

Do đó UID 0 bên trong thành 100000 ở namespace cha; UID 1000 thành 101000. UID ngoài dải **không được ánh xạ**.

### 10.2. `uid_map` và `gid_map` là hai phép ánh xạ độc lập

Ví dụ:

```text
uid_map: 0 100000 65536
gid_map: 0 200000 65536
```

UID 1000 bên trong → 101000 ở cha, nhưng GID 1000 → 201000. Sự khác nhau này ảnh hưởng group access và volume.

Kernel kiểm soát ai được phép thiết lập mapping; không thể tùy ý yêu cầu UID 0 bên trong tương ứng UID 0 host từ một tiến trình không có quyền phù hợp.

### 10.3. “Root ở user namespace” vẫn có quyền nào đó

Khi tạo user namespace, tiến trình có thể có capabilities trong phạm vi namespace mới theo quy tắc kernel. Những quyền đó vẫn có thể sử dụng cho **tài nguyên do namespace đó sở hữu**. Vì vậy không nên cấp thêm capabilities hoặc mount không cần thiết chỉ vì “đã remap”.

User namespace không tự:

- Mã hóa hoặc ẩn credential mà ứng dụng được phép đọc.
- Chặn network egress tới DB/API.
- Ngăn lỗ hổng trong ứng dụng.
- Cập nhật kernel/runtime.
- Vô hiệu hóa Kubernetes service account token.
- Xác thực nguồn gốc image.

Nó là lớp cô lập **danh tính và một phần quyền kernel**, không phải lớp phòng thủ thay thế toàn bộ hệ thống.

## 11. Rootless container engine, userns-remap và non-root: ba thuật ngữ khác nhau

Một nhầm lẫn phổ biến là gọi mọi hệ thống có UID 0 được ánh xạ ra ID khác là “rootless”.

### 11.1. Non-root application

Ứng dụng chạy như UID 1000/65532 trong container, do Dockerfile `USER` hoặc runtime `--user`/`runAsUser` quyết định.

- Mục tiêu: không cấp quyền root cho tiến trình ứng dụng.
- Không tự đảm bảo daemon runtime chạy không phải root.
- Không tự bật user namespace.

### 11.2. User namespace remapping

Container runtime tạo mapping UID/GID của container sang dải ID ở namespace cha.

- Mục tiêu: giảm sự trùng danh tính root bên trong với root host.
- Một daemon root host có thể vẫn vận hành engine.
- Có yêu cầu về subordinate IDs, mounts và filesystem/storage.

### 11.3. Rootless engine

Một số engine hỗ trợ chạy daemon và container dưới danh tính người dùng không đặc quyền, dùng user namespaces và các cơ chế phụ trợ.

- Mục tiêu: giảm quyền của **thành phần quản lý container** trên host.
- Có giới hạn hoặc khác biệt về network, cổng, storage, devices và cách quản trị.
- Không tự loại bỏ root bên trong container hay lỗi ứng dụng.

| Tình huống | App UID trong container | Ánh xạ UID | Daemon root host? | Điều cần lưu ý |
|---|---|---|---|---|
| Chỉ dùng `USER 65532` | Non-root | Có thể không | Tùy engine | App ít quyền nhưng engine/host vẫn cần bảo vệ |
| Root app với userns-remap | Có thể là UID 0 | Ánh xạ root sang ID không đặc quyền | Có thể có | Giảm quyền host theo mapping, app vẫn root trong namespace |
| Non-root app + userns-remap | Non-root | Có | Có thể có | Kết hợp hai lớp identity |
| Rootless engine | Tùy image/config | Thường dùng user namespace | Thiết kế để tránh daemon root | Phải kiểm tra implementation và quyền socket riêng |

**Rootless engine không có nghĩa mọi image/Pod của tổ chức đã chạy non-root.** Từng lớp cần kiểm tra riêng.

## 12. Dockerfile: thiết kế ứng dụng không cần root

Ngay từ lúc build, nên giảm nhu cầu đặc quyền của ứng dụng.

Ví dụ ứng dụng Node.js triển khai dịch vụ HTTP cổng 8080; cấu trúc minh họa:

```dockerfile
# Dùng base image đã được kiểm tra và pin digest trong pipeline thực tế.
FROM node:22-alpine

WORKDIR /app

# Tách dependency để kiểm soát cache; đảm bảo lockfile tồn tại.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --chown=10001:10001 . .

# Tránh ứng dụng cần quyền ghi vào source directory.
USER 10001:10001
EXPOSE 8080
CMD ["node", "server.js"]
```

**Điều cần hiểu:**

- `USER 10001:10001` chọn UID/GID mặc định của tiến trình khi khởi chạy image.
- `COPY --chown` có thể giúp đảm bảo những file ứng dụng cần đọc thuộc owner phù hợp. Nên kiểm tra quyền file cụ thể và không cho ghi nhiều hơn mức cần.
- `EXPOSE 8080` mô tả cổng dự kiến, không tự mở port trên host và không thực hiện authorization.
- Image vẫn cần scan/SBOM, quản lý registry, kiểm tra dependency và kiểm thử.
- Thực tế nên dùng multi-stage build khi phù hợp; không sao chép secrets/build artifacts ngoài nhu cầu.
- Phiên bản và tag base image ở ví dụ là **minh họa**; production nên sử dụng digest đã xác minh và chính sách cập nhật.

Không phải mọi ứng dụng có thể chuyển non-root chỉ bằng một dòng `USER`: cần điều chỉnh đường ghi, cổng, quyền cache, certificate, health checks và cách log. **Chẩn đoán yêu cầu thực tế** giúp tránh giải pháp cấp root vô điều kiện.

## 13. Docker: ví dụ so sánh cấu hình runtime

### 13.1. Container UID 0 theo mặc định không được xem là an toàn chỉ vì chạy trong Docker

Một số image mặc định khởi chạy root. Dù Docker runtime có nhiều giới hạn mặc định, việc giữ root có thể làm tăng hậu quả nếu ứng dụng bị chiếm, đặc biệt khi mount/credential quá rộng.

### 13.2. Quan sát non-root và giới hạn quyền

Trên máy thử nghiệm được phép dùng Docker:

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Bài thực hành không mount host directory/socket hoặc cấp privileged. Khi chạy thành công:

- `id` thể hiện UID/GID không phải root.
- `uid_map` cho biết có user namespace remapping thực tế hay không.
- `--read-only` làm root filesystem không ghi được, còn `/tmp` là nơi ghi tạm đã cấp.
- `--cap-drop=ALL` bỏ tập capability bổ sung.
- `no-new-privileges` giới hạn các đường tăng đặc quyền qua thực thi chương trình.

**Diễn giải:** không được kết luận “đã bật user namespace” chỉ vì thấy UID 65532. Nếu mapping phản ánh initial namespace, đó vẫn là non-root application nhưng không có thêm remap.

### 13.3. Thử nguyên tắc “deny by default”

Nếu ứng dụng có lỗi `Permission denied` khi chạy cấu hình hạn quyền, hãy xác định nó đang cần **quyền gì để thực hiện chức năng hợp pháp**, thay vì lập tức:

- Bật `--privileged`.
- Chuyển lại UID 0.
- Thêm tất cả capabilities.
- Mount root filesystem của host.
- Mở quyền `chmod 777`.

Một ứng dụng API thông thường thường chỉ cần cổng TCP không đặc quyền, một hoặc vài vùng ghi tạm và quyền tới các dịch vụ dữ liệu theo phạm vi đã định.

## 14. Kubernetes: thiết lập `securityContext` và chính sách Pod

Trong Kubernetes, `securityContext` là nơi đặt nhiều yêu cầu về danh tính và giới hạn quyền runtime.

### 14.1. Pod mẫu

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payment-api-demo
  namespace: demo-security
  labels:
    app: payment-api-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Thay <verified-digest> bằng digest thật của image đã kiểm tra.
      image: registry.example.com/payments/api@sha256:<verified-digest>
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

Đây là **mẫu học tập**: phải tạo namespace, thay digest giả bằng digest thật, chuẩn bị image tương thích UID và kiểm thử ứng dụng. Sử dụng Pod trực tiếp phù hợp để minh họa; production thường dùng Deployment/StatefulSet/Job và policy theo nhu cầu.

### 14.2. Đọc từng trường

| Trường | Mục đích | Giới hạn/điều kiện |
|---|---|---|
| `runAsNonRoot: true` | Yêu cầu workload không chạy UID root trong container | Không tự tạo user namespace hay sửa volume ownership |
| `runAsUser: 65532` | Đặt UID tiến trình | Image/file permissions phải tương thích |
| `runAsGroup: 65532` | Đặt primary GID | Còn supplementary groups và volume policy cần kiểm tra |
| `seccompProfile: RuntimeDefault` | Dùng profile seccomp mặc định của runtime | Hành vi/profile thực tế phụ thuộc runtime |
| `allowPrivilegeEscalation: false` | Hạn cơ chế tăng đặc quyền | Không thay thế capabilities/mount policy |
| `capabilities.drop: ["ALL"]` | Bỏ capability bổ sung | Chỉ thêm khi cần rõ ràng và được chấp thuận |
| `readOnlyRootFilesystem: true` | Hạn ghi vào rootfs | Volume mount có quyền ghi vẫn có thể ghi |
| `automountServiceAccountToken: false` | Không tự gắn token K8s API khi ứng dụng không cần | Không thay quyền DB/cloud hoặc những credential khác |
| `resources.requests/limits` | Quản trị tài nguyên | Không phải ranh giới chống mọi DoS |
| `emptyDir` | Cấp vùng ghi tạm theo nhu cầu | Dữ liệu tồn tại trong vòng đời Pod, cần bảo vệ quyền và giới hạn |

### 14.3. `securityContext` có cấp thiết để workload thực sự chạy đúng policy?

Có: cấu hình phải được **admission/runtime chấp nhận**, và phải xác minh Pod đã chạy với giá trị mong đợi. Kubernetes Pod Security Standards (Baseline/Restricted) có thể giúp giới hạn cấu hình nguy hiểm, nhưng không thay thế xác minh image, RBAC, NetworkPolicy, secrets hay bản vá host.

**Pod Security Admission** có thể thực thi Pod Security Standards ở namespace; nên biết namespace đang chạy chính sách ở chế độ `enforce`, `audit` hay `warn`, và chính sách cluster có giải pháp bổ sung hay không.

## 15. `runAsUser`, `runAsNonRoot` và `hostUsers` khác nhau thế nào?

Một số cấu hình dễ bị nhầm:

| Cơ chế | Câu hỏi nó trả lời | Điều không tự đảm bảo |
|---|---|---|
| Dockerfile `USER 1000` | Image gợi ý chạy với UID nào? | Runtime có thể ghi đè; không tự bật user namespace |
| Docker `--user 1000:1000` | Container chạy UID/GID nào theo runtime? | Không bảo đảm engine/rootless hay remap |
| Kubernetes `runAsUser: 1000` | Tiến trình chạy UID nào trong container? | Không tự tạo user namespace |
| Kubernetes `runAsNonRoot: true` | Có bắt buộc UID không phải root? | Không tự cấp UID cụ thể hoặc sửa file permissions |
| Kubernetes `runAsGroup` | Primary GID nào? | Không quản lý toàn bộ supplementary groups |
| Kubernetes `fsGroup` | Group hỗ trợ truy cập một số volume theo cơ chế Kubernetes/storage | Không thay thế UID mapping hoặc ACL mọi filesystem |
| Kubernetes `hostUsers: false` (nếu hỗ trợ) | Pod có yêu cầu dùng user namespace riêng so với host? | Không tự sửa CVE/kernel, không thay token/RBAC/network |
| User namespace remapping ở runtime | UID trong container ánh xạ tới UID ngoài nào? | Không tự chạy app non-root hay daemon rootless |
| Rootless engine | Thành phần điều khiển container có chạy không cần root host? | Không tự bảo vệ ứng dụng và dữ liệu |

**Trong thiết kế an toàn**, dùng `runAsNonRoot` cùng UID/GID phù hợp, sau đó cân nhắc user namespace để giảm trùng định danh với host nếu runtime/cluster và loại volume hỗ trợ.

### 15.1. Khi nào Kubernetes `hostUsers: false` hữu ích?

Trên cluster Linux hỗ trợ **Pod user namespaces**, cấu hình này có thể tạo một lớp mapping danh tính khác host. Tuy nhiên, khả năng hỗ trợ phụ thuộc Kubernetes version, kubelet, runtime, kernel, loại volume và triển khai thực tế.

Không mặc định mọi cluster đã bật hoặc hỗ trợ trường đó. Trước khi dùng, kiểm tra tài liệu đúng phiên bản nền tảng, admission policy và kiểm thử storage/volume.

Nếu ứng dụng non-root được bật song song, lợi ích được kết hợp:

1. Tiến trình không chạy UID 0 trong container.
2. UID/GID trong container có thể tương ứng ID không đặc quyền khác ở host.
3. Capabilities/syscalls/mounts vẫn được giới hạn bằng các policy riêng.

## 16. Quyền truy cập volume: vì sao chuyển non-root có thể làm ứng dụng lỗi?

Một ứng dụng ghi cache tại `/var/lib/app`. Image cũ chạy root nên có thể ghi. Khi đổi sang `runAsUser: 10001`, Pod nhận `Permission denied`.

Có thể do:

- Thư mục trong image do root sở hữu, mode không cho user khác ghi.
- Bind mount/volume do UID/GID khác sở hữu.
- User namespace remapping làm UID bên ngoài khác UID bên trong.
- Root filesystem được chuyển thành read-only.
- Filesystem ACL, mount options hoặc AppArmor/SELinux chặn thao tác.
- CSI/storage backend có chính sách ownership riêng.

### 16.1. Quy trình xử lý

1. Xác nhận đường dẫn bị lỗi nằm trong **image rootfs hay mounted volume**.
2. Đọc `id` và `uid_map`/`gid_map` của tiến trình.
3. Xác định owner/permission của file và mọi thư mục cha, gồm ACL khi có.
4. Xem mount read-only/read-write, `fsGroup` và policy storage.
5. Đổi thiết kế để ứng dụng chỉ ghi vùng dữ liệu thực sự cần.
6. Áp ownership/ACL chính xác cho vùng riêng hoặc dùng cơ chế idmapped mount khi nền tảng hỗ trợ.
7. Kiểm thử read/write với UID/GID đích và backup/rollback.

### 16.2. Vì sao không dùng giải pháp “chạy root là xong”?

Chuyển lại root có thể che lỗi thiết kế quyền filesystem. Nếu API bị RCE, kẻ tấn công cũng sẽ có phạm vi quyền file lớn hơn.

Tốt hơn là **khởi tạo volume hoặc thư mục bằng quy trình đã kiểm soát** rồi chạy ứng dụng non-root. Một init container có đặc quyền hơn, nếu thật sự cần, cũng phải được hạn quyền, kiểm tra rủi ro và không dùng làm lối tắt mặc định.

### 16.3. Quyền nhóm cần lưu ý

Kubernetes hỗ trợ `runAsGroup` và `fsGroup` cho những nhu cầu khác nhau. Việc kế thừa/chèn supplementary groups tùy cấu hình image, policy và khả năng của nền tảng.

Đừng cho rằng một Pod có UID đúng nghĩa là quyền group đã đúng. Cần kiểm tra owner GID, nhóm bổ sung, mount policies và hành vi của storage driver.

## 17. Service account token và cloud identity: non-root vẫn có thể bị lạm dụng

Hãy xét tình huống:

- API chạy UID 65532, drop ALL capabilities, seccomp RuntimeDefault.
- Pod được mount Kubernetes service account token.
- RBAC cho phép service account đọc Secrets ngoài nhu cầu.
- Ứng dụng có lỗi RCE.

Dù tiến trình **không phải root** ở mức Linux, kẻ tấn công có thể lợi dụng **token hoặc credential mà ứng dụng được phép đọc**. Dịch vụ đích sẽ đánh giá danh tính/token và RBAC, không phụ thuộc chỉ vào UID trên filesystem của container.

### 17.1. Ranh giới khác nhau cần kiểm soát riêng

| Lớp quyền | Ví dụ | Kiểm soát |
|---|---|---|
| Linux process UID/capabilities | UID 65532, drop ALL | `securityContext`, user namespace, seccomp, MAC |
| Kubernetes API identity | `system:serviceaccount:payments:api` | RBAC tối thiểu, tắt automount token nếu không dùng, API audit |
| Cloud identity | OIDC federation/managed identity | IAM role tối thiểu, trust policy hẹp, audit, token lifetime |
| Database credential | DB user riêng cho API | Grants đúng schema/action, rotation, DB audit |
| Registry/CI credential | Token push image | Quyền repo/release riêng, hạn lifetime, audit và provenance |

Đây là lý do **không thể đánh giá rủi ro chỉ bằng UID 0 hay UID 65532**.

### 17.2. Ví dụ về blast radius

```mermaid
flowchart TB
    START["Lỗi RCE trong API"]
    ROOT{"Tiến trình có root/capability mạnh?"}
    HOST["Rủi ro tác động filesystem / node tăng"]
    LIMITED["Lớp quyền OS giúp giới hạn tác động"]
    TOKEN{"Có token/credential tới dịch vụ khác?"}
    DEST{"RBAC/IAM/DB authz cho phép gì?"}
    IMPACT["Có thể truy cập dữ liệu/tài nguyên theo quyền đích"]
    DENY["Đường đi bị hạn bởi quyền, policy hoặc mạng"]
    START --> ROOT
    ROOT -->|"Có"| HOST
    ROOT -->|"Không / giới hạn"| LIMITED
    HOST --> TOKEN
    LIMITED --> TOKEN
    TOKEN -->|"Không"| DENY
    TOKEN -->|"Có"| DEST
    DEST -->|"Có quyền"| IMPACT
    DEST -->|"Bị từ chối"| DENY
```

Sơ đồ cho thấy **hai nhánh rủi ro độc lập**: đặc quyền OS/host và credential ở dịch vụ đích. Giảm root giúp một nhánh, nhưng cần RBAC/IAM/secrets và network để kiểm soát nhánh còn lại.

## 18. Tình huống an ninh: từ RCE đến host có tự động xảy ra không?

Một báo cáo phát hiện RCE ở tiến trình chạy UID 0 trong container. Vội kết luận “host đã bị xâm nhập” có thể dẫn đến sai phạm vi, nhưng bỏ qua quyền root cũng nguy hiểm.

Hãy dùng mô hình điều kiện:

```mermaid
flowchart TB
    RCE["RCE trong ứng dụng container"]
    ID["Xác định UID/GID, uid_map, CapEff"]
    MOUNTS["Kiểm tra mounts, devices, namespaces, socket runtime"]
    POL["Kiểm tra seccomp, MAC, no_new_privs, kernel/runtime patch"]
    PATH{"Có đường vượt phạm vi và dấu hiệu khai thác?"}
    POD["Điều tra trong Pod: dữ liệu và credential được phép"]
    NODE["Nâng phạm vi: node và workload cùng node"]
    K8S["Đối chiếu API/cloud/DB audit theo identity"]
    RCE --> ID
    ID --> MOUNTS
    MOUNTS --> POL
    POL --> PATH
    PATH -->|"Chưa có bằng chứng"| POD
    PATH -->|"Có dấu hiệu đáng tin"| NODE
    POD --> K8S
    NODE --> K8S
```

### 18.1. Điều cần xác minh

- **UID 0 trong namespace nào?** `uid_map` có thể cho thấy mapping khác host.
- **Có capability nào?** `CapEff/CapBnd`, securityContext.
- **Có tài nguyên host được chia sẻ?** hostPath/bind mount, device, socket.
- **Có chế độ privileged hay host namespace?**
- **Kernel/runtime có lỗ hổng đã biết hoặc dấu hiệu khai thác không?**
- **Tiến trình có credential gì?** token, DB role, cloud identity.
- **Có dấu hiệu thực tế trên node?** process/network/filesystem/audit ngoài Pod.
- **Image/digest và quyền registry có đúng nguồn?** RCE có thể là lỗi ứng dụng hoặc artifact rủi ro.

### 18.2. Bốn kết luận nên phân biệt

| Quan sát | Kết luận phù hợp |
|---|---|
| `id` cho UID 0 trong container | Có UID 0 trong ngữ cảnh tiến trình; chưa đủ kết luận quyền host |
| Container có userns remap | Danh tính bên trong/ngoài được tách theo mapping; chưa đủ kết luận mọi rủi ro bị loại bỏ |
| Container được mount socket daemon root | Có đường điều khiển nhạy cảm cần ưu tiên đánh giá dù tiến trình có non-root |
| Node xuất hiện process/credential bất thường có liên hệ thời gian | Cần điều tra khả năng vượt ranh giới và ảnh hưởng workload cùng node |

Bản chất của điều tra là **từ dấu hiệu → bằng chứng → phạm vi**, không suy từ một trường cấu hình ra kết luận toàn hệ thống.

## 19. Bảo mật root trong chuỗi cung ứng image và registry

Bảo mật root không bắt đầu từ lúc Pod chạy. Một Dockerfile dùng root để cài package và sao chép file có thể tạo image với ownership/permission khác mong đợi, làm ứng dụng phụ thuộc vào quyền root khi khởi chạy.

### 19.1. Thiết kế image

- Chọn base image đáng tin, được duy trì và ít thành phần không cần.
- Tách build/runtime bằng multi-stage khi phù hợp.
- Cài dependency ở build stage, tránh để trình quản lý gói/debug tool trong final image nếu không cần.
- Tạo thư mục ghi và permission chính xác; đặt `USER` non-root trong final stage.
- Tránh secret trong `ARG`/`ENV`/Dockerfile layer hoặc `COPY` nhầm file nhạy cảm.
- Quét dependency/image, tạo **SBOM** và kiểm tra thuộc tính image trước phát hành.

**SBOM không mô tả đầy đủ quyền runtime.** Nó giúp biết các thành phần phần mềm; UID, capabilities, mounts và kernel version là trạng thái/cấu hình khác cần kiểm tra.

### 19.2. Quyền build khác quyền runtime

Build image đôi khi cần root để cài package hoặc thiết lập file ownership. Điều đó **không bắt buộc** ứng dụng runtime phải chạy root.

Mô hình phổ biến:

```mermaid
flowchart LR
    CODE["Source + dependency"] --> BUILD["Build stage: công cụ build và quyền cần thiết"]
    BUILD --> FINAL["Final image: chỉ app, quyền file chính xác"]
    FINAL --> REG["Registry: digest, scan, SBOM, provenance"]
    REG --> DEPLOY["Deploy: UID non-root + securityContext"]
    DEPLOY --> RUN["Runtime: node kernel + policy + monitoring"]
```

Kẻ tấn công có thể đưa mã độc vào artifact từ pipeline/registry hoặc khai thác API khi chạy. Vì vậy, giới hạn root cần phối hợp với **nguồn gốc image và policy deploy**.

### 19.3. Cẩn thận với tag image

Tag như `api:prod` có thể thay đổi nội dung mà không đổi tên. Dùng digest đã xác minh và policy kiểm tra chữ ký/provenance nếu hệ thống yêu cầu. Image do đúng nguồn ký **không tự chứng minh** không có lỗi hoặc quyền container đã hạn.

## 20. Giám sát root và đặc quyền ở runtime

Giám sát nên phát hiện **thay đổi ngoài baseline** và các hành vi không hợp chức năng workload, thay vì cảnh báo đơn thuần mọi tiến trình UID 0.

### 20.1. Những tín hiệu hữu ích

| Tín hiệu | Điều cần hỏi | Bằng chứng cần đối chiếu |
|---|---|---|
| Pod mới chạy root dù manifest chuẩn yêu cầu non-root | Có thay đổi image, securityContext hay admission? | Pod spec, deploy diff, image digest, policy result |
| Pod được tạo với `privileged: true` | Ai yêu cầu, vì sao? | Kubernetes API audit, user/SA, change request |
| Cấp `CAP_SYS_ADMIN` hoặc capability lạ | Có chức năng thực sự cần quyền đó? | Pod spec, process events, exception record |
| HostPath hoặc runtime socket mount mới | Phạm vi và quyền dữ liệu/daemon? | Pod volumes, admission log, node telemetry |
| Process tạo shell/exec bất thường | Có phải debug hợp lệ hay ứng dụng bị khai thác? | Process tree, container image, deployment history |
| Ghi vào đường nhạy cảm hoặc thay owner bất thường | UID mapping/mount cho phép gì? | File events, `uid_map`/`gid_map`, owner/ACL |
| Gọi Kubernetes API khác chức năng | Service account có token/RBAC nào? | API audit, response code, bindings |
| Kernel/runtime báo sự cố | Workload nào cùng node, bản vá đang ở trạng thái nào? | Node inventory, kernel/runtime logs, Pod placements |

### 20.2. Gắn sự kiện với đúng danh tính

Một event “UID 0” có thể không đủ khi user namespace được bật. Nên đối chiếu:

- Cluster, node, namespace Kubernetes, Pod UID, container ID.
- Image digest và revision/Deployment.
- UID/GID bên trong cùng mapping tới namespace cha khi cần.
- Tập capabilities và `securityContext`.
- Host mount, volumes, socket, device.
- Process path/cmdline, syscall/network/DB/API telemetry.
- Thời gian, thay đổi release và danh tính người thực hiện.

**Không log secrets** hoặc bearer token thô vào cảnh báo. Lưu bằng chứng ở nơi có quyền truy cập và retention phù hợp.

## 21. Ứng phó sự cố nếu nghi ngờ root trong container bị lạm dụng

### Bước 1 — Phân loại quyền thực tế

Xác định tiến trình bị ảnh hưởng có UID/GID, mapping và capabilities nào; có host mounts, socket, privileged hay không. Không đưa kết luận về host trước khi kiểm chứng.

### Bước 2 — Bảo toàn bằng chứng

Lưu Pod spec, image digest, container/runtime events, process tree, log, network flow, Kubernetes API audit, RBAC và thông tin node liên quan. Chọn phương pháp thu thập phù hợp để tránh thay đổi bằng chứng quan trọng.

### Bước 3 — Hạn chế lan rộng

Tùy chính sách vận hành:

- Cô lập kết nối của Pod bị nghi ngờ.
- Thu hồi/rotate credential có nguy cơ lộ.
- Tạm dừng rollout từ artifact nghi vấn.
- Nếu có chỉ dấu node compromise, đánh giá cách ly/replace node và workload cùng node.
- Không chỉ xóa Pod rồi coi như kết thúc: credential, node và code gốc có thể còn ảnh hưởng.

### Bước 4 — Khắc phục nguyên nhân

Sửa lỗi ứng dụng hoặc pipeline, đưa image/runtime về cấu hình non-root, bỏ đặc quyền và mount dư thừa; cập nhật kernel/runtime và sửa RBAC/network/secret scoping khi cần.

### Bước 5 — Khôi phục và kiểm chứng

Rebuild image từ nguồn đáng tin, xác minh digest/provenance, triển khai qua policy, kiểm tra quyền thực chạy, theo dõi event bất thường và xác nhận dịch vụ hoạt động bình thường.

### Bước 6 — Hậu kiểm

Lập timeline theo bằng chứng, xác định điều kiện làm đường tấn công có thể thành công, bổ sung guardrails (admission, policy as code, test) và owner cho từng hành động.

## 22. Bài thực hành an toàn: so sánh root và non-root

> **Điều kiện:** dùng máy thử nghiệm hoặc môi trường lab được phép chạy Docker/Kubernetes. Chỉ quan sát quyền; không tạo container privileged, không mount host socket hay chỉnh permission dữ liệu host.

### 22.1. Quan sát UID và mapping trong image demo

```bash
docker run --rm alpine:3.20 sh -c '
  echo "Identity:"
  id
  echo "UID mapping:"
  cat /proc/self/uid_map
  echo "GID mapping:"
  cat /proc/self/gid_map
  echo "Security flags:"
  grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status
'
```

**Câu hỏi:** Nếu `id` hiển thị UID 0, có thể nói container có toàn quyền host không?  
**Đáp án:** Không. Cần mapping, capabilities, mounts, policy, runtime và node. Đây là điều kiện cần phân tích, chưa phải kết luận.

### 22.2. Quan sát với UID không phải root, không có capabilities

```bash
docker run --rm \
  --user 65532:65532 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  alpine:3.20 sh -c '
    id
    cat /proc/self/uid_map
    grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status
  '
```

So sánh:

- UID/GID khác 0.
- `CapEff` thường về 0 nếu capability đã drop; kiểm tra giá trị thực tế.
- `NoNewPrivs` có thể đổi theo cấu hình runtime.
- `uid_map` có thể giống trước, vì chọn non-root không tự bật user namespace.

Đừng dùng `uname -r` để suy image distro: Linux container dùng kernel của host Linux (có thể là VM bên dưới Docker Desktop).

### 22.3. Kiểm tra Pod Kubernetes bằng quyền đọc

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Từ Pod spec/status, hãy ghi:

- `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation`.
- `privileged`, `capabilities` và `seccompProfile`.
- `hostPID`/`hostNetwork`/`hostIPC`, `hostPath` và volume mounts.
- Service account token và quyền liên quan.
- Node, image ID/digest theo trạng thái sẵn có.

**Lưu ý:** Không có trường trong YAML không nhất thiết đồng nghĩa “an toàn” hoặc “không có policy”. Giá trị có thể đến từ defaults, admission hoặc runtime. Muốn chứng minh thực thi cần kết hợp trạng thái Pod, runtime và hạ tầng.

### 22.4. Câu hỏi nghiệm thu

1. Có thể chỉ từ `USER 65532` khẳng định user namespace bật? **Không.**
2. Container UID 0 có `uid_map: 0 100000 65536` thì UID 0 ở namespace cha là gì? **100000.**
3. Container non-root nhưng được quyền socket daemon root có thể rủi ro? **Có, quyền socket là đường điều khiển độc lập.**
4. `allowPrivilegeEscalation: false` có sửa lỗi SQL injection? **Không; đó là lỗi ứng dụng.**
5. `readOnlyRootFilesystem` có cấm ghi mọi volume? **Không, chỉ áp lên root filesystem; mounts có quyền riêng.**

## 23. Phân tích bốn kịch bản có lời giải

### Kịch bản A — RCE trong web API chạy UID 0, không privileged

Một container API chạy UID 0, không dùng user namespace riêng, có drop nhiều capabilities, seccomp và root filesystem read-only. API có lỗi RCE.

**Câu hỏi:** Có phải máy chủ bị chiếm ngay?  
**Đáp án:** Không thể kết luận. UID 0 cùng namespace host về mặt định danh tăng rủi ro với các tài nguyên có thể truy cập, nhưng các ranh giới runtime vẫn có hiệu lực. Cần kiểm tra mount, capabilities, kernel/runtime, process/network events và credential. Sửa RCE, chuyển non-root nếu có thể, và đánh giá dữ liệu của Pod đã tiếp cận.

### Kịch bản B — UID 0 được remap sang UID 100000 host

Ứng dụng chạy như UID 0 bên trong, nhưng `uid_map: 0 100000 65536`. Dữ liệu host có file `0600` do UID 0 host sở hữu.

**Câu hỏi:** Root bên trong có đọc được file này chỉ nhờ là root?  
**Đáp án:** Không mặc nhiên. UID 0 bên trong ánh xạ sang 100000 ở namespace cha; kiểm tra permission/capability theo user namespace sở hữu tài nguyên và mount policy quyết định. Không suy rằng UID 0 bên trong tự vượt được quyền file host.

### Kịch bản C — Non-root nhưng bị lộ DB credential

Một Pod chạy UID 65532, drop ALL, không có hostPath nhưng được gắn DB credential có quyền đọc nhiều bảng. RCE làm lộ credential.

**Câu hỏi:** Hardening Linux đã giải quyết hết rủi ro chưa?  
**Đáp án:** Chưa. Tiến trình bị chiếm có thể dùng credential thuộc quyền ứng dụng. Cần sửa RCE, hạn DB grants, network policy, rotate credential, audit dữ liệu và kiểm chứng phạm vi ảnh hưởng.

### Kịch bản D — Build job mount Docker socket

CI job có tiến trình non-root nhưng được quyền truy cập socket Docker daemon có quyền host cao; job chạy source không tin cậy.

**Câu hỏi:** Chỉ thêm `--user 1000` đã đủ?  
**Đáp án:** Không. Quyền điều khiển daemon qua socket có thể mạnh hơn UID tiến trình caller. Thiết kế builder riêng với quyền và môi trường phù hợp; không dùng socket host đặc quyền làm lối tắt.

## 24. Bảng phân tích quyền theo tình huống

| Quan sát | Có thể kết luận gì? | Chưa được suy ra |
|---|---|---|
| `whoami` trả `root` | UID hiệu lực được trình bày với tên root trong môi trường hiện tại | Root toàn host hoặc có mọi capability |
| `id -u` là `0` | UID hiệu lực 0 trong namespace hiện tại | Có thể đọc mọi file host |
| `uid_map` cho `0 100000 65536` | UID 0 trong namespace hiện tại ứng với UID 100000 ở cha | Cột 2 luôn là host vật lý khi namespace lồng nhau |
| `runAsNonRoot: true` | Pod yêu cầu tiến trình không chạy root theo điều kiện Kubernetes | User namespace đã bật |
| `capabilities.drop: ["ALL"]` | Bỏ các capability bổ sung thuộc cấu hình container | Kernel không có CVE hoặc app không lộ secret |
| `privileged: false` | Container không bật flag privileged | Không có hostPath/socket/capability nguy hiểm |
| `readOnlyRootFilesystem: true` | Hạn ghi vào rootfs | Mọi volume/hostPath đều read-only |
| `automountServiceAccountToken: false` | Không tự gắn token K8s API tiêu chuẩn khi không cần | Ứng dụng không có cloud/DB credential |
| Image theo digest và ký hợp lệ | Artifact tham chiếu nội dung cụ thể và có bằng chứng nguồn theo chuỗi tin cậy | Code không có lỗ hổng hoặc Pod đang chạy non-root |
| NetworkPolicy tồn tại | Đã khai báo chính sách mạng | CNI chắc chắn thực thi đúng hoặc DB không còn quyền rộng |

## 25. Checklist DevSecOps trước khi cho container vào production

### Bảo mật ứng dụng và image

- [ ] Ứng dụng không đòi chạy root nếu không có lý do được xác minh.
- [ ] Final image cấu hình `USER` non-root khi khả thi.
- [ ] Đã kiểm tra đường ghi/cache, cổng nghe, health checks và file permissions với UID/GID dự kiến.
- [ ] Có SBOM, quét lỗ hổng và quy trình xử lý dependency/CVE.
- [ ] Image được phát hành qua registry kiểm soát quyền; triển khai theo digest và chính sách nguồn gốc phù hợp.
- [ ] Không chứa secrets trong image, Dockerfile layers hoặc logs.

### Bảo mật runtime/container

- [ ] `runAsNonRoot`/`runAsUser`/`runAsGroup` phù hợp và được kiểm chứng khi chạy.
- [ ] Tập capabilities được giảm; không cấp `CAP_SYS_ADMIN` hoặc quyền tương tự trừ khi thật sự cần.
- [ ] `allowPrivilegeEscalation: false` áp dụng cho ứng dụng thông thường.
- [ ] `seccompProfile: RuntimeDefault` hoặc profile đã được kiểm thử và chính sách MAC khi hỗ trợ.
- [ ] Rootfs read-only nếu ứng dụng cho phép, vùng ghi có phạm vi rõ.
- [ ] Không có privileged container, host namespaces, hostPath/thiết bị hoặc runtime socket không cần.
- [ ] Nếu dùng user namespace, đã kiểm tra `uid_map`/`gid_map` và storage/volume tương thích.
- [ ] Resources, network policy và service account được giới hạn theo chức năng.

### Bảo mật host và cụm

- [ ] Node/kernel/runtime/kubelet và thành phần liên quan được kiểm kê, vá và giám sát.
- [ ] Admission policy giới hạn privileged, capabilities, hostPath và yêu cầu runtime baseline.
- [ ] RBAC của người dùng, controller và service account ở mức tối thiểu.
- [ ] Secrets/cloud/DB identity được cấp riêng, có rotation/revocation và audit.
- [ ] Workload ít tin cậy được cân nhắc node/VM/sandbox phù hợp.
- [ ] Có runtime/process/network telemetry và quy trình ứng phó nếu Pod hoặc node bị xâm nhập.

## 26. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Container root có toàn quyền host ngay.” | Cần xét user namespace, capabilities, mount, seccomp/MAC và quyền thực tế. |
| “Root container hoàn toàn vô hại vì đã cô lập.” | Kernel dùng chung, quyền runtime và tài nguyên được mount vẫn tạo rủi ro. |
| “Dùng `USER 1000` là đủ.” | Còn phải kiểm soát capabilities, token, network, volume, kernel và ứng dụng. |
| “Docker rootless có nghĩa app luôn non-root.” | Rootless chủ yếu nói tới engine; UID tiến trình bên trong là cấu hình riêng. |
| “Userns remap có nghĩa daemon Docker không chạy root.” | Một daemon root vẫn có thể quản lý các container đã remap. |
| “`uid_map` hiển thị offset thì mọi vấn đề host đã được loại bỏ.” | Vẫn có lỗ hổng kernel/runtime và các đường credential/mount/socket. |
| “Chạy non-root thì không thể lộ DB password.” | Tiến trình có thể đọc credential được cấp cho chính nó. |
| “Phải chạy privileged để dùng volume.” | Nhiều lỗi volume là vấn đề ownership/mapping/mount, cần sửa có phạm vi. |
| “Có seccomp là chặn mọi cách thực thi mã.” | Seccomp lọc syscall; không thay secure coding, patching và authz. |
| “Pod Security Standards bảo vệ toàn bộ ứng dụng.” | Còn cần RBAC, network, registry, secrets và node security. |
| “Xóa Pod bị RCE là xong.” | Credential đã lộ, image/config sai và node có thể cần tiếp tục điều tra. |

## 27. Tự kiểm tra kiến thức

**Câu 1.** Container đang chạy UID 0 nhưng `uid_map` cho `0 150000 65536`. Nếu user namespace cha là initial namespace host, UID 0 bên trong tương ứng ID nào ở host?  
**Đáp án:** UID 150000.

**Câu 2.** Vì sao container root được cấp `CAP_SYS_ADMIN` đáng lo hơn khi chỉ cần phục vụ HTTP?  
**Đáp án:** Capability này bao hàm nhiều thao tác quản trị và tăng bề mặt tấn công vượt nhu cầu HTTP. Nên drop capability không cần.

**Câu 3.** Tài khoản root trong container có thể tự đọc Secret của mọi namespace Kubernetes không?  
**Đáp án:** Không tự động. Quyền Kubernetes API phụ thuộc credential/token, RBAC và các điều kiện xác thực/ủy quyền khác.

**Câu 4.** Một ứng dụng chỉ cần ghi `/tmp` có cần root hay writable rootfs toàn bộ không?  
**Đáp án:** Thường không. Có thể chạy UID non-root, rootfs read-only và cấp writable volume/tmpspace có phạm vi phù hợp.

**Câu 5.** `allowPrivilegeEscalation: false` có tác dụng gì?  
**Đáp án:** Yêu cầu không tăng đặc quyền theo các cơ chế tương ứng khi thực thi tiến trình; không thay thế drop capabilities, seccomp, patching hoặc kiểm tra lỗi code.

**Câu 6.** Có thể kết luận engine rootless nếu image có `USER 65532` không?  
**Đáp án:** Không. Image user và quyền của container engine là hai lớp khác nhau.

**Câu 7.** Một container non-root vẫn có quyền truy cập Docker socket daemon root. Tại sao vẫn nguy hiểm?  
**Đáp án:** Socket có thể cho caller ra lệnh cho daemon thực hiện thao tác với quyền của daemon; UID non-root của caller không tự giới hạn daemon.

**Câu 8.** Khi ứng dụng không chạy được với UID non-root, quyết định tiếp theo là gì?  
**Đáp án:** Xác định cổng, file, volume, nhóm, mapping và quyền thực sự cần; sửa thiết kế hoặc quyền tối thiểu rồi test, không vội bật privileged.

## 28. Thuật ngữ cần nhớ

- **Root / UID 0:** Danh tính quản trị truyền thống của Linux trong ngữ cảnh user namespace.
- **Effective UID:** UID hiệu lực tham gia nhiều phép kiểm tra quyền.
- **Linux capability:** Một đơn vị quyền đặc biệt được tách từ đặc quyền root truyền thống.
- **Initial user namespace:** User namespace gốc của hệ điều hành Linux host.
- **User namespace remapping:** Ánh xạ UID/GID bên trong container sang ID khác ở namespace cha.
- **Rootless engine:** Mô hình container engine chạy phần quản lý với ít quyền host hơn, không đòi daemon root truyền thống.
- **Privileged container:** Chế độ runtime thường cấp quyền rất rộng và giảm nhiều ranh giới mặc định.
- **`no_new_privs`:** Cờ kernel hạn việc nhận thêm đặc quyền qua `execve`.
- **Seccomp:** Cơ chế hạn chế system calls.
- **AppArmor/SELinux:** Các hệ thống kiểm soát truy cập bắt buộc.
- **HostPath/bind mount:** Cơ chế đưa đường dẫn filesystem host vào không gian của container.
- **Runtime socket:** Giao diện điều khiển container engine/runtime; có thể rất nhạy cảm nếu daemon có quyền cao.
- **Pod Security Standards:** Bộ tiêu chuẩn Kubernetes xác định các mức ràng buộc bảo mật Pod.
- **`securityContext`:** Cấu hình danh tính và quyền runtime ở cấp Pod/container.
- **SBOM:** Danh mục thành phần phần mềm, hỗ trợ truy vết dependency/lỗ hổng.
- **Least privilege:** Chỉ cấp quyền cần thiết cho chức năng được giao.
- **Defense in depth:** Phối hợp nhiều lớp phòng vệ để hạn hậu quả khi một lớp thất bại.

## 29. Kết luận: thiết kế theo quyền thực tế, không theo nhãn “root”

Trong một container Linux, `uid=0` cho biết **danh tính trong ngữ cảnh user namespace đang quan sát**. Nó chưa trả lời đủ tiến trình có thể thao tác gì với host, node, Kubernetes API hoặc cơ sở dữ liệu.

Để đánh giá chính xác, hỏi theo thứ tự:

1. **Tiến trình là ai?** UID/GID nào, có user namespace mapping và capability gì?
2. **Nó thấy và điều khiển những gì?** Mount, network, devices, host namespaces, runtime socket và writable volume nào?
3. **Kernel/runtime có những rào cản nào?** Seccomp, no-new-privileges, MAC, bản vá kernel và policy admission?
4. **Nó có credential của hệ thống khác không?** Kubernetes service account, cloud/DB identities, secrets và quyền truy cập đích?
5. **Nếu bị khai thác, cách nào giới hạn và phát hiện hậu quả?** Non-root, userns/rootless phù hợp, least privilege, network controls, audit và runbook.

**Quy tắc áp dụng:** ưu tiên **ứng dụng chạy non-root**, giảm capabilities, chặn tăng quyền, hạn mounts và chỉ cấp nơi ghi cần thiết; khi phù hợp bổ sung user namespace/rootless, đồng thời duy trì bảo mật image, registry, node, Kubernetes policies và runtime monitoring. Những biện pháp đó phối hợp để root trong container không trở thành đường tắt làm mất quyền kiểm soát host hoặc dữ liệu của hệ thống.

