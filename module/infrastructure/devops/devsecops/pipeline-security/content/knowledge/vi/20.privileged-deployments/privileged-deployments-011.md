# Chuẩn bị cơ chế dừng khẩn cấp mà không tạo đường vòng thường trực

Trong module `DEVSECOPS_PIPELINE_SECURITY`, pipeline có thể tự động build, ký, publish và triển khai artifact đến nhiều môi trường. Khi phát hiện artifact có nguy cơ bị xâm nhập, signer bị lộ, runner bị chiếm quyền hoặc workflow phát hành hoạt động sai, tổ chức cần một cách dừng việc phát hành và triển khai đủ nhanh để ngăn thiệt hại lan rộng. Cơ chế này thường được gọi là *emergency stop*, *deployment freeze* hoặc *kill switch*.

Cơ chế dừng khẩn cấp cần có quyền kích hoạt rõ ràng, phạm vi tác động cụ thể, đường điều khiển độc lập với pipeline đang gặp sự cố và quy trình khôi phục có kiểm soát. Nó phải chặn được hoạt động nguy hiểm mà không trở thành một lối tắt thường trực để bỏ qua approval, security gate hoặc quy trình release. Đặc quyền dừng khẩn cấp và đặc quyền vượt qua kiểm soát là hai khả năng khác nhau; mặc định chỉ cần quyền dừng, còn mọi ngoại lệ phát hành phải có phê duyệt riêng, giới hạn thời gian và audit.

## 1. Khi nào cần dừng pipeline hoặc triển khai?

Emergency stop không nên chỉ là nút “cancel workflow”. Một sự cố có thể xảy ra ở nhiều lớp: source, workflow, runner, credential, registry, artifact, signer hoặc môi trường đích. Hành động dừng phải tương ứng với dấu hiệu và phạm vi ảnh hưởng.

Các tình huống thường cần kích hoạt:

- Phát hiện artifact hoặc dependency có dấu hiệu bị thay thế, đầu độc hoặc chứa payload chưa được đánh giá.
- Signing key, workload identity hoặc credential deploy bị lộ, bị sử dụng ngoài policy hoặc có dấu hiệu bị chiếm quyền.
- Workflow release chạy từ branch, tag, repository hoặc reusable workflow không được phép.
- Runner có đặc quyền bị xâm nhập, có process lạ hoặc thực thi mã từ nguồn không tin cậy.
- Provenance, digest, chữ ký hoặc test evidence không khớp với artifact đang chuẩn bị publish/deploy.
- Security scanner, policy engine hoặc approval service gặp lỗi khiến gate bắt buộc không thể xác minh.
- Có thay đổi trái phép trên deployment manifest, environment protection, IAM/RBAC hoặc OIDC trust policy.
- Deployment đang gây gián đoạn nghiêm trọng hoặc làm thay đổi dữ liệu theo cách cần ngăn rollout tiếp theo.
- Incident response yêu cầu đóng băng release trong khi xác định phạm vi ảnh hưởng.

Không phải mọi lỗi build đều cần dừng toàn bộ tổ chức. Cần xác định môi trường, repository, artifact, service, runner pool và credential liên quan. Nếu chỉ một service staging bị ảnh hưởng, dừng riêng staging hoặc release của service đó có thể giảm tác động ngoài ý muốn. Nếu có dấu hiệu compromise của signer dùng chung hoặc trust policy toàn tổ chức, phạm vi có thể cần rộng hơn.

## 2. Phân biệt dừng phát hành với dừng hệ thống đang chạy

“Dừng khẩn cấp” có thể mang nhiều ý nghĩa. Nếu không phân biệt, thao tác có thể làm ngừng cả dịch vụ production trong khi mục tiêu chỉ là ngăn artifact mới được triển khai.

