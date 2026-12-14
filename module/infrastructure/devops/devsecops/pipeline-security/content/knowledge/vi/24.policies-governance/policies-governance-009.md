# Tài liệu điều tra, khôi phục và bàn giao cho người trực

Trong module `DEVSECOPS_PIPELINE_SECURITY`, một sự cố pipeline có thể kéo dài qua nhiều nhóm và nhiều ca trực. Người trực đầu tiên có thể phát hiện workflow bất thường, trong khi việc xác minh runner, thu hồi credential, quarantine artifact và phục hồi deployment do các owner khác thực hiện. Nếu thông tin chỉ nằm trong lịch sử chat hoặc trí nhớ của người xử lý, ca tiếp theo có thể lặp lại thao tác, bỏ sót quyết định hoặc mở lại release khi điều kiện an toàn chưa đạt.

Tài liệu điều tra, khôi phục và bàn giao phải tạo ra một bản ghi thống nhất về những gì đã xảy ra, bằng chứng nào hỗ trợ kết luận, hành động nào đã thực hiện, trạng thái hiện tại và việc gì cần làm tiếp. Tài liệu cần đủ chi tiết để một người có thẩm quyền tiếp nhận có thể tiếp tục công việc mà không phải suy đoán, nhưng không chứa secret hoặc dữ liệu nhạy cảm không cần thiết. Mọi thay đổi về phạm vi, quyết định, quyền truy cập và trạng thái khôi phục phải có người chịu trách nhiệm và thời điểm rõ ràng.

## 1. Mục tiêu của bộ tài liệu incident

Bộ tài liệu incident là nguồn thông tin có kiểm soát phục vụ điều tra, containment, khôi phục, audit và handoff. Nó không thay thế log gốc hoặc evidence kỹ thuật; nó liên kết các nguồn đó với quyết định và công việc của nhóm.

Các mục tiêu chính:

- Duy trì timeline thống nhất từ phát hiện đến containment, eradication và restoration.
- Ghi rõ repository, commit, workflow run, runner, identity, artifact digest và deployment liên quan.
- Phân biệt sự kiện đã xác nhận, giả thuyết, thông tin chưa biết và kết luận đã loại trừ.
- Bảo toàn đường dẫn đến evidence gốc cùng metadata thu thập.
- Ghi quyết định, lý do, người phê duyệt và tác động dự kiến.
- Theo dõi hành động, owner, deadline, blocker và kết quả xác minh.
- Ghi điều kiện phục hồi và bằng chứng chứng minh các kiểm soát đã hoạt động.
- Giúp người trực tiếp theo tiếp quản đúng trạng thái, quyền và ưu tiên.
- Giữ lịch sử đủ để review sau sự cố mà không lưu secret hoặc bản sao dữ liệu không cần thiết.

Tài liệu tốt cần trả lời nhanh: incident đang ở trạng thái nào, điều gì đang bị chặn, artifact/digest nào được phép sử dụng, credential nào đã bị thu hồi, ai có quyền gỡ freeze và bước tiếp theo thuộc về ai.

## 2. Tách các loại tài liệu và nguồn sự thật

Không nên gom toàn bộ thông tin vào một file khổng lồ. Mỗi loại record có mục đích và quyền truy cập riêng, nhưng phải liên kết bằng incident ID và object ID.

| Tài liệu | Nội dung chính | Nguồn có thẩm quyền |
|---|---|---|
| Incident summary | Tóm tắt tình huống, severity, scope và trạng thái | Incident commander (IC) |
| Timeline | Sự kiện theo thời gian, nguồn và độ tin cậy | Scribe phối hợp owner hệ thống |
| Evidence register | Danh mục evidence, nguồn, checksum, vị trí và custody | Evidence custodian |
| Investigation notes | Giả thuyết, kiểm tra, kết quả và kết luận | Technical lead/workstream owner |
| Decision log | Quyết định, lý do, approver và tác động | IC/decision owner |
| Action tracker | Việc cần làm, owner, deadline, trạng thái | IC hoặc coordinator |
| Recovery record | Điều kiện phục hồi, test, approval và kết quả | Recovery lead/service owner |
| Handoff note | Trạng thái và việc tiếp theo cho ca trực | Người bàn giao và người tiếp nhận |
| Post-incident review | Root cause, tác động, remediation và bài học | Incident review owner |

