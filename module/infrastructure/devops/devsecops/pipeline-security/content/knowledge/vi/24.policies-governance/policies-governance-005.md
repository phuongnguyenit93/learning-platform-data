# Quản lý ngoại lệ có lý do, thời hạn và chủ sở hữu

Trong module `DEVSECOPS_PIPELINE_SECURITY`, baseline và policy xác định điều kiện tối thiểu để pipeline được build, ký, publish hoặc triển khai. Tuy nhiên, một số tình huống có thể chưa đáp ứng đầy đủ yêu cầu: scanner chưa hỗ trợ một định dạng, runner cũ đang chờ thay thế, một dependency chưa có bản vá tương thích hoặc release khẩn cấp cần một biện pháp kiểm soát tạm thời. Nếu xử lý các trường hợp này bằng cách bỏ qua gate, sửa workflow trực tiếp hoặc ghi chú trong ticket, tổ chức sẽ mất khả năng biết rủi ro nào đang được chấp nhận, ai chịu trách nhiệm và khi nào phải khắc phục.

Ngoại lệ chính sách (policy exception) là một quyết định có kiểm soát cho phép một đối tượng cụ thể tạm thời không đáp ứng một yêu cầu đã xác định. Ngoại lệ phải có lý do, phạm vi, đánh giá rủi ro, biện pháp bù trừ, người chịu trách nhiệm, người phê duyệt độc lập và thời hạn. Khi hết hạn hoặc điều kiện thay đổi, ngoại lệ phải được đóng, thu hồi hoặc đánh giá lại qua một quyết định mới.

Ngoại lệ không thay thế baseline và không tự cấp quyền cho pipeline. Nó chỉ cho phép sai lệch đã được mô tả trong phạm vi đã duyệt. Mọi điều kiện khác vẫn phải được thực thi. Ví dụ, một ngoại lệ cho phép tạm chấp nhận một finding SCA đã đánh giá không làm cho artifact được miễn xác minh digest, provenance, signer hoặc quyền deploy.

## 1. Khi nào cần ngoại lệ?

Ngoại lệ có thể cần thiết khi yêu cầu kiểm soát hiện tại chưa thể đáp ứng trong một phạm vi hẹp, có lý do xác đáng và có kế hoạch khắc phục. Một số trường hợp thường gặp:

- Scanner phát hiện false positive đã được xác minh, nhưng rule hoặc database chưa thể biểu diễn suppression an toàn.
- Dependency có lỗ hổng đã được đánh giá, nhưng chưa có bản vá tương thích với ứng dụng hoặc nền tảng.
- Runner hoặc toolchain cũ cần một giai đoạn chuyển đổi có kiểm soát.
- Một pipeline legacy chưa hỗ trợ provenance/SBOM theo chuẩn mới và đang trong kế hoạch migration.
- Một release cần xử lý incident, trong khi một bước kiểm soát không thiết yếu đang gặp sự cố kỹ thuật.
- Một service có đặc thù kiến trúc khiến một control cụ thể không áp dụng, nhưng cần chứng minh bằng risk assessment.

Không dùng ngoại lệ chỉ vì:

- Team không muốn sửa lỗi hoặc không có owner cho remediation.
- Gate làm chậm release nhưng chưa có đánh giá tác động.
- Một finding khó xử lý hoặc chưa được triage.
- Workflow chưa được cấu hình đúng hoặc thiếu evidence do lỗi triển khai.
- Người yêu cầu muốn dùng credential rộng hơn để tiện vận hành.
- Pipeline đã chạy thành công trước đây nên muốn giữ nguyên cách làm.

Trước khi tạo ngoại lệ, xem có thể khắc phục trực tiếp, thay đổi cấu hình an toàn, dùng scanner/tool tương thích, cô lập workload hoặc tách pipeline để giữ nguyên control hay không. Ngoại lệ là lựa chọn có điều kiện khi giải pháp khác chưa khả thi trong thời gian cần thiết.

## 2. Phân biệt ngoại lệ, false positive, risk acceptance và break-glass

Các khái niệm này có liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa | Yêu cầu quản trị |
|---|---|---|
| False positive | Công cụ báo finding nhưng bằng chứng cho thấy không phải vấn đề thực tế | Xác minh kỹ thuật, evidence, owner và quy tắc suppression có thể tái kiểm tra |
| Policy exception | Cho phép sai lệch cụ thể khỏi một control trong phạm vi và thời hạn xác định | Rationale, risk assessment, compensating controls, owner, approver và expiry |
| Risk acceptance | Người có thẩm quyền chấp nhận rủi ro còn lại sau đánh giá | Quyết định chính thức, scope, tác động, người chịu trách nhiệm và review date |
| Break-glass | Quy trình khẩn cấp để xử lý incident hoặc ngăn tác động nghiêm trọng | Kích hoạt có điều kiện, quyền tạm thời, audit tức thời và hậu kiểm |
| Waiver vĩnh viễn | Quyết định thay đổi baseline hoặc xác định control không áp dụng dài hạn | Cần thay đổi policy/baseline chính thức, review cấp phù hợp và không ngụy trang thành exception ngắn hạn |

False positive cần bằng chứng cho thấy finding không áp dụng; nó không phải cách chấp nhận một lỗ hổng có thật. Risk acceptance ghi nhận ai chấp nhận rủi ro còn lại. Exception mô tả chính xác control nào được nới hoặc thay thế. Break-glass là cơ chế ứng phó khẩn cấp và không được dùng để né quy trình thông thường.

