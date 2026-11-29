# Tài nguyên ephemeral-storage và ảnh hưởng của log hoặc tệp ghi cục bộ

## 1. Vì sao Pod có thể bị evict dù CPU và RAM vẫn bình thường?

Một Deployment xử lý HTTP có CPU sử dụng thấp, bộ nhớ ổn định và không có lỗi liveness probe. Tuy nhiên, vào giờ cao điểm, một số Pod bị kết thúc với thông báo `Evicted`; trên node xuất hiện `DiskPressure`. Kiểm tra kỹ hơn cho thấy ứng dụng ghi log rất nhiều vào stdout và lưu tệp tạm trong `/tmp`. Những dữ liệu này không nằm trong PVC mà đang chiếm **bộ nhớ lưu trữ cục bộ tạm thời của node**.

Trong Kubernetes, tài nguyên **`ephemeral-storage`** giúp khai báo nhu cầu và giới hạn đối với phần lưu trữ tạm thời trên node mà kubelet theo dõi. Nó liên quan đến các lớp dữ liệu như writable layer của container, log container và `emptyDir` trên đĩa. Không hiểu cơ chế này dễ gây ra các lỗi vận hành:

- Scheduler đặt quá nhiều Pod lên một node vì workload không khai báo nhu cầu đĩa tạm.
- Pod ghi file lớn vào writable layer hoặc `emptyDir` khiến node hết không gian.
- Log stdout/stderr chiếm nhiều đĩa do lượng ghi cao hoặc cấu hình rotation/thu thập không phù hợp.
- Pod bị evict, controller tạo Pod mới và dữ liệu tạm trong Pod cũ mất.
- Một node có thể `DiskPressure` dù **không Pod nào vượt giới hạn riêng**, do image cache, log hệ thống hoặc tổng nhu cầu của nhiều workload.

Bài thuộc chương **Tài nguyên tính toán** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung hỗ trợ việc triển khai, cập nhật, giám sát và khắc phục sự cố Pod, Deployment, Service, scheduling và lưu trữ theo nguyên tắc trạng thái mong muốn, có giới hạn tài nguyên và vận hành an toàn.

### Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt local ephemeral storage với RAM, image layers, PVC, `emptyDir` trên RAM và các loại volume khác.
2. Khai báo đúng `resources.requests.ephemeral-storage` và `resources.limits.ephemeral-storage`; hiểu đơn vị `Mi`/`Gi` và cách scheduler/kubelet sử dụng chúng.
3. Phân tích tác động của file trong writable layer, file ở `emptyDir` và log stdout/stderr tới mức tiêu thụ đĩa.
4. Giải thích eviction khi vượt giới hạn cục bộ và eviction do node `DiskPressure`; không nhầm với `OOMKilled`.
5. Dùng `kubectl` và nguồn metrics thích hợp để chẩn đoán, biết giới hạn của `kubectl top`.
6. Thực hành ghi một lượng dữ liệu nhỏ, hữu hạn, kiểm tra Pod và quan sát dữ liệu tạm mất khi Pod được tạo lại.
7. Đề xuất chính sách request/limit, giám sát, log rotation, lưu trữ lâu dài và runbook ứng phó sự cố.

> **An toàn lab:** Không cố tình làm đầy đĩa node, không tạo vòng lặp ghi vô hạn và không can thiệp `/var/lib/kubelet` hay `/var/log` của node. Bài lab chỉ ghi khoảng 8 MiB dữ liệu thử nghiệm trong một namespace dành riêng và không chủ động gây eviction.

## 2. Local ephemeral storage gồm những gì?

**Ephemeral** có nghĩa dữ liệu tạm gắn với vòng đời thực thi, không hàm ý tất cả dữ liệu đó nằm trong cùng một loại filesystem hay được giới hạn theo cùng cơ chế.

Các thành phần chính mà Kubernetes tính đến khi quản lý **local ephemeral storage của Pod**:

| Nơi sử dụng | Ví dụ | Đặc điểm vòng đời |
| --- | --- | --- |
| **Writable layer của container** | File ứng dụng tạo tại `/tmp/report.tmp` hoặc `/var/cache/app` khi không mount volume khác | Gắn với **container instance**; có thể mất khi container được tạo lại |
| **Log container** | Dữ liệu ứng dụng ghi ra stdout/stderr, được container runtime/kubelet lưu thành file log trên node | Nằm trên storage của node; phụ thuộc rotation và retention của kubelet/runtime |
| **`emptyDir` trên đĩa** | `/scratch`, file trung gian của batch, cache ngắn hạn dùng chung nhiều container | Gắn với **Pod**; thường còn qua container restart nhưng mất khi Pod bị xóa/evict |
| **Tài nguyên hệ thống khác trên node** | Image cache, log của node, container runtime data | Có thể gây áp lực filesystem; không phải tất cả đều được tính vào **giới hạn riêng** của mỗi Pod |

### 2.1. Sơ đồ đường ghi dữ liệu

```mermaid
flowchart TB
    App["Tiến trình trong container"] -->|"Ghi /tmp không mount volume"| RW["Container writable layer"]
    App -->|"Ghi stdout/stderr"| CRI["Container runtime log files"]
    App -->|"Ghi /scratch đã mount"| ED["emptyDir trên đĩa"]
    App -->|"Ghi /memory đã mount tmpfs"| MEM["emptyDir medium: Memory"]
    App -->|"Ghi /data đã mount PVC"| PVC["PersistentVolume / backend lưu trữ"]
    RW --> DISK["Node local disk và kubelet accounting"]
    CRI --> DISK
    ED --> DISK
    MEM --> RAM["Memory accounting của container/Pod"]
    PVC --> STORAGE["Quy tắc của PV/CSI và backend"]
```

**Điểm cần nhớ:** Không thể kết luận một đường dẫn được tính vào `ephemeral-storage` chỉ từ tên `/tmp`, `/var/log` hay `/data`. Phải biết nơi đó là **container writable layer** hay một **volume được mount**, và volume thuộc loại gì.

### 2.2. Những loại không nên gộp nhầm

- **`emptyDir.medium: Memory`** dùng tmpfs, thường được tính vào **memory usage** và có thể dẫn tới vấn đề giới hạn RAM/OOM. Nó **không** phải lựa chọn để tránh cả disk lẫn RAM quota.
- **PVC/PV** do storage backend quản lý có vòng đời và quota riêng; kích thước PVC không được coi là `requests.ephemeral-storage` của Pod.
- **Image layers** được node tải và cache có thể tiêu thụ filesystem của runtime; nhưng dung lượng các lớp image dùng chung không được suy trực tiếp thành writable-layer usage trong giới hạn Pod.
- **`hostPath`** hoặc một volume bên ngoài có thể tiêu thụ đĩa node nhưng không được áp dụng đầy đủ kế toán/giới hạn local ephemeral storage giống `emptyDir`. Tránh dùng `hostPath` làm đường vòng để vượt giới hạn.
- **Generic ephemeral volume** được cấp qua cơ chế PVC/CSI khác với local `ephemeral-storage` của writable layer/log/`emptyDir`. Tên có chữ “ephemeral” **không đồng nghĩa** tài nguyên `resources.ephemeral-storage`.

