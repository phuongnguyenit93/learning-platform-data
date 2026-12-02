# Dịch vụ không có bản sao sẵn sàng hoặc chọn nhầm tập workload

Trong Kubernetes, Service cung cấp một địa chỉ ổn định để client truy cập một nhóm Pod. Service thường chọn Pod bằng label selector, sau đó Kubernetes cập nhật EndpointSlice để lưu các địa chỉ backend phù hợp. Khi Service không có backend Ready, client có thể gặp lỗi kết nối, timeout hoặc không có endpoint. Khi selector quá rộng hoặc sai, Service có thể gửi traffic đến Pod của ứng dụng khác, phiên bản không mong muốn hoặc thành phần không tương thích.

Hai sự cố này nhìn từ phía client có thể giống nhau: request thất bại hoặc phản hồi sai. Cách chẩn đoán cần tách rõ ba lớp: **workload có tạo đủ Pod không**, **Pod có Ready không**, và **Service có chọn đúng Pod không**. Sau đó mới kiểm tra port, DNS và đường truyền mạng. Scale thêm replica không sửa được selector sai; đổi selector tùy tiện có thể làm Service tiếp tục chọn nhầm workload.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách lần theo đường đi từ Service đến Pod, đọc trạng thái Deployment/ReplicaSet/Pod và EndpointSlice, xác định nguyên nhân không có backend Ready hoặc chọn sai workload, rồi khôi phục dịch vụ với phạm vi thay đổi nhỏ và có thể xác minh.

## 1. Service định tuyến đến Pod như thế nào?

Service là API object cung cấp địa chỉ truy cập ổn định cho một tập backend. Với Service thông thường có selector, Kubernetes controller tìm các Pod trong cùng namespace có labels khớp selector và cập nhật EndpointSlice tương ứng.

~~~mermaid
flowchart TD
    A["Client gọi Service DNS hoặc ClusterIP"] --> B["Service"]
    B --> C["Service selector"]
    C --> D["Pod labels trong cùng namespace"]
    D --> E["EndpointSlice"]
    E --> F{"Endpoint có Ready?"}
    F -->|"Có"| G["Backend Pod nhận traffic"]
    F -->|"Không / không có Pod"| H["Không có backend phù hợp"]
    G --> I["Container và application port"]
~~~

Luồng này có các thành phần khác nhau:

- **Deployment/StatefulSet/DaemonSet:** controller quản lý desired state và tạo Pod.
- **Pod labels:** thuộc tính mà Service selector dùng để chọn backend.
- **Service selector:** tập điều kiện label phải khớp với Pod.
- **EndpointSlice:** danh sách địa chỉ, port và condition của backend được Service sử dụng.
- **Readiness:** xác định Pod có sẵn sàng nhận traffic hay không.
- **Service port/targetPort:** ánh xạ port client gọi đến port của endpoint.

Service selector chọn Pod, không chọn Deployment hoặc ReplicaSet. Pod có thể được Service chọn dù không thuộc Deployment mà người vận hành nghĩ Service đang phục vụ, nếu labels của Pod khớp selector.

### 1.1. Phân biệt ba trạng thái dễ nhầm

| Trạng thái | Ý nghĩa | Dấu hiệu thường gặp |
|---|---|---|
| Không có replica | Controller mong muốn 0 Pod hoặc không tạo được Pod. | Deployment desired replicas bằng 0, hoặc ReplicaSet không tạo được Pod. |
| Có Pod nhưng không Ready | Pod tồn tại nhưng chưa đủ điều kiện phục vụ. | READY 0/1, Pending, CrashLoopBackOff, probe fail. |
| Service chọn sai Pod | Selector khớp Pod không thuộc workload mong muốn hoặc khớp nhiều workload. | EndpointSlice chứa Pod lạ, request đến sai ứng dụng/version. |

Cần xác định đúng trạng thái trước khi sửa. Nếu Deployment có desired replicas bằng 0, kiểm tra HPA, GitOps và cấu hình scale. Nếu Pod tồn tại nhưng chưa Ready, điều tra startup, probe, dependency và resource. Nếu EndpointSlice chứa Pod sai, kiểm tra selector và labels.

### 1.2. Service không tự tạo bản sao

Service chỉ cung cấp địa chỉ và chọn backend. Nó không tạo Pod, không scale Deployment và không tự sửa ứng dụng. Replica do controller như Deployment, StatefulSet hoặc DaemonSet quản lý.

Nếu Service không có endpoint, đừng bắt đầu bằng cách tăng replicas một cách mù quáng. Trước tiên kiểm tra selector có khớp Pod nào không và Pod được chọn có Ready không.

## 2. Service selector và Pod labels

Service selector là map key-value. Một Pod phải có tất cả cặp key-value trong selector thì mới được chọn. Các điều kiện trong cùng selector được kết hợp theo phép AND.

Ví dụ Service có selector:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
~~~

Pod phải có cả hai labels trên. Pod chỉ có label name=catalog nhưng component=worker sẽ không khớp. Pod có thêm các labels khác vẫn có thể khớp vì selector không yêu cầu Pod chỉ có đúng hai labels đó.

