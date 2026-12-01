# Tích hợp triển khai và phân biệt trạng thái công việc với sức khỏe ứng dụng

Một developer gửi yêu cầu triển khai service qua Internal Developer Platform (IDP). Workflow tạo manifest, cập nhật GitOps source, chờ controller đồng bộ và chạy smoke test. API trả về trạng thái Succeeded. Vài phút sau, ứng dụng bắt đầu trả lỗi 500 vì dependency không hoạt động. Trên portal vẫn hiện dấu tích xanh của workflow, khiến người dùng hiểu nhầm rằng ứng dụng đang khỏe mạnh.

Một tình huống khác cũng dễ gây nhầm lẫn: workflow runner hết thời gian chờ và đánh dấu job Failed, nhưng Kubernetes đã rollout đủ replicas và ứng dụng vẫn phục vụ bình thường. Trạng thái của một lần thực thi và sức khỏe của workload là hai loại thông tin khác nhau.

Trong lab này, bạn sẽ tích hợp một deployment workflow với Kubernetes, quan sát rollout, readiness/liveness probes và kiểm tra HTTP. Bạn sẽ cố ý tạo một lỗi readiness để thấy workflow đã hoàn thành vẫn có thể đi cùng application health đang suy giảm; sau đó khôi phục và xác minh trạng thái hội tụ.

Lab thuộc module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Bài thực hành kết nối service catalog, self-service API, workflow execution, deployment controller, health signals và developer-facing status.

## 1. Mục tiêu thực hành

Sau lab, bạn có thể:

1. Mô tả luồng từ yêu cầu deploy tới khi workload sẵn sàng.
2. Tạo Kubernetes Deployment và Service có startup, readiness và liveness probes.
3. Tích hợp bước apply, rollout wait và smoke test vào workflow.
4. Phân biệt workflow run state, deployment rollout state và application health.
5. Quan sát ảnh hưởng của readiness failure lên Service endpoints.
6. Khôi phục cấu hình, xác minh health và dọn tài nguyên.
7. Đề xuất cách hiển thị trạng thái chính xác trong IDP portal/API.

## 2. Kết quả cần tạo

Khi hoàn thành, bạn sẽ có:

- Namespace sandbox riêng cho lab.
- Một Deployment gồm hai replicas.
- Một Service trỏ tới các Pods sẵn sàng.
- Probes phù hợp với vòng đời container.
- Một chuỗi workflow có validate, apply, rollout wait và smoke test.
- Một lần kiểm tra health thất bại có chủ đích.
- Bằng chứng cho thấy workflow status không thay thế health status.
- Một bản ghi trạng thái tổng hợp có timestamps và nguồn dữ liệu riêng.

## 3. Kiến trúc và luồng trạng thái

~~~mermaid
flowchart TD
    DEV["Developer"]
    PORTAL["IDP portal / self-service API"]
    RUN["Workflow run"]
    APPLY["Apply desired deployment"]
    CTRL["Kubernetes deployment controller"]
    POD["Pods and probes"]
    SVC["Service endpoints"]
    SMOKE["Smoke / synthetic check"]
    STATUS["Status aggregation"]
    DEV --> PORTAL --> RUN --> APPLY --> CTRL --> POD
    POD --> SVC --> SMOKE
    RUN --> STATUS
    CTRL --> STATUS
    POD --> STATUS
    SMOKE --> STATUS
~~~

Lab sử dụng ba trạng thái riêng:

| Trạng thái | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Workflow run | Lần thực thi đã đi đến đâu? | Succeeded, Failed, Cancelled |
| Deployment rollout | Desired replicas đã được rollout chưa? | Progressing, Available, Degraded |
| Application health | Ứng dụng hiện có phục vụ được không? | Healthy, Degraded, Unavailable |

Workflow run là bản ghi của một lần thực thi và có thời điểm kết thúc. Rollout phản ánh quá trình controller đưa workload tới desired state. Application health là tín hiệu động, có thể thay đổi sau khi workflow đã hoàn tất.

## 4. Yêu cầu môi trường

Bạn cần:

- Một Kubernetes cluster sandbox có thể tạo namespace và Deployment.
- kubectl đã cấu hình đúng cluster/context.
- Quyền tạo, đọc, cập nhật và xóa Deployments, Services, Pods, Events và EndpointSlices trong namespace lab.
- Một terminal có thể truy cập Kubernetes API.
- Quyền pull image từ container registry đang dùng.
- Một workflow runner/CI job có thể chạy kubectl; nếu chưa có, thực hiện các bước thủ công trước rồi chuyển chúng thành pipeline.

Các đoạn script trong lab dùng Bash. Trên Windows, chạy chúng trong WSL hoặc Git Bash; các lệnh kubectl riêng lẻ có thể dùng PowerShell nếu điều chỉnh cú pháp shell phù hợp.

Không chạy lab trên production hoặc namespace có workload thật. Nếu dùng cluster dùng chung, xác nhận quota và chính sách image pull trước khi bắt đầu.

Kiểm tra context và quyền:

~~~bash
kubectl config current-context
kubectl version --client
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n default
kubectl auth can-i create services -n default
~~~

Nếu cluster do tổ chức quản lý, dùng context được cấp cho sandbox. Không thay đổi kubeconfig hoặc credentials của người khác để vượt qua quyền hạn.

## 5. Chuẩn bị namespace

Tạo namespace riêng:

~~~bash
kubectl create namespace idp-lab
kubectl label namespace idp-lab purpose=hands-on-lab owner=platform-learning
kubectl get namespace idp-lab --show-labels
~~~

Nếu namespace đã tồn tại từ lần lab trước, xác minh đây là namespace của bạn và không chứa tài nguyên ngoài lab trước khi tiếp tục. Không xóa namespace dùng chung.

## 6. Tạo manifest cho ứng dụng mẫu

Ứng dụng mẫu dùng NGINX để tập trung vào deployment lifecycle và HTTP health checks. Endpoint gốc trả HTTP 200 khi web server hoạt động. Trong hệ thống thực tế, thay endpoint này bằng health endpoints và smoke tests phù hợp với ứng dụng.

Tạo file demo-app.yaml:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: idp-lab
  labels:
    app.kubernetes.io/name: demo-web
    app.kubernetes.io/managed-by: idp-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: demo-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  minReadySeconds: 5
  progressDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app.kubernetes.io/name: demo-web
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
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
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: idp-lab
spec:
  selector:
    app.kubernetes.io/name: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Các giá trị image và resource limits chỉ phục vụ lab. Trong production, nên pin image bằng digest, dùng image đã được scan và áp dụng security context, network policy, identity và policy controls của tổ chức.

## 7. Hiểu vai trò của từng probe

| Probe | Câu hỏi | Khi thất bại |
| --- | --- | --- |
| Startup | Ứng dụng đã khởi động xong chưa? | Kubernetes tiếp tục kiểm tra startup; liveness/readiness chưa được kích hoạt cho tới khi startup thành công. |
| Readiness | Pod có thể nhận traffic không? | Pod bị loại khỏi Service endpoints cho traffic thông thường. |
| Liveness | Process có còn hoạt động theo điều kiện đã định nghĩa không? | Container có thể bị restart sau số lần thất bại liên tiếp. |

Readiness không nên bị dùng thay liveness. Một dependency tạm thời mất kết nối có thể khiến ứng dụng chưa sẵn sàng nhận traffic, nhưng restart liên tục không nhất thiết khắc phục được dependency đó. Liveness nên phản ánh khả năng process tiếp tục hoạt động; startup bảo vệ ứng dụng khởi động chậm khỏi bị restart quá sớm.

Trong lab, cả ba probes dùng HTTP GET tới /. Đây là endpoint đơn giản của NGINX. Ứng dụng thật nên cung cấp endpoint riêng, có semantics rõ ràng:

- /health/live: process có thể tiếp tục hoạt động.
- /health/ready: ứng dụng có thể nhận request mới với các dependency bắt buộc.
- /health/startup: khởi tạo cần thiết đã hoàn tất.

Không đưa mọi dependency tùy chọn vào liveness. Nếu database gặp sự cố và liveness làm restart đồng loạt mọi Pods, sự cố có thể nghiêm trọng hơn.

