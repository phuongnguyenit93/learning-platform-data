# Thiết kế một dịch vụ nhiều bản sao với định danh truy cập ổn định

Trong Kubernetes, Pod là đơn vị chạy workload nhưng vòng đời của Pod có tính tạm thời. Khi Deployment scale, rollout hoặc thay thế Pod lỗi, Pod mới có thể có tên và IP khác. Client không nên phải cập nhật địa chỉ mỗi lần một Pod được tạo lại.

Service giải quyết vấn đề truy cập bằng một định danh ổn định. Với Service loại `ClusterIP`, client dùng một DNS name và một virtual IP ổn định trong thời gian Service object tồn tại. Kubernetes cập nhật EndpointSlice để Service chuyển traffic tới các Pod phù hợp và đang sẵn sàng. Deployment quản lý số replica; Service cung cấp điểm truy cập chung cho các replica đó.

Bài thực hành này xây dựng một HTTP service có ba replica. Mỗi replica trả về tên Pod đang xử lý request để người học quan sát backend. Sau đó, scale và xóa một Pod để xác nhận địa chỉ Pod thay đổi trong khi định danh Service vẫn giữ nguyên.

## 1. Mục tiêu và kiến thức cần dùng

Sau bài thực hành, người học có thể:

- Giải thích vì sao Pod IP không phù hợp làm địa chỉ truy cập lâu dài cho client.
- Thiết kế Deployment để duy trì số replica mong muốn.
- Thiết kế Service selector khớp với label của Pod template.
- Giải thích quan hệ giữa Service, ClusterIP, DNS và EndpointSlice.
- Kiểm chứng Service tiếp tục truy cập được khi Pod bị thay thế hoặc số replica thay đổi.
- Phân biệt Service ClusterIP, headless Service và định danh Pod ổn định của StatefulSet.
- Xác định cách công bố dịch vụ ra ngoài cluster bằng LoadBalancer hoặc Gateway/Ingress.

### Sơ đồ kiến trúc

~~~mermaid
flowchart TB
    C[Client Pod] --> DNS[Cluster DNS: web]
    DNS --> VIP[Service ClusterIP]
    VIP --> DP[Service dataplane]
    ES[EndpointSlice] --> DP
    DP --> P1[Pod web replica 1]
    DP --> P2[Pod web replica 2]
    DP --> P3[Pod web replica 3]
    D[Deployment controller] --> RS[ReplicaSet controller]
    RS --> P1
    RS --> P2
    RS --> P3
~~~

Client chỉ cần biết tên Service `web`. EndpointSlice chứa địa chỉ các Pod phù hợp với selector và trạng thái endpoint. Service dataplane trên node chuyển kết nối tới một endpoint có thể nhận traffic.

## 2. Phân biệt định danh Pod và định danh Service

| Thành phần | Định danh | Vòng đời |
| --- | --- | --- |
| Pod | Tên Pod và Pod IP | Pod do Deployment tạo có thể bị thay thế; Pod mới thường có tên và IP mới |
| Deployment | Tên object và selector | Object quản lý trạng thái mong muốn, ví dụ số replica |
| Service ClusterIP | Tên Service, DNS và ClusterIP | Ổn định khi Service object còn tồn tại; endpoint phía sau có thể thay đổi |
| EndpointSlice | Tập địa chỉ endpoint và điều kiện endpoint | Được cập nhật khi Pod phù hợp được thêm, xóa hoặc thay đổi readiness |
| Headless Service | Tên DNS của Service, không có virtual IP | DNS trả về địa chỉ endpoint thay vì một ClusterIP |
| StatefulSet Pod | Tên ordinal và DNS gắn với headless Service | Định danh Pod có thể ổn định qua lần tạo lại, dù Pod IP có thể đổi |

ClusterIP không phải IP của một Pod cụ thể. Nó là virtual IP được Service dataplane xử lý. DNS name thường có dạng:

- Trong cùng namespace: `web`
- Từ namespace khác: `web.stable-access-lab`
- Fully qualified domain name theo cluster domain mặc định: `web.stable-access-lab.svc.cluster.local`

