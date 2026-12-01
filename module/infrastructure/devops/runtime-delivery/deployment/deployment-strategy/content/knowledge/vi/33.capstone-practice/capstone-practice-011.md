# Mô phỏng lỗi rollout, thu thập bằng chứng và xác nhận phục hồi

## 1. Mục tiêu capstone

Capstone này đặt người học vào vai đội on-call khi một release bắt đầu gây lỗi trong lúc rollout. Nhiệm vụ là tạo một sự cố có kiểm soát trong môi trường lab, phát hiện dấu hiệu bất thường, dừng việc mở rộng release, thu thập bằng chứng, xác định nguyên nhân, khôi phục phiên bản an toàn và chứng minh dịch vụ đã phục hồi.

Trọng tâm của bài là quy trình điều tra và bằng chứng. Người học cần trả lời được ba câu hỏi:

1. **Điều gì đã xảy ra?** Dựng timeline từ change, deployment, traffic, health, logs, metrics và audit events.
2. **Vì sao xảy ra?** Phân biệt symptom, trigger, root cause và contributing factors; kiểm tra giả thuyết bằng evidence.
3. **Đã phục hồi thật chưa?** Xác minh workload, routing, SLO, business flow, database và queue sau khi rollback hoặc sửa lỗi.

Sau capstone, người học có thể:

- Tổ chức một incident simulation an toàn và có phạm vi giới hạn.
- Thu thập trạng thái trước/sau rollout, logs, events, metrics, traces và audit records.
- Dùng release ID, artifact digest, Pod UID, request ID và correlation ID để liên kết bằng chứng.
- Phân biệt readiness failure với business failure mà health check không phát hiện.
- Pause rollout, quyết định rollback và kiểm tra tính tương thích dữ liệu.
- Xác nhận recovery bằng nhiều lớp kiểm tra thay vì chỉ nhìn Pod Ready.
- Viết incident report có timeline, nguyên nhân, impact và corrective actions.

## 2. Bối cảnh sự cố mô phỏng

Một service Orders API chạy ba replicas trên Kubernetes. Đội phát hành một phiên bản mới bằng Rolling Update. Pod candidate vượt qua readiness probe, nhưng endpoint nghiệp vụ trả lỗi vì dependency giả lập không sẵn sàng. Một phần request bắt đầu tới candidate và nhận HTTP 503.

| Thuộc tính | Giá trị lab |
| --- | --- |
| Service | orders-api |
| Namespace | rollout-lab |
| Stable release | v1.0.0 |
| Candidate release | v2.0.0 |
| Replicas mong muốn | 3 |
| Deployment strategy | RollingUpdate |
| maxSurge | 1 |
| maxUnavailable | 0 |
| minReadySeconds | 60 giây |
| progressDeadlineSeconds | 600 giây |
| Fault injection | Business endpoint trả 503; readiness vẫn trả 200 |
| Traffic | Synthetic requests trong namespace lab |
| Recovery target | Quay lại v1.0.0 và xác minh business endpoint trả 200 |

Các giá trị này chỉ dùng trong lab. Không áp dụng manifest hoặc fault injection lên production. Nếu tổ chức có cluster dùng chung, tạo namespace và service account riêng, giới hạn network policy và chỉ gửi synthetic traffic.

### 2.1. Vì sao chọn lỗi business nhưng readiness vẫn pass?

Readiness probe thường kiểm tra process có thể nhận traffic hay không. Nó không nhất thiết xác minh mọi nghiệp vụ hoặc dependency. Trong bài này:

- Liveness trả 200 vì process vẫn hoạt động.
- Readiness trả 200 vì HTTP server đã sẵn sàng.
- Endpoint /orders trả 503 vì fault flag mô phỏng dependency lỗi.

Khi đó candidate có thể được đưa vào Service endpoints và nhận traffic dù nghiệp vụ không thành công. Đây là tình huống giúp người học thấy giới hạn của health check và vai trò của synthetic/business verification.

## 3. Kiến trúc lab và luồng sự cố

~~~mermaid
flowchart TD
    U[Synthetic traffic generator] --> S[orders-api Service]
    S --> P1[Stable Pod v1.0.0]
    S --> P2[Stable Pod v1.0.0]
    S --> P3[Stable Pod v1.0.0]
    S --> C[Candidate Pod v2.0.0]
    C -->|Readiness 200| E[EndpointSlice includes candidate]
    C -->|Orders request 503| M[Metrics and structured logs]
    P1 -->|Orders request 200| M
    P2 --> M
    P3 --> M
    M --> D[Incident diagnosis]
    D --> R[Rollback to v1.0.0]
    R --> V[Recovery verification]
~~~

