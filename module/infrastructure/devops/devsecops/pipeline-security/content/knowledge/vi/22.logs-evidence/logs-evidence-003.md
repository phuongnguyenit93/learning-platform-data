# Tập trung nhật ký và bảo vệ khỏi sửa hoặc xóa ngoài thẩm quyền

Pipeline CI/CD tạo ra bằng chứng ở nhiều hệ thống: nền tảng quản lý mã nguồn, bộ điều phối workflow, runner, scanner, registry, dịch vụ ký, hệ thống quản lý secret, cloud control plane và bộ điều khiển triển khai. Nếu mỗi nơi giữ log riêng, điều tra một lần phát hành sẽ mất thời gian ghép nối và có thể bỏ sót sự kiện. Nếu principal vận hành pipeline có thể sửa hoặc xóa log của chính mình, attacker chiếm được runner hoặc tài khoản quản trị có thể xóa dấu vết sau khi thay đổi artifact hoặc triển khai.

Tập trung nhật ký đưa các sự kiện quan trọng về một nền tảng thu thập và lưu trữ được quản lý độc lập với workload tạo ra chúng. Bảo vệ tính toàn vẹn và khả năng lưu giữ giúp chứng minh ai đã thực hiện hành động nào, trên source và artifact nào, theo policy nào, vào thời điểm nào. Mục tiêu không chỉ là giữ nhiều log mà là duy trì bằng chứng có nguồn gốc, ngữ cảnh, quyền truy cập và thời hạn lưu giữ rõ ràng.

Bài học này trình bày cách xác định nguồn log, thu thập và chuẩn hóa sự kiện, truyền dữ liệu an toàn, lưu trữ tập trung, ngăn sửa/xóa trái phép, bảo vệ bản sao và sử dụng log trong điều tra. Các nguyên tắc áp dụng cho CI/CD, cloud, registry, signing service và môi trường triển khai production.

## 1. Mục tiêu của tập trung nhật ký

Một nền tảng log tập trung cần hỗ trợ ba mục tiêu:

- **Quan sát vận hành:** theo dõi trạng thái workflow, runner, build, scan, publish và deploy.
- **Phát hiện và phản ứng:** nhận diện hành vi bất thường như quyền bị nâng, secret access trái phép, artifact bị thay thế hoặc deployment ngoài quy trình.
- **Bảo toàn bằng chứng:** giữ lại sự kiện đủ tin cậy để tái dựng hoạt động, xác định tác động và hỗ trợ audit.

Log tập trung không tự động tạo ra bằng chứng đáng tin. Nếu nguồn phát log bị xâm nhập, sự kiện có thể sai hoặc bị thiếu trước khi rời nguồn. Nếu collector có quyền ghi đè hoặc storage administrator có thể xóa mọi bản ghi, hệ thống vẫn dễ bị thao túng. Cần thiết kế bảo vệ theo nhiều lớp từ nguồn, đường truyền, ingest, storage, quyền quản trị và bản sao độc lập.

Không gom mọi dữ liệu vào một nơi mà không phân loại. Log có thể chứa token, source snippet, thông tin cá nhân hoặc metadata nội bộ. Cần xác định dữ liệu nào được thu thập, ai được xem, thời hạn lưu và cách redaction.

## 2. Xác định nguồn log quan trọng trong chuỗi CI/CD

Phạm vi thu thập cần bao phủ toàn bộ vòng đời từ thay đổi source đến deployment. Các nguồn thường gặp:

| Nguồn | Sự kiện cần ghi |
|---|---|
| Source control | Commit, push, pull request, review, branch protection, tag và thay đổi quyền |
| CI orchestration | Workflow start/end, trigger, job, step, actor, permission và approval |
| Runner | Registration, allocation, image/version, command execution metadata, cleanup và failure |
| Build system | Source revision, toolchain, dependency, build parameters và artifact output |
| Security scanner | Tool/ruleset version, scope, finding summary, exception và gate decision |
| Artifact registry | Upload, download, overwrite attempt, delete, promotion và digest |
| Signing service | Sign request, signer identity, key ID, digest, verification và revocation |
| Secret manager | Credential access, issuance, rotation, revoke và denied request |
| Cloud control plane | IAM change, role assumption, resource modification và API activity |
| Deployment platform | Approval, target, artifact digest, rollout, rollback và result |
| Kubernetes/runtime | Admission decision, workload identity, deployment change và privileged operation |
| Exception/policy service | Exception create, approve, renew, expire, revoke và policy update |

