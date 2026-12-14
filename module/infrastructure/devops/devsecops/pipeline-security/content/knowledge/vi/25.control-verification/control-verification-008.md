# Xác minh công cụ lỗi hoặc không tạo báo cáo không bị coi là quét đạt

Một security scan chỉ có giá trị khi công cụ đã chạy đúng, đánh giá đúng đối tượng, tạo bằng chứng hợp lệ và kết quả được policy engine diễn giải thành quyết định rõ ràng. Pipeline không được coi một lần quét là đạt chỉ vì job scanner kết thúc, không tìm thấy report, trả về danh sách finding rỗng hoặc không phát ra lỗi dễ thấy. **Không có bằng chứng quét hợp lệ nghĩa là chưa biết trạng thái bảo mật**, không phải không có lỗ hổng.

Trong `DEVSECOPS_PIPELINE_SECURITY`, kết quả scanner cần được kiểm chứng độc lập với exit status của job. Gate phải xác minh danh tính công cụ, phiên bản, target digest/commit, thời điểm, trạng thái thực thi, coverage, tính toàn vẹn của report và policy revision. Nếu công cụ lỗi, timeout, bị bỏ qua, quét sai target, tạo report rỗng bất thường hoặc không tạo report, trạng thái phải là `UNKNOWN`, `INCOMPLETE` hoặc `ERROR` và hành động phát hành phải được giữ lại theo policy.

Nguyên tắc cốt lõi: **finding bằng không chỉ có nghĩa là scanner không báo finding trong phạm vi nó đã quét; nó không chứng minh scanner đã chạy thành công hoặc đối tượng an toàn**. Chỉ đưa ra quyết định `PASS` khi có bằng chứng đầy đủ và hợp lệ cho đúng target, cùng policy cho phép.

## 1. Phân biệt trạng thái thực thi, report và quyết định bảo mật

Không gộp mọi kết quả vào một trường `success`. Ít nhất cần tách ba lớp:

| Lớp | Câu hỏi | Ví dụ trạng thái |
|---|---|---|
| Thực thi công cụ | Scanner có được khởi chạy và chạy đến trạng thái kết thúc hợp lệ không? | `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `NOT_STARTED` |
| Bằng chứng scan | Report có tồn tại, đọc được, đúng schema, đúng target và đủ coverage không? | `VALID`, `MISSING`, `EMPTY_UNEXPECTED`, `INVALID`, `PARTIAL`, `STALE`, `WRONG_TARGET` |
| Quyết định policy | Có đủ bằng chứng để cho phép hành động tiếp theo không? | `PASS`, `FAIL`, `HOLD`, `UNKNOWN`, `EXEMPTED` |

Ví dụ, scanner có thể chạy thành công và phát hiện critical finding: execution là `SUCCEEDED`, report là `VALID`, policy decision là `FAIL`. Ngược lại, job có thể kết thúc với exit code 0 nhưng report không được tạo: execution metadata có thể là `SUCCEEDED` theo wrapper, report là `MISSING`, policy decision phải là `UNKNOWN` hoặc `HOLD`.

Không dùng `0 findings` làm trạng thái của scan. Số finding là dữ liệu của report hợp lệ; nó không thay thế execution status, coverage hoặc validity.

## 2. Mô hình trạng thái chuẩn cho security scan

Một mô hình thống nhất giúp CI, scanner adapter, evidence collector và policy gate không diễn giải khác nhau.

| Trường | Ý nghĩa | Giá trị ví dụ |
|---|---|---|
| `execution_status` | Trạng thái tiến trình scanner | `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `NOT_STARTED` |
| `report_status` | Trạng thái report được phát hành | `PRESENT`, `MISSING`, `EMPTY`, `INVALID`, `PARTIAL` |
| `target_status` | Report có tham chiếu đúng đối tượng cần scan không | `MATCH`, `MISMATCH`, `UNKNOWN` |
| `coverage_status` | Phạm vi yêu cầu có được đánh giá đầy đủ không | `COMPLETE`, `PARTIAL`, `NOT_APPLICABLE`, `UNKNOWN` |
| `freshness_status` | Tool/ruleset/data có đáp ứng yêu cầu hiện tại không | `CURRENT`, `STALE`, `UNKNOWN` |
| `integrity_status` | Report có toàn vẹn và đến từ producer được xác thực không | `VERIFIED`, `FAILED`, `UNKNOWN` |
| `policy_decision` | Gate cho phép hành động hay không | `PASS`, `FAIL`, `HOLD`, `UNKNOWN`, `EXEMPTED` |

Schema thực tế có thể dùng tên khác, nhưng phải bảo toàn các khác biệt này. Không suy ra trạng thái thiếu từ giá trị mặc định `false`, `0` hoặc chuỗi rỗng.

## 3. Điều kiện tối thiểu để một scan được coi là hợp lệ

Trước khi gate có thể đánh giá finding, cần xác minh các điều kiện sau:

- Scanner được gọi đúng binary/container/action đã được phê duyệt.
- Phiên bản tool và ruleset/database version được ghi nhận.
- Target được chỉ định bằng commit SHA, artifact digest hoặc resource snapshot ổn định.
- Scanner đã hoàn tất, không timeout, cancel hoặc bị kill ngoài dự kiến.
- Report tồn tại, đọc được, parse được và đúng schema được hỗ trợ.
- Report tham chiếu đúng target, project và run/job/attempt.
- Coverage đáp ứng phạm vi bắt buộc; không có component/file/manifest bắt buộc bị bỏ qua không giải thích.
- Report được phát hành bởi scanner identity hoặc adapter đã xác thực.
- Digest/chữ ký hoặc metadata integrity của report được xác minh khi cơ chế hỗ trợ.
- Policy engine có đủ context và policy revision hiện hành để đánh giá.

