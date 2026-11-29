# EmptyDir dùng bộ nhớ và cách tính vào giới hạn tài nguyên

> **Chương: Volume tạm thời.** Bài thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **nguyên tắc trạng thái mong muốn và vận hành an toàn**. Chủ đề này đi sâu vào `emptyDir` có `medium: Memory` (tmpfs): lưu dữ liệu tạm ở đâu, bộ nhớ được tính cho ai, các giới hạn nào thực sự khống chế dữ liệu, và làm sao tránh OOM hoặc thiếu tài nguyên node.

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Mô tả vòng đời `emptyDir` và sự khác nhau giữa **volume trên bộ nhớ** và **volume dùng lưu trữ cục bộ của node**.
2. Giải thích tác dụng của `emptyDir.medium: Memory`, `emptyDir.sizeLimit` và tại sao tmpfs không phải PVC, cũng không phải vùng RAM được cấp phát trước.
3. Phân biệt **`requests.memory`**, **`limits.memory`**, **`sizeLimit`** và **`requests/limits.ephemeral-storage`**.
4. Mô tả cơ chế trang bộ nhớ tmpfs được tính vào **memory cgroup của container ghi/cấp phát**, cũng như rủi ro khi hai container chia sẻ một volume.
5. Phân biệt tình huống **`ENOSPC`** do giới hạn dung lượng tmpfs, **`OOMKilled`** do memory cgroup và **Evicted** do áp lực tài nguyên trên node.
6. Đọc được manifest Pod gồm hai container chia sẻ `emptyDir` trên RAM, đo dung lượng và mức dùng bộ nhớ mà không tạo áp lực nguy hiểm lên cluster.
7. Thiết kế `sizeLimit` và memory request/limit có headroom cho ứng dụng, chọn lại disk-backed `emptyDir` hoặc PVC khi yêu cầu không phù hợp.
8. Chẩn đoán Pod bị restart, file biến mất khi Pod thay thế, hoặc dashboard lưu trữ tạm không thể hiện phần dữ liệu tmpfs.

## 1. EmptyDir là gì và dữ liệu sống trong bao lâu?

`emptyDir` là một **volume tạm thời gắn với vòng đời Pod**. Kubernetes tạo không gian lưu trữ khi Pod được gán vào node; các container của cùng Pod có thể mount và chia sẻ volume đó ở cùng hoặc các đường dẫn khác nhau.

Đặc tính cốt lõi:

- Khi Pod được tạo và gán node, volume bắt đầu **rỗng**.
- Các container trong **cùng Pod** có thể đọc/ghi cùng file theo quyền hệ điều hành.
- Nếu một **container** crash và được kubelet restart **trong cùng Pod trên cùng node**, nội dung `emptyDir` thông thường **vẫn còn**.
- Nếu **Pod bị xóa, thay thế, bị evict hoặc được tái tạo trên node khác**, dữ liệu của volume cũ **không được chuyển theo** và mất khi volume cũ bị dọn.
- `emptyDir` không dùng cho backup, database bền vững hoặc trạng thái cần tồn tại qua việc thay Pod.

```mermaid
flowchart TD
    P["Pod UID 1 trên Node A"] --> V["emptyDir: scratch<br/>bắt đầu trống"]
    V --> W["Container writer<br/>ghi /scratch/result.bin"]
    V --> R["Container reader<br/>đọc /scratch/result.bin"]
    W --> C["Writer bị restart<br/>Pod UID vẫn là 1"]
    C --> V
    P --> D["Pod bị xóa / thay thế"]
    D --> X["Volume cũ bị dọn<br/>dữ liệu không theo Pod mới"]
    D --> N["Pod UID 2<br/>emptyDir mới bắt đầu trống"]
```

**Điểm cần phân biệt:** “Pod có cùng tên” không có nghĩa là “cùng Pod”. Một Pod được tạo lại với cùng `metadata.name` nhưng **UID mới** nhận một `emptyDir` mới. Với Deployment, Pod thay do rollout thường đổi cả tên và UID.

### 1.1 Ba dạng sử dụng trong thực tế

| Tình huống | Vì sao dùng `emptyDir`? | Rủi ro |
|---|---|---|
| Container xử lý dữ liệu sinh file trung gian | Hai bước xử lý trong cùng Pod cần chia sẻ output. | Mất output khi Pod thay; dữ liệu lớn có thể chiếm tài nguyên. |
| Sidecar và ứng dụng chia sẻ file cục bộ | Không phải dùng mạng/Service chỉ để chia sẻ file trong một Pod. | Cần quyền file phù hợp; một container có thể làm đầy volume. |
| Cache có thể tạo lại | Đọc/ghi nhanh và không yêu cầu persistence. | Cold start sau rollout, tăng tải backend khi cache bị mất. |
| Database, hàng đợi bền vững hoặc lưu dữ liệu người dùng | **Thường không phù hợp.** | Mất dữ liệu, không có cơ chế phục hồi lâu dài. |

**Các volume tạm thời khác không đồng nghĩa với `emptyDir`:** generic ephemeral volumes có thể dùng PVC được tạo theo Pod và cấu hình StorageClass; CSI ephemeral volumes có semantics khác tùy driver. Bài này chỉ tập trung vào `emptyDir`, đặc biệt loại memory-backed.

## 2. `emptyDir: {}` và `emptyDir.medium: Memory` khác nhau thế nào?

Một Pod có thể khai báo:

**Phương án A — `emptyDir` thông thường, dựa trên lưu trữ cục bộ của node:**

```yaml
volumes:
  - name: scratch-disk
    emptyDir:
      sizeLimit: 1Gi
```

**Phương án B — `emptyDir` trên bộ nhớ:**

```yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

Với `medium: Memory`, Kubernetes thiết lập volume bằng **tmpfs** trên hệ thống hỗ trợ (điển hình Linux). Dữ liệu được giữ dưới dạng các trang bộ nhớ của filesystem và được **tính vào sử dụng bộ nhớ** theo cơ chế kernel/cgroup, thay vì được hạch toán như dung lượng local ephemeral storage trên đĩa.

| Khía cạnh | `emptyDir: {}` / medium mặc định | `emptyDir.medium: Memory` |
|---|---|---|
| Môi trường lưu trữ chính | Lưu trữ cục bộ node được kubelet quản lý. | tmpfs, dữ liệu chiếm bộ nhớ. |
| Mục tiêu phù hợp | File scratch, log/artefact tạm, dữ liệu khá lớn có thể mất. | File nhỏ, truy cập nhanh, cache có kích thước giới hạn. |
| Tài nguyên hạch toán chủ yếu | **Local ephemeral-storage** cho emptyDir trên đĩa (cộng các nguồn local storage khác theo khả năng đo của kubelet). | **Memory usage** của container/Pod theo cgroup; không tính như disk emptyDir vào `ephemeral-storage`. |
| Có thể bị giới hạn bởi | `sizeLimit`, `ephemeral-storage` limit, dung lượng đĩa và node disk pressure. | `sizeLimit`, memory cgroup limit và memory pressure của node. |
| Nếu chạm ngưỡng | Kubelet có thể evict Pod do vượt giới hạn local storage hoặc node disk pressure; lỗi ghi phụ thuộc filesystem. | Ghi có thể báo `No space left on device` nếu tmpfs đầy; OOM/OOMKill hoặc node pressure nếu hết RAM trước. |
| Có bền vững sau khi Pod bị xóa? | Không. | Không. |
| `sizeLimit` có cấp sẵn dung lượng không? | Không. | Không. |
| Tác động tới memory app | Page cache/IO vẫn có tác động RAM node, dù accounting khác. | File data tmpfs tiêu thụ ngân sách RAM trực tiếp. |

Một số máy có cài **swap** và cấu hình node cho phép sử dụng swap. Không tự khẳng định tmpfs “không bao giờ có byte nào liên quan tới đĩa”: trên Linux, các trang tmpfs có thể chịu hành vi swap theo chính sách kernel/Kubernetes. Nếu dùng dữ liệu nhạy cảm, cần kiểm tra node swap, quyền file và threat model; `medium: Memory` **không phải một cơ chế mã hóa dữ liệu**.

### 2.1 `medium: Memory` không đồng nghĩa vùng RAM riêng dành sẵn

`sizeLimit: 64Mi` **không có nghĩa** scheduler giữ riêng 64Mi RAM cho Pod hoặc kubelet cấp phát sẵn 64Mi ngay khi mount. Đây là một **giới hạn dung lượng volume**, còn mức sử dụng tài nguyên tăng khi ứng dụng thực sự ghi/đọc dữ liệu và kernel quản lý trang.

Ngược lại, đặt `requests.memory: 64Mi` **không** có nghĩa volume có 64Mi dữ liệu miễn phí hoặc app được tự động cấp một tmpfs 64Mi. Memory request tham gia scheduling và cơ chế tài nguyên theo phiên bản; memory limit mới là một ranh giới cưỡng chế quan trọng.

## 3. Ba khái niệm dễ nhầm: sizeLimit, memory và ephemeral-storage

Đặt cạnh nhau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-budget-concept
  namespace: volume-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 64Mi
          ephemeral-storage: 100Mi
        limits:
          memory: 192Mi
          ephemeral-storage: 400Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 96Mi
```

