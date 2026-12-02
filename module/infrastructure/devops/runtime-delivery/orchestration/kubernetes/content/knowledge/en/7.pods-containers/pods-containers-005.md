# Phân biệt cổng khai báo `containerPort` với cổng thực tế ứng dụng lắng nghe

> **Chương: Pod và container.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và vận hành an toàn. Ở đây ta tập trung vào một nhầm lẫn thường dẫn đến lỗi kết nối: **khai báo cổng trong manifest không đồng nghĩa ứng dụng đã mở cổng đó**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `spec.containers[].ports[].containerPort` với socket mà tiến trình ứng dụng thực sự **bind/listen**.
2. Giải thích mối quan hệ giữa `containerPort`, `Service.spec.ports[].port`, `targetPort`, `nodePort` và `hostPort`.
3. Xác định khi nào khai báo `containerPort` là tùy chọn, khi nào tên cổng (`name`) ảnh hưởng Service/probe/chính sách mạng.
4. Phân tích vì sao ứng dụng chỉ nghe `127.0.0.1` có thể chạy được bên trong Pod nhưng không nhận request gửi đến **Pod IP**.
5. Đọc manifest Deployment/Service, kiểm tra cổng thực tế, chẩn đoán lỗi `connection refused`, timeout và tình huống Pod Ready nhưng Service không phục vụ được.

## 1. Một cổng có hai mặt: khai báo và thực tế

Trong Kubernetes, **Pod** là đơn vị triển khai, còn **container** chứa tiến trình ứng dụng. Tiến trình tự quyết định nó mở socket ở đâu, thường thông qua code, biến môi trường, tham số command-line hoặc tệp cấu hình. Ví dụ, một HTTP server có thể gọi thao tác tương đương `listen("0.0.0.0:8080")` và bắt đầu phục vụ TCP/8080.

Manifest có thể mô tả cổng đó như sau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-example
spec:
  containers:
    - name: web
      image: nginx:1.27
      ports:
        - name: http
          containerPort: 80
          protocol: TCP
```

`containerPort: 80` nói rằng **container dự kiến dùng TCP port 80**; nó **không ra lệnh** cho Nginx lắng nghe trên cổng 80, không mở firewall và không công bố cổng ra Internet. Với cấu hình mặc định thông thường của image `nginx:1.27`, Nginx lắng nghe cổng 80 **do cấu hình Nginx**, không phải vì có `containerPort: 80` trong Pod.

Nếu sửa duy nhất `containerPort: 80` thành `containerPort: 8080` nhưng giữ nguyên image/config Nginx, Nginx **không tự chuyển** sang port 8080. Ngược lại, nếu bỏ hoàn toàn phần `ports:` khỏi Pod mà Nginx vẫn lắng nghe cổng 80, một kết nối đến **Pod IP:80** có thể hoạt động khi đường mạng/chính sách cho phép.

| Khía cạnh | Khai báo `containerPort` | Socket thực sự lắng nghe |
|---|---|---|
| Xuất hiện ở đâu? | PodSpec: `spec.containers[].ports[].containerPort` (hoặc Pod template của Deployment). | Trong tiến trình đang chạy và network namespace của Pod. |
| Do ai thiết lập? | Người viết manifest/công cụ triển khai. | Ứng dụng hoặc tiến trình server dựa trên cấu hình runtime. |
| Có làm chương trình mở cổng? | **Không.** | **Có**, khi tiến trình bind thành công và gọi listen (với TCP). |
| Có bắt buộc để truy cập Pod IP bằng cổng số? | **Không**, với networking thông thường. | **Có**: phải có listener phù hợp và đường mạng được phép. |
| Có dùng để đặt tên cổng? | **Có**, bằng `name`, hữu ích cho Service, probe và một số NetworkPolicy. | Tên cổng trong Kubernetes không phải thuộc tính của socket hệ điều hành. |
| Có thể lệch nhau? | Có, và API server có thể vẫn chấp nhận manifest hợp lệ về schema. | Lệch cổng khiến các client/probe gửi đến địa chỉ sai gặp lỗi. |

**Điểm cốt lõi:** `containerPort` là **metadata khai báo trong PodSpec**, còn port đang mở là **trạng thái thực tế của tiến trình và network namespace**. Kubernetes không kiểm tra rằng ứng dụng thật sự đang nghe đúng `containerPort` tại thời điểm tạo Pod.

## 2. Điều gì thật sự khiến ứng dụng lắng nghe một cổng?

Khi khởi động, ứng dụng đọc cấu hình và tạo socket. Các nguồn cấu hình thường gặp:

- **Tham số khởi động:** ví dụ `--port=8080` hoặc `--listen=0.0.0.0:8080` nếu phần mềm hỗ trợ.
- **Biến môi trường:** ví dụ `PORT=8080` **chỉ có tác dụng nếu ứng dụng được lập trình/ cấu hình để đọc biến này**.
- **Tệp cấu hình:** ví dụ trong Nginx, chỉ thị `listen 80;` trong cấu hình server xác định cổng.
- **Mặc định của ứng dụng/image:** phần mềm có thể mặc định lắng nghe 80, 8080, 3000 hoặc cổng khác.

Ví dụ **giả định** một ứng dụng đã được lập trình nhận biến `HTTP_PORT`:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api:1.0
    env:
      - name: HTTP_PORT
        value: "8080"
    ports:
      - name: http
        containerPort: 8080
```

