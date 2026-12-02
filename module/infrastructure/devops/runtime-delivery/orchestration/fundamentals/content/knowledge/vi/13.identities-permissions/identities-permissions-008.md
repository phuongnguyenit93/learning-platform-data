# Quản lý quyền khẩn cấp, thu hồi truy cập và bằng chứng thao tác

## 1. Vì sao cần một cơ chế truy cập khẩn cấp?

Trong vận hành Kubernetes, sự cố có thể đòi hỏi người trực xử lý nhanh hơn quy trình cấp quyền thông thường. Ví dụ, một workload production ngừng phục vụ, node bị cô lập, chứng chỉ sắp hết hạn hoặc một credential bị lộ. Người ứng cứu có thể cần xem trạng thái Pod, đọc log, khôi phục một Deployment, chặn một kết nối hoặc thu hồi một danh tính đang bị lạm dụng.

Nếu không có cơ chế được chuẩn bị trước, đội vận hành dễ dùng tài khoản quản trị chung, chia sẻ kubeconfig, cấp `cluster-admin` tạm thời rồi quên thu hồi, hoặc thực hiện thao tác qua một kênh không ghi lại được ai đã làm gì. Những cách này làm tăng phạm vi ảnh hưởng và khiến việc điều tra sau sự cố khó khăn.

Một cơ chế truy cập khẩn cấp tốt phải đáp ứng bốn yêu cầu:

- **Nhanh:** người có trách nhiệm có thể nhận quyền trong thời gian ngắn khi điều kiện khẩn cấp được xác nhận.
- **Có giới hạn:** quyền chỉ bao phủ namespace, tài nguyên và thao tác cần thiết.
- **Có thời hạn và thu hồi:** quyền tạm thời được loại bỏ sau khi xử lý; phiên và credential bị lộ được xử lý riêng.
- **Có bằng chứng:** danh tính, lý do, phê duyệt, thao tác, kết quả và thời điểm đều có thể được đối chiếu.

Đây là một phần của quản trị danh tính và quyền trong module điều phối workload. Kubernetes cung cấp cơ chế xác thực, RBAC, ServiceAccount và audit; tổ chức cần bổ sung quy trình phê duyệt, quản lý phiên, hệ thống lưu bằng chứng và quy trình ứng cứu.

## 2. Phân biệt quyền thường trực và quyền khẩn cấp

Quyền thường trực được cấp để một người hoặc workload thực hiện công việc lặp lại. Quyền khẩn cấp (*break-glass access*) chỉ được kích hoạt khi có sự cố hoặc tình huống được định nghĩa trước. Quyền khẩn cấp không nên trở thành con đường thuận tiện để bỏ qua kiểm soát thay đổi.

| Đặc điểm | Quyền thường trực | Quyền khẩn cấp |
| --- | --- | --- |
| Mục đích | Công việc hằng ngày theo vai trò | Ứng cứu sự cố hoặc khôi phục dịch vụ |
| Thời hạn | Theo chu kỳ cấp quyền và rà soát | Ngắn, gắn với một incident hoặc nhiệm vụ |
| Phạm vi | Theo trách nhiệm công việc | Chỉ đủ cho thao tác ứng cứu cụ thể |
| Kích hoạt | Theo nhóm và vai trò đã phê duyệt | Có yêu cầu, lý do và phê duyệt hoặc cơ chế khẩn cấp được quy định |
| Theo dõi | Audit định kỳ và giám sát liên tục | Audit chi tiết, cảnh báo và hậu kiểm bắt buộc |
| Kết thúc | Thay đổi vai trò hoặc rời tổ chức | Thu hồi ngay khi nhiệm vụ kết thúc hoặc hết thời hạn |

Không phải mọi sự cố đều cần quyền quản trị cluster. Một người chỉ cần kiểm tra log của `orders-api` trong namespace `production` không nên được cấp quyền sửa mọi tài nguyên trong toàn cluster. Cần bắt đầu từ hành động cần thực hiện, sau đó mới chọn quyền RBAC tương ứng.

## 3. Break-glass và Just-in-Time access

Hai cách tổ chức thường được kết hợp:

- **Break-glass:** cơ chế dự phòng để khôi phục quyền quản trị khi quy trình xác thực hoặc cấp quyền thông thường gặp sự cố. Tài khoản hoặc credential này được bảo vệ nghiêm ngặt, ít sử dụng và mọi lần kích hoạt đều được cảnh báo.
- **Just-in-Time (JIT) access:** cấp quyền trong một khoảng thời gian ngắn sau khi người dùng xác minh danh tính, nêu lý do và đáp ứng điều kiện phê duyệt. Hệ thống tự động thu hồi quyền khi hết thời hạn hoặc nhiệm vụ kết thúc.

