# Đặt tên Application duy nhất và gắn nhãn quản trị

ApplicationSet có thể sinh hàng chục hoặc hàng nghìn Application từ cùng một template. Khi đó, tên phải vừa phân biệt được các đối tượng, vừa ổn định qua những thay đổi bình thường. Labels giúp tìm theo đội, môi trường hoặc miền triển khai mà không phải phân tích chuỗi tên bằng script.

Hai mục tiêu này khác nhau: **name định danh đối tượng**, còn **labels phân loại để truy vấn và vận hành**. Một label không làm hai Application trùng tên trở thành hai đối tượng khác nhau; một tên dài chứa đủ mọi thông tin cũng không thay thế được bộ labels có quy ước.

Bài này xây dựng quy ước đặt tên, xử lý normalize/collision, bố trí metadata đúng cấp của ApplicationSet và kiểm tra đầu ra trước khi apply.

## 1. Tên phải duy nhất trong phạm vi nào?

Application là một Kubernetes resource có namespace. Trong cùng Kubernetes cluster quản lý, hai Application cùng namespace và cùng name là cùng một danh tính API; khác AppProject không tạo ra namespace tên riêng.

| Tình huống | Có phân biệt được hai Application không? |
|---|---|
| Cùng namespace `argocd`, cùng name `checkout`, khác project | Không tạo được hai đối tượng độc lập theo cách đó |
| Cùng namespace, khác name | Có |
| Khác namespace, cùng name | Có về danh tính Kubernetes; Argo CD phải hỗ trợ/theo dõi các namespace đó |
| Khác instance trong hai cluster quản lý | Là các miền API khác nhau; vẫn cần quy ước khi quan sát tổng hợp |
| Khác ApplicationSet, cùng namespace/name đầu ra | Vẫn có collision, không được coi mỗi set là một namespace tên |

