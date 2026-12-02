# Phân biệt xác thực người dùng và phân quyền thao tác

Trong Argo CD, đăng nhập thành công trả lời câu hỏi **“đây là ai?”**, còn phân quyền trả lời câu hỏi **“chủ thể này được làm gì, trên tài nguyên nào?”**. Hai bước liên quan nhưng không thay thế nhau. Một người có phiên đăng nhập hợp lệ vẫn có thể không được xem Application hoặc không được sync; một rule RBAC đúng cũng không làm một token hết hạn trở thành hợp lệ.

Bài này xây dựng mô hình xác thực và phân quyền của Argo CD, phân biệt quyền người dùng với quyền của controller ở cluster đích, rồi kiểm chứng bằng một policy cục bộ. Phần thực hành không yêu cầu tạo tài khoản, phát hành token hoặc thay cấu hình RBAC của một bản cài đang dùng chung.

## 1. Hai câu hỏi khác nhau

| Khía cạnh | Xác thực — authentication | Phân quyền — authorization |
|---|---|---|
| Câu hỏi | Chủ thể gửi yêu cầu là ai? | Chủ thể đó được thực hiện hành động nào? |
| Đầu vào thường gặp | Thông tin đăng nhập, phiên, token, thông tin từ IdP | Subject, groups, role, action, resource và object |
| Kết quả | Danh tính đã được chấp nhận hoặc yêu cầu không được xác thực | Cho phép hoặc từ chối một thao tác cụ thể |
| Ví dụ thành công | Argo CD nhận diện người dùng là `alice` | `alice` được `get` Application `team-lab/demo` |
| Ví dụ thất bại | Token hết hạn hoặc luồng SSO không hoàn tất | `alice` không được `sync` Application đó |
| Cách sửa tương ứng | Sửa luồng đăng nhập, token, cấu hình xác thực | Sửa mapping/policy đúng phạm vi nếu có nhu cầu hợp lệ |

Một ví dụ đời thường: thẻ nhân viên giúp hệ thống nhận diện bạn; quyền vào từng phòng quyết định bạn được mở cửa nào. Biết danh tính không đồng nghĩa được mở mọi cửa. Trong Argo CD, “xem được giao diện” cũng không đồng nghĩa “được triển khai mọi ứng dụng”.

Một yêu cầu sync có thể đi qua nhiều bước:

```mermaid
flowchart LR
    C[UI hoặc CLI gửi yêu cầu] --> N[Xác thực phiên hoặc token]
    N --> I[Danh tính và claims được chấp nhận]
    I --> R[Đánh giá quyền action/resource/object]
    R --> P[Kiểm tra AppProject và điều kiện triển khai]
    P --> K[Controller thao tác Kubernetes bằng credentials phù hợp]
```

Không phải mọi lỗi ở cuối chuỗi đều là lỗi đăng nhập. Cần tìm đúng bước đã từ chối yêu cầu.

## 2. Argo CD nhận diện người dùng như thế nào?

### Tài khoản local

Argo CD hỗ trợ local accounts. Tài khoản có thể có capability `login` để đăng nhập hoặc `apiKey` để tạo authentication token cho truy cập API. Đây là khả năng xác thực/truy cập của tài khoản, không phải quyền quản trị Application.

Ví dụ cấu hình minh họa:

```yaml
# Các field liên quan trong argocd-cm, không phải manifest thay thế toàn bộ
accounts.alice: login
accounts.training-bot: apiKey
```

