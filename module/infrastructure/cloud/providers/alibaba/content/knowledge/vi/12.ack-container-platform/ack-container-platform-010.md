# Ingress và tích hợp Application Load Balancer (ALB) với Alibaba Cloud ACK

## Mục tiêu học tập

Sau khi học xong bài này, người học có thể:

1. Giải thích **Ingress**, **Ingress Controller**, **IngressClass**, **AlbConfig**, **Service**, **EndpointSlice** và cách chúng kết hợp trong **Container Service for Kubernetes (ACK)**.
2. Phân biệt **control plane** của ALB Ingress Controller với **data plane** của Application Load Balancer (ALB); biết tài nguyên nào nên chỉnh qua Kubernetes thay vì sửa tay trong ALB console.
3. Lựa chọn **Internet ALB** hoặc **Intranet ALB**, vSwitch đa AZ, phương án ALB mới/có sẵn và các ràng buộc quyền RAM, phiên bản add-on.
4. Cấu hình route theo **host/path** bằng Ingress chuẩn **networking.k8s.io/v1** tới Service và Pod; phân biệt môi trường **Terway** và **Flannel**.
5. Bật **HTTPS/TLS**, chứng chỉ từ Certificate Management Service hoặc Secret, chuyển hướng HTTP sang HTTPS, xác định chính xác giao thức từ ALB tới backend.
6. Thiết kế readiness/liveness/startup probes và **ALB health check**, hiểu các tình huống 404/502/503/504 và server group không có backend khỏe.
7. Sử dụng annotation để thực hiện canary theo header/cookie/weight, cấu hình thứ tự route, sticky session, connection draining, security, log và monitoring.
8. Thực hiện bài lab có bước kiểm thử, rollback và dự toán chi phí; tránh công khai dịch vụ hoặc xóa ALB ngoài kế hoạch.

## 1. Ingress nằm ở đâu trong kiến trúc ACK?

Trong module **CLOUD_PROVIDERS_ALIBABA**, doanh nghiệp triển khai ứng dụng Spring Boot trên ECS hoặc Kubernetes **ACK**, lưu giao dịch ở ApsaraDB RDS, file ở OSS, và cần một điểm vào ổn định cho người dùng. Trong cluster Kubernetes, **Pod IP có thể thay đổi** khi reschedule, rollout hoặc scale. **Service** tạo tên và endpoint logic để tìm các Pod; **Ingress** mô tả quy tắc chuyển HTTP/HTTPS request từ bên ngoài tới Service.

Kubernetes **Ingress** là đối tượng khai báo **Layer 7**: host, path, TLS và backend Service. Bản thân YAML Ingress **không xử lý network traffic**. Phải có một **Ingress Controller** quan sát API server và thực thi các rule lên proxy/load balancer thật.

Trên Alibaba Cloud ACK, **ALB Ingress Controller** quan sát **Ingress, IngressClass và AlbConfig**, gọi Alibaba Cloud API để cấu hình **ALB instance**, listener, forwarding rules và server groups. **ALB instance** mới là thành phần nhận request từ client và forward tới backend. Controller là **control plane**, không nằm trên đường truyền payload trong mỗi request.

~~~mermaid
flowchart TB
    USER["Browser / Mobile / API client"] --> DNS["DNS: api.example.com"]
    DNS --> ALB["Application Load Balancer\nHTTP:80 / HTTPS:443"]
    ALB --> RULE["Listener + host/path rules"]
    RULE --> GROUP["ALB server group + health check"]
    GROUP --> PODA["Pod orders-api A"]
    GROUP --> PODB["Pod orders-api B"]
    K8S["Kubernetes API\nIngress / Service / EndpointSlice"] --> CTRL["ALB Ingress Controller"]
    CONF["AlbConfig + IngressClass"] --> CTRL
    CTRL -. "Reconcile Alibaba Cloud APIs" .-> ALB
    PODA --> DB["ApsaraDB RDS"]
    PODB --> DB
    PODA --> OSS["OSS"]
    PODB --> OSS
~~~

Sơ đồ mang tính logic. Với **Terway**, ALB có thể kết nối backend Pod qua địa chỉ IP của Pod trong VPC. Với **Flannel**, đường đi phổ biến đi qua **node/NodePort**, không phải một kết nối trực tiếp giống Terway. Chính sách VPC, security group, CNI và Service type ảnh hưởng đường truyền thực tế.

### 1.1. Từ Ingress tới Pod: các đối tượng có vai trò khác nhau

| Thành phần | Tài nguyên tương ứng | Nhiệm vụ | Ai quản lý? |
| --- | --- | --- | --- |
| **Workload** | Deployment/StatefulSet + Pods | Chạy container ứng dụng | Team ứng dụng/ACK |
| **Backend abstraction** | Service + EndpointSlice | Chọn tập Pod và cổng backend | Kubernetes control plane |
| **Routing declaration** | Ingress | Host/path/TLS/backend Service | Team ứng dụng theo phân quyền |
| **Controller selector** | IngressClass | Chọn loại controller, tham chiếu AlbConfig | Team platform |
| **ALB configuration** | AlbConfig CRD | Khai báo ALB, listeners, zone mappings, access log | Team platform |
| **Reconciler** | ALB Ingress Controller | Đồng bộ Ingress và AlbConfig sang ALB APIs | ACK add-on |
| **Data plane** | ALB instance, listeners, rules, groups | Nhận request và forward tới backend | Alibaba Cloud ALB |
| **Name resolution** | DNS / CNAME | Đưa domain ứng dụng tới DNS ALB | Team DNS/platform |

**Ingress rule không tạo Pod mới.** Nếu Service selector sai hoặc Pod không Ready, ALB có thể không tìm được backend hữu dụng dù Ingress đã được tạo thành công.

### 1.2. Ingress khác Service LoadBalancer, Nginx Ingress và MSE

| Giải pháp | Đặc điểm | Khi chọn |
| --- | --- | --- |
| **Service type LoadBalancer** | Công khai một Service qua load balancer được hỗ trợ; không tự gom nhiều host/path ứng dụng vào một Ingress | Ứng dụng riêng biệt hoặc Layer 4 cần thiết |
| **Nginx Ingress Controller** | Nginx ingress pods làm data plane; team quản trị ingress resources/capacity | Cần tính năng tùy biến của Nginx hoặc đã vận hành Nginx |
| **ALB Ingress** | ALB managed Layer 7 ở ngoài Pod; controller đồng bộ cấu hình | HTTP/HTTPS, host/path routing, TLS, canary, ALB metrics |
| **MSE Ingress** | Gateway cloud-native khác, có tính năng microservices riêng | API gateway/service governance tùy yêu cầu |

Các sản phẩm có thể hỗ trợ một số annotation tương tự nhưng **không hoán đổi mọi annotation**. Không copy cấu hình từ Nginx Ingress rồi giả định ALB hiểu. Dùng **ALB Ingress Configuration Dictionary** đúng phiên bản và khả năng Region.

### 1.3. Routing theo host và path

Ví dụ:

| Host | Path | Dịch vụ đích |
| --- | --- | --- |
| **shop.example.com** | / | **web-svc:80** |
| **api.example.com** | /orders | **orders-svc:80** |
| **api.example.com** | /catalog | **catalog-svc:80** |
| **admin.example.com** | / | **admin-svc:80** qua ALB intranet |

Quy tắc **Prefix** khớp path theo semantics Kubernetes, còn **Exact** khớp chính xác. Ingress **không tự rewrite path**: backend xử lý /orders hoặc cần annotation rewrite phù hợp. Hai route chồng nhau phải xét độ ưu tiên và thứ tự rule do controller/ALB thực thi.

## 2. Điều kiện tiên quyết: cluster, VPC, ALB và IAM

### 2.1. Chọn network plugin và backend Service type

| CNI của ACK | Backend Service cho ALB Ingress | Điểm chú ý |
| --- | --- | --- |
| **Terway** | **ClusterIP** có thể dùng theo hướng dẫn ALB Ingress | Pod IP qua ENI, security group và địa chỉ Pod phải reachable |
| **Flannel** | **NodePort** hoặc **LoadBalancer**; **không dùng ClusterIP** làm backend ALB Ingress | ALB chuyển tiếp tới node/NodePort thay vì trực tiếp tới Pod |
| **ACK Serverless / môi trường khác** | Theo loại cluster và phiên bản cụ thể | Không áp dụng giả định của ACK managed lên mọi mô hình |

Theo tài liệu ACK cập nhật **09/10/2026**, với **Flannel**, backend Service của ALB Ingress giới hạn ở **NodePort** và **LoadBalancer**. Đây là lỗi thường gặp khi copy YAML ClusterIP từ cluster Terway. Với Flannel, nếu dùng Service type LoadBalancer còn có thể tạo một load balancer khác và phát sinh phí; **NodePort** thường là lựa chọn gọn hơn trong ví dụ dùng ALB làm điểm vào.

**CNI được chọn khi tạo ACK cluster và không thể đổi trực tiếp sau đó.** Vì vậy chọn Terway/Flannel ảnh hưởng topology, policy mạng và cách tiếp cận backend dài hạn.

### 2.2. Yêu cầu vSwitch và ALB edition

Một triển khai ALB phổ biến cần:

1. ACK cluster có VPC và các **vSwitch trong ALB-supported availability zones**.
2. **Ít nhất hai vSwitch ở hai AZ khác nhau** trong cùng VPC, trừ trường hợp Region chỉ có một AZ được sản phẩm hỗ trợ.
3. CIDR vSwitch có đủ IP cho ALB endpoints, ECS nodes và Pod ENIs khi dùng Terway.
4. Quyền RAM để controller quản lý ALB, listeners, server groups và tài nguyên liên quan.
5. ALB edition **Standard** hoặc **WAF-enhanced** khi gắn vào controller theo hướng dẫn; **Basic ALB không được hỗ trợ** trong tích hợp này.
6. Nếu reuse ALB có sẵn, ALB phải **cùng VPC** với cluster và chưa được gắn vào một cluster khác trong trường hợp tài liệu không cho phép.