Không chỉ thu thập log của bước thành công. Các lần bị từ chối, thất bại, timeout, hủy, retry và thay đổi cấu hình cũng là bằng chứng quan trọng. Đặc biệt, cần ghi lại thay đổi quyền và policy vì chúng có thể làm thay đổi ý nghĩa của những sự kiện sau đó.

## 3. Xác định sự kiện tối thiểu cần có

Mỗi sự kiện nên đủ thông tin để trả lời ai, làm gì, với đối tượng nào, ở đâu, khi nào và kết quả ra sao.

Các trường chung nên xem xét:

- Event ID duy nhất.
- Timestamp do nguồn tạo và timestamp collector nhận.
- Source system, service và environment.
- Principal hoặc workload identity.
- Actor type: người dùng, service account, runner hoặc controller.
- Action/operation.
- Target resource hoặc object.
- Repository, commit SHA, workflow ID và run ID nếu liên quan.
- Artifact name, version và digest nếu liên quan.
- Request/correlation ID.
- Kết quả: success, denied, failed, timeout hoặc cancelled.
- Reason/error code.
- Policy version và approval reference khi có.
- Event schema version.

Không phải mọi nguồn đều cung cấp tất cả trường. Ghi rõ trường nào do nguồn xác thực, trường nào được collector bổ sung và trường nào là metadata chưa xác minh. Không tự tạo actor identity từ tên hiển thị hoặc chuỗi do job truyền vào.

## 4. Chuẩn hóa schema và giữ lại ngữ cảnh nguồn

Nhiều nền tảng có tên trường và cách biểu diễn khác nhau. Chuẩn hóa giúp truy vấn xuyên hệ thống, nhưng chuyển đổi không được làm mất bằng chứng gốc.

Thực hành tốt:

- Dùng schema chung có version.
- Giữ raw event hoặc payload gốc trong vùng lưu trữ phù hợp.
- Tạo normalized event riêng với mapping được quản lý.
- Lưu source event ID và collector ID.
- Ghi parser/normalizer version.
- Giữ timestamp nguồn và timestamp ingest riêng.
- Chuẩn hóa identity bằng ID ổn định khi có.
- Giữ trường gốc khi mapping có thể gây mất thông tin.
- Không ghi đè raw event bằng dữ liệu đã chuẩn hóa.
- Kiểm tra schema trước khi đưa event vào hệ thống phân tích.

Chuẩn hóa không có nghĩa tin mọi field. Ví dụ, branch name, commit message, artifact label và error text có thể do contributor kiểm soát. Khi dùng chúng trong dashboard, query hoặc cảnh báo, phải escape và xử lý như dữ liệu không tin cậy.

## 5. Thu thập log từ nguồn theo cách có kiểm soát

Có thể dùng agent, collector, webhook, API pull, event stream hoặc integration native. Chọn phương thức theo độ tin cậy và yêu cầu của từng nguồn.

Yêu cầu:

- Xác thực nguồn gửi bằng credential riêng hoặc workload identity.
- Giới hạn collector chỉ đọc đúng loại sự kiện cần thiết.
- Ưu tiên push/pull qua TLS; dùng mTLS khi phù hợp.
- Không dùng một token ghi chung cho mọi nguồn.
- Ghi source identity và collector identity.
- Hỗ trợ retry có kiểm soát, deduplicate và backpressure.
- Theo dõi event bị drop, delay hoặc parse failure.
- Giới hạn payload size và tốc độ ingest.
- Tách kênh ingest production khỏi dữ liệu thử nghiệm.
- Không để runner untrusted có quyền xóa hoặc thay đổi event đã gửi.

Nếu dùng webhook, xác minh chữ ký/request authentication, timestamp và chống replay theo cơ chế của nền tảng. Nếu dùng API polling, quản lý cursor/checkpoint để tránh bỏ sót hoặc đọc trùng. Không chỉ dựa vào địa chỉ IP để xác thực nguồn.

## 6. Bảo vệ đường truyền và buffer

Log thường đi qua queue, forwarder hoặc collector trước khi đến storage. Mỗi điểm trung gian có thể làm mất, sửa hoặc giữ lại dữ liệu nhạy cảm.

Kiểm soát:

- Mã hóa đường truyền bằng TLS phù hợp.
- Xác thực hai chiều khi kiến trúc hỗ trợ.
- Dùng credential ingest riêng theo source hoặc tenant.
- Giới hạn quyền queue/topic và consumer.
- Mã hóa buffer và spool file trên disk.
- Đặt retention ngắn cho buffer cục bộ.
- Không lưu raw secret trong retry queue.
- Theo dõi queue lag, dropped event và retry count.
- Có cơ chế chống replay và deduplication.
- Không cho job CI truy cập trực tiếp vào storage admin endpoint.