Cluster domain có thể được cấu hình khác `cluster.local`. DNS name và ClusterIP giữ ổn định khi Service object tồn tại. Nếu xóa Service rồi tạo lại, ClusterIP có thể được cấp lại khác; không dùng IP này làm địa chỉ cố định ngoài vòng đời object.

## 3. Chuẩn bị môi trường thực hành

Cần có:

- Một Kubernetes cluster đang hoạt động.
- `kubectl` đã cấu hình context đúng cluster.
- Quyền tạo Namespace, Deployment, Service, Pod và đọc EndpointSlice.
- Ít nhất một node có tài nguyên để chạy ba replica; nhiều node giúp quan sát phân bố tốt hơn.

Kiểm tra context và node:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl version
~~~

Tạo thư mục làm bài và lưu manifest tiếp theo thành `stable-web.yaml`. Các image trong bài dùng tag cụ thể để tái lập lab; trong môi trường production nên pin image bằng digest và dùng registry đã được phê duyệt.

## 4. Tạo ứng dụng HTTP trả về tên Pod

Ứng dụng dùng BusyBox `httpd`. Kubernetes Downward API đưa tên Pod vào biến `POD_NAME`; khi container khởi động, lệnh shell ghi tên đó vào trang mặc định. Mỗi replica vì vậy trả về một giá trị riêng.

Manifest hoàn chỉnh:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: stable-access-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: stable-web
  namespace: stable-access-lab
spec:
  replicas: 3
  minReadySeconds: 3
  selector:
    matchLabels:
      app: stable-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: stable-web
    spec:
      terminationGracePeriodSeconds: 10
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: stable-web
      containers:
        - name: web
          image: busybox:1.36.1
          command:
            - /bin/sh
            - -c
          args:
            - |
              mkdir -p /www
              printf 'pod=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 200m
              memory: 64Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: stable-access-lab
spec:
  type: ClusterIP
  selector:
    app: stable-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Một số điểm cần chú ý:

- Deployment selector và Pod template label đều dùng `app: stable-web`.
- Service selector dùng cùng label đó để tìm Pod backend.
- Service nhận traffic ở cổng 80 và chuyển tới cổng có tên `http` của container, tức 8080.
- Readiness probe quyết định Pod có đủ điều kiện nhận traffic hay chưa.
- Startup probe cho ứng dụng thời gian khởi động trước khi liveness probe bắt đầu kiểm tra.
- Topology spread constraint khuyến khích phân bố replica qua các node; `ScheduleAnyway` cho phép tiếp tục scheduling nếu không thể đạt phân bố lý tưởng.
- `maxUnavailable: 0` yêu cầu Deployment giữ số Pod available trong rollout nếu cluster có đủ capacity cho Pod surge.

Áp dụng manifest:

~~~bash
kubectl apply -f stable-web.yaml
kubectl rollout status deployment/stable-web -n stable-access-lab --timeout=120s
~~~

Kiểm tra Deployment, Pod và Service:

~~~bash
kubectl get deployment stable-web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get service web -n stable-access-lab -o wide
~~~

Kết quả mong đợi: Deployment có ba replica desired/ready/available; ba Pod có trạng thái Ready; Service có một ClusterIP và cổng 80.

## 5. Tạo client trong cluster và gọi bằng tên Service

Tạo một Pod client có curl:

~~~bash
kubectl run curl-client \
  -n stable-access-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sleep 3600
~~~

Chờ client Ready:

~~~bash
kubectl wait --for=condition=Ready pod/curl-client \
  -n stable-access-lab --timeout=90s
~~~

Gọi Service bằng tên ngắn:

~~~bash
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

Kết quả có dạng `pod=stable-web-...`. Client không cần biết Pod IP hoặc tên Pod. DNS phân giải `web` thành địa chỉ Service trong namespace hiện tại, sau đó Service dataplane chuyển kết nối tới backend.

Có thể gọi nhiều lần để quan sát các backend:

~~~bash
kubectl exec -n stable-access-lab curl-client -- sh -c '
i=0
while [ "$i" -lt 12 ]; do
  curl -sS -H "Connection: close" http://web
  i=$((i + 1))
