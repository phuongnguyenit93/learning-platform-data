# Chọn mục tiêu cải tiến gắn với vấn đề của nhóm

Đánh giá chất lượng mã liên tục tạo ra nhiều số liệu: coverage, duplication, complexity, số finding, tỷ lệ Quality Gate đạt, thời gian pipeline và thời gian xử lý cảnh báo. Tuy nhiên, một dashboard có nhiều số liệu không tự cho biết nhóm nên cải thiện điều gì trước. Nếu chọn mục tiêu chỉ vì một metric đang thấp hoặc vì công cụ có sẵn biểu đồ, nhóm có thể tối ưu con số mà không giải quyết được khó khăn thực tế của quá trình phát triển.

Mục tiêu cải tiến cần bắt đầu từ **vấn đề mà nhóm đang gặp**, sau đó mới chọn kết quả mong muốn và chỉ số để kiểm chứng. Ví dụ, nếu developer thường bỏ qua finding vì cảnh báo không liên quan, mục tiêu phù hợp là tăng tỷ lệ cảnh báo hữu ích và giảm thời gian triage; chỉ đặt mục tiêu tăng số finding được đóng có thể khiến nhóm đóng cảnh báo vội vàng. Nếu PR thường chờ CI quá lâu, cần xác định phần thời gian nằm ở runner queue, test, scanner hay server processing trước khi đặt mục tiêu rút ngắn pipeline.

Bài học này trình bày cách chọn mục tiêu cải tiến dựa trên bằng chứng, gắn mục tiêu với kết quả mà nhóm quan tâm, chọn chỉ số phù hợp và theo dõi thay đổi trong quy trình Continuous Inspection.

## 1. Bắt đầu từ vấn đề, không bắt đầu từ metric

Một metric mô tả một khía cạnh của hệ thống. Nó không nhất thiết giải thích nguyên nhân hoặc cho biết hành động nào sẽ cải thiện kết quả.

Ví dụ:

- Coverage thấp có thể do thiếu test, report không được import, source scope sai hoặc nhiều mã sinh tự động nằm trong phạm vi đo.
- Số finding tăng có thể do code mới kém chất lượng, nhưng cũng có thể do analyzer vừa được nâng cấp hoặc profile bật thêm rule.
- Quality Gate fail nhiều có thể do vi phạm thực sự, baseline sai, report thiếu hoặc điều kiện gate không phù hợp.
- Pipeline lâu có thể do test chậm, runner queue, tải dependency, upload report hoặc server xử lý bất đồng bộ.
- Finding tồn đọng có thể do thiếu owner, thông điệp khó hiểu, ưu tiên không rõ hoặc nhóm không có thời gian sửa.

Vì vậy, trước khi chọn mục tiêu, hãy mô tả điều đang cản trở nhóm hoặc gây rủi ro cho sản phẩm. Metric chỉ được chọn sau khi biết mình cần quan sát điều gì.

### Ví dụ chuyển từ metric sang vấn đề

| Quan sát ban đầu | Câu hỏi cần tìm hiểu | Vấn đề có thể cần giải quyết |
|---|---|---|
| Coverage là 48% | Test có thiếu ở luồng quan trọng hay report sai? | Thay đổi ở luồng thanh toán chưa có test hồi quy đáng tin cậy |
| Có 900 finding mở | Bao nhiêu finding mới, có thật và còn liên quan? | Nhóm không phân biệt được rủi ro cần xử lý với cảnh báo cũ/nhiễu |
| Gate fail trên 35% PR | Fail do code, report, baseline hay tích hợp? | PR bị chặn bởi kết quả không ổn định và không rõ nguyên nhân |
| p90 CI là 22 phút | Thời gian nằm ở queue, test hay server? | Developer phải chờ quá lâu để nhận phản hồi có thể hành động |
| Duplication tăng | Đoạn trùng nằm ở đâu và có làm thay đổi khó bảo trì không? | Các quy tắc xử lý dữ liệu được sao chép giữa nhiều module và dễ lệch nhau |

Các vấn đề ở cột cuối vẫn cần được xác minh bằng dữ liệu, log, review hoặc phỏng vấn người trực tiếp làm việc. Không nên coi giả thuyết đầu tiên là nguyên nhân đã được chứng minh.

## 2. Thu thập bằng chứng về vấn đề của nhóm