| Hành động | Mục tiêu | Tác động cần cân nhắc |
|---|---|---|
| Freeze release | Chặn tạo release mới hoặc promote artifact | Dịch vụ hiện tại tiếp tục chạy; bản vá mới có thể bị trì hoãn |
| Pause deployment queue | Ngăn job deploy đang chờ bắt đầu | Cần xác định job nào đã vào giai đoạn áp dụng thay đổi |
| Cancel in-flight deployment | Dừng rollout đang diễn ra | Có thể để lại trạng thái một phần; cần kiểm tra controller và rollback behavior |
| Revoke deployment identity | Ngăn principal tiếp tục gọi API triển khai | Có thể ảnh hưởng các job hợp lệ khác dùng cùng principal/session |
| Quarantine artifact | Ngăn digest cụ thể được tiêu thụ | Không tự thu hồi artifact đã được copy hoặc deploy trước đó |
| Disable compromised runner | Ngăn runner nhận job mới và cô lập máy | Cần bảo toàn bằng chứng trước khi tái tạo hoặc xóa máy |
| Rollback | Trở về phiên bản đã biết trước | Có thể không an toàn nếu schema/data đã thay đổi hoặc bản cũ có lỗ hổng |
| Stop production workload | Dừng ứng dụng đang chạy | Có thể gây outage hoặc mất khả năng xử lý giao dịch |

Mặc định, emergency stop của pipeline nên ưu tiên chặn release/promotion và ngăn deploy mới. Không tự động dừng process production hoặc rollback mọi service nếu chưa đánh giá tác động. Rollback là một quyết định vận hành riêng, cần xác định phiên bản đích, tính tương thích dữ liệu và người phê duyệt.

## 3. Thiết kế các lớp dừng độc lập

Một kill switch chỉ ở trong workflow YAML có thể không hoạt động khi chính workflow hoặc repository bị xâm nhập. Cần nhiều lớp điều khiển, mỗi lớp có phạm vi và quyền riêng.

Các lớp thường dùng:

1. **Release control:** đặt trạng thái freeze cho repository, service, environment hoặc toàn bộ release train.
2. **CI orchestration:** tạm dừng queue, từ chối job release mới hoặc cancel job deploy đang chờ/đang chạy theo policy.
3. **Identity control:** vô hiệu hóa trust relationship, revoke session hoặc chặn role deploy/sign bị nghi lộ.
4. **Artifact control:** quarantine digest, chặn tag promotion hoặc từ chối artifact không nằm trong allowlist.
5. **Runner control:** drain runner khỏi pool, chặn nhận job mới và cô lập instance đáng ngờ.
6. **Deployment control plane:** từ chối thay đổi trên environment hoặc resource cụ thể trong khi freeze còn hiệu lực.
7. **Network control:** giới hạn đường truy cập từ runner đến control plane, registry hoặc production endpoint nếu cần containment.

Không cần kích hoạt tất cả lớp trong mọi sự cố. Runbook phải chỉ rõ dấu hiệu nào dẫn đến hành động nào và ai có quyền thực hiện. Các lớp quan trọng nên được điều khiển từ hệ thống quản trị độc lập, có MFA, audit và quyền truy cập tách khỏi runner/job bị nghi xâm nhập.

## 4. Cơ chế freeze phải độc lập với workflow bị dừng

Nếu workflow tự đọc một biến `EMERGENCY_STOP` trong cùng repository, người có quyền sửa workflow hoặc mã chạy trong job có thể bỏ qua kiểm tra. Nếu secret điều khiển kill switch được lưu trong cùng runner, compromise runner có thể vô hiệu hóa cơ chế dừng.

Các nguyên tắc thiết kế:

- Lưu trạng thái freeze trong control plane hoặc policy service được bảo vệ độc lập.
- Chỉ principal quản trị được phép kích hoạt hoặc gỡ freeze; job CI thông thường chỉ có quyền đọc trạng thái nếu cần.
- Workflow không được phép tự sửa policy, xóa freeze hoặc thay approver.
- API dừng phải có xác thực mạnh, authorization theo scope và audit bất biến.
- Dịch vụ triển khai phải kiểm tra trạng thái freeze trước khi nhận thay đổi, không chỉ dựa vào một bước trong YAML.
- Nếu policy service không thể xác minh trạng thái cho production release, xử lý theo fail-closed: không nhận deploy mới cho đến khi xác minh được.
- Có đường quản trị out-of-band để vận hành khi CI platform hoặc repository bị lỗi.

Một trạng thái freeze có thể được lưu trong policy engine, deployment controller hoặc hệ thống change management. Điều quan trọng là job bị dừng không có quyền ghi vào nguồn quyết định đó. Không dùng file trong workspace, branch variable hoặc input do người khởi chạy tự đặt làm nguồn duy nhất của kill switch.

