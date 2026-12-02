# Vai trò của GitOps trong đối soát cấu hình triển khai

## 1. GitOps giải quyết vấn đề gì?

Trong một cluster Kubernetes, trạng thái thực tế thay đổi liên tục: Pod được tạo lại, replica tăng giảm, node được thay thế, endpoint được cập nhật và controller điều chỉnh workload. Cấu hình triển khai cũng có thể bị thay đổi bởi nhiều tác nhân: pipeline CI/CD, người vận hành chạy lệnh kubectl, dashboard, operator hoặc một hệ thống tự động khác.

Nếu không có một nguồn sự thật thống nhất, rất khó trả lời:

- Phiên bản ứng dụng nào được phép chạy ở production?
- Replica, resource requests, Service và NetworkPolicy phải có giá trị nào?
- Một thay đổi được phê duyệt ở đâu và ai đã thực hiện?
- Nếu cấu hình trong cluster lệch với cấu hình đã duyệt, hệ thống sẽ xử lý thế nào?
- Làm sao khôi phục một trạng thái triển khai đã biết khi release gặp lỗi?

**GitOps** là cách vận hành trong đó trạng thái mong muốn của hệ thống được khai báo bằng cấu hình có thể quản lý phiên bản trong Git. Một controller theo dõi nguồn cấu hình, so sánh trạng thái mong muốn với trạng thái trong cluster rồi thực hiện reconciliation để đưa cluster về trạng thái đã khai báo.

GitOps đặc biệt phù hợp với Kubernetes vì Kubernetes vốn sử dụng mô hình khai báo: người dùng mô tả trạng thái cần đạt, các controller liên tục đối soát trạng thái thực tế. GitOps mở rộng cách tiếp cận này từ tài nguyên Kubernetes riêng lẻ sang toàn bộ cấu hình triển khai, quy trình phê duyệt và lịch sử thay đổi.

## 2. Các nguyên tắc cốt lõi

Một quy trình GitOps thường có các đặc điểm:

1. **Khai báo trạng thái mong muốn:** manifest, Helm values hoặc Kustomize overlays mô tả workload và cấu hình cần triển khai.
2. **Lưu cấu hình trong Git:** thay đổi được ghi nhận bằng commit, branch, tag và pull request.
3. **Tự động đối soát:** controller đọc nguồn Git, dựng manifest và so sánh với tài nguyên trong cluster.
4. **Reconciliation liên tục:** controller phát hiện drift và có thể tự sửa theo policy.
5. **Lịch sử có thể kiểm tra:** commit và review cung cấp dấu vết về ai thay đổi gì, khi nào và vì sao.
6. **Quyền triển khai có giới hạn:** controller trong cluster nhận quyền áp dụng đúng phạm vi tài nguyên được giao.

Git là nguồn sự thật cho cấu hình đã được phê duyệt. Cluster là nơi thực thi cấu hình đó. Trạng thái runtime như Pod IP, số lần restart hoặc node đang giữ Pod không nhất thiết được ghi cứng vào Git; các trạng thái động này do Kubernetes controllers quản lý.

## 3. Desired state, actual state và reconciliation

GitOps dựa trên vòng lặp đối soát:

- **Desired state:** cấu hình trong Git sau khi được chọn làm revision triển khai.
- **Actual state:** tài nguyên đang tồn tại trong Kubernetes API và trạng thái mà controller quan sát được.
- **Diff:** khác biệt giữa hai trạng thái sau khi render và chuẩn hóa.
- **Reconciliation:** hành động tạo, cập nhật hoặc xóa tài nguyên để actual state tiến gần desired state.

~~~mermaid
flowchart TD
    G[Git repository - approved commit] --> S[Fetch source and render]
    S --> D[Desired manifests]
    D --> C[GitOps controller]
    K[Kubernetes API - actual resources] --> C
    C --> DIFF{Có drift?}
    DIFF -- Không --> OK[Synced / observe]
    DIFF -- Có --> APPLY[Apply / patch / prune theo policy]
    APPLY --> K
    K --> HEALTH[Health assessment]
    HEALTH --> C
    C -->|Lặp lại theo event hoặc interval| D
~~~

Vòng lặp không phải một lệnh chạy đúng một lần. Controller tiếp tục theo dõi Git và Kubernetes API, nhận event hoặc kiểm tra lại theo chu kỳ. Nếu một tài nguyên bị xóa ngoài ý muốn, controller có thể tạo lại. Nếu một trường cấu hình bị sửa thủ công, controller có thể đưa trường đó về giá trị trong Git khi policy self-heal được bật.

