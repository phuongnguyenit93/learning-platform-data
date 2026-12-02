# Tổ chức đường dẫn theo ứng dụng, môi trường hoặc cluster

Trong một repository GitOps, đường dẫn không chỉ giúp tìm file. Nó thường trở thành đầu vào của `Application.spec.source.path`, quy tắc sinh ApplicationSet, kiểm tra CI và quy trình review. Một lần đổi cây thư mục có thể làm thay đổi tập Application hoặc resource được triển khai.

Ba trục tổ chức phổ biến là ứng dụng, môi trường và cluster. Chọn trục chính dựa trên cách đội ngũ thay đổi và vận hành hệ thống, rồi xác định rõ mỗi đường dẫn nào được render, Application nào sở hữu đầu ra và destination nào nhận đầu ra đó.

Bài này so sánh ba cách tổ chức, xây một cấu trúc lai bằng Kustomize và trình bày cách kiểm chứng, tự động hóa, di chuyển đường dẫn mà vẫn giữ đúng trạng thái mong muốn.

## 1. Bắt đầu bằng ánh xạ triển khai, không chỉ cây thư mục

Đối với nguồn Git, một lần triển khai cần ít nhất:

~~~text
Repository + revision + path + công cụ/tham số render
    → manifest mong muốn
    → Application chịu trách nhiệm
    → cluster + namespace đích
~~~

Ví dụ:

| Application | Git path | Destination | Namespace |
|---|---|---|---|
| `payments-dev` | `apps/payments/overlays/dev` | Cluster dev | `payments-dev` |
| `payments-prod-eu` | `apps/payments/overlays/prod` | Cluster prod-eu | `payments` |
| `payments-prod-us` | `apps/payments/overlays/prod` | Cluster prod-us | `payments` |

Hai Application có thể dùng cùng path nếu chúng triển khai tới hai target phù hợp. Ngược lại, hai path khác nhau có thể render ra cùng resource và gây tranh chấp nếu hai Application cùng áp tới một target.

Cần trả lời năm câu hỏi:

1. Path nào là nguồn dùng lại và path nào là điểm render cuối?
2. Ai sở hữu nội dung và review thay đổi ở path đó?
3. Thay đổi ở đó ảnh hưởng những môi trường/cluster nào?
4. Tên Application và destination được lấy từ đâu?
5. Khi path mất, rỗng hoặc đổi tên, controller sẽ làm gì?