## 5. Xác định phạm vi dừng trước khi kích hoạt

Phạm vi quá rộng có thể gây outage không cần thiết; phạm vi quá hẹp có thể để lại đường tấn công. Mỗi yêu cầu dừng cần xác định đối tượng và hành động bị chặn.

| Phạm vi | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Một job/run | Một deployment run có digest sai | Job đã tạo session hoặc thay đổi resource nào chưa? |
| Một workflow | Workflow release dùng action bị xâm nhập | Workflow khác có gọi cùng reusable workflow/action không? |
| Một repository | Một repository có source hoặc credential bị compromise | Package/artifact từ repo này có được service khác tiêu thụ không? |
| Một service | API cụ thể có artifact nghi vấn | Service có dùng chung signer, registry hoặc deployment role không? |
| Một environment | Production release bị ảnh hưởng | Staging/test có cần tiếp tục để điều tra hoặc khắc phục không? |
| Một runner pool | Runner self-hosted có dấu hiệu bị chiếm | Pool có được nhiều repository hoặc trust level dùng chung không? |
| Một signer/identity | Signing key hoặc role bị nghi lộ | Những artifact/digest nào được ký bởi identity đó trong khoảng thời gian nào? |
| Toàn tổ chức | Trust root hoặc control plane chung bị xâm nhập | Có dịch vụ độc lập nào vẫn an toàn và cần duy trì hoạt động không? |

Runbook nên định nghĩa trước các scope hợp lệ như `service/staging`, `service/production`, `release-workflow`, `runner-pool` hoặc `signer-identity`. Tránh lệnh “stop everything” không có tiêu chí hoặc không xác định được hậu quả. Nếu phải dùng phạm vi toàn tổ chức, ghi rõ lý do và người có thẩm quyền phê duyệt.

## 6. Quyền kích hoạt và phân tách trách nhiệm

Quyền kích hoạt emergency stop cần đủ rộng để người trực sự cố hành động kịp thời, nhưng không nên được cấp cho mọi developer hoặc mọi job CI. Quyền này không đồng nghĩa với quyền sửa IAM, thay đổi release policy hoặc tự cấp credential production.

Vai trò có thể gồm:

- **Incident commander:** quyết định mức độ sự cố và phạm vi freeze.
- **Security/on-call responder:** xác minh tín hiệu, kích hoạt biện pháp containment và giữ bằng chứng.
- **Release/platform owner:** kiểm soát queue, runner, artifact promotion và deployment controller.
- **Environment owner:** đánh giá ảnh hưởng lên staging/production và điều kiện phục hồi.
- **Approver độc lập:** xác nhận gỡ freeze hoặc cho phép thao tác phục hồi có đặc quyền.
- **Auditor/reviewer:** kiểm tra timeline, quyền đã dùng và tính đầy đủ của bằng chứng sau sự cố.

Trong sự cố khẩn cấp, có thể cho phép một responder được ủy quyền kích hoạt freeze ngay để ngăn thiệt hại, sau đó yêu cầu xác nhận/đánh giá bổ sung trong thời hạn ngắn. Việc gỡ freeze hoặc cấp ngoại lệ phát hành nên có kiểm soát độc lập hơn, nhất là với production.

Không để cùng một workflow vừa tự phát hiện lỗi, tự đặt freeze, tự gỡ freeze và tự deploy lại mà không có approval. Tách quyền dừng khỏi quyền khôi phục và quyền phát hành để giảm nguy cơ một identity duy nhất điều khiển toàn bộ chuỗi.

## 7. Break-glass là ngoại lệ có thời hạn, không phải đường vòng thường trực

Một số sự cố yêu cầu truy cập khẩn cấp vào control plane hoặc môi trường production khi quy trình thông thường không khả dụng. Đây là *break-glass access*. Nó cần được thiết kế riêng, giới hạn chặt và tự hết hiệu lực.

Một quy trình break-glass an toàn nên có:

- Danh tính cá nhân được xác thực mạnh, MFA và thiết bị/điều kiện truy cập được kiểm soát.
- Role tạm thời được cấp theo Just-in-Time (JIT), không phải quyền admin thường trực.
- Phạm vi resource/action cụ thể và environment được xác định.
- Lý do, incident/ticket ID và người chịu trách nhiệm bắt buộc.
- Thời hạn ngắn, tự động hết hạn và thu hồi session/credential.
- Approval độc lập hoặc hậu kiểm bắt buộc nếu tình huống không cho phép chờ.
- Session recording/audit log và cảnh báo khi quyền được kích hoạt.
- Không cho phép thay đổi trust policy hoặc xóa audit log trong cùng session.
- Review ngay sau sự cố và xóa quyền tạm khi kết thúc.

Break-glass không nên tạo một tài khoản dùng chung có mật khẩu cố định, một access key không hết hạn hoặc một workflow `force-deploy` luôn có thể chạy. Nếu phải duy trì tài khoản khẩn cấp, bảo vệ credential trong vault, kiểm soát dual custody, kiểm tra định kỳ và đảm bảo tài khoản không được dùng trong hoạt động thường ngày.

## 8. Dừng job, queue và deployment đang diễn ra

Một sự cố có thể xảy ra khi job mới đang chờ, job đã bắt đầu nhưng chưa thay đổi resource, hoặc rollout đã áp dụng một phần. Mỗi trạng thái cần hành động khác nhau.

| Trạng thái | Hành động đề xuất | Xác minh sau hành động |
|---|---|---|
| Job release chưa chạy | Chặn dispatch/queue hoặc đặt release freeze | Không có job mới vượt gate |
| Job đang build/test | Có thể cho hoàn tất nếu không có nguy cơ thực thi/credential; nếu có, cancel và cô lập runner | Process dừng, output được đánh dấu untrusted |
| Job đang chờ deploy | Hủy hoặc giữ job trước bước áp dụng thay đổi | Queue không tự khởi chạy lại khi freeze còn hiệu lực |
| Deployment chưa áp dụng resource | Dừng trước API mutation | Không có thay đổi ngoài dự kiến trong audit |
| Rollout đã áp dụng một phần | Pause rollout theo controller, đánh giá trạng thái | Xác định revision/pod/instance đã cập nhật |
| Migration đang chạy | Đánh giá tính nguyên tử và trạng thái dữ liệu; không kill tùy tiện | Xác định transaction, schema và khả năng tiếp tục/rollback |
| Deployment hoàn tất | Freeze release mới; quyết định rollback/forward fix riêng | Kiểm tra digest, health và dữ liệu thực tế |

Không giả định cancel workflow đồng nghĩa hủy được mọi tác động. Một API call có thể đã được chấp nhận; cloud operation hoặc Kubernetes controller có thể tiếp tục sau khi job dừng. Runbook cần kiểm tra trạng thái control plane và resource sau khi gửi lệnh stop.

Với migration hoặc thay đổi dữ liệu, không tự động kill process nếu có thể làm hỏng trạng thái. Dùng quy trình của ứng dụng/database để xác định transaction, lock, checkpoint và khả năng phục hồi.

## 9. Thu hồi identity và credential đúng phạm vi

Nếu nghi ngờ credential bị lộ, cần ngăn principal tiếp tục thực hiện hành động. Tuy nhiên, thu hồi một identity dùng chung có thể làm gián đoạn nhiều dịch vụ hợp lệ.

Ưu tiên:

1. Xác định principal, role, session, token/key ID và resource scope bị ảnh hưởng.
2. Ngừng cấp session mới bằng cách disable trust mapping hoặc chặn principal.
3. Thu hồi session/token hiện tại nếu provider hỗ trợ; lưu ý một số token đã phát hành có thể còn hiệu lực đến hết TTL.
4. Xoay vòng credential tĩnh hoặc revoke key theo quy trình provider.
5. Kiểm tra các service/job khác có dùng chung principal hay không.
6. Thay thế bằng identity riêng, scope hẹp và trust policy đã xác minh.
7. Rà soát audit để tìm hành động trong khoảng thời gian credential có thể bị lộ.

Không chỉ xóa secret khỏi CI settings rồi cho rằng token cũ đã mất hiệu lực. Cần revoke tại nơi phát hành credential và kiểm tra session đang tồn tại. Với OIDC, chặn trust policy có thể ngăn session mới nhưng không nhất thiết thu hồi ngay session đã cấp; cần xem xét session duration và cơ chế revoke của provider.

