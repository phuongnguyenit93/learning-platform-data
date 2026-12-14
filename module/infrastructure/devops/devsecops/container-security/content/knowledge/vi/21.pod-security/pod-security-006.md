# FsGroup, quyền volume và tác động đến dữ liệu dùng chung

> **Chương:** Bảo vệ Pod  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Chủ đề:** Thiết kế, kiểm chứng và xử lý các quyền Linux filesystem trên volume của Kubernetes Pod, tập trung vào `securityContext.fsGroup`, `runAsUser`, `runAsGroup`, `supplementalGroups`, `fsGroupChangePolicy`, CSI và dữ liệu dùng chung giữa nhiều Pod/ứng dụng.  
> **Phạm vi:** Kubernetes Pod/PVC/CSI/emptyDir, Linux DAC/ACL, NFS/SMB, volume ownership, Docker bind mounts để so sánh, bảo mật runtime, CI/CD policy, backup/restore và ứng phó sự cố.

Một Pod có thể chạy với UID không root nhưng vẫn nhận lỗi `Permission denied` khi ghi vào PersistentVolumeClaim (PVC). Thêm `fsGroup` đôi khi giải quyết được, nhưng có hệ quả đáng kể: kubelet hoặc CSI driver có thể thay đổi group ownership/quyền của dữ liệu, startup của Pod có thể chậm với hàng triệu file, và nhiều workload dùng chung một group có thể đọc/ghi dữ liệu của nhau. Đặc biệt, **`fsGroup` không phải “công tắc cấp mọi quyền cho volume”**: kết quả phụ thuộc loại volume, CSI driver, filesystem, access mode, mount options và các quyền Unix hiện có.

Mục tiêu của bài học là ra quyết định dựa trên **dữ liệu đang có, ai phải truy cập, mức cô lập mong muốn, chi phí chuyển đổi quyền và cơ chế vận hành thực tế**, thay vì sửa nhanh bằng `chmod -R 777`, `chown -R` tùy tiện hoặc chạy container privileged.

**Nguyên tắc an toàn xuyên suốt:** Các manifest, UID/GID, mount path và kết quả ví dụ là dữ liệu học tập. Không áp dụng thay đổi permission/ownership đệ quy lên PVC, NFS share hoặc production host khi chưa có owner, backup, thử nghiệm và kế hoạch khôi phục.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Linux UID, primary GID, supplementary groups, bit `rwx`, ownership, umask, setgid directory, ACL và cách process truy cập volume.
2. Phân biệt `runAsUser`, `runAsGroup`, `supplementalGroups`, `fsGroup`, `fsGroupChangePolicy` và `supplementalGroupsPolicy` khi cluster hỗ trợ.
3. Mô tả điều gì có thể xảy ra khi kubelet/CSI áp dụng `fsGroup` cho supported volume; phân biệt process supplementary group với việc thay group/permission của file trên disk.
4. Giải thích sự khác nhau giữa `fsGroupChangePolicy: Always` và `OnRootMismatch`, khi nào traversal/chown gây delay và giới hạn của kiểm tra root-directory.
5. Phân biệt quyền filesystem với `ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany`, StorageClass, volume mount `readOnly` và phân quyền dữ liệu theo tenant.
6. Nhận biết các trường hợp `fsGroup` không được áp dụng hoặc bị CSI driver/remote filesystem xử lý khác: CSI `fsGroupPolicy`, delegation `VOLUME_MOUNT_GROUP`, NFS root-squash, SMB/CIFS, hostPath và projected/ephemeral volumes.
7. Thiết kế mô hình nhiều Pod dùng chung dữ liệu bằng GID được quản trị, `setgid`, umask/default ACL và tách volume/subdirectory theo trust boundary.
8. Đọc metadata filesystem và Pod/PVC/CSI một cách **không phá hủy**, không đọc file chứa dữ liệu người dùng, không in secrets.
9. Viết Pod/Deployment/StatefulSet manifests, chính sách admission/CI và kế hoạch chuyển đổi quyền từng giai đoạn có rollback.
10. Phân tích tình huống thất bại mount, permission errors, chậm startup, RWX data corruption, backup/restore đổi ownership và quy trình ứng phó.
11. Thực hành lab Docker/Kubernetes an toàn với data giả, directory scratch và bài tập kiểm tra group membership.
12. Chuẩn bị checklist phê duyệt trước release và bằng chứng sau deploy có giới hạn rõ ràng.

## 1. Threat model: quyền volume là ranh giới bảo mật

### 1.1. Ai có thể đọc hoặc sửa dữ liệu?

Một đường dẫn có thể được nhìn từ nhiều tầng:

```mermaid
flowchart TD
  P["Process trong Pod: UID + primary GID + supplementary groups"]
  V["volumeMount: mount path + readOnly flag"]
  F["Filesystem: owner UID/GID + mode + ACL"]
  S["Storage backend: POSIX/NFS/SMB/CSI semantics"]
  K["Kubelet/CSI: mount + optional fsGroup handling"]
  H["Node/host privilege và storage admin"]
  P --> V --> F --> S
  K --> V
  K --> F
  H --> S
```

Quyền đọc file của process thường được quyết định bởi Linux discretionary access control (DAC), ACL và security policies khác tại **filesystem nơi dữ liệu đã được mount**. Kubernetes `securityContext` yêu cầu process identity và một số hành vi quản lý group của volume; **nó không thay mọi cơ chế phân quyền backend**.

### 1.2. Bốn đối thủ/điều kiện lỗi

| Đối thủ hoặc lỗi | Ví dụ | Rủi ro nếu cấu hình sai |
|---|---|---|
| Container bị RCE | Web app bị exploit | Đọc/sửa dữ liệu shared group hoặc PVC không thuộc phạm vi |
| Workload khác cùng namespace/volume | Batch job và frontend cùng RWX share | Xóa/chỉnh file của nhau, lateral movement |
| User/CI có quyền deploy Pod | Tạo Pod với GID hoặc volumeMount khác | Truy cập dữ liệu nếu admission/Pod creation không bị giới hạn |
| Sai lệch vận hành | Restore với owner sai, chown đệ quy | Outage, permission denial, data corruption |

Các control cần phối hợp: Kubernetes RBAC/admission để quản trị **ai tạo Pod/mount PVC**, Linux UID/GID/ACL để hạn chế truy cập file, network/auth để quản trị truy cập dịch vụ, encryption-at-rest để bảo vệ raw storage và backup để phục hồi sau writes không mong muốn.

### 1.3. Các tài sản quan trọng

- Database data directories và WAL/binlog.
- File uploads, tài liệu nội bộ, kết quả xử lý dữ liệu theo tenant.
- Shared caches, models, build artifacts và cấu hình.
- TLS private keys, database credentials, Kubernetes Secret volumes.
- Snapshots, backups, disaster recovery copies.
- Node host paths và Docker/container runtime sockets.

Một PVC có thể chứa cả dữ liệu không nhạy cảm và dữ liệu restricted. Nếu cấp chung `fsGroup` cho nhiều Pod, không nên coi các Pod ấy có cùng mức tin cậy chỉ vì cùng nhóm chức năng.

### 1.4. Ba câu hỏi cần trả lời trước khi đổi group

1. **Ai thực sự cần truy cập?** Một process, nhiều container trong Pod, nhiều Pods cùng owner, hay nhiều tenants?
2. **Cần quyền gì?** Chỉ đọc, tạo file mới, sửa file cũ, xóa/rename, lock, chown?
3. **Dữ liệu nằm ở đâu và được bảo vệ thế nào?** ext4/xfs local, NFS, SMB, cloud block PVC, CSI RWX, object store mount, shared backup?

**Kết luận:** `fsGroup` là công cụ vận hành quyền nhóm, **không phải cơ chế tenant isolation mạnh**. Nếu các tenants có trust boundary khác nhau, nên tách PVC, thư mục/ACL hoặc ứng dụng/storage access layer và admission restrictions.

## 2. Nền tảng Linux: UID/GID, mode, setgid và ACL

### 2.1. Process có nhiều loại identity số

Linux filesystem access phụ thuộc vào:

- UID thực/hiệu lực (và các credential khác tùy syscall) của process.
- Primary/effective GID.
- Danh sách supplementary groups.
- Owner UID, owner GID, mode bits và filesystem ACL của từng inode.
- Mount options, LSM (SELinux/AppArmor) và hệ thống file/backend.

Tên người dùng `app` hoặc group `shared` bên trong image chỉ là ánh xạ từ tên sang số UID/GID theo `/etc/passwd`/`/etc/group`. Volume thường lưu **numeric IDs**, không hiểu ý nghĩa tên nhóm giữa các image khác nhau.

### 2.2. Đọc `ls -l`/`stat`

Ví dụ minh họa:

```text
drwxrws---  3 10001 24000 4096 Jan 10 09:00 shared/
-rw-rw----  1 10001 24000  128 Jan 10 09:05 shared/report.csv
```

Diễn giải:

- Directory `shared` thuộc UID `10001`, GID `24000`.
- Owner có `rwx`, group có `rwx`, others không quyền.
- Chữ `s` ở vị trí group execute của directory thể hiện **setgid directory bit**.
- File `report.csv` có owner/group read+write; other không được phép.
- Nếu process thuộc group `24000` nhưng không phải owner, nó thường đọc/ghi được file, tùy ACL/LSM/mount.

Trên directory, `x` nghĩa **traverse/search**, `r` nghĩa có thể liệt kê tên, `w` cùng `x` thường cho phép tạo/xóa/rename entries. Xóa file thường phụ thuộc quyền của **thư mục cha**, không đơn thuần quyền ghi của file.

### 2.3. Bảng DAC cơ bản

| Mode | Ý nghĩa | Nhận xét |
|---|---|---|
| `0700` | Chỉ owner truy cập directory | Phù hợp private data một UID |
| `0750` | Owner full, group read/traverse | Cho nhóm chỉ đọc directory |
| `0770` | Owner/group full, others none | Shared write chỉ khi group là trust boundary hợp lệ |
| `2770` | Như `0770` và setgid directory | File/subdir mới thường kế thừa group của directory |
| `0640` | File owner RW, group R | Cấu hình/data read-only với group |
| `0660` | File owner/group RW | Dữ liệu nhóm cùng chỉnh, cần coordination |
| `0777` | Mọi UID đều RWX | Gần như luôn quá rộng cho dữ liệu nhạy cảm |
| `1777` | Public-writable dir có sticky bit | Thường cho temporary dirs, **không** phải cách phân quyền shared business data |

Sticky bit trên directory hạn chế việc xóa/rename file của người khác theo quy tắc owner/capabilities, nhưng **không thay** quyền đọc/ghi file và không biến `/tmp` thành nơi an toàn cho sensitive secrets nếu thiếu kiểm soát khác.

### 2.4. Setgid directory và group của file mới

Giả sử thư mục có:

```text
/srv/shared-data
owner UID=10001; group GID=24000; mode=2770
```

Khi process đã có quyền tạo file trong đó, trên filesystems POSIX thông thường, file/subdirectory mới thường kế thừa GID `24000` từ directory, ngay cả khi primary GID của process khác. Tuy nhiên **quyền ghi group của file mới** còn phụ thuộc mode/`umask`, default ACL và ứng dụng.

Nếu app tạo file mode `0644` cùng umask `0022`, group chỉ đọc; có `fsGroup` vẫn **không tự khiến file do ứng dụng tạo mới thành `0660`** trong mọi trường hợp.

### 2.5. Umask và quyền tạo file

`umask` tắt các mode bits khi file/directory được tạo. Với ứng dụng gọi tạo file với mode mặc định `0666`:

| Umask | File mode thường thấy | Directory mode thường thấy (base 0777) |
|---|---|---|
| `0022` | `0644` | `0755` |
| `0002` | `0664` | `0775` |
| `0007` | `0660` | `0770` |
| `0077` | `0600` | `0700` |

Đây là ví dụ POSIX cơ bản, chưa xét default ACL, library override mode, NFS/SMB behavior hoặc các mount-specific settings. **Kubernetes không cung cấp một field Pod `umask` phổ quát** để ép mọi tiến trình; kiểm soát có thể nằm ở entrypoint/app runtime hoặc môi trường khởi chạy đã được review.

### 2.6. Default ACL và named groups

POSIX ACL có thể cấp quyền cho các nhóm/user cụ thể và **default ACL** trên directory ảnh hưởng permission của objects mới được tạo trong đó. Điều này hữu ích khi nhiều ứng dụng có primary GID khác nhau nhưng cần shared read/write.

Cần hiểu:

- ACL **mask** có thể giới hạn quyền hiệu lực của named users/groups.
- Mount/filesystem phải hỗ trợ ACL và backend NFS/SMB có semantics khác.
- `chmod` có thể thay ACL mask, làm effective permissions khác ACL entries.
- Default ACL trên directory có thể không sửa dữ liệu cũ đã tồn tại.
- Không đặt ACL “everyone full control” chỉ vì `fsGroup` chưa giải quyết được.

### 2.7. Quyền đường dẫn cha

File có mode `0660` group `24000` nhưng nếu một directory cha mode `0700` thuộc UID khác, process không traverse được thì vẫn `Permission denied`. Khi debug phải kiểm tra **từng thành phần đường dẫn**, không chỉ chính file đích. Các công cụ như `namei -l` và `stat` giúp xem metadata trong sandbox được phép.

### 2.8. Linux root/capabilities và security boundary

Root trong container có thể có DAC capabilities nhất định, nên việc cho ứng dụng chạy root để vượt permission là anti-pattern. Ngược lại, đặt `runAsNonRoot` không tự thay ownership của PVC. `CAP_CHOWN`, `CAP_DAC_OVERRIDE` và privileged mode có thể làm rộng quyền; không tự tăng capabilities để “sửa volume”.

Mục tiêu là một UID/GID **ổn định, có chủ đích**, đường mount hẹp, group permissions đúng và tách rõ workload/data owner.

## 3. Các trường của Pod `securityContext` và quan hệ với fsGroup

### 3.1. Ví dụ Pod định nghĩa identity đầy đủ

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-shared-volume
  namespace: storage-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups:
      - 24001
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /var/lib/app/data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: shared-lab-pvc
```

Đây là **manifest tham khảo**, không phải Pod deploy được nguyên xi: digest là placeholder, PVC giả định có sẵn và chưa kiểm chứng driver/filesystem/ownership/ứng dụng. Những ID số là dữ liệu lab, không tự dùng với production.

### 3.2. Bảng vai trò từng field

| Trường | Tác dụng chính | Không có nghĩa |
|---|---|---|
| `runAsUser: 10001` | Yêu cầu process/container chạy bằng UID 10001 | Không tự chown/chmod tất cả file trên volume |
| `runAsGroup: 10001` | Primary GID của process | Không tự gán group ownership mọi PVC |
| `supplementalGroups: [24001]` | Bổ sung supplementary groups cho process | Không tự đổi group trên disk |
| `fsGroup: 24000` | Bổ sung group cho processes và có thể điều chỉnh ownership/permissions của **một số** volumes | Không áp dụng cho mọi volume/driver; không phải nhóm độc quyền/ACL mạnh |
| `fsGroupChangePolicy: OnRootMismatch` | Điều khiển khi kubelet thực hiện ownership/permission traversal cho volume được hỗ trợ | Không ảnh hưởng mọi CSI driver hoặc mọi volume |
| `supplementalGroupsPolicy` | Kiểm soát cách merge supplementary groups từ image trong phiên bản hỗ trợ | Không thay backend filesystem ACL |
| `readOnlyRootFilesystem: true` | Hạn chế writes vào container root filesystem | Không làm RW PVC thành read-only |
| `volumeMounts[].readOnly: true` | Yêu cầu mount chỉ đọc cho container | Không tự chống writes qua container khác hoặc storage admin |

### 3.3. `fsGroup` có hai khía cạnh quan trọng

**Khía cạnh 1 — Process group membership:** Khi Pod khai báo `fsGroup`, Kubernetes sử dụng group này cho volume access identity của processes theo runtime support. Nó là một nhóm phụ bổ sung với `runAsGroup`/`supplementalGroups`.

**Khía cạnh 2 — Volume ownership/permission management:** Với volume types và drivers hỗ trợ, kubelet có thể thay đổi group ownership và mode/permissions của files/directories trong volume để group ấy có quyền truy cập phù hợp. Tác động thực tế phụ thuộc plugin, volume mount status, CSI driver capability và `fsGroupChangePolicy`.

**Không đồng nhất hai khía cạnh:** Process có GID `24000` không đảm bảo tất cả files trên NFS share thuộc group ấy. Và một file đã được chgrp sang `24000` không tự cấp quyền cho process nếu thiếu bit group `r`/`w`/`x` hoặc ACL chặn.

### 3.4. Khi container có `securityContext` riêng

Các trường `runAsUser`/`runAsGroup` có thể được ghi ở container level để override default ở Pod; còn `fsGroup` được cấu hình ở **Pod-level `spec.securityContext`**, không phải `containers[].securityContext.fsGroup`. File mode và Pod volume-group handling không tự chia riêng theo từng container: nhiều containers có thể cùng nhận group membership của Pod.

Nếu muốn hai containers có quyền truy cập khác nhau vào cùng dữ liệu, phải thiết kế `volumeMounts`/file ACL/sidecar boundary phù hợp hoặc tách Pods; **đừng coi một Pod là multi-tenant isolation boundary** khi chung group và shared mounts.

### 3.5. Vì sao fsGroup có thể giúp non-root app?

Giả sử một PVC có thư mục dữ liệu ban đầu thuộc `root:root` và mode `0755`; UID 10001 có thể đọc/traverse nhưng không tạo file ở root. Khi volume type hỗ trợ và kubelet thực hiện group ownership/permission adjustment cho `fsGroup: 24000`, thư mục có thể có group `24000` và group write/traverse theo chính sách Kubernetes, cho phép process thuộc group ấy ghi. Nhưng:

- Nếu CSI driver quản lý mounts/permissions riêng, kubelet có thể **không** thực hiện chgrp/chmod.
- Nếu NFS root-squash từ chối chown, permission có thể vẫn không đổi.
- Nếu Pod mount read-only, dù group owner hợp lệ vẫn không ghi được.
- Nếu ACL/mount options/SELinux cấm, chỉ fsGroup không đủ.
- Nếu volume được dùng chung bởi tenant khác, thay group có thể tạo rò rỉ quyền truy cập.

### 3.6. `fsGroup` không phải cấp quyền cho ServiceAccount

`fsGroup` là Linux filesystem-group setting. Kubernetes ServiceAccount, RBAC RoleBinding và cloud workload identity là hệ thống danh tính/authorization **khác**; không thêm nhóm Unix 24000 vào RoleBinding hoặc coi `fsGroup` là ràng buộc quyền gọi Kubernetes API.

### 3.7. Kiểm soát group không thay file encryption

Group/mode/ACL kiểm soát **ai đọc được dữ liệu khi storage đã mount**. Encryption-at-rest bảo vệ raw media/snapshot theo key. Một Pod có quyền group read trên mounted encrypted PVC vẫn đọc được plaintext. Cần cả mã hóa, access control và recovery theo data classification.

## 4. Kubelet điều chỉnh quyền volume như thế nào?

### 4.1. Luồng khái niệm khi Pod bắt đầu

```mermaid
flowchart TD
  A["Pod spec có fsGroup = G"]
  B["Kubelet gắn volume qua plugin/CSI"]
  C{"Ai chịu trách nhiệm fsGroup?"}
  D["Kubelet xử lý ownership/permissions nếu volume hỗ trợ"]
  E["CSI driver thực hiện mount group nếu đã hỗ trợ delegation"]
  F["Không áp thay đổi, hoặc backend quyết định access"]
  G["Container processes sử dụng UID/GID/groups"]
  H["OS/filesystem/backend kiểm tra quyền khi ứng dụng truy cập"]
  A --> B --> C
  C -->|"Kubelet"| D --> G
  C -->|"CSI delegated"| E --> G
  C -->|"Không hỗ trợ/không áp dụng"| F --> G
  G --> H
