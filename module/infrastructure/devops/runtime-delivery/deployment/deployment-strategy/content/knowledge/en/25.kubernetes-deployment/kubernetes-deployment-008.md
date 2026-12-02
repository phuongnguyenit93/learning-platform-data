# Xây dựng Blue-Green bằng workload riêng và cơ chế chọn backend phù hợp

> **Chương: Triển khai Kubernetes.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn xây dựng Blue-Green bằng hai workload độc lập, dùng Service selector hoặc traffic routing để chọn backend, xác minh phiên bản mới trước cutover và giữ khả năng quay lại an toàn.

## 1. Blue-Green là gì?

Blue-Green Deployment duy trì hai nhóm workload có thể phục vụ cùng một ứng dụng:

- **Blue:** phiên bản hiện đang nhận traffic production.
- **Green:** phiên bản mới được triển khai song song, kiểm tra riêng trước khi nhận traffic production.

Khi Green đã đạt điều kiện, hệ thống chuyển traffic từ Blue sang Green. Blue được giữ lại trong một khoảng rollback window để có thể chuyển traffic trở lại nếu phát hiện vấn đề và nếu dữ liệu vẫn tương thích.

Hai nhóm workload có thể dùng chung database, cache, message broker và object storage. Blue-Green không bắt buộc phải nhân đôi toàn bộ hạ tầng hoặc dữ liệu. Tuy nhiên, việc dùng chung dependency khiến compatibility giữa hai phiên bản trở thành yêu cầu quan trọng.

### 1.1. Luồng tổng quát

~~~text
                 Client traffic
                       |
                       v
                Stable entry point
                       |
                 Backend selection
                    /       \
                   /         \
                  v           v
             BLUE pool     GREEN pool
             version 1     version 2
                  |           |
                  +-----+-----+
                        |
                        v
                Shared dependencies
              DB / Cache / Broker / APIs

Initial state: Stable -> BLUE
Preview tests:                 -> GREEN
Cutover:       Stable -----------------> GREEN
Rollback:     Stable <------------------ BLUE
~~~

Điểm cốt lõi là hai pool phải được nhận diện và vận hành độc lập. Khi kiểm tra Green, không để traffic production vô tình đi vào Green trước khi quyết định cutover.

### 1.2. Khi nào Blue-Green phù hợp?

- Cần kiểm tra phiên bản mới trên môi trường production-like trước khi chuyển traffic.
- Muốn chuyển traffic về một pool đã chạy sẵn thay vì phải dựng lại phiên bản cũ khi sự cố xảy ra.
- Ứng dụng stateless hoặc có state bên ngoài với schema tương thích.
- Có đủ capacity và quota để chạy song song hai pool.
- Có cơ chế chọn backend rõ ràng ở Service, Ingress, Gateway, load balancer hoặc service mesh.
- Có thể xác minh readiness, smoke test và business outcome trước/sau cutover.

Blue-Green thường tốn tài nguyên hơn Rolling Update vì phải duy trì hai pool. Đổi lại, việc tách workload giúp kiểm soát candidate rõ hơn và có đường chuyển traffic trở lại nhanh hơn khi điều kiện dữ liệu cho phép.

## 2. Kiến trúc Blue-Green trên Kubernetes

Một cách triển khai phổ biến là tạo hai Deployment riêng:

- orders-api-blue chạy image phiên bản đang phục vụ.
- orders-api-green chạy image phiên bản mới.

Hai Deployment dùng chung nhãn ứng dụng nhưng có nhãn slot riêng. Mỗi Deployment có selector riêng, không chọn Pod của pool còn lại.

Các Service có thể được tổ chức theo hai cách:

1. **Stable Service + Preview Service:** Service production chọn Blue; Service preview chỉ chọn Green. Khi cutover, cập nhật selector của Stable Service sang Green.
2. **Service riêng cho từng pool:** Blue Service và Green Service là hai backend độc lập. Ingress/Gateway/service mesh chọn backend hoặc phân chia trọng số traffic.