### 3.1. Hai lớp controller cùng hoạt động

Trong Kubernetes có ít nhất hai lớp đối soát:

- **GitOps controller** đối soát tài nguyên Kubernetes với manifest đã render từ Git.
- **Kubernetes workload controllers** như Deployment, ReplicaSet, StatefulSet và Job đối soát Pod, replica và vòng đời workload với spec của tài nguyên đó.

Ví dụ, GitOps controller áp dụng Deployment với replicas bằng 3. Sau đó Deployment controller tạo ReplicaSet và duy trì ba Pod. Nếu một Pod chết, Deployment controller tạo Pod thay thế mà không cần GitOps controller sửa manifest.

GitOps quản lý cấu hình cấp cluster/ứng dụng; Kubernetes controllers quản lý trạng thái runtime của từng loại tài nguyên.

## 4. Pull-based delivery và vai trò của CI

Một mô hình GitOps phổ biến là pull-based:

1. CI build image, chạy test, scan và tạo artifact.
2. Artifact được gắn tag bất biến hoặc digest.
3. Pipeline cập nhật manifest/Helm values trong Git bằng pull request hoặc commit được kiểm soát.
4. Sau khi thay đổi được phê duyệt và merge, controller trong cluster lấy revision mới.
5. Controller render cấu hình và áp dụng vào Kubernetes.
6. Controller theo dõi sync và health; hệ thống monitoring xác nhận hành vi ứng dụng.

~~~mermaid
flowchart LR
    DEV[Developer] --> PR[Source code PR]
    PR --> CI[CI: build / test / scan]
    CI --> IMG[(Container registry)]
    CI --> CFGPR[Config repository PR]
    CFGPR --> REVIEW[Review and approval]
    REVIEW --> MAIN[Protected deployment branch]
    MAIN --> CTRL[In-cluster GitOps controller]
    CTRL --> CLUSTER[Kubernetes cluster]
    CLUSTER --> OBS[Health / SLI / alerts]
~~~

Trong mô hình này, CI chịu trách nhiệm tạo và kiểm tra artifact; GitOps controller chịu trách nhiệm đưa cấu hình đã duyệt vào cluster. Pipeline không cần giữ credential quyền ghi rộng vào Kubernetes API. Controller lấy cấu hình từ Git bằng danh tính và quyền được quản lý riêng.

Pull-based không có nghĩa không bao giờ có webhook. Webhook từ Git provider có thể thông báo controller rằng repository đã thay đổi để controller fetch sớm hơn. Việc đọc cấu hình và áp dụng vẫn do controller thực hiện từ phía cluster.

### 4.1. Vì sao không nên để CI và GitOps cùng quản lý một tài nguyên?

Nếu CI chạy kubectl apply trực tiếp trong khi GitOps controller cũng quản lý cùng Deployment, hai hệ thống có thể liên tục ghi đè cấu hình của nhau. Ví dụ CI đặt image 1.5.0, nhưng Git vẫn khai báo 1.4.0; lần reconciliation tiếp theo đưa image về 1.4.0.

Nên chọn một chủ thể có thẩm quyền cho mỗi tài nguyên. Với GitOps, pipeline cập nhật Git; controller trong cluster áp dụng thay đổi. Nếu có thao tác khẩn cấp ngoài quy trình, cần ghi lại thay đổi vào Git ngay sau đó để khôi phục audit trail và tránh drift kéo dài.

## 5. Tổ chức repository cho cấu hình triển khai

Một repository cần giúp người review nhìn rõ cấu hình nào áp dụng cho ứng dụng, môi trường và cluster nào. Có nhiều cách tổ chức; một ví dụ:

~~~text
platform-config/
├── apps/
│   ├── orders-api/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── staging/
│   │       │   └── kustomization.yaml
│   │       └── production/
│   │           └── kustomization.yaml
│   └── inventory-api/
│       └── ...
├── clusters/
│   ├── staging/
│   │   └── kustomization.yaml
│   └── production/
│       └── kustomization.yaml
└── platform/
    ├── namespaces/
    ├── network-policies/
    └── observability/
~~~

Base chứa cấu hình dùng chung; overlays chứa khác biệt có chủ đích giữa các môi trường. Thư mục clusters có thể là điểm vào để controller biết tập tài nguyên nào thuộc cluster.

