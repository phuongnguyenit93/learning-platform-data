# Toàn cảnh Recreate, Rolling Update, Blue-Green, Canary và các kỹ thuật bổ trợ

> **Phạm vi bài học:** Tổng quan chiến lược trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Trọng tâm là chọn và vận hành Recreate, Rolling Update, Blue-Green, Canary theo **downtime, tài nguyên, rủi ro**, đồng thời thực hành điều hướng lưu lượng, health check, quan sát bản phát hành, tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## 1. Vì sao cần chiến lược triển khai?

Một phiên bản ứng dụng chạy tốt trong môi trường thử nghiệm vẫn có thể gây lỗi khi phục vụ người dùng thực. Trong lúc nâng cấp, hai phiên bản thường phải cùng hoạt động, kết nối cơ sở dữ liệu chung, đọc cùng hàng đợi sự kiện và nhận lưu lượng từ cùng bộ cân bằng tải. Vì vậy, triển khai không chỉ là thay image ứng dụng: cần quyết định **thứ tự thay instance**, **thời điểm cấp lưu lượng**, **tỷ lệ người dùng chịu ảnh hưởng** và **cách quay về phiên bản ổn định**.

Ví dụ, dịch vụ thanh toán đang có ba Pod phiên bản v1. Nhóm muốn đưa v2 lên production:

- Nếu tắt cả ba Pod v1 trước khi mở v2, việc thay thế đơn giản nhưng dịch vụ có khoảng gián đoạn.
- Nếu thay từng Pod, vẫn còn Pod v1 phục vụ, nhưng v1 và v2 phải cùng tương thích với dữ liệu và các API liên quan.
- Nếu tạo cả cụm v2 song song rồi chuyển điểm đến, có thể kiểm thử trước khi người dùng đi qua v2; đổi lại tốn thêm tài nguyên.
- Nếu chỉ gửi 5% lưu lượng đến v2, có thể quan sát tác động thực tế trên phạm vi nhỏ trước khi mở rộng.

Cần phân biệt ba khái niệm:

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| **Deployment strategy** | Thay thế hoặc bổ sung các phiên bản đang chạy theo cách nào? |
| **Traffic management** | Request mới được gửi đến phiên bản nào, với tỷ lệ và điều kiện gì? |
| **Release management** | Dựa vào tín hiệu nào để tiếp tục, tạm dừng, hoàn tác hoặc tắt chức năng? |

Đưa phiên bản mới vào cluster chưa có nghĩa là đã phát hành cho người dùng. Một bản v2 có thể đang chạy nhưng chưa nhận lưu lượng, hoặc nhận 1% lưu lượng trong giai đoạn Canary.

## 2. So sánh nhanh bốn chiến lược

| Chiến lược | Cách chuyển đổi | Downtime kỳ vọng | Tài nguyên tăng thêm khi triển khai | Phạm vi rủi ro ban đầu | Đường rollback điển hình |
| --- | --- | --- | --- | --- | --- |
| **Recreate** | Dừng bản cũ, sau đó tạo bản mới | **Có thể có**, thường rõ nhất khi chỉ có một điểm phục vụ | Thấp; không cần giữ hai thế hệ Pod song song | Có thể ảnh hưởng toàn bộ người dùng khi mở v2 | Triển khai lại v1; lại có thể gián đoạn |
| **Rolling Update** | Thay Pod theo từng đợt, dựa vào readiness | **Có thể gần bằng 0** khi còn đủ Pod khỏe và hạ tầng cho phép | Vừa phải; phụ thuộc **maxSurge**, số replica và giới hạn cluster | Tăng dần theo số Pod đã thay; request có thể đến cả v1 và v2 | Hoàn tác Deployment để thay các Pod v2 bằng v1 |
| **Blue-Green** | Duy trì hai môi trường, đổi đích lưu lượng từ blue sang green | **Có thể gần bằng 0**, phụ thuộc việc chuyển route, kết nối và drain | Cao; lúc chuyển đổi thường phải duy trì gần hai bộ năng lực | Có thể ảnh hưởng rộng ngay khi chuyển toàn bộ lưu lượng | Chuyển lưu lượng về môi trường cũ còn khỏe |
| **Canary** | Đưa v2 nhận một tỷ lệ lưu lượng nhỏ, rồi tăng dần | **Có thể gần bằng 0** nếu route và năng lực ổn định | Vừa đến cao, tùy số Pod Canary, routing và thời gian cùng tồn tại | Ban đầu giới hạn ở phần lưu lượng được chọn | Đưa trọng số Canary về 0, giữ bản ổn định phục vụ |

**Không có chiến lược nào tự bảo đảm zero downtime.** Trải nghiệm thực tế còn phụ thuộc thời gian khởi động, readiness, kết nối đang xử lý, Service/Ingress/load balancer, tài nguyên còn trống, session, phụ thuộc bên ngoài và tương thích dữ liệu.

