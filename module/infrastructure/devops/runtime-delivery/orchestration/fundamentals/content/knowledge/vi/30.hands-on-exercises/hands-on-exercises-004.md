# Kiểm tra lập lịch khi thay đổi nhu cầu tài nguyên và ràng buộc vị trí

Bài thực hành này giúp bạn quan sát cách Kubernetes chọn node cho Pod khi request tài nguyên hoặc điều kiện vị trí thay đổi. Bạn sẽ tạo một workload nhỏ, đọc trạng thái và sự kiện của scheduler, cố ý tạo một Pod không thể lập lịch, sau đó thay đổi cấu hình để Pod được đặt lên node phù hợp.

Trong module điều phối container, scheduler là thành phần biến trạng thái mong muốn thành vị trí chạy cụ thể. Scheduler xét request của Pod, tài nguyên còn có thể cấp phát trên từng node và các ràng buộc như node selector, node affinity, taint và toleration. Kết quả cần kiểm tra bằng trạng thái Pod cùng sự kiện do Kubernetes ghi nhận.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Phân biệt request và limit khi scheduler đánh giá khả năng đặt Pod.
- Nhận biết Pod Pending do thiếu CPU/bộ nhớ hoặc do ràng buộc vị trí.
- Dùng nodeSelector và node affinity để giới hạn hoặc ưu tiên node.
- Dùng taint và toleration để kiểm soát workload được phép chạy trên node.
- Đọc sự kiện FailedScheduling và xác định thay đổi cấu hình phù hợp.
- Khôi phục cấu hình lab và giải thích vì sao Pod được hoặc không được lập lịch.

## Chuẩn bị môi trường

Bạn cần một Kubernetes cluster có ít nhất một node có thể chạy workload, kubectl kết nối được cluster và quyền tạo namespace, Deployment. Các bước gắn nhãn node và thêm taint cần quyền cập nhật Node; nếu tài khoản học tập không có quyền này, nhờ quản trị viên thực hiện các lệnh trên node lab.

Nếu muốn thử phân bố Pod giữa nhiều node, hãy dùng cluster có từ hai worker node trở lên. Bài vẫn thực hiện được trên một node với các phần request, nodeSelector và taint/toleration.

Image `registry.k8s.io/pause:3.10` được dùng vì workload không cần ứng dụng hay cổng mạng. Nếu cluster chỉ cho phép image từ registry nội bộ, thay bằng một image tối giản đã được phê duyệt.

### 1. Quan sát tài nguyên và nhãn node

Liệt kê node:

```bash
kubectl get nodes -o wide
```

Xem lượng CPU và bộ nhớ có thể cấp phát trên mỗi node:

```bash
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_ALLOCATABLE:.status.allocatable.cpu,MEMORY_ALLOCATABLE:.status.allocatable.memory
```

Chọn một node có thể chạy workload và xem chi tiết:

```bash
kubectl describe node <worker-node>
```

Trong phần `Allocatable`, bạn thấy giới hạn tài nguyên Kubernetes có thể phân bổ cho Pod. Phần `Allocated resources` cho biết tổng request và limit của các Pod đã được đặt trên node. Scheduler xét request còn có thể đáp ứng trên từng node; nó không cộng CPU nhàn rỗi của nhiều node để đặt một Pod lớn lên cả cụm. Một Pod phải vừa với một node.

Kiểm tra mục `Taints` trong kết quả `describe`. Hãy chọn node lab có thể nhận workload thử nghiệm và chưa có taint ngoài dự kiến. Ghi lại nhãn và taint ban đầu để có thể khôi phục đúng trạng thái sau bài học.

Xem các nhãn đang có:

```bash
kubectl get nodes --show-labels
```

Tạo namespace riêng cho bài thực hành:

```bash
kubectl create namespace scheduling-lab
```

## Thực hành 1: Tạo workload nền và xác nhận lịch chạy

