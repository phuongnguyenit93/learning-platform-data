# Mount path, subPath và quyền truy cập dữ liệu giữa container

> **Chương:** Volume tạm thời  
> **Phạm vi:** Kubernetes cung cấp volume ở cấp **Pod**, sau đó từng container quyết định gắn volume nào vào đường dẫn nào bằng `volumeMounts`. Với `emptyDir`, nhiều container trong cùng Pod có thể trao đổi dữ liệu qua một vùng lưu trữ tạm, nhưng không vì vậy mà có cùng toàn bộ filesystem. Các trường `mountPath`, `subPath`, `subPathExpr`, `readOnly`, cùng UID/GID và `securityContext`, quyết định những gì mỗi container nhìn thấy và có thể thao tác. Bài học kết nối kiến thức này với vòng đời Pod, giới hạn tài nguyên, bảo mật và một lab có thể quan sát bằng `kubectl`.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt filesystem riêng của từng container với **volume ở cấp Pod** và lý do hai container trong cùng Pod không tự chia sẻ mọi file.
2. Đọc chính xác quan hệ giữa `spec.volumes[*].name`, `spec.containers[*].volumeMounts[*].name` và `mountPath`.
3. Giải thích cách cùng một volume được gắn vào **các đường dẫn khác nhau** trong hai container.
4. Dùng `emptyDir` để chia sẻ dữ liệu tạm giữa init container, app container và sidecar trong cùng Pod, hiểu data tồn tại qua container restart nhưng mất khi Pod bị xóa/thay.
5. Dùng `subPath` để mount **một thư mục con hoặc file cụ thể** từ volume mà không mount toàn bộ volume vào container.
6. Dùng `subPathExpr` với environment variables như `POD_NAME` và biết không được kết hợp `subPath` với `subPathExpr` ở cùng một volume mount.
7. Hiểu `readOnly` trên từng mount, `readOnlyRootFilesystem` và POSIX file permissions là **những cơ chế khác nhau**.
8. Giải thích UID, primary GID, supplemental groups, `fsGroup`, `umask`, setgid directory và điểm giới hạn theo loại volume/CNI/CSI/OS.
9. Thực hành tạo Pod nhiều container có init container chuẩn bị directories, writer ghi log/cache và reader chỉ được đọc **một `subPath`**.
10. Xác minh mount thực tế, permissions, read-only enforcement và đọc dữ liệu bằng `kubectl exec`/`kubectl logs`, tránh hiểu nhầm khi `mountPath` che file trong image.
11. Phân tích giới hạn disk-backed `emptyDir`, memory-backed `emptyDir`, resource `ephemeral-storage`, eviction và `No space left on device`.
12. Biết khi nào **không nên** dùng `subPath` với ConfigMap/Secret vì cập nhật nội dung sẽ không tự phản ánh vào subPath mount.
13. Phân biệt `emptyDir` với generic ephemeral volume, CSI ephemeral volume và PVC lưu trữ bền vững.
14. Xử lý các tình huống `FailedMount`, `Permission denied`, `Read-only file system`, file không xuất hiện, path conflict và mất dữ liệu sau khi Pod thay.
15. Thiết kế chia sẻ dữ liệu tạm **an toàn, giới hạn quyền, không suy diễn `subPath` là một security boundary tuyệt đối**.

---

## 1. Mô hình nền tảng: Pod, container filesystem và volume

Khi Kubernetes tạo Pod có nhiều container, các container:

- Cùng nằm trong một Pod và thường chia sẻ network namespace: gọi nhau qua `localhost` khi ứng dụng lắng nghe đúng interface/port.
- Có **root filesystem riêng** từ image và writable layer tương ứng với từng container, tùy runtime và security settings.
- **Không tự nhìn thấy** file ghi vào root filesystem riêng của container bên cạnh.
- Có thể cùng gắn một hoặc nhiều **Pod volumes** nếu `volumeMounts` của mỗi container tham chiếu tên volume tương ứng.
- Không được tự chia sẻ một `emptyDir` với các Pod khác, kể cả các Pod cùng một Deployment và cùng node.

```mermaid
flowchart TB
    POD["Pod: shared-files-demo"] --> INIT["init container: chuẩn bị thư mục"]
    POD --> A["container writer: /work"]
    POD --> B["container reader: /observed"]
    POD --> VOL[("emptyDir volume: workspace")]
    INIT -->|"mount /workspace"| VOL
    A -->|"mount toàn bộ /work"| VOL
    B -->|"mount subPath logs readOnly /observed"| VOL
    VOL --> LOGS["logs/heartbeat.txt"]
    VOL --> CACHE["cache/state.txt"]
```

Đây là sơ đồ **logical volume view**. Các đường dẫn `/work`, `/observed`, `/workspace` nằm trong **filesystem view khác nhau của từng container**, nhưng cùng ánh xạ tới một volume object thuộc Pod.

### 1.1. Ba lớp cấu hình liên quan

| Lớp | Nằm ở đâu? | Ý nghĩa |
| --- | --- | --- |
| Volume declaration | `spec.volumes` | Nguồn dữ liệu nào được cấp cho Pod (`emptyDir`, ConfigMap, Secret, PVC...) |
| Volume mount | `spec.containers[].volumeMounts` hoặc `initContainers[]` | Container nào gắn volume nào, tại đường dẫn nào, tùy chọn subPath/readOnly |
| Filesystem permissions | Image, init logic và `securityContext` | Process bên trong container có thể đọc/ghi/tạo file thật hay không |

Có một volume trong `spec.volumes` **không** làm mọi container tự thấy dữ liệu đó. Mỗi container cần `volumeMounts` phù hợp.

### 1.2. Root filesystem không giống một Pod volume

Giả sử:

```text
container writer:
  /tmp/results.json trong writable layer riêng

container reader:
  /tmp/results.json không tồn tại
```

Điều này là bình thường. Hai container không tự chia sẻ `/tmp`.

Nếu cả hai mount cùng volume:

```text
writer volumeMounts:
  name: workspace, mountPath: /work

reader volumeMounts:
  name: workspace, mountPath: /input
```

thì:

```text
writer ghi /work/results.json
reader đọc /input/results.json
```

mặc dù hai đường dẫn trong container khác nhau.

### 1.3. Kubernetes volumes không phải đồng nghĩa với storage bền vững

Một volume nói về cách đưa dữ liệu vào container. **Vòng đời dữ liệu** tùy `volume` type:

- `emptyDir`: sống cùng Pod, dữ liệu mất khi Pod bị loại khỏi node theo vòng đời của Pod.
- ConfigMap/Secret/projected: dữ liệu do Kubernetes objects cung cấp, thường read-only, có update semantics riêng.
- PVC/PV: có thể giữ dữ liệu sau khi Pod bị xóa nếu reclaim/lifecycle và storage backend phù hợp.
- Generic ephemeral volume/CSI ephemeral volume: có vòng đời gắn với Pod nhưng cơ chế provisioning/driver khác `emptyDir`.

Không suy từ việc một volume được mount thành `/data` rằng nó là nơi lưu dữ liệu lâu dài.

---

## 2. Ba khái niệm cần phân biệt: `volumes.name`, `volumeMounts.name`, `mountPath`

Ví dụ Pod spec rút gọn:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: simple-share
spec:
  containers:
    - name: producer
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /out/state.txt; sleep 3600"]
      volumeMounts:
        - name: exchange
          mountPath: /out
    - name: consumer
      image: busybox:1.36
      command: ["sh", "-c", "cat /input/state.txt; sleep 3600"]
      volumeMounts:
        - name: exchange
          mountPath: /input
  volumes:
    - name: exchange
      emptyDir: {}
```

| Field | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| `volumes[].name` | `exchange` | Tên logic volume trong **Pod** |
| `volumeMounts[].name` | `exchange` | Tham chiếu volume đã khai báo |
| `volumeMounts[].mountPath` | `/out` hoặc `/input` | Đường dẫn **bên trong đúng container đó** |
| `volumes[].emptyDir` | `{}` | Nguồn volume tạm do kubelet quản lý |
| `containers[].name` | `producer`, `consumer` | Chọn container khi `kubectl exec -c`/`logs -c` |

**Không phải `mountPath` phải giống nhau giữa các container.** Hai container chỉ cần `volumeMounts[].name` trỏ tới cùng volume để chia sẻ cùng nội dung, với các tùy chọn subPath/permissions thích hợp.

### 2.1. `mountPath` là đường dẫn tuyệt đối trong container

Thông thường dùng:

```yaml
mountPath: /var/app/output
```

Đây là đường dẫn trong filesystem view của container, **không phải đường dẫn trên host node**. Đừng suy ra Pod volume ở `/var/app/output` nghĩa là host node có thư mục cùng tên chứa dữ liệu.

`mountPath` phải có cấu trúc đường dẫn phù hợp OS, image và runtime; các bài lab Linux dùng đường dẫn `/...`. Với Windows containers, path syntax và một số chức năng volume/security khác.

### 2.2. Mount che nội dung đang có ở destination

Giả sử image có:

```text
/etc/myapp/
  defaults.yaml
  app.yaml
```

Bạn mount toàn bộ một volume vào:

```yaml
mountPath: /etc/myapp
```

Khi container chạy, nội dung volume tại mount point có thể **che nội dung `/etc/myapp` vốn nằm trong image**. File `defaults.yaml` trong image không được merge tự động với file trong volume.

Đây là lý do nhiều người dùng `subPath` để chỉ mount một file vào `/etc/myapp/app.yaml` thay vì che cả `/etc/myapp`.

**Chú ý:** File image không bị sửa trong image gốc; nó bị **che bởi mount view** của container. Gỡ mount hoặc chạy container khác không có mount đó thì có thể nhìn thấy nội dung image trở lại.

### 2.3. Mount một volume nhiều lần trong một container

Một container có thể mount volume ở nhiều đường dẫn khác nhau hoặc qua các `subPath` khác nhau theo cấu hình được runtime cho phép. Nhưng hai mounts trùng/đè đường dẫn có thể dẫn tới validation error hoặc những view bất ngờ.

Tránh:

```text
mount A: /data
mount B: /data/logs
```

khi không thực sự cần nested mounts và đã hiểu mount ordering. Một mount có thể che một phần đường dẫn do mount khác cung cấp. Nếu chỉ cần phân vùng logic, ưu tiên cấu trúc rõ ràng, ít overlapping paths, có kiểm thử.

### 2.4. Mối quan hệ với `workingDir`

`workingDir` là thư mục làm việc của process bên trong container. Nó **không khai báo volume** và không quyết định volume nào được mount.

```yaml
workingDir: /work
volumeMounts:
  - name: exchange
    mountPath: /work
```

Kết quả có thể thuận tiện cho application, nhưng `workingDir: /work` **một mình** không tạo storage share.

---

## 3. `emptyDir`: volume tạm gắn với vòng đời Pod

Một khai báo phổ biến:

```yaml
volumes:
  - name: workspace
    emptyDir: {}
```

Khi Pod được gán lên node, kubelet chuẩn bị một volume rỗng cho Pod. Những container mount volume đó có thể tạo, sửa và đọc file theo quyền thực tế.

### 3.1. Những điểm cốt lõi

- Một Pod được cấp **emptyDir riêng**.
- Các container trong **cùng Pod** có thể cùng dùng volume theo `volumeMounts`.
- Một container restart bên trong **cùng Pod** thường không làm mất dữ liệu trong `emptyDir`.
- Pod bị xóa, bị thay thế, bị evict hoặc được tạo Pod mới trên node khác → `emptyDir` của Pod cũ không còn là kho dữ liệu có thể tiếp tục dùng bởi Pod mới.
- Cùng một Deployment có hai replicas → **hai Pods, hai emptyDir riêng**, dù YAML và volume name giống hệt.
- `emptyDir` **không được thiết kế cho dữ liệu cần bền vững**.

### 3.2. Ví dụ hai Pod cùng Deployment

```text
Deployment worker (replicas=2)

Pod worker-aaa on Node A:
  emptyDir "cache" → dữ liệu A

Pod worker-bbb on Node B:
  emptyDir "cache" → dữ liệu B

Hai emptyDir KHÔNG tự đồng bộ hoặc chia sẻ.
```

Nếu business yêu cầu nhiều Pod cùng đọc một file trạng thái, cần API/service hoặc storage phù hợp (ví dụ một PVC hỗ trợ access mode tương ứng, object store hoặc database), không dùng `emptyDir`.

### 3.3. Init container dùng volume để chuẩn bị dữ liệu

Một mẫu thường gặp:

```text
init container:
  tạo /workspace/logs, /workspace/cache
  đặt owner/mode, ghi file bootstrap
  kết thúc

app container:
  dùng /work/logs, /work/cache
  ghi runtime data

sidecar:
  mount /observe → chỉ đọc /work/logs
```

`initContainers` tiêu chuẩn chạy tuần tự và hoàn thành trước khi app containers chính bắt đầu. Đây là nơi hợp lý để **tạo thư mục subPath trước khi app mount**, tránh phụ thuộc vào hành vi tự tạo thư mục của runtime.

### 3.4. Có thể dùng emptyDir làm gì?

- Scratch workspace cho xử lý file tạm.
- Cache có thể tái tạo từ network/object store.
- Shared log buffer giữa app và log processor cùng Pod.
- File handoff giữa init container và app container.
- Socket UNIX giữa các process ở container khác nhau trong cùng Pod (nếu permission/path phù hợp).
- Render template/config tạm từ nguồn quản lý, nhưng không lưu secrets nếu không có kiểm soát phù hợp.

**Không dùng** `emptyDir` làm nơi lưu duy nhất của database, backup hay dữ liệu người dùng cần giữ sau Pod reschedule.

---

## 4. Hai kiểu `emptyDir`: disk-backed và memory-backed

### 4.1. Disk-backed (mặc định)

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
```

