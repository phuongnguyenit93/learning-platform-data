# Vòng đời dữ liệu trong lớp ghi container và trong volume của Pod

Một ứng dụng Java chạy trong Pod Kubernetes ghi tệp tạm vào `/tmp/report.json`, ghi log vào `/app/logs/service.log` và ghi một cache vào `/cache/index.db`. Khi tiến trình bị lỗi, kubelet khởi động lại container. Ứng dụng nhìn thấy một filesystem mới: tệp `/tmp/report.json` có thể đã biến mất. Nhưng nếu `/cache` là một volume `emptyDir` được gắn vào Pod thì nội dung cache có thể vẫn còn sau **lần khởi động lại container trong cùng Pod**. Khi Pod bị xóa và controller tạo **Pod thay thế**, `emptyDir` lại bắt đầu từ đầu.

Ba tình huống trên dễ gây nhầm vì chúng đều xảy ra “trong Pod”, nhưng thuộc **những vòng đời khác nhau**:

- **Lớp ghi container (container writable layer):** phần filesystem có thể ghi của **một instance container**, nằm trên image layers bất biến theo mô hình copy-on-write thường gặp. Không nên trông chờ dữ liệu này sống qua lần container bị tạo lại.
- **Volume `emptyDir`:** một vùng lưu trữ tạm thời được tạo **cho một Pod cụ thể**. Các container trong Pod có thể gắn cùng volume để chia sẻ tệp. Nó thường tồn tại qua các lần container crash/restart **khi Pod vẫn là Pod đó**, nhưng dữ liệu không còn khi Pod bị xóa/evict.
- **Lưu trữ bền vững qua Pod thay thế:** cần thiết kế PVC/PV, external database, object storage hoặc cơ chế bền vững tương ứng; một volume tạm không tự có tính chất này.

Bài thuộc chương **Volume tạm thời** của mô-đun điều phối Kubernetes: từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Trọng tâm là nắm **ranh giới của container instance, Pod và storage backend** để triển khai, cập nhật, giám sát, khắc phục sự cố workload theo trạng thái mong muốn và vận hành an toàn.

Sau bài học, bạn sẽ có thể:

- Phân biệt **read-only image layers**, **container writable layer** và volume được mount vào container.
- Giải thích đúng dữ liệu còn hay mất sau **process crash, container restart, Pod deletion/replacement, eviction và node failure**.
- Dùng `emptyDir` làm workspace/cache/buffer hoặc chỗ trao đổi tệp giữa init container, app container và sidecar.
- So sánh `emptyDir: {}` dùng node local storage với `emptyDir.medium: Memory` dùng tmpfs.
- Hiểu resource `ephemeral-storage`, `emptyDir.sizeLimit`, container memory limit, `DiskPressure`, eviction và OOM.
- Phân biệt volume tạm của Pod với ConfigMap/Secret/projected, CSI ephemeral, generic ephemeral volume và PVC bền vững.
- Chạy lab an toàn chứng minh **file trong lớp ghi container mất sau restart nhưng file trong `emptyDir` vẫn còn**, rồi chứng minh `emptyDir` mới khi Pod bị xóa/tạo lại.
- Xác định nơi lưu phù hợp cho log, cache, tệp trung gian, session, database và dữ liệu ứng dụng quan trọng.

## 1. Ba lớp dữ liệu nhìn từ một container

Khi chạy một container, đường dẫn trong container thường có thể được cung cấp bởi **image filesystem** và **các volume mount**. Cùng một đường dẫn tuyệt đối có thể mang ngữ nghĩa lưu trữ khác nhau tùy có volume được mount vào đó hay không.

~~~mermaid
flowchart TD
    I["Container image:<br/>các lớp image chỉ đọc"] --> W["Container root filesystem:<br/>lớp ghi riêng của instance"]
    W --> F1["/tmp/report.json<br/>không có volume mount"]
    W --> M["Mount point /work"]
    M --> V["emptyDir của Pod<br/>shared workspace/cache"]
    P["Pod UID, node và volume spec"] --> V
    C2["Container thứ hai trong cùng Pod"] -->|"mount cùng volume"| V
    X["PVC / external store"] -.->|"khi cần bền vững"| M
~~~

Trong sơ đồ:

- `/tmp/report.json` nằm trong **lớp ghi container** nếu không có volume mount bao phủ đường dẫn đó.
- `/work/output.json` nằm trong **volume** nếu Pod khai báo `volumeMount.mountPath: /work`.
- Một container khác gắn **cùng volume name** có thể đọc/ghi dữ liệu dùng chung (tùy quyền filesystem và tùy chọn `readOnly`).
- PVC là một ví dụ nguồn volume khác; không có nghĩa mọi volume có mount đều là `emptyDir`.

**Mount che khuất nội dung image ở cùng đường dẫn.** Nếu image đã chứa `/app/data/default.json` nhưng bạn mount `emptyDir` vào `/app/data`, nội dung image ở vị trí đó không tự được copy sang `emptyDir` và có thể không còn nhìn thấy tại mount point. Ứng dụng cần quy trình seed dữ liệu thích hợp, chẳng hạn init container copy từ một đường dẫn không bị che vào volume.

### 1.1. Một câu hỏi quyết định: path đó thực sự thuộc nguồn lưu nào?

Ví dụ app ghi:

~~~java
// Minh họa mã ứng dụng, không chạy trực tiếp trong bài lab
Files.writeString(Path.of("/work/result.txt"), "job complete");
~~~

Nếu Pod không mount volume tại `/work`, file được tạo trong root filesystem của container nếu có quyền ghi. Nếu Pod mount `emptyDir` ở `/work`, file thuộc **volume của Pod**. Nếu Pod mount PVC ở đó, vòng đời lưu trữ phụ thuộc PVC/PV và backend. **Chỉ nhìn câu lệnh ghi file không đủ kết luận dữ liệu có sống qua restart hay không.**

### 1.2. Bảng phạm vi tồn tại

| Nơi lưu | Ai dùng dữ liệu đó? | Khi container được tạo lại trong cùng Pod | Khi Pod bị xóa/thay thế | Có phù hợp cho dữ liệu cần giữ lâu dài? |
| --- | --- | --- | --- | --- |
| Container writable layer, không có mount | Instance container tương ứng | **Không được bảo đảm**, thường mất các thay đổi | Mất cùng instance cũ | **Không** |
| `emptyDir` trên node | Container trong cùng Pod có mount | **Thường còn** khi vẫn là cùng Pod | **Bị dọn**, Pod mới có volume mới | **Không** |
| `emptyDir.medium: Memory` | Các container cùng Pod có mount | Còn trong cùng Pod khi bộ nhớ/node vẫn hoạt động | **Bị dọn**; reboot/node failure càng không thể trông chờ | **Không** |
| ConfigMap/Secret/projected mount | Container có mount, thường read-only | Nguồn API còn; mount được tái tạo/cập nhật theo cơ chế loại volume | Mount Pod bị dọn nhưng ConfigMap/Secret có thể vẫn tồn tại | **Không dùng làm writable app data** |
| Generic ephemeral volume | Pod dùng PVC được tạo theo template | Có thể tồn tại qua container restart trong cùng Pod | PVC được thiết kế bị xóa theo owner Pod, backend phụ thuộc reclaim policy | **Không dùng như PVC sống độc lập** |
| PVC/PV thông thường | Pod có quyền gắn volume, theo access modes | Thường có thể gắn lại | PVC có thể tiếp tục tồn tại qua Pod thay thế theo quản lý riêng | **Có thể**, nếu backend và backup đáp ứng |
| Database/object storage bên ngoài | Nhiều instance theo thiết kế hệ thống | Không gắn chặt container | Không gắn chặt Pod | **Có thể**, theo durability/replication/backup |

“Thường còn” trong bảng là **ngữ nghĩa vòng đời bình thường**, không phải lời hứa dữ liệu sẽ sống sót qua hỏng node, mất ổ đĩa, thao tác xóa hoặc thảm họa. Ngay cả PVC cũng cần bảo đảm dữ liệu và backup ở tầng backend.

## 2. Container writable layer: một instance ghi lên image như thế nào?

Image container được phân phối qua các lớp filesystem thường ở dạng **chỉ đọc**. Container runtime tạo lớp ghi riêng để tiến trình có thể tạo/sửa/xóa các file **không nằm trong volume mount**. Trên Linux, nhiều môi trường dùng OverlayFS hoặc cơ chế snapshotter tương tự; implementation cụ thể có thể khác theo runtime, OS và node.

~~~text
Image layers (read-only)
  /usr/bin/java
  /app/app.jar
  /etc/app/default.properties
           +
Container writable layer (instance riêng)
  /tmp/report.json
  /app/logs/local.log
  /etc/app/runtime.properties (nếu ứng dụng sửa được)
           =
Root filesystem mà process nhìn thấy
~~~

Nếu image có `/etc/app/default.properties` và ứng dụng chỉnh file đó ở runtime, hệ thống filesystem có thể dùng cơ chế **copy-on-write** để lưu bản thay đổi trong lớp ghi riêng. **Image gốc không bị sửa**, và Pod/container khác tạo từ cùng image không tự nhìn thấy thay đổi của instance này.

### 2.1. Lớp ghi thuộc container, không phải Pod-wide shared directory

Một Pod có container `app` và `sidecar`. Mỗi instance container có root filesystem/lớp ghi riêng:

~~~text
Pod payment-worker
  container app:
    /tmp/app-only.txt        ← lớp ghi của app
  container sidecar:
    /tmp/app-only.txt        ← không tự nhìn thấy file app

  emptyDir shared-data:
    app mount:     /work
    sidecar mount: /shared
    → /work/result.json và /shared/result.json trỏ cùng dữ liệu
~~~

Các container trong Pod **có thể chia sẻ network namespace**, nhưng **không vì thế chia sẻ writable root filesystem**. Chia sẻ file phải khai báo volume mount hoặc dùng phương thức trao đổi khác.

### 2.2. Tạo lại container làm mất gì?

Khi tiến trình chính của container dừng và `restartPolicy` cho phép, kubelet có thể khởi chạy một **container instance mới** trong **cùng Pod object**. Thay đổi trước đó trong writable layer của instance cũ **không được giữ như state của instance mới**.

Ví dụ:

~~~text
Lần chạy container #1:
  tạo /tmp/runtime-token.txt
  tạo /work/job-state.txt  (/work mount emptyDir)
  tiến trình exit 42

Kubelet restart container trong cùng Pod:
  /tmp/runtime-token.txt  → không còn từ instance cũ
  /work/job-state.txt     → còn trong emptyDir của Pod
~~~

Hành vi này là lý do ứng dụng không nên đặt **dữ liệu cần khôi phục** trong `/tmp` của root filesystem rồi kỳ vọng kubelet restart giúp giữ file.

### 2.3. restartPolicy chi phối có restart hay không, không tạo durability

| `restartPolicy` | Khi process kết thúc | Điều đáng nhớ về writable layer |
| --- | --- | --- |
| `Always` | Kubelet có thể khởi chạy container lại khi Pod còn được quản lý | Container mới không thừa hưởng writable layer của instance trước |
| `OnFailure` | Container có thể được khởi động lại khi kết thúc thất bại | Không biến file trong container thành bền vững |
| `Never` | Container không được restart tự động trong Pod đó | File vẫn gắn với instance/lifecycle, không thành storage bền vững |

Các controller như Deployment, Job hoặc StatefulSet có thể **tạo Pod thay thế** theo quy tắc riêng; đó là sự kiện khác với restart container và có ảnh hưởng lớn hơn đối với `emptyDir`.

