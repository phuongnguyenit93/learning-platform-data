# Tài khoản dịch vụ (Service account)

Tài khoản dịch vụ (service account) là danh tính phi con người được ứng dụng, tiến trình, máy ảo, container, pipeline hoặc tác vụ tự động sử dụng để truy cập API và tài nguyên. Tài khoản này có thể đọc dữ liệu, ghi thông tin, gọi dịch vụ khác, triển khai phần mềm hoặc quản lý hạ tầng. Nếu bị cấp quyền quá rộng, dùng chung hoặc không có chủ sở hữu, service account có thể trở thành đường tấn công giúp mở rộng quyền từ một workload bị xâm nhập sang nhiều hệ thống khác.

Service account thường tồn tại lâu hơn một phiên người dùng và có thể hoạt động liên tục mà không có người trực tiếp theo dõi. Credential của nó có thể được lưu trong secret manager, biến môi trường, cấu hình triển khai, pipeline, image hoặc hệ thống của nhà cung cấp. Vì vậy, việc quản lý không dừng ở tạo tài khoản và đặt mật khẩu; cần xác định danh tính đại diện cho workload nào, ai chịu trách nhiệm, được phép làm gì, được sử dụng từ đâu, credential được cấp và thu hồi ra sao, cùng cách phát hiện hoạt động bất thường.

Trong thiết kế bề mặt tấn công danh tính, service account là một tài sản cần được kiểm kê và quản trị như một principal độc lập. Bài học này trình bày cách nhận diện, phân loại, gắn chủ sở hữu, thiết kế quyền tối thiểu, lựa chọn workload identity, quản lý credential, bảo vệ trust relationship, giám sát và kiểm thử các đường truy cập của service account.

## 1. Service account là gì?

**Service account** là danh tính được tạo để một ứng dụng hoặc thành phần tự động xác thực với hệ thống khác. Tên gọi và cách triển khai khác nhau theo nền tảng: service principal, managed identity, workload identity, machine user, robot account, application identity hoặc tài khoản dịch vụ trong hệ điều hành.

Một service account có thể đại diện cho:

- Một API hoặc microservice gọi database hay dịch vụ khác.
- Một worker xử lý message trong queue.
- Một container hoặc workload trong Kubernetes.
- Một máy ảo hoặc function trên nền tảng cloud.
- Một pipeline CI/CD đọc repository và triển khai artifact.
- Một job định kỳ tạo báo cáo hoặc đồng bộ dữ liệu.
- Một hệ thống backup, monitoring hoặc logging.
- Một tích hợp với nhà cung cấp SaaS hoặc API đối tác.

Cần phân biệt các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| User account | Danh tính gắn với một con người | Nhân viên đăng nhập cổng quản trị |
| Service account | Danh tính phi con người cho ứng dụng hoặc tác vụ | order-worker đọc message queue |
| Workload identity | Danh tính được cấp cho workload đang chạy | Pod hoặc cloud function |
| Service principal / application identity | Đối tượng danh tính ứng dụng trong một nền tảng | Ứng dụng được IdP cấp token |
| Credential | Bằng chứng dùng để xác thực danh tính | Certificate, token, secret hoặc key |
| Role / permission | Quyền mà danh tính được phép thực hiện | Đọc bucket hoặc ghi queue |

Service account là principal; credential là phương tiện chứng minh principal đó. Một principal có thể dùng nhiều credential theo môi trường hoặc cơ chế xác thực. Ngược lại, một credential dùng chung cho nhiều workload làm mờ danh tính và khiến việc quy trách nhiệm, thu hồi và giới hạn tác động trở nên khó khăn.

## 2. Vì sao service account thuộc bề mặt tấn công danh tính?

Service account thường có quyền truy cập máy-máy và được sử dụng tự động. Một số tài khoản có thể hoạt động liên tục, không có MFA tương tác và không có người quan sát từng lần sử dụng. Nếu credential bị lộ hoặc trust policy bị cấu hình sai, tác nhân có thể dùng danh tính đó để truy cập dữ liệu hoặc điều khiển hệ thống.

Các rủi ro thường gặp:

- Tài khoản có quyền rộng hơn nhu cầu của workload.
- Một credential được dùng chung giữa nhiều ứng dụng hoặc môi trường.
- Secret được nhúng trong source code, image, pipeline hoặc log.
- Tài khoản không có owner và vẫn hoạt động sau khi ứng dụng bị ngừng.
- Trust policy cho phép workload hoặc repository ngoài dự kiến nhận token.
- Token có audience, scope hoặc thời hạn không phù hợp.
- Service account có thể tạo credential mới hoặc tự cấp thêm quyền.
- Workload bị xâm nhập có thể dùng danh tính của nó để truy cập hệ thống downstream.
- Log không đủ để phân biệt workload hợp lệ và hành vi bị chiếm quyền.

Một service account ít quyền vẫn có thể tạo rủi ro nếu được dùng trên nhiều workload hoặc là mắt xích trong chuỗi truy cập. Đánh giá cần xem quyền trực tiếp, quyền gián tiếp, quan hệ tin cậy và tài nguyên mà workload có thể tác động.

## 3. Phân loại service account

