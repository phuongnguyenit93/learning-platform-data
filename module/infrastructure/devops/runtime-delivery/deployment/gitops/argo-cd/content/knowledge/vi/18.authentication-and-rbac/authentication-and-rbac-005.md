# Viết policy RBAC theo resource, action và đối tượng đích

Một yêu cầu như “cho nhóm Catalog quyền triển khai staging” chưa đủ để viết policy chính xác. Cần biết nhóm dùng danh tính nào, thực hiện hành động gì và trên Application hoặc đối tượng Argo CD nào.

RBAC của Argo CD biểu đạt những quyết định đó bằng policy. Ba thành phần dễ nhầm nhất là **resource**, **action** và **object**: resource không phải lúc nào cũng là Kubernetes kind, action không phải mọi verb quen thuộc của kubectl và object có định dạng phụ thuộc resource đang xét.

Bài thuộc chương **Xác thực và RBAC** của module **DEVOPS_ARGO_CD**, tập trung vào đọc/viết policy, giới hạn phạm vi và kiểm chứng cả quyền được phép lẫn quyền phải bị từ chối.

## 1. Chuyển yêu cầu thành một request có thể kiểm tra

Giả sử yêu cầu là:

```text
Nhóm phát hành Catalog được xem và sync catalog-api ở staging.
Nhóm này chưa cần sửa source/destination hoặc xóa Application.
```

Tách thành các request:

| Chủ thể | Resource | Action | Object |
|---|---|---|---|
| Nhóm phát hành | applications | get | catalog-staging/catalog-api |
| Nhóm phát hành | applications | sync | catalog-staging/catalog-api |
| Nhóm phát hành | applications | update | catalog-staging/catalog-api |
| Nhóm phát hành | applications | delete | catalog-staging/catalog-api |

Hai dòng đầu là nhu cầu cho phép. Hai dòng sau là trường hợp phải được kiểm tra để phát hiện việc cấp rộng ngoài ý định.

### Đừng bắt đầu bằng wildcard

Nếu chưa biết app nào cần thao tác, `applications, *, *` chỉ che thiếu thông tin bằng quyền rộng. Chốt nhiệm vụ, tên đối tượng và vòng đời của danh tính trước khi tổng quát hóa thành pattern.

Một policy dễ review cần được diễn đạt thành câu bình thường, ví dụ: “role phát hành được sync đúng Application catalog-api của project catalog-staging”.

## 2. Cú pháp p và g phục vụ hai việc khác nhau

Policy cho phép/từ chối:

```text
p, subject, resource, action, object, effect
```

Binding tới role:

```text
g, user-or-group, role
```

Ví dụ cho nhóm SSO:

```csv
p, role:catalog-release, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-release, applications, sync, catalog-staging/catalog-api, allow
g, org:catalog-releasers, role:catalog-release
```

`p` định nghĩa quyền của role. `g` nối giá trị group thực tế với role đó. Tên group trong ví dụ phải khớp claim mà cấu hình xác thực/RBAC thực sự cung cấp.