**Ước lượng tài nguyên:**

- Recreate: không cần năng lực bản cũ và mới cùng lúc; nhưng trong khoảng chuyển đổi năng lực có thể bằng 0.
- Rolling Update: với 3 replica và **maxSurge: 1**, có thể cần tối đa 4 Pod trong quá trình thay thế; với **maxUnavailable: 0** phải duy trì đủ 3 replica khả dụng theo định nghĩa của Deployment.
- Blue-Green: nếu mỗi màu cần 3 Pod với năng lực tương đương, lúc chuyển có thể chạy đồng thời 6 Pod, chưa tính dữ liệu và các dịch vụ bổ trợ.
- Canary: tỷ lệ **5% lưu lượng không có nghĩa chỉ cần 5% CPU/RAM**. Pod Canary cần đủ tài nguyên tối thiểu, có thể chịu lưu lượng lệch do session và thường cần duy trì các công cụ routing/quan sát.

Các mức này mang tính định hướng, không phải cam kết hiệu năng; nên tính cả autoscaler, quota, vùng sẵn sàng và headroom cho tình huống lỗi.

## 3. Recreate — dừng bản cũ trước khi tạo bản mới

### Cơ chế

Với Kubernetes Deployment có **strategy.type: Recreate**, controller thu hồi các Pod thuộc phiên bản cũ trước khi tạo các Pod phiên bản mới. Trong khoảng không còn backend khỏe, Service có thể không phục vụ được request.

~~~text
Thời gian →
v1: [ Pod A ][ Pod B ][ Pod C ] ---- dừng
v2:                                      khởi động → [ Pod A' ][ Pod B' ][ Pod C' ]
                                            ↑ có thể thiếu backend
~~~

Cấu hình minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
~~~

Đây là manifest minh họa. Trước khi thực hành cần thay image bằng image thực sự có thể kéo về và triển khai endpoint **/readyz** tương ứng.

**Phù hợp khi:** hệ thống chấp nhận cửa sổ bảo trì, môi trường development/staging, dịch vụ xử lý nội bộ có thể tạm ngừng, hoặc hai thế hệ bắt buộc không cùng tồn tại. Cách này đơn giản về thứ tự thay thế, nhưng không giải quyết việc phiên bản mới có thể không khởi động.

**Cần làm:** thông báo maintenance nếu cần, xác định thời gian khởi động tối đa, kiểm tra bản sao lưu dữ liệu và chuẩn bị image/manifest v1. Rollback bằng cách triển khai v1 có thể tạo thêm một đợt gián đoạn. Nếu thay đổi dữ liệu không tương thích với v1, chỉ đổi image sẽ không đủ.

## 4. Rolling Update — thay từng nhóm Pod

### Cơ chế và tham số Kubernetes

Rolling Update là chiến lược mặc định của Kubernetes Deployment. Controller tạo Pod mới theo giới hạn **maxSurge** và thu hồi Pod cũ theo **maxUnavailable**; Deployment dùng trạng thái sẵn sàng và thời gian tối thiểu sẵn sàng để quyết định tiến độ.

~~~text
Thời gian →
Đợt 0:  [v1][v1][v1]
Đợt 1:  [v1][v1][v1][v2 khởi động]
Đợt 2:  [v1][v1][v2][v2 khởi động]   (khi v2 đầu tiên đã sẵn sàng)
Đợt 3:  [v1][v2][v2][v2 khởi động]
Đợt 4:  [v2][v2][v2]
~~~

Ví dụ cấu hình vận hành có kiểm soát:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
~~~

Ý nghĩa:

- **replicas: 3** là số replica mong muốn sau triển khai.
- **maxSurge: 1** cho phép nhiều hơn số replica mong muốn tối đa một Pod trong lúc rolling.
- **maxUnavailable: 0** yêu cầu không giảm số Pod khả dụng xuống dưới số replica mong muốn theo cách tính của Deployment; điều này không bảo đảm mọi request thành công.
- **minReadySeconds: 10** yêu cầu Pod mới duy trì trạng thái Ready một khoảng thời gian trước khi được xem là Available.
- **progressDeadlineSeconds: 300** giúp đánh dấu triển khai không có tiến triển đúng hạn. Kubernetes **không tự động rollback** chỉ vì đã quá hạn; cần hệ thống điều phối hoặc người vận hành quyết định.

Nếu dùng tỷ lệ %, Kubernetes làm tròn **maxSurge lên** và **maxUnavailable xuống**. Ví dụ với 3 replica và mặc định 25%/25%, phần surge cho phép thêm 1 Pod, còn số Pod unavailable cho phép là 0.

**Điểm mạnh:** sử dụng ít tài nguyên bổ sung hơn Blue-Green toàn phần; trải nghiệm người dùng có thể liên tục khi ứng dụng có nhiều replica, readiness chính xác và đủ năng lực dự phòng.

**Rủi ro đặc thù:** v1 và v2 xử lý request đồng thời. Nếu v2 đổi định dạng dữ liệu, giao thức message, response contract hoặc cache theo cách làm hỏng v1, các request có thể lỗi dù Pod đều Ready. Nếu cluster không đủ quota để tạo Pod surge, rollout có thể đứng chờ. Quá trình scale down cũng cần ứng dụng xử lý shutdown và drain kết nối đúng cách.

Các lệnh quan sát hoặc hoàn tác:

~~~bash
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
kubectl -n demo-release rollout history deployment/checkout
kubectl -n demo-release get pods -l app=checkout -w
kubectl -n demo-release describe deployment checkout

# Hoàn tác về revision trước đó nếu lịch sử còn giữ và tương thích dữ liệu:
kubectl -n demo-release rollout undo deployment/checkout
~~~

Rollback Rolling Update cũng là một quá trình thay Pod; cần tiếp tục theo dõi readiness và chỉ số lỗi sau khi lệnh hoàn tất.

## 5. Blue-Green — chuẩn bị môi trường mới rồi đổi đích lưu lượng

### Cơ chế

**Blue** là phiên bản đang phục vụ. **Green** là phiên bản mới được dựng song song, có thể chạy smoke test hoặc synthetic test trước khi nhận lưu lượng thật. Sau khi đánh giá Green, đổi điểm đến tại Service, Ingress, load balancer hoặc công cụ routing phù hợp.

~~~text
                  ┌── Blue (v1, Ready)  ← lưu lượng ban đầu
Client → Router ──┤
                  └── Green (v2, Ready) ← kiểm tra trước
                         |
                         └── chuyển route sau khi đạt điều kiện
Client → Router ─────── Green (v2)
                  Blue (v1) còn giữ để quay lại
~~~

Kubernetes Deployment **không có giá trị strategy.type: BlueGreen** tích hợp sẵn. Cách triển khai phổ biến là hai Deployment độc lập, hai tập Pod mang nhãn khác nhau và một lớp định tuyến.

Ví dụ dưới đây giả định có hai Deployment tên **checkout-blue** và **checkout-green**, với các Pod cùng nhãn **app: checkout** nhưng khác **color**. Service ban đầu trỏ vào Blue:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    color: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: blue
  template:
    metadata:
      labels:
        app: checkout
        color: blue
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: green
  template:
    metadata:
      labels:
        app: checkout
        color: green
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Sau khi kiểm tra Green và xác nhận ba Pod đều Ready, chuyển Service selector từ Blue sang Green (các lệnh patch bên dưới dùng cú pháp shell Bash):

~~~bash
# Quan sát trước khi chuyển:
kubectl -n demo-release get deployment checkout-blue checkout-green
kubectl -n demo-release get pods -l app=checkout,color=green

# Chuyển request mới sang Green:
kubectl -n demo-release patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"green"}}}'

