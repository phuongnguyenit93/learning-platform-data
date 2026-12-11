# Xây dựng quality gate và kế hoạch bảo trì dựa trên chỉ số thực tế

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quality gate và kế hoạch bảo trì test suite cần dựa trên bằng chứng vận hành thực tế. Một pipeline xanh không tự chứng minh bản phát hành an toàn nếu test bắt buộc chưa chạy, test flaky được retry đến khi pass, môi trường thiếu dữ liệu, hoặc defect nghiêm trọng từng lọt qua mà chưa có biện pháp khắc phục. Ngược lại, một pipeline đỏ do runner hết tài nguyên không nhất thiết chứng minh sản phẩm có defect. Nhóm cần kết hợp trạng thái test, chất lượng bằng chứng, mức độ rủi ro, lịch sử defect, độ ổn định và chi phí để đưa ra quyết định nhất quán.

Bài học này hướng dẫn xây dựng một quality gate có thể giải thích được và chuyển các chỉ số vận hành thành kế hoạch bảo trì cụ thể. Quy trình đi từ xác định rủi ro và baseline, chọn metric, đặt điều kiện pass/fail, tích hợp vào CI/CD, xử lý ngoại lệ, phân công owner đến theo dõi hiệu quả sau mỗi release. Mục tiêu là để mỗi quyết định phát hành và mỗi khoản đầu tư bảo trì đều có bằng chứng, người chịu trách nhiệm và thời điểm đánh giá lại.

## 1. Quality gate là gì?

Quality gate là tập điều kiện phải được đáp ứng trước khi một thay đổi được chuyển sang bước tiếp theo, chẳng hạn merge, triển khai staging hoặc phát hành production. Gate biến yêu cầu chất lượng thành quyết định có thể kiểm tra tự động hoặc review có kiểm soát.

Một quality gate tốt trả lời được:

- Artifact/build nào đang được đánh giá?
- Những test và môi trường nào bắt buộc cho quyết định này?
- Bằng chứng nào được xem là hợp lệ?
- Lỗi nào phải chặn, lỗi nào cần điều tra và ngoại lệ nào được phép?
- Ai có quyền phê duyệt ngoại lệ và trong thời hạn nào?
- Nếu gate không đạt, bước tiếp theo và người chịu trách nhiệm là ai?

Gate không chỉ là ngưỡng coverage hoặc tỷ lệ pass. Nó có thể kết hợp điều kiện nhị phân (ví dụ không có defect Critical chưa xử lý), điều kiện định lượng (ví dụ tỷ lệ test flaky không vượt baseline đã phê duyệt), và điều kiện bằng chứng (ví dụ mọi test bắt buộc có execution gắn với đúng artifact).

## 2. Phân biệt quality gate, metric và dashboard

Ba khái niệm có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Metric | Đo một khía cạnh chất lượng hoặc vận hành | Branch coverage, escaped defect rate, p95 duration, retry-pass rate |
| Dashboard | Theo dõi metric, xu hướng, phân bố và bằng chứng | Flaky test theo suite, defect theo severity và release |
| Quality gate | Dùng điều kiện đã thống nhất để quyết định tiếp tục hay dừng | Tất cả test Critical bắt buộc pass trên build phát hành; không có kết quả chưa xác định |

Không phải metric nào cũng nên trở thành gate. Metric có dữ liệu nhiễu hoặc chưa có baseline phù hợp nên dùng để quan sát trước. Khi đã hiểu xu hướng, xác định ngưỡng và quy trình xử lý, nhóm mới cân nhắc dùng metric làm điều kiện chặn. Ngược lại, một số điều kiện bắt buộc như artifact đúng commit, test bảo mật trọng yếu đã chạy hoặc không có secret bị lộ có thể là gate ngay cả khi không biểu diễn bằng tỷ lệ.

## 3. Bắt đầu từ rủi ro và mục tiêu phát hành

Không nên chọn ngưỡng chỉ vì một con số phổ biến trong ngành. Trước tiên, xác định rủi ro mà gate cần kiểm soát và mức tổn thất nếu rủi ro xảy ra.

Ví dụ, một dịch vụ thương mại điện tử có các rủi ro:

| Rủi ro | Hậu quả | Bằng chứng kiểm thử cần có |
|---|---|---|
| Tính sai tổng tiền hoặc thuế | Giao dịch sai, khiếu nại và điều chỉnh dữ liệu | Unit/component test, integration test và đối soát kết quả |
| Webhook bị xử lý trùng | Ghi nhận thanh toán hoặc hoàn tiền hai lần | Idempotency, concurrency và regression test |
| Người dùng vượt quyền | Truy cập hoặc thay đổi dữ liệu trái phép | Authorization negative test và security gate |
| Migration làm mất dữ liệu | Gián đoạn hoặc sai lệch dữ liệu lịch sử | Migration test trên dữ liệu đại diện và rollback/forward-fix plan |
| Test flaky che defect | Kết quả CI thiếu tin cậy | First-pass rate, retry-pass, quarantine và defect replay |
| Runner hoặc sandbox gián đoạn | Không thể kết luận chất lượng build | Environment readiness, infra error và khả năng tái chạy |

