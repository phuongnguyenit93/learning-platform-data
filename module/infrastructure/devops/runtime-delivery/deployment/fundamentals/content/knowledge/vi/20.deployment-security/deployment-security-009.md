# Ghi nhận thao tác và thu hồi quyền truy cập tạm thời

Quá trình triển khai thường cần quyền cao hơn hoạt động vận hành thông thường. Một pipeline có thể cần cập nhật workload, đọc secret, thay đổi cấu hình mạng hoặc chạy migration; kỹ sư trực ca đôi khi cần quyền quản trị khẩn cấp để khôi phục dịch vụ. Nếu quyền này được cấp rộng và giữ lại sau khi công việc kết thúc, một credential bị lộ hoặc một thao tác nhầm có thể ảnh hưởng đến nhiều môi trường.

Vì vậy, bảo mật triển khai cần kiểm soát toàn bộ vòng đời của quyền truy cập: ai hoặc workload nào được cấp quyền, quyền áp dụng ở đâu, được dùng trong bao lâu, thao tác nào đã xảy ra và cách thu hồi sau khi hoàn tất. Audit trail phải đủ tin cậy để tái dựng sự kiện, còn quy trình thu hồi phải xử lý cả quyền IAM, phiên đăng nhập, token và credential đã phát hành. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hai năng lực này giúp hoạt động triển khai có thể truy vết và giới hạn ảnh hưởng khi xảy ra sự cố.

## 1. Vì sao phải ghi nhận thao tác triển khai?

Một lần phát hành có thể tác động đến image đang chạy, cấu hình, database, routing, secret và quyền truy cập. Khi có lỗi, nhóm cần trả lời được:

- Ai hoặc workload nào đã khởi tạo thay đổi?
- Danh tính đó được xác thực bằng cơ chế nào?
- Quyền nào đã được sử dụng và ai đã phê duyệt?
- Thay đổi nhắm đến môi trường, cluster, namespace hoặc tài nguyên nào?
- Release ID, commit và artifact digest nào liên quan?
- Lệnh hoặc API nào đã được gọi, vào thời điểm nào?
- Kết quả là thành công, thất bại, bị từ chối hay chưa xác định?
- Quyền tạm thời đã được thu hồi và xác minh chưa?

Nếu chỉ lưu log ứng dụng, những thông tin này thường không đầy đủ. Audit trail kết nối danh tính, quyết định cấp quyền và hành động quản trị thành một chuỗi có thể kiểm tra. Nó hỗ trợ điều tra sự cố, phát hiện truy cập bất thường, chứng minh việc tuân thủ quy trình và cải thiện kiểm soát triển khai.

## 2. Phân biệt audit log với log ứng dụng và metrics

Ba loại dữ liệu quan sát có mục đích khác nhau:

| Loại dữ liệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Application log | Ứng dụng đã xử lý điều gì và gặp lỗi ở đâu? | Request thất bại, lỗi kết nối database |
| Metrics | Hệ thống đang hoạt động với mức tải và chất lượng nào? | Error rate, latency, CPU, số replica |
| Audit log | Danh tính nào đã thực hiện hoặc yêu cầu thay đổi gì? | Ai cấp quyền production, ai cập nhật Deployment |

Audit log tập trung vào hành động có ý nghĩa về bảo mật và quản trị. Một lần cập nhật IAM role, tạo access key, đọc secret, thay đổi policy hoặc xóa resource cần có dấu vết phù hợp. Không phải mọi dòng debug đều là audit event; ngược lại, một số hành động nhạy cảm cần audit ngay cả khi không tạo lỗi ứng dụng.

Audit event nên được ghi tại lớp có thẩm quyền xác nhận hành động, chẳng hạn identity provider, cloud control plane, Kubernetes audit subsystem, hệ thống quản lý secret hoặc nền tảng CI/CD. Log do một tiến trình tự khai báo rằng nó đã thực hiện hành động có thể hữu ích, nhưng không thay thế bằng chứng từ hệ thống đích.

## 3. Danh tính người dùng và danh tính workload

Một thao tác triển khai có thể được thực hiện bởi con người hoặc tự động hóa. Cần phân biệt:

