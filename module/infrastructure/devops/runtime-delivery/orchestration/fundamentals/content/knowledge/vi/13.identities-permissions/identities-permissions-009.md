# Đánh giá tác động khi tài khoản triển khai hoặc danh tính workload bị lộ

Một tài khoản triển khai hoặc danh tính workload bị lộ có thể cho phép người không được phép hành động dưới danh nghĩa một người, pipeline hoặc ứng dụng hợp lệ. Mức độ ảnh hưởng không chỉ phụ thuộc vào việc credential có bị đọc hay không, mà còn phụ thuộc danh tính đó được phép làm gì, có thể truy cập tài nguyên nào, tồn tại trong bao lâu và có đường lan sang hệ thống khác hay không.

Trong Kubernetes, tài khoản triển khai thường được dùng bởi kỹ sư, hệ thống CI/CD hoặc công cụ GitOps để tạo và thay đổi workload. Danh tính workload thường được gắn với Pod thông qua ServiceAccount, token hoặc cơ chế workload identity để ứng dụng gọi Kubernetes API hay dịch vụ cloud. Hai loại danh tính có mục đích và phạm vi quyền khác nhau, nhưng đều có thể trở thành điểm vào nghiêm trọng nếu credential bị lộ.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu danh tính, phân quyền, workload và khả năng tự phục hồi trên cluster. Bài này trình bày cách đánh giá phạm vi tác động khi credential triển khai hoặc workload bị lộ, nhận diện đường lan truyền, xử lý sự cố và giảm thiểu quyền truy cập.

## 1. Phân biệt danh tính triển khai và danh tính workload

Trước khi đánh giá tác động, cần xác định credential nào đã bị lộ và danh tính đó đại diện cho ai.

| Loại danh tính | Ai hoặc thành phần sử dụng? | Quyền thường gặp | Tác động nếu bị lộ |
|---|---|---|---|
| Tài khoản người triển khai | Kỹ sư hoặc quản trị viên | Đọc/ghi tài nguyên cluster, thay đổi cấu hình, vận hành workload | Kẻ tấn công có thể hành động như người dùng đó trong phạm vi quyền được cấp |
| Danh tính CI/CD | Pipeline, runner hoặc deployment agent | Apply manifest, cập nhật Deployment, đọc registry hoặc secret phục vụ triển khai | Có thể phát hành workload độc hại, thay đổi cấu hình hoặc truy cập artifact |
| Danh tính GitOps controller | Argo CD, Flux hoặc controller tương tự | Đồng bộ trạng thái từ repository đến cluster | Có thể áp dụng thay đổi độc hại hoặc làm sai lệch trạng thái mong muốn |
| Kubernetes ServiceAccount | Pod hoặc controller trong cluster | Gọi Kubernetes API theo RBAC binding | Pod bị chiếm quyền có thể dùng token để thực hiện API action được phép |
| Workload identity cho cloud | Pod/service được liên kết với IAM role hoặc service principal | Đọc object storage, gọi cloud API, truy cập database hoặc secret manager | Có thể mở rộng ảnh hưởng từ cluster sang tài nguyên cloud |
| Credential registry/artifact | Pipeline hoặc node pull image | Push/pull image, đọc package | Có thể thay image, phát tán artifact độc hại hoặc đọc image riêng tư |

Một Pod có thể mang nhiều loại danh tính cùng lúc: ServiceAccount để gọi Kubernetes API, workload identity để gọi cloud API và credential ứng dụng để kết nối database. Khi điều tra, không nên gộp chúng thành một “token của Pod”.

### Danh tính không đồng nghĩa với tiến trình hoặc node

ServiceAccount là danh tính ở tầng Kubernetes API. Nó không phải user ID của tiến trình Linux trong container và không tự xác định quyền đọc mọi file trên node. Ngược lại, một container có thể chạy với UID 0 nhưng ServiceAccount có quyền Kubernetes rất hạn chế; hoặc container chạy non-root nhưng token ServiceAccount lại có quyền rộng.

Tương tự, quyền IAM của node, kubelet hoặc container runtime khác với quyền của ServiceAccount. Nếu workload dùng credential node hoặc metadata endpoint thay vì workload identity riêng, sự cố ở một Pod có thể ảnh hưởng đến nhiều workload cùng node hoặc toàn node pool.

## 2. Credential bị lộ có thể là gì?

Credential là dữ liệu hoặc bằng chứng mà hệ thống dùng để xác thực danh tính. Các dạng thường gặp:

- Bearer token hoặc JWT trong biến môi trường, file mount, log hoặc debug output.
- Kubernetes ServiceAccount token.
- Kubeconfig chứa token hoặc client certificate/private key.
- Cloud access key, service principal secret hoặc session token.
- Personal access token (PAT) hoặc credential của Git/CI platform.
- Registry password hoặc token push image.
- SSH private key hoặc certificate client.
- Secret của ứng dụng như database password, API key hoặc signing key.