**Không chọn hai vSwitch cùng AZ** rồi xem đó là multi-AZ HA. Một ALB được triển khai nhiều AZ nhưng tất cả Pod ở một AZ vẫn có điểm yếu ứng dụng. Nên cấu hình **Deployment replicas**, **topology spread** và node pools ở nhiều AZ.

### 2.3. Internet ALB hay Intranet ALB?

| Kiểu ALB | Đường truy cập | Kịch bản | Rủi ro |
| --- | --- | --- | --- |
| **Internet** | Có public entry point theo cấu hình | Website, API cho khách hàng ngoài Internet | WAF/TLS/ACL/abuse, chi phí Internet |
| **Intranet** | Chỉ truy cập qua mạng private và các kết nối được phép | API nội bộ, ứng dụng back-office | Sai route/VPN/CEN, access control nội bộ |

Thông số **spec.config.addressType** được chọn khi **tạo AlbConfig/ALB**; với ALB do controller tạo, đây là thuộc tính **creation-only** theo tài liệu. Không giả định chỉ đổi Internet thành Intranet qua YAML sẽ chuyển ALB hiện có an toàn. Khi muốn đổi phương án public/private, thường phải lập kế hoạch ALB mới và cutover.

### 2.4. Kiểm tra tài nguyên trước khi triển khai

Các lệnh sau **chỉ đọc Kubernetes state** khi kubeconfig đã trỏ đúng cluster được phép:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get ingressclass
kubectl get albconfig
kubectl get ingress -A
kubectl get svc -A
~~~

Kết quả cần xác định: **IngressClass alb** có tồn tại không; **AlbConfig alb** do controller tạo đã liên kết ALB nào, có listener port 80 chưa, có 443 chưa; controller add-on có hoạt động không. Với cluster đang phục vụ production, không tự tạo thêm AlbConfig cùng tên hoặc thay IngressClass đang dùng.

## 3. Cài đặt ALB Ingress Controller và quản lý vòng đời

### 3.1. Ba lựa chọn khi cài add-on

Trong **ACK console → Clusters → chọn cluster → Add-ons/Components → Networking → ALB Ingress Controller**, có các phương án:

| Phương án | Tác động | Khi phù hợp |
| --- | --- | --- |
| **New** | Tạo **ALB instance** mới, **AlbConfig tên alb**, **IngressClass tên alb** và HTTP listener **80** | Cluster mới hoặc cần ALB riêng |
| **Existing** | Liên kết ALB có sẵn đủ điều kiện, tạo AlbConfig/IngressClass | Tận dụng ALB đã chuẩn hóa |
| **None** | Chỉ cài controller, **không tạo ALB/AlbConfig/IngressClass** | Team platform muốn chủ động tạo cấu hình riêng |

Khi chọn **New/Existing**, không tự tạo thêm các tài nguyên có tên **alb** nếu đã có. Chọn **None** mà quên tạo AlbConfig/IngressClass sẽ khiến Ingress không có ALB nào để áp dụng.

### 3.2. Phiên bản controller và cấp quyền

ACK managed clusters tạo sau **05/2024** không hỗ trợ add-on ALB Ingress Controller quá cũ **v2.12.0-aliyun.1** hoặc trước đó do thay đổi hạn chế bảo mật. Tài liệu release notes có các phiên bản mới hơn trong năm 2026; hãy chọn bản **tương thích với Kubernetes/cluster** và đọc release notes trước khi upgrade.

Quyền RAM phải được cấp qua **cluster-managed roles/service accounts** theo hướng dẫn ACK; ở **ACK dedicated** có bước cấp quyền riêng. Không nhúng AccessKey vào Pod YAML. Kiểm tra controller có quyền tạo/sửa ALB, listener, server group và truy cập API tương ứng; lỗi thiếu quyền thường xuất hiện trong event/controller logs và ALB resource không được tạo.

### 3.3. Controller quản lý ALB: tránh hai nguồn thay đổi

Một **AlbConfig** ánh xạ **1:1 tới một ALB instance**, còn nhiều Ingress có thể dùng chung IngressClass/ALB đó khi thiết kế cho phép.

**Không sửa trực tiếp listener, ACL, tags, timeout, access logs hoặc forward rules trên ALB console** của ALB do AlbConfig quản lý. Controller reconcile từ Kubernetes có thể **ghi đè thay đổi thủ công** hoặc tạo drift/error. Nếu muốn thay cấu hình, cập nhật **AlbConfig hoặc Ingress annotations** tương ứng, theo quy trình change và kiểm tra diff.

Khi xóa **AlbConfig**, controller có thể release **ALB instance liên kết**. Khi gỡ controller, tài liệu hướng dẫn xử lý AlbConfig theo thứ tự để tránh tài nguyên orphan hoặc mất ALB ngoài ý muốn. **Không xóa AlbConfig trong production chỉ để thử câu lệnh cleanup.**

## 4. AlbConfig – IngressClass – Ingress: mối liên kết bắt buộc

### 4.1. AlbConfig là custom resource của Alibaba Cloud

Một ví dụ **chỉ dành cho lab** khi cài controller bằng lựa chọn **None** và cần tạo ALB mới:

~~~yaml
apiVersion: alibabacloud.com/v1
kind: AlbConfig
metadata:
  name: alb-lab
spec:
  config:
    name: alb-shop-lab
    addressType: Internet
    edition: Standard
    zoneMappings:
      - vSwitchId: vsw-REPLACE-AZ-A
      - vSwitchId: vsw-REPLACE-AZ-B
  listeners:
    - port: 80
      protocol: HTTP
~~~

Phải thay các vSwitch IDs bằng **hai vSwitch thực** ở hai AZ được ALB hỗ trợ trong cùng VPC ACK. Các tên minh họa chưa chắc hợp lệ; không apply trước khi thay. Mẫu trên có thể tạo **ALB public tính phí** nếu áp dụng thật.

**Không tạo mẫu này khi installation mode đã có AlbConfig alb**, trừ khi bạn chủ đích thêm **ALB thứ hai**, có quota và đã duyệt chi phí.

### 4.2. IngressClass gắn AlbConfig với Ingress

Với AlbConfig tên **alb-lab**, một IngressClass tương ứng:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: alb-lab
spec:
  controller: ingress.k8s.alibabacloud/alb
  parameters:
    apiGroup: alibabacloud.com
    kind: AlbConfig
    name: alb-lab
~~~

Khi Ingress chỉ định **spec.ingressClassName: alb-lab**, controller áp dụng rule lên ALB instance trong AlbConfig **alb-lab**. Nếu controller cài kiểu **New** và đã tạo mặc định **alb**, thường dùng **ingressClassName: alb** mà không cần tạo hai manifest trên.

### 4.3. Một ALB phục vụ nhiều Ingress hay nhiều ALB riêng?

| Thiết kế | Ưu điểm | Cần cân nhắc |
| --- | --- | --- |
| **Một ALB, nhiều Ingress** | Ít ALB instances, chia sẻ listener và capacity | Rule limits, blast radius, security boundary, ownership |
| **ALB riêng cho ứng dụng nhạy cảm** | Tách WAF/access logs/network/chi phí rõ | Nhiều resources và phí cố định hơn |
| **Public ALB và private ALB riêng** | Tách traffic người dùng và nội bộ | Cần hai AlbConfig/IngressClass và DNS riêng |
| **ALB riêng cho môi trường prod/dev** | Dễ quản trị thay đổi và hạn chế rủi ro | Tăng chi phí nhưng giảm nhầm cấu hình |

Một ALB có giới hạn listeners, certificates, forward rules, server groups và capacity; phải đối chiếu **quotas thực tế** trước khi gom hàng chục ứng dụng vào cùng ALB. Không trộn traffic dev và prod trên cùng ALB chỉ vì muốn giảm phí.

## 5. Triển khai HTTP route: Deployment → Service → Ingress

### 5.1. Mô hình thực hành

Giả sử ACK cluster đã cài ALB Ingress Controller bằng tùy chọn **New**, có **AlbConfig alb** và **IngressClass alb**. Ứng dụng demo nằm ở namespace **shop-demo** và phục vụ domain minh họa **shop.example.com**.

~~~text
http://shop.example.com/
    │
    ▼
ALB listener HTTP:80
    │ host=shop.example.com, path=/
    ▼
Ingress shop-web-ingress (class=alb)
    │
    ▼
Service shop-web-svc:80
    │ label selector app=shop-web
    ▼
2 Pods nginx-demo:80
~~~

Image **nginxdemos** trong ví dụ lấy từ tài liệu ACK; chỉ dùng trong lab, không tự dùng image tag latest cho production khi chưa kiểm chứng. Với production, pin image digest, dùng registry được tin cậy và cập nhật theo quy trình bảo mật.

### 5.2. Namespace, Deployment và Service

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-demo
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: shop-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-web
  template:
    metadata:
      labels:
        app: shop-web
    spec:
      containers:
        - name: web
          image: registry.cn-hangzhou.aliyuncs.com/acs-sample/nginxdemos:latest
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: shop-web-svc
  namespace: shop-demo
spec:
  selector:
    app: shop-web
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

**Manifest dùng Service ClusterIP khi ACK chạy Terway.** Nếu cluster dùng **Flannel**, sửa Service thành **type: NodePort** trước khi apply; Flannel không hỗ trợ ClusterIP làm backend ALB Ingress. Service type LoadBalancer cũng được hỗ trợ nhưng có thể tạo một load balancer khác, gây phí và phức tạp hơn.

Kiểm tra Pod và endpoint trước khi tạo Ingress:

~~~bash
kubectl get deployment,service,pods -n shop-demo -o wide
kubectl get endpointslice -n shop-demo
kubectl rollout status deployment/shop-web -n shop-demo
kubectl describe service shop-web-svc -n shop-demo
~~~

**Namespace** chỉ là phạm vi logic của Kubernetes object; không tự tạo network isolation. Muốn chặn truy cập giữa namespace phải kết hợp NetworkPolicy hoặc các lớp security được CNI hỗ trợ.

