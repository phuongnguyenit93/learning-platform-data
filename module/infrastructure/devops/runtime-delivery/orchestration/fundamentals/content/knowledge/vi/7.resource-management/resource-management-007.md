# Hiểu tác động của áp lực bộ nhớ và đĩa đến việc giữ hoặc đẩy workload khỏi nút

Một node Kubernetes có thể tiếp tục chạy kubelet và container runtime nhưng không còn đủ bộ nhớ hoặc dung lượng đĩa để duy trì tất cả workload. Khi tài nguyên xuống thấp, kubelet theo dõi các tín hiệu áp lực và có thể chủ động kết thúc Pod để bảo vệ node. Pod bị kết thúc theo cơ chế này được gọi là **node-pressure eviction**.

Muốn hiểu vì sao một workload bị giữ lại hoặc bị đẩy khỏi node, cần phân biệt áp lực tài nguyên của toàn node với giới hạn tài nguyên của một container. Container vượt memory limit có thể bị kernel OOM kill; node thiếu bộ nhớ có thể khiến kubelet evict một Pod; node thiếu dung lượng hoặc inode có thể khiến kubelet evict Pod đang dùng nhiều ephemeral storage. Đây là các cơ chế khác nhau, có dấu hiệu và cách xử lý khác nhau.

## 1. Áp lực tài nguyên trên node là gì?

Node chạy hệ điều hành, kubelet, container runtime, tiến trình hệ thống và các Pod. Tất cả cùng sử dụng CPU, memory, filesystem và các tài nguyên hữu hạn khác. Nếu một tài nguyên tiến gần mức không thể duy trì an toàn, node có thể rơi vào trạng thái pressure.

Một số điều kiện node thường gặp:

| Node condition | Ý nghĩa | Ví dụ nguyên nhân |
| --- | --- | --- |
| `MemoryPressure` | Node thiếu bộ nhớ khả dụng | Workload tăng working set, memory leak, requests/limits đặt không phù hợp |
| `DiskPressure` | Node thiếu dung lượng filesystem hoặc inode theo các tín hiệu kubelet theo dõi | Log tăng nhanh, image và writable layer chiếm chỗ, `emptyDir` ghi nhiều dữ liệu |
| `PIDPressure` | Node gần chạm giới hạn số tiến trình | Ứng dụng tạo quá nhiều process hoặc thread |

Bài này tập trung vào `MemoryPressure` và `DiskPressure`, vì chúng thường ảnh hưởng trực tiếp đến khả năng duy trì Pod và dữ liệu tạm trên node.

### 1.1. Áp lực node khác với container chạm limit

Resource limit áp dụng cho container hoặc nhóm container theo cơ chế của kernel/runtime. Node pressure phản ánh tình trạng tài nguyên tổng thể của node. Ví dụ:

- Một container có memory limit 512 MiB có thể bị OOM kill khi vượt giới hạn, dù node vẫn còn nhiều bộ nhớ.
- Một node có thể thiếu bộ nhớ do nhiều Pod cùng tăng usage, tiến trình hệ thống hoặc cache của kernel. Kubelet có thể evict một Pod để giảm áp lực toàn node.
- Một container có thể ghi đầy phần ephemeral storage được phép dùng, hoặc toàn bộ filesystem của node có thể cạn dung lượng/inode. Hai tình huống này cần được kiểm tra ở các phạm vi khác nhau.

Do đó, `OOMKilled`, `Evicted`, `MemoryPressure` và `DiskPressure` không phải các tên gọi thay thế cho nhau.

## 2. Kubelet theo dõi tín hiệu áp lực

Kubelet trên mỗi node quan sát các tín hiệu tài nguyên và so sánh với ngưỡng eviction được cấu hình. Khi tín hiệu vượt ngưỡng, eviction manager có thể yêu cầu giải phóng tài nguyên bằng cách kết thúc Pod.

### 2.1. Tín hiệu bộ nhớ