- **Human identity:** kỹ sư, người phê duyệt, quản trị viên hoặc người trực ca đăng nhập bằng tài khoản cá nhân.
- **Workload identity:** pipeline, runner, controller, service account hoặc ứng dụng dùng danh tính máy để gọi API.
- **Federated identity:** danh tính được ánh xạ từ một hệ thống xác thực khác, ví dụ CI provider dùng OIDC để nhận quyền ở cloud.
- **Break-glass identity:** danh tính khẩn cấp được bảo vệ riêng, chỉ dùng khi cơ chế truy cập thông thường không khả dụng.

Không nên dùng chung một tài khoản cá nhân cho cả nhóm hoặc một credential quản trị tĩnh cho mọi pipeline. Danh tính riêng giúp quy trách nhiệm, giới hạn quyền, thu hồi đúng đối tượng và phân tích được hành vi bất thường.

Với workload, cần đặt tên và metadata có thể truy vết về repository, pipeline, service, môi trường và owner. Một service account dùng chung cho nhiều ứng dụng làm giảm khả năng phân biệt nguồn gốc của hành động và tăng phạm vi ảnh hưởng khi credential bị lộ.

## 4. Nguyên tắc cấp quyền tối thiểu

Quyền cần đủ để hoàn thành nhiệm vụ đã xác định, trong phạm vi tài nguyên và khoảng thời gian cần thiết. Đây là nguyên tắc least privilege.

Khi thiết kế quyền triển khai, cần xác định:

- **Subject:** ai hoặc workload nào được cấp quyền.
- **Action:** thao tác nào được phép, chẳng hạn đọc, tạo, cập nhật hoặc xóa.
- **Resource:** tài nguyên cụ thể hoặc nhóm tài nguyên áp dụng.
- **Scope:** môi trường, account, project, cluster, namespace hoặc tenant.
- **Condition:** điều kiện bổ sung như thời gian, nguồn yêu cầu, nhãn hoặc approval.
- **Duration:** thời điểm bắt đầu và kết thúc quyền nếu hệ thống hỗ trợ.

Ví dụ, pipeline cập nhật một Deployment trong namespace của dịch vụ có thể không cần quyền quản trị toàn cluster, quyền đọc mọi Secret hoặc quyền xóa PersistentVolume. Phân quyền theo resource và verb giúp giới hạn thiệt hại khi pipeline hoặc token bị xâm phạm.

Quyền tối thiểu cần được kiểm tra cả khi cấp và khi thay đổi workflow. Một pipeline mới có thể cần quyền bổ sung; thay đổi đó phải được review thay vì âm thầm dùng credential quản trị rộng hơn.

## 5. Quyền truy cập tạm thời và Just-in-Time access

Just-in-Time (JIT) access là mô hình cấp quyền trong thời gian giới hạn khi có nhu cầu cụ thể. Người yêu cầu nêu lý do, phạm vi và thời lượng; hệ thống hoặc người có thẩm quyền xác minh; quyền được cấp cho một cửa sổ xác định; sau đó quyền hết hạn hoặc được thu hồi.

Một yêu cầu JIT nên ghi:

- Danh tính người yêu cầu và nhóm chịu trách nhiệm.
- Mục đích công việc hoặc mã sự cố.
- Tài nguyên và môi trường cần truy cập.
- Các quyền cụ thể cần dùng.
- Thời điểm bắt đầu và thời lượng.
- Người hoặc policy phê duyệt.
- Cách xác minh hoàn thành và thu hồi.

JIT giảm thời gian tồn tại của quyền đặc biệt. Tuy nhiên, thời hạn ngắn không tự làm quyền trở nên an toàn: phạm vi quyền vẫn cần tối thiểu, credential phải được bảo vệ và hành động trong cửa sổ đó vẫn phải được audit.

Không phải mọi hệ thống IAM đều hỗ trợ thời hạn tự hết cho mọi loại role binding. Nếu nền tảng không có TTL native, cần một workflow cấp quyền có thời hạn, scheduler hoặc controller thu hồi theo expiration đã lưu. Quy trình phải có cảnh báo và cơ chế phát hiện grant hết hạn nhưng chưa được thu hồi.

## 6. Quy trình cấp quyền tạm thời

Một luồng JIT có thể gồm:

1. Người dùng gửi yêu cầu với lý do, target, quyền và thời hạn.
2. Hệ thống xác thực danh tính và kiểm tra người yêu cầu có đủ điều kiện.
3. Policy hoặc approver xác nhận phạm vi có phù hợp không.
4. Hệ thống tạo grant riêng, gắn request ID và expiration.
5. Người dùng nhận credential hoặc được thêm vào role/group cần thiết.
6. Mọi thao tác trong thời gian sử dụng được ghi nhận bằng audit log.
7. Khi hết hạn hoặc công việc hoàn tất, grant và phiên truy cập được thu hồi.
8. Hệ thống xác minh quyền không còn hiệu lực và lưu kết quả.

Grant nên có định danh riêng thay vì sửa một role dùng chung cho nhiều người. Nhờ đó, việc thu hồi một yêu cầu không ảnh hưởng quyền của người khác.

Nếu một yêu cầu cần gia hạn, người dùng phải nêu lý do và được đánh giá lại. Không nên tự động kéo dài quyền vô thời hạn chỉ vì công việc chưa hoàn tất.

## 7. Break-glass access cho tình huống khẩn cấp

Break-glass là cơ chế truy cập khẩn cấp khi quy trình thông thường không thể đáp ứng, ví dụ identity provider gặp sự cố hoặc hệ thống production cần thao tác khôi phục ngay. Đây là ngoại lệ có kiểm soát, không phải tài khoản quản trị dùng hằng ngày.

Một thiết kế break-glass cần:

- Danh tính riêng, được bảo vệ bằng xác thực mạnh và lưu trữ credential an toàn.
- Phạm vi sử dụng giới hạn và số lượng người được phép rất nhỏ.
- Cơ chế cảnh báo ngay khi tài khoản được sử dụng.
- Audit log độc lập với hệ thống đang gặp sự cố nếu có thể.
- Lý do, mã incident và người chịu trách nhiệm.
- Thời hạn hoặc quy trình kết thúc phiên khẩn cấp.
- Review sau sự cố và xoay vòng credential khi cần.

Không nên để tài khoản break-glass có access key tĩnh nằm trong file cấu hình hoặc pipeline. Nếu phải duy trì một phương thức truy cập khẩn cấp ngoại tuyến, quy trình lưu giữ, kiểm kê, kiểm tra và thay credential cần được quản lý nghiêm ngặt.

## 8. Ghi nhận yêu cầu, phê duyệt và thao tác thực tế

Để tái dựng một thay đổi, audit trail cần nối được yêu cầu với hành động thực tế. Một bản ghi approval đơn lẻ chỉ chứng minh ai đã phê duyệt; nó không chứng minh đúng artifact đã được triển khai hoặc quyền đã được thu hồi.

Một chuỗi sự kiện có thể gồm:

| Giai đoạn | Bằng chứng cần lưu |
|---|---|
| Yêu cầu | Request ID, requester, lý do, target và thời hạn |
| Phê duyệt | Approver, policy, thời điểm và phạm vi được duyệt |
| Cấp quyền | Principal, role/policy, resource scope, grant ID và expiration |
| Sử dụng | API action, resource, timestamp, source và kết quả |
| Triển khai | Release ID, source commit, artifact digest và target |
| Thu hồi | Grant/token/session bị thu hồi, thời điểm và kết quả xác minh |
| Review | Người rà soát, phát hiện và hành động tiếp theo |

Các hệ thống có thể dùng event ID, correlation ID hoặc trace ID để liên kết bản ghi. Nên giữ cùng một request/release identifier xuyên qua pipeline, cloud audit, Kubernetes audit và hệ thống quản lý quyền nếu các nền tảng hỗ trợ.

## 9. Trường dữ liệu quan trọng trong audit event

Một audit event hữu ích thường chứa:

- Timestamp có múi giờ hoặc chuẩn UTC.
- Event ID duy nhất.
- Actor hoặc principal đã thực hiện hành động.
- Impersonated identity nếu có hành động thay mặt người khác.
- Authentication method hoặc credential type ở mức không nhạy cảm.
- Action/API method và resource bị tác động.
- Target environment, account, cluster, namespace hoặc project.
- Source IP, client hoặc workload identity nếu được thu thập hợp pháp.
- Request ID, release ID, incident ID hoặc correlation ID.
- Kết quả: allowed, denied, success, failure hoặc unknown.
- Thay đổi trước/sau hoặc tham chiếu đến diff nếu phù hợp.
- Reason, approval reference và policy decision.

