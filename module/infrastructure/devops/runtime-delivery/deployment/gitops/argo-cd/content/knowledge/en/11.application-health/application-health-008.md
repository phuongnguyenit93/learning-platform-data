# Liên hệ health với waves, hook và điều kiện chờ trong quy trình triển khai

Trong Argo CD, thứ tự áp dụng chỉ là một phần của quy trình triển khai. Một tài nguyên được gửi tới Kubernetes chưa chắc đã sẵn sàng để bước sau sử dụng. Health, sync wave và hook cùng xác định một operation được phép đi tiếp lúc nào, đang chờ điều kiện gì và phải kết thúc ra sao khi gặp lỗi.

Bài học thuộc chương **Sức khỏe ứng dụng** của module **DEVOPS_ARGO_CD**, tập trung vào cách thiết kế các bước chờ có ý nghĩa và tránh vòng phụ thuộc. Bạn sẽ liên hệ phase với wave, dùng health làm điều kiện hội tụ và xây một quy trình lab có bước trước sync, workload chính và kiểm tra sau triển khai.

## 1. Ba câu hỏi để đọc một bước triển khai

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Phase | Bước này thuộc giai đoạn nào của operation? | `PreSync`, `Sync`, `PostSync` |
| Wave | Trong cùng giai đoạn, nhóm thứ tự nào được xử lý trước? | `-1`, `0`, `1` |
| Điều kiện hoàn thành/health | Đã đủ điều kiện để bước tiếp theo tiếp tục chưa? | Job hoàn thành, Deployment hội tụ, CR báo Ready |

Một annotation wave không tự tạo ra một phép kiểm tra nghiệp vụ. Một health check cũng không tự xây được toàn bộ đồ thị dependency. Thiết kế cần diễn đạt đủ cả thứ tự lẫn điều kiện của những bước phụ thuộc nhau.

Ví dụ ý định:

```text
Kiểm tra điều kiện đã có
    → áp dụng cấu hình nền
    → triển khai workload và chờ hội tụ
    → tạo bước kiểm tra qua Service
    → ghi nhận kết quả operation
```

## 2. Phase được xét trước wave

Các phase thường dùng cho triển khai:

| Phase | Mục đích thường gặp |
|---|---|
| `PreSync` | Hook kiểm tra hoặc chuẩn bị trước khi áp dụng tài nguyên chính |
| `Sync` | Tài nguyên ứng dụng và hook thuộc giai đoạn triển khai chính |
| `PostSync` | Kiểm tra sau khi các điều kiện sync và health cần thiết đã đạt |
| `SyncFail` | Hook xử lý tình huống operation thất bại |

Resource không khai báo hook thường thuộc luồng sync chính. `Skip` biểu đạt resource không được áp dụng theo cơ chế đó; các hook xóa Application có vòng đời riêng ngoài phạm vi phát hành chính của bài.

Argo CD sắp xếp theo phase trước, rồi wave, sau đó các tiêu chí như kind và name. Wave thấp được xét trước wave cao trong cùng phase. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Vì vậy:

```text
PreSync, wave 10
    vẫn ở trước
Sync, wave -100
```

Giảm wave của một Secret thông thường không đưa nó ra trước một Job PreSync nếu cả hai vẫn ở hai phase khác nhau. Đây là nguyên nhân hay gặp khi bootstrap lần đầu thất bại nhưng sync lại trong môi trường đã có tài nguyên cũ dường như chạy được.

## 3. Wave phân nhóm thứ tự, health tạo điều kiện đi tiếp

Khai báo wave trên resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

Giá trị annotation là chuỗi biểu diễn số nguyên. Không cần đánh số liên tiếp; chọn các mức đủ để người đọc hiểu quan hệ phụ thuộc.

Một thiết kế minh họa trong cùng phase Sync:

| Wave | Resource | Điều kiện cần cho bên sử dụng |
|---|---|---|
| `-1` | ConfigMap cấu hình | Dữ liệu cấu hình có mặt theo khai báo |
| `0` | Deployment | Workload hội tụ theo health check |
| `1` | Tài nguyên hoặc bước phụ thuộc workload | Điều kiện bước trước đã đạt |

Nếu resource ở wave trước vẫn không khỏe theo tiêu chí mà operation sử dụng, các bước sau có thể chưa được xử lý. Đừng xem wave chỉ như thứ tự gửi request cách nhau một khoảng sleep cố định.