Chat, email hoặc cuộc gọi có thể là kênh trao đổi nhưng không phải nguồn duy nhất để xác nhận quyết định. Nếu quyết định được đưa ra qua cuộc gọi khẩn cấp, người ghi chép phải tạo decision record ngay sau đó và xác nhận lại với decision owner.

Log CI, cloud audit, registry event, signature bundle và deployment record vẫn là nguồn evidence gốc. Incident document chỉ tham chiếu chúng; không thay đổi hoặc diễn giải lại nội dung gốc mà không ghi rõ.

## 3. Tạo incident summary dễ tiếp nhận

Incident summary cần ngắn gọn, cập nhật và phân biệt điều đã biết với điều chưa biết. Người trực mới nên hiểu được tình hình mà không phải đọc toàn bộ timeline trước.

Thông tin tối thiểu:

- Incident ID, tiêu đề, severity và trạng thái hiện tại.
- Thời điểm phát hiện, thời điểm cập nhật gần nhất và timezone.
- Incident commander, deputy, technical lead và các owner chính.
- Tóm tắt tín hiệu phát hiện và tác động đã xác nhận.
- Phạm vi hiện tại: repository, workflow, runner, identity, artifact, service và environment.
- Điều đã xác nhận, điều đang nghi ngờ và unknown quan trọng.
- Containment đang có hiệu lực: freeze, revoke, quarantine, runner isolation hoặc deployment pause.
- Release/deployment nào bị chặn và điều kiện để mở lại.
- Các quyết định đang chờ và người có quyền phê duyệt.
- Next actions có owner và deadline.
- Link đến timeline, evidence register, decision log và recovery record.

Summary không nên chứa mọi dòng log hoặc toàn bộ giả thuyết kỹ thuật. Đưa chi tiết vào investigation notes và trỏ đến evidence reference. Mỗi lần cập nhật summary cần ghi `last_updated_at` và người cập nhật.

## 4. Ghi timeline có thể kiểm chứng

Timeline là chuỗi sự kiện đã xảy ra hoặc được quan sát. Nó cần tách thời điểm sự kiện tại nguồn khỏi thời điểm log được thu thập hoặc ingest.

Mỗi timeline entry nên có:

- Event ID hoặc số thứ tự ổn định.
- Event time và timezone/offset.
- Ingestion/collection time nếu khác event time.
- Source system và reference đến log/audit gốc.
- Object liên quan: repository, commit SHA, run/job ID, runner ID, principal/session, digest hoặc deployment ID.
- Mô tả trung lập, không suy diễn động cơ.
- Confidence: confirmed, corroborated, suspected hoặc unknown.
- Người xác minh và ghi chú clock skew nếu có.

Ví dụ timeline:

| Thời điểm UTC | Sự kiện | Nguồn | Confidence |
|---|---|---|---|
| 09:12 | Workflow release được kích hoạt từ tag đã ghi nhận | CI run event `RUN-...` | Confirmed |
| 09:14 | Job publish sử dụng principal được chỉ định | IAM audit/session record | Confirmed |
| 09:16 | Registry ghi nhận push digest mới | Registry audit | Confirmed |
| 09:20 | Alert phát hiện signer identity ngoài pattern thông thường | Security alert | Suspected |
| 09:25 | Release queue của repository bị freeze | CI admin audit | Confirmed |

Các thời điểm và ID trong bảng trên chỉ minh họa định dạng. Timeline thực tế phải lấy từ nguồn hệ thống. Không thay timestamp gốc bằng giờ máy người ghi; nếu nguồn không đồng bộ, ghi cả thời gian gốc và sai lệch đã biết.

## 5. Quản lý giả thuyết và kết luận điều tra

Investigation notes cần cho biết nhóm đang kiểm tra giả thuyết nào, bằng chứng hỗ trợ hoặc bác bỏ và bước tiếp theo. Không ghi kết luận chắc chắn khi chỉ có một alert heuristic.

