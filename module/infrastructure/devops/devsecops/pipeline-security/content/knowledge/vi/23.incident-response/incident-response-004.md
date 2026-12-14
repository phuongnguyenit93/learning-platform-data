# Thu hồi bí mật, token và quan hệ tin cậy bị ảnh hưởng

Khi một runner, workflow, repository hoặc artifact bị xâm nhập, kẻ tấn công có thể đã lấy được credential mà pipeline dùng để đọc source, tải dependency, ghi registry, ký artifact, truy cập cloud hoặc triển khai production. Xóa chuỗi secret khỏi file hoặc tắt job nghi ngờ không làm credential đã bị sao chép mất hiệu lực. Token có thể còn được dùng từ một phiên khác; refresh token có thể cấp access token mới; certificate có thể tiếp tục được chấp nhận; workload identity có thể vẫn tin một repository hoặc workflow không còn an toàn. Nếu chỉ rotate một secret mà bỏ sót quan hệ tin cậy cấp token, runner hoặc service account liên quan, quyền truy cập có thể được khôi phục ngay sau containment.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, ứng phó sự cố credential phải xử lý đồng thời bí mật, phiên đăng nhập, danh tính workload, quyền được cấp và các quan hệ tin cậy cho phép danh tính đó lấy credential. Cần xác định credential nào có thể bị lộ, ai có thể sử dụng, tài nguyên nào được phép truy cập, bản sao nào còn tồn tại và hệ thống nào chấp nhận identity đó. Thu hồi phải được thực hiện tại issuer hoặc control plane có thẩm quyền, sau đó xác minh token/certificate/session cũ thực sự bị từ chối. Credential mới chỉ được cấp sau khi nguồn phát hành, runner, workflow và trust policy đã được làm sạch.

## 1. Phân biệt secret, token, credential và trust relationship

Các thuật ngữ có liên quan nhưng không hoàn toàn giống nhau:

- **Secret:** dữ liệu nhạy cảm cần được giữ kín, như mật khẩu, API key, private key, webhook signing secret hoặc client secret.
- **Credential:** thông tin hoặc vật chứng được dùng để chứng minh danh tính hay quyền truy cập; có thể là secret, certificate, token hoặc cặp khóa.
- **Access token:** credential thường có thời hạn để gọi API theo scope/audience nhất định.
- **Refresh token:** credential dùng để xin access token mới; có thể tồn tại lâu hơn access token.
- **Session:** trạng thái xác thực đang hoạt động ở một dịch vụ, có thể tiếp tục hợp lệ sau khi mật khẩu hoặc secret nguồn đã đổi.
- **Workload identity:** danh tính của job, runner, service hoặc workload được xác thực bởi nền tảng.
- **Trust relationship:** cấu hình cho phép một issuer, principal, repository, workflow, audience hoặc account nhận danh tính/quyền ở hệ thống khác.
- **Authorization policy:** quy tắc quyết định danh tính đã xác thực được phép làm gì trên resource.

Thu hồi secret và thu hồi trust relationship là hai thao tác khác nhau. Ví dụ, xóa một cloud access key không tự đóng một OIDC trust policy vẫn cho phép workflow không tin cậy đổi token lấy role mới. Tương tự, xóa một PAT khỏi secret store không thu hồi bản PAT đã được sao chép ra ngoài; phải revoke PAT tại source provider.

## 2. Các loại credential thường xuất hiện trong CI/CD

| Loại | Mục đích | Nơi phải kiểm tra khi có sự cố |
|---|---|---|
| PAT/API token | Đọc/ghi repository, issue, package hoặc API | Source provider, token inventory, audit và session |
| OAuth access/refresh token | Truy cập dịch vụ qua OAuth | Authorization server, grant, refresh token family và client |
| Cloud access key | Truy cập cloud account/project | IAM, key status, STS/session và cloud audit |
| OIDC workload token | Đổi danh tính CI thành quyền cloud hoặc service | Issuer, audience, subject claims và trust policy |
| Service account credential | Gọi API bằng danh tính máy | Identity provider, role binding và workload mapping |
| SSH deploy key | Clone repository hoặc truy cập host | Source repository, authorized keys và host access |
| TLS/client certificate | Xác thực service hoặc kết nối | CA/PKI, certificate serial, revocation và trust store |
| Signing key | Ký artifact, image hoặc provenance | HSM/KMS/signing service, key policy và verifier trust |
| Webhook secret | Xác thực event từ producer | Sender configuration, receiver secret và event replay |
| Runner registration token | Đăng ký runner vào CI control plane | Runner manager, registration scope và runner inventory |
| Package registry token | Pull/push package và image | Registry identity, repository ACL và token audit |
| Database credential | Migration hoặc truy cập dữ liệu | Database user, session, role và connection pool |
| Deployment credential | Thay đổi production hoặc infrastructure | Deployment controller, cloud/Kubernetes RBAC và active sessions |