## 10. Quarantine artifact và chặn promotion theo digest

Khi artifact cụ thể bị nghi xâm nhập, nên chặn digest thay vì chỉ xóa hoặc đổi tag. Một tag có thể được tạo lại hoặc trỏ sang digest khác; consumer vẫn có thể truy cập artifact cũ bằng digest.

Biện pháp quarantine:

- Đánh dấu digest là blocked/revoked trong release policy hoặc artifact registry.
- Chặn ký, promote và deploy digest đó.
- Ghi lý do, incident ID, thời điểm và người ra quyết định.
- Xác định mọi tag, package version và image manifest đang tham chiếu digest.
- Xác định service/environment đã tiêu thụ digest trước khi bị chặn.
- Không xóa bằng chứng cần điều tra; giữ bản sao ở kho cách ly chỉ đọc nếu cần.
- Xây dựng lại từ source/toolchain đã xác minh, tạo digest mới và chạy lại gate.

Quarantine ở registry không tự thu hồi artifact đã tải về hoặc đã chạy. Deployment inventory cần cho biết digest nào đang tồn tại trong từng môi trường. Nếu artifact đã được triển khai, quyết định rollback, forward fix hoặc isolate workload phải dựa trên đánh giá rủi ro của service.

## 11. Cô lập runner và workflow bị nghi xâm nhập

Runner bị compromise có thể giữ token trong memory, process, filesystem hoặc network session. Chỉ cancel job không đủ nếu host tiếp tục nhận job hoặc giữ credential.

Các hành động containment:

- Drain runner khỏi pool và chặn nhận job mới.
- Thu hồi runner registration/token và identity liên quan.
- Cô lập network theo runbook để ngăn kết nối ra ngoài hoặc lateral movement.
- Dừng process tree/job container theo cơ chế quản lý runner.
- Giữ snapshot/log/bằng chứng cần thiết trước khi xóa hoặc tái tạo instance.
- Xác định cache, workspace, volume và artifact có thể đã bị ghi bởi runner.
- Tái tạo runner từ image đã xác minh; không đưa máy cũ trở lại pool chỉ vì job đã kết thúc.
- Kiểm tra runner group access và repository/workflow allowlist.

Nếu runner là ephemeral, vẫn cần xác minh disk, volume, cache và snapshot đã bị hủy hoặc cách ly. Nếu runner lâu dài, kiểm tra trạng thái tồn dư trước khi nhận job mới. Không dùng một runner có quyền production để điều tra bằng cách chạy thêm script không được kiểm soát.

## 12. Mô hình trạng thái freeze và quy tắc hết hạn

Freeze nên là trạng thái có cấu trúc, không phải một biến môi trường không rõ owner. Mỗi record cần scope, lý do, người kích hoạt, thời gian, điều kiện hết hạn và trạng thái hiện tại.

Một record có thể bao gồm:

| Trường | Mục đích |
|---|---|
| `freeze_id` | Định danh duy nhất của lần dừng |
| `scope` | Repository, service, environment, runner pool, signer hoặc digest |
| `actions_blocked` | Publish, sign, deploy, promote hoặc nhận job |
| `reason` | Tóm tắt sự cố và tiêu chí kích hoạt |
| `incident_id` | Liên kết incident/ticket |
| `activated_by` | Principal đã kích hoạt |
| `activated_at` | Thời điểm bắt đầu |
| `expires_at` | Thời điểm hết hạn hoặc thời điểm bắt buộc review |
| `approver` | Người phê duyệt/đánh giá độc lập nếu áp dụng |
| `state` | Active, under-review,解除/cleared hoặc expired theo schema nội bộ |
| `evidence_refs` | Log, alert, digest, run ID và record liên quan |

Không nên để freeze hết hạn tự động rồi âm thầm mở lại production deploy khi sự cố chưa được xử lý. Hết thời hạn nên chuyển sang trạng thái cần review hoặc giữ freeze cho đến khi có quyết định gia hạn/gỡ rõ ràng. Tự động hết hạn phù hợp hơn với credential/session tạm; với freeze bảo vệ production, cần tránh mở lại chỉ vì timer kết thúc.

