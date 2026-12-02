# Phân biệt sync thành công với ứng dụng sẵn sàng phục vụ

Một bản triển khai chỉ hoàn thành mục tiêu khi phiên bản cần phát hành có thể phục vụ đúng yêu cầu. Argo CD sync và health cung cấp những tín hiệu quan trọng trên đường đi đó, nhưng chúng không tự chứng minh toàn bộ luồng DNS, TLS, routing, dữ liệu, phân quyền và nghiệp vụ của người dùng đã hoạt động.

Bài học thuộc chương **Sức khỏe ứng dụng** của module **DEVOPS_ARGO_CD**, tập trung vào cách đọc đúng kết quả triển khai và xây tiêu chí sẵn sàng phục vụ. Bạn sẽ phân biệt operation, sync status, resource health và phép thử qua đường truy cập thực tế; từ đó không đóng phát hành chỉ vì một thông báo triển khai thành công.

## 1. Bốn câu hỏi khác nhau sau một lần triển khai

| Lớp | Câu hỏi | Bằng chứng thường dùng |
|---|---|---|
| Operation | Lần thao tác sync đã thực hiện và kết thúc thế nào? | Operation phase, message, kết quả từng resource/hook |
| Sync status | Manifest mong muốn và live có khớp trong phạm vi so sánh không? | `Synced`, `OutOfSync`, revision và diff |
| Resource health | Tài nguyên có đạt tiêu chí sức khỏe được hệ thống hiểu không? | `Healthy`, `Progressing`, `Degraded`, conditions của resource |
| Sẵn sàng phục vụ | Người dùng/consumer có thực hiện được luồng cần thiết không? | Request thật, nội dung phản hồi, phiên bản, lỗi, latency và tiêu chí nghiệp vụ |

Một tín hiệu trả lời tốt câu hỏi của lớp đó. Nó không thay thế toàn bộ những lớp còn lại.

Ví dụ, API server nhận Deployment thành công cho biết cấu hình đã được chấp nhận. Deployment có thể còn chờ Pod được tạo, image được kéo, readiness đạt và controller hoàn tất rollout. Sau đó, request từ bên ngoài vẫn có thể thất bại vì Service selector hoặc routing sai.

## 2. Đọc đúng operation thành công

Một operation sync bao gồm những bước theo cơ chế triển khai được cấu hình, có thể liên quan phase, wave, health và hook. Không nên mô tả mọi lần sync như một thao tác gửi YAML rồi lập tức kết thúc.

Cần phân biệt các thông tin dễ bị gọi chung là “sync thành công”:

- Request sync đã được gửi hoặc nhận, nhất là khi dùng cách chạy bất đồng bộ.
- Một dòng resource đã được apply thành công.
- Toàn operation đã kết thúc với phase `Succeeded`.
- Sync status hiện tại đang `Synced`.

Bốn điều này có quan hệ nhưng không đồng nghĩa. Một resource có thể đã áp dụng trong khi operation còn đang chờ những tài nguyên hoặc bước tiếp theo.

Ngay cả khi toàn operation đã `Succeeded`, đó vẫn là kết quả của phạm vi kiểm tra được đưa vào operation. Một dependency ngoài cluster hoặc một luồng nghiệp vụ không được health check/hook kiểm tra chưa được chứng minh chỉ bởi phase đó.

Nếu operation từng thành công rồi sau đó workload mất khả năng phục vụ, kết quả lịch sử không biến thành một phép giám sát liên tục. Cần xem trạng thái hiện tại và thời điểm bằng chứng.

## 3. Synced phản ánh cấu hình, không phải chức năng nghiệp vụ

`Synced` cho biết trạng thái live khớp trạng thái mong muốn theo quy tắc đối chiếu đang có hiệu lực. Cấu hình có thể khớp hoàn toàn mà vẫn khai báo một image lỗi, cổng sai hoặc Service chọn nhầm Pod.

Một số tình huống minh họa:

| Cấu hình live so với Git | Trạng thái vận hành có thể xảy ra |
|---|---|
| Image sai giống hệt Git | Pod không kéo được image |
| Readiness path sai giống Git | Container chạy nhưng Pod không Ready |
| Service selector sai giống Git | Không có backend phù hợp cho request |
| URL database sai giống Git | Ứng dụng chạy nhưng các giao dịch lỗi |
| Không có readiness probe cho ứng dụng khởi động chậm | Pod có thể được coi sẵn sàng trước khi ứng dụng thật sự phục vụ được |