Ở ví dụ này có **ba kiểu ngưỡng độc lập**:

1. **`emptyDir.sizeLimit: 96Mi`** — giới hạn dung lượng file được ghi vào **riêng volume tmpfs**; bản thân trường này không đặt request/limit memory của container.
2. **`resources.requests.memory: 64Mi`, `limits.memory: 192Mi`** — request để scheduler xét phân bổ và limit cho sử dụng bộ nhớ theo container; bao gồm memory của tiến trình và **trang tmpfs được quy cho container**.
3. **`requests/limits.ephemeral-storage`** — ngân sách **local ephemeral storage** theo hạch toán storage của kubelet như writable container layer, logs và disk-backed `emptyDir`; không dùng trường này để giới hạn RAM do `medium: Memory`.

**Sai lầm thường gặp:** người vận hành đặt `limits.ephemeral-storage: 400Mi`, ghi 300Mi vào `emptyDir.medium: Memory` rồi kỳ vọng hạn mức disk scratch quản lý dữ liệu đó. Với tmpfs, rào chắn trực tiếp hơn là **sizeLimit và memory accounting**, chứ không phải hạn mức storage trên đĩa.

### 3.1 Bảng câu hỏi và giới hạn chính xác

| Câu hỏi | Cơ chế trả lời | Không nên suy ra |
|---|---|---|
| Pod được scheduler đặt node dựa trên bao nhiêu RAM yêu cầu? | `requests.memory` và quy tắc effective Pod request. | Kubelet dành riêng một phần RAM vật lý cố định ngay từ lúc schedule. |
| Tiến trình và file tmpfs có thể làm container vượt RAM cho phép không? | `limits.memory` và cgroup. | `sizeLimit` bảo vệ mọi trường hợp OOM. |
| Bao nhiêu dữ liệu có thể nằm trong một tmpfs emptyDir? | `emptyDir.sizeLimit`, cùng giới hạn memory/node thực tế. | Dung lượng volume chắc chắn ghi đầy được dù node ít RAM. |
| Disk-backed emptyDir dùng bao nhiêu local storage? | Kubelet đo local ephemeral storage theo cấu hình/khả năng node. | Một giới hạn RAM là đủ quản lý dung lượng đĩa. |
| Memory-backed emptyDir có đếm trong `ephemeral-storage` limit không? | **Không theo cách hạch toán local ephemeral storage thông thường**; nó được tính vào memory. | Dashboard “ephemeral-storage thấp” đồng nghĩa RAM tmpfs thấp. |
| Nếu không khai báo `sizeLimit` thì tmpfs vô hạn? | Không; vẫn bị ràng buộc bởi dung lượng có thể dùng của node/cgroup và thiết lập tmpfs. | Không cần hạn mức vì đã có memory request. |

### 3.2 Mặc định khi `sizeLimit` không được đặt

Theo hành vi Kubernetes thường gặp, một memory-backed `emptyDir` không chỉ định `sizeLimit` có thể nhận giới hạn mount dựa trên **node allocatable memory**. Nếu container **không có memory limit**, tmpfs có thể dùng phần lớn bộ nhớ node trước khi gặp giới hạn thực khác.

Điều này **rất rủi ro** trên node chạy nhiều Pod. Không dựa vào giới hạn mount mặc định để bảo vệ node khỏi một ứng dụng ghi cache vô hạn. Nên thiết kế cả:

- `sizeLimit` đủ nhỏ so với nhu cầu hợp lý;
- `requests.memory` phản ánh mức sử dụng ứng dụng **cộng phần tmpfs dự kiến**;
- `limits.memory` có headroom cho tiến trình và trang tmpfs;
- metrics/alerts cho memory pressure, OOM, container restart và lượng dữ liệu volume.

Nếu có `LimitRange` hoặc `ResourceQuota` trong namespace, chúng có thể áp giới hạn mặc định hoặc từ chối Pod theo quy tắc admission; luôn kiểm tra hiệu lực trước khi coi manifest lab là production-ready.

## 4. Bộ nhớ tmpfs được tính cho container nào?

Đây là điểm học thuật quan trọng nhất của bài.

Với `emptyDir.medium: Memory`, khi một container **tạo/ghi và làm cấp phát trang tmpfs**, các trang bộ nhớ đó được **hạch toán vào memory cgroup của container theo cơ chế kernel**. Kubernetes giải thích đơn giản là **bộ nhớ volume được tính vào mức sử dụng bộ nhớ của container đã ghi dữ liệu**. Việc file ở đường mount không làm nó được miễn memory limit.

Ví dụ Pod có hai container chia sẻ cùng volume:

- Container `writer` có memory limit **128Mi**.
- Container `reader` có memory limit **64Mi**.
- Writer ghi một file **40Mi** vào `/scratch`.
- Reader chỉ đọc file đó.

Trong mô hình thông thường, 40Mi trang tmpfs được tính chủ yếu về phía **container đã ghi/cấp phát**, tức writer, **không tự động chia đôi 20Mi cho mỗi container**. Reader vẫn tốn bộ nhớ riêng cho tiến trình/cache của mình. Nếu writer đã có 95Mi sử dụng bộ nhớ khác, 40Mi file tmpfs có thể đưa nó vượt 128Mi và gặp OOM **dù sizeLimit của volume là 64Mi và reader còn nhiều RAM**.

```mermaid
flowchart TD
    subgraph POD["Pod có emptyDir Memory dùng chung"]
        W["Container writer<br/>limit 128Mi"]
        R["Container reader<br/>limit 64Mi"]
        TMP["tmpfs /scratch<br/>sizeLimit 64Mi"]
        W -->|"Ghi/cấp phát trang 40Mi"| TMP
        TMP -->|"Đọc file"| R
    end
    TMP -.-> ACCOUNT["Trang tmpfs được hạch toán<br/>vào memory cgroup cấp phát/ghi"]
    ACCOUNT --> W
    W --> OVER["Nếu process memory + tmpfs<br/>vượt limit: có nguy cơ OOM"]
```

