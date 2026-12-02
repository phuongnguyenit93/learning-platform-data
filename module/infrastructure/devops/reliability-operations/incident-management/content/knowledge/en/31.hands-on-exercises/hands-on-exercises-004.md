# Mô phỏng một lỗi triển khai và thực hiện đánh giá ban đầu

> **Chương:** Bài thực hành  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Diễn tập một bản phát hành làm suy giảm readiness của service, quan sát trạng thái rollout và endpoint thực tế, xác định người dùng có bị ảnh hưởng hay không, thu thập bằng chứng, đánh giá severity ban đầu và quyết định freeze/rollback theo tiêu chí rõ ràng.

Bài thực hành sử dụng nền tảng đặt vé giả định **Northstar Tickets** và một Kubernetes cluster cục bộ dành riêng cho đào tạo. Lab tạo một release tốt, xác minh baseline, sau đó triển khai một phiên bản có readiness probe sai để mô phỏng deployment failure. Người học thực hiện đánh giá theo trình tự: **phát hiện → liên hệ change → kiểm tra rollout → đo user impact → bảo toàn bằng chứng → phân cấp tạm thời → chọn containment/rollback → xác minh**.

Mọi lệnh thay đổi workload trong bài chỉ được chạy trên cluster local/lab và namespace do người học tạo riêng. Không chạy các lệnh này trên production, cluster dùng chung hoặc context chưa xác minh.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Chuẩn bị release record với change ID, artifact/version, owner, rollout strategy, pre-checks, post-checks và rollback plan.
2. Xác minh đúng Kubernetes context và namespace trước khi thao tác.
3. Triển khai một phiên bản baseline và chứng minh service hoạt động trước thay đổi.
4. Mô phỏng rollout lỗi do readiness probe cấu hình sai trong namespace lab.
5. Phân biệt Deployment, ReplicaSet, Pod, Service endpoint và user journey health.
6. Liên hệ alert/time window với release event mà không mặc định tương quan là nguyên nhân.
7. Thu thập bằng chứng ban đầu từ rollout history, events, pod status, logs, endpoint count và synthetic checks.
8. Đánh giá blast radius, cohort, duration, capacity còn lại và khả năng workaround.
9. Quyết định freeze rollout, rollback hoặc tiếp tục điều tra theo change guardrails.
10. Ghi initial incident assessment, decision log, communication update và handoff.

## 2. Kịch bản Northstar Tickets

Northstar Tickets phát hành phiên bản mới của Booking Web. Mục tiêu thay đổi là cập nhật web image và probe configuration. Sau rollout, monitoring báo deployment không đạt tiến độ; số replica Ready giảm. Nhóm trực nhận cảnh báo ngay sau release.

Tình huống giả định:

- Trước release: hai replica đều Ready, service có hai endpoints.
- Sau release: pod mới không qua readiness probe.
- Deployment strategy cho phép tối đa một replica unavailable.
- Một replica cũ còn phục vụ traffic, nhưng redundancy và capacity giảm.
- Synthetic check có thể vẫn thành công hoặc có thể thất bại tùy quan sát.
- Chưa có bằng chứng đủ để kết luận mọi người dùng đều bị ảnh hưởng.

Mục tiêu là đánh giá tác động thật dựa trên tín hiệu, không chỉ dựa trên rollout timeout hoặc condition ProgressDeadlineExceeded.

## 3. Giới hạn an toàn và điều kiện tiên quyết

Bạn cần:

- Kubernetes local cluster như kind hoặc Minikube.
- kubectl đã cài và hoạt động.
- PowerShell hoặc terminal tương đương.
- Quyền tạo namespace và workload trong cluster lab.
- Không dùng credentials, data, image hoặc endpoint production.

**Dừng trước khi apply nếu:**

- Context hiện tại không phải cluster local mà bạn định dùng.
- Namespace incident-lab đã tồn tại và bạn không biết ai sở hữu.
- Cluster là shared/dev/staging của tổ chức thay vì local lab.
- Có policy yêu cầu approval trước khi tạo workload.
- Bạn không thể xác minh lệnh đang nhắm đúng namespace.

Không đổi context bằng phỏng đoán. Nếu context không đúng, chuyển sang cluster local theo hướng dẫn của môi trường học tập rồi chạy lại preflight.

## 4. Chuẩn bị release record

Trước khi triển khai, tạo release record giả định:

| Trường | Giá trị lab |
| --- | --- |
| Change ID | CHG-LAB-004 |
| Service | booking-web |
| Environment | local-lab |
| Artifact | nginx:1.27-alpine |
| Release version | web-demo-v1 |
| Release owner | booking-release-trainee |
| Rollout strategy | RollingUpdate |
| Replicas | 2 |
| Max unavailable | 1 |
| Max surge | 0 |
| Health gate | Readiness probe HTTP GET / |
| Rollback target | Previous known-good ReplicaSet |
| Validation | Deployment, endpoints, HTTP response và synthetic check |
| Approval | Lab exercise authorization |

