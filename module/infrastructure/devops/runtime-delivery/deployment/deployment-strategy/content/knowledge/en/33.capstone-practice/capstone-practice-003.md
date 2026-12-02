# Thực hiện Rolling Update dưới tải và đo lỗi khi thay từng lô

## 1. Mục tiêu của bài thực hành

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Bài capstone này yêu cầu triển khai một phiên bản mới của orders-api bằng Rolling Update trong khi hệ thống vẫn nhận tải. Người học phải quan sát từng đợt thay Pod, đo request lỗi và latency, liên hệ biến động với Pod cũ/mới, xác định ảnh hưởng của capacity và quyết định tiếp tục, tạm dừng hoặc rollback.

Một lần rollout thành công về mặt Kubernetes chỉ chứng minh Deployment controller đã đạt trạng thái mong muốn. Nó chưa chứng minh người dùng không gặp lỗi. Ví dụ, tất cả Pod mới có thể Ready nhưng database connection pool bị cạn, request p99 tăng, một số tenant gặp lỗi hoặc các kết nối đang mở bị ngắt khi Pod cũ kết thúc.

Vì vậy bài thực hành đo đồng thời ba lớp:

1. **Rollout mechanics:** Pod nào được tạo, Pod nào Ready/Available, Pod nào bị terminate và thời gian mỗi đợt thay thế.
2. **Service behavior:** request rate, 4xx/5xx, timeout, p95/p99 latency, business success và kết nối đang hoạt động.
3. **System capacity:** CPU, memory, database connections, queue lag, node capacity và số replica sẵn sàng.

Sau bài học, người học có thể:

- Chuẩn bị baseline trước rollout.
- Tạo tải ổn định và tải tăng đột biến có kiểm soát.
- Cấu hình maxSurge, maxUnavailable và minReadySeconds theo capacity.
- Thực hiện Rolling Update trong khi request vẫn chạy.
- Đo lỗi theo từng đợt Pod replacement.
- Phân biệt lỗi do startup, readiness, connection draining, dependency và thiếu capacity.
- Dừng rollout khi vượt guardrail.
- Rollback Deployment và xác minh service phục hồi.
- Viết báo cáo dựa trên timestamp, metric và bằng chứng.

## 2. Kịch bản và kiến trúc lab

### 2.1. Dịch vụ mẫu

Dùng một service HTTP tên orders-api với sáu replica. V1 đang phục vụ request đọc dữ liệu đơn hàng thử nghiệm. V2 có thay đổi nhỏ có thể quan sát được như version header hoặc response metadata; logic nghiệp vụ và database schema vẫn tương thích trong bài lab.

Không dùng dữ liệu khách hàng thật. Endpoint tải nên đọc dữ liệu synthetic hoặc thực hiện một thao tác không tạo giao dịch tài chính hay side effect thật.

Các thành phần:

- Kubernetes Deployment orders-api.
- Service nội bộ phân phối request tới Pod Ready.
- Image V1 và V2 được pin bằng digest.
- Startup, readiness và liveness probes.
- Prometheus hoặc hệ thống metric tương đương.
- Dashboard theo version/Pod.
- k6 hoặc load generator tương đương.
- Database thử nghiệm và một dependency mô phỏng nếu cần.
- Terminal để quan sát Pod, ReplicaSet, Event và rollout history.

### 2.2. Sơ đồ luồng

~~~mermaid
flowchart LR
    L["k6 load generator"] --> S["Kubernetes Service"]
    S --> P1["orders-api V1 Pod"]
    S --> P2["orders-api V1 Pod"]
    S --> P3["orders-api V1 Pod"]
    S --> P4["orders-api V1 Pod"]
    S --> P5["orders-api V1 Pod"]
    S --> P6["orders-api V1 Pod"]
    P1 --> D["Test database"]
    P2 --> D
    P3 --> D
    P4 --> D
    P5 --> D
    P6 --> D
    M["Prometheus / dashboards"] -.-> P1
    M -.-> P2
    M -.-> P3
    M -.-> P4
    M -.-> P5
    M -.-> P6
    C["Deployment controller"] --> R["RollingUpdate ReplicaSets"]
    R --> P1
    R --> P2
    R --> P3
    R --> P4
    R --> P5
    R --> P6
~~~

Trong rollout, Service tiếp tục chọn các endpoint Ready. Pod mới chỉ được đưa vào endpoint phục vụ sau khi readiness probe thành công. Pod cũ được loại khỏi traffic khi bị terminate và EndpointSlice cập nhật trạng thái tương ứng.

### 2.3. Giả định của bài lab

- Desired replicas: 6.
- Mỗi Pod có capacity an toàn đã được đo trước.
- Node pool có đủ tài nguyên để tạo ít nhất một Pod surge.
- V1 và V2 đọc/ghi cùng schema tương thích.
- Load generator ở ngoài Pod được rollout.
- Dashboard có thể phân biệt request theo version.
- Không có autoscaler hoặc controller khác tự thay đổi replicas ngoài kịch bản đã định.

Nếu HPA đang hoạt động, cần ghi nhận cấu hình và quan sát replica count do HPA điều khiển. Để phép thử dễ diễn giải, có thể tạm dùng số replica cố định trong môi trường lab hoặc chủ động đưa HPA vào một kịch bản riêng.

## 3. An toàn trước khi bắt đầu

Chỉ chạy bài thực hành trên cluster và endpoint thử nghiệm mà người học được phép kiểm soát. Không tạo tải lớn lên production hoặc dịch vụ bên ngoài không thuộc phạm vi.

Trước khi chạy:

- Xác nhận namespace và context Kubernetes đúng.
- Xác nhận image registry là registry thử nghiệm.
- Xác nhận database chỉ chứa dữ liệu lab.
- Xác nhận load generator có giới hạn request rate.
- Đặt ngưỡng dừng khi error rate hoặc latency vượt mức.
- Kiểm tra quota và capacity của node.
- Lưu manifest V1 và digest V1 để rollback.
- Không chạy migration destructive trong bài này.
- Không dùng endpoint tạo payment, gửi email hoặc webhook thật.