JIT thường phù hợp với ứng cứu hằng ngày vì quyền được cấp theo nhiệm vụ. Break-glass là phương án dự phòng khi hệ thống SSO, access broker hoặc quy trình cấp quyền bình thường không hoạt động. Hai cơ chế cần được thiết kế riêng, nhưng cùng dùng danh tính cá nhân, MFA, audit và giới hạn phạm vi.

### 3.1. Quy trình kích hoạt quyền JIT

Một quy trình tham khảo:

1. Người ứng cứu đăng nhập qua IdP/SSO bằng danh tính cá nhân và MFA.
2. Tạo yêu cầu gắn với incident ID, mô tả triệu chứng, namespace, workload và thao tác dự kiến.
3. Người có thẩm quyền hoặc incident commander xác nhận phạm vi và thời hạn.
4. Access broker hoặc automation thêm người dùng vào nhóm IdP phù hợp hoặc tạo RoleBinding tạm thời.
5. Người ứng cứu nhận credential ngắn hạn, truy cập đúng cluster và kiểm tra quyền bằng `kubectl auth can-i`.
6. Thao tác được ghi vào audit log; các lệnh quan trọng và kết quả được liên kết với incident.
7. Khi hoàn tất, hệ thống xóa quyền tạm thời, kết thúc phiên quản trị và ghi nhận thời điểm thu hồi.
8. Người phụ trách hậu kiểm đối chiếu yêu cầu, phê duyệt, audit event và kết quả.

Với sự cố nghiêm trọng, tổ chức có thể cho phép một người trực kích hoạt quyền trong trường hợp không thể chờ phê duyệt. Khi đó phải có điều kiện kích hoạt rõ ràng, cảnh báo ngay lập tức và hậu kiểm độc lập sau sự cố. “Khẩn cấp” không đồng nghĩa với “không cần ghi nhận”.

### 3.2. Kubernetes RBAC không tự hết hạn RoleBinding

RoleBinding và ClusterRoleBinding không có trường TTL tích hợp để tự hết hạn. Việc thêm annotation như `expiresAt` chỉ lưu thông tin; API server không tự xóa binding khi đến thời điểm đó.

Để triển khai JIT, cần một cơ chế bên ngoài có trách nhiệm:

- Tạo RoleBinding khi yêu cầu được duyệt.
- Lưu incident ID, người yêu cầu, người phê duyệt và thời điểm hết hạn.
- Xóa RoleBinding đúng hạn hoặc khi incident đóng.
- Phát hiện và cảnh báo binding hết hạn nhưng chưa bị xóa.
- Xử lý lỗi nếu automation hoặc API server không khả dụng.

Một access broker có thể quản lý thành viên nhóm IdP theo thời hạn; một controller có thể tạo và xóa binding; hoặc một quy trình PAM có thể cấp credential ngắn hạn. Dù dùng cách nào, phải xác minh quyền thực tế sau khi cấp và sau khi thu hồi.

## 4. Thiết kế danh tính cho người ứng cứu

Mỗi người ứng cứu nên dùng danh tính cá nhân được liên kết với hệ thống nhận dạng tổ chức. Không dùng chung một kubeconfig hoặc tài khoản `admin` cho cả đội vì audit sẽ khó xác định người thực hiện.

Một mô hình điển hình gồm:

- **Identity Provider (IdP):** xác thực người dùng, áp dụng MFA và phát token có thời hạn.
- **Nhóm quyền:** biểu diễn vai trò như `incident-observers`, `production-responders` hoặc `cluster-recovery-admins`.
- **Kubernetes authenticator:** xác minh token OIDC, chứng chỉ client hoặc cơ chế xác thực của nền tảng quản lý cluster.
- **RBAC:** ánh xạ user/group đã xác thực sang quyền trên resource và namespace.
- **PAM/access broker:** quản lý yêu cầu, phê duyệt, JIT, credential và phiên quản trị.

Tên nhóm trong IdP cần được ánh xạ nhất quán vào `subjects.kind: Group` của RoleBinding hoặc ClusterRoleBinding. Không nên cấp quyền theo một chuỗi group tùy ý do client tự gửi; nhóm phải đến từ nguồn xác thực đáng tin cậy và được authenticator xác minh.

### 4.1. Dùng credential ngắn hạn

Ưu tiên token OIDC hoặc credential có thời hạn ngắn được cấp sau MFA. Kubeconfig có thể dùng `exec` credential plugin để lấy token từ IdP hoặc access broker khi cần. Tránh lưu client certificate hoặc token quản trị dài hạn trong thư mục cá nhân, repository, ticket hay máy dùng chung.