Hai cách đều hợp lệ. Chọn cách phù hợp với khả năng routing và nhu cầu cutover của hệ thống.

### 2.1. Nhãn phải tách biệt hai pool

Ví dụ nhãn:

| Nhãn | Blue | Green |
| --- | --- | --- |
| app | orders-api | orders-api |
| slot | blue | green |
| release | 3.1.0 | 3.2.0 |

Deployment selector phải chứa cả app và slot. Service production ban đầu chọn app=orders-api, slot=blue. Service preview chọn app=orders-api, slot=green.

Nếu Service chỉ chọn app=orders-api, nó sẽ chọn cả Pod Blue và Green. Traffic production khi đó có thể tới phiên bản mới trước cutover, làm mất ý nghĩa kiểm soát của Blue-Green.

Deployment selector của Kubernetes là trường bất biến sau khi tạo. Không thiết kế một Deployment rồi sửa selector để biến Blue thành Green. Hãy tạo hai Deployment riêng với selector ổn định.

## 3. Ví dụ manifest: hai Deployment và hai Service

Manifest sau minh họa workload HTTP stateless. Thay image mẫu bằng image digest đã được build, scan và phê duyệt trong release thực tế. Cấu hình probe, resource và replica cần điều chỉnh theo service.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-blue
  namespace: production
  labels:
    app: orders-api
    slot: blue
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
      slot: blue
  template:
    metadata:
      labels:
        app: orders-api
        slot: blue
        release: "3.1.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-green
  namespace: production
  labels:
    app: orders-api
    slot: green
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
      slot: green
  template:
    metadata:
      labels:
        app: orders-api
        slot: green
        release: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
    slot: blue
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api-preview
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
    slot: green
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Trong ví dụ:

- orders-api là stable Service mà client production sử dụng.
- orders-api-preview chỉ định tuyến tới Green để smoke test.
- Cả hai Deployment có ba replica để Green có thể được kiểm tra với capacity gần production.
- Readiness probe quyết định Pod có đủ điều kiện làm endpoint hay không.
- Startup probe bảo vệ ứng dụng khởi động chậm; liveness probe phát hiện process không còn tiến triển.

Tag image trong ví dụ giúp dễ đọc. Production nên pin digest bất biến và ghi image digest vào release record. Không dùng tag mutable như latest làm định danh duy nhất.

### 3.1. Xác minh Service chọn đúng Pod

Sau khi tạo hai Deployment và Service, kiểm tra nhãn Pod:

~~~bash
kubectl get pods -n production -l app=orders-api --show-labels
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api-preview
~~~

EndpointSlice của stable Service phải chỉ chứa endpoint Ready của Blue. Preview Service phải chỉ chứa endpoint Ready của Green. Nếu thấy endpoint thuộc sai slot, dừng trước khi chuyển traffic và kiểm tra selector/label.

## 4. Quy trình triển khai Blue-Green

Một lần triển khai có thể chia thành các giai đoạn sau:

1. Xác nhận Blue đang phục vụ và lưu release identity.
2. Tạo hoặc cập nhật Green Deployment.
3. Chờ Green startup và readiness hoàn tất.
4. Kiểm tra capacity, config, secret và dependency.
5. Chạy smoke test/synthetic test qua Preview Service.
6. Kiểm tra business flow, schema compatibility và side effect.
7. Phê duyệt cutover theo release gate.
8. Chuyển stable backend sang Green.
9. Quan sát sau cutover trong rollback window.
10. Giữ Blue sẵn sàng cho tới khi hết thời gian rollback và xác nhận dữ liệu tương thích.
11. Sau khi release ổn định, thu hồi pool Blue theo chính sách.

### 4.1. Triển khai Green

Áp dụng manifest Green:

~~~bash
kubectl apply -f orders-api-green.yaml
kubectl rollout status deployment/orders-api-green -n production --timeout=10m
kubectl get pods -n production -l app=orders-api,slot=green
~~~

