# Tạm dừng công bố hoặc triển khai mà vẫn bảo toàn bằng chứng

Trong module `DEVSECOPS_PIPELINE_SECURITY`, khi xuất hiện dấu hiệu artifact bị thay đổi, credential bị lộ, runner bị xâm nhập hoặc security gate không còn đáng tin, tổ chức có thể cần tạm dừng publish và deploy ngay. Tuy nhiên, việc dừng vội bằng cách xóa job, xóa runner, xóa package hoặc ghi đè artifact có thể làm mất bằng chứng cần thiết để xác định nguyên nhân và phạm vi ảnh hưởng.

Mục tiêu của thao tác tạm dừng là ngăn thêm thay đổi có rủi ro, giữ nguyên trạng thái có giá trị điều tra và ghi lại chính xác những gì đã xảy ra. Cần phân biệt queue chưa chạy, job đang thực thi, artifact đã publish, rollout đang diễn ra và workload đã chạy trong production. Mỗi trạng thái có cách containment và cách bảo toàn bằng chứng khác nhau. Tạm dừng publish/deploy cũng không đồng nghĩa phải xóa artifact hoặc dừng toàn bộ dịch vụ đang chạy.

## 1. Mục tiêu và nguyên tắc khi tạm dừng

Tạm dừng là một hành động containment có phạm vi. Nó nhằm chặn hoạt động có thể làm tăng thiệt hại trong khi nhóm incident xác minh sự việc. Việc tạm dừng cần đạt bốn mục tiêu:

- Ngăn release mới hoặc deployment mới sử dụng artifact, identity hay workflow đang bị nghi ngờ.
- Ngăn job đang chờ tự khởi chạy và ngăn các bước tiếp theo tiếp tục promote nội dung không được xác minh.
- Bảo toàn log, metadata, artifact, digest, approval và trạng thái runtime cần cho điều tra.
- Giữ khả năng khôi phục có kiểm soát sau khi nguyên nhân được xử lý và evidence được đánh giá.

Các nguyên tắc cần tuân thủ:

1. **Chặn trước khi xóa:** ưu tiên freeze, revoke, quarantine hoặc pause theo phạm vi; không xóa dữ liệu trước khi xác định giá trị điều tra.
2. **Giữ nguyên bản gốc:** không chỉnh sửa report, log, artifact hoặc deployment record gốc để “làm sạch” trạng thái.
3. **Ghi lại hành động:** mọi thao tác dừng cần có người thực hiện, thời điểm, lý do, phạm vi và kết quả.
4. **Giới hạn tác động:** chỉ dừng repository, service, environment, digest hoặc principal liên quan khi có thể xác định.
5. **Không tin trạng thái do job tự khai:** xác minh từ CI control plane, registry, identity provider và deployment control plane.
6. **Tách containment khỏi remediation:** dừng phát hành trước; sửa workflow, rebuild hoặc rollback là các quyết định tiếp theo.
7. **Không làm mất khả năng quan sát:** duy trì audit/logging và bảo toàn dữ liệu cần thiết trong suốt quá trình.

Không nên trì hoãn containment chỉ để thu thập mọi bằng chứng nếu hoạt động nguy hiểm vẫn đang tiếp diễn. Trong trường hợp đó, ghi lại lý do phải hành động ngay, dữ liệu nào đã thu thập được và dữ liệu nào có thể bị mất do thao tác.

## 2. Phân biệt các trạng thái cần tạm dừng

Pipeline có nhiều giai đoạn. Một lệnh “cancel workflow” không nhất thiết dừng được thao tác đã gửi đến cloud hoặc deployment controller. Trước khi hành động, cần xác định trạng thái thực tế.