Khi collector offline, buffer có thể cần lưu tạm. Runner ephemeral không nên là nơi lưu log duy nhất. Nếu event không thể gửi, phải ghi nhận khoảng trống telemetry và cảnh báo; không âm thầm bỏ qua.

## 7. Tách quyền tạo log, đọc log và quản trị log

Một trong các kiểm soát quan trọng nhất là separation of duties. Principal tạo sự kiện không nên có quyền xóa bằng chứng; người phân tích không nhất thiết cần quyền thay đổi retention hoặc storage policy.

| Vai trò | Quyền phù hợp |
|---|---|
| Log producer | Gửi event vào endpoint/topic được cấp |
| Collector | Đọc nguồn, xác thực và chuyển tiếp event |
| Analyst | Tìm kiếm và đọc dữ liệu theo phạm vi |
| Security investigator | Đọc raw evidence và export theo quy trình |
| Retention administrator | Quản lý retention/hold với approval riêng |
| Storage administrator | Quản lý hạ tầng nhưng không tự ý xóa evidence bất biến |
| Auditor | Đọc audit và xác minh chain of custody |
| Platform owner | Vận hành pipeline ingest và theo dõi health |

Không dùng tài khoản quản trị chung cho ingest, search, delete và retention. Dùng danh tính riêng, MFA cho thao tác quản trị và quyền ngắn hạn khi có thể. Các thao tác nhạy cảm như thay đổi retention, legal hold hoặc export lớn cần approval và audit độc lập.

## 8. Lưu trữ bất biến và cơ chế WORM

WORM (Write Once, Read Many) là mô hình lưu trữ cho phép ghi dữ liệu nhưng hạn chế sửa hoặc xóa trong thời hạn được cấu hình. Object Lock hoặc immutable retention trên storage có thể hỗ trợ yêu cầu này nếu được cấu hình đúng.

Khi thiết kế immutable storage:

- Bật retention mode phù hợp với yêu cầu pháp lý và vận hành.
- Xác định retention period theo loại log.
- Bảo vệ quyền thay đổi retention và legal hold.
- Tách quyền ghi object khỏi quyền quản trị bucket/container.
- Bật versioning nếu phù hợp.
- Ngăn overwrite hoặc delete trong thời gian bảo vệ.
- Theo dõi thao tác thay đổi policy và lifecycle.
- Kiểm thử thực tế rằng principal thông thường không thể sửa/xóa object.
- Lưu audit của storage control plane ở miền độc lập.

WORM không có nghĩa dữ liệu không bao giờ bị mất. Misconfiguration, hết retention, lỗi tài khoản quản trị hoặc xóa key mã hóa có thể làm mất khả năng truy cập. Cần kiểm soát cả policy, key lifecycle, backup và tài khoản quản trị.

## 9. Phân biệt append-only, versioning và immutability

Các cơ chế này có mức bảo đảm khác nhau:

| Cơ chế | Bảo vệ gì | Giới hạn |
|---|---|---|
| Append-only application | Ứng dụng chỉ thêm event | Admin hoặc storage layer có thể sửa/xóa nếu không có kiểm soát khác |
| Object versioning | Giữ các phiên bản object | Người có quyền cao có thể xóa version hoặc thay policy |
| Retention lock/WORM | Ngăn sửa/xóa trong thời hạn | Phụ thuộc mode, cấu hình, quyền và retention |
| Hash chain | Phát hiện thay đổi thứ tự/nội dung nếu chain được xác minh | Không ngăn xóa toàn bộ chain hoặc tạo lại nếu không có anchor độc lập |
| Digital signature | Gắn event/batch với signer | Không tự ngăn xóa hoặc bảo đảm nguồn ký an toàn |
| External transparency anchor | Cho phép đối chiếu digest với nơi độc lập | Cần bảo vệ anchor và cơ chế truy xuất |

Không gọi hệ thống append-only là immutable nếu administrator vẫn có thể sửa hoặc xóa dữ liệu. Hãy mô tả chính xác cơ chế, threat model và quyền có thể vượt qua nó.

## 10. Phát hiện sửa đổi bằng hash chain và chữ ký

Có thể tăng khả năng phát hiện thay đổi bằng cách tính digest cho từng event hoặc batch và liên kết các digest thành hash chain. Khi event bị sửa hoặc xóa giữa chuỗi, phép xác minh sẽ phát hiện sai lệch.

