# Ưu tiên sửa nguyên nhân gốc thay vì tăng bước phê duyệt thủ công

Khi pipeline CI/CD gặp sự cố bảo mật hoặc liên tục phát hành không đạt yêu cầu, phản ứng dễ thấy là thêm một bước phê duyệt, yêu cầu thêm chữ ký hoặc chuyển thêm quyết định cho người vận hành. Cách làm này có thể hữu ích trong thời gian containment, nhưng nếu nguyên nhân nằm ở permission quá rộng, trust boundary không được enforce, artifact không được định danh bằng digest hoặc policy engine fail-open, thì thêm một người bấm nút chỉ tạo thêm thao tác mà không loại bỏ điều kiện gây lỗi.

Cải tiến hiệu quả bắt đầu bằng việc dựng lại điều gì đã xảy ra từ bằng chứng, xác định cơ chế cho phép sự cố xảy ra và kiểm tra vì sao các kiểm soát hiện tại không ngăn hoặc phát hiện được nó. Sau đó, tổ chức ưu tiên thay đổi thiết kế, cấu hình và automation để loại bỏ nguyên nhân hoặc giảm khả năng tái diễn. Phê duyệt thủ công vẫn có vai trò với quyết định rủi ro, thay đổi đặc quyền cao và ngoại lệ có giới hạn; nó không nên thay thế các kiểm soát có thể enforce tự động và lặp lại nhất quán.

Bài học này hướng dẫn ưu tiên remediation theo nguyên nhân gốc trong bảo mật pipeline. Nội dung bao gồm phân biệt triệu chứng với nguyên nhân, thu thập evidence, phân tích causal chain, đánh giá chất lượng control, chọn giải pháp kỹ thuật, xác định khi nào cần approval, triển khai thay đổi an toàn và đo kết quả. Mục tiêu là giảm rủi ro thực tế, giảm lỗi lặp lại và làm cho đường phát hành an toàn trở thành hành vi mặc định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt symptom, trigger, contributing factor, root cause và control gap.
- Dùng bằng chứng để dựng causal chain cho sự cố hoặc finding trong CI/CD.
- Phân tích nguyên nhân ở cấp kiến trúc, policy, identity, runner, artifact và vận hành.
- Nhận diện khi nào thêm approval thủ công chỉ xử lý triệu chứng.
- Ưu tiên giải pháp loại bỏ điều kiện gây lỗi và enforce ở trust boundary.
- Chuyển finding thành remediation có owner, acceptance criteria và test.
- Kết hợp automation với review độc lập cho các quyết định rủi ro cao.
- Triển khai thay đổi theo giai đoạn, quan sát drift và có phương án rollback.
- Đo hiệu quả bằng outcome và leading indicator thay vì số bước kiểm duyệt.
- Cập nhật threat model, policy, runbook và inventory sau cải tiến.

## 1. Vì sao thêm phê duyệt không tự động làm pipeline an toàn hơn

### Phê duyệt chỉ là một quyết định, không phải một ranh giới kỹ thuật

Một approval có thể xác nhận rằng một người có thẩm quyền đã xem xét một thay đổi. Tuy nhiên, nếu hệ thống không khóa nội dung được duyệt, không kiểm tra quyền của executor hoặc không xác minh trạng thái hiện tại, approval có thể không kiểm soát được hành động thực tế.

Ví dụ:

- Người duyệt xem manifest A nhưng pipeline apply manifest B sau khi file values thay đổi.
- Approver chấp thuận image tag nhưng registry tag đã trỏ sang digest khác.
- Một reviewer xác nhận workflow nhưng pull request mới được push sau review và approval vẫn còn.
- Release manager bấm approve nhưng runner vẫn giữ credential có quyền deploy ngoài scope.
- Một waiver được cấp nhưng không có expiry enforcement nên tồn tại vô thời hạn.
- Một scanner bị lỗi nhưng job tiếp tục pass; thêm người duyệt cuối pipeline không bảo đảm scanner đã chạy.

Trong các tình huống này, vấn đề nằm ở binding, enforcement, identity hoặc evidence. Thêm approval mà không sửa các điều kiện đó không bảo đảm hành động được kiểm soát.

### Chi phí và rủi ro của manual gate

Mỗi bước thủ công tạo thêm thời gian chờ, context switching và phụ thuộc vào người trực. Nếu yêu cầu approval xuất hiện quá thường xuyên, reviewer có thể phê duyệt theo thói quen mà không đọc evidence. Khi pipeline có nhiều exception nhỏ, người duyệt dễ bị quá tải và các quyết định quan trọng bị lẫn với yêu cầu thông thường.

Manual gate còn có thể tạo ra:

- Queue dài và release delay.
- Nhiều lần approve cùng một nội dung.
- Quyết định không nhất quán giữa team hoặc ca trực.
- Bypass ngoài quy trình khi deadline gấp.
- Trách nhiệm mơ hồ giữa người approve và người thực thi.
- Audit record có tên người duyệt nhưng thiếu subject, scope và policy.
- False confidence rằng có người xem xét đồng nghĩa với rủi ro đã được giảm.