Mục tiêu tốt cần dựa trên bằng chứng từ nhiều nguồn. Không phải vấn đề nào cũng được phản ánh đầy đủ qua dashboard chất lượng.

### Nguồn bằng chứng định lượng

- Pipeline/job duration, queue time, retry và failure rate.
- Finding theo rule, severity, module, branch và tuổi tồn đọng.
- Tỷ lệ true positive/false positive và thời gian triage.
- Coverage, duplication, complexity và các measures theo New Code.
- Tỷ lệ Quality Gate pass/fail và nguyên nhân thất bại.
- PR lead time, thời gian review và thời gian chờ required check.
- Defect được phát hiện sau merge hoặc sau release.
- Số ngoại lệ, suppression và finding bị reopen.

### Nguồn bằng chứng định tính

- Phản hồi của developer về finding khó hiểu hoặc không thể hành động.
- Review của code owner về rủi ro và khu vực khó sửa.
- Retrospective về nguyên nhân PR bị chậm hoặc test không ổn định.
- Phỏng vấn người trực tiếp xử lý incident hoặc defect.
- Quan sát quy trình triage, review và xử lý ngoại lệ.
- Phản hồi từ QA, security, operations và người dùng nội bộ.

### Kết hợp nhiều nguồn

Ví dụ, dashboard cho thấy thời gian triage finding tăng. Dữ liệu định lượng cho biết số finding mỗi PR tăng; phỏng vấn developer cho biết nhiều cảnh báo không nêu rõ điều kiện lỗi; review mẫu xác nhận một số rule báo sai trong framework đang dùng. Khi kết hợp ba nguồn, nhóm có cơ sở đặt mục tiêu cải thiện chất lượng cảnh báo và thông điệp, thay vì chỉ yêu cầu developer xử lý nhanh hơn.

## 3. Viết vấn đề đủ cụ thể để có thể giải quyết

Một mô tả vấn đề tốt cho biết ai bị ảnh hưởng, trong tình huống nào, hậu quả gì và có bằng chứng nào.

Mẫu diễn đạt:

> Trong [phạm vi/quy trình], [nhóm hoặc vai trò] đang gặp [vấn đề quan sát được], dẫn đến [tác động]. Bằng chứng hiện có là [metric, mẫu dữ liệu hoặc phản hồi]. Nguyên nhân giả định cần được kiểm chứng là [giả thuyết].

Ví dụ:

> Trong các PR của `order-service`, developer mất nhiều thời gian xác minh finding do nhiều cảnh báo về nullability không phù hợp với hợp đồng của framework. Tỷ lệ false positive trong mẫu triage gần đây cao và thời gian phản hồi PR tăng. Giả thuyết là một số rule đang dùng cấu hình chung chưa phản ánh pattern của module.

Mô tả này có phạm vi, tác động, bằng chứng và giả thuyết. Nó không khẳng định ngay rằng phải tắt rule; nhóm vẫn cần xác minh cấu hình, analyzer version và ví dụ code cụ thể.

### Tránh mô tả quá rộng

Các phát biểu như “chất lượng code kém”, “CI chậm”, “developer không xử lý finding” chưa đủ để chọn hành động. Hãy phân rã theo module, loại finding, loại pipeline, giai đoạn chờ hoặc nhóm người sử dụng.

## 4. Phân biệt vấn đề, nguyên nhân, mục tiêu và hành động

Bốn khái niệm này liên quan nhưng không thể thay thế nhau.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Vấn đề | Điều gì đang xảy ra và gây tác động gì? | PR chờ kết quả kiểm tra lâu, developer không biết có thể sửa gì trong lúc chờ |
| Nguyên nhân | Vì sao vấn đề xảy ra? | Scanner chờ server queue; một số test suite chạy tuần tự không cần thiết |
| Mục tiêu | Trạng thái tốt hơn cần đạt là gì? | Giảm thời gian phản hồi p90 mà vẫn giữ đủ kiểm tra bắt buộc |
| Hành động | Nhóm sẽ thử thay đổi nào? | Đo queue riêng, chạy song song test độc lập và tối ưu polling |

Không nên viết mục tiêu dưới dạng danh sách hoạt động như “cài SonarQube”, “thêm 10 rule” hoặc “tạo dashboard”. Đây là đầu việc hoặc đầu ra. Mục tiêu cần mô tả thay đổi có ý nghĩa đối với nhóm hoặc sản phẩm.