**Không đồng nhất file size với số byte cgroup:** memory accounting có page cache, metadata, filesystem/kernel overhead và chia sẻ trang. Con số `du -sh`, `df -h`, `kubectl top` và `memory.current` có thể khác nhau vì đo **những đại lượng khác nhau**. Với cgroup v1/v2, kernel, charge ownership và hành vi reclaim/swap, phép quy trách nhiệm chính xác cho trang chia sẻ có thể phức tạp. Hãy dùng mô hình “bên ghi có thể chịu chi phí bộ nhớ” để thiết kế ngân sách, không dùng nó làm định luật rằng mọi byte sẽ luôn xuất hiện đúng trong một cột dashboard.

### 4.1 Cùng một volume, nhiều container: nguy cơ phân bổ không đều

| Trường hợp | Tác động thường gặp |
|---|---|
| Một container writer ghi nhiều, reader đọc ít | Writer có thể chạm limit memory trước, dù reader chưa chạm limit. |
| Sidecar ghi log/buffer vào tmpfs lớn | Sidecar có thể OOM dù container chính gần như không dùng RAM. |
| App và sidecar cùng ghi volume | Chi phí memory được quy theo các trang được cấp phát/ghi, không chia đều theo “số container”. |
| Writer crash rồi được restart trong cùng Pod | File emptyDir vẫn còn; **không** giả định toàn bộ memory cost của file biến mất theo process restart. |
| Container reader mở file lớn | Đọc file có thể phát sinh thêm chi phí memory riêng như buffer/application heap. |
| Pod bị thay thế | File và volume cũ mất; Pod mới nhận emptyDir trống dù tên workload/Deployment vẫn như cũ. |

**Vì vậy, giới hạn của volume là giới hạn dữ liệu dùng chung, không phải cơ chế bảo đảm “mỗi container có quota riêng”**. Nếu ứng dụng cần cô lập chi phí giữa các container, cân nhắc volume riêng, giới hạn ghi của ứng dụng hoặc thay đổi kiến trúc.

### 4.2 Memory request có tính phần tmpfs không?

Scheduler xem **memory request khai báo** của container/Pod, không thể đoán ứng dụng sẽ ghi bao nhiêu dữ liệu vào tmpfs trong tương lai. Nếu writer có base memory khoảng 40Mi và thường tạo file cache 50Mi, đặt `requests.memory: 32Mi` có thể dẫn đến **undersized scheduling**, dù YAML được chấp nhận.

Một nguyên tắc lập ngân sách thực dụng:

```text
Memory request dự kiến
≈ mức tiến trình hoạt động bình thường
 + lượng dữ liệu tmpfs thường tồn tại
 + phần headroom hợp lý cho dao động.

Memory limit cần xem xét
≥ mức tiến trình đỉnh dự kiến
 + lượng dữ liệu tmpfs đỉnh thực tế
 + overhead phù hợp,
nhưng vẫn phải nằm trong năng lực node và quota.
```

Đây là **mô hình ước tính**, không phải công thức bảo đảm. Một số trang có thể được chia sẻ, reclaim hoặc chịu overhead khác; HPA, VPA, limits/requests và môi trường Java/Go/Node.js có hành vi bộ nhớ riêng. Cần đo bằng workload thử nghiệm thực, có sự cố/traffic gần với production.

### 4.3 Pod-level memory resources (khi cluster hỗ trợ)

Các phiên bản Kubernetes mới có thể hỗ trợ **Pod-level resources** (ví dụ `Pod.spec.resources.requests/limits.memory`) và tùy phiên bản/feature gate có cơ chế điều chỉnh tài nguyên tại chỗ. Tuy nhiên:

- Không suy rằng mọi cluster đã hỗ trợ `Pod.spec.resources`; cần kiểm tra Kubernetes version/feature gate/node/OS.
- Khi có ngân sách memory cấp Pod, tổng sử dụng bộ nhớ các container và tmpfs chịu ràng buộc ở các tầng được runtime hỗ trợ.
- Pod-level limit **không thay** `emptyDir.sizeLimit`; vẫn phải quản lý dung lượng file tmpfs và hành vi từng container.
- In-place resize Pod/Container resources không bảo đảm ứng dụng tự giảm cache, cũng không hồi sinh dữ liệu emptyDir đã mất khi Pod bị thay.

Nếu không có nhu cầu dùng Pod-level resources, ví dụ chính của bài chỉ dùng **container-level resources** phổ biến để tránh phụ thuộc feature gate mới.

## 5. Phân biệt `sizeLimit` với tình trạng OOM và ENOSPC

### 5.1 Trường hợp A — Volume đầy trước khi RAM chạm limit

Giả sử:

- `emptyDir.sizeLimit = 16Mi`;
- container memory limit = `256Mi`;
- tiến trình đang dùng khoảng 30Mi và cố ghi một file 20Mi.

Tmpfs có thể hết dung lượng ở ngưỡng 16Mi trước khi đạt memory limit. Lệnh ghi có thể nhận lỗi **`No space left on device` (ENOSPC)**, dù node còn RAM và container chưa OOM.

Tại thời điểm đó:

- Pod **không nhất thiết bị restart**; tiến trình có thể xử lý lỗi ghi.
- Không khẳng định mọi lần vượt `sizeLimit` sẽ gây `OOMKilled`.
- Nâng memory limit riêng lẻ **không tăng được sizeLimit của volume**.

### 5.2 Trường hợp B — Container OOM trước khi volume đầy

Giả sử:

- `emptyDir.sizeLimit = 512Mi`;
- container memory limit = `128Mi`;
- ứng dụng/heap đang dùng 100Mi và writer muốn ghi thêm 80Mi.

Dù tmpfs còn sức chứa, **cgroup memory limit có thể bị chạm trước**. Kernel có thể OOM kill container hoặc tiến trình liên quan, tùy tình trạng bộ nhớ và cơ chế kernel/kubelet. Pod có thể hiển thị `OOMKilled`, `restartCount` tăng.

**Không xem `sizeLimit: 512Mi` là bảo đảm có thể ghi 512Mi file**. Với memory-backed volume, ngân sách memory của tiến trình và file phải được xét chung.

### 5.3 Trường hợp C — Memory request thấp, không có memory limit

Pod không có memory limit hoặc LimitRange không áp limit; `sizeLimit` rất lớn hoặc không có. Scheduler có thể đặt Pod dựa trên request nhỏ, nhưng lúc runtime app ghi nhiều vào tmpfs, node có thể chịu **MemoryPressure**. Kubelet có thể evict Pod theo chính sách tài nguyên; trong tình huống nghiêm trọng còn có OOM từ kernel/node.

Một container thiếu memory limit **không** có nghĩa nó được node cấp RAM vô hạn. Đây là rủi ro cho cả những workload khác trên node.

### 5.4 Trường hợp D — Disk-backed emptyDir vượt local storage limit

Khi dùng `emptyDir: {}` trên lưu trữ cục bộ node, việc đo `ephemeral-storage` là phù hợp hơn: kubelet có thể tính writable layer, logs và disk emptyDir theo cơ chế hiện có. Nếu vượt giới hạn hoặc node thiếu disk, có thể xuất hiện **eviction do local ephemeral storage / DiskPressure**.

Đừng lấy kết luận đó áp nguyên xi lên `emptyDir.medium: Memory`. Có thể cả hai gây ảnh hưởng node nhưng **cơ chế hạch toán và cách chẩn đoán khác nhau**.

### 5.5 Bảng phân biệt triệu chứng

