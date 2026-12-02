# Quản lý kubeconfig, thông tin xác thực quản trị và việc thu hồi truy cập

> **Chương: Danh tính và xác thực.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**. Chủ đề là quản lý `kubeconfig`, credential có quyền quản trị và vòng đời cấp/thu hồi truy cập. **Xóa file kubeconfig trên máy ≠ vô hiệu hóa credential trên server ≠ thu hồi mọi quyền Kubernetes của danh tính.**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các phần `clusters`, `users`, `contexts` và `current-context` trong kubeconfig, cũng như rủi ro thao tác nhầm cluster/namespace.
2. Phân biệt **kubeconfig là cấu hình phía client** với **danh tính server xác thực** và **quyền được authorizer/RBAC cấp**.
3. Đọc một kubeconfig có `exec` credential plugin, OIDC token hoặc client certificate mà không vô tình công khai token/private key.
4. Áp dụng nguyên tắc **credential ngắn hạn, SSO/MFA, least privilege, tách danh tính người và automation**, quản lý quyền quản trị/break-glass có kiểm soát.
5. Hiểu hành vi của `KUBECONFIG` nhiều tệp, cờ `--kubeconfig` và `--context`, các lưu ý khi sử dụng `kubectl config view`, `use-context`, `delete-context`.
6. Nêu chính xác việc cần làm khi **offboarding người dùng**, thay đổi quyền theo vai trò hoặc **credential/kubeconfig bị lộ**.
7. Phân biệt **gỡ RoleBinding**, **vô hiệu hóa tài khoản IdP**, **revoke session/token**, **xử lý client certificate** và **đổi khóa/CA**; giải thích các trường hợp không thu hồi ngay lập tức.
8. Sử dụng các lệnh chỉ đọc như `kubectl auth whoami`, `kubectl auth can-i`, `kubectl config get-contexts`, `kubectl get rolebindings/clusterrolebindings` đúng phạm vi quyền.
9. Thực hành lab tạo và tháo một RoleBinding trong namespace riêng để chứng minh **RBAC revocation không đồng nghĩa credential revocation**, mà không phải xuất/hiển thị credential.
10. Xây dựng runbook xử lý `401`, `403`, lỗi TLS/exec plugin, context sai và truy cập còn tồn tại sau khi đã “xóa kubeconfig”.

## 1. Tách bốn lớp: cấu hình, credential, danh tính và quyền

Một yêu cầu từ `kubectl get pods -n payments` đi qua nhiều lớp:

1. **Cấu hình client:** kubeconfig xác định API server nào, CA nào, credential nguồn nào, namespace/context nào.
2. **Credential:** token, client certificate/private key hoặc credential do exec plugin lấy được, chứng minh requester đối với authenticator.
3. **Authentication:** API server xác thực credential, suy ra **username**, **groups** và các thuộc tính UserInfo tùy cấu hình.
4. **Authorization/Admission:** RBAC và các authorizer quyết định hành động có được phép không; admission có thể tiếp tục từ chối một yêu cầu ghi, dù authn/authz đã pass.

```mermaid
flowchart TD
    K["kubeconfig tại máy người dùng<br/>cluster + context + auth method"] --> C["kubectl / client library"]
    IDP["IdP/SSO, CA, token issuer<br/>nguồn cấp credentials"] --> C
    C -->|"HTTPS + credentials"| API["Kubernetes API server"]
    API --> AUTHN{"Authentication hợp lệ?"}
    AUTHN -->|"Không"| ERR401["401 hoặc lỗi authn tương ứng"]
    AUTHN -->|"Có"| INFO["UserInfo: username/groups"]
    INFO --> RBAC{"Authorization cho verb/resource/namespace?"}
    RBAC -->|"Không"| ERR403["403 Forbidden"]
    RBAC -->|"Có"| ADM["Admission nếu áp dụng"]
    ADM --> APIRES["API resource / controller"]
    RB["RoleBindings và ClusterRoleBindings"] -.-> RBAC
```

**Ba khái niệm không được đánh đồng:**

- **Kubeconfig** là tệp cấu hình **phía máy khách**; không phải một tài khoản Kubernetes server và không cấp quyền tự thân.
- **Credential** là vật chứng của danh tính (token, private key, cert, hoặc phiên đăng nhập lấy token). Nếu credential còn hợp lệ và bị sao chép, một bản kubeconfig khác vẫn có thể dùng nó dù bạn đã xóa tệp gốc.
- **Authorization** là quyền hành động mà API server đang cho phép. Một credential còn hợp lệ nhưng không có RoleBinding phù hợp vẫn có thể nhận `403 Forbidden`.

**Ví dụ:** người quản trị xóa `~/.kube/config` sau khi nghỉ việc. Nếu trước đó token/cert từng được copy sang laptop khác hoặc CI secret, bản copy có thể vẫn hoạt động. Việc xóa file **không gửi một request thu hồi nào lên IdP hoặc Kubernetes API**.

### 1.1 Năm câu hỏi kiểm tra trước mọi hành động quản trị

| Câu hỏi | Tín hiệu/lệnh | Mục đích |
|---|---|---|
| Tôi đang kết nối tới cluster nào? | `kubectl config current-context` và `kubectl config view --minify`. | Tránh apply/delete ở cluster sai. |
| API server nào được chọn? | Đọc tên cluster, server URL/CA trong kubeconfig đã **redact**. | Xác định đích TLS, tránh fake endpoint. |
| Request được xác thực thành ai? | `kubectl auth whoami` khi phiên bản hỗ trợ, hoặc audit/IdP mapping theo quyền. | Không nhầm tên alias của kubeconfig với username. |
| Tôi có quyền thao tác cụ thể không? | `kubectl auth can-i <verb> <resource> -n <namespace>`. | Kiểm tra authorization đúng scope. |
| Quyền đó có còn phù hợp không? | Danh sách RoleBinding/ClusterRoleBinding và owner/approval. | Giảm quyền thừa, kiểm tra access review. |

Không dựa vào màu prompt, tên tab terminal hay nickname cluster như `prod` khi các máy có thể định nghĩa context khác nhau.

## 2. Cấu trúc kubeconfig và điều gì là bí mật

Một kubeconfig có dạng cấu trúc:

```yaml
apiVersion: v1
kind: Config
preferences: {}
clusters:
  - name: training-cluster
    cluster:
      server: https://api.training.example.test:6443
      certificate-authority: /path/to/trusted-ca.pem
users:
  - name: staff-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: staff-training
    context:
      cluster: training-cluster
      user: staff-sso
      namespace: training
current-context: staff-training
```

Đây là **manifest minh họa**, không phải kubeconfig chạy ngay: endpoint `example.test`, CA path và helper đều là placeholder. Không cài/chạy `approved-sso-helper` nếu chưa được nền tảng phê duyệt.

| Phần | Vai trò | Nhầm lẫn thường gặp |
|---|---|---|
| `clusters[].name` | Alias tên cluster trong máy client. | Không nhất thiết trùng tên cluster do nhà cung cấp đặt. |
| `clusters[].cluster.server` | URL Kubernetes API server. | Không phải URL ứng dụng Service/Ingress. |
| `certificate-authority` / `certificate-authority-data` | Trust anchor để client xác minh **TLS server**. | Không phải credential chứng minh người dùng; nhưng có thể chứa thông tin hạ tầng cần bảo vệ. |
| `users[].name` | Alias nguồn credential trong kubeconfig. | Không nhất thiết là username API server sẽ thấy. |
| `users[].user.exec` | Lệnh lấy credential tại thời điểm client gọi API. | Có thể **chạy chương trình trên máy người dùng**, cần trust. |
| `users[].user.token` | Bearer token dạng giá trị tĩnh. | Rất nhạy cảm, có thể bị copy/reuse. |
| `client-certificate(-data)` + `client-key(-data)` | Chứng chỉ **và private key** dùng client TLS auth. | Private key rò là rò credential, không chỉ rò metadata. |
| `contexts[].context.cluster/user` | Ghép alias cluster và credential để thực hiện request. | Không phải RoleBinding hay RBAC grant. |
| `contexts[].context.namespace` | Namespace mặc định cho kubectl. | Không cấp quyền trong namespace đó. |
| `current-context` | Context được dùng mặc định. | Có thể đổi giữa hai lệnh nếu user/script đổi context. |

### 2.1 “User” trong kubeconfig không tạo đối tượng User trên cluster

Kubernetes không có core resource `User` để bạn tạo bằng cách khai báo một entry trong `users:`. Entry chỉ mô tả **cách client lấy credential**.

Ví dụ:

```text
kubeconfig users[].name = "staff-sso"

IdP token được API server xác thực thành:
username = "employee-1234@example.org"
groups   = ["team-observability", "system:authenticated"]
```

Tên và group ở ví dụ là giả định. Giá trị thực phụ thuộc OIDC/authenticator mapping của cluster. RoleBinding tham chiếu `kind: User`/`kind: Group` phải khớp **identity mà API server nhận**, không phải alias `staff-sso` ở kubeconfig.

### 2.2 Một context không phải giới hạn quyền

Context có `namespace: dev` chỉ làm `kubectl get pods` mặc định truy vấn namespace dev. Nếu cùng danh tính được cấp ClusterRoleBinding toàn cluster, người dùng vẫn có thể thao tác ở namespace khác bằng `-n production`.

Ngược lại, chọn `namespace: production` không giúp account thiếu quyền production trở thành admin. Kubeconfig context **giúp chọn nơi gửi request, không bảo vệ bằng RBAC**.

### 2.3 Các cơ chế credential thường được kubeconfig tham chiếu

