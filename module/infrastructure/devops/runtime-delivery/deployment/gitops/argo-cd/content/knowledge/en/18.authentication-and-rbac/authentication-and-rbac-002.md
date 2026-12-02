# Quản lý tài khoản cục bộ và token phục vụ tự động hóa

## Mục tiêu và bối cảnh

Một pipeline có thể cần yêu cầu Argo CD đồng bộ Application sau khi thay đổi Git đã được duyệt. Pipeline cần một danh tính rõ ràng, quyền đúng tác vụ và credential có vòng đời quản lý được. Dùng phiên đăng nhập cá nhân hoặc tài khoản admin cho mọi job khiến việc xác định trách nhiệm và thu hồi quyền trở nên khó khăn.

Bài học thuộc phần xác thực và RBAC của DEVOPS_ARGO_CD. Bạn sẽ tạo tài khoản cục bộ cho automation, cấp quyền tối thiểu, phát hành token có hạn dùng, dùng token trong môi trường CI, rotation và kiểm chứng thu hồi.

Tình huống xuyên suốt:

~~~text
Tài khoản: svc-ci-sync-lab
Mục đích: đọc và sync đúng Application gitops-lab/automation-demo
Không cần: sửa source/destination, tạo project, quản trị cluster entry
Credential: API token có ID riêng và thời hạn được xác định
~~~

Các ví dụ cấu hình và thao tác là hướng dẫn thực hành trên lab. Bài không yêu cầu tạo token thật trong hội thoại hoặc đưa giá trị token vào báo cáo.

## 1. Phân biệt tài khoản, capability, RBAC và token

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Tài khoản cục bộ | `svc-ci-sync-lab` | Danh tính tồn tại trong cấu hình Argo CD |
| Capability | `apiKey`, `login` | Cho phép kiểu xác thực/quản lý credential tương ứng |
| RBAC | get/sync trên một Application | Quy định hành động danh tính được phép thực hiện |
| API token | Chuỗi bearer credential | Dùng để chứng minh danh tính khi gọi API |
| AppProject | `gitops-lab` | Giới hạn nguồn, đích và resource của Application |
| Credential Git/Kubernetes | Git token, ServiceAccount/IAM | Argo CD dùng khi truy cập source hoặc cluster đích |

API token Argo CD không phải credential Git của pipeline, không phải token Kubernetes của controller và không chứa nội dung mong muốn cần triển khai.

Một account có `apiKey` chưa tự được phép sync mọi ứng dụng. Một token xác thực thành công vẫn có thể bị RBAC hoặc AppProject chặn ở thao tác sau.

### 1.1. Local account phù hợp với nhu cầu nào?

Argo CD hỗ trợ local account cho automation có quyền giới hạn hoặc nhóm nhỏ. Local account không cung cấp đầy đủ đặc tính quản trị danh tính như một hệ thống SSO; username có giới hạn độ dài 32 ký tự.

