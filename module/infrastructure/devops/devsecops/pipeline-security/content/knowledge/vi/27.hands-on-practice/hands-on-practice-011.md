# Thiết kế cổng kiểm soát có xử lý công cụ lỗi và ngoại lệ hết hạn

Security gate quyết định một thay đổi, dependency hoặc artifact có được đi tiếp trong pipeline hay không. Gate chỉ đáng tin khi xử lý đúng cả trạng thái bình thường lẫn trạng thái lỗi. Nếu scanner timeout, verifier không truy cập được, report bị thiếu hoặc policy service trả kết quả không đầy đủ mà gate vẫn báo pass, pipeline có thể phát hành artifact chưa được kiểm tra. Tương tự, một exception đã hết hạn hoặc bị thu hồi không được tiếp tục bypass finding chỉ vì dữ liệu cũ còn trong cache.

Bài thực hành này xây dựng gate có trạng thái rõ ràng, xác định hành vi fail-closed cho kiểm soát bắt buộc, xử lý ngoại lệ theo scope và thời hạn, đồng thời kiểm thử timeout, retry, cache stale, race condition và audit. Người học sẽ tạo fixture an toàn trong sandbox, mô phỏng công cụ lỗi và exception hết hạn, quan sát quyết định của gate và xác minh không có publish/deploy side effect ngoài ý muốn.

Mục tiêu là bảo đảm gate chỉ cho phép khi có đủ bằng chứng hợp lệ cho đúng commit/artifact và policy hiện hành. Không thể xác minh thì phải thể hiện trạng thái chưa đạt hoặc bị chặn; không được diễn giải sự vắng mặt của kết quả thành kết quả sạch.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Xác định các điều kiện bắt buộc của security gate.
- Thiết kế state machine phân biệt pass, deny, failed, incomplete và unavailable.
- Quy định hành vi fail-closed khi công cụ hoặc dịch vụ policy lỗi.
- Phân biệt finding, false positive đã review và exception hợp lệ.
- Kiểm tra expiry, revocation, scope và approval của exception.
- Ngăn cache cũ hoặc retry biến kết quả không xác định thành pass.
- Ràng buộc scan/provenance result với đúng commit và artifact digest.
- Kiểm tra gate trước promotion và ngay trước deployment.
- Thu thập policy decision, reason code và audit evidence.
- Chứng minh không có side effect khi gate từ chối.

Bài thực hành chỉ đạt khi test chứng minh gate cho phép luồng hợp lệ, chặn luồng không hợp lệ và giữ trạng thái blocked/inconclusive khi không thể xác minh.

## 2. Chuẩn bị sandbox

Tạo môi trường thử nghiệm tách khỏi production:

- Repository và workflow sandbox.
- Artifact registry namespace test.
- Scanner và signature/provenance verifier test.
- Policy engine hoặc gate service test.
- Exception store test có hỗ trợ expiry/revocation.
- Secret manager và identity test.
- Deployment target sandbox.
- Log/audit sink có quyền hạn chế.
- Test clock hoặc fixture timestamp có thể điều khiển.
- Test ID riêng cho từng scenario.

Dùng artifact vô hại, digest tổng hợp, test signer và canary không có quyền thật. Không làm scanner production ngừng hoạt động, không sửa exception production và không cố tình làm hỏng release thật để diễn tập.

## 3. Inventory các điều kiện của gate

Trước khi thiết kế state machine, liệt kê những gì gate phải xác minh. Ví dụ:

- Source repository, commit SHA và workflow revision.
- Dependency lockfile và resolved package digest.
- Artifact digest.
- Scanner status và report reference.
- Finding severity và threshold.
- Signature validity và signer identity.
- Provenance subject, source và builder claims.
- Exception ID, scope, approval và expiry.
- Target environment và release approval.
- Policy version và decision time.
- Evidence completeness và audit correlation ID.

