# Giới hạn của log khi máy chạy hoặc nguồn ghi log đã bị kiểm soát

Log là nguồn dữ liệu quan trọng để điều tra pipeline CI/CD, nhưng log không tự động là sự thật. Nếu runner, host, agent ghi log hoặc thành phần chuyển tiếp đã bị xâm nhập, kẻ tấn công có thể bỏ sự kiện, sửa nội dung, tạo bản ghi giả, thay thứ tự, làm sai timestamp hoặc ngăn log được gửi đi. Một log được lưu trên hệ thống từ xa có thể còn nguyên vẹn kể từ lúc nhận, nhưng điều đó không chứng minh máy nguồn đã ghi đúng sự kiện.

Trong phần **Nhật ký và bằng chứng** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **giới hạn của log khi máy chạy hoặc nguồn ghi log đã bị kiểm soát**. Mục tiêu là phân biệt tính toàn vẹn của bản ghi với tính xác thực và độ đúng của sự kiện; nhận biết điểm mù khi host/agent bị chiếm; thu thập bằng chứng độc lập từ control plane, registry, identity provider và hệ thống đích; đồng thời bảo toàn log theo cách hỗ trợ điều tra mà không tạo cảm giác chắc chắn giả.

## 1. Log cho biết điều gì và không chứng minh được điều gì?

Một log thường phản ánh điều mà một thành phần đã quan sát hoặc quyết định ghi lại. Ví dụ, runner ghi rằng job đã chạy lệnh deploy, agent ghi rằng secret broker đã trả về credential, hoặc script ghi rằng artifact upload thành công. Nếu chính thành phần ghi log bị kiểm soát, nội dung đó có thể bị làm giả hoặc bỏ qua.

Cần phân biệt bốn thuộc tính:

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Tính toàn vẹn (integrity) | Bản ghi có bị thay đổi sau khi được bảo vệ không? | Object lock, hash chain, chữ ký và audit storage |
| Tính xác thực nguồn (authenticity) | Bản ghi có thực sự đến từ identity được khai báo không? | mTLS, workload identity, certificate hoặc chữ ký |
| Tính đúng sự kiện (truthfulness) | Sự kiện được mô tả có thực sự xảy ra như vậy không? | Đối chiếu với cloud control plane, registry và target system |
| Tính đầy đủ (completeness) | Có sự kiện nào bị thiếu, mất hoặc không được gửi không? | Sequence gap, heartbeat, collector receipt và nguồn độc lập |

Một bản ghi có thể có integrity cao nhưng vẫn sai về sự kiện. Ví dụ, host bị xâm nhập tạo một log giả rồi gửi qua mTLS đến collector. Collector lưu bản ghi đó trong kho WORM. Bản ghi không bị sửa sau khi nhận, và danh tính kết nối có thể đúng là runner đó, nhưng nội dung vẫn do attacker tạo.

Tương tự, hash chain có thể phát hiện bản ghi bị sửa hoặc xóa khỏi chuỗi sau khi tạo, nhưng không chứng minh event ban đầu là đúng. Chữ ký số chứng minh một key đã ký dữ liệu; nếu key hoặc host dùng key bị chiếm, chữ ký không bảo đảm sự kiện là thật.

## 2. Các điểm yếu khi host hoặc log source bị xâm nhập

Khi runner, máy build hoặc agent bị kiểm soát, attacker có thể tác động vào log ở nhiều tầng:

- **Ứng dụng/job:** bỏ qua log statement, ghi thông báo thành công giả hoặc không ghi lỗi.
- **Shell/process:** thay executable, wrapper, PATH hoặc script để log khác với lệnh thực thi.
- **Runner agent:** sửa nội dung, lọc event, giả mạo job ID hoặc ngăn gửi log.
- **Operating system:** thay đổi file log, process metadata, clock, user identity hoặc audit daemon.
- **Kernel/hypervisor:** can thiệp syscall, process visibility, filesystem và network telemetry.
- **Log forwarder:** drop, delay, duplicate, reorder hoặc biến đổi record trước khi gửi.
- **Local spool/cache:** xóa log chưa gửi hoặc ghi đè buffer khi disk đầy.
- **Credentials:** dùng identity hợp lệ của runner để gửi event giả tới collector.
- **Management plane:** thay đổi agent config, retention, destination hoặc logging policy để làm mất bằng chứng.