### 5.3. Tạo Ingress và health check

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web-ingress
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "5"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
spec:
  ingressClassName: alb
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

Điểm kiểm tra:

- **ingressClassName** phải tham chiếu đúng IngressClass/AlbConfig đang hoạt động.
- **Service** phải ở cùng namespace với Ingress, selector phải chọn đúng Pod và **port** phải bằng số được khai báo ở Service (không tự lấy containerPort).
- Annotation health check dùng **GET /** thay cho mặc định HEAD, vì không phải backend nào cũng hỗ trợ HEAD trả 2xx.
- **shop.example.com** là tên miền minh họa; dùng domain do bạn quản lý hoặc Host header khi kiểm thử.
- Mặc định ALB mới do controller tạo có listener **HTTP 80**, chưa có listener HTTPS 443.

### 5.4. Thực hiện có kiểm soát

Sau khi lưu các resource vào **shop-web.yaml** trong môi trường lab được phép:

~~~bash
kubectl config current-context
kubectl apply --dry-run=client -f shop-web.yaml
kubectl diff -f shop-web.yaml
kubectl apply -f shop-web.yaml

kubectl get pods,svc,ingress -n shop-demo -o wide
kubectl describe ingress shop-web-ingress -n shop-demo
kubectl get ingressclass alb -o yaml
kubectl get albconfig alb -o yaml
~~~

Trên production có GitOps, thay đổi phải đi qua repository/pipeline được phê duyệt; không apply một bản manifest chưa review. Nếu câu lệnh dry-run hoặc diff thất bại, dừng và sửa, không bỏ qua lỗi rồi tiếp tục.

### 5.5. DNS và request đầu tiên

ALB có **DNS name** trong console/Ingress status. Với domain public, thường tạo **CNAME** từ tên miền ứng dụng đến DNS của ALB; không hardcode một IP thay đổi theo kiến trúc. Có thể kiểm thử host-based routing **trước khi sửa DNS**:

~~~bash
ALB_DNS="REPLACE-WITH-ALB-DNS-NAME"
curl -i -H 'Host: shop.example.com' "http://$ALB_DNS/"

kubectl get ingress shop-web-ingress -n shop-demo -o wide
kubectl get svc shop-web-svc -n shop-demo -o yaml
kubectl get endpointslice -n shop-demo
~~~

Với **Intranet ALB**, phải chạy từ ECS/VPC hoặc mạng có kết nối hợp lệ. DNS trỏ về private ALB không làm client Internet có quyền truy cập.

### 5.6. Nhiều Service cùng host, route theo path

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-routes
  namespace: shop-demo
spec:
  ingressClassName: alb
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-svc
                port:
                  number: 80
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

Đây là ví dụ route giả định **orders-svc** đã tồn tại cùng namespace. Ingress không tự xóa **/api/orders** khỏi URI gửi về backend; nếu ứng dụng chỉ phục vụ **/**, cần cấu hình path rewrite của ALB và kiểm thử lại. Khi nhiều rules chồng nhau, phải kiểm tra **priority/order** và không trông chờ thứ tự xuất hiện trong file YAML luôn quyết định kết quả.

Không đưa **admin.example.com** lên chung Internet ALB chỉ vì ít ai biết URL; yêu cầu API nội bộ nên dùng **Intranet ALB** riêng hoặc policy truy cập phù hợp.

## 6. HTTPS, chứng chỉ, redirect và TLS tới backend

### 6.1. Hai chặng bảo mật đường truyền

ALB có thể **terminate TLS** ở listener HTTPS 443, sau đó forward tới Pod qua HTTP, HTTPS hoặc gRPC theo cấu hình. **HTTPS từ browser đến ALB không tự bảo đảm HTTPS từ ALB đến Pod**.

~~~text
Browser ── HTTPS/TLS ──> ALB:443 ── HTTP hoặc HTTPS ──> Backend Pod
                ^                          ^
         Chứng chỉ tại ALB          Backend-protocol thực tế
~~~

Tài liệu Alibaba Cloud ACK cập nhật **12/10/2026** mô tả ba cách cung cấp chứng chỉ:

| Phương án | Nơi lưu chứng chỉ | Khi phù hợp |
| --- | --- | --- |
| **Automatic certificate discovery** | Certificate Management Service; tìm theo TLS host | Team quản lý cert tập trung ở cloud |
| **Kubernetes TLS Secret** | Secret loại kubernetes.io/tls cùng namespace Ingress | Cert-manager hoặc pipeline quản lý cert trong cluster |
| **Certificates trong AlbConfig** | Certificate ID từ Certificate Management Service | Team platform muốn chỉ định cert ở HTTPS listener |

Với TLS Secret, phải quản lý private key, quyền RBAC, backup/renewal và encryption at rest cho cluster theo yêu cầu. Không đưa certificate private key vào Git hoặc các ví dụ công khai.

### 6.2. ALB mới mặc định chưa có HTTPS listener

Khi controller cài kiểu New, **AlbConfig alb** thường chỉ có **HTTP:80**. Để bật HTTPS, cập nhật AlbConfig hiện hữu, thêm listener:

~~~yaml
# Trích đoạn spec.listeners, KHÔNG phải manifest AlbConfig hoàn chỉnh.
spec:
  listeners:
    - port: 80
      protocol: HTTP
    - port: 443
      protocol: HTTPS
~~~

Thực hiện:

~~~bash
kubectl get albconfig alb -o yaml
kubectl edit albconfig alb
kubectl get albconfig alb -o yaml
~~~

**Giữ nguyên spec.config** và các listener/cert/ACL/log hiện có. Trích đoạn trên chỉ minh họa vị trí field; không apply nó như một file đầy đủ vì có thể làm mất cấu hình. HTTPS listener cần chứng chỉ tương thích, nếu không controller có thể báo lỗi hoặc ALB không phục vụ HTTPS.

### 6.3. Dùng TLS Secret cho Ingress

Giả sử đã có chứng chỉ hợp lệ cho **shop.example.com** tại máy quản trị:

~~~bash
# Chỉ thực hiện trên cluster lab; không commit private key.
kubectl create secret tls shop-tls \
  --cert=shop-cert.pem \
  --key=shop-key.pem \
  -n shop-demo
~~~

Một Ingress HTTPS thay thế cho Ingress HTTP trước đó:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web-ingress
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
    alb.ingress.kubernetes.io/ssl-redirect: "true"
    alb.ingress.kubernetes.io/backend-protocol: "http"
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/"
spec:
  ingressClassName: alb
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-tls
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web-svc
                port:
                  number: 80
~~~

**Ý nghĩa:**

- **listen-ports** chọn cả HTTP 80 và HTTPS 443 cho Ingress; hai listeners phải có trong AlbConfig.
- **ssl-redirect: true** redirect từ HTTP sang HTTPS; theo Alibaba Cloud ALB Ingress tài liệu hiện hành, dùng **HTTP 308**.
- **backend-protocol: http** nghĩa là ALB kết nối tới backend bằng HTTP; chứng chỉ HTTPS chỉ bảo vệ chặng client→ALB.
- **tls.hosts** phải phù hợp host của routing rule, **secretName** tham chiếu Secret ở cùng namespace.

Trong lab, **sửa Ingress shop-web-ingress hiện có**, đừng tạo một Ingress thứ hai trùng host/path rồi khiến rule priority xung đột.

### 6.4. Dùng Certificate Management Service

Nếu cert được quản lý ở **Certificate Management Service (CMS)**, có thể dùng **automatic discovery** theo host trong spec.tls mà **không điền secretName**, hoặc chỉ định certificate ID trong AlbConfig listener theo tài liệu. Chọn một cơ chế rõ ràng và kiểm tra **precedence** khi nhiều cơ chế cùng áp dụng. Chứng chỉ ở CMS thay đổi không phải lúc nào cũng được controller dùng ngay nếu không có reconcile event; xem hướng dẫn refresh/renewal của đúng version.

**Không bật HTTPS bằng self-signed certificate cho production public** vì client thường không tin CA; self-signed chỉ phù hợp lab cô lập.

### 6.5. HTTPS tới backend và HTTP/2 hoặc gRPC

Annotation **alb.ingress.kubernetes.io/backend-protocol** cho phép các giá trị chính **http**, **https** và **grpc** theo loại listener. Nếu muốn TLS từ ALB đến Pod:

1. Container thực sự lắng nghe HTTPS ở đúng port.
2. Service **targetPort** và Ingress Service port trỏ tới cổng đó.
3. Chọn backend-protocol **https**.
4. Đặt health check protocol tương thích với backend.
5. Kiểm tra chứng chỉ của backend, cách ALB xử lý TLS, khả năng hỗ trợ SNI/trust theo sản phẩm và network path thực.

Đừng giả định Secret TLS của Ingress cũng tự cấu hình HTTPS trên Spring Boot container. Với gRPC, ALB có điều kiện về HTTPS listener, protocol và health check gRPC riêng; kiểm tra docs thay vì chỉ đổi chuỗi annotation.

### 6.6. Kiểm tra chứng chỉ và chuyển hướng

~~~bash
# Sau khi DNS hợp lệ:
curl -Iv https://shop.example.com/
curl -I http://shop.example.com/

# Xem chứng chỉ do ALB trả:
openssl s_client -connect shop.example.com:443 \
  -servername shop.example.com -showcerts
~~~

Xác nhận chứng chỉ SAN đúng domain, chain/expiry, TLS versions và HTTP→HTTPS redirect không tạo vòng lặp. **Không dùng curl -k** để bỏ qua lỗi chứng chỉ trong kiểm tra production.

Backend Spring Boot có thể dựa vào **X-Forwarded-Proto, X-Forwarded-For, Host** để nhận biết client scheme và IP; cần trust proxy đúng cách. Không tin forwarding headers do client tự gửi khi ALB chưa kiểm soát/sanitize theo chính sách. Các chính sách CORS, HSTS, cookie Secure/SameSite và CSRF phải được kiểm chứng riêng.

## 7. Health check hai tầng: Kubernetes và ALB

### 7.1. Readiness không giống ALB health check

| Kiểm tra | Thực hiện bởi | Mục đích | Tín hiệu |
| --- | --- | --- | --- |
| **Startup probe** | Kubelet | Cho app đủ thời gian khởi tạo | Container startup |
| **Liveness probe** | Kubelet | Quyết định restart container khi app không còn hoạt động | Healthy ở mức process |
| **Readiness probe** | Kubelet | Quyết định Pod có đủ điều kiện nhận request qua Service | Endpoint Ready |
| **ALB health check** | ALB server group | Đánh giá backend có thể phục vụ traffic qua ALB không | Healthy/Unhealthy trên ALB |

Pod Kubernetes **Running** chưa chắc **Ready**, và Pod Ready chưa chắc ALB đã cho backend **Healthy**. Một Pod có thể trả HTTP 200 cho readiness endpoint nhưng ALB lại probe sai **path, method, host header, port hoặc protocol** và đánh dấu Unhealthy.

### 7.2. Spring Boot Actuator readiness endpoint

Với một Spring Boot API, có thể dùng **/actuator/health/readiness** và **/actuator/health/liveness**, sau khi cài Actuator và cấu hình health probes. Trong ứng dụng, một cấu hình minh họa:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Kubernetes Deployment dùng các probes khác nhau:

~~~yaml
# Trích đoạn spec.template.spec.containers[0] trong Deployment.
containers:
  - name: orders-api
    image: registry.example.com/shop/orders-api:1.0.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

**Image registry.example.com chỉ là placeholder**, và các probe phải được đưa đúng vị trí trong Deployment thật. Tùy phiên bản Spring Boot/Spring Security, endpoints có thể bị giới hạn; hãy bảo đảm **readiness trả 200 khi sẵn sàng**, không bị login redirect/401, còn khi không sẵn sàng trả trạng thái báo lỗi. Không làm liveness phụ thuộc vào RDS/OSS đến mức sự cố dịch vụ bên ngoài khiến toàn bộ container restart đồng loạt.

### 7.3. ALB health check cho API

Một Ingress route tới orders-svc có thể dùng:

~~~yaml
metadata:
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-path: "/actuator/health/readiness"
    alb.ingress.kubernetes.io/healthcheck-code: "http_2xx"
    alb.ingress.kubernetes.io/healthcheck-interval-seconds: "5"
    alb.ingress.kubernetes.io/healthcheck-timeout-seconds: "3"
    alb.ingress.kubernetes.io/healthy-threshold-count: "3"
    alb.ingress.kubernetes.io/unhealthy-threshold-count: "3"
~~~

Các annotations này cấu hình **ALB server group** theo hướng dẫn. Trường healthcheck-enabled mặc định có thể là **false**, nên bật và đặt chính xác khi backend cần health check riêng. **ALB health check** không tự copy **readinessProbe** từ Pod. Khi gắn nhiều Service/rules, kiểm tra phạm vi tác dụng annotation và server group thực tế thay vì cho rằng mọi route đều dùng cùng health config.

### 7.4. Cân bằng probe với thời gian startup

Một ứng dụng Java có thể cần 20–60 giây để khởi tạo schema/cache. Nếu liveness quá sớm, kubelet liên tục restart app. Nếu ALB unhealthy threshold quá nhạy, ALB có thể loại backend khi chỉ có độ trễ nhỏ. Ngược lại health interval quá dài khiến failover chậm.

Với mọi môi trường cần quyết định:

- Thời gian khởi tạo/p99 startup của ứng dụng.
- Khi nào Pod thật sự sẵn sàng nhận request.
- Độ trễ cho phép để ALB loại backend không khỏe.
- Thời gian giữ connection khi scale down/rolling deploy.
- Thời gian và số backend tối thiểu để đáp ứng SLO.

Trên Kubernetes, **PodDisruptionBudget**, rollingUpdate **maxUnavailable/maxSurge**, readiness và **preStop/terminationGracePeriodSeconds** giúp giảm gián đoạn. Trên ALB, có **connection draining** và **slow start** khi hỗ trợ; chúng bổ sung cho nhau, không thay thế.

## 8. Canary release, routing priority và advanced annotations

### 8.1. Canary là phân phối request có điều kiện

Giả sử team shop chuẩn bị nâng cấp **orders-api v1 → v2**. Thay vì chuyển 100% traffic ngay, tạo một **Service v2** và một **canary Ingress** cùng host/path với Ingress production. ALB phân traffic theo header/cookie/weight theo rule được hỗ trợ.

~~~mermaid
flowchart LR
    C["Client"] --> ALB["ALB listener 443"]
    ALB --> TEST{"Có header test hoặc điều kiện canary?"}
    TEST -- "Test cohort" --> V2["orders-v2-svc"]
    TEST -- "Khác" --> WEIGHT{"Tỷ lệ canary?"}
    WEIGHT -- "10%" --> V2
    WEIGHT -- "90%" --> V1["orders-v1-svc"]
~~~

Theo hướng dẫn **ALB Ingress canary 23/06/2026**, thứ tự điều kiện có độ ưu tiên: **header → cookie → weight**. Với môi trường có canary rule theo header và theo weight, nên tạo **hai canary Ingress riêng**, không trộn header/cookie-based và weight-based trong cùng một Ingress.

### 8.2. Canary theo weight

Giả sử Ingress chính đã route **api.example.com/api/orders** tới **orders-v1-svc:80**. Sau khi triển khai **orders-v2-svc** cùng namespace, thêm Ingress canary:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-canary-10
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/canary: "true"
    alb.ingress.kubernetes.io/canary-weight: "10"
    alb.ingress.kubernetes.io/order: "3"
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-v2-svc
                port:
                  number: 80
~~~

**Yêu cầu bắt buộc:** Có Ingress production cùng host/path, canary Ingress đặt **canary: "true"** và host **khớp chính xác** host production. Với nhiều canary rules, chỉ định **order** (1–1000, số nhỏ ưu tiên cao) để tránh hành vi phụ thuộc sắp xếp tên/namespace.

**10% là phân phối dựa trên traffic và policy**, không phải cam kết cứ 10 request là một request v2. Sticky session, retry, khách hàng có tần suất request khác nhau và tập mẫu nhỏ có thể khiến kết quả quan sát khác 10%.

### 8.3. Canary theo header

Để nhóm QA có thể thử v2 ngay cả khi chưa cho nhiều khách hàng vào:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-canary-qa
  namespace: shop-demo
  annotations:
    alb.ingress.kubernetes.io/canary: "true"
    alb.ingress.kubernetes.io/canary-by-header: "X-Release-Track"
    alb.ingress.kubernetes.io/canary-by-header-value: "qa"
    alb.ingress.kubernetes.io/order: "2"
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /api/orders
            pathType: Prefix
            backend:
              service:
                name: orders-v2-svc
                port:
                  number: 80
~~~

Test:

~~~bash
curl -i -H 'X-Release-Track: qa' https://api.example.com/api/orders
curl -i https://api.example.com/api/orders
~~~

Backend v1 và v2 nên có response header hoặc log marker khác nhau để biết request đi đâu. Nếu người dùng có thể tự gán header canary và v2 chứa tính năng chưa được phép công khai, **header-based canary không phải authorization**. Chỉ sử dụng nó cho thử nghiệm traffic, không làm ranh giới bảo mật cho feature nhạy cảm.

### 8.4. Canary theo cookie

Có thể dùng annotation **canary-by-cookie** và giá trị cookie **always** hoặc **never** theo tài liệu. Ví dụ nếu tên cookie là **qa_track**, client có giá trị **always** sẽ được route tới canary theo rule phù hợp, giá trị **never** sẽ dùng phiên bản cũ. Không giả định cookie bất kỳ như **beta=true** được ALB hiểu nếu khác định dạng mà controller yêu cầu.

### 8.5. Quy trình rollout và rollback

| Giai đoạn | Traffic v2 | Điều kiện chuyển |
| --- | --- | --- |
| **Preparation** | 0% | v2 Pods Ready, DB migration tương thích, health check |
| **Internal QA** | Header/cookie | Chức năng, latency và error rate tốt |
| **Canary nhỏ** | Ví dụ 5–10% | Theo dõi 4xx/5xx, p95/p99, CPU và business metrics |
| **Canary lớn** | Ví dụ 25–50% | So sánh với v1, không có regression |
| **Promotion** | 100% tới v2 | Cập nhật production Ingress/Service có kiểm soát |
| **Cleanup** | Bỏ canary Ingress | Gỡ rule và version cũ sau khi đã xác minh |

**Rollback nhanh** có thể bắt đầu bằng giảm canary-weight về **0**, bỏ header/cookie canary rules hoặc dừng version v2, tùy tình trạng. Nếu đã đổi schema database không tương thích, đổi weight về 0 **chưa chắc đủ**; phải có migration/rollback plan cho cả dữ liệu.

### 8.6. Các annotations vận hành khác

| Annotation / tính năng | Dùng khi | Lưu ý |
| --- | --- | --- |
| **alb.ingress.kubernetes.io/order** | Nhiều rule có điều kiện chồng lấn | Số nhỏ được ưu tiên cao hơn |
| **alb.ingress.kubernetes.io/backend-scheduler** | Chọn weighted round-robin, least connections hoặc hash | Kiểm tra khác biệt giữa wrr/wlc/sch/uch |
| **alb.ingress.kubernetes.io/sticky-session** | Giữ client trên cùng backend theo cookie | Không thay session store chung |
| **alb.ingress.kubernetes.io/slow-start-enabled** | Tránh dồn traffic lên Pod mới | Phải quan sát capacity và thời gian khởi tạo |
| **alb.ingress.kubernetes.io/connection-drain-enabled** | Hoàn tất request khi Pod rời server group | Phối hợp preStop và terminationGracePeriodSeconds |
| **alb.ingress.kubernetes.io/traffic-limit-qps** | Giảm request rate vào một forward rule | Không thay rate limit theo user/token |
| **alb.ingress.kubernetes.io/rewrite-target** | Backend không nhận path đầy đủ | Kiểm tra URI và query sau rewrite |
| **alb.ingress.kubernetes.io/enable-cors** | Browser cross-origin API | CORS không phải authentication |
| **alb.ingress.kubernetes.io/backend-keepalive** | Tái sử dụng kết nối backend | Phối hợp timeout/ngắt kết nối |

