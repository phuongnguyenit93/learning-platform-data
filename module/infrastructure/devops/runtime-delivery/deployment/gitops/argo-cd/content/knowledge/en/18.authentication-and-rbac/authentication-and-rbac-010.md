# Luân chuyển token, thu hồi quyền và lưu bằng chứng truy cập

Tạo token mới không tự làm token cũ mất hiệu lực. Xóa secret khỏi một biến CI không tự thu hồi credential tại server. Bỏ một dòng policy có thể làm mất một quyền cụ thể nhưng danh tính đó vẫn còn những quyền khác.

Một quy trình hoàn chỉnh cần quản lý cả **credential**, **quyền hiệu lực** và **bằng chứng kiểm chứng**. Người vận hành phải biết token nào đang được dùng, ai chịu trách nhiệm, khi nào cần thay và làm sao chứng minh đường truy cập cũ đã bị đóng mà workflow hợp lệ vẫn hoạt động.

Bài thuộc chương **Xác thực và RBAC** của module **DEVOPS_ARGO_CD**, tập trung vào token truy cập Argo CD, thu hồi quyền theo đúng lớp và lưu hồ sơ đủ để đối chiếu với hành vi GitOps thực tế.

## 1. Phân biệt luân chuyển credential và thu hồi quyền

| Hành động | Câu hỏi được giải quyết | Điều chưa tự giải quyết |
|---|---|---|
| Tạo token mới | Có credential thay thế nào? | Token cũ đã bị thu hồi chưa? |
| Cập nhật secret CI | Workflow sẽ đọc giá trị nào? | Mọi runner/cache đã ngừng dùng bản cũ chưa? |
| Revoke token | Credential cụ thể còn được server chấp nhận không? | Những token khác của cùng chủ thể còn quyền gì? |
| Sửa role/policy | Chủ thể được làm action/object nào? | Credential còn hợp lệ hoặc phiên đang mở đã được xử lý chưa? |
| Bỏ group membership | Người dùng còn nhận quyền qua nhóm đó không? | Claims/phiên cũ cập nhật theo cơ chế nào? |
| Logout | Phiên/cấu hình đăng nhập ở đường đó được kết thúc ra sao? | Mọi phiên, token và hệ thống upstream khác đã bị thu hồi chưa? |

Nếu cần cả thay credential và giảm quyền, ghi hai mục tiêu riêng. Khi đó kiểm chứng phải có cả token mới dùng được với quyền cần giữ và những request ngoài phạm vi bị từ chối.

### Một kết luận mơ hồ dễ gây bỏ sót

“Đã rotate xong” cần được diễn giải thành trạng thái cụ thể:

```text
Credential mới đã được cấp và đưa tới đúng consumer.
Consumer mới chạy được bằng credential đó.
Credential cũ đã được thu hồi và thử lại không còn dùng được.
Quyền hiệu lực cuối cùng khớp yêu cầu.
Bằng chứng không chứa bearer token và có thể đối chiếu lại.
```

## 2. Kiểm kê đúng loại token và nơi phát hành

| Loại | Nơi quản lý vòng đời chính | Điều cần ghi nhận |
|---|---|---|
| Project role token | Project/role và cơ chế token Argo CD | Project, role, ID/issued-at/expiry và consumer |
| Local account API token | Tài khoản cục bộ Argo CD | Account, token ID/expiry, policy và consumer |
| Phiên SSO/OIDC/Dex | IdP, phiên/token và xử lý của Argo CD theo cấu hình | Issuer, subject/group, thời hạn và đường logout/revocation |
| Credential Argo CD dùng tới cluster | Cluster identity/secret/IAM theo phương án | Identity thực thi và phạm vi Kubernetes |
| Git/Helm registry credential | Hệ thống nguồn và secret tương ứng | Nguồn, owner và đường cung cấp |

Bài tập trung ba dòng đầu. Đừng dùng lệnh revoke project token để suy rằng credential Kubernetes hoặc Git của controller cũng đã được thay.

### Không lẫn client secret OIDC với phiên người dùng

Client secret giúp một client thực hiện phần giao thức phù hợp với IdP. Nó khác với bearer token của người dùng hoặc project role token.

Rotation client secret cần phối hợp registration tại IdP và secret/config của Argo CD/Dex. Nó không mặc định là cách thu hồi riêng một token CI hoặc một phiên người dùng.