Không nên nhân bản toàn bộ manifest cho từng môi trường nếu chỉ khác vài giá trị. Kustomize overlays, Helm values hoặc một công cụ render tương đương giúp giảm trùng lặp. Tuy nhiên, abstraction quá phức tạp cũng làm người review khó biết manifest cuối cùng là gì.

### 5.1. Ví dụ Kustomize overlay

Base Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
          ports:
            - containerPort: 8080
~~~

Overlay production:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
replicas:
  - name: orders-api
    count: 5
images:
  - name: registry.example.com/orders-api
    newName: registry.example.com/orders-api
    digest: sha256:2222222222222222222222222222222222222222222222222222222222222222
~~~

Digest trong ví dụ chỉ là chuỗi minh họa. Trong thực tế phải dùng digest được registry/CI cung cấp và xác minh. Deploy theo digest giúp một revision luôn tham chiếu tới cùng image content; tag có thể bị đẩy lại và vì vậy kém xác định hơn nếu không có quy tắc immutability.

## 6. Drift detection: phát hiện cấu hình lệch khỏi Git

Drift là khác biệt giữa cấu hình đang chạy và cấu hình mong muốn trong Git. Một số nguyên nhân phổ biến:

- Người vận hành sửa replica hoặc image bằng kubectl edit.
- Dashboard hoặc pipeline khác thay đổi resource.
- Một người xóa Service hoặc NetworkPolicy.
- Controller khác tự cập nhật trường mà GitOps cũng đang quản lý.
- Defaulting hoặc admission webhook làm object trong API khác manifest ban đầu.
- Helm chart hoặc Kustomize render ra kết quả khác do dependency/version thay đổi.

GitOps controller thường tính diff giữa desired manifests và live objects. Khi phát hiện drift, hệ thống có thể hiển thị trạng thái OutOfSync hoặc tương đương. Phát hiện drift và tự sửa drift là hai chức năng liên quan nhưng khác nhau.

### 6.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| Synced | Live resource khớp với desired configuration theo quy tắc diff |
| OutOfSync / Drifted | Có khác biệt cần xem xét hoặc đồng bộ |
| Healthy | Tài nguyên đáp ứng tiêu chí health của controller |
| Degraded | Một hoặc nhiều tài nguyên không đạt điều kiện health |
| Progressing | Tài nguyên đang trong quá trình rollout hoặc thay đổi |
| Unknown | Controller chưa xác định được trạng thái, ví dụ thiếu quyền hoặc API không truy cập được |

Một ứng dụng có thể Synced nhưng Degraded: manifest đã được áp dụng đúng, nhưng Pod không Ready do image lỗi hoặc dependency không hoạt động. Ngược lại, một ứng dụng có thể Healthy trong thời điểm hiện tại nhưng OutOfSync vì ai đó sửa cấu hình live ngoài Git.

Do đó, không nên dùng một trạng thái duy nhất để kết luận release thành công. Cần xem cả sync status, health status và SLI của ứng dụng.

## 7. Self-heal và prune: hai hành vi cần cấu hình có chủ đích

### 7.1. Self-heal

Self-heal là khả năng controller tự đưa tài nguyên live trở lại desired state trong Git khi phát hiện drift. Ví dụ, Git khai báo replicas bằng 5; người vận hành sửa live Deployment thành 2; khi self-heal được bật, controller có thể đưa giá trị về 5.

Self-heal giúp loại bỏ thay đổi không được quản lý và duy trì tính nhất quán. Nhưng nếu người vận hành đang xử lý incident bằng một thay đổi khẩn cấp, self-heal có thể hoàn tác thay đổi đó. Quy trình emergency change cần xác định cách tạm dừng reconciliation, cách ghi thay đổi vào Git và cách bật lại self-heal sau khi incident kết thúc.

### 7.2. Prune

Prune là hành vi xóa tài nguyên live khi tài nguyên đó không còn xuất hiện trong desired manifests được quản lý. Ví dụ, một Service bị xóa khỏi Git; nếu prune được bật, controller có thể xóa Service đó khỏi cluster.

Prune rất hữu ích để dọn tài nguyên cũ, nhưng có thể gây hậu quả lớn nếu pull request vô tình xóa một manifest quan trọng. Với tài nguyên stateful, database, PVC hoặc namespace, cần policy bảo vệ và quy trình review nghiêm ngặt.