Cú pháp policy và cấu trúc request được mô tả trong [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Đọc một dòng đầy đủ

| Vị trí | Giá trị ví dụ | Cách đọc |
|---|---|---|
| subject | role:catalog-release | Vai trò nhận policy |
| resource | applications | Nhóm đối tượng phân quyền Argo CD |
| action | sync | Hành động được yêu cầu |
| object | catalog-staging/catalog-api | Đối tượng/phạm vi được xét |
| effect | allow | Cho phép khi điều kiện matching phù hợp |

Giữ đủ các trường và phân cách rõ. Khi nằm trong ConfigMap, dùng block scalar để mỗi dòng CSV được giữ nguyên, không chuyển chúng thành một danh sách YAML sai schema.

### Binding không tự cấu hình đăng nhập

`g, org:catalog-releasers, role:catalog-release` không tạo một group trong IdP và không tạo local account có mật khẩu. Nó chỉ có tác dụng khi danh tính/claims phù hợp tham gia đường xác thực thực tế.

Với local account, xác định subject và cách policy được áp dụng theo cấu hình tài khoản. Tránh đặt tên tài khoản trùng những group do người dùng bên ngoài có thể tự kiểm soát rồi suy rằng chúng không liên quan.

## 3. Resource nói về API phân quyền của Argo CD

Một số resource thường gặp:

| Resource | Nội dung được kiểm soát trong bài |
|---|---|
| applications | Application và những thao tác ứng dụng tương ứng |
| projects | AppProject qua API Argo CD |
| applicationsets | Thao tác ApplicationSet theo phạm vi được đánh giá |
| logs | Đọc log workload qua Argo CD |
| exec | Chạy terminal/exec qua Argo CD |
| clusters | Mục đăng ký cluster trong Argo CD |
| repositories | Mục repository do Argo CD quản lý |

Không viết `deployments, sync` chỉ vì Application tạo Deployment. Request của một lần sync Application được đánh giá theo resource/action của Argo CD, còn quyền Kubernetes thực thi phía dưới là lớp khác.

### Không chuyển nguyên Kubernetes verb sang Argo CD

Kubernetes quen dùng get/list/watch/patch. Một màn hình danh sách Argo CD không nhất thiết yêu cầu một action tên `list` trong policy. Dùng resource/action mà API Argo CD hỗ trợ cho thao tác tương ứng.

Bảng action hợp lệ và các alias của công cụ kiểm tra có thể thay đổi theo phiên bản. Mã CLI chính thức có kiểm tra resource/action và hỗ trợ các dạng đường action tương ứng. [RBAC command implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/cmd/argocd/commands/admin/settings_rbac.go).

### Policy Argo CD không cấp kubeconfig

Cho một người quyền `clusters, get` để xem mục cluster trong Argo CD không tự cấp cho họ credential Kubernetes để chạy kubectl. Tương tự, quyền sync của người dùng không tự tăng quyền API của controller trên cluster.

Khi operation thất bại, phân biệt request bị RBAC Argo CD từ chối với controller bị Kubernetes API từ chối.

## 4. Action cần đúng loại thao tác

Những action tiêu biểu:

| Action | Ý nghĩa cần review |
|---|---|
| get | Đọc đối tượng hoặc thông tin phù hợp |
| create | Tạo đối tượng qua API tương ứng |
| update | Thay đổi đối tượng tương ứng |
| delete | Yêu cầu xóa đối tượng tương ứng |
| sync | Yêu cầu đồng bộ Application |
| action/... | Thực hiện resource action có tên |
| override | Khả năng override theo cơ chế/phiên bản |
| rollback | Quyền rollback riêng khi cơ chế tương ứng được bật |

Không coi `get` ngầm cấp `sync`, hoặc `sync` là tên khác của `update Application`. Cấp đúng hai action nếu workflow cần đọc kết quả và yêu cầu đồng bộ.

### Sync có tác động vận hành

Sync có thể cập nhật workload, chạy hook và thực hiện lifecycle theo cấu hình/operation được phép. Nó cần được cấp theo trách nhiệm phát hành, không như một phép quan sát vô hại.

Các action đặc biệt phải được review theo hành vi thực tế, không chỉ theo tên nút trong UI. Nếu một pipeline lỗi vì thiếu một khả năng cụ thể, xác định request đang bị từ chối trước khi thay action thành `*`.

### Rollback phụ thuộc cấu hình quyền riêng

Tài liệu hiện hành mô tả `server.rbac.rollback.enforce.enable`. Khi chưa bật kiểm tra rollback riêng, rollback tiếp tục dùng quyền sync để tương thích. Do đó thiếu một dòng `rollback` không tự chứng minh người có sync đã bị chặn rollback.

Khi yêu cầu tách người phát hành và người rollback, kiểm chứng phiên bản/cấu hình và đường request thật. [Separate Rollback Permission](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#enabling-separate-rollback-permission).

## 5. Object có định dạng theo resource

Với Application trong namespace control plane, object thường là:

```text
<project>/<application-name>
```

Ví dụ:

```csv
p, role:catalog-reader, applications, get, catalog-staging/catalog-api, allow
```

Ở đây `catalog-staging` là tên AppProject. Không thay nó bằng namespace workload chỉ vì hai giá trị thường được đặt giống nhau.

Một số ví dụ object khác:

| Resource | Object ví dụ | Điều cần nhớ |
|---|---|---|
| applications | catalog-staging/catalog-api | Project và Application |
| projects | catalog-staging | Tên project |
| logs | catalog-staging/catalog-api | Phạm vi Application có logs |
| exec | catalog-staging/catalog-api | Phạm vi Application có workload được exec |
| clusters, không gắn project | https://api.example.com:6443 | Server URL của mục cluster |
| clusters, gắn project | catalog-staging/https://api.example.com:6443 | Project và server URL theo cơ chế tương ứng |

Không dùng cùng một mẫu `<project>/<app>` cho mọi resource. Trước khi viết policy repository, extension hoặc resource khác, xác minh object identity mà API đang đánh giá.

### Applications ở namespace khác

Khi Application CR nằm ngoài namespace control plane theo tính năng được bật, object policy có thể có dạng:

```text
<project>/<application-namespace>/<application-name>
```

Ví dụ:

```csv
p, role:catalog-reader, applications, get, catalog-staging/catalog-apps/catalog-api, allow
```

Namespace ở giữa là nơi chứa Application CR. Với Application trong control plane vẫn có quy tắc tương thích hai thành phần. [Applications in any namespace — RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

### Applicationset cần được hiểu theo phạm vi tạo app

ApplicationSet không đơn giản là một Application nhiều resource. Khi viết policy cho nó, đọc cách API xác định project/phạm vi Application có thể được sinh ra. Không cho phép quản lý ApplicationSet chỉ để giải quyết lỗi sync một Application mà chưa xác định nhu cầu.

## 6. Tách quyền Application và thao tác resource bên dưới

Ở cơ chế fine-grained hiện hành, action thao tác resource có dạng:

```text
<action>/<group>/<kind>/<namespace>/<name>
```

Ví dụ một quyền xóa Pod của app, dành cho nhu cầu vận hành đã review:

```csv
p, role:catalog-pod-operator, applications, delete//Pod/catalog-staging/*, catalog-staging/catalog-api, allow
```

Đọc hai phạm vi độc lập:

| Phần | Phạm vi |
|---|---|
| object catalog-staging/catalog-api | Application mà request thuộc về |
| action delete//Pod/catalog-staging/* | Loại thao tác và Pod namespace/name được matching |

Dấu `//` biểu đạt group rỗng của core API trước kind Pod. Không tự thêm `v1` vào chỗ API group chỉ vì apiVersion của Pod là v1.

### Xóa Application khác với xóa một Pod

Policy sau nói về Application:

```csv
p, role:catalog-app-owner, applications, delete, catalog-staging/catalog-api, allow
```

Không coi nó là policy chỉ xóa một resource bên trong app. Xóa Application còn có thể kéo theo cascading deletion theo cấu hình/lifecycle tương ứng.

Vì vậy một deny cho thao tác Pod không phải cơ chế sao lưu hoặc bảo vệ tài sản khi người dùng vẫn có quyền xóa Application theo một đường khác.

### Kiểm tra hành vi tương thích của phiên bản

Argo CD trước v3 và cấu hình duy trì inheritance có thể đánh giá quyền update/delete của Application đối với resource bên dưới khác cơ chế fine-grained mặc định mới.

Đọc `server.rbac.disableApplicationFineGrainedRBACInheritance` và hướng dẫn phiên bản trước khi kết luận một policy update/delete đã được tách phạm vi như mong muốn. Kiểm chứng cả Application và subresource action.

Không cấp `update/*` hoặc `delete/*` chỉ vì dễ khớp; chúng mở rộng những thao tác bên dưới Application và cần mục đích cụ thể.

## 7. Resource action, logs và exec là các quyền riêng

Ví dụ cho phép action restart Deployment của một Application:

```csv
p, role:catalog-restarter, applications, action/apps/Deployment/restart, catalog-staging/catalog-api, allow
```

`restart` ở đây là resource action có đường tên tương ứng, không phải action RBAC cấp cao tên `restart` đứng riêng.

Action cần được cung cấp/hỗ trợ cho loại resource và phiên bản. Nội dung action quyết định thao tác thực tế, nên quyền gọi action phải được review cùng hành vi của action đó. [Resource Actions](https://argo-cd.readthedocs.io/en/stable/operator-manual/resource_actions/).

### Đọc logs

```csv
p, role:catalog-log-reader, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-log-reader, logs, get, catalog-staging/catalog-api, allow
```

Ví dụ cấp khả năng đọc thông tin app và logs cần thiết. Không suy rằng mọi role get Application đều cần exec.

### Exec qua Argo CD

```csv
p, role:catalog-terminal, applications, get, catalog-staging/catalog-api, allow
p, role:catalog-terminal, exec, create, catalog-staging/catalog-api, allow
```

Đây là một khả năng vận hành mạnh hơn quan sát trạng thái. Chỉ cấp khi có trách nhiệm tương ứng và những thành phần server/Kubernetes cần thiết đã được cấu hình đúng.

Object của quyền này có phạm vi Application; không thêm tên Pod vào cuối object theo suy đoán rồi kết luận đã giới hạn được một Pod cụ thể. Dùng định dạng và khả năng mà API thực sự hỗ trợ.

## 8. Matching wildcard không giống đường dẫn filesystem

Trong glob mode, dấu `/` không tự làm ranh giới segment như người dùng thường mong đợi từ filesystem.

Hệ quả cần review:

```csv
p, role:catalog-reader, applications, get, catalog-staging/*, allow
```

Rule này chủ đích mở phạm vi project và app tương ứng, kể cả các app mới phù hợp pattern. Khi dùng Application ở namespace khác, không suy rằng wildcard chỉ khớp đúng một thành phần sau dấu `/`.

Với action resource, pattern rút gọn có thể khớp rộng hơn ý định. Giữ đủ group/kind/namespace/name và kiểm tra những chuỗi gần giống nhưng phải bị từ chối.

### Glob và regex là lựa chọn cấu hình

`policy.matchMode` xác định matcher được dùng. Không đặt một dòng giống regex vào cấu hình glob rồi kỳ vọng ký hiệu được hiểu như regex.

Đổi match mode có thể ảnh hưởng cả tập policy, không chỉ rule đang thử. Chỉ thực hiện với inventory và kiểm chứng phù hợp; bài dùng glob nhất quán trong lab.

### Rộng hơn về object chưa chắc rộng hơn đúng nhu cầu

Một pipeline cần một app nên bắt đầu bằng object cụ thể. Nếu về sau cần toàn bộ project, review khả năng tác động tới app hiện tại và app mới, không chỉ thay chuỗi cho tiện.

Một role được đặt tên theo môi trường cũng không tự bị giới hạn môi trường nếu object pattern hoặc policy khác vẫn rộng.

## 9. Allow, deny và policy.default cần được đọc cùng nhau

Trong tập policy được matching, deny không bị vô hiệu chỉ vì một dòng allow được đặt phía sau. Model chính thức yêu cầu có allow phù hợp và không có deny phù hợp trong cách đánh giá tương ứng. [Argo CD RBAC model](https://raw.githubusercontent.com/argoproj/argo-cd/stable/assets/model.conf).

Ví dụ cùng một role:

```csv
p, role:staging-release, applications, sync, catalog-staging/*, allow
p, role:staging-release, applications, sync, catalog-staging/protected-app, deny
```

Mục tiêu là cho phép sync app staging thông thường nhưng chặn protected-app. Cần kiểm chứng bằng request cụ thể thay vì đọc rule theo thứ tự “dòng cuối thắng”.

### Default policy là lớp cần xét trước

Nếu `policy.default` đã cho quyền rộng, một deny ở policy riêng không phải cách chắc chắn thu hồi quyền mặc định đó. Thiết kế default nhỏ và kiểm chứng mức quyền tối thiểu của danh tính không thuộc nhóm đặc biệt.

Một mẫu cho instance lab:

```yaml
data:
  policy.default: role:authenticated
  policy.matchMode: glob
```

Tên role mặc định ở đây không được gắn thêm policy rộng trong bài. Không thay cấu hình default của hệ thống dùng chung mà chưa kiểm kê tác động.

### Built-in readonly không phải reader của một project

Role dựng sẵn `role:readonly` có phạm vi đọc rộng trong Argo CD. Nếu nhu cầu là chỉ đọc Catalog staging, tạo role cụ thể theo object cần thiết và đọc các quyền hiệu lực khác.

Các policy dựng sẵn có thể được đối chiếu theo phiên bản tại [builtin-policy.csv](https://raw.githubusercontent.com/argoproj/argo-cd/stable/assets/builtin-policy.csv).

### Nhiều nguồn policy có thể cùng góp quyền

Đọc global config, project roles, group/role binding, default policy và claims thực tế. Nếu dùng các key `policy.<tên>.csv` để ghép cấu hình, kiểm tra toàn bộ tập kết quả render; một rule rộng có thể nằm ở phần bổ sung chứ không nằm trong `policy.csv` chính.

## 10. Đặt policy ở đúng lớp quản lý

Một phần ConfigMap cho role phát hành cụ thể:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-rbac-cm
    app.kubernetes.io/part-of: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:catalog-release, applications, get, catalog-staging/catalog-api, allow
    p, role:catalog-release, applications, sync, catalog-staging/catalog-api, allow
    g, org:catalog-releasers, role:catalog-release
```

Đây là ví dụ có phạm vi, không phải bản thay thế toàn bộ policy của một hệ thống đang chạy. Giữ những cấu hình khác cần thiết và sửa nguồn Helm/Kustomize/GitOps đang sở hữu ConfigMap.

Cấu trúc ConfigMap được mô tả tại [argocd-rbac-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/).

### Policy trong project role

Khi đặt quyền tại AppProject, subject phải là role của project:

```yaml
spec:
  roles:
    - name: api-sync
      policies:
        - p, proj:catalog-staging:api-sync, applications, get, catalog-staging/catalog-api, allow
        - p, proj:catalog-staging:api-sync, applications, sync, catalog-staging/catalog-api, allow
      groups:
        - org:catalog-releasers
```

Không chuyển một global role vào project bằng cách chỉ chép nguyên subject `role:catalog-release`. Project roles có cấu trúc, phạm vi và cơ chế binding riêng.

### Không đổi cả xác thực và quyền mà thiếu bằng chứng riêng

Nếu một người bị từ chối, kiểm tra danh tính/claims trước rồi xác định request resource/action/object. Thay group mapping, wildcard và default policy cùng lúc làm khó biết điều gì đã cấp quyền thành công.

## 11. Lab: viết và kiểm tra policy cục bộ

Phần đầu lab không cần tạo hay xóa workload. Công cụ kiểm tra nhận file policy và xét những request chuỗi đã chọn; nó không cần Application tên tương ứng tồn tại để minh họa matching.

### 11.1. Chuẩn bị file cấu hình thử nghiệm

Tạo file lab riêng `rbac-lab-cm.yaml` trong môi trường thực hành:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  policy.csv: |
    p, role:lab-reader, applications, get, rbac-lab/*, allow
    p, role:lab-release, applications, sync, rbac-lab/*, allow
    p, role:lab-release, applications, sync, rbac-lab/protected, deny
    g, role:lab-release, role:lab-reader
    g, org:lab-readers, role:lab-reader
    g, org:lab-releasers, role:lab-release
```

Dòng `g, role:lab-release, role:lab-reader` biểu đạt release nhận các quyền reader tương ứng. Hai group tổ chức là giá trị giả lập; lab cục bộ kiểm tra role/policy, chưa cấu hình một IdP thật.

### 11.2. Kiểm tra cú pháp

```bash
argocd admin settings rbac validate --policy-file rbac-lab-cm.yaml
```

Validate kiểm tra tính hợp lệ cú pháp của đầu vào theo công cụ/phiên bản. Nó không tự biết yêu cầu business rằng protected phải bị chặn. [argocd admin settings rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 11.3. Viết kỳ vọng trước khi chạy request

| Subject | Resource/action | Object | Kỳ vọng của lab |
|---|---|---|---|
| role:lab-reader | applications/get | rbac-lab/alpha | Cho phép |
| role:lab-reader | applications/sync | rbac-lab/alpha | Từ chối |
| role:lab-release | applications/get | rbac-lab/alpha | Cho phép qua reader |
| role:lab-release | applications/sync | rbac-lab/alpha | Cho phép |
| role:lab-release | applications/sync | rbac-lab/protected | Từ chối |
| role:lab-release | applications/update | rbac-lab/alpha | Từ chối |
| role:lab-release | applications/delete | rbac-lab/alpha | Từ chối |
| role:lab-release | applications/get | another-project/alpha | Từ chối |
| role:lab-reader | logs/get | rbac-lab/alpha | Từ chối vì chưa cấp logs |

### 11.4. Chạy một số phép kiểm tra

```bash
argocd admin settings rbac can role:lab-reader get applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-reader sync applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release get applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release sync applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release sync applications rbac-lab/protected --policy-file rbac-lab-cm.yaml
argocd admin settings rbac can role:lab-release delete applications rbac-lab/alpha --policy-file rbac-lab-cm.yaml
```

Bổ sung những dòng còn lại trong ma trận. Ghi kết quả từng request và giải thích bằng rule/binding tương ứng.

Công cụ can hỗ trợ đầu vào file hoặc cấu hình live tùy cách gọi. [argocd admin settings rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

### 11.5. Thử một thay đổi có tác động rõ

Trên bản lab cục bộ, đổi scope get của reader từ `rbac-lab/*` thành `rbac-lab/alpha`. Chạy lại request đọc Alpha và một app Beta của cùng project.

Sau đó phục hồi bản ban đầu, đảo vị trí hai dòng allow/deny sync và kiểm tra protected vẫn bị chặn theo cơ chế. Không đổi default policy trong cùng thử nghiệm để giữ nguyên yếu tố còn lại.

Đây là thực hành matching/policy, không phải thao tác deploy vào cluster. Không dùng những kết quả này làm bằng chứng rằng SSO group và project role runtime của production đã được bao phủ.

## 12. Kiểm chứng live bằng danh tính thật trong lab

Nếu có instance lab riêng với Application `alpha`, `protected` thuộc project `rbac-lab`, đưa cấu hình được review vào đúng nguồn quản lý RBAC. Không thay policy toàn hệ thống dùng chung bằng file lab rút gọn.

Chuẩn bị danh tính reader/releaser theo cơ chế xác thực phù hợp. Xác minh group/subject thực tế, không dùng phiên admin để đại diện cho role.

Dưới danh tính đang kiểm tra:

```bash
argocd account get-user-info
argocd account can-i get applications rbac-lab/alpha
argocd account can-i sync applications rbac-lab/alpha
argocd account can-i sync applications rbac-lab/protected
argocd account can-i delete applications rbac-lab/alpha
```

`account can-i` kiểm tra request của danh tính hiện tại, không thực hiện delete thật. [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### Ba kết luận cần giữ tách biệt

```text
Policy cục bộ khớp kỳ vọng
Danh tính thật nhận đúng policy/claims
Operation thực tế thành công qua project/Kubernetes/API
```

Kết quả đầu không tự chứng minh kết quả thứ hai và thứ ba. Sau kiểm tra quyền, chỉ thực hiện một operation lab được phép, có tác động đã review, nếu cần kiểm chứng đường runtime.

Nếu can-i cho phép nhưng sync bị chặn bởi destination hoặc resource policy, điều tra đúng lớp. Không mở action/object rộng hơn để chữa một lỗi ở AppProject hoặc Kubernetes.

### Không kiểm tra quyền từ chối bằng thao tác phá hủy

Một request can-i hoặc công cụ policy đủ để kiểm tra ý định từ chối trong phạm vi của nó. Không xóa Application thật chỉ để xem policy có chặn hay không.

Với fine-grained quyền resource, chuẩn bị ma trận chuỗi action đầy đủ và kiểm chứng trong lab theo đúng cấu hình inheritance. Khi có nhu cầu thử runtime, dùng resource thực hành riêng có lifecycle rõ ràng.

## 13. Review và điều tra policy hiệu lực

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Policy có vẻ đúng nhưng không áp dụng | Subject, binding, claims và đúng server/context |
| Dùng get mà màn hình không hoạt động như dự kiến | Request resource/action thực tế và những quyền đọc liên quan |
| Một rule vô tình khớp nhiều app | Object pattern, mode glob/regex và Application namespace |
| Có deny nhưng vẫn được quyền | Default policy và những đường đánh giá/quyền hiệu lực liên quan |
| Được xóa Application ngoài ý định | Action delete trên app, wildcard và role khác |
| Được thao tác Pod dù chỉ dự kiến quyền app | Fine-grained inheritance và phiên bản/config thực tế |
| Đọc app nhưng không đọc logs | Resource logs và action get có được cấp không? |
| Không dùng được terminal | Resource exec/create và cấu hình thực thi tương ứng |
| Có sync và vẫn rollback được | Cơ chế quyền rollback riêng đã bật chưa? |
| Local test đúng nhưng live sai | Tập policy, runtime project roles, claims/token và default khác nhau ở đâu? |
| Sửa ConfigMap rồi rule cũ trở lại | Nguồn Helm/Kustomize/GitOps nào đang ghi chính sách? |

Một hồ sơ review ngắn nên ghi subject, resource, action, object cụ thể; rule allow/deny liên quan; nguồn default/global/project; và các request phải thành công/thất bại.

### Theo dõi thay đổi phạm vi

Đổi một object cụ thể thành `project/*`, thêm action `*` hoặc gắn group mới đều là thay đổi quyền thực tế. Kiểm tra cả những app mới có thể được thêm sau này.

Khi thu hồi, đọc tổng quyền còn lại thay vì chỉ xóa một dòng. Một người có thể vẫn nhận quyền từ role/group khác, và token còn hiệu lực cần vòng đời quản lý riêng.

## 14. Kết quả cần đạt

Bạn cần chuyển được nhu cầu vận hành thành request resource/action/object, viết đủ policy/binding và giải thích vì sao một request cụ thể được cho phép hoặc bị từ chối.

Policy tốt có phạm vi rõ và có ma trận kiểm chứng. Khi được đối chiếu với danh tính thật, policy runtime, AppProject và quyền Kubernetes, RBAC trở thành một phần có thể review của quy trình phân phối ứng dụng theo GitOps.