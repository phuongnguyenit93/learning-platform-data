# Kiểm soát tạo, cập nhật và xóa Application bằng applicationsSync

ApplicationSet controller tính tập Application mong muốn từ generator và template, rồi đối chiếu với các Application mà nó quản lý. Không phải môi trường nào cũng muốn controller được thực hiện đủ cả tạo, cập nhật và xóa ngay khi nguồn thay đổi.

`applicationsSync` cho phép chọn nhóm thao tác được thực hiện lên **Application CR**. Đây là công cụ kiểm soát quan hệ giữa bộ sinh và ứng dụng được sinh; nó cần được phân biệt với automated sync, pruning workload và những đường xóa qua quan hệ sở hữu.

Bài thuộc chương **Vận hành ApplicationSet** của module **DEVOPS_ARGO_CD**, hướng dẫn chọn chế độ, xác định policy có hiệu lực, quan sát phần thay đổi đang bị giữ lại và thực hành bốn chế độ trong một phạm vi lab hẹp.

## 1. applicationsSync tác động lên tầng nào?

Có hai vòng quản lý chính:

```mermaid
flowchart LR
    G[Generator và template] --> S[ApplicationSet controller]
    S -->|Tạo, cập nhật, xóa Application theo policy| A[Application CR]
    A --> C[Application controller]
    C -->|Đối soát và sync workload| W[Deployment, Service, ConfigMap...]
```

`applicationsSync` điều khiển đường ApplicationSet → Application. Chính sách sync của Application và quyền ở cluster điều khiển vòng triển khai workload tương ứng.

### Hai field cùng tên syncPolicy nhưng khác vai trò

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
  template:
    spec:
      syncPolicy:
        automated:
          enabled: false
```

Trong đoạn trên:

| Field | Đối tượng được điều khiển |
|---|---|
| spec.syncPolicy.applicationsSync | Application do ApplicationSet controller quản lý |
| spec.template.spec.syncPolicy.automated | Sync policy được sinh vào Application, liên quan workload |

Đặt applicationsSync vào template.spec.syncPolicy không phải cách cấu hình policy của ApplicationSet.

### Không dùng từ sync để suy cả hệ thống đã đồng bộ

Giá trị `sync` của applicationsSync nghĩa controller được tạo/cập nhật/xóa Application theo tập mong muốn. Nó không tự bật automated sync của workload và không chứng minh mọi Application Healthy.

Ngược lại, một Application đã bật auto-sync có thể tiếp tục triển khai nguồn đang theo dõi ngay cả khi ApplicationSet không được cập nhật spec của Application ấy.

## 2. Bốn chế độ và ma trận thao tác

Trong đối soát thông thường của ApplicationSet:

| applicationsSync | Tạo Application mới | Cập nhật Application đang quản lý | Xóa Application rời tập mong muốn |
|---|---|---|---|
| sync | Có | Có | Có |
| create-only | Có | Không | Không |
| create-update | Có | Có | Không |
| create-delete | Có | Không | Có |

Mọi chế độ trong bảng đều cho phép tạo app mới khi điều kiện cần thiết đã đủ. Không có giá trị “không tạo, không cập nhật, không xóa” trong bốn chế độ này.

Các lựa chọn và ý nghĩa được mô tả trong [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Điều kiện cần thiết vẫn còn

“Có” trong bảng không bỏ qua lỗi generator, duplicate name, project không tồn tại, quyền Kubernetes hoặc validation khác. Nếu một app không xuất hiện, phải xác định lớp nào đang chặn.

“Không” mô tả thao tác controller bị giới hạn ở vòng này, không phải một deny toàn Kubernetes API cho mọi danh tính.

### Không phải một cơ chế phê duyệt nội dung

create-update có thể bảo vệ khỏi một số thao tác xóa do giảm tập sinh, nhưng không yêu cầu reviewer thứ hai duyệt mọi cập nhật. sync có thể cho phép đầy đủ thao tác trong một quy trình Git đã kiểm soát.

Quyền review/merge, quyền sửa ApplicationSet và quyền gọi API cần được thiết kế riêng theo tổ chức.

## 3. create-only: tạo được app mới, giữ spec hiện có

Chế độ này phù hợp khi muốn bộ sinh tạo Application ban đầu nhưng chưa muốn nó sửa hoặc xóa những Application đã quản lý.

Ví dụ:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-only
```