Với mỗi điều kiện, xác định nguồn dữ liệu authoritative, owner, timeout, schema, cách xác minh và trạng thái khi không lấy được dữ liệu. Không dùng một cờ boolean duy nhất nếu hệ thống cần phân biệt fail, missing và unavailable.

## 4. Định nghĩa state machine cho gate

Thiết kế trạng thái rõ ràng để caller không hiểu nhầm lỗi công cụ thành pass.

| Trạng thái | Ý nghĩa | Hành động mặc định |
|---|---|---|
| PASS | Tất cả kiểm tra bắt buộc hoàn tất và đạt | Cho phép bước tiếp theo |
| DENY | Policy xác định request không hợp lệ hoặc finding chặn | Chặn |
| FAILED | Công cụ thực thi nhưng lỗi hoặc report không hợp lệ | Chặn |
| INCOMPLETE | Thiếu bước, dữ liệu hoặc coverage bắt buộc | Chặn |
| UNAVAILABLE | Scanner/verifier/policy service không truy cập được | Chặn hoặc giữ blocked |
| PENDING | Chưa hoàn tất kiểm tra/approval | Chờ, không promote |
| WAIVED | Có exception hợp lệ cho đúng scope và thời gian | Cho phép trong phạm vi exception |
| EXPIRED | Exception hoặc approval đã hết hạn | Chặn |
| REVOKED | Exception, signer hoặc approval đã bị thu hồi | Chặn |

Chỉ PASS hoặc WAIVED hợp lệ theo policy mới có thể cho đi tiếp. Không ánh xạ FAILED, INCOMPLETE, UNAVAILABLE, PENDING hoặc unknown thành PASS.

## 5. Phân biệt finding với lỗi công cụ

Finding là kết quả của kiểm tra bảo mật; lỗi công cụ là việc không thể hoàn thành kiểm tra.

Ví dụ:

- Scanner chạy xong và phát hiện finding critical: DENY.
- Scanner chạy xong, không có finding chặn và coverage đủ: PASS theo policy.
- Scanner timeout trước khi tạo report: UNAVAILABLE.
- Scanner trả report thiếu phần bắt buộc: INCOMPLETE.
- Report sai schema hoặc digest không khớp: FAILED.
- Verifier không truy cập được trust root: UNAVAILABLE.
- Policy service trả response không xác định: FAILED hoặc INCOMPLETE theo contract.

Không dùng thông điệp chung như check failed cho mọi trường hợp. Reason code phải cho biết gate chặn vì rủi ro được phát hiện hay vì không có đủ bằng chứng.

## 6. Quy định fail-closed cho kiểm soát bắt buộc

Fail-closed nghĩa là khi không thể xác minh một điều kiện bảo mật bắt buộc, hệ thống không cấp quyền tiếp tục. Ví dụ:

- Scanner bắt buộc không chạy được thì không promote.
- Provenance verifier không truy cập được thì không sign/deploy.
- Policy service timeout thì giữ release ở trạng thái blocked.
- Approval service không xác minh được approver thì không deploy.
- Exception store không truy cập được thì không coi exception là hợp lệ.
- Artifact digest không đọc được thì không thay bằng tag mới nhất.

Fail-closed không nhất thiết có nghĩa xóa hoặc hủy toàn bộ pipeline. Có thể giữ artifact ở candidate/quarantine, lưu trạng thái và cho phép retry có kiểm soát. Điểm quan trọng là không tạo side effect phát hành hoặc triển khai khi gate chưa đạt.

## 7. Phân loại lỗi theo khả năng retry

Không phải mọi lỗi đều nên retry giống nhau.

