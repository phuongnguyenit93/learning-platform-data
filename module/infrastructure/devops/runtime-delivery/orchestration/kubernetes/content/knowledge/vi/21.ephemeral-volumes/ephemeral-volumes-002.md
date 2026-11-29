# EmptyDir cho dữ liệu chia sẻ tạm và ảnh hưởng khi Pod bị xóa

## Mục tiêu học tập

Trong Kubernetes, một ứng dụng có thể cần chỗ để giải nén file, tạo dữ liệu trung gian, giữ cache hoặc chuyển kết quả từ **init container** sang container ứng dụng. Nếu những file này chỉ có ý nghĩa trong **vòng đời của một Pod**, volume `emptyDir` là lựa chọn phổ biến: Kubernetes tạo một thư mục ban đầu rỗng trên node cho Pod, rồi cho các container trong **cùng Pod** mount và đọc/ghi các file trong đó.

Nhưng có một ranh giới phải nhớ: **`emptyDir` không phải lưu trữ bền vững**. Container lỗi rồi khởi động lại **trong cùng Pod** thường không làm mất dữ liệu; Pod bị xóa, evict hoặc thay thế thì vùng dữ liệu gắn với Pod đó **không được bảo toàn**. Cả Deployment với nhiều replica lẫn StatefulSet có tên Pod ổn định cũng không biến `emptyDir` thành một PVC.

Bài thuộc chương **Volume tạm thời** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Bài liên kết vòng đời Pod, Deployment, StatefulSet, scheduler, volume, giám sát, local ephemeral storage, RBAC và vận hành theo **trạng thái mong muốn, cập nhật an toàn và khả năng phục hồi**.

Sau bài học, bạn có thể:

1. Giải thích thời điểm `emptyDir` được tạo, ai sở hữu dữ liệu và lúc nào dữ liệu bị mất.
2. Phân biệt **container restart**, **Pod deletion**, **Pod replacement**, **node eviction** và **node failure** đối với dữ liệu `emptyDir`.
3. Chia sẻ file giữa init container, app container và sidecar thông qua `spec.volumes` và `volumeMounts`.
4. So sánh `emptyDir` mặc định với `medium: Memory` (tmpfs), `sizeLimit`, requests/limits `ephemeral-storage` và memory accounting.
5. Xác định khi nào dữ liệu cần PVC, object storage, ConfigMap, Secret, projected volume hoặc các loại ephemeral volume khác.
6. Chẩn đoán `FailedMount`, `Evicted`, `DiskPressure`, `OOMKilled`, `ENOSPC`, sai quyền file và dữ liệu mất sau rollout.
7. Thực hành an toàn trên namespace riêng: ghi một file dùng chung, kiểm chứng container restart không xóa file, rồi **xóa và tạo lại Pod lab** để quan sát file tạm biến mất.

## 1. `emptyDir` là gì?

`emptyDir` là một **volume tạm thời do kubelet quản lý**, khai báo ngay trong `Pod.spec.volumes`. Không cần tự tạo PersistentVolume (PV) hay PersistentVolumeClaim (PVC).

Một ví dụ nhỏ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-example
  namespace: ephemeral-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /scratch/state.txt; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir: {}
~~~

Khi Pod được gán cho một node, kubelet chuẩn bị volume `scratch` **ban đầu trống** và mount vào container ở `/scratch`. Đường dẫn trong container là **mount path**, không phải đường dẫn tùy ý trên node do người dùng lựa chọn.

`emptyDir: {}` nghĩa là dùng các lựa chọn mặc định cho volume này; không phải “không có volume”. Có thể khai báo `medium` hoặc `sizeLimit` khi cần.

### 1.1. Ba mốc cần tách biệt

| Mốc | Trạng thái volume | Ý nghĩa |
|---|---|---|
| **Pod chưa được schedule** | Chưa có thư mục `emptyDir` hoạt động trên một node cho Pod đó | YAML/API object tồn tại không có nghĩa dữ liệu đã được tạo trên disk. |
| **Pod được gán node và chạy** | Kubelet tạo, mount và quản lý dữ liệu cho **Pod cụ thể** | Các container mount cùng volume đọc/ghi cùng dữ liệu. |
| **Pod bị loại khỏi node** | Dữ liệu của `emptyDir` bị xóa như một phần vòng đời Pod | Không có thao tác attach lại sang Pod mới như PVC. |

Định danh ở đây là **lần tồn tại cụ thể của Pod**, không phải chỉ chuỗi tên `metadata.name`. Pod mới có thể dùng **cùng tên**, nhưng UID khác và `emptyDir` mới sẽ ban đầu trống.

### 1.2. Sơ đồ chia sẻ file trong một Pod

~~~mermaid
flowchart TB
    Pod["Pod UID: abc...<br/>được schedule trên Node A"]
    Init["Init container<br/>/prepare-data"]
    App["App container<br/>/app/data"]
    Side["Sidecar<br/>/shared"]
    Vol[("emptyDir: scratch<br/>thuộc vòng đời Pod trên Node A")]
    Pod --> Init
    Pod --> App
    Pod --> Side
    Init -->|"ghi file"| Vol
    Vol -->|"đọc / ghi"| App
    Vol -->|"đọc / ghi"| Side
~~~

Một `emptyDir` có thể được mount tại **các đường dẫn khác nhau** trong các container của cùng Pod, nhưng mọi đường dẫn đó trỏ tới **cùng tập file**. Không có cơ chế “mỗi container một bản sao” khi bạn mount cùng tên volume.

### 1.3. Những mục đích phù hợp

- **Scratch space:** file tạm khi xử lý ảnh, sắp xếp dữ liệu, chuyển đổi định dạng hoặc tạo artifact trung gian.
- **Init-to-app handoff:** init container tải/tạo file cấu hình hoặc nội dung công khai; app container đọc sau khi init hoàn tất.
- **Chia sẻ giữa app và sidecar:** app sinh file tạm, sidecar đọc để phân tích hoặc phục vụ nội dung.
- **Cache có thể dựng lại:** cache download/giải nén, metadata tạm, dữ liệu tăng tốc có cơ chế cache miss.
- **Checkpoint tạm giữa các lần container restart** khi cùng Pod vẫn tồn tại, với điều kiện hệ thống chấp nhận mất checkpoint nếu Pod bị thay thế.

**Không phù hợp** với database data directory, hàng đợi chưa được commit, file upload phải lưu lâu dài, transaction log quan trọng hoặc bản sao duy nhất của dữ liệu người dùng.

## 2. Vòng đời thực tế: khi nào dữ liệu còn, khi nào mất?

### 2.1. Container restart trong **cùng Pod**: dữ liệu còn

Giả sử hai container dùng chung volume `scratch`. App container gặp lỗi và được kubelet khởi động lại. Nếu **Pod không bị loại khỏi node** và volume vẫn được mount, những file đã ghi vào `emptyDir` **tiếp tục tồn tại** cho container sau restart.

~~~mermaid
sequenceDiagram
    participant Pod as Pod UID=AAA trên Node A
    participant K as Kubelet
    participant App as Container app
    participant V as emptyDir scratch
    K->>V: Tạo volume rỗng
    K->>App: Khởi động container
    App->>V: Ghi /scratch/checkpoint.txt
    App--xK: Crash / exit bất thường
    Note over Pod,V: Pod vẫn tồn tại trên Node A
    K->>App: Restart container trong cùng Pod
    App->>V: Đọc checkpoint.txt
    V-->>App: File vẫn còn
~~~

Đây là lý do `emptyDir` hữu ích cho dữ liệu chia sẻ tạm nhưng cần giữ qua **lần restart container**. Tuy vậy:

- Kubelet không tự bảo đảm dữ liệu checkpoint đã được ứng dụng **flush/sync** đúng lúc trước khi crash.
- File đang ghi dở có thể chưa nhất quán; ứng dụng phải dùng thao tác ghi nguyên tử, checksum hoặc giao thức checkpoint phù hợp.
- `emptyDir` không tự cung cấp transaction, rollback, replication hay consistency trên nhiều Pod.
- Init container thông thường **không chạy lại chỉ vì app container restart**; dữ liệu được tạo lúc init vẫn nằm trong volume.

### 2.2. Pod bị xóa rồi Deployment tạo Pod mới: dữ liệu mất

Giả sử Deployment quản lý một Pod có volume `emptyDir`. Bạn xóa Pod để khắc phục lỗi:

~~~bash
# Ví dụ khái niệm, chỉ thử trên Pod lab do bạn sở hữu.
kubectl -n ephemeral-lab delete pod TEN_POD_LAB
~~~

Deployment controller có thể tạo **Pod thay thế** để đạt replica count mong muốn, nhưng Pod mới có **UID mới** và `emptyDir` **mới, ban đầu trống**. Kubernetes không sao chép file từ Pod cũ sang Pod mới chỉ vì Deployment selector giống nhau.

~~~mermaid
flowchart LR
    D["Deployment<br/>replicas=1"]
    P1["Pod cũ UID=AAA<br/>Node A"]
    V1[("emptyDir cũ<br/>cache.txt")]
    X["Pod cũ bị xóa"]
    P2["Pod mới UID=BBB<br/>Node B hoặc Node A"]
    V2[("emptyDir mới<br/>ban đầu rỗng")]
    D --> P1 --> V1
    P1 --> X
    D --> P2 --> V2
    X -.->|"dữ liệu không được chuyển"| V2
~~~

**Điểm quan trọng:** dù Pod mới tình cờ được schedule **lại trên Node A**, nó vẫn không có quyền “nhận lại” `emptyDir` của Pod cũ. Không dùng tên Pod, label, owner ReplicaSet hoặc nodeName làm cơ sở dự đoán dữ liệu.

### 2.3. Rollout, eviction, drain và lỗi node