Đây không phải lý do loại bỏ mọi approval. Đây là lý do chỉ dùng approval khi có quyết định cần judgment hoặc risk authority, đồng thời tự động hóa các kiểm tra có thể xác định bằng policy.

### Khi manual approval thực sự cần thiết

Approval của con người phù hợp khi:

- Có residual risk cần risk owner chấp nhận.
- Thay đổi ảnh hưởng trust root, production IAM hoặc signing authority.
- Hành động khó đảo ngược hoặc có tác động nghiệp vụ lớn.
- Có exception tạm thời và cần người có authority đánh giá compensating control.
- Bằng chứng có yếu tố định tính chưa thể đánh giá tự động.
- Thay đổi nằm ngoài baseline đã được phê duyệt.

Ngay cả khi cần approval, hệ thống vẫn phải bind approval với payload, kiểm tra authority và expiry, giới hạn executor và lưu audit. Approval là một phần của control chain, không thay thế phần còn lại.

## 2. Phân biệt triệu chứng, trigger và nguyên nhân gốc

### Các khái niệm cần tách biệt

- **Symptom:** điều quan sát được, ví dụ release bị chặn hoặc artifact sai được deploy.
- **Trigger:** sự kiện khởi phát, ví dụ tag registry bị di chuyển.
- **Contributing factor:** điều kiện làm sự cố dễ xảy ra hoặc tăng tác động, ví dụ quyền overwrite rộng.
- **Root cause:** điều kiện nền tảng trong thiết kế hoặc vận hành cho phép chuỗi sự kiện dẫn đến kết quả.
- **Control gap:** kiểm soát thiếu, sai vị trí, không hoạt động hoặc không có bằng chứng.
- **Detection gap:** tín hiệu cần thiết không được ghi nhận, cảnh báo hoặc xử lý đúng lúc.
- **Recovery gap:** tổ chức không thể khôi phục trạng thái tin cậy hoặc xác định phạm vi ảnh hưởng.

Không phải mọi incident đều có một root cause duy nhất. Có thể có nhiều nguyên nhân cùng cần được xử lý. Cần tránh chọn một nguyên nhân quá gần với hành động cuối cùng chỉ để đóng báo cáo nhanh.

### Ví dụ chuỗi nguyên nhân

Giả sử pipeline deploy artifact không được phê duyệt:

1. Registry cho phép một tag release bị ghi đè.
2. Scan report tham chiếu digest A.
3. Deployment manifest tham chiếu tag mutable.
4. Sau scan, tag được chuyển sang digest B.
5. Deployment controller kéo digest B.
6. Deployment gate chỉ kiểm tra tag/version và approval ID.
7. Audit chỉ ghi package version, không ghi runtime digest.

Triệu chứng là artifact không được phê duyệt đã chạy. Trigger là tag movement. Các nguyên nhân và control gap gồm immutable policy thiếu, digest không được bind xuyên các chặng, gate kiểm tra sai subject và audit thiếu dữ liệu. Thêm một bước manager approval không giải quyết các cơ chế này. Remediation phù hợp là pin digest, chặn overwrite, kiểm tra digest tại promotion/deploy và lưu runtime digest.

### Không nhầm hành vi cá nhân với nguyên nhân hệ thống

Câu kết luận như “operator quên kiểm tra tag” không giải thích tại sao hệ thống cho phép deploy mà không kiểm tra digest. Cần hỏi:

- Vì sao người vận hành phải nhớ kiểm tra bằng tay?
- Vì sao deployment API không tự xác minh subject?
- Vì sao giao diện không hiển thị digest được scan và digest sắp deploy?
- Vì sao role của operator cho phép bỏ qua gate?
- Vì sao test không bao phủ tag movement?
- Vì sao audit không đủ dữ liệu để phát hiện?

Phân tích phải giúp thay đổi thiết kế hoặc quy trình để giảm khả năng lỗi lặp lại, không chỉ nhắc nhở nhân viên cẩn thận hơn.

## 3. Thu thập evidence trước khi chọn remediation

### Dựng lại chuỗi sự kiện

Thu thập dữ liệu từ các hệ thống độc lập:

- Source control: commit, pull request, reviewer, branch rule và workflow revision.
- CI orchestrator: run/job ID, trigger, runner assignment, token issuance và gate result.
- Runner: image digest, job execution, workspace/cache metadata và network event.
- IAM: principal, role, trust condition, token issuance, permission change và revocation.
- Secret manager: secret reference, consumer, access event và rotation.
- Registry: push/pull, digest, tag movement, overwrite và delete.
- Scanner/verifier: subject digest, tool version, database version và decision.
- Approval service: approver, authority, payload digest, expiry và revocation.
- Deployment platform: plan digest, target, executor, actual resource diff và runtime digest.
- Audit/observability: correlation ID, timestamp, alert và incident timeline.

Chuẩn hóa timestamp về UTC, giữ timestamp gốc và ghi nhận clock skew nếu biết. Liên kết event bằng run ID, job ID, request ID, artifact digest và execution ID.

### Đánh dấu độ tin cậy và khoảng trống

Mỗi finding cần ghi rõ:

- Confirmed: có evidence trực tiếp và nguồn rõ.
- Strongly supported: nhiều nguồn độc lập phù hợp.
- Possible: giả thuyết phù hợp nhưng chưa đủ xác nhận.
- Unknown: thiếu log hoặc coverage.
- Disproven: evidence đáng tin cậy bác bỏ giả thuyết.

Không diễn giải việc không có log thành bằng chứng rằng hành động không xảy ra. Ghi rõ retention, nguồn không khả dụng và khoảng thời gian không quan sát được.

### Tách fact khỏi interpretation

Một bảng hữu ích:

| Fact có bằng chứng | Interpretation | Điều cần xác minh |
|---|---|---|
| Tag trỏ sang digest B sau scan | Artifact có thể bị thay | Ai/identity nào thay tag? |
| Deployment record không có digest | Không thể đối chiếu runtime | Có nguồn runtime inventory khác không? |
| Job có token write | Job có khả năng publish | Token được dùng vào resource nào? |
| Gate ghi pass | Policy engine trả pass | Evidence subject có khớp artifact không? |
| Waiver không có expiry | Exception có thể tồn tại lâu dài | Có control ngoài hệ thống để thu hồi không? |

Remediation nên dựa trên fact đã xác nhận và risk của unknown, không dựa trên giả định chưa kiểm tra.

## 4. Phân tích causal chain có hệ thống

### Dùng 5 Whys đúng cách

5 Whys giúp truy tìm các điều kiện nền tảng, nhưng không phải bài tập buộc phải có đúng năm câu hỏi. Mỗi câu trả lời phải dựa trên evidence.

Ví dụ:

- Vì sao release dùng artifact khác với artifact đã scan? Vì deployment kéo tag mutable.
- Vì sao deployment dùng tag? Vì manifest được tạo theo version string.
- Vì sao không dùng digest? Vì pipeline không truyền digest từ build sang deployment.
- Vì sao không có kiểm tra digest? Vì deployment API chỉ kiểm tra release approval ID.
- Vì sao API không enforce? Vì security requirement không quy định artifact identity phải được bind ở deployment boundary.

Nguyên nhân cần xử lý có thể là thiếu requirement, thiếu enforcement và thiếu test. Việc “nhắc team dùng digest” không đủ nếu hệ thống vẫn chấp nhận tag.

### Dùng fault tree hoặc causal graph khi có nhiều nhánh

Một incident có thể cần đồng thời:

- Job chạy mã không tin cậy.
- Job nhận credential có quyền ghi artifact.
- Runner state bị chia sẻ.
- Artifact được promote mà không kiểm tra provenance.

Có thể biểu diễn các điều kiện bằng AND/OR để tìm các đường đủ dẫn đến tác động. Cần kiểm tra cả đường thay thế và control có thể bị bypass.

### Phân tích control failure

Với từng control, phân loại:

| Loại gap | Mô tả | Ví dụ |
|---|---|---|
| Design | Control không bao phủ threat | Gate không bind digest |
| Placement | Control đặt sai trust boundary | Chỉ scan ở CI, không verify ở deploy |
| Implementation | Control có trong thiết kế nhưng không được triển khai | Workflow không gọi verifier |
| Configuration | Rule được cấu hình quá rộng | OIDC subject wildcard |
| Operation | Control không chạy hoặc lỗi bị coi là pass | Scanner timeout vẫn pass |
| Coverage | Có đường khác bỏ qua control | CLI deploy trực tiếp |
| Evidence | Không chứng minh được control đã chạy | Log thiếu subject digest |
| Ownership | Không có owner xử lý drift | Policy stale không ai review |
| Recovery | Không thu hồi hoặc phục hồi tin cậy | Token còn hiệu lực sau incident |

### Tìm điều kiện tiềm ẩn

Ngoài lỗi trực tiếp, xem xét:

- Incentive và deadline tạo áp lực bypass.
- Quy trình có quá nhiều false positive.
- Công cụ không có API hoặc automation phù hợp.
- Permission được cấp theo team thay vì job.
- Shared service không có owner rõ.
- Test chỉ kiểm tra happy path.
- Audit không liên kết source, artifact và deployment.
- Exception được gia hạn tự động.
- Runbook yêu cầu thao tác thủ công không khả thi khi incident.

Điều kiện tiềm ẩn thường giải thích vì sao cùng một kiểu lỗi tái diễn ở nhiều repository.

## 5. Chọn remediation theo khả năng loại bỏ nguyên nhân

### Thứ tự ưu tiên giải pháp

Ưu tiên các thay đổi theo khả năng loại bỏ hoặc ngăn điều kiện gây lỗi:

1. Loại bỏ capability không cần thiết.
2. Giới hạn quyền và tách trust boundary.
3. Enforce policy tại nơi side effect xảy ra.
4. Tự động xác minh input và evidence.
5. Cải thiện observability và detection.
6. Chuẩn hóa quy trình và runbook.
7. Thêm review/approval thủ công khi còn judgment hoặc residual risk.

Đây là thứ tự để đánh giá lựa chọn, không phải quy tắc máy móc. Một incident có thể cần containment và manual approval tạm thời trong khi remediation kỹ thuật đang được xây dựng.

### Loại bỏ capability

