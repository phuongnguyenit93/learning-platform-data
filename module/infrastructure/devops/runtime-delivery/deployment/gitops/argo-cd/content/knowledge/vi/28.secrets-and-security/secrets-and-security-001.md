# Phân biệt GitOps manifest với nơi lưu giữ giá trị bí mật

GitOps cần mô tả trạng thái mong muốn có thể xem xét và đối soát. Điều đó không bắt buộc mọi mật khẩu, token hoặc private key phải xuất hiện dưới dạng đọc được trong repository. Manifest có thể mô tả tên Secret, key ứng dụng cần dùng, nguồn cấp, danh tính được phép đọc và cách đưa dữ liệu vào workload, trong khi giá trị thật được quản lý theo một vòng đời riêng.

Trong module **DEVOPS_ARGO_CD**, Argo CD lấy cấu hình được quản lý làm desired state rồi đối soát với Kubernetes. Bài học này phân biệt phần khai báo nên có trong Git với nơi giữ giá trị bí mật và các bản sao lúc chạy. Từ đó có thể thiết kế quyền, phục hồi và rotation mà không vô tình đưa credential vào chart values, manifest render hoặc log.

Các URL, tên resource, endpoint và đường dẫn bên dưới là minh họa. Lab chỉ dùng một giá trị giả lập mới, không dùng credential production. Mọi lệnh Kubernetes trong bài dành cho môi trường lab đã chuẩn bị; chúng không được thực hiện chỉ vì tài liệu đang được biên soạn.

## 1. Git lưu hợp đồng triển khai, secret store giữ dữ liệu theo quyền riêng

Có ba câu hỏi cần trả lời tách biệt:

1. Ứng dụng cần bí mật nào, ở namespace nào và nhận dưới tên/key nào?
2. Giá trị thật được tạo, lưu, cấp quyền và đổi ở hệ thống nào?
3. Giá trị đi qua những thành phần nào trước khi ứng dụng sử dụng?

| Thông tin | Ví dụ | Nơi quản lý phù hợp trong một thiết kế tham chiếu |
|---|---|---|
| Tên Secret runtime | payment-credentials | Manifest workload hoặc cấu hình cấp Secret trong Git |
| Key workload cần đọc | password | Hợp đồng manifest/application |
| Store/path nguồn | SecretStore của nhóm, đường dẫn dev/payments | Khai báo tham chiếu có kiểm soát |
| Mật khẩu/token thật | Giá trị credential đang có hiệu lực | Secret manager hoặc cơ chế cấp giá trị đã chọn |
| Quyền đọc nguồn | Identity và policy theo app/môi trường | Hệ thống identity, provider policy và RBAC |
| Giá trị đã cấp cho Pod | File mount hoặc biến môi trường | Runtime, được bảo vệ theo mô hình vận hành |
| Khóa giải mã | Private key, KMS quyền decrypt | Miền quyền riêng, có kế hoạch backup/rotation |

Git có thể ghi quyết định “ứng dụng dùng Secret payment-credentials, key password” mà không ghi chính password. Người review vẫn kiểm tra được wiring, phạm vi đích, image, resource và quyền liên quan.

Secret store bên ngoài là một lựa chọn kiến trúc, không phải mọi hệ thống đều bắt buộc cùng một sản phẩm. Cần nêu rõ đâu là nguồn giữ giá trị gốc, đâu là bản sao phân phối và ai chịu trách nhiệm từng nơi. Chỉ đổi tên file thành secrets.yaml không tạo được sự phân tách này.

## 2. Base64, Secret và ConfigMap không phải cùng một bảo đảm bảo mật