Tạo Deployment với request nhỏ để có thể được đặt lên node lab. Lưu nội dung sau vào file `scheduler-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scheduler-demo
  namespace: scheduling-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scheduler-demo
  template:
    metadata:
      labels:
        app: scheduler-demo
    spec:
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
```

Áp dụng và theo dõi Pod:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl get pods -n scheduling-lab -o wide
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
```

Pod ở trạng thái Running cho biết scheduler đã tìm được node đáp ứng request và các ràng buộc hiện có. Ghi lại tên node trong cột `NODE`.

Xem thông tin Pod và sự kiện:

```bash
kubectl describe pod -n scheduling-lab -l app=scheduler-demo
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
```

Trong phần `Events` của Pod, tìm sự kiện `Scheduled`. Ghi lại node được chọn và lý do nếu có cảnh báo.

## Thực hành 2: Thay đổi request để kiểm tra khả năng lập lịch

Request là đầu vào quan trọng để scheduler tính khả năng chứa Pod. Limit điều khiển mức sử dụng tối đa ở runtime; nó không thay thế request trong phép tính tài nguyên lập lịch khi cả hai được khai báo rõ ràng.

Trong một số cấu hình admission, nếu chỉ khai báo limit mà bỏ trống request, Kubernetes có thể mặc định request bằng limit. Vì vậy bài lab luôn khai báo rõ cả hai để kết quả quan sát không phụ thuộc vào giá trị mặc định của cluster.

### 2.1. Thay đổi limit nhưng giữ nguyên request

Chạy lệnh sau để tăng CPU limit lên 2 CPU, giữ CPU request ở 100m:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=2,memory=128Mi
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

Quan sát Pod mới. Với request vẫn là 100m, scheduler chỉ tính phần CPU request này khi đánh giá khả năng đặt Pod. CPU limit 2 CPU là mức trần ở runtime; nó không làm scheduler dành trước 2 CPU cho Pod.

### 2.2. Tạo tình huống thiếu CPU

Đọc giá trị CPU allocatable lớn nhất trong kết quả ở bước chuẩn bị. Chọn request cao hơn giá trị lớn nhất đó ít nhất 1 CPU. Ví dụ, nếu node lớn nhất có 8 CPU allocatable, hãy dùng 9 CPU. Điều này tạo một request không thể vừa trên bất kỳ node nào trong cluster hiện tại.

Thay request bằng giá trị đã tính. Ví dụ dưới đây dùng 9 CPU cho cluster mà mọi node đều có dưới 9 CPU allocatable:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=9,memory=64Mi --limits=cpu=9,memory=128Mi
kubectl get pods -n scheduling-lab -o wide
```

Deployment có thể giữ Pod cũ đang chạy trong lúc Pod thay thế ở trạng thái Pending. Chọn Pod mới có trạng thái Pending và xem lý do:

```bash
kubectl describe pod <pending-pod-name> -n scheduling-lab
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
```

Tìm sự kiện `FailedScheduling` với thông tin tương tự `Insufficient cpu`. Scheduler đã thử đánh giá các node nhưng không tìm được node nào đáp ứng request của Pod.

Khôi phục request nhỏ để Deployment hoàn tất rollout:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=500m,memory=128Mi
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

**Thử thêm:** Lặp lại tình huống với memory request lớn hơn memory allocatable lớn nhất của node. Đọc sự kiện để phân biệt `Insufficient memory` với `Insufficient cpu`. Sau đó khôi phục memory request về 64Mi.