| Tình huống | Pod/volume có còn là cùng thực thể không? | Kết quả cần kỳ vọng |
|---|---|---|
| Process trong container crash, container được restart trong cùng Pod | **Có**, nếu Pod không bị loại khỏi node | `emptyDir` thường giữ file; ứng dụng phải kiểm tra dữ liệu. |
| Container bị OOMKilled, kubelet restart container trong Pod đó | **Có**, nếu không dẫn tới xóa/evict Pod | File trong disk-backed `emptyDir` có thể còn; memory-backed vẫn chịu áp lực memory và giới hạn. |
| Pod bị xóa bằng `kubectl delete pod` | **Không** còn thực thể Pod cũ | Volume bị dọn khi Pod được loại khỏi node; Pod mới không nhận nội dung cũ. |
| Deployment rolling update thay Pod | **Pod mới có UID mới** | Dữ liệu tạm không đi theo rollout; mọi replica có volume riêng. |
| Pod bị `Evicted` do `DiskPressure`/`MemoryPressure` | Pod cũ bị loại khỏi node | Nội dung volume không phải dữ liệu bền vững và không được migrate. |
| Node drain khiến Pod bị loại và controller tạo Pod khác | Pod mới trên node khác hoặc node cũ | `emptyDir` mới không chứa dữ liệu của Pod bị drain. |
| Node mất vĩnh viễn hoặc filesystem hỏng | Không còn môi trường volume tin cậy | Không có cam kết khôi phục `emptyDir`; cần coi dữ liệu có thể mất. |
| Node reboot/kubelet restart, Pod có thể được khôi phục trên cùng node | Phụ thuộc trạng thái Pod, node, medium và cơ chế khôi phục | **Không thiết kế phụ thuộc việc file còn sau reboot**; nhất là `medium: Memory` không phải durable. |
| StatefulSet tái tạo Pod có cùng tên `db-0` | Pod mới, UID mới | `emptyDir` mới vẫn rỗng; StatefulSet ổn định tên **không làm volume tạm bền vững**. |
| Một sidecar container restart | Pod vẫn cùng UID | Các container khác có thể tiếp tục dùng file chung, nếu volume vẫn tồn tại. |

**Không nhầm “còn khi container restart” với “còn sau khi Pod restart”.** Kubernetes không có thao tác khởi động lại nguyên Pod theo nghĩa tái dùng tất cả volume tạm của Pod cũ; nhiều công cụ “restart Pod” thực tế **xóa Pod để controller tạo Pod mới**.

### 2.4. Xóa file khác với xóa Pod

Ứng dụng hoặc container khác trong cùng Pod **có thể tự xóa hoặc ghi đè file** trong `emptyDir` bất kỳ lúc nào nếu có quyền filesystem. `emptyDir` không tự chống xóa nhầm, không lưu version, không phân biệt “file của writer” với “file của reader”.

Nếu nhiều container ghi cùng file, phải dùng giao thức đồng bộ phù hợp:

- Ghi ra file tạm rồi đổi tên atomically trên cùng filesystem khi cần công bố artifact hoàn chỉnh.
- Tránh reader đọc file đang viết dở.
- Đặt quyền file/dir và `readOnly: true` cho container chỉ cần đọc.
- Thiết kế xóa cache/checkpoint theo TTL hoặc dung lượng, không coi folder sẽ tự dọn khi container restart.

## 3. Dùng `emptyDir` để chia sẻ file giữa các container

### 3.1. Volume thuộc Pod, mount thuộc container

Một cấu hình chia sẻ đúng có hai phần:

1. `spec.volumes[].name` khai báo **một** volume `emptyDir` trong Pod.
2. `volumeMounts[].name` của từng container tham chiếu đúng tên volume đó và xác định đường dẫn trong container.

~~~yaml
spec:
  volumes:
    - name: shared-work
      emptyDir: {}
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /out/seed.txt"]
      volumeMounts:
        - name: shared-work
          mountPath: /out
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c", "cat /app/data/seed.txt; sleep 3600"]
      volumeMounts:
        - name: shared-work
          mountPath: /app/data
          readOnly: true
~~~

Init container ghi `/out/seed.txt`, container `reader` đọc cùng file tại `/app/data/seed.txt`. **Tên volume giống nhau** mới là liên kết dữ liệu, chứ không bắt buộc `mountPath` giống nhau.

`readOnly: true` ở mount của reader chỉ giới hạn thao tác ghi **qua mount đó**; writer hoặc container khác được quyền ghi volume vẫn có thể cập nhật/xóa file. Không suy ra volume đã trở thành immutable.

### 3.2. Init container nạp nội dung và ứng dụng phục vụ

Một use case điển hình: init container tạo một số file tĩnh trước khi app khởi động:

~~~mermaid
flowchart LR
    Init["init: generate-content<br/>chạy đến hoàn tất"]
    V[("emptyDir content")]
    App["app: webserver<br/>chỉ đọc content"]
    Init -->|"ghi index.html"| V -->|"mount readOnly"| App
~~~

**Được:** dữ liệu có thể sinh lại một cách an toàn và mọi Pod replica tự có nội dung riêng.

**Không được:** dùng init container download một artifact không thể lấy lại, rồi nghĩ rằng `emptyDir` giữ được bản gốc khi Pod bị thay. Khi workload scale nhiều replicas, mỗi Pod có `emptyDir` của **riêng mình**, không có một shared volume ở mức Deployment.

### 3.3. Sidecar đọc file chia sẻ

Ví dụ app ghi kết quả một bước chuyển đổi, sidecar phát hiện file hoàn tất và gửi đến object storage. Thiết kế nên có:

- Tên file tạm và tên file hoàn tất khác nhau để tránh đọc dữ liệu chưa xong.
- Cơ chế **acknowledgement/idempotency** để tránh upload trùng sau restart.
- Monitoring queue depth và dung lượng còn trống của `emptyDir`.
- Xử lý Pod termination: nếu file chưa upload đã bị xóa theo Pod, dữ liệu sẽ mất.
- Không tự giữ file “bằng mọi giá” tại node; dữ liệu cần lưu lâu phải được chuyển sang hệ thống bền vững trước khi Pod bị loại.

Đây là mẫu **scratch/buffer**, không phải message queue bền vững. Nếu mất dữ liệu là không chấp nhận được, dùng queue/PVC/object store có hợp đồng độ bền thích hợp.

### 3.4. Quyền truy cập, user ID và group ID

Mặc dù cùng volume, container có thể chạy bằng UID/GID khác nhau. Nếu init container tạo file `0600` với UID A, container chạy UID B có thể bị `Permission denied`.

Một cách tiếp cận:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  volumes:
    - name: shared-work
      emptyDir:
        sizeLimit: 128Mi
~~~

Pod-level `runAsUser`/`runAsGroup` giúp đồng nhất identity cho các container chưa override; `fsGroup` có thể giúp điều chỉnh nhóm truy cập volume theo cơ chế Kubernetes/volume tương ứng. Phải kiểm tra quyền thực tế trên image, runtime và filesystem.

Nếu hai container cần mức tin cậy khác nhau, đừng chỉ dựa vào “đều ở cùng Pod thì chắc chắn an toàn”: các container cùng Pod có thể thấy dữ liệu được mount chung. Chỉ mount file/container cần thiết, dùng `readOnly` cho consumer và tránh đưa bí mật không cần thiết vào volume.

### 3.5. Volume không tự đi qua Service/Pod khác

Các Pod `worker-a` và `worker-b` có thể cùng khai báo:

~~~yaml
volumes:
  - name: cache
    emptyDir: {}
~~~

Nhưng chúng sở hữu **hai `emptyDir` khác nhau**. Không thể tạo Service selector để nhiều Pod tự chia sẻ folder local; Service giải quyết **kết nối mạng**, không phải file sharing. Nếu cần nhiều Pod ghi/đọc chung:

- Dùng persistent storage có access mode và semantics phù hợp, chẳng hạn PVC hỗ trợ RWX khi yêu cầu.
- Hoặc sử dụng object storage/database/queue theo ứng dụng.
- Không mặc định dùng `hostPath` để thay chia sẻ; `hostPath` tạo rủi ro an ninh và phụ thuộc node.

## 4. Lựa chọn nơi lưu: node filesystem hay `medium: Memory`

### 4.1. Mặc định `emptyDir: {}` dùng nền lưu trữ của node

Khi không đặt `medium`, Kubernetes sử dụng nơi lưu trữ hỗ trợ `emptyDir` theo thiết lập trên node. Thường là filesystem liên quan tới kubelet/node local ephemeral storage; phần cứng phía dưới có thể là disk, SSD hoặc hạ tầng storage khác tùy môi trường.

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
~~~

**Không** dự đoán có tốc độ SSD hoặc độ bền từ trường `emptyDir`. Nếu node filesystem đầy, volume có thể không ghi được dù `sizeLimit` khai báo chưa đạt; hệ thống còn chứa logs, image layers và các Pod khác.

### 4.2. `medium: Memory` là tmpfs

~~~yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Với node Linux và cơ chế được Kubernetes hỗ trợ, `medium: Memory` mount **tmpfs** (RAM-backed filesystem). Nó hữu ích cho dữ liệu trung gian nhỏ cần truy cập nhanh, nhưng có các trade-off:

- **RAM là tài nguyên có giới hạn**, và file tồn tại trong tmpfs tiếp tục chiếm memory cho tới khi bị xóa/thu hồi phù hợp hoặc volume được tháo.
- Dữ liệu tmpfs được tính trong **memory usage/cgroup** của container ghi, thay vì tính như local `ephemeral-storage` kiểu disk.
- Container có thể bị OOM do dữ liệu ghi trong tmpfs cộng với heap/stack/working set.
- `sizeLimit` giúp đặt giới hạn dung lượng tmpfs, nhưng **không thay memory request/limit** cho container và không biến dữ liệu thành persistent.
- Memory-backed volume không phải cách chống mất dữ liệu qua Pod deletion/node loss; node reboot có thể làm mất dữ liệu.

