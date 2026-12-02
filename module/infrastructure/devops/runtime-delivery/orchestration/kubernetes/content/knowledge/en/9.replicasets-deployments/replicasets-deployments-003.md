# Tạo Deployment, Service đi kèm và kiểm chứng các bản sao hoạt động

> **Chương:** ReplicaSet và Deployment  
> **Bối cảnh:** Trong Kubernetes, một Deployment khai báo số bản sao và phiên bản Pod mong muốn; ReplicaSet duy trì số Pod theo template; Service cung cấp điểm truy cập ổn định tới các Pod được chọn và sẵn sàng. Cần kiểm chứng **cả ba tầng**: controller đã tạo đủ Pod, từng Pod thực sự chạy được ứng dụng, và Service định tuyến được request đến các backend. Bài học đi từ manifest đến triển khai, quan sát, thử lỗi, mở rộng và khắc phục sự cố trong cluster thử nghiệm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ **Deployment → ReplicaSet → Pod** và lý do ứng dụng thường được quản lý bằng Deployment thay vì tạo trực tiếp nhiều Pod.
2. Viết manifest Deployment có `replicas`, `selector`, Pod template, resources và readiness; viết Service `ClusterIP` với selector/port tương ứng.
3. Hiểu Service chọn **Pod theo label**, không chọn Deployment hay ReplicaSet theo tên.
4. Kiểm chứng số replica **mong muốn**, **đã tạo**, **đã sẵn sàng** và **khả dụng**, phân biệt chúng với trạng thái container.
5. Quan sát EndpointSlice và kiểm tra DNS, Service IP, kết nối đến từng Pod IP; nhận biết giới hạn của `port-forward` khi muốn chứng minh load balancing.
6. Thử tăng/giảm replica và xóa một Pod trong môi trường lab để quan sát cơ chế tự phục hồi.
7. Kiểm tra rolling update, tác động của readiness, tài nguyên node và cấu hình `maxSurge`/`maxUnavailable`.
8. Khoanh vùng nguyên nhân khi Deployment đủ replica nhưng Service không phục vụ, hoặc khi Service có tên DNS nhưng request thất bại.

---

## 1. Vì sao cần cả Deployment, ReplicaSet và Service?

Một Pod đơn lẻ có thể chạy container, nhưng **Pod là đối tượng có vòng đời hữu hạn**: node có thể lỗi, Pod có thể bị xóa, phiên bản ứng dụng cần cập nhật, container có thể mất khả năng phục vụ. Nếu chỉ tạo vài Pod thủ công, bạn phải tự theo dõi và tạo lại chúng.

**Deployment** là cấp điều khiển thường dùng cho ứng dụng stateless cần nhiều bản sao và cập nhật tuần tự. Nó tạo và quản lý ReplicaSet; ReplicaSet quản lý các Pod tương ứng.

**Service** giải quyết một bài toán khác: client không nên biết trước IP của Pod nào đang chạy. Service có tên DNS và ClusterIP tương đối ổn định trong vòng đời của chính Service, rồi dataplane Kubernetes định tuyến lưu lượng đến các backend phù hợp.

```mermaid
flowchart TD
    USER["Client trong cluster"] --> DNS["DNS: replica-web.deployment-lab.svc"]
    DNS --> SVC["Service replica-web, ClusterIP:80"]
    SVC --> EP["EndpointSlice: các Pod backend"]
    subgraph CTRL["Workload control"]
      DEP["Deployment replica-web, replicas=3"] --> RS["ReplicaSet do Deployment quản lý"]
      RS --> P1["Pod A: NGINX :80"]
      RS --> P2["Pod B: NGINX :80"]
      RS --> P3["Pod C: NGINX :80"]
    end
    EP --> P1
    EP --> P2
    EP --> P3
```

Sơ đồ diễn tả mối quan hệ điều khiển và đường request ở mức khái niệm. **Gói tin không đi qua ReplicaSet hoặc Deployment**: chúng là các controller/object quản lý trạng thái, không phải reverse proxy. Khi request đến Service, dataplane (ví dụ kube-proxy hoặc triển khai tương đương) chuyển lưu lượng theo thông tin endpoint và chính sách mạng.

### 1.1. Bảng trách nhiệm

| Thành phần | Câu hỏi được giải quyết | Điều không tự bảo đảm |
| --- | --- | --- |
| Deployment | Phiên bản Pod template nào và cần bao nhiêu Pod? | Ứng dụng khỏe, DNS hoặc request thành công |
| ReplicaSet | Số Pod phù hợp template/selector có đạt replica mong muốn? | Tải được image, Pod Ready, traffic được phân phối |
| Pod | Một hoặc nhiều container chạy trên node nào và trạng thái ra sao? | Được client tìm thấy qua tên ổn định |
| Service | Client liên hệ điểm truy cập nào và các Pod nào là backend? | Có backend Ready nếu selector/ứng dụng sai |
| EndpointSlice | Những địa chỉ backend/port và điều kiện endpoint đang được công bố? | Route, CNI hoặc ứng dụng đích chắc chắn hoạt động |
| Scheduler | Pod được gán node đủ điều kiện/tài nguyên nào? | Container chạy thành công sau khi đặt node |
| Kubelet/runtime | Container được khởi chạy, kiểm tra health và báo status | Logic nghiệp vụ trả kết quả đúng |
| DNS và dataplane | Phân giải Service name và chuyển gói tin tới endpoint | ReplicaSet tự tạo đủ Pod hay SLO của API |

### 1.2. Tại sao không tạo một Service rồi mong nó tự tạo Pod?

Service **không tạo workload**. Nếu Service có `selector: {app: replica-web}` mà không có Pod nào mang label phù hợp và đủ điều kiện, Service có thể vẫn có ClusterIP, nhưng không có endpoint sẵn sàng để chuyển tiếp.

Tương tự, Deployment có ba Pod `Ready` nhưng **không có Service** thì ứng dụng vẫn có thể hoạt động qua Pod IP, song client phải tự tìm Pod và ứng phó khi IP thay đổi. Hai nhóm tài nguyên bổ sung cho nhau.

### 1.3. Mô hình trạng thái mong muốn

Giả sử Deployment khai báo:

```yaml
spec:
  replicas: 3
```

Nếu chỉ có hai Pod phù hợp vì một Pod đã bị xóa, ReplicaSet controller phát hiện chênh lệch và cố tạo Pod thay thế. Nếu cả ba Pod hiện hữu nhưng một Pod không `Ready`, ReplicaSet không tự hiểu lỗi nghiệp vụ hoặc tự tạo Pod thứ tư chỉ để đạt ba Pod Ready; kubelet, probes và Deployment conditions sẽ phản ánh tình huống này.

**Đếm đúng số Pod không tương đương có đủ khả năng phục vụ**. Đó là điểm chính cần chứng minh bằng thực hành.

---

## 2. Hiểu selector và labels trước khi tạo tài nguyên

### 2.1. Deployment selector và Pod template labels

Deployment dùng `spec.selector` để xác định Pod/ReplicaSet thuộc phạm vi quản lý, với các quy tắc matching và ownership của controller. Một cấu hình đơn giản:

```yaml
spec:
  selector:
    matchLabels:
      app: replica-web
  template:
    metadata:
      labels:
        app: replica-web
        tier: frontend
```

`selector.matchLabels` phải phù hợp với nhãn Pod template. Nếu manifest sai quan hệ này, API có thể từ chối Deployment. Với Deployment `apps/v1`, `spec.selector` là trường bắt buộc và nhìn chung **không thể sửa sau khi tạo**.

**Đừng đặt selector quá rộng** khi nhiều controller có thể tạo Pod trong cùng namespace. Ví dụ chỉ dùng `app: web` cho hai Deployment không liên quan có thể gây chồng lấn. Dùng labels có chủ đích, phù hợp với cách quản lý ownership và release.

### 2.2. Service selector chọn nhãn của Pod

Service độc lập có:

```yaml
spec:
  selector:
    app: replica-web
  ports:
    - port: 80
      targetPort: http
```

Service dùng selector để tìm **Pod có label `app: replica-web`** trong namespace của nó, không dựa trên tên Deployment.

Ba tình huống:

| Cấu hình Service | Kết quả thường gặp |
| --- | --- |
| Selector khớp các Pod Ready | EndpointSlice phản ánh backend phù hợp |
| Selector sai, không Pod nào khớp | Service vẫn tồn tại nhưng không có backend phù hợp |
| Selector khớp Pod chưa Ready | Endpoint có thể không được xem là sẵn sàng; route bình thường thường loại backend chưa Ready |

EndpointSlice có thể phản ánh cả trạng thái endpoint chưa sẵn sàng/đang kết thúc tùy điều kiện; vì vậy phải đọc **địa chỉ và conditions**, không chỉ đếm số EndpointSlice.

### 2.3. `port`, `targetPort`, `containerPort` không phải cùng một giá trị

| Trường | Nằm ở đâu | Vai trò |
| --- | --- | --- |
| `containers[].ports[].containerPort` | Pod template | Mô tả cổng container dự kiến dùng; có thể đặt tên |
| `Service.spec.ports[].port` | Service | Cổng client dùng để gọi Service |
| `Service.spec.ports[].targetPort` | Service | Cổng đích ở Pod; có thể là số hoặc tên cổng đã khai báo |
| `Service.spec.ports[].name` | Service | Tên cổng Service; hữu ích với nhiều cổng hoặc tích hợp khác |

Ví dụ:

```yaml
# Trong container
ports:
  - name: http
    containerPort: 80

# Trong Service
ports:
  - name: http
    port: 80
    targetPort: http
```

Khi client gọi `http://replica-web:80`, Service/dataplane chuyển đến cổng container ứng với tên `http`, ở đây là 80. **Khai báo `containerPort` không tự mở socket**: ứng dụng trong container vẫn phải thực sự lắng nghe cổng đó.

### 2.4. Phân biệt tên và phạm vi

Trong bài lab, namespace là `deployment-lab`; Deployment, Service và Pod thuộc namespace này.

Tên DNS thông thường:

```text
replica-web
replica-web.deployment-lab
replica-web.deployment-lab.svc
replica-web.deployment-lab.svc.cluster.local
```

Tên ngắn `replica-web` thường được phân giải trong Pod **cùng namespace** nhờ DNS search path. `cluster.local` là cluster domain mặc định phổ biến nhưng **có thể thay đổi**. Không hardcode DNS domain khi chưa kiểm tra môi trường.

---

## 3. Chuẩn bị môi trường thực hành an toàn

> Các thao tác tiếp theo tạo/xóa tài nguyên. Chỉ sử dụng cluster lab có quyền phù hợp. Không áp dụng vào namespace shared/production; không cần tạo `LoadBalancer` công khai hay volume dữ liệu để hoàn thành bài.

### 3.1. Kiểm tra kubeconfig và context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

`kubectl` gửi yêu cầu theo **context** hiện hành trong kubeconfig: context tham chiếu cluster, user và namespace mặc định. Dùng đúng YAML nhưng sai context có thể tạo Deployment trên cluster không mong muốn.

### 3.2. Kiểm tra quyền cần thiết

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n deployment-lab
kubectl auth can-i create services -n deployment-lab
kubectl auth can-i get pods -n deployment-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n deployment-lab
```

Nếu namespace chưa tồn tại, `can-i` vẫn là phép kiểm tra authorization ở namespace được chỉ định, nhưng không tạo namespace. Nó cũng không chứng minh admission, quota, image pull hay khả năng chạy Pod sẽ thành công.

### 3.3. Tạo namespace riêng

```bash
kubectl create namespace deployment-lab
kubectl get namespace deployment-lab
```

Nếu namespace đã tồn tại, lệnh `create` có thể trả `AlreadyExists`; **không xóa** namespace đó nếu bạn chưa chắc nó dành riêng cho mình. Trong môi trường hạn chế quyền tạo Namespace, nhờ người quản trị cung cấp một namespace lab được phép sử dụng và thay tên namespace trong toàn bộ ví dụ.

Việc tách thao tác tạo namespace giúp các lệnh kiểm tra phía server và Deployment/Service hoạt động trong một namespace chắc chắn đã tồn tại.

### 3.4. Các giả định kỹ thuật của bài thử

- Cluster có node đủ tài nguyên chạy **ba Pod NGINX** và một Pod client debug.
- Cluster có kết nối registry để tải image, hoặc image đã có sẵn trên node.
- CNI, Service dataplane và DNS cluster đã được cấu hình.
- Không có NetworkPolicy hoặc admission policy chặn các luồng phục vụ bài thử, hoặc đã cấp các luồng cần thiết.
- Namespace có quota và security policy cho phép manifest ví dụ.

Nếu môi trường không đáp ứng, dùng Events và thông báo cụ thể để điều chỉnh **theo quy định cluster**, không bỏ qua chính sách bảo mật một cách tùy tiện.

---

## 4. Viết manifest Deployment và Service có thể chạy

Mục tiêu lab là chạy **ba replica NGINX**; mỗi replica sẽ trả về **tên Pod của chính nó** qua HTTP. Nhờ vậy, việc gọi Service không chỉ trả một trang mặc định giống nhau, mà có thể giúp quan sát request đến backend nào.

Lưu thành `replica-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replica-web
  namespace: deployment-lab
  labels:
    app: replica-web
    part-of: deployment-training
spec:
  replicas: 3
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: replica-web
  template:
    metadata:
      labels:
        app: replica-web
        tier: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -c
          args:
            - |
              printf 'served-by=%s\n' "$HOSTNAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: replica-web
  namespace: deployment-lab
  labels:
    app: replica-web
    part-of: deployment-training
spec:
  type: ClusterIP
  selector:
    app: replica-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

### 4.1. Vì sao ví dụ dùng NGINX tự ghi tên Pod?

Trong container, `$HOSTNAME` thông thường được Kubernetes đặt theo hostname của Pod nếu không cấu hình khác. Shell ghi:

```text
served-by=replica-web-<replicaset-hash>-<pod-suffix>
```

vào `index.html`, rồi dùng `exec` chạy NGINX làm tiến trình chính. Mỗi Pod sinh tên riêng. Khi client nhận nội dung của các Pod khác nhau, bạn có thêm bằng chứng rằng nhiều backend đang phục vụ.

**Giới hạn:** Ví dụ ghi file trực tiếp vào filesystem của image và chạy NGINX trên cổng 80 theo cấu hình thông thường của image. Đây là bài lab, **không phải** manifest production hardened. Với production, cần thiết kế non-root image, filesystem chỉ đọc, volume ghi phù hợp, image pin digest và securityContext theo chính sách cluster.

`nginx:stable-alpine` là **tag có thể thay đổi theo thời gian**; production nên dùng digest/version đã xác minh. Nếu image không được phép bởi admission policy hoặc registry, thay bằng image ứng dụng được tổ chức phê duyệt, miễn là có endpoint HTTP phản hồi ổn định.

### 4.2. Đọc từng trường quan trọng

| Trường | Ý nghĩa |
| --- | --- |
| `replicas: 3` | ReplicaSet được yêu cầu duy trì ba Pod khớp template |
| `selector.matchLabels` | Tập nhãn bắt buộc khớp Pod template |
| `template.metadata.labels` | Nhãn thực của các Pod mới, để controller và Service chọn |
| `template.spec.containers` | Các container sẽ được tạo trong **mỗi** Pod |
| `resources.requests` | Scheduler dùng khi xét khả năng đặt Pod; mỗi replica cần resources |
| `resources.limits` | Giới hạn runtime của container theo khả năng hệ thống |
| `readinessProbe` | Báo container đủ điều kiện phục vụ; ảnh hưởng Pod readiness và endpoint |
| `livenessProbe` | Cho kubelet biết khi nào nên restart container nếu không khỏe |
| `strategy.maxSurge: 1` | Cho phép tạo thêm tối đa một Pod trong rolling update theo quy tắc tính |
| `strategy.maxUnavailable: 0` | Trong rolling update, mục tiêu không chủ động giảm replica khả dụng dưới desired |
| Service `type: ClusterIP` | Cung cấp địa chỉ Service nội bộ cluster |
| Service `selector` | Tìm Pod mang `app: replica-web` |
| Service `targetPort: http` | Chuyển tới cổng có tên `http` của Pod |

`maxSurge` và `maxUnavailable` có ý nghĩa khi thay đổi **Pod template** trong rollout, không phải khi chỉ tăng/giảm `replicas` thông thường. Dù `maxUnavailable: 0`, vẫn có thể xảy ra gián đoạn do node lỗi, ứng dụng không thực sự khỏe, capacity thiếu hoặc sự cố network.

### 4.3. Tại sao có readiness probe?

Một Pod có thể được tạo và container đang chạy nhưng NGINX chưa mở cổng, image đang chuẩn bị cấu hình hoặc HTTP handler lỗi. Readiness giúp Kubernetes tránh coi Pod đó là backend bình thường quá sớm.

Trong ví dụ, `GET /` sẽ thành công khi NGINX trả trang đã tạo. Với ứng dụng thực, endpoint readiness phải phản ánh **khả năng nhận request có ý nghĩa**, thay vì chỉ trả 200 vô điều kiện.

Không dùng liveness như readiness: liveness thất bại lâu có thể restart container. Nếu một dependency như database tạm không khỏe nhưng ứng dụng có thể retry và hồi phục, readiness thất bại thường hợp lý hơn restart liên tục.

### 4.4. Vì sao Service và Deployment cùng tên nhưng khác loại?

Cả hai có `metadata.name: replica-web`, nhưng thuộc **resource khác nhau**:

```text
Deployment: apps/v1, deployments, deployment-lab/replica-web
Service:    v1,      services,    deployment-lab/replica-web
```

Không có cơ chế tự động “Service cùng tên thì lấy Deployment đó”. Quan hệ backend đến từ **nhãn Pod và selector Service**.

---

## 5. Kiểm tra manifest và tạo tài nguyên

### 5.1. Kiểm tra phía client

```bash
kubectl apply --dry-run=client -f replica-web.yaml
```

Client dry-run giúp phát hiện một số vấn đề đầu vào nhưng **không** chứng minh RBAC, admission, quota, CNI, scheduling hoặc image pull sẽ thành công.

### 5.2. Kiểm tra phía API server nếu phù hợp

Vì namespace `deployment-lab` đã được tạo ở mục 3:

```bash
kubectl apply --dry-run=server -f replica-web.yaml
```

Server dry-run có thể kiểm tra schema, authorization và admission ở API server mà không lưu thay đổi. Nó không khởi chạy container thật. Một số admission webhook không hỗ trợ dry-run có thể ảnh hưởng phép thử; cần đọc thông báo server thay vì tắt validation bừa bãi.

### 5.3. Apply cấu hình khai báo

```bash
kubectl apply -f replica-web.yaml
```

Đầu ra điển hình:

```text
deployment.apps/replica-web created
service/replica-web created
```

Nếu lặp lại khi manifest và trạng thái quản lý không đổi, đầu ra thường là `unchanged`. Phản hồi `created`, `configured` hoặc `unchanged` chỉ nói về yêu cầu API; **không bảo đảm có ba Pod Ready**.

### 5.4. Xem chuỗi object được tạo

```bash
kubectl -n deployment-lab get deployment replica-web -o wide
kubectl -n deployment-lab get replicasets -l app=replica-web -o wide
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get service replica-web -o wide
```

Bạn sẽ thấy:

1. Một Deployment tên `replica-web`.
2. Ít nhất một ReplicaSet được Deployment tạo; tên thường chứa hash của Pod template.
3. Ba Pod được ReplicaSet điều khiển khi đã hội tụ.
4. Một Service với ClusterIP và cổng 80.

Tên ReplicaSet/Pod được sinh động, không được viết cứng vào script tự động hóa. Các selector và owner references là nguồn dữ liệu đáng tin hơn việc đoán tên.

---

## 6. Kiểm chứng số lượng replica đúng nghĩa

Một Deployment khỏe thường cần kiểm tra **mong muốn**, **đang tồn tại**, **sẵn sàng**, **khả dụng**.

### 6.1. Kiểm tra Deployment

```bash
kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab describe deployment replica-web
kubectl -n deployment-lab rollout status deployment/replica-web --timeout=180s
```

Ví dụ đầu ra minh họa:

```text
NAME          READY   UP-TO-DATE   AVAILABLE   AGE
replica-web   3/3     3            3           2m
```

| Cột | Ý nghĩa ở mức thực hành |
| --- | --- |
| `READY 3/3` | Số Pod Ready so với số mong muốn trong quan sát Deployment |
| `UP-TO-DATE 3` | Số Pod thuộc template mới nhất theo Deployment |
| `AVAILABLE 3` | Số Pod đáp ứng điều kiện available của Deployment |
| `AGE` | Thời gian tồn tại của Deployment object |

Khi **chỉ có 2/3 Ready**, không được báo “đủ ba bản sao hoạt động” dù `replicas: 3` trong manifest và có ba Pod object. Cần kiểm tra Pod nào chưa Ready và vì sao.

`kubectl rollout status` theo dõi rollout của Deployment; không phải phép kiểm thử toàn bộ hành vi ứng dụng hay đường public Internet.

### 6.2. Xem trường status trực tiếp

```bash
kubectl -n deployment-lab get deployment replica-web -o yaml
```

Các trường cần tìm:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 3
  availableReplicas: 3
  updatedReplicas: 3
  observedGeneration: 1
```

Đây là **trích đoạn minh họa**; status chỉ xuất hiện theo dữ liệu controller đã quan sát, có thể chưa có đủ trường ngay khi tạo.

- `spec.replicas`: số lượng người vận hành khai báo.
- `status.replicas`: số Pod được controller quan sát là thuộc phạm vi quản lý.
- `status.readyReplicas`: số Pod đạt readiness.
- `status.availableReplicas`: số Pod được tính available theo điều kiện Deployment, gồm `minReadySeconds` nếu cấu hình.
- `status.updatedReplicas`: số Pod thuộc Pod template hiện tại.
- `metadata.generation` và `status.observedGeneration`: giúp nhận biết controller đã quan sát đến phiên bản mong muốn nào.

**Quan sát không phải giao dịch đồng bộ.** API có thể chấp nhận Deployment trước khi scheduler/kubelet tạo Pod và cập nhật status. Chênh lệch ngắn sau apply là bình thường; chênh lệch kéo dài cần xem Events.

### 6.3. Kiểm tra ReplicaSet

```bash
kubectl -n deployment-lab get replicasets -l app=replica-web
kubectl -n deployment-lab describe deployment replica-web
```

Ví dụ:

```text
NAME                     DESIRED   CURRENT   READY   AGE
replica-web-6f8c7c9d5f  3         3         3       2m
```

Một ReplicaSet mới thường được tạo khi Pod template thay đổi; trong rolling update, **nhiều ReplicaSet có thể tồn tại cùng lúc**, và ReplicaSet cũ có thể được scale về 0 để giữ lịch sử revision. Vì vậy đừng yêu cầu “chỉ có đúng một ReplicaSet” như tiêu chuẩn sức khỏe của Deployment.

### 6.4. Kiểm tra từng Pod

```bash
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get pods -l app=replica-web --show-labels
kubectl -n deployment-lab wait \
  --for=condition=Ready pod -l app=replica-web --timeout=180s
```

Một kết quả minh họa:

```text
NAME                           READY   STATUS    RESTARTS   IP
replica-web-6f8c7c9d5f-a1111   1/1     Running   0          10.0.1.8
replica-web-6f8c7c9d5f-b2222   1/1     Running   0          10.0.2.9
replica-web-6f8c7c9d5f-c3333   1/1     Running   0          10.0.1.11
```

Tên và IP trên **chỉ là ví dụ**, không phải địa chỉ có thể dùng lại.

- `READY 1/1` nghĩa là một container trong ví dụ đang Ready.
- `Running` là trạng thái phase/mức hiển thị tổng quát, **không tương đương** tất cả container Ready.
- `RESTARTS` phản ánh số lần container restart đã được ghi nhận; sau restart Pod vẫn có thể Ready.
- `IP` là Pod IP, có thể thay đổi khi Pod được tạo lại.
- `NODE` (khi dùng `-o wide`) giúp kiểm chứng Pod được schedule lên máy nào.

**Ba Pod Ready có thể cùng một node**. Không được suy ra ba replica đồng nghĩa chịu được mất ba node hoặc luôn phân bố ba availability zone.

### 6.5. Đường ownership

Một Pod do ReplicaSet tạo thường có owner reference trỏ đến ReplicaSet; ReplicaSet có owner reference trỏ đến Deployment.

```mermaid
flowchart TD
    D["Deployment replica-web"] -->|"owner: Deployment"| RS["ReplicaSet replica-web-<hash>"]
    RS -->|"owner: ReplicaSet"| A["Pod A"]
    RS --> B["Pod B"]
    RS --> C["Pod C"]
    S["Service replica-web"] -. "selector app=replica-web" .-> A
    S -. "selector app=replica-web" .-> B
    S -. "selector app=replica-web" .-> C
```

Đọc Pod cụ thể sau khi lấy tên thực:

```bash
kubectl -n deployment-lab get pods -l app=replica-web

kubectl -n deployment-lab get pod TEN_POD_THUC_TE \
  -o jsonpath='{.metadata.ownerReferences[0].kind}{" "}{.metadata.ownerReferences[0].name}{"\n"}'
```

Kết quả thường là `ReplicaSet TEN_REPLICASET`. Không sửa trực tiếp ReplicaSet do Deployment sở hữu để thay image/replica lâu dài: Deployment tiếp tục reconcile theo Pod template và số replica mong muốn.

---

## 7. Kiểm chứng Service đã có backend thật

### 7.1. Xem ClusterIP và selector

```bash
kubectl -n deployment-lab get service replica-web -o wide
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get service replica-web -o yaml
```

Thông tin cần xác minh:

- `type: ClusterIP`.
- `clusterIP` đã được cấp (trừ các cấu hình ngoại lệ không dùng ClusterIP).
- `ports[].port` là 80/TCP.
- `ports[].targetPort` là `http`, khớp tên cổng trong Pod template.
- `selector.app` đúng là `replica-web`.

Địa chỉ ClusterIP được Kubernetes cấp cho Service, **không phải** IP của ba Pod. Client thường truy cập tên DNS thay vì lưu cứng ClusterIP.

### 7.2. Kiểm tra EndpointSlice

Trong những phiên bản Kubernetes hiện đại, EndpointSlice là nguồn quan trọng mô tả backend của Service.

```bash
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web

kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

Một trích đoạn minh họa:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: replica-web
addressType: IPv4
ports:
  - name: http
    port: 80
    protocol: TCP
endpoints:
  - addresses: ["10.0.1.8"]
    conditions:
      ready: true
  - addresses: ["10.0.2.9"]
    conditions:
      ready: true
```

Trên cluster thật, địa chỉ, số EndpointSlice và điều kiện có thể khác. Ba Pod backend không bắt buộc nằm trong **một** EndpointSlice; controller có thể phân mảnh khi cần.

Khi đọc:

1. Đếm **endpoint** và đối chiếu địa chỉ với Pod IP, không chỉ đếm EndpointSlice object.
2. Xem `conditions.ready`, cùng các điều kiện liên quan như `serving`/`terminating` khi có.
3. Xem cổng và tên cổng thực tế.
4. Đối chiếu Pod labels và readiness khi thiếu backend.
5. Nhớ EndpointSlice có thể thay đổi bất đồng bộ ngay sau khi Pod chuyển trạng thái.

### 7.3. Tại sao EndpointSlice mới quan trọng hơn chỉ đọc `get all`?

Lệnh:

```bash
kubectl -n deployment-lab get all
```

không hiển thị hết mọi resource Kubernetes, cũng không thay thế việc kiểm tra EndpointSlice và các đối tượng chính sách/volume. Nếu Service không phản hồi, **chỉ đọc Deployment và Pod** sẽ thiếu mắt xích giữa selector, readiness và backend.

### 7.4. Service không cam kết từng request đều tới Pod khác nhau

Cơ chế lựa chọn backend phụ thuộc dataplane, connection tracking, session affinity, chính sách lưu lượng và cách client mở kết nối. Kubernetes không cam kết **round-robin đúng một request một Pod**.

Ví dụ một HTTP client giữ kết nối lâu có thể tiếp tục dùng cùng backend cho nhiều request. Một loạt 10 request HTTP có thể vô tình chỉ chạm hai trong ba Pod dù cả ba khỏe.

Do vậy cần kết hợp:

- **Đếm Pod Ready** ở tầng Deployment/Pod.
- **Đếm backend** và xem conditions qua EndpointSlice.
- **Test trực tiếp từng Pod IP** để chứng minh mỗi replica có thể phục vụ.
- **Test qua Service** để chứng minh đường DNS/ClusterIP/dataplane có thể kết nối.

Không chỉ dựa vào một loại bằng chứng.

---

## 8. Bài thực hành kiểm thử HTTP từng replica

### 8.1. Tạo Pod client trong cùng namespace

Để kiểm tra lưu lượng **thật qua mạng Pod/Service** từ bên trong cluster, tạo một Pod dùng image BusyBox:

```bash
kubectl -n deployment-lab run http-client \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n deployment-lab wait \
  --for=condition=Ready pod/http-client --timeout=90s
