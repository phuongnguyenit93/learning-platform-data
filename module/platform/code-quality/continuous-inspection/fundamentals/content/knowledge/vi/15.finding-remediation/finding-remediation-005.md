# Ước lượng mức ảnh hưởng và sắp xếp ưu tiên xử lý

Một pull request có thể tạo ra nhiều finding với mức severity khác nhau. Một cảnh báo critical ở module ít được sử dụng có thể cần điều tra khẩn cấp; một finding medium trong luồng thanh toán có thể ảnh hưởng đến nhiều giao dịch; một cảnh báo low có thể là false positive hoặc chỉ là vấn đề style. Nếu nhóm chỉ sắp xếp theo severity do scanner gán, công việc có thể không phản ánh đúng rủi ro thực tế và nguồn lực xử lý sẽ bị phân tán.

Ưu tiên xử lý cần kết hợp mức ảnh hưởng (impact), khả năng xảy ra (likelihood), phạm vi bị ảnh hưởng (scope), mức khẩn cấp (urgency), độ tin cậy của finding và effort khắc phục. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cách triage finding từ rule và quality profile, đánh giá bằng chứng, xếp thứ tự remediation và đưa quyết định vào commit, pull request (PR), CI cùng quy trình quản lý issue.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt severity, impact, likelihood, confidence, urgency và priority.
- Xác minh finding trước khi quyết định mức ưu tiên.
- Ước lượng tác động kỹ thuật, nghiệp vụ, bảo mật, dữ liệu và vận hành.
- Đánh giá khả năng xảy ra dựa trên khả năng tiếp cận, điều kiện tiên quyết và kiểm soát hiện có.
- Sử dụng rubric và ma trận rủi ro để sắp xếp công việc có thể giải thích.
- Xem xét phạm vi, độ lan truyền và chi phí trì hoãn khi chọn thứ tự xử lý.
- Xác định thời hạn phản hồi, escalation và biện pháp giảm thiểu tạm thời theo chính sách tổ chức.
- Theo dõi quyết định remediation bằng owner, bằng chứng và tiêu chí hoàn tất.

## 2. Finding, severity và priority không phải một khái niệm

Một finding là kết quả phân tích tại vị trí cụ thể. Severity thường mô tả mức nghiêm trọng kỹ thuật nếu vấn đề là thật. Priority là quyết định quản lý về việc cần xử lý finding nào trước trong bối cảnh sản phẩm và nguồn lực hiện tại.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Finding** | Công cụ hoặc reviewer phát hiện điều gì, ở đâu? | Một API nhận dữ liệu request và chuyển vào truy vấn. |
| **Severity** | Nếu finding đúng, mức độ nghiêm trọng theo thang rule/chính sách là gì? | Critical, high, medium hoặc low. |
| **Impact** | Hậu quả cụ thể đối với người dùng, dữ liệu, dịch vụ hoặc tổ chức là gì? | Có thể đọc dữ liệu ngoài quyền được cấp. |
| **Likelihood** | Điều kiện để vấn đề xảy ra có dễ đạt được không? | Endpoint công khai, dữ liệu đầu vào do người dùng kiểm soát. |
| **Confidence** | Bằng chứng cho thấy finding đúng chắc chắn đến mức nào? | Đường dữ liệu đã được xác minh hoặc analyzer mới chỉ nhận diện mẫu cú pháp. |
| **Urgency** | Cần hành động sớm đến mức nào? | Có dấu hiệu bị khai thác, deadline vá lỗi hoặc release sắp diễn ra. |
| **Priority** | Finding nào cần được xử lý trước và vì sao? | Ưu tiên cao vì impact lớn, likelihood cao và phạm vi rộng. |
| **Effort** | Cần bao nhiêu công sức và phụ thuộc để khắc phục? | Có thể sửa trong một PR nhỏ hoặc cần migration nhiều service. |

Severity là một đầu vào quan trọng nhưng không phải thứ tự công việc hoàn chỉnh. Một finding high có confidence thấp cần xác minh nhanh; một finding medium đã được xác nhận trong luồng dữ liệu quan trọng có thể cần ưu tiên cao hơn một finding high không áp dụng với cấu hình thực tế.