### 2.1. Labels nên xác định workload rõ ràng

Kubernetes khuyến nghị bộ labels chuẩn như:

| Label | Mục đích |
|---|---|
| app.kubernetes.io/name | Tên ứng dụng, ví dụ catalog. |
| app.kubernetes.io/instance | Instance hoặc lần cài cụ thể, ví dụ catalog-prod. |
| app.kubernetes.io/component | Thành phần, ví dụ api, worker, scheduler. |
| app.kubernetes.io/part-of | Hệ thống lớn hơn mà ứng dụng thuộc về. |
| app.kubernetes.io/managed-by | Công cụ quản lý, ví dụ Helm. |
| app.kubernetes.io/version | Phiên bản ứng dụng, phục vụ quan sát và truy vết. |

Service selector thường nên chọn một tổ hợp ổn định để phân biệt ứng dụng, instance và component. Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog-prod
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Deployment Pod template cần có cùng các labels:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/instance: catalog-prod
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/instance: catalog-prod
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "2.4.1"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
~~~

Service selector không nhất thiết phải bao gồm version label. Trong rolling update, Service thường cần chọn cả Pod phiên bản cũ và mới cho đến khi rollout hoàn tất. Nếu thêm version cụ thể vào selector, Service có thể chỉ chọn một phiên bản; đây chỉ nên là lựa chọn có chủ đích cho canary hoặc routing riêng.

### 2.2. Selector quá rộng có thể chọn nhầm workload

Một Service dùng selector chỉ có app=api có thể vô tình chọn cả catalog-api, billing-api và một Pod thử nghiệm nếu tất cả cùng mang label đó. EndpointSlice khi ấy có thể chứa nhiều backend không tương thích.

Tránh dùng labels chung chung như app=api, tier=backend hoặc env=prod làm selector duy nhất trong namespace có nhiều nhóm. Kết hợp name, instance và component để giới hạn tập backend.

### 2.3. Selector của Deployment khác selector của Service

Deployment có selector.matchLabels để xác định Pod thuộc ReplicaSet do Deployment quản lý. Selector của Deployment phải khớp labels trong Pod template và là trường không thể thay đổi sau khi Deployment đã tạo.

Service có spec.selector riêng để tìm Pod phục vụ traffic. Service selector có thể chọn Pod từ nhiều controller nếu labels khớp; nó không bị ràng buộc với ownerReference của Deployment.

Vì vậy, kiểm tra cả hai:

- Deployment selector có khớp Pod template không?
- Service selector có chọn đúng Pod của workload mong muốn không?
- Có Deployment khác dùng labels trùng không?
- Có Pod thủ công hoặc Pod cũ còn tồn tại với labels giống nhau không?

Không chỉnh Deployment selector hiện hữu tùy tiện vì selector này immutable. Nếu cần đổi identity labels của Deployment, cần kế hoạch thay thế workload hoặc migrate theo quy trình có kiểm soát.

## 3. Vì sao Service không có backend Ready?

Với Service có selector, endpoint có thể không xuất hiện hoặc không được xem là sẵn sàng vì nhiều nguyên nhân:

- Không có Pod nào trong namespace khớp selector.
- Deployment/StatefulSet có desired replicas bằng 0.
- Controller không tạo được Pod do quota, admission hoặc lỗi cấu hình.
- Pod đang Pending vì thiếu CPU/memory, taint, affinity hoặc PVC.
- Container chưa start, đang pull image hoặc CrashLoopBackOff.
- Readiness probe thất bại.
- Pod bị xóa/đang terminating.
- Pod readiness gate chưa đạt.
- Service selector có key/value sai chính tả hoặc sai chữ hoa/thường.
- Service và Pod ở hai namespace khác nhau.

Một Pod Running chưa chắc đã Ready. Running phản ánh phase của Pod; Ready là condition cho biết Pod đáp ứng điều kiện phục vụ. Service thường loại các endpoint không Ready khỏi tập backend thông thường.

### 3.1. Đọc Deployment và ReplicaSet

Bắt đầu từ controller để biết desired/current/available replicas:

~~~bash
kubectl get deployment -n production
kubectl describe deployment catalog-api -n production
kubectl get rs -n production -o wide
kubectl rollout status deployment/catalog-api -n production
~~~

Các trường cần quan sát:

- DESIRED: số replica được yêu cầu.
- CURRENT: số Pod hiện do ReplicaSet quản lý.
- READY: số Pod có condition Ready.
- AVAILABLE: số Pod được tính là available theo minReadySeconds.
- UP-TO-DATE: số replica đã dùng Pod template mới nhất.

Nếu desired=3 nhưng current=0, xem ReplicaSet events và admission/quota. Nếu current=3 nhưng ready=0, xem Pod status, container state và probes. Nếu ready=3 nhưng available thấp, kiểm tra minReadySeconds và thời điểm Pod chuyển Ready.

### 3.2. Pod Pending không phải lỗi Service selector