Gắn mỗi rủi ro với requirement, test case, automation, môi trường và owner. Nếu một rủi ro quan trọng chưa có test hoặc biện pháp kiểm soát thay thế, ghi nhận thành gap và đưa vào quyết định phát hành thay vì che bằng điểm coverage tổng thể.

## 4. Xác định phạm vi gate theo giai đoạn

Một hệ thống thường cần nhiều gate ở các điểm khác nhau. Gate ở pull request cần phản hồi nhanh; gate trước release cần bằng chứng rộng hơn.

| Giai đoạn | Mục tiêu | Kiểm tra thường dùng |
|---|---|---|
| Pull request | Phát hiện lỗi sớm và bảo vệ nhánh chính | Lint/static checks, unit, component, contract trọng yếu, test lân cận |
| Merge/main | Xác minh tích hợp sau khi thay đổi được hợp nhất | Integration, migration, regression cốt lõi và dependency checks |
| Nightly/scheduled | Phát hiện lỗi ít gặp hoặc tốn thời gian | Full regression, môi trường bổ sung, concurrency, compatibility và test dài |
| Release candidate | Đánh giá artifact dự kiến phát hành | Smoke, end-to-end trọng yếu, security, migration, performance theo rủi ro |
| Sau triển khai | Xác minh hành vi trong môi trường mục tiêu | Health, synthetic checks, smoke, metric và rollback readiness |

Không phải test nào cũng chạy ở mọi giai đoạn. Test chậm hoặc phụ thuộc sandbox có thể chạy theo lịch, nhưng nếu nó bảo vệ rủi ro phát hành quan trọng thì cần có bằng chứng gần thời điểm release và policy rõ về trường hợp không chạy được.

## 5. Xây dựng baseline trước khi đặt ngưỡng

Baseline là dữ liệu tham chiếu của hệ thống trong điều kiện được hiểu rõ. Thu thập baseline trước khi đặt gate giúp tránh chọn ngưỡng tùy ý hoặc khiến nhóm phải xử lý hàng loạt cảnh báo không có giá trị.

Một baseline nên ghi:

- Khoảng thời gian và số lần chạy được dùng.
- Branch, module, suite, môi trường và runner class.
- Commit/build và phiên bản dependency.
- Số test bắt buộc, skipped, blocked, quarantined và not run.
- Kết quả lần đầu, retry và thời lượng p50/p95.
- Branch/requirement coverage với mẫu số rõ ràng.
- Defect theo severity, loại lỗi và giai đoạn phát hiện.
- Runner failure, timeout, resource usage và dependency outage.
- Thay đổi lớn trong suite hoặc hạ tầng có thể làm dữ liệu không so sánh được.

Không trộn các lần chạy khác điều kiện mà không phân nhóm. Ví dụ, p95 duration của suite trên runner lớn không nên làm baseline cho runner nhỏ. Tỷ lệ defect của release đã quan sát 90 ngày không thể so trực tiếp với release mới 5 ngày tuổi.

## 6. Chọn metric có thể dẫn đến hành động

Mỗi metric cần có định nghĩa, nguồn dữ liệu, owner, tần suất cập nhật, cách phân nhóm và hành động khi vượt ngưỡng.

| Nhóm | Metric | Dùng để đánh giá |
|---|---|---|
| Phạm vi kiểm thử | Line/branch coverage, requirement traceability, risk coverage | Code, requirement và rủi ro nào đã được bao phủ |
| Thực thi | Required execution coverage, pass/fail/blocked/not run | Kế hoạch kiểm thử có được thực hiện đầy đủ không |
| Phát hiện lỗi | Defect detection effectiveness, escaped defect rate, replay rate | Test có phát hiện lỗi trước khi phát hành không |
| Độ nhạy của test | Mutation score, mutant survivors, assertion gaps | Test có phân biệt được hành vi đúng và biến thể sai không |
| Độ ổn định | First-pass rate, retry-pass, flaky rate, quarantine age | Kết quả có đáng tin và test có cần bảo trì không |
| Hiệu năng vận hành | p50/p95 duration, queue time, timeout, runner utilization | Pipeline phản hồi nhanh và sử dụng tài nguyên hợp lý không |
| Quản lý lỗi | Defect aging, reopen rate, time to triage/resolve | Lỗi được điều tra và khắc phục đúng hạn không |
| Bằng chứng | Report completeness, artifact availability, traceability | Có thể truy vết kết quả tới build, môi trường và test không |

Không đặt gate trên metric chưa được định nghĩa ổn định. Ví dụ, “coverage” phải nêu rõ line, branch, requirement hay risk coverage; “pass rate” phải xác định mẫu số có tính retry, skip và quarantine hay không.

## 7. Công thức và cách diễn giải metric

### 7.1. Required execution coverage

\[
\text{Execution coverage} =
\frac{\text{Execution slot bắt buộc có kết quả hợp lệ}}{\text{Tổng execution slot bắt buộc theo test plan}} \times 100\%
\]

Execution slot có thể là một test case trên một build và một môi trường bắt buộc. `NOT_RUN`, `SKIPPED`, `BLOCKED` hoặc `INFRA_ERROR` không tự động được xem là hoàn tất. Nếu policy cho phép một môi trường không áp dụng, phải có trạng thái `NOT_APPLICABLE` được phê duyệt và không tính vào mẫu số áp dụng.