Mỗi giả thuyết nên gồm:

- Hypothesis ID và câu hỏi cụ thể.
- Phạm vi đối tượng: workflow, runner, identity, artifact hoặc service.
- Bằng chứng hỗ trợ và nguồn tham chiếu.
- Bằng chứng phản biện hoặc giới hạn dữ liệu.
- Kiểm tra đã thực hiện, người thực hiện và thời điểm.
- Kết quả: supported, rejected, inconclusive hoặc pending.
- Mức confidence và lý do.
- Next action, owner và deadline.

Ví dụ: “Workflow PR đã sử dụng production role” cần được kiểm tra bằng event/ref, OIDC claims, STS/session audit và trust policy tại thời điểm chạy. Việc workflow khai báo `id-token: write` chỉ chứng minh job có khả năng yêu cầu token; nó chưa chứng minh token đã được exchange thành role production.

Khi loại trừ một giả thuyết, ghi phương pháp và nguồn đã kiểm tra. “Không thấy log” không đủ để kết luận không xảy ra nếu retention hoặc audit coverage có khoảng trống.

## 6. Evidence register và liên kết đến nguồn gốc

Evidence register là danh mục các bằng chứng được dùng trong điều tra và quyết định. Nó giúp người khác xác định evidence nằm ở đâu, ai thu thập, có bị biến đổi không và có thể truy xuất bằng quyền nào.

Các trường nên có:

- Evidence ID, loại dữ liệu và mô tả.
- Incident ID và hypothesis/decision liên quan.
- Source system, tenant/project/repository và object ID.
- Event time, collection time và timezone.
- Người/service thu thập và phương pháp export.
- File/reference URI trong evidence vault.
- Checksum/hash của bản export và thuật toán.
- Classification, access group và retention/hold status.
- Chain-of-custody events và mọi bản dẫn xuất/redaction.
- Trạng thái xác minh nguồn và tính toàn vẹn.

Không đính kèm token, private key, password hoặc secret dạng rõ. Nếu log có secret, giới hạn quyền truy cập bản gốc theo quy trình, tạo bản redacted riêng và ghi liên kết đến bản gốc. Hash của file export giúp phát hiện thay đổi sau thu thập nhưng không tự chứng minh nguồn log là xác thực; cần xác minh nguồn và collector.

## 7. Ghi decision log cho mọi quyết định có tác động

Decision log giúp tái dựng vì sao nhóm chọn một hành động và ai chịu trách nhiệm. Các quyết định quan trọng gồm freeze release, revoke identity, quarantine artifact, cô lập runner, pause deployment, rollback và gỡ freeze.

Mỗi decision record nên ghi:

- Decision ID và thời điểm.
- Người đề xuất, người quyết định và approver.
- Bối cảnh, evidence reference và giả định.
- Các lựa chọn đã cân nhắc và lý do chọn.
- Phạm vi tác động và hệ thống bị ảnh hưởng.
- Hành động cụ thể, owner thực hiện và thời hạn.
- Rủi ro còn lại, biện pháp bù trừ và điều kiện đảo ngược.
- Kết quả xác minh sau khi thực hiện.

Không sửa mất quyết định cũ khi thay đổi hướng xử lý. Tạo decision mới tham chiếu quyết định trước, giải thích điều gì đã thay đổi và ai phê duyệt. Nếu một hành động được thực hiện khẩn cấp trước approval do policy cho phép, ghi rõ căn cứ khẩn cấp và thời hạn hậu kiểm.

## 8. Action tracker với owner và trạng thái rõ ràng

Action tracker biến quyết định thành công việc có thể theo dõi. Mỗi action cần một owner chịu trách nhiệm hoàn tất; nhiều người có thể hỗ trợ nhưng không nên có nhiều owner chính không rõ ràng.

Các trường cần có:

- Action ID, mô tả và incident ID.
- Priority/severity và phạm vi.
- Owner chính, người hỗ trợ và approver nếu cần.
- Created time, due time và next update.
- Dependency/blocker.
- Status: pending, in_progress, blocked, completed hoặc cancelled.
- Bằng chứng hoàn tất và người xác minh.
- Điều kiện đóng action.