```

Sơ đồ cố ý không khẳng định tất cả CSI drivers chạy `chown`. Storage-specific driver, mount options, filesystem và Kubernetes version quyết định một phần quyền có thể được cấp bằng mount-time group assignment hoặc bằng ownership mutation.

### 4.2. Phân biệt những thay đổi quan sát được

Trong một filesystem POSIX thông thường:

- **Chgrp/chown:** Thay group hoặc owner ID trong metadata của inode.
- **Chmod:** Thay bit `rwx`/setgid để group có quyền phù hợp.
- **ACL:** Có thể thêm điều kiện cho named group/user và mask.
- **Mount options:** Có thể ánh xạ UID/GID/mode ở lớp mount, không nhất thiết thay owner thật từng file.
- **Process groups:** `id -G` cho thấy groups của process, không chứng minh on-disk group của files đã đổi.

Nếu kubelet/driver thay group metadata trên volume dùng chung, **Pod B có thể quan sát hệ quả** khi mount cùng dữ liệu. Nó không phải quyền tạm riêng của Pod A.

### 4.3. Một số volume không được xử lý giống nhau

| Loại volume | Kỳ vọng cần kiểm chứng | Không nên giả định |
|---|---|---|
| PVC block filesystem trên ext4/xfs qua CSI | Có thể hỗ trợ fsGroup và thay group/mode hoặc delegated mount group | Tất cả drivers luôn chown đệ quy |
| PVC RWX qua NFS/SMB | Server/backend quyết định quyền, ACL và ID mapping | Set fsGroup là mọi UID được RW |
| `emptyDir` | Kubelet/quản lý volume có semantics riêng; phù hợp lab scratch | `fsGroupChangePolicy` luôn điều chỉnh mọi emptyDir giống persistent volume |
| `secret`/`configMap`/projected | Read-only data và mount permissions theo Kubernetes/provider | Được dùng như shared writable workspace |
| `hostPath` | Host path có quyền/label chính nó, rủi ro host compromise | Kubelet tự sửa host ownership để đáp ứng fsGroup |
| CSI ephemeral volumes | Phụ thuộc driver/volume lifecycle | Vì ephemeral nên tự cô lập mọi tenants |
| Raw block `volumeDevices` | Không có mounted filesystem thông thường để chown file | fsGroup có thể giải quyết quyền của mọi block access |

**Điểm then chốt:** Hãy đọc tài liệu **CSI driver + Kubernetes/CSI version + StorageClass**; quan sát thực trên volume lab chứ không suy từ YAML.

### 4.4. Volume mode filesystem khác raw block

Với PVC `volumeMode: Filesystem`, kubelet/CSI có thể mount filesystem và quyền truy cập được quyết định bởi file mode/ACL. Với `volumeMode: Block`, container có raw block device thay vì filesystem mounted path; các quyền device node, device cgroup, driver và process identity khác với ownership traversal trên cây file. Không đem quy trình `fsGroupChangePolicy` chown directory áp thẳng cho raw block.

### 4.5. SecurityContext là yêu cầu, không phải kết quả đã thực thi

Pod tạo thành công với `fsGroup: 24000` chưa chứng minh:

- Kubelet đã thay group cho toàn bộ file cần thiết.
- CSI driver đã dùng mount group chính xác.
- NFS server tôn trọng GID 24000.
- File mới kế thừa GID và group write.
- Pod khác không bị ảnh hưởng.
- Mount không bị read-only hoặc ACL/SELinux chặn.

Trong kiểm tra thực tế, cần cả Pod spec, driver metadata, process groups, `stat`/`getfacl` trên **file lab**, kết quả read/write có giới hạn và quan sát events.

### 4.6. Tránh nhầm init container `chown` với fsGroup

Một workaround phổ biến:

```yaml
# ANTI-PATTERN CHO DỮ LIỆU LỚN/CHIA SẺ; KHÔNG TRIỂN KHAI.
initContainers:
  - name: fix-permissions
    image: registry.example.invalid/team/tools:unreviewed
    securityContext:
      runAsUser: 0
    command: ["sh", "-c", "chown -R 10001:24000 /data"]
    volumeMounts:
      - name: data
        mountPath: /data
```

Rủi ro:

1. Chạy init container root, có thể tăng quyền hơn nhu cầu.
2. Traversal/chown **mọi file** làm startup chậm và thay ownership dữ liệu của workload khác.
3. Có thể làm hỏng ACL/permission expectations hoặc gây data race trên RWX share.
4. Với NFS root-squash, chown có thể fail.
5. Mỗi lần rollout/job khởi động lại lại xử lý dữ liệu không thuộc owner.

Để sửa dữ liệu cũ có owner sai, hãy thiết kế **migration riêng** trên sandbox/bản sao có backup, lock/maintenance window, scope đã định, verification và rollback, không nhét `chown -R` vào mọi Pod startup.

## 5. `fsGroupChangePolicy`: hiệu năng và giới hạn

### 5.1. Hai giá trị

```yaml
spec:
  securityContext:
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
```

| Giá trị | Ý định khi kubelet quản lý quyền volume | Lưu ý |
|---|---|---|
| `Always` | Kubelet kiểm tra/áp quyền ownership phù hợp mỗi lần mount với volume hỗ trợ | Có thể tốn nhiều thời gian với cây file lớn |
| `OnRootMismatch` | Chỉ tiến hành chỉnh sửa khi owner/permissions ở root của volume không khớp điều kiện kubelet xét | Nhanh hơn khi root đã đúng; không quét mọi nested file để tìm sai |

**Không phải cam kết:** `Always` không có nghĩa mọi CSI/volume đều chown; `OnRootMismatch` không đảm bảo tất cả file bên trong đúng quyền. Mặc định `fsGroupChangePolicy` khi không khai báo phụ thuộc semantics của Kubernetes volume permission path; thường tương đương hành vi kiểm tra/thay đổi mặc định, nhưng cần xác minh version/driver.

### 5.2. Tại sao volume lớn gây chậm?

Giả định một PVC chứa:

```text
/data/
  indexes/           1,200,000 files
  partitions/          680,000 files
  uploads/             850,000 files
  logs/                 90,000 files
```

Một traversal cập nhật owner/mode có thể gây rất nhiều metadata I/O, network RPC trên NFS hoặc load đối với storage backend. Thời gian phụ thuộc inode count, latency, filesystem và driver; không đo bằng dung lượng GB đơn thuần.

Hệ quả có thể thấy:

- Pod ở trạng thái `ContainerCreating` lâu.
- Events có thông tin mount/permission failures.
- Node CPU/IOPS tăng; các services cùng PVC bị ảnh hưởng.
- Rollout bị trễ, readiness chưa đạt, điều phối scale không đáp ứng.
- Worker failover liên tục tạo tải metadata đột biến.

Không vội tăng readiness/liveness timeout hoặc bật privileged để che thời gian init kéo dài; trước tiên đo gốc delay.

### 5.3. `OnRootMismatch` có thể bỏ qua file bên trong sai quyền

Giả sử root directory đã có group và mode phù hợp, nhưng một restore đặt:

```text
/data/                 group 24000, mode 2770
/data/old-report.csv   group 31000, mode 0600
```

Với `OnRootMismatch` trong trường hợp kubelet quản lý quyền, kubelet có thể thấy root của volume đã phù hợp và **bỏ qua traversal**, để file bên trong vẫn không đọc được bởi nhóm mới. Đừng chẩn đoán sai rằng `fsGroup` bị bỏ qua hoàn toàn; cần kiểm tra on-disk metadata của file trong sandbox.

### 5.4. Chiến lược giảm chi phí

1. **Provision đúng ownership từ đầu** thay vì chữa bằng recursive chown.
2. Tránh thay `fsGroup` của cùng PVC qua mỗi rollout.
3. Với backend hỗ trợ, sử dụng CSI delegated mount group và driver semantics phù hợp.
4. Dùng `OnRootMismatch` khi đúng điều kiện/driver, nhưng kèm scan/validation dữ liệu cũ.
5. Tách dữ liệu theo tenants/volumes thay vì một share cực lớn.
6. Kiểm tra restore/migration giữ owner/GID/ACL như dự kiến.
7. Chạy permission migration **một lần** có kiểm soát, trên bản sao trước.
8. Đặt alert cho mount latency, CSI errors và pods stuck `ContainerCreating`.

### 5.5. `fsGroupChangePolicy` không có hiệu lực ở đâu?

Kubernetes nêu rõ chính sách này **không áp dụng cho một số loại ephemeral volume**, ví dụ `secret`, `configMap` và `emptyDir`, theo tài liệu về volume ownership. Với CSI driver được giao xử lý fsGroup ở mount-time, kubelet không trực tiếp thay quyền và `fsGroupChangePolicy` **không điều khiển** cách CSI driver thực hiện mount. Không dùng `OnRootMismatch` như bằng chứng đã optimize toàn bộ NFS/SMB/backend.

### 5.6. Đánh giá tradeoff của `Always`

`Always` có thể hữu ích khi bạn cần kubelet sửa metadata trên mỗi mount và chấp nhận chi phí. Nhưng với dữ liệu chia sẻ nhiều writers:

- Pod A có thể set group/mode ảnh hưởng Pod B.
- Storage metadata workload có thể cao.
- Init và app thật có thể chạy xen nhau khi volumes được mount theo scheduler.
- Một group migration không được điều phối sẽ dẫn đến inconsistent ownership.

Nên đưa lựa chọn này vào change review cùng volume ID, số lượng inode ước tính, SLO startup và kế hoạch kiểm tra.

## 6. CSI `fsGroupPolicy` và delegation `VOLUME_MOUNT_GROUP`

### 6.1. Hai khái niệm khác nhau

**`fsGroupPolicy` trên `CSIDriver`** nói với Kubernetes khi nào **kubelet** nên áp dụng ownership/permission thay đổi cho volumes do CSI driver đó quản lý, trong tình huống kubelet vẫn là bên xử lý.

**CSI `VOLUME_MOUNT_GROUP` capability** cho phép CSI driver tự đảm nhận việc cấu hình mount phù hợp với fsGroup. Khi delegation được hỗ trợ/được sử dụng, kubelet không thực hiện recursive chown/chmod như nhánh xử lý của mình; `fsGroupChangePolicy` không áp dụng cho hoạt động mount-group mà CSI driver thực hiện.

Không coi hai khả năng này đồng nghĩa hoặc suy rằng mọi CSI driver version đều hỗ trợ delegation.

### 6.2. Giá trị `CSIDriver.spec.fsGroupPolicy`

| Giá trị | Ý nghĩa khái niệm | Cần xác minh |
|---|---|---|
| `ReadWriteOnceWithFSType` | Chính sách mặc định/điều kiện; kubelet áp permissions cho các volume thỏa điều kiện access mode/fstype theo Kubernetes | Volume mode, fsType, access mode và driver support |
| `File` | Kubelet có thể áp ownership/permission ở filesystem mà không phụ thuộc điều kiện access mode/fstype nói trên | Driver/backend có thực sự hỗ trợ chown và tác động RWX không |
| `None` | Kubelet không thực hiện quản lý ownership/permission cho volume driver đó | Backend/mount options/ACL phải được cấu hình riêng |

Các semantics trên thuộc **CSIDriver cluster-scoped resource**, không phải field tùy tiện đặt trong PVC/Pod. Với driver delegation, kết quả thực phụ thuộc capability được negotiate; `fsGroupPolicy` không thay thế việc đọc tài liệu driver.

### 6.3. CSIDriver manifest minh họa để đọc, KHÔNG APPLY

```yaml
# MINH HỌA CLUSTER-SCOPED; KHÔNG CẤP PHÉP THAY CSIDriver THẬT.
apiVersion: storage.k8s.io/v1
kind: CSIDriver
metadata:
  name: example.csi.invalid
spec:
  attachRequired: true
  podInfoOnMount: false
  fsGroupPolicy: ReadWriteOnceWithFSType
```

Học viên chỉ phân tích tác động giả định. Không chỉnh `CSIDriver` cluster-scoped đang phục vụ volumes production để thử giá trị `File`/`None`, vì có thể ảnh hưởng rất nhiều Pods và làm thay đổi permission behavior.

### 6.4. Quan sát driver từ API server (chỉ metadata)

Khi được cấp quyền đọc cluster metadata, ví dụ trong sandbox:

```bash
# Lệnh có thể trả Forbidden nếu quyền được giới hạn.
kubectl get csidriver

# Chỉ đọc trường liên quan của một driver đã biết.
kubectl get csidriver EXAMPLE_DRIVER_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.fsGroupPolicy}{"\n"}'
```

Nếu field không hiện hoặc không có quyền, không suy `None`. Cần đối chiếu Kubernetes version, default semantics và tài liệu chính thức từ platform owner. Với delegated mount group, cần biết negotiated CSI capability từ operator/driver docs/telemetry; `CSIDriver.spec.fsGroupPolicy` một mình **không đủ**.

### 6.5. File permission behavior không giống nhau ở mọi backend

- **Cloud block CSI + ext4/xfs:** Có thể có kubelet ownership mutation hoặc CSI mount-time group tùy driver.
- **NFS CSI:** Server POSIX ID mapping/root-squash và export options có thể ngăn chown.
- **SMB/CIFS CSI:** Mount options như uid/gid/file_mode/dir_mode và Windows ACL/SMB semantics có thể chi phối quyền hiển thị.
- **Distributed filesystems:** ACL, group ID namespace và metadata throughput tùy driver.
- **Object-store FUSE:** POSIX semantics có thể chỉ là mô phỏng, không tương đương ext4, rename/locking/ownership khác.

**Kiểm thử trên một loại storage khác không bảo đảm kết quả** cho backend production. Hãy cố định driver/image version, mount topology, fsType và options trong báo cáo.

### 6.6. Khi driver xử lý group thay kubelet

Nếu driver hỗ trợ `VOLUME_MOUNT_GROUP`, group được truyền trong mount request và driver có thể áp group ở mount-time theo backend. Bởi vậy:

- Không chờ kubelet chown toàn bộ files như một dấu hiệu duy nhất của success.
- Không coi `fsGroupChangePolicy: OnRootMismatch` chắc chắn giảm chi phí nếu driver làm việc khác.
- Không assume metadata trên server sẽ được ghi lại GID của mọi file.
- Đánh giá access thực của UID/GID trên file lab và ảnh hưởng tới Pod khác.
- Review audit/logs của CSI (đã redacted), không đọc dữ liệu file/Secret để chứng minh quyền.

### 6.7. CSI thay đổi permission là thay đổi chia sẻ dữ liệu

Nếu cùng một backend volume được nhiều Pods dùng chung, việc CSI driver áp mount group/ownership hoặc kubelet thay GID có thể tạo thay đổi khiến workload khác mất/gain access. Thiết kế migration phải có inventory consumer Pods, synchronization, staged rollout và cách khôi phục ownership/ACL ban đầu.

## 7. Quyền volume và access mode: RWO, RWOP, RWX không phải RBAC

### 7.1. Phân biệt mode với quyền hệ thống file

Kubernetes PersistentVolume access modes chủ yếu mô tả cách volume có thể được mount vào các nodes/Pods theo storage plugin/driver; chúng **không** thay Linux POSIX mode, ACL, identity của process hay tính toàn vẹn ứng dụng.

| Access mode | Khả năng được yêu cầu | Không đảm bảo |
|---|---|---|
| `ReadWriteOnce` (RWO) | Read/write mount theo phạm vi một node, theo semantics backend | Chỉ một Pod duy nhất được đọc/ghi; nhiều Pods trên cùng node có thể cùng mount |
| `ReadWriteOncePod` (RWOP) | Read/write bởi một Pod, khi CSI và Kubernetes version hỗ trợ | File ACL/tenant isolation bên trong Pod hoặc dữ liệu chống exfiltration |
| `ReadWriteMany` (RWX) | Read/write mount từ nhiều nodes theo backend support | Đồng bộ writer, lock, atomic rename, an toàn ứng dụng hoặc khác biệt UID/GID |
| `ReadOnlyMany` (ROX) | Read-only mount từ nhiều nodes theo backend support | Chống mọi dạng ghi ở backend qua identity khác hoặc admin |

Một PVC có `accessModes: [ReadWriteOnce]` không phải “RBAC chỉ cho một Pod” và không chặn access của process khi nó đã được mount. `ReadWriteOncePod` chỉ được đảm bảo khi backend/CSI feature support và policy/versions phù hợp; không thay quyền Unix.

### 7.2. Read-only mount và filesystem ACL

Ví dụ:

```yaml
volumeMounts:
  - name: shared-data
    mountPath: /app/data
    readOnly: true
