# Áp dụng nhãn nút và ràng buộc phần cứng hoặc hệ điều hành

## Vì sao workload cần chọn đúng node?

Một cluster Kubernetes có thể gồm nhiều node với cấu hình khác nhau. Có node dùng CPU thông thường, node có nhiều bộ nhớ, node gắn GPU, node chạy Linux và node chạy Windows. Một số node nằm ở vùng sẵn sàng hoặc nhóm máy có đặc tính lưu trữ, mạng và chi phí khác nhau.

Nếu không đặt ràng buộc, scheduler có thể chọn bất kỳ node nào đáp ứng các điều kiện lập lịch chung. Điều đó phù hợp với workload phổ thông, nhưng không đủ cho ứng dụng cần GPU, bộ nhớ lớn, kiến trúc CPU cụ thể hoặc hệ điều hành tương thích với image.

Kubernetes cho phép gắn **label** (nhãn) vào node rồi dùng **nodeSelector** hoặc **node affinity** để mô tả node mà Pod có thể hoặc nên chạy. Scheduler đối chiếu các điều kiện này với nhãn của node khi lập lịch. Nhờ đó, nhóm vận hành có thể định tuyến workload theo năng lực phần cứng, hệ điều hành và các thuộc tính hạ tầng.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu nhãn node là dữ liệu mô tả, còn ràng buộc scheduling là điều kiện mà scheduler dùng để chọn node. Việc chọn đúng node phải kết hợp với requests, tài nguyên khả dụng, taints/tolerations và khả năng thực tế của cluster.

## Node label là gì?

Label là cặp khóa và giá trị gắn vào đối tượng Kubernetes. Với node, label mô tả thuộc tính của máy hoặc nhóm máy, chẳng hạn:

- Hệ điều hành: **kubernetes.io/os=linux** hoặc **kubernetes.io/os=windows**.
- Kiến trúc CPU: **kubernetes.io/arch=amd64** hoặc **kubernetes.io/arch=arm64**.
- Vùng và khu vực: **topology.kubernetes.io/region** và **topology.kubernetes.io/zone**.
- Loại máy: **node.kubernetes.io/instance-type**.
- Nhóm node do tổ chức quy ước: **workload-tier=memory-optimized**, **accelerator=nvidia-gpu** hoặc **pool=backend**.

Một số label chuẩn được Kubernetes hoặc cloud controller manager gắn tự động. Những label do tổ chức tự đặt cần có quy ước tên, giá trị và quy trình cập nhật thống nhất. Label là metadata để tìm và chọn node; tự nó không cài driver, không cấp GPU và không biến node thành một loại phần cứng khác.

Có thể xem label của node bằng các lệnh:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,topology.kubernetes.io/zone
kubectl describe node <node-name>
~~~

Lệnh đầu hiển thị tất cả label, có thể rất dài. Tùy chọn **-L** giúp chọn một số cột label cần so sánh. Lệnh describe hiển thị thêm capacity, allocatable, taints, conditions và thông tin node để người vận hành đối chiếu metadata với năng lực thực tế.

## Gắn và quản lý label cho node

Người có quyền cập nhật node có thể thêm hoặc thay đổi label bằng lệnh **kubectl label**:

~~~bash
# Gắn nhãn nhóm node tối ưu bộ nhớ
kubectl label node worker-memory-01 workload-tier=memory-optimized

# Gắn nhãn nhóm node có GPU
kubectl label node worker-gpu-01 accelerator=nvidia-gpu

# Thay đổi giá trị hiện có
kubectl label node worker-memory-01 workload-tier=general --overwrite

# Xóa một label
kubectl label node worker-memory-01 workload-tier-
~~~

Tên node trong ví dụ cần được thay bằng tên thực tế. Tùy chọn **--overwrite** cho phép thay giá trị đã tồn tại. Khi xóa label, dấu gạch ngang ở cuối tên khóa yêu cầu Kubernetes loại bỏ label đó.

Label nên được quản lý như một phần cấu hình hạ tầng. Nếu node được tạo lại bởi autoscaler hoặc công cụ quản lý hạ tầng, label tùy chỉnh cần được khai báo trong cấu hình node pool hoặc cơ chế bootstrap để được gắn lại tự động. Nếu chỉ gắn thủ công, node mới có thể không có label và workload có ràng buộc tương ứng sẽ không tìm được node phù hợp.