Một credential có thể được lưu trong secret manager, CI variable, runner environment, file cấu hình, cache, workspace, log hoặc artifact. Inventory cần tìm cả nơi phát hành, nơi lưu, nơi inject và nơi tiêu thụ; không chỉ tìm tên biến trong workflow.

## 3. Kích hoạt quy trình thu hồi khi nào?

Nên bắt đầu containment khi có bằng chứng hoặc nghi ngờ hợp lý rằng credential có thể đã bị truy cập ngoài ý muốn:

- Secret xuất hiện trong source, log, artifact, cache, build output hoặc ticket.
- Runner không tin cậy đã chạy job có secret hoặc quyền ghi.
- Token được sử dụng từ principal, IP, region, repository hoặc thời điểm bất thường.
- Có signing request hoặc deployment API call không khớp workflow/run đã được phép.
- Một workflow/action bị sửa có thể đọc secret hoặc yêu cầu workload token.
- PAT, OAuth grant, deploy key hoặc service account có scope rộng hơn nhu cầu.
- Private key hoặc backup key có thể đã rời HSM/KMS hoặc vùng kiểm soát.
- Một trust policy cho phép fork, branch hoặc workflow không tin cậy nhận quyền đặc quyền.
- Có session hoặc refresh token chưa được thu hồi sau khi secret gốc đã rotate.

Không cần chờ xác định toàn bộ phạm vi mới chặn credential có nguy cơ cao. Với credential có quyền ký, publish hoặc deploy production, ưu tiên giảm khả năng tiếp tục lạm dụng và mở incident song song với việc thu thập evidence.

## 4. Xác định phạm vi và mức độ ưu tiên

Trước khi thu hồi, xác định credential và quyền mà nó đại diện:

1. Principal hoặc workload identity nào sở hữu credential?
2. Issuer nào phát hành, token có audience, subject và expiry gì?
3. Scope, role, group, repository permission hoặc resource ACL nào được gắn?
4. Credential có thể tạo credential khác, sửa trust policy hoặc cấp quyền cho principal khác không?
5. Token/session nào đã được phát hành từ credential hoặc grant này?
6. Credential được inject vào những workflow, runner pool, environment và service nào?
7. Có bản sao trong secret store, CI variables, local files, cache, backup hoặc deployment system không?
8. Những audit log nào cho thấy credential đã được sử dụng?

Ưu tiên cao nhất thường là credential có khả năng mở rộng quyền hoặc tác động vào các ranh giới quan trọng:

| Credential/quan hệ | Tác động tiềm tàng |
|---|---|
| Signing key hoặc signing service identity | Ký artifact/provenance giả được consumer tin cậy |
| Production deploy identity | Thay workload, image, secret hoặc hạ tầng production |
| Cloud administrator/service account rộng | Tạo identity mới, đọc secret hoặc thay đổi resource |
| Registry publish token | Thay package/image mà downstream tin cậy |
| CI control-plane token | Sửa workflow, secret, runner hoặc quyền repository |
| Runner registration/management credential | Đăng ký runner trái phép hoặc chiếm pool thực thi |
| Read-only source token | Đọc source/private code và dữ liệu repository |

Read-only không có nghĩa là vô hại. Source riêng tư, cấu hình và workflow có thể chứa thông tin giúp mở rộng tấn công. Xếp ưu tiên theo quyền thực tế, exposure và blast radius, không chỉ theo tên token.

## 5. Bảo toàn evidence trước và trong khi thu hồi

Thu hồi khẩn cấp có thể làm mất một số dữ liệu vận hành, nhưng không nên trì hoãn containment để thu thập mọi log. Khi có thể, ghi nhận tối thiểu trước hoặc đồng thời:

- Credential ID, key ID, certificate serial hoặc token family ID; không sao chép secret thô vào incident ticket.
- Principal, issuer, audience, subject, scope và thời hạn.
- Thời điểm phát hiện, last-known-good và khoảng nghi ngờ bị lộ.
- Secret manager version, CI variable reference và workflow/run liên quan.
- Audit event truy cập, tạo, rotate, revoke hoặc dùng credential.
- Runner ID, host/image, job ID và repository/ref/event.
- Trust policy, role binding, group membership và permission snapshot.
- Session/refresh token có thể còn hiệu lực.
- Artifact digest, signing request, registry publish hoặc deployment event liên quan.

Lưu evidence vào hệ thống incident/audit có quyền truy cập giới hạn. Ghi người thu thập, nguồn, thời điểm, query và checksum của bản export. Không đưa giá trị token, mật khẩu hoặc private key vào log, ảnh chụp, chat hay báo cáo.

## 6. Quy trình containment theo thứ tự

Một quy trình tổng quát:

1. **Dừng cấp quyền mới:** tạm dừng job, workflow hoặc release path có thể tiếp tục lấy credential.
2. **Cô lập nguồn nghi ngờ:** disable/quarantine runner, workspace hoặc workload bị xâm nhập theo runbook.
3. **Revoke credential tại issuer:** disable key/token/grant/certificate hoặc thu hồi quyền gọi signing/deployment service.
4. **Revoke session và token dẫn xuất:** access token, refresh token, cloud session, PAT session hoặc application session.
5. **Đóng trust relationship:** loại bỏ subject/audience/repository/workflow không còn được tin, role binding và federation mapping bị ảnh hưởng.
6. **Thu hẹp authorization:** loại bỏ permission không cần thiết và chặn principal có nguy cơ.
7. **Purge bản sao có kiểm soát:** cập nhật secret store/CI variable, runner image, cache, workspace và deployment configuration.
8. **Xác minh deny:** thử kiểm tra bằng credential cũ theo cách an toàn và xem audit log chứng minh issuer từ chối.
9. **Tạo credential mới sau khi nguồn đã sạch:** dùng identity riêng, scope tối thiểu và thời hạn ngắn.
10. **Khôi phục theo từng consumer:** cấp lại quyền có kiểm soát, theo dõi và audit.

Thứ tự có thể thay đổi theo hệ thống. Ví dụ, nếu runner vẫn có thể lấy OIDC token mới, cần đóng trust policy hoặc dừng runner trước khi chỉ rotate access key. Nếu credential bị lạm dụng để sửa policy, phải xác minh policy đã được khôi phục từ nguồn tin cậy.

## 7. Thu hồi PAT, API key và token tĩnh

Với token tĩnh:

- Xác định token ID/owner và quyền hiện tại tại provider.
- Revoke token tại nơi phát hành; xóa khỏi secret store chỉ là bước dọn bản sao.
- Kiểm tra token có token family, child token hoặc application grant liên quan không.
- Kiểm tra session/cache phía dịch vụ có thể tiếp tục dùng token cũ không.
- Tìm mọi consumer: repository, workflow, runner, script, integration và operator.
- Kiểm tra audit log trước/sau thời điểm lộ để xác định hành vi.
- Tạo token mới chỉ khi cần, với scope/repository/environment hẹp hơn.
- Gắn owner và expiry; lưu token trong secret manager hoặc cơ chế inject phù hợp.

Không thay token cũ bằng token mới có cùng quyền rộng rồi coi sự cố đã xử lý. Dùng cơ hội này để giảm scope, chuyển sang workload identity hoặc token ngắn hạn nếu nền tảng hỗ trợ.

## 8. Thu hồi OAuth access token và refresh token

OAuth có nhiều lớp credential. Revoke access token có thể không đủ nếu refresh token vẫn được chấp nhận và có thể tạo access token mới.

Kiểm tra:

- Authorization grant và client/application ID.
- Access token và refresh token family.
- Token rotation/reuse detection nếu authorization server hỗ trợ.
- Session đăng nhập của user/service principal.
- Consent, delegated permission và application permission.
- Client secret hoặc private key dùng để xác thực OAuth client.
- Audience, resource server và scope được cấp.