```

Kubernetes yêu cầu mount này chỉ đọc cho container; nếu filesystem backend hỗ trợ và runtime thực thi, container không thể write qua mount đó, kể cả process thuộc group có `rwx`. Nhưng Pod/consumer khác có RW mount vẫn có thể sửa file. Cần kiểm tra:

- `Pod.spec.volumes`/`volumeMounts` đúng thực tế.
- Backend grant/ACL hoặc network share permissions.
- Tác động của other writers với same files.
- Mount propagation/driver options và security constraints.

**Chỉ đọc một mount không làm dữ liệu trở nên bất biến** nếu có writer khác hoặc admin backend.

### 7.3. Một share RWX có thể phá an toàn của tenant

Giả sử Pod A và B dùng cùng RWX volume:

```text
/shared/
  tenant-a/
  tenant-b/
  cache/
```

Nếu cả hai có `fsGroup: 24000` và toàn bộ cây directory được cấp group write, A và B có thể sửa hoặc xóa dữ liệu của nhau qua cùng group, tùy path ACL/mode. Group ID chung là **trust domain chung**, không phải phương pháp tách tenant.

Đề xuất tùy phân loại:

- Tách PVC/snapshot/backup keys theo tenant hoặc workload.
- Tách directories với owner/ACL khác khi storage backend hỗ trợ, và bảo vệ parent traversal.
- App-level authorization kiểm soát tenant identity, không tin tên file do client cung cấp.
- Admission/RBAC hạn chế quyền tạo Pod có mount PVC/SA của tenant khác.
- Giới hạn `runAsGroup`/supplementalGroups và `fsGroup` theo allowlist tenant.
- Audit shared storage operations và có immutable backups.

### 7.4. Sử dụng chung GID khi đó là một trust domain thật

Ví dụ một app có hai Pod:

- `worker-a` tạo files trong `/shared/reports`.
- `worker-b` đọc/sửa reports theo cùng business role.
- Cả hai do cùng team/tenant quản lý.

Một mô hình hợp lý có thể sử dụng GID `24000`, directory mode `2770`, files mode `0660`, umask phù hợp và app-level concurrency control. **Đây không phải giải pháp phù hợp nếu worker-b là một tenant khác** dù đang trong cùng namespace.

### 7.5. `subPath` không thay bảo mật backend

`volumeMounts[].subPath` cho phép container gắn một subdirectory/file của volume. Nó có thể thuận tiện tổ chức dữ liệu, nhưng không tự tạo filesystem ACL/ownership isolation. Nếu cùng group có quyền traverse/read parent hoặc có mount khác, trust boundary có thể bị vượt qua theo quyền file thực. Đồng thời cập nhật ConfigMap/Secret subPath có lifecycle riêng; không dùng nó làm giải pháp “bảo mật bằng đường dẫn”.

### 7.6. Shared writer cần locking/atomicity

Linux group write permission chỉ trả lời “được ghi”, **không** trả lời “hai writers ghi đồng thời có đúng không”. Với RWX:

- Database engine thường không được thiết kế để hai instances cùng ghi một data directory tùy ý.
- NFS/SMB có lock semantics khác nhau; phải xem driver và DB/vendor support.
- File rename, append, fsync, crash consistency và cache coherency có thể khác local ext4.
- Cần phối hợp file-level lock, application transaction hoặc thiết kế single writer.

Đừng tự scale database StatefulSet với một RWX PVC chỉ vì tất cả Pods có `fsGroup` giống nhau. Dữ liệu có thể bị corrupt dù không có lỗi permission.

### 7.7. ReadWriteOncePod không cứu được quyền không đúng

`RWOP` có thể hạn chế số Pods mount RW nhưng:

- Container khác **trong cùng Pod** có thể được mount cùng volume nếu spec cho phép.
- Process UID/GID vẫn quyết định quyền read/write bên trong.
- Admin có quyền storage/backend có thể thao tác ngoài Pod.
- Backup restore và dữ liệu tạm có threat model riêng.

Chọn RWOP nhằm giải quyết yêu cầu **single-Pod access**, không phải thay user/group isolation, backup hoặc encryption.

## 8. Dữ liệu dùng chung: GID ổn định, setgid, umask và ACL

### 8.1. Thiết kế group ID có governance

Đối với shared directory:

```text
Namespace: reports-prod
Dataset: /reports
Owner: team-reports
Approved writers: reports-api, reports-worker
Approved readers: reports-auditor
Writer group GID: 24000
Reader group GID: 24001 (qua ACL/đường read-only)
Denied tenants: tất cả nhóm khác
Retention/backups: 30 ngày + immutable snapshot theo policy
```

Các con số chỉ là ví dụ. Khi dùng NFS/SMB hoặc multiple hosts, group mapping phải thống nhất giữa các nodes/containers/server; đừng chỉ đổi tên group trong image.

### 8.2. Hai mức quyền: filesystem và mount

| Consumer | Identity | Mount | Filesystem requirement |
|---|---|---|---|
| Writer API | UID 10001, GID 24000 | RW | Traverse + create/write trong thư mục dùng chung |
| Writer batch | UID 10002, GID 24000 | RW | Traverse + write, concurrency policy |
| Auditor | UID 10003, reader GID 24001 | RO | Read/traverse qua ACL hoặc group riêng |
| Tenant ngoài | Không thuộc allowed GIDs | Không được mount | Không được đọc/ghi, kể cả qua alternate paths |

Tổ chức không được chọn GID reader 24001 rồi đặt `fsGroup: 24001` trên một Pod nếu CSI/kubelet sẽ chgrp toàn bộ share sang reader group, vô tình lấy quyền của writers. Với multi-group ACL, **group membership không nhất thiết phải điều khiển volume-wide ownership mutation**; cần tìm mô hình mount/ACL phù hợp backend.

### 8.3. Setgid + umask giải quyết nhóm file mới

Trên một **scratch directory thuộc lab**, owner storage có thể tạo directory `shared` có group `24000`, mode `2770` và ứng dụng tạo file với umask `0007`. Điều này thường giúp files mới có group đúng và không có quyền cho others.

Lưu ý:

- Setgid directory khiến file mới kế thừa group trên POSIX filesystem thông thường.
- Umask/ứng dụng quyết định group write bits khi tạo file.
- App có thể gọi `chmod` sau khi tạo; default ACL có thể thay kết quả.
- Các file cũ không tự đổi khi setgid/umask thay.
- NFS root-squash/SMB có semantics và config khác.

### 8.4. ACL cho nhiều nhóm

Nếu API cần RW và audit worker chỉ R, POSIX ACL có thể cho:

```text
owner=10001
owning-group=24000  -> rwx for directories / rw for files
named-group=24001   -> r-x for directories / r-- for files
other              -> ---
default ACL        -> propagate intended permissions to new children
```

Trên filesystem hỗ trợ POSIX ACL, owner storage phải thiết kế default ACL và mask. Không khuyến khích học viên áp `setfacl -R` vào production share; metadata churn, ACL mask changes và cross-tenant leakage có thể xảy ra.

### 8.5. Quan hệ `fsGroup` và setgid

Một số quá trình cập nhật quyền của kubelet trên volume hỗ trợ có thể set group ownership/mode cho directory (bao gồm các bits liên quan đến group access). Nhưng **đừng assume** fsGroup luôn tạo file mới có mode `0660` hoặc ACL kế thừa theo mong muốn; hành vi tạo file thuộc ứng dụng/umask/filesystem. Muốn shared writes lâu dài, cần kiểm thử cả **file mới** lẫn **file cũ** giữa hai Pods được phép.

### 8.6. Hạn chế thay group trên một share đã có nhiều owners

Nếu `/shared` có:

```text
/shared/alpha/  group 24100
/shared/beta/   group 24200
/shared/gamma/  group 24300
```

Thêm Pod với `fsGroup: 24000` có thể không phù hợp vì ownership traversal hoặc mount semantics có thể làm thay đổi những nhóm riêng trước đó. **Không dùng fsGroup duy nhất để thay per-tenant ACL**. Tách volumes/mounts hoặc dùng backend identity model chuyên biệt khi cần giữ nhiều nhóm.

### 8.7. NFS `root_squash` và remote filesystem

NFS export thường dùng `root_squash` để ánh xạ client root sang identity không đặc quyền. Kết quả:

- Một root init container cố `chown -R` trên NFS share có thể nhận `Operation not permitted`.
- Pod fsGroup membership có thể vẫn được NFS server đối chiếu qua numeric UID/GID/ACL tùy protocol/server.
- Không giải quyết bằng cách tắt `root_squash` trên production nếu chưa có security review; làm vậy có thể tăng rủi ro.
- NFSv4 ACL/idmapping có cơ chế khác POSIX chmod/chgrp; cần tài liệu server.
- Storage admin có thể pre-provision owner/GID/ACL từ phía server.

### 8.8. SMB/CIFS/Windows ACL

SMB share có server-side ACL, SID/identity mapping và CIFS mount options. Linux `stat` có thể thấy UID/GID/mode được ánh xạ bởi mount options mà không phản ánh toàn bộ ACL trên Windows/SMB server.

Nếu driver cung cấp options `uid`/`gid`/`file_mode`/`dir_mode`, phải kiểm tra:

- Options là theo driver/version và có được phép chỉnh không.
- Có ảnh hưởng đến mọi consumers của share không.
- Access trên server được authorization theo SMB credentials/ACL, không chỉ process GID trong Pod.
- Credential dùng mount có scope phù hợp; không để plaintext trong Pod YAML/log.

Không lấy thành công của `fsGroup` trên ext4 làm bằng chứng SMB/NFS hoạt động tương tự.

### 8.9. Group permissions không thay audit ai sửa file

Nếu hai Pod cùng GID, backend file metadata thường chỉ ghi owner UID/GID, không đầy đủ lịch sử “Pod nào đã xóa/rename”. Cần application audit, storage events/FS audit (khi hỗ trợ), centralized logs và correlation tới workload identity. Không tự tin rằng `chmod` giải quyết trách nhiệm truy vết.

## 9. `supplementalGroupsPolicy` và nhóm ẩn từ image

### 9.1. Vấn đề image `/etc/group`

Trong nhiều cluster/runtime versions, supplementary groups cho process có thể được **merge** từ những nhóm mà user được liệt kê trong `/etc/group` của container image, bên cạnh groups khai báo trong Pod. Vì vậy process có thể sở hữu GID bổ sung mà reviewer **không thấy chỉ từ `supplementalGroups`/`fsGroup`** trong YAML.

Ví dụ image:

```text
/etc/passwd:
  app:x:10001:10001:...

/etc/group:
  app:x:10001:
  shared-reports:x:24000:app
  legacy-admin:x:35000:app
```

Nếu cluster dùng policy nhóm mặc định merge theo behavior/version, app có thể có thêm GID `35000`, tạo quyền truy cập không chủ ý tới volume/files nếu group ấy tồn tại ở host/backend.

### 9.2. `Merge` và `Strict`

Kubernetes có cơ chế `supplementalGroupsPolicy` ở Pod-level trong các phiên bản hỗ trợ:

- `Merge`: có thể cộng thêm group memberships từ `/etc/group` trong image vào các nhóm khai báo.
- `Strict`: nhằm chỉ sử dụng nhóm được khai báo rõ ở Pod securityContext cho phần supplementary group, tránh image âm thầm thêm groups.

**Lưu ý phiên bản:** Tính khả dụng, trạng thái feature gate, hỗ trợ kubelet/CRI và behavior khi node không hỗ trợ thay đổi theo phiên bản Kubernetes. Trước khi sử dụng phải đọc tài liệu chính thức cho **cluster version và node support**, không tự cho rằng setting đã enforce chỉ vì YAML được chấp nhận.

### 9.3. Ví dụ review (version-dependent)

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 24000
    supplementalGroups:
      - 24001
    supplementalGroupsPolicy: Strict
```

Đặt field chỉ khi cluster hỗ trợ đúng schema/feature. Kiểm tra Pod admission, node capabilities và **effective process groups** trong sandbox; nếu node không hỗ trợ, có phiên bản thể hiện hành vi fail/deny scheduling khác. Không coi `Strict` thay filesystem ACL/mount enforcement.

### 9.4. Runtime identity evidence

Khi có Pod sandbox đã chạy, các cách xem effective identity gồm:

- `id` hoặc `id -G` trong container nếu image có utility và bạn có quyền thực thi lệnh.
- `/proc/<pid>/status`: các trường `Uid`, `Gid`, `Groups`, chỉ trong sandbox và không lấy thông tin quá phạm vi.
- Kubernetes Pod status có thể hiển thị phần thông tin user/group do runtime cung cấp trong những phiên bản hỗ trợ; xác minh schema/version.

**Đừng thêm shell/privileged debug container vào production chỉ để chạy `id`.** Với distroless image, xây test workload riêng hoặc quan sát runtime metadata do platform owner cung cấp.

### 9.5. Tại sao nên kiểm kê số GID trên mọi node?

Một GID `24000` trong namespace A có thể bị một image khác dùng với ý nghĩa hoàn toàn khác. Khi các Pods share NFS/PVC/hostPath hoặc runAsGroup/supplementalGroups không được kiểm soát, numeric group collision có thể tạo quyền truy cập ngoài ý muốn.

Hãy xây registry GID theo data class/trust domain, owner và namespace; hạn chế dùng arbitrary `fsGroup` ở multi-tenant clusters bằng admission rules và storage isolation.

### 9.6. Chính sách không chỉ kiểm tra `fsGroup`

Một linter yêu cầu `fsGroup: 24000` mà không xem:

- Additional supplementary groups.
- Image group membership.
- Container-level `runAsGroup` overrides.
- Writable mounts của các containers khác.
- Data owner/ACL và shared PVC consumers.

... có thể tạo cảm giác sai về least privilege. Cần cả spec, runtime identity và filesystem metadata trong coverage hợp lý.

## 10. Mẫu Pod/PVC: một writer không root trên volume riêng

### 10.1. Bối cảnh

Một worker tạo báo cáo nội bộ và lưu trên PVC:

- Process UID 10001, primary GID 10001.
- Storage group GID 24000.
- Chỉ một Pod được phép ghi volume, nhưng nhóm UID/GID vẫn phải đúng.
- Root filesystem read-only; scratch temp không chứa dữ liệu cần lưu.
- PVC và StorageClass do platform owner cấp từ trước.

Đây là ví dụ architecture review, không được triển khai trực tiếp khi chưa xác minh image, driver và ownership hiện có.

### 10.2. PVC với RWOP khi CSI/backend hỗ trợ

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: report-data
  namespace: storage-lab
spec:
  storageClassName: lab-single-writer
  accessModes:
    - ReadWriteOncePod
  resources:
    requests:
      storage: 1Gi
```

`ReadWriteOncePod` cần storage driver/cluster support phù hợp. Nếu không có feature/support, phải chọn access mode khác với nhận thức đúng giới hạn; không mặc định RWO đồng nghĩa single Pod. `lab-single-writer` là tên StorageClass giả định, không tạo tự động.

### 10.3. Pod tham chiếu PVC

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-writer
  namespace: storage-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: report-writer
  namespace: storage-lab
  labels:
    app: report-writer
spec:
  serviceAccountName: report-writer
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.invalid/team/writer@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /var/lib/report
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: report-data
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
```

**Rà soát trước khi deploy:**

1. Image digest thay bằng **digest thật đã scan/ký/được approve**.
2. Container code có thực chạy với UID 10001 và ghi dưới `/var/lib/report`?
3. Pod có cần `fsGroup` khi volume đã được provision đúng owner? Nếu có, driver có áp được không?
4. RWOP có support/attach semantics phù hợp? Có backup/restore plan?
5. `OnRootMismatch` có nguy cơ bỏ qua files nội bộ sai quyền sau restore không?
6. `emptyDir.medium: Memory` và memory limits có đủ cho temp workload?
7. Không có SA token mặc định khi ứng dụng không cần Kubernetes API, nhưng imagePull/identity khác được quản lý riêng?
8. Ownership/group/ACL trên PVC có đúng trust domain của worker không?

### 10.4. Vì sao không đặt `fsGroup` ở container?

Đoạn sau **sai schema/ý định**:

```yaml
# KHÔNG DÙNG; minh họa field đặt sai.
containers:
  - name: writer
    securityContext:
      fsGroup: 24000
```

Kubernetes Pod-level `spec.securityContext.fsGroup` là vị trí áp dụng. CI schema validation phải phát hiện unknown field/field placement không hợp lệ; không cho phép một manifest “gần giống đúng” vượt policy.

### 10.5. Khi ứng dụng chỉ cần đọc

Nếu worker chỉ cần đọc reports từ PVC, nên cân nhắc:

- `volumeMounts[].readOnly: true`.
- PVC/backend permissions chỉ cấp group read/traverse.
- Không cấp group write cho app không cần.
- Không để cùng Pod có sidecar với mount RW không review.
- Không dùng fsGroup ownership mutation để “cho đọc nhanh” nếu thay đổi group của shared volume sẽ ảnh hưởng writers.