Cần thống nhất ai được phép gắn label có ý nghĩa về bảo mật hoặc tuân thủ. Nếu người dùng có thể tự gắn nhãn **trusted=true** lên bất kỳ node nào, họ có thể làm workload nhạy cảm được lập lịch lên node chưa được kiểm chứng. Với label dùng để biểu thị thuộc tính tin cậy, cần kiểm soát nguồn gắn nhãn và quyền cập nhật node.

## nodeSelector: điều kiện khớp chính xác

**nodeSelector** là cách đơn giản nhất để yêu cầu Pod chỉ chạy trên node có một tập label với giá trị chính xác. Tất cả cặp khóa-giá trị khai báo trong nodeSelector phải cùng khớp trên node.

Ví dụ, workload chỉ được chạy trên node Linux dùng kiến trúc AMD64:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-amd64-worker
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: app
      image: registry.example.com/team/app:v1.0.0
~~~

Node phải có đồng thời cả hai label. Nếu cluster không có node nào thỏa điều kiện, Pod sẽ ở trạng thái **Pending** và scheduler phát sinh event giải thích rằng không có node phù hợp.

nodeSelector phù hợp khi yêu cầu là phép so khớp chính xác, chẳng hạn chọn hệ điều hành, kiến trúc hoặc một nhóm node cố định. Nó không biểu diễn được các điều kiện dạng “một trong nhiều giá trị”, “tồn tại khóa” hay “ưu tiên nếu có”. Khi cần biểu đạt linh hoạt hơn, dùng node affinity.

## Node affinity: điều kiện bắt buộc và ưu tiên

Node affinity mở rộng khả năng chọn node bằng biểu thức. Hai nhóm điều kiện thường dùng là:

- **requiredDuringSchedulingIgnoredDuringExecution:** điều kiện bắt buộc khi scheduler chọn node. Node không thỏa sẽ bị loại khỏi danh sách ứng viên.
- **preferredDuringSchedulingIgnoredDuringExecution:** điều kiện ưu tiên. Scheduler cộng điểm cho node phù hợp nhưng vẫn có thể chọn node khác nếu không có lựa chọn ưu tiên hoặc các node ưu tiên không phù hợp với những điều kiện bắt buộc khác.

Phần **IgnoredDuringExecution** có nghĩa là Kubernetes không tự động đuổi Pod khỏi node chỉ vì label thay đổi sau khi Pod đã được lập lịch. Điều kiện được xét khi lập lịch; nếu cần di chuyển workload sau khi thay đổi nhãn, cần một quy trình điều phối riêng.

Ví dụ sau yêu cầu workload chạy trên Linux, kiến trúc AMD64 và node thuộc nhóm tối ưu bộ nhớ. Trong số các node phù hợp, scheduler ưu tiên vùng **zone-a**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - linux
                  - key: kubernetes.io/arch
                    operator: In
                    values:
                      - amd64
                  - key: workload-tier
                    operator: In
                    values:
                      - memory-optimized
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: topology.kubernetes.io/zone
                    operator: In
                    values:
                      - zone-a
      containers:
        - name: report-worker
          image: registry.example.com/analytics/report-worker:v2.0.0
          resources:
            requests:
              cpu: 500m
              memory: 2Gi
~~~

Trong ví dụ, các biểu thức trong cùng một **nodeSelectorTerm** được kết hợp theo phép AND: node phải thỏa tất cả điều kiện Linux, AMD64 và memory-optimized. Nếu có nhiều nodeSelectorTerms, các term được kết hợp theo phép OR: chỉ cần thỏa một term là đạt phần điều kiện bắt buộc. Trọng số **weight** của điều kiện ưu tiên nằm trong khoảng 1 đến 100; trọng số cao hơn đóng góp nhiều điểm hơn vào việc xếp hạng node, nhưng không bảo đảm scheduler luôn chọn zone đó.

Nếu một Pod khai báo đồng thời **nodeSelector** và **nodeAffinity.required...**, cả hai nhóm điều kiện đều phải thỏa. Do đó, có thể dùng nodeSelector cho yêu cầu đơn giản và node affinity cho điều kiện bổ sung, nhưng cần tránh tạo các điều kiện mâu thuẫn khiến Pod không thể được lập lịch.

## Các toán tử trong matchExpressions

