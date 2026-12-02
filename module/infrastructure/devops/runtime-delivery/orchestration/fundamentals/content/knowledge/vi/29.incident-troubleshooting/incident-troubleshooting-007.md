# Không gắn được volume do quyền, vị trí dữ liệu hoặc giới hạn truy cập

## Hiểu đúng lỗi volume trong Kubernetes

Khi Pod không khởi động vì volume, thông báo thường xuất hiện dưới dạng `FailedMount`, `FailedAttachVolume`, `Multi-Attach error`, `MountVolume.SetUp failed`, `permission denied` hoặc Pod ở trạng thái `Pending`/`ContainerCreating`. Những lỗi này có thể trông giống nhau ở giao diện Pod nhưng phát sinh ở các lớp khác nhau: PVC chưa bind được với PV, scheduler không tìm được node phù hợp, CSI không attach được thiết bị, node không mount được filesystem, hoặc tiến trình trong container không có quyền đọc/ghi đường dẫn đã mount.

Một volume chỉ được sử dụng thành công khi nhiều điều kiện cùng đúng:

1. PVC được bind với PV phù hợp hoặc provisioner tạo được volume mới.
2. Pod được scheduler đặt lên node tương thích với topology và chính sách truy cập của volume.
3. CSI controller và cloud/storage backend cấp quyền attach nếu loại volume cần attach.
4. CSI node plugin hoặc node subsystem mount volume vào node và Pod.
5. Filesystem, mount options, ownership, mode, ACL và security context cho phép container truy cập.
6. Ứng dụng dùng đúng mount path, không bị cấu hình `readOnly` hoặc `subPath` sai.

Do đó, cần xác định lỗi xảy ra ở giai đoạn nào trước khi thay đổi quyền, xóa PVC hay can thiệp trực tiếp vào storage backend. Một lỗi `permission denied` trong container thường khác hoàn toàn lỗi `Forbidden` khi CSI gọi API cloud; lỗi topology cũng không được giải quyết bằng cách tăng quyền filesystem.

## Phân biệt các giai đoạn PVC, schedule, attach và mount

| Giai đoạn | Thành phần chính | Trạng thái/lỗi thường thấy | Câu hỏi chẩn đoán |
|---|---|---|---|
| Provision/bind | PVC, PV, StorageClass, external provisioner | PVC `Pending`, `ProvisioningFailed`, `FailedBinding` | Có StorageClass phù hợp? quota và provisioner có hoạt động? |
| Scheduling | kube-scheduler, PV node affinity, topology, Pod constraints | Pod `Pending`, `FailedScheduling` | Có node trong zone/region phù hợp? Pod có đủ resource và toleration? |
| Attach/detach | CSI controller, VolumeAttachment, cloud API | `FailedAttachVolume`, `Multi-Attach` | Driver có quyền attach? Volume còn gắn node khác? Giới hạn attach đã đạt? |
| Stage/publish mount | CSI node plugin, kubelet, kernel, filesystem | `FailedMount`, `MountVolume.SetUp failed` | Node plugin, device, filesystem và mount options có hợp lệ? |
| Filesystem access | UID/GID, mode, ACL, fsGroup, SELinux | Container log có `permission denied` | Tiến trình chạy UID/GID nào? Thư mục và file thuộc owner nào? |
| Application path | Container mountPath, subPath, readOnly | App báo không thấy file hoặc không ghi được | Volume có được mount đúng path và đúng chế độ không? |

Pod `Pending` không nhất thiết là lỗi storage; scheduler có thể chưa tìm được node. Pod `ContainerCreating` cùng event `FailedMount` thường chỉ ra bước mount. Pod `Running` nhưng ứng dụng báo không ghi được thường cần kiểm tra quyền filesystem hoặc cấu hình ứng dụng bên trong container.

## Quy trình triage nhanh

Bắt đầu từ object trong namespace của Pod, sau đó đi theo quan hệ PVC → PV → StorageClass → VolumeAttachment → CSI driver/node. Dùng đúng namespace và context để tránh kiểm tra nhầm cluster.

```bash
# Xác nhận cluster và namespace
kubectl config current-context
kubectl get pod <pod-name> -n <namespace> -o wide

# Xem trạng thái, event và volume được khai báo trong Pod
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml

# Kiểm tra PVC/PV/StorageClass
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass

# Kiểm tra sự kiện gần nhất
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
```

