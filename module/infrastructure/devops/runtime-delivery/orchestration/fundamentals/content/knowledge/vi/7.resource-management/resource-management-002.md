# Khai báo nhu cầu CPU, bộ nhớ và lưu trữ tạm

## 1. Vì sao cần khai báo tài nguyên cho workload?

Một Pod chỉ có thể được lập lịch lên node khi cluster có đủ tài nguyên phù hợp với các yêu cầu của Pod và các ràng buộc scheduling khác. Sau khi chạy, container tiếp tục tiêu thụ CPU, bộ nhớ và dung lượng lưu trữ cục bộ. Nếu workload không khai báo nhu cầu hợp lý, scheduler khó phân bổ tài nguyên chính xác; một container có thể sử dụng quá nhiều CPU, bộ nhớ hoặc đĩa và ảnh hưởng tới các workload khác trên cùng node.

Trong Kubernetes, mỗi container có thể khai báo **requests** (nhu cầu tài nguyên) và **limits** (giới hạn tài nguyên) trong `resources`. Ba nhóm tài nguyên thường cần quan tâm khi chạy container là:

- **CPU:** năng lực xử lý mà tiến trình cần để thực hiện công việc.
- **Memory:** bộ nhớ RAM mà tiến trình và các thành phần liên quan đang sử dụng.
- **Ephemeral storage:** dung lượng lưu trữ tạm trên node, thường bao gồm lớp ghi của container, log và các volume cục bộ như `emptyDir` dùng đĩa.

Requests và limits có vai trò khác nhau. Requests giúp scheduler tính toán khả năng đặt Pod và ảnh hưởng đến cách tài nguyên được phân chia khi có cạnh tranh. Limits đặt ngưỡng sử dụng cho container hoặc workload theo cơ chế thực thi của Kubernetes và node. Khai báo hai giá trị này là một phần của thiết kế vận hành, không chỉ là thông tin mô tả.

## 2. Requests và limits khác nhau thế nào?

`requests` mô tả lượng tài nguyên mà workload cần được tính đến khi lập lịch. Scheduler cộng các request của Pod theo quy tắc tài nguyên và so sánh với lượng tài nguyên còn có thể phân bổ trên node. Một Pod có thể không được lập lịch nếu không node nào đáp ứng request và các ràng buộc khác.

`limits` đặt mức sử dụng tối đa mà container được phép dùng theo từng loại tài nguyên. Cách hệ thống phản ứng khi chạm limit phụ thuộc loại tài nguyên:

| Tài nguyên | Requests được dùng để | Khi chạm limits |
| --- | --- | --- |
| CPU | Tính khả năng đặt Pod; góp phần xác định trọng số CPU khi cạnh tranh | Container bị giới hạn thời gian CPU bằng cơ chế throttling; tiến trình thường tiếp tục chạy chậm hơn |
| Memory | Tính khả năng đặt Pod và là căn cứ quan trọng trong một số quyết định xử lý memory pressure | Container có thể bị kernel OOM-kill khi vượt giới hạn bộ nhớ; kubelet có thể khởi động lại tùy restart policy và trạng thái |
| Ephemeral storage | Tính dung lượng lưu trữ cục bộ cần thiết khi lập lịch | Kubelet có thể evict Pod khi mức sử dụng được theo dõi vượt giới hạn hoặc node rơi vào tình trạng thiếu dung lượng |

Requests không phải là giới hạn cứng của mức sử dụng. Một container có thể sử dụng nhiều hơn request nếu node còn tài nguyên và không bị giới hạn bởi limit. Ngược lại, khai báo request quá thấp có thể khiến scheduler xếp quá nhiều Pod lên một node, làm tăng cạnh tranh khi tải thực tế tăng.

Limit cũng không có cùng ý nghĩa cho cả ba loại tài nguyên. CPU limit thường làm tiến trình bị throttling; memory limit có thể dẫn đến OOM kill; ephemeral-storage limit có thể dẫn đến eviction. Vì vậy, không nên diễn giải limit chung chung là “container sẽ không bao giờ vượt con số đó theo cùng một cách”.

## 3. Đơn vị CPU, memory và ephemeral storage

### 3.1. CPU

Kubernetes biểu diễn CPU theo đơn vị core hoặc millicore:

- `1` CPU tương đương một core hoặc một vCPU theo cách tài nguyên được node công bố.
- `500m` tương đương 0,5 CPU.
- `100m` tương đương 0,1 CPU.
- `250m` tương đương 0,25 CPU.

Chữ `m` là millicore, tức một phần nghìn CPU. CPU có thể được khai báo dưới dạng số thập phân như `0.5` hoặc millicore như `500m`. Không thể khai báo độ chính xác nhỏ hơn `1m`.

Ví dụ, một API cần khoảng một phần tư core khi hoạt động bình thường có thể đặt request `250m`. Nếu workload cần khả năng sử dụng tối đa một core, có thể đặt limit `1`. Mức phù hợp cần được xác định qua đo đạc và thử tải; CPU request không tự bảo đảm tiến trình luôn nhận đúng lượng CPU đó trong mọi thời điểm.

### 3.2. Memory

Memory được biểu diễn bằng byte và các hậu tố thập phân hoặc nhị phân. Một số đơn vị thường dùng:

| Đơn vị | Cách hiểu |
| --- | --- |
| `1k`, `1M`, `1G` | Hệ thập phân: 1.000, 1.000.000, 1.000.000.000 byte |
| `1Ki`, `1Mi`, `1Gi` | Hệ nhị phân: 1.024, 1.048.576, 1.073.741.824 byte |

Trong manifest, `256Mi` và `1Gi` thường dễ đọc khi nói về dung lượng RAM. Cần chú ý chữ hoa/chữ thường và hậu tố: `400m` là 0,4 byte theo cách diễn giải quantity, không phải 400 megabyte. Với memory, hãy dùng các đơn vị như `Mi` hoặc `Gi` để tránh nhầm lẫn.

Memory request nên phản ánh nhu cầu thường xuyên và đủ cơ sở cho scheduler. Memory limit cần đủ cho mức sử dụng đỉnh hợp lý, gồm heap, native memory, cache, buffer và overhead của runtime. Đặt limit quá thấp có thể làm container bị OOM-kill trong lúc tải tăng hoặc khi ứng dụng thực hiện tác vụ lớn.

### 3.3. Ephemeral storage

`ephemeral-storage` mô tả dung lượng lưu trữ tạm cục bộ mà container và Pod sử dụng trên node. Các nguồn tiêu thụ phổ biến gồm:

- Lớp filesystem ghi được của container (*writable layer*), ví dụ file tạm mà ứng dụng ghi trong container.
- Log container do runtime lưu trên node.
- Nội dung của các volume `emptyDir` dùng dung lượng đĩa.

Tài nguyên này khác với PersistentVolumeClaim (PVC). Dữ liệu trong vùng lưu trữ tạm có vòng đời gắn với Pod hoặc container và có thể mất khi Pod bị xóa hoặc được tạo lại. Dữ liệu nghiệp vụ cần tồn tại qua lần thay thế Pod nên được lưu vào dịch vụ dữ liệu hoặc volume bền vững phù hợp.

## 4. Khai báo requests và limits trong Pod

Requests và limits được khai báo theo từng container trong `spec.containers[].resources`. Ví dụ sau mô tả một API có nhu cầu CPU, memory và dung lượng tạm:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
              ephemeral-storage: 1Gi
            limits:
              cpu: "1"
              memory: 512Mi
              ephemeral-storage: 2Gi
