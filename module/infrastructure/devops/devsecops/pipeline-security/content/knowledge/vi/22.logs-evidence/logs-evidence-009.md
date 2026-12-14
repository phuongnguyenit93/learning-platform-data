# Giữ bằng chứng từ công việc thất bại, bị hủy hoặc vượt thời gian

Trong module **DEVSECOPS_PIPELINE_SECURITY**, log và bằng chứng của pipeline thường có giá trị cao nhất khi một job không hoàn tất như dự kiến. Một build thất bại có thể cho thấy dependency bị thay đổi, runner thiếu tài nguyên hoặc script bị can thiệp. Một job bị hủy có thể là phản ứng trước sự cố hoặc dấu hiệu ai đó muốn ngăn việc thu thập bằng chứng. Một job timeout có thể phản ánh deadlock, network egress bất thường, scanner bị treo hoặc hành vi cố tình làm cạn tài nguyên. Nếu runner bị hủy ngay sau đó, workspace và log cục bộ có thể biến mất trước khi đội vận hành kịp điều tra.

Vì vậy, pipeline cần thiết kế cơ chế bảo toàn bằng chứng ngay từ đầu. Bằng chứng phải được gửi ra khỏi runner trong lúc job còn hoạt động, gắn với đúng repository, commit, workflow run, attempt, job và runner identity; đồng thời phải giữ tính toàn vẹn, nguồn gốc và quyền truy cập phù hợp. Trạng thái thất bại, bị hủy hay timeout không được làm mất log, report scan, metadata artifact hoặc sự kiện audit có liên quan.

Bảo toàn bằng chứng không có nghĩa giữ mọi dữ liệu vô thời hạn. Log có thể chứa token, cookie, source snippet, dữ liệu cá nhân hoặc thông tin hạ tầng. Cần lọc secret, phân loại dữ liệu, giới hạn quyền đọc, đặt retention và lưu audit khi truy cập. Mục tiêu là giữ đủ bằng chứng để tái dựng điều đã xảy ra mà không biến kho log thành nơi rò rỉ thông tin nhạy cảm.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt bằng chứng vận hành, bằng chứng bảo mật và dữ liệu chẩn đoán.
- Xác định dữ liệu cần giữ khi job failure, cancellation hoặc timeout.
- Thiết kế log streaming và artifact upload độc lập với vòng đời runner.
- Gắn bằng chứng với run ID, attempt, job, commit, runner và artifact digest.
- Xử lý cancellation, timeout, runner crash và mất kết nối mà không phụ thuộc duy nhất vào cleanup step.
- Bảo vệ tính toàn vẹn, timestamp, nguồn gốc và chain of custody của evidence.
- Redact secret và dữ liệu nhạy cảm trước khi lưu hoặc chia sẻ.
- Đặt retention, access control, alert và quy trình incident cho bằng chứng pipeline.

## 1. Vì sao công việc thất bại cần giữ bằng chứng?

Job thành công thường tạo ra artifact và report theo luồng bình thường. Khi job thất bại hoặc bị dừng, các bước cuối có thể không chạy; runner có thể bị hủy; workspace có thể bị xóa; log chỉ còn một phần; hoặc hệ thống lưu trữ không nhận được report. Nếu chỉ lưu kết quả cuối cùng như failed/cancelled, đội vận hành sẽ thiếu thông tin để xác định nguyên nhân và phạm vi ảnh hưởng.

Các tình huống thường cần điều tra:

- Build thất bại sau khi dependency được tải hoặc script đã chạy.
- Scanner phát hiện finding nhưng job bị kill trước khi upload report.
- Job timeout khi truy cập registry, secret manager hoặc deployment API.
- Người dùng hủy job ngay sau một bước nhạy cảm.
- Runner mất kết nối hoặc bị terminate đột ngột.
- Workflow bị cancel khi có sự cố bảo mật đang diễn ra.
- Artifact được upload một phần trước khi pipeline thất bại.
- Job bị retry và attempt mới ghi đè log hoặc report của attempt trước.
- Runner bị nghi xâm nhập và cần giữ log, process metadata hoặc file inventory.

Evidence giúp trả lời:

- Job thực sự chạy những bước nào và bước cuối cùng hoàn tất là gì?
- Source commit, workflow revision và dependency nào được sử dụng?
- Runner nào thực thi, với identity và permission nào?
- Có credential nào được cấp hoặc sử dụng trong khoảng thời gian đó?
- Artifact hoặc dữ liệu nào đã được tạo, tải lên hay gửi ra ngoài?
- Ai yêu cầu cancel, hệ thống nào gửi signal và thời điểm nào?
- Timeout xảy ra ở runner, scanner, network hay dịch vụ phụ thuộc?
- Có job khác dùng chung runner, cache hoặc credential trong cùng thời gian không?

Không phải mọi failure đều là sự cố bảo mật. Tuy nhiên, nếu evidence không được giữ, tổ chức có thể không phân biệt được lỗi vận hành thông thường với hành vi can thiệp hoặc xâm nhập.

## 2. Phân biệt trạng thái job và trạng thái evidence