Chỉ tiếp tục khi đủ replica mong muốn, Pod Ready ổn định và không có lỗi restart bất thường. Deployment rollout status chỉ xác nhận tiến trình rollout theo điều kiện Kubernetes; nó không chứng minh nghiệp vụ đã đúng.

### 4.2. Kiểm tra Green qua Preview Service

Preview Service cho phép gọi Green bằng đường nội bộ mà không đổi stable Service.

~~~bash
kubectl run orders-api-smoke -n production --rm -i --restart=Never --image=curlimages/curl -- curl -fsS http://orders-api-preview/readyz
~~~

Lệnh minh họa kiểm tra endpoint từ một Pod tạm trong cùng namespace. Tùy policy cluster, có thể dùng job kiểm thử đã được phê duyệt hoặc một test runner nội bộ. Không expose preview service công khai chỉ để tiện test.

Smoke test nên bao gồm:

- Health endpoint và dependency thiết yếu.
- Một số request đọc có dữ liệu đại diện.
- Luồng nghiệp vụ kiểm thử an toàn.
- Serialization/deserialization của state cũ.
- Tương thích API với client và consumer đang hỗ trợ.
- Quyền truy cập và cấu hình đúng môi trường.

Không dùng synthetic transaction tạo payment thật, gửi thông báo khách hàng thật hoặc tạo side effect không thể thu hồi. Dùng sandbox, test tenant hoặc dữ liệu có thể dọn an toàn.

## 5. Cutover bằng cách đổi Service selector

Với mô hình stable Service chọn một slot, cutover là thay selector từ Blue sang Green:

~~~bash
kubectl patch service orders-api -n production --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"green"}}}'
~~~

Service vẫn giữ cùng tên và ClusterIP. Kubernetes cập nhật EndpointSlice theo selector mới; kube-proxy hoặc dataplane cập nhật đường chuyển tiếp sau đó. Client tiếp tục gọi cùng DNS/service name.

### 5.1. Xác minh sau cutover

~~~bash
kubectl get service orders-api -n production -o yaml
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
kubectl get pods -n production -l app=orders-api,slot=green
~~~

Xác minh endpoint stable Service chỉ trỏ tới Green và readiness vẫn đạt. Sau đó kiểm tra metric theo release version, business outcome, error rate, latency, dependency và data integrity.

### 5.2. Service selector switch không phải một giao dịch toàn mạng

Việc cập nhật selector là thay đổi API object; EndpointSlice controller và dataplane cần thời gian để hội tụ. Không nên mô tả cutover như một thao tác nguyên tử tức thời trên mọi node:

- Một số node có thể cập nhật endpoint trước node khác.
- Connection đã mở có thể tiếp tục tới backend cũ cho tới khi đóng.
- WebSocket/gRPC stream và request dài có thể còn sống trên Blue.
- Load balancer bên ngoài có thể có thời gian propagation riêng.

Hãy đo thời gian hội tụ, đặt timeout/drain policy và theo dõi request theo backend version. Nếu cần chuyển traffic có trọng số hoặc kiểm soát connection draining chi tiết, dùng Ingress/Gateway/service mesh hoặc load balancer phù hợp.

### 5.3. Kiểm tra Service selector không chọn cả hai pool

Sau khi cutover, selector phải có cả nhãn app và slot. Không xóa slot khỏi selector nếu Blue và Green vẫn cùng có nhãn app=orders-api. Nếu bỏ điều kiện slot, Service có thể phân phối request cho cả hai phiên bản.

## 6. Rollback bằng cách chuyển stable Service về Blue

Nếu Green gặp lỗi sau cutover và Blue vẫn tương thích với dữ liệu hiện tại, chuyển selector trở lại:

~~~bash
kubectl patch service orders-api -n production --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"blue"}}}'
~~~