Token hết hạn giúp giới hạn thời gian sử dụng credential bị đánh cắp, nhưng không thay thế thu hồi quyền RBAC. Ngược lại, xóa RoleBinding không nhất thiết làm token đã phát hành biến mất. Cần quản lý cả hai lớp: xác thực (credential/session) và ủy quyền (RBAC).

### 4.2. Tài khoản break-glass dự phòng

Tài khoản dự phòng cần được bảo vệ tách biệt với danh tính hằng ngày:

- Lưu credential trong PAM hoặc kho bí mật được kiểm soát; nếu cần bản dự phòng ngoại tuyến, phải có quy trình niêm phong và kiểm kê.
- Bắt buộc MFA hoặc cơ chế xác minh mạnh tương đương nếu nền tảng hỗ trợ.
- Chỉ một số người có trách nhiệm được phép kích hoạt.
- Mỗi lần sử dụng phải tạo cảnh báo và incident record.
- Kiểm thử định kỳ khả năng truy cập và khả năng thu hồi; kiểm thử không nên làm lộ credential.
- Sau khi sử dụng, thay credential nếu có nguy cơ bị lộ và kiểm tra các phiên/token liên quan.

Không nên để một kubeconfig `cluster-admin` không thời hạn trên máy cá nhân với lý do “phòng khi khẩn cấp”. Nếu nền tảng không hỗ trợ thu hồi ngay chứng chỉ client, phải có kế hoạch giới hạn thời hạn chứng chỉ và quy trình xử lý khi credential bị mất.

## 5. Chọn quyền tối thiểu cho từng tình huống ứng cứu

Quyền cần cấp phụ thuộc vào mục tiêu. Một số tình huống:

| Tình huống | Quyền có thể cần | Quyền nên tránh nếu không cần |
| --- | --- | --- |
| Quan sát Pod và sự kiện | `get`, `list`, `watch` trên Pod, Deployment, ReplicaSet và Event | `create`, `patch`, `delete` |
| Đọc log container | `get` trên `pods/log` và quyền xem Pod | `pods/exec`, `pods/attach` |
| Khởi động lại một workload | Automation được giới hạn theo tên Deployment hoặc quyền cập nhật đã kiểm soát | `patch` mọi Deployment trong namespace |
| Cô lập một workload ở tầng mạng | Quy trình thay đổi NetworkPolicy được phê duyệt | Quyền sửa mọi NetworkPolicy trong cluster |
| Xử lý sự cố node | Quyền trên tài nguyên node và hệ thống hạ tầng tương ứng | `cluster-admin` không giới hạn |
| Thu hồi credential bị lộ | Quyền trên đúng Secret hoặc secret manager, theo quy trình rotation | Đọc toàn bộ Secret trong namespace/cluster |

Một quyền tưởng như nhỏ vẫn có thể tạo đường truy cập rộng. Ví dụ, quyền tạo Pod hoặc sửa Pod template có thể cho phép tạo container mới mount Secret trong cùng namespace. Quyền `pods/exec` có thể cho phép đọc file, biến môi trường hoặc thực thi lệnh với quyền của container. Quyền `patch` Deployment có thể thay image, command, volume hoặc ServiceAccount. Những quyền này cần được xem là quyền có tác động cao.

Khi có thể, hãy dùng automation đã giới hạn tham số thay vì cấp quyền sửa tài nguyên tổng quát. Ví dụ, một thao tác “restart Deployment `orders-api` trong namespace `production`” có thể được thực hiện bởi workflow kiểm tra đầu vào và ghi audit, thay vì cấp quyền `patch` mọi Deployment cho người trực.

## 6. Ví dụ RBAC cho quyền quan sát khẩn cấp

Giả sử đội ứng cứu cần quan sát Pod, Deployment, ReplicaSet, Event và đọc log trong namespace `production`. Họ chưa cần sửa workload hay mở shell trong container.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: incident-observer
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: incident-4821-observer
  namespace: production
  annotations:
    incident.example.com/id: "INC-4821"
    access.example.com/reason: "Investigate elevated API errors"
subjects:
  - kind: Group
    name: production-responders
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: incident-observer
```

RoleBinding trên cấp quyền cho nhóm `production-responders` trong một namespace. Annotation giúp liên kết binding với incident nhưng không tạo thời hạn tự động. Access broker hoặc quy trình JIT phải xóa binding khi kết thúc.

Ví dụ lệnh kiểm tra và thu hồi:

```bash
# Kiểm tra quyền đọc Pod
kubectl auth can-i list pods \
  --as=alice@example.com \
  -n production