Không ghi password, access token, private key, session cookie hoặc giá trị secret vào audit log. Với dữ liệu nhạy cảm, chỉ lưu định danh hoặc fingerprint phù hợp để có thể đối chiếu mà không làm lộ nội dung.

## 10. Bảo vệ tính toàn vẹn và khả năng lưu giữ audit log

Audit log chỉ hữu ích khi người có quyền thay đổi production không thể dễ dàng xóa hoặc sửa dấu vết của chính họ. Nên tách quyền ghi log khỏi quyền quản trị môi trường và giới hạn khả năng xóa dữ liệu audit.

Các biện pháp thường dùng:

- Gửi log đến hệ thống tập trung hoặc tài khoản lưu trữ riêng.
- Dùng quyền append/write hạn chế, không cấp quyền sửa/xóa cho workload thông thường.
- Bật retention lock hoặc immutable storage khi nền tảng hỗ trợ.
- Bảo vệ log bằng encryption và quản lý khóa riêng.
- Đồng bộ thời gian giữa runner, cluster, identity provider và hệ thống log.
- Theo dõi khoảng trống ingest, log source bị tắt và thay đổi cấu hình audit.
- Sao lưu hoặc sao chép log sang miền quản trị độc lập.

Retention cần dựa trên yêu cầu điều tra, hợp đồng và chính sách lưu trữ. Lưu quá ngắn có thể mất bằng chứng; lưu vô thời hạn có thể tạo rủi ro riêng tư và chi phí. Cần có lịch lưu giữ, phân loại dữ liệu và quy trình xóa hợp lệ.

## 11. Thu hồi quyền không chỉ là xóa role binding

Một quyền truy cập có thể được thực thi qua nhiều lớp:

- Role hoặc policy gắn với principal.
- Thành viên group hoặc identity federation mapping.
- Access key hoặc token đã phát hành.
- Phiên đăng nhập đang tồn tại.
- Credential được cache trong runner hoặc agent.
- Kết nối đang mở và đã xác thực.
- Quyền được cấp gián tiếp qua role assumption hoặc service account.

Xóa role binding có thể ngăn lần truy cập mới, nhưng không phải lúc nào cũng vô hiệu hóa ngay mọi token hoặc phiên đã được cấp. Một số hệ thống dùng token tự chứa (self-contained token) được xác minh cục bộ cho đến khi hết hạn; một số dịch vụ cache quyền hoặc duy trì session lâu hơn.

Vì vậy, quy trình thu hồi cần kiểm tra toàn bộ đường cấp quyền liên quan. Khi sự cố nghiêm trọng, có thể cần thu hồi session, vô hiệu hóa credential, rotate key, chấm dứt role assumption và đóng kết nối đang mở theo khả năng của nền tảng.

## 12. Thu hồi theo thứ tự và xác minh sau thu hồi

Một quy trình thu hồi có thể gồm:

1. Xác định request/grant ID, principal, role và target.
2. Dừng hoặc hủy workflow đang sử dụng quyền nếu cần.
3. Gỡ role assignment, group membership hoặc binding được cấp tạm.
4. Thu hồi access key, token hoặc credential tương ứng.
5. Vô hiệu hóa session hoặc role session nếu nền tảng hỗ trợ.
6. Xóa credential khỏi runner, agent, cache hoặc secret store theo quy trình.
7. Đóng kết nối tồn tại nếu cần và được hỗ trợ.
8. Đọc lại policy, assignment và trạng thái credential.
9. Thử xác minh một thao tác truy cập mới bị từ chối.
10. Ghi audit event xác nhận thu hồi và kết quả.

Không nên chỉ dựa vào việc API revoke trả về thành công. Cần xác minh principal không còn quyền ở phạm vi được cấp và token/session cũ không còn được chấp nhận theo chính sách. Thời gian propagation hoặc cache phải được tính vào tiêu chí hoàn tất.

## 13. Token ngắn hạn và credential không lưu lâu dài