Gỡ freeze phải là một hành động có audit, người chịu trách nhiệm, lý do và xác nhận điều kiện phục hồi. Không cho phép workflow bị freeze tự gia hạn hoặc tự gỡ trạng thái của chính nó.

## 13. Quy trình kích hoạt emergency stop

Một runbook ngắn, rõ và đã diễn tập giúp responder hành động nhất quán khi áp lực cao.

1. **Xác nhận tín hiệu:** xác định alert, finding hoặc hành động bất thường; ghi thời điểm và nguồn.
2. **Chọn phạm vi:** repository/service/environment/digest/identity/runner pool bị ảnh hưởng.
3. **Chọn mục tiêu dừng:** release mới, queue, in-flight deployment, credential, artifact promotion hay runner.
4. **Thông báo incident commander:** xác định người điều phối và owner môi trường.
5. **Kích hoạt freeze:** dùng control plane độc lập, principal được ủy quyền và incident ID.
6. **Containment bổ sung:** revoke identity, quarantine digest, drain runner hoặc hạn chế network theo dấu hiệu.
7. **Xác minh hiệu lực:** kiểm tra queue, API, registry, cloud/Kubernetes audit và deployment controller.
8. **Bảo toàn bằng chứng:** lưu run ID, commit, digest, role session, log và trạng thái resource.
9. **Đánh giá phạm vi:** xác định artifact/deployment/credential khác có liên quan.
10. **Quyết định phục hồi:** chỉ gỡ freeze sau khi root cause được xử lý và gate/identity đã được xác minh.

Nếu không thể xác minh trạng thái freeze hoặc control plane không phản hồi, production release mới nên bị từ chối cho đến khi trạng thái được xác nhận. Không tự tạo một workflow bypass để tiếp tục phát hành khi hệ thống điều khiển đang lỗi.

## 14. Quy trình gỡ freeze và phục hồi có kiểm soát

Gỡ freeze không đơn giản là bật lại queue. Trước khi khôi phục, cần chứng minh các đường gây sự cố đã được đóng và artifact mới đáp ứng policy.

Checklist phục hồi:

- Xác định root cause và phạm vi ảnh hưởng đã được ghi nhận.
- Runner/identity/key bị ảnh hưởng đã được cách ly, revoke hoặc tái tạo.
- Trust policy, workflow, action và runner image đã được sửa và review.
- Artifact nghi vấn đã bị quarantine; digest được phép phát hành đã được xác định.
- Build mới được tạo từ source và builder được tin cậy.
- Provenance, SBOM, chữ ký, test và security gate được xác minh trên digest mới.
- Approval được cấp cho đúng digest và environment.
- Canary hoặc rollout từng phần được thực hiện nếu phù hợp.
- Health check, metrics và audit được theo dõi sau khi mở lại.
- Freeze được gỡ bởi principal có thẩm quyền và có approval/audit.

Không tái sử dụng credential hoặc runner chỉ vì sự cố đã “hết cảnh báo”. Nếu chưa thể khắc phục hoàn toàn, có thể mở lại một phạm vi nhỏ với biện pháp bù trừ được phê duyệt, nhưng không bỏ qua kiểm tra toàn vẹn, danh tính signer hoặc xác minh artifact cơ bản.

## 15. Ví dụ policy chặn deploy khi freeze đang hoạt động

Ví dụ pseudocode dưới đây mô tả cách deployment controller hoặc policy service kiểm tra trạng thái freeze độc lập với workflow:

```text
function authorize_deployment(request):
    freeze = trusted_control_plane.get_freeze_state(
        repository=request.repository,
        service=request.service,
        environment=request.environment,
        artifact_digest=request.artifact_digest
    )

    if freeze.state == "active" and freeze.scope_matches(request):
        audit.deny(
            request_id=request.id,
            freeze_id=freeze.id,
            reason="emergency-freeze"
        )
        return DENY

    require request.identity is approved_for(request.environment)
    require request.artifact_digest is verified_and_allowed
    require request.provenance_and_security_gates are valid
    require request.approval matches request.artifact_digest

    return ALLOW
```

