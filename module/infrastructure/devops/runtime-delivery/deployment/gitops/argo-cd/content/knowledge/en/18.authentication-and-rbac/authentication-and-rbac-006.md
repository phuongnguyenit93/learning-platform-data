# Phân biệt quyền xem, đồng bộ, cập nhật và xóa Application

## Mục tiêu và bối cảnh

Trong Argo CD, xem Application, yêu cầu sync, sửa cấu hình Application và xóa Application là những quyền khác nhau. Chúng không tạo thành một thang quyền đơn giản như “được sửa thì tự được sync”. Mỗi action có đối tượng và đường tác động riêng.

Bài học thuộc phần xác thực và RBAC của DEVOPS_ARGO_CD. Bạn sẽ thiết kế policy theo tác vụ, phân biệt Application CR với resource do nó quản lý và kiểm chứng bằng ConfigMap lab với bốn danh tính riêng.

Tình huống minh họa:

~~~text
Project: rbac-lab
Application: rbac-demo
Namespace của Application: argocd
Namespace workload: rbac-permission-lab

Người xem       → đọc trạng thái/cấu hình
Người đồng bộ   → yêu cầu áp dụng desired state
Người cập nhật  → đổi spec của Application
Người xóa       → kết thúc vòng đời Application
~~~

Cần hiểu cả quyền trực tiếp lẫn hệ quả của cơ chế tự động. Sync có thể prune resource. Update có thể dẫn đến auto-sync. Vì vậy tên action chưa đủ để kết luận phạm vi tác động cuối cùng lên cluster.

## 1. Cú pháp policy và đúng đối tượng

Policy cơ bản:

~~~text
p, <subject>, <resource>, <action>, <object>, <effect>
~~~

Ví dụ:

~~~text
p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow
~~~

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Subject | `lab-syncer` | User/account hoặc chủ thể policy |
| Resource RBAC | `applications` | Nhóm API resource của Argo CD |
| Action | `sync` | Hành động được kiểm tra |
| Object RBAC | `rbac-lab/rbac-demo` | Project và tên Application |
| Effect | `allow` | Cho phép khi policy phù hợp |

`rbac-lab` là AppProject, không phải namespace workload. `rbac-demo` là tên Application, không phải Deployment hoặc ConfigMap.