```

Với cấu hình này, scheduler tính mỗi Pod có request 250m CPU, 256Mi memory và 1Gi ephemeral storage. Container có thể dùng CPU nhiều hơn 250m khi có tài nguyên và được phép tới limit 1 CPU; memory có thể tăng trên request nhưng bị giới hạn ở 512Mi; dung lượng lưu trữ tạm được theo dõi với request 1Gi và limit 2Gi.

Deployment có ba replica nên tổng request danh nghĩa của ba Pod là 750m CPU, 768Mi memory và 3Gi ephemeral storage, chưa tính các container khác, init container, Pod overhead hoặc các giới hạn cấp cluster. Đây là cơ sở để lập lịch và lập kế hoạch capacity; mức sử dụng thực tế có thể biến động.

### 4.1. Request và limit cho nhiều container

Trong Pod có nhiều container chạy đồng thời, request của các container ứng dụng được cộng lại theo từng loại tài nguyên. Vì thế, sidecar cũng phải có request và limit phù hợp. Một log agent có thể sử dụng ít CPU hơn API, nhưng vẫn cần được tính vào tổng nhu cầu của Pod.

Init container thông thường chạy tuần tự trước container ứng dụng. Với Pod dùng các init container thông thường, request hiệu lực cho từng loại tài nguyên được tính dựa trên giá trị lớn hơn giữa tổng request của các container ứng dụng chạy đồng thời và request lớn nhất của một init container; Pod overhead (nếu có) được cộng theo quy tắc Kubernetes. Không cộng requests của các init container tuần tự như thể chúng chạy đồng thời. Native sidecar có vòng đời khác init container thông thường và có quy tắc tính tài nguyên riêng theo phiên bản Kubernetes; khi dùng loại này cần đối chiếu tài liệu phiên bản cluster.

### 4.2. Khi chỉ khai báo một trong hai giá trị

Trong một số cấu hình, nếu chỉ đặt limit mà không đặt request, Kubernetes có thể dùng limit làm request cho tài nguyên đó nếu không có admission policy hoặc cơ chế mặc định khác can thiệp. Nếu chỉ đặt request, container có thể không có giới hạn cứng cho tài nguyên tương ứng. `LimitRange` trong namespace có thể đặt giá trị mặc định hoặc giới hạn min/max cho request và limit.

Để cấu hình có thể dự đoán, nên khai báo rõ cả requests và limits cho CPU, memory và ephemeral storage theo nhu cầu thực tế. Đồng thời kiểm tra `LimitRange` và `ResourceQuota` của namespace nếu kết quả sau khi tạo tài nguyên khác với manifest dự kiến.

## 5. CPU: phân bổ khi cạnh tranh và throttling

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi nhiều container cùng cần CPU, runtime và kernel phân phối thời gian chạy dựa trên cơ chế kiểm soát tài nguyên. CPU request góp phần xác định trọng số tương đối của container khi có cạnh tranh; nó không phải một lượng core độc quyền luôn được cấp riêng.

CPU limit thường được thực thi bằng quota. Khi container dùng hết quota trong chu kỳ điều khiển, tiến trình bị throttling cho tới chu kỳ tiếp theo. Container thường không bị kết thúc chỉ vì chạm CPU limit; thay vào đó, thời gian xử lý tăng, request có thể chậm và độ trễ có thể cao hơn.

Ví dụ, một API có request `250m` và limit `500m`. Khi node nhàn rỗi, container có thể sử dụng nhiều hơn 250m nếu còn tài nguyên. Khi tải tăng và container liên tục chạm quota 500m, kernel throttling CPU. Nếu latency tăng cùng với chỉ số throttling, limit có thể đang quá thấp hoặc ứng dụng cần tối ưu xử lý.

CPU limit quá thấp có thể tạo ra throttling ngay cả khi node vẫn còn CPU nhàn rỗi, do container không được phép dùng quá quota. CPU request quá thấp có thể khiến scheduler xếp quá nhiều Pod lên cùng node và làm chúng cạnh tranh mạnh khi tải cao. Vì vậy, cần đánh giá cả request, limit, mức sử dụng thực tế và độ trễ ứng dụng.

## 6. Memory: giới hạn, OOM và áp lực bộ nhớ node

Memory là tài nguyên không thể chia sẻ theo thời gian giống CPU. Tiến trình đang sử dụng RAM cần giữ các trang bộ nhớ để tiếp tục hoạt động. Khi container vượt memory limit, kernel có thể chọn tiến trình trong container làm nạn nhân OOM và kết thúc nó. Kubernetes thường thể hiện lý do kết thúc là `OOMKilled`; kubelet xử lý container theo restart policy của Pod.

Memory request có vai trò trong scheduling và xử lý áp lực bộ nhớ. Container có thể sử dụng vượt request nếu node còn bộ nhớ, nhưng điều này làm nó dễ bị xem xét khi node gặp memory pressure. Nếu node thiếu bộ nhớ, kubelet có thể evict Pod theo chính sách và thứ tự ưu tiên dựa trên QoS, mức sử dụng so với request và priority. Do đó, request thấp hơn nhiều so với mức sử dụng thực tế có thể làm workload dễ bị ảnh hưởng khi node chịu áp lực.

Cần phân biệt hai tình huống:

- **Container vượt memory limit:** có thể bị OOM-kill ở cấp container. Trạng thái container có thể cho biết `reason: OOMKilled`.
- **Node gặp memory pressure:** kubelet có thể evict Pod để bảo vệ node. Pod bị evict có thể được controller tạo lại trên node khác nếu cluster còn tài nguyên.

Việc đặt memory limit cần dựa trên mức dùng đỉnh trong điều kiện tải, không chỉ dựa trên mức trung bình. Với runtime có heap, cần tính thêm native memory, thread stack, direct buffer, cache và phần bộ nhớ không nằm trong heap. Nếu chỉ đặt heap bằng memory limit, ứng dụng có thể bị OOM dù heap chưa chạm ngưỡng.

## 7. Ephemeral storage và volume tạm

### 7.1. Những gì được tính vào ephemeral storage

Dung lượng ephemeral storage trên node thường bị tiêu thụ bởi ba nhóm chính:

1. **Writable layer:** file ứng dụng tạo hoặc sửa bên trong filesystem ghi được của container.
2. **Container logs:** log do container ghi ra stdout/stderr và được runtime lưu trên node.
3. **Disk-backed `emptyDir`:** dữ liệu tạm được chia sẻ giữa các container trong cùng Pod và lưu trên filesystem của node.

Nếu ứng dụng ghi file tạm lớn, log không được rotate hoặc agent không xóa file đã xử lý, dung lượng node có thể tăng nhanh. Khi node gần hết dung lượng, kubelet có thể đánh dấu `DiskPressure` và evict Pod. Nếu Pod hoặc container vượt giới hạn ephemeral storage được cấu hình, kubelet cũng có thể evict Pod theo cơ chế đo lường của node.

Việc theo dõi ephemeral storage phụ thuộc cấu hình filesystem và cách kubelet đo lường trên node. Nếu node dùng cấu hình filesystem không được hỗ trợ hoặc số liệu không đầy đủ, mức sử dụng có thể không được phản ánh như dự kiến. Vì vậy, cần kiểm tra cách cluster cấu hình image filesystem, node filesystem và logging.

### 7.2. Dùng `emptyDir` cho dữ liệu tạm

`emptyDir` tạo một vùng lưu trữ tạm gắn với vòng đời Pod. Container có thể cùng mount volume đó để trao đổi file. Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 2Gi
  containers:
    - name: worker
      image: registry.example.com/report-worker:1.0.0
      volumeMounts:
        - name: scratch
          mountPath: /work
      resources:
        requests:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 1Gi
        limits:
          cpu: "1"
          memory: 1Gi
          ephemeral-storage: 3Gi
```