## 3. Lập sổ credential chỉ chứa metadata cần thiết

Một bản ghi có ích:

```text
Mã credential nội bộ:
Argo CD instance/endpoint:
Loại credential:
Project/role hoặc account:
ID và issued-at theo metadata thực tế:
Expiry:
Owner nghiệp vụ và owner vận hành:
Pipeline/job/consumer:
Secret store path và phiên bản tham chiếu:
Phạm vi action/object cần thiết:
Ngày kiểm chứng gần nhất:
Credential thay thế và trạng thái thu hồi:
```

Không lưu chuỗi token vào sổ này. Không dùng vài ký tự cắt từ token làm cách chia sẻ credential trong ticket; dùng ID/metadata hoặc mã tham chiếu của secret store.

### Token và subject không phải cùng một định danh

Nhiều project token có thể cùng gắn một role và do đó cùng subject vai trò. Một log chỉ ghi subject chưa chắc phân biệt được token cũ với token mới.

Muốn đối chiếu consumer, kết hợp metadata credential, phiên bản secret, CI run ID và thời điểm request. Nếu hệ thống không ghi token ID cho từng request, nêu rõ giới hạn đó thay vì khẳng định đã truy ra từng token từ log.

### Quyền của role là trạng thái có thể thay đổi

Project token dùng policy của role tương ứng; thay policy có thể thay quyền của token đang còn hiệu lực. Nó không là bản chụp bất biến của quyền lúc phát hành. [Project Roles and Tokens](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

Vì vậy, khi mở role rộng hơn, kiểm kê các token còn sống của role đó. Khi thu hẹp, kiểm chứng consumer cần tiếp tục hoạt động bằng quyền còn lại.

## 4. Chọn thời hạn cùng với khả năng cấp lại

Token có thời hạn giảm thời gian một credential tồn tại mà không được xem lại. Nhưng thời hạn chỉ vận hành được khi có một đường cấp lại hợp lệ và owner theo dõi.

| Workflow | Điều cần cân nhắc |
|---|---|
| Job chạy thường xuyên | Tự động lấy/cấp credential theo thiết kế, thời hạn phù hợp phiên chạy |
| Job chạy theo tháng | Không chờ đến lúc chạy mới phát hiện token đã hết hạn |
| Tích hợp tạm thời | Thời hạn ngắn gắn với công việc và thu hồi khi kết thúc |
| Tài khoản người dùng | Dùng cơ chế SSO/session phù hợp thay vì một token dùng chung lâu dài |

Không đặt một con số thời hạn giống nhau cho mọi consumer mà chưa xét nhịp chạy, cách cấp lại và tác động khi lỗi.

### Project role token

Ví dụ cú pháp tạo token có thời hạn:

```bash
argocd proj role create-token catalog-staging ci-catalog --expires-in 24h --token-only
```

Đầu ra là credential nhạy cảm. Trong workflow thật, đưa qua đường lưu secret được quản lý, không để stdout đi vào log chung. [argocd proj role create-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_create-token/).

### Local account API token

Ví dụ:

```bash
argocd account generate-token --account ci-catalog --expires-in 24h
```

Tài khoản và policy phải được chuẩn bị trước; lệnh tạo token không tự biến account thành role giới hạn đúng một ứng dụng. CLI có lựa chọn thời hạn và ID theo phiên bản. [argocd account generate-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/).

### Token ngắn hạn không tự tạo khả năng tự gia hạn

Một pipeline đang có token chỉ đọc không mặc định được quyền phát hành token thay thế. Thiết kế đường cấp lại tách bạch, hoặc lựa chọn phương án danh tính tích hợp khác được nền tảng hỗ trợ khi phù hợp.

Không giải quyết bài toán cấp lại bằng cách cho mọi token CI quyền quản trị project/account.

## 5. Trình tự rotation có một khoảng chuyển tiếp rõ ràng

```mermaid
flowchart LR
    A[Kiểm kê T0 và consumer] --> B[Cấp T1 đúng phạm vi]
    B --> C[Kiểm chứng T1]
    C --> D[Cập nhật secret và chạy consumer mới]
    D --> E[Thu hồi T0]
    E --> F[Đối chiếu T1 thành công, T0 bị chặn]
    F --> G[Đóng hồ sơ và xử lý bản cũ]
```

T0 là credential đang dùng; T1 là bản thay thế. Trong rotation định kỳ, một khoảng cùng tồn tại có thể được chủ động thiết kế để chuyển consumer. Ghi thời gian/phạm vi và tiêu chí kết thúc khoảng đó.

### Kiểm chứng T1 trước khi cắt T0

Dùng một request đọc vô hại tới đối tượng mà workflow được phép, rồi kiểm tra action/object cần thiết bằng phép hỏi quyền. Nếu cần thử operation runtime, dùng phạm vi đã được review.

Một token đăng nhập được nhưng không đọc đúng app chưa đáp ứng nhu cầu consumer. Một token mới vô tình có quyền rộng hơn T0 cũng chưa đạt mục tiêu rotation giữ nguyên phạm vi.

### Cập nhật consumer phải tạo một lần dùng mới

Một job đã khởi động có thể còn giữ giá trị cũ trong môi trường. Cập nhật secret store chưa chứng minh process đó đã đọc lại secret.

Kiểm chứng bằng một lần chạy mới hoặc cơ chế reload đã được xác định. Ghi CI run ID, secret version và endpoint; không ghi giá trị token vào log để chứng minh nó mới.

### Sự cố lộ credential cần trình tự phù hợp với hiện trạng

Nếu token bị lộ hoặc có truy cập trái ý định, kế hoạch có thể cần thu hồi ngay trước khi hoàn thành chuyển tiếp. Chốt phạm vi ảnh hưởng và đường khôi phục dịch vụ theo tình huống thật.

Đừng kéo dài thời gian credential nghi bị lộ còn hiệu lực chỉ để giữ một quy trình rotation định kỳ có vẻ đẹp về thứ tự.

## 6. Thu hồi đúng credential bằng cơ chế tương ứng

### Project role token

Cú pháp CLI được tài liệu mô tả:

```text
argocd proj role delete-token PROJECT ROLE-NAME ISSUED-AT
```

Đọc metadata của đúng token và đối số mà CLI version đang yêu cầu. Không tự thay issued-at bằng UUID vì giao diện quản lý có hiển thị cả hai loại định danh. [argocd proj role delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_delete-token/).

Kiểm tra token mục tiêu, thực hiện revoke và đọc lại metadata/request. Một response lệnh thành công không thay kiểm chứng sử dụng credential cũ; implementation có thể xử lý một số trường hợp mục tiêu không còn tồn tại như thao tác không lỗi. [Project token deletion implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/project/project.go).

### Local account token

Cú pháp khác:

```text
argocd account delete-token --account ACCOUNT_NAME TOKEN_ID
```

Dùng ID của token đúng account, không dùng issued-at theo thói quen từ project command. [argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

### Không cần phá khóa ký toàn hệ thống cho một token riêng

Khi mục tiêu là thu hồi một credential, ưu tiên cơ chế đúng phạm vi. Xóa hoặc thay các key cốt lõi của bản cài mà chưa đánh giá có thể ảnh hưởng nhiều phiên/consumer không liên quan.

Việc thay khóa ký, tắt account hoặc thu hồi toàn bộ role là những thay đổi khác, cần phạm vi và phương án phục hồi tương ứng.

## 7. Thu hồi quyền của người dùng hoặc tích hợp

Một credential có thể vẫn hợp lệ về xác thực nhưng không còn được phép sync app sau khi policy đổi. Đó là một kiểm chứng quyền, khác với chứng minh token đã bị revoke.

| Mục tiêu | Thao tác cần đánh giá | Kiểm chứng |
|---|---|---|
| Bỏ quyền sync của một nhóm | Role/policy/group binding phù hợp | sync bị từ chối, get cần giữ vẫn hoạt động |
| Ngừng một pipeline | Revoke credential và bỏ đường secret/cấp lại | Request cũ bị chặn, job không tự nhận token mới ngoài ý định |
| Thu hồi toàn bộ account | Tắt/thu hồi account và các quyền/credential liên quan | Đường đăng nhập/token theo cơ chế account không còn được chấp nhận |
| Offboarding người SSO | IdP membership/account, session và RBAC | Phiên/request mới và phiên đang tồn tại được đánh giá đúng |

### Kiểm tra tổng quyền còn lại

Một người có thể nhận quyền từ default, global role, project role hoặc nhiều group. Xóa một binding không tự chứng minh mọi đường quyền đã mất.

Quyền mặc định có quy tắc hiệu lực riêng và không được coi là có thể thu hồi tùy ý bằng một deny thêm vào project. [RBAC Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

### Đừng dùng lỗi mạng làm bằng chứng thu hồi

Request timeout hoặc không phân giải được DNS không chứng minh credential bị chặn. Dùng cùng server/đối tượng, kiểm tra một credential hợp lệ vẫn hoạt động và đối chiếu loại lỗi cùng log phù hợp.

Khi API cố ý trả lỗi ít chi tiết, lưu kết quả đúng mức quan sát được. Không tự suy ra một nguyên nhân xác thực cụ thể chỉ từ thông báo từ chối chung.

## 8. Session SSO và logout theo đúng đường triển khai

Phiên SSO liên quan IdP, token/claims và xử lý của Argo CD/Dex theo phiên bản. Thay membership tại IdP không bảo đảm mọi phiên đã phát hành lập tức nhận claims mới.

Tài liệu hiện hành mô tả server-side revocation khi logout và trường hợp chỉ hoàn tất logout cục bộ khi server không thể truy cập. Vì vậy cần đọc kết quả thực tế, không chỉ dòng thông báo local đã logout. [Token Revocation and Session Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#token-revocation-and-session-management).

### Phân biệt những việc có thể cần làm

```text
Đóng phiên/cấu hình local
Xử lý session hoặc token trên Argo CD
Kết thúc session upstream nếu được cấu hình
Bỏ membership hoặc tắt account tại IdP
Kiểm chứng quyền và các kết nối đã mở
```

Không dùng logout trên một máy làm cách thu hồi mọi project token của cùng một đội. Không dùng revoke token CI làm bằng chứng tài khoản SSO của owner đã bị vô hiệu hóa.

### Request mới và operation đã chạy

Thu hồi credential không tự hoàn tác một sync đã được server chấp nhận hoặc một thay đổi workload đã xảy ra. Cần đọc operation, resource live và những phiên/kết nối liên quan theo quy trình vận hành riêng.

Với terminal hoặc luồng đang mở, kiểm chứng hành vi kết thúc/kiểm tra lại quyền của phiên bản thật. Một phép can-i mới không mô tả đầy đủ mọi kết nối tồn tại trước đó.

## 9. Bằng chứng truy cập cần nhiều nguồn

| Nguồn | Điều có thể chứng minh | Giới hạn cần nêu |
|---|---|---|
| Git/PR | Nội dung policy/manifest đổi, tác giả và review | Không mô tả một-một mọi request runtime |
| IdP | Sự kiện xác thực, membership/session theo khả năng hệ thống | Chưa chứng minh action Argo CD đã được cho phép |
| Argo CD events/logs | Request/thao tác và ngữ cảnh ứng dụng được ghi nhận | Mức trường/audit khác theo đường/version |
| CI/job | Consumer và lần chạy, secret version tham chiếu | Không tự chứng minh server đã dùng đúng token nếu thiếu đối chiếu |
| Proxy/ingress | Request/địa chỉ nguồn theo cấu hình logging | Cần hiểu proxy chain và trường nào đáng tin cậy |
| Kubernetes audit | Request API xuống cluster theo identity thực thi | Có thể thấy identity controller thay vì người cuối |
| Resource live | UID, trạng thái hoặc nội dung sau operation | Không tự kể toàn bộ lịch sử người đã yêu cầu |

Tài liệu bảo mật Argo CD phân biệt lịch sử Git với sự kiện cluster và mô tả events/logging. [Security — Auditing and Logging](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#auditing).

Kubernetes audit có policy/backend và mức dữ liệu thu thập riêng. Không mặc định mọi cluster đã lưu đủ request body hay giữ log dài hạn. [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### Ai commit và ai sync có thể là hai người

Một thay đổi được merge bởi người A có thể được người B hoặc một controller đồng bộ sau đó. Khi cần xác định hành động triển khai, nối commit/revision với operation và subject liên quan.

Tương tự, Kubernetes audit ghi một ServiceAccount không tự quy được hành động về một người nếu nhiều request đi qua cùng controller. Cần thêm bằng chứng từ lớp Argo CD/consumer.

### Không khẳng định độ chi tiết mà hệ thống không ghi

Một log mở terminal chưa chắc ghi mọi câu lệnh. Một log có subject role chưa chắc ghi token ID. Một event tạo token chưa chắc đủ chỉ ra bản secret nào đã được pipeline dùng.

Phân biệt thông tin quan sát trực tiếp với suy luận từ tương quan thời điểm/consumer. Ghi điều kiện của suy luận để người review hiểu độ chắc chắn.

## 10. Lưu hồ sơ mà không biến nó thành kho credential

Một hồ sơ rotation tối thiểu:

```text
Mã thay đổi và mục tiêu:
Instance/endpoint:
Project/role hoặc account:
Credential T0/T1: ID/issued-at/expiry, không có bearer value:
Owner và consumer:
Secret version trước/sau:
Thời điểm UTC của từng mốc:
Request/đối tượng kiểm chứng:
Kết quả T1 trước/sau revoke:
Kết quả T0 trước/sau revoke:
Bằng chứng policy và operation liên quan:
Người thực hiện/review:
Phần chưa được bao phủ:
```

### Events và Pod logs không phải kho lưu dài hạn mặc định

Nếu cần giữ bằng chứng lâu hơn vòng đời của events hoặc Pod, chuyển dữ liệu qua hệ thống thu thập được quản lý. Chốt retention, quyền đọc, khả năng truy xuất và bảo vệ khỏi thay đổi theo chính sách tổ chức.

Không đặt một thời hạn cố định cho mọi tổ chức nếu chưa có yêu cầu. Điều cần thiết là người vận hành biết dữ liệu nào còn có thể truy xuất và ai có quyền xem.

### Chỉ thu thập phần cần cho mục tiêu

Ví dụ đọc events của một Application lab:

```bash
kubectl get events -n argocd --field-selector involvedObject.kind=Application,involvedObject.name=rotation-demo
```

Ghi cả thời điểm thu thập và namespace/cluster. Nếu có nhiều Application cùng tên ở các namespace, bổ sung danh tính tương ứng trong hồ sơ.

Khi lấy log server/proxy, dùng khoảng thời gian và nhãn đúng bản cài, kiểm tra dữ liệu nhạy cảm trước khi chuyển tới báo cáo. Không đính kèm nguyên token, authorization header, client secret hoặc payload bí mật để chứng minh truy cập.

## 11. Lab: luân chuyển hai project token chỉ có quyền đọc

Lab không cần phát hành workload production. Chuẩn bị Argo CD riêng, namespace đích `rotation-lab` đã tồn tại, repository lab và context quản trị `rotation-lab-admin` được cấp quyền phù hợp.

### 11.1. Project, role và Application mục tiêu

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rotation-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rotation-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: ci-reader
      description: Chỉ đọc Application rotation-demo để kiểm chứng credential
      policies:
        - p, proj:rotation-lab:ci-reader, applications, get, rotation-lab/rotation-demo, allow
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rotation-demo
  namespace: argocd
spec:
  project: rotation-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/token-rotation
  destination:
    server: https://kubernetes.default.svc
    namespace: rotation-lab
```

Path ứng dụng chứa một ConfigMap tên `rotation-demo-settings`, namespace `rotation-lab`, với dữ liệu lab không nhạy cảm. Người quản trị chuẩn bị nguồn, tạo/sync baseline và ghi Application/ConfigMap hiện có.

Role token trong bài chỉ đọc app, không được cấp sync hoặc quyền phát hành token thay thế. Việc cấp/revoke do danh tính quản trị lab thực hiện.

### 11.2. Tạo T0 và kiểm chứng baseline

Trong phiên không có token CI khác ghi đè credential quản trị:

```powershell
$labTokenT0 = argocd --argocd-context rotation-lab-admin proj role create-token `
    rotation-lab ci-reader --expires-in 30m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labTokenT0)) {
    throw 'Không tạo được T0'
}
$labTokenT0 = $labTokenT0.Trim()
```

Không in biến token hoặc ghi transcript chứa giá trị. Đọc metadata role/token bằng đường quản trị và ghi ID, issued-at, expiry của T0.

Trong lab này, giữ hai token phân biệt rõ theo metadata. Nếu CLI revoke yêu cầu issued-at, xác minh issued-at của T0/T1 đủ để chọn đúng token trước khi tiếp tục; không cấp dồn rồi suy đoán đối tượng cần thu hồi.

### 11.3. Hàm thử đọc không xuất token

Ví dụ PowerShell chạy một request đọc bằng credential được truyền vào và khôi phục môi trường:

```powershell
function Test-RotationLabRead {
    param([Parameter(Mandatory = $true)][string]$Bearer)
    $savedRotationAuth = $env:ARGOCD_AUTH_TOKEN
    try {
        $env:ARGOCD_AUTH_TOKEN = $Bearer
        argocd --argocd-context rotation-lab-admin app get rotation-demo --output json |
            Out-Null
        $readExitCode = $LASTEXITCODE
        [PSCustomObject]@{
            CheckedAtUtc = [DateTime]::UtcNow.ToString('o')
            ExitCode = $readExitCode
            Target = 'rotation-lab/rotation-demo'
        }
    }
    finally {
        if ($null -eq $savedRotationAuth) {
            Remove-Item Env:ARGOCD_AUTH_TOKEN -ErrorAction SilentlyContinue
        }
        else {
            $env:ARGOCD_AUTH_TOKEN = $savedRotationAuth
        }
    }
}
```

Dùng:

```powershell
Test-RotationLabRead -Bearer $labTokenT0
```

Kết quả exit thành công là một bằng chứng request đọc tại thời điểm đó. Ghi thêm nguyên nhân lỗi đã được làm sạch khi request thất bại; đừng tự coi mọi exit khác không là revoke.

Context trong ví dụ chọn endpoint. Biến môi trường trong hàm cung cấp token lab; xác minh CLI không còn flag/đường credential khác ghi đè. Không dùng `--core` cho phép thử này.

### 11.4. Tạo T1 và mô phỏng chuyển consumer

Bằng danh tính quản trị đã khôi phục, tạo token mới có thời hạn:

```powershell
$labTokenT1 = argocd --argocd-context rotation-lab-admin proj role create-token `
    rotation-lab ci-reader --expires-in 30m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labTokenT1)) {
    throw 'Không tạo được T1'
}
$labTokenT1 = $labTokenT1.Trim()
Test-RotationLabRead -Bearer $labTokenT1
```

Ghi metadata T1 và xác nhận request đọc thành công trước khi revoke T0. Đồng thời kiểm tra T0 vẫn còn hoặc đã mất hiệu lực thực tế; việc tạo T1 không được coi là bằng chứng T0 tự mất hiệu lực.

Nếu có pipeline lab, đưa T1 vào secret version mới qua cơ chế được quản lý và chạy một job đọc trạng thái mới. Ghi run ID/secret version, không echo biến môi trường.

Nếu chỉ thực hành trong shell, ghi rõ đó là mô phỏng consumer bằng hàm đọc, chưa kiểm chứng secret injection của một nền tảng CI.

### 11.5. Thu hồi đúng T0

Khôi phục credential quản trị, đọc lại metadata và chọn issued-at của T0 theo CLI đang dùng:

```text
argocd --argocd-context rotation-lab-admin proj role delete-token rotation-lab ci-reader ISSUED_AT_CUA_T0
```

Thay đối số cuối bằng giá trị thực tế và xác nhận đúng token lab. Không truyền chuỗi token vào đối số định danh.

Sau lệnh revoke, kiểm chứng cặp:

```powershell
Test-RotationLabRead -Bearer $labTokenT1
Test-RotationLabRead -Bearer $labTokenT0
```

Mục tiêu là T1 vẫn đọc được cùng Application/endpoint trong khi T0 không còn được chấp nhận. Đối chiếu loại lỗi và metadata/log để loại khả năng nhầm target, app bị xóa hoặc server không hoạt động.

### 11.6. Hoàn tất hồ sơ và kết thúc lab

Lập bảng:

| Credential | Trước đổi consumer | Sau cấp T1 | Sau revoke T0 |
|---|---|---|---|
| T0 | Đọc được theo baseline | Kiểm chứng thực tế | Bị từ chối |
| T1 | Chưa có | Đọc được | Vẫn đọc được |

Đính kèm metadata, UTC timestamps, target, kết quả request và bằng chứng consumer tương ứng. Không đính kèm token.

Khi xong bài, revoke T1 bằng đúng metadata theo quy trình tương tự, xác nhận không còn consumer cần dùng rồi bỏ các biến:

```powershell
$labTokenT0 = $null
$labTokenT1 = $null
```

Bỏ biến không thay thao tác revoke đã thực hiện trên server. Dọn resource lab bằng danh tính quản trị đúng phạm vi nếu cần; không cấp thêm quyền xóa cho role reader để dọn bài.

## 12. Xử lý khi rotation hoặc revoke không như dự kiến

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| T1 không đọc được app | Đúng endpoint, project/role/account và policy mục tiêu chưa? |
| Secret mới đã lưu nhưng job dùng bản cũ | Process/job mới, scope biến, cache hoặc đường secret injection |
| Revoke báo thành công mà T0 vẫn dùng được | Đúng token metadata, đúng server, credential fallback và kết quả request thật |
| Cả T0/T1 cùng thất bại | Network, app/target, thời hạn hoặc policy chung có đổi không? |
| T0 lỗi nhưng T1 cũng không kiểm chứng được | Chưa đủ bằng chứng kết luận rotation hoàn tất |
| Chỉ bỏ group nhưng token CI vẫn dùng được | Token thuộc role/account nào, cơ chế revoke đã tác động đúng credential chưa? |
| Logout local thành công khi server lỗi | Phần server-side/upstream có thật sự được hoàn tất không? |
| Sau revoke vẫn có sync đang chạy | Operation có được chấp nhận trước mốc revoke không? |
| Role thu hẹp nhưng chủ thể vẫn có quyền | Default/global/project/group khác còn cấp không? |
| Credential cũ xuất hiện lại sau restore | Secret version, metadata token hoặc nguồn cấu hình cũ nào được phục hồi? |

### Không rollback về credential đã bị lộ

Nếu T1 lỗi trước khi cắt T0 trong rotation định kỳ, có thể giữ trạng thái chuyển tiếp theo kế hoạch và sửa nguyên nhân. Nhưng khi T0 đã bị xác định lộ hoặc cần thu hồi, không phục hồi nó chỉ để làm workflow chạy lại nhanh.

Cấp credential mới đúng phạm vi và sửa đường consumer. Quyết định phục hồi dịch vụ phải giữ rõ trạng thái credential nào còn được tin cậy.

## 13. Duy trì kiểm soát sau mỗi đợt thay đổi

Một đợt rotation có thể kết thúc khi đã xác nhận:

- Credential mới phục vụ đúng consumer với quyền cần thiết.
- Credential cũ đã được thu hồi và request mới bằng nó bị chặn.
- Bản secret/cấu hình cũ được xử lý theo chính sách lưu trữ tương ứng.
- Quyền ngoài ý định không được mở rộng trong lúc khắc phục lỗi.
- Hồ sơ có đủ metadata và liên kết tới nguồn bằng chứng còn truy xuất được.

### Kiểm tra tính nhất quán thời gian

Dùng UTC hoặc ghi rõ timezone cho các mốc phát hành, cập nhật secret, request và revoke. Khi clock lệch hoặc log tới hệ thống thu thập chậm, nêu giới hạn đó trong việc đối chiếu.

Không tự điều chỉnh timestamp bằng cách đặt giá trị giả trong báo cáo để làm chuỗi sự kiện có vẻ khớp.

### Bảo toàn khả năng truy xuất

Kiểm tra quyền đọc của người review và vị trí lưu bằng chứng. Nếu dùng checksum để kiểm tra bản lưu không đổi, hiểu rằng checksum chỉ hỗ trợ kiểm tra tính toàn vẹn của bản đã lưu; nó không tự chứng minh nguồn log đã ghi đầy đủ hoặc danh tính được quy kết là đúng.

Thiết kế mức lưu vết dựa trên câu hỏi tổ chức cần trả lời: ai được cấp, credential nào được dùng, hành động nào được chấp nhận và quyền cũ đã bị thu hồi ra sao.

## 14. Kết quả cần đạt

Bạn cần phân biệt được thay token, revoke credential và thu hồi quyền; thực hiện chuyển consumer có kiểm chứng và chứng minh token cũ bị chặn mà đường hợp lệ vẫn hoạt động.

Bằng chứng tốt nối metadata credential, policy, consumer và request thực tế mà không lưu bearer token. Khi quy trình này có owner và được lặp lại theo nhịp vận hành phù hợp, quyền truy cập Argo CD trở thành một phần được quản lý rõ ràng của hệ thống GitOps.