Thiếu một điều kiện bắt buộc thì scan không được chuyển thành `PASS`. Có thể phân loại nguyên nhân là `UNKNOWN`, `INCOMPLETE` hoặc `ERROR`, nhưng phải giữ gate theo hành vi đã định.

## 4. Vì sao report không tồn tại không phải là report sạch

Không có file report có thể xuất phát từ nhiều nguyên nhân hoàn toàn khác nhau:

- Scanner không được khởi chạy do dependency, image pull hoặc permission failure.
- Scanner khởi chạy nhưng crash trước khi ghi output.
- Job bị timeout hoặc runner bị thu hồi.
- Output path sai, volume không mount hoặc artifact upload thất bại.
- Scanner không hỗ trợ target nhưng wrapper vẫn trả exit code 0.
- Report bị xóa bởi cleanup, retention hoặc bước upload.
- Adapter không nhận được response hoặc không parse được format mới.
- Scanner chạy ở một branch/job khác, không phải lần chạy hiện tại.
- Một bước điều kiện bị skip ngoài ý muốn.

Không thể phân biệt các tình huống này bằng việc đếm finding. Nếu report thiếu, pipeline không có cơ sở để kết luận không có finding. Gate phải đánh dấu evidence gap và giữ hành động phụ thuộc vào kết quả đó.

## 5. Phân biệt report rỗng hợp lệ và report rỗng bất thường

Một report không có finding có thể hợp lệ nếu scanner hoàn tất và schema cho biết rõ target đã được đánh giá. Nhưng file rỗng 0 byte, JSON object rỗng hoặc danh sách finding trống không kèm execution/coverage metadata không đủ chứng minh điều đó.

| Dạng output | Cách diễn giải |
|---|---|
| Report hợp lệ, có target, tool version, completion metadata, coverage và `findings: []` | Có thể đánh giá policy với số finding bằng 0 |
| File 0 byte | `EMPTY_UNEXPECTED`; không phải scan pass |
| JSON `{}` hoặc YAML không có schema/target/status | `INVALID` hoặc `UNKNOWN` |
| Report chỉ có header, thiếu completion marker | `PARTIAL` hoặc `INVALID` |
| Report có `findings: []` nhưng scan status là failed | `INVALID` cho mục đích pass gate |
| Report của target khác | `WRONG_TARGET`; không áp dụng cho release hiện tại |

Nếu scanner định nghĩa report rỗng là kết quả hợp lệ, adapter phải kiểm tra các metadata khác chứng minh scan đã hoàn tất. Không chấp nhận một file rỗng chỉ vì file tồn tại.

## 6. Định danh target bằng commit hoặc digest

Gate phải biết chính xác đối tượng nào đã được quét. Branch, tag, tên package hoặc image tag có thể thay đổi sau khi scan.

Đối với source scan, lưu repository ID, commit SHA đầy đủ, ref và workflow revision liên quan. Đối với binary/package/container, lưu content digest và registry/repository. Đối với IaC, lưu digest của plan hoặc snapshot được đánh giá. Đối với deployment configuration, lưu manifest/config revision và environment target.

Không chấp nhận report chỉ có tên `main`, `latest`, `release` hoặc `service-api:stable` nếu không thể ánh xạ tới revision/digest bất biến. Nếu build tạo nhiều artifact, mỗi report phải chỉ rõ artifact digest tương ứng.

## 7. Xác minh report thuộc đúng run và attempt

Một report cũ hoặc report từ job khác có thể vô tình được ghép vào run hiện tại nếu pipeline dùng đường dẫn dùng chung hoặc tên file cố định.

Mỗi report cần liên kết với:

- CI provider/project ID.
- `run_id`, `job_id` và `attempt_id`.
- Scanner producer identity và tool version.
- Target commit/digest.
- Report ID, creation time và completion time.
- Report content digest hoặc immutable object version.

Không lấy report mới nhất trong thư mục chung làm report của lần chạy hiện tại. Hãy dùng object ID/manifest do run tạo ra, giới hạn storage path theo run/attempt và xác minh quan hệ parent.

## 8. Kiểm tra freshness của scanner và dữ liệu phát hiện

Một scanner có thể chạy thành công nhưng sử dụng ruleset, vulnerability database hoặc policy đã quá cũ. Freshness là điều kiện riêng với execution success.

Record nên có:

- Scanner name, version và image digest.
- Ruleset/plugin/signature database version.
- Database build/update timestamp.
- Thời điểm scan bắt đầu và hoàn tất.
- Policy profile và revision.
- Freshness threshold theo loại scan.

Nếu database không thể cập nhật, scanner vẫn có thể tạo report nhưng freshness phải là `STALE` hoặc `UNKNOWN`. Gate áp dụng chính sách tương ứng; không tự coi report cũ là pass chỉ vì không có finding.

## 9. Kiểm tra coverage và phạm vi bị bỏ qua