Tạo một local account vẫn cần policy RBAC phù hợp; nếu không có mapping riêng, quyền có thể rơi về `policy.default` của bản cài. Không hiểu `apiKey` là “tài khoản được phép gọi mọi API” hoặc `login` là “được sync”. [Argo CD: Local users/accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#local-usersaccounts).

### SSO và nhà cung cấp danh tính

Argo CD có thể tích hợp nhà cung cấp danh tính qua SSO, sử dụng cấu hình OIDC trực tiếp hoặc Dex trong các mô hình phù hợp. Người dùng đăng nhập qua hệ thống danh tính; Argo CD nhận thông tin định danh để thiết lập/nghiệm thu phiên theo cấu hình.

Các claims có thể gồm subject định danh người dùng, groups hoặc những thuộc tính được cấu hình. Argo CD cần mapping từ các giá trị đó sang policy phù hợp. Đăng nhập qua IdP thành công nhưng thiếu group claim cần thiết là một lý do người dùng nhận diện đúng mà vẫn chưa có quyền mong muốn. [Argo CD: User Management và SSO](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

OpenID Connect là lớp định danh trên OAuth 2.0. Việc kiểm tra token trong luồng OIDC liên quan đến issuer, audience, chữ ký và thời hạn theo chuẩn/cấu hình; không phải mọi chuỗi JWT đều được chấp nhận chỉ vì đọc được payload. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

### Chủ thể tự động hóa

Pipeline hoặc công cụ tự động cũng là một chủ thể cần xác thực và phân quyền. Nó có thể dùng một tài khoản/token được chuẩn bị cho mục đích đó, hoặc cơ chế role/token phù hợp với thiết kế của tổ chức.

Không dùng tài khoản cá nhân có quyền rộng làm mô hình mặc định cho mọi pipeline. Quyền nên gắn với công việc cụ thể: ví dụ đọc và sync một Application, thay vì sửa project, đăng ký cluster hoặc xóa mọi Application. Cách tạo/phát hành token là một công việc riêng; bài này chỉ cần hiểu token đại diện cho ai và policy nào được dùng để đánh giá yêu cầu.

## 3. Token hoặc phiên hợp lệ chưa nói hết về quyền

Một token giúp server xác định chủ thể và thông tin liên quan trong luồng được hỗ trợ. Nó không phải một cam kết rằng chủ thể được làm mọi hành động trong suốt thời gian token còn hạn.

Cần phân biệt:

- **Tính hợp lệ của token/phiên:** token có được chấp nhận theo cơ chế xác thực hiện tại không?
- **Claims được thấy:** subject hoặc group nào thực sự có trong ngữ cảnh yêu cầu?
- **Policy đang có hiệu lực:** những claims đó đang được cấp quyền gì trên tài nguyên cụ thể?

Ví dụ:

```text
Phiên nhận diện: alice
Groups nhận được: engineering-readers
Policy: group này chỉ được get Application trong team-lab
Yêu cầu: sync team-lab/demo
Kết quả: nhận diện alice thành công, thao tác sync bị từ chối
```

Nếu đội vận hành cập nhật RBAC để nhóm đó được sync một Application, quyền có thể thay đổi mà không cần tạo ra một danh tính mới. Ngược lại, nếu IdP vừa thêm người dùng vào nhóm nhưng claims trong phiên hiện tại chưa phản ánh thay đổi, có thể cần làm mới luồng đăng nhập theo thiết kế của hệ thống. Không gộp thay đổi policy và thay đổi claims thành cùng một thao tác.

### UI và CLI có thể dùng phiên khác nhau

Một người đăng nhập UI bằng SSO nhưng CLI lại dùng một context hoặc token tài khoản khác sẽ nhận kết quả khác nhau. Cần kiểm tra:

```text
Server Argo CD đang gọi:
Argo CD CLI context:
Subject mà server thấy:
Groups/scopes liên quan:
Nguồn credentials của yêu cầu hiện tại:
```

Không dùng Kubernetes context làm bằng chứng cho danh tính đăng nhập Argo CD. Khi CLI gọi Argo CD API server, context Argo CD và session/token của nó mới là phần cần xem. Chế độ CLI `--core` sử dụng đường truy cập Kubernetes khác; không dùng nó để chứng minh luồng đăng nhập API server đang hoạt động.

Token là credentials. Khi điều tra, không đưa token nguyên vẹn, cookie hoặc mật khẩu vào báo cáo, ảnh chụp hay website giải mã công khai. Đọc claims bằng công cụ phù hợp trong môi trường được kiểm soát; việc decode payload không tự kiểm chứng chữ ký hoặc tính hợp lệ của token.

## 4. RBAC đánh giá chủ thể, hành động và phạm vi

Trong Argo CD, policy có thể được cấu hình qua RBAC ConfigMap toàn hệ thống và roles trong AppProject. RBAC sử dụng mapping chủ thể vào role và các rule cho phép/từ chối thao tác. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Cấu trúc cơ bản:

```text
p, <subject hoặc role>, <resource>, <action>, <object>, <allow hoặc deny>
g, <user hoặc group>, <role>
```

Ví dụ:

```csv
p, role:team-reader, applications, get, team-lab/*, allow
p, role:demo-deployer, applications, get, team-lab/demo, allow
p, role:demo-deployer, applications, sync, team-lab/demo, allow
g, alice, role:team-reader
g, bob, role:demo-deployer
```

Diễn giải:

- `alice` có quyền đọc Applications trong project `team-lab` theo pattern của ví dụ.
- `bob` có quyền đọc và sync riêng `team-lab/demo`.
- Chưa có rule nào cho họ xóa Application hoặc sửa AppProject.

Với Application ở namespace quản lý mặc định, object quyền thường có dạng `<project>/<application>`. Khi bật Applications in any namespace, định danh object policy có thêm thành phần namespace của Application; phải dùng đúng mô hình của bản cài. Không suy rằng Kubernetes namespace `team-lab` tự là tên project của Argo CD.

### Các hành động không tự tương đương

| Quyền muốn cấp | Ý nghĩa cần xem xét |
|---|---|
| `applications, get` | Xem Application trong phạm vi |
| `applications, sync` | Yêu cầu đồng bộ Application |
| `applications, update` | Sửa đối tượng/cấu hình Application theo chính sách của phiên bản |
| `applications, delete` | Xóa Application theo phạm vi được cấp |
| `logs, get` | Đọc logs qua Argo CD khi được hỗ trợ/cấp quyền |
| `exec, create` | Mở thao tác exec qua Argo CD trong cấu hình phù hợp |

Được sync không tự có quyền sửa mọi project; được xem Application không tự có quyền exec vào Pod. Quyền thao tác tài nguyên con, resource actions hoặc rollback có các chi tiết phụ thuộc phiên bản và cấu hình; không suy từ một action ngắn rằng mọi thao tác liên quan đều được cấp.

Giới hạn theo action cần đi cùng giới hạn object. Một role chỉ có action `sync` nhưng object `*` vẫn có phạm vi rộng hơn role chỉ sync một Application.

## 5. Mapping group và quyền mặc định

### Có group ở IdP chưa chắc Argo CD đang sử dụng nó

Với SSO, cần kiểm tra giá trị claim được nhận và cấu hình scope dùng cho RBAC. Tài liệu Argo CD mô tả `scopes` điều khiển những claims/scopes được xét ngoài `sub`; nếu không khai báo thì mặc định liên quan đến `groups`. [Argo CD: Using SSO Users/Groups](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#using-sso-usersgroups).

Ví dụ logic:

```text
IdP có nhóm: platform-deployers
Phiên nhận được claim: groups = [platform-deployers]
RBAC mapping: platform-deployers -> role:demo-deployer
Policy role: sync team-lab/demo
```

Cần đủ các liên kết này. Tên nhóm hiển thị trên màn hình IdP, một group ID và giá trị claim có thể không giống nhau. Mapping phải khớp thông tin thật mà Argo CD dùng, không khớp một tên đã đoán.

Khi dùng cả local accounts và SSO, tránh mapping tên chủ thể mơ hồ có thể trùng với một group claim. Hãy đọc đúng khuyến nghị của bản cài và phân biệt chủ thể/nhóm rõ ràng; không xem một dòng `g` là cách tạo user hoặc tạo nhóm trong IdP.

### `policy.default` tạo quyền nền

Một người đã được xác thực có thể nhận quyền từ `policy.default` trước các mapping riêng. Do đó, “không có role riêng” không có nghĩa chắc chắn “không có quyền”. Nếu default role là một role đọc rộng, người mới đăng nhập có thể xem nhiều hơn dự kiến.

Tài liệu Argo CD lưu ý quyền được cấp từ default policy không thể đơn giản bị thu hẹp bằng một deny rule riêng cho người dùng. Cần thiết kế default role có quyền nền phù hợp, rồi cấp thêm quyền theo nhóm/role. [Argo CD: Default Policy for Authenticated Users](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Không áp dụng quy tắc “deny luôn thắng mọi thứ” mà bỏ qua bước default policy. Trong đánh giá các policy chủ thể thông thường, deny khớp có ưu tiên so với allow khớp, nhưng default policy được xét ở một tầng cần được hiểu riêng.

### Anonymous access là một cấu hình riêng

Nếu anonymous access được bật, người chưa đăng nhập có thể nhận quyền mặc định theo cấu hình. Vì thế, việc một trang hoặc một danh sách Application đọc được chưa tự chứng minh đã đăng nhập thành công. Kiểm tra trạng thái phiên và cấu hình anonymous thay vì suy từ việc UI mở được.

Tài khoản tích hợp `admin` có quyền rất rộng. Dùng nó làm bằng chứng “mọi người đã được cấp quyền đúng” sẽ che mất lỗi mapping của người dùng thông thường. Thử quyền tối thiểu cần một principal đại diện thực tế hoặc kiểm tra policy có phạm vi phù hợp.

## 6. Quyền người dùng Argo CD khác quyền controller tại cluster đích

Có ít nhất ba đường credentials khác nhau:

```mermaid
flowchart TD
    U[Người dùng hoặc pipeline] -->|Phiên/token Argo CD| S[Argo CD API server]
    S -->|RBAC cho thao tác| C[Application controller và quy trình sync]
    C -->|Credentials repository| G[Git hoặc nguồn manifest]
    C -->|Credentials/impersonation đã cấu hình| K[Kubernetes API của cluster đích]
```

Bảng phân biệt:

| Đường truy cập | Cần xác minh |
|---|---|
| Người dùng → Argo CD | Danh tính, phiên/token, Argo CD RBAC |
| Argo CD → Git/Helm/nguồn manifest | Credentials nguồn, quyền đọc và revision |
| Argo CD → Kubernetes API | Credentials/impersonation của sync, Kubernetes RBAC và admission |

Đăng nhập SSO thành công không cấp kubeconfig cluster-admin cho người dùng. Một người có thể được sync qua Argo CD dù không có quyền `kubectl` trực tiếp vào cluster. Ngược lại, người có kubeconfig riêng không tự có quyền Argo CD tương đương.

Sau khi yêu cầu sync được Argo CD cho phép, controller vẫn có thể gặp `Forbidden` từ Kubernetes vì thiếu quyền tạo ConfigMap hoặc patch Deployment. Cấp thêm role sync cho người dùng không sửa được lỗi credentials của controller đó. Kubernetes RBAC quyết định quyền API theo principal thực tế gửi yêu cầu. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Nếu bản cài dùng impersonation cho việc triển khai, phải kiểm tra principal hiệu lực của luồng đó. Không mặc định mọi bản cài đều dùng đúng một service account với cùng quyền trên tất cả cluster.

## 7. Còn các điều kiện ngoài quyền người dùng

Ngay cả khi đã được xác thực và có RBAC `sync`, Application còn chịu các điều kiện triển khai:

- Repository có nằm trong `sourceRepos` của AppProject không?
- Destination có được project cho phép không?
- Loại tài nguyên có được quản lý theo resource policy không?
- Sync window có đang chặn yêu cầu không?
- Manifest có render/validate được và cluster đích có truy cập được không?

Một lỗi `PermissionDenied` không luôn đồng nghĩa thiếu dòng RBAC cho người dùng. Chẳng hạn API sync hiện hành có thể từ chối do sync window. Cần đọc nội dung lỗi và trạng thái thay vì cấp `role:admin` để thử cho qua. [Argo CD: Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Mô hình thực tế:

```text
Danh tính được chấp nhận
    + người dùng có quyền yêu cầu thao tác
    + AppProject/điều kiện sync cho phép
    + nguồn manifest truy cập và render được
    + principal ở cluster đích có quyền API
    + Kubernetes chấp nhận nội dung
    -> mới có thể hoàn tất triển khai
```

Không dùng dấu “đăng nhập thành công” để bỏ qua các bước sau, cũng không dùng “triển khai thất bại” làm kết luận rằng xác thực hỏng.

## 8. Thực hành cục bộ: có policy không có nghĩa đã tạo identity

Phần này sử dụng `argocd admin settings rbac validate` và `can` với file cục bộ. Các subject `alice`, `bob`, `carol` chỉ là chuỗi mô phỏng cho evaluator. Không cần tạo ba tài khoản thật, không cần token của họ và không áp dụng file lên cluster.

Cần CLI Argo CD phù hợp phiên bản. Một số phiên bản vẫn khởi tạo Kubernetes client/config khi chạy nhóm lệnh admin settings dù policy được đọc từ file; nếu CLI yêu cầu kubeconfig hợp lệ, dùng cấu hình lab hiện có theo hướng dẫn phiên bản. Điều đó không biến kiểm tra file thành kiểm tra đăng nhập SSO hay một lệnh cấp quyền vào cluster.

### 8.1. File policy dùng cho lab

Lưu trong thư mục lab cục bộ, chẳng hạn `authz-lab-policy.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: authz-lab-policy
data:
  policy.default: role:lab-empty
  policy.matchMode: glob
  policy.csv: |
    p, role:lab-reader, applications, get, team-lab/*, allow
    p, role:lab-deployer, applications, get, team-lab/demo, allow
    p, role:lab-deployer, applications, sync, team-lab/demo, allow
    g, alice, role:lab-reader
    g, bob, role:lab-deployer
```

Đây là file đầu vào evaluator, không phải một cấu hình yêu cầu triển khai. `role:lab-empty` không được cấp rule nào trong file, để không có quyền nền che mất kết quả ví dụ. Cố ý không dùng default role đọc rộng.

Từ policy, dự đoán trước:

| Subject | Yêu cầu | Kỳ vọng |
|---|---|---|
| `alice` | get `team-lab/demo` | Cho phép |
| `alice` | sync `team-lab/demo` | Từ chối |
| `bob` | get `team-lab/demo` | Cho phép |
| `bob` | sync `team-lab/demo` | Cho phép |
| `bob` | delete `team-lab/demo` | Từ chối |
| `bob` | sync `other-team/demo` | Từ chối |
| `carol` | get `team-lab/demo` | Từ chối |

Đây là các quyết định phân quyền giả định khi subject đã được cung cấp cho evaluator. Chúng chưa chứng minh `alice`, `bob` hoặc `carol` có thể đăng nhập.

### 8.2. Validate cú pháp

```bash
argocd admin settings rbac validate --policy-file authz-lab-policy.yaml
```

Kỳ vọng policy hợp lệ về cú pháp. Validate thành công không chứng minh quyền đúng yêu cầu nghiệp vụ; một rule wildcard quá rộng vẫn có thể là cú pháp hợp lệ. [Argo CD CLI: rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

Luôn truyền `--policy-file` trong lab này. Không bỏ flag rồi vô tình đọc cấu hình của một cluster khác, và không apply file để “làm cho công cụ thấy policy”.

### 8.3. Kiểm tra các quyết định

```bash
argocd admin settings rbac can alice get applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can alice sync applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob sync applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob delete applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can bob sync applications other-team/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false

argocd admin settings rbac can carol get applications team-lab/demo \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false
```

Thứ tự tham số là subject, action, resource và object. Việc tắt bổ sung built-in policy trong ví dụ giúp tập policy kiểm tra rõ ràng; nó chỉ là tùy chọn của evaluator, không tắt built-in roles của một Argo CD đang chạy. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Đối chiếu kết quả `Yes`/`No` với bảng. Theo CLI hiện hành, trường hợp không được phép có thể trả exit code 1; đó là kết quả mong đợi của ca từ chối, không phải lý do để mở rộng quyền. Nếu chạy trong script có dừng khi exit code khác 0, phải xử lý riêng các ca dự kiến bị từ chối.

### 8.4. Thay quyền mà không thay danh tính

Trong file lab, thêm rule cho reader sync riêng demo:

```csv
p, role:lab-reader, applications, sync, team-lab/demo, allow
```

Validate và kiểm tra lại alice sync demo. Kết quả đổi sang cho phép theo policy, dù không có bước tạo tài khoản hay thay tên `alice`.

Sau đó kiểm tra alice sync một Application khác trong cùng project:

```bash
argocd admin settings rbac can alice sync applications team-lab/another-app \
  --policy-file authz-lab-policy.yaml --use-builtin-policy=false
```

Kỳ vọng vẫn từ chối vì rule mới chỉ cho `team-lab/demo`. Bài tập cho thấy quyền gắn với action và object, không chỉ gắn với tên người dùng.

Khôi phục file về baseline sau khi ghi kết quả để tránh nhầm lẫn giữa các lần thử.

### 8.5. Giới hạn của lab

Lab chứng minh cách một tập policy đánh giá các chuỗi subject/action/object. Nó không kiểm chứng:

- Người thật có thể đăng nhập hoặc nhận token hợp lệ.
- SSO đang cung cấp đúng groups/scopes.
- Policy cục bộ đang là policy được server áp dụng.
- AppProject hoặc sync window cho phép triển khai.
- Controller có quyền Kubernetes và workload triển khai thành công.

Những việc đó cần các bằng chứng khác. Không gọi một policy test `Yes` là bằng chứng triển khai thành công hoặc bằng chứng identity đã được xác thực.

## 9. Đối chiếu read-only với một phiên thật nếu đã có môi trường lab

Phần này chỉ đọc thông tin và quyết định quyền của tài khoản đang đăng nhập. Không cần tạo user, cấp role mới hoặc thử xóa/sync một ứng dụng thật để xem có được phép không.

```bash
ARGO_CONTEXT=training-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i get applications team-lab/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications team-lab/demo \
  --argocd-context "$ARGO_CONTEXT"
```

`get-user-info` giúp xem principal/claims mà luồng hiện tại nhận diện. `account can-i` hỏi quyết định quyền của tài khoản hiện tại. [Argo CD CLI: get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/), [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Ghi lại server/context, subject, nhóm liên quan đã được phép chia sẻ, action và object kiểm tra. Nếu sử dụng biến môi trường token, lưu ý credentials thực tế của CLI có thể khác phiên UI; không in giá trị token ra terminal chỉ để nhận diện tài khoản.

Nếu chưa có phiên lab, dừng ở phần policy cục bộ. Không cần dùng token quản trị của người khác hoặc xin mở rộng quyền chỉ để hoàn thành bài phân biệt hai khái niệm.

## 10. Chẩn đoán theo bằng chứng, không theo cảm giác “đã đăng nhập”

| Hiện tượng | Giả thuyết cần kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| Login/SSO không hoàn tất | Luồng xác thực, redirect, issuer/client hoặc session | Thông điệp lỗi, cấu hình liên quan, log đã che credentials |
| Token bị từ chối/hết hạn | Credentials không còn được chấp nhận | Phiên hiện tại, thời hạn/loại token và luồng xác thực đúng |
| Đăng nhập được nhưng không thấy Application | get permission, object scope, default role hoặc group mapping | get-user-info, can-i, policy hiệu lực |
| Xem được Application nhưng không sync được | Thiếu sync action hoặc điều kiện triển khai khác | can-i sync, lỗi cụ thể, project/window |
| CLI và UI khác quyền | Khác server, context, subject hoặc claims của phiên | So sánh thông tin phiên ở từng luồng |
| Người mới tự nhiên xem nhiều project | Default policy rộng, nhóm kế thừa hoặc anonymous access | policy.default, mappings, trạng thái xác thực |
| RBAC cho sync nhưng sync báo Kubernetes Forbidden | Principal cluster đích thiếu quyền API | Lỗi verb/resource/namespace, credentials/impersonation của controller |
| Đổi group ở IdP nhưng quyền chưa như mong đợi | Claims trong phiên hoặc cấu hình scope/mapping | Claims server thấy và luồng làm mới phiên phù hợp |

Mã HTTP 401 thường gợi ý credentials chưa được chấp nhận; HTTP 403 hoặc gRPC `PermissionDenied` thường gợi ý một quyết định từ chối. Nhưng proxy, luồng API và các lớp policy có thể làm biểu hiện khác nhau. Đọc thông điệp và xác định lớp từ chối, không chẩn đoán chỉ bằng một con số.

Không chữa lỗi xác thực bằng một rule `allow` rộng. Không chữa lỗi quyền một Application bằng cách đổi mọi người thành admin. Cách sửa phải tương ứng với principal, action, object và lớp kiểm soát thật sự đang có vấn đề.

## 11. Ba tình huống mẫu

### Tình huống A: SSO thành công, chỉ thiếu group mapping

Người dùng được nhận diện đúng, nhưng claims không có nhóm mà policy triển khai đang dùng. Việc cần làm là kiểm tra IdP claim, scopes và mapping đúng giá trị. Không cần sửa quyền Kubernetes của controller vì yêu cầu còn chưa đến bước triển khai.

Nếu quyết định nghiệp vụ là người đó chỉ được đọc, việc sync bị chặn là kết quả đúng. Một lỗi không nhất thiết tồn tại chỉ vì người dùng mong muốn hành động được phép.

### Tình huống B: CI token hợp lệ nhưng không được xóa Application

Pipeline có role đọc/sync riêng một Application. Yêu cầu delete bị từ chối dù token còn hợp lệ. Đây là phân quyền hoạt động đúng theo thiết kế; phát hành lại token với cùng identity/role không tự tạo quyền delete.

Nếu công việc thực sự cần xóa, xem xét bổ sung quyền đúng phạm vi và cách quản lý vòng đời, thay vì đổi sang token admin dùng chung.

### Tình huống C: Người dùng được sync nhưng controller không tạo được đối tượng

`account can-i sync` cho phép, Application nằm trong project đúng, nhưng operation báo service account/credentials triển khai không được create một loại tài nguyên. Cần kiểm tra quyền ở cluster đích và principal hiệu lực. Đây là một quyết định Kubernetes, không phải bằng chứng tài khoản người dùng chưa đăng nhập.

## 12. Tự kiểm tra hiểu biết

**1. Một token hợp lệ có bảo đảm người dùng được sync mọi Application không?**

Không. Cần policy cho action/object cụ thể và các điều kiện triển khai khác.

**2. Dòng `g, alice, role:reader` có tạo tài khoản alice không?**

Không. Nó là mapping trong policy. Identity phải được cung cấp qua luồng xác thực riêng khi dùng hệ thống thật.

**3. Một policy test cho bob sync trả Yes có chứng minh SSO nhóm của bob đúng không?**

Không. Evaluator đã được cung cấp subject; việc xác thực và claims thật là bài kiểm tra khác.

**4. Có kubeconfig cluster-admin có đồng nghĩa được quản trị Argo CD không?**

Không tự động. Đó là credentials/luồng quyền khác, dù một số quyền Kubernetes có thể cho phép thay đổi chính cấu hình Argo CD nếu được cấp rộng; phải đánh giá phạm vi thực tế.

**5. Vì sao không dùng admin để xác minh role đọc của một nhóm?**

Vì principal admin có quyền rộng có thể làm mọi ca thử đều đi qua, che mất lỗi mapping hoặc thiếu policy của nhóm cần kiểm tra.

**6. Người đã đăng nhập nhưng thiếu mapping riêng có chắc không có quyền không?**

Không. Còn default policy, nhóm, role kế thừa hoặc cấu hình khác phải được xét.

Khi đánh giá một yêu cầu, hãy tách rõ danh tính được chấp nhận, quyền trên thao tác và điều kiện triển khai thực tế. Cách phân tích này giúp cấp đúng quyền cần thiết và tìm đúng nguyên nhân khi đăng nhập hoặc đồng bộ không đạt kết quả mong muốn.