Vì vậy, khi thiết kế workload, cần phân loại rõ **cache/tệp trung gian**, **log**, **dữ liệu nghiệp vụ cần tồn tại** và **dữ liệu mật** trước khi chọn nơi lưu trữ.

## 3. Requests và limits của `ephemeral-storage`

Kubernetes hỗ trợ khai báo ephemeral storage ở mức container tương tự cú pháp CPU/RAM:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
    ephemeral-storage: "100Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
    ephemeral-storage: "500Mi"
```

**`requests.ephemeral-storage`** và **`limits.ephemeral-storage`** không có cùng ý nghĩa.

### 3.1. `requests` giúp scheduler dự trù dung lượng

Scheduler sử dụng yêu cầu tài nguyên trong Pod khi xét khả năng đặt Pod lên node, dựa trên tài nguyên có thể phân bổ (**allocatable**) và các request đã được đặt.

Ví dụ một node có **20 GiB allocatable ephemeral-storage** theo Kubernetes, các Pod hiện tại đã có tổng request 17 GiB. Một Pod mới request 4 GiB có thể không đủ điều kiện schedule lên node đó, dù phép đo `df` tại một thời điểm còn nhiều dung lượng trống.

Cần phân biệt:

- Request là **lượng tài nguyên dành cho tính toán placement**, không phải phân vùng đĩa riêng được kubelet đặt trước trên filesystem.
- Pod có thể **sử dụng thực tế ít hơn hoặc nhiều hơn request** trong khi chạy.
- Có thể có Pod `Pending` vì tổng request vượt allocatable trong khi mức dùng thực tế hiện thấp.
- Pod không đặt request hoặc đặt quá thấp có thể khiến scheduler **đánh giá thiếu nhu cầu**; khi workload thật ghi log/file, node dễ chịu áp lực.

Với Pod nhiều container, effective request do scheduler tính có xét app containers, init containers và những quy tắc lập lịch riêng; **không dùng phép cộng đơn giản** cho mọi Pod chứa init/native sidecar. Trong lab một container ở phần sau, request của Pod bằng request container đó.

### 3.2. `limits` hỗ trợ kubelet phát hiện vượt mức sử dụng

Limit đặt mức sử dụng local ephemeral storage mà kubelet giám sát cho container/Pod. Tùy cách cấu hình và đo đạc:

- Kubelet có thể phát hiện **writable layer cộng log** của một container vượt `limits.ephemeral-storage` đã khai báo.
- Kubelet có thể xét **tổng mức dùng của các container và `emptyDir` trên đĩa** so với giới hạn hiệu lực ở cấp Pod được tổng hợp từ các giới hạn container.
- Kubelet có thể đánh dấu **Pod để eviction** khi phát hiện vi phạm. Việc này không giống CPU throttling hay cgroup memory limit.

**Không xem ephemeral-storage limit như “hard filesystem quota” luôn chặn chính xác byte thứ N.** Kubelet đo theo chu kỳ hoặc cơ chế kế toán được hỗ trợ. Một ứng dụng có thể vượt ngưỡng trong khoảng thời gian ngắn trước khi kubelet xử lý, hoặc filesystem/node có thể hết chỗ trước khi phép đo cập nhật.

### 3.3. Trường hợp container không có requests/limits

Nếu ứng dụng không khai báo ephemeral storage:

- Scheduler không có thông tin đầy đủ về lượng đĩa tạm mà workload cần.
- Một container có thể ghi dữ liệu cho đến khi bị ràng buộc bởi filesystem/quota khác hoặc node pressure.
- Pod vẫn có thể bị **node-pressure eviction** ngay cả khi không khai báo `limits.ephemeral-storage`.
- Namespace có `ResourceQuota`/`LimitRange` có thể chặn admission hoặc cấp giá trị mặc định tùy chính sách.

**Tốt nhất:** Chọn request theo mức dùng thực tế thường gặp hoặc phân vị phù hợp, cộng headroom cho log/batch, và limit theo dung lượng mất kiểm soát chấp nhận được. Không đặt `limit=request` chỉ để “cho đẹp” nếu ứng dụng có đỉnh ghi lớn chính đáng.

### 3.4. Đơn vị phải ghi chính xác

Kubernetes quantity hỗ trợ đơn vị thập phân và nhị phân:

| Giá trị | Diễn giải | Ghi chú |
| --- | --- | --- |
| `100Mi` | 100 mebibytes = 100 × 2²⁰ bytes | Phù hợp khi định dung lượng theo MiB |
| `1Gi` | 1 gibibyte = 2³⁰ bytes | Khác `1G` |
| `1G` | 1 gigabyte = 10⁹ bytes | Đơn vị thập phân |
| `500M` | 500 × 10⁶ bytes | Khoảng 476,8 MiB |
| `400m` | **0,4 byte** theo quy tắc milli-quantity | **Sai sót rất nguy hiểm** nếu muốn viết 400 MiB |

**Không dùng `m` để biểu thị “mega”.** Trong resource quantity, `m` nghĩa là **milli**; chỉ nên dùng `Mi`/`Gi` hoặc `M`/`G` với chủ đích rõ. Cú pháp có thể hợp lệ nhưng mang giá trị cực nhỏ, khiến các kết quả admission/eviction khó hiểu.

### 3.5. Ví dụ tính nguồn lực

Một Deployment có 4 replica. Mỗi Pod gồm một app container request 200Mi và limit 600Mi local ephemeral-storage; không có init container hoặc sidecar.

```text
Tổng request dự kiến = 4 × 200Mi = 800Mi
Tổng mức limit danh nghĩa = 4 × 600Mi = 2400Mi
```

Đây là **dung lượng tạm dự kiến dành cho bốn Pod**, không tính image layers, hệ điều hành, log hệ thống và tài nguyên cluster-shared. Khi HPA tăng từ 4 lên 8 replica, tổng request sẽ tăng theo; cần đo cả disk capacity của node pool chứ không chỉ CPU/RAM.

## 4. Ảnh hưởng của log và tệp ghi cục bộ

### 4.1. Stdout/stderr không phải luồng dữ liệu “không chiếm đĩa”

Khi ứng dụng viết:

```sh
echo "request completed"
echo "request failed" >&2
```

Container runtime thường lưu stdout/stderr của container dưới dạng log file theo giao thức runtime trên node; kubelet dùng chúng để cung cấp `kubectl logs`. Vì vậy **log stdout/stderr vẫn chiếm local disk**, không chỉ lưu trong RAM hay lập tức biến mất sau khi hiển thị trên terminal.

Ví dụ một Pod tạo log trung bình 1 MiB/phút:

```text
1 MiB/phút × 60 phút = 60 MiB/giờ
60 MiB/giờ × 24 giờ = 1440 MiB/ngày (≈ 1,41 GiB/ngày)
```

Nếu không có cơ chế giới hạn log trên node, nhiều Pod cùng phát log có thể làm cạn disk rất nhanh. Trên Kubernetes thực tế, kubelet/container runtime thường có **cơ chế log rotation** và thời gian lưu tùy cấu hình. Phép tính trên là **lượng dữ liệu log được phát sinh**, không khẳng định tất cả 1,41 GiB sẽ luôn nằm đồng thời trên node.

### 4.2. Ghi file vào writable layer cũng chiếm dung lượng

Đoạn ứng dụng:

```sh
echo "temporary result" > /tmp/result.txt
```

Nếu `/tmp` không được mount bằng volume khác, file nằm trong writable layer của container. Khi container instance được tạo lại sau crash/restart, đừng kỳ vọng file này còn tồn tại. Với ứng dụng có cache không kiểm soát, file có thể liên tục tích lũy và làm tăng local ephemeral-storage usage.

Các thư mục dễ có ghi tạm:

- `/tmp`, `/var/tmp` của runtime/app.
- `/var/cache/app`, thư mục decompression, build/temp artifacts.
- Thư mục làm việc mà chương trình ghi file kết quả trung gian.
- File log **do ứng dụng tự mở và ghi vào filesystem** thay vì stdout/stderr.

**`kubectl logs` chỉ đọc log stdout/stderr do runtime quản lý.** Nếu app ghi `/var/log/app.log` trong writable layer, không mặc định `kubectl logs` sẽ hiển thị file đó. Cần thiết kế thu thập file log hoặc chuyển sang stdout theo chiến lược quan sát được hỗ trợ.

### 4.3. Log rotation không thay thế log collection

Các thiết lập kubelet như `containerLogMaxSize` và `containerLogMaxFiles` điều khiển giới hạn/rotation log container tùy môi trường. Chúng có thể hạn chế số byte log còn được giữ tại node nhưng:

- `kubectl logs` không phải kho lưu trữ log vô hạn và thường chỉ truy cập log hiện có theo cơ chế runtime/kubelet.
- Log cũ bị rotate/xóa có thể không còn để điều tra.
- Pod bị xóa hoặc evict có thể mất đường truy cập log cục bộ.
- Một container ghi log quá nhanh có thể gây áp lực I/O ngay cả khi log được rotation.
- Muốn bảo đảm retention/audit theo nghiệp vụ phải gửi log tới hệ thống tập trung có chính sách lưu trữ và bảo mật riêng.

**Khuyến nghị:** Log có cấu trúc, giới hạn độ dài và mức log theo môi trường, tránh dump payload lớn/nhạy cảm; triển khai collector với buffer, rate limit và giám sát lỗi thu thập. Không dùng log debug vô hạn làm cơ chế lưu dữ liệu nghiệp vụ.

### 4.4. File bị xóa nhưng vẫn mở

Trong một số filesystem và chế độ đo của kubelet, ứng dụng có thể xóa tên file nhưng tiến trình vẫn giữ **file descriptor đang mở**, nên dung lượng thực tế chưa được hệ điều hành giải phóng. Một cơ chế quét thư mục có thể không tính chính xác trường hợp file đã unlink nhưng vẫn đang mở.

Nếu node hết đĩa mà không tìm thấy file lớn tương ứng, cần nghĩ đến:

- File log hoặc tệp tạm đã xóa nhưng tiến trình vẫn ghi.
- Runtime/container layer, image cache hoặc snapshot.
- File ở filesystem khác với nơi công cụ giám sát đang đo.
- Inode pressure, không chỉ số byte còn trống.

Không dùng thao tác xóa tay file bên dưới đường dẫn nội bộ container runtime trên node như phương pháp xử lý mặc định; có thể làm hỏng trạng thái runtime/logging.

## 5. `emptyDir`: dữ liệu tồn tại theo Pod, không theo container

`emptyDir` được tạo khi Pod được gán node và Pod được thiết lập, rồi tồn tại trong vòng đời Pod đó. Các container trong **cùng Pod** có thể mount chung volume để trao đổi dữ liệu tạm.

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: "512Mi"
containers:
  - name: worker
    image: busybox:1.36
    volumeMounts:
      - name: scratch
        mountPath: /scratch
```