Pod Pending thường có nghĩa scheduler chưa tìm được node phù hợp hoặc Pod chưa được gắn node. Service có thể chưa có endpoint vì không có Pod Ready.

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Tìm FailedScheduling và các nguyên nhân như Insufficient cpu/memory, taint không được tolerate, node affinity không khớp, volume topology hoặc quota/admission. Tăng replicas khi không có capacity có thể tạo thêm Pod Pending mà không khôi phục dịch vụ.

### 3.3. Container chưa khởi động hoặc liên tục restart

Kiểm tra image pull, command, args, environment, Secret/ConfigMap, volume mount và logs:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous
kubectl get pod <pod-name> -n production -o yaml
~~~

Nếu image pull thất bại, Pod có thể ở ImagePullBackOff hoặc ErrImagePull. Nếu process thoát ngay, xem exit code và logs. Nếu container bị OOMKilled, kiểm tra memory limit và peak usage. Những trạng thái này khiến Pod không Ready nên Service không có backend sẵn sàng.

## 4. Readiness probe quyết định Pod có nhận traffic không

Readiness probe kiểm tra container có sẵn sàng phục vụ hay không. Khi readiness probe thất bại, Pod condition Ready trở thành false; endpoint tương ứng thường không được xem là Ready để Service gửi traffic thông thường.

Ba probe có mục tiêu khác nhau:

| Probe | Mục tiêu | Khi thất bại |
|---|---|---|
| startupProbe | Cho ứng dụng đủ thời gian khởi động. | Kubelet tiếp tục kiểm tra startup; nếu vượt ngưỡng thất bại, container bị restart. |
| livenessProbe | Phát hiện process bị kẹt hoặc không thể tự phục hồi. | Kubelet restart container sau ngưỡng thất bại. |
| readinessProbe | Xác định container có nhận traffic được không. | Pod không Ready; endpoint không nhận traffic thông thường. |

Ví dụ:

~~~yaml
containers:
  - name: api
    image: registry.example.com/catalog-api:2.4.1
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
~~~

Path và port là ví dụ; ứng dụng phải thực sự cung cấp endpoint tương ứng. Không dùng cùng một endpoint cho mọi probe nếu ý nghĩa health khác nhau.

### 4.1. Readiness fail có thể là hành vi đúng

Nếu ứng dụng chưa kết nối được database hoặc chưa tải xong cache cần thiết, readiness probe nên trả fail để tránh nhận traffic quá sớm. Khi dependency phục hồi và ứng dụng Ready, endpoint được đưa trở lại.

Tuy nhiên, nếu readiness probe phụ thuộc một dịch vụ không thiết yếu, lỗi dependency đó có thể làm tất cả replica bị loại khỏi Service dù chúng vẫn có thể phục vụ một phần chức năng. Thiết kế readiness phải phản ánh khả năng phục vụ thực tế và mức độ phụ thuộc cần thiết.

### 4.2. Probe cấu hình sai

Các lỗi phổ biến:

- Sai path hoặc port.
- Ứng dụng chỉ bind vào 127.0.0.1 nhưng traffic cần truy cập qua Pod IP.
- Timeout quá ngắn so với thời gian xử lý bình thường.
- Probe bắt đầu trước khi ứng dụng khởi động xong.
- Endpoint health gọi dependency chậm hoặc dễ bị quá tải.
- HTTP status không thuộc dải thành công mà probe mong đợi.
- Named port trong probe không tồn tại hoặc sai tên.

Khi tất cả replica cùng NotReady, kiểm tra thay đổi gần nhất trong image, config, Secret và probe. Đừng xóa readiness probe để làm endpoint xuất hiện; việc đó có thể đưa Pod chưa sẵn sàng vào luồng traffic.

### 4.3. minReadySeconds và readiness gates

Deployment dùng minReadySeconds để yêu cầu Pod duy trì Ready trong một khoảng thời gian trước khi tính là Available. Điều này ảnh hưởng số AVAILABLE của Deployment nhưng không đồng nghĩa Service luôn chờ hết minReadySeconds mới đưa endpoint vào sử dụng.

Pod readiness gates có thể bổ sung điều kiện ngoài container readiness. Khi một condition chưa đạt, Pod vẫn có thể chưa Ready dù container đã chạy. Kiểm tra Pod conditions và controller status để xác định điều kiện đang chặn.

## 5. EndpointSlice là bằng chứng Service đang chọn gì

EndpointSlice lưu địa chỉ backend cho Service. Đây là nguồn dữ liệu hiện đại để quan sát endpoint; Endpoints API cũ vẫn có thể xuất hiện trong công cụ và lệnh kubectl nhưng EndpointSlice được dùng để mở rộng và quản lý endpoint hiệu quả hơn.

Xem Service và EndpointSlice:

~~~bash
kubectl get svc catalog-api -n production -o yaml

kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api

kubectl describe svc catalog-api -n production

kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog,app.kubernetes.io/instance=catalog-prod,app.kubernetes.io/component=api \
  -o wide
~~~