Ví dụ action:

| Action | Owner | Trạng thái | Điều kiện hoàn tất |
|---|---|---|---|
| Freeze release workflow bị ảnh hưởng | CI Platform Owner | Completed | Admin audit xác nhận queue/trigger bị chặn |
| Revoke deploy session có rủi ro | IAM Owner | In progress | Provider xác nhận revoke; audit không còn session hoạt động |
| Quarantine artifact digest | Registry Owner | Pending | Digest bị chặn promotion và consumer inventory được cập nhật |
| Tạo runner image sạch | Runner Owner | Blocked | Image digest được review và smoke test đạt |

Trạng thái `completed` cần evidence, không chỉ lời xác nhận trong chat. Nếu action bị thay thế hoặc không còn cần thiết, đánh dấu cancelled kèm lý do; không xóa lịch sử.

## 9. Tài liệu hóa phạm vi và dependency của pipeline

Scope cần liên kết các lớp source-to-deploy. Một sự cố action có thể ảnh hưởng nhiều repository; một signer dùng chung có thể ảnh hưởng nhiều artifact; một cache có thể được nhiều workflow đọc.

Ghi các định danh:

- Repository ID, commit SHA, PR/ref và workflow revision.
- Workflow run ID, attempt, job ID, action/reusable workflow SHA.
- Runner ID/group/image digest và job assignment.
- Principal, OIDC issuer/audience/subject, role/session/key ID.
- Cache key, writer/reader run, namespace và trust level.
- Package coordinates, registry URI, artifact ID và digest.
- SBOM/provenance/signature/test/scan evidence reference.
- Service, environment, cluster/account, namespace và deployed digest.

Ghi cả quan hệ đã xác nhận và quan hệ giả định. Nếu một artifact được repackage, giữ liên kết input digest và output digest. Nếu tag bị di chuyển, ghi digest tại thời điểm publish và digest hiện tại như hai trạng thái riêng.

## 10. Tài liệu hóa containment đang có hiệu lực

Người trực tiếp theo cần biết pipeline đang bị chặn ở đâu và hành động nào không được thực hiện. Ghi rõ trạng thái hiện tại, không chỉ ghi “đã freeze”.

Với mỗi containment control, ghi:

- Control ID và loại: release freeze, queue pause, identity revoke, runner isolation, artifact quarantine hoặc deployment pause.
- Scope: repository, workflow, ref, runner pool, principal, digest, service hoặc environment.
- Người yêu cầu, người phê duyệt và người thực hiện.
- Thời điểm kích hoạt và nguồn audit xác nhận.
- Tác động dự kiến và dịch vụ/release hợp lệ bị ảnh hưởng.
- Cách kiểm tra control vẫn có hiệu lực.
- Owner duy trì, thời điểm review và điều kiện gỡ.

Không ghi trạng thái `active` chỉ vì yêu cầu đã được gửi. Xác minh từ control plane thực tế. Nếu trạng thái chưa rõ, ghi `pending_verification` hoặc `unknown` và escalation. Không để freeze tự hết hạn rồi tự mở production release khi chưa có quyết định phục hồi.

## 11. Recovery record và tiêu chí phục hồi

Recovery record ghi lại vì sao pipeline hoặc một phần môi trường được phép hoạt động trở lại. Nó cần tham chiếu tiêu chí đã thống nhất, kết quả kiểm tra và người phê duyệt.

Các phần cần ghi:

- Root cause và phạm vi đã xử lý.
- Runner/workflow/toolchain được tái tạo hoặc xác minh.
- Credential/session/key đã revoke/rotate và trust policy mới.
- Source commit và workflow revision được phê duyệt.
- Artifact digest mới, SBOM, provenance và signature reference.
- Test/scan/policy evidence gắn với đúng digest/source snapshot.
- Environment approval, approver và release context.
- Deployment target, revision, runtime digest và health result.
- Freeze nào được gỡ, bởi ai, lúc nào và theo phạm vi nào.
- Monitoring tăng cường, owner và thời gian review.

