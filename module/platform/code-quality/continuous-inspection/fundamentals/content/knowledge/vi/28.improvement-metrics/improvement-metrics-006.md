# Đối chiếu cảnh báo với lỗi thực tế lọt qua quy trình

## 1. Vì sao cần đối chiếu cảnh báo với lỗi thực tế?

Continuous inspection tạo ra cảnh báo từ rule, quality profile và các phép đo như coverage, duplication, complexity. Những cảnh báo này giúp nhóm phát hiện rủi ro trước khi code được merge hoặc phát hành. Tuy nhiên, một finding không tự động đồng nghĩa với một defect đã xảy ra. Ngược lại, một defect xuất hiện trong production không nhất thiết đã được scanner nhận diện trước đó.

Nếu chỉ đếm tổng số warning, nhóm có thể kết luận sai về hiệu quả kiểm tra. Số warning giảm có thể do code tốt hơn, nhưng cũng có thể do tắt rule, thu hẹp scope hoặc thay đổi profile. Số warning tăng có thể phản ánh chất lượng giảm, nhưng cũng có thể do analyzer mới phát hiện tốt hơn. Tương tự, ít incident không chứng minh scanner đã phát hiện đủ rủi ro; có thể lỗi chưa có cơ hội xuất hiện hoặc chưa được báo cáo.

Đối chiếu cảnh báo với lỗi thực tế giúp trả lời những câu hỏi quan trọng:

- Cảnh báo nào đã chỉ ra nguyên nhân của defect về sau?
- Cảnh báo nào không liên quan hoặc không thể hành động?
- Defect nào đã lọt qua mà quy trình có thể phát hiện sớm hơn?
- Rule, severity, test hoặc quality gate nào cần điều chỉnh?
- Nhóm có đang giảm rủi ro thực tế hay chỉ làm thay đổi số liệu trên dashboard?

Mục tiêu là cải thiện khả năng phát hiện và ngăn lỗi, đồng thời giảm cảnh báo gây nhiễu. Việc đối chiếu phải dựa trên bằng chứng và giữ được mối liên hệ giữa source, finding, commit, test, release và incident.

## 2. Phân biệt warning, finding, defect và incident

Các khái niệm cần được dùng nhất quán trước khi đo lường.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Rule | Quy tắc kiểm tra một mẫu rủi ro hoặc yêu cầu chất lượng | Phát hiện resource không được đóng |
| Finding/issue | Một vị trí cụ thể mà analyzer cho rằng vi phạm rule | Một nhánh code bỏ qua xử lý exception |
| Warning | Cách giao diện hoặc pipeline hiển thị finding | PR annotation mức Major |
| Defect/bug | Hành vi phần mềm sai so với yêu cầu hoặc hợp đồng | Đơn hàng bị tính tổng sai |
| Incident | Sự kiện vận hành gây ảnh hưởng hoặc cần phản ứng | Người dùng không thể thanh toán |
| Escaped defect | Defect không được ngăn hoặc phát hiện trước mốc kiểm soát đã định | Lỗi được phát hiện sau merge hoặc production release |

Một warning có thể không phải defect. Ví dụ, analyzer báo một nhánh có thể null nhưng invariant của hệ thống bảo đảm giá trị luôn tồn tại. Finding có thể là false positive hoặc cần thêm ngữ cảnh để đánh giá.

Một defect có thể không có finding tương ứng. Ví dụ, lỗi do cấu hình production, dữ liệu bất thường, race condition hoặc quy tắc nghiệp vụ không được biểu diễn trong rule hiện tại.

Cũng cần phân biệt finding và defect đã biết từ trước. Finding mới xuất hiện trong analysis hiện tại không nhất thiết là code mới; nó có thể được phát hiện do nâng scanner hoặc thay profile. Defect được phát hiện trong một release có thể bắt nguồn từ commit cũ.

## 3. Định nghĩa mốc “lọt qua quy trình”

Không có một mốc chung cho mọi tổ chức. Trước khi tính escaped defect, nhóm phải thống nhất mốc kiểm soát mà defect đáng lẽ được phát hiện.

Một số mốc thường dùng:

- Trước khi PR được merge.
- Trước khi commit vào nhánh chính.
- Trước khi build artifact release.
- Trước khi deploy staging.
- Trước khi deploy production.
- Trước khi người dùng hoặc hệ thống downstream bị ảnh hưởng.

Ví dụ, defect được tìm thấy trong integration test sau merge nhưng trước release đã lọt qua PR gate, nhưng chưa chắc đã lọt qua release process. Defect chỉ được phát hiện từ production incident đã lọt qua cả các kiểm tra trước deploy.

Hãy ghi rõ mốc trong báo cáo. Có thể dùng hai chỉ số riêng: escaped-before-release và escaped-to-production. Không gộp chúng thành một tỷ lệ nếu mục đích và mức tác động khác nhau.

## 4. Mối quan hệ giữa finding và defect là nhiều-nhiều

Không nên giả định một finding tương ứng chính xác một defect.