| Trạng thái | Rủi ro chính | Hành động ban đầu |
|---|---|---|
| Release chưa được tạo | Job mới có thể bắt đầu từ ref không đáng tin | Freeze trigger/ref hoặc release queue trong phạm vi |
| Job đang chờ runner | Job có thể nhận credential và thực thi sau đó | Giữ/cancel queue theo policy; ghi run/job ID và trạng thái |
| Job đang build/test | Có thể tạo artifact hoặc truy cập credential | Ghi log/metadata; dừng job nếu có nguy cơ tiếp diễn; cô lập runner khi cần |
| Job đang publish | Có thể ghi package/tag hoặc thay registry metadata | Chặn quyền ghi/session và kiểm tra trạng thái upload/publish |
| Job đang chờ deploy | Có thể bắt đầu thay đổi production | Pause queue hoặc chặn deployment authorization |
| Rollout đang diễn ra | Một phần instance đã nhận artifact mới | Pause rollout theo controller; xác minh revision và instance đã cập nhật |
| Deployment đã hoàn tất | Artifact đã chạy trong môi trường đích | Freeze release tiếp theo; xác định digest/runtime impact và đánh giá containment |
| Job đã kết thúc nhưng runner còn hoạt động | Process hoặc credential có thể tồn dư | Drain/cô lập runner; giữ log và trạng thái trước khi tái tạo |

Không giả định job hiển thị `cancelled` đồng nghĩa mọi API call, cloud operation, upload hoặc rollout đã dừng. Cần kiểm tra trạng thái từ hệ thống đích. Ví dụ, deployment controller có thể tiếp tục rollout sau khi CI job mất kết nối; registry có thể đã nhận một phần layer; session cloud có thể còn hiệu lực sau khi workflow bị cancel.

## 3. Xác định chính xác phạm vi pause

Phạm vi quá rộng có thể làm gián đoạn các release không liên quan; phạm vi quá hẹp có thể để sót đường phát hành cùng identity hoặc artifact. Ghi rõ đối tượng cần dừng trước khi thay đổi trạng thái.

Phạm vi có thể gồm:

- Repository hoặc project cụ thể.
- Workflow file, reusable workflow hoặc action revision.
- Branch, tag hoặc event type.
- CI run/job ID hoặc release ID.
- Runner group, runner ID hoặc image version.
- Signing identity, deploy role, token hoặc session.
- Package name, image digest, artifact version hoặc registry namespace.
- Service, cluster, namespace, cloud account hoặc environment.
- Một release train hoặc toàn bộ hoạt động publish của tổ chức.

Trước khi pause, trả lời các câu hỏi:

- Hành động nào đang diễn ra hoặc sắp diễn ra?
- Thành phần nào đã được xác nhận bị ảnh hưởng và thành phần nào mới chỉ nghi ngờ?
- Có identity, runner, reusable workflow hoặc registry nào được dùng chung không?
- Có job nào hợp lệ nhưng phụ thuộc cùng thành phần không?
- Pause có chặn được các workflow đang chạy hay chỉ chặn trigger mới?
- Có thao tác nào đang ở trạng thái không thể đảo ngược, như migration hoặc publish đã commit không?
- Ai có quyền thực hiện và ai sẽ xác minh pause đã có hiệu lực?

Nếu chưa xác định được phạm vi nhỏ nhất mà vẫn chặn được nguy cơ, có thể áp dụng freeze rộng hơn theo quyền incident commander, nhưng phải ghi rõ lý do và thời điểm đánh giá thu hẹp phạm vi.

## 4. Phân vai và quyền thực hiện thao tác dừng

Incident commander điều phối quyết định; owner của hệ thống thực hiện thay đổi kỹ thuật. Việc này giúp thao tác được thực hiện đúng control plane và tránh một người không hiểu tác động vô tình xóa evidence hoặc làm gián đoạn hệ thống khác.

| Vai trò | Trách nhiệm khi tạm dừng |
|---|---|
| Incident Commander | Xác định mục tiêu, phạm vi, severity, thứ tự hành động và người phê duyệt |
| CI/CD Platform Owner | Pause queue, disable trigger theo scope, ghi lại run/job state và workflow revision |
| Runner Owner | Drain runner, giữ log/metadata, cô lập host hoặc instance khi cần |
| IAM/Security Owner | Ngừng cấp session mới, revoke credential bị ảnh hưởng và lưu audit identity |
| Registry/Artifact Owner | Chặn promotion hoặc quarantine digest, giữ metadata và access log |
| Signing Owner | Tạm ngừng signer/key bị nghi lộ, giữ signing request và certificate evidence |
| Service/Environment Owner | Pause rollout, kiểm tra runtime state và quyết định tác động dịch vụ |
| Scribe/Evidence Custodian | Ghi timeline, action log, evidence reference và chain of custody |

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng người thực hiện hành động cần được ghi nhận. Nếu policy yêu cầu approval độc lập cho production freeze hoặc gỡ freeze, không bỏ qua chỉ vì người trực có quyền kỹ thuật.