Đây là pseudocode, không phải API của một nền tảng cụ thể. `trusted_control_plane` phải là nguồn trạng thái được bảo vệ ngoài quyền ghi của workflow; `scope_matches` cần xử lý rõ wildcard, kế thừa và thứ tự ưu tiên. Nếu dịch vụ không thể đọc trạng thái freeze cho production, policy nên từ chối deploy mới thay vì mặc định cho phép.

Không cho phép caller tự gửi `freeze.state=cleared` hoặc tự xác nhận `approved`. Freeze record và approval phải được xác thực bằng identity riêng, lưu ở kho có audit và có kiểm soát quyền ghi.

## 16. Ví dụ runbook kích hoạt và gỡ freeze

Một runbook có thể dùng cấu trúc sau để tránh bỏ sót thông tin khi sự cố xảy ra:

```text
EMERGENCY STOP REQUEST

Incident: INC-<ID>
Requested by: <AUTHORIZED_PRINCIPAL>
Reason: <OBSERVED_SIGNAL>
Scope: <REPOSITORY | SERVICE | ENVIRONMENT | RUNNER_POOL | DIGEST>
Blocked actions: <PUBLISH | SIGN | DEPLOY | PROMOTE | NEW_JOBS>
Affected refs/digests: <EXACT_REFS_AND_DIGESTS>
Start time: <RFC3339>
Review deadline: <RFC3339>
Incident commander: <OWNER>
Evidence: <LOGS_ALERTS_RUN_IDS>

Verification:
- Release queue blocked: <YES/NO>
- In-flight deployment status checked: <YES/NO>
- Identity/session contained: <YES/NO/NOT_APPLICABLE>
- Artifact quarantine applied: <YES/NO/NOT_APPLICABLE>
- Runner isolated: <YES/NO/NOT_APPLICABLE>

RECOVERY APPROVAL
- Root cause addressed: <REFERENCE>
- New artifact digest: <DIGEST>
- Required gates verified: <REFERENCES>
- Environment approval: <APPROVER_AND_TIME>
- Freeze removal approved by: <INDEPENDENT_PRINCIPAL>
- Monitoring window: <DURATION>
```

Các giá trị trong dấu ngoặc nhọn là trường cần điền, không phải credential hoặc lệnh thực thi. Runbook cần lưu trong hệ thống incident/change management có quyền truy cập và audit; không đặt thông tin bí mật vào ticket hoặc log công khai.

## 17. Kiểm thử kill switch mà không gây outage

Một cơ chế dừng chưa được diễn tập có thể thất bại khi cần dùng: quyền kích hoạt hết hạn, API control plane không truy cập được, queue vẫn chạy hoặc freeze không lan đến deployment controller.

Kiểm thử nên diễn ra trong môi trường test/staging hoặc bằng mô phỏng không tác động production:

- Kích hoạt freeze cho một service thử nghiệm và xác nhận deploy mới bị từ chối.
- Xác nhận service/environment khác ngoài scope vẫn hoạt động.
- Xác nhận job đang chờ không tự chạy lại sau khi freeze được bật.
- Kiểm tra trạng thái job đang chạy và cách xử lý rollout một phần.
- Kiểm tra revoke session/credential và thời gian lan truyền.
- Kiểm tra runner bị drain không nhận job mới.
- Kiểm tra digest bị quarantine không thể promote/deploy.
- Thử tình huống control plane không phản hồi và xác nhận fail-closed cho production release.
- Gỡ freeze bằng principal được phép, yêu cầu approval và xác nhận audit.
- Xác nhận break-glass role hết hạn và không còn quyền sau thời gian quy định.
- Kiểm tra log có đủ incident ID, scope, actor, thời điểm và hành động.