Ví dụ:

- Xóa quyền deploy khỏi build job.
- Bỏ credential dài hạn và dùng workload identity ngắn hạn.
- Loại bỏ persistent runner cho job từ fork.
- Chặn overwrite release artifact.
- Bỏ đường deploy trực tiếp không qua gate.
- Xóa integration không còn consumer.
- Bỏ quyền admin khỏi publisher identity.

Loại bỏ capability thường giảm attack surface mạnh hơn việc yêu cầu người vận hành xác nhận rằng họ sẽ không sử dụng nó.

### Enforce ở trust boundary

Đặt control nơi hệ thống chuyển từ một trust context sang context khác:

- SCM enforce review và protected branch.
- CI control plane xác minh workflow/ref và permission.
- Credential broker xác minh identity claim, audience và scope.
- Registry enforce immutable digest và publisher policy.
- Signing service xác minh builder/provenance.
- Promotion service kiểm tra candidate và approval.
- Deployment API/admission controller kiểm tra artifact/config digest, scope và policy.
- Runtime monitor kiểm tra actual state và drift.

Một job trong workflow không thể là nguồn duy nhất quyết định rằng chính job đó đã đạt policy.

### Tự động hóa điều có thể kiểm chứng

Các kiểm tra xác định được nên tự động:

- Digest match.
- Signature/provenance verification.
- Required scan presence và subject match.
- Expiry/revocation.
- Approver authority.
- Resource scope.
- Policy version compatibility.
- Token audience/subject.
- Immutable artifact state.
- Runner image baseline.
- Required audit fields.

Con người nên tập trung vào risk judgment, exception rationale và trade-off nghiệp vụ.

## 6. Chẩn đoán các vấn đề phổ biến trong CI/CD

### Secret bị lộ

Triệu chứng: secret xuất hiện trong log, workspace hoặc job chưa tin cậy.

Câu hỏi nguyên nhân:

- Secret có được đưa vào job không cần nó?
- Token có scope quá rộng hoặc TTL quá dài?
- Fork/pull request có thể truy cập secret không?
- Log redaction có đầy đủ không?
- Runner/workspace có được tái sử dụng?
- Có workload identity thay thế được không?

Remediation gốc:

- Bỏ secret khỏi job không cần thiết.
- Dùng workload identity theo job/ref/audience.
- Giới hạn token TTL và resource scope.
- Tách runner trust tier.
- Enforce secret access tại broker.
- Test negative cho fork và untrusted branch.
- Bổ sung audit và revocation test.

Thêm approval cho mỗi lần secret được đọc thường không xử lý được quyền quá rộng hoặc lộ secret trong log.

### Runner bị tái sử dụng giữa trust tier

Triệu chứng: job release đọc được file hoặc cache từ job trước.

Nguyên nhân có thể là persistent runner, workspace không sạch, cache namespace dùng chung hoặc cleanup không được xác minh.

Remediation gốc:

- Tách pool theo trust tier.
- Dùng ephemeral runner cho workload nhạy cảm.
- Hủy workspace và credential sau job.
- Tách cache namespace và kiểm tra provenance.
- Enforce scheduling policy ngoài workflow.
- Test cross-job residue và cache poisoning.

### Gate tạo false positive hoặc false negative

Triệu chứng: team liên tục xin waiver hoặc finding quan trọng không bị chặn.

Điều tra:

- Rule có đúng asset/context không?
- Scanner database/tool version có phù hợp?
- Evidence có gắn đúng digest không?
- Severity mapping có nhất quán?
- Gate có fail-open khi scanner lỗi?
- Có đường deploy ngoài gate?
- Finding có owner và SLA xử lý?

Remediation:

- Sửa rule và test corpus.
- Chuẩn hóa policy version.
- Định nghĩa fail behavior.
- Thêm verifier tại deployment boundary.
- Tối ưu tín hiệu để giảm noise có kiểm soát.
- Đặt waiver theo finding/digest/expiry.
- Theo dõi false positive/negative bằng review mẫu.

Tăng số approver khi scanner noise cao chỉ chuyển tải công việc sang con người.

### Approval bị tái sử dụng

Triệu chứng: một approval hợp lệ cho payload cũ được dùng cho config mới.

Remediation:

- Canonicalize payload.
- Bind digest, scope, environment và action.
- Invalidate khi material input thay đổi.
- Kiểm tra expiry/revocation ngay trước side effect.
- Dùng nonce/operation ID và chống replay.
- Test mutation giữa approval và execution.

### Artifact provenance không đầy đủ

Triệu chứng: không chứng minh được artifact được build từ source/workflow đáng tin.

Remediation:

- Chuẩn hóa builder identity và provenance format.
- Tạo attestation trong build service đáng tin.
- Bind source/materials và artifact digest.
- Verify tại promotion và deployment.
- Lưu signer trust và policy version.
- Chặn release khi evidence thiếu hoặc subject mismatch.

Không yêu cầu người release manager ký xác nhận thay cho provenance kỹ thuật.

## 7. Chuyển finding thành remediation có thể kiểm chứng

### Viết finding theo cấu trúc

Mỗi finding cần:

- ID và ngày phát hiện.
- Tài sản, service và trust boundary.
- Threat/scenario.
- Evidence và confidence.
- Symptom và impact.
- Trigger và causal chain.
- Root cause/contributing factors.
- Control gap.
- Existing compensating controls.
- Remediation options.
- Residual risk.
- Owner và target date.

Tránh mô tả chung như “cần tăng cường bảo mật pipeline”. Mô tả cần đủ cụ thể để một reviewer biết thay đổi nào sẽ đóng finding.

### Acceptance criteria phải mô tả hành vi

Không dùng tiêu chí như “đã cập nhật policy” hoặc “đã thêm approval”. Dùng hành vi quan sát được:

- Job từ fork không thể nhận release identity.
- Registry từ chối overwrite release digest.
- Deployment API từ chối manifest có digest khác approval.
- Scanner timeout làm required gate chuyển BLOCKED.
- Token hết hạn không thể thực hiện publish/deploy.
- Runner instance bị hủy sau job và không còn registration.
- Artifact không có provenance hợp lệ không được promote.
- Bypass event tạo alert và audit đầy đủ.

### Gắn test với root cause

Mỗi remediation cần ít nhất:

- Positive test: đường hợp lệ vẫn hoạt động.
- Negative test: hành vi nguy hiểm bị từ chối.
- Boundary test: điều kiện expiry/scope/digest được kiểm tra ở biên.
- Regression test: lỗi cũ không tái diễn.
- Operational test: cảnh báo, rollback và runbook hoạt động nếu phù hợp.

Không đóng finding chỉ vì unit test của hàm mới pass; cần xác minh enforcement ở hệ thống thực tế.

## 8. Khi nào cần approval thủ công

### Quyết định cần judgment

Manual approval phù hợp khi người duyệt phải cân nhắc:

- Impact nghiệp vụ và thời điểm triển khai.
- Residual risk chưa thể loại bỏ ngay.
- Exception có compensating control.
- Thay đổi trust root hoặc quyền production đặc biệt.
- Hành động khó đảo ngược.
- Yêu cầu pháp lý hoặc governance đòi hỏi người chịu trách nhiệm.

Approval phải nêu lý do và điều kiện. Không dùng approval như một bước xác nhận vô nghĩa mà reviewer không có đủ context.

### Những kiểm tra nên tự động

Không yêu cầu người duyệt xác nhận bằng mắt các điều kiện có thể tính được:

- Artifact digest có khớp không.
- Approval có hết hạn không.
- Approver có authority không.
- Target có nằm trong scope không.
- Scan/provenance evidence có subject đúng không.
- Token có đúng audience không.
- Runner image có baseline không.
- Policy version có tương thích không.
- Artifact có bị revoke/quarantine không.

### Thiết kế approval có chất lượng

Cung cấp cho approver:

- Payload digest và source revision.
- Artifact digest và provenance.
- Rendered diff/plan.
- Security gate summary và finding.
- Environment/resource scope.
- Risk statement và compensating control.
- Expiry, rollback và owner.
- Các thay đổi kể từ lần review trước.

Hệ thống phải reset approval khi payload material thay đổi. Approver không nên phải tìm evidence ở nhiều nơi hoặc tự suy ra nội dung sắp được triển khai.

## 9. Ưu tiên remediation theo rủi ro và hiệu quả

### Các yếu tố ưu tiên

Đánh giá:

- Severity và impact tiềm năng.
- Khả năng khai thác và exposure.
- Blast radius.
- Mức độ đặc quyền.
- Số pipeline/service dùng chung control.
- Độ chắc chắn của evidence.
- Khả năng loại bỏ root cause.
- Thời gian và dependency triển khai.
- Khả năng tạo regression hoặc availability impact.
- Khả năng rollback.

Một remediation platform dùng chung có thể giảm rủi ro cho nhiều service và đáng ưu tiên hơn một manual gate ở một repository.

### So sánh lựa chọn

| Lựa chọn | Rủi ro giảm được | Chi phí vận hành | Giới hạn |
|---|---|---|---|
| Thêm approval thủ công | Có thể tăng review cho một change | Cao và lặp lại | Không tự enforce payload/permission |
| Giới hạn permission | Giảm capability và blast radius | Trung bình ban đầu | Cần map quyền đúng |
| Enforce tại API/control plane | Chặn bypass ở điểm thực thi | Đầu tư kỹ thuật | Cần mọi đường đi qua boundary |
| Tự động verify digest/evidence | Giảm lỗi binding và stale evidence | Thấp sau khi chuẩn hóa | Phụ thuộc nguồn evidence |
| Tăng telemetry | Rút ngắn detection/investigation | Có chi phí lưu trữ | Không tự ngăn hành động |
| Tách runner/identity | Giảm cross-trust compromise | Có chi phí platform | Cần quản lý pool/capacity |

Chọn giải pháp theo nguyên nhân và bối cảnh. Có thể kết hợp nhiều lớp, nhưng cần nêu rõ lớp nào ngăn chặn, lớp nào phát hiện và lớp nào hỗ trợ recovery.

### Ưu tiên shared control

Các control dùng chung thường có đòn bẩy cao:

- Identity broker và permission templates.
- Runner isolation platform.
- Registry immutability.
- Provenance/signing service.
- Policy engine và deployment admission.
- Central audit/correlation.
- Standard reusable workflow có version và review.

Đầu tư shared control có thể giảm việc mỗi team tự xây một approval step khác nhau.

## 10. Triển khai remediation mà không tạo rủi ro mới

### Chia giai đoạn

1. Containment: giới hạn quyền hoặc tạm dừng đường rủi ro.
2. Design: xác định target state và acceptance criteria.
3. Test: kiểm tra positive, negative và failure mode.
4. Pilot: áp dụng cho một service/runner pool đại diện.
5. Rollout: mở rộng theo nhóm và theo dõi.
6. Verify: kiểm tra effective permission và behavior production.
7. Close: cập nhật finding, threat model, inventory và runbook.

Không rollout một policy thay đổi rộng khắp nếu chưa kiểm tra ảnh hưởng tới consumer và fallback.

### Canary và rollback

Với policy hoặc runner change:

- Chọn canary có workload đại diện.
- Đo baseline trước/sau.
- Theo dõi gate failure và false positive.
- Có rollback version rõ.
- Giữ audit cho cả thay đổi và rollback.
- Không rollback bằng cách tắt security control vĩnh viễn.
- Nếu rollback làm mở lại risk, cần compensating control và expiry.

### Quản lý compatibility

Thay đổi policy có thể ảnh hưởng workflow cũ. Cần:

- Xác định consumer và dependency.
- Version hóa policy/schema.
- Định nghĩa migration window.
- Kiểm tra exception có expiry.
- Thông báo owner.
- Theo dõi adoption.
- Chặn version cũ sau deadline nếu policy yêu cầu.

### Quan sát side effect

Sau rollout, kiểm tra:

- Build/release success rate.
- Gate pass/fail và reason.
- Token issuance/denial.
- Registry access và digest.
- Deployment outcome.
- Runner capacity và queue time.
- Alert quality.
- Bypass và exception count.

Nếu control mới chặn hành vi hợp lệ, điều tra rule và context; không vội tắt control mà không có risk review.

## 11. Quản lý action item và ownership

### Một finding có thể có nhiều action

Tách action theo control owner:

- Platform sửa runner isolation.
- IAM owner thu hẹp workload trust.
- Development pin dependency.
- Registry owner enforce immutability.
- Security cập nhật policy/test.
- Operations thêm runtime digest verification.
- Service owner theo dõi risk và deadline.

Mỗi action có owner, due date, dependency và evidence.

### Tránh action mơ hồ

| Action yếu | Action có thể xác minh |
|---|---|
| Nhắc team không dùng token rộng | Chuyển job sang workload identity với audience/resource scope và test negative |
| Thêm bước kiểm tra artifact | Deployment API so sánh runtime digest với approved digest |
| Tăng cường review workflow | Bắt buộc CODEOWNER và policy check ngoài workflow được sửa |
| Theo dõi runner tốt hơn | Ghi runner image digest/job assignment và alert instance không ephemeral |
| Cải thiện scan | Gate kiểm tra subject digest, tool status và freshness |
| Đào tạo về waiver | Policy engine tự từ chối waiver hết hạn/revoked |

Đào tạo có thể hỗ trợ nhưng không thay thế sửa thiết kế nếu lỗi có thể được ngăn bằng enforcement.

### Closure criteria

Chỉ đóng finding khi:

- Root cause đã được xử lý hoặc residual risk được chấp nhận đúng authority.
- Control đã được triển khai tại đúng boundary.
- Positive/negative tests pass.
- Effective permission đã được xác minh.
- Evidence được lưu và liên kết.
- Owner và runbook được cập nhật.
- Drift monitoring đã bật.
- Independent reviewer xác nhận nếu risk tier yêu cầu.

## 12. Đo hiệu quả cải tiến

### Đo outcome thay vì số bước

Các outcome hữu ích:

- Tỷ lệ incident/finding tái diễn cùng root cause.
- Số đường bypass còn tồn tại.
- Tỷ lệ artifact được deploy có digest/provenance hợp lệ.
- Tỷ lệ privileged identity có scope/TTL đúng.
- Tỷ lệ runner đáp ứng isolation baseline.
- Tỷ lệ exception hết hạn được chặn đúng lúc.
- Thời gian phát hiện và containment.
- Tỷ lệ remediation có test negative.
- Tỷ lệ audit record đủ dữ liệu để tái dựng.
- Số permission dư được loại bỏ.

Không coi số approval tăng hoặc số checklist hoàn thành là bằng chứng pipeline an toàn hơn.

### Leading indicators và lagging indicators

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Leading | Coverage digest verification | Bao nhiêu release path verify subject |
| Leading | Privileged identity review coverage | Bao nhiêu identity được access review |
| Leading | Negative test coverage | Bao nhiêu control có test từ chối |
| Leading | Expired exception enforcement | Waiver hết hạn có bị chặn |
| Leading | Drift detection latency | Thời gian phát hiện config lệch |
| Lagging | Repeat incident rate | Root cause có tái diễn |
| Lagging | Unauthorized deployment | Hành động ngoài approval |
| Lagging | Secret exposure incidents | Credential bị lộ |
| Lagging | Recovery time | Thời gian khôi phục tin cậy |
| Lagging | Release integrity incidents | Artifact/deployment mismatch |

