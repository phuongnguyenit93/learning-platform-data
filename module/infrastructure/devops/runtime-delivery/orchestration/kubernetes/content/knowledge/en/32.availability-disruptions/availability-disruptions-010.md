# Diễn tập xóa Pod, drain node và gián đoạn phụ thuộc trong môi trường kiểm thử

> **Chương:** Khả dụng và gián đoạn
>
> **Phạm vi module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Mục tiêu của buổi diễn tập

Một workload có ba replica và một Service không mặc nhiên bảo đảm người dùng luôn nhận được phản hồi thành công. Khi Pod bị xóa, node được bảo trì hoặc dịch vụ phụ thuộc mất khả dụng, Kubernetes sẽ cố đưa **trạng thái tài nguyên** về trạng thái mong muốn; còn tính sẵn sàng của **luồng yêu cầu từ đầu đến cuối** phụ thuộc vào nhiều yếu tố khác: thời gian cập nhật EndpointSlice, readiness probe, thời gian dừng tiến trình, khả năng đặt Pod trên node còn lại, timeout và cách ứng dụng xử lý lỗi phụ thuộc.

Sau bài này, người học có thể:

1. Chuẩn bị môi trường thử nghiệm có nhiều replica, Service, readiness/liveness probe và PodDisruptionBudget (PDB).
2. Xóa một Pod thuộc Deployment và phân biệt việc thay Pod với mức gián đoạn mà client quan sát được.
3. Drain worker node bằng cơ chế eviction, kiểm tra PDB, dung lượng node còn lại và hoàn nguyên trạng thái schedulable.
4. Cố ý làm gián đoạn dịch vụ phụ thuộc, quan sát HTTP 5xx dù Pod ứng dụng vẫn `Ready`, rồi kiểm chứng quá trình hồi phục.
5. Ghi lại kết quả: số yêu cầu lỗi, thời gian phục hồi quan sát, trạng thái Pod/PDB/EndpointSlice và nguyên nhân nếu bài thử không đạt.

**Giới hạn an toàn:** Chỉ thực hiện trên cluster dùng riêng cho kiểm thử (ví dụ kind nhiều worker, k3d hoặc staging có node dành riêng), với namespace và tài nguyên có thể xóa. Không drain node dùng chung với workload thật, không xóa Pod có dữ liệu quan trọng và không dùng các tùy chọn cưỡng bức để “làm cho diễn tập chạy qua”. Phần drain yêu cầu quyền thao tác trên Node và eviction; nếu thiếu quyền, ghi nhận là giới hạn môi trường.

## 2. Tư duy đúng về ba loại gián đoạn

| Tình huống | Điều ta chủ động làm | Cơ chế Kubernetes liên quan | Câu hỏi cần kiểm chứng |
|---|---|---|---|
| Xóa Pod | `kubectl delete pod` một replica của Deployment | ReplicaSet tạo Pod thay thế; readiness và Service endpoints thay đổi | Các replica còn lại có phục vụ liên tục không? |
| Drain node | `kubectl drain` một node kiểm thử | Cordon node, Eviction API, PDB, scheduler và controller | Workload có di chuyển trong giới hạn ngân sách gián đoạn không? |
| Mất dịch vụ phụ thuộc | Scale Deployment phụ thuộc về 0 replica rồi phục hồi | Service không còn backend Ready; ứng dụng phía trước xử lý lỗi kết nối | Pod phía trước `Ready` có đồng nghĩa API của nó đang hoạt động không? |

Phân biệt quan trọng:

- **Voluntary disruption** là gián đoạn có chủ đích, ví dụ bảo trì bằng `kubectl drain`. PDB giới hạn số Pod có thể bị **evict** đồng thời qua Eviction API.
- **Involuntary disruption** là lỗi ngoài kế hoạch như node chết hoặc mất nguồn. PDB không thể ngăn sự cố này.
- **Xóa Pod trực tiếp** (`kubectl delete pod`) không đi qua Eviction API, vì vậy **không bị PDB chặn**. Nó thích hợp để thử khả năng tự phục hồi của controller và ứng dụng.
- **PDB không cấp thêm tài nguyên**: nếu không còn node đủ CPU/RAM hoặc Pod có ràng buộc affinity/volume không thỏa, eviction tiếp theo có thể bị chặn trong khi Pod thay thế chưa `Ready`.
- **Readiness không phải phép đo hành trình người dùng**. Probe có thể trả `200` nhưng API thực tế trả `502` khi upstream bị lỗi. Cần kết hợp probe với yêu cầu thử từ client.

