# Lựa chọn một Argo CD dùng chung hoặc nhiều instance theo ranh giới tin cậy

Một Argo CD dùng chung có thể phục vụ nhiều đội khi các đội chấp nhận cùng một miền quản trị nền tảng và được phân quyền rõ qua AppProject, RBAC cùng quyền Kubernetes. Nhiều instance phù hợp khi cần tách quyền quản trị control plane, credentials, công cụ render, chu kỳ nâng cấp hoặc phạm vi ảnh hưởng giữa những miền không thể cùng đặt niềm tin vào một bản cài.

Đơn vị để quyết định không nhất thiết là “một đội”, “một cluster” hay “một Application”. Đó là **ranh giới tin cậy và vận hành**: những ai được phép tác động đến cấu hình, credentials và khả năng triển khai của nhau; sự cố nào được chấp nhận ảnh hưởng đồng thời; ai chịu trách nhiệm khôi phục.

Bài này xây dựng các tiêu chí lựa chọn, chỉ ra những ranh giới không được tạo ra chỉ bằng namespace, rồi thực hành thiết kế cho nhiều nhóm mà không triển khai thêm control plane.

## 1. Bắt đầu bằng những quyền có thể ảnh hưởng lẫn nhau

Một bản cài Argo CD xử lý nhiều thành phần liên quan đến triển khai: người dùng/nhóm, Application, AppProject, repository, kết quả render, cluster credentials và các controller. Hai đội dùng chung bản cài có thể được tách quyền API nhưng vẫn phụ thuộc cùng người quản trị và các thành phần đó.

Hãy hỏi cụ thể:

| Câu hỏi | Vì sao quan trọng? |
|---|---|
| Ai được sửa `argocd-cm`, `argocd-rbac-cm`, AppProject hoặc workload của Argo CD? | Những quyền này có thể thay đổi hành vi và phạm vi triển khai của cả bản cài |
| Ai được quản lý repository/cluster credentials? | Credentials quyết định nguồn và destination mà hệ thống thực sự truy cập được |
| Ai được cài Config Management Plugin hoặc đổi công cụ render? | Đây là thay đổi mã/công cụ thực thi trong quy trình tạo manifest |
| Ai có quyền ghi vào repository được tin cậy? | Nội dung Git có thể trở thành thay đổi ở cluster |
| Ai đọc logs, backup và thông tin vận hành? | Ranh giới dữ liệu vận hành cũng phải phù hợp nhu cầu của các đội |
| Sự cố nâng cấp hoặc hết tài nguyên được phép ảnh hưởng những ứng dụng nào? | Định nghĩa phạm vi sự cố cần cô lập |

Ranh giới tin cậy không đồng nghĩa các đội có ý xấu. Một đội có thể được tin cậy sửa ứng dụng của họ nhưng không được phép thay policy triển khai hoặc plugin của đội khác. Cũng có thể hai đội tin cùng platform team, nhưng yêu cầu nâng cấp hoặc khôi phục độc lập.

