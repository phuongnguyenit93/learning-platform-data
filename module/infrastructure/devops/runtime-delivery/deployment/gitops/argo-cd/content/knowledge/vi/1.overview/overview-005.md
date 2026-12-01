# Phân biệt trạng thái đồng bộ với sức khỏe ứng dụng

Một Application có thể đã `Synced` nhưng dịch vụ vẫn lỗi. Ngược lại, một Application có thể `OutOfSync` trong khi phiên bản đang chạy vẫn phục vụ bình thường. Hai trạng thái này trả lời hai câu hỏi khác nhau: **cấu hình có khớp đích không** và **tài nguyên có đạt điều kiện sức khỏe không**.

Trong chương **Tổng quan** của module `DEVOPS_ARGO_CD`, bài học này giúp bạn đọc tín hiệu Argo CD trước khi sync, xử lý drift, rollback hoặc kết luận một lần triển khai đã hoàn tất. Cách đọc đó áp dụng cho Application dùng YAML, Helm/Kustomize và các Application do ApplicationSet sinh ra.

## 1. Ba câu hỏi cần tách riêng

Argo CD phân biệt trạng thái đồng bộ, sức khỏe và kết quả thao tác đồng bộ. Sync status mô tả quan hệ giữa live state và target state; health mô tả kết quả đánh giá sức khỏe; sync operation status mô tả một lần đồng bộ cụ thể. [Argo CD Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/)

| Câu hỏi | Tín hiệu cần xem | Điều không thể suy ra chỉ từ tín hiệu này |
|---|---|---|
| Cluster có khớp cấu hình mà Application đang theo dõi không? | Sync status | Người dùng có thực hiện được nghiệp vụ hay không |
| Tài nguyên có đạt điều kiện sức khỏe được đánh giá không? | Health status | Cluster đang chạy đúng revision mà nhóm muốn phát hành hay không |
| Lần sync đang chạy hay kết thúc thế nào? | Operation status và message | Trạng thái hiện tại sẽ mãi giống kết quả của lần sync đó |

Ví dụ, nhóm thay image trong Git rồi chờ phê duyệt sync. Bản cũ có thể vẫn `Healthy`, còn Application đã `OutOfSync` vì target state chuyển sang bản mới. Nếu bản mới triển khai đúng cấu hình nhưng không khởi động được, sync status có thể thành `Synced` trong khi health chưa tốt.

Một kết luận vận hành tốt phải nêu cả ngữ cảnh: “Application đang `Synced` tại commit X, Deployment còn `Progressing` vì chưa có replica mới sẵn sàng”, thay vì chỉ nói “Argo CD đã xanh”.

## 2. Sync status đo sự khớp của cấu hình

Các giá trị thường gặp:

| Giá trị | Cách đọc |
|---|---|
| `Synced` | Desired manifests và live resources khớp theo phạm vi, cách so sánh và ngoại lệ hiện hành |
| `OutOfSync` | Có khác biệt cần đọc: thiếu, thừa hoặc khác cấu hình tài nguyên |
| `Unknown` | Chưa xác định được trạng thái đồng bộ đáng tin cậy; cần xem thông báo lỗi/conditions |

Desired manifests phải được hiểu theo Application cụ thể: nguồn, revision, đường dẫn và đầu vào dựng manifest. Repository server sinh manifest từ những thông tin này trước khi đối chiếu. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Do đó, `Synced` cần đi kèm ít nhất ba giới hạn:

- **Đúng đích:** Application có thể đang khớp một commit được pin từ trước, trong khi nhóm muốn phát hành commit khác.
- **Đúng phạm vi:** Application không đại diện cho mọi tài nguyên và mọi dependency trong hệ thống.
- **Đúng quy tắc so sánh:** các trường bị bỏ qua không còn cung cấp cùng mức phát hiện chênh lệch như trường được so sánh.