## 11. Mẫu shared RWX PVC: writer group và reader group

### 11.1. Bối cảnh hệ thống

Một pipeline trong cùng trust domain có:

- Producer A và B cùng được phép tạo file.
- Consumer C chỉ đọc báo cáo.
- Storage backend cung cấp RWX với POSIX-compatible semantics đã được chứng thực.
- Directory đã pre-provision `group=24000`, mode `2770`, writer app dùng umask đúng hoặc default ACL.
- Consumer C có read-only mount và quyền đọc được cấp qua ACL hoặc group khác **không làm thay root directory ownership của share**.

### 11.2. Không dùng một fsGroup để định nghĩa reader-only

Tránh:

```yaml
# MINH HỌA RỦI RO — không deploy.
spec:
  securityContext:
    fsGroup: 24001  # Reader muốn đọc, nhưng có thể thay ownership trên share.
```

Nếu kubelet/driver áp group ownership/permission, nó có thể làm group dữ liệu chuyển từ writer `24000` sang reader `24001`, gây lỗi của producer hoặc mở quyền không mong muốn. Với một share có ACL nhiều nhóm, không nên bắt buộc mọi Pod chọn một fsGroup thay thế group root của volume.

### 11.3. Producer Pod template tham khảo

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-producer
  namespace: storage-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-producer
  template:
    metadata:
      labels:
        app: report-producer
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 24000
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: producer
          image: registry.example.invalid/team/producer@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: reports
              mountPath: /reports
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: reports-shared-rwx
```

**Điều kiện:** PVC `reports-shared-rwx` và backend RWX tồn tại, group 24000 được quản trị, concurrency/file creation semantics được kiểm tra. Ví dụ không có command/server thực và image là placeholder, không phải deployment hoàn chỉnh.

### 11.4. Consumer read-only tham khảo

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: reports-auditor
  namespace: storage-lab
spec:
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10003
        runAsGroup: 10003
        supplementalGroups:
          - 24001
      containers:
        - name: auditor
          image: registry.example.invalid/team/auditor@sha256:REPLACE_WITH_REAL_DIGEST
          volumeMounts:
            - name: reports
              mountPath: /reports
              readOnly: true
      volumes:
        - name: reports
          persistentVolumeClaim:
            claimName: reports-shared-rwx
            readOnly: true
```

Trong ví dụ, **không đặt `fsGroup: 24001`** ở consumer, vì cần giữ server-side group 24000 của writer và dùng ACL/group membership riêng cho reader. Nếu backend không hỗ trợ ACL như giả định, phải thay thiết kế (tách datasets, đồng bộ bản sao read-only, gateway/HTTP API). `supplementalGroups` chỉ có tác dụng nếu ACL/mode/backend cho phép group 24001 đọc.

### 11.5. Tradeoff khi nhiều replicas cùng ghi

Hai replicas của `report-producer` có thể ghi vào RWX share nếu app được thiết kế cho concurrent writers. Cần thỏa:

- Mỗi worker dùng unique path hoặc lock/transaction.
- File creation mode và ownership thống nhất, không thay group liên tục.
- Mọi writers hiểu atomic rename và cache coherence của NFS/SMB backend.
- Không cùng mở một SQLite/DB data file nếu vendor không support multi-writer file access.
- Có retry/backoff và collision tests.
- Có backup/recovery/retention, không dùng RWX làm “high availability DB” mặc định.

### 11.6. Không dùng namespace Kubernetes để thay filesystem ACL

PVC/PV names, namespaces, ServiceAccounts và Pod Security Admission giúp quản trị resource access và Pod behavior, **không** tự điều khiển quyền trên shared filesystem sau mount. Nếu cross-namespace mounts/share được cho phép theo backend/architecture, phải đánh giá isolation tại storage và workload deployment. Không dựa vào namespace tên khác để kết luận files không thể bị đọc.

## 12. Docker đối chiếu: bind mount và nhóm bổ sung

### 12.1. Docker không có `fsGroup` như Kubernetes

Docker cho phép đặt UID/GID của container process và thêm supplementary groups; bind mount vẫn phản ánh owner/mode của host/backend. Ví dụ Compose để phân tích:

```yaml
services:
  app:
    image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    group_add:
      - "24000"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/lab/shared-data
        target: /data
        read_only: true
        bind:
          create_host_path: false
```

Với cấu hình này:

- Process chạy bằng UID/GID 10001 và có supplementary group 24000 nếu engine/runtime hỗ trợ.
- Bind mount `read_only: true` nhằm không cho writes qua mount đó.
- Docker **không tự đổi group owner** của `/srv/lab/shared-data` chỉ vì `group_add`.
- User namespace/rootless Engine có thể ánh xạ numeric IDs khác với host IDs.
- Không có volume encryption tự động; backend mã hóa/permission phải review riêng.
- `bind.create_host_path: false` tránh tự tạo source path trong implementation hỗ trợ, **không** xác minh mount source hay ownership.

Đây là mẫu static; image/digest và host path giả định, không deploy.

### 12.2. Trường hợp bị `Permission denied` dù có group_add

Giả sử:

```text
Host directory /srv/lab/shared-data:
  mode = 0700
  owner UID=15000
  group GID=24000

Container process:
  uid=10001, primary gid=10001, supplementary gids=[24000]
```

Group có tên trong process, nhưng group bits của directory là `---` nên process không traverse/read được (trừ cơ chế đặc quyền/ACL khác). Sửa phù hợp phải do owner storage cấp đúng group mode/ACL trên **lab path được phép**, không chạy container root/privileged hoặc `chmod 777`.

### 12.3. Rootless/user namespace mapping

Khi dùng rootless Docker hoặc user namespace remapping, UID 10001 trong container có thể ánh xạ thành UID khác trên host. Nếu bind mount dùng numeric GID 24000 trên host, group trong container có thể **không tương ứng** như bạn nghĩ.

Kiểm tra mapping từ platform owner, container runtime và filesystem metadata; không tự cấp broad capabilities hoặc disable user namespaces để workaround. Điều tương tự có thể xảy ra trong Kubernetes khi dùng Pod user namespaces trên cluster/backend hỗ trợ.

### 12.4. Vì sao Docker và Kubernetes lab có thể cho kết quả khác nhau?

Docker `group_add` thường chỉ ảnh hưởng process group membership, còn Kubernetes `fsGroup` có thể kích hoạt thêm ownership/permission adjustment ở volume. CSI driver delegation, NFS server, Pod user namespaces và security profiles làm kết quả khác nhau. Vì vậy:

- Không copy một Docker `user`/`group_add` example rồi kết luận `fsGroup` không cần.
- Không dùng success của local bind mount làm evidence cho NFS RWX PVC.
- Đo permissions tại nơi dữ liệu được mount **trong môi trường target**.
- Chốt backend/driver/version/mount options cùng với dữ liệu test.

### 12.5. Khi nào cần tách process?

Nếu cùng một Pod chứa một privileged sidecar có RW access toàn volume và main app chỉ cần read, group permissions riêng của main app **không ngăn** sidecar sửa dữ liệu. Kiến trúc tốt có thể là tách workload/SA/PVC và chỉ trao đổi qua API hoặc read-only copy. Pod là nhóm containers cùng tin cậy ở nhiều khía cạnh, không phải boundary cách ly tenant mạnh.

## 13. Kiểm chứng quyền thực tế mà không sửa dữ liệu

### 13.1. Không lấy Pod Running làm bằng chứng

Một Pod `Running` chỉ cho biết containers đang chạy; nó có thể chưa thử mở file dữ liệu quan trọng. Một PVC `Bound` chỉ xác nhận claim gắn PV; nó không chứng minh filesystem owner/mode đúng hoặc `fsGroup` đã được áp.

Để xác minh cần kết hợp:

- Pod-level `securityContext` và container override.
- Pod container statuses, events và Kubelet/CSI telemetry (nếu có).
- ServiceAccount/RBAC cho quyền sử dụng volume và điều khiển Pod.
- PVC/PV/StorageClass/CSIDriver metadata.
- Effective process numeric UID/GID/groups trên **sandbox workload**.
- File/directory metadata bằng `stat`, `namei`, `getfacl` ở đường test cho phép.
- Tác vụ đọc/ghi **dữ liệu giả trong scratch area**, nếu được phê duyệt.
- Cross-Pod access matrix (read/write/deny) và backend lock/consistency.

### 13.2. Đọc Pod securityContext bằng JSONPath

Khi được cấp quyền `get` trong namespace `storage-lab`:

```bash
# Metadata của Pod được tạo sẵn; không lấy Secret hoặc file data.
kubectl get pod POD_NAME -n storage-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.runAsGroup}{"\t"}{.spec.securityContext.fsGroup}{"\t"}{.spec.securityContext.fsGroupChangePolicy}{"\n"}'

# Xem các tên volume mount của từng container và readOnly flag.
kubectl get pod POD_NAME -n storage-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{":"}{.readOnly}{" "}{end}{"\n"}{end}'
```

JSONPath in trống cho trường không khai báo; **trống không có nghĩa giá trị 0, false hoặc quyền đã được thiết lập**. Nếu containers có riêng `securityContext.runAsUser/runAsGroup`, phải kiểm tra override đó.

### 13.3. Đọc PVC/PV/StorageClass

Trong sandbox có quyền read-only:

```bash
kubectl get pvc PVC_NAME -n storage-lab -o wide
kubectl get storageclass STORAGE_CLASS_NAME -o yaml
kubectl get csidriver CSI_DRIVER_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.fsGroupPolicy}{"\n"}'
```

Đầu ra StorageClass có thể chứa backend names, internal endpoints hoặc Secret references; giữ dưới quyền quản trị, không paste toàn bộ lên ticket/public chat. Nếu không có quyền đọc cluster-scoped resources, xin sanitized evidence từ platform owner.

### 13.4. Quan sát effective UID/GID trên process trong container lab

Chỉ trong một **Pod lab** có image chứa tiện ích `id` và được cho phép exec:

```bash
# Không thay đổi file, không đọc token.
kubectl exec -n storage-lab POD_NAME -c CONTAINER_NAME -- id
kubectl exec -n storage-lab POD_NAME -c CONTAINER_NAME -- id -G
```

Lưu ý:

- `id` hiển thị effective process identity của command được thực thi, cần so với process ứng dụng thực nếu entrypoint đổi credential.
- Distroless image không có `id`; không cài shell/debug package vào image production chỉ để test.
- `fsGroup` và `supplementalGroups` có thể cùng xuất hiện trong group list.
- Với `supplementalGroupsPolicy` hỗ trợ, so sánh nhóm hiệu lực với spec và image groups.

### 13.5. Đọc inode mode và group của **file lab**

Chỉ trên directory fixture đã được platform owner cho phép:

```bash
# PATH_LAB nằm trong scratch PVC/volume và không chứa data thật.
stat -c '%n uid=%u gid=%g mode=%a type=%F' /mnt/lab-scratch
namei -l /mnt/lab-scratch/sample.txt
getfacl -p /mnt/lab-scratch/sample.txt
```

`getfacl`/`namei` có thể không có trong image; cần dùng test toolbox được duyệt hoặc yêu cầu storage owner cung cấp metadata. Những lệnh trên chỉ đọc metadata, nhưng tên file/path vẫn có thể là metadata nhạy cảm. **Không dùng `cat`, `grep` hoặc `strings` lên dữ liệu người dùng để chứng minh quyền.**

### 13.6. Phân biệt khả năng ghi với quyền group

Nếu process không tạo được file trong `/mnt/lab-scratch`:

1. Xác định mount thực sự RW hay read-only.
2. Kiểm tra UID/GID/groups.
3. Kiểm tra path components, file/dir mode và ACL.
4. Kiểm tra `SELinux/AppArmor` hoặc security policy.
5. Xem backend NFS/SMB/csi mount options.
6. Xem quota, đầy disk/inodes, filesystem readonly/remount hoặc PVC capacity.
7. Xem app/file lock/umask và concurrency nếu thao tác create thành công nhưng write fail.

Không vội dùng `chmod -R 777`: nhiều nguyên nhân hoàn toàn không phải thiếu group write.

### 13.7. Evidence bảng có thể kiểm toán

| Tầng | Trường evidence | Ví dụ giá trị |
|---|---|---|
| Deployment | Commit, namespace, Pod revision | `abc123 / storage-lab / rev-2` |
| Pod identity | UID/GID/groups (non-secret) | `10001/10001/[24000]` |
| Pod storage | PVC name, mount target, RO/RW | `reports-rwx:/reports:RW` |
| CSI | Driver, fsGroupPolicy/delegation support | Từ provider docs và metadata |
| Backend | Filesystem, NFS export/SMB share, mount options | Sanitized info |
| Files | Scratch owner/group/mode/ACL | `uid=10001 gid=24000 mode=2770` |
| Test | Writer A/B và Reader C allow/deny | `A write PASS; C write DENIED` |
| Impact | Startup latency, inode count, CSI events | Baseline/change metrics |
| Governance | Data owner, policy exception, restore status | Ticket/expiry/reviewer |

Không upload raw database files, key material hoặc Kubernetes Secret values làm evidence.

## 14. Lab A — Đọc metadata và phân tích mode mà không chạy Kubernetes

### 14.1. Mục tiêu

Lab A là **static exercise**, không cần cluster, Docker hoặc Linux host. Không có bước thay ownership thật. Người học luyện logic Unix DAC và nhận diện những thông tin `fsGroup` **không đủ** để quyết định.

### 14.2. Fixture

Giả định Pod:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups: [24001]
    fsGroup: 24000
    fsGroupChangePolicy: OnRootMismatch
```

Đã biết process group membership hiệu lực (không xét image merging): `10001, 24001, 24000`. File/directory lab:

| Path | UID | GID | Mode | Hỏi |
|---|---:|---:|---|---|
| `/reports` | 15000 | 24000 | `2770` | Có traverse/create? |
| `/reports/new.csv` | 15000 | 24000 | `0660` | Có group read/write? |
| `/reports/old.csv` | 15000 | 31000 | `0600` | Có đọc được? |
| `/private` | 15000 | 24000 | `0700` | Có traverse? |
| `/public-readonly.csv` | 15000 | 31000 | `0644` | Có đọc được? |

### 14.3. Gợi ý đáp án (không xét ACL/LSM)

- `/reports`: Có, nếu mount RW, vì process thuộc group 24000 và group `rwx`.
- `new.csv`: Có group read/write qua group 24000.
- `old.csv`: Không theo DAC vì không phải owner, group 31000 không thuộc process, others `---`.
- `/private`: Không traverse theo group bits `---`, dù directory group 24000.
- `public-readonly.csv`: Có quyền đọc nhờ others `r--`, nhưng không được ghi. Cần kiểm tra các parent directories để kết luận thao tác full-path.

Nếu volume có `OnRootMismatch` và root đã đúng, `old.csv` có thể vẫn sai quyền; đây là tình huống thực tế cần test.

### 14.4. Câu hỏi mở rộng

1. Nếu `new.csv` mode `0640`, process có group write không?
2. Nếu `/reports` mode `2770` nhưng file mới mode `0644`, worker B có ghi được không?
3. Nếu `/private` nằm phía trên `/reports` trong full path, quyền có thay không?
4. Nếu reader Pod có `volumeMounts[].readOnly: true`, group write có đủ để nó sửa file?
5. Nếu file có POSIX ACL named group reader, logic DAC thuần mode bits còn đủ không?
6. Nếu process là owner UID 15000 nhưng owner bits thiếu write, group bits có write thì Linux ưu tiên class nào?

**Điểm tinh tế câu 6:** Theo permission-check DAC thông thường, matching owner UID chọn owner permission class; không “fall through” sang group permissions chỉ vì owner bits hạn chế. Một linter chỉ cộng tất cả bits có thể đưa ra kết luận sai.

## 15. Lab B — Docker bind mount chỉ đọc và group mapping

### 15.1. Điều kiện an toàn

Lab Docker chạy **chỉ khi** đã có sandbox Linux, một test image được duyệt và **một lab directory riêng** do host owner cấp. Không mount `/`, `/etc`, `/home`, Docker socket hoặc production datasets. Không dùng `--privileged`, `--cap-add=SYS_ADMIN`, `chown -R`, `chmod -R` hay destructive cleanup.

Ví dụ giả định:

```text
Host lab path: /srv/lab/shared-data
Owner host đã tạo fixture files với UID/GID/mode xác định
Allowed test image: <approved local image containing id/stat utilities>
No secrets and no business data in this directory
```

### 15.2. Nhìn vào khác biệt `group_add` và ownership

Compose mẫu ở mục 12.1 đặt:

```yaml
user: "10001:10001"
group_add:
  - "24000"
volumes:
  - type: bind
    source: /srv/lab/shared-data
    target: /data
    read_only: true
```

Người học phân tích:

- Process có supplementary GID 24000 theo semantics Engine.
- Directory/file owner/GID trên host **không tự chuyển** sang 24000 chỉ vì `group_add`.
- Bind mount RO chặn write qua mount (nếu Engine/backend hỗ trợ đúng).
- Host root/daemon và process khác có RW mount vẫn có thể thay dữ liệu.

### 15.3. Lệnh quan sát metadata trên Linux sandbox

```bash
# Chạy đúng trên host lab và path do owner cấp; chỉ đọc.
stat -c '%n %u:%g %a' /srv/lab/shared-data
findmnt -T /srv/lab/shared-data -o TARGET,SOURCE,FSTYPE,OPTIONS

