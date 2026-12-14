# Cấp bí mật triển khai ngay lúc cần và thu hồi sau khi dùng

Trong module **DEVSECOPS_PIPELINE_SECURITY**, job triển khai thường cần credential để truy cập cloud API, Kubernetes control plane, registry, database migration service, secret manager hoặc hệ thống cấu hình. Nếu lưu các credential này lâu dài trong CI variables, file cấu hình, runner image hay repository, một job bị xâm nhập có thể dùng chúng ngoài thời điểm triển khai và ngoài phạm vi dự kiến. Credential dùng chung giữa nhiều service còn khiến việc xác định trách nhiệm và thu hồi khi có sự cố khó khăn.

Mô hình **just-in-time (JIT) secret access** cấp credential ngay trước thao tác cần quyền, ràng buộc nó với workload identity, mục đích, target, quyền và thời hạn cụ thể. Sau khi thao tác hoàn tất, pipeline chủ động thu hồi lease/session/credential nếu hệ thống hỗ trợ; thời hạn ngắn là lớp bảo vệ dự phòng khi job crash hoặc không chạy được cleanup. Job chỉ nhận đúng credential cần thiết và chỉ trong khoảng thời gian cần dùng.

JIT không có nghĩa chỉ thay password tĩnh bằng token ngắn hạn. Pipeline phải xác minh ai yêu cầu, workflow nào đang chạy, artifact nào được triển khai, môi trường đích là gì, approval có còn hiệu lực không và quyền được cấp có bị giới hạn đúng không. Secret broker hoặc identity provider cần kiểm tra các điều kiện này trước khi phát hành credential. Việc sử dụng và thu hồi phải được audit mà không ghi giá trị bí mật vào log.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích rủi ro của credential dài hạn, dùng chung và lưu trong CI configuration.
- Thiết kế luồng cấp secret/credential just-in-time dựa trên workload identity.
- Phân biệt secret tĩnh, secret động, token ngắn hạn, lease và workload identity.
- Ràng buộc credential với repository, workflow, run, artifact, environment và hành động được phép.
- Chọn scope, TTL, audience và target tối thiểu cho deployment credential.
- Truyền secret tới job an toàn, tránh log, command line, artifact và workspace dùng chung.
- Thu hồi lease/session ngay sau sử dụng và xử lý cancellation, timeout, runner crash.
- Audit việc cấp, sử dụng, gia hạn và thu hồi mà không lưu secret value.
- Kiểm thử negative cases và ứng phó khi credential bị lộ hoặc không thể thu hồi.

## 1. Vì sao credential triển khai cần được cấp theo nhu cầu?

Credential triển khai có thể cho phép thay đổi tài nguyên production, cập nhật workload, đọc secret, publish artifact hoặc thực hiện migration. Nếu credential tồn tại liên tục, mọi điểm yếu có quyền truy cập nó đều có thể trở thành đường vào môi trường đích.

Rủi ro của credential dài hạn:

- Credential nằm trong CI variable có thể bị đọc bởi workflow/job không cần quyền đó.
- Runner tái sử dụng có thể giữ lại file, process environment hoặc cache chứa secret.
- Token bị sao chép có thể được sử dụng sau khi job đã kết thúc.
- Một credential dùng chung nhiều service làm giảm khả năng quy trách nhiệm.
- Quyền thường được cấp rộng để phục vụ nhiều loại triển khai.
- Rotation định kỳ có thể chậm hơn thời gian kẻ tấn công cần để khai thác.
- Khi có sự cố, việc xác định nơi credential đã được sử dụng trở nên khó khăn.

JIT giảm khoảng thời gian và phạm vi lạm dụng bằng cách chỉ cấp credential sau khi pipeline vượt qua các gate cần thiết. Credential có thể được cấp cho một job, một service, một environment, một tập hành động và một khoảng thời gian cụ thể.

JIT không loại bỏ nhu cầu bảo vệ secret store, identity provider, runner hoặc deployment tool. Nếu job được cấp token hợp lệ nhưng chạy mã độc, token vẫn có thể bị lạm dụng trong thời hạn và scope được cấp. Vì vậy, phải kết hợp least privilege, runner isolation, approval binding, network controls và audit.

## 2. Phân biệt các loại credential

Không phải mọi credential đều là password. Pipeline có thể dùng nhiều dạng thông tin xác thực với vòng đời và cách thu hồi khác nhau.