Không ghi `recovered=true` nếu chỉ có một workflow run xanh. Cần xác minh cả identity, artifact integrity, security gate, deployment control và audit. Nếu một điều kiện chưa đạt, ghi rõ phạm vi vẫn bị chặn và lý do.

## 12. Runbook khôi phục phải có điều kiện vào/ra

Runbook là hướng dẫn thao tác có thể lặp lại. Mỗi bước cần nêu điều kiện bắt đầu, người thực hiện, lệnh hoặc thao tác được phê duyệt, kết quả mong đợi, cách xác minh và cách quay lại nếu thất bại.

Một runbook tốt bao gồm:

1. Mục đích và phạm vi áp dụng.
2. Điều kiện kích hoạt và điều kiện không áp dụng.
3. Vai trò, quyền cần có và approval.
4. Pre-check: incident state, freeze, backup/evidence và target identity.
5. Các bước thực hiện theo thứ tự.
6. Expected result và verification command/query.
7. Failure mode, stop condition và escalation.
8. Rollback/compensation plan nếu thao tác có thể đảo ngược.
9. Evidence cần lưu sau mỗi bước.
10. Exit criteria và người xác nhận.

Không đặt secret hoặc credential tĩnh trong runbook. Dùng secret manager reference và quy trình cấp quyền JIT. Lệnh destructive phải có phạm vi rõ, kiểm tra target trước khi thực hiện và yêu cầu approval phù hợp.

## 13. Bàn giao giữa các ca trực

Handoff phải giúp người tiếp nhận hiểu trạng thái ngay, biết việc gì cần làm trước và tránh lặp lại thao tác nguy hiểm. Bàn giao không chỉ là gửi link đến incident ticket.

Nội dung handoff tối thiểu:

- Incident ID, severity, status và thời điểm cập nhật.
- IC/technical lead hiện tại và người tiếp nhận.
- Tóm tắt tình hình và tác động đã xác nhận.
- Scope confirmed/suspected/unknown.
- Containment đang active, control ID và cách xác minh.
- Credential/session đã revoke, đang chờ hoặc cần theo dõi.
- Artifact digest bị quarantine và digest nào được phép dùng.
- Runner/workflow/repository nào bị cô lập hoặc freeze.
- Các quyết định gần nhất và approval còn hiệu lực.
- Action đang in progress/blocked, owner và deadline.
- Rủi ro/alert cần theo dõi ngay.
- Next checkpoint, escalation contact và điều kiện gọi IC.
- Link đến timeline, evidence register, decision log và recovery record.

Người bàn giao cần nêu rõ “việc không được làm” khi có rủi ro, ví dụ không gỡ freeze, không tái sử dụng cache hoặc không deploy digest chưa xác minh. Người nhận xác nhận đã hiểu trạng thái và quyền của mình. Nếu không thể liên hệ người nhận, ghi người tạm thời chịu trách nhiệm theo on-call policy.

## 14. Phân biệt trạng thái action, incident và evidence

Tránh dùng một trạng thái chung cho mọi đối tượng. Incident có thể đang contained trong khi một action còn pending; evidence có thể được thu thập nhưng chưa xác minh.

Ví dụ trạng thái:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Incident | triage | Đang xác minh tín hiệu và scope |
| Incident | contained | Hoạt động nguy hiểm đã bị giới hạn |
| Incident | eradication | Đang loại bỏ nguyên nhân/persistence |
| Incident | recovery | Đang kiểm tra và mở lại có kiểm soát |
| Incident | monitoring | Pipeline hoạt động lại với giám sát tăng cường |
| Action | blocked | Chờ dependency hoặc approval |
| Action | completed | Có evidence hoàn tất và verifier |
| Evidence | collected | Đã thu thập, chưa xác minh đầy đủ |
| Evidence | verified | Nguồn/integrity/context đã được kiểm tra |
| Evidence | redacted | Bản dẫn xuất đã che dữ liệu nhạy cảm |
| Evidence | held | Đang thuộc preservation/legal hold |
| Evidence | superseded | Có bản mới thay thế cho mục đích vận hành, bản cũ vẫn được lưu theo policy |

Không đánh dấu evidence `verified` chỉ vì file mở được. Cần xác minh nguồn, checksum, metadata và mối liên hệ với claim. Không đánh dấu action completed nếu chưa có kết quả kiểm tra độc lập khi policy yêu cầu.