Kubernetes định danh đối tượng theo API group/resource, namespace và name; UID phân biệt các lần tồn tại khác nhau của đối tượng. [Kubernetes: Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Với Applications in any namespace, CLI/UI sử dụng tên có namespace và mô hình object RBAC cũng thay đổi tương ứng. Không chỉ nhìn phần name ngắn trong một báo cáo tổng hợp. [Argo CD: Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Tên Application khác tên workload

Application `checkout-prod-cluster-a` có thể triển khai Deployment tên `checkout` ở namespace `checkout-prod`. Không cần ép tên Application, namespace và mọi workload thành cùng một chuỗi.

Ngược lại, hai Application khác tên vẫn có thể cùng khai báo một ConfigMap cùng cluster/group/kind/namespace/name. Tên Application duy nhất không bảo đảm workload không bị quản lý chồng chéo. Cần kiểm tra cả danh tính đích của manifest.

## 2. Chọn các thành phần định danh ổn định

Một quy ước thường có các trục:

```text
<phạm-vi-quy-ước>-<app-key>-<environment-key>-<cluster-key>
```

Ví dụ:

```text
names-checkout-dev-lab-a
names-checkout-prod-lab-a
names-catalog-dev-lab-a
```

| Thành phần | Nên biểu diễn | Không nên thay đổi theo |
|---|---|---|
| Prefix/phạm vi | Catalog hoặc quy ước tên cần phân biệt với các set khác | Số thứ tự generator hiện tại |
| App key | Mã ứng dụng ổn định trong catalog | Tên hiển thị đội vừa đổi |
| Environment key | Môi trường logic như dev/prod | Commit mới của workload |
| Cluster key | Mã cluster/miền đích được quản trị ổn định | IP endpoint, URL hoặc tên marketing có thể đổi |

Không đưa image tag, commit SHA, thời điểm hiện tại hoặc số ngẫu nhiên vào name cho một Application có vòng đời dài. Những giá trị đó thuộc revision hoặc annotations nếu cần quan sát. Nếu name đổi mỗi commit, ApplicationSet có thể xem đầu ra cũ không còn mong muốn và đầu ra mới cần tạo; vòng đời xóa/tạo có thể ảnh hưởng workload.

### Tên phải có tính quyết định

Cùng một bộ đầu vào định danh phải tạo cùng một name. Không dựa vào thứ tự phần tử trong List, thứ tự thư mục Git hoặc thứ tự trả về từ API để đặt `app-1`, `app-2` nếu thứ tự không phải một định danh được cam kết.

Ví dụ, thêm một phần tử ở đầu danh sách không nên làm mọi Application còn lại đổi tên. Một key rõ trong dữ liệu generator giúp giữ điều kiện này tốt hơn index.

### Ghép chuỗi cũng có thể mơ hồ

Nếu mọi thành phần đều được phép chứa dấu gạch ngang tùy ý, hai bộ tham số khác nhau vẫn có thể ghép thành cùng chuỗi:

```text
(appKey=foo-bar, envKey=dev)
(appKey=foo, envKey=bar-dev)
```

Cùng một separator không tự chứng minh hàm đặt tên là một-một. Dùng catalog keys có quy ước rõ, một application ID độc lập khi cần, và luôn kiểm tra uniqueness của toàn bộ đầu ra.

## 3. Hợp lệ về cú pháp chưa đủ duy nhất

Tên Application phải đáp ứng quy tắc Kubernetes/API tương ứng. Dùng tên ngắn theo dạng lowercase chữ/số/gạch ngang là một quy ước dễ vận hành, rồi kiểm tra schema/version thực tế. Không áp giới hạn 63 ký tự của label value cho mọi resource name như thể chúng cùng một quy tắc.

ApplicationSet Go Template có hàm `normalize` hỗ trợ chuẩn hóa tên theo giới hạn DNS subdomain được tài liệu mô tả, gồm giới hạn 253 ký tự và các ký tự phù hợp. [Argo CD: Go Template functions](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/#available-template-functions).

Ví dụ:

```yaml
name: '{{ printf "%s-%s-%s" .appKey .envKey .clusterKey | normalize }}'
```

Đây là phép chuẩn hóa, không phải phép cấp một ID duy nhất toàn hệ thống.

### Collision sau normalize

Ví dụ nguồn có hai chuỗi:

```text
payment_api
payment-api
```

Nếu ký tự không hỗ trợ được thay thành dấu gạch ngang, chúng có thể tạo cùng giá trị tên đã chuẩn hóa. Tương tự, chuyển chữ hoa về chữ thường có thể làm hai tên chỉ khác hoa/thường nhập lại thành một.

Git generator có `path.basename` và `path.basenameNormalized`. Basename chỉ là thành phần cuối đường dẫn, nên:

```text
teams/alpha/checkout
teams/beta/checkout
```

đều có basename `checkout`. Chỉ dùng basename làm name sẽ bỏ mất chiều phân biệt của thư mục cha. [Argo CD: Git Generator parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### Collision sau truncate

Hai tên có cùng tiền tố rất dài nhưng khác hậu tố có thể mất phần phân biệt khi bị cắt. Cắt cả chuỗi cuối cùng để đạt độ dài mong muốn mà không tính đến identity là một cách dễ tạo collision.

Nếu phải rút gọn:

1. Xác định chuỗi identity ổn định trước khi normalize/cắt.
2. Dùng phần đọc được có giới hạn cùng một định danh phụ ổn định khi phù hợp.
3. Không cắt bỏ phần định danh phụ ở bước sau.
4. Kiểm tra collision trên toàn tập đầu ra và inventory hiện có.

Một hash ngắn giúp giảm xác suất trùng, nhưng không phải chứng minh toán học rằng không bao giờ có collision. Nó cũng không sửa được việc chọn sai đầu vào, chẳng hạn đưa commit SHA vào identity khiến tên đổi theo mỗi bản phát hành.

### Ví dụ nâng cao: hậu tố từ identity

Với phiên bản hỗ trợ các hàm Sprig liên quan, có thể minh họa:

```yaml
name: '{{ $id := printf "%s|%s|%s" .appKey .envKey .clusterKey }}{{ $prefix := printf "%s-%s" .appKey .envKey | normalize | trunc 40 | trimAll "-." }}{{ printf "%s-%s" $prefix ($id | sha256sum | trunc 10) }}'
```

Các biến ở đây nằm trong cùng một string field; không dùng chúng như biến dùng chung sang field template khác. Cần kiểm tra prefix không rỗng, giới hạn đầu vào, hàm hỗ trợ đúng phiên bản và uniqueness đầu ra. Với catalog keys ngắn hợp lệ, cách ghép đơn giản thường dễ đọc hơn một biểu thức hash phức tạp.

Không dùng `generateName` ngẫu nhiên làm cách tránh thiết kế tên cho ApplicationSet có đối tượng con ổn định. Generator/template cần biết rõ mỗi đối tượng mong muốn để đối soát được vòng đời.

## 4. Labels quản trị nên có schema nhỏ và rõ

Labels phục vụ truy vấn theo các chiều hữu ích, không phải nơi nhét mọi dữ liệu nguồn. Kubernetes giới hạn giá trị label tối đa 63 ký tự và có quy tắc ký tự/key; dữ liệu dài hoặc không cần dùng selector thường phù hợp với annotations hơn. [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Ví dụ schema:

| Key minh họa | Giá trị | Mục đích |
|---|---|---|
| `governance.example.com/team` | `payments` | Tìm chủ quản vận hành |
| `governance.example.com/environment` | `prod` | Phân nhóm môi trường |
| `governance.example.com/cluster-key` | `lab-a` | Tìm theo miền đích |
| `governance.example.com/app-key` | `checkout` | Liên kết catalog ứng dụng |
| `governance.example.com/managed-by` | `applicationset` | Phân loại nguồn quản lý |
| `governance.example.com/set-key` | `name-governance-lab` | Tập quản lý logic phục vụ truy vấn |

`example.com` là domain ví dụ; dùng prefix do tổ chức quản lý trong hệ thống thật. Tránh tự ghi keys thuộc namespace mà một controller hoặc nền tảng khác đang sở hữu nếu chưa có thỏa thuận.

### Dữ liệu phù hợp annotations

```yaml
annotations:
  governance.example.com/source-repository: https://git.example.com/platform/gitops-training.git
  governance.example.com/runbook: https://docs.example.com/runbooks/checkout
  governance.example.com/description: "Application lab used to inspect generated names and management labels"
```

Không đưa token, password, private key hoặc dữ liệu nhạy cảm vào labels/annotations. Metadata có thể xuất hiện ở UI, events, inventory hoặc log hỗ trợ.

Một bộ schema tốt nêu rõ ai được sửa giá trị, những giá trị hợp lệ và cách xử lý đổi đội/môi trường. Không để một nhóm ghi `production`, nhóm khác ghi `prod`, rồi dựa vào cùng selector mà không có chuẩn hóa dữ liệu.

## 5. Gắn metadata đúng cấp trong ApplicationSet

```yaml
metadata:
  name: name-governance-lab
  labels:
    governance.example.com/object-type: application-set
spec:
  template:
    metadata:
      labels:
        governance.example.com/managed-by: applicationset
```

Hai vị trí khác nhau:

| Vị trí | Đối tượng được gắn metadata |
|---|---|
| `ApplicationSet.metadata` | Chính ApplicationSet |
| `ApplicationSet.spec.template.metadata` | Các Application được sinh |
| Labels trong manifest source của Application | Tài nguyên workload được manifest đó tạo |

Labels trên ApplicationSet không tự được sao chép toàn bộ xuống Applications. Labels trên Application không tự trở thành labels của mọi Deployment/Pod/ConfigMap. Nếu cần label workload, cấu hình ở manifest, chart hoặc Kustomize theo mục đích của workload.

Không dùng `spec.template.spec.source.helm.values` để gắn label Application khi đó chỉ là đầu vào chart của workload. Cần biết metadata đang muốn áp lên tầng nào.

### Labels không thay tracking và owner references

Application được sinh thường có owner reference về ApplicationSet. Quan hệ vòng đời đó khác label `set-key` phục vụ truy vấn. Tài nguyên workload có tracking metadata riêng để Argo CD liên hệ với Application. [Argo CD: ApplicationSet Application Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/), [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Không tự sửa `argocd.argoproj.io/tracking-id` hoặc key instance tracking làm nhãn quản trị. Một label ghi `team=payments` cũng không tự cấp quyền sync hay đọc dữ liệu; RBAC/AppProject cần thực thi quyền riêng.

Nếu tooling dùng label để chọn batch sync/delete hoặc Progressive Syncs, label trở thành đầu vào vận hành có tác động thật. Thay một label khi đó cần xem selector nào đang dùng nó, không coi mọi đổi metadata đều vô hại.

## 6. Preview phải kiểm tra cả tập sinh và đối tượng đã tồn tại

Một ApplicationSet có đầu ra tên duy nhất trong chính nó vẫn có thể collision với:

- ApplicationSet khác trong cùng namespace quản lý.
- Application standalone do người khác tạo.
- Đối tượng cũ còn lại sau thay đổi policy hoặc bàn giao.

Trước apply, kiểm tra:

```text
1. Số lượng đầu ra đúng kỳ vọng.
2. Mỗi namespace/name chỉ có một đầu ra.
3. Tên và labels hợp lệ, không thiếu trường định danh.
4. Tên ổn định khi thứ tự generator đổi.
5. Inventory hiện có không có đối tượng cùng identity thuộc nguồn khác.
6. Danh tính workload đích cũng không chồng chéo ngoài ý định.
```

`goTemplateOptions: ["missingkey=error"]` giúp báo tham số thiếu, nhưng không kiểm tra rằng hai bộ tham số khác nhau không cùng tạo một name. Nó cũng không chứng minh appKey/envKey/clusterKey đã tuân thủ catalog.

Preview bằng `argocd appset generate` hoặc cơ chế dry-run được hỗ trợ đúng phiên bản. Đây là thao tác đánh giá template, không phải tạo workload; vẫn có thể cần quyền API và truy cập generator theo môi trường. [Argo CD CLI: appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create --dry-run](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Không dùng `--upsert` hoặc sửa owner references để vượt qua collision chưa hiểu. Cùng name ngoài ý định là một vấn đề identity/ownership cần điều tra, không phải một lỗi cú pháp nên bỏ qua.

## 7. Thực hành ba Application có tên và labels ổn định

Lab dùng List generator để thấy đầu ra rõ ràng. Ba namespace đã tồn tại: `names-checkout-dev`, `names-checkout-prod`, `names-catalog-dev`. Tên `prod` chỉ là nhãn trong lab; không dùng namespace production thật.

ApplicationSet và các Application nằm ở namespace quản lý `argocd`. Controller có policy cho phép create/update. Không có auto-sync, Progressive Syncs hoặc nguồn khác thay metadata trong bài. Nguồn workload chỉ chứa một ConfigMap không bí mật.

### 7.1. Source workload

Trong repo lab, path `lab/appset-names` chứa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: names-demo
  labels:
    training.example.com/lab: application-names
data:
  purpose: "Inspect Application names and labels independently from workload metadata"
```

Không ghi namespace; mỗi Application sử dụng destination riêng. Labels workload này khác bộ labels quản trị Application để quan sát rõ không có sự kế thừa metadata tự động.

### 7.2. Project lab

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: names-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: names-checkout-dev
    - server: https://kubernetes.default.svc
      namespace: names-checkout-prod
    - server: https://kubernetes.default.svc
      namespace: names-catalog-dev
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

Thay URL theo repo được phép dùng và commit/push source trước. Lab dùng cluster chứa Argo CD làm destination; nếu dùng remote cluster, thay endpoint đăng ký và context đích nhất quán. `lab-a` trong dữ liệu dưới là key catalog do lab định nghĩa, không phải lệnh tự đăng ký cluster.

### 7.3. ApplicationSet

Lưu `bootstrap/appset-names.yaml` ngoài path workload:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: name-governance-lab
  namespace: argocd
  labels:
    training.example.com/lab: application-names
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - appKey: checkout
            envKey: dev
            clusterKey: lab-a
            targetNamespace: names-checkout-dev
            teamKey: payments
          - appKey: checkout
            envKey: prod
            clusterKey: lab-a
            targetNamespace: names-checkout-prod
            teamKey: payments
          - appKey: catalog
            envKey: dev
            clusterKey: lab-a
            targetNamespace: names-catalog-dev
            teamKey: commerce
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'names-{{ .appKey }}-{{ .envKey }}-{{ .clusterKey }}'
      labels:
        governance.example.com/team: '{{ .teamKey }}'
        governance.example.com/environment: '{{ .envKey }}'
        governance.example.com/cluster-key: '{{ .clusterKey }}'
        governance.example.com/app-key: '{{ .appKey }}'
        governance.example.com/managed-by: applicationset
        governance.example.com/set-key: name-governance-lab
      annotations:
        governance.example.com/source-repository: https://git.example.com/platform/gitops-training.git
        governance.example.com/description: "Generated Application for the naming lab"
    spec:
      project: names-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: lab/appset-names
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .targetNamespace }}'
      syncPolicy: {}
```

Các key đầu vào ngắn, hợp lệ và được chọn không mơ hồ trong tập lab, nên không cần normalize để che dữ liệu không hợp lệ. Nếu dùng dữ liệu catalog rộng hơn, kiểm tra schema và uniqueness trước.

Danh sách mong đợi:

| Namespace Application | Name | Team | Environment |
|---|---|---|---|
| `argocd` | `names-checkout-dev-lab-a` | payments | dev |
| `argocd` | `names-checkout-prod-lab-a` | payments | prod |
| `argocd` | `names-catalog-dev-lab-a` | commerce | dev |

### 7.4. Preview trước khi tạo

Các lệnh dùng Bash, trong working copy lab:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd

argocd version --argocd-context "$ARGO_CONTEXT"
argocd appset generate bootstrap/appset-names.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Đọc name, labels, source, project và destination của cả ba đầu ra. Kiểm tra metadata template không chứa credential hoặc giá trị quá dài.

Có thể kiểm tra danh sách identity từ dry-run JSON với CLI hỗ trợ. Dừng nếu lệnh preview thất bại, không dùng file rỗng làm bằng chứng không có collision:

```bash
if ! argocd appset create bootstrap/appset-names.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > names-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not apply the ApplicationSet'
  exit 1
fi

jq '.status.resources | map([(.namespace // "argocd"), .name] | join("/")) as $ids |
    {total: ($ids | length), duplicates: ($ids | group_by(.) | map(select(length > 1) | .[0]))}' \
  names-preview.json
```

Theo output dry-run được tài liệu minh họa, đọc `status.resources` để xem danh sách tên. Kỳ vọng total bằng 3 và duplicates rỗng. Kiểm tra cấu trúc đầu ra đúng CLI/server đang dùng nếu khác phiên bản; không sửa jq để bỏ qua một lỗi schema/preview chưa hiểu.

Phép này chỉ xét đầu ra của set đang preview. Đọc inventory hiện có ở namespace quản lý:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications -o custom-columns=NAME:.metadata.name,PROJECT:.spec.project
```

Nếu đã có một tên trong bảng, đọc owner references và nguồn quản lý của nó trước khi tiếp tục. Không lấy label giống tên set làm bằng chứng có thể chiếm quyền quản lý đối tượng đó.

### 7.5. Tạo set và quan sát labels

Sau khi project lab được người có quyền tạo, namespaces và source đã sẵn sàng, apply đúng ApplicationSet:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-names.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l governance.example.com/set-key=name-governance-lab \
  -L governance.example.com/team,governance.example.com/environment,governance.example.com/cluster-key
```

Kỳ vọng đúng ba Applications theo bảng, có labels tương ứng và owner reference về set. Đọc một đối tượng đầy đủ:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application names-checkout-dev-lab-a -o yaml
```

Tạo được Application không tự tạo ConfigMap vì template chưa bật auto-sync. Nếu chưa có output, đọc conditions/events set và policy controller; không sửa labels ở con để bù template chưa chạy.

### 7.6. Truy vấn theo nhiều chiều

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l 'governance.example.com/team=payments,governance.example.com/environment=prod'
```

Kỳ vọng chỉ checkout-prod của payments trong lab. Dấu phẩy giữa các điều kiện selector này là AND. Muốn chọn một trong nhiều giá trị, dùng set selector phù hợp:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l 'governance.example.com/team in (payments,commerce),governance.example.com/environment=dev'
```

Kỳ vọng hai Applications dev. Labels cho phép truy vấn mà không phải tách tên theo số dấu gạch ngang.

Chỉ dùng các truy vấn đọc trong bài. Trước một công cụ sync/delete theo selector, phải xem lại tập được chọn và quyền thao tác; một label bị sửa sai có thể đổi phạm vi batch action.

### 7.7. Đổi chủ quản, giữ identity

Trong phần tử checkout dev, đổi `teamKey: payments` thành `teamKey: commerce`. Không đổi appKey/envKey/clusterKey, targetNamespace hoặc công thức name. Preview để xác nhận danh sách tên không đổi, rồi apply nguồn đã xem xét.

Đọc lại Application và UID trước/sau. Kỳ vọng name và UID Application giữ nguyên, label team đổi sang commerce theo policy update của controller. Workload chưa có hoặc không bị đổi vì bước này chỉ thay metadata quản trị Application.

Bài này minh họa vì sao không nên đưa tên đội dễ đổi vào identity nếu đó chỉ là thuộc tính quản trị. Nếu một label đang được dùng bởi strategy/selector vận hành, cần đánh giá tác động của việc đổi team như một thay đổi hành vi liên quan, không chỉ thay dòng chữ.

### 7.8. Labels Application không tự xuống workload

Xem diff và sync riêng checkout dev:

```bash
argocd app diff names-checkout-dev-lab-a \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync names-checkout-dev-lab-a \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n names-checkout-dev \
  get configmap names-demo -o yaml
```

Kỳ vọng ConfigMap có label lab từ manifest và tracking metadata phù hợp bản cài. Nó không tự nhận toàn bộ `governance.example.com/*` của Application. Nếu thấy metadata thêm từ admission/controller khác, đọc nguồn tạo thay vì coi đó là tính kế thừa mặc định.

`app diff` có thể trả exit code báo có khác biệt; đọc nội dung để phân biệt với lỗi render. Không cần prune/force/replace trong lab này.

### 7.9. Ca collision chỉ preview

Tạo một bản sao file ApplicationSet trong thư mục lab cục bộ và cố ý bỏ envKey khỏi công thức name. Hai phần tử checkout dev/prod sẽ cùng sinh một name theo công thức đó.

Chỉ chạy generate/dry-run, **không apply bản sai**. Preview có thể bị server từ chối ngay vì đầu ra trùng hoặc cho thông tin để phát hiện collision tùy cơ chế/phiên bản. Trong mọi trường hợp, ca đạt là pipeline không cho bản có collision đi đến apply, không phải “Kubernetes cuối cùng sẽ báo lỗi hộ”.

Tương tự, thử trên bản preview hai app keys `payment_api` và `payment-api` khi công thức có normalize. So sánh tên cuối thay vì chỉ so dữ liệu đầu vào. Dọn các file preview sai sau bài để tránh dùng nhầm.

### 7.10. Kiểm tra ổn định khi đổi thứ tự

Trên bản preview đúng, đổi thứ tự ba phần tử mà không sửa giá trị. Tập namespace/name và labels tương ứng phải giữ nguyên. So sánh như một tập, không coi thứ tự các hàng output là identity.

Nếu tên đổi theo vị trí, quy tắc đang phụ thuộc index hoặc dữ liệu được sinh chưa ổn định. Sửa thiết kế trước khi apply vào một tập Application đã quản lý workload.

## 8. Đổi tên Application là thay đổi vòng đời

Kubernetes không cung cấp rename tại chỗ bằng cách sửa `metadata.name` của cùng đối tượng. Với ApplicationSet, đổi công thức tên có thể tạo danh tính mới và khiến danh tính cũ không còn trong desired set.

Hệ quả phụ thuộc policy quản lý Applications, owner references/finalizers và trạng thái workload:

- Application mới có thể cùng khai báo tài nguyên mà Application cũ còn quản lý.
- Application cũ có thể bị xóa và cascade dọn workload.
- Policy giữ Application cũ có thể để lại hai nguồn quản lý nếu không xử lý bàn giao.
- Tracking và lịch sử sync/quan sát gắn với Application cũ cần được xem xét.

Không đổi toàn bộ công thức tên trên production chỉ để tên đẹp hơn mà chưa có inventory/bàn giao. Một kế hoạch có thể dùng preview danh sách old/new, dừng nguồn ghi đúng phạm vi, giữ workload theo ý định rồi nhận quản lý có kiểm tra. Không sửa owner reference hoặc tracking annotation bằng tay để tuyên bố rename đã xong.

`preserveResourcesOnDeletion` trong lab không có nghĩa mọi đường xóa đều giữ workload hoặc hai Application cùng quản lý sẽ an toàn. Phải đọc cấu hình live và chọn trình tự phù hợp mục tiêu. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Dọn lab tường minh

Nếu giữ để học tiếp, ghi rõ trạng thái labels sau bước đổi đội. Nếu dọn, xác nhận set chỉ sinh ba Applications và mỗi app chỉ quản lý ConfigMap lab.

Có thể giữ các Applications khi kết thúc set, rồi dọn từng app đã kiểm tra:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  delete applicationset name-governance-lab --cascade=orphan
```

Đọc lại owner references và xác nhận set không còn tự tạo lại con. Sau đó xóa có cascade từng tên cụ thể:

```bash
argocd app delete names-checkout-dev-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete names-checkout-prod-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete names-catalog-dev-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc prompt/phạm vi, kiểm tra ConfigMap ở các namespace đã mất nếu từng được sync. Không dùng selector rộng để dọn cho nhanh và không xóa namespace do quy trình khác chuẩn bị. Cập nhật nguồn bootstrap để lab không được tạo lại ngoài ý muốn.

## 10. Checklist thiết kế và chẩn đoán

| Hiện tượng | Kiểm tra |
|---|---|
| Hai đầu vào khác nhau sinh cùng tên | Thành phần identity, normalize, truncation, delimiter và hash đầu vào |
| Tên đổi mỗi commit | Có đưa revision/time/random/index vào identity không? |
| Hai project có Application trùng tên | Có cùng namespace quản lý không? Project không tạo miền name riêng |
| Label không xuất hiện trên Application con | Đặt ở top-level metadata hay template.metadata? |
| Label có trên Application nhưng không có Pod | Workload manifest/chart có định nghĩa label đó không? |
| Team label đổi rồi quay lại | Template/generator hoặc nguồn quản lý khác đang giữ desired value |
| Tên hợp lệ nhưng tạo bị collision | Inventory Application standalone/set khác trong namespace |
| App names khác nhưng workload shared warning | Tài nguyên đích có cùng cluster/group/kind/namespace/name không? |
| Chuỗi label bị API từ chối | Độ dài 63, ký tự/key và dữ liệu phù hợp annotations hơn không? |
| Batch action chọn nhầm app | Label schema, nguồn sửa metadata và selector hiện tại |

Bản kiểm tra trước thay đổi nên ghi:

```text
Namespace và cluster quản lý Application:
Các trục identity và nguồn catalog keys:
Công thức name, giới hạn độ dài và phiên bản quy ước:
Tập tên preview và collision trong inventory:
Schema labels/annotations, nguồn quản lý từng field:
Selectors/automation đang sử dụng labels:
Ảnh hưởng rename hoặc thay ownership nếu có:
Ca kiểm tra ổn định khi reorder và đổi thuộc tính không định danh:
```

## 11. Tự kiểm tra hiểu biết

**1. Hai Application khác project nhưng cùng namespace/name có độc lập không?**

Không. Project không tạo miền tên Kubernetes riêng cho Application.

**2. normalize có bảo đảm duy nhất không?**

Không. Nó có thể làm các đầu vào khác nhau thành cùng chuỗi; truncation cũng có thể bỏ phần phân biệt.

**3. Đội phụ trách đổi tên, có bắt buộc rename Application không?**

Không nếu đội chỉ là thuộc tính quản trị. Có thể đổi label theo policy và giữ identity ổn định, đồng thời kiểm tra selector liên quan.

**4. Gắn label team lên ApplicationSet có tự gắn xuống workload không?**

Không. Metadata của set, template Application và manifest workload là ba tầng riêng.

**5. Một hash ngắn có bỏ được bước kiểm tra collision không?**

Không. Còn xác suất trùng, đầu vào identity sai và đối tượng đã tồn tại từ nguồn khác.

**6. Vì sao rename phải xem finalizer và policy xóa?**

Vì đổi tên đầu ra có thể trở thành tạo Application mới và xóa Application cũ, kéo theo vòng đời workload.

Tên duy nhất giúp controller quản lý đúng đối tượng; tên ổn định giữ vòng đời không đổi ngoài ý định; labels có schema giúp người vận hành truy vấn theo trách nhiệm và môi trường. Cần kiểm tra cả ba trên đầu ra template và inventory thực tế trước khi mở rộng ApplicationSet.