Không đặt `medium: Memory` thì `emptyDir` thường được hỗ trợ bởi storage cục bộ của node theo cách kubelet/runtime triển khai.

Lưu ý:

- Dữ liệu có thể nằm trong filesystem local của node.
- Dữ liệu dùng cho emptyDir disk-backed thường góp vào **local ephemeral-storage usage**.
- Kubelet theo dõi tài nguyên và có thể evict Pod khi vượt giới hạn hoặc node gặp disk pressure, tùy setup/accounting.
- `sizeLimit` **không phải đặt trước một vùng storage được bảo lưu** trên node.
- Kết quả `df` bên trong container không nhất thiết hiển thị một filesystem dung lượng đúng bằng `sizeLimit`, vì enforcement/accounting phụ thuộc runtime và kubelet configuration.

### 4.2. Memory-backed emptyDir (tmpfs)

```yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
```

Đây là volume tmpfs do memory hỗ trợ. Hệ quả:

- Dữ liệu vẫn chia sẻ giữa các container mount volume trong **cùng Pod**.
- Không biến thành storage bền vững: Pod bị loại bỏ sẽ mất nội dung.
- Dữ liệu tmpfs tiêu thụ **memory**, không tính như emptyDir disk-backed trong local ephemeral-storage.
- Memory do container ghi vào tmpfs có thể được tính vào sử dụng memory của container đó; viết dữ liệu quá lớn có thể góp phần gây OOM/eviction khi vượt giới hạn.
- `sizeLimit` không tự thêm memory allocatable hay tăng container memory limit.

**Không chọn tmpfs chỉ vì “nhanh hơn”** mà bỏ qua memory budget, OOM risk, bản chất dữ liệu và yêu cầu ứng dụng.

### 4.3. So sánh nhanh

| Tiêu chí | `emptyDir: {}` | `emptyDir.medium: Memory` |
| --- | --- | --- |
| Backend thường thấy | Local node storage | tmpfs/memory |
| Dữ liệu sống qua container restart cùng Pod | Thường có | Thường có |
| Dữ liệu giữ sau Pod bị xóa | Không | Không |
| Tài nguyên chịu áp lực chính | Disk/local ephemeral-storage | Memory |
| Phù hợp | Scratch, cache file, log tạm | Buffer nhỏ, scratch cần RAM |
| Rủi ro | DiskPressure, eviction, hết chỗ | Memory pressure, OOM/eviction |
| `sizeLimit` bảo đảm được cấp sẵn? | Không | Không thêm memory budget |

### 4.4. `emptyDir` khác container writable layer

Ứng dụng ghi `/tmp/a.txt` trên writable layer riêng không giống ghi vào `emptyDir` đã mount ở `/work`.

Writables của container có thể bị mất khi container bị recreate, trong khi volume Pod có thể vẫn tồn tại qua restart container. Nếu ứng dụng cần giữ dữ liệu trong vòng đời Pod qua restart, **đặt đúng mountPath** thay vì ghi ngẫu nhiên vào writable layer của container.

---

## 5. `subPath`: chỉ gắn một phần của volume

`subPath` là **đường dẫn tương đối bên trong volume** để container chỉ nhìn thấy một thư mục con hoặc file được chọn tại `mountPath`.

Ví dụ cấu trúc volume:

```text
workspace volume root
├── logs/
│   ├── heartbeat.txt
│   └── errors.txt
├── cache/
│   └── state.txt
└── bootstrap.txt
```

Writer mount toàn bộ volume:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /work
```

Reader chỉ mount thư mục `logs`:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /observed
    subPath: logs
    readOnly: true
```

Điều này tạo view:

```text
writer:
  /work/logs/heartbeat.txt  → volume root/logs/heartbeat.txt
  /work/cache/state.txt     → volume root/cache/state.txt

reader:
  /observed/heartbeat.txt   → volume root/logs/heartbeat.txt
  /observed/errors.txt      → volume root/logs/errors.txt
```

Reader không nhìn thấy `/work/cache` **qua mount `/observed`**. Tuy nhiên, nếu reader còn một mount khác tới cùng volume root hoặc có quyền truy cập một nguồn dữ liệu khác, `subPath` không tự tạo isolation tuyệt đối.

### 5.1. `subPath` không phải một volume mới

`subPath: logs` **không tạo** một volume độc lập tên logs. Nó chọn một thư mục con trong volume gốc. Data lifetime, capacity, I/O, inode budget, encryption và backing storage vẫn do **volume gốc** quyết định.

Hai `subPath` nằm trên một `emptyDir` cùng chia sẻ **một tổng quota/capacity thực**, không mỗi subPath được cấp `sizeLimit` riêng.

### 5.2. `subPath` dùng đường dẫn tương đối

```yaml
subPath: logs
```

hoặc:

```yaml
subPath: logs/2026
```

Không dùng đường dẫn tuyệt đối `/logs` ở đây. `mountPath` mới là absolute path **trong container**.

Không cố đưa `..` hoặc đường dẫn symlink trỏ ra ngoài volume để truy cập host filesystem. Kubelet có validation/hardening chống nhiều loại subPath escape; nó không phải API để mount đường dẫn tùy ý ngoài nguồn được cấp.

### 5.3. Chuẩn bị trước thư mục

Một volume mới `emptyDir` ban đầu rỗng. Nên để init container tạo:

```bash
mkdir -p /workspace/logs /workspace/cache
```

trước khi app containers mount `subPath: logs` hoặc `subPath: cache`.

Kubernetes/runtime có xử lý một số trường hợp subPath chưa tồn tại, nhưng không nên dựa vào auto-creation nếu bạn cần **chính xác kiểu file vs directory, owner, group, mode** và lifecycle có thể tái lập.

### 5.4. Mount một file cụ thể

Một `subPath` có thể chỉ đến file:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app.conf
    subPath: app.conf
    readOnly: true
```

Trong trường hợp này, nguồn `config/app.conf` phải là file có nội dung mong muốn. Đường dẫn đích `/etc` tồn tại trong image Linux thông thường; nếu parent path không tồn tại hoặc mount file đè lên directory, có thể gặp `FailedMount`/container creation error.

**Không nhầm directory subPath và file subPath.** `subPath: logs` dành cho directory không nên mount vào một đích đang mong là file JSON.

### 5.5. `subPath` không chặn mọi truy cập ngang

Phân chia:

```text
container A → workspace volume /work (full volume, RW)
container B → workspace volume /only-logs (subPath=logs, RO)
```

Container A vẫn có thể sửa/xóa file dưới `logs`. Reader B nhìn thấy thay đổi nếu filesystem và mount semantics cho phép. `readOnly` ở B **không ngăn A ghi vào volume**.

Muốn bảo vệ dữ liệu trước một process/tenant không tin cậy, dùng boundary bảo mật thích hợp: workload separation, storage permissions, RBAC/Pod Security, node isolation và cơ chế ứng dụng; `subPath` chỉ là **phạm vi mount view**.

---

## 6. `subPathExpr`: chọn subdirectory bằng biến môi trường

`subPathExpr` cho phép **expand biến môi trường container** trong subPath string, ví dụ:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
volumeMounts:
  - name: workspace
    mountPath: /data
    subPathExpr: $(POD_NAME)
```

Giả sử Pod có tên `report-123`, subPath được xác định thành `report-123` trong volume root. Đây là expansion ở **cấu hình mount**, không phải một lệnh shell thực thi trong container.

### 6.1. Phân biệt `subPath` và `subPathExpr`

| Field | Giá trị | Cách xác định |
| --- | --- | --- |
| `subPath` | `logs` | Chuỗi relative path cố định |
| `subPathExpr` | `$(POD_NAME)/logs` | Relative path sau khi expand env vars được hỗ trợ |

**Không khai báo cả `subPath` và `subPathExpr` trong cùng một `volumeMount`.** Đây là hai cách thay thế nhau.

### 6.2. `$(POD_NAME)` không phải command substitution

Trong shell Unix, `$(date)` có nghĩa chạy command `date`; trong `subPathExpr`, cú pháp `$(VAR)` được Kubernetes dùng để tham chiếu **environment variable đã khai báo cho container**.

Không viết:

```yaml
subPathExpr: $(date +%Y%m%d)
```

rồi kỳ vọng kubelet chạy `date`. Cần giá trị biến có sẵn qua `env`/Downward API hoặc cơ chế dựng Pod spec hợp lệ.

### 6.3. Tạo directory phù hợp trước khi mount

Nếu init container chuẩn bị directory chứa tên Pod:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
command:
  - /bin/sh
  - -c
args:
  - mkdir -p "/bootstrap/$POD_NAME"
volumeMounts:
  - name: workspace
    mountPath: /bootstrap
```

app container có thể dùng `subPathExpr: $(POD_NAME)` tới `/data`. Init container và app container cùng xem Pod metadata, nhưng **mỗi container phải được cấp env của chính nó** khi cần.

### 6.4. Có nên dùng Pod name để phân vùng `emptyDir`?

Có thể dùng để học cách expansion, nhưng nhớ: **mỗi Pod đã có một `emptyDir` riêng**. Đặt tiếp directory cùng tên Pod dưới emptyDir **không làm tăng isolation giữa các Pod** và không giúp dữ liệu bền vững.

`subPathExpr` có ích hơn trong những volume được nhiều đối tượng gắn theo thiết kế cụ thể (ví dụ một backing volume hỗ trợ nhiều directories), nhưng còn phải xét access modes, storage driver và quyền truy cập. Đừng dùng `subPathExpr` để lách giới hạn `ReadWriteOnce` hay tự tạo storage sharing giữa các node.

---

## 7. `readOnly` trên mount khác với quyền file

Ví dụ:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /observed
    subPath: logs
    readOnly: true
```

`readOnly: true` yêu cầu mount trong container đó là **read-only**. Điều này tác động tới khả năng ghi qua **mount view này**, ngay cả khi file mode bên dưới cho phép ghi theo UID/GID.

Một container khác vẫn có thể mount volume **read-write**:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /work
    readOnly: false
```

và ghi vào cùng file. Do đó:

- `readOnly` là thuộc tính **của volumeMount**, không phải mặc định khóa volume ở mọi container.
- Một mount `readOnly` không làm file trong volume trở thành immutable hoặc write-protected với những writer khác.
- Kubernetes có các loại volume inherently read-only hoặc có policy riêng (ConfigMap/Secret chẳng hạn), không thể biến chúng thành writable chỉ bằng `readOnly: false`.
- File permissions (mode/ACL) vẫn quan trọng cho các mount read-write.

### 7.1. `readOnlyRootFilesystem` không giống `volumeMounts[].readOnly`

Trong `securityContext` của container:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

cho biết root filesystem của container nên được mount read-only. Các Pod volumes được gắn riêng vẫn có thể writable tùy type và `volumeMounts`:

```text
readOnlyRootFilesystem: true
  rootfs image /etc, /usr, /tmp ... read-only
  /work (emptyDir, readOnly:false) → writable