Các lệnh kiểm tra context:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespace
kubectl get deployment orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
~~~

Nếu namespace trong lab không phải production, thay giá trị production trong các lệnh bằng namespace được cấp. Không chạy lệnh cho tới khi đã xác minh context và namespace.

## 4. Hiểu batch trong Rolling Update

### 4.1. maxSurge và maxUnavailable

Với desired replicas là N:

- maxSurge là số Pod vượt quá N mà Deployment có thể tạo trong rollout.
- maxUnavailable là số Pod Available có thể thiếu so với N trong rollout.
- minReadySeconds là thời gian Pod phải giữ trạng thái Ready liên tục trước khi được Deployment tính Available.

Ví dụ N=6, maxSurge=1, maxUnavailable=0:

- Deployment tạo tối đa một Pod mới vượt desired replicas.
- Pod mới phải qua readiness và giữ Ready đủ minReadySeconds.
- Sau khi Pod mới Available, Deployment có thể terminate một Pod cũ.
- Quá trình lặp lại cho tới khi tất cả Pod chạy image mới.

Trong bài này, một đợt thay thế một Pod được xem là một batch/wave. Nếu maxSurge=2, một wave có thể có tối đa hai Pod mới được tạo thêm cùng lúc; số request và lỗi trong wave đó cần được phân tích theo cả hai Pod.

### 4.2. Batch size không phải tỷ lệ traffic

maxSurge=1 không có nghĩa candidate nhận 1% traffic. Nó chỉ giới hạn số Pod vượt desired replicas trong quá trình rollout. Traffic phụ thuộc số endpoint Ready, request distribution, connection reuse, session affinity và hành vi của load balancer.

### 4.3. Tại sao chọn một Pod mỗi wave?

Một Pod mỗi wave giúp quan sát rõ:

- Thời điểm Pod mới được schedule.
- Thời gian image pull và startup.
- Thời điểm readiness thành công.
- Thời điểm Pod trở thành Available.
- Thời điểm Pod cũ bắt đầu terminate.
- Error/latency trong cửa sổ đó.

Đổi lại, rollout có thể kéo dài hơn so với thay nhiều Pod song song. Với bài capstone, khả năng phân tích từng wave quan trọng hơn tốc độ hoàn tất.

### 4.4. Native Deployment không tự đánh giá business metric

Kubernetes Deployment controller dùng readiness, availability và tiến độ rollout để điều phối Pod. Nó không tự biết p99 latency, payment success hay error budget của ứng dụng.

minReadySeconds chỉ yêu cầu Pod giữ Ready liên tục trong một khoảng thời gian; nó không thay thế một metric gate tùy chỉnh. Muốn dừng theo Prometheus/business metric cần người vận hành, automation bên ngoài hoặc progressive delivery controller có analysis step.

## 5. Capacity planning trước rollout

### 5.1. Tính capacity tối thiểu

Giả sử:

- N là số replica mong muốn.
- U là số replica có thể unavailable.
- C là throughput an toàn của một Pod.
- R là peak request rate.
- H là headroom cần giữ.

Capacity khả dụng sơ bộ:

~~~text
available_capacity = (N - U) × C
required_capacity = R / (1 - H)
~~~

Điều kiện an toàn:

~~~text
available_capacity >= required_capacity
~~~

Đây là mô hình gần đúng. Request có độ phức tạp khác nhau, Pod không luôn có throughput đồng nhất và dependency có thể trở thành bottleneck trước CPU.

### 5.2. Ví dụ tính capacity

Giả sử:

- 6 Pod.
- Một Pod xử lý an toàn 40 request/giây trong SLO.
- Peak traffic 180 request/giây.
- Cần giữ 20% headroom.

Capacity mục tiêu:

~~~text
required_capacity = 180 / (1 - 0.20) = 225 rps
~~~

Nếu cho phép một Pod unavailable:

~~~text
available_capacity = (6 - 1) × 40 = 200 rps
~~~

200 rps thấp hơn mục tiêu 225 rps. Vì vậy cấu hình maxUnavailable=0 phù hợp hơn cho kịch bản này, với điều kiện cluster có thể cấp thêm một Pod surge.

### 5.3. Tài nguyên cho surge

Với 6 replica và maxSurge=1, cluster cần đủ CPU/memory để chạy tạm thời ít nhất 7 Pod. Cần tính thêm:

- Pod cũ đang Terminating nhưng process chưa thoát.
- Image pull và unpack.
- Init container.
- Sidecar.
- DaemonSet overhead.
- Node allocatable sau system reservation.
- Pod affinity/anti-affinity và topology spread.
- PVC attach hoặc quota network/IP.

Nếu Pod mới Pending vì thiếu tài nguyên, maxUnavailable=0 giữ Pod cũ phục vụ nhưng rollout không tiến triển. Đó là một trạng thái an toàn hơn việc xóa Pod cũ trước khi Pod mới sẵn sàng, nhưng vẫn cần giải quyết capacity.

### 5.4. Database connection budget

Nếu mỗi Pod có pool tối đa 20 connection:

~~~text
6 Pod × 20 = 120 connections
7 Pod × 20 = 140 connections
~~~

Trong surge, database có thể nhận thêm connection. Nếu database chỉ còn headroom 10 connection, việc tăng một Pod có thể làm cạn pool dù CPU của Kubernetes vẫn thấp.

Giảm pool size, dùng connection proxy hoặc điều chỉnh surge theo database capacity. Không chỉ nhìn CPU để kết luận cluster còn đủ tài nguyên.

## 6. Cấu hình Deployment cho V1

Manifest sau minh họa sáu replica, thay một Pod mỗi wave, giữ đủ số Pod Available và có thời gian kiểm tra ổn định ngắn trước khi Pod được tính Available.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/version: v1
    spec:
      terminationGracePeriodSeconds: 45
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_V1_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Thay digest giả bằng digest thật của image đã được build và scan trong lab. Không dùng mutable tag latest cho phép đo có thể tái lập.

### 6.1. Ý nghĩa của các probe