Ví dụ, nếu node có memory allocatable lớn nhất là 32Gi, đặt memory request cao hơn 32Gi (chẳng hạn 33Gi), đồng thời giữ CPU request ở mức nhỏ:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=33Gi --limits=cpu=500m,memory=33Gi
kubectl describe pod <pending-pod-name> -n scheduling-lab
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=500m,memory=128Mi
```

Thay 33Gi bằng giá trị lớn hơn memory allocatable lớn nhất trong cluster của bạn.

Ghi nhớ: request là nhu cầu mà scheduler dùng để lập lịch. Mức dùng thực tế thấp tại thời điểm kiểm tra không làm cho một request quá lớn trở nên hợp lệ. Ngược lại, một Pod có thể Pending dù node còn nhiều CPU đang nhàn rỗi nếu tổng request đã chiếm hết phần allocatable có thể cấp phát.

## Thực hành 3: Dùng nodeSelector và node affinity

Request cho biết Pod cần bao nhiêu tài nguyên; ràng buộc vị trí cho biết Pod được phép hoặc được ưu tiên chạy ở đâu.

### 3.1. Gắn nhãn cho node lab

Chọn một node có thể chạy workload. Gắn nhãn `lab-zone=blue`:

```bash
kubectl label node <worker-node> lab-zone=blue --overwrite
kubectl get nodes -L lab-zone
```

Đảm bảo chỉ node mục tiêu có nhãn `lab-zone=blue`. Nếu nhiều node cùng mang nhãn này, Pod có thể được đặt trên bất kỳ node nào trong nhóm phù hợp. Nếu nhãn `lab-zone` đã được dùng trước bài lab, hãy ghi lại giá trị cũ để khôi phục sau này hoặc chọn một khóa nhãn riêng chưa tồn tại.

### 3.2. Thử selector không khớp

Đặt nodeSelector thành giá trị chưa có trên node nào:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"green"}}}}}'
kubectl get pods -n scheduling-lab -o wide
```

Pod mới sẽ Pending vì không node nào có nhãn `lab-zone=green`. Xem sự kiện của Pod để tìm thông tin cho biết node không thỏa mãn selector hoặc node affinity.

Sửa selector để trỏ đến node lab:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"blue"}}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

Pod mới chỉ được đặt trên node mang nhãn `lab-zone=blue`. Nếu node đó không đủ tài nguyên, Pod vẫn Pending dù các node khác còn tài nguyên.

### 3.3. Đọc và thử node affinity

Node affinity cho phép mô tả điều kiện vị trí linh hoạt hơn nodeSelector. Hai loại thường dùng:

- `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện bắt buộc khi lập lịch. Nếu không có node phù hợp, Pod Pending.
- `preferredDuringSchedulingIgnoredDuringExecution` là ưu tiên mềm. Scheduler cố gắng chọn node phù hợp, nhưng vẫn có thể chọn node khác nếu cần.

Ví dụ điều kiện bắt buộc chỉ chọn node có nhãn `lab-zone=blue`:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab-zone
              operator: In
              values:
                - blue
```

Ví dụ ưu tiên node thuộc zone `zone-a`, với trọng số 80:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

Để thử điều kiện bắt buộc, đưa ví dụ `required...` vào `spec.template.spec` của Deployment rồi áp dụng. Để thử ưu tiên mềm, bỏ điều kiện bắt buộc và gỡ nodeSelector `lab-zone=blue` để scheduler có thể cân nhắc các node khác:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":null,"affinity":null}}}}'
```

Sau đó đưa ví dụ `preferred...` vào `spec.template.spec` và áp dụng file. Nếu cluster không gắn nhãn `topology.kubernetes.io/zone=zone-a`, ví dụ ưu tiên vẫn có thể chạy trên node khác; đây là hành vi của điều kiện mềm. Với điều kiện bắt buộc, nếu không có node thỏa mãn thì Pod không thể được lập lịch.

Sau khi chỉnh file `scheduler-demo.yaml`, áp dụng thay đổi và quan sát Pod mới:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl get pods -n scheduling-lab -o wide
```

## Thực hành 4: Kiểm tra taint và toleration

Node label giúp Pod chọn nhóm node. Taint tạo rào cản trên node: Pod phải có toleration tương ứng mới được scheduler cân nhắc đặt lên node đó.