| Loại | Đặc điểm | Cách quản lý phù hợp |
|---|---|---|
| Secret tĩnh | Password, API key hoặc private key tồn tại lâu | Hạn chế tối đa; lưu trong secret manager, rotate và chỉ cấp qua broker khi cần. |
| Token ngắn hạn | Access token có expiry và scope | Cấp theo workload identity, audience, target và TTL ngắn. |
| Dynamic secret | Secret được tạo riêng cho request/lease, ví dụ database user tạm thời | Gắn lease ID, TTL, quyền cụ thể và revoke endpoint. |
| Workload identity | Danh tính của job/runner được xác minh bằng token hoặc federation | Dùng để đổi lấy credential đích, tránh bootstrap bằng static secret. |
| SSH certificate | Chứng thư ngắn hạn thay cho private key lâu dài | Cấp theo principal, host, validity và CA policy. |
| Cloud session/STS | Session role ngắn hạn từ identity provider | Giới hạn role, session policy, audience, resource và duration. |
| Kubernetes service account token | Token đại diện cho workload/service account | Audience, namespace, service account và expiry được giới hạn; ưu tiên token projected ngắn hạn. |
| Signing operation | Quyền yêu cầu KMS/HSM ký thay vì nhận private key | Cấp quyền gọi đúng key/operation; private key không rời khỏi dịch vụ ký. |

Workload identity không nhất thiết là secret ứng dụng. Nó là bằng chứng danh tính mà job dùng để yêu cầu credential tiếp theo. Tuy nhiên, token workload vẫn cần được bảo vệ khỏi lộ và replay; không ghi token vào log hoặc artifact.

## 3. Kiến trúc cấp credential just-in-time

Một luồng JIT có thể gồm các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| CI control plane | Xác nhận repository, workflow, run, ref, job, environment và trạng thái gate. |
| Workload identity provider | Phát hành identity token ngắn hạn cho job đã được xác thực. |
| Policy/approval service | Kiểm tra change approval, artifact digest, target, action và policy version. |
| Secret broker | Đổi workload identity thành credential đích hoặc tạo dynamic secret. |
| Secret manager/KMS | Lưu, phát hành, ký hoặc thu hồi credential theo policy. |
| Deployment job | Dùng credential trong đúng thao tác được phê duyệt. |
| Target system | Xác thực credential và thực hiện hành động trong scope. |
| Audit service | Ghi issuance, lease, access, action, revoke và kết quả. |

Luồng chuẩn:

1. CI control plane khởi chạy job triển khai từ workflow được bảo vệ.
2. Job hoàn tất build, scan, provenance verification và approval cần thiết.
3. Runner nhận workload identity token có issuer, audience, subject và expiry.
4. Job gửi yêu cầu tới broker kèm change ID, artifact digest, environment và action.
5. Broker xác minh token, workflow claims, approval và policy.
6. Broker cấp credential động hoặc session ngắn hạn với scope/TTL giới hạn.
7. Job dùng credential để triển khai đúng artifact vào đúng target.
8. Job gửi kết quả và yêu cầu revoke lease/session.
9. Broker/target xác nhận thu hồi; audit service lưu receipt.
10. Nếu job crash hoặc không revoke được, TTL và lease reaper thu hồi theo chính sách.

Broker phải lấy các dữ liệu quan trọng từ nguồn có thẩm quyền. Không chỉ tin JSON do script trong repository gửi lên để tự khai báo repository, role hoặc target.

## 4. Xác minh workload identity

Workload identity cho phép job chứng minh danh tính mà không cần lưu một static API key để truy cập secret manager. Thường identity provider phát hành token có claims; broker kiểm tra issuer, audience, subject và các điều kiện khác trước khi cấp credential.

Các claim/điều kiện nên xem xét:

- Issuer đúng identity provider được tin cậy.
- Audience dành riêng cho secret broker hoặc dịch vụ đích.
- Subject ràng buộc repository/project và workflow/environment.
- Ref/branch/tag nằm trong allowlist.
- Workflow revision hoặc reusable workflow đã được pin/phê duyệt.
- Trigger type được phép; ví dụ PR từ fork không được yêu cầu production credential.
- Run/job identity khớp CI control plane.
- Runner group/identity thuộc pool được chấp nhận.
- Token chưa hết hạn và chưa bị replay theo policy.
- Environment protection và approval cần thiết đã đạt.

Không dùng claim quá rộng như toàn bộ organization nếu chỉ một repository cần deploy. Tách trust policy theo service và environment. Nếu workflow có thể được gọi từ nhiều caller, xác minh cả identity của workflow được thực thi và caller theo chính sách nền tảng.

### Không đưa workload token vào artifact

Token dùng để đổi lấy credential phải được giữ trong memory hoặc kênh truyền được bảo vệ. Không upload token trong debug bundle, environment dump, build artifact, cache hay crash report. Khi cần điều tra, lưu token ID/subject/audience và thời điểm, không lưu token bytes.

## 5. Ràng buộc yêu cầu cấp secret với deployment request

Một yêu cầu cấp credential cần xác định rõ hành động và target. Không nên cấp một role production chung cho mọi job thuộc repository.

Request có thể chứa:

- Service và change/deployment request ID.
- Repository/workflow/run/job identity.
- Source commit và artifact digest đã được phê duyệt.
- Environment, cloud account/project, cluster, namespace hoặc host group.
- Action được phép: deploy, update service, migration hoặc đọc config cụ thể.
- Resource scope và permission profile.
- Approval ID và expiry.
- TTL tối đa và session/audience mong muốn.
- Correlation ID để liên kết audit.