## 3. Thiết kế lab

Lab gồm Deployment `frontend-demo` có **3 Pod**, Deployment `dependency-demo` có **2 Pod**, hai ClusterIP Service và hai PDB. Frontend sử dụng NGINX làm reverse proxy tới dịch vụ phụ thuộc. Đường dẫn `/healthz` chỉ kiểm tra tiến trình frontend, còn `/` là đường dẫn nghiệp vụ phải đi qua upstream.

```mermaid
flowchart LR
    C["Pod kiểm thử / HTTP client"] --> FS["Service frontend-demo"]
    FS --> F1["frontend Pod 1"]
    FS --> F2["frontend Pod 2"]
    FS --> F3["frontend Pod 3"]
    F1 --> DS["Service dependency-demo"]
    F2 --> DS
    F3 --> DS
    DS --> D1["dependency Pod 1"]
    DS --> D2["dependency Pod 2"]
    P1["PDB frontend: minAvailable 2"] -.-> F1
    P2["PDB dependency: minAvailable 1"] -.-> D1
```

**Điều kiện tiên quyết:** Có `kubectl` trỏ đến đúng cluster, quyền tạo namespace và các tài nguyên trong lab; cluster có ít nhất **2 worker node có thể nhận Pod** nếu muốn diễn tập drain. Nên dùng **3 worker node** để dành chỗ cho Pod kiểm thử và Pod thay thế. Chạy các lệnh shell bên dưới trong Bash/WSL; khi dùng PowerShell, chuyển cách đặt biến tương ứng. Các image trong ví dụ chỉ phục vụ lab; pipeline thực tế nên cố định image digest và kiểm soát nguồn image.

Kiểm tra context trước khi tạo tài nguyên:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
```

Nếu context trỏ đến cluster không được phép thử nghiệm, **dừng tại đây**.

### 3.1. Manifest thử nghiệm

Tạo file `availability-lab.yaml` trong thư mục làm việc riêng, với nội dung:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: availability-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-nginx
  namespace: availability-lab
data:
  default.conf: |
    server {
      listen 8080;
      access_log /dev/stdout;
      error_log /dev/stderr warn;

      # Chỉ kiểm tra tiến trình frontend, không gọi upstream.
      location = /healthz {
        default_type text/plain;
        return 200 "ok";
      }

      # Yêu cầu thực tế phải đi qua dịch vụ phụ thuộc.
      location / {
        proxy_pass http://dependency-demo:80;
        proxy_connect_timeout 1s;
        proxy_read_timeout 2s;
        proxy_send_timeout 2s;
      }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dependency-demo
  namespace: availability-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: dependency-demo
  template:
    metadata:
      labels:
        app: dependency-demo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: dependency-demo
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: dependency-demo
  namespace: availability-lab
spec:
  selector:
    app: dependency-demo
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-demo
  namespace: availability-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend-demo
  template:
    metadata:
      labels:
        app: frontend-demo
    spec:
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: frontend-demo
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - containerPort: 8080
          volumeMounts:
            - name: frontend-nginx
              mountPath: /etc/nginx/conf.d/default.conf
              subPath: default.conf
              readOnly: true
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
      volumes:
        - name: frontend-nginx
          configMap:
            name: frontend-nginx
---
apiVersion: v1
kind: Service
metadata:
  name: frontend-demo
  namespace: availability-lab
spec:
  selector:
    app: frontend-demo
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
  namespace: availability-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: frontend-demo
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: dependency-pdb
  namespace: availability-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: dependency-demo
```

Những lựa chọn cần hiểu trước khi chạy:

- `replicas: 3` và `minAvailable: 2` nghĩa là khi **cả ba frontend Pod đều Healthy/Ready**, PDB thường cho phép **một eviction tại một thời điểm**. Sau khi Pod thay thế `Ready`, ngân sách có thể tăng trở lại. Với upstream, ngân sách tương ứng là 1 trong 2 Pod.
- `topologySpreadConstraints` với `ScheduleAnyway` chỉ **ưu tiên** phân tán Pod theo hostname; không bảo đảm mỗi Pod ở một node. Phải kiểm tra vị trí thực tế trước khi drain.
- Readiness và liveness ở frontend đều gọi `/healthz`, không kiểm tra dependency. Đây là thiết kế có chủ đích để minh họa trường hợp Pod vẫn `Ready` nhưng hành trình người dùng đã lỗi.
- `preStop: sleep 5` tạo khoảng chờ khi Pod bắt đầu termination để endpoint được cập nhật; khoảng chờ này **không tự bảo đảm kết nối đang xử lý kết thúc êm**. Ứng dụng thực cần xử lý tín hiệu dừng và in-flight requests trong giới hạn `terminationGracePeriodSeconds`.
- `maxUnavailable: 0` điều khiển RollingUpdate của Deployment; nó không thay thế PDB trong thao tác drain. Chiến lược rolling update cũng không được đánh giá bằng thí nghiệm xóa Pod trực tiếp.

### 3.2. Triển khai và xác nhận baseline

```bash
export NS=availability-lab
kubectl apply -f availability-lab.yaml
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get deployment,pod,service,pdb -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo
```

Baseline đạt khi `frontend-demo` có `3/3` Pod Ready, `dependency-demo` có `2/2` Pod Ready, EndpointSlice của dependency có endpoint sử dụng được và hai PDB hiện ngân sách eviction phù hợp. Nếu Pod vẫn `Pending` hoặc `NotReady`, sửa lỗi scheduling, image pull, cấu hình hoặc probe **trước** khi diễn tập; kết quả từ baseline chưa khỏe mạnh sẽ rất khó giải thích.

## 4. Tạo điểm quan sát từ phía client

Mở một terminal riêng và gửi đều đặn yêu cầu HTTP **qua Service**. Ví dụ sau tạo Pod `probe` trong namespace lab, gọi `http://frontend-demo/` mỗi giây và in mã phản hồi. `000` đại diện cho trường hợp không nhận được HTTP status (lỗi kết nối, DNS hoặc timeout); mã `5xx` là phản hồi lỗi từ server/proxy.

```bash
kubectl -n "$NS" run probe \
  --image=curlimages/curl:8.11.1 \
  --restart=Never --rm -it \
  --command -- sh -c 'while :; do
    code=$(curl --silent --output /dev/null --write-out "%{http_code}" \
      --connect-timeout 1 --max-time 3 http://frontend-demo/ || true)
    if [ -z "$code" ]; then code=000; fi
    printf "%s  http=%s\n" "$(date -u +%FT%TZ)" "$code"
    sleep 1
  done'
```

Giữ terminal này mở và dùng terminal thứ hai để chạy `kubectl`. Dùng `Ctrl+C` sau khi hoàn tất để dừng Pod kiểm thử. Khi Pod `probe` đã chạy, ghi lại node chứa nó:

```bash
kubectl -n "$NS" get pods -o wide
```

**Quan trọng với bài drain:** Không chọn drain node đang chạy `probe`. Nếu probe bị evict giữa chừng, chuỗi đo sẽ mất dữ liệu và không thể kết luận dịch vụ có giữ được tính khả dụng hay không. Khi không thể bố trí probe trên node khác, sử dụng client kiểm thử độc lập ở node hoặc môi trường không bị tác động. Không dùng một phiên `kubectl port-forward` bám vào Pod bất kỳ làm bằng chứng duy nhất: phiên chuyển tiếp có thể đứt chỉ vì Pod được chọn bị thay thế.

Trước mỗi kịch bản, quan sát ít nhất 30–60 giây baseline với các mã `200` liên tục; ghi timestamp khi bắt đầu và kết thúc thao tác. Ở hệ thống thực, dùng công cụ load test hoặc synthetic monitor để lưu request count, latency và lỗi thay cho việc chỉ nhìn log terminal.

## 5. Kịch bản A — Xóa một Pod thuộc Deployment