Report có thể hợp lệ về cú pháp nhưng scanner chỉ đánh giá một phần target. Ví dụ, SCA không đọc được một manifest, SAST bỏ qua generated source, container scanner không truy cập được một layer hoặc IaC scanner không phân tích module được tải động.

Coverage cần chỉ ra:

- Target inventory dự kiến và số lượng thực tế đã phân tích.
- File, module, package, layer, image platform hoặc resource được scan.
- Thành phần bị skip/exclude và lý do.
- Parser/engine errors và unsupported constructs.
- Scan depth/profile và giới hạn đã cấu hình.
- Tỷ lệ coverage nếu có định nghĩa có ý nghĩa.

Không chỉ dùng phần trăm coverage tổng hợp nếu một thành phần critical bị bỏ qua. Policy có thể yêu cầu coverage 100% cho nhóm target bắt buộc hoặc có rule riêng cho exclusion được phê duyệt.

## 10. Kiểm chứng tính toàn vẹn và nguồn phát report

Một report có thể bị thay thế, sửa hoặc giả mạo nếu lưu trong workspace có thể ghi bởi job không tin cậy. Gate nên lấy report từ nơi lưu trữ có producer identity và integrity metadata.

Kiểm soát:

- Scanner adapter phát hành report ID và content digest.
- Collector xác thực workload identity của producer.
- Report lưu ở object storage riêng, có version/immutable controls phù hợp.
- Gate kiểm tra digest hoặc signature/attestation nếu có.
- Report metadata được liên kết với run/job/attempt và target.
- Job untrusted không được ghi đè report authoritative hoặc policy decision.
- Audit việc đọc, export, overwrite, delete và thay đổi retention.

Hash chứng minh nội dung không đổi kể từ khi hash được tính và bảo vệ. Nó không tự chứng minh scanner thực sự đã chạy; cần tin cậy producer và control plane.

## 11. Quy tắc quyết định: PASS, FAIL, HOLD và UNKNOWN

Một decision model rõ ràng tránh biến mọi lỗi kỹ thuật thành trạng thái thành công.

| Điều kiện | Decision gợi ý | Hành động |
|---|---|---|
| Scan hoàn tất, report hợp lệ, target đúng, coverage/freshness đạt, policy không có finding vượt ngưỡng | `PASS` | Cho phép bước tiếp theo theo policy |
| Scan hợp lệ và finding vi phạm ngưỡng | `FAIL` | Chặn promotion/deployment; tạo remediation record |
| Scanner lỗi, timeout, report thiếu/sai hoặc target không xác minh được | `UNKNOWN` hoặc `HOLD` | Giữ artifact ở trạng thái candidate/quarantine; không release |
| Scan hoàn tất một phần, thiếu coverage bắt buộc | `HOLD` | Chờ scan bổ sung hoặc xử lý exclusion theo policy |
| Có exception được phê duyệt, còn hạn và đúng scope | `EXEMPTED` hoặc `PASS_WITH_EXCEPTION` | Cho phép đúng hành động và ghi đầy đủ exception |
| Scanner không áp dụng cho target theo policy được version hóa | `NOT_APPLICABLE` | Chỉ bỏ gate khi exemption-by-design đã được phê duyệt |

Không gán `PASS` cho `UNKNOWN`. Nếu hệ thống CI chỉ hỗ trợ exit code, adapter phải ánh xạ `FAIL`, `HOLD` và `UNKNOWN` thành trạng thái job khác 0 hoặc trạng thái gate không cho phép release.

## 12. Fail closed cho hành động phát hành quan trọng

Với production deployment, artifact signing, release publication hoặc promotion sang trust zone cao hơn, thiếu evidence bắt buộc phải ngăn hành động. Đây là fail-closed behavior: khi không xác minh được trạng thái kiểm soát, hệ thống giữ hành động ở trạng thái chờ hoặc từ chối.

Fail closed không có nghĩa mọi pipeline phải dừng vĩnh viễn khi scanner tạm lỗi. Có thể retry, chuyển sang scanner dự phòng đã được phê duyệt hoặc mở quy trình exception có kiểm soát. Nhưng không được tự động biến lỗi scanner thành pass để giữ throughput.

Định nghĩa rõ hành vi theo từng action: build artifact nội bộ có thể tiếp tục ở trạng thái candidate; publish public hoặc deploy production cần gate hợp lệ. Artifact chưa pass phải được gắn trạng thái và không thể được downstream job dùng như release-approved.

## 13. Không dùng `continue-on-error` để bỏ qua gate

Một số CI platform cho phép job tiếp tục dù scanner trả lỗi. Điều này có thể hữu ích để thu thập thêm diagnostics, nhưng trạng thái job được phép tiếp tục không đồng nghĩa gate được pass.

Nếu dùng `continue-on-error`:

- Lưu exit code gốc của scanner.
- Lưu trạng thái job wrapper và trạng thái scan riêng.
- Đặt gate evaluator thành job bắt buộc, phụ thuộc scanner result và report validation.
- Gate evaluator phải fail/hold nếu scanner lỗi hoặc report không hợp lệ.
- Release job chỉ phụ thuộc vào gate evaluator thành công.
- Không cho người dùng nhầm lẫn workflow xanh với security approval.

Không cấu hình scanner là optional trong release workflow nếu không có policy exception được quản lý. Nếu scanner là advisory, phải ghi rõ đây không phải security gate bắt buộc.

## 14. Xử lý exit code của scanner