Thu hồi grant hoặc refresh token family tại authorization server theo policy; kết thúc session nếu cần. Nếu client secret bị lộ, rotate client credential và kiểm tra token đã phát hành trước đó có bị revoke tự động hay không. Không giả định đổi client secret sẽ vô hiệu hóa access token đã phát hành.

## 9. Thu hồi cloud access key và session tạm thời

Cloud API key dài hạn thường có thể tạo session hoặc cấp quyền cho resource khác. Cần:

- Disable/delete access key tại IAM/identity provider.
- Kiểm tra role assumption, service account impersonation và session policy.
- Thu hồi session/token nếu cloud provider hỗ trợ; nếu không, giảm quyền hoặc chờ expiry theo incident plan trong khi chặn phát hành mới.
- Xác minh workload identity federation không còn chấp nhận subject không tin cậy.
- Kiểm tra credential có quyền tạo key, role, trust policy hoặc secret mới không.
- Rà soát audit log cho API call, resource change và secret access.
- Rotate các secret downstream mà principal có thể đã đọc.

Token cloud tạm thời thường có expiry, nhưng đến khi hết hạn vẫn có thể hoạt động. Chỉ xóa key gốc không nhất thiết thu hồi session đã được cấp. Cần xác minh cơ chế revoke/deny của provider và theo dõi đến khi session cũ hết hiệu lực.

## 10. Đóng trust relationship OIDC/workload federation

OIDC cho phép CI workload đổi token có claim thành quyền ở cloud hoặc service khác mà không cần lưu secret dài hạn. Trust policy thường kiểm tra issuer, audience và subject hoặc claim tương đương. Nếu policy quá rộng, workflow từ fork, branch không bảo vệ hoặc repository khác có thể nhận role đặc quyền.

Khi nghi ngờ federation bị lạm dụng:

1. Xác định issuer, audience, subject claim và role/service account được trust.
2. Xác định repository/project ID, workflow identity, ref, event và environment mà policy đang chấp nhận.
3. Tạm chặn subject hoặc audience bị ảnh hưởng tại relying party.
4. Thu hồi session đã được cấp nếu nền tảng hỗ trợ; nếu không, giảm quyền/deny ở resource và theo dõi expiry.
5. Sửa trust policy để chỉ chấp nhận repository/workflow/ref/environment cụ thể.
6. Kiểm tra mọi role binding, service account impersonation và downstream role assumption.
7. Xác minh token từ workload hợp lệ vẫn hoạt động và token từ workload không hợp lệ bị từ chối.

Không chỉ dựa vào tên branch trong claim nếu branch có thể được tạo hoặc thay đổi bởi contributor không tin cậy. Ưu tiên ID ổn định, workflow revision đã review và điều kiện bảo vệ ref được control plane xác nhận.

### 10.1. Ví dụ policy federation hẹp

Pseudocode dưới đây minh họa điều kiện; cú pháp claim thực tế phụ thuộc issuer và cloud provider:

~~~text
ALLOW role: production-deployer ONLY IF
  issuer == approved CI identity issuer
  audience == production deployment service
  repository_id == approved repository
  workflow_identity == reviewed release workflow
  workflow_revision == approved revision
  ref == protected release ref
  event_type == approved release trigger
  environment == production
OTHERWISE DENY
~~~

Policy cần được lưu trong hệ thống quản lý cấu hình có review, version và audit. Không dùng wildcard toàn tổ chức hoặc mọi branch nếu role có quyền deploy production. Khi workflow được refactor, cần cập nhật trust policy qua change control và kiểm tra cả trường hợp được phép lẫn bị từ chối.

## 11. Thu hồi signing key và quyền yêu cầu ký

Signing key bảo vệ tính xác thực của artifact và provenance. Khi key hoặc signing identity bị nghi lộ:

- Disable/revoke key hoặc certificate tại HSM/KMS/PKI/signing service.
- Thu hồi workload identity hoặc quyền gọi API ký.
- Kiểm tra key backup, replica, export và quyền quản trị.
- Kiểm tra signing request theo principal, digest, run ID, workflow và thời điểm.
- Xác định artifact đã ký trong khoảng nghi ngờ; quarantine khi không thể xác minh.
- Cập nhật verifier trust policy và certificate revocation handling.
- Tạo key mới trong vùng bảo vệ, giới hạn signer identity và loại statement được ký.
- Ký thử artifact không nhạy cảm và xác minh end-to-end trước khi mở release.