### 2.4. readOnlyRootFilesystem chặn ghi vào lớp root, không chặn volume ghi

Kubernetes có thể cấu hình:

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

Tùy chọn này làm root filesystem của container thành **read-only**, nhưng volume mount ghi được vẫn có thể dùng làm workspace được chỉ định:

~~~yaml
volumeMounts:
  - name: workspace
    mountPath: /work
volumes:
  - name: workspace
    emptyDir: {}
~~~

Đây là mẫu bảo mật hữu ích: **không cho ứng dụng ghi tùy tiện vào image-root**, chỉ cấp những mount cần thiết cho cache/temp. Nhưng ứng dụng có thể cần các thư mục `/tmp`, `/var/run` hoặc path riêng; nếu không mount đúng, nó có thể lỗi `Read-only file system`. Phải kiểm tra nhu cầu và quyền truy cập thật.

## 3. emptyDir: volume được tạo cho Pod và ban đầu trống

`emptyDir` là một volume **tạm thời** được Kubernetes tạo khi Pod được gán và chuẩn bị trên node. Nó bắt đầu rỗng đối với Pod mới, trừ khi một container (thường là init container) ghi dữ liệu vào đó.

Manifest cấu trúc:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cache-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir: {}
~~~

Ở đây:

- `spec.volumes[]` khai báo **nguồn volume của Pod**.
- `volumeMounts[].name` nối container với volume cùng tên.
- `mountPath: /work` là đường dẫn mà container nhìn thấy.
- `emptyDir: {}` sử dụng phương tiện lưu trữ node thích hợp theo cấu hình kubelet; nó **không phải PVC, không tự được backup và không có RPO/RTO**.

### 3.1. Cùng một Pod, nhiều container có thể dùng cùng volume

~~~yaml
spec:
  volumes:
    - name: shared
      emptyDir: {}
  containers:
    - name: producer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo ready > /shared/status.txt; sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /shared
    - name: consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: shared
          mountPath: /data
          readOnly: true
~~~

Consumer có thể đọc `/data/status.txt` sau khi producer tạo file (nếu quyền file cho phép). Consumer mount **read-only** có thể đọc nhưng không sửa volume theo mount đó. Một volume được dùng chung **không tự tạo khóa file, transaction, thứ tự ghi hay cơ chế chống race**. Nếu nhiều container cùng ghi một file, ứng dụng cần synchronization, atomic rename hoặc protocol dữ liệu phù hợp.

### 3.2. Init container làm bước khởi tạo dữ liệu

Một mẫu phổ biến:

~~~mermaid
flowchart LR
    INIT["Init container: seed/configure"] -->|"ghi /seed"| V["emptyDir của Pod"]
    V -->|"mount cùng volume"| APP["App container: sử dụng dữ liệu"]
    APP -->|"ghi kết quả"| V
    V -->|"mount readOnly"| SIDE["Sidecar: đọc kết quả"]
~~~

Init container kết thúc trước app container thông thường, nhưng **volume vẫn thuộc Pod**, không thuộc tuổi thọ riêng của init container. Do đó app có thể đọc dữ liệu init đã ghi. Khi Pod bị thay thế, init container của Pod mới chạy lại và chuẩn bị **volume mới**.

### 3.3. Tên volume giống nhau ở hai Pod không có nghĩa dùng chung

Hai Pod đều khai báo:

~~~yaml
volumes:
  - name: scratch
    emptyDir: {}
~~~

**Không phải cùng một volume.** `emptyDir` là vùng dữ liệu theo **từng Pod**, ngay cả khi hai Pod chạy trên cùng node, cùng namespace và đặt giống tên volume. Tên chỉ liên kết `volumeMounts` với `volumes` **trong cùng Pod spec**.

Nếu hai replica của Deployment cần chia sẻ dữ liệu bền vững, phải có hệ thống lưu trữ hoặc protocol ứng dụng thích hợp. `emptyDir` không sao chép và không cung cấp shared filesystem giữa các Pod.

## 4. Chính xác khi nào dữ liệu còn, khi nào mất?

Điểm quyết định là bạn có **còn cùng Pod instance/UID hay không**, có còn cùng container instance không, và node/storage có còn hoạt động không.

### 4.1. Bảng tình huống vòng đời

| Sự kiện | Container writable layer | `emptyDir` của Pod hiện tại | Điều nên kiểm tra |
| --- | --- | --- | --- |
| Tiến trình ghi file rồi vẫn chạy | File còn trong instance | File còn trong Pod | Path có mount hay không; quyền ghi |
| Container process crash, kubelet restart trong **cùng Pod** | **Không trông chờ giữ file** | **Giữ nội dung** theo ngữ nghĩa Pod volume bình thường | Pod UID không đổi, `restartCount` tăng |
| Liveness probe khiến container restart | Container mới, writable layer cũ không thành state mới | Cùng emptyDir khi Pod không đổi | Logs `--previous`, probe events |
| App container restart, sidecar vẫn chạy | App layer cũ mất; sidecar layer riêng không tự thay đổi | Volume dùng chung còn | Mount permissions và file synchronization |
| Init container đã ghi xong | Init layer không được chia sẻ với app | File trong emptyDir được app đọc | Phải ghi đúng mount |
| Deployment RollingUpdate tạo Pod mới | Instance container mới | **emptyDir mới** cho Pod mới | Pod name/UID mới, Service endpoints thay đổi |
| Pod bị xóa rồi tạo lại **cùng tên** | Lớp ghi mới | **emptyDir mới**, dữ liệu Pod cũ bị dọn | `metadata.uid` khác |
| Pod bị eviction do node pressure | Không bảo đảm giữ lại | **Bị dọn khi Pod bị evict/xóa** | `reason=Evicted`, Events, node pressure |
| Pod scale về 0 rồi scale lại | Container instances mới | Volumes mới | Controller replicas, Pod UIDs |
| Node reboot rồi kubelet quay lại | Container có thể được tạo lại | **Không bảo đảm sống sót như dữ liệu bền vững**; disk và memory khác nhau | Node health, volume medium, Pod lifecycle |
| Node/ổ đĩa mất hoàn toàn | Không | Không | Recovery từ nguồn bên ngoài |

**Đừng viết “restart Pod” như thể đó là một thao tác nguyên tử.** Kubernetes có **restart container trong Pod hiện tại** và **thay thế Pod bằng Pod mới**. Một Pod không “di chuyển nguyên vẹn emptyDir” sang node khác khi scheduler chọn lại node; controller thường tạo Pod thay thế và vùng lưu của Pod cũ không được mang theo.

### 4.2. Pod UID quan trọng hơn việc nhìn tên Pod

~~~text
Pod name: worker-0
Pod UID:  1111-...
emptyDir: vùng dữ liệu theo Pod UID cũ

Xóa Pod → tạo Pod mới cũng tên worker-0
Pod UID:  2222-...
emptyDir: một vùng dữ liệu mới
~~~

Điều này đặc biệt quan trọng với StatefulSet. Pod có thể có danh tính tên/ordinal ổn định như `db-0` nhưng khi object Pod được tạo lại, `emptyDir` **không giữ dữ liệu như PVC của StatefulSet**.

### 4.3. Node reboot có phải ngoại lệ giữ dữ liệu?

`emptyDir` dùng node local disk có thể có file còn ở storage sau một số kiểu khởi động lại node/kubelet và quá trình khôi phục Pod trên **cùng node**, nhưng **không nên coi đó là cam kết** cho dữ liệu cần giữ. Tùy Pod có được khôi phục hay bị thay thế, node filesystem có giữ dữ liệu không và kubelet có dọn volume không.

Với `emptyDir.medium: Memory`, dữ liệu nằm ở tmpfs/memory và **không nên mong đợi sống qua node reboot**. Để đảm bảo durability qua node failure hoặc Pod replacement, dùng storage bền vững và backup phù hợp.

### 4.4. Eviction khác restart container thông thường

Khi node thiếu bộ nhớ/disk hoặc có điều kiện pressure, kubelet có thể **evict Pod**. Controller như Deployment sẽ tạo Pod mới; `emptyDir` của Pod bị evict không được chuyển sang Pod thay thế.

Đừng nhầm:

~~~text
Container restart: Pod UID giữ nguyên → emptyDir thường giữ nguyên
Pod eviction: Pod lifecycle kết thúc → emptyDir bị dọn → Pod mới volume mới
~~~

Đây là lý do `emptyDir` phù hợp cho cache **có thể dựng lại**, không phù hợp làm nơi duy nhất chứa transaction hoặc kết quả Job chưa được xuất ra ngoài.

## 5. Chọn đúng nơi lưu theo tính chất dữ liệu

| Dữ liệu | Nơi lưu khuyến nghị | Vì sao |
| --- | --- | --- |
| Scratch files của một bước tính toán có thể chạy lại | `emptyDir` hoặc writable layer rất nhỏ nếu không cần chia sẻ | Có thể tạo lại sau Pod replacement |
| File tạm cần chuyển từ init container sang app container | `emptyDir` | Các container có mount chung |
| Sidecar đọc output do app đang ghi | `emptyDir` + đồng bộ dữ liệu/permissions | Volume chung trong cùng Pod |
| Cache chỉ có giá trị tăng tốc, cache miss được | `emptyDir` với quota/capacity plan | Mất cache không mất dữ liệu nghiệp vụ |
| Temporary upload trong quá trình xử lý HTTP | `emptyDir` có giới hạn, TTL và cleanup | Dữ liệu có thể mất khi Pod bị thay thế; cần thiết kế resume nếu cần |
| Log runtime container | stdout/stderr + hệ thống thu thập log | Không phụ thuộc file trên root layer hay emptyDir như nguồn log lâu dài |
| Log file cần truy cập từ sidecar tạm thời | `emptyDir`, đồng thời đẩy log ra hệ thống tập trung | Không coi emptyDir là lưu trữ log bền vững |
| Session đăng nhập quan trọng | External session store hoặc giải pháp stateless đã thiết kế | Pod bị thay thế vẫn giữ phiên theo yêu cầu |
| Database data/WAL | PVC/backend storage bền vững + replication/backup | `emptyDir` không đảm bảo durability |
| Kết quả Job cần giữ sau khi Job hoàn tất/xóa Pod | Object storage, PVC hoặc API bên ngoài | Job Pod và emptyDir có thể bị dọn |
| Dữ liệu huấn luyện hoặc tệp lớn tái sử dụng giữa các Pod | PVC/object storage/cache phân tán | Không sao chép emptyDir qua Pod |
| Secret và cấu hình | Secret/ConfigMap/projected/secret store được bảo vệ | Không viết credential bền vững vào writable layer tùy ý |

### 5.1. Log là trường hợp gây nhầm nhiều

Container runtime và kubelet thường thu thập **stdout/stderr**, còn ứng dụng có thể tự ghi log file. Một file `/app/logs/audit.log` trong writable layer **không phải nguồn lưu trữ audit bền vững**, và `emptyDir` cũng không giải quyết vấn đề khi Pod bị xóa.

Nếu logs có nghĩa vụ lưu giữ, cần hệ thống thu thập/xử lý log, retention, kiểm soát truy cập và xác minh delivery. `kubectl logs --previous` có thể giúp đọc log container trước trong cùng Pod khi log còn lưu, nhưng **không phải backup API** và không đảm bảo logs tồn tại vô thời hạn.

### 5.2. Cache cần chiến lược cold start