Sau đó xác minh EndpointSlice của stable Service chỉ chứa Blue và kiểm tra request/business outcome.

Rollback bằng Service selector không thay image trong hai Deployment. Nó chỉ thay backend được stable Service chọn. Giữ Green để điều tra nếu cần; không xóa Pod hoặc log trước khi lưu bằng chứng.

### 6.1. Điều kiện rollback về Blue

- Blue còn chạy và đủ capacity để nhận traffic.
- Blue có readiness và dependency access tốt.
- Blue đọc được schema/state mà Green đã ghi.
- Không có side effect mới cần Green tiếp tục hoàn tất.
- Worker/cronjob và event consumer đã được kiểm soát.
- Connection draining và retry policy không tạo giao dịch trùng.

Nếu Green đã ghi schema hoặc enum mà Blue không hiểu, route-back có thể làm outage nặng hơn. Khi đó cần forward-fix, adapter hoặc data repair trước khi chuyển về Blue.

### 6.2. Không dùng rollout undo thay cho cutover rollback

Với mô hình hai Deployment riêng, rollback traffic là đổi selector của stable Service. Lệnh rollout undo trên Deployment Green chỉ thay Pod template của Green; nó không đưa stable Service về Blue. Ngược lại, rollout undo Deployment Blue cũng không phải cách chuyển traffic.

Hãy chọn đúng đối tượng:

- Service selector/route: chọn backend.
- Deployment: chọn artifact và Pod template của một pool.
- Config/Secret: chọn runtime settings/credential reference đã được xác minh.
- Database: xử lý riêng schema và dữ liệu.

## 7. Dùng Gateway API hoặc Ingress để chọn backend

Service selector phù hợp với cutover toàn bộ backend theo một lần cập nhật. Nếu cần điều khiển traffic ở layer gateway, có thể định tuyến tới hai Service riêng và sử dụng weighted backend khi implementation hỗ trợ.

Gateway API HTTPRoute có thể biểu diễn nhiều backend với weight:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - orders.example.com
  rules:
    - backendRefs:
        - name: orders-api-blue
          port: 80
          weight: 90
        - name: orders-api-green
          port: 80
          weight: 10
~~~

Để dùng ví dụ này, cần tạo hai Service riêng:

- orders-api-blue chọn app=orders-api, slot=blue.
- orders-api-green chọn app=orders-api, slot=green.

Gateway implementation phải hỗ trợ weighted backendRefs và cấu hình GatewayClass/route phù hợp. Kiểm tra trạng thái Accepted/Programmed của route và metric thực tế; không giả định mọi controller hỗ trợ đầy đủ cùng tính năng.

### 7.1. Chọn giữa selector switch và weighted routing

| Cơ chế | Phù hợp khi | Đặc điểm |
| --- | --- | --- |
| Stable Service selector | Cần chuyển backend chính từ Blue sang Green | Đơn giản, chuyển gần như toàn bộ request mới sau propagation |
| Gateway/Ingress weighted backend | Cần kiểm tra một phần traffic hoặc gradual cutover | Có thể chia tỷ lệ; phụ thuộc controller |
| Service mesh traffic policy | Cần routing theo header, identity, locality hoặc retry policy | Linh hoạt nhưng thêm control plane và vận hành |
| External load balancer target group | Blue/Green chạy ở nhiều node pool/cluster/environment | Có thể tích hợp health check và traffic switch ở ngoài cluster |
| DNS switch | Chuyển giữa endpoint/environment độc lập | Chịu ảnh hưởng TTL, cache resolver và connection; khó kiểm soát tức thời |

Weighted routing 90/10 rồi tăng dần 25/75 là một hình thức progressive delivery gần với Canary. Blue-Green cơ bản thường chuẩn bị Green đầy đủ rồi cutover; có thể kết hợp hai mô hình nhưng cần gọi rõ mục tiêu và cách đo.

## 8. Tài nguyên và capacity trong Blue-Green

