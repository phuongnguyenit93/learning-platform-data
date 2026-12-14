# Đánh giá tỷ lệ cảnh báo hữu ích và chi phí của dương tính giả

Trong module **DEVSECOPS_PIPELINE_SECURITY**, các công cụ SAST, SCA, secret scanning, IaC scanning, container scanning, DAST và policy-as-code tạo ra nhiều cảnh báo trong suốt vòng đời CI/CD. Một cảnh báo chỉ giúp giảm rủi ro khi nó phản ánh một vấn đề có thật, có đủ ngữ cảnh để người nhận hành động và được chuyển tới đúng người chịu trách nhiệm. Nếu công cụ tạo quá nhiều cảnh báo sai, trùng lặp hoặc không liên quan, đội phát triển sẽ mất thời gian phân loại, pipeline có thể bị chặn không cần thiết và các cảnh báo quan trọng dễ bị bỏ qua.

Đánh giá chất lượng cảnh báo cần xem cả độ chính xác của phát hiện và chi phí xử lý. Precision cho biết trong các cảnh báo được phát ra, tỷ lệ nào là phát hiện đúng; recall cho biết trong các vấn đề thực sự tồn tại, công cụ phát hiện được bao nhiêu. False-positive rate đo tỷ lệ trường hợp âm tính bị báo nhầm trên tổng số trường hợp âm tính. Các chỉ số này trả lời những câu hỏi khác nhau và phải được tính trên dữ liệu đã được phân loại đáng tin cậy.

Không nên tối ưu pipeline bằng cách giảm số lượng cảnh báo một cách máy móc. Một bộ rule quá lỏng có thể làm dashboard yên tĩnh nhưng bỏ sót lỗ hổng nghiêm trọng. Ngược lại, một bộ rule quá rộng có thể tạo ra nhiều finding ít giá trị, làm chậm release và gây alert fatigue. Mục tiêu là tăng tỷ lệ cảnh báo có thể hành động, giảm chi phí dương tính giả mà vẫn giữ khả năng phát hiện rủi ro quan trọng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt finding, alert, incident, false positive và risk acceptance.
- Tính và diễn giải precision, recall, false-positive rate, specificity và tỷ lệ cảnh báo hữu ích.
- Xây dựng quy trình triage có nhãn kết quả nhất quán và evidence.
- Ước tính chi phí thời gian, độ trễ release và chi phí cơ hội do cảnh báo sai.
- Phân tích chất lượng theo scanner, rule, severity, repository, service và môi trường.
- Điều chỉnh rule, threshold, scope và suppression mà không che giấu rủi ro.
- Thiết kế security gate theo mức độ nghiêm trọng, độ tin cậy và khả năng khai thác.
- Thiết lập feedback loop, thử nghiệm thay đổi và dashboard chất lượng cảnh báo.
- Tránh làm sai lệch số liệu do duplicate, thiếu nhãn, sample bias hoặc thay đổi cách đo.

## 1. Phân biệt finding, alert và vấn đề cần xử lý

Các công cụ bảo mật thường dùng từ finding hoặc alert theo cách khác nhau. Trước khi đo chất lượng, cần thống nhất đối tượng đang được đếm.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Raw finding | Kết quả kỹ thuật do scanner tạo ra | Một rule phát hiện hàm nguy hiểm trong source file. |
| Normalized finding | Finding đã được chuẩn hóa, gắn rule ID, subject và vị trí | Finding được liên kết với repository, commit và file cụ thể. |
| Alert | Thông báo được gửi tới người hoặc hệ thống cần phản hồi | Ticket hoặc thông báo cho owner của service. |
| Security issue | Vấn đề đã được xác nhận cần khắc phục hoặc quản lý rủi ro | Dependency có lỗ hổng và đang được sử dụng trong artifact release. |
| Incident | Sự kiện bảo mật đang hoặc đã gây ảnh hưởng cần xử lý theo quy trình incident | Secret bị lộ và có dấu hiệu bị sử dụng. |
| Risk acceptance | Quyết định có thẩm quyền chấp nhận rủi ro trong phạm vi/thời hạn | Finding chưa thể sửa ngay nhưng có owner và expiry. |

Một raw finding không nhất thiết tạo một alert riêng. Nhiều finding có thể được gộp thành một alert theo root cause hoặc service; một alert có thể liên kết nhiều finding. Khi đo precision và chi phí, phải xác định đơn vị đếm là finding, alert, ticket hay remediation task. Không trộn các đơn vị trong cùng mẫu số.

### Cảnh báo hữu ích không chỉ là cảnh báo đúng

Một finding có thể đúng về mặt kỹ thuật nhưng chưa đủ ngữ cảnh để người nhận hành động. Ví dụ, package có CVE nhưng không được đóng gói vào artifact phát hành; endpoint có thể truy cập trong test nhưng không được triển khai; secret pattern là chuỗi thử nghiệm trong fixture; hoặc rule chỉ ra API nguy hiểm nhưng dữ liệu đầu vào đã được validate ở lớp khác.

Để được xem là hữu ích, alert thường cần:

- Có bằng chứng đủ để xác nhận hoặc bác bỏ.
- Gắn với source, commit, artifact hoặc runtime target cụ thể.
- Có severity/confidence và ngữ cảnh exposure.
- Có owner hoặc nhóm chịu trách nhiệm.
- Nêu hành động tiếp theo và thời hạn xử lý.
- Không trùng với một issue đã được quản lý.

## 2. Confusion matrix và nhãn kết quả

Để tính các chỉ số, cần phân loại kết quả cảnh báo so với ground truth đã được xác minh.

| | Vấn đề thực sự tồn tại | Không có vấn đề thuộc phạm vi |
|---|---|---|
| Công cụ phát cảnh báo | True Positive (TP) | False Positive (FP) |
| Công cụ không phát cảnh báo | False Negative (FN) | True Negative (TN) |

- **TP:** công cụ phát hiện đúng một vấn đề thuộc phạm vi đo.
- **FP:** công cụ báo có vấn đề nhưng triage xác nhận không có vấn đề tương ứng trong phạm vi đã định nghĩa.
- **FN:** vấn đề thực sự tồn tại nhưng công cụ không phát hiện.
- **TN:** trường hợp không có vấn đề và công cụ không phát cảnh báo.

Trong thực tế, không phải mọi trường hợp không có alert đều được kiểm tra, nên TN và FN thường khó biết đầy đủ. Một đợt triage chỉ xem các alert có thể ước tính precision, nhưng không tự động cho biết recall. Muốn ước tính recall cần một tập kiểm thử có ground truth, review độc lập, seeded vulnerability hoặc phương pháp đánh giá coverage phù hợp.

Không gắn nhãn FP chỉ vì người nhận không sửa finding. Finding có thể đúng nhưng được chấp nhận rủi ro, hoãn xử lý, không có owner hoặc chưa đủ bằng chứng. Các trường hợp này cần nhãn riêng.

## 3. Các chỉ số cơ bản

Giả sử TP, FP, FN và TN đã được xác định trên cùng một tập dữ liệu và cùng một đơn vị đếm.

| Chỉ số | Công thức | Câu hỏi trả lời |
|---|---|---|
| Precision | TP / (TP + FP) | Trong các cảnh báo đã phát ra, bao nhiêu phần là đúng? |
| Recall | TP / (TP + FN) | Trong các vấn đề thực sự tồn tại, công cụ phát hiện được bao nhiêu? |
| False-positive rate (FPR) | FP / (FP + TN) | Trong các trường hợp không có vấn đề, bao nhiêu phần bị báo nhầm? |
| Specificity | TN / (TN + FP) | Công cụ nhận diện đúng trường hợp âm tính với tỷ lệ bao nhiêu? |
| False-negative rate (FNR) | FN / (FN + TP) | Trong các vấn đề thực sự tồn tại, bao nhiêu phần bị bỏ sót? |
| Alert rate | Số alert / số scan, commit hoặc artifact được kiểm tra | Mật độ cảnh báo theo một đơn vị hoạt động. |
| Actionable-alert rate | Alert được xác nhận có hành động cần thiết / alert đã triage | Tỷ lệ alert tạo ra hành động bảo mật có giá trị. |

Precision và recall là hai chỉ số thường được dùng cùng nhau. FPR cần có tập âm tính đủ đại diện; không thể tính đáng tin cậy chỉ từ danh sách alert. Alert rate không phải precision: một scanner có thể phát ít cảnh báo nhưng vẫn bỏ sót nhiều vấn đề.

### Ví dụ tính toán

Giả sử một tập đánh giá có 10.000 trường hợp đã được xác minh:

- TP = 90
- FP = 210
- FN = 10
- TN = 9.690

Kết quả:

- Precision = 90 / (90 + 210) = 30%.
- Recall = 90 / (90 + 10) = 90%.
- FPR = 210 / (210 + 9.690) ≈ 2,12%.
- Specificity = 9.690 / (9.690 + 210) ≈ 97,88%.

Precision chỉ 30% nghĩa là phần lớn alert trong tập này không được xác nhận là true positive. Recall 90% cho thấy phần lớn vấn đề trong tập ground truth đã được phát hiện. FPR thấp không mâu thuẫn với precision thấp: khi số trường hợp âm tính rất lớn so với số vấn đề thực sự, một tỷ lệ nhỏ của âm tính vẫn có thể tạo ra nhiều FP.

Không dùng ví dụ này làm mục tiêu chung cho mọi scanner. SAST, secret scanning và dependency scanning có base rate, mức độ rủi ro và cách xây dựng ground truth khác nhau.

## 4. Tỷ lệ cảnh báo hữu ích và khả năng hành động

Precision đo tính đúng của phát hiện, nhưng đội vận hành còn cần biết alert có giúp ra quyết định hay không. Có thể xây dựng chỉ số usefulness theo định nghĩa thống nhất.

Ví dụ một alert được xem là actionable khi:

- Có vấn đề đã được xác nhận hoặc có bằng chứng đủ mạnh để xử lý.
- Có tài sản/service/commit/artifact cụ thể bị ảnh hưởng.
- Có owner nhận trách nhiệm.
- Có hành động khắc phục, giảm thiểu hoặc risk acceptance cần thực hiện.
- Không phải duplicate của issue đang được quản lý.