Phân loại giúp xác định mức kiểm soát phù hợp và tránh dùng cùng một mô hình quản lý cho mọi tài khoản.

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Application identity | Ứng dụng gọi API hoặc dịch vụ khác | billing-api đọc dữ liệu khách hàng |
| Workload identity | Danh tính gắn với workload đang chạy | Pod identity hoặc cloud instance identity |
| Database account | Ứng dụng kết nối database | orders_readonly |
| Batch / scheduled job | Tác vụ định kỳ | Job tổng hợp báo cáo mỗi đêm |
| CI/CD identity | Pipeline truy cập repository, registry hoặc môi trường triển khai | release-deployer |
| Infrastructure account | Agent hoặc công cụ quản lý hạ tầng | Backup agent, monitoring collector |
| Integration account | Kết nối tới nhà cung cấp hoặc hệ thống đối tác | API client gửi trạng thái thanh toán |
| Legacy machine user | Tài khoản máy cũ dùng mật khẩu hoặc key tĩnh | Tài khoản đồng bộ trên máy chủ cũ |
| Emergency automation identity | Tác vụ phục hồi được kiểm soát | Workflow khôi phục dịch vụ |

Cần ghi rõ tài khoản nào là danh tính cloud native, tài khoản nào là user được tạo thủ công, tài khoản nào có credential dài hạn và tài khoản nào chỉ tồn tại trong một môi trường. Không dùng nhãn service hoặc system để che giấu chủ sở hữu thực tế.

## 4. Kiểm kê service account

Bắt đầu từ các workload và luồng dữ liệu, sau đó lần theo danh tính mà chúng sử dụng. Kiểm kê chỉ ở IAM có thể bỏ sót tài khoản nằm trong database, hệ điều hành, SaaS hoặc công cụ triển khai.

### 4.1. Nguồn phát hiện

Kết hợp các nguồn có thẩm quyền:

| Nguồn | Nội dung cần thu thập |
|---|---|
| Cloud IAM | User, service principal, role, access key, trust policy và lần sử dụng |
| Kubernetes | ServiceAccount, RoleBinding, ClusterRoleBinding, projected token và workload |
| IdP | Application registration, client, federation và credential |
| Secret manager | Secret gắn với service account, owner, version và policy |
| CI/CD | Pipeline identity, deploy key, runner credential và environment secret |
| Database | User, role, grant, connection account và trạng thái |
| Máy chủ | Local account, scheduled task, SSH key và service chạy nền |
| SaaS | API client, integration user, OAuth grant và quyền tenant |
| CMDB / service catalog | Ứng dụng, owner, môi trường và dependency |
| Runtime inventory | Process, pod, function, VM và danh tính thực tế |
| Audit log | Tạo tài khoản, cấp quyền, phát hành token và sử dụng credential |

Đối chiếu danh sách được cấu hình với danh tính quan sát được tại runtime. Một tài khoản có trong IAM nhưng không có workload tương ứng có thể là tài khoản mồ côi. Một workload có quyền truy cập nhưng không xuất hiện trong danh mục có thể đang dùng danh tính mặc định hoặc cơ chế xác thực không được quản lý.

### 4.2. Trường thông tin trong inventory

Mỗi service account nên có bản ghi metadata tối thiểu:

| Trường | Nội dung |
|---|---|
| Account ID | Định danh duy nhất của principal |
| Tên và loại | Tên dễ hiểu và nền tảng quản lý |
| Workload | Ứng dụng, job hoặc thành phần sử dụng |
| Business owner | Nhóm chịu trách nhiệm về mục đích nghiệp vụ |
| Technical owner | Nhóm chịu trách nhiệm kỹ thuật |
| Custodian | Nhóm quản lý credential và quyền |
| Environment | Development, staging, production |
| Principal / issuer | Định danh và hệ thống phát hành |
| Permissions | Role, scope, resource và action |
| Trust source | Workload, namespace, repository, account hoặc provider được phép nhận danh tính |
| Credential method | Managed identity, federation, certificate, secret hoặc key |
| Secret reference | Tham chiếu tới nơi lưu credential, không lưu giá trị |
| Created / expiry | Ngày tạo và thời điểm hết hạn nếu có |
| Last used | Lần sử dụng gần nhất nếu nguồn hỗ trợ |
| Rotation / revocation | Chính sách thay thế và phương thức thu hồi |
| Dependencies | Dịch vụ, dữ liệu và tài nguyên có thể truy cập |
| Status | Requested, active, suspended, revoked hoặc retired |
| Evidence | Nguồn xác minh và thời điểm rà soát |

Không điền giá trị secret, private key hoặc token vào inventory. Nếu không có dữ liệu lần sử dụng, ghi unknown hoặc not available; không suy luận tài khoản không được dùng.

### 4.3. Phát hiện tài khoản không có chủ sở hữu

Một tài khoản cần được đưa vào danh sách cần xử lý nếu:

- Không xác định được workload sử dụng.
- Owner đã rời tổ chức hoặc nhóm sở hữu không còn tồn tại.
- Không có mục đích nghiệp vụ hoặc ticket tạo tài khoản.
- Credential không có thời hạn hoặc lịch rà soát.
- Không có log sử dụng hoặc nguồn log không rõ.
- Tài khoản có quyền cao nhưng không có phê duyệt.
- Tài khoản vẫn hoạt động sau khi workload đã bị xóa.

Không xóa ngay một tài khoản chỉ vì không thấy hoạt động trong thời gian ngắn. Tác vụ phục hồi hoặc quy trình định kỳ có thể chạy hiếm khi. Trước khi thu hồi, xác minh dependency, owner và phương án rollback.

## 5. Gắn chủ sở hữu và phân định trách nhiệm

Mỗi service account phải có một nhóm chịu trách nhiệm về mục đích và rủi ro. Danh tính máy không thể tự chịu trách nhiệm cho quyết định cấp quyền hoặc việc tiếp tục duy trì nó.

Các vai trò cần xác định:

- **Business owner:** xác nhận nhu cầu nghiệp vụ, dữ liệu và tác động nếu tài khoản bị dừng.
- **Technical owner:** quản lý workload và mã nguồn sử dụng danh tính.
- **IAM owner:** quản lý principal, role, trust policy và quy trình cấp quyền.
- **Credential custodian:** quản lý secret, certificate, key, rotation và revocation.
- **Security owner:** xác định kiểm soát, giám sát và phối hợp ứng phó.
- **Approver:** phê duyệt quyền nhạy cảm hoặc ngoại lệ.

Một nhóm có thể đảm nhiệm nhiều vai trò trong hệ thống nhỏ, nhưng cần phân định người yêu cầu, người phê duyệt và người vận hành cho quyền có tác động lớn. Owner phải được gắn với service catalog hoặc inventory để các thay đổi nhân sự không làm mất dấu trách nhiệm.

## 6. Thiết kế quyền tối thiểu

Service account chỉ nên có quyền cần thiết cho nhiệm vụ cụ thể. Quyền cần giới hạn theo tài nguyên, hành động, môi trường, thời gian và nguồn gọi.

### 6.1. Phạm vi quyền

Với mỗi tài khoản, xác định:

- Resource: bucket, database, queue, API, project, namespace hoặc tenant.
- Action: read, write, publish, consume, deploy, sign, administer.
- Scope: tập dữ liệu hoặc API được phép truy cập.
- Context: môi trường, workload, namespace, repository hoặc thời điểm.
- Delegation: tài khoản có thể cấp quyền hoặc phát hành credential khác không?
- Network path: nguồn kết nối nào được phép nếu kiểm soát mạng có liên quan?

Ví dụ ma trận:

| Service account | Tài nguyên | Quyền được cấp | Quyền không cần |
|---|---|---|---|
| report-reader | Data warehouse | Đọc view báo cáo được chỉ định | Sửa schema, tạo user, xóa bảng |
| order-worker | Queue đơn hàng | Consume message và ack | Quản trị queue, đọc queue khác |
| invoice-uploader | Bucket hóa đơn | Ghi object theo prefix được chỉ định | List toàn bucket, xóa object khác |
| release-deployer | Project production | Triển khai workload được quản lý | Quản trị organization, sửa IAM toàn cục |
| monitor-agent | Metrics endpoint | Đọc metrics cần thiết | Đọc business database hoặc secret |

Tên role không phản ánh đầy đủ quyền. Cần xem policy thực tế, wildcard, inherited permission, resource scope và quyền có thể đạt được qua delegation.

### 6.2. Tách danh tính theo workload và môi trường

Không dùng một service account cho nhiều ứng dụng không liên quan. Mỗi workload nên có danh tính riêng để giới hạn phạm vi ảnh hưởng và hỗ trợ thu hồi độc lập.

Tách biệt tối thiểu:

- Development, staging và production.
- Workload đọc và workload ghi.
- Pipeline build và pipeline deploy.
- Tác vụ vận hành và tác vụ nghiệp vụ.
- Tenant hoặc nhóm tài nguyên có yêu cầu phân tách.
- Tài khoản ứng dụng và tài khoản quản trị nền tảng.

Nếu dùng chung một principal, sự cố ở một consumer có thể ảnh hưởng tất cả consumer khác. Khi buộc phải dùng chung do giới hạn nền tảng cũ, ghi rõ ngoại lệ, owner, phạm vi, biện pháp giám sát và kế hoạch tách.

## 7. Ưu tiên workload identity và federation

Workload identity cho phép nền tảng xác định workload dựa trên môi trường chạy hoặc danh tính đã được liên kết. Federation cho phép workload trao đổi bằng chứng danh tính với IdP để nhận token ngắn hạn mà không cần giữ secret dài hạn.

Các phương thức thường gặp:

| Phương thức | Cách hoạt động | Điểm cần bảo vệ |
|---|---|---|
| Managed identity | Cloud provider cấp danh tính gắn với resource | Quyền gán identity và metadata endpoint |
| Workload identity federation | Workload chứng minh danh tính với IdP để nhận token | Trust condition, issuer, subject và audience |
| Kubernetes projected token | Pod nhận token có audience và thời hạn | ServiceAccount binding, namespace và token projection |
| mTLS client certificate | Workload chứng minh danh tính bằng certificate | Private key, CA trust và rotation |
| Static client secret | Ứng dụng dùng secret dài hạn để xác thực | Vault, phân phối, rotation và revocation |
| Access key / API key | Credential tĩnh do nền tảng hoặc nhà cung cấp phát hành | Scope, expiry, secret storage và lần sử dụng |

Ưu tiên managed identity hoặc federation khi nền tảng hỗ trợ vì chúng giảm nhu cầu lưu credential dài hạn. Tuy nhiên, federation không tự động an toàn: trust policy quá rộng có thể cho phép repository, namespace hoặc workload ngoài dự kiến nhận token.

### 7.1. Kiểm tra trust policy

Trust policy nên giới hạn:

- Issuer được tin cậy.
- Audience mà token phải hướng tới.
- Subject hoặc workload identity cụ thể.
- Repository, branch, workflow hoặc deployment environment nếu là CI/CD.
- Cloud account, namespace, service account hoặc cluster.
- Thời hạn và điều kiện phát hành token.
- Quyền mà principal được nhận sau khi federation thành công.

Không dùng wildcard rộng nếu có thể xác định subject cụ thể. Khi đổi repository, namespace, cluster hoặc provider, rà soát lại trust relationship.

## 8. Quản lý credential và secret

Khi không thể dùng workload identity hoặc federation, credential phải được quản lý như tài sản nhạy cảm.

Nguyên tắc:

- Lưu secret trong secret manager hoặc vault được phê duyệt.
- Không commit secret vào repository hoặc file cấu hình.
- Không nhúng credential vào container image, package hoặc artifact.
- Không ghi token, password hoặc private key vào log.
- Giới hạn quyền đọc secret cho đúng workload và môi trường.
- Dùng credential riêng cho từng consumer.
- Đặt thời hạn và chính sách xoay vòng.
- Theo dõi việc đọc, cập nhật, xuất và thu hồi secret.
- Tránh truyền secret thủ công qua chat, email hoặc ticket.
- Có quy trình thu hồi session và token đã phát hành khi cần.

Biến môi trường và mounted file có thể thuận tiện nhưng cần kiểm soát quyền truy cập tiến trình, debug dump, crash report và công cụ quan sát. Không cho phép người dùng hoặc workload không liên quan đọc cấu hình runtime chứa secret.

### 8.1. Xoay vòng credential

Quy trình rotation cần biết tất cả consumer trước khi thay credential:

1. Xác định owner, consumer, target và dependency.
2. Tạo credential mới với quyền tương đương hoặc hẹp hơn.
3. Lưu credential mới trong vault hoặc cơ chế phân phối an toàn.
4. Cập nhật workload và xác minh kết nối.
5. Theo dõi lỗi xác thực và việc sử dụng credential cũ.
6. Thu hồi credential cũ sau khi chuyển đổi.
7. Kiểm tra session, token hoặc cache liên quan.
8. Cập nhật inventory và bằng chứng hoàn tất.

Không để hai credential cùng hoạt động vô thời hạn trong thời gian chuyển đổi. Với certificate hoặc khóa ký, cần tính tới trust chain, thời gian overlap, khả năng rollback và tác động tới consumer.

### 8.2. Credential bị lộ

Khi nghi ngờ credential service account bị lộ:

- Xác định principal, issuer, scope, consumer và tài nguyên có thể truy cập.
- Thu hồi hoặc vô hiệu hóa credential và trust relationship liên quan.
- Hủy session hoặc token có thể tiếp tục hoạt động.
- Kiểm tra audit log và dấu hiệu sử dụng bất thường.
- Xác định workload, image, pipeline hoặc repository có thể chứa bản sao.
- Phát hành credential thay thế với scope tối thiểu.
- Cập nhật mọi consumer và xác minh credential cũ không còn được chấp nhận.
- Kiểm tra hành động tạo quyền hoặc credential mới trong khoảng thời gian bị ảnh hưởng.
- Cập nhật inventory và khắc phục nguyên nhân lộ lọt.

Không chỉ xóa secret khỏi cấu hình rồi coi sự cố đã được xử lý. Credential đã lộ cần được thu hồi tại issuer hoặc hệ thống đích.

## 9. Service account trên Kubernetes

Trong Kubernetes, ServiceAccount cung cấp danh tính cho Pod. Pod có thể dùng token của ServiceAccount để gọi Kubernetes API hoặc dịch vụ bên ngoài nếu token được cấu hình cho mục đích đó.

Các điểm cần kiểm tra:

- ServiceAccount nào được gán cho từng Pod?
- Pod có đang dùng default ServiceAccount không?
- Có cần tự động mount token hay không?
- Role và ClusterRole cấp những verb, resource và namespace nào?
- RoleBinding hoặc ClusterRoleBinding nào gắn principal với quyền?
- Workload có thể tạo Pod dùng ServiceAccount khác không?
- Có quyền đọc Secret hoặc tạo privileged workload không?
- Token có audience và thời hạn phù hợp không?
- Namespace có được phân tách theo mức tin cậy không?

Nguyên tắc:

- Tạo ServiceAccount riêng cho workload cần quyền.
- Tắt tự động mount token nếu workload không cần gọi API Kubernetes.
- Dùng RoleBinding theo namespace khi đủ; tránh ClusterRoleBinding rộng.
- Cấp đúng verb và resource cần thiết.
- Dùng projected service account token có thời hạn và audience phù hợp khi nền tảng hỗ trợ.
- Không lưu token lâu dài trong image hoặc repository.
- Kiểm soát quyền tạo Pod, sửa ServiceAccount và gắn role.
- Giám sát thay đổi RoleBinding, ClusterRoleBinding và service account token.

Quyền tạo workload có thể tạo đường nâng quyền gián tiếp. Một principal không có quyền đọc Secret vẫn có thể có khả năng tạo Pod chạy bằng ServiceAccount có quyền cao; vì vậy cần đánh giá cả quyền điều khiển workload và quyền gán danh tính.

## 10. Service account trên cloud

Cloud IAM thường cung cấp service account hoặc service principal để workload gọi control plane và dịch vụ dữ liệu. Cần hiểu quan hệ giữa danh tính, role, resource policy và trust policy.

Các câu hỏi rà soát:

- Workload nào được gắn với identity?
- Ai có thể attach hoặc impersonate identity đó?
- Role có wildcard hoặc quyền quản trị không?
- Có quyền tạo key hoặc phát hành token không?
- Có cross-account trust hoặc delegation không?
- Metadata service có thể truy cập từ workload không mong muốn không?
- Quyền được kế thừa từ organization, project hoặc folder nào?
- Log có thể xác định workload và principal thực hiện hành động không?

Không cấp quyền owner, administrator hoặc quyền tương đương chỉ để tránh lỗi triển khai. Tách quyền deploy, runtime, monitoring và data access. Khi có thể, dùng role theo tài nguyên cụ thể và token ngắn hạn.

Nếu nền tảng có cơ chế impersonation, cần kiểm soát ai được impersonate principal nào, trong điều kiện nào và hành động đó được ghi log ra sao. Quyền impersonate service account có thể tương đương với việc nhận toàn bộ quyền của principal đó.

## 11. Service account trong CI/CD và chuỗi cung ứng