# Kiểm tra quyền đọc log
kubectl auth can-i get pods/log \
  --as=alice@example.com \
  -n production

# Kiểm tra rằng nhóm không có quyền exec
kubectl auth can-i create pods/exec \
  --as=alice@example.com \
  -n production

# Thu hồi binding tạm khi incident kết thúc
kubectl delete rolebinding incident-4821-observer -n production
```

Tên `alice@example.com` chỉ là ví dụ; cách impersonation phụ thuộc authenticator và quyền của người chạy lệnh. Nếu RBAC cấp quyền qua group, cần kiểm tra danh tính thực tế và group claim được authenticator ánh xạ. Việc xóa binding chỉ thu hồi quyền do binding đó cấp; các RoleBinding hoặc ClusterRoleBinding khác vẫn có thể cấp quyền tương tự.

## 7. Quyền cluster-wide và thao tác có tác động cao

Một số thao tác khẩn cấp vượt phạm vi namespace, ví dụ cordon/drain node, kiểm tra hoặc khôi phục tài nguyên cluster-scoped, xử lý StorageClass hay thay đổi cấu hình admission. Những thao tác này có thể cần ClusterRole và ClusterRoleBinding.

RoleBinding có thể tham chiếu một ClusterRole nhưng vẫn giới hạn hiệu lực trong namespace của RoleBinding. Chỉ ClusterRoleBinding mới gắn quyền cluster-wide cho subject. Vì vậy, cần kiểm tra kỹ loại binding trước khi cấp quyền.

Không nên dùng `cluster-admin` cho mọi người trong nhóm ứng cứu. Hãy tách vai trò theo thao tác:

- Observer: đọc trạng thái và log trong namespace.
- Workload responder: thực hiện một số thao tác phục hồi đã xác định.
- Node responder: thao tác node theo quy trình hạ tầng.
- Cluster recovery administrator: quyền rộng hơn, chỉ dùng khi control plane hoặc tài nguyên cluster cần phục hồi.

Nếu bắt buộc dùng `cluster-admin`, hãy gắn quyền với một yêu cầu cụ thể, thời hạn ngắn nhất có thể, MFA, giám sát trực tiếp và hậu kiểm. Quyền cluster-admin có thể đọc hoặc sửa hầu hết tài nguyên, bao gồm Secret và RBAC; nó có thể tạo đường chiếm quyền trên toàn cluster.

## 8. Thu hồi quyền: xử lý cả RBAC lẫn danh tính

Thu hồi truy cập không chỉ là xóa một RoleBinding. Cần xác định nguồn nào đang cấp quyền và credential nào có thể còn hiệu lực.

### 8.1. Thu hồi quyền RBAC

Các bước cơ bản:

1. Xóa RoleBinding hoặc ClusterRoleBinding tạm được tạo cho incident.
2. Gỡ người dùng khỏi nhóm IdP cấp quyền khẩn cấp.
3. Kiểm tra các binding khác có thể cấp cùng quyền qua user, group hoặc ServiceAccount.
4. Kiểm tra quyền hiệu lực bằng `kubectl auth can-i` với principal và namespace tương ứng.
5. Kiểm tra các tài khoản automation hoặc token được tạo trong quá trình ứng cứu.

Ví dụ:

```bash
# Tìm các RoleBinding trong namespace
kubectl get rolebindings -n production

# Xem binding và subject đang được gắn
kubectl describe rolebinding incident-4821-observer -n production

# Xóa binding tạm
kubectl delete rolebinding incident-4821-observer -n production

# Xác minh quyền đã bị loại bỏ (nếu không có binding khác cấp quyền)
kubectl auth can-i list pods \
  --as=alice@example.com \
  -n production