```

Đây là một mẫu hardening hữu ích: không cho app ghi linh tinh vào root filesystem, nhưng cấp đúng workspace volume cần thiết.

Nếu app cần ghi `/tmp`, phải cung cấp `emptyDir` riêng cho `/tmp` hoặc cấu hình đường dẫn phù hợp; không tắt `readOnlyRootFilesystem` mà chưa xác định nhu cầu.

### 7.2. `readOnly` không cấp quyền đọc nếu OS permissions cấm

Một file mode:

```text
-rw-------  UID=10001 GID=2000
```

có thể chỉ cho UID 10001 đọc. Container UID 10002 dùng mount `readOnly:true` không tự được cấp quyền đọc.

Ngược lại, file mode `0666` trong một mount `readOnly:true` vẫn không cho ghi qua mount đó.

**Quyền truy cập hiệu quả** phụ thuộc giao của mount flags, filesystem permissions, process credentials, security policies và đặc tính storage backend.

---

## 8. UID, GID, mode, `umask` và setgid directory

Các container trong cùng Pod **không bắt buộc chạy cùng UID**. Trong Linux, file permissions có thể quyết định container B đọc/ghi file do container A tạo hay không.

### 8.1. Quyền POSIX cơ bản

Ví dụ:

```text
drwxrws---  owner=10001 group=2000 /work/logs
-rw-rw----  owner=10001 group=2000 /work/logs/state.txt
```

- `d` là directory.
- Owner `10001` có quyền `rwx` trên directory.
- Group `2000` có quyền `rwx` và bit `setgid` trên directory.
- Others không có quyền.
- `0660` cho file: owner/group đọc ghi, others không có quyền.

Một container UID 10002 có **GID 2000** có thể đọc/ghi `state.txt` nếu mount read-write và không có policy khác chặn. Một container UID 10003 không thuộc group 2000 thường bị `Permission denied`.

### 8.2. Directory cần execute để đi qua

Trên Linux, để `cat /work/logs/state.txt`, process cần:

- Execute/search permission trên các parent directories.
- Read permission trên file.
- Read permission trên directory để liệt kê tên file qua `ls`, nhưng để mở file đã biết tên, yếu tố cốt lõi là directory search/execute.

Một file `0644` vẫn có thể **không đọc được** nếu parent directory là `0700` do UID khác sở hữu.

### 8.3. `umask` kiểm soát mode của file mới

Ví dụ process đặt:

```bash
umask 0002
printf 'hello\n' > /work/logs/example.txt
```

Với thông thường file được tạo dựa trên mode `0666` trừ `umask` → kết quả thường là **0664**. Directory được tạo với mode `0777` trừ `umask` → thường **0775**, chưa tính setgid/ACL.

Nếu đặt `umask 0077`, file mới thường là `0600`, khiến sidecar UID khác không đọc được, dù `fsGroup` đã được cấu hình.

**`fsGroup` không tự ghi lại mọi permission của file mới để bỏ qua `umask` ứng dụng**. Cần thống nhất cách tạo files, directory permissions và group membership.

### 8.4. Setgid bit trên shared directory

Một directory có mode `2770`:

```bash
chmod 2770 /work/logs
```

thường khiến các entry mới trong directory nhận group của directory theo semantics Linux. Điều này hữu ích khi nhiều UID cùng tạo file nhưng muốn giữ group `2000` để nhóm đọc/ghi.

Tuy nhiên quyền ghi cho group đối với file mới vẫn phụ thuộc `umask` và application logic. Cần kiểm tra kết quả thực bằng:

```bash
ls -ldn /work/logs
ls -ln /work/logs
id
```

### 8.5. `chmod 777` không phải giải pháp mặc định

Trong lab đơn giản, `chmod -R 777 /data` có thể làm lỗi permission biến mất, nhưng mở khả năng đọc/ghi không cần thiết trong Pod và che vấn đề ownership.

Tốt hơn:

1. Chạy container bằng UID không phải root.
2. Chọn shared GID thích hợp.
3. Cấp `fsGroup` theo loại volume có hỗ trợ.
4. Tạo directories bằng init container với mode hạn chế.
5. Đặt `umask` cho files tạo mới.
6. Dùng `readOnly:true` với consumer chỉ đọc.
7. Kiểm tra UID/GID/mode trên file thật.

---

## 9. `securityContext` và quyền volume ở cấp Pod/container

Ví dụ cho Linux Pod:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  containers:
    - name: writer
      image: busybox:1.36
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 9.1. Các trường có vai trò khác nhau

| Field | Ý nghĩa |
| --- | --- |
| `runAsUser` | UID của process trong container khi chạy |
| `runAsGroup` | Primary GID của process |
| `fsGroup` | GID bổ sung dành cho truy cập volume theo các cơ chế được hỗ trợ |
| `supplementalGroups` | Các GIDs bổ sung được đưa vào credentials |
| `fsGroupChangePolicy` | Chính sách kubelet điều chỉnh owner/permissions cho **một số volume types**, không phải mọi driver |
| `runAsNonRoot` | Yêu cầu process không chạy như root theo policy/kubelet checks |
| `readOnlyRootFilesystem` | Root filesystem của container là read-only |
| `allowPrivilegeEscalation: false` | Hạn chế cơ chế tăng privilege cho process |
| `capabilities.drop` | Loại những Linux capabilities không cần thiết |
| `seccompProfile` | Chọn seccomp policy cho syscalls khi môi trường hỗ trợ |

### 9.2. `fsGroup` có thể giúp sharing nhưng không phải phép màu

Với các volume types hỗ trợ, kubelet có thể thiết lập quyền sở hữu/group trên volume để process thành viên group đó truy cập. Nhưng:

- Hành vi phụ thuộc volume plugin, filesystem, CSI driver và implementation.
- Một số drivers xử lý FSGroup theo cách riêng, có giới hạn hoặc bỏ qua.
- `fsGroupChangePolicy` không áp dụng tương đương cho mọi volume.
- `fsGroup` không ghi đè `readOnly:true` của mount.
- Files được ứng dụng tạo với mode `0600` vẫn có thể cấm container UID khác đọc.
- Windows container không dùng POSIX UID/GID theo cùng cách.

Đối với `emptyDir` Linux trong lab, `fsGroup: 2000` kết hợp `runAsGroup: 2000`, mode `2770` và `umask 0002` là một ví dụ dễ hiểu. Nếu admission/container runtime thay đổi user/group, cần **đọc `id` bên trong container** để xác nhận.

### 9.3. Process credentials có thể khác giữa các container

Pod-level context:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 2000
  fsGroup: 2000
```

Container-level override:

```yaml
containers:
  - name: reader
    securityContext:
      runAsUser: 10002
```

Reader chạy UID 10002 nhưng vẫn mang GID/FSGroup mà Pod context cung cấp, trừ khi chính sách/runtime thay đổi. Đây là cách minh họa **khác UID vẫn có thể đọc/ghi shared volume nhờ group**.

### 9.4. Quyền của init container

Init container chuẩn bị directory cần đủ quyền trên volume. Đừng mặc định init container **phải chạy root** và `chown -R` toàn bộ volume.

Một số môi trường có **restricted Pod Security** cấm root, privileged, hostPath hoặc capability nguy hiểm. Dùng `fsGroup`, non-root init, group permissions và volume driver phù hợp là cách thân thiện hơn với chính sách.

Nếu volume không hỗ trợ quyền bạn cần, hãy thay design/provisioning theo platform support; không mở privileged init container trên production chỉ để tránh hiểu `Permission denied`.

---

## 10. Chia sẻ dữ liệu giữa container không đồng nghĩa đồng bộ nghiệp vụ

Một volume mount giúp hai process nhìn cùng file, nhưng không tự giải quyết:

- Ai được quyền ghi.
- Có bao nhiêu writer đồng thời.
- Reader có thấy file đang viết dở hay không.
- Application có cần locking/transaction hay không.
- Làm sao phục hồi khi producer crash giữa chừng.
- Ai dọn file tạm, và dọn khi nào.
- Data có cần checksum/schema version hay encryption không.

### 10.1. Handoff đơn giản

Một producer:

```bash
printf 'status=ready\n' > /work/logs/status.txt
```

Consumer:

```bash
cat /observed/status.txt
```

Nếu consumer đọc đúng lúc producer đang truncate rồi viết file mới, có thể thấy trạng thái rỗng/chưa hoàn chỉnh. Shared volume không tự hứa hẹn transactional update.

### 10.2. Viết file tạm rồi đổi tên trong cùng filesystem

Một mẫu có thể giảm hiện tượng đọc file dở dang:

```bash
printf 'status=ready\n' > /work/logs/status.tmp
mv /work/logs/status.tmp /work/logs/status.txt
```

Trên filesystem hỗ trợ POSIX atomic rename **trong cùng filesystem**, `rename` thường khiến reader thấy tên cũ hoặc mới thay vì nội dung đang viết dở. Nhưng:

- Đây không phải giải pháp cho đồng thời nhiều writer không phối hợp.
- Không tự bảo đảm dữ liệu đã được sync bền vững xuống storage.
- Với `emptyDir`, Pod bị xóa vẫn mất dữ liệu.
- Cross-filesystem `mv` có thể không còn atomic.
- Client đọc file đang giữ file descriptor cũ có thể tiếp tục đọc inode cũ.

Với protocol phức tạp, dùng IPC, queue, socket hoặc application-level state handling thay vì tự xây DB bằng file tạm.

### 10.3. File permissions còn phụ thuộc cách tạo mới file

Một writer có thể `chmod` directory đúng, nhưng khi dùng pattern `mv tempfile`, file chuyển vào có mode/group riêng từ lúc tạo ở thư mục khác. Hãy tạo temp file **trong shared directory** cùng permission policy, hoặc set mode/ownership phù hợp trước khi rename.

### 10.4. Không dùng emptyDir làm shared state giữa replicas

Nếu Pod A viết file `/work/state.json` và Pod B không thấy, đây không nhất thiết là lỗi sync. Hai Pod thuộc Deployment khác hoặc cùng Deployment đều có volume scope khác nhau, trừ khi chúng có storage sharing riêng được thiết kế. `emptyDir` không hỗ trợ cross-Pod replication.

---

## 11. Dung lượng: `emptyDir.sizeLimit`, `ephemeral-storage`, memory và eviction

### 11.1. Ba loại giới hạn cần hiểu

| Khái niệm | Tác động |
| --- | --- |
| `emptyDir.sizeLimit` | Giới hạn/quy định mức sử dụng một emptyDir theo cách kubelet/volume implementation quản lý |
| Container `resources.requests.ephemeral-storage` | Lượng local ephemeral storage scheduler dùng để quyết định placement khi accounting/resource hỗ trợ |
| Container `resources.limits.ephemeral-storage` | Ngưỡng usage local ephemeral-storage có thể góp phần khiến kubelet evict Pod khi vượt |
| `resources.requests/limits.memory` | Tài nguyên memory, liên quan mạnh tới memory-backed `emptyDir` |
| Node DiskPressure/MemoryPressure | Có thể khiến Pods bị evict dù application vẫn khỏe |

### 11.2. Disk-backed emptyDir không được đảm bảo 100% capacity

Ví dụ:

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 200Mi
```

`sizeLimit: 200Mi` không có nghĩa node đã dành sẵn 200Mi độc quyền cho Pod. Nếu node disk còn ít hoặc kubelet không có accounting tương ứng, Pod vẫn có thể gặp `ENOSPC`, eviction hoặc hành vi phụ thuộc runtime.

Theo dõi node filesystem, tổng local ephemeral-storage requests/limits và actual disk usage, không dựa duy nhất vào `du` trong một container.

### 11.3. Memory-backed emptyDir không đi vào disk ephemeral-storage cùng cách

Ví dụ:

```yaml
volumes:
  - name: fast-buffer
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

Nếu process ghi đầy 64Mi tmpfs, bộ nhớ tiêu thụ đó vẫn ảnh hưởng memory accounting. Một container có memory limit 32Mi có thể bị OOM hoặc gặp lỗi trước khi sử dụng tới 64Mi tùy memory usage khác.

**Không tính memory-backed emptyDir như một cách “lách” memory limit.**

### 11.4. Local ephemeral-storage gồm những gì?

Tùy cách kubelet được cấu hình và hỗ trợ đo, local ephemeral storage thường liên quan:

- Writable container layers.
- Container logs.
- Disk-backed `emptyDir` volumes.
- Một số loại file và thư mục cục bộ khác theo kubelet accounting.

Việc đo có thể khác khi node dùng nhiều filesystems, overlayfs, project quotas hoặc container runtime cụ thể. Nếu metric `ephemeral-storage` không phản ánh như kỳ vọng, cần xem kubelet filesystem layout và docs của cluster.

### 11.5. Tình huống thực tế

```text
writer ghi 500Mi vào emptyDir disk-backed
emptyDir.sizeLimit = 100Mi
node đang DiskPressure
```

Hệ quả có thể gồm write failure/eviction, chứ không phải Kubernetes tự chuyển 400Mi sang một PVC. Application phải:

1. Đặt đúng giới hạn và requests thực tế.
2. Dọn cache/log tạm.
3. Có retry sau Pod replacement và khả năng tải lại data.
4. Theo dõi usage/evictions.
5. Nếu data không được mất, chọn volume bền vững phù hợp.

---

## 12. `subPath` với ConfigMap/Secret: bẫy cập nhật dữ liệu

Một lý do phổ biến để dùng `subPath` là **chỉ chèn một file vào thư mục app** mà không che toàn bộ nội dung image.

Ví dụ:

```yaml
volumes:
  - name: app-config
    configMap:
      name: app-config
containers:
  - name: app
    image: busybox:1.36
    command: ["sh", "-c", "cat /etc/app.conf; sleep 3600"]
    volumeMounts:
      - name: app-config
        mountPath: /etc/app.conf
        subPath: app.conf
        readOnly: true
```

Nhưng **có một giới hạn quan trọng**: container dùng ConfigMap hoặc Secret volume thông qua **`subPath` mount sẽ không nhận được các cập nhật tự động của ConfigMap/Secret** theo cơ chế projected volume thông thường.

### 12.1. Directory mount bình thường và update eventually

Với ConfigMap volume được mount nguyên thư mục:

```yaml
volumeMounts:
  - name: app-config
    mountPath: /config
    readOnly: true
```

kubelet có thể làm file projected thay đổi **eventually** sau khi ConfigMap đổi (nếu không dùng immutable object và không có policy/cơ chế khác hạn chế), tùy chu kỳ sync/cache. Không bảo đảm cập nhật trong cùng một mili-giây và ứng dụng còn cần **reload config** nếu đang cache nội dung trong memory.

### 12.2. `subPath` thường giữ bind-mount tới một snapshot/file cũ

Khi `subPath: app.conf` chỉ mount một file, cơ chế cập nhật atomic symlink của ConfigMap/Secret projected volume không tự đổi file được bind-mount đó.

Do đó:

```text
ConfigMap app.conf: version 1
Pod có subPath mount /etc/app.conf → version 1

ConfigMap update thành version 2
Full directory mount trong một container → eventually thấy version 2
SubPath file mount trong container khác → vẫn thấy version 1
```

**Đặc biệt quan trọng với Secret chứa certificate/key:** Nếu ứng dụng mount TLS Secret qua subPath, việc cert-manager rotate Secret không tự bảo đảm file certificate/key trong running container được cập nhật. Có thể cần rollout/recreate Pod hoặc chọn mô hình mount/reload khác.

### 12.3. Không coi `kubectl apply configmap` là đã reload ứng dụng

Có ba bước khác nhau:

1. API ConfigMap/Secret được cập nhật.
2. Kubelet projected volume mount phản ánh nội dung mới nếu kiểu mount hỗ trợ.
3. Application nhận biết và đọc lại file mới.

Một lỗi ở bước 3 có thể làm app vẫn dùng config cũ dù file đã đổi. `subPath` lại có thể dừng ở bước 2. Cần thiết kế restart/rollout hoặc file watch/reload theo đúng semantics.

### 12.4. Khi nào vẫn dùng subPath cho config file?

Khi bạn **cố ý** muốn per-Pod snapshot config bất biến trong suốt vòng đời và có quy trình rollout Pod mỗi khi config đổi, `subPath` có thể phù hợp. Hoặc nếu cần không che những file khác trong image directory và chấp nhận rollout.

Nếu cần hot reload theo file updates:

- Mount ConfigMap/Secret **nguyên thư mục** tại path phù hợp.
- Sửa application config search path thay vì đè một file sẵn trong image.
- Sử dụng sidecar/sync/reload controller được phê duyệt khi cần kết hợp các nguồn.
- Test behavior của driver/controller/app, không coi mọi projected volume đều cập nhật theo cùng timing.

### 12.5. Environment variables từ ConfigMap/Secret cũng không tự cập nhật

Nếu dùng `envFrom` hoặc `env.valueFrom` tham chiếu ConfigMap/Secret, các biến môi trường của **process đang chạy** không tự thay khi object thay đổi. Đây là hạn chế **khác** với subPath; môi trường thường được tạo khi container khởi chạy.

Đừng suy rằng vì file directory mount eventually cập nhật thì environment variables của process cũng cập nhật.

---

## 13. `emptyDir`, generic ephemeral volume, CSI ephemeral volume và PVC

Chương này nói về volume tạm, nhưng **không phải mọi volume có vòng đời ngắn đều là emptyDir**.

| Volume type | Dữ liệu từ đâu? | Vòng đời | Đặc điểm |
| --- | --- | --- | --- |
| `emptyDir` | Local disk hoặc memory trên node | Cùng Pod | Share giữa containers cùng Pod, không persistent khi Pod bị xóa |
| ConfigMap/Secret/projected | Kubernetes API hoặc nguồn token/config | Cùng mount/Pod, object nguồn tồn tại riêng | Thường read-only, cập nhật theo projection semantics (ngoại lệ subPath) |
| Generic ephemeral volume | PVC template provisioned cho Pod, backing storage class/CSI | PVC tạo/xóa cùng Pod theo owner/lifecycle thông thường | Có thể có filesystem/block storage semantics và access modes |
| CSI ephemeral inline volume | CSI driver được cấu hình cho inline ephemeral use | Gắn với Pod | Driver-dependent, không cần PVC object cho trường hợp inline |
| PVC được tham chiếu trực tiếp | PV và storage backend | Có thể tách khỏi Pod | Dùng cho dữ liệu cần giữ, phụ thuộc reclaim/access mode/storage |

### 13.1. Generic ephemeral volume dùng PVC dưới hood

Một đoạn Pod spec minh họa:

```yaml
volumes:
  - name: scratch-pvc
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes:
            - ReadWriteOnce
          storageClassName: fast-sc
          resources:
            requests:
              storage: 2Gi
```

Đây là **mảnh cấu hình**, không phải manifest chạy độc lập. `fast-sc` là placeholder phải được thay bằng StorageClass được platform team cung cấp. Generic ephemeral volume dùng PVC do Kubernetes tạo cho Pod; storage class/CSI có thể có topology, quota, cost và mount permissions riêng.

**Không suy rằng generic ephemeral PVC là một `emptyDir` nhanh hơn** hoặc dữ liệu tự được giữ khi Pod bị xóa. Lifecycle của volume/PVC được controller quản lý theo đặc tính ephemeral. Nếu cần giữ dữ liệu lâu dài, dùng PVC độc lập được quản trị phù hợp.

### 13.2. CSI ephemeral volume

Inline CSI ephemeral volume phụ thuộc driver có hỗ trợ và cấu hình phù hợp. Nó có thể cấp scratch hoặc secret/data đặc thù theo node, nhưng **không có semantics mặc định giống nhau giữa các drivers**. Phải xem driver docs cho access, support `subPath`, FSGroup, sharing và cleanup.

### 13.3. Dùng volume type phù hợp mục tiêu

| Mục tiêu | Gợi ý |
| --- | --- |
| Writer và reader trong cùng Pod trao đổi vài file tạm | `emptyDir` |
| Data cần biến mất khi Pod bị xóa nhưng cần CSI storage class | Generic/CSI ephemeral khi được hỗ trợ |
| App nhận ConfigMap/Secret cập nhật | Full projected directory mount + app reload phù hợp |
| Mỗi Pod replica có workspace scratch độc lập | `emptyDir` trong Pod template |
| Stateful workload phải giữ dữ liệu qua Pod recreation | PVC/PV, StatefulSet volumeClaimTemplates tùy case |
| Nhiều Pod cần cùng một filesystem | Storage backend/access mode thực sự hỗ trợ hoặc ứng dụng dịch vụ |
| Dữ liệu lớn, cần backup/durability | Persistent storage hoặc object store |

`subPath` không tự chuyển một volume temporary thành persistent. Nó chỉ đổi **phạm vi đường dẫn** được mount vào container.

---

## 14. An toàn khi mount: phạm vi dữ liệu, đường dẫn và quyền

### 14.1. `subPath` là lựa chọn đường dẫn, không phải phân quyền theo tenant

Nếu container A có:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /all
```

và container B có:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /logs
    subPath: logs
    readOnly: true
```

thì container B chỉ có view `/logs`, nhưng container A vẫn có thể sửa/xóa nội dung dưới `logs` nếu quyền cho phép. Hai containers cùng Pod thường được xem là một nhóm workload có mức tin cậy gắn bó, không phải hai tenant có boundary cô lập mạnh.

**Không dùng `subPath` để bảo vệ secret giữa hai container không tin cậy trong cùng Pod.** Cần tách workload, cấp credentials theo phạm vi phù hợp, dùng network/API auth và storage permissions chính thức.

### 14.2. Không mount đè các thư mục hệ thống không cần thiết

Các mount paths có thể gây lỗi khó hiểu nếu đặt vào:

```text
/etc
/usr
/bin
/lib
/var/run
```

Ví dụ mount một `emptyDir` rỗng vào `/etc` có thể che DNS resolver configuration, certificates hoặc các file hệ thống mà image cần. Mount đè `/usr` có thể che binary/runtime libraries.

Nên chọn đường dẫn ứng dụng rõ như:

```text
/work
/cache
/var/app/tmp
/run/app
/config
```

Nếu thực sự cần inject một file đơn lẻ dưới `/etc`, dùng `subPath` **có nhận thức về hạn chế cập nhật và kiểu file đích**, hoặc thay app config search path.

### 14.3. Không dùng `hostPath` thay cho `emptyDir` để tiện debug

`hostPath` cho Pod tiếp cận đường dẫn trên node, có rủi ro bảo mật lớn hơn và không có portability như `emptyDir`.

Chỉ cần share scratch data giữa hai containers **trong cùng Pod** thì:

```yaml
volumes:
  - name: workspace
    emptyDir: {}
```

là lựa chọn thích hợp hơn, không phải:

```yaml
# KHÔNG dùng chỉ để tạo scratch share giữa containers
volumes:
  - name: workspace
    hostPath:
      path: /var/lib/my-shared-data
```

`hostPath` có thể bị Pod Security policy cấm, và ảnh hưởng node security/cleanup. Không triển khai trên production nếu không có nhu cầu kỹ thuật và quyền được phê duyệt.

### 14.4. `mountPropagation` không giống data sharing

`mountPropagation` điều khiển việc **các mount events** được truyền từ host sang container hoặc ngược lại (theo các modes được hỗ trợ), thường cần trường hợp đặc biệt như storage drivers/privileged components.

Nó **không cần thiết** để hai containers cùng Pod đọc chung file trong một `emptyDir`.

Không bật `Bidirectional` chỉ để sửa lỗi “reader không thấy file writer”, vì có thể khiến mount events ảnh hưởng host hoặc container khác và chịu giới hạn platform/security nghiêm ngặt.

### 14.5. Symlink, path traversal và kubelet hardening

`subPath` từng là vùng cần nhiều biện pháp hardening trong kubelet trước những tấn công path traversal/symlink. Kubernetes hiện có logic kiểm tra đường dẫn/subPath ở lớp mounting, nhưng:

- Luôn cập nhật kubelet/runtime theo security advisories.
- Không dùng `..` để thoát volume root.
- Không dựa vào symlink do ứng dụng không tin cậy tạo như một cách chọn nguồn mount.
- Giới hạn quyền sửa đường dẫn đầu vào nếu có container không đáng tin.
- Không cố bypass các validation khi lab báo lỗi.

**Một đường dẫn tồn tại trong image không bảo đảm có thể mount đè bằng mọi volume type và Pod Security context.** Khi gặp lỗi, kiểm log/Events thay vì tùy tiện tăng privilege.

---

## 15. Chuẩn bị lab: cluster, namespace và giới hạn quyền

> **Mục tiêu lab:** Chứng minh hai main containers trong cùng Pod có thể nhìn cùng file qua các mountPaths khác nhau; reader chỉ được mount **subPath `logs` ở chế độ read-only**, writer mount toàn bộ emptyDir để ghi logs/cache. Init container tạo directories trước. Toàn bộ thao tác nằm trong namespace riêng `volume-mount-lab`, không sửa storage classes, CNI, node filesystem, kubelet hoặc namespace dùng chung.

### 15.1. Kiểm tra kubeconfig context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Nếu context trỏ production hoặc cluster mà bạn không có quyền tạo tài nguyên học tập, **không chạy lab tại đó**. Thao tác bên dưới có tạo/xóa Pods và ConfigMaps nhưng không tạo PVC hoặc Service công khai.

### 15.2. Kiểm tra RBAC

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n volume-mount-lab
kubectl auth can-i get pods -n volume-mount-lab
kubectl auth can-i create pods/exec -n volume-mount-lab
kubectl auth can-i create configmaps -n volume-mount-lab
kubectl auth can-i delete pods -n volume-mount-lab
```

Nếu không có quyền đọc nodes hoặc namespace khác, lab vẫn có thể chạy trong một namespace được cấp. Không tự tăng quyền bằng ServiceAccount hoặc privileged Pod.

### 15.3. Tạo namespace

```bash
kubectl create namespace volume-mount-lab

kubectl get namespace volume-mount-lab
```

Nếu namespace đã tồn tại mà bạn **không** biết owner, không dùng lại rồi xóa. Chọn namespace lab khác được phê duyệt và thay tên nhất quán trong mọi YAML/lệnh.

### 15.4. Kiểm tra chính sách runtime

Lab sử dụng:

- Image `busybox:1.36` cho init/writer/reader; cần được cluster cho phép kéo.
- Linux containers, UID 10001/10002 và GID 2000.
- `fsGroup: 2000`, non-root runtime, `readOnlyRootFilesystem: true`.
- `emptyDir` với một `sizeLimit` nhỏ; mỗi container có requests/limits nhỏ.
- Hai app containers luôn chạy; output reader qua `kubectl logs`.

Nếu admission yêu cầu image digest, disallow image registry hoặc buộc security settings khác, thay theo policy được phê duyệt **mà vẫn giữ ý nghĩa mount/permissions**. Các ví dụ quyền POSIX có thể không áp dụng nguyên trạng cho Windows containers.

### 15.5. Điều không kiểm bằng lab này

- Không chứng minh data bền vững sau Pod replacement.
- Không chứng minh có chia sẻ giữa nhiều Pods.
- Không chứng minh RBAC/tenant isolation.
- Không đo IOPS/latency của storage production.
- Không kiểm tra CSI driver hoặc PVC.
- Không cấp quyền host filesystem.
- Không bảo đảm mọi Kubernetes version/OS/runtime xử lý các edge cases giống nhau.

---

## 16. Manifest hoàn chỉnh: init container, writer và reader

Lưu file `shared-files-demo.yaml` **trên máy thực hành**, không phải thư mục metadata của hệ thống học liệu.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-files-demo
  namespace: volume-mount-lab
  labels:
    app: shared-files-demo
    lab: volume-mounts
spec:
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault

  initContainers:
    - name: prepare-directories
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          mkdir -p /workspace/logs /workspace/cache
          chmod 2770 /workspace/logs /workspace/cache
          printf 'prepared by init container\n' > /workspace/logs/init.txt
          ls -ldn /workspace /workspace/logs /workspace/cache
      volumeMounts:
        - name: workspace
          mountPath: /workspace
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          counter=0
          while true; do
            counter=$((counter + 1))
            printf 'tick=%s pod=%s\n' "$counter" "$HOSTNAME" \
              > /work/logs/heartbeat.txt
            printf 'cache-tick=%s\n' "$counter" > /work/cache/state.txt
            sleep 5
          done
      volumeMounts:
        - name: workspace
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if [ -f /observed/heartbeat.txt ]; then
              cat /observed/heartbeat.txt
            else
              echo "Waiting for heartbeat.txt"
            fi
            sleep 10
          done
      volumeMounts:
        - name: workspace
          mountPath: /observed
          subPath: logs
          readOnly: true
      securityContext:
        runAsUser: 10002
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 64Mi
```

### 16.1. Phân tích volume

Pod khai báo:

```yaml
volumes:
  - name: workspace
    emptyDir:
      sizeLimit: 64Mi
```

`workspace` là **một volume object ở cấp Pod**, không có ba volumes chỉ vì ba containers mount ba đường dẫn.

Cả ba containers tham chiếu:

```yaml
name: workspace
```

Nhưng mount:

| Container | `mountPath` | `subPath` | Read/write theo mount |
| --- | --- | --- | --- |
| `prepare-directories` | `/workspace` | Không | RW |
| `writer` | `/work` | Không | RW |
| `reader` | `/observed` | `logs` | RO |

### 16.2. Vì sao init container tạo directories?

Lúc `emptyDir` vừa được chuẩn bị, nó rỗng. Init container:

```bash
mkdir -p /workspace/logs /workspace/cache
chmod 2770 /workspace/logs /workspace/cache
```

đảm bảo thư mục `logs` và `cache` **có thật**, có mode và group sử dụng được trong môi trường Linux lab. Main container `reader` chỉ mount `logs`, tránh phụ thuộc vào runtime tự tạo nguồn subPath.

### 16.3. Vì sao reader dùng UID khác writer?

