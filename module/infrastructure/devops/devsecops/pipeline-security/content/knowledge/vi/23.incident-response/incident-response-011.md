# Rút kinh nghiệm và cập nhật mô hình đe dọa sau sự cố

Sự cố bảo mật trong pipeline CI/CD thường bộc lộ những giả định sai về nguồn mã, workflow, runner, dependency, secret, artifact hoặc quyền triển khai. Một credential bị lộ có thể cho thấy ranh giới giữa job chưa tin cậy và job phát hành chưa đủ chặt. Một artifact bị thay thế có thể cho thấy quy trình xác minh digest chỉ diễn ra ở build mà không được kiểm tra lại khi deploy. Một runner bị xâm nhập có thể làm lộ khoảng trống trong cô lập workspace, cache hoặc workload identity.

Khi sự cố được khống chế, công việc chưa kết thúc. Tổ chức cần dựng lại diễn biến dựa trên bằng chứng, xác định các điều kiện cho phép sự cố xảy ra và đánh giá những giả định trong mô hình đe dọa đã không còn đúng. Kết quả cần chuyển thành thay đổi cụ thể: cập nhật tài sản, tác nhân, ranh giới tin cậy, luồng dữ liệu, đường tấn công, kiểm soát, security gate, telemetry và kế hoạch kiểm thử.

Một buổi post-incident review hữu ích không dừng ở việc ghi “nguyên nhân gốc” hoặc liệt kê các việc cần làm. Nó phải giải thích được sự cố đã tác động đến phần nào của chuỗi cung ứng phần mềm, những kiểm soát nào đã hoạt động hoặc thất bại, phạm vi ảnh hưởng còn chưa rõ ở đâu và thay đổi nào sẽ ngăn kịch bản tương tự tái diễn. Mô hình đe dọa sau cập nhật cần phản ánh hệ thống thực tế và có thể được dùng trong thiết kế, review thay đổi, kiểm thử và ứng phó sự cố tiếp theo.

Bài học này hướng dẫn rút kinh nghiệm và cập nhật mô hình đe dọa sau sự cố trong pipeline CI/CD. Nội dung bao gồm bảo toàn bằng chứng, dựng timeline, phân tích nguyên nhân và yếu tố góp phần, đánh giá phạm vi ảnh hưởng, cập nhật STRIDE/attack tree/trust boundary, chuyển phát hiện thành kiểm soát có thể kiểm chứng, quản lý action item và xác nhận hiệu quả sau khắc phục.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tổ chức post-incident review dựa trên bằng chứng và không quy kết cá nhân.
- Dựng timeline từ source control, CI orchestrator, runner, registry, identity provider và deployment platform.
- Phân biệt nguyên nhân trực tiếp, điều kiện góp phần, khoảng trống kiểm soát và yếu tố phát hiện chậm.
- Xác định phạm vi ảnh hưởng đến source, build, artifact, secret, identity, cache và môi trường triển khai.
- Cập nhật tài sản, tác nhân, trust boundary, luồng dữ liệu và abuse case trong threat model.
- Dùng STRIDE, attack tree hoặc kỹ thuật tương đương để đánh giá kịch bản mới.
- Chuyển bài học thành control change, security gate, telemetry, test và owner cụ thể.
- Quản lý risk acceptance, action item, deadline và bằng chứng hoàn thành.
- Version hóa threat model và liên kết với incident, change và release.
- Đo lường hiệu quả khắc phục qua kiểm thử và diễn tập.

## 1. Mục đích của post-incident review

### Học từ cách hệ thống vận hành thực tế

Post-incident review (PIR) phân tích sự cố sau khi các hành động khẩn cấp đã ổn định. Mục tiêu là hiểu hệ thống, quy trình và kiểm soát đã tương tác như thế nào. Cần đặt câu hỏi:

- Tài sản nào bị ảnh hưởng hoặc có thể đã bị truy cập?
- Sự kiện đầu tiên nào có bằng chứng đáng tin cậy?
- Những trust boundary nào đã bị vượt qua hoặc hoạt động không như kỳ vọng?
- Quyền nào đã được sử dụng, cấp mới, mở rộng hoặc không thu hồi đúng hạn?
- Artifact nào đã được tạo, tải, thay thế, promote hoặc deploy?
- Kiểm soát nào đã phát hiện, ngăn chặn, giới hạn hoặc bỏ sót hành vi?
- Vì sao tín hiệu cảnh báo không dẫn đến hành động sớm hơn?
- Bằng chứng nào còn thiếu khiến phạm vi ảnh hưởng chưa thể kết luận?
- Thay đổi nào sẽ làm kịch bản tương tự khó xảy ra hơn hoặc dễ phát hiện hơn?

PIR cần hướng tới cải thiện thiết kế và vận hành. Tránh cách viết quy nguyên nhân cho một cá nhân như “người vận hành quên kiểm tra”. Hãy xác định vì sao quy trình cho phép một bước quan trọng phụ thuộc vào trí nhớ, vì sao giao diện không hiển thị thông tin cần thiết hoặc vì sao hệ thống không enforce điều kiện.

### Phân biệt containment, recovery và learning

Ba hoạt động liên quan nhưng có mục tiêu khác nhau:

| Hoạt động | Mục tiêu | Ví dụ trong pipeline |
|---|---|---|
| Containment | Ngăn sự cố tiếp tục lan rộng | Thu hồi token, khóa publisher, quarantine artifact |
| Recovery | Khôi phục dịch vụ và trạng thái tin cậy | Tạo lại runner, build artifact sạch, xác minh lại release |
| Post-incident learning | Giảm khả năng tái diễn và giảm tác động | Sửa trust boundary, thêm digest gate, cải thiện audit |