## 5. Tạo incident hold record trước hoặc đồng thời với thao tác

Tạo một record để mô tả việc tạm dừng. Nếu tình huống khẩn cấp không cho phép hoàn thiện record trước, hãy ghi tối thiểu incident ID, người thực hiện, scope và thời điểm ngay sau khi containment thành công.

Thông tin cần có:

- Incident ID và lý do pause.
- Người yêu cầu, người phê duyệt và người thực hiện.
- Repository, workflow, run/job ID, ref và environment.
- Artifact/package/image digest và registry location nếu đã biết.
- Principal, role/session, signer hoặc runner liên quan.
- Hành động bị chặn: queue, publish, sign, promote, deploy hoặc runner assignment.
- Thời điểm bắt đầu, thời hạn review và điều kiện duy trì freeze.
- Trạng thái trước/sau thao tác và bằng chứng xác nhận.
- Các job/resource đã thay đổi trước khi pause có hiệu lực.
- Owner xác minh và bước tiếp theo.

Không ghi token, private key, password hoặc secret dạng rõ vào record. Dùng principal ID, key ID, session ID hoặc reference đến vault/audit log. Record cần được lưu ở hệ thống incident management có quyền hạn chế và audit, không chỉ trong workspace của runner.

## 6. Bảo toàn log CI trước khi cancel hoặc disable workflow

Log của CI platform có thể là nguồn bằng chứng quan trọng về event, actor, commit, workflow revision, job, runner và step. Trước khi cancel hoặc disable, ghi nhận các định danh và bảo toàn log theo quy trình của nền tảng.

Thông tin cần thu thập:

- Workflow run ID, job ID, attempt number và repository ID.
- Event type, actor, ref, head/base SHA và workflow path/revision.
- Thời điểm queued, started, completed/cancelled và timezone.
- Runner ID, runner group/labels, image version hoặc ephemeral instance ID.
- Job permission, environment, secret reference và OIDC request/audit nếu có.
- Step name, action/reusable workflow SHA và exit status.
- Artifact upload/download reference và digest nếu nền tảng cung cấp.
- Audit event của thao tác cancel, disable hoặc permission change.

Nếu nền tảng có chức năng export log hoặc audit event, lưu bản gốc ở kho evidence có quyền ghi riêng. Ghi checksum của bản export, thời điểm thu thập, người thu thập và nguồn. Không sửa nội dung log để loại bỏ secret; nếu phát hiện secret bị ghi vào log, hạn chế quyền truy cập, tạo bản redacted phục vụ chia sẻ và giữ bản gốc theo quy trình bảo mật/điều tra.

Không chạy lại workflow để “tái tạo log” trước khi bảo toàn run gốc. Một lần chạy mới có thể tạo thêm artifact hoặc ghi đè tag, làm phức tạp timeline.

## 7. Giữ trạng thái runner và process có giá trị điều tra

Runner có thể chứa log cục bộ, workspace, cache, process đang chạy, credential tạm hoặc dấu vết persistence. Nếu runner bị nghi compromise, cần cân bằng giữa containment và bảo toàn evidence.

Trình tự tham khảo:

1. Ghi runner ID, pool/group, job ID, instance ID và image digest.
2. Ngăn runner nhận job mới bằng cách drain hoặc disable registration theo quyền quản trị.
3. Ghi trạng thái job/process và network metadata có sẵn.
4. Nếu an toàn và cần cho điều tra, thu thập log/snapshot theo quy trình pháp chứng.
5. Thu hồi credential/session có nguy cơ bị lạm dụng.
6. Cô lập network hoặc instance theo runbook nếu cần containment.
7. Chỉ tái tạo/hủy runner sau khi evidence cần thiết được giữ hoặc có quyết định ưu tiên containment.