## 3. Xác minh finding trước khi chấm điểm

Không nên tính priority cho một cảnh báo chưa được hiểu. Trước tiên, xác nhận finding phản ánh vấn đề thực tế và đúng phạm vi.

Quy trình xác minh:

1. **Đọc rule và điều kiện kích hoạt.** Hiểu mẫu lỗi, loại issue, severity mặc định và giới hạn phân tích.
2. **Kiểm tra source và ngữ cảnh.** Mở đoạn mã, caller, cấu hình và dữ liệu liên quan; không chỉ nhìn một dòng được đánh dấu.
3. **Lần theo luồng xử lý.** Với vấn đề bảo mật, xác định nguồn dữ liệu, bước validate/sanitize và nơi dữ liệu được sử dụng. Với vấn đề kiến trúc, xác định module nguồn, đích và đường phụ thuộc.
4. **Đối chiếu môi trường thực tế.** Kiểm tra framework, runtime, feature flag, cấu hình triển khai và API có thực sự được dùng không.
5. **Tìm bằng chứng bổ sung.** Xem test, log, contract, dependency graph, incident hoặc review.
6. **Phân loại kết quả.** Xác nhận true positive, false positive hoặc cần thêm thông tin; không coi “chưa rõ” là “không có vấn đề”.
7. **Ghi lại kết luận.** Lưu bằng chứng, người xác minh và các giả định còn lại.

Nếu finding là false positive, xử lý rule hoặc ngoại lệ theo phạm vi hẹp. Nếu chưa đủ thông tin nhưng có tác động tiềm tàng lớn, hãy giao người điều tra và đặt thời hạn xác minh ngắn thay vì để issue nằm trong backlog không có owner.

## 4. Đánh giá mức ảnh hưởng (impact)

Impact mô tả hậu quả nếu vấn đề xảy ra hoặc tiếp tục tồn tại. Hãy đánh giá theo nhiều chiều thay vì chỉ dựa vào tên rule.

| Chiều ảnh hưởng | Câu hỏi cần đặt ra | Ví dụ bằng chứng |
|---|---|---|
| **Bảo mật và quyền riêng tư** | Có thể vượt quyền, lộ dữ liệu, thay đổi trái phép hoặc làm gián đoạn dịch vụ không? | Security review, access policy, dữ liệu nhạy cảm, threat model. |
| **Tính đúng đắn nghiệp vụ** | Kết quả tính toán hoặc trạng thái nghiệp vụ có thể sai không? | Quy tắc giá, hoàn tiền, quyền lợi, trạng thái đơn hàng. |
| **Tính toàn vẹn dữ liệu** | Có thể mất, ghi đè, trùng hoặc làm sai dữ liệu không? | Schema, transaction, migration và lịch sử lỗi dữ liệu. |
| **Khả dụng và vận hành** | Có thể gây downtime, latency, lỗi hàng loạt hoặc khó khôi phục không? | SLA/SLO, incident, error rate, recovery procedure. |
| **Tài chính** | Có thể gây thất thoát, giao dịch sai hoặc chi phí vận hành tăng đáng kể không? | Giá trị giao dịch, hoàn tiền, chi phí xử lý thủ công. |
| **Khách hàng và trải nghiệm** | Bao nhiêu người dùng hoặc hành trình bị ảnh hưởng? | Số khách hàng, tần suất sử dụng, mức độ gián đoạn. |
| **Tuân thủ và hợp đồng** | Có vi phạm nghĩa vụ pháp lý, tiêu chuẩn, hợp đồng hoặc chính sách không? | Yêu cầu audit, retention, access control, cam kết SLA. |
| **Khả năng thay đổi** | Nợ có chặn roadmap, nâng cấp hoặc làm tăng rủi ro mỗi lần sửa không? | Lead time, hotspot, dependency và review history. |

### Xác định mức impact

Một rubric đơn giản có thể dùng bốn mức:

| Mức | Diễn giải | Ví dụ tổng quát |
|---|---|---|
| **Rất cao** | Có thể gây hậu quả nghiêm trọng, diện rộng hoặc khó đảo ngược. | Truy cập trái phép dữ liệu nhạy cảm, mất dữ liệu quan trọng, gián đoạn dịch vụ cốt lõi. |
| **Cao** | Ảnh hưởng đáng kể đến một luồng nghiệp vụ quan trọng hoặc nhóm khách hàng lớn. | Tính sai giao dịch, lỗi xác thực ở một chức năng chính. |
| **Trung bình** | Ảnh hưởng có giới hạn, có workaround hoặc có thể khôi phục tương đối dễ. | Một chức năng phụ hoạt động sai trong một số điều kiện. |
| **Thấp** | Tác động nhỏ, chủ yếu đến khả năng bảo trì hoặc trải nghiệm hạn chế. | Naming không nhất quán hoặc một cảnh báo style. |

Đây là thang minh họa. Tổ chức cần định nghĩa mức cụ thể theo sản phẩm, dữ liệu, ngành và nghĩa vụ vận hành. Một finding có thể có nhiều chiều impact; hãy ghi chiều quan trọng nhất và các tác động phụ để tránh một nhãn duy nhất che mất bối cảnh.

## 5. Đánh giá khả năng xảy ra (likelihood)

Likelihood mô tả khả năng điều kiện gây ra vấn đề có thể xảy ra trong môi trường thực tế. Không nên chỉ hỏi “có thể xảy ra về lý thuyết không?”; cần xem đường thực thi, khả năng tiếp cận và các kiểm soát hiện có.

Các câu hỏi hữu ích:

- Thành phần có được triển khai và sử dụng trong production không?
- Đường code có thể được gọi từ endpoint, job, event hoặc người dùng nào?
- Dữ liệu đầu vào do ai kiểm soát và có qua bước xác thực đáng tin cậy không?
- Có điều kiện cấu hình, quyền hoặc trạng thái nào cần đạt trước khi vấn đề xảy ra?
- Kiểm soát hiện có có thực sự bao phủ đường đi này không?
- Vấn đề có tái hiện trong test, staging, log hoặc incident không?
- Tần suất thực thi hoặc tần suất thay đổi của khu vực này ra sao?

### Rubric likelihood tham khảo

| Mức | Diễn giải | Dấu hiệu |
|---|---|---|
| **Rất cao** | Điều kiện xảy ra phổ biến hoặc đường kích hoạt dễ tiếp cận. | Luồng được gọi thường xuyên, đầu vào ngoài kiểm soát, thiếu kiểm soát hữu hiệu. |
| **Cao** | Có đường thực thi thực tế nhưng cần một số điều kiện. | Chức năng đang hoạt động, precondition có thể đạt trong sử dụng bình thường. |
| **Trung bình** | Cần cấu hình hoặc chuỗi điều kiện ít phổ biến hơn. | Chỉ xảy ra ở một số môi trường, vai trò hoặc dữ liệu đặc biệt. |
| **Thấp** | Khó đạt điều kiện hoặc đã có kiểm soát độc lập đáng tin cậy. | Thành phần không được triển khai, đường gọi không khả dụng hoặc kiểm soát đã được xác minh. |

Không nên hạ likelihood chỉ vì “chưa từng xảy ra”. Thiếu incident có thể do chưa có phát hiện, logging yếu hoặc thời gian quan sát ngắn. Hãy ghi rõ dữ liệu hỗ trợ và mức độ không chắc chắn.

## 6. Phạm vi ảnh hưởng và khả năng lan truyền

Hai finding có cùng impact tại một điểm nhưng khác phạm vi có thể cần thứ tự xử lý khác nhau.

Đánh giá:

- Số module, service, endpoint hoặc job bị ảnh hưởng.
- Số nhóm người dùng, tenant hoặc loại dữ liệu liên quan.
- Có thư viện dùng chung hoặc dependency khiến vấn đề lan sang nhiều sản phẩm không?
- Vấn đề có nằm trên đường xử lý trung tâm hoặc thành phần có quyền cao không?
- Có thể giới hạn bằng feature flag, cấu hình, quyền hoặc tắt một capability không?
- Nếu sửa một nơi, có nguy cơ tạo regression ở consumer khác không?