Host bị chiếm có thể tạo một chuỗi log nội bộ nhất quán nhưng sai. Vì vậy, không nên kết luận chỉ dựa trên một file log, một job summary hoặc một agent duy nhất khi có dấu hiệu compromise.

## 3. Remote logging bảo vệ điều gì và không bảo vệ điều gì?

Gửi log ngay tới collector từ xa giúp giảm nguy cơ attacker xóa toàn bộ bằng chứng sau khi chiếm host. Collector có thể lưu bản ghi vào storage bất biến, ghi receipt time và audit mọi lần truy cập. Tuy nhiên, remote logging không tự xác minh nội dung được host gửi.

| Kiểm soát | Giảm được rủi ro | Không giải quyết được |
|---|---|---|
| TLS/mTLS | Nghe lén, sửa dữ liệu trên đường truyền và kết nối từ client không có identity hợp lệ | Host hợp lệ gửi event giả |
| Remote collector | Xóa local log sau khi event đã được gửi | Drop event trước khi gửi hoặc giả mạo event tại nguồn |
| WORM/object lock | Sửa/xóa bản ghi sau khi collector lưu | Bản ghi sai ngay từ đầu |
| Hash chain | Thay đổi thứ tự/nội dung trong chuỗi nếu checkpoint được bảo vệ | Event giả được thêm hợp lệ vào chuỗi |
| Digital signature | Xác định key đã ký record và phát hiện thay đổi | Key/host bị xâm nhập hoặc signer ký nội dung sai |
| Sequence number | Phát hiện một số trường hợp mất, trùng hoặc reorder | Attacker kiểm soát nguồn có thể tạo sequence giả nếu không có checkpoint độc lập |
| Clock synchronization | Giảm sai lệch thời gian giữa hệ thống | Clock trên host bị thao túng hoặc event được ghi muộn |

Remote logging vẫn cần thiết. Cần hiểu chính xác phạm vi bảo vệ: nó giữ bằng chứng sau khi collector nhận, còn độ đúng của event phải được củng cố bằng nguồn độc lập và kiểm tra khác.

## 4. Xây dựng nhiều nguồn bằng chứng độc lập

Đối với hành động quan trọng như lấy credential, ký artifact, publish package hoặc deploy production, thu thập bằng chứng từ nhiều hệ thống có ranh giới quản trị khác nhau.

| Hành động | Log tại runner | Nguồn độc lập cần đối chiếu |
|---|---|---|
| Workflow bắt đầu/kết thúc | Job log, runner event | CI control-plane audit/API, workflow run metadata |
| Nhận OIDC token | Log của deploy script | Identity provider/token exchange audit, STS role session log |
| Đọc secret | Agent/broker response | Vault/secret manager audit, lease issuance/revoke record |
| Push artifact | CLI output | Registry audit, package digest, immutable tag history |
| Ký artifact | Signer client log | KMS/HSM audit, certificate/transparency evidence, attestation |
| Deploy workload | Script output | Cloud audit, Kubernetes API audit, deployment controller event |
| Thay policy/runner | Admin console log | Organization audit log, IAM change history, infrastructure control plane |

Các nguồn độc lập cần khác nhau về quyền quản trị hoặc đường ghi dữ liệu. Nếu runner và collector cùng dùng một credential quản trị hoặc cùng nằm trên một host, chúng có thể bị attacker kiểm soát đồng thời.

Ví dụ, log runner nói rằng package đã publish thành công. Hãy đối chiếu registry audit xem actor nào đã push, package/version nào được tạo và digest trả về là gì. Nếu log runner nói rằng deploy đã cập nhật workload, đối chiếu cloud/Kubernetes control-plane audit và runtime image digest. Nếu các nguồn mâu thuẫn, giữ cả hai bằng chứng và điều tra; không tự chọn nguồn có vẻ hợp lý hơn.