`sizeLimit: 2Gi` đặt giới hạn dung lượng cho volume `emptyDir`. Nó không phải request dung lượng được scheduler đặt trước. Request `ephemeral-storage: 1Gi` giúp scheduler tính nhu cầu lưu trữ tạm của Pod; `ephemeral-storage: 3Gi` là limit của container `worker` trong ví dụ. Kubelet theo dõi mức dùng cục bộ của container và Pod; nếu mức dùng vượt giới hạn được cấu hình, Pod có thể bị evict. Với Pod nhiều container, cần xét request/limit của từng container và tổng mức sử dụng của Pod. Các giới hạn volume và tài nguyên cần được thiết kế nhất quán để tránh workload bị evict trước khi hoàn thành tác vụ.

`emptyDir` vẫn tồn tại khi một container trong Pod restart, nhưng bị xóa khi Pod bị loại bỏ khỏi node. Nó phù hợp cho cache, file trung gian, dữ liệu trao đổi tạm hoặc scratch space. Không dùng `emptyDir` làm nơi lưu dữ liệu cần tồn tại qua lần thay thế Pod.

### 7.3. `emptyDir` dùng RAM khác với ephemeral storage trên đĩa

Có thể đặt `emptyDir.medium: Memory` để dùng tmpfs:

```yaml
volumes:
  - name: memory-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
```

Volume dạng memory-backed được lưu trong RAM và phần dữ liệu ghi vào volume được tính vào mức sử dụng memory của container ghi dữ liệu, không phải dung lượng ephemeral storage trên đĩa như `emptyDir` mặc định. Nếu ứng dụng ghi nhiều dữ liệu vào tmpfs, nó có thể nhanh chóng chạm memory limit hoặc góp phần gây memory pressure cho node. `sizeLimit` giới hạn kích thước volume nhưng không thay thế việc khai báo memory request/limit phù hợp.