Trạng thái thực thi không cho biết evidence đã được lưu đầy đủ hay chưa. Cần theo dõi hai nhóm trạng thái riêng.

| Job state | Ý nghĩa | Evidence state cần ghi |
|---|---|---|
| Success | Job hoàn tất theo điều kiện của nền tảng | Complete, partial hoặc unavailable theo kết quả thu thập thực tế. |
| Failure | Một step/job thất bại | Logs/report đã lưu đến thời điểm lỗi; step và exit code gây lỗi. |
| Cancelled | Job bị hủy bởi người dùng, workflow hoặc control plane | Cancellation actor/reason/time và phần log trước khi dừng. |
| Timed out | Job vượt giới hạn thời gian | Timeout source, deadline, last heartbeat và dữ liệu đã flush. |
| Runner lost | Runner mất kết nối hoặc bị terminate | Log đã stream ra ngoài, control-plane event và runner heartbeat cuối. |
| Partial upload | Artifact/log chỉ được chuyển một phần | Object size, checksum, completion marker và trạng thái incomplete. |
| Retry/attempt | Job chạy lại sau failure | Evidence tách theo từng attempt; không ghi đè attempt trước. |

Một job có thể failed nhưng evidence complete. Ngược lại, job success nhưng log upload thất bại thì evidence vẫn incomplete. Không gộp hai trạng thái thành một field success/fail duy nhất.

### Không dùng cleanup thành điều kiện duy nhất để lưu log

Step cleanup hoặc post-job hook có thể không chạy khi runner crash, bị kill, host mất điện hoặc control plane terminate máy ảo. Các bước đó hữu ích để hoàn tất upload khi có cơ hội, nhưng bằng chứng quan trọng phải được stream hoặc checkpoint trong suốt quá trình chạy.

## 3. Xác định bộ bằng chứng tối thiểu

Mỗi job nên có một evidence bundle tối thiểu để điều tra. Thành phần cụ thể phụ thuộc loại job, nhưng cần giữ được ngữ cảnh và diễn biến.

| Nhóm bằng chứng | Nội dung | Mục đích |
|---|---|---|
| Execution identity | Repository/project ID, workflow, run ID, attempt, job ID, trigger và actor | Xác định ai/yếu tố nào khởi tạo và job nào thực thi. |
| Source context | Commit SHA, ref, workflow revision, submodule và build definition | Liên kết hoạt động với mã nguồn chính xác. |
| Runner context | Runner ID, ephemeral VM/pod ID, image digest, OS, architecture và agent version | Xác định môi trường thực thi. |
| Timeline | Start/end, step transition, heartbeat, cancellation/timeout event | Tái dựng thứ tự sự kiện. |
| Process/command metadata | Step name, command identifier, exit code, signal và tool version | Xác định hành động đã chạy và điểm thất bại. |
| Security results | SAST/SCA/secret/IaC/DAST/image scan report và policy decision | Giữ finding và lý do gate. |
| Artifact metadata | Name, media type, digest, upload state và registry reference | Xác định output nào đã được tạo hoặc phát hành. |
| Network/service events | Registry, package proxy, secret manager, cloud API và deployment API request metadata | Điều tra truy cập và hành động bên ngoài. |
| Identity/permission | Workload identity, role, audience, scope và token issuance/revocation event | Xác định quyền đã được cấp. |
| Evidence integrity | Checksum, signature, collector identity và storage receipt | Chứng minh bằng chứng không bị thay đổi sau thu thập. |

Không cần ghi raw secret, private key hoặc toàn bộ payload nhạy cảm. Với dữ liệu cần thiết cho điều tra, lưu reference tới hệ thống có kiểm soát hoặc bản đã redaction.

## 4. Thiết kế log streaming thay vì chờ cuối job

Runner ephemeral có thể bị hủy ngay sau job. Vì vậy, log quan trọng cần được chuyển tới hệ thống tập trung trong lúc job đang chạy.

Kiến trúc tham khảo:

1. CI control plane tạo run/job identity và gửi context tới runner.
2. Runner/agent ghi log có timestamp và run/job/attempt ID.
3. Log collector nhận dữ liệu theo stream hoặc batch ngắn.
4. Collector gửi log tới kho tập trung độc lập với runner.
5. Storage xác nhận receipt và ghi object ID/checksum.
6. Job heartbeat hoặc checkpoint xác nhận evidence pipeline vẫn hoạt động.
7. Khi job kết thúc, collector đóng stream và ghi trạng thái complete/partial.
8. Khi runner mất kết nối, control plane vẫn giữ event và log đã nhận.

Không nên chỉ upload một file log lớn ở cuối job. Nếu job bị kill trước khi file được đóng hoặc upload, toàn bộ log có thể mất. Dùng streaming, flush định kỳ hoặc checkpoint để giảm cửa sổ mất dữ liệu.

### Bảo vệ log collector

Collector là thành phần có quyền nhận dữ liệu từ nhiều runner. Nó cần xác thực runner identity, kiểm tra kích thước và format, áp dụng rate limit, tách tenant/project và ghi audit. Không chấp nhận một runner gửi log dưới run ID tùy ý mà không xác minh với CI control plane.