## 15. Bảo vệ tài liệu và evidence khỏi sửa đổi trái phép

Incident record có thể chứa thông tin về lỗ hổng, credential metadata, topology nội bộ và hoạt động của nhân sự. Cần kiểm soát quyền truy cập và tính toàn vẹn.

Biện pháp:

- Lưu trong hệ thống được quản lý, có authentication, authorization và audit.
- Dùng role riêng cho IC, investigator, evidence custodian, approver và auditor.
- Giữ bản gốc read-only hoặc versioned; sửa đổi tạo version mới.
- Ghi actor, timestamp và nội dung thay đổi đối với decision/action/scope.
- Giới hạn export/download và chia sẻ ra ngoài nhóm incident.
- Mã hóa khi truyền/lưu theo baseline tổ chức.
- Không đưa secret, private key hoặc token vào tài liệu.
- Redact bản chia sẻ nhưng giữ reference đến bản gốc có kiểm soát.
- Áp dụng retention và legal hold theo incident/data class.
- Kiểm tra backup/restore và quyền truy cập khi incident kéo dài.

Không dùng một shared account để ghi decision log. Mỗi hành động cần gắn với principal cá nhân hoặc service identity có trách nhiệm. Nếu cần sửa lỗi ghi chép, thêm correction entry và giữ nội dung trước đó theo audit policy.

## 16. Quản lý thông tin nhạy cảm trong tài liệu

Tài liệu điều tra có thể vô tình trở thành nơi lưu secret thứ hai. Chỉ lưu dữ liệu cần thiết để xác định sự kiện và liên kết evidence.

Không ghi trực tiếp:

- Access token, refresh token, PAT, password hoặc session cookie.
- Private key, signing seed hoặc secret value.
- Nội dung secret manager hoặc toàn bộ environment dump.
- Dữ liệu cá nhân/khách hàng không cần cho điều tra.
- Source code proprietary hoặc artifact nhạy cảm nếu chỉ cần digest/reference.

Thay bằng principal ID, token/key ID, secret version ID, session ID, digest, evidence reference hoặc vault URI. Nếu secret đã xuất hiện trong log gốc, hạn chế quyền truy cập, đánh giá rotate/revoke và tạo bản redacted cho người không cần xem bản gốc. Không chỉnh sửa bản gốc mà không giữ provenance của bản dẫn xuất.

## 17. Mẫu incident handoff

Mẫu dưới đây có thể dùng cho bàn giao giữa người trực. Các placeholder phải được điền từ incident record; không dùng mẫu như nguồn quyết định authorization.

```markdown
# On-call Handoff — INC-<ID>

- Updated at: <RFC3339_TIMESTAMP>
- Severity / Status: <SEVERITY> / <STATUS>
- Outgoing IC: <NAME_OR_ID>
- Incoming IC: <NAME_OR_ID>
- Technical lead: <NAME_OR_ID>

## Current situation
<FACTUAL_SUMMARY_AND_CONFIRMED_IMPACT>

## Scope
- Confirmed: <REPOSITORIES_RUNNERS_IDENTITIES_DIGESTS_ENVIRONMENTS>
- Suspected: <ITEMS_AND_EVIDENCE>
- Unknown: <GAPS_AND_ASSIGNED_OWNERS>

## Active containment
- <CONTROL_ID>: <SCOPE_AND_VERIFICATION_REFERENCE>
- Do not: <PROHIBITED_ACTIONS_WHILE_HOLD_IS_ACTIVE>

## Key evidence
- Timeline: <REFERENCE>
- Evidence register: <REFERENCE>
- Decision log: <REFERENCE>
- Recovery record: <REFERENCE>

## Open actions
| Action | Owner | Status | Due / Next update |
|---|---|---|---|
| <ACTION> | <OWNER> | <STATUS> | <TIME> |

## Immediate watch items
- <ALERT_OR_RISK>
- <ESCALATION_TRIGGER>

## Next checkpoint
<TIME_AND_EXPECTED_UPDATE>
```

