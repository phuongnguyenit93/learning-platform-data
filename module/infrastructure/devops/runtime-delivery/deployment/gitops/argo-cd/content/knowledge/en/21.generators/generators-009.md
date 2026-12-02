# Nhận diện Cluster Decision Resource và Plugin generator

Một số tập Application phụ thuộc vào quyết định hoặc dữ liệu do hệ thống khác cung cấp. Ví dụ, một bộ quản lý đa cluster đã quyết định workload nên nằm ở cluster nào; hoặc hệ thống CI có thông tin artifact mà những generator có sẵn chưa trả về.

ApplicationSet có hai điểm tích hợp đáng nhận diện: **Cluster Decision Resource generator** đọc quyết định từ một Kubernetes resource, còn **Plugin generator** gọi dịch vụ HTTP để lấy bộ tham số tùy biến. Cả hai tạo dữ liệu cho template ApplicationSet; chúng không thay AppProject, credential cluster hoặc bước render workload của Argo CD.

Bài thuộc chương **Generators** của module **DEVOPS_ARGO_CD**, giúp chọn đúng cơ chế, đọc các cấu hình chính, hiểu hợp đồng đầu vào/đầu ra và đánh giá hệ quả vận hành khi tập ứng dụng được quyết định bởi nguồn động.

## 1. So sánh hai cơ chế tích hợp

| Câu hỏi | Cluster Decision Resource | Plugin generator |
|---|---|---|
| Đọc dữ liệu ở đâu? | Kubernetes resource được mô tả qua ConfigMap | Dịch vụ HTTP được mô tả qua ConfigMap |
| Dữ liệu đặc trưng | Danh sách quyết định chọn cluster | Danh sách object tham số do dịch vụ tạo |
| Ai đưa ra logic chọn? | Controller quản lý resource quyết định | Code của dịch vụ plugin |
| Có cần một dịch vụ HTTP tự viết? | Không cho riêng bước đọc quyết định | Có một endpoint thực thi hợp đồng plugin |
| Có tự đăng ký cluster? | Không | Không tự có, trừ hệ thống khác được thiết kế riêng |
| Kết quả đi đâu? | Template để sinh Application | Template để sinh Application |

Điểm chung là ApplicationSet tiêu thụ đầu ra của một nguồn có thẩm quyền khác. Phải biết nguồn nào quyết định giá trị, ai được sửa nguồn ấy và dữ liệu được cập nhật khi nào.

### Vị trí trong luồng triển khai

```mermaid
flowchart TD
    C[Controller placement] --> R[Kubernetes resource có status quyết định]
    R --> D[Cluster Decision Resource generator]
    X[Catalog, CI hoặc nguồn nghiệp vụ] --> P[Dịch vụ Plugin HTTP]
    P --> G[Plugin generator]
    D --> T[ApplicationSet template]
    G --> T
    T --> A[Application]
    A --> W[Argo CD render và đối soát workload]
```

Hai nhánh minh họa những lựa chọn tích hợp; không có nghĩa mọi ứng dụng cần dùng đồng thời cả hai.

### Khi generator chuẩn đã đủ

Nếu tập ứng dụng lấy trực tiếp từ file Git hoặc cluster registry theo label, Git/Cluster generator thường dễ hiểu và ít thành phần vận hành hơn. Chỉ bổ sung nguồn quyết định hoặc dịch vụ riêng khi nó giải quyết một nhu cầu cụ thể.

## 2. Cluster Decision Resource là bộ đọc quyết định chọn cluster

Generator này dùng cách đọc cấu trúc tối thiểu của một resource thay vì cần biết toàn bộ schema nghiệp vụ của nó. ConfigMap chỉ ra API/resource nào cần đọc và field nào trong status chứa quyết định.

Ví dụ một hệ thống placement có đầu ra:

```yaml
status:
  decisions:
    - clusterName: lab-east
      reason: selected-by-placement
    - clusterName: lab-west
      reason: selected-by-placement
```