Tín hiệu phổ biến là `memory.available`, phản ánh lượng bộ nhớ khả dụng theo cách kubelet tính toán trên node. Nó không đơn giản là tổng RAM trừ phần memory usage hiển thị từ một lệnh bất kỳ; cách tính còn xét các vùng bộ nhớ và thông tin hệ điều hành mà kubelet sử dụng.

Khi bộ nhớ khả dụng giảm dưới ngưỡng, kubelet có thể đặt condition `MemoryPressure` và bắt đầu quá trình eviction. Mục tiêu là giải phóng bộ nhớ trước khi node rơi vào tình trạng không thể vận hành hoặc kernel phải OOM kill các tiến trình quan trọng.

### 2.2. Tín hiệu filesystem và inode

Kubelet có thể theo dõi các tín hiệu như:

| Tín hiệu | Phạm vi quan sát |
| --- | --- |
| `nodefs.available` | Dung lượng còn trống trên filesystem chính của node |
| `nodefs.inodesFree` | Số inode còn trống trên filesystem chính |
| `imagefs.available` | Dung lượng còn trống trên filesystem chứa image/container data nếu node dùng filesystem riêng cho image |
| `imagefs.inodesFree` | Inode còn trống trên filesystem chứa image |
| `containerfs.available` | Dung lượng còn trống trên filesystem container nếu cấu hình/runtime hỗ trợ tách riêng |
| `containerfs.inodesFree` | Inode còn trống trên filesystem container nếu được hỗ trợ |

Tên và khả năng sử dụng một số tín hiệu phụ thuộc cấu hình filesystem, runtime và phiên bản Kubernetes. Không phải cluster nào cũng có các filesystem `imagefs` hoặc `containerfs` tách biệt. Cần xác định layout thực tế của node trước khi diễn giải metrics.

Dung lượng và inode là hai giới hạn khác nhau. Node có thể còn nhiều gigabyte nhưng hết inode vì tạo ra hàng triệu tệp nhỏ. Khi đó, thao tác tạo tệp mới có thể thất bại dù `df -h` vẫn cho thấy dung lượng còn trống; cần xem thêm `df -i`.

### 2.3. Ngưỡng hard và soft eviction

Kubelet hỗ trợ cấu hình ngưỡng eviction theo tín hiệu:

- **Hard eviction threshold:** khi tín hiệu chạm ngưỡng, kubelet có thể bắt đầu eviction ngay, không chờ thời gian grace period.
- **Soft eviction threshold:** khi tín hiệu xuống dưới ngưỡng, kubelet chờ hết khoảng grace period được cấu hình trước khi thực hiện eviction, nếu điều kiện vẫn còn.

Các tham số thường gặp gồm `evictionHard`, `evictionSoft`, `evictionSoftGracePeriod` và `evictionMinimumReclaim`. `evictionMinimumReclaim` đặt lượng tài nguyên tối thiểu kubelet cố gắng thu hồi sau khi vượt ngưỡng, giúp tránh việc chỉ giải phóng một lượng rất nhỏ rồi lập tức quay lại trạng thái pressure.

Các ngưỡng cần được điều chỉnh theo dung lượng node, hệ điều hành, workload và tốc độ tăng log/cache. Đặt ngưỡng quá sát mức cạn có thể khiến node không đủ thời gian phản ứng; đặt quá cao có thể evict Pod sớm và làm giảm hiệu quả sử dụng tài nguyên.

## 3. Node-pressure eviction diễn ra như thế nào?

Khi kubelet phát hiện tín hiệu vượt ngưỡng eviction, nó xác định Pod có thể kết thúc để giải phóng tài nguyên. Việc lựa chọn Pod dựa trên nhiều tiêu chí, trong đó thường xét:

1. Pod có đang sử dụng tài nguyên vượt quá requests tương ứng hay không.
2. Priority của Pod.
3. Mức sử dụng tài nguyên so với requests.