Exit code có thể biểu diễn finding, lỗi công cụ hoặc lỗi cấu hình tùy scanner. Không áp dụng một quy tắc chung `0=clean`, `1=vulnerability`, `other=error` nếu chưa xác minh semantics của phiên bản tool.

Mỗi adapter cần:

- Document mapping exit code theo scanner/version.
- Phân biệt finding threshold với execution failure.
- Giữ raw exit code và normalized status.
- Xác minh report độc lập với exit code.
- Xử lý code chưa biết là `UNKNOWN`/`ERROR`.
- Kiểm thử mapping khi nâng cấp scanner.

Một tool có thể trả non-zero vì finding nhưng report hoàn chỉnh; policy evaluator vẫn cần đọc report để đưa ra decision. Ngược lại, exit code 0 không đủ nếu report thiếu hoặc target mismatch.

## 15. Xử lý timeout, cancellation và runner interruption

Timeout không phải scan pass. Job có thể bị kill sau khi scanner đã quét một phần, trước khi report được flush hoặc upload.

Khi timeout/cancel:

- Ghi timeout threshold, elapsed time và termination reason.
- Xác định scanner có phát report partial hay không.
- Đánh dấu `execution_status=TIMED_OUT` hoặc `CANCELLED`.
- Đánh dấu report `PARTIAL` nếu không có completion evidence.
- Không dùng report partial để thỏa gate đầy đủ.
- Retry trên runner sạch theo policy và cùng target digest.
- Giữ attempt history để điều tra runner instability.

Nếu scanner có checkpoint/resume, chỉ chấp nhận kết quả sau khi tool xác nhận resume hoàn tất và report chỉ rõ coverage/attempt lineage. Không nối các report partial bằng cách cộng finding count mà không có semantics được xác minh.

## 16. Xử lý lỗi xác thực, quyền và truy cập target

Scanner có thể chạy nhưng không đọc được repository, registry, artifact hoặc cloud resource do credential hết hạn, scope thiếu hoặc authorization bị từ chối.

Các lỗi này phải được phân loại rõ:

- `AUTHENTICATION_FAILED`: không xác thực được principal.
- `AUTHORIZATION_DENIED`: principal không có quyền trên target.
- `TARGET_UNAVAILABLE`: target không truy cập được.
- `TARGET_NOT_FOUND`: target reference sai hoặc không tồn tại.
- `UNSUPPORTED_TARGET`: scanner không hỗ trợ loại target.
- `PARTIAL_ACCESS`: chỉ đọc được một phần inventory.

Không diễn giải `access denied` hoặc `not found` thành không có finding. Ghi source identity, target reference và request ID đã redact để operator điều tra. Không mở rộng quyền scanner tự động vượt quá scope dự kiến chỉ để làm scan pass.

## 17. Xử lý lỗi parser và định dạng report

Scanner có thể nâng cấp schema, thêm enum hoặc đổi field. Adapter cũ có thể parse thất bại hoặc bỏ qua finding mới mà không báo lỗi rõ.

Biện pháp:

- Pin và ghi report schema version.
- Validate required fields, data types và enum.
- Reject/quarantine schema version chưa hỗ trợ.
- Không bỏ qua field finding không nhận diện nếu field đó ảnh hưởng severity/target.
- Kiểm tra số lượng target/finding và completion marker.
- Test adapter bằng fixture của từng tool version.
- Rollout nâng cấp scanner/adapter theo canary.

Nếu parser không hiểu report, trạng thái là `INVALID` hoặc `UNKNOWN`; không tạo report rỗng giả để job downstream chạy tiếp.

## 18. Phát hiện report bị cắt cụt hoặc ghi dở

Một file có thể tồn tại nhưng chưa được flush hoàn chỉnh. Dấu hiệu gồm JSON/YAML parse error, thiếu footer, record count không khớp, checksum không đúng hoặc upload object chưa hoàn tất.

Không đọc file ngay khi scanner process vẫn đang chạy trừ khi protocol hỗ trợ streaming và có framing rõ. Sau khi process kết thúc:

- Xác nhận process completion và exit status.
- Xác nhận upload/close event thành công.
- Parse toàn bộ document.
- Kiểm tra schema, footer/manifest và record count nếu có.
- Tính digest sau khi object hoàn chỉnh.
- So sánh byte size/count với metadata producer.
- Đánh dấu partial nếu bất kỳ kiểm tra nào thất bại.

Không chấp nhận file tồn tại hoặc có header như bằng chứng report hoàn chỉnh.

## 19. Phát hiện report cũ hoặc bị tái sử dụng

Workspace/cache dùng chung có thể khiến report của run trước xuất hiện trong run mới. Đây là lỗi nghiêm trọng vì report cũ có thể sạch trong khi source/artifact hiện tại chưa được scan.

Ngăn ngừa:

- Tạo output path mới theo run/job/attempt hoặc object ID.
- Xóa/khởi tạo thư mục output trước scan theo cách an toàn.
- Không dùng cache key chỉ dựa trên tên branch hoặc file path.
- Gắn target digest, scanner version, run ID và creation time vào report.
- Xác minh freshness và parent run trước khi gate.
- Không fallback sang report gần nhất khi report hiện tại thiếu.

Nếu report ID hoặc target digest không khớp, đánh dấu `STALE`/`WRONG_TARGET` và giữ gate.