Không trì hoãn containment để hoàn thành phân tích. Ngược lại, không coi việc khôi phục pipeline chạy lại được là bằng chứng rằng rủi ro đã được xử lý. Cần có review riêng để xác minh nguyên nhân, phạm vi và hiệu quả khắc phục.

### Xác định phạm vi review

PIR có thể bao gồm một pipeline, một service hoặc nhiều hệ thống liên kết. Phạm vi cần được nêu rõ:

- Incident ID, thời gian và mức độ ảnh hưởng.
- Repository, workflow, runner pool và registry liên quan.
- Environment, cloud account, cluster hoặc namespace.
- Artifact, package, digest và release bị ảnh hưởng.
- Identity, token, secret hoặc policy liên quan.
- Các bên phụ thuộc và consumer downstream.
- Khoảng thời gian cần rà soát.
- Câu hỏi còn mở và giới hạn bằng chứng.

Nếu sự cố có khả năng ảnh hưởng nhiều repository hoặc shared runner, không giới hạn review ở team phát hiện sự cố đầu tiên.

## 2. Bảo toàn bằng chứng trước khi phân tích

### Giữ bằng chứng có nguồn gốc và tính toàn vẹn

Trước khi log bị rotate hoặc runner bị hủy, xác định dữ liệu cần bảo toàn. Bằng chứng thường gồm:

- Source commit, pull request, review và branch protection event.
- Workflow definition, reusable workflow revision và run metadata.
- CI orchestrator event, job status, runner ID và execution log.
- Runner image, workspace metadata, cache key và cache provenance.
- Identity provider audit, token issuance/revocation và workload claims.
- Secret manager access log và rotation history.
- Registry audit: pull, push, overwrite, delete, tag movement và digest.
- Artifact digest, signature, provenance, SBOM và scan report.
- Deployment manifest, rendered plan, approval record và runtime digest.
- Network, endpoint, cloud control plane và admission audit.
- Alert, ticket, chat/incident timeline và quyết định ứng phó.

Lưu bản gốc ở evidence store có quyền truy cập giới hạn. Tạo checksum hoặc signed manifest cho evidence bundle nếu quy trình hỗ trợ. Ghi ai thu thập, thời điểm, nguồn, phương pháp và mọi lần chuyển giao.

### Không làm mất bằng chứng khi containment

Containment có thể cần vô hiệu hóa runner hoặc credential ngay. Hãy phối hợp bảo toàn bằng chứng trong phạm vi an toàn:

- Chụp metadata và log cần thiết trước khi xóa runner nếu việc đó không làm tăng rủi ro.
- Thu hồi credential theo ưu tiên an toàn; không trì hoãn thu hồi chỉ để giữ token.
- Lưu audit log từ hệ thống độc lập với runner.
- Ghi lại trạng thái registry trước khi quarantine hoặc xóa tag.
- Ghi lại digest và reference trước khi thay đổi deployment.
- Giữ bản sao cấu hình và policy trước khi sửa.

Không giữ một runner bị nghi compromise hoạt động chỉ để thu thập thêm dữ liệu nếu nó có thể tiếp tục truy cập tài nguyên. Dùng quy trình forensic được phê duyệt để cô lập và thu thập.

### Phân loại độ tin cậy của bằng chứng

Mỗi phát hiện nên phân biệt:

- **Confirmed:** được hỗ trợ bởi bằng chứng trực tiếp, có integrity và nguồn rõ ràng.
- **Strongly supported:** nhiều nguồn độc lập phù hợp nhưng còn một chi tiết chưa xác nhận.
- **Possible:** giả thuyết phù hợp với dữ liệu hiện có nhưng chưa đủ kết luận.
- **Unknown:** không có bằng chứng hoặc log không đủ.
- **Disproven:** bằng chứng đáng tin cậy bác bỏ giả thuyết.

Không chuyển “không tìm thấy log” thành “sự kiện không xảy ra”. Ghi rõ retention, coverage và khoảng trống quan sát.

## 3. Dựng timeline sự cố

### Chuẩn hóa thời gian và correlation

Các hệ thống có thể dùng timezone hoặc clock khác nhau. Timeline cần:

- Chuyển thời gian về UTC và giữ timestamp gốc.
- Ghi clock source và độ lệch nếu biết.
- Liên kết run ID, job ID, request ID, trace ID và incident ID.
- Phân biệt thời điểm event xảy ra, thời điểm log được ghi và thời điểm người vận hành phát hiện.
- Ghi khoảng thời gian ước tính khi timestamp không chính xác.

Không suy ra thứ tự chỉ từ thứ tự log được xuất. Clock skew và event buffering có thể làm sai trình tự.

### Timeline cho chuỗi CI/CD

Một timeline đầy đủ thường đi qua:

1. Source event: commit, pull request, review hoặc workflow dispatch.
2. Workflow resolution: workflow file, reusable action và policy revision.
3. Job scheduling: runner pool, runner image và identity.
4. Execution: command, dependency access, secret access và network activity.
5. Build output: artifact creation, digest và provenance.
6. Registry activity: push, pull, tag, overwrite, copy hoặc delete.
7. Security evaluation: scanner, verifier, gate decision và waiver.
8. Approval: approver identity, payload digest, environment và expiry.
9. Promotion/deployment: executor identity, target resource và applied digest.
10. Runtime: image/package thực tế, workload behavior và alert.
11. Response: containment, revocation, quarantine, recovery và validation.

Timeline nên chỉ rõ điểm chưa chắc chắn. Nếu không xác định được artifact nào đã được tải trong một khoảng thời gian, đó là một finding về observability và scope, không phải chi tiết có thể bỏ qua.

### Ví dụ cấu trúc timeline

