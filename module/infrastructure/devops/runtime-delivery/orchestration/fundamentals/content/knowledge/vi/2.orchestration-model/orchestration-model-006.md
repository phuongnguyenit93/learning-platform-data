# Phân biệt quản lý một tiến trình với quản lý một nhóm bản sao

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, người học cần hiểu cách nền tảng điều phối duy trì workload theo trạng thái mong muốn trên cluster. Một khác biệt nền tảng là quản lý một tiến trình trên một máy và quản lý nhiều bản sao của một ứng dụng trên nhiều node là hai bài toán có phạm vi khác nhau. Bài toán thứ nhất tập trung vào việc khởi chạy, giám sát và dừng một đơn vị thực thi. Bài toán thứ hai còn phải quyết định số bản sao, vị trí chạy, cách phát hiện và phân phối lưu lượng, cách thay thế bản sao lỗi và cách cập nhật cả nhóm.

Hai cách quản lý có thể cùng xuất hiện trong một hệ thống. Trên mỗi node, hệ điều hành và container runtime vẫn quản lý tiến trình, container. Ở cấp cluster, Kubernetes điều phối các Pod để toàn bộ ứng dụng đạt số lượng và trạng thái mà người vận hành khai báo.

## 1. Một tiến trình là một đơn vị thực thi; một nhóm bản sao là một dịch vụ cần duy trì

Một tiến trình là một chương trình đang thực thi với không gian bộ nhớ, luồng, tài nguyên và trạng thái riêng. Trên một máy Linux, người quản trị có thể dùng `systemd` để khởi chạy một dịch vụ khi máy khởi động, theo dõi tiến trình chính, ghi log và khởi động lại dịch vụ khi tiến trình kết thúc bất thường. Một tiến trình cũng có thể tạo thêm tiến trình con hoặc nhiều worker; do đó, “quản lý một tiến trình” ở đây nói về một đơn vị dịch vụ được quản lý trên một máy, không khẳng định chương trình chỉ có đúng một PID.

Ví dụ, một máy chủ có thể chạy một tiến trình web bằng một service unit. Nếu tiến trình bị dừng, systemd có thể khởi động lại nó theo chính sách đã cấu hình. Cơ chế này giải quyết việc duy trì dịch vụ trên chính máy đó. Nó không tự quyết định nên chuyển dịch vụ sang máy khác khi máy chủ hỏng, tạo thêm bản sao trên các node khác hay phân phối yêu cầu giữa nhiều bản sao.

Với một nhóm bản sao, câu hỏi thay đổi. Người vận hành có thể yêu cầu ba bản sao của dịch vụ web luôn sẵn sàng. Mỗi bản sao là một Pod có thể được lập lịch trên một node khác nhau. Nếu một Pod biến mất, controller tạo Pod thay thế; nếu tải tăng, hệ thống có thể tăng số bản sao; nếu phiên bản mới được phát hành, các bản sao được cập nhật theo chiến lược rollout. Service cung cấp điểm truy cập ổn định để client không phải biết địa chỉ của từng Pod.

```mermaid
flowchart TB
    subgraph HOST[Quản lý đơn vị dịch vụ trên một máy]
        S[systemd hoặc supervisor] --> P[Tiến trình dịch vụ]
        P --> R[Khởi động lại khi cần]
    end
    subgraph CLUSTER[Điều phối nhóm bản sao trên cluster]
        D[Deployment: replicas = 3] --> RS[ReplicaSet]
        RS --> A[Pod A]
        RS --> B[Pod B]
        RS --> C[Pod C]
        V[Service] --> A
        V --> B
        V --> C
        RS -. đối chiếu và thay thế .-> RS
    end
```

Sơ đồ nhấn mạnh phạm vi quản lý. Supervisor trên máy chủ chăm sóc đơn vị dịch vụ cục bộ. Deployment và ReplicaSet điều phối tập Pod trong cluster; từng Pod vẫn cần kubelet và container runtime trên node để thực thi.

## 2. Quản lý một tiến trình trên một máy

Khi quản lý một tiến trình, người vận hành thường quan tâm đến các việc sau:

- Chọn chương trình, tham số dòng lệnh, biến môi trường và thư mục làm việc.
- Khởi chạy tiến trình theo thứ tự phụ thuộc cần thiết.
- Theo dõi tiến trình còn chạy hay đã thoát, thu thập log và mã thoát.
- Khởi động lại khi tiến trình kết thúc theo chính sách.
- Gửi tín hiệu dừng và cho chương trình thời gian giải phóng tài nguyên.
- Giới hạn quyền truy cập, CPU, bộ nhớ và các tài nguyên của máy.

Ví dụ một service unit tối giản của systemd:

```ini
[Unit]
Description=Example web service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=webapp
ExecStart=/opt/web/bin/server --port 8080
Restart=on-failure
RestartSec=3
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
```

`ExecStart` chỉ ra chương trình cần chạy; `Restart=on-failure` yêu cầu systemd khởi động lại khi dịch vụ kết thúc do lỗi; `TimeoutStopSec` đặt thời gian chờ khi dừng. Cấu hình này giúp một máy duy trì dịch vụ cục bộ. Nếu máy mất điện hoặc hỏng phần cứng, service unit trên máy đó không thể tự chuyển tiến trình sang một máy khác.

Container runtime cũng có cơ chế giám sát vòng đời container trên một node. Chẳng hạn, một container có tiến trình chính kết thúc thì runtime và chính sách restart có thể quyết định có khởi động lại container hay không. Tuy vậy, restart container trên cùng node vẫn là xử lý cục bộ. Việc chọn node khác, duy trì nhiều bản sao và công bố các bản sao thành một dịch vụ là trách nhiệm của lớp điều phối.

## 3. Quản lý một nhóm bản sao trên cluster

Trong Kubernetes, người vận hành thường mô tả trạng thái mong muốn bằng một tài nguyên workload. Với ứng dụng web stateless, `Deployment` là lựa chọn phổ biến. Trường `spec.replicas` khai báo số Pod mong muốn. Deployment controller quản lý ReplicaSet; ReplicaSet controller đảm bảo số Pod phù hợp với yêu cầu.

Ví dụ, `replicas: 3` yêu cầu cluster duy trì ba Pod phù hợp với selector. Người vận hành không cần tự chọn tên từng Pod hay gán Pod vào từng node. Scheduler chọn node đáp ứng requests và các ràng buộc placement; kubelet trên node được chọn yêu cầu container runtime khởi chạy container.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Trong ví dụ này, ba Pod là ba bản sao độc lập của cùng một mẫu Pod. Mỗi Pod có địa chỉ mạng và vòng đời riêng. Pod có thể bị tạo lại với tên và địa chỉ IP khác; client không nên lưu cố định địa chỉ IP của Pod. Selector trong Deployment phải khớp với nhãn của Pod template để ReplicaSet nhận diện đúng các Pod thuộc workload.

`replicas: 3` là trạng thái mong muốn, không phải cam kết rằng mọi thời điểm đều có đúng ba Pod đang phục vụ. Pod có thể đang Pending, khởi động, chưa Ready hoặc bị thay thế. Trạng thái cần theo dõi gồm số replica mong muốn, số replica hiện tại, số replica đã sẵn sàng và số replica khả dụng.

## 4. Khác biệt nằm ở phạm vi và trách nhiệm

| Khía cạnh | Quản lý một tiến trình trên một máy | Điều phối một nhóm bản sao trên cluster |
|---|---|---|
| Đơn vị quản lý | Một dịch vụ hoặc tiến trình trên host | Workload và tập Pod phù hợp với selector |
| Phạm vi | Một hệ điều hành hoặc node | Nhiều node trong cluster |
| Số lượng | Thường cấu hình một instance dịch vụ tại host | Khai báo số replica mong muốn và điều chỉnh theo tải |
| Khởi chạy | Supervisor hoặc service manager chạy chương trình | Controller tạo Pod; scheduler chọn node; kubelet khởi chạy container |
| Khi tiến trình lỗi | Có thể restart tiến trình/container trên host | Có thể restart container hoặc tạo Pod thay thế tùy loại lỗi và controller |
| Khi node hỏng | Dịch vụ trên node đó bị ảnh hưởng | Pod có thể được tạo lại trên node khác nếu cluster còn khả năng đáp ứng |
| Truy cập | Client thường kết nối đến địa chỉ hoặc cổng của host | Service cung cấp địa chỉ ổn định cho các Pod backend |
| Mở rộng | Thường tăng tài nguyên hoặc cấu hình thêm instance thủ công | Tăng replica thủ công hoặc dùng HPA dựa trên metric |
| Cập nhật | Thay chương trình và restart theo quy trình của host | Rollout giữa ReplicaSet và Pod theo chiến lược Deployment |
| Dữ liệu | Có thể nằm trên filesystem cục bộ của host | Cần thiết kế volume và mô hình dữ liệu phù hợp với nhiều Pod |