Với áp lực memory, Pod sử dụng nhiều memory vượt request có xu hướng dễ bị chọn hơn Pod đang dùng trong phạm vi request. Priority cũng ảnh hưởng thứ tự lựa chọn. Với áp lực ephemeral storage, mức sử dụng local ephemeral storage và request tương ứng là thông tin quan trọng.

QoS class giúp hiểu mức bảo đảm tài nguyên và có thể cho biết Pod nào dễ bị ảnh hưởng, nhưng không nên chỉ nhìn nhãn QoS để dự đoán chắc chắn thứ tự eviction. Kubelet đánh giá usage, requests, priority và các điều kiện thực tế.

### 3.1. Điều gì xảy ra với Pod bị evict?

Khi kubelet evict Pod do node pressure, Pod bị kết thúc và thường có trạng thái `Failed`, reason `Evicted` cùng message giải thích áp lực tài nguyên. Kubelet cố gắng dừng workload theo quy trình kết thúc Pod, trong giới hạn thời gian và tình trạng node.

Nếu Pod thuộc Deployment, ReplicaSet, StatefulSet hoặc controller khác, controller có thể tạo Pod thay thế. Pod mới được scheduler lập lịch theo trạng thái cluster hiện tại. Nếu node vẫn còn pressure hoặc cluster không có node phù hợp, Pod thay thế có thể tiếp tục `Pending`.

Eviction không đồng nghĩa với việc Pod được chuyển nguyên trạng sang node khác. Thông thường Pod cũ kết thúc; controller tạo Pod mới có UID mới; scheduler quyết định node cho Pod mới.

### 3.2. PDB không ngăn node-pressure eviction

PodDisruptionBudget (PDB) giới hạn một số gián đoạn tự nguyện, chẳng hạn eviction qua API trong quá trình drain node. Node-pressure eviction là gián đoạn không tự nguyện do kubelet thực hiện để bảo vệ node. PDB không bảo đảm giữ Pod trước node-pressure eviction.

Vì vậy, không thể dùng PDB thay cho requests/limits phù hợp, dự phòng năng lực node, phân bố replica qua failure domain hoặc thiết kế ứng dụng chịu lỗi.

## 4. MemoryPressure và tác động đến workload

### 4.1. Request, limit và usage của memory

Memory request là lượng bộ nhớ Pod yêu cầu để scheduler tính khả năng đặt Pod lên node. Memory limit đặt giới hạn sử dụng cho container theo cơ chế cgroup. Memory usage là lượng bộ nhớ workload thực tế đang sử dụng.

| Thuộc tính | Vai trò | Điều không thể suy ra |
| --- | --- | --- |
| `requests.memory` | Dùng khi scheduler tính tài nguyên và kubelet xét usage so với request trong eviction | Không phải mức trần mà tiến trình không thể vượt |
| `limits.memory` | Giới hạn bộ nhớ container theo cgroup | Không phải cam kết rằng node luôn có đủ RAM cho mọi container |
| Memory usage | Cho biết workload đang dùng bao nhiêu tại thời điểm đo | Một mẫu đo đơn lẻ không thể dự báo đầy đủ đỉnh tải hoặc memory leak |

Nếu memory usage tăng vượt limit, container có thể bị OOM kill. Nếu nhiều Pod cùng tiêu thụ bộ nhớ khiến node thiếu `memory.available`, kubelet có thể evict Pod theo cơ chế node pressure. Cần xác định tình huống nào xảy ra trước khi thay đổi limit.

### 4.2. OOMKilled và Evicted