Pod-level UID 10001 áp cho writer/init. Reader override:

```yaml
securityContext:
  runAsUser: 10002
```

Khi `fsGroup: 2000` được volume hỗ trợ, reader vẫn có group cho phép đọc thư mục `logs`. Writer dùng `umask 0002` để file tạo mới thường có group read. Đây là bằng chứng rằng **không nhất thiết phải dùng cùng UID** để chia sẻ file.

Nếu cluster/volume driver không áp `fsGroup` như dự kiến, lab có thể `Permission denied`. Đó là tín hiệu cần điều tra quyền thật, không phải lý do `chmod 777` bất chấp policy.

### 16.4. Vì sao writer thấy cache nhưng reader không thấy?

Writer gắn **volume root**:

```text
/work/logs/heartbeat.txt
/work/cache/state.txt
```

Reader gắn **chỉ `logs` subPath**:

```text
/observed/heartbeat.txt
/observed/init.txt
```

Reader không có `/observed/cache/state.txt` qua mount đó, vì `/observed` đã tương ứng với volume root **`logs/`**, không phải toàn volume root.

### 16.5. Vì sao readOnlyRootFilesystem không ngăn writer ghi?

Writer:

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: workspace
    mountPath: /work
```

Root filesystem của image bị giới hạn ghi, **nhưng `/work` là mount riêng read-write**. Việc writer tạo file dưới `/work` vẫn có thể thành công. Nếu writer cố ghi `/tmp/rootfs-proof.txt` mà không mount riêng `/tmp`, dự kiến sẽ gặp read-only filesystem error.

### 16.6. Các giới hạn của ví dụ

- `emptyDir.sizeLimit: 64Mi` chỉ minh họa giới hạn nhỏ, không bảo đảm node dự trữ sẵn 64Mi.
- Một Pod có hai long-running containers, không phải design production cho mọi workload.
- BusyBox image được chọn cho đơn giản; các image tổ chức có thể khác command/tools.
- `fsGroup` behavior phụ thuộc volume implementation.
- Reader chỉ đọc logs; writer có thể sửa chúng.
- Kết quả `heartbeat.txt` là file trạng thái thay đổi liên tục, không phải log append-only hoặc persistence.
- Nếu writer crash/restart, `counter` reset nhưng volume có thể vẫn chứa file cũ đến lần ghi tiếp theo.

---

## 17. Triển khai và kiểm chứng: file nào thực sự được chia sẻ?

### 17.1. Kiểm tra trước khi apply

```bash
kubectl apply --dry-run=client -f shared-files-demo.yaml

kubectl apply --dry-run=server -f shared-files-demo.yaml
```

Server dry-run giúp phát hiện schema/admission/RBAC problems, nhưng **không khởi tạo volume thực** và không chứng minh filesystem permissions/Pod scheduling đã hoạt động.

### 17.2. Apply và chờ Ready

```bash
kubectl apply -f shared-files-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/shared-files-demo \
  --timeout=180s
```

Quan sát:

```bash
kubectl -n volume-mount-lab get pod shared-files-demo -o wide

kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl -n volume-mount-lab get events \
  --sort-by=.lastTimestamp
```

Nếu Pod không Ready, đọc `initContainerStatuses`, container statuses, Events và Pod Security admission trước. Một lỗi mount ở init container có thể khiến toàn bộ Pod không vào trạng thái chạy ứng dụng.

### 17.3. Xem log init container

```bash
kubectl -n volume-mount-lab logs shared-files-demo \
  -c prepare-directories
```

Kỳ vọng thấy đường dẫn `/workspace`, `/workspace/logs`, `/workspace/cache` cùng mode/group. Output chính xác có thể khác tùy BusyBox filesystem.

### 17.4. Xem log reader

```bash
kubectl -n volume-mount-lab logs shared-files-demo \
  -c reader --tail=20
```

Dự kiến các dòng cập nhật:

```text
tick=1 pod=shared-files-demo
tick=3 pod=shared-files-demo
tick=5 pod=shared-files-demo
```

Các tick và thời điểm chỉ minh họa. Reader đọc file hiện tại, không chắc đọc được mọi lần writer ghi vì chu kỳ writer 5 giây, reader 10 giây. Đây cũng là minh họa cho **khác biệt giữa shared file state và event queue**.

### 17.5. Đọc ID và permissions thật ở writer

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'id; ls -ldn /work /work/logs /work/cache; ls -ln /work/logs; cat /work/cache/state.txt'
```

Chú ý:

- UID của writer thường là `10001`.
- GID chính và/hoặc supplemental group liên quan `2000`.
- File `heartbeat.txt` có owner UID 10001.
- Directory `logs`/`cache` có group 2000 và setgid bit nếu volume/OS hỗ trợ như thiết kế.
- Có file `state.txt` trong `cache` dù reader chỉ gắn `logs`.

### 17.6. Đọc ID và permissions thật ở reader

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'id; ls -ldn /observed; ls -ln /observed; cat /observed/heartbeat.txt'
```

Kỳ vọng UID của reader là `10002` nhưng vẫn đọc được `heartbeat.txt`. Đây là kết quả của shared volume, group permissions và mount read-only, không phải việc reader tự có một bản sao file từ image.

### 17.7. Tạo file mới ở writer, đọc tại reader

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'umask 0002; printf "from-writer\n" > /work/logs/manual.txt'

kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- \
  cat /observed/manual.txt
```

Kỳ vọng reader thấy:

```text
from-writer
```

Bằng chứng:

```text
Writer /work/logs/manual.txt
    ⇅ same emptyDir volume, subPath logs
Reader /observed/manual.txt
```

### 17.8. Test read-only mount bằng kết quả thất bại có chủ đích

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'touch /observed/should-not-write.txt && echo UNEXPECTED_WRITE || echo WRITE_BLOCKED'
```

Khi `readOnly: true` có hiệu lực, `touch` phải không thành công. Xem lỗi **`Read-only file system`** hoặc lỗi tương đương; chỉ một dòng `WRITE_BLOCKED` không đủ phân biệt lỗi RO với lỗi permission/missing path.

Nếu `UNEXPECTED_WRITE`, dừng và kiểm tra Pod spec live, đúng container/mountPath, admission mutations và runtime, không coi test pass.

### 17.9. Phân biệt rootfs RO với volume RW

Writer có rootfs read-only, nhưng shared volume writable. So sánh:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'touch /work/logs/volume-write-ok && echo VOLUME_WRITE_OK'

kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'touch /tmp/rootfs-write-test && echo UNEXPECTED_ROOT_WRITE || echo ROOTFS_WRITE_BLOCKED'
```

Thông thường `/tmp` thuộc rootfs của BusyBox image và không có mount riêng trong lab, nên ghi bị chặn. Một số runtime/admission có thể cung cấp mounts bổ sung; phải xem container mount list nếu kết quả khác.

### 17.10. Kiểm tra `subPath` theo YAML đã nhận

```bash
kubectl -n volume-mount-lab get pod shared-files-demo \
  -o yaml
```

Tìm `spec.containers[].volumeMounts` và `spec.volumes`:

- `reader` có `subPath: logs`, `readOnly: true`.
- `writer` không có `subPath`, mount volume root vào `/work`.
- `prepare-directories` mount root vào `/workspace`.
- Cả ba dùng cùng `name: workspace`.

Không cần chạy `mount` trong container để xác định **desired spec**; khi cần hiểu thực tế dataplane, có thể so mount info/permissions bằng công cụ được phép trên container.

---

## 18. Vòng đời: container restart giữ data, Pod recreation làm mất emptyDir

### 18.1. Điều gì xảy ra khi một app container restart?

Giả sử Pod vẫn có **cùng UID và không bị xóa**, nhưng container writer crash và kubelet restart process:

```text
Pod shared-files-demo (same Pod UID)
  emptyDir workspace vẫn tồn tại
  writer container instance cũ kết thúc
  writer container instance mới được tạo lại
  reader tiếp tục mount workspace/logs
```

File `manual.txt` đã ghi vào `emptyDir` có thể vẫn tồn tại. Giá trị `counter` trong process writer quay về 0, nhưng dữ liệu volume vẫn ở đó cho tới khi bị ghi lại hoặc Pod lifetime kết thúc.

**Không nhầm container restart với Pod replacement**: một Deployment có thể thay cả Pod khi rollout/reschedule và khi đó `emptyDir` mới rỗng.

### 18.2. Kiểm chứng Pod recreation có chủ đích trong lab

Trước khi xóa, tạo marker riêng:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'printf "from-old-pod\n" > /work/logs/old-pod-marker.txt'
```

Xem marker từ reader:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- \
  cat /observed/old-pod-marker.txt
```

Sau đó **chỉ trong namespace lab bạn sở hữu**, xóa Pod:

```bash
kubectl -n volume-mount-lab delete pod shared-files-demo

kubectl apply -f shared-files-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/shared-files-demo --timeout=180s
```

Kiểm tra:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'if [ -e /observed/old-pod-marker.txt ]; then echo UNEXPECTED_OLD_DATA; else echo OLD_DATA_GONE; fi'
```

Kỳ vọng `OLD_DATA_GONE`: Pod mới có volume emptyDir mới. File init mới và heartbeat mới vẫn xuất hiện vì init/writer được chạy lại.

### 18.3. Tại sao dùng Pod đơn thay Deployment cho lab?

Một standalone Pod có lifecycle dễ quan sát: bạn chủ động xóa, rồi apply lại manifest. Nếu dùng Deployment, controller có thể lập tức tạo replacement Pod với tên/UID mới, gây nhầm khi so marker.

Trong production, một Deployment template chứa emptyDir có thể bị thay Pods khi:

- Rolling update image/spec.
- Node drain/reschedule.
- Scale xuống rồi scale lên.
- Pod bị evict.
- Chủ động delete Pod.
- Một lỗi cluster buộc Pod replacement.

**Bất kỳ state quan trọng nào chỉ nằm trên emptyDir sẽ bị mất theo Pod replacement.** Thiết kế application phải có đường tái tạo/cache miss và nguồn dữ liệu chính bên ngoài.

### 18.4. Kết quả nào không chứng minh được?

Nếu sau container restart bạn thấy file vẫn còn, chỉ chứng minh Pod volume còn sống trong thời điểm đó. Nó **không** bảo đảm:

- Data survives node failure.
- Data survives Pod eviction.
- Data survives Deployment rolling update.
- Data is replicated across Pods.
- Data persisted to object store/PVC.

---

## 19. Lab bổ sung: dùng `subPathExpr` theo tên Pod

`subPathExpr` có ích khi mount path phụ thuộc environment variable. Ví dụ sau không có tính năng storage đặc biệt; nó chỉ giúp kiểm tra cách kubelet expand `$(POD_NAME)`.

### 19.1. File `subpath-expr-demo.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: subpath-expr-demo
  namespace: volume-mount-lab
spec:
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  initContainers:
    - name: prepare
      image: busybox:1.36
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          mkdir -p "/entire/$POD_NAME"
          printf 'seed for %s\n' "$POD_NAME" \
            > "/entire/$POD_NAME/from-init.txt"
      volumeMounts:
        - name: scratch
          mountPath: /entire
  containers:
    - name: app
      image: busybox:1.36
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/from-init.txt
          printf 'app=%s\n' "$POD_NAME" > /data/result.txt
          sleep 3600
      volumeMounts:
        - name: scratch
          mountPath: /data
          subPathExpr: $(POD_NAME)
  volumes:
    - name: scratch
      emptyDir: {}
```

### 19.2. Chạy lab

```bash
kubectl apply --dry-run=server -f subpath-expr-demo.yaml

kubectl apply -f subpath-expr-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/subpath-expr-demo \
  --timeout=180s

kubectl -n volume-mount-lab logs subpath-expr-demo -c app

kubectl -n volume-mount-lab exec subpath-expr-demo -c app -- \
  sh -c 'echo "POD_NAME=$POD_NAME"; ls -ln /data; cat /data/result.txt'
```

Dự kiến:

```text
seed for subpath-expr-demo
POD_NAME=subpath-expr-demo
... from-init.txt
... result.txt
app=subpath-expr-demo
```

Không nhất thiết các dòng xuất hiện đúng thứ tự trong cùng một lệnh; đây là output minh họa gộp từ `logs` và `exec`.

### 19.3. Vì sao phải khai báo `POD_NAME` ở cả hai containers?

Environment variables được cấp **theo container**, không tự chia sẻ toàn bộ giữa init container và app container. Init cần biến để tạo directory đúng tên; app cần biến để Kubernetes expand `subPathExpr` và chương trình ghi nội dung.

### 19.4. Hạn chế và cleanup

- Nếu `POD_NAME` không được expand theo dự kiến, subPath có thể không trỏ tới directory mong muốn. Kiểm tra field Downward API, syntax và Pod Events.
- Không dùng `subPath` **cùng lúc** với `subPathExpr` ở một mount.
- `emptyDir` riêng của Pod này **không chia sẻ** với emptyDir của `shared-files-demo`, dù chúng cùng namespace.
- Dùng `subPathExpr: $(POD_NAME)` trên emptyDir chỉ minh họa expansion, **không thêm persistence**.

Xóa chỉ Pod lab:

```bash
kubectl -n volume-mount-lab delete pod subpath-expr-demo \
  --ignore-not-found
```

---

## 20. Lab bổ sung: cập nhật ConfigMap không phản ánh qua file `subPath`

Đây là bài thử hữu ích để tránh sự cố production khi ConfigMap hoặc Secret được rotate nhưng file trong container không thay đổi.

> Chỉ áp dụng trong namespace `volume-mount-lab`. Không dùng Secret thật và không thao tác trên cấu hình dùng chung. Các container chỉ đọc ConfigMap.

### 20.1. File `config-subpath-demo.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: mount-demo-config
  namespace: volume-mount-lab