Actionable-alert rate có thể tính:

    Actionable-alert rate =
      số alert đã triage và được xác nhận cần hành động
      / tổng số alert đã triage

Định nghĩa này phải nêu rõ cách xử lý risk accepted, duplicate, inconclusive và out-of-scope. Nên báo cáo riêng các nhóm đó thay vì thay đổi mẫu số tùy ý để làm tỷ lệ đẹp hơn.

Một alert có thể là true positive nhưng không actionable ngay, ví dụ finding trong code chưa được triển khai. Nó vẫn có thể quan trọng cho backlog hoặc release gate. Tách tính đúng của finding khỏi khả năng cần hành động ngay để không làm mất thông tin.

## 5. Dương tính giả đến từ đâu?

FP có thể bắt nguồn từ giới hạn của scanner, thiếu ngữ cảnh, dữ liệu đầu vào hoặc cách cấu hình rule.

Các nguyên nhân thường gặp:

- Rule quá rộng, dựa trên pattern thay vì phân tích luồng dữ liệu hoặc ngữ nghĩa.
- Scanner không biết framework, wrapper hoặc sanitizer nội bộ.
- Package có CVE nhưng phiên bản bị ảnh hưởng không nằm trong artifact cuối.
- Dependency chỉ được dùng trong test/build và không đi vào runtime image.
- Finding nằm trong code không thể truy cập hoặc không được gọi theo execution path thực tế.
- Secret pattern khớp chuỗi giả, fixture hoặc tài liệu thử nghiệm.
- IaC scanner không hiểu biến được resolve từ module hoặc environment.
- DAST chạy trên dữ liệu/test endpoint không đại diện cho production.
- Scanner không phân biệt code generated, vendor code và code do đội phát triển quản lý.
- Finding cũ không được đóng khi code hoặc dependency đã thay đổi.
- Nhiều scanner báo cùng một root cause nhưng được tính thành nhiều alert.
- Metadata thiếu commit/artifact digest làm finding bị gắn nhầm subject.

Phân tích nguyên nhân gốc trước khi suppression. Nếu nhiều FP cùng xuất phát từ một rule, cải thiện rule hoặc cấu hình dùng chung thường tốt hơn tạo hàng trăm exception riêng.

## 6. Phân biệt FP, duplicate, not applicable và risk accepted

Các nhãn triage cần được định nghĩa rõ để số liệu không bị bóp méo.

| Nhãn | Ý nghĩa | Cách xử lý |
|---|---|---|
| Confirmed actionable | Finding đúng và cần hành động | Tạo remediation task, owner và SLA. |
| Confirmed, risk accepted | Finding đúng nhưng được chấp nhận tạm thời hoặc có kiểm soát | Ghi approver, rationale, compensating control và expiry. |
| False positive | Không có vấn đề tương ứng trong phạm vi đã xác định | Ghi evidence và lý do; cân nhắc sửa rule. |
| Duplicate | Cùng một vấn đề đã được ghi nhận ở alert/ticket khác | Liên kết root issue; không tính như issue độc lập. |
| Not applicable | Control/rule không áp dụng cho subject theo scope đã xác minh | Ghi điều kiện và owner xác nhận. |
| Inconclusive | Chưa đủ bằng chứng để kết luận | Giữ trạng thái pending, thu thập thêm dữ liệu hoặc chuyển chuyên gia. |
| Fixed | Finding đã được khắc phục và xác minh | Giữ lịch sử; không xóa finding gốc. |
| Reopened | Finding xuất hiện lại hoặc bản sửa không còn hiệu lực | Mở lại cùng root cause hoặc liên kết issue mới. |
| Suppressed by policy | Alert được ẩn/chặn theo exception có kiểm soát | Vẫn lưu record, phạm vi, lý do và ngày hết hạn. |

Risk accepted không phải false positive. Duplicate không nhất thiết là FP. Not applicable phải dựa trên scope, không phải cảm nhận rằng finding không quan trọng. Inconclusive không được tính là pass hoặc FP.

## 7. Quy trình triage để tạo ground truth

Chất lượng số liệu phụ thuộc vào chất lượng triage. Triage nên có quy trình nhất quán và evidence đủ để người khác kiểm tra lại.

Các bước:

1. Nhận alert và xác minh nguồn scanner, rule ID, version, run và subject digest.
2. Chuẩn hóa finding, loại duplicate theo root cause nhưng giữ liên kết tới các vị trí bị ảnh hưởng.
3. Xác định asset, service, environment và owner.
4. Kiểm tra điều kiện tái hiện, reachability, exploitability và exposure.
5. Đối chiếu source/dependency/configuration thực tế.
6. Gán nhãn theo taxonomy đã thống nhất.
7. Ghi evidence, lý do và độ tin cậy của kết luận.
8. Chọn remediation, risk acceptance, suppression hoặc cần điều tra thêm.
9. Ghi thời gian triage và thời gian chờ owner.
10. Định kỳ review các nhãn và mở lại mẫu khi có bằng chứng mới.

Không để chính người viết rule tự quyết định tất cả nhãn FP mà không có review độc lập trong các trường hợp ảnh hưởng security gate hoặc production release.

### Evidence cho quyết định false positive

Một kết luận FP nên có:

- Finding ID, scanner/rule version và subject digest.
- File, package, resource hoặc endpoint bị báo.
- Bằng chứng tái hiện hoặc lý do không thể xảy ra trong phạm vi.
- Framework/sanitizer/guardrail liên quan nếu có.
- Kiểm tra call path, deployment inclusion hoặc runtime reachability.
- Người triage và reviewer khi cần.
- Ngày xem xét lại nếu bối cảnh có thể thay đổi.

Không dùng một câu như “không exploitable” mà không ghi lý do và evidence.

## 8. Chi phí của dương tính giả

Chi phí FP không chỉ là thời gian mở ticket. Một cảnh báo sai có thể gây context switching, trì hoãn merge/release, tiêu hao thời gian chuyên gia và làm giảm niềm tin vào security gate.

Các thành phần chi phí:

- Thời gian analyst xác minh finding.
- Thời gian developer tái hiện, tìm owner và giải thích code.
- Thời gian security engineer xem xét exception hoặc chỉnh rule.
- Thời gian release manager xử lý pipeline bị block.
- Thời gian chờ do hàng đợi triage hoặc approval.
- Chi phí rerun scan và tạo lại artifact.
- Chi phí cơ hội do nhóm bỏ thời gian khỏi remediation thực sự.
- Alert fatigue khiến người nhận phản hồi chậm hơn với cảnh báo đúng.

Có thể ước tính labor cost:

    FP triage cost =
      số FP đã xử lý
      × thời gian triage trung bình
      × chi phí nhân sự theo đơn vị thời gian

Để ước tính đầy đủ hơn, cộng thời gian developer, reviewer và release delay. Dùng median và percentile cao như p90 để hiểu cả trường hợp thông thường lẫn trường hợp khó; trung bình đơn thuần có thể bị kéo lệch bởi một số incident rất lớn.

### Ví dụ

Một tháng có 240 alert được triage là FP. Mỗi alert tiêu tốn trung bình 18 phút của analyst và 12 phút của developer:

- Analyst: 240 × 18 = 4.320 phút = 72 giờ.
- Developer: 240 × 12 = 2.880 phút = 48 giờ.
- Tổng cộng: 120 giờ công, chưa tính release delay và thời gian reviewer.

Con số này là ước tính vận hành. Nếu một alert được gộp từ nhiều finding hoặc nhiều team tham gia, phải ghi rõ cách tính để không cộng trùng giờ.

## 9. Chi phí của false negative và sự cân bằng

Giảm FP bằng cách tắt rule, hạ coverage hoặc nâng threshold có thể làm tăng FN. False negative có thể dẫn tới:

- Lỗ hổng đi vào release hoặc production.
- Secret bị commit/publish mà không được phát hiện.
- Dependency dễ bị khai thác được triển khai.
- Misconfiguration làm lộ dịch vụ hoặc dữ liệu.
- Việc mở rộng quyền hoặc thay đổi trust boundary không bị chặn.
- Incident response, điều tra, khắc phục và thông báo tốn kém.

Không phải mọi FN đều có thể được đo bằng dữ liệu lịch sử. Cần kết hợp incident review, seeded test, benchmark, red-team finding và manual assessment. Khi thay đổi threshold, ghi lại ảnh hưởng lên cả precision và recall trên tập đánh giá đại diện.

Với control có hậu quả rất lớn như secret leak, artifact signing hoặc production privilege escalation, có thể chấp nhận một số FP cao hơn để giữ recall. Nhưng cần giảm chi phí xử lý bằng cách bổ sung ngữ cảnh, deduplicate và định tuyến đúng owner, thay vì âm thầm bỏ cảnh báo.

## 10. Base rate và cách diễn giải precision

Precision chịu ảnh hưởng mạnh bởi tỷ lệ vấn đề thực sự trong tập được scan. Nếu phần lớn đối tượng là sạch, một FPR nhỏ vẫn có thể tạo nhiều FP hơn TP.

Điều này có nghĩa:

- Không so sánh precision giữa hai scanner nếu tập dữ liệu, scope hoặc base rate khác nhau mà không giải thích.
- Không dùng FPR thấp để kết luận alert đều hữu ích.
- Không dùng precision cao trên tập benchmark nhỏ để khẳng định hiệu quả production.
- Cần phân tầng theo repository, service, language, artifact type và exposure.
- Báo cáo số lượng TP/FP và kích thước mẫu cùng phần trăm.

Khi không có ground truth cho toàn bộ codebase, ghi rõ chỉ số nào được tính trên triage sample, chỉ số nào dựa trên benchmark và chỉ số nào chỉ là proxy.

## 11. Đánh giá riêng theo scanner và loại rule

Gộp tất cả cảnh báo thành một tỷ lệ duy nhất có thể che giấu vấn đề ở một scanner hoặc rule cụ thể.

Nên phân tích theo:

- Scanner/tool và version.
- Rule ID, rule family và rule pack version.
- Finding category: secret, injection, auth, dependency, IaC, container, DAST.
- Severity và confidence.
- Language/framework hoặc loại artifact.
- Repository, service, team và environment.
- Trigger type: pull request, push, scheduled scan, release scan.
- Source commit/artifact digest.
- First-seen, last-seen và trạng thái lifecycle.
- Owner và thời gian triage.