Kubernetes mô tả multi-tenancy như một phổ các mức cô lập, kết hợp kiểm soát control plane và data plane theo nhu cầu; không có một nhãn “multi-tenant” bảo đảm mọi mức cách ly. [Kubernetes: Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

## 2. Mô hình một instance dùng chung

```mermaid
flowchart TD
    P[Platform team quản trị control plane] --> A[Argo CD dùng chung]
    G1[Đội Alpha và repository Alpha] --> A
    G2[Đội Beta và repository Beta] --> A
    A --> J1[AppProject Alpha]
    A --> J2[AppProject Beta]
    J1 --> N1[Destination Alpha được phép]
    J2 --> N2[Destination Beta được phép]
```

Tài liệu cài đặt Argo CD mô tả multi-tenant installation thường phục vụ nhiều đội phát triển và được một platform team duy trì. Người dùng truy cập qua API server bằng UI hoặc CLI. [Argo CD: Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

### Những lợi ích vận hành có thể có

- Một nơi cấu hình SSO, RBAC, quan sát và quy trình hỗ trợ.
- Một tập chuẩn nâng cấp, backup, cấu hình render và kết nối cluster.
- Đội ứng dụng tập trung vào manifest và thao tác trong phạm vi được giao.
- Có thể chia theo AppProject mà không nhân bản toàn bộ hệ thống cho từng đội.

Đây là lợi ích khi platform team thực sự quản lý tập trung được vòng đời bản cài. Nếu mỗi đội vẫn tự sửa mọi cấu hình hệ thống dùng chung, mô hình không còn giữ được ranh giới trách nhiệm như sơ đồ.

### Những điều vẫn dùng chung

Các đội phụ thuộc cùng quyền quản trị Argo CD, cùng quá trình nâng cấp và ít nhất một phần năng lực controller/repo-server/API/cache. Một repository render chậm hoặc lượng thay đổi lớn có thể gây áp lực vận hành cho bản cài; cần sizing, giám sát và cơ chế kiểm soát phù hợp.

AppProject và RBAC giới hạn các hành động hợp lệ qua Argo CD; chúng không biến từng project thành một tiến trình, credential store hoặc cluster control plane độc lập.

## 3. Các lớp cần có khi dùng chung

### 3.1. AppProject giới hạn nguồn, đích và loại tài nguyên

Mỗi đội cần phạm vi repository, destination cluster/namespace và loại tài nguyên rõ ràng. Role của project và global RBAC quản lý ai được xem, sync hoặc sửa những đối tượng Argo CD tương ứng. [Argo CD: Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Không lấy một project có `sourceRepos: ['*']`, destination mọi nơi và cluster resource wildcard làm bằng chứng các đội đã được phân tách. Tên project khác nhau không tạo ranh giới nếu policy bên trong vẫn mở toàn bộ.

### 3.2. Namespace control plane thuộc miền quản trị nền tảng

Quyền triển khai vào namespace chứa Argo CD có thể cho phép tác động tới chính cấu hình/quyền của hệ thống. Tài liệu declarative setup cảnh báo project deploy được vào namespace Argo CD có quyền quản trị rất cao. [Argo CD: Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Vì vậy, không coi việc cho đội ứng dụng ghi trực tiếp mọi Application/AppProject/Secret trong namespace control plane là một cách self-service trung tính. Phải thiết kế quyền tạo/sửa Application và lựa chọn project, thay vì chỉ giới hạn quyền sync sau đó.

### 3.3. Nếu cần Application nằm ở namespace của đội

Applications in any namespace hỗ trợ một mô hình khai báo khác, nhưng phải cấu hình các namespace được bản cài theo dõi và `sourceNamespaces` của AppProject phù hợp. Cần phân biệt namespace chứa Application với destination namespace của workload, và dùng định danh RBAC đúng mô hình này. [Argo CD: Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

Tính năng đó không tự chia bản cài thành các control plane độc lập. AppProject vẫn là điểm quản trị quan trọng và quyền sửa cấu hình cấp hệ thống vẫn cần được giữ theo miền tin cậy.

### 3.4. Kubernetes RBAC và policy workload vẫn cần thiết

Một allowlist AppProject không thay thế credentials Kubernetes, Role/RoleBinding, admission, network policy hoặc resource quota của workload. Đặc biệt, quyền tạo Deployment cho phép mô tả Pod template; nếu muốn giới hạn cấu hình Pod nhạy cảm, cần policy nội dung phù hợp ở cluster đích.

Có thể dùng credentials có phạm vi hẹp hoặc impersonation theo khả năng của phiên bản để kiểm soát principal triển khai. Nhưng nếu một control plane và người quản trị của nó vẫn được tin cậy quản lý toàn bộ, đó vẫn là miền quản trị chung. [Argo CD: Application Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

## 4. Mô hình nhiều instance

```mermaid
flowchart LR
    subgraph T1[Miền tin cậy nội bộ]
        P1[Nhóm quản trị 1] --> A1[Argo CD 1]
        A1 --> D1[Credentials và destinations 1]
    end
    subgraph T2[Miền tin cậy tách biệt]
        P2[Nhóm quản trị 2] --> A2[Argo CD 2]
        A2 --> D2[Credentials và destinations 2]
    end
```

Tách instance cho phép thiết kế riêng các thành phần như:

- Người quản trị và quyền truy cập control plane.
- Credentials repository/cluster và quy trình thay/thu hồi chúng.
- Plugin, image công cụ render và cấu hình hệ thống.
- Lịch nâng cấp, thử nghiệm phiên bản và phương án quay lại.
- Tài nguyên xử lý, quan sát, backup và quy trình trực sự cố.

Những ranh giới này chỉ tồn tại nếu triển khai thực tế cũng tách đúng. Tạo hai namespace Argo CD rồi gắn cùng cluster-admin credentials vào cả hai không làm quyền ghi tới destination trở nên độc lập theo mục tiêu tối thiểu.

### Các cách chia thường gặp

| Cách chia | Phù hợp khi | Điều cần kiểm tra |
|---|---|---|
| Theo production và non-production | Quyền triển khai, thay đổi hệ thống và ảnh hưởng sự cố cần tách theo môi trường | Không để instance thử nghiệm giữ credentials ghi production ngoài ý định |
| Theo miền quản trị/đối tác | Các nhóm cần tự quản trị control plane trong phạm vi riêng | Quyền Kubernetes của các instance và admin control cluster có thật sự tách không? |
| Theo cluster hoặc vùng | Yêu cầu vận hành, kết nối hoặc sự cố cần độc lập theo khu vực | Git/IdP/backup chung có còn là điểm phụ thuộc tương quan? |
| Theo công cụ render hoặc cấu hình đặc thù | Một miền cần plugin/phiên bản mà miền khác không chấp nhận | Có cần tách cả repo-server và nguồn secret liên quan không? |
| Kết hợp | Phần lớn đội chia sẻ platform, một số miền có yêu cầu riêng | Có tiêu chí rõ để đưa một đội/ứng dụng vào miền nào? |

Không cần một instance cho mỗi Application chỉ vì chúng có tên khác nhau. Ngược lại, hai đội nhỏ vẫn có thể cần tách nếu không chấp nhận chung quyền quản trị và credentials.

## 5. Những gì nhiều instance chưa tự cách ly

### 5.1. Kubernetes host cluster vẫn có quyền quản trị chung

Hai bản cài ở hai namespace trên cùng cluster có thể tách một phần quyền namespace và tài nguyên xử lý. Nhưng Kubernetes API server, CRDs, một số tài nguyên cluster-scoped, các node và người quản trị cluster vẫn có thể là hạ tầng chung.

Nếu yêu cầu là cô lập giữa những bên không tin cậy nhau ở mức control plane hoặc data plane, phải xem cả cách ly cluster/runtime. Không tuyên bố một namespace Argo CD riêng đáp ứng mọi yêu cầu đó. [Kubernetes: Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### 5.2. CRDs và tài nguyên cluster-scoped cần chủ quản rõ

CRD Argo CD là đối tượng cấp cluster. Nhiều instance trong cùng Kubernetes cluster không có mỗi namespace một bản schema CRD riêng cho cùng API. Cần quy trình quản lý CRD và tương thích phiên bản khi nâng cấp.

Tài liệu Argo CD có bộ `namespace-install.yaml` dành cho trường hợp chỉ cần quyền namespace của bản cài và dùng credentials được cung cấp để triển khai; bộ này không chứa CRDs, chúng phải được quản lý riêng. [Argo CD: Namespace installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/#non-high-availability).

Đừng áp dụng nhiều bộ manifest có các tên cluster-scoped chồng nhau mà chưa xem ownership. Ngoài CRDs, kiểm tra ClusterRoles, ClusterRoleBindings hoặc thành phần liên quan của cách cài được chọn. Một platform owner chịu trách nhiệm cho tài nguyên dùng chung thường dễ vận hành hơn hai instance cùng cố đối soát chúng.

### 5.3. Credentials và destinations vẫn có thể chồng nhau

Nếu hai instance có cùng quyền ghi lên cùng tài nguyên, lỗi cấu hình của một bên vẫn có thể ảnh hưởng bên kia. Cần xác định một chủ thể quản lý chính cho mỗi danh tính tài nguyên: cluster, group/kind, namespace và name.

`installationID` giúp phân biệt tracking khi nhiều Argo CD instance quản lý chung cluster. Nó không phải Kubernetes RBAC, không là khóa phân tán và không ngăn hai nguồn mong muốn cùng ghi một đối tượng. [Argo CD: Resource Tracking — Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

### 5.4. Điểm phụ thuộc chung có thể gây sự cố đồng thời

Git provider, IdP, registry, DNS, network, hệ thống backup hoặc automation nâng cấp có thể vẫn được chia sẻ. Một automation cập nhật đồng thời mọi instance có thể làm sự cố xảy ra cùng lúc dù chúng tách Pod/namespace.

Cần tách lịch triển khai và quy trình kiểm chứng khi mục tiêu là giảm ảnh hưởng tương quan, không chỉ nhân bản cấu hình.

## 6. Repository và plugin nằm trong mô hình tin cậy

Người có quyền ghi vào repository được Argo CD tin cậy có thể tác động tới manifest được triển khai. Nguồn chart, remote base và dependencies cũng cần được hiểu; repo allowlist ban đầu không thay thế việc xem toàn bộ chuỗi render. Tài liệu bảo mật Argo CD trình bày các ảnh hưởng của quyền ghi Git và việc chạy công cụ cấu hình. [Argo CD: Git & Helm Repositories](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

Config Management Plugin là một điểm tin cậy đặc biệt. Plugin thực thi công cụ trong quy trình tạo manifest và có thể được cấu hình thêm dữ liệu/khả năng truy cập. Người quản trị phải lựa chọn plugin và phạm vi dùng phù hợp. [Argo CD: Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Hệ quả khi chọn kiến trúc:

- Nếu mọi đội dùng bộ render do platform quản lý và cùng chấp nhận mức tin cậy đó, shared instance có cơ sở vận hành rõ.
- Nếu một đối tác cần tự thay image/plugin hoặc đưa mã thực thi tùy ý vào quá trình render, yêu cầu đó khác quyền sửa YAML ứng dụng; nên đánh giá một miền control plane riêng và các ranh giới Kubernetes liên quan.
- Chỉ tách repository theo thư mục không tạo một runtime sandbox cho từng thư mục.

Không cần giả định mọi repository đều chứa secrets. Cần biết dữ liệu nào thật sự được công cụ và bản cài xử lý, ai có quyền thay đổi công cụ, rồi quyết định phạm vi tin cậy phù hợp.

## 7. HA, sharding và số instance giải quyết vấn đề khác nhau

| Biện pháp | Mục tiêu chính | Không tự tạo ra |
|---|---|---|
| Nhiều replica/HA | Khả dụng của một bản cài và thành phần liên quan | Miền quản trị độc lập cho từng đội |
| Controller sharding | Phân phối công việc quản lý cluster/controller | Quyền admin/credentials tách theo tenant |
| Tăng tài nguyên repo-server/controller | Năng lực xử lý | Policy phân quyền và quyền truy cập mới |
| Nhiều instance có cấu hình/quyền riêng | Tách một phần quản trị, credentials và vận hành | Cách ly hạ tầng nếu cùng dựa vào admin/runtime/cluster chung |

Tài liệu HA mô tả khả dụng, scaling repo-server và phân phối controller. Các chức năng đó cần được chọn theo tải và SLO, không dùng như bằng chứng các đội đã có ranh giới tin cậy riêng. [Argo CD: High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Tương tự, không chọn tách instance chỉ vì gặp một hàng đợi render chậm trước khi hiểu nguyên nhân. Nếu vấn đề là sizing hoặc một workload gây áp lực, có thể xử lý ở lớp năng lực/phạm vi thích hợp. Nếu vấn đề là đội cần tự quản trị plugin mà không ảnh hưởng đội khác, tăng replica không giải quyết yêu cầu quyền đó.

## 8. Ma trận ra quyết định

Đây là khung đánh giá kỹ thuật, không phải công thức tính điểm. Một điều kiện bắt buộc về ranh giới tin cậy không nên bị bù bằng lợi ích tiết kiệm vận hành.

| Tiêu chí | Dùng chung có cơ sở khi | Cần nghiêng về nhiều miền instance khi |
|---|---|---|
| Quản trị hệ thống | Các đội cùng tin một platform owner | Các bên không chấp nhận cùng admin control plane |
| Credentials | Chấp nhận nền tảng quản lý quyền truy cập chung với phạm vi được kiểm soát | Cần quyền tiếp cận/thu hồi credentials và quản trị tách biệt |
| Git và render | Nguồn được quản lý, công cụ do platform kiểm soát | Các bên tự thay plugin/runtime hoặc có mức tin cậy nguồn khác nhau |
| Nâng cấp | Có thể dùng một lịch và bộ chuẩn tương thích | Cần thử/ngừng/nâng cấp độc lập theo miền |
| Phạm vi sự cố | Chấp nhận một sự cố delivery ảnh hưởng tập ứng dụng chung | Cần hạn chế ảnh hưởng giữa các miền quan trọng |
| Quan sát/backup | Cùng tin cơ chế đọc và quản lý dữ liệu vận hành | Dữ liệu cấu hình/vận hành cần được quản trị theo miền riêng |
| Quy mô | Platform có thể vận hành năng lực tập trung | Tải/phạm vi mạng hoặc vận hành đòi chia quản lý có chủ đích |
| Nhân lực vận hành | Có đội duy trì shared platform và policy | Có đủ chuẩn hóa/automation để duy trì nhiều bản cài lâu dài |

Một cách kết luận hợp lý có dạng:

```text
Chọn shared instance cho các đội nội bộ Alpha/Beta vì cùng tin platform admin,
không cần sửa plugin và chấp nhận cùng lịch nâng cấp.
Tách production của miền Gamma vì yêu cầu quyền quản trị và credentials riêng.
Điều kiện còn phải đáp ứng: Kubernetes quyền, repo ownership, backup và kiểm tra chéo.
```

Không kết luận chỉ bằng “công ty có nhiều đội” hoặc “mỗi cluster nên có một Argo CD”. Những mô tả đó chưa chỉ ra được ai phải được cách ly khỏi ai và về khả năng nào.

## 9. Bài thực hành thiết kế cho hai đội

Bài này không yêu cầu cài thêm Argo CD. Kết quả là bản quyết định kiến trúc có giả định, sơ đồ, policy tối thiểu và kế hoạch kiểm chứng.

### 9.1. Tình huống đầu vào

- Alpha và Beta là hai đội nội bộ, cùng tin platform team quản trị GitOps.
- Mỗi đội có repository và namespace workload riêng trên một cluster ứng dụng dùng chung.
- Đội được đổi manifest và sync Application của mình; platform giữ quyền cấu hình control plane và AppProject.
- Cả hai dùng Helm/Kustomize do platform cung cấp, không tự cài plugin.
- Chấp nhận cùng lịch nâng cấp nhưng muốn phát hiện sớm tải bất thường từ một đội.

Với các giả định này, shared instance là một phương án có cơ sở để thử nghiệm. Đây là kết luận từ tình huống, không phải một cam kết rằng mọi mô hình hai đội đều nên dùng chung.

### 9.2. Điền bảng ranh giới

| Khả năng | Alpha | Beta | Platform |
|---|---|---|---|
| Sửa manifest workload của Alpha | Có | Không | Theo quy trình quản trị đã chọn |
| Sửa manifest workload của Beta | Không | Có | Theo quy trình quản trị đã chọn |
| Sync Application của Alpha | Có | Không | Có quyền hỗ trợ phù hợp |
| Sync Application của Beta | Không | Có | Có quyền hỗ trợ phù hợp |
| Sửa AppProject/global RBAC/plugin | Không | Không | Có |
| Quản lý credentials cluster/repository của bản cài | Không tự sửa control plane | Không tự sửa control plane | Có |
| Tạo tài nguyên cluster-scoped dùng chung | Qua quy trình nền tảng | Qua quy trình nền tảng | Chủ quản rõ ràng |

Nếu một dòng thực tế khác bảng, ghi rõ trước khi thiết kế policy. Ví dụ, “Alpha được tự quản lý cluster credentials” làm yêu cầu quản trị khác đáng kể so với “Alpha được sync một Application”.

### 9.3. Ví dụ AppProject cho shared instance

Đây là manifest minh họa cho bài thiết kế, không tự áp dụng vào hệ thống thật. Application ở namespace control plane được platform/bootstrap quản lý; các đội thao tác qua Argo CD API và repository trong phạm vi được cấp.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: alpha
  namespace: argocd
spec:
  description: "Alpha workload delivery under a shared platform"
  sourceRepos:
    - https://git.example.com/alpha/app-config.git
  destinations:
    - server: https://kube-apps.example.com
      namespace: alpha-apps
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:alpha:developers
      policies:
        - p, proj:alpha:deployer, applications, get, alpha/*, allow
        - p, proj:alpha:deployer, applications, sync, alpha/*, allow
```

Project Beta có cùng cấu trúc nhưng repository, destination namespace, role subject và group phải là phạm vi Beta:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: beta
  namespace: argocd
spec:
  description: "Beta workload delivery under a shared platform"
  sourceRepos:
    - https://git.example.com/beta/app-config.git
  destinations:
    - server: https://kube-apps.example.com
      namespace: beta-apps
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:beta:developers
      policies:
        - p, proj:beta:deployer, applications, get, beta/*, allow
        - p, proj:beta:deployer, applications, sync, beta/*, allow
```

Các namespace đã được nền tảng chuẩn bị. Chưa cho phép nhóm tạo Namespace, RBAC hoặc CRD; nếu chart cần loại khác thì phải bổ sung theo nhu cầu đã xác minh. Không mở wildcard để che một manifest thiếu trong bảng.

Hai YAML chưa đủ chứng minh cô lập: còn phải kiểm tra global/default policy, membership thật, credentials destination, policy Kubernetes, quyền sửa nguồn bootstrap và mọi nguồn ghi khác. Một global role rộng vẫn có thể cấp quyền chéo dù project role nhìn có vẻ hẹp.

### 9.4. Lập ma trận kiểm chứng quyền

Trong môi trường lab đã được chuẩn bị, dùng phiên thật của từng nhóm và các phép kiểm tra đọc/quyền, không cố thực hiện xóa tài nguyên để thử.

Ví dụ cho người Alpha, khi Applications nằm ở namespace quản lý mặc định:

```bash
ARGO_CONTEXT=training-shared-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i get applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications beta/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i delete applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"
```

Theo thiết kế tối thiểu, Alpha được get/sync Alpha, không sync Beta và không delete Application. Lặp tương ứng với Beta. Nếu người kiểm tra là admin hoặc thuộc nhóm rộng khác, kết quả không đại diện cho tenant cần đánh giá.

Bổ sung ca kiểm chứng:

| Ca | Kỳ vọng thiết kế |
|---|---|
| Alpha dùng repo Beta | Project từ chối source ngoài phạm vi |
| Alpha deploy vào beta-apps | Project từ chối destination ngoài phạm vi |
| Alpha quản lý ClusterRole | Bị chặn ở project/resource policy và quyền cluster phù hợp |
| Alpha sửa AppProject/global config | Không có quyền tenant cho thao tác này |
| Pipeline Alpha | Chỉ có quyền đúng tập Application của nó |
| Một nguồn render gây tải lớn | Có dấu hiệu quan sát và quy trình xử lý, không để kéo dài không kiểm soát |

Các ca có ghi phải được thực hiện bằng fixture vô hại trong môi trường cô lập, với kế hoạch dọn rõ ràng. Đối với bài thiết kế này, mô tả đầu vào, lớp kiểm soát và bằng chứng cần thu là đủ; không gửi manifest sai vào production để chứng minh giới hạn.

### 9.5. Thay yêu cầu: Beta trở thành miền đối tác tự quản trị

Giả sử Beta cần:

- Tự cài plugin/render image của họ.
- Tự chọn thời điểm nâng cấp Argo CD.
- Quản lý credentials và dữ liệu vận hành của họ theo miền riêng.
- Không được tác động tới control plane hoặc destination của Alpha.

Bảng trách nhiệm ban đầu không còn phù hợp. Một phương án là tách Argo CD Beta, credentials Beta và quyền quản trị Beta; tiếp tục đánh giá có thể dùng host cluster chung hay cần cluster/runtime tách hơn theo mức tin cậy thực tế.

Đừng chỉ sửa tên AppProject Beta rồi tuyên bố các yêu cầu mới đã được đáp ứng. Yêu cầu plugin và admin control plane đã vượt khỏi quyền sync workload thông thường.

### 9.6. Viết bản quyết định ngắn

Mẫu kết quả:

```text
Mục tiêu cần đạt:
Các miền tin cậy và người quản trị được tin cậy:
Ai không được tác động tới cấu hình/credentials của ai:
Phương án chọn và các phương án đã cân nhắc:
Nơi đặt control plane, repo-server và credentials:
AppProject/RBAC/Kubernetes policy liên quan:
Tài nguyên cluster-scoped có chủ quản:
Điểm phụ thuộc chung còn tồn tại:
Phạm vi ảnh hưởng chấp nhận được:
Cách nâng cấp, backup và khôi phục:
Các ca cho phép/từ chối cần kiểm chứng:
Điều kiện khiến quyết định phải được xem xét lại:
```

Một quyết định có giá trị phải nói cả phần chưa được cách ly. Ví dụ, hai instance trên cùng host cluster vẫn tin cluster administrator của host; đó có thể là giả định hợp lệ nếu được chấp nhận và ghi rõ.

## 10. Vận hành nhiều instance thành một hệ thống có chủ quản

Tách instance làm tăng số nơi cần giữ cấu hình đúng. Chuẩn bị ít nhất:

| Hạng mục | Nội dung cần chuẩn hóa |
|---|---|
| Inventory | Instance, owner, version, cluster quản lý, destinations và installation ID |
| Cấu hình | Nguồn Git, bộ chuẩn RBAC/project, plugin và cách xử lý ngoại lệ |
| Credentials | Phạm vi cấp, nơi quản lý, luân chuyển và thu hồi |
| Nâng cấp | Thử trước, tương thích CRD nếu dùng chung, mở rộng theo từng miền |
| Quan sát | Sự cố login/render/reconcile/sync và năng lực xử lý |
| Backup/restore | Những cấu hình và dữ liệu cần phục hồi, quyền truy cập và thử khôi phục |
| Ranh giới sở hữu | Một chủ quản cho tài nguyên cluster-scoped và mỗi tập workload |
| Trực sự cố | Ai xử lý phần nào, đường liên hệ khi lỗi qua ranh giới |

Không để “nhiều instance” trở thành “nhiều bản cài không ai nâng cấp”. Nếu không có khả năng vận hành lặp lại, một mô hình hybrid với một số miền cần tách rõ có thể thực tế hơn việc chia theo mọi đội nhỏ.

Khi hai instance cùng truy cập một cluster, dùng tracking/installation ID phù hợp và kiểm tra không cùng khai báo một tài nguyên. Giới hạn credentials theo phạm vi cần thiết thay vì dựa vào lời hứa rằng các bên sẽ không dùng quyền đang có.

## 11. Chuyển từ shared sang nhiều instance

Chuyển kiến trúc cần giữ workload và tránh hai writer đối soát cùng tài nguyên. Một kế hoạch ở mức nguyên tắc:

1. Kiểm kê Application, tài nguyên trực tiếp/phụ thuộc, credentials và nguồn sinh Application cũ.
2. Chuẩn bị instance đích với policy, công cụ render và quyền destination phù hợp.
3. So sánh output render để giữ nguyên danh tính và cấu hình chức năng ở lượt nhận đầu.
4. Ngừng nguồn ghi cũ cho đúng phạm vi; xử lý ApplicationSet/Application cha nếu có.
5. Giữ tài nguyên khi kết thúc đối tượng quản lý cũ theo kế hoạch, tránh cascade/prune ngoài ý định.
6. Cho bên nhận quản lý có kiểm soát và kiểm tra UID, tracking, dữ liệu, trạng thái phục vụ.
7. Kết thúc credentials/quyền cũ khi đã xác minh bàn giao và vẫn giữ phương án phục hồi phù hợp.

Không đồng thời chuyển instance, đổi chart lớn và đổi namespace workload nếu có thể tách các thay đổi. Việc resource có cùng tên sau chuyển không đủ chứng minh nó chưa bị xóa/tạo lại; UID và kiểm tra phục vụ là bằng chứng bổ sung.

Nhiều instance không sửa một bàn giao thiếu ownership. Nếu nguồn cũ vẫn tạo lại Application hoặc giữ quyền sync cùng tài nguyên, chỉ thêm installation ID chưa giải quyết việc quản lý chồng chéo.

## 12. Các ngộ nhận cần tránh

| Ngộ nhận | Cách nhìn chính xác hơn |
|---|---|
| Có hai AppProject là có hai miền bảo mật độc lập hoàn toàn | Chúng vẫn cùng control plane/admin và một phần hạ tầng xử lý |
| Có hai namespace Argo CD là cách ly tuyệt đối | Host cluster, CRD, node, admin và quyền destination có thể vẫn chung |
| HA là multi-instance theo tenant | HA giải quyết khả dụng của một bản cài, không tự chia quyền tin cậy |
| Chỉ cần tách theo số đội | Cần xem quyền, credentials, plugin, lịch nâng cấp và phạm vi sự cố |
| Cùng cluster thì bắt buộc một Argo CD | Có thể nhiều instance nếu ownership/quyền/tài nguyên dùng chung được thiết kế |
| Khác cluster thì luôn cần nhiều Argo CD | Một instance có thể quản lý nhiều destination; quyết định còn phụ thuộc miền tin cậy/vận hành |
| Đổi instance làm workload dừng ngay | Sự cố delivery/control plane không tự đồng nghĩa Pod đang chạy ngừng; triển khai và đối soát mới bị ảnh hưởng theo tình trạng cụ thể |
| Tenant chỉ cần bị hạn chế ở UI | Cần xem quyền API, quyền Kubernetes trực tiếp và nguồn Git/bootstrap nữa |

## 13. Tự kiểm tra hiểu biết

**1. Hai đội cùng tin platform admin, cùng công cụ và lịch nâng cấp có thể dùng chung Argo CD không?**

Có thể, với AppProject/RBAC, credentials và các lớp policy Kubernetes phù hợp, kèm kiểm chứng quyền chéo và vận hành năng lực chung.

**2. Một đội cần tự sửa repo-server plugin nhưng không được ảnh hưởng đội khác. AppProject riêng đã đủ chưa?**

Chưa đủ để kết luận. Quyền thay công cụ/control plane cần được xét như ranh giới tin cậy khác, thường dẫn đến đánh giá instance/runtime riêng.

**3. Vì sao hai instance cùng dùng cluster-admin credentials vẫn có thể ảnh hưởng workload nhau?**

Vì quyền API thực tế còn rộng. Tách tiến trình không tự thu hẹp khả năng ghi của credentials.

**4. Tại sao nhiều instance trên cùng cluster cần kế hoạch CRD?**

Vì CRD cấp cluster được dùng chung cho cùng API, không nằm riêng theo namespace của từng instance.

**5. Sharding có thay thế tách quyền quản trị theo miền không?**

Không. Nó phục vụ phân phối công việc; quyền admin, cấu hình và credentials phải được thiết kế riêng.

**6. Dấu hiệu nào khiến một quyết định shared cần được xem lại?**

Thay đổi ranh giới admin/credentials, thêm công cụ thực thi do một bên tự quản, yêu cầu nâng cấp/khôi phục độc lập hoặc phạm vi sự cố không còn được chấp nhận.

Lựa chọn nên dựa trên những khả năng cần tách và những phụ thuộc được phép dùng chung. Một instance được quản trị tốt có thể phục vụ nhiều đội nội bộ; nhiều instance chỉ tạo ranh giới có ý nghĩa khi quyền, credentials, công cụ và trách nhiệm vận hành được tách theo cùng mục tiêu.