Đây là một đoạn trích Pod spec. Nếu không cấu hình `medium`, `emptyDir` sử dụng storage cục bộ của node tùy thiết lập kubelet/runtime.

### 5.1. Phân biệt các trường hợp vòng đời

| Sự kiện | Writable layer của container | `emptyDir` trên đĩa | PVC |
| --- | --- | --- | --- |
| Container restart **trong cùng Pod** | Có thể mất nội dung của instance trước | **Thường được giữ** vì Pod chưa bị thay | Có thể vẫn mount; phụ thuộc backend |
| Pod bị xóa và tạo Pod mới | Mất writable layer cũ | **Mất volume cũ** của Pod | Tùy cách khai báo/retention/attach |
| Node bị mất hoặc Pod bị evict | Không bảo đảm còn | Không bền vững để khôi phục | Tùy backend/CSI, có thể tồn tại và mount lại |
| Scale Deployment lên thêm replica | Mỗi Pod mới có writable layer riêng | Mỗi Pod có `emptyDir` riêng | Cần thiết kế volume/claim riêng |

Nhầm lẫn phổ biến là “container đã restart mà file trong `emptyDir` vẫn còn, vậy `emptyDir` là lưu trữ bền vững”. Không đúng: điểm duy trì là **Pod object/vòng đời Pod**, không phải khả năng phục hồi sau Pod replacement hoặc hỏng node.

### 5.2. `sizeLimit` và `ephemeral-storage.limit` không thay thế nhau

- `emptyDir.sizeLimit` đặt mức dung lượng mong muốn cho **một volume `emptyDir` cụ thể**.
- `resources.limits.ephemeral-storage` liên quan tới tổng local ephemeral storage do container/Pod sử dụng theo kubelet accounting, bao gồm writable layer, log và những `emptyDir` trên disk thích hợp.
- Nếu có nhiều `emptyDir` và log lớn, chỉ giới hạn từng volume không đủ để bảo đảm Pod không vượt mức dùng tổng.
- Cơ chế kiểm tra `emptyDir` trên đĩa cũng không phải lúc nào là quota chặn ghi tức thì; kubelet có thể **evict Pod sau khi quan sát mức dùng vượt**.

**Ví dụ:** App có `emptyDir.sizeLimit=300Mi`, nhưng ghi 250Mi vào `/scratch`, 200Mi vào writable layer và tạo 150Mi log. Tổng sử dụng liên quan Pod có thể khoảng **600Mi**. Một limit 500Mi ở container/Pod có thể dẫn đến eviction khi kubelet phát hiện mức vượt, dù `/scratch` chưa vượt 300Mi.

### 5.3. `medium: Memory` chuyển áp lực từ disk sang RAM

```yaml
volumes:
  - name: fast-tmp
    emptyDir:
      medium: Memory
      sizeLimit: "128Mi"
```

Volume này dùng tmpfs: nhanh cho dữ liệu nhỏ nhưng phải tính **memory usage** vào capacity của container/Pod. Ghi vượt budget memory có thể dẫn đến OOM/kill hoặc lỗi không đủ bộ nhớ, không giải quyết vấn đề bằng cách “biến đĩa thành RAM miễn phí”.

**Không chọn tmpfs chỉ để tránh `DiskPressure`** nếu chương trình tạo file lớn hoặc node thiếu RAM. Nếu dữ liệu cần sống sau Pod replacement, dùng PVC/object storage/cơ sở dữ liệu phù hợp thay vì `emptyDir` trên disk hoặc memory.