# Nếu platform owner đã chạy lab container, có thể xem user/group
# mà không động tới file business data.
docker inspect --format '{{.Config.User}}' LAB_CONTAINER_ID
docker inspect --format '{{json .HostConfig.GroupAdd}}' LAB_CONTAINER_ID
```

Container metadata có thể chứa thông tin nội bộ; không dump toàn bộ `docker inspect` trên production vì env/config có thể chứa credentials. Không tự chạy `docker run` vào daemon rootful ngoài sandbox chỉ để thấy kết quả.

### 15.4. Bài tập bảng quyết định

| UID:groups | Directory gid:mode | Mount | Dự kiến write? |
|---|---|---|---|
| `10001:[24000]` | `24000:2770` | RW | Có, nếu path/ACL/backend cho phép |
| `10001:[24000]` | `24000:2770` | RO | **Không** qua mount |
| `10001:[24000]` | `24000:0700` | RW | Không, vì group bits không có |
| `10001:[24000]` | `31000:0770` | RW | Không theo DAC nếu không owner/other/ACL |
| `10001:[24000]` | `24000:2770` | RW trên NFS root-squash | Phải kiểm tra server ACL/ID mapping; không đoán |

### 15.5. Kết luận lab

Không được tuyên bố `group_add` của Docker và `fsGroup` của Kubernetes luôn tương đương. Một cái chủ yếu thay process group membership; cái kia có thể tương tác với volume ownership/mount group theo plugin/driver.

## 16. Lab C — Kubernetes scratch volume: hai container cùng nhóm

### 16.1. Điều kiện

Lab C là **tùy chọn**. Chỉ chạy trong namespace sandbox `storage-lab` đã được chủ cluster cấp, với quyền tạo một Pod lab và xóa đúng Pod do mình tạo. Không tạo/đụng PVC production, không mount NFS/cơ sở dữ liệu của người khác, không chỉnh CSIDriver/StorageClass hoặc namespace policies.

Sử dụng một **test image được platform owner approve**, có `sh`, `id`, `stat`, `sleep`. Manifest dùng hostname/digest placeholder; **chỉ khi thay bằng digest hợp lệ đã duyệt** mới có thể deploy.

### 16.2. Pod có hai containers với UID khác nhau

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: group-scratch-test
  namespace: storage-lab
  labels:
    owner: fs-group-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    fsGroup: 24000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: registry.example.invalid/team/lab-utils@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 1800"]
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
    - name: observer
      image: registry.example.invalid/team/lab-utils@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 1800"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 10002
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /scratch
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

**Điều thiết kế cố ý thể hiện:** Writer UID 10001 và observer UID 10002 khác nhau, nhưng cùng Pod-level `fsGroup: 24000`. Observer mount `/scratch` read-only; writer mount RW. Đó là một volume **ephemeral** chỉ thuộc Pod lab. Cơ chế `fsGroupChangePolicy` có thể không áp cho `emptyDir`; **không dùng lab này để kết luận PVC/CSI ownership traversal có hiệu lực**.

### 16.3. Kiểm tra static không tạo Pod

Trên máy có `kubectl` và file giả không chứa secrets:

```bash
# Schema/client validation; không tạo resource.
kubectl apply --dry-run=client -f group-scratch-test.yaml
```

Dry-run client không chứng minh admission mutation, image pull, chạy container, nhóm runtime hoặc mount permissions. Nếu chưa có image digest thật, chỉ review manifest bằng mắt hoặc validator phù hợp; không thay bằng image không rõ nguồn chỉ để chạy demo.

### 16.4. Kiểm tra runtime ở sandbox được cấp

Chỉ sau khi owner cấp quyền và approved image được thay:

```bash
kubectl apply -f group-scratch-test.yaml

# Quan sát metadata/status trước; không đọc dữ liệu business.
kubectl get pod group-scratch-test -n storage-lab -o wide

# Hai container có thể có UID khác nhưng cùng supplemental fsGroup.
kubectl exec -n storage-lab group-scratch-test -c writer -- id
kubectl exec -n storage-lab group-scratch-test -c observer -- id

# Chỉ đọc metadata của scratch volume do Pod lab sở hữu.
kubectl exec -n storage-lab group-scratch-test -c writer -- \
  stat -c '%u:%g %a %n' /scratch
```

Lệnh `kubectl exec` đòi quyền `pods/exec` và app image có utilities; không sử dụng trên production Pods để làm lab.

### 16.5. Tạo **một file giả** trong scratch (tùy chọn)

Chỉ trên Pod lab do mình sở hữu:

```bash
# Chỉ ghi một file giả trong emptyDir độc lập; không dùng PVC thật.
kubectl exec -n storage-lab group-scratch-test -c writer -- \
  sh -c 'umask 0007; printf "lab-only\n" > /scratch/test.txt'

# Chỉ đọc metadata, không yêu cầu đọc user data.
kubectl exec -n storage-lab group-scratch-test -c observer -- \
  stat -c '%u:%g %a %n' /scratch/test.txt
```

Nếu ứng dụng thiếu quyền tạo file hoặc mount khác kỳ vọng, **ghi lại điều kiện FAIL** và điều tra; không chạy `chmod 777` hoặc `chown -R`. Kết quả GID/mode phụ thuộc filesystem và behavior của app. Nếu observer mount read-only, nó không được ghi vào path đó qua mount ngay cả khi DAC group bits có write.

### 16.6. Quan sát hai câu hỏi tách biệt

| Kiểm tra | Ý nghĩa |
|---|---|
| `id` hiển thị fsGroup 24000 | Process có group membership được hỗ trợ |
| `stat /scratch` hiển thị owner/GID/mode | Volume directory metadata đã có giá trị nào |
| Writer tạo test.txt | Quyền tạo file qua mount RW ở tình huống lab |
| Observer xem `stat test.txt` | Có quyền traverse/read metadata từ mount RO (tùy policy) |
| Observer cố ghi (không cần thực hiện) | Về nguyên tắc mount RO phải chặn writes |
| File mới có đúng group 24000 không? | Cần xét setgid, app/umask, filesystem |

Không gộp tất cả thành “fsGroup passed” nếu chỉ một test PASS.

### 16.7. Dọn đúng Pod lab

Chỉ khi đã xác minh owner/name/namespace:

```bash
# Chỉ xóa chính xác Pod scratch do bài lab này tạo, không xóa PVC.
kubectl delete pod group-scratch-test -n storage-lab
```

`emptyDir` gắn vòng đời Pod, nên dữ liệu giả có thể mất khi Pod bị xóa. Không dùng lệnh xóa namespace hoặc label selector rộng; không thao tác production resources.

## 17. Lab D — Mô phỏng kiểm tra Linux DAC bằng Python standard library

### 17.1. Mục tiêu

Lab D **không** cần Docker/Kubernetes, không đọc files thật, không chạy `chown`/`chmod` và không kết nối network. Mô hình nhỏ chỉ kiểm tra quy tắc owner-group-other của POSIX DAC từ **fixture**. Nó không mô phỏng ACL, NFS/SMB, SELinux, capabilities, user namespaces hoặc ownership traversal của kubelet/CSI.

### 17.2. Script mẫu

Người học có thể lưu trong máy lab thành `fs_group_dac_lab.py`. Worker soạn bài **không chạy Python** hoặc tạo file ngoài Markdown/YAML được giao.

```python
#!/usr/bin/env python3
"""Offline DAC fixture: no filesystem access, no cluster, no I/O mutation."""

PROCESS_UID = 10001
PROCESS_GIDS = {10001, 24000}

FILES = {
    "shared_dir": dict(uid=15000, gid=24000, mode=0o2770),
    "shared_file": dict(uid=15000, gid=24000, mode=0o660),
    "old_file": dict(uid=15000, gid=31000, mode=0o600),
    "private_dir": dict(uid=15000, gid=24000, mode=0o700),
    "public_file": dict(uid=15000, gid=31000, mode=0o644),
    # Matching owner UID takes priority over matching GID.
    "owner_precedence": dict(uid=10001, gid=24000, mode=0o460),
}

READ = 0b100
WRITE = 0b010
EXECUTE = 0b001

def class_bits(node, uid, gids):
    mode = node["mode"] & 0o777
    if uid == node["uid"]:
        return (mode >> 6) & 0b111
    if node["gid"] in gids:
        return (mode >> 3) & 0b111
    return mode & 0b111

def permitted(node, operation, uid=PROCESS_UID, gids=PROCESS_GIDS):
    # Simplified POSIX DAC only. No ACL/LSM/root/mount/backend checks.
    return bool(class_bits(node, uid, gids) & operation)

assert permitted(FILES["shared_dir"], EXECUTE)
assert permitted(FILES["shared_dir"], WRITE)
assert permitted(FILES["shared_file"], READ)
assert permitted(FILES["shared_file"], WRITE)
assert not permitted(FILES["old_file"], READ)
assert not permitted(FILES["private_dir"], EXECUTE)
assert permitted(FILES["public_file"], READ)
assert not permitted(FILES["public_file"], WRITE)

# Owner UID matches; owner bits 4, group bits 6:
# write must be denied despite group write bit.
assert permitted(FILES["owner_precedence"], READ)
assert not permitted(FILES["owner_precedence"], WRITE)

# Even when DAC says write OK, an RO mount prohibits the write:
mount_readonly = True
assert permitted(FILES["shared_file"], WRITE)
assert not (permitted(FILES["shared_file"], WRITE) and
            not mount_readonly)

# OnRootMismatch does not inspect every nested file when root matches.
root_is_compliant = True
old_nested_file_is_readable = permitted(FILES["old_file"], READ)
assert root_is_compliant and not old_nested_file_is_readable

for name, item in FILES.items():
    print(name, "read=", permitted(item, READ),
          "write=", permitted(item, WRITE),
          "execute=", permitted(item, EXECUTE))

print("LAB PASS")
```

### 17.3. Kết quả mong đợi

- `shared_dir`: execute và write đều True theo group class.
- `shared_file`: read/write đều True.
- `old_file`: không đọc được theo DAC.
- `private_dir`: không traverse được.
- `public_file`: read True, write False.
- `owner_precedence`: UID owner có read nhưng **không có write** dù group GID match và group bits cho write.
- Mount `readOnly` có thể chặn write dù DAC group write cho phép.
- Dòng cuối `LAB PASS`.

Script **không kiểm tra** POSIX ACL mask, file creation, sticky bit deletion, directory path chains, SELinux/AppArmor, NFS group ID mapping hoặc đúng/sai của CSI driver. Đây là công cụ đào tạo reasoning.

### 17.4. Negative tests

1. Đổi `shared_dir.mode` thành `0o700`: group write/execute không còn.
2. Đổi `shared_file.mode` thành `0o640`: group write trở thành False.
3. Thêm GID `31000` vào process groups: `old_file` mode 0600 vẫn không đọc được vì group bits `---`.
4. Đổi `old_file.mode` thành `0o640` và có GID 31000: đọc được nếu có path traverse.
5. Đổi `owner_precedence.uid` sang 15000: nếu group match, group write cho phép.
6. Đặt `mount_readonly=False`: DAC write của shared_file có thể hiệu lực, nhưng hệ thống thực vẫn cần xem ACL/LSM/backend.

Đừng xóa assertions để tạo `LAB PASS`; giải thích tác động từng thay đổi.

## 18. Lab E — Tabletop migration quyền khi nhiều Pods đang chia sẻ PVC

### 18.1. Kịch bản

Một RWX share có 900.000 files:

```text
Backend: NFS-based RWX storage (đã được review)
Current root: uid=11000, gid=22000, mode=2770
Pod A: uid=11000, groups=[22000]
Pod B: uid=12000, groups=[22000]
Proposed GID: 24000
Pod C (auditor): uid=13000, groups=[23000], read-only
Backup: nightly snapshots; restore has not been tested recently
```

Developer đề xuất thêm `fsGroup: 24000` vào cả ba Pods và bật `fsGroupChangePolicy: Always`.

### 18.2. Yêu cầu phân tích

1. CSI driver xử lý fsGroup bằng kubelet chown, delegated mount group hay bỏ qua?
2. NFS root_squash/ACL/idmapping có cho phép thay ownership không?
3. Traversal của 900.000 files sẽ ảnh hưởng startup latency/IOPS thế nào?
4. Pod A/B hiện dùng GID 22000; nếu group chuyển 24000 quá sớm, Pod cũ có mất quyền không?
5. Pod C chỉ cần read, có nên dùng fsGroup 24000 giống writers?
6. Có files mang owner/GID riêng theo subdirectory không?
7. ACL/umask/setgid directory hiện tại ra sao?
8. Backend snapshot có thể restore permissions/ACL chính xác không?
9. Nếu NFS server xử lý group theo ACL riêng, `fsGroupChangePolicy` có tác dụng không?
10. Khi nào phải dừng migration và rollback?

### 18.3. Chiến lược migration tham khảo

**Phase 0 — Inventory/backup:** Data owner, owners/GIDs/ACL, consumers, size/inodes, CSI driver, snapshot/restore baseline, denied/allowed access matrix.

**Phase 1 — Design:** Chọn một nhóm owner mới hoặc tách datasets; phân quyền writer/reader riêng; kiểm chứng app umask/ACL và lock semantics.

**Phase 2 — Pilot:** Tạo bản sao nhỏ ở namespace/storage sandbox, chạy nhóm Pods phiên bản mới và hiện tại, đo mount latency và phép read/write/deny.

**Phase 3 — Controlled cutover:** Lập maintenance/rolling strategy; hạn chế concurrent writers khi thay quyền; migrate permission theo paths rõ, không chạy chown toàn share như một init container.

**Phase 4 — Verify:** Kiểm tra file cũ/mới, Pod A/B/C, backup integrity, new file group propagation, mount performance và audit.

**Phase 5 — Retire/rollback:** Chỉ xóa backward-compatible ACL/group cũ khi mọi clients đã chuyển và rollback không cần; giữ evidence về dữ liệu chưa migrate.

### 18.4. Tiêu chí BLOCK

- Chưa có data owner/backup/restore test.
- Chưa biết driver support hoặc NFS ACL/root-squash behavior.
- Hệ thống đang có multi-writer cùng thay permission không có coordination.
- Không kiểm kê được các subdirectories có owners/tenants riêng.
- Đề xuất `chown -R` không có scope/changepoint/rollback.
- Pod C reader được cấp group write chỉ để tránh lỗi.
- Không có kiểm tra khả năng đọc file cũ sau rollback.

**Lab E chỉ là tabletop**, không chạy permission migration trên storage thật.

## 19. CI/CD và policy-as-code cho `fsGroup` và shared volumes

### 19.1. Vì sao policy không nên chỉ yêu cầu một GID cố định?

Một rule “mọi Pod phải có `fsGroup: 24000`” có thể khiến:

- Volume riêng của tenant A dùng chung group với tenant B.
- Pod chỉ đọc trên ACL backend bị thay ownership.
- RWX share hàng triệu files bị quét/chown làm outage.
- CSI driver `fsGroupPolicy: None` không thực hiện điều linter kỳ vọng.
- App không cần volume nào vẫn nhận group bổ sung không có mục đích.
- Storage permission requirements bị gộp với Pod security controls khác.

Chính sách tốt tập trung vào **dữ liệu, trust boundary và quyền thật cần thiết**, không coi “fsGroup tồn tại” đồng nghĩa “Pod an toàn”.

### 19.2. Pipeline kiểm soát phù hợp

```mermaid
flowchart TD
  A["Source: Pod template + PVC + SA + StorageClass ref"]
  B["Classification: dataset/tenant/shared consumers"]
  C["Render Helm/Kustomize và validate schema"]
  D["Policy: UID/GIDs/mounts/access modes/exception"]
  E["Driver/backend evidence: CSI + ACL + group policy"]
  F["Sandbox tests: group membership, file old/new, RO/RW"]
  G["Review performance + data migration / restore"]
  H{"Release approved?"}
  I["Production rollout có kiểm soát"]
  J["Audit permission drift, failures, access"]
  A --> B --> C --> D --> E --> F --> G --> H
  H -->|"Yes"| I --> J
  H -->|"No"| A
```

### 19.3. Các rule mẫu

| Rule ID | Scope | Kiểm tra | Vì sao |
|---|---|---|---|
| FS-001 | Stateful workload | Không chạy root nếu không có lý do được duyệt | Giảm privileges |
| FS-002 | Shared PVC | Data owner và danh sách consumers được khai báo | Xác định trust boundary |
| FS-003 | Pod identity | `runAsUser`/`runAsGroup`/`fsGroup` thuộc allowlist theo dataset | Tránh group collisions |
| FS-004 | Pod mounts | Read-only consumer có `volumeMounts.readOnly: true` | Hạn chế writer paths |
| FS-005 | RWX workloads | Multi-writer coordination và ACL strategy | Chống corruption/cross-access |
| FS-006 | CSI | `fsGroupPolicy`/delegation support được xác minh | Tránh suy chown không xảy ra |
| FS-007 | Large PVC | Không tự triển khai recursive chown ở init container | Bảo vệ startup latency |
| FS-008 | Sensitive datasets | Không mount share rộng giữa tenants | Chống exfiltration |
| FS-009 | RunAsGroups | Không có implicit image group gây privilege creep | Least privilege groups |
| FS-010 | Backup/restore | Permissions/ACL migration và restore có evidence | Recoverability |
| FS-011 | Raw block | Không áp giả định filesystem chown cho `volumeDevices` | Đúng semantics |
| FS-012 | Host integrations | Không mount host root/Docker socket/privileged | Bảo vệ node |

Những rule IDs chỉ là mẫu quản trị, không phải feature được Kubernetes tự enforce. Tổ chức có thể triển khai bằng ValidatingAdmissionPolicy, Kyverno, Gatekeeper/OPA hoặc CI scanner riêng theo version, nhưng cần **dữ liệu bên ngoài Pod spec** để kiểm tra ownership của backend và multi-consumer inventory.

### 19.4. Manifest và policy nhận thức được từng loại dữ liệu

```yaml
# PSEUDOPOLICY — chỉ là record minh họa, KHÔNG apply trực tiếp.
policy_id: FS-OWNERSHIP-001
data_class: confidential
workload_class: reports-writer
allowed_namespace: reports-prod
allowed_fs_groups:
  - 24000
allowed_pvcs:
  - reports-shared-rwx