Nếu collector không khả dụng, runner có thể giữ buffer giới hạn và retry theo backoff. Buffer phải được mã hóa, giới hạn kích thước và xóa an toàn sau khi đã nhận receipt hoặc hết hạn. Với job nhạy cảm, nếu không thể ghi bằng chứng bắt buộc thì dừng hoặc không cấp thêm quyền đặc quyền theo policy.

## 5. Gắn log với run, attempt và job cụ thể

Tên workflow hoặc tên branch không đủ để xác định một lần thực thi. Mỗi log stream và evidence object cần gắn với định danh bất biến của invocation.

Metadata nên có:

- CI provider/instance ID.
- Organization/project/repository ID.
- Workflow ID và workflow revision.
- Run ID và attempt number.
- Job ID và step ID/name.
- Trigger event ID, actor và event type.
- Commit SHA/ref.
- Runner ID, runner group và ephemeral instance ID.
- Environment/deployment target nếu có.
- Timestamp và timezone.

Retry phải tạo evidence namespace riêng. Không ghi đè report của attempt 1 bằng attempt 2, kể cả khi cùng workflow run. Khi cần tổng hợp, tạo một run summary tham chiếu các attempt thay vì xóa lịch sử.

### Không tin metadata do script tự khai báo

Một script có thể in ra bất kỳ run ID, commit SHA hoặc runner label nào. Dữ liệu này hữu ích cho log nhưng không phải bằng chứng identity độc lập. Collector hoặc evidence service cần lấy identity từ CI control plane, runner agent đã xác thực hoặc workload identity claims được xác minh.

## 6. Timestamp và đồng bộ thời gian

Timeline chính xác rất quan trọng khi ghép log từ runner, registry, identity provider, scanner và deployment control plane.

Ghi nhận:

- Timestamp UTC theo chuẩn nhất quán.
- Source clock và độ lệch đồng hồ nếu có thể đo.
- Event time và collector receive time riêng biệt.
- Sequence number hoặc offset của stream.
- Run/job/attempt ID.
- Monotonic elapsed time cho thời lượng trong cùng process khi có thể.

Không giả định timestamp từ runner hoàn toàn chính xác. Runner có thể lệch đồng hồ hoặc bị can thiệp. Khi điều tra, so sánh với timestamp do control plane, cloud audit hoặc storage service ghi nhận. Giữ cả event time và receive time để nhận diện log đến trễ hoặc out-of-order.

## 7. Bảo toàn log khi job thất bại

Khi một step trả lỗi, pipeline cần ghi rõ step, exit code, signal, thời điểm và output đã được tạo. Các step thu thập evidence nên chạy theo cơ chế always/finally của CI platform, nhưng cần có fallback streaming.

Checklist cho failure:

- Ghi step thất bại và command/tool version.
- Ghi exit code hoặc termination signal.
- Ghi log đến thời điểm cuối và xác nhận flush.
- Giữ test report, scanner report và partial artifact nếu có giá trị điều tra.
- Ghi digest và kích thước của partial artifact; đánh dấu incomplete.
- Ghi network/service error và retry history.
- Giữ runner heartbeat và control-plane event.
- Ghi evidence upload receipt hoặc lỗi upload.
- Không tự động retry bằng cách ghi đè evidence cũ.

### Phân biệt failure của công việc và failure của evidence

Ví dụ, scanner phát hiện critical finding và trả exit code 1. Đây có thể là failure mong muốn của security gate; report vẫn cần được lưu đầy đủ. Ngược lại, scanner không chạy vì binary thiếu hoặc database lỗi thì report phải thể hiện unavailable, không phải zero finding.

Evidence pipeline cần phân loại nguyên nhân và trạng thái độc lập với kết quả bảo mật.

## 8. Bảo toàn log khi job bị hủy

Cancellation có thể do người dùng, workflow concurrency policy, timeout handler, administrator hoặc incident responder. Việc hủy không nên xóa bằng chứng đã thu thập.

Cần ghi:

- Ai hoặc thành phần nào yêu cầu cancel.
- Event ID, run/job/attempt và thời điểm.
- Lý do hoặc cancellation context nếu nền tảng cung cấp.
- Step đang chạy và tiến trình liên quan.
- Signal gửi tới runner/process nếu có.
- Thời điểm runner nhận signal và thời điểm dừng.
- Log/artifact đã flush trước khi dừng.
- Cleanup/termination result và receipt của evidence collector.

Không giả định mọi platform cung cấp actor hoặc reason đầy đủ. Nếu không có, ghi unknown và bổ sung control-plane event thay vì tự suy đoán.

### Cancellation không được xóa dấu vết

Một người có thể hủy job để ngăn bước scan hoặc ngăn upload report. Audit cần giữ event hủy và trạng thái các gate trước đó. Nếu job có quyền đặc quyền, cancellation bất thường cần tạo alert và yêu cầu kiểm tra trước khi chạy lại.

Với workflow concurrency, khi run mới tự động hủy run cũ, lưu quan hệ giữa run mới và run bị hủy. Không coi cancellation do concurrency là tương đương user cancellation nếu hệ thống có thể phân biệt.

## 9. Bảo toàn log khi timeout