Ví dụ, SAST có thể có precision thấp với một rule về tainted input trong framework nội bộ, trong khi secret scanning có precision cao nhưng chi phí xử lý lớn do fixture test. Hai vấn đề cần giải pháp khác nhau.

## 12. Severity, confidence, exploitability và exposure

Severity không đồng nghĩa với độ tin cậy. Một finding có thể được gắn Critical nhưng dựa trên heuristic yếu; một finding có confidence cao có thể chỉ có severity thấp.

Đánh giá nên xem:

- **Severity:** mức độ hậu quả nếu vấn đề bị khai thác.
- **Confidence:** mức độ chắc chắn finding phản ánh vấn đề thật.
- **Exploitability:** khả năng khai thác trong điều kiện thực tế.
- **Reachability:** code/package/endpoint có thể được truy cập hoặc thực thi không.
- **Exposure:** internet-facing, internal-only, build-only hay production.
- **Asset criticality:** giá trị và mức độ nhạy cảm của tài sản.
- **Compensating control:** biện pháp giảm thiểu đang có.

Không tự động hạ severity chỉ vì confidence thấp. Thay vào đó, yêu cầu xác minh bổ sung hoặc dùng trạng thái inconclusive. Với finding nghiêm trọng, có thể giữ gate ở trạng thái hold cho tới khi có bằng chứng.

## 13. Deduplication và gom nhóm theo root cause

Duplicate làm tăng alert volume nhưng không nhất thiết tăng số vấn đề. Một dependency có thể xuất hiện trong nhiều path; một lỗi source có thể bị nhiều rule phát hiện; cùng một issue có thể được quét lại ở nhiều commit.

Gom nhóm có thể dựa trên:

- Rule ID và normalized finding fingerprint.
- File/package/resource và vị trí đã chuẩn hóa.
- Source commit hoặc artifact digest.
- Root cause, call path hoặc dependency lineage.
- Service/environment và release train.
- Finding lifecycle: first seen, recurring, fixed, reopened.

Không deduplicate quá rộng. Hai finding cùng CVE nhưng ở hai artifact hoặc môi trường khác nhau có thể cần remediation riêng. Giữ danh sách occurrence và subject digest bên dưới root issue để không mất phạm vi ảnh hưởng.

Đếm riêng:

- Raw finding count.
- Unique root issue count.
- Alert/ticket count.
- Affected artifact/service count.
- Reopened/resurfaced count.

Chọn một đơn vị chính cho KPI và công bố rõ để tránh thay đổi mẫu số theo hướng có lợi.

## 14. Tuning rule để giảm FP

Tuning nên xử lý nguyên nhân gốc và có bằng chứng rằng khả năng phát hiện quan trọng không bị giảm.

Các cách:

- Bổ sung framework/model/context để scanner hiểu sanitizer và data flow.
- Chỉnh rule scope theo loại file, language hoặc runtime.
- Exclude generated/vendor/test code khi có căn cứ và giới hạn rõ.
- Bổ sung reachability hoặc exploitability analysis.
- Dùng package inventory của artifact cuối thay cho toàn bộ dependency tree khi phù hợp.
- Cập nhật rule pack và scanner version.
- Chuẩn hóa path, package identity và finding fingerprint.
- Gộp duplicate theo root cause.
- Thêm enrichment về owner, exposure, runtime usage và asset criticality.

Mỗi thay đổi rule cần review diff, chạy regression suite và so sánh trên tập dữ liệu cố định. Không thay đổi nhiều rule cùng lúc nếu không thể xác định nguyên nhân metric thay đổi.

### Không tối ưu chỉ theo số alert

Nếu số alert giảm 60% nhưng recall trên benchmark cũng giảm 40%, đó không phải cải thiện chất lượng. Theo dõi cả precision, recall, FPR, coverage, số issue nghiêm trọng được phát hiện và chi phí triage.

## 15. Suppression và exception có kiểm soát

Suppression có thể cần thiết cho finding đã được xác nhận là không áp dụng, duplicate hoặc rủi ro được chấp nhận. Nhưng suppression phải có giới hạn và lịch sử.

Một suppression record nên có:

- Finding/rule ID hoặc fingerprint cụ thể.
- Repository/service/artifact/path/target scope.
- Lý do và evidence.
- Người yêu cầu và người phê duyệt.
- Ngày tạo và ngày hết hạn.
- Compensating control nếu có.
- Điều kiện tự mở lại hoặc xem xét.
- Policy/version đã cho phép suppression.

Không suppression toàn scanner hoặc toàn rule trên toàn organization chỉ vì một repository gặp FP. Không dùng wildcard path rộng nếu chỉ một file hoặc generated directory cần ngoại lệ. Khi hết hạn, suppression tự mất hiệu lực hoặc chuyển sang trạng thái cần review.

### Suppression không đồng nghĩa xóa finding

Giữ finding trong lịch sử và báo cáo riêng số lượng suppressed, risk accepted, FP và duplicate. Nếu xóa hoàn toàn, tổ chức mất khả năng đo hiệu quả rule, đánh giá quyết định cũ và phát hiện finding tái xuất hiện.

## 16. Định tuyến cảnh báo theo owner và ngữ cảnh