## 5. Chọn kết quả mà nhóm muốn cải thiện

Một mục tiêu nên hướng tới outcome (kết quả) thay vì chỉ output (sản phẩm được tạo ra).

Ví dụ:

- Output: thêm báo cáo coverage vào pipeline.
- Outcome: developer nhận biết được phần logic mới chưa được kiểm thử và bổ sung test trước merge.
- Output: bật thêm 20 rule static analysis.
- Outcome: phát hiện sớm hơn các lỗi có tác động cao mà không làm tăng cảnh báo sai vượt khả năng triage.
- Output: tạo dashboard Quality Gate.
- Outcome: reviewer hiểu lý do PR không đạt và có thể đưa ra quyết định nhất quán.
- Output: tối ưu cấu hình scanner.
- Outcome: rút ngắn thời gian phản hồi nhưng vẫn phân tích đúng revision và không bỏ sót report bắt buộc.

Outcome có thể cần nhiều hành động phối hợp. Ví dụ, cải thiện test quality có thể cần hướng dẫn viết test, hỗ trợ test fixture, sửa test flaky và điều chỉnh pipeline. Chỉ thêm một metric vào dashboard sẽ không tự tạo ra outcome.

## 6. Chuyển vấn đề thành mục tiêu đo được

Một mục tiêu hữu ích cần cụ thể về phạm vi, kết quả, mốc thời gian và cách xác minh. Có thể dùng cấu trúc:

> Đến [mốc thời gian], cải thiện [kết quả] trong [phạm vi] từ [baseline] lên/giảm xuống [target], được đo bằng [metric và phương pháp], đồng thời không làm xấu đi [guardrail].

Ví dụ:

> Trong hai tháng, giảm p90 thời gian từ lúc PR được cập nhật tới khi có Quality Gate result của `order-service` từ 18 phút xuống dưới 12 phút, đo trên các PR thông thường, đồng thời giữ nguyên các test bắt buộc và tỷ lệ report ingestion thành công.

Ví dụ khác:

> Trong một quý, tăng tỷ lệ finding mức cao trên New Code được xác nhận là actionable từ 65% lên ít nhất 85% trong nhóm module thanh toán, đồng thời không tăng tỷ lệ vulnerability bị bỏ sót theo quy trình kiểm tra độc lập.

Các con số trong ví dụ chỉ minh họa. Mục tiêu thực tế cần dựa trên baseline, mức biến động, rủi ro và năng lực của nhóm.

### Kiểm tra chất lượng mục tiêu

- Có liên hệ trực tiếp với một vấn đề đã được quan sát.
- Kết quả mong muốn được diễn đạt rõ.
- Phạm vi và nhóm chịu ảnh hưởng được xác định.
- Có baseline đủ tin cậy.
- Metric có định nghĩa và nguồn dữ liệu rõ.
- Target có thể đạt được nhưng vẫn tạo cải thiện có ý nghĩa.
- Có thời hạn hoặc chu kỳ đánh giá.
- Có guardrail để tránh tối ưu metric bằng cách làm giảm chất lượng khác.

## 7. Chọn metric phù hợp với vấn đề

Metric nên trả lời câu hỏi mà mục tiêu đặt ra. Không cần dùng càng nhiều metric càng tốt. Một mục tiêu thường có một metric kết quả chính, một vài metric giải thích hoặc dẫn dắt, và các guardrail để bảo vệ chất lượng.

### Metric kết quả (outcome/lagging)

Đo trạng thái cuối mà nhóm muốn thay đổi, ví dụ:

- Tỷ lệ defect lọt tới production.
- Thời gian từ push tới kết quả gate cuối.
- Tỷ lệ finding mới được xác nhận và xử lý trước merge.
- Tỷ lệ PR bị chặn do vấn đề chất lượng thực sự.
- Tỷ lệ module đáp ứng tiêu chuẩn coverage New Code.

### Metric dẫn dắt (leading)

Đo hoạt động hoặc điều kiện có khả năng tác động tới outcome, ví dụ:

- Tỷ lệ PR có test cho nhánh logic mới.
- Tỷ lệ finding được triage trong thời gian mục tiêu.
- Tỷ lệ report được gắn đúng commit SHA.
- Tỷ lệ test flaky.
- Tỷ lệ module có owner và baseline rõ.
- Tỷ lệ finding có hướng dẫn khắc phục cụ thể.