Private key nằm trong HSM vẫn có thể bị lạm dụng nếu principal bị chiếm quyền có thể gọi API ký tùy ý. Vì vậy phải thu hồi cả quyền sử dụng signing service, không chỉ kiểm tra key có export được hay không. Chữ ký lịch sử cần được đánh giá bằng timestamp, transparency record, trạng thái revoke và policy; không tự động coi mọi chữ ký cũ là hợp lệ hoặc vô hiệu.

## 12. Thu hồi SSH deploy key, certificate và webhook secret

**SSH deploy key**

- Gỡ public key khỏi repository/host/authorized_keys ở mọi nơi được sử dụng.
- Xác định key được dùng read-only hay write, phạm vi repository và account.
- Thu hồi certificate/SSH CA mapping nếu key được cấp qua CA.
- Kiểm tra agent forwarding, known_hosts và host access log.
- Tạo key mới riêng cho từng repository/automation nếu còn cần.

**TLS/client certificate**

- Xác định serial, issuer, subject, SAN, expiry và service consumer.
- Revoke certificate tại CA và cập nhật CRL/OCSP/trust store theo khả năng hệ thống.
- Rotate private key và cấp certificate mới từ nguồn tin cậy.
- Kiểm tra service có cache certificate/trust bundle và thời gian reload.
- Không coi hết hạn certificate là biện pháp thu hồi đủ nhanh cho sự cố đang diễn ra.

**Webhook secret**

- Rotate secret ở cả sender và receiver theo trình tự tránh khoảng thời gian chấp nhận sai.
- Nếu provider hỗ trợ hai secret đồng thời, dùng cửa sổ chuyển tiếp ngắn có kiểm soát.
- Kiểm tra signature validation, timestamp/replay protection và endpoint allowlist.
- Revoke hoặc thay secret cũ sau khi receiver đã xác nhận dùng secret mới.
- Kiểm tra event replay và các webhook delivery bất thường.

## 13. Thu hồi runner registration và quyền quản trị runner

Runner bị xâm nhập có thể đăng ký runner mới, lấy job, đọc secret hoặc dùng lại credential của host. Điều tra và containment cần bao gồm:

- Disable runner registration token hoặc credential quản lý runner.
- Xóa/quarantine runner không nhận diện được khỏi control plane.
- Revoke machine identity, cloud instance role hoặc service account của runner.
- Dừng runner và cô lập network theo incident policy.
- Reprovision từ image sạch thay vì chỉ xóa file nghi ngờ.
- Xác định job đã chạy trên runner và secret/token được inject.
- Kiểm tra cache, workspace, artifact staging và log.
- Rotate credential mà runner có thể đã đọc.

Nếu runner pool dùng chung nhiều repository hoặc trust tier, đánh giá tất cả consumer và job đã chạy trên pool trong khoảng nghi ngờ. Một runner ephemeral vẫn có thể để lại cache, volume, disk snapshot hoặc token trong hệ thống ngoài máy runner.

## 14. Tìm và loại bỏ bản sao secret trong pipeline

Sau khi revoke tại issuer, loại bỏ bản sao để ngăn tái sử dụng và tránh lộ tiếp:

- Secret manager versions và replication.
- CI/CD variables ở organization, group, project, repository, environment và deployment scope.
- Runner environment, filesystem, workspace và process environment.
- Build cache, package cache và shared volume.
- Log, test report, crash dump và debug trace.
- Artifact, container layer, SBOM annotation hoặc release bundle.
- IaC state, deployment manifest và configuration backup.
- Local developer machine hoặc automation integration có liên quan.

Việc xóa khỏi Git history hoặc log cần theo quy trình bảo toàn evidence và retention. Nếu secret đã commit, revoke trước; rewrite history không làm credential cũ mất hiệu lực và có thể phá audit. Không ghi giá trị secret vào lệnh shell, command history hoặc output của công cụ khi dọn dẹp.

## 15. Xác định các credential dẫn xuất và quyền có thể đã mở rộng

Một credential có thể được dùng để tạo credential khác hoặc sửa policy. Cần truy vết:

- Token exchange và role assumption.
- Service account impersonation.
- OAuth consent/grant và application permission.
- Key/certificate được tạo mới.
- Secret được đọc từ secret manager.
- PAT/deploy key được thêm vào repository.
- Runner hoặc webhook mới được đăng ký.
- Trust policy, IAM binding, group membership hoặc environment protection bị sửa.
- Registry token hoặc deployment credential được tạo từ role ban đầu.

