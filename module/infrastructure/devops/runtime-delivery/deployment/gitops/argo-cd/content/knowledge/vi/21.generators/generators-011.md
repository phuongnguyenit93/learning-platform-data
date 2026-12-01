# Lọc kết quả bằng selector và kiểm soát tổ hợp sinh quá nhiều ứng dụng

Một ApplicationSet có thể sinh đúng cú pháp nhưng vượt xa phạm vi người vận hành mong muốn. Chẳng hạn, 40 ứng dụng kết hợp với 25 cluster có thể tạo 1.000 Application trước khi tính thêm branch hay môi trường. Selector giúp giữ những bộ tham số cần thiết; để kiểm soát quy mô còn phải dự đoán số lượng, đặt bộ lọc đúng vị trí và kiểm tra danh sách đầu ra trước khi triển khai.

Bài học phân biệt selector trên tham số generator với label của Application, giải thích các bẫy khi lọc và xây dựng lab Matrix từ ba ứng dụng, ba môi trường nhưng chỉ cho phép bốn Application cuối cùng. Lab dùng ConfigMap và sync thủ công để quan sát từng tầng.

## 1. Selector lọc tham số generator, không truy vấn Application đã sinh

Mỗi generator tạo các bộ tham số. Trường `selector` đi cùng generator giữ lại các bộ đáp ứng điều kiện trước khi template Application được áp dụng.

```yaml
generators:
  - list:
      elements:
        - appKey: catalog
          environment: dev
        - appKey: catalog
          environment: prod
    selector:
      matchLabels:
        environment: dev
```

Ở đây selector nhìn khóa environment trong phần tử List. Nó không tìm label environment trên Application live trong cluster, cũng không đọc labels từ manifest ConfigMap. Đây là dạng post-filter theo các giá trị do generator tạo. [Post Selector](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Post-Selector/).

Nếu muốn Application được sinh có label quản trị tương ứng, phải khai báo riêng:

```yaml
template:
  metadata:
    labels:
      governance.example.com/environment: '{{ .environment }}'
```

Ba loại selector cần phân biệt:

| Vị trí | Dữ liệu được chọn |
| --- | --- |
| `generators[].selector` | Kết quả tham số của generator tương ứng |
| `clusters.selector` | Cluster Secret theo labels của cluster trong Argo CD |
| `kubectl get applications -l ...` | Labels trên Application đang tồn tại |

Cùng dùng ý tưởng key/value nhưng không phải cùng tập dữ liệu. Đặt selector lệch một cấp YAML có thể chuyển ý nghĩa hoặc làm cấu hình không được xử lý như dự kiến.

Trong ví dụ và lab, dùng các khóa phẳng, rõ nghĩa như appKey, environment, rollout. Không coi selector là biểu thức Go template hoặc JSONPath tùy ý; khi dữ liệu phức tạp, xác định chính xác dạng tham số được generator/phiên bản tạo ra trước khi viết điều kiện.

## 2. MatchLabels và matchExpressions

### 2.1. Điều kiện trong cùng selector kết hợp bằng AND

```yaml
selector:
  matchLabels:
    rollout: enabled
  matchExpressions:
    - key: environment
      operator: In
      values: [dev, qa]
```

Một kết quả phải có rollout bằng enabled và environment thuộc dev hoặc qa. Hai giá trị trong In là lựa chọn cho cùng một khóa; chúng không biến toàn bộ selector thành OR giữa những điều kiện khác nhau.

Các operator dùng đúng chữ hoa/thường:

| Operator | Điều kiện | Quy tắc values |
| --- | --- | --- |
| In | Key có giá trị nằm trong tập cho phép | Tập không rỗng |
| NotIn | Giá trị không thuộc tập loại trừ, có cả trường hợp thiếu key | Tập không rỗng |
| Exists | Key tồn tại, không xét giá trị | Không khai báo values |
| DoesNotExist | Key không tồn tại | Không khai báo values |

