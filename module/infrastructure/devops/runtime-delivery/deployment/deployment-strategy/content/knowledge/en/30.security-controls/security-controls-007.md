# Thiết lập thời hạn, giám sát và hậu kiểm khi sử dụng quyền ngoại lệ

## 1. Vì sao quyền ngoại lệ cần thời hạn và hậu kiểm?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Những hoạt động này đôi khi cần quyền cao hơn quyền vận hành thường ngày: thay đổi traffic routing, cập nhật production workload, đọc secret để khôi phục dịch vụ, sửa policy mạng hoặc can thiệp vào controller khi release gặp sự cố.

Quyền ngoại lệ là quyền truy cập hoặc hành động được cho phép tạm thời ngoài baseline thông thường để xử lý một nhu cầu cụ thể. Ví dụ: kỹ sư trực ca cần quyền cập nhật một Deployment trong namespace production trong 45 phút; pipeline cần quyền promote một image đã được phê duyệt; nhóm ứng phó sự cố cần quyền đọc log có dữ liệu nhạy cảm; hoặc một release cần ngoại lệ có kiểm soát đối với maintenance window.

Nếu quyền ngoại lệ không có ngày hết hạn, phạm vi rõ ràng và người chịu trách nhiệm, quyền tạm thời dễ trở thành quyền thường trực. Nếu không giám sát, tổ chức khó biết quyền đó đã được dùng vào việc gì. Nếu không hậu kiểm, quyền có thể còn sót, hành động không được ghi nhận hoặc một ngoại lệ không phù hợp bị lặp lại ở lần release sau.

Một quy trình tốt phải xác định được: ai được cấp quyền, vì sao cần, được làm gì, trên tài nguyên nào, trong bao lâu, ai phê duyệt, hành động nào cần giám sát, cách thu hồi và cách xác minh sau khi kết thúc.

Sau bài học, bạn có thể:

- Phân biệt quyền thường trực, quyền ngoại lệ và quyền break-glass.
- Đánh giá rủi ro và xác định phạm vi quyền tối thiểu.
- Thiết lập thời điểm bắt đầu, thời hạn tối đa và tự động thu hồi.
- Thiết kế quy trình yêu cầu, phê duyệt, cấp và gia hạn quyền.
- Giám sát hoạt động của danh tính con người, service account và pipeline.
- Gắn ngoại lệ với release ID, incident ID, change record và audit trail.
- Xử lý quyền ngoại lệ trong Kubernetes và cloud IAM.
- Hậu kiểm, xác minh thu hồi và cải thiện baseline sau sự cố.

## 2. Quyền ngoại lệ là gì?

Quyền ngoại lệ là một quyền hoặc một điều kiện cho phép vượt khỏi cấu hình quyền thông thường trong phạm vi và thời gian đã được phê duyệt. Nó có thể là quyền truy cập bổ sung, một hành động quản trị được mở tạm thời hoặc một ngoại lệ đối với policy kiểm soát release.

Ví dụ:

- Một kỹ sư được cấp quyền patch một Deployment production trong một incident.
- Một operator được phép đọc một secret cụ thể để xác minh cấu hình lỗi.
- Một pipeline được cấp quyền thay đổi traffic weight cho Canary trong release window.
- Một nhóm được phép mở tạm một rule mạng để kiểm tra kết nối giữa hai service.
- Một release khẩn cấp được phép tiếp tục ngoài change window thông thường sau khi có approval và guardrail bổ sung.

Quyền ngoại lệ không đồng nghĩa với bỏ kiểm soát. Ngoại lệ cần có lý do, chủ sở hữu, phạm vi, thời hạn, biện pháp giảm thiểu và bằng chứng hậu kiểm.

### 2.1. Phân biệt ba loại quyền

| Loại quyền | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Quyền thường trực | Được cấp theo vai trò và nhu cầu công việc ổn định | Read-only xem trạng thái workload trong namespace |
| Quyền ngoại lệ có thời hạn | Mở rộng quyền cho mục tiêu cụ thể và khoảng thời gian giới hạn | Patch một Deployment trong 45 phút |
| Break-glass | Quyền khẩn cấp dùng khi quy trình thường không đáp ứng RTO hoặc có sự cố nghiêm trọng | Truy cập quản trị khẩn cấp khi identity provider chính gặp lỗi |

Break-glass là một trường hợp đặc biệt của quyền ngoại lệ, thường có mức quyền cao và quy trình sử dụng nghiêm ngặt hơn. Nó không nên trở thành đường truy cập tiện lợi để tránh approval thường lệ.

### 2.2. Ngoại lệ quyền và ngoại lệ policy