Leading metric giúp nhóm nhận biết sớm liệu hành động có đang đi đúng hướng không. Tuy nhiên, tăng một leading metric không đảm bảo outcome sẽ cải thiện; cần kiểm chứng mối quan hệ bằng dữ liệu.

### Guardrail metric

Guardrail giúp phát hiện tác dụng phụ:

- Tỷ lệ false positive không tăng.
- Test bắt buộc không bị bỏ qua.
- Tỷ lệ report ingestion không giảm.
- PR lead time không vượt mức nhóm chấp nhận.
- Tỷ lệ bypass/suppression không tăng bất thường.
- Số defect sau release không tăng.

Ví dụ, mục tiêu rút ngắn CI cần guardrail về số test bắt buộc và độ đầy đủ report. Nếu pipeline nhanh hơn chỉ vì bỏ test hoặc không đợi Quality Gate, mục tiêu đã bị tối ưu sai.

## 8. Chọn metric theo vấn đề thường gặp trong Continuous Inspection

| Vấn đề của nhóm | Mục tiêu có thể chọn | Metric chính | Guardrail cần theo dõi |
|---|---|---|---|
| Finding khó hiểu hoặc báo sai | Tăng phản hồi hữu ích cho developer | Precision, actionability rate, triage time | False negative, finding nghiêm trọng bị bỏ sót |
| PR chờ CI lâu | Rút ngắn phản hồi đầu-cuối | p50/p90 feedback time | Test coverage, report completeness, failure rate |
| Mã mới thiếu test | Tăng bằng chứng kiểm thử cho thay đổi | New Code coverage, test assertion review | Flaky test, test duration, defect escape |
| Duplication tăng ở module thường sửa | Giảm logic lặp có rủi ro bảo trì | Duplicated lines/blocks trên New Code | Complexity, readability, abstraction overhead |
| Gate fail không rõ nguyên nhân | Tăng khả năng chẩn đoán và xử lý | Tỷ lệ gate fail có nguyên nhân được phân loại | Report ingestion error, false positive |
| Finding legacy tồn đọng | Giảm rủi ro ở khu vực quan trọng | Finding theo risk/age và remediation rate | Finding mới, workload, regression |
| Scanner kết quả không ổn định | Tăng tính nhất quán của phân tích | Tỷ lệ phân tích gắn đúng revision, ingestion success | Thời gian pipeline, scanner failure |

Không nên lấy metric trong bảng làm mục tiêu mặc định. Hãy chọn theo vấn đề thực tế và định nghĩa cách đo của công cụ đang dùng.

## 9. Xác định baseline trước khi đặt target

Baseline là mức hiện tại dùng để so sánh. Nếu baseline sai hoặc không đại diện, target có thể quá dễ, quá khó hoặc không phản ánh cải thiện.

### Cần ghi nhận gì?

- Thời gian đo và khoảng dữ liệu.
- Project/module, branch và loại PR/pipeline.
- Commit/revision hoặc định nghĩa New Code.
- Phiên bản analyzer, Quality Profile và Quality Gate.
- Cách tính metric, đơn vị và nguồn dữ liệu.
- Số lượng mẫu và các trường hợp bị loại khỏi phép đo.
- Các yếu tố môi trường ảnh hưởng như runner, cache, tải server.

### Dùng phân bố thay vì một con số đơn lẻ

Với thời gian pipeline, median và p90 thường hữu ích hơn average đơn lẻ vì duration có thể có outlier. Với finding, nên xem phân bố theo rule, severity, module và tuổi issue. Với coverage, cần xem cả tổng thể và New Code.

Ví dụ, p90 pipeline 18 phút có thể do một nhóm PR lớn hoặc runner queue vào giờ cao điểm. Nếu mục tiêu áp dụng cho mọi PR, cần phân nhóm PR thông thường và PR lớn để không đặt target dựa trên hai loại workload khác nhau.

### Baseline phải nhất quán

Nếu analyzer version hoặc Quality Profile thay đổi giữa baseline và lần đo sau, số finding có thể tăng dù source không đổi. Nếu New Code definition thay đổi, coverage/duplication trên New Code có thể không còn so sánh trực tiếp được. Cần ghi nhận thay đổi cấu hình và có thể tạo baseline mới có lý do.