Đoạn trên chỉ là **trích đoạn cấu hình**; `registry.example.com/team/api:1.0` là tên image minh họa, không phải image có thể chắc chắn kéo và chạy. Biến `HTTP_PORT` không phải chuẩn mà Kubernetes buộc mọi ứng dụng phải hiểu. Nếu ứng dụng không đọc biến đó, `containerPort: 8080` cũng không cứu được lỗi. Với một server thực tế, hãy xem tài liệu và log khởi động để biết cú pháp cấu hình chính xác.

### 2.1 Địa chỉ bind: `127.0.0.1` khác `0.0.0.0`

Một socket được xác định không chỉ bằng **số cổng**, mà còn bằng **địa chỉ IP** và **giao thức**. Với IPv4, phân biệt:

| Ứng dụng lắng nghe | Bên trong cùng Pod | Pod khác truy cập qua Pod IP | Ghi chú |
|---|---|---|---|
| `127.0.0.1:8080` | Thường truy cập được từ container khác **cùng Pod** qua localhost. | **Không** đến được listener này bằng Pod IP. | Chỉ bind loopback của network namespace Pod. |
| `0.0.0.0:8080` | Có thể truy cập qua loopback và Pod IP nếu không bị chính sách/chặn mạng. | Có thể truy cập qua Pod IP nếu route và NetworkPolicy cho phép. | Bind tất cả địa chỉ IPv4 cục bộ. |
| `<Pod-IP>:8080` | Có thể truy cập qua địa chỉ Pod IP. | Có thể truy cập qua Pod IP nếu mạng cho phép. | Phụ thuộc IP gán lúc chạy; không nên hard-code IP Pod trong app. |
| `[::]:8080` | Phụ thuộc cấu hình IPv6 và tùy chọn socket. | Phụ thuộc cluster IPv6/dual-stack và socket. | Không giả định tương đương `0.0.0.0` trong mọi môi trường. |

Các container thường **chia sẻ network namespace của cùng Pod**, nghĩa là chia sẻ Pod IP và tập cổng. Hai container trong **cùng Pod** không thể cùng lúc bind cùng địa chỉ/giao thức/cổng theo cách xung đột, dù mỗi container khai báo `containerPort` giống hoặc khác nhau. Hai **Pod riêng** có địa chỉ IP riêng nên có thể cùng nghe cổng 8080 mà không xung đột.

Ví dụ ứng dụng web khởi động và chỉ nghe `127.0.0.1:8080`: `curl http://127.0.0.1:8080` từ trong Pod có thể thành công, nhưng Service trỏ đến Pod IP:8080 sẽ không truy cập được. Khắc phục ở **cấu hình bind của ứng dụng**, ví dụ dùng `0.0.0.0` nếu phù hợp chính sách, rồi khởi động lại/rollout theo quy trình. Đổi riêng `containerPort` sẽ không thay đổi địa chỉ bind.

