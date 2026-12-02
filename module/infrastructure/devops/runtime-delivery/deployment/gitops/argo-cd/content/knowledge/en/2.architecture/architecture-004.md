# Vai trò của ApplicationSet controller trong sinh Application

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích cách ApplicationSet controller biến dữ liệu từ generator thành các Application; phân biệt hai vòng đối soát; đọc một mẫu ApplicationSet; dự đoán tác động của thay đổi template, selector và chính sách tạo/cập nhật/xóa.

Bài thuộc chương **Kiến trúc** của module `DEVOPS_ARGO_CD`. ApplicationSet giúp mở rộng mô hình GitOps từ một Application viết thủ công sang một tập Application có quy tắc chung, trong khi việc phân phối tài nguyên Kubernetes vẫn do các thành phần khác của Argo CD thực hiện.

## 1. Tại sao cần thêm ApplicationSet?

Giả sử đội platform cần triển khai `catalog-api` vào dev, staging và nhiều cluster production. Mỗi Application đều có cấu trúc tương tự: repository, revision, path, destination và policy. Chỉ một số giá trị như môi trường, cluster hoặc namespace khác nhau.

Sao chép thủ công nhiều Application tạo ra hai vấn đề:

- Thay đổi chung phải được cập nhật lặp lại ở nhiều nơi.
- Danh sách Application có thể không còn khớp với danh sách môi trường hoặc cluster thực sự cần quản lý.