Rolling Update được cấu hình maxUnavailable bằng 0 để giữ các Pod stable trong lúc candidate chưa được Deployment controller xem là Available. minReadySeconds tạo một khoảng quan sát trước khi controller tiếp tục thay Pod cũ. Trong thời gian này, candidate đã Ready nên Service có thể gửi synthetic traffic tới candidate.

Đây là lab có chủ đích để quan sát mixed-version traffic. Kết quả phụ thuộc phiên bản Kubernetes, controller timing và cấu hình cụ thể; hãy kiểm tra trạng thái thực tế bằng Pod conditions, EndpointSlice và Deployment status.

## 4. Quy tắc an toàn và phạm vi

Trước khi bắt đầu:

- Chỉ chạy trong kind, minikube hoặc namespace lab được cấp riêng.
- Không trỏ load generator tới endpoint production.
- Không dùng dữ liệu khách hàng hoặc credential thật.
- Dùng image lab tự build hoặc registry test được phép.
- Fault flag chỉ bật trong namespace lab và phải được gỡ sau bài tập.
- Không chạy lệnh delete namespace/cluster nếu môi trường có workload khác.
- Ghi lại context và namespace trước mọi lệnh thay đổi.
- Có stable manifest và cách rollback trước khi inject lỗi.

Nếu không có quyền tạo cluster, có thể dùng namespace lab trong cluster đào tạo với quota và RBAC giới hạn. Người học phải xác minh target trước khi chạy lệnh.

## 5. Chuẩn bị ứng dụng lab có thể tạo lỗi

Ứng dụng mẫu dùng Node.js HTTP server và không gọi dependency thật. Hai biến môi trường điều khiển fault:

- SIMULATE_BUSINESS_FAILURE=true: /orders trả 503 nhưng readiness vẫn pass.
- SIMULATE_READINESS_FAILURE=true: readiness trả 503 để mô phỏng candidate không được đưa vào endpoint bình thường.

~~~javascript
const http = require("node:http");
const crypto = require("node:crypto");

const version = process.env.APP_VERSION || "v1.0.0";
const businessFailure = process.env.SIMULATE_BUSINESS_FAILURE === "true";
const readinessFailure = process.env.SIMULATE_READINESS_FAILURE === "true";
let requests = 0;
let errors = 0;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");
  const requestId = req.headers["x-request-id"] || crypto.randomUUID();
  const path = url.pathname;
  res.setHeader("x-release-version", version);
  res.setHeader("x-request-id", requestId);

  if (path === "/health/live") {
    res.writeHead(200, { "content-type": "text/plain" });
    return res.end("live");
  }

  if (path === "/health/ready") {
    const status = readinessFailure ? 503 : 200;
    res.writeHead(status, { "content-type": "text/plain" });
    return res.end(readinessFailure ? "dependency initialization failed" : "ready");
  }

  if (path === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    return res.end(JSON.stringify({ version: version }));
  }

  if (path === "/metrics") {
    res.writeHead(200, { "content-type": "text/plain; version=0.0.4" });
    return res.end(
      "rollout_requests_total{version=\"" + version + "\"} " + requests + "\n" +
      "rollout_errors_total{version=\"" + version + "\"} " + errors + "\n"
    );
  }

  if (path === "/orders") {
    requests += 1;
    const status = businessFailure ? 503 : 200;
    if (status >= 500) errors += 1;
    console.log(JSON.stringify({
      timestamp: new Date().toISOString(),
      requestId: requestId,
      version: version,
      route: path,
      status: status,
      simulatedDependencyFailure: businessFailure
    }));
    res.writeHead(status, { "content-type": "application/json" });
    return res.end(JSON.stringify({
      ok: status === 200,
      version: version,
      requestId: requestId,
      error: businessFailure ? "simulated dependency unavailable" : null
    }));
  }

  res.writeHead(404, { "content-type": "text/plain" });
  res.end("not found");
});

server.listen(8080, "0.0.0.0");

function shutdown() {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10000).unref();
}
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
~~~

Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY server.js /app/server.js
ENV PORT=8080
EXPOSE 8080
USER node
CMD ["node", "/app/server.js"]
~~~

Ứng dụng chỉ mô phỏng lỗi nghiệp vụ; nó không thực hiện order, payment hoặc ghi dữ liệu. Trong hệ thống thật, chỉ chạy fault injection qua công cụ chaos đã được phê duyệt và có blast-radius guardrail.

## 6. Build image và chuẩn bị cluster

Tạo thư mục lab chứa server.js và Dockerfile, sau đó build:

~~~bash
docker build -t orders-lab:1.0.0 .
~~~

Với kind:

~~~bash
kind create cluster --name rollout-lab
kind load docker-image orders-lab:1.0.0 --name rollout-lab
kubectl config use-context kind-rollout-lab
~~~

Với minikube:

~~~bash
minikube start
minikube image load orders-lab:1.0.0
kubectl config use-context minikube
~~~

Nếu dùng registry test, push image và thay image reference trong manifest. Không dùng image tag có thể thay đổi mà không ghi digest.