Credential dài hạn như access key tĩnh hoặc mật khẩu dùng chung làm tăng thời gian mà kẻ tấn công có thể khai thác nếu bị lộ. Khi có thể, nên dùng credential ngắn hạn được cấp dựa trên workload identity hoặc federation.

Ví dụ, pipeline có thể dùng OIDC để chứng minh danh tính job với cloud identity provider. Cloud cấp role session ngắn hạn theo điều kiện như repository, branch, workflow, audience và environment. Pipeline không cần giữ access key dài hạn trong secret store.

Một credential ngắn hạn vẫn cần:

- Thời lượng vừa đủ cho nhiệm vụ.
- Scope và policy tối thiểu.
- Điều kiện trust giới hạn đúng repository/workflow.
- Không xuất hiện trong log hoặc artifact.
- Không truyền sang job hoặc môi trường không liên quan.
- Có audit về việc phát hành và sử dụng.
- Có cách chấm dứt session hoặc thu hồi sớm nếu xảy ra sự cố.

Token hết hạn không đồng nghĩa mọi rủi ro biến mất. Token có thể bị sử dụng trong suốt thời gian còn hiệu lực; quyền ở phía resource server có thể được cache; và một workflow bị xâm phạm có thể xin token mới nếu trust policy vẫn cho phép.

## 14. Quản lý quyền trong Kubernetes

Trong Kubernetes, RBAC dùng Role hoặc ClusterRole kết hợp RoleBinding hoặc ClusterRoleBinding để cấp quyền cho user, group hoặc service account.

Một Role giới hạn trong namespace có thể trông như sau:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-deployer
  namespace: orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
~~~

Đây là ví dụ minh họa. Quyền thực tế cần được kiểm tra theo hành động mà pipeline thực hiện; một số quy trình cần đọc ReplicaSet hoặc Pod, theo dõi rollout hay cập nhật ConfigMap. Không nên cấp wildcard cho mọi apiGroups, resources và verbs chỉ để tránh lỗi permission.

RoleBinding gắn quyền trong một namespace; ClusterRoleBinding có phạm vi toàn cluster và cần thận trọng hơn. Service account nên được tách theo ứng dụng hoặc pipeline, không dùng một tài khoản quản trị chung cho mọi workload.

Với token service account, nên dùng cơ chế token ngắn hạn do Kubernetes cấp hoặc identity federation phù hợp. Tránh tạo và lưu token tĩnh dài hạn nếu nền tảng hỗ trợ phương thức an toàn hơn.

## 15. Thu hồi quyền truy cập trong Kubernetes

Khi quyền tạm thời được cấp bằng RoleBinding, có thể thu hồi bằng cách xóa binding tương ứng hoặc thay đổi đối tượng quản lý quyền. Cần xác định binding được tạo cho request nào và tránh xóa nhầm binding dùng chung.

Các điểm cần kiểm tra:

- RoleBinding hoặc ClusterRoleBinding nào được tạo cho grant.
- Subject là user, group hay service account.
- Token service account có còn hiệu lực và còn được chấp nhận không.
- Workload đang giữ credential trong file, volume hoặc environment.
- Pod hoặc runner nào còn sử dụng danh tính đó.
- Có role assumption hoặc group membership nào cấp quyền gián tiếp không.

Nếu một Pod đã nhận token, xóa binding sẽ ảnh hưởng quyết định authorization cho các request tiếp theo khi API server đánh giá quyền, nhưng token có thể vẫn tồn tại như một credential. Khi cần chấm dứt danh tính workload, phải xử lý cả nguồn cấp token, service account hoặc Pod theo chính sách phù hợp.

## 16. Quyền tạm thời trong cloud và CI/CD

Pipeline thường cần quyền ở nhiều hệ thống: registry, cloud control plane, cluster, secret manager và hệ thống phát hành. Nên cấp quyền theo từng job hoặc từng stage thay vì đưa một credential quản trị vào toàn bộ pipeline.

Một thiết kế tốt có thể:

- Job build chỉ có quyền đọc dependency và ghi artifact vào repository được chỉ định.
- Job scan chỉ đọc artifact và ghi kết quả kiểm tra.
- Job deploy staging chỉ cập nhật staging.
- Job deploy production dùng identity riêng, chỉ được cấp sau approval.
- Job migration dùng quyền database giới hạn schema và thao tác cần thiết.
- Job cleanup chỉ xóa tài nguyên tạm thuộc đúng preview hoặc run ID.