Không để runner nghi compromise tiếp tục nhận job để “xem có tái hiện không”. Không chạy cleanup script từ chính workspace đáng ngờ. Nếu phải hủy ngay để ngăn lateral movement, ghi rõ lý do và bằng chứng đã thu thập. Với runner ephemeral, kiểm tra cả volume, snapshot và cache được giữ lại; xóa instance không đồng nghĩa mọi dữ liệu đã bị loại bỏ.

## 8. Bảo toàn trạng thái registry và artifact

Khi tạm dừng publish, tránh xóa package hoặc tag ngay lập tức. Việc xóa có thể làm mất dữ liệu cần xác định ai đã push, nội dung nào đã thay đổi và consumer nào đã tải.

Trước hoặc đồng thời với quarantine, ghi nhận:

- Registry hostname, repository/namespace và package coordinates.
- Image manifest/package digest, tag, version và thời điểm tạo.
- Push/pull/delete audit event, principal và client identity.
- Tag movement, overwrite hoặc retention/immutability setting.
- Provenance, SBOM, signature và attestation reference.
- Artifact nào đã được promote, tải hoặc deploy.
- Quyền của token/service account có thể ghi hoặc xóa artifact.

Ưu tiên chặn digest bị nghi vấn hoặc đặt trạng thái quarantine trong policy/registry. Nếu cần chặn toàn bộ namespace, ghi rõ phạm vi và đánh giá consumer phụ thuộc. Không chỉ xóa tag; digest có thể vẫn truy cập được và artifact đã tải về vẫn tồn tại ở môi trường khác.

Giữ bản sao forensic ở kho chỉ đọc nếu cần điều tra, với quyền truy cập hạn chế và checksum. Không dùng bản quarantine làm đầu vào build/deploy. Artifact được giữ để điều tra không có nghĩa artifact được chấp nhận phát hành.

## 9. Dừng signing và bảo toàn bằng chứng ký

Nếu signer hoặc signing key bị nghi lộ, tạm ngừng ký mới từ identity/key liên quan. Cần bảo toàn log để xác định artifact nào đã được ký trong khoảng thời gian rủi ro.

Thu thập:

- Signer identity, key ID, certificate serial/fingerprint và issuer.
- Signing request ID, subject digest, caller principal và workflow/run ID.
- Timestamp, transparency log entry hoặc bundle reference nếu có.
- Trust policy, certificate policy và thời điểm thay đổi.
- Artifact/package đã được publish hoặc deploy với chữ ký đó.
- Key rotation/revocation event và session còn hiệu lực.

Không xóa certificate hoặc signing record để “vô hiệu hóa” bằng chứng cũ. Việc revoke key/identity và cập nhật consumer trust policy cần được thực hiện theo quy trình riêng. Chữ ký đã phát hành có thể vẫn được consumer chấp nhận nếu policy không cập nhật; cần xác định digest và signer bị ảnh hưởng, rồi chặn tiêu thụ theo policy.

## 10. Thu hồi credential nhưng vẫn giữ được audit

Credential bị nghi lộ có thể cần revoke ngay. Trước khi thao tác, nếu không làm tăng nguy cơ, ghi principal, token/key ID, role/session, thời điểm phát hành và hệ thống sử dụng. Không cần và không được sao chép secret dạng rõ vào evidence.

Các bước thường gồm:

- Xác định credential loại nào: OIDC session, PAT, deploy token, registry token, cloud access key, signing key hay Kubernetes credential.
- Ghi lại principal, scope, resource và audit reference.
- Ngăn cấp session mới bằng cách tạm khóa identity hoặc trust relationship.
- Revoke session/token/key theo cơ chế provider; lưu thời điểm và kết quả.
- Rotate credential tĩnh và cập nhật consumer cần thiết.
- Kiểm tra session cũ còn hiệu lực đến khi nào và hành động nào đã được thực hiện.
- Theo dõi audit để phát hiện principal cũ tiếp tục gọi API.