Không phải mọi credential đều có cùng thời hạn hoặc cách thu hồi. Token ngắn hạn có thể hết hạn tự nhiên; access key dài hạn có thể còn dùng được cho đến khi bị disable; client certificate có thể cần thay đổi trust hoặc chờ hết hạn. Cần xác định chính xác loại credential, issuer, audience, subject, thời điểm phát hành và cơ chế revocation.

### Authentication và authorization

- **Authentication** xác minh danh tính: ai hoặc workload nào đang gọi?
- **Authorization** quyết định danh tính đó được phép làm gì trên tài nguyên nào.

Credential bị lộ giúp kẻ tấn công vượt qua bước authentication dưới danh tính hợp lệ. Tác động sau đó do authorization và các đường truy cập liên quan quyết định. Vì vậy, chỉ biết “token đã lộ” chưa đủ để định mức nghiêm trọng; cần xác định quyền hiệu lực của token.

## 3. Xác định phạm vi quyền hiệu lực

Phạm vi tác động bắt đầu từ quyền mà danh tính có thể sử dụng tại thời điểm bị lộ. Trong Kubernetes RBAC, cần xem:

- Subject là User, Group hay ServiceAccount nào.
- RoleBinding hay ClusterRoleBinding đang gắn quyền.
- Role/ClusterRole chứa những apiGroups, resources, resourceNames và verbs nào.
- Binding nằm trong namespace nào hay áp dụng toàn cluster.
- Có quyền truy cập subresource như pods/exec, pods/attach, pods/portforward hoặc secrets không.
- Có quyền impersonate, bind, escalate hoặc tạo binding không.
- Admission policy, Pod Security Admission, NetworkPolicy và ranh giới namespace có giới hạn thêm hành động không.

Không nên đánh giá quyền chỉ bằng tên Role như view, edit hoặc admin. Hãy đọc rule thực tế và binding đang áp dụng. Một Role có tên tùy chỉnh có thể rộng hơn tên gợi ý.

### Một số quyền có tác động lớn

| Quyền hoặc khả năng | Rủi ro tiềm tàng |
|---|---|
| get, list, watch trên Secrets | Đọc credential và cấu hình nhạy cảm trong phạm vi quyền |
| Tạo/sửa Deployment, StatefulSet, Job hoặc DaemonSet | Thay image, command, volume hoặc cấu hình workload |
| Tạo Pod trong namespace | Có thể tạo workload dùng ServiceAccount hoặc tham chiếu tài nguyên mà chính sách cho phép |
| pods/exec hoặc pods/attach | Thực thi lệnh hoặc tương tác với tiến trình trong Pod được phép |
| Sửa RoleBinding/ClusterRoleBinding | Thay đổi ai được cấp quyền; khả năng này cần được kiểm soát rất chặt |
| impersonate | Thực hiện request dưới danh tính khác nếu API server cho phép |
| bind hoặc escalate | Có thể tạo hoặc gắn quyền vượt quá quyền hiện tại nếu các điều kiện RBAC tương ứng được đáp ứng |
| Truy cập Node hoặc nodes/proxy | Có thể mở rộng phạm vi tác động đến hạ tầng node hoặc API proxy nhạy cảm |
| Push image vào registry production | Thay đổi artifact mà workload tin cậy và kéo về |
| Gọi cloud API với IAM role rộng | Truy cập dữ liệu, secret, compute hoặc control plane ngoài Kubernetes |

### Quyền gián tiếp cũng quan trọng

Không có quyền get secrets trực tiếp không đồng nghĩa danh tính không thể tiếp cận secret. Ví dụ, một principal có quyền tạo hoặc sửa Pod trong namespace có thể có khả năng cấu hình Pod tham chiếu ServiceAccount hoặc mount Secret nếu các chính sách khác không ngăn điều đó. Nếu principal có quyền pods/exec, nó có thể tương tác với Pod đang chạy và dữ liệu mà Pod được phép đọc.

Tương tự, quyền sửa Deployment có thể cho phép thay đổi image hoặc command của workload. Mã chạy trong Pod sau đó có thể tiếp cận những tài nguyên mà ServiceAccount, workload identity, volume hoặc network policy cho phép. Đây là lý do cần đánh giá cả quyền trực tiếp lẫn đường truy cập gián tiếp.

Admission policy, Pod Security Admission, policy engine, namespace boundary và NetworkPolicy có thể giảm một số đường này, nhưng không nên giả định chúng đã được bật nếu chưa kiểm tra.

## 4. Đánh giá blast radius

**Blast radius** là phạm vi tài nguyên, dữ liệu và hoạt động có thể bị ảnh hưởng nếu danh tính bị lạm dụng. Một cách đánh giá thực tế là đi từ credential đến các quyền, rồi từ quyền đến tài nguyên có thể tiếp cận.

~~~text
Blast radius phụ thuộc vào:
  danh tính và credential
  + quyền trực tiếp được cấp
  + quyền có thể đạt được gián tiếp
  + tài nguyên và dữ liệu có thể truy cập
  + khả năng di chuyển sang hệ thống khác
  + thời gian credential còn hiệu lực
  + khả năng phát hiện và giới hạn hành động
~~~