### 7.2. First-pass rate và retry-pass rate

\[
\text{First-pass rate} =
\frac{\text{Execution slot pass ở attempt đầu}}{\text{Tổng execution slot có attempt đầu hợp lệ}} \times 100\%
\]

\[
\text{Retry-pass rate} =
\frac{\text{Execution slot fail lần đầu nhưng pass ở retry}}{\text{Tổng execution slot có attempt đầu hợp lệ}} \times 100\%
\]

Giữ attempt đầu tiên để đánh giá độ tin cậy. Nếu chỉ hiển thị trạng thái cuối sau retry, flaky test có thể bị che và gate sẽ đánh giá quá lạc quan.

### 7.3. Escaped defect rate

\[
\text{Escaped defect rate} =
\frac{\text{Defect lọt qua gate và phát hiện ở giai đoạn sau}}{\text{Tổng defect đã xác nhận trong cohort}} \times 100\%
\]

Phải xác định cohort, thời gian quan sát và quy tắc xử lý duplicate. Báo số lượng tuyệt đối cùng tỷ lệ, phân tách theo severity; một defect Critical không được che bởi tỷ lệ tổng thấp.

### 7.4. Defect detection effectiveness theo giai đoạn

\[
\text{DDE}_{phase} =
\frac{D_{phase}}{D_{phase}+D_{later}} \times 100\%
\]

Trong đó `D_phase` là defect được phát hiện ở giai đoạn đánh giá, còn `D_later` là defect cùng cohort chỉ được phát hiện sau đó. Metric này đo khả năng giữ lỗi ở giai đoạn sớm, không chứng minh toàn bộ defect đều có thể được test phát hiện.

### 7.5. Flaky rate

Một cách đo theo execution slot:

\[
\text{Flaky rate} =
\frac{\text{Execution slot có kết quả khác nhau giữa các attempt tương đương}}{\text{Execution slot được chạy lặp để đánh giá}} \times 100\%
\]

Định nghĩa “tương đương” cần giữ cùng commit, dữ liệu, cấu hình và môi trường trong phạm vi kiểm soát. Nếu retry thay đổi seed hoặc môi trường, phải ghi rõ vì kết quả có thể phản ánh khác biệt đầu vào thay vì flaky behavior.

### 7.6. Mutation score

\[
\text{Mutation score} =
\frac{\text{Mutant hợp lệ bị test phát hiện}}{\text{Mutant hợp lệ được đánh giá}} \times 100\%
\]

Mutant invalid, equivalent đã review và inconclusive cần phân loại riêng. Mutation score chỉ phản ánh tập biến thể được tạo và phạm vi đã chạy; không phải xác suất phát hiện defect thật.

### 7.7. Defect aging và thời gian xử lý

Theo dõi tuổi defect từ lúc được xác nhận đến lúc đóng, cùng thời gian từ phát hiện đến triage và từ triage đến bản sửa được xác minh. Phân nhóm theo severity và owner. Một defect mở lâu nhưng có mitigation được phê duyệt khác với defect Critical chưa có người xử lý.

## 8. Phân biệt hard gate, warning và metric theo dõi

Không phải mọi chỉ số vượt ngưỡng đều cần chặn pipeline. Có thể chia điều kiện thành ba lớp:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Hard gate | Không đạt thì dừng bước tiếp theo, trừ ngoại lệ được phê duyệt | Test Critical fail, artifact sai commit, report bắt buộc thiếu, secret bị phát hiện trong artifact public |
| Warning/soft gate | Cần review và có owner, nhưng không nhất thiết dừng mọi pipeline | p95 duration tăng, retry-pass tăng nhẹ, coverage giảm ít ở vùng rủi ro thấp |
| Observability metric | Theo dõi xu hướng để xây baseline hoặc phát hiện bất thường | Test duration trend, runner utilization, defect distribution |

Một hard gate cần có lý do rủi ro rõ và cách phục hồi. Nếu mọi metric đều là hard gate, pipeline sẽ dễ bị tê liệt bởi nhiễu; nếu mọi metric đều chỉ là dashboard, nhóm có thể bỏ qua rủi ro nghiêm trọng.

## 9. Thiết kế điều kiện pass/fail theo rủi ro

Một bộ điều kiện gate có thể bao gồm:

1. Artifact được xác định bằng build ID, commit SHA và digest.
2. Mọi test bắt buộc trong release baseline đã có execution hợp lệ trên artifact đó.
3. Không có test Critical/High bắt buộc fail hoặc blocked ngoài ngoại lệ được phê duyệt.
4. Requirement/risk trọng yếu có mapping và bằng chứng xác minh.
5. Không có defect Critical chưa xử lý; defect High cần quyết định rủi ro rõ.
6. Test quarantine, skip và retry-pass được hiển thị riêng, có owner và hạn.
7. Các metric reliability không vượt ngưỡng đã thiết lập từ baseline và chính sách.
8. Report, log và artifact bắt buộc truy xuất được.
9. Môi trường kiểm thử đạt readiness và không có lỗi hạ tầng làm kết quả chưa thể kết luận.