| Dấu hiệu | Nguyên nhân khả dĩ | Điều cần kiểm chứng |
|---|---|---|
| Lệnh ghi file báo `No space left on device` | Tmpfs đạt `sizeLimit` hoặc rào cản dung lượng filesystem. | `df -h /scratch`, `du -sh /scratch`, Pod volume spec. |
| Container terminated reason `OOMKilled` | Vượt memory cgroup (process + tmpfs và các trang liên quan). | `describe pod`, `containerStatuses[].lastState`, memory metrics, sizeLimit. |
| Pod status `Evicted`, node MemoryPressure | Thiếu bộ nhớ node, kubelet chọn Pod để evict. | Node conditions, Pod events, usage/requests, nguồn memory pressure. |
| Pod `Evicted` do ephemeral-storage | Vượt local ephemeral storage hoặc disk pressure. | Disk emptyDir, logs, writable layer, `ephemeral-storage`; không chỉ nhìn memory tmpfs. |
| Dashboard storage thấp, container memory tăng | Tmpfs hạch toán memory, không phải local ephemeral storage. | `medium: Memory`, cgroup metrics, `du`/`df`. |
| Container restart nhưng file vẫn có | `emptyDir` còn vì Pod chưa thay. | Pod UID, restart count, volume mount. |
| Sau rollout file biến mất | Pod mới có `emptyDir` mới. | Pod UID trước/sau, Deployment revision/ReplicaSet. |
| Reader không đọc được file | File ownership/mode, mountPath hoặc SELinux/permissions. | `securityContext`, `fsGroup`, `ls -l`, application error. |

## 6. Lab: Pod hai container chia sẻ memory-backed emptyDir

> **An toàn:** chỉ chạy trên namespace lab được cấp quyền. Bài dùng một tệp giả 8Mi trong volume được giới hạn **32Mi**, writer memory limit **128Mi** và reader memory limit **64Mi**. Không chạy lệnh ghi vô hạn hoặc thử ép OOM trên node dùng chung. Không dùng dữ liệu nhạy cảm trong file lab.

### 6.1 Chuẩn bị và kiểm tra context

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace volume-lab
kubectl get limitrange,resourcequota -n volume-lab
```

Nếu namespace chưa tồn tại và bạn **được phép tạo trên cluster lab**:

```bash
# LỆNH GHI chỉ dùng ở cluster lab đã được cấp quyền.
kubectl create namespace volume-lab
```

Nếu policy yêu cầu admission/registry khác, cần dùng image do tổ chức phê duyệt. Không hạ Pod Security hoặc dùng privileged/root một cách tùy tiện để chạy lab.

### 6.2 Manifest hoàn chỉnh

Lưu tệp `memory-emptydir-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-emptydir-demo
  namespace: volume-lab
  labels:
    app: memory-emptydir-demo
spec:
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Starting bounded memory-backed emptyDir write"
          dd if=/dev/zero of=/scratch/lab.bin bs=1M count=8
          echo ready > /scratch/ready.txt
          echo "Lab file ready"
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while [ ! -f /observe/ready.txt ]; do
            sleep 1
          done
          echo "Shared tmpfs volume is readable"
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /observe
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Giải thích manifest:**

- Một `volume scratch` có `medium: Memory`, `sizeLimit: 32Mi`.
- Hai container dùng **cùng volume**, nhưng mount dưới hai đường dẫn khác nhau: `/scratch` (writer) và `/observe` (observer).
- Observer mount `readOnly: true` để giảm nguy cơ tình cờ ghi; điều này **không** làm dữ liệu trở thành bền vững.
- Writer ghi tệp giả **8Mi**, an toàn hơn so với thử lấp đầy memory limit.
- Memory limit writer **128Mi** và observer **64Mi** là ranh giới container riêng; **32Mi sizeLimit không được cộng tự động vào requests**.
- `securityContext.runAsNonRoot`, `fsGroup` và các quyền hạn chế giúp biểu diễn cách mount trong Pod giảm quyền. Một số runtime/security policy có thể điều chỉnh quyền file theo cách khác; cần kiểm tra khi bị `Permission denied`.
- `readOnlyRootFilesystem: true` chỉ khóa ghi vào root filesystem của container; volume mount writable `/scratch` vẫn có thể ghi theo cấu hình.
- `exec sleep 3600` giữ container chạy để quan sát; **đây không phải tiến trình ứng dụng production**.

**Không thử đặt `limits.memory: 16Mi` để “được quyền ghi 32Mi”**. Dữ liệu tmpfs tính vào bộ nhớ writer, có thể làm container OOM.

### 6.3 Kiểm tra YAML trước khi ghi và triển khai

```bash
kubectl apply --dry-run=server -f memory-emptydir-demo.yaml
kubectl diff -f memory-emptydir-demo.yaml

# LỆNH GHI, sau khi xác nhận context/namespace lab:
kubectl apply -f memory-emptydir-demo.yaml

# Quan sát trạng thái:
kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl describe pod memory-emptydir-demo -n volume-lab
kubectl logs pod/memory-emptydir-demo -n volume-lab -c writer
kubectl logs pod/memory-emptydir-demo -n volume-lab -c observer
```

Kỳ vọng: Pod Running, logs chỉ thông báo file sẵn sàng, **không có dữ liệu nhạy cảm**. `kubectl diff` có thể trả exit code 1 nếu có thay đổi dự kiến; server dry-run **không chứng minh** node còn đủ RAM tại thời điểm chạy.

Nếu Pod Pending, đọc `describe pod`: image pull/admission/LimitRange/ResourceQuota/scheduling đều có thể là nguyên nhân. Nếu lỗi ghi `Permission denied`, kiểm tra mount/group/file mode trước khi nâng quyền.

### 6.4 Kiểm tra tmpfs capacity và dữ liệu đã ghi

Từ writer:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- df -h /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- du -sh /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- ls -lh /scratch
```

Từ observer:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- df -h /observe
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- ls -lh /observe
```

Cần giải thích kết quả:

- `df -h` hiển thị tổng/đã dùng/còn lại của **mount tmpfs** theo filesystem, không phải tổng RAM hiện dùng của container.
- `du -sh` ước lượng dung lượng file dưới đường dẫn; có thể khác `df` do metadata, block allocation, file đã unlink mà còn mở.
- Hai container nhìn **cùng nội dung volume**, nhưng không đồng nghĩa chi phí memory chia đôi.
- `sizeLimit: 32Mi` thường thể hiện trong giới hạn mount; nếu khác, đọc Kubernetes/kubelet/runtime của cluster và policy áp lên Pod.

### 6.5 Xem memory usage và memory limit

Nếu metrics-server được cài và bạn có quyền:

```bash
kubectl top pod memory-emptydir-demo -n volume-lab --containers
kubectl get pod memory-emptydir-demo -n volume-lab -o yaml
```

`kubectl top` phản ánh metrics sử dụng RAM theo nguồn metrics được cài đặt, **không phải công cụ đo chính xác byte tmpfs** và không nhất thiết cho biết toàn bộ ownership cgroup. Để hiểu sâu hơn, có thể xem các chỉ số cgroup **chỉ đọc** trong container lab.

Ví dụ kiểm tra cgroup v2/v1 tùy node:

```bash
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- sh -c '
  if [ -f /sys/fs/cgroup/memory.current ]; then
    echo "cgroup v2 memory.current:"
    cat /sys/fs/cgroup/memory.current
    echo "cgroup v2 memory.max:"
    cat /sys/fs/cgroup/memory.max
  elif [ -f /sys/fs/cgroup/memory/memory.usage_in_bytes ]; then
    echo "cgroup v1 memory.usage_in_bytes:"
    cat /sys/fs/cgroup/memory/memory.usage_in_bytes
    echo "cgroup v1 memory.limit_in_bytes:"
    cat /sys/fs/cgroup/memory/memory.limit_in_bytes
  else
    echo "No known cgroup memory interface visible"
  fi
'
```

Không phải mọi runtime/container đều expose đúng layout trên. Nếu không đọc được, **không nâng Pod thành privileged chỉ để đọc cgroup**. Nhờ đội platform xem metrics kubelet/cAdvisor, node hoặc công cụ observability đã duyệt.