Broker cần xác minh các trường trọng yếu với approval service và release record. Nếu digest, target hoặc action không khớp, từ chối cấp credential. Không cho caller tự chọn role bất kỳ hoặc tăng TTL qua request parameter.

## 6. Least privilege: giới hạn credential theo hành động

Credential JIT cần được giới hạn theo resource và thao tác, không chỉ theo thời gian.

Ví dụ:

- Deploy service A vào namespace A, không quản trị toàn cluster.
- Cập nhật một deployment hoặc release cụ thể, không xóa namespace.
- Đọc một secret reference cụ thể, không list toàn bộ secret store.
- Pull image từ một repository, không có quyền push/delete.
- Chạy database migration trong schema được chỉ định, không có quyền quản trị database toàn cục.
- Gọi đúng KMS key operation, không export private key.
- Cập nhật một service account binding nếu change đã được duyệt, không sửa IAM toàn account.

Session policy hoặc permission boundary nên giới hạn thêm role cơ sở. Không dựa vào tên role như deployer để suy ra quyền; kiểm tra policy thực tế tại thời điểm cấp.

### Tách quyền theo giai đoạn

Build, scan, publish, approve và deploy là các hành động khác nhau. Job build không cần production credential; scanner không cần deploy permission; publisher không cần quyền quản trị cloud; deployer không cần quyền sửa source. Nếu một workflow cần nhiều loại quyền, tách thành job/service identity riêng.

## 7. TTL, lease và thời gian hiệu lực

TTL là khoảng thời gian credential có thể được sử dụng. Lease là bản ghi cấp phát có ID, thời hạn, owner và trạng thái để quản lý credential động.

Một lease nên có:

- Lease ID duy nhất.
- Requester/workload identity.
- Target/resource scope và permission.
- Issued-at, expires-at và TTL tối đa.
- Credential type hoặc reference, không lưu plaintext trong audit.
- Trạng thái active, revoked, expired hoặc failed.
- Cách revoke và kết quả revoke.
- Correlation ID tới job/deployment request.

TTL cần đủ cho thao tác được phê duyệt nhưng ngắn nhất có thể. Nếu migration dự kiến lâu, thiết kế lease renewal có kiểm soát thay vì cấp token dài nhiều giờ ngay từ đầu. Renewal phải xác minh job vẫn hợp lệ, approval chưa hết hạn và target/scope không đổi.

Không cho job tự gia hạn vô hạn. Broker cần giới hạn tổng thời gian, số lần renewal và điều kiện gia hạn; approval expiry vẫn là ranh giới cao nhất.

## 8. Dynamic secret và credential tạm thời

Dynamic secret được tạo khi có request và thu hồi/hết hạn sau lease. Ví dụ gồm database user tạm, credential cloud session, certificate ngắn hạn hoặc token registry riêng.

Ưu điểm:

- Không cần dùng chung password lâu dài giữa các job.
- Mỗi request có identity, scope và thời gian riêng.
- Có thể thu hồi một lease mà không xoay vòng credential của toàn hệ thống.
- Audit có thể liên kết credential với job và deployment cụ thể.
- Credential có thể tự hết hạn nếu cleanup không chạy.

Giới hạn:

- Target phải hỗ trợ tạo/thu hồi credential hoặc session.
- Revocation có thể không tức thời ở mọi hệ thống; token đã phát hành có thể còn hiệu lực tới expiry.
- Một số hệ thống cache authorization hoặc session state.
- Dynamic user có thể để lại resource nếu lease reaper không hoạt động.
- Việc cấp quá nhiều lease có thể gây cạn quota hoặc tạo tải cho target.

Kiểm tra cả thời gian hiệu lực ở broker và target. Revoke ở secret manager không đảm bảo mọi session downstream lập tức mất hiệu lực nếu target không hỗ trợ introspection hoặc revocation.

## 9. Secret broker và policy quyết định cấp phát

Secret broker là điểm kiểm soát trung tâm để xác minh identity, approval và scope trước khi cấp credential. Broker nên thực hiện policy ở server side, không để job quyết định quyền của chính nó.

Policy có thể kiểm tra:

- Issuer/audience/subject và token expiry.
- Repository, workflow, ref, run, attempt và runner identity.
- Deployment environment và target ID.
- Artifact digest, provenance và scan gate.
- Approval status, approver authority và expiry.
- Action/resource scope.
- Change window và maintenance policy.
- Tần suất cấp phát, số lease đang hoạt động và anomaly.
- Break-glass/exception state.

Broker từ chối khi dữ liệu thiếu, không xác minh được hoặc mâu thuẫn. Ghi reason code an toàn, không đưa token hoặc secret value vào log. Policy version cần được ghi trong issuance record để giải thích vì sao credential được cấp.

## 10. Approval trước khi cấp credential