| Dấu hiệu | Cơ chế | Phạm vi ảnh hưởng |
| --- | --- | --- |
| Container `reason: OOMKilled`, thường exit code 137 | Kernel OOM killer kết thúc tiến trình/container, thường do vượt memory cgroup limit hoặc áp lực OOM | Container bị ảnh hưởng; kubelet có thể restart theo `restartPolicy` |
| Pod `reason: Evicted`, message đề cập memory pressure | Kubelet chủ động evict Pod do node thiếu bộ nhớ | Pod kết thúc; controller có thể tạo Pod thay thế trên node khác |
| Node condition `MemoryPressure=True` | Kubelet báo node đang chịu áp lực bộ nhớ | Scheduler và các thành phần điều khiển có thể hạn chế Pod mới được đặt lên node |

Không phải mọi `OOMKilled` đều chứng minh node có `MemoryPressure`; container có thể chạm limit trong khi node vẫn còn RAM. Ngược lại, Pod có thể bị evict do `MemoryPressure` dù container chưa chạm memory limit riêng.

### 4.3. QoS class và khả năng bị evict

Kubernetes phân loại Pod thành ba QoS class dựa trên cấu hình CPU và memory requests/limits:

- **Guaranteed:** mọi container trong Pod đều khai báo CPU và memory requests cùng limits, và giá trị request bằng limit cho từng tài nguyên.
- **Burstable:** Pod có ít nhất một request hoặc limit, nhưng không đáp ứng đầy đủ điều kiện Guaranteed.
- **BestEffort:** không container nào trong Pod khai báo CPU hoặc memory request/limit.

Trong điều kiện memory pressure, BestEffort thường dễ bị ảnh hưởng trước vì không có requests làm mốc bảo đảm. Burstable sử dụng memory vượt request cũng có thể bị ưu tiên evict. Guaranteed có xu hướng được bảo vệ tốt hơn nếu sử dụng trong phạm vi cấu hình, nhưng không phải là bất khả xâm phạm; node vẫn có thể gặp áp lực nghiêm trọng hoặc hệ thống có thể phải xử lý OOM.

Ví dụ minh họa cấu hình requests và limits:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

Pod có cấu hình trên thường thuộc QoS class Burstable. Request memory 256 MiB được dùng làm mốc lập lịch và so sánh usage; limit 512 MiB giới hạn container. Nếu ứng dụng thường dùng 400 MiB, request có thể chưa phản ánh đúng nhu cầu thường xuyên và khiến Pod dễ bị xem là sử dụng vượt request khi node chịu áp lực.

### 4.4. CPU throttling khác với memory pressure

CPU limit thường được thực thi bằng cơ chế quota/throttling. Khi container muốn dùng CPU vượt quota trong khoảng thời gian cấu hình, tiến trình bị hạn chế thời gian chạy; container không bị OOM kill chỉ vì chạm CPU limit.

CPU usage cao có thể làm ứng dụng chậm, tăng latency và gián tiếp kéo dài thời gian xử lý request. Tuy nhiên, CPU pressure không phải cùng cơ chế với memory eviction. Cần xem CPU throttling metrics và latency thay vì suy luận rằng CPU limit đã làm Pod bị `Evicted` do memory.

## 5. DiskPressure và local ephemeral storage

### 5.1. Những dữ liệu nào tiêu thụ ephemeral storage?

Local ephemeral storage là lưu trữ tạm thời gắn với node và vòng đời workload. Các nguồn tiêu thụ thường gặp gồm:

- Lớp filesystem ghi được của container (writable layer).
- Log container được ghi ra stdout/stderr và lưu trên node.
- Dữ liệu trong `emptyDir` sử dụng filesystem của node.
- Tệp tạm, cache hoặc file trung gian do ứng dụng tạo trên filesystem cục bộ.

Các nguồn này có thể tăng nhanh dù database chính nằm trên PersistentVolume hoặc dịch vụ bên ngoài. Khi node filesystem gần đầy, kubelet có thể evict Pod để giải phóng dung lượng.

`emptyDir` có thể dùng bộ nhớ (`medium: Memory`), khi đó dữ liệu được hỗ trợ bởi tmpfs và tiêu thụ memory thay vì local disk. Một `emptyDir` trên filesystem mặc định thường tiêu thụ local ephemeral storage của node. Cần phân biệt hai cấu hình này khi điều tra pressure.