Phạm vi rộng làm tăng mức ưu tiên khi hậu quả có thể lan truyền. Tuy nhiên, số lượng file hoặc service không phải lúc nào cũng phản ánh tác động: một lỗi trong một thành phần xác thực trung tâm có thể quan trọng hơn hàng chục cảnh báo ở các module độc lập.

## 7. Độ khẩn cấp (urgency) và thời điểm xử lý

Urgency trả lời câu hỏi cần hành động sớm đến mức nào. Nó có thể khác impact: một rủi ro có impact cao nhưng đường kích hoạt chưa tồn tại có thể cần kế hoạch xử lý trước khi bật tính năng; một issue có impact trung bình nhưng đang ảnh hưởng khách hàng có thể cần khắc phục ngay.

Các yếu tố làm tăng urgency:

- Có dấu hiệu khai thác, lạm dụng hoặc sự cố đang diễn ra.
- Vấn đề ảnh hưởng đến production hoặc khách hàng hiện tại.
- Có deadline phát hành, audit, hợp đồng hoặc thời hạn hỗ trợ nền tảng.
- Một thay đổi sắp triển khai sẽ làm tăng khả năng xảy ra hoặc phạm vi ảnh hưởng.
- Workaround hiện tại không ổn định hoặc có nguy cơ gây tác động phụ.
- Việc trì hoãn làm tăng đáng kể chi phí khắc phục hoặc khó rollback.

Các vấn đề bảo mật, an toàn và mất dữ liệu cần theo quy trình incident/escalation của tổ chức nếu có dấu hiệu đang bị khai thác hoặc đang gây hại. Không nên chờ đến buổi refinement backlog định kỳ để xử lý tình huống khẩn cấp.

## 8. Confidence và chất lượng bằng chứng

Confidence mô tả mức tin cậy rằng finding phản ánh đúng vấn đề. Nó có thể đến từ độ chính xác của rule, khả năng phân tích luồng dữ liệu, khả năng tái hiện và bằng chứng độc lập.

| Confidence | Dấu hiệu | Hành động |
|---|---|---|
| **Cao** | Đường code và điều kiện vi phạm rõ; có thể tái hiện hoặc có bằng chứng độc lập. | Có thể dùng để quyết định remediation theo impact và urgency. |
| **Trung bình** | Rule có cơ sở nhưng còn phụ thuộc cấu hình hoặc ngữ cảnh chưa rõ. | Yêu cầu review chuyên môn, kiểm tra thêm test/configuration. |
| **Thấp** | Phát hiện dựa trên mẫu cú pháp, thiếu đường dữ liệu hoặc có khả năng false positive. | Triage và xác minh trước khi chặn hoặc cam kết remediation lớn. |

Confidence thấp không có nghĩa là bỏ qua. Nếu impact tiềm tàng rất cao, cần điều tra nhanh để tăng confidence. Ngược lại, confidence cao không tự động khiến finding thành priority cao nếu impact thấp và không có urgency.

## 9. Dùng ma trận impact và likelihood

Ma trận rủi ro giúp thống nhất cách thảo luận. Ví dụ với thang bốn mức:

| Likelihood \ Impact | Thấp | Trung bình | Cao | Rất cao |
|---|---|---|---|---|
| **Rất cao** | Trung bình | Cao | Rất cao | Rất cao |
| **Cao** | Thấp/Trung bình | Cao | Cao/Rất cao | Rất cao |
| **Trung bình** | Thấp | Trung bình | Cao | Cao/Rất cao |
| **Thấp** | Thấp | Thấp/Trung bình | Trung bình | Cao |

Đây là ma trận minh họa, không phải chuẩn severity phổ quát. Tổ chức nên định nghĩa ngưỡng, cách xử lý ngoại lệ và điều kiện bắt buộc riêng. Không nên cho phép điểm trung bình che lấp rủi ro bắt buộc như lộ secret, mất dữ liệu hoặc vi phạm chính sách truy cập.

### Ví dụ phân loại