## 20. Xử lý scanner bị skip hoặc điều kiện không được thỏa

Một job scanner có thể bị skip do `if`, path filter, branch rule, manual approval hoặc dependency job bị skip. CI có thể vẫn hiển thị pipeline thành công nếu job đó không bắt buộc.

Định nghĩa rõ:

- Loại thay đổi nào yêu cầu loại scan nào.
- Path filter nào được policy cho phép.
- Ai được phép skip/manual override.
- Job downstream nào bắt buộc phải chờ scan gate.
- Cách ghi `NOT_APPLICABLE` và bằng chứng điều kiện skip.
- Cách phát hiện job bị skip ngoài dự kiến.

Nếu scan bị skip nhưng policy yêu cầu, decision phải là `HOLD` hoặc `UNKNOWN`. Chỉ dùng `NOT_APPLICABLE` khi rule xác định rõ target không thuộc phạm vi và rule đó được quản lý/version hóa.

## 21. Kiểm tra điều kiện `NOT_APPLICABLE`

`NOT_APPLICABLE` không phải lối thoát để bỏ scanner. Cần một policy xác định rõ loại target nào không cần scan và lý do.

Một record exemption-by-design nên có:

- Target type và scope cụ thể.
- Rule/policy ID và revision.
- Điều kiện kỹ thuật có thể xác minh.
- Owner chịu trách nhiệm.
- Thời điểm đánh giá và thời hạn review.
- Các control thay thế nếu có.
- Decision producer và evidence reference.

Ví dụ, một repository chỉ chứa tài liệu có thể không cần container image scan nếu không tạo image. Nhưng vẫn có thể cần secret scan hoặc scan dependency theo policy. Không dùng một `NOT_APPLICABLE` chung cho toàn bộ security checks.

## 22. Security gate phải độc lập với job scanner

Nếu chính job scanner tự ghi `gate=PASS` vào file trong workspace mà nó kiểm soát, một lỗi hoặc script bị sửa có thể giả mạo kết quả. Tách scanner execution khỏi policy decision:

1. Scanner chạy với quyền đọc target cần thiết.
2. Scanner adapter phát report và execution metadata.
3. Evidence collector xác thực producer, target, schema và integrity.
4. Policy evaluator đọc report đã xác minh và policy revision.
5. Gate service phát decision record có ID riêng.
6. Release/deploy controller chỉ chấp nhận decision hợp lệ cho đúng artifact/action.

Job untrusted không được sửa policy, giả mạo report metadata hoặc ghi đè gate decision. Quyền phát hành decision cần nằm trong control plane được bảo vệ.

## 23. Gắn gate decision với artifact và hành động cụ thể

Một scan pass không có nghĩa mọi hành động tương lai đều được phép. Decision cần có subject và scope rõ:

- Artifact digest hoặc source commit được đánh giá.
- Loại scan và report ID.
- Policy ID/revision và scanner/ruleset version.
- Action được phép: publish, sign, promote hoặc deploy.
- Environment/channel/target được phép.
- Thời hạn hiệu lực hoặc freshness boundary.
- Exception reference nếu có.

Nếu artifact digest thay đổi do rebuild, repackage hoặc transform, decision cũ không tự động áp dụng. Downstream cần scan lại hoặc có policy xác định rõ bằng chứng nào vẫn còn hiệu lực.

## 24. Kiểm soát việc fail-open và override

Fail-open nghĩa là cho phép hành động khi không thể xác minh gate. Với release production, đây thường là rủi ro lớn vì lỗi scanner bị hiểu nhầm thành trạng thái sạch.

Nếu tổ chức cần cơ chế override khẩn cấp, hãy yêu cầu:

- Incident/change ID và lý do kinh doanh cụ thể.
- Người yêu cầu và approver độc lập.
- Artifact digest, target environment và action chính xác.
- Thời hạn ngắn, tự hết hiệu lực.
- Phạm vi tối thiểu và control bù.
- Ghi decision là `EXEMPTED`/`OVERRIDDEN`, không đổi report thành pass.
- Audit đầy đủ và hậu kiểm sau khi hành động hoàn tất.

Không cho phép override vô thời hạn, wildcard target hoặc approval do cùng principal thực thi. Không tạo ngoại lệ để che việc scanner không được cấu hình hoặc report bị mất lặp lại.

## 25. Quy trình retry scanner an toàn

Retry có thể giải quyết lỗi tạm thời nhưng cũng có thể che instability hoặc tạo report khác nhau. Định nghĩa retry policy theo lỗi:

- Retry lỗi hạ tầng tạm thời như registry/network transient theo giới hạn.
- Không retry vô hạn với lỗi policy, unsupported target hoặc authorization denied.
- Mỗi lần retry có attempt ID và log riêng.
- Dùng cùng target digest/commit đã pin.
- Không reuse report của attempt trước trừ khi protocol hỗ trợ resume và lineage được chứng minh.
- Giới hạn concurrency để không gây quá tải scanner service.
- Sau số lần retry tối đa, trạng thái là `ERROR`/`HOLD`, không phải `PASS`.

Ghi retry reason, delay, attempt count và final decision. Nếu một attempt pass và attempt sau lỗi, policy cần xác định attempt nào authoritative; không âm thầm chọn report sạch hơn.

## 26. Scanner dự phòng và nhiều scanner