### 5.2. Request và limit của ephemeral storage

Container có thể khai báo `ephemeral-storage` trong requests và limits. Request giúp scheduler tính tài nguyên local ephemeral storage khi lập lịch. Limit đặt giới hạn sử dụng local ephemeral storage mà kubelet theo dõi và thực thi theo cấu hình/khả năng filesystem.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "1Gi"
  limits:
    cpu: "1"
    memory: "512Mi"
    ephemeral-storage: "4Gi"
```

Đây là ví dụ cho một container. Nếu Pod có nhiều container và `emptyDir`, cần tính tổng nhu cầu local storage của toàn Pod. Một Pod không khai báo ephemeral-storage request có thể vẫn ghi dữ liệu tạm, nhưng scheduler không có mức request tương ứng để tính đầy đủ nhu cầu này.

Khi container hoặc Pod vượt giới hạn ephemeral storage, kubelet có thể evict Pod. Ngay cả khi từng Pod chưa vượt limit, node vẫn có thể gặp DiskPressure do tổng log, image, writable layer, `emptyDir` và dữ liệu hệ thống tăng cao.

### 5.3. Dung lượng filesystem và inode

DiskPressure có thể phát sinh do:

- `nodefs.available` thấp: filesystem chính gần đầy.
- `imagefs.available` thấp: filesystem chứa image/container data gần đầy.
- `containerfs.available` thấp: filesystem container riêng gần đầy nếu có.
- `*.inodesFree` thấp: hết inode dù dung lượng byte còn lại có thể vẫn đáng kể.

Việc xác định filesystem nào đầy giúp tìm đúng nguồn dữ liệu. Ví dụ, xóa image không sử dụng có thể giúp giải phóng image filesystem; giảm log hoặc dọn tệp tạm có thể giúp node filesystem. Không nên xóa thủ công thư mục dữ liệu của container runtime khi chưa hiểu trạng thái và quy trình quản lý của runtime.

### 5.4. PersistentVolume không phải lúc nào cũng giải quyết DiskPressure

PersistentVolume tách dữ liệu cần giữ lâu dài khỏi lớp ghi tạm của container, nhưng không tự động bảo vệ node khỏi mọi dạng DiskPressure. Pod vẫn có thể ghi log, cache hoặc file tạm trên node. Một số backend local storage còn phụ thuộc trực tiếp vào filesystem của node.

Khi ứng dụng cần dữ liệu bền vững, hãy dùng volume hoặc dịch vụ lưu trữ phù hợp; đồng thời giới hạn và giám sát log, `emptyDir`, writable layer cùng filesystem node. Backup vẫn cần được thiết kế riêng vì volume bền vững không đồng nghĩa với có bản sao lưu.

## 6. Node condition, taint và khả năng nhận Pod mới

Khi kubelet phát hiện node pressure, node condition tương ứng có thể chuyển thành `True`. Kubernetes cũng có thể thêm taint để scheduler tránh đặt Pod mới lên node đang chịu áp lực:

| Condition | Taint thường gặp | Effect |
| --- | --- | --- |
| `MemoryPressure` | `node.kubernetes.io/memory-pressure` | `NoSchedule` |
| `DiskPressure` | `node.kubernetes.io/disk-pressure` | `NoSchedule` |
| `PIDPressure` | `node.kubernetes.io/pid-pressure` | `NoSchedule` |

Taint `NoSchedule` ngăn Pod mới không có toleration phù hợp được lập lịch lên node. Nó không tự evict tất cả Pod đang chạy. Kubelet eviction manager vẫn có thể chọn Pod đang chạy để giải phóng tài nguyên. Pod có toleration tương ứng có thể được scheduler xem xét, nhưng toleration không bảo đảm node có đủ tài nguyên hoặc workload sẽ chạy an toàn trên node pressure.

Đối với memory pressure, Kubernetes có một số hành vi xử lý riêng cho Pod hệ thống hoặc Pod có cấu hình đặc biệt. Không nên thêm toleration cho pressure taint một cách rộng rãi để ép mọi workload vào node đang thiếu tài nguyên; cần xác định rõ lý do và khả năng chịu lỗi.

## 7. Điều gì quyết định Pod được giữ hay bị evict?

Kubelet đánh giá mức sử dụng tài nguyên, requests và priority để lựa chọn Pod. Một số nguyên tắc thiết kế giúp giảm khả năng workload quan trọng bị evict:

1. Khai báo requests sát với mức sử dụng bình thường và có xét đỉnh tải hợp lý.
2. Đặt limits dựa trên khả năng ứng dụng xử lý khi bị giới hạn; tránh đặt memory limit thấp hơn nhu cầu hợp lệ của workload.
3. Dùng PriorityClass để phân biệt mức quan trọng của workload, đồng thời hiểu rằng priority không thể tạo thêm tài nguyên cho node.
4. Phân bố replica qua nhiều node hoặc zone bằng affinity/topology spread để tránh phụ thuộc vào một node.
5. Giữ đủ headroom trên node cho tiến trình hệ thống, kubelet, runtime và biến động tải.
6. Kiểm soát log, cache, `emptyDir` và dữ liệu tạm để tránh filesystem đầy.
7. Dùng PDB cho các gián đoạn tự nguyện và thiết kế ứng dụng chịu được cả gián đoạn không tự nguyện.

Priority có thể ảnh hưởng thứ tự eviction, nhưng không phải bảo đảm tuyệt đối. Nếu node thiếu tài nguyên nghiêm trọng, workload có priority cao vẫn có thể bị ảnh hưởng hoặc node có thể rơi vào trạng thái không ổn định.

## 8. Ví dụ cấu hình và phân tích

Giả sử một node có 8 GiB memory allocatable và bốn Pod dưới đây đang dùng tổng cộng khoảng 7,5 GiB, khiến bộ nhớ khả dụng tiến gần ngưỡng eviction:

| Pod | QoS minh họa | Memory request | Memory usage | Priority |
| --- | --- | ---: | ---: | ---: |
| `api-a` | Burstable | 1 GiB | 1.2 GiB | 100 |
| `worker-b` | Burstable | 1 GiB | 3 GiB | 50 |
| `batch-c` | BestEffort | Không có | 1.5 GiB | 0 |
| `system-d` | Guaranteed | 2 GiB | 1.8 GiB | 1000 |

Nếu node bắt đầu thiếu memory, `batch-c` là workload không có request; `worker-b` đang dùng nhiều hơn request đáng kể. Đây là các dấu hiệu khiến chúng có thể bị xem xét trước tùy theo thứ tự ưu tiên eviction và điều kiện cụ thể. `system-d` có priority cao và usage dưới request, nên thường được bảo vệ tốt hơn trong ví dụ này. Tuy nhiên, đây chỉ là minh họa cách đọc các tiêu chí; không thể dự đoán chính xác Pod bị evict chỉ bằng bảng vì còn phụ thuộc tín hiệu, ranking và trạng thái toàn node.

Nếu `worker-b` bị evict, Pod cũ kết thúc với reason `Evicted`. Nếu nó thuộc Deployment, controller tạo Pod thay thế. Pod mới cần được scheduler đặt lên node có đủ requests và không bị pressure taint cản trở. Nếu mọi node đều thiếu memory, Pod mới có thể tiếp tục `Pending`.

## 9. Chẩn đoán MemoryPressure

Bắt đầu bằng cách xác định condition và mức tài nguyên của node:

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top node <node-name>
kubectl top pods -A --sort-by=memory
```