- Một finding có thể liên quan tới nhiều defect nếu cùng một nguyên nhân gốc xuất hiện ở nhiều luồng.
- Nhiều finding có thể cùng góp phần tạo ra một defect.
- Một defect có thể bắt nguồn từ nhiều commit và nhiều module.
- Finding có thể được sửa trước khi defect xảy ra; khi đó finding là tín hiệu rủi ro được xử lý kịp thời.
- Một finding có thể tồn tại lâu nhưng chưa gây defect trong thời gian quan sát.
- Một defect có thể không có finding vì rule chưa tồn tại hoặc rủi ro nằm ngoài khả năng phân tích tĩnh.

Ví dụ: một hàm tính thuế có complexity cao và thiếu test. Một finding về nhánh logic khó kiểm tra và một finding về duplicated calculation có thể cùng liên quan tới lỗi làm tròn tiền. Ngược lại, finding về duplicated code có thể không liên quan tới incident thanh toán do timeout ở database.

Vì vậy, việc liên kết phải ghi rõ mức quan hệ và bằng chứng, không chỉ ghép theo tên module hoặc thời điểm gần nhau.

## 5. Phân loại kết quả đối chiếu

Một bộ nhãn thống nhất giúp phân tích và cải tiến.

| Nhãn | Khi sử dụng | Ý nghĩa đối với quy trình |
|---|---|---|
| True positive (TP) | Finding chỉ ra đúng nguyên nhân hoặc điều kiện dẫn tới defect | Rule có giá trị phát hiện |
| False positive (FP) | Finding không phản ánh rủi ro thực trong ngữ cảnh đã xác minh | Cần cải thiện rule hoặc cấu hình |
| Actionable warning | Finding là rủi ro hợp lệ cần xử lý, dù chưa có defect | Cảnh báo có ích ngay cả khi chưa xảy ra lỗi |
| Accepted risk | Rủi ro được owner chấp nhận có lý do và thời hạn | Cần theo dõi và xem xét lại |
| Duplicate finding | Nhiều finding mô tả cùng một vấn đề thực tế | Cần gom hoặc cải thiện cách trình bày |
| Missed detection (FN) | Defect có thể được phát hiện bằng kiểm tra phù hợp nhưng không có finding/check tương ứng | Có khoảng trống rule, test hoặc scope |
| Out of scope | Defect nằm ngoài phạm vi công cụ hoặc policy hiện tại | Có thể cần kiểm soát khác |
| Insufficient evidence | Chưa đủ dữ liệu để kết luận | Không ép nhãn TP/FP |

Cần tránh dùng “false positive” như nhãn cho mọi finding chưa gây defect. Một finding có thể là actionable warning dù chưa từng xảy ra lỗi. Việc không quan sát thấy defect không chứng minh cảnh báo sai.

## 6. Xây dựng quy trình liên kết finding với defect

Một quy trình đối chiếu có thể đi theo các bước:

1. Thu thập finding từ scanner và PR checks.
2. Chuẩn hóa finding identity theo project, rule, file và vị trí.
3. Thu thập defect/bug/incident từ tracker và hệ thống vận hành.
4. Ghi commit, release và module liên quan.
5. Phân tích nguyên nhân gốc của defect.
6. Xác định finding nào có thể phát hiện điều kiện gây lỗi.
7. Ghi quan hệ, bằng chứng, mức tin cậy và người xác nhận.
8. Phân loại TP, FP, actionable, accepted risk, missed hoặc insufficient evidence.
9. Đưa kết quả vào dashboard và backlog cải tiến.
10. Đánh giá lại sau khi rule, test hoặc gate được thay đổi.

Quy trình cần có owner. Nếu không ai chịu trách nhiệm xác nhận liên kết, dữ liệu sẽ nhanh chóng trở thành các nhãn tự động thiếu tin cậy.

## 7. Dữ liệu cần lưu để đối chiếu

Nên lưu metadata đủ để truy nguyên từ finding tới defect.

| Nhóm dữ liệu | Trường gợi ý |
|---|---|
| Finding | Finding key, rule key, severity, file, line/range, message |
| Analysis | Analysis ID, scanner version, profile revision, gate revision, scope |
| Source | Repository, branch, commit SHA, pull request |
| Build | Pipeline run ID, build ID, artifact digest |
| Release | Release ID, deployed version/digest, environment |
| Defect | Ticket ID, defect type, severity, discovered date |
| Incident | Incident ID, impact, affected service, start/end time |
| Root cause | Module, function, failure mechanism, contributing factors |
| Link | Finding-to-defect relation, evidence, confidence, reviewer |
| Disposition | TP/FP/actionable/accepted/missed/out-of-scope |
| Remediation | Fix commit, rule/test/gate change, verification result |

Không lưu nội dung nhạy cảm hoặc dữ liệu người dùng trong dashboard chung. Dùng ID và liên kết có kiểm soát truy cập tới incident report hoặc ticket chi tiết.

### 7.1. Giữ identity ổn định qua nhiều lần analysis