Quy tắc `ignoreDifferences` có thể loại một số trường khỏi tính diff. Ngoài ra, API, webhook hoặc controller có thể biến đổi đối tượng sau khi áp dụng; cần phân tích chính xác trường khác biệt. [Argo CD Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

Ví dụ, Git và Deployment live đều chứa `image: registry.example.invalid/team/api:does-not-exist`. Cấu hình image có thể khớp hoàn toàn, nhưng node không thể kéo image đó. Sync status không xác thực sự tồn tại hay tính đúng đắn nghiệp vụ của một image chỉ vì chuỗi cấu hình giống nhau.

## 3. Health đo kết quả đánh giá tài nguyên

Health là kết quả một phép đánh giá theo loại tài nguyên, không phải một phép thử duy nhất cho mọi ứng dụng. Những giá trị thường gặp bao gồm:

| Giá trị | Ý nghĩa vận hành |
|---|---|
| `Healthy` | Đạt các điều kiện mà health check đang kiểm tra |
| `Progressing` | Chưa khỏe, còn đang chờ tiến trình hoặc có khả năng đạt trạng thái khỏe |
| `Degraded` | Có dấu hiệu lỗi hoặc không đạt điều kiện trong giới hạn được đánh giá |
| `Suspended` | Tài nguyên bị tạm dừng và đang chờ được tiếp tục |
| `Missing` | Tài nguyên cần đánh giá không tồn tại trong cluster |
| `Unknown` | Không xác định được sức khỏe, chẳng hạn khi phép đánh giá lỗi |

Đây là các mã trạng thái health được định nghĩa trong GitOps Engine mà Argo CD sử dụng; chúng không phải các mức phần trăm khả dụng. [GitOps Engine: định nghĩa health status](https://raw.githubusercontent.com/argoproj/gitops-engine/master/pkg/health/health.go)

Đọc thêm message để biết đang chờ gì. Hai tài nguyên cùng `Progressing` có thể có nguyên nhân rất khác nhau: Deployment chờ replica mới, PVC chờ volume, hoặc Ingress chờ thông tin địa chỉ được controller cập nhật.

### Deployment được đánh giá qua thông tin rollout

Health check của Deployment xem trạng thái controller quan sát generation, replica đã cập nhật, replica cũ còn tồn tại, replica mới khả dụng và dấu hiệu vượt progress deadline. Deployment bị pause có thể được đánh giá `Suspended`. Vì vậy, việc API chấp nhận một manifest chưa đồng nghĩa rollout đã khỏe. [GitOps Engine: health check của Deployment](https://raw.githubusercontent.com/argoproj/gitops-engine/master/pkg/health/health_deployment.go)

Ví dụ:

```text
Git và live cùng yêu cầu 3 replica, image phiên bản mới
                         |
                         v
Sync status có thể đã là Synced
                         |
                         v
Mới có 1 replica mới khả dụng -> Health còn Progressing
```

Đây là một mô hình diễn giải, không phải công thức đánh giá duy nhất. Khi đọc kết quả thực tế, xem Deployment conditions và message tương ứng với phiên bản Argo CD/controller đang vận hành.

### Health không thay thế kiểm thử dịch vụ

Một Deployment có thể có đủ replica khả dụng nhưng API trả kết quả nghiệp vụ sai, tài khoản không đăng nhập được hoặc hệ thống thanh toán bị lỗi. Những tín hiệu đó chỉ được phản ánh nếu kiểm tra đang có thực sự đo được chúng.

Kubernetes readiness probe quyết định khi nào container được coi là sẵn sàng nhận lưu lượng; liveness probe phục vụ phát hiện tình trạng cần khởi động lại; startup probe bảo vệ giai đoạn khởi động. Một HTTP readiness probe trỏ đến đường dẫn luôn trả `200` sẽ không tự kiểm chứng mọi dependency hay luồng nghiệp vụ. [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

Với một cửa hàng trực tuyến, nên phân biệt:

| Lớp bằng chứng | Ví dụ câu hỏi |
|---|---|
| Cấu hình | Image và manifest nào đang được triển khai? |
| Rollout/tài nguyên | Replica mới có khả dụng và tài nguyên cần thiết đã sẵn sàng chưa? |
| Giao tiếp dịch vụ | Request có đi qua Service/Ingress đến ứng dụng không? |
| Nghiệp vụ | Người dùng có xem sản phẩm, thêm giỏ hàng và đặt đơn được không? |

Một nhãn health chỉ bao phủ phần mà phép đánh giá của nó quan sát được.

## 4. Health tổng thể có phạm vi tổng hợp cụ thể

Argo CD suy ra health của Application từ các tài nguyên con trực tiếp được thể hiện trong nguồn ứng dụng. Health của một tài nguyên không tự động kế thừa toàn bộ nhãn health của mọi tài nguyên hậu duệ; phép đánh giá đọc dữ liệu của chính tài nguyên đó. Với custom resource, controller cần công bố trạng thái có ý nghĩa và health check cần hiểu trạng thái đó. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Hãy hình dung cây tài nguyên:

```text
Application
└── Deployment
    ├── ReplicaSet mới
    │   └── Pod mới
    └── ReplicaSet cũ
        └── Pod cũ
```

Không nên diễn giải cây này thành “bất kỳ Pod nào màu đỏ thì Application luôn cùng màu đỏ”. Deployment health được tính từ trạng thái Deployment và logic rollout, vốn có thể tổng hợp một phần thông tin của các đối tượng con. Một Pod cũ đang kết thúc và Pod mới phục vụ tốt cần được hiểu trong ngữ cảnh rollout.

Với CRD/operator, đừng coi việc thiếu một đánh giá health hữu ích là bằng chứng tài nguyên đã sẵn sàng. Trước khi dựa vào health để chặn hoặc cho phép triển khai tiếp, hãy kiểm tra loại tài nguyên đó có health check phù hợp chưa, và controller cập nhật `status`/`observedGeneration` như thế nào.

## 5. Operation status là kết quả của một lần thực hiện

Operation có thể đang chạy, thành công hoặc thất bại. Nó có thời điểm, revision và message riêng. Một kết quả thành công trong lịch sử không bảo đảm cấu hình vẫn khớp sau khi có commit mới hay thao tác trực tiếp vào cluster.

Ngược lại, `Synced` cũng không bảo đảm operation đã kết thúc thành công. Ví dụ, các tài nguyên chính đã khớp cấu hình nhưng một `PostSync` Job kiểm thử bị lỗi. Argo CD thực hiện PostSync sau khi phần sync thành công và tài nguyên khỏe; nếu hook thất bại thì toàn bộ operation vẫn bị đánh dấu thất bại. [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

Một trích đoạn trạng thái minh họa:

```yaml
status:
  sync:
    status: Synced
    revision: "<commit-SHA-dang-duoc-so-sanh>"
  health:
    status: Progressing
  operationState:
    phase: Running
    message: "<thong-diep-ve-tai-nguyen-hoac-hook-dang-cho>"
```

Đoạn này chỉ minh họa các trường cần đọc, không dùng để apply. Diễn giải: cấu hình đang khớp đích được so sánh, health chưa đạt và operation vẫn chưa kết thúc. Không có mâu thuẫn giữa ba trường.

Khi điều tra, đọc revision và thời gian cùng operation. Nếu không, bạn có thể vô tình dùng kết quả lần sync hôm qua để giải thích trạng thái của commit vừa được merge.

## 6. Ma trận chẩn đoán: kết hợp sync và health

| Sync | Health | Một tình huống có thể xảy ra | Kiểm tra trước |
|---|---|---|---|
| `Synced` | `Healthy` | Cấu hình khớp, tài nguyên đạt điều kiện kiểm tra | Xác nhận đúng revision và thử dịch vụ/nghiệp vụ |
| `Synced` | `Progressing` | Manifest đã áp dụng nhưng rollout hoặc cấp tài nguyên chưa xong | Message, conditions, generation, replica, sự kiện |
| `Synced` | `Degraded` | Cấu hình khớp nhưng tài nguyên biểu lộ lỗi | Image, probe, log, dependency, progress deadline |
| `Synced` | `Suspended` | Cấu hình tạm dừng được áp dụng đúng | Việc pause/suspend có chủ ý hay không |
| `OutOfSync` | `Healthy` | Bản đang chạy khỏe nhưng chưa khớp thay đổi mới hoặc có drift | Diff và revision trước khi quyết định sync |
| `OutOfSync` | `Missing` | Có tài nguyên khai báo chưa tồn tại | Tài nguyên chưa sync, bị xóa, sai namespace hay tạo thất bại |
| `OutOfSync` | `Degraded` | Vừa có cấu hình lệch, vừa có lỗi vận hành | Phân tích diff và lỗi riêng; xác định quan hệ nguyên nhân |
| `Unknown` | Bất kỳ | Chưa so sánh được đích/live đầy đủ | Conditions và lỗi repo, render, quyền hoặc API |

Các dòng là tình huống minh họa, không phải suy luận bắt buộc từ một cặp nhãn. Ví dụ, `OutOfSync` + `Healthy` không đủ để quyết định “cứ sync ngay”: diff có thể là một lần xóa tài nguyên quan trọng đang chờ phê duyệt.

Với `Progressing`, thời gian rất quan trọng. Sau vài giây triển khai, đây có thể là diễn tiến bình thường. Kéo dài quá ngân sách rollout thì cần điều tra. Không có một ngưỡng thời gian duy nhất phù hợp cho mọi ứng dụng, chẳng hạn API nhỏ và StatefulSet cần khôi phục dữ liệu.

## 7. Quy trình đọc trạng thái bằng CLI

Các lệnh dưới đây dùng Application thử nghiệm `health-lab`, namespace workload `health-lab`. Thay tên theo môi trường thật và bảo đảm CLI/kubectl đang trỏ đúng Argo CD/cluster.

### Bước 1 — Lấy trạng thái Application và operation

```bash
argocd app get health-lab --refresh --show-operation
argocd app get health-lab -o yaml
argocd app get health-lab --output tree=detailed
```

`--refresh` yêu cầu làm mới dữ liệu khi đọc; `--show-operation` hiển thị thông tin operation; chế độ cây giúp tìm tài nguyên đang cần chú ý. [Lệnh argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Ghi lại: revision đang so sánh, sync status, health, operation phase/message và conditions. Refresh không phải một lệnh yêu cầu sync, nhưng khi auto-sync bật thì kết quả so sánh mới có thể dẫn đến một lần sync theo chính sách.

### Bước 2 — Nếu có diff, xem đúng thay đổi

```bash
argocd app diff health-lab
```

Tách câu hỏi “cấu hình nào khác” khỏi câu hỏi “tài nguyên nào đang lỗi”. Hai câu hỏi có thể liên quan nhưng cần bằng chứng nối chúng với nhau.

### Bước 3 — Đi xuống tài nguyên cụ thể

```bash
kubectl -n health-lab get deployment web -o yaml
kubectl -n health-lab describe deployment web
kubectl -n health-lab get pods -l app=health-lab-web
kubectl -n health-lab get events --sort-by=.metadata.creationTimestamp
```

Trong Deployment, xem `metadata.generation`, `status.observedGeneration`, replica cập nhật/khả dụng và conditions. Với Pod lỗi, xem events/describe trước rồi lấy log của đúng Pod và container. Không in Secrets hoặc cấu hình nhạy cảm vào báo cáo xử lý sự cố.

### Bước 4 — Chờ điều kiện cần thiết với thời gian hữu hạn

```bash
argocd app wait health-lab --sync --health --timeout 180
```

Lệnh có thể chờ điều kiện sync và health; `--operation` dành cho việc chờ operation không còn pending. Các cờ phục vụ điều kiện khác nhau, vì vậy chọn rõ điều kiện mà bước kiểm tra cần. [Lệnh argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

Timeout nghĩa là điều kiện chờ chưa đạt trong khoảng đã chọn. Nó chưa chỉ ra nguyên nhân và không tự khôi phục ứng dụng. Sau timeout, giữ nguyên bằng chứng trạng thái/message để điều tra thay vì tăng timeout vô hạn.

## 8. Thực hành: tạo tình huống Synced nhưng chưa Healthy

### Điều kiện thực hành

Dùng cluster thử nghiệm, namespace `health-lab` đã tồn tại và Application `health-lab` trỏ đến thư mục Git chứa hai tài nguyên bên dưới. Đặt chế độ sync thủ công trong bài thực hành để quan sát từng bước. Argo CD cần quyền triển khai tài nguyên tại namespace này.

Không có custom health check ghi đè Deployment. Khi Application được sinh từ ApplicationSet hoặc do ứng dụng khác quản lý, hãy thay đổi cấu hình tại nguồn sở hữu chính xác.

### Bước A — Tạo baseline khỏe

Lưu vào thư mục nguồn Git của Application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 1
  progressDeadlineSeconds: 60
  selector:
    matchLabels:
      app: health-lab-web
  template:
    metadata:
      labels:
        app: health-lab-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: health-lab-web
  ports:
    - port: 80
      targetPort: http
```

Commit và push đến revision/nhánh Application đang theo dõi, sau đó:

```bash
argocd app get health-lab --refresh
argocd app diff health-lab
argocd app sync health-lab
argocd app wait health-lab --sync --health --timeout 180
```

Nếu baseline chưa khỏe, giải quyết lỗi image/network/quota trước. Không tiếp tục tạo lỗi probe khi môi trường vốn đã có lỗi khác.

### Bước B — Đổi readiness probe thành một đường dẫn sai

Trong Git, chỉ đổi:

```yaml
readinessProbe:
  httpGet:
    path: /this-path-is-not-provided-by-the-lab
    port: http
  periodSeconds: 5
  failureThreshold: 2
```

Commit, push, kiểm tra diff rồi sync. Với image Nginx mặc định của bài, đường dẫn này không được cung cấp nên probe dự kiến trả lỗi. Đây là lỗi được chủ động tạo trong môi trường thực hành.

```bash
argocd app get health-lab --refresh
argocd app diff health-lab
argocd app sync health-lab
```

Trong khi lệnh sync đang chờ, dùng cửa sổ terminal khác để quan sát:

```bash
argocd app get health-lab --refresh --show-operation
kubectl -n health-lab get deployment web
kubectl -n health-lab get pods -l app=health-lab-web
kubectl -n health-lab describe deployment web
```

Các điểm cần ghi nhận:

- Probe path trong live Deployment có thể đã khớp Git, nên sync status có thể đã `Synced`.
- Pod mới không đạt readiness, Deployment còn `Progressing` trong giai đoạn chờ.
- Khi Deployment ghi nhận vượt progress deadline, health có thể thành `Degraded`; xem condition và message để xác nhận.
- Rolling update có thể giữ Pod cũ còn phục vụ. Vì vậy, “request vẫn trả thành công” chưa chứng minh bản mới đã rollout xong.

Kubernetes báo tiến trình rollout thông qua conditions; `ProgressDeadlineExceeded` là một dấu hiệu rollout không tiến triển trong thời gian cấu hình, không tự động thực hiện rollback Deployment. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

### Bước C — Khôi phục cấu hình và kiểm tra lại

Hoàn tác đúng thay đổi probe trong Git, commit/push rồi sync lại sau khi operation trước đã kết thúc hoặc được xử lý phù hợp:

```bash
argocd app sync health-lab
argocd app wait health-lab --sync --health --timeout 180
kubectl -n health-lab rollout status deployment/web --timeout=180s
```

Xác nhận revision của bản sửa và Deployment đã rollout. Để kiểm tra đường phục vụ qua Service, mở port-forward:

```bash
kubectl -n health-lab port-forward service/web 8080:80
```

Trong cửa sổ terminal khác, mở `http://localhost:8080/` hoặc dùng HTTP client để xác nhận trang Nginx của bài. Dừng port-forward khi hoàn tất. Kiểm tra này xác nhận đường thử qua Service trong bài, chưa kiểm tra DNS/Ingress công khai hay nghiệp vụ của một ứng dụng thật.

### Bảng quan sát cần hoàn thành

| Mốc | Revision | Sync status | Health | Operation | Bằng chứng cấp tài nguyên |
|---|---|---|---|---|---|
| Baseline | Ghi SHA | Ghi thực tế | Ghi thực tế | Ghi phase | Replica/conditions |
| Probe sai vừa áp dụng | Ghi SHA | Ghi thực tế | Ghi thực tế | Ghi phase/message | Probe failure và rollout |
| Sau khi chờ deadline | Ghi SHA | Ghi thực tế | Ghi thực tế | Ghi phase/message | Deployment condition |
| Khôi phục | Ghi SHA | Ghi thực tế | Ghi thực tế | Ghi phase/message | Replica mới khả dụng |

## 9. Dùng các trạng thái để đặt điều kiện hoàn tất triển khai

Với một dịch vụ HTTP, một điều kiện hoàn tất có thể gồm:

1. Application đã quan sát đúng revision được phê duyệt.
2. Không còn diff ngoài các ngoại lệ đã được giải thích.
3. Các tài nguyên cần thiết đạt health phù hợp, không còn rollout treo.
4. Operation và các hook bắt buộc đã hoàn tất thành công.
5. Kiểm thử đường truy cập/nghiệp vụ và chỉ số vận hành đạt tiêu chí của dịch vụ.

Đây là ví dụ thiết kế tiêu chí cho nhóm, không phải một định nghĩa mặc định áp dụng cho mọi workload. Job theo lô, dịch vụ nền, operator và hệ thống có rollout nhiều giai đoạn cần tiêu chí tương ứng.

Khi thêm custom health check, mục tiêu là phản ánh đúng trạng thái của tài nguyên. Đừng trả về `Healthy` vô điều kiện để bỏ qua một rollout treo. Một phép kiểm tra thiếu hiểu biết về `observedGeneration` còn có thể đọc điều kiện khỏe của cấu hình cũ và đánh giá nhầm cấu hình vừa thay đổi.

Cũng không nên tự rollback chỉ vì xuất hiện `OutOfSync`: đó có thể là một thay đổi mới đang chờ triển khai. Nếu đã `Synced` nhưng nghiệp vụ lỗi, cần quyết định sửa tiến hay hoàn tác dựa trên nguyên nhân, mức ảnh hưởng và tương thích dữ liệu; bấm sync lại cùng cấu hình không tự chữa mọi lỗi ứng dụng.

## 10. Tự đánh giá

Hãy giải thích các tình huống sau bằng cả sync, health, operation và bằng chứng cần lấy:

- Bản cũ vẫn phục vụ tốt, Git vừa được merge một image mới nhưng chưa sync.
- Live và Git đều chứa probe path sai, Pod mới chưa sẵn sàng.
- Tài nguyên chính khỏe nhưng PostSync Job kiểm thử thất bại.
- Lần sync trước thành công, sau đó một người chỉnh trực tiếp Deployment.
- Application `Healthy` nhưng một luồng thanh toán thực tế trả lỗi.
- Custom resource có điều kiện `Ready=True`, nhưng condition đó được ghi cho generation cũ.

Đọc sync để biết cấu hình có khớp đích; đọc health để biết tài nguyên đạt điều kiện nào; đọc operation để hiểu lần thực hiện; kiểm tra dịch vụ để biết người dùng thực sự nhận được kết quả gì. Bốn lớp bằng chứng này giúp tránh triển khai lại hoặc rollback khi chưa xác định đúng vấn đề.