Timeout có thể xảy ra ở nhiều lớp:

- Job-level timeout của CI platform.
- Step timeout của scanner/test.
- Network timeout hoặc API deadline.
- Container/VM runtime timeout.
- Idle timeout do không có heartbeat.
- Lease/session timeout của cloud identity.
- Timeout từ registry, package proxy hoặc secret manager.

Evidence cần ghi rõ lớp timeout, configured deadline, elapsed time, last successful operation và last heartbeat. Nếu chỉ lưu trạng thái timed out, khó xác định timeout do ứng dụng chậm, network bị chặn hay tiến trình bị treo.

### Timeout handler

Khi gần deadline, runner có thể gửi checkpoint cuối, flush log và lưu process/step summary. Tuy nhiên, không nên kéo dài timeout một cách vô hạn chỉ để upload evidence. Đặt thời gian dành cho shutdown/flush riêng và giới hạn buffer. Nếu hard timeout terminate runner trước khi handler chạy, log streaming và control-plane telemetry là nguồn dự phòng.

## 10. Runner crash hoặc mất kết nối

Runner có thể bị terminate bởi autoscaler, host failure, network partition, kernel panic hoặc hành động quản trị. Trong trường hợp này, không thể dựa vào shell trap hay post-job hook.

Thiết kế phòng ngừa:

- Stream log tới collector độc lập.
- Gửi heartbeat định kỳ từ runner agent.
- Lưu control-plane event và runner lifecycle ngoài VM.
- Dùng ephemeral runner với identity riêng và lifecycle event.
- Ghi runner image digest, instance ID và zone/host metadata.
- Giữ audit của cloud control plane, orchestration và autoscaler.
- Upload checkpoint nhỏ theo chu kỳ cho report quan trọng.
- Có timeout cho heartbeat và phân biệt lost runner với job timeout.

Nếu runner nghi bị xâm nhập, không tái sử dụng instance để tiếp tục job khác. Quarantine instance theo quy trình incident, giữ snapshot/log có kiểm soát nếu cần và thu hồi identity. Không cố truy cập hoặc chạy lệnh điều tra tùy tiện trên production runner nếu có thể làm thay đổi evidence; dùng quy trình forensic được phê duyệt.

## 11. Lưu partial artifact mà không biến nó thành release

Một job có thể tạo artifact rồi thất bại ở test, signing hoặc upload. Artifact này có thể hữu ích cho điều tra nhưng không được xem là release candidate hợp lệ.

Biện pháp:

- Tách staging/quarantine namespace khỏi release repository.
- Đánh dấu trạng thái artifact là partial, unverified hoặc failed-run.
- Ghi producer run ID, attempt, digest và thời điểm.
- Không gắn tag release hoặc version chính thức.
- Không cấp quyền deploy/publish cho consumer thông thường.
- Giới hạn quyền đọc và retention.
- Tính digest sau khi nhận và xác minh transfer integrity.
- Chỉ cho phép promotion sau khi pipeline mới tạo artifact hợp lệ và gate đạt.

Không xóa partial artifact ngay nếu nó có giá trị điều tra. Nhưng cũng không để nó tồn tại trong namespace mà deployment job có thể tự động chọn theo tag latest.

## 12. Bảo vệ tính toàn vẹn của evidence

Log và report có thể bị sửa bởi runner hoặc user có quyền trên workspace. Để tăng độ tin cậy, tính checksum, ký manifest evidence hoặc dùng storage có immutability/retention lock khi phù hợp.

Một evidence manifest có thể chứa:

- Evidence bundle ID.
- Producer run/job/attempt và runner identity.
- Danh sách file, media type, size và digest.
- Event timeline và sequence range.
- Collector identity và receive timestamp.
- Signature/attestation reference.
- Storage object version và receipt.
- Trạng thái complete/partial và lý do.

Digest chứng minh bytes hiện tại khớp giá trị đã ghi; nó không chứng minh log ban đầu trung thực nếu runner bị xâm nhập trước khi gửi. Vì vậy, kết hợp runner log với control-plane events, cloud audit, registry logs và identity provider events. Nhiều nguồn độc lập giúp kiểm tra chéo.

### Chống sửa/xóa

- Gửi log tới hệ thống ngoài runner.
- Dùng storage có versioning hoặc retention lock cho evidence quan trọng.
- Tách quyền ghi evidence khỏi quyền xóa.
- Giới hạn administrator và ghi audit mọi lần đọc/export/delete.
- Ký manifest bằng identity collector hoặc evidence service.
- Lưu receipt và object version ngoài workspace.
- Không cho pipeline job có quyền quản trị kho evidence.

## 13. Chain of custody và quy trình điều tra

Khi evidence có thể dùng cho incident response hoặc kiểm toán, cần ghi lại ai đã thu thập, lưu, đọc, export hoặc chuyển giao dữ liệu.

Chain of custody nên ghi:

- Evidence ID và nguồn phát sinh.
- Thời điểm thu thập và collector identity.
- Digest/checksum tại thời điểm nhận.
- Vị trí lưu và object version.
- Mọi thao tác truy cập/export/copy.
- Người nhận và mục đích chuyển giao.
- Thay đổi định dạng hoặc redaction đã thực hiện.
- Người phê duyệt và ticket/incident reference.