| UTC | Hệ thống | Event | Subject/reference | Độ tin cậy |
|---|---|---|---|---|
| 09:10 | Source control | Commit được hợp nhất | Commit SHA | Confirmed |
| 09:12 | CI orchestrator | Workflow bắt đầu | Run ID, workflow revision | Confirmed |
| 09:15 | Runner | Workload token được cấp | Runner ID, audience | Confirmed |
| 09:22 | Registry | Candidate được upload | Package digest | Confirmed |
| 09:31 | Security gate | Scan report không đầy đủ | Digest/report ID | Confirmed |
| 09:40 | Release service | Promotion request | Approval/promotion ID | Possible nếu audit thiếu |
| 09:48 | Deployment platform | Runtime digest quan sát được | Cluster/workload | Confirmed |

Dòng thời gian này chỉ là ví dụ minh họa. Khi review thật, dùng event và timestamp từ evidence bundle, không điền dữ liệu giả định.

## 4. Phân tích nguyên nhân và yếu tố góp phần

### Không dừng ở sự kiện gần nhất

Một incident có thể có nguyên nhân trực tiếp và nhiều điều kiện góp phần. Ví dụ, artifact không được kiểm tra đúng digest có thể là nguyên nhân trực tiếp dẫn đến deploy package không được phê duyệt. Các điều kiện góp phần có thể gồm:

- Registry cho phép overwrite cùng version.
- Pipeline scan theo tag mutable.
- Release job không kiểm tra digest sau promotion.
- Deployment manifest tham chiếu tag thay vì digest.
- Approval gắn với release name thay vì payload.
- Audit log không ghi tag movement.
- Runner có quyền push và deploy cùng lúc.

Chỉ sửa một dòng workflow có thể không giải quyết các điều kiện còn lại.

### Dùng chuỗi câu hỏi “vì sao” có bằng chứng

Hỏi vì sao từng kiểm soát không ngăn được sự cố, nhưng mỗi câu trả lời cần được đối chiếu với evidence. Ví dụ:

- Vì sao artifact sai được deploy?
- Vì sao gate chấp nhận artifact đó?
- Vì sao gate không phát hiện digest khác?
- Vì sao deployment service dùng tag mutable?
- Vì sao policy cho phép job đó đọc tag thay vì digest?
- Vì sao test không bao phủ tình huống tag thay đổi sau scan?

Không ép mọi incident vào một nguyên nhân duy nhất. Có thể có nhiều nhánh nguyên nhân độc lập hoặc tương tác.

### Phân loại finding

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Root cause | Điều kiện nền tảng nào làm sự cố có thể xảy ra? | Publisher identity được chia sẻ giữa trust tier |
| Contributing factor | Điều gì làm khả năng hoặc tác động tăng? | Cache dùng chung giữa job không cùng trust |
| Prevention gap | Kiểm soát nào đáng lẽ ngăn hành vi? | Registry không khóa release version |
| Detection gap | Vì sao không phát hiện sớm? | Audit không cảnh báo tag movement |
| Response gap | Vì sao containment/recovery chậm? | Không có inventory token theo runner |
| Recovery gap | Vì sao chưa thể khẳng định sạch? | Không có record digest runtime |
| Governance gap | Vì sao rủi ro không được xử lý trước? | Threat model không có owner/review trigger |

### Phân biệt lỗi con người với lỗi hệ thống

Nếu một người dùng token quá rộng, hãy xem:

- Token có được cấp rộng hơn nhiệm vụ không?
- Giao diện có làm rõ scope và expiry không?
- Có cơ chế ngăn dùng token trong workflow chưa tin cậy không?
- Có cảnh báo khi token được dùng từ runner khác không?
- Quy trình review có khả thi trong thời gian vận hành không?
- Automation có tạo đường đi dễ hơn nhưng không an toàn không?

Mục tiêu là thiết kế hệ thống giúp hành vi an toàn trở thành lựa chọn mặc định và làm hành vi nguy hiểm khó thực hiện, dễ phát hiện.

## 5. Xác định phạm vi ảnh hưởng trong chuỗi cung ứng

### Lập inventory subject và consumer

Incident pipeline có thể ảnh hưởng nhiều hơn một package. Xác định:

- Source revision và workflow run bị tác động.
- Runner và job có khả năng truy cập.
- Token, secret và identity đã được sử dụng.
- Dependency hoặc package được tải.
- Artifact được tạo hoặc publish.
- Digest và tag bị thay đổi.
- Consumer đã pull artifact.
- Environment và workload đã deploy.
- Evidence, signature, provenance hoặc approval có thể bị ảnh hưởng.

Nếu không thể xác định chính xác consumer, mở rộng điều tra theo repository, time window, identity và audit event. Không giả định chỉ consumer đã biết mới bị ảnh hưởng.

### Phân biệt exposure với confirmed compromise

Một credential có thể đã được đọc bởi job có khả năng truy cập nhưng chưa có bằng chứng bị sử dụng. Một package có thể đã được tải nhưng chưa được deploy. Báo cáo cần tách:

- Confirmed access.
- Potential exposure.
- Confirmed modification.
- Potential modification.
- Confirmed deployment.
- Potential runtime execution.
- Unknown due to missing telemetry.

Phân loại giúp chọn containment và thông báo phù hợp mà không phóng đại hoặc hạ thấp tác động.

### Kiểm tra artifact downstream

Với từng artifact có khả năng bị ảnh hưởng:

1. Xác định package coordinate, tag và digest.
2. Lấy registry audit và pull history.
3. So sánh digest với build record và provenance.
4. Kiểm tra signature, SBOM và scan evidence.
5. Xác định các promotion event.
6. Xác định deployment record và runtime digest.
7. Đánh giá cache hoặc mirror có thể còn bản cũ/khác.
8. Ghi kết luận và mức độ tin cậy.

Nếu artifact đã được deploy, kiểm tra runtime và consumer thực tế; xóa package khỏi registry không thu hồi nội dung đã tải.

## 6. Cập nhật tài sản, tác nhân và trust boundary

### Tài sản cần có trong threat model