Một số trường hỗ trợ, dải giá trị và mặc định thay đổi theo controller version. Trước khi thêm annotation, **đối chiếu configuration dictionary**, kiểm tra tài nguyên ALB được reconcile thành công và thử nghiệm có giám sát.

## 9. Bảo mật ALB Ingress: từ Internet tới Pod

### 9.1. Đe dọa và lớp bảo vệ

| Ranh giới | Nguy cơ | Biện pháp |
| --- | --- | --- |
| **Client → Internet ALB** | Tấn công API, brute force, bot, TLS yếu | HTTPS, WAF, ACL, rate limiting, log, auth |
| **ALB listener → Pod/Node** | Backend mở sai port hoặc SG | VPC/SG, NetworkPolicy, đúng backend protocol |
| **Ingress/AlbConfig API** | User Kubernetes sửa route hoặc public ALB | RBAC, admission policies, GitOps review |
| **Kubernetes TLS Secret** | Key bị đọc bởi user không phù hợp | RBAC, encryption at rest, rotation |
| **App → RDS/OSS** | Container credential bị lộ | RAM role/RRSA, least privilege, private endpoint |
| **App API authorization** | User đọc dữ liệu người khác | Login, entitlement, ownership check tại ứng dụng |
| **Monitoring/logging** | Lộ token/cookie/PII qua log | Masking, retention, access control |

**ALB Ingress giúp định tuyến và bảo vệ traffic, nhưng không thay xác thực/phân quyền nghiệp vụ** trong Spring Boot. Một rule host/path cho phép request đến đúng API không chứng minh người gọi được phép truy cập đơn hàng hoặc dữ liệu cá nhân.

### 9.2. Intranet ALB cho endpoint nội bộ

Các endpoint như **admin API, internal service, metrics hoặc database proxy** không nên mặc định đi qua Internet ALB. Một Intranet ALB chỉ có private IP theo thiết kế, truy cập qua VPC/VPN/CEN/Express Connect được phép. Vẫn cần network ACL, Pod policy và authorization: **private network không đồng nghĩa trusted identity**.

Trong môi trường nhiều team/namespace, xem xét:

- ALB riêng cho domain nội bộ và domain public.
- RBAC giới hạn ai được sửa **AlbConfig, IngressClass, Ingress, Secret TLS**.
- Admission checks để chặn tạo public Ingress ngoài danh sách được phép.
- Namespace và resource quota để tránh tranh giành tài nguyên.
- Security group chỉ cho đúng ALB kết nối Pod/Node ở cổng backend.

### 9.3. Terway và NetworkPolicy

**Terway** hỗ trợ Pod networking với ENI và NetworkPolicy theo chế độ được hỗ trợ; **Flannel** trong ACK không có cùng mức hỗ trợ NetworkPolicy. Vì vậy:

- Với **Terway**, có thể tạo policy chỉ cho Pod nhận kết nối từ dải/đối tượng được cấp phép, nhưng phải đối chiếu **source IP thực tế sau ALB** và Pod VPC topology.
- Với **Flannel**, phải chú ý NodePort và security group của node; không kỳ vọng NetworkPolicy tự chặn nếu CNI không hỗ trợ.
- Nếu egress pod truy cập RDS/OSS qua VPC, cần cấu hình policy và RAM đúng; tránh mở rộng egress toàn Internet khi không cần.

Một network policy viết đúng cú pháp nhưng sai IP/source model có thể **chặn tất cả ALB health checks**. Luôn kiểm tra với traffic thật trước khi bật deny rộng trên production.

### 9.4. WAF và rate limiting

ALB có edition **WAF-enhanced** và tích hợp Web Application Firewall theo sản phẩm/gói hỗ trợ. Có thể áp dụng managed rules, custom rules và chính sách chống lạm dụng. Tuy vậy:

- WAF không tự phát hiện user đã mua hàng hoặc có quyền xem dữ liệu.
- QPS limit theo ALB rule không tương đương rate limiting theo account/API key.
- Bot challenge có thể gây ảnh hưởng cho mobile app, API client và synthetic health checks.
- CORS **không phải** lớp chống request từ server khác; các client không phải browser có thể bỏ qua CORS.
- Ghi log để phân biệt blocked request với lỗi backend, có exception rule và rollback.

### 9.5. Quản lý forwarding headers và IP client

ALB có thể gửi **X-Forwarded-For**, **X-Forwarded-Proto** và các forwarding headers. Ứng dụng phải được cấu hình chỉ tin header do trusted proxy tạo, không chấp nhận IP client do người dùng tự khai báo. Nếu dùng nhiều tầng **CDN → WAF → ALB**, nguồn IP và header chain phải được thống nhất, nếu không security audit hoặc rate limiting có thể bị sai.

Không ghi Bearer token/JWT, cookie xác thực hoặc thông tin cá nhân nguyên văn vào access logs. Tạo request ID/trace ID xuyên qua ALB và backend để đối soát sự cố.

## 10. Observability, ALB access logs và kiểm soát chi phí

### 10.1. Một request đi qua nhiều lớp nên phải giám sát nhiều lớp

~~~mermaid
flowchart LR
    A["Client request"] --> B["ALB access logs + CloudMonitor"]
    B --> C["Server group health/metrics"]
    C --> D["Service / Pod / HPA"]
    D --> E["Spring Boot application logs"]
    E --> F["RDS / OSS dependency metrics"]
    B -. "Trace ID" .-> E
~~~

Nếu ứng dụng trả 5xx, cần tìm nơi phát sinh lỗi. **ALB 5xx** có thể do không có backend khỏe hoặc timeout; **backend 5xx** có thể do Spring Boot exception hay lỗi RDS. Một dashboard chỉ đếm tổng 5xx không đủ để điều tra.

| Tín hiệu | Nguồn | Câu hỏi cần trả lời |
| --- | --- | --- |
| **ALB 4xx/5xx** | CloudMonitor/ALB metrics | Edge chặn request hay không có backend? |
| **Backend HTTP status/latency** | ALB access log, SLS | Pod trả mã gì, mất bao lâu? |
| **Healthy/Unhealthy server count** | ALB server groups | Có backend sẵn sàng nhận request không? |
| **Connection count, QPS, bytes** | ALB metrics | Có spike tải hoặc DDoS/bot? |
| **Controller reconciliation errors** | Kubernetes events/controller logs | Ingress đã được đồng bộ sang ALB chưa? |
| **Pod Ready, restarts, OOMKilled** | kubectl/ACK | Ứng dụng đang thực sự khỏe không? |
| **EndpointSlice** | Kubernetes API | Service đã chọn đúng Pod/port chưa? |
| **p95/p99 API latency** | APM/tracing/SLS | Độ trễ đến từ ALB hay ứng dụng/RDS? |
| **Certificate expiration** | Certificate Management Service/Kubernetes | TLS có sắp hết hạn? |
| **ALB fee/LCU/EIP traffic** | Billing, CloudMonitor | Chi phí tăng vì traffic hay nhiều rule? |

### 10.2. SLS access logs và CloudLens for ALB

**Alibaba Cloud ALB** tích hợp với **Simple Log Service (SLS)** cho access logs. Theo hướng dẫn ACK cập nhật 24/06/2026, có thể vào **ACK console → Operations → Log Center → Network Component Logs → ALB Ingress** để cài thành phần và xem dashboard ở **CloudLens for ALB**, với các quyền liên quan.

Một AlbConfig có thể chỉ định **spec.config.accessLogConfig** với **logProject** và **logStore**; Logstore của ALB có quy tắc tên theo tài liệu, ví dụ bắt đầu bằng **alb_**. Nếu cluster đã có pipeline SLS, đừng tạo lại Logstore/Project ngoài kế hoạch; phải gán đúng role và quyền truy cập.

**ALB access logs chỉ ghi lại các HTTP/HTTPS requests được thiết lập thành công**, không bao gồm toàn bộ lỗi bắt tay TLS, TCP connection failure hoặc port scan. Nếu client báo không thể kết nối TLS nhưng access log trống, phải kiểm tra certificate/listener/network/WAF và metrics khác chứ không kết luận không có traffic.

Đối với bảo mật và chi phí:

- Chỉ bật log fields cần thiết và che token, query chứa thông tin nhạy cảm.
- Đặt retention, lifecycle và truy cập SLS theo nhóm vận hành.
- Kiểm tra thông tin địa lý/IP có tuân thủ chính sách dữ liệu.
- Tạo correlation/request ID để nối ALB logs với application logs.
- Thiết lập cảnh báo trên health, 5xx, latency, traffic và certificate expiry.

### 10.3. Quy trình kiểm tra bằng kubectl

~~~bash
# Kubernetes resources và event:
kubectl get ingress -A -o wide
kubectl get ingressclass -o wide
kubectl get albconfig -o yaml
kubectl describe ingress shop-web-ingress -n shop-demo
kubectl get events -n shop-demo --sort-by=.lastTimestamp

# Service discovery:
kubectl get svc -n shop-demo -o wide
kubectl get endpointslice -n shop-demo -o wide
kubectl get pods -n shop-demo -o wide
kubectl describe pod -n shop-demo -l app=shop-web

# Application logs của ví dụ:
kubectl logs deployment/shop-web -n shop-demo --tail=100
~~~

Controller thường là **ACK managed add-on**. Tên namespace/deployment/pod của ALB Ingress Controller phụ thuộc add-on version; tra trong ACK console trước khi dùng kubectl logs thay vì đoán tên và xóa nhầm component.

### 10.4. Cách tính chi phí ALB