Kubernetes Secret có thể biểu diễn dữ liệu bằng `data` dạng base64 hoặc nhận `stringData`. Base64 là mã hóa biểu diễn có thể đảo ngược, không phải mã hóa bảo mật. Một người đọc được manifest chứa dữ liệu base64 thường có thể khôi phục giá trị mà không cần khóa. Xem [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Hai ví dụ dưới chỉ minh họa dạng dữ liệu không nên commit với giá trị thật:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-credentials
stringData:
  password: "<GIA_TRI_BI_MAT_DANG_DOC_DUOC>"
```

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-credentials
data:
  password: "<BASE64_CUA_GIA_TRI_BI_MAT>"
```

Placeholder không phải credential hợp lệ; không apply các đoạn này như resource lab. Thay plaintext bằng base64 không biến manifest thành ciphertext có khóa quản lý riêng.

ConfigMap phù hợp cấu hình không bí mật. Đưa token vào ConfigMap, annotation, label, Helm parameter hoặc command argument vẫn là lưu giá trị ở một mặt phẳng cấu hình dễ bị đọc/ghi nhận; tên field không làm dữ liệu bớt nhạy cảm.

Secret trong Kubernetes cũng cần được bảo vệ ở storage và API. Không suy ra dữ liệu đã mã hóa ở etcd chỉ vì resource có kind Secret; xác nhận cấu hình encryption at rest/KMS của cluster, quyền RBAC và backup. Xem [Encrypting confidential data at rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).

Encryption at rest giúp bảo vệ dữ liệu lưu trữ theo cấu hình, nhưng người có quyền đọc Secret qua API vẫn có thể nhận giá trị giải mã. Quyền tạo/sửa workload cũng phải được đánh giá vì workload có thể được cấu hình để sử dụng Secret trong phạm vi của nó.

## 3. Xác định điểm giá trị thật được lấy và xuất hiện

```mermaid
flowchart LR
    G[Git: manifest và tham chiếu] --> A[Argo CD sync khai báo]
    A --> C[Controller hoặc CSI ở cluster đích]
    S[Secret store: giá trị và phiên bản] --> C
    I[Identity và policy cho phép đọc] --> C
    C --> K[Kubernetes Secret hoặc volume runtime]
    K --> W[Workload sử dụng giá trị]
```

Sơ đồ minh họa một thiết kế cấp dữ liệu tại cluster đích. Nếu dùng operator tạo Secret, giá trị thật có bản sao trong Kubernetes Secret. Nếu dùng CSI mount trực tiếp, cần xem driver/provider có đồng bộ thêm Kubernetes Secret hay không; không mặc định “dùng CSI” đồng nghĩa không tồn tại bản sao API.

Một luồng khác lấy bí mật ngay ở bước render của Argo CD, chẳng hạn plugin đọc vault rồi sinh Secret manifest. Khi đó giá trị đi qua môi trường render và các thành phần lưu/trao đổi generated manifests. Phải đưa các thành phần đó vào miền tin cậy.

Tài liệu Argo CD hiện khuyến nghị cấp bí mật tại destination cluster. Tài liệu cũng nêu rủi ro của secret-injection lúc manifest generation vì generated manifests có thể chứa giá trị trong Redis cache và được cung cấp qua repo-server. Xem [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

Điểm phân biệt không chỉ là file Git có plaintext hay không. Một repo chỉ chứa placeholder vẫn có thể dẫn đến giá trị thật xuất hiện ở CI artifact, plugin log, manifest render hoặc cache sau khi thay thế placeholder.

Đánh dấu nơi giải mã/lấy giá trị trên sơ đồ hệ thống thực. Với mỗi mũi tên, xác định identity, quyền, kênh truyền, retention và cách quan sát mà không log nội dung bí mật. Làm rõ bản sao nào tồn tại sau khi job/Pod kết thúc.

## 4. So sánh các cách cấp bí mật mà không đồng nhất chức năng

| Mô hình | Git chứa gì? | Nơi giá trị được lấy/giải mã | Bản sao runtime cần quản lý |
|---|---|---|---|
| Secret được cấp riêng ngoài Git | Manifest workload tham chiếu tên/key | Quy trình cấp Secret được giao | Kubernetes Secret và nơi Pod nhận dữ liệu |
| External Secrets Operator | ExternalSecret, store/reference, mapping key | Controller theo provider identity | Kubernetes Secret được tạo/cập nhật |
| Secrets Store CSI Driver | SecretProviderClass và volume reference | CSI/provider theo cấu hình đích | Volume; có thể thêm Kubernetes Secret nếu bật sync |
| Sealed Secrets | Resource chứa ciphertext | Controller có private key thích hợp | Secret được giải mã trong cluster |
| SOPS cùng luồng giải mã được chọn | File có giá trị được mã hóa và metadata cần thiết | Nơi giữ identity/key và chạy giải mã | Phụ thuộc nơi giải mã và đầu ra được lưu |
| Plugin inject khi render | Placeholder/reference hoặc ciphertext | Môi trường manifest generation | Generated manifests, cache và Secret được apply |

External Secrets Operator lấy dữ liệu theo khai báo rồi lưu vào Secret đích; nó không làm Kubernetes Secret tự biến thành một tham chiếu không có dữ liệu. Xem [ExternalSecret API](https://external-secrets.io/latest/api/externalsecret/).

CSI cho phép mount dữ liệu từ secret store vào filesystem container. Tính năng đồng bộ thêm Secret là một cấu hình riêng cần kiểm tra. Xem [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) và [Sync as Kubernetes Secret](https://secrets-store-csi-driver.sigs.k8s.io/topics/sync-as-kubernetes-secret).

Không chọn theo khẩu hiệu “đã dùng vault nên không còn secret trong cluster”. Hỏi rõ workload nhận dữ liệu bằng gì, có cache/copy nào, có cần API Secret không và ứng dụng cập nhật giá trị khi nào.

Mỗi mô hình cần quyền và quy trình phục hồi khác nhau. Chọn giải pháp có thể vận hành trong môi trường đích, với phạm vi cấp dữ liệu và chính sách rotation cụ thể, thay vì cài nhiều cơ chế rồi để chúng cùng ghi một Secret/key.

## 5. Manifest tham chiếu vẫn là một đầu vào có quyền lực

Tách giá trị khỏi Git giúp người chỉ đọc repo không tự đọc được credential nếu không có các quyền khác. Nhưng quyền ghi manifest được chấp nhận triển khai có thể cho phép đổi cách workload sử dụng dữ liệu, nên không xem Git writer là vai trò vô hại đối với bí mật.

Ví dụ một thay đổi có thể đổi tên Secret mount, thêm container đọc volume hoặc thay command ứng dụng. Với operator, đổi remoteRef tới path khác có thể mở rộng dữ liệu được lấy nếu provider identity đang quá rộng. Cần giới hạn cả quyền nguồn lẫn cấu hình được phép triển khai.

| Vai trò | Phạm vi cần xác định |
|---|---|
| Người đọc Git | Manifest/metadata nào được xem; có ciphertext và quyền decrypt hay không |
| Người sửa/merge manifest | Có thể đổi image, Secret reference, command hoặc quyền runtime tới đâu |
| Argo CD | Repo/destination/resource nào được đối soát, và quyền Kubernetes thực được cấp |
| Secret controller/CSI | Provider identity nào, được đọc path/key/namespace nào |
| Workload | Chỉ nhận dữ liệu cần dùng; không tự có toàn bộ quyền secret store |
| Người vận hành | Quyền đọc Secret, exec/debug Pod, backup và truy cập node/control plane |

AppProject giúp giới hạn phạm vi Argo CD, nhưng không tự là một policy engine xác minh mọi field Secret reference hoặc remote path. RBAC Kubernetes/provider, namespace isolation, admission policy và kiểm soát nguồn Git cần được phối hợp theo mô hình đe dọa.

Kubernetes khuyến nghị hạn chế quyền đối với Secrets và lưu ý quyền tạo Pod có thể dẫn đến khả năng sử dụng dữ liệu Secret. Xem [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Với ESO, đánh giá quyền tạo/sửa SecretStore, ClusterSecretStore, ExternalSecret và token/identity mà controller có thể dùng. Scope namespace và provider policy phải khớp ranh giới nhóm/môi trường; xem [ESO Security Best Practices](https://external-secrets.io/latest/guides/security-best-practices/).

## 6. Lab cơ bản: cấp giá trị giả lập ngoài Git

Lab dùng cluster/context `management`, namespace workload `secret-boundary-lab` và Argo CD ở namespace `argocd`. Client chạy Bash trên Linux/WSL, có kubectl kết nối đúng cluster. Tên context và registry phải được điều chỉnh cho môi trường thật.

Mục tiêu chỉ là chứng minh manifest có thể chạy với Secret được cấp riêng mà không commit giá trị. Lab chưa thay thế một secret manager production hoặc quy trình cấp credential tự động.

Chuẩn bị namespace bằng quyền bootstrap lab, ngoài Application:

```bash
kubectl --context management create namespace secret-boundary-lab
```

Nếu namespace đã có, xác nhận đúng phạm vi rồi bỏ qua bước tạo. Dùng một giá trị giả lập mới, không dùng lại password/token từ hệ thống thật. Nhập qua prompt, không viết giá trị vào command line, file values hoặc shell history:

```bash
set -euo pipefail
set +x
read -r -s -p 'Nhap gia tri gia lap moi cho lab: ' LAB_PASSWORD
printf '\n'
test -n "$LAB_PASSWORD"
printf '%s' "$LAB_PASSWORD" | \
  kubectl --context management -n secret-boundary-lab create secret generic \
    payment-credentials --from-file=password=/dev/stdin
unset LAB_PASSWORD
```

`/dev/stdin` ở đây là luồng stdin của client Linux/WSL. `--from-file=password=<path>` tạo key password từ dữ liệu đầu vào; tham khảo [kubectl create secret generic](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_generic/). Không thêm `-o yaml` hoặc một bước tee để lưu/hiển thị nội dung Secret vào artifact.

Đoạn lệnh giảm việc đặt giá trị trong lịch sử/argument/output của lab, không biến terminal/client hoặc Kubernetes thành môi trường không cần tin cậy. Giá trị vẫn đi qua bộ nhớ client và Kubernetes API, được lưu theo cấu hình cluster. Unset biến không phải bằng chứng mọi bản sao bộ nhớ đã được xóa an toàn.

Lệnh tạo mới sẽ không cập nhật Secret đã có. Nếu có resource trùng tên, kiểm tra owner và mục đích trước; không xóa/ghi đè Secret để làm lab chạy qua. Rotation/cấp lại cần một quy trình riêng giữ đúng quyền và ứng dụng đang sử dụng.

## 7. Đưa manifest tham chiếu vào repo GitOps

Repo lab chỉ có cấu hình không chứa giá trị password:

```text
secret-boundary-config/
└── apps/probe/
    ├── configmap.yaml
    └── deployment.yaml
```

`apps/probe/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-probe-config
data:
  PAYMENT_API_ENDPOINT: https://api.example.test
```

Endpoint chỉ là cấu hình minh họa không bí mật; probe dưới đây không thực hiện giao dịch tới endpoint. `apps/probe/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-boundary-probe
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-boundary-probe
  template:
    metadata:
      labels:
        app: secret-boundary-probe
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: probe
          image: busybox:1.37.0
          command:
            - sh
            - -c
          args:
            - |
              set -eu
              test -s /run/credentials/password
              printf '%s\n' 'credential-file-present'
              exec sleep 3600
          env:
            - name: PAYMENT_API_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: payment-probe-config
                  key: PAYMENT_API_ENDPOINT
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test -s /run/credentials/password
            initialDelaySeconds: 2
            periodSeconds: 5
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
          volumeMounts:
            - name: credentials
              mountPath: /run/credentials
              readOnly: true
      volumes:
        - name: credentials
          secret:
            secretName: payment-credentials
            optional: false
            defaultMode: 0440
            items:
              - key: password
                path: password
```

Chọn/pin image theo policy của môi trường khi thực hành. Probe chỉ xác nhận file password có dữ liệu, không in giá trị, không xác thực password với dịch vụ nào và không chứng minh credential có quyền đúng.

Trong Git có tên Secret, key và mount path. Giá trị thật nằm trong Secret được cấp ngoài repo. Không chép Secret đó vào repo chỉ để cho Argo CD “nhìn đủ mọi resource”. Nếu resource được một quy trình/operator khác sở hữu, ghi rõ ownership và điều kiện sẵn sàng thay vì để hai nguồn cùng ghi dữ liệu.

## 8. Đồng bộ phần khai báo bằng Argo CD và kiểm tra không in giá trị

Commit hai file manifest ở phần 7 vào branch lab của repo thật. Project `secret-boundary-lab` có thể giới hạn resource Git được áp dụng như sau; lưu ngoài thư mục apps/probe để Application workload không quản lý chính project của nó:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secret-boundary-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/secret-boundary-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: secret-boundary-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: ConfigMap
```

Mẫu không cho Application này apply Secret từ Git. Đây là phạm vi điều khiển của project, không phải quy tắc chặn mọi principal Kubernetes khác tạo Secret hoặc mọi container đọc Secret đã mount.

Application `application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: secret-boundary-probe
  namespace: argocd
spec:
  project: secret-boundary-lab
  source:
    repoURL: https://git.example.com/platform/secret-boundary-config.git
    targetRevision: main
    path: apps/probe
  destination:
    server: https://kubernetes.default.svc
    namespace: secret-boundary-lab
```

Thay repoURL/branch bằng dữ liệu lab. Project và Application được áp dụng bằng quyền bootstrap đã chuẩn bị; repo read credential được cấp riêng. Baseline sync thủ công để người học đọc desired manifests trước:

```bash
kubectl --context management apply -f project.yaml
kubectl --context management apply -f application.yaml
argocd app get secret-boundary-probe --refresh
argocd app manifests secret-boundary-probe --source git
argocd app diff secret-boundary-probe
argocd app sync secret-boundary-probe
argocd app wait secret-boundary-probe --sync --health --timeout 180
```

Manifest render của lab chỉ có ConfigMap/Deployment và Secret reference, không chứa giá trị password. Nếu output xuất hiện dữ liệu bí mật thì dừng chia sẻ output và xác định pipeline nào đã inject, thay vì coi đó là điều kiện bình thường của GitOps.

Kiểm tra metadata và kết quả probe mà không đọc nội dung:

```bash
kubectl --context management -n secret-boundary-lab get secret payment-credentials
kubectl --context management -n secret-boundary-lab rollout status \
  deployment/secret-boundary-probe --timeout=180s
kubectl --context management -n secret-boundary-lab exec \
  deployment/secret-boundary-probe -c probe -- test -s /run/credentials/password
```

Lệnh get Secret mặc định chỉ hiển thị thông tin tổng quan như tên/type/số key; không thêm output data, decode hoặc cat file. Lệnh test kết thúc thành công chỉ cho biết file có dữ liệu, không chứng minh đúng password hoặc ứng dụng kết nối được dịch vụ thật.

Argo CD quản lý các resource nằm trong desired state của Application. Secret được tạo riêng trong lab không tự trở thành resource Argo CD sẽ tái tạo chỉ vì Deployment tham chiếu nó. Khi thiếu Secret/key, workload có thể không khởi động đúng dù Git không thay đổi; cần quan sát điều kiện runtime bên cạnh sync status.

Đây cũng là cách đánh giá khả năng phục hồi: apply lại hai manifest từ Git không khôi phục được giá trị giả lập nếu Secret nguồn đã mất. Phải có quy trình cấp lại hoặc nguồn giá trị đã quản lý, không lấy việc Git clone thành công làm bằng chứng khôi phục đầy đủ.

## 9. Mở rộng sang ExternalSecret: Git giữ yêu cầu lấy dữ liệu

Một biến thể tự động hơn là operator ở cluster đích lấy dữ liệu từ secret manager và tạo Secret runtime. Ví dụ dưới giả định ESO/CRD tương ứng đã được cài, SecretStore payments-dev-store trong namespace lab đã Ready và provider identity chỉ được đọc dữ liệu lab được giao.

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: payment-runtime
  namespace: secret-boundary-lab
spec:
  refreshPolicy: Periodic
  refreshInterval: 1h
  secretStoreRef:
    name: payments-dev-store
    kind: SecretStore
  target:
    name: payment-credentials-external
    creationPolicy: Owner
    deletionPolicy: Retain
  data:
    - secretKey: password
      remoteRef:
        key: dev/payments/application-auth
        property: password
```

Đây là biến thể riêng, không áp dụng song song để tiếp quản payment-credentials được cấp thủ công ở lab trước. Nếu triển khai biến thể, workload tương ứng phải tham chiếu target payment-credentials-external và có owner/quyền đã xác định. Project/RBAC phải cho phép resource ExternalSecret đúng phạm vi.

Các thông tin trong Git là store name, remote key/property, key runtime và policy refresh. Giá trị password thật không được đặt vào remoteRef.key hoặc một field template plaintext. SecretStore mô tả kết nối/provider và cơ chế xác thực; identity hoặc credential tham chiếu vẫn cần được cấp và bảo vệ riêng. Xem [SecretStore API](https://external-secrets.io/latest/api/secretstore/).

Kiểm tra CRD/version trước khi gửi resource; không tự đổi apiVersion chỉ để vượt lỗi schema. Với provider cần cấu trúc khác, map field/key theo tài liệu bản cài và dữ liệu nguồn thực.

`Periodic` với refreshInterval tạo một lịch lấy lại dữ liệu theo policy, không phải cam kết mọi Pod sẽ nhận credential mới chính xác sau một giờ. Cần quan sát provider, operator status, Secret đích và cơ chế ứng dụng đọc lại dữ liệu.

Ownership/deletion cần quyết định riêng. `creationPolicy: Owner` liên quan ownerReference của Secret đích; xóa ExternalSecret có thể kéo theo garbage collection Secret. `deletionPolicy: Retain` điều khiển trường hợp dữ liệu bị xóa ở provider, không có nghĩa mọi kiểu xóa đều giữ Secret. Xem [ESO ownership and deletion policy](https://external-secrets.io/latest/guides/ownership-deletion-policy/).

Không thử quyền bằng cách đổi remoteRef sang path nhạy cảm ngoài phạm vi. Chứng minh policy với dữ liệu lab và identity giới hạn; test hợp lệ nên cho thấy đúng path được cấp, sai phạm vi bị từ chối và không có giá trị được in vào log.

## 10. Khi ciphertext nằm trong Git, khóa và điểm giải mã vẫn ở miền riêng

“Không commit plaintext secret” không đồng nghĩa không bao giờ có dữ liệu mã hóa trong Git. Một thiết kế có thể lưu ciphertext được tạo bằng cơ chế mã hóa thực, trong khi quyền decrypt/private key được quản lý riêng.

SOPS hỗ trợ mã hóa dữ liệu trong các định dạng cấu hình và dùng các cơ chế như KMS/age/PGP tùy lựa chọn. Khi dùng với Argo CD, phải biết thành phần nào thực hiện giải mã; không giả định đặt file SOPS vào repo là Argo CD tự hiểu mọi cấu hình giải mã. Xem [SOPS documentation](https://getsops.io/docs/).

Sealed Secrets dùng công cụ mã hóa và controller giải mã thành Kubernetes Secret theo key/scope được cấu hình. Git có thể giữ resource đã seal, nhưng controller/private key và Secret runtime vẫn cần được vận hành. Xem [Sealed Secrets project](https://github.com/bitnami/sealed-secrets).

Các câu hỏi cần trả lời:

- Giá trị nào thực sự được mã hóa, và field/metadata nào vẫn đọc được?
- Identity nào có quyền decrypt hoặc dùng KMS key?
- Khóa giải mã dùng được có bị lưu cùng ciphertext trong cùng miền truy cập không?
- Giải mã tại cluster đích hay tại CI/Argo CD render, và output được giữ ở đâu?
- Backup key, quy trình phục hồi và thu hồi quyền hoạt động thế nào?

Key renewal/re-encryption và rotation credential là hai việc khác nhau. Mã hóa lại cùng password bằng key mới không tự làm password cũ mất hiệu lực ở database/API. Nếu key cũ đã lộ và ciphertext cũ còn trong lịch sử/bản sao, cần đánh giá những giá trị đã có thể bị giải mã và thực hiện phục hồi tương ứng.

Repo private, file bị gitignore hoặc tên file ẩn không thay thế encryption và access control. Gitignore cũng không xóa dữ liệu đã được commit trước đó. Ngược lại, dùng encryption đúng không loại bỏ nhu cầu bảo vệ plaintext sau khi giải mã và workload được phép sử dụng nó.

## 11. Rotation có vòng đời riêng với commit và sync

Có thể đổi giá trị trong secret manager mà manifest Git giữ nguyên cùng reference. Đây là trạng thái bình thường của mô hình tham chiếu; phải có audit/version ở hệ thống giá trị để giải thích thay đổi ngoài Git.

```mermaid
sequenceDiagram
    participant S as Secret store
    participant C as Controller hoặc CSI
    participant R as Secret hoặc volume runtime
    participant W as Ứng dụng
    S->>S: Tạo hoặc kích hoạt phiên bản mới
    C->>S: Đọc theo identity và policy
    S-->>C: Giá trị được phép cấp
    C->>R: Cập nhật bản phân phối
    R-->>W: Dữ liệu có thể được nhận lại
    W->>W: Reload hoặc rollout theo thiết kế
```

Không gộp “giá trị nguồn đã đổi”, “Secret đích đã cập nhật” và “ứng dụng đang dùng giá trị mới” thành một trạng thái.

| Cách workload nhận dữ liệu | Điều phải kiểm tra khi giá trị đổi |
|---|---|
| Biến môi trường từ Secret | Container đang chạy không tự thay environment; cần cơ chế restart/rollout phù hợp |
| Secret volume mount thông thường | Dữ liệu được chiếu cập nhật có độ trễ; ứng dụng cần đọc lại/reload |
| Secret mount qua subPath | Không tự nhận cập nhật Secret theo cách volume thông thường |
| CSI volume | Driver/provider, tính năng rotation và ứng dụng đọc lại dữ liệu |
| Ứng dụng tự gọi provider | Identity, lease/TTL, cache, retry và thu hồi quyền của client |

Xem [Distribute credentials securely](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) về cách dùng Secret và [Secret volume update behavior](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod). Không coi một readiness probe chỉ kiểm tra file tồn tại là phép kiểm chứng rotation nghiệp vụ.

Rotation cần phối hợp với dịch vụ xác thực: có cho phép credential cũ/mới chồng lấn không, ứng dụng reconnect khi nào và thu hồi credential cũ sau bằng chứng nào. Một file mới được mount không tự đổi password ở database nếu hệ thống nguồn chưa thay tương ứng.

Revert commit ứng dụng không tự revert giá trị ở secret manager. Pin một version secret có thể giúp kiểm soát tái hiện theo yêu cầu, nhưng version đó phải còn được giữ và chưa bị thu hồi; chọn latest cũng cần chấp nhận việc giá trị thay đổi mà Git SHA không đổi.

Trong lab trước, probe chỉ test dữ liệu hiện diện. Muốn diễn tập rotation thật, dùng một dịch vụ lab có cơ chế xác thực và tiêu chí quan sát không tiết lộ credential; ghi nhận phiên bản/audit event thay vì chép giá trị vào báo cáo.

## 12. Bootstrap và các bản sao ngoài workload cũng cần ownership

Argo CD có thể cần Git repository credential, cluster access, OIDC/client secret hoặc khóa liên quan hệ thống điều khiển. Những dữ liệu này khác với payment password của ứng dụng. Chúng có thể tồn tại dưới dạng Secret ở cluster quản lý và cần một luồng bootstrap/rotation riêng.

Không giải bài toán bootstrap bằng cách commit token cần để đọc chính secret manager vào repo cùng manifest. Thiết kế điểm tin cậy ban đầu rõ ràng: identity federation/workload identity khi phù hợp, hoặc quy trình cấp credential được kiểm soát, phạm vi hẹp và có khả năng thu hồi.

| Bản sao/điểm xử lý | Câu hỏi vận hành |
|---|---|
| Secret manager | Ai tạo/đổi/đọc được version và audit lưu bao lâu? |
| Kubernetes Secret | Ai có quyền API, storage/backup được bảo vệ thế nào? |
| Pod volume/environment | Container nào nhận dữ liệu, exec/debug/core dump được kiểm soát ra sao? |
| CI runner | Có render, log hoặc lưu artifact chứa dữ liệu không? |
| Argo CD render/cache | Có plugin inject giá trị và principal nào truy cập được output? |
| Backup/export | Có Secret/key nào nằm trong bản sao, ai được restore/đọc? |

Masking trên UI hoặc CI chỉ là một lớp giảm hiển thị, không xóa giá trị khỏi mọi API, artifact hoặc cache khác. Không dựa vào việc một màn hình che dấu sao để kết luận hệ thống chưa lưu plaintext.

Với cluster đích cấp giá trị, Argo CD có thể không cần quyền provider đọc giá trị để render workload reference. Điều đó không tự chứng minh toàn bộ control plane không bao giờ có thể đọc runtime Secret; vẫn phải xem quyền Kubernetes, network, backup và người vận hành thực.

Ghi lại đường dẫn dữ liệu và owner bằng metadata không chứa giá trị: ứng dụng, môi trường, store/reference, phiên bản hoặc audit ID nếu policy cho phép, thời điểm quan sát và phương thức cấp. Metadata cũng có thể nhạy cảm về kiến trúc, nên quyền đọc repo vẫn cần phù hợp.

## 13. Kiểm tra, xử lý lộ lọt và phục hồi theo đúng nguồn

### 13.1. Kiểm tra mà không xuất giá trị bí mật

Review phải bao gồm source files, chart values/parameters, generated manifests, script CI và nơi lưu artifact. Secret scanner có ích để phát hiện một số kiểu token, nhưng scanner pass không chứng minh không có dữ liệu nhạy cảm hoặc đường cấp quyền quá rộng.

Ưu tiên kiểm tra sự tồn tại/key được khai báo, status của controller, phiên bản/audit event và phép thử ứng dụng có kiểm soát. Không in Secret data, decoded value hoặc toàn bộ environment để “xác nhận đúng”. Một hash của credential yếu cũng có thể tiết lộ thông tin; không tạo fingerprint tùy ý nếu không có mục đích và thiết kế phù hợp.

| Phép kiểm tra | Bằng chứng phù hợp |
|---|---|
| Manifest không mang giá trị thật | Diff/render chỉ có reference và cấu hình được phép |
| Identity chỉ đọc đúng phạm vi | Policy review và test lab cho phép/từ chối đúng nguồn |
| Dữ liệu đã được cấp | Status/Secret metadata và kiểm tra runtime không in giá trị |
| Rotation đã đi tới ứng dụng | Audit phiên bản cùng kiểm tra xác thực/reload của dịch vụ lab |
| Dựng lại được môi trường | Manifest, identity, store/key và dữ liệu cần thiết phục hồi đồng bộ |

### 13.2. Nếu credential đã được commit hoặc log

Ưu tiên thu hồi/rotate credential đã lộ theo hệ thống cấp nó, điều tra phạm vi và khôi phục dịch vụ. Xóa file khỏi HEAD không làm các commit cũ, clone, fork, cache hoặc artifact tự biến mất. Xem [Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

Sau đó phối hợp xử lý nơi lưu dữ liệu đã lộ theo quy trình, kiểm tra quyền/audit và ngăn tái diễn. Dọn lịch sử Git có tác động tới commit/ref và người cộng tác, nên không làm một force push tùy tiện rồi coi đó là thu hồi credential.

Nếu lộ cả khóa decrypt và ciphertext, đánh giá các giá trị có thể đã bị giải mã, khôi phục miền key/identity tin cậy rồi cấp credential mới theo thiết kế. Không dùng lại key bị nghi ngờ chỉ vì file mã hóa mới trông khác trước.

### 13.3. Phục hồi cần nhiều hơn một bản clone Git

Repo có thể khôi phục reference và cấu hình, nhưng không tự tái tạo secret value, provider version, KMS permission hoặc private key đã mất. Kế hoạch phục hồi phải kiểm tra store, identity, controller/CRD, key backup và dữ liệu đích cần thiết.

Giữ khả năng truy xuất phiên bản cần phục hồi theo policy; không giả định ciphertext cũ còn giải mã được sau khi mất key hoặc quyền. Với ExternalSecret/SealedSecret, xóa hoặc prune resource cấp dữ liệu có thể ảnh hưởng Secret runtime theo ownership; kiểm tra trước mọi thao tác vòng đời.

Diễn tập trên dữ liệu lab: phục hồi manifest, xác lập lại identity/store, cấp giá trị giả lập, xác nhận workload nhận được dữ liệu và hoạt động đúng phép thử. Không đưa plaintext vào Git làm bước tạm để rút ngắn bài diễn tập.

## 14. Tiêu chí thiết kế và hoàn tất bài thực hành

Một mô hình đã phân tách rõ manifest và giá trị khi có thể trả lời:

- Git chứa những reference/policy nào, và nơi nào giữ giá trị gốc?
- Ai có thể sửa manifest được triển khai, ai có thể đọc provider/Secret và ai có thể đọc tại runtime?
- Giá trị được lấy/giải mã ở đâu, có những bản sao/cache/artifact nào?
- Khi mất Secret đích, đổi giá trị nguồn hoặc mất key, ai cấp lại và ứng dụng phản ứng thế nào?
- Rollback ứng dụng có quan hệ gì với secret version và credential đang có hiệu lực?
- Có thể chứng minh các bước trên mà không in hoặc lưu lại giá trị nhạy cảm trong báo cáo không?

Lab cơ bản hoàn tất khi repo chỉ chứa ConfigMap không bí mật và Deployment reference, Secret giả lập được cấp riêng, Argo CD render/sync phần khai báo và probe xác nhận file có dữ liệu mà không xuất nội dung. Người học cũng phải giải thích được vì sao clone/sync lại Git chưa đủ để khôi phục giá trị đã cấp riêng.

Với biến thể operator/CSI hoặc dữ liệu mã hóa trong Git, bổ sung bằng chứng identity/key, scope nguồn, ownership và vòng đời bản sao runtime. Chọn một owner cho mỗi Secret/key và kiểm tra kết quả cấp/rotation theo ứng dụng thực.

GitOps quản lý hợp đồng triển khai có thể xem xét và đối soát. Giá trị bí mật có vòng đời cấp quyền, phân phối, đổi và thu hồi riêng. Thiết kế đúng nối được hai vòng đời bằng tham chiếu rõ ràng, giữ phạm vi truy cập cần thiết và chứng minh được khả năng vận hành mà không biến Git hoặc output render thành nơi lưu plaintext credential ngoài ý muốn.