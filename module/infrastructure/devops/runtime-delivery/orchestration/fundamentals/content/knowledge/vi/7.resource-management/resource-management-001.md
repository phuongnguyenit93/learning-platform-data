# Phân biệt năng lực vật lý, tài nguyên khả dụng và phần dành cho hệ thống

Một node Kubernetes có thể sở hữu nhiều CPU, bộ nhớ và dung lượng lưu trữ, nhưng không phải toàn bộ số tài nguyên đó đều nên được cấp cho workload. Hệ điều hành cần bộ nhớ và CPU để duy trì tiến trình nền; kubelet, container runtime và các thành phần mạng cũng cần tài nguyên để quản lý Pod. Ngoài ra, node cần một khoảng dự phòng để xử lý áp lực tài nguyên trước khi cạn kiệt hoàn toàn.

Kubernetes biểu diễn sự khác biệt này qua hai nhóm thông tin trên Node: **Capacity** mô tả tổng tài nguyên node báo cáo, còn **Allocatable** mô tả phần tài nguyên được dành cho Pod. Các phần dành cho hệ điều hành, tiến trình Kubernetes và ngưỡng an toàn khi eviction làm giảm ngân sách có thể cấp cho workload. Hiểu đúng các con số này giúp người vận hành giải thích vì sao node vẫn còn tài nguyên vật lý nhưng scheduler không thể đặt thêm Pod.

Trong module **DevOps Orchestration Fundamentals**, người học cần biết cluster phân bổ workload theo trạng thái mong muốn và scheduling, đồng thời quản lý tài nguyên để duy trì độ ổn định. Bài học này tập trung vào năng lực của node, ngân sách allocatable, tài nguyên dành riêng cho hệ thống và cách các con số đó ảnh hưởng đến quyết định lập lịch.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tài nguyên phần cứng hoặc máy ảo với `Capacity` và `Allocatable` mà Kubernetes báo cáo.
- Giải thích vai trò của `kubeReserved`, `systemReserved` và eviction thresholds.
- Tính ngân sách tài nguyên sơ bộ dành cho Pod từ số liệu của một node.
- Phân biệt allocatable, phần request còn có thể lập lịch và mức sử dụng thực tế.
- Kiểm tra thông tin tài nguyên node và nhận diện cấu hình reservation chưa phù hợp.

## 1. Ba góc nhìn về tài nguyên của một node

Khi xem một node, cần tách ba câu hỏi: máy có năng lực gì, Kubernetes dành bao nhiêu cho Pod, và phần nào phải được giữ lại cho hoạt động của node.

### Năng lực phần cứng hoặc máy ảo

Đây là tài nguyên nền tảng mà môi trường chạy cung cấp cho node, chẳng hạn:

- CPU: số lõi hoặc CPU logic mà hệ điều hành nhìn thấy.
- Memory: dung lượng RAM được cấp cho máy.
- Local ephemeral storage: dung lượng lưu trữ cục bộ dùng cho image, writable layer, log và dữ liệu tạm.
- Thiết bị hoặc tài nguyên mở rộng: GPU, FPGA hoặc thiết bị do device plugin công bố.
- Giới hạn vận hành khác: số Pod tối đa, băng thông mạng hoặc đặc tính lưu trữ.

Nếu node là máy ảo trên cloud, năng lực được xét là tài nguyên mà máy ảo được cấp và hệ điều hành nhìn thấy, không nhất thiết là toàn bộ tài nguyên của máy chủ vật lý bên dưới. Hypervisor hoặc nền tảng cloud có thể đã phân chia tài nguyên cho nhiều máy ảo.

### Capacity: tổng tài nguyên node báo cáo cho Kubernetes

`Node.status.capacity` là tập tài nguyên mà node báo cáo với control plane. Các mục thường gặp gồm `cpu`, `memory`, `ephemeral-storage` và `pods`. Tài nguyên mở rộng như `nvidia.com/gpu` có thể xuất hiện khi device plugin đăng ký thiết bị.