### 2.2 TCP và UDP cũng là phần của cổng

`protocol` trong `containerPort` mặc định là `TCP` nếu bỏ qua; Kubernetes cũng hỗ trợ những giao thức khác theo kiểu tài nguyên/capability. Một tiến trình nghe **UDP/5353** không tự xử lý kết nối **TCP/5353**. Phải kiểm tra cả số cổng **và giao thức** trong app, Pod, Service và công cụ test.

## 3. Phân biệt các trường có chữ “port”

| Trường / khái niệm | Vị trí / tác dụng | Có làm ứng dụng tự nghe cổng không? |
|---|---|---|
| `containerPort` | PodSpec, khai báo số cổng dự kiến của container; có thể đặt `name`. | **Không**. |
| `hostPort` | PodSpec, yêu cầu ánh xạ một cổng trên **node** vào cổng container theo cơ chế CNI/runtime. | **Không**; còn cần app nghe ở đích. Làm tăng ràng buộc scheduling/cổng node. |
| `hostNetwork: true` | PodSpec dùng network namespace của node, khiến cổng app có thể trùng/chiếm cổng trên node. | **Không**; chỉ thay đổi không gian mạng nơi app chạy. |
| `Service.spec.ports[].port` | Cổng client gọi trên **địa chỉ Service** (`ClusterIP`, v.v.). | **Không**. |
| `Service.spec.ports[].targetPort` | Cổng đích trên **Pod** mà Service chuyển tiếp đến, có thể là số hoặc tên cổng. | **Không**; app phải nghe đúng cổng đích. |
| `Service.spec.ports[].nodePort` | Cổng trên node cấp cho Service kiểu `NodePort` hoặc `LoadBalancer` khi có NodePort tương ứng. | **Không**; chỉ tạo một đường truy cập/định tuyến ở lớp Service. |
| `Ingress` / Gateway | Quy tắc định tuyến tới backend Service (còn phụ thuộc controller). | **Không**; có thêm hop mạng, TLS, host/path và health check. |
| `kubectl port-forward` | Đường chuyển tiếp tạm từ máy chạy `kubectl` qua API/kubelet đến Pod, hoặc chọn Pod qua một đối tượng như Service. | **Không**; cần listener thật ở cổng đích. |
| `EXPOSE` trong Dockerfile | Metadata mô tả cổng ứng dụng dự kiến sử dụng trong image. | **Không**; cũng không tự publish cổng qua Kubernetes. |

Trong Service, nếu không ghi `targetPort`, mặc định thường bằng `port`. Vì vậy Service mở `port: 80` nhưng ứng dụng chỉ nghe 8080 sẽ không hoạt động đúng nếu bạn bỏ `targetPort` mà không nhận ra.

### 3.1 Đường đi của một request qua Service

Giả sử ứng dụng đã thực sự nghe TCP/8080 ở Pod IP, còn Service cung cấp cổng 80:

```mermaid
flowchart LR
    C["Client trong cluster"] -->|"TCP tới Service:80"| S["Service web / ClusterIP:80"]
    S -->|"targetPort: 8080"| P["Pod IP:8080"]
    P --> A["Tiến trình app đang LISTEN TCP:8080"]
```

`Service` cung cấp IP/tên truy cập ổn định và chọn các Pod theo nhãn. Phần chuyển tiếp đến Pod có thể được triển khai bằng kube-proxy hoặc cơ chế dataplane thay thế, tùy cluster. Việc Service **tồn tại** không chứng minh Pod đang nghe đúng cổng hoặc endpoint đã sẵn sàng.

### 3.2 Cổng có tên và cổng dạng số

Kubernetes cho phép đặt tên cổng trên container:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

Service có thể trỏ bằng **số**:

```yaml
ports:
  - port: 80
    targetPort: 8080
    protocol: TCP
```