Ngược lại, `OutOfSync` cũng không tự khẳng định dịch vụ đã ngừng hoạt động. Live có thể đang chạy bản phát hành cũ ổn định, trong khi desired đã chọn bản mới.

Như vậy, sync status giúp phát hiện trạng thái cấu hình; để kết luận khả năng phục vụ cần thông tin khác.

## 4. Health là tín hiệu quan trọng nhưng có phạm vi

Argo CD có health assessment cho nhiều loại tài nguyên Kubernetes. Với workload như Deployment, việc đánh giá dựa vào trạng thái mà controller của tài nguyên cung cấp và các tiêu chí tương ứng. Với Custom Resource, cần health check hiểu đúng hợp đồng status của controller. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Các trạng thái nên đọc theo nguyên nhân:

| Health | Cách hiểu ở mức vận hành |
|---|---|
| `Healthy` | Đạt tiêu chí health mà Argo CD đang dùng cho tài nguyên |
| `Progressing` | Chưa hội tụ hoặc còn đang chờ điều kiện |
| `Degraded` | Có điều kiện lỗi hoặc không đạt tiêu chí tương ứng |
| `Missing` | Tài nguyên mong đợi chưa hiện diện theo quan sát |
| `Unknown` | Chưa có cơ sở hoặc logic đủ để đánh giá tin cậy |
| `Suspended` | Tài nguyên đang ở trạng thái tạm dừng theo cơ chế của loại đó |

Health của Application được suy ra từ những resource trực tiếp được quản lý theo cấu hình nguồn và các rule có hiệu lực. Không nên suy ra nó luôn kiểm tra sâu mọi tài nguyên con hoặc mọi dependency của ứng dụng. Nếu operator không đưa lỗi tài nguyên con vào status của Custom Resource, health check của CR có thể không thấy lỗi đó.

`Healthy` là kết quả có giá trị trong phạm vi health check, không phải phép thử tự động tất cả endpoint của người dùng.

## 5. Pod Running chưa chắc Ready

Kubernetes phân biệt container đang chạy với khả năng Pod nhận traffic.

- **Readiness probe** kiểm tra khả năng xử lý request theo tiêu chí ứng dụng; thất bại làm Pod không Ready.
- **Liveness probe** giúp phát hiện tình trạng cần khởi động lại container.
- **Startup probe** hỗ trợ ứng dụng cần thời gian khởi động trước khi các probe khác đảm nhận vai trò.