Rà soát cả quyền được cấp gián tiếp. Nếu một service account có thể impersonate principal khác, thu hồi key ban đầu chưa đủ. Nếu principal có thể sửa trust policy, kiểm tra policy đã bị thay đổi và khôi phục từ nguồn cấu hình tin cậy.

## 16. Rotate credential theo thứ tự để tránh mất kiểm soát

Rotation không chỉ là tạo giá trị mới và cập nhật secret store. Một quy trình an toàn:

1. Xác định owner, issuer, consumers và dependency của credential.
2. Chuẩn bị identity/key mới với scope hẹp, expiry và policy đúng.
3. Cập nhật consumer được tin cậy để hỗ trợ credential mới.
4. Chuyển workload theo từng nhóm và xác minh hoạt động.
5. Revoke credential cũ tại issuer, session/token dẫn xuất và trust mapping cũ.
6. Xác minh credential cũ bị từ chối ở mọi consumer quan trọng.
7. Xóa bản sao cũ khỏi secret store, CI variables, runner và cache.
8. Theo dõi lỗi xác thực và hành vi bất thường sau chuyển đổi.
9. Ghi rotation event, approver, thời điểm và consumer đã xác minh.

Trong sự cố đang diễn ra, không duy trì cửa sổ song song dài chỉ để tránh gián đoạn. Nếu phải có overlap, giới hạn thời gian, scope, consumer và điều kiện rollback; xác định rõ ai được phép sử dụng identity mới. Với credential bị lộ, revoke cũ càng sớm càng tốt sau khi containment và chuyển đổi cần thiết đã sẵn sàng.

## 17. Kiểm tra hiệu lực thu hồi

Không đánh dấu hoàn tất chỉ vì API revoke trả thành công. Xác minh:

- Issuer hiển thị token/key/certificate/grant ở trạng thái revoked/disabled.
- Token cũ bị từ chối khi gọi endpoint kiểm tra không gây side effect.
- Refresh token cũ không thể cấp access token mới.
- Session cũ đã kết thúc hoặc quyền của nó bị deny ở resource.
- Trust policy không còn chấp nhận subject/audience không tin cậy.
- Signing service từ chối request từ principal cũ.
- Runner registration hoặc machine identity cũ không thể lấy job/quyền mới.
- Secret cũ không còn trong active CI variables hoặc workload configuration.
- Audit log ghi nhận revoke và các lần thử sử dụng sau revoke.

Một số hệ thống có cache hoặc eventual consistency. Ghi rõ thời gian propagation và kiểm tra từng region/replica. Trong lúc chờ, dùng deny rule/resource policy hoặc cô lập network để giảm rủi ro. Không thử token bị lộ bằng cách in giá trị hoặc gọi API có thể thay đổi dữ liệu; dùng kiểm tra xác thực an toàn theo hướng dẫn provider.

## 18. Cấp lại quyền theo nguyên tắc tối thiểu

Sau containment, không khôi phục nguyên trạng mọi quyền. Đánh giá lại:

- Credential có thực sự cần thiết không?
- Có thể thay bằng OIDC/workload identity ngắn hạn không?
- Có thể giới hạn theo repository, workflow, ref, event và environment không?
- Có thể chỉ cấp read cho source/dependency và tách write cho publish/deploy không?
- Token có audience và scope tối thiểu không?
- Có thể giới hạn network egress hoặc resource path không?
- Có owner, expiry, rotation và alert cho credential mới không?
- Có thể yêu cầu approval riêng cho production/signing không?

Tách danh tính theo vai trò: test, build, publish, sign, promote và deploy. Không dùng một token chung cho mọi job. Một job đọc source không cần quyền ghi registry; job scan không cần production credential; job deploy không cần private key để ký artifact.

## 19. Ví dụ ma trận thu hồi