Tất cả matchLabels và matchExpressions trong cùng selector phải đạt. Các semantics này theo Kubernetes label selector, trong khi dữ liệu được ApplicationSet kiểm tra là tham số generator. [Kubernetes Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Không dùng regex hay wildcard trong values rồi mong selector hiểu như SCM repositoryMatch hoặc Git directory pattern. `values: ["dev*"]` không mang nghĩa mọi môi trường có tiền tố dev.

### 2.2. Bẫy NotIn với dữ liệu thiếu khóa

Giả sử ba phần tử:

```yaml
- appKey: catalog
  rollout: enabled
- appKey: checkout
  rollout: disabled
- appKey: reports
```

Selector rollout NotIn disabled có thể giữ cả catalog và reports. Với reports, không có khóa rollout nên điều kiện phủ định chưa tạo được yêu cầu “đã được bật rõ ràng”.

Nếu quy ước là phải được cho phép tường minh, dùng:

```yaml
selector:
  matchLabels:
    rollout: enabled
```

Nếu thật sự cần “phải có key nhưng không mang giá trị disabled”, kết hợp Exists và NotIn:

```yaml
selector:
  matchExpressions:
    - key: rollout
      operator: Exists
    - key: rollout
      operator: NotIn
      values: [disabled]
```

Hai thiết kế phục vụ hai quy ước khác nhau. Chọn ý nghĩa trước rồi mới chọn operator. Dữ liệu mới thiếu nhãn không nên vô tình trở thành đủ điều kiện triển khai vì một bộ lọc phủ định quá rộng.

### 2.3. Selector rỗng và sai schema không phải khóa an toàn

Đừng dùng `selector: {}` để biểu diễn “không chọn gì”. Trong đường xử lý post-selector thông thường, selector rỗng không thêm điều kiện thu hẹp tập. Nếu muốn dừng triển khai, dùng cơ chế vận hành được thiết kế cho mục tiêu đó và kiểm tra tập sinh, thay vì dựa vào một object rỗng.

Giữ các giá trị điều khiển dạng chuỗi ổn định, chẳng hạn enabled/disabled hoặc dev/qa. `missingkey=error` của Go template giúp phát hiện tham chiếu template thiếu dữ liệu; nó không tự xác thực mọi khóa dùng trong selector. Một key sai chính tả có thể khiến tập kết quả thay đổi trước cả khi template được đánh giá.

## 3. Đếm tổ hợp trước khi viết template

Với hai tập độc lập A và B, Matrix tạo các cặp kết hợp. Nếu A có n phần tử và B có m phần tử, số ứng viên thường là n × m. Khi generator sau dùng tham số generator trước để chọn dữ liệu, cần tính theo tổng số kết quả tương ứng từng phần tử, không mặc định mọi phần tử có cùng số kết hợp.

Ví dụ độc lập:

| Tập ứng dụng | Tập đích | Số tổ hợp |
| --- | --- | --- |
| 3 ứng dụng | 3 môi trường | 9 |
| 40 ứng dụng | 25 cluster | 1.000 |
| 80 ứng dụng | 50 cluster | 4.000 |

Matrix hiện kết hợp hai child generator; không mô tả ba chiều bằng cách nhét ba child vào cùng một Matrix. Khi có thêm chiều branch, region hay tenant, cần xem thiết kế dữ liệu và giới hạn kết hợp/nesting của phiên bản đang dùng. [Matrix Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/).

Số Application không phải số workload, Pod hoặc tài nguyên Kubernetes. Một Application chứa 30 tài nguyên, triển khai tới 100 đích, có quy mô khác một Application chỉ chứa ConfigMap. Để ước lượng vận hành, cần ghi cả số Application và lượng tài nguyên/chi phí render/sync dự kiến.

Không dùng Merge chỉ như cách làm cho con số “nhỏ đi”. Merge ghép theo key và có semantics override riêng; chọn nó khi dữ liệu cần ghép theo danh tính tương ứng, không phải thay phép nhân một cách cơ học. [Merge Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

## 4. Lọc đúng vị trí để giảm ứng viên

```mermaid
flowchart TD
    Apps[3 ứng dụng] --> AppFilter[Child selector: rollout enabled]
    AppFilter --> TwoApps[2 ứng dụng]
    Envs[3 môi trường] --> Matrix[Matrix tạo 6 cặp]
    TwoApps --> Matrix
    Matrix --> FinalFilter[Parent selector: environment In dev, qa]
    FinalFilter --> Final[4 bộ tham số cho template]
```

Trong ví dụ này, child selector giảm app từ ba xuống hai trước kết hợp; Matrix vẫn tạo sáu cặp vì môi trường còn ba; selector của Matrix giữ bốn.

Nếu điều kiện môi trường có thể đặt ngay ở child môi trường, số tổ hợp trung gian có thể giảm còn bốn. Selector cuối hữu ích khi cần dữ liệu đã kết hợp, nhưng nó không hứa loại bỏ chi phí khám phá hoặc tạo ứng viên ở các tầng trước.

Với Git, SCM hay cluster discovery, ưu tiên hạn chế nguồn đúng phạm vi trước, sau đó dùng post-selector làm lớp lọc tham số. Ví dụ chọn đúng organization/repository/pattern hoặc cluster labels thay vì quét toàn hệ thống rồi loại gần hết ở cuối.

Cần chú ý phiên bản: từ Argo CD 3.0, nested selectors luôn được áp dụng, trường applyNestedSelectors bị bỏ qua. Những manifest cũ dựa vào việc nested selector không hoạt động có thể đổi số lượng đầu ra khi nâng cấp. Lab bên dưới dùng hành vi Argo CD 3.x; với bản cũ phải kiểm tra tài liệu và preview trước. [Upgrade 2.14 to 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#ignoring-applicationset-applynestedselectors-field).

## 5. Đặt ngân sách đầu ra và kiểm tra thay đổi tập

Selector là điều kiện chọn dữ liệu, không phải một con số tối đa. Chỉ ghi chú “không quá 100 app” trong comment không tạo một khóa chặn 101 app. Lab dùng bước kiểm tra preview độc lập trước apply để thực thi giới hạn đã định.

Một phiếu tác động cho mỗi thay đổi nên gồm:

```text
Danh sách đầu vào: ...
Số phần tử trước/sau từng lớp lọc: ...
Số Application kỳ vọng: ...
Số tối đa được duyệt: ...
Tên và destination được phép: ...
Application sẽ thêm: ...
Application sẽ sửa: ...
Application sẽ rời tập: ...
Nguồn dữ liệu có thể đổi ngoài commit: ...
Người duyệt thay đổi phạm vi: ...
```

Đếm tổng chưa đủ. Nếu trước có 40 Application và sau vẫn 40, vẫn có thể là xóa 20 rồi tạo 20 đối tượng khác. So sánh các tập identity namespace/name để tìm added/removed; kiểm tra spec của phần giao nhau để thấy đổi source, project hoặc destination.

Một điều kiện dừng hợp lý là: preview lỗi, không có đúng schema dự kiến, tập rỗng ngoài kế hoạch, vượt ngân sách, xuất hiện tên/destination ngoài allowlist hoặc có removed chưa được duyệt. Không âm thầm chuyển các trường hợp đó thành “không có gì để triển khai”.

## 6. Lab: chín khả năng, bốn Application

### 6.1. Phạm vi và công cụ

Dùng cluster lab riêng có Argo CD 3.x và ApplicationSet controller. Cần CLI argocd tương thích server, kubectl, Git và jq. Các lệnh shell là Bash; PowerShell cần đổi biến, quote và nối dòng. Bài học đưa ví dụ để thực hành, không thực thi các lệnh trên cluster của bạn.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác nhận Argo context đúng installation và Kubernetes context đúng management cluster. Destination nội bộ `https://kubernetes.default.svc` chỉ cluster của installation đó.

Repository lab cần hai thư mục workload:

```text
bootstrap/
  capdemo-project.yaml
  capdemo-appset.yaml
workloads/
  catalog/
    configmap.yaml
  checkout/
    configmap.yaml
```

Thay URL git.example.com bằng repository thật đọc được từ Argo CD. Credential Git được quản trị riêng, không đặt trong các file manifest. Commit, review và đưa workload lên revision main sẽ dùng trong source.

### 6.2. Workload có tên khác nhau trong cùng môi trường

File `workloads/catalog/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-filter-demo
  labels:
    training.example.com/lab: generator-selector
    training.example.com/component: catalog
data:
  component: catalog
  purpose: observe-generator-selection
```

File `workloads/checkout/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-filter-demo
  labels:
    training.example.com/lab: generator-selector
    training.example.com/component: checkout
data:
  component: checkout
  purpose: observe-generator-selection
```

Tên ConfigMap khác nhau vì catalog và checkout sẽ dùng chung namespace của từng môi trường. Nếu cả hai manifest cùng tên ConfigMap trong cùng namespace, bốn Application khác tên vẫn có thể tranh tài nguyên.

### 6.3. Namespace và project

```bash
kubectl --context "$KUBE_CONTEXT" create namespace capdemo-dev
kubectl --context "$KUBE_CONTEXT" create namespace capdemo-qa
```

Nếu tên đã tồn tại, kiểm tra chủ quản và nội dung trước khi tiếp tục. Không tạo namespace prod cho lab này. Kiểm tra set capdemo và bốn tên Application dự kiến chưa thuộc chủ quản khác.

File `bootstrap/capdemo-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: capdemo
  namespace: argocd
spec:
  description: Four reviewed Application combinations for the selector lab
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: capdemo-dev
    - server: https://kubernetes.default.svc
      namespace: capdemo-qa
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project là lớp giới hạn triển khai bổ sung, không ngăn generator tạo Application object có spec bị project từ chối. Bước preview vẫn cần chặn các Application ngoài tập duyệt trước khi chúng được sinh.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/capdemo-project.yaml
```

### 6.4. ApplicationSet có child selector và parent selector

File `bootstrap/capdemo-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: capdemo
  namespace: argocd
  labels:
    training.example.com/lab: generator-selector
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - matrix:
        generators:
          - list:
              elements:
                - appKey: catalog
                  rollout: enabled
                - appKey: checkout
                  rollout: enabled
                - appKey: reports
                  rollout: disabled
            selector:
              matchLabels:
                rollout: enabled
          - list:
              elements:
                - environment: dev
                - environment: qa
                - environment: prod
      selector:
        matchExpressions:
          - key: environment
            operator: In
            values: [dev, qa]
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'capdemo-{{ .appKey }}-{{ .environment }}'
      labels:
        governance.example.com/set-key: capdemo
        governance.example.com/application-key: '{{ .appKey }}'
        governance.example.com/environment: '{{ .environment }}'
        training.example.com/lab: generator-selector
    spec:
      project: capdemo
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: 'workloads/{{ .appKey }}'
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: 'capdemo-{{ .environment }}'
      syncPolicy:
        syncOptions:
          - FailOnSharedResource=true
```

Child selector nằm cùng cấp list thứ nhất. Parent selector nằm cùng cấp matrix. Cả hai khác metadata labels trong template.

Application con chưa bật auto-sync. `preserveResourcesOnDeletion: true` được chọn cho Application mới của lab, không phải một cơ chế giữ toàn bộ Application khi selector thu hẹp tập. `FailOnSharedResource=true` hỗ trợ phát hiện tài nguyên được Application khác quản lý; vẫn phải xem identity workload trong thiết kế. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

### 6.5. Tính đầu ra dự kiến bằng tay

Trước khi chạy CLI, ghi rõ phép tính:

```text
Ứng dụng thô: catalog, checkout, reports                         = 3
Sau child selector rollout=enabled: catalog, checkout            = 2
Môi trường thô: dev, qa, prod                                    = 3
Tổ hợp Matrix trước parent selector: 2 × 3                       = 6
Sau parent selector environment In dev,qa: 2 × 2                  = 4
```

Tập cuối phải đúng:

| Application | Source path | Destination namespace | ConfigMap |
| --- | --- | --- | --- |
| capdemo-catalog-dev | workloads/catalog | capdemo-dev | catalog-filter-demo |
| capdemo-catalog-qa | workloads/catalog | capdemo-qa | catalog-filter-demo |
| capdemo-checkout-dev | workloads/checkout | capdemo-dev | checkout-filter-demo |
| capdemo-checkout-qa | workloads/checkout | capdemo-qa | checkout-filter-demo |

Không có reports, không có prod. Hai ứng dụng trong cùng môi trường khác tên ConfigMap; cùng ConfigMap catalog ở dev và qa là hai đối tượng vì namespace khác nhau.

### 6.6. Preview và chặn đầu ra ngoài kế hoạch

```bash
argocd appset generate bootstrap/capdemo-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Xem đầy đủ bốn Application: tên, project, repository, revision, source path, destination, metadata và sync policy. Số lượng đúng chưa đủ nếu template đưa cả bốn Application vào cùng một namespace hoặc cùng source sai.

Tiếp tục dry-run để kiểm tra danh sách tên theo định dạng output hiện hành:

```bash
if ! argocd appset create bootstrap/capdemo-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > capdemo-preview.json; then
  printf '%s\n' 'STOP: preview failed'
  exit 1
fi

if ! jq -e '
  (.status.resources | type == "array") and
  (.status.resources | length == 4) and
  (([.status.resources[].name] | sort) ==
   (["capdemo-catalog-dev", "capdemo-catalog-qa",
     "capdemo-checkout-dev", "capdemo-checkout-qa"] | sort))
' capdemo-preview.json; then
  printf '%s\n' 'STOP: expected exactly the four reviewed Applications'
  exit 1
fi
```

Gate này chủ động dừng khi output sai schema, rỗng, thiếu/thừa hoặc trùng một tên thay cho tên khác. Bốn tên là allowlist được duyệt riêng cho lab, không phải giới hạn mặc định của Argo CD. Không tăng con số trong script chỉ để preview vượt qua khi chưa review tập mới.

Nếu phiên bản CLI/server cho output khác, đối chiếu command reference và output thực tế trước khi điều chỉnh phép kiểm tra. Không dùng fallback field rỗng khiến lỗi bị coi là danh sách hợp lệ. Các lệnh preview không lưu set; `generate` dùng để xem template, `create --dry-run` dùng để xem kết quả preview phía server. [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Output preview Application không phải bộ manifest cần apply song song bằng tay. Controller ApplicationSet phải là chủ quản của các Application được sinh.

### 6.7. Apply set sau khi preview đạt yêu cầu

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/capdemo-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset capdemo -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=capdemo \
  -o custom-columns='NAME:.metadata.name,PATH:.spec.source.path,DEST:.spec.destination.namespace'
```

Chờ controller reconcile và kiểm tra conditions nếu chưa thấy đủ bốn Application. Label selector trong lệnh kubectl chỉ giúp xem inventory live; nó không phải post-selector của generator.

Kiểm tra quan hệ sở hữu bằng UID của set thay vì chỉ dựa label có cùng tên:

```bash
SET_UID=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get applicationset capdemo -o jsonpath='{.metadata.uid}')
test -n "$SET_UID" || exit 1

kubectl --context "$KUBE_CONTEXT" -n argocd get applications -o json \
  | jq --arg uid "$SET_UID" '
      [.items[] |
       select(any(.metadata.ownerReferences[]?;
         .kind == "ApplicationSet" and .uid == $uid and .controller == true)) |
       {name: .metadata.name, uid: .metadata.uid,
        source: .spec.source.path, destination: .spec.destination}]
    '
```

Cần có đúng bốn đối tượng dự kiến, owner reference trỏ set hiện tại và không có deletionTimestamp ngoài kế hoạch. Nếu có Application cùng label nhưng không thuộc set, làm rõ nguồn quản lý; không gắn lại ownerReferences để ép nó vào lab.

Vì Application con chưa bật auto-sync, bốn Application có thể OutOfSync trong khi ConfigMap chưa tồn tại. Điều đó không phải lỗi selector. Trái lại, chỉ nhìn thấy set trong cluster cũng chưa chứng minh bốn Application đã được sinh đúng.

### 6.8. Sync workload đã được xác nhận

Xem từng Application và diff trước khi sync; diff chỉ nên tạo đúng ConfigMap tương ứng trong namespace dự kiến. Sau khi kiểm tra:

```bash
argocd app sync capdemo-catalog-dev --argocd-context "$ARGO_CONTEXT"
argocd app sync capdemo-catalog-qa --argocd-context "$ARGO_CONTEXT"
argocd app sync capdemo-checkout-dev --argocd-context "$ARGO_CONTEXT"
argocd app sync capdemo-checkout-qa --argocd-context "$ARGO_CONTEXT"

argocd app wait capdemo-catalog-dev --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait capdemo-catalog-qa --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait capdemo-checkout-dev --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait capdemo-checkout-qa --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
```

Kiểm tra workload:

```bash
kubectl --context "$KUBE_CONTEXT" -n capdemo-dev get configmaps \
  -l training.example.com/lab=generator-selector
kubectl --context "$KUBE_CONTEXT" -n capdemo-qa get configmaps \
  -l training.example.com/lab=generator-selector
```

Mỗi namespace có hai ConfigMap đúng tên. Ghi revision sync và kết quả operation của từng Application nếu dùng lab để thu bằng chứng. Application count đúng không thay thế việc kiểm tra các tài nguyên thực tế.

## 7. Thử thay selector chỉ trên preview

Các thử nghiệm bên dưới dùng bản manifest riêng ở vùng tạm ngoài source path workload. Không apply vào set đang giữ bốn Application, vì thay tập có thể tạo/xóa đối tượng. Giữ bản lab chính và gate bốn tên làm mốc.

### 7.1. Bỏ child selector của ứng dụng

Ba app kết hợp ba environment tạo chín cặp; parent selector giữ dev/qa nên đầu ra là sáu Application. Hai tên reports mới khiến gate bốn tên thất bại.

Đây là kết quả đúng của gate. Không tạo thư mục reports và mở rộng ngân sách chỉ để thử nghiệm vượt qua; mục tiêu là chứng minh một thay đổi vị trí lọc có ảnh hưởng đến số Application.

### 7.2. Bỏ parent selector môi trường

Child app selector vẫn giữ hai app, Matrix kết hợp với ba environment nên có sáu Application, gồm hai tên prod. Gate dừng vì ngoài allowlist. Project không cho destination prod sẽ làm triển khai bị từ chối nếu các Application đó được sinh, nhưng đó không phải cách kiểm soát số lượng mong muốn.

### 7.3. Chuyển lọc môi trường xuống child

Có thể đặt selector environment In dev,qa cùng cấp list môi trường thứ hai. Khi cả hai child đã thu hẹp, Matrix chỉ nhận hai app và hai environment, tạo bốn cặp. Có thể giữ parent selector làm điều kiện cuối hoặc bỏ nó sau khi review semantics tương đương cho dữ liệu này.

So sánh output đầy đủ của hai bản: ngoài số lượng và tên, spec cũng phải tương đương. Với dữ liệu độc lập, cách này giảm ứng viên trung gian từ sáu xuống bốn. Đừng khái quát thành cam kết giảm một tỷ lệ cố định CPU hoặc API request; từng generator và nguồn dữ liệu có chi phí riêng.

### 7.4. Dùng điều kiện phủ định khi thiếu key

Trên bản preview, bỏ rollout khỏi reports và thay child selector bằng rollout NotIn disabled. Reports có thể đi vào tập, làm kết quả tăng lên sáu sau parent filter. Đổi lại thành rollout=enabled sẽ loại nó.

Bài tập chỉ ra tại sao một quy ước bật tường minh dễ kiểm soát dữ liệu mới hơn việc mặc định cho phép mọi phần tử không nằm trong denylist. Cả hai cách đều có thể hợp lệ khi đã thiết kế semantics và kiểm tra schema, nhưng không được xem là tương đương.

### 7.5. Thay một tên nhưng giữ nguyên tổng số

Trong bản preview, thay appKey checkout thành payments, giữ rollout enabled. Tập vẫn có bốn Application nhưng hai tên checkout biến mất và hai tên payments xuất hiện. Gate tên chính xác sẽ dừng, dù phép kiểm tra chỉ đếm length vẫn đạt.

Một thay đổi tương tự ở môi trường thật có thể là chuyển cluster key, đổi namespace hoặc normalize làm trùng tên. Luôn xem delta tập và spec, không chỉ biểu đồ tổng số.

## 8. So sánh added, removed và thay đổi spec

Lưu snapshot inventory đã duyệt thành danh sách identity; với lab mọi Application cùng namespace argocd. Ở môi trường nhiều namespace, danh sách phải gồm namespace/name thay vì chỉ tên.

Ví dụ kiểm tra hai file JSON chứa mảng tên, được tạo từ cùng một quy trình chuẩn hóa:

```bash
jq -n --slurpfile old before-names.json --slurpfile new after-names.json '
  {added: ($new[0] - $old[0]),
   removed: ($old[0] - $new[0]),
   before: ($old[0] | length),
   after: ($new[0] | length)}
'
```

Đây là phép so sánh minh họa, chưa phải pipeline triển khai hoàn chỉnh. Cần kiểm tra schema hai input là mảng chuỗi không trùng, bước lấy dữ liệu không lỗi và snapshot live gắn với đúng UID set/installation. Nếu mảng tên đã thiếu dữ liệu từ đầu, phép trừ vẫn có thể cho kết quả gây hiểu nhầm.

Với phần giao nhau của tập, so sánh project, source, revision, destination, sync policy và metadata có tác động quản trị. Không có added/removed vẫn có thể là chuyển cả fleet sang cluster khác do template thay server.

Trong PR, ghi số lượng đầu vào và kết quả theo từng nguồn: bao nhiêu repository, bao nhiêu branch, bao nhiêu cluster, bao nhiêu tổ hợp bị loại. Với dữ liệu động, lưu thời điểm snapshot và giới hạn hiệu lực của preview. Một lần review không khóa vĩnh viễn cluster labels hoặc topic SCM có thể đổi sau đó.

## 9. Vận hành quy mô lớn bằng nhiều lớp kiểm soát

### 9.1. Giới hạn khám phá trước khi nhân

Tập đầu vào càng rõ thì phép tính càng dễ dự đoán. Chọn đúng repository/path, group/organization, branch được phép và cluster labels theo phạm vi quản trị. Nếu chỉ muốn năm cluster cho một nhóm app, đừng đưa toàn bộ cluster vào Matrix rồi mong selector cuối sẽ giải quyết cả chi phí khám phá.

Một thiết kế có quan hệ rõ ràng có thể để generator sau dùng tham số từ generator trước để chọn đúng đích, thay vì kết hợp mọi app với mọi cluster. Cần kiểm tra thứ tự và key truyền giữa các child theo tài liệu Matrix, rồi preview số kết quả theo từng app.

### 9.2. Tách phạm vi khi chính sách khác nhau

Một ApplicationSet chung cho dev và prod có thể làm việc review, credential và vòng đời khó theo dõi. Nếu ranh giới trách nhiệm khác nhau, cân nhắc chia set theo môi trường, nhóm hoặc vùng đích với ngân sách riêng.

Chia set không có nghĩa tự động cô lập workload. Các set vẫn có thể sinh cùng tên Application hoặc khác tên nhưng cùng tài nguyên đích. Duy trì inventory identity Application và identity workload toàn phạm vi quản trị.

### 9.3. Đừng nhầm giới hạn tốc độ với giới hạn số lượng

Tăng/giảm concurrency, poll interval hoặc phân đợt sync thay đổi tốc độ xử lý. Chúng không làm một tập mong muốn 1.000 Application biến thành 100 Application.

Tắt auto-sync workload vẫn cho phép ApplicationSet tạo hoặc cập nhật nhiều Application. Chính sách create-only/create-update của set kiểm soát loại thay đổi, không biểu diễn ngân sách n phần tử. Một điều kiện đếm trong CI cũng chỉ có hiệu lực khi luồng triển khai bắt buộc đi qua nó.

### 9.4. Quan sát cả số lượng và tốc độ thay đổi

Theo dõi số Application theo set, môi trường và cluster; cảnh báo tăng/giảm bất thường, lỗi generator, thời gian reconcile kéo dài và backlog theo hệ thống quan sát của bạn. Kèm số added/removed để phát hiện churn khi tổng số không đổi.

Khi ngưỡng bị vượt, đầu tiên xem thay đổi generator/template hoặc dữ liệu nguồn gần nhất. Không mặc định giải quyết bằng tăng tài nguyên controller trước khi xác nhận 1.000 Application đó là chủ đích.

## 10. Thu hẹp selector có tác động vòng đời

Một selector mới loại hai Application khỏi tập không chỉ làm màn hình ít dòng hơn. Tùy policy hiệu lực, controller có thể yêu cầu xóa các Application không còn được sinh.

`applicationsSync: create-update` có thể giữ Application cũ khi tập thu hẹp, nhưng tham số policy cấp controller có thể được ưu tiên. Những Application giữ lại cần có owner và kế hoạch tiếp tục quản lý; không xuất hiện trong tập preview mới không có nghĩa chúng đã biến mất khỏi cluster. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Owner reference liên kết Application với ApplicationSet. Deletion finalizer của Application có thể khiến workload bị xóa khi Application bị xóa. `preserveResourcesOnDeletion` tác động việc thêm finalizer, không giữ mọi Application và không khôi phục dữ liệu đã mất. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Trước thay đổi thu hẹp tập, cần quyết định rõ từng đối tượng removed: nghỉ hưu và xóa tài nguyên, bàn giao sang nguồn khác, hay giữ tạm có thời hạn. Nếu preview rỗng ngoài kế hoạch, dừng để tìm dữ liệu thiếu/sai selector; không merge như một thao tác dọn toàn bộ fleet.

Không dùng việc chỉnh ownerReferences, tracking annotation hoặc gỡ finalizer để vượt lỗi do đổi selector. Những hành động đó không làm nguồn Git, trách nhiệm vận hành và controller mới tự thống nhất với nhau.

## 11. Chẩn đoán khi số lượng khác dự kiến

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| Kết quả bằng không | Key/giá trị selector có tồn tại ở đúng tầng không; generator có lỗi không |
| Đầu ra nhiều hơn dự kiến | Selector có đặt đúng cấp; NotIn có giữ phần tử thiếu key; dữ liệu đầu vào có tăng không |
| Nested selector cho kết quả khác sau nâng cấp | Phiên bản controller và thay đổi hành vi từ Argo CD 3.0 |
| Tổng số đúng nhưng app sai | So sánh tên, destination và spec, không chỉ length |
| Đổi label Application mà đầu ra không đổi | Post-selector nhìn tham số generator, không nhìn label live đó |
| Project từ chối nhiều app | Bộ lọc đã cho đầu ra ngoài phạm vi; project là lớp triển khai riêng |
| Set giữ Application không còn trong preview | Policy hiệu lực có cấm delete; xem inventory và kế hoạch xử lý phần còn lại |
| Nhiều Application nhưng workload tranh nhau | Kiểm tra group/kind/namespace/name tại destination |

Lấy conditions set để phân biệt lỗi generation với tập kết quả hợp lệ:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset capdemo -o json \
  | jq '{generation: .metadata.generation, conditions: .status.conditions}'
```

Đối chiếu manifest live với cấu hình trong Git, version controller/CRD và output preview từ cùng server. Nếu tập rỗng do preview thất bại, sửa lỗi đó trước; không tự thay selector thành rỗng để làm lỗi biến mất.

## 12. Dọn lab theo danh sách đã xác nhận

Nếu set được một Application quản trị triển khai, gỡ nó khỏi nguồn hoặc phối hợp ngừng tái tạo trước. Sau đó, giữ Application con tạm bằng orphan khi xóa set:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd delete applicationset capdemo --cascade=orphan
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=capdemo -o yaml
```

Chờ orphan hoàn tất và kiểm tra ownerReferences/finalizers. Khi mục tiêu là xóa cả bốn ConfigMap lab, yêu cầu cascade từng Application đã xác nhận:

```bash
argocd app delete capdemo-catalog-dev --cascade=true --argocd-context "$ARGO_CONTEXT"
argocd app delete capdemo-catalog-qa --cascade=true --argocd-context "$ARGO_CONTEXT"
argocd app delete capdemo-checkout-dev --cascade=true --argocd-context "$ARGO_CONTEXT"
argocd app delete capdemo-checkout-qa --cascade=true --argocd-context "$ARGO_CONTEXT"
```

`--cascade=true` chủ động yêu cầu xóa tài nguyên của Application, kể cả khi set ban đầu cấu hình bảo toàn workload. CLI có thể thêm deletion finalizer để thực hiện yêu cầu. Không dùng tùy chọn đó nếu muốn giữ workload. [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Xác nhận hai ConfigMap không còn ở capdemo-dev và hai ConfigMap không còn ở capdemo-qa. Chỉ xóa project/namespace lab sau khi kiểm tra không còn phụ thuộc khác. Nếu deletion kẹt, xem lỗi controller và finalizer trước khi quyết định; không xóa namespace để bỏ qua việc hiểu tài nguyên còn lại.

## 13. Tự kiểm tra hiểu biết

**1. Muốn lọc theo environment của generator có cần Application live đã có label đó không?**

Không. Post-selector dùng tham số generator. Metadata label của Application là khai báo riêng trong template.

**2. Hai matchExpressions trong cùng selector là AND hay OR?**

AND. In với nhiều values cho phép nhiều giá trị của cùng một key, nhưng các yêu cầu khác vẫn phải cùng đạt.

**3. NotIn disabled có chắc chỉ giữ phần tử rollout enabled không?**

Không. Phần tử thiếu rollout cũng có thể đạt điều kiện phủ định. Dùng allowlist tường minh hoặc kết hợp Exists theo đúng quy ước dữ liệu.

**4. Selector cuối Matrix chỉ giữ bốn kết quả có chứng minh controller chưa tạo ứng viên trung gian lớn không?**

Không. Cần xem dữ liệu và bộ lọc ở từng tầng; lọc sau kết hợp không tự bỏ chi phí trước đó.

**5. Hai bản preview đều có 40 Application có chắc không có thay đổi vòng đời không?**

Không. So sánh added/removed và spec; tổng bằng nhau vẫn có thể thay toàn bộ tập.

**6. Tắt auto-sync workload có chặn ApplicationSet sinh quá nhiều Application không?**

Không. Việc tạo/cập nhật Application và việc sync workload là hai tầng khác nhau.

**7. Vì sao sửa selector có thể ảnh hưởng xóa tài nguyên?**

Selector thay tập mong muốn. Application rời tập có thể bị xóa theo policy, và finalizer của Application có thể kéo theo vòng đời workload.

Kiểm soát số Application bắt đầu từ mô hình dữ liệu và phép đếm rõ ràng. Selector giúp chọn đúng phần tử; preview, ngân sách đầu ra, so sánh tập và phạm vi project giúp chứng minh thay đổi đó vẫn nằm trong mục tiêu vận hành đã duyệt.