Ví dụ khái niệm:

~~~text
H0 = trusted_initial_value
H1 = HASH(H0 || canonical_event_1)
H2 = HASH(H1 || canonical_event_2)
H3 = HASH(H2 || canonical_event_3)
...
~~~

Để cơ chế hữu ích, cần:

- Định nghĩa canonical serialization để cùng event luôn tạo cùng bytes.
- Ghi rõ thuật toán hash và version.
- Ký hoặc anchor digest định kỳ bằng identity riêng.
- Lưu anchor ở hệ thống độc lập với nơi lưu event.
- Xác minh chain định kỳ và khi export evidence.
- Ghi lại sequence number, gap và event count.
- Bảo vệ private key ký anchor.
- Xử lý batch retry và duplicate event rõ ràng.

Hash chain phát hiện thay đổi khi có anchor đáng tin, nhưng không tự ngăn attacker xóa toàn bộ log hoặc thay chain cùng anchor nếu họ kiểm soát cả hai. Cần lưu anchor độc lập, WORM và audit control plane.

## 11. Bảo vệ log khỏi bị xóa bởi tài khoản bị xâm nhập

Attacker có thể cố xóa log qua tài khoản cloud admin, CI admin, registry admin hoặc quyền quản trị SIEM.

Các biện pháp:

- Tách log archive sang account/project/subscription riêng.
- Không cho CI runner hoặc release service quyền delete log.
- Dùng immutable retention với lock được bảo vệ.
- Tách quản trị key mã hóa khỏi quản trị storage.
- Yêu cầu approval hai người cho thao tác nhạy cảm.
- Gửi audit control-plane tới miền độc lập.
- Cảnh báo khi có delete attempt, retention change hoặc bucket policy change.
- Dùng backup ở account/region khác.
- Giới hạn quyền break-glass và ghi audit bất biến cho lần sử dụng.
- Kiểm tra định kỳ quyền thực tế bằng negative test.

Nếu attacker chiếm một tài khoản pipeline, họ không nên có thể xóa log của chính workflow hoặc làm thay đổi audit record ở hệ thống trung tâm. Cần xem xét cả quyền kế thừa từ group, role binding và service account, không chỉ policy trực tiếp.

## 12. Quản lý thời gian và thứ tự sự kiện

Điều tra CI/CD thường cần nối sự kiện từ nhiều hệ thống. Đồng hồ lệch hoặc timestamp không rõ timezone có thể làm sai thứ tự.

Thực hành tốt:

- Đồng bộ host và service với nguồn thời gian được quản lý.
- Lưu timestamp UTC theo định dạng có timezone.
- Giữ timestamp do nguồn phát và thời điểm collector nhận.
- Ghi clock offset hoặc trạng thái đồng bộ khi có thể.
- Không giả định thứ tự ingest là thứ tự xảy ra.
- Dùng event ID, run ID và correlation ID để nối sự kiện.
- Xử lý event đến trễ và event replay.
- Ghi nhận khoảng trống sequence hoặc checkpoint.
- Không cho người gửi tự đặt timestamp làm nguồn duy nhất.

Timestamp do source cung cấp hữu ích nhưng có thể sai nếu runner bị kiểm soát. Timestamp collector nhận giúp đối chiếu độc lập. Với sự kiện quan trọng, dùng thêm sequence number, service-side audit hoặc trusted timestamp theo yêu cầu.

## 13. Bảo vệ log chứa secret và dữ liệu nhạy cảm

Log có thể vô tình ghi token, password, authorization header, connection string, source snippet hoặc thông tin cá nhân. Tập trung log làm tăng khả năng tìm kiếm nhưng cũng tập trung rủi ro.

Kiểm soát:

- Không log secret ngay từ ứng dụng hoặc workflow.
- Dùng redaction tại nguồn và collector.
- Kiểm tra masking bằng synthetic credential.
- Hạn chế raw log chỉ cho investigator được phép.
- Tách raw evidence và view đã redact.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Không dùng secret hoặc PII làm index label.
- Không đưa raw log vào chat/ticket ngoài phạm vi.
- Có quy trình xử lý nếu phát hiện secret đã ghi vào log.
- Revoke/rotate credential thật bị lộ; redaction không thay thế thu hồi.

Redaction phải được kiểm thử vì token có thể xuất hiện ở dạng encoded, split qua nhiều dòng hoặc nằm trong JSON/XML. Giữ bản gốc chỉ khi có căn cứ và kiểm soát truy cập chặt; nếu dữ liệu nhạy cảm bị lưu sai, xử lý theo incident và retention policy.

