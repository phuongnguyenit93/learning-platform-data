# Cấu trúc generators, template và templatePatch

ApplicationSet mô tả cách tạo một tập Application thay vì yêu cầu viết riêng từng Application. Để đọc hoặc sửa manifest ApplicationSet chính xác, cần phân biệt nơi sinh dữ liệu, nơi định nghĩa Application chung và nơi bổ sung cấu trúc có điều kiện.

Ba phần chính là **generators**, **template** và **templatePatch**. Chúng phối hợp để tạo Application CR; sau đó Argo CD mới dùng các Application này để render Helm/Kustomize và đối soát tài nguyên với cluster.

Bài thuộc chương **ApplicationSet** của module **DEVOPS_ARGO_CD**, tập trung vào cấu trúc manifest, kiểu dữ liệu, thứ tự render và cách kiểm tra kết quả trước khi đưa một thay đổi ra nhiều ứng dụng.

## 1. Mô hình xử lý: dữ liệu → Application → workload

Có thể hình dung hai tầng tạo cấu hình:

```mermaid
flowchart LR
    A[List, Git, Cluster hoặc nguồn khác] --> B[Generator tạo các bộ tham số]
    B --> C[Template hiệu lực]
    C --> D[Render chuỗi trong template]
    D --> E[Render và áp dụng templatePatch]
    E --> F[Application CR]
    F --> G[Argo CD render Helm/Kustomize]
    G --> H[Đối soát workload với Kubernetes]
```

Trong tầng đầu, một bộ tham số ví dụ là:

```yaml
environment: dev
namespace: appset-lab-dev
revision: main
```

Template sử dụng chúng để tạo tên Application, source path hoặc destination namespace.

Ở tầng sau, Application đã cụ thể hóa chỉ Argo CD tới repository/chart/path và nơi triển khai. Helm/Kustomize không tự đọc `spec.generators` để biết có bao nhiêu Application cần sinh.

### Vai trò của từng phần

| Phần | Câu hỏi chính | Kết quả |
|---|---|---|
| spec.generators | Lấy những bộ dữ liệu nào để tạo app? | Một hoặc nhiều bộ tham số |
| spec.template | Một Application chuẩn cần có những field gì? | Mẫu metadata và spec của Application |
| Template của generator | Nhánh generator này cần ghi đè field nào? | Template hiệu lực cho nhánh đó |
| spec.templatePatch | Cần bổ sung/đổi cấu trúc nào theo tham số? | Patch lên Application đã render |

ApplicationSet controller quản lý Application. Application controller quản lý việc đối soát workload của Application. Một kết quả render thành công chưa chứng minh workload đã triển khai thành công.

## 2. Khung manifest cơ bản

Ví dụ tối giản dùng List generator:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: environment-configs
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            revision: main
          - environment: stage
            namespace: appset-lab-stage
            revision: main
  template:
    metadata:
      name: 'environment-config-{{.environment}}'
      labels:
        environment: '{{.environment}}'
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: '{{.revision}}'
        path: 'configs/{{.environment}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Thay URL bằng repository thực tế; chuẩn bị project và namespace phù hợp trước khi sử dụng. Ví dụ chưa bật automated sync.

Hai element tạo hai Application dự kiến:

| Tên | Source path | Namespace workload |
|---|---|---|
| environment-config-dev | configs/dev | appset-lab-dev |
| environment-config-stage | configs/stage | appset-lab-stage |

Không tạo một Application chứa cả hai destination. Mỗi bộ tham số được dùng để tạo một Application cụ thể.

### Đọc đúng các cấp metadata

`metadata.name` ngoài cùng là tên ApplicationSet. `spec.template.metadata.name` là mẫu tên Application con.

Label ở metadata của ApplicationSet không tự có nghĩa mọi Application con sẽ nhận cùng label; đặt metadata cần sinh trong template. Tương tự, `template.spec` chứa cấu hình của Application, không phải một spec khác của ApplicationSet.

Trong mô hình thông thường của bài, ApplicationSet và Application được sinh nằm ở `argocd`; destination namespace là namespace workload. Đây là hai vai trò namespace khác nhau.