Line number có thể đổi khi file được chỉnh sửa. Scanner có thể tạo issue key mới sau khi rule hoặc parser thay đổi. Chỉ dùng file path và line number để nối finding qua thời gian có thể tạo liên kết sai.

Ưu tiên issue key ổn định do nền tảng cung cấp, kết hợp rule key, component identity và commit context. Nếu phải tự tạo identity, ghi rõ thuật toán và xử lý rename/move. Không coi hai finding có cùng message là cùng một issue nếu vị trí hoặc nguyên nhân khác nhau.

## 8. Phân tích nguyên nhân gốc trước khi gắn nhãn

Khi một defect được báo cáo, nhóm cần xác định cơ chế lỗi:

- Điều kiện đầu vào nào làm lỗi xuất hiện?
- Code path hoặc component nào gây ra hành vi sai?
- Lỗi xuất hiện từ commit nào?
- Test nào đã chạy và vì sao không phát hiện?
- Scanner có rule tương ứng không?
- Rule có chạy trên file/module đó không?
- Finding có tồn tại trước khi merge không?
- Finding có bị suppress, accepted hoặc bị phân loại thấp không?
- Gate có nhận kết quả hay chỉ kiểm tra trạng thái submit?
- Có yếu tố môi trường hoặc cấu hình ngoài source không?

Chỉ sau khi có đủ bằng chứng mới liên kết defect với finding. Nếu nguyên nhân là race condition trong runtime mà scanner không phân tích được, không nên gán false negative cho rule static analysis một cách máy móc. Có thể đó là khoảng trống ở integration test, concurrency test hoặc monitoring.

## 9. True positive: cảnh báo có giá trị

Một finding được xem là true positive khi nó phản ánh điều kiện rủi ro thực tế và có liên quan tới defect hoặc hành vi không an toàn đã xác minh.

Bằng chứng có thể gồm:

- Root-cause analysis chỉ ra đúng đoạn code hoặc điều kiện mà rule cảnh báo.
- Test tái hiện defect thất bại trước khi sửa và pass sau khi sửa.
- Log/trace cho thấy execution đi qua nhánh mà finding mô tả.
- Code review xác nhận vi phạm hợp đồng hoặc invariant.
- Security investigation xác nhận finding là đường khai thác thực tế.

Không cần chờ defect xảy ra mới công nhận finding có giá trị. Nếu finding chỉ ra nguy cơ hợp lệ và được sửa trước khi tạo lỗi, nó là actionable warning; có thể đánh giá là true positive của rule dựa trên review/test evidence nhưng không được tính như defect đã xảy ra.

## 10. False positive: cảnh báo không đúng trong ngữ cảnh

Một finding là false positive khi phân tích ngữ cảnh chứng minh điều kiện mà rule cảnh báo không tồn tại hoặc không tạo rủi ro như mô tả.

Ví dụ:

- Analyzer không nhận ra null check ở lớp gọi.
- Rule không hiểu annotation hoặc framework contract của dự án.
- Code generated bị quét như code do developer viết.
- Một API được đánh dấu deprecated nhưng vẫn được hỗ trợ trong compatibility layer.
- Pattern được phát hiện là duplication nhưng khác biệt có chủ đích và không làm tăng chi phí bảo trì.

Trước khi gắn FP, hãy kiểm tra rule semantics và cấu hình. Có thể finding vẫn đúng nhưng không quan trọng với context cụ thể; trường hợp đó nên được phân loại accepted risk hoặc not actionable theo taxonomy nội bộ, không tự động xem là FP.

Mọi FP nên có bằng chứng, người xác nhận và lý do. Nếu cùng loại FP lặp lại, xem xét sửa rule parameter, bổ sung framework model hoặc loại trừ scope thật sự không áp dụng. Tránh suppression quá rộng vì có thể che defect thật.

## 11. Missed detection: defect không được cảnh báo

Missed detection xảy ra khi defect được xác nhận nhưng các kiểm tra đang chạy không phát hiện ra trước mốc kiểm soát đã định.

Có nhiều nguyên nhân:

- Không có rule phù hợp.
- Rule có nhưng bị disable hoặc severity thấp.
- File/module nằm ngoài analysis scope.
- Scanner không hỗ trợ ngôn ngữ hoặc framework.
- Scanner không nhận được source, bytecode hoặc report cần thiết.
- Finding bị suppress hoặc triage sai.
- Test không bao phủ điều kiện gây lỗi.
- Integration giữa các module không được kiểm tra.
- Lỗi chỉ xuất hiện trong cấu hình hoặc dữ liệu production.
- Quality gate không chặn trạng thái failed/pending đúng cách.

Missed detection cần được phân loại theo lớp kiểm soát. Một lỗi mà static analyzer không thể phát hiện nhưng integration test có thể phát hiện là khoảng trống test strategy; không nhất thiết là thiếu rule.

### 11.1. Phân biệt “không có finding” và “finding không được xử lý”

Có ít nhất hai trường hợp khác nhau:

1. Scanner không tạo finding dù defect nằm trong khả năng phát hiện của rule: missed detection ở bước analysis.
2. Finding đã tồn tại nhưng bị ignore, severity không đủ, gate không bắt buộc hoặc reviewer bỏ qua: detection đã xảy ra nhưng control không ngăn lỗi.

Hai trường hợp đòi hỏi hành động khác nhau. Trường hợp đầu cần cải thiện rule/scope/test; trường hợp sau cần cải thiện severity, ownership, workflow và gate enforcement.

## 12. Xây dựng confusion matrix đúng phạm vi

Confusion matrix thường dùng để mô tả kết quả phân loại.

| | Defect/risk được xác nhận | Không có defect/risk tương ứng được xác nhận |
|---|---:|---:|
| Có cảnh báo phù hợp | True positive (TP) | False positive (FP) |
| Không có cảnh báo phù hợp | False negative (FN) | True negative (TN) |

Trong thực tế, TN rất khó đếm. Một repository có hàng triệu dòng code không được cảnh báo không đồng nghĩa mọi dòng đều đã được xác minh là an toàn. Vì vậy, không nên tính accuracy bằng TN ước lượng tùy tiện.

TP, FP và FN cũng cần đơn vị phân tích rõ: finding, defect, component, PR hay release. Không trộn finding count với defect count trong cùng công thức.

Có thể tạo confusion matrix theo rule family, language, module hoặc loại kiểm soát. Mỗi nhóm cần cùng định nghĩa và cùng cửa sổ quan sát.

## 13. Precision: tỷ lệ cảnh báo có giá trị

Precision đo tỷ lệ cảnh báo được xác nhận là đúng trong tập cảnh báo đã đánh giá:

\[
Precision = \frac{TP}{TP + FP}
\]

Precision cao nghĩa là ít cảnh báo bị xác định sai trong tập đã triage. Precision thấp có thể khiến developer mất niềm tin, tốn thời gian xem warning hoặc bỏ qua cả cảnh báo quan trọng.

Ví dụ: trong 100 finding đã được review, 75 finding được xác nhận là rủi ro hợp lệ và 25 là false positive.

\[
Precision = \frac{75}{75 + 25} = 75\%
\]

Chỉ số này không cho biết scanner đã bỏ sót bao nhiêu defect. Một rule có precision cao nhưng chỉ phát hiện rất ít trường hợp vẫn có thể có recall thấp.

Không tính precision trên những finding chưa được triage như thể chúng là TP. Báo riêng số lượng và tỷ lệ finding đã được đánh giá.

## 14. Recall: khả năng phát hiện defect trong tập đã biết

Recall đo tỷ lệ defect thuộc phạm vi đánh giá mà hệ thống kiểm tra đã phát hiện:

\[
Recall = \frac{TP}{TP + FN}
\]

Ví dụ: trong 40 defect đã được xác nhận là có thể phát hiện bởi bộ kiểm tra, 30 defect có finding hoặc test failure tương ứng trước mốc kiểm soát; 10 defect bị bỏ sót.

\[
Recall = \frac{30}{30 + 10} = 75\%
\]

Recall phụ thuộc mạnh vào chất lượng tập defect và tiêu chí “có thể phát hiện”. Nếu nhóm chỉ ghi nhận incident production mà không rà soát defect nội bộ, mẫu có thể thiên lệch. Nếu đưa các lỗi ngoài phạm vi scanner vào FN, recall của scanner bị đánh giá sai.

Với continuous inspection, có thể đo recall riêng cho static analysis, unit tests, integration tests hoặc toàn bộ CI control. Phải ghi rõ phạm vi nào được tính.

## 15. False positive rate và giới hạn của true negative

False positive rate thường được định nghĩa:

\[
FPR = \frac{FP}{FP + TN}
\]

Công thức yêu cầu xác định được cả TN. Trong codebase, việc đếm TN rất khó vì không thể review từng vị trí không có warning để chứng minh không có rủi ro. Vì vậy, FPR chỉ nên dùng khi có tập đánh giá được lấy mẫu và gán nhãn theo phương pháp rõ ràng.

Trong vận hành hàng ngày, precision, actionable rate, tỷ lệ finding được triage và thời gian xử lý thường thực dụng hơn. Nếu báo FPR, mô tả cách lấy mẫu TN, phạm vi source và giới hạn của kết luận.

## 16. Đo escaped defect rate

Một chỉ số vận hành hữu ích là tỷ lệ defect lọt qua một mốc kiểm soát.

Ví dụ định nghĩa theo defect:

\[
Escaped\ Defect\ Rate =
\frac{\text{Defect được phát hiện sau mốc kiểm soát}}
{\text{Tổng defect được xác nhận trong phạm vi}}
\times 100\%
\]

Cần xác định rõ:

- Mốc kiểm soát là PR merge, release hay production.
- Defect nào thuộc phạm vi sản phẩm/nhóm.
- Cửa sổ thời gian phát hiện sau mốc.
- Severity nào được tính.
- Cách xử lý defect trùng hoặc nhiều ticket cùng root cause.
- Defect nào không liên quan tới code hoặc không thuộc phạm vi kiểm tra.