Trước khi thử, buộc Deployment chọn đúng node lab và bỏ affinity ưu tiên/bắt buộc còn sót lại từ phần trước:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"blue"},"affinity":null}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
```

Gắn taint `dedicated=training:NoSchedule` lên node lab:

```bash
kubectl taint node <worker-node> dedicated=training:NoSchedule
kubectl describe node <worker-node>
```

Trước khi thêm, xác nhận node chưa có taint cùng key, value và effect này; nếu đã có, không thêm lần nữa và ghi lại trạng thái ban đầu. Taint effect `NoSchedule` ngăn Pod mới không có toleration phù hợp được đặt lên node. Nó không tự động đẩy các Pod đang chạy ra khỏi node.

Deployment hiện đã chọn node có nhãn `lab-zone=blue`, nhưng Pod đang chạy được tạo trước khi thêm taint nên vẫn ở lại node. Khởi động một rollout để tạo Pod mới và quan sát rào cản taint:

```bash
kubectl rollout restart deployment/scheduler-demo -n scheduling-lab
kubectl get pods -n scheduling-lab -o wide
```

Pod mới sẽ Pending trong khi Pod cũ có thể tiếp tục Running. Kiểm tra sự kiện của Pod mới:

```bash
kubectl describe pod <pending-pod-name> -n scheduling-lab
```

Thêm toleration vào Pod template:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: training
    effect: NoSchedule
```

Có thể áp dụng bằng lệnh:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"tolerations":[{"key":"dedicated","operator":"Equal","value":"training","effect":"NoSchedule"}]}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

Khi toleration khớp với taint, scheduler có thể đặt Pod lên node lab nếu request và các điều kiện khác đều đáp ứng. Toleration chỉ cho phép Pod đi qua rào cản taint; nó không bắt buộc Pod phải chạy trên node đó. Trong bài này, nodeSelector `lab-zone=blue` giới hạn vị trí, còn toleration cho phép Pod được chạy trên node đã chọn.

## Thực hành 5: Quan sát phân bố Pod giữa các node

Phần này cần ít nhất hai node có thể chạy workload. Khi có nhiều replica, bạn có thể dùng topology spread constraint để yêu cầu phân bố Pod tương đối đồng đều giữa các miền topology, ví dụ hostname của node.

Trước khi thử, bỏ nodeSelector và node affinity bắt buộc đã thêm ở phần trước để Pod có thể xét các node khác. Giữ toleration nếu bạn vẫn đang dùng taint của bài lab:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":null,"affinity":null}}}}'
```

Ví dụ cấu hình phân bố theo hostname:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: scheduler-demo
```

