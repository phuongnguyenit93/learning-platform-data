# Đánh giá Progressive Syncs và điều kiện bật theo phiên bản

Progressive Syncs cho phép ApplicationSet điều phối việc đồng bộ nhiều Application theo từng nhóm. Một thay đổi có thể đi qua dev, dừng ở QA để kiểm tra, rồi tiếp tục sang từng phần của prod. Giá trị của cơ chế này nằm ở việc hạn chế phạm vi thay đổi cùng lúc và dùng trạng thái của nhóm trước làm điều kiện cho nhóm sau.

Trong module **DEVOPS_ARGO_CD**, đây là một lựa chọn vận hành phân phối ứng dụng Kubernetes theo GitOps: Git lưu cấu hình mong muốn; ApplicationSet sinh Application; Argo CD đối soát và thực hiện sync; Kubernetes triển khai workload. Muốn đánh giá Progressive Syncs đúng, cần kiểm tra cả phiên bản, cấu hình controller, chất lượng health check và các đường sync có thể vượt qua thứ tự dự kiến.

Bài học xây dựng một phép thử có thể lặp lại với Helm, một gate QA thủ công và một lần triển khai lỗi. Các địa chỉ repo, commit và tên môi trường trong ví dụ là dữ liệu minh họa; cần thay bằng tài nguyên lab thực tế trước khi chạy.

## 1. Progressive Syncs điều phối ở cấp nào?

Một Application thường chứa nhiều resource như Deployment, Service, ConfigMap hoặc một custom resource. ApplicationSet lại quản lý tập hợp nhiều Application. Progressive Syncs hoạt động ở cấp tập hợp đó: chọn các Application theo nhãn, phân nhóm rồi quyết định Application nào được bắt đầu sync tiếp.

```mermaid
flowchart TD
    G[Git: cấu hình ApplicationSet và workload] --> S[ApplicationSet controller]
    S --> D[Nhóm dev]
    D --> H1{Đủ điều kiện sức khỏe?}
    H1 -->|Có| Q[Nhóm QA: sync thủ công]
    Q --> H2{QA đã sync và khỏe?}
    H2 -->|Có| P[Nhóm prod: giới hạn số Application đồng thời]
    H1 -->|Chưa| W1[Chẩn đoán dev]
    H2 -->|Chưa| W2[Chờ kiểm tra hoặc xử lý QA]
```

Đừng dùng tên gọi “progressive” để suy ra rằng mọi lớp triển khai đều được điều khiển như nhau:

| Nhu cầu | Cơ chế phù hợp để xem xét |
|---|---|
| Namespace, migration Job rồi Deployment trong một Application | Sync phases, hooks và sync waves |
| Nhiều Application đi theo nhóm dev, QA, prod | ApplicationSet RollingSync |
| Chia lưu lượng 5%, 20%, 100% trong một dịch vụ | Rollout controller và cơ chế quản lý traffic tương ứng |
| Đánh giá latency, tỷ lệ lỗi trước khi tăng traffic | Hệ thống phân tích chỉ số hoặc rollout controller có tích hợp phân tích |
| Quan hệ phụ thuộc bất kỳ giữa nhiều ApplicationSet | Cần thiết kế điều phối riêng; không suy ra từ một danh sách steps |

Sync waves sắp thứ tự resource trong một lần sync của một Application. Đặt annotation wave lên các Application thuộc nhiều bộ quản lý khác nhau không tự tạo ra một RollingSync toàn hệ thống. Có thể kết hợp hai cấp: RollingSync chọn Application tiếp theo; bên trong Application đó, sync waves sắp các resource. Xem [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/release-3.3/user-guide/sync-waves/).

Progressive Syncs dựa vào health của Application, không trực tiếp phân tích traffic hay kết quả kinh doanh. Nếu một dịch vụ báo Healthy trong khi trả lỗi nghiệp vụ, thứ tự triển khai có thể vẫn tiếp tục. Đây là lý do phải đánh giá health check trước khi đánh giá tốc độ rollout.

## 2. Xác định phiên bản trước khi chọn cấu hình

Progressive Syncs xuất hiện từ Argo CD 2.6.0 dưới dạng Alpha. Tài liệu nhánh 2.14 và 3.2 vẫn đánh dấu Alpha; từ 3.3.0 tài liệu đánh dấu Beta. Beta vẫn cần bật tính năng rõ ràng. Không dùng số `v1alpha1` của API ApplicationSet để suy ra mức trưởng thành của riêng Progressive Syncs.