# Quan sát EndpointSlice của Service và đo lưu lượng thực:
kubectl -n demo-release get endpointslices \
  -l kubernetes.io/service-name=checkout

# Nếu cần đảo chiều và Blue vẫn khỏe:
kubectl -n demo-release patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"blue"}}}'
~~~

Việc cập nhật cấu hình Service là một thay đổi trong Kubernetes API, nhưng EndpointSlice, kube-proxy hoặc thành phần điều hướng liên quan cần thời gian đồng bộ. Kết nối đang tồn tại có thể tiếp tục đi qua backend cũ; việc đổi selector **không phải chuyển mạch nguyên tử tức thời đối với mọi kết nối**. Do đó cần quan sát request thực tế, duy trì thời gian drain và không tắt Blue ngay sau khi đổi.

**Điểm mạnh:** có thể xác minh bản mới trước khi chuyển phần lớn request, rollback route nhanh nếu còn môi trường cũ khỏe và dữ liệu vẫn tương thích.

**Chi phí và điểm yếu:** năng lực máy chủ/Pod gần gấp đôi trong giai đoạn chồng lấp; có thể phải nhân đôi cache, job, cron, queue consumer hoặc cấu hình tích hợp. Không được vô tình để hai cụm cùng chạy tác vụ có tác dụng phụ (ví dụ phát email/hạch toán) nếu chưa có cơ chế điều phối và tính idempotent.

Lưu ý: Blue-Green không có nghĩa phải nhân đôi cơ sở dữ liệu. Nếu Blue/Green dùng chung DB, tương thích schema và dữ liệu vẫn là điều kiện bắt buộc cho rollback. Nếu dùng hai DB tách biệt, cần thiết kế đồng bộ dữ liệu, nhất quán và chuyển đổi ghi rõ ràng; không tự giả định chỉ đổi route là an toàn.

## 6. Canary — mở dần phạm vi người dùng tiếp cận phiên bản mới

### Cơ chế