- **Impact cao, likelihood cao:** endpoint đang hoạt động, dữ liệu ngoài kiểm soát đi vào thao tác nhạy cảm, thiếu kiểm soát hiệu quả. Ưu tiên xử lý ngay.
- **Impact rất cao, likelihood thấp:** một thành phần có quyền cao nhưng hiện chưa được triển khai. Cần xác minh deployment và bảo vệ trước khi kích hoạt; không tự động bỏ qua.
- **Impact trung bình, likelihood cao:** lỗi hiển thị thường xảy ra ở chức năng phụ. Có thể xếp cao trong sprint nếu ảnh hưởng khách hàng liên tục.
- **Impact thấp, likelihood thấp:** cảnh báo style hoặc maintainability ít ảnh hưởng. Có thể để advisory hoặc xử lý theo cơ hội.

## 10. Rubric ưu tiên tổng hợp

Ngoài impact và likelihood, nhóm có thể dùng các chiều sau để sắp xếp trong cùng một nhóm rủi ro:

| Chiều | Gợi ý chấm 1–4 | Cách sử dụng |
|---|---|---|
| **Impact (I)** | Từ thấp đến rất cao. | Đánh giá hậu quả. |
| **Likelihood (L)** | Từ thấp đến rất cao. | Đánh giá khả năng điều kiện xảy ra. |
| **Scope (S)** | Từ một thành phần hẹp đến nhiều luồng/service/nhóm người dùng. | Đánh giá độ lan truyền. |
| **Urgency (U)** | Từ có thể theo dõi đến cần xử lý ngay. | Đánh giá thời điểm và deadline. |
| **Confidence (C)** | Từ chưa rõ đến đã xác minh mạnh. | Đánh giá chất lượng bằng chứng; confidence thấp thường yêu cầu triage nhanh. |
| **Effort (E)** | Từ nhỏ đến rất lớn. | Dùng để lập kế hoạch, chia nhỏ và xác định workaround; không làm giảm mức rủi ro vốn có. |

Một công thức minh họa để xếp thứ tự trong backlog:

\[
Risk\ Score = I \times L \times S
\]

Urgency và confidence được xem như yếu tố điều chỉnh quyết định: urgency cao có thể đẩy công việc lên trước; confidence thấp có thể tạo một nhiệm vụ xác minh khẩn cấp. Effort được dùng để chọn cách triển khai và chia nhỏ remediation, không nên đơn giản trừ effort khỏi risk score vì việc khó sửa không làm hậu quả biến mất.

Đây là heuristic nội bộ có thể tùy chỉnh, không phải công thức chuẩn ngành. Nếu dùng phép nhân, hãy định nghĩa rõ thang điểm và không dùng nó để tự động hạ mức của rủi ro bắt buộc. Với vấn đề security, safety, compliance hoặc data integrity nghiêm trọng, áp dụng chính sách riêng trước mọi phép xếp hạng tổng hợp.

## 11. Phân biệt thứ tự xử lý với thứ tự triển khai

Finding có rủi ro cao cần được xử lý trước, nhưng cách triển khai có thể bắt đầu bằng một bước giảm thiểu nhanh rồi mới hoàn tất remediation lâu dài.

Ví dụ:

- **Containment:** tắt tạm feature, thu hẹp quyền, chặn đường gọi hoặc áp dụng cấu hình giảm rủi ro.
- **Permanent fix:** sửa code, cập nhật dependency, thay đổi architecture hoặc bổ sung validation.
- **Verification:** chạy test, scan lại, kiểm tra log và xác nhận không còn đường ảnh hưởng.
- **Follow-up:** loại bỏ workaround, cập nhật tài liệu và theo dõi sau triển khai.

Không phải workaround nào cũng an toàn. Cần đánh giá tác động phụ, khả năng rollback, người phê duyệt và thời hạn thay thế. Một biện pháp tạm thời không được xem là đã trả nợ nếu nguyên nhân gốc vẫn còn.

## 12. Xem xét effort và phụ thuộc khi lập kế hoạch

Effort không quyết định mức độ rủi ro, nhưng ảnh hưởng cách nhóm phân chia công việc và thời điểm bắt đầu.

Khi ước lượng remediation, xem:

- Số module, service và consumer cần thay đổi.
- Có cần migration dữ liệu, API hoặc schema không?
- Test nào cần bổ sung và môi trường nào cần dựng?
- Có phụ thuộc team, vendor hoặc release window không?
- Có thể chia thành containment, code fix và cleanup riêng không?
- Có thể triển khai backward-compatible và rollback an toàn không?
- Việc sửa có tạo regression hoặc ảnh hưởng hiệu năng không?