## 8. QoS class và tác động khi node thiếu tài nguyên

Kubernetes phân Pod thành ba lớp Quality of Service (QoS) dựa trên request và limit CPU/memory:

| QoS class | Điều kiện khái quát | Ý nghĩa vận hành |
| --- | --- | --- |
| `Guaranteed` | Mọi container có CPU và memory request, limit; request bằng limit cho từng tài nguyên | Mức bảo đảm tài nguyên rõ ràng hơn; thường được ưu tiên bảo vệ khi node pressure |
| `Burstable` | Pod có ít nhất một request hoặc limit nhưng không thỏa điều kiện Guaranteed | Có thể dùng vượt request khi tài nguyên còn, nhưng dễ bị ảnh hưởng hơn Guaranteed trong một số tình huống áp lực |
| `BestEffort` | Không container nào khai báo CPU hoặc memory request/limit | Không có mức CPU/memory request được khai báo; thường là nhóm dễ bị evict nhất khi node thiếu tài nguyên |

QoS class được xác định từ CPU và memory; `ephemeral-storage` không quyết định QoS class. Một Pod có request/limit ephemeral storage nhưng không khai báo CPU hoặc memory vẫn có thể thuộc `BestEffort`.

QoS class không phải cam kết Pod `Guaranteed` sẽ không bao giờ bị evict hoặc OOM. Node vẫn có thể gặp sự cố, tiến trình vẫn có thể vượt memory limit, và kubelet có thể phải bảo vệ tài nguyên hệ thống. QoS là một tín hiệu trong cơ chế quản lý và eviction, không phải bảo đảm sẵn sàng tuyệt đối.

## 9. Cách xác định requests và limits phù hợp

Không nên chọn requests và limits chỉ bằng cách sao chép cấu hình của workload khác. Một quy trình thực tế có thể gồm:

1. **Đo baseline:** chạy ứng dụng với dữ liệu và lưu lượng đại diện; thu thập CPU, memory, dung lượng writable layer, log và `emptyDir`.
2. **Đo khi tải tăng:** thực hiện load test, ghi nhận mức dùng đỉnh, thời gian tăng tải, mức tăng theo batch và các tác vụ nền.
3. **Đặt requests:** chọn mức đủ phản ánh nhu cầu lập lịch thông thường và tránh overcommit quá mức trên node.
4. **Đặt limits:** chọn ngưỡng bảo vệ node và workload khác, đồng thời bảo đảm ứng dụng có đủ không gian hoạt động ở tải dự kiến.
5. **Kiểm tra hành vi khi chạm ngưỡng:** quan sát CPU throttling, OOMKilled, eviction, DiskPressure và độ trễ ứng dụng.
6. **Điều chỉnh theo thời gian:** cập nhật giá trị khi phiên bản ứng dụng, lưu lượng hoặc đặc tính dữ liệu thay đổi.

Với API, memory thường ổn định hơn theo replica nhưng có thể tăng theo số request đồng thời. CPU thường tăng theo thông lượng và độ phức tạp xử lý. Ephemeral storage có thể tăng theo kích thước log, file upload, cache hoặc báo cáo tạm. Các mô hình này cần được đo thay vì giả định một giá trị duy nhất phù hợp trong mọi môi trường.

## 10. Chẩn đoán khi khai báo tài nguyên chưa phù hợp

Một số lệnh thường dùng:

```bash
# Xem Pod và trạng thái tổng quan
kubectl get pods -o wide

# Xem request/limit, trạng thái container, event và lý do lỗi
kubectl describe pod <pod-name>

# Xem tài nguyên đã khai báo trong manifest đang được lưu
kubectl get pod <pod-name> -o yaml

# Xem mức sử dụng CPU và memory hiện tại (cần metrics-server)
kubectl top pod <pod-name> --containers
kubectl top node

# Xem capacity, allocatable và tài nguyên đã được yêu cầu trên node
kubectl describe node <node-name>

# Xem các sự kiện mới nhất trong namespace
kubectl get events --sort-by=.metadata.creationTimestamp
```

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod `Pending`, sự kiện `Insufficient cpu` | Tổng CPU requests không còn phù hợp với node khả dụng | Xem `kubectl describe pod`, `kubectl describe node`, giảm request hoặc bổ sung capacity |
| Pod `Pending`, `Insufficient memory` | Node không đủ memory allocatable cho request | Kiểm tra memory requests, node allocatable và Pod đang chạy |
| CPU throttling cao, latency tăng | CPU limit quá thấp hoặc workload cần tối ưu | Đo throttling, tăng limit phù hợp và kiểm tra profiling |
| Container `OOMKilled` | Vượt memory limit hoặc node có tình huống OOM | Xem `lastState`, exit reason, memory usage và log trước khi restart |
| Pod bị `Evicted` với lý do disk pressure | Node thiếu dung lượng cục bộ hoặc Pod dùng ephemeral storage quá mức | Kiểm tra log, writable layer, `emptyDir`, node filesystem và eviction event |
| Node `DiskPressure` | Image, log, file tạm hoặc volume cục bộ chiếm nhiều đĩa | Kiểm tra image garbage collection, log rotation, dọn file tạm và capacity |
| `kubectl top` không có dữ liệu | Metrics Server chưa cài hoặc chưa thu thập được metric | Kiểm tra thành phần metrics và thời gian chờ sau khi Pod khởi chạy |

`kubectl top` cung cấp ảnh chụp mức dùng tại thời điểm truy vấn, không phải lịch sử hay mức đỉnh. Để chọn request/limit đáng tin cậy, cần theo dõi metric theo thời gian và trong các đợt tải đại diện.

## 11. Những lỗi cấu hình phổ biến

- **Không khai báo requests:** scheduler không có cơ sở đầy đủ để tính nhu cầu; workload có thể cạnh tranh tài nguyên mạnh khi node bận.
- **Đặt request quá thấp:** scheduler có thể xếp quá nhiều workload lên node; khi tải tăng, CPU và memory cạnh tranh.
- **Đặt CPU limit quá thấp:** tiến trình bị throttling, làm tăng latency dù node vẫn còn CPU.
- **Đặt memory limit sát mức trung bình:** ứng dụng dễ OOM khi có burst, cache tăng hoặc tác vụ lớn.
- **Dùng `400m` cho memory:** giá trị đó tương đương 0,4 byte, không phải 400Mi; hãy dùng hậu tố phù hợp.
- **Bỏ quên ephemeral storage:** log và file tạm có thể lấp đầy node, gây DiskPressure và eviction.
- **Dùng `emptyDir` cho dữ liệu bền vững:** dữ liệu mất khi Pod bị xóa khỏi node; hãy dùng PVC hoặc dịch vụ lưu trữ phù hợp.
- **Dùng `emptyDir.medium: Memory` mà không tính vào memory:** tmpfs tiêu thụ RAM và có thể làm container vượt memory limit.
- **Đặt `sizeLimit` nhưng không đặt requests/limits:** giới hạn volume không thay thế request/limit của ephemeral storage hoặc memory.

## 12. Câu hỏi tự kiểm tra

1. Requests và limits khác nhau như thế nào trong quá trình scheduling và runtime?
2. Vì sao CPU limit thường gây throttling còn memory limit có thể dẫn tới OOM kill?
3. `250m` CPU tương đương bao nhiêu core? Vì sao `400m` không phải là 400Mi memory?
4. Những loại dữ liệu nào thường tiêu thụ ephemeral storage trên node?
5. `emptyDir` tồn tại qua lần restart container hay qua lần xóa Pod?
6. `emptyDir.medium: Memory` tiêu thụ loại tài nguyên nào?
7. QoS class được xác định từ những tài nguyên nào? Ephemeral storage có quyết định QoS không?
8. Khi Pod ở trạng thái Pending với `Insufficient memory`, cần kiểm tra những thông tin nào?

Khai báo tài nguyên có chất lượng giúp scheduler đặt workload trên node phù hợp và giúp kubelet cùng kernel kiểm soát mức sử dụng trong lúc chạy. Requests cần phản ánh nhu cầu đủ thực tế để lập lịch; limits cần bảo vệ hệ thống mà vẫn cho phép ứng dụng xử lý tải dự kiến. Với lưu trữ tạm, phải tính cả log, writable layer và `emptyDir`, đồng thời phân biệt rõ dữ liệu tạm với dữ liệu cần lưu bền vững.