```

Nếu Pod debug không Ready, hãy kiểm tra image pull, scheduler, admission và runtime; không kết luận Service lỗi chỉ vì client không khởi động.

### 8.2. Kiểm tra DNS Service

```bash
kubectl -n deployment-lab exec http-client -- cat /etc/resolv.conf
kubectl -n deployment-lab exec http-client -- nslookup replica-web
kubectl -n deployment-lab exec http-client -- nslookup replica-web.deployment-lab.svc
```

Lệnh phân giải tên thành công chứng minh **DNS discovery** trả được địa chỉ phù hợp. Nó **chưa** chứng minh kết nối TCP/HTTP tới backend sẽ hoạt động.

Nếu cluster dùng domain khác `cluster.local`, dùng search suffix quan sát được trong `/etc/resolv.conf`.

### 8.3. Gọi Service qua tên ổn định

```bash
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://replica-web/
```

Dự kiến phản hồi dạng:

```text
served-by=replica-web-6f8c7c9d5f-a1111
```

Chạy nhiều lượt **kết nối HTTP riêng** từ client:

```bash
kubectl -n deployment-lab exec http-client -- sh -c \
  'for n in 1 2 3 4 5 6 7 8 9 10 11 12; do wget -qO- http://replica-web/; done'
```

Nếu thấy nhiều giá trị `served-by`, bạn đã quan sát được request đi tới nhiều replica. Nếu chỉ thấy **một** giá trị, **chưa đủ căn cứ kết luận** Service lỗi hay không cân bằng: lựa chọn backend không có cam kết công bằng theo 12 request, và hành vi còn phụ thuộc dataplane/kết nối.

### 8.4. Chứng minh từng Pod tự phục vụ được

Lấy danh sách Pod IP thực:

```bash
kubectl -n deployment-lab get pods -l app=replica-web -o wide
```

Từ Pod `http-client`, gọi trực tiếp **từng Pod IP** bạn vừa quan sát:

```bash
# Thay DIA_CHI_POD_1 bằng Pod IP thực; làm tương tự với Pod 2 và 3
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_1/

kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_2/

kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_3/
```

Mỗi lần nên trả `served-by=...` trùng với tên **chính Pod đó** nếu container chạy đúng. Kết hợp với EndpointSlice có `ready: true`, đây là kiểm tra mạnh hơn cho nhận định **cả ba bản sao hoạt động**.

Cần lưu ý:

- Pod IP có thể thay đổi khi Pod bị thay thế, nên không ghi các IP này vào cấu hình client lâu dài.
- NetworkPolicy hoặc hạ tầng mạng có thể giới hạn gọi trực tiếp Pod IP; lỗi đường trực tiếp cần được phân tích theo chính sách.
- Việc gọi trực tiếp Pod IP **bỏ qua Service**; vì vậy vẫn phải thử qua Service để kiểm tra dataplane.

### 8.5. Vì sao `kubectl port-forward service/...` không chứng minh load balancing?

Bạn có thể thử:

```bash
kubectl -n deployment-lab port-forward \
  service/replica-web 8080:80
```

Trong terminal khác:

```bash
curl -fsS http://127.0.0.1:8080/
```

`kubectl port-forward service/replica-web` tìm một Pod phù hợp để lập phiên chuyển tiếp cổng qua Kubernetes API. Nó **không mô phỏng luồng request bình thường đi vào ClusterIP với cơ chế chọn backend**.

Lặp nhiều lần `curl` qua **cùng phiên port-forward** có thể luôn cho cùng một Pod, hoàn toàn bình thường. Dùng `http-client` trong cluster để test đường Service và EndpointSlice để kiểm tra đủ backend. Dừng port-forward bằng `Ctrl+C`.

### 8.6. Checklist kiểm chứng ban đầu

| Kiểm tra | Bằng chứng mong đợi | Ý nghĩa |
| --- | --- | --- |
| Deployment | `READY 3/3`, `AVAILABLE 3` | Controller có đủ Pod khả dụng theo điều kiện |
| ReplicaSet | `DESIRED 3`, `CURRENT 3`, `READY 3` | ReplicaSet quản lý ba Pod phù hợp |
| Pod | Ba Pod có `READY 1/1` | Container trong ba Pod đã đạt readiness |
| Pod IP | Ba địa chỉ IP thuộc ba Pod đang chạy | Đường Pod network đã được cấp |
| Service | Có ClusterIP, selector `app=replica-web` | Service được khai báo và cấp địa chỉ |
| EndpointSlice | Có các backend tương ứng, conditions phù hợp | Service tìm thấy các Pod backend |
| Gọi từng Pod IP | Mỗi Pod trả tên riêng | Mỗi replica xử lý HTTP trực tiếp được |
| Gọi `http://replica-web` | HTTP trả nội dung từ một backend | DNS + dataplane + backend hoạt động trong đường thử |

**Đừng gọi một Deployment “HA” chỉ vì đạt checklist này**: độ chịu lỗi còn phụ thuộc node/zone distribution, availability của control plane, network, dữ liệu, tải thực và các dependency.

---

## 9. Khi Pod bị xóa, ReplicaSet làm gì?

Mục đích của ReplicaSet là duy trì số Pod mong muốn. Trong lab, ta có thể quan sát điều này bằng cách xóa một Pod **cụ thể**, không sửa Deployment.

### 9.1. Tìm một Pod đúng namespace

```bash
kubectl -n deployment-lab get pods -l app=replica-web
```

Ghi lại một tên Pod thực, ví dụ dạng `replica-web-<hash>-<suffix>`.

### 9.2. Thử xóa đúng một Pod trên cluster lab

```bash
kubectl -n deployment-lab delete pod TEN_POD_CAN_THU
kubectl -n deployment-lab get pods -l app=replica-web -w
```

**Không** gõ nguyên `TEN_POD_CAN_THU`; thay bằng tên thực đã chọn. Không áp dụng phép thử trên production nếu chưa có quy trình thay đổi/phê duyệt.

Quan sát dự kiến:

1. Pod được chọn chuyển sang trạng thái kết thúc.
2. ReplicaSet phát hiện số Pod active phù hợp chưa đạt desired và tạo Pod thay thế.
3. Scheduler gán Pod mới lên node đủ điều kiện.
4. Kubelet tạo container, readiness chạy.
5. Deployment trở lại số replica Ready/Available mục tiêu khi điều kiện đều đạt.
6. EndpointSlice cập nhật backend: IP Pod cũ được loại hoặc chuyển conditions phù hợp, IP Pod mới xuất hiện khi sẵn sàng.

Số Pod có thể tạm thời khác số desired do quá trình termination và thay thế bất đồng bộ. **Không** kết luận lỗi chỉ vì có một khoảng ngắn `2/3 READY`.

### 9.3. Tại sao Deployment tự phục hồi nhưng không tự sửa bug ứng dụng?

Nếu image sai hoặc liveness luôn thất bại, ReplicaSet vẫn cố duy trì số Pod. Tuy nhiên các Pod mới có thể tiếp tục crash hoặc không Ready.

Tự phục hồi ở tầng **Pod existence** không đồng nghĩa tự phục hồi **logic ứng dụng**. Với lỗi có tính hệ thống như image không tồn tại, cấu hình sai, database outage, việc tạo lại Pod liên tục có thể không giải quyết nguyên nhân.

---

## 10. Scale Deployment và kiểm chứng số replica thay đổi

### 10.1. Ưu tiên thay đổi manifest khi quản lý khai báo

Để chuyển từ ba lên năm bản sao, sửa `replicas` trong `replica-web.yaml`:

```diff
 spec:
-  replicas: 3
+  replicas: 5
```

Đây là **minh họa diff**, không phải YAML độc lập. Tiếp tục:

```bash
kubectl diff -f replica-web.yaml
kubectl apply -f replica-web.yaml

kubectl -n deployment-lab rollout status \
  deployment/replica-web --timeout=180s

kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

Kỳ vọng khi đủ capacity: năm Pod đạt Ready; EndpointSlice phản ánh các backend mới. Service **không cần đổi tên hay ClusterIP** khi số Pod tăng.

### 10.2. Lệnh trực tiếp `kubectl scale`

Trong lab hoặc sự cố có kiểm soát, cũng có thể dùng:

```bash
kubectl -n deployment-lab scale \
  deployment/replica-web --replicas=4