Canary giữ phiên bản ổn định tiếp tục phục vụ đa số người dùng và đưa bản mới vào một phần lưu lượng nhỏ. Nhóm đo hành vi trên production rồi quyết định **tiếp tục**, **giữ nguyên để điều tra** hay **hủy Canary**.

~~~text
Giai đoạn 1:  Stable v1 95%  |  Canary v2  5%
Giai đoạn 2:  Stable v1 80%  |  Canary v2 20%
Giai đoạn 3:  Stable v1 50%  |  Canary v2 50%
Giai đoạn 4:  Stable v1  0%  |  Canary v2 100%
                              ↑ promote khi đạt guardrail
~~~

Một tiến trình giả định là **5% → 20% → 50% → 100%**, mỗi bước có thời gian quan sát phù hợp và điều kiện dừng. Đây là ví dụ, không phải tỷ lệ tối ưu áp dụng cho mọi hệ thống.

Trong Kubernetes, chỉ tạo 1 Pod Canary và 19 Pod Stable sau cùng một Service **không bảo đảm đúng 5% request**. Lưu lượng có thể lệch do sticky session, keep-alive, số kết nối, biến động autoscaling và cách cân bằng tải. Nếu muốn điều khiển trọng số đáng tin cậy, cần routing hỗ trợ weighted backends (Ingress controller phù hợp, service mesh, Gateway API controller hoặc load balancer cloud).

Ví dụ Gateway API **HTTPRoute** phân chia 95/5:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
~~~

Điều kiện tiên quyết: cluster đã có Gateway API CRD, một Gateway controller hỗ trợ **HTTPRoute** và Gateway **public-gateway** phù hợp; hai Service **checkout-stable** và **checkout-canary** đã tồn tại, có endpoint Ready và mỗi Service chọn đúng Pod của phiên bản tương ứng. Tổng trọng số ở đây là 100, nên tương ứng khoảng 95%/5% các request phù hợp rule; đây không phải lời hứa về số request chính xác trên từng cửa sổ quan sát.

**Cần quan sát theo phiên bản**, tránh nhìn metric tổng rồi bỏ sót lỗi của 5% người dùng:

- Tỷ lệ request lỗi (đặc biệt 5xx, timeout) và mức tăng so với Stable.
- Latency p50/p95/p99 cùng phân bố theo endpoint, vùng và nhóm người dùng.
- Request volume đủ lớn để có ý nghĩa, số lần retry và lỗi downstream.
- CPU/RAM, restart, OOMKilled, readiness failures, queue lag và số kết nối DB.
- Chỉ số nghiệp vụ như giao dịch thành công, tỷ lệ thanh toán, đơn hàng bị hủy.

**Ví dụ guardrail minh họa:** tạm dừng tăng traffic khi p95 của Canary cao hơn Stable rõ rệt hoặc error rate vượt ngưỡng SLO đã thống nhất; hủy Canary khi có lỗi dữ liệu, lỗi bảo mật hoặc tỷ lệ giao dịch thành công giảm đáng kể. Ngưỡng phải được thiết kế theo hệ thống, có điều kiện về lượng mẫu và độ dài quan sát; **5 phút không lỗi khi chỉ có vài request không chứng minh bản mới an toàn**.

Canary có thể chọn cohort theo tài khoản, cookie, tenant hoặc khu vực thay vì random từng request. Cần bảo đảm tính nhất quán của session và tránh đưa cùng người dùng liên tục qua lại hai hành vi không tương thích.

**Rollback Canary:** đặt trọng số Canary về 0, xác nhận request mới đã ngừng đến Canary, kiểm tra request đang xử lý và dữ liệu phát sinh, rồi mới scale down hoặc xóa môi trường Canary. Controller như Argo Rollouts hoặc Flagger có thể tự động hóa các bước promotion/abort khi được cài đặt và cấu hình; chúng không phải thành phần mặc định của Kubernetes Deployment.

## 7. Các kỹ thuật bổ trợ quyết định độ an toàn

### 7.1 Readiness, liveness, startup và graceful termination

Ba loại probe có mục đích khác nhau:

| Probe | Đánh giá điều gì? | Hậu quả khi thất bại |
| --- | --- | --- |
| **readinessProbe** | Pod hiện có thể nhận request hữu ích không? | Pod bị loại khỏi các endpoint sẵn sàng của Service; tiến độ rolling bị ảnh hưởng |
| **livenessProbe** | Container có bị kẹt và cần khởi động lại không? | Kubelet có thể restart container |
| **startupProbe** | Ứng dụng đã hoàn tất khởi động lần đầu chưa? | Trong khi startup probe chưa thành công, liveness/readiness chưa được thực hiện; thất bại quá ngưỡng có thể khiến container restart |

Ví dụ một dịch vụ khởi động chậm:

~~~yaml
startupProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 5
  failureThreshold: 24  # cho phép tối đa khoảng 120 giây khởi động
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
~~~