Không chỉ xóa secret khỏi CI settings. Session đã cấp có thể vẫn hoạt động; token có thể còn trong process memory; key có thể được sao chép sang hệ thống khác. Nếu credential dùng chung cho nhiều job, đánh giá tác động của việc revoke và tạo identity tách biệt khi phục hồi.

## 11. Tạm dừng deployment đang chờ hoặc đang diễn ra

Trước khi pause rollout, xác định controller và trạng thái thật của deployment. CI job có thể chỉ gửi yêu cầu; hệ thống đích mới là nơi điều khiển rollout.

Các bước kiểm tra:

1. Ghi deployment ID, resource ID, cluster/account, namespace và environment.
2. Ghi artifact/image digest, revision, manifest/config version và release record.
3. Xác định rollout đang queued, progressing, paused, completed hay failed.
4. Xác định instance/pod/replica đã nhận bản mới và instance nào còn bản cũ.
5. Pause rollout qua cơ chế chính thức của controller nếu cần.
6. Kiểm tra controller có tiếp tục reconcile hoặc tự retry không.
7. Ghi lại trạng thái sau pause và các thao tác đã được chấp nhận trước đó.
8. Chuyển quyết định rollback/forward fix cho service owner theo runbook.

Không mặc định rollback là an toàn. Database migration, queue format, schema hoặc external API có thể đã thay đổi. Nếu migration đang chạy, không kill process một cách tùy tiện; xác định transaction, checkpoint và khả năng phục hồi với database owner.

Nếu deployment đã hoàn tất, việc tạm dừng chủ yếu ngăn release tiếp theo và giữ nguyên trạng thái hiện tại để đánh giá. Có thể cần isolate workload hoặc chuyển traffic nếu có nguy cơ khai thác đang diễn ra, nhưng đó là quyết định containment production riêng, không phải hệ quả tự động của việc freeze pipeline.

## 12. Tách pause khỏi xóa, rollback và remediation

Các thao tác sau có mục đích khác nhau và không nên gộp thành một lệnh “cleanup”.

| Thao tác | Mục đích | Tác động evidence |
|---|---|---|
| Pause/freeze | Ngăn hoạt động tiếp theo | Thường giữ nguyên dữ liệu nếu được thiết kế đúng |
| Cancel job | Dừng tiến trình CI cụ thể | Có thể mất output tạm hoặc thay đổi trạng thái process; log cần được giữ |
| Revoke credential | Ngăn principal tiếp tục truy cập | Có thể làm thay đổi audit/session; cần lưu ID và thời điểm |
| Quarantine artifact | Ngăn artifact được tiêu thụ | Giữ nội dung để điều tra nhưng đánh dấu không được phát hành |
| Delete artifact | Xóa dữ liệu khỏi registry/store | Có thể làm mất bằng chứng và không thu hồi bản đã tải |
| Rollback | Trở về phiên bản trước | Thay đổi production state; cần ghi digest/revision trước và sau |
| Rebuild | Tạo artifact mới từ source/toolchain | Không thay thế việc giữ artifact cũ và evidence của nó |
| Eradication | Loại bỏ nguyên nhân/persistence | Có thể phá hủy hiện trường; cần phối hợp evidence collection |

Không xóa artifact nghi vấn chỉ để làm registry sạch. Không rollback trước khi ghi nhận digest/revision đang chạy. Không rebuild rồi ghi đè tag cũ mà không lưu quan hệ giữa artifact cũ và mới. Mọi thay đổi phải có record để điều tra và audit có thể tái dựng trạng thái.

## 13. Chain of custody cho bằng chứng pipeline

Chain of custody là lịch sử ai thu thập, truy cập, chuyển giao và lưu giữ evidence. Điều này đặc biệt quan trọng khi cần điều tra nội bộ, làm việc với vendor hoặc đáp ứng yêu cầu pháp lý.

Với mỗi evidence item, ghi:

- Evidence ID và mô tả.
- Nguồn gốc: CI platform, runner, registry, IAM provider, signer hoặc deployment control plane.
- Object identifier: run ID, job ID, runner ID, digest, session ID hoặc audit event ID.
- Thời điểm nguồn tạo và thời điểm thu thập; timezone/offset.
- Người hoặc service thu thập.
- Phương pháp export/capture và phiên bản công cụ nếu có.
- Checksum/hash của bản thu thập.
- Vị trí lưu, classification và quyền truy cập.
- Mỗi lần chuyển giao, truy cập hoặc tạo bản sao.
- Redaction hoặc biến đổi đã thực hiện trên bản phục vụ chia sẻ.

Giữ bản gốc read-only; nếu cần che thông tin nhạy cảm, tạo bản dẫn xuất và liên kết với evidence gốc. Không sửa trực tiếp log gốc hoặc bỏ metadata quan trọng. Hash giúp phát hiện thay đổi sau khi thu thập nhưng không tự chứng minh nguồn ban đầu là đáng tin; cần xác thực nguồn và người thu thập.

## 14. Bảo toàn dữ liệu volatile và trạng thái có thời hạn

Một số bằng chứng có thể biến mất khi job kết thúc, runner bị hủy hoặc token hết hạn. Ưu tiên ghi nhận metadata cần thiết trước khi thực hiện hành động có thể làm mất trạng thái.

Ví dụ dữ liệu volatile:

- Process tree, container, network connection và socket trên runner.
- OIDC claim, role session ID, token issuance/expiration metadata.
- Job log đang chạy, step output và event payload.
- Upload session, multipart upload hoặc registry operation đang xử lý.
- Deployment rollout state, controller event và replica distribution.
- Cache/workspace reference, temporary volume và ephemeral disk.
- Temporary approval/session trong change management hoặc environment gate.

Không lưu token bearer hoặc private key dạng rõ để bảo toàn volatile state. Ghi claim đã được xác thực, ID, thời điểm, issuer/audience/subject và audit reference. Nếu cần memory/disk capture, tuân theo pháp quy, chính sách riêng tư và quy trình pháp chứng của tổ chức; chỉ người được ủy quyền mới thực hiện.

Nếu cần revoke ngay để ngăn thiệt hại, không trì hoãn chỉ để chờ capture đầy đủ. Ghi lại trạng thái trước/sau trong phạm vi có thể và lý do ưu tiên containment.

## 15. Ví dụ runbook pause release có bảo toàn evidence

Runbook cần được điều chỉnh theo CI platform, registry và deployment controller của tổ chức. Trình tự tham khảo:

1. Incident commander xác nhận tín hiệu và mở incident record.
2. CI owner ghi run/job ID, event, ref, workflow revision, runner ID và trạng thái queue.
3. Evidence custodian export log/audit cần thiết, ghi checksum và vị trí lưu.
4. CI owner pause release queue hoặc disable trigger theo scope đã duyệt.
5. IAM owner ngăn cấp session mới/revoke credential nếu có dấu hiệu bị lạm dụng.
6. Runner owner drain/cô lập runner đáng ngờ sau khi giữ bằng chứng cần thiết.
7. Registry owner quarantine digest hoặc chặn promotion; giữ package metadata và audit.
8. Signing owner tạm dừng signer/key liên quan và bảo toàn signing record.
9. Service owner xác minh rollout/runtime state; pause controller nếu còn thay đổi.
10. IC xác nhận pause có hiệu lực qua từng control plane và cập nhật incident timeline.
11. Technical lead dựng phạm vi artifact, principal, repository và environment liên quan.
12. Không gỡ freeze cho đến khi có quyết định phục hồi được phê duyệt.

Trình tự có thể thay đổi theo mức độ khẩn cấp. Ví dụ, nếu credential đang bị dùng để xóa artifact, IAM/registry containment có thể phải diễn ra đồng thời với export log. Điều quan trọng là ghi rõ thứ tự thực tế và tác động của từng hành động.

## 16. Mẫu record cho yêu cầu tạm dừng

Mẫu sau giúp chuẩn hóa scope, owner và xác nhận hiệu lực. Đây là cấu trúc minh họa, không phải schema bắt buộc của một CI platform.