data:
  settings.ini: |
    mode=blue
---
apiVersion: v1
kind: Pod
metadata:
  name: config-subpath-demo
  namespace: volume-mount-lab
spec:
  containers:
    - name: full-directory-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
    - name: file-subpath-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: config
          mountPath: /etc/settings.ini
          subPath: settings.ini
          readOnly: true
  volumes:
    - name: config
      configMap:
        name: mount-demo-config
```

Chú ý `mountPath: /etc/settings.ini`: image BusyBox Linux thường có directory `/etc`. CNI/Pod Security/admission có thể thay đổi image requirements; file mount cần đúng kiểu path.

### 20.2. Apply và kiểm tra hai mounts ban đầu

```bash
kubectl apply --dry-run=server -f config-subpath-demo.yaml
kubectl apply -f config-subpath-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/config-subpath-demo --timeout=180s

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c full-directory-reader -- cat /config/settings.ini

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c file-subpath-reader -- cat /etc/settings.ini
```

Cả hai ban đầu đều nên đọc:

```text
mode=blue
```

### 20.3. Thay đổi ConfigMap có chủ đích

Trên Bash/Linux/macOS:

```bash
kubectl -n volume-mount-lab patch configmap mount-demo-config \
  --type=merge \
  -p '{"data":{"settings.ini":"mode=green\n"}}'
```

Việc này thay đúng key của ConfigMap lab. Không patch ConfigMap production dùng chung.

### 20.4. Đọc lại hai views

```bash
kubectl -n volume-mount-lab exec config-subpath-demo \
  -c full-directory-reader -- cat /config/settings.ini

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c file-subpath-reader -- cat /etc/settings.ini
```

Dự kiến sau khi kubelet đã đồng bộ projected volume:

```text
full-directory-reader: mode=green
file-subpath-reader:   mode=blue
```

**Không yêu cầu cập nhật tức thời.** Kubernetes có chu kỳ sync/cache khi propagate ConfigMap/Secret. Nếu full directory reader chưa thấy `mode=green`, chờ việc đồng bộ phù hợp và kiểm tra update, kubelet trạng thái, volume type và các giới hạn như immutable objects.

File subPath vẫn giữ bản cũ khi Pod không được recreate. Đây là lý do **không** dùng file subPath mount cho cấu hình/chứng chỉ cần hot-update mà không có một cơ chế rollout phù hợp.

### 20.5. Dọn lab config

```bash
kubectl -n volume-mount-lab delete pod config-subpath-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete configmap mount-demo-config \
  --ignore-not-found
```

Nếu ConfigMap có label trùng ứng dụng khác hoặc đang được dùng chung, không xóa. Trong bài này các tên chỉ dành cho namespace lab bạn sở hữu.

---

## 21. Troubleshooting theo từng lớp

### 21.1. Phân loại lỗi trước khi sửa

Có thể có bốn lớp lỗi độc lập:

1. **Kubernetes API/manifest:** không có volume name, mountPath sai schema, thiếu field, loại volume không hợp lệ.
2. **Scheduling/provisioning:** Pod chưa được schedule, PVC/CSI driver thiếu, resources không đủ, volume topology.
3. **Kubelet/runtime mount setup:** `FailedMount`, `subPath` type mismatch, parent path, permissions khi setup.
4. **Application filesystem access:** Pod Running nhưng process nhận `Permission denied`, `Read-only file system`, ENOSPC hoặc file nằm ở đường dẫn khác.

Không dùng một biện pháp duy nhất (như restart tất cả Pods) để xử lý mọi nhóm lỗi.

### 21.2. Lệnh chẩn đoán chuẩn

```bash
kubectl config current-context

kubectl -n volume-mount-lab get pods -o wide

kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl -n volume-mount-lab get events \
  --sort-by=.lastTimestamp

kubectl -n volume-mount-lab get pod shared-files-demo -o yaml
```

Nếu Pod Running:

```bash
kubectl -n volume-mount-lab exec shared-files-demo -c writer -- \
  sh -c 'id; ls -ldn /work /work/logs; ls -ln /work/logs'

kubectl -n volume-mount-lab exec shared-files-demo -c reader -- \
  sh -c 'id; ls -ldn /observed; ls -ln /observed'

kubectl -n volume-mount-lab logs shared-files-demo \
  -c prepare-directories

kubectl -n volume-mount-lab logs shared-files-demo \
  -c reader --tail=30
```

Phải thay đúng Pod/container names của bài hoặc workload thực; không dùng một Pod đã xóa rồi cho rằng `NotFound` là lỗi mount.

### 21.3. Bảng triệu chứng → hướng xử lý

| Triệu chứng | Khả năng | Bằng chứng/hướng xử lý |
| --- | --- | --- |
| API báo `volumeMounts.name` không hợp lệ | Chưa có volume cùng tên | Đối chiếu `spec.volumes[].name` |
| API báo path không hợp lệ | Sai absolute/relative path hoặc schema | Xem `mountPath`, `subPath`, `subPathExpr` |
| Pod `Pending` chưa có node | Scheduling requests/taints/affinity | Pod `FailedScheduling` Events |
| Init container chờ/lỗi | Không tạo được directory, image pull, permissions | `initContainerStatuses`, logs init, Events |
| `FailedMount` với `subPath` | Source file/directory chưa có hoặc sai kiểu | Tạo bằng init, kiểm tra path type |
| `not a directory` | File-vs-directory mount mismatch, parent path | Xem image path và source volume |
| File từ writer không hiện ở reader | Khác volume name, path/subPath sai | So `volumeMounts`, mountPaths, ls |
| Pod B không thấy emptyDir của Pod A | EmptyDir là Pod-scoped | Dùng storage/API đúng mục tiêu |
| Container `Permission denied` | UID/GID/mode, parent search permission, ACL/SELinux | `id`, `ls -ln`, `stat`, `securityContext` |
| `Read-only file system` | `readOnly: true` hoặc `readOnlyRootFilesystem` | Xác định đích đang nằm ở mount nào |
| Reader xem được file nhưng không ghi | Mount read-only theo thiết kế | Không gỡ RO nếu chỉ cần đọc |
| `fsGroup` có nhưng vẫn cấm | File mode/umask, driver không hỗ trợ | Đọc owner/mode, CSI docs |
| File mode `0600` | Writer umask hoặc chương trình tạo mode chặt | Dùng shared GID và permission policy hợp lệ |
| ConfigMap đổi nhưng file subPath cũ | Cập nhật qua subPath không propagate | Rollout Pod/đổi mount strategy |
| ConfigMap full mount chưa cập nhật ngay | Kubelet sync/cache delay, immutable object | Kiểm tra ConfigMap live, chờ sync |
| `No space left on device` | Disk/emptyDir usage, inode pressure | `du`, `df`, node DiskPressure, resource limits |
| Pod bị `Evicted` | DiskPressure/MemoryPressure/ephemeral-storage | Pod Events/status, node conditions |
| tmpfs emptyDir gây OOM | Memory-backed volume dùng memory | Memory limit/usage, sizeLimit |
| File cũ mất sau rollout | Pod replacement tạo emptyDir mới | Kiểm tra Pod UID/owner, dùng PVC nếu cần |
| Container restart nhưng file vẫn còn | Pod volume sống qua container restart | Expected lifecycle |
| Reader thấy file ghi dở | Concurrent write/read, non-atomic update | Handoff protocol, temp+rename phù hợp |
| Mount che file image | Mount directory đè image path | Chọn path khác hoặc file subPath có tradeoff |
| Filesystem khác giữa Linux/Windows | Security/path semantics khác OS | Xem node OS và volume driver |
| Log chứa dữ liệu nhạy cảm | Reader in toàn bộ file ra stdout | Giới hạn data/logging, RBAC và retention |

### 21.4. Bước kiểm tra 1 — Đúng dữ liệu nguồn và mount name?

```text
volumes:
  - name: workspace

writer.volumeMounts:
  - name: workspace

reader.volumeMounts:
  - name: workspace
```

Nếu hai containers mount hai `emptyDir` khác tên, họ **không** dùng cùng volume, ngay cả khi cả hai đều có `mountPath: /data`.

### 21.5. Bước kiểm tra 2 — Đúng view và subPath?

```text
Volume root: /logs/a.txt, /cache/b.txt

writer mount volume root at /work:
  /work/logs/a.txt
  /work/cache/b.txt

reader mount subPath logs at /observed:
  /observed/a.txt
  /observed/b.txt  ← KHÔNG, đây là cache/b.txt trong volume root
```

Vì `/observed` tương ứng đúng thư mục `logs`, nên muốn đọc `cache/b.txt` từ reader cần **một mount được cấp phép khác**. Không tự suy `cache/b.txt` nằm dưới `/observed/b.txt`.

### 21.6. Bước kiểm tra 3 — Mount mode hay file permissions?

```mermaid
flowchart TD
    A["Process muốn đọc/ghi /path/file"] --> B{"Đường dẫn đúng mount view?"}
    B -->|Không| C["Sửa mountPath/subPath hoặc application path"]
    B -->|Có| D{"Mount cho phép thao tác đó?"}
    D -->|Không| E["readOnly mount/rootfs/volume type"]
    D -->|Có| F{"UID/GID/mode/ACL/SELinux cho phép?"}
    F -->|Không| G["runAsUser, runAsGroup, fsGroup, umask, directory mode"]
    F -->|Có| H{"Còn capacity và ứng dụng ghi đúng?"}
    H -->|Không| I["EmptyDir sizeLimit, memory, ephemeral-storage, ENOSPC"]
    H -->|Có| J["Kiểm lỗi logic ghi/đọc, race, file content"]
```

Không kết luận “chỉ cần `chmod 777`” nếu nguyên nhân là mount read-only hoặc `subPath` trỏ sai volume.

### 21.7. Bước kiểm tra 4 — Có phải Pod mới thay Pod cũ?

Xem:

```bash
kubectl -n volume-mount-lab get pod shared-files-demo \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}'
```

Nếu một Deployment thay Pod, tên Pod có hash/suffix mới, UID khác. `emptyDir` mới sẽ rỗng theo lifecycle, dù volume `name` trong YAML không thay.

### 21.8. Bước kiểm tra 5 — Có phải vấn đề tài nguyên?

```bash
kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl get nodes -o wide
```

Quan sát Events, `ephemeral-storage` resource usage và node conditions nếu có quyền. Không dùng `df -h` trong một container làm phép đo duy nhất để kết luận `emptyDir.sizeLimit` đang được enforce theo đúng dung lượng.

### 21.9. Tránh thao tác nguy hiểm khi troubleshooting

**Không** tự:

- `chmod -R 777` dữ liệu production.
- Chạy init container privileged/UID 0 chỉ để đổi permissions mà không review.
- Sửa trực tiếp `/var/lib/kubelet/...` trên node.
- Dùng `hostPath` để bypass volume config.
- Xóa Pod stateful khi chưa có backup/replication.
- Copy Secret/credentials từ volume vào logs/ticket.
- Thay PVC reclaim policy hoặc StorageClass vì một `emptyDir` lỗi.
- Xóa namespace dùng chung để “reset mount”.

---

## 22. Design patterns: khi nào mount root, khi nào dùng subPath?

### 22.1. Pattern A — Producer/consumer trong cùng Pod

```text
Producer mount: /workspace (RW)
Consumer mount: /readable (RO, subPath=output)
Init mount:     /bootstrap (RW, full volume)
```

Phù hợp khi:

- Data nhỏ, tạm, cùng vòng đời Pod.
- App chủ động chấp nhận file handoff.
- Consumer chỉ cần một phần volume.
- Không yêu cầu data bền vững qua Pod replacement.

Rủi ro:

- File bị ghi dở nếu producer không có protocol.
- Writer có thể sửa/xóa dữ liệu reader đang dùng.
- `subPath` không tạo security isolation đối với writer.
- Data mất khi Pod bị xóa.

### 22.2. Pattern B — Cache tạm có thể tái tạo

```yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 512Mi
```

Container mount:

```yaml
volumeMounts:
  - name: cache
    mountPath: /var/app/cache
```

Ứng dụng cần thiết kế:

- Cache miss phục hồi từ nguồn chính.
- Disk/memory budget phù hợp.
- Cleanup/TTL.
- Metrics cache hit, disk usage và eviction.
- Không lưu dữ liệu duy nhất trong cache.
- Không làm startup phụ thuộc cache cũ tồn tại sau rollout.

### 22.3. Pattern C — Scratch workspace riêng từng ứng dụng trong một Pod

Có thể dùng một emptyDir với nhiều `subPath`:

```text
workspace/
  compiler/
  extractor/
  analyzer/
```

Mỗi container mount subPath riêng để tránh nhìn toàn bộ volume. Nhưng nếu cần quota/permissions/security policy tách biệt thật, cân nhắc **các volumes riêng** thay vì chỉ nhiều subPaths trên cùng volume.

Một `emptyDir.sizeLimit` đặt trên volume gốc không đặt quota riêng cho từng subPath. Một container có thể sử dụng gần hết tổng dung lượng và làm container khác gặp ENOSPC.

### 22.4. Pattern D — Config file overlay, chấp nhận rollout

Ứng dụng có `/etc/app/defaults.yaml` từ image, cần thay một file config bằng ConfigMap:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app/application.yaml
    subPath: application.yaml
    readOnly: true
```

Phù hợp **khi**:

- File `application.yaml` tồn tại trong ConfigMap.
- Parent `/etc/app` phù hợp kiểu mount.
- Team chấp nhận config update cần Pod recreate/rollout.
- Không cần dynamic update một cách trong suốt.