Argo CD có khoảng trễ giữa các wave để controller khác có thời gian phản ứng; giá trị này không thay thế kiểm tra sẵn sàng của ứng dụng. Không tăng wave delay để che một health check sai hợp đồng.

### Tài nguyên không có health check không tự thành phép kiểm tra dependency

Một ConfigMap tồn tại chưa chứng minh server đã đọc cấu hình. Một Custom Resource được apply chưa chắc operator của nó đã tạo xong hệ thống phía sau nếu chưa có logic health phù hợp.

Khi cần “chờ database thật sự sẵn sàng”, xác định status/condition hoặc bước kiểm tra phản ánh đúng yêu cầu đó. Không đặt một CR vào wave âm rồi mặc định mọi tài nguyên ngoài cluster đã sẵn sàng.

## 4. Hook Job hoàn thành khác với service chạy liên tục

Job là mô hình phù hợp với tác vụ có điểm kết thúc: kiểm tra, migration có giới hạn hoặc smoke test. Pod của Job có thể đang Running nhưng hook vẫn chưa hoàn thành; cần trạng thái thành công hoặc thất bại của công việc.

Ví dụ hook:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: release-check
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: registry.example.com/platform/release-check:1.0.0
          args: ["check-prerequisites"]
```

Image và giao diện lệnh là hợp đồng minh họa, cần thay bằng công cụ thật của đội. Lệnh phải kết thúc với mã phù hợp kết quả kiểm tra; một script ghi lỗi rồi vẫn trả `0` sẽ cung cấp bằng chứng sai cho cả Job và Argo CD.

Kubernetes Job có cơ chế retry và deadline của nó. `backoffLimit` điều khiển giới hạn thử lại; `activeDeadlineSeconds` giới hạn thời gian chạy của Job theo cơ chế Kubernetes. [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Hook cần có tính lặp an toàn. Sync lại hoặc retry không được tạo tác dụng phụ không kiểm soát như áp migration hai lần, gửi giao dịch mới hoặc xóa thêm dữ liệu.

## 5. PostSync có điều kiện vào, không phải chỗ đặt mọi công việc cuối file

PostSync chỉ được thực hiện sau khi những điều kiện sync và health theo cơ chế triển khai đã đạt. Nó thích hợp để kiểm tra ứng dụng sau khi workload sẵn sàng theo health của Argo CD.

Một dependency hợp lệ:

```text
Deployment đạt health
    → PostSync gọi API kiểm tra
```

Một vòng phụ thuộc cần tránh:

```mermaid
flowchart LR
    A[Deployment chờ dữ liệu để Ready] --> B[PostSync tạo dữ liệu]
    B --> C[PostSync chờ Deployment Healthy mới được chạy]
    C --> A