Giữ bản gốc có quyền hạn chế và tạo bản redacted riêng cho phân tích/chia sẻ. Không chỉnh sửa bản gốc để loại secret; thay vào đó tạo bản đã xử lý, ghi digest và quan hệ với evidence gốc.

## 14. Redaction secret và dữ liệu nhạy cảm

Log pipeline có thể vô tình ghi:

- Access token, API key, password và private key.
- Authorization header, cookie và session ID.
- Signed URL hoặc query parameter chứa credential.
- Secret environment variable hoặc nội dung file cấu hình.
- Source code proprietary, customer data hoặc dữ liệu cá nhân.
- Internal hostname, IP, account ID và thông tin kiến trúc.

Kiểm soát:

- Dùng secret masking của CI platform nhưng không coi đó là biện pháp duy nhất.
- Tránh bật shell tracing/debug quanh thao tác dùng secret.
- Không truyền secret trong command-line argument nếu process list có thể đọc được.
- Không echo toàn bộ environment hoặc request header.
- Redact ở collector hoặc trước khi ghi vào kho chia sẻ.
- Giữ raw evidence chỉ trong kho điều tra hạn chế khi thực sự cần.
- Phát hiện secret pattern và tạo alert; không hiển thị giá trị trong alert.
- Nếu credential đã xuất hiện trong log, coi là có khả năng bị lộ và thực hiện revoke/rotate.

### Redaction không được phá hủy khả năng điều tra

Giữ tên secret reference, loại credential, identity, scope và thời điểm sử dụng khi cần. Thay giá trị bí mật bằng placeholder ổn định hoặc reference đã được phê duyệt để liên kết các sự kiện mà không lộ secret. Ghi rõ redaction rule/version và thời điểm áp dụng.

## 15. Phân loại và kiểm soát quyền đọc evidence

Không phải mọi log cần cùng quyền truy cập. Log build công khai có thể ít nhạy cảm hơn log deployment chứa account metadata hoặc report DAST có request/response.

Phân loại tham khảo:

| Mức dữ liệu | Ví dụ | Quyền truy cập |
|---|---|---|
| Internal operational | Job timing, exit code, tool version đã lọc | Team dự án và vận hành theo nhu cầu. |
| Security-sensitive | Scanner findings, provenance, runner identity, deployment event | Security/DevSecOps và owner được cấp quyền. |
| Confidential | Source snippet, internal topology, request/response, host metadata | Nhóm điều tra được phê duyệt; audit truy cập. |
| Restricted secret-bearing | Raw log có khả năng chứa credential hoặc dữ liệu cá nhân | Kho riêng, rất ít người được phép, mã hóa và retention chặt. |

Áp dụng least privilege, SSO/MFA, service identity, encryption at rest/in transit và audit truy cập. Không cấp quyền đọc toàn bộ log production cho mọi developer chỉ vì họ có quyền xem trạng thái pipeline.

## 16. Retention và legal/incident hold

Retention cần cân bằng khả năng điều tra, yêu cầu tuân thủ, chi phí và nguy cơ lưu dữ liệu nhạy cảm quá lâu.

Chính sách nên xác định:

- Retention riêng cho console log, audit event, scan report, artifact và raw forensic evidence.
- Thời hạn theo mức độ nhạy cảm và loại pipeline.
- Cách áp dụng legal hold hoặc incident hold.
- Ai có quyền kéo dài retention và lý do.
- Cách xóa an toàn khi hết hạn.
- Cách xử lý backup, replica và export.
- Cách chứng minh object đã hết hạn hoặc bị xóa theo policy.

Không tự đặt một thời hạn chung cho mọi tổ chức. Xác định thời hạn theo yêu cầu pháp lý, hợp đồng, incident response và vòng đời artifact. Khi có incident, áp dụng hold theo quy trình được phê duyệt để tránh lifecycle job xóa bằng chứng liên quan.

### Giữ evidence liên kết với artifact

Evidence về build/deploy cần được giữ ít nhất đủ lâu để hỗ trợ vòng đời artifact và yêu cầu truy nguyên tương ứng. Nếu artifact còn được triển khai, cần có khả năng truy vấn provenance, scan report, deployment record và audit liên quan theo digest.

## 17. Artifact upload và completion marker

Upload log/report nên có trạng thái rõ ràng để consumer không nhầm partial object với evidence hoàn chỉnh.

Một quy trình:

1. Tạo evidence bundle trong staging location riêng cho run/attempt.
2. Ghi manifest danh sách file, size và digest.
3. Upload từng object với checksum và metadata.
4. Xác minh object ở storage đích.
5. Ghi completion marker chỉ sau khi tất cả object bắt buộc đã được xác nhận.
6. Ghi receipt, object version và collector timestamp.
7. Nếu job thất bại hoặc bị hủy, đóng bundle với trạng thái partial/incomplete và lý do.
8. Consumer chỉ dùng bundle complete cho gate; investigator có thể truy cập partial theo quyền riêng.