### Những thay đổi bị giữ lại

Nếu app A đã tồn tại và template đổi targetRevision, destination hoặc annotation, policy này không phải cơ chế đẩy cập nhật thông thường đó vào A.

Nếu thêm app C có danh tính mới vào generator, C vẫn có thể được tạo với cấu hình được render tại thời điểm tạo. C và A có thể vì thế đang dùng những thế hệ template khác nhau.

### create-only không đóng băng workload

Giả sử A vẫn theo `targetRevision: main` và auto-sync đã bật. Workload ở main đổi có thể được Application controller đối soát mà không cần ApplicationSet sửa spec A.

Ngay cả khi auto-sync tắt, một người có quyền sync vẫn có thể thực hiện operation phù hợp trên A. Muốn dừng triển khai cần kiểm soát đúng tầng, không chỉ đổi applicationsSync.

### Không phải cơ chế tắt tạo lại theo tên

Nếu một Application bị xóa bằng một đường khác trong khi generator vẫn mong muốn tên ấy, policy có quyền tạo có thể dẫn tới tạo lại app. Đối tượng mới có UID mới dù tên giữ nguyên.

Không dùng create-only như cam kết app không bao giờ thay đổi danh tính. Giữ nguồn mong muốn và các đường thao tác khác được kiểm soát.

## 4. create-update: cho phép thay cấu hình, giữ app rời tập sinh

Ví dụ:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
```

Controller được tạo/cập nhật Application nhưng không chủ động xóa app vì nó không còn trong tập generator mong muốn ở vòng đối soát thông thường.

### Tác dụng khi file/PR/selector biến mất

Một file đăng ký bị bỏ, một PR không còn thỏa filter hoặc một cluster rời selector có thể làm app không còn được sinh. Với policy có hiệu lực create-update, app đang tồn tại có thể được giữ lại thay vì bị xóa theo chênh lệch đó.

Đây là khoảng kiểm soát để owner đánh giá retirement, không phải kế hoạch bàn giao hoàn chỉnh.

### App được giữ có thể tiếp tục hoạt động

App B không còn trong tập sinh vẫn có spec, source và sync policy hiện tại. Nó có thể tiếp tục đối soát workload của chính nó theo những điều kiện đang có.

Không coi “giữ lại” là “đã dừng”, “không còn owner” hoặc “không còn liên quan ApplicationSet”. Đọc ownerReferences và inventory thực tế.

### Cần theo dõi những app đang được giữ ngoài desired set

Báo cáo nên phân biệt tập được generator sinh hiện tại với tập Application vẫn được ApplicationSet sở hữu. Nếu chỉ nhìn một con số app trên UI, có thể không thấy app đã rời input nhưng vẫn chạy.

Owner cần quyết định tiếp tục quản lý, bàn giao hoặc dọn theo quy trình riêng. Không để create-update trở thành nơi tích lũy app không ai nhớ lý do tồn tại.

## 5. create-delete và sync

### create-delete giữ cấu hình app hiện có nhưng cho phép loại thành viên

```yaml
spec:
  syncPolicy:
    applicationsSync: create-delete
```

Nếu template đổi annotation của A nhưng A vẫn thuộc desired set, cập nhật đó không được áp dụng theo đường thông thường. Nếu B rời desired set, controller được phép xóa B.

Chế độ này phù hợp với nhu cầu quản lý thành viên nhưng có chủ đích giữ cấu hình ban đầu của app đang có. Nó vẫn có thể dẫn tới xóa workload khi app bị xóa và lifecycle tương ứng cho phép.

Đừng chọn create-delete chỉ vì nghe giống một chế độ ít thay đổi; nó có quyền xóa mà create-update không có.

### sync cho phép đầy đủ thao tác theo tập mong muốn

```yaml
spec:
  syncPolicy:
    applicationsSync: sync