Credential đặc quyền chỉ nên được cấp sau khi release/deployment request đã đạt các điều kiện cần thiết. Approval phải gắn với đúng artifact digest, target, action và thời hạn.

Trước issuance, xác minh:

- Artifact digest và provenance khớp release record.
- Security gate bắt buộc đã pass trên đúng artifact.
- Deployment manifest/plan đã được kiểm tra.
- Change approval còn hiệu lực.
- Approver có quyền với service/environment đó.
- Target không bị quarantine hoặc maintenance lock.
- Identity và permission profile khớp request.
- Policy version hiện hành không yêu cầu đánh giá lại.

Không dùng trạng thái approval dạng boolean do job truyền lên. Broker nên truy vấn approval service hoặc xác minh chữ ký/record bất biến. Nếu approval bị revoke hoặc input thay đổi, không cấp token mới.

## 11. Cách truyền secret vào deployment job

Secret phải được đưa tới đúng process cần dùng và không tồn tại lâu hơn cần thiết. Chọn cơ chế theo nền tảng và công cụ triển khai.

| Cách truyền | Khi phù hợp | Rủi ro/kiểm soát |
|---|---|---|
| Workload identity trực tiếp | Target hỗ trợ federation/OIDC hoặc service identity | Giữ token trong process; giới hạn audience và TTL. |
| Secret manager agent/sidecar | Job cần lấy secret hoặc refresh theo lease | Agent identity riêng; giới hạn path/secret; không expose endpoint cho process khác. |
| File tạm trên memory-backed filesystem | Tool chỉ đọc credential từ file | Permission chặt, không theo symlink, xóa sau dùng; kiểm soát core dump và backup. |
| Environment variable | Tool chỉ hỗ trợ env và job cô lập | Có thể lộ qua debug dump, child process hoặc crash report; không dùng cho secret dài hạn nếu có lựa chọn tốt hơn. |
| File descriptor/pipe | Tool hỗ trợ nhận dữ liệu qua stream | Tránh ghi ra disk; quản lý process lifetime và quyền đọc. |
| Credential helper | Registry/SSH/cloud CLI hỗ trợ helper | Helper chỉ lấy credential khi cần; không lưu plaintext trong home/cache. |

Ưu tiên workload identity/federation khi target hỗ trợ. Nếu cần secret value, lấy từ broker ngay trước bước dùng và chỉ truyền cho process cần thiết. Không đưa secret vào command-line argument, URL, Git remote, build metadata hoặc artifact.

### Environment variable không phải vùng bí mật tuyệt đối

Environment variable tiện dùng nhưng có thể bị lộ qua shell tracing, debug dump, child process, crash handler hoặc công cụ thu thập môi trường. Nếu buộc dùng, giới hạn job/process, tắt debug quanh bước nhạy cảm, không dump environment và kết thúc process sớm. Secret masking của CI chỉ là lớp hỗ trợ; không bảo đảm mọi encoding hoặc biến thể đều được che.

## 12. Dùng file secret tạm thời an toàn

Một số deployment tool chỉ nhận credential từ file. Khi đó:

- Tạo file trong thư mục tạm riêng, quyền chỉ owner đọc/ghi.
- Dùng filesystem trong memory nếu môi trường hỗ trợ và policy cho phép.
- Không dùng path cố định trong workspace dùng chung.
- Không theo symlink hoặc path do input không tin cậy cung cấp.
- Không đưa file vào cache, artifact hoặc backup.
- Không in nội dung file ra log.
- Xóa file ngay sau khi tool kết thúc.
- Thu hồi credential ở broker/target; xóa file không thay thế revoke.
- Kiểm tra core dump, swap và process snapshot theo chính sách host.

Nếu runner là container, bảo đảm secret volume không được mount vào container phụ hoặc job khác. Với runner tái sử dụng, xóa file và kiểm tra workspace là yêu cầu tối thiểu; runner ephemeral giúp giảm nguy cơ tồn dư.

## 13. Sử dụng secret trong quá trình deploy

Deployment job nên thực hiện các bước ngắn, rõ ràng:

1. Xác minh release snapshot, digest và approval.
2. Xác minh target và deployment plan.
3. Lấy workload identity token từ CI platform.
4. Yêu cầu broker cấp lease với scope/TTL đã duyệt.
5. Xác minh lease response và credential metadata.
6. Truyền credential tới đúng deployment process.
7. Triển khai artifact theo digest bất biến.
8. Ghi deployment result và request ID.
9. Dừng process sử dụng credential.
10. Revoke lease/session và xác minh kết quả.
11. Xóa file/buffer tạm và đóng job.

Không build source hoặc resolve dependency sau khi đã cấp production credential nếu không cần. Tránh chạy script tùy ý từ repository trong cùng process có quyền production. Tool triển khai nên đến từ image/tool repository đã được quản lý và pin.

### Tránh lưu secret vào plan, state hoặc log