Mỗi metric cần định nghĩa, nguồn dữ liệu, owner, baseline và chu kỳ review. Không so sánh các team nếu coverage hoặc cách tính khác nhau.

### Đo tác động phụ

Cải tiến có thể giảm risk nhưng tăng queue hoặc false positive. Theo dõi:

- Lead time và queue time.
- Build/release failure rate.
- Scanner false positive/negative.
- Manual override và waiver.
- Platform availability.
- Developer toil.
- Incident caused by control misconfiguration.

Mục tiêu là giảm rủi ro với chi phí vận hành hợp lý, không chuyển mọi lỗi sang quy trình approval thủ công.

## 13. Cập nhật threat model và policy sau remediation

### Threat model phải phản ánh control mới

Sau khi sửa root cause:

- Cập nhật asset/actor/trust boundary.
- Ghi abuse case cũ và đường đi đã bị loại bỏ.
- Thêm control mới và enforcement point.
- Ghi residual risk.
- Liên kết incident/finding và change ID.
- Ghi test chứng minh control.
- Đặt trigger review tiếp theo.

Không xóa threat chỉ vì đã thêm một control. Ghi trạng thái mitigated và điều kiện để đánh giá lại.

### Policy và standard

Nếu remediation có tính lặp lại, chuẩn hóa thành:

- Secure workflow template.
- Runner baseline.
- Workload identity policy.
- Artifact promotion policy.
- Approval schema.
- Evidence freshness rule.
- Deployment admission policy.
- Waiver lifecycle.
- Audit requirements.

Chuẩn hóa giúp các service áp dụng cùng baseline mà không phải tạo thêm approval thủ công cho mỗi repository.

### Feedback loop

Kết quả test, incident và audit phải quay lại backlog cải tiến. Nếu một control thất bại, cập nhật test corpus và threat model; nếu nhiều team cần cùng waiver, xem lại platform capability hoặc policy usability.

## 14. Ví dụ: giảm approval thủ công bằng cách sửa gốc permission

Một tổ chức có nhiều release workflow. Mỗi lần deploy, release manager phải approve yêu cầu truy cập cloud role. Điều tra cho thấy build job và deploy job dùng chung một service account có quyền rộng. Vì token có quyền production, pipeline yêu cầu người duyệt xác nhận mỗi lần.

### Phân tích nguyên nhân

- Build job chỉ cần đọc source và ghi candidate artifact.
- Deploy job cần quyền update một tập resource.
- Service account dùng chung có quyền rộng hơn cả hai nhu cầu.
- Approval không gắn resource scope hoặc digest.
- Runner giữ token trong thời gian dài.
- Audit không phân biệt build identity và deploy identity.

Thêm approver thứ hai không làm token hẹp hơn.

### Remediation gốc

1. Tách build identity và deploy identity.
2. Build identity chỉ đọc source và ghi candidate namespace.
3. Deploy identity chỉ được cấp qua broker sau khi gate/approval pass.
4. Credential có audience, resource scope và TTL ngắn.
5. Approval bind artifact digest, config digest, environment và action.
6. Deployment API enforce scope và digest.
7. Audit liên kết approver, executor và runtime digest.
8. Test negative xác nhận build identity không thể deploy.
9. Test expiry/revocation xác nhận token cũ không dùng lại được.

### Kết quả cần đo

- Số identity có quyền production giảm.
- Không còn build job nhận production token.
- Tỷ lệ deployment có digest binding đạt mục tiêu.
- Không tăng unauthorized deployment.
- Queue time do approval giảm nhưng required risk approval vẫn được giữ.
- Negative test chạy định kỳ và phát hiện regression.

Kết quả mong đợi là approval chỉ còn ở các quyết định thực sự cần judgment, còn quyền kỹ thuật được enforce tự động.

## 15. Ví dụ: giảm waiver lặp lại bằng cách sửa scanner noise

Một team thường xuyên xin waiver cho finding do scanner báo sai trên một nhóm package. Tổ chức định thêm một approver cấp cao cho mọi waiver.

### Phân tích nguyên nhân

- Scanner rule không phân biệt package vendored và package runtime.
- SBOM không đầy đủ nên scanner không xác định được component context.
- Finding trùng lặp qua nhiều image.
- Owner không có quy trình triage false positive.
- Waiver record không gắn finding ID và expiry.
- Gate không phân biệt scan unavailable với scan pass.

### Remediation gốc

- Cải thiện SBOM và component identification.
- Sửa rule/exception logic có version và review.
- Chuẩn hóa deduplication và ownership.
- Tạo waiver gắn finding, digest, rationale và expiry.
- Required scanner outage chuyển gate sang blocked.
- Thêm sample review để đo false positive/negative.
- Tự động đóng waiver khi artifact digest không còn được phát hành hoặc finding đã khắc phục, theo policy.

### Kết quả cần đo