Theo **ALB billing 20/08/2026**, chi phí pay-as-you-go gồm:

1. **ALB instance fee:** tính theo thời gian tồn tại, ngay cả khi không còn backend hoặc không có traffic.
2. **LCU fee:** tính theo load balancer capacity units dựa trên các chiều sử dụng như **new connections, concurrent connections, data transfer và rule evaluations**. Với từng listener, dựa trên chiều có mức tiêu thụ cao nhất trong kỳ tính phí, không đơn giản cộng bốn chiều.
3. **Internet data transfer/EIP:** với **Internet ALB**; **Intranet ALB** không có phí truyền Internet ở chính ALB nhưng các dịch vụ liên quan vẫn có chi phí.
4. **WAF, chứng chỉ, SLS, tracing, backend ECS/ACK/ECI:** tùy tính năng và dịch vụ được bật.

Ví dụ định tính:

| Kiến trúc | Phần chi phí cần tính |
| --- | --- |
| Một ALB public dùng chung cho 3 Ingress | Một ALB instance fee, LCU theo traffic/rules, Internet EIP |
| Ba ALB tách riêng cho 3 ứng dụng | Ba ALB instance fees, LCU từng instance, EIP public tương ứng |
| Một Intranet ALB cho API nội bộ | Instance + LCU, không có Internet data transfer của ALB |
| Canary cùng ALB | Thêm route/traffic và capacity; không tự tạo ALB instance khác |
| Bật access log | Phí SLS ingest, storage, queries, retention theo cấu hình |

**Số lượng Ingress không trực tiếp quyết định ALB instance fee** nếu nhiều Ingress cùng share một ALB; nhưng số forwarding rules và request evaluations có thể làm tăng LCU. Ngược lại tạo ALB khác cho từng Ingress có thể tăng phí instance mà không cải thiện latency tương ứng. Trước khi tạo ALB public lab, kiểm tra ngân sách/quota; sau lab chỉ giải phóng tài nguyên theo ownership và kế hoạch đã duyệt.

### 10.5. Vận hành đa AZ

Để giảm downtime khi một AZ gặp sự cố:

- AlbConfig dùng các **vSwitch khác AZ** được ALB hỗ trợ.
- Node pool/Pod replicas đặt ở **nhiều AZ**, có topology spread/affinity hợp lý.
- Pod requests/limits, HPA và capacity node pool đủ cho tải một AZ bị mất theo mục tiêu HA.
- ALB health check loại các backend không khỏe, Kubernetes readiness loại Pod chưa sẵn sàng.
- Đảm bảo dữ liệu RDS/OSS và dịch vụ ngoài cluster cũng có tính sẵn sàng phù hợp.
- Diễn tập rollout/reboot/drain một node trước khi tin rằng hệ thống không downtime.

**ALB multi-AZ không cứu được backend chỉ chạy ở một node.** HA phải được thiết kế xuyên nhiều lớp.

## 11. Chẩn đoán 404, 502, 503, 504, TLS và lỗi reconcile

### 11.1. Bảng điều tra nhanh

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
| --- | --- | --- |
| **Ingress created nhưng ALB không có rule** | Controller chưa cài, sai ingressClass, lỗi RAM API | kubectl get ingressclass/albconfig, describe ingress, controller events |
| **Ingress ADDRESS trống** | AlbConfig/ALB chưa Ready hoặc reconcile lỗi | AlbConfig status, ALB instance state, quyền RAM |
| **HTTP 404 từ ALB** | Host header/path không match forwarding rule | curl với Host đúng; xem listener/rules/order |
| **HTTP 404 từ app** | ALB route đúng nhưng backend không hỗ trợ URI | Application logs, path rewrite, endpoint |
| **HTTP 502** | Backend reset, port/protocol mismatch, container crash | ALB access logs, Pod logs, Service port/targetPort |
| **HTTP 503** | Không có backend healthy, server group rỗng | ALB health, EndpointSlice, readiness, node/pod status |
| **HTTP 504** | Backend chậm hoặc timeout | ALB request timeout, API latency, DB/network dependencies |
| **TLS handshake fail** | HTTPS listener/cert chưa có, chain/SAN/TLS policy | AlbConfig listener 443, certificate validity, openssl |
| **HTTP redirect loop** | ssl-redirect, app/framework tự redirect sai scheme | curl -I và X-Forwarded-Proto handling |
| **Flannel + ClusterIP không hoạt động** | Service type không được ALB Ingress hỗ trợ | Xem CNI; đổi Service sang NodePort/LoadBalancer |
| **Terway backend không reachable** | Pod SG/VPC IP/route hoặc health check port | Pod IP/ENI, SG, vSwitch CIDR, ALB health |
| **Mới deploy app mà ALB Healthy chậm** | Startup/readiness chưa đạt, ALB threshold | Pod probes, ALB health logs, startup time |
| **ALB config sửa console rồi tự trở lại** | Controller reconcile từ AlbConfig/Ingress | Xem Kubernetes manifest/source of truth |
| **Controller permission denied** | RAM role thiếu quyền ALB/VPC/SLB | IAM/ACK add-on grants và API error |
| **Canary 10% nhưng không như mong muốn** | Thiếu canary annotation, host mismatch, order/cookie/header priority | Kiểm tra toàn bộ Ingress và request sampling |
| **Traffic 5xx trong rolling deploy** | Connection draining/preStop chưa phù hợp, replicas/capacity thiếu | Deployment strategy, ALB health/drain, Pod termination |
| **DNS đúng nhưng client không vào được** | ALB Intranet, SG/firewall, chưa có listener | Test từ VPC, ALB network type và listener |
| **ALB instance fee còn tăng sau test** | ALB chưa được release | Resource ownership, AlbConfig, billing console |

### 11.2. Quy trình khoanh vùng theo hop

Khi request **https://api.example.com/api/orders** lỗi:

1. **DNS:** Domain có trỏ đúng ALB DNS không? ALB là Internet hay Intranet?
2. **TLS/listener:** Chứng chỉ khớp host, listener 443 hoạt động, HTTP redirect đúng?
3. **Ingress:** Có đúng host, path, ingressClassName và annotation priority?
4. **ALB forward rule/server group:** Có rule tới đúng Service và backend healthy?
5. **Service/EndpointSlice:** Selector/port/targetPort có đúng; Pod có Ready?
6. **CNI/network:** Terway Pod IP hay Flannel NodePort; security group/route có cho ALB kết nối?
7. **Application:** Endpoint trả status gì, có lỗi DB/OSS hoặc Java exception?
8. **Monitoring:** ALB logs, metrics, SLS/APM và tracing cho biết lỗi ở đâu?

~~~mermaid
flowchart TD
    REQ["Request lỗi"] --> DNS{"DNS / reachability OK?"}
    DNS -- "Không" --> NET["Xem DNS, ALB public/private, VPC"]
    DNS -- "Có" --> LISTEN{"TLS + listener OK?"}
    LISTEN -- "Không" --> TLS["Cert, AlbConfig listener, redirect"]
    LISTEN -- "Có" --> ROUTE{"Ingress host/path match?"}
    ROUTE -- "Không" --> RULE["IngressClass, rules, priority"]
    ROUTE -- "Có" --> HEALTH{"ALB backend healthy?"}
    HEALTH -- "Không" --> ENDPOINT["Service, EndpointSlice, CNI, probes"]
    HEALTH -- "Có" --> APP["App logs, port, RDS, timeout"]
~~~

### 11.3. Ví dụ so sánh lỗi health check

Giả sử Pod trả:

~~~text
GET /actuator/health/readiness → 200
HEAD /                         → 405
GET /api/orders                → 200
~~~