Trên cgroup v2 có thể xem một số thành phần sử dụng memory qua `memory.stat`, nhưng diễn giải `shmem`, `file`, `anon` và cache cần hiểu cách kernel accounting. **Tổng memory usage không bằng tổng dung lượng file trên tmpfs**, và một lần đo không đủ cho sizing production.

### 6.6 Phép ghi bổ sung an toàn, không thử OOM

Nếu Pod vẫn khỏe, writer có thể ghi thêm một tệp nhỏ **4Mi** trong volume 32Mi (tổng file lab khoảng 12Mi, chưa kể metadata):

```bash
# LỆNH GHI vào volume lab; không chạy lặp vô hạn.
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  dd if=/dev/zero of=/scratch/second.bin bs=1M count=4

kubectl exec -n volume-lab memory-emptydir-demo -c writer -- df -h /scratch
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- du -sh /scratch
kubectl top pod memory-emptydir-demo -n volume-lab --containers
```

So trước/sau: dung lượng tmpfs tăng theo file mới và container memory có thể thay đổi. Tuy nhiên metrics có **độ trễ** và memory của process/runtime cũng biến động. Đừng yêu cầu các số phải khớp chính xác 4Mi.

Nếu thấy Pod `OOMKilled`, tăng restart, memory pressure hoặc timeout bất thường, **dừng thử nghiệm**, xem events và rà soát resource limits/điều kiện node. Không tiếp tục ghi file để “chứng minh OOM”.

## 7. Thực hành về vòng đời: restart container khác thay Pod

Trong lab, sau khi ghi tệp `lab.bin`, bạn cần biết **điều gì làm mất dữ liệu**.

| Hành động | Có cùng Pod UID sau hành động? | EmptyDir có còn dữ liệu cũ không? |
|---|---|---|
| Container writer restart trong cùng Pod | Có. | Thông thường **còn**, trừ khi app tự xóa/ghi đè. |
| Observer container restart trong cùng Pod | Có. | Thông thường **còn**. |
| `kubectl delete pod` rồi tạo Pod mới cùng tên | Không (UID mới). | **Không**, volume mới bắt đầu trống. |
| Deployment rollout tạo Pod thay thế | Pod mới có UID khác. | **Không**, mỗi Pod nhận emptyDir riêng. |
| Pod bị evict hoặc node mất và controller tạo Pod thay | Pod mới khác. | **Không thể dựa vào volume cũ**; dữ liệu tạm không di chuyển theo. |
| Restart tiến trình bên trong container mà container vẫn chạy | Pod UID giữ nguyên. | Còn, nếu app không dọn file. |

### 7.1 Bài thực hành kiểm tra Pod bị tạo lại

Manifest ở phần 6 luôn ghi `lab.bin` khi writer khởi động, nên nếu xóa và tạo lại Pod, bạn **vẫn thấy `lab.bin` trong volume mới**. Đừng dùng việc file đó xuất hiện làm bằng chứng volume cũ được giữ lại.

Để chứng minh đúng, tạo một **marker riêng mà startup script không tự tạo**:

```bash
# LỆNH GHI nhỏ trong namespace lab:
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  sh -c 'echo old-pod-marker > /scratch/manual-marker'

# Đọc Pod UID và marker để ghi nhận trước:
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl exec -n volume-lab memory-emptydir-demo -c observer -- \
  ls -l /observe/manual-marker
```

Nếu được phép thử tạo lại Pod lab:

```bash
# LỆNH GHI: chỉ xóa đúng Pod lab của bạn.
kubectl delete pod memory-emptydir-demo -n volume-lab
kubectl apply -f memory-emptydir-demo.yaml

kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.metadata.uid}{"\n"}'

# Kiểm tra marker không được tái tạo trong volume mới:
kubectl exec -n volume-lab memory-emptydir-demo -c writer -- \
  sh -c 'if [ ! -e /scratch/manual-marker ]; then echo "New Pod has no old marker"; else echo "Unexpected marker exists"; fi'
```

Kỳ vọng: **UID thay đổi**, marker chỉ có trong Pod cũ không còn; `lab.bin` có thể xuất hiện vì startup script vừa ghi lại tệp **mới**, không phải do volume persistent.

**Không thực hiện bài thử này với workload production** có data/caches khó tạo lại hoặc có yêu cầu sẵn sàng cao.

### 7.2 Init container và dữ liệu tmpfs

Một trường hợp thường gặp: **init container** tải/generate một file rồi app container dùng sau. EmptyDir tồn tại trong suốt Pod, nên app có thể đọc file từ init container ngay cả khi init container đã hoàn tất.

Nhưng cần lưu ý:

- File tmpfs vẫn là dữ liệu của volume; **không** mặc định giải phóng bộ nhớ chỉ vì init process kết thúc.
- Cách charge pages cho cgroup và tái sử dụng volume phụ thuộc kernel/runtime; hãy theo dõi **tổng memory Pod, container cgroups và node** theo môi trường thực.
- Các quy tắc **effective Pod requests/limits** cho init containers khác container thông thường; không tính bằng tổng đơn giản.
- Dữ liệu init viết vào memory-backed emptyDir có thể khiến app gặp áp lực RAM ngay sau khi khởi động.

**Không nên** dùng init container để tạo file khổng lồ trên tmpfs rồi giả định app container có đầy đủ memory limit của riêng nó mà không chịu chi phí dữ liệu chung.

## 8. Hướng dẫn sizing và kiểm soát rủi ro

### 8.1 Xác định dữ liệu thực sự cần nằm trên RAM

Trước khi chọn `medium: Memory`, hãy hỏi:

1. Dữ liệu tồn tại bao lâu, kích thước bình thường và lớn nhất là bao nhiêu?
2. Cache có thể tạo lại khi Pod thay thế không? Nếu không, cần storage bền vững hơn.
3. Có thể giới hạn writer ở cấp ứng dụng không (quota, TTL, max-cache-size, max-items)?
4. Tải peak có thể khiến tmpfs tăng đột biến không?
5. Node có đủ RAM khi nhiều Pod cùng ghi dữ liệu không?
6. Nhu cầu performance có thực sự đủ để đánh đổi RAM thay vì disk-backed emptyDir không?
7. Các ứng dụng chạy ở Linux/Windows, cgroup v1/v2, swap policy nào?
8. Có các sidecar/init container cũng ghi chung volume không?
9. Khi OOM, Pod có thể tự phục hồi mà không mất dữ liệu quan trọng không?
10. Có metric/alert phát hiện gần đầy volume và memory limit không?

### 8.2 Ví dụ lập ngân sách định lượng

Giả sử một ứng dụng tiêu thụ:

| Thành phần | Bộ nhớ dự kiến |
|---|---:|
| RSS/heap của tiến trình lúc tải bình thường | 90Mi |
| Buffer/ngăn xếp/overhead hệ điều hành trong cgroup | 20Mi |
| Dữ liệu tmpfs thường tồn tại | 40Mi |
| Dao động tải/GC/cache/metadata | 30Mi |
| **Tổng sizing tham khảo** | **180Mi** |

Một cách thiết kế thử nghiệm **không phải giá trị bắt buộc**:

- `requests.memory` xấp xỉ mức bình thường cộng phần tmpfs thường dùng, ví dụ **160Mi**, theo dữ liệu đo.
- `limits.memory` có headroom, ví dụ **256Mi** nếu node và quota cho phép.
- `sizeLimit` được giới hạn theo nhu cầu file, ví dụ **64Mi**, không đặt 256Mi chỉ vì memory limit là 256Mi.
- Theo dõi peak heap/working set/tmpfs và điều chỉnh qua load test thực.