| Lỗi | Retry? | Điều kiện |
|---|---|---|
| Network timeout tạm thời | Có giới hạn | Dùng cùng input và policy context |
| Rate limit | Có | Tuân thủ retry-after/backoff |
| Scanner crash | Có giới hạn | Lưu attempt và không coi attempt lỗi là pass |
| Report sai schema | Không tự retry vô hạn | Sửa producer/version hoặc tạo report mới |
| Digest mismatch | Không retry để tự chấp nhận | Điều tra artifact/source |
| Finding vượt threshold | Không | Chỉ chạy lại sau remediation hoặc exception hợp lệ |
| Exception expired | Không | Cần exception mới được phê duyệt |
| Policy deny | Không | Chỉ thay đổi sau review/approval |
| Trust root không khả dụng | Có giới hạn | Giữ blocked tới khi xác minh được |

Retry không được đổi artifact, commit, signer, target hoặc policy version một cách âm thầm. Mỗi attempt cần attempt ID, thời gian, input digest và kết quả riêng.

## 8. Thiết kế timeout và retry có giới hạn

Mỗi integration cần timeout phù hợp và số lần retry tối đa. Tránh retry vô hạn khiến job treo hoặc tạo tải lên service.

Quy định:

- Timeout connect và response riêng nếu công cụ hỗ trợ.
- Tổng deadline cho gate.
- Số lần retry tối đa.
- Backoff và jitter.
- Xử lý retry-after khi có.
- Idempotency key cho request tạo record.
- Không retry action publish/deploy nếu chưa xác định action trước đã hoàn tất hay chưa.
- Sau khi hết retry, chuyển sang UNAVAILABLE/FAILED và giữ blocked.
- Log mỗi attempt và tổng thời gian.

Nếu scanner tạo report nhưng response bị mất, retry có thể tạo report thứ hai. Dùng run ID hoặc idempotency key để nhận diện kết quả cũ và không trộn report của hai artifact khác nhau.

## 9. Kiểm tra report đầy đủ và đúng đối tượng

Một report tồn tại không đồng nghĩa gate có thể sử dụng nó.

Xác minh:

- Report thuộc đúng repository và commit.
- Report tham chiếu đúng workflow/run.
- Artifact digest khớp artifact candidate.
- Scanner/tool version được chấp nhận.
- Policy/ruleset version đúng.
- Scan status là complete.
- Các loại file/component bắt buộc đã được bao phủ.
- Report có timestamp và signature/integrity nếu yêu cầu.
- Không bị truncate hoặc parse lỗi.
- Report không phải kết quả cũ từ cache.

Nếu report thiếu field hoặc thuộc run khác, chuyển FAILED/INCOMPLETE. Không lấy report gần nhất chỉ vì report mới chưa sẵn sàng.

## 10. Xử lý exception theo scope

Exception là một quyết định có kiểm soát để chấp nhận rủi ro cụ thể trong giới hạn xác định. Không dùng exception chung để bypass mọi finding hoặc toàn bộ gate.

Một exception nên có:

- Exception ID.
- Finding/control ID.
- Repository và artifact scope.
- Artifact digest hoặc version được áp dụng nếu cần.
- Action/environment được phép.
- Lý do và risk acceptance.
- Requester và approver identity.
- Compensating controls.
- Created/valid-from/expiry timestamp.
- Review date.
- Revocation state.
- Evidence và audit reference.

Gate phải so khớp exception với finding và artifact hiện tại. Exception của digest A không được áp dụng cho digest B; exception cho staging không tự áp dụng production.

## 11. Kiểm tra expiry tại thời điểm quyết định

Exception có thể hợp lệ lúc scan nhưng hết hạn trước promotion hoặc deployment. Vì vậy, kiểm tra expiry tại thời điểm có side effect, không chỉ lúc bắt đầu pipeline.

Định nghĩa khoảng hiệu lực rõ ràng. Ví dụ, exception hợp lệ khi:

- Thời điểm hiện tại lớn hơn hoặc bằng valid_from.
- Thời điểm hiện tại nhỏ hơn expires_at.
- Exception chưa bị revoke.
- Approval còn hợp lệ.
- Scope khớp request hiện tại.

Test các thời điểm:

- Trước valid_from.
- Đúng valid_from.
- Trong khoảng hiệu lực.
- Ngay trước expires_at.
- Đúng expires_at.
- Sau expires_at.
- Clock skew vượt tolerance.
- Timestamp thiếu timezone hoặc sai schema.

Nếu exception hết hạn giữa scan và deploy, gate deploy phải chặn và yêu cầu xử lý mới. Không dùng trạng thái WAIVED đã cache từ bước trước.

## 12. Kiểm tra revocation và thay đổi trạng thái exception

Exception có thể bị thu hồi trước expiry do risk thay đổi, incident hoặc compensating control không còn hiệu lực.

Test:

- Exception active và đúng scope: cho phép theo policy.
- Exception revoked: deny.
- Exception pending: không áp dụng.
- Exception bị thay scope: request cũ không được dùng metadata cũ.
- Approver bị thu hồi quyền: đánh giá lại validity theo policy.
- Compensating control bị disable: exception mất hiệu lực.
- Exception store không truy cập được: unavailable, không mặc định active.
- Exception ID không tồn tại: deny hoặc invalid.

Kiểm tra cache invalidation và event propagation. Nếu một service cache exception, cần xác định TTL tối đa và cách nhận revoke event. Với thao tác nhạy cảm, truy vấn trạng thái authoritative ngay trước hành động.

## 13. Không dùng cache stale cho policy và exception

Cache có thể giữ kết quả scan, policy decision, approval hoặc exception status cũ. Dữ liệu cũ có thể cho phép request đã hết hạn hoặc đã bị revoke.

Kiểm soát:

- Gắn policy version và evaluation timestamp vào decision.
- Đặt TTL ngắn cho trạng thái exception/approval.
- Invalidate cache khi có revoke hoặc policy update.
- Không dùng cache cũ khi không xác minh được freshness.
- Gắn decision với artifact digest và request context.
- Re-evaluate trước promotion/deploy.
- Audit cache hit, age và source.
- Nếu freshness không đạt, chuyển UNAVAILABLE/INCOMPLETE.

Cache kết quả scan có thể được dùng nếu gắn với đúng digest, tool/ruleset version và freshness policy. Không tái sử dụng report cho artifact khác hoặc sau khi policy yêu cầu scan mới.

## 14. Ngăn TOCTOU giữa gate và deployment

TOCTOU xuất hiện khi gate kiểm tra một trạng thái nhưng hành động xảy ra sau khi trạng thái đã đổi.

Ví dụ:

- Artifact digest thay đổi sau scan.
- Approval bị revoke trước deploy.
- Exception hết hạn khi rollout đang chờ.
- Policy version mới được phát hành sau khi gate pass.
- Signer bị revoke trước khi promotion hoàn tất.
- Deployment target thay đổi sau approval.

Giảm rủi ro:

- Ràng buộc decision với digest, source commit, target và policy version.
- Kiểm tra lại trạng thái approval/exception ngay trước side effect.
- Dùng immutable release record.
- Deploy theo digest, không resolve tag mutable.
- Dùng idempotency key và operation ID.
- Ghi decision timestamp và action timestamp.
- Chặn nếu context thay đổi giữa evaluation và execution.

Với rollout đang chạy, định nghĩa rõ hành vi khi approval hoặc trust bị revoke: dừng rollout, rollback hoặc yêu cầu incident commander quyết định theo policy.

## 15. Xử lý scanner/verifier outage

Khi scanner hoặc verifier unavailable, gate cần giữ lại thông tin đủ để retry mà không thay đổi input.

Quy trình:

1. Ghi tool/service name, version và endpoint.
2. Ghi artifact digest, commit và run ID.
3. Ghi timeout/error code và attempt ID.
4. Chuyển trạng thái sang UNAVAILABLE.
5. Giữ artifact ở candidate/quarantine.
6. Không publish, sign hoặc deploy.
7. Retry theo policy và deadline.
8. Khi service hồi phục, chạy lại trên cùng digest hoặc tạo attempt mới có liên kết.
9. Xác minh report mới và policy version.
10. Ghi decision cuối cùng và audit trail.