## 10. Chọn target khả thi và có ý nghĩa

Target nên đủ tham vọng để tạo cải thiện nhưng không khiến nhóm phải thao túng metric hoặc bỏ qua công việc quan trọng.

Khi đặt target, xem xét:

- Mức baseline và biến động tự nhiên.
- Năng lực kỹ thuật và thời gian của nhóm.
- Khối lượng PR/module được áp dụng.
- Mức độ phụ thuộc vào team khác hoặc nền tảng.
- Mức rủi ro nếu không đạt.
- Thời gian cần để thay đổi có tác dụng.
- Các guardrail cần giữ.

### Target tuyệt đối và target tương đối

- **Target tuyệt đối:** ví dụ p90 feedback time dưới 12 phút.
- **Target tương đối:** ví dụ giảm p90 ít nhất 20% so với baseline.

Target tuyệt đối dễ hiểu khi nhóm có SLA rõ. Target tương đối hữu ích khi các module có baseline khác nhau. Có thể dùng cả hai, nhưng phải xác định cách xử lý nếu baseline thay đổi hoặc quy mô workload thay đổi.

### Không đặt target chỉ để đạt màu xanh

Nếu coverage tăng bằng cách thêm test không có assertion hữu ích, metric đẹp nhưng chất lượng test không tăng. Nếu số finding giảm do tắt rule, dashboard đẹp nhưng khả năng phát hiện suy giảm. Nếu pipeline nhanh hơn do bỏ scan, outcome không được cải thiện. Hãy luôn hỏi: “Hành vi hoặc rủi ro nào thực sự thay đổi khi metric đạt target?”

## 11. Ưu tiên vấn đề để chọn mục tiêu trước

Nhóm thường có nhiều vấn đề hơn khả năng cải thiện cùng lúc. Cần chọn một số mục tiêu có tác động cao và có thể kiểm chứng.

Các tiêu chí ưu tiên:

- **Impact:** mức ảnh hưởng tới người dùng, reliability, security hoặc tốc độ phát triển.
- **Frequency:** vấn đề xảy ra thường xuyên tới mức nào.
- **Scope:** bao nhiêu module, PR hoặc người bị ảnh hưởng.
- **Risk:** hậu quả nếu không giải quyết.
- **Evidence strength:** bằng chứng về vấn đề và nguyên nhân chắc chắn tới đâu.
- **Effort:** công sức và phụ thuộc cần thiết.
- **Control:** nhóm có khả năng tác động trực tiếp tới nguyên nhân không.
- **Time to value:** bao lâu có thể quan sát thay đổi.

### Ma trận tác động và khả năng thực hiện

| | Khả năng thực hiện cao | Khả năng thực hiện thấp |
|---|---|---|
| Tác động cao | Ưu tiên thử nghiệm sớm | Lập kế hoạch, giảm phụ thuộc hoặc chia nhỏ |
| Tác động thấp | Làm khi chi phí nhỏ hoặc kết hợp công việc khác | Đưa xuống backlog, xem lại khi bối cảnh đổi |

Ma trận là công cụ hỗ trợ thảo luận, không thay thế đánh giá rủi ro. Một vấn đề bảo mật nghiêm trọng có thể cần ưu tiên ngay cả khi việc khắc phục khó.

### Ví dụ ưu tiên

Giả sử nhóm có ba vấn đề:

1. Finding security nghiêm trọng trong một luồng xử lý dữ liệu.
2. CI p90 chậm do runner queue.
3. Duplication tăng nhẹ trong các file cấu hình ít thay đổi.

Vấn đề thứ nhất có thể có tác động/rủi ro cao và cần được xử lý theo quy trình bảo mật. Vấn đề thứ hai ảnh hưởng rộng tới developer và có thể cải thiện bằng capacity/scheduling. Vấn đề thứ ba có thể đưa vào backlog nếu chưa gây khó khăn thực tế. Chọn mục tiêu không chỉ dựa trên metric nào dễ đo nhất.

## 12. Liên kết mục tiêu với giả thuyết cải tiến

Sau khi chọn vấn đề và outcome, viết giả thuyết mô tả hành động dự kiến tạo ra thay đổi như thế nào.

Mẫu:

> Nếu chúng ta [thay đổi cụ thể] cho [phạm vi], thì [metric/outcome] sẽ thay đổi theo [hướng/mức], vì [cơ chế hoặc nguyên nhân đã quan sát]. Chúng ta sẽ kiểm chứng bằng [dữ liệu], đồng thời theo dõi [guardrail].

Ví dụ:

> Nếu nhóm điều chỉnh cấu hình một rule nullability cho pattern framework đã được xác minh và cải thiện thông điệp finding, thì tỷ lệ finding actionable trong module sẽ tăng và thời gian triage giảm, vì developer không còn phải điều tra nhiều cảnh báo không áp dụng. Nhóm sẽ triage mẫu finding trước/sau và theo dõi tỷ lệ issue nghiêm trọng được phát hiện qua review độc lập.

Giả thuyết giúp nhóm tránh hành động theo cảm tính. Nếu kết quả không như dự kiến, có thể nguyên nhân ban đầu sai hoặc thay đổi chưa đủ tác động.

## 13. Thiết kế thử nghiệm cải tiến nhỏ

Không phải mục tiêu nào cũng cần triển khai trên toàn bộ module cùng lúc. Nếu rủi ro thấp và có thể giới hạn phạm vi, hãy thử nghiệm nhỏ để kiểm tra giả thuyết.

Quy trình:

1. Chọn một module, loại PR hoặc nhóm developer đại diện.
2. Ghi baseline và metric guardrail.
3. Mô tả thay đổi cụ thể và thời gian thử nghiệm.
4. Giữ các điều kiện khác ổn định nếu có thể.
5. Thu thập metric và phản hồi định tính.
6. So sánh với baseline hoặc nhóm đối chứng phù hợp.
7. Ghi yếu tố gây nhiễu và giới hạn kết luận.
8. Quyết định mở rộng, điều chỉnh hoặc dừng thử nghiệm.

Nếu thay đổi đồng thời scanner version, Quality Profile, CI runner và ngưỡng gate, rất khó biết yếu tố nào tạo ra kết quả. Nên thay đổi từng nhóm yếu tố có thể tách biệt hoặc ghi rõ chúng trong phân tích.

### Không suy ra quan hệ nhân quả chỉ từ tương quan

Nếu thời gian pipeline giảm sau khi nhóm thay đổi cache, điều đó chưa chứng minh cache là nguyên nhân duy nhất. Có thể số PR nhỏ hơn, tải runner thấp hơn hoặc test suite ít hơn. Hãy so sánh các run tương đồng và theo dõi các yếu tố môi trường.

## 14. Theo dõi mục tiêu bằng bảng chỉ số gọn

Một bảng theo dõi tốt nên làm rõ mục tiêu, metric, nguồn dữ liệu, owner và nhịp xem xét.

Ví dụ:

| Thành phần | Ví dụ |
|---|---|
| Vấn đề | Developer mất nhiều thời gian triage finding không hữu ích |
| Outcome | Tăng tỷ lệ finding mới có thể hành động |
| Metric chính | Actionability rate trên mẫu finding đã triage |
| Baseline | 62% trong 60 finding được đánh giá |
| Target | Ít nhất 80% trong quý tới |
| Leading metric | Tỷ lệ finding có thông điệp nêu điều kiện và hướng kiểm tra |
| Guardrail | False negative nghiêm trọng không tăng; số finding bị bỏ qua không tăng |
| Phạm vi | Hai module Java có nhiều PR |
| Owner | Quality owner cùng code owners |
| Review cadence | Hàng tuần trong pilot, hàng tháng sau rollout |

Số liệu chỉ là ví dụ minh họa. Cần ghi cả số lượng mẫu, cách chọn mẫu và tiêu chí actionability để người đọc không hiểu 80% là độ chính xác tuyệt đối của toàn bộ analyzer.

### Dashboard nên trả lời câu hỏi

- Vấn đề đang cải thiện hay xấu đi?
- Thay đổi nào đã được thử nghiệm?
- Metric chính và guardrail đang ở đâu so với target?
- Dữ liệu có đủ mẫu và đúng revision không?
- Ai chịu trách nhiệm hành động tiếp theo?
- Có quyết định nào cần đưa ra trong kỳ review này?

Nếu dashboard chỉ có nhiều biểu đồ mà không dẫn tới quyết định, hãy giảm số metric và làm rõ câu hỏi quản lý cần trả lời.

## 15. Gán owner và nhịp xem xét