Capacity là góc nhìn của Kubernetes về năng lực node, được kubelet và các thành phần tích hợp cung cấp. Nó thường tương ứng với tài nguyên mà hệ điều hành hoặc máy ảo nhìn thấy, nhưng không nên mặc định rằng Capacity luôn bằng thông số quảng cáo của máy chủ vật lý. Capacity cũng không nói rằng toàn bộ tài nguyên đó có thể dành cho Pod.

### Allocatable: ngân sách tài nguyên có thể cấp cho Pod

`Node.status.allocatable` cho biết lượng tài nguyên được xem là khả dụng để cấp cho workload dạng Pod trên node. Scheduler sử dụng Allocatable làm cơ sở kiểm tra khả năng nhận thêm Pod, kết hợp với tổng resource requests của những Pod đã được phân công.

Allocatable thường thấp hơn Capacity vì node cần giữ lại tài nguyên cho hệ điều hành, các tiến trình Kubernetes và ngưỡng an toàn. Nếu không cấu hình reservation hoặc eviction threshold, một số tài nguyên có thể được báo cáo với Allocatable gần bằng Capacity; điều này không có nghĩa hệ điều hành và kubelet không sử dụng tài nguyên.

## 2. Phần tài nguyên cần dành riêng cho node

Kubernetes phân biệt các nhóm tài nguyên dành riêng để người vận hành có thể lập kế hoạch dung lượng rõ ràng.

### kubeReserved: dành cho tiến trình của Kubernetes

`kubeReserved` là lượng tài nguyên dự kiến dành cho các tiến trình nền phục vụ hoạt động Kubernetes trên node. Tùy kiến trúc và cách cài đặt, nhóm này có thể gồm:

- kubelet.
- Container runtime như containerd hoặc CRI-O.
- Các daemon hoặc agent nền tảng được xem là một phần của hạ tầng Kubernetes.

Nếu kube-proxy hoặc một agent mạng được triển khai dưới dạng DaemonSet, nó là Pod và requests của nó được tính trong ngân sách workload. Chỉ tính thành phần đó vào kubeReserved khi nó thực sự chạy như daemon nền ngoài Pod scheduling thông thường.

Những tiến trình này cần CPU và bộ nhớ để theo dõi Pod, quản lý container, cập nhật trạng thái, xử lý mạng và thực hiện các tác vụ quản trị. Nếu không dành ngân sách phù hợp, workload có thể chiếm phần lớn tài nguyên và khiến kubelet hoặc runtime hoạt động chậm, từ đó ảnh hưởng đến toàn node.

### systemReserved: dành cho hệ điều hành và tiến trình hệ thống

`systemReserved` là lượng tài nguyên dành cho các tiến trình của hệ điều hành và dịch vụ nền không thuộc nhóm Kubernetes. Ví dụ:

- Kernel và các tiến trình hệ thống.
- Dịch vụ đăng nhập, SSH, quản lý thiết bị và logging của hệ điều hành.
- Agent giám sát, bảo mật hoặc quản lý máy do tổ chức cài đặt.

Phần reservation này giúp node còn đủ tài nguyên để xử lý kết nối quản trị, ghi log, giám sát và các hoạt động hệ thống khi workload tăng tải.

### Eviction threshold: khoảng an toàn trước khi node cạn tài nguyên

Ngay cả khi đã dành tài nguyên cho tiến trình hệ thống, node vẫn cần một khoảng dự phòng. **Eviction threshold** là ngưỡng mà kubelet dùng để nhận biết áp lực tài nguyên và bắt đầu thu hồi Pod theo chính sách eviction.

Ví dụ, nếu `memory.available` giảm xuống dưới một ngưỡng đã cấu hình, kubelet có thể đặt node vào trạng thái `MemoryPressure` và evict một số Pod để bảo vệ node. Với lưu trữ cục bộ, các ngưỡng như `nodefs.available` hoặc `imagefs.available` có thể kích hoạt xử lý áp lực dung lượng.