```yaml
incident_id: INC-<ID>
hold_id: HOLD-<ID>
requested_by: <AUTHORIZED_PRINCIPAL>
approved_by: <APPROVER_OR_POLICY_REFERENCE>
scope:
  repository: <REPOSITORY_ID>
  workflow: <WORKFLOW_PATH_AND_REVISION>
  ref: <BRANCH_OR_TAG>
  environment: <STAGING_OR_PRODUCTION>
  artifact_digest: sha256:<DIGEST_IF_KNOWN>
actions_blocked:
  - publish
  - promote
  - deploy
evidence:
  run_ids: [<CI_RUN_ID>]
  job_ids: [<CI_JOB_ID>]
  runner_ids: [<RUNNER_ID>]
  audit_references: [<AUDIT_EVENT_REFERENCE>]
  artifact_references: [<REGISTRY_REFERENCE>]
started_at: <RFC3339_TIMESTAMP>
review_at: <RFC3339_TIMESTAMP>
state: active
owners:
  ci_platform: <OWNER>
  identity: <OWNER>
  artifact: <OWNER>
  deployment: <OWNER>
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Không ghi secret hoặc token vào record. Nếu phạm vi chưa biết, ghi `unknown` cùng owner xác minh; không tự điền giá trị suy đoán. Mỗi thay đổi scope hoặc gỡ hold cần tạo audit event mới, không sửa mất lịch sử ban đầu.

## 17. Xác minh pause đã có hiệu lực

Một yêu cầu pause được gửi đi chưa chứng minh hoạt động đã dừng. Cần kiểm tra từ hệ thống điều khiển thực tế.

Các xác nhận nên có:

- Không có release/job mới thuộc scope được queue hoặc bắt đầu.
- Job đang chờ không thể tự khởi chạy lại khi freeze còn active.
- Job bị cancel đã kết thúc; process/runner liên quan được kiểm tra.
- Credential/session mới không thể được cấp từ trust relationship bị khóa.
- Session cũ đã được revoke hoặc có thời điểm hết hạn và biện pháp containment tương ứng.
- Artifact/digest bị quarantine không thể promote/deploy qua đường chính.
- Signer identity bị khóa không tiếp tục ký request mới.
- Deployment controller không tiếp tục rollout ngoài quyết định đã ghi.
- Audit log ghi nhận principal, thời điểm, scope và kết quả thao tác.
- Các workflow/repository khác dùng chung thành phần được đánh giá và không bị bỏ sót.

Nếu một control plane không phản hồi hoặc trạng thái không thể xác minh, ghi `unknown` và escalation. Với production release, không mặc định cho phép tiếp tục chỉ vì không nhận được lỗi từ API pause.

## 18. Những lỗi thường gặp khi tạm dừng

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Cancel workflow mà không lưu run/job metadata | Mất khả năng truy vết hoặc khó khôi phục log | Ghi ID, event, ref, runner và export log trước/đồng thời |
| Xóa artifact nghi vấn ngay lập tức | Mất bằng chứng về nội dung và nguồn publish | Quarantine theo digest và giữ bản forensic có kiểm soát |
| Chỉ xóa tag | Digest cũ vẫn có thể được tải hoặc deploy | Chặn digest và kiểm tra downstream consumer |
| Xóa runner/workspace trước khi đánh giá evidence | Mất log, process state và dấu vết persistence | Drain/cô lập; thu thập evidence khi an toàn |
| Chỉ xóa secret trong CI settings | Session/token đã phát hành có thể còn hiệu lực | Revoke tại provider và kiểm tra audit/session |
| Cho rằng cancel job dừng deployment controller | Rollout có thể tiếp tục ở hệ thống đích | Kiểm tra trạng thái controller và resource thực tế |
| Rollback ngay mà không ghi revision/digest | Mất thông tin trạng thái trước rollback | Ghi runtime state, digest và approval trước thao tác |
| Dừng toàn bộ tổ chức không có scope | Gây gián đoạn ngoài phạm vi sự cố | Dùng scope theo service, environment, identity hoặc artifact |
| Gỡ freeze khi alert biến mất | Nguyên nhân hoặc persistence có thể vẫn tồn tại | Yêu cầu điều kiện phục hồi và approval rõ |
| Chỉ lưu ảnh chụp màn hình | Thiếu log có cấu trúc, metadata và chain of custody | Export dữ liệu gốc, hash và ghi nguồn/collector |
| Ghi secret vào incident ticket | Tạo thêm nơi rò rỉ credential | Lưu ID/reference, không lưu giá trị secret |

## 19. Checklist tạm dừng và bảo toàn bằng chứng

- [ ] Incident ID, người điều phối, lý do và severity đã được ghi.
- [ ] Phạm vi pause xác định theo repository/workflow/ref/run/identity/digest/service/environment.
- [ ] Trạng thái job queue, job đang chạy, publish và rollout được kiểm tra.
- [ ] Run/job ID, event, actor, commit, workflow revision và runner ID được ghi.
- [ ] Log/audit gốc được export hoặc bảo toàn theo quy trình trước khi có thao tác phá hủy nếu an toàn.
- [ ] Runner đáng ngờ được drain/cô lập; evidence volatile được xem xét trước khi hủy instance.
- [ ] Credential/session bị ảnh hưởng được revoke/rotate tại provider; ID và thời điểm được lưu.
- [ ] Artifact/package được quarantine theo digest; tag, registry audit và downstream consumer được rà soát.
- [ ] Signing request, signer identity, key/certificate ID và attestation reference được bảo toàn.
- [ ] Deployment controller/runtime state được xác minh; không giả định cancel CI đã dừng rollout.
- [ ] Rollback, delete và remediation được tách khỏi thao tác pause.
- [ ] Evidence có nguồn, timestamp, collector, checksum, vị trí lưu và quyền truy cập.
- [ ] Secret/token/private key không xuất hiện dạng rõ trong record hoặc log chia sẻ.
- [ ] Pause được xác minh từ từng control plane; trạng thái unknown được escalation.
- [ ] Freeze có owner, thời điểm review và điều kiện gỡ rõ ràng.

## 20. Điều kiện tiếp tục phát hành sau khi pause

Tạm dừng chỉ được gỡ khi owner xác minh các nguyên nhân liên quan đã được xử lý và các điều kiện phát hành trở lại đạt yêu cầu. Không dùng thời gian chờ hoặc việc hết cảnh báo làm tiêu chí duy nhất.

Trước khi mở lại:

- Root cause và phạm vi ảnh hưởng đã được cập nhật.
- Workflow, action, runner và toolchain đã được xác minh hoặc tái tạo từ nguồn tin cậy.
- Credential/session/key bị ảnh hưởng đã được revoke/rotate; trust policy được kiểm tra.
- Artifact nghi vấn được quarantine và release record xác định rõ digest được phép.
- Artifact mới có provenance, SBOM, chữ ký và test/scan evidence khớp digest.
- Security gate bắt buộc chạy với scanner/database/policy version đáp ứng freshness.
- Approval được cấp cho đúng artifact digest và environment.
- Deployment controller, identity scope và audit đã được xác nhận.
- Có monitoring tăng cường và rollback/forward-fix plan phù hợp.
- Người có thẩm quyền gỡ freeze đã ghi quyết định và lý do.

Khôi phục theo từng giai đoạn: read-only/validation, build tin cậy, publish vào vùng thử nghiệm, deploy staging, canary production rồi mới mở rộng. Nếu phát hiện evidence sai, identity bất thường hoặc runner drift, quay lại trạng thái pause tương ứng và cập nhật incident record.

Tạm dừng công bố hoặc triển khai hiệu quả là hành động có kiểm soát, không phải thao tác xóa sạch. Chặn đúng queue, identity, digest hoặc environment; giữ nguyên log, artifact, metadata và trạng thái runtime cần điều tra; ghi lại chain of custody và xác minh từ control plane thực tế. Khi điều kiện khôi phục đạt, chỉ mở lại phạm vi đã được phê duyệt và triển khai đúng artifact có digest, provenance, chữ ký cùng security evidence hợp lệ.