Pipeline thường cần truy cập repository, package registry, artifact store và môi trường triển khai. Danh tính pipeline có thể có quyền rất lớn nếu dùng token dài hạn hoặc role dùng chung.

Thiết kế an toàn:

- Tách identity cho build, publish và deploy.
- Ưu tiên OIDC federation thay cho cloud key tĩnh.
- Giới hạn trust theo repository, branch, workflow và environment.
- Dùng runner cô lập, hạn chế quyền filesystem và network.
- Tách quyền sửa pipeline khỏi quyền phê duyệt release.
- Chỉ cấp quyền production cho workflow được bảo vệ.
- Giới hạn scope của package registry và artifact store.
- Không để pull request từ nguồn không tin cậy truy cập secret production.
- Ghi nhận principal, workflow, artifact và deployment event.
- Thu hồi identity khi repository, runner hoặc dự án bị ngừng.

Một pipeline có thể không trực tiếp đọc dữ liệu khách hàng nhưng vẫn có quyền triển khai workload có thể đọc dữ liệu đó. Phải đánh giá đường tấn công qua artifact, image, deployment role và runtime identity.

## 12. Service account cho database, queue và tích hợp

### 12.1. Database account

Tách account đọc và ghi khi nghiệp vụ cho phép. Không dùng tài khoản DBA cho kết nối runtime thông thường. Giới hạn schema, bảng, view, stored procedure và thao tác cần thiết. Dùng credential riêng theo ứng dụng và môi trường; theo dõi kết nối, quyền mới và truy vấn bất thường.

### 12.2. Message queue và event bus

Producer chỉ cần quyền publish vào topic hoặc queue được chỉ định; consumer chỉ cần quyền consume và ack. Không cấp quyền quản trị toàn bộ broker cho workload chỉ xử lý một luồng sự kiện.

Kiểm tra cả dead-letter queue, replay, subscription và quyền tạo consumer. Message có thể chứa dữ liệu tenant hoặc lệnh nghiệp vụ; consumer cần xác minh nguồn, schema và quyền tác động tới tài nguyên.

### 12.3. Tích hợp bên thứ ba

Với API client hoặc integration account, ghi nhận nhà cung cấp, tenant, dữ liệu trao đổi, OAuth scope, credential reference, owner và cách thu hồi ở cả hai phía. Khi chấm dứt tích hợp, thu hồi API key, OAuth grant, webhook secret và tài khoản dịch vụ liên quan.

## 13. Trust boundary và đường tấn công

Service account thường tạo cầu nối giữa các vùng tin cậy. Một workload bị xâm nhập có thể dùng identity của nó để truy cập tài nguyên downstream. Nếu identity có quyền rộng hoặc có thể impersonate identity khác, phạm vi ảnh hưởng tăng lên.

Mô hình hóa đường đi:

- **Nguồn:** workload, container, VM, pipeline hoặc repository.
- **Principal:** service account hoặc workload identity.
- **Credential / trust:** token, certificate, key hoặc federation.
- **Permission:** role, scope, resource và action.
- **Target:** API, database, cloud resource hoặc tenant.
- **Mục tiêu cuối:** dữ liệu nhạy cảm, quyền quản trị, khả năng triển khai hoặc tạo credential mới.

Ví dụ:

~~~mermaid
flowchart LR
    SRC[Repository hoặc runner bị xâm nhập] --> CI[CI workload]
    CI -->|Federation trust| IDP[Identity provider]
    IDP -->|Token ngắn hạn| SA[Deploy service account]
    SA -->|Deploy permission| CLOUD[Cloud control plane]
    CLOUD --> APP[Production workload]
    APP -->|Runtime identity| DB[(Customer database)]
    SA -->|Audit event| LOG[Central audit log]
    APP -->|Access event| LOG
~~~

Đường này minh họa vì sao quyền pipeline và runtime cần được phân tách. Nếu deploy identity có thể sửa IAM hoặc đọc database trực tiếp, một sự cố ở CI/CD có thể lan rộng hơn mục tiêu triển khai.

### 13.1. Các kiểu đường tấn công

- Lộ secret trong repository dẫn tới API hoặc cloud access.
- Quyền tạo Pod cho phép gắn ServiceAccount có đặc quyền.
- Quyền impersonate cho phép nhận token của principal khác.
- Trust policy federation quá rộng cho phép workload ngoài dự kiến nhận token.
- Service account dùng chung làm một workload bị xâm nhập ảnh hưởng các consumer khác.
- Quyền đọc secret dẫn tới credential thứ cấp và truy cập downstream.
- Pipeline bị sửa để phát hành workload chạy bằng runtime identity có quyền cao.
- Quyền sửa audit policy hoặc log sink làm suy giảm khả năng điều tra.

Xác minh từng cạnh bằng policy, cấu hình, log hoặc kiểm thử được phê duyệt. Không kết luận đường tấn công khả thi chỉ dựa vào tên role hoặc sơ đồ.

## 14. Phát hiện và giám sát hoạt động service account

Log cần giúp xác định principal nào đã thực hiện hành động, từ workload nào, tới tài nguyên nào và theo quyền nào.

Các sự kiện cần ghi nhận:

- Tạo, sửa, vô hiệu hóa hoặc xóa service account.
- Tạo, xoay vòng hoặc thu hồi key và certificate.
- Gán hoặc thay đổi role, policy và trust relationship.
- Phát hành token, impersonation và federation.
- Đọc secret hoặc sử dụng credential.
- Gọi API và thao tác trên dữ liệu nhạy cảm.
- Thay đổi ServiceAccount, RoleBinding và ClusterRoleBinding.
- Thay đổi pipeline, runner hoặc deployment identity.
- Sử dụng identity từ nguồn, môi trường hoặc thời điểm bất thường.