Eviction threshold là khoảng an toàn để hệ thống phản ứng trước khi node mất khả năng hoạt động. Nó không phải là một tiến trình hay daemon tiêu thụ tài nguyên như kubeReserved và systemReserved. Tuy vậy, ngưỡng eviction cũng được tính đến khi xác định ngân sách Allocatable theo cấu hình kubelet.

## 3. Quan hệ giữa Capacity, reservation và Allocatable

Ở mức khái quát, ngân sách dành cho Pod được tính theo công thức:

\[
\text{Allocatable} \approx \text{Capacity}
- \text{kubeReserved}
- \text{systemReserved}
- \text{eviction reservation}
\]

Các khoản được trừ phụ thuộc loại tài nguyên và cấu hình node. Ví dụ, ngưỡng `memory.available` ảnh hưởng đến ngân sách bộ nhớ; ngưỡng dung lượng filesystem ảnh hưởng đến phần ephemeral storage tương ứng. Tài nguyên mở rộng hoặc một số loại tài nguyên khác có thể không có cùng các khoản reservation. Vì vậy, cần đọc trực tiếp `status.allocatable` của node để biết con số cluster thực sự sử dụng.

### Ví dụ tính ngân sách

Giả sử một node có năng lực được báo cáo như sau:

| Tài nguyên | Capacity |
|---|---:|
| CPU | 8 CPU |
| Memory | 32 GiB |
| Ephemeral storage | 100 GiB |

Người vận hành đặt reservation:

| Khoản dành riêng | CPU | Memory | Ephemeral storage |
|---|---:|---:|---:|
| kubeReserved | 500m | 1 GiB | 0 |
| systemReserved | 500m | 2 GiB | 0 |
| Eviction reservation | 0 | 1 GiB | 10 GiB |
| Tổng | 1 CPU | 4 GiB | 10 GiB |

Ngân sách sơ bộ dành cho Pod là:

| Tài nguyên | Capacity | Tổng reservation | Allocatable minh họa |
|---|---:|---:|---:|
| CPU | 8 CPU | 1 CPU | 7 CPU |
| Memory | 32 GiB | 4 GiB | 28 GiB |
| Ephemeral storage | 100 GiB | 10 GiB | 90 GiB |

Các con số trên là ví dụ minh họa cách tính. Trong một cluster thật, kubelet có thể báo cáo giá trị khác do cấu hình, tài nguyên hệ thống, cách nền tảng cung cấp node và các ngưỡng eviction cụ thể. Hãy dùng `status.allocatable` làm số liệu cuối cùng khi phân tích scheduling.

```mermaid
flowchart TD
    A[Capacity: tai nguyen node bao cao] --> B[Tru kubeReserved]
    B --> C[Tru systemReserved]
    C --> D[Tru eviction reservation]
    D --> E[Allocatable: ngan sach cho Pod]
    E --> F[Tru tong requests cua Pod da gan node]
    F --> G[Phan requests con co the lap lich]
```

## 4. Allocatable không đồng nghĩa với tài nguyên đang trống

Một nhầm lẫn phổ biến là xem Allocatable như lượng CPU hoặc bộ nhớ chưa được sử dụng tại thời điểm hiện tại. Thực tế, Allocatable là ngân sách được công bố cho Pod; scheduler còn phải tính tổng requests đã được phân công lên node.

Có ba con số cần phân biệt:

1. **Allocatable:** ngân sách tối đa dành cho Pod theo cấu hình node.
2. **Request đã được đặt chỗ:** tổng yêu cầu tài nguyên của các Pod đã được scheduler gán vào node.
3. **Mức sử dụng thực tế:** CPU và bộ nhớ mà tiến trình đang dùng tại thời điểm đo.