Một finding rất rủi ro nhưng effort lớn không nên bị đẩy xuống cuối backlog. Thay vào đó, xác định biện pháp giảm thiểu ngay, chia remediation thành các milestone và escalation nếu cần thêm nguồn lực.

## 13. Ví dụ triage ba finding

Giả sử CI tạo ba finding trong một PR và nhóm đã xác minh sơ bộ:

| Finding | Impact | Likelihood | Scope/urgency | Confidence | Quyết định minh họa |
|---|---|---|---|---|---|
| Dữ liệu request đi vào truy vấn nhạy cảm chưa được parameterize | Cao | Cao | Endpoint production, luồng giao dịch | Cao | P1: chặn merge và sửa trước khi tích hợp. |
| Một hàm tính phí có complexity vượt ngưỡng | Trung bình/Cao | Trung bình | Chỉ một module, thường xuyên thay đổi | Cao | P2: bổ sung test nhánh và refactor trong PR hoặc sprint gần. |
| Một cảnh báo style trong test helper | Thấp | Thấp | Phạm vi hẹp, không có deadline | Trung bình | P3/advisory: xử lý khi có cơ hội hoặc để formatter tự sửa. |

Các mức P1/P2/P3 ở đây chỉ là nhãn nội bộ minh họa. Tổ chức cần gắn chúng với thời hạn phản hồi, owner và quy trình escalation thực tế.

### Cách ghi quyết định

Với finding đầu tiên, ghi rõ đường dữ liệu đã xác minh, endpoint bị ảnh hưởng, vì sao điều kiện có thể xảy ra và test nào chứng minh bản sửa. Với finding thứ hai, ghi hotspot và các nhánh chưa được kiểm tra để reviewer hiểu vì sao cần bổ sung test. Với finding thứ ba, ghi lý do advisory và cách tự động hóa nếu phù hợp.

Không chỉ ghi “P1 vì severity critical”. Một quyết định tốt phải nêu tác động, điều kiện xảy ra, phạm vi, confidence và hành động tiếp theo.

## 14. Tổ chức triage trong commit, PR và CI

Các điểm kiểm tra có vai trò khác nhau:

| Điểm | Mục tiêu | Cách xử lý ưu tiên |
|---|---|---|
| **IDE** | Phản hồi sớm cho người viết. | Sửa lỗi rõ ràng ngay khi còn ngữ cảnh. |
| **Trước commit** | Ngăn finding mới đơn giản đi vào lịch sử. | Chạy lint/test nhanh và xử lý lỗi có confidence cao. |
| **PR review** | Đánh giá tác động của thay đổi và finding cần ngữ cảnh. | Reviewer xem impact, likelihood, scope và contract. |
| **CI / quality gate** | Áp dụng điều kiện bắt buộc nhất quán. | Chặn điều kiện đã được xác định là không thể chấp nhận. |
| **Nhánh chính/full scan** | Quản lý nợ cũ và phát hiện vấn đề ngoài diff. | Triage theo rủi ro tổng thể và backlog. |

### Luồng triage tham chiếu

```mermaid
flowchart TD
    A[Analyzer tạo finding] --> B[Đọc rule và xác minh ngữ cảnh]
    B --> C{Finding có đúng?}
    C -- Không --> D[Ghi false positive / điều chỉnh rule]
    C -- Chưa rõ --> E[Giao owner điều tra và đặt hạn]
    C -- Có --> F[Đánh giá impact, likelihood, scope]
    F --> G[Đánh giá urgency, confidence và effort]
    G --> H[Chọn priority và biện pháp]
    H --> I{Có điều kiện blocking?}
    I -- Có --> J[Chặn merge hoặc escalation]
    I -- Không --> K[Backlog/advisory theo dõi]
    J --> L[Fix hoặc containment]
    K --> M[Remediation theo kế hoạch]
    L --> N[Chạy lại test và scan]
    M --> N
    N --> O[Xác minh và đóng finding]
```

## 15. Thời hạn xử lý và escalation