Tạo namespace:

~~~bash
kubectl create namespace rollout-lab
kubectl config current-context
kubectl get namespace rollout-lab
~~~

Trước khi tiếp tục, xác nhận context đúng cluster lab. Ghi context, Kubernetes version và thời điểm bắt đầu vào evidence record.

## 7. Deploy baseline stable release

Tạo file orders-api.yaml:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: rollout-lab
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 60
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
        release: v1-0-0
    spec:
      terminationGracePeriodSeconds: 10
      containers:
        - name: orders-api
          image: orders-lab:1.0.0
          imagePullPolicy: IfNotPresent
          env:
            - name: APP_VERSION
              value: v1.0.0
            - name: SIMULATE_BUSINESS_FAILURE
              value: "false"
            - name: SIMULATE_READINESS_FAILURE
              value: "false"
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Áp dụng và chờ baseline:

~~~bash
kubectl apply -f orders-api.yaml
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=120s
kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl get service,endpointslice -n rollout-lab
~~~

Xác nhận 3/3 replicas Available, tất cả Pod dùng release v1-0-0 và Service có endpoints Ready. Nếu baseline chưa ổn định, không inject fault.

## 8. Kiểm tra baseline và lưu evidence trước rollout

Thu thập snapshot trước thay đổi:

~~~bash
kubectl get deployment orders-api -n rollout-lab -o yaml
kubectl get replicasets -n rollout-lab -l app=orders-api -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
kubectl rollout history deployment/orders-api -n rollout-lab
kubectl get events -n rollout-lab --sort-by=.metadata.creationTimestamp
~~~

Chạy baseline request từ một Pod test:

~~~bash
kubectl run baseline-check -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'for i in 1 2 3 4 5; do curl -sS http://orders-api/orders; done'
~~~

Baseline cần cho thấy HTTP 200 và version v1.0.0. Lưu kết quả, thời gian UTC, request ID và Pod/Deployment revision. Ghi rõ đây là synthetic traffic.

## 9. Ghi nhận release metadata và change record

Trước khi inject fault, lập một change record:

| Trường | Giá trị cần ghi |
| --- | --- |
| Incident/Exercise ID | ID duy nhất của bài lab |
| Change ID | ID thay đổi mô phỏng |
| Service/namespace | orders-api / rollout-lab |
| Stable release | v1.0.0 |
| Candidate release | v2.0.0 |
| Image digest | Digest của image lab |
| Config revision | Revision có fault flag |
| Deployment revision | Revision number của Deployment |
| Actor | Người thực hiện lệnh lab |
| Started at | UTC timestamp |
| Rollback target | Deployment revision stable |

Trong môi trường thực tế, release identity phải gồm artifact digest và config revision. Chỉ ghi tag v2.0.0 là chưa đủ để tái tạo chính xác release.

## 10. Inject business failure và dừng promotion

Candidate sẽ pass readiness nhưng làm endpoint /orders trả 503. Cập nhật Pod template:

~~~bash
kubectl patch deployment orders-api -n rollout-lab --type=strategic -p '{"spec":{"template":{"metadata":{"labels":{"release":"v2-0-0"}},"spec":{"containers":[{"name":"orders-api","env":[{"name":"APP_VERSION","value":"v2.0.0"},{"name":"SIMULATE_BUSINESS_FAILURE","value":"true"},{"name":"SIMULATE_READINESS_FAILURE","value":"false"}]}]}}}}'
~~~

Chờ Pod candidate Ready:

~~~bash
kubectl wait --for=condition=Ready pod -l app=orders-api,release=v2-0-0 -n rollout-lab --timeout=120s
~~~

Ngay khi candidate Ready, pause rollout:

~~~bash
kubectl rollout pause deployment/orders-api -n rollout-lab
kubectl get deployment orders-api -n rollout-lab -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
~~~

Pause là containment để ngăn controller tiếp tục mở rộng rollout trong lúc điều tra. Nó không ngắt traffic tới Pod candidate đang Ready; Service vẫn có thể gửi request tới candidate. Ghi thời điểm pause và actor.

minReadySeconds của lab là 60 giây. Hãy pause ngay sau khi lệnh wait xác nhận candidate Ready để giữ cửa sổ quan sát trước khi controller xem Pod là Available và tiếp tục scale down stable. Nếu stable replicas đã giảm, ghi nhận trạng thái đó và khôi phục baseline trước khi chạy lại bài.

Nếu không tìm thấy candidate Pod hoặc Pod không Ready, không tiếp tục giả định sự cố business đã được tạo. Thu thập Pod events/logs và phân loại đây là readiness/startup failure.

## 11. Quan sát mixed-version traffic và tái hiện lỗi

### 11.1. Xác nhận candidate nằm trong EndpointSlice