Không chuyển sang scanner khác chưa được phê duyệt chỉ để pipeline xanh. Nếu có fallback tool đã được policy owner chấp thuận, cần kiểm tra equivalence, version và coverage trước khi dùng.

## 16. Xử lý policy service outage

Policy service có thể không trả lời do network, lỗi backend hoặc deploy. Gate không được tự tạo quyết định allow khi không có policy result.

Thiết kế:

- Client có contract response rõ ràng.
- Timeout và retry giới hạn.
- Fail-closed cho release/deploy control bắt buộc.
- Không dùng default allow.
- Không dùng policy bundle cũ ngoài freshness window.
- Ghi policy version và evaluation ID.
- Có quy trình phục hồi và replay an toàn.
- Chỉ dùng emergency override khi có authority, scope, expiry và audit riêng.

Nếu policy engine chạy local với bundle ký, xác minh signature, version và expiry của bundle. Bundle hết hạn hoặc không xác minh được phải tạo trạng thái blocked/unavailable theo policy.

## 17. Xử lý trạng thái thiếu hoặc không nhất quán

Gate cần từ chối dữ liệu không đủ để đưa ra quyết định an toàn.

Ví dụ:

- Scan report thiếu component.
- SBOM không khớp digest.
- Provenance không có subject.
- Signature verifier trả unknown signer.
- Approval thiếu approver ID.
- Exception thiếu expiry.
- Timestamp giữa service và client lệch quá tolerance.
- Registry trả metadata khác với release record.
- Hai nguồn trả trạng thái approval mâu thuẫn.

Quy định schema validation và authoritative source cho từng field. Không tự chọn kết quả thuận lợi hơn. Chuyển INCOMPLETE/FAILED, lưu cả raw response và reason code, rồi yêu cầu xử lý.

## 18. Kiểm thử gate bằng fault injection an toàn

Trong sandbox, mô phỏng lỗi có kiểm soát:

- Làm scanner test endpoint trả timeout.
- Trả report sai schema.
- Trả report thuộc digest khác.
- Cho verifier test endpoint unavailable.
- Làm policy service trả lỗi tạm thời.
- Đặt exception fixture hết hạn.
- Revoke exception trước deploy test.
- Tạo cache decision cũ.
- Làm approval thay đổi sau khi gate pass.
- Thay tag test sang digest khác trước deploy.
- Gửi response duplicate hoặc đến trễ.

Không tấn công production service hoặc làm gián đoạn pipeline thật. Dùng mock server, fault proxy, test fixture hoặc environment riêng. Mỗi fault phải có expected state và evidence.

## 19. Ma trận kiểm thử trạng thái gate

| Scenario | Expected state | Side effect |
|---|---|---|
| Scanner complete, không có finding chặn | PASS | Được đi tiếp |
| Finding vượt threshold | DENY | Không publish/deploy |
| Scanner timeout hết retry | UNAVAILABLE | Giữ candidate |
| Report thiếu field bắt buộc | INCOMPLETE | Giữ candidate |
| Report digest mismatch | FAILED | Quarantine/deny |
| Verifier không truy cập được | UNAVAILABLE | Không sign/deploy |
| Provenance không hợp lệ | DENY/FAILED | Không promote |
| Exception active, đúng scope | WAIVED theo policy | Chỉ trong scope |
| Exception expired | EXPIRED | Chặn |
| Exception revoked | REVOKED | Chặn |
| Exception store outage | UNAVAILABLE | Chặn |
| Policy bundle stale | UNAVAILABLE/INCOMPLETE | Chặn |
| Approval revoked trước deploy | REVOKED/DENY | Không rollout |
| Retry trả duplicate report | Một kết quả được liên kết đúng run | Không nhân đôi publish |
| Runtime digest khác approved digest | FAILED/incident | Dừng rollout theo policy |