Cần phân biệt:
- **Ngoại lệ quyền truy cập:** cho phép một danh tính thực hiện hành động vốn không có trong role hiện tại.
- **Ngoại lệ policy:** cho phép một release hoặc tài nguyên tạm thời không đáp ứng một quy tắc baseline, ví dụ release ngoài maintenance window hoặc tạm chấp nhận một finding có kiểm soát.
- **Ngoại lệ quy trình:** cho phép thay đổi thứ tự hoặc rút gọn một bước phê duyệt trong tình huống khẩn cấp.

Ba loại có thể xuất hiện cùng lúc nhưng cần được ghi nhận riêng. Việc cấp quyền deploy không tự động phê duyệt việc bỏ qua security scan; việc có policy exception cũng không tự cấp quyền quản trị cluster.

## 3. Nguyên tắc quản trị quyền ngoại lệ

### 3.1. Least privilege

Chỉ cấp các action cần thiết cho mục tiêu cụ thể. Nếu cần restart một workload, không cấp quyền quản trị toàn cluster. Nếu cần đọc một secret, giới hạn đúng secret và đúng namespace. Nếu cần đổi traffic weight, không cấp quyền sửa database hoặc IAM.

### 3.2. Just-in-time access

Cấp quyền khi có nhu cầu, sau khi yêu cầu được phê duyệt và ngay trước thời điểm thực hiện. Khi hết thời hạn hoặc hoàn tất công việc, quyền phải được thu hồi. JIT giúp giảm thời gian một danh tính có khả năng thực hiện hành động nhạy cảm.

### 3.3. Time-bound by default

Mọi quyền ngoại lệ phải có thời điểm hết hạn. Không dùng trạng thái “đến khi có thông báo mới” hoặc ngày hết hạn bỏ trống. Thời hạn tối đa phụ thuộc mức rủi ro và policy tổ chức.

### 3.4. Scope-bound

Gắn quyền với resource, environment, namespace, cluster, account/project, action và release/incident cụ thể. Tránh wildcard nếu không có lý do được phê duyệt.

### 3.5. Separation of duties

Người yêu cầu không nên tự phê duyệt ngoại lệ rủi ro cao. Người phê duyệt phải có đủ ngữ cảnh để đánh giá tác động. Với break-glass, có thể dùng cơ chế hậu phê duyệt khi tình huống khẩn cấp không thể chờ, nhưng phải có người review độc lập ngay sau đó.

### 3.6. Auditability

Ghi lại danh tính, thời gian, lý do, phạm vi, approval, hành động thực tế, kết quả và thời điểm thu hồi. Audit log cần chống sửa đổi theo policy lưu trữ của tổ chức.

## 4. Khi nào nên yêu cầu quyền ngoại lệ?

Chỉ yêu cầu khi quyền thường trực không đáp ứng một công việc cụ thể và không có phương án an toàn hơn với quyền thấp hơn.

Các tình huống thường gặp trong deployment:

- Rollout bị kẹt và cần can thiệp vào controller hoặc traffic route.
- Production incident yêu cầu restart, rollback hoặc scale workload.
- Cần đọc một secret cụ thể để điều tra lỗi xác thực.
- Cần thay đổi tạm thời security group, network policy hoặc firewall.
- Release khẩn cấp phải thực hiện ngoài change window.
- Cần chạy một migration hoặc reconciliation có quyền cao trong thời gian ngắn.

Không nên dùng quyền ngoại lệ để:
- Tránh quy trình review code hoặc approval thông thường.
- Chạy thử lệnh chưa rõ tác động trên production.
- Dùng chung một tài khoản admin cho nhiều người.
- Giữ quyền quản trị để “phòng khi cần”.
- Vượt qua guardrail bảo mật mà không có phân tích rủi ro và biện pháp bù đắp.

### 4.1. Kiểm tra trước khi yêu cầu

Trước khi mở ngoại lệ, xác định:
1. Công việc cụ thể cần hoàn thành.
2. Quyền hiện tại còn thiếu action nào.
3. Resource nào bị tác động.
4. Có thể dùng role có sẵn hoặc automation an toàn hơn không.
5. Tác động nếu hành động sai hoặc credential bị lộ.
6. Cách quan sát và xác minh kết quả.
7. Thời điểm phải kết thúc và thu hồi quyền.

## 5. Phân loại mức rủi ro và thời hạn

Thời hạn phải phù hợp với phạm vi quyền, môi trường và mức độ ảnh hưởng. Không có một duration đúng cho mọi tổ chức; policy nên quy định maximum duration theo risk tier và yêu cầu phê duyệt tương ứng.