Đây không phải công thức tính điểm chuẩn hóa. Nó là danh sách chiều đánh giá để tránh chỉ nhìn vào một RoleBinding.

### Các cấp phạm vi ảnh hưởng

| Phạm vi | Ví dụ | Mức độ cần quan tâm |
|---|---|---|
| Một workload | Một Pod có token chỉ đọc cấu hình của chính ứng dụng | Có thể ảnh hưởng tính bí mật của ứng dụng đó |
| Một namespace | CI identity chỉ deploy trong namespace staging | Có thể lộ secret, thay workload hoặc làm gián đoạn namespace |
| Nhiều namespace | ServiceAccount có ClusterRole hoặc pipeline có binding rộng | Có thể ảnh hưởng nhiều nhóm ứng dụng |
| Toàn cluster | Quyền cluster-admin hoặc khả năng thay đổi policy/role ở cấp cluster | Có thể kiểm soát phần lớn workload và dữ liệu trong cluster |
| Ngoài cluster | IAM role truy cập cloud storage, KMS, database hoặc project/subscription | Có thể ảnh hưởng dữ liệu và tài nguyên cloud |
| Chuỗi cung ứng phần mềm | Quyền push image, package hoặc sửa pipeline dùng chung | Có thể phát tán thay đổi đến nhiều cluster và môi trường |

### Các câu hỏi để xác định blast radius

1. Credential thuộc về ai, được cấp bởi hệ thống nào và còn hiệu lực bao lâu?
2. Nó có thể gọi Kubernetes API, cloud API, registry, Git hoặc secret manager nào?
3. Các quyền áp dụng trong một namespace, nhiều namespace hay toàn cluster?
4. Có thể đọc Secret, exec vào Pod, tạo workload hoặc thay image không?
5. Workload có quyền truy cập dữ liệu khách hàng, database production hoặc object storage không?
6. Danh tính có thể tạo thêm credential, binding, token hoặc workload mới không?
7. Có audit log đủ để xác định hành động đã xảy ra không?
8. Có thể thu hồi credential mà không làm gián đoạn dịch vụ quá mức không?

## 5. Tác động theo tính bí mật, toàn vẹn và sẵn sàng

Ba nhóm tác động giúp đánh giá sự cố một cách có hệ thống.

### Tính bí mật (Confidentiality)

Kẻ tấn công có thể đọc dữ liệu mà danh tính được phép truy cập:

- Kubernetes Secret, certificate, token hoặc kubeconfig.
- Biến cấu hình chứa endpoint và credential.
- Dữ liệu database, object storage hoặc backup.
- Log, artifact, source code hoặc image riêng tư.
- Dữ liệu người dùng và thông tin vận hành.

Một credential có quyền chỉ đọc vẫn có thể gây sự cố nghiêm trọng nếu dữ liệu nhạy cảm. Quyền không sửa được tài nguyên không đồng nghĩa rủi ro thấp.

### Tính toàn vẹn (Integrity)

Kẻ tấn công có thể thay đổi trạng thái hoặc dữ liệu:

- Cập nhật image, command, environment hoặc volume của workload.
- Sửa ConfigMap/Secret hoặc cấu hình routing.
- Thay đổi RoleBinding, ServiceAccount hoặc policy nếu có quyền.
- Push image độc hại hoặc thay package được pipeline tin cậy.
- Sửa dữ liệu nghiệp vụ thông qua quyền database hoặc API mà workload có.

Thay đổi workload có thể tồn tại sau khi credential ban đầu bị thu hồi nếu kẻ tấn công đã tạo Pod, Job, CronJob, binding hoặc artifact mới.

### Tính sẵn sàng (Availability)

Kẻ tấn công có thể làm dịch vụ gián đoạn:

- Scale Deployment về 0 hoặc xóa workload.
- Xóa Pod, PVC hoặc tài nguyên quan trọng nếu có quyền.
- Thay đổi Service, Ingress, Gateway hoặc NetworkPolicy.
- Gửi lượng lớn request hoặc tạo workload tiêu thụ CPU/memory.
- Làm pipeline triển khai thất bại hoặc phát hành phiên bản lỗi.
- Thay đổi autoscaling, quota hoặc node pool nếu có quyền tương ứng.

Không phải mọi danh tính triển khai đều có quyền xóa volume hoặc cluster resource. Cần đối chiếu quyền thực tế trước khi kết luận.

## 6. Đường lan truyền từ một danh tính bị lộ

Credential bị lộ có thể là điểm bắt đầu của một chuỗi sự cố. Một số đường lan truyền thường gặp:

### Từ tài khoản triển khai sang workload

1. Tài khoản CI/CD bị lộ.
2. Kẻ tấn công dùng quyền pipeline để thay manifest hoặc image.
3. Cluster triển khai workload mới hoặc cập nhật workload hiện có.
4. Workload chạy với ServiceAccount và workload identity được cấu hình.
5. Mã chạy trong Pod có thể tiếp cận tài nguyên mà workload được phép truy cập.

Tác động không dừng ở quyền của tài khoản triển khai. Nếu pipeline được phép cập nhật ứng dụng có quyền đọc dữ liệu production, mã chạy trong ứng dụng có thể mở rộng ảnh hưởng đến dữ liệu đó.