done'
~~~

Nếu các lần gọi trả về nhiều tên Pod khác nhau, có thể thấy traffic đi qua nhiều replica. Tuy nhiên, không bảo đảm mỗi replica sẽ được chọn đúng số lần bằng nhau. Service routing thường phân phối theo kết nối/flow tùy dataplane; số request, connection reuse, topology và trạng thái endpoint có thể làm phân bố không đều. Không dùng số lần xuất hiện trong một vòng curl ngắn để kết luận thuật toán cân bằng tải bị lỗi.

## 6. Quan sát ClusterIP và EndpointSlice

Lưu lại ClusterIP của Service:

~~~bash
kubectl get service web -n stable-access-lab \
  -o jsonpath='{.spec.clusterIP}{"\n"}'
~~~

Xem EndpointSlice do Kubernetes tạo cho Service:

~~~bash
kubectl get endpointslices \
  -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide

kubectl get endpointslices \
  -n stable-access-lab \
  -l kubernetes.io/service-name=web -o yaml
~~~

Đối chiếu ba lớp:

1. Pod list cho biết tên, IP và node của từng replica.
2. Service cho biết ClusterIP, selector và port mapping.
3. EndpointSlice cho biết các địa chỉ backend cùng điều kiện endpoint.

EndpointSlice thường có condition `ready` để thể hiện endpoint có sẵn sàng nhận traffic hay không. Endpoint chưa Ready có thể vẫn xuất hiện trong object với condition tương ứng; không chỉ đếm số dòng địa chỉ mà cần xem condition. Readiness probe thất bại sẽ làm Pod không được coi là backend Ready cho Service thông thường.

## 7. Kiểm chứng định danh Service khi Pod bị thay thế

Trước khi tạo lỗi, ghi lại:

~~~bash
kubectl get service web -n stable-access-lab -o wide
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
~~~

Chọn một Pod và xóa Pod đó:

~~~bash
kubectl delete pod <pod-name> -n stable-access-lab
~~~

Deployment controller nhận thấy số replica thấp hơn trạng thái mong muốn và tạo Pod thay thế. Theo dõi quá trình:

~~~bash
kubectl get pods -n stable-access-lab -l app=stable-web -o wide --watch
~~~

Sau khi Pod thay thế Ready, kiểm tra lại:

~~~bash
kubectl rollout status deployment/stable-web -n stable-access-lab --timeout=120s
kubectl get service web -n stable-access-lab -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

Kết quả cần xác nhận:

- Pod cũ biến mất và Pod mới có tên/IP khác.
- Deployment trở lại ba replica Ready.
- EndpointSlice được cập nhật để phản ánh các backend hiện tại.
- ClusterIP và DNS name của Service không đổi vì Service object vẫn tồn tại.
- Client vẫn gọi `http://web` mà không cần sửa cấu hình.

Đây là mục tiêu cốt lõi của Service: giữ định danh truy cập ổn định trong khi tập backend thay đổi.

## 8. Scale số replica mà không đổi client

Tăng Deployment từ ba lên năm replica:

~~~bash
kubectl scale deployment/stable-web \
  --replicas=5 -n stable-access-lab

kubectl rollout status deployment/stable-web \
  -n stable-access-lab --timeout=120s
~~~

Kiểm tra:

~~~bash
kubectl get deployment stable-web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o wide
kubectl exec -n stable-access-lab curl-client -- curl -sS http://web
~~~

Service selector không đổi, ClusterIP không đổi và client vẫn dùng tên `web`. EndpointSlice được cập nhật để thêm backend Ready. Scale xuống hai replica:

~~~bash
kubectl scale deployment/stable-web \
  --replicas=2 -n stable-access-lab

kubectl rollout status deployment/stable-web \
  -n stable-access-lab --timeout=120s
~~~

Sau khi scale, xác nhận EndpointSlice chỉ còn các backend phù hợp và Ready. Khi replica giảm, Pod bị kết thúc theo chính sách của Deployment; ứng dụng nên xử lý SIGTERM và đóng request đang chạy trong thời gian grace period.

## 9. Kiểm tra selector và readiness ảnh hưởng tới endpoint