Hoặc trỏ bằng **tên**:

```yaml
ports:
  - port: 80
    targetPort: http
    protocol: TCP
```

Khi `targetPort` là **số**, Kubernetes dùng số đó để chọn cổng đích; Pod không bắt buộc phải khai báo `containerPort`. Khi `targetPort` là **tên**, Kubernetes cần phân giải tên dựa trên các named port đã khai báo trong Pod tương ứng; tên `http` không được tự suy ra từ `Service.metadata.name` hoặc tên container. Tên cổng có thể giúp Service trỏ đến nhiều phiên bản Pod dùng số cổng nội bộ khác nhau, miễn mỗi Pod định nghĩa tên tương ứng và app thật sự nghe đúng số cổng của nó.

**Bẫy điển hình:** Pod khai báo `name: http, containerPort: 8080`, trong khi Nginx thực tế chỉ nghe 80. Service `targetPort: http` sẽ trỏ đến 8080, gây lỗi. Nếu sửa Service thành `targetPort: 80` theo số, lưu lượng có thể vào Nginx trên 80 dù `containerPort` vẫn khai báo sai; nhưng metadata gây hiểu nhầm và các probe hoặc policy dùng tên vẫn có thể sai. Cách bền vững là thống nhất **cổng app thực sự nghe, khai báo named port, `targetPort`, probe và cấu hình liên quan**.

Một số cấu hình như `httpGet.port` trong readiness/liveness probe có thể dùng **số hoặc tên cổng**. Nếu dùng tên, tên phải được khai báo và phân giải được trong Pod. Ngược lại, dạng số của HTTP probe không đòi hỏi `containerPort` được khai báo. Các kiểu probe khác nhau có quy tắc khác nhau; ví dụ gRPC probe dùng cổng dạng số và cần kiểm tra yêu cầu riêng trước khi áp dụng.

## 4. Ví dụ Deployment và Service hoạt động nhất quán

Đây là ví dụ dùng Nginx mặc định thường nghe **TCP/80**. Cần một namespace lab tên `ports-lab` đã tồn tại; nội dung sau lưu vào `web.yaml` và **chỉ triển khai vào môi trường bạn được phép thay đổi**.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: ports-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: ports-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Đọc đường đi theo đúng ba mức:

1. **Ứng dụng:** Nginx mặc định của image này được cấu hình nghe **TCP/80** trong container; nếu image/config đã tùy biến, phải kiểm tra lại bằng quan sát runtime.
2. **PodSpec:** `containerPort: 80` và `name: http` mô tả cổng của container; readiness probe dùng tên `http` nên hướng tới cổng 80 trên Pod theo cơ chế probe.
3. **Service:** Client gọi `web.ports-lab.svc:80`; Service chọn Pod có `app: web`, phân giải `targetPort: http` thành 80 theo named port của Pod rồi chuyển tiếp đến IP Pod:80. NetworkPolicy, CNI, DNS, độ sẵn sàng EndpointSlice và giới hạn truy cập vẫn có thể ảnh hưởng đường đi này.

**Chú ý về namespace:** Service và Pod mà Service chọn phải ở cùng namespace. Khai báo cổng đúng không giúp sửa lỗi `selector` sai hoặc Service/POD nằm khác namespace.

## 5. Thử hai lỗi cổng có chủ đích để hiểu tác động

Các đoạn dưới đây là **biến thể minh họa**, không phải manifest production. Chỉ thử trong lab và quay lại cấu hình đúng sau thử nghiệm.

### 5.1 Khai báo 8080 nhưng ứng dụng vẫn nghe 80

Giữ nguyên image/config Nginx của ví dụ trước, nhưng sửa ở Pod template:

```yaml
ports:
  - name: http
    containerPort: 8080  # Chỉ đổi metadata; Nginx mặc định vẫn nghe 80.
```

Giữ Service `targetPort: http` và readiness probe `port: http`. Khi đó:

- API server vẫn có thể nhận manifest hợp lệ.
- Service phân giải `http` thành **8080**, nhưng không có listener trên Pod IP:8080.
- HTTP readiness probe cũng thử **8080**, thường thất bại nên Pod không được đánh dấu Ready; Service có thể không có endpoint sẵn sàng. Một số client còn gặp lỗi ở tầng định tuyến dù Pod đang `Running`.
- `kubectl get pods` có thể hiển thị `Running` nhưng `READY 0/1`: **container process đang chạy** khác với **đã sẵn sàng nhận request**.

Khôi phục `containerPort: 80` (hoặc cấu hình Nginx thật sự lắng nghe 8080, rồi cập nhật toàn bộ đường đi và probe) sẽ đưa các thành phần về nhất quán.

### 5.2 Ứng dụng chỉ bind loopback

Một ứng dụng tùy biến chỉ nghe `127.0.0.1:8080` trong Pod có thể đáp ứng lệnh `curl` từ chính container đó. Tuy nhiên, kubelet HTTP probe mặc định truy cập **Pod IP** chứ không dùng loopback trong container; Service cũng chuyển đến Pod IP. Do đó probe và request qua Service thường không tới listener loopback.

Giải pháp là cấu hình listener trên địa chỉ có thể tiếp cận qua Pod IP, thường `0.0.0.0:8080` trong Pod IPv4, và giữ chính sách mạng/RBAC/phân quyền theo yêu cầu. Không thử sửa bằng `hostPort`, `NodePort` hay mở ingress trước khi xác nhận ứng dụng thật sự nghe ở địa chỉ/port đích.

## 6. Kiểm tra và khắc phục sự cố cổng từ ngoài vào trong

Quy trình kiểm tra nên đi theo **đường request**: client → DNS/Service → EndpointSlice/Pod IP → listener ứng dụng. Dùng đúng context và namespace, quan sát lỗi thực tế trước khi thay đổi cấu hình.

### Bước 1 — Kiểm tra cấu hình đã được Kubernetes lưu (chỉ đọc)

```bash
kubectl config current-context
kubectl get deployment web -n ports-lab -o yaml
kubectl get service web -n ports-lab -o yaml
kubectl get pods -n ports-lab -l app=web -o wide
kubectl get endpointslices -n ports-lab -l kubernetes.io/service-name=web -o yaml
kubectl describe deployment web -n ports-lab
```

Đối chiếu `containerPort`, `name`, `protocol` và Service `port`/`targetPort`; kiểm tra `metadata.labels` trên **Pod template** có khớp Service `spec.selector`; xem EndpointSlice có địa chỉ Pod và trạng thái sẵn sàng hay không. Một Service không có EndpointSlice/endpoint hợp lệ có thể do selector, readiness, namespace hoặc controller; không nên kết luận ngay là sai cổng.

### Bước 2 — Quan sát listener thực tế (nếu image có công cụ)

Chọn Pod cụ thể từ lệnh `kubectl get pods ...`, rồi kiểm tra log và tiến trình; thay `<ten-pod>` bằng tên thật:

```bash
kubectl logs -n ports-lab <ten-pod> -c nginx
kubectl exec -n ports-lab <ten-pod> -c nginx -- sh -c 'command -v ss && ss -lnt'
```

`ss` hiển thị socket TCP đang lắng nghe trong network namespace của Pod; cột local address giúp phân biệt `127.0.0.1:80` với `0.0.0.0:80`. Tuy nhiên, **nhiều image tối giản không chứa `ss`, `netstat`, shell hoặc `curl`**; lệnh trên lỗi vì thiếu công cụ **không chứng minh** ứng dụng không nghe. Khi đó dùng log ứng dụng, metric, công cụ debug đã được tổ chức cho phép hoặc container chẩn đoán thích hợp; chỉ chạy lệnh ở môi trường có quyền và kiểm soát dữ liệu nhạy cảm.

### Bước 3 — Kiểm tra đường Service thông qua port-forward

Sau khi triển khai ví dụ trong lab, ở **terminal thứ nhất**:

```bash
kubectl port-forward -n ports-lab service/web 18080:80
```

Và ở **terminal thứ hai** trên máy đang chạy `kubectl`:

```bash
curl --verbose --max-time 5 http://127.0.0.1:18080/
```

Ở đây `18080` là cổng **cục bộ trên máy của bạn**, `80` là cổng của **Service**; `kubectl` chọn một Pod backend để forward tới cổng đích tương ứng. Nếu muốn kiểm tra trực tiếp một Pod đã biết, có thể dùng `kubectl port-forward -n ports-lab pod/<ten-pod> 18080:80`. `port-forward` tạo kênh riêng qua API/kubelet; **nó không kiểm thử đầy đủ DNS, đường Service ClusterIP, NodePort, ingress hoặc NetworkPolicy như lưu lượng bình thường giữa các Pod**. Kết quả thành công chỉ chứng minh đường chuyển tiếp đã chọn và listener phía Pod đang phản hồi.

### Bước 4 — Kiểm tra từ một Pod khác trong cluster

Nếu đã có một Pod chẩn đoán **được phép sử dụng** trong namespace `ports-lab`, hãy gửi request đến `http://web.ports-lab.svc:80/` bằng công cụ HTTP của Pod đó và quan sát kết quả. Khi dùng một Pod chẩn đoán ở namespace khác, tên đầy đủ có namespace giúp tránh nhầm Service; kết quả còn chịu tác động của NetworkPolicy, DNS, Service proxy/dataplane và trạng thái endpoint.

Không tạo một Pod công cụ hoặc mở quyền mạng trên production chỉ để thực hiện bài tập. Nếu công cụ báo **HTTP 404/503**, cần phân biệt response do chính ứng dụng/ingress trả về với lỗi TCP; status code HTTP cho thấy ít nhất một bên đã xử lý request HTTP.

### Bước 5 — Kiểm tra readiness, sự kiện và thực tế rollout

```bash
kubectl rollout status deployment/web -n ports-lab --timeout=120s
kubectl describe pod -n ports-lab <ten-pod>
kubectl get events -n ports-lab --sort-by=.metadata.creationTimestamp
```

`kubectl rollout status` giúp chờ Deployment đạt trạng thái rollout theo controller, nhưng không chứng minh mọi đường truy cập tới ứng dụng đều lành mạnh. `kubectl describe pod` có thể báo `Readiness probe failed: ... connect: connection refused`, gợi ý sai cổng/địa chỉ bind hoặc tiến trình chưa sẵn sàng. Một trạng thái `Ready` cũng có thể gây hiểu nhầm nếu probe kiểm tra cổng/đường dẫn khác với đường traffic thật.

## 7. Phân biệt triệu chứng để xử lý đúng lớp

| Triệu chứng | Khả năng thường gặp | Cách kiểm chứng và khắc phục |
|---|---|---|
| `connection refused` khi gọi Pod IP:8080 | Không có listener tại IP:port đó, app chưa chạy, bind loopback, hoặc dataplane trả reset. | Xem log, listener, địa chỉ bind; thử đúng port đã được app cấu hình; kiểm tra EndpointSlice/proxy nếu qua Service. |
| Kết nối bị timeout | NetworkPolicy, firewall, CNI, route, endpoint không tới được hoặc app treo không trả lời. | Kiểm tra DNS → Service → EndpointSlice → Pod IP, policy và log/metric; không tự suy ngay do `containerPort`. |
| Pod `Running` nhưng `READY 0/1` | Probe sai port/path/protocol, app chưa khởi động xong hoặc không đáp ứng. | So readiness/startup probe với listener/app health endpoint, xem events. |
| Service có IP nhưng không có endpoint sẵn sàng | Selector sai, Pod khác namespace, Pod chưa Ready hoặc endpoint controller gặp vấn đề. | So nhãn Pod, `spec.selector`, namespace và `EndpointSlice`. |
| `targetPort: http` không hoạt động | Pod thiếu named port `http` hoặc tên trỏ sang số cổng không có listener. | So `ports[].name` trong Pod, số `containerPort`, log/ socket app; sửa khớp. |
| `targetPort: 8080` vẫn hoạt động khi Pod không khai báo `containerPort` | Service dùng cổng số; ứng dụng thật sự nghe 8080 và mạng cho phép. | Đây là hành vi hợp lệ; cân nhắc thêm khai báo để tài liệu hóa và dùng named ports. |
| Truy cập `localhost:8080` trong container được, nhưng từ Pod khác thất bại | App chỉ bind `127.0.0.1` hoặc bị chặn mạng. | Kiểm tra local address của listener và thử Pod IP; cấu hình bind đúng hoặc sửa policy. |
| `kubectl port-forward` thành công nhưng truy cập Service từ Pod khác lỗi | Đường port-forward bỏ qua một phần đường mạng Service/DNS/NetworkPolicy. | Kiểm tra trực tiếp DNS, Service, EndpointSlice, policies và dataplane trong cluster. |
| `NodePort` đã cấp nhưng không truy cập được từ ngoài | Chưa có đường đến node, firewall/cloud security rule, Service thiếu endpoint hoặc app sai port. | Kiểm tra kết nối đến node, policy và mapping NodePort → Service port → targetPort → listener. |