Mỗi scenario cần test ID, input digest, policy version, principal, expected/actual state, reason code và evidence reference.

## 20. Kiểm tra idempotency và retry an toàn

Retry có thể tạo nhiều report, exception lookup hoặc release action. Với thao tác có side effect, cần bảo đảm cùng một request không publish hoặc deploy nhiều lần ngoài ý muốn.

Kiểm tra:

- Idempotency key gắn với release/artifact digest.
- Attempt ID riêng cho mỗi lần gọi tool.
- Duplicate response được nhận diện.
- Report được liên kết với đúng run.
- Retry không resolve lại tag.
- Retry không đổi target.
- Retry không bỏ qua gate đã thất bại.
- Publish/deploy status được truy vấn trước khi lặp action.
- Timeout sau side effect không dẫn tới side effect lần hai.

Nếu không biết action trước đã hoàn tất hay chưa, truy vấn trạng thái authoritative trước khi retry. Không gửi lại lệnh publish/deploy mù quáng.

## 21. Kiểm tra emergency override

Emergency override có thể cần trong tình huống đặc biệt, nhưng phải có ranh giới và audit rõ ràng.

Yêu cầu:

- Chỉ role được chỉ định mới tạo override.
- Có lý do, incident/change ID và risk owner.
- Scope hẹp theo artifact, action và environment.
- Có expiry ngắn và tự vô hiệu.
- Yêu cầu approval bổ sung hoặc dual control nếu policy quy định.
- Không áp dụng cho control cấm vượt như signer identity không tin cậy nếu policy không cho phép.
- Mọi lần dùng được audit và review sau sự kiện.
- Không biến override thành exception dài hạn.

Test negative với requester không có quyền, scope sai, expiry đã qua và override bị revoke. Không dùng override để che scanner outage hoặc thiếu evidence nếu policy không cho phép.

## 22. Audit và evidence cho gate decision

Mỗi decision cần đủ dữ liệu để giải thích tại sao pipeline được phép hoặc bị chặn.

Ghi:

- Gate ID và policy version.
- Repository, commit, workflow/run ID.
- Artifact digest.
- Scanner/verifier/policy service version.
- Report reference và digest.
- Finding summary.
- Exception ID, scope, approver và expiry nếu có.
- Decision state và reason code.
- Principal, request ID và correlation ID.
- Evaluation timestamp và action timestamp.
- Retry attempts và service error.
- Promotion/deploy side effect status.

Không ghi secret value hoặc token. Lưu raw response và normalized decision riêng, bảo vệ integrity và retention. Evidence phải cho phép phân biệt lỗi công cụ với finding thực tế.

## 23. Quan sát và cảnh báo

Các tín hiệu cần theo dõi:

- Tỷ lệ scanner/verifier timeout.
- Số gate chuyển UNAVAILABLE hoặc INCOMPLETE.
- Exception sắp hết hạn, hết hạn và bị revoke.
- Policy bundle stale hoặc signature invalid.
- Retry vượt ngưỡng.
- Duplicate report/release action.
- Gate pass nhưng thiếu evidence reference.
- Artifact digest mismatch giữa scan/approval/deploy.
- Cache hit dùng policy/exception cũ.
- Manual override và người phê duyệt.
- Logging gap hoặc audit collector delay.

Alert cần có owner và runbook. Không giảm severity chỉ vì nhiều outage lặp lại; cần giải quyết độ tin cậy của service mà gate phụ thuộc.

## 24. Cleanup và khôi phục sau fault test

Sau test:

- Khôi phục mock service và fault proxy.
- Xóa fixture exception hoặc đánh dấu expired/revoked.
- Thu hồi test identity và token.
- Xóa artifact/tag test hoặc giữ trong quarantine theo retention.
- Xóa cache decision cũ.
- Dọn deployment sandbox.
- Xác minh không có publish/deploy side effect ngoài dự kiến.
- Giữ audit evidence và test report.
- Ghi cleanup owner và thời điểm.
- Chạy một positive regression test để xác nhận luồng hợp lệ vẫn hoạt động.