**Giả thuyết:** Khi ba frontend Pod đều Ready, xóa một Pod sẽ khiến ReplicaSet tạo Pod mới. Service tiếp tục có các backend còn lại; client có thể không thấy lỗi, nhưng kết quả thực tế phải được đo.

Kiểm tra baseline và chọn **một Pod frontend**:

```bash
kubectl -n "$NS" get pods -l app=frontend-demo -o wide
kubectl -n "$NS" get pdb frontend-pdb -o wide
POD=$(kubectl -n "$NS" get pods -l app=frontend-demo \
  -o jsonpath='{.items[0].metadata.name}')
printf 'Pod duoc chon: %s\n' "$POD"
```

Trong khi terminal probe vẫn gửi yêu cầu, thực hiện:

```bash
kubectl -n "$NS" delete pod "$POD" --wait=false
kubectl -n "$NS" get pods -l app=frontend-demo -o wide
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get pdb frontend-pdb -o wide
```

Ghi nhận các hiện tượng:

1. Pod cũ chuyển sang `Terminating`; controller tạo Pod thay thế để phục hồi `replicas: 3`.
2. Pod thay thế có thể phải chờ `ContainerCreating`, kéo image hoặc scheduling trước khi `Ready`.
3. Service phải dừng lựa chọn Pod không còn sẵn sàng làm endpoint; độ trễ lan truyền và những request đang xử lý có thể làm xuất hiện lỗi ngắn.
4. PDB có thể thay đổi `CURRENT HEALTHY` hoặc `DISRUPTIONS ALLOWED`, nhưng **không phải PDB đã cấp phép việc xóa Pod**: thao tác `delete` bỏ qua Eviction API.

**Đánh giá:** Sau khi Deployment trở lại `3/3`, phân tích log probe trong cửa sổ diễn tập: có bao nhiêu `200`, `5xx`, `000` và thời gian phục hồi từ lúc bắt đầu xóa Pod? Nếu có lỗi, đối chiếu với sự kiện readiness và termination. Thử nghiệm thành công về **tự phục hồi controller** không đồng nghĩa tự động đạt mục tiêu **không mất request**.

## 6. Kịch bản B — Drain một worker node có Pod của lab

### 6.1. Điều kiện trước khi drain

`kubectl drain` trước hết đánh dấu node là unschedulable (cordon), sau đó yêu cầu evict các Pod có thể quản lý và chờ chúng kết thúc. Với cluster/API hỗ trợ Eviction API, thao tác eviction chịu ràng buộc PDB. Drain không phải sự mô phỏng chính xác việc node chết đột ngột: trong drain, kubelet và tiến trình thường vẫn có cơ hội shutdown có trật tự.

**Chỉ tiếp tục nếu** tất cả điều kiện sau đã đúng:

- Node đích thuộc cluster kiểm thử và được phép đưa ra khỏi lịch chạy; không chứa workload thật ngoài phạm vi cho phép.
- Có ít nhất một worker node khác `Ready`, schedulable và đủ CPU/RAM cho các Pod thay thế.
- Hai Deployment đã hồi phục đầy đủ sau kịch bản A; các PDB không ở trạng thái cạn ngân sách từ trước.
- Pod đo `probe` chạy ở node khác node sẽ drain, hoặc client đo đặt bên ngoài phạm vi node đó.
- Không có dữ liệu cục bộ cần giữ trên node đích; nếu drain bị chặn bởi Pod dùng `emptyDir` hoặc Pod không có controller, phải rà soát nguyên nhân.

Kiểm tra:

```bash
kubectl get nodes -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get pdb -o wide
```

Chọn tên node từ đầu ra trên, **không tự động chọn node đầu tiên**:

```bash
NODE="ten-worker-node-thu-nghiem"
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl describe node "$NODE"
```

Kiểm tra lại Pod của **mọi namespace** trên node. Trên node riêng cho lab, sự hiện diện của DaemonSet hệ thống có thể là bình thường; các workload không thuộc lab vẫn cần được xem xét. Nếu node đang chứa probe, hoặc có Pod của người khác mà bạn không được phép làm gián đoạn, hãy đổi node hoặc dừng bài drain.

### 6.2. Thực hiện drain, quan sát và uncordon