Không ghi credential vào handoff. Nếu cần chỉ dẫn truy cập evidence, cung cấp link và yêu cầu quyền theo incident role. Người nhận cần xác nhận đã tiếp nhận và biết ai có quyền gỡ freeze hoặc phê duyệt thao tác tiếp theo.

## 18. Mẫu evidence register

Mẫu YAML sau minh họa cách liên kết evidence với nguồn và chain of custody.

```yaml
incident_id: INC-<ID>
evidence:
  - evidence_id: EVD-001
    type: ci_workflow_log
    source_system: ci-platform
    object_ref:
      repository_id: <REPOSITORY_ID>
      run_id: <RUN_ID>
      job_id: <JOB_ID>
    event_time: <RFC3339_TIMESTAMP>
    collected_at: <RFC3339_TIMESTAMP>
    collected_by: <PRINCIPAL_ID>
    storage_ref: <CONTROLLED_EVIDENCE_URI>
    sha256: <EXPORT_CHECKSUM>
    classification: restricted
    state: verified
    related_claims:
      - <HYPOTHESIS_OR_DECISION_ID>
```

Các giá trị trong dấu ngoặc nhọn là placeholder. `storage_ref` phải trỏ đến kho được kiểm soát; checksum phải được tính trên bản export thực tế. Không ghi token hoặc secret value. Nếu evidence chưa xác minh, dùng trạng thái phù hợp như `collected` hoặc `pending_verification`.

## 19. Mẫu recovery approval

Quyết định khôi phục cần ghi rõ phạm vi và bằng chứng. Ví dụ:

```yaml
incident_id: INC-<ID>
recovery_request_id: REC-<ID>
scope:
  repository: <REPOSITORY_ID>
  service: <SERVICE_NAME>
  environment: staging
  artifact_digest: sha256:<APPROVED_DIGEST>
validation:
  source_commit: <REVIEWED_COMMIT_SHA>
  workflow_revision: <REVIEWED_WORKFLOW_SHA>
  runner_image_digest: sha256:<RUNNER_IMAGE_DIGEST>
  provenance_ref: <VERIFIED_ATTESTATION>
  sbom_ref: <SBOM_REFERENCE>
  required_gates: passed
  identity_policy: verified
approval:
  requested_by: <RECOVERY_OWNER>
  approved_by: <AUTHORIZED_APPROVER>
  approved_at: <RFC3339_TIMESTAMP>
decision:
  state: staged_restore_allowed
  freeze_scope_to_remove: <EXACT_SCOPE>
  monitoring_owner: <ON_CALL_OWNER>
```

Đây là cấu trúc minh họa. Approval thực tế phải được lưu trong hệ thống có xác thực, không dựa vào YAML do job tự tạo. `required_gates: passed` chỉ là tóm tắt; cần reference đến từng report có subject digest và policy context. Không gỡ freeze rộng hơn scope được phê duyệt.

## 20. Những lỗi tài liệu hóa và bàn giao thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi trao đổi trong chat | Mất quyết định, timeline và owner khi đổi ca | Đồng bộ vào incident record và decision log |
| Không phân biệt fact và hypothesis | Ca sau có thể hành động dựa trên kết luận chưa xác minh | Gắn confidence và evidence reference |
| Summary quá dài hoặc chỉ có kỹ thuật | Người nhận không biết trạng thái và ưu tiên | Tóm tắt scope, containment, risk và next actions |
| Không có evidence register | Khó tìm nguồn, kiểm tra integrity và custody | Gán evidence ID, source, hash và storage reference |
| Decision log không ghi approver | Không chứng minh được quyền quyết định | Ghi actor, authority, time và rationale |
| Action không có owner/deadline | Công việc bị bỏ quên hoặc trùng lặp | Một owner chính, trạng thái và điều kiện hoàn tất |
| Ghi `freeze active` nhưng không xác minh | Có thể release vẫn chạy ở control plane | Ghi audit reference và cách kiểm tra hiệu lực |
| Handoff chỉ gửi link ticket | Người nhận phải tự tìm thông tin quan trọng | Dùng handoff template với scope, hold và next checkpoint |
| Lưu secret trong tài liệu | Tạo thêm điểm rò rỉ | Dùng ID/reference, hạn chế quyền và rotate khi cần |
| Sửa đè lịch sử | Mất khả năng tái dựng quyết định | Versioning/correction entry và audit |
| Recovery approval chỉ dựa trên pipeline xanh | Bỏ sót identity, provenance và deployment checks | Dùng recovery record có tiêu chí và evidence đầy đủ |
| Không cập nhật sau khi scope thay đổi | Người trực tiếp theo dùng thông tin lỗi thời | Ghi updated time, owner và change summary |