Nếu EndpointSlice không có địa chỉ backend, kiểm tra selector, namespace và Pod matching. Nếu có địa chỉ nhưng endpoint Ready=false, điều tra Pod readiness và trạng thái terminating. Nếu endpoint trỏ đến Pod không đúng, kiểm tra labels và selector.

### 5.1. Conditions của EndpointSlice

EndpointSlice endpoint có thể mang các condition:

- ready: endpoint có sẵn sàng nhận traffic thông thường hay không.
- serving: endpoint có đang phục vụ hay không; hữu ích khi endpoint đang terminating.
- terminating: endpoint đang trong quá trình kết thúc hay không.

Client/proxy xử lý endpoint dựa trên condition và policy routing. Không chỉ đếm địa chỉ IP; hãy kiểm tra condition và đối chiếu Pod tương ứng.
Nếu condition ready bị bỏ trống, consumer có thể hiểu endpoint là ready để tương thích ngược; khi điều tra, hãy đọc cả condition thực tế và trạng thái Pod thay vì coi trường bị thiếu là false.

Với Service thông thường, endpoint chưa Ready không được dùng như backend Ready. Trường hợp publishNotReadyAddresses có thể thay đổi cách endpoint readiness được công bố; không bật trường này như cách chữa cháy chung.

### 5.2. Đối chiếu IP endpoint với Pod

EndpointSlice có thể chứa địa chỉ Pod IP. Dùng Pod list để tìm Pod có IP đó và xác nhận labels, namespace, owner, node, readiness:

~~~bash
kubectl get pods -n production -o wide
kubectl get pods -n production --show-labels
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

Nếu EndpointSlice có IP không còn trong Pod list, chờ controller cập nhật trong thời gian ngắn rồi kiểm tra lại. Nếu trạng thái kéo dài, kiểm tra controller manager, API events và quyền truy cập API của control plane components.

### 5.3. EndpointSlice có thể chia thành nhiều object

Một Service có nhiều backend có thể có nhiều EndpointSlice. Không giả định chỉ có một object. Khi kiểm tra, lấy tất cả EndpointSlice theo label kubernetes.io/service-name và tổng hợp endpoint, port, zone và conditions.

## 6. Service chọn nhầm tập workload

Service có thể có endpoint và tất cả đều Ready nhưng vẫn phục vụ sai ứng dụng. Đây là vấn đề selector/label, không phải readiness.

Các nguyên nhân:

- Selector chỉ dùng label chung như app=api.
- Nhiều Deployment dùng chung labels trong cùng namespace.
- Pod cũ hoặc Pod thử nghiệm còn label trùng.
- Helm chart hoặc Kustomize overlay ghi đè labels không nhất quán.
- Service selector thiếu instance hoặc component.
- Service được tạo ở namespace khác với workload mong muốn.
- Canary/stable labels không được phân tách theo thiết kế.

### 6.1. Xác định tập Pod thực tế khớp selector

Đọc Service selector:

~~~bash
kubectl get svc catalog-api -n production \
  -o jsonpath='{.spec.selector}'
~~~

Liệt kê Pod matching selector:

~~~bash
kubectl get pods -n production \
  -l app=api \
  --show-labels \
  -o wide
~~~

Sau đó xem EndpointSlice để xác nhận các Pod matching có thực sự là backend. Nếu Service selector chỉ là app=api, hãy tìm toàn bộ workload dùng label đó, kể cả Pod do Deployment khác quản lý.

### 6.2. Dùng labels phân biệt instance và component

Ví dụ cùng một sản phẩm có API và worker:

~~~yaml
# API Pod labels
labels:
  app.kubernetes.io/name: checkout
  app.kubernetes.io/instance: checkout-prod
  app.kubernetes.io/component: api
---
# Worker Pod labels
labels:
  app.kubernetes.io/name: checkout
  app.kubernetes.io/instance: checkout-prod
  app.kubernetes.io/component: worker
~~~

Service API chỉ chọn component=api. Worker không bị đưa vào endpoint của API dù cùng thuộc ứng dụng checkout.

### 6.3. Tránh selector dựa trên version khi không cần

Nếu Service selector yêu cầu version=2.4.1, Pod phiên bản 2.4.2 sau rollout có thể không được chọn cho đến khi selector được cập nhật. Ngược lại, nếu Service cố ý chọn nhiều version để rolling update, version không nên nằm trong selector.

Với canary, tạo Service/selector riêng hoặc dùng Gateway/Ingress/service mesh routing theo cơ chế có chủ đích. Không dùng một label selector rộng để mô phỏng traffic splitting nếu không có kế hoạch rõ ràng.

### 6.4. Selector của Deployment bị đổi có thể làm mất quản lý Pod

Deployment selector là immutable. Nếu selector không khớp Pod template lúc tạo, API server từ chối object. Nếu labels của Pod bị thay đổi sau khi chạy, ReplicaSet có thể không còn nhận diện Pod như dự kiến và tạo thêm Pod mới.