```

Trong cluster lớn, cần truy vấn cả ClusterRoleBinding và RoleBinding ở các namespace liên quan. Xóa một binding không bảo đảm quyền biến mất nếu subject còn được cấp quyền từ nhóm khác hoặc binding khác.

### 8.2. Thu hồi phiên và credential

RBAC kiểm tra quyền ở các request API; nó không phải cơ chế kết thúc mọi phiên đang hoạt động. Một phiên `kubectl exec`, port-forward hoặc kết nối streaming đã thiết lập có thể tiếp tục tồn tại sau khi RoleBinding bị xóa, tùy loại kết nối và cách thành phần xử lý. Cần kết thúc phiên qua bastion/PAM, đóng kết nối quản trị và kiểm tra các phiên còn mở.

Đối với credential:

- **OIDC/SSO token:** vô hiệu hóa phiên hoặc tài khoản tại IdP theo khả năng nền tảng; token đã phát hành có thể vẫn hợp lệ đến khi hết hạn nếu API server không kiểm tra thu hồi trực tuyến.
- **Client certificate:** thu hồi phụ thuộc cơ chế CA và authenticator. Không phải cluster nào cũng có CRL hoặc cơ chế thu hồi từng chứng chỉ; nếu chứng chỉ không thể thu hồi riêng, cần xử lý theo quy trình CA, thay credential và giới hạn thời hạn phát hành.
- **ServiceAccount token:** dùng token ngắn hạn và thu hồi theo cơ chế cấp phát. Xóa hoặc thay ServiceAccount có thể ảnh hưởng workload đang sử dụng; cần phân biệt token của người vận hành với danh tính workload.
- **Cloud/workload identity:** thu hồi quyền IAM/federation ở provider, thay đổi trust policy hoặc rotate credential liên quan.
- **Secret/API key/password:** nếu có khả năng bị lộ trong quá trình ứng cứu, rotate ở hệ thống đích, cập nhật consumer và xác minh credential cũ đã bị vô hiệu.

Thời điểm xóa RBAC, gỡ group, vô hiệu hóa token và đóng phiên nên được ghi riêng. Không nên tuyên bố đã thu hồi hoàn toàn chỉ dựa trên việc xóa RoleBinding.

### 8.3. Xử lý quyền được cấp gián tiếp

Một principal có thể có quyền thông qua nhiều nguồn: group IdP, RoleBinding trực tiếp, ClusterRoleBinding, quyền kế thừa từ nền tảng cloud hoặc quyền impersonation. Khi thu hồi, cần rà soát toàn bộ đường cấp quyền, đặc biệt là quyền `impersonate`, `bind` và `escalate` đối với RBAC. Những verb này có thể cho phép người dùng giả lập danh tính khác hoặc tạo binding có quyền cao hơn nếu không được kiểm soát chặt.

## 9. Kubernetes Audit: ghi lại ai đã làm gì

Kubernetes API server hỗ trợ audit để ghi lại các request đi qua API. Audit event có thể chứa:

- Danh tính người gọi, nhóm và thông tin impersonation nếu có.
- Thời điểm và giai đoạn xử lý request.
- Verb, API group, resource, subresource, namespace và tên đối tượng.
- Địa chỉ nguồn và user agent.
- Mã phản hồi và trạng thái request.
- Một số annotation do authenticator hoặc admission plugin bổ sung.

Audit giúp trả lời ai đã gọi API, gọi tài nguyên nào, bằng hành động gì và kết quả ra sao. Nó không mặc nhiên ghi được mọi thao tác bên trong ứng dụng hoặc mọi câu lệnh được nhập trong một phiên shell.

### 9.1. Audit level

Audit policy chọn mức ghi chi tiết cho từng nhóm request:

| Level | Nội dung ghi | Lưu ý |
| --- | --- | --- |
| `None` | Không tạo audit event | Không dùng cho hành động nhạy cảm cần truy vết |
| `Metadata` | Thông tin request và đối tượng, không ghi body request/response | Thường phù hợp để theo dõi Secret mà không sao chép giá trị Secret vào audit log |
| `Request` | Metadata và request body | Có thể ghi dữ liệu nhạy cảm nếu request chứa Secret hoặc cấu hình credential |
| `RequestResponse` | Metadata, request body và response body | Rủi ro cao nhất đối với tài nguyên nhạy cảm; cần chọn rất cẩn thận |

Với Secret, thường nên ưu tiên `Metadata`. Nếu ghi request hoặc response body, log có thể chứa giá trị credential. Audit log phải được bảo vệ như một kho dữ liệu nhạy cảm.

### 9.2. Ví dụ audit policy cho thao tác nhạy cảm

Ví dụ rút gọn dưới đây minh họa việc ghi metadata cho thao tác với Secret và các subresource tương tác với Pod:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  - level: Metadata
    resources:
      - group: ""
        resources:
          - "pods/exec"
          - "pods/attach"
          - "pods/portforward"
  - level: Metadata
    resources:
      - group: "rbac.authorization.k8s.io"
        resources:
          - "roles"
          - "rolebindings"
          - "clusterroles"
          - "clusterrolebindings"
  - level: Metadata
```

Đây là ví dụ chính sách, chưa phải cấu hình production hoàn chỉnh. Audit policy thực tế cần được thiết kế cùng thứ tự rule, loại trừ request không cần ghi và mức log phù hợp cho từng resource. API server dùng rule khớp đầu tiên; một rule tổng quát đặt trước có thể làm các rule chi tiết phía sau không được áp dụng. Trên dịch vụ Kubernetes managed, việc cấu hình audit có thể được thực hiện qua control plane settings hoặc audit integration của nhà cung cấp.