```

Controller có thể tạo app mới, cập nhật cấu hình app hiện có và xóa app đã rời tập sinh. Đây là hành vi đầy đủ của quan hệ bộ sinh → Application khi policy có hiệu lực cho phép.

Nó vẫn cần đi cùng nguồn được review, generator scope đúng và kế hoạch lifecycle. Một pattern rỗng hoặc một filter sai có thể thay đổi tập mong muốn trên nhiều app.

### Tên app thay đổi là một trường hợp cần chú ý

Nếu công thức tên đổi từ A sang A-v2, controller có thể nhìn thấy một app mới và một app cũ rời tập, thay vì một thao tác đổi tên tại chỗ.

| Policy | Điều có thể quan sát khi tên đổi |
|---|---|
| create-only | Tạo tên mới, giữ tên cũ |
| create-update | Tạo tên mới, giữ tên cũ |
| create-delete | Tạo tên mới, có quyền xóa tên cũ |
| sync | Tạo tên mới, có quyền xóa tên cũ |

Kiểm tra resource identity bên dưới: hai tên Application khác nhau vẫn có thể cùng render một Deployment/ConfigMap.

## 6. Policy có hiệu lực: controller và ApplicationSet

ApplicationSet controller có policy ở cấp process; từng ApplicationSet có thể có spec.syncPolicy.applicationsSync. Việc field riêng có được sử dụng còn phụ thuộc khả năng override của controller.

Một mô hình đọc cấu hình rõ ràng:

```text
Nếu ApplicationSet có policy riêng và override được cho phép:
    dùng policy riêng đó
Nếu không:
    dùng policy controller đã giải quyết
```

Mã chọn policy hiện hành thể hiện quan hệ này tại [Policy selection implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/utils/policy.go).

### Bảng ví dụ với cấu hình process đã xác định

| Policy controller | Override có hiệu lực | Policy riêng | Kết quả chọn |
|---|---|---|---|
| sync | false | create-only | sync |
| sync | true | create-only | create-only |
| create-update | false | sync | create-update |
| create-update | true | sync | sync |
| create-only | true | không khai báo | create-only |

Override không phải phép giao quyền “chỉ được siết thêm”. Khi được cho phép và policy riêng được chọn, nó có thể mở thao tác mà policy controller không cho ở ví dụ khác.

### Không áp một mặc định override cho mọi phiên bản

Một số hướng dẫn mô tả override mặc định tắt khi policy controller được đặt. Mã khởi động hiện hành còn phân biệt policy controller để rỗng với policy được đặt tường minh: trường hợp rỗng có thể làm giá trị mặc định cho phép policy theo ApplicationSet; env/args tường minh và phiên bản ảnh hưởng kết quả.

Xem [Controller startup policy flags](https://raw.githubusercontent.com/argoproj/argo-cd/stable/cmd/argocd-applicationset-controller/commands/applicationset_controller.go), rồi kiểm tra bản cài thực. Không chỉ đọc một ConfigMap trống và suy policy cuối.

### Khai báo rõ trong lab để tránh mơ hồ

Với instance lab riêng, quản trị viên có thể chọn cấu hình rõ:

```yaml
data:
  applicationsetcontroller.policy: "sync"
  applicationsetcontroller.enable.policy.override: "true"