Nếu Blue có ba replica và Green cũng có ba replica, thời gian hai pool cùng tồn tại cần gần gấp đôi tài nguyên workload, chưa tính surge khi triển khai Green và tài nguyên phục vụ test.

Hãy tính:

- CPU/memory requests và limits của cả hai pool.
- Node capacity, quota, pod density và IP address.
- HPA min/max của mỗi Deployment.
- Resource overhead của sidecar, proxy và observability agent.
- Database connection pool tổng của Blue và Green.
- Cache connection, broker connection và downstream rate limit.
- Dung lượng cho job migration, warm cache và synthetic test.

### 8.1. HPA và scale riêng từng pool

Blue và Green là hai Deployment riêng, vì vậy HPA cũng nên quản lý riêng. Không để một HPA chọn Pod bằng selector app=orders-api chung vì nó có thể nhắm cả hai pool.

Ví dụ HPA cho Green:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-green
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api-green
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

HPA chỉ là ví dụ về scale Green độc lập. Nếu metric CPU không phản ánh bottleneck, dùng metric phù hợp hơn và đặt request đúng để utilization có ý nghĩa.

### 8.2. Đừng scale Blue về zero quá sớm

Giữ Blue đủ replica trong rollback window giúp chuyển traffic trở lại nhanh. Scale Blue về zero tiết kiệm tài nguyên nhưng tạo cold start, warm cache, connection establishment và thời gian scale-up khi rollback.

Quyết định giữ bao nhiêu replica cần dựa trên:

- Mức rủi ro của release.
- Thời gian rollback mục tiêu.
- Capacity hiện tại và chi phí.
- Thời gian khởi động/warm-up.
- Tình trạng schema/state compatibility.

## 9. Database và dữ liệu dùng chung giữa Blue và Green

Blue-Green không cô lập database nếu cả hai Deployment cùng kết nối một database. Trong giai đoạn chuyển đổi, cả hai phiên bản có thể cùng đọc/ghi. Schema và semantics phải tương thích.

Ví dụ:

- Blue chỉ hiểu status PAID, PACKING, SHIPPED.
- Green thêm status READY_FOR_PICKUP.
- Green ghi READY_FOR_PICKUP trước cutover.
- Nếu rollback traffic về Blue, code Blue có thể không hiểu state mới.

### 9.1. Expand-migrate-contract

Một quy trình an toàn:

1. **Expand:** thêm field/table/index theo hướng additive, giữ schema cũ.
2. **Deploy compatible version:** Blue và Green đều đọc được dữ liệu trong giai đoạn chuyển đổi.
3. **Migrate:** backfill theo batch, có checkpoint và đối soát.
4. **Switch:** chuyển traffic sau khi health/business gate đạt.
5. **Observe:** giữ rollback window và theo dõi dữ liệu được ghi bởi Green.
6. **Contract:** chỉ xóa schema cũ khi hết thời gian rollback và không còn consumer cũ.

Migration phá hủy không nên gộp vào thời điểm cutover nếu nó khiến Blue không còn khả năng chạy.

### 9.2. Kiểm tra semantics, không chỉ schema

Hai phiên bản có thể đọc cùng cột nhưng hiểu ý nghĩa khác nhau. Kiểm tra:

- Enum và state transition.
- Đơn vị tiền tệ, timezone và precision.
- Quy tắc quyền truy cập.
- Idempotency key và deduplication.
- Thứ tự event và retry semantics.
- Default/null handling.
- Các invariant giữa nhiều bảng hoặc dịch vụ.

## 10. Background worker, queue và CronJob

Blue-Green dễ gây xử lý trùng nếu cả hai pool cùng chạy worker hoặc scheduler.

Ví dụ:

- Blue và Green cùng subscribe một topic nhưng dùng hai consumer group riêng: cả hai có thể xử lý toàn bộ message.
- Hai Deployment cùng chạy scheduler: cùng tạo báo cáo hoặc thanh toán định kỳ.
- Worker Green xử lý message production trong lúc chỉ muốn kiểm tra API.
- Cả hai phiên bản cùng gửi webhook hoặc notification.