Sau sự cố, kiểm tra inventory có thiếu hoặc đánh giá thấp tài sản nào:

- Source repository và workflow definition.
- Branch protection, review rule và reusable workflow.
- Runner image, runner agent, workspace và cache.
- Build toolchain, dependency proxy và package manager.
- Workload identity, service account, token và secret.
- Signing service, key, trust root và attestation.
- Artifact registry, package namespace và release repository.
- Scanner, policy engine và approval service.
- Deployment controller, GitOps agent và admission controller.
- Cloud account, cluster, namespace và production resource.
- Audit log, evidence store, backup và incident record.

Ghi owner, classification, trust level, data sensitivity và dependency. Một hệ thống dùng chung như runner pool hoặc registry có thể là tài sản trọng yếu dù không thuộc riêng một service.

### Cập nhật actor và capability

Actor không chỉ là con người. Bao gồm:

- Contributor hoặc pull request author.
- Maintainer/reviewer.
- CI orchestrator.
- Runner/workload identity.
- Build publisher.
- Scanner/verifier.
- Registry principal.
- Release approver.
- Promotion/deployment service.
- GitOps controller.
- Administrator.
- External dependency/provider.
- Attacker có được một capability cụ thể, ví dụ thực thi mã trong job hoặc sử dụng credential bị lộ.

Mô tả actor bằng capability và quyền thực tế. Tránh gán một “attacker” chung chung mà không nêu được trust boundary hoặc tài sản bị nhắm tới.

### Vẽ lại trust boundary

Trust boundary cần thể hiện nơi identity, dữ liệu hoặc quyền thay đổi:

- Từ contributor/fork sang trusted repository.
- Từ workflow orchestration sang runner execution.
- Giữa runner của job không tin cậy và runner release.
- Giữa workspace/cache và artifact store.
- Từ build publisher sang signing service.
- Từ candidate registry sang release registry.
- Từ approval system sang deployment executor.
- Từ CI identity sang production cloud account/cluster.
- Từ workload runtime sang secret manager.

Sau incident, đánh dấu boundary nào đã bị vượt, boundary nào không có enforcement và boundary nào có thể bị bypass qua một đường khác. Không chỉ vẽ lại kiến trúc mong muốn; threat model phải ghi rõ trạng thái hiện tại và trạng thái mục tiêu.

## 7. Cập nhật data flow và abuse case

### Theo dõi luồng dữ liệu nhạy cảm

Với mỗi luồng, ghi:

- Producer và consumer.
- Data type: source, artifact, token, secret, provenance, approval, deployment config.
- Transport và storage.
- Identity dùng để đọc/ghi.
- Integrity/confidentiality protection.
- Retention và deletion.
- Trust boundary đi qua.
- Validation ở producer và consumer.

Ví dụ, workload token đi từ identity provider đến runner rồi dùng để pull dependency. Nếu runner có thể in environment hoặc lưu workspace, luồng secret cần được cập nhật để thể hiện exposure đó và kiểm soát tương ứng.

### Viết abuse case từ điều đã xảy ra

Abuse case mô tả mục tiêu, điều kiện và đường đi ở mức đủ để thiết kế phòng thủ. Ví dụ:

- Một job từ source chưa tin cậy có thể lấy credential của release job.
- Một cache được tạo trong trust tier thấp có thể được dùng trong build phát hành.
- Một package cùng version có thể bị thay sau scan.
- Một approval có thể bị tái sử dụng cho digest hoặc target khác.
- Một runner bị compromise có thể dùng identity còn hiệu lực sau job.
- Một deployment path phụ có thể bỏ qua required gate.
- Một attestation hợp lệ về chữ ký nhưng không được kiểm tra builder/source claim.

Với mỗi abuse case, ghi precondition, asset, trust boundary, control hiện tại, evidence từ incident, impact, detection và residual risk. Không biến threat model thành hướng dẫn khai thác chi tiết; mục tiêu là mô tả giả định và kiểm soát cần kiểm chứng.

### Dùng STRIDE hoặc phương pháp tương đương

Có thể rà soát STRIDE trên các thành phần và luồng:

| Nhóm | Câu hỏi trong pipeline |
|---|---|
| Spoofing | Workflow hoặc runner có thể giả mạo identity của builder/approver không? |
| Tampering | Source, artifact, cache, manifest hoặc provenance có thể bị sửa không? |
| Repudiation | Có thể xác định ai đã publish, approve hoặc deploy không? |
| Information disclosure | Secret, source hoặc package nội bộ có thể bị lộ qua log/workspace không? |
| Denial of service | Một tool outage hoặc delete artifact có thể dừng release/rollback không? |
| Elevation of privilege | Job hoặc token có thể vượt scope để publish/deploy/admin không? |

STRIDE là một cách phân loại, không phải kết quả cuối. Liên kết từng threat với incident evidence, control và test.

## 8. Đánh giá kiểm soát đã thất bại hoặc hoạt động

### Phân biệt control design và control operation

Một control có thể được thiết kế đúng nhưng không chạy, hoặc chạy nhưng không kiểm tra đúng subject.

- **Design gap:** policy không yêu cầu digest binding.
- **Implementation gap:** policy có yêu cầu nhưng workflow không gọi verifier.
- **Configuration gap:** verifier chạy nhưng allowlist quá rộng.
- **Operational gap:** scanner không hoạt động và lỗi bị coi là pass.
- **Coverage gap:** một đường deploy khác không đi qua gate.
- **Evidence gap:** decision được đưa ra nhưng không lưu subject/policy version.
- **Response gap:** cảnh báo có nhưng không có owner hoặc escalation.

PIR nên đánh giá cả control đã hoạt động tốt. Ví dụ, token bị thu hồi nhanh hoặc registry audit giúp xác định digest bị ảnh hưởng là những năng lực cần giữ và mở rộng.

### Kiểm tra hiệu quả theo nhiều lớp