```

Nếu dữ liệu là điều kiện bắt buộc của readiness, bước tạo dữ liệu cần được thiết kế trước hoặc trong luồng thích hợp. Đặt nó vào PostSync khiến operation chờ một điều kiện mà chính bước chưa được chạy mới có thể tạo ra.

Tương tự, Job PreSync không thể dựa vào Service chỉ được tạo ở phase Sync của lần cài đầu. Giá trị wave nhỏ hơn của Service không vượt qua ranh giới phase.

## 6. Vẽ dependency trước khi gán số wave

Đề xuất lập bảng cho từng bước:

| Bước | Cần gì trước? | Điều kiện hoàn thành | Nếu lỗi thì làm gì? |
|---|---|---|---|
| Preflight | Credential và hạ tầng đã có | Kết quả kiểm tra rõ ràng | Dừng trước triển khai chính |
| Cấu hình nền | Nguồn render hợp lệ | Resource đúng có thể được quan sát | Sửa source hoặc quyền |
| Workload | Config/Secret và dependency bắt buộc | Rollout/health đúng generation | Điều tra Pod/controller |
| Smoke test | Đường truy cập cần thử đã tồn tại | Phản hồi và version đúng | Ghi lỗi operation, thực hiện runbook |

Sau đó mới gán phase và wave. Những bước không có dependency thực sự có thể ở cùng nhóm; đánh số mọi resource thành một chuỗi dài làm tăng phụ thuộc mà không đem lại giá trị rõ ràng.

Mỗi cạnh trong đồ thị nên có lý do quan sát được: “B cần A đã Available” tốt hơn “A thường mất khoảng 20 giây”. Thời gian chờ hữu hạn vẫn cần, nhưng không thay thế điều kiện.

## 7. Health check là hợp đồng của gate

Argo CD đọc health theo loại tài nguyên và custom health đang được cấu hình. Với CRD, logic cần dựa vào status mà operator công bố và phân biệt trạng thái của cấu hình hiện tại với trạng thái cũ, chẳng hạn qua observedGeneration khi hợp đồng có field đó. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Hai sai lệch nguy hiểm:

- **Báo khỏe quá sớm:** bước sau bắt đầu khi dependency chưa sẵn sàng.
- **Không bao giờ báo khỏe dù đã đạt yêu cầu:** wave/hook về sau bị chặn vô hạn hoặc tới timeout.

Không sửa health check thành luôn Healthy chỉ để operation đi tiếp. Nếu controller không thể cung cấp tín hiệu phù hợp, cần thiết kế gate hoặc bước kiểm tra khác có chủ đích.

Với app-of-apps, đối tượng Application con là một resource trong Application cha. Annotation wave trên các Application con chưa tự bảo đảm cha hiểu health của workload bên trong nếu health của Application CR chưa được cấu hình đúng. Thiết kế đồng bộ xuyên ứng dụng phải kiểm chứng hợp đồng đó, không chỉ nhìn các số wave.

## 8. Giới hạn thời gian ở mỗi lớp

| Giới hạn | Điều khiển phần nào? | Cần làm rõ khi hết thời gian |
|---|---|---|
| Timeout một request kiểm tra | Một lần HTTP/API call | Request lỗi gì, có retry phù hợp không? |
| Deadline và retry Job | Tác vụ hook trong Kubernetes | Job đã Failed, còn Pod nào, tác dụng phụ đã xảy ra? |
| Deadline tiến độ workload | Controller báo tiến trình rollout | Workload thiếu tiến độ ở bước nào? |
| Timeout lệnh chờ | Client hoặc pipeline | Client dừng chờ, trạng thái operation/resource hiện tại ra sao? |

Một timeout ở CLI không có nghĩa mọi Job hoặc thay đổi ngoài cluster đã được dừng hay hoàn tác. Runbook cần kiểm tra trạng thái thực của tác vụ trước khi thử lại.

Lệnh chờ có thể nêu điều kiện rõ:

```bash
argocd app wait wave-health-lab --sync --health --operation --timeout 300
```

Lệnh này không thay thế deadline nội bộ của Job hoặc logic retry request. Dùng thời gian chờ hữu hạn để pipeline kết thúc có lý do và để người vận hành nhận được bằng chứng hữu ích. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

## 9. Vòng đời hook và giữ bằng chứng lỗi

Với hook có tên cố định, policy như:

```yaml
argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
```

giúp quản lý tài nguyên giữa các lần chạy và dọn theo kết quả thành công. Chính sách cleanup cần được thiết kế cùng nơi giữ log. Nếu hook đã được xóa, người trực sự cố vẫn cần cách tra được kết quả đã xảy ra.

Không kết hợp nhiều bộ dọn độc lập với TTL quá ngắn khi chưa thử toàn bộ operation. Argo CD cần quan sát kết quả hook để quyết định bước tiếp theo; tài nguyên biến mất sớm có thể làm việc đánh giá khó hiểu.

Các resource hỗ trợ như ServiceAccount hoặc ConfigMap không có điểm kết thúc công việc giống Job. Nếu một hook cần chúng xuyên suốt nhiều bước, quản lý chúng như tài nguyên ổn định phù hợp có thể rõ ràng hơn việc dùng cleanup của hook không được hiểu đầy đủ.

### Hook lỗi không có nghĩa tự rollback

PostSync smoke test thất bại có thể làm operation thất bại trong khi workload mới đã được áp dụng và vẫn chạy. Ghi nhận trạng thái lỗi không tự đảo ngược image, schema dữ liệu hay tác dụng phụ của bước trước.

Kế hoạch phát hành cần quyết định tiếp theo: sửa tiến, thay cấu hình về bản đã biết, hoặc xử lý dữ liệu theo runbook. Không đặt “Job lỗi” bằng “cluster đã trở lại trạng thái cũ”.

## 10. Lab triển khai có ba phase và nhiều wave

Lab dưới đây chỉ dùng dữ liệu công khai và HTTP server thử nghiệm. Chuẩn bị namespace `gitops-wave-lab` tồn tại trước bằng cơ chế nền tảng của môi trường, vì Job PreSync cũng cần namespace đó ngay từ đầu.

Giả sử repository chứa thư mục `labs/wave-health` với các manifest sau. Các image tag minh họa có thể thay bằng artifact nội bộ được phép; ghim digest nếu quy trình cần khả năng tái tạo chính xác.

### 10.1. PreSync kiểm tra giả lập thứ tự

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: wave-preflight
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: preflight
          image: busybox:stable
          command: ["sh", "-c", "echo lab-preflight; sleep 3; exit 0"]
```