Đưa cấu hình vào `spec.template.spec`, sau đó tăng số replica lên 3. Xem vị trí từng Pod:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl scale deployment/scheduler-demo -n scheduling-lab --replicas=3
kubectl get pods -n scheduling-lab -o wide
kubectl get nodes -L kubernetes.io/hostname
```

Với `ScheduleAnyway`, scheduler ưu tiên giảm độ lệch phân bố nhưng vẫn có thể đặt Pod nếu không đạt phân bố lý tưởng. Nếu đổi thành `DoNotSchedule`, điều kiện trở thành ràng buộc cứng: Pod có thể Pending khi không thể giữ độ lệch trong giới hạn `maxSkew`. Cần bảo đảm cluster có đủ node và topology domain phù hợp trước khi dùng chính sách cứng.

## Đọc kết quả và chẩn đoán

Khi Pod Pending, luôn kiểm tra sự kiện của chính Pod trước khi thay đổi cấu hình:

```bash
kubectl describe pod <pod-name> -n scheduling-lab
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
kubectl describe node <worker-node>
```

| Dấu hiệu trong trạng thái hoặc Events | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `Insufficient cpu` | CPU request vượt phần CPU có thể cấp phát trên node | Xem Allocatable và Allocated resources; giảm request hoặc bổ sung capacity |
| `Insufficient memory` | Memory request không vừa phần bộ nhớ có thể cấp phát | Kiểm tra request của Pod và tổng request trên node |
| Không khớp node selector hoặc node affinity | Nhãn node không đáp ứng điều kiện bắt buộc | Xem `kubectl get nodes --show-labels`, sửa selector hoặc affinity |
| Node bị taint mà Pod không tolerate | Pod thiếu toleration phù hợp | Đọc taint trên node và thêm toleration đúng key, value, effect nếu workload được phép |
| Pod vẫn Pending dù node có tài nguyên | Có thể còn ràng buộc khác như taint, volume, topology, node condition hoặc giới hạn Pod | Đọc toàn bộ Events; kiểm tra PVC, affinity, topology và trạng thái node |
| Pod được đặt nhưng hiệu năng kém | Request/limit chưa phản ánh hành vi runtime | Theo dõi CPU throttling, memory, restart và độ trễ của ứng dụng |

Scheduler xét request cùng các điều kiện lập lịch trên từng node. Các số liệu CPU hoặc memory đang dùng tại một thời điểm chỉ là quan sát runtime; chúng không thay thế request trong quyết định lập lịch. Khi request thay đổi, khả năng xếp Pod và kết quả rollout cũng có thể thay đổi.

## Bài tập củng cố

Thực hiện các tình huống sau và lưu lại kết quả bằng ảnh chụp hoặc đầu ra lệnh:

1. Đặt CPU request ở mức có thể chạy trên node lab, sau đó tăng lên cao hơn allocatable lớn nhất. Ghi lại trạng thái Pod và thông báo FailedScheduling.
2. Giữ request nhỏ, tăng CPU limit. Giải thích vì sao Pod vẫn được lập lịch.
3. Đặt nodeSelector thành nhãn không tồn tại, sau đó sửa thành nhãn của node lab. So sánh hai kết quả.
4. Thêm taint NoSchedule cho node lab, quan sát Pod Pending, sau đó thêm toleration và xác nhận Pod được đặt.
5. Nếu cluster có nhiều node, bật topology spread constraint và so sánh vị trí các replica với cấu hình không có constraint.

Trả lời các câu hỏi:

- Vì sao một Pod request 5 CPU có thể Pending dù tổng CPU nhàn rỗi của cả cluster lớn hơn 5 CPU?
- Khi nào nên dùng nodeSelector, khi nào cần node affinity?
- Toleration có bảo đảm Pod chạy trên node đã taint hay chỉ cho phép Pod được cân nhắc?
- Khi thay đổi request của Deployment, vì sao có thể thấy Pod cũ Running cùng Pod mới Pending?
- Sự kiện nào giúp phân biệt thiếu tài nguyên với không thỏa mãn ràng buộc vị trí?

Một bài thực hành đạt yêu cầu khi bạn giải thích được nguyên nhân từ dữ liệu của scheduler, chỉ ra cấu hình đã tạo ra nguyên nhân đó và khôi phục được workload về trạng thái Running.

## Dọn dẹp môi trường

Xóa namespace để dọn Deployment và Pod:

```bash
kubectl delete namespace scheduling-lab
```

Gỡ taint và nhãn đã thêm trên node lab:

```bash
kubectl taint node <worker-node> dedicated=training:NoSchedule-
kubectl label node <worker-node> lab-zone-
```

Nếu quản trị viên đã gắn nhãn hoặc taint cho node trước bài thực hành, hãy xác nhận giá trị ban đầu và chỉ khôi phục phần thay đổi do bài thực hành tạo ra. Kiểm tra lại:

- Nếu `lab-zone` chưa tồn tại trước bài lab, xóa nhãn bằng lệnh trên. Nếu nhãn đã có giá trị cũ, khôi phục giá trị đó bằng `kubectl label node <worker-node> lab-zone=<old-value> --overwrite`.
- Chỉ chạy lệnh gỡ taint nếu bài lab đã thêm taint `dedicated=training:NoSchedule`. Nếu taint đã tồn tại từ trước, giữ nguyên nó.

```bash
kubectl get nodes -L lab-zone
kubectl describe node <worker-node>
```