Tên folder `prod` không tự làm cấu hình trở thành production. Destination trong Application, cluster registration và chính sách hiệu lực mới quyết định nơi triển khai. [Application specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Chọn trục chính theo đơn vị thay đổi

| Trục chính | Câu hỏi dễ trả lời | Phù hợp khi | Chi phí thường gặp |
|---|---|---|---|
| Ứng dụng | “Toàn bộ cấu hình của payments nằm ở đâu?” | Đội ứng dụng quản lý vòng đời dịch vụ xuyên môi trường | Kiểm kê một môi trường cần đi qua nhiều ứng dụng |
| Môi trường | “Production đang chạy những gì?” | Promotion và review môi trường là đơn vị điều phối chính | Cấu hình cùng ứng dụng dễ bị sao chép giữa môi trường |
| Cluster | “Cluster này cần những thành phần nào?” | Platform quản lý bootstrap, addon và khác biệt cluster | Nhiều cluster dễ lặp lại cùng cấu hình ứng dụng |
| Lai có quy tắc | “Nguồn dùng chung, chính sách môi trường và ngoại lệ target ở đâu?” | Có cả thay đổi ứng dụng lẫn khác biệt hạ tầng đáng kể | Phải quản lý dependency và thứ tự ghi đè rõ ràng |

Đừng dùng số lượng folder ít nhất làm tiêu chí duy nhất. Một cấu trúc ngắn nhưng mọi thay đổi chạm vào hàng trăm target có thể khó vận hành hơn cấu trúc có một số lớp rõ ràng.

Cũng không cần ép mọi loại resource theo cùng một trục. Ứng dụng nghiệp vụ có thể tổ chức theo ứng dụng; cluster addon có thể tổ chức theo cluster; Application/AppProject bootstrap có thể có vùng platform riêng.

## 3. Tổ chức theo ứng dụng

Ví dụ:

~~~text
gitops/
├── apps/
│   ├── payments/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── dev/
│   │       ├── staging/
│   │       └── prod/
│   └── catalog/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
└── argocd/
    └── applications/
~~~

Các Application trỏ tới overlay cuối, chẳng hạn `apps/payments/overlays/prod`. Không mặc định tạo thêm một Application triển khai `base` vào cùng target.

### Điểm mạnh

- Đội payments thấy base và các biến thể của mình trong cùng một vùng.
- Thay đổi API, probe, resource request và cấu hình dịch vụ dễ review cùng nhau.
- Có thể dùng một overlay production cho nhiều cluster nếu chúng có cấu hình giống nhau.
- Bổ sung một dịch vụ mới theo cùng khuôn dễ dự đoán.

### Điểm cần kiểm soát

- Thay `base` có thể ảnh hưởng mọi overlay tham chiếu nó.
- Một PR chỉ sửa `apps/payments/base` có thể tác động production mà không sửa path có chữ `prod`.
- Khác biệt giữa nhiều cluster production có thể làm overlay `prod` trở thành nơi chứa nhiều điều kiện khó hiểu.
- Lập báo cáo “mọi ứng dụng ở staging” cần inventory hoặc truy vấn Application, không chỉ xem một folder.

### Khi nào nên tách thêm lớp cluster?

Nếu hai cluster production chỉ khác destination, không cần tạo hai bản sao manifest. Nếu khác storage class, network annotation hoặc topology bắt buộc, có thể thêm lớp cluster cụ thể và giữ phần chung ở app/environment.

Không đặt cluster ID vào tên resource chỉ để nhìn khác nhau nếu resource vốn nằm ở cluster khác nhau. Đổi `metadata.name` có thể là thay đổi vòng đời, không chỉ là nhãn hiển thị.

## 4. Tổ chức theo môi trường

Ví dụ:

~~~text
gitops/
├── environments/
│   ├── dev/
│   │   ├── payments/
│   │   ├── catalog/
│   │   └── reporting/
│   ├── staging/
│   │   ├── payments/
│   │   └── catalog/
│   └── prod/
│       ├── payments/
│       ├── catalog/
│       └── reporting/
├── components/
│   ├── payments/
│   └── catalog/
└── argocd/
    └── applications/
~~~

`components` ở đây chỉ là tên quy ước của repository. Nó không tự làm mọi folder thành Kustomize Component; nếu dùng kind `Component` thật, phải có định nghĩa phù hợp.

### Điểm mạnh

- Người quản lý production dễ kiểm kê cấu hình của môi trường.
- Promotion có thể được biểu diễn bằng thay đổi rõ tại một vùng môi trường.
- Review và kiểm tra chính sách môi trường dễ tổ chức.
- Các dịch vụ có thể giữ release khác nhau giữa dev và prod.

### Điểm cần kiểm soát

- Nếu copy toàn bộ manifest sang mỗi môi trường, các bản dễ lệch dần.
- “Copy dev sang prod” có thể mang theo domain, credential reference, replica hoặc debug flag không phù hợp.
- Cùng một môi trường nhiều cluster vẫn cần ánh xạ destination rõ.
- Một folder môi trường lớn không tự là một đơn vị sync thích hợp cho mọi dịch vụ.

Promotion nên chuyển đúng định danh artifact và cấu hình cần được chấp thuận, không phải đồng bộ mọi file bất kể ý nghĩa. Một thay đổi tăng replica production không nhất thiết phải đi kèm một phiên bản code mới.

### Thư mục và branch là hai quyết định khác nhau

Có thể tổ chức `environments/dev` và `environments/prod` trên cùng branch hoặc chọn chiến lược revision khác. Không suy “môi trường khác phải là branch khác”.

Nếu dùng branch theo môi trường, cần thêm quy trình giữ layout, dependency và commit history nhất quán. Nếu dùng path theo môi trường cùng branch, phải đánh giá shared base và quyền review vì một commit có thể ảnh hưởng nhiều môi trường.

## 5. Tổ chức theo cluster

Ví dụ:

~~~text
gitops/
├── clusters/
│   ├── dev-eu-1/
│   │   ├── platform/
│   │   │   ├── ingress/
│   │   │   └── monitoring/
│   │   └── apps/
│   │       ├── payments/
│   │       └── catalog/
│   ├── prod-eu-1/
│   │   ├── platform/
│   │   └── apps/
│   │       ├── payments/
│   │       └── catalog/
│   └── prod-us-1/
│       ├── platform/
│       └── apps/
│           └── payments/
├── library/
│   ├── platform/
│   └── apps/
└── argocd/
~~~

### Điểm mạnh

- Thấy được thành phần mong muốn của một cluster.
- Hợp với bootstrap, addon, topology và khác biệt hạ tầng.
- Dễ gắn một số quy trình kiểm kê/offboarding theo cluster.
- Có thể chọn rollout từng cluster bằng thay đổi ở các leaf riêng.

### Điểm cần kiểm soát

- Copy ứng dụng vào nhiều cluster gây duplication.
- Tìm mọi nơi đang chạy payments cần inventory hoặc truy vấn.
- Cluster được đổi tên có thể làm đổi cả path và tên Application nếu generator suy tên từ path.
- Chứa tất cả manifest trong một cây cluster không có nghĩa nên dùng một Application duy nhất quét toàn bộ cây.

Cluster ID nên là định danh ổn định, không phải kubeconfig context cá nhân hoặc địa chỉ IP có thể đổi. Cần mapping ID sang registration/destination đã được review.

Khi offboard, xóa folder có thể làm Git generator không còn sinh Application. Nếu policy cho phép xóa, đây là một thao tác vòng đời có thể xóa Application và resource liên quan. Đừng coi `git rm clusters/prod-eu-1` là thao tác dọn file thuần túy.

## 6. Cấu trúc lai: dùng lại có giới hạn, leaf triển khai rõ ràng

Một cấu trúc lai có thể có ba lớp:

~~~text
apps/<app>/base
    → environments/<environment>/<app>
    → clusters/<cluster-id>/<app>
~~~

Không phải mọi ứng dụng đều cần đủ ba lớp. Chỉ thêm lớp cluster khi có thông tin riêng của cluster hoặc khi muốn leaf đó là điểm kiểm soát triển khai.

Ví dụ đầy đủ:

~~~text
gitops/
├── apps/
│   └── payments/
│       └── base/
│           ├── configmap.yaml
│           └── kustomization.yaml
├── environments/
│   ├── dev/
│   │   └── payments/
│   │       └── kustomization.yaml
│   └── prod/
│       └── payments/
│           └── kustomization.yaml
├── clusters/
│   ├── prod-eu-1/
│   │   └── payments/
│   │       └── kustomization.yaml
│   └── prod-us-1/
│       └── payments/
│           └── kustomization.yaml
└── argocd/
    ├── projects/
    ├── applications/
    └── applicationsets/
~~~

Quy tắc trách nhiệm:

| Vùng | Nên chứa | Không nên biến thành |
|---|---|---|
| `apps/payments/base` | Resource và mặc định dùng lại của ứng dụng | Nơi giấu ngoại lệ cho một cluster |
| `environments/prod/payments` | Cấu hình chính sách/release của môi trường | Bản copy đầy đủ không còn liên hệ với base |
| `clusters/prod-eu-1/payments` | Điều chỉnh target cụ thể | Một bộ source ứng dụng độc lập vô tình |
| `argocd` | Application, ApplicationSet, AppProject được quản trị | Folder bị workload Application quét lẫn |
| Secret system | Credential thực qua cơ chế phù hợp | Token plaintext trong mọi overlay |

Sơ đồ dependency:

~~~mermaid
flowchart TD
    B["apps/payments/base"] --> D["environments/dev/payments"]
    B --> P["environments/prod/payments"]
    P --> E["clusters/prod-eu-1/payments"]
    P --> U["clusters/prod-us-1/payments"]
    D --> AD["Application payments-dev"]
    E --> AE["Application payments-prod-eu-1"]
    U --> AU["Application payments-prod-us-1"]
~~~

Các mũi tên thể hiện việc dùng lại để render. Chúng không tạo thứ tự sync giữa các Application. Thứ tự triển khai là một quyết định khác.

## 7. Ví dụ Kustomize có thể render để hiểu các lớp

Ví dụ dùng ConfigMap để tập trung vào đường dẫn, namespace và ghi đè dữ liệu; không cần image hoặc workload runtime để kiểm tra cấu trúc. Không dùng giá trị secret thật trong ConfigMap.

### 7.1. Base dùng chung

`apps/payments/base/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payments-settings
  labels:
    app.kubernetes.io/name: payments
data:
  release: "release-one"
  featureMode: "standard"
  logLevel: "info"
~~~

`apps/payments/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
~~~

Base chưa gắn namespace hoặc target cụ thể. Nó là nguồn dùng lại, không tự là một triển khai.

### 7.2. Môi trường dev

`environments/dev/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-dev
resources:
  - ../../../apps/payments/base
patches:
  - target:
      group: ""
      version: v1
      kind: ConfigMap
      name: payments-settings
    patch: |-
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: payments-settings
      data:
        release: "release-two"
        logLevel: "debug"
~~~

Đường dẫn `../../../apps/payments/base` được tính từ folder chứa file kustomization này. Nó không được tính từ working directory của người gõ lệnh.

Dev chọn release khác và log level khác; `featureMode` tiếp tục kế thừa base.

### 7.3. Môi trường prod

`environments/prod/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments
resources:
  - ../../../apps/payments/base
patches:
  - target:
      group: ""
      version: v1
      kind: ConfigMap
      name: payments-settings
    patch: |-
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: payments-settings
      data:
        release: "release-one"
        logLevel: "info"
~~~

Mặc dù base hiện cũng có `release-one`, prod ghi tường minh lựa chọn release của mình. Đây là một ví dụ minh họa việc giữ lựa chọn release ở lớp môi trường; không nên lặp lại mọi field của base nếu không có ý nghĩa sở hữu.

Trong ứng dụng thật, định danh release thường là image digest, chart version hoặc bộ tham số đã được chọn. Chỉ viết chữ release trong ConfigMap không triển khai artifact mới; lab dùng nó để quan sát cơ chế ghi đè.

### 7.4. Cluster prod-eu-1

`clusters/prod-eu-1/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../../environments/prod/payments
commonAnnotations:
  platform.example.com/cluster-id: prod-eu-1
  platform.example.com/region: eu-1
~~~

### 7.5. Cluster prod-us-1

`clusters/prod-us-1/payments/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../../environments/prod/payments
commonAnnotations:
  platform.example.com/cluster-id: prod-us-1
  platform.example.com/region: us-1
~~~

Hai leaf prod dùng chung lựa chọn môi trường nhưng thêm metadata target riêng. `commonAnnotations` không tự thiết lập region, scheduling hay kết nối mạng; ở đây chỉ là dữ liệu để kiểm tra output.

### 7.6. Render từng leaf

Từ root repository:

~~~bash
kubectl kustomize environments/dev/payments
kubectl kustomize clusters/prod-eu-1/payments
kubectl kustomize clusters/prod-us-1/payments
~~~

Kết quả cần đối chiếu:

| Leaf | Namespace | release | logLevel | cluster-id annotation |
|---|---|---|---|---|
| dev | payments-dev | release-two | debug | Không có |
| prod-eu-1 | payments | release-one | info | prod-eu-1 |
| prod-us-1 | payments | release-one | info | prod-us-1 |

Kustomize cho phép composition base/overlay và patch theo cấu trúc. Đối chiếu phiên bản Kustomize local với bản Argo CD dùng khi các tính năng/options khác nhau. [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/), [Argo CD Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

## 8. Gắn leaf vào Application

Một mapping cho cấu trúc trên:

| Application | Source path | Registration đích | Namespace |
|---|---|---|---|
| `payments-dev` | `environments/dev/payments` | `dev-1` | `payments-dev` |
| `payments-prod-eu-1` | `clusters/prod-eu-1/payments` | `prod-eu-1` | `payments` |
| `payments-prod-us-1` | `clusters/prod-us-1/payments` | `prod-us-1` | `payments` |

Ví dụ Application cho prod-eu-1:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-prod-eu-1
  namespace: argocd
spec:
  project: payments-lab
  source:
    repoURL: https://github.com/example/payments-gitops.git
    targetRevision: "<CONFIG_COMMIT_SHA>"
    path: clusters/prod-eu-1/payments
  destination:
    name: prod-eu-1
    namespace: payments
~~~

Repo và SHA là placeholder cần thay bằng dữ liệu lab thực tế. Cluster registration `prod-eu-1` phải tồn tại; AppProject cho phép đúng nguồn/destination/kind; namespace đã được bootstrap và credential target có quyền ConfigMap cần thiết.

Không mặc định folder cluster ID bằng tên registration. Trong ví dụ chúng được chọn giống nhau để đơn giản; hệ thống thật cần một hợp đồng mapping hoặc inventory tường minh.

Không tạo đồng thời các Application sau vào cùng target/namespace:

~~~text
payments-base-prod-eu-1        → apps/payments/base
payments-env-prod-eu-1        → environments/prod/payments
payments-prod-eu-1            → clusters/prod-eu-1/payments
~~~

Chúng đều có thể render `ConfigMap/payments-settings` và cùng muốn quản lý một đối tượng. Cấu trúc dependency trong Git không có nghĩa mỗi lớp phải thành một Application.

Argo CD tracking xác định resource thuộc Application theo cơ chế đã cấu hình. Đổi tên Application hoặc tạo thêm một Application không phải cách tự động chuyển ownership an toàn. [Resource tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 9. Kiểm tra phạm vi ảnh hưởng của shared base

Thực hiện hai thử nghiệm trên branch lab, render lại mọi leaf và xem khác biệt; chưa cần apply vào cluster.

### Thử nghiệm A — Chỉ thay dev

Đổi `release` trong patch `environments/dev/payments` từ `release-two` thành `release-three`.

Kỳ vọng:

~~~text
dev: thay đổi
prod-eu-1: không đổi
prod-us-1: không đổi
~~~

Đây là thay đổi nằm ở lớp dev và không được prod tham chiếu.

### Thử nghiệm B — Thay base

Đổi `featureMode` trong `apps/payments/base/configmap.yaml` từ `standard` thành `enhanced`.

Kỳ vọng:

~~~text
dev: thay featureMode
prod-eu-1: thay featureMode
prod-us-1: thay featureMode
~~~

Prod vẫn giữ release riêng nhưng kế thừa `featureMode` mới. Đường dẫn production không thay đổi, output production vẫn thay đổi.

Bài học vận hành:

- Diff Git theo file không đủ để suy phạm vi triển khai.
- Review phải xét dependency tới các điểm render.
- Một shared base là đầu vào chung có phạm vi ảnh hưởng rộng.
- Nếu Application pin revision cũ, nó chưa nhận base ở commit mới; nếu theo branch mới, nó có thể nhận khi branch tiến.

Pin một root Git commit cũng chưa bảo đảm mọi đầu vào bên ngoài bất biến. Remote base theo branch, image tag có thể thay hoặc dependency tải động đều cần được kiểm soát riêng. Argo CD khuyến nghị quản lý tính bất biến của manifest theo revision. [Best practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

Đừng chuyển tất cả thông tin vào shared base chỉ để tránh lặp một dòng. Một field được lặp có chủ đích để mỗi môi trường sở hữu lựa chọn của nó có thể dễ kiểm soát hơn một mặc định chung thay đổi ngoài kế hoạch.

## 10. Đường dẫn và ApplicationSet là một hợp đồng có schema

Nếu Git directory generator dùng:

~~~yaml
directories:
  - path: clusters/prod-*/payments
~~~

Nó không “hiểu nghiệp vụ production”. Nó chọn các directory khớp pattern theo semantics generator. Đổi tên folder hoặc thêm folder khớp có thể đổi tập Application.

Ví dụ minh họa với Go Template:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: payments-prod
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://github.com/example/payments-gitops.git
        revision: "<CONFIG_COMMIT_SHA>"
        directories:
          - path: clusters/prod-*/payments
  syncPolicy:
    applicationsSync: create-update
  template:
    metadata:
      name: 'payments-{{ index .path.segments 1 }}'
    spec:
      project: payments-lab
      source:
        repoURL: https://github.com/example/payments-gitops.git
        targetRevision: "<CONFIG_COMMIT_SHA>"
        path: '{{.path.path}}'
      destination:
        name: '{{ index .path.segments 1 }}'
        namespace: payments
~~~

Ví dụ giả định segment thứ hai của path là tên registration đã kiểm chứng. `clusters/prod-eu-1/payments` được tách thành:

~~~text
segment 0 = clusters
segment 1 = prod-eu-1
segment 2 = payments
~~~

Đổi cấu trúc thành `regions/eu/clusters/prod-eu-1/payments` làm index này sai. Đây là thay schema, không chỉ di chuyển file.

Trong ví dụ cả generator và Application source cùng pin một commit để inventory và source path được xét trên cùng nội dung dự kiến. Khi pin chưa đổi, thêm folder ở commit mới không tự được nhận. Nếu chọn theo branch để tự nhận thay đổi, phải đánh giá việc branch tiến, review và thay đổi tập sinh.

### Những điều cần kiểm tra

- Pattern có chọn đúng leaf, không chọn base, template hoặc folder tài liệu không?
- Mỗi path có cấu hình render hợp lệ không?
- Tên Application có duy nhất không?
- Cluster mapping có đúng và được project cho phép không?
- Có folder mới bị chọn ngoài ý muốn không?
- Có folder biến mất làm Application trở thành ứng viên xóa không?
- Policy `create-update` có thật sự hiệu lực theo cấu hình controller không?

Exclude của Git directory generator có thể ưu tiên hơn include; không suy “rule include viết sau sẽ thắng”. Kiểm tra tập match thực tế của phiên bản đang dùng. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Nếu muốn đổi layout thường xuyên, có thể dùng inventory tường minh để tách định danh khỏi vị trí:

~~~yaml
applicationName: payments-prod-eu-1
clusterRegistration: prod-eu-1
namespace: payments
sourcePath: clusters/prod-eu-1/payments
~~~

Inventory không tự an toàn hơn. Field được đưa vào project/destination/source cần có chủ sở hữu, schema và kiểm tra phạm vi; template project nên được cố định khi người sửa inventory không có quyền quyết định project.

## 11. Không quét toàn bộ repository một cách ngầm định

Một repository có thể chứa:

~~~text
apps/                  # nguồn workload dùng lại
environments/          # overlay
clusters/              # leaf
argocd/                # Application/AppProject/ApplicationSet
inventory/             # dữ liệu generator
docs/                  # tài liệu
ci/                    # cấu hình pipeline
~~~

Những file này không đều là resource workload cần áp vào target.

### Directory source khác Kustomize source

Với plain directory source, Argo CD có tùy chọn recurse và include/exclude. Theo tài liệu, recurse không mặc định có nghĩa mọi folder con đều được render; cần bật theo cấu hình. Directory source cũng không thay Kustomize/Helm khi cây chứa các định dạng của những công cụ đó. [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Một cấu hình kiểu:

~~~yaml
source:
  path: .
  directory:
    recurse: true
~~~

cần được đánh giá rất kỹ. Nếu repository chứa Application, inventory YAML, chart, Kustomization và workload, việc quét root không phải cách hợp nhất chúng thành một ứng dụng đúng.

Một điểm render Kustomize rõ ràng tốt hơn việc “cứ YAML là triển khai” khi các thư mục có nhiều vai trò. Với Helm, chart và values có semantics riêng; folder chứa `values.yaml` không tự là một manifest Kubernetes.

### Giữ boundary resource rõ

Tách thành phần platform cấp cluster khỏi workload namespace khi khác quyền và vòng đời. Ví dụ:

~~~text
platform/crds/
platform/controllers/
apps/payments/
~~~

Không để Application workload vô tình có cả CRD hoặc ClusterRole chỉ vì root source quá rộng. Ngược lại, nhiều AppProject/Application cũng không nên cùng quản lý một namespace hoặc một CRD theo những bản sao khác nhau.

## 12. Review và phân quyền không chỉ dựa trên tên folder

Một cấu trúc có thể hỗ trợ review bằng CODEOWNERS:

~~~text
/apps/payments/base/      @payments-team
/environments/prod/      @release-team
/clusters/               @platform-team
/argocd/                 @gitops-admins
~~~

Đây là ví dụ về trách nhiệm review. Trên GitHub, yêu cầu phê duyệt code owner phải được gắn với cấu hình bảo vệ/rules phù hợp mới trở thành gate merge. CODEOWNERS không phải quyền truy cập Kubernetes và không tự tính dependency của Kustomize. [GitHub code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Ví dụ rule `/environments/prod/` không tự gọi release-team khi PR chỉ đổi base mà production tham chiếu. Cần kiểm tra dependency-aware hoặc quy trình review cho shared source. Nếu muốn nhiều nhóm đều bắt buộc chấp thuận, đừng mặc định chỉ liệt kê nhiều owner trên một dòng sẽ tạo yêu cầu “mọi nhóm đều duyệt”; kiểm tra semantics của nền tảng và gate thực tế.

Các lớp cần kết hợp:

| Lớp | Mục đích |
|---|---|
| Git review và quyền merge | Ai được thay trạng thái mong muốn |
| CI/policy | Thay đổi có đúng schema, phạm vi và đầu ra không |
| Argo CD RBAC | Ai được đổi Application hoặc yêu cầu sync |
| AppProject | Nguồn/destination/kind được cho phép theo chính sách Argo CD |
| Target RBAC/admission | Credential và manifest thực tế được phép làm gì |

Một subdirectory không phải một biên phân quyền độc lập chỉ vì Application đang trỏ vào nó. Credential đọc repository có thể có phạm vi khác với path render; shared base và remote dependency cũng có quan hệ ngoài leaf. Nếu cần cách ly mạnh giữa tenant, chọn repository/instance/credential và policy phù hợp, rồi kiểm chứng.

Tài liệu Argo CD có khuyến nghị tách repository cấu hình khỏi source code cho nhiều tình huống để rõ vòng đời và kiểm soát thay đổi. Đây là quyết định repository; trong một config repository vẫn cần tổ chức path rõ. [Argo CD best practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

## 13. Kiểm tra CI theo điểm render và dependency

CI nên biết danh sách leaf, không chỉ liệt kê mọi folder có YAML.

Một inventory phục vụ kiểm tra có thể là:

~~~text
environments/dev/payments
clusters/prod-eu-1/payments
clusters/prod-us-1/payments
~~~

Với mỗi leaf, kiểm tra:

1. Render thành công bằng tool/version/options phù hợp.
2. Namespace và kind không vượt phạm vi.
3. Tập resource identity hợp lệ, không trùng trong đầu ra.
4. Destination mapping và Application name đúng.
5. Không có resource bất ngờ biến mất.
6. Không có Secret plaintext ngoài chính sách.
7. Không có thay đổi tên/namespace ngoài mục tiêu.
8. Các leaf phụ thuộc shared source được đưa vào tập kiểm tra.

Khi so sánh đầu ra, đối với resource namespace cần xem ít nhất:

~~~text
target cluster + API group/kind + namespace + name
~~~

API version cũng cần kiểm tra tương thích, nhưng đổi version cùng một resource không nên tự bị hiểu đơn giản như mọi trường hợp là một đối tượng nghiệp vụ mới. Với cluster-scoped resource, namespace không phải lớp phân tách.

CI render không chứng minh target sẽ chấp nhận mọi manifest. Còn RBAC, admission, quota, API availability và runtime dependency cần kiểm chứng phù hợp ở các giai đoạn sau.

Không dùng glob path thay cho một dependency graph đầy đủ rồi tuyên bố mọi consumer đều đã được kiểm tra. Có thể bắt đầu bằng render toàn bộ leaf khi số lượng nhỏ; khi tối ưu, cần bảo đảm tối ưu không bỏ sót consumer của base.

## 14. Đổi cấu trúc repository mà giữ đúng ownership

Di chuyển `apps/payments/overlays/prod` sang `clusters/prod-eu-1/payments` có thể thực hiện mà không đổi resource runtime nếu giữ nguyên đầu ra và Application phù hợp. Nhưng phải có các bước trung gian rõ.

### Bước 1 — Ghi nhận consumer

Liệt kê:

- Application/source path/revision/destination.
- ApplicationSet pattern và công thức tên.
- Base/overlay/remote dependency tham chiếu path cũ.
- CI, review rules và tài liệu thao tác.
- Resource identity và tracking hiện tại.
- Policy sync/prune, finalizer và auto-sync liên quan.

Không chỉ tìm chuỗi tên folder trong một file Application rồi cho rằng đã đủ consumer.

### Bước 2 — Thêm path mới, chưa xóa path cũ

Tạo layout mới trong Git nhưng giữ các path đang được Application dùng còn hợp lệ. Chưa tạo một Application thứ hai quản lý cùng resource.

Render path cũ và path mới trên nội dung dự kiến. So sánh namespace, name, selector, annotations/labels nhạy cảm và tập resource. Nếu có khác biệt có chủ đích, ghi rõ thay vì gộp vào một PR “chỉ đổi thư mục”.

### Bước 3 — Chuyển consumer có kiểm soát

Cập nhật `source.path` của cùng Application hoặc cập nhật inventory/template sao cho giữ Application name/identity dự kiến. Với ApplicationSet suy tên từ path, cần thay quy tắc định danh hoặc inventory trước khi move làm controller sinh tên khác.

Preview tập ApplicationSet trước/sau. Kiểm tra:

~~~text
Tên nào được giữ?
Tên nào mới?
Tên nào biến mất?
Destination nào đổi?
Resource nào có thể bị prune?
~~~

Giữ biện pháp bảo vệ phù hợp và xác nhận policy thực sự hiệu lực. `create-update` có thể giữ Application cũ nhưng vẫn tạo Application mới; nếu tên đổi ngoài ý muốn, nó không tự ngăn hai Application tranh chấp resource.

### Bước 4 — Sync canary và kiểm tra

Review diff, sync trong phạm vi phù hợp rồi kiểm tra resource UID/identity và tracking. Mục tiêu của một lần đổi path thuần túy thường là không tạo/xóa resource runtime ngoài dự kiến.

Nếu diff xuất hiện Namespace mới, Deployment đổi tên hoặc PVC bị xóa, dừng và xác định nguyên nhân. Có thể tên, namespace hoặc prefix đã đổi khi dựng overlay.

### Bước 5 — Dọn path cũ sau khi không còn consumer

Chỉ xóa path cũ khi mọi consumer đã chuyển và các kiểm tra mới đã được cập nhật. Xóa sớm có thể gây lỗi render hoặc làm generator trả tập thiếu/rỗng. Không dựa vào lỗi render như cơ chế giữ an toàn chủ đích.

Di chuyển path trong Git có ghi nhận rename không đồng nghĩa Argo CD tự hiểu chuyển ownership. Controller nhìn desired input và các đối tượng được quản lý theo cơ chế của nó.

## 15. Các lỗi cấu trúc thường gặp

| Lỗi | Hệ quả |
|---|---|
| Copy manifest ứng dụng vào mọi cluster | Drift cấu hình và sửa lỗi lặp nhiều nơi |
| Mọi thứ trong một base lớn | Thay đổi nhỏ ảnh hưởng rộng, khó review |
| Rất nhiều lớp ghi đè không có chủ sở hữu | Không biết field cuối đến từ đâu |
| Mỗi lớp Kustomize thành một Application cùng target | Chồng ownership resource |
| Tên Application chỉ lấy app basename | Trùng tên khi nhiều môi trường/cluster |
| Suy destination từ folder mà không kiểm tra registration | Triển khai sai target hoặc mapping không tồn tại |
| Quét root repository đệ quy | Lẫn workload, bootstrap, inventory và cấu hình công cụ |
| Tách prod folder rồi coi đã cách ly quyền | Bỏ qua shared base, Git permissions và target credential |
| Rename folder cùng lúc đổi replica, image, namespace | Khó phân biệt migration với thay đổi behavior |
| Xóa folder để “tạm dừng” | Có thể trở thành quyết định xóa Application/resource |
| Gắn endpoint/IP vào path ổn định lâu dài | Hạ tầng đổi kéo theo rename không cần thiết |
| Chỉ kiểm tra file trực tiếp thay đổi | Bỏ sót mọi leaf phụ thuộc base |

Số lớp dùng lại nên đủ để giải thích trách nhiệm, không nhiều tới mức cần truy qua nhiều vòng để biết một field đến từ đâu. Đây là quy ước thiết kế của đội, không phải giới hạn kỹ thuật mặc định của Argo CD.

## 16. Cách quyết định cho một hệ thống mới

Có thể bắt đầu từ các câu hỏi sau:

| Câu hỏi | Gợi ý thiết kế |
|---|---|
| Đội nào sở hữu release và cấu hình ứng dụng? | Cho họ một vùng app rõ, tách phần platform |
| Promotion có diễn ra theo môi trường? | Giữ lựa chọn release/config môi trường tường minh |
| Có bao nhiêu khác biệt thực sự giữa cluster? | Chỉ thêm leaf cluster khi có ý nghĩa điều khiển |
| Có nhiều app cùng target không? | Chọn ranh giới Application và tránh shared resource chồng lấn |
| Onboarding/offboarding có cần tự động? | Định nghĩa inventory/path schema và semantics xóa |
| Ai được đổi destination/project? | Giữ field nhạy cảm trong vùng được quản trị |
| Một shared change cần ai review? | Kiểm soát theo dependency và phạm vi đầu ra |
| Cần rollback tới đầu vào nào? | Ghi revision và các artifact/dependency được chọn |

Một thiết kế nhỏ có thể chỉ cần `apps/<app>/overlays/<env>` và vài Application tường minh. Khi có khác biệt target thực sự, mở rộng có chủ đích. Không cần xây đủ mọi trục trước khi hệ thống có nhu cầu.

## 17. Bài thực hành và tiêu chí đạt

Thực hiện trên repository lab:

1. Tạo cấu trúc Kustomize ở phần 7.
2. Render ba leaf và đối chiếu bảng namespace/release/annotation.
3. Thay dev riêng, kiểm tra output prod không đổi.
4. Thay shared base, xác định mọi leaf bị tác động.
5. Viết mapping leaf → Application → destination.
6. Nếu có Argo CD lab, chuẩn bị project/target namespace/quyền và sync một leaf bằng Application thủ công.
7. Chuẩn bị một thay đổi layout giữ output cũ/mới tương đương, chưa tạo Application thứ hai.
8. Preview quy tắc ApplicationSet nếu dùng generator theo path.
9. Ghi các bước chuyển consumer và dọn path cũ.

Tiêu chí đạt:

- Mỗi lần triển khai có một điểm render cuối và chủ sở hữu resource rõ.
- Không nhầm folder môi trường/cluster với quyền target thực tế.
- Có thể giải thích phạm vi ảnh hưởng của base bằng output.
- Tên Application ổn định và không trùng theo số môi trường/cluster dự kiến.
- CI/review không bỏ sót dependency.
- Có kế hoạch xử lý path mất/rỗng và migration.
- Credential thật không nằm trong các overlay minh họa.
- Một người vận hành có thể tìm được “ứng dụng này đang chạy ở đâu và bằng đầu vào nào” mà không phải đoán.

## 18. Câu hỏi tự kiểm tra

1. Khi nào tổ chức theo ứng dụng dễ quản lý hơn theo cluster?
2. Vì sao một thay đổi không chạm folder prod vẫn có thể đổi production?
3. Một path có thể dùng cho hai cluster mà không copy manifest như thế nào?
4. Vì sao ba lớp Kustomize không có nghĩa cần ba Application trên cùng target?
5. Đổi path khác đổi tên Application/resource ở điểm nào?
6. CODEOWNERS theo folder có tự kiểm tra dependency của base không?
7. Tại sao không nên lấy `directory.recurse` ở root để hợp nhất một repository hỗn hợp?
8. Điều gì hỏng nếu generator dùng `path.segments` nhưng layout đổi độ sâu?
9. Vì sao `create-update` chưa đủ để ngăn tranh chấp khi công thức tên Application đổi?
10. Cần giữ bằng chứng gì để gọi một lần migration là chỉ đổi cấu trúc?

## Tài liệu tham khảo

- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): repository cấu hình và tính bất biến của đầu vào.
- [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/): source path, revision và destination.
- [Kustomize với Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/), [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): composition base/overlay và render.
- [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/): recurse và include/exclude cho nguồn plain manifest.
- [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/): path parameters, directory matching và exclude.
- [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/): ownership resource theo Application.
- [GitHub Code Owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners): review theo path và điều kiện enforcement.