Ví dụ: trong một quý, nhóm xác nhận 50 defect thuộc phạm vi; 8 defect được phát hiện sau khi đã deploy production.

\[
Escaped\ Defect\ Rate = \frac{8}{50} \times 100\% = 16\%
\]

Con số này cần được diễn giải cùng severity và tác động. Một defect nghiêm trọng có thể quan trọng hơn nhiều defect nhỏ. Có thể báo thêm escaped critical/high defects và thời gian phát hiện.

## 17. Đo detection coverage theo lớp kiểm soát

Một defect có thể được phát hiện ở nhiều giai đoạn. Hãy ghi stage đầu tiên phát hiện:

- Local lint/test.
- PR static analysis.
- PR unit test.
- PR integration/contract test.
- Main branch full analysis.
- Nightly test/scan.
- Staging validation.
- Production monitoring hoặc customer report.

Từ đó có thể đo tỷ lệ defect được phát hiện ở từng stage và số defect chỉ được phát hiện ở stage muộn.

Không nên chỉ cộng số check pass. Một check chạy thành công không chứng minh nó phát hiện được defect phù hợp. Cần liên kết defect với bằng chứng cụ thể: finding key, failing test, assertion, alert hoặc telemetry.

## 18. Severity và mức độ tác động

Severity của finding và severity của defect không nhất thiết giống nhau.

Finding severity do rule/profile hoặc triage đánh giá mức rủi ro kỹ thuật. Defect severity thường dựa trên ảnh hưởng tới chức năng, người dùng, dữ liệu hoặc vận hành.

Ví dụ, một code smell có severity Major nhưng không gây defect; một lỗi race condition ít được scanner cảnh báo có thể tạo incident nghiêm trọng.

Nên giữ hai trường riêng:

| Trường | Mục đích |
|---|---|
| Finding severity | Mức nghiêm trọng theo rule/analyzer và policy |
| Defect severity | Mức tác động thực tế hoặc tiềm năng theo quy trình defect |
| Business impact | Ảnh hưởng tới người dùng, giao dịch, dữ liệu, SLA |
| Exploitability/exposure | Khả năng bị khai thác hoặc kích hoạt |
| Confidence | Độ tin cậy của đánh giá và liên kết |

Khi tổng hợp, dùng mapping được thống nhất nhưng không xóa dữ liệu gốc. Nếu severity thay đổi sau triage, lưu lịch sử và lý do.

## 19. Thiết lập cửa sổ quan sát và độ trễ phát hiện

Defect có thể chỉ xuất hiện sau một thời gian hoặc khi có dữ liệu hiếm. So sánh release vừa phát hành với release đã chạy nhiều tháng có thể gây thiên lệch.

Hãy chọn observation window phù hợp, chẳng hạn 30, 60 hoặc 90 ngày tùy cadence và loại sản phẩm. Đây là ví dụ, không phải ngưỡng chung.

Theo dõi:

- Time to detect: từ lúc code được merge/deploy đến lúc defect được phát hiện.
- Time to triage: từ lúc phát hiện tới lúc xác định nguyên nhân.
- Time to fix: từ lúc xác nhận tới lúc có bản sửa.
- Time to contain: thời gian giảm tác động khi chưa thể sửa triệt để.

Với defect chưa đủ thời gian quan sát, đánh dấu cohort là immature/censored thay vì kết luận không có lỗi. Báo rõ release age và tỷ lệ dữ liệu đã trưởng thành.

## 20. Lấy mẫu và tránh thiên lệch dữ liệu

Không phải mọi warning đều được triage, và không phải mọi defect đều được báo cáo. Dữ liệu có thể thiên lệch:

- Chỉ triage warning severity cao.
- Chỉ ghi nhận incident lớn.
- Module có team tốt ghi ticket đầy đủ hơn.
- Finding đã suppress không còn xuất hiện trong export.
- Rule mới được bật nên số warning tăng.
- Project có nhiều traffic có nhiều cơ hội phát hiện defect hơn.

Để giảm thiên lệch:

1. Định nghĩa population và sampling method.
2. Lấy mẫu finding ở nhiều severity/rule/module.
3. Lấy mẫu defect từ cả test, staging và production.
4. Ghi tỷ lệ chưa triage và thiếu dữ liệu.
5. Dùng cùng tiêu chí qua các kỳ.
6. Không loại bỏ record khó phân loại khỏi báo cáo mà không ghi nhận.
7. Rà soát mẫu với nhiều reviewer để đo độ nhất quán.

Nếu chỉ review warning đã bị developer đánh dấu FP, precision sẽ bị lệch. Cần một mẫu có cả warning đã sửa, warning còn mở và warning đã đóng.

## 21. Đối chiếu theo rule family và module

Số liệu toàn dự án có thể che khuất vấn đề. Một rule family có thể có precision cao ở Java nhưng thấp ở code generated hoặc framework khác.

Phân tích theo:

- Rule key và rule family.
- Language/framework.
- Module/service.
- Finding severity.
- New code hay legacy code.
- PR/main/nightly/release stage.
- Scanner/profile version.
- Defect category và severity.
- Business criticality.

Ví dụ, rule null-safety có thể hữu ích trong domain model nhưng tạo nhiều false positive ở adapter đã có validation. Cần xem context và cấu hình rule theo cách có thể giải thích, thay vì tắt rule cho toàn project.

Không chia dữ liệu thành quá nhiều nhóm nhỏ đến mức mẫu không đủ. Báo sample size và tránh xếp hạng rule chỉ dựa trên vài trường hợp.

## 22. Phân tích xu hướng theo thời gian

Một kỳ báo cáo đơn lẻ không đủ để đánh giá cải tiến. Theo dõi xu hướng qua nhiều cohort hoặc release:

- Precision theo rule family.
- Recall trên tập defect đủ điều kiện.
- Escaped defect rate theo release cohort.
- Số defect nghiêm trọng lọt qua.
- Tỷ lệ finding được triage.
- Tỷ lệ finding actionable.
- Thời gian triage và remediation.
- Số missed detection theo lớp kiểm soát.
- Tỷ lệ suppress/accepted risk.
- Tỷ lệ defect tái diễn cùng root cause.

So sánh phải kiểm soát thay đổi về scanner version, profile, scope, traffic, release cadence và cách phân loại defect. Nếu một quý thay profile và đổi taxonomy cùng lúc, không thể quy toàn bộ thay đổi precision cho chất lượng code.

## 23. Ví dụ đối chiếu finding với incident

Giả sử một service order có incident do tổng tiền được tính sai khi áp dụng discount và tax.

Quy trình điều tra:

1. Incident ticket ghi nhận order total sai với một nhóm dữ liệu đầu vào.
2. Root-cause analysis xác định hai nhánh điều kiện xử lý discount có thứ tự không nhất quán.
3. Truy ngược commit đưa logic mới vào.
4. Kiểm tra analysis của PR và tìm finding liên quan tới duplicated condition/complexity.
5. Xác nhận finding tồn tại trước merge nhưng bị triage thành low priority.
6. Kiểm tra PR gate: rule đó không phải điều kiện blocking.
7. Viết test tái hiện input gây sai tổng tiền.
8. Sửa code và bổ sung test boundary.
9. Ghi link finding–defect, commit, incident và fix.
10. Phân loại đây là detection occurred but control failed, thay vì scanner hoàn toàn bỏ sót.

Kết quả cải tiến có thể gồm điều chỉnh severity, thêm test requirement cho luồng tiền, thay gate policy và hướng dẫn triage. Không nhất thiết cần thêm rule mới nếu finding đã tồn tại và quy trình xử lý mới là điểm yếu.

## 24. Ví dụ tính precision và escaped defect rate

Giả sử trong một cohort PR đã được triage:

| Kết quả finding | Số lượng |
|---|---:|
| Finding được xác nhận actionable/true positive | 72 |
| Finding được xác nhận false positive | 18 |
| Finding chưa triage | 10 |

Precision trên tập đã triage:

\[
Precision = \frac{72}{72 + 18} = 80\%
\]

Tỷ lệ triage là:

\[
Triage\ Rate = \frac{72 + 18}{72 + 18 + 10} = 90\%
\]

Không đưa 10 finding chưa triage vào mẫu số precision như thể đã biết nhãn.

Trong cùng cohort release, nhóm xác nhận 25 defect thuộc phạm vi và 5 defect được phát hiện sau production deployment:

\[
Escaped\ Defect\ Rate = \frac{5}{25} \times 100\% = 20\%
\]

Hai con số này đo hai khía cạnh khác nhau. Precision 80% không tự giải thích escaped rate 20%; cần xem 5 defect có nằm trong phạm vi rule/test hay không, warning có xuất hiện và gate có xử lý đúng không.

## 25. Từ kết quả đối chiếu đến hành động cải tiến

Sau khi phân loại, cần chuyển phát hiện thành hành động cụ thể.

| Kết quả phân tích | Hành động có thể chọn |
|---|---|
| FP lặp lại ở cùng framework | Bổ sung model/config, điều chỉnh rule hoặc scope |
| Finding đúng nhưng severity thấp | Hiệu chỉnh severity và policy |
| Finding đúng nhưng bị ignore | Cải thiện triage ownership, SLA và review |
| Defect có thể được test phát hiện | Thêm unit/integration/contract test |
| Defect nằm ngoài static analysis | Bổ sung runtime monitoring, validation hoặc test phù hợp |
| Scanner bỏ qua module | Sửa source scope, build metadata hoặc integration |
| Rule không bao phủ pattern mới | Đánh giá rule mới hoặc custom check |
| Gate không nhận trạng thái analysis | Sửa pipeline status handling và required check |
| Defect tái diễn | Xử lý root cause, architecture hoặc ownership |
| Evidence thiếu | Cải thiện traceability, report retention và defect taxonomy |