Có thể dùng scanner dự phòng khi dịch vụ chính unavailable, nhưng chỉ khi công cụ thay thế được phê duyệt cho cùng loại target và policy. Không thể thay thế một scan bắt buộc bằng một tool không đánh giá cùng phạm vi.

Trước khi failover, xác minh:

- Tool/adapter nằm trong approved inventory.
- Target type và scan scope tương đương theo policy.
- Ruleset/database freshness đáp ứng yêu cầu.
- Report schema và evidence có thể kiểm chứng.
- Policy mapping severity/finding không bị thay đổi ngoài ý muốn.
- Decision ghi rõ scanner nào đã được dùng.

Nếu không có scanner dự phòng phù hợp, giữ release. Không coi scanner availability check hoặc health endpoint là bằng chứng đã quét target.

## 27. Kiểm tra health của scanner service

Health check cho biết service có thể nhận request, nhưng không chứng minh một lần scan cụ thể đã hoàn tất và tạo report hợp lệ.

Phân biệt:

- Liveness: process/service còn sống.
- Readiness: service sẵn sàng nhận request.
- Dependency health: database/ruleset/registry cần thiết khả dụng.
- Scan completion: job cụ thể đã hoàn tất.
- Evidence validation: report của job cụ thể đã hợp lệ.

Không dùng HTTP 200 từ scanner API làm gate pass. Cần đợi job/result ID cụ thể, poll trạng thái đến terminal state và tải report đã xác minh.

## 28. Giám sát drift và thay đổi hành vi scanner

Nâng cấp scanner, adapter, plugin hoặc policy có thể thay đổi số finding, schema, coverage và exit code semantics. Drift cần được phát hiện trước khi ảnh hưởng toàn bộ release.

Thực hành:

- Pin tool image/action theo digest hoặc immutable version.
- Lưu version và ruleset metadata trong report.
- Chạy canary trên corpus kiểm thử được quản lý.
- So sánh schema, coverage và kết quả giữa version cũ/mới.
- Alert khi report count/size giảm đột ngột hoặc tỷ lệ empty report tăng.
- Theo dõi execution failure, timeout và parser error theo version.
- Rollback scanner/adapter khi regression được xác nhận.

Số finding giảm không tự động là regression; có thể do remediation hoặc ruleset change. Cần đối chiếu target, coverage, version và corpus baseline trước khi kết luận.

## 29. Kiểm tra report bằng schema và invariant

Validator nên kiểm tra nhiều hơn việc parse thành công:

- Schema version được hỗ trợ.
- Required fields và kiểu dữ liệu hợp lệ.
- Tool identity/version và report ID tồn tại.
- Target identity khớp request.
- Run/job/attempt relationship khớp CI control plane.
- Completion marker/status là terminal success.
- Coverage đáp ứng policy.
- Findings có rule ID, severity và target/location hợp lệ.
- Report timestamp không nằm ngoài giới hạn hợp lý.
- Digest/integrity metadata khớp object đã lưu.
- Không có field unknown làm mất dữ liệu quan trọng khi parse.

Nếu validator phải bỏ qua field quan trọng, report không đủ tin cậy để pass. Giữ nguyên raw object trong restricted storage nếu cần điều tra parser, và phát sanitized validation error.

## 30. Ví dụ record kết quả scan có thể kiểm chứng

Ví dụ JSON dưới đây thể hiện scan hoàn tất, report hợp lệ và policy decision riêng:

```json
{
  "schema_version": "1.0",
  "scan_id": "scan-4821",
  "run_id": "run-9912",
  "job_id": "job-sca",
  "attempt_id": "attempt-1",
  "scanner": {
    "name": "approved-sca-adapter",
    "version": "4.2.1",
    "image_digest": "sha256:<scanner-image-digest>",
    "ruleset_version": "2026.12"
  },
  "target": {
    "type": "container-image",
    "digest": "sha256:<artifact-digest>"
  },
  "execution": {
    "status": "SUCCEEDED",
    "started_at": "2026-12-14T10:00:00Z",
    "completed_at": "2026-12-14T10:03:12Z",
    "exit_code": 0
  },
  "report": {
    "status": "VALID",
    "report_id": "report-4821",
    "content_digest": "sha256:<report-digest>",
    "coverage_status": "COMPLETE",
    "findings": []
  },
  "policy": {
    "id": "release-security-gate",
    "revision": "v18",
    "decision": "PASS"
  }
}
```

Các ID, digest và thời điểm chỉ là placeholder. Trong hệ thống thật, metadata execution phải đến từ CI/scanner control plane, target digest phải được xác minh và decision phải được phát hành bởi policy evaluator tin cậy. Không cho job tự khai tất cả trường rồi tự phê duyệt.

## 31. Ví dụ report thiếu và quyết định HOLD

Một scan job có exit code 0 nhưng report không tồn tại phải được biểu diễn rõ:

```json
{
  "scan_id": "scan-4822",
  "run_id": "run-9913",
  "target_digest": "sha256:<artifact-digest>",
  "execution_status": "SUCCEEDED",
  "report_status": "MISSING",
  "coverage_status": "UNKNOWN",
  "integrity_status": "UNKNOWN",
  "policy_decision": "HOLD",
  "reason_code": "REQUIRED_SCAN_EVIDENCE_MISSING"
}
```

Đây là trạng thái không đủ bằng chứng. Không được thay `report_status=MISSING` bằng `VALID` chỉ vì file upload step bị skip hoặc không có finding count.