Không thử kill switch bằng cách thu hồi credential production hoặc dừng service thật trong giờ hoạt động nếu chưa có kế hoạch change được phê duyệt. Dùng tài nguyên thử nghiệm, token giả, digest mẫu và kịch bản tabletop. Với production, có thể kiểm tra quyền đọc/trạng thái và diễn tập quy trình phê duyệt mà không thực thi thao tác gây gián đoạn.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Kill switch nằm trong workflow bị dừng | Workflow bị compromise có thể bỏ qua hoặc sửa kiểm tra | Dùng control plane/policy service độc lập |
| Một nút dừng toàn bộ hệ thống không có scope | Có thể gây outage rộng hơn sự cố | Chọn scope theo service, environment, identity hoặc digest |
| Chỉ cancel workflow | API call/controller có thể tiếp tục thay đổi resource | Kiểm tra queue, cloud/Kubernetes state và rollout sau cancel |
| Dừng production workload mặc định | Tạo outage dù chỉ cần chặn release mới | Phân biệt freeze release, pause rollout và stop workload |
| Dùng chung break-glass account lâu dài | Credential trở thành đường vòng thường trực | JIT, MFA, scope hẹp, TTL, audit và revoke |
| Người kích hoạt tự gỡ freeze | Một identity có thể dừng rồi tự mở lại không kiểm soát | Tách quyền kích hoạt và quyền gỡ/approval |
| Freeze tự hết hạn rồi tự mở deploy | Hệ thống có thể phát hành khi incident chưa kết thúc | Hết hạn chuyển sang review, không tự clear production freeze |
| Chỉ xóa tag artifact nghi vấn | Digest cũ vẫn có thể được tải hoặc deploy | Quarantine theo digest và rà soát deployment inventory |
| Chỉ xóa secret khỏi CI | Session/token đã cấp có thể vẫn còn hiệu lực | Revoke tại provider, kiểm tra session và audit |
| Không kiểm thử kill switch | Runbook có thể không hoạt động khi incident xảy ra | Diễn tập định kỳ, kiểm tra scope và propagation |
| Không ghi audit | Không thể xác định ai đã dừng/gỡ và tác động nào xảy ra | Audit bất biến với incident, actor, scope và resource |

## 19. Checklist chuẩn bị cơ chế dừng khẩn cấp

- [ ] Có tiêu chí kích hoạt theo loại sự cố và mức độ nghiêm trọng.
- [ ] Phân biệt freeze release, pause queue, cancel deployment, revoke identity, quarantine artifact và stop workload.
- [ ] Có scope rõ theo repository, service, environment, runner pool, signer hoặc digest.
- [ ] Trạng thái freeze được lưu trong control plane độc lập với workflow/runner bị ảnh hưởng.
- [ ] Deployment controller hoặc policy service kiểm tra freeze trước khi áp dụng thay đổi.
- [ ] Production release fail-closed khi không thể xác minh trạng thái freeze.
- [ ] Quyền kích hoạt được cấp cho responder có thẩm quyền và được audit.
- [ ] Quyền gỡ freeze/cho phép phục hồi được tách biệt hoặc cần approval độc lập.
- [ ] Break-glass dùng MFA, JIT, scope hẹp, TTL và tự động revoke.
- [ ] Không có tài khoản, token hoặc workflow bypass thường trực.
- [ ] Có quy trình xử lý queue, in-flight job, rollout một phần và migration đang chạy.
- [ ] Identity/session bị nghi lộ có thể bị chặn/revoke; có đánh giá thời gian hiệu lực còn lại.
- [ ] Artifact được quarantine theo digest và có deployment inventory để tìm nơi đã tiêu thụ.
- [ ] Runner có thể drain/cô lập, giữ bằng chứng và tái tạo từ image sạch.
- [ ] Freeze record có incident ID, scope, actor, thời điểm, lý do và review deadline.
- [ ] Gỡ freeze yêu cầu root cause, artifact mới, gate, approval và xác minh lại.
- [ ] Kill switch được diễn tập trong môi trường an toàn; kiểm tra cả phạm vi không bị ảnh hưởng.
- [ ] Audit bất biến liên kết CI run, principal, digest, resource và hành động dừng/khôi phục.

Cơ chế dừng khẩn cấp hiệu quả phải ngăn pipeline tiếp tục phát hành khi bằng chứng hoặc danh tính không còn đáng tin, đồng thời giữ cho phản ứng có phạm vi và có thể truy vết. Đặt kill switch ở control plane độc lập, giới hạn quyền kích hoạt, tách quyền dừng khỏi quyền gỡ, và biến break-glass thành quyền tạm thời có approval, TTL và audit. Khi phục hồi, chỉ mở lại đúng phạm vi sau khi identity, runner, artifact digest, provenance và security gate đã được xác minh; không biến tình huống khẩn cấp thành một đường vòng thường trực quanh kiểm soát release.