Không sửa labels thủ công trên Pod đang do controller quản lý để “làm Service nhận ra”. Sửa template/labels trong source of truth và để controller rollout theo kế hoạch. Nếu selector Deployment cần thay đổi, có thể cần tạo Deployment mới rồi chuyển Service một cách có kiểm soát.

## 7. Phân biệt lỗi endpoint với lỗi port và network

Service có endpoint Ready không bảo đảm client kết nối được. Nếu EndpointSlice đúng nhưng request vẫn fail, chuyển sang kiểm tra port, app listener, DNS và network.

### 7.1. port và targetPort

- port là port client dùng khi gọi Service.
- targetPort là port trên Pod endpoint mà Service chuyển traffic đến.
- nodePort được dùng với Service type NodePort hoặc LoadBalancer theo cấu hình.
- named targetPort phải khớp tên port được khai báo trên container tương ứng.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Pod cần khai báo port có tên http hoặc ứng dụng thực sự lắng nghe trên port tương ứng. Trường containerPort mang tính mô tả và hỗ trợ một số công cụ; việc khai báo containerPort không tự làm ứng dụng mở socket.

### 7.2. Ứng dụng phải bind vào địa chỉ phù hợp

Nếu server chỉ bind vào 127.0.0.1 trong network namespace của container, request đến Pod IP từ Service có thể không kết nối được. Với service cần truy cập qua Pod IP, ứng dụng thường phải bind vào 0.0.0.0 hoặc địa chỉ interface phù hợp.

Kiểm tra logs/config và dùng lệnh trong container nếu image có công cụ:

~~~bash
kubectl exec -n production <pod-name> -c api -- sh -c "ss -lnt"
~~~

Một số image tối giản không có shell hoặc ss; dùng ephemeral debug container hoặc công cụ debug đã được phê duyệt.

### 7.3. NetworkPolicy và dataplane

Nếu EndpointSlice đúng và port đúng nhưng traffic timeout, kiểm tra:

- NetworkPolicy ingress ở namespace backend.
- NetworkPolicy egress ở namespace client.
- CNI có hỗ trợ và đang enforce policy không.
- kube-proxy hoặc eBPF service dataplane có lỗi không.
- Node routing, conntrack, firewall và security group.
- Pod/node DNS và CoreDNS nếu client dùng Service DNS.
- ExternalTrafficPolicy hoặc InternalTrafficPolicy nếu traffic bị giới hạn local node.

NetworkPolicy có thể chặn traffic dù Service vẫn có endpoint. EndpointSlice mô tả backend, không chứng minh packet có thể đi đến backend.

### 7.4. Kiểm tra từ một Pod client

Tạo hoặc dùng Pod debug được phê duyệt trong cùng namespace/network context để kiểm tra DNS và kết nối:

~~~bash
kubectl exec -n production <client-pod> -- nslookup catalog-api
kubectl exec -n production <client-pod> -- \
  wget -S -O- http://catalog-api:80/health/ready
~~~

Image client có thể không có nslookup/wget; dùng công cụ tương đương. Kiểm tra cả DNS short name và FQDN khi cần:

~~~text
catalog-api.production.svc.cluster.local
~~~

Nếu ClusterIP hoạt động nhưng DNS không phân giải, tập trung vào CoreDNS và DNS policy. Nếu DNS phân giải nhưng ClusterIP timeout, kiểm tra dataplane, policy và endpoint port. Nếu kết nối thành công nhưng HTTP trả lỗi, kiểm tra ứng dụng và dependency.

## 8. Các loại Service đặc biệt

Không phải Service nào cũng tự động có endpoint từ Pod selector.

### 8.1. Service không có selector

Service không có spec.selector không tự tìm Pod. EndpointSlice có thể được quản lý thủ công hoặc bởi controller bên ngoài. Trường hợp này thường dùng khi backend nằm ngoài cluster hoặc cần ánh xạ đặc biệt.

Khi thấy selector rỗng/không có, không kết luận Service bị lỗi ngay. Kiểm tra EndpointSlice được tạo bởi ai, ownerReferences và địa chỉ backend có đúng không.

### 8.2. ExternalName

Service type ExternalName trả DNS CNAME đến hostname bên ngoài. Nó không dùng selector để tạo Pod endpoint như Service ClusterIP thông thường. Kiểm tra DNS record, hostname và khả năng truy cập upstream.

### 8.3. Headless Service

Headless Service dùng clusterIP: None. DNS thường trả các địa chỉ endpoint thay vì một ClusterIP ảo. Điều này phổ biến với StatefulSet và discovery trực tiếp các Pod.

Với headless Service, kiểm tra EndpointSlice, DNS records và readiness. publishNotReadyAddresses có thể được dùng trong một số mô hình peer discovery, nhưng client phải xử lý việc kết nối tới Pod chưa sẵn sàng. Không bật tùy chọn này nếu mục tiêu là chỉ gửi traffic đến backend Ready.

### 8.4. Traffic policy Local