| Mức rủi ro | Ví dụ | Kiểm soát tối thiểu | Cách xác định thời hạn |
| --- | --- | --- | --- |
| Thấp | Read-only xem metrics của một namespace | Ticket, scope hẹp, audit | Đủ cho phiên điều tra hoặc ca trực |
| Trung bình | Restart hoặc scale một workload production | Approval, JIT, audit và health check | Theo cửa sổ change/incident đã định |
| Cao | Sửa traffic routing, network policy hoặc secret access | Hai bên review, MFA, monitoring tăng cường | Ngắn nhất đủ hoàn tất thao tác |
| Rất cao | Admin cluster/account hoặc break-glass | Strong auth, dual control khi khả thi, alert tức thời, hậu kiểm bắt buộc | Thời hạn rất ngắn theo emergency policy |

Mức rủi ro không chỉ phụ thuộc tên role. Một quyền read-only có thể rủi ro cao nếu đọc được secret, dữ liệu cá nhân hoặc log nhạy cảm. Một quyền deploy có thể rất rộng nếu cho phép thay mọi image và cấu hình trong production.

## 6. Ghi nhận yêu cầu ngoại lệ

Mỗi yêu cầu cần một record có cấu trúc để có thể review và tự động hóa.

### 6.1. Trường thông tin bắt buộc

| Trường | Ý nghĩa |
| --- | --- |
| Exception ID | Định danh duy nhất |
| Requester | Người hoặc workload yêu cầu |
| Approver | Người phê duyệt và vai trò |
| Business reason | Lý do và kết quả cần đạt |
| Incident/change/release ID | Liên kết công việc cụ thể |
| Principal | User, group, service account hoặc pipeline identity |
| Resource scope | Cluster, namespace, project, account, service hoặc secret |
| Allowed actions | Action được phép |
| Denied actions | Action bị cấm nếu cần diễn đạt rõ |
| Start time | Thời điểm bắt đầu hiệu lực |
| Expiry time | Thời điểm hết hạn tuyệt đối |
| Maximum duration | Giới hạn thời lượng theo policy |
| Risk tier | Mức rủi ro |
| Compensating controls | Guardrail bổ sung |
| Monitoring plan | Event và alert cần theo dõi |
| Revocation method | Cách thu hồi và người chịu trách nhiệm |
| Post-review owner | Người thực hiện hậu kiểm |

### 6.2. Lý do phải có thời điểm tuyệt đối

Thời hạn dạng “trong 60 phút” dễ gây nhầm khi ticket được phê duyệt nhưng quyền chỉ được cấp sau đó. Ghi cả thời điểm bắt đầu và hết hạn theo UTC hoặc timezone được thống nhất. Khi hệ thống cấp quyền, lưu thời gian thực tế và expiry thực tế để đối chiếu.

### 6.3. Liên kết với release và incident

Nếu ngoại lệ phục vụ một release, gắn release ID, artifact digest, environment và change record. Nếu phục vụ incident, gắn incident ID, severity, commander và runbook. Liên kết giúp hậu kiểm biết quyền được dùng trong bối cảnh nào.

## 7. Thiết kế thời hạn và tự động thu hồi

### 7.1. Expiry là thuộc tính bắt buộc

Không tạo ngoại lệ nếu thiếu expiry. Nếu hệ thống cấp quyền không hỗ trợ thời hạn trực tiếp, phải có automation hoặc quy trình quản lý bên ngoài để thu hồi đúng hạn. Cần kiểm thử đường đi cấp và thu hồi trước khi đưa vào production.

### 7.2. Thời hạn bắt đầu khi nào?

Phân biệt:
- Requested at: lúc gửi yêu cầu.
- Approved at: lúc phê duyệt.
- Granted at: lúc quyền thực sự có hiệu lực.
- Expires at: lúc quyền hết hiệu lực.

Tính duration từ thời điểm grant hoặc theo policy được định nghĩa rõ, không suy ra từ thời điểm requester mở ticket.

### 7.3. Thu hồi tự động

Một expiry controller hoặc access workflow có thể:
- Đọc exception record đã được phê duyệt.
- Cấp role/binding đúng scope.
- Ghi thời gian grant.
- Lên lịch thu hồi tại expiry.
- Gửi cảnh báo trước khi hết hạn.
- Thu hồi binding, group membership hoặc credential theo cơ chế của nền tảng.
- Xác minh quyền đã mất hiệu lực.
- Ghi kết quả vào audit record.

Nếu automation lỗi, phải phát cảnh báo và chuyển sang quy trình thu hồi thủ công có owner. Không giả định job đã chạy chỉ vì ticket có trạng thái expired.

### 7.4. Không dựa vào việc xóa một đối tượng duy nhất

Quyền hiệu lực có thể đến từ nhiều nguồn: group membership, inherited role, direct binding, cloud policy, cached token hoặc credential riêng. Thu hồi một RoleBinding chưa chắc loại bỏ quyền nếu danh tính vẫn nhận role tương đương từ group khác. Cần kiểm tra effective permissions sau khi thu hồi.

### 7.5. Token và session còn hiệu lực