```yaml
# Ví dụ cấu trúc rời rạc, KHÔNG gộp vào một user entry.
# A: Static token - tránh trong production nếu có thể.
user:
  token: REDACTED_TOKEN_DO_NOT_PASTE_REAL_VALUES

# B: Client cert + private key - credential nhạy cảm.
user:
  client-certificate: /protected/path/user.crt
  client-key: /protected/path/user.key

# C: Credential plugin lấy phiên SSO ngắn hạn.
user:
  exec:
    apiVersion: client.authentication.k8s.io/v1
    command: approved-sso-helper
    interactiveMode: IfAvailable
```

Ưu tiên plugin/SSO đáng tin, credential ngắn hạn và cơ chế revoke/rotate rõ ràng. Các môi trường managed Kubernetes có thể dùng cloud CLI hoặc plugin riêng. Không suy rằng mọi kubeconfig đều chứa token ở dạng text: có tệp chỉ chứa đường dẫn, alias hoặc lệnh exec.

### 2.4 Tệp kubeconfig là cấu hình **có thể kích hoạt chương trình**

`users[].user.exec.command` là một chương trình mà client có thể gọi để lấy credential. Một kubeconfig từ nguồn không đáng tin cậy có thể chỉ định một lệnh trên máy local, gây rủi ro **thực thi mã** khi người dùng sử dụng context.

Vì vậy:

1. Không mở kubeconfig đính kèm trong ticket/email từ nguồn không tin bằng `kubectl` một cách mù quáng.
2. Đọc nội dung dưới dạng **text an toàn**, kiểm tra `exec.command`, `args`, `env`, API endpoint và đường dẫn credential.
3. Chỉ chạy helper đã được tổ chức phê duyệt, cài từ nguồn đáng tin và theo phiên bản đã kiểm tra.
4. Không để file kubeconfig tham chiếu đến script có thể bị user khác sửa.
5. Tách config thử nghiệm khỏi config production thay vì import mọi context vào một file chính.

**Đừng đánh đồng file YAML không chứa token với file vô hại.** Credential helper, endpoint TLS giả, file path và plugin có thể tạo đường tấn công.

## 3. Cách kubectl chọn kubeconfig và context

Khi không chỉ rõ cờ, kubectl thường dùng cấu hình theo quy tắc client:

- `--kubeconfig <path>`: dùng **tệp được chỉ định** cho invocation đó.
- Biến môi trường `KUBECONFIG`: danh sách **nhiều tệp** theo path separator của hệ điều hành, được merge theo quy tắc kubeconfig.
- Nếu không có cờ/biến môi trường phù hợp: tệp mặc định `~/.kube/config` trên môi trường phổ biến.

**Phải cẩn thận với merge:** khi các tệp cùng định nghĩa alias cluster/user/context, quy tắc precedence có thể khiến một alias trỏ sang endpoint hoặc credential khác với kỳ vọng. Theo cơ chế merge kubeconfig của kubectl, **giá trị đầu tiên của key đã gặp thường được giữ**; các giá trị trùng tên từ file tiếp theo không được trộn từng trường như một object. Đừng tự giả định “tệp cuối ghi đè tất cả”.

### 3.1 Quy tắc thao tác an toàn

```bash
# Đọc current context của cấu hình đang active:
kubectl config current-context

# Xem danh sách context và context đang được đánh dấu:
kubectl config get-contexts

# Đọc cấu hình context đang chọn, bản không hiển thị dữ liệu nhạy cảm:
kubectl config view --minify

# Truy vấn chỉ đọc, chỉ rõ namespace:
kubectl get pods -n training
```

Cần xác định rõ tệp/cluster khi quản trị:

```bash
# Chỉ chạy khi <approved-kubeconfig> trỏ tới tệp đã được xác minh.
kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  get namespace training

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  auth can-i list pods -n training
```

`<approved-kubeconfig>` và `<approved-context>` là **placeholder**. Sự kết hợp explicit này tốt hơn phụ thuộc current-context đang bị người khác hoặc script thay đổi.

### 3.2 Ưu tiên cờ, môi trường và file mặc định

| Cấu hình invocation | Kubeconfig được dùng | Lưu ý |
|---|---|---|
| `kubectl ...`, không có biến `KUBECONFIG` | Tệp mặc định (thường `~/.kube/config`). | Có thể chứa nhiều context prod/dev. |
| `KUBECONFIG=fileA:fileB kubectl ...` trên hệ POSIX | Hợp các file theo quy tắc precedence. | Alias trùng gây bất ngờ; dấu ngăn cách khác trên Windows. |
| `kubectl --kubeconfig=fileA ...` | File A được chỉ định trực tiếp. | Không tự động merge mọi file môi trường. |
| `kubectl --context=cluster-x ...` | Chọn context cho lần gọi này. | Không tự đổi current-context lưu trong file. |
| `kubectl config use-context cluster-x` | Sửa **current-context của kubeconfig** theo cách kubectl ghi cấu hình. | Ảnh hưởng các lệnh chạy sau đó; không cấp/thu hồi quyền server. |

**Windows:** biến `KUBECONFIG` dùng dấu phân cách đường dẫn của Windows (thường `;`) thay vì `:` trên Unix. Đừng copy mù quáng ví dụ export của Bash sang PowerShell.

### 3.3 Context switching và những lệnh “chỉ sửa local”

```bash
# Thao tác GHI lên cấu hình local, KHÔNG sửa RBAC trên server.
kubectl config use-context <approved-context>

# Xóa một context ALIAS trong file cấu hình local (không revoke token):
kubectl config delete-context <obsolete-context>

# Xóa một user ENTRY local (không vô hiệu credential tại issuer):
kubectl config unset users.<obsolete-user-alias>
```

**Không chạy ví dụ delete khi chưa xác định chính xác file đang chỉnh, backup đã được bảo vệ và owner biết tác động.** Chúng có thể khiến script local mất cấu hình, nhưng **không làm API server quên danh tính**. Người khác vẫn có thể dùng bản kubeconfig đã sao chép.

### 3.4 KUBECONFIG nhiều tệp và secrets bị lan rộng

Khi gộp nhiều kubeconfig, rủi ro gồm:

- context `prod` của file A vô tình trỏ tới credential khác;
- alias `admin` dùng lại giữa nhiều cluster;
- file test chứa `exec` plugin lạ;
- ghi `kubectl config set-credentials` vào file không dự đoán;
- chạy `kubectl config view --flatten --raw` tạo một file có **credential nhúng** để gửi CI;
- dùng cùng một user certificate/key để truy cập nhiều cluster mà không có lý do.

Nên **đặt alias có hệ thống**, ví dụ `team-a-prod-viewer`, dùng namespace/cluster markers và kiểm tra đối tượng thực trước thao tác ghi. Nếu có thể, giữ kubeconfig production tách khỏi lab, để giảm blast radius khi một tệp bị lộ.

## 4. Bảo mật kubeconfig trên máy và trong CI

### 4.1 Kubeconfig không nhất thiết chứa token trực tiếp, nhưng vẫn cần bảo vệ

Ngay cả khi chỉ chứa đường dẫn private key hoặc lệnh gọi credential helper, file kubeconfig vẫn bộc lộ endpoint, cấu trúc môi trường và cách truy cập. Khi có `token` hoặc `client-key-data`, nó chứa hoặc tham chiếu credential trực tiếp.

**Những điều cần bảo vệ:**

- tệp kubeconfig và những file nó tham chiếu (private key, token file, client cert);
- credential cache của cloud CLI/SSO helper;
- environment variables, CI secrets và logs;
- shell history/terminal recording/screenshot;
- backups đồng bộ sang cloud và thư mục chia sẻ;
- artifact do script tạo từ `kubectl config view`/`flatten`.

### 4.2 Quyền tệp và lưu trữ

Trên môi trường Unix/Linux/macOS, có thể dùng:

```bash
# Chỉ thực hiện trên tệp kubeconfig cá nhân mà bạn sở hữu.
# Không đổi quyền của tệp do hệ thống/agent khác quản lý.
chmod 600 "$HOME/.kube/config"

# Kiểm tra quyền file ở mức metadata:
ls -l "$HOME/.kube/config"
```

Quyền 0600 giảm nguy cơ tài khoản local khác đọc file, nhưng không bảo vệ khỏi malware chạy **dưới chính tài khoản của bạn** hoặc backup không mã hóa. Nếu dùng Windows, áp ACL phù hợp và chính sách bảo vệ credential của OS, không coi `chmod 600` là lệnh áp dụng được cho mọi môi trường.

**Khuyến nghị thực tế:**

1. Ưu tiên SSO/MFA và token thời hạn ngắn.
2. Dùng quản lý thiết bị, full-disk encryption và password/biometric bảo vệ máy.
3. Đặt kubeconfig ngoài thư mục mã nguồn và không commit vào Git.
4. Loại trừ credentials khỏi logs/telemetry và artifact CI.
5. Dùng secrets manager hoặc identity federation thay vì dán kubeconfig có token tĩnh vào một biến CI dài hạn.
6. Gắn mỗi credential với một owner, môi trường, thời hạn và quy trình revoke.
7. Kiểm tra định kỳ access reviews và **credential copies** còn tồn tại.

### 4.3 Những lệnh dễ lộ bí mật