ApplicationSet mô tả **cách sinh một tập Application** bằng dữ liệu đầu vào và template. Controller theo dõi khai báo này, tạo hoặc điều chỉnh các Application tương ứng theo chính sách có hiệu lực. [Giới thiệu ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

Điểm cần nhớ là đầu ra chính của ApplicationSet controller là tài nguyên `Application`. Nó không trực tiếp tạo Deployment hoặc gửi lệnh triển khai workload tới từng cluster đích. [Quan hệ với Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

## 2. Hai vòng đối soát nối tiếp nhau

```mermaid
flowchart TD
    DATA[Dữ liệu: list, Git, cluster hoặc nguồn khác] --> GEN[Generator tạo các bộ tham số]
    SET[ApplicationSet: template và policy] --> TM[Render template Application]
    GEN --> TM
    TM --> ASC[ApplicationSet controller đối soát Application]
    ASC --> A1[Application catalog-dev]
    ASC --> A2[Application catalog-staging]
    A1 --> AC[Application controller]
    A2 --> AC
    AC --> RS[Repo-server tạo manifest workload]
    RS --> AC
    AC --> K[Kubernetes đích: Deployment, Service và tài nguyên khác]
```

| Vòng quản lý | Trạng thái mong muốn | Đối tượng được đối soát |
| --- | --- | --- |
| ApplicationSet controller | Các Application được sinh từ dữ liệu và template | Application CR |
| Application controller | Manifest workload từ source của từng Application | Tài nguyên Kubernetes đích |

Ví dụ: ApplicationSet sinh đúng `catalog-dev`, nhưng Application đó trỏ tới một path không tồn tại. Vòng sinh Application có thể đã làm đúng công việc; bước tạo manifest của Application vẫn thất bại. Hai kết quả cần được quan sát riêng.

Tương tự, khi bạn sửa trực tiếp `spec.source.targetRevision` của một Application được sinh, thay đổi đó có thể bị ApplicationSet controller đưa về giá trị từ template. Khi bạn sửa trực tiếp Deployment của workload, bên có thể phát hiện và xử lý drift là vòng Application controller theo policy tương ứng.

## 3. Generator tạo tham số, template tạo Application

Một cách mô tả luồng sinh:

```text
Generator trả về:
  {env: dev, namespace: catalog-dev}
  {env: staging, namespace: catalog-staging}

Template sử dụng:
  name: catalog-<env>
  path: apps/catalog/overlays/<env>
  destination.namespace: <namespace>

Kết quả:
  Application/catalog-dev
  Application/catalog-staging
```

Generator chịu trách nhiệm tìm hoặc tạo các bộ tham số. Template dùng mỗi bộ để tạo một cấu hình Application. Các bộ tham số phải có khóa cần thiết và tạo ra tên Application hợp lệ, ổn định, không trùng nhau trong phạm vi quản lý.

Một số generator thường gặp:

| Generator | Dữ liệu làm đầu vào | Trường hợp sử dụng |
| --- | --- | --- |
| List | Danh sách key/value viết trực tiếp | Tập môi trường nhỏ, rõ ràng |
| Cluster | Những cluster được Argo CD đăng ký và metadata liên quan | Chọn cluster bằng label |
| Git directory/file | Cấu trúc thư mục hoặc dữ liệu file trong Git | Sinh Application theo repository cấu hình |
| Pull Request | Các pull request phù hợp điều kiện | Môi trường xem trước theo PR |
| Matrix | Kết hợp tham số từ hai generator | Các ứng dụng nhân với tập cluster thích hợp |
| Merge | Ghép dữ liệu theo quy tắc khóa | Áp dụng cấu hình chung và override có điều kiện |

Không phải mọi generator đều có cùng cơ chế lấy dữ liệu, thông tin xác thực và chu kỳ cập nhật. Cần đọc đúng tài liệu của generator được dùng. [Danh sách và vai trò generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

Ví dụ, Matrix kết hợp 12 ứng dụng với 4 cluster có thể tạo 48 Application nếu mọi tổ hợp đều được đưa vào kết quả. Số lượng đầu ra phải được tính trước khi thay đổi selector hoặc mở rộng pattern.

## 4. Ví dụ ApplicationSet hoàn chỉnh ở mức khai báo

Ví dụ sau sinh hai Application cùng cluster, khác namespace và overlay. Giả định:

- Argo CD và ApplicationSet controller đã được cài tại namespace `argocd`.
- AppProject `catalog-team` đã được tạo, cho phép repository và destination cần dùng.
- Hai namespace đích đã tồn tại; quyền Git và quyền cluster đã được cấu hình.
- Repository mẫu được thay bằng repository thật, có các overlay dev và staging.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-environments
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: catalog-dev
            server: https://kubernetes.default.svc
          - env: staging
            namespace: catalog-staging
            server: https://kubernetes.default.svc
  template:
    metadata:
      name: 'catalog-{{.env}}'
      labels:
        appset: catalog-environments
    spec:
      project: catalog-team
      source:
        repoURL: https://git.example.com/platform/catalog-deploy.git
        targetRevision: main
        path: 'apps/catalog/overlays/{{.env}}'
      destination:
        server: '{{.server}}'
        namespace: '{{.namespace}}'
      syncPolicy: {}
```

Đọc từ trên xuống:

1. `generators.list.elements` cung cấp hai bộ tham số.
2. `goTemplate: true` chọn cú pháp Go template.
3. `missingkey=error` giúp phát hiện khi template truy cập khóa không có.
4. `template.metadata` xác định tên và label của các Application.
5. `template.spec` trở thành spec của từng Application sau khi thay giá trị.
6. `template.spec.syncPolicy: {}` chưa bật automated sync cho workload.

Go template thông thường được áp dụng theo từng trường string. Không nên lấy ví dụ thay chuỗi rồi suy ra có thể template trực tiếp mọi field boolean hoặc cả object theo cùng cách. [Go Template và giới hạn](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

Phần spec của Application dev sau khi sinh sẽ tương đương:

```yaml
project: catalog-team
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-dev
syncPolicy: {}
```

Tạo được ApplicationSet và hai Application không đồng nghĩa đã có Deployment chạy. Mỗi Application còn phải lấy nguồn, tạo manifest và sync theo cấu hình của nó.

## 5. Phân biệt hai vị trí syncPolicy

Một nhầm lẫn phổ biến là đọc mọi field tên `syncPolicy` như cùng một lớp điều khiển.

| Vị trí | Phạm vi |
| --- | --- |
| `ApplicationSet.spec.syncPolicy` | Chính sách quản lý các Application được sinh |
| `ApplicationSet.spec.template.spec.syncPolicy` | Cấu hình được chép vào từng Application, điều khiển sync workload |

Ví dụ trích đoạn thể hiện cả hai lớp:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
  template:
    spec:
      syncPolicy:
        automated:
          prune: true
          selfHeal: true
```

Đây là trích đoạn giải thích vị trí field, chưa phải tài nguyên hoàn chỉnh. Nếu các policy này có hiệu lực:

- `applicationsSync: create-update` cho phép ApplicationSet controller tạo và cập nhật Application, hạn chế việc xóa Application do thay đổi tập kết quả sinh.
- `automated` trong template bật chính sách tự đồng bộ của Application; `prune` và `selfHeal` tác động đến tài nguyên workload ở vòng đó.

Khả năng áp dụng policy ở từng ApplicationSet còn phụ thuộc cấu hình policy và override của controller. Phải kiểm tra policy thực sự có hiệu lực, không chỉ một field trong YAML. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Tắt automated sync của workload không tự dừng ApplicationSet controller cập nhật spec Application. Ngược lại, hạn chế cập nhật Application từ ApplicationSet không tự tắt vòng đối soát workload của những Application đã tồn tại.

## 6. Thay đổi đầu vào tạo ra thay đổi nào?

ApplicationSet controller liên tục cố gắng làm tập Application phù hợp với khai báo và dữ liệu generator, trong giới hạn policy.

| Thay đổi | Kết quả có thể cần thực hiện |
| --- | --- |
| Thêm một phần tử List với tên đầu ra mới | Tạo thêm Application |
| Đổi revision trong template | Cập nhật các Application chịu ảnh hưởng |
| Bỏ một môi trường khỏi kết quả generator | Xóa Application không còn mong muốn nếu policy cho phép |
| Đổi quy tắc tạo tên | Có thể trở thành tạo Application mới và loại Application cũ |
| Sửa label cluster đang dùng trong selector | Thay đổi tập cluster được chọn |
| Sửa trực tiếp spec Application con | Có thể bị reconcile về template nếu field không được bỏ qua và policy cho phép |

Các policy quản lý Application thường gặp:

| Policy | Tạo | Cập nhật | Xóa do thay đổi kết quả sinh |
| --- | --- | --- | --- |
| `sync` | Có | Có | Có |
| `create-only` | Có | Không | Không |
| `create-update` | Có | Có | Không |
| `create-delete` | Có | Không | Có |

Bảng mô tả hành vi quản lý Application của ApplicationSet controller. Nó không mô tả mọi con đường xóa trong Kubernetes, đặc biệt khi chính ApplicationSet bị xóa. [Các policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Giả sử đổi `catalog-{{.env}}` thành `catalog-api-{{.env}}`. Tên đầu ra thay đổi có thể làm hệ thống nhìn thấy hai tập Application khác nhau. Cần xem danh tính Application và quyền sở hữu workload để tránh một lần đổi tên lại tạo ra hai bên cùng quản lý tài nguyên.

## 7. Ownership và chuỗi xóa cần được hiểu riêng

Application được sinh có `ownerReferences` trỏ về ApplicationSet. Ngoài ra, finalizer của Argo CD trên Application có thể làm việc xóa Application kéo theo xóa tài nguyên nó quản lý.

```text
ApplicationSet
   └─ owner reference → Application
                           └─ finalizer/luồng xóa Argo CD → workload
```

Mũi tên trong sơ đồ mô tả liên hệ vòng đời, không phải mọi Deployment đều có Kubernetes owner reference trực tiếp tới Application.

`ApplicationSet.spec.syncPolicy.preserveResourcesOnDeletion: true` được dùng để bảo toàn tài nguyên workload bằng cách ngăn finalizer liên quan được thêm theo cơ chế này. Nó không mang nghĩa giữ nguyên chính đối tượng Application khi ApplicationSet bị xóa. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Ba câu hỏi cần tách riêng:

1. Generator không còn trả về Application này thì controller có được xóa nó không?
2. Xóa ApplicationSet thì owner reference và cách cascading deletion tác động thế nào?
3. Nếu Application bị xóa, finalizer thực tế có khiến workload bị xóa theo không?

Policy như `create-update` trả lời chủ yếu câu hỏi thứ nhất; không phải bảo đảm toàn diện cho câu hỏi thứ hai. Khi thay đổi chính sách trên hệ thống đã có sẵn, cần kiểm tra owner references và finalizers thực tế của đối tượng liên quan.

Có thể có quy trình xóa không cascade để để lại các Application, nhưng sau đó chúng vẫn có vòng đời và finalizer riêng. Vì thế “giữ Application” và “giữ workload khi Application bị xóa” là hai mục tiêu khác nhau cần được thiết kế rõ.

## 8. Dữ liệu generator cũng là cấu hình có ảnh hưởng lớn

### Với Cluster generator

Cluster generator dùng danh sách cluster Argo CD đã quản lý và metadata tương ứng. Selector có thể chọn một tập cluster theo label. Việc sửa label có thể thêm hoặc loại cluster khỏi kết quả. Nó không tự tạo cluster Kubernetes mới hoặc tự bảo đảm ứng dụng tương thích với mọi cluster được chọn. [Cluster Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster/).

Ví dụ, thêm `environment=prod` vào một cluster có thể khiến nó được chọn bởi nhiều ApplicationSet dùng selector đó. Người review cần xét các ApplicationSet tiêu thụ label này.

### Với Git generator

Git generator có thể sinh tham số theo thư mục hoặc file. Có hai nguồn cần phân biệt:

```text
Git generator source → Quyết định những Application nào được sinh
Application source   → Quyết định manifest workload của từng Application
```

Hai nguồn có thể cùng repository, nhưng có vai trò riêng và có thể dùng revision khác nhau. Đổi dữ liệu generator không nhất thiết là đổi code workload; đổi workload cũng không nhất thiết làm thay đổi danh sách Application. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Một generator trả về rỗng thành công và một generator gặp lỗi là hai tình trạng cần đọc riêng trong status và logs. Khi đầu ra thay đổi ngoài dự kiến, hãy kiểm tra pattern, selector, dữ liệu, revision và quyền truy cập trước khi kết luận rằng môi trường thực sự đã được yêu cầu loại bỏ.

## 9. Phân quyền theo nguồn kiểm soát thực tế

Quyền thay đổi ApplicationSet có thể ảnh hưởng đồng thời tới nhiều Application, destination và project. Quyền ghi vào dữ liệu generator cũng có thể làm thay đổi đầu ra dù người đó không sửa trực tiếp tài nguyên ApplicationSet.

Đặc biệt, nếu `project` được template từ dữ liệu bên ngoài, người kiểm soát dữ liệu có thể tác động tới project của Application được sinh. Tài liệu yêu cầu kiểm soát chặt nguồn dữ liệu và quyền quản lý ApplicationSet. [Bảo mật ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Trong ví dụ bài học, project được cố định là `catalog-team`. Điều đó giúp review ranh giới quyền, nhưng project vẫn phải có giới hạn phù hợp về repository, destination và loại tài nguyên.

Với môi trường xem trước từ PR, nội dung do người gửi PR kiểm soát không nên mặc nhiên có quyền quyết định project hoặc cluster đặc quyền. Quyền Git, Kubernetes RBAC, Argo CD RBAC và AppProject cần phản ánh cùng một mô hình phân quyền.

## 10. Cách quan sát đúng từng tầng

Trước khi cho thay đổi tác động tới hệ thống, có thể xem Application được sinh bằng CLI phù hợp phiên bản:

```bash
argocd appset generate ./catalog-environments.yaml
```

Lệnh này hỗ trợ sinh kết quả từ manifest ApplicationSet để kiểm tra; không chứng minh workload đã render hoặc triển khai thành công. Các generator cần nguồn ngoài vẫn phụ thuộc môi trường và cấu hình truy cập tương ứng. [Lệnh appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Sau khi ApplicationSet tồn tại, các lệnh quan sát có thể gồm:

```bash
kubectl -n argocd get applicationset catalog-environments -o yaml
kubectl -n argocd describe applicationset catalog-environments
kubectl -n argocd get applications -l appset=catalog-environments
kubectl -n argocd get application catalog-dev -o yaml
argocd app get catalog-dev
```

Selector `appset=catalog-environments` hoạt động vì ví dụ đã đặt label đó trong template; không phải label tự động bảo đảm xuất hiện ở mọi hệ thống.

Nếu cần logs và tên Deployment theo cấu hình thông dụng:

```bash
kubectl -n argocd logs deployment/argocd-applicationset-controller --since=10m
```

Namespace và tên workload có thể khác theo cách cài đặt. Với cấu hình ApplicationSet ngoài namespace mặc định, cần xem các tính năng và quyền đã được bật; không suy rằng tài nguyên ở namespace bất kỳ đều được controller theo dõi.

### Tách các loại lỗi

| Hiện tượng | Tầng nên kiểm tra trước |
| --- | --- |
| Không có Application đầu ra | Generator, template, tên, policy và status ApplicationSet |
| Có Application nhưng path/revision sai | Giá trị tham số và template sinh Application |
| Application có cấu hình đúng nhưng không sinh manifest | Source, credentials và repo-server |
| Manifest đúng nhưng không sync | Policy, quyền, sync operation và Kubernetes API |
| Workload đã sync nhưng không sẵn sàng | Tài nguyên Kubernetes và ứng dụng |
| Sửa Application con rồi bị thay lại | Nguồn template, policy và ignore rules |

Có `ignoreApplicationDifferences` để cho phép một số field không bị đối soát như thông thường. Nếu dùng cho thao tác tạm thời, phải giới hạn đúng field và hiểu tác động; không nên bỏ qua rộng chỉ để chỉnh Application con dễ hơn. [Kiểm soát sửa Application](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

## 11. Giới hạn của việc sinh Application

Sinh hàng loạt Application giúp chuẩn hóa khai báo, nhưng không tự tạo một quy trình phát hành có thứ tự giữa các môi trường. Nếu cùng bật auto-sync và thay revision chung, nhiều Application có thể tiến hành theo policy riêng. Muốn quảng bá dev rồi staging rồi production cần thiết kế kiểm soát tương ứng.

ApplicationSet cũng không thay thế Helm hoặc Kustomize. Nó template tài nguyên Application; Helm/Kustomize trong source của Application template hoặc biến đổi manifest workload. Có hai lần tạo cấu hình ở hai tầng khác nhau.

Nếu ApplicationSet controller tạm ngừng, các Application đã tồn tại vẫn do Application controller quản lý. Những thay đổi cần sinh hoặc cập nhật tập Application sẽ bị trì hoãn. Nếu Application controller gặp sự cố, tạo Application thành công vẫn chưa đủ để có workload mới.

## 12. Bài tập dự đoán thay đổi

Với ApplicationSet ví dụ, hãy phân tích:

1. Thêm phần tử `env: qa` nhưng repository chưa có overlay qa thì xảy ra ở những tầng nào?
2. Đổi `targetRevision` chung trong template ảnh hưởng tới bao nhiêu Application?
3. Tắt auto-sync trực tiếp ở Application con có bền vững không nếu template và policy đang quản lý field đó?
4. Đổi policy thành `create-update` có bảo đảm workload tồn tại sau mọi cách xóa ApplicationSet không?
5. Muốn dev và staging dùng revision khác nhau, dữ liệu generator và template cần biểu diễn khác biệt ở đâu?

Gợi ý: tạo Application và tạo manifest là hai bước; template chung có phạm vi ảnh hưởng tới mọi đầu ra liên quan; thay đổi trực tiếp có thể bị reconcile; policy xóa đầu ra khác owner reference/finalizer; revision có thể trở thành tham số theo từng môi trường khi được kiểm soát thích hợp.

Khi dùng ApplicationSet, hãy lần theo **nguồn dữ liệu → bộ tham số → Application được sinh → manifest workload → cluster**. Xác định đúng tầng sở hữu cấu hình giúp thay đổi bền vững và dự đoán được tác động khi tự động hóa trên nhiều môi trường.