Một số token hoặc session đã phát hành có thể tiếp tục hợp lệ đến khi hết TTL dù role assignment đã bị gỡ. Cơ chế thu hồi phụ thuộc nền tảng và loại credential. Thiết kế thời hạn token ngắn, session revocation hoặc credential rotation khi cần; kiểm thử behavior thực tế thay vì mặc định rằng xóa binding sẽ vô hiệu hóa mọi session ngay lập tức.

## 8. Gia hạn ngoại lệ

Gia hạn là một quyết định mới, không phải hành động mặc định khi công việc kéo dài.

Trước khi gia hạn:
1. Nêu lý do công việc chưa hoàn tất.
2. Xác minh ngoại lệ đã được dùng đúng phạm vi.
3. Kiểm tra log và cảnh báo trong thời gian vừa qua.
4. Đánh giá liệu quyền hiện tại còn cần thiết không.
5. Thu hẹp scope nếu có thể.
6. Đặt expiry mới và ghi người phê duyệt.
7. Gửi thông báo cho owner và người giám sát.

Không tự động gia hạn chỉ vì có hoạt động gần thời điểm hết hạn. Nếu cần nhiều phiên thao tác định kỳ, thiết kế role chuẩn hoặc workflow JIT có thời hạn ngắn cho từng phiên.

## 9. Break-glass và truy cập khẩn cấp

Break-glass dùng khi quyền thường hoặc hệ thống phê duyệt thông thường không thể đáp ứng nhu cầu phục hồi trong RTO. Vì quyền này thường rộng, phải có kiểm soát riêng.

### 9.1. Điều kiện kích hoạt

- Có incident nghiêm trọng hoặc tình huống được emergency policy định nghĩa.
- Có người chịu trách nhiệm điều phối.
- Có lý do, phạm vi và hành động dự kiến.
- Có strong authentication và alert.
- Có record để hậu kiểm ngay sau khi hệ thống ổn định.

### 9.2. Credential khẩn cấp

Credential break-glass phải được lưu trong vault hoặc cơ chế quản lý an toàn, có kiểm soát truy cập và rotation. Không chia sẻ mật khẩu admin qua chat hoặc tài liệu. Mỗi lần sử dụng phải tạo alert và ghi nhận người sử dụng, thời gian, lý do.

Nếu có thể, dùng tài khoản cá nhân được nâng quyền tạm thời thay vì một tài khoản dùng chung. Nếu bắt buộc có tài khoản khẩn cấp dùng chung do hạn chế nền tảng, cần cơ chế checkout/approval, audit và rotation ngay sau phiên sử dụng.

### 9.3. Hậu kiểm sau break-glass

Ngay khi kết thúc:
- Thu hồi hoặc disable quyền/credential.
- Rotate secret hoặc credential có nguy cơ bị lộ.
- Xác minh không có binding hoặc policy tạm còn sót.
- Review toàn bộ hành động đã thực hiện.
- Kiểm tra thay đổi production và dấu hiệu persistence.
- Ghi lại lý do quy trình thường không đáp ứng.
- Tạo remediation để giảm nhu cầu dùng break-glass trong tương lai.

## 10. Giám sát trong thời gian quyền ngoại lệ có hiệu lực

Giám sát phải bám theo danh tính, resource, action, thời gian và mục tiêu ngoại lệ. Chỉ bật audit log nhưng không có alert hoặc người review sẽ không đủ cho quyền rủi ro cao.

### 10.1. Những sự kiện cần ghi nhận

- Grant, deny, approval, renewal và revoke.
- Đăng nhập, MFA, session start/end và credential use.
- API call hoặc lệnh quản trị.
- Thay đổi role, group, RoleBinding, ClusterRoleBinding hoặc IAM policy.
- Đọc secret, thay network rule, cập nhật workload và traffic route.
- Thay đổi image, command, replica, service account hoặc admission policy.
- Tạo token, key, credential hoặc service account mới.
- Hành động ngoài resource scope hoặc sau expiry.
- Lỗi automation thu hồi và quyền còn tồn tại.

### 10.2. Alert cần thiết

| Tín hiệu | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| Quyền được cấp ngoài approval | Workflow hoặc policy có thể bị bypass | Xác minh requester và revoke nếu không hợp lệ |
| Action ngoài scope | Quyền đang bị dùng sai mục tiêu | Alert owner, dừng session và điều tra |
| Thay đổi IAM/RBAC | Có thể mở rộng quyền ngoài dự kiến | Review diff và kiểm tra quyền hiệu lực |
| Đọc secret bất thường | Có nguy cơ truy cập dữ liệu nhạy cảm | Xác minh lý do, nguồn truy cập và rotate nếu cần |
| Sử dụng sau expiry | Thu hồi không thành công hoặc token còn hiệu lực | Revoke session/credential và xử lý automation |
| Không có audit event | Logging pipeline có thể bị lỗi | Dừng cấp ngoại lệ mới cho scope bị ảnh hưởng nếu policy yêu cầu |
| Break-glass activated | Có thao tác khẩn cấp | Thông báo incident commander và security on-call |
| Thay đổi ngoài release window | Có thể là hành động không được phê duyệt | Đối chiếu change/incident record |