**matchExpressions** cho phép mô tả điều kiện theo khóa và tập giá trị. Các toán tử thường dùng gồm:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **In** | Label phải tồn tại và giá trị thuộc danh sách chỉ định | kubernetes.io/os In [linux, windows] |
| **NotIn** | Label không được có giá trị thuộc danh sách chỉ định | workload-tier NotIn [batch] |
| **Exists** | Node phải có label với khóa được chỉ định, không xét giá trị | accelerator Exists |
| **DoesNotExist** | Node không được có label với khóa được chỉ định | maintenance DoesNotExist |
| **Gt** | Giá trị label phải lớn hơn giá trị số đã cho | cpu-generation Gt 3 |
| **Lt** | Giá trị label phải nhỏ hơn giá trị số đã cho | cpu-generation Lt 6 |

Với **Gt** và **Lt**, giá trị label và giá trị so sánh phải được biểu diễn theo dạng số nguyên hợp lệ. Không nên dùng toán tử số để so sánh chuỗi phiên bản như v2.10 với v2.9; hãy dùng label có quy ước giá trị số hoặc biểu thức khác phù hợp.

Một số ví dụ:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: accelerator
              operator: Exists
            - key: workload-tier
              operator: NotIn
              values:
                - batch
~~~

Điều kiện trên yêu cầu node có label **accelerator** và label **workload-tier** không mang giá trị **batch**. Với NotIn, node không có khóa label cũng có thể thỏa biểu thức; nếu bắt buộc khóa phải tồn tại, thêm một biểu thức Exists cho khóa đó.

Các điều kiện matchExpressions trong cùng một term được kết hợp theo AND. Muốn biểu diễn các nhóm điều kiện thay thế, tạo nhiều term trong nodeSelectorTerms.

## Ràng buộc theo hệ điều hành và kiến trúc CPU

Image container thường được xây dựng cho một hoặc nhiều hệ điều hành và kiến trúc CPU cụ thể. Nếu image chỉ hỗ trợ Linux AMD64, chạy nó trên node Windows hoặc ARM64 có thể thất bại khi tạo container hoặc không tương thích với runtime.

Các label chuẩn hữu ích:

- **kubernetes.io/os:** hệ điều hành của node, thường là **linux** hoặc **windows**.
- **kubernetes.io/arch:** kiến trúc CPU, ví dụ **amd64**, **arm64**, **ppc64le** hoặc **s390x**.

Ví dụ, workload chỉ hỗ trợ Linux ARM64:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: arm64
~~~

Nếu ứng dụng có image đa kiến trúc được publish theo manifest list, container runtime có thể tự chọn image phù hợp với kiến trúc node. Tuy nhiên, ràng buộc node vẫn hữu ích khi ứng dụng có thư viện native, yêu cầu hiệu năng hoặc phụ thuộc chỉ tồn tại trên một nền tảng nhất định.

Với Windows workload, ngoài label **kubernetes.io/os=windows**, cần bảo đảm phiên bản Windows container tương thích với hệ điều hành node và runtime. Chỉ chọn đúng label OS chưa đủ để bảo đảm image có thể chạy; cần kiểm tra ma trận tương thích của image, Windows Server và hạ tầng cluster.

## Ràng buộc theo phần cứng và accelerator

### Nhóm node tối ưu CPU hoặc bộ nhớ

Tổ chức có thể gắn label theo đặc tính node pool:

~~~bash
kubectl label node worker-mem-01 workload-tier=memory-optimized
kubectl label node worker-cpu-01 workload-tier=compute-optimized
~~~

Sau đó workload chọn nhóm phù hợp:

~~~yaml
spec:
  nodeSelector:
    workload-tier: memory-optimized
  containers:
    - name: analytics
      image: registry.example.com/data/analytics:v1.4.0
      resources:
        requests:
          cpu: "1"
          memory: 8Gi
        limits:
          cpu: "2"
          memory: 12Gi
~~~

Label chọn loại node; **resources.requests** vẫn cần khai báo lượng CPU và bộ nhớ mà workload yêu cầu. Scheduler đối chiếu requests với tài nguyên allocatable còn lại trên node. Một node có label memory-optimized nhưng đã hết bộ nhớ khả dụng vẫn không thể nhận Pod.

Không nên dùng label như memory-optimized thay thế cho khai báo requests. Label mô tả nhóm máy; requests mô tả lượng tài nguyên Pod cần.

### GPU và tài nguyên thiết bị

Để chạy workload GPU, cần có phần cứng GPU, driver, device plugin hoặc cơ chế cấp phát thiết bị phù hợp. Device plugin đăng ký extended resource với kubelet để tài nguyên thiết bị xuất hiện trong capacity/allocatable của node. Workload phải yêu cầu tài nguyên thiết bị, thường thông qua **limits**.