| Lệnh/thao tác | Rủi ro | Thay thế an toàn |
|---|---|---|
| `kubectl config view --raw` | Có thể in token/key/cert nhúng mà bình thường bị che. | `kubectl config view --minify` không `--raw`, giới hạn thông tin. |
| `kubectl config view --flatten --raw > all.yaml` | Có thể gom CA/key/token vào **một file portable**. | Tránh `--raw`; nếu cần export theo quy trình, mã hóa/bảo vệ artifact. |
| `cat ~/.kube/config` vào chat/ticket | Có thể lộ endpoint và credential. | Chỉ chia sẻ metadata đã redact; không paste raw file. |
| `kubectl create token ...` rồi copy output | In bearer token ServiceAccount nhạy cảm. | Dùng projected token/TokenRequest do platform quản lý; không hiện token trong log. |
| `echo "$TOKEN"` hoặc `curl -v` có Authorization header | Có thể lộ bearer token vào stdout/log. | Chỉ kiểm tra HTTP status, redaction và API audit an toàn. |
| Commit `client-key-data` trong repo | Private key bị lưu dài hạn trong history. | Thu hồi/rotate key, quét lịch sử và dùng secrets management. |
| Đính kèm kubeconfig admin cho vendor | Có thể trao quyền cluster-admin trên một/multiple cluster. | Cấp danh tính riêng, quyền tối thiểu, thời hạn cụ thể và audit. |

**Không bao giờ dùng dấu `-k/--insecure-skip-tls-verify` trong kubeconfig như một “fix” chính thức cho lỗi TLS.** Khi bỏ xác minh server certificate, client có thể bị dẫn tới endpoint giả và lộ credential.

## 5. Các loại credential quản trị và khả năng thu hồi

Không có một lệnh `kubectl revoke-user` chuẩn áp cho mọi phương thức xác thực. Phương án thu hồi phụ thuộc **nguồn phát hành credential và cơ chế authorization**.

### 5.1 OIDC/SSO và credential plugin

Trong mô hình SSO:

1. Người dùng đăng nhập IdP qua luồng được công ty quản lý.
2. Credential plugin/cloud CLI nhận token hoặc credential ngắn hạn.
3. API server hoặc cơ chế cloud authenticator xác minh token và map tới username/groups.
4. RBAC và các cơ chế authorizer quyết định quyền thao tác.

Khi thu hồi, phải xét **cả hai tầng**:

- **Identity:** disable account, revoke refresh session, cập nhật group, tắt federated trust theo quy trình IdP/provider.
- **Kubernetes authorization:** gỡ RoleBinding/ClusterRoleBinding hoặc mapping nhóm/role phù hợp, loại quyền quản trị còn sót.

**Giới hạn quan trọng:** một token đã phát hành có thể vẫn hợp lệ đến khi hết hạn nếu API server kiểm tra chữ ký/expiry một cách offline và không hỏi trạng thái revoke IdP theo mỗi request. Disable account **không luôn hủy tức thời** tất cả JWT đã mint. Cần biết token TTL, session revocation behavior, cache của authenticator/provider và thiết kế break-glass khi yêu cầu khóa khẩn cấp.

### 5.2 Client certificate và private key

Một kubeconfig có client certificate và private key có thể được API server chấp nhận nếu:

- cert còn hạn;
- chữ ký chuỗi tin cậy tới client CA được cluster cấu hình;
- tên/group được suy ra từ certificate theo cơ chế xác thực;
- request được RBAC/authorizer cho phép.

**Rủi ro thu hồi:** Kubernetes client certificate authentication truyền thống **không cung cấp một danh sách thu hồi chứng chỉ cá nhân trực tiếp qua API RBAC**. Nếu private key bị lộ, chỉ xóa file/certificate request hoặc xóa kubeconfig local là **không đủ**. Để chặn quyền nhanh, có thể cần gỡ mọi binding cho username/groups **nếu authorization vẫn áp dụng**, hoặc kiểm soát đường truy cập trong phạm vi phù hợp. Với cert đặc quyền cao, thay đổi client CA/issuer và cấp lại credentials có thể là biện pháp bắt buộc nhưng **rất ảnh hưởng** tới nhiều thành phần cluster.

**Đặc biệt nguy hiểm:** client certificate thuộc group `system:masters` thường có đặc quyền superuser vượt kiểm tra RBAC thông thường theo thiết kế xác thực/ủy quyền của Kubernetes. **Không coi việc xóa ClusterRoleBinding tên `cluster-admin` là cách chắc chắn thu hồi cert `system:masters` đã rò.** Cần kế hoạch khẩn cấp cho CA/client cert/control-plane theo runbook của nền tảng.

### 5.3 Bearer token tĩnh

Một bearer token trong kubeconfig có thể là:

- SA token legacy có vòng đời dài;
- OIDC token đã mint từ IdP;
- token từ webhook/provider khác;
- token được lấy qua plugin và cache cục bộ.

**Không thể suy phương pháp revoke chỉ từ trường `token: ...`.** Phải xác định issuer, audience, expiry, loại token, authentication configuration và nơi credential được sử dụng.

Việc người dùng xóa local token không đảm bảo bản copy ở máy khác mất tác dụng. Revoke/rotation phải xảy ra tại **issuer/nguồn xác thực**, đi kèm gỡ quyền server khi cần.

### 5.4 Projected ServiceAccount token và TokenRequest

Workload chạy trong Pod thường dùng **projected token ngắn hạn**, gắn với ServiceAccount, audience và đôi khi Pod/bound object; kubelet có thể làm mới token.

Các tình huống:

- Gỡ RoleBinding: SA token **có thể vẫn xác thực**, nhưng request thuộc quyền vừa gỡ sẽ thành `403`.
- Pod/bound object bị xóa: token gắn object có thể mất hiệu lực theo semantics TokenRequest và kiểm tra binding; phụ thuộc loại token/độ trễ.
- Token hết hạn: không còn hợp lệ sau TTL, trừ tình huống provider đặc thù.
- Legacy SA Secret token: lifecycle và revocation khác, cần kiểm kê riêng.

**Đừng hủy mọi ServiceAccount token trên cluster** để thu hồi một user kubeconfig bị lộ nếu sự cố không liên quan token của workload. Xác định credential bị ảnh hưởng trước.

### 5.5 Bảng so sánh thu hồi

| Loại truy cập | Nguồn credential | Thao tác thu hồi chính | Điều cần xác minh |
|---|---|---|---|
| User qua OIDC/SSO | IdP + token/credential plugin. | Disable user/revoke sessions/refresh tokens; gỡ groups/RBAC/role mapping. | Access token cũ còn sống đến TTL không; audit còn request? |
| User qua client cert | X.509 cert + private key được client CA tin. | Gỡ RBAC nếu có hiệu lực; rotation/đổi trust CA trong trường hợp cần chặn cert bị lộ. | Cert còn hạn, group `system:masters`, các bản copy và component cùng CA. |
| CI dùng static bearer token | Issuer/Secret/credential store. | Revoke/rotate token tại issuer/nguồn, đổi CI secrets; gỡ role grants. | Pipeline khác còn dùng token cũ, log/artifact có lưu token? |
| Pod dùng projected SA token | Kubernetes TokenRequest/Pod/SA. | Gỡ RBAC, thay SA/Pod, xét token binding/TTL. | Token còn xác thực nhưng không còn được phép hành động? |
| Pod dùng legacy SA Secret token | Secret/token signer theo phiên bản. | Thủ tục retire Secret/SA credential theo platform và loại token. | Copy token còn valid không, token cleanup/rotation ảnh hưởng workload nào? |
| Nhân viên chỉ bị xóa kubeconfig local | Không có revoke phía server. | **Chưa thực sự thu hồi**; phải xử lý issuer/RBAC tương ứng. | Bản copy còn dùng được không từ danh tính được quản lý? |
| Human user qua cloud authenticator/IAM | Cloud identity/mapping + RBAC. | Disable cloud principal/session, gỡ cluster access mapping/role mapping và RBAC. | Cloud token TTL và provider cache; kubeconfig không phải source of truth. |

## 6. RBAC: gỡ quyền không đồng nghĩa thu hồi danh tính

Một danh tính được xác thực có thể là:

- username từ OIDC/cert/cloud authenticator;
- group do IdP/cloud map;
- ServiceAccount requester `system:serviceaccount:<namespace>:<name>`.

RBAC gồm:

- **Role**: quy tắc quyền trong namespace.
- **RoleBinding**: gắn Role/ClusterRole vào subject, giới hạn tác động namespaced phù hợp trong **namespace của RoleBinding**.
- **ClusterRole**: quy tắc quyền cluster-scoped, hoặc được dùng ở namespace tùy loại binding.
- **ClusterRoleBinding**: cấp quyền theo ClusterRole ở phạm vi cluster tương ứng.

### 6.1 Ví dụ quyền tối thiểu, không phải admin

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-inspector
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-team-observer
  namespace: training
subjects:
  - kind: Group
    name: example-team-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-inspector
  apiGroup: rbac.authorization.k8s.io
```

Nhóm `example-team-observers` là **placeholder**; chỉ hoạt động nếu authenticator thực sự trả group đó. Không apply lên namespace production mà không có owner approval.

Nếu xóa RoleBinding `allow-team-observer`, user có thể **vẫn đăng nhập được** bằng credential hợp lệ. Chỉ quyền `get/list pods` do binding đó cấp bị mất, **nếu không còn binding/authorizer khác cho phép cùng quyền**.

### 6.2 Thu hồi quyền cần xét **mọi nguồn cấp quyền**

Một user có thể nhận quyền qua nhiều con đường đồng thời:

- RoleBinding gắn trực tiếp username;
- RoleBinding gắn một hoặc nhiều group;
- ClusterRoleBinding gắn username/group;
- cloud provider role mapping/authorizer bổ sung;
- credential khác (ví dụ user có một client cert admin độc lập);
- group đặc biệt như `system:masters` khi dùng client cert.

Xóa **một** RoleBinding không phải bằng chứng người đó không còn quyền. Khi access review cần xác định **tổng quyền hiệu lực**, group membership và các cơ chế authz khác.

### 6.3 Ví dụ “đã xóa quyền nhưng vẫn list được Pod”

```text
Trước:
  User A thuộc group developers và platform-admins.
  RoleBinding(dev-readers) -> developers: get/list pods.
  ClusterRoleBinding(admins) -> platform-admins: cluster-admin.