Trong môi trường thực, release record phải tham chiếu commit, immutable image digest, CI build, deployment manifest, approval, change window, owner và rollback artifact. Tag image có thể bị ghi đè; ưu tiên digest hoặc artifact bất biến trong production.

### 4.1. Pre-deployment checklist

- [ ] Change ID và service đúng.
- [ ] Image/version đã được build và kiểm tra.
- [ ] Rollout strategy và capacity đã được xem xét.
- [ ] Readiness/liveness/startup probes phản ánh đúng điều kiện phục vụ.
- [ ] Dashboard và synthetic journey đang hoạt động.
- [ ] Baseline SLI đã được ghi.
- [ ] Rollback artifact/version đã tồn tại.
- [ ] Người chịu trách nhiệm và người phê duyệt đã rõ.
- [ ] Có giới hạn blast radius và điều kiện dừng.
- [ ] Có cách xác minh sau rollback.

## 5. Xác minh Kubernetes context và namespace

Chạy các lệnh chỉ đọc trước:

```powershell
kubectl config current-context
kubectl cluster-info
kubectl get nodes
kubectl get namespace incident-lab
```

Xác nhận context trỏ tới cluster local mà bạn vừa tạo. Nếu namespace incident-lab đã tồn tại, dừng và chọn tên namespace riêng, sau đó thay tên nhất quán trong tất cả lệnh của bài.

Tạo namespace mới:

```powershell
kubectl create namespace incident-lab
kubectl label namespace incident-lab owner=incident-training purpose=deployment-failure-lab
kubectl get namespace incident-lab --show-labels
```

Nếu create namespace báo namespace đã tồn tại, không tiếp tục apply. Chọn namespace mới, ví dụ incident-lab-user01, cập nhật file manifest và lệnh trong terminal cho trùng tên.

## 6. Tạo baseline Deployment và Service

Tạo file deployment-good.yaml:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: incident-lab
  labels:
    app: demo-web
    release: web-demo-v1
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
        release: web-demo-v1
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: incident-lab
spec:
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Manifest tạo hai replica và một Service nội bộ. Với maxUnavailable bằng 1, một replica có thể tạm unavailable trong rollout; replica còn lại vẫn có thể phục vụ. Đây là cấu hình lab để minh họa capacity suy giảm. Không sao chép strategy này vào production nếu chưa tính capacity, traffic và failure domain.

Áp dụng baseline:

```powershell
kubectl apply -f .\deployment-good.yaml
kubectl rollout status deployment/demo-web -n incident-lab --timeout=120s
kubectl get deployment,replicaset,pods,service -n incident-lab -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
```

Kết quả mong đợi: Deployment có 2/2 Ready, hai pod Ready và Service có hai endpoints.

## 7. Xác minh user path trước release lỗi

Mở một terminal riêng và giữ port-forward chạy:

```powershell
kubectl port-forward service/demo-web 8080:80 -n incident-lab
```

Trong terminal khác, kiểm tra HTTP response:

```powershell
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

Kết quả mong đợi: HTTP 200 và trang mặc định của Nginx. Ghi baseline:

- Thời điểm UTC.
- HTTP status.
- Deployment Ready replicas.
- Số endpoints.
- Pod names và image.
- Thời gian phản hồi quan sát được.
- Kết quả synthetic check.

Giữ port-forward để dùng lại sau khi rollout lỗi. Nếu port-forward mất, kiểm tra process và mở lại bằng đúng namespace/service.

## 8. Ghi baseline bằng chứng

Tạo bảng ghi nhận trước thay đổi:

| Tín hiệu | Baseline mong đợi | Giá trị thực tế |
| --- | --- | --- |
| Deployment available replicas | 2 | |
| Ready pods | 2 | |
| Service endpoints | 2 | |
| HTTP user path | 200 | |
| Pod restart count | 0 hoặc ổn định | |
| Rollout state | Complete | |
| Synthetic check | Success | |
| Error rate / latency | Trong baseline lab | |

Không tự điền kết quả mong đợi vào cột thực tế. Ghi kết quả quan sát và timestamp. Nếu baseline không đạt, không tiếp tục fault injection; xử lý lab trước.

## 9. Tạo phiên bản lỗi readiness probe

Tạo file deployment-bad-readiness.yaml:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: incident-lab
  labels:
    app: demo-web
    release: web-demo-v2-bad-readiness
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
        release: web-demo-v2-bad-readiness
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /__release_probe_failure__
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
```