| Nguồn nghi lộ | Thu hồi tại đâu | Quan hệ cần kiểm tra | Xác minh sau thu hồi |
|---|---|---|---|
| PAT repository | Source provider | Token scope, app grant, sessions | API từ chối token cũ |
| OAuth refresh token | Authorization server | Grant, client secret, access token family | Không thể refresh; session đã đóng |
| Cloud key | IAM/cloud identity | Assumed roles, STS sessions, impersonation | API deny và audit không còn quyền |
| OIDC trust | Cloud/service relying party | Issuer, audience, subject, role binding | Workload không hợp lệ bị deny |
| Signing key | HSM/KMS/PKI/signing service | Signer identity, verifier trust, backup key | Request từ identity cũ bị từ chối |
| SSH deploy key | Repository/host/SSH CA | Authorized keys, agent forwarding | SSH auth cũ thất bại |
| Runner credential | CI control plane/cloud IAM | Runner registration, machine identity, job scope | Runner cũ không thể đăng ký/lấy job |
| Webhook secret | Sender và receiver | Event replay, endpoint, sender identity | Signature cũ bị từ chối |
| Registry token | Registry | Namespace ACL, robot account, mirror | Pull/push cũ bị deny |
| Deployment credential | Cloud/cluster/controller | Role binding, active session, break-glass | Deploy API từ identity cũ bị deny |

Ma trận là điểm bắt đầu. Một incident có thể liên quan nhiều loại credential cùng lúc; cần lập danh sách cụ thể theo principal và consumer thay vì chỉ tick một hàng.

## 20. Ví dụ runbook thu hồi credential của runner

Khung dưới đây cần được điều chỉnh theo CI provider và cloud:

~~~text
TRIGGER:
  Runner compromise suspected or secret exposure confirmed.

CONTAIN:
  1. Pause privileged workflows using the affected runner pool.
  2. Disable runner registration/management credential.
  3. Quarantine affected runner hosts and revoke machine identity.
  4. Block new job assignment and isolate network paths as required.

INVENTORY:
  1. List jobs, repositories, refs, events and environments executed.
  2. List secrets, OIDC roles, tokens and signing/deploy permissions exposed.
  3. Preserve runner, CI, cloud, registry and identity audit evidence.

REVOKE:
  1. Revoke exposed PATs, API keys, sessions and refresh tokens.
  2. Close affected OIDC trust relationships and role bindings.
  3. Revoke signing/deployment access and inspect derived credentials.
  4. Rotate downstream secrets the runner could read.

RECOVER:
  1. Reprovision runners from a verified image.
  2. Apply narrow workload identity and permission policy.
  3. Verify old credentials are denied.
  4. Resume workflows gradually and monitor identity/audit events.
~~~

Runbook phải ghi rõ ai có quyền dừng pool, revoke token, thay trust policy, phê duyệt cấp lại quyền và xác nhận phục hồi. Không để runner đang bị nghi ngờ tự thực hiện bước xác minh chính nó.

## 21. Theo dõi sau khi thu hồi

Sau containment, theo dõi:

- Token/key/certificate cũ tiếp tục được thử sử dụng.
- Principal mới hoặc session mới được tạo bất thường.
- OIDC token exchange từ subject/ref/workflow ngoài allowlist.
- Signing request, registry push hoặc deployment call từ identity lạ.
- Runner registration mới, job chạy ngoài pool dự kiến hoặc cache access bất thường.
- Secret manager read, role assumption và IAM/trust policy modification.
- Consumer báo lỗi xác thực sau rotation.
- Credential mới có scope rộng hoặc được dùng từ vị trí không dự kiến.

Thiết lập alert theo principal, credential ID, issuer, audience, target và thời gian. Một lần thử dùng token cũ sau revoke có thể là dấu hiệu credential đã bị sao chép; giữ audit event và mở rộng điều tra.

## 22. Những sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách xử lý |
|---|---|---|
| Xóa secret khỏi CI variable | Bản sao đã lộ vẫn còn hiệu lực | Revoke tại issuer và xác minh deny |
| Chỉ rotate client secret | Access/refresh token cũ có thể còn hiệu lực | Revoke grant, token family và session |
| Chỉ xóa cloud access key | Session/role assumption đã cấp có thể tiếp tục | Revoke/deny session và kiểm tra downstream role |
| Rotate OIDC token nhưng giữ trust policy rộng | Workflow không tin cậy vẫn lấy token mới | Thu hẹp subject/audience/issuer trust |
| Chỉ revoke signing key nhưng giữ quyền gọi signer | Principal bị chiếm vẫn có thể ký bằng key mới | Thu hồi caller identity và enforce signing policy |
| Chỉ xóa runner | Machine identity/cache/session có thể còn | Disable runner ở control plane, revoke identity, reprovision |
| Cấp token mới cùng scope rộng | Giữ nguyên blast radius | Tách role và áp dụng least privilege |
| Tin API revoke trả thành công | Cache/replica/session có thể còn | Kiểm tra deny và audit trên mọi consumer |
| Xóa log hoặc rewrite history trước khi điều tra | Mất evidence và không thu hồi credential | Bảo toàn evidence; revoke trước, cleanup có kiểm soát |