### 5.4. PVC và dữ liệu thực sự cần giữ

Với các dữ liệu như kết quả batch đã commit, upload người dùng hoặc state phải phục hồi, cần thiết kế lưu trữ có vòng đời độc lập với Pod. PVC có thể là một lựa chọn, nhưng còn phải kiểm tra:

- Access mode và khả năng nhiều Pod cùng truy cập.
- StorageClass, topology, zone và CSI driver.
- Retention/reclaim policy, snapshot, backup và disaster recovery.
- Quyền ghi, ownership và đặc tính nhất quán của filesystem.
- Mức ảnh hưởng nếu node/zone hỏng hoặc Pod bị controller thay thế.

**PVC không tự bảo đảm backup** và không phù hợp với mọi mô hình chia sẻ file. Đừng chuyển log debug ngắn hạn sang PVC chỉ vì muốn chúng không bị xóa, nếu hệ thống thu thập log tập trung phù hợp hơn.

## 6. Vượt giới hạn Pod khác với DiskPressure của node

Kubernetes có **ít nhất hai nguyên nhân vận hành** liên quan local ephemeral storage cần phân biệt:

### 6.1. Eviction vì một Pod vượt mức sử dụng cho phép

Ví dụ Pod có limit áp dụng `ephemeral-storage: 100Mi`. Nếu writable layer, log và `emptyDir` trên đĩa tạo mức dùng vượt giới hạn kubelet đang theo dõi, kubelet có thể đánh dấu Pod để eviction.

Quan sát có thể thấy:

```text
Pod phase: Failed
Reason: Evicted
Message: Pod ephemeral local storage usage exceeds the total limit ...
```

Thông điệp cụ thể phụ thuộc phiên bản Kubernetes và điều kiện; không xem đây là chuỗi tuyệt đối phải xuất hiện nguyên văn.

**Điểm quan trọng:** Có thể xảy ra eviction của Pod do limit **mà node chưa có DiskPressure**. Nguyên nhân không phải CPU/memory và không giải quyết bằng cách tăng liveness timeout.

### 6.2. Eviction vì node có `DiskPressure`

Kubelet theo dõi các tín hiệu filesystem như dung lượng trống và inode còn lại của các filesystem phục vụ node/runtime, ví dụ `nodefs`, `imagefs` hoặc `containerfs` tùy phiên bản và bố trí filesystem được hỗ trợ.

Khi một tín hiệu qua ngưỡng eviction, kubelet có thể:

1. Tìm cách thu hồi dung lượng có thể thu hồi, như image không sử dụng hoặc dữ liệu container phù hợp.
2. Nếu vẫn cần, chọn Pod để eviction nhằm giải phóng tài nguyên.
3. Ghi Node condition/Events và Pod status; scheduler có thể tránh đặt Pod mới lên node bị taint/pressure theo cơ chế cluster.

Một Pod có thể bị evict khi **nó chưa vượt giới hạn riêng** nhưng node bị áp lực vì tổng mức dùng của nhiều Pod, image cache, log node hoặc tài nguyên hệ thống khác.

### 6.3. So sánh hai nhóm sự cố

| Khía cạnh | Vượt ephemeral-storage limit của Pod | Node `DiskPressure` |
| --- | --- | --- |
| Phạm vi | Một Pod/container/`emptyDir` vượt mức được theo dõi | Toàn filesystem của node thiếu bytes/inodes |
| Pod nào bị ảnh hưởng | Pod có usage vượt limit có thể bị evict | Kubelet chọn Pod theo thuật toán eviction và các chỉ số pressure |
| Node condition | Có thể vẫn `DiskPressure=False` | Có thể `DiskPressure=True` |
| Vai trò requests | Không phải điều kiện duy nhất để xét vượt limit | Có liên quan tới thứ tự eviction trong một số trường hợp, cùng Priority và mức dùng |
| Quy trình khắc phục | Giảm log/temp, sửa limit hợp lý, lưu tệp ở nơi đúng | Xử lý nguyên nhân đầy filesystem; image/log/temp của nhiều workload |
| Thêm CPU limit | Không xử lý trực tiếp | Không xử lý trực tiếp |
| Thêm node | Có thể giúp capacity để scheduler chọn node khác | Có thể giảm áp lực nếu phân bố lại Pod nhưng không thay việc xử lý rò rỉ |

**Đừng nhầm với QoS Class.** Kubernetes QoS `Guaranteed`/`Burstable`/`BestEffort` chủ yếu được xác định theo CPU/memory requests/limits. Không thể kết luận một Pod “Guaranteed cho disk” chỉ vì đặt `ephemeral-storage limit=request`.

### 6.4. Node pressure và giới hạn đo đạc

Kubelet hỗ trợ các cách đo local ephemeral storage tùy hệ thống, chẳng hạn quét thư mục hoặc cơ chế project quota trên filesystem được hỗ trợ. Việc kế toán phụ thuộc bố trí filesystem thực tế và cấu hình kubelet/runtime. Không phải mọi custom mount layout đều được đo/gắn quota giống nhau.

Điều này tạo hai rủi ro:

- Node thiếu đĩa thực tế dù chỉ số Pod-level ephemeral usage có vẻ thấp.
- Một số file đã xóa nhưng vẫn mở hoặc dữ liệu runtime ở vị trí khác có thể không được phản ánh như người dùng suy đoán từ `du`.

Khi nghi ngờ mất cân đối giữa metrics và `DiskPressure`, cần điều tra **cả node filesystem, container runtime, image cache và đường đi dữ liệu** theo runbook của đội nền tảng, thay vì dựa duy nhất vào con số request/limit trên Pod.

## 7. Manifest lab: viết một lượng dữ liệu tạm có giới hạn

Lab dùng một Pod tên `ephemeral-demo` trong namespace `ephemeral-lab`. Container BusyBox tạo file 8 MiB trong `emptyDir`, một file nhỏ trong writable layer và một số dòng log rồi ngủ. Không có vòng lặp ghi liên tục.

**Chuẩn bị:** Có cluster thử nghiệm phù hợp, quyền tạo Namespace/Pod, image `busybox:1.36` có thể pull. Các lệnh giả định context `kind-lab-k8s`: thay bằng context của **cluster lab được phép**, không chạy trên production.