```

Đây là phần key trong nguồn argocd-cmd-params-cm được quản lý, không phải một ConfigMap đầy đủ để ghi đè mọi cấu hình khác. Cách ánh xạ/nạp lại phụ thuộc Helm/operator/manifests thực tế. [argocd-cmd-params-cm example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Không bật override toàn bộ một instance dùng chung chỉ để một nhóm tự chọn policy nếu chưa đánh giá quyền sửa ApplicationSet của các nhóm khác.

## 7. Phân biệt với dry-run, ignore differences và auto-sync

| Cơ chế | Câu hỏi nó giải quyết |
|---|---|
| applicationsSync | Controller được tạo/cập nhật/xóa Application theo nhóm thao tác nào? |
| Controller dry-run | Có thực sự ghi các thay đổi của controller trong chế độ đó không? |
| ignoreApplicationDifferences | Field nào được bỏ qua trong so sánh/cập nhật Application theo cấu hình? |
| Application automated sync | Workload có tự được sync theo nguồn của Application không? |
| Workload prune | Tài nguyên live không còn trong desired workload được xử lý thế nào khi sync? |
| preserveResourcesOnDeletion | Chính sách liên quan giữ workload khi Application bị xóa |

### create-only không phải dry-run

create-only vẫn tạo Application mới. Nếu Application mới có auto-sync trong template, việc tạo ấy có thể dẫn tới triển khai workload.

Muốn quan sát đầu ra, dùng preview/instance kiểm chứng phù hợp. Đừng đổi policy thành create-only rồi gọi đó là không có mutation.

### create-only không phải ignore một field

Nếu chỉ muốn tạm cho phép khác biệt một field có chủ đích, cơ chế ignoreApplicationDifferences có thể phù hợp hơn việc chặn mọi cập nhật Application. Tuy nhiên cơ chế ấy có quy tắc patch/list và quyền sở hữu riêng cần được hiểu.

Bài này dùng annotation nhỏ để quan sát nhóm thao tác, không hướng dẫn bỏ qua hàng loạt source/destination nhằm né đối soát.

### Tắt auto-sync bằng template có thể chưa tới app

Nếu applicationsSync đang không cho cập nhật, thay template.spec.syncPolicy.automated chưa chắc cập nhật Application đang chạy. Đọc field live và đường quản lý thực trước khi kết luận đã dừng auto-sync.

Argo CD mô tả automated sync ở lớp Application riêng. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 8. Xóa theo generator khác xóa ApplicationSet cha

Có nhiều đường xóa cần phân biệt:

```text
1. App rời desired set → ApplicationSet controller cân nhắc xóa
2. Người/automation xóa Application trực tiếp
3. ApplicationSet cha bị xóa → quan hệ ownership/garbage collection
4. Workload bị xóa qua sync prune, API Kubernetes hoặc cascade khác
```

applicationsSync kiểm soát đường đối soát ApplicationSet thông thường, không tự chặn mọi đường ở danh sách trên.

### OwnerReferences và finalizer cần được đọc cùng nhau

Application sinh từ ApplicationSet thường có ownerReferences trỏ về cha. Application có thể có finalizer dọn resource khi bị xóa. Kubernetes garbage collection và Argo CD cleanup là những cơ chế liên quan nhưng không cùng bước. [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Một policy không cho controller xóa do chênh lệch generator không tự là bảo đảm giữ Application khi cha bị xóa theo mọi propagation policy.

### Bảo vệ khi xóa cha cần một kế hoạch riêng

Tài liệu có hướng dẫn riêng cho việc giữ app khi xóa ApplicationSet, gồm cấu hình finalizer/đường cascade phù hợp và giới hạn theo cách xóa. Đọc đúng phiên bản và kiểm chứng trên lab trước khi dùng cho tài nguyên thật.

Không thử xóa cha trong lab đang phục vụ dữ liệu chỉ để chứng minh create-update “an toàn”. Bài thực hành phía dưới kiểm tra chênh lệch generator mà giữ ApplicationSet cha tồn tại.

### preserveResourcesOnDeletion không đồng nghĩa giữ Application

Chính sách giữ workload khi Application bị xóa khác việc giữ Application CR. Khi thay cấu hình bảo toàn, kiểm tra metadata/finalizer live và nguồn thật đang quản lý nó; không suy thay một boolean sẽ tự hoàn thành mọi bước chuyển đổi trên object cũ.

Các quan hệ này được mô tả ở [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Preview và inventory trước khi thay policy

Trước đổi từ một chế độ hạn chế sang chế độ mở hơn, phân loại backlog:

```text
App mới sẽ được tạo:
App đang tồn tại nhưng template/spec đã khác:
App đã rời desired set nhưng còn được giữ:
Tên mới/cũ có thể cùng nhắm một workload:
Operation và auto-sync hiện đang chạy:
Resource/data cần giữ khi xóa app:
```

### Chuyển sang sync có thể thực thi những chênh lệch đã tích lũy

Nếu create-update giữ B ngoài tập sinh trong nhiều ngày, sau đó đổi sang sync, B có thể trở thành đối tượng xóa. Nếu create-only giữ spec cũ của A, đổi sang chế độ cho update có thể áp nhiều thay đổi cùng lúc.

Policy mới không chỉ ảnh hưởng commit tiếp theo. Nó cũng có thể cho phép xử lý chênh lệch đã tồn tại giữa nguồn mong muốn và live Application.

### Preview mô tả desired output, không chứng minh sẽ ghi hết

Lệnh phù hợp phiên bản:

```bash
argocd appset generate policy-lab.yaml -o yaml
```

Đầu ra giúp biết template muốn tạo Application thế nào. Policy có thể chặn việc đưa spec mới vào object đang có, nên phải so thêm với live và cấu hình có hiệu lực. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Không coi một bản render có marker v3 là bằng chứng Application hiện có đã nhận v3.

### Không chỉ dựa vào một condition xanh

Condition cho biết kết quả bước xử lý theo cách controller đánh giá. Khi policy giữ lại thay đổi, cần đọc đúng spec/metadata và tập danh tính live để biết những gì thực sự đã được ghi.

Mục tiêu là thực hiện đúng nhóm thao tác đã chọn, không ép mọi app giống template bằng mọi giá.

## 10. Lab: chuẩn bị hai Application chưa sync workload

Dùng instance thực hành riêng. Quản trị lab đã xác minh override theo ApplicationSet có hiệu lực, controller không chạy dry-run và không có chiến lược đặc biệt làm thay đổi phép thử.

Chuẩn bị namespace `applications-sync-lab`, repository riêng và project chỉ cho ConfigMap trong namespace đó. Không dùng app/data đang vận hành thật.

Project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: applications-sync-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/applications-sync-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: applications-sync-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Repository có ba path workloads/a, workloads/b và workloads/c, mỗi path chứa ConfigMap riêng như a-settings, b-settings và c-settings. Chúng không cùng quản lý một danh tính resource.

Ví dụ workload A:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: a-settings
  namespace: applications-sync-lab
data:
  release: v1
```