Trường log phù hợp:

| Trường | Mục đích |
|---|---|
| Principal ID | Danh tính service account |
| Workload identity | Workload, namespace, repository hoặc VM liên quan |
| Issuer / audience | Nguồn phát hành và đối tượng nhận token |
| Source context | IP, cluster, account hoặc runner đã xác minh |
| Action | API hoặc hành động nghiệp vụ |
| Resource | Tài nguyên bị tác động |
| Permission context | Role, scope hoặc policy reference |
| Timestamp | Thời điểm |
| Result | Thành công, thất bại hoặc bị từ chối |
| Correlation ID | Liên kết request và sự kiện |

Không ghi token, private key hoặc secret vào log. Bảo vệ audit log ở nơi principal được giám sát không thể tự ý sửa hoặc xóa. Phân tách quyền quản trị identity và quyền quản trị hệ thống log.

### 14.1. Tín hiệu cảnh báo

- Service account đăng nhập từ môi trường chưa từng được phê duyệt.
- Token được phát hành cho audience hoặc subject bất thường.
- Tài khoản bắt đầu truy cập tài nguyên mới.
- Số lượng request, dữ liệu đọc hoặc thao tác ghi tăng đột biến.
- Có hành động tạo key, role hoặc principal mới.
- Workload sử dụng quyền quản trị không phù hợp chức năng.
- Credential cũ vẫn được dùng sau rotation.
- Identity hoạt động sau khi workload đã bị xóa.
- Có nỗ lực impersonate service account khác.
- Trust policy hoặc role binding thay đổi ngoài quy trình.

Cảnh báo cần gắn với owner và quy trình xử lý. Một tài khoản có hoạt động bất thường cần được xác minh trước khi khóa nếu việc khóa có thể làm gián đoạn dịch vụ trọng yếu; khi có dấu hiệu xâm nhập rõ ràng, kích hoạt quy trình containment đã được phê duyệt.

## 15. Vòng đời service account

Service account cần được quản lý từ yêu cầu đến khi loại bỏ. Tài khoản không nên tồn tại chỉ vì chưa ai nhớ xóa nó.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Provisioned
    Provisioned --> Active
    Active --> Review
    Review --> Active
    Active --> Suspended
    Suspended --> Active
    Active --> Revoked
    Suspended --> Revoked
    Revoked --> Retired
    Retired --> [*]
~~~

### 15.1. Yêu cầu và phê duyệt

Yêu cầu tạo service account cần nêu:

- Workload và mục đích sử dụng.
- Owner nghiệp vụ và owner kỹ thuật.
- Môi trường và tài nguyên đích.
- Action, scope và quyền cần thiết.
- Phương thức xác thực dự kiến.
- Nguồn workload được phép nhận identity.
- Thời hạn hoặc điều kiện rà soát.
- Cách thu hồi và tác động khi tài khoản bị dừng.

Người phê duyệt cần kiểm tra nhu cầu, quyền và khả năng sử dụng danh tính hiện có. Không tạo account mới chỉ để tránh quy trình cấp quyền nếu một identity được quản lý phù hợp đã đáp ứng yêu cầu.

### 15.2. Provisioning và kích hoạt

Tạo principal bằng hệ thống quản lý danh tính có thẩm quyền. Gán role tối thiểu, trust condition cụ thể và owner. Cấu hình workload sử dụng identity, kiểm tra đúng environment và ghi nhận metadata. Credential phải được phân phối qua cơ chế an toàn.

### 15.3. Rà soát định kỳ

Rà soát owner, consumer, permission, last used, trust source, credential và dependency. Tài khoản không có hoạt động cần được điều tra theo chu kỳ phù hợp với loại workload. Tài khoản có quyền cao cần rà soát thường xuyên hơn và có bằng chứng phê duyệt.

### 15.4. Thu hồi và retirement

Khi workload bị ngừng hoặc owner xác nhận không còn nhu cầu:

1. Xác định dependency và lịch dừng.
2. Dừng cấp token hoặc credential mới.
3. Thu hồi key, certificate, session và trust relationship.
4. Xóa role binding hoặc permission không còn cần.
5. Xác minh request sử dụng identity cũ bị từ chối.
6. Kiểm tra log cho hoạt động sau thời điểm thu hồi.
7. Cập nhật inventory và trạng thái retired.

Không xóa principal trước khi hiểu quan hệ phụ thuộc nếu việc xóa có thể làm mất khả năng điều tra hoặc gây gián đoạn ngoài dự kiến.

## 16. Kiểm thử service account có phạm vi

Kiểm thử cần xác minh quyền đúng và đường trust đúng mà không truy cập dữ liệu hoặc hệ thống ngoài phạm vi.

### 16.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Workload hợp lệ | Nhận identity và gọi tài nguyên được cấp | Được phép trong đúng scope |
| Workload khác | Thử dùng trust relationship không dành cho nó | Bị từ chối |
| Sai audience | Dùng token không dành cho service đích | Bị từ chối |
| Sai namespace hoặc repository | Workload không khớp trust condition | Không nhận được token |
| Quyền vượt scope | Gọi action hoặc resource không được cấp | Bị từ chối |
| Credential hết hạn | Dùng token hoặc certificate hết hạn | Không được chấp nhận |
| Credential bị thu hồi | Dùng key hoặc principal đã vô hiệu hóa | Bị từ chối |
| Workload bị xóa | Kiểm tra identity và binding còn sót | Không còn đường truy cập |
| Service account không owner | Rà soát nguồn và trách nhiệm | Được đưa vào backlog xử lý |

### 16.2. Phương pháp kiểm tra