## 14. Mã hóa và quản lý khóa lưu trữ

Mã hóa at-rest bảo vệ log khi storage hoặc media bị truy cập ngoài ý muốn, nhưng hiệu quả phụ thuộc quyền quản lý key.

Yêu cầu:

- Dùng encryption at rest của storage và TLS khi truyền.
- Quản lý key trong KMS/HSM hoặc dịch vụ được phê duyệt.
- Tách key theo môi trường hoặc mức phân loại khi cần.
- Giới hạn principal được decrypt.
- Audit key use, rotation, disable và policy change.
- Có kế hoạch backup/recovery key phù hợp retention.
- Không để runner giữ key giải mã archive dài hạn.
- Kiểm tra quyền decrypt độc lập với quyền đọc metadata.
- Định nghĩa xử lý khi key bị compromise hoặc hết hạn.

Nếu key bị xóa hoặc mất, log có thể còn nguyên object nhưng không thể đọc. Vì vậy, key lifecycle và backup là một phần của khả năng bảo toàn bằng chứng. Không cho một admin đơn lẻ vừa xóa log vừa xóa key để làm mất dấu vết.

## 15. Phân vùng lưu trữ theo loại và thời hạn log

Không phải mọi log đều cần cùng retention. Cần phân loại theo giá trị điều tra, yêu cầu pháp lý, chi phí và độ nhạy cảm.

Ví dụ phân vùng:

- Operational logs: phục vụ vận hành ngắn hạn và troubleshooting.
- Security events: sự kiện xác thực, quyền, policy và phát hiện bảo mật.
- Release/deployment evidence: commit, artifact digest, approval, signer và deploy result.
- Audit/control-plane logs: thay đổi quyền, storage, key, retention và cấu hình.
- Incident evidence: dữ liệu được giữ riêng theo case và legal hold.
- Debug/verbose logs: retention ngắn, cần kiểm soát dữ liệu nhạy cảm.

Mỗi lớp cần có owner, retention period, access policy, encryption, backup và cách xử lý hết hạn. Không giữ mọi debug log vô thời hạn; cũng không xóa deployment evidence trước khi hết thời gian audit cần thiết.

Retention phải được cấu hình trong storage/policy engine, không chỉ ghi trong tài liệu. Mọi thay đổi thời hạn cần review và audit.

## 16. Legal hold và bảo toàn bằng chứng sự cố

Khi có incident, investigation hoặc yêu cầu pháp lý, một số log cần được giữ lâu hơn retention thông thường.

Quy trình:

1. Tạo case/incident ID và xác định phạm vi dữ liệu.
2. Xác định nguồn, thời gian, repository, run, artifact và principal liên quan.
3. Áp legal hold hoặc retention lock theo thẩm quyền.
4. Chụp/export evidence theo quy trình có kiểm soát.
5. Tính digest và ghi metadata nguồn.
6. Lưu bản sao trong kho evidence riêng có access control.
7. Ghi người thu thập, thời điểm, công cụ và thao tác đã thực hiện.
8. Giữ audit mọi lần truy cập, sao chép và chuyển giao.
9. Gỡ hold chỉ khi người có thẩm quyền phê duyệt.
10. Sau khi hold kết thúc, áp dụng retention thông thường hoặc yêu cầu mới.

Không chỉnh sửa raw evidence để dễ đọc. Nếu cần normalize hoặc redact, tạo bản dẫn xuất riêng và giữ liên kết tới digest của bản gốc. Không dùng bản dẫn xuất thay thế bản gốc trong chain of custody.

## 17. Backup và phục hồi log

Immutable storage không thay thế backup. Một lỗi cấu hình, mất account, hỏng region, key issue hoặc sự cố nhà cung cấp có thể làm mất khả năng truy cập.

Thiết kế backup cần xem xét:

- Bản sao ở account hoặc security boundary độc lập.
- Region hoặc site khác theo yêu cầu phục hồi.
- Retention và immutability cho backup.
- Mã hóa và key recovery.
- Backup metadata, index và schema cần để đọc log.
- Kiểm tra integrity sau sao chép.
- Kiểm thử restore định kỳ.
- RPO/RTO phù hợp mục tiêu điều tra và vận hành.
- Quy trình phục hồi khi account trung tâm bị compromise.

Không chỉ kiểm tra backup job báo success. Phải thử restore dữ liệu mẫu, xác minh digest, đọc được nội dung và truy vấn được metadata. Backup chỉ có giá trị khi có thể khôi phục và xác minh.