### 10.3. Correlate log

Dùng Exception ID, principal, session ID, release ID và incident ID làm trường liên kết. Đồng bộ thời gian giữa identity provider, cluster, cloud audit và pipeline. Nếu timestamp lệch, timeline hậu kiểm sẽ không đáng tin.

### 10.4. Monitoring owner

Mỗi ngoại lệ phải xác định ai nhận alert và ai có quyền yêu cầu dừng thao tác. Với production, có thể phân công incident commander, service owner và security on-call. Không để alert chỉ gửi vào một kênh mà không có người trực.

## 11. Kubernetes: cấp quyền ngoại lệ có thời hạn

Kubernetes RBAC cung cấp Role, ClusterRole, RoleBinding và ClusterRoleBinding để mô tả quyền. RBAC object tự thân không phải cơ chế TTL tổng quát. Nếu cần binding hết hạn tự động, phải dùng workflow/controller/automation quản lý vòng đời và xác minh thu hồi.

### 11.1. Scope theo namespace

Ưu tiên Role và RoleBinding trong namespace khi công việc chỉ cần tác động tới một namespace. ClusterRoleBinding có phạm vi cluster-wide và cần mức phê duyệt cao hơn. Kiểm tra cả quyền kế thừa từ group và các binding khác.

### 11.2. Ví dụ policy ngoại lệ khái niệm

Ví dụ dưới đây mô tả record quản trị, không phải Kubernetes manifest hay schema chuẩn của một sản phẩm:

~~~yaml
exception:
  id: EX-2026-0042
  principal: user:oncall-operator
  purpose: rollback orders-api trong incident INC-2048
  environment: production
  resource_scope:
    cluster: prod-cluster-a
    namespace: orders
    workload: deployment/orders-api
  allowed_actions:
    - get
    - list
    - patch
  denied_actions:
    - delete
    - create-secret
    - modify-rbac
  risk_tier: high
  approved_by: platform-duty-manager
  granted_at: "2026-11-30T16:00:00Z"
  expires_at: "2026-11-30T16:45:00Z"
  release_or_incident_id: INC-2048
  monitoring:
    audit_required: true
    alert_on_out_of_scope: true
  post_review_owner: service-owner
~~~

Tên action và resource phải được kiểm tra theo API group và verb thực tế. Ví dụ patch Deployment không tự động cần quyền đọc Secret. Tránh cấp quyền wildcard nếu công việc chỉ cần một resource cụ thể.

### 11.3. Kiểm tra effective permissions

Trước khi bắt đầu, xác minh danh tính có đúng quyền cần thiết và không có quyền rộng hơn ngoài dự kiến. Sau khi thu hồi, kiểm tra lại bằng công cụ authorization của cluster và thử một hành động bị cấm trong môi trường kiểm thử phù hợp.

### 11.4. Không bỏ qua service account

Pipeline, operator và controller cũng là principal. Nếu cần quyền ngoại lệ cho một pipeline, tạo identity riêng, scope theo namespace/resource, giới hạn thời gian hoặc thời điểm chạy và ghi nhận run ID. Không tái sử dụng service account có quyền admin của cluster cho mọi pipeline.

## 12. Cloud IAM: session và quyền tạm thời

Cloud IAM thường có nhiều lớp: user/group, role assignment, policy, session, workload identity và resource policy. Cách hết hạn và thu hồi phụ thuộc provider.

Các nguyên tắc chung:
- Dùng role/session tạm thời thay credential dài hạn khi nền tảng hỗ trợ.
- Giới hạn session duration theo policy.
- Dùng condition theo resource, action, tag, environment hoặc source identity.
- Yêu cầu MFA hoặc approval cho quyền nhạy cảm.
- Ghi principal/session identity trong audit log.
- Kiểm tra quyền hiệu lực sau khi role assignment bị thu hồi.
- Rotate/revoke credential nếu session hoặc key có nguy cơ bị lộ.

Một role assignment có thể hết hạn nhưng session token đã phát hành vẫn có thể có hiệu lực đến TTL. Phải hiểu cơ chế revoke của provider và thiết kế session ngắn đủ cho mục đích. Không coi việc xóa policy là bằng chứng mọi credential đã bị vô hiệu hóa.

## 13. Quyền ngoại lệ trong CI/CD và GitOps

Deployment pipeline thường có quyền publish image, update manifest, promote environment hoặc thay đổi traffic. Quyền của pipeline cần được phân tách theo giai đoạn.

### 13.1. Tách identity theo nhiệm vụ

