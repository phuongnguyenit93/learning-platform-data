# Ánh xạ nhóm danh tính vào vai trò Argo CD

Ánh xạ nhóm giúp cấp quyền Argo CD theo trách nhiệm của đội: người xem, người triển khai hoặc người quản trị một phạm vi cụ thể. Thay vì thêm từng cá nhân vào policy, hệ thống dùng giá trị nhóm nhận được từ nguồn danh tính để liên hệ đến role có các quyền đã định nghĩa.

Một mapping hoạt động cần đủ ba liên kết: Argo CD nhận đúng group claim, evaluator dùng claim đó khi phân quyền, và group được gắn với role có policy đúng action/object. Đăng nhập SSO thành công mới chứng minh luồng nhận diện đã đi qua; chưa chứng minh người dùng được gán role mong muốn.

## 1. Chuỗi từ nhóm danh tính đến quyết định quyền

```mermaid
flowchart LR
    I[Nhóm và thành viên ở IdP] --> C[Claims Argo CD nhận được]
    C --> S[Claims được chọn cho RBAC]
    S --> G[Mapping group sang role]
    G --> P[Policy của role]
    P --> R[Quyết định trên action và object]
```

Ví dụ giả định:

```json
{
  "sub": "user-12345",
  "groups": [
    "org:payments:readers",
    "org:payments:deployers"
  ]
}
```

Đây là dữ liệu minh họa, không phải token thật. Trong môi trường cụ thể, nhóm có thể được biểu diễn bằng tên, đường dẫn hoặc ID theo cấu hình provider. Phải dùng giá trị Argo CD thực sự nhận được, không dùng tên hiển thị đã suy từ một màn hình khác.

Mapping mong muốn:

```text
org:payments:readers
    -> role:payments-reader
    -> xem Applications trong project payments

org:payments:deployers
    -> role:payments-deployer
    -> xem và sync riêng payments/checkout-prod
```

Một claim `groups` không tự có ý nghĩa quản trị. Chính policy Argo CD quyết định một giá trị nhóm được phép làm gì.

## 2. Ba nghĩa của “scope” dễ bị nhầm

| Khái niệm | Ví dụ | Câu hỏi được giải quyết |
|---|---|---|
| Scopes được yêu cầu trong luồng OIDC | `openid`, `profile`, `email`, hoặc scope nhóm được provider hỗ trợ | Client yêu cầu loại thông tin/quyền giao thức nào từ IdP? |
| `scopes` trong RBAC ConfigMap Argo CD | `'[groups]'` | Những claim nào được xét để phân quyền ngoài subject? |
| Phạm vi object trong policy | `payments/checkout-prod` | Role được thao tác trên đối tượng Argo CD nào? |

Không thể sửa một lớp rồi mặc định hai lớp còn lại đã đúng. Ví dụ, thêm `scopes: '[groups]'` trong RBAC không tự khiến IdP phát hành claim `groups`. Ngược lại, token có groups nhưng RBAC không dùng đúng claim hoặc không có mapping thì quyền vẫn có thể thiếu.