Service không tự tìm Pod theo tên Deployment. Nó tìm Pod bằng label selector. Nếu label của Pod template không khớp Service selector, Service sẽ không có backend.

Kiểm tra selector:

~~~bash
kubectl describe service web -n stable-access-lab
kubectl get pods -n stable-access-lab --show-labels
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web
~~~

Nếu selector sai, có thể thấy:

- Pod vẫn Running và Ready.
- Service vẫn có ClusterIP.
- EndpointSlice không có endpoint Ready phù hợp.
- Client gọi Service timeout hoặc không kết nối được backend.

Readiness là điều kiện độc lập với việc container có process đang chạy. Nếu readiness probe thất bại, Pod có thể vẫn Running nhưng endpoint không được đưa vào tập backend Ready. Đây là hành vi mong muốn khi ứng dụng chưa thể nhận traffic.

Trong môi trường lab, có thể tạo một bản sao manifest với readiness path sai để quan sát endpoint chuyển NotReady, sau đó khôi phục path `/`. Không sửa manifest gốc trước khi đã lưu bản sao và không thử trên namespace production.

## 10. Phân biệt ClusterIP, headless Service và StatefulSet

Không phải workload nào cũng cần cùng một kiểu định danh.

### ClusterIP cho truy cập service chung

ClusterIP phù hợp khi client chỉ cần gọi một địa chỉ chung và không cần chọn Pod cụ thể. Service chọn các Pod theo selector; dataplane phân phối kết nối tới endpoint phù hợp.

Ví dụ: frontend gọi `http://web` và không cần biết request được xử lý bởi replica nào.

### Headless Service cho discovery từng endpoint

Headless Service đặt `clusterIP: None`. Nó không cấp virtual IP để dataplane cân bằng kết nối. DNS trả về địa chỉ của các endpoint phù hợp, thường dùng khi client cần biết từng instance.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
  namespace: stable-access-lab
spec:
  clusterIP: None
  selector:
    app: stable-web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Client dùng DNS của headless Service và tự xử lý danh sách địa chỉ, health, retry và cân bằng tải. Vì DNS có thể trả nhiều địa chỉ, client cần hỗ trợ nhiều endpoint và xử lý địa chỉ thay đổi.

### StatefulSet cho định danh từng Pod

StatefulSet thường kết hợp `serviceName` với headless Service để tạo DNS ổn định cho từng ordinal Pod. Ví dụ một Pod có thể được truy cập bằng tên dạng:

`database-0.database-headless.data.svc.cluster.local`

Khi Pod `database-0` được tạo lại, tên ordinal có thể giữ nguyên trong khi Pod IP thay đổi. Điều này hữu ích cho database cluster hoặc hệ thống cần membership theo từng instance. StatefulSet không tự cung cấp replication, quorum, backup hay consistency; ứng dụng stateful vẫn phải triển khai các cơ chế đó.

| Nhu cầu | Mô hình phù hợp |
| --- | --- |
| Một địa chỉ chung cho nhiều replica stateless | Deployment + ClusterIP Service |
| Client cần discovery từng endpoint và tự cân bằng | Headless Service |
| Mỗi instance cần ordinal và network identity ổn định | StatefulSet + headless Service |
| Cần công bố HTTP/HTTPS ra ngoài cluster | Gateway API hoặc Ingress controller, thường trỏ tới Service |
| Cần địa chỉ external do hạ tầng cấp | Service type LoadBalancer nếu môi trường hỗ trợ |

## 11. Công bố dịch vụ ra ngoài cluster

ClusterIP chỉ truy cập được từ bên trong cluster theo network configuration thông thường. Nếu client ở bên ngoài cần truy cập, phải thiết kế thêm entry point.

- **LoadBalancer Service:** yêu cầu cloud provider hoặc load balancer implementation cấp external address. External IP/hostname phụ thuộc provider và vòng đời Service.
- **Ingress:** định tuyến HTTP/HTTPS theo host/path qua Ingress controller. Resource Ingress một mình không tạo dataplane; controller phải được cài đặt và vận hành.
- **Gateway API:** mô hình gateway/route mới hơn, cần Gateway controller hỗ trợ.
- **NodePort:** mở một port trên các node. Client phải có địa chỉ node và cách truy cập phù hợp; NodePort không tự cung cấp DNS ổn định hay health-aware external load balancing.