Tổ chức có thể định nghĩa SLA remediation theo mức rủi ro, nhưng không nên sao chép một bảng thời hạn chung mà không xét sản phẩm và nghĩa vụ của mình.

Một chính sách có thể quy định:

- Finding đang gây ảnh hưởng production hoặc có dấu hiệu khai thác: kích hoạt incident/security response ngay.
- Rủi ro rất cao đã xác minh: owner và người chịu trách nhiệm được chỉ định ngay; containment và remediation có mốc cụ thể.
- Rủi ro cao: đưa vào kế hoạch gần nhất, theo dõi đến khi có bằng chứng đã xử lý.
- Rủi ro trung bình: gắn vào sprint/backlog theo hotspot và chi phí trì hoãn.
- Rủi ro thấp hoặc advisory: xử lý theo cơ hội, tự động hóa hoặc xem xét định kỳ.

Mỗi mức cần định nghĩa rõ thời gian xác nhận, thời gian có kế hoạch, thời gian khắc phục và ai có quyền chấp nhận rủi ro. Thời hạn nên bắt đầu từ thời điểm finding được xác nhận hoặc theo chính sách phát hiện của tổ chức; ghi rõ mốc để tránh hiểu khác nhau.

### Khi cần escalation

- Không có owner hoặc không có nhóm nào nhận trách nhiệm.
- Finding có impact rất cao nhưng cần nhiều nhóm hoặc vendor để sửa.
- Có xung đột giữa deadline phát hành và điều kiện bảo mật bắt buộc.
- Workaround không giảm được rủi ro đủ mức.
- Finding tái xuất hiện sau khi đã đóng hoặc ảnh hưởng nhiều service.
- Có dấu hiệu incident hoặc khai thác đang diễn ra.

Escalation cần đưa ra lựa chọn và bằng chứng: rủi ro còn lại, biện pháp tạm thời, nguồn lực cần thiết và quyết định của người có thẩm quyền.

## 16. Quản lý ngoại lệ và chấp nhận rủi ro

Không phải mọi finding đều có thể sửa ngay. Nếu quyết định chấp nhận rủi ro hoặc miễn trừ, cần ghi:

- Finding, rule, commit và phạm vi bị ảnh hưởng.
- Kết quả xác minh và bằng chứng hỗ trợ.
- Impact, likelihood và rủi ro còn lại.
- Lý do chưa sửa hoặc lý do ngoại lệ cần thiết.
- Biện pháp giảm thiểu hiện có.
- Người có thẩm quyền phê duyệt.
- Owner, ngày hết hạn hoặc ngày xem xét lại.
- Điều kiện kích hoạt xử lý sớm hơn.

Accepted risk không đồng nghĩa false positive. Nếu vấn đề là thật nhưng tổ chức quyết định tạm chấp nhận, trạng thái phải phản ánh đúng điều đó. Ngoại lệ cần có phạm vi nhỏ và không được tự động áp dụng cho mọi finding cùng rule.

## 17. Theo dõi hiệu quả ưu tiên remediation

Sau khi triển khai quy trình, nhóm nên theo dõi cả chất lượng quyết định và kết quả khắc phục.

| Chỉ số | Điều cần quan sát | Cách diễn giải |
|---|---|---|
| **Time to triage** | Thời gian từ khi finding xuất hiện đến khi được xác minh và phân loại. | Cao có thể cho thấy thiếu owner hoặc báo cáo khó hiểu. |
| **Time to remediate** | Thời gian từ xác nhận đến khi có bản sửa được xác minh. | Cần phân tích theo mức rủi ro và phụ thuộc. |
| **Overdue findings** | Finding đã quá thời hạn chính sách. | Cho biết backlog rủi ro đang tích lũy. |
| **Reopen/regression rate** | Finding tái xuất hiện hoặc bản sửa gây lỗi liên quan. | Có thể cho thấy nguyên nhân gốc chưa được xử lý hoặc test thiếu. |
| **False-positive rate** | Tỷ lệ finding được xác minh là báo sai trong tập đã triage. | Gợi ý cần cải thiện rule/profile hoặc phạm vi. |
| **Accepted-risk age** | Tuổi và số lần gia hạn ngoại lệ. | Ngoại lệ lâu ngày cần review và kế hoạch thay thế. |
| **Risk distribution** | Finding theo impact, likelihood, module và business capability. | Giúp xác định vùng rủi ro tập trung. |