- Rà soát policy và role binding ở chế độ chỉ đọc.
- Đối chiếu workload identity với workload đang chạy.
- Kiểm tra secret reference và quyền đọc vault.
- Xác minh audience, issuer, subject và expiry của token thử nghiệm.
- Kiểm tra log cấp token và sử dụng API.
- Dùng principal thử nghiệm trong tenant hoặc môi trường do tổ chức kiểm soát.
- Kiểm tra quyền thu hồi và trạng thái sau rotation.
- Xác minh một workload không thể impersonate principal ngoài phạm vi.

### 16.3. Giới hạn an toàn

- Không dùng credential production thật trong test nếu không được phê duyệt.
- Không sao chép secret hoặc token vào báo cáo.
- Không thử truy cập dữ liệu khách hàng ngoài phạm vi.
- Không thay đổi role hoặc xóa service account production trong kiểm thử thông thường.
- Không tạo workload đặc quyền để chứng minh khả năng nâng quyền trên cluster thật.
- Giới hạn request rate và thời gian.
- Dừng khi phát hiện quyền truy cập vượt phạm vi và báo owner.
- Lưu bằng chứng đã che dữ liệu nhạy cảm.

Nếu cần kiểm thử hành vi có thể gây tác động lớn, dùng staging hoặc test environment có cấu hình tương đương và dữ liệu giả lập.

## 17. Quản lý thay đổi và ngoại lệ

Service account thay đổi khi workload được triển khai, chuyển môi trường, đổi owner, thêm dependency hoặc ngừng hoạt động. Mỗi thay đổi cần cập nhật inventory và policy.

Các sự kiện kích hoạt rà soát:

- Thêm hoặc xóa workload.
- Đổi repository, branch, runner, cluster hoặc namespace.
- Thay đổi cloud account, project hoặc subscription.
- Thêm resource hoặc action vào role.
- Thay đổi issuer, audience hoặc federation condition.
- Thay đổi credential method, certificate hoặc secret.
- Thêm nhà cung cấp hoặc tích hợp.
- Thay đổi dữ liệu mà workload có thể truy cập.
- Nhân sự hoặc nhóm owner thay đổi.
- Ngừng ứng dụng hoặc migration sang identity mới.

Nếu chưa thể loại bỏ credential tĩnh hoặc tách service account dùng chung, ghi nhận ngoại lệ gồm lý do, phạm vi, owner, kiểm soát bù, hạn xử lý và điều kiện đóng ngoại lệ. Không để ngoại lệ không có ngày rà soát.

Các chỉ số quản lý có thể gồm:

- Tỷ lệ service account có owner và workload rõ ràng.
- Tỷ lệ identity dùng managed identity hoặc federation.
- Số tài khoản có quyền wildcard hoặc admin.
- Số credential tĩnh quá hạn hoặc không có rotation policy.
- Số account không có consumer hoặc last-used evidence.
- Thời gian thu hồi identity sau khi workload ngừng.
- Số trust relationship có wildcard hoặc subject quá rộng.
- Số sự kiện impersonation hoặc token issuance bất thường.
- Tỷ lệ service account có audit log đầy đủ.
- Số ngoại lệ quá hạn.

Chỉ số cần được diễn giải cùng bối cảnh. Một tỷ lệ federation cao không chứng minh trust policy đúng; một tài khoản có owner vẫn có thể có quyền quá rộng.

## 18. Ví dụ: service account cho order worker

Một nền tảng thương mại có worker đọc message từ queue đơn hàng, truy vấn một số trường trong database và gọi API vận chuyển. Worker chạy trên Kubernetes production.

Thiết kế ban đầu dùng một service account chung cho nhiều worker, có quyền đọc nhiều secret và truy cập toàn bộ database. Nếu một worker bị xâm nhập, tác nhân có thể dùng credential chung để gọi API khác và đọc dữ liệu không liên quan.

Thiết kế được cải thiện:

1. Tạo workload identity riêng cho order-worker.
2. Ràng buộc identity với namespace và ServiceAccount cụ thể.
3. Dùng projected token có audience và thời hạn phù hợp.
4. Chỉ cho phép consume queue đơn hàng.
5. Cấp database role chỉ đọc các view cần thiết.
6. Cấp API scope cập nhật shipment cho đối tác được chỉ định.
7. Không cho worker đọc secret của workload khác.
8. Ghi log principal, queue, resource và action.
9. Gắn owner kỹ thuật là nhóm Commerce Platform và owner nghiệp vụ là nhóm Order Operations.
10. Có quy trình thu hồi identity khi worker bị thay thế hoặc namespace bị ngừng.

Sơ đồ:

~~~mermaid
flowchart LR
    POD[Order worker Pod] -->|ServiceAccount binding| WI[Workload identity]
    WI -->|Federated token| IAM[Identity provider]
    IAM -->|Scoped permission| QUEUE[Order queue]
    IAM -->|Read-only role| DB[(Order data views)]
    IAM -->|Shipment update scope| API[Carrier API]
    WI -->|Identity event| LOG[Audit log]
    QUEUE -->|Message| POD
    DB -->|Limited data| POD
    API -->|Shipment status| POD
~~~

Nếu Pod bị xâm nhập, danh tính chỉ mở quyền tới queue, view dữ liệu và API đã chỉ định. Nhóm có thể thu hồi identity mà không cần thay credential của các worker khác. Audit log giúp xác định các request được thực hiện bởi principal này và hỗ trợ điều tra.

## 19. Sai lầm thường gặp

**Dùng service account mặc định cho mọi workload.** Các workload kế thừa cùng quyền và cùng phạm vi ảnh hưởng. Tạo identity riêng theo ứng dụng và nhiệm vụ.