Commit/push nguồn trước khi tạo ApplicationSet. Chưa sync B/C trong các bước kiểm tra xóa Application để bài tập tập trung vào CR mà không dọn workload đã triển khai.

### ApplicationSet ban đầu

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: applications-sync-policy-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  syncPolicy:
    applicationsSync: create-update
  generators:
    - list:
        elements:
          - appId: a
            marker: v1
          - appId: b
            marker: v1
  template:
    metadata:
      name: 'policy-{{.appId}}'
      labels:
        lesson: applications-sync-policy
      annotations:
        example.com/template-marker: '{{.marker}}'
    spec:
      project: applications-sync-lab
      source:
        repoURL: https://git.example.com/training/applications-sync-labs.git
        targetRevision: main
        path: 'workloads/{{.appId}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: applications-sync-lab
```

Thay URL thật thống nhất. Không có automated sync trong template. Marker là annotation trên Application để đo thao tác update độc lập với workload.

Đưa manifest qua nguồn quản trị lab, rồi đọc:

```bash
kubectl get applicationset applications-sync-policy-lab -n argocd -o yaml
kubectl get application policy-a -n argocd -o yaml
kubectl get application policy-b -n argocd -o yaml
```

Ghi UID, ownerReferences, finalizer, marker và sync policy của hai app. Baseline dự kiến có A/B marker v1.

## 11. Lab: kiểm chứng create-update và create-only

Mọi thay đổi dưới đây được sửa ở nguồn ApplicationSet, preview rồi áp dụng đúng bản lab. Không patch Application con để giả lập kết quả.

### 11.1. Update được phép ở create-update

Giữ hai element, đổi marker của A thành v2. Sau reconcile, kỳ vọng policy-a nhận marker v2, UID giữ nguyên; B vẫn v1.

Nếu A không đổi, kiểm tra generation/reconcile, policy hiệu lực, dry-run và cấu hình bỏ qua field trước khi kết luận create-update không hoạt động.

### 11.2. Bỏ B khỏi generator nhưng vẫn giữ B live

Vẫn create-update, bỏ element B; desired set chỉ còn A. Kỳ vọng B vẫn tồn tại trong live sau vòng xử lý thành công.

Ghi rõ “B không còn được sinh nhưng còn live”, không gọi nó đã được dừng hoặc đã bàn giao ownership. Giữ ApplicationSet cha tồn tại trong phép thử.

### 11.3. create-only chặn update nhưng vẫn tạo C

Đổi applicationsSync sang create-only. Nguồn desired lúc này gồm:

```yaml
elements:
  - appId: a
    marker: v3
  - appId: c
    marker: v3