Sự kiện:
  Xóa RoleBinding(dev-readers).

Sau:
  User A vẫn thuộc platform-admins.
  User A có thể vẫn list Pod qua ClusterRoleBinding(admins).
```

Lỗi không nằm ở “RBAC cache chưa cập nhật” nếu có một quyền khác vẫn tồn tại. Phải kiểm tra access qua **tất cả subject/groups và bindings**.

### 6.4 RBAC có thể chặn hành động nhưng không tắt phiên đăng nhập

Khi tài khoản IdP chưa bị disable và token chưa hết hạn, user có thể vẫn được authentication nhận diện. Nếu không có quyền thao tác resource, request trả `403` theo authorizer.

Đây là một biện pháp **hạn chế tác động nhanh** có thể dùng trong quy trình revoke, nhưng cần thêm:

1. Disable account/session tại identity source.
2. Loại credential tĩnh/certificate khác.
3. Xem audit để xác nhận không còn request được phép.
4. Rà soát các đường quyền không do RBAC thuần quản lý.
5. Có người chịu trách nhiệm cho các ứng dụng/automation dùng cùng credential.

Không tự tin nói “đã thu hồi toàn bộ truy cập” khi mới xóa một binding.

## 7. Thông tin xác thực quản trị và tài khoản break-glass

### 7.1 Không dùng kubeconfig cluster-admin cho thao tác hàng ngày

Một kubeconfig quản trị đặc quyền cao có thể cho phép:

- thay đổi Deployment/Namespace/NetworkPolicy toàn cluster;
- đọc nhiều Secret;
- thay đổi RoleBinding/ClusterRoleBinding;
- tạo Pod đặc quyền hoặc thay đổi các tài nguyên nhạy cảm tùy admission;
- sửa cơ chế truy cập/người dùng và phá vỡ ứng dụng;
- thay đổi cấu hình controller/infrastructure.

Bất kỳ token/private key nào trong credential đó bị lộ đều làm blast radius lớn hơn rất nhiều so với một Role chỉ `get/list pods` trong namespace.

**Mô hình nên ưu tiên:**

- user bình thường đăng nhập SSO/MFA, quyền read-only hoặc chỉ namespace cần thiết;
- privilege elevation được xét duyệt theo thời hạn/công việc cụ thể;
- tài khoản admin riêng hoặc session ngắn hạn, có audit;
- break-glass credential được lưu trong vault/escrow an toàn, chỉ dùng khi IdP/normal access hỏng;
- người dùng/automation không chia sẻ admin cert/token.

### 7.2 Tài khoản break-glass cần được quản trị như một tài sản rủi ro cao

Một break-glass kubeconfig/certificate có thể giúp khôi phục API access khi hệ thống SSO hoặc role mapping mất khả dụng. Nhưng giữ một credential này không kiểm soát lại tạo lỗ hổng nghiêm trọng.

Checklist cho nền tảng:

1. Có owner, người phê duyệt và tình huống được phép sử dụng.
2. Bảo vệ bằng vault, encryption, MFA/bảo vệ vật lý và kiểm soát hai người khi thích hợp.
3. Không để bản sao trong laptop, Git repo, CI artifact, wiki hoặc chat.
4. Theo dõi truy cập/lấy credential, bật API audit và cảnh báo khi dùng.
5. Ưu tiên thời hạn ngắn hoặc quy trình cấp phát quay vòng; nếu là cert dài hạn, phải có kế hoạch thay thế/CA rotation.
6. Diễn tập khôi phục quyền **không làm ảnh hưởng production**.
7. Sau khi sử dụng, revoke/rotate credential theo loại và xác minh đã trả lại quyền bình thường.
8. Kiểm kê group `system:masters` và các account bypass RBAC bình thường.

**Không đưa lệnh tạo admin certificate thực vào bài lab**: tác động đến CA, group đặc quyền và secret store cần runbook riêng của đội cluster.

### 7.3 Group `system:masters` là ngoại lệ quan trọng

Với cơ chế xác thực client certificate chuẩn, danh tính thuộc `system:masters` có quyền đặc biệt vượt kiểm tra RBAC thông thường. Nếu một private key của cert nhóm này bị lộ:

- đừng coi xóa RoleBinding/ClusterRoleBinding là biện pháp revoke đầy đủ;
- không dùng `kubectl config delete-context` làm biện pháp thu hồi;
- cân nhắc cô lập API endpoint khỏi nguồn nghi vấn như giảm thiểu khẩn cấp, nếu có thể thực hiện mà vẫn giữ đường quản trị an toàn;
- lập kế hoạch trust/CA và cấp lại cert theo kiến trúc cluster; đánh giá tác động tới kube-controller-manager, kubelet/bootstrap và các client khác cùng CA;
- theo dõi audit và kiểm tra hành vi của danh tính sau thay đổi.

**Đổi CA client có thể gián đoạn các thành phần trọng yếu** nếu triển khai thiếu phối hợp. Đây không phải thao tác để thử trên một cluster production trong lab.

## 8. Quy trình offboarding người dùng Kubernetes

Offboarding tốt không chỉ là gửi yêu cầu xóa tài khoản nhân sự. Nó là **một chuỗi kiểm soát kỹ thuật** theo thời gian.

### 8.1 Kiểm kê trước khi thu hồi

| Danh mục | Ví dụ câu hỏi |
|---|---|
| IdP/SSO | User có principal nào, group nào, session nào, thiết bị nào? |
| Kubernetes clusters | User truy cập những cluster dev/staging/prod nào, qua cloud role hoặc OIDC issuer nào? |
| RBAC | RoleBinding/ClusterRoleBinding nào tham chiếu username/group đó? |
| Client cert | User có cert riêng không? Ai cấp, CA nào, thời hạn tới khi nào? |
| Automation | User có token/certificate bị dùng chung bởi CI/CD, GitOps hay job nào? |
| Token tĩnh | Có bearer token trong repo, CI secret, password manager, ticket? |
| Break-glass | User có quyền lấy admin kubeconfig/vault secret không? |
| Auditing | Các request gần đây có nguồn/thời điểm/verb bất thường? |

Không xuất private key/token ra file điều tra. Dữ liệu điều tra nên dùng **metadata**, fingerprint đã xử lý an toàn (nếu chính sách cho phép), owner, expiration và audit record cần thiết.

### 8.2 Runbook offboarding đề xuất

1. **Xác định subject thực:** IdP principal/username/groups sau mapping, cloud role, service account hoặc cert identity. Không dùng alias `users[].name` để thay thế.
2. **Đánh giá mức khẩn:** offboarding thông thường hay sự cố credential nghi đã bị lộ?
3. **Disable IdP/cloud account hoặc sessions** theo chính sách; loại group quản trị, revoke refresh token/session khả thi.
4. **Thu hẹp/loại RBAC bindings** trực tiếp và gián tiếp theo group/cloud mapping; xem cả namespace và cluster-scope.
5. **Thu hồi/quay vòng credential tĩnh** liên quan (CI secret, external webhook token, private keys); nếu là cert, dùng runbook CA/cert rotation phù hợp.
6. **Xử lý truy cập break-glass/vault** và thay đổi quyền lấy credential.
7. **Kiểm tra workload/automation phụ thuộc** để tránh ngắt pipeline vì credential bị dùng chung; thay identity bằng principal riêng.
8. **Xác minh hiệu quả** qua authz kiểm thử được phê duyệt, IdP logs, API audit, thời hạn token/cert và các đường truy cập khác.
9. **Ghi nhận evidence và owner**, thời điểm revoke, vùng ảnh hưởng, TTL còn lại và mọi ngoại lệ.
10. **Dọn bản copy local** (kubeconfig/cache/SSH vault) và khóa thiết bị theo chính sách, coi đây là bước hygiene **sau** khi revoke tại nguồn.

**Nếu cần chặn ngay:** có thể thu quyền RBAC và disable principal song song, nhưng không được nói “đã bị chặn hoàn toàn” cho đến khi đánh giá khả năng token còn hạn, cert và các quyền khác.

### 8.3 Quy trình nhân sự đổi vai trò, không chỉ nghỉ việc

Nếu một kỹ sư từ team platform sang team ứng dụng:

- thay group quyền admin bằng nhóm quyền namespace thích hợp;
- giới hạn access tới các cluster/namespace cần thiết;
- dọn các kubeconfig admin và break-glass access theo chính sách;
- kiểm tra CI/CD có vô tình dùng credential của cá nhân đó không;
- so audit trước/sau để phát hiện request được cấp bởi binding cũ.

Không cần tạo một account mới nếu IdP và RBAC quản lý role transition tốt; nhưng **phải thu hồi quyền cũ thực tế**, không chỉ thêm group mới.

## 9. Ứng phó khi kubeconfig hoặc admin credential bị lộ

### 9.1 Dấu hiệu có thể rò rỉ

- Kubeconfig/token/client private key được commit vào Git, kể cả private repo.
- Kubeconfig được gửi nhầm vào email, ticket, nhóm chat hoặc artifact build.
- CI log in `kubectl config view --raw`.
- Laptop bị đánh cắp hoặc có malware.
- Một người không được phép nhận bản `admin.conf`, cert nhóm `system:masters` hoặc vault secret.
- Audit xuất hiện request từ nguồn lạ dùng username/group quen thuộc.

Đừng chỉ xóa dòng trong commit mới và cho rằng đã giải quyết: Git history, forks, mirrors, cache và bản tải xuống có thể vẫn lưu giá trị.

### 9.2 Runbook incident response theo mức độ

```mermaid
flowchart TD
    DETECT["Phát hiện kubeconfig/credential có thể bị lộ"] --> CLASS["Xác định credential type, cluster, privilege, copies"]
    CLASS --> PRESERVE["Giữ chứng cứ an toàn, không phát tán token"]
    PRESERVE --> CONTAIN["Containment: IdP disable, RBAC revoke,<br/>credential rotation / network controls nếu phù hợp"]
    CONTAIN --> VERIFY["Xác minh API access thực đã bị chặn,<br/>xét token TTL/cert/other bindings"]
    VERIFY --> RESTORE["Cấp credential thay thế ít quyền,<br/>khôi phục CI/automation có kiểm soát"]
    RESTORE --> REVIEW["Audit timeline, root cause, secret scanning,<br/>preventive controls và postmortem"]