Ghi lại chính xác event đầu tiên, thời điểm phát sinh, node được chọn và tên PVC/PV. Event mới nhất có thể chỉ là hậu quả của một lỗi trước đó; đọc cả chuỗi event trong `describe pod` và `describe pvc` để tìm điểm bắt đầu.

### Cây quyết định theo trạng thái

```mermaid
flowchart TD
    A[Pod không khởi động hoặc không truy cập được volume] --> B{PVC đã Bound?}
    B -->|Không| C[Kiểm tra StorageClass, provisioner, quota và claim binding]
    B -->|Có| D{Pod đã được schedule lên node?}
    D -->|Không| E[Kiểm tra topology, node affinity, taint, resource và access mode]
    D -->|Có| F{Attach thành công?}
    F -->|Không| G[Kiểm tra VolumeAttachment, CSI controller, IAM/KMS và giới hạn attach]
    F -->|Có hoặc không cần attach| H{Mount thành công?}
    H -->|Không| I[Kiểm tra CSI node plugin, filesystem, mount option và node log]
    H -->|Có| J{Container truy cập được?}
    J -->|Không| K[Kiểm tra UID/GID, fsGroup, mode, ACL, SELinux và readOnly]
    J -->|Có| L[Kiểm tra ứng dụng, mountPath, subPath và dữ liệu]
```

## PVC chưa bind: kiểm tra provision và claim

PVC mô tả nhu cầu storage; PV đại diện tài nguyên lưu trữ được cấp phát. Với dynamic provisioning, StorageClass chọn CSI provisioner và các tham số tạo volume. Nếu PVC vẫn `Pending`, chưa nên điều tra quyền ghi trong container vì volume có thể chưa tồn tại hoặc chưa được bind.

Kiểm tra:

- PVC và Pod có cùng namespace không? PVC là namespaced, PV là cluster-scoped.
- `storageClassName` có đúng tên StorageClass không? `storageClassName: ""` có nghĩa không dùng default class.
- StorageClass có provisioner đang hoạt động và parameters hợp lệ không?
- Requested capacity có nằm trong giới hạn backend, quota hoặc pool không?
- Access mode và volume mode có được provisioner hỗ trợ không?
- PVC có selector hoặc `volumeName` ràng buộc đến PV không phù hợp không?
- Với static provisioning, PV có `claimRef` đang giữ bởi claim khác không?
- Với `WaitForFirstConsumer`, đã có Pod đủ điều kiện để scheduler chọn topology rồi mới provision chưa?

```bash
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get storageclass <class-name> -o yaml
kubectl get pv <pv-name> -o yaml
```

### WaitForFirstConsumer và topology-aware provisioning

StorageClass có `volumeBindingMode: WaitForFirstConsumer` trì hoãn việc bind/provision cho đến khi có Pod consumer. Cơ chế này giúp chọn zone phù hợp với Pod constraints. PVC có thể ở `Pending` trong lúc chưa có Pod phù hợp; đây không nhất thiết là lỗi.

Nếu Pod có `nodeSelector`, node affinity hoặc topology spread chỉ cho phép một zone nhưng storage backend không có capacity ở zone đó, scheduler/provisioner có thể không tìm được tổ hợp hợp lệ. Kiểm tra event của cả Pod và PVC, node labels, topology key và vùng mà StorageClass cho phép.

Không đổi StorageClass hoặc xóa PVC chỉ để làm trạng thái `Pending` biến mất. Trước tiên xác định dữ liệu đã được provision hay chưa và liệu PVC có phải claim quan trọng đang được workload sử dụng.

## Pod không được schedule vì vị trí dữ liệu

Một số loại volume gắn với một zone, node hoặc thiết bị cụ thể. PV có thể chứa `nodeAffinity` để scheduler chỉ đặt Pod lên node phù hợp. Local PersistentVolume thường gắn với node cụ thể; block volume của cloud thường giới hạn theo zone. Khi workload di chuyển sang node khác, volume có thể không đi theo được.

Kiểm tra node và PV:

```bash
kubectl get pod <pod-name> -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pv <pv-name> -o yaml
kubectl get nodes --show-labels
```

Đọc `spec.nodeAffinity` của PV và so sánh với label node, thường là `topology.kubernetes.io/zone` hoặc `kubernetes.io/hostname`. Đồng thời kiểm tra:

- Pod `nodeSelector`, `nodeAffinity`, `podAffinity` và `podAntiAffinity`.
- Taint của node và toleration của Pod.
- Resource requests, extended resources và capacity còn lại.
- StorageClass `allowedTopologies`.
- Zone/region mà backend volume thực sự tồn tại.
- Topology của snapshot/backup khi tạo volume phục hồi.