## 23. Tiêu chí khôi phục và đóng incident

Chỉ khôi phục pipeline đặc quyền khi:

- Credential nghi lộ đã bị revoke/disable tại issuer.
- Session, refresh token và credential dẫn xuất đã được xử lý.
- Trust relationship và authorization policy bị ảnh hưởng đã được rà soát, sửa và review.
- Runner/workflow/source có thể đã phát hành credential đã được làm sạch hoặc reprovision.
- Secret bản sao đã được thay thế hoặc loại bỏ theo inventory.
- Credential mới có owner, scope, audience, expiry và audit rõ.
- Kiểm tra xác nhận credential cũ bị từ chối.
- Workflow hợp lệ có thể nhận identity mới; workflow không hợp lệ bị deny.
- Signing, registry, promotion và deployment gate hoạt động đúng.
- Audit evidence, khoảng trống dữ liệu và consumer bị ảnh hưởng được ghi nhận.
- Incident owner/security approver chấp thuận mở lại theo từng trust tier.

Đóng incident cần có timeline, phạm vi, credential/relationship đã revoke, consumer đã cập nhật, kết quả kiểm tra deny, artifact/deployment liên quan và hành động phòng ngừa. Nếu không thể chứng minh một session đã hết hiệu lực hoặc một consumer đã được rotate, ghi rõ rủi ro còn lại và risk owner; không tuyên bố đã thu hồi hoàn toàn.

## 24. Checklist thu hồi bí mật, token và quan hệ tin cậy

- [ ] Credential được định danh bằng ID/issuer/principal; không đưa secret thô vào ticket/log.
- [ ] Scope, role, audience, subject, expiry và resource access đã được xác định.
- [ ] Consumer, runner, workflow, environment và bản sao credential đã được inventory.
- [ ] Session, refresh token, token family và credential dẫn xuất được rà soát.
- [ ] Secret/token/key/certificate bị revoke tại issuer có thẩm quyền.
- [ ] OIDC/federation trust, role binding, impersonation và application grant bị ảnh hưởng đã được xử lý.
- [ ] Signing/deployment service đã chặn caller identity hoặc key không tin cậy.
- [ ] Runner registration, machine identity, workspace và cache được xử lý.
- [ ] Bản sao secret trong CI variable, secret manager, log, artifact và backup được rà soát.
- [ ] Audit evidence được bảo toàn với source, timestamp, query và checksum.
- [ ] Credential cũ bị từ chối; refresh/session cũ không thể cấp quyền mới.
- [ ] Credential mới có scope tối thiểu, owner, expiry và trust policy hẹp.
- [ ] Workflow hợp lệ và không hợp lệ được kiểm thử positive/negative.
- [ ] Pipeline đặc quyền chỉ được mở lại sau approval và kiểm tra end-to-end.
- [ ] Có alert cho việc sử dụng credential cũ, identity lạ và trust policy thay đổi.

## Kết luận

Thu hồi credential trong CI/CD phải bao gồm secret gốc, token và session dẫn xuất, quyền authorization, workload identity và trust relationship cho phép cấp quyền mới. Xóa secret khỏi CI variable không làm token đã lộ mất hiệu lực; đổi client secret không nhất thiết revoke access token; xóa cloud key không tự chấm dứt session đã cấp; đóng signing key nhưng giữ quyền gọi signer vẫn để lại đường lạm dụng. Điều tra cần xác định issuer, principal, scope, audience, subject, consumer và bản sao. Thu hồi tại control plane có thẩm quyền, xác minh credential cũ bị từ chối, thu hẹp trust policy, reprovision nguồn nghi ngờ và chỉ cấp credential mới sau khi pipeline đã sạch. Bằng chứng về revoke, deny, rotation và phục hồi phải được lưu để kiểm toán.