Tài khoản được khai báo trong `argocd-cm`. Capability `apiKey` cho phép phát hành token API; `login` phục vụ đăng nhập bằng mật khẩu. Mỗi account còn cần policy RBAC phù hợp, nếu không sẽ nhận quyền từ `policy.default`. [Argo CD Local Users/Accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#local-usersaccounts).

### 1.2. Token khác nhau của cùng account không tự có quyền khác nhau

Hai token của `svc-ci-sync-lab` có thể có ID, thời gian phát hành và hạn dùng khác nhau, nhưng vẫn đại diện cùng account. Chúng chịu quyền hiệu lực của account đó.

Không dùng token ID như `prod-token` hoặc `read-only-token` để suy ra token đã được hạn chế riêng. Nếu hai tác vụ cần phạm vi quyền khác nhau, hãy thiết kế danh tính hoặc cơ chế token/project role phù hợp, thay vì chỉ đổi tên ID.

RBAC thay đổi có thể ảnh hưởng những token còn hiệu lực của account. Không coi quyền tại thời điểm phát hành là bản quyền được đóng băng trong token.

## 2. Khai báo tài khoản automation

Hợp nhất phần sau vào cấu hình `argocd-cm` hiện có:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  accounts.svc-ci-sync-lab: apiKey
  accounts.svc-ci-sync-lab.enabled: "true"
~~~

Ví dụ chỉ cấp `apiKey` vì tác vụ không cần đăng nhập mật khẩu. Không cần thêm `login` chỉ để pipeline dùng API token.

Đây là phần cấu hình cần hợp nhất, không phải bản thay toàn bộ ConfigMap đang có SSO, URL hoặc resource customization. Nếu Argo CD được Git/Helm/Kustomize quản lý, sửa nguồn sở hữu để cấu hình không bị hoàn nguyên.

### 2.1. Capability không phải quyền quản trị ứng dụng

So sánh:

~~~yaml
accounts.human-lab: login
accounts.svc-ci-sync-lab: apiKey
accounts.operator-lab: apiKey, login
~~~

Các dòng này xác định khả năng của từng account. Quyền create, update, sync, delete Application vẫn phải được cấp qua RBAC.

Tài khoản `apiKey` không cần một mật khẩu chỉ để xác thực token. Với account có `login`, quản lý mật khẩu bằng lệnh/quy trình account tương ứng, không đặt mật khẩu rõ trong ConfigMap.

### 2.2. Bật, tắt và xóa là các quyết định khác nhau

| Thao tác | Ý nghĩa |
| --- | --- |
| `accounts.<name>.enabled: "false"` | Vô hiệu hóa account khi server đánh giá cấu hình mới |
| Bỏ capability `apiKey` | Thay khả năng dùng token API của account |
| Xóa một token theo ID | Thu hồi credential cụ thể khỏi danh sách token |
| Bỏ khai báo account | Xóa danh tính cấu hình, cần dọn metadata/credential liên quan theo quy trình |
| Xóa RBAC của account | Thay quyền hiệu lực, không đồng nghĩa token đã bị thu hồi |

Không coi tắt rồi bật lại account là rotation. Nếu metadata token vẫn tồn tại, việc bật lại có thể làm token chưa hết hạn được chấp nhận trở lại. Khi mục tiêu là thu hồi, cần xử lý token và kiểm chứng đúng mục tiêu đó.

## 3. Cấp quyền đúng tác vụ

### 3.1. Ví dụ chỉ get và sync một Application

Hợp nhất vào `argocd-rbac-cm`:

~~~yaml
data:
  policy.svc-ci-sync-lab.csv: |
    p, svc-ci-sync-lab, applications, get, gitops-lab/automation-demo, allow
    p, svc-ci-sync-lab, applications, sync, gitops-lab/automation-demo, allow
~~~

Đây là policy gán trực tiếp cho local account. Nếu môi trường dùng `policy.csv` làm nguồn duy nhất, hợp nhất các dòng vào cấu hình đang được quản lý.

Không cần cấp `applications, *`, `projects, *` hoặc `clusters, *` để thực hiện tác vụ get/sync đã xác định. Nếu pipeline còn cần tạo Application hoặc sửa source, phải mô tả tác vụ đó riêng và cấp quyền tương ứng sau khi đánh giá.

Trong môi trường cho Application ở namespace khác control plane, định dạng object RBAC có thể bao gồm namespace Application. Không áp dụng máy móc `project/app` cho mọi cấu hình.

### 3.2. Kiểm tra quyền mặc định và policy khác

Account nhận quyền từ toàn bộ cấu hình RBAC hiệu lực. Nếu `policy.default` hoặc một policy khác đã cho quyền rộng, hai dòng hẹp ở trên không làm account trở nên hẹp theo ý định.

Cần kiểm tra:

- `policy.default` và default role.
- Các file/field policy được hợp nhất.
- Policy trực tiếp theo account.
- Role/group mapping có liên quan.
- Các quyền đối với `accounts`, project, repository và cluster entry.
- Quyền Kubernetes trực tiếp của runner nếu runner còn có kubeconfig.

Quyền từ default policy có semantics riêng; không dùng một deny bổ sung để mặc định coi đã giảm mọi quyền được cấp từ default. [Argo CD RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### 3.3. Tránh nhập nhằng tên local account và nhóm SSO

Một tên local account có thể trùng giá trị claim/group của SSO. Đặc biệt, mapping dạng `g, <name>, <role>` có thể làm phạm vi role rộng hơn người quản trị dự kiến.

Chọn quy ước tên riêng cho automation và kiểm tra claims đang được dùng. Tài liệu RBAC khuyến nghị policy trực tiếp cho local user trong tình huống nhập nhằng, thay vì gắn một role đặc quyền theo tên dễ trùng. [RBAC Local Users/Accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#local-usersaccounts).

### 3.4. Sync là quyền có tác động vận hành

Quyền sync có thể áp dụng desired state hiện tại, thực hiện hook hoặc tham gia cleanup theo cấu hình Application. Account không cần quyền delete Application để một lần sync có prune/hook tạo tác động xóa tài nguyên.

Vì vậy, nguồn Git, AppProject và cấu hình sync của Application vẫn cần được quản lý. “Token chỉ có sync” không có nghĩa token chỉ thực hiện thao tác đọc.

## 4. Phát hành token có hạn dùng và ID riêng

### 4.1. Kiểm tra account bằng danh tính quản trị

Trong phiên quản trị không có token CI được nạp vào biến môi trường:

~~~powershell
argocd account get --account svc-ci-sync-lab --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được account automation' }
~~~

`bootstrap-admin` là Argo CD context có quyền quản lý account lab. Đọc enabled/capability và metadata token hiện có.

Không mặc định `account list` của một user trả toàn bộ account trong instance; kết quả còn phụ thuộc quyền đọc account.

### 4.2. Capture token mà không in giá trị

Ví dụ PowerShell phát hành token lab:

~~~powershell
$tokenIdV1 = 'lab-sync-' + [Guid]::NewGuid().ToString('N')

$tokenOutputV1 = argocd account generate-token --account svc-ci-sync-lab --expires-in 1h --id $tokenIdV1 --argocd-context bootstrap-admin
$tokenCreateExitCode = $LASTEXITCODE

if ($tokenCreateExitCode -ne 0) { throw 'Phát hành token không thành công' }

$tokenV1 = ($tokenOutputV1 -join '').Trim()
if ([string]::IsNullOrEmpty($tokenV1)) { throw 'Không nhận được token' }
~~~

Không gõ `$tokenV1` để xem giá trị, không đưa vào `Write-Output` và không lưu vào artifact/log. Bước tiếp theo là chuyển vào secret store của CI hoặc phiên client lab được kiểm soát.

Cờ `--expires-in` xác định hạn dùng. Nếu bỏ cờ này, mặc định CLI hiện hành là `0s`, tức không hết hạn. `--id` cho phép đặt định danh token; khi bỏ ID, CLI/server tạo giá trị phù hợp. [argocd account generate-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/).

`1h` là lựa chọn cho lab, không phải thời hạn chung cho mọi pipeline. Chọn thời hạn theo thời gian job cần hoạt động, khả năng cấp lại và quy trình rotation.

### 4.3. ID là metadata quản trị, token là bí mật

Hồ sơ có thể ghi:

~~~text
Account: svc-ci-sync-lab
Token ID: lab-sync-<giá trị duy nhất>
Mục đích: sync automation-demo trong lab
Người sở hữu: nhóm vận hành CI
Nơi lưu: secret reference của pipeline
Thời gian phát hành/hết hạn: ...
Lần rotation/thu hồi: ...
~~~

Không ghi chuỗi JWT đầy đủ vào hồ sơ. Token ID dùng cho inventory và revoke; nó không thay thế bearer token khi xác thực.

Dùng ID mới cho mỗi lần phát hành, kể cả sau khi token cũ đã bị thu hồi. Không dùng một ID cố định như `ci-token` cho mọi thế hệ rồi coi metadata mới chắc chắn phân biệt được credential cũ.

### 4.4. Không phát hành nhầm token của account đang đăng nhập

Nếu bỏ `--account`, CLI tạo token cho account hiện tại. Trong phiên admin, điều này có thể dẫn đến phát hành token quyền cao ngoài ý định.

Viết tường minh account trong lệnh cấp và thu hồi. Đối chiếu metadata bằng `account get` sau khi cấp, không cần giải mã/đưa token lên một website để biết nó thuộc quy trình nào.

## 5. Sử dụng token trong CI

### 5.1. Tách credential khỏi source và log

Secret store của CI đưa token vào `ARGOCD_AUTH_TOKEN` tại thời điểm chạy. Server được cấu hình riêng, ví dụ:

~~~text
ARGOCD_SERVER=argocd.lab.example.com
ARGOCD_AUTH_TOKEN=<được CI inject từ secret store>
~~~

Bảo vệ biến khỏi output debug và không đưa secret vào log, cache, artifact, URL hoặc lệnh có literal token. Biến môi trường vẫn là credential nhạy cảm trong runner, nên không cho job/nhánh không được tin cậy dùng chung phạm vi secret đó.

Token Argo CD không phải thứ pipeline cần ghi vào Git để Argo CD đọc manifest. Git và Argo CD API là hai đường xác thực riêng.

### 5.2. Runner phải dùng đúng token đang kiểm chứng

Dùng runner/phiên client tách biệt với phiên quản trị, không chứa context admin hoặc kubeconfig quản trị dùng ngoài ý định.

Đối với lab, có thể chọn một file client config mới để tránh dùng credential đã lưu:

~~~powershell
$ciClientConfig = Join-Path ([System.IO.Path]::GetTempPath()) ('argocd-ci-' + [Guid]::NewGuid().ToString('N') + '.yaml')
$ciServer = 'argocd.lab.example.com'

if ([string]::IsNullOrEmpty($env:ARGOCD_AUTH_TOKEN)) {
    throw 'CI chưa nhận token từ secret store'
}

$clientArgs = @('--server', $ciServer, '--config', $ciClientConfig)
~~~

Các lệnh sau dùng `@clientArgs` và token từ biến môi trường. Không dùng `--core` trong bài: mode đó dùng đường Kubernetes trực tiếp, không kiểm chứng API token Argo CD.

Nếu server dùng proxy yêu cầu gRPC-Web, cấu hình transport phù hợp với hệ thống. Cấu hình CA/trust đúng; không dùng bỏ kiểm tra TLS làm mặc định để chữa mọi lỗi kết nối.

### 5.3. Script thực hiện đúng tác vụ

~~~powershell
argocd app get automation-demo @clientArgs
$getExitCode = $LASTEXITCODE
if ($getExitCode -ne 0) { throw 'Không đọc được Application bằng danh tính CI' }

argocd app sync automation-demo --prune=false --dry-run=false @clientArgs
$syncExitCode = $LASTEXITCODE
if ($syncExitCode -ne 0) { throw 'Sync không thành công; đọc operation và lỗi cụ thể' }
~~~

Đây là ví dụ cho Application lab đã được quản lý source/destination. Nếu cần chờ trạng thái sync/health, thêm bước wait với điều kiện phù hợp và kiểm tra revision/operation thực tế.

`--prune=false` chỉ thể hiện quyết định prune của lần sync. Nó không tự vô hiệu hóa hook hoặc mọi cơ chế xóa khác trong Application; lab không có hook/recreate để giữ phạm vi rõ.

Nếu chỉ cần Argo CD tự đồng bộ sau khi Git thay đổi, pipeline có thể chỉ cần quyền cập nhật Git và không cần gọi sync API. Khi một tác vụ không cần token Argo CD, không tạo thêm token chỉ vì đó là pipeline triển khai.

### 5.4. Thu hồi token không dừng operation đã được chấp nhận

Token dùng để xác thực yêu cầu API. Một sync operation đã được server tiếp nhận có vòng đời riêng trên controller.

Sau revoke, việc controller tiếp tục operation đã bắt đầu không chứng minh token cũ còn được API chấp nhận. Nếu cần dừng operation, đó là hành động vận hành khác cần được xử lý theo phạm vi và quyền phù hợp.

## 6. Token lifecycle: cấp, dùng, rotation, thu hồi

~~~mermaid
flowchart LR
    A[Tạo account và RBAC] --> B[Cấp token V1 có expiry và ID]
    B --> C[Nạp vào secret store CI]
    C --> D[Kiểm tra tác vụ và phạm vi]
    D --> E[Cấp token V2, ID mới]
    E --> F[Chuyển job sang V2]
    F --> G[Thu hồi V1]
    G --> H[Kiểm chứng V1 bị từ chối, V2 hoạt động]
    H --> E
~~~

### 6.1. Rotation có khoảng chuyển tiếp được kiểm soát

Một trình tự:

1. Xác định mọi pipeline đang dùng token V1.
2. Cấp V2 với ID mới và hạn dùng phù hợp.
3. Nạp V2 vào secret store và khởi chạy canary/job kiểm tra.
4. Xác nhận danh tính, quyền get/sync và kết quả mới.
5. Chuyển toàn bộ consumer sang V2.
6. Thu hồi V1 theo ID.
7. Kiểm chứng V1 không còn xác thực được, V2 vẫn hoạt động.
8. Cập nhật inventory và mốc rotation tiếp theo.

Hai token có thể cùng tồn tại ngắn hạn để chuyển consumer. Đừng để V1 tồn tại vô thời hạn chỉ vì job V2 đã thành công.

### 6.2. Thu hồi theo ID

Trong phiên quản trị riêng:

~~~powershell
argocd account delete-token --account svc-ci-sync-lab TOKEN_ID_TO_REVOKE --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Yêu cầu thu hồi token thất bại' }

argocd account get --account svc-ci-sync-lab --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được metadata sau thu hồi' }
~~~

Thay bằng ID đã lưu, không đưa chuỗi JWT vào đối số ID. Đọc phản hồi để bảo đảm thao tác được thực hiện; một lời nhắc bị hủy không phải thu hồi thành công. [argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

Sau đó, từ client cô lập chỉ nạp V1, gửi yêu cầu mới từng thành công. Đọc lỗi authentication/token phù hợp. Từ client chỉ nạp V2, kiểm tra lại tác vụ hợp lệ.

Không dùng kết quả job có thể fallback sang context admin, credential khác hoặc `--core` làm bằng chứng revoke.

### 6.3. Vì sao server có thể từ chối token vẫn chưa hết hạn?

Mã kiểm tra token local được đối chiếu còn xem account enabled, capability, token ID trong metadata và thay đổi mật khẩu. Hạn dùng là một điều kiện, không phải điều kiện duy nhất. [Mã xác minh token local](https://github.com/argoproj/argo-cd/blob/master/util/session/sessionmanager.go).

Hệ quả:

- Token có chữ ký/hạn dùng còn đúng vẫn có thể đã bị revoke.
- Account disabled không cần chờ token hết hạn mới có tác dụng khi cấu hình đã được server quan sát.
- Đổi mật khẩu account có thể ảnh hưởng token đã phát hành trước đó theo cơ chế password modification time.
- Tắt/bật account không tự xóa danh sách token cũ.
- Không nên tái sử dụng ID token cho thế hệ credential mới.

Trong hệ thống nhiều replica, cần kiểm chứng cấu hình/metadata đã được đồng bộ và kết quả yêu cầu mới, không chỉ đọc một phản hồi quản trị rồi suy ra mọi client đã được kiểm tra.

### 6.4. Quyền tự quản token của account cần được hiểu đúng

Trong mã account API được đối chiếu, một account local có đường kiểm tra quyền đối với chính nó; phát hành/xóa token còn kiểm tra capability và metadata. Vì vậy không nên hứa rằng “không cấp `accounts, update` qua RBAC thì account apiKey không thể tự quản token của nó”. [Mã account token API](https://github.com/argoproj/argo-cd/blob/master/server/account/account.go).

Khi đánh giá token automation, coi credential đó là danh tính nhạy cảm có vòng đời cần quản lý, không chỉ là một chuỗi có thời hạn. Nếu có nghi ngờ bị lộ, kiểm kê cả token mới ngoài kế hoạch và dùng cơ chế vô hiệu hóa/thu hồi phù hợp.

Bài không dùng việc tự phát hành thêm token làm một quyền cần cho job sync; phần này giúp tránh kết luận sai về ranh giới của capability.

## 7. Thực hành account giới hạn và hai thế hệ token

### 7.1. Chuẩn bị lab

Cần có:

| Thành phần | Ví dụ |
| --- | --- |
| Account automation | `svc-ci-sync-lab` |
| Project | `gitops-lab` |
| Application được phép | `automation-demo` |
| Application ngoài phạm vi thử | `other-demo` |
| Namespace workload | `automation-token-lab` |
| Context quản trị Argo CD | `bootstrap-admin` |
| Server client CI | `argocd.lab.example.com` |

Quản trị viên chuẩn bị project/source/destination và hai Application ConfigMap lab có nội dung kiểm soát được. Không có hook, auto-sync hoặc dữ liệu thật.

RBAC mặc định của lab phải được hiểu rõ và không tự cấp quyền sync ngoài phạm vi. Nếu default role cho quyền đọc rộng, hãy ghi nhận điều đó khi diễn giải ca kiểm tra đọc ngoài phạm vi; không thay RBAC toàn hệ thống dùng chung chỉ để ép kết quả lab.

### 7.2. Tạo account, policy và kiểm tra live

Hợp nhất cấu hình account `apiKey` và hai policy get/sync đúng Application ở phần 2/3. Đọc lại account qua API bằng danh tính quản trị.

Kiểm tra nguồn khai báo không bị controller khác hoàn nguyên. Account không cần `login` hoặc một password CI để dùng API token.

Tài khoản admin chỉ phục vụ bước thiết lập và phát hành credential lab. Pipeline sử dụng token account riêng.

### 7.3. Cấp V1 và đưa vào client cô lập

Cấp V1 bằng lệnh capture ở phần 4, giữ ID và token trong kênh quản lý bí mật phù hợp. Trong phiên client lab riêng, nạp V1 thành `ARGOCD_AUTH_TOKEN` mà không echo giá trị.

Dùng server và config client mới như phần 5. Kiểm tra:

~~~powershell
argocd account get --account svc-ci-sync-lab @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'Token chưa xác thực được đúng account' }

argocd account can-i get applications gitops-lab/automation-demo @clientArgs
argocd account can-i sync applications gitops-lab/automation-demo @clientArgs
argocd account can-i sync applications gitops-lab/other-demo @clientArgs
argocd account can-i delete applications gitops-lab/automation-demo @clientArgs
argocd account can-i update projects gitops-lab @clientArgs
~~~

Đọc kết quả yes/no theo từng câu hỏi. Không coi exit code của một lệnh `can-i` đơn lẻ là toàn bộ ma trận quyền.

Mong đợi theo thiết kế lab:

| Thao tác | Kết quả |
| --- | --- |
| Get automation-demo | Cho phép |
| Sync automation-demo | Cho phép |
| Sync other-demo | Từ chối |
| Delete automation-demo | Từ chối |
| Update AppProject | Từ chối |

Đây là kiểm tra RBAC API. AppProject vẫn cần cho phép nguồn/đích/resource của Application mới sync được.

### 7.4. Thực hiện một cập nhật ConfigMap bằng token V1

Manifest do Application `automation-demo` quản lý, ví dụ:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: automation-token-marker
  namespace: automation-token-lab
data:
  generation: v1-check
~~~

Quản trị viên hoặc tác nhân được phép cập nhật Git/revision theo mô hình lab. Client dùng V1 chỉ gọi get/sync đúng Application:

~~~powershell
argocd app get automation-demo @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'V1 không đọc được Application được phép' }

argocd app sync automation-demo --prune=false --dry-run=false @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'V1 không sync được Application được phép' }
~~~

Đọc ConfigMap đích bằng kênh kiểm chứng đã chuẩn bị, xác nhận `generation: v1-check` và revision/operation tương ứng.

Không thử sync hoặc delete resource thật ngoài phạm vi chỉ để chứng minh bị từ chối. Các ca `can-i` và thao tác lab kiểm soát được đã đủ cho mục tiêu bài.

### 7.5. Cấp V2, chuyển consumer và revoke V1

Ở phiên quản trị riêng, phát hành V2 với ID khác:

~~~powershell
$tokenIdV2 = 'lab-sync-' + [Guid]::NewGuid().ToString('N')
$tokenOutputV2 = argocd account generate-token --account svc-ci-sync-lab --expires-in 1h --id $tokenIdV2 --argocd-context bootstrap-admin
$tokenV2ExitCode = $LASTEXITCODE
if ($tokenV2ExitCode -ne 0) { throw 'Không cấp được V2' }

$tokenV2 = ($tokenOutputV2 -join '').Trim()
if ([string]::IsNullOrEmpty($tokenV2)) { throw 'V2 rỗng' }
~~~

Nạp V2 vào secret store/client mới, xác nhận đọc được account và Application được phép. Sau khi consumer đã chuyển, thu hồi ID V1 bằng phiên quản trị.

Không để `ARGOCD_AUTH_TOKEN` của phiên CI vô tình ghi đè danh tính dự định dùng trong phiên quản trị. Dùng phiên tách biệt với credential đã được kiểm chứng.

### 7.6. Chứng minh thu hồi có hiệu lực

Từ client cô lập chỉ sử dụng V1, thử một yêu cầu đọc account trước đó đã thành công:

~~~powershell
argocd account get --account svc-ci-sync-lab @clientArgs
$oldTokenReadExitCode = $LASTEXITCODE
if ($oldTokenReadExitCode -eq 0) {
    throw 'Client V1 vẫn đọc được account; kiểm tra token thực sự được dùng và trạng thái thu hồi'
}
~~~

Đọc lỗi để xác định authentication/token bị từ chối, thay vì lỗi DNS/TLS. Không in token ra để chứng minh “đúng giá trị”; dùng cách nạp secret và client config cô lập đã xác định.

Từ client chỉ sử dụng V2, yêu cầu đọc account phải thành công. Sau đó thay ConfigMap lab trong Git thành `generation: v2-check` và sync đúng revision bằng V2 để chứng minh consumer mới hoạt động.

Bằng chứng cần lưu:

- ID V1 đã không còn trong metadata active theo thao tác quản trị.
- Yêu cầu mới bằng V1 bị từ chối vì token/authentication.
- V2 xác thực đúng account và thực hiện đúng tác vụ.
- Policy ngoài phạm vi vẫn bị chặn.
- Secret consumer đã chuyển, không còn job dùng V1 theo inventory.
- Không có bearer token trong log/báo cáo.

### 7.7. Dọn credential lab

Thu hồi các token còn lại đã phát hành cho lab. Nếu account không còn nhu cầu, vô hiệu hóa/xóa account và dọn RBAC/metadata theo nguồn quản lý.

Không để một token không hết hạn tồn tại như “để lần sau thử tiếp”. Không xóa toàn bộ `argocd-secret` để dọn một account: Secret đó còn chứa cấu hình nhạy cảm khác của hệ thống.

Dọn ConfigMap/Application/namespace lab theo vòng đời resource đã xác định; việc thu hồi token không tự xóa workload.

## 8. Quản lý local account có login

Automation account trong bài chỉ cần `apiKey`. Nếu có account local cho người vận hành:

1. Cấp `login` khi có nhu cầu.
2. Đặt/đổi mật khẩu bằng quy trình account quản trị.
3. Cấp RBAC theo trách nhiệm.
4. Ghi người sở hữu, mục đích và thời điểm rà soát.
5. Xem tác động đổi mật khẩu đến token/session đang tồn tại.
6. Dùng SSO khi cần nhóm, quản trị danh tính và quy trình người dùng phù hợp.

Khi admin đặt mật khẩu cho account khác, “current password” trong quy trình là mật khẩu của danh tính quản trị đang thực hiện theo cơ chế CLI/API, không phải một mật khẩu cũ chưa từng được tạo của account mới.

Không chèn mật khẩu thật vào ví dụ lệnh được lưu trong lịch sử hoặc tài liệu. Ưu tiên luồng nhập/quản lý bí mật của môi trường và kiểm tra help theo phiên bản.

Chỉ vô hiệu hóa built-in admin sau khi đường quản trị thay thế đã được kiểm chứng và có phương án phục hồi phù hợp. Tạo thêm một account sync hẹp không tự thay thế mọi nhu cầu quản trị instance.

## 9. Chọn cơ chế automation phù hợp

| Cơ chế | Khi cần xem xét |
| --- | --- |
| Local account API token | Danh tính máy với RBAC rõ, có quy trình cấp/rotation/revoke |
| AppProject role token | Tác vụ gắn một project và policy role của project |
| OIDC/workload identity theo khả năng môi trường | CI có danh tính ngắn hạn và tích hợp được với phiên bản/hệ thống |
| Kubernetes direct/core mode | Một đường xác thực và quyền khác; cần quản trị Kubernetes riêng |

Bài tập trung local account, không giả định mọi pipeline bắt buộc dùng token tĩnh. Các cơ chế khác có cách cấu hình, phiên bản hỗ trợ và mô hình thu hồi riêng.

Nếu chọn project role token, dùng lệnh quản lý project role token tương ứng; không dùng `account delete-token` rồi kỳ vọng thu hồi mọi loại token.

## 10. Chẩn đoán theo lớp

| Hiện tượng | Kiểm tra đầu tiên |
| --- | --- |
| Generate token thất bại | Account đúng chưa, có apiKey không, caller có quyền quản lý account tương ứng không |
| Tạo token nhầm account | Có bỏ --account và dùng identity hiện tại không |
| Token đọc được nhưng sync bị permission denied | RBAC object/action, policy mặc định và project của Application |
| Sync được Application ngoài phạm vi | Tổng quyền account, default role, policy ghép và mapping SSO |
| Token hết hạn | Expiry và đồng hồ hệ thống; quy trình cấp/rotation, không mở quyền để chữa |
| Token chưa hết hạn nhưng bị từ chối | Revoke ID, account enabled/capability, password modification time, đúng instance/issuer |
| Revoke rồi job vẫn chạy | Job dùng credential nào, có fallback admin/core không, operation đã được nhận trước revoke không |
| Tắt account rồi bật lại, token cũ dùng được | Token metadata chưa bị thu hồi và token còn điều kiện hợp lệ |
| Account không xuất hiện trong list | Quyền get account của caller hoặc cấu hình chưa được quan sát |
| Pipeline lỗi sau rotation | Consumer/secret version, token ID/hạn dùng, server/context và thời điểm chuyển |
| Lỗi TLS/transport | Trust, endpoint, proxy/gRPC-Web; phân biệt với authentication/RBAC |

Không chữa lỗi RBAC bằng cách bật `admin` hoặc thêm quyền wildcard trước khi xác định object/action nào thiếu. Không chữa lỗi TLS bằng việc phát hành thêm token; chúng thuộc hai lớp khác nhau.

## 11. Ứng phó khi nghi ngờ token bị lộ

Một trình tự cần được điều chỉnh theo sự cố thực tế:

1. Xác định account, token ID nếu biết và mọi consumer.
2. Vô hiệu hóa account hoặc thu hồi các token liên quan theo phạm vi cần kiểm soát.
3. Kiểm kê token ngoài kế hoạch; không chỉ xem ID đã biết.
4. Xem audit/log cho các yêu cầu và operation đã được tiếp nhận.
5. Kiểm tra thay đổi RBAC, Application, source/destination và các resource mà account có thể tác động.
6. Cấp credential mới với ID mới qua kênh bí mật đã được xử lý.
7. Kiểm chứng credential cũ bị từ chối, consumer mới hoạt động đúng.
8. Xử lý nguyên nhân lộ trong log, artifact, source hoặc runner.

Revoke không hoàn nguyên thay đổi đã được thực hiện. Cần đánh giá resource và operation còn lại riêng, trong phạm vi quyền mà credential từng có.

## 12. Tự kiểm tra và tiêu chí hoàn thành

**apiKey có cho phép sync mọi Application không?**

Không. Capability và RBAC khác nhau; AppProject còn kiểm tra nguồn/đích/resource.

**Đặt token ID là read-only có làm token chỉ đọc không?**

Không. ID là metadata quản trị. Quyền đến từ account và policy hiệu lực.

**Bỏ expires-in thì token có tự hết hạn sớm không?**

Theo CLI được đối chiếu, mặc định là không hết hạn. Cần đặt thời hạn và quản lý rotation rõ ràng.

**Xóa token ở secret store CI đã đủ thu hồi tại Argo CD chưa?**

Chưa. Cần thu hồi theo ID tại Argo CD và kiểm chứng yêu cầu mới bằng token cũ bị từ chối.

**Tắt account rồi bật lại có chắc token cũ đã mất hiệu lực vĩnh viễn không?**

Không. Phải xem metadata token, hạn dùng và các điều kiện xác minh. Disable không tự là thao tác xóa token.

**Job tiếp tục sync sau revoke có chứng minh token cũ còn dùng được không?**

Không. Operation có thể đã được server chấp nhận trước đó, hoặc job đang dùng credential khác. Kiểm chứng bằng yêu cầu mới từ client chỉ nạp token cần thử.

**Không cấp accounts/update có bảo đảm account không tự quản token không?**

Không nên giả định như vậy. Account local có đường kiểm tra quyền đối với chính nó trong API được đối chiếu; cần hiểu capability và hành vi phiên bản.

Bạn hoàn thành bài khi có thể cung cấp bằng chứng không chứa secret:

- Account automation có mục đích, người sở hữu và capability phù hợp.
- RBAC get/sync đúng Application và các ca ngoài phạm vi được kiểm tra.
- Policy mặc định và các quyền hợp nhất đã được xem xét.
- Token có ID duy nhất, thời hạn và vị trí secret reference.
- Runner thực sự dùng token dự định, tách biệt với credential quản trị.
- Một lần cập nhật lab được thực hiện đúng revision bằng token.
- Rotation V1 → V2 có kết quả canary và thu hồi V1 được kiểm chứng.
- Metadata/token ngoài kế hoạch được quản lý; account/token lab được dọn khi kết thúc.

Danh tính automation có giá trị vận hành khi quyền và vòng đời credential đều rõ. Token giúp gọi API Argo CD; nguồn Git được quản lý, AppProject và kiểm chứng thao tác thực tế tiếp tục quyết định ứng dụng được phân phối như thế nào.