Nếu yêu cầu hot reload, mount directory riêng `/config` và cấu hình app đọc path đó thường dễ vận hành hơn.

### 22.5. Pattern E — App rootfs read-only, workspace có giới hạn

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /work
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 100Mi
```

Pattern này giúp giảm nơi app có thể ghi, nhưng:

- Không biến Pod thành immutable/security-proof.
- Các paths như `/tmp` hoặc `/run` có thể cần mounts riêng.
- `emptyDir` vẫn có thể bị đầy.
- Credentials và input validation vẫn cần được bảo vệ.

### 22.6. Pattern F — Shared app logs: stdout thường là lựa chọn đầu tiên

Kubernetes logging khuyến khích ứng dụng ghi logs tới **stdout/stderr**, để runtime/kubelet/collector thu thập theo kiến trúc vận hành.

Chỉ dùng `emptyDir` làm intermediate log buffer giữa app và sidecar khi có lý do cụ thể, ví dụ định dạng binary hoặc xử lý file đặc thù.

Không tạo sidecar đọc file chỉ để thay thế stdout logging thông thường mà chưa đánh giá complexity, resource usage và rủi ro disk pressure.

### 22.7. Pattern G — Dữ liệu cần sống qua Pod replacement

Khi data **phải giữ**, chọn PVC/PV, object store hoặc database được quản lý, không phải tăng `emptyDir.sizeLimit`.

Cần thiết kế:

- AccessModes và CSI/storage class.
- Topology và node scheduling.
- Backup/recovery.
- Consistency/locking.
- StatefulSet volumeClaimTemplates nếu phù hợp.
- Security controls trên dữ liệu persistent.

`subPath` có thể dùng trên PVC với các lưu ý riêng, nhưng **nó không thay thế storage backend hoặc access-mode guarantees**.

---

## 23. Tình huống vận hành và quyết định đúng

### 23.1. Tình huống A — Writer ghi file nhưng reader báo không tồn tại

Manifest writer:

```yaml
volumeMounts:
  - name: shared
    mountPath: /out
```

Manifest reader:

```yaml
volumeMounts:
  - name: shared
    mountPath: /input
    subPath: results
```

Writer ghi:

```text
/out/file.txt
```

Reader tìm:

```text
/input/file.txt
```

**Nguyên nhân:** Reader mount volume root/results; writer lại ghi volume root/file.txt. Hai path không trỏ cùng file.

**Cách sửa:** Writer ghi `/out/results/file.txt`, hoặc reader mount toàn volume nếu phù hợp. Kiểm tra layout thật và tạo directory `results` trước khi mount.

### 23.2. Tình huống B — Reader khác UID gặp `Permission denied`

Writer UID 10001 tạo file mode `0600`; reader UID 10002 có `fsGroup: 2000`, mount RO. Reader không đọc được.

**Nguyên nhân:** File mode chỉ mở owner, group không có read permission. `fsGroup` không tự biến file 0600 thành 0660 ngay khi app ghi.

**Cách sửa:** Đặt `umask 0002` nếu policy phù hợp, tạo file mode cho group, dùng setgid dir hoặc điều chỉnh app output permissions. Không xóa RO flag của reader nếu nó chỉ cần đọc.

### 23.3. Tình huống C — `readOnlyRootFilesystem: true`, app không ghi `/tmp`

Pod dùng:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

App ghi `/tmp/upload.tmp`, nhưng không mount volume vào `/tmp`.

**Nguyên nhân:** `/tmp` vẫn nằm trong rootfs read-only.

**Cách sửa:** Nếu app thật sự cần scratch, mount `emptyDir` riêng vào `/tmp` hoặc đổi app temp directory sang `/work` được cấp. Không bật writable rootfs toàn bộ mà chưa đánh giá thiết kế.

### 23.4. Tình huống D — ConfigMap rotate nhưng app vẫn dùng file cũ

App mount ConfigMap:

```yaml
subPath: app.yaml
mountPath: /etc/app/app.yaml
```

Team thay ConfigMap, rồi đọc file trong container vẫn thấy nội dung cũ.

**Nguyên nhân khả dĩ:** `subPath` mount của ConfigMap/Secret không nhận updates theo cơ chế projected volume.

**Cách sửa:** Dùng controlled rollout/recreate Pod hoặc thiết kế full directory mount + app reload. Nếu có cert-manager/Secret rotation, đảm bảo certificate thực sự được process nạp lại; một thay đổi Secret object chưa đủ.

### 23.5. Tình huống E — `emptyDir` mất toàn bộ file sau Deployment rollout

Deployment dùng scratch emptyDir chứa kết quả tạm, rolling update tạo Pod mới.

**Nguyên nhân:** Data gắn với Pod cũ, không gắn với Deployment name.

**Cách sửa:** Nếu đó là cache, cho phép regenerate; nếu là dữ liệu cần giữ, chuyển sang persistence mechanism thích hợp trước khi rollout. Không dựa vào cùng `volumeMounts.name` để suy rằng Pod mới kế thừa volume cũ.

### 23.6. Tình huống F — Memory-backed emptyDir gây `OOMKilled`

Ứng dụng có memory limit 128Mi nhưng dùng memory-backed emptyDir `sizeLimit: 256Mi`, process ghi nhiều file và cũng tiêu thụ memory.

**Nguyên nhân:** tmpfs sử dụng memory và có thể góp phần vượt memory budget của container.

**Cách sửa:** Giảm buffer, điều chỉnh memory requests/limits theo capacity, đặt sizeLimit thực tế và theo dõi OOM; nếu phù hợp, dùng disk-backed emptyDir với policy rõ ràng.

### 23.7. Tình huống G — Một subPath làm đầy chỗ của subPath khác

Volume chung `emptyDir.sizeLimit: 1Gi`:

```text
/logs: ghi 900Mi
/cache: muốn ghi thêm 300Mi
```

**Vấn đề:** Cả hai cùng tiêu thụ một volume capacity. `subPath` không cấp quota độc lập.

**Cách sửa:** Dùng các volumes riêng nếu cần resource isolation/sizeLimit riêng, hoặc quota ở storage layer phù hợp; thêm cleanup và metrics.

### 23.8. Tình huống H — Sidecar đọc file nhưng giá trị không ổn định

Writer mỗi giây dùng `>` để ghi file, reader đọc cùng lúc.

**Nguyên nhân:** Race giữa truncate/write và read.

**Cách sửa:** Ghi temporary file trong cùng filesystem rồi atomic rename theo semantics backend, hoặc dùng IPC/queue/transaction. Không coi một volume chung là cơ chế messaging đảm bảo exactly-once.

### 23.9. Tình huống I — Pod khác cùng node không thấy emptyDir

Hai Pods chạy trên `worker-a`, cùng khai báo `name: shared`, `mountPath: /work`. Một Pod không đọc được data của Pod kia.

**Nguyên nhân:** `emptyDir` là **Pod-specific**. Cùng node/name/path không tạo cùng underlying volume.

**Cách sửa:** Dùng Service hoặc persistent/shared storage phù hợp. **Không dùng hostPath** như một thủ thuật chia sẻ không được phê duyệt.

### 23.10. Tình huống J — Mount vào `/etc` khiến ứng dụng mất DNS

Một volume rỗng gắn đè lên `/etc`, che `/etc/resolv.conf` và các file hệ thống.

**Nguyên nhân:** Mount che nội dung image/paths ở đích.

**Cách sửa:** Mount vào đường dẫn riêng như `/config`, hoặc dùng file subPath có xử lý update semantics; tránh mount toàn bộ thư mục hệ thống.

---

## 24. Bài tập thực hành và phân tích

### Bài 1 — Hai container, cùng volume nhưng khác đường dẫn

Đoạn cấu hình:

```text
container A: volume workspace, mountPath=/producer
container B: volume workspace, mountPath=/consumer
```

A ghi `/producer/result.json`.

**Hỏi:** B đọc ở đâu?

**Đáp án định hướng:** `/consumer/result.json`, nếu cả hai mount toàn volume và permissions cho phép.

### Bài 2 — `subPath: logs` có nghĩa gì?

Volume root:

```text
logs/a.txt
cache/b.txt
```

Reader mount `subPath: logs` tại `/view`.

**Hỏi:** File nào sẽ thấy?

**Đáp án:** `/view/a.txt`, không phải `/view/logs/a.txt` và không phải `/view/b.txt`.

### Bài 3 — Mount read-only

Writer RW và reader RO cùng volume.

**Hỏi:** Writer có thể thay file mà reader thấy không?

**Đáp án:** Có. RO chỉ chặn ghi **qua mount của reader**, không khóa dữ liệu đối với writer.

### Bài 4 — Khác UID, cùng GID

Writer UID 10001/GID 2000 tạo file `0660`; reader UID 10002/GID 2000 mount RW.

**Hỏi:** Reader có thể sửa file không?

**Đáp án:** Thường có trên Linux nếu parent directories cho phép traversal, filesystem/ACL/policy không ngăn và mount writable.

### Bài 5 — `fsGroup` có giải quyết `0600`?

Writer tạo file `0600`, reader khác UID nhưng có `fsGroup` phù hợp.

**Đáp án:** Không tự bảo đảm. File mode không cho group đọc; cần permission policy phù hợp.

### Bài 6 — `readOnlyRootFilesystem` và `/work`

Container có `readOnlyRootFilesystem: true` nhưng mount emptyDir RW ở `/work`.

**Hỏi:** Có ghi `/work/cache.json` được không?

**Đáp án:** Có thể, vì `/work` là mount riêng RW; còn phụ thuộc file/directory permissions và capacity.

### Bài 7 — Container restart và Pod delete

**Hỏi:** emptyDir dữ liệu còn trong hai tình huống?

**Đáp án:** Container restart trong cùng Pod thường giữ; Pod bị xóa/replaced thì dữ liệu emptyDir Pod cũ không được giữ cho Pod mới.

### Bài 8 — Deployment replicas

Deployment có 4 Pods, mỗi Pod khai báo emptyDir tên `cache`.

**Hỏi:** Có một cache volume dùng chung không?

**Đáp án:** Không, mỗi Pod có cache riêng.

### Bài 9 — `subPathExpr` với Downward API

Pod tên `runner-abc`, env `POD_NAME=runner-abc`, `subPathExpr: $(POD_NAME)`.

**Hỏi:** Kubelet chọn path nào?

**Đáp án:** Relative subdirectory `runner-abc` trong volume gốc, nếu biến đã được khai báo/expand hợp lệ.

### Bài 10 — `$(date)` trong subPathExpr

**Hỏi:** Có chạy lệnh `date` không?

**Đáp án:** Không. `subPathExpr` expand biến môi trường Kubernetes, không phải shell command substitution.

### Bài 11 — ConfigMap cập nhật

Một container mount `/config` toàn directory; container khác dùng `subPath` file `/etc/config.yaml`.

**Hỏi:** Sau khi ConfigMap đổi, ai thấy nội dung mới?

**Đáp án:** Full directory mount có thể cập nhật eventually; subPath file mount không tự nhận update trong running container.

### Bài 12 — Secret TLS qua subPath

Ứng dụng mount `tls.crt` và `tls.key` qua `subPath`; cert-manager cập nhật Secret.

**Hỏi:** Có thể tin certificate file trong app tự thay ngay không?

**Đáp án:** Không. SubPath mounts không nhận projected updates; cần recreate/rollout hoặc mô hình hot reload khác.

### Bài 13 — Volume sizeLimit và quota

Hai subPaths cùng một `emptyDir.sizeLimit: 100Mi`.

**Hỏi:** Có phải mỗi subPath được 100Mi?

**Đáp án:** Không. Chúng cùng tiêu thụ dung lượng của một volume.

### Bài 14 — Memory-backed emptyDir

Pod có tmpfs emptyDir 128Mi và memory limit 64Mi.

**Hỏi:** Có thể ghi đủ 128Mi mà không gặp memory pressure không?

**Đáp án:** Không đảm bảo; memory-backed data bị tính vào memory usage theo process/container accounting.

### Bài 15 — Mount che file image

Image có `/etc/app/default.yaml`, container mount ConfigMap full directory vào `/etc/app`.

**Hỏi:** File `default.yaml` có còn được nhìn thấy không?

**Đáp án:** Nội dung gốc có thể bị che bởi mount. Cần path khác hoặc file-specific mount, cùng tradeoff cập nhật.

### Bài 16 — `Permission denied` khi reader đọc

**Hỏi:** Ba thông tin nào cần lấy đầu tiên?

**Đáp án:** `id` của process; owner/group/mode của file và directories; mount flags + Pod/container securityContext.

### Bài 17 — No space left on device

Writer dùng disk emptyDir, kubelet báo DiskPressure.

**Hỏi:** Nên tăng memory limit hay phân tích tài nguyên nào?

**Đáp án:** Xem local ephemeral-storage/disk usage/emptyDir.sizeLimit và node capacity, không tăng memory limit tùy tiện.

### Bài 18 — Dữ liệu quan trọng

App lưu file người dùng vào emptyDir rồi chạy rolling update.

**Hỏi:** Hệ quả và thiết kế thay thế?

**Đáp án:** File có thể mất khi Pods thay; dùng PVC/PV, object storage hoặc hệ thống lưu trữ dữ liệu bền vững phù hợp.

### Bài 19 — Mount path không tồn tại

Container muốn file subPath dưới `/opt/application/config.yaml` nhưng image không có parent directory và runtime báo mount error.

**Hỏi:** Nên làm gì?

**Đáp án:** Sửa image/layout sao cho parent path hợp lệ hoặc mount vào đường dẫn có sẵn; không giả định runtime tự dựng chính xác mọi directory/file target.

### Bài 20 — Một container chỉ cần logs

Writer có quyền RW toàn workspace, reader chỉ cần đọc `logs`.

**Hỏi:** Vì sao `subPath: logs` kết hợp `readOnly: true` hữu ích?

**Đáp án:** Giới hạn mount view và quyền ghi qua reader mount, giảm sơ suất; nhưng không tạo security boundary tuyệt đối đối với các truy cập khác.

---

## 25. Câu hỏi tự đánh giá và đáp án

**1. `mountPath` khai báo gì?**  
Đường dẫn trong filesystem view của **container** nơi volume hoặc subPath được gắn.

**2. `volumeMounts[].name` đối chiếu với field nào?**  
`spec.volumes[].name` trong cùng Pod.

**3. Hai containers có mountPath khác nhau có thể chia sẻ file không?**  
Có nếu chúng mount cùng volume/subPath tương ứng và permissions cho phép.

**4. `emptyDir` thuộc container hay Pod?**  
Pod. Nhiều containers trong Pod có thể cùng mount.

**5. Hai Pod trên cùng node có tự dùng chung emptyDir không?**  
Không. Mỗi Pod có emptyDir riêng.

**6. Container restart có nhất thiết xóa emptyDir không?**  
Không; emptyDir có thể tồn tại qua container restart trong cùng Pod.

**7. Pod bị xóa có còn emptyDir cho Pod mới không?**  
Không. Pod mới được cấp volume tạm mới.

**8. `subPath` là absolute hay relative path?**  
Relative path **bên trong volume root**.

**9. `mountPath: /observed`, `subPath: logs` thì file volume `logs/x` ở đâu trong container?**  
`/observed/x`.

**10. Một `subPath` có volume sizeLimit riêng không?**  
Không. Nó dùng backing volume và capacity của volume gốc.

**11. `subPathExpr` dùng để làm gì?**  
Expand environment variables để chọn relative subpath trong volume.

**12. Có được khai báo `subPath` và `subPathExpr` đồng thời trong một mount không?**  
Không.

**13. `readOnly: true` ở container B có ngăn container A ghi cùng volume không?**  
Không; đó là mount flag riêng cho B.

**14. `readOnlyRootFilesystem: true` có cấm ghi mọi volumeMount không?**  
Không. Writable volume mounts vẫn có thể ghi theo quyền/capacity.

**15. File mode `0600` có được đọc bởi UID khác chỉ nhờ cùng `fsGroup` không?**  
Không tự đảm bảo. Group permission của file vẫn phải cho phép.

**16. Setgid directory giúp gì?**  
Thường giúp files/subdirectories tạo bên dưới nhận group của directory trên Linux, hỗ trợ shared group workflows.

**17. `umask 0077` có thể gây lỗi gì?**  
File mới thường mode `0600`, container khác UID không có quyền đọc/ghi dù cùng group.

**18. Cần bật privileged init container để `mkdir` trong emptyDir không?**  
Thường không nếu volume permissions/fsGroup cho phép và init chạy UID/group phù hợp.

**19. ConfigMap được mount bằng file subPath có tự cập nhật khi ConfigMap đổi không?**  
Không theo projected volume update semantics; cần Pod recreation hoặc mount strategy khác.

**20. Full ConfigMap directory mount có cập nhật ngay lập tức không?**  
Không bảo đảm ngay; kubelet sync/cache và application reload còn ảnh hưởng.

**21. EmptyDir `medium: Memory` được tính như disk-backed ephemeral-storage không?**  
Không. Nó tiêu thụ memory, có thể góp phần vào OOM/pressure.

**22. `sizeLimit` có preallocate capacity không?**  
Không.

**23. `Permission denied` và `Read-only file system` khác gì?**  
Một lỗi có thể do UID/GID/mode/ACL, lỗi kia có thể do mount/rootfs read-only; cách sửa khác nhau.

**24. `subPath` có phải một security boundary giữa hai tenant trong cùng Pod không?**  
Không. Nó chọn mount view, không thay workload/tenant isolation chính thức.

**25. `hostPath` có nên dùng thay emptyDir để share scratch giữa hai containers không?**  
Không thông thường; nó cấp đường vào node filesystem và tăng rủi ro bảo mật.

**26. `mountPropagation` có cần để reader thấy file writer ghi trong cùng emptyDir không?**  
Không. File sharing qua cùng volume không cần propagation of mount events.

**27. Mount một volume lên directory có file sẵn trong image xảy ra gì?**  
Mount có thể che các files image ở destination, không merge tự động.

**28. Shared emptyDir có thay application-level locking không?**  
Không. Đồng thời đọc/ghi vẫn cần protocol/atomic writes/locks khi cần.

**29. Vì sao Deployment rollout có thể làm mất cache?**  
Pod mới có emptyDir mới; volume tạm không theo lifecycle của Deployment.

**30. Nếu cần dữ liệu giữ sau Pod delete, chọn gì?**  
Persistent storage/PVC, object store hoặc database theo yêu cầu; không dựa vào emptyDir.

---

## 26. Checklist khi review manifest

### 26.1. Kiểm tra cấu hình volumes

| Mục | Câu hỏi |
| --- | --- |
| Volume ownership | Có đúng `spec.volumes[].name` và type không? |
| Mount selection | Mỗi container nào thật sự cần gắn volume? |
| Paths | `mountPath` tuyệt đối, tránh che thư mục hệ thống? |
| Subdirectory | `subPath` tương đối và đã được init container tạo? |
| Dynamic subPath | `subPathExpr` có env trong đúng container và không dùng cùng `subPath`? |
| Mount mode | Consumer chỉ đọc có `readOnly: true`? |
| Rootfs security | Có thể đặt `readOnlyRootFilesystem: true` và cấp scratch riêng? |
| UID/GID | `runAsUser`, `runAsGroup`, `fsGroup`, ACL/mode hợp lệ? |
| Group writes | Có cần `umask`, setgid dir và group-write permission? |
| Special filesystems | CSI driver/OS có hỗ trợ FSGroup và subPath? |
| Config/Secret | Có chấp nhận subPath không nhận automatic updates? |
| Lifetime | Dữ liệu có thể mất khi Pod bị xóa/evict không? |
| Capacity | Disk/tmpfs/ephemeral-storage/memory budget phù hợp? |
| Security | Không dùng subPath như tenant isolation hoặc hostPath workaround? |
| Concurrency | Có handoff/locking/atomic update đúng nhu cầu? |
| Observability | Có log/events/metrics để xác minh mount/capacity? |
| Recovery | Có kế hoạch rebuild cache hoặc persistence khi cần? |

### 26.2. Trình tự xác minh thực tế

```text
1. Xác nhận cluster/context và namespace
2. Đọc YAML Pod spec.volumes và từng container volumeMounts
3. Xem initContainers đã thành công và tạo path đúng type/mode
4. Xem Pod Events nếu có FailedMount/permission error
5. Trong writer: id, ls -ldn, tạo file kiểm chứng
6. Trong reader: id, ls -ldn, đọc file qua mountPath/subPath đúng
7. Thử ghi qua readOnly mount (kỳ vọng bị từ chối)
8. So full-volume view với subPath view
9. Quan sát container restart vs Pod replacement theo UID
10. Nếu ConfigMap/Secret: kiểm tra update strategy và app reload
11. Xem capacity/evictions, disk và memory usage
12. Ghi lại data lifetime và cách cleanup an toàn
```

---

## 27. Dọn dẹp namespace lab an toàn

### 27.1. Xác nhận đúng đối tượng trước khi xóa

```bash
kubectl config current-context