Một số công cụ IaC hoặc deployment có thể lưu giá trị nhạy cảm trong plan, state, debug output hoặc error message. Đánh dấu trường sensitive chỉ giúp công cụ xử lý/hiển thị theo một số quy tắc; không phải bảo đảm giá trị không xuất hiện trong state. Dùng secret reference thay cho plaintext khi target hỗ trợ, mã hóa backend state, giới hạn quyền đọc và kiểm tra nội dung artifact trước khi upload.

## 14. Thu hồi ngay sau khi dùng

Khi deployment hoàn tất, job cần yêu cầu revoke lease/session. Việc xóa biến hoặc file trên runner không thu hồi credential ở target.

Quy trình thu hồi:

- Xác định lease/session ID từ issuance response.
- Dừng process đang sử dụng credential.
- Gọi revoke endpoint hoặc đóng session theo API của broker/target.
- Xác minh trạng thái lease là revoked/revocation pending/expired.
- Thu hồi session phụ hoặc credential con nếu đã tạo.
- Ghi revoke time, actor/workload identity và kết quả.
- Xóa file/buffer tạm và credential helper state.
- Đóng network connection và process còn giữ token nếu cần.

Nếu target không hỗ trợ revoke tức thời, dùng TTL ngắn nhất có thể, thu hồi ở lớp gateway/session manager khi có thể và ghi rõ giới hạn. Không tuyên bố credential đã bị vô hiệu hóa nếu chỉ xóa file trên runner.

## 15. Cleanup hook và giới hạn của nó

CI platform thường hỗ trợ finally/always/post-job step hoặc shell trap để cleanup. Đây là lớp hữu ích nhưng không thể là biện pháp duy nhất.

Cleanup có thể không chạy khi:

- Runner host bị terminate hoặc mất điện.
- Process bị kill cứng.
- Control plane hủy VM/container ngay lập tức.
- Network mất trước khi gửi revoke request.
- Job timeout vượt hard deadline.
- Credential được sao chép ra process khác.
- Target đã tạo session độc lập không phụ thuộc process gốc.

Vì vậy, kết hợp cleanup với TTL, broker lease reaper, credential expiry và target-side session policy. Đặt thời gian TTL đủ ngắn để giới hạn thiệt hại nếu cleanup thất bại.

### Best-effort cleanup

Job có thể đăng ký trap hoặc finally handler để revoke và xóa file. Nhưng phải giả định handler có thể không chạy. Nếu cleanup lỗi, ghi trạng thái chưa thu hồi và phát alert; không đổi trạng thái thành success chỉ vì deploy step trước đó thành công.

## 16. Xử lý cancellation, timeout và runner crash

Nếu job bị cancel trong khi credential còn hiệu lực:

1. CI control plane ghi cancellation event và job/run identity.
2. Broker nhận lease ID hoặc correlation ID để revoke nếu tích hợp hỗ trợ.
3. Target session được đóng hoặc đánh dấu cần thu hồi.
4. Credential hết hạn theo TTL ngay cả khi revoke request thất bại.
5. Runner/instance bị hủy hoặc quarantine theo policy.
6. Audit lưu issuance, action đã chạy, cancellation và revoke status.

Nếu runner crash trước khi gửi lease ID, broker cần liên kết lease với workload identity, job/run ID và thời điểm để tìm các lease đang hoạt động. Có thể dùng lease reaper để thu hồi lease quá hạn hoặc lease gắn với run đã kết thúc.

Không cấp credential mới tự động cho một retry mà chưa xác minh trạng thái lần chạy trước. Deployment có thể đã áp dụng một phần dù client timeout. Kiểm tra target state và audit trước khi retry để tránh lặp hành động.

## 17. Gia hạn credential và session renewal

Một số deployment hoặc migration dài hơn TTL dự kiến. Gia hạn phải được xem là một quyết định mới, có kiểm tra lại.

Broker nên xác minh:

- Workload identity vẫn hợp lệ và cùng run/job.
- Job chưa bị cancel hoặc kết thúc.
- Approval chưa hết hạn hoặc bị revoke.
- Artifact digest và target không thay đổi.
- Permission scope vẫn giống request ban đầu.
- TTL tổng và số lần gia hạn chưa vượt policy.
- Target session chưa bị thu hồi hoặc nghi lạm dụng.

Nếu cần thay đổi scope, target hoặc action, tạo request mới và xin approval phù hợp. Không dùng renewal để âm thầm nâng quyền.

## 18. Rotation và thu hồi credential tĩnh

Không phải target nào cũng hỗ trợ dynamic secret. Với hệ thống còn dùng static credential:

- Lưu secret trong secret manager, không trong repository hoặc runner image.
- Tạo credential riêng theo service/environment khi có thể.
- Giới hạn quyền và network source.
- Rotate theo lịch và ngay khi có dấu hiệu lộ.
- Dùng versioned secret reference để biết phiên bản đang được sử dụng.
- Chuyển đổi sang credential mới có overlap ngắn, sau đó revoke credential cũ.
- Theo dõi mọi nơi credential được cấp và cập nhật.
- Không giữ bản cũ hoạt động vô thời hạn để thuận tiện rollback.