### 7.3. Self-heal và prune không đồng nghĩa

| Cơ chế | Trường hợp | Kết quả |
| --- | --- | --- |
| Drift detection | Live replicas khác Git | Đánh dấu OutOfSync/Drifted |
| Self-heal | Live replicas khác Git và tự sửa được bật | Ghi lại replicas theo Git |
| Prune | Một resource không còn trong Git và prune được bật | Xóa resource live được quản lý |
| Không prune | Resource bị xóa khỏi Git nhưng prune tắt | Resource live có thể còn tồn tại, cần cleanup có chủ đích |

Không nên bật prune cho toàn bộ tài nguyên mà không xem xét phạm vi. Có thể dùng policy riêng cho namespace, CRD, PVC hoặc resource quan trọng tùy controller và quy trình vận hành.

## 8. Ví dụ Argo CD Application

Argo CD là một GitOps controller phổ biến cho Kubernetes. Application mô tả nguồn Git, đường dẫn cấu hình, revision và cluster/namespace đích.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-production
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.com/platform/platform-config.git
    targetRevision: main
    path: apps/orders-api/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

Đây là ví dụ cần Argo CD và CRD Application được cài. Repository URL, project, branch và path phải được thay bằng giá trị thực tế. targetRevision main theo dõi revision mới nhất của branch; trong môi trường production, branch cần được bảo vệ bằng review và policy.

Với automated sync, Argo CD có thể tự sync khi phát hiện desired state mới. prune: true cho phép xóa tài nguyên đã bị loại khỏi source; selfHeal: true cho phép sửa drift live. Hai tùy chọn này cần được bật có chủ đích theo mức độ rủi ro.

### 8.1. Theo dõi và thao tác

~~~bash
# Xem trạng thái Application
argocd app get orders-api-production

# Xem diff giữa Git và cluster
argocd app diff orders-api-production

# Xem lịch sử triển khai
argocd app history orders-api-production

# Đồng bộ thủ công nếu policy yêu cầu manual sync
argocd app sync orders-api-production

# Xem tài nguyên Kubernetes được quản lý
kubectl get application orders-api-production -n argocd
kubectl describe application orders-api-production -n argocd
~~~

Trong mô hình auto-sync, thao tác sync thủ công thường không cần cho mỗi commit. CLI hữu ích cho quan sát, chẩn đoán hoặc khi quy trình yêu cầu manual approval. Không nên dùng kubectl apply trực tiếp như đường phát hành thường lệ cho resource đã thuộc quyền quản lý của Argo CD.

## 9. Flux và các cách triển khai GitOps khác

Flux là một bộ controller GitOps khác. Kiến trúc thường tách việc lấy source khỏi việc áp dụng cấu hình:

- **GitRepository** hoặc **OCIRepository** mô tả nguồn artifact.
- **Kustomization** mô tả cách build và áp dụng manifest.
- **HelmRelease** mô tả release Helm mong muốn.
- Source Controller fetch và lưu artifact; Kustomize/Helm controllers reconcile tài nguyên theo khai báo.

Ví dụ Kustomization:

~~~yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: platform-config
  namespace: flux-system
spec:
  interval: 1m
  url: https://git.example.com/platform/platform-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: orders-api-production
  namespace: flux-system
spec:
  interval: 5m
  path: ./apps/orders-api/overlays/production
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
  targetNamespace: production
~~~

Ví dụ giả định Flux controllers và CRD tương ứng đã được cài. Các API version và tính năng cần được xác nhận theo phiên bản Flux đang dùng. prune: true có nghĩa tài nguyên do Kustomization quản lý có thể bị xóa khi không còn trong source.

Argo CD và Flux khác nhau về mô hình Application, cách quản lý source, UI, phân quyền và cách tổ chức controller. Cả hai đều hướng tới desired state trong Git và reconciliation liên tục. Nên chọn một mô hình có ownership rõ ràng cho từng resource thay vì để hai controller cùng quản lý một tập manifest.

## 10. Quy trình CI và GitOps từ commit tới production

Một luồng phát hành có kiểm soát:

1. Developer tạo pull request cho source code.
2. CI chạy unit test, integration test, lint, security scan và build image.
3. CI push image tới registry và lấy digest bất biến.
4. Pipeline tạo pull request cập nhật digest hoặc values trong config repository.
5. Reviewer kiểm tra image, diff manifest, policy và release notes.
6. Pull request được merge vào branch môi trường tương ứng.
7. GitOps controller phát hiện commit mới, fetch source và render manifest.
8. Controller tính diff và sync tài nguyên theo policy.
9. Kubernetes controllers tạo Pod, rollout và cập nhật endpoint.
10. Health check, synthetic monitoring và SLI xác nhận dịch vụ hoạt động.
11. Nếu rollout lỗi, đội vận hành revert commit cấu hình hoặc triển khai một revision đã được phê duyệt.

CI nên tạo bằng chứng artifact như SBOM, scan report, signature và provenance nếu chuỗi cung ứng yêu cầu. GitOps controller không thay thế CI; nó bảo đảm cấu hình đã chọn được áp dụng vào cluster.

### 10.1. Promotion giữa môi trường

Không nên build một image khác nhau cho staging và production nếu muốn bảo đảm artifact đã kiểm thử chính là artifact được phát hành. Hãy promote cùng image digest qua các môi trường, trong khi cấu hình theo môi trường có thể khác nhau:

| Môi trường | Artifact | Cấu hình có thể khác |
| --- | --- | --- |
| Development | Digest sha256 đã build | Replica thấp, log debug, dependency sandbox |
| Staging | Cùng digest | Resource gần production, test endpoint và policy |
| Production | Cùng digest đã phê duyệt | Replica, resource, autoscaling, secret reference và ingress production |

Promotion có thể được thực hiện bằng PR cập nhật overlay production tới digest đã chạy thành công ở staging. Cách này tạo dấu vết rõ ràng và giúp rollback bằng Git revert.

## 11. Quản lý Secret trong GitOps

Git là nguồn sự thật cho cấu hình, nhưng không có nghĩa mọi giá trị đều được lưu plaintext trong repository. Secret như password, token, private key và credential cần có cơ chế bảo vệ riêng.

Các cách thường dùng:

- **External Secrets Operator:** manifest trong Git tham chiếu secret ở secret manager bên ngoài; controller lấy giá trị và tạo Kubernetes Secret.
- **SOPS:** mã hóa nội dung Secret trong Git; controller hoặc quy trình triển khai giải mã bằng key được quản lý an toàn.
- **Sealed Secrets:** mã hóa Secret để chỉ controller tương ứng trong cluster có thể giải mã.
- **Secret manager/workload identity:** workload lấy credential ngắn hạn từ hệ thống quản lý danh tính thay vì lưu key tĩnh.

Không commit Secret plaintext, kubeconfig, private key hoặc token vào repository. Mã hóa trong Git cũng không loại bỏ yêu cầu bảo vệ khóa giải mã, giới hạn RBAC và audit việc đọc Secret.

## 12. RBAC và ranh giới quản trị

GitOps controller cần quyền đọc Git và quyền tạo/cập nhật tài nguyên Kubernetes trong phạm vi được giao. Nếu controller có cluster-admin cho mọi namespace, một lỗi cấu hình hoặc repository bị xâm nhập có thể ảnh hưởng toàn cluster.

Các biện pháp:

- Tách AppProject hoặc phạm vi quản lý theo team/namespace khi dùng Argo CD.
- Giới hạn nguồn Git, destination cluster/namespace và loại resource được phép.
- Dùng ServiceAccount và RBAC tối thiểu cho controller.
- Bảo vệ credential Git bằng secret store và rotate định kỳ.
- Bắt buộc review, branch protection và CODEOWNERS cho thư mục production.
- Dùng admission policy để chặn cấu hình không đạt yêu cầu, ví dụ privileged container hoặc image không tin cậy.
- Ghi audit cho thay đổi Git, sync và hành động quản trị.

Quyền merge vào branch production là quyền có thể thay đổi cluster. Cần bảo vệ repository với mức nghiêm ngặt tương đương quyền triển khai trực tiếp.

## 13. Thứ tự triển khai và dependency giữa tài nguyên

Một release có thể gồm Namespace, CRD, operator, Secret reference, ServiceAccount, NetworkPolicy và workload. Không phải mọi tài nguyên có thể được áp dụng theo thứ tự bất kỳ.

Một số công cụ hỗ trợ điều phối thứ tự:

- Argo CD sync waves và hooks.
- Flux Kustomization dependencies.
- Helm chart dependency và hook theo cơ chế Helm.
- Tách platform components và application components thành các reconciliation units.