Ví dụ, container có memory limit `128Mi` và application memory cần `100Mi`; ghi thêm `50Mi` file vào memory-backed `emptyDir` có thể dẫn đến memory pressure/OOM trước khi đạt `sizeLimit: 64Mi`. Con số chỉ minh họa, vì còn overhead và cách memory được hạch toán.

### 4.3. Bảng so sánh hai medium

| Tiêu chí | `emptyDir: {}` / mặc định | `emptyDir.medium: Memory` |
|---|---|---|
| Nơi lưu | Nền filesystem của node, thường disk/SSD | tmpfs/RAM-backed |
| Dữ liệu qua container restart trong cùng Pod | Thường còn | Thường còn nếu Pod/volume vẫn tồn tại |
| Dữ liệu qua Pod replacement | **Không** | **Không** |
| Accounting chính | Local `ephemeral-storage` khi kubelet đo được theo layout hỗ trợ | **Memory**, không tính như disk `ephemeral-storage` |
| Giới hạn riêng | `emptyDir.sizeLimit`, kết hợp node filesystem và eviction policy | `emptyDir.sizeLimit` và memory cgroup/limits |
| Rủi ro khi quá dung lượng | ENOSPC, disk pressure, Pod eviction | ENOSPC của tmpfs, memory pressure, OOM |
| Phù hợp | File tạm, cache lớn hơn RAM, giải nén, build artifact | Scratch nhỏ, dữ liệu rất nhanh, có dung lượng dự tính rõ |
| Thay thế PVC? | **Không** | **Không** |

**Cảnh báo:** khác biệt về hiệu năng và quota tùy node OS, filesystem, CNI/runtime và cơ chế kubelet đo tài nguyên. Không lấy một kết quả lab trên kind/minikube làm SLA production.

### 4.4. Quy tắc tránh dùng nhầm `sizeLimit`

`sizeLimit` mô tả **dung lượng mong muốn tối đa cho một volume** theo cơ chế emptyDir; không nên nhầm với:

- `resources.requests.ephemeral-storage`: mức dùng local ephemeral storage để **scheduler** dự trù capacity.
- `resources.limits.ephemeral-storage`: giới hạn sử dụng local ephemeral storage xét với writable layer, logs và disk-backed `emptyDir` theo cơ chế kubelet.
- `resources.limits.memory`: giới hạn memory của container, liên quan cả file trong tmpfs.
- PVC `resources.requests.storage`: dung lượng của persistent volume claim, **không có** trong `emptyDir`.

Với disk-backed `emptyDir`, `sizeLimit` không phải một lớp phân vùng filesystem độc lập đảm bảo không chịu ảnh hưởng từ workload khác. Các cơ chế giám sát/eviction còn tùy layout node và việc kubelet có đo được local ephemeral storage hay không.

## 5. Requests, limits, quota và node-pressure eviction

### 5.1. Local ephemeral storage bao gồm nhiều thứ hơn `emptyDir`

Trên node, Kubernetes quản lý nhiều dạng dữ liệu không bền vững:

1. Disk-backed `emptyDir` volumes.
2. **Writable layer** của container (ví dụ file viết trực tiếp bên ngoài các volume).
3. Container logs được kubelet/runtime lưu trên node.
4. Container images và các dữ liệu hạ tầng liên quan, có thể nằm trên filesystem riêng theo node layout.

Scheduler và kubelet có những vai trò khác nhau:

- Scheduler chủ yếu dùng **`requests.ephemeral-storage`** cùng CPU/memory và các ràng buộc khác để đặt Pod lên node.
- Kubelet có thể đo local ephemeral storage của container/Pod theo **những layout filesystem được hỗ trợ** rồi dùng limits/eviction signals.
- Node có thể gặp **`DiskPressure`** dù từng Pod chưa vượt limit riêng, vì phần còn trống còn bị ảnh hưởng bởi hệ thống, image cache, logs và các workload khác.
- Nếu node dùng layout mà kubelet **không đo local ephemeral storage đúng cách**, giới hạn có thể không được thực thi như bạn kỳ vọng.

### 5.2. Ví dụ Pod có disk `emptyDir` với resource budget

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-budget-demo
  namespace: ephemeral-lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo ready; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /work
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
          ephemeral-storage: 100Mi
        limits:
          cpu: 250m
          memory: 128Mi
          ephemeral-storage: 300Mi
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 200Mi
~~~

**Ý nghĩa:** một volume tạm có `sizeLimit: 200Mi`, đồng thời scheduler xem `100Mi` là nhu cầu local ephemeral storage của container và kubelet có thêm một giới hạn `300Mi` cho tài nguyên này. Giới hạn tổng dùng cho Pod tính theo semantics requests/limits và container/Pod đang chạy; không phải một điều khoản “chắc chắn có 200Mi disk dành riêng”.

Tình huống có thể xảy ra:

- App ghi 100Mi vào `/work` nhưng logs và writable layer thêm 220Mi: tổng disk-related usage có thể vượt giới hạn local ephemeral storage, dù volume riêng chưa đạt 200Mi.
- Node gần đầy vì images/logs của workload khác: `/work` có thể báo `No space left on device` trước khi dùng hết `sizeLimit`.
- Kubelet nhận thấy Pod vượt giới hạn và đánh dấu eviction: Pod bị loại, volume tạm mất dữ liệu.
- Kubelet không hạch toán đúng filesystem theo layout đặc biệt: enforcement có thể khác mong đợi; cần xem tài liệu và metrics node thật.

### 5.3. Không nhầm disk-backed `emptyDir` với tmpfs khi tính budget

| Điều kiện | Hệ quả cho budgeting |
|---|---|
| `emptyDir: {}` trên node filesystem | Cần `ephemeral-storage` requests/limits phù hợp, `sizeLimit` và giám sát node disk. |
| `emptyDir.medium: Memory` | File tmpfs tính vào **memory usage**, cần memory requests/limits; không nên chỉ tăng `ephemeral-storage` rồi mong hạn chế RAM. |
| Pod có nhiều containers cùng ghi volume | Tổng dung lượng volume tăng dù file do container khác tạo; resource accounting có cơ chế tính theo Pod/container. |
| Pod bị evict do local disk | `emptyDir` mất theo Pod; container có restartPolicy Always cũng không giữ được volume cũ khi Pod đã bị loại. |
| Pod bị OOM do tmpfs | Process/container có thể bị kill; nếu Pod vẫn còn thì mount có thể còn, nhưng hệ thống đang dưới memory pressure và không bảo đảm tính nhất quán của file đang ghi. |

**Không đặt memory-backed `emptyDir` không giới hạn** cho cache có thể tăng theo request volume. Nếu thiếu memory limit và `sizeLimit`, file trong tmpfs có thể tiêu tốn rất nhiều RAM của node và gây OOM/DoS cho workload khác.

### 5.4. `ResourceQuota` và `LimitRange`

Namespace có thể có `ResourceQuota` cho local ephemeral storage. Chính sách quota đối với `ephemeral-storage` có thể yêu cầu container khai báo resource limits thích hợp; không mặc định quota hoạt động hữu hiệu nếu workload bỏ trống giới hạn cần có.

Các lệnh chỉ đọc:

~~~bash
kubectl -n ephemeral-lab get resourcequota
kubectl -n ephemeral-lab get limitrange
kubectl -n ephemeral-lab describe resourcequota
kubectl -n ephemeral-lab describe limitrange
~~~

`LimitRange` có thể đặt default/min/max requests/limits theo cấu hình, nhưng không phải mọi cluster có cùng policy hoặc có admission rule cho `emptyDir.sizeLimit`. Một số tổ chức dùng ValidatingAdmissionPolicy/Gatekeeper/Kyverno để bắt buộc giới hạn cho volume; đây là **thành phần/cơ chế quản trị được cấu hình**, không phải hành vi mặc định của mọi namespace.

**Đừng tự xóa quota/LimitRange để lab chạy được**. Nếu namespace hạn chế Pod thiếu storage requests/limits, hãy bổ sung giá trị phù hợp trong manifest theo quy định hoặc dùng namespace thử nghiệm được phép.

### 5.5. Các loại node pressure cần phân biệt

| Dấu hiệu | Bối cảnh | Cách đọc đúng |
|---|---|---|
| Node condition `DiskPressure=True` | Filesystem của node thiếu không gian theo eviction thresholds | Có thể là images/logs/writable layers/emptyDir; không chỉ do Pod hiện đang debug. |
| Pod reason `Evicted` với thông tin ephemeral-storage | Kubelet loại Pod do áp lực hoặc vượt limit | Pod mới sẽ có `emptyDir` mới; dữ liệu cũ không được bảo toàn. |
| Container `OOMKilled` | Memory usage/limit hoặc cơ chế OOM kernel | Với tmpfs, file đóng góp memory; không phải lỗi disk storage thông thường. |
| Container log `No space left on device` | Filesystem/volume không còn dung lượng cho thao tác ghi | Có thể do tmpfs `sizeLimit` hoặc disk/node filesystem; xem mount type. |
| Pod `Pending`, `FailedScheduling` vì `Insufficient ephemeral-storage` | Scheduler thấy requests vượt khả năng node | Không có nghĩa emptyDir đã được tạo rồi đầy; Pod chưa được đặt. |
| `CrashLoopBackOff` sau khi app không ghi được file | Ứng dụng thoát liên tục vì permission/ENOSPC | Xem `lastState`, log và Pod Events, không mặc định volume bị mất. |