**Không có owner.** Khi credential bị lộ hoặc cần thu hồi, không ai chịu trách nhiệm. Gắn business owner và technical owner ngay từ lúc tạo.

**Cấp quyền admin để tránh lỗi.** Quyền rộng khiến một workload bị xâm nhập có thể tác động toàn hệ thống. Xác định resource và action cần thiết.

**Dùng key tĩnh khi đã có workload identity.** Key dài hạn tăng nguy cơ lộ lọt và chi phí rotation. Ưu tiên managed identity hoặc federation khi phù hợp.

**Trust policy dùng wildcard rộng.** Workload ngoài dự kiến có thể nhận token. Ràng buộc issuer, subject, audience và nguồn cụ thể.

**Chỉ kiểm tra quyền trực tiếp.** Quyền tạo Pod, sửa pipeline hoặc impersonate principal có thể dẫn tới quyền gián tiếp. Đánh giá toàn bộ đường tấn công.

**Nhúng secret trong image hoặc repository.** Giá trị có thể tồn tại trong layer, history, cache và bản clone. Thu hồi credential và xử lý mọi bản sao.

**Không tách môi trường.** Credential staging có thể truy cập production hoặc ngược lại. Tách principal và trust condition theo môi trường.

**Không rà soát tài khoản cũ.** Workload đã xóa có thể để lại principal và credential còn hoạt động. Đối chiếu inventory với runtime và quy trình offboarding.

**Tin rằng token ngắn hạn không thể bị lạm dụng.** Token vẫn có thể được sử dụng trong thời gian hiệu lực. Giới hạn audience, scope, subject và theo dõi hành vi.

**Chỉ giám sát đăng nhập của con người.** Service account có thể thực hiện hành động đặc quyền mà không có tương tác người dùng. Thu thập audit event cho cả machine identity.

**Xóa tài khoản mà không kiểm tra dependency.** Có thể gây gián đoạn và mất dấu vết điều tra. Xác minh consumer, thu hồi có kế hoạch và lưu metadata retirement.

## 20. Checklist rà soát service account

- [ ] Đã kiểm kê service account trong IAM, cloud, Kubernetes, database, CI/CD và SaaS.
- [ ] Mỗi principal có định danh, workload, môi trường và owner.
- [ ] Business owner, technical owner và custodian được phân định.
- [ ] Mỗi account chỉ phục vụ một workload hoặc nhiệm vụ có liên quan rõ ràng.
- [ ] Quyền được giới hạn theo resource, action, scope và environment.
- [ ] Không có quyền admin hoặc wildcard không có lý do được phê duyệt.
- [ ] Managed identity hoặc federation được ưu tiên khi nền tảng hỗ trợ.
- [ ] Trust policy giới hạn issuer, subject, audience và workload.
- [ ] Credential tĩnh được lưu trong vault và có rotation/revocation policy.
- [ ] Secret không nằm trong repository, image, artifact hoặc log.
- [ ] Service account và credential được tách theo môi trường.
- [ ] Kubernetes ServiceAccount, RoleBinding và token projection được rà soát.
- [ ] Pipeline identity được tách khỏi runtime identity.
- [ ] Database, queue và vendor integration có scope tối thiểu.
- [ ] Có log cho token issuance, impersonation, permission change và API usage.
- [ ] Có cảnh báo cho hành vi bất thường và credential cũ.
- [ ] Có quy trình ứng phó khi workload hoặc credential bị xâm nhập.
- [ ] Tài khoản mồ côi được xác minh trước khi thu hồi.
- [ ] Thay đổi workload, owner và dependency kích hoạt rà soát.
- [ ] Ngoại lệ có owner, kiểm soát bù và ngày xem xét.

## 21. Đầu ra cần có

Một hoạt động quản lý service account nên tạo ra:

1. **Service account inventory:** principal, loại, workload, môi trường, trạng thái và nguồn xác minh.
2. **Ma trận sở hữu:** business owner, technical owner, IAM owner, custodian và approver.
3. **Ma trận quyền:** resource, action, scope, context và quyền bị loại trừ.
4. **Bản đồ trust relationship:** issuer, subject, audience, federation condition và workload binding.
5. **Danh mục credential:** phương thức xác thực, secret reference, expiry, rotation và revocation.
6. **Bản đồ dependency:** service account truy cập dịch vụ, dữ liệu và tài nguyên nào.
7. **Đánh giá đường tấn công:** điểm bắt đầu, quyền trung gian, khả năng lan rộng và kiểm soát.
8. **Kế hoạch kiểm thử:** principal thử nghiệm, positive/negative case và giới hạn.
9. **Kế hoạch giám sát:** audit event, cảnh báo, chỉ số và owner xử lý.
10. **Quy trình vòng đời:** yêu cầu, phê duyệt, provisioning, rà soát, thu hồi và retirement.
11. **Danh sách ngoại lệ:** tài khoản dùng chung, key tĩnh, quyền rộng hoặc account chưa rõ owner.

Các đầu ra cần liên kết được service account với workload thực tế, credential hoặc trust relationship mà nó sử dụng, quyền được cấp và tài nguyên có thể truy cập. Khi workload được triển khai hoặc ngừng hoạt động, nhóm có thể xác định identity nào cần tạo, thay đổi hoặc thu hồi.

Service account là một phần quan trọng của bề mặt tấn công danh tính vì nó nối ứng dụng với dữ liệu và hạ tầng. Khi mỗi danh tính máy có owner rõ ràng, quyền tối thiểu, trust condition cụ thể, credential được quản lý và hoạt động được giám sát, tổ chức có thể giới hạn phạm vi ảnh hưởng của workload bị xâm nhập và giảm các đường leo thang quyền giữa các hệ thống.