Readiness nên kiểm tra khả năng xử lý request thực tế (ví dụ đã nạp cấu hình và kết nối thiết yếu sẵn sàng), nhưng cần tránh probe gây tải cao. Liveness không nên restart hàng loạt Pod chỉ vì phụ thuộc bên ngoài có sự cố ngắn; điều đó có thể làm lỗi lan rộng.

Khi kết thúc Pod, ứng dụng cần xử lý **SIGTERM**, dừng nhận công việc mới, hoàn tất hoặc bàn giao request đang chạy và thoát trong **terminationGracePeriodSeconds**. Có thể dùng hook **preStop** khi thực sự cần thời gian drain, nhưng không thay thế shutdown đúng cách. Đặc biệt với kết nối dài (WebSocket, gRPC streaming), cần chính sách rút kết nối hoặc chuyển phiên rõ ràng.

### 7.2 Route và network

| Cách định tuyến | Phù hợp | Hạn chế cần cân nhắc |
| --- | --- | --- |
| Kubernetes Service selector | Blue-Green nội bộ đơn giản | Thay tập endpoint theo nhãn, không cung cấp chia trọng số theo request |
| Ingress / Gateway API | HTTP routing, hostname, path và đôi khi weighted backends | Tính năng phụ thuộc controller và loại route đang hỗ trợ |
| Service mesh | Canary theo phiên bản, header, retry, telemetry | Thêm thành phần vận hành và cấu hình phức tạp |
| Cloud load balancer / target group | Chuyển toàn bộ hoặc phân lưu lượng giữa các nhóm backend | Có độ trễ cập nhật, trạng thái health và giá thành theo nhà cung cấp |
| DNS switch | Chuyển đích ở mức hostname | TTL và cache của client làm thời gian hội tụ khó dự đoán; không phù hợp rollback nhanh theo từng request |

Trước khi đổi route, cần kiểm tra endpoint thật sự Ready, SSL/TLS, sticky session, rate limit, firewall, kết nối lâu dài và cache. Không dùng riêng kết quả của lệnh cập nhật route làm bằng chứng rằng traffic đã chuyển thành công.

### 7.3 Quan sát bản phát hành và điều kiện dừng

Một release dashboard hữu ích cần phân tách **stable/canary** hoặc **blue/green**, đồng thời phân tách theo endpoint quan trọng và nhóm người dùng. Bắt buộc đối chiếu *trước/sau* với baseline đủ gần về thời gian, cùng khung tải, đồng thời theo dõi:

1. **Tín hiệu nền tảng:** Desired/Ready/Available replicas, scheduling, image pull, restart, CPU/memory và readiness.
2. **Tín hiệu trải nghiệm:** request rate, error rate, p95/p99 latency, timeout, retry, saturation.
3. **Tín hiệu nghiệp vụ:** thanh toán, tạo đơn, đăng nhập, xử lý message, dữ liệu bất thường.
4. **Tín hiệu rollback:** môi trường cũ vẫn khỏe không, phiên bản cũ còn đọc/ghi được dữ liệu mới không, route về cũ có sẵn không.

Phân loại kết quả quan sát thành **PROMOTE** (đủ điều kiện tăng traffic), **HOLD** (giữ mức hiện tại để điều tra) và **ABORT** (dừng cấp traffic cho bản mới/rollback). Đội vận hành phải thống nhất chủ sở hữu quyết định, ngưỡng, thời gian quan sát và đường can thiệp khi hệ thống giám sát gặp lỗi.

## 8. Tương thích dữ liệu: điều kiện bắt buộc để rollback khả thi

Deployment rollback thường chỉ thay **mã ứng dụng**, không đảo ngược dữ liệu mà v2 đã ghi. Nếu v2 xóa cột, đổi ý nghĩa field hoặc ghi giá trị mà v1 không hiểu, rollback ứng dụng có thể khiến lỗi nghiêm trọng hơn.

Mô hình an toàn phổ biến là **Expand → Migrate → Contract**:

~~~text
Thời điểm A           Thời điểm B                 Thời điểm C
DB + cột mới      →   Backfill / dual-read    →   Gỡ field cũ
v1 vẫn hoạt động      v1 + v2 cùng chạy             sau khi hết phiên bản cũ
~~~

Ví dụ đổi cột **full_name** thành **display_name**:

1. **Expand:** thêm **display_name** dạng tương thích mà không xóa **full_name**; bảo đảm v1 vẫn chạy.
2. **Transition:** phiên bản mới đọc được cả hai trường, ghi dữ liệu theo chiến lược đã kiểm chứng (dual-write có kiểm tra nhất quán hoặc luồng đồng bộ phù hợp), thực hiện backfill có thể chạy lại an toàn.
3. **Observe:** xác nhận v1 và v2 cùng hoạt động, hàng đợi/sự kiện/sao lưu không bị hỏng và khả năng rollback v1 còn tồn tại.
4. **Contract:** chỉ bỏ trường cũ trong một đợt phát hành sau, khi mọi consumer và đường rollback liên quan đã được chuyển.