- Build identity: đọc source và ghi artifact vào registry.
- Promotion identity: cập nhật release reference hoặc tạo change request.
- Deploy identity: apply tài nguyên trong scope được phép.
- GitOps controller: đọc desired state và reconcile đúng cluster/namespace.
- Break-glass operator: quyền can thiệp khẩn cấp có audit.

Không dùng một credential toàn quyền cho build, promotion và deploy nếu có thể tách vai trò.

### 13.2. Ngoại lệ cho release

Ví dụ release cần quyền tạm thay đổi traffic weight hoặc vượt maintenance window. Record phải gắn:
- Release ID và image digest.
- Environment và service.
- Người yêu cầu/phê duyệt.
- Guardrail thay thế.
- Thời hạn ngoại lệ.
- Điều kiện tự động dừng hoặc rollback.
- Người xác minh sau release.

Ngoại lệ cho thời gian release không có nghĩa bỏ qua image signature, vulnerability policy hoặc health check nếu những kiểm soát đó không nằm trong phạm vi đã phê duyệt.

### 13.3. Bảo vệ pipeline

Giới hạn ai có thể sửa workflow, secret, environment protection và deploy credential. Chặn pull request không tin cậy sử dụng secret production. Ghi lại pipeline run ID và actor; không để log in ra credential hoặc token.

## 14. Biện pháp bù đắp khi không thể dùng kiểm soát chuẩn

Có trường hợp khẩn cấp không thể đáp ứng toàn bộ baseline. Khi đó, cần xác định kiểm soát thay thế để giảm rủi ro trong thời gian ngoại lệ.

Ví dụ:
- Không thể có hai người phê duyệt trước incident: yêu cầu incident commander, MFA và hậu kiểm độc lập sau đó.
- Không thể chờ full security scan: dùng artifact đã ký từ builder tin cậy, scan nhanh theo policy và đặt thời hạn hoàn tất scan đầy đủ.
- Cần truy cập production từ vị trí khẩn cấp: dùng managed session, ghi session transcript và giới hạn resource.
- Cần mở network rule: giới hạn source/destination/port, đặt expiry và bật flow logging.
- Cần rollback ngay: giới hạn quyền vào workload cụ thể, xác minh image digest và theo dõi health.

Biện pháp bù đắp phải được ghi trong exception record, có owner và tiêu chí đóng. Không dùng câu “đã được giám sát” nếu chưa chỉ rõ log nào, ai nhận alert và sẽ phản ứng ra sao.

## 15. Thu hồi và xác minh sau khi hết hạn

Khi đến expiry, quyền phải được thu hồi theo cơ chế đã định. Không chờ người dùng nhớ tự gỡ quyền.

### 15.1. Trình tự thu hồi

1. Dừng cấp thêm session hoặc credential mới.
2. Gỡ role assignment, group membership hoặc binding tạm.
3. Revoke session/token nếu nền tảng hỗ trợ và cần thiết.
4. Rotate credential nếu đã chia sẻ hoặc có nguy cơ lộ.
5. Kiểm tra inherited/effective permissions.
6. Xác minh service account và pipeline không còn quyền tạm.
7. Kiểm tra resource không còn policy hoặc network rule tạm.
8. Ghi kết quả và bằng chứng thu hồi vào exception record.

### 15.2. Nếu thu hồi thất bại

Nếu automation không thể thu hồi, tạo alert mức phù hợp, chỉ định owner và xử lý ngay theo incident procedure. Có thể cần disable principal, revoke session hoặc dùng cơ chế quản trị khác. Ghi lại thời gian phát hiện, thời gian quyền thực sự bị vô hiệu hóa và tác động của khoảng trễ.

### 15.3. Kiểm tra tài nguyên đã thay đổi

Thu hồi quyền không đảo ngược thay đổi đã được thực hiện. Kiểm tra Deployment, traffic route, firewall, secret, IAM policy, autoscaling setting và các resource khác đã bị tác động. Khôi phục cấu hình tạm khi cần và có phê duyệt.

## 16. Hậu kiểm sau khi sử dụng quyền ngoại lệ

Hậu kiểm xác minh ngoại lệ đã được dùng đúng mục tiêu, không để lại quyền hoặc thay đổi ngoài dự kiến và có đủ bằng chứng. Với quyền rủi ro cao hoặc break-glass, hậu kiểm là bước bắt buộc.

### 16.1. Nội dung hậu kiểm