Nếu một control thực sự không áp dụng cho kiến trúc, hãy xem xét thay đổi baseline hoặc tạo trạng thái `NOT_APPLICABLE` có lý do và phê duyệt phù hợp. Không gia hạn exception vô thời hạn để che một thiết kế không còn phù hợp.

## 3. Những kiểm soát không nên miễn trừ tùy tiện

Một số yêu cầu bảo vệ trust boundary và tính toàn vẹn của release. Tổ chức cần xác định rõ nhóm control không thể được miễn qua quy trình exception thông thường. Ví dụ:

- Không chuyển secret production cho pipeline chạy mã từ pull request/fork chưa tin cậy.
- Không dùng artifact không xác định digest làm đầu vào cho production deployment.
- Không bỏ xác minh danh tính của caller hoặc nguồn của credential.
- Không cho phép pipeline không được phép sửa policy, audit log hoặc trust root.
- Không chấp nhận chữ ký/provenance sai hoặc signer đã bị thu hồi.
- Không thực thi script tùy ý từ artifact không tin cậy trong job có quyền production.
- Không ghi giá trị secret, private key hoặc bearer token vào log/evidence.

Danh sách non-waivable phải được security governance phê duyệt và gắn với policy engine. Nếu incident buộc phải xử lý ngoài quy trình, dùng quy trình break-glass riêng, ghi rõ authority, phạm vi và hậu kiểm; không tạo exception thông thường để hợp thức hóa việc bỏ qua trust verification.

## 4. Nguyên tắc thiết kế một ngoại lệ an toàn

Một ngoại lệ hợp lệ cần đáp ứng đồng thời các nguyên tắc:

1. **Cụ thể:** xác định một control, pipeline, job, repository, artifact, environment hoặc resource rõ ràng.
2. **Có lý do:** giải thích vì sao control chưa thể đáp ứng và bằng chứng hỗ trợ.
3. **Có đánh giá:** mô tả likelihood, impact, exposure và rủi ro còn lại.
4. **Có bù trừ:** áp dụng biện pháp thay thế giảm rủi ro trong thời gian ngoại lệ.
5. **Có owner:** một người hoặc nhóm chịu trách nhiệm remediation và cập nhật trạng thái.
6. **Có approver:** người có thẩm quyền độc lập với người yêu cầu và phù hợp mức rủi ro.
7. **Có hạn:** ngày bắt đầu, ngày hết hạn và lịch review.
8. **Có thể audit:** lưu quyết định, evidence, policy version và lịch sử thay đổi.
9. **Có thể thu hồi:** nêu điều kiện dừng sớm và cách quay lại baseline.

Nếu thiếu một trong các yếu tố bắt buộc, trạng thái ngoại lệ phải là `DRAFT`, `IN_REVIEW` hoặc `REJECTED`, không được coi là đã phê duyệt. Một ticket có người nhận việc nhưng không có quyết định risk acceptance không phải là exception.

## 5. Xác định phạm vi ngoại lệ

Phạm vi phải đủ hẹp để không ảnh hưởng những pipeline hoặc môi trường khác. Mỗi trường scope cần có định danh ổn định và nguồn xác minh.

Các trường thường cần:

- `control_id`: control hoặc rule được miễn/trì hoãn.
- `repository_id`/`project_id`: project cụ thể, không chỉ tên hiển thị.
- `workflow_id` và workflow revision/digest: workflow được áp dụng.
- `job_name` hoặc capability: bước build, scan, publish, signing hay deploy liên quan.
- `source_ref`/commit SHA: branch/tag hoặc source revision cụ thể nếu cần.
- `artifact_digest`: artifact cụ thể nếu ngoại lệ liên quan release.
- `environment`: test, staging hoặc production.
- `resource_scope`: service, namespace, account, registry hoặc resource cụ thể.
- `finding_id`/dependency identity: finding hoặc package/version liên quan.
- `policy_version`: policy đang được áp dụng.

Không dùng wildcard như `all-repositories`, `all-branches`, `all-runners` hoặc `all-production` nếu không có quy trình quản trị cấp tổ chức riêng. Tên branch có thể thay đổi; khi ngoại lệ gắn với release cụ thể, ưu tiên commit SHA và artifact digest.

### Phạm vi phải kiểm tra khi pipeline thay đổi

Nếu workflow revision, source commit, artifact digest, runner pool, dependency version hoặc target environment thay đổi, policy engine phải xác định ngoại lệ còn áp dụng hay không. Không tự động kế thừa exception sang một release mới chỉ vì tên pipeline giống nhau.

## 6. Lý do và bằng chứng cần có

Rationale phải giải thích sự sai lệch và lý do chưa thể khắc phục. Mô tả như “cần deploy gấp”, “scanner bị lỗi” hoặc “legacy system” là chưa đủ.

Một rationale tốt trả lời:

- Control nào đang không đáp ứng?
- Điều kiện kỹ thuật cụ thể gây ra sai lệch là gì?
- Đã thử những giải pháp nào và vì sao chưa phù hợp?
- Tác động nếu không phát hành hoặc nếu tiếp tục sử dụng hiện trạng là gì?
- Có bằng chứng nào xác nhận phạm vi và mức độ rủi ro?
- Ai sở hữu hệ thống và ai sẽ khắc phục?
- Khi nào có thể hoàn tất remediation?

Evidence có thể gồm scanner report, package advisory, compatibility test, architecture diagram, runner inventory, error log đã redact, vendor notice, change record hoặc test tái hiện. Evidence cần gắn timestamp, source, version và reference bất biến nếu có.