### Từ workload identity sang cloud

1. Pod bị chiếm quyền hoặc token của Pod bị lấy.
2. Kẻ tấn công sử dụng ServiceAccount token hoặc workload identity token.
3. Hệ thống xác thực liên kết token với IAM role/service principal.
4. Cloud API cho phép các hành động theo policy của role.
5. Dữ liệu hoặc tài nguyên cloud có thể bị đọc, sửa hoặc xóa trong phạm vi quyền.

Workload identity giúp tránh lưu access key dài hạn trong container, nhưng không làm credential trở nên vô hại. Nếu token hợp lệ bị lấy, quyền của identity liên kết vẫn có thể bị lạm dụng trong thời gian token còn hiệu lực.

### Từ registry sang nhiều môi trường

Nếu credential push image production bị lộ, kẻ tấn công có thể thay artifact được nhiều cluster hoặc namespace sử dụng. Một image độc hại có thể phát tán rộng hơn một Pod đơn lẻ. Vì vậy cần xác định image digest, chữ ký, provenance, quyền push và danh sách workload đã kéo artifact liên quan.

### Từ quyền đọc Secret sang hệ thống phụ thuộc

Secret có thể chứa credential database, API đối tác, signing key hoặc token của hệ thống khác. Khi một Secret bị đọc, sự cố có thể vượt khỏi ranh giới Kubernetes. Cần lập bản đồ secret-to-service để biết credential nào mở đường đến hệ thống nào.

## 7. Ví dụ đánh giá hai tình huống

### Tình huống A: tài khoản CI chỉ được cập nhật Deployment ở staging

Giả sử CI identity có quyền cập nhật Deployment trong namespace staging, không có quyền đọc Secret trực tiếp, không có quyền sửa RBAC và không có IAM role production.

Tác động trực tiếp có thể gồm:

- Thay image hoặc cấu hình Deployment trong staging.
- Làm ứng dụng staging ngừng hoạt động hoặc chạy mã không mong muốn.
- Đọc dữ liệu mà workload staging được phép truy cập.

Rủi ro gián tiếp cần kiểm tra:

- Deployment có thể dùng ServiceAccount nào?
- Pod có thể mount Secret nào?
- Workload staging có kết nối database hoặc API production không?
- Image registry có dùng chung credential hoặc tag với production không?
- Pipeline staging có quyền ghi vào repository hoặc artifact được production tin cậy không?

Nếu staging tách biệt thật sự khỏi production, blast radius có thể tương đối hẹp. Nếu staging dùng chung database, cloud IAM hoặc registry credential production, phạm vi ảnh hưởng lớn hơn nhiều.

### Tình huống B: ServiceAccount của ứng dụng có quyền rộng

Giả sử Pod API dùng ServiceAccount có ClusterRole cho phép đọc Secrets ở nhiều namespace và tạo Pod. Nếu token bị lấy, kẻ tấn công có thể truy cập dữ liệu nhạy cảm hoặc tạo workload mới trong phạm vi policy cho phép.

Tác động có thể gồm:

- Lộ credential của nhiều ứng dụng.
- Tạo workload trái phép hoặc thay đổi trạng thái cluster.
- Dùng credential đọc được để truy cập database, cloud hoặc dịch vụ bên ngoài.
- Duy trì quyền truy cập qua workload hoặc credential mới nếu có quyền tạo chúng.

Trong tình huống này, cần xử lý cả token bị lộ lẫn cấu hình RBAC quá rộng. Chỉ xóa Pod bị xâm nhập mà giữ nguyên quyền rộng có thể để lại rủi ro tái diễn.

## 8. Dấu hiệu phát hiện danh tính bị lạm dụng

Không phải mọi lần sử dụng credential bất thường đều là tấn công. Hãy kết hợp nguồn log, baseline và ngữ cảnh thay đổi.

### Dấu hiệu ở Kubernetes API

- Request từ ServiceAccount hoặc user vào thời điểm không thuộc lịch triển khai.
- Truy cập Secrets, ConfigMaps hoặc namespace ngoài phạm vi thông thường.
- Tạo Pod, Job, CronJob hoặc DaemonSet không có trong kế hoạch.
- Thay đổi Role, RoleBinding, ClusterRoleBinding hoặc ServiceAccount.
- Dùng exec, attach, portforward bất thường.
- Thay đổi image, command, hostPath, privileged setting hoặc service account của Pod.
- Thay đổi Service, Ingress, Gateway, NetworkPolicy hoặc autoscaling.

### Dấu hiệu ở CI/CD và registry

- Pipeline chạy từ branch, runner, actor hoặc thời điểm bất thường.
- Artifact được push ngoài quy trình release.
- Image tag production thay đổi nhưng không có commit/release tương ứng.
- Credential hoặc token được sử dụng từ IP/địa điểm/agent khác baseline.
- Thay đổi pipeline definition, runner permission hoặc deploy environment protection.

### Dấu hiệu ở cloud và dịch vụ dữ liệu