Sau đó kiểm tra Pod bị ảnh hưởng:

```bash
kubectl get pods -A -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl logs <pod-name> -n <namespace> --previous
kubectl get events -A --sort-by=.lastTimestamp
```

Hãy phân biệt:

- `reason: OOMKilled`: xem memory limit, usage, log và metrics của container.
- `reason: Evicted` kèm message memory pressure: xem node condition, eviction event, requests và priority.
- Pod mới `Pending`: xem event `FailedScheduling`, requests và node allocatable trên các node còn lại.
- `MemoryPressure=True` nhưng Pod chưa bị evict: kubelet có thể đang trong ngưỡng hoặc chưa chọn được Pod phù hợp; kiểm tra thời điểm và cấu hình eviction.

`kubectl top` cần Metrics Server hoặc nguồn metrics tương thích. Dữ liệu metrics có thể có độ trễ và không thay thế thông tin kernel/cgroup khi điều tra OOM sâu.

## 10. Chẩn đoán DiskPressure

Kiểm tra condition và event trước:

```bash
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n <namespace>
```

Trên node, người có quyền truy cập hệ điều hành có thể dùng các lệnh sau để xác định filesystem và inode:

```bash
df -h
df -i
du -xhd1 /var 2>/dev/null
du -xhd1 /var/log 2>/dev/null
```