```

Lệnh đặt số replica trên object live qua API. Nó **không tự sửa file nguồn**. Nếu file vẫn ghi năm replica, giữa Git/manifest và cluster đã có **configuration drift**.

Điều xảy ra sau lần `kubectl apply` tiếp theo phụ thuộc chế độ apply, field ownership và các controller khác. Với workload production, cần thống nhất ai là nguồn điều khiển replica: manifest, HPA hay công cụ GitOps.

### 10.3. HPA scale Pod, không scale riêng container

Nếu HPA được cấu hình và có metrics phù hợp, HPA có thể tự điều chỉnh số replica của Deployment. Kubelet và scheduler vẫn phải khởi chạy thêm Pod mới; requests, quota và node capacity có thể giới hạn tốc độ tăng backend.

Đừng để một pipeline luôn ghi cứng `.spec.replicas` trong khi HPA liên tục cập nhật cùng trường mà không có chính sách ownership rõ ràng. **Số replica mong muốn tăng không bảo đảm capacity thực tế đã tăng**; phải quan sát Pod Ready và request/latency.

### 10.4. Scale xuống có tác động gì?

Giảm replica, ví dụ từ năm về ba, khiến controller chọn Pod để kết thúc theo cơ chế của nó. Không dự đoán cố định Pod nào bị xóa. Khi Pod kết thúc:

- Service/EndpointSlice cập nhật trạng thái backend phù hợp.
- Ứng dụng cần xử lý graceful shutdown và request đang chạy.
- Nếu dùng kết nối dài hoặc WebSocket, client cần retry/reconnect.
- Pod IP cũ không còn là điểm truy cập ổn định.

Đừng coi việc giảm replica là thao tác vô hại nếu ứng dụng có in-memory session, consumer xử lý queue hoặc dữ liệu cục bộ chưa được ghi bền vững.

---

## 11. Rolling update: các bản sao cũ và mới cùng tồn tại

### 11.1. Thay Pod template sẽ tạo revision mới

Khi thay một trường trong `spec.template` như image, command, env hoặc annotation Pod template, Deployment controller có thể tạo ReplicaSet mới để tiến hành rollout.

```mermaid
sequenceDiagram
    participant OP as Người vận hành
    participant API as API server
    participant DEP as Deployment controller
    participant OLD as ReplicaSet cũ
    participant NEW as ReplicaSet mới
    participant EP as Service / EndpointSlice
    OP->>API: apply Pod template mới
    API-->>DEP: Deployment generation mới
    DEP->>NEW: Tạo/tăng replicas theo chiến lược
    NEW-->>EP: Pod mới đạt Ready
    DEP->>OLD: Giảm replicas cũ khi điều kiện cho phép
    OLD-->>EP: Pod cũ ngừng phục vụ/kết thúc
    DEP-->>API: Cập nhật status rollout
```

Đây là mô hình logic; các thao tác controller không nhất thiết nối tiếp cứng theo từng mũi tên. Service chọn các Pod phù hợp **theo selector và readiness**, không cần biết chúng thuộc ReplicaSet cũ hay mới.

### 11.2. Thử rollout có kiểm soát

Có thể dùng thao tác restart để tạo Pod template mới **trong lab**:

```bash
kubectl -n deployment-lab rollout restart deployment/replica-web
kubectl -n deployment-lab rollout status \
  deployment/replica-web --timeout=180s

kubectl -n deployment-lab get replicasets -l app=replica-web
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab rollout history deployment/replica-web
```

`rollout restart` thay đổi annotation Pod template để yêu cầu rollout. Đây là lệnh trực tiếp; khi sử dụng hệ thống GitOps, phải hiểu nó có thể tạo khác biệt trên object live.

Sau rollout, tên Pod và IP có thể thay đổi; **Service name và ClusterIP không cần thay đổi** chỉ vì Pod thay. Test lại qua Service để kiểm chứng chuỗi endpoint mới.

### 11.3. Ý nghĩa `maxSurge: 1`, `maxUnavailable: 0`

Với Deployment yêu cầu ba Pod:

- `maxSurge: 1`: controller có thể tạm cho phép tối đa khoảng **bốn** Pod trong giới hạn thuật toán rollout, để khởi chạy Pod mới trước khi giảm Pod cũ.
- `maxUnavailable: 0`: mục tiêu giữ ba Pod khả dụng khi rolling update **chủ động điều chỉnh** số replica.
- Nếu node thiếu capacity cho Pod surge, rollout có thể chờ.
- Nếu Pod mới không Ready, controller không thể hoàn tất rollout theo mong đợi.
- `maxUnavailable: 0` **không bảo đảm tuyệt đối zero downtime** khi node lỗi, readiness báo sai, đường mạng lỗi hoặc app bị gián đoạn ngoài kế hoạch.

Nếu yêu cầu nghiêm ngặt về gián đoạn, cần thêm phân bố node/zone, PDB cho các loại voluntary disruption phù hợp, load testing, graceful shutdown và quan sát SLO. PDB **không thay thế** chiến lược rolling update của Deployment.

### 11.4. `rollout status` và `progressDeadlineSeconds`

`progressDeadlineSeconds: 180` trong ví dụ ảnh hưởng việc Deployment controller phát hiện rollout không có tiến triển đủ nhanh. Khi quá deadline, Deployment có thể có condition `Progressing=False` với reason `ProgressDeadlineExceeded`.

Điều này **không tự động rollback**. Người vận hành cần xem Pod Events, image, readiness, quota, capacity, rồi lựa chọn sửa và apply manifest hoặc rollback theo quy trình.

### 11.5. Rollback chỉ giải quyết một phần hệ thống

Trong một số trường hợp bạn có thể dùng:

```bash
kubectl -n deployment-lab rollout history deployment/replica-web
kubectl -n deployment-lab rollout undo deployment/replica-web
```

Nhưng `rollout undo` chủ yếu tác động revision Pod template của Deployment còn được lưu. Nó không tự phục hồi Service, ConfigMap, Secret, PVC, dữ liệu hay database migration đã thay đổi.

Nếu GitOps quản lý Deployment, cần làm cho **nguồn Git và trạng thái cluster thống nhất** sau sự cố; nếu không, cấu hình không mong muốn có thể được áp dụng trở lại.

---

## 12. Phép thử lỗi có chủ đích: selector Service bị sai

Đây là tình huống đặc biệt hữu ích: **Deployment vẫn `READY 3/3` nhưng Service không có backend phù hợp**.

> Chỉ thực hiện trong namespace lab, giữ bản `replica-web.yaml` tốt để phục hồi. Không làm trên môi trường có người dùng thật.

### 12.1. Tạo lỗi một cách có kiểm soát

Trong **phần Service** của file `replica-web.yaml`, đổi:

```diff
 spec:
   type: ClusterIP
   selector:
-    app: replica-web
+    app: replica-web-wrong
```

**Không đổi** Deployment selector hoặc Pod labels. Apply lại:

```bash
kubectl apply -f replica-web.yaml
kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

### 12.2. Diễn giải

- Deployment và ReplicaSet vẫn quản lý các Pod có label `app: replica-web`.
- Service lúc này chọn `app: replica-web-wrong`; không Pod nào khớp.
- Service vẫn có thể phân giải tên thành ClusterIP, nhưng không có backend tương ứng.
- EndpointSlice có thể không tồn tại cho Service đó hoặc không có endpoint phù hợp, tùy giai đoạn cập nhật và cách biểu diễn.
- `wget http://replica-web/` từ client có thể thất bại hoặc timeout/connection error, dù từng Pod IP vẫn trả HTTP.

Bài học: **Service selector là một hợp đồng riêng**. Việc Deployment tên `replica-web` và có ba Pod Ready không tự làm Service tìm được chúng.

### 12.3. Khôi phục và xác minh

Sửa selector Service về:

```yaml
selector:
  app: replica-web
```

Rồi:

```bash
kubectl apply -f replica-web.yaml
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://replica-web/
```

Kiểm tra EndpointSlice/ready conditions đã phục hồi trước khi kết luận Service hoạt động. Nếu Service vẫn lỗi, cần xem DNS, targetPort, NetworkPolicy và Service dataplane thay vì liên tục tăng replicas.

### 12.4. Một lỗi khác: sai `targetPort`

Nếu Service đặt `targetPort: 8080` nhưng NGINX chỉ lắng nghe 80, Service có thể có backend địa chỉ Pod mà request không đi vào listener ứng dụng. Để chẩn đoán:

1. Xem `Service.spec.ports[]`.
2. Xem `containers[].ports` để hiểu cấu hình công bố cổng (nhớ rằng nó không mở cổng).
3. Vào container hoặc xem app logs để xác định tiến trình thực tế đang lắng nghe cổng nào.
4. Thử trực tiếp `http://POD_IP:80`.
5. Khôi phục `targetPort: http`/80 theo cấu hình app.

Không coi việc Service có EndpointSlice là bằng chứng port đã đúng.

---

## 13. Troubleshooting theo tầng: Pod, ReplicaSet, Deployment, Service

### 13.1. Bộ lệnh chẩn đoán ban đầu

```bash
# Trạng thái workload và Service
kubectl -n deployment-lab get deployment,replicaset,pods,service -o wide

# Deployment và rollout
kubectl -n deployment-lab describe deployment replica-web
kubectl -n deployment-lab rollout status deployment/replica-web \
  --timeout=180s

# Pod và Events
kubectl -n deployment-lab get pods -l app=replica-web --show-labels
kubectl -n deployment-lab get events --sort-by=.lastTimestamp

# Service selector và backend
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml

# Log ứng dụng khi container đã được tạo
kubectl -n deployment-lab logs deployment/replica-web \
  -c nginx --tail=100
```