Không nên dùng một điểm tổng hợp để cho phép bù trừ giữa các rủi ro không thể thay thế. Ví dụ, coverage cao không thể bù cho một test bảo mật trọng yếu fail; mutation score tốt không thể bù cho việc test chạy trên build khác artifact phát hành.

## 10. Thiết lập ngưỡng từ dữ liệu thay vì chọn tùy ý

Quy trình đặt ngưỡng:

1. Thu thập dữ liệu đủ đại diện qua nhiều chu kỳ hoặc release.
2. Phân nhóm theo suite, môi trường, runner, severity và loại test.
3. Xác định phân bố bình thường, biến động và các outlier đã biết.
4. Xác định mức rủi ro mà tổ chức chấp nhận cho từng giai đoạn.
5. Chọn ngưỡng cảnh báo trước, quan sát false alarm và missed signal.
6. Điều chỉnh ngưỡng và chỉ nâng thành hard gate khi dữ liệu đủ tin cậy.
7. Ghi owner, ngày hiệu lực, nguồn baseline và cách review ngưỡng.

Với duration, có thể theo dõi p50/p95 và so sánh với baseline của cùng runner class. Với flaky rate, cần đủ số lần chạy để tỷ lệ có ý nghĩa; một test chỉ chạy hai lần không đủ dữ liệu để kết luận ổn định. Với escaped defect, cần cửa sổ quan sát sau release và phân tầng severity.

Ví dụ minh họa, không phải ngưỡng mặc định:

| Điều kiện | Ngưỡng mẫu | Cách dùng |
|---|---:|---|
| Required test completion | 100% execution slot bắt buộc có kết quả kết luận | Hard gate |
| Critical regression | 0 test Critical fail chưa có quyết định xử lý | Hard gate |
| Retry-pass rate | Cảnh báo nếu cao hơn baseline 30 ngày một mức đã thống nhất | Warning và điều tra flaky |
| p95 duration | Cảnh báo khi tăng đáng kể so với baseline cùng runner | Warning/optimization backlog |
| Requirement mapping | 100% requirement trọng yếu có mapping hợp lệ | Hard gate cho release; theo dõi riêng requirement khác |

Không áp dụng các con số minh họa nếu chưa xác minh chúng phù hợp với dữ liệu, chính sách và năng lực vận hành của hệ thống.

## 11. Xử lý trạng thái test và ngoại lệ

Gate phải phân biệt các trạng thái để tránh báo xanh sai:

| Trạng thái | Ý nghĩa | Hành động gate thường dùng |
|---|---|---|
| `PASSED` | Test hoàn tất và assertion đạt | Có thể đáp ứng slot tương ứng |
| `FAILED` | Test chạy và phát hiện kết quả sai | Fail gate theo severity và phạm vi |
| `BLOCKED` | Không thể chạy do prerequisite thiếu | Chưa có bằng chứng; xử lý blocker hoặc phê duyệt ngoại lệ |
| `NOT_RUN` | Test trong kế hoạch nhưng chưa thực thi | Không tính pass; kiểm tra lý do |
| `SKIPPED` | Test bị bỏ qua theo điều kiện hoặc cấu hình | Hiển thị riêng; cần xác minh có đúng policy không |
| `QUARANTINED` | Test được cách ly có quản lý | Không tính pass; cần owner, reason, mitigation và expiry |
| `RETRY_PASSED` | Fail ở attempt đầu, pass sau retry | Vẫn ghi nhận tín hiệu không ổn định |
| `INFRA_ERROR` | Runner/dependency làm kết quả không kết luận | Sửa hạ tầng và chạy lại trên cùng artifact |
| `NOT_APPLICABLE` | Được xác định không thuộc phạm vi theo policy | Cần lý do và phê duyệt khi ảnh hưởng gate |

Nếu runner lỗi, không nên đánh dấu sản phẩm fail chỉ từ lỗi hạ tầng. Nhưng cũng không nên xem build đã đạt quality gate khi test bắt buộc chưa có kết luận. Trạng thái phù hợp là blocked/inconclusive cho tới khi có lần chạy hợp lệ hoặc quyết định ngoại lệ có thẩm quyền.

## 12. Xử lý flaky test và quarantine trong gate

Flaky test làm giảm độ tin cậy của tín hiệu. Cần theo dõi attempt đầu, retry-pass, số lần fail theo môi trường và tuổi quarantine.

Quy tắc vận hành:

- Không xóa kết quả attempt đầu khi retry pass.
- Giới hạn retry và nêu rõ mục đích retry.
- Không dùng retry vô hạn để tạo pipeline xanh.
- Quarantine phải có test ID, owner, reason, ticket, scope, mitigation, review date, due date và exit criteria.
- Test trọng yếu không được miễn gate chỉ bằng cách thêm tag quarantine; cần phê duyệt ngoại lệ và biện pháp thay thế.
- Job theo dõi quarantine vẫn lưu report và hiển thị trên dashboard.
- Quá hạn phải escalation, block hoặc gia hạn có phê duyệt; không tự động gia hạn.
- Gỡ quarantine sau khi test đạt tiêu chí ổn định trong môi trường mục tiêu.