Không nên tối ưu số finding đã đóng bằng cách hạ severity, đổi trạng thái hoặc miễn trừ hàng loạt. Hãy xem kết quả sau triển khai, số lỗi tái diễn và mức rủi ro còn lại.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Sắp xếp chỉ theo severity scanner. | Bỏ qua bối cảnh, likelihood và ảnh hưởng nghiệp vụ. | Xác minh finding và đánh giá impact/likelihood/scope. |
| Coi confidence thấp là không cần xử lý. | Vấn đề tiềm tàng nghiêm trọng không được điều tra. | Tạo nhiệm vụ xác minh nhanh nếu impact cao. |
| Coi chưa có incident là likelihood thấp. | Thiếu telemetry hoặc thời gian quan sát bị hiểu nhầm là an toàn. | Xem khả năng tiếp cận, precondition và chất lượng dữ liệu vận hành. |
| Dùng effort để hạ priority của rủi ro lớn. | Vấn đề khó sửa bị trì hoãn vô thời hạn. | Tách containment, remediation và escalation. |
| Dùng một công thức điểm cho mọi loại finding. | Rủi ro bắt buộc bị bù trừ bởi điểm thấp ở chiều khác. | Giữ policy gate riêng cho security, safety, data và compliance. |
| Đóng finding khi code đã sửa nhưng chưa chạy lại scan/test. | Không có bằng chứng bản sửa thực sự giải quyết vấn đề. | Xác minh trên commit mới và lưu report. |
| Chấp nhận rủi ro không có thời hạn. | Ngoại lệ trở thành vĩnh viễn. | Ghi owner, approver, expiry và review date. |
| Không nhóm finding theo nguyên nhân gốc. | Nhiều ticket trùng nhau và remediation rời rạc. | Liên kết findings với một remediation item phù hợp. |

## 19. Checklist ước lượng ảnh hưởng và sắp xếp ưu tiên

### Xác minh finding

- [ ] Đã đọc rule, vị trí, severity và giới hạn analyzer.
- [ ] Đã kiểm tra source, caller, cấu hình và đường thực thi.
- [ ] Đã tìm bằng chứng độc lập và phân loại TP/FP/unknown.
- [ ] Đã ghi commit, module, owner và người xác minh.

### Đánh giá rủi ro

- [ ] Impact được xem xét theo bảo mật, dữ liệu, nghiệp vụ, khách hàng và vận hành.
- [ ] Likelihood dựa trên khả năng tiếp cận, precondition và kiểm soát hiện có.
- [ ] Scope và khả năng lan truyền được xác định.
- [ ] Urgency và deadline được ghi rõ.
- [ ] Confidence và các giả định chưa chắc chắn được nêu.
- [ ] Effort và phụ thuộc được dùng để lập kế hoạch, không che mức rủi ro.

### Quyết định và theo dõi

- [ ] Priority có lý do giải thích được, không chỉ có nhãn P1/P2/P3.
- [ ] Điều kiện blocking tuân theo policy; advisory được hiển thị riêng.
- [ ] Có owner, hành động, thời hạn và escalation path.
- [ ] Workaround có kiểm soát và thời hạn nếu chưa thể sửa ngay.
- [ ] Accepted risk có approver và ngày xem xét lại.
- [ ] Bản sửa được xác minh bằng test, scan và bằng chứng phù hợp.
- [ ] Theo dõi overdue, reopen, time-to-remediate và risk distribution.

Ưu tiên remediation tốt không chỉ là sắp xếp cảnh báo từ severity cao xuống thấp. Nhóm cần xác minh finding, hiểu hậu quả, đánh giá khả năng xảy ra và phạm vi, sau đó cân nhắc urgency, confidence và effort để chọn hành động. Khi mỗi quyết định có bằng chứng, owner và thời hạn rõ ràng, continuous inspection giúp tập trung nguồn lực vào những rủi ro đáng xử lý nhất và cải thiện chất lượng qua từng commit, PR và lần phát hành.