Một cảnh báo đúng nhưng gửi sai team vẫn có thể trở thành cảnh báo không hữu ích.

Enrichment/route nên dùng:

- CODEOWNERS hoặc service catalog có thẩm quyền.
- Package ownership và dependency graph.
- Artifact producer và deployment target.
- Environment/exposure.
- Severity/confidence và remediation guidance.
- Finding lifecycle và duplicate root issue.

Không lấy email hoặc owner từ metadata do PR tự khai để quyết định người nhận đặc quyền. Đối chiếu với service catalog hoặc SCM ownership đã được quản lý. Khi không xác định được owner, đưa vào queue triage có SLA thay vì bỏ alert.

## 17. Thiết kế security gate dựa trên chất lượng cảnh báo

Gate cần phân biệt cảnh báo có độ tin cậy cao và rủi ro cao với cảnh báo cần triage thêm.

Một policy có thể xem:

- Severity và confidence.
- Exploitability/reachability.
- Asset criticality và exposure.
- Có exploit đã biết hoặc dấu hiệu khai thác thực tế không.
- Artifact có được phát hành/triển khai không.
- Có compensating control và risk acceptance hợp lệ không.
- Finding đã được xác nhận, duplicate hay inconclusive.
- Thời hạn remediation và exception expiry.

Ví dụ:

- Critical, high-confidence, reachable trên artifact production: block.
- High severity nhưng inconclusive: hold và yêu cầu review.
- Medium, confirmed, có remediation SLA: tạo ticket và áp dụng policy theo service.
- Low, low-confidence, chỉ xuất hiện trong test fixture: triage hoặc theo dõi, không tự động cấp exception.
- Risk accepted: chỉ cho qua trong scope/thời hạn đã được approver cho phép.

Không dùng một threshold severity duy nhất cho mọi scanner. Một secret leak có thể cần block ngay; một dependency advisory có thể cần xét reachability, package usage và exposure. Tuy nhiên, policy phải rõ ràng và có version; không để người vận hành tùy ý đổi kết quả từng run.

## 18. Đo thời gian triage và remediation

Số cảnh báo không cho biết tốc độ xử lý. Theo dõi vòng đời:

- Time to first triage: từ lúc alert tạo đến khi có người phân loại.
- Time to decision: từ lúc alert tạo đến khi có nhãn kết luận.
- Time to owner: thời gian tìm đúng owner.
- Time to remediation: từ lúc xác nhận đến khi sửa và xác minh.
- Reopen rate: tỷ lệ finding bị mở lại.
- Exception age: tuổi của risk acceptance/suppression.
- Block duration: thời gian pipeline bị giữ do alert.

Phân vị p50/p90/p95 giúp thấy hàng đợi dài và các trường hợp kéo dài. Phân tích theo severity, team, scanner và loại finding. Không coi thời gian đóng ticket ngắn là chất lượng nếu finding bị đóng mà không có evidence.

## 19. Thiết lập baseline và theo dõi xu hướng

Trước khi đặt mục tiêu, thu thập baseline đủ dài để bao phủ chu kỳ release, lịch scan và biến động dependency.

Baseline nên ghi:

- Số scan, commit, artifact và repository trong kỳ.
- Raw finding, unique issue, alert và ticket.
- TP/FP/inconclusive/suppressed/duplicate theo taxonomy.
- Precision và recall nếu có ground truth.
- Alert rate và actionable-alert rate.
- Triage time, remediation time và block duration.
- Chi phí giờ công ước tính.
- Severity/confidence distribution.
- Scanner/rule/tool version và policy change.

Khi so sánh giữa các kỳ, ghi nhận thay đổi về coverage, scanner version, rule pack và scope. Tăng alert count có thể do coverage tốt hơn chứ không nhất thiết do chất lượng kém. Giảm alert count có thể do suppression hoặc scan không chạy.

## 20. Feedback loop từ developer và analyst

Người triage và developer là nguồn dữ liệu quan trọng để cải thiện rule. Feedback cần có cấu trúc để có thể phân tích và kiểm tra.

Feedback record:

- Finding ID/root issue và scanner/rule version.
- Nhãn triage cùng lý do.
- Evidence hỗ trợ kết luận.
- Ngữ cảnh framework, package, runtime hoặc deployment.
- Hành động đề xuất: sửa rule, thêm context, dedupe, suppression hoặc giữ nguyên.
- Reviewer và ngày quyết định.
- Kết quả regression test sau thay đổi.

Không tự động tắt rule sau một lần developer chọn “not relevant”. Yêu cầu evidence và review khi ảnh hưởng security gate. Theo dõi tỷ lệ feedback được xác nhận và thời gian xử lý feedback để đội bảo mật không trở thành nút thắt.

## 21. Thử nghiệm thay đổi scanner/rule

Trước khi triển khai rule mới hoặc tuning rộng:

1. Chọn tập dữ liệu đại diện gồm nhiều repository, language và service.
2. Lưu kết quả baseline với tool/rule version cũ.
3. Chạy version mới ở shadow mode hoặc trên bản sao dữ liệu.
4. So sánh TP/FP, severity, coverage, alert volume và thời gian scan.
5. Review các finding mới biến mất hoặc xuất hiện.
6. Kiểm tra seeded vulnerability/negative tests để đánh giá recall.
7. Ước tính chi phí triage và ảnh hưởng gate.
8. Triển khai canary cho một nhóm repository.
9. Theo dõi feedback, regression và false-negative signal.
10. Mở rộng hoặc rollback rule configuration theo kết quả.