## 5. Gửi log ra ngoài theo identity và đường truyền được bảo vệ

Collector nên xác thực từng source bằng identity có thể quản lý, không dựa vào địa chỉ IP hoặc tên host do client tự khai.

Các biện pháp:

- Dùng mTLS hoặc workload identity ngắn hạn để xác thực source.
- Ràng buộc certificate/identity với runner group, instance ID hoặc workload class.
- Cấp quyền append-only theo source; runner không được đọc/xóa log của runner khác.
- Giới hạn schema, kích thước record, tốc độ gửi và loại event được chấp nhận.
- Ghi receipt timestamp tại collector và giữ source timestamp như metadata riêng.
- Dùng queue/spool mã hóa có giới hạn; theo dõi overflow, drop và retry.
- Tách quyền quản trị collector, storage, retention và audit.
- Đẩy log quản trị của collector tới một hệ thống độc lập khác.
- Cảnh báo khi source ngừng heartbeat, đổi identity hoặc gửi event sai schema.

mTLS chứng minh kết nối đến từ identity có certificate hợp lệ. Nó không chứng minh process trên host chưa bị xâm nhập. Nếu runner bị kiểm soát nhưng vẫn giữ private key/certificate, attacker có thể gửi log giả dưới identity runner đó. Vì vậy, source identity cần được kết hợp với runner attestation, instance lifecycle và control-plane metadata.

## 6. Bảo vệ event bằng sequence, hash chain và checkpoint

Một event envelope có thể mang metadata giúp phát hiện thiếu, trùng hoặc thay đổi bản ghi:

- Source identity và instance/boot ID.
- Workflow run ID, job ID và repository ID.
- Sequence number tăng đơn điệu trong một phiên.
- Source timestamp và collector receipt timestamp.
- Event type, schema version và payload digest.
- Previous-event hash hoặc chain reference.
- Key ID/certificate identity dùng để ký.
- Runner image/version và attestation reference nếu có.

Ví dụ envelope minh họa:

```json
{
  "schema": "ci-event/v1",
  "source": "runner-group-prod-02",
  "instance_id": "runner-instance-8f2a",
  "boot_id": "boot-2026-12-14T08:00:00Z",
  "workflow_run_id": "run-48152",
  "job_id": "deploy-production",
  "sequence": 1842,
  "source_time": "2026-12-14T08:14:22Z",
  "event_type": "deployment.requested",
  "payload_digest": "sha256:<DIGEST>",
  "previous_event_hash": "sha256:<PREVIOUS_HASH>",
  "key_id": "runner-attestation-key-07"
}
```

Ví dụ chỉ mô tả cấu trúc; giá trị không phải bằng chứng thực tế. Collector có thể kiểm tra sequence liên tục, hash chain và chữ ký nếu source có key được quản lý. Định kỳ tạo checkpoint hoặc signed receipt ở hệ thống độc lập để phát hiện việc quay lui hoặc thay thế cả chuỗi.

Giới hạn của cách này:

- Nếu attacker kiểm soát host trước khi event được tạo, họ có thể tạo event giả với sequence hợp lệ.
- Nếu signing key nằm trên host và có thể bị sử dụng tùy ý, attacker có thể ký event giả.
- Nếu collector chỉ nhận hash chain mà không có checkpoint độc lập, attacker có thể tạo lại một chuỗi mới.
- Nếu source reset hoặc runner bị tái tạo, sequence cần được gắn với instance/boot ID để tránh nhầm lẫn.

Sequence/hash/signature tăng khả năng phát hiện sửa đổi và thiếu dữ liệu; chúng không thay thế nguồn bằng chứng độc lập.

## 7. Xử lý timestamp, clock skew và thứ tự sự kiện

Thời gian trên host có thể bị lệch do cấu hình sai, mất đồng bộ hoặc bị attacker thay đổi. Log từ nhiều runner, cloud service và registry có thể có timestamp khác nhau.

Nên lưu riêng:

- **Source time:** thời gian do host hoặc ứng dụng ghi.
- **Collector receipt time:** thời điểm collector nhận record.
- **Provider event time:** thời gian do control plane hoặc dịch vụ bên ngoài ghi.
- **Monotonic sequence:** thứ tự tương đối trong một source/boot session.

Đồng bộ thời gian bằng nguồn được quản lý, giám sát drift và cảnh báo khi vượt ngưỡng. Không chỉ dựa vào timestamp source để sắp xếp toàn bộ sự kiện. Với điều tra, kết hợp sequence, receipt time, provider event time và quan hệ nhân quả như run ID, request ID, lease ID, artifact digest.

Nếu host báo sự kiện xảy ra trước khi credential được cấp nhưng secret manager audit ghi nhận cấp credential sau đó, cần xem xét clock skew hoặc log manipulation. Không tự sửa timestamp trong bản gốc; ghi nhận phép chuẩn hóa thời gian trong bản phân tích và giữ nguyên evidence gốc.

## 8. Phát hiện log bị thiếu, bị chặn hoặc bị làm giả

Không có log không đồng nghĩa với không có hoạt động. Một runner không gửi event có thể đã idle, bị ngắt mạng, bị tắt agent hoặc bị attacker chặn log. Cần phát hiện khoảng trống:

- Heartbeat định kỳ từ runner/agent.
- Sequence gap và event ID bị thiếu.
- Queue depth, retry count, dropped record và disk pressure.
- Collector receipt latency và source clock drift.
- Runner lifecycle event từ CI control plane.
- Job/run start và completion đối chiếu với số event nhận được.
- Mismatch giữa deploy request, cloud audit và runtime state.
- Thay đổi logging config, agent version, certificate hoặc collector endpoint.
- Event trùng lặp, sai schema hoặc xuất hiện sau khi runner đã bị hủy.

Đặt baseline theo runner group và loại job. Ví dụ, job deploy bình thường luôn tạo các event bắt đầu, identity exchange, approval, deployment request và kết quả. Nếu thiếu event giữa chuỗi, đánh dấu evidence incomplete thay vì tự suy ra bước đó không xảy ra.

Cảnh báo nên phân biệt nguồn mất kết nối, lỗi collector, retention issue và dấu hiệu compromise. Dù nguyên nhân nào, không coi job là đã được kiểm toán đầy đủ cho tới khi gap được giải thích.

## 9. Dùng attestation và measured boot đúng phạm vi

Runner có thể cung cấp attestation về image, boot state hoặc môi trường thực thi. TPM, secure boot và measured boot có thể giúp chứng minh máy khởi động từ cấu hình được phê duyệt và một số thành phần không bị thay đổi so với baseline.

Attestation hữu ích để xác minh:

- Runner instance thuộc pool/group đã được quản lý.
- Image/boot measurements khớp baseline được phê duyệt.
- Workload identity gắn với instance hoặc platform cụ thể.
- Runner chưa bị thay đổi cấu hình ngoài policy đã khai báo.
- Instance được provision và hủy theo lifecycle mong đợi.

Nhưng attestation không chứng minh mọi log ứng dụng là đúng. Một process hợp lệ trên host có thể ghi nội dung sai; một lỗ hổng runtime vẫn có thể xuất hiện sau boot; và phạm vi đo lường phụ thuộc platform. Cần xem attestation như một tín hiệu trust bổ sung, kết hợp với audit của CI control plane, cloud, registry, KMS và hệ thống đích.

Nếu runner bị nghi ngờ compromise, không tiếp tục tin log mới từ cùng identity chỉ vì certificate còn hợp lệ. Cô lập instance, thu thập evidence độc lập và tạo runner mới từ image đã xác minh.

## 10. Phân biệt log vận hành với bằng chứng kiểm toán

Log vận hành tối ưu cho debug: có thể chi tiết, dễ truy vấn và đôi khi được xoay vòng nhanh. Bằng chứng kiểm toán cần tính toàn vẹn, nguồn gốc, retention, quyền truy cập và khả năng tái dựng quyết định.