Nếu flaky test được gây ra bởi dependency bên ngoài, phân biệt lỗi của dependency với lỗi sản phẩm xử lý dependency. Có thể dùng stub cho tầng test phù hợp nhưng vẫn cần integration signal cho contract hoặc hành vi thật.

## 13. Đánh giá bằng chứng và khả năng truy vết

Một gate chỉ đáng tin khi kết quả được gắn với đúng đầu vào. Mỗi test execution cần liên kết:

- Release version, build ID, commit SHA và artifact digest.
- Test case ID/revision và automation revision.
- Test suite/manifest revision.
- Environment ID, image digest, runtime và service versions.
- Run ID, job ID, shard, attempt và timestamp.
- Status, expected/actual, duration và failure classification.
- Report, log, trace, screenshot hoặc artifact reference.
- Defect/ticket và owner khi có vấn đề.

Không sử dụng report pass của build cũ để phê duyệt artifact mới nếu code, dependency hoặc cấu hình đã thay đổi. Không ghi đè lần fail bằng retry. Artifact cần có checksum hoặc URI bất biến và quyền truy cập phù hợp.

## 14. Chuyển metric thành kế hoạch bảo trì

Dashboard chỉ có giá trị khi dẫn đến hành động. Mỗi vấn đề được phát hiện cần chuyển thành backlog có owner, mức ưu tiên, tiêu chí hoàn thành và hạn review.

Một maintenance item nên có:

- Metric hoặc bằng chứng kích hoạt công việc.
- Test/suite/module và rủi ro bị ảnh hưởng.
- Nguyên nhân đã xác minh hoặc giả thuyết cần kiểm tra.
- Hành động dự kiến: sửa test, cải thiện fixture, tối ưu runner, thêm coverage, cập nhật dependency hoặc retire test.
- Primary owner và supporting team.
- Priority/severity và lý do.
- Effort/chi phí dự kiến.
- Due date và review date.
- Exit criteria có thể đo được.
- Metric baseline và cách xác nhận kết quả sau sửa.

Ví dụ: retry-pass tăng từ 0,8% lên 4,5% trong suite Payments. Không tạo task chung chung “giảm flaky”. Tách danh sách test đóng góp phần lớn retry, phân nhóm theo runner và dependency, tìm nguyên nhân, gắn owner cho từng test, rồi xác minh first-pass rate sau sửa trong cùng cấu hình.

## 15. Ưu tiên bảo trì theo rủi ro và chi phí

Không phải test có duration cao nhất luôn cần xử lý trước. Ưu tiên nên kết hợp:

- Severity của rủi ro mà test bảo vệ.
- Defect history và escaped defect trong module.
- Khả năng test phát hiện lỗi (mutation survivors, replay gaps, assertion quality).
- Độ ổn định (flaky rate, retry-pass, quarantine age).
- Chi phí (p95 duration, runner minutes, service usage, triage effort).
- Tần suất chạy và vị trí trong release gate.
- Mức độ phụ thuộc và khả năng thay thế.

Ma trận tham khảo:

| Rủi ro | Độ tin cậy/hiệu quả | Chi phí | Hành động ưu tiên |
|---|---|---|---|
| Cao | Thấp | Bất kỳ | Sửa ngay khả năng phát hiện; bổ sung test và giữ gate phù hợp |
| Cao | Thấp do flaky | Cao hoặc thấp | Ổn định hóa, cô lập dependency và giữ biện pháp bảo vệ thay thế |
| Cao | Cao | Cao | Tối ưu thực thi mà không giảm oracle hoặc phạm vi bảo vệ |
| Thấp | Thấp | Cao | Đánh giá chuyển tầng, hợp nhất hoặc retire có review |
| Thấp | Cao | Cao | Xem xét giảm tần suất hoặc chạy theo lịch nếu release risk cho phép |
| Trung bình | Chưa đủ dữ liệu | Bất kỳ | Thu thập baseline và tránh đặt hard gate sớm |

Nếu dùng điểm ưu tiên tổng hợp, cần công bố trọng số và không để điểm thấp che rủi ro Critical. Một số rủi ro phải giữ thành hard constraint độc lập.

## 16. Kế hoạch bảo trì theo chu kỳ

Chia công việc thành các chu kỳ vận hành để tránh dồn toàn bộ bảo trì vào trước release:

| Chu kỳ | Hoạt động | Kết quả cần có |
|---|---|---|
| Mỗi pull request | Xem test liên quan, retry, thời lượng bất thường và report | Test mới/cập nhật có mapping, owner và bằng chứng |
| Hằng ngày | Review pipeline đỏ, infra error, flaky spike và quarantine sắp hạn | Triage có owner và bước tiếp theo |
| Hằng tuần | Phân tích top flaky, test chậm, defect mới và backlog | Maintenance items được ưu tiên |
| Mỗi sprint | Review catalog, dependency, test trùng và test không còn phù hợp | Kế hoạch cải thiện suite và cập nhật metadata |
| Mỗi release | Đánh giá escaped defect, coverage, gate exception và release evidence | Quyết định phát hành và retrospective |
| Hằng tháng/quý | Xem xu hướng chi phí, mutation/replay, runner capacity và chính sách gate | Điều chỉnh baseline, ngưỡng và ngân sách bảo trì |