Chạy lệnh sau khi bắt đầu ghi nhận timestamp và theo dõi probe:

```bash
kubectl drain "$NODE" --ignore-daemonsets --timeout=5m
```

`--ignore-daemonsets` cho phép drain bỏ qua Pod do DaemonSet quản lý, **không** xóa các DaemonSet Pod. Không thêm `--disable-eviction` vì nó chuyển sang xóa Pod trực tiếp và có thể vượt qua bảo vệ PDB. Không thêm `--force`, `--grace-period=0` hoặc `--delete-emptydir-data` chỉ để vượt lỗi; mỗi cờ đó thay đổi mức độ an toàn và cần đánh giá riêng.

Trong terminal khác, quan sát:

```bash
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get pdb -o wide
kubectl get node "$NODE"
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Nếu drain thành công, node ở trạng thái không thể nhận Pod mới cho đến khi uncordon. **Luôn hoàn nguyên trạng thái node** sau khi hoàn tất kiểm tra, kể cả khi lệnh drain bị timeout hoặc bị ngắt:

```bash
kubectl uncordon "$NODE"
kubectl get node "$NODE"
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
```

`uncordon` làm node có thể được scheduler chọn trở lại, nhưng **không tự động chuyển Pod đã chạy ổn định từ node khác về node cũ**. Đây là hành vi bình thường.

### 6.3. Phân tích PDB và các tình huống drain bị chặn

Ở baseline, frontend có 3 Pod Ready và `minAvailable: 2`; upstream có 2 Pod Ready và `minAvailable: 1`. Khi một Pod đang bị evict hoặc Pod thay thế chưa Ready, ngân sách có thể về 0. Drain sẽ chờ thay vì tiếp tục evict Pod khiến số Pod Healthy xuống dưới ngưỡng được bảo vệ. Trạng thái thực tế được xem bằng:

```bash
kubectl -n "$NS" describe pdb frontend-pdb
kubectl -n "$NS" describe pdb dependency-pdb
kubectl -n "$NS" get pods -o wide
kubectl describe node "$NODE"
```

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý trong lab |
|---|---|---|
| `Cannot evict pod as it would violate the pod's disruption budget` | Không đủ Pod Healthy hoặc đã có eviction đang chờ | Kiểm tra `Ready`, PDB, sự kiện và đợi Pod thay thế khỏe mạnh; không vô hiệu hóa eviction |
| Pod mới `Pending` | Không đủ tài nguyên, node bị cordon, affinity/taint/volume constraints | Xem `kubectl describe pod` và điều kiện node; cấp đủ capacity hoặc giảm ràng buộc trong lab |
| Drain báo Pod không có controller | Pod đơn lẻ không được ReplicaSet/Deployment tạo lại | Xác minh quyền sở hữu Pod; bỏ thử nghiệm drain nếu không được phép xử lý |
| Drain báo dữ liệu `emptyDir` | Pod có dữ liệu cục bộ sẽ mất khi bị xóa | Kiểm tra tính có thể bỏ dữ liệu; không tự thêm cờ xóa dữ liệu |
| Probe ngắt log khi drain | Pod đo đã ở node bị drain | Phân loại kết quả là **không đủ bằng chứng**, bố trí client đo độc lập rồi thử lại |
| Request lỗi dù PDB cho phép eviction | Readiness/termination chưa khớp, upstream bị evict, client timeout hoặc thiếu endpoint | Đối chiếu log client, Pod events, EndpointSlice, PDB và số Pod Ready theo thời gian |

Khi có lỗi, ưu tiên khôi phục `uncordon` và bảo đảm các replica hoạt động trước khi chỉnh manifest hay chạy lại. Drain timeout **không** chứng minh Kubernetes hỏng: nhiều trường hợp đó là PDB hoặc scheduler đang chặn thao tác có nguy cơ vượt ngưỡng khả dụng.

## 7. Kịch bản C — Chủ động làm gián đoạn dịch vụ phụ thuộc

**Giả thuyết:** Khi `dependency-demo` không còn Pod Ready, `frontend-demo` vẫn có thể `3/3 Ready` nhờ health check cục bộ; tuy nhiên yêu cầu `GET /` qua frontend sẽ lỗi vì upstream không còn backend. Đây là cách kiểm thử **sự cố phụ thuộc** ở mức endpoint availability, chưa phải bài thử chèn độ trễ mạng, packet loss hoặc network partition.