Không thay rule trực tiếp trên toàn bộ production pipeline mà không lưu version và baseline. Nếu cần rollback, giữ khả năng khôi phục rule pack và evidence cũ.

## 22. Đánh giá theo môi trường và vòng đời artifact

Finding trên source, build artifact và runtime có ngữ cảnh khác nhau.

- **Pull request:** ưu tiên phản hồi nhanh, phân loại vấn đề mới do thay đổi gây ra.
- **Main branch:** xác minh toàn bộ source state và dependency.
- **Build artifact:** quét subject digest thực tế, không chỉ source tree.
- **Release candidate:** áp dụng policy chặt hơn trước publish.
- **Production deployment:** xét exposure, runtime reachability và asset criticality.
- **Scheduled scan:** phát hiện advisory/rule mới ảnh hưởng artifact đã tồn tại.

Không gộp alert của PR với alert từ production artifact mà không giữ trigger và subject. Một finding cũ có thể đã được xử lý trong release mới; một finding mới từ scanner database update có thể ảnh hưởng artifact đã triển khai.

## 23. Dashboard chất lượng cảnh báo

Dashboard nên giúp người vận hành tìm ra nguyên nhân và quyết định cải thiện, không chỉ trình bày một điểm số tổng.

Các góc nhìn:

- Precision, recall và FPR theo scanner/rule khi có ground truth.
- Actionable-alert rate theo service/team.
- Raw finding so với unique root issue và alert.
- FP/duplicate/not-applicable/risk-accepted/inconclusive distribution.
- Alert volume theo severity/confidence.
- Triage time, remediation time và block duration.
- FP labor cost và p90 handling time.
- Suppression/exception count, scope và expiry.
- Scanner coverage, rule version và test success.
- Reopened findings và recurrence rate.
- Gate block/hold/allow theo loại finding.

Hiển thị sample size và kỳ đo. Nếu chỉ có 12 alert trong một nhóm, một thay đổi nhỏ có thể làm tỷ lệ dao động mạnh. Cung cấp drill-down tới finding/evidence có quyền truy cập phù hợp; dashboard không nên lộ source code hoặc secret.

## 24. Tránh metric gaming và các sai lệch thường gặp

KPI có thể tạo hành vi không mong muốn nếu chỉ thưởng cho số lượng giảm hoặc ticket đóng nhanh.

Anti-pattern:

- Tắt rule có nhiều FP mà không đo recall.
- Đánh dấu mọi finding khó xử lý thành not applicable.
- Tạo suppression vô thời hạn.
- Đếm duplicate như FP để làm giảm precision.
- Đóng ticket khi chưa xác minh fix.
- Chỉ đo alert được triage, bỏ qua backlog chưa triage.
- So sánh scanner trên các scope khác nhau.
- Tính FPR từ danh sách alert mà không có negative population.
- Chỉ báo cáo tỷ lệ phần trăm mà không có sample size.
- Thay đổi taxonomy giữa các kỳ nhưng không ghi nhận.

Kiểm soát:

- Version hóa taxonomy, metric definition và query.
- Audit thay đổi rule/suppression.
- Lấy mẫu review độc lập một phần kết luận.
- Giữ trạng thái pending/inconclusive.
- Báo cáo cả số tuyệt đối và tỷ lệ.
- Theo dõi coverage, recall proxy và incident/escape findings.
- Đánh giá tác động của mọi thay đổi threshold.

## 25. Ví dụ truy vấn tính precision theo nhãn triage

Pseudocode SQL minh họa cách tổng hợp alert đã được triage:

~~~sql
SELECT
  scanner_name,
  rule_id,
  COUNT(*) AS triaged_alerts,
  SUM(CASE WHEN triage_label = 'CONFIRMED_ACTIONABLE' THEN 1 ELSE 0 END) AS tp,
  SUM(CASE WHEN triage_label = 'FALSE_POSITIVE' THEN 1 ELSE 0 END) AS fp,
  1.0 * SUM(CASE WHEN triage_label = 'CONFIRMED_ACTIONABLE' THEN 1 ELSE 0 END)
    / NULLIF(
        SUM(CASE WHEN triage_label IN
          ('CONFIRMED_ACTIONABLE', 'FALSE_POSITIVE') THEN 1 ELSE 0 END),
        0
      ) AS precision_on_labeled_alerts
FROM normalized_alerts
WHERE triage_status = 'FINAL'
GROUP BY scanner_name, rule_id;
~~~

Đây là precision trên các alert có nhãn cuối cùng theo taxonomy mẫu. Query chưa bao gồm risk accepted, duplicate, not applicable hoặc inconclusive trong mẫu số; các nhóm đó phải được báo cáo riêng. Nếu nhãn chưa được xác minh độc lập, metric phản ánh chất lượng triage hiện tại chứ chưa chắc là ground truth.

## 26. Ví dụ ước tính chi phí FP

Pseudocode:

~~~python
false_positives = 240
analyst_minutes_per_alert = 18
developer_minutes_per_alert = 12

analyst_hours = (
    false_positives * analyst_minutes_per_alert / 60
)
developer_hours = (
    false_positives * developer_minutes_per_alert / 60
)
total_hours = analyst_hours + developer_hours

print({
    "analyst_hours": analyst_hours,
    "developer_hours": developer_hours,
    "total_hours": total_hours,
})
~~~

Ví dụ này chỉ tính thời gian triage trực tiếp. Khi áp dụng thực tế, đo thời gian từ hệ thống ticket/time tracking hoặc lấy mẫu có phương pháp; tránh ước lượng tùy ý. Có thể bổ sung release delay, reviewer time và rerun cost, nhưng phải tránh cộng trùng thời gian giữa các vai trò.

## 27. Quy trình cải thiện theo vòng lặp

Một chu kỳ cải thiện có thể thực hiện theo các bước:

1. **Measure:** thu thập baseline về alert, nhãn triage, chi phí và coverage.
2. **Diagnose:** xác định scanner/rule/nguồn dữ liệu tạo nhiều FP hoặc chi phí cao.
3. **Hypothesize:** đưa ra nguyên nhân có thể kiểm chứng, ví dụ thiếu framework context hoặc duplicate fingerprint.
4. **Change:** chỉnh rule, enrichment, routing, dedupe hoặc suppression có scope.
5. **Test:** chạy regression, seeded vulnerability và negative cases.
6. **Canary:** triển khai trên nhóm repository đại diện.
7. **Observe:** theo dõi precision, recall proxy, alert volume, cost và feedback.
8. **Decide:** mở rộng, điều chỉnh hoặc rollback dựa trên evidence.
9. **Record:** lưu version, approval, kết quả và tác động.

Mỗi chu kỳ nên có owner, thời hạn và tiêu chí thành công định trước. Nếu metric cải thiện nhưng coverage giảm hoặc finding nghiêm trọng bị bỏ sót, không coi thay đổi là thành công.

## 28. Checklist đánh giá tỷ lệ cảnh báo hữu ích và chi phí của dương tính giả

- [ ] Đã định nghĩa đơn vị đo: raw finding, normalized finding, alert, ticket hay root issue.
- [ ] Taxonomy triage phân biệt confirmed, false positive, duplicate, not applicable, risk accepted, inconclusive và suppressed.
- [ ] TP/FP/FN/TN có định nghĩa và ground truth phù hợp.
- [ ] Precision, recall và FPR được tính đúng mẫu số; không suy recall từ alert list đơn thuần.
- [ ] Báo cáo sample size, scope, thời gian và scanner/rule version.
- [ ] Actionable-alert rate có tiêu chí cụ thể và không gộp risk accepted thành FP.
- [ ] Chi phí FP gồm analyst, developer, reviewer, release delay và rerun khi có dữ liệu.
- [ ] Có phân tích p50/p90 và chi phí cơ hội/alert fatigue.
- [ ] Đánh giá false negative và recall proxy trước khi nới threshold hoặc tắt rule.
- [ ] Phân tích theo scanner, rule, severity, confidence, repository, service và environment.
- [ ] Duplicate được gom theo root cause nhưng giữ occurrence và affected artifact.
- [ ] Rule tuning có regression/seeded tests và so sánh trên tập dữ liệu cố định.
- [ ] Suppression có scope hẹp, rationale, approver, compensating control và expiry.
- [ ] Risk acceptance có owner, thời hạn và không bị tính nhầm là false positive.
- [ ] Alert được enrichment và route tới owner có thẩm quyền.
- [ ] Security gate xem severity, confidence, exploitability, reachability, exposure và asset criticality.
- [ ] Có shadow/canary rollout cho thay đổi scanner/rule có ảnh hưởng rộng.
- [ ] Dashboard hiển thị tỷ lệ cùng số tuyệt đối, sample size và drill-down evidence.
- [ ] Metric definition, taxonomy, query và rule configuration được version hóa.
- [ ] Có review độc lập để phát hiện metric gaming và suppression không phù hợp.

Nếu một mục chưa đạt, ghi rõ scanner/rule, loại cảnh báo, chi phí phát sinh, nguy cơ FN, owner và biện pháp cải thiện. Ưu tiên giảm FP có nguyên nhân lặp lại và chi phí lớn, đồng thời giữ nguyên khả năng phát hiện các vấn đề nghiêm trọng.

## Kết luận

Chất lượng cảnh báo DevSecOps cần được đo bằng cả độ chính xác, khả năng hành động và chi phí xử lý. Precision, recall và false-positive rate phải dùng đúng mẫu số và ground truth; actionable-alert rate bổ sung góc nhìn vận hành; chi phí FP cần tính thời gian triage, context switching, release delay và cơ hội bị mất. Phân tích theo scanner/rule và giữ taxonomy rõ ràng giúp tìm nguyên nhân gốc. Tuning, deduplication và suppression phải có evidence, scope, approval và expiry; mọi thay đổi threshold cần kiểm tra tác động tới recall và security gate. Khi số liệu có version, sample size và audit, đội DevSecOps có thể giảm nhiễu mà không làm giảm khả năng phát hiện rủi ro quan trọng.