Nếu PV thuộc zone A nhưng Pod chỉ được phép chạy ở zone B, tăng replica hoặc sửa UID/GID không giải quyết được vấn đề. Cần điều chỉnh placement theo kiến trúc được hỗ trợ, tạo bản sao dữ liệu ở topology đích hoặc dùng storage cung cấp khả năng multi-zone phù hợp.

### Local PersistentVolume

Local PV sử dụng thiết bị hoặc thư mục trên một node. `nodeAffinity` là một phần quan trọng của PV và dữ liệu không tự chuyển sang node khác khi Pod reschedule. Khi node mất, Pod có thể không chạy được cho đến khi node hoặc dữ liệu được phục hồi.

Với local PV, kiểm tra node gốc, disk health, filesystem mount và quy trình backup/replication của ứng dụng. Không xóa PV hoặc thư mục local để buộc scheduler chọn node khác; hành động đó có thể làm mất dữ liệu duy nhất.

## Attach thất bại: CSI controller, quyền cloud và giới hạn truy cập

Với block storage cần attach, CSI controller gọi API của cloud hoặc storage array để gắn volume vào node. Lỗi ở giai đoạn này có thể do credential, IAM policy, KMS key, quota, trạng thái volume hoặc giới hạn số thiết bị trên node.

Kiểm tra object VolumeAttachment:

```bash
kubectl get volumeattachments
kubectl describe volumeattachment <attachment-name>
kubectl get csidrivers
kubectl get csinodes
```

Đọc `status.attached`, `spec.nodeName`, `spec.source.persistentVolumeName` và event/message nếu có. `VolumeAttachment` thường liên kết một PV với node; lỗi attach cần được đối chiếu với log của CSI controller và event từ cloud provider.

### Quyền IAM hoặc service identity

CSI controller và node plugin có thể dùng các danh tính khác nhau. Tùy driver, thao tác provision/attach/detach có thể cần quyền của controller, còn thao tác mount/device discovery cần node plugin và quyền hệ điều hành. Kiểm tra đúng principal được driver sử dụng, không mặc định rằng service account của ứng dụng là principal gọi API storage.

Các câu hỏi cần trả lời:

- Controller đang dùng workload identity, instance role, managed identity hay credential được cấp riêng?
- Principal có quyền tìm volume, attach/detach, tạo snapshot hoặc truy cập storage resource tương ứng không?
- Policy có giới hạn theo project/account, region, zone, tag hoặc resource ARN/ID không?
- Node identity có được phép thực hiện thao tác cần thiết không?
- Credential có hết hạn, sai audience, sai tenant hoặc không được mount vào CSI Pod không?
- Network từ CSI Pod đến API endpoint có bị proxy, firewall hoặc private endpoint chặn không?

Thông báo `AccessDenied`, `Forbidden`, `Unauthorized` hoặc lỗi tương tự trong CSI controller log thường chỉ ra vấn đề identity/policy. Cấp quyền rộng kiểu administrator để thử nhanh có thể che mất policy thiếu chính xác và tạo rủi ro bảo mật. Nên cấp đúng quyền tối thiểu theo tài liệu của driver, xác minh bằng principal thực tế và ghi lại policy change.

### KMS và khóa mã hóa

Volume mã hóa có thể attach thất bại nếu principal không được phép dùng key, key bị disabled, grant bị thu hồi hoặc key nằm ở region khác. Kiểm tra key ID, key state, region, key policy, grant và danh tính thực hiện attach/decrypt theo hướng dẫn backend.

Không tạo volume mới không mã hóa để né lỗi KMS nếu dữ liệu yêu cầu mã hóa. Cần khôi phục quyền truy cập key hoặc dùng quy trình re-encrypt/migrate được hỗ trợ.

### Quota và giới hạn attach

Cloud provider hoặc storage backend có thể giới hạn số volume attach trên mỗi node/instance, số volume theo account, IOPS, throughput hoặc dung lượng. Scheduler có thể biết một số giới hạn qua CSI node allocatable, nhưng quota backend hoặc trạng thái chưa đồng bộ vẫn có thể làm attach thất bại.

Kiểm tra:

- Số volume đang attach vào node và loại instance/VM.
- Giới hạn attach theo loại volume, instance family và zone.
- Số `VolumeAttachment` còn treo hoặc attachment cũ chưa detach.
- Quota account/project và capacity của storage pool.
- CSI node plugin có báo allocatable volume count chính xác không.
- Node có đang giữ volume từ workload đã kết thúc nhưng backend chưa giải phóng không.