Tần suất thực tế phụ thuộc quy mô và tốc độ release. Điều quan trọng là mỗi hoạt động có owner và đầu ra cụ thể, không chỉ có cuộc họp xem dashboard.

## 17. Phân công trách nhiệm

| Vai trò | Trách nhiệm trong quality gate và maintenance |
|---|---|
| Test owner | Duy trì test, phân tích fail, cập nhật fixture/assertion và cung cấp bằng chứng |
| Component/service owner | Sửa defect sản phẩm, xác nhận requirement và đánh giá tác động |
| QA/Test lead | Quản lý chiến lược test, metric definitions, coverage gap và maintenance backlog |
| CI/Platform owner | Duy trì runner, pipeline, environment readiness, artifact và telemetry |
| Security owner | Xác định security gate, kiểm tra secret/artifact và xử lý finding bảo mật |
| Release owner | Xác nhận baseline, xem xét gate exception và quyết định go/no-go theo thẩm quyền |
| Product/Requirement owner | Xác nhận phạm vi yêu cầu, acceptance criteria và rủi ro nghiệp vụ |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Tuy vậy, người đề xuất ngoại lệ không nên tự phê duyệt ngoại lệ có ảnh hưởng lớn nếu chính sách yêu cầu review độc lập.

## 18. Ví dụ thực hành tích hợp: dịch vụ Orders và Payments

Giả sử release `4.2.0-rc.1` bao gồm thay đổi xử lý webhook thanh toán và migration bổ sung trạng thái đối soát. Nhóm đã thu thập baseline 30 ngày:

| Metric | Baseline 30 ngày | Xu hướng gần nhất |
|---|---:|---:|
| Required execution completion | 99,5% | 100% |
| First-pass rate | 97,8% | 95,1% |
| Retry-pass rate | 1,2% | 4,1% |
| Branch coverage Payments | 86% | 87% |
| Requirement mapping trọng yếu | 100% | 100% |
| Targeted mutation score | 74% | 69% |
| p95 duration suite tích hợp | 18 phút | 23 phút |
| Escaped High/Critical defects trong cohort trước | 2 | Chưa đủ cửa sổ mới |

Các tín hiệu cho thấy execution completion đã đạt, branch coverage tăng nhẹ, nhưng first-pass giảm, retry-pass tăng, mutation score giảm và thời lượng p95 tăng. Không nên kết luận suite tốt hơn chỉ vì coverage tăng. Nhóm cần điều tra test nào tạo retry, mutant nào sống sót và job nào làm tăng duration.

### 18.1. Chọn điều kiện gate cho release candidate

Nhóm xác định các điều kiện:

- Build ID và artifact digest phải trùng với build được triển khai thử nghiệm.
- 100% test slot bắt buộc của release baseline phải có kết quả kết luận.
- Test Critical về idempotency, giao dịch và migration phải pass.
- Không có defect Critical chưa xử lý; defect High phải có quyết định rủi ro và owner.
- Test bị quarantine phải có mitigation và phê duyệt; không được tính là pass.
- Retry-pass tăng vượt baseline cần được phân tích trước khi phê duyệt release.
- Mutation survivors ở logic webhook phải được review và có quyết định xử lý.
- p95 duration tăng cần xác định nguyên nhân nhưng không tự động block nếu không ảnh hưởng thời hạn và tính đầy đủ của gate.
- Report, trace và migration evidence phải truy xuất được.

Các điều kiện này cần được ghi trong release test plan và phê duyệt trước khi chạy. Ngưỡng định lượng cụ thể phải dựa trên baseline và policy của tổ chức.

### 18.2. Chuyển metric thành maintenance backlog

| Finding | Công việc | Owner | Exit criteria |
|---|---|---|---|
| Retry-pass tăng ở webhook test | Phân tích concurrency, shared fixture và sandbox timeout | Payments test owner + Platform | First-pass trở lại trong dải baseline qua số lần chạy đủ đại diện |
| Mutant sống sót ở điều kiện trạng thái | Bổ sung test biên và assertion trên persisted state | Payments service owner | Mutant hợp lệ bị phát hiện; bản gốc vẫn pass |
| p95 suite tăng 5 phút | Tách queue/setup/service wait khỏi test execution | CI/Platform owner | Xác định nguyên nhân và khôi phục p95 hoặc chấp nhận có lý do |
| Migration chưa có dữ liệu lịch sử đại diện | Tạo fixture tổng hợp và migration regression | Data/Orders owner | Upgrade test pass và dữ liệu được đối soát |
| Escaped defect trước đó về xử lý trùng | Giữ defect replay trong release gate | QA/Test lead | Replay fail trên revision lỗi và pass trên revision đã sửa |

### 18.3. Quyết định phát hành

Giả sử tất cả test Critical pass trên artifact đúng, migration evidence đầy đủ và không có defect Critical mở. Tuy nhiên, một test phụ trợ đang quarantine với mitigation đã được phê duyệt, còn retry-pass ở suite tích hợp vẫn cao hơn baseline.