Cache trong `emptyDir` vẫn có thể tồn tại sau crash/restart của app container, giúp giảm thời gian warm-up. Nhưng khi Deployment rollout hoặc Pod eviction, cache bị mất. Vì vậy cần:

- Giới hạn tổng dung lượng.
- TTL hoặc chính sách thay thế file cũ.
- Kiểm tra checksum/version của cache.
- Có thể dựng lại từ nguồn tin cậy.
- Không giữ duy nhất kết quả chưa commit trong cache.
- Đo cold-start latency, đặc biệt khi autoscaler tạo nhiều Pod cùng lúc.

**Cache có thể mất là nguyên tắc thiết kế**, không chỉ là khả năng kỹ thuật.

## 6. emptyDir trên disk và Memory: cùng vòng đời Pod, khác tài nguyên

Một Pod có thể dùng `emptyDir` mặc định hoặc chỉ định `medium: Memory`:

~~~yaml
volumes:
  - name: disk-scratch
    emptyDir:
      sizeLimit: 256Mi
  - name: ram-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
~~~

### 6.1. emptyDir mặc định: node local storage

`emptyDir: {}` dùng storage trên node theo cấu hình kubelet/container runtime, thường là local disk/SSD. Nó dùng tốt cho tệp tạm tương đối lớn, nhưng:

- Không tự replicate qua node.
- Có thể góp phần gây **DiskPressure**, dẫn tới eviction.
- Tốc độ/độ bền phụ thuộc node storage và filesystem.
- `sizeLimit` không phải một reservation của ổ đĩa và không bảo đảm sẵn lượng trống đó.
- Việc kubelet đo/enforce usage phụ thuộc cấu hình storage accounting và filesystem layout.

### 6.2. emptyDir.medium: Memory là tmpfs

`medium: Memory` tạo volume **tmpfs** (trên Linux) do bộ nhớ hỗ trợ; dữ liệu có thể nhanh cho tệp nhỏ nhưng tiêu thụ memory. Khi container ghi tệp vào tmpfs, dung lượng đó được tính vào **memory usage** của container tương ứng theo cơ chế accounting của node/cgroups. Có thể dẫn tới OOM hoặc memory eviction ngay cả khi lượng RAM “ứng dụng heap” thấp.

~~~text
Container JVM:
  heap:           400Mi
  native memory:  120Mi
  tmpfs writes:   200Mi
  other usage:     50Mi
             ----------------
  memory pressure ≈ 770Mi (minh họa)

memory limit: 700Mi → có nguy cơ OOM
~~~

**Ví dụ tính toán chỉ minh họa**, không phải cách kubelet cgroups tính chính xác mọi thành phần. Trong Java, nhớ tính cả heap, metaspace, direct buffers, thread stacks, code cache và tmpfs khi đặt memory limit.

### 6.3. So sánh nhanh

| Tiêu chí | `emptyDir: {}` | `emptyDir.medium: Memory` |
| --- | --- | --- |
| Medium điển hình | Local disk/storage do node cung cấp | tmpfs/memory |
| Vòng đời | Cùng Pod, dọn khi Pod kết thúc | Cùng Pod, dọn khi Pod kết thúc |
| Chia sẻ giữa containers cùng Pod | Có | Có |
| Tiêu hao resource chính | Local ephemeral-storage/disk pressure | Memory/cgroup pressure |
| Node reboot | Không đảm bảo giữ dữ liệu | Không nên mong đợi giữ dữ liệu |
| Có thể sử dụng sizeLimit? | Có, phụ thuộc giới hạn và enforcement | Có, nhưng vẫn phải tính memory limit |
| Dùng cho database lâu dài? | Không | Không |
| Dùng cho cache nhỏ, có thể mất | Có | Có, khi memory budget phù hợp |

**Đừng dùng tmpfs để “tránh quota disk” mà không đánh giá RAM.** Dùng memory-backed emptyDir không biến workload thành “không dùng tài nguyên”; nó chuyển kiểu pressure có thể dẫn tới OOM/eviction.

## 7. Giới hạn tài nguyên local ephemeral storage

Kubernetes có resource `ephemeral-storage` dùng trong requests/limits của container. Local ephemeral-storage usage có thể bao gồm **container writable layers, local container logs và disk-backed emptyDir**, tùy cơ chế accounting và filesystem layout của node.

Ví dụ Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-budget-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 64Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 128Mi
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 64Mi
~~~

Đây là **manifest ví dụ**, không phải bài stress test. Các mục tiêu:

- `requests.ephemeral-storage` giúp scheduler tính lượng storage yêu cầu trên node khi khả năng hỗ trợ phù hợp.
- `limits.ephemeral-storage` thể hiện giới hạn local ephemeral storage của container, có thể dẫn tới eviction khi usage vượt mức được giám sát.
- `emptyDir.sizeLimit` giới hạn lượng dữ liệu của **volume** theo cơ chế kubelet tương ứng.
- Limit của `emptyDir` **không bao gồm** mọi writable layer/log ngoài volume.

### 7.1. Requests khác limits và sizeLimit

| Trường | Đối tượng | Vai trò |
| --- | --- | --- |
| `resources.requests.ephemeral-storage` | Container; cộng theo quy tắc scheduler Pod | Lập lịch trên node có đủ ephemeral capacity theo requests |
| `resources.limits.ephemeral-storage` | Container; chịu kiểm tra usage/Pod tổng tương ứng | Hạn chế local ephemeral storage được sử dụng |
| `emptyDir.sizeLimit` | Một volume emptyDir | Hạn mức mong muốn cho volume cụ thể |
| `resources.limits.memory` | Container | Hạn mức memory; tmpfs emptyDir có thể tính vào memory |
| Node `allocatable.ephemeral-storage` | Node | Resource khả dụng cho scheduler khi được khai báo/đo phù hợp |

**sizeLimit không cấp sẵn 64Mi ổ đĩa.** Nếu node đã đầy, Pod có thể gặp lỗi ghi hoặc eviction trước khi đạt mức giới hạn được cấu hình.

### 7.2. Tổng usage vượt limits có thể gây eviction

Kubelet theo dõi local ephemeral-storage usage và có thể evict Pod nếu:

- Usage trên writable layer/log của một container vượt limit tương ứng.
- Tổng usage ephemeral của Pod (bao gồm những emptyDir trên disk theo accounting) vượt mức giới hạn tổng hợp liên quan.
- Node gặp storage pressure dù Pod riêng lẻ chưa vượt limit.

**Eviction là sự kiện ở cấp Pod**, khác một container bị restart do process crash. Sau eviction, dữ liệu `emptyDir` của Pod cũ không đi cùng Pod thay thế.

### 7.3. Accounting có giới hạn thực tế

Mức độ đo/enforce phụ thuộc cấu hình filesystem, split image/containers filesystem, quota tracking và phiên bản kubelet. File đã xóa nhưng còn được process mở, mounted filesystems hoặc storage không nằm trong phạm vi đo có thể khiến dashboard khác kết quả ghi đĩa thật.

**Không dùng limits.ephemeral-storage như “disk quota chính xác tuyệt đối” cho mọi kiểu filesystem.** Kết hợp monitoring node filesystem/Pod usage, log rotation, cleanup và load tests hợp lệ.

### 7.4. Trường hợp Java app ghi temp quá nhiều

Ứng dụng Java có thể tạo nhiều file tại:

~~~text
java.io.tmpdir  → thường /tmp
multipart upload buffer
report export  → /app/export
batch intermediate files
application file logs
embedded cache / local index
~~~

Để điều phối an toàn:

1. Xác định path và cách nó được map tới writable layer hay volume.
2. Chuyển temp/cache phù hợp sang `emptyDir` có sizeLimit.
3. Cân đối `ephemeral-storage` requests/limits với thực tế workload và node capacity.
4. Nếu dùng memory-backed volume, tính vào memory budget (không chỉ Java heap).
5. Cấu hình cleanup và giới hạn tuổi thọ file.
6. Xuất kết quả cần giữ sang PVC/object storage trước khi đánh dấu Job thành công.

Không giải quyết triệt để disk pressure bằng tăng limit vô hạn; làm vậy có thể chuyển rủi ro sang toàn node.

## 8. Mount, quyền truy cập và tính nhất quán dữ liệu giữa container

Volume được chia sẻ trong Pod **không tự vô hiệu hóa filesystem permissions**. Kết nối giữa app và sidecar thường vấp `Permission denied` vì UID/GID, securityContext hoặc mount readOnly khác nhau.

### 8.1. fsGroup hỗ trợ quyền truy cập nhóm

Ví dụ:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  volumes:
    - name: shared
      emptyDir: {}
~~~

`fsGroup` có thể giúp kubelet điều chỉnh ownership/quyền nhóm cho volume được hỗ trợ, để các container non-root dùng chung. Tuy nhiên nó không thay thế Unix file permissions/SELinux và không bảo đảm mọi CSI driver xử lý giống nhau. Các tiến trình vẫn phải tạo tệp với mode và ownership mà consumer có thể đọc.

### 8.2. Mount readOnly và readOnlyRootFilesystem khác nhau

~~~yaml
containers:
  - name: reader
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: shared
        mountPath: /shared
        readOnly: true
~~~

- `readOnlyRootFilesystem: true` không cho process sửa **root filesystem của container**.
- `volumeMounts[].readOnly: true` không cho process ghi qua **mount cụ thể**.
- Một container khác vẫn có thể gắn **cùng volume** với quyền ghi, nếu thiết kế cho phép.
- Nếu app cần tệp tạm, tạo mount writable **riêng và hẹp**, thay vì nới toàn root filesystem chỉ vì một path.

### 8.3. Đừng dùng volume như hàng đợi đáng tin cậy giữa microservices

Hai container cùng Pod có thể dùng `emptyDir` làm trao đổi tệp với protocol rõ ràng, ví dụ:

~~~text
writer:
  ghi file /shared/task-123.tmp
  flush/close và đổi tên atomically thành /shared/task-123.ready

reader:
  chỉ xử lý file .ready
  ghi marker xử lý hoặc xác nhận hoàn tất
~~~

Đây chỉ là **ví dụ kỹ thuật**, không phải transactional queue thực thụ. Khi Pod bị xóa, cả hai cùng mất workspace; không có cross-Pod replication, deduplication, quorum hoặc durability. Với giao dịch quan trọng, chọn message broker hoặc durable store thích hợp.

## 9. Các loại volume cũng có vòng đời Pod nhưng không giống writable emptyDir

Trong chương **Volume tạm thời**, cần phân biệt **lifetime của mount** với **lifetime của nguồn dữ liệu**. Một volume được mount vào Pod có thể tạm thời ở góc nhìn Pod, nhưng dữ liệu gốc có thể do API/CSI/PVC quản lý theo vòng đời khác.

### 9.1. ConfigMap, Secret, DownwardAPI và projected volume

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-projection-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: app-config
          mountPath: /etc/app-config
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: sample-app-config
~~~

Ở đây ConfigMap `sample-app-config` **phải tồn tại trong cùng namespace** và volume được dùng làm cấu hình, **không phải vùng writable scratch**. ConfigMap/Secret/projected/DownwardAPI có các cập nhật và giới hạn riêng:

- Nguồn ConfigMap/Secret là **API object**, có thể tiếp tục tồn tại dù Pod bị xóa.
- Mount được kubelet tạo cho Pod; trong cách dùng thông thường, dữ liệu cấu hình được trình bày **read-only**.
- Thay đổi ConfigMap/Secret có thể được phản ánh vào volume **bất đồng bộ**, tùy cơ chế và thời gian đồng bộ kubelet.
- Nếu dùng `subPath` để mount một file riêng từ ConfigMap/Secret, cập nhật nguồn **không tự cập nhật vào container theo cách volume mount thông thường**.
- Secret chứa dữ liệu nhạy cảm cần RBAC/encryption at rest/rotation; không in nội dung Secret để chứng minh volume còn dữ liệu.
- Một projected volume có thể kết hợp nhiều nguồn như Secret, ConfigMap, DownwardAPI và ServiceAccount token projection, với điều kiện/chính sách cụ thể.

**Không đặt dữ liệu ứng dụng cần ghi vào ConfigMap/Secret volume và kỳ vọng nó lưu file mới.** Nếu app muốn đọc cấu hình rồi chỉnh dữ liệu tạm, có thể dùng init container copy template vào `emptyDir` rồi ghi vào `emptyDir`.

### 9.2. CSI ephemeral volumes

Một số CSI driver hỗ trợ **inline CSI ephemeral volume**. Pod khai báo driver/thuộc tính volume theo API CSI, kubelet làm việc với driver để cung cấp volume gắn với Pod lifecycle.

~~~yaml
# Đoạn volumes minh họa; driver ví dụ KHÔNG CÓ THẬT
volumes:
  - name: scratch-csi
    csi:
      driver: ephemeral.example.invalid
      volumeAttributes:
        mode: scratch
~~~

Tính năng chỉ hoạt động khi **CSI driver thích hợp đã cài và công bố hỗ trợ**. API chấp nhận biểu diễn CSI không có nghĩa driver `ephemeral.example.invalid` tồn tại. Driver quyết định medium, quyền mount, giới hạn và cleanup thực tế; **không tự suy rằng “ephemeral” có nghĩa dữ liệu đã được xóa an toàn khỏi mọi backend**.

### 9.3. Generic ephemeral volumes

Generic ephemeral volume khai báo **PVC template ngay trong Pod**; cơ chế Kubernetes tạo một PVC có owner reference tới Pod để sử dụng dynamic provisioning/binding tương tự một PVC thông thường:

~~~yaml
# Đoạn volumes minh họa, cần StorageClass phù hợp
volumes:
  - name: temporary-claim
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_EPHEMERAL_STORAGE_CLASS
          resources:
            requests:
              storage: 1Gi
~~~

Tính chất:

- **Pod lifecycle:** PVC do generic ephemeral volume tạo được liên kết với Pod và được thiết kế xóa khi Pod bị xóa.
- **Trong cùng Pod:** PVC/volume có thể tồn tại qua container restart giống các volume Pod khác, miễn các điều kiện volume/backend còn hoạt động.
- **Khi Pod bị xóa:** PVC có owner reference tới Pod có thể bị garbage-collect; backend PV sẽ được xử lý theo **reclaim policy** và CSI provisioner. Một PV hoặc dữ liệu backend có thể vẫn còn nếu `Retain` hoặc cleanup thất bại.
- **Lưu trữ/capacity:** generic ephemeral volume có thể dùng storage provisioning/topology giống PVC, và phụ thuộc StorageClass/CSI/controller tương ứng.

**Không coi generic ephemeral PVC là một PVC độc lập sống qua việc xóa Pod.** Ngược lại, cũng **không coi việc PVC bị xóa là bằng chứng dữ liệu vật lý đã bị xóa an toàn**; cần kiểm tra backend retention/reclaim và chính sách security.

### 9.4. So sánh các nhóm ephemeral

| Loại | Nguồn dữ liệu | Tạo khi nào / gắn với ai | Đặc tính cần nhớ |
| --- | --- | --- | --- |
| `emptyDir` | Node local disk hoặc tmpfs | Khi Pod được chuẩn bị trên node | Chia sẻ giữa containers, mất khi Pod kết thúc |
| ConfigMap/Secret/projected | API object/token/metadata | Mount theo Pod; nguồn có vòng đời riêng | Chủ yếu read-only, không phải writable app data |
| CSI ephemeral | CSI driver cung cấp | Pod/driver lifecycle | Phụ thuộc driver support và cleanup |
| Generic ephemeral | PVC được tạo từ template của Pod | PVC owner Pod | Xóa cùng Pod theo GC; PV/backend reclaim riêng |
| PVC thông thường | PVC/PV/backend độc lập | Được tạo và quản lý ngoài Pod template | Có thể dùng lại qua Pod replacement theo chính sách |

### 9.5. hostPath không phải giải pháp thay thế trơn tru cho emptyDir

`hostPath` mount một path trên **host node**, có thể giữ dữ liệu ngoài Pod lifecycle và cấp quyền truy cập nhạy cảm tới filesystem của node. Nó **không phải nơi lưu data bền vững an toàn cho ứng dụng production chỉ vì dữ liệu có thể còn sau Pod deletion**:

- Pod được schedule sang node khác sẽ không thấy cùng host path.
- Host path có thể chứa tệp/secret hệ thống, tạo rủi ro leo thang quyền.
- Node bị thay thế hoặc ổ đĩa mất, dữ liệu vẫn mất.
- Backup, fencing và replication vẫn chưa được giải quyết.

Không dùng `hostPath: /var/lib/kubelet`, Docker socket hoặc node filesystem nhạy cảm để “giữ file qua restart” trong lab. Hãy dùng `emptyDir` khi dữ liệu tạm và PVC/backend thích hợp khi dữ liệu cần giữ.

## 10. Khi nào phải chuyển sang PVC hoặc external storage?

Đừng lựa chọn volume theo cảm giác “filesystem có mount thì chắc chắn giữ dữ liệu”. Hãy bắt đầu từ **mục tiêu phục hồi**:

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Dữ liệu phải còn sau khi Deployment thay Pod? | `emptyDir` **không đủ**; cân nhắc PVC/external store |
| Dữ liệu phải còn khi một node chết? | Cần backend bền vững có cơ chế storage/replication thích hợp |
| Hai replica cần dùng cùng dữ liệu? | Cần shared storage phù hợp hoặc API/database; `emptyDir` không chia sẻ cross-Pod |
| Phải khôi phục từ xóa nhầm/hỏng ứng dụng? | Cần backup/snapshot và kiểm chứng restore |
| Dữ liệu có chứa thông tin cá nhân/credential? | Cần encryption, access control và retention/secure deletion |
| Cần RPO/RTO xác định? | Thiết kế durability/backup/DR, không dựa local temp |
| Có thể dựng lại trong vài giây/phút? | `emptyDir` có thể phù hợp cho cache/scratch nếu budget đủ |

### 10.1. PVC không đồng nghĩa “có backup”

PVC có thể tồn tại qua Pod replacement, nhưng **storage backend vẫn có thể lỗi**, dữ liệu có thể bị xóa nhầm hoặc ghi hỏng. `ReadWriteOnce`/`ReadWriteMany` là access modes về mounting, không tự sao chép dữ liệu hay đảm bảo quorum.

Ứng dụng stateful cần:

- StorageClass/CSI phù hợp và ràng buộc topology.
- PVC/PV retention, reclaim policy và quy trình mở rộng/dọn dẹp.
- Replication/consensus/fencing ở tầng ứng dụng nếu cần.
- Backup, VolumeSnapshot khi được hỗ trợ và **thử nghiệm restore**.
- Monitoring capacity, IOPS, latency và lỗi CSI.

### 10.2. Job có tệp trung gian: khi nào được xóa?

Nếu Job dùng `emptyDir`:

~~~text
1. Job tải input từ object storage
2. Ghi trung gian vào /work (emptyDir)
3. Xử lý và xuất kết quả cuối tới external durable store
4. Xác nhận upload/commit thành công
5. Job báo Complete và Pod có thể bị dọn
~~~

Nếu Job chỉ tạo `/work/result.csv` rồi kết thúc, sau khi Pod bị xóa kết quả **không có nơi tồn tại đáng tin cậy** để sử dụng tiếp. Có thể thấy tệp khi Pod còn sống, nhưng đó không phải hợp đồng lưu trữ kết quả.

### 10.3. StatefulSet có ordinal ổn định vẫn cần PVC

StatefulSet Pod `database-0` có thể được tạo lại với cùng tên, nhưng **Pod UID mới** làm `emptyDir` mới. Storage của StatefulSet thường dùng `volumeClaimTemplates` để tạo PVC có vòng đời và chính sách retention riêng, và ứng dụng có replication/backup để xử lý failure.

**Không dùng `emptyDir` chứa dữ liệu database thật chỉ vì Pod tên `database-0` không đổi.**

## 11. Thực hành 1: container restart nhưng emptyDir còn dữ liệu

Lab dùng **một Pod có ba container**:

1. `seed` là init container, tạo file `/shared/seed.txt` trong `emptyDir`.
2. `worker` là app container. Trong **lần chạy đầu**, nó tạo một file `/tmp/layer-marker.txt` ở writable layer **và** một file `/shared/run-once.txt` ở `emptyDir`, rồi **chủ động exit 42**.
3. Kubelet khởi động lại `worker` (vì `restartPolicy: Always`). Trong **lần chạy tiếp theo**, worker kiểm tra `/tmp/layer-marker.txt` đã mất nhưng `/shared/run-once.txt` vẫn còn, sau đó giữ container chạy.
4. `observer` là container khác cùng Pod, gắn `emptyDir` **read-only** để đọc file do init/worker tạo; nó không nhìn thấy riêng writable layer của `worker`.

Đây là **một Pod thử nghiệm riêng, không làm Pod khác restart**. Không sử dụng lệnh `kubectl delete pod` để “mô phỏng container crash” ở bước này, vì xóa Pod sẽ làm mất chính volume đang cần kiểm chứng.

### 11.1. Preflight an toàn

Điều kiện:

- Kubernetes cluster **thử nghiệm**; context đã được bạn xác nhận.
- Quyền tạo namespace hoặc một namespace lab được cấp riêng, tạo/đọc/xóa Pod và đọc logs/exec.
- Ít nhất một node có thể chạy Pod nhỏ; image `busybox:1.36` hoặc mirror tương thích có shell, `sleep`, `cat`.
- Không có admission policy ngăn cấu hình dùng BusyBox/non-root; nếu có, thay bằng image lab được cho phép.
- Không cần PVC, StorageClass, quyền quản trị node, hostPath, hostNetwork hoặc Secret.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace ephemeral-lab
~~~

Nếu `ephemeral-lab` đã tồn tại và không thuộc quyền sở hữu của bạn, **không sử dụng** namespace ấy. Chọn tên khác và cập nhật **cả manifest lẫn lệnh** cho nhất quán.

Nếu cluster/namespace được phê duyệt:

~~~bash
kubectl create namespace ephemeral-lab
kubectl auth can-i create pods -n ephemeral-lab
kubectl auth can-i get pods -n ephemeral-lab
kubectl auth can-i delete pods -n ephemeral-lab
kubectl auth can-i get pods/log -n ephemeral-lab
kubectl auth can-i create pods/exec -n ephemeral-lab
~~~

Nếu thiếu quyền, ghi `BLOCKED: insufficient namespace/Pod RBAC` thay vì tự cấp ClusterRoleBinding. Kiểm tra image policy/security policy do đội nền tảng quản lý nếu Pod bị admission từ chối.

### 11.2. Manifest có init container, worker và observer