- Startup probe cho ứng dụng thời gian khởi động. Trong khi startup probe chưa thành công, liveness và readiness chưa được dùng để đánh giá container theo cách thông thường.
- Readiness probe quyết định Pod có đủ điều kiện nhận traffic qua Service hay không.
- Liveness probe phát hiện process không còn hoạt động đúng và có thể khiến kubelet restart container.

Readiness không nên chỉ kiểm tra process tồn tại. Nó phải phản ánh khả năng phục vụ request theo contract đã chọn. Tuy nhiên, nếu readiness kiểm tra một dependency tạm thời bị lỗi và tất cả Pod cùng fail readiness, toàn bộ service có thể bị loại khỏi endpoint. Cần thiết kế dependency check có chủ đích.

Không đưa mọi dependency check vào liveness. Database chậm không nhất thiết có nghĩa process cần restart; restart hàng loạt có thể làm sự cố nặng hơn.

### 6.2. Graceful termination

Khi Pod cũ bị thay:

1. Pod được đánh dấu Terminating.
2. EndpointSlice và data plane cập nhật trạng thái endpoint.
3. preStop hook chạy.
4. Container nhận tín hiệu kết thúc theo lifecycle.
5. Ứng dụng ngừng nhận request mới và drain request/connection đang chạy.
6. Container phải kết thúc trước terminationGracePeriodSeconds.

Ví dụ preStop sleep 10 giây chỉ là khoảng đệm cho propagation; nó không tự triển khai graceful shutdown. Ứng dụng phải xử lý SIGTERM, ngừng accept request mới và chờ request đang chạy trong giới hạn grace period.

Thời gian drain cần phù hợp với timeout của gateway, load balancer và client. Nếu request có thể chạy 60 giây nhưng grace period chỉ 15 giây, request dài vẫn có thể bị ngắt.

### 6.3. PodDisruptionBudget không thay thế RollingUpdate settings

PDB chủ yếu giới hạn voluntary disruptions thông qua eviction API, ví dụ drain node. PDB không thay thế maxUnavailable/maxSurge của Deployment controller trong rolling update. Cần cấu hình rollout strategy đúng với capacity; không dựa vào PDB để bảo đảm rollout luôn giữ đủ replica.

## 7. Service và endpoint routing

Service cần chọn đúng Pod bằng label ổn định, ví dụ app=orders-api. Không đưa version vào selector nếu mục tiêu là Service tiếp tục phục vụ cả Pod V1 và V2 trong cùng Rolling Update.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Version label được giữ trên Pod để metric và log có thể phân biệt V1/V2. Selector Service chỉ dùng label app chung.

Kiểm tra EndpointSlice để xác minh endpoint Ready:

~~~bash
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o wide
~~~

Không chỉ kiểm tra Pod Ready; cần xác minh endpoint thực sự được publish và gateway/load balancer có thể kết nối tới Pod.

## 8. Chuẩn bị quan sát và dữ liệu đo

### 8.1. Metric ứng dụng

Ứng dụng nên xuất metric có thể phân biệt version:

- Tổng request theo service, version và status code.
- Request duration histogram theo service/version.
- Request in-flight hoặc active connections nếu có.
- Business operation success/failure.
- Dependency request duration/error.
- Database connection pool active/idle/wait.
- Graceful shutdown và request drain duration.

Tên metric có thể khác nhau theo framework. Ví dụ dùng các tên khái niệm:

~~~text
http_server_requests_total{service,version,status}
http_server_request_duration_seconds_bucket{service,version,le}
orders_operation_total{service,version,result}
db_pool_connections{service,version,state}
~~~

Không gắn user ID, order ID hoặc request ID làm metric label vì cardinality có thể tăng rất lớn. Dùng trace/log có quyền truy cập phù hợp cho phân tích từng request.

### 8.2. Metric Kubernetes

Theo dõi:

- Desired/updated/ready/available replicas.
- Pod Pending, ContainerCreating, Running, Terminating.
- Restart count.
- Probe failure.
- CPU/memory usage và throttling.
- Node allocatable/available.
- Pod scheduling failure.
- EndpointSlice ready/not-ready endpoints.
- Deployment rollout progress.

### 8.3. Metric dependency

Theo dõi database và dependency:

- Active/max connections.
- Connection acquisition wait.
- Query p95/p99.
- Lock wait/deadlock.
- Replication lag nếu có.
- Queue age/consumer lag.
- Downstream error/timeout.
- Rate limit hoặc throttling.

Một rollout có thể không làm CPU tăng nhưng làm database connection count vượt ngưỡng. Metric cần đủ rộng để thấy bottleneck.

### 8.4. Timestamp và correlation

Tất cả mốc thời gian trong báo cáo nên dùng UTC hoặc ghi rõ timezone. Mỗi wave cần ghi:

- Release ID.
- Image digest/version.
- Deployment revision.
- Pod name cũ và mới.
- Wave number.
- Thời điểm Pod mới được tạo.
- Startup complete.
- Readiness success.
- Available transition.
- Old Pod termination start/end.
- Request error/latency trong cùng cửa sổ.

## 9. Load generator với k6

### 9.1. Chọn endpoint an toàn

Tạo hoặc chọn endpoint chỉ đọc trong lab, ví dụ /api/rollout-check. Endpoint nên trả status, version và một kết quả kiểm tra nhẹ, không tạo order hoặc side effect thật.

Nếu ứng dụng không có endpoint này, dùng một GET route thử nghiệm tương đương. Không dùng /livez làm endpoint đo business vì nó không đại diện cho luồng người dùng.

### 9.2. Script k6 constant-arrival-rate

Script sau tạo tải theo request rate cố định. Thay BASE_URL bằng URL của service lab có thể truy cập từ load generator.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';

const failedRequests = new Rate('rollout_failed_requests');

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 50),
      timeUnit: '1s',
      duration: __ENV.DURATION || '20m',
      preAllocatedVUs: 30,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    rollout_failed_requests: ['rate<0.01'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(baseUrl + '/api/rollout-check', {
    timeout: '3s',
    tags: { test: 'rolling-update' },
  });

  const ok = check(response, {
    'status is 200': (r) => r.status === 200,
    'version header exists': (r) => Boolean(r.headers['X-App-Version']),
  });

  failedRequests.add(!ok);
}
~~~