Không đưa secret, token, private key hoặc dữ liệu khách hàng vào exception record. Nếu evidence chứa thông tin nhạy cảm, lưu trong kho được kiểm soát và chỉ ghi reference cùng digest vào record.

## 7. Đánh giá rủi ro còn lại

Đánh giá cần mô tả rủi ro mà ngoại lệ tạo ra hoặc duy trì, không chỉ mức độ nghiêm trọng của finding ban đầu.

Các yếu tố cần xem xét:

- **Likelihood:** khả năng khai thác hoặc xảy ra sự cố trong điều kiện thực tế.
- **Impact:** ảnh hưởng tới confidentiality, integrity, availability, dữ liệu và người dùng.
- **Exposure:** public/private network, quyền truy cập, khả năng tiếp cận pipeline và mức cô lập.
- **Exploitability:** có exploit đã biết, yêu cầu điều kiện đặc biệt hay cần quyền cao từ trước.
- **Reachability:** dependency hoặc code path có thực sự được sử dụng trong artifact/runtime không.
- **Privilege:** pipeline/job có secret, signing identity, registry write hay production access không.
- **Blast radius:** số service, repository, tenant, environment và artifact bị ảnh hưởng.
- **Detectability:** có log, alert, runtime protection và khả năng phản ứng hay không.
- **Duration:** thời gian ngoại lệ còn hiệu lực và số lần release có thể sử dụng.

Không cộng hoặc nhân các điểm rủi ro theo một công thức tự đặt rồi coi kết quả là chính xác. Dùng phương pháp risk assessment được tổ chức phê duyệt, ghi giả định và lý do xếp mức. Với vulnerability, cần xem CVSS/EPSS hoặc advisory như dữ liệu tham khảo, đồng thời đánh giá exploitability và exposure trong môi trường thực tế.

## 8. Biện pháp kiểm soát bù trừ

Compensating controls là biện pháp tạm thời giảm rủi ro khi control gốc chưa thể đáp ứng. Chúng phải có owner, cách xác minh và thời hạn tương tự exception.

Ví dụ:

| Control gốc chưa đáp ứng | Biện pháp bù trừ có thể xem xét |
|---|---|
| Scanner chưa hỗ trợ dependency format | Quét bằng công cụ thứ hai, inventory thủ công có kiểm chứng và giới hạn package được dùng |
| Dependency chưa có bản vá tương thích | Disable feature dễ bị khai thác, giới hạn network, runtime monitoring và kế hoạch nâng cấp |
| Runner chưa thể chuyển sang image mới | Cô lập subnet, loại bỏ quyền production, hạn chế job/repository và tăng host monitoring |
| Chưa có SBOM tự động | Tạo inventory bằng tool độc lập, xác minh package lock và lưu report theo artifact digest |
| Gate mới gây false positive chưa có rule suppression | Review từng finding, lưu evidence và yêu cầu approval trước release liên quan |
| Legacy pipeline chưa hỗ trợ deploy approval tự động | Dùng change management độc lập, hai người xác nhận và lưu release/digest record |

Biện pháp bù trừ phải thực sự giảm rủi ro của control đang thiếu. Thêm một dashboard không thay thế việc cô lập runner; thêm một ticket không thay thế approval; tăng logging không thay thế việc thu hồi secret bị lộ.

### Xác minh hiệu quả của biện pháp bù trừ

Ghi cách kiểm tra, kết quả, tần suất và owner. Nếu control bù trừ bị tắt, lỗi hoặc không còn phù hợp, exception phải chuyển sang trạng thái cần đánh giá lại và hành động bị ảnh hưởng có thể phải dừng.

## 9. Chủ sở hữu và người phê duyệt

Owner và approver có trách nhiệm khác nhau:

- **Requester:** mô tả nhu cầu và cung cấp evidence.
- **Exception owner:** chịu trách nhiệm theo dõi rủi ro, vận hành compensating controls và hoàn tất remediation.
- **Technical owner:** xác nhận ảnh hưởng kỹ thuật, khả năng khai thác và kế hoạch sửa.
- **Security approver:** đánh giá rủi ro còn lại và chấp thuận ngoại lệ trong phạm vi quyền hạn.
- **Service/business owner:** chấp nhận tác động tới service hoặc business khi policy yêu cầu.
- **Policy administrator:** ghi nhận/phát hành exception vào hệ thống quản lý; không tự quyết định risk acceptance.
- **Auditor:** kiểm tra bằng chứng và lịch sử, không sửa record.

Người yêu cầu không nên tự phê duyệt ngoại lệ của mình. Với ngoại lệ có quyền production, signing, IAM hoặc secret access, approver cần độc lập và có thẩm quyền tương ứng. Tổ chức có thể yêu cầu hai approver cho rủi ro cao hoặc thay đổi ảnh hưởng nhiều service.

Owner phải là cá nhân hoặc nhóm có thể chịu trách nhiệm và được liên hệ. Không chỉ ghi tên dự án, vendor hoặc một mailbox không có người trực. Khi owner rời nhóm hoặc service đổi chủ, cần chuyển giao chính thức và cập nhật record.

## 10. Thời hạn, review và gia hạn

Ngoại lệ phải có `expires_at` cụ thể. Thời hạn được chọn theo policy của tổ chức và mức rủi ro; rủi ro càng cao, thời gian càng ngắn và review càng thường xuyên.

Một lifecycle điển hình:

1. Request tạo record ở trạng thái `DRAFT`.
2. Owner và technical owner bổ sung evidence/risk assessment.
3. Security approver đánh giá và quyết định `APPROVED` hoặc `REJECTED`.
4. Policy registry phát hành exception có version và scope.
5. Hệ thống thực thi kiểm tra trạng thái và expiry trước mỗi hành động liên quan.
6. Owner cập nhật remediation và evidence trong các kỳ review.
7. Trước expiry, owner đóng, xin gia hạn hoặc chuyển sang remediation plan mới.
8. Khi control được khôi phục, đóng exception với evidence xác nhận.

Không để ngoại lệ tự động gia hạn. Gia hạn là một quyết định mới: phải cập nhật lý do, risk assessment, compensating controls, tiến độ và phê duyệt. Nếu owner không phản hồi trước hạn, exception hết hiệu lực theo policy và pipeline trở lại trạng thái không tuân thủ.

### Nhắc hạn không thay thế enforcement

Notification trước expiry giúp owner chuẩn bị, nhưng policy engine phải tự kiểm tra expiry theo thời gian tin cậy. Nếu scheduler hoặc email không chạy, ngoại lệ vẫn phải hết hạn đúng lúc.

## 11. Trạng thái ngoại lệ

Dùng state machine để tránh record ở trạng thái mơ hồ:

| Trạng thái | Ý nghĩa | Pipeline được hưởng ngoại lệ? |
|---|---|---|
| `DRAFT` | Đang soạn, chưa gửi phê duyệt | Không |
| `IN_REVIEW` | Đang đánh giá | Không |
| `APPROVED` | Đã được duyệt, chưa tới ngày hiệu lực hoặc đang hiệu lực | Chỉ khi đủ điều kiện và trong thời hạn |
| `REJECTED` | Bị từ chối | Không |
| `SUSPENDED` | Tạm ngừng áp dụng khi điều kiện bù trừ hoặc thông tin scope cần xác minh | Không cho tới khi được đánh giá và kích hoạt lại theo policy |
| `EXPIRED` | Đã quá hạn | Không |
| `REVOKED` | Bị thu hồi trước hạn | Không |
| `CLOSED` | Control đã khôi phục hoặc exception đã được xử lý | Không cần nữa |
| `SUPERSEDED` | Được thay thế bởi record mới | Chỉ record mới nếu hợp lệ |

Không dùng trạng thái `APPROVED` đơn lẻ mà bỏ qua `effective_from`, `expires_at`, scope và điều kiện bù trừ. `APPROVED` nhưng chưa tới thời điểm hiệu lực không được áp dụng. `UNKNOWN` về trạng thái hoặc không truy cập được nguồn authority phải được xử lý theo policy fail-closed cho hành động đặc quyền.

## 12. Thiết kế exception record có schema

Exception record cần máy có thể kiểm tra, không chỉ là mô tả tự do trong ticket.

Ví dụ YAML:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicyException
metadata:
  id: EXC-2026-0042
  title: Temporary waiver for legacy dependency scan format
  created_at: "2026-12-14T10:00:00Z"
spec:
  control_id: SCA-REQUIRED
  scope:
    repository_id: "repo-184"
    workflow_id: "release-build"
    environment: staging
    dependency:
      name: "legacy-parser"
      version: "2.4.1"
  rationale:
    summary: "Current scanner cannot parse the package metadata format."
    evidence_refs:
      - "evidence://security/EXC-2026-0042/report-1"
  risk:
    rating: medium
    impact: "Potentially vulnerable dependency remains in the staging artifact."
    assumptions:
      - "The affected parser feature is disabled in this deployment."
  compensating_controls:
    - id: network-egress-restriction
      owner: "team-payments"
      verification: "weekly-policy-check"
  ownership:
    requester: "user:release-owner"
    owner: "team-payments"
    approvers:
      - "user:security-approver"
  lifecycle:
    status: APPROVED
    effective_from: "2026-12-14T12:00:00Z"
    expires_at: "2027-01-14T12:00:00Z"
    remediation_ticket: "SEC-1842"
    review_interval_days: 7