Không tự động thêm rule cho mọi defect. Trước tiên xác định lớp kiểm soát phù hợp và liệu việc phát hiện sớm có khả thi, đáng tin, có chi phí hợp lý hay không.

## 26. Hiệu chỉnh rule và severity

Khi precision thấp, đừng lập tức disable rule. Điều tra các nguyên nhân:

- Rule parameter quá rộng.
- Framework contract chưa được cấu hình.
- Generated/test code nằm trong scope không phù hợp.
- Rule message thiếu hướng dẫn.
- Finding trùng lặp.
- Severity không phản ánh risk.
- Developer chưa hiểu cách triage.
- Analyzer version có regression.

Có thể điều chỉnh rule, thêm exclusion hẹp, cải thiện model framework hoặc viết hướng dẫn. Mọi thay đổi phải được review và version hóa.

Khi severity thấp hơn mức cần thiết, hãy dùng defect/incident evidence để điều chỉnh. Tuy nhiên, không nâng severity chỉ vì một incident tình cờ có cùng từ khóa; cần chứng minh cùng cơ chế rủi ro.

## 27. Cải thiện test và quality gate

Nếu defect lọt qua vì thiếu test, cần chuyển root cause thành test case có thể tái sử dụng.

- Unit test cho logic thuần và boundary.
- Integration test cho persistence, queue, external API.
- Contract test cho tương tác giữa service/module.
- Property-based test cho invariant trên nhiều input.
- Concurrency test khi có race condition.
- Regression test cho defect đã sửa.

Quality gate cần chặn đúng trạng thái và phạm vi. Ví dụ, PR gate có thể yêu cầu test bắt buộc và không thêm finding critical; release gate có thể yêu cầu full analysis và security checks. Không dùng một gate chung để thay thế mọi quyết định.

Khi thay đổi gate, theo dõi tác động tới merge time, override rate, defect escape và false block. Gate quá nghiêm có thể tạo bypass; gate quá lỏng có thể không giảm rủi ro.

## 28. Theo dõi accepted risk và suppression

Một finding được chấp nhận không nên biến mất khỏi dữ liệu đối chiếu. Ghi:

- Finding/rule key.
- Lý do chấp nhận.
- Risk owner và approver.
- Phạm vi file/component.
- Thời hạn hoặc ngày review.
- Điều kiện khiến quyết định phải được xem lại.
- Biện pháp giảm thiểu đang áp dụng.

Suppression cần hẹp, có giải thích và có thể rà soát. Không suppress cả rule hoặc module chỉ để đạt gate. Nếu finding đã trở thành false positive do rule/model được cải thiện, cập nhật cấu hình chính thức thay vì duy trì suppression thủ công lâu dài.

## 29. Quản trị chất lượng dữ liệu đối chiếu

Dashboard chỉ đáng tin nếu dữ liệu nguồn có định nghĩa và chất lượng ổn định.

Cần có:

- Taxonomy finding/defect thống nhất.
- Owner cho từng nguồn dữ liệu.
- Quy tắc deduplicate incident và defect.
- Link commit/release/run có thể truy nguyên.
- Version scanner/profile/gate.
- Observation window.
- Trạng thái triage và confidence.
- Quy trình cập nhật khi defect được reclassify.
- Audit trail cho nhãn TP/FP/FN.
- Quyền truy cập phù hợp với incident data.

Nên có một nhóm reviewer hoặc quy trình calibration để hai người đánh giá cùng finding không đưa ra nhãn hoàn toàn khác nhau. Nếu bất đồng, giữ trạng thái disputed/insufficient evidence và yêu cầu review thêm.

## 30. Dashboard cải tiến nên trả lời câu hỏi gì?

Một dashboard hữu ích không chỉ hiển thị số warning. Nó cần giúp nhóm quyết định hành động.

| Câu hỏi | Measure hoặc view phù hợp |
|---|---|
| Cảnh báo có đáng tin? | Precision, actionable rate, FP reasons |
| Có defect nào bị bỏ sót? | FN count/rate trên tập đủ điều kiện |
| Defect lọt qua tới đâu? | Escaped defects theo mốc và severity |
| Phát hiện có kịp thời? | Time to detect/triage/fix |
| Rule nào gây nhiễu? | FP theo rule family và module |
| Khoảng trống ở đâu? | Missed detection theo static/test/CI/runtime |
| Quy trình có thực thi gate? | Bypass/override/pending/failure handling |
| Cải tiến có hiệu quả? | Trend theo cohort với cùng scope và policy |

Luôn hiển thị sample size, tỷ lệ triage, observation window và version policy. Nếu dữ liệu chưa đủ, hiển thị “chưa đủ bằng chứng” thay vì tạo một phần trăm có vẻ chính xác.