Trước khi bắt đầu, bảo đảm không còn node bị cordon và hai Deployment đã Ready. Trong khi probe ghi nhận, scale upstream về 0:

```bash
kubectl -n "$NS" scale deployment/dependency-demo --replicas=0
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" get deployment,pod,pdb
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo -o yaml
kubectl -n "$NS" get pods -l app=frontend-demo
```

Kết quả kỳ vọng sau khi EndpointSlice được cập nhật:

- `dependency-demo` không còn Pod phục vụ và không còn endpoint Ready.
- `frontend-demo` vẫn có 3 Pod Ready, vì `/healthz` không kiểm tra upstream.
- HTTP client gọi `/` có thể nhận `502`/`503`/`504` hoặc `000` tùy đường đi mạng và cấu hình proxy. Với NGINX của lab, lỗi thường là `502`.
- Log frontend thể hiện lỗi kết nối tới upstream; sự cố không nhất thiết làm container restart.
- PDB upstream **không ngăn** thao tác scale Deployment về 0. PDB ràng buộc các eviction tự nguyện, không thay thế chính sách quản lý replicas.

Đối chiếu `Ready` với mã HTTP của client rồi khôi phục:

```bash
kubectl -n "$NS" scale deployment/dependency-demo --replicas=2
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" get pods -l app=dependency-demo -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo
kubectl -n "$NS" get pdb dependency-pdb -o wide
```

Đợi cho đến khi chuỗi HTTP `200` liên tục trở lại; ghi nhận thời gian từ thao tác khôi phục đến thời điểm có **ít nhất 5 lần gọi thành công liên tiếp**. Tiêu chí 5 lần chỉ là quy ước thực hành để tránh kết luận từ một phản hồi thành công đơn lẻ; hệ thống thật cần ngưỡng đo thích hợp hơn.

**Bài học thiết kế:** Nếu mọi frontend đều tự đánh `NotReady` chỉ vì chung một dependency đang lỗi, chúng có thể đồng loạt rút khỏi Service và làm mất cả những đường dẫn vẫn còn phục vụ được. Ngược lại, nếu readiness chỉ kiểm tra tiến trình, cần synthetic monitor và chỉ số lỗi theo endpoint để phát hiện suy giảm chức năng. Hãy quyết định theo mức độ thiết yếu của dependency, phạm vi ảnh hưởng, timeout, retry có giới hạn, circuit breaker, fallback và khả năng suy giảm có kiểm soát. Retry không giới hạn hoặc không có backoff có thể làm upstream vừa hồi phục bị quá tải.

## 8. Đo lường, đối chiếu sự kiện và tiêu chí đạt

### 8.1. Các tín hiệu nên thu thập

| Tầng quan sát | Chỉ số / dữ liệu | Ý nghĩa |
|---|---|---|
| Client / synthetic probe | Timestamp, tổng request, tỷ lệ `2xx`, `5xx`, timeout/`000`, latency p95/p99 nếu có | Xác nhận **người dùng** có bị gián đoạn |
| Deployment / ReplicaSet | `READY`, `AVAILABLE`, số Pod mong muốn và số Pod thực tế | Controller có phục hồi trạng thái mong muốn không |
| Pod / kubelet | Ready condition, restart count, reason, termination, events | Pod có được khởi tạo/dừng đúng cách không |
| Service / EndpointSlice | Số endpoint Ready, sự thay đổi khi Pod terminate hoặc upstream scale | Service có backend để định tuyến không |
| PDB / Node | `disruptionsAllowed`, `currentHealthy`, node `Ready` và `SchedulingDisabled` | Eviction có được bảo vệ và còn nơi đặt Pod không |
| Ứng dụng / dependency | Access/error log, dependency timeout/error rate, connection failures | Phân biệt lỗi ứng dụng với lỗi scheduler/controller |

Một số lệnh chẩn đoán dùng lại cho cả ba tình huống:

```bash
kubectl -n "$NS" get deploy,rs,pods,svc,pdb -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" logs -l app=frontend-demo --all-containers=true --prefix=true --tail=100
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=frontend-demo -o yaml
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo -o yaml
```

Trong stack giám sát thực tế có thể bổ sung các metric từ kube-state-metrics như trạng thái Pod Ready, replica sẵn sàng và ngân sách PDB, cùng request metrics từ ingress/service mesh/ứng dụng. NGINX trong manifest lab không tự cung cấp bộ metric Prometheus hoàn chỉnh; log curl của Pod probe chỉ là **phương pháp quan sát tối thiểu**.

### 8.2. Biến quan sát thành kết luận có thể kiểm chứng

Định nghĩa cho mỗi cửa sổ thử nghiệm:

```text
tỷ_lệ_thành_công = số_request_2xx / tổng_số_lần_thử
tỷ_lệ_lỗi       = (số_request_5xx + số_request_000 + các_lỗi_khác) / tổng_số_lần_thử
thời_gian_phục_hồi_quan_sát = thời_điểm_đạt_chuỗi_thành_công_ổn_định - thời_điểm_kích_hoạt/khôi_phục
```

Quy ước đếm tất cả các lần thử, gồm timeout và lỗi kết nối; nếu chỉ đếm các HTTP response nhận được, tỷ lệ thành công sẽ bị làm đẹp giả tạo. Khoảng thời gian phục hồi đo trong lab là **giá trị quan sát**, cần so với mục tiêu SLO/RTO đã thống nhất; bản thân nó không tự định nghĩa RTO của dịch vụ.

Ví dụ tiêu chí thực hành (điều chỉnh theo SLO và lượng request thực tế):

| Kịch bản | Tiêu chí kỳ vọng | Bằng chứng cần lưu |
|---|---|---|
| Baseline | Mọi Pod Ready; 30–60 request liên tiếp được `200` | Output `get deploy/pod/pdb` và log probe |
| Xóa 1 Pod frontend | Deployment tự về `3/3` trong thời hạn đặt trước; tổng lỗi client được đo và giải thích | Tên Pod cũ/mới, thời gian thay thế, tỷ lệ lỗi và events |
| Drain node | Drain hoàn tất nếu tài nguyên/PDB cho phép; Pod chạy trên node còn lại; node đã `uncordon` | Node đích, log drain, PDB trước/sau, placement và probe |
| Mất dependency | Client phát hiện lỗi trong khi frontend vẫn Ready; sau khi scale lại, HTTP `200` ổn định | EndpointSlice trước/sau, log proxy và thời gian hồi phục |

Một bài thử có thể **PASS về cơ chế Kubernetes** nhưng **FAIL về SLO**. Ví dụ Deployment tự tạo Pod mới trong 20 giây, song client mất 10% request trong khoảng đó; khi ấy controller đã hoạt động đúng, nhưng cấu hình readiness, termination, năng lực dự phòng hoặc cách client retry vẫn cần cải thiện.

### 8.3. Mẫu biên bản diễn tập

Điền bảng dưới cho từng lần chạy, kèm link đến log/dashboard nếu có:

| Trường | Giá trị ghi nhận |
|---|---|
| Ngày giờ, người thực hiện, cluster/context | … |
| Namespace, image version, số worker schedulable | … |
| Kịch bản và giả thuyết | … |
| Trạng thái trước thử: `READY`, PDB, EndpointSlice | … |
| Thao tác, node/Pod đích, timestamp bắt đầu | … |
| HTTP `2xx` / `5xx` / `000`, thời gian gián đoạn | … |
| Sự kiện / log giải thích kết quả | … |
| Trạng thái hồi phục và timestamp kết thúc | … |
| PASS / FAIL / INCONCLUSIVE và hành động theo sau | … |

Đánh dấu **INCONCLUSIVE** khi baseline chưa Ready, probe mất kết nối do bản thân probe bị evict, thiếu mốc thời gian hoặc thay đổi nhiều biến cùng lúc. Không biến một quan sát thiếu dữ liệu thành kết luận “zero downtime”.

## 9. Những nhầm lẫn thường gặp