Điểm khác biệt quan trọng là điều phối nhóm bản sao phải quản lý quan hệ giữa các instance. Một tiến trình đơn lẻ có thể chạy tốt nhưng cả dịch vụ vẫn lỗi nếu không có cơ chế chọn backend, phân phối yêu cầu, phát hiện bản sao không sẵn sàng hoặc xử lý thay đổi số lượng Pod.

## 5. Một bản sao không đồng nghĩa với một tiến trình hoặc một container

Khi đọc manifest Kubernetes, cần phân biệt ba khái niệm:

- **Container:** môi trường thực thi một hoặc nhiều tiến trình, được cô lập theo cấu hình của runtime và hệ điều hành. Tiến trình chính thường chạy với PID 1 trong namespace của container; chương trình vẫn có thể tạo tiến trình con và nhiều luồng.
- **Pod:** đơn vị nhỏ nhất Kubernetes lập lịch. Một Pod có thể chứa một container hoặc nhiều container phối hợp chặt chẽ, chia sẻ network namespace và có thể cùng mount volume.
- **Replica:** một bản thể của workload theo mẫu Pod. Với Deployment, mỗi replica thường tương ứng với một Pod độc lập.

Vì vậy, ba replica của Deployment thường là ba Pod, không phải ba luồng trong cùng một tiến trình và cũng không nhất thiết là ba container tổng cộng. Nếu mỗi Pod có một container ứng dụng và một sidecar, ba replica có thể tạo ra sáu container. Sidecar có thể hỗ trợ proxy, đồng bộ chứng thư hoặc thu thập log, nhưng nên đặt chung Pod khi chúng cần chia sẻ vòng đời hoặc tài nguyên Pod.

Mô hình replica phù hợp khi mỗi bản sao có thể xử lý yêu cầu tương đối độc lập. Nếu ứng dụng chỉ chạy một tiến trình đơn luồng, tăng số replica tạo thêm các instance của ứng dụng; điều đó không tự biến một request đang chạy thành công việc song song. Tăng replica cải thiện khả năng xử lý tổng thể khi có nhiều request độc lập, đồng thời có thể tăng khả năng chịu lỗi nếu các bản sao được phân bố hợp lý.

## 6. Service biến nhiều Pod thành một điểm truy cập ổn định

Khi Pod được tạo lại, địa chỉ IP của nó có thể thay đổi. Nếu client kết nối trực tiếp đến từng Pod, client phải tự cập nhật danh sách địa chỉ và xử lý Pod biến mất. Kubernetes `Service` giải quyết phần lớn sự phức tạp này bằng một tên và địa chỉ ổn định, cùng selector để xác định các Pod backend.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app.kubernetes.io/name: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Service chọn các Pod có nhãn phù hợp. Kubernetes duy trì EndpointSlice để biểu diễn các địa chỉ backend và điều kiện endpoint. Readiness probe cho phép kubelet xác định Pod có sẵn sàng phục vụ hay không; endpoint chưa sẵn sàng thường không được dùng cho lưu lượng thông thường của Service. DNS trong cluster cho phép client tìm Service bằng tên `catalog-api` trong namespace tương ứng.

Service không tạo thêm bản sao và không tự sửa lỗi ứng dụng. Nó cung cấp lớp truy cập ổn định tới các backend mà selector tìm được. Việc tạo, thay thế và điều chỉnh số Pod thuộc về workload controller hoặc autoscaler. Đường truy cập từ bên ngoài cluster có thể cần thêm Ingress, Gateway hoặc LoadBalancer Service.