Nếu ALB health check mặc định **HEAD /**, ALB có thể đánh dấu backend Unhealthy mặc dù API hoạt động. Sửa **healthcheck-method: GET** và **healthcheck-path: /actuator/health/readiness** trên Ingress phù hợp, không tắt health checks hoặc cho phép mọi HTTP status code.

Một ví dụ khác: ALB chuyển **http** tới Service **targetPort 8443** đang chỉ chấp nhận TLS. Backend có thể reset kết nối, tạo 502; phải khớp **backend-protocol: https**, Service port và endpoint TLS.

### 11.4. Khi nào lỗi xuất phát từ controller, không phải ALB?

Controller là control plane. Nếu controller bị lỗi hoặc thiếu quyền, **rule mới có thể không được đồng bộ**, nhưng ALB data plane đang tồn tại có thể vẫn phục vụ theo cấu hình cũ. Không dùng trạng thái Pod của controller để kết luận ALB đã ngừng phục vụ; đồng thời cũng không coi ALB vẫn trả 200 là bằng chứng mọi manifest mới đã có hiệu lực.

Ghi lại version controller và đọc release notes khi nâng cấp. Trước thay đổi lớn, lưu snapshot cấu hình Kubernetes, kiểm tra Ingress/AlbConfig, quota ALB và rollback plan.

## 12. Bài thực hành: công khai Spring Boot API qua ALB Ingress

### 12.1. Bối cảnh và yêu cầu

Đội thương mại điện tử vận hành ứng dụng **shop-api** trên ACK. Hai chức năng chính:

- **Web frontend** tại **shop.example.com/**.
- **Orders API** tại **api.example.com/api/orders**.

Ứng dụng cần HTTPS, scale hai Pod tại hai AZ, readiness/ALB health check, và một đợt canary cho orders-api v2. Dữ liệu đơn hàng nằm ở **ApsaraDB RDS** private, tệp ảnh nằm ở **OSS**.

~~~mermaid
flowchart TB
    CUSTOMER["Customer browser"] --> DNS["Public DNS"]
    DNS --> ALB["Internet ALB:80/443, TLS, host/path"]
    ALB --> WEB["shop-web Service"]
    ALB --> API["orders Service v1/v2"]
    WEB --> WPODS["Frontend Pods AZ A/B"]
    API --> APODS["Spring Boot Pods AZ A/B"]
    APODS --> RDS["RDS private"]
    APODS --> OSS["OSS"]
    ALB --> SLS["SLS access logs / CloudMonitor"]
    APODS --> APPLOG["Application logs / traces"]
~~~

**Không bắt buộc tạo tài nguyên cloud thật để hoàn thành kiến thức.** Nếu không có cluster hoặc ngân sách, có thể nộp manifest, bảng thiết kế và ma trận kết quả kỳ vọng. Nếu có lab, chỉ thao tác trên account/cluster/namespace **được phép**, không dùng cluster production.

### 12.2. Nhiệm vụ A – Chọn kiến trúc

Lập bảng:

| Quyết định | Lựa chọn lab tham khảo | Lý do cần giải thích |
| --- | --- | --- |
| Cluster | ACK managed, Terway hoặc Flannel | Quyết định backend Service type |
| VPC | Một VPC riêng môi trường lab | Không trùng CIDR on-premises |
| vSwitch | Hai AZ được ALB hỗ trợ | ALB HA và capacity |
| ALB | Internet Standard; lab riêng | User Internet phải truy cập |
| Cách cài controller | New hoặc Existing | Có AlbConfig/IngressClass tạo sẵn không? |
| IngressClass | alb | Gắn đúng AlbConfig |
| Backend Web | ClusterIP trên Terway, NodePort trên Flannel | CNI compatibility |
| Backend API | Service riêng | Path route không tự tạo Pod |
| TLS | Secret hoặc CMS cert | Quyền đọc Secret và renewal |
| Health check | GET readiness 2xx | Không bị redirect/401 |
| Canary | Header QA và weight thấp | Có rollback |
| Monitoring | CloudMonitor + SLS + app traces | Chẩn đoán đủ các hop |

Giải thích tại sao **ALB multi-AZ** không đủ nếu toàn bộ orders-api Pods chỉ nằm trên một node/AZ.

### 12.3. Nhiệm vụ B – Kiểm tra add-on và networking

1. Trên ACK console, xác nhận controller đã cài, version tương thích.
2. Xem ALB instance/AlbConfig/IngressClass hiện có, tránh tạo trùng.
3. Kiểm tra CNI đã chọn lúc tạo cluster là **Terway** hay **Flannel**.
4. Xác nhận hai vSwitch ở AZ khác nhau, route và IP capacity.
5. Xác định ALB public hay private và DNS name.
6. Kiểm tra RAM permissions của controller; không hardcode AccessKey vào Pod.

Các lệnh quan sát:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get ingressclass
kubectl get albconfig -o yaml
kubectl get ingress -A -o wide
~~~

**Kết quả đạt:** Người học biết controller đang quản lý ALB nào, đúng VPC/IngressClass và backend Service phải dùng type gì.

### 12.4. Nhiệm vụ C – HTTP Ingress cho ứng dụng mẫu

1. Tạo namespace lab và Deployment/Service trong mục 5.
2. Sửa **Service type** nếu cluster dùng Flannel.
3. Triển khai Ingress có **host shop.example.com** và **GET /** health check.
4. Chờ Pod **Ready** và ALB server group **Healthy**.
5. Dùng HTTP Host header kiểm tra route trước khi thêm DNS.
6. Ghi status code, response, ALB DNS, Ingress, EndpointSlice, Pod labels và port.

Ma trận kiểm thử:

| Test | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Correct host/path | Host shop.example.com, GET / | Trả 200 từ app demo |
| Wrong host | Host unknown.example.com, GET / | Không match đúng rule; phản hồi tùy default listener |
| Wrong path | GET /missing | ALB có thể forward nếu Prefix /, backend quyết định 404/200 |
| Service selector sai | Đổi selector trong mô phỏng | EndpointSlice trống, backend không healthy |
| Terway/Flannel mismatch | Flannel dùng ClusterIP | Không có backend routing hợp lệ |
| Pod chưa Ready | ReadinessProbe fail | Pod không được phục vụ đúng như dự kiến |

**Lưu ý:** Với Prefix **/**, path **/missing** vẫn được forward tới backend. Vì vậy không tự kết luận mọi 404 là lỗi host/path của ALB; response có thể đến từ ứng dụng.

### 12.5. Nhiệm vụ D – HTTPS và bảo mật

1. Chuẩn bị chứng chỉ test được tin cậy cho domain bạn quản lý (hoặc self-signed **chỉ trong lab**).
2. Tạo HTTPS listener 443 trong AlbConfig và cấu hình certificate qua Secret/CMS.
3. Sửa Ingress cũ để dùng HTTP + HTTPS và **ssl-redirect: true**.
4. Kiểm tra HTTP trả **308** sang HTTPS và HTTPS trả nội dung đúng.
5. Kiểm tra TLS chain, SAN/hostname, renewal, không dùng curl -k.
6. Xác nhận **backend-protocol** đang là HTTP hay HTTPS và vì sao lựa chọn phù hợp.
7. Bật access logs/metric theo quyền được cấp; bảo vệ token/cookie trong log.

Yêu cầu viết giải thích **hai chặng TLS** và tại sao việc có TLS Secret ở Ingress không làm Spring Boot Pod tự lắng nghe HTTPS.

### 12.6. Nhiệm vụ E – Canary orders-api

Giả sử team đã có **orders-v1-svc** và **orders-v2-svc** cùng namespace:

1. Cấu hình production Ingress route **api.example.com/api/orders** tới v1.
2. Tạo canary Ingress v2 theo header **X-Release-Track: qa**.
3. Gửi request có/không header; kiểm tra version marker ở response/log.
4. Tạo **canary-weight: 10** ở Ingress riêng cùng host/path.
5. Thử 100–500 requests trong lab (chỉ khi có quyền và rate hợp lý), thống kê v1/v2.
6. Tăng weight theo kết quả metrics, không bỏ qua error budget.
7. Thử rollback weight về 0 và gỡ canary route.

Kết quả phải mô tả rõ vì sao **header-based routing có độ ưu tiên cao hơn weight**, và vì sao weight 10% không có nghĩa mọi tập 10 requests đều chính xác một request v2.

### 12.7. Nhiệm vụ F – Diễn tập lỗi

| Tình huống | Bằng chứng cần thu | Hành động đề xuất |
| --- | --- | --- |
| HTTPS listener 443 chưa tạo | AlbConfig listeners, Ingress TLS error | Bổ sung listener/certificate đúng |
| Backend Pod trả 401 trên readiness | Pod probe, ALB health, Spring Security | Sửa endpoint/policy cho health probe |
| Flannel Service là ClusterIP | CNI và Service type | Chọn NodePort/LoadBalancer |
| Ingress sai class | IngressClass/AlbConfig/events | Sửa ingressClassName |
| Pod crash liên tục | Pod events/log, liveness/startup | Sửa application startup/probes |
| Không có backend healthy | Server group, EndpointSlice, SG | Kiểm tra network/protocol/ports/probes |
| Deploy v2 tăng 5xx | v1/v2 error rate và canary rules | Hạ weight, rollback và điều tra |
| ALB console sửa nhưng Kubernetes ghi đè | AlbConfig/Ingress source | Chỉnh qua GitOps/Kubernetes |
| Chi phí tăng ngay cả khi không có traffic | ALB instance, EIP, bill | Kiểm tra idle instance fee |

### 12.8. Nhiệm vụ G – Tính chi phí và cleanup có kiểm soát

Tạo một bảng theo dõi: ALB instance hours, LCUs, Internet EIP data transfer, WAF/SLS/cert, node/Pod cost và các resources thử nghiệm. Giải thích sự khác biệt giữa:

- **Share một ALB** cho 3 Ingress: không phát sinh thêm instance fee chỉ vì có thêm Ingress.
- **Tạo 3 ALB**: tăng instance fees, tách biệt blast radius.
- **Intranet ALB**: không có phí Internet data transfer của chính ALB, vẫn có instance/LCU fees.

**Cleanup chỉ khi được phép và chắc chắn là tài nguyên lab của mình:** xóa các manifest workload/Ingress, kiểm tra AlbConfig/ALB ownership, xử lý controller/ALB release theo quy trình. **Không xóa AlbConfig dùng chung của cluster production**; xóa AlbConfig có thể làm release ALB liên quan. Kiểm tra billing sau cleanup.

### Tiêu chí hoàn thành

Bài lab đạt khi có sơ đồ VPC/ALB/Ingress/Service/Pod, lựa chọn CNI/backend type chính xác, YAML có thể giải thích được, kiểm thử HTTP/HTTPS/health thành công hoặc kết quả dự đoán có căn cứ, canary theo header/weight có rollback, checklist bảo mật, log/metrics, bảng lỗi và chi phí.