### 10.1. Tách traffic API khỏi quyền xử lý job

Trong thời gian Green preview:

- Có thể deploy API container nhưng tắt worker intake.
- Tách worker thành Deployment riêng với replica/feature config rõ.
- Chỉ bật Green consumer sau khi cutover hoặc sau khi có chiến lược ownership.
- Dùng idempotency/deduplication và lease/fencing nếu nhiều worker có thể cạnh tranh.
- Với CronJob, kiểm soát suspend/activation và lịch chạy để tránh hai pool chạy trùng.

Không dùng riêng Service selector để kiểm soát consumer vì consumer thường kết nối broker trực tiếp, không đi qua Service nhận HTTP.

### 10.2. Side effect của smoke test

Test Green trên dữ liệu production có thể tạo đơn, email, payment hoặc message thật. Dùng test tenant, sandbox provider, transaction có thể hủy và idempotency key riêng. Ghi rõ test event để loại khỏi business metric nhưng không loại các lỗi thật phát sinh trong test.

## 11. Session và connection khi chuyển backend

Blue và Green có thể dùng chung session store để người dùng giữ trạng thái logic khi request mới chuyển sang Green. Nhưng TCP socket, WebSocket và gRPC stream hiện tại vẫn thuộc Pod đang sở hữu kết nối.

Trước cutover, cần xem:

- Session schema có tương thích hai chiều không?
- Cookie/token/key signing có tương thích không?
- Connection draining có giới hạn thời gian không?
- Client có reconnect/resume được không?
- Sticky session có giữ client trên Blue sau cutover không?
- WebSocket/gRPC stream có được drain hoặc để tồn tại trong rollback window không?

Nếu cần mọi request mới đi vào Green, kiểm tra affinity, cookie routing hoặc service mesh policy. Một client có thể tiếp tục connection hiện tại tới Blue trong một khoảng thời gian ngay cả khi stable Service đã chuyển.

## 12. Health gate và business gate trước cutover

Không cutover chỉ vì Deployment Green đã Available. Cần kết hợp:

### Kubernetes/technical gate

- Đủ replica Ready.
- Startup/liveness/readiness không có lỗi bất thường.
- Không có crash loop hoặc OOM.
- Capacity đủ cho tải dự kiến.
- Dependency connectivity và latency đạt.
- Service preview chỉ chọn endpoint Green.
- Network policy, TLS và identity đúng.

### Functional/business gate

- Smoke test và synthetic transaction đạt.
- API contract với client/consumer tương thích.
- Business outcome trong giới hạn baseline.
- Không có data integrity violation.
- Không có duplicate side effect.
- Metric theo release/version được phân biệt.
- Telemetry đầy đủ và đủ mẫu.

### Approval gate

- Release digest/config revision đúng.
- Data/schema compatibility đã xác minh.
- Cutover scope và thời điểm được duyệt.
- Rollback target và điều kiện route-back rõ.
- Người chịu trách nhiệm quan sát sau cutover đã được chỉ định.

## 13. Quan sát sau cutover

Sau khi chuyển traffic, theo dõi trong một rollback window được xác định trước. Không xóa Blue ngay khi smoke test thành công.

Metric nên tách theo version/slot:

- Request rate, 4xx/5xx, timeout.
- p50/p95/p99 latency.
- CPU, memory, throttling và restart.
- Database pool, query latency và error.
- Cache hit/miss, eviction và latency.
- Queue lag, retry, DLQ và job completion.
- Checkout/payment/order success hoặc outcome cốt lõi.
- Session restore, forced logout và reconnect.
- Data integrity, duplicate transaction và reconciliation mismatch.

Gắn release ID, image digest, config revision, slot và region vào log/trace/metric theo cách tránh cardinality quá cao và không chứa dữ liệu nhạy cảm.