Đây là bước giả lập để quan sát phase, không kiểm tra prerequisite nghiệp vụ thật. Trong môi trường thật, thay bằng phép kiểm tra có điều kiện và kết quả rõ ràng.

### 10.2. ConfigMap ở wave âm

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-web-content
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
data:
  index.html: |
    wave-lab-v1
```

Không có annotation hook nên đây là resource trong phase Sync. Wave `-1` giúp nó được xử lý trước workload trong cùng phase.

### 10.3. Deployment ở wave 0

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: wave-web
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: wave-web
  template:
    metadata:
      labels:
        app: wave-web
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
          volumeMounts:
            - name: content
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: content
          configMap:
            name: wave-web-content
```

Readiness gọi trực tiếp endpoint của container, không phụ thuộc vào Service sẽ được tạo ở wave sau. Điều này tránh đặt một prerequisite của health vào bước chưa được xử lý.

### 10.4. Service ở wave 1

```yaml
apiVersion: v1
kind: Service
metadata:
  name: wave-web
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "1"
spec:
  selector:
    app: wave-web
  ports:
    - port: 80
      targetPort: http
```

Với ví dụ này, việc đặt Service sau Deployment nhằm quan sát gate giữa hai wave. Một thiết kế production có thể đặt Service sớm hơn nếu dependency thực tế yêu cầu và không tạo vòng chờ.

### 10.5. PostSync kiểm tra nội dung qua Service

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: wave-smoke
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-5"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: busybox:stable
          command:
            - sh
            - -c
            - wget -T 5 -qO- http://wave-web/ | grep -qx 'wave-lab-v1'
```

Wave `-5` của Job không đưa nó lên trước phase Sync. Nó vẫn là PostSync và chỉ tới lượt sau điều kiện của phase đó. Phép kiểm tra xác nhận nội dung qua Service, vượt quá việc chỉ biết container đang Running.

Đây là đường nội bộ trong cluster lab; nó chưa kiểm chứng public DNS, TLS hoặc ingress. Chọn thêm phép thử ở đúng vị trí consumer nếu mục tiêu triển khai cần các lớp đó.

### 10.6. Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wave-health-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/wave-health
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-wave-lab
```

Thay URL bằng repository thật, bảo đảm quyền nguồn/project/cluster phù hợp và namespace đã được chuẩn bị. Không bật automated sync trong lab để có thể chủ động quan sát từng thay đổi.

## 11. Quan sát một lần chạy thành công

Sau khi tạo Application theo quy trình lab:

```bash
argocd app get wave-health-lab --refresh
argocd app diff wave-health-lab
argocd app sync wave-health-lab
```

Trong khi operation chạy, có thể dùng UI hoặc một phiên đọc khác:

```bash
argocd app get wave-health-lab
kubectl get jobs -n gitops-wave-lab
kubectl get deployment wave-web -n gitops-wave-lab -o yaml
kubectl get pods -n gitops-wave-lab
kubectl get service wave-web -n gitops-wave-lab
```

Ghi lại thứ tự có bằng chứng: preflight hoàn thành, ConfigMap có mặt, Deployment đạt health, Service có mặt, smoke test trả kết quả. Hook thành công có thể đã được dọn theo policy; chuẩn bị nơi thu log nếu cần theo dõi lịch sử chi tiết.

Không chỉ đọc giờ tạo các resource còn lại rồi suy ra toàn bộ thứ tự. Tài nguyên được tái sử dụng hoặc đã dọn có thể làm snapshot cuối thiếu những bước cần chứng minh.

## 12. Thử lỗi có kiểm soát để hiểu điều kiện chờ

Thực hiện từng tình huống riêng trong Git lab và khôi phục trước khi chuyển tình huống khác.

| Thử nghiệm | Quan sát mong đợi | Bài học |
|---|---|---|
| Preflight đổi `exit 0` thành `exit 1` | Hook lỗi, các bước chính chưa được phát hành như một full sync thành công | PreSync là gate trước sync chính |
| Readiness của Deployment đổi sang path không có | Deployment chưa đạt health; wave Service về sau có thể chưa tới lượt | Wave trước không khỏe có thể chặn tiến trình |
| Service selector đổi sang label không có Pod | Workload có thể khỏe nhưng PostSync request thất bại | Smoke test đo thêm đường phục vụ |
| Smoke test mong nội dung sai | Job thất bại sau khi workload đã được triển khai | Operation lỗi chưa có nghĩa tự rollback |
| Preflight chờ quá deadline Job | Job có giới hạn thất bại rõ | Điều kiện chờ cần hữu hạn và chẩn đoán được |