## 32. Ví dụ report lỗi và quyết định UNKNOWN

Nếu scanner timeout hoặc parser không xác minh được report:

```yaml
scanId: scan-4823
targetDigest: sha256:<artifact-digest>
executionStatus: TIMED_OUT
reportStatus: PARTIAL
targetStatus: MATCH
coverageStatus: PARTIAL
freshnessStatus: CURRENT
integrityStatus: UNKNOWN
policyDecision: UNKNOWN
reasonCodes:
  - SCANNER_TIMEOUT
  - REPORT_COMPLETION_MARKER_MISSING
```

Policy có thể hiển thị `HOLD` thay vì `UNKNOWN` cho UI, nhưng không được biến kết quả này thành pass. Giữ report partial để chẩn đoán nếu retention/access policy cho phép; không dùng finding count partial để phê duyệt release.

## 33. Ví dụ gate evaluator độc lập

Pseudocode sau minh họa thứ tự xác minh trước khi đánh giá finding:

```text
function evaluate_scan(scan_request, execution, report, policy):
    if not verify_producer(execution.producer_identity):
        return HOLD("UNTRUSTED_PRODUCER")

    if execution.status != "SUCCEEDED":
        return HOLD("SCAN_NOT_COMPLETED")

    if report is missing:
        return HOLD("REPORT_MISSING")

    if not validate_schema(report):
        return HOLD("REPORT_INVALID")

    if report.target_digest != scan_request.target_digest:
        return HOLD("TARGET_MISMATCH")

    if not verify_report_integrity(report):
        return HOLD("REPORT_INTEGRITY_FAILED")

    if not coverage_satisfies_policy(report.coverage, policy):
        return HOLD("COVERAGE_INCOMPLETE")

    if not report_is_fresh(report, policy):
        return HOLD("REPORT_STALE")

    return evaluate_findings(report.findings, policy)
```

Đây là pseudocode, không phải implementation hoàn chỉnh. `evaluate_findings` chỉ chạy sau khi evidence đã hợp lệ. Thứ tự này ngăn một danh sách finding rỗng trong report sai target hoặc partial được diễn giải thành pass.

## 34. Ví dụ cấu hình CI: scanner có thể tiếp tục, gate vẫn bắt buộc

Ví dụ YAML trung lập minh họa tách job scan khỏi job gate:

```yaml
jobs:
  security_scan:
    steps:
      - name: Run scanner
        id: scan
        run: ./approved-scanner --target "$TARGET_DIGEST" --output scan-report.json
        continue-on-error: true
      - name: Publish execution metadata
        if: always()
        run: ./publish-scan-execution-metadata

  verify_security_gate:
    needs: [security_scan]
    if: always()
    steps:
      - name: Validate evidence and evaluate policy
        run: ./gate-evaluator --run-id "$RUN_ID" --required-target "$TARGET_DIGEST"

  publish_release:
    needs: [verify_security_gate]
    steps:
      - name: Publish approved artifact
        run: ./publish-artifact --digest "$TARGET_DIGEST"
```

Cú pháp là minh họa, không gắn với một CI vendor. Cấu hình thật phải bảo đảm `verify_security_gate` có thể đọc scanner result ngay cả khi job trước lỗi, nhưng bản thân gate phải trả trạng thái không thành công nếu evidence thiếu hoặc không hợp lệ. `publish_release` chỉ được chạy khi gate evaluator phát decision pass hợp lệ.

## 35. Xử lý exception có giới hạn

Exception không được biến lỗi scanner thành report pass. Nếu tổ chức cho phép release khẩn cấp khi scanner unavailable, lưu decision riêng `EXEMPTED` hoặc `OVERRIDDEN`.

Exception record cần có:

- Exception ID, requester và approver.
- Incident/change/ticket reference.
- Scanner/control bị lỗi và reason code.
- Artifact digest, source revision và environment/action cụ thể.
- Risk assessment và compensating controls.
- Thời điểm tạo, expiry và điều kiện thu hồi.
- Audit link tới decision và deployment result.
- Owner chịu trách nhiệm khắc phục scanner/control.

Không áp dụng exception cho mọi artifact hoặc mọi lần chạy sau đó. Không cho phép wildcard scope hoặc tự gia hạn mà không review. Khi hết hạn, gate phải quay về yêu cầu evidence hợp lệ.

## 36. Xử lý khi scanner unavailable trong thời gian dài

Nếu scanner service unavailable, đội platform cần có quy trình vận hành để tránh các nhóm tự bypass gate.

Các bước:

1. Ghi nhận incident và phạm vi scanner/control bị ảnh hưởng.
2. Giữ release action phụ thuộc vào scan ở trạng thái hold.
3. Xác định lỗi hạ tầng, quota, network, credential, database hoặc adapter.
4. Kiểm tra scanner dự phòng đã được phê duyệt nếu có.
5. Khôi phục service và chạy canary/health validation.
6. Re-run scan trên target digest đang chờ, không chỉ trên branch mới nhất.
7. Xác minh report và policy decision trước khi giải phóng release.
8. Review mọi exception/override đã dùng và thu hồi khi hết hiệu lực.
9. Ghi incident timeline, evidence gap và corrective action.

Không giải phóng toàn bộ hàng đợi release chỉ vì health endpoint đã xanh. Mỗi artifact cần scan evidence hợp lệ gắn với đúng digest.