Ví dụ sau chọn node có label GPU và yêu cầu một GPU NVIDIA:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-inference
spec:
  nodeSelector:
    accelerator: nvidia-gpu
  containers:
    - name: inference
      image: registry.example.com/ml/inference:v3.2.0
      resources:
        limits:
          nvidia.com/gpu: 1
~~~

Label **accelerator=nvidia-gpu** giúp chọn đúng nhóm node. Trường **nvidia.com/gpu: 1** yêu cầu scheduler cấp một đơn vị tài nguyên GPU được device plugin quảng bá. Chỉ có label mà không khai báo tài nguyên GPU sẽ không đặt trước thiết bị; ngược lại, khai báo extended resource nhưng không có node quảng bá tài nguyên đó thì Pod không được lập lịch.

Tên extended resource phụ thuộc device plugin hoặc hệ thống cấp phát thiết bị. Cần kiểm tra node capacity và allocatable trước khi triển khai:

~~~bash
kubectl describe node <gpu-node>
kubectl get nodes -o custom-columns=NAME:.metadata.name,ALLOCATABLE:.status.allocatable
~~~

### Phân biệt label, resource request và taint

Ba cơ chế này giải quyết ba câu hỏi khác nhau:

- **Label và nodeSelector/affinity:** workload có thể hoặc nên chạy trên loại node nào?
- **Resource requests/limits:** workload cần bao nhiêu CPU, bộ nhớ hoặc thiết bị?
- **Taint và toleration:** node có từ chối workload thông thường hay chỉ cho workload được phép chạy trên đó?

Ví dụ, một node GPU có thể mang label **accelerator=nvidia-gpu** để workload GPU chọn được node, đồng thời có taint **dedicated=gpu:NoSchedule** để workload thông thường không bị xếp vào node đó. Pod GPU cần cả node affinity hoặc nodeSelector lẫn toleration tương ứng. Toleration chỉ cho phép Pod được xem xét trên node có taint; nó không tự buộc Pod chạy trên node đó.

~~~yaml
spec:
  nodeSelector:
    accelerator: nvidia-gpu
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
  containers:
    - name: inference
      image: registry.example.com/ml/inference:v3.2.0
      resources:
        limits:
          nvidia.com/gpu: 1
~~~

Taint **NoSchedule** ngăn Pod không có toleration phù hợp được lập lịch lên node. **PreferNoSchedule** thể hiện ưu tiên tránh node đó, còn **NoExecute** có thể khiến Pod đang chạy bị loại khỏi node nếu không có toleration phù hợp và thời gian dung thứ không cho phép. Cần thiết kế taint/toleration có chủ đích để tránh workload bị dồn vào node chuyên dụng ngoài dự kiến.

## Bảo vệ label dùng cho ràng buộc tin cậy

Một số label chỉ mô tả hiệu năng, nhưng một số khác biểu thị yêu cầu bảo mật hoặc tuân thủ, chẳng hạn node đã được kiểm soát truy cập, có phần cứng bảo mật hoặc thuộc miền xử lý dữ liệu nhạy cảm. Nếu người dùng hoặc kubelet trên node có thể tự gắn các label này, workload nhạy cảm có thể bị lập lịch sai nơi.

Với label mang ý nghĩa bảo mật, cần kiểm soát ai được cập nhật node và cân nhắc dùng admission plugin **NodeRestriction** cùng Node authorizer. Kubernetes hỗ trợ một dạng label có miền **node-restriction.kubernetes.io** để quản trị viên đánh dấu thuộc tính mà kubelet không được tự sửa khi cơ chế bảo vệ tương ứng được bật. Ví dụ:

~~~yaml
metadata:
  labels:
    corp.example.node-restriction.kubernetes.io/secure-workload: "true"
~~~

Pod có thể yêu cầu label này bằng node affinity hoặc nodeSelector. Tuy nhiên, chỉ dùng tên label có vẻ đặc biệt không tạo ra bảo vệ tự động. Cần bật và kiểm tra Node authorizer, NodeRestriction, quyền RBAC và quy trình gắn nhãn từ phía quản trị đáng tin cậy.

## Theo dõi và chẩn đoán Pod không được lập lịch

Khi ràng buộc node không khớp, Pod thường ở trạng thái **Pending**. Event **FailedScheduling** thường nêu lý do như không node nào khớp selector, không thỏa node affinity, thiếu CPU/memory hoặc bị taint mà Pod không có toleration.

Quy trình kiểm tra:

1. Xem Pod và node được chọn hay chưa.
2. Đọc event để biết scheduler loại node vì điều kiện nào.
3. Kiểm tra label thực tế trên node và giá trị mà manifest yêu cầu.
4. Kiểm tra requests, allocatable và tài nguyên đã được cấp phát.
5. Kiểm tra taints trên node và tolerations trong Pod.
6. Kiểm tra các ràng buộc khác như volume topology, topology spread hoặc policy của cluster.

Các lệnh hữu ích:

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,workload-tier,accelerator
kubectl describe node <node-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Ví dụ, manifest yêu cầu **workload-tier=memory-optimized** nhưng node thực tế được gắn **workload-tier=memory**. Hai giá trị này không khớp, dù node có thể có nhiều RAM. Cần sửa label hoặc manifest theo quy ước đã thống nhất, sau đó để scheduler thử lập lịch lại. Không nên thêm label tùy tiện chỉ để làm Pod chạy nếu node không thật sự có đặc tính mà label đại diện.

Một Pod đã được lập lịch sẽ không tự bị di chuyển chỉ vì label node thay đổi, do các điều kiện **IgnoredDuringExecution** không áp dụng lại cho Pod đang chạy. Nếu cần chuyển workload khỏi node không còn đạt yêu cầu, phải dùng quy trình chủ động như cập nhật workload, drain node hoặc thay thế Pod sau khi đánh giá ảnh hưởng.

## Thực hành: chọn node cho ba loại workload

Giả sử cluster có ba nhóm node:

| Nhóm node | Label | Năng lực chính | Workload phù hợp |
| --- | --- | --- | --- |
| Node phổ thông | **workload-tier=general** | CPU và bộ nhớ cân bằng | API web, dịch vụ nền |
| Node bộ nhớ lớn | **workload-tier=memory-optimized** | RAM lớn | Báo cáo, xử lý dữ liệu trong bộ nhớ |
| Node GPU | **accelerator=nvidia-gpu** | GPU được device plugin quảng bá | Inference, huấn luyện mô hình |

Nhóm vận hành gắn nhãn node theo cấu hình node pool, kiểm tra **capacity** và **allocatable**, rồi khai báo ràng buộc cho từng workload. API web có thể không cần nodeSelector. Tác vụ báo cáo có thể yêu cầu memory-optimized và requests bộ nhớ phù hợp. Inference yêu cầu label GPU, extended resource và toleration nếu node GPU có taint chuyên dụng.

Sau khi triển khai, nhóm kiểm tra Pod có được gán node đúng nhóm hay không, theo dõi tài nguyên thực tế và event scheduling. Nếu workload không tìm được node, cần xác định ràng buộc nào quá chặt, tài nguyên nào thiếu hoặc label nào chưa được gắn đúng. Việc nới điều kiện phải dựa trên khả năng tương thích thực tế của ứng dụng.

## Nguyên tắc khi thiết kế ràng buộc node

- Dùng label chuẩn cho hệ điều hành, kiến trúc, vùng và loại máy khi có thể.
- Dùng label tùy chỉnh có quy ước ổn định cho node pool hoặc năng lực chuyên biệt.
- Chọn nodeSelector cho điều kiện khớp chính xác; dùng node affinity khi cần nhiều giá trị, điều kiện phức tạp hoặc mức ưu tiên.
- Dùng điều kiện required cho yêu cầu tương thích bắt buộc và preferred cho lựa chọn tối ưu nhưng có thể thay thế.
- Kết hợp label với requests/limits để scheduler kiểm tra cả loại node và lượng tài nguyên cần thiết.
- Với GPU hoặc thiết bị đặc biệt, yêu cầu extended resource do device plugin quảng bá; label chỉ dùng để chọn nhóm node.
- Dùng taint/toleration khi cần giữ node chuyên dụng khỏi workload không liên quan; nhớ rằng toleration không tự chọn node.
- Kiểm soát quyền gắn nhãn, nhất là label biểu thị mức độ tin cậy hoặc tuân thủ.
- Theo dõi event FailedScheduling và kiểm tra label thực tế trước khi thay đổi manifest.

Nhãn node cung cấp cách mô tả năng lực và thuộc tính của máy trong cluster. nodeSelector và node affinity chuyển những thuộc tính đó thành điều kiện lập lịch; requests bảo đảm workload yêu cầu lượng tài nguyên phù hợp; taints và tolerations hỗ trợ bảo vệ node chuyên dụng. Khi phối hợp đúng các cơ chế này, workload được đặt lên node tương thích với hệ điều hành, kiến trúc và phần cứng mà ứng dụng cần.