~~~bash
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Đối chiếu địa chỉ Pod với danh sách Pod v1 và v2. Kiểm tra condition Ready của từng endpoint. Không kết luận traffic có thể tới candidate chỉ từ trạng thái Deployment; phải xem endpoint thực tế.

### 11.2. Gửi synthetic requests qua Service

~~~bash
kubectl run traffic-generator -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'i=0; while [ "$i" -lt 100 ]; do curl -sS -o /dev/null -w "%{http_code} " http://orders-api/orders; i=$((i+1)); sleep 0.1; done'
~~~

Lưu response code và thời gian chạy. Vì Service phân phối request giữa nhiều Pod, kết quả có thể trộn 200 từ stable và 503 từ candidate. Tỷ lệ quan sát không nhất thiết đúng bằng tỷ lệ Pod; connection reuse, kube-proxy và số lượng request ảnh hưởng phân phối.

### 11.3. Kiểm tra trực tiếp candidate

Lấy tên Pod candidate:

~~~bash
kubectl get pods -n rollout-lab -l app=orders-api,release=v2-0-0 -o wide
~~~

Mở port-forward trong một terminal:

~~~bash
kubectl port-forward -n rollout-lab pod/<candidate-pod> 18080:8080
~~~

Ở terminal khác:

~~~bash
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/version
curl -i http://127.0.0.1:18080/orders
curl -sS http://127.0.0.1:18080/metrics
~~~

Evidence mong đợi: readiness 200, version v2.0.0 và /orders 503. Điều này chứng minh health probe đã pass trong khi business endpoint lỗi.

## 12. Thu thập evidence trong incident

Thu thập bằng chứng trước khi rollback nếu điều đó không làm tăng impact. Trong production, containment luôn được ưu tiên; không trì hoãn rollback chỉ để hoàn tất một snapshot.

### 12.1. Kubernetes state và events

~~~bash
kubectl describe deployment orders-api -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=orders-api -o yaml
kubectl get pods -n rollout-lab -l app=orders-api -o yaml
kubectl describe pods -n rollout-lab -l app=orders-api
kubectl get events -n rollout-lab --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Ghi desired/updated/ready/available replicas, revision, Pod UID, restart count, image, env/config revision và endpoint addresses. Chú ý các event FailedScheduling, Unhealthy, BackOff, Killing và ScalingReplicaSet.

### 12.2. Application logs

~~~bash
kubectl logs -n rollout-lab -l app=orders-api --all-containers=true --prefix=true --since=15m
~~~

Tìm version, request ID, route, status và simulatedDependencyFailure. Nếu Pod đã restart, dùng previous logs khi có:

~~~bash
kubectl logs -n rollout-lab <candidate-pod> --previous
~~~

Không đưa token, secret hoặc payload khách hàng vào evidence bundle.

### 12.3. Metrics và traffic

Ghi:

- Request count theo release.
- 5xx count và error ratio.
- p50/p95/p99 latency.
- Readiness, restart và available replicas.
- Candidate/stable traffic exposure.
- Dependency timeout, connection pool wait hoặc saturation nếu có.

Trong lab, endpoint /metrics trả counters theo version. Trong production, truy vấn Prometheus hoặc monitoring system với label release/version. Tránh chỉ dùng service-wide aggregate vì lỗi candidate có thể bị stable traffic che khuất.

### 12.4. Audit và deployment evidence

Liên kết:

- Change ID, actor và thời điểm update Pod template.
- Deployment revision và ReplicaSet UID.
- Lệnh pause/resume/undo và kết quả.
- Kubernetes API audit request ID nếu audit backend bật.
- CI/CD job, artifact digest và config revision.
- Incident ID, alert ID và decision record.

Nếu lab không có central audit backend, lưu command transcript và output kèm timestamp, đồng thời ghi rõ đây là giới hạn của môi trường lab.

## 13. Dựng timeline incident

Mỗi mốc cần UTC timestamp, event source, actor và reference tới evidence:

| UTC | Sự kiện | Nguồn | Bằng chứng |
| --- | --- | --- | --- |
| T0 | Baseline v1.0.0 có 3/3 replicas Ready | Deployment/Pod | Snapshot trước |
| T1 | Candidate v2.0.0 được áp dụng | API audit/command | Change ID, revision |
| T2 | Candidate Pod Ready | Pod conditions | Pod UID, readiness |
| T3 | Rollout được pause | Deployment | Pause command, actor |
| T4 | EndpointSlice có candidate | EndpointSlice | Endpoint address/condition |
| T5 | Synthetic request bắt đầu nhận 503 | Load generator | Request ID, status |
| T6 | Candidate logs xác nhận simulated failure | Application logs | Version, route, status |
| T7 | Incident được phân loại và rollback quyết định | Incident record | Decision owner/reason |
| T8 | Rollback hoàn tất | Deployment/ReplicaSet | Revision, image, replicas |
| T9 | Synthetic/business verification pass | Test report | Request ID, version, status |