```

Đây là ví dụ minh họa, không phải schema chuẩn. Trong hệ thống thật, `rating`, identity, evidence reference, timestamp và scope cần được validate theo schema; approver phải lấy từ approval service có authority, không tin danh sách do requester tự khai. Record cần chữ ký hoặc integrity protection khi phát hành. Không đưa secret hoặc token vào record.

### Không để YAML tự chứng nhận approval

Trường `status: APPROVED` trong file không tự chứng minh có người phê duyệt. Policy engine phải kiểm tra approval event hoặc chữ ký từ nguồn authority, xác nhận actor, thời điểm, scope và nội dung được duyệt. Nếu file và approval record không khớp digest, từ chối áp dụng.

## 13. Đánh giá mức rủi ro và cấp phê duyệt

Ma trận phê duyệt cần được tổ chức xác định. Ví dụ, ngoại lệ chỉ ảnh hưởng staging có thể do service owner và security reviewer duyệt; ngoại lệ production hoặc signing cần approver cấp cao hơn và separation of duties chặt hơn.

| Mức tác động | Ví dụ | Phê duyệt nên có |
|---|---|---|
| Thấp, giới hạn test | Scanner false positive trong sandbox không có secret | Technical owner và security reviewer theo policy |
| Trung bình, staging | Dependency chưa vá trong staging có network hạn chế | Service owner và security approver |
| Cao, release artifact | Tạm chấp nhận finding trong artifact chuẩn bị publish | Security owner, release authority và owner dịch vụ |
| Rất cao, production | Sai lệch có thể ảnh hưởng production hoặc dữ liệu thật | Security leadership/risk authority, business owner và approver độc lập |
| Trust root/identity | Ngoại lệ liên quan signing, OIDC, IAM, runner admin hoặc policy engine | Quy trình đặc biệt, nhiều người phê duyệt và có thể không cho phép exception thường |

Không tự gán mức rủi ro chỉ theo tên control. Một lỗi scanner trong test có thể ít tác động; cùng lỗi đó trên artifact production có thể làm mất khả năng chứng minh release an toàn. Approval phải dựa trên scope và blast radius thực tế.

## 14. Ngoại lệ cho vulnerability và dependency

Vulnerability exception cần gắn với package, version, advisory/finding, artifact và source revision cụ thể.

Đánh giá:

- Finding có đúng package/version và có được scanner xác nhận không?
- Dependency có nằm trong runtime/build path hay chỉ là dev/test dependency?
- Code path bị ảnh hưởng có được sử dụng không?
- Có exploit công khai, exploit maturity hoặc dấu hiệu khai thác thực tế không?
- Artifact có được expose ra Internet hoặc xử lý input không tin cậy không?
- Có bản vá, workaround, version thay thế hoặc khả năng disable feature không?
- Có thể giới hạn exposure bằng network, runtime policy hoặc feature flag không?
- Khi nào phải nâng version và test compatibility?

Không dùng exception chung cho mọi version của một package. Nếu nâng dependency hoặc thay artifact digest, cần đánh giá lại finding và exception. Khi advisory thay đổi hoặc exploit mới xuất hiện, policy có thể thu hồi exception trước expiry.

## 15. Ngoại lệ cho scanner, security gate và suppression

Scanner exception có thể là suppression cho finding cụ thể hoặc waiver tạm thời cho một loại kiểm tra. Hai dạng cần được phân biệt.

- **Finding suppression:** chỉ bỏ qua một finding đã xác minh false positive hoặc không áp dụng; lưu fingerprint, evidence và lý do.
- **Gate waiver:** tạm thời cho phép release tiếp tục dù một control/gate chưa đạt; cần risk acceptance và approval phù hợp.
- **Scanner outage:** công cụ không chạy hoặc không trả kết quả; không coi là pass. Cần công cụ thay thế hoặc exception có phạm vi rõ.

Không tạo suppression dựa trên tên rule chung nếu có thể gắn với finding fingerprint. Không dùng `continue-on-error` để biến scanner failure thành success. Nếu scanner không chạy, trạng thái phải là `UNKNOWN/ERROR`, không phải `PASS`.

## 16. Ngoại lệ cho runner, toolchain và môi trường build

Runner exception cần xác định runner ID/pool, image digest, repository được phép chạy và quyền hiệu lực.

Ví dụ bù trừ:

- Runner legacy chạy trong subnet riêng, không có route tới production và không có instance role.
- Chỉ nhận một nhóm repository đã xác minh, không nhận fork/PR từ bên ngoài.
- Job chạy trong container/VM mới cho mỗi lần thực thi; host bị hủy sau job.
- Không mount Docker socket hoặc credential host.
- Egress được giới hạn và log network được gửi ra ngoài.
- Runner image được scan bổ sung và kiểm tra patch level theo lịch ngắn hơn.

Ngoại lệ phải hết hạn khi runner được thay thế hoặc khi một điều kiện bù trừ không còn hoạt động. Không cho runner legacy tham gia pool production chỉ vì label được đổi.

## 17. Ngoại lệ cho provenance, SBOM và artifact

Thiếu provenance hoặc SBOM làm giảm khả năng chứng minh nguồn gốc và thành phần artifact. Đây là rủi ro khác với một finding vulnerability.

Trước khi xin ngoại lệ:

- Kiểm tra builder có hỗ trợ attestation hoặc có thể tạo provenance bằng công cụ độc lập không.
- Xác định artifact digest, source SHA, workflow revision và build environment.
- Xác định phần metadata nào thiếu và ảnh hưởng tới việc xác minh.
- Có thể tạo inventory/SBOM thay thế từ artifact đã lưu không?
- Artifact có được giới hạn trong staging hoặc nội bộ trong thời gian chờ không?
- Có cấm production promotion hoặc ký phát hành cho tới khi evidence được khôi phục không?

Không miễn trừ việc xác minh digest của artifact được deploy. Nếu không thể xác định chính xác artifact, pipeline không có đủ thông tin để chứng minh đối tượng đang được phát hành.

## 18. Ngoại lệ cho quyền và secret

Ngoại lệ liên quan permission hoặc secret có rủi ro cao vì có thể mở rộng khả năng tác động của job.

Trước tiên xem xét giải pháp:

- Tạo role mới có scope hẹp thay vì mở rộng role hiện tại.
- Dùng OIDC/workload identity thay cho key dài hạn.
- Cấp credential ngắn hạn chỉ trong step cần thiết.
- Tách pipeline/job có quyền cao khỏi job chạy source không tin cậy.
- Dùng service account riêng cho staging và production.
- Thêm approval hoặc broker trung gian thay vì đưa secret vào biến toàn cục.

Không phê duyệt ngoại lệ cho phép PR/fork đọc production secret hoặc lấy identity có thể deploy production. Nếu cần quyền bổ sung, phải xác định resource, action, principal, thời gian và audit ở hệ thống đích. Việc chỉ che secret khỏi console không làm giảm quyền thực tế của job.

## 19. Ví dụ quy trình request và approval

Một request đầy đủ có thể dùng cấu trúc sau:

```text
Exception ID: EXC-2026-0042
Control: SCA-REQUIRED
Scope: repo-184 / release-build / staging / dependency legacy-parser@2.4.1
Reason: Scanner does not parse the package metadata format.
Evidence: scanner report, package advisory, compatibility test
Risk: Medium; dependency is present but affected feature is disabled.
Compensating controls: restricted egress, runtime alert, weekly review
Owner: team-payments
Approver: security approver independent of requester
Start: 2026-12-14T12:00:00Z
Expiry: 2027-01-14T12:00:00Z
Remediation: upgrade to supported package format and rerun SCA
Review cadence: weekly
```

Đây là minh họa về nội dung request. Approval phải được ghi trong hệ thống có identity/audit; không chỉ dựa trên văn bản requester tự điền. Nếu release chuyển từ staging sang production, scope không tự mở rộng và cần một quyết định riêng.

## 20. Tích hợp exception vào policy engine

Policy engine phải xác minh exception record trước khi áp dụng. Logic tổng quát:

1. Xác định control đang thất bại và subject/resource của request.
2. Tìm exception theo control ID và scope chính xác.
3. Xác minh chữ ký/integrity của record và nguồn registry.
4. Xác minh approval từ authority độc lập.
5. Kiểm tra trạng thái, `effective_from`, `expires_at` và policy version.
6. Kiểm tra owner, approver và compensating controls còn hiệu lực.
7. Đối chiếu artifact/source/workflow/environment với scope.
8. Ghi decision cùng exception ID và reason code.
9. Nếu bất kỳ bước nào không xác minh được, không áp dụng exception.

Ví dụ pseudocode:

```python
def exception_applies(request, exception, authority, now):
    return all([
        exception.signature_valid,
        authority.approval_matches(exception.id, exception.record_digest),
        exception.status == "APPROVED",
        exception.effective_from <= now < exception.expires_at,
        exception.control_id == request.failed_control_id,
        exception.scope.matches_exactly(request),
        exception.owner_is_active,
        exception.compensating_controls_verified,
        exception.policy_version in request.accepted_policy_versions,
    ])