```

Kỳ vọng sau reconcile:

| Application | Trạng thái live mong đợi |
|---|---|
| policy-a | Còn marker v2, không nhận cập nhật v3 |
| policy-b | Còn tồn tại, dù không thuộc desired set |
| policy-c | Được tạo mới với marker v3 |

Đây là phép kiểm chứng quan trọng: một mode có chữ only vẫn có mutation tạo mới. Đọc live object để phân biệt với output preview đều có marker v3.

### 11.4. Không suy phần spec khác đã được cập nhật

Nếu cùng lúc đổi auto-sync hoặc targetRevision trong template, create-only cũng có thể giữ cấu hình cũ của app đã có. Bài chỉ đổi marker để loại bớt biến khi học policy.

Không dùng trạng thái marker làm bằng chứng workload đã được sync; chúng thuộc hai tầng khác nhau.

## 12. Lab: kiểm chứng create-delete và sync

### 12.1. create-delete cho phép xóa B nhưng không update A/C

Giữ desired set A/C, đổi marker trong nguồn thành v4 và policy sang create-delete. B vẫn là app ngoài desired set và chưa được sync workload trong lab.

Kỳ vọng:

| Application | Kết quả |
|---|---|
| policy-a | Giữ marker v2 |
| policy-b | Controller được phép xóa; kiểm tra kết quả hoàn tất |
| policy-c | Giữ marker v3 |

Nếu B có deletionTimestamp nhưng chưa biến mất, đọc finalizer/condition và quyền cleanup; thao tác được phép không bảo đảm xóa hoàn tất ngay.

Nếu trước đó B đã được sync ngoài kế hoạch lab, dừng phép thử xóa để đánh giá workload liên quan theo quyền quản trị lab. Không coi CR “chỉ là cấu hình” rồi bỏ qua tài nguyên bên dưới.

### 12.2. sync cập nhật các app đang tồn tại

Đổi policy sang sync, desired A/C marker v5. Kỳ vọng A/C nhận v5, UID của từng app giữ nguyên nếu không có đường xóa/tạo khác.

Những update đã bị giữ ở v3/v4 không được replay từng bước bắt buộc; controller đối soát theo trạng thái mong muốn hiện tại. Review bản cuối đang được áp dụng.

### 12.3. sync cho phép bỏ C khỏi tập

Sau khi xác minh C chưa có workload được triển khai, bỏ C khỏi generator và giữ A. Quan sát C được xóa theo chênh lệch tập, A còn lại với cấu hình mong muốn.

Ghi kết quả bằng tên/UID và thời điểm, không chỉ đếm tổng số Application trong namespace có thể chứa bài lab khác.

### 12.4. Bảng tổng hợp chuỗi thử

| Bước | Policy | Desired | Live kỳ vọng chính |
|---|---|---|---|
| Baseline | create-update | A v1, B v1 | Tạo A/B |
| Đổi A | create-update | A v2, B v1 | A nhận v2 |
| Bỏ B | create-update | A v2 | B được giữ |
| Thêm C, đổi A | create-only | A v3, C v3 | A giữ v2, B còn, C mới v3 |
| Đổi marker | create-delete | A v4, C v4 | B được xóa, A/C không update |
| Mở update | sync | A v5, C v5 | A/C nhận v5 |
| Bỏ C | sync | A v5 | C được xóa |

Bảng giả định controller đã nhận cấu hình hợp lệ, policy riêng có hiệu lực và không có lỗi/automation khác can thiệp. Nếu quan sát khác, tìm nguyên nhân trước khi đi tiếp.

## 13. Chứng minh giới hạn của policy tại tầng workload

Sau phần kiểm tra Application CR, có thể giữ A trong lab và thực hiện một vòng workload có chủ đích bằng danh tính được cấp quyền.

Xem source/diff rồi sync A:

```bash
argocd app get policy-a --refresh
argocd app sync policy-a
argocd app wait policy-a --sync --health --timeout 180
kubectl get configmap a-settings -n applications-sync-lab -o yaml
```

Sau đó đặt applicationsSync create-only tại nguồn và giữ ApplicationSet tồn tại. Nếu workload main đổi `data.release` sang v2, Application A vẫn trỏ main như trước.

### Manual sync vẫn là một đường triển khai

Vì lab không auto-sync, người có quyền có thể đọc diff mới rồi sync A để nhận workload v2. Không cần ApplicationSet sửa source spec A để Application đọc commit mới của nhánh đang theo dõi.

Nếu một môi trường khác đã bật auto-sync, hiệu ứng có thể diễn ra tự động theo sync policy hiện có. Đây là lý do create-only không thay quyền vận hành và chính sách phát hành.

### Xem lại ý định khi dùng policy như biện pháp tạm thời

Nếu mục tiêu là chặn một template cập nhật sai lên nhiều app, create-only có thể là một biện pháp kiểm soát đúng tầng. Nếu mục tiêu là dừng mọi triển khai, phải kiểm kê auto-sync, operations, CI và quyền sync tương ứng.

Không khẳng định đã “đóng băng môi trường” chỉ từ một field applicationsSync.

## 14. Vận hành policy khi có chênh lệch tích lũy

Lập danh sách những app được giữ ngoài desired set và những app đang có spec khác bản render. Mỗi trường hợp cần owner, lý do giữ và điều kiện kết thúc.

### Trước khi mở quyền update/delete

Kiểm tra diff source/destination/sync policy và những app sẽ được xóa. Với app có dữ liệu, xem resource live, consumer, backup/retention và phương án phục hồi phù hợp.

Chuyển sang sync để “cho hệ thống tự khớp lại” có thể đồng thời cập nhật nhiều app và dọn những thành viên đã bị giữ. Tách theo nhóm nhỏ khi cần kiểm chứng ảnh hưởng.

### Quyền thay policy thuộc ranh giới quản trị

Nếu enable policy override cho phép từng ApplicationSet chọn sync, người sửa nguồn ApplicationSet có thể mở quyền xóa theo tập sinh. Điều này cần được review cùng quyền Git/Kubernetes/API có liên quan.

Không coi controller policy là một mức trần bất biến khi override đã được cho phép. Đọc kết quả policy thực tế theo logic lựa chọn ở phần 6.

### Khôi phục phải xử lý cả nguồn và trạng thái live

Revert policy không tự phục hồi dữ liệu đã xóa. Revert template không tự tạo lại UID cũ hoặc undo side effect của workload.

Khi thu hồi lab, ghi đúng A/ConfigMap/nguồn còn lại và chọn đường dọn theo lifecycle đã hiểu. Không xóa ApplicationSet cha để thay phép thử membership nếu chưa chốt ý định giữ/xóa app và resource.

## 15. Điều tra lỗi và kết quả cần đạt

| Quan sát | Điều nên kiểm tra |
|---|---|
| applicationsSync ghi create-only nhưng app vẫn update | Policy controller, override thực, đúng controller/instance và nguồn khác đang ghi |
| create-update giữ app nhưng owner tưởng đã dừng | App còn live, source/sync policy hiện có và operation |
| App mới vẫn tạo trong create-only | Đây là thao tác được cho phép theo policy |
| Không tạo app dù mode cho phép | Generator, duplicate name, project, quyền và dry-run |
| Đổi template tắt auto-sync nhưng app vẫn bật | Update có đang bị chặn hoặc field bị ignore không? |
| App được phép xóa nhưng treo Terminating | Finalizer, cleanup, quyền cluster và lỗi thực tế |
| Xóa cha kéo theo tác động ngoài dự kiến | ownerReferences, propagation/finalizer và kế hoạch xóa cha riêng |
| Chuyển sang sync làm nhiều app đổi | Chênh lệch desired/live đã tích lũy |
| Hai app cùng quản lý resource sau đổi tên | Công thức tên, app được giữ và resource identity |
| Condition thành công nhưng spec chưa giống preview | Policy chặn update hoặc khác biệt trong phạm vi được cho phép |

Khi gỡ lỗi, lần theo cấu hình process → policy riêng → policy được chọn → desired set → live Application → workload. Đọc đúng object và đúng nguồn có thẩm quyền trước khi sửa.

Bạn hoàn thành chủ đề khi giải thích được ma trận bốn chế độ, chứng minh policy nào có hiệu lực và dự đoán tác động thêm/sửa/bỏ một thành viên. Đồng thời cần nhận ra giới hạn của applicationsSync với workload, xóa cha và những đường thao tác khác để sử dụng nó đúng mục đích trong GitOps.