## 8. Apply ứng dụng lần đầu

Áp dụng manifest:

~~~bash
kubectl apply -f demo-app.yaml
kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -o wide
kubectl get service demo-web -n idp-lab
~~~

Chờ rollout:

~~~bash
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
~~~

Kết quả mong đợi là Deployment có hai desired replicas và hai available replicas. Nếu lệnh timeout, đừng kết luận ngay rằng ứng dụng chắc chắn không khỏe. Kiểm tra Pod conditions, Events, image pulls, scheduling và probe failures để xác định nguyên nhân.

## 9. Quan sát trạng thái Kubernetes

Chạy:

~~~bash
kubectl get deployment demo-web -n idp-lab -o wide
kubectl describe deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
kubectl get events -n idp-lab --sort-by=.lastTimestamp
~~~

Kiểm tra:

- Desired replicas có bằng available replicas không?
- Pod có condition Ready=True không?
- Có probe failures hoặc restart count bất thường không?
- Service có endpoints trỏ tới Pod Ready không?
- Deployment observed generation đã theo kịp metadata generation chưa?

Deployment API được chấp nhận không đồng nghĩa rollout đã hoàn tất. Rollout hoàn tất cũng không chứng minh mọi business operation đều đúng.

## 10. Kiểm tra HTTP từ trong cluster

Tạo một smoke request từ một Pod tạm:

~~~bash
kubectl run demo-smoke --namespace idp-lab --image=curlimages/curl:8.10.1 --restart=Never --rm -i --command -- curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/
~~~

Nếu image không pull được hoặc cluster không cho phép tạo Pod tạm, dùng một debug runner đã được phê duyệt trong cùng network. Ghi lại status code, response time và endpoint được kiểm tra.

Đây chỉ là smoke test HTTP cơ bản. Với ứng dụng thực, nên kiểm tra một hành vi có ý nghĩa như đọc health endpoint, truy vấn một API read-only hoặc xác minh dependency bắt buộc. Không dùng test có side effects trên dữ liệu production.

## 11. Đóng gói các bước thành deployment workflow

Trong IDP, một deployment workflow nên tách các bước:

1. Validate input và quyền deploy.
2. Resolve service, environment và manifest revision.
3. Kiểm tra policy và quota.
4. Apply desired state hoặc cập nhật GitOps source.
5. Chờ deployment rollout.
6. Chạy smoke/synthetic checks.
7. Ghi release metadata và workflow result.
8. Tiếp tục theo dõi application health sau khi workflow kết thúc.

Ví dụ shell script cho một execution worker đã được cấp quyền trong namespace lab:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="idp-lab"
DEPLOYMENT="demo-web"

echo "Step 1: apply desired state"
kubectl apply -n "$NAMESPACE" -f demo-app.yaml

echo "Step 2: wait for rollout"
kubectl rollout status "deployment/$DEPLOYMENT" \
  -n "$NAMESPACE" \
  --timeout=120s

echo "Step 3: verify ready replicas"
READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.status.readyReplicas}')"
DESIRED="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.spec.replicas}')"

test "$READY" = "$DESIRED"

echo "Step 4: run HTTP smoke test"
kubectl run "smoke-$RANDOM" \
  --namespace "$NAMESPACE" \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  curl -fsS --max-time 5 \
  "http://$DEPLOYMENT.$NAMESPACE.svc.cluster.local/"

echo "Deployment workflow completed"
~~~

Script này minh họa chuỗi kiểm tra. Production workflow cần xác thực manifest revision, pin image, kiểm tra policy, đặt timeout/deadline, dùng identity ngắn hạn, thu thập logs và lưu release/run IDs. Nếu deployment do GitOps quản lý, workflow nên cập nhật source revision rồi chờ controller sync thay vì ghi trực tiếp vào resource ngoài ownership model.

## 12. Mô hình trạng thái workflow

Một workflow run có thể có các trạng thái:

| State | Ý nghĩa |
| --- | --- |
| Accepted | API đã nhận và xác thực request cơ bản. |
| Queued | Đang chờ execution capacity. |
| Running | Worker đang thực hiện workflow. |
| WaitingForRollout | Đang chờ controller đưa workload tới desired state. |
| SmokeTesting | Đang chạy kiểm tra ứng dụng. |
| Succeeded | Các bước bắt buộc của run đã hoàn thành. |
| Failed | Một bước bắt buộc thất bại hoặc hết deadline. |
| Cancelled | Run bị hủy theo yêu cầu hoặc policy. |

Terminal state của workflow run là lịch sử của lần thực thi. Nó không tự chuyển từ Succeeded sang Failed chỉ vì ứng dụng xuống cấp sau đó. Health monitor phải cập nhật application health record riêng.

## 13. Mô hình trạng thái deployment và application health

Deployment rollout có thể được mô tả bằng:

- Desired generation và observed generation.
- Desired replicas.
- Updated replicas.
- Ready replicas.
- Available replicas.
- Progressing/Available conditions.
- Progress deadline và rollout events.

Application health có thể tổng hợp:

- Pod readiness và restart trends.
- Service endpoints.
- Synthetic HTTP checks.
- Dependency health.
- Error rate và latency.
- SLO/error budget signals.

Ví dụ status record:

~~~json
{
  "serviceId": "demo-web",
  "environment": "idp-lab",
  "workflowRun": {
    "runId": "run-1042",
    "state": "SUCCEEDED",
    "completedAt": "2026-12-01T10:05:00Z"
  },
  "deployment": {
    "generation": 3,
    "observedGeneration": 3,
    "desiredReplicas": 2,
    "readyReplicas": 2,
    "availableReplicas": 2,
    "rolloutState": "AVAILABLE"
  },
  "applicationHealth": {
    "state": "HEALTHY",
    "checkedAt": "2026-12-01T10:05:10Z",
    "signals": ["pod-readiness", "service-endpoints", "http-smoke"]
  }
}
~~~

Đây là ví dụ minh họa. Mỗi phần cần timestamp, source và freshness. Không coi dữ liệu health cũ là trạng thái hiện tại.

## 14. Bài thử nghiệm: tạo health degradation sau workflow success

Mục tiêu là tạo một tình huống có thể quan sát an toàn: workflow đã hoàn tất thành công, sau đó readiness check bắt đầu thất bại.

Sao lưu manifest hiện tại:

~~~bash
cp demo-app.yaml demo-app.backup.yaml
~~~

Sửa readiness path từ / thành /not-ready. NGINX mặc định không có path này nên trả về HTTP 404. Giữ startup và liveness path ở /:

~~~yaml
          readinessProbe:
            httpGet:
              path: /not-ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Chỉ cập nhật block readinessProbe trong Deployment. Áp dụng thay đổi:

~~~bash
kubectl apply -f demo-app.yaml
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -w
~~~

Sau vài chu kỳ probe, Pods mới có thể chuyển Ready=False. Liveness probe vẫn thành công vì endpoint / còn trả 200; container không cần bị restart. Service endpoints loại các Pods chưa Ready. Vì Deployment đang dùng maxUnavailable: 0 và maxSurge: 1, các Pods cũ của ReplicaSet trước có thể tiếp tục phục vụ trong khi rollout mới bị chặn; endpoint set vì thế vẫn có thể còn các Pods cũ khỏe mạnh.

Kiểm tra:

~~~bash
kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl describe pod -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

Tùy thời điểm và controller, Deployment có thể hiện Available=False hoặc rollout không đạt progress deadline. Quan sát conditions và Events thực tế thay vì giả định mọi cluster hiển thị cùng một chuỗi trạng thái.

## 15. Phân tích kết quả của bài thử nghiệm

Sau khi readiness path sai:

- Workflow run trước đó vẫn Succeeded vì các bước của lần chạy đó đã kết thúc.
- Deployment desired state hiện tại đã thay đổi và rollout có thể không đạt Available.
- Pods vẫn có thể Running nhưng Ready=False.
- Service không gửi traffic thông thường tới các Pods chưa Ready; các Pods cũ của ReplicaSet trước vẫn có thể là endpoints.
- Liveness có thể vẫn pass nên container không bị restart.
- Với maxUnavailable: 0 và maxSurge: 1, smoke test qua Service có thể vẫn pass nhờ các Pods cũ. Rollout mới vẫn chưa hoàn tất vì Pods mới chưa Ready.