Không dùng sự hiện diện của một file report làm bằng chứng upload hoàn tất. Completion marker cũng không tự chứng minh nội dung đúng; consumer vẫn xác minh manifest, digest, producer và schema.

## 18. Retry, duplicate và log out-of-order

Khi collector hoặc storage tạm thời lỗi, runner có thể retry. Retry có thể tạo duplicate event hoặc log batch. Nếu không có sequence/idempotency, timeline sẽ bị trùng hoặc khó xác định thứ tự.

Thiết kế:

- Mỗi event có event ID hoặc sequence number.
- Mỗi batch có stream ID, offset và checksum.
- Consumer deduplicate theo event/batch ID.
- Lưu event time và receive time.
- Không ghi đè batch cũ khi retry.
- Ghi retry count, error và backoff.
- Phân biệt duplicate do retry với event mới có nội dung tương tự.
- Kiểm tra gap trong sequence để phát hiện thiếu log.

Nếu log đến trễ sau khi job đã kết thúc, gắn vào cùng evidence bundle và cập nhật completeness state theo audit. Không sửa timestamp gốc; lưu receive time riêng.

## 19. Audit identity và quyền trong lúc job thất bại

Khi điều tra failure, cần biết credential nào đã được cấp và quyền nào được sử dụng. Log shell không đủ để chứng minh cloud API đã được gọi hay permission nào thực sự có hiệu lực.

Liên kết:

- CI workload identity token issuance/claims (không lưu token).
- Role assumption/session ID và policy version.
- Cloud audit events và API request ID.
- Registry pull/push/delete events.
- Secret manager access audit.
- Deployment/control-plane actions.
- Runner lifecycle, network egress và process metadata nếu có.

Ghi identity, audience, subject, role, scope và thời hạn credential. Không lưu raw token hoặc private key. Nếu job bị hủy sau khi cấp token, xác minh token đã bị thu hồi hoặc hết hạn và kiểm tra các API event trong khoảng thời gian còn hiệu lực.

## 20. Alert và phát hiện dấu hiệu bất thường

Không phải mọi failure đều cần cảnh báo security. Tuy nhiên, một số mẫu có thể cho thấy hành vi đáng ngờ:

- Job privileged bị cancel ngay trước khi ghi audit hoặc upload evidence.
- Runner mất heartbeat trong lúc có credential production còn hiệu lực.
- Nhiều timeout lặp lại ở scanner hoặc secret manager.
- Log stream bị gián đoạn nhưng job tiếp tục thực hiện thao tác nhạy cảm.
- Artifact upload hoàn tất sau khi job status chuyển failed/cancelled.
- Một attempt mới ghi đè hoặc xóa evidence của attempt trước.
- Runner gửi log dưới run ID không tồn tại hoặc repository không khớp.
- Evidence manifest digest không khớp object lưu trữ.
- Có truy cập/xóa log ngoài giờ hoặc từ identity không thường dùng.
- Job có quyền cao cố truy cập kho evidence hoặc thay retention policy.

Alert cần có run/job/attempt, runner, stage, target, event time, evidence reference và mức độ. Không đưa secret hoặc raw payload vào alert. Hướng dẫn người nhận tới kho evidence có quyền truy cập phù hợp.

## 21. Xử lý khi evidence collector hoặc storage unavailable

Nếu hệ thống thu thập bằng chứng không khả dụng, pipeline cần phân loại mức độ quan trọng của evidence.

Quy trình:

1. Ghi lỗi collector/storage vào control-plane log nếu có.
2. Buffer log cục bộ trong giới hạn mã hóa và quota.
3. Retry với backoff; không tạo vô hạn file hoặc giữ dữ liệu không giới hạn.
4. Không tiếp tục bước đặc quyền nếu evidence bắt buộc chưa có theo policy.
5. Với job không đặc quyền, có thể kết thúc với evidence state incomplete nếu policy cho phép.
6. Khi storage phục hồi, upload buffer và xác minh receipt/checksum.
7. Cập nhật evidence bundle completeness, giữ nguyên event time và thêm receive time.
8. Alert nếu buffer bị đầy, hết hạn hoặc không thể khôi phục.

Không coi collector unavailable là lý do để bỏ audit. Nếu không thể ghi bằng chứng tối thiểu cho một thao tác production nhạy cảm, dừng hoặc yêu cầu quy trình break-glass đã được phê duyệt.

## 22. Ví dụ GitHub Actions: giữ log và report khi failure/cancel