### 7.1. Xác minh context và quyền trước khi tạo

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s auth can-i create pods --namespace=default
```

Lệnh `auth can-i ... --namespace=default` ở đây chỉ kiểm tra quyền tạo Pod trong namespace `default`, **không chứng minh** bạn có quyền tạo trong `ephemeral-lab`. Sau khi tạo namespace lab, kiểm tra quyền ở chính namespace đó. Nếu không có quyền, nhờ đội nền tảng cấp quyền phù hợp thay vì dùng tài khoản cluster-admin cho thí nghiệm.

```bash
kubectl --context=kind-lab-k8s create namespace ephemeral-lab
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i create pods
```

Nếu `ephemeral-lab` đã tồn tại, dừng ở bước tạo và kiểm tra chủ sở hữu/tài nguyên; không ghi đè workload người khác.

### 7.2. Lưu manifest `ephemeral-demo.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ephemeral-demo
  namespace: ephemeral-lab
  labels:
    app.kubernetes.io/name: ephemeral-demo
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 10
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "32Mi"
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "start bounded ephemeral storage lab"
          echo "written in container layer" > /tmp/layer-note.txt
          dd if=/dev/zero of=/scratch/payload.bin bs=1024 count=8192 2>/dev/null
          echo "finished writing 8Mi to emptyDir"
          n=1
          while [ "$n" -le 5 ]; do
            echo "bounded log line $n"
            n=$((n + 1))
          done
          while true; do sleep 30; done
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "64Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "128Mi"
```

**Phân tích manifest:**

- `dd` ghi chính xác **8192 khối × 1024 byte = 8.388.608 byte = 8 MiB** vào `/scratch/payload.bin`, dưới mức `emptyDir.sizeLimit: 32Mi`.
- `/scratch` nằm trên disk-backed `emptyDir` của Pod.
- `/tmp/layer-note.txt` nằm trong writable layer **nếu** image/runtime không mount volume khác tại `/tmp`.
- Các dòng `echo` ra stdout được ghi vào log container của runtime.
- Resource request 64Mi và limit 128Mi được dùng để minh họa cơ chế resource scheduling/eviction, **không phải bảo đảm đặt riêng một phân vùng đĩa 128Mi cho container**.
- Vòng `while true; sleep 30` chỉ giữ Pod chạy để quan sát, **không tiếp tục ghi thêm file hoặc log**.
- Vì không có controller quản lý, xóa Pod này sẽ **không tự tạo lại**. Muốn thử vòng đời Pod mới phải áp dụng lại manifest thủ công.

Để thực hành trên cluster có hạn mức thấp, bạn có thể giảm file xuống 1 MiB bằng `count=1024` trước khi chạy. Không tăng lên hàng GiB hoặc dùng `/dev/zero` ghi vô hạn để thử eviction.

### 7.3. Kiểm tra rồi áp dụng

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s apply -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  wait --for=condition=Ready pod/ephemeral-demo --timeout=180s
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o wide
```

`--dry-run=server` kiểm tra API/admission, nhưng **không thực thi container và không ghi 8 MiB dữ liệu**. Nếu admission từ chối `requests`/`limits` do `ResourceQuota`/`LimitRange`, hãy đọc thông báo và phối hợp với owner của cluster; đừng gỡ mọi giới hạn để vượt chính sách.

Khi container chưa thể khởi động, đọc `kubectl describe pod` để phân biệt `ErrImagePull`, `Pending` do scheduler và lỗi mount. Không kết luận lỗi disk khi chưa có container chạy.

## 8. Quan sát file, log và metadata tài nguyên

### 8.1. Đọc đúng dữ liệu từ Pod

Sau khi Pod Ready:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- ls -lh /scratch/payload.bin
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- ls -lh /tmp/layer-note.txt
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- du -sh /scratch
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  logs pod/ephemeral-demo -c writer --tail=20
```

Kỳ vọng thấy file payload 8 MiB, file nhỏ trong writable layer và một số dòng `bounded log line`. `du` cho biết mức dùng được nhìn thấy **bên trong filesystem mount**, không phải phép đo đầy đủ kubelet dùng để tính usage của mọi thành phần Pod.

Nếu ứng dụng ghi file log vào `/tmp/app.log` thay vì stdout, `kubectl logs` không tự hiển thị file đó. Có thể đọc file qua `kubectl exec` khi được phép, nhưng production nên có pipeline logging phù hợp và hạn chế truy cập dữ liệu nhạy cảm.

### 8.2. Đọc resources khai báo và trạng thái Pod

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  describe pod ephemeral-demo
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Tìm:

- `spec.containers[].resources.requests.ephemeral-storage`.
- `spec.containers[].resources.limits.ephemeral-storage`.
- `spec.volumes[].emptyDir.sizeLimit` và `medium`.
- `status.phase`, `status.reason`, `status.message`.
- Pod Events liên quan `FailedScheduling`, `Evicted`, volume mount hoặc image pull.

Với Pod một container, `resources` của container đã là nơi chính để hiểu request/limit. Với Deployment hoặc StatefulSet, phải đọc **`spec.template.spec.containers[]`** trên controller và Pod thực tế sau rollout, không sửa tay Pod được quản lý rồi hy vọng controller giữ thay đổi đó.

### 8.3. Xem node đang chạy Pod và trạng thái dung lượng

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o wide
kubectl --context=kind-lab-k8s get nodes
```

Lấy **tên node thực tế** từ cột `NODE`, rồi dùng:

```bash
kubectl --context=kind-lab-k8s describe node NODE_NAME
```

Thay `NODE_NAME` bằng tên node được trả về. Trong `describe node`, quan sát `Capacity`, `Allocatable` của `ephemeral-storage`, `Allocated resources`, Node conditions như `DiskPressure` và Events.

**Không nhầm:** `Allocatable` và tổng requests cho thấy capacity scheduling; chúng không phải phép đo đầy đủ dung lượng disk đang sử dụng thực tế. Muốn xem usage cụ thể, cần nguồn metrics về filesystem, kubelet/runtime hoặc hệ thống monitoring được đội nền tảng cho phép.

### 8.4. Vì sao `kubectl top` chưa đủ?

`kubectl top pod` và `kubectl top node` thường trình bày **CPU và memory** từ Metrics API; **không phải lệnh chuẩn để xem local ephemeral-storage usage của từng Pod**.

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab top pod ephemeral-demo
```

Nếu Metrics Server chưa cài, lệnh có thể báo thiếu metrics. Dù lệnh thành công, CPU/memory thấp **không chứng minh** Pod không ghi log/tệp tạm quá nhiều.

Các nguồn có thể sử dụng nếu tổ chức triển khai:

- Kubelet Summary API hoặc các metrics cAdvisor/kubelet phù hợp cho writable layers/logs/volumes.
- Node exporter/agent để đo filesystem available bytes, inode pressure và xu hướng tăng disk usage.
- Metrics của logging collector về lưu lượng log, drop và backlog.
- Kubernetes Events, Pod reason và Node conditions.
- Dashboard tập trung theo node, namespace, Pod UID, container và ứng dụng.

Tính sẵn có và ý nghĩa chính xác của metric có thể khác theo Kubernetes/runtime/version. Một số API node yêu cầu quyền cao: **không tăng RBAC để đọc `/stats/summary` chỉ cho mục tiêu lab đơn giản**.

## 9. Kiểm chứng dữ liệu tạm mất khi Pod được tạo lại

Thí nghiệm này không gây eviction; chỉ xóa **Pod lab do bạn sở hữu** rồi áp dụng lại cùng manifest.

### 9.1. Tạo hai marker chỉ tồn tại trong vòng đời hiện tại

Trên Pod `ephemeral-demo` đang chạy:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'echo pod-instance-A > /scratch/manual-marker'
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'echo container-instance-A > /tmp/manual-marker'
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- cat /scratch/manual-marker
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- cat /tmp/manual-marker
```