**Không cộng requests.memory và sizeLimit thành hai reservation của scheduler.** Request là ngân sách scheduling; sizeLimit là ngưỡng dung lượng filesystem. Tuy nhiên khi **ước tính request hợp lý**, phải tính phần dữ liệu tmpfs dự kiến vào nhu cầu memory tổng thể.

### 8.3 Vì sao đặt sizeLimit nhỏ đôi khi tốt hơn memory limit lớn?

Nếu ứng dụng vô tình ghi vô hạn vào cache:

- Với `sizeLimit` nhỏ, filesystem trả lỗi ghi khi gần đầy; ứng dụng có cơ hội xử lý và xóa cache theo logic.
- Nếu `sizeLimit` rất lớn nhưng memory limit nhỏ, container có thể bị OOMKill trước khi app kịp xử lý lỗi ghi.
- Nhưng `sizeLimit` quá nhỏ cũng gây lỗi chức năng nếu app cần file lớn hơn hợp lệ.
- Vì vậy cần **cả giới hạn file và ngân sách RAM**, kết hợp handling lỗi ở ứng dụng và alert.

Không biến `sizeLimit` thành thay thế thiết kế xử lý lỗi: app phải biết xóa file cũ, hạn chế số lượng file, xử lý write failure và không ghi đè dữ liệu đang dùng một cách không an toàn.

### 8.4 Multi-container/sidecar: ai có thể làm cạn bộ nhớ?

Với Pod có app, sidecar proxy và agent log:

- Tránh mount chung một thư mục tmpfs writable cho nhiều container nếu không có lý do.
- Dùng `readOnly: true` cho container chỉ cần đọc.
- Mỗi writer cần giới hạn dữ liệu ứng dụng, không chỉ tin vào volume sizeLimit chung.
- Giới hạn RAM của **container tạo dữ liệu** phải có headroom cho tmpfs.
- Hạn chế thư mục chứa dữ liệu nhạy cảm; file permissions/SELinux, securityContext và mount path phải được kiểm tra.
- Dùng metric per-container **và** per-Pod/node để phát hiện một writer gây áp lực cho cả Pod.

### 8.5 Dữ liệu nhạy cảm và swap

Tmpfs không phải cơ chế kiểm soát bí mật. Dữ liệu trên volume vẫn được tiến trình trong Pod có quyền file đọc được; container bị chiếm có thể sao chép dữ liệu ra mạng. Tùy cấu hình node, swap có thể làm rủi ro lưu trữ dữ liệu nhạy cảm thay đổi.

Nếu là thông tin xác thực, cân nhắc Kubernetes Secret/projected volume, Secrets Store CSI Driver, workload identity hoặc cơ chế do đội security duyệt. Nhưng bất kể cơ chế nào, ứng dụng sử dụng bí mật vẫn cần bảo vệ quyền, log, memory dumps, core dumps và network egress.

## 9. Đo đạc và quan sát sản xuất

### 9.1 Nhìn ba lớp song song

Khi workload dùng tmpfs, nên quan sát:

| Lớp | Tín hiệu | Ý nghĩa |
|---|---|---|
| Filesystem tmpfs | `df` capacity/used/free, `du` và số file | Phát hiện volume sắp đầy, lỗi ENOSPC. |
| Memory container/Pod | RSS/working set/usage, `OOMKilled`, restartCount, cgroup usage | Phát hiện chi phí bộ nhớ của dữ liệu và process. |
| Node | Node MemoryPressure, allocatable vs actual, evictions, kubelet events | Phát hiện oversubscription hoặc áp lực toàn node. |

Không chỉ xem biểu đồ `ephemeral-storage` vì memory-backed emptyDir **không được hạch toán như disk-backed emptyDir**. Dữ liệu tmpfs có thể tăng mà local ephemeral-storage chart trông vẫn bình thường.

### 9.2 Chỉ số và cảnh báo nên thiết lập

Gợi ý hướng metric/alert (tên cụ thể tùy stack Prometheus, kubelet, cAdvisor và CNI):

- Tỷ lệ dung lượng tmpfs đang dùng so với `sizeLimit` hoặc mount size, nếu có metric đáng tin.
- Memory usage/container working set so với memory limit, kèm **trend**, không chỉ một điểm.
- Tần suất `OOMKilled`, container restart và crash loop.
- Kubelet eviction events và Node MemoryPressure.
- Thời gian tạo lại cache sau Pod rollout, latency hoặc error rate khi tmpfs bị xóa.
- Tần suất lỗi `ENOSPC` và phản ứng của ứng dụng.
- Số Pod cùng dùng memory-backed volumes trên một node; nguy cơ tổng yêu cầu/bùng RAM.

**Thận trọng:** `kubectl top pod` và một số dashboard phản ánh working set thay vì toàn bộ page accounting; cgroup v1/v2 và runtime có thể khác cách biểu diễn tmpfs. Hãy kiểm chứng pipeline metrics trước khi dùng một alert threshold làm cam kết tài nguyên.

### 9.3 Bài tập đọc trạng thái Pod

Các lệnh sau chỉ đọc API, không cần sửa node:

```bash
kubectl get pod memory-emptydir-demo -n volume-lab -o wide
kubectl describe pod memory-emptydir-demo -n volume-lab
kubectl get pod memory-emptydir-demo -n volume-lab -o yaml

kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
kubectl get pod memory-emptydir-demo -n volume-lab \
  -o jsonpath='{.status.containerStatuses[*].lastState}{"\n"}'
kubectl get events -n volume-lab --sort-by=.metadata.creationTimestamp
```

Nếu container đã restart, đọc nguyên nhân từ `lastState.terminated.reason`, exit code, message và events; đừng phán đoán OOM chỉ vì tiến trình bị kill. Nếu Pod đã bị Evicted, Pod object có thể không còn Running và volume dữ liệu cũ không còn truy cập; cần dùng node events/metrics lưu trữ sẵn.

## 10. Runbook khi Pod lỗi với memory-backed emptyDir

### 10.1 Pod bị OOMKilled

1. Xác nhận đúng context, Pod UID, namespace và container nào terminated.
2. Đọc `describe pod`, `lastState.terminated.reason`, `restartCount` và node conditions.
3. Đọc `volumes[].emptyDir.medium/sizeLimit`, `resources.requests/limits.memory` của **từng container**.
4. Xem container writer nào tạo dữ liệu; kiểm tra `du/df` khi còn truy cập được.
5. So memory process/heap với tmpfs usage, cgroup metrics và lưu lượng thực.
6. Nếu app có giới hạn cache riêng, giảm số byte/file, dùng TTL, dọn file không còn dùng.
7. Đánh giá lại memory request/limit và `sizeLimit` **cùng nhau**, không chỉ tăng limit theo phản xạ.
8. Nếu RAM không đủ cho dữ liệu, chuyển scratch sang disk-backed emptyDir hoặc storage phù hợp; thử staging trước.
9. Nếu đang production, cân nhắc tính chất dữ liệu mất khi Pod bị thay và có kế hoạch rollback.

### 10.2 Ghi file lỗi ENOSPC nhưng Pod vẫn Running

1. Đọc error của tiến trình: `No space left on device` không nhất thiết là node disk đầy.
2. Dùng `df -h` tại đúng mount path để kiểm tra tmpfs size/used.
3. So với `emptyDir.sizeLimit`, xác định file cũ/temporary files đang chiếm chỗ.
4. Xem ứng dụng có handle write failure hoặc xóa cache cũ không.
5. Không tăng `sizeLimit` vượt ngân sách memory limit/node hiện có chỉ để tắt lỗi.
6. Nếu cần dung lượng file lớn và ưu tiên tính ổn định, cân nhắc disk-backed volume hoặc storage khác.

### 10.3 Pod bị Evicted do MemoryPressure