## 37. Theo dõi các dấu hiệu scanner không hoạt động đúng

Các chỉ số vận hành giúp phát hiện scanner có thể đang fail silently:

- Tỷ lệ scan job thành công nhưng report missing/empty tăng.
- Report size hoặc finding count giảm đột ngột theo version/producer.
- Tỷ lệ `UNKNOWN`, `PARTIAL`, `STALE` hoặc `WRONG_TARGET` tăng.
- Scanner execution time bất thường hoặc timeout tăng.
- Tỷ lệ target inventory không khớp report inventory.
- Tỷ lệ job bị skip hoặc continue-on-error thay đổi.
- Parser/schema validation failure tăng sau upgrade.
- Report upload/digest verification failure.
- Số gate exception/override và thời gian tồn tại.
- Chênh lệch giữa scanner run count và gate evaluation count.

Alert cần có scanner version, project, target type, reason code và correlation ID. Không đưa raw report hoặc secret vào metrics. Theo dõi xu hướng theo thời gian; một tỷ lệ finding bằng 0 bất thường có thể là dấu hiệu scanner không đọc được target, nhưng cần điều tra cùng coverage và report validity.

## 38. Kiểm toán các lần scan bị thiếu hoặc không hợp lệ

Mỗi lần scan bắt buộc không tạo report cần để lại audit record đủ để điều tra, kể cả khi không có report content.

Audit record nên có:

- Run/job/attempt ID và target digest/commit.
- Scanner identity, version và policy requirement.
- Execution status, exit code, timeout/cancel reason.
- Report status và validation reason code.
- Coverage/freshness/integrity status.
- Gate decision và action bị giữ/chặn.
- Retry attempts và kết quả từng lần.
- Exception/override reference nếu có.
- Actor/service đã thay đổi cấu hình hoặc bỏ qua job.
- Thời gian phát hiện, khắc phục và re-evaluation.

Không chỉ ghi một dòng `scanner failed`. Cần đủ dữ liệu để chứng minh artifact không được phát hành khi chưa có bằng chứng, hoặc nếu có exception thì ai đã phê duyệt và phạm vi nào được cho phép.

## 39. Checklist xác minh scan trước khi PASS

Trước khi policy evaluator trả `PASS`, hãy xác nhận:

- [ ] Scanner identity, tool version và ruleset/database version được xác minh.
- [ ] Scanner process kết thúc thành công theo semantics của phiên bản đó.
- [ ] Report tồn tại, không rỗng bất thường và parse được.
- [ ] Schema version và required fields hợp lệ.
- [ ] Report gắn đúng run/job/attempt.
- [ ] Target commit/digest khớp đối tượng sắp publish/deploy.
- [ ] Report được phát hành bởi producer tin cậy và integrity được kiểm tra.
- [ ] Coverage đáp ứng yêu cầu; exclusion/unsupported target được xử lý rõ.
- [ ] Freshness đáp ứng policy.
- [ ] Findings được đánh giá bằng đúng policy revision.
- [ ] Không có timeout, cancel, parser error hoặc authorization gap chưa xử lý.
- [ ] Decision được phát hành độc lập với scanner job.
- [ ] Release action chỉ tiêu thụ decision còn hiệu lực cho đúng digest/scope.

## 40. Checklist xử lý lỗi hoặc report thiếu

Khi scanner lỗi, timeout, bị skip hoặc không tạo report:

- [ ] Đánh dấu execution/report/coverage state chính xác.
- [ ] Không chuyển finding count mặc định bằng 0 thành pass.
- [ ] Giữ decision ở `UNKNOWN`/`HOLD` hoặc `FAIL` theo policy.
- [ ] Lưu reason code, attempt ID và evidence gap.
- [ ] Kiểm tra output path, upload, permission và collector.
- [ ] Kiểm tra report cũ/cache hoặc report từ target khác.
- [ ] Retry có giới hạn trên cùng target digest nếu phù hợp.
- [ ] Chỉ dùng scanner dự phòng đã được phê duyệt.
- [ ] Nếu override, có approval, scope, expiry và audit đầy đủ.
- [ ] Re-run scan và xác minh evidence trước khi release.
- [ ] Review nguyên nhân gốc và sửa cấu hình gây lỗi lặp lại.

## 41. Nguyên tắc áp dụng

Một security scan chỉ được coi là hợp lệ khi scanner đã hoàn tất, report tồn tại và hợp lệ, target đúng, coverage/freshness đạt yêu cầu, integrity được xác minh và policy evaluator có đủ context. Tách execution status, report status và policy decision; phân biệt `findings: []` trong report hợp lệ với file rỗng, report thiếu, report partial hoặc report sai target. Exit code 0, health check HTTP 200 hoặc job màu xanh không tự chứng minh scan pass.

Khi scanner lỗi, timeout, bị skip, không có quyền đọc target, parser không hiểu report hoặc report không được tạo, ghi `UNKNOWN`/`HOLD` và ngăn publish/deploy phụ thuộc vào gate. Dùng retry có giới hạn hoặc scanner dự phòng được phê duyệt; exception phải có owner, approver, artifact digest, scope, expiry và audit riêng. Gate evaluator phải độc lập với job scanner và phát decision cho đúng digest/action. Chỉ giải phóng release sau khi có evidence scan đầy đủ, hợp lệ và được kiểm chứng.