## 21. Checklist hoàn thiện bộ tài liệu và handoff

- [ ] Incident summary có ID, severity, trạng thái, IC, scope và thời điểm cập nhật.
- [ ] Timeline có event time, source, object ID, timezone và confidence.
- [ ] Investigation notes phân biệt confirmed, suspected, unknown và ruled out.
- [ ] Evidence register có source, collector, timestamp, checksum, storage reference và custody.
- [ ] Decision log ghi rationale, approver, scope, impact và verification.
- [ ] Action tracker có owner, deadline, blocker, trạng thái và evidence hoàn tất.
- [ ] Scope liên kết source commit, workflow/run/job, runner, principal, cache, artifact digest và deployment.
- [ ] Containment record xác nhận freeze/revoke/quarantine/pause từ control plane thực tế.
- [ ] Recovery record tham chiếu runner/workflow sạch, credential, provenance, SBOM, gate và approval.
- [ ] Handoff note ghi người bàn giao/tiếp nhận, việc không được làm, risk và next checkpoint.
- [ ] Secret/token/private key không xuất hiện dạng rõ trong tài liệu hoặc bản chia sẻ.
- [ ] Quyền truy cập tài liệu và evidence theo incident role; thay đổi được audit.
- [ ] Retention/legal hold được áp dụng cho evidence liên quan.
- [ ] Mọi correction hoặc thay đổi scope giữ được lịch sử và người thực hiện.
- [ ] Người tiếp nhận xác nhận đã hiểu trạng thái, quyền và hành động tiếp theo.

## 22. Kết thúc incident và chuyển sang cải tiến

Khi pipeline đã được phục hồi, tài liệu cần ghi trạng thái cuối cùng và các vấn đề còn mở. Không đóng incident chỉ vì release queue đã được bật lại.

Trước khi đóng:

- Xác nhận containment đã được gỡ đúng scope và có approval.
- Xác nhận artifact/digest được phép phát hành và artifact nghi vấn vẫn bị quarantine nếu cần.
- Xác nhận runner, workflow, identity, registry và deployment control đã đạt tiêu chí.
- Ghi service/environment đã phục hồi, digest/revision đang chạy và kết quả health check.
- Ghi monitoring window, alert còn mở và người chịu trách nhiệm.
- Chuyển action remediation dài hạn sang backlog có owner/deadline.
- Bảo toàn evidence theo retention/legal hold policy.
- Tổ chức post-incident review và ghi root cause, impact, contributing factors.
- Cập nhật runbook, policy-as-code, alerting, permission và training dựa trên bài học.
- Ghi người phê duyệt đóng incident và thời điểm.

Nếu còn unknown hoặc remediation chưa hoàn tất, ghi rõ risk owner và ngày review. Có thể đóng phần response khẩn cấp nhưng vẫn giữ follow-up action mở; không mô tả incident là hoàn toàn khắc phục nếu kiểm soát quan trọng vẫn chưa được xác minh.

Tài liệu điều tra, khôi phục và bàn giao là một phần của kiểm soát bảo mật pipeline. Incident summary cho biết trạng thái, timeline và evidence register giúp kiểm chứng sự kiện, decision/action log giữ trách nhiệm, recovery record chứng minh điều kiện mở lại, còn handoff giúp ca trực tiếp theo tiếp tục mà không mất ngữ cảnh. Khi mọi thông tin gắn với ID, owner, thời điểm, nguồn và trạng thái xác minh, tổ chức có thể điều tra nhất quán, khôi phục có kiểm soát và chứng minh được vì sao pipeline được phép hoạt động trở lại.