kubectl -n volume-mount-lab get pods

kubectl -n volume-mount-lab get configmaps

kubectl -n volume-mount-lab get persistentvolumeclaims
```

Không chỉ dựa vào `kubectl get all` để kết luận namespace trống: lệnh đó không liệt kê mọi loại tài nguyên và Secret/PVC có thể chứa dữ liệu quan trọng.

### 27.2. Xóa từng resource của bài

```bash
kubectl -n volume-mount-lab delete pod shared-files-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete pod subpath-expr-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete pod config-subpath-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete configmap mount-demo-config \
  --ignore-not-found
```

Đây là **chỉ xóa Pod/ConfigMap lab**. Một Pod với `emptyDir` bị xóa cũng làm dữ liệu tạm của Pod đó không còn; không chạy lệnh delete lên workload khác nếu chưa hiểu data lifetime.

### 27.3. Xóa namespace khi và chỉ khi hoàn toàn thuộc lab

Nếu bạn là người tạo `volume-mount-lab` và đã kiểm tra không có tài nguyên người khác hay dữ liệu cần giữ:

```bash
kubectl delete namespace volume-mount-lab
```

Không xóa namespace shared/production. Việc xóa namespace sẽ xóa mọi tài nguyên namespaced trong đó, kể cả những loại không hiển thị ở `get pods`.

### 27.4. Vì sao không phải dọn emptyDir bằng cách đăng nhập node?

Kubelet quản lý lifecycle các volumes gắn Pod. Không cần SSH vào node để xóa thủ công các thư mục kubelet nhằm dọn bài lab. Làm vậy có thể hỏng volumes của Pods khác, phá metadata và vượt qua permission/security boundary.

Nếu có sự cố orphaned volumes hoặc node disk leaks, đó là vấn đề platform/kubelet/CSI lifecycle cần xử lý theo runbook riêng, không phải cleanup từng lesson.

---

## 28. Tổng kết và tài liệu tham khảo

### 28.1. Tóm tắt quan hệ quan trọng

```mermaid
flowchart TB
    P["Pod"] --> V[("Volume workspace: emptyDir")]
    P --> C1["Writer container UID 10001"]
    P --> C2["Reader container UID 10002"]
    P --> IC["Init container: mkdir/chmod"]
    IC -->|"Mount volume root at /workspace"| V
    C1 -->|"RW mount /work"| V
    C2 -->|"RO subPath logs at /observed"| V
    V --> DIR["logs/, cache/"]
    DIR --> LOG["logs/heartbeat.txt"]
    DIR --> CACHE["cache/state.txt"]
    LOG -. "Reader sees /observed/heartbeat.txt" .-> C2
    CACHE -. "Writer sees /work/cache/state.txt" .-> C1
```

| Thuật ngữ | Điều cần nhớ |
| --- | --- |
| `spec.volumes[].name` | Tên volume ở cấp Pod |
| `volumeMounts[].name` | Tham chiếu volume được dùng bởi container |
| `mountPath` | Đường dẫn bên trong container, có thể khác ở mỗi container |
| `subPath` | Relative file/directory bên trong volume root |
| `subPathExpr` | Relative path sau khi expand container environment variables |
| `readOnly` | Mount view chỉ đọc, không khóa cả volume cho mọi containers |
| `readOnlyRootFilesystem` | Root filesystem của container RO, volume mounts có flags riêng |
| `emptyDir` | Storage tạm theo Pod, chia sẻ được giữa containers trong Pod |
| `fsGroup` | Shared group cho volume access theo support của volume driver |
| UID/GID/umask/mode | Quyết định quyền đọc/ghi file thực theo Linux filesystem |
| ConfigMap/Secret qua `subPath` | Không nhận automatic projected updates khi object đổi |
| `emptyDir.medium: Memory` | Tmpfs sử dụng memory, không persistence |
| `emptyDir.sizeLimit` | Giới hạn volume, không preallocate storage và không quota riêng mỗi subPath |
| Container restart | EmptyDir của cùng Pod thường còn |
| Pod replacement | EmptyDir mới, data cũ không được kế thừa |
| Generic/CSI ephemeral volume | Có vòng đời gắn Pod nhưng provisioning semantics khác emptyDir |
| PVC/PV | Dùng khi cần dữ liệu bền vững phù hợp storage backend |

### 28.2. Kết luận

**`mountPath` trả lời câu hỏi “container nhìn volume ở đâu?”; `subPath` trả lời “container chỉ nhìn phần nào của volume?”; `readOnly` và Linux filesystem permissions trả lời “container có thể làm gì trên view đó?”**. Nguồn dữ liệu và lifecycle lại do `spec.volumes` quyết định.

Với **`emptyDir`**, writer và reader trong **cùng Pod** có thể trao đổi file qua các `mountPath` khác nhau. Init container tạo thư mục trước, `subPath` giới hạn phạm vi mount, `fsGroup` và group permissions hỗ trợ nhiều UID cùng đọc/ghi, còn `readOnly:true` giúp consumer chỉ đọc. Nhưng **`subPath` không tạo storage mới hoặc security boundary tuyệt đối**, và `emptyDir` **không bền vững sau khi Pod bị xóa/thay**.

Khi dùng ConfigMap/Secret, đặc biệt cho cấu hình hoặc TLS credentials cần refresh, hãy nhớ **file mounted qua `subPath` không tự nhận cập nhật**. Với production, phối hợp thiết kế storage lifecycle, access permissions, resource budgets, atomic file handoff và kiểm tra end-to-end bằng `kubectl describe`, `logs`, `exec`, Pod UID, volume mount modes và event evidence.

### Tài liệu tham khảo

- [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Các loại volumes, emptyDir, `mountPath`, `subPath`, `subPathExpr`, updates của ConfigMap/Secret.
- [Configure a Pod to Use a Volume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/) — Pod volume mounts và thực hành.
- [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — ConfigMap volume mounts và subPath update behavior.
- [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — Secret mounts và xử lý credentials.
- [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `runAsGroup`, `fsGroup`, file ownership và policy.
- [Kubernetes Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/) — EmptyDir, generic ephemeral, CSI ephemeral và lifecycle.
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — Requests/limits và kubelet accounting.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container restart và Pod replacement.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Chuẩn bị workspace trước main containers.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/non-root và hostPath controls.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Trường hợp cần storage bền vững.
- [Kubernetes API Reference: Pod](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/) — Các trường `volumes`, `volumeMounts`, `securityContext`.