### 5.6. QoS class không bảo đảm độ bền của volume

Pod `Guaranteed` theo CPU/memory requests/limits vẫn có thể bị **evict do DiskPressure**, bị xóa khi rollout, hoặc mất node. QoS/PriorityClass/PDB có thể ảnh hưởng một số quyết định vận hành, **không thay đổi lifecycle của `emptyDir`**.

Ví dụ một Pod Guaranteed chứa database data trên `emptyDir` không trở thành an toàn hơn về **tính bền vững** chỉ vì có CPU/memory request=limit hoặc priority cao.

## 6. Bảo mật và quản lý file chia sẻ an toàn

### 6.1. `emptyDir` không phải Secret

`emptyDir` chỉ là khu vực lưu file; Kubernetes không áp đặt ý nghĩa “dữ liệu nhạy cảm” hay tự biến những file đó thành Secret. Nếu ghi token/password vào disk-backed `emptyDir`:

- Dữ liệu có thể xuất hiện trong filesystem node và các công cụ backup/forensics/node diagnostics tùy nền tảng.
- Container có volume mount và quyền filesystem phù hợp có thể đọc được.
- Quyền truy cập node/kubelet với đặc quyền có thể mở rộng phạm vi nhìn thấy dữ liệu.
- Việc xóa Pod/volume **không phải cam kết cryptographic secure erase**, nên không dùng như biện pháp thu hồi bí mật.

Khi cần secret, ưu tiên Kubernetes Secret, projected volume hoặc cơ chế secret manager/workload identity được tổ chức phê duyệt. Nếu ứng dụng bắt buộc tạo file trung gian nhạy cảm, hạn chế dữ liệu, quyền truy cập, thời gian lưu và đánh giá `medium: Memory` cùng các yêu cầu bảo mật node/memory. **Tmpfs cũng không mặc nhiên mã hóa hoặc bảo đảm không bị đọc qua các đường tấn công có quyền cao**.

### 6.2. Kiểm soát mount per-container

~~~yaml
volumeMounts:
  - name: shared-output
    mountPath: /srv/output
    readOnly: true
~~~

Đối với container chỉ cần đọc output, đặt `readOnly: true` để hạn chế việc vô tình sửa/xóa qua mount đó. Nhưng writer được phép ghi **cùng volume** vẫn có thể thay đổi dữ liệu. Cần thêm kiểm soát:

- Chạy container dưới UID/GID không có đặc quyền khi image hỗ trợ.
- Áp dụng `fsGroup`/file mode phù hợp, kiểm thử trên cluster thật.
- Bật `readOnlyRootFilesystem` nếu ứng dụng tương thích, cấp riêng `emptyDir` chỉ cho những path cần viết.
- Tránh mount cùng `emptyDir` vào tất cả container chỉ vì tiện.
- Không gắn `hostPath`, privileged container hoặc node filesystem để “chữa permission” khi chưa hiểu nguyên nhân.

### 6.3. Shared filesystem không thay cơ chế đồng bộ

Hai container ghi/đọc file cùng lúc vẫn chịu rủi ro:

- Reader đọc file **chưa ghi xong** và nhận nội dung thiếu.
- Hai writer ghi đè nhau, hoặc xóa file đang được xử lý.
- Sau crash, file tồn tại nhưng **bị corrupt** hoặc chứa dữ liệu một phần.
- Container đang giữ file descriptor cũ, trong khi writer thay file bằng rename.
- Cache bị mất khi Pod được thay thế nhưng ứng dụng coi nó là dữ liệu nguồn.

Đối với pipeline file trung gian, nên thiết kế:

~~~text
writer ghi /shared/task-42.tmp
writer fsync hoặc xác minh theo yêu cầu ứng dụng
writer rename -> /shared/task-42.ready
reader chỉ lấy file .ready
reader xử lý idempotent rồi xác nhận đã upload/commit lên nơi bền vững
cleanup xóa artifact tạm đã xử lý
~~~

Đây là **ví dụ giao thức ứng dụng**, không phải khả năng giao dịch mà `emptyDir` tự cung cấp. Với consistency quan trọng, cần kiểm tra filesystem semantics và lỗi tiến trình thật.

### 6.4. Tách trách nhiệm logging và cache

Tránh ghi log ứng dụng liên tục vào `emptyDir` mà không rotate/cleanup, vì log có thể làm đầy volume/node. Với phần lớn ứng dụng container, viết logs ra stdout/stderr để hệ thống thu thập theo quy trình vận hành, đồng thời cấu hình giới hạn/retention của runtime.

Cache trong `emptyDir` phải:

- Có giới hạn dung lượng và chính sách eviction ở **tầng ứng dụng**.
- Có thể dựng lại khi cache miss sau Pod replacement.
- Không chứa dữ liệu độc nhất không thể tìm lại.
- Không làm hỏng readiness/startup khi chưa warm cache.
- Có metrics dung lượng, tốc độ tăng và số lỗi ghi file.

### 6.5. Liên hệ với Pod termination và graceful shutdown

Khi Pod được yêu cầu chấm dứt, kubelet thực hiện quá trình shutdown theo cấu hình và mức sẵn sàng của node. Ứng dụng có thể có `preStop` hook hoặc xử lý SIGTERM để hoàn tất công việc.

**Không nên dựa duy nhất vào hook khi cần bảo toàn dữ liệu**:

- Node chết hoặc bị cô lập có thể không cho Pod chạy hook.
- Pod có thể bị buộc dừng khi quá termination grace period.
- Dữ liệu chưa upload/commit vẫn có thể mất khi `emptyDir` bị dọn.
- Nếu cần bảo đảm “không mất công việc”, chỉ xác nhận request thành công **sau khi** state đã được lưu bền vững ở hệ thống phù hợp.

Graceful shutdown làm giảm rủi ro, không biến `emptyDir` thành persistent volume.

## 7. Chọn loại volume theo vòng đời dữ liệu

### 7.1. So sánh nhanh các lựa chọn

| Loại | Dữ liệu tồn tại theo | Khi nên chọn | Cảnh báo |
|---|---|---|---|
| **`emptyDir`** | Vòng đời **một Pod trên node** | Scratch, cache có thể tái tạo, handoff giữa containers | Xóa/thay Pod là mất dữ liệu tạm. |
| **`emptyDir.medium: Memory`** | Vòng đời Pod, backed bằng tmpfs | File tạm nhỏ cần tốc độ, có budget RAM | Tính vào memory; có thể gây OOM, không bền vững. |
| **PVC/PV** | Vòng đời PersistentVolume và reclaim policy, không gắn cứng với UID Pod | Data directory, file người dùng, checkpoint cần khôi phục | Phụ thuộc StorageClass/CSI, access modes, topology, reclaim policy và backup. |
| **ConfigMap volume** | Nội dung cấu hình từ ConfigMap API | Config không nhạy cảm, file cấu hình read-only | Không cho app ghi vào ConfigMap mount; không lưu password. |
| **Secret/projected volume** | Nội dung từ Kubernetes API/token projection | Credentials, service account token, CA bundle | Cần RBAC, mã hóa, refresh và kiểm soát ai được mount; không phải workspace ghi file. |
| **Generic ephemeral volume** (`ephemeral.volumeClaimTemplate`) | PVC được tạo tự động theo Pod, lifecycle gắn Pod | Scratch cần storage CSI/PVC semantics như size, topology | Có thể dùng storage backend bền vững nhưng PVC vẫn bị xóa theo Pod; không dùng như persistent database storage. |
| **CSI ephemeral volume** (nếu CSI driver hỗ trợ) | Theo Pod và driver | Dữ liệu ngắn hạn do CSI cung cấp, có đặc tính driver | Không mặc định cluster nào cũng hỗ trợ; đọc driver security/lifecycle. |
| **`hostPath`** | Một path cụ thể trên node, ngoài Pod | Chỉ cho tác vụ node-level đặc thù được phê duyệt | Phụ thuộc node, có rủi ro đặc quyền và dữ liệu không di động; không thay PVC. |

### 7.2. Khi nào cần PVC thay vì `emptyDir`?

Chọn PVC hoặc một hệ thống lưu dữ liệu bền vững khi:

- File upload phải còn sau rollout.
- Database hoặc queue phải phục hồi qua Pod restart/replacement/node failure.
- Checkpoint của batch job cần tiếp tục sau khi Pod bị evict hoặc Job controller tạo Pod mới.
- Nhiều replicas/Pod cần đọc/ghi chung dữ liệu theo semantics truy cập được hỗ trợ.
- Có RPO/RTO, backup, restore hoặc yêu cầu audit dữ liệu.

**PVC không tự bảo đảm backup/replication:** một volume bền vững vẫn có thể mất dữ liệu khi xóa PV, lỗi storage hoặc sai reclaim policy. Với workload stateful cần làm rõ StorageClass, topology, access mode, snapshots/backup và recovery plan.

### 7.3. Chọn từ góc nhìn “có thể tái tạo không?”

Một cây quyết định đơn giản:

~~~mermaid
flowchart TD
    A["Ứng dụng cần ghi file"]
    B{"Mất file sau khi Pod bị thay<br/>có chấp nhận được?"}
    C["PVC / object store / database<br/>theo durability cần thiết"]
    D{"Có cần nhiều Pod cùng chia sẻ<br/>một dữ liệu không?"}
    E["Storage/service dùng chung<br/>đúng access semantics"]
    F{"Dữ liệu nhỏ, cần tmpfs<br/>và có memory budget?"}
    G["emptyDir medium: Memory<br/>sizeLimit + memory limits"]
    H["emptyDir mặc định<br/>sizeLimit + ephemeral-storage budget"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| H
~~~

Đừng dựa vào tên `data`, `cache`, `workspace` để chọn volume. Câu hỏi quan trọng nhất là: **Nếu Pod bị thay vào lúc này, dữ liệu đang nằm trong volume có thể mất mà ứng dụng vẫn đúng về nghiệp vụ không?**

### 7.4. `subPath` không làm `emptyDir` trở nên persistent

Kubernetes cho phép mount một thư mục con của volume bằng `subPath`. Ví dụ:

~~~yaml
volumeMounts:
  - name: workspace
    mountPath: /app/cache
    subPath: cache
~~~

Đây chỉ là cách chọn **đường dẫn con trong cùng volume**, không thay lifecycle. Khi Pod bị xóa, `subPath` của `emptyDir` cũng không được giữ cho Pod mới. Nếu dùng `subPath`, cần kiểm tra thư mục/ownership và hiểu các khác biệt hành vi cập nhật đối với các loại volume khác như ConfigMap/Secret.

Không suy rằng hai Pod cùng dùng `subPath: cache` sẽ trỏ vào một thư mục node giống nhau.

### 7.5. Với StatefulSet, giữ đúng ranh giới storage

StatefulSet cung cấp danh tính ổn định và thường dùng `volumeClaimTemplates` cho dữ liệu cần tồn tại qua việc tạo lại Pod. Nếu khai báo `emptyDir` thay vì PVC cho data directory:

~~~text
StatefulSet db
  Pod db-0 UID=AAA -> emptyDir A (bị xóa khi Pod mất)
  Pod db-0 UID=BBB -> emptyDir B (mới, rỗng)
~~~

Tên `db-0` giống nhau **không** thay đổi kết quả. Hãy tách cache tạm (`emptyDir`) khỏi dữ liệu database thực (`PVC` hoặc storage phù hợp); đồng thời thiết kế replication/backup, readiness, quorum và failover.

### 7.6. Với Job/CronJob, checkpoint tạm không sống qua Pod retry mới

Job controller có thể tạo **Pod khác** khi Pod cũ fail, node evict hoặc policy retry yêu cầu. Những file `emptyDir` trong Pod cũ không tự chuyển sang Pod retry. Nếu checkpoint cần khôi phục công việc tính toán dài qua node loss, lưu checkpoint ra PVC/object storage được phép hoặc hệ thống lưu trữ bền vững khác.

`emptyDir` vẫn hữu ích cho các bước tạm **trong một lần thực thi Pod**, chẳng hạn tải file nguồn, biến đổi, nén, rồi upload kết quả hoàn chỉnh và xác nhận thành công. Thiết kế idempotency để chạy lại không tạo dữ liệu sai.

## 8. Thực hành an toàn: chia sẻ file, restart container, xóa và tạo lại Pod

### 8.1. Phạm vi và lưu ý trước khi thao tác

**Mục tiêu:** quan sát sự khác nhau giữa **container restart trong cùng Pod** và **Pod bị xóa/tạo lại** bằng những file giả không quan trọng.

Thử nghiệm gồm:

1. Init container tạo `seed.txt` vào `emptyDir`.
2. Container `writer` ghi một file `marker.txt` vào cùng volume.
3. Container `reader` mount volume đó ở **đường dẫn khác, chỉ đọc** và nhìn thấy file.
4. Chỉ trên **Pod lab do bạn sở hữu**, chủ động kết thúc tiến trình PID 1 của `writer` để kubelet restart container, rồi kiểm tra `marker.txt` **vẫn còn**.
5. Xóa **chính Pod lab**, tạo lại từ cùng YAML, thấy UID mới và `marker.txt` **không còn**; `seed.txt` xuất hiện lại vì init container đã chạy cho Pod mới.

**Yêu cầu:** cluster thử nghiệm (kind/minikube hoặc namespace lab được cho phép), kubeconfig đúng và quyền tạo namespace/Pod. Bài thực hành không cần PVC, không cần hostPath, không cấp đặc quyền và **không sử dụng dữ liệu thật**.

**Cảnh báo:** thao tác kill container hoặc delete Pod trong bài chỉ dành cho tài nguyên lab. **Không bao giờ dùng lệnh tương tự trên Pod production, stateful hay Pod do người khác quản lý**. Nếu tổ chức không cho phép cố ý restart container, bỏ qua bước thử restart; vẫn có thể hoàn thành các phần read-only và giải thích lý thuyết.

### Bước 1 — Xác nhận đúng context, quyền và namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ khi context là cluster lab và bạn có quyền:

~~~bash
kubectl create namespace ephemeral-lab
kubectl auth can-i create pods -n ephemeral-lab
kubectl -n ephemeral-lab get resourcequota,limitrange
~~~

Nếu không được phép tạo namespace, dùng namespace lab đã được cấp và **sửa tên namespace trong mọi manifest/lệnh**; không dùng namespace hệ thống hoặc production. Kiểm tra quota/LimitRange trước khi apply vì chúng có thể yêu cầu requests/limits riêng.

### Bước 2 — Viết Pod manifest dùng chung `emptyDir`

Lưu thành file `scratch-demo.yaml` trên máy lab:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-demo
  namespace: ephemeral-lab
  labels:
    app: emptydir-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: prepare
      image: busybox:1.36
      command:
        - sh
        - -c
        - "printf 'seed-from-init\\n' > /shared/seed.txt"
      volumeMounts:
        - name: shared-data
          mountPath: /shared
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 10Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
  containers:
    - name: writer
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'writer started'; sleep 3600"
      volumeMounts:
        - name: shared-data
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
          ephemeral-storage: 20Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
    - name: reader
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          test -s /input/seed.txt
          echo "init file visible in reader"
          sleep 3600
      volumeMounts:
        - name: shared-data
          mountPath: /input
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
          ephemeral-storage: 10Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 100Mi
  volumes:
    - name: shared-data
      emptyDir:
        sizeLimit: 128Mi
~~~

Giải thích cấu hình:

- `shared-data` là **một** volume `emptyDir` thuộc Pod, không phải ba volume.
- Init container `prepare` ghi vào `/shared`; `writer` thấy cùng file trong `/work`; `reader` thấy trong `/input`.
- `reader` có `readOnly: true`; chỉ container `writer` và `prepare` cần quyền ghi.
- `runAsUser: 10001`/`fsGroup: 10001` minh họa chia sẻ với user không đặc quyền; tùy policy/runtime, cần kiểm tra quyền thực tế.
- `seccompProfile` và drop capabilities giúp giảm đặc quyền; **không** tự làm file trở thành confidential.
- `sizeLimit: 128Mi` giới hạn volume tạm theo cơ chế emptyDir; requests/limits `ephemeral-storage` kiểm soát loại tài nguyên node khác với memory.
- `restartPolicy: Always` cho phép kubelet restart `writer` khi tiến trình kết thúc; đây là **Pod độc lập của lab**, không bị Deployment tự thay khi ta xóa.
- Hai lệnh `sleep 3600` chỉ giữ container hoạt động để có thời gian quan sát; nếu quá một giờ, container có thể kết thúc và được restart theo policy.

**Không chạy nếu cluster test không có đủ quota/resources.** Nếu image registry không reachable hoặc Pod Security Admission từ chối, giữ nguyên guardrails; sử dụng môi trường lab được cấp thay vì gỡ chính sách bảo mật trên cluster dùng chung.

### Bước 3 — Server-side dry-run và tạo Pod

~~~bash
kubectl apply --dry-run=server -f scratch-demo.yaml
kubectl apply -f scratch-demo.yaml
kubectl -n ephemeral-lab get pod scratch-demo -o wide
kubectl -n ephemeral-lab wait --for=condition=Ready \
  pod/scratch-demo --timeout=120s
kubectl -n ephemeral-lab describe pod scratch-demo
~~~

`dry-run=server` chỉ kiểm tra schema/admission; nó **không tạo file volume** trên node. Nếu Pod đang Pending/ContainerCreating, xem Events, quota, scheduling, image pull và mount permissions trước khi thử exec.

Xác nhận init container đã hoàn tất, `writer`/`reader` Running, và volume có kiểu `EmptyDir`.

### Bước 4 — Kiểm tra init file và ghi marker giả

~~~bash
# File do init container tạo, reader có thể đọc
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/seed.txt

# Ghi nội dung giả vào volume từ writer
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  sh -c 'printf "demo-marker\\n" > /work/marker.txt'

# Reader thấy file ở đường dẫn KHÁC, cùng volume
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/marker.txt
~~~

Đầu ra dự kiến từ hai lệnh `cat`:

~~~text
seed-from-init
demo-marker
~~~

Nếu `Permission denied`, kiểm tra `securityContext`, volume ownership/file mode và admission; không chuyển toàn bộ Pod thành privileged. Nếu `No such file or directory`, kiểm tra tên volume/mountPath, init container status và Pod đã Ready chưa.

Ghi lại UID Pod trước bước restart:

~~~bash
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

### Bước 5 — Chỉ trên Pod lab: chủ động restart **một container**

Bước này là **tùy chọn** và phải thực hiện sau khi xác nhận đúng context/Pod lab. Kết thúc PID 1 trong container `writer` để kubelet có thể restart container theo `restartPolicy: Always`:

~~~bash
# LAB ONLY: Có thể trả mã lỗi/connection closed vì process vừa bị kết thúc.
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  sh -c 'kill -KILL 1'
~~~

Lệnh có thể khiến `kubectl exec` báo lỗi vì container nhận tín hiệu dừng, **đó là hành vi dự kiến của thử nghiệm**. Không lặp lệnh nhiều lần gây CrashLoopBackOff kéo dài.

Quan sát khi writer chạy trở lại:

~~~bash
kubectl -n ephemeral-lab get pod scratch-demo -o wide
kubectl -n ephemeral-lab describe pod scratch-demo
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}={.restartCount}{"\n"}{end}'
~~~