Release owner cần xem bằng chứng của từng ngoại lệ: test nào bị cách ly, rủi ro nào được thay thế, thời hạn quarantine, kết quả job theo dõi và nguyên nhân retry. Nếu retry-pass liên quan trực tiếp đến webhook idempotency, đây là rủi ro trọng yếu và cần giải quyết trước khi go. Nếu retry đến từ sandbox không ổn định nhưng contract, idempotency và integration evidence độc lập đều đạt, có thể xem xét quyết định theo chính sách đã phê duyệt. Không dùng điểm coverage hoặc tổng pass rate để tự động bỏ qua các tín hiệu này.

## 19. Ví dụ cấu hình quality gate

Đoạn YAML dưới đây mô tả một policy minh họa. Tên field và cấu trúc cần điều chỉnh theo CI/test management platform của dự án:

```yaml
quality_gate:
  id: release-candidate-gate
  applies_to: release_candidate
  artifact_identity:
    require_build_id: true
    require_commit_sha: true
    require_artifact_digest: true

  required_execution:
    completion: 100
    allowed_final_statuses: [PASSED]
    infra_error_action: BLOCK_UNTIL_RERUN
    skipped_action: REQUIRE_APPROVAL

  risk_controls:
    critical_tests_must_pass: true
    unresolved_critical_defects: 0
    high_defect_requires_risk_decision: true
    critical_requirement_mapping: 100

  reliability:
    preserve_first_attempt: true
    retry_pass_requires_review: true
    quarantine_requires:
      - owner
      - reason
      - ticket
      - mitigation
      - review_date
      - expiry_date
      - exit_criteria

  evidence:
    require_environment_manifest: true
    require_test_report: true
    require_traceable_run_id: true
    require_artifact_access_policy: true

  exceptions:
    require_approver: release_owner
    require_expiry: true
    require_risk_statement: true
```

Đây là policy minh họa chứ không phải cấu hình CI có thể chạy trực tiếp. `completion: 100` chỉ có ý nghĩa nếu mẫu số execution slot đã được xác định từ baseline. Các trường `BLOCK_UNTIL_RERUN` và `REQUIRE_APPROVAL` cần được triển khai bằng logic của nền tảng, đồng thời lưu audit trail.

## 20. Ví dụ pipeline CI/CD theo gate

```yaml
stages:
  - validate_inputs
  - fast_tests
  - integration_tests
  - regression
  - evidence
  - quality_gate

validate_inputs:
  script:
    - verify-build-and-artifact-identity
    - verify-release-test-baseline
    - verify-environment-readiness

fast_tests:
  script:
    - run-unit-component-contract-tests
  artifacts:
    when: always
    paths:
      - reports/fast/

integration_tests:
  script:
    - run-required-integration-tests
  artifacts:
    when: always
    paths:
      - reports/integration/

regression:
  script:
    - run-required-neighboring-regression
  artifacts:
    when: always
    paths:
      - reports/regression/

evidence:
  when: always
  script:
    - collect-redacted-logs-and-traces
    - publish-execution-manifest

quality_gate:
  when: always
  script:
    - evaluate-required-test-results
    - evaluate-defect-and-quarantine-policy
    - verify-evidence-completeness
    - publish-go-no-go-status
```

Các lệnh trong ví dụ là placeholder. Pipeline thực tế cần bảo đảm job tổng hợp vẫn chạy để thu thập bằng chứng ngay cả khi một stage thất bại. Tuy nhiên, việc dùng `when: always` để thu thập report không có nghĩa quality gate được bỏ qua; job cuối vẫn phải trả trạng thái fail/blocked nếu điều kiện bắt buộc không đạt.

## 21. Thiết kế dashboard phục vụ quyết định

Dashboard cần phục vụ ba nhóm câu hỏi:

**Release readiness:**

- Artifact/build nào đang được đánh giá?
- Test bắt buộc đã chạy đủ trên đúng build chưa?
- Defect Critical/High nào còn mở?
- Có test quarantine, skip, retry-pass hoặc infra error nào?
- Bằng chứng có đầy đủ và truy xuất được không?

**Test suite health:**

- First-pass, retry-pass và flaky rate theo suite/test/environment.
- p50/p95 duration, queue time và runner utilization.
- Mutation survivors, defect replay gap và coverage theo risk.
- Test không có owner, test quarantine quá hạn và test lâu không review.

**Maintenance effectiveness:**

- Backlog theo severity, owner, tuổi và effort.
- Thời gian triage/resolve flaky test.
- Chi phí runner và service trước/sau tối ưu.
- Escaped defect theo cohort và severity.
- Metric thay đổi sau mỗi đợt bảo trì.

Mỗi tỷ lệ cần hiển thị tử số, mẫu số, khoảng thời gian và link tới dữ liệu gốc. Dashboard không nên chỉ có một đèn xanh/đỏ hoặc một quality score không thể giải thích.

## 22. Review gate và maintenance backlog định kỳ

Một buổi review hiệu quả cần kết thúc bằng quyết định và công việc được phân công. Trình tự gợi ý:

1. Xem release/build và trạng thái gate gần nhất.
2. Kiểm tra hard gate fail, blocked và ngoại lệ đang hiệu lực.
3. Xem xu hướng first-pass, retry-pass, flaky, duration và runner failure.
4. Đối chiếu escaped defect và defect replay theo module/severity.
5. Review mutant survivors và vùng risk coverage yếu.
6. Kiểm tra quarantine sắp hạn/quá hạn và owner chưa cập nhật.
7. Ưu tiên maintenance items theo rủi ro, giá trị phát hiện và chi phí.
8. Gán owner, due date, exit criteria và metric xác minh.
9. Ghi quyết định gate, risk acceptance và người phê duyệt.

