# Kiểm chứng phiên bản mới trước khi mở lại truy cập

> **Phạm vi bài học:** Triển khai Recreate trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn chuẩn bị cửa sổ gián đoạn, dừng phiên bản cũ, triển khai phiên bản mới, kiểm tra sức khỏe và nghiệp vụ trong khi người dùng vẫn được giữ ở trang bảo trì, sau đó mới mở lại truy cập. Nội dung thực hành trên Kubernetes và có thể áp dụng tương tự với VM, container service hoặc cloud load balancer.

## 1. Recreate giải quyết điều gì?

Recreate là chiến lược thay phiên bản theo thứ tự **dừng bản cũ trước, sau đó mới tạo bản mới**. Với Kubernetes Deployment, khi Pod template thay đổi và chiến lược là \`Recreate\`, Deployment controller scale nhóm Pod thuộc ReplicaSet cũ xuống trước khi scale nhóm Pod mới lên. Trong giai đoạn chuyển tiếp, dịch vụ có thể không còn backend ứng dụng sẵn sàng.

Ví dụ dịch vụ checkout có ba Pod v1. Khi phát hành v2:

~~~text
Trước phát hành:
  Client → Service → [v1] [v1] [v1]

Bắt đầu Recreate:
  Client → Service → [đang dừng v1] [đang dừng v1] [đang dừng v1]

Khởi tạo v2:
  Client → Service → [v2 khởi động] [v2 khởi động] [v2 khởi động]

Kiểm chứng:
  Người dùng → Maintenance page
  Kỹ sư       → Candidate endpoint → [v2 Ready] → smoke test

Mở lại truy cập:
  Client → Service / Gateway → [v2] [v2] [v2]
~~~

Điểm quan trọng của bài học là **Pod Ready chưa đồng nghĩa với việc nên mở lại truy cập cho người dùng**. Readiness probe chỉ xác nhận điều kiện sẵn sàng do ứng dụng khai báo. Trước khi kết thúc maintenance, nhóm còn cần kiểm tra phiên bản trả về, luồng nghiệp vụ, dependency, quyền truy cập, metric và các ràng buộc dữ liệu.

Recreate phù hợp với hệ thống chấp nhận downtime có kế hoạch, ứng dụng cần tránh hai phiên bản cùng chạy, hoặc môi trường đơn giản không cần giữ hai thế hệ Pod song song. Nó thường cần ít tài nguyên chồng lấp hơn Rolling Update có surge hay Blue-Green, nhưng đánh đổi bằng thời gian gián đoạn và phạm vi ảnh hưởng có thể bao trùm toàn bộ người dùng.

## 2. Vòng đời một lần triển khai Recreate

Một lần phát hành có kiểm soát nên có các giai đoạn rõ ràng:

1. **Chuẩn bị:** chốt artifact, cửa sổ bảo trì, người chịu trách nhiệm, kiểm tra capacity, backup và tương thích dữ liệu.
2. **Đóng truy cập:** đưa Gateway/load balancer sang maintenance hoặc trang thông báo; ngừng nhận công việc mới và drain request đang xử lý.
3. **Ghi nhận trạng thái cũ:** lưu image digest, revision, cấu hình, số replica, metric và trạng thái dữ liệu để đối chiếu.
4. **Triển khai Recreate:** cập nhật Pod template; controller dừng Pod v1 rồi mới tạo Pod v2.
5. **Chờ khởi động và health:** theo dõi scheduling, image pull, startup probe, readiness, restart và endpoint.
6. **Kiểm chứng ứng dụng:** chạy smoke test, synthetic test, kiểm tra dependency và các luồng nghiệp vụ quan trọng qua đường candidate nội bộ.
7. **Quyết định:** nếu tất cả gate đạt, chuyển public route sang v2; nếu không đạt, giữ maintenance và điều tra hoặc rollback.
8. **Mở lại và theo dõi:** mở truy cập, kiểm tra request thật, error rate, latency và chỉ số nghiệp vụ trong cửa sổ quan sát.
9. **Đóng release:** ghi nhật ký, bàn giao và chỉ giải phóng artifact/nguồn lực cũ khi hết thời hạn giữ rollback.

~~~text
                    PRE-FLIGHT
                        |
                        v
               Bật maintenance mode
                        |
                        v
                Drain request cũ
                        |
                        v
             Recreate: dừng Pod v1
                        |
                        v
              Tạo và khởi động Pod v2
                        |
                        v
                Pod Ready + Endpoint
                        |
                        v
              Smoke test / kiểm chứng
                   /          \
                FAIL          PASS
                 |              |
                 v              v
          Giữ maintenance    Mở public route
          Điều tra/rollback       |
                 |                v
                 +----------> Quan sát production
                                  |
                                  v
                              COMPLETE
~~~

Không nên coi các bước là một chuỗi lệnh máy móc. Nếu phát hiện lỗi dữ liệu nghiêm trọng hoặc dấu hiệu bảo mật, phải dừng ngay và kích hoạt quy trình sự cố phù hợp.

## 3. Chuẩn bị trước khi đóng truy cập

### 3.1. Chốt phạm vi phát hành

Trước khi lên lịch, cần xác nhận:

- Dịch vụ, namespace/cluster, môi trường, region và nhóm người dùng chịu ảnh hưởng.
- Phiên bản hiện tại và phiên bản đích, image digest bất biến, commit hoặc release ID.
- Thay đổi cấu hình, Secret, certificate, quyền truy cập, network policy và feature flag.
- Thời gian bảo trì dự kiến, thời gian tối đa cho phép và người có quyền quyết định tiếp tục hoặc rollback.
- Những API, job, queue consumer, scheduled task và hệ thống downstream có liên quan.
- Kênh thông báo và nội dung hướng dẫn người dùng nếu downtime ảnh hưởng nghiệp vụ.

Cần phân biệt thời gian bảo trì dự kiến với cam kết khôi phục. Ước lượng phải bao gồm thời gian dừng Pod, kéo image, khởi động ứng dụng, chạy migration được phép, smoke test và mở lại route.

### 3.2. Kiểm tra artifact và cấu hình

- Image v2 đã được build, scan và kiểm thử trong pipeline.
- Registry có thể truy cập từ cluster; image digest đúng với bản được duyệt.
- ConfigMap, Secret, biến môi trường và certificate có đủ, đúng môi trường.
- Resource requests/limits, service account, port, volume mount và quyền truy cập đã review.
- Có artifact v1 và cấu hình tương ứng để phục hồi.
- Không dùng tag có thể thay đổi như \`latest\` làm căn cứ duy nhất để rollback.

### 3.3. Kiểm tra hạ tầng và phụ thuộc

- Node còn đủ CPU, memory, ephemeral storage và Pod capacity để tạo toàn bộ replica mới.
- Quota, IP, volume, registry, DNS, network và load balancer đang hoạt động.
- Database, cache, queue, identity provider và downstream services có sức khỏe bình thường.
- Không có sự cố hoặc đợt thay đổi khác làm tăng rủi ro.
- Có quyền thao tác cần thiết trên Kubernetes/cloud và đường truy cập quản trị dự phòng.

Dù Recreate không yêu cầu chạy hai thế hệ Pod cùng lúc, vẫn phải có capacity để tạo toàn bộ Pod mới. Nếu ứng dụng cần nhiều tài nguyên khi khởi động hoặc cache warm-up, capacity thấp có thể kéo dài downtime.

### 3.4. Tương thích dữ liệu và tác vụ nền

Đây là điều kiện quan trọng nhất của rollback. Recreate ngăn v1 và v2 chạy đồng thời trong Deployment, nhưng không ngăn các hệ thống khác tiếp tục đọc/ghi cùng dữ liệu.

Cần kiểm tra:

- Migration có tương thích với phiên bản cũ nếu phải rollback không?
- Dữ liệu v2 ghi ra có định dạng mà v1 hiểu được không?
- Message mới trong queue có được consumer cũ xử lý không?
- Cache key, session, token và serialization có thay đổi không?
- Job đang chạy có được dừng an toàn, tiếp tục hoặc chạy lại mà không tạo side effect trùng không?
- Giao dịch đang xử lý có thể hoàn tất, đối soát hoặc bù trừ không?

Ưu tiên mô hình **Expand → Migrate → Contract**: mở rộng schema theo hướng tương thích trước, chuyển đổi dữ liệu theo giai đoạn, chỉ loại bỏ cấu trúc cũ sau khi hết nhu cầu rollback. Nếu migration phá hủy hoặc không thể đảo ngược, phải có kế hoạch forward fix/restore dữ liệu được duyệt; không giả định \`rollout undo\` sẽ đảo ngược DB.

### 3.5. Xác định RTO và tiêu chí chấp nhận downtime

- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận trong sự cố.

Ví dụ, nhóm có thể đặt mục tiêu dịch vụ trở lại trong 10 phút và không mất giao dịch đã xác nhận. Đây chỉ là ví dụ: RTO/RPO thực tế phải được service owner và business owner xác nhận dựa trên kiến trúc và năng lực phục hồi.

Đừng tính RTO chỉ bằng thời gian container khởi động. RTO thực tế còn gồm phát hiện lỗi, quyết định, thao tác phục hồi, kiểm tra dữ liệu và xác minh request thành công.

## 4. Đóng truy cập an toàn trước khi Recreate

### 4.1. Vì sao phải có maintenance gate?

Khi Pod v1 bị dừng, Service có thể không còn endpoint khỏe. Nếu người dùng tiếp tục gửi request, họ có thể nhận lỗi kết nối, 503 hoặc timeout. Vì vậy, cần đóng hoặc chuyển public traffic trước khi bắt đầu Recreate.

Có thể thực hiện bằng:

- Gateway/Ingress chuyển route sang trang maintenance.
- Load balancer chuyển target sang trang bảo trì hoặc backend dự phòng.
- API gateway trả mã trạng thái bảo trì có nội dung và retry guidance phù hợp.
- Tạm ngừng nhận job mới ở scheduler/queue producer theo runbook.
- Với hệ thống nội bộ, thông báo rõ thời điểm đóng và mở dịch vụ.

Không nên chỉ dựa vào việc Service hết endpoint để làm cơ chế bảo trì. Khi không có backend, hành vi hiển thị cho người dùng tùy thuộc Gateway, Ingress, load balancer và client; có thể là lỗi khó hiểu thay vì thông báo bảo trì có kiểm soát.

### 4.2. Drain request và tác vụ đang chạy

Trước khi dừng Pod:

1. Ngừng nhận request mới hoặc đưa hệ thống vào maintenance.
2. Cho phép request đang xử lý hoàn tất trong thời hạn đã định.
3. Dừng nhận công việc mới từ queue/scheduler.
4. Chờ worker hoàn thành hoặc bàn giao tác vụ theo cơ chế của ứng dụng.
5. Xác nhận không còn giao dịch quan trọng ở trạng thái không xác định.
6. Sau đó mới bắt đầu thay Pod.

Ứng dụng Kubernetes nên xử lý SIGTERM, dùng \`terminationGracePeriodSeconds\` phù hợp và có logic graceful shutdown. \`preStop\` hook có thể hỗ trợ drain trong một số trường hợp, nhưng không thay thế việc ứng dụng chủ động ngừng nhận công việc và đóng kết nối đúng cách.

Đối với WebSocket, gRPC streaming hoặc kết nối lâu dài, cần có chính sách thông báo client reconnect, drain hoặc giới hạn thời gian. Không phải mọi kết nối sẽ biến mất ngay khi Pod bắt đầu terminating.

## 5. Cấu hình Kubernetes cho Recreate

### 5.1. Deployment với chiến lược Recreate

Ví dụ dưới đây giả định ứng dụng checkout cung cấp các endpoint \`/startupz\`, \`/healthz\`, \`/readyz\` và \`/version\`. Các image là placeholder, cần thay bằng image đã được build và kiểm thử.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo-recreate
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        release: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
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
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

Ý nghĩa các trường quan trọng:

- \`strategy.type: Recreate\`: dừng Pod của ReplicaSet cũ trước khi tạo Pod từ template mới.
- \`replicas: 3\`: số Pod mong muốn sau triển khai.
- \`revisionHistoryLimit: 5\`: giữ một số ReplicaSet cũ để có thể xem lịch sử và rollback; không phải backup dữ liệu.
- \`minReadySeconds: 10\`: Pod cần giữ trạng thái Ready đủ thời gian trước khi được tính là Available.
- \`progressDeadlineSeconds: 300\`: giới hạn thời gian theo dõi tiến độ; quá hạn có thể làm Deployment báo ProgressDeadlineExceeded nhưng không tự rollback.
- \`startupProbe\`: cho phép ứng dụng có thời gian khởi động trước khi áp dụng liveness/readiness.
- \`readinessProbe\`: quyết định Pod có thể nhận traffic qua Service hay không.
- \`livenessProbe\`: phát hiện container bị kẹt cần restart; không nên dùng nó để kiểm tra mọi dependency bên ngoài.
- \`terminationGracePeriodSeconds\`: thời gian ứng dụng được phép shutdown có trật tự.

Với Recreate, không dùng \`maxSurge\` và \`maxUnavailable\` như các tham số RollingUpdate. Nếu muốn tạo nhóm Pod mới song song để kiểm tra trong khi nhóm cũ vẫn phục vụ, đó là một mô hình triển khai khác và cần được thiết kế rõ.

### 5.2. Tách public Service và candidate Service

Để kiểm chứng phiên bản mới trước khi mở lại public traffic, có thể gắn nhãn release cho Pod và dùng một Service nội bộ riêng cho candidate.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-public
  namespace: demo-recreate
spec:
  selector:
    app: checkout
    release: v1
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-candidate
  namespace: demo-recreate
spec:
  type: ClusterIP
  selector:
    app: checkout
    release: v2
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Mẫu này cần được triển khai cùng cơ chế Gateway/Ingress maintenance đã chuẩn bị:

- Public route đang trỏ vào \`checkout-public\`, và Gateway được cấu hình trả maintenance trong cửa sổ thay đổi.
- \`checkout-candidate\` chỉ dùng nội bộ để kỹ sư kiểm tra phiên bản mới.
- Trong lúc Recreate, Pod v1 bị dừng nên \`checkout-public\` tạm thời không có endpoint v1.
- Pod v2 mới mang nhãn \`release: v2\`; khi Ready, \`checkout-candidate\` có endpoint để smoke test.
- Chỉ sau khi kiểm chứng đạt, đổi selector của \`checkout-public\` sang v2 rồi bỏ maintenance.

Service selector là cơ chế chọn Pod, không phải công cụ weighted routing. Hai Service trong ví dụ có mục đích tách public traffic khỏi candidate traffic; cần đảm bảo Gateway thực sự đang giữ public route ở maintenance trước khi dừng v1.

### 5.3. Lưu ý về selector của Deployment

Trong ví dụ, selector của Deployment chỉ chọn \`app: checkout\`, còn nhãn \`release\` nằm trên Pod template để phân biệt Service. Khi cập nhật Pod template từ v1 sang v2, selector Deployment vẫn giữ nguyên và không bị thay đổi. Không thay đổi \`spec.selector\` của Deployment sau khi tạo vì trường này là immutable trong các phiên bản Kubernetes hiện hành.

## 6. Thực hiện triển khai theo từng bước

### Bước 1 — Ghi nhận trạng thái trước release

~~~bash
kubectl create namespace demo-recreate

kubectl -n demo-recreate get deployment,replicaset,pod,service
kubectl -n demo-recreate rollout history deployment/checkout
kubectl -n demo-recreate get deployment checkout -o wide
kubectl -n demo-recreate get endpointslices
kubectl -n demo-recreate get events --sort-by=.lastTimestamp
~~~

Namespace chỉ cần tạo một lần. Trước khi bắt đầu, cần xác nhận Deployment v1 và các Service đã được tạo, ba Pod v1 Ready, public route đang phục vụ v1 và candidate Service chưa có endpoint.

Lưu lại image, revision, replicas, thời điểm, metric baseline và trạng thái dependency. Nếu hệ thống dùng GitOps hoặc CI/CD, ghi lại commit và release ID thay vì chỉ dựa vào output terminal.

### Bước 2 — Bật maintenance và drain

Thực hiện theo cơ chế Gateway/Ingress/load balancer của môi trường. Xác nhận từ góc nhìn client rằng người dùng nhận thông báo bảo trì, request mới không còn đi vào checkout v1, và các request/job quan trọng đã drain hoặc được bàn giao.

Đây là bước phụ thuộc nền tảng. Không có một lệnh Kubernetes chung có thể bật maintenance đúng cho mọi Ingress controller hoặc cloud load balancer.

### Bước 3 — Áp dụng Pod template v2

Lưu manifest Deployment v2 đã review vào repository/release artifact rồi apply:

~~~bash
kubectl -n demo-recreate apply -f checkout-deployment-v2.yaml
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
kubectl -n demo-recreate get pods -l app=checkout -w
~~~

Khi template thay đổi, Deployment với Recreate sẽ dừng Pod cũ trước khi tạo Pod mới. Theo dõi trạng thái để xác định:

- Pod cũ đã terminating/terminated.
- ReplicaSet mới đã được tạo.
- Pod mới được schedule và pull image thành công.
- Startup probe thành công.
- Readiness đạt và số Available replicas tiến đến 3.
- Không có CrashLoopBackOff, OOMKilled, ImagePullBackOff hoặc probe failure lặp lại.

Nếu image pull lỗi, node thiếu tài nguyên hoặc ứng dụng không khởi động, downtime có thể kéo dài. Giữ maintenance trong suốt quá trình điều tra.

### Bước 4 — Kiểm tra endpoint candidate

~~~bash
kubectl -n demo-recreate get pods -l app=checkout,release=v2
kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
kubectl -n demo-recreate describe service checkout-candidate
~~~

Kết quả mong đợi là candidate Service có endpoint trỏ tới Pod v2 Ready. Nếu endpoint rỗng, không mở public route. Kiểm tra selector, nhãn Pod, readiness và port/targetPort.

### Bước 5 — Smoke test qua candidate

Có thể port-forward Service candidate từ máy vận hành:

~~~bash
kubectl -n demo-recreate port-forward service/checkout-candidate 18080:80
~~~

Trong terminal khác, gọi endpoint:

~~~bash
curl.exe -i http://127.0.0.1:18080/readyz
curl.exe -i http://127.0.0.1:18080/version
~~~

Lệnh \`curl.exe\` phù hợp Windows PowerShell; trên Linux/macOS có thể dùng \`curl\`. Kiểm tra version phải trả về v2 hoặc build ID mong đợi.

Smoke test nên bao gồm:

- Health endpoint trả mã thành công và nội dung đúng.
- Ứng dụng nạp được cấu hình và Secret.
- Xác thực và phân quyền hoạt động đúng.
- Đọc/ghi một bản ghi thử an toàn, không gây side effect ngoài ý muốn.
- Kết nối database, cache và dependency thiết yếu.
- Các API quan trọng trả response đúng schema.
- Queue producer/consumer hoạt động theo chính sách; không phát sinh xử lý trùng.
- Log, metric và trace có version/release label để đối chiếu.

Smoke test cần đủ nhỏ, có thể lặp lại và có cleanup. Không chạy thử thanh toán thật, gửi email thật hoặc tạo giao dịch không thể hoàn tác chỉ để xác nhận endpoint hoạt động.

### Bước 6 — Quyết định mở lại truy cập

Chỉ mở public traffic khi các điều kiện sau đạt:

| Điều kiện | Bằng chứng cần có |
| --- | --- |
| Pod mới khỏe | Desired/Ready/Available replicas đạt; không restart bất thường |
| Candidate endpoint | EndpointSlice có endpoint v2 Ready |
| Phiên bản chính xác | \`/version\` hoặc metadata trả đúng release ID |
| Health và dependency | Readiness, smoke test và kiểm tra dependency thành công |
| Nghiệp vụ | Luồng quan trọng và dữ liệu thử cho kết quả đúng |
| Quan sát | Dashboard, log, alert và metric đang hoạt động |
| Dữ liệu | Migration và tương thích rollback được xác nhận |
| Quyết định | Service owner/release owner chấp thuận mở truy cập |

Khi đạt, đổi selector của public Service sang release v2:

~~~bash
kubectl -n demo-recreate patch service checkout-public --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v2"}}}'

kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-public
~~~

Sau đó chuyển Gateway/Ingress/load balancer từ maintenance về public route. Thứ tự và thao tác route cần khớp với kiến trúc thực tế; không mở public route trước khi endpoint v2 sẵn sàng.

Việc patch Service cập nhật selector trong Kubernetes API, nhưng EndpointSlice và thành phần dataplane cần thời gian đồng bộ. Kết nối đang tồn tại, DNS cache hoặc proxy connection pool có thể khiến quá trình chuyển đổi không tức thời. Xác minh bằng request thực tế sau khi mở.

### Bước 7 — Theo dõi sau khi mở

Trong cửa sổ quan sát, kiểm tra:

- Request rate và tỷ lệ 4xx/5xx theo endpoint.
- p50/p95/p99 latency, timeout và retry.
- Tỷ lệ giao dịch nghiệp vụ thành công.
- CPU, memory, connection pool, DB lock và queue lag.
- Pod restart, readiness/liveness failure và event mới.
- Log/trace có exception hoặc dữ liệu bất thường.

Nếu có lỗi vượt ngưỡng, đưa Gateway về maintenance và thực hiện rollback theo runbook. Không chờ hết cửa sổ soak khi có lỗi dữ liệu, bảo mật hoặc giao dịch nghiêm trọng.

## 7. Kiểm chứng health đúng cách

### 7.1. Ba probe có vai trò khác nhau

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã khởi động lần đầu xong chưa? | Container có thể bị restart nếu vượt ngưỡng thất bại |
| Readiness | Pod đã có thể xử lý request hữu ích chưa? | Pod không được xem là endpoint sẵn sàng của Service |
| Liveness | Tiến trình có bị kẹt và cần restart không? | Kubelet restart container |

Readiness nên kiểm tra cấu hình đã nạp, listener đã mở và các dependency thực sự bắt buộc cho request. Tuy nhiên, probe không nên tạo truy vấn nặng hoặc làm tăng tải DB mỗi vài giây. Liveness không nên thất bại chỉ vì một dependency bên ngoài tạm thời mất kết nối; nếu tất cả Pod restart cùng lúc, sự cố có thể nặng hơn.

### 7.2. Ready không có nghĩa là mọi nghiệp vụ đúng

Một Pod có thể Ready nhưng vẫn:

- Trả giá hoặc thuế sai.
- Có lỗi authorization trên một nhóm endpoint.
- Không đọc được một loại bản ghi cũ.
- Gửi message sai schema.
- Gặp lỗi chỉ xuất hiện khi có tải hoặc khi cache đã warm.
- Có latency cao trên endpoint hiếm khi được readiness gọi.

Do đó cần kiểm chứng theo nhiều lớp: health, synthetic request, test nghiệp vụ, metric và log. Với Recreate, nhóm có thể kiểm tra candidate trong khi public route còn đóng; đó là lợi ích vận hành quan trọng của việc tách candidate endpoint và public route.

### 7.3. Phát hiện rollout bị kẹt

Các dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod Pending | Thiếu CPU/memory, quota, node affinity, volume | \`describe pod\`, event, quota và node capacity |
| ImagePullBackOff | Sai tag/digest, registry auth, network | Image reference, imagePullSecret và registry |
| CrashLoopBackOff | App crash, config sai, thiếu Secret, migration lỗi | Container logs, previous logs, config và event |
| Readiness fail | Endpoint sai, dependency chưa sẵn sàng, app chưa nạp xong | Probe path/port, log và readiness condition |
| Endpoint candidate rỗng | Selector không khớp hoặc Pod chưa Ready | Pod labels, Service selector, EndpointSlice |
| ProgressDeadlineExceeded | Deployment không tiến triển trong thời hạn | Deployment condition, event, Pod status |

Lệnh hữu ích:

~~~bash
kubectl -n demo-recreate describe deployment checkout
kubectl -n demo-recreate describe pods -l app=checkout
kubectl -n demo-recreate logs deployment/checkout --all-containers=true
kubectl -n demo-recreate get events --sort-by=.lastTimestamp
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
~~~

Nếu cần log của container vừa restart, có thể dùng \`kubectl logs POD_NAME --previous\` sau khi xác định Pod cụ thể. Không đưa Secret hoặc dữ liệu nhạy cảm vào log khi điều tra.

## 8. Rollback khi phiên bản mới không đạt

### 8.1. Khi nào phải rollback?

- Pod v2 không khởi động hoặc không thể đạt readiness trong giới hạn thời gian.
- Smoke test thất bại ở chức năng cốt lõi.
- Dependency hoặc database bị ảnh hưởng nghiêm trọng.
- Chỉ số nghiệp vụ sai, dữ liệu mất/trùng hoặc authorization bị lỗi.
- Phiên bản mới không thể phục vụ trong RTO đã thống nhất.
- Không đủ bằng chứng để mở truy cập nhưng không thể khắc phục trong cửa sổ bảo trì.

Giữ maintenance cho đến khi bản phục hồi đã được kiểm tra. Không mở lại truy cập chỉ vì Pod v1 đã Running; phải xác minh endpoint và nghiệp vụ.

### 8.2. Quy trình rollback

1. Giữ public route ở maintenance.
2. Lưu log, event, metric, image digest, revision và thời điểm lỗi.
3. Kiểm tra migration/data change v2 đã thực hiện đến đâu.
4. Xác nhận v1 còn tương thích với schema, message, cache và dữ liệu mới.
5. Nếu an toàn, rollback Deployment về revision trước.
6. Chờ Pod v1 Ready/Available; kiểm tra candidate endpoint v1.
7. Chạy smoke test và đối soát nghiệp vụ.
8. Chuyển public Service về release v1, sau đó bỏ maintenance.
9. Theo dõi và ghi nhận kết quả phục hồi.

Ví dụ lệnh:

~~~bash
# Xem lịch sử để xác định revision trước
kubectl -n demo-recreate rollout history deployment/checkout

# Chỉ thực hiện sau khi xác nhận rollback tương thích dữ liệu
kubectl -n demo-recreate rollout undo deployment/checkout

# Theo dõi đến khi bản cũ phục hồi
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
kubectl -n demo-recreate get pods -l app=checkout
~~~

Sau khi rollback, Pod template và nhãn release quay về revision trước (ví dụ v1). Nếu candidate Service đang chọn release v2, cần đổi selector candidate về v1 để kiểm tra bản phục hồi:

~~~bash
kubectl -n demo-recreate patch service checkout-candidate --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v1"}}}'

kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
~~~

Sau khi kiểm chứng v1, đổi public Service về v1:

~~~bash
kubectl -n demo-recreate patch service checkout-public --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v1"}}}'
~~~

Chỉ sau khi endpoint public v1 khỏe và smoke test đạt mới chuyển Gateway/Ingress ra khỏi maintenance.

### 8.3. Khi nào không nên rollback ứng dụng?

Nếu v2 đã thực hiện migration phá hủy hoặc ghi dữ liệu mà v1 không thể đọc, rollback image có thể khiến hệ thống lỗi nặng hơn. Khi đó cần chọn một trong các hướng đã được chuẩn bị:

- **Forward fix:** sửa v2 để tương thích và khôi phục chức năng.
- **Data repair/compensation:** sửa dữ liệu hoặc bù trừ giao dịch theo quy trình được duyệt.
- **Restore:** khôi phục backup/PITR theo RPO/RTO, hiểu rõ dữ liệu phát sinh sau thời điểm backup.
- **Migration ngược:** chỉ thực hiện khi đã thiết kế, kiểm thử và chứng minh tính an toàn; không tự viết một lệnh reverse migration trong lúc sự cố.

Rollback Kubernetes chỉ thay Pod template/ReplicaSet. Nó không tự đảo ngược database, message đã phát, email, giao dịch thanh toán hoặc side effect ở dịch vụ ngoài.

## 9. Quản lý dữ liệu và tác vụ nền trong Recreate

### 9.1. Expand – Migrate – Contract

Giả sử v2 đổi tên cột \`customer_name\` thành \`display_name\`:

1. **Expand:** thêm \`display_name\` nhưng vẫn giữ \`customer_name\`; bảo đảm v1 tiếp tục hoạt động.
2. **Migrate:** v2 đọc dữ liệu theo quy tắc tương thích; backfill dữ liệu cũ sang cột mới, có checkpoint và khả năng chạy lại an toàn.
3. **Observe:** đối chiếu số bản ghi, giá trị null, lỗi chuyển đổi và kết quả nghiệp vụ.
4. **Contract:** chỉ gỡ \`customer_name\` ở một release sau khi hết thời hạn rollback về v1.

Với Recreate, v1 và v2 không cùng phục vụ trong Deployment trong giai đoạn thay thế, nhưng việc tương thích vẫn cần thiết cho rollback và cho các service khác đang dùng DB.

### 9.2. Queue, scheduler và worker

Trước khi dừng:

- Pause producer hoặc lịch tạo công việc mới nếu runbook yêu cầu.
- Chờ worker hoàn thành message đang xử lý hoặc để visibility timeout/lease hết theo thiết kế.
- Dùng idempotency key để tránh xử lý trùng khi retry.
- Kiểm tra dead-letter queue và số message đang pending.
- Đảm bảo v2 có thể đọc message chưa xử lý do v1 tạo ra.
- Sau khi mở lại, theo dõi queue lag và tỷ lệ retry.

Không scale worker v2 lên và để worker v1 tiếp tục xử lý cùng queue nếu hệ thống không có cơ chế phối hợp. Recreate có thể giảm rủi ro chạy hai phiên bản worker cùng lúc, nhưng không tự bảo đảm message đã được xử lý đúng một lần.

## 10. So sánh Recreate với các chiến lược khác

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Cách thay thế | Dừng cũ rồi tạo mới | Thay Pod theo đợt | Hai môi trường cùng tồn tại, đổi route | Mở traffic dần cho bản mới |
| Downtime | Có thể đáng kể trong lúc dừng/khởi động | Có thể gần 0 nếu đủ replica và readiness | Có thể gần 0 nếu route và backend sẵn sàng | Có thể gần 0 nếu route ổn định |
| Tài nguyên chồng lấp | Thấp trong Deployment | Vừa, theo surge | Cao, thường gần hai môi trường | Vừa đến cao tùy Canary |
| Phạm vi ảnh hưởng | Có thể toàn bộ người dùng khi mở lại | Tăng dần theo Pod đã thay | Có thể rộng khi chuyển route | Ban đầu giới hạn theo cohort/tỷ lệ |
| Kiểm tra trước traffic | Cần maintenance/candidate path riêng | Có thể kiểm tra Pod mới qua readiness và test | Có thể test Green riêng | Test bằng traffic nhỏ và metric |
| Rollback | Có thể cần dừng v2 rồi dựng lại v1 | Thay Pod về revision trước | Đổi route về môi trường cũ | Đưa trọng số Canary về 0 |
| Phù hợp | Downtime chấp nhận được, không cần hai bản cùng chạy | Ứng dụng tương thích giữa các phiên bản | Cần chuyển nhanh và có đủ capacity | Có telemetry và routing theo cohort |

Recreate là lựa chọn hợp lý khi đơn giản hóa vận hành và chấp nhận cửa sổ gián đoạn. Nếu yêu cầu bắt buộc không gián đoạn, cần xem xét Rolling Update, Blue-Green hoặc Canary và đánh giá năng lực, tính tương thích, khả năng routing tương ứng.

## 11. Bài thực hành: kiểm chứng v2 trước khi mở public route

### Mục tiêu

- Cấu hình Deployment với Recreate.
- Duy trì maintenance trong lúc thay Pod.
- Xác nhận candidate endpoint chỉ trỏ tới v2 Ready.
- Chạy smoke test trước khi mở public route.
- Mô phỏng readiness thất bại và thực hiện rollback an toàn.

### Điều kiện lab

- Có Kubernetes cluster thử nghiệm và \`kubectl\`.
- Có image v1/v2 của ứng dụng demo với các endpoint health/version.
- Có namespace \`demo-recreate\`.
- Có Gateway/Ingress hoặc cơ chế maintenance mô phỏng.
- Có Deployment, \`checkout-public\` và \`checkout-candidate\` theo mẫu trong bài.
- Không chạy bài thực hành này trên production nếu chưa có quy trình release được duyệt.

### Thực hành A — Phát hành thành công

1. Triển khai v1 và xác nhận 3 Pod Ready, public Service có endpoint v1.
2. Gửi request baseline và ghi lại version, error rate, latency.
3. Bật maintenance tại Gateway/Ingress; xác nhận client nhận trang bảo trì.
4. Drain request và tác vụ nền theo runbook.
5. Apply Deployment v2 có \`strategy.type: Recreate\`.
6. Theo dõi Pod cũ dừng và Pod mới khởi động; xác nhận không có v1 và v2 cùng tồn tại trong Deployment trong giai đoạn chuyển.
7. Xác nhận candidate Service có endpoint v2 Ready.
8. Port-forward candidate, kiểm tra health, version, dependency và các luồng nghiệp vụ thử.
9. Patch public Service selector sang v2; xác nhận EndpointSlice cập nhật.
10. Chuyển Gateway/Ingress ra khỏi maintenance, gửi request thật và theo dõi metric.

**Kết quả cần ghi:** thời điểm bật maintenance, lúc Pod v1 kết thúc, lúc Pod v2 Ready, thời gian smoke test, lúc mở route, tổng downtime và kết quả request sau mở.

### Thực hành B — Readiness thất bại

1. Dùng image thử nghiệm có readiness endpoint trả lỗi hoặc cấu hình probe sai trong môi trường lab.
2. Bật maintenance và bắt đầu Recreate.
3. Quan sát Pod mới không Ready, candidate Service không có endpoint sẵn sàng.
4. Xác nhận public route vẫn ở maintenance.
5. Đọc event, log và Deployment condition để tìm nguyên nhân.
6. Nếu không thể khắc phục trong giới hạn, xác nhận v1 tương thích dữ liệu và rollback.
7. Chờ v1 Ready, đổi candidate selector về v1, chạy smoke test rồi mới mở public route.

**Kết quả cần ghi:** nguyên nhân readiness fail, thời gian phát hiện, thời gian rollback, trạng thái dữ liệu và thời điểm dịch vụ hoạt động lại.

### Thực hành C — Kiểm tra tương thích dữ liệu

1. Chuẩn bị migration mở rộng schema nhưng vẫn giữ field cũ.
2. Triển khai v2 và ghi một bản ghi thử bằng định dạng mới.
3. Xác minh v1 có thể đọc bản ghi đó trong môi trường thử nghiệm.
4. Thực hiện rollback về v1 và kiểm tra lại bản ghi.
5. Ghi nhận các field/message/cache cần giữ tương thích trong toàn bộ thời hạn rollback.

Không thực hiện migration phá hủy trên dữ liệu thật trong bài lab. Mục tiêu là chứng minh khả năng rollback trước khi có release production.

### Mẫu nhật ký thực hành

| Mốc | Trạng thái | Số Pod Ready | Public route | Candidate | Bằng chứng |
| --- | --- | ---: | --- | --- | --- |
| Baseline | v1 ổn định | 3 | v1 | — | Health, version, metric |
| Maintenance | Đóng truy cập | 3 hoặc đang drain | Maintenance | — | Client nhận thông báo |
| Recreate | Thay Pod | 0 → 3 | Maintenance | v2 khởi động | Pod/event |
| Validation | Kiểm chứng | 3 | Maintenance | v2 | Smoke test, dependency |
| Open | Phục vụ lại | 3 | v2 | v2 | Request thật, SLI |
| Soak | Theo dõi | 3 | v2 | v2 | Error, latency, nghiệp vụ |

Nếu xảy ra rollback, ghi thêm các mốc v2 lỗi, bắt đầu undo, v1 Ready, candidate test pass và public route mở lại.

## 12. Runbook rút gọn cho lần triển khai thật

**Trước cửa sổ bảo trì**

- Xác nhận release ID, artifact digest, cấu hình và người quyết định.
- Kiểm tra cluster, capacity, dependency, backup và tương thích dữ liệu.
- Kiểm tra health probe, candidate Service, maintenance route và rollback.
- Xác nhận RTO/RPO, cửa sổ downtime và thông báo người dùng.

**Bắt đầu**

- Bật maintenance, xác minh từ client.
- Drain request, queue và job theo kế hoạch.
- Lưu trạng thái cũ và bắt đầu Recreate.
- Theo dõi Pod, event, image pull, probe và EndpointSlice.

**Kiểm chứng**

- Chờ toàn bộ replica mới Ready/Available.
- Kiểm tra candidate endpoint và version.
- Chạy smoke test, synthetic test, dependency test và kiểm tra dữ liệu.
- Đối chiếu metric kỹ thuật và nghiệp vụ.
- Ghi quyết định GO/NO-GO cùng người phê duyệt.

**Mở lại**

- Đổi public selector/target sang phiên bản mới.
- Xác minh endpoint và request thực tế.
- Bỏ maintenance.
- Theo dõi trong cửa sổ soak đã định.

**Nếu thất bại**

- Giữ maintenance.
- Lưu bằng chứng.
- Kiểm tra khả năng tương thích dữ liệu.
- Rollback v1 hoặc forward fix theo runbook.
- Chạy smoke test bản phục hồi trước khi mở lại.

**Sau phát hành**

- Ghi thời gian downtime thực tế và so với RTO.
- Xác nhận nghiệp vụ và đối soát dữ liệu.
- Bàn giao dashboard, alert và runbook.
- Giữ artifact/revision cũ trong thời hạn rollback.
- Chỉ dọn tài nguyên và hoàn tất release sau khi owner xác nhận.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Bắt đầu Recreate trước khi bật maintenance | Người dùng gặp lỗi khi Pod cũ dừng | Đóng public route và xác minh trước |
| Coi Pod Running là đã khỏe | App có thể chưa sẵn sàng nhận request | Dùng startup/readiness và kiểm tra nghiệp vụ |
| Mở public route ngay khi Pod Ready | Lỗi nghiệp vụ hoặc cấu hình có thể chưa được phát hiện | Dùng candidate endpoint và smoke test |
| Không kiểm tra capacity | Pod mới Pending, downtime kéo dài | Kiểm tra node, quota, requests và image pull |
| Quên selector Service sau khi đổi label release | Public Service không có endpoint | Kiểm tra selector và EndpointSlice trước khi mở |
| Dùng liveness để kiểm tra mọi dependency | Pod restart hàng loạt khi DB/network chập chờn | Tách readiness, liveness và dependency monitoring |
| Chỉ rollback image sau migration phá hủy | Phiên bản cũ không đọc được dữ liệu | Expand–Migrate–Contract và kiểm tra tương thích |
| Không drain queue/job | Tác vụ bị bỏ dở hoặc xử lý trùng | Graceful shutdown, idempotency và đối soát |
| Mở route rồi xóa maintenance ngay mà không quan sát | Lỗi production không được phát hiện kịp thời | Smoke test qua public path và cửa sổ soak |
| Xóa revision cũ quá sớm | Mất khả năng rollback ứng dụng | Giữ revision/artifact theo chính sách |

## 14. Tự kiểm tra kiến thức

1. Kubernetes Deployment dùng \`strategy.type: Recreate\`. Controller thay Pod cũ và mới theo thứ tự nào?
2. Vì sao cần bật maintenance trước khi bắt đầu Recreate?
3. Pod v2 đã Ready nhưng smoke test thanh toán thất bại. Public route nên ở trạng thái nào?
4. Candidate Service có selector \`release: v2\` nhưng EndpointSlice rỗng. Cần kiểm tra những gì?
5. Vì sao \`progressDeadlineSeconds\` không thể thay thế quy trình rollback?
6. Khi nào rollback image có thể gây lỗi dữ liệu nghiêm trọng?
7. Vì sao cần drain queue và request đang xử lý trước khi dừng Pod?
8. Sau khi patch public Service sang v2, vì sao vẫn cần kiểm tra request thực tế?
9. Nếu v2 không Ready và RTO sắp hết, nhóm cần những điều kiện nào trước khi rollback v1?
10. Khi nào được phép bỏ maintenance và đánh dấu release hoàn tất?

**Gợi ý đối chiếu:** (1) dừng Pod thuộc ReplicaSet cũ trước rồi mới tạo Pod mới; (2) tránh người dùng gửi request vào khoảng không có backend khỏe; (3) giữ maintenance, điều tra hoặc rollback; (4) nhãn Pod, selector, readiness, port và targetPort; (5) Kubernetes báo rollout không tiến triển nhưng không tự rollback Deployment; (6) khi schema/message/state mới không tương thích v1; (7) tránh mất hoặc xử lý trùng tác vụ; (8) EndpointSlice và dataplane cần thời gian đồng bộ, kết nối cũ có thể tồn tại; (9) xác nhận dữ liệu tương thích, revision/artifact cũ và khả năng phục hồi; (10) toàn bộ Pod mới khỏe, candidate test và nghiệp vụ đạt, public route trỏ đúng, metric ổn định theo cửa sổ soak.

---

**Nguyên tắc vận hành:** Recreate chỉ nên bắt đầu sau khi đã chuẩn bị cửa sổ downtime, maintenance gate, artifact phục hồi và điều kiện dữ liệu. Giữ public traffic đóng trong lúc thay Pod và kiểm chứng candidate; chỉ mở lại khi có bằng chứng rằng phiên bản mới khỏe, đúng chức năng và có thể vận hành an toàn.