Nếu rotation cần downtime hoặc thay đổi ứng dụng, lập kế hoạch chuyển đổi và kiểm thử trước. Khi credential cũ bị lộ, ưu tiên revoke và đánh giá session đã được tạo; thay password đơn thuần có thể không đóng session/token đã phát hành.

## 19. Credential cho từng loại target

| Target | Cơ chế ưu tiên | Giới hạn cần áp dụng |
|---|---|---|
| Cloud API | Federation/OIDC đổi lấy STS/session role | Account/project, resource, action, audience, session duration và session policy. |
| Kubernetes | Workload identity hoặc token service account ngắn hạn | Cluster, namespace, service account, verbs/resources và audience. |
| Container registry | Token pull/push ngắn hạn theo repository | Chỉ repository và action cần thiết; tách pull khỏi publish/delete. |
| Database migration | Dynamic database user hoặc credential riêng theo lease | Database/schema, migration role, TTL và connection limit. |
| SSH/server | SSH certificate ngắn hạn hoặc brokered access | Host group, principal, command restriction, validity và audit session. |
| KMS/HSM | Workload identity gọi key service | Key ID và operation cụ thể; không export private key. |
| Secret/config store | Broker cấp quyền đọc đúng path/version | Secret path, environment, read-only và lease TTL. |
| Deployment platform | Short-lived service identity | Service/environment cụ thể, rollout action và change reference. |

Nếu target không hỗ trợ scope đủ nhỏ, tạo gateway/broker trung gian hoặc tách account/namespace/role để thu hẹp blast radius. Không bù cho target thiếu khả năng phân quyền bằng cách phát credential admin rồi chỉ dựa vào script tuân thủ.

## 20. Ví dụ pseudoworkflow cấp và thu hồi lease

Ví dụ sau mô tả logic tổng quát. Tên lệnh là placeholder; cần thay bằng API/CLI đã được tổ chức phê duyệt.

~~~bash
set -euo pipefail

LEASE_ID=""
SECRET_FILE=""

cleanup() {
  if [ -n "$LEASE_ID" ]; then
    ./trusted-tools/revoke-lease --lease-id "$LEASE_ID" || true
  fi
  if [ -n "$SECRET_FILE" ] && [ -f "$SECRET_FILE" ]; then
    rm -f -- "$SECRET_FILE"
  fi
}
trap cleanup EXIT INT TERM

./trusted-tools/verify-release \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --environment production

./trusted-tools/request-jit-lease \
  --audience deployment-broker \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --target service-api-production \
  --ttl-policy deploy-short

LEASE_ID="$(./trusted-tools/current-lease-id)"
SECRET_FILE="$(./trusted-tools/materialize-lease-file)"
chmod 600 "$SECRET_FILE"

./trusted-tools/deploy-by-digest \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --credential-file "$SECRET_FILE"

./trusted-tools/verify-deployment \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST"

./trusted-tools/revoke-lease --lease-id "$LEASE_ID"
LEASE_ID=""
~~~

Đây là pseudoworkflow để minh họa thứ tự và trách nhiệm. Credential file phải được tạo trong thư mục tạm an toàn, không được trả ra qua stdout; ví dụ cần bổ sung cách nhận lease ID/secret metadata trực tiếp từ broker response đã xác minh. Lệnh cleanup là best effort và không thay thế TTL/lease reaper. Nếu revoke thất bại, hệ thống phải giữ trạng thái pending/failed và phát alert thay vì âm thầm coi đã thu hồi.

Không đưa secret value vào command-line argument. Trong ví dụ, credential được tham chiếu qua file tạm; nếu tool hỗ trợ workload identity trực tiếp hoặc file descriptor, ưu tiên cách không ghi plaintext ra filesystem.

## 21. Ví dụ điều kiện policy cho broker

Một policy cấp credential có thể yêu cầu đồng thời:

- Issuer và audience đúng.
- Subject thuộc repository/workflow/environment được allowlist.
- Trigger là trusted push hoặc release workflow đã bảo vệ.
- Run status và các gate bắt buộc đã hoàn tất.
- Artifact digest khớp release snapshot.
- Approval ID còn hiệu lực cho đúng target/action.
- Runner identity thuộc pool triển khai được chấp nhận.
- TTL không vượt giới hạn cho loại thao tác.
- Không có incident hold, revoke hoặc quarantine.

Kết quả policy nên là một quyết định có reason code và policy version. Broker không nên trả secret nếu bất kỳ điều kiện bắt buộc nào chưa xác minh. Lỗi identity provider hoặc approval service phải được phân biệt với policy deny; cả hai đều không được tự động chuyển thành allow.

## 22. Audit cấp phát, sử dụng và thu hồi