Không dùng liveness và readiness như hai tên cho cùng một mục tiêu. Ví dụ một dependency tạm thời lỗi có thể làm ứng dụng chưa nên nhận traffic, nhưng khởi động lại liên tục chưa chắc là hành động đúng. [Liveness, Readiness và Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Một readiness probe HTTP có thể là:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

Ví dụ giả định ứng dụng cung cấp `/readyz` trên cổng có tên `http`. Copy probe này vào một ứng dụng không có endpoint đó tạo cấu hình hợp lệ về YAML nhưng sai về hợp đồng phục vụ.

### Probe phải đo đúng khả năng cần thiết

Một endpoint luôn trả `200` ngay khi process mở cổng có thể bỏ qua việc ứng dụng còn đang tải dữ liệu. Ngược lại, probe yêu cầu một dependency không bắt buộc phải luôn hoàn hảo có thể loại hết backend trong lúc ứng dụng vẫn có cách phục vụ giảm chức năng hợp lệ.

Đội ứng dụng cần định nghĩa ready nghĩa là gì cho dịch vụ đó. Probe cũng cần có giới hạn thời gian và chi phí phù hợp để không trở thành nguồn gây tải.

## 6. Deployment hội tụ rồi vẫn cần kiểm tra đường traffic

Một request thường đi qua nhiều lớp:

```mermaid
flowchart LR
    U[Client] --> D[DNS và TLS]
    D --> I[Ingress hoặc Gateway]
    I --> S[Service]
    S --> E[EndpointSlice và backend]
    E --> P[Pod Ready]
    P --> A[Logic ứng dụng]
    A --> B[Database hoặc dịch vụ phụ thuộc]
```

Ứng dụng có thể đạt health theo workload nhưng request thất bại ở một lớp khác. Ví dụ:

| Lớp | Lỗi cần phân biệt |
|---|---|
| DNS/TLS | Tên chưa phân giải, certificate hoặc host không đúng |
| Ingress/Gateway | Route, host, path hoặc backend reference sai |
| Service | Selector, port hoặc targetPort sai |
| Backend | Không có endpoint sẵn sàng hoặc Pod không đủ điều kiện nhận traffic |
| Ứng dụng | HTTP đáp ứng nhưng nội dung, auth hoặc xử lý request sai |
| Dependency | Database, queue hoặc dịch vụ ngoài không hoạt động với bản mới |

Kubernetes Service dùng cấu hình selector và các backend được biểu diễn qua EndpointSlice cho mô hình thông thường. Bản thân một Service tồn tại không chứng minh nó có đúng tập Pod phục vụ. [Service](https://kubernetes.io/docs/concepts/services-networking/service/), [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Nếu Service dùng `publishNotReadyAddresses` hoặc backend được quản lý theo mô hình khác, phải đọc đúng cấu hình đó; không áp một giả định readiness đơn giản cho mọi Service.

## 7. Những tổ hợp trạng thái có thể gặp

| Operation hoặc sync | Health | Tình huống minh họa | Hành động tiếp theo |
|---|---|---|---|
| Resource đã apply, operation còn chạy | `Progressing` | Workload chờ rollout | Đọc conditions và tiến độ thay vì sync lặp |
| `Synced` | `Progressing` | Manifest khớp, Pod chưa Ready | Kiểm tra probe, scheduling, image và dependency |
| `Synced` | `Degraded` | Git khai báo bản ứng dụng đang lỗi | Điều tra runtime, sửa nguồn hoặc phục hồi |
| `OutOfSync` | `Healthy` | Live cũ ổn định, desired có bản mới | Review thay đổi và triển khai theo kế hoạch |
| Operation trước đó `Succeeded` | Health hiện tại xấu | Lỗi phát sinh sau triển khai | Xem mốc thời gian và dữ liệu giám sát hiện tại |
| `Synced` và `Healthy` | Request lỗi | Routing/selector/logic ngoài phạm vi check | Kiểm tra đường phục vụ và smoke test |

Các tổ hợp trên là cách đặt câu hỏi, không phải đảm bảo mọi phiên bản hoặc custom health check đều đưa ra nhãn giống nhau. Đọc conditions, message và đối tượng cụ thể trước khi kết luận.

## 8. Xây tiêu chí sẵn sàng cho một bản phát hành

Đề xuất chia thành các điều kiện song song có thể kiểm chứng:

1. **Đúng bản:** Application đã nhận revision/bộ artifact cần phát hành; request thử thật sự đi tới phiên bản đó.
2. **Đúng cấu hình:** Không còn diff ngoài dự kiến trong phạm vi quản lý.
3. **Workload hội tụ:** Replica và trạng thái controller đạt mục tiêu của loại workload.
4. **Đường phục vụ hoạt động:** Request qua entry point thật đạt code và nội dung mong đợi.
5. **Chức năng quan trọng đạt:** Luồng nghiệp vụ hoặc thao tác đọc an toàn phù hợp được kiểm chứng.
6. **Tín hiệu vận hành chấp nhận được:** Lỗi, latency, restart và mức sử dụng tài nguyên trong cửa sổ quan sát phù hợp.

Không phải dịch vụ nào cũng có HTTP endpoint. Với consumer queue, bằng chứng có thể là nhận và xử lý một thông điệp thử có định danh; với batch là kết quả hoàn thành và dữ liệu đầu ra đúng. Tiêu chí phải theo vai trò ứng dụng.

Ghi rõ giới hạn của phép thử. Một request tới `/healthz` không tự chứng minh giao dịch thanh toán thành công; một smoke test đọc dữ liệu không thay thế việc đánh giá migration ghi dữ liệu.

## 9. Dùng CLI chờ trạng thái rõ ràng

Một chuỗi kiểm tra minh họa sau khi đã chấp nhận triển khai:

```bash
argocd app sync payments-staging
argocd app wait payments-staging --sync --health --operation --timeout 300
```

`app wait` cho phép chờ các điều kiện đã chọn trong giới hạn thời gian. Khi timeout, cần đọc resource đang chờ và điều kiện lỗi, không chỉ tăng timeout cho tới khi pipeline đi tiếp. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Một lệnh chờ đạt `Synced` và `Healthy` vẫn chưa kiểm tra entry point thật. Nó nên là một gate trước bước smoke test hoặc đánh giá ứng dụng phù hợp.

### Nối kết quả với đúng revision

Nếu có nhiều đợt phát hành liên tiếp, trạng thái khỏe của Application có thể thuộc một revision khác với bản pipeline đang chờ. Ghi nhận source revision trước/sau, phối hợp triển khai và xác minh phiên bản ở phía ứng dụng nếu có thể.

Với nhiều nguồn, giữ cả chart version và revision values. “Đã chờ Application khỏe” thiếu bộ tham chiếu cụ thể chưa phải bằng chứng đầy đủ rằng đợt phát hành mong muốn đã được kiểm chứng.

### Không suy ra ý nghĩa từ một mã thoát đơn lẻ

Kết quả của lệnh sync phụ thuộc cách chạy, lựa chọn bất đồng bộ và các bước operation. Đọc hợp đồng của lệnh/pipeline đang dùng. Một thông báo đã khởi tạo operation hoặc apply một resource không tương đương với hoàn tất mọi gate phục vụ đã định nghĩa.

## 10. Smoke test và PostSync hook

Một phép thử đơn giản từ vị trí có khả năng truy cập thật:

```bash
curl --fail --show-error --max-time 10 https://payments.example.com/readyz
curl --fail --show-error --max-time 10 https://payments.example.com/version
```

URL là minh họa và endpoint cần do ứng dụng thực sự cung cấp. Ngoài mã HTTP, nên kiểm tra nội dung/version mong đợi và hành vi phù hợp. Một trang lỗi được proxy trả `200` có thể vượt qua cách kiểm tra chỉ nhìn status code.

### Chọn vị trí chạy phép thử

| Vị trí kiểm tra | Chứng minh tốt điều gì? | Chưa chứng minh đầy đủ điều gì? |
|---|---|---|
| Trong container | Process và endpoint nội bộ | Service, ingress và đường người dùng |
| Từ Pod khác trong cluster | DNS nội bộ và Service theo đường thử | Public DNS, TLS và route bên ngoài |
| Từ môi trường consumer thực | Đường truy cập của consumer đó | Mọi khu vực mạng hay mọi tenant khác |
| Qua endpoint công khai phù hợp | DNS/TLS/routing và phản hồi công khai | Mọi chức năng bên trong ứng dụng |

PostSync hook có thể chạy smoke test sau khi sync và health đã đạt điều kiện của Argo CD. Nếu hook thất bại, operation bị đánh dấu lỗi. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Ví dụ Job rút gọn với công cụ thử nghiệm của tổ chức:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: payments-smoke
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: registry.example.com/testing/http-smoke:1.0.0
          args:
            - --url=https://payments.example.com/version
            - --expect-release=2026.11.0
```

Image, args và endpoint là một hợp đồng minh họa, không phải lệnh có sẵn trong mọi image. Khi triển khai thật, dùng artifact đã kiểm chứng và cơ chế credential phù hợp nếu phép thử cần xác thực.

Hook không thay thế giám sát liên tục. Cần thiết kế chạy lại an toàn, timeout và nơi giữ log. Cũng tránh vòng phụ thuộc: nếu bước kiểm tra hoặc khởi tạo là điều kiện bắt buộc để workload trở nên Healthy, đặt nó trong PostSync có thể khiến nó không bao giờ tới lượt chạy. Selective sync còn có thể bỏ qua hook, nên quy trình không được giả định mọi cách sync đều chạy cùng phép thử.

## 11. Lab: manifest khớp nhưng readiness thất bại

Lab dùng một HTTP server đơn giản trong namespace riêng. Chỉ thực hành trên môi trường bạn quản lý, thay repository URL và chọn image được phép sử dụng.

### Manifest trong Git

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: serving-lab
  namespace: gitops-serving-lab
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: serving-lab
  template:
    metadata:
      labels:
        app: serving-lab
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /definitely-missing-readiness-path
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: serving-lab
  namespace: gitops-serving-lab
spec:
  selector:
    app: serving-lab
  ports:
    - port: 80
      targetPort: http
```

Image dùng tag minh họa cho lab, không phải khuyến nghị phát hành production bằng một tag có thể đổi nội dung. Trong môi trường cần tái tạo chính xác, chọn artifact cố định theo chính sách của đội.

Với cấu hình nginx mặc định, path cố ý không tồn tại làm probe HTTP không đạt. Nếu image của môi trường có cấu hình khác, chọn một path kiểm thử đảm bảo không trả kết quả readiness thành công.

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: serving-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/serving-readiness
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-serving-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Chuẩn bị đúng thư mục Git, quyền và project. Sau khi bắt đầu sync, quan sát từ UI hoặc một cửa sổ kiểm tra khác nếu operation đang chờ:

```bash
argocd app get serving-lab --refresh
kubectl get deployment serving-lab -n gitops-serving-lab
kubectl get pods -n gitops-serving-lab -l app=serving-lab
kubectl describe pods -n gitops-serving-lab -l app=serving-lab
```

Các điểm cần ghi:

- Manifest Deployment đã được lưu theo cấu hình Git.
- Pod có thể ở phase Running nhưng chưa Ready.
- Event probe cho biết request readiness không đạt.
- Health có thể Progressing rồi chuyển theo điều kiện tiến độ/lỗi của workload.
- Không suy từ resource đã apply rằng toàn operation chắc chắn đã Succeeded; operation có thể vẫn chờ health.

Sửa path trong Git về `/` cho HTTP server mặc định, review diff rồi sync. Quan sát rollout và health hội tụ. [Deployment progress và rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 12. Lab tiếp: workload khỏe nhưng Service không phục vụ đúng

Sau khi workload lab đã Ready, thay selector của **Service** trong Git thành giá trị không có trên Pod:

```diff
 spec:
   selector:
-    app: serving-lab
+    app: serving-lab-wrong-target
```

Không sửa selector Deployment trong thử nghiệm này. Sync thay đổi lab rồi đọc:

```bash
argocd app get serving-lab --refresh
kubectl get pods -n gitops-serving-lab --show-labels
kubectl get service serving-lab -n gitops-serving-lab -o yaml
kubectl get endpointslices -n gitops-serving-lab -l kubernetes.io/service-name=serving-lab -o yaml
```

Deployment vẫn có thể khỏe và manifest Service vẫn khớp Git. Với một Service ClusterIP thông thường, không nên mặc định health của Service tự kiểm thử request HTTP tới backend. Quan sát EndpointSlice cho thấy backend phù hợp có được chọn hay không, rồi thử Service từ một client lab có quyền truy cập.

Nếu dùng `kubectl port-forward deployment/serving-lab ...`, bạn đang đi trực tiếp tới Pod thông qua workload, không chứng minh selector Service đang đúng. Phép thử bỏ qua lớp bị lỗi có thể tạo kết luận sai rằng dịch vụ đã sẵn sàng.

Khôi phục selector Service trong Git, review và sync. Sau đó kiểm tra lại backend và request qua Service; nếu ứng dụng có ingress, kiểm tra tiếp entry point thật của môi trường lab.

Hai lượt lab tách biệt hai khoảng trống: cấu hình đã được áp dụng chưa chắc Pod Ready; workload Ready chưa chắc đường phục vụ đúng.

## 13. Chẩn đoán theo lớp thay vì sync lặp

| Triệu chứng | Bằng chứng cần lấy trước |
|---|---|
| Synced nhưng Pod Pending | Scheduling event, quota, tài nguyên và volume |
| Container Running nhưng Pod chưa Ready | Probe, log khởi động và trạng thái dependency |
| ImagePullBackOff | Image reference, registry access và event Pod |
| Workload Healthy nhưng Service lỗi | Selector, port/targetPort và EndpointSlice |
| Service nội bộ đạt nhưng URL ngoài lỗi | DNS, TLS, ingress/gateway và policy đường truy cập |
| Endpoint trả 200 nhưng chức năng lỗi | Nội dung phản hồi, auth, phiên bản và luồng nghiệp vụ |
| PostSync không chạy | Health prerequisite, operation phase và cách sync |
| Wait timeout | Resource đang chờ, conditions và tiến độ; chưa mặc định cần timeout dài hơn |
| Có tài nguyên con lỗi nhưng App Healthy | Health contract của resource cha và status nó cung cấp |

Sync lại cùng cấu hình không tự sửa readiness path sai trong Git, route sai hoặc lỗi code. Hành động đúng là xác định lớp lỗi rồi cập nhật nguồn có thẩm quyền hoặc xử lý dependency theo runbook.

## 14. Điều kiện đóng một đợt phát hành

Một biên bản gọn nên chỉ rõ:

- Revision và bộ artifact đã triển khai.
- Operation cùng sync status hiện hành.
- Health của tài nguyên quan trọng và thời điểm kiểm tra.
- Đường truy cập, nội dung/version và chức năng đã thử.
- Cửa sổ quan sát cùng tín hiệu lỗi/latency liên quan.
- Những giới hạn chưa được kiểm chứng và hành động cần thiết nếu tiêu chí không đạt.

Không phải mọi ứng dụng cần cùng số phép thử, nhưng mỗi tiêu chí phải nối với một khả năng phục vụ có ý nghĩa. Argo CD giúp bảo đảm cluster hướng tới cấu hình khai báo và cung cấp health theo hợp đồng đã biết; đội ứng dụng cần bổ sung bằng chứng rằng cấu hình đó phục vụ đúng phiên bản và đúng nhu cầu của consumer.