Lưu file `lifecycle-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: lifecycle-demo
  namespace: ephemeral-lab
  labels:
    app: ephemeral-volume-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 15
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: seed
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'created-by-init-container\n' > /shared/seed.txt
          echo "SEED_DONE"
      volumeMounts:
        - name: scratch
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "WORKER_STARTED"
          if [ ! -f /shared/run-once.txt ]; then
            echo "FIRST_CONTAINER_INSTANCE"
            printf 'created-in-writable-layer\n' > /tmp/layer-marker.txt
            printf 'created-in-emptydir\n' > /shared/run-once.txt
            printf 'written-by-worker\n' > /shared/worker.txt
            echo "FIRST_LAYER_FILE_CREATED"
            echo "FIRST_SHARED_FILE_CREATED"
            sleep 3
            echo "EXITING_ONCE_WITH_CODE_42"
            exit 42
          fi
          echo "RESTARTED_CONTAINER_INSTANCE"
          if [ -f /shared/run-once.txt ]; then
            echo "EMPTYDIR_SURVIVED_RESTART=PASS"
          else
            echo "EMPTYDIR_SURVIVED_RESTART=FAIL"
          fi
          if [ ! -e /tmp/layer-marker.txt ]; then
            echo "WRITABLE_LAYER_RESET=PASS"
          else
            echo "WRITABLE_LAYER_RESET=UNEXPECTED"
          fi
          cat /shared/seed.txt
          cat /shared/worker.txt
          sleep 3600
      volumeMounts:
        - name: scratch
          mountPath: /shared
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: false
        capabilities:
          drop: ["ALL"]
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

**Vì sao manifest được thiết kế như vậy?**

- `restartPolicy: Always` cho phép kubelet restart worker sau `exit 42`.
- `/shared/run-once.txt` nằm trong emptyDir, nên worker **chỉ chủ động thoát ở lần đầu**, tránh vòng lặp lỗi vĩnh viễn. Nếu volume thật sự không tồn tại qua restart, nó có thể thoát lặp lại và chính sự cố là bằng chứng cần điều tra.
- `/tmp/layer-marker.txt` không được mount volume bao phủ nên thuộc writable layer của worker instance.
- `seed.txt` nằm trong emptyDir do init container tạo; app và observer truy cập cùng nguồn file.
- Observer dùng `volumeMounts.readOnly: true`, không ghi dữ liệu vào shared volume.
- Worker có `readOnlyRootFilesystem: false` **chỉ nhằm minh họa lớp ghi**. Trong workload production nên ưu tiên root filesystem read-only và workspace mount rõ ràng khi phù hợp.
- `fsGroup` giúp UID 10001 ghi vào emptyDir theo cơ chế volume ownership của kubelet.
- `emptyDir.sizeLimit: 16Mi` và resource `ephemeral-storage` giới hạn phạm vi lab theo khả năng enforcement của cluster; lab chỉ ghi vài dòng, không stress đĩa.
- Không cần ServiceAccount token, privileged container, hostPath hoặc thay đổi Node object.

### 11.3. Tạo Pod và quan sát thời điểm restart

~~~bash
kubectl apply -f lifecycle-demo.yaml
kubectl -n ephemeral-lab get pod lifecycle-demo -o wide
kubectl -n ephemeral-lab describe pod lifecycle-demo
~~~

Theo dõi container statuses:

~~~bash
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="worker")].restartCount}{"\n"}'
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-lab get events --sort-by=.lastTimestamp
~~~

Kubernetes có thể đặt container vào trạng thái `CrashLoopBackOff` tạm thời trước lần thử kế tiếp sau `exit 42`. Đây là **hành vi chờ restart có chủ đích của lab**, không phải dấu hiệu cần xóa Pod. Sau lần restart thành công, worker chạy `sleep 3600` và Pod có thể Ready.

Chờ Pod đạt Ready, nhưng **đừng chỉ dựa vào Ready** để khẳng định đã qua đúng một lần restart:

~~~bash
kubectl -n ephemeral-lab wait --for=condition=Ready pod/lifecycle-demo --timeout=180s
kubectl -n ephemeral-lab get pod lifecycle-demo
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
~~~

Nếu log hiện tại còn `FIRST_CONTAINER_INSTANCE`, hãy quan sát lại khi `restartCount` tăng. `wait Ready` có thể trả sớm trong khoảng ngắn của lần chạy đầu, vì không có readiness probe kiểm soát trạng thái “đã hoàn tất bài kiểm chứng”.

### 11.4. Kiểm tra log container trước và sau restart

~~~bash
kubectl -n ephemeral-lab logs lifecycle-demo -c worker --previous
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="worker")].restartCount}{"\n"}'
~~~

**Log instance đầu** dự kiến có:

~~~text
WORKER_STARTED
FIRST_CONTAINER_INSTANCE
FIRST_LAYER_FILE_CREATED
FIRST_SHARED_FILE_CREATED
EXITING_ONCE_WITH_CODE_42
~~~

**Log instance sau restart** dự kiến có:

~~~text
WORKER_STARTED
RESTARTED_CONTAINER_INSTANCE
EMPTYDIR_SURVIVED_RESTART=PASS
WRITABLE_LAYER_RESET=PASS
created-by-init-container
written-by-worker
~~~

**Ý nghĩa:**

1. Worker đã tạo file `/tmp/layer-marker.txt` trong writable layer của instance đầu.
2. Kubelet restart worker trong **cùng Pod UID**.
3. Worker mới **không thấy file layer của instance cũ**.
4. Worker mới vẫn thấy `/shared/run-once.txt` và `seed.txt` vì volume `emptyDir` thuộc Pod chưa bị thay thế.

`kubectl logs --previous` có thể không còn output nếu logs bị rotate, container chạy nhiều lần hoặc môi trường có chính sách giữ logs khác; nó **không phải backup**. Bằng chứng chính là trạng thái Pod/worker restartCount và log `PASS` sau lần restart.

### 11.5. Chứng minh observer thấy volume nhưng không thấy layer riêng

~~~bash
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- cat /shared/seed.txt
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- cat /shared/worker.txt
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  sh -c 'test ! -e /tmp/layer-marker.txt && echo OBSERVER_HAS_NO_WORKER_LAYER=PASS'
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'test ! -e /tmp/layer-marker.txt && echo WORKER_NEW_LAYER_CLEAN=PASS'
~~~

Observer không mount worker root filesystem; `/tmp` của observer là filesystem riêng. **Sự kiện worker restart không làm xóa emptyDir dùng chung**, và observer vẫn có thể đọc dữ liệu trong mount.

Nếu `Permission denied` khi đọc shared volume, kiểm tra file mode, Pod `fsGroup`, UID/GID và mount `readOnly`. Nếu `kubectl exec` báo `container not found`, kiểm tra container status/Pod lifecycle, không tự sửa volume mount ở production.

### 11.6. Ghi nhận kết quả chuẩn

| Quan sát | Kỳ vọng |
| --- | --- |
| Pod `metadata.uid` trước/sau worker restart | **Giống nhau** |
| Worker `restartCount` | **Ít nhất 1** |
| File `/tmp/layer-marker.txt` từ instance đầu | **Không còn** ở worker mới |
| File `/shared/run-once.txt` | **Còn** |
| File `/shared/seed.txt` từ init container | **Còn** |
| Observer đọc `/shared/worker.txt` | **Thành công** |
| Observer tự thấy worker layer tại `/tmp` | **Không** |
| PVC/PV tạo ra bởi lab | **Không có** |

**PASS:** mọi tiêu chí về dữ liệu và phạm vi Pod đạt. Nếu Pod bị evicted hoặc bị controller/xử lý ngoài lab thay thế, kết quả không còn là phép thử “container restart trong cùng Pod”; đọc UID và Events để phân loại lại.

## 12. Thực hành 2: xóa Pod rồi tạo lại cùng tên — emptyDir mới

Phần này cố tình phân biệt **Pod bị xóa/tạo mới** với **container được restart trong Pod cũ**.

**Chỉ thực hiện khi Pod `ephemeral-lab/lifecycle-demo` do bạn tạo và không có dữ liệu cần giữ.** Dữ liệu lab sẽ bị xóa; không thử thủ tục tương tự với Pod database hoặc Job production.

### 12.1. Tạo một dấu mốc chỉ tồn tại ở Pod cũ

Khi worker instance thứ hai đã chạy ổn định:

~~~bash
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'echo previous-pod-only > /shared/previous-pod-only.txt'
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  cat /shared/previous-pod-only.txt
~~~

Ghi lại **UID cũ** và xác nhận observer cũng đọc được marker; tệp `previous-pod-only.txt` nằm trong emptyDir của Pod cũ.

### 12.2. Xóa Pod và tạo Pod mới từ cùng manifest

~~~bash
kubectl -n ephemeral-lab delete pod lifecycle-demo --wait=true
kubectl apply -f lifecycle-demo.yaml
kubectl -n ephemeral-lab get pod lifecycle-demo -o wide
kubectl -n ephemeral-lab get pod lifecycle-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Pod mới có thể có **cùng `metadata.name`** nhưng phải có **UID khác**. Init container `seed` của Pod mới chạy lại và tạo `seed.txt` mới, worker lại trải qua **một lần exit 42** rồi restart theo marker mới trong emptyDir mới.

Chờ worker khởi động lại và kiểm tra:

~~~bash
kubectl -n ephemeral-lab wait --for=condition=Ready pod/lifecycle-demo --timeout=180s
kubectl -n ephemeral-lab logs lifecycle-demo -c worker
kubectl -n ephemeral-lab exec lifecycle-demo -c worker -- \
  sh -c 'test ! -e /shared/previous-pod-only.txt && echo NEW_POD_EMPTYDIR_IS_FRESH=PASS'
kubectl -n ephemeral-lab exec lifecycle-demo -c observer -- \
  cat /shared/seed.txt
~~~

Nếu đang ở lần chạy đầu, chờ `restartCount` tăng và log `RESTARTED_CONTAINER_INSTANCE` xuất hiện. Marker của Pod cũ **không được copy** sang Pod mới. Nếu lệnh `test ! -e` thành công, bằng chứng cho thấy emptyDir mới không có file do chính bạn tạo trong Pod trước.

### 12.3. Đừng nhầm hai kết quả

~~~text
Trong một Pod UID:
  container #1 → exit → container #2
  /tmp (writable layer)  : reset
  /shared (emptyDir)     : giữ dữ liệu

Pod UID cũ → delete → Pod UID mới cùng tên:
  /tmp (writable layer)  : mới
  /shared (emptyDir)     : cũng mới
~~~

**PASS chính:** tên Pod giống nhau nhưng UID khác và file `/shared/previous-pod-only.txt` không còn. Đây là lý do cache/local queue dựa trên `emptyDir` không bền vững qua Deployment rollout, Pod eviction hay StatefulSet Pod replacement.

## 13. Thực hành tùy chọn: emptyDir dạng Memory với tệp rất nhỏ

Nhánh này nhằm quan sát mount tmpfs, **không phải stress test OOM hoặc đo tốc độ**. Không chạy lệnh ghi file lớn, `dd` hàng GB hoặc tăng `sizeLimit` vô hạn trên node dùng chung.

Lưu file `memory-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-demo
  namespace: ephemeral-lab
spec:
  restartPolicy: Never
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
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'hello-from-tmpfs\n' > /mem/note.txt
          cat /mem/note.txt
          sleep 900
      volumeMounts:
        - name: memory-work
          mountPath: /mem
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: memory-work
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
~~~

~~~bash
kubectl apply -f memory-demo.yaml
kubectl -n ephemeral-lab wait --for=condition=Ready pod/memory-demo --timeout=120s
kubectl -n ephemeral-lab logs memory-demo
kubectl -n ephemeral-lab exec memory-demo -- cat /mem/note.txt
kubectl -n ephemeral-lab describe pod memory-demo
~~~