1. Xác minh event reason và node condition thực, không nhầm với `DiskPressure`.
2. Kiểm kê các Pod trên node, requests/limits và memory-backed volumes.
3. Xác định container writer có request thấp so với usage thực không.
4. Kiểm tra lịch sử áp lực node, scheduling/overcommit, autoscaler và QoS.
5. Giảm cache/hạn mức cho workload hoặc tăng capacity theo chính sách.
6. Không coi `emptyDir` là lưu trữ bền vững sau eviction; phục hồi dữ liệu từ nguồn chính nếu có.

### 10.4 Ma trận lỗi và hướng điều tra

| Triệu chứng | Lớp nghi vấn | Việc cần làm đầu tiên |
|---|---|---|
| `OOMKilled` sau khi cache tăng | Container memory cgroup | So memory limit, tmpfs usage, process memory và container writer. |
| File tạm mất sau rollout | Pod lifecycle | Kiểm tra Pod UID mới và việc startup script có tự tạo lại file không. |
| `No space left on device` trên `/scratch` | tmpfs mount size | `df -h /scratch` và `sizeLimit`, không mặc định node disk full. |
| Chỉ observer đọc file lỗi | File ownership/readOnly mount/UID/GID | Xem `ls -l`, `fsGroup`, đường mount và mode. |
| Memory Pod tăng dù disk storage ổn | `medium: Memory` | Xem memory usage và tmpfs mount thay vì chỉ ephemeral-storage. |
| Container writer restart liên tục | Memory hoặc startup logic | `lastState`, `kubectl logs --previous`, volume size và application errors. |
| Node MemoryPressure dù requests thấp | Underestimated memory requests/oversubscription | So request và usage thực, cache tmpfs, workload khác. |
| Pod mới Pending vì không đủ memory | Scheduling request lớn/LimitRange | Xem FailedScheduling, quota/requests và node allocatable. |
| `kubectl top` không tăng đúng 8Mi | Metric delay/working set/cgroup accounting | Đợi chu kỳ metrics, so cgroup stats và `df/du`, không đòi chính xác. |
| Writer chạy được nhưng observer bị `Permission denied` | SecurityContext/fsGroup/mount | Kiểm tra runAsUser/group, mode file và mount readOnly. |
| DiskPressure nhưng volume memory-backed | Những nguồn disk khác trên node | Xem logs, writable layer, disk-backed emptyDir của các Pod khác; không quy hết cho tmpfs. |
| Trên node dùng swap, nhạy cảm dữ liệu | Swap/kernel/node security | Kiểm tra chính sách swap và threat model, không coi tmpfs là mã hóa. |

## 11. So sánh lựa chọn storage và tác động tài nguyên

| Nhu cầu | Lựa chọn nên đánh giá | Vì sao |
|---|---|---|
| File scratch nhỏ, truy cập nhanh, tạo lại được | `emptyDir.medium: Memory` với `sizeLimit`. | Độ trễ thấp nhưng dùng ngân sách RAM; cần tránh OOM. |
| File scratch lớn hoặc streaming dữ liệu nhiều | Disk-backed `emptyDir`, `sizeLimit` và ephemeral-storage controls. | Ít chiếm memory trực tiếp hơn nhưng chịu node disk pressure/IO. |
| Dữ liệu cần tồn tại qua Pod rollout/restart | PVC/PV hoặc object storage. | EmptyDir gắn với Pod nên không đảm bảo persistence. |
| Chia sẻ file giữa nhiều Pod trên node khác nhau | NFS/CSI/PVC RWX hoặc object storage tùy workload. | EmptyDir chỉ nằm trong một Pod, không phải shared cluster filesystem. |
| Bí mật ngắn hạn cho Pod | Secret/projected/Secrets Store CSI và kiểm soát quyền phù hợp. | Tmpfs scratch không tự cung cấp quản trị bí mật/rotation/identity. |
| Cache cho nhiều replica | External cache/distributed cache hoặc cache riêng từng Pod theo nhu cầu. | EmptyDir của Pod A không được Pod B chia sẻ hoặc đồng bộ. |
| App cần limit dung lượng file nhưng không muốn OOM | Disk-backed EmptyDir có hạn mức, hoặc object storage. | Tmpfs vẫn tiêu thụ RAM bất kể `sizeLimit`. |

### 11.1 EmptyDir Memory không phải “RAM disk rẻ hơn PVC” trong mọi trường hợp

Dùng RAM cho file tăng hiệu suất nhất định nhưng giảm phần bộ nhớ có sẵn cho heap, page cache và các Pod khác. Trên một node có 20 Pod cùng cho phép ghi tmpfs tối đa 512Mi, tổng dung lượng lý thuyết rất lớn **không được scheduler đặt riêng** chỉ vì có 20 trường `sizeLimit`.

Vì vậy cần tính **tổng memory requests và peak usage trên node**, không chỉ xem từng Pod còn trong limit. Nếu workload có thể sử dụng nhiều hơn request, overcommit phải được đánh giá theo SLO của node và QoS.

### 11.2 Khi nào có thể điều chỉnh mà không mất dữ liệu?

Sửa `PodSpec.volumes[].emptyDir.medium` của **Pod đang chạy** không phải một thao tác thông thường có thể áp live; nhiều trường PodSpec bị hạn chế cập nhật. Thay đổi Pod template của Deployment để đổi từ disk-backed sang memory-backed `emptyDir` thường tạo **Pod mới**, đồng nghĩa dữ liệu emptyDir cũ mất.

Ngay cả nếu phiên bản hỗ trợ in-place resize CPU/memory ở container/Pod, điều đó **không** đồng nghĩa bạn có thể đổi loại filesystem của volume đang mount hoặc biến emptyDir thành PVC mà giữ nguyên dữ liệu.

Trước khi rollout sự thay đổi loại volume, hãy xác nhận dữ liệu có thể tái tạo, chạy canary và có phương án fallback.

## 12. Bài tập và câu hỏi tự kiểm tra

### 12.1 Bài tập dự đoán

**Bài 1 — Chọn rào chắn nào?** Một Pod có `emptyDir.medium: Memory`, `sizeLimit: 32Mi` và writer `limits.memory: 512Mi`. Nếu app cố ghi tệp 80Mi, lỗi nào có thể xảy ra trước?

**Gợi ý:** có thể chạm giới hạn tmpfs và nhận `ENOSPC` khi gần 32Mi. Tình trạng thực còn tùy memory node, ứng dụng và filesystem overhead; không suy rằng memory limit 512Mi cho phép ghi 80Mi.

**Bài 2 — Memory limit thấp hơn sizeLimit.** Một writer giới hạn RAM 96Mi, process dùng 70Mi, volume sizeLimit 256Mi. Writer ghi thêm 50Mi. Có chắc file ghi thành công không?

**Gợi ý:** không. Memory process và tmpfs có thể khiến cgroup chạm memory limit trước khi volume đầy, dẫn tới OOM hoặc lỗi khác theo kernel/app.

**Bài 3 — Hai container dùng chung.** Writer tạo file tmpfs 40Mi; reader chỉ đọc. Mỗi container có limit riêng. Có thể tự cộng 20Mi vào mỗi container để sizing không?

**Gợi ý:** không. Trang được charge theo allocation/ghi, thường chủ yếu về writer; thêm chi phí đọc/process riêng. Kiểm tra metrics của cả hai.

**Bài 4 — Local ephemeral storage.** Một Pod dùng `medium: Memory` ghi 60Mi vào tmpfs, `limits.ephemeral-storage: 1Gi`. Vì sao storage usage có thể gần như không đổi trong dashboard?

**Gợi ý:** tmpfs được hạch toán memory chứ không phải disk-backed emptyDir local ephemeral storage.

**Bài 5 — Pod bị thay.** Deployment tạo Pod mới sau rollout. Startup script ghi lại file `cache.bin` cùng tên. Điều đó chứng minh cache cũ vẫn tồn tại?