**Ma trận tương thích tối thiểu:**

| Thành phần | Trong lúc hai phiên bản cùng tồn tại | Khi rollback |
| --- | --- | --- |
| DB schema | v1 và v2 đều đọc/ghi được schema đang dùng | v1 hiểu dữ liệu mới đã ghi hoặc đã có phương án khôi phục dữ liệu |
| API / event | Contract tương thích với producer/consumer của cả hai | Không còn message hoặc giá trị khiến v1 lỗi |
| Cache / session | Khóa, serialization và thời hạn tương thích | v1 đọc được state hiện có hoặc có cách làm mới an toàn |
| Job / queue | Không xử lý trùng gây side effect; có idempotency | Công việc dở dang có thể tiếp tục hoặc chuyển giao |
| Feature flag | Có thể tắt hành vi mới độc lập với thay image | Tắt flag không để lại dữ liệu mà bản cũ không hiểu |

Với migration phá hủy hoặc thay đổi không đảo ngược, phải đánh giá phương án **forward fix**, khôi phục từ bản sao lưu có kiểm soát và tác động mất dữ liệu. Không hứa "rollback một lệnh" khi chưa chứng minh khả năng tương thích.

## 9. Chọn chiến lược theo yêu cầu vận hành

| Tình huống | Lựa chọn ưu tiên để đánh giá | Lý do |
| --- | --- | --- |
| Ứng dụng quản trị nội bộ, chấp nhận bảo trì, ít tài nguyên | **Recreate** | Đơn giản, không cần môi trường song song |
| API stateless có nhiều replica, tương thích giữa hai phiên bản | **Rolling Update** | Chi phí thêm vừa phải, giữ năng lực khi thay Pod |
| Phát hành lớn, cần smoke test trên cụm mới và đường quay lại nhanh | **Blue-Green** | Xác minh Green riêng trước khi cắt route; cần đủ capacity |
| Dịch vụ rủi ro cao, có telemetry và routing theo tỷ lệ | **Canary** | Giới hạn tác động ban đầu và quyết định bằng dữ liệu |
| Dịch vụ cần đổi schema không tương thích | **Chưa thể chọn chỉ dựa vào Deployment** | Xử lý tương thích hoặc kế hoạch migration trước; xác định khả năng rollback |

Có thể kết hợp chiến lược: dùng Rolling Update để tạo phiên bản Canary trong một Deployment riêng, sau đó Gateway phân 5% request; hoặc triển khai Green bằng Rolling Update trong khi Blue vẫn phục vụ, rồi chuyển toàn bộ route. Các tên gọi phản ánh những quyết định khác nhau về **cách tạo Pod** và **cách cấp lưu lượng**.

Nếu hệ thống chỉ có một replica, Rolling Update với **maxSurge: 0, maxUnavailable: 1** sẽ có thời điểm không còn Pod sẵn sàng. Ngược lại **maxSurge: 1, maxUnavailable: 0** có thể duy trì Pod cũ trong khi Pod mới khởi động, nếu đủ tài nguyên và ứng dụng không có ràng buộc xung đột.

## 10. Bài thực hành Kubernetes: triển khai, quan sát, chuyển route, rollback

**Mục tiêu:** tự kiểm chứng sự khác biệt giữa thay Pod và đổi lưu lượng; xác định điều kiện an toàn của rollback.

**Điều kiện trước khi thử:** cluster thử nghiệm có quyền tạo Deployment/Service và công cụ **kubectl**; image v1/v2 của ứng dụng demo có HTTP endpoint **/readyz** và **/healthz**. Các image dùng trong ví dụ là placeholder và cần được thay bằng image thật. Phần Blue-Green dùng hai Deployment có nhãn màu như mục 5. Phần Canary yêu cầu Gateway API controller và các tài nguyên được mô tả ở mục 6. Không chạy các thử nghiệm thay đổi route trên production ngoài quy trình phát hành đã thống nhất.

### Thực hành A — Rolling Update

1. Tạo namespace thí nghiệm, triển khai manifest Rolling Update ở mục 4 với image v1 và Service chọn **app: checkout**, sau đó xác nhận có 3 Pod Ready.
2. Thay image Deployment từ v1 sang v2. Mở hai cửa sổ terminal, một cửa sổ theo dõi Pod, cửa sổ kia theo dõi tiến độ rollout. Đồng thời gửi request liên tục đến endpoint thử nghiệm để ghi nhận lỗi trong lúc thay Pod.
3. Ghi nhận số Pod tối đa, thời gian Pod v2 đạt Ready, thời điểm Pod v1 bị thu hồi và sự thay đổi của p95/error rate.
4. Mô phỏng một image v2 có readiness luôn thất bại trong môi trường thử, quan sát rollout không tiếp tục bình thường khi **maxUnavailable: 0**. Kiểm tra event và trạng thái Deployment, rồi rollback về revision khỏe.