## 18. Tìm kiếm, export và chia sẻ bằng chứng

Tập trung log giúp tìm kiếm xuyên hệ thống, nhưng query và export có thể làm lộ dữ liệu hoặc thay đổi ngữ cảnh.

Kiểm soát:

- RBAC/ABAC theo repository, service, environment và incident.
- Giới hạn quyền export raw log.
- Ghi audit query nhạy cảm và bulk export.
- Redact secret trong kết quả hiển thị.
- Escape field không tin cậy trong dashboard.
- Không cho query parameter chạy command hoặc truy cập nguồn ngoài.
- Giới hạn thời gian, số record và dung lượng export.
- Gắn export với requester, case ID và thời điểm.
- Ký hoặc tạo digest cho evidence bundle.
- Chia sẻ qua kho được kiểm soát, không gửi file raw qua kênh công khai.

Một người có quyền đọc dashboard không nhất thiết cần quyền tải toàn bộ raw logs. Phân quyền theo nhu cầu và giữ audit cho các thao tác truy xuất.

## 19. Liên kết log với source, build, artifact và deployment

Để tái dựng release, log cần có correlation giữa các hệ thống.

Các định danh nên liên kết:

- Repository ID và commit SHA.
- Pull request/review ID.
- Workflow ID/revision và run ID.
- Runner ID/image digest.
- Build invocation và toolchain version.
- Dependency snapshot hoặc SBOM digest.
- Artifact digest và registry reference.
- Provenance/attestation digest.
- Signer identity và signing event ID.
- Approval/change record.
- Deployment ID, target environment và runtime revision.

Dùng correlation ID hoặc release ID xuyên suốt khi nền tảng hỗ trợ. Không chỉ ghép theo tên artifact hoặc timestamp gần nhau. Nếu một hệ thống không hỗ trợ correlation ID, tạo mapping có nguồn gốc và ghi cách mapping được tạo.

Mục tiêu là truy ngược từ workload đang chạy tới digest, signer, builder, commit và review; đồng thời truy xuôi từ commit tới các artifact và môi trường đã nhận nó.

## 20. Phát hiện khoảng trống telemetry và hành vi xóa/sửa

Nền tảng log cần tự giám sát. Việc không có event có thể là bình thường hoặc dấu hiệu collector bị tắt, quyền bị thay đổi hay log bị chặn.

Theo dõi:

- Nguồn quan trọng ngừng gửi event.
- Ingest delay hoặc queue backlog tăng.
- Event drop, parse error hoặc sequence gap.
- Thay đổi collector configuration.
- Thay đổi retention, object lock hoặc bucket policy.
- Delete/overwrite attempt.
- IAM role hoặc service account được nâng quyền.
- Audit logging bị tắt.
- Key mã hóa bị disable/delete.
- Bulk export hoặc truy cập bất thường.
- Runner hoặc workflow cố ghi trực tiếp vào log archive.

Thiết lập heartbeat từ nguồn và collector. Cảnh báo khi không có event trong khoảng thời gian kỳ vọng, nhưng phân biệt giờ thấp điểm với telemetry failure. Một hệ thống không nhận log không thể được coi là hệ thống không có sự kiện.

## 21. Quy trình điều tra và chain of custody

Khi dùng log làm bằng chứng, cần chứng minh dữ liệu được thu thập và xử lý như thế nào.

Một hồ sơ chain of custody nên ghi:

- Case ID và mục tiêu thu thập.
- Nguồn hệ thống, account/tenant và phạm vi thời gian.
- Query/filter và người thực hiện.
- Thời điểm export và timezone.
- Tool/version dùng để thu thập.
- Digest của raw export và số lượng record.
- Nơi lưu, encryption/key reference và retention/hold.
- Người nhận/chuyển giao và timestamp.
- Mọi thao tác normalize, redact hoặc phân tích.
- Digest của từng bản dẫn xuất.
- Kết quả xác minh integrity.

Giữ raw export ở chế độ chỉ đọc hoặc immutable. Mọi phân tích thực hiện trên bản sao. Nếu cần chuyển evidence cho bên khác, dùng kênh bảo mật và ghi nhận người nhận, thời gian, digest và mục đích.

## 22. Kiểm soát thay đổi cấu hình logging

Cấu hình log có thể ảnh hưởng trực tiếp tới khả năng phát hiện và điều tra. Thay đổi source list, filter, sampling, retention hoặc access policy cần được quản lý như thay đổi bảo mật.