Mục tiêu không có owner thường trở thành một chỉ số được theo dõi nhưng không có hành động. Owner chịu trách nhiệm điều phối việc đo, phân tích và đề xuất bước tiếp theo; không nhất thiết tự thực hiện mọi thay đổi.

Vai trò có thể gồm:

- **Engineering lead:** xác nhận vấn đề ưu tiên và kết quả mong muốn.
- **Quality owner:** định nghĩa metric, baseline, cách lấy mẫu và báo cáo.
- **Developer/code owner:** xác minh nguyên nhân và thực hiện thay đổi trong module.
- **CI/platform owner:** cung cấp dữ liệu pipeline, scanner và tích hợp đáng tin cậy.
- **Security/QA:** hỗ trợ đánh giá rủi ro, test và guardrail khi cần.

Nhịp xem xét nên phù hợp với tốc độ thay đổi. Trong thử nghiệm, nhóm có thể review hàng tuần để phát hiện sớm vấn đề; khi quy trình ổn định, có thể xem theo sprint hoặc tháng. Với sự cố nghiêm trọng, không chờ đến buổi review định kỳ.

## 16. Phân biệt mục tiêu cải tiến với chỉ tiêu cá nhân

Metric chất lượng mã thường phản ánh hệ thống, quy trình và bối cảnh làm việc. Không nên dùng số finding, số dòng code, coverage hoặc tốc độ đóng issue đơn lẻ để xếp hạng developer.

Ví dụ, một developer sửa module legacy có nhiều finding có thể tạo nhiều issue được phát hiện hơn người chỉ làm module mới. Nếu dùng số finding đóng làm KPI cá nhân, có thể khuyến khích chọn việc dễ, đóng cảnh báo vội hoặc tránh xử lý khu vực rủi ro cao.

Nên dùng metric để:

- Tìm điểm nghẽn trong quy trình.
- Đánh giá hiệu quả của thay đổi hệ thống.
- Xác định nơi cần hỗ trợ hoặc đào tạo.
- Theo dõi xu hướng ở cấp nhóm/module.
- Kiểm chứng giả thuyết cải tiến.

Khi đánh giá đóng góp cá nhân, cần dùng bối cảnh, chất lượng quyết định, hợp tác và kết quả công việc rộng hơn; không suy luận từ một metric kỹ thuật.

## 17. Các sai lầm khi chọn mục tiêu cải tiến

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Bắt đầu từ metric đang thấp | Có thể tối ưu sai vấn đề | Xác định tác động và nguyên nhân trước |
| Chọn quá nhiều mục tiêu | Nguồn lực bị phân tán, khó biết điều gì hiệu quả | Chọn ít mục tiêu có tác động cao |
| Nhầm output với outcome | Tạo dashboard/tool nhưng hành vi không đổi | Viết kết quả cần đạt đối với nhóm/sản phẩm |
| Không có baseline | Không biết cải thiện bao nhiêu | Đo hiện trạng với phạm vi và phương pháp rõ |
| Target quá dễ hoặc quá xa | Không tạo thay đổi hoặc làm nhóm thao túng metric | Dùng dữ liệu, năng lực và mức rủi ro |
| Chỉ dùng metric kết quả | Phát hiện muộn khi mục tiêu lệch hướng | Thêm leading metric và guardrail |
| Dùng metric không liên quan vấn đề | Hành động không tác động outcome | Chọn metric trả lời đúng câu hỏi |
| Thay nhiều yếu tố cùng lúc | Không biết nguyên nhân tạo kết quả | Thử nghiệm có kiểm soát và ghi thay đổi |
| Bỏ qua yếu tố gây nhiễu | Kết luận sai về hiệu quả | Phân nhóm run/module và xem bối cảnh |
| Dùng metric để xếp hạng cá nhân | Tạo hành vi tối ưu con số | Dùng metric ở cấp hệ thống và thảo luận có ngữ cảnh |

## 18. Ví dụ hoàn chỉnh: chọn mục tiêu cải thiện phản hồi CI

Giả sử nhóm phát hiện developer thường phải chờ lâu sau khi push PR. Một số thành viên đề xuất “giảm thời gian pipeline 30%”. Trước khi chấp nhận, nhóm cần làm rõ vấn đề.

### Bước 1: Xác minh vấn đề