Ví dụ dưới đây minh họa việc lưu report và metadata ở bước luôn được xem xét sau các bước chính. Cú pháp/khả năng chạy sau cancellation phụ thuộc CI platform và loại runner; cần kiểm thử trên phiên bản đang dùng. Cơ chế này là lớp bổ sung, không thay thế log streaming.

    name: build-with-evidence

    on:
      push:
        branches: [main]

    permissions: {}

    jobs:
      build:
        runs-on: ubuntu-latest
        timeout-minutes: 30
        permissions:
          contents: read
        steps:
          - name: Checkout source
            uses: actions/checkout@FULL_COMMIT_SHA
            with:
              persist-credentials: false

          - name: Run build and tests
            id: build
            run: |
              mkdir -p evidence
              ./trusted-tools/build-and-test 2>&1 | tee evidence/build.log

          - name: Capture failure context
            if: failure() || cancelled()
            run: |
              printf 'run_id=%s\n' "$GITHUB_RUN_ID" > evidence/failure-context.txt
              printf 'run_attempt=%s\n' "$GITHUB_RUN_ATTEMPT" >> evidence/failure-context.txt
              printf 'sha=%s\n' "$GITHUB_SHA" >> evidence/failure-context.txt
              printf 'ref=%s\n' "$GITHUB_REF" >> evidence/failure-context.txt

          - name: Upload evidence
            if: always()
            uses: actions/upload-artifact@FULL_COMMIT_SHA
            with:
              name: evidence-run-attempt
              path: evidence/
              if-no-files-found: warn
              retention-days: 14

Các action trong ví dụ là placeholder và phải được pin theo commit SHA đã review. Script build cần ghi log theo cách an toàn; tee chỉ minh họa ghi đồng thời console và file, còn log streaming của runner/collector vẫn cần hoạt động. Khi dùng pipeline shell có pipe, kiểm tra exit status theo shell phù hợp để lỗi của lệnh build không bị che bởi exit code của tee. Bước upload luôn chạy có thể không thực thi nếu runner bị terminate cứng hoặc nền tảng không còn cấp thời gian; do đó phải có collector ngoài runner.

Không upload toàn bộ workspace nếu trong đó có secret, credential file hoặc dữ liệu không liên quan. Chỉ chọn thư mục evidence đã lọc. Report cần gắn run ID, attempt, commit và digest; consumer vẫn phải xác minh nội dung trước khi sử dụng.

## 23. Ví dụ ghi evidence theo checkpoint

Một tiến trình dài có thể ghi checkpoint nhỏ sau các giai đoạn quan trọng:

    #!/usr/bin/env bash
    set -euo pipefail

    EVIDENCE_DIR="evidence"
    mkdir -p "$EVIDENCE_DIR"

    write_checkpoint() {
      local stage="$1"
      local state="$2"
      local now
      now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
      printf '%s stage=%s state=%s\n' "$now" "$stage" "$state" \
        >> "$EVIDENCE_DIR/checkpoints.log"
      ./trusted-tools/flush-evidence \
        --run-id "$CI_RUN_ID" \
        --attempt "$CI_RUN_ATTEMPT" \
        --file "$EVIDENCE_DIR/checkpoints.log"
    }

    write_checkpoint "dependency-resolution" "started"
    ./trusted-tools/resolve-dependencies
    write_checkpoint "dependency-resolution" "completed"

    write_checkpoint "build" "started"
    ./trusted-tools/build
    write_checkpoint "build" "completed"

    write_checkpoint "artifact-validation" "started"
    ./trusted-tools/validate-artifact
    write_checkpoint "artifact-validation" "completed"

Đây là ví dụ minh họa; CI_RUN_ID, CI_RUN_ATTEMPT và công cụ flush phải được cung cấp từ môi trường tin cậy. Không cho script PR tùy ý quyết định destination hoặc credential của evidence collector. Checkpoint không chứa secret và cần được gửi tới storage ngoài runner. Nếu flush thất bại, ghi rõ evidence gap và áp dụng policy của job.

## 24. Kiểm soát log của scanner và test tool

Scanner có thể ghi request/response, source path, package metadata và secret pattern. Test framework có thể in environment hoặc fixture. Cần cấu hình output theo mục đích điều tra.

Thực hành:

- Giữ raw tool output trong kho hạn chế nếu cần; tạo report redacted cho consumer thông thường.
- Ghi scanner/tool version, rule/database version và input digest.
- Giữ trạng thái complete/incomplete và coverage.
- Không chỉ lưu summary PASS/FAIL nếu cần điều tra finding.
- Lưu reference tới report gốc, checksum và storage receipt.
- Giới hạn retention của raw response có dữ liệu nhạy cảm.
- Bảo vệ parser và renderer report; không mở HTML report không tin cậy trong browser có session nhạy cảm.
- Không để scanner tự xóa hoặc sửa log của lần chạy trước.

Nếu scanner bị timeout, lưu finding đã phát hiện tới thời điểm cuối và ghi rõ scan chưa hoàn tất. Không chuyển report partial thành kết quả sạch.

## 25. Bảo toàn evidence khi deployment thất bại

Job deploy có thể đã thực hiện một phần thao tác trước khi lỗi. Evidence cần đủ để biết tài nguyên nào đã thay đổi và trạng thái cuối cùng ra sao.

Thu thập:

- Deployment request/change ID và approval reference.
- Artifact digest, provenance và release record.
- Rendered manifest/IaC plan hash đã được duyệt.
- Target account/cluster/namespace/region.
- Deployment identity, role/session ID và permission scope.
- API request ID, operation, resource ID và response status.
- Step/phase hoàn tất và phase bị lỗi.
- Rollout revision, replica state và health check.
- Rollback/compensation action nếu có.
- Runtime/infra state sau khi job kết thúc.