**Kỳ vọng:** Pod có thể ghi một chuỗi rất nhỏ vào tmpfs và đọc lại. Không thể kết luận từ đó rằng tmpfs “miễn phí RAM” hay an toàn với dữ liệu bền vững. Nếu Pod bị từ chối/evict/OOM do policy hoặc giới hạn môi trường, ghi đúng trạng thái và không nới limit tùy tiện.

Trong Pod này `readOnlyRootFilesystem: true` vẫn hoạt động vì tệp được ghi vào **volume writable** `/mem`. Đây là mẫu phân quyền filesystem dễ áp dụng hơn so với cho phép app sửa toàn bộ root layer.

### 13.1. Khác nhau giữa sizeLimit của disk và tmpfs

Với `emptyDir.medium: Memory`, `sizeLimit: 8Mi` giới hạn dung lượng volume theo cơ chế tmpfs, **nhưng bộ nhớ ghi vào đó cũng có thể bị tính vào container memory usage**. App có thể gặp OOM khi memory limit bị vượt **trước khi chạm sizeLimit**, tùy phần còn lại của memory usage.

Với disk-backed `emptyDir`, `sizeLimit` không có nghĩa tốc độ đọc/ghi hoặc disk space được dành riêng; node vẫn có thể gặp DiskPressure hoặc eviction.

## 14. Điều tra lỗi: xác định Pod bị thay thế hay chỉ một container restart

Khi ứng dụng báo “tệp biến mất”, hãy xác định **tệp nằm trên mount nào** và sự kiện nào đã xảy ra.

~~~mermaid
flowchart TD
    A["Ứng dụng không thấy file"] --> PATH{"Đường dẫn có volume mount?"}
    PATH -->|Không| L["Container writable layer"]
    PATH -->|Có| V{"Nguồn volume là gì?"}
    L --> R{"Container đã restart?"}
    R -->|Có| RR["Writable layer cũ không còn"]
    R -->|Không| RP["Xem app path, quyền ghi,<br/>readOnlyRootFilesystem, cleanup"]
    V -->|emptyDir| UID{"Pod UID có thay đổi?"}
    UID -->|Có| NEW["Pod mới → emptyDir mới"]
    UID -->|Không| SAME["Kiểm tra mountPath/subPath,<br/>quyền, app cleanup và node pressure"]
    V -->|PVC| PVC["Kiểm tra PVC/PV/CSI,<br/>mount và backend"]
    V -->|ConfigMap/Secret| CONF["Read-only/projected,<br/>nguồn API và update semantics"]
~~~

### 14.1. Các lệnh đọc an toàn

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Khi được cấp quyền, tìm:

- `metadata.uid` — xác định đây là **Pod object cũ hay mới**.
- `spec.volumes[]` — loại volume, `emptyDir.medium`, `sizeLimit`, PVC/CSI/ConfigMap.
- `spec.containers[].volumeMounts[]` và `spec.initContainers[].volumeMounts[]` — container nào mount volume và tại path nào.
- `spec.containers[].securityContext.readOnlyRootFilesystem`, Pod `fsGroup`, UID/GID.
- `status.containerStatuses[].restartCount` và `lastState.terminated.reason/exitCode`.
- `status.reason=Evicted`, Pod Events liên quan `DiskPressure`, `MemoryPressure` hoặc lỗi mount.
- Node hiện tại, StorageClass/PVC nếu Pod dùng storage bền vững.

Nếu Pod mới dùng cùng tên nhưng UID khác, file trong emptyDir của Pod cũ không được Kubernetes chuyển tự động sang.

### 14.2. Lấy trạng thái container trước và sau restart

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.status.containerStatuses[*].name}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --previous
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
~~~

Lệnh `logs --previous` hữu ích nếu instance container trước còn logs và có một lần restart. Không dùng việc thiếu previous logs làm bằng chứng chắc chắn rằng không có restart, vì thời gian giữ logs và container lifecycle khác nhau.