Nếu Deployment có nhiều Pod và cần phân biệt lỗi từng replica, **lấy tên Pod cụ thể** thay vì chỉ xem log từ một Pod bất kỳ:

```bash
kubectl -n deployment-lab get pods -l app=replica-web
kubectl -n deployment-lab describe pod TEN_POD_THUC_TE
kubectl -n deployment-lab logs TEN_POD_THUC_TE -c nginx --tail=100
```

`kubectl logs deployment/...` có thể chọn một Pod theo cách client hỗ trợ; không phải công cụ thay thế log aggregation cho tất cả replicas.

### 13.2. Bảng triệu chứng → chỗ cần xem

| Dấu hiệu | Lớp cần ưu tiên | Hướng kiểm tra |
| --- | --- | --- |
| Deployment `0/3 READY`, chưa có Pod | API/controller, selector, quota, Events | `describe deployment`, ReplicaSet Events, admission, permissions |
| Pod `Pending`, `FailedScheduling` | Scheduler/node capacity | Requests, taints, affinity, quota, topology |
| Pod `ContainerCreating` lâu | Kubelet/runtime/CNI/CSI | Events, sandbox, volume, image pull |
| Pod `ImagePullBackOff` | Image/registry/credential | Image tag/digest, pull secret, network node |
| Pod `CrashLoopBackOff` | Process, liveness, config, OOM | `logs --previous`, Pod Events, exit code, resources |
| Pod `Running` nhưng `0/1 Ready` | Readiness/app dependency | Probe path/port, listener, logs, dependency |
| Deployment `3/3` nhưng Service không có endpoints | Service selector hoặc EndpointSlice | `get pods --show-labels`, `describe svc`, EndpointSlice |
| Service DNS phân giải nhưng HTTP lỗi | Dataplane/targetPort/backend/policy | Service port, EndpointSlice, Pod IP trực tiếp |
| Chỉ một số Pod phản hồi được | Lỗi từng replica hoặc mạng liên node | Test từng Pod IP, `NODE`, logs/Events |
| `kubectl port-forward service` luôn về một Pod | Hành vi bình thường của port-forward | Test qua ClusterIP từ Pod client thay vì kết luận lỗi |
| Rollout chờ lâu dù đã tạo Pod mới | Pod readiness/capacity | `describe deployment`, maxSurge, progress deadline |
| Sau scale vẫn chưa đủ Pod Ready | Scheduler/quota/health/app | Đối chiếu desired/current/ready và Events |
| Service nhận request nhưng HTTP 500 | Ứng dụng/dependency | Logs/traces/error metrics; Pod/Service vẫn có thể khỏe về hạ tầng |
| Pod bị thay sau khi xóa | Hành vi ReplicaSet mong đợi | Kiểm tra Pod owner, replicas, EndpointSlice |

### 13.3. Phân biệt `Pending` với `Running` nhưng chưa Ready

**Trường hợp A: Pod chưa schedule**

```text
Pod status: Pending
Event: FailedScheduling
```

Có thể do không đủ CPU/memory request, taint không có toleration, node selector/affinity hoặc volume topology. Thêm replica làm Pod nhiều hơn, **không tạo tài nguyên node**; node autoscaler, nếu có, mới có thể điều chỉnh capacity theo cấu hình.

**Trường hợp B: Pod Running, readiness fail**

```text
Pod phase: Running
Container: Running
Ready: False
```

Lúc này cần xem HTTP readiness path/port, listener, app initialization, `startupProbe` nếu có, dependency và logs. Có container đang chạy không có nghĩa Service nên gửi traffic tới nó.

### 13.4. Dữ liệu quan sát có độ trễ

Các controller cập nhật Kubernetes API bất đồng bộ; EndpointSlice controller cập nhật backend theo thay đổi Pod/Service. Vài giây sau apply, scale hoặc terminate Pod có thể quan sát:

- Deployment desired đã mới nhưng ReplicaSet chưa tăng.
- Pod đã có IP nhưng readiness chưa đạt.
- Pod Ready nhưng EndpointSlice đang cập nhật.
- EndpointSlice mới nhưng client đang dùng kết nối TCP cũ.

Khi debug, ghi nhận **thời điểm**, kiểm tra Events và theo dõi một khoảng hợp lý trước khi kết luận chênh lệch kéo dài là lỗi. Không xóa/recreate liên tục khi hệ thống đang bình thường hội tụ.

### 13.5. Nếu DNS lỗi thì test tầng nào?

Ví dụ:

```bash
kubectl -n deployment-lab exec http-client -- nslookup replica-web
kubectl -n deployment-lab exec http-client -- wget -qO- http://replica-web/
```

Phân tích:

1. `nslookup` thất bại nhưng Pod IP trực tiếp thông → ưu tiên kiểm tra DNS Pod, CoreDNS và network tới DNS.
2. DNS thành công nhưng ClusterIP thất bại, Pod IP trực tiếp thông → xem Service dataplane, selector, ports, EndpointSlice và policy.
3. DNS thành công, EndpointSlice Ready đầy đủ nhưng Pod IP trực tiếp không thông → xem CNI/routing/NetworkPolicy và ứng dụng.
4. Pod IP thông từ một node nhưng không từ node khác → xem cross-node networking, firewall, route/MTU và vị trí Pod.
5. HTTP 500 với kết nối thành công → bắt đầu từ ứng dụng/dependency thay vì chỉ thay Service selector.

---

## 14. ReplicaSet và Deployment trong thiết kế vận hành

### 14.1. Vì sao thường không tạo ReplicaSet trực tiếp?

Bạn *có thể* tạo ReplicaSet bằng manifest `apps/v1`, nhưng ReplicaSet chủ yếu quản lý số Pod phù hợp. Deployment cung cấp thêm quản lý rollout/revision và khả năng thay Pod template theo chiến lược cập nhật.

Với web/API stateless cần release, lựa chọn thông thường:

```text
Deployment → ReplicaSet → Pod
```

Không cần tự tạo ReplicaSet rồi tạo Deployment khác chọn cùng label, vì các controller có thể tranh chấp ownership/selector hoặc không hoạt động như mong đợi.

Khi nào không dùng Deployment?

- **StatefulSet** cho workload cần danh tính Pod và lưu trữ ổn định theo mô hình stateful.
- **DaemonSet** để chạy Pod trên tập node thích hợp, ví dụ node agent.
- **Job/CronJob** cho tác vụ hữu hạn hoặc có lịch.
- **Pod đơn lẻ** có thể phù hợp thử nghiệm rất nhỏ, nhưng không là chiến lược vận hành lâu dài cho dịch vụ cần self-healing.

### 14.2. `replicas: 3` không bằng ba failure domain

Ba Pod có thể đều chạy trên một node nếu không có yêu cầu phân bố và node đủ tài nguyên. Nếu node đó chết, cả ba backend cùng bị mất tạm thời.

Để cải thiện phân bố, có thể xem xét **topology spread constraints** hoặc **pod anti-affinity** theo nhu cầu và topology cluster.