### 9.3. Chọn request rate

Không bắt đầu bằng tải tối đa. Chạy baseline ở khoảng 60–70% throughput an toàn đã đo được, sau đó mới tăng tải trong một kịch bản riêng.

Các biến môi trường ví dụ:

~~~bash
BASE_URL=http://orders-api.production.svc.cluster.local
RATE=50
DURATION=20m
~~~

Trên Windows PowerShell, có thể đặt biến môi trường theo cú pháp của PowerShell hoặc truyền qua file cấu hình k6. Đảm bảo load generator chạy ở nơi có DNS/network tới service.

### 9.4. Kiểm tra load generator

Nếu k6 báo dropped_iterations hoặc phải tăng VU liên tục, load generator có thể không tạo được request rate mong muốn. Khi đó phép đo không còn đại diện cho arrival rate đã định.

Ghi lại:

- Configured rate.
- Actual iterations/request rate.
- Dropped iterations.
- VU usage.
- Generator CPU/network.
- Error và duration từ client.

Không quy lỗi do load generator cho service.

### 9.5. Phân biệt loại lỗi

Trong lab, có thể phân loại:

- 5xx: lỗi server.
- Timeout: request không hoàn tất trong deadline.
- 429: throttling/rate limit.
- 4xx nghiệp vụ: cần xác định là expected hay regression.
- Connection reset/refused: có thể liên quan Pod termination, endpoint propagation hoặc network.
- Dropped iteration: generator không gửi được tải theo kế hoạch.

Không gộp mọi 4xx thành server failure nếu endpoint có thể trả 4xx hợp lệ. Đặt rule đánh giá trước khi chạy.

## 10. Định nghĩa SLO và guardrail cho bài lab

Ví dụ ngưỡng lab:

| Chỉ số | Guardrail minh họa | Hành động khi vượt |
|---|---:|---|
| HTTP 5xx ratio | dưới 1% trong cửa sổ 1 phút | Pause rollout và điều tra |
| Timeout ratio | dưới 0,5% | Kiểm tra drain/dependency |
| p95 latency | dưới 300 ms | Không tiếp tục wave |
| p99 latency | dưới 800 ms | Kiểm tra tail latency |
| Available replicas | không thấp hơn 6 | Dừng rollout, kiểm tra readiness |
| Database connections | dưới 80% giới hạn | Giảm surge/pool hoặc tải |
| Restart count | không tăng bất thường | Kiểm tra probe và crash |
| Queue age | dưới SLA lab | Kiểm tra dependency/consumer |

Đây là ngưỡng ví dụ, không phải SLO phổ quát. Điều chỉnh theo baseline, workload và service objective. Cần có hard stop cho lỗi dữ liệu, authorization hoặc business correctness ngay cả khi error rate tổng thấp.

### 10.1. Error ratio

Công thức:

~~~text
error_ratio =
  failed_requests / total_requests
~~~

Tỷ lệ lỗi theo wave:

~~~text
wave_error_ratio =
  failed_requests_during_wave / total_requests_during_wave
~~~

Delta so với baseline:

~~~text
error_delta = wave_error_ratio - baseline_error_ratio
~~~

So sánh cả tỷ lệ tuyệt đối và chênh lệch. Nếu baseline đã có 0,8% lỗi và wave có 0,9%, delta nhỏ nhưng service có thể vẫn sát SLO. Nếu baseline 0,01% và wave 0,5%, delta lớn dù chưa vượt ngưỡng 1%.

### 10.2. Cửa sổ đo

Đặt trước các cửa sổ:

- Warm-up: ổn định load generator và cache.
- Baseline: đo trước rollout.
- Per-wave: ghi thời điểm thay Pod và đo quanh từng wave.
- Post-rollout: đo sau khi tất cả Pod mới Available.
- Recovery: đo sau pause/rollback nếu có.

Không thay đổi request rate giữa baseline và rollout mà không ghi rõ. Nếu cần thử burst, chạy thành một phase riêng để so sánh công bằng.

## 11. Truy vấn Prometheus mẫu

Các tên metric bên dưới là ví dụ. Điều chỉnh label và tên metric theo instrumentation của service.

### 11.1. Tỷ lệ 5xx toàn service

~~~promql
sum(rate(http_server_requests_total{service="orders-api",status=~"5.."}[1m]))
/
clamp_min(sum(rate(http_server_requests_total{service="orders-api"}[1m])), 1)
~~~

### 11.2. Tỷ lệ 5xx theo version

~~~promql
sum by (version) (
  rate(http_server_requests_total{service="orders-api",status=~"5.."}[1m])
)
/
clamp_min(
  sum by (version) (
    rate(http_server_requests_total{service="orders-api"}[1m])
  ),
  1
)
~~~

### 11.3. p95 latency theo version

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_server_request_duration_seconds_bucket{service="orders-api"}[5m])
  )
)
~~~

### 11.4. p99 latency toàn service

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="orders-api"}[5m])
  )
)
~~~

### 11.5. Container restart

~~~promql
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="production",
    pod=~"orders-api-.*"
  }[5m])
)
~~~

### 11.6. Số Pod Ready

~~~promql
sum(
  kube_pod_status_ready{
    namespace="production",
    pod=~"orders-api-.*",
    condition="true"
  }
)
~~~

Metric Kubernetes có thể có label khác tùy kube-state-metrics version và scrape configuration. Xác minh query trả đúng tập Pod của Deployment trước khi dùng làm gate.

## 12. Thực hiện baseline trước rollout

### 12.1. Xác minh V1 ổn định

~~~bash
kubectl get deployment orders-api -n production
kubectl rollout status deployment/orders-api -n production
kubectl get pods -n production -l app=orders-api -L app.kubernetes.io/version
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
~~~

Xác nhận đủ sáu Pod Ready/Available và endpoint list có đủ backend. Kiểm tra không có Pod restart bất thường.

### 12.2. Chạy load baseline