Hai marker **không được entrypoint tự tạo lại**. Ghi UID của Pod:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o jsonpath='{.metadata.uid}{"\n"}'
```

### 9.2. Xóa Pod thử nghiệm rồi tạo mới

Chỉ sau khi kiểm tra context và Pod đúng tên:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab delete pod ephemeral-demo
kubectl --context=kind-lab-k8s apply -f ephemeral-demo.yaml
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  wait --for=condition=Ready pod/ephemeral-demo --timeout=180s
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pod ephemeral-demo -o jsonpath='{.metadata.uid}{"\n"}'
```

Kết quả mong đợi: Pod mới có **UID khác**. Vì `emptyDir` chỉ tồn tại theo Pod cũ và writable layer của container cũ không được giữ, **cả hai marker** phải không còn.

Kiểm tra bằng lệnh đọc trạng thái file mà không vô tình tạo lại chúng:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  exec pod/ephemeral-demo -c writer -- \
  sh -c 'test ! -e /scratch/manual-marker && test ! -e /tmp/manual-marker'
```

Exit code `0` nghĩa là hai marker không tồn tại, đúng với thiết kế bài lab. Nếu lệnh thất bại, đọc output `ls` và volume mounts để tìm nguyên nhân; đừng kết luận từ tên Pod vì **tên được dùng lại nhưng UID đã đổi**.

`/scratch/payload.bin` **sẽ xuất hiện lại** vì entrypoint của container mới chủ động chạy `dd` tạo dữ liệu mới. Đây không phải bằng chứng volume cũ được giữ. Marker thủ công mới là kiểm tra hợp lệ về sự mất dữ liệu.

### 9.3. Dữ liệu qua container restart khác Pod replacement

Nếu kubelet restart **chỉ container** trong cùng Pod (ví dụ do tiến trình crash và `restartPolicy: Always`), `emptyDir` thường tiếp tục tồn tại, còn writable layer của instance cũ không bảo đảm còn. Nhưng bài lab này chủ động kiểm chứng **Pod replacement**, không tạo crash loop để mô phỏng restart container.

Trong production, chọn nơi lưu trữ từ yêu cầu của dữ liệu:

- Tệp tạm có thể tạo lại: writable layer hoặc disk-backed `emptyDir` với budget phù hợp.
- Dữ liệu tạm dùng chung nhiều container cùng Pod: `emptyDir`.
- Dữ liệu phải tồn tại sau Pod replacement: PVC/object storage/dịch vụ dữ liệu.
- Log phục vụ điều tra lâu dài: logging pipeline tập trung theo retention và access policy.

## 10. Giới hạn bằng ResourceQuota và LimitRange

Trong môi trường nhiều đội chia sẻ cluster, không chỉ cấu hình một Pod. Namespace có thể dùng **ResourceQuota** để giới hạn tổng requests/limits và **LimitRange** để đặt giá trị mặc định hoặc giới hạn hợp lệ cho từng container.

Các manifest dưới đây là **minh họa chính sách**; không tự áp dụng vào namespace dùng chung vì có thể khiến Pod khác bị chặn.

### 10.1. ResourceQuota cho tổng ngân sách ephemeral-storage

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: scratch-budget
  namespace: ephemeral-lab
spec:
  hard:
    requests.ephemeral-storage: "2Gi"
    limits.ephemeral-storage: "4Gi"
```

Cấu hình này yêu cầu tổng requests và limits ephemeral storage của các resource được quota tính trong namespace không vượt ngân sách được đặt. Khi namespace có quota liên quan và Pod không có requests/limits cần thiết, admission có thể từ chối tạo Pod nếu thiếu default phù hợp.

`ResourceQuota` là **chính sách phân bổ qua Kubernetes API**, không biến thành hệ thống giám sát byte dùng đĩa thực tế thay cho kubelet và node monitoring.

### 10.2. LimitRange để cung cấp mặc định

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: ephemeral-defaults
  namespace: ephemeral-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        ephemeral-storage: "64Mi"
      default:
        ephemeral-storage: "256Mi"
      min:
        ephemeral-storage: "16Mi"
      max:
        ephemeral-storage: "1Gi"
```

Các trường:

- `defaultRequest`: request mặc định cho container nếu không khai báo.
- `default`: limit mặc định cho container.
- `min`/`max`: ngưỡng cấu hình cho phép theo loại resource/đối tượng.
- Kubelet vẫn phải giám sát và xử lý mức dùng thực tế; LimitRange không phải bộ xóa file/log tự động.

**Quy tắc vận hành:** Trước khi triển khai ResourceQuota/LimitRange cho production, thử admission trên namespace test, kiểm tra tương thích của init containers, batch jobs, sidecars và tải có tính burst. Không đặt `max` quá thấp khiến một ứng dụng hợp lệ bị eviction sau mỗi lượt xử lý.

### 10.3. Kiểm tra policy và hiệu lực

Nếu môi trường thực sự đã cài các chính sách tương ứng:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab get resourcequotas
kubectl --context=kind-lab-k8s -n ephemeral-lab get limitranges
kubectl --context=kind-lab-k8s -n ephemeral-lab describe resourcequota scratch-budget
kubectl --context=kind-lab-k8s -n ephemeral-lab describe limitrange ephemeral-defaults
```

Hai lệnh `describe` cuối **chỉ có kết quả khi object đó tồn tại**; bài lab chính không yêu cầu tạo policy, nên `NotFound` ở đây không phải lỗi lab. Trong dự án thực, quản lý chính sách này cùng manifest/đội nền tảng và công cụ GitOps được chọn.

## 11. Chẩn đoán sự cố liên quan đĩa tạm

### 11.1. Từ Pod Evicted đến nguyên nhân

Khi thấy một Pod mới bị thay bởi ReplicaSet, đừng chỉ đọc Pod mới đang `Running`. Tìm Pod cũ (`UID` khác), Events/log và Node conditions trong khoảng thời gian xảy ra sự cố.

Quy trình gợi ý:

1. **Xác nhận cluster/namespace/Pod UID** và controller sở hữu: ReplicaSet, Job, StatefulSet hoặc Pod trần.
2. **Đọc `status.reason`/`message`** của Pod `Failed/Evicted` nếu object cũ còn tồn tại.
3. **Đọc Events** cho Pod và node liên quan; phân biệt vượt giới hạn Pod với `DiskPressure` của node.
4. **Đọc requests/limits** trên Pod template/Pod thực tế; kiểm tra `emptyDir.sizeLimit` và `medium`.
5. **Đo nguồn tăng dung lượng:** stdout log, file trong writable layer, `emptyDir`, image cache, log hệ thống, inode.
6. **Xem trend:** tốc độ sinh log/tệp tạm, thời gian chạy, scale-up/rollout và tác động trên các Pod đồng vị trí.
7. **Sửa ở nguồn khai báo hoặc ứng dụng**, triển khai có kiểm chứng, theo dõi trạng thái mới.
8. **Bảo vệ dữ liệu quan trọng**: nếu dữ liệu cần tồn tại sau eviction, thiết kế lại storage/commit chứ không chỉ tăng giới hạn.

Một câu lệnh đọc an toàn với namespace lab:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  describe pod ephemeral-demo
kubectl --context=kind-lab-k8s -n ephemeral-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Nếu Pod đã bị xóa, `describe pod` sẽ báo `NotFound`; cần dữ liệu metrics/log/event lưu bên ngoài vòng đời Pod để điều tra lịch sử. Không tạo lại Pod rồi coi trạng thái hiện tại là bằng chứng nguyên nhân sự cố trước đó.