## 7. Controller duy trì số bản sao bằng vòng lặp đối chiếu

Kubernetes sử dụng mô hình khai báo. Controller liên tục so sánh trạng thái mong muốn với trạng thái thực tế rồi thực hiện thay đổi cần thiết. Với Deployment có ba replica, một chu kỳ đơn giản có thể diễn ra như sau:

1. Người vận hành khai báo Deployment với `replicas: 3`.
2. API Server xác thực và lưu tài nguyên.
3. Deployment controller tạo ReplicaSet tương ứng với Pod template.
4. ReplicaSet controller tạo Pod cho đến khi đạt số lượng mong muốn.
5. Scheduler chọn node cho từng Pod chưa được gán node.
6. Kubelet trên node khởi chạy container và theo dõi trạng thái.
7. Readiness probe xác định Pod đã có thể nhận lưu lượng hay chưa.
8. Nếu một Pod bị xóa, ReplicaSet nhận thấy số lượng thực tế thấp hơn mong muốn và tạo Pod thay thế.

```mermaid
flowchart TD
    A[Desired replicas = 3] --> B[ReplicaSet quan sát Pod hiện có]
    B --> C{Số Pod phù hợp?}
    C -->|Ít hơn 3| D[Tạo Pod mới]
    C -->|Nhiều hơn 3| E[Giảm Pod dư]
    C -->|Đúng 3| F[Tiếp tục theo dõi]
    D --> G[Scheduler và kubelet đưa Pod vào chạy]
    G --> B
    E --> B
    F --> B
```

Vòng lặp này giúp hệ thống tự điều chỉnh khi trạng thái thay đổi. Tuy nhiên, controller chỉ có thể làm những gì tài nguyên và chính sách cho phép. Nếu không node nào đủ CPU hoặc bộ nhớ, Pod có thể Pending. Nếu image không tải được, container không thể khởi chạy. Nếu ứng dụng không đạt readiness, Pod có thể chạy nhưng chưa được Service đưa vào phục vụ.

## 8. Tự phục hồi và khả năng chịu lỗi

Quản lý một tiến trình thường khôi phục bằng cách restart tiến trình trên cùng host. Điều phối nhóm bản sao có thêm khả năng thay thế một Pod và phân bố bản sao qua các node. Hai cơ chế có thể cùng hoạt động:

- Nếu tiến trình trong container thoát, kubelet xử lý restart theo `restartPolicy` của Pod.
- Nếu Pod bị xóa trong khi ReplicaSet vẫn yêu cầu ba bản sao, ReplicaSet tạo Pod mới.
- Nếu node gặp sự cố, Kubernetes cần phát hiện node không sẵn sàng; sau các bước xử lý node và Pod liên quan, workload có thể được tạo lại ở node khác nếu đủ điều kiện.
- Nếu một Pod không đạt readiness, Service ngừng đưa lưu lượng thông thường đến endpoint đó trong khi controller tiếp tục duy trì số bản sao.

Tạo lại Pod không có nghĩa là khôi phục trạng thái trong bộ nhớ của tiến trình cũ. Session, file tạm và dữ liệu chỉ tồn tại trong filesystem của container có thể mất. Nếu ứng dụng cần lưu trạng thái, cần dùng cơ chế lưu trữ phù hợp hoặc thiết kế để trạng thái được quản lý bởi một hệ thống bên ngoài. Cũng cần phân bố replica qua node hoặc zone khác nhau; đặt cả ba Pod trên một node khiến một lỗi node có thể ảnh hưởng toàn bộ bản sao.

Các ràng buộc như Pod anti-affinity và topology spread constraints có thể giúp phân tán replica. Nhưng phân tán chỉ có tác dụng khi cluster có đủ node và các miền lỗi thực sự độc lập. Tự phục hồi ở tầng điều phối cũng không thay thế backup, replication dữ liệu hay cơ chế khôi phục của ứng dụng.

## 9. Mở rộng số bản sao và giới hạn của việc scale