1. Bắt đầu k6 ở request rate đã chọn.
2. Warm-up trong khoảng 2 phút.
3. Đo baseline liên tục ít nhất 10 phút.
4. Lưu error ratio, p95/p99 và throughput.
5. Lưu CPU/memory, DB connections và queue lag.
6. Ghi cấu hình k6 và thời điểm bắt đầu/kết thúc.
7. Xác nhận dropped_iterations bằng 0.

Nếu baseline đã vượt guardrail, không bắt đầu rollout. Điều tra tải, dependency hoặc cấu hình trước.

### 12.3. Baseline report

| Metric | Baseline value | Guardrail | Pass/Fail |
|---|---:|---:|---|
| Request rate |  |  |  |
| 5xx ratio |  |  |  |
| Timeout ratio |  |  |  |
| p95 latency |  |  |  |
| p99 latency |  |  |  |
| Available replicas |  | 6 |  |
| DB connections |  |  |  |
| Queue age |  |  |  |
| Dropped iterations |  | 0 |  |

## 13. Triển khai V2 bằng Rolling Update

### 13.1. Lưu lại trạng thái trước thay đổi

~~~bash
kubectl get deployment orders-api -n production -o yaml
kubectl rollout history deployment/orders-api -n production
kubectl get rs -n production -l app=orders-api
~~~

Lưu manifest đã được phê duyệt, V1 image digest và release ID vào release record. Không chỉ dựa vào tag V1 có thể bị thay đổi.

### 13.2. Cập nhật image

Dùng manifest V2 đã review và pin bằng digest:

~~~bash
kubectl apply -f orders-api-v2.yaml
~~~

Trong pipeline production, ưu tiên thay đổi qua GitOps hoặc quy trình deploy đã được kiểm soát. Lệnh apply trực tiếp chỉ dùng trong lab được cấp quyền.

### 13.3. Theo dõi rollout

~~~bash
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get pods -n production -l app=orders-api -L app.kubernetes.io/version -w
kubectl get rs -n production -l app=orders-api -w
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Đối chiếu Pod mới với ReplicaSet mới. Ghi timestamp từng transition. Không chỉ ghi thời gian tổng từ lúc apply đến khi rollout complete.

### 13.4. Nhận diện một wave

Với maxSurge=1 và maxUnavailable=0, một wave điển hình:

1. Deployment tạo một Pod V2.
2. Scheduler gán Pod vào node đủ tài nguyên.
3. Image được pull và container start.
4. Startup probe thành công.
5. Readiness probe thành công.
6. Pod giữ Ready liên tục đủ minReadySeconds.
7. Deployment tính Pod mới Available.
8. Deployment giảm một Pod V1.
9. Pod V1 được đánh dấu Terminating và drain.
10. Wave tiếp theo bắt đầu.

Trình tự thực tế có thể có độ trễ do scheduler, image pull, EndpointSlice propagation và termination. Ghi mốc quan sát thực tế thay vì giả định mỗi bước có thời gian cố định.

### 13.5. Ghi dữ liệu từng wave

Mỗi khi Pod V2 mới trở thành Available và Pod V1 tương ứng bắt đầu terminate, ghi:

- Wave number.
- Pod V2 name và node.
- Pod V1 name bị thay.
- Time startup.
- Time readiness.
- Time to Available.
- Termination/drain duration.
- Request rate.
- 5xx/timeout ratio.
- p95/p99.
- DB connection.
- Available replicas.
- Restart/probe failures.

## 14. Đo lỗi khi thay từng lô

### 14.1. Bảng timeline

| Wave | Pod mới | Pod cũ bị thay | V2 Available lúc | V1 Terminating lúc | 5xx ratio | p95 | p99 | Quyết định |
|---:|---|---|---|---|---:|---:|---:|---|
| 1 |  |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |  |
| 6 |  |  |  |  |  |  |  |  |

Với sáu replica và surge một, thường sẽ có khoảng sáu wave thay Pod. Có thể phát sinh khác biệt nếu Pod lỗi, controller retry hoặc replica count thay đổi.

### 14.2. Cửa sổ so sánh mỗi wave

Để so sánh công bằng, lấy:

- Cửa sổ ngắn trước khi wave bắt đầu.
- Cửa sổ từ lúc tạo Pod mới tới khi Pod cũ drain xong.
- Cửa sổ sau khi wave hoàn tất.

Ví dụ dùng cửa sổ 1 phút cho error ratio và 5 phút cho p95/p99. Cần bảo đảm mỗi cửa sổ có đủ request; với traffic thấp, tăng thời gian đo hoặc dùng sample count thay vì kết luận từ vài request.

### 14.3. So sánh toàn service và theo version

Toàn service cho biết user impact tổng thể. Theo version giúp xác định V1 hay V2 tạo lỗi.

Nếu V2 có 5xx cao nhưng chỉ nhận ít traffic, tổng service error ratio có thể chưa vượt ngưỡng. Ngược lại, nếu cả V1 và V2 cùng tăng latency, có thể shared dependency hoặc capacity đang bị ảnh hưởng.

### 14.4. So sánh theo Pod

Nếu metric có label Pod, kiểm tra Pod mới nào có latency/error bất thường. Nếu lỗi chỉ xuất hiện ở một node, xem xét node resource, network path, image cache hoặc node-local dependency.

Không đưa Pod name vào mọi metric nếu cardinality tăng quá lớn; có thể dùng log/trace và dashboard giới hạn theo Pod trong thời gian điều tra.

### 14.5. Ghi nhận cả lỗi không thành HTTP response

Một request có thể thất bại trước khi application xử lý:

- Connection refused.
- Connection reset.
- DNS failure.
- TLS handshake failure.
- Gateway upstream timeout.
- Client timeout.
- Load generator dropped iteration.

Cần đối chiếu metric client, gateway, application và Kubernetes để phân biệt vị trí lỗi.

## 15. Khi nào tiếp tục, pause hoặc rollback?

### 15.1. Continue

Tiếp tục wave tiếp theo khi:

- Pod mới Ready/Available.
- Available replicas không thấp hơn mục tiêu.
- Error/timeout dưới guardrail.
- p95/p99 trong SLO.
- Database connections còn headroom.
- Không có probe/restart bất thường.
- Không có business/data integrity regression.

### 15.2. Pause

Pause rollout khi:

- Error ratio tăng nhưng chưa xác định nguyên nhân.
- p99 vượt ngưỡng trong một cửa sổ.
- Pod mới Ready nhưng dependency đang quá tải.
- Database connection gần giới hạn.
- Một node thiếu capacity.
- Có restart hoặc readiness flapping.
- Metric chưa đủ sample hoặc dashboard stale.

Với Deployment native, có thể dùng:

~~~bash
kubectl rollout pause deployment/orders-api -n production
~~~

Lệnh pause ngăn Deployment controller tiếp tục tiến triển rollout theo cấu hình mới. Các thao tác Pod đang diễn ra có thể chưa dừng tức thời; kiểm tra trạng thái Pod/ReplicaSet và xác minh traffic sau khi pause. Không coi pause là rollback.

Sau khi xác định nguyên nhân và sẵn sàng tiếp tục:

~~~bash
kubectl rollout resume deployment/orders-api -n production
~~~

Nếu cần checkpoint tự động theo metric ở mỗi bước, dùng progressive delivery controller có analysis gate. Native Rolling Update không tự dừng ở mỗi Pod dựa trên Prometheus query.

### 15.3. Rollback

Rollback khi có hard failure:

- Error rate vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- Business operation sai hoặc dữ liệu bị ghi hỏng.
- V2 crash/restart liên tục.
- Pod không thể Ready trong deadline.
- Dependency bị quá tải do V2.
- Security hoặc authorization regression.
- Không thể duy trì capacity an toàn.

Lệnh rollback:

~~~bash
kubectl rollout undo deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production --timeout=10m
~~~

Nếu Deployment đang pause, cần hiểu trạng thái hiện tại và cách controller xử lý trước khi undo. Sau rollback, xác minh image digest, Pod Ready, EndpointSlice, error rate và business flow. Không chỉ dựa vào thông báo command thành công.

### 15.4. Rollback không hoàn tác dữ liệu

Nếu V2 đã ghi schema hoặc dữ liệu không tương thích V1, rollback image có thể làm ứng dụng cũ lỗi. Bài lab dùng schema tương thích để tập trung vào rollout; với migration thật cần expand-contract, backup và forward-fix plan riêng.

## 16. Quan sát Kubernetes trong khi rollout

### 16.1. Deployment

~~~bash
kubectl describe deployment orders-api -n production
kubectl get deployment orders-api -n production -o wide
kubectl rollout history deployment/orders-api -n production
~~~

Tìm:

- Updated replicas.
- Ready/Available replicas.
- Progressing/Available conditions.
- ReplicaSet mới và cũ.
- Warning event.
- Progress deadline exceeded.

### 16.2. Pod và container

~~~bash
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pod POD_NAME -n production
kubectl logs POD_NAME -n production -c app --since=10m
~~~

Thay POD_NAME bằng tên Pod thực tế. Kiểm tra:

- Pending reason.
- ImagePullBackOff.
- Startup/readiness/liveness probe.
- OOMKilled.
- Exit code.
- Termination reason.
- Node assignment.
- Container start/finish time.

### 16.3. ReplicaSet

~~~bash
kubectl get rs -n production -l app=orders-api
kubectl describe rs REPLICASET_NAME -n production
~~~

ReplicaSet cho biết số replica desired/current/ready và giúp phân biệt revision cũ/mới. Kết hợp image digest với Pod label và Deployment revision để xác nhận version.

### 16.4. EndpointSlice

~~~bash
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o yaml
~~~

Kiểm tra endpoint address và conditions ready/serving/terminating nếu API version hỗ trợ. Một Pod Running chưa chắc đã là endpoint phục vụ.

## 17. Thử nghiệm lỗi có kiểm soát

Chỉ thực hiện trong lab. Mỗi lần chỉ thay một điều kiện để có thể xác định nguyên nhân.

### 17.1. Startup chậm

Tăng thời gian startup của V2 để mô phỏng image khởi động chậm.

Quan sát:

- Pod mới lâu chuyển Ready.
- Pod cũ tiếp tục phục vụ do maxUnavailable=0.
- Rollout duration tăng.
- Nếu vượt progressDeadlineSeconds, Deployment báo rollout không tiến triển.

Không cố tình làm startup vượt ngưỡng trên môi trường production.

### 17.2. Readiness failure

Cấu hình V2 trả lỗi readiness trong một khoảng thời gian.

Quan sát:

- Pod vẫn Running nhưng NotReady.
- Pod không được đưa vào Service endpoint Ready.
- Deployment không xem Pod là Available.
- Rollout không thể tiếp tục thay Pod cũ nếu maxUnavailable=0 và surge đã dùng hết.

Khôi phục readiness endpoint và kiểm tra controller tiếp tục hay cần resume tùy trạng thái pause.

### 17.3. Graceful shutdown không đủ thời gian

Trong lab, tạo request dài hơn termination grace period để quan sát connection reset khi Pod cũ bị terminate.

Ghi:

- Request đang in-flight.
- preStop duration.
- SIGTERM handling.
- Termination grace period.
- Client error/timeout.
- Load balancer deregistration delay.

Sau đó sửa graceful shutdown và chạy lại. Không dùng sleep dài trong preStop như giải pháp duy nhất; ứng dụng phải drain request đúng cách.

### 17.4. Thiếu surge capacity

Giới hạn node resource để Pod mới Pending.

Quan sát:

- Deployment vẫn giữ Pod cũ.
- Available replicas có thể vẫn đủ.
- Rollout không tiến triển.
- Scheduler event chỉ rõ insufficient CPU/memory hoặc constraint.

Khôi phục node capacity hoặc giảm resource request chỉ sau khi xác minh workload thực tế.

### 17.5. Dependency chậm

Mô phỏng database chậm hoặc connection pool cạn.

Quan sát:

- Handler duration tăng.
- p95/p99 tăng.
- Active/waiting DB connections tăng.
- Concurrency tăng.
- Error/timeout có thể tăng ở cả V1 và V2.

Nếu cả hai version cùng lỗi, vấn đề có thể nằm ở shared dependency hoặc tải tăng do surge, không nhất thiết do code V2.

### 17.6. Lỗi chỉ ở V2

Bật một code path V2 có lỗi trong lab nhưng giữ schema tương thích.

Quan sát metric theo version. Pause rollout hoặc rollback tùy severity. Nếu V2 runtime khỏe nhưng một behavior mới có feature flag riêng, có thể tắt behavior; trong bài này cần phân biệt flag rollback với Deployment rollback.

## 18. Phân tích nguyên nhân theo dấu hiệu

| Dấu hiệu | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Pod mới Pending | Thiếu node capacity, quota hoặc scheduling constraint | Pod Events, node allocatable |
| ImagePullBackOff | Registry, secret hoặc digest sai | Pod Events, registry access |
| Pod Running nhưng NotReady | Startup/readiness contract chưa đạt | Probe logs, app logs |
| Deployment đứng yên | Pod không Available hoặc progress deadline | Deployment conditions, ReplicaSet |
| 5xx tăng khi Pod cũ terminate | Drain/connection handling không đúng | Gateway reset, SIGTERM, in-flight requests |
| p99 tăng ở cả V1 và V2 | Shared dependency/capacity | DB latency, connection pool, queue |
| Chỉ V2 có 5xx | Regression ở artifact/config mới | Metric theo version, logs/traces |
| Restart tăng | Crash, OOM hoặc liveness probe quá nhạy | Container state, memory, probe |
| 429 tăng | Rate limit hoặc downstream quota | Gateway, DB/API quota |
| Request mất nhưng app không thấy | Network/gateway/load generator | Client, ingress, EndpointSlice |
| Rollout chậm nhưng service ổn | minReadySeconds, startup hoặc batch nhỏ | Pod transition timestamps |
| Replica cũ không giảm | Pod mới chưa Available hoặc rollout paused | Deployment/ReplicaSet conditions |

## 19. So sánh nhiều cấu hình Rolling Update

Sau khi hoàn thành kịch bản an toàn, có thể chạy lại lab với cấu hình khác trong môi trường thử nghiệm.

| Cấu hình | maxSurge | maxUnavailable | Tác động dự kiến | Rủi ro |
|---|---:|---:|---|---|
| Bảo thủ | 1 | 0 | Thay từng Pod, giữ đủ Available | Chậm, cần surge capacity |
| Cân bằng | 2 | 1 | Nhiều Pod thay cùng lúc, giảm thời gian | Capacity phục vụ giảm trong wave |
| Nhanh | 3 | 1 | Thay nhanh hơn, surge lớn | Tăng tài nguyên và dependency pressure |
| Recreate | Không áp dụng | Không áp dụng | Dừng old trước khi new phục vụ | Có downtime |

Với N=6, maxSurge=2 và maxUnavailable=1, số Pod mới có thể tăng nhanh hơn nhưng service có thể chỉ còn 5 Pod Available trong một phần rollout. Tính capacity theo peak load trước khi chọn.

Không so sánh cấu hình nếu request rate, dataset, node capacity hoặc dependency state khác nhau mà không ghi lại. Mỗi lần thử nên dùng cùng baseline hoặc mô tả rõ điều kiện khác biệt.

## 20. Báo cáo kết quả capstone

Báo cáo cần có:

### 20.1. Thông tin release

- Release ID.
- Namespace/cluster context.
- V1 và V2 image digest.
- Desired replicas.
- maxSurge/maxUnavailable.
- minReadySeconds/progressDeadlineSeconds.
- Resource request/limit.
- Node pool capacity.
- HPA/PDB configuration nếu có.
- Load generator rate và duration.

### 20.2. Kết quả từng wave

Ghi bảng tại mục 14 với timestamp UTC và Pod names thực tế. Đánh dấu wave nào có error spike hoặc latency regression.

### 20.3. So sánh baseline và rollout

| Metric | Baseline | Rollout peak | Sau rollout | Ngưỡng | Kết luận |
|---|---:|---:|---:|---:|---|
| Request rate |  |  |  |  |  |
| 5xx ratio |  |  |  |  |  |
| Timeout ratio |  |  |  |  |  |
| p95 latency |  |  |  |  |  |
| p99 latency |  |  |  |  |  |
| Available replicas |  |  |  |  |  |
| CPU peak |  |  |  |  |  |
| Memory peak |  |  |  |  |  |
| DB connections |  |  |  |  |  |
| Queue age |  |  |  |  |  |
| Rollout duration |  |  |  |  |  |

### 20.4. Phân tích và quyết định

Trả lời:

- Wave nào có tác động lớn nhất?
- Error tăng ở version nào?
- Lỗi có trùng thời điểm Pod cũ terminate không?
- p99 tăng do app, DB hay gateway?
- Capacity surge có đủ không?
- Readiness có phản ánh đúng khả năng phục vụ không?
- Có request bị reset khi drain không?
- Cấu hình nào giữ SLO tốt nhất?
- Nếu chạy lại, sẽ thay đổi maxSurge, maxUnavailable hay batch strategy nào?
- Điều kiện nào khiến team dừng rollout?

Không kết luận “zero downtime” chỉ vì không quan sát thấy downtime trong một lần test. Ghi số request, thời gian, tải và độ nhạy của phép đo.

## 21. Runbook hoàn chỉnh

### Trước rollout

1. Xác nhận cluster context, namespace và release ID.
2. Xác nhận V1 đang healthy.
3. Lưu V1 digest và manifest.
4. Kiểm tra capacity cho surge.
5. Kiểm tra database connection budget.
6. Xác nhận compatibility của API/schema/event.
7. Xác minh probes và graceful shutdown.
8. Định nghĩa guardrail và người có quyền dừng.
9. Khởi động dashboard và load generator.
10. Đo baseline và xác nhận load generator không drop iteration.

### Trong rollout