Yêu cầu:

- Cấu hình nằm trong control plane/repository được bảo vệ.
- Review độc lập cho thay đổi giảm phạm vi log hoặc thời hạn lưu.
- Versioning và audit cấu hình.
- Kiểm thử filter không loại bỏ event bảo mật quan trọng.
- Không cho pipeline untrusted sửa collector hoặc storage policy.
- Có alert cho logging disabled hoặc retention shortened.
- Rollback có kiểm soát.
- Kiểm tra định kỳ coverage theo inventory nguồn.
- Theo dõi thay đổi schema và parser.

Sampling có thể phù hợp cho telemetry vận hành lớn, nhưng không nên loại bỏ tùy tiện sự kiện audit hoặc security. Nếu sampling được dùng, cần xác định rõ loại event nào được sample và bằng chứng nào phải giữ đầy đủ.

## 23. Ví dụ kiến trúc tập trung log cho pipeline

Luồng tham chiếu:

~~~mermaid
flowchart TD
    A["SCM, CI, runner, scanner"] --> D["Authenticated collectors"]
    B["Registry, signer, secret manager"] --> D
    C["Cloud audit, deploy, runtime"] --> D
    D --> E["Secure transport and buffer"]
    E --> F["Ingest validation and normalization"]
    F --> G["Central searchable store"]
    F --> H["Immutable evidence archive"]
    G --> I["Detection, dashboard and investigation"]
    H --> J["Retention lock and independent backup"]
    K["Storage/IAM/key audit"] --> H
    K --> I
~~~

Các nguyên tắc quan trọng:

- Collector xác thực nguồn và ghi lại producer identity.
- Transport mã hóa và có retry/monitoring.
- Normalizer kiểm tra schema nhưng giữ raw evidence.
- Search store phục vụ truy vấn; immutable archive bảo toàn bằng chứng.
- Storage, key và IAM audit được gửi tới miền độc lập.
- Analyst không có quyền sửa/xóa archive.
- Backup có thể phục hồi và được kiểm tra định kỳ.

Có thể dùng một nền tảng cho search và archive nếu nền tảng hỗ trợ các ranh giới quyền, retention và immutability cần thiết. Nếu không, tách hai lớp lưu trữ.

## 24. Kiểm thử khả năng chống sửa/xóa

Không nên chỉ dựa vào tài liệu sản phẩm hoặc nhãn immutable. Cần kiểm tra bằng principal có quyền tương ứng.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Runner gửi event hợp lệ | Collector nhận và gắn source identity |
| Runner cố xóa event đã ingest | Bị từ chối và có audit |
| CI role cố thay retention | Bị từ chối |
| Storage admin thông thường cố xóa object đang lock | Bị từ chối theo retention mode |
| Principal ngoài phạm vi đọc raw evidence | Bị từ chối |
| Collector mất kết nối | Buffer/retry và cảnh báo, không âm thầm drop |
| Event gửi lại | Deduplicate hoặc ghi rõ replay |
| Event timestamp lệch | Giữ source/ingest time và cảnh báo |
| Hash chain có event bị sửa | Integrity verification thất bại |
| Anchor độc lập không khớp | Cảnh báo tampering |
| Backup restore | Digest và nội dung khớp bản gốc |
| Key mã hóa bị disable | Cảnh báo và quy trình recovery được kích hoạt |
| Logging bị tắt | Control-plane alert được phát ra từ nguồn độc lập |
| Bulk export bất thường | Audit và alert theo policy |

Thực hiện trong môi trường thử nghiệm hoặc với bản ghi test, không xóa bằng chứng production để thử. Ghi lại principal, policy, expected result, actual result và audit event.

## 25. Chỉ số vận hành và coverage

Một số chỉ số giúp đánh giá chất lượng hệ thống:

- Tỷ lệ nguồn quan trọng có log được thu thập.
- Tỷ lệ event có actor, timestamp, run ID và resource ID.
- Ingest latency theo nguồn.
- Event drop, duplicate và parse failure.
- Queue lag và buffer utilization.
- Số nguồn không gửi heartbeat.
- Số lần delete/overwrite/retention change bị từ chối.
- Tỷ lệ archive có immutable retention.
- Tỷ lệ backup restore test đạt.
- Tỷ lệ key và storage policy được review.
- Thời gian tìm từ deployment về commit/artifact.
- Số lần phát hiện logging disabled hoặc audit gap.

Không chỉ đo tổng dung lượng log. Coverage và khả năng truy vết quan trọng hơn việc thu thập lượng lớn dữ liệu không có schema hoặc không có owner.