Ví dụ phần bổ sung cho Pod template:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: replica-web
```

Đoạn trên là **mảnh Pod spec**, cần chèn đúng vào `spec.template.spec`; không phải manifest độc lập.

`ScheduleAnyway` là thiên hướng phân bố khi scheduler có thể, **không bảo đảm** mỗi replica nằm một node. Với ràng buộc cứng như `DoNotSchedule`, Pod có thể `Pending` nếu node/topology không đáp ứng. Hãy dùng giá trị tương thích với SLO/capacity và kiểm thử trên cluster đích.

### 14.3. Số replica cao không thay thế capacity planning

Mỗi Pod NGINX trong ví dụ yêu cầu:

```text
CPU request    = 50m
Memory request = 64Mi
```

Với 3 Pod (chỉ xét container NGINX):

```text
CPU request tổng    = 3 × 50m  = 150m
Memory request tổng = 3 × 64Mi = 192Mi
```

Nếu tăng lên 10 replica:

```text
CPU request tổng    = 10 × 50m  = 500m
Memory request tổng = 10 × 64Mi = 640Mi
```

Đây là tổng request **của container ứng dụng trong ví dụ**, chưa bao gồm các workload khác, sidecar, Pod overhead, daemon cấp node và lượng tài nguyên hệ thống dự trữ. Scheduler dùng requests và các ràng buộc để quyết định placement; limit/usage thực tế có thể lớn hơn.

Không chỉ đặt request cực thấp để tăng số Pod được schedule: node có thể bị quá tải, CPU throttling, OOM hoặc hiệu năng kém.

### 14.4. PDB và rolling update khác nhau

**PodDisruptionBudget (PDB)** giúp kiểm soát một số gián đoạn chủ động qua Eviction API, ví dụ drain node theo đúng cơ chế. PDB **không phải** là công cụ đảm bảo không bao giờ mất Pod và không trực tiếp thay thế `maxUnavailable` của Deployment trong rolling update.

Để giảm gián đoạn, cần kết hợp:

- Đủ replicas và phân bố failure domain hợp lý.
- Readiness có ý nghĩa và graceful termination.
- Requests/capacity cho rolling update.
- PDB cho voluntary disruption phù hợp.
- Service/Ingress/LB và client retry/timeout đúng.
- SLO/monitoring và phương án rollback.

### 14.5. Tách source of truth của replicas

Nếu Deployment được quản lý bằng GitOps, HPA hoặc công cụ phát hành, hãy xác định ai sở hữu `.spec.replicas`.

- Nếu manifest cố định replicas, cập nhật bằng PR/review và đồng bộ có kiểm soát.
- Nếu HPA điều khiển replicas, cấu hình autoscaling theo metrics và tránh các công cụ ghi đè không phối hợp.
- Nếu có can thiệp khẩn cấp `kubectl scale`, ghi nhận và thống nhất lại nguồn sau sự cố.
- Không chỉnh trực tiếp ReplicaSet do Deployment quản lý với kỳ vọng lâu dài.

Kubernetes giữ trạng thái mong muốn được gửi vào API; **nó không biết nguồn Git nào mới là chính thức** nếu không có GitOps/controller ngoài đồng bộ nguồn đó.

---

## 15. Đọc dữ liệu quan sát và xây tiêu chí kiểm thử

### 15.1. Các loại bằng chứng có mức độ mạnh khác nhau

| Bằng chứng | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| `kubectl apply` thành công | API đã nhận thao tác tạo/cập nhật | Pod chạy, app khỏe, Service phục vụ |
| `Deployment.spec.replicas=3` | Ý định có ba bản sao | Đã tạo đủ Pod |
| ReplicaSet `CURRENT=3` | Ba Pod được RS quản lý theo quan sát | Cả ba Pod Ready |
| Pod `Running` | Pod đã được gán node và ở phase Running | Container và nghiệp vụ khỏe |
| Pod `READY 1/1` | Container đạt điều kiện readiness được cấu hình | Mọi tính năng/người dùng đều thành công |
| EndpointSlice có ba địa chỉ `ready` | Service đã nhận biết các backend phù hợp | Mạng đến mọi backend chắc chắn thông |
| Từng Pod IP trả HTTP 200 và tên Pod | Từng replica phục vụ đường thử trực tiếp | Service load balancing/Ingress hoạt động |
| Service DNS + HTTP thành công | Đường test từ client tới Service và ít nhất một backend thông | Từng replica đều nhận traffic hoặc đạt SLO |
| Test tải và SLI/SLO đạt | Đường ứng dụng hoạt động trong kịch bản thử | Không có sự cố tương lai hoặc HA tuyệt đối |

### 15.2. Tiêu chí nghiệm thu lab

Sau khi tạo và kiểm tra, bạn có thể ghi lại kết quả:

```text
[ ] Đúng kubeconfig context và namespace deployment-lab.
[ ] Deployment tạo thành công; spec.replicas=3.
[ ] ReplicaSet có desired/current/ready phù hợp.
[ ] Ba Pod khác nhau tồn tại và READY 1/1.
[ ] Pod IP được cấp; ghi nhận node của từng Pod.
[ ] Service ClusterIP có selector app=replica-web và port 80.
[ ] EndpointSlice có backend ready tương ứng các Pod.
[ ] Client Pod phân giải DNS replica-web.
[ ] Client gọi HTTP qua Service và nhận served-by=...
[ ] Client gọi từng Pod IP và nhận đúng tên riêng.
[ ] Scale tăng số Pod; endpoint backend được cập nhật.
[ ] Xóa một Pod trong lab; ReplicaSet tạo lại Pod thay thế.
[ ] Sau rollout, Service vẫn dùng tên cũ và request vẫn thành công.
[ ] Đã phục hồi selector Service sau phép thử lỗi.
```

Các ô này là **bằng chứng kỹ thuật của lab**, không đủ thay chứng nhận production: còn cần security, observability, capacity, disaster recovery, TLS và load/performance test.

### 15.3. Quan sát liên tục khi chạy thật

Ở production, ngoài `kubectl get` nên theo dõi:

- Số **desired, available, ready, updated replicas** theo thời gian.
- Tỷ lệ request thành công, latency P95/P99, error rate theo Service/backend.
- Restart count, CrashLoopBackOff/ImagePullBackOff, liveness/readiness failures.
- CPU, memory, throttling, OOM, node pressure và pod scheduling latency.
- Số EndpointSlice ready endpoints và thay đổi bất thường.
- Thời gian rollout, khoảng gián đoạn và mức độ phân bố node/zone.
- Cảnh báo khi số available thấp hơn ngưỡng SLO trong thời gian đáng kể.

`kubectl top` cần Metrics Server/Metrics API; nếu không có, cần stack metrics khác. Không coi `kubectl get` là hệ thống alerting đầy đủ.

---

## 16. Bài tập mở rộng

### Bài tập A — Phân biệt Pod count và Ready count

Giả sử:

```text
Deployment desired:    3
ReplicaSet current:    3
Pod Ready:             2
Service ready backend: 2
```

**Câu hỏi:** Có thể nói Kubernetes đã tạo đủ bản sao không? Có thể nói đủ ba bản sao phục vụ không?

**Gợi ý:** ReplicaSet đã tạo đủ số Pod object, nhưng mới có hai backend Ready. Đọc `describe pod`/Events/Probe để tìm Pod còn lại; tăng replicas chưa chắc là cách sửa đúng.

### Bài tập B — Đổi Service selector

Trong Service, thay `app: replica-web` bằng `app: wrong-value` rồi apply lại. Không đổi Deployment.

**Câu hỏi:** Tại sao Deployment vẫn Ready mà client qua Service thất bại?

**Gợi ý:** Service selector không khớp Pod labels; Service không lấy Deployment theo tên. Kiểm tra EndpointSlice và phục hồi selector.

### Bài tập C — Service port và targetPort

Giữ Pod NGINX nghe cổng 80, đổi Service `port: 8080` nhưng `targetPort: http`.

**Câu hỏi:** Client phải dùng cổng nào ở Service? Backend vẫn nhận vào cổng nào?

**Gợi ý:** Client gọi `replica-web:8080`; Service chuyển đến cổng Pod tên `http`, tương ứng 80. Việc đổi Service port không tự đổi listener của NGINX.

### Bài tập D — Hai node nhưng có ba replicas

Quan sát `kubectl get pods -o wide`.

**Câu hỏi:** Nếu hai Pod nằm cùng Node A và một Pod ở Node B, cluster chịu được lỗi Node A mà vẫn còn ít nhất một replica không?

**Gợi ý:** Pod ở Node B có thể tiếp tục phục vụ nếu Service/network/dependency còn khỏe, nhưng capacity chỉ còn một replica trước khi scheduler phục hồi Pod; yêu cầu HA cần đánh giá thêm spread, node resources và SLO.

### Bài tập E — Một Pod luôn lỗi image pull

Giả sử một Pod mới báo `ImagePullBackOff` sau rollout.

**Câu hỏi:** ReplicaSet có đang làm sai công việc không? Tại sao thêm Service không giúp?

**Gợi ý:** ReplicaSet vẫn cố duy trì Pod; lỗi thuộc image/registry/node. Service chỉ chuyển traffic tới backend phù hợp, không sửa image.

### Bài tập F — Port-forward luôn trả cùng tên Pod

Bạn chạy `kubectl port-forward service/replica-web 8080:80`, sau đó `curl` 20 lần và luôn thấy cùng `served-by`.

**Câu hỏi:** Điều này có chứng minh Service không cân bằng tải?

**Gợi ý:** Không. Port-forward chọn một Pod làm đích phiên chuyển tiếp. Hãy thử qua ClusterIP từ một Pod client, xem EndpointSlice và kiểm tra từng Pod IP.

### Bài tập G — Scale từ ba lên năm bằng `kubectl scale`

Sau đó manifest vẫn ghi ba replica.

**Câu hỏi:** Có rủi ro gì khi pipeline/GitOps chạy lại?

**Gợi ý:** Drift/field ownership hoặc HPA có thể đưa số replica sang giá trị khác. Cần thống nhất nguồn quyền điều khiển replicas và cập nhật manifest nếu quyết định giữ năm.

---

## 17. Dọn dẹp tài nguyên sau thực hành

Trước khi xóa, xác nhận đúng cluster và namespace, **và bảo đảm namespace chỉ dành riêng cho bài lab**:

```bash
kubectl config current-context
kubectl -n deployment-lab get deployments,replicasets,pods,services
kubectl -n deployment-lab get persistentvolumeclaims
kubectl -n deployment-lab get configmaps,secrets
```

Xóa riêng Pod client nếu không còn cần:

```bash
kubectl -n deployment-lab delete pod http-client
```

Nếu muốn giữ namespace:

```bash
kubectl -n deployment-lab delete deployment replica-web
kubectl -n deployment-lab delete service replica-web
```

Kubernetes sẽ dọn các Pod/ReplicaSet thuộc Deployment theo cơ chế owner reference và garbage collection, tùy deletion propagation policy và tiến độ controller. Không tự kết luận mọi tài nguyên liên quan bị xóa tức thời.

Nếu namespace hoàn toàn do bạn tạo và **không chứa tài nguyên chung/dữ liệu cần giữ**, có thể dọn toàn bộ:

```bash
kubectl delete namespace deployment-lab
```

**Cảnh báo:** Xóa namespace còn xóa các tài nguyên namespaced khác bên trong, kể cả những loại `kubectl get all` không hiển thị. PVC có thể kéo theo xử lý PV/backend theo reclaim policy. Không dùng lệnh trên nếu namespace shared hoặc chứa dữ liệu quan trọng.

---

## 18. Các nhầm lẫn thường gặp

**“Deployment khai báo 3 replica nghĩa là luôn có 3 Pod đang phục vụ.”**  
Không. `spec.replicas=3` là desired state; scheduler/runtime/probe/quota/dependency có thể khiến số Ready thấp hơn.

**“Có ba Pod thì chắc chắn có ba node hoặc ba vùng khả dụng.”**  
Không. Scheduler đặt Pod theo requests/ràng buộc; nếu cần phân bố, phải khai báo topology spread/anti-affinity và có hạ tầng phù hợp.

**“Service tự biết Deployment nào cùng tên.”**  
Không. Service chọn Pod qua selector và nhãn Pod; tên Service không ràng buộc tự động với tên Deployment.

**“ClusterIP hiện ra nghĩa là ứng dụng phục vụ.”**  
Không. Service có thể không có endpoint, endpoint chưa Ready, targetPort sai hoặc ứng dụng lỗi.

**“Chỉ cần `kubectl port-forward service` để kiểm chứng load balancing.”**  
Không. Port-forward chọn một Pod làm đích phiên debug, không thay thế test qua ClusterIP/dịch vụ thông thường.

**“Gọi HTTP mười lần phải thấy đủ ba tên Pod.”**  
Không. Không có cam kết một request một backend hay công bằng tuyệt đối; cần đối chiếu EndpointSlice và test trực tiếp từng Pod.

**“ReplicaSet có thể thay Deployment trong mọi trường hợp.”**  
ReplicaSet bảo đảm Pod count nhưng Deployment cung cấp lifecycle rollout/revision thuận tiện. Với web/API stateless, Deployment thường là lựa chọn phù hợp.

**“Xóa một Pod trong Deployment tức là xóa hẳn bản sao khỏi cấu hình.”**  
Không. ReplicaSet tạo Pod thay thế để đưa số lượng về desired state; muốn đổi số bản sao thì thay `.spec.replicas`.

**“`maxUnavailable: 0` bảo đảm không downtime.”**  
Không. Nó điều chỉnh hành vi rolling update có kiểm soát; sự cố node/network/app hoặc readiness không đúng vẫn có thể gây gián đoạn.

**“Có EndpointSlice là backend chắc chắn đúng.”**  
Không. Phải xem địa chỉ, conditions, cổng và test đường request. EndpointSlice là dữ liệu discovery, không phải synthetic health test.

---

## 19. Câu hỏi tự đánh giá

**1. Vì sao nên tạo Deployment thay vì ba Pod độc lập cho web API?**  
Vì Deployment/ReplicaSet duy trì desired replicas, tạo Pod thay thế, hỗ trợ rollout và quản lý Pod template. Ba Pod tạo thủ công không có cùng cơ chế controller.

**2. Deployment tạo ReplicaSet hay Service tạo ReplicaSet?**  
Deployment controller tạo/quản lý ReplicaSet; Service không tạo Pod hoặc ReplicaSet.

**3. Service selector `app: web` lấy nhãn ở đâu?**  
Từ **metadata.labels của Pod**, không từ tên Deployment và cũng không chỉ từ labels của chính Service.

**4. `Deployment READY 2/3` nhưng ReplicaSet `CURRENT=3`: có bao nhiêu bản sao phục vụ?**  
Mới có hai Pod đạt điều kiện Ready theo dữ liệu quan sát. Cần xác minh EndpointSlice và request path để biết backend đang phục vụ thực tế.

**5. Tại sao tên Service giữ nguyên sau rolling update dù Pod IP đổi?**  
Service là object ổn định; EndpointSlice/dataplane cập nhật backend theo selector/readiness.

**6. Service có ClusterIP nhưng HTTP timeout: cần kiểm tra gì?**  
Service selector/ports, EndpointSlice ready addresses, Pod IP trực tiếp, DNS, CNI/NetworkPolicy, app listener và logs.

**7. Port-forward vào Service rồi gọi 10 lần đều tới một Pod, có đáng lo không?**  
Chưa. Port-forward gắn phiên với một backend; test qua ClusterIP từ client trong cluster.

**8. Nếu một Pod bị xóa, điều gì đưa số Pod về ba?**  
ReplicaSet controller tạo Pod thay thế theo desired replicas của ReplicaSet, còn Deployment quản lý ReplicaSet tương ứng.

**9. Nếu Pod không `Ready` do sai readiness path, tăng replicas có sửa được không?**  
Không sửa nguyên nhân. Mỗi Pod mới có thể tiếp tục fail; cần sửa probe hoặc endpoint app.

**10. `maxSurge: 1` và `maxUnavailable: 0` cần gì để rollout được?**  
Cần capacity cho Pod mới, image/routing/probe hoạt động và đủ điều kiện availability. Đây không phải đảm bảo zero downtime trước mọi lỗi.

**11. Scale từ 3 lên 5 có làm Service đổi IP không?**  
Thông thường không; Service giữ ClusterIP khi object còn tồn tại, chỉ danh sách backend thay đổi.

**12. Vì sao có thể thấy hai ReplicaSet sau khi rollout?**  
ReplicaSet cũ có thể giữ lịch sử revision ở 0 replica, trong khi ReplicaSet mới quản lý Pod template hiện hành.

**13. Khi nào Pod IP trực tiếp thông nhưng Service vẫn lỗi?**  
Khi Service selector không có backend phù hợp, targetPort sai, dataplane Service hoặc NetworkPolicy liên quan có vấn đề.

**14. Muốn ba replicas phân bố trên ba node, chỉ `replicas: 3` có đủ không?**  
Không. Cần scheduler constraints/topology spread/anti-affinity và ít nhất ba node đủ điều kiện/tài nguyên nếu muốn yêu cầu phân bố cứng.

**15. Pod phase `Running` đã đủ để được gửi traffic chưa?**  
Chưa. Cần readiness và backend conditions phù hợp, cùng kiểm tra đường request/ứng dụng.

**16. HPA tăng replicas nhưng Pod mới `Pending` chứng minh điều gì?**  
HPA thay desired replica; scheduler vẫn phải có node đủ requests/ràng buộc. Cần kiểm tra capacity/quota/autoscaler, không chỉ HPA.

**17. Vì sao không nên chỉnh trực tiếp ReplicaSet thuộc Deployment để phát hành?**  
Deployment là cấp quản lý nguồn Pod template/rollout; can thiệp ReplicaSet live có thể bị reconciliation ghi đè hoặc tạo kết quả không dự kiến.

**18. Khi dọn lab, vì sao không dùng `kubectl delete namespace` trên môi trường dùng chung?**  
Vì lệnh xóa mọi tài nguyên namespaced bên trong, có thể làm gián đoạn workload và gây mất dữ liệu theo chính sách storage.

---

## 20. Tổng kết: quy trình kiểm chứng chuẩn

| Bước | Lệnh/cách làm | Câu hỏi cần trả lời |
| --- | --- | --- |
| 1. Xác định đích | `kubectl config current-context` | Có đúng cluster và namespace? |
| 2. Khai báo | Manifest Deployment + Service | Labels/selectors, port, replica và probes có khớp? |
| 3. Kiểm tra | `apply --dry-run`, `kubectl diff` khi phù hợp | API/schema/admission có chấp nhận không? |
| 4. Apply | `kubectl apply -f replica-web.yaml` | API đã tạo/cập nhật object? |
| 5. Deployment | `get/describe deployment`, `rollout status` | Desired/ready/available/updated có hội tụ? |
| 6. ReplicaSet | `get rs` | Có các Pod phù hợp và đúng revision? |
| 7. Pod | `get pods -o wide`, `describe pod` | Từng Pod Ready, ở node nào, có lỗi/restart không? |
| 8. Service | `get/describe service` | ClusterIP, selector, port/targetPort đúng? |
| 9. EndpointSlice | `get endpointslices -o yaml` | Các backend và conditions phù hợp? |
| 10. Test riêng lẻ | Gọi HTTP tới từng Pod IP | Mỗi bản sao thực sự phục vụ được? |
| 11. Test qua Service | Client Pod gọi `http://replica-web` | DNS + dataplane + ít nhất một backend hoạt động? |
| 12. Tính đàn hồi | Scale và thử xóa một Pod trong lab | Controller tạo/thay thế Pod, Service cập nhật backend? |
| 13. Release | `rollout status`, `history` và smoke test | Pod template mới phục vụ đúng, có phương án rollback? |
| 14. Dọn dẹp | Xóa đúng resource/namespace lab | Không ảnh hưởng tài nguyên và dữ liệu người khác? |

**Kết luận:** Deployment diễn đạt **cần bao nhiêu Pod và chạy phiên bản nào**; ReplicaSet thực hiện **duy trì số Pod**; Service cung cấp **điểm truy cập ổn định** đến Pod được chọn; EndpointSlice phản ánh các backend hiện tại. Kiểm chứng đúng phải đi từ **manifest → Deployment/ReplicaSet → từng Pod Ready → EndpointSlice → HTTP tới từng Pod → HTTP qua Service**. Cách tiếp cận này giúp phát hiện lỗi ở đúng lớp, làm rõ khả năng tự phục hồi và triển khai/cập nhật workload theo nguyên tắc trạng thái mong muốn, có quan sát và vận hành an toàn.

### Tài liệu tham khảo

- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Deployment, rollout, strategy và ReplicaSet.
- [ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Duy trì replicas, selectors và ownership.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service IP, selector và target port.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — Backend discovery và endpoint conditions.
- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod template, scheduling và vòng đời.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Điều kiện container sẵn sàng.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — Node placement và ràng buộc.
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/) — Phân bố Pod giữa node/zone.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — Scale theo metrics.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Quan sát, restart và rollback Deployment.
