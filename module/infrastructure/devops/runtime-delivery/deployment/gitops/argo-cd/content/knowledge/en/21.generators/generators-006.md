# Ghi đè có khóa đối chiếu bằng Merge generator

Merge generator phù hợp khi đã có một tập Application nền và chỉ một số ứng dụng cần tham số khác mặc định. Thay vì nhân bản toàn bộ cấu hình, bạn giữ bộ tham số gốc rồi bổ sung những lớp override được đối chiếu bằng khóa rõ ràng.

Điểm quyết định là **generator đầu tiên tạo tập gốc**, còn các generator sau chỉ ghi đè những bộ khớp `mergeKeys`. Một override không khớp không tự tạo ứng dụng mới; một khóa không đủ phân biệt các bộ dữ liệu có thể làm quá trình sinh lỗi hoặc cho kết quả ngoài ý định.

Bài thuộc chương **Generators** của module **DEVOPS_ARGO_CD**, tập trung vào khóa đối chiếu, thứ tự ưu tiên, điều kiện duy nhất của dữ liệu và cách kiểm chứng kết quả Merge trong luồng GitOps.

## 1. Merge hoạt động trên bộ tham số

Có thể mô tả quy trình:

```text
Tập gốc B
→ đối chiếu override lớp 1 theo mergeKeys
→ đối chiếu override lớp 2 theo cùng mergeKeys
→ bộ tham số cuối
→ ApplicationSet template
→ Application
```

Merge xử lý dữ liệu trước khi Application được render. Nó không trực tiếp patch Deployment live và không tự là cơ chế Helm values hoặc Kustomize overlay.

```mermaid
flowchart LR
    B[Generator 1: tập gốc] --> M[Đối chiếu theo mergeKeys]
    O[Generator 2: override theo nhóm] --> M
    X[Generator 3: ngoại lệ cụ thể] --> M
    M --> P[Bộ tham số cuối]
    P --> T[Template]
    T --> A[Application]
```

### Ba quy tắc chính

1. Generator đầu quyết định những bộ tham số nào thuộc tập gốc.
2. Những bộ override sau chỉ áp dụng khi giá trị khóa đối chiếu khớp bộ gốc.
3. Khi nhiều lớp cùng ghi một field, lớp nằm sau có ưu tiên cao hơn lớp trước.