1. **“Có 3 replica nên luôn chịu được mất 1 node.”** Sai nếu cả ba Pod bị scheduler đặt lên cùng node, hoặc node còn lại thiếu tài nguyên. Replica count, placement và capacity là ba điều kiện khác nhau.
2. **“PDB bảo vệ mọi lần xóa Pod.”** Sai. PDB kiểm soát eviction tự nguyện; xóa Pod trực tiếp, lỗi node và thay đổi replica bằng scale không được PDB chặn theo cách đó.
3. **“Drain bị chặn thì phải thêm `--force`.”** Sai. Hãy đọc thông báo lỗi, kiểm tra PDB, Pod không có controller, `emptyDir` và năng lực node. Cưỡng bức có thể làm sai mục tiêu của diễn tập.
4. **“Pod `Ready` chứng minh API phục vụ tốt.”** Sai. Sự cố upstream trong bài cho thấy frontend có thể Ready trong khi `GET /` trả `502`. Readiness và synthetic monitoring trả lời những câu hỏi khác nhau.
5. **“Đợi Deployment đủ replica là đủ.”** Chưa đủ. Phải kiểm tra HTTP từ góc nhìn client và lưu lỗi xảy ra trong giai đoạn chuyển tiếp.
6. **“Scale dependency về 0 giống hệt đứt mạng.”** Không hẳn. Thao tác này kiểm tra dịch vụ không có backend; latency, packet loss, DNS lỗi hoặc network partition cần công cụ gây lỗi khác trên môi trường biệt lập.
7. **“Uncordon sẽ trả Pod về node ban đầu.”** Không. Uncordon chỉ cho phép node nhận Pod mới; Pod đang chạy ổn định sẽ không tự di chuyển chỉ vì node cũ đã sẵn sàng.

## 10. Hoàn nguyên và dọn dẹp

Sau mỗi bài thử, ưu tiên đưa node và upstream về trạng thái bình thường. Nếu drain lỗi hoặc terminal bị ngắt, **kiểm tra và uncordon node đã chọn** trước khi kết thúc phiên:

```bash
# Chỉ chạy nếu đã chọn NODE và node đó vẫn cần uncordon.
kubectl uncordon "$NODE"
kubectl -n "$NS" scale deployment/dependency-demo --replicas=2
kubectl -n "$NS" scale deployment/frontend-demo --replicas=3
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get pods,pdb -o wide
kubectl get nodes
```

Khi đã lưu bằng chứng và xác nhận namespace này **chỉ chứa tài nguyên lab**, có thể xóa:

```bash
kubectl delete namespace availability-lab
```

Nếu chọn giữ namespace để làm lại, dừng Pod probe sau khi đo, kiểm tra PDB và số replica trước phiên tiếp theo. Đừng để lại node `SchedulingDisabled` ngoài ý muốn.

## 11. Câu hỏi tự kiểm tra

1. Vì sao `kubectl delete pod` có thể thành công trong khi `kubectl drain` bị chặn bởi PDB, dù chúng cùng làm mất một replica?
2. Với frontend `replicas: 3`, `minAvailable: 2` và chỉ 2 Pod Ready ngay trước drain, `disruptionsAllowed` thường là bao nhiêu? Vì sao?
3. Nếu Pod thay thế không thể schedule sau khi drain, cần nhìn vào những trường thông tin nào để phân biệt thiếu tài nguyên, taint và affinity?
4. Khi dependency bị scale về 0, tại sao frontend vẫn `Ready`? Điều gì trong cách thiết kế readiness hoặc giám sát phải thay đổi nếu upstream là thành phần sống còn?
5. Vì sao cần tách client đo khỏi node bị drain, và vì sao chỉ nhìn `kubectl rollout status` không đủ để khẳng định đạt SLO?

**Kết quả mong đợi:** Người học thực hiện được ba dạng gián đoạn có kiểm soát, chứng minh cách Kubernetes tiến tới trạng thái mong muốn, phát hiện khác biệt giữa Pod khỏe mạnh và dịch vụ khả dụng, và có biên bản cho thấy **điều gì thực sự xảy ra** dưới góc nhìn client. Đây là nền tảng để đánh giá replica, placement, PDB, graceful shutdown, timeout/retry và năng lực dự phòng trước khi đưa workload vào vận hành.