Trong `describe` và `containerStatuses`, `writer` thường có `restartCount` tăng; `lastState` có thể ghi nhận terminated bởi signal. Khi container đã Running, đọc lại marker từ reader:

~~~bash
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/marker.txt

kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Kỳ vọng:** marker vẫn chứa `demo-marker` và UID Pod **không đổi**. Container `writer` được restart, **không phải Pod được tạo mới**. Nếu quá trình restart còn trong backoff, đợi trạng thái Running trong cluster lab trước khi kiểm tra kết quả; không coi một lệnh exec quá sớm thất bại là dấu hiệu `emptyDir` mất file.

### Bước 6 — Xóa **Pod lab**, tạo lại từ cùng manifest

**Trước khi xóa:** kiểm tra context và ownership của Pod `scratch-demo`, xác nhận đây là Pod **độc lập** do bạn tạo trong namespace lab và chỉ chứa giá trị giả.

~~~bash
kubectl config current-context
kubectl -n ephemeral-lab get pod scratch-demo -o wide
~~~

Chỉ khi xác nhận đúng:

~~~bash
kubectl -n ephemeral-lab delete pod scratch-demo --wait=true
kubectl apply -f scratch-demo.yaml
kubectl -n ephemeral-lab wait --for=condition=Ready \
  pod/scratch-demo --timeout=120s
~~~

Kiểm tra:

~~~bash
# Pod mới có UID khác, dù giữ cùng metadata.name
kubectl -n ephemeral-lab get pod scratch-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

# File marker của Pod cũ KHÔNG còn trong emptyDir mới
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  sh -c 'test ! -e /input/marker.txt && echo "PASS: old marker absent"'

# File seed xuất hiện lại vì init container chạy trong Pod mới
kubectl -n ephemeral-lab exec scratch-demo -c reader -- \
  cat /input/seed.txt
~~~

Kỳ vọng:

~~~text
PASS: old marker absent
seed-from-init
~~~

**Quan sát bắt buộc:** so sánh UID trước và sau. Việc `seed.txt` xuất hiện ở Pod mới **không** có nghĩa file cũ được giữ; init container đã sinh lại cùng nội dung. Marker do bạn tạo **ngoài manifest/init** mới là bằng chứng volume cũ không được tái sử dụng.

### Bước 7 — Quan sát dung lượng và loại filesystem

Trong container `writer`:

~~~bash
kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  df -h /work

kubectl -n ephemeral-lab exec scratch-demo -c writer -- \
  du -sh /work
~~~

Các lệnh này cho biết filesystem còn trống/dung lượng file theo cách công cụ trong image báo cáo. Chúng **không thay toàn bộ metrics kubelet** về ephemeral-storage, logs, image layers hoặc tổng node pressure. Không tạo file rất lớn để cố tình kích hoạt disk pressure trong cluster dùng chung.

Nếu muốn tự khám phá `medium: Memory`, chỉ sửa manifest **trên một Pod test mới** (không sửa volume của Pod đang chạy), dùng `sizeLimit` nhỏ và memory requests/limits phù hợp như mục 4; không dùng lệnh fill tmpfs đến OOM.

### Bước 8 — Dọn dẹp

~~~bash
kubectl config current-context
kubectl -n ephemeral-lab get pods
~~~

Chỉ khi namespace `ephemeral-lab` do bạn tạo riêng cho bài học và không chứa workload/dữ liệu người khác:

~~~bash
kubectl delete namespace ephemeral-lab
~~~

Xóa namespace sẽ yêu cầu xóa các tài nguyên bên trong; vùng `emptyDir` của Pod cũng bị dọn khi Pod bị loại khỏi node. Bài lab không có PVC nên không có dữ liệu bền vững cần giữ. Nếu dùng namespace được cấp **có tài nguyên chung**, chỉ xóa **đúng Pod lab** theo quyền, không xóa cả namespace.

### 8.2. Bảng ghi kết quả lab

| Thao tác | Pod UID | `seed.txt` | `marker.txt` | Kết luận |
|---|---|---|---|---|
| Sau khi tạo Pod đầu tiên | UID A | Có (init tạo) | Chưa có | Volume ban đầu rỗng rồi init ghi file. |
| Sau khi writer ghi marker | UID A | Có | Có | Hai containers dùng chung volume. |
| Sau khi restart **writer container** | UID A | Có | Có | Container restart không làm mất `emptyDir`. |
| Sau khi xóa/recreate Pod | UID B | Có (init tạo lại) | **Không** | Pod mới có volume mới, dữ liệu tạm cũ mất. |

Đây là kết quả kỳ vọng theo thiết kế khi test Pod được tạo/chạy thành công; dữ liệu thật của cluster được xác nhận bằng quan sát và UID, không suy từ tên Pod.

## 9. Runbook chẩn đoán các lỗi thường gặp

### 9.1. Luồng xác định lỗi nằm ở scheduling, mounting hay ứng dụng