### Readiness probe không mở cổng

`readinessProbe.httpGet.port: http` bảo kubelet **gửi yêu cầu kiểm tra** đến cổng tên `http`; nó không khởi chạy HTTP server. `livenessProbe` giúp phát hiện container cần khởi động lại, còn `startupProbe` có thể trì hoãn liveness/readiness cho ứng dụng khởi động chậm. Mỗi probe phải dùng đúng cổng và đường dẫn health endpoint mà ứng dụng thực sự phục vụ. Cấu hình probe sai có thể khiến Kubernetes tự gây gián đoạn dù tiến trình ứng dụng khỏe.

### Vì sao “mở port trong YAML” không đủ?

Để ứng dụng có thể nhận request, ít nhất cần: tiến trình đã chạy và nghe đúng **IP + port + protocol**; Service (nếu dùng) trỏ đúng endpoint; Pod đạt trạng thái sẵn sàng theo yêu cầu; CNI/NetworkPolicy, DNS, các hop mạng và quyền truy cập bên ngoài cho phép. `containerPort` chỉ đóng vai trò khai báo giữa các lớp này.

## 8. Bài tập thực hành có kiểm soát

**Bối cảnh:** Nhóm triển khai một web frontend vào namespace `ports-lab`. Bạn cần chứng minh Service port 80 tới đúng listener và hiểu tác động khi khai báo port sai. Thực hiện trên cluster lab được phép; các lệnh có `create` hoặc `apply` sẽ **thay đổi trạng thái cluster**.

**Chuẩn bị:**

```bash
kubectl config current-context
kubectl get namespace ports-lab

# Chỉ chạy nếu namespace chưa tồn tại và được phép tạo trên cluster lab:
kubectl create namespace ports-lab
```

Lưu `web.yaml` từ phần 4. Sau khi `ports-lab` tồn tại, kiểm tra và triển khai:

```bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml

# Các lệnh dưới đây ghi lên cluster lab:
kubectl apply -f web.yaml
kubectl rollout status deployment/web -n ports-lab --timeout=120s
kubectl get service web -n ports-lab -o yaml
kubectl get endpointslices -n ports-lab -l kubernetes.io/service-name=web
```

**Quan sát và giải thích:**

1. Đọc `web.yaml` và chỉ ra **cổng ứng dụng thực sự nghe**, `containerPort`, `Service.port`, `Service.targetPort`, readiness probe. Vì sao cả bốn nơi lại có giá trị 80 nhưng vai trò không giống nhau?
2. Dùng `kubectl port-forward -n ports-lab service/web 18080:80` và `curl` trên máy để kiểm tra đường chuyển tiếp. Vì sao kết quả này chưa chứng minh Pod khác có thể gọi Service qua DNS?
3. Trong bản sao thử nghiệm của manifest (không đụng production), chỉ đổi `containerPort: 80` thành `containerPort: 8080`. Dự đoán tác động đối với `targetPort: http` và readiness probe, rồi kiểm chứng bằng `kubectl describe pod`, EndpointSlice và log. Sau đó **khôi phục 80**.
4. Giả sử Service sửa thành `targetPort: 80` dạng số trong khi Pod vẫn khai báo `containerPort: 8080` sai: lưu lượng Service có nhất thiết thất bại không? Thành phần nào còn có thể gặp lỗi vì named port?
5. Giả sử app tùy biến nghe `127.0.0.1:8080`. Giải thích vì sao gọi trong Pod thành công nhưng qua Pod IP/Service thất bại, ngay cả khi các trường số cổng được khai báo đúng.