```

**Bước 1 — Phân loại.** Cluster nào, môi trường nào, identity nào, quyền nào và credential loại gì? Token tĩnh, OIDC short-lived, client cert hay chỉ kubeconfig không nhúng secret?

**Bước 2 — Giữ chứng cứ tối thiểu.** Ghi hash/fingerprint/metadata không nhạy cảm và đường rò; không paste full token, private key hay kubeconfig vào ticket. Theo quy trình IR của tổ chức để lưu chứng cứ bí mật.

**Bước 3 — Khóa con đường truy cập.** Disable IdP/cloud principal, revoke session/refresh token, gỡ RBAC, thay token/secret tại issuer. Với cert admin, đánh giá CA rotation, mạng API endpoint và nhóm đặc biệt. Cần lãnh đạo incident/platform phê duyệt vì tác động lớn.

**Bước 4 — Không bỏ sót các bản copy.** Đổi credential ở CI secrets, GitOps automation, máy người dùng, backup và secrets manager; sửa mọi nơi phụ thuộc một credential chung.

**Bước 5 — Xác minh.** Dùng kiểm tra theo quyền/giám sát audit để đảm bảo credential cũ không còn quyền truy cập, xét token thời hạn còn lại và các nhóm quyền khác. Tránh tự chạy credential đã lộ từ môi trường không tin để “test”.

**Bước 6 — Khôi phục & ngăn tái diễn.** Cấp lại short-lived identity/least privilege, rà soát repo history, bật secret scanning, bổ sung policy không xuất kubeconfig raw.

### 9.3 Nếu chỉ lộ kubeconfig không nhúng credential?

Một file chỉ chứa API endpoint/CA và exec plugin được tổ chức sử dụng có thể **chưa tự đủ** để mạo danh nếu attacker không có quyền đăng nhập IdP/credential cache hoặc chạy helper. Tuy vậy vẫn có:

- thông tin topology/endpoint của cluster;
- lệnh exec/script có thể bị lạm dụng;
- rủi ro attacker còn có access tới cùng host/credential cache;
- file path tới private key/token ngoài kubeconfig;
- khả năng copy credential từ nơi khác.

Vì vậy **đánh giá thực tế trước khi tuyên bố “không có secret nên vô hại”**. Không nhất thiết phải rotate toàn bộ CA khi chỉ lộ một cấu hình SSO không chứa credential, nhưng cần xác nhận từ platform/security.

### 9.4 Rò client certificate đặc quyền cao

Đây là sự cố mức độ cao, đặc biệt khi chứng chỉ có group `system:masters`:

- RBAC thu hẹp có thể **không chặn được** danh tính loại này.
- Xóa cert/request object ở API có thể không làm cert đã phát hành hết hiệu lực.
- Chuyển endpoint tới private network/firewall có thể giảm đường truy cập, **không thay việc revoke credential**.
- Rotation client CA/cert chain phải được thiết kế bởi chủ sở hữu control plane, có phương án khôi phục và không tự làm rơi quyền quản trị của hệ thống.
- Theo dõi audit và thay credential dùng chung, nếu có.

Không có lệnh một dòng an toàn cho mọi Kubernetes distribution để thu hồi cert nhóm này. Đây là lý do nên **hạn chế cấp và lưu trữ client cert admin dài hạn từ đầu**.

## 10. Thực hành lab: xác định context, xác minh quyền và thu RoleBinding

> **Phạm vi:** chỉ thao tác ghi trên cluster/namespace lab được giao, nơi đã có cơ chế xác thực/RBAC phù hợp. Lab **không** đòi biết password, không đọc raw token/key, không tạo cert admin và không chỉnh CA/IdP production. Nếu quyền impersonate bị chặn, bỏ bài kiểm thử giả lập subject đó; **không xin quyền đặc biệt chỉ để vượt lab**.

### 10.1 Bước 1 — Xác định context và đường xác thực hiện có

Các lệnh đọc:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify

# Hỗ trợ ở các phiên bản kubectl/API tương thích:
kubectl auth whoami

# Quyền của chính người gọi trong namespace được phép:
kubectl auth can-i get pods -n access-lab
kubectl auth can-i list pods -n access-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n access-lab
```

Nếu `kubectl auth whoami` không được hỗ trợ, hoặc caller thiếu quyền self-review theo cấu hình cluster, dựa vào IdP/credential provider và audit do platform cho phép; không suy username từ alias `users[].name`.

**Lưu ý bảo mật:** `kubectl config view --minify` mặc định không in raw secret bytes; vẫn nên kiểm tra nội dung khi chia sẻ vì endpoint, alias, plugin arguments có thể nhạy cảm. Không thêm `--raw` chỉ để “xem kỹ hơn”.

### 10.2 Bước 2 — Kiểm tra kỹ trước khi dùng kubeconfig của cluster khác

Giả sử bạn có **tệp đã được platform duyệt** tại đường dẫn riêng. Dùng cờ explicit:

```bash
kubectl --kubeconfig="<approved-kubeconfig>" config get-contexts

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  get namespaces

kubectl --kubeconfig="<approved-kubeconfig>" \
  --context="<approved-context>" \
  auth can-i list pods -n access-lab
```

Nếu các lệnh cho kết quả không đúng kỳ vọng, **chưa apply/delete gì cả**. Xác minh API server, credential alias, identity mapping và namespace. Không dùng `--insecure-skip-tls-verify` nếu cert validation lỗi.

### 10.3 Bước 3 — Namespace lab và quyền cần thiết

```bash
kubectl get namespace access-lab
kubectl auth can-i create serviceaccounts -n access-lab
kubectl auth can-i create roles -n access-lab
kubectl auth can-i create rolebindings -n access-lab
kubectl auth can-i delete rolebindings -n access-lab
```

Nếu namespace chưa có và bạn được phép tạo trên **cluster lab**:

```bash
# LỆNH GHI: chỉ khi cluster/owner đã phê duyệt.
kubectl create namespace access-lab
```

Nếu bạn thiếu quyền tạo namespace, dùng một namespace lab được platform cung cấp. Không chọn namespace application production hoặc `kube-system` cho bài này.

### 10.4 Bước 4 — Tạo ServiceAccount và Role tối thiểu

Ta dùng ServiceAccount chỉ để có subject xác định, **không cần token của nó**; bài tập minh họa rằng RBAC grant/revoke độc lập với credential issuance.

Lưu `access-lab-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: access-lab-reader
  namespace: access-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: access-lab-pod-reader
  namespace: access-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: access-lab-reader-binding
  namespace: access-lab
subjects:
  - kind: ServiceAccount
    name: access-lab-reader
    namespace: access-lab
roleRef:
  kind: Role
  name: access-lab-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**Ý nghĩa:** chỉ SA `access-lab/access-lab-reader` được bind theo Role này để `get/list pods` tại `access-lab`. Manifest **không** tạo token tĩnh, Pod, ClusterRoleBinding hay quyền admin.

Kiểm tra trước khi apply:

```bash
kubectl apply --dry-run=server -f access-lab-rbac.yaml
kubectl diff -f access-lab-rbac.yaml

# LỆNH GHI, chỉ trong namespace lab:
kubectl apply -f access-lab-rbac.yaml
```

`kubectl diff` có thể trả exit code 1 khi phát hiện thay đổi dự kiến. Server dry-run kiểm tra API/admission, không chứng minh người dùng có thể thực thi mọi thao tác sau này hoặc thực sự đã mất quyền khi thu binding.

### 10.5 Bước 5 — Xem quyền trước khi thu hồi (không dùng token)

Nếu caller có **quyền impersonate subject** theo chính sách:

```bash
kubectl auth can-i list pods -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl auth can-i list secrets -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl auth can-i list pods -n default \
  --as=system:serviceaccount:access-lab:access-lab-reader
```

**Kỳ vọng khi không có quyền khác:** `yes` cho `list pods` ở access-lab, `no` cho `list secrets` và `no` cho list pods trong default.

Nhưng nếu caller không được phép `impersonate`, API có thể trả `Forbidden` vì **quyền của chính caller**, không phải vì subject đích thiếu quyền. Trong trường hợp đó:

- không cố mint token hoặc dùng tài khoản admin khác;
- xem Role/RoleBinding YAML và báo owner về bài kiểm thử không đủ quyền;
- không khẳng định đã xác minh thực tế quyền của SA.

Một ClusterRoleBinding khác có thể cấp SA quyền rộng hơn; kiểm tra trên môi trường lab phù hợp để kết quả có ý nghĩa.

### 10.6 Bước 6 — Thu RoleBinding theo đúng đích

Đây là điểm quan trọng nhất của lab. Sau khi xác nhận RoleBinding chỉ là tài nguyên lab do bạn tạo:

```bash
# LỆNH GHI, ảnh hưởng quyền trong lab:
kubectl delete rolebinding access-lab-reader-binding \
  -n access-lab