Thông báo `Too many volumes attached`, `LimitExceeded` hoặc `ResourceExhausted` cần được xử lý ở lớp quota/placement. Có thể cần chọn node khác, mở rộng quota hoặc thay đổi node pool; không xóa VolumeAttachment thủ công để giải phóng chỗ khi chưa xác minh trạng thái backend.

### Multi-Attach và access mode

Lỗi `Multi-Attach` thường xuất hiện khi một volume chỉ hỗ trợ attach theo một node nhưng vẫn được xem là đang gắn vào node cũ trong lúc Pod mới được đặt ở node khác. Nguyên nhân có thể là node cũ mất kết nối, detach chậm, Pod cũ chưa kết thúc hoặc volume access mode không cho phép kiểu chia sẻ mong muốn.

Phân biệt các access mode:

| Access mode | Ý nghĩa chính | Lưu ý |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount read-write bởi một node | Không đồng nghĩa chỉ một Pod; nhiều Pod trên cùng node có thể dùng volume nếu driver và ứng dụng cho phép |
| `ReadOnlyMany` (ROX) | Nhiều node có thể mount chỉ đọc | Backend và CSI driver phải hỗ trợ semantics này |
| `ReadWriteMany` (RWX) | Nhiều node có thể mount read-write | Cần filesystem/backend hỗ trợ đồng thời và ứng dụng xử lý concurrency |
| `ReadWriteOncePod` (RWOP) | Một Pod trong cluster được mount volume read-write | Cần CSI support phù hợp; có giới hạn phiên bản và driver |

Access mode chủ yếu là điều kiện matching/binding và mount semantics mà Kubernetes/driver công bố; nó không thay thế quyền filesystem, ACL hoặc cơ chế khóa dữ liệu. RWO không phải cơ chế đảm bảo ứng dụng không có hai writer trong mọi tình huống network partition.

Nếu volume còn attached vào node cũ, kiểm tra node condition, Pod cũ, VolumeAttachment, CSI controller logs và trạng thái backend. Chỉ dùng detach/force-detach theo quy trình của nhà cung cấp sau khi xác minh node/process cũ không còn ghi dữ liệu và có biện pháp fencing. Force detach sai thời điểm có thể gây corruption hoặc split-brain.

## Mount thất bại trên node: CSI node plugin và filesystem

Khi attach thành công nhưng Pod vẫn có `FailedMount`, điều tra trên node được chọn và CSI node plugin. Một số nguyên nhân thường gặp:

- CSI node DaemonSet không chạy trên node, crash hoặc chưa đăng ký driver với kubelet.
- Socket CSI, node ID, topology hoặc plugin registration không hợp lệ.
- Device chưa xuất hiện, filesystem không nhận diện hoặc volume đang ở trạng thái bận.
- Filesystem type hoặc mount option không được kernel/driver hỗ trợ.
- Node thiếu package/helper cần thiết hoặc kernel module phù hợp.
- Filesystem lỗi, journal recovery kéo dài hoặc volume chưa được detach sạch.
- SELinux hoặc chính sách bảo mật trên node chặn thao tác mount.

Kiểm tra CSI components:

```bash
kubectl get pods -A -o wide | grep -i csi
kubectl get daemonsets -A
kubectl get csidrivers
kubectl get csinodes -o yaml
```

Tên namespace và label của CSI tùy driver. Dùng `kubectl describe pod` để xác định CSI node Pod trên đúng node, sau đó xem logs của container node plugin và registrar. Nếu cần log kubelet hoặc kernel, dùng công cụ quản trị node theo chính sách của nền tảng.

### Filesystem type và mount options

PV hoặc StorageClass có thể chỉ định filesystem type hoặc mount options. Nếu node không hỗ trợ filesystem đó hoặc option không hợp lệ, mount sẽ thất bại. Xác minh tài liệu driver, OS image và kernel. Không thêm tùy chọn `nobarrier`, `discard`, `noatime` hoặc các option khác chỉ vì tìm thấy trong một ví dụ; chúng có thể thay đổi hiệu năng hoặc semantics durability.

Với filesystem đã có dữ liệu, không format lại volume để xử lý lỗi mount. Trước khi chạy filesystem repair, cần snapshot/backup phù hợp và tuân thủ runbook của storage vendor vì thao tác sửa filesystem có thể thay đổi dữ liệu.