1. Apply V2 theo pipeline được phê duyệt.
2. Theo dõi Deployment, ReplicaSet, Pod và EndpointSlice.
3. Ghi timestamp mỗi wave.
4. Đo error ratio, p95/p99 và business success.
5. Theo dõi database, queue, CPU/memory và restart.
6. Tiếp tục nếu guardrail đạt.
7. Pause nếu có tín hiệu bất thường.
8. Rollback nếu hard gate vi phạm.
9. Giữ log/trace và Pod metadata để điều tra.

### Sau rollout

1. Xác minh tất cả Pod dùng V2 digest.
2. Xác minh đủ Available replicas.
3. Xác minh EndpointSlice và route.
4. Tiếp tục tải sau rollout trong observation window.
5. So sánh baseline, rollout và post-rollout.
6. Kiểm tra business/data integrity.
7. Lưu report và release evidence.
8. Giữ revision cũ theo rollback window.
9. Chỉ đóng rollback window khi compatibility và recovery policy đạt.

## 22. Bài tập mở rộng

### Bài A — Tác động của batch size

Chạy ba cấu hình maxSurge 1, 2 và 3. Giữ cùng request rate, dataset và node pool. So sánh:

- Tổng rollout duration.
- Error ratio peak.
- p95/p99 peak.
- DB connection peak.
- CPU/memory peak.
- Số Pod Pending/NotReady.
- Thời gian drain.

### Bài B — Tác động của maxUnavailable

Chạy maxUnavailable=0 và maxUnavailable=1 trong môi trường có capacity đủ. Quan sát:

- Số replica Available thấp nhất.
- Throughput mỗi Pod còn lại.
- Latency khi số Pod giảm.
- Thời gian hoàn thành rollout.
- Khả năng đáp ứng peak request rate.

### Bài C — Readiness và minReadySeconds

Thay đổi readiness behavior và minReadySeconds. Xác định:

- Pod Ready sớm hơn khả năng phục vụ thật có gây lỗi không?
- minReadySeconds dài hơn có làm rollout chậm bao nhiêu?
- Nó có ngăn được lỗi xuất hiện sau 2 phút hay không?
- Vì sao cần metric gate bên ngoài?

### Bài D — Rollback khi V2 có regression

Tạo một regression có kiểm soát chỉ trong V2. Pause và rollback. Đo:

- Thời gian phát hiện.
- Thời gian quyết định.
- Thời gian từ undo tới đủ Pod V1 Available.
- Thời gian error ratio trở về baseline.
- Số request lỗi trong recovery window.

### Bài E — HPA và rollout

Bật HPA trong môi trường lab và quan sát replica count khi load tăng cùng lúc rollout. Phân biệt thay đổi do Deployment rollout với thay đổi do HPA. Xác minh HPA không làm capacity tăng vượt database budget.

## 23. Tiêu chí hoàn thành

Người học đạt capstone khi chứng minh được:

- Baseline có đủ sample và load generator không drop iteration.
- Rolling Update chạy dưới tải đã định.
- Pod mới chỉ nhận traffic sau readiness.
- Có ghi lại thời gian thay thế từng wave.
- Đo được 5xx, timeout, p95/p99 và business outcome.
- Có phân tích theo version hoặc Pod.
- Có kiểm tra capacity, DB connections và dependency.
- Biết phân biệt Pod Ready với Deployment Available.
- Có pause/rollback runbook và đã diễn tập ít nhất một tình huống.
- Sau rollout, service đạt guardrail trong observation window.
- Có báo cáo chứa dữ liệu, timeline, nguyên nhân và khuyến nghị.

Không đánh dấu hoàn thành nếu chỉ chạy kubectl rollout status thành công mà không có load measurement hoặc không ghi lại lỗi theo từng wave.

## 24. Checklist cuối bài

- [ ] Đúng cluster context và namespace thử nghiệm.
- [ ] V1 image digest và manifest được lưu.
- [ ] V2 image digest bất biến và đã xác minh.
- [ ] Sáu replica V1 healthy trước rollout.
- [ ] maxSurge/maxUnavailable phù hợp capacity.
- [ ] Node pool có đủ surge resource.
- [ ] Database connection budget tính cả Pod surge.
- [ ] Startup/readiness/liveness probe có semantics đúng.
- [ ] Graceful shutdown và termination grace period được kiểm tra.
- [ ] Service selector không vô tình loại version mới/cũ.
- [ ] Load generator tạo được request rate mục tiêu.
- [ ] Baseline được đo trước rollout.
- [ ] Error và latency được đo theo wave.
- [ ] Metric phân biệt version/Pod.
- [ ] EndpointSlice được xác minh.
- [ ] Có guardrail Continue/Pause/Rollback.
- [ ] Có thử ít nhất một failure scenario.
- [ ] Rollback đã được thực hiện và xác minh.
- [ ] Database/schema compatibility được xác nhận.
- [ ] Post-rollout observation window đạt.
- [ ] Báo cáo có timestamp, số liệu và kết luận.

## 25. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích vì sao Rolling Update vẫn có thể gây lỗi dù không chủ động dừng toàn bộ service. Người học cần chứng minh bằng timeline và metric rằng mỗi wave thay Pod không làm capacity tụt dưới ngưỡng, Pod mới chỉ nhận traffic sau readiness và Pod cũ được drain đúng cách.

**Sai lầm cần tránh:** chọn maxSurge/maxUnavailable mà không tính capacity; coi maxSurge là traffic percentage; chỉ nhìn Deployment Available; dùng liveness để kiểm tra mọi dependency; giả định preStop tự drain request; không đo load generator dropped iterations; gộp 4xx và 5xx thành một loại lỗi; bỏ qua database connection surge; và rollback image mà không kiểm tra data compatibility.

Kết quả cuối cùng là một bản phát hành Rolling Update có thể giải thích và kiểm chứng: từng đợt thay Pod có timestamp, tải và error measurement; capacity được duy trì theo SLO; lỗi được phân loại theo version và dependency; quyết định tiếp tục, pause hoặc rollback dựa trên bằng chứng thực tế.