| Control | Câu hỏi review | Bằng chứng hiệu quả |
|---|---|---|
| Least privilege | Identity chỉ có quyền cần thiết? | Permission snapshot, denied event |
| Runner isolation | Job khác trust tier có chia sẻ state? | Runner config, isolation test |
| Secret management | Credential có bị lộ hoặc tồn tại quá lâu? | Access log, TTL, revocation |
| Artifact integrity | Digest có được pin và xác minh sau copy? | Build/promotion/deploy digest |
| Provenance | Builder/source/materials có được kiểm tra? | Signed attestation, verifier result |
| Security gate | Tool error có thể fail-open? | Fault injection, decision record |
| Approval | Approval có gắn payload/scope? | Payload digest, approver record |
| Deployment audit | Intended change có khớp actual change? | Plan digest, runtime state, audit |

### Đánh giá compensating control

Nếu một control chính không hoạt động, xem có control khác đã giảm tác động không. Ví dụ, registry immutable có thể ngăn overwrite dù pipeline scan theo tag. Ghi rõ control thay thế, giới hạn và liệu nó có được thiết kế hay chỉ tình cờ hoạt động.

Không tuyên bố một rủi ro đã được kiểm soát chỉ vì incident không gây tác động lớn. Tác động thấp có thể do điều kiện ngẫu nhiên, không phải control bền vững.

## 9. Chuyển bài học thành cập nhật threat model

### Cập nhật mô hình có cấu trúc

Threat model nên có version và lịch sử thay đổi. Mỗi update cần nêu:

- Incident/reference và ngày review.
- Scope và kiến trúc được đánh giá.
- Asset/actor/trust boundary được thêm hoặc sửa.
- Data flow và abuse case mới.
- Threat/risk thay đổi và lý do.
- Existing control và control gap.
- Proposed mitigation và residual risk.
- Owner, review date và test reference.
- Approver của threat model update.

Không chỉ thêm một dòng “đã xảy ra incident”. Cần sửa phần mô hình bị chứng minh là thiếu hoặc sai.

### Ghi delta trước và sau

| Thành phần | Trước incident | Bằng chứng mới | Cập nhật mô hình |
|---|---|---|---|
| Runner trust | Runner được coi là sạch giữa job | State/cache có thể tồn tại sau job | Tách runner trust tier, reset state và test isolation |
| Artifact identity | Gate dùng package tag | Tag có thể di chuyển | Pin digest và verify tại promotion/deploy |
| Approval | Approval gắn release ID | Config/scope có thể đổi sau duyệt | Bind payload digest, scope và expiry |
| Identity | Token dùng chung trong nhiều job | Token có thể được dùng ngoài nhiệm vụ | Workload identity ngắn hạn theo job |
| Audit | Chỉ ghi deploy success | Thiếu digest và principal detail | Ghi subject, actor, decision và resource change |

Đây là ví dụ minh họa. Mỗi incident cần ghi delta thực tế dựa trên bằng chứng.

### Liên kết threat với control và test

Mỗi threat cập nhật cần có:

- Threat ID ổn định.
- Asset và trust boundary.
- Attack precondition/abuse case.
- Likelihood/impact và rationale.
- Existing controls.
- Control gap.
- Mitigation.
- Verification test.
- Owner và due date.
- Residual risk/acceptance.
- Incident/change reference.

Threat không có owner hoặc không có cách xác minh mitigation rất dễ trở thành ghi chú không được xử lý.

## 10. Cập nhật security control và pipeline gate

### Chuyển nguyên nhân thành enforcement

Ví dụ mapping:

| Phát hiện từ incident | Cập nhật kiểm soát | Cách xác minh |
|---|---|---|
| Job chưa tin cậy truy cập release secret | Tách identity và secret scope theo trust tier | Test PR/fork không nhận token |
| Cache bị dùng chéo trust boundary | Tách cache namespace/key và kiểm tra provenance | Poisoned-cache isolation test |
| Artifact tag bị thay sau scan | Pin digest và verify ở mỗi chặng | Tag movement test |
| Approval không khóa config | Bind rendered config/plan digest và scope | Config mutation invalidation test |
| Scanner outage vẫn publish | Fail-closed cho required gate | Fault injection timeout test |
| Runner giữ state giữa job | Ephemeral runner hoặc reset được xác minh | Cross-job residue test |
| Deploy path bỏ qua gate | Enforce ở deployment API/admission boundary | Alternate-path test |
| Token tồn tại sau job | TTL ngắn và revocation | Expired/revoked token test |

Không chỉ thêm một job scan nếu nguyên nhân là deploy path không enforce kết quả scan. Control cần đặt tại ranh giới mà hành động được cấp quyền.

### Cập nhật policy và cấu hình an toàn

Khi sửa policy:

- Có owner và version.
- Review độc lập.
- Test với pass/fail/timeout/partial evidence.
- Có rollout plan và rollback policy.
- Kiểm tra các repository/workflow dùng chung.
- Đánh giá backward compatibility.
- Ghi exception và thời hạn.
- Xác minh control ở production sau rollout.

Không sửa trực tiếp policy production mà không lưu version và change record.

### Cập nhật telemetry

Nếu incident không thể điều tra vì thiếu log, chỉ thêm log chung chung là chưa đủ. Xác định event cần ghi và liên kết:

- Principal/workload identity.
- Repository/workflow/ref/run ID.
- Runner ID và trust tier.
- Artifact digest và package coordinate.
- Cache namespace/key/provenance.
- Registry action và resource.
- Gate decision, policy version và evidence reference.
- Approval payload digest và approver.
- Deployment target, actual digest và resource diff.
- Credential issuance, expiry và revocation.

Kiểm tra log được gửi đến hệ thống độc lập, có retention và không ghi secret value.

## 11. Xây dựng action item có thể hoàn thành và kiểm chứng