- False positive rate giảm.
- Waiver lặp lại giảm.
- Finding có owner tăng.
- Scan evidence subject match tăng.
- Không tăng false negative hoặc release bypass.
- Thời gian triage giảm.

Thêm approver chỉ làm queue dài hơn nếu scanner noise vẫn giữ nguyên.

## 16. Mẫu root-cause analysis và remediation plan

### Mẫu finding

~~~yaml
finding:
  id: "FIND-0001"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  observed_symptom: "Deployment subject differs from approved artifact"
  trigger: "Registry tag moved after scan"
  evidence_refs:
    - "registry-audit"
    - "scan-attestation"
    - "deployment-record"
  confidence: "confirmed"
  causal_chain:
    - "Release tag allowed overwrite"
    - "Deployment referenced mutable tag"
    - "Gate checked version, not digest"
  root_causes:
    - "Artifact identity not bound across scan, promotion and deployment"
  contributing_factors:
    - "Registry audit did not alert on tag movement"
  control_gaps:
    - "No digest comparison at deployment boundary"
  impact:
    assets:
      - "release-artifact"
      - "production-workload"
    environments:
      - "production"
~~~

### Mẫu remediation

~~~yaml
remediation:
  finding_id: "FIND-0001"
  actions:
    - id: "ACT-001"
      owner: "registry-platform"
      change: "Enforce immutable release tags"
      acceptance_criteria:
        - "Overwrite attempt is rejected"
        - "Audit records denied attempt"
      tests:
        - "release-tag-overwrite-negative-test"
      due_date: "YYYY-MM-DD"
      status: "open"
    - id: "ACT-002"
      owner: "deployment-platform"
      change: "Require approved artifact digest"
      acceptance_criteria:
        - "Deployment digest equals approval subject"
        - "Digest mismatch blocks execution"
      tests:
        - "deployment-digest-mismatch-test"
      due_date: "YYYY-MM-DD"
      status: "open"
  residual_risk:
    owner: "authorized-risk-owner"
    review_date: "YYYY-MM-DD"
~~~

Mẫu chỉ minh họa cấu trúc. Thay ID, owner, date và evidence reference bằng dữ liệu thực tế; không ghi secret hoặc thông tin nhạy cảm không cần thiết.

## 17. Checklist lựa chọn remediation

- [ ] Symptom, trigger, contributing factor và root cause được tách.
- [ ] Causal chain có evidence và confidence.
- [ ] Control gap được phân loại theo design, placement, implementation, configuration, operation, coverage, evidence, ownership hoặc recovery.
- [ ] Đã kiểm tra các đường bypass và trust boundary.
- [ ] Remediation loại bỏ capability hoặc điều kiện gây lỗi khi có thể.
- [ ] Enforcement đặt tại nơi side effect xảy ra.
- [ ] Kiểm tra xác định được đã được tự động hóa.
- [ ] Manual approval chỉ còn cho judgment/risk acceptance cần thiết.
- [ ] Approval bind đúng payload, digest, scope và expiry.
- [ ] Action item có owner, due date, dependency và acceptance criteria.
- [ ] Positive, negative, boundary và regression tests được xác định.
- [ ] Rollout có canary, telemetry và rollback plan.
- [ ] Effective permission được xác minh sau thay đổi.
- [ ] Threat model, policy, inventory và runbook được cập nhật.
- [ ] Residual risk có owner và review date.

## 18. Checklist đánh giá hiệu quả sau triển khai

- [ ] Root cause đã được xử lý hoặc residual risk được chấp nhận đúng authority.
- [ ] Control hoạt động ở đúng trust boundary.
- [ ] Không còn đường thực thi thay thế bỏ qua control.
- [ ] Negative test chứng minh hành vi nguy hiểm bị từ chối.
- [ ] Positive test xác nhận workflow hợp lệ vẫn hoạt động.
- [ ] Token/identity chỉ có quyền cần thiết và có TTL phù hợp.
- [ ] Artifact/configuration digest được xác minh xuyên các chặng.
- [ ] Exception/waiver expiry và revocation được enforce.
- [ ] Audit đủ dữ liệu để tái dựng decision và execution.
- [ ] Alert và owner xử lý drift đã được xác định.
- [ ] Metrics có baseline, nguồn dữ liệu và owner.
- [ ] Không phát sinh false positive hoặc availability impact vượt ngưỡng.
- [ ] Finding không tái diễn trong thời gian quan sát phù hợp.
- [ ] Closure evidence được reviewer độc lập xác nhận khi cần.

Ưu tiên sửa nguyên nhân gốc thay vì tăng bước phê duyệt thủ công giúp pipeline an toàn hơn bằng cách thay đổi khả năng và hành vi của hệ thống. Bằng chứng và causal analysis chỉ ra điều kiện cho phép lỗi; remediation loại bỏ quyền hoặc đường đi không cần thiết, enforce policy tại trust boundary và tự động xác minh payload/evidence; approval của con người được giữ cho quyết định rủi ro cần judgment. Khi mỗi thay đổi có acceptance criteria, negative test, owner và outcome metric, tổ chức có thể chứng minh rủi ro đã giảm thay vì chỉ chứng minh quy trình có thêm bước kiểm duyệt.