T0–T9 là nhãn thứ tự, không phải timestamp thực tế. Điền thời gian từ nguồn đã thu thập; không suy diễn giờ/phút nếu log không có.

## 14. Phân tích giả thuyết và xác định nguyên nhân

Không kết luận ngay rằng “readiness probe sai” chỉ vì candidate lỗi. Lập giả thuyết cạnh tranh:

| Giả thuyết | Evidence ủng hộ | Evidence bác bỏ hoặc phân biệt |
| --- | --- | --- |
| Candidate business handler lỗi | Pod v2 trả 503; log có simulated failure | Pod v1 cùng Service vẫn trả 200 |
| Readiness probe quá nông | /health/ready 200 trong khi /orders 503 | Probe được thiết kế chỉ kiểm tra process, không phải business dependency |
| Service route tới Pod chưa Ready | EndpointSlice cho thấy candidate Ready=false nhưng vẫn nhận traffic | EndpointSlice condition Ready=true chứng minh route hợp lệ theo readiness |
| Database/dependency thật bị lỗi | Dependency metrics hoặc trace cho thấy timeout | Lab fault flag chủ động tạo lỗi, không có dependency thật |
| Controller đã xóa stable quá sớm | Stable replicas giảm trong rollout | Snapshot cho thấy maxUnavailable=0 và stable vẫn còn đủ |

Trong lab, root cause được cài đặt chủ đích: business fault flag bật trong candidate, trong khi readiness endpoint không kiểm tra business dependency. Contributing factor là rollout gate không có synthetic/business check theo release trước khi tiếp tục promotion.

Trong production, phải kiểm chứng bằng trace, metrics, logs và config thực tế. Không dùng kết luận của lab để gán nguyên nhân cho một incident thật.

## 15. Containment và quyết định rollback

Containment nhằm ngăn blast radius tăng:

1. Pause promotion hoặc dừng bước traffic shift.
2. Giữ stable capacity và không scale down nhóm đang phục vụ tốt.
3. Nếu routing hỗ trợ, đưa traffic candidate về 0.
4. Ghi lại state trước khi thay đổi tiếp.
5. Kiểm tra schema, event và side effects trước rollback.

Với lab Rolling Update, candidate không ghi dữ liệu và chỉ trả lỗi synthetic. Có thể rollback về revision stable:

~~~bash
kubectl rollout resume deployment/orders-api -n rollout-lab
kubectl rollout undo deployment/orders-api -n rollout-lab
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=180s
~~~

Resume trước khi undo vì Deployment rollout đang paused. Undo tạo Pod template theo revision trước đó. Chờ controller hoàn tất và xác minh image/config, không chỉ dựa vào thông báo command.

Nếu cần chọn revision cụ thể, lấy revision từ rollout history rồi dùng tham số --to-revision sau khi xác minh đó là stable revision:

~~~bash
kubectl rollout history deployment/orders-api -n rollout-lab
kubectl rollout undo deployment/orders-api -n rollout-lab --to-revision=<stable-revision>
~~~

Không dùng lệnh này ngoài namespace lab trong bài tập. Trong production, rollback phải tuân theo approval/runbook và kiểm tra tương thích dữ liệu.

## 16. Xác nhận phục hồi sau rollback

Recovery không chỉ là rollout status báo success. Kiểm tra nhiều lớp:

### 16.1. Workload state

~~~bash
kubectl get deployment orders-api -n rollout-lab -o wide
kubectl get replicasets -n rollout-lab -l app=orders-api -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Điều kiện đạt:

- Deployment desired/updated/available replicas bằng 3.
- Tất cả Pod Ready và ổn định.
- Image/config revision trở về stable.
- Không còn candidate Pod trong EndpointSlice.
- Không có restart loop hoặc warning event mới.

### 16.2. Application và synthetic checks

~~~bash
kubectl run recovery-check -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'for i in 1 2 3 4 5 6 7 8 9 10; do curl -sS http://orders-api/orders; done'
~~~

Điều kiện đạt: tất cả request synthetic trả 200, response version là v1.0.0 và request ID được ghi nhận. Gọi /version và /health/ready để xác nhận target thực tế.

### 16.3. Metrics và SLO

So sánh với baseline:

- Error ratio quay về ngưỡng bình thường.
- p95/p99 trở lại khoảng baseline.
- Candidate không còn nhận traffic.
- Không có retry storm hoặc tăng restart.
- Service duy trì ổn định trong bake window đã định.

### 16.4. Business và dữ liệu

Trong lab app stateless, xác nhận không có dữ liệu business bị ghi. Với service thật:

- Đối soát transaction/order tạo trong incident window.
- Kiểm tra event đã publish, queue backlog, retry và DLQ.
- Kiểm tra idempotency và duplicate side effects.
- Kiểm tra database migration/schema có tương thích với stable không.
- Chạy business smoke test bằng tenant/test data và idempotency key riêng.

Chỉ đóng incident khi service và business flow đã phục hồi, backlog được kiểm soát và data integrity được xác nhận.

## 17. Fault scenario phụ: candidate không đạt readiness

Chạy scenario này sau khi baseline đã phục hồi. Bật readiness failure:

~~~bash
kubectl patch deployment orders-api -n rollout-lab --type=strategic -p '{"spec":{"template":{"metadata":{"labels":{"release":"v2-1-0"}},"spec":{"containers":[{"name":"orders-api","env":[{"name":"APP_VERSION","value":"v2.1.0"},{"name":"SIMULATE_BUSINESS_FAILURE","value":"false"},{"name":"SIMULATE_READINESS_FAILURE","value":"true"}]}]}}}}'
~~~

Quan sát Pod:

~~~bash
kubectl get pods -n rollout-lab -l app=orders-api -w
kubectl describe pods -n rollout-lab -l release=v2-1-0
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
kubectl describe deployment orders-api -n rollout-lab
~~~

Kết quả mong đợi:

- Candidate Pod không đạt Ready.
- Candidate không được Service đưa vào endpoint Ready.
- Với maxUnavailable=0, stable replicas tiếp tục phục vụ trong khi rollout bị chặn.
- Deployment có thể báo rollout chưa hoàn tất hoặc tiến tới ProgressDeadlineExceeded nếu lỗi kéo dài.

Phân biệt scenario này với business failure: readiness failure chặn candidate khỏi traffic bình thường; business failure trong scenario chính vẫn có thể nhận traffic vì probe trả 200.

Rollback scenario phụ về stable trước khi cleanup:

~~~bash
kubectl rollout undo deployment/orders-api -n rollout-lab
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=180s
~~~

## 18. Phân biệt failure và recovery theo bốn chiến lược

| Chiến lược | Dấu hiệu rollout lỗi | Evidence cần giữ | Recovery thường dùng |
| --- | --- | --- | --- |
| Recreate | Không có target phục vụ, startup/migration kéo dài | Maintenance start/end, old/new Pod, migration, readiness | Tạo lại release cũ hoặc roll-forward; downtime có thể lặp lại |
| Rolling Update | Mixed-version errors, rollout stalled, replica availability giảm | ReplicaSet, Pod version, EndpointSlice, per-version metrics | Pause, giữ stable replicas, rollback revision |
| Blue-Green | Lỗi sau cutover, traffic vào Green không đạt | Blue/Green identity, target group/weight, data/session writes | Chuyển traffic về Blue nếu data compatibility cho phép |
| Canary | Candidate error tăng theo cohort/weight | Actual exposure, sample size, candidate/stable metrics | Đưa candidate weight về 0, giữ stable và điều tra |

Ở mọi chiến lược, phải kiểm tra database, cache, session, event và side effects. Chuyển traffic không tự hoàn tác dữ liệu đã ghi.

## 19. Những lỗi điều tra thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ xem Deployment status | Bỏ qua lỗi business của Pod Ready | Kết hợp endpoint, synthetic và business checks |
| Chỉ xem service-wide error rate | Stable traffic che lỗi candidate | Gắn release/version label |
| Rollback trước khi lưu evidence tối thiểu | Mất Pod/log/state để điều tra | Capture nhanh resource state và log, nhưng ưu tiên containment |
| Giữ traffic candidate khi đang điều tra | Blast radius tiếp tục tăng | Pause promotion và route về stable nếu có thể |
| Nhầm Pod Running với Ready | Route tới target chưa sẵn sàng | Kiểm tra conditions và EndpointSlice |
| Nhầm Ready với business healthy | Lỗi nghiệp vụ lọt qua | Synthetic test và business invariant |
| Bỏ qua queue và event | Backlog, retry hoặc side effect trùng | Ghi checkpoint, retry, DLQ và idempotency |
| Dùng log không có correlation ID | Không nối được request với release | Truyền request ID, trace ID và release ID |
| Đóng incident ngay sau rollback command | Chưa xác minh recovery | Chạy workload, routing, SLO và business gates |
| Không lưu timestamp UTC | Timeline sai thứ tự | Đồng bộ clock và ghi source timestamp |

## 20. Mẫu evidence bundle và incident report

Tạo một thư mục evidence theo Incident ID. Gợi ý:

~~~text
INC-ROLLOUT-001/
  incident-summary.md
  timeline.csv
  change-and-approval.json
  deployment-before.yaml
  deployment-after.yaml
  replicaset-and-pod-state.txt
  endpointslice-before-after.yaml
  events.txt
  application-logs.txt
  metrics-before-after.txt
  synthetic-results.txt
  audit-references.md
  rollback-record.md
  recovery-verification.md