**Gợi ý:** không; Pod mới có emptyDir mới, file được tái tạo. So UID và marker không được startup script viết.

### 12.2 Tình huống thực tế

**Tình huống A — Sidecar OOM nhưng app chính còn RAM.** Sidecar thu thập log ghi vào emptyDir Memory chung; app chỉ đọc. Sidecar memory limit 64Mi, app limit 512Mi. Sau tăng traffic, sidecar bị OOMKilled.

Phân tích vì sao RAM limit lớn của app **không tự “cho sidecar mượn”** theo giới hạn container; đề xuất giảm buffer, tăng sidecar memory budget hợp lý hoặc chuyển log scratch sang giải pháp phù hợp.

**Tình huống B — Namespace có ResourceQuota.** Pod được tạo nhưng admission áp memory limit mặc định nhỏ hơn nhu cầu tmpfs. Hãy kiểm tra LimitRange/ResourceQuota, effective resources của Pod sau admission, và cách thay manifest trong Git. Không xóa quota để vượt qua giới hạn.

**Tình huống C — Temp files nhạy cảm trên node dùng swap.** Đội bảo mật yêu cầu “không ghi dữ liệu bí mật ra đĩa”. Có đủ nếu đặt `emptyDir.medium: Memory`?

Phân tích swap, core dumps, logs, quyền truy cập Pod/node và cơ chế secret management. Không tuyên bố `medium: Memory` là bảo đảm mã hóa/không lưu trên mọi tầng.

**Tình huống D — Đổi từ tmpfs sang disk-backed emptyDir.** Ứng dụng yêu cầu file lớn hơn, node RAM quá thấp. Sửa `medium` trong Deployment template sẽ tạo thay thế Pod theo rollout. Xác định dữ liệu nào mất, cách tải lại, quota ephemeral-storage, readiness và kế hoạch rollout an toàn.

**Tình huống E — Dữ liệu còn sau container restart nhưng mất sau eviction.** Giải thích khác nhau về Pod lifecycle, volume cleanup và cách quan sát qua UID/Events.

### 12.3 Câu hỏi ôn tập

1. `emptyDir` được tạo khi nào và gắn với vòng đời đối tượng nào?
2. Một container restart trong cùng Pod có làm mất emptyDir không?
3. Pod bị xóa và tạo lại cùng tên có giữ emptyDir cũ không?
4. `medium: Memory` dùng loại filesystem nào trên Linux?
5. `emptyDir.sizeLimit` có đặt trước lượng RAM cho Pod không?
6. Memory-backed emptyDir có được hạch toán như disk-backed emptyDir trong `ephemeral-storage` không?
7. Vì sao dữ liệu tmpfs có thể khiến container `OOMKilled`?
8. Khi hai container cùng mount một tmpfs emptyDir, chi phí memory nhất thiết chia đều không?
9. `requests.memory` khác `limits.memory` như thế nào?
10. Một volume sizeLimit 2Gi với writer memory limit 128Mi có ghi đầy 2Gi được không?
11. `No space left on device` trên tmpfs có nhất thiết nghĩa là node disk đầy không?
12. Vì sao `df`, `du` và `kubectl top` có thể khác số liệu?
13. Vì sao `kubectl top` không thể là bằng chứng duy nhất của trang tmpfs được charge?
14. Pod không có memory limit có thể làm node MemoryPressure không?
15. Volume tmpfs có bền vững qua Deployment rollout không?
16. Vì sao application cache phải hỗ trợ tái tạo sau khi Pod thay?
17. Khi nào disk-backed emptyDir là lựa chọn phù hợp hơn?
18. Khi nào cần PVC thay vì emptyDir?
19. Dữ liệu memory-backed emptyDir có thể bị ảnh hưởng bởi swap không?
20. Tại sao chạy Pod `privileged` để debug memory là lựa chọn có rủi ro?
21. Vì sao không nên thử OOM trên cluster production?
22. Nếu init container ghi dữ liệu lớn vào tmpfs, app container sau đó có thể chịu ảnh hưởng gì?
23. Một writer chỉ có memory request 16Mi nhưng thường dùng 200Mi tmpfs sẽ ảnh hưởng scheduling thế nào?
24. Có thể cập nhật `emptyDir.medium` tại chỗ mà không thay Pod theo cách thông thường không?
25. Những tín hiệu nào cần quan sát để phân biệt `ENOSPC`, `OOMKilled` và `Evicted`?

**Gợi ý đáp án ngắn:** (1) Khi Pod được gán node, gắn vòng đời Pod. (2) Không thông thường. (3) Không. (4) tmpfs. (5) Không, giới hạn dung lượng mount. (6) Không; tính vào memory. (7) Trang dữ liệu tmpfs được tính vào cgroup memory. (8) Không; phụ thuộc bên cấp phát/ghi và memory accounting. (9) Request dùng scheduling, limit là ràng buộc runtime. (10) Không thể mặc định; thường OOM/đụng tài nguyên trước. (11) Không, có thể đầy tmpfs. (12) Đo mount bytes/file data/working set khác nhau. (13) Metric delay và accounting khác nhau. (14) Có. (15) Không. (16) Volume mới trống. (17) Khi scratch lớn không nên tiêu tốn RAM. (18) Khi cần bền vững qua Pod thay. (19) Có thể tùy chính sách node. (20) Tăng bề mặt tấn công và nguy cơ lộ dữ liệu. (21) Gây gián đoạn và áp lực node. (22) Dữ liệu vẫn chiếm volume và có thể ảnh hưởng ngân sách memory. (23) Node bị đặt quá tải vì request thấp hơn peak usage. (24) Không theo cách cập nhật Pod thông thường. (25) Lỗi ghi/df, container lastState/cgroup, Pod eviction event/node conditions.

## Tài liệu tham khảo chính thức

- [Kubernetes: Volumes — emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — vòng đời, `medium: Memory`, `sizeLimit` và đặc tính chia sẻ giữa container.
- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — memory request/limit, Pod/container accounting và memory-backed emptyDir.
- [Kubernetes: Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — disk-backed emptyDir, writable layers và logs so với tmpfs.
- [Kubernetes: Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — MemoryPressure/DiskPressure và eviction.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — restart container, thay Pod và ý nghĩa UID.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — khi cần storage tồn tại qua Pod thay.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) và [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — ràng buộc memory/storage ở namespace.
- [Kubernetes: Swap Memory Management](https://kubernetes.io/docs/concepts/cluster-administration/swap-memory-management/) — lưu ý node swap và ảnh hưởng tới dữ liệu trên memory-backed volume.

## Kết luận

**`emptyDir.medium: Memory` tạo một volume tmpfs tạm thời, không phải một phần RAM được cấp miễn phí hoặc một PVC bền vững.** Dữ liệu file mà container ghi có thể được **tính vào memory cgroup của container đã cấp phát/ghi trang**, nên **sizeLimit, memory request/limit và mức dùng tiến trình phải được thiết kế cùng nhau**. `sizeLimit` bảo vệ dung lượng volume và có thể dẫn tới **ENOSPC**; `limits.memory` bảo vệ ngân sách RAM và có thể dẫn tới **OOMKilled**; thiếu memory node có thể gây **Evicted/MemoryPressure**. Dữ liệu tmpfs **không được hạch toán như local disk `ephemeral-storage`**, và sẽ mất khi Pod bị thay dù container restart trong cùng Pod thường giữ được file. Hãy dùng file lab giới hạn kích thước, đo `df/du` cùng memory/cgroup/Pod events, cấp headroom và chọn disk-backed emptyDir hoặc PVC nếu cần. Đây là cách duy trì trạng thái mong muốn, hiệu suất và an toàn vận hành Kubernetes.