## 13. Sai lầm phổ biến và bài học rút ra

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Tạo Ingress nhưng không có controller | Không có ALB route | Kiểm tra ACK add-on/IngressClass |
| Nhầm ALB Ingress Controller là proxy nhận traffic | Điều tra sai data plane | Phân biệt control plane/controller và ALB |
| Dùng Flannel Service type ClusterIP | ALB không forward hợp lệ | Dùng NodePort/LoadBalancer theo hướng dẫn |
| AlbConfig dùng hai vSwitch cùng AZ | Không có multi-AZ HA thật | Chọn AZ khác nhau, supported zones |
| Dùng Basic ALB cho ALB Ingress | Controller không hỗ trợ | Standard hoặc WAF-enhanced |
| Cài controller kiểu None rồi không tạo AlbConfig | Ingress không có ALB | Tạo AlbConfig + IngressClass phù hợp |
| IngressClass tham chiếu sai AlbConfig | Rule không đồng bộ | Kiểm tra parameters.name và ingressClassName |
| Chỉnh trực tiếp ALB console | Bị controller ghi đè | Chỉnh AlbConfig/Ingress qua GitOps |
| Chọn Internet ALB cho API nội bộ | Tăng exposure | Intranet ALB và auth/policy |
| Nghĩ HTTPS tự có sau khi bật Ingress TLS | Không có listener/certificate | Thêm HTTPS listener 443 |
| Nghĩ HTTPS client→ALB mã hóa luôn ALB→Pod | Backend còn HTTP | Xem backend-protocol và Pod TLS |
| Dùng readiness path bị Spring Security chặn | ALB Unhealthy/503 | Expose health endpoint an toàn cho probe |
| Nhầm Pod Running = Pod Ready = ALB Healthy | 5xx khi backend chưa sẵn sàng | Kiểm tra ba trạng thái riêng |
| Service port nhầm targetPort | 502/503 | Kiểm tra Service/EndpointSlice/Pod listen |
| Ingress Prefix tự bỏ path prefix | Backend trả 404 | Config rewrite nếu cần |
| Canary không có canary: true | Đè rule production | Đặt annotation bắt buộc |
| Canary header và weight chung một Ingress | Routing sai hoặc conflict | Tách Ingress theo loại rule |
| Không kiểm tra priority | Route bị rule khác bắt trước | Dùng order và test host/path |
| Bật sticky session thay thế session store | Mất session khi Pod đổi | Session external store hoặc stateless auth |
| Không bật connection draining | Request đang chạy bị reset | Kết hợp drain, preStop, grace period |
| Không tách quyền Ingress/AlbConfig | Team khác mở public endpoint | RBAC, admission, review |
| Không gắn log/budget | Khó tìm nguồn 5xx, tăng chi phí | SLS, CloudMonitor, Billing alert |
| Xóa AlbConfig dùng chung để cleanup lab | Có thể release ALB thật | Xác định ownership trước thao tác |

## 14. Câu hỏi tự kiểm tra

**1. Ingress và ALB Ingress Controller khác nhau thế nào?**

Ingress là Kubernetes object khai báo rule. ALB Ingress Controller quan sát rule và đồng bộ tới ALB; ALB data plane mới trực tiếp nhận request.

**2. AlbConfig, IngressClass và Ingress liên kết thế nào?**

AlbConfig cấu hình ALB instance/listeners. IngressClass có **spec.controller = ingress.k8s.alibabacloud/alb** và **parameters.name** trỏ AlbConfig. Ingress dùng **ingressClassName** trỏ IngressClass.

**3. Khi controller tạo ALB mới mặc định có listener nào?**

Thông thường **HTTP 80**. Muốn HTTPS phải thêm listener 443 và certificate.

**4. Tại sao Flannel không dùng ClusterIP làm backend ALB Ingress?**

Theo khả năng ACK ALB Ingress, Flannel chỉ hỗ trợ Service **NodePort** hoặc **LoadBalancer**; Terway có thể dùng ClusterIP khi các điều kiện mạng đáp ứng.

**5. Có thể dùng ALB Basic hiện hữu cho ALB Ingress không?**

Không theo tài liệu ACK hiện hành; dùng ALB **Standard** hoặc **WAF-enhanced** phù hợp.

**6. Vì sao sửa trực tiếp một forward rule trên ALB console có thể mất hiệu lực?**

ALB Ingress Controller reconcile từ AlbConfig/Ingress và có thể ghi đè thao tác ngoài Kubernetes.

**7. Ingress có tự tạo backend Pod hoặc Service không?**

Không. Pod/Deployment và Service phải tồn tại, Service selector/ports hợp lệ.

**8. TLS Secret của Ingress bảo vệ những chặng nào?**

Chủ yếu chặng client→ALB. ALB→Pod dùng backend-protocol HTTP/HTTPS riêng; Pod cần tự hỗ trợ TLS nếu yêu cầu mã hóa toàn tuyến.

**9. ALB health check và Kubernetes readinessProbe có giống nhau không?**

Không. Kubelet quyết định Pod Ready; ALB đánh giá backend server group bằng probe riêng. Cần cấu hình đồng bộ về path/method/port/status.

**10. Khi thấy 503, phải kiểm tra đâu trước?**

ALB server group Healthy count, Service EndpointSlice, Pod readiness, network CNI/SG và health check path.

**11. Canary theo header, cookie và weight có thứ tự nào?**

Theo tài liệu ALB Ingress: **header → cookie → weight**. Header/cookie-based và weight-based nên ở các Ingress riêng trong cấu hình canary kết hợp.

**12. Vì sao canary 10% không nhất thiết cho đúng 10/100 request ở mỗi mẫu nhỏ?**

Traffic split là xác suất/chính sách phân phối, có ảnh hưởng sampling, sticky session và pattern client, không phải bộ đếm theo nhóm cố định.

**13. Có nên dùng CORS hoặc WAF để thay authorization của API đơn hàng không?**

Không. CORS chủ yếu là chính sách browser; WAF lọc threat signals. Quyền xem đơn hàng phải được kiểm tra trong ứng dụng.

**14. Intranet ALB có miễn phí hoàn toàn không?**

Không. Vẫn có ALB instance và LCU fees; chỉ không áp khoản Internet data transfer của ALB theo network type.

**15. Ingress tăng từ 1 lên 5 có chắc ALB instance fee tăng 5 lần không?**

Không nếu tất cả dùng chung ALB; chi phí phụ thuộc số ALB instances, LCU consumption, transfer và add-ons.

**16. Để đạt HA, dùng ALB hai AZ đã đủ chưa?**

Chưa. Pod/node cần phân tán đa AZ, đủ capacity, health checks, dữ liệu phụ thuộc và rollback/DR plan phù hợp.

## 15. Thuật ngữ

| Thuật ngữ | Diễn giải |
| --- | --- |
| **ACK** | Container Service for Kubernetes của Alibaba Cloud |
| **ALB** | Application Load Balancer, load balancer Layer 7 |
| **Ingress** | Kubernetes resource khai báo HTTP(S) routing |
| **Ingress Controller** | Thành phần reconcile Ingress sang data plane |
| **AlbConfig** | Alibaba Cloud custom resource quản lý ALB instance/listeners |
| **IngressClass** | Xác định controller và AlbConfig cho Ingress |
| **CRD** | Custom Resource Definition mở rộng Kubernetes API |
| **Listener** | Cổng/protocol ALB nhận request |
| **Forwarding rule** | Quy tắc host/path/condition chuyển request |
| **Server group** | Nhóm backend mà ALB kiểm tra sức khỏe và forward |
| **Service** | Địa chỉ/port logic chọn Pods trong Kubernetes |
| **EndpointSlice** | Danh sách endpoint Pod phục vụ một Service |
| **Terway** | CNI Alibaba Cloud hỗ trợ Pod networking dựa trên ENI |
| **Flannel** | CNI phổ biến dùng VPC route trong ACK |
| **NodePort** | Service xuất cổng trên Kubernetes nodes |
| **ClusterIP** | Service chỉ có IP logic trong cluster |
| **Ingress TLS Secret** | Secret chứa chứng chỉ/key TLS cho Ingress |
| **Certificate Management Service** | Dịch vụ quản lý chứng chỉ của Alibaba Cloud |
| **Backend protocol** | Protocol ALB dùng để kết nối backend |
| **Readiness/Liveness/Startup** | Kubernetes probes cho trạng thái Pod |
| **ALB health check** | Probe của server group trên ALB |
| **Canary** | Phân phối một phần request tới phiên bản mới |
| **Sticky session** | Giữ client tương đối ổn định trên backend |
| **Connection draining** | Hoàn tất các kết nối còn hoạt động trước khi bỏ backend |
| **Slow start** | Tăng lưu lượng đến backend mới theo thời gian |
| **SLS** | Simple Log Service cho access logs và phân tích |
| **CloudMonitor** | Dịch vụ metric và cảnh báo trên Alibaba Cloud |
| **LCU** | Load Balancer Capacity Unit, đơn vị tính phí theo tải ALB |
| **WAF** | Web Application Firewall |
| **CNAME** | DNS record trỏ tên miền đến tên DNS khác |
| **GitOps** | Quản trị cấu hình triển khai theo source-controlled manifests |

## Tài liệu tham khảo chính thức

Các tài liệu dưới đây được đối chiếu theo nội dung **Alibaba Cloud năm 2026**. Hành vi controller, annotations, giới hạn listeners/certificates và chính sách giá có thể thay đổi theo loại cluster, Region và phiên bản add-on; cần xác minh lại tại thời điểm triển khai.

1. [ACK – Expose services with ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-and-use-alb-ingress-to-expose-services-to-the-public).
2. [ACK – Install, upgrade and uninstall the ALB Ingress controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-the-alb-ingress-controller-1).
3. [ACK – Configure ALB instances with AlbConfig](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-albconfigs-to-configure-alb-instances).
4. [ACK – ALB Ingress Configuration Dictionary](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary).
5. [ACK – Configure HTTPS certificates for ALB Ingress](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-an-alb-ingress-to-configure-certificates-for-an-https-listener).
6. [ACK – Canary releases with ALB Ingresses](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-alb-ingresses-to-perform-canary-releases-1).
7. [ACK – Terway vs Flannel CNI](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel).
8. [ACK – ALB Ingress Controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/alb-ingress-controller).
9. [ACK – View ALB Ingress log dashboard](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/view-the-log-dashboard-of-alb-ingresses).
10. [ALB – Billing rules and load balancer capacity units](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules).
11. [ALB – Access logs and SLS integration](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).
12. [ALB – Internet vs Intranet network type](https://www.alibabacloud.com/help/en/slb/application-load-balancer/change-the-network-type-of-an-alb-instance).
13. [Kubernetes – Ingress concepts](https://kubernetes.io/docs/concepts/services-networking/ingress/).
14. [Spring Boot – Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

**Ghi nhớ:** **Ingress khai báo đường đi, Controller đồng bộ cấu hình, ALB nhận và chuyển traffic.** Cần liên kết đúng **AlbConfig → IngressClass → Ingress → Service → Pods**, chọn backend Service theo **Terway/Flannel**, cấu hình rõ **HTTPS và health checks ở hai tầng**, quản lý thay đổi qua Kubernetes/GitOps, rồi theo dõi **ALB health, application errors, canary rollout và LCU costs** xuyên suốt vòng đời.