~~~

Mẫu timeline:

| UTC timestamp | Event | Source | Actor | Correlation/Release ID | Evidence link |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |

Mẫu incident summary:

~~~markdown
# Rollout incident report

## Incident overview
- Incident ID:
- Service / namespace:
- Severity:
- Start and end time (UTC):
- Customer/business impact:

## Release context
- Stable release and digest:
- Candidate release and digest:
- Deployment strategy:
- Change ID / deployment ID:

## Timeline
| UTC | Event | Evidence |
| --- | --- | --- |

## Detection and containment
- First signal:
- Pause/traffic action:
- Decision owner:

## Root cause analysis
- Symptom:
- Trigger:
- Confirmed root cause:
- Contributing factors:
- Counter-evidence considered:

## Recovery
- Rollback or fix:
- Workload and routing verification:
- SLO/synthetic verification:
- Data/queue reconciliation:

## Corrective actions
| Action | Owner | Due date | Verification | Status |
| --- | --- | --- | --- | --- |
~~~

Evidence reference phải trỏ tới raw logs/metrics/audit trong hệ thống có phân quyền. Không copy secret hoặc payload nhạy cảm vào report.

## 21. Root cause và corrective actions

Root cause phải mô tả cơ chế có thể kiểm chứng. Với scenario chính:

- **Symptom:** một phần request Orders nhận HTTP 503.
- **Trigger:** candidate v2.0.0 được đưa vào Service endpoints.
- **Root cause trong lab:** business failure flag bật trong candidate; readiness endpoint không kiểm tra business dependency.
- **Contributing factor:** promotion gate thiếu synthetic/business verification theo release.
- **Detection gap:** nếu chỉ xem Pod Ready hoặc aggregate service health, lỗi candidate có thể không được phát hiện đủ sớm.

Action items cần có owner, deadline và verification:

| Finding | Corrective action | Cách xác minh |
| --- | --- | --- |
| Readiness quá nông | Giữ readiness probe tập trung vào khả năng nhận traffic, bổ sung synthetic dependency/business check riêng | Candidate business failure khiến promotion gate HOLD |
| Metric không phân biệt release | Thêm release/version labels vào error, latency và request metrics | Dashboard hiển thị candidate lỗi riêng |
| Thiếu pause/rollback drill | Diễn tập pause, capture evidence và rollback theo runbook | Bài diễn tập hoàn tất trong RTO mục tiêu |
| Recovery chỉ kiểm tra Pod Ready | Thêm business smoke và data reconciliation gates | Incident chỉ đóng khi tất cả recovery gates PASS |
| Không có timeline chuẩn | Chuẩn hóa event time, source, actor và correlation ID | Report dựng lại được thứ tự từ raw evidence |

Không dùng action chung chung như “cẩn thận hơn” hoặc “monitor nhiều hơn”. Mỗi action phải thay đổi guardrail, khả năng quan sát hoặc quy trình phục hồi và có cách kiểm chứng.

## 22. Đo thời gian phát hiện, giảm thiểu và phục hồi

Ghi các mốc:

- T_first_bad: request hoặc signal đầu tiên có bằng chứng bị lỗi.
- T_detected: alert hoặc người vận hành nhận biết.
- T_ack: incident được xác nhận và có owner.
- T_contained: promotion/traffic đã dừng mở rộng.
- T_rollback_start: bắt đầu rollback.
- T_recovered: business verification đạt.
- T_closed: incident được đóng sau khi data/retry/backlog được kiểm tra.

Tính:

~~~text
Time to Detect = T_detected - T_first_bad
Time to Acknowledge = T_ack - T_detected
Time to Contain = T_contained - T_first_bad
Rollback Duration = T_recovered - T_rollback_start
Time to Recover = T_recovered - T_first_bad
Incident Duration = T_closed - T_first_bad
~~~

Không lấy Pod Ready làm T_recovered. Recovery được tính khi service, routing, synthetic/business checks và dữ liệu liên quan đã đạt điều kiện đã thống nhất.

## 23. Cleanup lab và khôi phục môi trường

Sau khi đã lưu evidence:

1. Xác minh Deployment đang chạy stable v1.0.0.
2. Gỡ fault environment variables bằng cách xác nhận template stable đã được rollback.
3. Xóa traffic generator/test Pod còn tồn tại.
4. Xóa port-forward process.
5. Xác nhận namespace chỉ còn tài nguyên lab cần thiết.
6. Nếu cluster được tạo riêng cho bài tập và không có workload khác, có thể xóa cluster theo quy trình của môi trường lab.
7. Giữ evidence bundle theo thời hạn của khóa học.

Không xóa namespace trước khi đã export evidence cần thiết. Không xóa cluster dùng chung hoặc cluster có workload ngoài bài tập.

## 24. Bài thực hành theo từng giai đoạn và rubric