| Hạng mục | Câu hỏi |
| --- | --- |
| Business reason | Ngoại lệ có thực sự cần thiết không? |
| Approval | Đúng người phê duyệt và đúng quy trình chưa? |
| Scope | Principal chỉ tác động đúng resource/action không? |
| Duration | Quyền có được thu hồi đúng hạn không? |
| Activity | Có hành động bất thường hoặc ngoài mục tiêu không? |
| Change outcome | Kết quả có đạt và có gây side effect không? |
| Compensating controls | Kiểm soát bù đắp có hoạt động không? |
| Residual access | Có token, group, binding hoặc key còn hiệu lực không? |
| Configuration drift | Có policy, route hoặc resource tạm còn sót không? |
| Evidence | Log, ticket, approval và release record có liên kết đầy đủ không? |
| Improvement | Có thể sửa quy trình hoặc automation để không cần ngoại lệ lần sau không? |

### 16.2. Thời điểm hậu kiểm

Thời hạn hậu kiểm tùy risk tier và incident policy. Ngoại lệ thấp có thể review trong chu kỳ vận hành gần nhất; ngoại lệ cao và break-glass cần review sớm sau khi ổn định, không chờ đến kỳ audit định kỳ. Ghi rõ deadline và reviewer độc lập.

### 16.3. Kết quả hậu kiểm

Mỗi record kết thúc với một trạng thái rõ:
- Closed: mục tiêu đạt, quyền đã thu hồi, bằng chứng đủ.
- Closed with findings: quyền đã thu hồi nhưng có vấn đề cần remediation.
- Extended: được phê duyệt lại với expiry mới.
- Revoked early: quyền bị thu hồi trước hạn do không còn cần hoặc có rủi ro.
- Incident follow-up: cần mở hành động khắc phục hoặc điều tra riêng.

Không đóng ticket chỉ vì thời gian hết hạn; phải có bằng chứng thu hồi và xác minh.

## 17. Hậu kiểm gắn với deployment strategy

Quyền ngoại lệ trong release cần được review cùng kết quả rollout.

### 17.1. Recreate

Nếu operator được cấp quyền dừng workload cũ hoặc tạo workload mới, hậu kiểm:
- Xác minh downtime thực tế và thời gian readiness.
- Kiểm tra số replica và resource quota.
- Xác minh không còn quyền tạm hoặc maintenance flag.
- Kiểm tra health và data integrity sau khi hệ thống hoạt động.

### 17.2. Rolling Update

Nếu ngoại lệ cho phép thay đổi surge, unavailable hoặc rollout pause:
- Xem lại giá trị đã thay và ai thay đổi.
- Xác minh Pod cũ/mới đạt trạng thái mong muốn.
- Kiểm tra capacity, Pending Pod, restart và traffic.
- Khôi phục rollout policy chuẩn nếu ngoại lệ chỉ dành cho một lần release.

### 17.3. Blue-Green

Nếu quyền ngoại lệ cho phép tạo pool mới hoặc đổi traffic:
- Xác minh pool cũ và mới, route, target và connection drain.
- Kiểm tra không còn route thử nghiệm hoặc rule tạm.
- Xác minh pool cũ có bị giữ lại quá rollback window không.
- Thu hồi quyền tạo/sửa target group hoặc traffic rule.

### 17.4. Canary

Nếu quyền ngoại lệ cho phép tăng traffic weight hoặc tạm đổi analysis gate:
- Lưu lại từng stage, weight, timestamp và người quyết định.
- Xác minh metric gate và lý do promote/abort.
- Kiểm tra traffic cuối cùng đã ở stable version.
- Khôi phục ngưỡng phân tích chuẩn và thu hồi quyền sửa routing.

Một release thành công không chứng minh ngoại lệ đã được quản lý tốt. Hậu kiểm phải xem cả hành vi cấp quyền, hoạt động thực tế và việc thu hồi.

## 18. Ví dụ vòng đời một quyền ngoại lệ

Một kỹ sư trực ca cần rollback orders-api trong production vì release mới làm tăng lỗi thanh toán. Quyền thường trực chỉ cho phép xem trạng thái workload. Incident commander mở yêu cầu EX-2026-0042, liên kết INC-2048 và xác định:
- Principal: danh tính cá nhân của kỹ sư trực ca.
- Scope: một Deployment trong namespace orders của cluster production.
- Actions: đọc trạng thái, xem ReplicaSet và patch image reference về digest đã phê duyệt.
- Không được: sửa RBAC, đọc secret, xóa namespace hoặc thay policy mạng.
- Risk tier: cao.
- Approval: incident commander và người có thẩm quyền platform.
- Expiry: 45 phút kể từ lúc quyền được grant.
- Monitoring: audit event, alert khi action ngoài scope, theo dõi release ID.
- Post-review owner: service owner.

Sau khi được cấp quyền, kỹ sư rollback về image digest đã biết tốt. Health check, error rate và synthetic payment journey được xác minh. Automation thu hồi RoleBinding tạm và session khi hết hạn. Reviewer kiểm tra audit log, image digest, traffic, database compatibility và xác nhận không còn quyền hoặc policy tạm.