```

Nếu bạn có quyền impersonate, kiểm tra lại:

```bash
kubectl auth can-i list pods -n access-lab \
  --as=system:serviceaccount:access-lab:access-lab-reader

kubectl get serviceaccount access-lab-reader -n access-lab
kubectl get role access-lab-pod-reader -n access-lab
kubectl get rolebinding access-lab-reader-binding -n access-lab
```

**Kỳ vọng trong lab tối thiểu:**

- Sau khi xóa binding, quyền `list pods` do binding đó cấp **không còn**.
- ServiceAccount `access-lab-reader` **vẫn tồn tại**.
- Role `access-lab-pod-reader` **vẫn tồn tại**.
- Chưa có hành động phát hành/revoke JWT nào trong lab.

Đây là minh họa cho **thu hồi authorization**, không chứng minh “token của SA đã vô hiệu”. Nếu SA còn được cấp quyền qua binding khác, request có thể vẫn được phép; xem mọi nguồn quyền.

### 10.7 Bước 7 — Khôi phục hoặc dọn tài nguyên lab

Nếu cần phục hồi binding trước khi kết thúc bài:

```bash
# LỆNH GHI, chỉ ở namespace lab:
kubectl apply -f access-lab-rbac.yaml
```

Khi không cần lab nữa, **chỉ xóa tài nguyên do bạn tạo**:

```bash
kubectl delete rolebinding access-lab-reader-binding \
  -n access-lab --ignore-not-found
kubectl delete role access-lab-pod-reader \
  -n access-lab --ignore-not-found
kubectl delete serviceaccount access-lab-reader \
  -n access-lab --ignore-not-found
```

Không xóa namespace nếu chứa tài nguyên người khác. Không đụng đến kubeconfig/credential thật của nhóm platform hoặc xóa cluster bindings không do lab sở hữu. Với GitOps, thay đổi nên đi từ nguồn manifest đã được kiểm soát.

### 10.8 Kết quả lab và giới hạn

| Quan sát | Kết luận đúng | Không nên kết luận |
|---|---|---|
| `kubectl config view --minify` có current context | Client biết server/user alias đang chọn. | Cấu hình chắc chắn là least privilege hoặc không có secret. |
| `kubectl auth whoami` trả username/group | API xác thực identity hiện tại. | Mọi quyền đều đã được phê duyệt. |
| `can-i list pods --as SA` = yes trước khi xóa binding | Authz cho subject giả lập cho phép hành động tại thời điểm kiểm tra. | Có token thực đang được cấp hoặc workload đang dùng SA. |
| Sau xóa RoleBinding, `can-i` = no | Quyền vừa cấp không còn, không có nguồn quyền khác cho thao tác đó. | Mọi credential của SA đã bị revoke. |
| Sau xóa binding, SA vẫn tồn tại | Identity object chưa bị xóa. | SA còn quyền list pods do binding lab. |
| Tệp kubeconfig local bị xóa | Client đó không dùng được file cũ từ đường dẫn đó. | API server đã hủy mọi bản token/cert copy. |

## 11. Chẩn đoán theo triệu chứng

### 11.1 Bảng sự cố thường gặp

| Triệu chứng | Tầng nên kiểm tra | Gợi ý xử lý |
|---|---|---|
| `error: current-context is not set` | Client config. | `kubectl config get-contexts`, chọn context được duyệt. |
| `context was not found` | Context alias thiếu hoặc KUBECONFIG merge sai. | Xem file/cờ/env, alias và thứ tự merge. |
| `exec plugin: executable not found` | Credential helper không có hoặc PATH không đúng. | Kiểm tra plugin được phê duyệt, version và đường dẫn. |
| Exec plugin chạy nhưng login thất bại | IdP/SSO/MFA/session hoặc quyền cloud. | Xác minh account/session tại issuer, không dán token thủ công. |
| `401 Unauthorized` sau SSO | Token expired/audience/issuer, authenticator config, credential sai. | Token lifecycle/refresh, auth config, audit. |
| `403 Forbidden` | RBAC/other authorizer, hoặc impersonation caller không được cấp. | Username/groups, exact verb/resource/ns, bindings. |
| `x509: certificate signed by unknown authority` | CA của API server hoặc endpoint sai. | Kiểm tra server URL, CA trust; không dùng insecure flag. |
| `x509: certificate is valid for ..., not ...` | Server certificate SAN không khớp endpoint. | Sửa endpoint/chứng chỉ theo platform. |
| Client certificate expired | Client credential lifetime. | Cấp cert mới qua CA/IdP, kiểm tra role mapping. |
| Người đã nghỉ vẫn gọi API thành công | Token còn hạn, binding/group khác, cert hoặc cloud role độc lập. | Kiểm kê credential và authz từ nhiều nguồn, audit. |
| Xóa kubeconfig nhưng truy cập còn | Bản copy và credential issuer vẫn hợp lệ. | Revoke/rotate tại nguồn, gỡ quyền server, dọn copies. |
| RoleBinding đã xóa mà `can-i` vẫn yes | ClusterRoleBinding/group/authorizer khác, hoặc cache/delay. | Rà toàn bộ quyền hiệu lực, đối chiếu UserInfo. |
| `kubectl config view --raw` lộ key | Sự cố xử lý secret. | Ngừng chia sẻ output, phân loại/rotate credential theo runbook. |
| User SSO được nhưng Pod CI không | Khác identity/credential, SA/automation chưa được cấp quyền. | Kiểm tra workload identity riêng, không chia user token cho CI. |
| Cert `system:masters` rò | Privilege đặc biệt ngoài RBAC bình thường. | Incident response control-plane/client CA, network containment, audit. |
| Request timeout, không có HTTP status | DNS/network/firewall/API endpoint hoặc proxy. | Kiểm tra đường mạng, không mặc định lỗi RBAC. |
| Authz có quyền create nhưng admission deny | Policy validation/PodSecurity/quota. | Đọc admission message, sửa spec/policy theo owner. |
| Thay kubeconfig xong vẫn gọi cluster cũ | Lệnh chạy với `--kubeconfig`/`KUBECONFIG` khác, merge hoặc script override. | Xác minh cờ/env/current context của process thực. |

### 11.2 Runbook đọc trước khi sửa

```bash
# 1) Ngữ cảnh client:
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify

# 2) Danh tính server, nếu được hỗ trợ:
kubectl auth whoami

# 3) Quyền chính xác:
kubectl auth can-i get pods -n access-lab
kubectl auth can-i list pods -n access-lab
kubectl auth can-i create deployments.apps -n access-lab

# 4) Bindings bạn được phép quan sát:
kubectl get rolebindings -n access-lab
kubectl get rolebindings -n access-lab -o yaml
kubectl get clusterrolebindings

# 5) Metadata role cụ thể (thay tên đã được xác minh):
kubectl describe rolebinding <approved-binding> -n access-lab
```

Không phải người dùng nào cũng có quyền `get clusterrolebindings`; khi thiếu RBAC, nhờ platform làm access review. **Không nâng quyền của bản thân chỉ để điều tra**.

### 11.3 Đọc `kubectl auth can-i` đúng ngữ nghĩa

`kubectl auth can-i` kiểm tra authorization cho tổ hợp verb/resource/namespace, thường sử dụng SelfSubjectAccessReview hoặc SubjectAccessReview khi impersonate, tùy cách gọi và phiên bản.

- **`yes`** cho `get pods` không bảo đảm được `list pods`.
- **`yes`** cho `get pods` trong `dev` không bảo đảm quyền đó ở `prod`.
- **`yes`** hôm nay không phải quyền vĩnh viễn; binding/IdP group có thể đổi.
- **`no`** không có nghĩa token sai; authentication có thể thành công nhưng authz từ chối.
- Với `--as`, caller phải có quyền impersonate và có thể nhận Forbidden trước khi kiểm tra subject đích.
- Trong môi trường dùng webhook authorizer hoặc cloud auth mapping, kết quả có thể phụ thuộc các thành phần bổ sung, cần đối chiếu tài liệu cluster.

**Đừng dùng `can-i --list` làm bằng chứng toàn bộ quyền trong mọi hệ thống phức tạp** nếu có authorizer không hỗ trợ rule resolution đầy đủ. Hãy kiểm tra những hành động rủi ro cao riêng và dùng audit review.

## 12. Thiết kế truy cập nhiều cluster và GitOps

### 12.1 Tên context cần dễ phân biệt, không chứa bí mật

Gợi ý mẫu alias:

```text
<team>-<environment>-<cluster>-<role>