~~~mermaid
flowchart TD
    A["Pod / file có vấn đề"]
    B{"Pod đã được gán node?"}
    C["Kiểm tra Pending / FailedScheduling<br/>requests, node, quota"]
    D{"Volume mount thành công?"}
    E["Kiểm tra Events FailedMount<br/>kubelet, disk, permissions"]
    F{"Pod UID đã thay đổi?"}
    G["Dữ liệu emptyDir cũ đã mất<br/>theo lifecycle thiết kế"]
    H{"Node có DiskPressure<br/>hoặc memory pressure?"}
    I["Phân biệt disk eviction,<br/>ENOSPC và tmpfs OOM"]
    J["Kiểm tra đường dẫn, quyền file,<br/>app cleanup và dữ liệu ghi dở"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Có"| G
    F -->|"Không"| H
    H -->|"Có"| I
    H -->|"Không"| J
~~~

Đi từ **Pod object/status** tới **node condition** và cuối cùng mới tới file/application. Không nên ngay lập tức sửa `sizeLimit`, mount hostPath hoặc nâng quyền container khi chưa biết Pod đã bị thay thế hay container chỉ mới restart.

### 9.2. Các lệnh quan sát an toàn

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp

# Khi có quyền xem node:
kubectl get nodes
kubectl describe node TEN_NODE
~~~

Thay placeholder bằng đối tượng thật theo quyền. `-o yaml` có thể hiện cấu hình nhạy cảm trong một số ứng dụng, nên không dán nguyên output vào ticket/log công khai. Không tự nâng RBAC để xem node hoặc chạy privileged debug Pod nếu môi trường không cho phép.

Các dấu vết quan trọng:

- `metadata.uid`: đã là Pod mới hay vẫn là cùng Pod?
- `spec.nodeName`: đã schedule chưa, trên node nào?
- `status.phase`, `status.reason`, `status.message`: `Pending`, `Failed`/`Evicted` hay trạng thái khác?
- `status.containerStatuses[*].restartCount` và `lastState.terminated.reason`: container vừa restart hay OOM?
- `spec.volumes[].emptyDir`: `medium` và `sizeLimit` thực tế sau admission.
- `spec.containers[].volumeMounts`: đúng tên, đúng path, có `readOnly`, `subPath` không?
- Node conditions: `DiskPressure`/`MemoryPressure`.
- Events: `FailedMount`, `FailedScheduling`, ephemeral-storage eviction hoặc kubelet error.

### 9.3. Bảng lỗi và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Bước xử lý phù hợp |
|---|---|---|
| Pod `Pending` và `Insufficient ephemeral-storage` | Requests vượt capacity được scheduler tính | Xem `requests.ephemeral-storage`, node allocatable/quota, capacity; không bỏ request chỉ để “qua scheduler”. |
| Pod `ContainerCreating` lâu, `FailedMount` | Kubelet/node volume setup lỗi, filesystem permission, resource pressure | `describe pod`, Events và node health; không chạm `/var/lib/kubelet` bằng thao tác thủ công không được phép. |
| App ghi `No space left on device` | `emptyDir.sizeLimit`/tmpfs đầy, node disk đầy hoặc inode exhaustion | `df -h`, `du -sh`, có thể `df -i` nếu công cụ hỗ trợ; kiểm tra medium, cleanup và capacity. |
| Pod reason `Evicted` | Kubelet xử lý pressure hoặc vượt local ephemeral-storage limit | Đọc message, node conditions, disk usage/logs; Pod mới mất `emptyDir` cũ. |
| `OOMKilled` khi ghi vào memory-backed `emptyDir` | tmpfs cộng memory ứng dụng vượt budget | Kiểm tra memory limits/usage, `sizeLimit`, dữ liệu cache và lượng RAM node. |
| File biến mất sau `kubectl rollout restart` | Controller tạo Pod mới có UID mới | Hành vi mong đợi; đưa dữ liệu bền sang PVC/object store hoặc tạo lại cache. |
| File biến mất sau container restart nhưng UID Pod không đổi | App script xóa folder, file chưa flush, mount path khác, init logic/cleanup | So sánh file ownership, mountPath, logs và thay đổi ứng dụng; không mặc định Kubernetes đã xóa emptyDir. |
| File xuất hiện nhưng reader không mở được | UID/GID/mode, `readOnly`, folder thiếu quyền execute/traverse | Kiểm tra user ID, `fsGroup`, `ls -l`, mountPath, chính sách container. |
| Writer và reader thấy dữ liệu khác nhau | Mount hai volume khác tên, khác Pod, sai `subPath` hoặc mount che file image | So sánh `spec.volumes`/`volumeMounts`, namespace và Pod UID. |
| Pod crash khi mount đè path ứng dụng | `mountPath` che nội dung có sẵn trong image | Đổi đường dẫn mount phù hợp hoặc copy dữ liệu cần thiết qua init, không đè thư mục code ngẫu nhiên. |
| Container logs tăng nhanh gây DiskPressure | Logs/writable layer dùng cùng node ephemeral storage | Xem log rotation/retention, stdout/stderr và limit phù hợp. |
| `kubectl top` không hiển thị mức dùng emptyDir | Metrics Server thường tập trung CPU/memory | Dùng metrics/kubelet/observability phù hợp, `df`/`du`/Events; không suy storage bằng 0. |
| Pod mới cùng tên nhưng không có checkpoint | UID mới và `emptyDir` mới | Thiết kế checkpoint durable nếu công việc phải khôi phục qua Pod replacement. |

### 9.4. Phân biệt `OOMKilled` với `Evicted`

Đây là hai nhóm sự kiện khác nhau:

**Container OOMKilled**

~~~text
status.containerStatuses:
  lastState.terminated.reason: OOMKilled
  restartCount: tăng
Pod có thể tiếp tục Running khi container restart
~~~

Memory-backed `emptyDir` có thể góp phần tạo memory pressure. Nếu kubelet vẫn giữ **cùng Pod** trên node, dữ liệu volume có thể còn, nhưng tiến trình vừa bị kill và file có thể chưa hoàn tất. Nếu node thiếu memory nghiêm trọng và kubelet **evict Pod**, vòng đời dữ liệu lại khác.

**Node-pressure eviction**

~~~text
status.phase: Failed
status.reason: Evicted
message: ... DiskPressure / ephemeral storage / MemoryPressure ...
Pod bị loại và controller có thể tạo Pod khác
~~~

Khi đó dữ liệu `emptyDir` của Pod bị loại không được duy trì. Đọc **Events và reason thật** để xác định nguyên nhân, thay vì suy chỉ từ việc container không còn chạy.

### 9.5. Phát hiện file đang chiếm dung lượng nhưng ứng dụng đã quên

Trong Pod lab/ứng dụng được cấp quyền debug, có thể dùng:

~~~bash
kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  df -h /DUONG_DAN_MOUNT

kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  du -sh /DUONG_DAN_MOUNT

kubectl -n TEN_NAMESPACE exec TEN_POD -c TEN_CONTAINER -- \
  ls -la /DUONG_DAN_MOUNT
~~~

Những lệnh này **không** phát hiện mọi trường hợp như file đã unlink nhưng còn file descriptor mở, inode exhaustion, filesystem ngoài kubelet quản lý hoặc container image/log usage. Với node-level diagnostics cần công cụ và quyền được quản trị chấp thuận.

**Đừng chạy lệnh xóa hàng loạt** kiểu `rm -rf /DUONG_DAN_MOUNT/*` trên workload đang phục vụ khi chưa xác định file ownership, state machine và rủi ro mất dữ liệu.

### 9.6. Không sửa trực tiếp thư mục kubelet trên node

Kubelet quản lý mount và cleanup lifecycle. Xóa thủ công các thư mục bên dưới kubelet root trên một node đang chạy có thể:

- Làm mount/volume của Pod khác lỗi.
- Để lại mount/descriptor không nhất quán.
- Gây gián đoạn runtime, image cache, logs hoặc network sandbox.
- Làm khó điều tra nguyên nhân ban đầu.

Nếu node đầy disk, thực hiện node-maintenance runbook theo platform operator: quan sát kubelet/container runtime, đánh giá images/logs/Pod usage, dọn theo cơ chế được hỗ trợ và xử lý capacity. Không dùng cách “xóa thư mục emptyDir của Pod” để sửa lỗi ngẫu nhiên.

## 10. Thiết kế ứng dụng để mất `emptyDir` không thành sự cố dữ liệu

### 10.1. Mẫu an toàn: cache có thể xây dựng lại

~~~mermaid
flowchart LR
    R["Client request"]
    Cache[("emptyDir cache<br/>chỉ bản sao tạm")]
    Origin[("Nguồn bền vững<br/>database/object storage")]
    R -->|"cache lookup"| Cache
    Cache -->|"cache miss"| Origin
    Origin -->|"nạp lại"| Cache
~~~

Yêu cầu thiết kế:

1. Cache miss vẫn tạo response đúng, dù latency cao hơn.
2. Dữ liệu cache có TTL và quy trình xóa khi đầy.
3. Pod mới bắt đầu với cache rỗng mà không cần người vận hành can thiệp.
4. Readiness/startup có thể đợi warm-up cần thiết nhưng không bắt buộc cache nóng tuyệt đối.
5. Cache có metrics hit ratio, byte usage, cleanup errors, disk/node pressure.

**Không dùng cache làm nguồn duy nhất** chỉ vì “container thường không restart Pod”. Khi node autoscaler scale-down, Pod có thể bị di chuyển/thay, làm cache mất.

### 10.2. Mẫu an toàn: pipeline tạm và kết quả bền vững

~~~text
Input source (durable) -> emptyDir scratch -> transform -> durable result
                            |                    |
                            |                    +-> commit/ack khi upload xong
                            +-> có thể mất nếu Pod bị xóa
~~~

Điểm quyết định:

- Nếu Pod bị evict trước khi ghi durable result, công việc có thể **retry** từ input nguồn.
- Nếu output đã commit nhưng Pod bị kill trước khi báo Job succeeded, retry có thể chạy lại: cần idempotency hoặc khóa xử lý phù hợp.
- Nếu checkpoint đáng giá hơn việc chạy lại từ đầu, lưu checkpoint ra hệ thống bền vững theo chu kỳ, **không chỉ trong emptyDir**.
- Đừng báo HTTP success hoặc ack message trước khi dữ liệu quan trọng được commit ở nơi có durability đúng yêu cầu.

### 10.3. Mẫu an toàn: sidecar phục vụ file được init tạo

Init container tạo assets tạm từ nguồn không nhạy cảm, app đọc chỉ đọc, sidecar có thể cập nhật version mới qua quy trình công bố file an toàn. Khi Pod rollout:

- Init container chạy lại, tạo bản nội dung mới.
- App container mount `emptyDir` mới, không cần dữ liệu Pod cũ.
- Ready chỉ chuyển True khi assets đủ để phục vụ, tránh trả 404 trong lúc init/warm-up.
- Mỗi replica có bản sao riêng; nếu cần nhất quán theo version thì dùng immutable image/artifact digest hoặc nguồn cấu hình/asset đã version hóa.

### 10.4. Anti-pattern: database viết vào `emptyDir`

~~~yaml
# ANTI-PATTERN — chỉ minh họa điều KHÔNG nên làm cho production database
spec:
  containers:
    - name: database
      image: postgres:16
      volumeMounts:
        - name: db-data
          mountPath: /var/lib/postgresql/data
  volumes:
    - name: db-data
      emptyDir: {}
~~~

Một Pod bị xóa hoặc reschedule làm dữ liệu database **không được giữ**. Thêm `restartPolicy: Always`, `readinessProbe` hoặc PriorityClass cao **không cứu dữ liệu** khi Pod bị thay.

Với database production, chọn kiến trúc storage/replication/backup phù hợp (thường PVC và operator/StatefulSet), kèm policy giữ/xóa PV, failover, quorum và restore test. Chỉ chạy database với `emptyDir` trong test **chấp nhận mất sạch dữ liệu** và được đánh dấu rõ là disposable.

### 10.5. Anti-pattern: giả định mọi Pod của Deployment chia sẻ file

Ví dụ hai replicas:

~~~text
Deployment report-worker replicas=2
  Pod A: /work/report.csv thuộc emptyDir A
  Pod B: /work/report.csv thuộc emptyDir B
~~~

Client được Service load balance tới Pod B **không** thấy file do Pod A tạo, dù container path cùng `/work/report.csv`. Vấn đề không nằm ở Service selector hay DNS: dữ liệu nằm tại **hai volume tạm riêng**. Dùng shared storage/object store hoặc thay thiết kế giao tiếp giữa replicas nếu business workflow yêu cầu.

### 10.6. Anti-pattern: mount `emptyDir` che directory có sẵn trong image

Nếu image chứa code tại `/app` và bạn mount một `emptyDir` rỗng vào `/app`:

~~~yaml
volumeMounts:
  - name: scratch
    mountPath: /app
~~~

Nội dung đã có trong image tại `/app` có thể bị **che bởi filesystem mount** trong container. App có thể báo “file not found” hoặc không khởi động. Tránh mount đè đường dẫn code/config; dùng path riêng như `/var/cache/app` hoặc `/work`, hoặc copy seed cần thiết qua init container nếu thật sự có lý do.

### 10.7. Anti-pattern: dùng `sizeLimit` như cam kết về hiệu năng

`emptyDir.sizeLimit: 1Gi` không có nghĩa:

- Node đã dành riêng 1Gi disk trống cho Pod.
- Volume đạt SLA IOPS/throughput/latency.
- Pod được bảo vệ khỏi DiskPressure của node khác.
- File được bảo đảm giữ sau node drain hoặc Pod deletion.

Đối với ứng dụng cần I/O ổn định, phải đo node filesystem, storage backend và behavior khi cạnh tranh. Nếu cần bền vững hoặc SLA storage riêng, đánh giá PVC/storage class phù hợp.

## 11. Checklist áp dụng trong môi trường thật

### Trước khi chọn volume

- [ ] Dữ liệu này có thể **mất toàn bộ** khi Pod bị xóa hoặc tạo lại không?
- [ ] Nếu không, đã chọn PVC/object store/database/queue bền vững phù hợp chưa?
- [ ] Có nhiều Pod cần chia sẻ dữ liệu không? `emptyDir` chỉ chia sẻ **trong cùng Pod**.
- [ ] Vòng đời init/app/sidecar đã rõ: ai ghi, ai đọc, ai xóa file?
- [ ] Dữ liệu có thể sinh lại sau cache miss/Pod reschedule hay không?
- [ ] Có yêu cầu về RPO/RTO, backup, replica consistency hoặc audit cần storage khác không?

### Khi cấu hình

- [ ] `spec.volumes[].emptyDir` và `volumeMounts[].name` khớp, mountPath không che nội dung quan trọng của image.
- [ ] Đã chọn mặc định node filesystem hay `medium: Memory` theo dung lượng/latency/chi phí.
- [ ] Có `sizeLimit` phù hợp; không xem nó là hard reservation của node.
- [ ] Với disk-backed volume, khai báo requests/limits `ephemeral-storage` khi policy/nền tảng yêu cầu.
- [ ] Với tmpfs, tính dung lượng volume vào **memory budget** và kiểm tra OOM risk.
- [ ] Có `resources.requests/limits` CPU/memory cho init/app containers theo nhu cầu.
- [ ] Dùng UID/GID/`fsGroup` và `readOnly` mount để giảm rủi ro quyền truy cập.
- [ ] Không đưa Secret/password thật vào volume nếu chưa đánh giá bảo mật và lifecycle.
- [ ] Không dùng `hostPath`/privileged chỉ để làm file chia sẻ dễ hơn.

### Khi vận hành

- [ ] Có metrics/cảnh báo disk/node `DiskPressure`, memory pressure, Pod eviction/OOM và lỗi ENOSPC.
- [ ] Có cơ chế xóa cache/temp file theo giới hạn, không để log/unbounded artifacts lấp đầy node.
- [ ] Có runbook phân biệt **container restart** với **Pod replacement** bằng UID.
- [ ] Đã kiểm thử rollout, scale-out, scale-down, drain và node loss ở môi trường thử nghiệm phù hợp.
- [ ] Không dùng nội dung `emptyDir` làm nguồn dữ liệu duy nhất cho request đã được xác nhận thành công.
- [ ] Có cleanup/termination logic theo best effort, nhưng không dựa vào SIGTERM/preStop làm bảo đảm durability.
- [ ] Đã xác định dữ liệu từ Job retry hoặc StatefulSet Pod mới phải được tái tạo hay tải từ đâu.
- [ ] Khi xử lý sự cố, không xóa thủ công dữ liệu dưới kubelet root trên node.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`emptyDir` bị xóa mỗi khi container restart.” | Volume gắn với **Pod**, không phải một lần khởi động container; thường còn khi container restart trong cùng Pod. |
| “Pod mới có cùng tên nên dùng lại `emptyDir` cũ.” | UID Pod mới có volume mới, ban đầu trống. |
| “Deployment rollout giữ cache cũ vì cùng selector.” | Pod template thay tạo Pod mới; `emptyDir` không được migrate. |
| “StatefulSet có ordinal ổn định nên emptyDir persistent.” | Danh tính tên Pod khác lifecycle volume; cần PVC cho dữ liệu bền vững. |
| “Hai Pod cùng khai báo `name: cache` sẽ thấy cùng folder.” | Tên chỉ có scope trong từng Pod spec; mỗi Pod có volume riêng. |
| “Dùng Service là có thể đọc chung file emptyDir giữa replicas.” | Service giải quyết mạng, không chia sẻ filesystem. |
| “`medium: Memory` không ảnh hưởng memory limit.” | tmpfs được tính vào memory usage, có thể gây OOM. |
| “`ephemeral-storage` limit bảo vệ tmpfs.” | tmpfs tính vào memory, không như disk-backed local ephemeral storage. |
| “`sizeLimit` bảo đảm có đủ disk trống và IOPS.” | Không có hard reservation/performance SLA; node filesystem có thể đầy trước. |
| “Pod Guaranteed hoặc priority cao sẽ không mất emptyDir.” | QoS/priority không thay đổi lifecycle của volume. |
| “Pod Evicted chỉ restart container nên file còn.” | Eviction loại Pod khỏi node; volume tạm không được bảo toàn. |
| “Chỉ cần preStop hook là file chắc chắn upload xong.” | Node failure/forced termination có thể bỏ qua hoặc cắt ngắn graceful shutdown. |
| “Mount readOnly cho reader có nghĩa writer không thể sửa dữ liệu.” | readOnly chỉ áp trên mount của reader; writer vẫn có thể cập nhật/xóa. |
| “`hostPath` là cách tốt để làm dữ liệu tạm persistent.” | HostPath phụ thuộc node và có rủi ro bảo mật, không phải storage bền vững portable. |
| “Xóa Pod giúp xóa an toàn mọi secret từng ghi trong volume.” | Dọn lifecycle không phải cryptographic secure erase hoặc bảo đảm không còn bản sao. |
| “`kubectl top` không thấy disk nghĩa là emptyDir không chiếm disk.” | Metrics Server chủ yếu CPU/memory; cần telemetry local storage phù hợp. |

## 13. Câu hỏi tự kiểm tra

1. `emptyDir` được tạo ở thời điểm nào trong vòng đời của Pod? Nó có được tạo ngay khi API server lưu Pod manifest không?
2. Vì sao một container crash rồi restart trong cùng Pod thường vẫn đọc được file ở `emptyDir`?
3. Sau khi Pod bị xóa và Deployment tạo Pod mới cùng label, dữ liệu `emptyDir` cũ đi đâu?
4. Nếu StatefulSet tạo lại `db-0` với cùng tên, vì sao `emptyDir` của Pod trước không được giữ?
5. Phân biệt một volume `emptyDir` được mount tại `/out` trong init container và `/app/data` trong app container. Hai đường dẫn có trỏ tới cùng dữ liệu không?
6. Tại sao hai Pod replica dùng cùng `emptyDir.name` không chia sẻ được file?
7. Khi nào chọn `medium: Memory` thay vì `emptyDir: {}`? Những rủi ro memory nào xuất hiện?
8. Một container có memory limit 128Mi, heap cần 100Mi và ghi thêm 50Mi vào tmpfs. Điều gì có thể xảy ra dù `sizeLimit: 64Mi`?
9. `emptyDir.sizeLimit` khác `resources.requests.ephemeral-storage` và `resources.limits.ephemeral-storage` như thế nào?
10. Vì sao node có thể báo DiskPressure khi một `emptyDir` vẫn chưa đạt sizeLimit?
11. Vì sao Pod `Evicted` khác container `OOMKilled` về khả năng giữ volume trong cùng Pod?
12. Nếu hai container mount chung volume nhưng reader bị Permission denied, bạn sẽ kiểm tra UID/GID/`fsGroup` và mount thế nào?
13. Một writer đang ghi file và reader đọc ngay, rủi ro nào xảy ra? Làm sao công bố file đã hoàn tất an toàn hơn?
14. Nếu ứng dụng dùng `emptyDir` làm cache, những đặc tính nào cần có để Pod mới khởi động với cache rỗng mà vẫn đúng nghiệp vụ?
15. Vì sao dùng `emptyDir` cho database data directory là anti-pattern dù ứng dụng có replica và restartPolicy Always?
16. `readOnly: true` trên mount của reader có bảo đảm writer không thay đổi được file trong cùng volume không?
17. Vì sao mount `emptyDir` rỗng vào đường dẫn đang chứa code/config trong image có thể khiến ứng dụng không khởi động?
18. Pod có UID mới nhưng `seed.txt` vẫn xuất hiện do init container. Vì sao phải dùng một marker riêng để kiểm chứng lifecycle?
19. Với Job xử lý lâu, checkpoint cần sống qua node eviction. Nên lưu checkpoint vào đâu thay vì chỉ emptyDir?
20. Quy trình nào an toàn hơn khi `df` cho thấy disk đầy: xóa thủ công thư mục kubelet trên node, hay điều tra node pressure và cleanup qua runbook?

## 14. Tài liệu tham khảo để đối chiếu với phiên bản cluster

Các tài liệu chính thức của Kubernetes giải thích kỹ hơn về volume lifecycle và cách quản lý tài nguyên:

1. [Kubernetes — Volumes: `emptyDir`](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir): lúc tạo/xóa, chia sẻ giữa containers, `medium` và `sizeLimit`.
2. [Kubernetes — Local ephemeral storage](https://kubernetes.io/docs/concepts/storage/ephemeral-storage/): scheduler, disk accounting, logs/writable layers, quota, measurement và eviction.
3. [Kubernetes — Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory-backed `emptyDir`, memory limits, requests/limits và OOM.
4. [Kubernetes — Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/): `emptyDir`, CSI ephemeral và generic ephemeral volumes.
5. [Kubernetes — Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): kubelet eviction signals, Pod eviction và áp lực node.
6. [Kubernetes — Configure a Pod to use a volume for storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/): ví dụ cấu hình và mount volume.

Các chi tiết về storage filesystem layout, container runtime, cgroups, swap, quota và cách enforce `sizeLimit` có thể thay đổi theo **Kubernetes version, node OS và cấu hình cluster**. Hãy đối chiếu tài liệu phiên bản đang vận hành và xác minh bằng các metrics/events thực; ví dụ trong bài chỉ dùng cho **lab đã được phép**, không phải một runbook tự động dọn tài nguyên production.

**Ghi nhớ:** `emptyDir` là **không gian dữ liệu tạm thuộc một Pod trên một node**. Nó phù hợp để chia sẻ file giữa init/app/sidecar hoặc làm scratch/cache có thể dựng lại; dữ liệu thường sống qua **container restart trong cùng Pod** nhưng **không theo Pod mới** sau deletion, eviction, reschedule hay rollout. Chọn `sizeLimit`, requests/limits và medium đúng tài nguyên; giữ dữ liệu quan trọng ở **PVC/object storage/database** có durability phù hợp. Khi debug, luôn kiểm tra **Pod UID, mount path, node pressure, memory/disk accounting và Events** trước khi kết luận volume bị mất.