Điểm quan trọng: workflow status không phải health monitor. Nếu portal chỉ lưu một trường status duy nhất, nó có thể hiển thị success cũ trong lúc ứng dụng đang degraded.

## 16. Khôi phục readiness và xác minh hội tụ

Khôi phục readiness path về / trong demo-app.yaml:

~~~yaml
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Áp dụng và chờ:

~~~bash
kubectl apply -f demo-app.yaml
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

Chạy lại smoke test ở bước 10. Xác nhận hai replicas Ready và Service có endpoints. Nếu không hội tụ, kiểm tra manifest đã khôi phục, events, probe configuration và controller ownership.

## 17. Kiểm tra trường hợp rollout thành công nhưng ứng dụng vẫn lỗi

Readiness probe chỉ tốt khi endpoint phản ánh đúng khả năng nhận traffic. Nếu ứng dụng trả 200 cho /health/ready nhưng API nghiệp vụ bị lỗi, Kubernetes vẫn có thể đánh dấu Pod Ready.

Một workflow hoàn chỉnh nên có các lớp kiểm tra:

1. **Kubernetes rollout:** desired replicas đã cập nhật và available.
2. **Readiness:** Pods đủ điều kiện nhận traffic.
3. **Service routing:** Service có endpoints và traffic đi tới đúng workload.
4. **HTTP smoke:** endpoint ứng dụng trả kết quả mong đợi.
5. **Synthetic/business check:** một thao tác read-only đại diện cho hành vi chính hoạt động.
6. **Post-deploy observation:** error rate/latency không vượt ngưỡng trong cửa sổ theo dõi.

Không nhất thiết mọi lab hoặc mọi release đều chạy toàn bộ các lớp. Chọn checks theo criticality và rủi ro, nhưng ghi rõ coverage và giới hạn.

### Mô phỏng lỗi ở tầng ứng dụng trong khi Pods vẫn Ready

Sau khi đã khôi phục readiness path ở bước 16, mô phỏng một business response sai mà không làm readiness endpoint thất bại. NGINX vẫn trả HTTP 200 ở đường dẫn /, nhưng nội dung không còn khớp với smoke test mong đợi:

~~~bash
for pod in $(kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -o name); do
  kubectl exec -n idp-lab "$pod" -- sh -c 'printf "unexpected response\n" > /usr/share/nginx/html/index.html'
done

kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

Deployment vẫn có thể Available, Pods vẫn Ready và Service vẫn có endpoints vì HTTP probe ở / nhận status 200. Nhưng synthetic check kiểm tra nội dung mong đợi sẽ thất bại:

~~~bash
kubectl run demo-business-check \
  --namespace idp-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  sh -c 'curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/ | grep -q "Welcome to nginx"'
~~~

Lệnh này được kỳ vọng trả exit code khác 0 vì nội dung đã bị thay đổi. Đây là mô phỏng một business/content assertion không đạt dù HTTP server và Kubernetes readiness vẫn hoạt động. Một health monitor độc lập phải ghi nhận synthetic check failure và đánh dấu application health Degraded; workflow run trước đó vẫn giữ Succeeded.

Khôi phục nội dung bằng cách thay Pods trong sandbox:

~~~bash
kubectl rollout restart deployment/demo-web -n idp-lab
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
kubectl run demo-business-check-recovered \
  --namespace idp-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  sh -c 'curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/ | grep -q "Welcome to nginx"'
~~~

Lần check sau cần thành công. Nếu image NGINX hoặc trang mặc định của image thay đổi, điều chỉnh assertion cho đúng image đã pin trong lab.

## 18. Phân biệt lỗi workflow với lỗi ứng dụng