Scheduler chủ yếu dùng requests để quyết định có thể đặt Pod mới hay không. Nó không chỉ nhìn `kubectl top` rồi kết luận node còn đủ chỗ. Điều này giúp việc lập lịch ổn định hơn trước những dao động ngắn hạn của mức sử dụng.

Ví dụ, node có Allocatable là 7 CPU và 28 GiB memory. Các Pod hiện tại có tổng requests là 5,5 CPU và 22 GiB. Ngân sách requests còn lại xấp xỉ 1,5 CPU và 6 GiB. Một Pod mới yêu cầu 2 CPU và 4 GiB có thể không được lập lịch trên node này vì thiếu CPU theo requests, dù `kubectl top node` cho thấy CPU đang dùng thực tế chỉ là 2 CPU.

Ngược lại, nếu Pod khai báo request quá thấp so với nhu cầu thật, nhiều workload có thể được xếp lên cùng node. Khi chúng đồng thời tăng tải, node có thể gặp MemoryPressure, CPU contention hoặc eviction. Vì vậy, requests cần phản ánh nhu cầu hợp lý, không chỉ là con số nhỏ để scheduler dễ đặt Pod.

## 5. Requests, limits và phần tài nguyên dành cho hệ thống

Reservation ở cấp node và requests/limits ở cấp container giải quyết hai vấn đề khác nhau.

- `kubeReserved` và `systemReserved` giữ ngân sách cho tiến trình nền của node.
- Eviction thresholds tạo khoảng an toàn để kubelet xử lý áp lực tài nguyên.
- `resources.requests` mô tả lượng tài nguyên Pod cần để scheduler tính toán placement.
- `resources.limits` đặt giới hạn sử dụng cho container theo cơ chế thực thi của kernel/runtime.

Ví dụ khai báo tài nguyên của một container:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Scheduler tính request của Pod theo quy tắc Kubernetes, gồm requests của các container, init containers và Pod overhead nếu có. Với Pod có nhiều container ứng dụng chạy đồng thời, requests của các container đó được cộng theo từng loại tài nguyên. Init container thông thường được tính theo quy tắc riêng của giai đoạn khởi tạo; không nên chỉ cộng máy móc mọi container trong Pod.

CPU limit thường được thực thi bằng throttling khi container vượt mức CPU được phép trong khoảng thời gian tương ứng. Memory limit có thể dẫn đến OOM kill nếu container vượt giới hạn. Những limit này không làm tăng Allocatable và cũng không tạo thêm tài nguyên vật lý cho node.

Tổng limits của Pod có thể lớn hơn Allocatable (overcommit) trong một số cấu hình. Tuy nhiên, scheduler vẫn dựa trên requests để lập lịch. Overcommit làm tăng khả năng sử dụng tài nguyên linh hoạt nhưng cũng tăng rủi ro tranh chấp hoặc eviction khi nhiều workload đồng thời đạt mức sử dụng cao.

## 6. Cấu hình reservation ở kubelet

Người vận hành cấu hình reservation trên từng node hoặc qua cơ chế quản lý cấu hình node của nền tảng. Một phần cấu hình kubelet minh họa:

```yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "500m"
  memory: "1Gi"
systemReserved:
  cpu: "500m"
  memory: "2Gi"
evictionHard:
  memory.available: "1Gi"
  nodefs.available: "10Gi"
```

Trong ví dụ, kubelet dành 500 millicore và 1 GiB memory cho tiến trình Kubernetes; dành thêm 500 millicore và 2 GiB cho hệ điều hành; đồng thời thiết lập ngưỡng áp lực bộ nhớ và filesystem. Giá trị phù hợp phải được đo theo loại node, số Pod dự kiến, agent nền tảng và đặc điểm workload.