Nếu cần tên miền ổn định, thường tạo DNS record trỏ tới external load balancer hoặc gateway endpoint. Khi địa chỉ external thay đổi, cần cơ chế cập nhật DNS hoặc endpoint abstraction do provider cung cấp. Không công bố trực tiếp Pod IP ra client bên ngoài.

## 12. Session, cân bằng tải và kết nối dài

Service tạo điểm truy cập chung nhưng không bảo đảm mỗi request được chia đều. Dataplane thường chọn backend khi tạo kết nối hoặc flow; HTTP keep-alive, gRPC channel hoặc TCP connection dài có thể gửi nhiều request qua cùng backend.

`sessionAffinity: ClientIP` có thể giữ các kết nối từ một client IP về cùng endpoint trong khoảng thời gian cấu hình. Đây không phải kho session bền vững và không bảo đảm giữ trạng thái khi Pod bị thay thế.

Với ứng dụng web, nên lưu session ở nơi dùng chung như database hoặc distributed cache nếu cần chia sẻ giữa replica. Không dựa vào memory cục bộ của một Pod khi Service có thể chuyển kết nối sang Pod khác.

Khi Pod kết thúc, ứng dụng nên xử lý SIGTERM, ngừng nhận request mới và hoàn tất request đang chạy trong `terminationGracePeriodSeconds`. Readiness, EndpointSlice và quá trình termination phối hợp để giảm traffic mới tới Pod đang dừng; kết nối đang mở vẫn cần được ứng dụng và client xử lý đúng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Service có ClusterIP nhưng không truy cập được | Không có endpoint Ready, selector sai hoặc ứng dụng không listen đúng port | `kubectl describe svc`, EndpointSlice, Pod labels và container logs |
| DNS name không phân giải | Sai namespace/name, CoreDNS lỗi hoặc DNS policy/network lỗi | Gọi FQDN, kiểm tra CoreDNS và thử từ Pod client |
| EndpointSlice rỗng | Service selector không khớp Pod labels hoặc không có Pod phù hợp | `kubectl get pods --show-labels`, `kubectl describe svc` |
| Endpoint tồn tại nhưng request timeout | targetPort sai, process không listen, NetworkPolicy hoặc CNI issue | `kubectl describe svc`, logs, probe, NetworkPolicy và kết nối trực tiếp trong cluster |
| Pod Running nhưng không nhận traffic | Readiness probe thất bại hoặc endpoint condition chưa Ready | `kubectl describe pod`, probe events và EndpointSlice conditions |
| Chỉ một Pod thường xuyên nhận request | Connection reuse, flow-based balancing, session affinity hoặc số request mẫu ít | Thử connection mới, xem dataplane và đo ở tải đại diện |
| Pod IP đổi làm client lỗi | Client đang lưu Pod IP thay vì gọi Service DNS | Sửa client dùng Service name và refresh DNS theo thiết kế |
| Service IP đổi sau thao tác | Service object đã bị xóa/tạo lại hoặc ClusterIP được cấu hình lại | Kiểm tra lịch sử deploy và Service UID/ClusterIP |
| Rollout không hoàn tất | Pod mới không Ready, thiếu capacity, quota hoặc image pull lỗi | `kubectl rollout status`, Deployment events, Pod conditions |

Các lệnh kiểm tra hữu ích:

~~~bash
kubectl get svc web -n stable-access-lab -o yaml
kubectl describe svc web -n stable-access-lab
kubectl get pods -n stable-access-lab -l app=stable-web -o wide --show-labels
kubectl get endpointslices -n stable-access-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get events -n stable-access-lab \
  --sort-by=.metadata.creationTimestamp
kubectl logs deployment/stable-web -n stable-access-lab
~~~

## 14. Tiêu chí hoàn thành

Đánh dấu bài thực hành hoàn thành khi có đủ bằng chứng:

- [ ] Deployment duy trì ba replica Ready.
- [ ] Service `web` có ClusterIP và port mapping 80 → 8080.
- [ ] Client trong namespace gọi được `http://web`.
- [ ] Response cho biết tên Pod xử lý request.
- [ ] EndpointSlice thể hiện các backend Ready khớp với replica hiện tại.
- [ ] Sau khi xóa một Pod, Deployment tạo Pod thay thế.
- [ ] Pod IP hoặc Pod name thay đổi nhưng Service ClusterIP và DNS name không đổi.
- [ ] Sau khi scale lên năm và xuống hai replica, client vẫn dùng cùng Service name.
- [ ] Giải thích được khác biệt giữa ClusterIP và headless Service.
- [ ] Nêu được cách cung cấp external access và các thành phần cần thiết.

### Bằng chứng cần ghi vào báo cáo

| Bằng chứng | Trước khi thay Pod | Sau khi thay Pod |
| --- | --- | --- |
| Service ClusterIP | Ghi giá trị | Ghi giá trị và xác nhận không đổi |
| Service DNS | `web.stable-access-lab.svc.cluster.local` | Xác nhận client tiếp tục gọi được |
| Pod names/IPs | Ghi ba Pod ban đầu | Ghi Pod mới và địa chỉ mới |
| EndpointSlice | Ghi các endpoint Ready | Xác nhận endpoint cũ được thay bằng endpoint mới |
| HTTP response | Ghi tên Pod trả về | Xác nhận response vẫn đến từ replica hiện tại |

## 15. Câu hỏi mở rộng

1. Nếu Service selector vô tình chọn cả Pod của một ứng dụng khác, điều gì có thể xảy ra? Thiết kế label như thế nào để tránh selector quá rộng?
2. Nếu readiness probe thất bại ở một replica nhưng hai replica còn lại khỏe, Service nên hành xử ra sao?
3. Vì sao không nên dùng `sessionAffinity: ClientIP` thay cho shared session store?
4. Với StatefulSet ba thành viên cần quorum, vì sao headless Service và stable Pod DNS có thể hữu ích hơn một ClusterIP duy nhất?
5. Khi cần external DNS ổn định, thành phần nào sở hữu external address và thành phần nào cập nhật DNS record?
6. Nếu client giữ connection HTTP/2 dài tới một Pod, scale từ ba lên năm replica có lập tức chuyển các request trên connection đó sang Pod mới không?

Gợi ý trả lời:

1. Service có thể đưa Pod ngoài ý muốn vào backend nếu label khớp. Dùng label riêng, selector hẹp và quy ước label nhất quán.
2. EndpointSlice phản ánh readiness; endpoint không Ready không nên nhận traffic thông thường. Hai replica Ready còn lại tiếp tục phục vụ.
3. ClientIP affinity chỉ định tuyến theo client IP trong thời gian nhất định; nó không lưu session bền vững và không bảo đảm session sống sót khi Pod thay thế.
4. StatefulSet tạo ordinal identity; headless DNS cho phép thành viên tìm từng peer thay vì chỉ truy cập một virtual IP chung.
5. Load balancer hoặc gateway/provider sở hữu endpoint external; DNS automation hoặc người vận hành cập nhật record trỏ tới endpoint đó.
6. Thường không. Connection hiện có có thể tiếp tục gắn với backend đã chọn; replica mới chủ yếu nhận các kết nối/flow mới theo dataplane.

## 16. Dọn dẹp môi trường lab

Sau khi đã lưu bằng chứng, xóa client và namespace:

~~~bash
kubectl delete pod curl-client -n stable-access-lab --ignore-not-found
kubectl delete namespace stable-access-lab
~~~

Xóa Namespace sẽ xóa Deployment, Service, Pod và các object namespaced trong lab. Không chạy lệnh này nếu đã dùng namespace cho tài nguyên khác.

Bài thực hành hoàn tất khi client chỉ cần biết một định danh Service ổn định, còn Kubernetes có thể thay đổi Pod, cập nhật EndpointSlice và điều chỉnh số replica phía sau mà không buộc client phải theo dõi từng Pod IP.