```

Đây là pseudocode, không phải implementation hoàn chỉnh. Các thuộc tính như `signature_valid`, `approval_matches` và `compensating_controls_verified` phải do verifier/authority độc lập tính ra. Không nhận chúng như boolean tự khai trong request.

### Không match theo tên gần giống

Nếu exception ghi repository ID A, không áp dụng cho repository B chỉ vì tên giống. Nếu exception gắn digest A, không áp dụng cho digest B. Không dùng wildcard hoặc fallback khi thiếu field. Trạng thái không xác định phải dẫn tới review/deny theo policy.

## 21. GitHub Actions: biểu diễn exception và approval

Trong GitHub Actions, có thể dùng environment protection để yêu cầu reviewer trước khi job đặc quyền chạy, nhưng environment approval không tự thay thế exception registry. Exception vẫn cần record có scope, expiry và evidence trong hệ thống được quản trị.

Ví dụ cấu trúc job:

```yaml
jobs:
  release:
    runs-on: [self-hosted, trusted-release-ephemeral]
    environment: release-exception-review
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify exception record
        env:
          EXCEPTION_ID: ${{ inputs.exception_id }}
          RELEASE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: /opt/policy/bin/verify-exception "$EXCEPTION_ID" "$RELEASE_DIGEST"
      - name: Publish only approved artifact
        run: /opt/release/bin/publish-verified-digest