### 9.3. Giới hạn của audit với phiên exec

Audit có thể ghi request mở `pods/exec`, `pods/attach` hoặc `pods/portforward`, gồm danh tính, Pod, namespace và metadata của request. Tuy nhiên, khi một phiên shell tương tác đã được thiết lập, audit log của Kubernetes không phải bản ghi từng phím hoặc từng lệnh được nhập bên trong phiên đó.

Nếu cần bằng chứng về câu lệnh thực thi, hãy dùng bastion/PAM có session recording, terminal recording hoặc cơ chế ghi nhận lệnh trong môi trường được quản lý. Cần thông báo và quản trị quyền truy cập bản ghi phiên vì chúng cũng có thể chứa dữ liệu nhạy cảm.

## 10. Bảo toàn bằng chứng thao tác

Bằng chứng sự cố cần đủ để tái dựng chuỗi sự kiện mà không làm lộ thêm credential. Không nên chỉ dựa vào ảnh chụp màn hình hoặc lời kể của người ứng cứu.

Các nhóm bằng chứng nên thu thập:

1. **Danh tính:** user, group, ServiceAccount, phương thức xác thực, MFA và nguồn cấp quyền.
2. **Phê duyệt:** incident ID, lý do, người yêu cầu, người phê duyệt, phạm vi và thời hạn.
3. **Audit event:** request, resource, verb, namespace, tên đối tượng, source IP, user agent, response code và timestamp.
4. **Trạng thái cluster:** manifest, Pod condition, Deployment/ReplicaSet revision, Event và trạng thái node tại thời điểm liên quan.
5. **Log ứng dụng và hệ thống:** log container, control plane, node, gateway, IdP và secret manager nếu liên quan.
6. **Phiên quản trị:** bản ghi bastion/PAM hoặc terminal nếu đã dùng `exec`, SSH hay công cụ quản trị ngoài Kubernetes.
7. **Kết quả:** thay đổi đã thực hiện, trạng thái dịch vụ trước/sau, quyền đã thu hồi và credential đã rotate.

### 10.1. Bảo vệ tính toàn vẹn và thời gian

- Đồng bộ thời gian giữa control plane, node, IdP, bastion và hệ thống log bằng nguồn thời gian tin cậy.
- Lưu audit log ở nơi tách biệt với cluster bị ứng cứu; người ứng cứu không nên có quyền sửa hoặc xóa bằng chứng của chính mình.
- Dùng storage có kiểm soát truy cập, retention và khả năng chống sửa đổi theo chính sách tổ chức.
- Ghi checksum hoặc dùng cơ chế integrity của nền tảng khi xuất gói bằng chứng.
- Lưu lại thời điểm thu thập, người thu thập, nguồn và thao tác biến đổi dữ liệu.
- Giới hạn quyền truy cập bằng chứng vì log, manifest hoặc session recording có thể chứa thông tin nhạy cảm.

Kubernetes Event hữu ích để hiểu trạng thái gần đây nhưng có thể bị giới hạn thời gian lưu và không thay thế audit log. Pod log cũng có thể bị mất khi Pod hoặc node bị xóa nếu chưa được chuyển tới hệ thống log tập trung.

### 10.2. Thu thập trạng thái mà không làm thay đổi hiện trường

Khi cần điều tra, ưu tiên truy vấn read-only và xuất dữ liệu về kho bằng chứng được kiểm soát. Ví dụ:

```bash
# Ghi lại thời điểm và danh tính hiện tại
date -u
kubectl auth whoami

# Thu thập trạng thái workload
kubectl get pods -n production -o wide
kubectl get deployments,replicasets -n production -o yaml
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Thu thập log của container được chỉ định
kubectl logs <pod-name> -n production -c <container-name> --timestamps

# Thu thập thông tin revision của Deployment
kubectl rollout history deployment/orders-api -n production
```

Các lệnh trên có thể trả về cấu hình hoặc log chứa dữ liệu nhạy cảm; cần lọc và bảo vệ output trước khi chia sẻ. Không dùng `kubectl get secrets -o yaml` để tạo gói bằng chứng thông thường. Nếu Secret là đối tượng liên quan trực tiếp, ghi metadata và audit event trước; chỉ truy cập giá trị khi điều tra được phê duyệt và có biện pháp bảo vệ tương ứng.

## 11. Quy trình ứng cứu từ kích hoạt đến hậu kiểm

Một quy trình nhất quán giúp người ứng cứu thao tác nhanh và giúp nhóm khác có thể tái dựng sự kiện:

```mermaid
flowchart TD
    A[Phát hiện sự cố] --> B[Tạo incident và xác định phạm vi]
    B --> C[Xác thực cá nhân và MFA]
    C --> D[Yêu cầu JIT / break-glass]
    D --> E[Phê duyệt hoặc kích hoạt theo quy tắc khẩn cấp]
    E --> F[Cấp quyền hẹp và credential ngắn hạn]
    F --> G[Kiểm tra quyền và thực hiện thao tác]
    G --> H[Thu thập audit, log và trạng thái]
    H --> I[Khôi phục dịch vụ và xác minh]
    I --> J[Thu hồi RBAC, credential và phiên]
    J --> K[Hậu kiểm, đối chiếu bằng chứng và cải tiến]
```

### 11.1. Trước khi thao tác

- Xác nhận incident ID, người chỉ huy sự cố và mức độ ảnh hưởng.
- Ghi rõ cluster, namespace, workload và hành động cần thiết.
- Xác minh danh tính cá nhân, MFA và nguồn cấp credential.
- Kiểm tra quyền hiện có để tránh cấp trùng hoặc vượt phạm vi.
- Tạo điểm lưu bằng chứng và xác nhận audit/log đang được thu thập.

### 11.2. Trong khi thao tác

- Dùng quyền thấp nhất đáp ứng mục tiêu; nâng quyền theo từng bước nếu cần.
- Ưu tiên lệnh read-only để chẩn đoán trước khi sửa.
- Thực hiện một thay đổi có kiểm soát mỗi lần và ghi lại lý do, lệnh hoặc workflow, kết quả.
- Tránh xóa Pod, PVC, Secret hoặc Event trước khi xác định ảnh hưởng tới dữ liệu và bằng chứng.
- Nếu cần `exec`, SSH hoặc thao tác trực tiếp trên node, dùng kênh có ghi nhận phiên.
- Nếu phát hiện credential bị lộ, chuyển sang quy trình cô lập và rotation; không đưa giá trị credential vào ticket hoặc log.

### 11.3. Sau khi thao tác

- Xác minh SLO, trạng thái Pod, Endpoint, node và metric ứng dụng.
- Xóa RoleBinding/ClusterRoleBinding tạm và gỡ group JIT.
- Đóng phiên quản trị, vô hiệu hóa token/credential theo khả năng của hệ thống.
- Rotate credential đã bị lộ hoặc có nguy cơ bị lộ.
- Lưu bằng chứng, kết quả, thời điểm thu hồi và các ngoại lệ.
- Thực hiện hậu kiểm độc lập, xác định nguyên nhân gốc và cập nhật runbook.

## 12. Ví dụ tình huống: xử lý quyền truy cập bất thường

Giả sử hệ thống cảnh báo phát hiện một ServiceAccount trong namespace `production` đọc nhiều Secret ngoài dự kiến. Đội ứng cứu cần xác định phạm vi, ngăn truy cập tiếp và bảo toàn bằng chứng.

Một trình tự xử lý có thể là:

1. Tạo incident và ghi thời điểm phát hiện.
2. Tìm audit event của các request `get`, `list`, `watch` trên Secret; xác định user/ServiceAccount, namespace, source IP, user agent và response code.
3. Kiểm tra RoleBinding, ClusterRoleBinding và group liên quan để tìm nguồn cấp quyền.
4. Nếu hoạt động còn tiếp diễn, cô lập workload hoặc thu hồi binding/credential theo kế hoạch được phê duyệt; tránh xóa Pod trước khi thu thập trạng thái cần thiết nếu không làm tăng rủi ro.
5. Kiểm tra các Secret có khả năng bị đọc và rotate credential ở hệ thống đích. Không chỉ thay Base64 hoặc tạo lại object nếu credential gốc vẫn còn hợp lệ.
6. Kiểm tra log ứng dụng, kết nối tới dịch vụ đích và audit của secret manager để xác định credential có được sử dụng hay không.
7. Xóa quyền không cần thiết, kết thúc phiên, xác minh quyền còn lại và lưu gói bằng chứng.
8. Hậu kiểm xem nguyên nhân là RBAC quá rộng, ServiceAccount dùng chung, quyền tạo Pod, node bị xâm nhập hay credential bị đánh cắp.

Trong tình huống này, xóa quyền `get secrets` có thể ngăn các request API tiếp theo từ principal đó, nhưng không thu hồi credential đã đọc trước đó. Credential phải được rotate hoặc vô hiệu hóa ở hệ thống đích. Nếu principal còn quyền tạo Pod hoặc sửa workload, cần đánh giá cả đường truy cập gián tiếp tới Secret.