Đối với PowerShell, viết mỗi lệnh `kubectl ... -o jsonpath=...` **trên một dòng**, vì dấu `\` nối dòng ở đây theo cú pháp Bash.

### 14.3. Kiểm tra volume mount bên trong container

Nếu có quyền exec vào container debug/lab:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  sh -c 'pwd; ls -ld /work; ls -la /work'
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  sh -c 'id; df -h /work'
~~~

**Không phải image nào cũng có shell hoặc `ls`/`df`**, nhất là image distroless. Không sửa image production chỉ để chạy lệnh, và không tạo privileged debug Pod có hostPath nếu chưa được phép.

Kiểm tra Pod spec trước: nếu không có `volumeMount` tại `/work`, file ghi vào đó có thể nằm trong root layer. `df` có thể cho biết kiểu filesystem nhưng không thay thế phân tích Pod volume spec.

### 14.4. Phân biệt trạng thái node pressure và giới hạn workload

~~~bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Tìm `Conditions` của node như `DiskPressure`, `MemoryPressure`, `Allocatable` và `Allocated resources`. Nếu có metrics-server, có thể dùng:

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl top nodes
~~~

**`kubectl top pods` chủ yếu phản ánh CPU/memory usage**, không phải bảng đầy đủ local ephemeral-storage use của container writable layer và disk-backed emptyDir. Cần monitoring/kubelet/CNI/node filesystem metrics phù hợp do đội nền tảng quản lý để điều tra disk pressure.

## 15. Ma trận triệu chứng và nguyên nhân

| Dấu hiệu | Nhóm nguyên nhân | Cách xử lý/kiểm chứng |
| --- | --- | --- |
| Tệp `/tmp` biến mất sau `CrashLoopBackOff` | File chỉ có trong writable layer của instance trước | Kiểm tra `restartCount` và mount; nếu cần giữ qua restart, dùng emptyDir |
| File trong `emptyDir` mất khi rollout | Pod cũ bị xóa, Pod mới có UID mới | Đối chiếu Pod UIDs; nếu dữ liệu quan trọng, chuyển sang PVC/external store |
| File do init container tạo không thấy trong app | Init ghi vào writable layer riêng hoặc mount khác | So `volumeMounts.name` và `mountPath` của cả hai |
| Sidecar không đọc được file do app ghi | Không mount cùng volume, quyền file hoặc mount readOnly | So volume name, mode, UID/GID, fsGroup |
| `Permission denied` khi ghi `/work` | Ownership/mount readOnly/Pod Security | Xem UID/GID, fsGroup, mount flags, file modes |
| `Read-only file system` khi ghi `/tmp` | `readOnlyRootFilesystem: true`, không mount writable temp | Dùng writable emptyDir hẹp tại path cần ghi |
| File gốc trong image “biến mất” sau volume mount | Volume che nội dung image tại mountPath | Seed file từ path khác qua init container |
| `No space left on device` | Local disk đầy, emptyDir size limit hoặc inode exhaustion | Kiểm tra usage, node pressure, app cleanup, quotas |
| Pod `Evicted` do `ephemeral-storage` | Writable layer/log/emptyDir disk vượt ngân sách | Xem Pod Events, requests/limits và file cleanup |
| Pod `OOMKilled` khi dùng tmpfs | Memory-backed emptyDir cộng vào memory usage | Xem memory limit, tmpfs size, app heap/native usage |
| File còn trong Pod nhưng Pod mới không thấy | emptyDir không chia sẻ giữa các Pod | Dùng PVC/shared store hoặc API đúng thiết kế |
| PVC mount lỗi nhưng emptyDir hoạt động | StorageClass/CSI/PV hoặc topology khác | Đọc PVC/PV/CSI, không coi là lỗi emptyDir |
| ConfigMap mount không cho ghi | Projected/configMap/Secret là nguồn cấu hình read-only | Copy cấu hình sang emptyDir nếu app phải sửa bản sao |
| ConfigMap đổi nhưng file subPath không cập nhật | `subPath` không nhận update như mount volume bình thường | Thay cách mount hoặc restart workload theo quy trình |
| App báo lỗi sau node reboot | Pod/node filesystem/runtime hoặc tmpfs không còn dữ liệu | Kiểm tra UID, node restart, volume medium, không dựa vào local temp |
| Container ghi log nhiều làm node đầy | Local logs/writable layer tiêu hao ephemeral storage | Log rotation, stdout/stderr collection, storage budgets |
| Pod chạy nhưng volume dung lượng bất thường | Pod khác mount sai, file bị xóa còn mở hoặc accounting khác | Đọc mounts, usage và kubelet metrics theo quyền |
| Kết quả batch mất sau Job Completed/xóa Pod | Kết quả chỉ nằm trong emptyDir | Upload/commit sang durable store trước khi hoàn tất Job |
| Generic ephemeral PVC còn PV backend sau Pod bị xóa | Reclaim policy `Retain` hoặc cleanup không hoàn tất | Kiểm tra ownerRef/PVC/PV và backend retention an toàn |
| Mount cùng tên ở hai Pod không chia sẻ file | emptyDir được tạo riêng theo Pod | Đúng thiết kế; không dùng emptyDir làm shared datastore |

### 15.1. Phân biệt disk usage với memory usage

Nếu Pod dùng `emptyDir: {}` rồi bị `Evicted` do storage pressure, kiểm tra local ephemeral-storage. Nếu Pod dùng `emptyDir.medium: Memory` rồi bị `OOMKilled`, kiểm tra memory usage/limit. **Đừng tăng `ephemeral-storage` limit để chữa OOM của tmpfs**, và cũng đừng chỉ tăng JVM heap khi node đầy disk vì file tạm.

### 15.2. Vì sao sizeLimit không tự giúp nếu ứng dụng không dọn file?

Một ứng dụng ghi file tạm không giới hạn có thể sớm chạm `sizeLimit` hoặc gây pressure trước khi limit có hiệu lực. Dùng:

- Bounded queue và backpressure.
- Xóa tệp sau khi hoàn tất xử lý.
- Giới hạn kích thước mỗi upload/report/batch.
- Giữ tệp tạm trong namespace riêng trên volume để dễ quản lý.
- Monitoring sử dụng disk, inode và memory.
- Hủy/từ chối task khi không đủ capacity thay vì ghi tiếp mù quáng.

Nếu cần dữ liệu lưu lâu hoặc tăng trưởng khó dự đoán, không coi `emptyDir` là giải pháp scaling storage tự động.

## 16. Java application: quy hoạch temp directories và logs

Ứng dụng Java thường ghi file không chỉ ở một directory do lập trình viên gọi trực tiếp. Ví dụ thư viện có thể dùng `java.io.tmpdir` cho upload hoặc giải nén; logging framework có thể ghi vào `logs/`; thư viện tạo index/cache ở home directory của process.

### 16.1. Gắn emptyDir làm temporary workspace rõ ràng

Đoạn Pod spec minh họa:

~~~yaml
spec:
  containers:
    - name: api
      image: example.invalid/company/api:v1
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      volumeMounts:
        - name: temporary-work
          mountPath: /work
      securityContext:
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
          ephemeral-storage: 128Mi
        limits:
          memory: 512Mi
          ephemeral-storage: 512Mi
  volumes:
    - name: temporary-work
      emptyDir:
        sizeLimit: 256Mi
~~~

**Đây là đoạn cấu hình minh họa, không phải manifest chạy được** vì image `example.invalid` là giả. Trước khi dùng phải tạo `/work/tmp` với quyền phù hợp, bằng entrypoint/init container hoặc ứng dụng. Cần kiểm tra các thư viện thật sự tôn trọng `java.io.tmpdir`, các path cần writable khác và Pod Security policy.

### 16.2. Cân đối heap, non-heap và tmpfs

Giả sử Java đặt `-Xmx400m` bên trong container limit 512Mi nhưng ứng dụng còn dùng:

~~~text
JVM heap       : 400Mi (Xmx, không nhất thiết dùng hết)
Metaspace     :  50Mi
Thread stacks :  40Mi
Direct buffers:  40Mi
tmpfs cache   :  64Mi
--------------------------------
Tổng minh họa: 594Mi > memory limit 512Mi
~~~

Các số này chỉ để minh họa nguyên lý; thực tế phải đo resident memory và cgroup accounting. **Memory-backed emptyDir không nằm “ngoài” container memory budget chỉ vì path được mount như volume.** Đối với workload Java, đặt `-Xmx` bằng đúng `limits.memory` có thể để lại quá ít chỗ cho memory native, page cache và tmpfs.

### 16.3. Logging vào stdout/stderr, không chỉ file trong Pod

Phương án thường dễ vận hành:

~~~text
Ứng dụng → stdout/stderr
  → container runtime/kubelet logging
  → log agent/collector
  → central logging + retention/ACL
~~~

Điều này không tự bảo đảm logs không mất nếu agent/backend lỗi, nhưng **phù hợp hơn với Pod thay đổi** so với chỉ lưu file trong writable layer. Với audit logs hoặc dữ liệu pháp lý, cần kiểm chứng delivery, retention, access control và backup theo yêu cầu.

### 16.4. Batch/Job cần “commit” trước khi exit thành công

Nếu Job cần tạo báo cáo:

~~~text
Tải input → xử lý trong /work (emptyDir)
→ ghi output cuối vào object storage/PVC
→ kiểm chứng checksum/commit
→ đánh dấu Job thành công
~~~

Nếu process exit 0 khi kết quả chỉ nằm trong emptyDir, Kubernetes có thể đánh dấu Job Complete nhưng **không tự giữ file** sau khi Pod bị xóa theo TTL/cleanup.

## 17. Rủi ro bảo mật của dữ liệu tạm

Dữ liệu “tạm” vẫn có thể chứa thông tin nhạy cảm như token, session, file upload, PII, báo cáo giao dịch hoặc dữ liệu debug. Tạm thời **không đồng nghĩa vô hại**.

### 17.1. Các câu hỏi bảo mật cần đặt

- Dữ liệu có chứa secret/credential/PII không?
- Ai có quyền `kubectl exec`, debug ephemeral container hoặc truy cập node filesystem?
- Container chạy root hay non-root; có mount hostPath hoặc privileged?
- Volume có được gắn readOnly ở những consumer chỉ cần đọc không?
- File mode/UID/GID có cho phép container không cần thiết đọc dữ liệu không?
- Khi Pod bị dọn, backend có xóa sạch dữ liệu theo yêu cầu compliance không?
- Dữ liệu có được log hoặc gửi tới hệ thống telemetry ngoài ý muốn không?
- Cache có giới hạn tuổi thọ/cleanup và có thể được tái tạo an toàn không?

### 17.2. tmpfs không thay thế chính sách bảo vệ Secret

`emptyDir.medium: Memory` có thể tránh dùng disk-backed volume cho một số dữ liệu tạm, nhưng không phải cam kết xóa mật mã an toàn, chống memory dump hoặc bảo vệ khỏi người có quyền tương ứng trong Pod/node.

Secret nên được quản lý qua Secret store/API phù hợp, cấp quyền tối thiểu và tránh copy lâu dài vào scratch nếu không cần. Nếu workload phải ghi dữ liệu nhạy cảm tạm, cần đánh giá memory/disk, encryption, lifecycle và khả năng truy cập thực tế.

### 17.3. readOnlyRootFilesystem là biện pháp phòng vệ hữu ích

Khi ứng dụng không cần sửa root filesystem, cấu hình root read-only và mount workspace ghi được **đúng nơi cần thiết** giảm diện tích tấn công và giúp lộ ra các đường ghi không mong muốn. Nhưng:

- Không biến container thành sandbox tuyệt đối.
- Không thay RBAC, Pod Security Admission, seccomp, capabilities hoặc NetworkPolicy.
- Không bảo đảm app không ghi dữ liệu nhạy cảm vào writable volume.
- Phải kiểm tra các thư viện native/JVM cần `/tmp`, `/var/run` hoặc runtime caches.

### 17.4. Không nhầm “ephemeral container” với “ephemeral volume”

**Ephemeral container** là cơ chế thêm container phục vụ debug vào Pod trong một số tình huống, còn **ephemeral volume** là loại lưu trữ có vòng đời gắn với Pod. Tên gọi giống nhau không làm chúng thay thế nhau.

Một ephemeral debug container có thể giúp quan sát hệ thống khi được cấp quyền, nhưng **không tự biến emptyDir thành persistent storage** hoặc thay đổi vòng đời Pod.

## 18. Những hiểu lầm thường gặp

**“File trong container sẽ còn khi kubelet restart.”** Không bảo đảm; writable layer thuộc container instance cũ.

**“Pod có restartCount tăng thì emptyDir bị xóa.”** Không nếu chỉ container restart và Pod vẫn là Pod đó theo vòng đời bình thường.

**“Pod được tạo lại cùng tên nghĩa là volume cũ được giữ.”** Sai; cần xem UID, emptyDir Pod mới bắt đầu mới.

**“Mọi container trong Pod cùng chia sẻ /tmp.”** Không. Writable root filesystems riêng, trừ khi cùng mount một volume tại đường dẫn tương ứng.

**“Image filesystem được sửa vĩnh viễn khi ứng dụng ghi file.”** Không; thay đổi runtime thuộc writable layer, không sửa image layers gốc.

**“emptyDir là một loại PVC.”** Không. Nó là volume tạm theo Pod, không tạo PVC để sống độc lập.

**“emptyDir có thể chia sẻ giữa hai replica chỉ vì cùng tên volume.”** Không; mỗi Pod có vùng emptyDir riêng.

**“emptyDir còn sau restart container nên có thể dùng làm database storage.”** Không; Pod replacement/eviction/node failure làm mất dữ liệu.

**“StatefulSet Pod tên ổn định thì emptyDir giữ ổn định.”** Không; Pod UID mới có emptyDir mới.

**“emptyDir.medium: Memory không dùng tài nguyên disk nên không có giới hạn.”** Sai; dùng memory/tmpfs và có nguy cơ OOM.

**“ephemeral-storage limits kiểm soát mọi file trên mọi filesystem.”** Không tuyệt đối; tùy kubelet accounting/storage layout và kiểu volume.

**“sizeLimit là dung lượng đã được reserve trên node.”** Không; nó mô tả hạn mức, không cấp trước không gian trống.

**“readOnlyRootFilesystem chặn cả writable volumes.”** Sai; volume được mount writable vẫn có thể ghi theo quyền filesystem.

**“Mount emptyDir lên /app/data sẽ tự copy default files từ image.”** Không; mount che nội dung image ở đường dẫn đó.

**“Init container tạo file ở /tmp thì app container có thể đọc.”** Không nếu hai container không mount cùng volume vào đường dẫn thích hợp.

**“ConfigMap/Secret volumes là workspace ghi được.”** Không; chúng dùng làm nguồn cấu hình/secret được project, thông thường read-only.

**“Generic ephemeral PVC bị xóa thì mọi bản sao vật lý chắc chắn bị secure erase.”** Không; backend reclaim/retention và chính sách bảo mật quyết định.

**“hostPath là cách giữ dữ liệu an toàn qua Pod replacement.”** Không; phụ thuộc một node và có rủi ro bảo mật cao.

**“kubectl logs --previous là bản lưu log bền vững.”** Không; logs có thể rotate hoặc biến mất theo container/node lifecycle.

**“Job Complete thì file trong emptyDir còn để tải sau.”** Không được bảo đảm khi Pod bị dọn.

**“Kubelet tự sao chép emptyDir sang node khác nếu Pod được reschedule.”** Không; Pod mới có emptyDir khác.

**“Tệp tạm không cần kiểm soát bảo mật.”** Sai; tệp tạm có thể chứa PII/credentials và phải có retention/ACL.

## 19. Bài tập tự đánh giá

1. Một container ghi file `/tmp/order.tmp` nhưng Pod không mount volume vào `/tmp`. Khi container process crash và kubelet restart container trong cùng Pod, file có được bảo đảm giữ lại không?
2. Pod có hai container `writer` và `reader`. Writer ghi `/tmp/result.txt`. Reader có tự đọc được `/tmp/result.txt` của writer không? Cần sửa thiết kế thế nào?
3. Init container ghi `/shared/seed.json` trên `emptyDir`. App container gắn cùng volume tại `/data`. App phải đọc path nào?
4. Một Deployment có 3 replica, mỗi Pod khai báo `volumes: [{name: scratch, emptyDir: {}}]`. Ba replica có chia sẻ cùng directory scratch không?
5. Container A crash/restart trong cùng Pod còn container B vẫn chạy. File đã ghi ở `emptyDir` có thể còn không? Điều kiện nào làm câu trả lời thay đổi?
6. Pod `worker-0` được xóa rồi tạo lại cùng tên nhưng UID mới. File `/cache/index.db` trên `emptyDir` cũ có còn không?
7. Vì sao `metadata.uid` là bằng chứng quan trọng hơn riêng `metadata.name` khi điều tra mất file?
8. Nếu một Pod bị `Evicted` vì `DiskPressure`, điều gì xảy ra với `emptyDir` của Pod đó?
9. Có thể dùng `emptyDir` lưu dữ liệu Postgres/WAL để giữ qua node failure không? Vì sao?
10. Sự khác nhau giữa `emptyDir: {}` và `emptyDir.medium: Memory` về resource pressure là gì?
11. Một JVM có memory limit 512Mi và `-Xmx512m`, lại ghi 100Mi vào memory-backed emptyDir. Rủi ro nào có thể xảy ra?
12. `emptyDir.sizeLimit: 256Mi` có nghĩa node chắc chắn đã dự trữ 256Mi disk cho Pod không?
13. `limits.ephemeral-storage` có tác dụng gì và có thay `emptyDir.sizeLimit` không?
14. Vì sao một Pod có thể bị evict do storage pressure dù `emptyDir` của nó còn dưới sizeLimit?
15. Container có `readOnlyRootFilesystem: true` nhưng vẫn cần ghi tệp tạm. Phương án nào phù hợp?
16. App dùng file `/app/data/default.json` từ image. Nếu mount `emptyDir` vào `/app/data`, file image có tự xuất hiện bên trong volume không?
17. Vì sao một init container ghi file vào writable layer riêng không giúp app container đọc file sau khi init kết thúc?
18. `fsGroup` có thể giúp vấn đề gì với shared emptyDir? Nó có thay mọi quyền file/SELinux không?
19. Phân biệt vòng đời nguồn ConfigMap/Secret với vòng đời mount ConfigMap/Secret trên Pod.
20. Một generic ephemeral volume được tạo từ `volumeClaimTemplate`. Có nên dựa vào PVC của nó để tồn tại sau khi Pod bị xóa không?
21. Khi PVC của generic ephemeral volume bị xóa, có thể kết luận dữ liệu backend đã bị xóa an toàn không?
22. Một CSI inline ephemeral volume không hoạt động. Vì sao chỉ nhìn Pod YAML chưa đủ tìm nguyên nhân?
23. Tại sao `hostPath` không phải giải pháp lưu trữ bền vững hoặc bảo mật mặc định?
24. Một batch Job ghi `/work/output.csv` trên emptyDir rồi exit 0. Muốn kết quả còn sau khi Pod bị dọn, Job cần thêm bước nào?
25. Một app container restart và file logs chỉ nằm trong writable layer. `kubectl logs --previous` có thể giúp gì, và không giúp gì?
26. Khi Pod dùng memory-backed emptyDir bị `OOMKilled`, nên kiểm tra memory hay local ephemeral-storage trước?
27. Khi node reboot, có thể khẳng định disk-backed emptyDir sẽ phục hồi nguyên vẹn không? Vì sao?
28. Hãy giải thích vì sao cả Pod có tên ổn định trong StatefulSet và Pod của Deployment đều cần external durable storage nếu dữ liệu phải sống qua Pod replacement.
29. Trong lab, worker ghi `/tmp/layer-marker.txt` và `/shared/run-once.txt`, rồi `exit 42`. Sau restart, hai file có kết quả dự kiến khác nhau thế nào?
30. Nêu năm câu hỏi an toàn cần trả lời trước khi quyết định dùng emptyDir cho upload tạm hoặc cache ứng dụng production.

### Gợi ý đáp án

- **Câu 1:** không; writable layer của instance container cũ không được bảo đảm giữ qua container restart, thường được tạo mới.
- **Câu 2:** không; cần mount **cùng emptyDir** (hoặc nguồn chia sẻ phù hợp) vào cả hai container, với quyền đọc/ghi tương ứng.
- **Câu 3:** `/data/seed.json`, vì mountPath trong app khác nhưng cùng volume.
- **Câu 4:** không; mỗi Pod tạo vùng emptyDir riêng theo Pod.
- **Câu 5:** thường còn khi Pod UID và volume vẫn như cũ; nếu Pod bị xóa/evict, node/storage mất hoặc app xóa file thì không.
- **Câu 6:** không; tên Pod giống không giữ lại emptyDir của Pod UID cũ.
- **Câu 7:** UID xác định Pod object cụ thể; cùng tên có thể thuộc Pod thay thế mới.
- **Câu 8:** Pod bị dọn theo lifecycle eviction, emptyDir không được chuyển tới Pod mới.
- **Câu 9:** không; emptyDir không bền vững qua Pod/node failure và không tạo backup/replication.
- **Câu 10:** disk-backed emptyDir liên quan local ephemeral-storage/DiskPressure; memory-backed emptyDir liên quan memory/OOM.
- **Câu 11:** có nguy cơ OOM vì memory ngoài Java heap và tmpfs còn tiêu tốn cgroup memory.
- **Câu 12:** không; sizeLimit không phải storage reservation.
- **Câu 13:** giới hạn local ephemeral usage cho container/Pod theo cơ chế kubelet; không thay giới hạn riêng của từng volume.
- **Câu 14:** writable layer/logs, giới hạn Pod/container hoặc node disk pressure vẫn có thể bị vượt.
- **Câu 15:** mount một writable emptyDir tại đúng path app cần và kiểm tra quyền/size limit.
- **Câu 16:** không; mount che nội dung image ở mount path. Cần seed từ path khác.
- **Câu 17:** root filesystem của từng container instance không được chia sẻ; phải ghi vào volume mount chung.
- **Câu 18:** hỗ trợ group ownership/quyền trên volume tương thích; không thay toàn bộ Unix mode, SELinux hay quyền của CSI driver.
- **Câu 19:** API object nguồn có vòng đời quản lý riêng; mount trong Pod bị dọn khi Pod kết thúc và thường được cung cấp read-only.
- **Câu 20:** không; PVC được tạo theo Pod lifecycle và được thiết kế xóa cùng Pod.
- **Câu 21:** không; cần kiểm tra reclaim policy và backend cleanup/retention.
- **Câu 22:** phụ thuộc CSI driver có thật, hỗ trợ ephemeral, cài đặt node/controller, attributes và log/Events.
- **Câu 23:** gắn chặt node, rủi ro quyền truy cập host, không có cross-node failover/backup.
- **Câu 24:** export/commit kết quả sang PVC/object storage/external durable store trước khi hoàn tất.
- **Câu 25:** giúp đọc một phần log instance trước khi còn được giữ; không phải archive bền vững và không phục hồi file đã mất.
- **Câu 26:** memory usage/limit cùng JVM/native/tmpfs trước; ephemeral-storage disk limit không trực tiếp giải quyết OOM tmpfs.
- **Câu 27:** không; phụ thuộc việc Pod có được khôi phục, filesystem/node còn dữ liệu và volume medium, không phải durability guarantee.
- **Câu 28:** controller thay Pod tạo UID mới và volume emptyDir mới; tên/ordinal không thay đổi tính chất lưu trữ.
- **Câu 29:** layer marker mất trong instance mới; shared marker trong emptyDir còn khi cùng Pod.
- **Câu 30:** có thể mất dữ liệu không; cần giữ qua Pod/node failure không; bao nhiêu dung lượng; cleanup/thời hạn thế nào; có PII/credential không; quyền và backup phù hợp không.

## 20. Checklist triển khai lưu trữ tạm thời an toàn

| Hạng mục kiểm tra | Bằng chứng hoặc hành động |
| --- | --- |
| Xác định rõ dữ liệu được phép mất | RPO/tính chất cache/scratch, không có dữ liệu nghiệp vụ duy nhất |
| Phân biệt restart container và Pod replacement | Pod UID, container restartCount, Events |
| Xác định nguồn mỗi path | `volumeMounts`, mountPath, writable layer, PVC hoặc projected volume |
| Có volume mount chung khi nhiều container trao đổi file | Cùng `volumes[].name`, đúng mountPath mỗi container |
| Init container seed vào đúng volume | Không ghi vào root layer riêng rồi mong app đọc |
| Có cleanup và giới hạn dung lượng | TTL file, queue bound, `emptyDir.sizeLimit` |
| Có yêu cầu tài nguyên local ephemeral storage | `requests/limits.ephemeral-storage` theo workload được đo |
| Memory tmpfs có ngân sách riêng | `limits.memory` bao gồm heap/native/tmpfs, theo dõi OOM |
| Có phương án khi node DiskPressure/eviction | Cache dựng lại được; task retry, dữ liệu đã commit |
| Không dùng emptyDir cho dữ liệu cần backup | PVC/external store, backup và restore test |
| App không cần root writable toàn bộ | Cân nhắc `readOnlyRootFilesystem: true` + mount tạm hẹp |
| Volume permissions được kiểm chứng | UID/GID, fsGroup, modes, SELinux, readOnly mounts |
| Không mount đè tệp image ngoài ý định | Kiểm tra mountPath, seed từ đường dẫn khác |
| Không hardcode file vào writable layer như nguồn dữ liệu bền vững | Luồng xuất kết quả lên durable store |
| Controller có thể tạo Pod mới bất kỳ lúc nào | Deployment/StatefulSet/Job, autoscaling, eviction |
| Có quan sát trạng thái volume và Pod | `describe pod`, Events, node pressure, storage metrics |
| Cấu hình bảo mật dữ liệu tạm | PII/credential, retention, ACL, secure deletion theo yêu cầu |
| Có kiểm thử container restart | File layer mất, volume same Pod còn |
| Có kiểm thử Pod replacement | UID khác, emptyDir mới |
| Không nhầm giữa loại ephemeral volume | emptyDir, projected, CSI inline, generic ephemeral PVC |
| Có phương án rollback thay đổi mounts | Test staging, giới hạn namespace lab, không chỉnh node production |

## 21. Dọn dẹp lab và khôi phục môi trường

Trước khi xóa:

~~~bash
kubectl -n ephemeral-lab get pods -o wide
kubectl -n ephemeral-lab get pvc
kubectl -n ephemeral-lab get secrets,configmaps
kubectl -n ephemeral-lab get events --sort-by=.lastTimestamp
~~~

**Lab không chủ động tạo PVC**, nên nếu namespace có PVC không thuộc bài, cần xác minh quyền sở hữu trước khi dọn. Nếu dùng namespace chung do đội hạ tầng cấp, **chỉ xóa các Pod bạn tạo**:

~~~bash
kubectl -n ephemeral-lab delete pod lifecycle-demo memory-demo --ignore-not-found
~~~

Nếu `ephemeral-lab` **do bạn tạo riêng cho bài này**, không có tài nguyên khác cần giữ, bạn có thể xóa namespace:

~~~bash
kubectl delete namespace ephemeral-lab
~~~

**Không xóa namespace dùng chung.** Xóa namespace có thể xóa các tài nguyên namespaced khác như PVC, Secret và CustomResource; `kubectl get all` không liệt kê đầy đủ mọi loại đối tượng. Không cần sửa `/var/lib/kubelet`, mount node, container runtime, StorageClass hoặc node filesystem để hoàn thành lab. Đừng dùng hostPath/privileged để tìm “file emptyDir cũ” sau khi Pod bị xóa — đó không phải phương án phục hồi dữ liệu đáng tin cậy.

### 21.1. Mẫu báo cáo kết quả lab

~~~text
CONTEXT:          cluster/namespace được phép
POD_NAME:         lifecycle-demo
POD_UID_BEFORE:   <UID thực trước khi xóa>
WORKER_RESTARTS:  >= 1
LAYER_FILE_AFTER_CONTAINER_RESTART: absent
EMPTYDIR_FILE_AFTER_CONTAINER_RESTART: present
OBSERVER_READS_SHARED_DATA: yes
POD_UID_AFTER_RECREATE: <UID thực mới, khác UID cũ>
PREVIOUS_POD_MARKER_AFTER_RECREATE: absent
TMPFS_OPTIONAL:   pass / not run / blocked
RESULT:           pass / blocked + nguyên nhân
~~~

Không điền kết quả giả hoặc dùng UID/IP minh họa thay bằng chứng cluster thật. Với STEP 4, đây là **bài hướng dẫn thực hành**, không có khẳng định các lệnh đã được chạy trên cluster.

## Ghi nhớ

**Lớp ghi container và volume của Pod có vòng đời khác nhau.** File không nằm trên volume mount được ghi vào writable layer của **một instance container**, không được bảo đảm còn khi container được kubelet tạo lại. `emptyDir` thuộc **Pod cụ thể**, chia sẻ được giữa init/app/sidecar và thường giữ dữ liệu qua container restart trong **cùng Pod UID**, nhưng **không bền vững qua Pod deletion, replacement, eviction hoặc node failure**; Pod mới cùng tên vẫn có volume mới. `emptyDir: {}` tiêu thụ local storage và có nguy cơ DiskPressure/eviction, còn `emptyDir.medium: Memory` tiêu thụ memory/tmpfs và có nguy cơ OOM. `sizeLimit`, `ephemeral-storage` requests/limits và quyền mount giúp giới hạn tác động nhưng **không tạo durability**. ConfigMap/Secret/projected, CSI ephemeral, generic ephemeral PVC và PVC thông thường có nguồn dữ liệu/vòng đời khác nhau. **Hãy xác định nhu cầu dữ liệu trước khi chọn path mount: cache/tệp trung gian có thể mất dùng emptyDir; dữ liệu cần giữ phải được commit vào PVC/external store và có backup/restore phù hợp.** Đây là nền tảng để chạy Pod an toàn, quan sát đúng container restart so với Pod replacement và tránh mất dữ liệu khi Kubernetes tự động khôi phục workload.