~~~bash
kubectl create namespace demo-release
kubectl -n demo-release get deployments,pods,services
kubectl -n demo-release get pods -l app=checkout -w
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
kubectl -n demo-release describe deployment checkout
kubectl -n demo-release rollout undo deployment/checkout
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
~~~

Kết quả cần xác minh: rollout thay thế Pod theo cấu hình, thiếu readiness ngăn một phần tiến trình phát hành, và rollback cũng cần quan sát lại. **Lệnh tạo namespace ở trên chỉ chạy một lần**; manifest Deployment/Service phải được apply trong namespace trước khi theo dõi.

### Thực hành B — Blue-Green

1. Tạo Blue v1 và Green v2 bằng manifest ở mục 5; xác nhận **checkout-blue** và **checkout-green** cùng Ready.
2. Khi Service vẫn trỏ Blue, gửi request từ trong cluster hoặc qua ingress demo để xác nhận bản v1 là backend chính.
3. Chạy smoke test trực tiếp vào Green qua một Service thử nghiệm riêng hoặc port-forward đến Deployment Green. Không dùng route người dùng thật để smoke test khi chưa chấp nhận rủi ro.
4. Đổi selector của Service **checkout** sang **color: green**; quan sát EndpointSlice, request logs và mã phiên bản trả về. Sau đó chuyển lại Blue để xác nhận rollback route.
5. Đo thời gian từ lúc patch cho đến khi lưu lượng quan sát thực sự tập trung vào Green/Blue; lưu ý kết nối đang mở.

**Câu hỏi kiểm tra:** tại sao giữ Blue thêm một khoảng sau khi chuyển Green? Điều gì xảy ra nếu v2 đã ghi một giá trị mà v1 không đọc được?

### Thực hành C — Canary

1. Chuẩn bị hai Service Stable/Canary có endpoint Ready và HTTPRoute trọng số 95/5 trong một Gateway API controller đã cài.
2. Gửi một lượng request đủ lớn qua hostname của route, phân tích access log hoặc metrics gắn version để quan sát phân bố.
3. Thay trọng số 95/5 thành 80/20, ghi lại error rate và p95 từng phiên bản. Chỉ tiếp tục khi điều kiện quan sát đạt yêu cầu.
4. Trong lab, làm Canary trả một số HTTP 500 có chủ đích; xác nhận dashboard phát hiện lỗi của riêng Canary dù metric tổng vẫn có thể gần bình thường.
5. Đổi route thành Stable 100/Canary 0; xác nhận request mới đến Stable và kiểm tra các tác vụ, dữ liệu mà Canary đã xử lý.

**Câu hỏi kiểm tra:** tỷ lệ 5% request có bảo đảm đúng 5% người dùng không? Vì sao không thể tuyên bố Canary an toàn khi mới nhận vài chục request?

### Nhật ký thí nghiệm đề nghị

| Bước | Phiên bản và % traffic | Ready/Available Pod | Error rate / p95 | Quyết định | Thời gian rollback quan sát |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 100% | Ghi số liệu | Ghi số liệu | Tiếp tục | — |
| Thử bản mới | Rolling hoặc v2 5% | Ghi số liệu | Ghi số liệu | Promote/Hold/Abort | Ghi số liệu |
| Thay đổi traffic | Green 100% hoặc v2 20% | Ghi số liệu | Ghi số liệu | Promote/Hold/Abort | Ghi số liệu |
| Quay lại | v1 100% | Ghi số liệu | Ghi số liệu | Xác nhận ổn định | Ghi số liệu |

Không suy ra thành công chỉ từ trạng thái Pod Ready: phải chứng minh request thực tế và các chỉ số nghiệp vụ đã trở lại bình thường.

## 11. Runbook mẫu khi phát hành thật

**Trước triển khai**

- Xác nhận SLO, ngưỡng lỗi, thời gian quan sát, on-call và người quyết định rollback.
- Kiểm tra image digest, cấu hình, secret, quota, headroom, khả năng scale, baseline metrics và phương án traffic route.
- Xác minh migration an toàn với cả phiên bản đang phục vụ lẫn phiên bản mới; chốt các feature flag có thể tắt.
- Xác nhận lệnh rollback đã được thử trong staging, dữ liệu sao lưu có thể khôi phục khi cần.

**Trong triển khai**

1. Deploy bản mới và đợi readiness, kiểm tra smoke test.
2. Bắt đầu traffic theo chiến lược đã chọn: Rolling theo Pod, chuyển Blue-Green hoặc tăng trọng số Canary.
3. So sánh metric theo version và theo các endpoint quan trọng; xét request volume, lỗi dữ liệu và chỉ số nghiệp vụ.
4. **PROMOTE** khi đạt guardrail; **HOLD** nếu chưa đủ dữ liệu; **ABORT** khi gặp lỗi nghiêm trọng hoặc vượt ngưỡng.
5. Sau khi chuyển toàn bộ traffic, giữ đường quay lại trong khoảng theo dõi đã thống nhất; chỉ giải phóng tài nguyên cũ khi khả năng rollback đã được đánh giá.