### 13.1. Continue, pause hay rollback?

| Tình trạng | Hành động |
| --- | --- |
| Green đạt technical và business gate, đủ thời gian quan sát | Tiếp tục phục vụ, lên kế hoạch kết thúc rollback window |
| Metric thiếu mẫu hoặc telemetry trễ | Giữ trạng thái hiện tại, pause promotion/cleanup |
| Regression nhẹ chưa rõ nguyên nhân | Giữ hoặc giảm exposure theo policy, điều tra |
| Hard business/data/security guardrail vi phạm | Dừng mở rộng, chuyển traffic/disable feature theo recovery plan đã xác minh |
| Blue không còn tương thích với state mới | Không route-back mù; roll-forward hoặc repair trước |

## 14. Dọn dẹp Blue sau khi release ổn định

Chỉ scale down hoặc xóa Blue khi:

- Rollback window đã hết.
- Green đạt SLO/business outcome qua thời gian quan sát.
- Không còn connection/request/job đang chạy trên Blue.
- Worker/cron ownership đã chuyển.
- Dữ liệu do Green ghi tương thích với kế hoạch release tiếp theo.
- Có artifact/config release record và phương án phục hồi khác.
- Owner chấp thuận kết thúc khả năng route-back.

Giữ lại image digest, manifest, config revision và logs theo retention. Không nhất thiết phải giữ Pod Blue vô thời hạn; giữ artifact và metadata đủ để tái triển khai khi cần.

## 15. Các lỗi triển khai Blue-Green thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Service selector chỉ lọc app, không lọc slot | Traffic đi vào cả Blue và Green trước cutover | Selector gồm app và slot |
| Dùng một Deployment rồi sửa selector | Selector bất biến hoặc Pod bị chọn sai | Tạo Deployment Blue và Green riêng |
| Green chưa Ready nhưng đã chuyển Service | Request lỗi hoặc không có endpoint | Chờ rollout, readiness và preview test |
| Nghĩ Service selector switch là atomic toàn cluster | Một số request/connection còn đi Blue | Theo dõi propagation và drain |
| Xóa Blue ngay sau cutover | Mất đường rollback nhanh | Giữ Blue trong rollback window |
| Rollback traffic nhưng schema không tương thích | Code cũ lỗi hoặc làm sai dữ liệu | Expand-contract, compatibility test |
| Hai pool cùng chạy consumer/scheduler | Job, payment hoặc notification bị lặp | Tách worker ownership, pause standby và idempotency |
| Chạy synthetic test bằng dữ liệu thật | Tạo side effect production | Test tenant/sandbox và cleanup an toàn |
| Không tính resource double-run | Không đủ CPU/memory/quota để chạy Green | Capacity planning và HPA riêng |
| HPA selector nhắm cả hai pool | Scale sai workload | scaleTargetRef theo Deployment riêng |
| Chỉ xem Pod Ready | Không phát hiện business regression | Business gate và metric theo version |
| DNS cutover nhưng bỏ qua TTL | Client vẫn tới endpoint cũ | Dùng routing layer có kiểm soát hoặc chuẩn bị TTL/connection behavior |

## 16. Bài thực hành: dựng Blue-Green cho orders-api

### Bối cảnh

Một service orders-api đang chạy v3.1.0 trên Kubernetes, ba replica. Service orders-api chọn label app=orders-api. Nhóm muốn triển khai v3.2.0 bằng Blue-Green và giữ đường rollback.

### Nhiệm vụ

1. Tạo Deployment Blue và Green với selector tách slot.
2. Tạo stable Service và preview Service.
3. Chứng minh stable Service ban đầu chỉ chọn Blue.
4. Deploy Green và chờ readiness.
5. Chạy smoke test qua preview Service.
6. Kiểm tra schema/session compatibility và worker side effect.
7. Chuyển stable Service selector sang Green.
8. Quan sát business/technical metric.
9. Thực hành route-back về Blue trong môi trường lab.
10. Xác định điều kiện giữ hoặc dọn Blue.