## 13. Rà soát và diễn tập quyền khẩn cấp

Quyền khẩn cấp chỉ đáng tin cậy khi đã được kiểm thử. Nên diễn tập theo lịch và sau các thay đổi lớn về IdP, RBAC, control plane hoặc công cụ PAM.

Nội dung rà soát:

- Danh sách người được phép kích hoạt break-glass có còn chính xác không?
- MFA, credential dự phòng và quy trình phục hồi có hoạt động khi IdP chính gặp sự cố không?
- Role/ClusterRole có đúng phạm vi và không chứa quyền thừa không?
- JIT binding có được xóa đúng hạn? Có cảnh báo khi quá hạn không?
- Audit log có ghi đủ metadata và được chuyển ra ngoài cluster không?
- Phiên exec/SSH có được ghi nhận qua PAM hoặc bastion không?
- Người ứng cứu có thể kiểm tra quyền trước và sau thao tác không?
- Bằng chứng có thể truy xuất, xác minh tính toàn vẹn và đáp ứng thời gian lưu giữ không?
- Quy trình rotate credential có thể hoàn thành mà không gây downtime không?

Nên rà soát định kỳ các quyền `cluster-admin`, `impersonate`, `bind`, `escalate`, quyền tạo/sửa Pod và quyền đọc Secret. Đây là những quyền có thể tạo ảnh hưởng vượt xa một thao tác quan sát thông thường.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng tài khoản admin chung | Không xác định được người thực hiện | Danh tính cá nhân, MFA và audit theo người dùng |
| Cấp `cluster-admin` cho cả nhóm trực | Phạm vi ảnh hưởng quá rộng | Tách vai trò và cấp JIT theo thao tác |
| Nghĩ RoleBinding tự hết hạn | Quyền tạm vẫn còn sau incident | Automation phải xóa binding và cảnh báo khi quá hạn |
| Chỉ xóa RoleBinding rồi kết luận đã thu hồi | Token hoặc phiên đã mở có thể còn hiệu lực | Thu hồi cả RBAC, identity session, credential và phiên |
| Chỉ dựa vào Kubernetes Events | Bằng chứng có thể thiếu hoặc đã hết hạn | Dùng audit log, log tập trung và session recording |
| Ghi RequestResponse cho mọi Secret | Audit log có thể chứa credential | Dùng Metadata cho Secret và bảo vệ log |
| Cho rằng audit ghi từng lệnh trong exec | Không có bằng chứng về lệnh tương tác | Dùng PAM/bastion session recording |
| Cấp `pods/exec` để “chẩn đoán cho nhanh” | Có thể đọc dữ liệu và credential trong container | Dùng log/metrics trước, exec qua quy trình đặc biệt |
| Xóa Pod hoặc PVC trước khi bảo toàn dữ liệu | Mất trạng thái và dữ liệu điều tra | Thu thập bằng chứng trước, đánh giá tác động rồi mới thay đổi |
| Không rotate credential đã bị đọc | Kẻ tấn công vẫn dùng được credential cũ | Vô hiệu hóa hoặc rotate ở hệ thống đích |

## 15. Câu hỏi tự kiểm tra

1. Break-glass khác quyền thường trực và JIT access như thế nào?
2. Vì sao RoleBinding không tự hết hạn dù có annotation ghi `expiresAt`?
3. Vì sao cần quản lý cả RBAC, credential và phiên truy cập khi thu hồi quyền?
4. Quyền tạo Pod, sửa Deployment và `pods/exec` có thể tạo rủi ro gián tiếp nào đối với Secret?
5. RoleBinding tham chiếu ClusterRole có cấp quyền cluster-wide không? Khi nào cần ClusterRoleBinding?
6. Audit level `Metadata` khác `Request` và `RequestResponse` ở mức dữ liệu nào?
7. Vì sao audit log của `pods/exec` không đủ để biết mọi lệnh đã nhập trong shell tương tác?
8. Bằng chứng nào cần được thu thập để tái dựng một lần kích hoạt quyền khẩn cấp?
9. Nếu Secret đã bị đọc, vì sao xóa quyền RBAC chưa đủ để xử lý sự cố?

Quản lý quyền khẩn cấp cần kết hợp danh tính cá nhân, xác minh mạnh, cấp quyền ngắn hạn, phạm vi RBAC tối thiểu, thu hồi cả quyền lẫn phiên và lưu bằng chứng có thể kiểm chứng. Khi quy trình đã được chuẩn bị và diễn tập, đội vận hành có thể xử lý sự cố nhanh mà vẫn giữ được khả năng kiểm soát và giải trình sau đó.