- IAM role được gọi từ workload hoặc nguồn không thường lệ.
- Tăng đột biến số lần đọc object, truy vấn database hoặc truy cập secret manager.
- Thay đổi IAM policy, trust relationship, key hoặc network rule.
- Xuất hiện access key/session mới hoặc hoạt động sau giờ deploy.
- Tăng lượng dữ liệu tải ra hoặc egress bất thường.

### Nguồn bằng chứng cần giữ

| Nguồn | Bằng chứng |
|---|---|
| Kubernetes audit log | Danh tính, verb, resource, namespace, object, source IP, thời điểm và response |
| CI/CD audit log | Actor, pipeline run, commit, runner, variable/secret access và deployment target |
| Cloud audit log | Principal, role, API action, resource và nguồn request |
| Registry audit | Pull/push, digest, tag, actor và thời điểm |
| Workload log/metrics | Restart, process bất thường, network egress, lỗi ứng dụng và thay đổi traffic |
| Git history/review | Commit, approval, branch protection và thay đổi pipeline/manifest |

Log có thể thiếu hoặc bị thay đổi nếu hệ thống audit chưa được cấu hình hoặc kẻ tấn công có quyền quản trị logging. Nên gửi audit log đến nơi lưu trữ có quyền tách biệt và thời gian lưu giữ phù hợp.

## 9. Đánh giá mức độ nghiêm trọng

Có thể phân loại ban đầu theo ba yếu tố:

1. **Quyền:** danh tính có thể đọc, sửa, xóa hoặc cấp quyền gì?
2. **Tài sản:** dữ liệu và dịch vụ nào nằm trong phạm vi truy cập?
3. **Bằng chứng lạm dụng:** chỉ có khả năng lộ credential hay đã có hành động bất thường?

| Mức đánh giá | Dấu hiệu điển hình | Hướng xử lý |
|---|---|---|
| Thấp hơn | Credential thử nghiệm, quyền hẹp, tài nguyên không nhạy cảm, chưa có dấu hiệu sử dụng trái phép | Thu hồi/rotate, xác nhận phạm vi, rà soát cách lưu và quyền |
| Cao | Credential production hoặc quyền đọc Secret/deploy workload, chưa rõ đã bị sử dụng hay chưa | Xử lý như sự cố bảo mật đang hoạt động; containment nhanh, rà soát audit và phụ thuộc |
| Nghiêm trọng | Quyền cluster-wide/cloud-wide, dữ liệu nhạy cảm, quyền sửa RBAC hoặc bằng chứng đã đọc/xóa/sửa tài nguyên | Kích hoạt incident response, cô lập phạm vi, bảo toàn bằng chứng, phối hợp cluster/cloud/security owners |

Đây là hướng phân loại định tính, không thay thế quy trình severity của tổ chức. Nếu không biết credential có bị sử dụng hay không, không nên mặc định rằng chưa có tác động.

## 10. Ứng phó khi credential bị lộ

Mục tiêu là chặn việc tiếp tục sử dụng credential, ngăn lan rộng, bảo toàn bằng chứng cần thiết và khôi phục trạng thái tin cậy.

### Bước 1: Xác nhận loại credential và phạm vi

Ghi nhận:

- Credential thuộc danh tính nào và được cấp bởi hệ thống nào.
- Token/key/certificate có thời hạn, audience, scope hoặc key version nào.
- Credential xuất hiện ở đâu: Git, log, image, runner, Pod, file hay endpoint.
- Thời điểm sớm nhất có thể bị lộ và thời điểm cuối cùng được quan sát.
- Cluster, namespace, cloud account, registry và dịch vụ dữ liệu có liên quan.

Không sao chép secret rõ vào ticket, chat hoặc log điều tra. Dùng ID, fingerprint hoặc tên tài nguyên đã che giá trị.

### Bước 2: Hạn chế sử dụng credential

Tùy loại danh tính:

- Thu hồi PAT, CI token hoặc runner credential tại hệ thống cấp.
- Disable/rotate cloud access key hoặc service principal secret.
- Điều chỉnh trust policy của workload identity để ngăn token mới được chấp nhận.
- Thu hồi hoặc thay ServiceAccount token theo loại token và cơ chế xác thực của cluster.
- Thu hồi/đổi client certificate hoặc loại bỏ trust cũ theo quy trình PKI.
- Tạm dừng pipeline hoặc runner bị ảnh hưởng nếu cần.

Với token bearer, việc xóa bản sao trong file không làm token mất hiệu lực. Phải xử lý ở issuer, API server, IAM provider hoặc hệ thống xác thực tương ứng.

### Bước 3: Cô lập đường lan truyền

- Tạm dừng deployment hoặc GitOps sync bị nghi ngờ nếu nó tiếp tục áp dụng thay đổi độc hại.
- Chặn nguồn truy cập bất thường ở firewall, egress policy hoặc identity provider khi có căn cứ.
- Cô lập workload bị xâm nhập theo quy trình của tổ chức, bảo đảm không phá hủy bằng chứng quan trọng.
- Gỡ quyền RBAC không cần thiết và kiểm tra các binding mới được tạo.
- Chặn image digest hoặc artifact bị nghi ngờ khỏi luồng phát hành.
- Bảo vệ các hệ thống phụ thuộc có credential đã bị đọc.