### Gợi ý lời giải

Gắn label app=orders-api, slot=blue cho Blue và app=orders-api, slot=green cho Green. Deployment selector của mỗi pool phải khớp đúng hai nhãn đó. Stable Service ban đầu chọn slot=blue; preview Service chọn slot=green. Kiểm tra EndpointSlice để chắc chắn hai Service không chọn lẫn Pod.

Deploy Green với capacity đủ, kiểm tra startup/readiness, sau đó gọi preview service bằng smoke test nội bộ. Xác minh version, config, secret reference, dependency và business flow. Tắt worker/scheduler Green trong giai đoạn preview hoặc bảo đảm chúng không tiêu thụ cùng công việc production.

Sau khi release gate đạt và được phê duyệt, patch selector của stable Service sang slot=green. Xác minh EndpointSlice, request version và business outcome. Trong lab, patch ngược về blue để thực hành rollback traffic. Trước khi route-back trong production, xác minh Blue đọc được dữ liệu Green đã ghi và không có side effect cần xử lý tiếp.

## 17. Checklist triển khai Blue-Green

### Workload và routing

- [ ] Blue và Green là hai Deployment riêng.
- [ ] Deployment selector có nhãn app và slot riêng, không sửa selector sau khi tạo.
- [ ] Stable Service chỉ chọn pool đang active.
- [ ] Preview Service chỉ chọn Green.
- [ ] EndpointSlice được kiểm tra trước và sau cutover.
- [ ] Gateway/Ingress implementation hỗ trợ đúng kiểu routing đã chọn.
- [ ] Có cách xử lý connection cũ, sticky session và drain.

### Green validation

- [ ] Image digest và config revision đúng release.
- [ ] Green đủ replica, Ready ổn định và capacity đủ.
- [ ] Smoke/synthetic test chạy qua preview backend.
- [ ] Dependency, TLS, identity và network policy đạt.
- [ ] Session/schema/API compatibility đã kiểm tra.
- [ ] Worker/CronJob không chạy trùng.
- [ ] Test không tạo side effect production ngoài dự kiến.

### Cutover và rollback

- [ ] Có approval và release gate.
- [ ] Có thời gian quan sát sau cutover.
- [ ] Metric technical/business được tách theo version/slot.
- [ ] Blue được giữ trong rollback window.
- [ ] Route-back đã được kiểm tra với dữ liệu hiện tại.
- [ ] Không nhầm Service selector rollback với Deployment rollout undo.
- [ ] Chỉ dọn Blue sau khi hết rollback window và được xác nhận.

### Capacity và dữ liệu

- [ ] Đã tính tài nguyên chạy đồng thời hai pool.
- [ ] HPA và quota được cấu hình riêng.
- [ ] Database connection pool tổng không vượt capacity.
- [ ] Migration theo expand-migrate-contract.
- [ ] Có idempotency/reconciliation cho side effect.
- [ ] Có kế hoạch cho event, queue, cache, session và object state.

## Ghi nhớ

Blue-Green trên Kubernetes cần hai workload riêng và một cơ chế chọn backend rõ ràng. Dùng label slot để tách Pod, Deployment selector ổn định, stable Service trỏ tới Blue và preview Service trỏ tới Green. Chỉ chuyển stable Service selector hoặc Gateway route sau khi Green đạt readiness, smoke test, compatibility và business gate.

Service selector switch không phải một giao dịch nguyên tử trên mọi node; EndpointSlice và dataplane cần thời gian hội tụ, còn connection cũ có thể tiếp tục tới Blue. Giữ Blue trong rollback window, nhưng chỉ route-back khi schema, session và side effect vẫn tương thích. Tính tài nguyên cho hai pool, kiểm soát worker/CronJob để tránh xử lý trùng và chỉ dọn Blue sau khi xác nhận release ổn định.
