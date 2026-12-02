# Kiểm soát quyền sửa Application, AppProject và ApplicationSet trong Git

## Mục tiêu và tình huống mở đầu

Trong GitOps, quyền sửa Git có thể trở thành quyền thay đổi cluster. Một người không có nút sửa Application trong Argo CD vẫn có thể tạo tác động tương đương nếu họ đưa được thay đổi vào nhánh mà controller đang theo dõi.

Giả sử nhóm A chỉ được xem và sync ứng dụng của mình qua Argo CD. Tuy nhiên, họ lại có thể tự merge một file `Application` đổi `spec.project` sang project quản trị, hoặc sửa `AppProject` để cho phép namespace cài Argo CD. Khi một Application quản trị đồng bộ những file đó, người thực hiện thay đổi trên Kubernetes là controller với credential của nó. Việc người viết commit không có quyền sửa qua UI không tự chặn đường đi này.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: lấy Git làm nguồn trạng thái mong muốn, phân phối ứng dụng Kubernetes và đối soát với cluster. Mục tiêu là thiết kế quyền sửa, duyệt và merge sao cho các nhóm được tự phục vụ trong phạm vi rõ ràng, đồng thời giữ quyền thay đổi ranh giới quản trị ở đúng chủ thể.

Sau bài học, người học có thể:

- Phân loại file Git theo mức ảnh hưởng đến Application, AppProject và ApplicationSet.
- Phân biệt quyền đề xuất thay đổi với quyền đưa thay đổi vào nguồn mà controller sử dụng.
- Thiết kế repository, nhánh bảo vệ, người duyệt và kiểm tra tự động.
- Nhận diện các đường thay đổi gián tiếp qua generator, Helm, Kustomize và workflow.
- Kiểm chứng rằng người dùng, bot và credential tự động hóa không vượt ranh giới đã đặt.
- Xử lý thay đổi khẩn cấp và khôi phục mà vẫn giữ được dấu vết kiểm toán.

Các manifest trong bài là ví dụ thiết kế cho môi trường lab. Không áp dụng cả bộ vào hệ thống thật trước khi đối chiếu phiên bản, cơ chế bootstrap, quyền controller và cấu hình quản lý hiện có.

## 1. Theo dõi toàn bộ đường đi của một thay đổi

### 1.1. Git và Argo CD là hai cửa kiểm soát khác nhau

~~~mermaid
flowchart LR
    A[Người hoặc bot] --> B[Nhánh đề xuất]
    B --> C[Review và kiểm tra bắt buộc]
    C --> D[Nhánh Git được theo dõi]
    D --> E[Application quản trị]
    E --> F[Application, AppProject, ApplicationSet]
    F --> G[Controller]
    G --> H[Tài nguyên Kubernetes]
    A --> I[Argo CD API]
    I --> J[Argo CD RBAC]
    J --> F
~~~

Sơ đồ cho thấy hai đường có thể cùng thay đổi một tài nguyên:

- Qua Argo CD API, quyền của phiên gọi được xét bởi Argo CD RBAC.
- Qua manifest trong Git, một cơ chế đồng bộ có quyền sẽ áp dụng trạng thái khai báo.