## 31. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi mọi warning là defect | Đánh giá sai precision và tạo backlog nhiễu | Triage theo taxonomy và evidence |
| Coi warning chưa gây lỗi là false positive | Loại bỏ cảnh báo có giá trị phòng ngừa | Phân biệt actionable warning và FP |
| Không link defect với commit/finding | Không truy ra nguyên nhân | Lưu finding key, SHA, run và release |
| Gọi mọi defect không có warning là lỗi scanner | Gán sai trách nhiệm cho static analysis | Phân loại theo lớp kiểm soát có thể phát hiện |
| Tính recall trên defect không thuộc scope | Chỉ số không công bằng | Xác định eligible defect population |
| Tính accuracy bằng TN ước lượng | Tạo số liệu giả chính xác | Dùng precision/recall và mẫu có nhãn |
| Bỏ qua finding chưa triage | Precision bị lệch | Báo triage rate và unknown count |
| So sánh các cohort khác tuổi | Defect chưa có thời gian xuất hiện | Dùng observation window và cohort maturity |
| Gộp finding count với defect count | Mẫu số không nhất quán | Chọn đơn vị đo riêng cho từng metric |
| Thay scanner/profile nhưng không ghi version | Không giải thích được biến động | Gắn policy revision vào analysis |
| Tắt rule khi có FP | Có thể tăng missed detection | Điều chỉnh hẹp và đánh giá lại |
| Chỉ đo số defect đóng | Khuyến khích đóng ticket thay vì giảm rủi ro | Đo escaped defect, severity và recurrence |
| Không có owner triage | Finding tồn đọng và nhãn thiếu tin cậy | Gán owner và SLA |
| Dùng incident count tuyệt đối giữa module | Bỏ qua traffic và criticality | Phân tầng theo exposure và business context |

## 32. Checklist đối chiếu cảnh báo với lỗi lọt qua

### Định nghĩa và liên kết

- [ ] Đã định nghĩa mốc escaped defect.
- [ ] Finding, defect và incident có identity riêng.
- [ ] Có link tới repository, commit, PR, analysis và release.
- [ ] Đã phân biệt TP, FP, actionable, accepted, FN và insufficient evidence.
- [ ] Root cause được xác nhận trước khi liên kết.
- [ ] Có confidence và reviewer cho từng kết luận quan trọng.

### Metric và dữ liệu

- [ ] Precision tính trên finding đã triage.
- [ ] Recall chỉ tính trên defect đủ điều kiện phát hiện.
- [ ] TN không bị ước lượng tùy tiện.
- [ ] Escaped defect rate có denominator và mốc rõ.
- [ ] Observation window và cohort maturity được ghi nhận.
- [ ] Finding count không bị trộn với defect count.
- [ ] Sample size, unknown và triage rate được hiển thị.

### Cải tiến

- [ ] FP lặp lại được phân tích theo rule/framework/module.
- [ ] Missed detection được phân loại theo lớp kiểm soát.
- [ ] Severity/gate được điều chỉnh dựa trên bằng chứng.
- [ ] Test regression được thêm cho defect có thể tái hiện.
- [ ] Suppression/accepted risk có owner và ngày review.
- [ ] Có theo dõi sau thay đổi để xác minh hiệu quả.

## 33. Nguyên tắc vận hành lâu dài

Đối chiếu cảnh báo với lỗi thực tế là một vòng học liên tục. Mỗi incident hoặc defect nghiêm trọng cần được xem xét xem quy trình đã có tín hiệu nào trước đó, tín hiệu có đúng không và vì sao nó không ngăn được lỗi. Mỗi nhóm false positive lặp lại cần được dùng để cải thiện rule, cấu hình hoặc cách hiển thị.

Hãy giữ taxonomy và metric ổn định qua các kỳ, đồng thời ghi nhận mọi thay đổi scanner, profile, gate và scope. Tổ chức review định kỳ giữa developer, QA, SRE và security khi phù hợp để thống nhất nguyên nhân và hành động. Ưu tiên giảm defect có tác động lớn, giảm thời gian phát hiện và tăng tỷ lệ cảnh báo có thể hành động.

Không đặt mục tiêu đơn giản là “giảm warning”. Mục tiêu là phát hiện đúng rủi ro, xử lý cảnh báo có giá trị và giảm lỗi lọt qua các mốc kiểm soát.

## 34. Kết luận

Đối chiếu cảnh báo với lỗi thực tế giúp đo xem continuous inspection đang bảo vệ sản phẩm hiệu quả đến đâu. Cần liên kết finding với defect/incident bằng commit, analysis, release và root-cause evidence; phân biệt true positive, false positive, actionable warning, accepted risk và missed detection.

Precision cho biết cảnh báo đã triage có đáng tin đến đâu; recall cho biết bao nhiêu defect đủ điều kiện đã được phát hiện; escaped defect rate cho biết lỗi vượt qua mốc kiểm soát nào. Các chỉ số chỉ có ý nghĩa khi population, denominator, observation window và policy version được xác định rõ.

Dùng kết quả để điều chỉnh rule, severity, test, scope và quality gate. Theo dõi xu hướng theo cohort và xác minh cải tiến bằng defect/incident thực tế. Nhờ đó, nhóm giảm cảnh báo gây nhiễu mà vẫn tăng khả năng phát hiện và ngăn lỗi trước khi chúng ảnh hưởng tới người dùng.