Không để dashboard trở thành danh sách cảnh báo không có hành động. Nếu metric không dẫn đến quyết định hoặc công việc cụ thể trong nhiều chu kỳ, xem lại cách đo, ngưỡng và giá trị của metric.

## 23. Điều chỉnh ngưỡng khi sản phẩm hoặc hạ tầng thay đổi

Baseline không bất biến. Khi thay runtime, runner, test framework, dependency hoặc kiến trúc, metric có thể thay đổi vì điều kiện đo thay đổi chứ không phải chất lượng sản phẩm thay đổi.

Khi điều chỉnh gate:

- Ghi rõ thay đổi nào làm baseline cũ không còn so sánh trực tiếp.
- Thu thập baseline mới trên một khoảng thời gian đủ đại diện.
- Giữ lại dữ liệu cũ để phân tích xu hướng và giải thích quyết định lịch sử.
- Không âm thầm nới ngưỡng chỉ để pipeline xanh.
- Review tác động đến rủi ro, release frequency và escaped defect.
- Công bố ngày hiệu lực, owner và lý do của policy mới.

Nếu ngưỡng thay đổi, báo cáo cần hiển thị version của quality gate policy áp dụng cho từng release. Nhờ đó có thể giải thích vì sao hai release có metric giống nhau nhưng quyết định gate khác nhau.

## 24. Những sai lầm thường gặp

- Đặt ngưỡng coverage hoặc pass rate theo cảm tính, không có baseline.
- Biến mọi metric thành hard gate khiến pipeline quá nhạy với nhiễu.
- Chỉ dùng tổng pass rate và bỏ qua severity, defect type hoặc môi trường.
- Coi retry-pass là pass sạch và xóa attempt đầu.
- Tính test quarantine, skip hoặc not run vào số test pass.
- Dùng metric trung bình để che một test Critical fail.
- Chặn release vì infra error mà không phân biệt trạng thái sản phẩm chưa được kết luận.
- Cho phép infra error trôi qua như pass vì “không phải lỗi sản phẩm”.
- Đánh giá coverage mà không kiểm tra defect replay hoặc assertion quality.
- Tạo backlog từ dashboard nhưng không có owner, due date và exit criteria.
- Gia hạn quarantine tự động hoặc không giới hạn.
- Thay đổi gate policy mà không version hóa và lưu lịch sử.
- Tối ưu thời gian pipeline bằng cách bỏ test bảo vệ rủi ro trọng yếu.
- So sánh cohort có thời gian quan sát hoặc điều kiện môi trường khác nhau.

## 25. Checklist xây dựng quality gate và kế hoạch bảo trì

- [ ] Rủi ro và mục tiêu phát hành đã được xác định theo module/requirement.
- [ ] Phạm vi gate được phân chia theo pull request, main, nightly, release và post-deploy.
- [ ] Metric có định nghĩa, tử số, mẫu số, nguồn dữ liệu và owner.
- [ ] Baseline được thu thập theo cùng suite, môi trường, runner và cohort.
- [ ] Hard gate, warning và observability metric được phân biệt.
- [ ] Ngưỡng được xây dựng từ baseline và chính sách rủi ro, có ngày hiệu lực.
- [ ] Test bắt buộc chạy trên đúng build/artifact và environment manifest.
- [ ] Failed, blocked, not run, skipped, retry-pass, quarantine và infra error được phân loại riêng.
- [ ] Defect được phân tầng severity và có cửa sổ quan sát escaped defect.
- [ ] Coverage được đối chiếu với defect replay, mutation và khả năng phát hiện thực tế.
- [ ] Gate có quy trình ngoại lệ, approver, risk statement và expiry.
- [ ] Evidence, report, log và artifact có thể truy vết và truy xuất được.
- [ ] Maintenance backlog liên kết metric với test/suite, owner, priority và exit criteria.
- [ ] Kế hoạch review hằng ngày/tuần/sprint/release có đầu ra cụ thể.
- [ ] Hiệu quả sau bảo trì được đo lại trên điều kiện và cohort có thể so sánh.
- [ ] Quality gate policy được version hóa và review khi sản phẩm/hạ tầng thay đổi.

Xây dựng quality gate và kế hoạch bảo trì dựa trên chỉ số thực tế là một vòng vận hành liên tục: xác định rủi ro, đo baseline, đặt điều kiện có thể kiểm chứng, thu thập bằng chứng, xử lý ngoại lệ và chuyển tín hiệu thành công việc bảo trì. Gate đáng tin không chỉ báo xanh hoặc đỏ; nó giải thích artifact nào đã được kiểm tra, rủi ro nào đã được xác minh, khoảng trống nào còn tồn tại và ai chịu trách nhiệm xử lý. Khi metric có định nghĩa rõ, ngưỡng có nguồn gốc, ngoại lệ có thời hạn và kết quả được đo lại sau cải tiến, nhóm có thể phát hành với quyết định nhất quán và duy trì test suite có giá trị lâu dài.