Không nên xóa hàng loạt Pod hoặc Secret ngay khi phát hiện. Một số thao tác có thể phá hủy bằng chứng, làm mất khả năng điều tra hoặc gây gián đoạn lớn hơn. Hãy cân nhắc containment cùng người phụ trách cluster và ứng phó sự cố.

### Bước 4: Tìm kiếm persistence và hành động đã xảy ra

Kiểm tra:

- Pod, Job, CronJob, DaemonSet hoặc Deployment mới/đã thay đổi.
- ServiceAccount, RoleBinding, ClusterRoleBinding hoặc token mới.
- Image digest và tag được cập nhật.
- ConfigMap, Secret, Ingress, Gateway và NetworkPolicy thay đổi.
- Cloud IAM policy, key, role trust hoặc resource policy.
- Registry, Git repository, pipeline definition và runner.
- Database, object storage và API đối tác có truy cập bất thường.

Credential gốc có thể đã bị thu hồi nhưng workload hoặc binding được tạo trong thời gian bị xâm nhập vẫn tồn tại. Phải tìm và loại bỏ trạng thái trái phép sau khi bảo toàn bằng chứng.

### Bước 5: Xoay vòng các credential liên quan

Nếu một Secret bị đọc, hãy coi giá trị đó có khả năng bị lộ dù chưa thấy sử dụng. Xác định các dịch vụ tin cậy credential này và rotate theo thứ tự có kiểm soát:

1. Cấp credential mới.
2. Cập nhật secret manager/Kubernetes Secret hoặc cấu hình workload.
3. Triển khai workload và xác nhận kết nối bằng credential mới.
4. Thu hồi credential cũ.
5. Kiểm tra log/audit để xác nhận credential cũ không còn được chấp nhận.

Nếu token dùng chung cho nhiều ứng dụng, phối hợp lịch rotate để tránh gián đoạn. Ưu tiên tách credential dùng chung thành identity riêng theo workload.

### Bước 6: Khôi phục và xác nhận tin cậy

- Triển khai lại từ source, image và manifest đã xác minh.
- Xác nhận image digest, chữ ký và provenance theo quy trình.
- Khôi phục dữ liệu từ backup nếu có bằng chứng bị sửa/xóa.
- Kiểm tra quyền IAM/RBAC đã trở về mức tối thiểu.
- Xác nhận audit, alert và network policy hoạt động.
- Theo dõi sau khôi phục để phát hiện credential cũ hoặc persistence còn sót.

### Bước 7: Ghi nhận và cải thiện

Lập timeline, tài sản ảnh hưởng, credential bị lộ, quyền hiệu lực, hành động đã quan sát, quyết định containment, thời điểm rotate/revoke và bằng chứng xác nhận phục hồi. Sau sự cố, cập nhật threat model, quy trình cấp credential, RBAC, audit và bài diễn tập.

## 11. Thu hồi credential theo từng loại

Không có một thao tác revoke chung cho mọi credential.

| Credential | Hành động thu hồi/giảm hiệu lực | Điểm cần xác minh |
|---|---|---|
| CI/CD token hoặc PAT | Revoke tại nền tảng CI/Git, tạo token mới với scope hẹp | Pipeline, runner, cache và artifact không còn dùng token cũ |
| Cloud access key dài hạn | Disable/delete key và cấp credential mới | Không còn workload hoặc script phụ thuộc key cũ |
| Cloud federated workload identity | Sửa trust policy/subject/audience hoặc gỡ role assignment | Token cũ hết hạn/không còn được chấp nhận; workload hợp lệ vẫn hoạt động |
| Kubernetes projected ServiceAccount token | Xử lý Pod/ServiceAccount bị ràng buộc và token theo cơ chế bound token; kiểm tra thời hạn và TokenReview/authenticator | Token bị lộ không còn được chấp nhận; Pod sạch nhận token mới đúng quyền |
| Legacy ServiceAccount token Secret | Xóa/rotate token Secret hoặc ServiceAccount theo cơ chế cluster | Không còn token dài hạn cũ trong Secret, backup hoặc hệ thống phụ thuộc |
| Kubeconfig dùng client certificate | Cấp certificate mới và thu hồi/loại trust cũ theo PKI/cluster | Certificate cũ không còn được tin cậy; quyền binding cũ được rà soát |
| Database/API credential | Rotate tại hệ thống đích và cập nhật workload consumer | Credential cũ bị từ chối và connection pool đã được làm mới |
| Registry credential | Revoke token, đổi quyền push/pull và kiểm tra artifact | Không còn actor trái phép push; image production được xác minh |

Lưu ý với Kubernetes ServiceAccount token: token projected hiện đại thường ngắn hạn và gắn với audience, Pod hoặc ServiceAccount theo cơ chế cấp phát. Token legacy có thể có vòng đời dài hơn. Không nên giả định restart Pod hoặc xóa một file token bất kỳ sẽ thu hồi mọi bản sao đã phát hành. Hãy xác định loại token, issuer, bound object và hành vi xác thực của cluster.