Ví dụ, CRD cần tồn tại trước khi tạo custom resource. Namespace cần tồn tại trước workload thuộc namespace đó. Tuy nhiên, sync wave chỉ sắp thứ tự áp dụng tài nguyên; nó không giải quyết dependency vòng giữa hai ứng dụng cùng chờ nhau Ready.

Nên giữ dependency graph đơn giản, tách resource nền tảng khỏi ứng dụng và kiểm tra health condition thực tế. Không dùng hook dài hạn hoặc script chạy tùy ý để thay thế một controller có trạng thái và retry rõ ràng.

## 14. Drift do Kubernetes tự thay đổi và trường do controller sở hữu

Không phải mọi khác biệt giữa manifest và live object đều là chỉnh sửa thủ công. Kubernetes API server có thể áp dụng defaulting; admission webhook có thể thêm sidecar hoặc trường; HPA có thể thay đổi spec.replicas; operator có thể quản lý một số field; mutating controller có thể cập nhật metadata.

Nếu GitOps controller so sánh một trường do controller khác sở hữu, hệ thống có thể liên tục báo drift hoặc ghi đè lẫn nhau.

Ví dụ, HPA điều chỉnh replica của Deployment. Nếu GitOps liên tục ép spec.replicas về một giá trị cố định, HPA và GitOps có thể tranh quyền điều khiển. Cần xác định trường nào thuộc HPA, trường nào thuộc Git và cấu hình diff/ignore hoặc loại trường khỏi manifest theo khuyến nghị của công cụ.

Không nên dùng ignore-differences rộng để làm biến mất drift quan trọng. Mỗi trường bị bỏ qua cần có owner rõ ràng và cách quan sát riêng.

## 15. Rollback và khôi phục cấu hình

Với GitOps, rollback cấu hình thường được thực hiện bằng cách tạo commit mới đảo ngược thay đổi hoặc trỏ cấu hình về revision đã biết. Lịch sử Git giúp xác định trạng thái trước release và người phê duyệt.

Một quy trình rollback:

1. Xác định commit cấu hình gây ra lỗi.
2. Kiểm tra lỗi có liên quan tới image, manifest, Secret reference, policy hay dependency.
3. Xác nhận phiên bản cũ tương thích với schema và dữ liệu hiện tại.
4. Tạo revert commit hoặc PR phục hồi digest/values trước đó.
5. Review và merge theo quy trình khẩn cấp.
6. GitOps controller sync revision mới.
7. Kiểm tra sync status, health status, endpoint và SLI.
8. Ghi lại incident và nguyên nhân gốc.

Rollback Git không tự hoàn tác database migration, message đã gửi, file đã ghi hoặc side effect ở dịch vụ bên ngoài. Migration nên dùng expand-and-contract và có kế hoạch tương thích ngược.

### 15.1. Git repository hoặc controller gặp sự cố

| Sự cố | Ảnh hưởng | Cách ứng phó |
| --- | --- | --- |
| Git provider tạm không truy cập được | Controller không fetch được revision mới; workload hiện hữu thường tiếp tục chạy | Khôi phục kết nối, theo dõi sync backlog và xác minh revision sau phục hồi |
| GitOps controller dừng | Kubernetes tiếp tục chạy tài nguyên hiện có; drift không được tự sửa trong thời gian controller dừng | Khôi phục controller, kiểm tra trạng thái và diff trước khi sync |
| Kubernetes API không truy cập được | Controller không thể apply hoặc đọc trạng thái live | Khôi phục API/control plane rồi để reconciliation tiếp tục |
| Manifest render lỗi | Revision mới không thể tạo desired manifests hợp lệ | Sửa commit, kiểm tra render trong CI và theo dõi trạng thái sync |
| Credential Git hết hạn | Controller không lấy được source | Rotate credential, xác minh quyền và kiểm tra source status |
| Commit nhầm xóa resource | Có thể gây prune nếu prune bật | Revert commit và khôi phục resource; bảo vệ resource quan trọng |

GitOps không phải runtime dependency cho mỗi request. Khi Git hoặc GitOps controller tạm ngừng, Pod đang chạy thường vẫn phục vụ traffic. Tuy nhiên, cluster mất khả năng tiếp nhận cấu hình mới và tự sửa drift cho đến khi hệ thống GitOps phục hồi.

## 16. Bảo vệ tài nguyên quan trọng khỏi prune ngoài ý muốn

Không phải tài nguyên nào cũng nên bị xóa tự động khi manifest biến mất. Cần xác định nhóm tài nguyên có dữ liệu hoặc ảnh hưởng rộng:

- PersistentVolumeClaim và tài nguyên storage.
- Namespace chứa nhiều ứng dụng.
- CRD và custom resource có dữ liệu vận hành.
- Database, queue và object store.
- NetworkPolicy, RBAC và Secret quan trọng.

Các công cụ GitOps có cơ chế bảo vệ hoặc annotation riêng cho một số loại tài nguyên. Cần xác minh đúng cơ chế của phiên bản đang dùng. Ngoài ra, có thể tách tài nguyên nền tảng và stateful ra khỏi ứng dụng thường xuyên release, dùng policy review riêng và yêu cầu phê duyệt bổ sung trước thao tác xóa.

Không dựa duy nhất vào Git history để khôi phục dữ liệu. Database và storage cần backup, restore test và kế hoạch disaster recovery riêng.

## 17. Quan sát hoạt động GitOps

Nên theo dõi cả trạng thái controller và tác động của cấu hình lên workload:

| Nhóm | Tín hiệu cần theo dõi | Ý nghĩa |
| --- | --- | --- |
| Source | Fetch error, authentication failure, artifact revision | Controller có lấy được source mới không? |
| Render | Kustomize/Helm build error, invalid manifest | Desired state có được dựng hợp lệ không? |
| Sync | OutOfSync, sync failure, retry count, sync duration | Cấu hình đã được áp dụng chưa? |
| Drift | Số resource drifted, self-heal attempts | Live state có lệch khỏi Git không? |
| Health | Degraded, Progressing, unavailable replicas | Workload có hoạt động tốt sau sync không? |
| Security | Unauthorized sync, repo credential failure, policy violation | Ai có thể thay đổi cluster và thay đổi có hợp lệ không? |
| Runtime | Error ratio, latency, saturation, business SLI | Release có ảnh hưởng người dùng không? |

Một dashboard GitOps không nên chỉ hiển thị Synced. Cần liên kết trạng thái Application/Kustomization với Deployment health, Pod readiness và SLI ứng dụng.

### 17.1. Alert nên có hành động rõ ràng

Ví dụ các alert:

- Production Application OutOfSync kéo dài sau commit đã merge.
- Sync operation thất bại liên tục do render hoặc admission error.
- Git source authentication failure.
- Application Degraded sau rollout.
- Drift trên RBAC, NetworkPolicy hoặc tài nguyên bảo mật quan trọng.
- GitOps controller không reconcile trong thời gian dài.

Alert về OutOfSync cần xét chính sách manual approval. Một ứng dụng cố ý chờ phê duyệt có thể OutOfSync mà không phải sự cố. Cảnh báo nên dựa trên trạng thái mong đợi của quy trình, thời gian chờ và mức độ quan trọng.

## 18. Runbook: cấu hình production bị lệch khỏi Git

Khi phát hiện drift:

1. Xác định resource, namespace và field đang lệch.
2. Xem diff trong GitOps UI/CLI và xác định revision desired.
3. Kiểm tra audit log hoặc change record để biết ai/công cụ nào đã sửa live object.
4. Xác định field có thuộc quyền quản lý của HPA, operator, admission webhook hoặc controller khác không.
5. Nếu là thay đổi trái quy trình, để self-heal hoặc sync khôi phục theo policy.
6. Nếu là emergency hotfix hợp lệ, cập nhật Git bằng PR/commit khẩn cấp để trạng thái desired phản ánh thay đổi đã được phê duyệt.
7. Nếu diff gây xóa tài nguyên quan trọng, tạm dừng prune theo runbook và xác minh backup/restore trước khi tiếp tục.
8. Sau khi xử lý, xác nhận Synced, health tốt và SLI không suy giảm.
9. Ghi nhận nguyên nhân và bổ sung policy ngăn tái diễn.

Không nên xóa hoặc sửa thủ công nhiều tài nguyên để làm cho dashboard xanh trước khi xác định nguồn drift. Việc đó có thể che dấu nguyên nhân và làm thay đổi ngoài dự kiến lan rộng.

## 19. Quy trình đưa một ứng dụng vào GitOps