Khi tải tăng, người vận hành có thể thay đổi `spec.replicas`. Horizontal Pod Autoscaler (HPA) có thể tự điều chỉnh số replica dựa trên CPU, bộ nhớ hoặc metric tùy chỉnh. Để HPA tính mức sử dụng CPU theo tỷ lệ request, container cần khai báo CPU request phù hợp và cluster phải cung cấp metric cần thiết.

Tăng replica chỉ có ích khi ứng dụng có thể xử lý nhiều instance. Một ứng dụng stateless thường dễ mở rộng theo chiều ngang vì mỗi Pod có thể nhận request mà không phụ thuộc bộ nhớ của Pod khác. Nếu ứng dụng lưu session cục bộ hoặc ghi vào một file cục bộ, cần chuyển trạng thái sang kho dùng chung, database hoặc cơ chế session phù hợp trước khi tăng số bản sao.

HPA điều chỉnh số Pod, không tự tạo năng lực tính toán vô hạn. Nếu cluster hết tài nguyên, Pod mới có thể Pending. Cluster Autoscaler hoặc cơ chế tương đương có thể bổ sung node nếu được cài đặt và cấu hình. Giới hạn quota, dung lượng vùng, tốc độ khởi tạo node và giới hạn của hệ thống phụ thuộc đều ảnh hưởng đến kết quả mở rộng.

Không phải mọi workload đều nên tăng replica tùy ý. Một tác vụ batch có điểm bắt đầu và kết thúc thường phù hợp với `Job` hoặc `CronJob`. Một agent cần chạy trên mỗi node phù hợp với `DaemonSet`. Một dịch vụ cần định danh và volume ổn định cho từng bản sao có thể phù hợp với `StatefulSet`. Chọn đúng loại workload quan trọng hơn việc chỉ tăng một con số replica.

## 10. Nhóm bản sao có trạng thái cần mô hình riêng

Với ứng dụng stateless, các Pod thường có thể thay thế lẫn nhau. Với database hoặc workload có trạng thái, mỗi bản sao có thể cần định danh ổn định, volume riêng và thứ tự khởi chạy hoặc kết thúc. `StatefulSet` hỗ trợ định danh mạng ổn định và gắn PersistentVolumeClaim theo từng ordinal của Pod.

StatefulSet không tự giải quyết tính nhất quán dữ liệu. Nếu có ba database replica, ứng dụng hoặc database engine vẫn phải quản lý replication, bầu chọn primary, quorum, đồng bộ log và khôi phục sau lỗi. Ba Pod cùng mount một volume cũng không mặc nhiên an toàn cho nhiều writer; khả năng truy cập phụ thuộc loại volume và hệ thống lưu trữ. Mô hình lưu trữ và giao thức của ứng dụng cần phù hợp với số bản sao.

Đối với dịch vụ stateless, cách tiếp cận phổ biến là lưu trạng thái phiên và dữ liệu nghiệp vụ trong database hoặc dịch vụ lưu trữ riêng. Các replica của API có thể thay thế lẫn nhau, còn hệ thống dữ liệu quản lý độ bền và tính nhất quán theo thiết kế của nó.

## 11. Rollout: thay đổi một nhóm bản sao

Khi Pod template của Deployment thay đổi, chẳng hạn image chuyển từ `2.1.0` sang `2.2.0`, Deployment controller tạo ReplicaSet mới. Chiến lược `RollingUpdate` tăng dần Pod mới và giảm dần Pod cũ theo `maxSurge` và `maxUnavailable`. Readiness probe giúp Deployment xác định Pod mới đã sẵn sàng trước khi tiếp tục rollout.

Đối với một tiến trình đơn lẻ trên host, cập nhật thường là thay chương trình rồi restart dịch vụ; nếu chỉ có một instance, có thể có khoảng thời gian không phục vụ. Với nhóm replica, rollout có thể duy trì một phần bản sao cũ đang phục vụ trong khi bản sao mới khởi động. Tuy nhiên, không có gì bảo đảm rollout luôn không gián đoạn: ứng dụng cần tương thích giữa các phiên bản, đủ tài nguyên để chạy đồng thời Pod cũ và mới, probe chính xác và quy trình migration dữ liệu an toàn.