Ví dụ:
payments-dev-east-viewer
payments-prod-east-deployer
platform-prod-east-breakglass
```

Tên chỉ là **gợi ý nội bộ**, không phải spec Kubernetes bắt buộc. Không dùng alias `admin` chung cho 12 cluster, vì dễ thao tác sai. Với production, nên có xác nhận riêng trước thao tác ghi hoặc chính sách kiểm soát (approval/OPA/admission/GitOps).

### 12.2 Tách identity của human và CI/CD

**Human operator:**

- SSO/MFA, group membership, session ngắn hạn;
- role theo nhiệm vụ, không lưu private key admin dài hạn;
- access review khi đổi vai trò và offboarding.

**CI/CD ngoài cluster:**

- ưu tiên federation/workload identity với credential ngắn hạn;
- không lưu kubeconfig chứa cert admin của nhân viên trong pipeline secret;
- bind quyền deploy đúng namespace/resource;
- có owner máy và rotation/revoke độc lập với offboarding nhân viên.

**In-cluster GitOps controller:**

- ServiceAccount riêng, Role/ClusterRole theo phạm vi thực cần;
- automount/projection token có chủ đích;
- không dựa vào kubeconfig laptop của một kỹ sư;
- audit thay đổi Git và Kubernetes API, quản lý secret với cơ chế được duyệt.

### 12.3 GitOps và quyền thay đổi trạng thái mong muốn

Git/Helm/Argo CD/Flux giữ desired state; credentials của controller xác thực và RBAC cấp quyền áp dụng manifest. Nếu một người dùng bị thu hồi cluster-admin nhưng vẫn có quyền merge vào repo triển khai production, họ có thể **tác động gián tiếp qua GitOps controller** nếu repo/pipeline không có policy xét duyệt.

Do đó access review phải xem:

- quyền Kubernetes API trực tiếp;
- quyền merge/change manifest/Helm values;
- quyền chỉnh CI/CD secrets và pipeline;
- quyền thay cloud IAM/cluster access mapping;
- quyền lấy vault/break-glass credentials.

Thu hồi `kubectl` access **không tự gỡ quyền gián tiếp** qua GitOps.

### 12.4 Access review định kỳ

Một bản ghi access review hữu ích gồm:

| Thuộc tính | Ý nghĩa |
|---|---|
| Principal/Group | Tên identity thực sau authentication mapping. |
| Cluster/environment | Dev/staging/prod và cluster cụ thể. |
| Grant source | RoleBinding, ClusterRoleBinding, IdP group, cloud mapping, cert hoặc token. |
| Privilege | Đúng verbs/resources/namespaces/subresources và các đường leo thang gián tiếp. |
| Business justification | Tại sao cần, người phê duyệt, ticket/change. |
| Expiry/next review | Thời điểm thu quyền, giới hạn credential, owner. |
| Emergency privileges | Có quyền break-glass hoặc CA/cert admin không? |
| Verification | Kết quả review/tái xác nhận qua audit, không chứa secret. |

**Không đợi đến khi incident xảy ra mới kiểm kê admin credentials.**

## 13. Các bẫy thường gặp

### 13.1 “Xóa user khỏi kubeconfig là revoke user”

Sai. `kubectl config unset users.alias` chỉ sửa alias local. Nếu IdP account/cert/token còn hợp lệ, một client khác vẫn có thể gửi request hợp lệ.

### 13.2 “Xóa RoleBinding là khóa toàn bộ token”

Sai. Binding là authorization grant. Token vẫn có thể **được xác thực** nhưng không có quyền vừa bị gỡ. Token cũng có thể nhận quyền từ các binding khác.

### 13.3 “Disable IdP tức là mọi JWT đã phát hành lập tức vô hiệu”

Không luôn đúng. Token ký sẵn có thể được API server hoặc authenticator xác minh offline đến khi hết hạn; cần biết TTL, refresh/session revocation và cơ chế của provider.

### 13.4 “Client cert chỉ cần xóa CertificateSigningRequest để revoke”

Không đúng cho cert đã phát hành: xóa CSR object không nhất thiết khiến API server từ chối chứng chỉ vẫn còn hạn và ký bởi CA tin cậy. Với cert admin bị lộ, cần runbook credential/CA trust, xét ảnh hưởng control plane.

### 13.5 “Gỡ ClusterRoleBinding cluster-admin thu được cert system:masters”

Không bảo đảm. Group đặc biệt `system:masters` có semantics siêu đặc quyền, có thể vượt RBAC. Không tự sửa RoleBinding rồi tuyên bố đã giải quyết.

### 13.6 “Context namespace có thể chặn thao tác sang namespace khác”

Không. Nó chỉ chọn mặc định namespace client, không ngăn người có quyền dùng `-n other`.

### 13.7 “Kubeconfig không chứa token nên có thể chạy ngay”

Không. Có thể chứa `exec.command` chạy chương trình local hoặc tham chiếu private key/credential cache. Chỉ dùng kubeconfig được xác minh nguồn.

### 13.8 “Có kubeconfig admin ở CI sẽ thuận tiện, ít phải cấp quyền”

Convenience không biện minh cho việc đặt admin credential dài hạn trong CI secrets. Nếu pipeline lộ, attacker có thể truy cập cluster với quyền cao; dùng identity riêng và least privilege.

### 13.9 “Sửa x509 bằng --insecure-skip-tls-verify”

Không. Bỏ xác minh TLS làm tăng khả năng MITM và lộ credentials; cần sửa CA/server certificate/endpoint đúng.

### 13.10 “Không thấy request thành công trong log tức là đã revoke”

Audit logging có thể chưa bật/không đủ mức, bị trễ, hoặc credential chưa bị dùng trong khoảng quan sát. Cần kết hợp **kiểm chứng authz/issuer, TTL và audit** theo runbook; không dựa vào thiếu log làm bằng chứng tuyệt đối.

## 14. Bài tập tình huống

### A. Nhân viên nghỉ, IT đã xóa kubeconfig trên laptop

Nhân viên từng copy kubeconfig chứa client cert sang máy cá nhân khác. Chứng chỉ còn hạn sáu tháng.

**Câu hỏi:** Đã thu hồi quyền chưa?

**Gợi ý:** Chưa chắc. Xóa file local chỉ xóa một bản copy. Cần xác định cert identity, CA trust, RBAC/group, khả năng revoke/rotate và audit, đặc biệt nếu cert nhóm đặc quyền.

### B. OIDC user bị disable nhưng token cũ vẫn thao tác được

IdP đã disable account, một client vẫn dùng access token được cấp trước đó, còn hạn một số phút.

**Câu hỏi:** Đây có nhất thiết là bug của RBAC không?

**Gợi ý:** Không. Token có thể vẫn được xác minh offline đến expiry. Phải xem TTL/issuer/provider cache và cắt quyền RBAC/mapping khi yêu cầu khóa ngay.

### C. Đã xóa RoleBinding nhưng user vẫn list secrets

RoleBinding trong namespace `app` đã xóa, nhưng user thuộc group `platform-admins` có ClusterRoleBinding mạnh.

**Câu hỏi:** Cần kiểm kê gì?

**Gợi ý:** Mọi group/subject, ClusterRoleBinding, cloud role mapping và những credential khác. Authorization là hợp của các nguồn cấp quyền thích hợp.

### D. Kubeconfig từ email chạy helper lạ

Một tệp chỉ chứa `users[].exec.command: /tmp/install-and-login.sh`, không chứa token.

**Câu hỏi:** Có an toàn để chạy `kubectl get pods` bằng context đó không?

**Gợi ý:** Không nên. `kubectl` có thể chạy executable chỉ định trong cấu hình. Phải kiểm tra nguồn file, executable/args/env và API server trước khi sử dụng.

### E. Đổi `current-context` sang production và chạy delete

Một kỹ sư đổi context rồi quên, tiếp tục thực hiện script xóa namespace.

**Câu hỏi:** Biện pháp nào ngoài RBAC giúp hạn chế rủi ro?

**Gợi ý:** Dùng `--kubeconfig`/`--context` explicit, alias rõ, production RBAC least privilege, approval/GitOps/admission, kiểm tra current context trước destructive action.

### F. Rò private key cert nhóm `system:masters`

Một người đề nghị xóa một ClusterRoleBinding rồi kết luận cert bị vô hiệu.

**Câu hỏi:** Vì sao nguy hiểm?

**Gợi ý:** Quyền group đặc biệt vượt RBAC trong cơ chế thông dụng. Cần kích hoạt incident response control-plane/client CA, containment và rotation theo đội platform; không sửa sơ sài.

### G. CI/CD phụ thuộc token của nhân viên

Khi offboarding user, pipeline GitOps ngừng deploy vì dùng credential lấy từ tài khoản cá nhân.

**Câu hỏi:** Kiến trúc nào tốt hơn?

**Gợi ý:** CI identity riêng/federation ngắn hạn, scope RBAC, rotation và owner độc lập với human; cập nhật secret store và kiểm thử canary.

### H. User nhìn thấy `Forbidden` sau login SSO thành công

Người dùng kết luận “token hỏng”. Audit cho thấy username/group đã được xác thực.

**Câu hỏi:** Phân biệt lỗi gì?

**Gợi ý:** 403 ở authorization; so RoleBinding/ClusterRoleBinding, namespace/resource/verb và group mapping. Không đổi token vô hạn.

### I. Tài khoản cloud bị khóa nhưng quyền GitOps còn

User không còn dùng `kubectl` được, nhưng vẫn có quyền approve/merge manifest vào repo production.

**Câu hỏi:** “Thu hồi toàn bộ ảnh hưởng production” đã hoàn thành chưa?

**Gợi ý:** Chưa. Phải xét quyền repo/CI/CD, secrets store và các đường gián tiếp cập nhật cluster.

### J. Điều tra chỉ dựa trên `kubectl auth can-i --list`

Một cluster dùng thêm webhook authorizer; báo cáo chỉ dùng một lần `can-i --list` và tuyên bố đã biết toàn bộ effective permissions.

**Câu hỏi:** Thiếu gì?

**Gợi ý:** Danh sách rule có thể không phản ánh toàn bộ quyết định của authorizer khác. Kiểm tra các hành động nhạy cảm cụ thể và provider/cloud mapping, audit.

### K. Người quản trị chuyển kubeconfig sang máy mới

Kubeconfig chỉ có đường dẫn `client-key: /home/old-user/private.key` nên không chạy được ở máy mới.

**Câu hỏi:** Có nên xuất toàn bộ kubeconfig với `--flatten --raw` vào Slack để sửa?

**Gợi ý:** Không. Cách đó có thể nhúng và phát tán private key. Nên cấp lại credential qua SSO/issuer và chuyển cấu hình bằng kênh được bảo vệ.

### L. Người dùng không có quyền `impersonate`

Chạy `kubectl auth can-i list pods --as=some-user` trả `Forbidden`.

**Câu hỏi:** Có kết luận some-user không có quyền không?

**Gợi ý:** Không. Người gọi bị từ chối quyền impersonation trước khi kiểm tra subject đích; cần kiểm tra qua owner/công cụ phù hợp.

## 15. Câu hỏi tự kiểm tra

1. Kubeconfig có phải đối tượng User tồn tại trên Kubernetes API server không?
2. Bốn nhóm thông tin cốt lõi của kubeconfig là gì?
3. `clusters[].cluster.server` biểu thị gì?
4. `users[].name` có luôn trùng username API server xác thực không?
5. `contexts[].context.namespace` có cấp quyền RBAC không?
6. `current-context` là state trên máy client hay là role server?
7. Khác biệt giữa `--kubeconfig` và biến môi trường `KUBECONFIG`?
8. Khi nhiều kubeconfig có alias trùng nhau, vì sao cần kiểm tra thứ tự merge?
9. Vì sao không dùng file kubeconfig có `exec.command` lạ?
10. `kubectl config view --raw` nguy hiểm thế nào?
11. `kubectl config view --flatten --raw` có thể làm lộ gì?
12. Vì sao quyền file 0600 không đủ để bảo vệ kubeconfig khỏi malware dưới chính user?
13. Đăng nhập SSO thành công có tự cấp quyền cluster-admin không?
14. Authentication và authorization khác nhau ở đâu?
15. `401` và `403` thường gợi ý những lớp lỗi nào?
16. Khi timeout không có HTTP status, vì sao chưa kết luận RBAC?
17. Vì sao user trong RoleBinding phải khớp API server UserInfo thay vì alias kubeconfig?
18. RoleBinding khác ClusterRoleBinding ở phạm vi tác động thế nào?
19. Nếu RoleBinding bị xóa nhưng user còn ClusterRoleBinding, quyền có thể vẫn tồn tại không?
20. Xóa `kubectl config unset users.alias` có revoke token không?
21. Delete local kubeconfig có thu hồi certificate do CA cấp không?
22. Disable IdP account có luôn làm access token cũ hết hiệu lực tức thời không?
23. Vì sao issuer, audience và expiration quan trọng khi xác thực token?
24. Với client certificate, private key là thành phần nhạy cảm gì?
25. Xóa CSR có tự vô hiệu client certificate đã ký không?
26. Group `system:masters` có rủi ro đặc biệt gì?
27. Vì sao không tự đổi client CA khi chỉ đang làm lab?
28. Khi nào OIDC group mapping và cloud IAM role mapping ảnh hưởng truy cập?
29. Token SA projected khác token SA legacy ở những điểm nào?
30. Gỡ RoleBinding của ServiceAccount làm token của nó vô hiệu ngay không?
31. Những bản copy credential nào ngoài kubeconfig laptop cần điều tra?
32. Vì sao CI/CD không nên dùng user token của một nhân viên?
33. Break-glass access nên được giữ/bảo vệ bằng biện pháp nào?
34. Audit event giúp xác định những thông tin gì?
35. Tại sao thiếu log request không chứng minh hoàn toàn không có truy cập?
36. Sau khi thu quyền API, còn những kênh GitOps/CI nào có thể tác động cluster?
37. `kubectl auth can-i` dùng để kiểm tra điều gì?
38. `kubectl auth can-i --as` có yêu cầu quyền đặc biệt của người gọi không?
39. Vì sao Role cấp `get pods` không tự cấp `list pods`?
40. Vì sao khi rotate credential phải kiểm tra pipeline/workload đang dùng nó?
41. Một kubeconfig chỉ có exec plugin, không có token trực tiếp, có hoàn toàn vô hại không?
42. Khi một request bị admission từ chối, có phải do authentication sai không?
43. Vì sao còn một client cert admin khác có thể làm offboarding chưa hoàn tất?
44. Tại sao nên tách kubeconfig dev/staging/prod?
45. Ghi nhận những trường nào trong một access review định kỳ?
46. Khi làm incident response, containment khác credential revocation thế nào?
47. Khi nào cần kiểm tra `client-certificate-data` hoặc `client-key-data` có trong output?
48. Dùng `--insecure-skip-tls-verify` có thể tạo rủi ro gì?
49. Sau khi xóa RoleBinding lab, những tài nguyên nào còn?
50. Khi nào có thể coi việc thu hồi truy cập đã được xác minh đủ theo quy trình?

**Đáp án tóm tắt:**

1. Không; kubeconfig là client config. 2. `clusters`, `users`, `contexts`, `current-context`. 3. Endpoint API server. 4. Không, alias có thể khác principal. 5. Không. 6. State client. 7. Cờ explicit chọn file; biến môi trường có thể chứa nhiều file merge. 8. Alias trùng chịu precedence. 9. Có thể thực thi chương trình tùy ý trên máy. 10–11. In/nhúng credential, cert/private key/token. 12. Malware cùng user vẫn đọc được. 13. Không; RBAC/authorizer riêng. 14. Xác thực identity vs quyết định quyền hành động. 15. Thường 401 authn, 403 authz (có biến thể theo proxy/config). 16. Network/TLS/API availability chưa được loại trừ. 17. RBAC chọn subject server nhìn thấy. 18. RoleBinding thường giới hạn namespace, ClusterRoleBinding có thể cấp phạm vi cluster. 19. Có. 20–21. Không; chỉ sửa local, issuer/CA vẫn tin credential. 22. Không luôn; token offline còn TTL. 23. Giới hạn issuer, bên nhận và thời hạn. 24. Bằng chứng sở hữu identity, phải giữ bí mật. 25. Không mặc nhiên. 26. Superuser/bypass RBAC thông thường. 27. Rủi ro phá control plane. 28. Identity mapping có thể cấp quyền qua group/role khác RBAC trực tiếp. 29. Projected thường ngắn hạn/rotate/audience/binding; legacy có thể dài hạn. 30. Không; quyền vừa gỡ mất nhưng token có thể còn authn. 31. CI secrets, backups, Git history, caches, máy khác và vault. 32. Khó revoke/audit/offboarding, blast radius. 33. Vault, MFA, approval, log/audit, rotation. 34. Requester, verb/resource/ns, thời gian, status theo chính sách audit. 35. Audit có thể thiếu/độ trễ. 36. Git merge, pipeline admin, secrets manager và automation identity. 37. Authorization của thao tác cụ thể. 38. Có, impersonate. 39. Hai verb khác nhau. 40. Tránh outage và phát hiện shared credential. 41. Không; exec plugin/credential paths vẫn nguy hiểm. 42. Không, authn/authz có thể đã pass. 43. Có nhiều nguồn credential/permission. 44. Giảm nhầm context và lộ credential chung. 45. Principal, cluster, grant, privilege, owner, expiry, verification. 46. Containment giảm đường đi; revoke làm credential/quyền không còn hợp lệ. 47. Khi đánh giá rủi ro lộ secret, **không in ra console**. 48. MITM/lộ token. 49. SA/Role vẫn còn; RoleBinding không. 50. Khi issuer/session, RBAC/CA/copies, TTL và audit/verification đã được kiểm tra theo rủi ro, có evidence/owner.

## Tài liệu tham khảo chính thức

- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — cấu trúc, context và cách chọn kubeconfig.
- [Kubernetes: Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/) — quản lý nhiều clusters/users/contexts và chọn context.
- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — OIDC, client certificate, webhook, ServiceAccount và UserInfo.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/ClusterRole, RoleBinding/ClusterRoleBinding, subject và privilege boundaries.
- [Kubernetes: Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/) — cấp/xử lý chứng chỉ; phân biệt cấp cert với revoke cert đã phát hành.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity, projected token và hạn chế token dài hạn.
- [Kubernetes: Authentication with Bootstrap Tokens](https://kubernetes.io/docs/reference/access-authn-authz/bootstrap-tokens/) — token bootstrap node, khác token user/SA thông thường.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — cấu hình audit và quan sát requester/requests.
- [Kubernetes: kubeconfig (v1) API](https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/) — schema clusters/users/contexts và credential fields.
- [Kubectl: kubectl config](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_config/) — lệnh xem và chỉnh context/credential entries trên máy.
- [Kubectl: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — kiểm tra authorization và các giới hạn impersonation.
- [Kubernetes: Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — quyền tối thiểu, escalation và quản lý các subject đặc quyền.

## Kết luận

**Quản lý kubeconfig không đồng nghĩa quản lý quyền và thu hồi truy cập trên Kubernetes.** Kubeconfig chỉ chỉ ra **cluster/context và cách client lấy credential**; API server mới xác thực thành username/groups và authorizer quyết định hành động. Xóa kubeconfig local, xóa alias `users[]`, gỡ RoleBinding, disable IdP account và rotate client CA là **những thao tác ở các lớp khác nhau**. Muốn offboarding hoặc xử lý rò rỉ hiệu quả phải biết **issuer, TTL, bản copy, quyền RBAC/group/cloud mapping, cert đặc quyền và cả GitOps/CI access gián tiếp**. Ưu tiên **SSO/MFA, short-lived credentials, least privilege, tách admin/break-glass với user hằng ngày, TLS verification, audit và quy trình rotation có kiểm soát**. Đặc biệt với cert nhóm `system:masters`, không xem thu RoleBinding là revoke; cần runbook control-plane/certificate trust và kiểm chứng truy cập thật. Trước mọi thao tác quản trị, xác minh **đúng kubeconfig → đúng context/API server → đúng identity → đúng quyền → đúng đối tượng**, và khi thu hồi phải xác minh từ phía issuer/authorization thay vì chỉ dọn file trên máy.