Các đường dẫn cụ thể của container runtime và kubelet thay đổi theo bản phân phối và cấu hình. Dùng `df -h` và `df -i` để xác định mount point trước khi truy tìm thư mục lớn. Tránh xóa trực tiếp dữ liệu runtime đang được sử dụng.

Kiểm tra các nguồn tiêu thụ:

- Log container tăng bất thường hoặc không có log rotation.
- `emptyDir` chứa tệp tạm không được dọn.
- Writable layer phình to do ứng dụng ghi file vào container filesystem.
- Image cũ hoặc không còn dùng chiếm image filesystem.
- Tệp nhỏ tạo liên tục làm cạn inode.
- Pod thiếu ephemeral-storage request/limit nên mức dùng không được dự trù và giới hạn phù hợp.

Sau khi xác định nguồn, giải phóng tài nguyên theo cơ chế được hỗ trợ của runtime hoặc hệ thống log; sửa ứng dụng để giới hạn dung lượng, dọn dữ liệu tạm và cấu hình retention. Nếu Pod bị evict, xác nhận controller tạo Pod thay thế và node mới có đủ dung lượng trước khi kết luận sự cố đã hết.

## 11. Các biện pháp giảm nguy cơ eviction

### 11.1. Dự trù requests và limits

Đo mức sử dụng qua nhiều chu kỳ tải, bao gồm đỉnh tải và tác vụ định kỳ. Đặt requests đủ sát với nhu cầu để scheduler phân bổ hợp lý; đặt limits để kiểm soát mức tiêu thụ và bảo vệ node. Không sao chép một bộ giá trị requests/limits cho mọi workload nếu đặc tính bộ nhớ và I/O khác nhau.

### 11.2. Dành headroom cho hệ thống

Node cần tài nguyên cho OS, kubelet, container runtime, daemon và hoạt động nền. Cấu hình `systemReserved` và `kubeReserved` có thể dành phần tài nguyên cho hệ thống theo cách quản trị cluster. Nếu tính toàn bộ capacity là tài nguyên cho Pod, node có thể bị áp lực ngay cả khi tổng requests có vẻ vừa đủ.

### 11.3. Quản lý log và dữ liệu tạm

Đặt chính sách log rotation/retention, giới hạn kích thước `emptyDir` khi phù hợp và dọn file tạm sau khi hoàn tất tác vụ. Theo dõi cả dung lượng byte lẫn inode. Tránh dùng filesystem ghi tạm của container để lưu dữ liệu nghiệp vụ cần giữ lâu dài.

### 11.4. Phân bố workload và dự phòng