| Tình huống | Workflow run | Deployment | Application health |
| --- | --- | --- | --- |
| Apply bị RBAC deny | Failed | Không đổi | Có thể Healthy hoặc Unknown |
| Worker timeout sau khi apply | Failed/Timed out | Có thể Available | Có thể Healthy |
| Rollout không đủ replicas | Failed tại rollout gate | Progressing/Degraded | Thường Degraded |
| Rollout thành công, dependency hỏng sau đó | Succeeded | Available | Degraded/Unavailable |
| Smoke test thất bại | Failed nếu là gate bắt buộc | Có thể Available | Degraded hoặc Unknown tùy tín hiệu |
| Health monitor phát hiện lỗi sau deploy | Run vẫn Succeeded | Có thể Available | Degraded/Unavailable |
| Người dùng hủy trước khi apply | Cancelled | Không đổi | Không đổi |
| Người dùng hủy sau khi apply | Cancelled hoặc PartiallyCompleted | Có thể đã thay đổi | Cần quan sát thực tế |

Trạng thái deployment và application health có thể không đồng thuận. Đây là thông tin cần hiển thị cho operator thay vì ép thành một status xanh/đỏ duy nhất.

## 19. Thiết kế status aggregation trong IDP

Portal có thể hiển thị ba thẻ:

- **Latest workflow run:** kết quả lần deploy gần nhất, revision, người chạy và thời điểm.
- **Deployment status:** observed generation, rollout condition, ready/desired replicas.
- **Live application health:** healthy/degraded/unavailable/unknown cùng thời điểm kiểm tra.

Nếu cần một headline status, xác định quy tắc rõ:

- Unavailable nếu health monitor xác nhận ứng dụng không phục vụ được.
- Degraded nếu một guardrail quan trọng không đạt.
- Deploying nếu rollout đang tiến hành.
- Healthy nếu health signals đủ mới và đạt ngưỡng.
- Unknown nếu thiếu dữ liệu hoặc đã quá stale threshold.

Workflow run result vẫn được giữ riêng để truy vết. Không ghi đè lịch sử run thành Degraded chỉ vì health thay đổi sau đó.

## 20. Freshness và nguồn của health signals

Health record nên chứa:

- Service/environment identity.
- Signal name và source.
- Observed value/status.
- CheckedAt/observedAt.
- Freshness/expiry threshold.
- Correlation với release/version.
- Reason và evidence reference.

Nếu monitor ngừng gửi dữ liệu, trạng thái phải chuyển Unknown hoặc Stale theo policy. Không giữ Healthy vô thời hạn chỉ vì lần kiểm tra cuối cùng đã pass.

## 21. Tích hợp GitOps

Nếu cluster dùng GitOps:

1. Workflow tạo hoặc cập nhật manifest trong branch.
2. Pull request chạy schema, policy và security checks.
3. Reviewer approve và merge.
4. GitOps controller sync revision.
5. Workflow chờ controller báo synced/healthy hoặc quan sát resource generation.
6. Rollout gate và smoke checks chạy theo policy.
7. Health monitoring tiếp tục sau khi workflow kết thúc.

Không để CI pipeline và GitOps controller cùng apply trực tiếp một resource theo hai nguồn cấu hình khác nhau. Chọn một source of truth và xác định rõ ownership.

## 22. Tích hợp với self-service API

API nên trả về run ID ngay khi nhận request:

~~~json
{
  "requestId": "req-781",
  "workflowRunId": "run-1042",
  "state": "QUEUED",
  "statusUrl": "/platform-runs/run-1042",
  "serviceHealthUrl": "/services/demo-web/environments/idp-lab/health"
}
~~~

Các endpoint có thể tách:

- GET /platform-runs/{runId}: workflow state và step timeline.
- GET /deployments/{serviceId}/{environment}: rollout/desired state.
- GET /services/{serviceId}/environments/{environment}/health: health signals.
- GET /releases/{releaseId}: revision, artifact, approvals và deployment references.

Phân quyền theo service/team/environment; không để status endpoint tiết lộ thông tin nhạy cảm từ logs hoặc secrets.

## 23. Ghi nhận deployment và health events

Một event nên có correlation fields:

- serviceId và environmentId.
- workflowRunId và releaseId.
- gitRevision/imageDigest.
- deployment generation.
- stage, attempt và outcome.
- health signal source và timestamp.

Ví dụ health event:

~~~json
{
  "eventType": "application.health.changed",
  "serviceId": "demo-web",
  "environmentId": "idp-lab",
  "releaseId": "release-1042",
  "workflowRunId": "run-1042",
  "health": "DEGRADED",
  "reason": "readiness-probe-failing",
  "readyReplicas": 0,
  "desiredReplicas": 2,
  "observedAt": "2026-12-01T10:12:00Z",
  "source": "kubernetes-observer"
}
~~~

Event này không thay đổi workflow run result. Nó cập nhật health view và tạo một timeline event có thể liên kết tới release đã triển khai.

## 24. Rollback và remediation

Nếu health gate thất bại sau deployment:

1. Dừng promotion sang environment tiếp theo.
2. Thu thập workflow, rollout, probe và synthetic evidence.
3. Xác định lỗi thuộc app, configuration, dependency hay platform.
4. Chọn rollback hoặc forward-fix theo migration/reversibility.
5. Thực hiện qua source of truth/GitOps workflow.
6. Chờ rollout và chạy health checks lại.
7. Theo dõi error rate/latency trong observation window.
8. Ghi kết quả và liên kết incident/change record.

Rollback không phải lúc nào cũng an toàn, nhất là khi database schema đã migrate hoặc data format không tương thích. Cần xác định rollback strategy trước release.

## 25. Timeout và observation window

Các timeout nên được tách:

- API request timeout: thời gian chờ API nhận request.
- Queue deadline: thời điểm job không còn hữu ích.
- Workflow timeout: giới hạn tổng thời gian thực thi.
- Rollout timeout: thời gian chờ deployment controller.
- Smoke timeout: giới hạn cho từng synthetic request.
- Health observation window: thời gian theo dõi sau rollout.

Nếu workflow timeout trước khi biết trạng thái resource, không nên giả định deploy chưa xảy ra. Cần query observed state và reconcile trước khi retry để tránh duplicate changes.

## 26. Bảo mật và quyền trong deployment workflow

Execution identity cần:

- Quyền apply đúng namespace/resource types.
- Không có cluster-admin nếu không cần.
- Quyền đọc status/events đủ cho health gates.
- Quyền cập nhật GitOps source theo repository scope nếu workflow dùng Git.
- Short-lived credentials và audit.
- Tách deploy permission khỏi approval permission.

Smoke test nên dùng read-only operations và dữ liệu test. Không đưa tokens/secrets vào command-line arguments hoặc log output.

## 27. Các lỗi thường gặp trong lab và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Pod Pending | Thiếu capacity, quota hoặc scheduling constraints | describe pod, events, node capacity |
| ImagePullBackOff | Registry/image tag/authentication | pod events, image reference |
| CrashLoopBackOff | Process lỗi hoặc liveness probe quá chặt | logs, describe pod, probe config |
| Pod Running nhưng NotReady | Readiness endpoint fail | describe pod, probe events |
| Rollout timeout | Replica chưa available hoặc progress deadline | deployment conditions, pods, events |
| Service không có endpoints | Selector sai hoặc Pods chưa Ready | service selector, labels, EndpointSlices |
| Smoke test timeout | DNS/network/endpoints/app issue | debug pod, service, endpoints, logs |
| Workflow Failed nhưng app healthy | Runner timeout/RBAC/reporting failure sau apply | run timeline, cluster observed state |
| Workflow Succeeded nhưng app degraded | Health thay đổi sau run hoặc gate quá nông | live health signals, synthetic checks |

## 28. Bài tập mở rộng

Chọn ít nhất hai bài:

1. Thay NGINX bằng một sample service có /health/live và /health/ready riêng.
2. Tạo startup probe với thời gian khởi động dài và quan sát liveness behavior.
3. Cố ý làm readiness fail nhưng liveness pass; chứng minh container không bị restart.
4. Tạo lỗi liveness trong sandbox và quan sát restart count.
5. Thay image bằng một tag không tồn tại để quan sát ImagePullBackOff và workflow failure.
6. Mô phỏng workflow runner timeout sau apply; kiểm tra workload có thể vẫn Available.
7. Thêm một synthetic check xác minh JSON response hoặc version endpoint.
8. Tạo health record stale khi monitor không cập nhật và hiển thị Unknown.
9. Thêm release gate để không promote khi health state là Degraded.
10. Tạo dashboard tách workflow run, rollout và application health.