Khác biệt có chủ ý: readiness probe yêu cầu một đường dẫn không tồn tại. Nginx vẫn chạy và liveness probe vẫn thành công, nhưng pod mới không được đưa vào Service endpoints vì readiness trả lỗi. Đây là lỗi cấu hình release, không phải bằng chứng ứng dụng đã crash.

### 9.1. Vì sao chọn readiness thay vì liveness?

- Readiness quyết định pod có đủ điều kiện nhận traffic hay không.
- Liveness quyết định container có cần restart hay không.
- Readiness sai có thể làm pod bị loại khỏi endpoints trong khi process vẫn chạy.
- Liveness sai có thể gây restart loop và làm sự cố nặng hơn.
- Startup probe bảo vệ ứng dụng khởi động chậm khỏi liveness/readiness quá sớm.

Không dùng liveness để kiểm tra dependency dễ chập chờn nếu điều đó khiến mọi pod restart đồng loạt.

## 10. Thực hiện fault injection trong namespace lab

Trước khi apply, kiểm tra lại context, namespace và baseline:

```powershell
kubectl config current-context
kubectl get namespace incident-lab --show-labels
kubectl get deployment demo-web -n incident-lab
kubectl get endpoints demo-web -n incident-lab -o wide
```

Chỉ tiếp tục nếu đây là cluster local và namespace có label purpose=deployment-failure-lab.

Áp dụng phiên bản lỗi:

```powershell
kubectl apply -f .\deployment-bad-readiness.yaml
```

Quan sát rollout trong terminal khác:

```powershell
kubectl rollout status deployment/demo-web -n incident-lab --timeout=60s
```

Lệnh rollout status có thể timeout vì pod mới không Ready. Exit code khác 0 ở đây là tín hiệu của bài tập, không có nghĩa cluster bị hỏng.

## 11. Quan sát Deployment, ReplicaSet, Pod và Service endpoints

Chạy:

```powershell
kubectl get deployment demo-web -n incident-lab -o wide
kubectl get replicaset -n incident-lab -l app=demo-web
kubectl get pods -n incident-lab -l app=demo-web -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
kubectl describe deployment demo-web -n incident-lab
```

Kết quả có thể thấy:

- Deployment chưa đạt số replicas Available mong muốn.
- ReplicaSet mới được tạo cho release v2.
- Pod mới ở trạng thái Running nhưng 0/1 Ready.
- Pod cũ vẫn có thể Ready.
- Service endpoints giảm từ hai xuống một.
- Deployment condition có thể chuyển sang Progressing=False nếu quá progress deadline.

**Phân biệt trạng thái:**

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Pod Running | Container process đang chạy | Pod nhận được traffic |
| Pod Ready=False | Pod không qua readiness gate | Ứng dụng chắc chắn crash |
| ReplicaSet mới tồn tại | Controller đã tạo revision mới | Release đã hoàn tất |
| Deployment rollout timeout | Desired rollout chưa đạt | Toàn bộ service outage |
| Một endpoint còn Ready | Có ít nhất một backend đủ điều kiện | Capacity còn lại đủ cho peak traffic |
| HTTP 200 qua port-forward | User path test đã thành công tại thời điểm test | Mọi cohort/region đều bình thường |

## 12. Thu thập events và logs

Thu thập bằng chứng trước khi thay đổi trạng thái lần nữa:

```powershell
kubectl get events -n incident-lab --sort-by=.lastTimestamp
kubectl describe pods -n incident-lab -l app=demo-web
kubectl logs deployment/demo-web -n incident-lab --all-pods=true --prefix=true --tail=100
kubectl rollout history deployment/demo-web -n incident-lab
```

Nếu phiên bản kubectl không hỗ trợ all-pods, lấy pod name từ kubectl get pods rồi gọi kubectl logs với tên pod và namespace tương ứng.

Ghi lại:

- Change ID, release version và thời điểm apply.
- Deployment generation/revision.
- Pod name, owner ReplicaSet, image và Ready condition.
- Readiness failure reason và event timestamp.
- Số endpoints trước/sau.
- HTTP/synthetic result trước/sau.
- Error rate, latency và queue nếu có.
- Alert firing time và source.
- Người thực hiện từng lệnh và decision timestamp.

Không copy Secret, token, environment variable nhạy cảm hoặc full customer payload vào incident notes. Nếu cần evidence, lưu reference tới nguồn có access control.

## 13. Kiểm tra user journey trong lúc rollout lỗi

Port-forward từ Service chỉ chuyển request tới endpoint Ready. Gọi lại:

```powershell
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

Nếu request vẫn trả 200, ghi rõ một backend còn phục vụ; đồng thời ghi số endpoints đã giảm. Một request thành công không chứng minh capacity đủ hoặc không có user impact.

Lặp lại nhiều request ở mức nhỏ, có kiểm soát:

```powershell
1..10 | ForEach-Object {
  try {
    $r = Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing -TimeoutSec 3
    [PSCustomObject]@{Attempt=$_; Status=[int]$r.StatusCode; Result="success"}
  } catch {
    [PSCustomObject]@{Attempt=$_; Status="error"; Result=$_.Exception.Message}
  }
}
```

Đây là smoke check nhỏ trong lab, không phải load test. Không tăng concurrency để cố làm service lỗi nặng hơn.

Nếu user journey là checkout nhiều bước, một GET / không đủ. Trong production, cần synthetic transaction hoặc business SLI kiểm tra đúng hành trình và dữ liệu đầu ra.

## 14. Phân biệt deployment failure với service incident

Một rollout không thành công là change/deployment event. Nó trở thành service incident khi có tác động hoặc rủi ro vận hành cần incident response theo policy.

| Tình trạng | Đánh giá ban đầu |
| --- | --- |
| Rollout thất bại, hai pod cũ vẫn Ready, user journey bình thường | Deployment failure; theo dõi và xử lý change, có thể chưa cần declare service incident |
| Một pod Ready, một pod unready, latency tăng hoặc capacity không còn dư | Service degraded; đánh giá cohort, SLO và severity |
| Không còn endpoint Ready, user journey thất bại | Service unavailable; declare theo incident policy |
| Service path thành công nhưng payment/data state sai | Data/financial incident có thể tồn tại dù HTTP 200 |
| Có bằng chứng truy cập sai quyền hoặc compromise | Security response song song, không chờ deployment RCA |

Không dùng kubectl rollout status làm thước đo duy nhất của user impact. Kết hợp controller state, endpoint readiness, synthetic journey, business metrics và báo cáo người dùng.

## 15. Thực hiện đánh giá ban đầu trong 5–10 phút

### 15.1. Phút 0–2: xác nhận tín hiệu và change

- Ghi alert name, firing time và service.
- Kiểm tra release/change event trong cùng time window.
- Xác nhận release version, namespace, revision và owner.
- Tạm dừng các deployment tiếp theo của cùng service nếu policy cho phép.
- Không vội kết luận nguyên nhân chỉ vì alert xuất hiện ngay sau deploy.

### 15.2. Phút 2–5: xác định user impact và blast radius

- Số replicas Ready và endpoints hiện tại.
- User journey/synthetic result.
- Error rate, latency và traffic theo cohort/region.
- Capacity còn lại và khả năng chịu peak load.
- Service downstream/dependency bị ảnh hưởng.
- Data/financial/security signals có liên quan.

### 15.3. Phút 5–10: chọn initial severity và hành động

- Chọn severity tạm thời theo policy và bằng chứng.
- Ghi facts, hypotheses, unknowns và confidence.
- Chỉ định Incident Commander/incident lead nếu threshold đạt.
- Chọn freeze, rollback hoặc điều tra tiếp theo change guardrails.
- Giao owner cho từng workstream.
- Đặt next update và next review time.

Nếu tác động nghiêm trọng đã rõ, không đợi hết 10 phút mới declare. Mốc thời gian chỉ giúp cấu trúc triage ban đầu.

## 16. Đánh giá user impact, capacity và blast radius

Dùng các câu hỏi:

| Chiều | Câu hỏi | Bằng chứng cần lấy |
| --- | --- | --- |
| User journey | Người dùng có hoàn thành browse/login/checkout/payment không? | Synthetic, business SLI, support reports |
| Cohort | Region, tenant, app version hoặc payment method nào bị ảnh hưởng? | Aggregate metrics theo cohort |
| Capacity | Còn bao nhiêu replica Ready? Có đủ cho traffic hiện tại/peak? | Endpoints, CPU/memory, request rate |
| Duration | Tác động bắt đầu lúc nào, có tăng không? | Alert/change timeline |
| Dependency | Có downstream queue, payment hoặc notification ảnh hưởng? | Dependency dashboard, queue age |
| Data correctness | Có giao dịch pending, duplicate hoặc mismatch? | Ledger/reconciliation |
| Security | Có dấu hiệu unauthorized access hoặc credential issue? | Audit/IAM evidence |
| Workaround | Có route/region/version thay thế an toàn? | Owner validation |
| Confidence | Nguồn nào mới nhất, còn gap nào? | Freshness, source coverage |

Nếu chỉ một pod không Ready nhưng còn capacity dư và user journey bình thường, initial assessment có thể là deployment failure với service degraded risk, không nhất thiết SEV-1. Nếu endpoints về 0 hoặc critical journey thất bại diện rộng, severity tăng theo impact matrix của tổ chức.

### 16.1. Bảng impact snapshot

```text
Incident ID:
Service / environment:
Change ID / release version:
First observed (UTC):
Affected journey:
Affected cohort:
Eligible attempts:
Failed/slow attempts:
Affected unique users (if available):
Ready replicas / desired replicas:
Service endpoints:
Error rate / latency:
Dependency state:
Data/security signals:
Workaround and capacity:
Known facts:
Hypotheses:
Unknowns:
Confidence:
Initial severity:
Decision owner:
Next update:
```

## 17. Correlation không tự động là causation

Alert ngay sau deployment làm tăng khả năng change có liên quan, nhưng chưa chứng minh release là nguyên nhân.

Kiểm tra các giả thuyết:

| Giả thuyết | Dấu hiệu ủng hộ | Cách kiểm tra |
| --- | --- | --- |
| Readiness config sai | New pod fail probe; old pod Ready; endpoints giảm | Pod events, rendered pod spec, ReplicaSet diff |
| Image lỗi | ImagePullBackOff/ErrImagePull | Pod events, image digest/registry status |
| App regression | Pod Ready nhưng business request lỗi | Logs, traces, synthetic journey, business metrics |
| Dependency incident đồng thời | Nhiều service lỗi cùng thời điểm | Dependency dashboard/status |
| Capacity issue | Replica còn lại quá tải, latency tăng | Request rate, resource metrics, saturation |
| Monitoring defect | Alert firing nhưng independent check bình thường | Verify monitor source and freshness |
| Config/secret mismatch | Startup error, auth failure, missing config | Events/logs qua kênh được phép, change diff |

Ghi hypothesis và evidence riêng. Không sửa log, xóa pod events hoặc xóa release history để làm sạch điều tra.

## 18. Freeze rollout: khi nào và phạm vi nào?

Freeze là biện pháp ngăn thay đổi tiếp tục mở rộng blast radius. Freeze cần có phạm vi và owner:

- Dừng promotion của release hiện tại.
- Tạm dừng các deployment tiếp theo của cùng service hoặc cùng dependency nếu có lý do.
- Không mặc định đóng băng toàn bộ tổ chức.
- Giữ nguyên evidence và trạng thái cần cho điều tra.
- Ghi ai quyết định freeze, thời điểm và điều kiện gỡ freeze.
- Tiếp tục các thay đổi emergency đã được policy phê duyệt nếu cần containment/recovery.

Freeze không phải rollback. Nó tạo khoảng ổn định để đánh giá và chọn hành động.

## 19. Quyết định rollback hay tiếp tục điều tra

| Điều kiện | Hướng quyết định |
| --- | --- |
| New revision fail readiness, old revision healthy, rollback target đã biết và rollback risk thấp | Rollback thường là lựa chọn phù hợp |
| User impact đang tăng và release có bằng chứng liên quan mạnh | Ưu tiên containment/rollback theo authority |
| Không có user impact, capacity còn dư, nguyên nhân rõ và fix nhỏ đã được review | Có thể giữ rollout paused để điều tra/fix trong lab |
| Rollback có nguy cơ làm mất dữ liệu hoặc không tương thích schema | Dừng và gọi Service/Data Owner; dùng recovery plan |
| Có security compromise hoặc malicious change suspicion | Security Lead quyết định containment/evidence preservation; rollback không thay thế security response |
| Release có migration irreversible | Không rollback mù; dùng forward-fix hoặc recovery plan đã duyệt |

### 19.1. Rollback guardrails

Trước rollback, xác nhận:

1. Previous known-good revision có tồn tại.
2. Rollback không đảo ngược schema/data migration theo cách gây hỏng dữ liệu.
3. Artifact cũ còn truy cập được và đã được kiểm tra.
4. Người có authority phê duyệt.
5. Phạm vi rollback và service/dependency rõ.
6. Có post-rollback validation.
7. Có kế hoạch nếu rollback thất bại.

Không rollback chỉ vì muốn làm dashboard xanh. Ghi decision, expected effect và risk.

## 20. Thực hiện rollback trong namespace lab

Phần này chỉ dành cho Deployment demo-web trong namespace incident-lab của cluster local.

Ghi lại rollout history trước:

```powershell
kubectl rollout history deployment/demo-web -n incident-lab
kubectl get deployment demo-web -n incident-lab -o yaml
```

Rollback về revision trước:

```powershell
kubectl rollout undo deployment/demo-web -n incident-lab
kubectl rollout status deployment/demo-web -n incident-lab --timeout=120s
```

Xác minh:

```powershell
kubectl get deployment,replicaset,pods -n incident-lab -o wide
kubectl get endpoints demo-web -n incident-lab -o wide
Invoke-WebRequest http://127.0.0.1:8080/ -UseBasicParsing
```

Kết quả mong đợi: hai replica Ready, hai endpoints và HTTP 200. Nếu chưa đạt, không lặp lại rollback một cách mù quáng; thu thập events/logs, giữ incident owner và tiếp tục recovery runbook.

## 21. Xác minh sau rollback

Rollback chỉ được coi là có hiệu quả sau khi các gate phù hợp đạt:

| Gate | Điều kiện | Bằng chứng |
| --- | --- | --- |
| Deployment | Available replicas bằng desired replicas | Deployment status |
| Pod readiness | Tất cả pod dự kiến Ready ổn định | Pod conditions |
| Service routing | Endpoints phục hồi | Service endpoints |
| User path | Synthetic/HTTP/business journey thành công | Synthetic result |
| Latency/error | Trở về baseline hoặc SLO | Dashboard/SLI |
| Capacity | Đủ tải hiện tại và dự phòng theo policy | Saturation/capacity view |
| Data | Không có unknown/duplicate do release | Data Owner reconciliation |
| Security | Không còn dấu hiệu active compromise trong scope | Security Lead evidence |
| Observability | Metrics/logs/traces mới và đầy đủ | Telemetry health |
| Change | Release bị dừng, version hiện tại được ghi | Deployment history/change record |

Không downgrade chỉ vì rollout status báo Complete. Kiểm tra user journey và data correctness trước.

## 22. Nếu rollback không khôi phục được service

1. Giữ Incident Commander/incident lead và owner rõ ràng.
2. Không tiếp tục thử nhiều thay đổi không có decision record.
3. Kiểm tra rollback target, deployment revision, image availability và config.
4. Kiểm tra database/schema compatibility.
5. Kiểm tra dependency incident đồng thời.
6. Giữ evidence, events, logs và change references.
7. Chọn forward-fix hoặc recovery procedure theo authority.
8. Cập nhật severity theo user impact hiện tại.
9. Thông báo stakeholder theo cadence.
10. Ghi reopen/escalation trigger.

Nếu có nghi ngờ data corruption hoặc security compromise, giữ workstream tương ứng ngay cả khi HTTP service phục hồi.

## 23. Mẫu initial incident assessment

```yaml
incident_id: "INC-LAB-004"
service: "booking-web"
environment: "local-lab"
change:
  change_id: "CHG-LAB-004"
  release_version: "web-demo-v2-bad-readiness"
  applied_at_utc: "2026-12-01T10:05:00Z"
  release_owner_role: "booking-release-trainee"