Chỉ khai báo reservation giúp kubelet tính ngân sách Allocatable. Để thực thi giới hạn tài nguyên cho các nhóm tiến trình bằng cgroup, cần cấu hình cơ chế `enforceNodeAllocatable` và các cgroup tương ứng theo phiên bản Kubernetes, hệ điều hành và runtime. Đặc biệt, việc bật enforcement cho `kube-reserved` hoặc `system-reserved` cần chỉ định đúng cgroup đích; nếu cấu hình sai, tiến trình hệ thống có thể bị giới hạn ngoài ý muốn.

Eviction thresholds cũng cần được chọn thận trọng. Ngưỡng quá thấp khiến kubelet chỉ phản ứng khi node gần cạn tài nguyên; ngưỡng quá cao có thể evict workload sớm và làm giảm dung lượng hữu ích. Khi điều chỉnh, cần xem xét dung lượng image, log, writable layer, tốc độ tăng bộ nhớ và thời gian cần để workload dừng an toàn.

## 7. DaemonSet có phải là tài nguyên dành riêng không?

Không nên nhầm tiến trình hệ thống với mọi Pod chạy trên node. Các agent được triển khai bằng DaemonSet, chẳng hạn log collector, monitoring agent hoặc CNI component dạng Pod, vẫn là workload Kubernetes. Chúng tiêu thụ tài nguyên và cần khai báo requests/limits như các Pod khác. Scheduler và cơ chế điều phối tính đến requests của chúng.

Ngược lại, `kubeReserved` và `systemReserved` thường dành cho tiến trình nền chạy ngoài phạm vi Pod scheduling thông thường. Một số thành phần Kubernetes có thể chạy dưới dạng static Pod hoặc DaemonSet tùy cách cài đặt; khi lập kế hoạch, phải xác định thành phần thực sự được quản lý như Pod và thành phần nào là daemon nền của node để tránh tính thiếu hoặc tính trùng.

Tài nguyên dành cho control plane cũng cần được tính theo kiến trúc triển khai. Nếu control plane chạy trên các node riêng, các node đó có workload và tiến trình nền riêng. Nếu control plane và workload dùng chung node, cần dự phòng đủ cho các tiến trình điều khiển để tránh ứng dụng làm suy giảm khả năng quản trị cluster.

## 8. Kiểm tra Capacity, Allocatable và áp lực tài nguyên

Lệnh `kubectl describe node` hiển thị Capacity, Allocatable, điều kiện node và phần tài nguyên đã được yêu cầu bởi Pod:

```bash
kubectl describe node worker-1
```

Có thể truy vấn trực tiếp hai trường qua JSONPath:

```bash
kubectl get node worker-1 -o jsonpath='{.status.capacity}'
kubectl get node worker-1 -o jsonpath='{.status.allocatable}'
```

Để xem mức sử dụng hiện tại, nếu cluster đã cài Metrics Server:

```bash
kubectl top node worker-1
kubectl top pods -A
```

`kubectl top` cho biết mức sử dụng tại thời điểm đo; nó không thay thế thông tin requests đã được đặt chỗ. Khi đọc `kubectl describe node`, phần `Allocated resources` giúp xem tổng requests và limits của Pod so với Allocatable.

Một quy trình kiểm tra có thể thực hiện như sau:

1. Xem Capacity để xác định node đang báo cáo bao nhiêu CPU, memory và ephemeral storage.
2. Xem Allocatable để biết ngân sách mà scheduler có thể cấp cho Pod.
3. Xem Allocated resources để biết requests hiện tại đang chiếm bao nhiêu ngân sách.
4. Xem `kubectl top node` và `kubectl top pods` để phát hiện mức sử dụng thực tế bất thường.
5. Kiểm tra điều kiện `MemoryPressure`, `DiskPressure` và Events để xác định node có đang chịu áp lực hoặc eviction hay không.
6. Đối chiếu kubelet reservation với loại node và workload thực tế trước khi thay đổi cấu hình.

## 9. Tình huống chẩn đoán