required:
  run_as_non_root: true
  volume_mount_scope: "/reports"
  mount_read_only: false
  backend_acl_verified: true
  shared_consumer_inventory: true
forbidden:
  - privileged_container
  - host_root_bind_mount
  - recursive_chown_at_startup
exceptions:
  owner_and_expiry_required: true
```

Một YAML record chỉ thể hiện **ý định**. CI cần mapping thực từ PVC→PV→CSI→backend, cùng ownership/ACL evidence do platform owner cung cấp; không thể tự chứng minh qua string `allowed_fs_groups`.

### 19.5. Helm chart values phải render đúng Pod field

```yaml
# values.yaml của chart giả định (không phải schema Kubernetes).
podSecurityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 24000
  fsGroupChangePolicy: OnRootMismatch
volumePermissions:
  recursiveChownInitContainer: false
```

Những keys trong Helm values chỉ có tác dụng nếu template của chart dùng chúng và render đúng `spec.template.spec.securityContext`. Nhiều chart có options kiểu `volumePermissions.enabled` tạo init container root/chown; **review template thực** và loại bỏ workaround nếu có thể.

### 19.6. Kustomize overlays có thể thay GID ngoài ý muốn

Một base chart dùng fsGroup 24000, production overlay đặt 31000:

- Data owner đã cho phép group 31000 chưa?
- Có phải volume data cũ được group 24000?
- Có Pod/tenant khác còn dùng group 24000?
- Có phát sinh ownership traversal dài hoặc ACL break không?
- CSI driver có áp group hay bỏ qua?
- Rollback về 24000 có còn đọc được data mới tạo sau migration?

CI phải scan **rendered manifests của đúng môi trường**, không chỉ base YAML.

### 19.7. Admission limitations

Admission policy xem Pod spec và một số API resources theo quyền/phiên bản, nhưng thường **không đọc quyền từng inode** trên PVC, ACL server hoặc mount-time CSI negotiation. Do đó:

- Admission chặn trường đặc quyền/GID ngoài allowlist.
- CI kiểm tra PVC, StorageClass, metadata và exception.
- Storage owner cung cấp backend ACL/mapping attestation.
- Sandbox tests xác minh file permission/runtime behavior.
- Monitoring phát hiện drift trong vận hành.

Không quảng cáo một policy `fsGroup != null` là biện pháp compliance đầy đủ.

### 19.8. Cho phép exception theo trust boundary

Một exception nên ghi:

| Trường | Ví dụ |
|---|---|
| Workload | `reports-migration-job` |
| Namespace/owner | `reports-prod / team-reports` |
| PVC/backend | `reports-shared-rwx / NFS driver X` |
| UID/GIDs | `10001 / [24000, 24001]` |
| Lý do | Di chuyển ownership của bản sao dữ liệu được cấp phép |
| Phạm vi đường dẫn | `/reports/legacy-export` |
| Thời hạn | Một maintenance window có approval |
| Rollback | Snapshot restore/permission mapping được kiểm chứng |
| Security review | IAM/host access/CSI root-squash/ACL |
| Evidence | Cụ thể tests trước/sau + owner/approver |

Không dùng exception “cho toàn namespace, mãi mãi” để che owner hoặc group ID không được kiểm kê.

### 19.9. Không thay quyền production bằng CI job

CI runner không nên được cấp quyền root vào NFS/PVC production để “chạy chmod/chown và fix” tự động. Quy trình hợp lý:

1. Phát hiện misconfiguration qua IaC/policy.
2. Tạo remediation plan và xác định data owner.
3. Snapshot/backup và test restore trong sandbox.
4. Apply migration riêng qua operational change được phê duyệt.
5. Kiểm tra ứng dụng và volume metadata sau cutover.
6. Ghi evidence, rollback readiness và theo dõi.

## 20. Troubleshooting: `Permission denied`, mount delays và RWX anomalies

### 20.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hành động an toàn |
|---|---|---|
| UID 10001 không ghi được vào PVC | Directory chỉ cho owner root, thiếu group write | Xem `id`/`stat`/ACL, driver support và owner policy |
| Pod có fsGroup nhưng file GID không đổi | CSI delegation, `fsGroupPolicy None`, NFS backend hoặc OnRootMismatch | Xác định kubelet/CSI ownership path, không assume lỗi |
| Root của volume đúng, file cũ sai GID | `OnRootMismatch` bỏ traversal vì root phù hợp | Kiểm tra nested file fixture; thiết kế migration có backup |
| Pod `ContainerCreating` lâu | Kubelet chown trên nhiều inodes, CSI mount latency | Xem events/metrics/inode counts; không tăng quyền |
| NFS báo `Operation not permitted` khi chown | NFS root_squash/export ACL | Pre-provision group/ACL trên server, không disable squash vội |
| SMB stat cho GID khác kỳ vọng | CIFS mount uid/gid mapping hoặc server ACL | Review driver options/SMB identity model |
| Group GID đúng nhưng không traverse được | Parent directory thiếu `x` | Kiểm tra toàn đường dẫn và ACL |
| File mới nhóm đúng nhưng không ghi được | App umask/mode `0644` hoặc ACL mask | Xem mode khi create, default ACL, app behavior |
| File owner UID match nhưng group write vẫn không được | Owner permission class thiếu write | Xem DAC precedence, file mode/ACL |
| App write được nhưng reader không đọc | Group/ACL không cấp read, path parent bị chặn | Xem reader identity, RO mount, named ACL |
| Reader RO mount vẫn thấy file thay đổi | Writer khác có RW mount | RO chỉ chặn writes của reader, không bảo đảm immutability |
| Pod có group ngoài YAML | Image `/etc/group` merge | Review `supplementalGroupsPolicy` và runtime groups |
| Same fsGroup trên 2 Pod gây file overwrite | Concurrency và lock/atomicity | Sửa app multi-writer design, không chỉ permissions |
| PVC RWO vẫn có 2 Pods cùng ghi | Cùng node và driver behavior cho phép | Dùng RWOP khi phù hợp + app synchronization |
| RWOP PVC không schedule được | CSI/backend/version/attach constraints | Review support, event, topology; không ép RWX vô cớ |
| CSI driver upgrade đổi permission semantics | fsGroupPolicy/delegation/mount options thay | Regression test trên PVC lab, compare docs/releases |
| Restore làm app mất quyền | Backup không giữ UID/GID/ACL, files root-owned | Restore test quyền, migration có scope |
| Mount bị read-only ngoài dự kiến | Backend readonly/volumeMount flag/filesystem remount | Xem Pod spec, CSI events, storage health/quota |
| Chgrp thay group làm tenant khác đọc được | Shared GID hoặc ACL/other perms rộng | Containment, ownership inventory, revoke access |
| Init chown làm start mất hàng giờ | Recursive metadata I/O trên shared volume | Loại bỏ chown-at-start, pre-provision/migration |
| SELinux AVC/AppArmor deny | LSM policy/label chặn dù DAC cho phép | Review audit, labels/policy, không tắt toàn hệ thống |
| Docker bind mount RO nhưng app cần write | Mount explicitly readOnly | Quyết định data flow, thêm scoped RW lab path nếu được duyệt |
| Windows/SMB ACL không khớp UID/GID | SID/identity mapping của server | Đọc backend ACL bằng storage owner; không sửa chmod bừa |

### 20.2. Phân tích theo cây quyết định

```mermaid
flowchart TD
  A["Pod không đọc/ghi được volume"]
  B{"Mount có đúng và healthy?"}
  C["Kiểm tra PVC/PV/CSI/events/mount RO/topology"]
  D{"Process UID/GID/groups đã đúng?"}
  E["Kiểm tra runAsUser/runAsGroup/fsGroup/image groups"]
  F{"Filesystem parent/file mode và ACL cho phép?"}
  G["Kiểm tra stat/namei/getfacl/umask trên fixture"]
  H{"Backend có semantics riêng?"}
  I["NFS root_squash, SMB ACL, CSI mount group, LSM"]
  J["Đánh giá data owner, multi-Pod impact và migration"]
  K["Sửa trong sandbox, test allow/deny, rollout"]
  A --> B
  B -->|"Không"| C --> J
  B -->|"Có"| D
  D -->|"Không"| E --> J
  D -->|"Có"| F
  F -->|"Không"| G --> J
  F -->|"Có"| H
  H -->|"Có"| I --> J
  H -->|"Không"| J
  J --> K
```

### 20.3. Chẩn đoán cụ thể lỗi “permission denied”

Thứ tự gợi ý:

1. **Error path:** Exact pathname và operation là `open`, `create`, `rename`, `mkdir` hay `unlink`?
2. **Mount:** Container nào? `volumeMount.readOnly`, mount target và PVC ID?
3. **Process:** `id`/effective UID/GID/groups, init vs main process, image group merge?
4. **Directory chain:** Permission traverse/search cho mọi parent directories?
5. **Target inode:** UID/GID/mode/ACL/mask, immutable flag/readonly filesystem nếu phù hợp?
6. **Storage:** NFS/SMB mount options, CSI fsGroupPolicy/delegation, server ACL, quota?
7. **Security layer:** SELinux/AppArmor, capabilities, user namespaces?
8. **Concurrency:** File lock/stale handle/race/rename semantics?
9. **Owner-approved fix:** Minimal permission/ACL, new isolated subdirectory hoặc app code correction.
10. **Regression:** Test file cũ/mới và tác động tới consumer Pod khác.

Nếu thiếu dữ liệu, báo `NEEDS_REVIEW` thay vì thử `chmod -R 777`.

### 20.4. Chẩn đoán Pod startup chậm

Khi gặp `ContainerCreating` nhiều phút:

- Xem Pod events ở sandbox, controller/CSI logs do platform cung cấp.
- Kiểm tra volume mount attempt, attach errors, topology/zone, KMS key availability (nếu encrypted).
- Kiểm tra PVC/file count (metadata estimation) và nhóm cũ/mới.
- Xem `fsGroupChangePolicy` và CSI `fsGroupPolicy`/delegation.
- Đo baseline thời gian mount ở một volume lab nhỏ, không truy vấn đệ quy dữ liệu production ngoài window.
- Tách nguyên nhân network storage latency với ownership traversal.
- Cân nhắc pre-provision permissions, OnRootMismatch đúng phạm vi và migration background có kiểm soát.

Không tự tăng `startupProbe` thành vô hạn để giấu mount latency nếu workload SLO bị ảnh hưởng.

### 20.5. Khi dữ liệu dùng chung bị sai quyền

Nếu Pod A đã tạo file với group 24000, Pod B đổi `fsGroup` thành 25000:

1. Dừng tiếp tục thay ownership hàng loạt trên share.
2. Ghi timeline/volume ID, Pod revision, CSI operations và process groups.
3. Sao lưu metadata cần phục hồi, xác minh snapshot/backup.
4. Xem ACL/gid mapping trước/sau và phạm vi files bị ảnh hưởng.
5. Cân nhắc rollback hoặc bổ sung ACL có hạn, không tự mở `0777`.
6. Thử remediation trên bản sao/sandbox; chỉ cutover qua change approval.
7. Theo dõi access failures và suspicious reads sau sửa.

### 20.6. Log/metrics an toàn

Các chỉ số nên theo dõi:

- PVC attach/mount latency và failures theo driver.
- Kubelet/CSI volume permission change duration (nếu có).
- Pod startup `Pending/ContainerCreating` durations.
- File access error rates theo application (không log nội dung file).
- NFS/SMB server auth/permission denials và latency.
- Resource pressure: metadata IOPS, inode usage, file count growth.
- Data restore success, permission regression incidents.
- Unauthorized PVC mounts, Pod securityContext/GID policy drift.

Không yêu cầu dump toàn bộ `kubectl describe`/container environment/Secret volumes lên public incident ticket; dùng sanitized evidence.

## 21. Ứng phó sự cố liên quan đến quyền volume

### 21.1. Phân biệt lỗi vận hành và rủi ro bảo mật

| Loại | Dấu hiệu | Ưu tiên |
|---|---|---|
| Permission outage | Pod không khởi động hoặc không tạo được file | Khôi phục dịch vụ và ngăn write vào path sai |
| Excess privilege | Pod có GID khiến nó đọc/ghi dữ liệu không thuộc owner | Cô lập truy cập, điều tra data exposure |
| Tampering/corruption | Writer không mong đợi ghi đè file trên RWX share | Bảo toàn evidence và dữ liệu, dừng source |
| Storage permission migration failure | Nhiều Pods mất quyền sau GID change | Dừng migration, đánh giá rollback/snapshot |
| Data exfiltration | Container bị RCE đọc share chứa tenant khác | Incident response, access graph và notification theo policy |
| Availability/resource issue | Chown traversal làm backend chậm | Giảm metadata load theo runbook, sửa startup strategy |

Không gọi mọi `EACCES` là security incident, nhưng cũng không bỏ qua trường hợp một Pod **đọc được nhiều hơn mong đợi** chỉ vì ứng dụng vẫn healthy.

### 21.2. Runbook 10 bước

1. **Detect:** Alert, application errors, audit hoặc người dùng báo mất/nhầm dữ liệu.
2. **Classify:** Availability, confidentiality, integrity hay kết hợp.
3. **Scope:** Namespace, Pod UID/revision, PVC/PV/backend ID, driver, root/mount paths, affected UID/GIDs.
4. **Contain:** Hạn chế Pod/identity/mount không được phép theo change/incident commander, tránh destructive changes.
5. **Preserve:** Events, ACL/mode/group metadata, audit, PV/backup/snapshot references, inode/file hashes nếu được owner cho phép.
6. **Assess impact:** Pods/tenants khác có cùng GID hoặc mount share không? Có access logs chứng minh read/write không?
7. **Root cause:** Pod securityContext change, CSI version/delegation, NFS ACL/root_squash, restore, umask hoặc image group merge.
8. **Remediate:** Scoped ACL/owner corrections trên bản sao/migration có approval, fix manifest/policy/code.
9. **Validate:** Allow/deny matrix, file cũ/mới, backup restore, startup latency và no regression ở consumer khác.
10. **Prevent recurrence:** Key controls, CI/admission, storage/GID inventory, alerts và postmortem.

### 21.3. Nếu một Pod đọc được dữ liệu của tenant khác

Cần xem:

- Hai tenants có dùng cùng PVC hoặc backend share không?
- GID của attacker process có được cấp qua `fsGroup`, `supplementalGroups` hoặc image `/etc/group`?
- ACL/server permissions có cho read không, kể cả khi Pod mount RO?
- Admission có cho tenant tạo Pod gắn PVC của tenant khác?
- Có data đã được trả qua HTTP/log/backup hay chỉ có khả năng đọc?
- Container compromise có hostPath/Docker socket hoặc privileged access không?

Hành động có thể gồm khóa quyền truy cập, cô lập workloads, thu hồi credentials liên quan, kiểm tra reads/writes qua audit, phục hồi files và thông báo theo policy. **Đổi GID đơn thuần không thu hồi dữ liệu đã bị sao chép**.

### 21.4. Nếu permissions bị thay hàng loạt do rollout

Đừng ngay lập tức chạy lệnh `chown -R` để “đưa tất cả về GID cũ”. Hành động đó có thể:

- Chồng lên tiến trình migration đang chạy.
- Tạo group churn và làm hỏng permissions của files mới.
- Tiếp tục gây tải metadata trên backend.
- Xóa dấu vết hoặc thay timestamps cần forensics.
- Phá khả năng đọc của Pods đang dùng group mới.

Đầu tiên xác định **ai đã thay**, path scope, snapshot có hiệu lực và matrix consumers. Sau đó chọn rollback Pod template/driver option hoặc restore/migration có kiểm soát.

### 21.5. Khi nghi mất tính toàn vẹn dữ liệu

RWX share có nhiều writers có thể bị corruption vì concurrent writes dù mode/ACL chính xác. Cần đánh giá file locks, application transactions, storage coherency và backup integrity, không chỉ chmod.

Nếu dữ liệu quan trọng (DB state, financial records, user uploads), yêu cầu:

- Cô lập writers hoặc tạm dừng ở tầng ứng dụng theo incident policy.
- Snapshot/evidence preservation trước sửa.
- So sánh checksums/transaction logs qua cơ chế application/vendor.
- Test restore isolated và xác minh database integrity.
- Chỉ mở lại writers sau khi root cause, coordination và permissions được sửa.

### 21.6. Sau khắc phục cần bằng chứng gì?

```yaml
# BẢN MẪU BÁO CÁO KHÔNG CHỨA DỮ LIỆU THẬT; KHÔNG APPLY.
incident_id: FS-GROUP-LAB-001
affected_dataset: reports-shared-rwx
storage_backend: csi-rwx-nfs-example
affected_workloads:
  - report-producer
  - reports-auditor
old_group: 22000
new_group: 24000
scope: "metadata-and-permission-drift"
root_cause_status: "investigating"
containment: "stopped-unapproved-permission-migration"
evidence:
  - "sanitized-pod-revision"
  - "sanitized-csi-events"
  - "backup-snapshot-reference"
validation:
  - "writer-access-matrix"
  - "reader-deny-write-test"
  - "restore-integrity-check"