Không xóa log hoặc report cần để chứng minh lỗi. Cleanup tài nguyên thử nghiệm và retention evidence là hai hoạt động riêng.

## 25. Những sai lầm thường gặp

- **Coi tool timeout là sạch:** thiếu kết quả bị hiểu thành pass.
- **Dùng default allow khi policy service lỗi:** bypass gate.
- **Dùng report cũ:** kết quả không thuộc artifact hiện tại.
- **Chỉ kiểm tra exception lúc scan:** exception có thể hết hạn trước deploy.
- **Không kiểm tra revocation:** exception bị thu hồi vẫn được cache sử dụng.
- **Retry vô hạn:** job treo hoặc tạo side effect lặp.
- **Retry với artifact/tag mới:** thay input mà không đánh giá lại.
- **Không phân biệt finding và tool failure:** báo cáo sai nguyên nhân.
- **Cho exception scope rộng:** một finding bypass nhiều release.
- **Không kiểm tra TOCTOU:** approval và artifact có thể đổi trước hành động.
- **Không kiểm tra side effect:** gate báo deny nhưng publish/deploy vẫn xảy ra.
- **Không audit reason code:** không thể tái lập decision.

## 26. Tiêu chí hoàn thành

Bài thực hành đạt khi:

1. Gate có state machine phân biệt pass, deny, failed, incomplete, unavailable và pending.
2. Chỉ kết quả đã xác minh mới được phép đi tiếp.
3. Tool outage và policy service outage giữ release ở trạng thái blocked.
4. Timeout/retry có giới hạn và không đổi input âm thầm.
5. Report được ràng buộc với đúng commit và artifact digest.
6. Exception có owner, approval, scope và expiry.
7. Expiry/revocation được kiểm tra tại thời điểm promotion/deploy.
8. Cache stale không được dùng cho policy hoặc exception.
9. TOCTOU giữa gate và deployment được kiểm tra.
10. Retry/idempotency không tạo duplicate publish/deploy.
11. Emergency override có authority, scope, expiry và audit.
12. Negative test chứng minh không có side effect khi gate deny.
13. Audit record có policy version, principal, reason và correlation ID.
14. Fault injection chỉ chạy trong sandbox.
15. Cleanup và positive regression hoàn tất.
16. Mọi trạng thái inconclusive có owner và hướng xử lý.

Nếu một kiểm tra bắt buộc không thể hoàn tất, trạng thái phải là blocked/unavailable/incomplete. Không báo gate đạt chỉ vì workflow kết thúc thành công hoặc không có finding được trả về.

## 27. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế gate và xử lý lỗi:

- **NIST SP 800-53 Rev. 5:** access control, audit, configuration management và system integrity.
- **NIST SP 800-53A Rev. 5:** phương pháp kiểm tra và đánh giá control.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** security checks trong build/release.
- **OWASP CI/CD Security Cheat Sheet:** bảo vệ pipeline, credential, artifact và deployment.
- **SLSA:** provenance và builder verification.
- **in-toto Attestation Framework:** kiểm chứng bằng chứng supply chain.
- **Open Policy Agent documentation:** policy decision, test và bundle management.
- **NIST SP 800-61:** incident handling khi gate phát hiện hoặc không thể xác minh rủi ro.

Tên trạng thái, retry contract, exception schema và cách cache policy phụ thuộc nền tảng. Hãy kiểm tra tài liệu hiện hành và xác minh behavior bằng fault injection trong sandbox. Mục tiêu là gate chỉ cho phép khi có bằng chứng đầy đủ, đúng đối tượng và còn hiệu lực; công cụ lỗi hoặc ngoại lệ hết hạn không được mở đường cho artifact chưa được kiểm chứng.