| Tiêu chí | Log vận hành | Bằng chứng kiểm toán |
|---|---|---|
| Mục đích | Debug, theo dõi hiệu năng và xử lý lỗi | Chứng minh ai đã làm gì, theo policy nào |
| Nguồn | Application, runner, agent | Control plane, identity, registry, signer, collector và target |
| Thời gian lưu | Theo nhu cầu vận hành | Theo retention/compliance/incident policy |
| Quyền sửa/xóa | Có thể có quyền vận hành hạn chế | Append-only/WORM, quản trị độc lập |
| Nội dung | Có thể nhiều chi tiết kỹ thuật | Metadata có cấu trúc, liên kết ID/digest/approval |
| Mức tin cậy | Tùy source và tình trạng host | Được xác minh, đối chiếu và ghi rõ giới hạn |

Không biến toàn bộ stdout/stderr thành bằng chứng kiểm toán duy nhất. Tạo audit event có schema cho hành động quan trọng: cấp secret, ký, publish, thay policy, approve và deploy. Giữ log debug riêng, có lọc secret và retention phù hợp.

## 11. Bảo vệ collector, storage và quy trình phân tích

Collector cũng là một thành phần quan trọng trong chuỗi bằng chứng. Nếu attacker có thể xóa log, thay retention hoặc sửa trust configuration của collector, remote logging mất ý nghĩa.

Các kiểm soát:

- Tách collector khỏi runner network và account quản trị CI.
- Dùng storage có object lock/WORM hoặc retention lock cho audit records.
- Tách quyền append, query, export, delete và quản trị retention.
- Ghi audit cho mọi truy vấn, export, thay đổi policy và hành động xóa.
- Mã hóa dữ liệu khi truyền và lưu; quản lý encryption key độc lập.
- Sao lưu log và metadata tới account/region độc lập.
- Kiểm tra định kỳ khả năng restore và xác minh integrity.
- Hạn chế quyền của analyst; export evidence cần ghi actor, query, thời gian và hash.
- Giữ nguyên bản gốc; mọi transform, redaction hoặc timeline normalization phải tạo bản dẫn xuất có liên kết tới record gốc.
- Không cho runner hoặc job CI có quyền quản trị collector/storage.

Nếu log có secret, token hoặc dữ liệu cá nhân, cần lọc trước khi đưa vào hệ thống chia sẻ rộng. Raw evidence có thể cần lưu ở vùng hạn chế; không xóa hoặc chỉnh sửa bản gốc mà không có quy trình ghi nhận và approval.

## 12. Quy trình điều tra khi nghi ngờ host hoặc log source bị kiểm soát

Khi có dấu hiệu runner/agent bị compromise, chuyển từ debug thông thường sang bảo toàn evidence:

1. Cô lập runner khỏi network và pool; tránh cho nó nhận job mới.
2. Ghi nhận instance ID, boot ID, runner group, workflow run/job ID, image version và thời điểm phát hiện.
3. Bảo toàn remote logs, collector receipts, sequence gaps, identity audit và provider control-plane logs.
4. Giữ bản snapshot/evidence theo quy trình incident; không chạy cleanup làm mất dữ liệu trước khi xác định phạm vi.
5. Thu hồi workload identity, certificate, token và credential có thể đã bị lạm dụng.
6. Kiểm tra KMS/HSM, secret manager, registry, cloud và Kubernetes audit để tìm hành động độc lập với runner.
7. Đối chiếu artifact digest, signature, provenance và deployment state; xác định artifact nào có thể bị tác động.
8. Ghi rõ nguồn nào đáng tin, nguồn nào có thể bị kiểm soát và những khoảng thời gian thiếu bằng chứng.
9. Tạo runner mới từ image đã xác minh; không tái sử dụng workspace, cache hoặc credential của instance cũ.
10. Sau điều tra, sửa collector/agent/policy, bổ sung detection và kiểm thử lại chuỗi log.