detection:
  alert: "Deployment rollout not progressing"
  detected_at_utc: "2026-12-01T10:07:00Z"
  sources:
    - "kubectl rollout status"
    - "deployment/replicaset/pod conditions"
    - "service endpoints"
impact:
  journey: "booking web entry"
  cohort: "local-lab synthetic requests"
  desired_replicas: 2
  ready_replicas: 1
  ready_endpoints: 1
  synthetic_result: "HTTP 200 through remaining ready endpoint"
  customer_impact: "not established outside lab"
  capacity_risk: "reduced redundancy; peak capacity not tested"
assessment:
  initial_severity: "lab-degraded"
  confidence: "high for readiness regression; low for broader user impact"
  verified_facts:
    - "new pod readiness probe returns failure"
    - "old pod remains ready"
    - "service has one ready endpoint"
  hypotheses:
    - "new release probe path is misconfigured"
  unknowns:
    - "capacity under peak traffic"
    - "whether all real user journeys would remain healthy"
decision:
  action: "pause promotion and rollback lab deployment"
  owner_role: "incident-lead"
  rationale: "known-good revision exists; failed readiness reduces redundancy"
  next_review_utc: "2026-12-01T10:15:00Z"
```

Đây là ví dụ lab. Không dùng lab-degraded như severity production. Khi áp dụng thực tế, dùng taxonomy và approval policy chính thức của tổ chức.

## 24. Communication update ban đầu

Mẫu nội bộ:

```text
Initial assessment — booking-web deployment
Detected: rollout stopped progressing after CHG-LAB-004
Verified: new pods fail readiness; ready endpoints reduced from 2 to 1
User impact: synthetic request still succeeds through the remaining endpoint
Risk: reduced redundancy and unknown peak capacity
Action: promotion paused; rollback decision assigned to release owner/incident lead
Unknowns: capacity under production-like traffic and full journey impact
Next update: 10:15 UTC
```

Không viết “outage toàn hệ thống” nếu chỉ thấy một pod không Ready. Cũng không viết “không ảnh hưởng người dùng” chỉ dựa trên một lần HTTP 200.

## 25. Phân vai trong deployment incident

| Vai trò | Trách nhiệm trong 10 phút đầu |
| --- | --- |
| **Primary Responder** | Nhận alert, xác minh service/release, thu thập signals |
| **Incident Commander/Lead** | Declare khi policy threshold đạt, phân vai, giữ cadence và quyết định escalation |
| **Release Owner** | Cung cấp change diff, artifact, rollout plan và rollback target |
| **Service Owner** | Đánh giá service health, capacity, SLO và recovery authority |
| **SRE/Ops** | Kiểm tra Deployment/Pod/endpoints, telemetry và mitigation |
| **Data Owner** | Kiểm tra data/transaction side effects nếu release chạm data path |
| **Security Lead** | Đánh giá nếu release hoặc signals liên quan identity, secrets hay unauthorized behavior |
| **Scribe** | Ghi timeline, facts, hypotheses, decisions và evidence refs |
| **Communications** | Soạn status update theo facts đã xác minh |

Release Owner cung cấp thông tin change nhưng không tự động là Incident Commander. Người triển khai có thể tham gia điều tra; quyết định incident phải theo authority policy.

## 26. Bài thực hành A — Diễn tập rollout lỗi readiness

### 26.1. Nhiệm vụ

Thực hiện phần 5 đến 13 trong namespace lab:

1. Xác minh cluster context.
2. Tạo namespace có label lab.
3. Deploy baseline và xác minh hai endpoints.
4. Ghi baseline user path.
5. Apply manifest readiness lỗi.
6. Quan sát rollout timeout, pod conditions và endpoints.
7. Chạy smoke check nhỏ.
8. Thu thập events, logs và rollout history.
9. Điền initial impact snapshot.
10. Chọn freeze/rollback theo guardrails.

### 26.2. Bằng chứng cần nộp

- Release record CHG-LAB-004.
- Baseline Deployment/Pods/endpoints.
- Deployment/ReplicaSet/Pod state sau fault injection.
- Event/log references thể hiện readiness failure.
- Số endpoints trước và sau.
- Synthetic/HTTP result và timestamp.
- Impact snapshot và initial severity rationale.
- Decision log cho freeze/rollback.
- Post-rollback verification.

Không đưa cluster credentials, kubeconfig, token hoặc thông tin cá nhân vào bài nộp.

## 27. Bài thực hành B — Phân biệt ba kiểu release failure

Không cần tạo thêm fault nếu lab đã hoàn tất. Dùng các case card sau để đánh giá:

| Case | Tín hiệu | Câu hỏi đánh giá |
| --- | --- | --- |
| **A. Readiness regression** | Pod Running nhưng Ready=False; endpoints giảm | Process có chạy? Service còn capacity? User path còn thành công? |
| **B. ImagePullBackOff** | New pod không tải được image; old pod còn Ready | Đây là artifact/registry issue hay service outage? Rollout có mở rộng blast radius không? |
| **C. App regression** | Pod Ready nhưng business endpoint trả 5xx | Probe có phản ánh readiness thật không? Synthetic/business SLI nói gì? |

Với mỗi case, ghi:

- Facts và nguồn.
- Hypotheses.
- User impact/cohort.
- Blast radius.
- Initial severity theo policy.
- Freeze/rollback/forward-fix recommendation.
- Owner và next update.

### 27.1. Câu hỏi phản biện

- Nếu pod Ready nhưng checkout thất bại, readiness probe đang kiểm tra đúng điều gì?
- Nếu pod không Ready nhưng còn pod cũ, service có thực sự outage?
- Nếu rollback đưa image cũ lên nhưng schema đã migrate, có rủi ro gì?
- Nếu alert xuất hiện trước deploy nhưng chỉ được page sau deploy, cần kiểm tra timestamp nào?
- Nếu deployment hoàn tất nhưng business metric tiếp tục giảm, ai quyết định rollback tiếp?

## 28. Bài thực hành C — Initial assessment tabletop

### 28.1. Kịch bản

Một release booking-web được promote tới region-a. Trong ba phút:

- Rollout status không tiến triển.
- Ready replicas giảm từ 6 xuống 3.
- Synthetic checkout bắt đầu chậm.
- Checkout error ratio tăng từ baseline 0,4% lên 6%.
- Payment Adapter dashboard bình thường.
- Một enterprise tenant báo không thể hoàn tất booking.
- Chưa có evidence về data exposure.

### 28.2. Injects

| Thời điểm | Bằng chứng mới | Việc cần làm |
| --- | --- | --- |
| T+0 | Deployment alert firing | Xác minh change và release |
| T+2 | Ready replicas giảm 50% | Kiểm tra endpoints/capacity |
| T+4 | Synthetic latency tăng | Kiểm tra user journey |
| T+6 | Checkout errors 6% | Tính cohort và severity |
| T+8 | Enterprise tenant bị chặn | Đánh giá critical customer impact |
| T+10 | Release owner cung cấp probe diff | Cập nhật hypothesis |
| T+12 | Rollback target đã xác minh | Quyết định rollback theo authority |
| T+15 | SLI bắt đầu phục hồi | Chưa đóng, kiểm tra data/transactions |
| T+20 | Pending payment outcomes được đối soát | Cập nhật data state và severity |
| T+25 | Một alert audit xuất hiện | Security Lead đánh giá độc lập |

### 28.3. Đầu ra

1. Initial incident assessment.
2. Severity rationale theo user impact.
3. Change correlation và evidence map.
4. Freeze/rollback decision record.
5. Timeline và role assignments.
6. Status update.
7. Recovery gates và reopen triggers.
8. Post-incident actions có owner.

## 29. Các lỗi đánh giá ban đầu thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ nhìn rollout status | Nhầm deployment failure với user outage | Kiểm tra endpoints và user journey |
| Chỉ nhìn pod Running | Bỏ qua readiness và service routing | Kiểm tra Ready condition |
| Thấy alert sau deploy rồi kết luận root cause | Bỏ qua dependency/monitoring issue đồng thời | Ghi hypothesis, kiểm tra bằng chứng |
| Rollback ngay không xem schema | Có thể làm hỏng data compatibility | Kiểm tra migration và rollback plan |
| Chờ root cause mới declare | Tác động có thể lan rộng | Initial assessment dựa trên facts, reassess sau |
| Chỉ kiểm tra một HTTP 200 | Không chứng minh capacity hoặc cohort khác | Dùng synthetic và business SLI |
| Không freeze promotion | Release tiếp tục lan sang region khác | Pause promotion theo policy |
| Xóa pod/log trước khi ghi evidence | Mất dấu vết | Thu thập events, logs, revision trước |
| Downgrade ngay khi endpoints phục hồi | Bỏ qua transaction/data/security residual | Recovery gates theo từng domain |
| Không ghi ai quyết định | Không thể audit hoặc handoff | Decision owner/time/rationale |

## 30. Cleanup lab

Sau khi lưu artifact bài tập:

1. Dừng port-forward bằng Ctrl+C.
2. Xác minh namespace thuộc bài lab bằng label.
3. Kiểm tra tài nguyên trong namespace.
4. Chỉ xóa namespace do chính bạn tạo và xác nhận không có tài nguyên khác cần giữ.
5. Không xóa namespace nếu ownership chưa rõ.

Kiểm tra:

```powershell
kubectl get namespace incident-lab --show-labels
kubectl get all -n incident-lab
kubectl get configmap,secret,pvc -n incident-lab
```

Nếu namespace chỉ chứa tài nguyên của lab và label đúng, xóa:

```powershell
kubectl delete namespace incident-lab
```

Lệnh cuối xóa toàn bộ tài nguyên trong namespace. Nếu namespace có tài nguyên khác hoặc không phải namespace do bạn tạo, không chạy lệnh này; nhờ cluster owner xử lý theo quy trình.

## 31. Bài nộp và rubric

### 31.1. Artifact cần nộp

- deployment-good.yaml và deployment-bad-readiness.yaml.
- Release/change record.
- Baseline evidence.
- Rollout failure evidence.
- Impact snapshot.
- Initial severity rationale.
- Freeze/rollback decision record.
- Communication update.
- Post-rollback validation.
- Tabletop notes và action items.

### 31.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Release preparation | 15% | Change, artifact, owner, probes và rollback plan rõ |
| Safe execution | 15% | Context/namespace được xác minh; fault chỉ trong lab |
| Technical diagnosis | 20% | Phân biệt Deployment/ReplicaSet/Pod/endpoint và evidence |
| User impact assessment | 20% | Journey, cohort, capacity, duration và blast radius được đánh giá |
| Decision quality | 15% | Freeze/rollback có authority, rationale và guardrails |
| Recovery/communication | 15% | Có verification gates, status, handoff và residuals |

Điều kiện bắt buộc: không thao tác production; không dùng credential thật; không xóa evidence trước khi ghi nhận; không tuyên bố recovery chỉ dựa trên rollout Complete.

## 32. Ghi nhớ

Deployment failure là tín hiệu cần điều tra, còn incident severity phụ thuộc vào tác động thực tế và rủi ro tới người dùng. Hãy xác minh context và namespace trước mọi thao tác, ghi release/change record và baseline, sau đó quan sát Deployment, ReplicaSet, Pod readiness và Service endpoints. Liên hệ change với alert bằng timestamp và bằng chứng; không nhầm tương quan với nguyên nhân. Đánh giá user journey, cohort, capacity còn lại, dependency, data/security signals và confidence. Freeze promotion để giới hạn blast radius; rollback khi known-good target, compatibility và authority đã được xác minh. Sau rollback, kiểm tra replicas, endpoints, synthetic journey, SLI, data correctness và security state trước khi downgrade hoặc đóng incident. Ghi rõ facts, hypotheses, unknowns, decision owner và next update để người tiếp quản hiểu trạng thái ngay.