**Gợi ý đáp án:** (1) Listener do Nginx mở; `containerPort` là mô tả; `port` là cổng Service; `targetPort` là cổng Pod và probe kiểm tra listener. (2) Port-forward dùng đường riêng, không thay thế kiểm tra DNS/NetworkPolicy. (3) Tên `http` phân giải sang 8080; probe thường lỗi và endpoint chưa Ready. (4) `targetPort` dạng số có thể tới listener 80 dù metadata sai; probe dùng tên vẫn hướng tới 8080. (5) Loopback chỉ nhận traffic trong Pod, không nhận kết nối đến Pod IP.

## 9. Các câu hỏi tự kiểm tra

1. Khi bỏ `ports[].containerPort` khỏi một Pod, ứng dụng vẫn nghe TCP/8080. Pod khác có thể kết nối đến Pod IP:8080 không? Điều kiện là gì?
2. `Service.port: 80`, `targetPort: 8080` và `containerPort: 8080` có làm ứng dụng tự mở 8080 không?
3. Khi Service dùng `targetPort: http`, tên `http` được phân giải từ metadata nào?
4. Hai container trong cùng một Pod đều muốn bind `0.0.0.0:8080/TCP`. Điều gì xảy ra?
5. Vì sao `curl localhost:8080` từ một container trong Pod không chứng minh Service hoạt động?
6. `hostPort` hoặc `NodePort` có khắc phục được ứng dụng chỉ bind `127.0.0.1` không? Vì sao không nên dùng chúng làm phương án đầu tiên?
7. Vì sao `Running`, `Ready` và **thực sự phục vụ đúng cổng cho client** là ba tín hiệu cần kiểm tra riêng?

**Đáp án ngắn:** (1) Có thể, nếu app nghe trên Pod IP/`0.0.0.0`, network và chính sách cho phép; không bắt buộc khai báo `containerPort`. (2) Không, app phải tự bind/listen. (3) Tên cổng đã khai báo ở `spec.containers[].ports[].name` của Pod được chọn. (4) Thường một tiến trình không bind được vì địa chỉ/giao thức/cổng đã bị chiếm trong network namespace chung. (5) Loopback bỏ qua Pod IP, Service và chính sách mạng. (6) Không giải quyết bản chất listener và còn tăng phạm vi phơi bày/ràng buộc mạng; cần sửa cấu hình bind. (7) Process có thể đang chạy nhưng chưa ready, hoặc probe đo một tuyến khác tuyến client sử dụng.

## Tài liệu tham khảo

- [Kubernetes: Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod chia sẻ mạng và cơ chế triển khai container.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — phân biệt `port`, `targetPort`, named ports và cách Service định tuyến.
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — cách probe gọi endpoint và đọc kết quả.
- [Kubernetes: Port Forward](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/) — cơ chế chuyển tiếp cổng để kiểm tra ứng dụng.

## Kết luận

Hãy kiểm tra **port và địa chỉ thật sự được ứng dụng bind/listen**, sau đó mới đối chiếu `containerPort`, named port, `targetPort`, probe và đường Service. `containerPort` giúp mô tả/đặt tên cổng trong PodSpec nhưng **không mở socket, không cấu hình Nginx hay ứng dụng và không publish cổng**. Khi gặp lỗi kết nối, xác minh lần lượt listener → Pod IP → readiness/EndpointSlice → Service/DNS/mạng sẽ giúp tìm đúng nguyên nhân và sửa workload Kubernetes an toàn.