### Viết action theo kết quả cần đạt

Action item tốt mô tả trạng thái mong muốn và bằng chứng hoàn thành, không chỉ ghi “cải thiện bảo mật”.

Ví dụ:

- Tách release publisher identity khỏi PR/test workflow; bằng chứng là permission snapshot và test PR không thể push release.
- Chặn promotion nếu digest đích khác digest candidate; bằng chứng là integration test thay manifest.
- Ghi approval payload digest và rendered plan digest; bằng chứng là audit record có thể đối chiếu.
- Bổ sung alert khi workload token được dùng sau expiry; bằng chứng là test token hết hạn bị từ chối và cảnh báo phát sinh.
- Cập nhật threat model với runner/cache trust boundary; bằng chứng là diagram và test isolation được review.

Mỗi action cần owner cá nhân hoặc team chịu trách nhiệm, due date, priority, dependency, status và acceptance criteria.

### Ưu tiên theo rủi ro

Có thể ưu tiên theo:

- Mức độ ảnh hưởng nếu tái diễn.
- Khả năng bị khai thác.
- Phạm vi tài sản và môi trường.
- Mức độ chắc chắn của bằng chứng.
- Khả năng giảm rủi ro nhanh.
- Dependency hoặc thời gian triển khai.
- Yêu cầu pháp lý/contract.

Không ưu tiên chỉ theo độ dễ thực hiện. Một task nhỏ không nhất thiết giảm rủi ro lớn nhất.

### Tách immediate fix và systemic improvement

| Loại | Mục tiêu | Ví dụ |
|---|---|---|
| Immediate containment | Giảm tác động hiện tại | Thu hồi token, quarantine digest |
| Short-term remediation | Đóng lỗ hổng trực tiếp | Sửa ACL, khóa overwrite |
| Systemic improvement | Ngăn lớp lỗi tương tự | Tách identity, policy enforcement |
| Detection improvement | Rút ngắn thời gian phát hiện | Alert trên token misuse |
| Resilience improvement | Giảm tác động outage | Recovery test, evidence store |
| Governance improvement | Giữ mô hình và ownership cập nhật | Threat model review trigger |

Action item cần liên kết với finding trong PIR và threat ID trong threat model.

## 12. Quản lý risk acceptance và residual risk

### Không phải mọi finding đều được sửa ngay

Một số rủi ro cần thời gian hoặc phụ thuộc nền tảng. Nếu chấp nhận tạm thời:

- Ghi risk statement cụ thể.
- Ghi tài sản, threat và môi trường bị ảnh hưởng.
- Đánh giá likelihood/impact và lý do.
- Nêu compensating control.
- Chỉ định risk owner có thẩm quyền.
- Đặt expiry và review date.
- Định nghĩa điều kiện revoke.
- Gắn incident và action item liên quan.

Risk acceptance không phải waiver vô thời hạn. Nếu hết hạn, gate hoặc governance process phải yêu cầu đánh giá lại.

### Không hạ severity để đóng action

Không thay đổi severity hoặc đóng finding chỉ vì action khó thực hiện. Nếu risk score thay đổi, lưu rationale và evidence mới. Risk owner phải chấp nhận residual risk theo đúng authority.

### Theo dõi dependency

Một action có thể chờ nâng cấp registry, runner platform hoặc identity provider. Ghi rõ dependency, workaround và thời hạn. Nếu workaround làm giảm security, cần được risk owner chấp thuận và kiểm tra định kỳ.

## 13. Version hóa và duy trì threat model

### Threat model là tài liệu sống

Threat model cần có:

- Service/system scope.
- Version và ngày cập nhật.
- Owner và reviewers.
- Architecture/data flow diagram.
- Assets, actors và trust boundaries.
- Threat/abuse case inventory.
- Controls và evidence.
- Residual risks và accepted exceptions.
- Incident/change references.
- Review triggers và next review date.

Mọi thay đổi đáng kể trong pipeline cần kích hoạt review: runner pool mới, registry migration, OIDC federation, signing service, deployment platform, cache design, workflow reuse hoặc quyền production.

### Quản lý lịch sử thay đổi

Lưu diff giữa các version để biết:

- Threat nào được thêm, đóng hoặc thay đổi.
- Boundary nào được chuyển.
- Control nào đã được triển khai và kiểm thử.
- Risk nào được chấp nhận hoặc hết hạn.
- Incident nào dẫn đến thay đổi.
- Ai review và approve.

Không ghi đè bản threat model cũ nếu nó cần thiết để giải thích quyết định trước incident.

### Đồng bộ với tài liệu và hệ thống khác

Threat model cần liên kết với:

- Architecture diagram.
- Security requirements.
- Policy repository.
- Pipeline workflow.
- Control test.
- Incident management.
- Risk register.
- Change/release record.
- Operational runbook.

Nếu diagram nói runner ephemeral nhưng cấu hình thực tế dùng persistent runner, ghi nhận drift và tạo action. Mô hình phải mô tả thực tế hoặc ghi rõ trạng thái mục tiêu.

## 14. Kiểm thử và xác nhận hiệu quả khắc phục

### Mỗi mitigation cần một test có thể lặp lại

Ví dụ:

| Threat/control gap | Test xác minh |
|---|---|
| PR job có thể lấy release token | Chạy workflow từ fork và xác nhận không cấp token |
| Cache có thể vượt trust tier | Tạo cache trong job không tin cậy và xác nhận release job từ chối |
| Tag bị thay sau scan | Di chuyển tag trong staging và xác nhận deploy gate phát hiện digest khác |
| Approval không khóa config | Thay rendered manifest sau approval và xác nhận invalidation |
| Scanner lỗi nhưng gate pass | Mô phỏng timeout và xác nhận không cấp credential |
| Runner còn state cũ | Chạy hai job khác trust tier và kiểm tra không đọc được residue |
| Token dùng sau expiry | Dùng token hết hạn và xác nhận authorization từ chối |
| Alternate deploy path bỏ qua gate | Thử API/CLI/GitOps path và xác nhận cùng policy được enforce |
| Audit thiếu digest | Thực hiện promotion test và xác nhận record có digest source/destination |
| Revoked artifact vẫn deploy | Đánh dấu revoke và xác nhận admission/deploy từ chối |