## 29. Tiêu chí hoàn thành

Lab được xem là hoàn thành khi:

- [ ] Namespace sandbox được tạo và xác minh.
- [ ] Deployment có hai replicas và Service đúng selector.
- [ ] Startup, readiness và liveness probes được cấu hình.
- [ ] Rollout lần đầu đạt Available.
- [ ] Smoke test HTTP thành công.
- [ ] Workflow có các bước apply, rollout wait và smoke test.
- [ ] Readiness path sai làm Pod NotReady trong khi liveness vẫn pass.
- [ ] Bạn giải thích được vì sao workflow run cũ vẫn Succeeded.
- [ ] Khôi phục readiness path và xác minh endpoints trở lại.
- [ ] Status model tách workflow, deployment và application health.
- [ ] Tài nguyên sandbox được dọn sau lab.

## 30. Cleanup

Sau khi thu thập bằng chứng:

~~~bash
kubectl delete namespace idp-lab
~~~

Chỉ xóa namespace lab do bạn tạo. Nếu namespace có tài nguyên khác hoặc được dùng chung, xóa riêng các resources thuộc lab sau khi xác minh owner.

## 31. Deliverables và báo cáo kết quả

Lưu các bằng chứng trong hệ thống lab/report của bạn:

- Manifest đã dùng.
- Output rollout lần đầu.
- Pod/Deployment/EndpointSlice status khi healthy.
- Workflow timeline hoặc run ID.
- Bằng chứng readiness failure và liveness pass.
- Bằng chứng workflow success vẫn tồn tại khi application health degraded.
- Output sau recovery.
- Một đoạn giải thích status aggregation và freshness.
- Các vấn đề phát hiện được và cách xử lý.

Không commit kubeconfig, tokens, secrets hoặc dữ liệu production vào báo cáo.

## 32. Ghi nhớ

- **Workflow run state, deployment rollout state và application health là ba trạng thái khác nhau.**
- **Workflow Succeeded chỉ chứng minh các bước của lần chạy đó đã hoàn thành theo contract**, không bảo đảm ứng dụng khỏe mạnh mãi sau đó.
- **Deployment Available không thay thế business-level synthetic checks.**
- **Readiness điều khiển khả năng nhận traffic; liveness quyết định khi nào container cần restart; startup bảo vệ ứng dụng khởi động chậm.**
- **Pod Running không đồng nghĩa Pod Ready.** Service endpoints thông thường chỉ chứa các Pods đủ điều kiện nhận traffic.
- **Health là tín hiệu động có freshness và source.** Khi monitor stale, nên hiển thị Unknown thay vì giữ Healthy vô thời hạn.
- **Workflow failure không chứng minh deployment chưa xảy ra.** Query observed state trước khi retry hoặc rollback.
- **GitOps cần một source of truth và một ownership model rõ.** Workflow cập nhật desired revision rồi chờ controller reconcile.
- **IDP nên hiển thị riêng latest workflow run, deployment status và live application health**, cùng timestamps, release revision và evidence.
- **Sau rollout cần theo dõi health và có remediation plan.** Rollback phải xét database migrations và side effects.

**Câu hỏi tự ôn tập:** Một deployment workflow báo Succeeded, Kubernetes Deployment có đủ replicas Available nhưng synthetic API check bắt đầu trả lỗi; ở lần khác workflow timeout sau khi apply trong khi ứng dụng vẫn phục vụ bình thường. Hãy thiết kế **workflow state model, rollout gates, startup/readiness/liveness probes, application health signals, freshness, status aggregation, timeout/retry behavior và rollback/remediation**. Làm thế nào để developer nhìn thấy chính xác trạng thái của lần deploy và sức khỏe hiện tại của ứng dụng?