externalTrafficPolicy: Local hoặc internalTrafficPolicy: Local giới hạn traffic tới endpoint ở node cục bộ theo ngữ cảnh traffic. Có thể xảy ra tình huống Service có endpoint toàn cluster nhưng node nhận traffic không có endpoint local phù hợp.

Phân biệt lỗi này với Service không có endpoint toàn cục. Kiểm tra vị trí Pod, node nhận traffic và policy routing trước khi thay đổi selector.

## 9. Quy trình chẩn đoán sự cố

Thực hiện theo thứ tự từ phạm vi lớn đến thành phần cụ thể. Thu thập trạng thái trước khi sửa để giữ bằng chứng.

### Bước 1: Xác định Service và phạm vi ảnh hưởng

~~~bash
kubectl get svc -n production
kubectl describe svc catalog-api -n production
kubectl get pods -n production -o wide
~~~

Xác nhận namespace, Service name, type, selector, port và thời điểm bắt đầu lỗi. Hỏi xem tất cả client hay chỉ một nhóm client bị ảnh hưởng; một Service có thể hoạt động trong cluster nhưng lỗi từ ingress hoặc external load balancer.

### Bước 2: Kiểm tra EndpointSlice

~~~bash
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api

kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

Phân loại:

- Không có EndpointSlice hoặc không có địa chỉ: kiểm tra selector, namespace và controller.
- Có endpoint nhưng Ready=false: kiểm tra Pod conditions/readiness.
- Endpoint trỏ sai Pod IP: kiểm tra labels và selector.
- Endpoint đúng và Ready: tiếp tục kiểm tra port/network.

### Bước 3: Xác minh Pod khớp selector

Đọc selector từ Service YAML, rồi dùng đúng các cặp key-value đó trong lệnh get pods. Kiểm tra labels và owner của từng Pod. Đối chiếu Pod IP trong EndpointSlice với danh sách Pod.

Không dùng một selector tự đoán khi kiểm tra. Hãy sao chép chính xác selector từ object đang chạy để biết Service thực sự đang chọn gì.

### Bước 4: Kiểm tra controller và replica

~~~bash
kubectl get deployment,statefulset,daemonset -n production
kubectl describe deployment catalog-api -n production
kubectl get rs -n production
kubectl rollout status deployment/catalog-api -n production
~~~

Xác nhận desired replicas, current replicas, available replicas và rollout state. Kiểm tra HPA nếu replicas bị thay đổi tự động:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
~~~

Nếu GitOps quản lý workload, kiểm tra desired state trong repository và sync status. Một thay đổi thủ công có thể bị controller reconcile trở lại.

### Bước 5: Kiểm tra Pod Ready và container state

~~~bash
kubectl get pods -n production --show-labels
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous
~~~

Tìm probe failures, image pull errors, crash loops, OOMKilled, volume errors, missing Secret/ConfigMap và scheduling events. Nếu mọi Pod đều NotReady, tìm thay đổi chung như config, image, dependency hoặc policy.

### Bước 6: Kiểm tra port và kết nối

Nếu endpoint đúng và Ready, xác minh Service port, targetPort, named port, protocol và app listener. Sau đó kiểm tra DNS, NetworkPolicy, CNI/dataplane và firewall.

### Bước 7: Sửa nguyên nhân nhỏ nhất

- Sai selector: sửa source manifest/chart để chọn đúng labels.
- Pod không Ready: sửa probe/config/dependency hoặc phục hồi ứng dụng.
- Không đủ replica: khôi phục controller desired state và capacity.
- HPA scale về 0: kiểm tra metric, minReplicas và việc cluster/version có bật cơ chế scale-to-zero phù hợp hay không; không mặc định mọi HPA đều được phép về 0 replica.
- Port sai: sửa port/targetPort hoặc app listener.
- NetworkPolicy chặn: cập nhật policy đúng scope, không mở toàn bộ traffic.

### Bước 8: Xác minh và theo dõi

Sau thay đổi, kiểm tra EndpointSlice có đúng backend Ready, Service DNS/ClusterIP hoạt động, request trả đúng ứng dụng, error rate và latency phục hồi. Theo dõi đủ lâu để phát hiện probe flapping hoặc controller liên tục thay đổi desired state.

## 10. Ví dụ: Service chọn nhầm API và worker

Một namespace có hai Deployment cùng thuộc ứng dụng catalog:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        service-app: catalog
        component: api
    spec:
      containers:
        - name: api
          image: example/catalog-api:2.4
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-worker
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-worker
  template:
    metadata:
      labels:
        app: catalog-worker
        service-app: catalog
        component: worker
    spec:
      containers:
        - name: worker
          image: example/catalog-worker:2.4
~~~

Nếu Service chỉ dùng selector service-app=catalog, nó chọn cả Pod API và Pod worker. Request HTTP có thể được gửi đến worker không lắng nghe HTTP port.

Sửa Service để chọn component API:

~~~yaml
spec:
  selector:
    service-app: catalog
    component: api
~~~