Test cần kiểm tra enforcement thực tế, không chỉ xác nhận file policy có chứa một rule.

### Dùng diễn tập và tabletop

Diễn tập giúp kiểm tra cả công nghệ lẫn quy trình:

- Ai là incident commander?
- Ai có quyền thu hồi workload identity?
- Ai xác định artifact bị ảnh hưởng?
- Bằng chứng nằm ở đâu?
- Có thể quarantine release mà không làm mất evidence không?
- Ai quyết định rebuild, rollback hoặc revoke?
- Threat model owner được thông báo như thế nào?
- Làm sao xác minh mọi deployment path đã áp dụng control mới?

Ghi thời gian phát hiện, containment, xác định scope và phục hồi. Đặt mục tiêu cải thiện dựa trên baseline thay vì đặt số tùy ý.

### Xác nhận độc lập

Với control ảnh hưởng production hoặc trust root, người triển khai action không nên là người duy nhất xác nhận hoàn thành. Yêu cầu security reviewer, platform owner hoặc test tự động độc lập xác nhận bằng chứng.

## 15. Mẫu ghi nhận post-incident review

Một PIR record có thể dùng cấu trúc:

```yaml
incident_review:
  incident_id: "INC-0000"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  review_date: "YYYY-MM-DD"
  scope:
    repositories: []
    workflows: []
    runners: []
    registries: []
    environments: []
  summary:
    confirmed_impact: []
    potential_impact: []
    unknowns: []
  timeline:
    evidence_refs: []
    normalized_timezone: "UTC"
  findings:
    - id: "F-001"
      category: "control-gap"
      statement: "Mô tả phát hiện dựa trên bằng chứng"
      confidence: "confirmed"
      affected_assets: []
      trust_boundaries: []
  threat_model_delta:
    added_threats: []
    changed_boundaries: []
    changed_controls: []
  actions:
    - id: "ACT-001"
      owner: "team-or-role"
      due_date: "YYYY-MM-DD"
      acceptance_criteria: []
      verification_refs: []
      status: "open"
  residual_risks:
    - risk_id: "R-001"
      owner: "risk-owner"
      expires_at: "YYYY-MM-DD"
```

Đây là mẫu minh họa, không phải schema bắt buộc. Không điền thông tin nhạy cảm, secret hoặc dữ liệu cá nhân không cần thiết. Reference đến evidence nên trỏ đến kho lưu trữ được kiểm soát.

### Mẫu threat-model delta

```yaml
threat_model_update:
  model_id: "pipeline-security"
  previous_version: "1.4"
  new_version: "1.5"
  incident_ref: "INC-0000"
  changes:
    assets_added: []
    actors_changed: []
    trust_boundaries_changed: []
    data_flows_changed: []
    abuse_cases_added:
      - id: "TM-NEW-01"
        statement: "Approval có thể bị tái sử dụng sau khi deployment config thay đổi"
        affected_assets:
          - "approval-record"
          - "deployment-config"
        controls:
          - "bind-approval-to-rendered-digest"
          - "revalidate-before-execution"
        tests:
          - "config-mutation-invalidates-approval"
  residual_risks: []
  reviewers: []
```

Khi cập nhật thật, thay các giá trị ví dụ bằng ID, version, owner và reference thực tế. Threat ID nên ổn định qua các lần sửa để có thể theo dõi lịch sử.

## 16. Ví dụ: cập nhật threat model sau sự cố artifact bị thay thế

Giả sử một incident cho thấy tag package trong release registry đã trỏ đến digest khác sau khi scan. Pipeline deploy theo tag và deployment record chỉ lưu package version. Review xác nhận rằng scan report tham chiếu digest ban đầu nhưng deployment controller tải digest mới. Không có bằng chứng cho thấy package mới đã được scan trước khi deploy.

### Tóm tắt bằng chứng và kết luận

- Scan report ghi digest A.
- Registry audit ghi tag được cập nhật sang digest B.
- Deployment record chỉ ghi tag/version.
- Runtime inventory cho thấy workload nhận digest B.
- Không có approval record gắn digest B.
- Audit không ghi principal và lý do cho lần tag movement trong một số repository.

Kết luận cần phân biệt confirmed facts với unknowns. Ví dụ, nếu registry audit thiếu principal cho một khoảng thời gian, không kết luận rằng không có người hoặc job nào thay tag. Mở rộng điều tra sang identity log, CI run và registry replication log.

### Threat model trước và sau

| Thành phần | Mô hình cũ | Phát hiện | Cập nhật |
|---|---|---|---|
| Artifact identity | Package version/tag | Tag có thể đổi digest | Pin digest ở scan, promotion và deploy |
| Registry | Nguồn artifact tin cậy | Writer có thể di chuyển tag | Immutable release, writer scope và audit |
| Security gate | Scan pass cho version | Scan không khóa digest | Gate so sánh subject digest |
| Approval | Release name được duyệt | Approval không gắn artifact cụ thể | Approval payload chứa digest |
| Deployment | Pull tag | Runtime digest không được lưu | Deploy digest và record runtime |
| Detection | Theo dõi publish | Tag movement thiếu cảnh báo | Alert trên overwrite/tag movement |

### Action item