### Giai đoạn A – Baseline và chuẩn bị

1. Tạo cluster/namespace lab.
2. Build image và deploy stable release.
3. Xác nhận 3/3 replicas Ready.
4. Chạy baseline synthetic requests.
5. Lưu release metadata, resource snapshot và metrics.

**Deliverable:** baseline evidence bundle.

### Giai đoạn B – Fault injection

1. Đổi APP_VERSION sang v2.0.0 và bật business failure flag.
2. Chờ candidate Ready.
3. Pause rollout trước khi controller tiếp tục scale down stable.
4. Kiểm tra EndpointSlice và mixed-version traffic.
5. Gửi synthetic requests và tái hiện 503.

**Deliverable:** fault injection record, candidate logs và request results.

### Giai đoạn C – Incident diagnosis

1. Ghi incident ID và timeline.
2. Thu thập Deployment, ReplicaSet, Pod, EndpointSlice và events.
3. Thu thập logs, metrics, audit references và request IDs.
4. Viết tối thiểu ba giả thuyết.
5. Dùng evidence để xác nhận/bác bỏ từng giả thuyết.

**Deliverable:** evidence bundle và root cause statement.

### Giai đoạn D – Containment và recovery

1. Xác nhận rollout đã pause.
2. Kiểm tra data/queue side effects.
3. Resume rồi undo về stable revision.
4. Chờ Deployment hoàn tất.
5. Chạy workload, routing, synthetic và business checks.
6. Xác nhận candidate không còn nhận traffic.

**Deliverable:** rollback record và recovery verification.

### Giai đoạn E – Báo cáo và phòng ngừa

1. Hoàn thiện timeline UTC.
2. Tính Time to Detect, Time to Contain và Time to Recover.
3. Viết post-incident summary blameless.
4. Tạo corrective actions có owner, due date và verification.
5. Đề xuất cải thiện readiness, canary gate, metrics hoặc rollback runbook.

**Deliverable:** incident report và action register.

### Rubric đánh giá

| Tiêu chí | Điểm |
| --- | ---: |
| Lab isolation và baseline evidence | 10 |
| Fault injection có kiểm soát và tái hiện được | 10 |
| Thu thập workload, routing, logs, metrics và audit evidence | 20 |
| Timeline có UTC, source, actor và correlation | 10 |
| Phân tích giả thuyết/root cause có bằng chứng | 15 |
| Rollback đúng trình tự và kiểm tra data safety | 10 |
| Recovery verification qua workload, routing, SLO và business | 15 |
| Incident report và corrective actions có owner/verification | 10 |
| **Tổng** | **100** |

**Điều kiện không đạt:** fault injection chạy ngoài lab; không có stable rollback target; xóa evidence trước khi thu thập; mở rộng candidate dù có lỗi mà không có quyết định; hoặc tuyên bố phục hồi chỉ dựa trên Pod Running/Ready.

## 25. Checklist cuối capstone

### Trước fault injection

- [ ] Đúng cluster/context và namespace lab.
- [ ] Không có traffic production.
- [ ] Stable release 3/3 replicas Ready.
- [ ] Có baseline synthetic result và resource snapshot.
- [ ] Có release ID, image digest, config revision và rollback target.

### Khi rollout lỗi

- [ ] Candidate release được nhận diện rõ.
- [ ] Readiness và business endpoint được kiểm tra riêng.
- [ ] Rollout được pause hoặc traffic candidate được chặn.
- [ ] EndpointSlice và mixed-version traffic được ghi lại.
- [ ] Logs, metrics, events, audit và request IDs được thu thập.
- [ ] Timeline dùng UTC và có source/actor.

### Khi rollback và xác nhận phục hồi

- [ ] Kiểm tra database/event/queue side effects trước rollback.
- [ ] Rollback về đúng stable revision/artifact.
- [ ] Deployment và ReplicaSet đạt trạng thái mong muốn.
- [ ] Candidate không còn trong endpoint phục vụ.
- [ ] Synthetic/business checks pass.
- [ ] Error rate/latency trở về baseline.
- [ ] Backlog/retry/DLQ và data integrity được xác minh.

### Sau incident

- [ ] Có root cause và contributing factors dựa trên evidence.
- [ ] Có incident report và evidence bundle.
- [ ] Có metrics Time to Detect/Contain/Recover.
- [ ] Corrective actions có owner, due date và verification.
- [ ] Lab được cleanup an toàn.

**Ghi nhớ:** một rollout chỉ được coi là phục hồi khi phiên bản ổn định đã nhận đúng traffic, business checks thành công, SLO trở lại ngưỡng và dữ liệu liên quan nhất quán. Thu thập bằng chứng theo timeline, kiểm tra giả thuyết và ghi lại cách xác minh recovery để lần xử lý tiếp theo nhanh và đáng tin cậy hơn.