owner: "platform-and-data-team"
```

Một báo cáo không có `raw customer files`, Kubernetes Secrets hoặc credentials; evidence nên chỉ chứa metadata cần thiết và đường dẫn nội bộ đã redacted phù hợp.

## 22. Mười bốn tình huống thực tế

### Tình huống A — Pod non-root không ghi được PVC

Ứng dụng `UID 10001`, PVC root directory `root:root 0755`. Workload cần tạo files nhưng không có group write.

**Nguyên nhân:** Process không phải root owner, other chỉ read/traverse. Một `fsGroup` có thể giúp khi driver và volume hỗ trợ ownership/permission handling.

**Giải pháp:** Xem securityContext/CSI policy, thử trên PVC lab, provision ownership/GID đúng hoặc scoped ACL. Không thêm privileged/root hoặc `chmod 777`.

### Tình huống B — CSI `fsGroupPolicy: None`

Team đặt `fsGroup: 24000` rồi chờ toàn bộ files đổi sang GID 24000; metadata vẫn giữ GID cũ.

**Nguyên nhân có thể:** Driver/CSIDriver policy không yêu cầu kubelet sửa ownership; backend có mount options/ACL riêng.

**Giải pháp:** Kiểm tra CSI driver support/delegation và storage admin permissions. Điều chỉnh backend/provisioning, không dùng init chown hàng loạt như mặc định.

### Tình huống C — `OnRootMismatch` bỏ qua file con lỗi

Root `/data` group 24000 mode 2770, nhưng `/data/legacy/report.csv` group 31000 mode 0600. Pod có `fsGroup: 24000` và `OnRootMismatch`.

**Nguyên nhân:** Root đã được xem phù hợp nên ownership traversal có thể bỏ qua file bên trong.

**Giải pháp:** Scan metadata có phạm vi trên bản sao, migration file cũ có backup và verification; không ép every-pod chown-R.

### Tình huống D — Startup mất hàng chục phút

StatefulSet sau deploy có trạng thái `ContainerCreating` lâu; PVC chứa hàng triệu inodes và storage metadata IOPS tăng.

**Nguyên nhân khả dĩ:** Kubelet/CSI permission traversal hoặc mount latency. Không kết luận trước khi có metrics/events.

**Giải pháp:** Kiểm tra `fsGroupChangePolicy`, CSI delegation và inode count; giảm recursive operations bằng pre-provisioned permissions/one-time migration.

### Tình huống E — NFS root_squash chặn init chown

Một root init container chạy `chown -R` trên NFS RWX và nhận `Operation not permitted`.

**Nguyên nhân:** NFS server có thể squash client root; group ownership do server định nghĩa.

**Giải pháp:** Storage owner thiết kế server-side ACL/GID/mount policy, không tắt root_squash hoặc mở export rộng để sửa nhanh.

### Tình huống F — File mới bị group read-only

Directory mode `2770`, hai writers cùng group 24000. Writer A tạo file mode `0644` nên writer B không sửa được.

**Nguyên nhân:** Setgid giúp kế thừa group, không tự ép file mode `0660`; app umask/default ACL có thể thiếu group write.

**Giải pháp:** Kiểm tra application file-creation semantics, umask/ACL có scope. Test files mới giữa writers, không chỉ old file permissions.

### Tình huống G — Group reader bị đổi thành owner của share

Auditor chỉ cần đọc nhưng được đặt `fsGroup: 24001` trên RWX share đang thuộc GID 24000 của producers.

**Nguy cơ:** Ownership adjustment có thể làm các writers mất quyền hoặc reader được cấp quyền rộng hơn.

**Giải pháp:** Dùng read-only mount và server ACL/named group 24001, hoặc tách bản sao read-only; không dùng fsGroup để thay nhóm owner toàn share.

### Tình huống H — Nhiều Pods cùng RWO PVC

Team nghĩ RWO chỉ cho một Pod, nhưng hai Pods trên cùng node ghi cùng PVC và làm hỏng file.

**Nguyên nhân:** RWO thường giới hạn mount theo node, không phải chỉ một Pod. File coordination là vấn đề riêng.

**Giải pháp:** Dùng RWOP nếu CSI support và yêu cầu single Pod; áp dụng application locks/DB HA architecture đúng vendor, backup/restore và admission.

### Tình huống I — RWX filesystem dùng chung giữa tenants

Tenant A/B có Pods khác namespace nhưng cùng storage backend và group ID 24000; image của B cũng có group 24000.

**Nguy cơ:** Data exposure/tampering nếu mount và ACL cho phép, namespace khác không tự tạo file isolation.

**Giải pháp:** Tách tenant volumes/ACL/backend shares, kiểm soát PVC access và group allowlists, audit runtime group membership.

### Tình huống J — Group không khai báo xuất hiện trong process

Manifest chỉ định `fsGroup: 24000` nhưng `id -G` trong lab còn có GID 35000.

**Nguyên nhân có thể:** Group membership từ image `/etc/group` được merge theo cluster/runtime policy.

**Giải pháp:** Review `supplementalGroupsPolicy` availability, image groups, node support và effective runtime identity; không coi YAML là toàn bộ group set.

### Tình huống K — Dữ liệu restore về root:root

Backup restore hoàn tất nhưng PVC files có UID/GID khác, ứng dụng non-root không đọc/ghi được.

**Nguyên nhân:** Backup tool/filesystem/restore target không giữ ownership/ACL/mapping như trước.

**Giải pháp:** Kiểm tra backup metadata fidelity, restore isolated, migrate quyền có scope và giữ snapshots/rollback. Không chạy recursive chown production không kiểm soát.

### Tình huống L — `volumeMounts.readOnly` bị hiểu là dữ liệu bất biến

Auditor Pod mount share RO, nhưng producer Pod vẫn sửa/xóa file đang đọc.

**Nguyên nhân:** RO chỉ chặn thao tác ghi **qua mount của auditor**; không chặn writers khác.

**Giải pháp:** Nếu cần immutable evidence, dùng snapshot/versioning/retention, application signing/checksums và access controls phù hợp, không chỉ mount RO.

### Tình huống M — CSI upgrade làm khác owner semantics

Sau nâng cấp driver, nhóm volume được áp ở mount-time thay vì kubelet recursive change; vài ứng dụng báo metadata GID khác kỳ vọng.

**Nguyên nhân:** CSI capability/version có thể thay cách áp fsGroup; mount options/backend mapping ảnh hưởng hiển thị.

**Giải pháp:** So sánh docs/version, staging regression, actual process access, file old/new permissions và rollback strategy. Không đổi CSIDriver cluster-wide không có phê duyệt.

### Tình huống N — Privileged init container gây lộ dữ liệu

Để fix `Permission denied`, team thêm init container root và mount toàn bộ `/shared`, dùng `chmod -R 777`. Các workloads khác bắt đầu đọc được dữ liệu cấm.

**Nguyên nhân:** Workaround bỏ qua data classification, least privilege và ACL design; chuyển quyền thành world-readable/writable.

**Giải pháp:** Chặn rollout, đánh giá data access exposure, bảo toàn logs/permissions evidence, phục hồi ACL trên bản sao/maintenance, tách group/volumes và bổ sung CI policy chống recursive permission fix.

## 23. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Phân biệt các trường identity

Giả sử:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 10002
  supplementalGroups: [24001]
  fsGroup: 24000
```

Hãy mô tả primary GID, supplementary groups, vai trò `fsGroup` đối với process và volume; nêu vì sao không thể kết luận group owner của mọi file đã là 24000. Khi nào image `/etc/group` có thể bổ sung group khác?

### Bài tập 2 — Quyền DAC và đường dẫn cha

Process UID 10001, groups `{10002, 24000}`. Path:

```text
/data/         0700  owner UID=15000, GID=24000
/data/file     0660  owner UID=15000, GID=24000
```

Process có đọc/ghi được file không theo DAC thông thường? Tại sao? Nếu `/data` thành `2770`, câu trả lời thay đổi thế nào khi mount RW và không có ACL/LSM deny?

### Bài tập 3 — Setgid và umask

Directory `/reports` mode `2770`, GID 24000. Writer A tạo `0644`, writer B cùng group cần ghi.

1. File có kế thừa GID không?
2. Writer B có group write không?
3. Umask nào có thể giúp file `0660` khi app dùng base mode 0666?
4. Nếu app chủ động tạo `0600` thì umask còn giải quyết được không?
5. Default ACL có tác dụng và rủi ro mask như thế nào?

### Bài tập 4 — OnRootMismatch

Root volume đúng GID/mode, còn một file legacy mode `0600` thuộc group cũ. Với `fsGroupChangePolicy: OnRootMismatch`, giải thích khả năng bỏ qua traversal, cách kiểm tra non-destructive và phương án migration. Không dùng chown-R làm câu trả lời mặc định.

### Bài tập 5 — Always và triệu inode

Một PVC có 2,5 triệu files, mỗi lần rollout Pod có startup delay. Hãy lập kế hoạch xem CSI delegation, `fsGroupPolicy`, inode count, `OnRootMismatch` và pre-provision permissions. Xác định metrics và điều kiện stop rollout.

### Bài tập 6 — CSI policy

Giải thích khác nhau giữa:

- `CSIDriver.spec.fsGroupPolicy: None`.
- `ReadWriteOnceWithFSType`.
- `File`.
- CSI `VOLUME_MOUNT_GROUP` delegation.

Nêu tại sao `fsGroupChangePolicy` có thể không điều khiển driver và vì sao không nên tự sửa CSIDriver thật để thử.

### Bài tập 7 — RWO và RWOP

Hai Pods cùng node mount một PVC RWO. Team tuyên bố “single writer guaranteed”. Phân tích giới hạn RWO, khi nào RWOP phù hợp, và vì sao cần application-level concurrency/DB support ngay cả khi group permissions đúng.

### Bài tập 8 — RWX shared volume và tenants

Tenant A và B dùng cùng GID trên một RWX share. Hãy:

1. Vẽ trust boundary và access matrix.
2. Đề xuất tách PVC hoặc ACL/per-tenant directory có owner rõ.
3. Chỉ ra admission/RBAC cần hạn chế Pod mount volume ngoài scope.
4. Đánh giá image implicit groups và `fsGroup` collisions.
5. Nêu cách audit một lần đọc trái phép mà không dump file data.

### Bài tập 9 — NFS root_squash

Pod init container root cố `chown` trên NFS và nhận `Operation not permitted`. Viết cách chẩn đoán phía kubelet/CSI/NFS server, vì sao không nên disable root_squash, và kế hoạch pre-provision group/ACL bởi storage owner.

### Bài tập 10 — SMB/CIFS và UID/GID mapping

Process trong Pod báo `id -G` có 24000, nhưng file trên SMB mount hiện owner GID 5000 và thao tác write thất bại. Nêu những thông tin cần từ driver, CIFS mount options và server-side Windows ACL. Tại sao `fsGroup: 24000` chưa đủ để kết luận?

### Bài tập 11 — So sánh Docker `group_add`

Viết một Compose example:

- `user: "10001:10001"`.
- `group_add: ["24000"]`.
- Bind mount host path lab với read-only.
- Rootfs read-only và capabilities drop.

Giải thích cái gì thay đổi trong process và cái gì **không** tự đổi trong host filesystem. Liên hệ user namespaces/rootless ID mapping.

### Bài tập 12 — Reader-only Pod

Auditor chỉ cần đọc shared reports. Hãy thiết kế:

- Read-only volume mount.
- Reader identity với group/ACL phù hợp.
- Không dùng `fsGroup` mới nếu điều đó có nguy cơ đổi group owner của shared volume.
- Tests để chứng minh reader đọc được file cũ/mới, nhưng không ghi được.
- Đường rollback khi restore permissions thay đổi.

### Bài tập 13 — Lab Python

Dùng `fs_group_dac_lab.py`:

1. Xác minh owner precedence.
2. Đổi `shared_file.mode` sang `0640` và giải thích write bị chặn.
3. Thêm GID 31000, giải thích file `0600` vẫn chặn group.
4. Giải thích vì sao mount RO có thể chặn DAC-allowed writes.
5. Liệt kê ít nhất năm control thực mà script **không** mô phỏng.

### Bài tập 14 — Quy trình permission migration

Một volume RWX có 900.000 files và ba consumers. Owner đề xuất thay GID 22000→24000. Viết kế hoạch 5 phase: inventory/backup, pilot, cutover, verification, retire/rollback. Yêu cầu bảng owner/GID/ACL files cũ/mới và test RTO/restore.

### Bài tập 15 — Báo cáo phê duyệt production

Bạn là reviewer cho một ứng dụng gồm:

- Deployment hai replicas cùng ghi reports.
- Job auditor chỉ đọc.
- NFS CSI driver có NFS root_squash.
- RWX PVC chứa dữ liệu của hai tenants.
- Một legacy init container đang chạy `chown -R` mỗi startup.

Soạn security review gồm:

1. Threat model và classification.
2. UID/GID/ACL/mount matrix của ba workloads.
3. Điều kiện CSI/kubelet quản lý fsGroup và group delegation.
4. Tác động nhóm dùng chung tới tenant isolation.
5. Tác động hiệu năng/availability của recursive chown.
6. Đề xuất kiến trúc tách PVC/ACL và single/multi-writer coordination.
7. Các bước sandbox verification/read-only evidence.
8. Kế hoạch backup/restore/migration/rollback.
9. CI/admission rules và exception owner/expiry.
10. Release verdict `BLOCK`, `NEEDS_REVIEW` hoặc `PASS` có lý do.

**Tiêu chí chấm:** Không đề xuất `chmod 777`/privileged/disable NFS root_squash như giải pháp chung; không xem `fsGroup` là bảo đảm tenant isolation.

## 24. Checklist review và vận hành

Checklist dùng cho **mỗi dataset/volume và mọi consumer Pod**. Với mục `N/A` phải ghi lý do; mục `UNKNOWN` chưa đủ để PASS. Không thực hiện permission migration trên production chỉ vì tick một checkbox.

### 24.1. Tài sản, owner và trust boundary

- [ ] Volume/PVC ID, data owner, classification và retention đã xác định.
- [ ] Danh sách tất cả Pods/controllers/containers có khả năng mount volume được kiểm kê.
- [ ] Xác định rõ writers, readers, admins và tenants cần tách.
- [ ] Đã review Pod creation/RBAC/admission để hạn chế workload trái phép mount PVC.
- [ ] Shared RWX chỉ dùng khi consumers có trust boundary phù hợp.
- [ ] Không dùng một GID chung để gộp các tenants cần cô lập.
- [ ] Đã xét dữ liệu cũ, dữ liệu mới, snapshots, backup và migration.
- [ ] Có audit/traceability cho các thao tác đọc/ghi nhạy cảm nếu cần.

### 24.2. Linux UID/GID và process identity

- [ ] `runAsUser` là UID hợp lệ, ít quyền, tương thích image.
- [ ] `runAsGroup` primary GID được giải thích và có owner.
- [ ] `supplementalGroups` chỉ chứa nhóm cần thiết.
- [ ] `fsGroup` được đặt ở Pod-level `spec.securityContext` khi cần.
- [ ] Không gán fsGroup “chuẩn toàn tổ chức” mà không xét data trust domain.
- [ ] Effective process groups được xác minh trên sandbox, không chỉ đọc YAML.
- [ ] Đã xét implicit image `/etc/group` và hỗ trợ `supplementalGroupsPolicy`.
- [ ] Numeric UID/GID giữa nodes/containers/backend được quản lý nhất quán.
- [ ] Không dùng privileged/root/DAC override/chown-R tùy tiện để né permission.

### 24.3. Filesystem, ACL và file creation

- [ ] Directory owner/GID/mode và mọi parent traverse permissions được xác minh.
- [ ] File owner/GID/mode được kiểm tra trên cả files cũ và mới.
- [ ] Setgid directory dùng đúng phạm vi; biết nó không tự ép group write file mới.
- [ ] Umask của ứng dụng/file creation mode được test.
- [ ] ACL/default ACL và mask được review nếu backend hỗ trợ.
- [ ] Reader-only group không được cấp write do error workaround.
- [ ] Writer group có đủ create/rename/delete permissions theo workflow.
- [ ] File path/traversal từ volume root tới target được xác minh.
- [ ] Không có world-writable/world-readable data không có căn cứ.
- [ ] Mount read-only cho consumer không cần write và không nhầm với immutable backend.

### 24.4. Kubernetes volumes và CSI

- [ ] PVC/PV/StorageClass/CSI driver/version và filesystem type được ghi.
- [ ] Volume `Filesystem` hay raw `Block` được phân biệt.
- [ ] Access modes RWO/RWOP/RWX/ROX được hiểu đúng semantics.
- [ ] CSI `fsGroupPolicy` được xác minh: `ReadWriteOnceWithFSType`, `File` hoặc `None`.
- [ ] CSI `VOLUME_MOUNT_GROUP` delegation được đánh giá nếu driver hỗ trợ.
- [ ] `fsGroupChangePolicy` chỉ dự kiến có hiệu lực ở volume/path phù hợp.
- [ ] `OnRootMismatch` không làm bỏ sót nested files sai quyền khi restore.
- [ ] Không assume Secret/ConfigMap/emptyDir/hostPath giống PVC CSI.
- [ ] NFS root_squash, export ACL, ID mapping và SMB mount options được kiểm tra.
- [ ] Host/node user namespaces, SELinux/AppArmor và storage permissions phù hợp.
- [ ] Không chỉnh CSIDriver/StorageClass cluster-wide để test một lỗi ứng dụng.

### 24.5. Shared writers và hiệu năng

- [ ] Data owner cho phép shared writers; ứng dụng có locking/transaction.
- [ ] RWX backend đảm bảo atomicity/coherency cần cho workload.
- [ ] Không scale database trên shared data directory khi vendor không hỗ trợ.
- [ ] Group ownership không bị Pod A/B luân phiên thay khi rollout.
- [ ] Inode count/metadata IOPS/startup latency baseline đã được đo nếu PVC lớn.
- [ ] Không chạy recursive chown/chmod trong init container mặc định.
- [ ] Có pilot/backup/rollback plan khi đổi `fsGroup` hoặc ACL trên volume lớn.
- [ ] Kiểm tra files cũ/mới, reader/writer allow/deny và data integrity.
- [ ] Alerts cho mount delays, access failures, inode/storage pressure hoạt động.

### 24.6. Docker/host đối chiếu

- [ ] Bind mount source được kiểm tra tuyệt đối, không phải path mơ hồ.
- [ ] Docker `user`/`group_add` và host UID/GID mapping được hiểu.
- [ ] Docker rootless/userns remapping được tính vào quyền bind mounts.
- [ ] Bind mount `read_only` khi consumer không cần write.
- [ ] Không mount host root, runtime socket hoặc storage admin paths không cần.
- [ ] Không assume Docker `group_add` tự sửa ownership host filesystem.
- [ ] Host/filesystem encryption, backup và access control được review riêng.