Trong thử readiness lỗi, đừng khẳng định Service cũ chắc chắn biến mất: nếu Service đã tồn tại từ lần sync trước, nó có thể vẫn ở đó. Phân biệt tài nguyên mới được apply trong operation với tài nguyên còn lại từ trạng thái cũ.

Tương tự, một PreSync lỗi trong lần nâng cấp không xóa workload đang chạy của bản trước. Việc dừng triển khai mới và trạng thái dịch vụ hiện hữu là hai câu hỏi khác nhau.

## 13. Chẩn đoán khi operation đứng chờ

Đề xuất điều tra theo thứ tự:

1. Đọc operation message để biết phase, resource hoặc hook đang chờ.
2. Xác định wave của resource đó và những bước phụ thuộc chưa tới lượt.
3. Đọc health/conditions đúng generation của resource đang chờ.
4. Với Job, đọc Pod, event, log, deadline và số lần retry.
5. Với workload, đọc rollout, readiness, scheduling và dependency.
6. Vẽ lại dependency nếu bên cung cấp điều kiện nằm ở phase/wave sau.
7. Sửa nguồn khai báo hoặc thành phần lỗi, rồi thử lại theo runbook.

Các lệnh đọc minh họa:

```bash
kubectl describe job wave-preflight -n gitops-wave-lab
kubectl logs job/wave-preflight -n gitops-wave-lab
kubectl describe deployment wave-web -n gitops-wave-lab
kubectl logs job/wave-smoke -n gitops-wave-lab
kubectl get events -n gitops-wave-lab --sort-by=.metadata.creationTimestamp
```

Nếu Job đã được dọn, không có resource để đọc log trực tiếp; dùng bằng chứng đã thu hoặc hệ thống logging phù hợp. Đừng bỏ qua health hoặc gắn `Skip` chỉ để thoát chờ mà chưa đánh giá công việc đang bị bỏ qua.

## 14. Các ranh giới cần nhớ

### Full sync, selective sync và tối ưu chỉ apply resource OutOfSync

Hook không chạy trong selective sync theo cơ chế được tài liệu mô tả. Nếu phát hành phụ thuộc migration hoặc smoke hook, quy trình chọn riêng một resource cần được đánh giá rõ thay vì coi nó tương đương full sync.

`ApplyOutOfSyncOnly` là một sync option khác với việc người dùng chọn riêng resource để sync; tài liệu hiện hành mô tả hook vẫn chạy trong cơ chế tối ưu này. Kiểm tra phiên bản và quy trình thực tế trước khi xây gate dựa vào giả định. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

### Nhiều Application không tự chia sẻ một wave scheduler

Wave trên resource trong một Application không tạo giao dịch hoặc thứ tự toàn cục giữa mọi Application khác. Nếu cần dependency xuyên ứng dụng, chọn mô hình điều phối phù hợp và kiểm chứng health của cấp được điều phối.

### Helm hook cần được ánh xạ đúng

Chart có hook Helm có thể được Argo CD ánh xạ sang phase tương ứng, nhưng semantics vòng sync không giống toàn bộ vòng đời Helm release. Khi ứng dụng có hook Argo CD riêng, cần xem quy tắc tương tác với Helm hooks của phiên bản đang chạy; không tự trộn hai cơ chế rồi giả định mọi hook đều tiếp tục hoạt động. [Helm Hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

## 15. Tiêu chí một quy trình chờ có thể vận hành

Một quy trình tốt cần chỉ rõ mỗi bước chờ ai, chờ điều kiện gì, điều kiện có thuộc cấu hình hiện tại không, thời gian tối đa bao lâu và bằng chứng lỗi nằm ở đâu. Nó cũng cần nêu tác dụng phụ nào đã xảy ra nếu operation thất bại hoặc bị dừng.

Health cung cấp tín hiệu hội tụ, wave tổ chức thứ tự trong phase, còn hook gắn công việc vào các mốc của operation. Khi ba phần cùng phản ánh đúng dependency, Argo CD có thể dừng ở đúng điểm lỗi và người vận hành giải thích được vì sao bước tiếp theo chưa chạy.