Không cố “làm sạch” log bằng cách ghi đè hoặc xóa bản ghi mâu thuẫn. Giữ cả log gốc, bản phân tích và kết luận với provenance rõ ràng. Nếu không thể xác định sự thật từ nguồn độc lập, ghi nhận giới hạn thay vì kết luận chắc chắn.

## 13. Ví dụ: đối chiếu log runner với control plane và registry

Giả sử runner log ghi rằng một image đã được publish và deploy. Một điều tra có thể đối chiếu các nguồn sau:

```text
Runner log:
  workflow_run_id = 48152
  source_sha = <COMMIT_SHA>
  claimed_image = registry.example/team/app:release

CI control plane:
  repository_id = <REPOSITORY_ID>
  workflow_id = <WORKFLOW_ID>
  event = push
  ref = refs/heads/release
  conclusion = success
  runner_instance = <RUNNER_INSTANCE>

Registry audit:
  actor_identity = <PUBLISHER_IDENTITY>
  image_digest = sha256:<DIGEST>
  push_time = <PROVIDER_TIME>

Deployment control plane:
  environment = production
  deployment_id = <DEPLOYMENT_ID>
  requested_digest = sha256:<DIGEST>
  runtime_image_id = sha256:<DIGEST>
```

Các placeholder phải được thay bằng record thật từ từng hệ thống. Cần xác minh repository/workflow identity, source SHA và run ID có khớp; digest registry có đúng artifact đã scan/ký; deployment request có approval; runtime image ID có trùng digest đã phê duyệt. Nếu runner log nói một digest nhưng registry audit ghi digest khác, coi đó là mismatch cần điều tra, không tự sửa log runner để khớp.

## 14. Checklist đánh giá độ tin cậy của log

- **Source state:** Host, runner và agent có thể bị compromise trong khoảng thời gian cần điều tra?
- **Identity:** Source identity được xác thực bằng certificate/workload identity và có gắn với instance lifecycle?
- **Remote receipt:** Collector có receipt time, sequence và trạng thái nhận event?
- **Integrity:** Storage append-only/WORM; hash/signature/checkpoint có được bảo vệ độc lập?
- **Truthfulness:** Có đối chiếu event quan trọng với cloud, CI control plane, registry, KMS và target audit?
- **Completeness:** Có heartbeat, sequence gap, dropped record, retry và queue overflow detection?
- **Time:** Có source time, receipt time, provider time và monotonic sequence riêng?
- **Key custody:** Signing key/agent identity có thể bị host compromise sử dụng để tạo event giả?
- **Collector:** Runner có quyền sửa/xóa log hoặc thay retention/trust configuration không?
- **Evidence handling:** Bản gốc được giữ nguyên; transform/export có hash và audit?
- **Incident:** Có thể cô lập runner, thu hồi identity và bảo toàn evidence mà không xóa dấu vết?
- **Conclusion:** Báo cáo điều tra có nêu rõ giới hạn, mâu thuẫn và khoảng trống bằng chứng?

Security gate hoặc incident policy nên đánh dấu evidence incomplete khi collector mất heartbeat, sequence gap chưa giải thích, source identity không xác minh được hoặc các nguồn độc lập mâu thuẫn. Với hành động đặc quyền, không chấp nhận log từ host duy nhất làm bằng chứng cuối cùng.

## Kết luận

Log từ một máy hoặc agent bị kiểm soát có thể bị làm giả, bỏ sót hoặc sắp xếp lại, ngay cả khi bản ghi đã được gửi và lưu bất biến ở nơi khác. Remote logging, mTLS, chữ ký, hash chain và WORM bảo vệ các phần khác nhau của chuỗi bằng chứng; không biện pháp nào tự chứng minh sự kiện nguồn là thật. Hãy đối chiếu hành động quan trọng với control-plane audit, identity provider, secret manager, registry, KMS và hệ thống đích; theo dõi sequence/heartbeat/gap; đồng thời giữ nguyên bằng chứng gốc và ghi rõ giới hạn khi điều tra. Một kết luận đáng tin cần nhiều nguồn độc lập và phải phân biệt điều đã xác minh với điều chỉ được host báo cáo.