Ví dụ này cũng cho thấy selector Deployment và Service có thể khác nhau. Deployment API dùng selector app=catalog-api, còn worker dùng selector app=catalog-worker; mỗi selector khớp labels trong Pod template và không chồng lấn. Hai nhóm Pod cùng mang service-app=catalog để minh họa một Service selector quá rộng. Service được sửa bằng cách bổ sung component=api để chỉ chọn backend API.

Trong hệ thống mới, nên chuẩn hóa labels theo name/instance/component thay vì chỉ dùng app và component ngắn.

## 11. Ví dụ: Pod Running nhưng Service không có endpoint Ready

Deployment mong muốn ba replica, nhưng cả ba Pod đều Running và READY 0/1. EndpointSlice có địa chỉ Pod nhưng condition ready=false.

Các bước:

1. Describe Pod để đọc readiness probe failure.
2. Kiểm tra container logs và health endpoint từ trong Pod.
3. Xác minh app bind đúng port và path.
4. Kiểm tra dependency mà readiness endpoint phụ thuộc.
5. Sửa probe hoặc phục hồi dependency theo nguyên nhân thực.
6. Chờ Pod Ready và EndpointSlice cập nhật.
7. Gửi request qua Service để xác nhận backend nhận traffic.

Không xóa probe chỉ để EndpointSlice đánh dấu Ready. Readiness là tín hiệu bảo vệ client khỏi Pod chưa thể phục vụ.

## 12. Ví dụ: Deployment có đủ replica nhưng Service vẫn chọn sai Pod

Deployment API có ba replica Ready. Service có selector app=backend và EndpointSlice chứa sáu địa chỉ: ba Pod API, hai Pod worker và một Pod debug.

Nguyên nhân là nhiều workload dùng chung label backend. Sửa selector để bổ sung instance/component hoặc labels riêng. Trước khi thay đổi, kiểm tra có client nào đang phụ thuộc vào tập backend hiện tại hay không; việc thu hẹp selector có thể làm số endpoint giảm ngay.

Sau khi cập nhật, xác minh:

~~~bash
kubectl get pods -n production -l app.kubernetes.io/name=catalog,app.kubernetes.io/component=api
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

EndpointSlice chỉ nên chứa địa chỉ của Pod API dự kiến. Kiểm tra request end-to-end để xác nhận không còn traffic tới worker/debug Pod.

## 13. Thay đổi an toàn và tránh chữa cháy sai cách

Khi production bị mất endpoint, áp lực khôi phục nhanh rất lớn. Một số thao tác có thể che triệu chứng nhưng làm tăng blast radius:

- Không thay selector thành label chung hơn để “tìm được Pod”.
- Không xóa readiness probe chỉ để endpoint xuất hiện.
- Không scale replica lên khi scheduler không có capacity.
- Không sửa labels thủ công trên Pod do controller quản lý.
- Không xóa toàn bộ Pod nếu chưa biết nguyên nhân chung.
- Không đổi Deployment selector đã tồn tại vì trường này immutable.
- Không bật publishNotReadyAddresses để chữa lỗi readiness của API thông thường.
- Không mở NetworkPolicy toàn namespace nếu chưa xác định luồng cần cho phép.
- Không sửa live object nếu GitOps sẽ lập tức revert; cập nhật source of truth theo quy trình.
- Không dùng kubectl port-forward làm bằng chứng ClusterIP dataplane hoạt động; lệnh này tạo tunnel qua API server/kubelet đến Pod được chọn, nên không kiểm tra đầy đủ đường định tuyến Service như một client trong cluster.

Nếu cần khôi phục nhanh, có thể rollback Deployment về revision trước khi lỗi xuất hiện, nhưng phải xác minh Service selector và endpoint sau rollback. Rollback image không sửa được selector sai nếu selector nằm trong Service manifest đã thay đổi.

## 14. Quan sát và cảnh báo để phát hiện sớm

Nên theo dõi các tín hiệu:

- Deployment available replicas thấp hơn desired replicas.
- Pod Ready condition false hoặc readiness probe failures tăng.
- Service không có endpoint Ready.
- EndpointSlice endpoint count thay đổi bất thường.
- Tỷ lệ request lỗi 5xx/timeout và latency tăng.
- Pod restart count, CrashLoopBackOff và OOMKilled.
- Service selector thay đổi hoặc Pod labels thay đổi bất thường.
- HPA desired/current replicas và metric availability.
- Admission/quota errors ngăn tạo Pod mới.

Có thể tạo alert khi Service quan trọng không có endpoint Ready trong một khoảng thời gian, nhưng cần lọc các Service không dùng selector hoặc có mục đích đặc biệt như ExternalName. Với headless Service, alert nên dựa trên semantics của workload.

Kết hợp metric Kubernetes state với blackbox probe từ client. EndpointSlice có backend Ready nhưng client vẫn không kết nối được là dấu hiệu cần kiểm tra dataplane, DNS, policy và port.

## 15. Checklist xử lý sự cố

### Khi Service không có backend Ready