```

Ví dụ cần workflow definition được bảo vệ, input được validate và runner được cô lập. `inputs.exception_id` chỉ là reference, không phải bằng chứng phê duyệt. Verifier phải lấy record và approval từ registry có thẩm quyền, kiểm tra expiry/scope/digest, sau đó policy engine mới quyết định. Environment reviewer là một lớp approval bổ sung, không nên bị coi là bằng chứng duy nhất.

## 22. GitLab CI và Jenkins

GitLab CI:

- Lưu exception record trong project/service quản trị có protected branch và review rule.
- Dùng protected environment/deployment approval cho các hành động production.
- Chỉ truyền exception ID và release digest; không truyền trường `approved=true` để quyết định.
- Downstream pipeline xác minh source project, run ID, artifact digest và approval record.
- Giới hạn quyền sửa CI variables, runner và protected environment.
- Kiểm tra feature/approval semantics theo tier và phiên bản GitLab đang dùng.

Jenkins:

- Lưu exception record và policy library trong repository được bảo vệ.
- Giới hạn quyền Configure, Replay, Script Approval và credential management.
- Dùng `input` step với submitter allowlist nếu phù hợp, đồng thời ghi approval vào hệ thống authority.
- Không để Jenkinsfile từ PR quyết định scope hoặc tự tạo exception.
- Gắn approval với release ID, artifact digest và environment.
- Tách agent đặc quyền và bind credential sau khi verifier xác nhận exception.

Trong cả hai nền tảng, manual job hoặc nút approve chỉ ghi nhận một tương tác. Cần kiểm tra actor, role, nội dung được duyệt và liên kết với digest/target cụ thể.

## 23. Gia hạn, thay đổi và chuyển giao owner

Ngoại lệ thường kéo dài hơn dự kiến nếu không có owner theo dõi remediation. Cần quản lý sự kiện vòng đời:

- **Renewal:** tạo request gia hạn trước expiry, cập nhật risk/evidence và xin approval mới.
- **Scope change:** thay repository, workflow, artifact, dependency, environment hoặc control; phải đánh giá lại và thường tạo record mới.
- **Owner transfer:** owner cũ bàn giao remediation, evidence và trách nhiệm review; owner mới chấp nhận bằng record.
- **Compensating control failure:** chuyển trạng thái sang `SUSPENDED` hoặc `REVOKED` theo policy và dừng hành động liên quan.
- **Policy update:** nếu baseline thay đổi, kiểm tra exception có còn hợp lệ với policy version mới không.
- **Finding change:** severity tăng, exploit xuất hiện hoặc advisory cập nhật có thể kích hoạt review sớm.

Không sửa trực tiếp expiry hoặc owner của record đã approve mà không có audit và approval tương ứng. Lưu version history để biết ai thay đổi và quyết định nào đang có hiệu lực.

## 24. Đóng và thu hồi ngoại lệ

Đóng exception khi control đã được khôi phục và có bằng chứng xác nhận. Thu hồi sớm khi rủi ro tăng, điều kiện scope không còn đúng, compensating control thất bại, owner mất trách nhiệm hoặc phát hiện abuse.

Quy trình đóng:

1. Owner cung cấp remediation evidence.
2. Technical owner xác minh control đã hoạt động.
3. Security/policy owner xác nhận finding hoặc deviation đã được xử lý.
4. Cập nhật trạng thái `CLOSED` và ghi ngày đóng.
5. Xóa exception khỏi active policy set nhưng giữ lịch sử audit.
6. Kiểm tra pipeline/release kế tiếp chạy với baseline bình thường.

Quy trình thu hồi:

1. Ghi lý do và actor có thẩm quyền.
2. Đánh dấu record `REVOKED` trong registry authority.
3. Phát thông báo/invalidation tới policy engine và cache.
4. Chặn các hành động mới phụ thuộc exception.
5. Đánh giá artifact/release đã được tạo trong thời gian exception.
6. Ghi audit, owner remediation và quyết định xử lý tiếp theo.

Không xóa record đã thu hồi. Lịch sử giúp điều tra quyết định trước đó và chứng minh exception không còn hiệu lực.

## 25. Theo dõi exception và cảnh báo

Dashboard cần hiển thị exception theo owner, control, service, environment, mức rủi ro và thời hạn.

Các cảnh báo nên có:

- Exception sắp hết hạn theo ngưỡng do policy quy định.
- Exception quá hạn nhưng vẫn được tham chiếu bởi pipeline.
- Owner không còn active hoặc không xác nhận review.
- Compensating control không chạy hoặc thất bại.
- Scope request không khớp record.
- Exception được sử dụng nhiều lần bất thường hoặc ở release ngoài dự kiến.
- Exception cho production được tạo hoặc gia hạn với approver không phù hợp.
- Severity/advisory thay đổi làm risk assessment cũ không còn hợp lệ.
- Exception record bị sửa, xóa hoặc approval reference không khớp digest.
- Registry/policy engine không truy cập được hoặc cache không nhận revocation.

Không chỉ đếm số exception. Cần đo tuổi trung bình, số lần gia hạn, thời gian remediation, tỷ lệ quá hạn, exception theo owner và số lần dùng ngoài dự kiến. Nhiều lần gia hạn cùng một control là dấu hiệu baseline hoặc kiến trúc cần được xem xét.

## 26. Audit và bằng chứng cho ngoại lệ

Audit record phải cho phép tái hiện quyết định: ai yêu cầu, ai phê duyệt, control nào được nới, rủi ro nào được chấp nhận, trong bao lâu và pipeline nào đã sử dụng ngoại lệ.

Ghi nhận:

- Exception ID, record version và record digest.
- Control ID, policy version và scope đầy đủ.
- Requester, owner, technical owner, approver và identity/session.
- Rationale, risk rating, assumptions và evidence references.
- Compensating controls, verification results và timestamps.
- Effective time, expiry, review events, renewal, close/revoke.
- Pipeline run/job, source SHA, workflow revision, artifact digest và environment khi sử dụng.
- Policy decision, reason code và authority response.
- Change request, incident/ticket reference và remediation outcome.

Audit store cần append-only hoặc có integrity protection phù hợp. Không lưu secret value hoặc thông tin không cần thiết. Giữ cả record đã đóng/hết hạn theo retention policy để phục vụ điều tra và audit.

## 27. Xử lý khi exception bị lạm dụng hoặc không còn an toàn

Nếu phát hiện exception bị dùng ngoài scope, approval giả, owner không hợp lệ hoặc compensating control thất bại:

1. Dừng hoặc hạn chế hành động pipeline phụ thuộc exception.
2. Thu hồi exception trong authority registry và invalidate cache.
3. Thu hồi credential/session nếu có khả năng quyền được cấp quá mức.
4. Xác định run, artifact digest, deployment và resource đã sử dụng exception.
5. Kiểm tra audit log, approval event, evidence reference và policy decision.
6. Quarantine artifact hoặc rollback deployment nếu risk assessment yêu cầu.
7. Khôi phục baseline/control gốc hoặc thiết lập compensating control mới được duyệt.
8. Giao owner remediation và đặt deadline.
9. Ghi incident/postmortem và thêm test chống tái diễn.

Không chỉ sửa trạng thái record thành `REVOKED` rồi coi sự cố đã xử lý. Phải kiểm tra cache, downstream pipeline và release đã được phép trong thời gian exception còn hiệu lực.

## 28. Metrics quản trị ngoại lệ

Các chỉ số hữu ích:

- Số exception đang hoạt động theo control, service, environment và mức rủi ro.
- Tỷ lệ exception có rationale/evidence đầy đủ.
- Tỷ lệ có owner active và approver độc lập.
- Tỷ lệ có compensating control được xác minh.
- Số exception sắp hết hạn, quá hạn hoặc không có remediation ticket.
- Tỷ lệ gia hạn và số lần gia hạn trung bình.
- Thời gian từ request tới approval và từ approval tới closure.
- Tỷ lệ exception bị thu hồi do risk change hoặc control failure.
- Số pipeline sử dụng exception ngoài scope bị từ chối.
- Tỷ lệ decision có thể truy vết tới record digest và approval event.
- Số exception cho non-waivable control (mục tiêu phải được governance kiểm soát nghiêm ngặt).

Không đánh giá team tốt chỉ vì có ít exception. Một nhóm có thể không ghi nhận ngoại lệ và âm thầm bỏ qua gate. Kết hợp metrics với audit, drift detection và review thực tế.

## 29. Các lỗi quản lý ngoại lệ thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi lý do chung chung | Không đánh giá được rủi ro | Yêu cầu rationale và evidence cụ thể |
| Không có owner cá nhân/nhóm | Không ai theo dõi remediation | Owner bắt buộc và quy trình chuyển giao |
| Không có expiry | Ngoại lệ trở thành vĩnh viễn | Expiry bắt buộc và enforcement tự động |
| Requester tự approve | Thiếu độc lập trong risk acceptance | Approver độc lập theo mức rủi ro |
| Scope dùng wildcard | Ảnh hưởng ngoài đối tượng được đánh giá | Scope theo ID, revision, digest và environment |
| Không có compensating control | Rủi ro tăng mà không được giảm | Control bù trừ có owner và verification |
| Dùng exception để xử lý false positive chưa xác minh | Suppression che finding thật | Xác minh fingerprint/evidence trước |
| Gia hạn tự động | Không đánh giá lại risk và tiến độ | Renewal request và approval mới |
| Chỉ kiểm tra expiry bằng email | Pipeline vẫn dùng exception hết hạn | Policy engine kiểm tra thời gian tin cậy |
| Tin `status: APPROVED` trong file | Caller có thể tự khai đã duyệt | Verify approval từ authority độc lập |
| Không invalidation cache khi revoke | Exception bị thu hồi vẫn được áp dụng | Revocation event, TTL và cache health |
| Không lưu lịch sử sau khi đóng | Mất bằng chứng kiểm toán | Retain immutable audit record |

## 30. Checklist request và vận hành exception

- [ ] Control ID và policy version được xác định rõ.
- [ ] Repository/project, workflow revision, job, artifact digest và environment được scope cụ thể.
- [ ] Rationale giải thích nguyên nhân và các giải pháp đã xem xét.
- [ ] Evidence có nguồn, timestamp, version và reference có thể kiểm tra.
- [ ] Risk assessment xem xét likelihood, impact, exposure, privilege và blast radius.
- [ ] Non-waivable controls được kiểm tra trước khi cho phép request.
- [ ] Compensating controls có owner, cách xác minh và tần suất.
- [ ] Requester, owner, technical owner và approver được xác định.
- [ ] Approver độc lập và có thẩm quyền theo mức rủi ro.
- [ ] `effective_from` và `expires_at` bắt buộc, hợp lệ và được policy engine kiểm tra.
- [ ] Gia hạn yêu cầu risk/evidence mới và approval mới.
- [ ] Scope hoặc source/artifact thay đổi khiến exception được đánh giá lại.
- [ ] Decision log ghi exception ID, record digest, approval và pipeline run.
- [ ] Revocation được truyền tới cache/enforcement point.
- [ ] Closure có remediation evidence và xác minh control được khôi phục.
- [ ] Audit giữ lịch sử request, approval, usage, renewal, revoke và closure.

## 31. Câu hỏi tự đánh giá

1. Ngoại lệ này miễn trừ chính xác control nào và vì sao chưa thể đáp ứng control đó?
2. Có evidence nào xác minh lý do và phạm vi rủi ro?
3. Pipeline, workflow revision, artifact digest, dependency và environment nào được phép sử dụng ngoại lệ?
4. Những control nào không thể miễn trừ qua quy trình thông thường?
5. Biện pháp bù trừ nào đang hoạt động và ai xác minh chúng?
6. Ai là owner chịu trách nhiệm remediation và ai phê duyệt độc lập?
7. Ngoại lệ bắt đầu và hết hạn lúc nào; policy engine kiểm tra expiry bằng cách nào?
8. Điều kiện nào khiến exception bị thu hồi trước hạn?
9. Khi source, artifact hoặc risk context thay đổi, hệ thống có ngăn áp dụng exception cũ không?
10. Có thể truy vết mọi lần sử dụng ngoại lệ tới record digest, approval event và deployment result không?

Quản lý ngoại lệ có lý do, thời hạn và chủ sở hữu giúp xử lý các sai lệch thực tế mà vẫn giữ được trách nhiệm và khả năng kiểm toán. Khi scope được giới hạn, rủi ro được đánh giá, biện pháp bù trừ được xác minh, approval độc lập và expiry được thực thi tự động, ngoại lệ trở thành quyết định tạm thời có thể kiểm soát thay vì một đường bỏ qua policy lâu dài.