### 24.7. CI/CD, admission và kiểm chứng

- [ ] Helm/Kustomize rendered production manifests đã được scan.
- [ ] Pod-level và container-level securityContext paths đúng schema.
- [ ] GID allowlists gắn với data owner/tenant, không allow global tùy ý.
- [ ] Volume mounts/path/RO flags và PVC ownership được đối chiếu.
- [ ] Có rule chặn recursive permission fixes không có exception.
- [ ] Data-backed evidence từ storage/CSI owner bổ sung static YAML checks.
- [ ] Test trong sandbox có group membership và file metadata.
- [ ] Không in user-data/Secrets/credentials trong diagnostics.
- [ ] Exception có owner/approver/expiry và các điều kiện xem lại.
- [ ] Sau deploy có drift detection cho Pod GIDs/mounts/CSI behavior.

### 24.8. Backup/restore và phản ứng sự cố

- [ ] Backup/restore giữ đúng file owner/GID/mode/ACL theo yêu cầu.
- [ ] Snapshot/restore test trên volume cô lập đã kiểm tra permissions.
- [ ] Có runbook xử lý bulk chown sai, read-after-restore failures và data leaks.
- [ ] Có phân tách incident confidentiality/tampering với outage thông thường.
- [ ] Không dùng `chmod -R 777`/`chown -R` production để khắc phục vội.
- [ ] Data integrity/lock/transaction checks được thực hiện khi RWX multi-writer.
- [ ] Forensic evidence và access logs được bảo vệ, không copy data ra ngoài.
- [ ] Rollback plan cũng kiểm tra quyền của dữ liệu mới tạo sau migration.

### 24.9. Ma trận quyết định release

| Kết luận | Điều kiện | Hành động |
|---|---|---|
| **BLOCK** | Quyền shared GID làm lộ dữ liệu tenant, privileged/chmod777, hoặc migration chưa backup | Không deploy, sửa kiến trúc/quyền |
| **NEEDS_REVIEW** | Chưa biết CSI fsGroup semantics, NFS ACL, effective groups, hoặc old files | Giao owner và yêu cầu evidence |
| **CONDITIONAL_APPROVAL** | Có exception hẹp, risk accepted, time-limited và controls bù trừ | Monitor, review expiry và remediation |
| **PASS_CONFIG** | Manifest và static policy đạt | Kiểm tra CSI/backend/runtime |
| **PASS_RUNTIME** | Allow/deny, file old/new, mount behavior và startup đạt trên sandbox | Kiểm tra migration/backup/availability |
| **PASS_OPERATIONAL** | Consumers, backups, restore, performance và audit đạt | Release theo change control |

Một Pod `Running` hoặc PVC `Bound` **không** tương đương `PASS_RUNTIME`. Một kết quả `id -G` đúng cũng chưa chứng minh quyền file cũ/mới hoặc cô lập tenants đạt.

## 25. Câu hỏi thường gặp

**1. `fsGroup` là gì?**

Đó là group ID được khai báo tại Pod `securityContext`, có vai trò với process group membership và có thể ảnh hưởng ownership/permissions của một số mounted volumes tùy volume/CSI/kubelet semantics.

**2. `fsGroup` có giống `runAsGroup` không?**

Không. `runAsGroup` đặt primary GID của process; `fsGroup` là group liên quan truy cập volume và có thể kích hoạt xử lý ownership/mount group. Có thể cần cả hai nhưng chúng không thay nhau.

**3. Khi set `fsGroup: 24000`, tất cả file trên PVC có thành group 24000 không?**

Không bảo đảm. Phụ thuộc driver/volume support, delegation, `fsGroupPolicy`, `fsGroupChangePolicy`, backend permissions và trạng thái file cũ.

**4. Có cần `fsGroup` cho mọi Pod không?**

Không. Pod không có writable volume hoặc storage đã provision đúng access model có thể không cần. Group dư thừa còn tạo rủi ro nếu numeric GID trùng trust domain khác.

**5. Tại sao Pod non-root vẫn Permission denied trên PVC?**

UID/GID process có thể không khớp owner/group của directory/file hoặc thiếu group write/traverse, ACL/LSM/mount/backend từ chối. Non-root không tự sửa volume ownership.

**6. `fsGroup` có thay được `chmod 777` không?**

Không nên diễn đạt như thế. fsGroup có thể hỗ trợ quyền nhóm tối thiểu trên volumes tương thích, còn chmod 777 mở quá rộng. Chọn owner/GID/mode/ACL có căn cứ và test thực.

**7. `fsGroupChangePolicy: Always` có đảm bảo mọi file được sửa quyền không?**

Không trên mọi volume/CSI backend. Nó điều khiển path kubelet ownership handling khi được hỗ trợ; delegation/`fsGroupPolicy None`/remote server có thể làm khác.

**8. `OnRootMismatch` có ý nghĩa gì?**

Kubelet chỉ đi sâu xử lý khi root của volume không khớp điều kiện ownership/permissions trong nhánh được hỗ trợ. Nó có thể giúp giảm startup time nhưng có thể bỏ qua file con sai quyền nếu root đã đúng.

**9. `OnRootMismatch` có giúp NFS/CSI delegation không?**

Không tự động. Khi CSI driver xử lý group tại mount-time hoặc backend NFS/SMB quyết định quyền, flag này có thể không kiểm soát hoạt động đó.

**10. `CSIDriver.spec.fsGroupPolicy` nằm ở đâu?**

Trong tài nguyên cluster-scoped `CSIDriver`, không phải field đặt trực tiếp trên PVC/Pod. Các giá trị phổ biến là `ReadWriteOnceWithFSType`, `File` và `None`.

**11. `VOLUME_MOUNT_GROUP` là gì?**

CSI node service capability cho phép CSI driver tự xử lý mount group theo fsGroup. Khi delegation áp dụng, kubelet không thực hiện recursive ownership change như trước; cần kiểm tra driver support/version.

**12. Vì sao chown đệ quy làm Pod khởi động lâu?**

Cây file lớn có rất nhiều inodes/metadata operations; filesystem hoặc NFS phải cập nhật/kiểm tra chúng, gây IO/latency. Dùng pre-provisioned owner, migration một lần hoặc policy phù hợp.

**13. Có nên thêm init container root để `chown -R` mỗi startup không?**

Không làm mặc định. Có thể ảnh hưởng nhiều Pods/shared datasets, gây privilege, downtime, NFS root-squash failure và permission churn. Nếu cần migration, tách thành change riêng có backup và rollback.

**14. Vì sao setgid directory không đủ giúp hai writers cùng ghi?**

Setgid thường cho file mới kế thừa directory GID, nhưng file mode phụ thuộc app/umask/ACL. File mode 0644 không group writable dù GID đúng.

**15. Umask 0007 có luôn tạo files 0660 không?**

Nếu ứng dụng request mode mặc định 0666 và không có ACL/chmod override, thường ra 0660. Nếu app request 0600 hoặc filesystem có semantics khác, umask không tự tăng quyền.

**16. Có thể dùng default ACL thay fsGroup không?**

Trong một số hệ thống có thể. ACL giúp nhiều nhóm có quyền khác nhau; nhưng cần backend support, mask/default inheritance và migration plan. Không coi ACL là công tắc universal.

**17. Vì sao UID/GID trong image chỉ là số?**

Filesystem lưu numeric owners/groups; tên `app` có thể map GID khác nhau giữa images. NFS/SMB/idmapping và user namespace cũng có thể đổi ánh xạ.

**18. NFS `root_squash` có ảnh hưởng gì?**

NFS server có thể ánh xạ client root sang identity không đặc quyền, khiến `chown` từ root container bị từ chối. Cần server ACL/GID policy, không nên tắt root_squash để né lỗi.

**19. `fsGroup` có áp cho SMB share không?**

Kết quả phụ thuộc CSI/SMB driver, mount options, UID/GID/SID mapping và server ACL. Không suy từ behavior trên ext4/NFS.

**20. `ReadWriteOnce` có giới hạn một Pod không?**

Không tuyệt đối. RWO chủ yếu là access mode theo node/backend; có thể có nhiều Pods trên cùng node. Xem `ReadWriteOncePod` nếu cần single-Pod mount và driver hỗ trợ.

**21. `ReadWriteMany` có nghĩa data safe khi nhiều writers không?**

Không. Nó cho phép nhiều nodes mount RW theo backend support; app vẫn cần locking/transactions/atomicity và kiểm tra storage coherency.

**22. `ReadWriteOncePod` có thay permissions/ACL không?**

Không. RWOP nhằm giới hạn Pod mount RW theo support, còn các containers/process trong Pod và storage admins vẫn có quyền tùy cấu hình.

**23. `volumeMounts.readOnly: true` có làm dữ liệu bất biến không?**

Không. Nó chặn writes qua mount đó, nhưng writer khác hoặc admin backend vẫn có thể thay data. Nếu cần immutability, xem snapshot, versioning và retention.

**24. Có thể dùng một `fsGroup` cho nhiều tenants không?**

Chỉ nếu họ thực sự thuộc cùng trust domain và group permissions đã được review. Nếu cần cô lập, nên tách volumes/ACL/identity, không gộp GID.

**25. `subPath` có tự cô lập dữ liệu không?**

Không. Nó chọn một subpath để mount nhưng không tự tạo ACL hay chặn alternate mounts; phải bảo vệ resource access và filesystem permissions.

**26. Tại sao `id -G` có GID không nằm trong Pod YAML?**

Trong những cấu hình hỗ trợ merge, nhóm có thể xuất phát từ `/etc/group` của image. `supplementalGroupsPolicy: Strict` có thể giúp kiểm soát trên phiên bản/node hỗ trợ; kiểm tra runtime thực.

**27. Có thể đặt `fsGroup` ở container `securityContext` không?**

Không theo schema Kubernetes Pod: `fsGroup` là field Pod-level `spec.securityContext.fsGroup`. Container-level `runAsUser`/`runAsGroup` có thể override phần process identity.

**28. `fsGroup` có ảnh hưởng Kubernetes RBAC không?**

Không. Kubernetes ServiceAccount/RBAC là authorization API; `fsGroup` là group identity/volume permission ở Linux/runtime.

**29. `fsGroup` có mã hóa dữ liệu PVC không?**

Không. Encryption at rest do storage/filesystem/KMS/app layer; fsGroup chỉ liên quan quyền truy cập dữ liệu khi đã mount.

**30. Vì sao có group đúng nhưng vẫn không đọc được file?**

Có thể thiếu bits `r/x` trên file/parent directory, ACL mask, read-only/deny mount policy, LSM hoặc backend permissions. Kiểm tra full path và actual process identity.

**31. Có thể dùng `chmod -R 777` để sửa ngay lỗi permissions không?**

Không nên. Nó mở quyền read/write/execute không kiểm soát, có thể lộ dữ liệu tenant khác và phá integrity. Hãy sửa ownership/GID/ACL tối thiểu qua quy trình có owner và test.

**32. Permission denied sau restore nên xử lý thế nào?**

Kiểm tra UID/GID/mode/ACL được backup/restore giữ hay không, CSI mapping, parent paths và app identity; thử recovery trên bản sao rồi migrate permission theo scope với rollback.

**33. File mới có group khác dù `fsGroup` đã đặt — vì sao?**

Kiểm tra setgid directory, app primary GID, umask, filesystem inheritance, CIFS/NFS mount mapping và CSI handling. `fsGroup` không tự ép mọi new file group/mode trên mọi backend.

**34. Làm sao kiểm tra fsGroup mà không đọc dữ liệu nhạy cảm?**

Dùng field-targeted `kubectl get ... -o jsonpath`, `id` trong Pod sandbox và `stat`/`getfacl` trên file giả. Không `cat` database/Secret hoặc dump full manifests chứa credentials.

**35. Pod Running và PVC Bound có chứng minh fsGroup hoạt động không?**

Không. Cần process group evidence, backend support và file access tests (cũ/mới, writer/reader, RO/RW), cùng CSI logs/performance phù hợp.

**36. Cách tốt nhất để chọn group cho shared volume là gì?**

Định nghĩa data owner, trust boundary, consumer matrix, stable numeric GIDs/ACL, storage backend semantics, umask/setgid và lifecycle/backup trước; sau đó chọn `fsGroup` hoặc giải pháp ACL/provisioning phù hợp, kiểm thử trên sandbox.

## 26. Tài liệu tham khảo và hướng học tiếp

Những tài liệu dưới đây hỗ trợ đối chiếu theo **Kubernetes version**, Linux kernel, CSI driver, filesystem/NFS/SMB backend và runtime. Cần xem release notes của cluster/storage cụ thể trước khi áp một field. Tài liệu này không tuyên bố mọi nền tảng có hỗ trợ giống nhau.

### 26.1. Kubernetes Pod SecurityContext và quyền volume

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, `fsGroupChangePolicy`, `supplementalGroupsPolicy`, volume permissions và CSI delegation.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): kiểm soát đặc quyền trong Pod; không thay fsGroup/backend ACL.
- [Kubernetes — Managing Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính Kubernetes API khác với process UID/GID.
- [Kubernetes — Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/): API resources/fields và schema validation.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission và policies.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation theo Kubernetes version.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): ai có quyền tạo Pod/PVC, không phải filesystem ACL.

### 26.2. Kubernetes PV, PVC, CSI và shared storage

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): access modes RWO/RWOP/RWX/ROX, PV/PVC lifecycle và volumeMode.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioner, parameters và reclaim policy.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, hostPath, Secret, ConfigMap, projected và CSI-related volumes.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/): CSI driver capabilities, node publishing và mount semantics.
- [Kubernetes — CSIDriver API](https://kubernetes.io/docs/reference/kubernetes-api/config-and-storage-resources/csi-driver-v1/): `spec.fsGroupPolicy` và driver metadata.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): backup/clone considerations.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stateful storage và update strategy.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod templates/rollout.

### 26.3. Linux, ACL, NFS và Docker

- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): quyền mode và chmod.
- [Linux man-pages — stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html): inode metadata, UID/GID/mode.
- [Linux man-pages — umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html): ảnh hưởng khi tạo file.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): process UID/GID và supplementary groups.
- [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): ACL, effective masks và inheritance.
- [Linux man-pages — exports(5)](https://man7.org/linux/man-pages/man5/exports.5.html): NFS export, root_squash và quyền server.
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths và read-only mounts.
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/): named volumes/volume drivers.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): `user`, `group_add`, `volumes`, `read_only` và `security_opt`.
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): quyền engine và user namespaces.

### 26.4. Bảo mật và policy-as-code

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container/host/storage/runtime threat model.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): security configuration review.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): runtime isolation, volume/security reviews.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): container privilege và host access.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code và evaluation.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy enforcement.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): admission policy, constraints và exceptions.

### 26.5. Ghi nhớ các khác biệt quan trọng

| Nhầm lẫn thường gặp | Cách hiểu đúng |
|---|---|
| `fsGroup` = primary GID | `runAsGroup` là primary GID, fsGroup bổ sung nhóm dùng cho volume |
| `fsGroup` luôn chown mọi PVC | Tùy volume, CSI policy/delegation, mount backend và change policy |
| `OnRootMismatch` sửa mọi file sai | Root đúng có thể khiến nested files chưa sửa |
| `fsGroupPolicy None` = không được vào volume | Chỉ nói kubelet không xử lý ownership; backend/ACL vẫn quyết định access |
| `RWO` = một Pod | RWO thường theo node; RWOP mới nhắm single Pod khi supported |
| `RWX` = an toàn multi-writer | Cần application locking/transactions/consistency |
| Setgid dir = mọi file 0660 | File mode còn do app/umask/default ACL |
| Non-root = đọc volume an toàn | UID/GID/ACL/mount paths vẫn có thể cho quyền quá rộng |
| Read-only mount = immutable data | Writer khác vẫn có thể thay dữ liệu |
| Một GID chung = tách tenants | GID chung là shared trust domain, không phải isolation |
| `supplementalGroups` là toàn bộ group list | Image group merging có thể thêm GIDs tùy version/policy |
| Running/Bound = security PASS | Cần file/mount/backend tests và data owner review |

## Tổng kết

**`fsGroup` là công cụ quan trọng để giúp Pod không root truy cập volume theo quyền nhóm, nhưng cũng có thể trở thành nguyên nhân của lộ dữ liệu, mất quyền truy cập hoặc chậm startup.** Process UID/GID/supplementary groups chỉ là một phần câu chuyện: quyền đọc/ghi thực phụ thuộc filesystem owner/mode/ACL, parent directories, setgid/umask, mount read-only, LSM, user namespaces và CSI/storage backend.

**Đối với PVC dùng chung**, phải xác định rõ readers/writers, stable numeric GID, ứng dụng có hỗ trợ concurrent writes hay không và cách bảo vệ các tenants. `ReadWriteMany` không thay locking, `ReadWriteOnce` không đảm bảo một Pod duy nhất, `fsGroupChangePolicy: OnRootMismatch` có thể bỏ qua nested files sai quyền, còn CSI delegation hoặc NFS/SMB có thể khiến ownership behavior khác local filesystem.

Quy trình DevSecOps phù hợp là **kiểm kê volume/consumer và data owner → thiết kế UID/GID/ACL tối thiểu → xác minh CSI semantics → kiểm tra file cũ/mới trên sandbox → đánh giá performance và backup/restore → CI/admission policy → rollout có rollback → audit/drift detection**. Không chữa `Permission denied` bằng cách mở `0777`, bật privileged hay chạy `chown -R` trên production share chưa được duyệt. Kết luận an toàn phải dựa trên **quyền thực tế, giới hạn chia sẻ dữ liệu và khả năng khôi phục**, không chỉ một field trong YAML.