Với client certificate, nhiều cluster không có cơ chế thu hồi tức thời từng certificate đơn giản như revoke một API token. Có thể cần thay certificate, điều chỉnh CA/trust hoặc chờ hết hạn theo quy trình PKI. Cần kiểm tra khả năng của nền tảng trước khi tuyên bố credential đã bị vô hiệu hóa.

## 12. Phòng ngừa bằng least privilege và danh tính ngắn hạn

### Tách danh tính theo vai trò và môi trường

- Dùng identity riêng cho từng pipeline, namespace hoặc môi trường.
- Không dùng kubeconfig của quản trị viên cho tác vụ CI/CD thông thường.
- Tách quyền deploy staging và production.
- Không chia sẻ ServiceAccount giữa các ứng dụng không cùng ranh giới tin cậy.
- Dùng workload identity thay cho access key dài hạn được nhúng trong image hoặc manifest.

### Giới hạn quyền RBAC

- Chỉ cấp verbs và resources cần thiết.
- Ưu tiên Role/RoleBinding theo namespace khi không cần quyền toàn cluster.
- Tránh cấp cluster-admin cho pipeline hoặc ServiceAccount ứng dụng.
- Hạn chế get/list/watch trên Secrets.
- Kiểm soát quyền tạo Pod, sửa workload, exec và port-forward.
- Hạn chế bind, escalate, impersonate và quyền sửa RBAC.
- Rà soát binding định kỳ và sau mỗi thay đổi vai trò.

### Dùng credential ngắn hạn và có audience phù hợp

Token ngắn hạn giảm khoảng thời gian có thể bị lạm dụng sau khi lộ. Audience giới hạn token cho đúng dịch vụ xác thực. Workload identity federation có thể đổi token Kubernetes lấy credential cloud ngắn hạn mà không cần lưu cloud key dài hạn trong Pod.

Tuy nhiên, token ngắn hạn vẫn có thể bị dùng trong thời gian còn hiệu lực. Nếu workload bị chiếm quyền liên tục, kẻ tấn công có thể yêu cầu token mới. Vì vậy cần bảo vệ tiến trình, node, ServiceAccount và trust policy, không chỉ giảm TTL.

### Giảm khả năng truy cập Secret

- Tắt tự động mount ServiceAccount token nếu Pod không cần gọi Kubernetes API.
- Không cấp quyền đọc Secret cho workload chỉ cần gọi một Service.
- Dùng secret manager với quyền truy cập theo workload identity.
- Tách Secret theo ứng dụng và môi trường.
- Không dùng chung credential production trong staging hoặc development.
- Tránh đưa secret vào image, source code, command line và log.

### Tăng khả năng phát hiện

- Bật Kubernetes audit policy với mức ghi phù hợp cho truy cập nhạy cảm.
- Gửi audit log đến nơi lưu trữ độc lập với cluster.
- Theo dõi thay đổi RBAC, ServiceAccount, Pod spec và image digest.
- Theo dõi cloud IAM và secret manager audit.
- Đặt cảnh báo cho hành động nhạy cảm ngoài lịch triển khai.
- Thiết lập baseline cho pipeline, runner, source IP và hành vi workload.

## 13. Checklist đánh giá một credential bị lộ

Khi tiếp nhận cảnh báo, có thể dùng danh sách sau để không bỏ sót các lớp liên quan:

| Hạng mục | Câu hỏi cần trả lời |
|---|---|
| Danh tính | Credential thuộc user, CI, ServiceAccount hay cloud identity nào? |
| Nguồn phát hành | Ai cấp token/key/certificate và cơ chế xác thực nào kiểm tra nó? |
| Thời hạn | Credential còn hiệu lực bao lâu? Có thể revoke tức thời không? |
| Phạm vi Kubernetes | Namespace nào, cluster nào và resource nào có thể truy cập? |
| RBAC | Có quyền đọc Secret, sửa workload, exec, tạo Pod hoặc sửa binding không? |
| Cloud | Có IAM role, service principal hoặc quyền truy cập managed service nào? |
| Registry/Git/CI | Có thể push image, sửa pipeline hoặc truy cập repository nào? |
| Dữ liệu | Secret hoặc dữ liệu nghiệp vụ nào có thể bị đọc/sửa/xóa? |
| Bằng chứng | Audit log, CI log, registry log và cloud log có sẵn không? |
| Persistence | Có workload, binding, key hoặc artifact mới nào được tạo không? |
| Containment | Đã disable/revoke credential và chặn đường lan truyền chưa? |
| Recovery | Workload đã được triển khai lại từ nguồn tin cậy và credential đã rotate chưa? |

## 14. Lệnh kiểm tra phục vụ đánh giá

Các lệnh sau hỗ trợ kiểm tra quyền và trạng thái. Chúng không thay thế audit log và cần chạy bằng tài khoản có quyền phù hợp.

Kiểm tra danh tính hiện tại:

~~~bash
kubectl auth whoami
~~~