| Biểu hiện | Cách diễn giải | Hướng xử lý ban đầu |
|---|---|---|
| Capacity lớn nhưng Allocatable thấp | Reservation hoặc eviction threshold chiếm phần đáng kể | Kiểm tra kubelet config và nhu cầu thực của node |
| Pod Pending với `Insufficient cpu` | Tổng CPU requests đã đặt chỗ cộng request mới vượt phần Allocatable còn lại | Xem requests của Pod, Allocated resources và phân bố workload |
| Pod Pending với `Insufficient memory` | Ngân sách memory theo requests không đủ | Kiểm tra requests, reservation và khả năng mở rộng node |
| `kubectl top` thấp nhưng scheduler vẫn không đặt Pod | Mức dùng thực tế thấp nhưng requests đã chiếm ngân sách | Đối chiếu requests đã đặt chỗ; hiệu chỉnh requests dựa trên đo đạc |
| Node xuất hiện `MemoryPressure` | Bộ nhớ khả dụng thực tế xuống dưới ngưỡng áp lực | Xác định Pod tăng bộ nhớ, systemReserved và eviction threshold |
| Node xuất hiện `DiskPressure` | Dung lượng filesystem/imagefs hoặc inode gặp áp lực | Kiểm tra image, log, writable layer, ephemeral storage và chính sách dọn dẹp |
| kubelet hoặc runtime phản hồi chậm khi node tải cao | Phần tài nguyên dành cho tiến trình nền có thể không đủ hoặc chưa được thực thi đúng | Kiểm tra mức dùng daemon nền, reservation và cgroup enforcement |

Ví dụ, một node có 32 GiB Capacity nhưng chỉ 28 GiB Allocatable. Nếu tổng requests của Pod đã đạt 27 GiB, scheduler chỉ còn khoảng 1 GiB ngân sách memory để xét Pod mới. Nếu một Pod mới yêu cầu 2 GiB, nó có thể Pending dù mức sử dụng bộ nhớ thực tế của node mới là 18 GiB. Nếu workload hiện tại sau đó tăng mạnh đến gần cạn bộ nhớ, kubelet có thể kích hoạt eviction để bảo vệ node.

## 10. Nguyên tắc lập kế hoạch dung lượng

- **Đo node theo môi trường thật:** phân biệt bare metal, máy ảo và instance cloud; dùng Capacity do node báo cáo làm đầu vào tính toán.
- **Dành đủ tài nguyên cho hệ điều hành và Kubernetes:** ước lượng theo số Pod, loại runtime, agent và mức hoạt động nền.
- **Đặt eviction threshold có khoảng phản ứng:** chừa đủ thời gian để kubelet phát hiện áp lực, dừng workload và giải phóng tài nguyên.
- **Sizing requests dựa trên số liệu:** tránh request quá thấp gây overcommit quá mức hoặc quá cao làm lãng phí khả năng scheduling.
- **Theo dõi cả request và usage:** request cho biết ngân sách đã đặt chỗ; usage cho biết tải thực tế và giúp điều chỉnh cấu hình.
- **Tính cả DaemonSet và Pod overhead:** các agent nền chạy dạng Pod vẫn tiêu thụ allocatable; đừng cộng chúng vào systemReserved lần thứ hai.
- **Thay đổi reservation có kiểm soát:** cập nhật cấu hình đồng nhất theo nhóm node, theo dõi Allocatable và tình trạng node sau khi áp dụng.

Capacity cho biết node có năng lực nào; Allocatable cho biết phần nào được mở cho Pod; kubeReserved, systemReserved và eviction thresholds giải thích phần ngân sách được giữ lại để node tiếp tục hoạt động an toàn. Khi phân biệt thêm requests đã đặt chỗ với mức sử dụng thực tế, người vận hành có thể đọc đúng quyết định của scheduler và lập kế hoạch tài nguyên cho cluster đáng tin cậy hơn.