Nếu pipeline dùng OIDC federation, trust policy nên kiểm tra issuer, audience, repository, branch/tag, workflow identity và environment. Chỉ kiểm tra tên repository có thể chưa đủ nếu workflow không đáng tin hoặc branch không được bảo vệ.

Không nên truyền credential production sang pull request từ fork hoặc workflow chạy mã không tin cậy. Một workflow có thể thực thi script từ repository; nếu script đó nhận secret production, mã không tin cậy có thể lấy credential.

## 17. Thu hồi quyền khi pipeline hoặc runner bị xâm phạm

Khi nghi ngờ runner, token hoặc workflow bị xâm phạm, cần xem đây là sự cố danh tính và quyền truy cập:

1. Dừng hoặc vô hiệu hóa workflow và runner bị ảnh hưởng.
2. Xác định principal, token, session và role có thể đã bị sử dụng.
3. Thu hồi hoặc disable credential; loại bỏ trust mapping không còn an toàn.
4. Xem audit log để tìm các hành động đã thực hiện và tài nguyên bị truy cập.
5. Kiểm tra thay đổi IAM, secret, workload, network và pipeline.
6. Rotate secret hoặc key có khả năng bị lộ.
7. Xác minh không còn session hoặc credential hoạt động ngoài dự kiến.
8. Khôi phục cấu hình và artifact theo quy trình incident response.
9. Tạo credential mới sau khi nguyên nhân bị loại bỏ và trust policy được review.
10. Ghi nhận phạm vi ảnh hưởng, timeline và hành động phòng ngừa.

Không nên chỉ xóa access key đang thấy trong cấu hình rồi kết luận sự cố đã được xử lý. Credential có thể đã được sao chép, token khác có thể được phát hành từ cùng identity và attacker có thể đã tạo thêm principal hoặc quyền tồn tại lâu dài.

## 18. Phát hiện grant quá hạn nhưng chưa được thu hồi

Một lỗi vận hành phổ biến là quyền tạm thời được cấp đúng hạn nhưng workflow thu hồi bị lỗi hoặc không chạy. Để phát hiện, hệ thống nên lưu expiration như một trường dữ liệu có thể truy vấn và có báo cáo grant quá hạn.

Các tín hiệu nên theo dõi:

- Số grant đang active theo principal và môi trường.
- Grant đã quá expiration nhưng chưa có revoke event.
- Thời gian từ expiration đến khi thu hồi thực tế.
- Credential hoặc session còn hoạt động sau khi grant kết thúc.
- Request JIT không có owner, approval hoặc ticket tham chiếu.
- Grant được gia hạn nhiều lần hoặc có thời lượng bất thường.
- Break-glass account được sử dụng ngoài incident đã ghi nhận.

Một bộ kiểm tra định kỳ có thể so sánh danh sách grant đang tồn tại với kho request đã phê duyệt. Khi phát hiện grant không còn hợp lệ, hệ thống cần cảnh báo và thực hiện thu hồi theo policy; các quyền có tác động cao có thể yêu cầu xử lý ngay.

## 19. Lưu bằng chứng và bảo vệ dữ liệu audit

Audit trail có thể chứa danh tính, địa chỉ mạng, tài nguyên và thông tin về hoạt động nội bộ. Cần bảo vệ dữ liệu này như một tài sản nhạy cảm:

- Giới hạn người có quyền truy vấn và xuất log.
- Mã hóa khi truyền và khi lưu.
- Tách quyền quản trị log khỏi quyền quản trị workload.
- Ghi lại cả thao tác đọc, xuất hoặc thay đổi cấu hình audit nếu nền tảng hỗ trợ.
- Áp dụng retention theo mục đích và nghĩa vụ lưu trữ.
- Che hoặc loại bỏ dữ liệu nhạy cảm không cần thiết.
- Kiểm tra khả năng truy xuất log trong tình huống incident.

Không nên đưa secret, token hoặc nội dung request nhạy cảm vào audit event để tăng chi tiết. Có thể lưu resource ID, operation ID, hash hoặc reference đến hệ thống chứa bằng chứng được bảo vệ.