Các lệnh sau giúp theo dõi thay đổi:

```bash
kubectl get deployment catalog-api
kubectl get replicasets -l app.kubernetes.io/name=catalog-api
kubectl get pods -l app.kubernetes.io/name=catalog-api -o wide
kubectl rollout status deployment/catalog-api
kubectl rollout history deployment/catalog-api
```

Rollback Deployment khôi phục Pod template về revision trước, nhưng không tự đảo ngược các thay đổi dữ liệu mà phiên bản mới đã thực hiện. Vì thế, thay đổi schema và dữ liệu cần có kế hoạch tương thích ngược hoặc phục hồi riêng.

## 12. Thực hành quan sát khác biệt

Với một workload tên `catalog-api`, các lệnh sau cho biết trạng thái của từng lớp:

```bash
# Trạng thái mong muốn và khả dụng của Deployment
kubectl get deployment catalog-api

# ReplicaSet do Deployment quản lý
kubectl get rs -l app.kubernetes.io/name=catalog-api

# Các Pod và node đang chạy chúng
kubectl get pods -l app.kubernetes.io/name=catalog-api -o wide

# Service và các backend được công bố
kubectl get service catalog-api
kubectl get endpointslice

# Lý do Pod chưa được lập lịch hoặc chưa sẵn sàng
kubectl describe pod <pod-name>

# Log của container trong một Pod
kubectl logs <pod-name> --all-containers=true

# Theo dõi rollout
kubectl rollout status deployment/catalog-api
```

Khi đọc kết quả, hãy tách biệt số replica mong muốn, số Pod tồn tại, số Pod Ready và số endpoint sẵn sàng. Ví dụ, Deployment yêu cầu ba replica nhưng chỉ có hai Pod Ready: có thể Pod thứ ba đang Pending vì thiếu tài nguyên, đang tải image, crash hoặc chưa đạt readiness. Nếu có ba Pod Ready nhưng client vẫn không gọi được, hãy kiểm tra Service selector, EndpointSlice, DNS, NetworkPolicy và đường truy cập phía trước Service.

Một cách kiểm tra tư duy là hỏi: “Nếu một tiến trình thoát thì ai khởi động lại? Nếu cả Pod biến mất thì ai tạo Pod thay thế? Nếu node biến mất thì workload có thể chạy ở đâu? Client tìm bản sao đang sẵn sàng bằng cách nào?” Các câu hỏi lần lượt dẫn đến kubelet/runtime, ReplicaSet, scheduler cùng các controller liên quan, và Service/DNS.

## 13. Những điểm cần nắm vững

- Service manager như systemd quản lý một đơn vị dịch vụ trên host; nó không tự điều phối workload qua nhiều node.
- Kubernetes quản lý workload theo trạng thái mong muốn. Deployment và ReplicaSet duy trì nhóm Pod; scheduler chọn node; kubelet và runtime thực thi container.
- Một replica thường là một Pod, không phải một luồng hay một tiến trình. Pod có thể chứa nhiều container phối hợp với nhau.
- Service cung cấp điểm truy cập ổn định đến nhóm Pod phù hợp; EndpointSlice phản ánh các backend và trạng thái endpoint.
- Tự phục hồi, mở rộng và rollout ở cấp cluster cần tài nguyên, probe, metric, chính sách placement và thiết kế ứng dụng phù hợp.
- Replica thay thế không tự mang theo bộ nhớ hoặc file tạm của Pod cũ. Workload có trạng thái cần volume và giao thức dữ liệu được thiết kế rõ ràng.
- StatefulSet, Job, CronJob và DaemonSet phục vụ những kiểu vòng đời khác nhau; không phải workload nào cũng là một Deployment với số replica tùy ý.

Khi phân biệt rõ phạm vi quản lý tiến trình với điều phối nhóm bản sao, người học có thể chọn đúng lớp để xử lý sự cố: restart một tiến trình, thay thế một Pod, điều chỉnh số replica, phân bố workload trên node hay sửa đường truy cập tới Service.