Dùng topology spread hoặc anti-affinity để tránh tập trung mọi replica vào một node hay một zone. Giữ đủ năng lực ở các node còn lại để workload có thể được lập lịch sau eviction hoặc node failure. Việc thêm replica không giải quyết được thiếu tài nguyên nếu cluster không có capacity.

### 11.5. Đặt priority và PDB đúng mục đích

PriorityClass thể hiện tầm quan trọng tương đối của Pod trong một số quyết định lập lịch và eviction. Không nên gán priority cao cho mọi workload vì sẽ làm mất ý nghĩa phân cấp. PDB giúp bảo vệ số Pod sẵn sàng trước một số gián đoạn tự nguyện; nó không chặn node-pressure eviction.

## 12. Bài thực hành

### Bài 1: Phân biệt OOMKilled và Evicted

Đọc hai mô tả tình huống trong môi trường lab: một container bị OOMKilled sau khi vượt memory limit; một Pod bị kubelet evict do node MemoryPressure. Ghi lại trường `reason`, `exitCode`, Pod phase, node condition và event trong mỗi trường hợp.

Trả lời: Cơ chế nào kết thúc tiến trình? Cơ chế nào kết thúc cả Pod? Khi nào controller tạo workload thay thế?

### Bài 2: Quan sát DiskPressure và ephemeral storage

Trong node thử nghiệm có thể khôi phục, tạo workload ghi dữ liệu tạm vào `emptyDir` với giới hạn phù hợp. Theo dõi mức sử dụng ephemeral storage, event và node condition. Dừng bài thực hành trước khi làm cạn filesystem của node.

Trả lời: Dữ liệu nằm trên filesystem nào? Điều gì xảy ra khi Pod bị evict? Làm thế nào giới hạn hoặc dọn dữ liệu tạm?

### Bài 3: So sánh requests và usage

Chạy các Pod có requests khác nhau trong namespace lab. Quan sát tổng requests được phân bổ trên node và usage qua metrics. Thay đổi requests trong Pod template rồi theo dõi Pod mới được scheduler đặt ở đâu.

Trả lời: Vì sao node có usage thấp vẫn có thể không nhận thêm Pod do thiếu allocatable requests?

### Bài 4: Đọc dấu hiệu node pressure

Thu thập `kubectl describe node`, `kubectl describe pod`, events và metrics. Xác định dấu hiệu nào thuộc node condition, dấu hiệu nào thuộc container state và dấu hiệu nào thuộc Pod phase.

## 13. Checklist vận hành

- [ ] Tôi đã xác định áp lực nằm ở memory, filesystem capacity hay inode chưa?
- [ ] Node condition có `MemoryPressure` hoặc `DiskPressure` không?
- [ ] Pod bị OOMKilled hay bị kubelet evict với reason `Evicted`?
- [ ] Requests, limits, usage và PriorityClass của Pod có phù hợp không?
- [ ] QoS class được xác định đúng từ CPU/memory requests và limits chưa?
- [ ] Ephemeral storage của writable layer, log và `emptyDir` có được dự trù không?
- [ ] Node có filesystem image/container tách riêng không; mount point nào đang đầy?
- [ ] Inode có cạn dù dung lượng byte còn trống không?
- [ ] Controller có tạo Pod thay thế và scheduler có node đủ capacity để đặt Pod mới không?
- [ ] PDB có đang bị hiểu nhầm là cơ chế bảo vệ khỏi node-pressure eviction không?
- [ ] Log rotation, cleanup, backup và retention đã được kiểm tra chưa?

Người học nắm vững chủ đề khi có thể phân biệt OOM do memory limit với node-pressure eviction, giải thích vì sao kubelet giữ hoặc evict Pod dựa trên usage, requests và priority, và truy tìm được nguồn gây DiskPressure từ log, image, writable layer, `emptyDir` hoặc inode. Những kỹ năng này giúp thiết kế requests/limits, phân bố workload và duy trì cluster ổn định khi tài nguyên bị giới hạn.