Với Application ở namespace khác control plane theo tính năng Applications in any namespace, object RBAC có dạng chứa namespace Application, ví dụ `<project>/<app-namespace>/<app-name>`. Đối chiếu cấu hình instance trước khi dùng pattern. [Argo CD Application-specific Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#application-specific-policy).

### 1.1. Tổng quyền không nằm trong một dòng CSV

Một account có thể nhận quyền từ default role, policy trực tiếp, role/group mapping và project role liên quan. Thêm một policy hẹp không tự thu hẹp các quyền rộng đã được cấp ở nơi khác.

Trước kiểm thử, cần biết:

- Danh tính thực đang được dùng.
- `policy.default` và các policy hợp nhất.
- Project và namespace của Application.
- Phiên bản và setting kế thừa fine-grained.
- Các quyền override, resource action, logs, exec nếu có.
- Credential Kubernetes mà Argo CD dùng để thực thi.

Không dùng account admin để chứng minh user thường đã bị giới hạn.

## 2. Bốn quyền chính không tự suy ra nhau

| Action | Cho phép ở lớp Application | Ví dụ thao tác | Không tự suy ra |
| --- | --- | --- | --- |
| `get` | Đọc thông tin/trạng thái qua API tương ứng | `argocd app get` | Quyền manual sync, sửa spec hoặc xóa Application |
| `sync` | Yêu cầu operation đồng bộ | `argocd app sync` | Quyền sửa spec lâu dài hoặc xóa Application CR |
| `update` | Cập nhật/patch Application | `argocd app set` | Quyền manual sync như một action riêng |
| `delete` | Xóa Application | `argocd app delete` | Quyền tạo lại Application hoặc mọi thao tác resource trực tiếp |

Trong thực tế, CLI/API còn có thể cần `get` trước khi làm một hành động. Ví dụ Sync API được đối chiếu lấy Application bằng quyền get rồi kiểm tra sync cùng điều kiện khác. [Mã Application API](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

Do đó role sync thường gồm get và sync. Nếu chỉ cấp sync rồi CLI lỗi đọc, hãy kiểm tra action/object cụ thể thay vì thêm wildcard.

### 2.1. Create là một chiều riêng

Người có update không tự được tạo Application mới. Người có delete không tự được dựng lại CR đã xóa. Tác vụ tạo Application qua API cần quyền create phù hợp.

ApplicationSet có thể tạo Application qua controller. Vì vậy quyền sửa/tạo ApplicationSet và nguồn generator cũng cần được xem; chỉ bỏ create Application trực tiếp chưa mô tả đầy đủ mọi đường tạo CR.

## 3. Quyền xem: get

Ví dụ chỉ xem một Application:

~~~text
p, lab-viewer, applications, get, rbac-lab/rbac-demo, allow
~~~

Quyền này phục vụ đọc spec, trạng thái sync/health, operation và các API quan sát phù hợp. Nó hữu ích cho người hỗ trợ vận hành mà không cần gửi manual sync hoặc sửa source/destination.

### 3.1. Xem Application khác xem logs hoặc exec

Các loại quyền cần phân biệt:

~~~text
applications, get
logs, get
exec, create
applications, action/<group>/<kind>/<action-name>
~~~

Get Application không mặc nhiên cấp terminal vào Pod hoặc action restart. Từ Argo CD 3.0, logs RBAC được thực thi theo cơ chế thay đổi so với một số bản cũ. [Thay đổi RBAC khi nâng cấp 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#fine-grained-rbac-for-application-update-and-delete-sub-resources).

Không cấp exec chỉ để xem trạng thái. Nếu cần logs, cấp đúng logs/get theo phạm vi và kiểm thử.

### 3.2. Dry-run sync vẫn là đường sync

Đọc thông tin hoặc xem diff khác với `app sync --dry-run`. Sync dry-run vẫn đi qua đường authorization của operation sync; chữ “dry-run” không biến thao tác thành get.

Refresh có thể yêu cầu controller đối soát lại. Nếu auto-sync đã được cấu hình, controller có thể hành động theo policy tự động khi quan sát desired state mới. Đây không phải bằng chứng user có get đã được cấp action manual sync.

## 4. Quyền đồng bộ: sync

Ví dụ:

~~~text
p, lab-syncer, applications, get, rbac-lab/rbac-demo, allow
p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow
~~~

Người này có thể yêu cầu đồng bộ trong điều kiện mà instance/Application cho phép. AppProject, sync window, credential và admission vẫn liên quan đến kết quả.

### 4.1. Sync có thể tạo, sửa và xóa resource

Một operation có thể:

- Tạo resource còn thiếu.
- Cập nhật resource hiện có.
- Prune resource dư khi được chọn/cho phép.
- Chạy hook.
- Tái tạo resource qua Force/Replace phù hợp.
- Kích hoạt tác động ngoài Kubernetes qua hook/controller.

Vì vậy:

~~~text
Không có applications, delete
không có nghĩa mọi operation sync đều không thể xóa resource.
~~~

Delete Application kiểm soát API xóa Application. Nó không là công tắc tắt prune, hook hoặc recreate trong mọi sync.

Nếu yêu cầu là giữ dữ liệu/resource quan trọng, phải phối hợp Git review, resource policy, sync options, quyền Kubernetes và quy trình vòng đời. Chỉ bỏ delete khỏi role sync chưa đủ.

### 4.2. Revision được phép sync cần xem cấu hình

Không mặc định rằng người chỉ có sync luôn bị giới hạn vào đúng một commit trong spec.

Ở phiên bản hỗ trợ, setting sau yêu cầu override khi đồng bộ revision khác cấu hình Application:

~~~yaml
data:
  application.sync.requireOverridePrivilegeForRevisionSync: "true"
~~~

Setting nằm trong `argocd-cm`. Khi không bật hoặc ở bản chưa có cơ chế này, ranh giới revision có thể khác. Đọc giá trị live và kiểm thử đúng release.

Quyền override còn liên quan việc gửi manifest local thay nguồn cấu hình. Không cấp nó như một phần mặc định của role release nếu tác vụ không cần. [Argo CD override action](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

Đây là setting cấp instance; thay đổi trên hệ thống dùng chung cần đánh giá consumer liên quan.

### 4.3. Rollback và resource action cần đánh giá riêng

Quyền rollback riêng có thể là tính năng opt-in theo phiên bản/cấu hình. Khi chưa bật, rollback có thể vẫn dùng kiểm tra sync để giữ tương thích.

Không kết luận rằng thiếu action literal rollback chắc chắn chặn mọi rollback. Ghi nhận setting và kiểm tra trên lab phù hợp.

Resource action như restart Deployment thường có action dạng `action/<group>/<kind>/<action-name>`. Nó khác sync lại desired state.

### 4.4. Không có sync vẫn có thể có triển khai từ tác nhân khác

Auto-sync của controller, Git được người khác sửa, Application cha hoặc pipeline khác là các đường tác động riêng.

Nếu user không có sync mà workload vẫn cập nhật, kiểm tra operation initiator, revision và policy tự động trước khi kết luận RBAC bị bỏ qua.

## 5. Quyền cập nhật: update

Ví dụ:

~~~text
p, lab-editor, applications, get, rbac-lab/rbac-demo, allow
p, lab-editor, applications, update, rbac-lab/rbac-demo, allow
~~~

Quyền này cho phép cập nhật Application qua API tương ứng, chẳng hạn đổi target revision, Helm parameters hoặc sync policy trong giới hạn kiểm tra còn lại.

`argocd app set` thay tham số/cấu hình Application; nó không chỉ là một lần apply workload. [Tham chiếu argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

### 5.1. Sửa spec và gửi operation là hai bước khác nhau

Khi auto-sync tắt:

~~~text
Editor đổi targetRevision từ SHA_A sang SHA_B
→ Application spec thay đổi
→ Controller có thể báo OutOfSync
→ Workload chưa nhất thiết đổi
→ Syncer gửi operation
→ Resource được áp dụng từ SHA_B
~~~

Đây là mô hình dùng trong lab để phân biệt update và manual sync. Nó phụ thuộc các đường tự động khác đã được hiểu và kiểm soát.

### 5.2. Update có thể dẫn đến triển khai gián tiếp

Người có quyền update có thể thay các field liên quan nguồn hoặc sync policy trong phạm vi API/project cho phép. Nếu auto-sync hoạt động, thay đổi spec có thể dẫn đến controller triển khai mà không cần người đó gửi manual sync.

Do đó:

~~~text
Không có applications, sync
không chứng minh người có update rộng không thể ảnh hưởng triển khai.
~~~

Nếu yêu cầu là “chỉ sửa một parameter, không được đổi source hoặc bật auto-sync”, action update thông thường không phải field-level ACL cho từng JSON pointer. Cần thiết kế nguồn khai báo, quy trình hoặc kiểm soát bổ sung phù hợp.

`update/*` trong fine-grained resource RBAC cũng không có nghĩa chỉ sửa một field của `Application.spec`. Nó là quyền đối với managed resource, trình bày ở phần 7.

### 5.3. Update phải xét nguồn sở hữu và project

Application do ApplicationSet/cha quản lý có thể bị ghi đè sau sửa live. Cần sửa template/manifest ở đúng nguồn để thay đổi bền vững.

Đổi AppProject còn liên quan quyền và policy của project đích. Update không là quyền tự động vượt mọi kiểm tra source/destination.

## 6. Quyền xóa: delete

Ví dụ:

~~~text
p, lab-deleter, applications, get, rbac-lab/rbac-demo, allow
p, lab-deleter, applications, delete, rbac-lab/rbac-demo, allow
~~~

Đây là quyền gửi yêu cầu xóa Application. Kết quả đối với workload phụ thuộc lựa chọn cascade và finalizer.

### 6.1. Cascade và non-cascade có kết quả khác nhau

~~~powershell
argocd app delete rbac-demo --cascade=true --propagation-policy foreground --argocd-context lab-deleter
~~~

có thể dẫn đến controller cleanup resource Application quản lý.

~~~powershell
argocd app delete rbac-demo --cascade=false --argocd-context lab-deleter
~~~

thể hiện ý định xóa Application và giữ resource theo cơ chế non-cascade. API Argo CD xử lý resources finalizer tương ứng trước khi delete.

Đây là hai lựa chọn, không chạy liên tiếp để thử trên cùng Application. [Argo CD App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Không có role update riêng không có nghĩa đường API delete không được điều chỉnh finalizer nội bộ cần cho lựa chọn xóa. Authorization được đánh giá theo API và trách nhiệm controller, không phải một danh sách verb Kubernetes mà user phải có trực tiếp.

### 6.2. Delete Application vẫn có thể kéo theo xóa workload

Khi cascade, Application deletion là đầu vào cho cleanup của controller. Không nên giả định mỗi resource bị cleanup lại đòi user có thêm policy fine-grained delete trực tiếp.

Điều này khác thao tác chọn một Pod/Deployment trong resource tree và xóa riêng resource đó. Hai đường authorization cần được tách biệt.

### 6.3. Delete không tự tạo lại hay phục hồi dữ liệu

Người có delete không tự có create để dựng lại CR đã xóa. Resource bị cascade không tự trở lại khi đổi role hoặc đóng hộp thoại.

Nếu nguồn Git/generator vẫn yêu cầu Application tồn tại, CR có thể được tạo lại bởi controller khác. Muốn decommission phải xử lý nguồn sở hữu và dữ liệu, không chỉ cấp delete rồi xóa live.

## 7. Application khác resource của Application

Ví dụ `rbac-lab/rbac-demo` quản lý Deployment và ConfigMap trong namespace `rbac-permission-lab`.

~~~text
Đổi Application.spec.source.targetRevision
→ update trên Application

Patch Deployment live từ resource tree
→ update/<group>/<kind>/<namespace>/<name>

Xóa Pod riêng từ resource tree
→ delete/<group>/<kind>/<namespace>/<name>
~~~

### 7.1. Mặc định fine-grained từ v3

Từ Argo CD 3.0, update/delete ở cấp Application mặc định không tự cấp quyền update/delete trực tiếp mọi managed resource.

Dạng action chi tiết:

~~~text
<action>/<group>/<kind>/<namespace>/<name>
~~~

Ví dụ chỉ cho xóa Pod trong một Application:

~~~text
p, pod-maintainer, applications, get, rbac-lab/rbac-demo, allow
p, pod-maintainer, applications, delete/*/Pod/rbac-permission-lab/*, rbac-lab/rbac-demo, allow
~~~

Quyền này không tự cho xóa Application. Với core API group rỗng, action cụ thể có thể có hai dấu slash liền nhau như `delete//Pod/...`.

Trước v3 hoặc khi khôi phục hành vi kế thừa cũ:

~~~yaml
data:
  server.rbac.disableApplicationFineGrainedRBACInheritance: "false"
~~~

allow update/delete ở cấp Application có thể được dùng cho sub-resource. Khi đó deny fine-grained có thể không đạt ý định nếu allow cấp Application đã được chấp nhận.

Đọc setting ở `argocd-cm` và release đang chạy, không chỉ policy CSV. [Hướng dẫn nâng cấp 2.14 → 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#fine-grained-rbac-for-application-update-and-delete-sub-resources).

### 7.2. Glob RBAC không coi slash là separator

Pattern quá ngắn có thể match nhiều vị trí ngoài dự kiến. Viết đủ group/kind/namespace/name và thử cả giá trị ngoài phạm vi.

Ví dụ:

~~~text
delete/*/Pod/rbac-permission-lab/*
~~~

Không dùng cách hiểu pattern `sourceRepos` để suy ra glob RBAC giống hệt. Một ca match đúng không chứng minh pattern không match dư.

### 7.3. Sửa resource live không tự sửa Git

Xóa Pod không xóa Deployment hoặc manifest Git; Kubernetes có thể tạo Pod thay thế.

Patch resource live có thể tạo drift rồi self-heal hoặc sync sau ghi lại desired state. Cần xác định thao tác nhằm chẩn đoán tạm thời, xử lý sự cố hay thay đổi lâu dài.

## 8. Thiết kế bốn vai trò theo tác vụ

Phần cấu hình mẫu:

~~~yaml
data:
  policy.application-rights-lab.csv: |
    p, lab-viewer, applications, get, rbac-lab/rbac-demo, allow

    p, lab-syncer, applications, get, rbac-lab/rbac-demo, allow
    p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow

    p, lab-editor, applications, get, rbac-lab/rbac-demo, allow
    p, lab-editor, applications, update, rbac-lab/rbac-demo, allow

    p, lab-deleter, applications, get, rbac-lab/rbac-demo, allow
    p, lab-deleter, applications, delete, rbac-lab/rbac-demo, allow
~~~

Hợp nhất vào `argocd-rbac-cm`, không thay toàn bộ ConfigMap. Các subject có thể là local account lab đã chuẩn bị; với SSO cần định danh/mapping thật.

| Danh tính | get | sync | update Application | delete Application |
| --- | --- | --- | --- | --- |
| lab-viewer | Có | Không | Không | Không |
| lab-syncer | Có | Có | Không | Không |
| lab-editor | Có | Không | Có | Không |
| lab-deleter | Có | Không | Không | Có |

Đây là ma trận action API trực tiếp trong điều kiện lab. Nó không diễn tả hết hệ quả gián tiếp như update dẫn đến auto-sync hoặc delete cascade.

Quyền create, logs, exec, resource action, override, rollback, managed-resource update/delete và quản trị connection entry phải được quyết định riêng. Không thêm `applications, *` chỉ vì một tác vụ chưa được xác định rõ.

## 9. Thực hành với hai revision

### 9.1. Điều kiện

| Thành phần | Giá trị lab |
| --- | --- |
| Argo CD contexts | `lab-viewer`, `lab-syncer`, `lab-editor`, `lab-deleter` |
| Context quản trị | `lab-admin` |
| Kubernetes context | `lab-k8s` |
| Project/Application | `rbac-lab/rbac-demo` |
| Namespace workload | `rbac-permission-lab` |

Bốn context dùng bốn danh tính với đúng policy. Không để biến môi trường token của một user ghi đè context khác. Kiểm tra identity và quyền mặc định trước khi diễn giải.

Application độc lập, không bị AppSet/cha ghi đè. Auto-sync tắt, không hook, Force/Replace hoặc dữ liệu thật. Project chỉ cho nguồn lab, namespace lab và ConfigMap.

Namespace workload được quản trị viên tạo sẵn ngoài tập manifest của Application.

### 9.2. Chuẩn bị hai commit

Commit `SHA_A` của đường dẫn `rbac-demo`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rbac-marker
  namespace: rbac-permission-lab
data:
  revision: A
~~~

Commit `SHA_B` chỉ đổi:

~~~yaml
data:
  revision: B
~~~

Dùng SHA đầy đủ, giữ nguyên tọa độ ConfigMap và không dùng một branch tiếp tục thay đổi trong lúc thử.

Project lab:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rbac-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/argocd-permissions.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rbac-permission-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rbac-demo
  namespace: argocd
spec:
  project: rbac-lab
  source:
    repoURL: https://git.example.com/lab/argocd-permissions.git
    targetRevision: REPLACE_WITH_SHA_A
    path: rbac-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: rbac-permission-lab
~~~

Thay URL/SHA thật. Không có automated. Quản trị viên tạo/sync baseline A, lưu UID của Application và ConfigMap.

### 9.3. Hỏi quyền theo từng danh tính

~~~powershell
argocd account can-i get applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i sync applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i update applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i delete applications rbac-lab/rbac-demo --argocd-context lab-viewer
~~~

Lặp lại với ba context khác, so với ma trận phần 8. Ghi kết quả yes/no cùng identity, không chỉ exit code cuối.

`can-i` kiểm tra tuple authorization được hỏi, không chạy toàn bộ validation endpoint hoặc kiểm tra manifest/destination. Với cơ chế fine-grained inheritance, cần xem đường API resource thật khi kết luận quyền thực hiện một thao tác.

### 9.4. Viewer đọc được nhưng sync bị từ chối

~~~powershell
argocd app get rbac-demo --argocd-context lab-viewer
if ($LASTEXITCODE -ne 0) { throw 'Viewer chưa đọc được Application' }

$viewerSyncOutput = argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-viewer 2>&1
$viewerSyncExit = $LASTEXITCODE
$viewerSyncOutput
if ($viewerSyncExit -eq 0) { throw 'Viewer sync được ngoài ma trận thiết kế' }
~~~

Đọc message để xác nhận action sync bị RBAC từ chối. Lỗi mạng/token không chứng minh ca negative đúng.

### 9.5. Syncer sync được nhưng không đổi spec

~~~powershell
argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-syncer
if ($LASTEXITCODE -ne 0) { throw 'Syncer chưa thực hiện được tác vụ hợp lệ' }
~~~

Thay placeholder bằng SHA_B thật trước khi thử:

~~~powershell
$syncerSetOutput = argocd app set rbac-demo --revision REPLACE_WITH_SHA_B --argocd-context lab-syncer 2>&1
$syncerSetExit = $LASTEXITCODE
$syncerSetOutput
if ($syncerSetExit -eq 0) { throw 'Syncer sửa được spec ngoài thiết kế' }
~~~

Quản trị viên đọc `targetRevision` live, xác nhận vẫn SHA_A. Nếu bất ngờ thành công, dừng để xem tổng quyền.

Đây là thử update spec, khác việc chỉ định revision cho một lần sync. Không dùng kết quả này để suy ra setting revision override đã bật.

### 9.6. Editor đổi spec nhưng chưa đổi workload

~~~powershell
argocd app set rbac-demo --revision REPLACE_WITH_SHA_B --argocd-context lab-editor
if ($LASTEXITCODE -ne 0) { throw 'Editor chưa sửa được spec lab' }

argocd app get rbac-demo --refresh --argocd-context lab-editor
if ($LASTEXITCODE -ne 0) { throw 'Editor chưa đọc được Application sau cập nhật' }
~~~

Quản trị viên kiểm chứng:

- Spec targetRevision là SHA_B.
- Auto-sync vẫn tắt.
- ConfigMap live còn revision A.
- Không có operation tự động/ngoài lab vừa triển khai B.

Editor thử sync phải bị từ chối:

~~~powershell
$editorSyncOutput = argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-editor 2>&1
$editorSyncExit = $LASTEXITCODE
$editorSyncOutput
if ($editorSyncExit -eq 0) { throw 'Editor sync được ngoài ma trận thiết kế' }
~~~

Không bật auto-sync trong phép thử. Mục tiêu là phân biệt update và manual sync dưới điều kiện đã xác định.

### 9.7. Syncer áp dụng revision B đã cấu hình

~~~powershell
argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-syncer
if ($LASTEXITCODE -ne 0) { throw 'Không sync được revision B' }

$rawMarker = kubectl --context lab-k8s -n rbac-permission-lab get configmap rbac-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được marker' }

$marker = $rawMarker | ConvertFrom-Json
if ($marker.data.revision -ne 'B') { throw 'Marker chưa phản ánh revision B' }
$markerUidBeforeDelete = $marker.metadata.uid
~~~

Đối chiếu operation revision với SHA_B. Cùng tên không đủ chứng minh resource không bị tạo lại, nên giữ UID cho bước cuối.

Trong môi trường GitOps thật, thay đổi bền vững phải được đưa về nguồn khai báo đúng. Lab dùng Application độc lập để cô lập action; kết thúc cần lưu cấu hình mong muốn hoặc dọn đúng phạm vi.

### 9.8. Deleter xóa CR theo non-cascade

Chỉ thực hiện sau các phép thử trước:

~~~powershell
argocd app delete rbac-demo --cascade=false --argocd-context lab-deleter
if ($LASTEXITCODE -ne 0) { throw 'Yêu cầu xóa Application lab thất bại' }
~~~

Quản trị viên đọc lại:

~~~powershell
$appRemaining = kubectl --context lab-k8s -n argocd get application rbac-demo --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được Application sau xóa' }

$rawKeptMarker = kubectl --context lab-k8s -n rbac-permission-lab get configmap rbac-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được resource cần giữ' }

$keptMarker = $rawKeptMarker | ConvertFrom-Json
if ($appRemaining) { throw 'Application vẫn còn; đọc trạng thái và finalizer' }
if ($keptMarker.metadata.uid -ne $markerUidBeforeDelete) { throw 'Marker đổi UID ngoài dự kiến' }
if ($keptMarker.data.revision -ne 'B') { throw 'Dữ liệu marker không đúng' }
~~~

Kỳ vọng Application không còn sau khi xóa hoàn tất, marker giữ cùng UID và dữ liệu B. Nếu còn finalizer khác, quan sát nguyên nhân thay vì coi API đã hoàn tất ngay.

Kết quả chứng minh delete Application và non-cascade trong lab. Nó không chứng minh deleter không thể tác động workload khi chọn cascade ở tình huống khác.

Không dùng cascade trên ứng dụng thật để kiểm tra ma trận. Chỉ thực hành trên tài nguyên lab được kiểm soát.

### 9.9. Bảng bằng chứng

| Bằng chứng | Điều được chứng minh |
| --- | --- |
| Viewer get thành công, sync bị RBAC chặn | get khác sync |
| Syncer sync được, app set bị chặn | sync khác update spec |
| Editor đổi spec sang B, live còn A khi auto-sync tắt | update chưa là manual sync |
| Syncer sau đó áp dụng B | Operation theo input đã cấu hình |
| Deleter xóa CR non-cascade, marker giữ UID | delete có lựa chọn vòng đời resource |
| Đã ghi setting/default role/release | Kết luận có điều kiện cấu hình rõ |

## 10. Những lớp khác làm kết quả thay đổi

### 10.1. Kubernetes trực tiếp và core mode

Người có kubeconfig phù hợp có thể dùng kubectl sửa/xóa Application CR hoặc workload qua một đường khác Argo CD API.

`argocd --core` dùng mô hình Kubernetes trực tiếp. Không dùng nó trong lab để kiểm chứng Argo CD API RBAC.

Nếu thao tác thành công ngoài ma trận, ghi rõ công cụ, mode, token/context và API trước khi kết luận policy lỗi.

### 10.2. Git và controller tự động

Người không có sync có thể sửa Git mà controller auto-sync theo policy đã bật. Người không có update trực tiếp có thể ảnh hưởng nguồn sinh Application.

Cần mô tả đủ ai sửa desired state, ai chọn revision, ai gửi operation và controller dùng credential gì. Một action API riêng không thay toàn bộ mô hình quyền.

### 10.3. Project, sync window và admission

`can-i sync` trả yes chưa bảo đảm operation thực thi. Project có thể chặn source/destination/resource; window chặn thời điểm; Kubernetes RBAC/admission từ chối apply.

Ngược lại, sync thất bại chưa chứng minh thiếu action sync. Đọc error và operation để xác định lớp.

## 11. Chẩn đoán và thiết kế policy

| Tình huống | Cách phân tích |
| --- | --- |
| Có sync nhưng CLI không đọc được app | Get, object project/namespace/app và identity |
| Xem app nhưng không thấy logs | Logs/get, default role và phiên bản |
| Có update nhưng workload chưa đổi | Spec, auto-sync, diff và operation |
| Không có sync nhưng workload cập nhật | Auto-sync, Git/cha/AppSet và initiator |
| Không có delete nhưng resource bị xóa | Prune, hook, recreate, owner/namespace hoặc controller khác |
| Delete app được nhưng không xóa riêng Pod được | Fine-grained default v3 và action resource |
| Deny Pod không hiệu quả khi có delete app | Inheritance setting và policy rộng khác |
| Có update/* nhưng không sửa Application spec được | Resource action khác update cấp Application |
| can-i được nhưng API từ chối | Validation/project/window/backend hoặc tuple chưa mô tả đúng endpoint |
| Xóa app rồi nó xuất hiện lại | Nguồn sinh vẫn yêu cầu CR tồn tại |

Một policy tốt bắt đầu từ tác vụ:

~~~text
Đọc đúng ứng dụng
Đồng bộ trong phạm vi nguồn/revision được quản lý
Sửa cấu hình theo quy trình đã xác định
Xóa theo quyết định vòng đời và dữ liệu
~~~

Sau đó mới chọn action/object. Không dùng wildcard để thay cho một tác vụ chưa rõ.

## 12. Tự kiểm tra và tiêu chí hoàn thành

**Có update thì có sync không?**

Không tự động ở action API. Nhưng update có thể dẫn đến triển khai qua auto-sync hoặc thay cấu hình, nên phải xét workflow.

**Không có delete thì sync chắc chắn không xóa resource?**

Không. Prune, hook hoặc recreate có thể xóa qua operation sync.

**Delete Application có giống xóa Pod trong resource tree không?**

Không. Đây là hai đường API và vòng đời khác nhau; fine-grained cần được đánh giá theo phiên bản và setting.

**Get Application có cấp exec không?**

Không mặc nhiên. Logs, exec và resource action có quyền riêng.

**Sync có bị khóa vào targetRevision ở mọi bản không?**

Không nên giả định. Kiểm tra revision override setting, quyền override, auto-sync và API phiên bản.

**can-i trả yes có chứng minh workload sẽ triển khai được không?**

Không. Đó là authorization theo tuple, còn project, validation, window và backend.

Bạn hoàn thành bài khi:

- Phân biệt được get/sync/update/delete ở cấp Application.
- Viết object RBAC đúng project/namespace/name.
- Giải thích tác động gián tiếp của sync, update và cascade.
- Tách Application khỏi quyền resource chi tiết.
- Ghi nhận setting inheritance/override và release.
- Kiểm chứng bốn danh tính bằng positive/negative test lab.
- Đọc error theo lớp thay vì mở wildcard để chữa.
- Nhận diện các đường Kubernetes/Git/controller ngoài thao tác API đang thử.

Quyền Application cần được thiết kế theo hành động và vòng đời thực tế. Phân chia get, sync, update và delete hữu ích khi đi cùng AppProject, nguồn Git được quản lý và bằng chứng kiểm thử trên đúng danh tính, phiên bản, cơ chế tự động.