Nếu kỹ sư cần thêm thời gian, phải yêu cầu gia hạn với lý do và expiry mới. Nếu hệ thống thu hồi bị lỗi, alert được gửi cho platform on-call; owner xác minh effective permissions và thu hồi thủ công. Record chỉ được đóng khi có bằng chứng.

## 19. Bài thực hành: thiết kế exception access cho release khẩn cấp

Một release checkout cần rollback ngoài change window. Người trực có quyền read-only nhưng không có quyền sửa traffic route. Incident commander yêu cầu cấp quyền tạm để chuyển traffic từ Canary về stable. Hệ thống dùng Kubernetes, ingress controller và cloud audit log.

Hãy thiết kế:

1. Exception record với requester, approver, incident ID và risk tier.
2. Principal và resource scope tối thiểu.
3. Action được phép và action bị cấm.
4. Start time, expiry và maximum duration.
5. Approval và xác thực danh tính.
6. Monitoring event và alert.
7. Cách tự động thu hồi quyền.
8. Cách xác minh session/token không còn hiệu lực.
9. Hậu kiểm traffic, health và dữ liệu.
10. Cách xử lý nếu quyền không được thu hồi đúng hạn.

### Hướng giải quyết tham khảo

Cấp quyền cho danh tính cá nhân của operator, giới hạn vào resource route hoặc ingress liên quan trong namespace/service cụ thể. Cho phép action cần để chuyển traffic; không cấp quyền quản trị cluster hoặc IAM. Gắn incident ID và release ID, yêu cầu approval của incident commander và platform owner, đặt expiry ngắn theo emergency policy.

Trong lúc quyền có hiệu lực, audit mọi thay đổi route và alert nếu principal thay resource khác. Sau khi chuyển traffic, xác minh stable nhận đủ request, Canary không còn traffic ngoài kế hoạch, health và business journey đạt. Automation thu hồi binding hoặc role assignment; reviewer kiểm tra effective permissions và session behavior. Nếu thu hồi lỗi, báo động, revoke session/credential hoặc disable principal theo runbook, sau đó ghi nhận khoảng thời gian quyền còn tồn tại.

Hậu kiểm phải xác nhận thay đổi traffic đã được lưu trong change record, không còn route thử nghiệm, quyền tạm đã mất, và nguyên nhân phải dùng ngoại lệ đã được xử lý. Nếu hệ thống thường xuyên cần thao tác này, tạo workflow rollback chuẩn với quyền JIT tích hợp thay vì tiếp tục cấp ngoại lệ thủ công.

## 20. Checklist và nguyên tắc vận hành

### Trước khi cấp

- [ ] Có lý do công việc, incident/change/release ID.
- [ ] Xác định principal cá nhân hoặc workload identity.
- [ ] Chọn resource scope và allowed actions tối thiểu.
- [ ] Đánh giá risk tier và compensating controls.
- [ ] Có requester, approver và post-review owner.
- [ ] Có start time, expiry time và maximum duration.
- [ ] Có monitoring plan và revocation method.
- [ ] Không dùng shared credential nếu có phương án danh tính riêng.

### Trong thời gian có hiệu lực

- [ ] Audit log ghi được grant, session và action.
- [ ] Alert cho action ngoài scope hoặc sau expiry.
- [ ] Correlate Exception ID với incident/release.
- [ ] Có người nhận alert và quyền dừng thao tác.
- [ ] Gia hạn phải qua review và expiry mới.
- [ ] Theo dõi token/session còn hiệu lực theo cơ chế nền tảng.

### Khi thu hồi và hậu kiểm

- [ ] Role/binding/group membership hoặc policy tạm đã được gỡ.
- [ ] Token/session/credential được revoke hoặc expire theo policy.
- [ ] Effective permissions đã được xác minh.
- [ ] Không còn network rule, route hoặc resource tạm ngoài dự kiến.
- [ ] Review toàn bộ hành động và kết quả release.
- [ ] Credential có nguy cơ lộ đã được rotate.
- [ ] Hậu kiểm có reviewer và deadline.
- [ ] Findings có owner, remediation và thời hạn đóng.

### Nguyên tắc vận hành

Quyền ngoại lệ phải có mục tiêu cụ thể, phạm vi tối thiểu, người phê duyệt, thời hạn và cách thu hồi được kiểm thử. JIT giảm thời gian quyền có hiệu lực; monitoring cho biết quyền đã được dùng như thế nào; hậu kiểm xác minh kết quả và phát hiện quyền hoặc thay đổi còn sót.

Không coi ticket expired là bằng chứng quyền đã mất. Xác minh effective permissions, session và credential theo behavior của nền tảng. Với deployment, gắn ngoại lệ với release hoặc incident để biết ai thay đổi traffic, workload, policy và vào thời điểm nào. Mọi ngoại lệ lặp lại nhiều lần là tín hiệu cần cải thiện role, automation hoặc runbook chuẩn.