**Khi rollback**

- **Recreate:** triển khai lại v1 và chấp nhận khả năng gián đoạn; kiểm tra dữ liệu trước khi quay lại.
- **Rolling Update:** dùng revision cũ hoặc manifest đã kiểm chứng; quan sát quá trình thay Pod và metrics sau khi trở lại v1.
- **Blue-Green:** chuyển route về Blue còn khỏe; kiểm tra cache/session, kết nối và dữ liệu ghi trong thời gian Green phục vụ.
- **Canary:** đưa trọng số của bản mới về 0, xác minh dừng cấp request mới, kiểm tra side effect và luồng dữ liệu trước khi tắt Pod.

**Sau triển khai:** xác nhận SLO ổn định, ghi lại thời gian phát hành, quyết định, cảnh báo, sai lệch giữa dự kiến và thực tế; cập nhật runbook và các bước tối ưu cho lần sau.

## 12. Sai lầm thường gặp

| Sai lầm | Tại sao nguy hiểm? | Cách phòng tránh |
| --- | --- | --- |
| Dựa hoàn toàn vào việc Pod Running/Ready | Ứng dụng có thể vẫn trả lỗi nghiệp vụ hoặc latency cao | Thêm synthetic test, SLI theo version và guardrail |
| Coi Rolling Update là zero downtime tuyệt đối | Có thể thiếu capacity, lỗi termination, session hoặc dependency | Đặt readiness và drain hợp lý, thử khi có tải, dự phòng Pod |
| Chuyển Blue-Green rồi xóa Blue ngay | Mất đường rollback nhanh, kết nối cũ chưa drain | Giữ Blue trong thời hạn quan sát và kiểm tra tương thích dữ liệu |
| Coi 1/20 Pod là chính xác 5% request | Cân bằng theo kết nối/session có thể lệch | Dùng weighted routing và xác minh tỷ lệ bằng telemetry |
| Chỉ so error rate tổng trong Canary | Lỗi 5% request có thể bị trung bình che khuất | Tách metric stable/canary, endpoint, cohort |
| Migration phá vỡ phiên bản cũ trong lúc rollout | Rollback image không cứu được dữ liệu | Expand–Migrate–Contract, kiểm tra khả năng đọc ngược |
| Xem quá hạn rollout là tự động rollback | Kubernetes chỉ báo lỗi tiến độ nếu không có automation | Thiết lập quy trình hoặc controller quyết định rollback |
| Nhân đôi worker cùng xử lý công việc nền | Có thể gửi tiền/email/job hai lần | Cơ chế leader election, idempotency, phân vùng consumer |

## 13. Tự kiểm tra kiến thức

1. Ứng dụng có 3 Pod, **maxSurge: 1**, **maxUnavailable: 0**. Khi rollout có thể thấy tối đa bao nhiêu Pod và vì sao?
2. Vì sao đổi selector của Service từ Blue sang Green không đồng nghĩa mọi kết nối được chuyển ngay trong cùng một thời điểm?
3. Nếu Canary có 5% request và xuất hiện 10 lỗi trên 20 request, vì sao error rate tổng có thể khiến người vận hành đánh giá sai?
4. Khi thay đổi DB schema, cần chứng minh những điều kiện gì để quay lại v1 còn an toàn?
5. Trường hợp nào nên ưu tiên Recreate dù doanh nghiệp vẫn mong muốn giảm downtime?
6. Điều kiện gì khiến liveness probe trở thành nguyên nhân gây sự cố dây chuyền?
7. Nếu cluster không đủ chỗ cho maxSurge, việc đặt maxUnavailable bằng 0 có thể dẫn đến hiện tượng gì?

**Gợi ý đối chiếu:** (1) tối đa 4 Pod theo cấu hình; (2) cần đồng bộ endpoint/route và drain kết nối; (3) chỉ số tổng làm loãng tín hiệu Canary, mẫu quá nhỏ cũng có độ bất định cao; (4) schema, dữ liệu đã ghi, event, cache/session và các consumer tương thích; (5) downtime được chấp nhận hoặc hai thế hệ không được phép cùng tồn tại; (6) probe quá nhạy với phụ thuộc bên ngoài khiến Pod restart hàng loạt; (7) rollout không tiến triển do không tạo được Pod mới và không được giảm số Pod khả dụng.

---

**Thông điệp vận hành:** chọn chiến lược triển khai bằng cách cân bằng mục tiêu availability, chi phí tài nguyên và phạm vi rủi ro. Bất kể chọn Recreate, Rolling Update, Blue-Green hay Canary, khả năng **quan sát phiên bản mới**, **điều khiển lưu lượng** và **rollback an toàn với dữ liệu** mới quyết định mức độ an toàn thực tế của một đợt phát hành.