Generator lấy các tên cluster theo field được cấu hình, đối chiếu với cluster đã đăng ký trong Argo CD rồi tạo tham số tương ứng.

### Logic placement nằm ở nguồn quyết định

Nếu placement chọn hai cluster theo capacity hoặc availability, đó là trách nhiệm của controller placement. ApplicationSet không tự đọc ví dụ này rồi thực hiện thuật toán đánh giá sức khỏe hoặc chấm điểm cluster thay controller đó.

Open Cluster Management là một ví dụ tích hợp: Placement sinh PlacementDecision có danh sách cluster được chọn trong status. [OCM Placement](https://open-cluster-management.io/docs/concepts/content-placement/placement/).

### Có quyết định chưa có nghĩa đủ điều kiện deploy

Tên cluster cần khớp registry Argo CD. Credential, kết nối, project destination và Kubernetes permissions ở đích vẫn phải phù hợp.

Một quyết định chọn lab-east không tự cài Argo CD agent, tạo Secret credential hoặc cấp quyền cho workload. Registry và quyền cluster thuộc lớp quản trị riêng. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

## 3. Nhận diện ConfigMap của Cluster Decision Resource

Ví dụ dùng PlacementDecision đã được cài và quản lý trong môi trường tích hợp:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: placement-decision-contract
  namespace: argocd
data:
  apiVersion: cluster.open-cluster-management.io/v1beta1
  kind: placementdecisions
  statusListKey: decisions
  matchKey: clusterName
```

Đọc từng key:

| Key | Ý nghĩa trong ví dụ |
|---|---|
| apiVersion | Group/version của resource quyết định |
| kind | Tên resource API để truy vấn, ở đây là placementdecisions |
| statusListKey | Danh sách trong status, ở đây status.decisions |
| matchKey | Key trong mỗi quyết định chứa tên cluster để đối chiếu |

### Field kind ở ConfigMap cần đúng tên resource

Resource có Kubernetes kind là `PlacementDecision`, nhưng giá trị `kind` trong ConfigMap của cơ chế này dùng tên resource API dạng plural như `placementdecisions`.

Không đổi nó thành tên hiển thị viết hoa chỉ vì metadata của object dùng kind PlacementDecision. Mã triển khai dùng giá trị này trong GroupVersionResource khi gọi dynamic client. [Cluster Decision Resource implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/duck_type.go).

### ConfigMap không cài CRD hoặc controller placement

Tạo ConfigMap trên cluster không làm API PlacementDecision xuất hiện. Cần có CRD, controller và nguồn quyết định phù hợp từ trước.

Trong mô hình bài, ApplicationSet, ConfigMap và resource quyết định được tích hợp tại namespace control plane `argocd`. Kiểm tra phạm vi namespace được hỗ trợ của bản cài; không suy generator sẽ tự tìm resource ở namespace khác.

### Quyền đọc resource là điều kiện riêng

ServiceAccount của ApplicationSet controller cần quyền đọc ConfigMap/resource tương ứng. Cấp quyền theo API group, resource và phạm vi cần thiết; không thêm quyền quản trị mọi CRD để sửa một lỗi đọc.

Kiểm tra schema và trạng thái nguồn trước khi coi một danh sách rỗng là quyết định hợp lệ.

## 4. ApplicationSet tham chiếu quyết định

Ví dụ sau giả định có PlacementDecision trong `argocd` mang label của placement `workload-lab`, và mọi cluster được chọn đã đăng ký:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: decision-config-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - clusterDecisionResource:
        configMapRef: placement-decision-contract
        labelSelector:
          matchLabels:
            cluster.open-cluster-management.io/placement: workload-lab
        requeueAfterSeconds: 180
  template:
    metadata:
      name: 'decision-{{.name | normalize}}'
      labels:
        lesson: decision-generator
    spec:
      project: decision-generator-lab
      source:
        repoURL: https://git.example.com/training/generator-integration-labs.git
        targetRevision: main
        path: workloads/decision-config
      destination:
        server: '{{.server}}'
        namespace: decision-lab
```

Thay URL và project phù hợp với môi trường lab. Namespace workload decision-lab cần được cấp ở từng cluster đích. Ví dụ không bật automated sync.

### Chọn resource bằng name hoặc labelSelector

Có thể chọn một resource cụ thể bằng name khi biết danh tính ổn định. Với tập resource quyết định được phân chia thành nhiều object, labelSelector có thể phù hợp hơn.

Chọn một cơ chế, không đồng thời điền name và labelSelector để suy rằng controller sẽ AND chúng. Các field chính của bộ sinh được mô tả tại [Cluster Decision Resource Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster-Decision-Resource/).

### Phân biệt clusterName với server URL

Với một quyết định chứa `clusterName: lab-east`, kết quả sau đối chiếu có thể có:

```yaml
name: lab-east
server: https://api.lab-east.example.com
clusterName: lab-east
reason: selected-by-placement
```

Trong template, `.server` dùng cho destination.server. Không đặt `.clusterName` vào field server nếu clusterName chỉ là tên logic như lab-east.

Hợp đồng resource quyết định của ví dụ chỉ dùng clusterName/reason, không cho ghi đè các key name/server. Nếu nguồn bổ sung field khác, kiểm tra va chạm tên và bộ tham số cuối thay vì coi mọi key status là metadata vô hại.

### Không biến chuẩn hóa tên thành kiểm tra uniqueness

Normalize có thể làm nhiều tên đầu vào thành một tên sau thay ký tự/cắt độ dài. Kiểm tra tập tên Application cuối cùng, nhất là khi selector lấy quyết định từ nhiều object.

Tên hợp lệ không tự ngăn hai Application cùng nhắm một workload identity.

## 5. Cách đọc một tích hợp decision đang có

Khi gặp cấu hình clusterDecisionResource, lập chuỗi bằng chứng:

```text
ApplicationSet → ConfigMap hợp đồng
→ API group/version/resource
→ resource được chọn trong đúng namespace
→ status.<statusListKey>
→ giá trị <matchKey>
→ cluster registry Argo CD
→ bộ tham số và Application cuối
```

### Tên không khớp registry khác lỗi kết nối cluster

Nếu quyết định ghi lab-east nhưng registry dùng east-lab, cần sửa ánh xạ/tên theo nguồn có thẩm quyền. Không coi một chuỗi gần giống là cùng cluster.

Nếu tên đã khớp mà API server đích không truy cập được, lỗi nằm ở lớp kết nối/credential hoặc quyền thực thi sau đó. Đừng đổi placement chỉ để che một lỗi chứng chỉ chưa được điều tra.

### Không có resource, không có status và decisions rỗng khác nhau

Ba trạng thái này cần được ghi riêng. Controller không đọc được API, selector không chọn object và nguồn hợp lệ trả danh sách không cluster có thể dẫn tới hành vi/condition khác theo phiên bản.

Chúng không tự đồng nghĩa nguồn nghiệp vụ đã quyết định gỡ mọi ứng dụng. Ghi response/error/condition thực tế trước khi đánh giá tập kết quả và lifecycle.

### Thay placement không tự chuyển dữ liệu ứng dụng

Nếu tập quyết định chuyển từ east sang west, ApplicationSet có thể sinh tập Application khác. Điều đó chưa sao chép PVC, di chuyển database, cập nhật DNS hoặc đảm bảo hai bên không hoạt động đồng thời.

Với workload có dữ liệu/consumer bên ngoài, cần quy trình di chuyển riêng đi cùng thay đổi placement.

## 6. Plugin generator là hợp đồng HTTP lấy tham số

Plugin generator cho phép ApplicationSet controller gửi request tới một dịch vụ do tổ chức quản lý. Dịch vụ đọc input, thực hiện logic cần thiết rồi trả danh sách object tham số.

Các object này đi vào template để sinh Application. Plugin có thể là deployment riêng hoặc một thành phần triển khai theo mô hình được hỗ trợ; cần có owner cho code và dịch vụ của nó.

### Luồng request/response

```text
ApplicationSet controller
→ đọc cấu hình endpoint/token
→ POST tới endpoint plugin
→ dịch vụ kiểm tra caller và input
→ trả output.parameters
→ controller render một Application cho mỗi bộ tham số
```

Hợp đồng plugin được mô tả tại [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

### Không nhầm với Config Management Plugin

| Thành phần | Vai trò |
|---|---|
| ApplicationSet Plugin generator | Tạo bộ tham số để sinh Application |
| Config Management Plugin của Argo CD | Tham gia tạo manifest workload từ nguồn Application |

Một Plugin generator không tự trở thành CMP sidecar của repo-server. Một CMP đã cài cũng không tự cung cấp endpoint generator. [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Đọc đúng nơi cấu hình và đầu ra mong muốn trước khi điều tra lỗi “plugin không chạy”.

### Code tùy biến cũng là trách nhiệm vận hành

Dịch vụ cần được version, triển khai, giám sát và phục hồi. Không chọn plugin chỉ để thay một phép đọc file Git hoặc lọc cluster mà generator chuẩn đã đáp ứng.

Nêu rõ dữ liệu nào không lấy được qua cơ chế sẵn có, rồi định nghĩa hợp đồng tối thiểu để bổ sung dữ liệu đó.

## 7. Cấu hình truy cập Plugin bằng ConfigMap và Secret reference

Ví dụ ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-generator-plugin
  namespace: argocd
data:
  baseUrl: https://catalog-generator.platform.svc.cluster.local
  token: $catalog-plugin-auth:token
  requestTimeout: "20"
```

Đây là cấu hình minh họa; dịch vụ/endpoint cần được cung cấp thật và TLS phải phù hợp cơ chế tin cậy của bản cài.

| Key | Ý nghĩa |
|---|---|
| baseUrl | Địa chỉ gốc của dịch vụ plugin |
| token | Tham chiếu credential dùng xác thực request HTTP |
| requestTimeout | Giới hạn thời gian request, đơn vị giây |

### Token thuộc đường gọi plugin

Secret catalog-plugin-auth có key token được cung cấp qua cơ chế quản lý secret của môi trường, cùng namespace phù hợp và label Argo CD theo yêu cầu tích hợp. Không đặt giá trị token thật trong ConfigMap hoặc Git.

Đây không tự là token đăng nhập Argo CD, token cluster hay quyền của người dùng cuối. Dịch vụ dùng nó để xác minh caller được phép gọi hợp đồng HTTP tương ứng.

Mã Plugin generator đọc ConfigMap/Secret ở namespace cấu hình của controller; đây là điều kiện cần kiểm tra khi bản cài dùng namespace khác mặc định. [Plugin generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/plugin.go).

### Authentication không thay kiểm tra input

Một request đến từ controller có credential hợp lệ chưa chứng minh mọi profile/revision trong input đều được phép. ApplicationSet/nguồn tham số và code plugin cần giới hạn input theo mô hình quản trị đã chọn.

Không dùng applicationSetName như bằng chứng danh tính người dùng cuối; nó là thông tin trong request của cơ chế generator.

### Không để sửa endpoint thành khả năng tự phục vụ thông thường

Owner của ConfigMap, Secret reference, Service và code plugin là một phần của ranh giới tích hợp. Việc đổi endpoint có thể đổi nguồn quyết định toàn bộ tập app và nơi credential được gửi theo cấu hình.

Kiểm soát thay đổi những thành phần này tương xứng với quyền của dịch vụ.

## 8. Request và response tối thiểu của Plugin

Endpoint theo hợp đồng là POST tới:

```text
/api/v1/getparams.execute
```

Request minh họa:

```json
{
  "applicationSetName": "plugin-config-lab",
  "input": {
    "parameters": {
      "profile": "training",
      "catalogVersion": "lab-v1"
    }
  }
}
```

Dịch vụ kiểm tra Authorization Bearer token theo credential đã thống nhất, xác thực profile/version rồi trả response:

```json
{
  "output": {
    "parameters": [
      {
        "id": "catalog-dev",
        "environment": "dev",
        "sourcePath": "workloads/plugin-config/dev",
        "workloadRevision": "main",
        "namespace": "plugin-lab-dev"
      },
      {
        "id": "catalog-stage",
        "environment": "stage",
        "sourcePath": "workloads/plugin-config/stage",
        "workloadRevision": "main",
        "namespace": "plugin-lab-stage"
      }
    ]
  }
}
```

Đây là dữ liệu tham số của ví dụ, không phải mảng Application manifest. Dịch vụ cần trả đúng cấu trúc output.parameters chứa danh sách object theo hợp đồng.

### Một phần tử output là một bộ dữ liệu để render

Hai object có id khác nhau tạo hai Application nếu template và các điều kiện còn lại hợp lệ. Tên app chỉ cố định một chuỗi bất biến sẽ không phù hợp khi plugin trả nhiều bộ.

Key sourcePath/namespace/revision trong ví dụ được cho phép theo profile training. Không chấp nhận mọi chuỗi chỉ vì JSON parse được.

### Input và values có vùng tham số riêng

Input của Plugin có thể được dùng lại tại template qua vùng `generator.input.parameters`. Giá trị bổ sung trong plugin.values được đưa vào vùng values.

Tránh dùng những tên dành riêng đó như dữ liệu tự do trong output. Định nghĩa key nghiệp vụ có owner và phiên bản hợp đồng để không tranh với metadata của generator.

### JSON hợp lệ chưa chứng minh dữ liệu có thể triển khai

Kiểm tra field bắt buộc, kiểu, giá trị được cấp, tên duy nhất, số lượng và tính ổn định giữa những lần gọi. Nếu dùng Helm/Kustomize, còn phải render workload và đọc resource identity/namespace thật.

Không dùng output generator làm nơi chứa credential của ứng dụng; dữ liệu có thể xuất hiện trong template, log hoặc artifact điều tra.

## 9. ApplicationSet dùng Plugin với project và repo cố định

Ví dụ tiêu thụ response phía trên:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: plugin-config-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - plugin:
        configMapRef:
          name: catalog-generator-plugin
        input:
          parameters:
            profile: training
            catalogVersion: lab-v1
        values:
          contract: training-v1
        requeueAfterSeconds: 120
  template:
    metadata:
      name: 'plugin-{{.id}}'
      labels:
        lesson: plugin-generator
        environment: '{{.environment}}'
      annotations:
        example.com/contract: '{{.values.contract}}'
        example.com/profile: '{{.generator.input.parameters.profile}}'
    spec:
      project: plugin-generator-lab
      source:
        repoURL: https://git.example.com/training/generator-integration-labs.git
        targetRevision: '{{.workloadRevision}}'
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Thay URL và chuẩn bị quyền đọc nguồn, project/namespace phù hợp. Không bật automated sync trong ví dụ để tách bước sinh Application khỏi bước sync workload.

### Những field quyền lực được giữ cố định

Project, repo và server không lấy tùy ý từ plugin output trong thiết kế bài. Dịch vụ chỉ trả các biến đã xác định bởi hợp đồng training.

Nếu cho project hoặc cluster biến thiên ở một thiết kế khác, cần quản trị cả nguồn dữ liệu và code có thể trả những giá trị ấy theo mức quyền tương ứng.

### Requeue khác timeout và khác sync

`requeueAfterSeconds: 120` là khoảng kiểm tra lại của generator. `requestTimeout: "20"` giới hạn thời gian một request. Cả hai không tự là thời hạn hoàn tất triển khai workload.

Mặc định và hành vi cụ thể cần kiểm tra theo phiên bản; khai báo rõ giá trị trong cấu hình giúp người vận hành biết ý định.

### Kết hợp Matrix/Merge làm tăng số request hoặc phạm vi dữ liệu

Plugin có thể được dùng trong cấu trúc kết hợp. Ví dụ Matrix lấy từng PR rồi gọi plugin để bổ sung artifact có thể khiến một vòng sinh gọi dịch vụ nhiều lần.

Trước khi kết hợp, ước tính số request, rate limit, cache và số Application cuối. Không dùng một interval nhỏ để bù cho một dịch vụ chưa đáp ứng tải.

## 10. Tính ổn định dữ liệu và GitOps khi có nguồn ngoài

Git vẫn có thể giữ template, input/profile, project và phiên bản code plugin. Tuy nhiên, trạng thái quyết định bên ngoài có thể thay đổi mà commit ApplicationSet không đổi.

Cần ghi thêm bằng chứng đủ để giải thích kết quả ở một thời điểm:

```text
Git revision của ApplicationSet/template:
Phiên bản code và cấu hình plugin hoặc placement:
Profile/input của lần sinh:
Snapshot/version nguồn quyết định nếu có:
Tập tham số và Application cuối:
Revision/artifact workload thực tế:
Thời điểm lấy dữ liệu và kết quả operation:
```

### Cùng input cần có ý nghĩa lặp lại rõ ràng

Nếu plugin trả artifact “mới nhất”, kết quả có thể đổi giữa các lần gọi dù profile giống nhau. Thiết kế nên nói rõ có chủ đích theo latest hay yêu cầu version/digest đã được phê duyệt.

Khi cần tái tạo, dùng ID/version nguồn đủ cụ thể và lưu provenance tương ứng. Chỉ một Git SHA của template chưa mô tả mọi dữ liệu ngoài mà template đã tiêu thụ.

### Generator nên là đường đọc dữ liệu có thể gọi lặp lại

Không đặt thao tác tạo tài nguyên bên ngoài hoặc migration dữ liệu vào mỗi lần getparams mà chưa có cơ chế điều phối/idempotency riêng. Polling, retry hoặc nhiều app có thể gọi lại cùng logic.

Hợp đồng plugin cần quy định việc gọi lặp lại không tạo side effect ngoài ý định. Nếu cần quy trình cấp phát, thiết kế nó thành luồng có trạng thái và owner rõ thay vì ẩn trong việc sinh tham số.

### Health workload khác health nguồn quyết định

Một Application Healthy chưa chứng minh dịch vụ plugin đang trả dữ liệu mới. Một dịch vụ HTTP 200 cũng chưa chứng minh workload deploy thành công.

Theo dõi riêng nguồn quyết định, quá trình sinh Application và kết quả đối soát của các app.

## 11. Dữ liệu rỗng, lỗi và thay đổi membership

Đầu ra danh sách rỗng là một giá trị có ý nghĩa mạnh: không có bộ tham số trong nguồn sinh đó tại thời điểm được chấp nhận. Nó khác request timeout, 403, JSON lỗi hoặc lỗi đọc resource.

### Không biến lỗi upstream thành danh sách rỗng thành công

Ví dụ một plugin không gọi được catalog upstream không nên mặc định trả HTTP 200 với output.parameters rỗng để che lỗi. Việc ấy có thể khiến tập app dự kiến bị hiểu thành không còn thành viên, tùy cấu trúc generator và policy.

Dịch vụ cần phân biệt rõ “catalog hợp lệ không có đăng ký” với “không biết catalog vì lỗi”. Quan sát condition/error thực tế của controller; không bảo đảm mọi lỗi sẽ tự giữ nguyên hoặc tự xóa app giống nhau ở mọi phiên bản.

### Thêm/bớt quyết định có thể thêm/bớt Application

Tên app dựa trên cluster hoặc id output giúp theo dõi danh tính. Nếu một ID biến mất, đổi tên hoặc cluster rời placement, tập Application mong muốn có thể thay đổi.

Các chính sách tạo/cập nhật/xóa ApplicationSet và quan hệ ownerReferences/finalizer quyết định tác động tiếp theo. Manual sync hoặc prune false không tự bảo vệ mọi resource khi Application/ApplicationSet bị xóa. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Lập phép thử failure trước production

Thử timeout, token sai, output sai schema, output trùng tên và nguồn trả rỗng trong môi trường cô lập. Ghi kết quả tại từng lớp, chính sách đang có và cách phục hồi.

Không thử thay placement thật hoặc làm rỗng catalog production chỉ để học behavior xóa.

## 12. Lab nhận diện: kiểm tra hợp đồng trước khi sync

Lab không yêu cầu tự viết toàn bộ nền tảng placement hoặc một dịch vụ plugin production. Quản trị lab cung cấp những dependency thật tương ứng; người học kiểm tra mối nối và Application được sinh.

### 12.1. Nhánh Cluster Decision Resource

Điều kiện:

```text
CRD/controller placement đã được cài đúng phiên bản.
PlacementDecision tại argocd có label workload-lab và status hợp lệ.
Tên cluster trong status khớp registry Argo CD.
ConfigMap hợp đồng và quyền đọc controller đã có.
Project decision-generator-lab chỉ cho repo/resource/đích lab được cấp.
Namespace decision-lab đã được cấp tại từng đích.
```

Đọc nguồn thật bằng quyền phù hợp:

```bash
kubectl get configmap placement-decision-contract -n argocd -o yaml
kubectl get placementdecisions.cluster.open-cluster-management.io -n argocd -l cluster.open-cluster-management.io/placement=workload-lab -o yaml
```

Đối chiếu clusterName với registry, ghi name/server thực. Đừng áp dụng một YAML có status mẫu rồi coi controller placement đã tính ra quyết định; status thường do controller và cơ chế status subresource quản lý.

Sau khi đưa ApplicationSet phần 4 vào nguồn lab, đọc ApplicationSet condition và Application được sinh. Dự kiến mỗi cluster hợp lệ được chọn tạo một tên decision tương ứng, destination.server khớp registry và namespace decision-lab.

Nếu cần workload để quan sát, path workloads/decision-config chỉ chứa ConfigMap riêng của lab. Không dùng cùng identity với một Application khác đang quản lý.

### 12.2. Nhánh Plugin generator

Điều kiện:

```text
Dịch vụ lab đã triển khai endpoint theo hợp đồng phần 8.
Token đã cung cấp qua Secret, không có trong file request/response.
ConfigMap phần 7 và kết nối HTTP/TLS đã được xác minh.
Profile training/lab-v1 trả đúng hai object mẫu.
Project plugin-generator-lab chỉ cho repo, ConfigMap và namespace lab.
Namespace plugin-lab-dev, plugin-lab-stage đã được cấp.
```

Dịch vụ mock lab nên có test hợp đồng chứng minh request hợp lệ trả đúng cấu trúc, token sai bị từ chối và input không được hỗ trợ báo lỗi rõ ràng. Không dùng token thật trong ví dụ curl hoặc lịch sử shell để làm bằng chứng.

Với phiên bản, kết nối và quyền hỗ trợ, có thể preview:

```bash
argocd appset generate plugin-config-lab.yaml -o yaml
```

Lệnh preview dùng cơ chế của bản cài; không mặc định nó là render offline hay không gọi nguồn ngoài. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Đối chiếu hai tên plugin-catalog-dev/plugin-catalog-stage, project cố định, sourcePath/revision và namespace đúng output. Annotation profile/contract phải phản ánh input/value đã khai báo.

### 12.3. Đối chiếu workload khi dependency đã đủ

Nguồn workload mỗi app có ConfigMap riêng theo namespace đã cấp. Ví dụ dev ở path workloads/plugin-config/dev:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: plugin-settings
  namespace: plugin-lab-dev
data:
  environment: dev
  release: lab-v1
```

Stage dùng namespace plugin-lab-stage và environment stage. Project lab chỉ cần loại ConfigMap, đúng repository và những destination đã được duyệt; không dùng wildcard để giảm bước chuẩn bị.

Sau khi ApplicationSet tạo app, người có quyền xem source/diff rồi sync có chủ đích:

```bash
argocd app get plugin-catalog-dev --refresh
argocd app sync plugin-catalog-dev
argocd app wait plugin-catalog-dev --sync --health --timeout 180
```

Đọc ConfigMap tại plugin-lab-dev để nối output plugin → Application → resource live. Nhánh stage và decision được kiểm tra theo cùng nguyên tắc, với đúng danh tính/cluster/context của chúng.

Đây là bài nhận diện tích hợp: nếu dependency chưa có, ghi rõ phần nào chưa thực hiện; không thay bằng kết quả List rồi kết luận Plugin hoặc Decision đã hoạt động.

## 13. Điều tra lỗi theo lớp tích hợp

| Quan sát | Điều nên kiểm tra |
|---|---|
| Decision generator không đọc được API | apiVersion/resource plural, CRD, namespace và quyền đọc |
| Không chọn được resource quyết định | name hoặc labelSelector, label thực và phạm vi namespace |
| Có decision nhưng không có app cho cluster đó | matchKey, tên cluster thực và registry Argo CD |
| Destination server nhận một tên ngắn | Có nhầm clusterName với server URL không? |
| App bị đổi field ngoài ý định | Key bổ sung từ decision/output có va chạm template/metadata không? |
| Plugin không lấy được cấu hình | ConfigMap name/namespace và key baseUrl/token |
| Plugin bị 403 | Credential/ref, token phía server, auth contract và rotation |
| Plugin timeout | requestTimeout, mạng, TLS, tải dịch vụ và upstream |
| JSON parse được nhưng thiếu key render | Schema output, kiểu dữ liệu và template lookup |
| Số app tăng bất ngờ | Output list, selector, số nguồn quyết định và generator kết hợp |
| App Healthy nhưng catalog đã lỗi | Quan sát generator/source riêng với health workload |
| Đích đổi hoặc app biến mất | Membership, công thức tên và lifecycle policy |

### Đừng sửa mọi lớp cùng lúc

Chọn một resource quyết định hoặc một request plugin. Ghi input, đầu ra đã được chấp nhận, bộ tham số và Application cuối rồi mới đi tới workload.

Một lỗi source repo không chứng minh plugin trả sai. Một token plugin hợp lệ không chứng minh AppProject cho phép destination. Tách bằng chứng theo đúng câu hỏi để sửa nguyên nhân.

### Bảo vệ dữ liệu điều tra

Không in token, Secret hoặc toàn bộ payload nội bộ vào log chia sẻ. Dùng request ID, version/snapshot và các field cần thiết để nối sự kiện.

Giữ quyền xem log/cấu hình theo nhu cầu; artifact debug cũng là dữ liệu có owner và vòng đời.

## 14. Tiêu chí lựa chọn và kết quả cần đạt

Chọn Cluster Decision Resource khi hệ thống đã có resource quyết định chọn cluster phù hợp và bạn muốn Argo CD tiêu thụ quyết định đó. Chọn Plugin khi cần một hợp đồng tham số tùy biến mà generator chuẩn chưa đáp ứng, đồng thời tổ chức sẵn sàng sở hữu dịch vụ HTTP và nguồn dữ liệu của nó.

Trước khi áp dụng, cần có owner cho nguồn quyết định/code, hợp đồng input/output, quyền ConfigMap/Secret, kiểm tra destination/source/project, quan sát lỗi và kế hoạch khi membership thay đổi. AppProject vẫn giới hạn nguồn và nơi triển khai; một kết quả generator hợp lệ không thay lớp chính sách ấy. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Bạn cần nhận ra được cấu hình nào đọc Kubernetes status, cấu hình nào gọi HTTP, field nào là tên cluster và field nào là server URL. Đồng thời phải giải thích được dữ liệu ngoài Git ảnh hưởng desired state ra sao và vì sao danh sách rỗng, lỗi nguồn và xóa ứng dụng cần được phân biệt trước khi vận hành thực tế.