- [ ] Xác nhận Service name và namespace.
- [ ] Đọc spec.selector và Service ports.
- [ ] Kiểm tra EndpointSlice theo kubernetes.io/service-name.
- [ ] Xác định có Pod nào khớp selector trong cùng namespace không.
- [ ] Kiểm tra Deployment/StatefulSet desired/current/available replicas.
- [ ] Kiểm tra Pod phase, Ready condition và container state.
- [ ] Kiểm tra readiness/startup/liveness probes.
- [ ] Đọc events, logs và restart reason.
- [ ] Kiểm tra quota, scheduling, PVC và image pull.
- [ ] Xác minh EndpointSlice chuyển sang Ready sau khi khôi phục.

### Khi Service chọn nhầm workload

- [ ] Liệt kê toàn bộ Pod matching selector hiện tại.
- [ ] Đối chiếu endpoint IP với Pod name, labels và owner.
- [ ] Tìm workload khác có labels trùng.
- [ ] Bổ sung labels name/instance/component phù hợp.
- [ ] Kiểm tra Service selector và Deployment selectors riêng biệt.
- [ ] Không đưa version vào selector nếu cần phục vụ đồng thời nhiều phiên bản.
- [ ] Kiểm tra Helm/Kustomize/GitOps có render cùng labels không.
- [ ] Xác minh EndpointSlice chỉ còn Pod dự kiến.
- [ ] Gửi request thử và xác nhận đúng ứng dụng trả lời.

### Sau khi khôi phục

- [ ] Deployment available replicas đạt mức mong muốn.
- [ ] EndpointSlice chứa đúng backend Ready.
- [ ] DNS và Service port hoạt động từ client context.
- [ ] NetworkPolicy và dataplane cho phép luồng cần thiết.
- [ ] Error rate, timeout và latency trở lại bình thường.
- [ ] GitOps/source of truth phản ánh thay đổi.
- [ ] Ghi lại nguyên nhân, tác động, thời gian và biện pháp phòng ngừa.

## 16. Những hiểu lầm thường gặp

- **Service tạo replica:** Service chỉ chọn backend; controller mới tạo Pod.
- **Pod Running là Pod Ready:** readiness condition có thể false dù phase Running.
- **Service chọn Deployment:** Service selector chọn Pod labels, không chọn Deployment object.
- **EndpointSlice có IP nghĩa là backend Ready:** phải đọc endpoint conditions.
- **Tăng replicas sửa mọi lỗi không có endpoint:** selector sai hoặc readiness fail vẫn không được sửa.
- **Selector app=api luôn đủ duy nhất:** nhiều workload có thể dùng label chung đó.
- **Deployment selector và Service selector là một:** chúng phục vụ mục đích khác nhau.
- **Đổi Deployment selector như đổi Service selector:** Deployment selector immutable sau khi tạo.
- **containerPort tự mở cổng:** ứng dụng phải thực sự bind/listen trên port.
- **Service có endpoint thì NetworkPolicy không thể chặn:** endpoint discovery và packet routing là hai lớp khác nhau.
- **Readiness probe fail thì nên bỏ probe:** bỏ probe có thể đưa Pod chưa sẵn sàng vào traffic.
- **Headless Service luôn hoạt động như ClusterIP:** DNS và endpoint semantics khác nhau.
- **Port-forward thành công chứng minh ClusterIP hoạt động:** kubectl port-forward tạo tunnel đến Pod qua API server/kubelet và không kiểm tra đầy đủ Service dataplane.

## 17. Câu hỏi tự kiểm tra

1. Service selector tìm Pod dựa trên cơ chế nào?
2. Vì sao Service không tự tạo hoặc scale replica?
3. Phân biệt không có Pod, Pod chưa Ready và Service chọn nhầm Pod.
4. EndpointSlice cho biết những thông tin nào về backend?
5. Readiness probe khác liveness probe và startup probe ra sao?
6. Vì sao Pod Running nhưng Service không có endpoint Ready?
7. Service selector và Deployment selector khác nhau như thế nào?
8. Vì sao selector app=api có thể chọn cả API và worker?
9. Tại sao không nên luôn đưa version label vào Service selector?
10. Điều gì xảy ra nếu Service không có selector?
11. Headless Service và ExternalName khác Service ClusterIP như thế nào?
12. Khi EndpointSlice đúng nhưng request timeout, cần kiểm tra những lớp nào?
13. Vì sao containerPort không bảo đảm ứng dụng đang lắng nghe?
14. Làm thế nào xác minh Service chỉ gửi traffic đến đúng tập workload?

Sự cố Service không có backend Ready hoặc chọn nhầm workload cần được chẩn đoán bằng cách lần theo controller, Pod labels, Service selector và EndpointSlice. Nếu không có Pod, điều tra desired replicas và controller; nếu Pod chưa Ready, điều tra probes và runtime; nếu endpoint trỏ sai Pod, sửa selector/labels ở source of truth. Chỉ khi tập backend đúng và Ready mới chuyển sang kiểm tra port, DNS và network. Cách phân lớp này giúp khôi phục traffic chính xác mà không làm rộng phạm vi ảnh hưởng của sự cố.