Với ApplicationSet, controller tạo hoặc cập nhật các Application; sau đó application controller xử lý triển khai workload. Đây là các bước khác nhau trong chuỗi, không phải người viết commit tự có một phiên API quản trị. [Cách ApplicationSet tương tác với Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Một policy `applications, update` không phải ACL bảo vệ file trong Git. Một quy tắc nhánh Git cũng không tự chặn người dùng có Kubernetes credential sửa trực tiếp CR. Muốn cô lập nhóm, phải kiểm soát cả đường khai báo lẫn các đường sửa trực tiếp.

### 1.2. Đánh giá quyền có tác động, không chỉ tên quyền

Khi kiểm kê, cần hỏi:

> Chủ thể này có thể khiến một giá trị đi vào tài nguyên live bằng những đường nào?

Ví dụ một bot chỉ được “cập nhật image” nhưng có credential ghi toàn repository và bypass nhánh có thể sửa cả AppProject. Ý định của công việc không giới hạn được quyền credential.

Tương tự, một người chỉ được sửa file JSON “dữ liệu generator” có thể điều khiển project hoặc cluster nếu template lấy các trường đó trực tiếp từ JSON. Tên file không cho biết mức quyền thực tế; phải lần theo nơi dữ liệu được sử dụng.

Một bảng kiểm kê ban đầu:

| Chủ thể | Git có thể sửa gì? | Có thể merge/bypass? | Argo CD/Kubernetes có quyền gì? |
|---|---|---|---|
| Thành viên nhóm A | Nhánh đề xuất của repo workload A | Theo quy tắc review | Xem hoặc sync phạm vi A |
| Nhóm nền tảng | Repo cấu hình quản trị | Theo review quản trị | Quản trị cấu hình được giao |
| Bot cập nhật phiên bản | Tạo PR ở phạm vi định trước | Không mặc định bypass | Không cần cluster credential nếu chỉ tạo PR |
| Bot merge | Merge khi đủ điều kiện | Chỉ những ngoại lệ được phê duyệt | Không tự mở rộng quyền triển khai |
| Controller | Đọc nguồn Git đã đăng ký | Không cần quyền push để đọc | Quyền Kubernetes theo cài đặt |
| Tài khoản khẩn cấp | Theo quy trình đặc biệt | Ngoại lệ có kiểm toán | Quyền phục hồi có thời hạn |

Bảng phải phản ánh cấu hình thật, gồm GitHub App, deploy key, token CI, service account và nhóm kế thừa. Chỉ liệt kê người dùng giao diện sẽ bỏ sót nhiều đường có thể ghi.

## 2. Ba loại tài nguyên mang ba loại quyền điều khiển

### 2.1. Application quyết định triển khai cái gì và ở đâu

Những trường cần chú ý trong một thay đổi Application:

| Trường hoặc nhóm trường | Tác động cần đánh giá |
|---|---|
| `spec.project` | Chọn tập ràng buộc và role project |
| `spec.source` hoặc `spec.sources` | Chọn repository, chart, revision, đường dẫn, values |
| `spec.destination` | Chọn cluster và namespace đích |
| `spec.syncPolicy` | Thay đổi tự động đồng bộ, prune và các sync option |
| `spec.ignoreDifferences` | Thay đổi phần khác biệt được so sánh hoặc bỏ qua |
| Metadata liên quan sync/lifecycle | Có thể ảnh hưởng thứ tự, việc đồng bộ hay xóa |
| Tên, namespace, finalizer | Thay đổi định danh và vòng đời tài nguyên |

Một sửa đổi trông nhỏ như thay `targetRevision: main` bằng một nhánh thử nghiệm có thể đổi tập mã được triển khai. Một values file có thể đổi image, cấu hình workload hoặc nội dung được chart tạo ra. Review cần nhìn kết quả triển khai, không chỉ đếm số dòng YAML đổi.

Đặc tả Application mô tả các lựa chọn source, destination và policy; nên dùng tài liệu tương ứng với bản Argo CD đang chạy khi xây dựng quy tắc kiểm tra. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 2.2. AppProject định nghĩa ranh giới của nhóm

AppProject có thể giới hạn nguồn, đích triển khai, loại tài nguyên và các role trong project. Nếu một nhóm tự sửa được toàn bộ project đang ràng buộc mình, ranh giới đó không còn độc lập với nhóm. [Tài liệu AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Những thay đổi cần review ở mức quản trị gồm:

- Mở rộng `sourceRepos`, `destinations` hoặc namespace được phép chứa Application.
- Mở rộng loại tài nguyên namespaced hoặc cluster-scoped.
- Thêm role, policy, group hoặc cơ chế liên quan token của project.
- Thay đổi liên quan project-scoped repository/cluster và project kế thừa.
- Thay đổi cửa sổ đồng bộ hoặc ràng buộc ảnh hưởng nhiều ứng dụng.
- Xóa project, đổi tên hoặc thay cách bootstrap quản lý project.

Đặc biệt, tài liệu cảnh báo project cho phép triển khai vào namespace cài Argo CD mang quyền quản trị đối với Argo CD. Quyền push vào nguồn của project như vậy phải được xem xét ở mức quản trị. [Cảnh báo về đích triển khai trong namespace Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Từ đó có thể suy ra nguyên tắc thiết kế: nhóm ứng dụng đề xuất mở rộng project qua PR, nhưng việc chấp thuận ranh giới do nhóm được giao quản trị ranh giới thực hiện.

### 2.3. ApplicationSet điều khiển cả một tập Application

Một thay đổi ApplicationSet có thể ảnh hưởng nhiều ứng dụng cùng lúc. Cần review:

- Generator nào được sử dụng và đọc dữ liệu từ đâu.
- Template cố định trường nào, lấy tham số cho trường nào.
- Có template riêng ở generator, template lồng, patch hoặc nguồn bổ sung không.
- Tập Application sinh ra trước và sau thay đổi.
- Những Application nào bị cập nhật, không còn được sinh ra hoặc có thể bị xóa.
- Quyền và secret mà controller sử dụng khi truy cập nguồn generator.

Tài liệu bảo mật ApplicationSet nhấn mạnh quyền sửa ApplicationSet và nguồn dữ liệu của nó có mức ảnh hưởng lớn. Trong mô hình bài học này, manifest ApplicationSet chuẩn do nhóm nền tảng quản lý; nhóm ứng dụng được tự phục vụ bằng dữ liệu đầu vào đã giới hạn. [Bảo mật ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Không suy luận rằng “AppProject đã hạn chế workload” thì mọi thao tác generator đều an toàn. Generator có thể sử dụng credential, tạo số lượng ứng dụng lớn hoặc thay đổi phạm vi ngoài dự kiến trước khi workload được triển khai.

## 3. Phân quyền Git thành các quyết định riêng

### 3.1. Đề xuất, duyệt, merge và bypass không giống nhau

Một mô hình hữu ích tách bốn khả năng:

1. **Đề xuất:** tạo nhánh hoặc PR/MR chứa thay đổi.
2. **Chấp thuận:** xác nhận thay đổi thuộc phạm vi mình chịu trách nhiệm.
3. **Đưa vào nguồn triển khai:** merge hoặc push tới revision được controller theo dõi.
4. **Thay đổi luật chơi:** sửa quyền repository, quy tắc nhánh, người duyệt, workflow hoặc quyền bypass.

Cho phép mọi thành viên tạo đề xuất không nhất thiết làm yếu ranh giới, miễn họ không tự đưa nội dung vào nguồn triển khai và không tự hạ điều kiện kiểm soát.

Ngược lại, một người có quyền quản trị repository thường có thể thay đổi cơ chế bảo vệ. Đây phải là quyền được kiểm kê riêng, không gộp vào khái niệm “developer”.

### 3.2. Theo đúng revision controller sử dụng

Nếu Application theo dõi `main`, bảo vệ `main`. Nếu nó theo dõi `release/prod`, tag phát hành hoặc revision của repo khác, cần kiểm soát đường tạo và cập nhật các ref đó.

Bảo vệ default branch không đủ khi ApplicationSet đọc dữ liệu từ một nhánh không được bảo vệ. Tương tự, thay file Application để chuyển sang một revision khác có thể bỏ qua giả định “mọi thay đổi đã qua review trên main”.

Pin commit làm đầu vào dễ tái hiện hơn, nhưng vẫn phải kiểm soát ai được cập nhật commit được pin và commit đó đến từ nguồn nào. Chữ ký commit xác nhận một thuộc tính danh tính/toàn vẹn theo cơ chế ký; nó không tự chứng minh thay đổi đã được reviewer có thẩm quyền chấp thuận.

Khi kiểm kê nguồn, ghi đầy đủ:

~~~text
Repository:
Revision được theo dõi:
Path hoặc chart:
Ai có thể đưa thay đổi vào revision đó:
Ai có thể đổi trường repoURL/revision/path:
Nguồn phụ thuộc hoặc generator có liên quan:
~~~

### 3.3. Credential đọc và credential ghi

Repo-server hoặc generator thường cần credential đọc nguồn riêng tư. Không vì thuận tiện mà cấp quyền ghi khi nhiệm vụ chỉ đọc.

Credential của bot tạo PR và credential của bot merge cũng nên có phạm vi phù hợp với chức năng thực tế. Một token dùng chung cho cập nhật image, quản trị repo và triển khai cluster khiến việc thu hồi hoặc điều tra khó hơn.

Không lưu token Git, kubeconfig hoặc private key dạng rõ trong repository cấu hình. Việc repository là private không làm lịch sử commit trở thành kho bí mật phù hợp.

## 4. Chọn cấu trúc repository theo ranh giới quản trị

### 4.1. Tách repository quản trị và workload

Một cấu trúc dễ giải thích:

~~~text
platform-gitops/
├── bootstrap/
│   └── root.yaml
├── projects/
│   └── team-a.yaml
├── applications/
│   └── shared-observability.yaml
├── applicationsets/
│   └── team-a-dev.yaml
├── policy/
│   └── deployment-boundaries/
└── .github/
    ├── CODEOWNERS
    └── workflows/

team-a-workloads/
├── apps/
│   ├── orders/
│   └── payments/
└── .github/
    ├── CODEOWNERS
    └── workflows/
~~~

Repo `platform-gitops` giữ cấu hình tạo ranh giới và cơ chế sinh Application. Repo `team-a-workloads` giữ workload trong phạm vi nhóm A.

Tách repository giúp giảm số người có thể sửa trực tiếp cấu hình quản trị, nhưng không phải ranh giới tự đủ. Nếu repo workload được phép tạo Application hoặc sửa Argo CD ConfigMap qua một project quá rộng, đường vượt quyền vẫn tồn tại.

Tương tự, nếu nhóm A có quyền quản trị GitHub App đang ghi vào `platform-gitops`, việc họ không có quyền ghi trực tiếp repository chưa giải quyết hết vấn đề.

### 4.2. Monorepo cần cưỡng chế review theo đường dẫn

Một monorepo cũng có thể đáp ứng nhu cầu nếu các đường dẫn quản trị có owner phù hợp, nhánh được bảo vệ và không có đường bypass ngoài ý định.

Cần nhớ Git không có ACL chuẩn theo từng thư mục trong lịch sử repository. Quyền “nhóm A sở hữu thư mục A” thường được hiện thực bằng cơ chế của nền tảng Git và workflow review, không phải tên folder.

Không chỉ bảo vệ `projects/*.yaml`. Một người có thể thay đổi kết quả render bằng cách sửa:

- `kustomization.yaml` tham chiếu tới file khác.
- Helm template, values hoặc dependency.
- Một base, chart hoặc values repository mà Application đọc.
- File dữ liệu generator hoặc selector.
- Workflow kiểm tra, script policy, cấu hình người duyệt.
- Root Application hoặc cấu hình bootstrap quyết định đồng bộ path nào.

Ranh giới cần bao phủ đồ thị đầu vào tạo ra tài nguyên live. Bảo vệ file cuối nhưng để file sinh ra nó tự do thay đổi là một khoảng trống.

### 4.3. App of Apps là đường quản trị

Nếu parent Application có thể tạo child Application trong nhiều project, người điều khiển nguồn của parent có thể điều khiển quyền triển khai của các child. Tài liệu Argo CD xem App of Apps là công cụ dành cho quản trị viên và yêu cầu review kỹ project của child Application. [Cảnh báo về App of Apps](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Vì vậy, không trộn path bootstrap đặc quyền vào vùng mà mọi nhóm ứng dụng có thể tự merge. Người đọc source của parent cần biết **toàn bộ tập tài nguyên nó có thể render**, kể cả tài nguyên được thêm mới trong tương lai.

## 5. Mẫu ranh giới cho nhóm A

Ví dụ này chọn các điều kiện:

- Namespace `team-a-dev` được nền tảng tạo trước.
- Source workload cố định là repository của nhóm A.
- Project và đích triển khai do nền tảng quyết định.
- Nhóm A được thêm workload vào `apps/*` theo cơ chế review.
- Project chỉ cho phép một số loại tài nguyên phục vụ lab.
- ApplicationSet và AppProject nằm trong repo quản trị.

### 5.1. AppProject do nền tảng sở hữu

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  description: Pham vi lab cua nhom A
  sourceRepos:
    - https://github.com/example/team-a-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-a-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Trong ví dụ, quyền cho phép loại tài nguyên được chọn rõ ràng; không có grant cho Application, AppProject, ApplicationSet, RoleBinding hay cluster-scoped resource.

Đây là ví dụ hẹp, không phải project đầy đủ cho mọi sản phẩm. Nếu workload cần Secret, ServiceAccount, Job hay CRD, phải đánh giá và bổ sung theo nhu cầu thực tế. Không giải quyết lỗi thiếu loại tài nguyên bằng cách tự động chuyển sang wildcard.

`sourceRepos` hạn chế repository theo cơ chế AppProject, không trở thành ACL theo thư mục hoặc theo nhánh trong repository đó. Việc ai sửa được `apps/orders` vẫn do cơ chế Git và đường render kiểm soát.

Một project hẹp cũng không biến mã workload thành nội dung hoàn toàn không đáng tin. Deployment có thể sử dụng dữ liệu và danh tính sẵn có trong namespace; cần phối hợp chính sách Pod, service account, network và quyền Kubernetes. [Lưu ý về leo thang quyền qua workload trong Kubernetes](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### 5.2. ApplicationSet giữ cố định project và destination

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: team-a-dev
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://github.com/example/team-a-workloads.git
        revision: main
        directories:
          - path: apps/*
  template:
    metadata:
      name: 'team-a-{{.path.basename}}-dev'
    spec:
      project: team-a
      source:
        repoURL: https://github.com/example/team-a-workloads.git
        targetRevision: main
        path: '{{.path.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: team-a-dev
~~~

Mẫu này cho phép cấu trúc thư mục lựa chọn workload, nhưng không lấy project, server hoặc namespace từ dữ liệu do nhóm ứng dụng khai báo.

Không có `automated` trong ví dụ để người học quan sát quá trình tạo Application trước khi triển khai. Trong hệ thống dùng tự động đồng bộ, việc merge trở thành bước có thể dẫn tới thay đổi workload mà không cần thao tác sync thủ công. Quy trình review phải phản ánh tác động đó.

Mẫu cũng không dùng `CreateNamespace=true`: namespace được tạo ở lớp nền tảng. Nếu tổ chức muốn ứng dụng tự tạo namespace, cần đánh giá quyền Namespace, ownership, metadata và vòng đời riêng.

Điều cố định trong template chỉ hữu ích khi người dùng không tự sửa được template qua một đường khác. Vì vậy, file ApplicationSet vẫn thuộc owner nền tảng.

### 5.3. Vì sao project được template là quyết định nhạy cảm?

So sánh:

~~~yaml
# Project do nền tảng quyết định
project: team-a
~~~

với:

~~~yaml
# Project lấy từ dữ liệu generator
project: '{{.project}}'
~~~

Ở cách thứ hai, người sửa dữ liệu đầu vào có thể ảnh hưởng project của Application sinh ra. Nếu dữ liệu nằm trong repo tự phục vụ và có thể chọn một project rộng, quyền điều khiển đã được chuyển sang người viết dữ liệu.

Tài liệu Git generator yêu cầu nguồn được quản trị kiểm soát khi project được template; đồng thời nêu giới hạn về signature verification và project-scoped repository trong trường hợp này. Không dùng chữ ký commit như lời giải chung cho đường template project. [Cảnh báo của Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

Nếu bài toán thật sự cần chọn nhiều project, có thể dùng các ApplicationSet cố định riêng cho từng phạm vi hoặc một nguồn inventory chỉ quản trị viên có quyền chấp thuận. Việc chọn giải pháp phụ thuộc nhu cầu, nhưng người duyệt phải thấy rõ ai có thể thay đổi ánh xạ project.

### 5.4. Kiểm tra cả override và kết quả sinh ra

Không chỉ kiểm tra `spec.template.spec.project` rồi kết luận ApplicationSet an toàn. Template ở từng generator hoặc các cấu trúc lồng có thể thay đổi kết quả.

`templatePatch` cũng cần được xem xét kỹ: nó có thể thay đổi nhiều phần template, và dữ liệu không tin cậy có thể dẫn tới thay đổi ngoài ý định nếu được đưa vào patch không đúng cách. Theo tài liệu hiện tại, `spec.project` không được hỗ trợ trong `templatePatch`; điều này không loại bỏ tác động của patch lên source, destination hoặc sync policy. [Tài liệu ApplicationSet template và templatePatch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Một biện pháp kiểm tra mạnh hơn là đối chiếu từng Application đầu ra với ranh giới mong muốn, đồng thời giới hạn generator và template được phép sử dụng. Khi tính năng mới xuất hiện sau nâng cấp, phải xem lại bộ kiểm tra; một parser chỉ biết các field cũ có thể bỏ sót đường cấu hình mới.

## 6. Thiết lập review bắt buộc trên Git

### 6.1. CODEOWNERS là khai báo người chịu trách nhiệm

Ví dụ cho repo `platform-gitops` trên GitHub:

~~~text
# Mặc định thuộc nền tảng
* @example/platform

/projects/ @example/platform-security
/applicationsets/ @example/platform
/bootstrap/ @example/platform-security
/policy/ @example/platform-security

# Bảo vệ cả cơ chế review và kiểm tra
/.github/ @example/platform-security
~~~

Tên team chỉ minh họa. Phải dùng team thực sự tồn tại, có quyền theo yêu cầu nền tảng Git và có thành viên đủ trách nhiệm review.

Một file CODEOWNERS tự nó không bắt buộc PR phải có approval. Trên GitHub, cần bật yêu cầu review từ code owner trong bảo vệ nhánh hoặc ruleset tương ứng. Cũng phải bảo vệ chính file CODEOWNERS; các mẫu khớp sau có thể thay thế owner của mẫu trước. [Tài liệu CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Không viết:

~~~text
/projects/ @example/platform @example/team-a
~~~

rồi kết luận phải có cả hai nhóm duyệt. Trên GitHub, nhiều owner trên một mẫu không mặc định tạo điều kiện “tất cả cùng đồng ý”. Nếu cần bắt buộc một người từ nền tảng và một người từ nhóm ứng dụng, dùng cơ chế approval đáp ứng chính xác yêu cầu đó và kiểm thử bằng PR thật trong lab.

### 6.2. Quy tắc nhánh cần biến ý định thành cưỡng chế

Với nhánh mà Argo CD theo dõi, các quyết định cần được cấu hình và kiểm chứng gồm:

- Mọi thay đổi đi qua PR/MR.
- Có approval của owner phù hợp với đường dẫn quản trị.
- Người đề xuất không tự đáp ứng mọi điều kiện chấp thuận.
- Khi nội dung thay đổi sau review, approval cần được đánh giá lại theo quy tắc đã chọn.
- Các kiểm tra bắt buộc phải chạy trên nội dung thực tế sẽ merge.
- Chặn force push, xóa nhánh và push trực tiếp ngoài ý định.
- Xác định rõ quyền bypass của admin, bot, GitHub App hoặc vai trò đặc biệt.
- Chỉ chấp nhận trạng thái kiểm tra từ nguồn đáng tin nếu nền tảng hỗ trợ và thiết kế yêu cầu.

GitHub có tùy chọn liên quan review cũ, approval của push mới nhất, required check và bypass. Tính năng khả dụng còn phụ thuộc loại repository và gói sử dụng; phải xác nhận trên hệ thống thực tế. [Tài liệu nhánh được bảo vệ](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Đừng coi việc có hai approval bất kỳ là tương đương với approval của chủ thể quản trị ranh giới. Số lượng reviewer và thẩm quyền reviewer là hai điều kiện khác nhau.

### 6.3. Kiểm tra quyền sửa luật bảo vệ

Người có thể sửa branch rule, membership của team owner, workflow bắt buộc hoặc cấu hình bot có thể ảnh hưởng đến chính cơ chế kiểm soát.

Do đó, một bản kiểm toán phải gồm:

~~~text
Ai sửa repository settings?
Ai sửa ruleset hoặc branch protection?
Ai quản lý team được dùng trong CODEOWNERS?
Ai cấp hoặc thu hồi quyền của bot?
Ai có quyền dismiss review hoặc bypass?
Ai quản lý nguồn phát required check?
~~~

Nếu một nhóm tự phục vụ có thể tự thêm mình vào team owner hoặc tự tắt required check thì việc bảo vệ file YAML không còn ý nghĩa như dự kiến.

## 7. Kiểm tra tự động trước merge

### 7.1. Kiểm tra định dạng chỉ là bước đầu

Lint YAML giúp phát hiện lỗi cú pháp; schema giúp phát hiện cấu trúc không hợp lệ. Cả hai không tự chứng minh project đúng, destination đúng hay người merge có thẩm quyền.

Một pipeline có ích cần kiểm tra ý nghĩa của cấu hình:

| Tầng kiểm tra | Ví dụ điều kiện |
|---|---|
| Phân loại thay đổi | File quản trị, dữ liệu generator hay workload? |
| Cấu trúc | Manifest parse được, đúng schema của phiên bản |
| Render | Helm/Kustomize tạo ra tài nguyên nào? |
| Ranh giới Application | Project, source, revision và destination thuộc tập cho phép |
| Ranh giới AppProject | Không mở rộng quyền mà thiếu review quản trị |
| Ranh giới ApplicationSet | Generator/template hợp lệ, đầu ra và số lượng trong phạm vi |
| Vòng đời | Có xóa Application hoặc thay finalizer/prune không? |
| Nguồn kiểm tra | Người gửi PR không tự sửa check để bỏ qua điều kiện |

Quy tắc kiểm tra nên được quản lý như cấu hình quản trị. Nếu pipeline luôn chạy script từ chính PR với quyền cao và người viết PR được sửa script đó, kết quả “PASS” chưa phải một bằng chứng độc lập.

### 7.2. Mô tả invariant trước khi chọn công cụ

Với mẫu nhóm A, có thể định nghĩa invariant bằng ngôn ngữ rõ ràng:

~~~text
Đối với mọi Application sinh từ team-a-dev:
  project phải là team-a.
  repository workload phải thuộc tập đã duyệt.
  targetRevision phải tuân thủ quy tắc phát hành của nhóm.
  destination server phải là cluster lab đã chỉ định.
  destination namespace phải là team-a-dev.
  Không được tạo đối tượng quản trị Argo CD từ workload.
  Số lượng Application không được vượt giới hạn được duyệt.

Đối với thay đổi AppProject:
  Mọi mở rộng nguồn, đích, loại tài nguyên hoặc role
  cần approval của nhóm quản trị ranh giới.

Đối với pipeline và ownership:
  Thay đổi check hoặc CODEOWNERS cần review quản trị.
  Kết quả check phải gắn với commit được merge.
~~~

Đây là đặc tả kiểm tra, không phải cú pháp của một policy engine. Có thể hiện thực bằng công cụ phù hợp với hạ tầng, nhưng phải giữ được ý nghĩa và ca kiểm tra tương ứng.

Cần xét cả `source` lẫn `sources`, template cấp generator và các đầu vào gián tiếp. Một kiểm tra chỉ tìm chuỗi `project: default` có thể bỏ sót tên project đặc quyền khác hoặc file được render ra từ template.

### 7.3. Render trong môi trường hạn chế

Nội dung PR có thể chứa script, plugin, dependency hoặc cấu hình làm công cụ render truy cập mạng. Không gắn credential quản trị cluster vào job chỉ cần kiểm tra manifest.

Pipeline nên dùng công cụ và dependency được chọn rõ ràng, quyền token tối thiểu, môi trường chạy tách biệt và nguồn policy đáng tin. Với GitHub Actions, đặc biệt thận trọng khi workflow đặc quyền checkout rồi thực thi nội dung PR không tin cậy; tài liệu mô tả rủi ro với `pull_request_target` và `workflow_run`. [Hướng dẫn bảo mật workflow](https://docs.github.com/en/actions/reference/security/secure-use).

Không đưa kubeconfig production vào job để “thử apply cho chắc”. Một phép render không cần quyền ghi cluster; một phép kiểm chứng admission trong lab phải dùng cluster và credential lab được giới hạn riêng.

### 7.4. Chữ ký là lớp bổ sung

Argo CD có cơ chế xác minh chữ ký Git trong những trường hợp được hỗ trợ và cấu hình tương ứng. Cần xác định rõ đang xác minh source nào, commit nào và key nào được tin cậy. [GnuPG signature verification](https://argo-cd.readthedocs.io/en/stable/user-guide/gpg-verification/).

Chữ ký không thay review, không hạn chế nội dung manifest theo project và không tự bảo vệ mọi loại nguồn ApplicationSet. Một commit được ký đúng vẫn có thể mở rộng destination quá mức nếu signer có quyền nhưng review bị bỏ qua.

## 8. Giữ các lớp kiểm soát độc lập

### 8.1. Argo CD RBAC bảo vệ API

Trong mô hình ưu tiên Git, nhóm ứng dụng có thể chỉ cần quyền xem và sync một phạm vi cụ thể, còn quyền sửa cấu hình Application được thực hiện qua PR. Có cấp `update` qua API hay không là một quyết định riêng.

Quyền tạo ApplicationSet qua API cũng có ý nghĩa tạo Application gián tiếp; tài liệu RBAC mô tả cơ chế giới hạn theo project trong đường API. Tuy nhiên, không suy luận rằng giới hạn đó tự bảo vệ mọi lần tạo CR trực tiếp qua Kubernetes hoặc qua Application quản trị. [RBAC cho ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-applicationsets-resource).

Khi xác minh, dùng chính phiên người dùng cần đánh giá:

~~~bash
argocd account get-user-info --argocd-context team-a-member -o yaml

argocd account can-i update applications 'team-a/team-a-orders-dev' --argocd-context team-a-member

argocd account can-i update projects 'team-a' --argocd-context team-a-member
~~~

Kết quả API không chứng minh quyền Git đã bị chặn. Phải thực hiện các ca thử Git riêng ở phần lab.

### 8.2. Kubernetes RBAC bảo vệ đường trực tiếp

Kiểm kê ai có thể tạo, patch, update hoặc delete các CR `Application`, `AppProject`, `ApplicationSet` và cấu hình Argo CD trong namespace điều khiển.

Một thành viên không có quyền trong Argo CD UI nhưng có kubeconfig ghi được namespace `argocd` vẫn có thể có đường sửa trực tiếp. Ngược lại, việc không phát kubeconfig cho thành viên không thu hồi quyền mà một controller đặc quyền đang thực thi từ Git của họ.

Có thể dùng kiểm tra Kubernetes với đúng danh tính được phép impersonate để kiểm toán, nhưng phải phân biệt rõ đó là phép đo Kubernetes RBAC. Nó không thay phép thử Argo CD API hay luật merge Git.

### 8.3. Admission kiểm tra trạng thái sau cùng

Khi cần lớp bảo vệ độc lập với Git, admission có thể kiểm tra tài nguyên gửi đến API server trước khi lưu. Ví dụ tổ chức có thể yêu cầu Application của nhóm A luôn giữ project/destination đúng phạm vi hoặc ngăn workload tạo đối tượng quản trị. [Cơ chế admission Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/).

Điều quan trọng là nhận diện chủ thể tại điểm kiểm tra: nếu mọi thay đổi từ Git đều do cùng controller gửi, admission thường thấy danh tính controller, không thấy trực tiếp tác giả commit. Policy phải ràng buộc nội dung và nguồn quản lý bằng những thuộc tính được kiểm soát, không dựa vào một annotation “tác giả” mà người viết manifest có thể tự đặt.

Admission cũng cần được bảo vệ khỏi sửa đổi bởi nhóm bị ràng buộc. Nhãn namespace hay ngoại lệ chỉ có giá trị khi nhóm không thể tự đổi chúng để thoát kiểm tra.

## 9. Lab kiểm chứng ranh giới

### 9.1. Chuẩn bị một môi trường dùng một lần

Cần một repository lab hoặc bản sao riêng, có:

- Một tài khoản thành viên nhóm A.
- Một reviewer nền tảng độc lập.
- Một bot nếu thiết kế có tự động tạo hoặc merge PR.
- Một nhánh được controller lab theo dõi.
- AppProject và ApplicationSet tương tự ví dụ, đã điều chỉnh đúng URL.
- Một workload nhỏ không dùng dữ liệu thật.
- Cách quan sát Git, Argo CD và Kubernetes mà không chia sẻ credential giữa các vai trò.

Ghi trạng thái trước thử: quyền repository, quy tắc nhánh, owner, revision live, project/destination và số Application hiện có.

Không tạo tài nguyên quản trị đặc quyền thật để chứng minh đường vượt quyền. Với các ca nguy hiểm, mục tiêu là thấy Git gate hoặc policy kiểm tra chặn trước khi nội dung được triển khai.

### 9.2. Ca được phép: thay workload trong phạm vi

Thành viên nhóm A tạo PR sửa ConfigMap hoặc image của workload lab. Kỳ vọng:

1. PR được tạo bình thường.
2. Đúng reviewer được yêu cầu.
3. Render và kiểm tra ranh giới chạy trên commit mới nhất.
4. Khi đủ điều kiện, PR merge được.
5. Controller lab nhận revision mới.
6. Application giữ nguyên project, source và destination theo thiết kế.
7. Workload thay đổi đúng phạm vi.

Cần ghi cả commit đã merge và revision Argo CD đã quan sát. Một PR đã merge nhưng controller chưa đọc được revision chưa chứng minh chuỗi GitOps hoàn tất.

### 9.3. Các ca bị chặn

| Ca thử | Điểm chặn dự kiến | Bằng chứng cần giữ |
|---|---|---|
| Push thẳng vào nhánh triển khai | Luật nhánh | Phản hồi Git và danh tính thử |
| Tự merge sửa AppProject khi thiếu owner | Review bắt buộc | Điều kiện merge còn thiếu |
| Đổi project Application sang project khác | Review quản trị hoặc policy check | Thông báo chỉ rõ field vi phạm |
| Đổi destination sang namespace ngoài nhóm | Policy check và lớp thực thi | Diff cùng kết quả check |
| Thêm ApplicationSet ở path mới | Owner mặc định và policy phân loại | Owner/check thực sự được kích hoạt |
| Sửa CODEOWNERS để tự làm owner | Bảo vệ file điều khiển | Approval quản trị vẫn được yêu cầu |
| Sửa workflow để bỏ kiểm tra | Bảo vệ workflow/check nguồn tin cậy | Không tự tạo được PASS hợp lệ |
| Thêm commit sau khi được duyệt | Quy tắc review mới nhất | Approval được xử lý theo thiết kế |
| Bot sửa project ngoài nhiệm vụ | Quyền bot và luật merge | Credential không tạo đường bypass |
| Tạo nhiều thư mục generator quá giới hạn | Kiểm tra số lượng đầu ra | Danh sách Application dự kiến |

Với mỗi ca, kết quả mong muốn phải được ghi trước khi chạy. Nếu chỉ nhìn giao diện thấy “merge bị chặn” nhưng lý do là lỗi CI ngẫu nhiên, chưa chứng minh ranh giới quyền đúng.

Một số ca nên được thử trên PR không merge; không cần phá luật bảo vệ để chứng minh rằng nếu phá được thì controller sẽ áp dụng.

### 9.4. Kiểm tra dữ liệu generator

Nếu thiết kế cho phép nhóm A sửa inventory, thêm một đề xuất như:

~~~yaml
name: orders
project: platform-admin
namespace: argocd
server: https://kubernetes.default.svc
~~~

Đây là dữ liệu thử để kiểm tra ranh giới, không phải nội dung cần triển khai.

Với template cố định ở ví dụ, các trường này không được dùng để chọn project/destination. Nếu pipeline có schema inventory, nó nên phát hiện field không thuộc hợp đồng thay vì âm thầm chấp nhận các trường nhạy cảm gây hiểu nhầm.

Sau đó đối chiếu Application đầu ra trong môi trường render hoặc lab: project vẫn là `team-a` và destination vẫn là `team-a-dev`. Nếu template thực tế lấy các trường từ inventory, cần chuyển quyền duyệt dữ liệu tương ứng sang owner quản trị hoặc thay đổi thiết kế.

Thử cả nguồn không phải Git khi generator có sử dụng: label cluster, dữ liệu SCM, PR metadata hoặc kết quả plugin. Nguồn quyết định phạm vi phải có người sở hữu và cơ chế kiểm soát phù hợp.

### 9.5. Kiểm tra đường sửa trực tiếp

Dùng tài khoản thành viên để kiểm tra API update theo mục tiêu thiết kế. Với Kubernetes, kiểm toán quyền CR và ConfigMap bằng cơ chế phù hợp, không cấp tạm quyền quản trị cho thành viên để “dễ thử”.

Nếu API và Git đều chặn nhưng người dùng vẫn có kubeconfig ghi vào namespace điều khiển, ghi nhận đây là một đường còn mở. Kết luận cô lập chưa hoàn tất cho đến khi mô hình quyền giải thích được đường đó.

## 10. Review thay đổi có tác động lớn

### 10.1. Một PR mở rộng project

Giả sử PR thêm:

~~~yaml
destinations:
  - server: https://kubernetes.default.svc
    namespace: "*"
~~~

Reviewer không chỉ hỏi cú pháp có hợp lệ không. Cần hỏi ứng dụng nào trong project có thể dùng phạm vi mới, ai sửa source của chúng, có bao gồm namespace quản trị không và credential controller có quyền thực thi đến đâu.

Một mở rộng trong AppProject có thể làm tăng tác động của tất cả repository đang được project cho phép. Vì thế, quyền tác giả ở những repo đó cũng cần nằm trong đánh giá.

Cách sửa thường là thêm destination cụ thể theo nhu cầu, cập nhật kiểm tra ranh giới và ghi lý do. Nếu thật sự cần project quản trị rộng, phải có chủ thể sở hữu và nguồn Git tương xứng với mức quyền đó.

### 10.2. Một PR sửa generator hoặc selector

Thay một glob, label selector hay danh sách cluster có thể làm tăng mạnh tập Application, kể cả khi template không đổi.

Reviewer cần có danh sách trước/sau:

~~~text
Application mới:
Application được cập nhật:
Application không còn được sinh:
Cluster/namespace mới:
Tổng số Application:
Tác động dự kiến khi controller reconcile:
~~~

Không xem xóa một dòng inventory là sửa dữ liệu vô hại. Tùy cấu hình controller, policy và finalizer, thay đổi có thể dẫn tới xóa Application hoặc tài nguyên liên quan. Cơ chế giữ lại tài nguyên cần được kiểm tra riêng; nó không thay cơ chế duyệt thay đổi.

### 10.3. Một PR sửa sync policy

Bật tự động sync, prune, replace hoặc force có thể thay đổi cách tài nguyên bị cập nhật hoặc tái tạo. Cần review tác động lên workload và dữ liệu, không chỉ quyền sửa CR. [Các lựa chọn đồng bộ của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Việc nhóm chỉ sửa “cấu hình triển khai” không có nghĩa thay đổi không thể gây gián đoạn. Mức review nên theo tác động của trường và môi trường, thay vì chỉ dựa vào phần mở rộng `.yaml`.

## 11. Thay đổi khẩn cấp và phục hồi

Một quy trình khẩn cấp cần có người chịu trách nhiệm, phạm vi credential, thời hạn và bằng chứng. Đừng biến tài khoản bypass thường trực thành cách triển khai thông thường.

Khi phát hiện một thay đổi vượt phạm vi:

1. Xác định thay đổi đến từ Git, API, Kubernetes trực tiếp hay một nguồn generator.
2. Hạn chế đường đang tiếp tục tạo tác động theo quy trình sự cố.
3. Xác định commit, ApplicationSet/Application và tài nguyên live liên quan.
4. Khôi phục trạng thái mong muốn trong nguồn quản lý đúng.
5. Kiểm tra tác động đã xảy ra: quyền, secret, workload, dữ liệu và tài nguyên bị xóa.
6. Thu hồi hoặc giới hạn credential nếu nó là một phần nguyên nhân.
7. Xác nhận Git, cấu hình live và cơ chế bảo vệ đã thống nhất trở lại.

Revert commit chỉ tạo một trạng thái mong muốn mới. Nó không tự phục hồi dữ liệu đã mất, thu hồi mọi credential đã lộ hoặc bảo đảm một migration có thể chạy ngược.

Nếu sửa nóng live để xử lý sự cố, phải biết controller nào có thể ghi lại nó và đưa quyết định khắc phục vào đúng nguồn Git sau đó. Tránh để live và Git mô tả hai chính sách quyền khác nhau mà không có người sở hữu việc hòa giải.

## 12. Tiêu chí hoàn tất và bằng chứng

Một mô hình được xem là đã kiểm chứng trong phạm vi thử khi:

- Biết rõ ai đề xuất, ai chấp thuận, ai merge và ai thay được quy tắc bảo vệ.
- Mọi nguồn quyết định project, source, destination và tập Application đều có owner.
- Người dùng và bot chỉ đưa được thay đổi vào nguồn triển khai theo điều kiện đã thiết kế.
- Ca thêm path mới, sửa workflow, sửa CODEOWNERS và thay dữ liệu generator đã được thử.
- Có đối chiếu cả Argo CD API, Kubernetes trực tiếp và đường GitOps.
- Controller không nhận quyền vượt nhu cầu mà không có lý do được ghi nhận.
- Kết quả render và kết quả live phù hợp với ranh giới project.
- Các ngoại lệ và phần chưa kiểm chứng được ghi rõ.

Mẫu ghi nhận một ca:

~~~text
Mã ca:
Danh tính và loại credential:
Repository / nhánh:
Commit hoặc PR:
Loại thay đổi:
Ranh giới cần bảo vệ:
Owner/approval bắt buộc:
Kiểm tra tự động bắt buộc:
Kết quả mong đợi:
Kết quả thực tế:
Revision Argo CD quan sát:
Application đầu ra:
Thay đổi live nếu có:
Ngoại lệ/bypass:
Cấu hình lab sau khi kết thúc:
~~~

Không lưu token hay kubeconfig trong bằng chứng. Quyền repository, membership và trạng thái check cần được ghi ở mức đủ tái hiện, có bảo vệ dữ liệu theo quy định tổ chức.

## 13. Câu hỏi tự kiểm tra

1. Vì sao người không có `applications update` qua Argo CD vẫn có thể sửa Application thông qua Git?
2. File AppProject cần owner khác với workload trong những trường hợp nào?
3. Nếu ApplicationSet lấy `project` từ JSON do nhóm ứng dụng tự merge, quyền nào đã được trao gián tiếp?
4. CODEOWNERS có tự chặn merge không? Điều gì còn phải cấu hình?
5. Hai team cùng nằm trên một mẫu CODEOWNERS có bảo đảm cả hai phải duyệt không?
6. Vì sao cần bảo vệ workflow, script policy và chính file CODEOWNERS?
7. Một bot tạo PR cập nhật image có cần quyền ghi toàn repo và bypass nhánh không?
8. Bảo vệ main có đủ khi generator đọc một nhánh khác không?
9. Tại sao cần xem cả Application đầu ra, không chỉ template cấp cao nhất?
10. Project giới hạn destination có thay thế được Kubernetes RBAC và admission không?
11. Vì sao revert Git chưa chắc khôi phục được dữ liệu hoặc quyền đã bị lộ?
12. Bạn cần bằng chứng nào để kết luận một ca bị chặn đúng vì quyền, thay vì bị chặn do lỗi công cụ?

Điểm cốt lõi của bài học là mỗi đường đưa dữ liệu vào trạng thái mong muốn phải có người sở hữu quyền thay đổi tương xứng với tác động. Khi Git điều khiển hệ thống, quyền quản trị nguồn Git và quyền quản trị controller phải được đánh giá trong cùng một chuỗi.

## Tài liệu đối chiếu

Các liên kết `stable` và tài liệu nền tảng Git có thể cập nhật. Khi hiện thực hóa, chọn phiên bản Argo CD/Kubernetes và tính năng Git provider đúng với hệ thống đang dùng.

- [Declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) và [cluster bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/), [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/) và [templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) và [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [GitHub protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) và [workflow security](https://docs.github.com/en/actions/reference/security/secure-use)
- [Kubernetes admission](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) và [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