### 11.2. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Pod `Evicted` với thông báo vượt local ephemeral storage | Writable layer/log/`emptyDir` vượt mức Pod/container | Tìm nguồn tăng; xóa cache trong ứng dụng hoặc chuyển dữ liệu đúng nơi; điều chỉnh limit trên cơ sở đo |
| Node `DiskPressure=True` | Nodefs/imagefs/containerfs thiếu bytes hoặc inode | Đọc node metrics/events, kiểm tra image cache, Pod logs, runtime và áp lực tổng thể |
| Pod `Pending` với `Insufficient ephemeral-storage` | Requests đã đặt vượt allocatable của node phù hợp | Đánh giá request, capacity node pool, taints/affinity và scheduling |
| `kubectl top` CPU/RAM bình thường nhưng Pod vẫn evict | Disk pressure/ephemeral limit không phải CPU/RAM | Đọc `describe pod/node`, Events và disk usage metrics |
| Log tăng mạnh sau bật debug | Stdout/stderr tạo nhiều bytes lưu tại node | Hạ mức log, sampling, giới hạn payload, kiểm tra collector và rotation |
| File tạm lớn xuất hiện trong `/tmp` | App ghi vào writable layer, không có cleanup | Giới hạn cache, đổi sang `emptyDir` có sizeLimit hoặc external storage |
| `emptyDir` mất dữ liệu khi controller tạo Pod mới | Volume chỉ tồn tại trong vòng đời Pod cũ | Dùng PVC/object store nếu dữ liệu cần tồn tại qua replacement |
| Container restart mà file trong `emptyDir` còn | Cùng Pod UID, volume vẫn được giữ | Đúng thiết kế; không nhầm với persistence của PVC |
| `emptyDir.medium: Memory` làm tăng RAM và có thể OOM | tmpfs tính vào memory budget | Giảm file, giảm concurrency hoặc chọn disk-backed volume nếu phù hợp |
| Dung lượng filesystem giảm nhưng không thấy file lớn | File bị unlink còn mở, image cache, inode hoặc accounting khác | Kiểm tra node/runtime qua đội nền tảng, không xóa tay runtime files |
| Pod bị evict dù chưa vượt limit riêng | DiskPressure do tổng sử dụng node | Phân tích node-wide filesystem, requests, Priority và workload khác |
| Pod mới `ImagePullBackOff` khi node gần đầy | Runtime không đủ chỗ hoặc lỗi registry riêng biệt | Đọc Events để xác định lỗi imagefs/disk hay auth/network |
| `kubectl logs --previous` không có dữ liệu | Log cũ đã bị rotate/xóa hoặc Pod instance cũ không tồn tại | Dùng log tập trung và retention phù hợp |
| Batch báo Complete nhưng kết quả mất sau eviction | Output chỉ ghi vào local scratch, chưa commit external | Bổ sung bước commit idempotent tới storage bền vững |

### 11.3. `Evicted` khác `OOMKilled` và `CrashLoopBackOff`

| Trạng thái | Tầng xử lý | Đặc điểm |
| --- | --- | --- |
| `OOMKilled` | Container instance bị kết thúc do vấn đề bộ nhớ | Có thể tăng `restartCount` trong **cùng Pod**, tùy restart policy |
| `Evicted` | Pod bị kết thúc bởi kubelet theo chính sách eviction | Pod cũ không được hồi sinh cùng UID; controller có thể tạo Pod khác |
| `CrashLoopBackOff` | Container đang ở trạng thái chờ retry với backoff | Là triệu chứng container crash lặp, không phải Pod phase và không riêng về disk |
| `DiskPressure` | Node condition cho áp lực filesystem | Có thể dẫn đến eviction Pod; không phải trạng thái của từng container |

Tăng memory limit không trực tiếp sửa `DiskPressure`; tăng ephemeral-storage limit không trực tiếp sửa `OOMKilled`. Cần đọc đúng `reason`, Events, container `lastState` và node conditions trước khi chọn biện pháp.

## 12. Quy trình giảm rủi ro cho ứng dụng production

### 12.1. Đặt budget dựa trên dữ liệu đo

Một kế hoạch capacity nên xác định riêng:

- **Dung lượng file tạm tối đa** trong một lần xử lý/batch.
- **Dung lượng log giữ trên node** theo mức log, tốc độ phát sinh và chính sách rotation.
- **Thời gian giữ cache** và chiến lược cleanup khi vượt watermark.
- **Số Pod chạy đồng thời** và tác động của HPA/scale-up/rolling update.
- **Node filesystem capacity** và dự trữ cho hệ điều hành, image cache, kube-system, container runtime.
- **RPO/RTO** cho dữ liệu quan trọng: nếu không được mất thì không lưu độc quyền trong local ephemeral-storage.

Ví dụ ứng dụng dùng trung bình 40Mi scratch, đỉnh 110Mi, log/overhead có thể thêm 20Mi, có thể thử request khoảng 80Mi và limit 160Mi sau khi xác minh headroom, phân bố tải và đặc tính cluster. **Đây chỉ là ví dụ tính toán**, không phải khuyến nghị mặc định cho mọi service; điều chỉnh dựa trên histogram usage/eviction thật.

### 12.2. Đưa giới hạn vào Pod template

Trong Deployment, đặt ephemeral storage resources trong:

```text
Deployment.spec.template.spec.containers[].resources.requests.ephemeral-storage
Deployment.spec.template.spec.containers[].resources.limits.ephemeral-storage
```

Khi sửa Pod template, Deployment controller tạo Pod mới theo chiến lược rollout. Kiểm tra `kubectl rollout status`, `readyReplicas`, Events, Node conditions và khả năng phục vụ qua Service. Không sửa trực tiếp Pod đang thuộc ReplicaSet rồi mong cấu hình tồn tại qua replacement.

Trong Job/CronJob, nhớ rằng `parallelism` và `concurrencyPolicy` ảnh hưởng số Pod viết file/log đồng thời. Cần dự trù storage peak theo số worker thực tế và xác nhận kết quả được commit trước khi Pod bị dọn TTL.

### 12.3. Kiểm soát logs theo vòng đời

- Dùng log level phù hợp, tránh log payload lớn hoặc secrets.
- Cấu hình rotation/retention của node với đội nền tảng, không mặc định cluster lưu log vô hạn.
- Thu gom log tới hệ thống tập trung có quy tắc backpressure, quota, masking và retention.
- Cảnh báo theo **tốc độ tăng** log và filesystem usage, không chỉ đợi dung lượng còn 0.
- Khi Pod bị evict, đảm bảo có dữ liệu Pod UID, node, container và thời điểm trong log/metrics để truy vết.

### 12.4. Sửa nguyên nhân thay vì chỉ tăng limit

Tăng ephemeral-storage limit có thể **dời thời điểm eviction**, nhưng cũng cho phép một Pod chiếm nhiều đĩa hơn trước khi bị xử lý, đẩy rủi ro lên node khác. Nếu ứng dụng có memory leak vào tệp tạm hoặc log vô hạn, cần sửa:

1. Thời gian lưu/cleanup tệp tạm.
2. Cách stream dữ liệu thay vì tải toàn bộ file vào scratch.
3. Dung lượng từng shard/worker, độ song song và checkpoint.
4. Cơ chế thu thập log, log rotation và sampling.
5. Loại volume sử dụng theo yêu cầu tồn tại dữ liệu.
6. Requests/limits và capacity node sau khi đã đo.

### 12.5. RBAC và quyền vận hành

Với người điều tra, thông thường cần `get/list/watch pods` và quyền đọc Events/Node phù hợp với phạm vi được duyệt. Ví dụ:

```bash
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i get pods
kubectl --context=kind-lab-k8s -n ephemeral-lab auth can-i list events
kubectl --context=kind-lab-k8s auth can-i get nodes
```

Không cấp `cluster-admin` chỉ để xem vì sao Pod `Evicted`. Việc đọc log/exec cũng cần quyền riêng và có thể làm lộ thông tin cấu hình hay dữ liệu nội bộ; hạn chế theo nguyên tắc tối thiểu.

## 13. Dọn dẹp bài lab an toàn

Trước khi dọn, kiểm tra namespace và đảm bảo chỉ có tài nguyên của bài thực hành:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n ephemeral-lab get pods
kubectl --context=kind-lab-k8s get namespace ephemeral-lab
```

Chỉ khi `ephemeral-lab` do bạn tạo cho bài học, không chứa tài nguyên khác và không cần giữ dữ liệu:

```bash
kubectl --context=kind-lab-k8s delete namespace ephemeral-lab
```

**Xóa namespace sẽ xóa tất cả resource namespaced bên trong.** Nếu namespace đã được dùng chung, không xóa nó; thay vào đó xác minh rồi xóa đúng Pod demo theo quy trình. Không can thiệp xóa thủ công thư mục lưu container runtime ở node để “dọn” thêm.

Tệp `ephemeral-demo.yaml` bạn lưu **trên máy local** không bị xóa khi xóa namespace. Nó không chứa credential và có thể giữ trong thư mục học tập để sử dụng lại.

## 14. Bài tập tự đánh giá

### Bài 1 — Tính request theo số replica

Một Deployment có 6 Pod, mỗi Pod request `ephemeral-storage: 150Mi` và limit `400Mi`. Tính tổng request và tổng limit danh nghĩa. Nếu HPA tăng lên 10 Pod thì những giá trị nào thay đổi? Điều gì vẫn chưa thể biết khi chỉ nhìn hai con số đó?

### Bài 2 — Log stdout/stderr cũng làm đầy node

Một worker ghi log 2 MiB/phút, có 12 Pod cùng chạy trong 3 giờ. Tính **lượng log sinh ra**; giải thích vì sao lượng log hiện đang lưu trên node có thể thấp hơn do rotation/collector. Tại sao chỉ tăng `memory.limit` không giải quyết vấn đề?

### Bài 3 — Mất file sau restart và replacement

Pod có `/scratch` là disk-backed `emptyDir`, `/tmp` không mount volume và `/data` là PVC. Dự đoán điều gì xảy ra với file ở ba đường dẫn khi (a) container restart trong cùng Pod, (b) Pod bị ReplicaSet thay bằng Pod mới. Nêu điều kiện làm PVC vẫn còn nhưng Pod mới chưa mount được.

### Bài 4 — Eviction khi chưa vượt limit

Ba Pod đều dưới `limits.ephemeral-storage` nhưng node có `DiskPressure=True` và một Pod bị evict. Nêu các nguồn dung lượng khác có thể gây pressure; bạn cần đọc Pod Events/Node conditions và các metric nào?

### Bài 5 — `emptyDir.medium: Memory`

Một ứng dụng chuyển 400Mi tệp tạm từ disk-backed `emptyDir` sang `medium: Memory` để tránh eviction vì local storage. Vì sao quyết định này có thể tạo lỗi `OOMKilled`? Hãy đề xuất lựa chọn dựa trên capacity RAM, kích thước tệp và yêu cầu persistence.

### Bài 6 — Đơn vị dễ gây nhầm

So sánh `500Mi`, `500M` và `500m` trong trường `limits.ephemeral-storage`. Vì sao một manifest có số `500m` không diễn đạt “500 megabytes”? Làm sao ngăn lỗi này trong CI/review?

### Bài 7 — Thiết kế batch và log

Một CronJob chạy 8 worker song song. Mỗi worker tải 200Mi input vào `/tmp`, tạo 300Mi output rồi upload, và ghi 50Mi log. Bạn đề xuất requests/limits, `emptyDir.sizeLimit`, cleanup/commit output và cơ chế giới hạn concurrency như thế nào để không mất kết quả khi Pod bị evict?

### Bài 8 — Chọn đường lưu kết quả

Một ứng dụng tạo file xử lý 2 GiB cần sống qua Pod replacement, đồng thời tạo cache 80Mi có thể tái tạo và log debug có giá trị điều tra 14 ngày. Chọn nơi lưu riêng cho ba nhóm dữ liệu; giải thích vì sao không dùng một `emptyDir` chung cho tất cả.

### Bài 9 — Runbook sự cố

Viết runbook 8 bước khi một node báo `DiskPressure`: cách xác định Pod/Node UID, đọc Events, xem requests/limits, phân biệt logs/emptyDir/runtime image cache, bảo vệ dữ liệu, giảm tốc độ ghi, đưa thay đổi qua manifest và kiểm chứng không tái diễn.

## 15. Ghi nhớ trọng tâm

- **Local ephemeral storage** của Pod liên quan đến writable layer, log container và `emptyDir` trên đĩa; không nhầm với PVC hay tmpfs.
- **Requests phục vụ scheduling**, **limits giúp kubelet xử lý usage quá ngưỡng**, nhưng không phải filesystem quota chính xác tức thời.
- **Log stdout/stderr vẫn chiếm disk trên node.** Rotation giúp kiểm soát dung lượng local, còn logging tập trung mới phục vụ retention và điều tra lâu dài.
- **`emptyDir` tồn tại theo Pod**, thường giữ dữ liệu qua container restart nhưng mất sau Pod replacement/eviction. `medium: Memory` tiêu thụ RAM.
- **Pod vượt giới hạn riêng và node `DiskPressure` là hai cơ chế có thể độc lập.** Đọc Events/status/Node conditions để biết nguyên nhân.
- **`kubectl top` thường chỉ có CPU/RAM**, không thay thế metrics filesystem/ephemeral storage.
- **Đặt ngân sách theo workload thực tế:** đo scratch, log, burst, concurrent Pods, image/node overhead và cơ chế cleanup.
- **Dữ liệu không được mất phải commit ra storage bền vững** trước khi kết thúc Pod; đừng chỉ tăng limit để né mọi lỗi.
- **Vận hành an toàn:** lab chỉ ghi dữ liệu nhỏ, không cố tình lấp đầy node, không sửa/xóa đường dẫn runtime thủ công và kiểm tra context trước khi xóa tài nguyên.

### Tài liệu tham khảo

- [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Volumes: emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir)
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [kubectl top](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/)