OpenID Connect dùng claims để truyền thông tin về người dùng. Chi tiết nhóm và cách yêu cầu/nhận nhóm phụ thuộc provider và cấu hình SSO. Không coi `groups` là một danh sách luôn được mọi IdP tự động gửi theo cùng một quy tắc. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html), [Argo CD: User Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

### RBAC scopes của Argo CD

Ví dụ phần cấu hình liên quan:

```yaml
# Các field minh họa trong argocd-rbac-cm
scopes: '[groups]'
```

Tài liệu Argo CD mô tả `scopes` kiểm soát các claims/scopes được xét ngoài `sub`, với mặc định liên quan đến `groups`. Có thể cấu hình thêm email trong một thiết kế phù hợp, nhưng điều đó mở thêm các giá trị danh tính tham gia đánh giá quyền; không thêm chỉ vì một mapping nhóm chưa hoạt động. [Argo CD: Using SSO Users/Groups](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#using-sso-usersgroups).

Khi điều tra, ghi lại:

```text
Luồng SSO/provider:
Subject được nhận diện:
Claim chứa nhóm:
Giá trị nhóm thật:
RBAC scopes hiện có:
Group mapping và role đích:
Action/object cần kiểm tra:
```

Không đưa raw token, cookie hoặc client secret vào phiếu kiểm tra. Dữ liệu nhóm có thể là thông tin nội bộ; chỉ chia sẻ những trường cần thiết với người phụ trách.

## 3. Cấu trúc policy và mapping

Argo CD RBAC có hai dạng dòng thường gặp:

```text
p, <subject hoặc role>, <resource>, <action>, <object>, <effect>
g, <subject hoặc group>, <role được kế thừa>
```

Ví dụ:

```csv
p, role:payments-reader, applications, get, payments/*, allow
g, org:payments:readers, role:payments-reader
```

Dòng `p` định nghĩa quyền. Dòng `g` tạo liên hệ nhóm với role; nó không tạo nhóm ở IdP, không thêm thành viên vào IdP và không xác thực một người dùng.

Đối với Application ở namespace quản lý mặc định, object thường dùng dạng `<project>/<application>`. Khi sử dụng Applications in any namespace, cần dùng định danh object có thành phần namespace Application theo cấu hình được hỗ trợ. `payments` trong ví dụ là project Argo CD, không mặc nhiên là namespace Kubernetes.

### Khớp group và wildcard của object là hai việc khác nhau

```csv
g, org:payments:deployers, role:payments-deployer
p, role:payments-deployer, applications, sync, payments/*, allow
```

Group trong mapping phải đúng với giá trị danh tính cần xét. Không tự hiểu `policy.matchMode: glob` là bật wildcard cho mọi phần của mọi dòng `g`. Mô hình RBAC dùng quan hệ role riêng và hàm glob/regex cho các trường tài nguyên, hành động, object trong policy. [Mô hình RBAC chính thức](https://github.com/argoproj/argo-cd/blob/stable/assets/model.conf).

Ví dụ `payments/*` là phạm vi object của policy. Nó không có nghĩa group `org:payments:anything` tự được map vào role. Một lỗi viết hoa, dấu phân cách hoặc đường dẫn nhóm khác có thể làm mapping không khớp.

## 4. Mapping bằng global role

Global RBAC được lưu trong ConfigMap `argocd-rbac-cm` ở namespace của bản cài. Ví dụ dưới minh họa hai role và một quan hệ kế thừa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:payments-reader, projects, get, payments, allow
    p, role:payments-reader, applications, get, payments/*, allow
    p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
    g, role:payments-deployer, role:payments-reader
    g, org:payments:readers, role:payments-reader
    g, org:payments:deployers, role:payments-deployer
```

`role:authenticated` trong ví dụ không được cấp rule nào, nhằm biểu đạt một quyền nền tối thiểu cho phần minh họa. Đây là cấu hình cần được ghép với thiết kế của bản cài; không apply một manifest rút gọn để thay toàn bộ policy đang chạy. Khi thay cấu hình thật, cần giữ những policy hợp lệ khác và một đường quản trị/khôi phục đã được kiểm chứng.

Từ ví dụ:

| Nhóm | Quyền chính |
|---|---|
| `org:payments:readers` | Xem project payments và Applications trong project đó |
| `org:payments:deployers` | Kế thừa quyền xem, thêm sync riêng checkout-prod |
| Nhóm không có mapping | Không nhận quyền từ hai mapping trên; vẫn phải xét default và policy khác |

Chiều của kế thừa là:

```text
role:payments-deployer -> role:payments-reader
```

Không đảo dòng `g` nếu muốn deployer được đọc. Reader không tự nhận quyền sync chỉ vì được deployer kế thừa.

Argo CD hỗ trợ mapping nhóm, local user và quan hệ role theo cấu hình RBAC. Các policy có thể được ghép từ nhiều key phù hợp trong ConfigMap, nên phải đọc cấu hình hiệu lực thay vì chỉ đọc một phần template. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/), [RBAC ConfigMap mẫu](https://github.com/argoproj/argo-cd/blob/stable/docs/operator-manual/argocd-rbac-cm.yaml).

### Khi nào dùng global role?

Global role phù hợp khi quyền được quản lý tập trung, cần dùng xuyên nhiều project hoặc có các quyền ngoài phạm vi ứng dụng của một project. Nhưng “global” mô tả nơi định nghĩa policy, không bắt buộc policy phải dùng wildcard toàn hệ thống. Ví dụ trên định nghĩa global role nhưng quyền chỉ trỏ project payments và một Application triển khai.

Không map một nhóm đội ứng dụng vào `role:admin` chỉ để giải quyết thiếu quyền xem hoặc sync một object. Tên nhóm có vẻ đáng tin không thay thế việc xác định các action và phạm vi cần thiết.

## 5. Mapping bằng role trong AppProject

AppProject có thể chứa role riêng và danh sách `groups`. Ví dụ phần liên quan của project payments:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: payments
  namespace: argocd
spec:
  # sourceRepos, destinations và resource policy được quản lý theo thiết kế riêng
  roles:
    - name: reader
      description: "Read Applications in the payments project"
      groups:
        - org:payments:readers
      policies:
        - p, proj:payments:reader, applications, get, payments/*, allow
    - name: deployer
      description: "Read payments Applications and sync checkout-prod"
      groups:
        - org:payments:deployers
      policies:
        - p, proj:payments:deployer, applications, get, payments/*, allow
        - p, proj:payments:deployer, applications, sync, payments/checkout-prod, allow
```

Đây là ví dụ bổ sung vào AppProject có cấu hình đầy đủ, không phải một project triển khai hoàn chỉnh. Bên trong policy của role project, subject phải theo dạng:

```text
proj:<project-name>:<role-name>
```

Với role `deployer` trong project `payments`, subject là `proj:payments:deployer`, không phải `role:deployer` hoặc chỉ `deployer`. Argo CD xây dựng policy runtime và liên kết groups với role tương ứng. [Argo CD: Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

Về mặt giải thích, nhóm deployers có liên kết tương đương:

```csv
g, org:payments:deployers, proj:payments:deployer
```

Không cần chép thêm dòng này vào global ConfigMap khi đã dùng `groups` của role project để tạo liên kết đó. Nếu chủ động cấu hình nhiều nơi, phải hiểu tổng quyền nhận được; tránh sao chép hai thiết kế rồi quên rằng cả hai vẫn có hiệu lực.

### Project role không thu hẹp một global grant khác

Nếu người dùng còn thuộc nhóm được global policy cho sync mọi Application, một project role chỉ cho đọc không biến họ thành chỉ đọc. Tên role “reader” không phải một trần quyền. Phải đánh giá default policy, global mappings, role project và các nguồn liên quan cùng nhau.

Tương tự, role trong AppProject không cấp quyền Kubernetes Role/ClusterRole cho người dùng. Nó quản lý thao tác qua Argo CD. Các thao tác của controller ở cluster đích vẫn sử dụng credentials và cơ chế quyền triển khai tương ứng.

## 6. Nhiều nhóm và quyền hiệu lực

Một người có thể đồng thời thuộc nhóm readers, deployers và nhóm vận hành chung. Khi điều tra quyền của người đó, không dừng lại ở nhóm mà bạn vừa sửa.

Ví dụ:

```text
groups:
- org:payments:readers
- org:payments:deployers
- org:platform:operators
```

Nếu nhóm operators có quyền rộng hơn, bỏ người đó khỏi deployers chưa đủ để thu hồi cùng hành động. Cần liệt kê đường cấp quyền, không chỉ liệt kê tên role trực tiếp.

| Nguồn quyền | Cần kiểm tra |
|---|---|
| Default policy | Mọi principal đã xác thực đang được cấp quyền nền nào? |
| Policy trực tiếp cho subject | Có rule theo user/subject riêng không? |
| Nhóm SSO | Tất cả group values có trong phiên |
| Kế thừa role | Role đích có kế thừa quyền từ role khác không? |
| AppProject roles | Nhóm có được gắn vào role của project đang xét không? |
| Policy ghép từ nhiều phần | Còn rule ở các key/template khác không? |

### Default policy cần được xét trước

`policy.default` có thể cấp quyền cho người đã đăng nhập ngay cả khi không có mapping nhóm riêng. Quyền được cấp từ default policy không thể coi như sẽ bị một deny riêng cho người dùng thu hẹp lại. Vì vậy, cần lựa chọn quyền nền phù hợp, rồi cấp quyền bổ sung theo nhóm. [Argo CD: Default Policy for Authenticated Users](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Trong các quyết định policy thông thường, deny khớp có ưu tiên theo mô hình được tài liệu mô tả; nhưng không dùng một nhóm “deny chung” như nút thu hồi toàn bộ mọi grant từ mọi nguồn mà chưa kiểm chứng chính phiên nhiều nhóm trên phiên bản đang chạy. Khi cần thu hồi quyền, xác định và loại bỏ các đường cấp quyền tương ứng, kiểm tra default, rồi kiểm tra quyền hiệu lực.

### Tên local account và group claim có thể gây mơ hồ

Nếu dùng cả local accounts và SSO, một giá trị group/claim trùng tên chủ thể được map vào role rộng có thể tạo liên kết ngoài ý định. Cần theo hướng dẫn của phiên bản và dùng mô hình định danh rõ ràng; đừng mặc định một chuỗi trông giống username chỉ có thể xuất hiện như username. Tài liệu Argo CD nêu rõ rủi ro ambiguous group assignments. [Argo CD: Local Users/Accounts trong RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#local-usersaccounts).

## 7. Thực hành cục bộ: kiểm tra group sang role

Lab sử dụng policy CSV cục bộ, không tạo nhóm hoặc người dùng thật, không cần raw token và không áp dụng cấu hình lên một bản cài dùng chung. Mục tiêu là kiểm tra liên kết group → role → quyền bằng các ca cho phép và từ chối.

Cần CLI Argo CD phù hợp phiên bản. Một số phiên bản nhóm lệnh admin settings vẫn khởi tạo Kubernetes client/config trước khi đọc policy file; nếu yêu cầu kubeconfig hợp lệ, dùng cấu hình lab hiện có theo hướng dẫn phiên bản. Bài kiểm tra file không yêu cầu cấp thêm quyền ghi cluster.

### 7.1. Policy đầu vào

Lưu thành `group-mapping-lab.csv` trong thư mục lab cục bộ:

```csv
p, role:payments-reader, applications, get, payments/*, allow
p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
g, role:payments-deployer, role:payments-reader
g, org:payments:readers, role:payments-reader
g, org:payments:deployers, role:payments-deployer
```

Không có default grant trong file. Các lệnh sẽ truyền default role lab không có rule và không bổ sung built-in policy, để kết quả chỉ phụ thuộc tập policy đang đọc.

Dự đoán:

| Subject đưa vào evaluator | Action/object | Kỳ vọng |
|---|---|---|
| `org:payments:readers` | get `payments/checkout-prod` | Cho phép |
| `org:payments:readers` | sync `payments/checkout-prod` | Từ chối |
| `org:payments:deployers` | get `payments/checkout-prod` | Cho phép nhờ kế thừa |
| `org:payments:deployers` | sync `payments/checkout-prod` | Cho phép |
| `org:payments:deployers` | sync `payments/another-app` | Từ chối |
| `org:payments:deployers` | delete `payments/checkout-prod` | Từ chối |
| `org:other:deployers` | sync `payments/checkout-prod` | Từ chối |

Ở đây evaluator nhận trực tiếp chuỗi group làm subject. Kết quả không chứng minh IdP đã phát hành group đó hoặc một người dùng thật có group trong phiên.

### 7.2. Validate cú pháp

```bash
argocd admin settings rbac validate --policy-file group-mapping-lab.csv
```

Validate kiểm tra cú pháp policy. Nó không biết cấu trúc tổ chức ở IdP, không kiểm tra rằng group có tồn tại và không chứng minh object `payments/checkout-prod` là Application thật. [Argo CD CLI: rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 7.3. Các ca quyền

```bash
argocd admin settings rbac can org:payments:readers get applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:readers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers get applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers sync applications payments/another-app \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers delete applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Thứ tự tham số là subject, action, resource và object. Đối chiếu `Yes`/`No` với bảng. Trường hợp bị từ chối có thể trả exit code 1 theo CLI; đó là ca âm mong đợi, không phải bằng chứng file hỏng. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Không bỏ `--policy-file` trong lab để vô tình kiểm tra policy từ cluster khác. Tùy chọn `--use-builtin-policy=false` chỉ áp dụng evaluator của lệnh, không thay đổi built-in role của bản cài đang chạy.

### 7.4. Kiểm tra giá trị group không khớp

Thử một giá trị khác cách viết:

```bash
argocd admin settings rbac can org:Payments:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Kỳ vọng không nhận được mapping của `org:payments:deployers`. Bài tập giúp nhìn thấy vì sao phải lấy đúng giá trị claim thay vì nhập lại tên theo trí nhớ.

Tiếp theo thử nhóm không có trong policy:

```bash
argocd admin settings rbac can org:other:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Nếu kết quả của file baseline khác kỳ vọng, đọc lại file, default role và tùy chọn evaluator trước khi sửa policy. Không thêm wildcard nhóm/object để làm mọi ca đi qua.

### 7.5. Chứng minh policy thay đổi không tạo group mới

Trong file lab, thêm mapping:

```csv
g, org:payments:auditors, role:payments-reader
```

Validate và kiểm tra auditors get `payments/checkout-prod`. Kết quả trở thành cho phép theo evaluator. Nhưng không có API nào trong bài tạo `org:payments:auditors` ở IdP hoặc gán một người vào nó. Bạn mới thay liên kết phân quyền, chưa thay nguồn danh tính.

Khôi phục file sau thử nghiệm và ghi lại các kết quả để không lẫn baseline với policy đã mở rộng.

### 7.6. Giới hạn của kiểm tra cục bộ

Policy file test không chứng minh:

- Người thật đăng nhập được.
- Claim groups đã đến Argo CD theo luồng SSO.
- RBAC scopes của server đang trỏ đúng claim.
- AppProject roles live đã được ghép vào decision runtime.
- Mọi group khác của người dùng đều đã được xét trong ca kiểm tra.
- Sync thực tế được window, project và Kubernetes cho phép.

Đặc biệt, không đưa nguyên một AppProject YAML vào `--policy-file` rồi giả định công cụ sẽ tự dựng đầy đủ runtime role của project giống server. Khi cần kiểm tra project role thực tế, dùng cấu hình/evaluator phù hợp hoặc kiểm tra bằng phiên thật trên môi trường lab.

## 8. Kiểm chứng toàn chuỗi bằng phiên thật

Nếu đã có môi trường SSO lab và Application được phép kiểm tra, thực hiện các bước đọc sau. Không cần sync hoặc xóa một ứng dụng thật để thử xem quyền có tồn tại hay không.

### 8.1. Xác nhận server và thông tin phiên

```bash
ARGO_CONTEXT=training-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"
```

Đối chiếu principal và các nhóm được hiển thị với mapping. Nếu custom claim cần dùng không xuất hiện trong thông tin mà lệnh cung cấp, nhờ người vận hành kiểm tra theo cơ chế quan sát được hỗ trợ, không suy rằng claim chắc chắn có hoặc chắc chắn thiếu chỉ từ một màn hình không hiển thị trường đó. [Argo CD CLI: get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

CLI và UI có thể dùng phiên khác nhau. Nếu CLI được cấu hình token môi trường, cần xác nhận principal thực tế mà không in token ra báo cáo. Không dùng một phiên admin để đại diện cho người thuộc nhóm readers.

### 8.2. Hỏi quyền của chính principal hiện tại

```bash
argocd account can-i get applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i delete applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications other-team/demo \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng phụ thuộc nhóm thật và policy thật, không mặc định mọi người phải giống bảng lab. Dùng một ma trận đã được người quản lý quyền xác định: ai chỉ đọc, ai sync đúng app, ai phải bị từ chối xóa hoặc thao tác ngoài project. [Argo CD CLI: account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Các ca âm rất quan trọng. Chứng minh deployer sync được một app chưa đủ chứng minh họ không được sync toàn bộ project khác.

### 8.3. Tách quyền RBAC khỏi kết quả triển khai

`can-i sync` cho phép vẫn không bảo đảm operation triển khai sẽ thành công. AppProject còn kiểm soát nguồn, đích, loại tài nguyên; sync window có thể chặn; credentials cluster đích có thể thiếu quyền API.

Không sửa mapping group khi lỗi thật sự là thiếu quyền Kubernetes của controller hoặc manifest render sai. Mapping chỉ là một phần chuỗi quyết định.

## 9. Đưa mapping vào vận hành và thu hồi quyền

Một quy trình thay đổi có thể gồm:

1. **Chốt quyền cần cấp.** Liệt kê action/object và các hành động phải bị từ chối, tránh chỉ ghi “nhóm deployer”.
2. **Xác minh nguồn nhóm.** Nhóm thực tế phát hành bằng tên, đường dẫn hay ID; ai có quyền thay đổi thành viên?
3. **Chọn nơi định nghĩa.** Global RBAC hay AppProject role theo phạm vi quản lý, có cần kế thừa không?
4. **Kiểm tra policy trước.** Validate và thử ca cho phép/từ chối trên file hoặc môi trường cô lập.
5. **Thay đúng nguồn quản lý.** Nếu RBAC/project được quản lý trong Git, tránh một sửa tay tạm thời bị Git ghi đè.
6. **Kiểm tra phiên thật đại diện.** Đọc nhóm/identity và quyền hiệu lực, đặc biệt với người có nhiều nhóm.
7. **Ghi nhận ownership.** Ai quản lý membership tại IdP, ai quản lý policy Argo CD và ai xét quyền định kỳ?

Khi thu hồi quyền, cần phân biệt ba việc:

| Việc thay đổi | Tác động cần kiểm tra |
|---|---|
| Bỏ một người khỏi nhóm ở IdP | Phiên/claims hiện tại có phản ánh chưa, cơ chế refresh/revocation của hệ thống là gì? |
| Bỏ mapping group sang role | Policy hiệu lực đã cập nhật chưa, còn đường cấp quyền khác không? |
| Bỏ một action khỏi role | Role khác, default policy hoặc policy trực tiếp có còn cấp action đó không? |

Không giả định mọi phiên đang tồn tại lập tức đổi groups chỉ vì danh sách thành viên ở IdP vừa được sửa. Ngược lại, không giả định quyền được đóng băng hoàn toàn trong token và sửa policy phải chờ token hết hạn mới có tác dụng. Kiểm tra cơ chế phiên/token và policy load đúng phiên bản.

Nhóm có thể tự gia nhập, nhóm đồng bộ từ hệ thống khác hoặc nhóm dùng chung nhiều mục đích cần được xem xét theo mô hình quản lý thành viên. Nếu membership quyết định quyền triển khai, người quản lý membership cũng ảnh hưởng đến quyền triển khai đó.

## 10. Chẩn đoán mapping không như mong đợi

| Hiện tượng | Câu hỏi đầu tiên |
|---|---|
| SSO thành công nhưng không có quyền | Claim nhóm có đến không, RBAC scopes và mapping có khớp không? |
| Nhóm thấy ở IdP nhưng không thấy trong phiên | Provider có phát hành đúng claim, có giới hạn/filter nhóm hoặc cần luồng nhận claims khác không? |
| Cục bộ `can` cho phép nhưng phiên thật bị từ chối | Test đã dùng đúng group value, policy server, scopes và project role runtime chưa? |
| Reader vẫn sync được | Có nhóm khác, global grant, default policy hoặc direct subject policy không? |
| Deployer đọc được nhưng sync nhầm app bị chặn | Object của policy có chỉ cho một app như thiết kế không? |
| Project role không hoạt động | Subject có đúng `proj:<project>:<role>`, groups đúng giá trị và project đúng tên không? |
| CLI và UI khác nhau | Có khác context/server/token/phiên hoặc claims chưa được làm mới không? |
| Sửa mapping rồi bị quay về | GitOps hoặc công cụ cấu hình nào đang quản lý RBAC/project? |
| Tên nhóm đổi làm mất quyền | Claim dùng tên hiển thị thay vì ID ổn định, hay IdP vừa thay format nhóm? |

Phiếu đọc bằng chứng:

```text
Server/phiên bản Argo CD:
Principal và nguồn xác thực:
Claim key dùng cho nhóm:
Giá trị nhóm liên quan được phép ghi nhận:
RBAC scopes:
Global mappings và role inheritance:
Project role nếu có:
Default policy:
Action/resource/object kiểm tra:
Kết quả mong muốn và kết quả thực tế:
```

Không yêu cầu người dùng gửi token nguyên vẹn để sửa một mapping. Cũng không cấp role admin tạm thời để xác định xem group đã khớp hay chưa; ca kiểm tra đọc/sync có phạm vi cụ thể đủ cung cấp bằng chứng rõ hơn.

## 11. Những điều mapping không tự làm

- Không tạo nhóm hoặc thành viên tại IdP.
- Không tạo Kubernetes RoleBinding cho người đăng nhập.
- Không vượt giới hạn source/destination/resource của AppProject.
- Không bỏ qua sync windows hay cấp credentials cluster mới.
- Không chuyển một local account thành một SSO account cùng tên.
- Không bảo đảm quyền tối thiểu nếu còn default/global grant rộng ở nơi khác.

Một group mapping đúng còn cần policy đúng phạm vi và một nguồn nhóm được quản lý phù hợp. Đừng đánh giá chỉ bằng việc có một dòng `g` trong ConfigMap.

## 12. Tự kiểm tra hiểu biết

**1. Token có `groups: [org:payments:deployers]`, nhưng không có mapping/policy liên quan. Có tự được sync không?**

Không tự có quyền từ tên nhóm đó. Còn phải xét policy và default quyền hiện có.

**2. Thêm `scopes: '[groups]'` có tự yêu cầu IdP gửi groups không?**

Không. RBAC scopes quyết định thông tin nào được dùng khi phân quyền; yêu cầu/phát hành claims nằm ở cấu hình luồng SSO và provider.

**3. Trong project payments, role tên deployer dùng subject `role:deployer` có đúng mẫu project role không?**

Không. Mẫu là `proj:payments:deployer`.

**4. Map nhóm vào role chỉ đọc có giới hạn người đó về chỉ đọc không?**

Không nhất thiết. Họ có thể còn quyền từ nhóm/role/default khác; role chỉ đọc không tự thu hồi các grant khác.

**5. Một lần kiểm tra file CSV với group làm subject có chứng minh người dùng thật đang có group đó không?**

Không. Nó chỉ chứng minh quan hệ policy đối với chuỗi đầu vào. Cần kiểm tra phiên thật và claims để hoàn tất chuỗi.

**6. Vì sao phải thử quyền ngoài project hoặc action delete bị từ chối?**

Vì ca cho phép chỉ chứng minh đường cấp quyền mong muốn tồn tại; ca âm giúp kiểm tra mapping không vô tình mở rộng phạm vi.

Ánh xạ nhóm đáng tin cậy khi giá trị claim được xác minh, role có quyền rõ ràng, phạm vi object được giới hạn và kết quả được kiểm tra bằng cả policy test lẫn phiên thật. Quyền hiệu lực phải được nhìn từ toàn bộ nguồn cấp quyền của principal, không chỉ dòng mapping vừa thêm.