Không ghi secret value hoặc token. Nếu deployment bị timeout, không giả định thao tác đã thất bại hoàn toàn; API có thể đã áp dụng thay đổi nhưng response bị mất. Query target state bằng identity read-only và đối chiếu với audit event trước khi retry.

### Tránh retry làm lặp hành động

Một deployment API có thể xử lý request nhưng client timeout trước khi nhận response. Retry mù có thể tạo resource trùng hoặc chạy lại thao tác không idempotent. Dùng request ID/idempotency key, kiểm tra target state và ghi kết quả xác minh trước khi gửi lại.

## 26. Incident hold và bảo toàn runner bị nghi xâm nhập

Nếu có dấu hiệu runner compromise, giữ evidence theo quy trình incident response. Không để cleanup tự động xóa workspace, log buffer hoặc instance metadata trước khi nhóm điều tra quyết định.

Các bước:

1. Đánh dấu runner/instance và run liên quan là suspected compromise.
2. Chặn runner nhận job mới và thu hồi workload identity/credential theo quy trình.
3. Giữ log stream, heartbeat, control-plane event và cloud audit.
4. Quarantine instance hoặc snapshot theo quy trình forensic được phê duyệt.
5. Ghi digest và metadata của evidence khi thu thập.
6. Bảo vệ evidence gốc, tạo bản phân tích/redacted riêng.
7. Xác định job khác dùng chung host, cache, workspace hoặc credential.
8. Kiểm tra artifact, package và report được tạo trong khoảng thời gian rủi ro.
9. Giữ incident hold theo retention policy.
10. Chỉ tái sử dụng runner pool sau khi được làm sạch/thay thế và xác minh.

Không đăng nhập tương tác hoặc chạy công cụ làm thay đổi filesystem trên instance nghi bị xâm nhập nếu chưa có quy trình thu thập forensic. Thao tác điều tra phải được ghi nhận và phê duyệt bởi incident owner.

## 27. Checklist giữ bằng chứng từ job thất bại, bị hủy hoặc timeout

- [ ] Log được stream/checkpoint tới collector ngoài runner trong lúc job chạy.
- [ ] Evidence gắn repository/project, workflow revision, run ID, attempt, job ID, commit và runner identity.
- [ ] Job state và evidence state được lưu riêng; failure/cancel/timeout không làm mất dữ liệu đã thu thập.
- [ ] Cancellation event có actor/reason/time nếu nền tảng cung cấp; thiếu dữ liệu được ghi rõ là unknown.
- [ ] Timeout ghi rõ lớp timeout, deadline, elapsed time và heartbeat cuối.
- [ ] Runner crash/lost có control-plane event và log stream độc lập làm nguồn dự phòng.
- [ ] Partial artifact được đánh dấu incomplete/quarantined, không trở thành release candidate.
- [ ] Retry/attempt có namespace riêng; không ghi đè evidence của attempt trước.
- [ ] Upload có manifest, checksum, receipt và completion marker; partial upload được phân biệt.
- [ ] Log/report được redaction; raw evidence nhạy cảm có kho, quyền và retention riêng.
- [ ] Evidence integrity được bảo vệ bằng digest/signature hoặc storage immutability phù hợp.
- [ ] Chain of custody ghi collector, access/export, transfer và redaction.
- [ ] Runner, collector và storage có least privilege; job không có quyền xóa audit của chính nó.
- [ ] Cloud/registry/secret/deployment audit được liên kết với run/job/identity.
- [ ] Scanner report ghi tool/rule/database version, input digest và coverage.
- [ ] Deployment failure ghi resource action, request ID và target state sau lỗi.
- [ ] Collector unavailable có buffer/retry/alert và policy cho thao tác đặc quyền.
- [ ] Incident hold ngăn lifecycle xóa bằng chứng liên quan.
- [ ] Có alert cho cancellation bất thường, log gap, digest mismatch và evidence deletion.
- [ ] Có negative test cho runner kill, timeout, cancellation, upload partial và duplicate retry.

Nếu một mục chưa đạt, ghi rõ job/stage, loại evidence thiếu, nguồn thay thế, owner và thời hạn khắc phục. Ưu tiên các job có quyền đọc secret, publish artifact, ký hoặc thay đổi production; những job này cần evidence độc lập ngay cả khi runner biến mất.

## Kết luận

Failure, cancellation và timeout là những thời điểm pipeline dễ mất bằng chứng nhất. Hãy stream log và checkpoint ra khỏi runner, gắn mọi dữ liệu với run/attempt/job/commit/runner identity, lưu riêng trạng thái thực thi và trạng thái evidence, đồng thời đánh dấu partial output rõ ràng. Bảo vệ digest, signature, timestamp, chain of custody và audit; redaction secret trước khi chia sẻ; áp dụng retention và incident hold theo policy. Cleanup hook chỉ là lớp bổ sung vì runner có thể bị terminate trước khi chạy. Khi bằng chứng được thu thập liên tục từ runner, control plane và các dịch vụ liên quan, đội DevSecOps có thể tái dựng sự cố, xác định hành động đã thực hiện và kiểm tra liệu artifact hoặc môi trường có bị ảnh hưởng hay không.