## 3. generators là danh sách nguồn tạo tham số

`spec.generators` là một danh sách. Mỗi phần tử mô tả một loại generator theo schema được hỗ trợ, chẳng hạn:

```yaml
spec:
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
```

List thích hợp khi muốn nhìn rõ dữ liệu trong một manifest nhỏ. Git generator lấy dữ liệu từ thư mục hoặc file. Cluster generator sử dụng thông tin cluster đã được đăng ký. Các loại khác phục vụ những nguồn discovery tương ứng. [ApplicationSet Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

### Nhiều generator cùng cấp không tự tạo tích Descartes

Ví dụ có hai List generator cùng cấp, một sinh hai bộ, một sinh ba bộ: không nên đọc thành sáu tổ hợp. Các nhánh cùng cấp tạo các nhóm kết quả riêng rồi đóng góp vào tập Application.

Nếu cần kết hợp hai chiều dữ liệu, dùng loại generator kết hợp phù hợp. Matrix tạo tổ hợp các bộ tham số từ hai generator con; Merge ghép/ghi đè dữ liệu theo khóa ghép của nó. Chúng có quy tắc và giới hạn riêng, không thay thế nhau chỉ bằng đổi tên key. [Matrix Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

### Tên tham số không phải tên field có sẵn ở mọi generator

Trong List ở phần trước, `environment` và `namespace` tồn tại vì được khai báo trong element. Chúng không tự xuất hiện từ tên namespace cài Argo CD.

Git directory generator có tham số path riêng; khi bật Go template, thường dùng dạng `.path.path`, `.path.basename`. Cluster generator có tập tham số khác. Đọc schema đầu ra của generator đang dùng thay vì sao chép một biểu thức từ loại khác.

Giữ tên đầu vào, kiểu dữ liệu và nơi sử dụng thành một hợp đồng nhỏ để dễ review.

## 4. template là cấu trúc Application dùng chung

Template chứa các field cần sinh ở Application:

```yaml
template:
  metadata:
    name: 'catalog-{{.environment}}'
    labels:
      owner-team: platform-lab
  spec:
    project: appset-structure-lab
    source:
      repoURL: https://git.example.com/training/appset-labs.git
      targetRevision: '{{.revision}}'
      path: 'configs/{{.environment}}'
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
```

Giá trị cố định như project hoặc repository giúp các app chia sẻ một chuẩn. Biểu thức template làm những chỗ được chọn thay đổi theo bộ tham số.

Không bọc thêm `kind: Application` hoặc một `spec` dư bên trong `template.spec`. Template đã đại diện cho phần metadata/spec cần tạo của Application.

### Tách field ổn định và field biến thiên

Ví dụ thiết kế:

```text
Ổn định: project, repository, cluster server, owner-team
Biến thiên: environment, namespace được cấp, revision, values file
```

Đây là lựa chọn thiết kế cho nhóm app, không phải giới hạn cứng của mọi ApplicationSet. Nếu cho project/repo/destination biến thiên, phải quản lý nguồn tham số theo quyền tương ứng.

Không dùng template như cách vượt AppProject hoặc RBAC. Application cuối cùng vẫn cần phù hợp chính sách và quyền của bản cài.

### Tên hợp lệ vẫn phải duy nhất

Có thể chuẩn hóa tên bằng hàm hỗ trợ như `normalize`, nhưng chuẩn hóa không bảo đảm tính duy nhất. Hai đầu vào khác nhau có thể trở thành cùng một tên sau khi thay ký tự hoặc cắt độ dài.

Tính tên dự kiến trên toàn bộ tập đầu vào và kiểm tra trùng. Đổi công thức tên cũng có thể khiến controller nhìn một tập danh tính Application khác với trước.

## 5. Go template và kiểu dữ liệu

Bài sử dụng rõ:

```yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
```

Với Go template, tham chiếu tham số có dấu chấm:

```yaml
name: 'catalog-{{.environment}}'
```

Không trộn với biểu thức fasttemplate cũ như `{{environment}}` rồi kỳ vọng hai engine hiểu giống nhau.

Go template trong `template` được xử lý theo từng field chuỗi; không phải một lần chạy template trên toàn bộ YAML. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Một chuỗi output không biến thành boolean field

Ví dụ không đúng cho mục đích tạo boolean:

```yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: '{{.autoSync}}'
```

`enabled` là field boolean trong cấu trúc Application. Đặt một biểu thức chuỗi ở đó không phải cơ chế templating boolean được hỗ trợ. Bỏ dấu nháy cũng không giải quyết việc YAML chứa biểu thức chưa render ở một field có kiểu boolean.

Có thể đặt boolean cố định trực tiếp trong template. Khi cần boolean biến thiên theo dữ liệu, sử dụng `templatePatch` đúng cách.

### Không mở range ở field này rồi đóng ở field khác

Các chuỗi được render độc lập. Cấu trúc sau không thể tạo số phần tử động:

```yaml
parameters:
  - name: '{{range .parameters}}'
  - name: '{{.name}}'
  - name: '{{end}}'
```

Nếu cần sinh toàn bộ danh sách, render cấu trúc đó trong một block patch hoặc chuẩn hóa dữ liệu theo cách thích hợp.

### Thiếu key cần được xử lý có chủ đích

`missingkey=error` giúp phát hiện thiếu field bắt buộc. Với field tùy chọn, dùng cách lấy giá trị có fallback thay vì tra key không tồn tại trước rồi mới pipe vào `default`.

Ví dụ lấy suffix tùy chọn:

```yaml
name: 'catalog-{{.environment}}{{dig "suffix" "" .}}'
```

Không dùng fallback để che thiếu project, destination hoặc field bắt buộc quan trọng. Chốt trước field nào được bỏ và giá trị mặc định của nó.

## 6. Template của generator ghi đè phần dùng chung

Một số generator hỗ trợ template cục bộ. Với List, nó nằm trong `list.template`, cùng cấp với `list.elements`:

```yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            revision: main
        template:
          metadata: {}
          spec:
            source:
              path: 'configs/special/{{.environment}}'
  template:
    metadata:
      name: 'environment-config-{{.environment}}'
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: '{{.revision}}'
        path: 'configs/default/{{.environment}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Đây là phần spec minh họa để đặt vào ApplicationSet phù hợp. Với bộ dev, source path hiệu lực là `configs/special/dev`; repo, revision, project và destination được lấy từ cấu hình chung như trong ví dụ.

Template của generator có ưu tiên với field có giá trị tương ứng; field chỉ có ở một bên vẫn được dùng. Vị trí và quan hệ này được mô tả trong [ApplicationSet Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

### Template override không đồng nghĩa mọi kiểu patch giống nhau

Đừng dùng generator template để suy rằng chuỗi rỗng, null hay mọi danh sách sẽ xóa/ghép field theo cùng quy tắc của templatePatch. Nó là cơ chế chọn/ghép template riêng.

Nếu muốn một biến thể rõ ràng, đặt field cụ thể với giá trị cụ thể và xem Application cuối cùng. Tránh nhiều tầng override cùng sửa một field khi có thể diễn đạt đơn giản hơn.

### Generator con có giới hạn riêng

Matrix không xử lý template override trên các generator con theo cách template cục bộ ở generator cùng cấp phía ngoài. Không đặt `list.template` sâu trong Matrix rồi mặc định nó sẽ có hiệu lực.

Khi dùng generator kết hợp, kiểm tra giới hạn của loại đó và phiên bản thực tế. Tổ chức cấu trúc theo số lượng app và biến thể cần có, không dựa vào thứ tự YAML như thứ tự triển khai.

## 7. templatePatch bổ sung cấu trúc sau render

`spec.templatePatch` là một chuỗi chứa patch JSON hoặc YAML. Với YAML, thường viết block scalar `|`:

```yaml
spec:
  goTemplate: true
  templatePatch: |
    metadata:
      annotations:
        example.com/generated-by: application-set
```

Patch được render với bộ tham số rồi áp dụng lên Application đã render từ template hiệu lực. Tài liệu yêu cầu bật `goTemplate: true` cho tính năng này. [Templates — Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Nhờ toàn bộ patch là một khối chuỗi trước khi được diễn giải thành cấu trúc, có thể dùng `if`, `range` và tạo boolean/object/list hợp lệ trong kết quả.

### Dấu | thuộc manifest ngoài; cấu trúc bên trong thuộc patch

Hai lớp thụt lề cần phân biệt:

```yaml
templatePatch: |
  spec:
    syncPolicy:
      automated:
        enabled: true
```

`spec` trong block là spec của Application cần patch. `templatePatch` đứng cùng cấp với `template` và `generators` trong ApplicationSet spec, không nằm trong `template.spec`.

### Có thể render YAML đúng mà patch vẫn sai schema

Ví dụ patch tạo `enabled: "true"` là YAML có thể parse nhưng mang kiểu chuỗi. Application cần boolean. Tương tự, `valueFiles` cần danh sách chuỗi, không phải một chuỗi chứa dấu phẩy.

Xác minh kiểu dữ liệu của Application sau patch, không chỉ xác nhận file ApplicationSet parse được.

## 8. Ví dụ đầy đủ: list values và automated sync có điều kiện

Ví dụ tiếp theo tạo hai Application dùng Helm chart trong Git. Dev có automated sync, stage giữ manual theo giá trị nền.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: template-structure-demo
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            autoSync: true
            prune: false
            valueFiles:
              - values.common.yaml
              - values.dev.yaml
          - environment: stage
            namespace: appset-lab-stage
            autoSync: false
            prune: false
            valueFiles:
              - values.common.yaml
              - values.stage.yaml
  template:
    metadata:
      name: 'template-demo-{{.environment}}'
      labels:
        environment: '{{.environment}}'
        lesson: appset-structure
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: main
        path: charts/config-demo
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
      syncPolicy:
        automated:
          enabled: false
          prune: false
          selfHeal: false
  templatePatch: |
    spec:
      source:
        helm:
          valueFiles: {{ .valueFiles | toJson }}
    {{ if .autoSync }}
      syncPolicy:
        automated:
          enabled: true
          prune: {{ .prune }}
          selfHeal: true
    {{ end }}
```

Thay repoURL và chuẩn bị chart/project/namespace theo lab bên dưới. Bản cài cần có controller và CRD hỗ trợ các field của ví dụ.

### Vì sao dữ liệu boolean và list được giữ trong List?

Ví dụ dùng Go template với element có boolean thực và list thực. Mã xử lý List hiện hành giữ dữ liệu element cho nhánh Go template; nhánh fasttemplate cũ có cách xử lý chuỗi khác. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

Không suy từ ví dụ này rằng mọi phiên bản hoặc mọi nguồn generator đều trả cùng kiểu. Kiểm tra bộ dữ liệu thực tế khi chuyển từ List sang Git, Cluster hoặc nguồn khác.

### Dữ liệu boolean khác chuỗi chứa false

Điều kiện:

```gotemplate
{{ if .autoSync }}
```

hoạt động theo boolean thực trong ví dụ. Nếu đầu vào là chuỗi `"false"`, đó là một chuỗi không rỗng và có thể được coi là đúng trong điều kiện.

Với hợp đồng đầu vào toàn chuỗi, dùng phép so sánh rõ ràng:

```gotemplate
{{ if eq .autoSync "true" }}
```

Chọn một hợp đồng kiểu dữ liệu và xác thực nó; không trộn `false`, `"false"` và field thiếu như thể chúng đồng nghĩa.

## 9. Lần theo kết quả dev và stage

Với phần dev, patch sau render tương đương:

```yaml
spec:
  source:
    helm:
      valueFiles:
        - values.common.yaml
        - values.dev.yaml
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

Với stage, nhánh `if` không sinh syncPolicy. Giá trị `automated.enabled: false` trong template nền vẫn còn; phần valueFiles vẫn được patch.

| Field ở Application cuối | Dev | Stage |
|---|---|---|
| metadata.name | template-demo-dev | template-demo-stage |
| spec.project | appset-structure-lab | appset-structure-lab |
| spec.source.path | charts/config-demo | charts/config-demo |
| helm.valueFiles | common, dev | common, stage |
| destination.namespace | appset-lab-dev | appset-lab-stage |
| automated.enabled | true | false |
| automated.prune | false | false |
| automated.selfHeal | true | false |

Việc giữ giá trị nền `enabled: false` giúp nhánh stage có ý nghĩa rõ ràng khi đổi tham số. Nếu template nền đã bật auto-sync, một patch không chứa syncPolicy không tự tắt nó.

### Thứ tự xử lý quyết định field cuối cùng

Thứ tự cần đọc là:

```text
Template chung + template của generator
→ render template với một bộ tham số
→ render templatePatch với bộ tham số đó
→ áp dụng patch
→ Application cuối cùng
```

Thứ tự render rồi patch được thể hiện trong [ApplicationSet template processing](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/template/template.go).

Đây là lý do không thể sửa một template nền thiếu key bắt buộc bằng cách chỉ bổ sung field đó trong patch sau: lỗi có thể đã xảy ra ở bước render trước khi patch được áp dụng.

## 10. Patch là cấu trúc có quy tắc ghép, không phải nối văn bản

Mã xử lý hiện hành chuyển YAML sang JSON rồi áp dụng strategic merge patch lên Application. Sau đó giữ project từ Application trước patch. [Template patch implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/template/patch.go).

Không coi `templatePatch` là một danh sách thao tác JSON Patch có `op`, `path`, `value`. Một patch object phải khớp cấu trúc Application cần sửa.

### Danh sách không tự nối thêm vào danh sách nền

Với các field danh sách như `helm.valueFiles`, hãy xây dựng đầy đủ danh sách cuối muốn dùng. Không mặc định patch thêm một value file sẽ giữ nguyên và nối vào mọi phần tử của template nền.

Ví dụ muốn dùng common rồi dev thì patch xuất cả hai, như ví dụ đầy đủ. Thứ tự values file cũng có ý nghĩa khi Helm xử lý nguồn values.

### Tránh sinh field cha rỗng vì nhánh điều kiện

Một kiểu viết dễ lỗi:

```yaml
templatePatch: |
  spec:
  {{ if .autoSync }}
    syncPolicy:
      automated:
        enabled: true
  {{ end }}
```

Khi điều kiện sai, kết quả còn `spec:` không có nội dung. Tài liệu cảnh báo patch như vậy có thể xóa field đang có. Không xem field cha rỗng là một cách an toàn để nói “không đổi gì”.

Trong ví dụ đầy đủ, `spec.source.helm.valueFiles` luôn được sinh nên không để lại một spec rỗng. Với patch hoàn toàn có điều kiện, bảo đảm mỗi nhánh tạo patch object hợp lệ, chẳng hạn nhánh không đổi xuất `{}`, rồi preview cả hai nhánh trên bản cài tương ứng.

### spec.project không được đổi bằng templatePatch

Đặt project mong muốn trong template, kể cả template cục bộ phù hợp. Không dựa vào patch để chuyển project.

Điều này không thay việc quản trị quyền sửa template và nguồn tham số. Nếu project được templated từ đầu vào mà đội tự sửa, ranh giới quyền phải được đánh giá tại chính nguồn ấy.

## 11. Chuỗi trong patch cần được escape và xác thực

Một giá trị chèn trực tiếp vào YAML patch có thể chứa dấu nháy, dấu hai chấm hoặc xuống dòng. Khi đó nội dung không còn chỉ là một giá trị như người viết tưởng.

Ví dụ dữ liệu annotation:

```yaml
templatePatch: |
  metadata:
    annotations:
      example.com/description: {{ .description | toJson }}
```

`toJson` tạo biểu diễn chuỗi có escape phù hợp, thay vì chèn chuỗi thô vào cấu trúc YAML. Trong ví dụ valueFiles, `toJson` tạo JSON array cũng là cấu trúc YAML hợp lệ.

### Escape không thay policy đầu vào

Một path được quote đúng vẫn có thể trỏ tới nguồn ngoài ý định. Một destination hợp lệ về YAML vẫn có thể không được cấp cho đội. Dữ liệu được serialize đúng vẫn cần kiểm tra nội dung, kiểu, phạm vi và quyền sở hữu.

Chỉ cho những field thật sự cần biến thiên đi qua nguồn input. Giữ project, credential hoặc destination quan trọng cố định khi không có nhu cầu tự phục vụ các field đó.

### Không chạy lại dữ liệu thành template tùy ý

Một chuỗi do người dùng nhập nên được xem như dữ liệu. Đừng tự thêm cơ chế đánh giá lại chuỗi đó thành template nếu không có nhu cầu, quyền sở hữu và kiểm soát rõ ràng.

Khi templatePatch nhận nguồn không hoàn toàn tin cậy, review những field mà patch cuối có thể thay đổi. Không chỉ review những field đang được hiển thị trong biểu mẫu đầu vào.

## 12. Hai engine khi ApplicationSet được đóng gói bằng Helm

ApplicationSet và Helm đều dùng dấu `{{ ... }}`. Nếu ApplicationSet manifest nằm trong thư mục templates của Helm chart, Helm sẽ render lớp ngoài trước.

Biểu thức dành cho ApplicationSet có thể bị Helm đọc mất hoặc gây lỗi hàm chưa biết. Ví dụ `.environment` của generator chưa phải dữ liệu của Helm ở bước đóng gói.

Có thể giữ biểu thức cho lớp ApplicationSet bằng string literal của Helm:

```yaml
metadata:
  name: 'template-demo-{{`{{ .environment }}`}}'
```

Sau khi Helm render, đầu ra mong muốn còn:

```yaml
metadata:
  name: 'template-demo-{{ .environment }}'
```

Tài liệu hướng dẫn cách giữ biểu thức khi [deploying ApplicationSet resources as part of a Helm chart](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#deploying-applicationset-resources-as-part-of-a-helm-chart).

### Kiểm tra riêng đầu ra của mỗi tầng

Ở tầng Helm đóng gói: ApplicationSet YAML phải còn đúng biểu thức dành cho generator/templatePatch. Ở tầng ApplicationSet: Application cuối cùng phải có giá trị cụ thể. Ở tầng workload: chart/overlay của ứng dụng phải render đúng tài nguyên.

Không escape mọi dấu ngoặc một cách đồng loạt. Xác định mỗi biểu thức thuộc engine nào và ở bước nào nó phải được đánh giá.

## 13. Lab: quan sát cấu trúc sinh ra trước và sau patch

Dùng instance thực hành riêng có ApplicationSet controller, CLI/CRD phù hợp và quyền được cấp cho lab. Tạo trước namespace `appset-lab-dev`, `appset-lab-stage`; không dùng workload đang phục vụ thật.

### 13.1. Chuẩn bị project hẹp

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appset-structure-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/appset-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appset-lab-dev
    - server: https://kubernetes.default.svc
      namespace: appset-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay repoURL cùng với ApplicationSet. Project này đủ cho chart ConfigMap của lab, không dành cho chart bất kỳ.

### 13.2. Chuẩn bị Helm chart trong Git

Cấu trúc repository:

```text
charts/config-demo/
  Chart.yaml
  values.yaml
  values.common.yaml
  values.dev.yaml
  values.stage.yaml
  templates/
    configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: config-demo
version: 0.1.0
type: application
```

`values.yaml`:

```yaml
release: base
owner: platform-lab
```

`values.common.yaml`:

```yaml
owner: appset-training
```

`values.dev.yaml`:

```yaml
release: dev-v1
```

`values.stage.yaml`:

```yaml
release: stage-v1
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
data:
  release: {{ .Values.release | quote }}
  owner: {{ .Values.owner | quote }}
```

Manifest workload không ghi namespace cố định; destination của Application cung cấp namespace cho tài nguyên namespaced trong ví dụ. Commit/push chart trước khi tạo ApplicationSet.

Đây là template Helm của workload. Không escape biểu thức của chart này như biểu thức ApplicationSet cần giữ qua lớp Helm đóng gói ở phần trước.

### 13.3. Preview ApplicationSet

Lưu ví dụ đầy đủ của phần 8 thành file lab phù hợp. Với CLI/server hỗ trợ, dùng:

```bash
argocd appset generate template-structure-demo.yaml -o yaml
```

Lệnh dùng để tạo đầu ra Application đã render; kiểm tra cấu hình kết nối, quyền và phiên bản của công cụ. Không mặc định đây là bộ render offline độc lập với dịch vụ hoặc credential của bản cài. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Đối chiếu:

```text
Số Application: 2
Tên: template-demo-dev, template-demo-stage
Project: appset-structure-lab
Source: cùng repo và chart path
Destination: mỗi app đúng namespace
valueFiles: đúng danh sách và thứ tự
Dev enabled: boolean true
Stage enabled: boolean false
Prune: boolean false ở cả hai
```

Preview không tự chứng minh repository workload đọc được trong mọi thành phần, AppProject cho phép sync hoặc chart render/áp dụng thành công. Tiếp tục kiểm tra ở những tầng tương ứng.

### 13.4. Áp dụng trong lab và đọc Application thực tế

Tạo/đồng bộ ApplicationSet qua nguồn quản trị lab. Vì dev bật auto-sync trong ví dụ, nó có thể triển khai sau khi Application được tạo và điều kiện đã đủ.

Đọc đối tượng bằng danh tính có quyền:

```bash
kubectl get applicationset template-structure-demo -n argocd -o yaml
kubectl get application template-demo-dev -n argocd -o yaml
kubectl get application template-demo-stage -n argocd -o yaml
```

Đối chiếu field như bảng phần 9. Kiểm tra condition và ownerReferences để biết Application được quản lý từ nguồn nào.

Quan sát dev:

```bash
argocd app get template-demo-dev --refresh
argocd app wait template-demo-dev --sync --health --timeout 180
```

Stage giữ manual. Sau khi đã xem nguồn và diff trong lab, người có quyền sync có thể thực hiện:

```bash
argocd app sync template-demo-stage
argocd app wait template-demo-stage --sync --health --timeout 180
```

Đọc ConfigMap ở từng namespace và đối chiếu `release` tương ứng. Số lượng Application, cấu hình Application và kết quả workload là ba loại bằng chứng khác nhau.

### 13.5. Thử thay đổi có phạm vi

Đổi giá trị `autoSync` dev thành boolean false ở nguồn ApplicationSet, preview rồi áp dụng. Xác minh `automated.enabled` ở Application trở về false nhờ giá trị nền, không chỉ nhìn nhánh patch bị bỏ.

Thử thiếu key bắt buộc trên một bản lab chưa áp dụng để xem lỗi render. Thử một danh sách values file khác chỉ trong preview để thấy patch tạo danh sách cuối như thế nào.

Không xóa element đang quản lý workload chỉ để kiểm tra cú pháp; thay đổi tập danh tính còn liên quan lifecycle.

## 14. Phân biệt lỗi theo tầng xử lý

| Hiện tượng | Nơi nên kiểm tra trước |
|---|---|
| ApplicationSet YAML không được API chấp nhận | Thụt lề, field schema, CRD/phiên bản và kiểu dữ liệu ngoài patch |
| Không có bộ tham số nào | Generator input, selector, credentials và nguồn discovery |
| Lỗi không có key | Tên/kiểu tham số, dấu chấm Go template và hợp đồng field bắt buộc |
| Boolean template báo sai kiểu | Có đang đặt chuỗi trực tiếp vào field boolean trong template không? |
| Nhánh false vẫn kích hoạt | autoSync có phải chuỗi không rỗng thay vì boolean false? |
| Lỗi parse patch | Patch sau render có YAML/JSON hợp lệ, đúng indent và quote không? |
| Mất source/destination sau patch | Có field cha rỗng/null hoặc patch rộng ngoài ý định không? |
| Values file cũ không còn trong app | Danh sách cuối ở patch có đủ phần tử mong muốn không? |
| Path khác template chung | Generator có template override hoặc patch source không? |
| Đổi project trong patch không có hiệu lực | Project phải được định nghĩa trong template |
| Có Application nhưng sync thất bại | AppProject, quyền đích, repo/chart/values và workload thực tế |
| Sửa Application bị ghi lại | ApplicationSet vẫn sinh lại field từ nguồn template/patch |

### Không coi API validation là chạy mọi bước render

Kubernetes có thể chấp nhận một ApplicationSet đúng schema nhưng controller mới phát hiện lỗi tham số hoặc template khi xử lý. Preview giúp kiểm tra kết quả sinh ra; condition/log giúp xác định lỗi đang xảy ra tại bản cài.

Khi đọc log, chỉ lấy phần cần thiết và tránh đưa credential hay toàn bộ dữ liệu nhạy cảm vào báo cáo. Dữ liệu generator có thể chứa thông tin nội bộ.

### Gỡ lỗi bằng một bộ tham số cụ thể

Chọn app đang lỗi, ghi bộ tham số của nó và lần theo template hiệu lực → chuỗi render → patch → Application cuối. Đừng đổi nhiều generator/patch/values file cùng lúc rồi suy từ một kết quả sync mới.

So sánh một app bị lỗi với app hoạt động chỉ có ích khi xác định được những field và kiểu dữ liệu nào khác nhau.

## 15. Thay đổi template là thay đổi trên một tập Application

Trước khi cập nhật nguồn dùng chung, xem tập tên Application và các field cuối có thay đổi. Một công thức tên mới có thể tạo danh tính khác; một danh sách generator ngắn đi có thể khiến app rời khỏi tập mong muốn.

`spec.syncPolicy` của ApplicationSet điều khiển quan hệ tạo/cập nhật/xóa Application theo chính sách controller. `spec.template.spec.syncPolicy` là chính sách của Application đối với workload. Hai cấp cùng tên không cùng nhiệm vụ.

Tương tự, `prune: false` trong Application không tự là chính sách giữ tài nguyên khi Application/ApplicationSet bị xóa. Kế hoạch lifecycle cần xét policy controller, quan hệ sở hữu, finalizer và dữ liệu cần giữ. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Quyền sửa nguồn tham số cũng có tác động triển khai

Nếu tham số điều khiển destination, source hoặc auto-sync, người sửa nguồn có thể thay hành vi của nhiều app. Giữ ownership và kiểm tra phạm vi đúng với các field được cho phép biến thiên.

Với generator động, review cả số lượng app dự kiến và danh tính resource mà mỗi app render. Tên Application khác nhau không ngăn hai nguồn cùng nhắm một tài nguyên live.

### Chốt khả năng phục hồi ở đúng nguồn

Khi một template mới gây lỗi, sửa/revert nguồn ApplicationSet tương ứng thay vì chỉ patch hàng loạt Application con. Kiểm tra lại tập danh tính và trạng thái live trước khi cho reconcile tiếp theo ý định.

Khôi phục template cũ không tự hoàn tác mọi side effect của workload đã được triển khai. Nếu có migration dữ liệu hoặc resource đã bị xóa, cần phương án phục hồi riêng.

## 16. Kết quả cần đạt

Bạn cần đọc được mỗi bộ tham số đến từ generator nào, template hiệu lực được chọn ra sao và templatePatch thay đổi field nào sau render. Đồng thời phải phân biệt kiểu chuỗi với boolean/list/object và kiểm tra Application cuối cùng trước khi đánh giá workload.

Một ApplicationSet dễ vận hành có đầu vào rõ kiểu, tên duy nhất, template dùng chung dễ hiểu và patch nhỏ với mọi nhánh đã được quan sát. Khi những phần này rõ ràng, việc mở rộng số ứng dụng vẫn giữ được khả năng review, phân quyền và xử lý sự cố trong GitOps.