## 26. Những sai lầm thường gặp

- **Chỉ lưu log tại runner:** runner có thể bị xóa hoặc tái tạo trước khi điều tra.
- **Cho producer quyền xóa:** principal bị xâm nhập có thể xóa dấu vết của chính nó.
- **Gọi append-only là immutable:** storage admin vẫn có thể sửa/xóa.
- **Dùng hash đơn lẻ:** digest không ngăn xóa hoặc thay cả dữ liệu lẫn checksum.
- **Không có anchor độc lập:** attacker có thể tạo lại chain nếu kiểm soát toàn bộ nơi lưu.
- **Không đồng bộ thời gian:** timeline nhiều hệ thống không thể đối chiếu.
- **Không lưu denied event:** bỏ lỡ dấu hiệu attacker thử vượt quyền.
- **Giữ log vô thời hạn:** tăng chi phí và rủi ro lộ dữ liệu.
- **Không backup hoặc không restore test:** có bản sao nhưng không chứng minh phục hồi được.
- **Quản trị storage và key chung một người:** một principal có thể làm mất cả object lẫn khả năng giải mã.
- **Không theo dõi ingest gap:** logging bị tắt nhưng không ai biết.
- **Gửi raw log ra ticket/chat:** tạo thêm bản sao khó kiểm soát.
- **Không liên kết event với artifact digest:** khó chứng minh chính xác thứ đã được triển khai.

## 27. Tiêu chí hoàn thành một vòng tập trung và bảo vệ nhật ký

Hệ thống log pipeline có thể được xem là được bảo vệ khi:

1. Nguồn quan trọng từ SCM tới runtime đã được inventory.
2. Sự kiện thành công, thất bại, denied và thay đổi quyền được thu thập.
3. Event có schema, source identity, timestamp và correlation ID phù hợp.
4. Collector xác thực nguồn và transport được mã hóa.
5. Buffer, queue và retry không làm mất dữ liệu âm thầm.
6. Quyền tạo, đọc, quản trị và xóa được tách biệt.
7. Raw evidence được lưu riêng với normalized/presentation data.
8. Immutable retention/WORM được cấu hình và kiểm thử thực tế.
9. Hash/signature/anchor được dùng đúng vai trò và có nguồn độc lập.
10. Storage, IAM, key và retention change được audit.
11. Secret và dữ liệu nhạy cảm được redact và phân quyền.
12. Retention, legal hold, backup và key recovery được xác định.
13. Restore test chứng minh dữ liệu có thể phục hồi và xác minh.
14. Telemetry gap, delete attempt và logging disable được cảnh báo.
15. Chain of custody được duy trì cho evidence điều tra.
16. Log liên kết được source, build, artifact, signer, approval và deployment.
17. Negative tests chứng minh principal pipeline không thể sửa/xóa evidence ngoài thẩm quyền.

Nếu một nguồn chưa thể gửi log hoặc storage chưa hỗ trợ immutability, hãy ghi rõ khoảng trống, mức rủi ro, owner và biện pháp tạm thời. Không tuyên bố audit coverage đầy đủ khi còn nguồn quan trọng không có bằng chứng.

## 28. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ tập trung và bảo vệ nhật ký:

- **NIST SP 800-92, Guide to Computer Security Log Management:** kiến trúc, thu thập, phân tích và lưu trữ log.
- **NIST SP 800-53 Rev. 5:** kiểm soát audit, bảo vệ thông tin audit và retention.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh danh tính và quyền truy cập theo ngữ cảnh.
- **OWASP Logging Cheat Sheet:** nội dung log, xử lý dữ liệu nhạy cảm và bảo vệ log.
- **CIS Controls:** quản lý audit log, giám sát và bảo vệ dữ liệu.
- **Cloud provider audit logging and immutable storage documentation:** cấu hình audit control plane, object retention và lock.
- **OpenTelemetry Logs Data Model:** schema và ngữ cảnh cho log event.
- **RFC 5424, The Syslog Protocol:** cấu trúc và truyền syslog.

Tên tính năng retention lock, object lock, legal hold và quyền quản trị khác nhau giữa nhà cung cấp. Hãy xác minh chế độ bảo vệ thực tế, threat model, quyền có thể vượt qua và cách phục hồi. Mục tiêu là tập trung được sự kiện quan trọng, ngăn principal tạo log tự ý sửa/xóa bằng chứng và có thể chứng minh tính toàn vẹn khi audit hoặc điều tra.