1. Tắt overwrite cho release repository hoặc enforce immutable version.
2. Sửa pipeline để scan và deploy theo digest.
3. Bắt buộc gate xác minh scan report subject khớp digest deploy.
4. Ràng buộc approval với artifact digest và config digest.
5. Bổ sung audit field principal, action, resource và before/after digest.
6. Quét inventory runtime để xác định digest đang chạy.
7. Thêm regression test mô phỏng tag movement sau scan.
8. Cập nhật threat model và release runbook.

Mỗi action có owner, due date và acceptance evidence. Chỉ đóng action sau khi test xác nhận hành vi trong môi trường đại diện.

## 17. Đo lường hiệu quả sau sự cố

### Đo năng lực phát hiện và phản ứng

Các chỉ số có thể theo dõi:

- Mean time to detect (MTTD).
- Mean time to contain (MTTC).
- Mean time to recover (MTTR).
- Thời gian xác định artifact/digest bị ảnh hưởng.
- Tỷ lệ run có provenance và deployment digest đầy đủ.
- Tỷ lệ required gate có fault behavior được kiểm thử.
- Số trust boundary không có enforcement test.
- Số action item quá hạn.
- Số waiver hết hạn chưa được thu hồi.
- Tỷ lệ incident action được xác minh độc lập.
- Số đường deploy đã được inventory và test.

Chỉ số phải có định nghĩa, nguồn dữ liệu, owner và chu kỳ review. Không dùng số lượng action item đã đóng làm đại diện duy nhất cho mức độ an toàn.

### Đo hiệu quả control

Một control mới có thể đã được triển khai nhưng chưa thực sự ngăn được kịch bản. Cần theo dõi:

- Test negative có thực sự bị từ chối?
- Alert có đến đúng owner và trong thời gian mục tiêu?
- Credential có bị thu hồi đúng hạn?
- Artifact bị revoke có bị chặn ở mọi deployment path?
- Evidence có truy xuất được khi điều tra?
- Policy có áp dụng nhất quán giữa repository và environment?

Nếu test chỉ chạy ở sandbox đơn giản, ghi giới hạn và kế hoạch xác minh thêm.

### Đánh giá lại residual risk

Sau khi hoàn thành action:

- Cập nhật likelihood/impact dựa trên control mới.
- Kiểm tra các abuse case liên quan.
- Đánh giá dependency hoặc side effect mới.
- Xác nhận risk owner chấp nhận residual risk nếu còn.
- Đặt ngày review tiếp theo.
- Mở lại threat nếu test thất bại hoặc kiến trúc thay đổi.

## 18. Governance và trigger review tiếp theo

### Ai sở hữu các phần của threat model

Có thể phân chia ownership:

| Phần | Owner điển hình |
|---|---|
| Source/workflow trust | Source platform owner |
| Runner isolation | CI platform owner |
| Identity/secret | IAM/security owner |
| Dependency/artifact registry | Supply chain/platform owner |
| Signing/provenance | Build security owner |
| Security gate/scanner | Product security owner |
| Approval/deployment | Release/platform owner |
| Incident timeline/evidence | Incident commander/response lead |
| Threat model integration | Security architect/service owner |

Một người có thể giữ nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm cần được chỉ định rõ.

### Trigger bắt buộc cập nhật

Review threat model khi:

- Có incident hoặc near miss liên quan pipeline.
- Runner, registry, identity provider hoặc signing service thay đổi.
- Thêm reusable workflow/action hoặc external build service.
- Thay đổi trust tier, cache, workspace hoặc artifact promotion.
- Mở thêm deployment path hoặc cloud account.
- Thay đổi approval, waiver hoặc break-glass process.
- Có vulnerability mới làm thay đổi giả định threat.
- Control test thất bại hoặc audit phát hiện bypass.
- Risk acceptance hết hạn.

Không chờ đến review định kỳ nếu một incident đã chứng minh mô hình hiện tại sai.

## 19. Checklist rút kinh nghiệm và cập nhật mô hình đe dọa

- [ ] Incident scope, ID và câu hỏi review được xác định.
- [ ] Evidence được bảo toàn, có nguồn, timestamp và integrity.
- [ ] Timeline chuẩn hóa UTC và liên kết run/request/resource ID.
- [ ] Confirmed facts được tách khỏi giả thuyết và unknowns.
- [ ] Source, workflow, runner, cache, identity, registry và deployment được rà soát.
- [ ] Artifact digest và consumer downstream được xác định.
- [ ] Root cause, contributing factor, prevention/detection/response gap được phân biệt.
- [ ] Trust boundary và data flow được cập nhật theo hệ thống thực tế.
- [ ] Asset, actor, abuse case và STRIDE threat được thêm/sửa khi cần.
- [ ] Control gap được liên kết với mitigation và test có thể lặp lại.
- [ ] Policy, gate, telemetry và runbook được cập nhật có version.
- [ ] Action item có owner, due date, priority và acceptance evidence.
- [ ] Risk acceptance có owner, expiry và compensating control.
- [ ] Threat model update có reviewer và incident/change reference.
- [ ] Test negative xác nhận control chặn đúng hành vi.
- [ ] Diễn tập xác nhận quy trình containment/recovery.
- [ ] Audit chứng minh control đã hoạt động trong môi trường đại diện.
- [ ] Residual risk và trigger review tiếp theo được ghi nhận.

Rút kinh nghiệm sau sự cố chỉ có giá trị khi nó thay đổi cách tổ chức hiểu và bảo vệ pipeline. Bằng chứng giúp dựng lại diễn biến; phân tích nguyên nhân chỉ ra những giả định hoặc kiểm soát đã thất bại; threat model cập nhật chuyển phát hiện thành tài sản, trust boundary, abuse case và rủi ro rõ ràng; action item cùng test chứng minh biện pháp khắc phục thực sự hoạt động. Khi PIR được liên kết với policy, workflow, deployment record và threat model có version, tổ chức có thể biến mỗi sự cố thành cải thiện đo lường được cho chuỗi cung ứng phần mềm.