Audit cần đủ để xác định credential nào được cấp cho workload nào, với quyền gì, đã được dùng ở target nào và được thu hồi khi nào.

Ghi:

- Request ID, lease ID và correlation ID.
- Workload identity subject, issuer, audience, repository/workflow/run/job.
- Change/approval ID và approver reference.
- Service, environment, target/resource scope và action.
- Credential type, role/profile và policy version.
- Issued-at, expires-at, renewal count và revoke time.
- Target session ID hoặc API request ID khi có.
- Kết quả deployment và trạng thái thu hồi.
- Reason code khi deny, revoke fail hoặc lease hết hạn.

Không ghi password, token, private key hoặc secret value. Không lưu raw workload identity token. Audit log nên được gửi tới hệ thống độc lập và có quyền truy cập hạn chế; job deploy không được quyền sửa/xóa log cấp phát của chính nó.

### Kiểm tra credential đã thực sự bị thu hồi

Một revoke request thành công ở client chỉ chứng minh request đã được gửi hoặc được broker chấp nhận. Cần kiểm tra trạng thái lease, target session hoặc credential status theo khả năng hệ thống. Nếu target chỉ hỗ trợ expiry, ghi rõ credential còn hiệu lực tới thời điểm nào và theo dõi không có hoạt động bất thường sau job.

## 23. Xử lý credential bị lộ

Nếu secret xuất hiện trong log, artifact, cache, process dump hoặc bị gửi tới endpoint ngoài dự kiến:

1. Xác định secret reference/lease ID và loại credential.
2. Revoke lease/session/token nếu target hỗ trợ.
3. Disable hoặc rotate static credential nếu cần.
4. Thu hồi session con, certificate hoặc token được tạo từ credential đó.
5. Xác định job/run/runner và thời gian credential có thể đã bị truy cập.
6. Kiểm tra broker, secret manager, cloud, registry và target audit.
7. Quarantine runner hoặc artifact có liên quan.
8. Xóa bản sao trong cache/artifact/log theo quy trình, giữ evidence gốc hạn chế cho điều tra.
9. Đánh giá quyền và tài nguyên đã bị truy cập/thay đổi.
10. Tạo incident record và cải thiện redaction/permission policy.

Không chỉ xóa dòng log rồi coi sự cố đã xử lý. Credential có thể đã được sao chép trước đó; phải revoke/rotate và đánh giá các session hoặc hành động phát sinh.

## 24. Break-glass và ngoại lệ

Có thể có sự cố cần deploy khẩn khi broker hoặc identity provider không khả dụng. Break-glass phải là quy trình riêng, có phê duyệt độc lập, phạm vi hẹp và hậu kiểm.

Một quy trình break-glass nên:

- Xác định incident/change ID và lý do khẩn cấp.
- Xác minh người yêu cầu và người phê duyệt.
- Dùng credential riêng, thời hạn ngắn và quyền tối thiểu có thể.
- Ràng buộc target/action và ghi nhận artifact digest.
- Theo dõi session trực tiếp nếu phù hợp.
- Thu hồi ngay khi hoàn tất hoặc khi incident owner yêu cầu.
- Kiểm tra lại toàn bộ hành động sau triển khai.
- Ghi rõ vì sao JIT broker thông thường không hoạt động.
- Có expiry và owner cho mọi exception.

Không dùng break-glass làm đường tắt thường xuyên cho pipeline. Không lưu credential khẩn cấp trong CI variable thông thường hoặc runner image. Credential break-glass cần được quản lý riêng, kiểm tra định kỳ và có audit truy cập.

## 25. Kiểm thử negative và khả năng thu hồi

Kiểm thử trong môi trường thử nghiệm để chứng minh broker từ chối request sai và lease được thu hồi đúng.

| Kịch bản | Kết quả mong đợi |
|---|---|
| PR từ fork yêu cầu production credential | Broker deny; không phát hành lease. |
| Audience hoặc issuer không đúng | Identity verification fail. |
| Workflow/ref không nằm trong allowlist | Deny và ghi reason code. |
| Approval hết hạn hoặc bị revoke | Không cấp credential. |
| Artifact digest khác release snapshot | Dừng trước issuance. |
| Request yêu cầu role/resource ngoài scope | Policy deny. |
| TTL vượt giới hạn | Broker từ chối hoặc áp dụng maximum TTL theo policy. |
| Job đã cancelled nhưng yêu cầu renewal | Deny và thu hồi lease còn hoạt động. |
| Job hoàn tất bình thường | Revoke được xác nhận; file/process tạm được dọn. |
| Runner crash trước cleanup | Lease reaper thu hồi khi hết hạn; alert nếu cần. |
| Revoke API unavailable | Trạng thái pending/failed được ghi và theo dõi; TTL vẫn giới hạn. |
| Token xuất hiện trong log test | Secret detection phát hiện; credential bị revoke/rotate theo test procedure. |
| Retry sau timeout | Kiểm tra target state và lease cũ trước khi cấp lease mới. |
| Renewal đổi target hoặc scope | Yêu cầu request/approval mới. |
| Audit service unavailable | Không cấp thêm credential đặc quyền nếu evidence bắt buộc không bảo đảm. |