Kiểm tra một danh tính có được phép thực hiện hành động cụ thể không:

~~~bash
kubectl auth can-i get secrets -n shop --as=system:serviceaccount:shop:orders-api
kubectl auth can-i create pods -n shop --as=system:serviceaccount:shop:orders-api
kubectl auth can-i update deployments -n shop --as=system:serviceaccount:shop:deployer
~~~

Thao tác --as yêu cầu người chạy có quyền impersonate danh tính tương ứng. Kết quả chỉ phản ánh authorization tại thời điểm kiểm tra và không tự chứng minh danh tính đã hoặc chưa bị lạm dụng.

Liệt kê binding và ServiceAccount để phục vụ review:

~~~bash
kubectl get rolebindings,roles -A
kubectl get clusterrolebindings,clusterroles
kubectl get serviceaccounts -A
kubectl get pods -A -o wide
~~~

Kiểm tra ServiceAccount được gắn vào một workload:

~~~bash
kubectl get deployment orders-api -n shop -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

Kiểm tra cấu hình Pod có tự động mount token:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.automountServiceAccountToken}'
kubectl get serviceaccount <service-account-name> -n <namespace> -o yaml
~~~

Không dùng lệnh dump toàn bộ Secret hoặc in token ra terminal chia sẻ. Khi điều tra, ưu tiên tên tài nguyên, metadata, subject, thời điểm và audit event; chỉ đọc giá trị secret khi có lý do rõ ràng và môi trường được kiểm soát.

## 15. Những nhầm lẫn thường gặp

**“Token của Pod chỉ cho phép đọc Kubernetes API.”** Token ServiceAccount có thể được liên kết với quyền cloud hoặc dịch vụ khác qua workload identity. Cần kiểm tra mọi trust relationship của danh tính đó.

**“Không có quyền get Secret thì không thể lấy Secret.”** Quyền tạo Pod hoặc sửa workload có thể tạo đường truy cập gián tiếp đến Secret nếu admission và chính sách khác không ngăn. Cần đánh giá khả năng sử dụng tài nguyên mà workload được phép mount.

**“Credential ngắn hạn không đáng lo nếu bị lộ.”** Token còn hiệu lực vẫn có thể bị lạm dụng. Nếu kẻ tấn công duy trì được quyền truy cập workload, họ có thể yêu cầu token mới.

**“Xóa Pod là đã thu hồi ServiceAccount token.”** Cách thu hồi phụ thuộc token projected hay legacy, bound object, issuer và authenticator. Phải xác minh token cũ bị từ chối.

**“Đổi mật khẩu database là đủ.”** Credential khác như cloud key, registry token, kubeconfig hoặc CI token có thể vẫn bị lộ. Hãy lập danh sách toàn bộ secret có thể bị truy cập.

**“Credential bị lộ nhưng chưa có log bất thường nghĩa là chưa bị dùng.”** Log có thể chưa bật, thiếu dữ liệu hoặc bị xóa. Không có bằng chứng không đồng nghĩa không có hành động.

**“Thu hồi credential là hoàn tất sự cố.”** Workload, RoleBinding, image hoặc thay đổi cấu hình được tạo trước khi revoke có thể vẫn tồn tại. Cần tìm persistence và khôi phục trạng thái tin cậy.

**“Cluster-admin chỉ nguy hiểm trong cluster.”** Cluster-admin có thể đọc Secret và thay workload; các workload đó có thể truy cập cloud, database hoặc hệ thống ngoài cluster. Tác động có thể vượt khỏi cluster.

## 16. Tự kiểm tra

1. Một token ServiceAccount bị lộ. Vì sao cần xem cả RoleBinding, ClusterRoleBinding và workload identity trust trước khi xác định mức độ ảnh hưởng?
2. CI identity chỉ có quyền update Deployment nhưng Deployment chạy Pod có quyền đọc dữ liệu production. Tác động gián tiếp có thể là gì?
3. Vì sao quyền tạo Pod có thể mở rộng phạm vi truy cập dù principal không có quyền get secrets trực tiếp?
4. Một credential chỉ có quyền đọc. Những loại dữ liệu nào vẫn có thể khiến sự cố ở mức nghiêm trọng?
5. Khi nào một sự cố danh tính có thể ảnh hưởng đến registry, cloud account hoặc database ngoài cluster?
6. Vì sao không nên giả định xóa Pod hoặc restart workload sẽ thu hồi mọi token đã bị lộ?
7. Hãy nêu thứ tự xử lý khi phát hiện PAT của pipeline production bị commit vào repository.
8. Sau khi rotate credential, cần kiểm tra những loại persistence nào trước khi tuyên bố cluster đã trở lại trạng thái tin cậy?

Khi đánh giá tác động dựa trên danh tính, quyền hiệu lực, tài sản có thể truy cập và đường lan truyền, người học có thể xác định blast radius thực tế thay vì chỉ nhìn vào loại token bị lộ. Kết hợp least privilege, credential ngắn hạn, audit, containment và rotation giúp giảm khả năng một sự cố ở tài khoản triển khai hoặc workload lan thành sự cố toàn cluster hay cloud.