## Mount thành công nhưng container bị Permission denied

Nếu Pod đã `Running` nhưng ứng dụng không đọc/ghi được thư mục, kiểm tra UID/GID của tiến trình, owner/mode của file và thư mục, ACL, `fsGroup`, SELinux label và cấu hình mount. Đừng nhầm lỗi quyền trong container với IAM permission của cloud storage.

### Kiểm tra UID/GID và securityContext

Ví dụ Pod chạy bằng UID/GID không phải root và dùng `fsGroup`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-check
  namespace: staging
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: app
      image: example.invalid/app:1.0
      command: ["sh", "-c", "id && ls -ldn /data && touch /data/write-check && sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: app-data
```

Image và claim trong ví dụ là placeholder; thay bằng image/claim được phê duyệt trong môi trường test. Kiểm tra UID/GID thực tế của tiến trình bằng `id`, và owner/mode numeric bằng `ls -ln` hoặc `stat`. Đừng suy luận quyền chỉ từ username hiển thị vì image có thể dùng user database khác.

`fsGroup` có thể khiến volume được mount với group ownership phù hợp hoặc kubelet/CSI áp dụng thay đổi quyền, tùy loại volume và driver. Không phải mọi filesystem/CSI driver đều hỗ trợ cùng cách xử lý. CSI driver có thể khai báo `fsGroupPolicy` và thực hiện mount group handling; với một số driver, việc đổi ownership đệ quy do driver hoặc kubelet quản lý.

`fsGroupChangePolicy: OnRootMismatch` có thể giảm chi phí đổi quyền đệ quy khi root directory đã có group phù hợp. Trường này không tự sửa mọi file con nếu root directory đã khớp nhưng các file bên dưới có ownership khác. Xác minh semantics của volume type và CSI driver trước khi áp dụng.

### Owner, mode và ACL

Linux quyết định quyền truy cập bằng owner UID, group GID, mode bits và ACL. Ví dụ thư mục `0700` chỉ owner mới truy cập được; `0770` cho owner và group; file có thể không có quyền ghi dù thư mục cha cho phép tạo file nếu ứng dụng cần sửa file hiện có.

Kiểm tra đường dẫn từ gốc mount đến file đích, vì một thư mục cha không có quyền execute (`x`) có thể chặn truy cập dù file cuối có mode phù hợp. Dùng `namei -l` nếu có, hoặc kiểm tra từng thành phần đường dẫn. Với ACL, dùng `getfacl` và kiểm tra mask/effective permissions.

Không dùng `chmod -R 777` như cách sửa mặc định. Nó làm mọi user có thể đọc/ghi và có thể vi phạm yêu cầu bảo mật. Xác định UID/GID cần thiết rồi điều chỉnh owner, group hoặc ACL theo least privilege và runbook của ứng dụng.

### NFS, root_squash và identity mapping

Với NFS, client root có thể bị ánh xạ thành anonymous user bởi `root_squash`; vì vậy tiến trình chạy root trong container vẫn có thể không `chown` hoặc ghi được thư mục export. UID/GID số giữa container và NFS server cần khớp hoặc được ánh xạ theo cấu hình. Kiểm tra export options, ACL trên server, NFSv4 idmapping và quyền thư mục gốc.

Không tắt `root_squash` chỉ để làm cho container ghi được. Ưu tiên tạo ownership/group phù hợp trên server, dùng UID/GID nhất quán hoặc ACL giới hạn theo workload. Thay đổi export cần được thực hiện qua quy trình quản trị storage.

### SELinux và các chính sách bảo mật node

Trên node bật SELinux, file label hoặc mount context không phù hợp có thể chặn container truy cập dù UID/GID và mode đúng. Kiểm tra audit log/AVC, SELinux type và cách CSI/runtime gắn label cho volume. Không tắt SELinux toàn node để xử lý một Pod; sửa policy hoặc label theo hướng dẫn của distribution và CSI driver.

AppArmor/seccomp thường kiểm soát hành vi process hơn là owner của filesystem, nhưng policy có thể chặn syscall hoặc thao tác cần thiết. Kiểm tra Pod security profile, node policy và log khi lỗi không giải thích được bằng mode/ACL.

## Kiểm tra cấu hình mountPath, subPath và readOnly

Volume có thể được mount thành công nhưng ứng dụng vẫn nhìn thấy thư mục rỗng hoặc không thể ghi vì Pod spec:

- `mountPath` khác với đường dẫn ứng dụng sử dụng.
- `subPath` trỏ đến thư mục/file không tồn tại hoặc không đúng nội dung mong muốn.
- `readOnly: true` trong `volumeMounts` hoặc volume được mount read-only ở tầng backend.
- Một volume khác mount đè lên đường dẫn chứa dữ liệu image.
- Container dùng `readOnlyRootFilesystem: true` và ứng dụng đang ghi vào root filesystem thay vì volume.
- Init container thay đổi quyền hoặc tạo thư mục không giống container chính.
- Container chạy UID khác với UID được dùng khi chuẩn bị dữ liệu.

Kiểm tra Pod spec và cấu hình thực tế:

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl exec -n <namespace> <pod-name> -- id
kubectl exec -n <namespace> <pod-name> -- sh -c 'mount; ls -ldn /data; touch /data/check'
```

Lệnh `touch` chỉ dùng trên volume test hoặc đường dẫn được phép ghi; không chạy trên dữ liệu production khi chưa hiểu side effect. Với container tối giản không có shell, dùng ephemeral debug container theo chính sách cluster hoặc log của ứng dụng.

## CSI driver, sidecar và node plugin

CSI thường có controller plugin và node plugin. Controller xử lý các thao tác như create/delete volume, attach/detach và snapshot; node plugin xử lý stage/publish volume trên node. Các sidecar như external-provisioner, external-attacher, external-resizer và snapshotter có vai trò riêng.

Khi volume không hoạt động:

- Kiểm tra controller Deployment/StatefulSet có đủ replica và logs không.
- Kiểm tra node DaemonSet có Pod trên node chứa workload không.
- Kiểm tra CSI driver đã đăng ký trong `CSIDriver` và `CSINode`.
- Đối chiếu version driver, sidecar và Kubernetes theo compatibility matrix.
- Kiểm tra Secret được CSI driver tham chiếu có đúng namespace/name và quyền đọc không.
- Kiểm tra service account, RBAC và cloud identity của controller/node plugin.
- Kiểm tra endpoint backend, DNS, TLS certificate và network policy.

Ví dụ truy vấn Pod CSI theo namespace thực tế của driver:

```bash
kubectl get pods -n <csi-namespace> -o wide
kubectl get deployments,daemonsets -n <csi-namespace>
kubectl logs -n <csi-namespace> <controller-pod> -c <controller-container> --since=30m
kubectl logs -n <csi-namespace> <node-pod> -c <node-container> --since=30m
```

Tên container và namespace tùy vendor. Không sửa trực tiếp CSI deployment do managed service quản lý nếu provider không hỗ trợ; thu thập event/log và dùng cơ chế cấu hình được công bố.

## Giới hạn và semantics của access mode

Access mode của PVC/PV không phải là hệ thống phân quyền đầy đủ. Chúng mô tả cách volume có thể được mount theo node/Pod và điều kiện bind. Quyền đọc/ghi thật sự còn phụ thuộc filesystem, backend, ACL, UID/GID, mount option và ứng dụng.

Một số điểm dễ nhầm:

- RWO nói đến một node có thể mount read-write; không có nghĩa chỉ một Pod trên node đó.
- RWX chỉ hoạt động nếu backend/driver hỗ trợ multi-node read-write; ứng dụng vẫn phải xử lý concurrent writes và locking.
- ROX yêu cầu backend và driver hỗ trợ mount read-only từ nhiều node.
- RWOP giới hạn mount read-write ở một Pod và cần CSI support tương ứng.
- `volumeMode: Block` cung cấp block device thay vì filesystem; ứng dụng/container phải hiểu cách sử dụng raw block device.
- `readOnly: true` ở volumeMount là một lớp hạn chế khác với access mode của claim.

Không đổi RWO thành RWX trong YAML để chữa Multi-Attach nếu backend thực tế chỉ hỗ trợ attach một node. Access mode khai báo không biến block volume thành shared filesystem.

## Snapshot, restore và vị trí dữ liệu

Volume phục hồi từ snapshot có thể bị ràng buộc bởi region, zone, encryption key, StorageClass và topology của snapshot source. Nếu Pod chỉ chạy ở zone khác, volume mới có thể không attach được hoặc không provision được ở vùng đó.

Trước khi restore:

- Kiểm tra snapshot đã `ReadyToUse` và thuộc đúng source volume/namespace theo hệ thống quản lý.
- Xác minh snapshot class, CSI driver và StorageClass đích.
- Xác minh region/zone, encryption key và quyền truy cập key.
- Kiểm tra dung lượng và quota của volume mới.
- Xác định dữ liệu được restore có nhất quán ở cấp ứng dụng hay cần quiesce/database checkpoint.
- Giữ nguyên volume gốc cho đến khi bản phục hồi được xác minh và có quyết định chuyển đổi.

Snapshot thành công ở tầng storage không luôn đồng nghĩa database snapshot-consistent. Với database, cần dùng quy trình backup/restore của database hoặc cơ chế freeze/quiesce được hỗ trợ để đảm bảo tính nhất quán.

## Ma trận triệu chứng và nguyên nhân thường gặp

| Triệu chứng/event | Lớp có khả năng lỗi | Kiểm tra đầu tiên |
|---|---|---|
| PVC `Pending`, `ProvisioningFailed` | StorageClass/provisioner/quota | `describe pvc`, provisioner logs, backend quota |
| `FailedScheduling`, volume node affinity conflict | Topology/placement | PV nodeAffinity, node labels, allowedTopologies và Pod constraints |
| `FailedAttachVolume`, `AccessDenied` | CSI controller/IAM/KMS | VolumeAttachment, controller log, principal và key policy |
| `Multi-Attach error` | Volume còn attach ở node khác hoặc access mode | VolumeAttachment, node cũ, backend attachment state |
| `Too many volumes attached` | Node/backend attach limit | Số volume/node, CSINode allocatable, instance limit |
| `FailedMount`, filesystem type không hỗ trợ | CSI node/filesystem/kernel | Node plugin log, OS/kernel, fsType và mount options |
| Container log `Permission denied` | UID/GID/mode/ACL/SELinux | `id`, `stat`, `getfacl`, fsGroup và audit log |
| App thấy thư mục rỗng | mountPath/subPath/volume source | Pod volumeMount, init container và đường dẫn app |
| Chỉ đọc được, không ghi được | readOnly, backend mode, filesystem permission | `volumeMount.readOnly`, PV/StorageClass, owner/mode |
| Attach/detach treo lâu | CSI controller/backend/node unreachable | VolumeAttachment, node condition, controller events |

## Quy trình xử lý theo từng bước

1. **Xác định phạm vi:** lấy namespace, Pod, PVC, PV, node và thời điểm lỗi bắt đầu.
2. **Đọc event:** phân biệt `FailedScheduling`, `FailedAttachVolume`, `FailedMount` và lỗi permission trong container.
3. **Kiểm tra claim:** xác minh PVC Bound, StorageClass, access mode, volumeMode và capacity.
4. **Kiểm tra topology:** so sánh Pod constraints, node labels, PV nodeAffinity và volume zone.
5. **Kiểm tra attach:** đọc VolumeAttachment, CSI controller logs, IAM/KMS, quota và trạng thái volume backend.
6. **Kiểm tra mount:** xác minh CSI node plugin, driver registration, filesystem, kernel và mount options.
7. **Kiểm tra quyền container:** so sánh UID/GID với owner/mode/ACL, fsGroup, SELinux và readOnly.
8. **Kiểm tra ứng dụng:** xác nhận mountPath, subPath, init container và file path thực tế.
9. **Khôi phục có kiểm soát:** sửa đúng lớp, tránh xóa claim hoặc force detach khi chưa xác minh dữ liệu.
10. **Xác minh sau sửa:** Pod Ready, file đọc/ghi được theo quyền dự kiến, dữ liệu còn nguyên và workload tiếp tục hoạt động.

## Những thao tác cần tránh khi đang điều tra

- Không xóa PVC/PV để thử lại khi chưa biết reclaim policy và dữ liệu có cần giữ không.
- Không xóa `VolumeAttachment` thủ công để giải phóng Multi-Attach nếu backend vẫn gắn volume vào node cũ.
- Không force-detach volume khi process cũ có thể còn ghi dữ liệu.
- Không format hoặc chạy filesystem repair khi chưa có backup/snapshot và quy trình phù hợp.
- Không dùng `chmod -R 777` hoặc chạy mọi container bằng root như giải pháp lâu dài.
- Không cấp quyền IAM administrator hoặc tắt mã hóa để né lỗi access denied.
- Không đổi RWO sang RWX nếu backend không hỗ trợ shared access.
- Không tắt SELinux hoặc security policy toàn node để giải quyết một volume.
- Không coi Pod `Running` là bằng chứng dữ liệu đã mount đúng và có thể ghi.

## Ví dụ tình huống tổng hợp

Một StatefulSet database có PVC `ledger-data` được provision bằng StorageClass `fast-block`. Sau khi Pod được chuyển sang node khác, Pod ở `ContainerCreating` và event báo `Multi-Attach error`.

Trình tự điều tra:

1. `kubectl describe pod` xác nhận PVC đã được tham chiếu và Pod đã được schedule lên node mới.
2. `kubectl describe pvc` cho thấy claim vẫn Bound với PV cũ; không có lỗi provision.
3. `kubectl describe volumeattachment` cho thấy PV vẫn attached vào node trước.
4. Node cũ đang `NotReady`, nên chưa thể kết luận process cũ đã dừng.
5. Kiểm tra backend attachment và xác minh trạng thái process/database theo runbook. Không xóa VolumeAttachment hoặc force detach ngay.
6. Sau khi xác nhận node cũ đã được fencing và backend cho phép detach, thực hiện detach theo quy trình storage vendor.
7. CSI controller attach volume vào node mới; CSI node plugin mount filesystem.
8. Pod chuyển Ready; kiểm tra database recovery, quorum, file/data integrity và read/write test.

Một tình huống khác: Pod `Running`, volume mount đã hoàn tất nhưng ứng dụng báo `permission denied`. `kubectl describe pod` không còn `FailedMount`; log ứng dụng cho thấy process chạy UID `10001`, trong khi thư mục trên NFS thuộc UID `0`, GID `0`, mode `0700`. NFS export bật `root_squash`. Cách xử lý là xác định UID/GID hoặc ACL phù hợp trên NFS server và cấu hình `fsGroup`/securityContext theo hỗ trợ của driver. Chạy container root hoặc tắt `root_squash` không phải bước sửa mặc định.

## Checklist xác minh sau khi khôi phục

| Kiểm tra | Điều kiện hoàn tất |
|---|---|
| PVC/PV | Claim Bound đúng PV, capacity và volumeMode đúng |
| Placement | Pod chạy trên node phù hợp topology và policy |
| Attach | Backend và VolumeAttachment phản ánh đúng node đang sử dụng |
| Mount | CSI node plugin mount đúng filesystem/device và path |
| Permission | UID/GID, mode, ACL, fsGroup và SELinux cho phép đúng thao tác |
| Application | Ứng dụng thấy đúng dữ liệu và không ghi nhầm path |
| Integrity | Checksum, database consistency hoặc business invariant đạt |
| Availability | Pod Ready, Service endpoint cập nhật và SLI trở lại baseline |
| Security | Không còn quyền tạm thời quá rộng, policy bị tắt hoặc credential debug |
| Evidence | Lưu event, log, thay đổi, thời gian phục hồi và nguyên nhân gốc |

## Câu hỏi tự kiểm tra

- Vì sao cần phân biệt lỗi PVC bind, scheduling, attach, mount và filesystem permission?
- `WaitForFirstConsumer` ảnh hưởng thời điểm provision và chọn zone như thế nào?
- PV `nodeAffinity` có thể ngăn Pod chạy ở node nào?
- CSI controller và CSI node plugin đảm nhiệm những thao tác khác nhau nào?
- Khi nào IAM/KMS gây lỗi attach và principal nào cần được kiểm tra?
- `Multi-Attach` có thể xảy ra sau node partition vì lý do gì?
- RWO, RWX, ROX và RWOP khác nhau ra sao? Vì sao access mode không thay thế ACL?
- `fsGroup` và `fsGroupChangePolicy` có giới hạn gì phụ thuộc driver/filesystem?
- Vì sao NFS `root_squash` có thể khiến container chạy root vẫn không ghi được?
- Làm thế nào phân biệt mount read-only với filesystem permission denied?
- Vì sao không nên xóa VolumeAttachment hoặc force detach khi chưa xác minh node cũ?
- Những kiểm tra dữ liệu nào cần thực hiện sau khi volume mount trở lại?

Không gắn được volume do quyền, vị trí dữ liệu hoặc giới hạn truy cập cần được xử lý theo đúng lớp phát sinh lỗi. Theo dõi chuỗi PVC, scheduler, CSI attach, node mount và filesystem access giúp khoanh vùng nhanh mà không phá hủy dữ liệu. Khi xác minh topology, identity, quota, access mode, UID/GID và trạng thái backend trước khi thay đổi, đội vận hành có thể khôi phục workload an toàn và giữ nguyên tính toàn vẹn của persistent data.