## 20. Ví dụ: cấp quyền production cho một lần triển khai khẩn cấp

Một lỗi nghiêm trọng yêu cầu kỹ sư trực ca cập nhật cấu hình routing của order API trên production. Quy trình thông thường dùng quyền read-only, nên kỹ sư gửi yêu cầu JIT với mã incident, namespace, thao tác cần thực hiện và thời hạn 30 phút.

**Xác minh và phê duyệt:** hệ thống kiểm tra danh tính mạnh, xác nhận người yêu cầu thuộc nhóm trực và yêu cầu có incident hợp lệ. Approver xác nhận quyền patch resource routing trong phạm vi được nêu.

**Cấp quyền:** hệ thống tạo grant ID riêng, gắn principal, RoleBinding hoặc cloud role tương ứng và expiration. Audit event ghi nhận người yêu cầu, approver, scope và thời điểm cấp.

**Thực hiện:** kỹ sư cập nhật route theo runbook. Audit log từ Kubernetes hoặc cloud control plane ghi nhận resource, action, thời điểm và kết quả. Release/incident ID được dùng để liên kết với log của pipeline và ứng dụng.

**Thu hồi:** sau khi xác minh traffic ổn định, kỹ sư kết thúc yêu cầu. Workflow xóa grant, chấm dứt session nếu được hỗ trợ, kiểm tra quyền hiệu lực và ghi revoke event. Nếu grant không được kết thúc thủ công, expiration vẫn kích hoạt quy trình thu hồi tự động.

**Review:** sau incident, người phụ trách kiểm tra timeline, thay đổi thực tế, thời gian quyền tồn tại và kết quả thu hồi. Nếu phát hiện quyền rộng hơn cần thiết, policy JIT được điều chỉnh trước lần tiếp theo.

Ví dụ này cho thấy cấp quyền, sử dụng quyền và thu hồi quyền là ba giai đoạn riêng. Mỗi giai đoạn cần bằng chứng để xác nhận người phù hợp đã thực hiện đúng thao tác trong phạm vi được duyệt.

## 21. Checklist audit và thu hồi quyền tạm thời

Trước khi vận hành quy trình triển khai có quyền cao, nhóm có thể rà soát:

- [ ] Mỗi người và workload dùng danh tính riêng, có owner rõ ràng.
- [ ] Quyền được cấp theo least privilege, đúng action, resource và environment.
- [ ] Quyền tạm thời có request ID, lý do, approver, scope và expiration.
- [ ] Có JIT workflow hoặc cơ chế thu hồi tự động cho grant hết hạn.
- [ ] Break-glass identity được bảo vệ riêng, cảnh báo khi sử dụng và review sau sự cố.
- [ ] Pipeline dùng workload identity hoặc credential ngắn hạn khi nền tảng hỗ trợ.
- [ ] Trust policy của federation giới hạn đúng repository, workflow, branch và environment.
- [ ] Audit event ghi actor, action, resource, timestamp, result và correlation ID.
- [ ] Cloud, cluster, identity provider, secret manager và CI/CD có log cần thiết.
- [ ] Audit log được tập trung, bảo vệ tính toàn vẹn và giới hạn quyền xóa/sửa.
- [ ] Không ghi password, token, private key hoặc giá trị secret vào log.
- [ ] Thu hồi xử lý role, group, token, session, credential cache và kết nối liên quan.
- [ ] Sau thu hồi có readback và kiểm tra truy cập mới bị từ chối.
- [ ] Có cảnh báo grant quá hạn, credential bất thường và break-glass ngoài dự kiến.
- [ ] Có quy trình ứng phó khi runner hoặc identity bị xâm phạm.
- [ ] Bằng chứng được lưu theo retention và chính sách bảo vệ dữ liệu.

Ghi nhận thao tác cho biết ai đã làm gì, với quyền nào và trên tài nguyên nào; thu hồi quyền bảo đảm quyền truy cập chỉ tồn tại trong phạm vi công việc đã được phê duyệt. Khi danh tính được tách riêng, quyền được cấp đúng mức và có thời hạn, audit log được bảo vệ, còn việc thu hồi được xác minh ở cả lớp role lẫn credential/session, hoạt động triển khai sẽ dễ truy vết và giới hạn ảnh hưởng hơn.