1. **Kiểm kê tài nguyên:** Deployment, Service, ConfigMap, Secret reference, ServiceAccount, RBAC, NetworkPolicy, HPA, PVC và các dependency.
2. **Xác định owner:** repository, team, namespace, cluster và controller quản lý.
3. **Đưa manifest vào Git:** chọn Kustomize, Helm hoặc renderer thống nhất.
4. **Tách cấu hình theo môi trường:** base và overlay/values; tránh lưu credential plaintext.
5. **Thiết lập CI:** validate YAML, render manifest, policy checks, image scan và kiểm tra diff.
6. **Cấu hình GitOps controller:** source, revision, path, destination và quyền tối thiểu.
7. **Chọn sync policy:** manual hay automated; self-heal và prune theo mức rủi ro.
8. **Bảo vệ repository:** branch protection, required review, CODEOWNERS và audit.
9. **Thử drift:** sửa một trường trong môi trường thử nghiệm và xác nhận detection/self-heal đúng như thiết kế.
10. **Thử prune có kiểm soát:** xóa manifest thử nghiệm và xác minh phạm vi resource bị xóa.
11. **Thử rollback:** revert commit và xác nhận cluster về revision trước.
12. **Thiết lập monitoring/runbook:** source health, sync, drift, workload health và SLI.

## 20. Những lỗi GitOps thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| CI và GitOps cùng apply một Deployment | Hai hệ thống ghi đè cấu hình | CI cập nhật Git; controller áp dụng vào cluster |
| Git branch production không được bảo vệ | Người không phù hợp có thể thay đổi cluster | Branch protection, review và CODEOWNERS |
| Dùng image tag có thể bị ghi đè | Cùng commit có thể chạy image content khác nhau | Dùng digest hoặc tag immutable |
| Bật prune rộng mà không review | Resource quan trọng bị xóa | Phân loại resource, bảo vệ stateful và review deletion |
| Bật self-heal khi chưa có emergency procedure | Hotfix bị controller hoàn tác | Định nghĩa quy trình incident và cập nhật Git ngay |
| Hai GitOps controller quản lý cùng resource | Reconcile conflict và drift liên tục | Một owner cho mỗi resource |
| Ignore differences quá rộng | Drift quan trọng bị che | Chỉ ignore field có controller owner rõ ràng |
| Lưu Secret plaintext trong Git | Lộ credential và private key | SOPS, External Secrets hoặc secret manager |
| Controller có cluster-admin không giới hạn | Repository/controller bị xâm nhập gây ảnh hưởng rộng | RBAC tối thiểu và giới hạn project/destination |
| Chỉ kiểm tra Synced | Workload có thể Degraded dù manifest đã apply | Kiểm tra health và SLI sau sync |
| Không kiểm thử prune/rollback | Phục hồi khó khi release lỗi | Diễn tập trên môi trường thử nghiệm |
| Render phụ thuộc version không cố định | Manifest khác giữa lần build | Pin chart, plugin và tool version |

## 21. Câu hỏi tự kiểm tra

1. GitOps định nghĩa desired state ở đâu và ai thực hiện reconciliation?
2. GitOps controller khác Deployment controller như thế nào?
3. Vì sao pull-based delivery giúp giảm credential ghi cluster trong CI?
4. Drift là gì? Drift detection khác self-heal như thế nào?
5. Prune có thể gây rủi ro gì với PVC, CRD và database?
6. Vì sao một ứng dụng có thể Synced nhưng Degraded?
7. CI nên tạo artifact và cập nhật Git như thế nào để cùng image digest đi qua staging và production?
8. Vì sao CI và GitOps không nên cùng quản lý một tài nguyên Kubernetes?
9. Secret được quản lý trong GitOps bằng những cách nào mà không lưu plaintext?
10. Khi HPA điều khiển replicas, cần tránh xung đột với GitOps ra sao?
11. Nếu Git provider tạm thời mất kết nối, workload đang chạy và khả năng deploy mới bị ảnh hưởng thế nào?
12. Rollback bằng Git revert có tự hoàn tác database migration hay side effect không?

GitOps đưa cấu hình triển khai về một nguồn sự thật có lịch sử và quy trình review. Controller liên tục so sánh cấu hình đã duyệt với trạng thái trong cluster, phát hiện drift và thực hiện sync theo policy. CI tạo artifact và cập nhật cấu hình; GitOps controller áp dụng cấu hình; Kubernetes controllers duy trì workload runtime; monitoring xác nhận dịch vụ đáp ứng SLO. Khi ownership, RBAC, self-heal, prune, secret handling và rollback được thiết kế rõ ràng, GitOps giúp triển khai có thể kiểm toán, lặp lại và phục hồi nhất quán.