Kiểm tra cả audit record: phải có request/lease ID, identity, scope, TTL, issuance, revoke status và target action; không được chứa secret value.

## 26. Chỉ số vận hành

Theo dõi hiệu quả JIT và khả năng thu hồi:

- Tỷ lệ deployment dùng workload identity/JIT thay cho static credential.
- Số credential dài hạn còn tồn tại và owner của chúng.
- TTL trung bình và tối đa theo loại target.
- Số lease được revoke chủ động so với chỉ hết hạn.
- Thời gian từ deploy completion tới revoke confirmation.
- Số lease quá hạn nhưng vẫn active hoặc không xác định trạng thái.
- Số request bị deny do identity, approval, digest hoặc scope mismatch.
- Số lần renewal và tổng thời gian credential có hiệu lực.
- Số credential xuất hiện trong log/artifact/cache.
- Số break-glass và tỷ lệ hậu kiểm đúng hạn.
- Tỷ lệ audit record liên kết được với deployment/change ID.

Không tối ưu bằng cách đặt TTL quá ngắn khiến job liên tục phải gia hạn hoặc lỗi giữa thao tác. Chọn TTL theo thời lượng thực tế, nhưng giữ trần và yêu cầu renewal có xác minh. Mục tiêu là giảm cửa sổ lạm dụng mà vẫn bảo đảm thao tác có thể hoàn tất an toàn.

## 27. Checklist cấp bí mật triển khai ngay lúc cần và thu hồi sau khi dùng

- [ ] Build, scan và publish job không giữ production credential.
- [ ] Deployment job dùng workload identity hoặc cơ chế xác thực không cần static bootstrap secret khi có thể.
- [ ] Broker xác minh issuer, audience, subject, repository, workflow, run, ref và runner identity.
- [ ] Request cấp credential gắn change/approval ID, artifact digest, target, action và expiry.
- [ ] Approval còn hiệu lực và bao phủ đúng artifact, environment, resource và permission.
- [ ] Credential chỉ có scope cần thiết; tách service, environment và hành động.
- [ ] Dynamic secret/short-lived token có lease ID, TTL, owner và revoke path.
- [ ] TTL có giới hạn; renewal xác minh lại job, approval, digest, target và scope.
- [ ] Secret được truyền qua identity, broker/agent, file tạm hoặc channel phù hợp; không đưa vào command line.
- [ ] Environment variable, debug output, process dump, cache và artifact được kiểm soát.
- [ ] Secret file có permission hẹp, không theo symlink, không nằm trong workspace dùng chung và được xóa sau dùng.
- [ ] Deployment tool không lưu plaintext vào plan/state/log; backend state được bảo vệ.
- [ ] Job dừng process dùng credential rồi chủ động revoke lease/session.
- [ ] Cleanup hook chỉ là lớp bổ sung; TTL và lease reaper xử lý crash/cancel/timeout.
- [ ] Revoke status được xác minh; revoke fail/pending tạo alert và audit.
- [ ] Retry kiểm tra target state và lease cũ trước khi cấp credential mới.
- [ ] Credential tĩnh còn tồn tại có owner, rotation plan, scope và expiry/retirement target.
- [ ] Break-glass có approval độc lập, TTL, scope, audit và hậu kiểm.
- [ ] Audit ghi issuance, identity, scope, target, action, renewal và revoke nhưng không ghi secret value.
- [ ] Có negative tests cho fork, identity mismatch, approval expiry, scope escalation, cancel, crash và revoke failure.

Nếu một mục chưa đạt, ghi rõ target, credential type, scope, TTL, revoke mechanism, owner và điều kiện cần hoàn tất trước khi cho phép deploy đặc quyền. Ưu tiên loại bỏ static production credential khỏi CI variables và bảo đảm lease được liên kết với một workload/run cụ thể.

## Kết luận

Cấp secret just-in-time giúp giới hạn thời gian và phạm vi sử dụng credential triển khai. Pipeline cần xác minh workload identity, approval, artifact digest, target và action trước khi broker cấp một lease hoặc session ngắn hạn với quyền tối thiểu. Secret chỉ được truyền tới process cần dùng, không xuất hiện trong log, command line, cache hoặc artifact. Sau khi thao tác kết thúc, job phải dừng process và chủ động revoke; TTL, expiry và lease reaper là lớp dự phòng khi runner crash hoặc cleanup không chạy. Audit cần liên kết request, identity, scope, target, issuance và revoke mà không lưu secret value. Khi việc cấp phát và thu hồi được ràng buộc với từng deployment cụ thể, pipeline giảm nguy cơ credential tồn tại ngoài thời điểm cần thiết và hạn chế blast radius nếu job hoặc runner bị xâm nhập.