| Mốc phiên bản | Điều có thể kết luận | Việc cần làm |
|---|---|---|
| Trước 2.6 | Chưa có tính năng theo mốc giới thiệu chính thức | Chọn cơ chế khác hoặc lên kế hoạch nâng cấp |
| 2.6 đến trước 3.3 | Thuộc giai đoạn Alpha | Đọc tài liệu đúng minor/patch, thử các trường hợp lỗi trước khi áp dụng |
| Từ 3.3 | Được công bố Beta từ mốc này | Vẫn xác minh feature flag, CRD, hành vi từng patch và release notes |
| Bản đóng gói của nhà cung cấp | Có thể có cấu hình hoặc bản vá riêng | Kiểm tra tài liệu bản phân phối và image thực chạy |

Các mốc trên có thể đối chiếu tại [tài liệu release-2.14](https://argo-cd.readthedocs.io/en/release-2.14/operator-manual/applicationset/Progressive-Syncs/), [release-3.2](https://argo-cd.readthedocs.io/en/release-3.2/operator-manual/applicationset/Progressive-Syncs/) và [release-3.3](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/). Khi thao tác trên một cluster, ưu tiên đường dẫn tài liệu gắn với minor đang cài thay vì mặc định dùng `stable`.

Một chi tiết thể hiện rõ sự khác nhau theo phiên bản là timeout: tài liệu 2.14/3.2 mô tả timeout tiến triển mặc định 300 giây gắn với việc chuyển trạng thái nội bộ sang Healthy. Mô tả đó không còn ở trang 3.3. Không đem con số này làm cam kết rằng mọi phiên bản sẽ tự mở gate sau năm phút, cũng không xem đó là thời gian tối đa triển khai workload. Cần đọc tài liệu, tham số và mã nguồn đúng tag nếu hệ thống phụ thuộc hành vi này.

Bài lab dưới đây lấy **hành vi dòng 3.3 đã được kiểm tra trong môi trường của người học** làm cơ sở. Nó không yêu cầu hạ phiên bản một cluster mới hơn về 3.3 và không coi 3.3 là phiên bản mới nhất.

## 3. Kiểm tra đủ bốn lớp hỗ trợ

Một YAML được API server nhận chưa chứng minh tính năng đang chạy. Cần có bằng chứng ở bốn lớp:

1. **Controller:** image ApplicationSet controller hỗ trợ chiến lược cần dùng.
2. **CRD:** schema ApplicationSet đã được nâng cấp phù hợp, không loại bỏ trường cần thiết.
3. **Cấu hình khởi động:** Progressive Syncs thực sự được bật trong Pod đang chạy.
4. **Hành vi:** một phép thử cho thấy nhóm sau chờ nhóm trước, kể cả khi nhóm trước lỗi.

Các lệnh dưới đây chỉ đọc thông tin; tên Deployment giả định là `argocd-applicationset-controller` trong namespace `argocd`:

```bash
argocd version
kubectl -n argocd get deployment argocd-applicationset-controller \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl -n argocd get deployment argocd-applicationset-controller -o yaml
kubectl explain applicationset.spec.strategy --api-version=argoproj.io/v1alpha1
kubectl get crd applicationsets.argoproj.io -o yaml
kubectl -n argocd get configmap argocd-cmd-params-cm -o yaml
```

`argocd version` giúp ghi nhận client/server, nhưng cần xem thêm image của chính ApplicationSet controller. Một đợt nâng cấp chưa hoàn tất có thể để các thành phần ở phiên bản khác nhau. Nếu dùng Helm, ghi cả chart version và image tag/digest được render; chart version không đồng nghĩa Argo CD version.

Trong schema CRD, tìm `spec.strategy`, `type`, `rollingSync.steps` và `maxUpdate`. Nếu `kubectl explain` không cung cấp đủ chi tiết, xem trực tiếp schema thay vì suy ra rằng field chắc chắn tồn tại. Có thể dùng server-side dry-run với manifest lab sau khi đã thay dữ liệu minh họa:

```bash
kubectl apply --dry-run=server --validate=strict -f applicationset.yaml
```

Dry-run kiểm tra tiếp nhận manifest, không mô phỏng thứ tự sync. Sau khi apply thật trong lab, đọc lại ApplicationSet để xác nhận các trường còn nguyên.

Khi nâng từ 3.2 lên 3.3, tài liệu nâng cấp có lưu ý riêng về kích thước CRD ApplicationSet và cách apply. Không giải quyết một lỗi CRD bằng cách bật thêm feature flag. Hãy theo đúng hướng dẫn của phương thức cài đặt tại [v3.2 to 3.3](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/upgrading/3.2-3.3/).

## 4. Bật tính năng bằng một nguồn cấu hình rõ ràng

Tài liệu đưa ra ba cách bật Progressive Syncs trên ApplicationSet controller:

| Cách | Giá trị |
|---|---|
| Tham số dòng lệnh | `--enable-progressive-syncs` |
| Biến môi trường | `ARGOCD_APPLICATIONSET_CONTROLLER_ENABLE_PROGRESSIVE_SYNCS=true` |
| `argocd-cmd-params-cm` | `applicationsetcontroller.enable.progressive.syncs: "true"` |

Chọn cách phù hợp với hệ thống cài đặt đang quản lý Argo CD. Không cần đặt cả ba cách rồi để chúng mang các giá trị trái nhau. Ví dụ sau chỉ là **fragment cần hợp nhất** vào ConfigMap hiện hữu:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
```

ConfigMap `data` nhận chuỗi, vì vậy dùng `"true"` có dấu nháy. Đừng thay toàn bộ ConfigMap thật bằng một fragment chỉ chứa một key; có thể làm mất những tham số khác. Nếu Argo CD được quản lý bằng Git, sửa nguồn manifest hoặc values đang tạo ConfigMap đó.

Sau khi thay cấu hình, bảo đảm Pod controller được tạo lại theo cơ chế triển khai của hệ thống. Nếu Deployment lấy biến môi trường từ ConfigMap, cập nhật ConfigMap không thay biến môi trường trong container đã chạy. Chỉ thực hiện restart theo quy trình vận hành sau khi xác định đúng Deployment; sau đó kiểm tra rollout và log khởi động.

```bash
kubectl -n argocd rollout status deployment/argocd-applicationset-controller
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --all-containers=true --since=10m
```

Bằng chứng cuối cùng vẫn là phép thử thứ tự, không phải một giá trị `true` xuất hiện trong Git. Tham khảo [cấu hình tham số release-3.3](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/argocd-cmd-params-cm-yaml/).

## 5. Hiểu RollingSync, selector và maxUpdate

`AllAtOnce` là chiến lược mặc định. `RollingSync` chia tập Application thành các bước theo nhãn trên **Application được sinh ra**. Nhãn trên Pod hoặc nhãn của ApplicationSet cha không tự trở thành nhãn chọn bước.

```yaml
spec:
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [dev]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [qa]
          maxUpdate: 0
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [prod]
          maxUpdate: 1
```

Trong thiết kế này, dev có thể chạy một Application mỗi lần; QA chờ người vận hành sync; prod được giới hạn một Application đang tiến triển mỗi lần. Nếu có nhiều biểu thức trong một bước, tất cả phải thỏa mãn. Để dễ kiểm tra, bài lab chỉ dùng nhãn stage có đúng một giá trị và ba tập rời nhau.

`maxUpdate` nhận số nguyên hoặc chuỗi phần trăm. Không khai báo có nghĩa là 100% của nhóm. Phần trăm làm tròn xuống nhưng giá trị dương có sàn một Application; `0` là trường hợp chặn việc tự bắt đầu sync của nhóm đó.

| Nhóm có 7 Application | Giới hạn khai báo | Cách hiểu |
|---|---|---|
| 7 | `1` | Tối đa một Application được RollingSync cho tiến triển cùng lúc |
| 7 | `"30%"` | Hai Application |
| 7 | `"10%"` | Một Application nhờ sàn cho phần trăm dương |
| 7 | `"100%"` hoặc bỏ trống | Cả bảy có thể bắt đầu cùng nhóm |
| 7 | `0` | Cần đường sync thủ công cho các Application đang chờ |

Giới hạn này đếm Application, không đếm Pod, node hay phần trăm traffic. Hai Application có thể có kích thước rất khác nhau. Nếu một Application chứa 500 Deployment, `maxUpdate: 1` vẫn có thể tác động tới số lượng workload lớn.

Application không khớp bước nào sẽ không được RollingSync tự đồng bộ; người vận hành phải sync riêng. Vì vậy cần kiểm tra độ phủ nhãn trước khi triển khai và sau mỗi thay đổi generator. Tránh selector chồng lấn hoặc phụ thuộc vào một nhãn không được template tạo ra. Cơ chế chi tiết được mô tả ở [RollingSync](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/#rollingsync).

## 6. Gate sức khỏe không thay thế gate quyền hạn

RollingSync vô hiệu auto-sync trên các Application mà nó sinh ra, rồi chủ động tạo sync operation cho Application được chọn. Vì thế không thêm `automated` vào template với mong đợi có thêm một lớp tự đồng bộ độc lập. Các thiết lập sync khác, chẳng hạn retry, vẫn cần được xác định theo nhu cầu.

`maxUpdate: 0` tạo điểm chờ vận hành, không định nghĩa ai có quyền chấp thuận. Một người hoặc token có quyền sync trực tiếp Application prod vẫn có thể tạo operation ngoài thứ tự dự kiến. Muốn QA là bước phê duyệt có ý nghĩa, cần giới hạn quyền sync, kiểm soát token CI và ghi lại thao tác của người phê duyệt.

RollingSync cũng tôn trọng sync windows. Một Application Pending có thể đang chờ cửa sổ cho phép, không nhất thiết controller bị treo. Cần đọc cấu hình cửa sổ và quyền manual sync thay vì thay selector để “gỡ kẹt”.

Trong dòng 3.3, trạng thái theo Application của ApplicationSet có thể thể hiện các giai đoạn như Waiting, Pending, Progressing và Healthy. Đây là trạng thái điều phối, cần đọc cùng `status.sync`, `status.health` và `status.operationState` của Application. Ví dụ, Progressing ở tầng điều phối không cho biết Pod đang kéo image, readiness lỗi hay operation đã thất bại.

Mã nguồn tại [tag v3.3.0 của ApplicationSet controller](https://github.com/argoproj/argo-cd/blob/v3.3.0/applicationset/controllers/applicationset_controller.go) kiểm tra trạng thái sync cùng health khi chuyển tiến triển sang Healthy. Không dùng riêng một dòng Healthy cũ để khẳng định revision mới đã triển khai xong.

## 7. Thiết kế health check đủ sức làm điều kiện chuyển bước

Bài đánh giá nên trả lời: khi workload hỏng, Application có biểu hiện đủ rõ để nhóm sau dừng lại hay không? Nếu chỉ triển khai ConfigMap, Application có thể đạt Healthy rất nhanh; phép thử đó chưa chứng minh được gate chờ workload sẵn sàng.

Các nguồn tín hiệu cần kiểm tra gồm:

- Readiness probe có kiểm tra khả năng phục vụ hay chỉ kiểm tra tiến trình còn sống.
- Deployment có phản ánh đúng số replica cập nhật và khả dụng.
- Custom resource có health assessment phù hợp với trạng thái của controller riêng.
- Một resource bị loại khỏi health tổng hợp có đang che mất lỗi cần chặn rollout.
- Smoke test có thực sự chạy cho revision mới, và lỗi test có làm operation thất bại.

Khi cần kiểm thử sau triển khai, có thể thiết kế PostSync hook và lưu log/kết quả test. Hook thuộc vòng đời sync của Application; cần kiểm tra cả đường full sync và các thao tác vận hành đặc biệt. Selective sync không chạy hooks, nên không coi kết quả selective sync là bằng chứng đã chạy đủ kiểm thử. Tham khảo [Resource hooks](https://argo-cd.readthedocs.io/en/release-3.3/user-guide/resource_hooks/).

Health tổng hợp không tự suy ra mọi quan hệ con cháu của một custom resource. Khi ứng dụng phụ thuộc vào một operator, kiểm tra cách resource đó đưa trạng thái sẵn sàng lên Application tại [Resource Health](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/health/). Tránh health script luôn trả Healthy chỉ để rollout tiếp tục; nó làm phép đánh giá mất điều kiện dừng cần thiết.

## 8. Chuẩn bị lab có thể quan sát được

Lab tạo bốn Application trong namespace quản lý `argocd` và bốn Deployment riêng trong namespace workload `progressive-lab`. Tên dev, QA, prod chỉ biểu diễn thứ tự trong một cluster dùng thử; chúng không phải môi trường production thật.

| Application | Nhãn stage | Cách bắt đầu sync |
|---|---|---|
| `progressive-dev` | dev | RollingSync |
| `progressive-qa` | qa | Thủ công, sau khi kiểm tra dev |
| `progressive-prod-a` | prod | RollingSync, tối đa một prod cùng lúc |
| `progressive-prod-b` | prod | RollingSync, tối đa một prod cùng lúc |

Điều kiện chuẩn bị: có cluster dùng thử, Argo CD hoạt động, feature đã bật và được kiểm chứng; repo Git được Argo CD đọc; người thực hành có quyền tạo AppProject/ApplicationSet trong namespace quản lý. Namespace workload được tạo trước để không lẫn việc cấp namespace vào phép thử.

```bash
kubectl config current-context
kubectl create namespace progressive-lab
```

Nếu namespace đã tồn tại, xác nhận nó dành cho lab này rồi bỏ qua lệnh tạo. Tạo chart trong repo riêng có cấu trúc:

```text
progressive-sync-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       └── deployment.yaml
└── applicationset.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: progressive-probe
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
image: busybox:1.37.0
releaseMarker: v1
readinessPath: /
```

`chart/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  labels:
    app: {{ .Release.Name }}
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: web
          image: {{ .Values.image | quote }}
          command: ["/bin/sh", "-ec"]
          args:
            - |
              mkdir -p /www
              printf '%s\n' "$RELEASE_MARKER" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: RELEASE_MARKER
              value: {{ .Values.releaseMarker | quote }}
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: {{ .Values.readinessPath | quote }}
              port: http
            initialDelaySeconds: 10
            periodSeconds: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Đây là workload thăm dò tối giản. Nếu cluster bắt buộc security context, image mirror hoặc policy khác, điều chỉnh chart để baseline chạy được trước. Với môi trường thật, khóa image bằng digest đã kiểm tra. Lab không có Service vì readiness probe gọi trực tiếp Pod; không dùng khả năng truy cập Ingress làm biến số phụ.

Commit chart, lấy một commit SHA thực và thay `<CHART_COMMIT_SHA>` trong manifest tiếp theo. Chuỗi `https://git.example.com/platform/progressive-sync-lab.git` cũng phải thay ở cả AppProject lẫn ApplicationSet. Giữ chart ở SHA cố định giúp mỗi lần thử dùng cùng nội dung render, trong khi marker được thay qua Helm parameter để tạo thay đổi có thể quan sát.

## 9. Khai báo AppProject và ApplicationSet

Tạo AppProject dành riêng cho repo và namespace lab. Fragment sau là một resource hoàn chỉnh sau khi đã thay URL repo:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: progressive-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/progressive-sync-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: progressive-lab
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
```

AppProject này không cấp quyền người dùng sync; quyền đó thuộc cấu hình RBAC riêng. Destination cũng phải tương ứng cluster đã được Argo CD quản lý. Nếu cài Argo CD bên ngoài cluster đích, thay `server` bằng địa chỉ cluster đích đã đăng ký ở cả project và template.

Nội dung `applicationset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: progressive-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - app: progressive-dev
            stage: dev
            marker: v1
            readyPath: /
          - app: progressive-qa
            stage: qa
            marker: v1
            readyPath: /
          - app: progressive-prod-a
            stage: prod
            marker: v1
            readyPath: /
          - app: progressive-prod-b
            stage: prod
            marker: v1
            readyPath: /
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [dev]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [qa]
          maxUpdate: 0
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [prod]
          maxUpdate: 1
  template:
    metadata:
      name: '{{.app}}'
      labels:
        progressive-lab: enabled
        delivery-stage: '{{.stage}}'
    spec:
      project: progressive-lab
      source:
        repoURL: https://git.example.com/platform/progressive-sync-lab.git
        targetRevision: '<CHART_COMMIT_SHA>'
        path: chart
        helm:
          parameters:
            - name: releaseMarker
              value: '{{.marker}}'
            - name: readinessPath
              value: '{{.readyPath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: progressive-lab
      syncPolicy:
        retry:
          limit: 2
          backoff:
            duration: 5s
            factor: 2
            maxDuration: 30s
```

Helm release name mặc định theo tên Application, nên bốn Deployment có tên khác nhau. Không dùng tên resource cố định cho cả bốn Application trong một namespace vì sẽ tạo tranh chấp quyền quản lý resource.

Template không có `automated`. QA chờ manual sync vì `maxUpdate: 0`, không phải vì riêng Application QA được đặt manual còn dev/prod bật auto-sync. Trong lab, không khai báo `applicationsSync` nhằm tránh đưa thêm policy sửa Application vào phép thử; cần bảo đảm policy hiệu lực của controller cho phép tạo và cập nhật các Application này.

Apply AppProject rồi ApplicationSet từ nguồn đã kiểm tra. Nếu dùng một Application cha quản lý hai resource đó, quan sát cả việc resource được apply xuống cluster; một file đã commit nhưng chưa được sync chưa thay đổi hệ thống.

## 10. Chạy baseline và phát hành v2

Sau khi tạo ApplicationSet, mở hai phiên quan sát: một phiên theo dõi Application, một phiên theo dõi Deployment. Các lệnh đọc có thể chạy từ terminal với context phù hợp:

```bash
kubectl -n argocd get applications -l progressive-lab=enabled \
  -L delivery-stage -w
kubectl -n progressive-lab get deployments -w
```

Để thấy cột sync/health rõ hơn trong một ảnh chụp trạng thái:

```bash
kubectl -n argocd get applications -l progressive-lab=enabled \
  -o custom-columns='NAME:.metadata.name,STAGE:.metadata.labels.delivery-stage,SYNC:.status.sync.status,HEALTH:.status.health.status,PHASE:.status.operationState.phase'
kubectl -n argocd get applicationset progressive-lab -o yaml
```

Kỳ vọng baseline: dev được sync, sau đó QA chờ thao tác thủ công. Chờ dev Synced/Healthy và kiểm tra Deployment dev. Khi đã xác nhận đúng baseline, sync QA bằng quyền được cấp:

```bash
argocd app get progressive-dev
argocd app wait progressive-dev --sync --health --timeout 180
argocd app diff progressive-qa
argocd app sync progressive-qa
argocd app wait progressive-qa --sync --health --timeout 180
```

Sau QA, prod được cho đi tiếp với giới hạn một Application. Không dựa vào tên `prod-a` để khẳng định nó chắc chắn chạy trước `prod-b`: cả hai thuộc cùng bước, manifest không định nghĩa thứ tự giữa chúng. Chờ cả bốn Synced/Healthy trước khi thử v2.

Để phát hành v2, sửa `marker: v1` thành `marker: v2` cho cả bốn phần tử trong nguồn ApplicationSet, commit và triển khai thay đổi đó theo cách quản lý lab. Giữ nguyên SHA chart và các stage. Marker mới nằm trong Pod template nên tạo rollout Deployment mới.

Lần này, khi dev đã lên v2, QA và prod vẫn có thể đang phục vụ v1. Dùng Deployment thực tế để kiểm tra marker, thay vì chỉ nhìn Helm parameter trong Application:

```bash
kubectl -n progressive-lab get deployments \
  -o custom-columns='NAME:.metadata.name,MARKER:.spec.template.spec.containers[0].env[0].value,READY:.status.readyReplicas,UPDATED:.status.updatedReplicas'
argocd app diff progressive-qa
```

Một thay đổi Application CR và một thay đổi workload là hai bằng chứng khác nhau. Chỉ thấy targetRevision hoặc parameter mới trong Application chưa đủ kết luận workload đã áp dụng thay đổi đó.

Sau khi xác nhận dev v2 khỏe, thực hiện sync QA như baseline. Ghi thời điểm QA hoàn tất và thời điểm từng prod bắt đầu operation. Trong khoảng chờ, có thể prod đang Healthy ở v1; Healthy của revision cũ không thay thế bằng chứng Synced với desired state mới.

## 11. Thử lỗi để biết gate có giữ được không

Từ trạng thái cả bốn đang v2 và khỏe, tạo thay đổi v3: đặt `marker: v3` cho cả bốn, riêng phần tử `progressive-dev` đổi `readyPath` thành `/missing-page`. Server lab chỉ tạo `index.html`, nên probe vào đường dẫn không có sẽ thất bại.

Trước khi phát hành phép thử lỗi, lưu mốc trạng thái của QA và hai prod: marker, revision, operation bắt đầu gần nhất. Không sync thủ công các Application phía sau trong phép thử này.

```bash
kubectl -n progressive-lab describe deployment progressive-dev
kubectl -n progressive-lab get pods -l app=progressive-dev
kubectl -n argocd get application progressive-dev -o yaml
kubectl -n argocd get applicationset progressive-lab -o yaml
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --all-containers=true --since=10m
```

Các dấu hiệu cần phân biệt:

| Quan sát | Ý nghĩa cần kiểm tra |
|---|---|
| Deployment dev đã có marker v3 nhưng Pod không Ready | Manifest đã apply, rollout chưa đạt yêu cầu |
| Application Synced nhưng health chưa Healthy | Desired/live có thể khớp, nhưng workload chưa khỏe |
| Deployment báo vượt progress deadline | Lỗi triển khai cần xử lý; không phải tín hiệu thành công |
| QA/prod vẫn ở marker v2 và không có operation mới | Bằng chứng nhóm sau chưa được rollout trong phép thử |
| QA/prod tự lên v3 dù không thao tác | Kiểm tra phiên bản, feature flag, nhãn, health và tác nhân sync khác |

Không yêu cầu tất cả trạng thái chuyển ngay trong một lần đọc: Kubernetes, application-controller và ApplicationSet controller đối soát bất đồng bộ. Quan sát qua nhiều mốc và đọc message. `argocd app wait --timeout` chỉ giới hạn thời gian chờ của lệnh CLI; nó không cấu hình timeout RollingSync.

Khôi phục bằng cách sửa nguồn ApplicationSet để dev trở lại `readyPath: /`, giữ marker v3, rồi triển khai sửa đó. Xác nhận dev khỏe; QA vẫn cần manual sync cho v3; prod tiếp tục sau QA. Phép thử đạt khi nhóm sau bị giữ lúc dev lỗi và chỉ đi tiếp sau khi điều kiện được khôi phục cùng gate QA được thực hiện.

## 12. Chẩn đoán khi rollout không giống dự kiến

Bắt đầu từ ApplicationSet conditions, danh sách Application được sinh, nhãn live và operation gần nhất. Sau đó mới đi xuống Pod hoặc repo-server tùy lỗi; không tăng `maxUpdate` chỉ vì thấy hệ thống chậm.

| Hiện tượng | Kiểm tra ưu tiên | Cách xử lý theo nguyên nhân |
|---|---|---|
| Tất cả Application chạy cùng lúc | Feature hiệu lực, strategy live, ai tạo operation | Sửa nguồn cấu hình hoặc luồng sync đang vượt thứ tự |
| Không có Application nào được sync | Feature, step selector, sync window, policy cập nhật Application | Phân biệt cấu hình chưa chạy với gate đang chặn hợp lệ |
| Chỉ một số Application bị bỏ lại | Nhãn Application so với mọi step | Sửa template/generator và kiểm tra lại độ phủ |
| QA chờ mãi | `maxUpdate: 0`, người có quyền sync, lỗi diff hoặc cửa sổ | Thực hiện đúng bước kiểm tra và sync QA |
| Operation thành công nhưng nhóm sau chưa đi | Health resource và trạng thái target mới | Sửa readiness/custom health, không chỉ xem operation phase |
| Application Healthy nhưng chưa có workload mới | Sync status, revision, manifest thực tế | Đối chiếu desired/live và lần sync gần nhất |
| Pod không tạo hoặc bị từ chối | Admission policy, quota, quyền cluster, event | Sửa điều kiện workload trong lab |
| Lỗi render Helm hoặc đọc repo | Source SHA/path, tham số, credential, repo-server | Sửa nguồn Git hoặc quyền repo trước khi thử lại |
| Nhóm prod có nhiều operation đồng thời | Operation thủ công, CI, số group, trạng thái của bản cài | Xác định tác nhân; maxUpdate không khóa mọi đường API |
| Thay đổi bị mất sau khi sửa live | Nguồn Git/Application cha/ApplicationSet ghi lại | Sửa đúng nơi khai báo, tránh sửa Application con như cấu hình lâu dài |

Khi hỗ trợ vận hành, thu thập tên và UID ApplicationSet, phiên bản controller, strategy live, stage label, thời điểm và revision của operation, cùng event lỗi workload. Không chỉ gửi ảnh một cột màu trên UI vì thiếu chuỗi bằng chứng giữa desired state và workload.

Nếu nhiều ApplicationSet cùng quản lý các nhóm khác nhau, một bộ có thể hoàn tất trong khi bộ khác đang chờ. RollingSync của một ApplicationSet không tạo khóa đồng thời toàn cluster. Cần tính tổng số workload được phép thay đổi qua toàn bộ các bộ quản lý.

## 13. Rollback, nâng cấp và vòng đời xóa

RollingSync không tự tạo một transaction bao trùm tất cả Application và không hứa tự rollback nhóm đã thành công khi một nhóm sau thất bại. Thiết kế phát hành cần chấp nhận giai đoạn nhiều nhóm chạy nhiều phiên bản.

Một kế hoạch khôi phục có thể gồm: dừng promotion mới ở nguồn quản lý phát hành; xác định chính xác nhóm đã thay đổi; chọn revision/chart/image đã kiểm chứng; cập nhật desired state trong Git; theo dõi sync, health và dữ liệu nghiệp vụ. Nếu QA vẫn là bước `maxUpdate: 0`, luồng khôi phục qua QA cũng cần thao tác đúng gate đó.

Với ApplicationSet quản lý Application, rollback bằng cách sửa live Application con có thể bị nguồn cha ghi lại. Cần xác định nơi sở hữu `targetRevision`, Helm values hoặc Kustomize image. Một lần `argocd app rollback` cũng không sửa Git và không khôi phục schema database hay dữ liệu đã bị migration thay đổi. Ưu tiên kế hoạch tương thích tiến/lùi cho những thay đổi có trạng thái.

Không dùng tắt feature flag hoặc đổi `type: AllAtOnce` làm thao tác “pause” mặc định. Đó là thay đổi cơ chế điều phối; phần đang chờ có thể không còn được bảo vệ theo thứ tự mong muốn. Trước khi thay chiến lược, kiểm kê desired state, operation đang chạy, auto-sync template và người/token có quyền sync trực tiếp.

Khi nâng cấp Argo CD, lặp lại phép thử baseline, QA, lỗi readiness và khôi phục trên phiên bản đích. Ghi cả patch version và cấu hình hiệu lực để so sánh. Việc API còn cùng tên không bảo đảm máy trạng thái điều phối và cách ghi status không thay đổi.

Tài liệu 3.3 còn có `strategy.deletionOrder`, với `AllAtOnce` và `Reverse`; `Reverse` dùng cùng RollingSync và danh sách steps để đảo thứ tự xóa. Không suy rằng mọi bản từng có Progressive Syncs đều hỗ trợ field này. Kiểm tra schema/version riêng và đánh giá finalizer, cascade deletion, policy giữ Application/workload trước khi dùng. Bài lab này không bật thứ tự xóa và không dùng xóa ApplicationSet như một phép thử rollback. Xem [Deletion Strategies](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/#deletion-strategies).

## 14. Kết luận đánh giá bằng bằng chứng vận hành

Quyết định áp dụng nên dựa trên kết quả của một release cụ thể trong môi trường đại diện, thay vì chỉ dựa vào trạng thái Beta hoặc một manifest hợp lệ.

| Tiêu chí | Bằng chứng nên có | Dấu hiệu cần hoàn thiện trước |
|---|---|---|
| Hỗ trợ phiên bản | Image, CRD, tài liệu cùng nhánh | Chỉ biết chart version hoặc client version |
| Bật tính năng | Cấu hình nguồn, Pod mới và phép thử thứ tự | Chỉ nhìn ConfigMap trong Git |
| Độ phủ stage | Mỗi Application thuộc đúng nhóm dự định | Nhãn thiếu, nhóm trống ngoài ý muốn, app bị bỏ sót |
| Hạn chế đồng thời | Timeline operation và workload ở prod | Chỉ tính phần trăm Application trên giấy |
| Chặn khi lỗi | Dev lỗi readiness, QA/prod giữ bản trước | Workload hỏng nhưng health vẫn Healthy |
| Gate QA | Diff, người sync, thời điểm, kết quả | Token CI có thể sync thẳng prod mà không kiểm soát |
| Khôi phục | Desired state được sửa ở nguồn sở hữu | Chỉ patch live rồi hy vọng không bị ghi lại |
| Nâng cấp | Phép thử tương tự trên bản đích | Giữ nguyên giả định timeout từ bản cũ |

Một nhóm ít Application, health check rõ và luồng sync được kiểm soát có thể thử RollingSync sớm trong phạm vi hẹp. Nếu cần phê duyệt phức tạp, phân tích chỉ số tự động, nhiều quan hệ phụ thuộc hoặc transaction dữ liệu, phải thiết kế thêm các cơ chế tương ứng và kiểm tra cách chúng phối hợp.

Kết quả thực hành cần lưu được bốn mốc: dev lên revision mới, QA còn chờ, QA hoàn tất sau manual sync, prod lần lượt đạt desired state và khỏe. Thêm một lần dev lỗi rồi khôi phục cho thấy điều kiện chuyển bước có tác dụng. Khi những bằng chứng đó lặp lại được trên phiên bản thực cài, Progressive Syncs mới trở thành một lựa chọn phân phối có thể vận hành và giải thích được.