Nhóm thu thập dữ liệu trong vài tuần và nhận thấy p90 từ push tới Quality Gate result cao hơn mục tiêu nội bộ. Phân tích theo stage cho thấy build/test tương đối ổn định; phần tăng chủ yếu nằm ở runner queue và server processing vào giờ cao điểm.

### Bước 2: Viết outcome

Outcome được chọn là giảm thời gian chờ phản hồi cuối trên PR để developer có thể sửa sớm hơn.

### Bước 3: Chọn metric

- Metric chính: p90 end-to-end feedback time.
- Leading metrics: runner queue time, server queue time, thời gian upload.
- Guardrails: test bắt buộc vẫn chạy; report gắn đúng commit; tỷ lệ ingestion thành công không giảm; Quality Gate vẫn được chờ tới kết quả cuối.

### Bước 4: Đặt baseline và target

Nhóm đo p90 là 18 phút trên các PR thông thường, với số mẫu và phạm vi được ghi rõ. Target thử nghiệm là giảm xuống dưới 12 phút trong một chu kỳ cải tiến. Đây là mục tiêu minh họa; nhóm cần xác nhận khả năng runner/server trước khi cam kết.

### Bước 5: Viết giả thuyết

Nếu điều chỉnh lịch chạy để giảm đỉnh tải runner và giới hạn số full analysis đồng thời vào giờ cao điểm, queue time sẽ giảm mà không cần bỏ test hoặc scan. Nhóm sẽ theo dõi queue duration, end-to-end time và report completeness.

### Bước 6: Thử nghiệm và review

Nhóm thử trên một tập pipeline đại diện, so sánh với baseline, kiểm tra giờ chạy và quy mô PR. Nếu queue giảm nhưng server processing tăng, có thể workload chỉ được chuyển từ runner sang server; cần điều chỉnh concurrency hoặc capacity ở cả hai phía.

### Bước 7: Quyết định

Nếu outcome và guardrail đạt, mở rộng cấu hình. Nếu không, cập nhật giả thuyết và tiếp tục điều tra. Không tuyên bố thành công chỉ vì một lần chạy nhanh hơn.

## 19. Checklist chọn mục tiêu cải tiến

- [ ] Vấn đề được mô tả bằng tác động cụ thể tới developer, reviewer, sản phẩm hoặc vận hành.
- [ ] Có bằng chứng định lượng và định tính hỗ trợ.
- [ ] Phạm vi module, branch, loại PR hoặc quy trình được xác định.
- [ ] Đã phân biệt triệu chứng, nguyên nhân giả định và nguyên nhân đã xác minh.
- [ ] Mục tiêu mô tả outcome thay vì chỉ liệt kê hoạt động/output.
- [ ] Metric chính trực tiếp phản ánh kết quả mong muốn.
- [ ] Có leading metric để theo dõi tiến triển sớm.
- [ ] Có guardrail để ngăn tối ưu metric làm giảm chất lượng khác.
- [ ] Baseline có thời gian, phạm vi, phương pháp và số lượng mẫu rõ.
- [ ] Target khả thi, có ý nghĩa và có mốc đánh giá.
- [ ] Mục tiêu được ưu tiên theo impact, risk, frequency, effort và khả năng kiểm soát.
- [ ] Có giả thuyết giải thích vì sao hành động dự kiến sẽ tạo kết quả.
- [ ] Có owner và nhịp xem xét.
- [ ] Có kế hoạch thử nghiệm và cách xử lý yếu tố gây nhiễu.
- [ ] Metric không bị dùng đơn lẻ để xếp hạng cá nhân.
- [ ] Có quyết định tiếp theo nếu đạt, không đạt hoặc dữ liệu chưa đủ.

## Kết luận

Chọn mục tiêu cải tiến hiệu quả bắt đầu bằng việc hiểu vấn đề thật của nhóm và tác động của nó, sau đó mới xác định outcome, metric, baseline, target và hành động. Metric chính cho biết kết quả có thay đổi không; leading metric giúp theo dõi tiến triển; guardrail bảo vệ chất lượng và độ tin cậy. Khi mục tiêu có phạm vi, owner, giả thuyết và phương pháp đo rõ ràng, nhóm có thể thử nghiệm cải tiến trong Continuous Inspection, học từ bằng chứng và tập trung nguồn lực vào vấn đề tạo giá trị lớn nhất.