Đây là hành vi được mô tả trong [Merge Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

### Bộ gốc không có override vẫn được giữ

Nếu base chứa dev và stage nhưng chỉ dev có override, stage vẫn dùng giá trị nền. Merge không yêu cầu mọi bộ gốc phải có một hàng khớp ở mọi lớp sau.

Nếu override chứa thêm billing/dev nhưng base không có bộ đó, nó không tự thêm billing vào kết quả. Muốn thêm ứng dụng, cần thay tập gốc hoặc chọn cấu trúc sinh phù hợp.

## 2. Chọn mergeKeys để nhận diện đúng một bộ

Giả sử mỗi Application được xác định bởi ứng dụng và môi trường:

```yaml
mergeKeys:
  - application
  - environment
```

Một hàng override phải khớp **cả hai** giá trị. Đây là khóa ghép, không phải hai lựa chọn thay thế nhau.

Ví dụ:

| application | environment | Có khớp catalog/dev không? |
|---|---|---|
| catalog | dev | Có |
| catalog | stage | Không |
| billing | dev | Không |

### Khóa cần đủ phân biệt dữ liệu trong từng generator

Nếu base có catalog/dev và billing/dev, chỉ dùng environment sẽ làm hai bộ base cùng có khóa dev. Merge yêu cầu mỗi bộ tham số trong một generator duy nhất theo khóa đã chọn; nó không dùng trường hợp này như cách broadcast một override cho mọi app dev.

Nếu cần override nhiều app, nguồn override phải sinh các bộ phù hợp với khóa đủ cụ thể hoặc cấu trúc dữ liệu phải được thiết kế lại.

### Một số lựa chọn khóa

| Đơn vị bộ tham số | Khóa có thể phù hợp |
|---|---|
| Một app cho mỗi môi trường | application + environment |
| Một app cho mỗi cluster | application + cluster identity được quản lý |
| Một ứng dụng cho mỗi cluster/namespace | application + server + namespace khi các giá trị ấy là danh tính đã chốt |
| Một đăng ký có ID ổn định | registrationId nếu ID được cấp và duy nhất |

Đây là lựa chọn thiết kế, không phải những field tự động được Merge tạo. Khóa phải thực sự có trong dữ liệu của các generator cần đối chiếu.

### Giá trị khóa phải nhất quán về kiểu và cách biểu diễn

Dùng chuỗi rõ ràng cho ID/key trong hợp đồng. Tránh một lớp ghi số còn lớp khác ghi chuỗi tương tự; tránh URL, tên hoặc môi trường khác cách viết rồi kỳ vọng đối chiếu tự chuẩn hóa.

Không tự thêm fallback cho khóa bị thiếu để nhiều bộ không rõ danh tính cùng rơi vào một giá trị mặc định.

## 3. Ví dụ dữ liệu nền và hai lớp override

Tập nền:

```yaml
- application: catalog
  environment: dev
  namespace: merge-lab-dev
  featureMode: "off"
  banner: "base"
- application: catalog
  environment: stage
  namespace: merge-lab-stage
  featureMode: "off"
  banner: "base"
```

Lớp override theo môi trường:

```yaml
- application: catalog
  environment: dev
  featureMode: "on"
  banner: "team-default"
- application: catalog
  environment: stage
  featureMode: "off"
  banner: "stage-ready"
```

Lớp ngoại lệ cuối chỉ sửa dev:

```yaml
- application: catalog
  environment: dev
  banner: "dev-exception"
```

Khóa ở cả ba lớp là application + environment. Namespace chỉ cần có ở base vì ví dụ không cho override thay nơi triển khai.

### Lần theo từng lớp

| Bộ | Sau base | Sau lớp môi trường | Sau ngoại lệ |
|---|---|---|---|
| catalog/dev featureMode | off | on | on |
| catalog/dev banner | base | team-default | dev-exception |
| catalog/stage featureMode | off | off | off |
| catalog/stage banner | base | stage-ready | stage-ready |

Field không có trong một override không tự bị xóa khỏi bộ nền. Lớp ngoại lệ không nêu featureMode nên dev tiếp tục nhận giá trị on từ lớp môi trường.

### Số lượng kết quả vẫn là hai bộ

Hai bộ base được giữ, các override chỉ sửa dữ liệu tương ứng. Không cộng số element của ba generator để dự đoán có năm Application.

Không dùng thứ tự hàng output như thứ tự rollout. Đối chiếu theo khóa và tên app; thứ tự hiển thị tập kết quả không phải một hợp đồng điều phối triển khai.

## 4. ApplicationSet đầy đủ với ba List generator con

Ví dụ dùng List để nhìn rõ từng lớp mà chưa cần cluster discovery hoặc repository dữ liệu riêng:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: merge-parameters-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - merge:
        mergeKeys:
          - application
          - environment
        generators:
          - list:
              elements:
                - application: catalog
                  environment: dev
                  namespace: merge-lab-dev
                  featureMode: "off"
                  banner: "base"
                - application: catalog
                  environment: stage
                  namespace: merge-lab-stage
                  featureMode: "off"
                  banner: "base"
          - list:
              elements:
                - application: catalog
                  environment: dev
                  featureMode: "on"
                  banner: "team-default"
                - application: catalog
                  environment: stage
                  featureMode: "off"
                  banner: "stage-ready"
          - list:
              elements:
                - application: catalog
                  environment: dev
                  banner: "dev-exception"
  template:
    metadata:
      name: 'merge-{{.application}}-{{.environment}}'
      labels:
        lesson: merge-generator
        environment: '{{.environment}}'
    spec:
      project: merge-generator-lab
      source:
        repoURL: https://git.example.com/training/merge-generator-labs.git
        targetRevision: main
        path: charts/config-demo
        helm:
          parameters:
            - name: featureMode
              value: '{{.featureMode}}'
              forceString: true
            - name: banner
              value: '{{.banner}}'
              forceString: true
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Thay URL bằng repository thật, chuẩn bị project/namespace và chart theo lab bên dưới. Ví dụ không bật automated sync để tách việc sinh Application khỏi việc sync workload.

### Dữ liệu được merge rồi mới đi vào template

Template chỉ thấy bộ cuối của mỗi khóa. Nó không tự biết banner đến từ base, lớp môi trường hay ngoại lệ; người vận hành cần truy được nguồn từng field qua cấu trúc các lớp.

Hai Application dự kiến:

| Tên | Namespace workload | featureMode | banner |
|---|---|---|---|
| merge-catalog-dev | merge-lab-dev | on | dev-exception |
| merge-catalog-stage | merge-lab-stage | off | stage-ready |

Project, repository và cluster được giữ cố định. Override trong ví dụ không mở khả năng chọn project/source/đích tùy ý.

### Các giá trị on/off là chuỗi có chủ đích

Quote chúng trong YAML để tránh suy kiểu ngoài ý định. Helm parameters cũng được đặt forceString để chart nhận các giá trị như chuỗi.

Không dùng chuỗi rỗng, null hoặc boolean sai kiểu làm cơ chế xóa field ngầm. Khi hợp đồng cần kiểu khác, kiểm tra kiểu đầu vào và kết quả ghép cụ thể theo phiên bản.

## 5. Thứ tự generator là thứ tự ưu tiên cấu hình

Trong cấu hình đầy đủ:

```text
Generator 1: mặc định
Generator 2: chính sách môi trường
Generator 3: ngoại lệ cụ thể
```

Nếu hoán đổi generator 2 và 3, dữ liệu môi trường đứng cuối có thể ghi lại banner dev thành team-default. Thứ tự này là một phần của cấu hình nghiệp vụ cần review.

### Phân biệt thứ tự lớp và thứ tự element

Thứ tự các lớp quyết định precedence. Trong từng generator, các element cần duy nhất theo mergeKeys; không dùng hai hàng cùng khóa trong một List để diễn đạt hàng sau ghi đè hàng trước.

Muốn hai mức override cho cùng khóa, đặt chúng vào hai generator con theo thứ tự đã chốt, như ví dụ.

### Đừng tạo chuỗi ngoại lệ khó truy vết

Nếu một field bị ghi ở quá nhiều lớp, reviewer khó xác định giá trị cuối và lý do. Đặt tên/ghi chú owner của các lớp trong nguồn quản trị và giữ ngoại lệ có phạm vi rõ.

Có thể quy định mỗi lớp chỉ được đổi một tập field, chẳng hạn lớp feature không được sửa namespace. Merge không tự thực thi quy tắc nghiệp vụ ấy chỉ vì lớp mang tên override-feature.

### Ghép dữ liệu không thay quyền triển khai

Nếu override được phép thay source/destination/project trong một thiết kế khác, nó có thể tác động phạm vi quyền của Application. Quyền sửa nguồn override phải tương xứng với những field có thể ghi.

Không coi việc có khóa đối chiếu là một cơ chế authorization cho người sửa dữ liệu.

## 6. Override không khớp và khóa thiếu dễ tạo lỗi khó thấy

Giả sử lớp ngoại lệ có:

```yaml
- application: catalog
  environment: staging
  banner: "special"
```

Base đang dùng environment stage, nên bộ này không khớp catalog/stage. Nó không tự sửa stage và cũng không tạo Application staging.

### Không khớp có thể không làm cả quá trình báo lỗi

Một lỗi gõ khóa override có thể bị bỏ qua theo đúng quy tắc Merge. Tập app nền vẫn xuất hiện, khiến người vận hành tưởng ngoại lệ đã được áp dụng.

CI hoặc kiểm tra dữ liệu nên báo những khóa override không tồn tại trong tập base, nếu thiết kế không có lý do chấp nhận chúng. Preview phải kiểm tra giá trị field cuối, không chỉ số app.

### missingkey=error không tự xác thực mergeKeys

Tùy chọn Go template kiểm tra lookup khi render template. Merge đối chiếu khóa ở bước trước đó, nên không nên coi thiếu khóa đối chiếu chắc chắn sẽ bị tùy chọn này phát hiện.

Yêu cầu mọi bộ có đầy đủ mergeKeys tại kiểm tra schema/dữ liệu. Dữ liệu thiếu key có thể gây không khớp, trùng khóa hoặc kết quả ngoài ý định tùy tập và phiên bản.

### Đừng xóa bộ gốc để sửa override không khớp

Base xác định thành viên. Sửa key của override để khớp đúng mục tiêu đã được cấp, hoặc sửa hợp đồng theo quy trình nếu danh tính thật sự đổi.

Không làm một app rời base chỉ để loại thông báo kiểm tra về một ngoại lệ không còn hợp lệ.

## 7. Khóa trùng trong từng lớp là lỗi dữ liệu

Ví dụ base có hai hàng catalog/dev nhưng chỉ khác banner:

```yaml
- application: catalog
  environment: dev
  banner: "a"
- application: catalog
  environment: dev
  banner: "b"
```

Với hai mergeKeys đã chọn, chúng không duy nhất. Không có quy tắc chọn hàng đầu hoặc hàng cuối để cứu cấu trúc này.

Mã Merge kiểm tra tính duy nhất trong các tập của từng generator và báo lỗi khi hai bộ có cùng khóa. [Merge generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/merge.go).

### Trùng giữa các lớp là điều kiện để ghép

Catalog/dev xuất hiện trong base, lớp môi trường và lớp ngoại lệ là có chủ đích. Điều cần tránh là hai hàng catalog/dev trong cùng một lớp.

| Trường hợp | Ý nghĩa |
|---|---|
| Cùng khóa ở base và một lớp override | Đối chiếu để ghi đè |
| Cùng khóa ở hai lớp override khác nhau | Lớp sau có ưu tiên theo field |
| Hai bộ cùng khóa trong một generator | Vi phạm tính duy nhất |
| Khóa override không có trong base | Không thêm bộ mới vào kết quả |

### Hai app cùng môi trường cần khóa đủ chi tiết

Nếu base chứa catalog/dev và billing/dev, mergeKeys chỉ environment không đủ. Thêm application hoặc dùng registrationId ổn định được quản lý.

Không thêm một field ngẫu nhiên vào khóa chỉ để hết lỗi mà chưa bảo đảm mọi nguồn cùng phát sinh giá trị ấy. Khóa là danh tính đối chiếu, không phải một mẹo parse dữ liệu.

## 8. Go template và giới hạn khóa lồng nhau

Khi dùng `goTemplate: true`, tài liệu nêu giới hạn không hỗ trợ đối chiếu trên merge key lồng nhau, chẳng hạn:

```yaml
mergeKeys:
  - values.selector
```

nếu selector nằm bên trong object values của dữ liệu Go template.

### Dùng key phẳng dành riêng cho đối chiếu

Một cấu trúc dễ theo dõi:

```yaml
application: catalog
environment: dev
settings:
  featureMode: "on"
```

Khóa đối chiếu là application/environment ở mức đầu. Settings có thể là dữ liệu khác được sử dụng theo cơ chế hỗ trợ, nhưng không đưa nested path vào mergeKeys rồi suy rằng Merge sẽ tra nó như Go template.

Ví dụ bài giữ cả field cấu hình phẳng để người học không phải gỡ thêm vấn đề ghép object trong lúc học quy tắc đối chiếu.

### Không trộn biểu diễn key phẳng có dấu chấm với object lồng nhau

Key literal `values.selector` và object `values: {selector: ...}` không cùng cấu trúc. Việc một kiểu dữ liệu từ cấu hình cũ hoạt động không chứng minh cùng biểu thức sẽ hoạt động sau khi bật Go template.

Chuẩn hóa hợp đồng đầu vào hoặc thêm field đối chiếu mức đầu tại nguồn có thẩm quyền. Không tắt Go template hàng loạt chỉ để che một vấn đề kiểu/key chưa được hiểu.

### Giới hạn generator con và cấu trúc lồng

Mỗi phần tử của danh sách generator cần khai báo một loại generator. Không đặt list và git trong cùng một phần tử rồi mong controller tự ghép ý định.

Merge không xử lý template override trên generator con theo cách người viết có thể suy từ template cục bộ của generator cùng cấp ngoài. Các generator kết hợp cũng có giới hạn độ lồng, không hỗ trợ đệ quy tùy ý. Những giới hạn được liệt kê trong [Merge Generator — Restrictions](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/#restrictions).

## 9. Merge khác những cơ chế ghi đè khác ở đâu?

| Cơ chế | Đối tượng xử lý | Cách xác định tác động |
|---|---|---|
| Merge generator | Các bộ tham số | Khớp mergeKeys với tập base rồi override |
| Matrix generator | Các tập tham số con | Tạo tổ hợp theo quy tắc Matrix |
| Generator template override | Mẫu Application | Template có ưu tiên theo cấu trúc được hỗ trợ |
| templatePatch | Application đã render | Patch cấu trúc sau template |
| Helm values/parameters | Dữ liệu render chart | Quy tắc ưu tiên đầu vào Helm |
| Kustomize patches/overlays | Manifest workload | Biến đổi cấu hình theo Kustomize |

Matrix phục vụ nhu cầu kết hợp các chiều dữ liệu; Merge phục vụ nhu cầu giữ tập nền và điều chỉnh những bộ khớp. Không dùng Merge khi mục tiêu thực sự là sinh mọi cặp app/cluster mới. [Matrix Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/).

### Cùng chữ merge không có nghĩa cùng quy tắc

Không suy từ Merge generator rằng danh sách Helm values sẽ nối, YAML patch sẽ xóa field hay resource live sẽ được áp dụng theo một thứ tự cụ thể. Chúng nằm ở các tầng khác nhau.

Trong lab, Merge tạo featureMode/banner cuối; template ánh xạ hai chuỗi đó thành Helm parameters; chart mới render ConfigMap. Đây là ba bước cần được đối chiếu riêng.

### Quan sát Application trước khi đánh giá chart

Nếu banner trong Application Helm parameters đã sai, điều tra Merge/template. Nếu parameters đúng mà ConfigMap render sai, điều tra chart và các đầu vào Helm khác.

Không sửa một chart đúng để bù cho precedence đang sai ở generator mà chưa làm rõ nguyên nhân.

## 10. Lab: chart ConfigMap và phạm vi hẹp

Dùng instance Argo CD thực hành riêng có ApplicationSet controller, CRD/CLI tương thích. Chuẩn bị namespace `merge-lab-dev`, `merge-lab-stage` trước và repository lab thật.

Project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: merge-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/merge-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: merge-lab-dev
    - server: https://kubernetes.default.svc
      namespace: merge-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL thống nhất với ApplicationSet. Project chỉ cho các ConfigMap của lab ở namespace đã cấp; không tự mở thêm loại resource để một phép thử tùy ý qua được. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 10.1. Tạo chart trong Git

Cấu trúc:

```text
charts/config-demo/
  Chart.yaml
  values.yaml
  templates/
    configmap.yaml
```

Chart.yaml:

```yaml
apiVersion: v2
name: config-demo
version: 0.1.0
type: application
```

values.yaml:

```yaml
featureMode: "off"
banner: "chart-default"
```

Template ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
data:
  featureMode: {{ .Values.featureMode | quote }}
  banner: {{ .Values.banner | quote }}
```

Commit/push chart trước khi tạo app. Chart không đặt namespace cố định; Application cung cấp namespace đích cho resource namespaced trong ví dụ.

Helm được Argo CD dùng để render manifest theo nguồn và đầu vào đã cấu hình. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

### 10.2. Preview trước khi áp dụng

Lưu manifest đầy đủ phần 4 vào file lab, ví dụ `merge-parameters-lab.yaml`. Với phiên bản, kết nối và quyền hỗ trợ:

```bash
argocd appset generate merge-parameters-lab.yaml -o yaml
```

Lệnh tạo đầu ra Application đã render; không mặc định đó là bộ render offline độc lập với API hoặc credential. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Đọc số app, tên, destination và các Helm parameter theo bảng phần 4. Kiểm tra kết quả theo danh tính, không chỉ thứ tự output.

Preview không thay việc repo-server render chart, AppProject cho phép hoặc Kubernetes chấp nhận workload khi sync.

## 11. Lab: đối chiếu Application và trạng thái live

Đưa ApplicationSet vào cluster qua nguồn quản trị lab đã được cấp. Không tạo thủ công hai Application con để thay việc kiểm chứng Merge.

Đọc các đối tượng:

```bash
kubectl get applicationset merge-parameters-lab -n argocd -o yaml
kubectl get application merge-catalog-dev -n argocd -o yaml
kubectl get application merge-catalog-stage -n argocd -o yaml
```

Kiểm tra condition, spec cuối và ownerReferences. Hai app phải dùng đúng project/repo/chart path, namespace theo base và values sau các lớp override.

### Đồng bộ baseline có chủ đích

Với danh tính có quyền đúng phạm vi, xem nguồn/diff rồi thực hiện:

```bash
argocd app get merge-catalog-dev --refresh
argocd app sync merge-catalog-dev
argocd app wait merge-catalog-dev --sync --health --timeout 180
argocd app get merge-catalog-stage --refresh
argocd app sync merge-catalog-stage
argocd app wait merge-catalog-stage --sync --health --timeout 180
```

Đọc ConfigMap bằng quyền Kubernetes phù hợp:

```bash
kubectl get configmap merge-catalog-dev-settings -n merge-lab-dev -o yaml
kubectl get configmap merge-catalog-stage-settings -n merge-lab-stage -o yaml
```

Giá trị mong muốn:

```text
Dev: featureMode=on, banner=dev-exception
Stage: featureMode=off, banner=stage-ready
```

Tên ConfigMap dựa trên Helm release name mặc định là tên Application trong thiết kế này. Nếu bản lab được chỉnh releaseName hoặc template, đọc tên resource thực tế thay vì giữ lệnh cũ một cách máy móc.

### Bằng chứng cần nối được các tầng

Ghi khóa bộ tham số, giá trị cuối, Application spec và ConfigMap live tương ứng. Một Operation Succeeded không tự giải thích field nào đã thắng trong precedence.

Nếu wait hết thời gian, đọc condition/message cụ thể. Không suy timeout là lỗi khóa Merge khi chart hoặc quyền đích có thể là nguyên nhân khác.

## 12. Các phép thử giúp hiểu đúng ghi đè

### 12.1. Bỏ lớp ngoại lệ cuối

Trên bản preview, bỏ generator thứ ba nhưng giữ base và lớp môi trường. Dev banner dự kiến trở về team-default; stage không đổi.

Sau khi đã hiểu diff, có thể áp dụng trong lab và sync dev có chủ đích để đối chiếu. Tên app và namespace không được thay vì chỉ bỏ một lớp ghi banner.

Merge cần ít nhất hai generator con. Nếu chỉ còn một tập dữ liệu, dùng generator đơn phù hợp thay vì giữ một Merge không đủ điều kiện.

### 12.2. Thêm override không có trong base

Trên bản thử, thêm một hàng billing/dev ở lớp override với banner riêng, nhưng không thêm billing vào base. Kết quả không được tự xuất hiện Application billing.

Đây là phép thử chứng minh membership do base quyết định. Trong quy trình thật, override thừa nên được phát hiện để tránh một typo bị bỏ qua im lặng.

### 12.3. Thử trùng khóa trong một lớp

Tạo bản preview có hai hàng catalog/dev trong cùng List override. Kỳ vọng lỗi về bộ tham số không duy nhất theo mergeKeys, không phải tự chọn một banner.

Không đưa cấu hình lỗi vào baseline đã triển khai chỉ để quan sát controller thất bại. Lưu bản thử và lỗi đúng lớp; lỗi credential hoặc thiếu quyền Generate không chứng minh kiểm tra uniqueness đã chạy.

### 12.4. Thử đổi thứ tự hai lớp sau

Trên bản preview, đặt lớp môi trường sau lớp ngoại lệ. Dev banner dự kiến đổi vì lớp môi trường ghi cùng field muộn hơn.

Giữ base ở đầu trong phép thử này để không vô tình đổi cả tập thành viên. So sánh field cuối và giải thích đúng nguồn đã thắng.

### 12.5. Thử khóa quá ít

Tạo bản dữ liệu thử có catalog/dev và billing/dev, dùng mergeKeys chỉ environment. Kỳ vọng vi phạm uniqueness của base.

Đổi sang application + environment và đối chiếu lại để thấy khóa phải phù hợp đơn vị dữ liệu. Không coi một lỗi hết xuất hiện là đủ nếu namespace/resource cuối chưa được kiểm tra.

## 13. Đưa nguồn base/override ra Git hoặc cluster discovery

Sau khi hiểu ví dụ List, có thể thay một hoặc nhiều nguồn bằng Git/Cluster generator phù hợp. Quy tắc base, khóa và precedence vẫn là điểm cần giữ rõ.

Trước khi thay, ghi hợp đồng đầu ra của từng nguồn:

```text
Nguồn base tạo những bộ nào?
Các key đối chiếu có ở mức đầu và đúng kiểu không?
Mỗi nguồn có duy nhất theo khóa không?
Override nào không có mục tiêu trong base?
Nguồn nào được phép ghi những field nào?
Template cuối đọc field nào và yêu cầu field nào bắt buộc?
```

### Dynamic base làm membership thay đổi theo discovery

Nếu base lấy cluster theo selector, một cluster rời tập chọn có thể làm bộ tham số tương ứng rời kết quả. Override còn tồn tại không giữ được một thành viên đã biến mất khỏi base.

Ngược lại, thêm override không tự đăng ký cluster hoặc tạo credential. Nguồn discovery và quyền đích phải được quản trị riêng.

### Giữ top-level join key khi kết hợp dữ liệu lồng nhau

Nguồn Git có thể trả object lồng nhau trong Go template. Chuẩn bị field đối chiếu phẳng theo hợp đồng thay vì cố dùng một nested path không được hỗ trợ trong mergeKeys.

Đừng chỉ kiểm tra file parse được. Xem bộ tham số thực tế của nguồn trước khi ghép để tránh nhầm dạng key và kiểu dữ liệu.

### Khả năng quan sát phải chỉ ra nguồn field

Với nhiều nguồn, lưu đủ revision/selector/phạm vi đã dùng và lý do ngoại lệ. Một diff Application cuối cho biết thay đổi nhưng chưa đủ giải thích vì sao nguồn nào có thẩm quyền ghi field đó.

Giới hạn số lớp và các field mỗi lớp được đổi giúp reviewer và người trực vận hành truy vết dễ hơn.

## 14. Bỏ override và bỏ base có tác động khác nhau

Bỏ một hàng override thường làm bộ gốc tiếp tục tồn tại với giá trị từ lớp thấp hơn. Bỏ một hàng base có thể làm Application rời tập mong muốn.

| Thay đổi | Tác động cần xem |
|---|---|
| Bỏ ngoại lệ banner của dev | Dev trở về banner lớp môi trường |
| Bỏ override môi trường của stage | Stage trở về tham số base cho các field đó |
| Bỏ stage khỏi base | Stage có thể rời tập Application |
| Đổi key ứng dụng trong base | Có thể đổi thành viên và danh tính Application |
| Đổi namespace qua lớp được phép ghi | Thay đích/resource identity, cần đánh giá di chuyển |

### Lifecycle còn phụ thuộc chính sách controller

ApplicationSet có chính sách tạo/cập nhật/xóa Application; workload còn liên quan ownerReferences, finalizer và cách xóa thực tế. Manual sync hoặc prune false không tự là cam kết giữ mọi tài nguyên khi Application/ApplicationSet bị xóa. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Không dùng xóa base để tạm dừng đồng bộ. Nếu cần ngừng sync, dùng cơ chế phù hợp với nguồn quản lý và phiên bản.

### Thu hồi ngoại lệ và lab bằng nguồn có thẩm quyền

Sửa nguồn List/Git/template đang quản lý app thay vì chỉ patch Application con rồi chờ trạng thái giữ mãi. Kiểm tra desired state sau cập nhật và workload sau sync theo ý định.

Trước khi dọn lab, kiểm kê đúng Application/ConfigMap/namespace thuộc bài và hành vi giữ/xóa đã chọn. Không xóa một tập rộng chỉ vì nhiều bài thực hành dùng tên có prefix tương tự.

## 15. Điều tra lỗi theo quan hệ khóa và lớp ưu tiên

| Quan sát | Điều nên kiểm tra |
|---|---|
| Override không tác dụng, app vẫn tồn tại | Đủ mergeKeys, giá trị/kiểu chính xác, override có khớp base không? |
| Không có app mới từ một override | App có nằm trong tập base chưa? |
| Báo bộ tham số không duy nhất | Trùng khóa trong từng generator, khóa có quá ít field không? |
| Banner khác dự đoán | Thứ tự generator và mọi lớp ghi cùng field |
| Đổi mergeKeys làm mất tác dụng override | Hợp đồng khóa của tất cả nguồn và dữ liệu còn thiếu |
| Nested key không match với Go template | Chuyển join key về mức đầu theo hợp đồng |
| Field template của generator con không tác dụng | Giới hạn template override trong Merge |
| Kết quả Generate đúng nhưng ConfigMap sai | Ánh xạ Helm parameters, chart/values và trạng thái sync |
| App biến mất khi selector/base đổi | Tập membership mới và chính sách lifecycle |
| Preview báo quyền API thay vì lỗi dữ liệu | Kết nối/quyền/version của Generate trước khi kết luận Merge |

Một cách gỡ lỗi hiệu quả là chọn một khóa cụ thể, ghi bộ base và từng override của khóa ấy, tính giá trị cuối rồi đối chiếu Application thật. Không thay khóa, thứ tự lớp, project và chart cùng lúc để thử may rủi.

## 16. Kết quả cần đạt

Bạn cần dự đoán được tập thành viên từ base, xác định override nào khớp toàn bộ khóa và giải thích field nào thắng theo thứ tự lớp. Đồng thời phải phát hiện khóa thiếu/trùng, giới hạn nested key với Go template và phân biệt Merge dữ liệu với patch/render workload.

Một thiết kế Merge dễ vận hành có khóa ổn định, dữ liệu duy nhất trong từng lớp, quyền sở hữu nguồn rõ ràng và ít lớp ghi đè chồng nhau. Khi kết quả được kiểm tra từ bộ tham số tới Application và resource live, cơ chế ngoại lệ có thể được sử dụng có chủ đích trong GitOps.