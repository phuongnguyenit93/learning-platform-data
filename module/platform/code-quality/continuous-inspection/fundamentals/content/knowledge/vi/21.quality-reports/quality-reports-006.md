# Phân biệt chất lượng mã với sức khỏe của hệ thống kiểm tra

Một báo cáo continuous inspection thường hiển thị finding, coverage, duplication, complexity, quality gate và xu hướng theo thời gian. Những kết quả này mô tả chất lượng của mã nguồn trong phạm vi đã phân tích. Tuy nhiên, để tin vào báo cáo, nhóm còn phải biết hệ thống tạo ra báo cáo có đang hoạt động đúng hay không: scanner có chạy đủ không, rule có được bật không, dữ liệu có mới không, report có gắn đúng commit không và pipeline có hoàn tất không.

Đây là hai đối tượng đánh giá khác nhau:

- **Chất lượng mã (code quality):** mức độ mã nguồn đáp ứng yêu cầu về correctness, security, maintainability, testability và các thuộc tính kỹ thuật liên quan.
- **Sức khỏe hệ thống kiểm tra (inspection-system health):** khả năng của analyzer, build pipeline, cấu hình, dữ liệu và quy trình tích hợp trong việc tạo ra kết quả đầy đủ, chính xác, kịp thời và có thể truy nguyên.

Một codebase có thể có chất lượng tốt nhưng hệ thống kiểm tra đang hỏng hoặc bỏ sót nhiều phạm vi. Ngược lại, hệ thống kiểm tra có thể chạy ổn định, đầy đủ và nhanh nhưng mã nguồn vẫn có nhiều lỗi. Vì vậy, dashboard chỉ có ít finding hoặc quality gate màu xanh chưa đủ để kết luận phần mềm tốt nếu chưa xác nhận hệ thống kiểm tra khỏe mạnh.

Bài học này trình bày cách phân biệt hai khái niệm, chọn chỉ số cho từng nhóm, đọc báo cáo hai chiều và xử lý những tình huống dễ gây kết luận sai trong commit, pull request (PR) và CI.

## 1. Hai đối tượng đo lường

Continuous inspection tạo ra dữ liệu về mã nguồn bằng cách chạy các kiểm tra trên một revision cụ thể. Muốn hiểu đúng kết quả, trước hết cần biết mỗi chỉ số đang mô tả sản phẩm hay mô tả quá trình đo.

### 1.1. Chất lượng mã

Chất lượng mã là tập hợp các thuộc tính của phần mềm và mã nguồn. Một số chiều thường được theo dõi:

- **Correctness:** hành vi có đáp ứng yêu cầu và hợp đồng không?
- **Reliability:** mã có xử lý lỗi, trạng thái và tài nguyên đúng không?
- **Security:** có điểm yếu có thể bị khai thác không?
- **Maintainability:** mã có dễ đọc, hiểu, sửa đổi và mở rộng không?
- **Testability:** hành vi có thể được kiểm thử đáng tin cậy không?
- **Performance:** mã có đáp ứng yêu cầu hiệu năng trong bối cảnh sử dụng không?
- **Compatibility:** thay đổi có giữ tương thích với consumer, runtime và dữ liệu không?

Các finding và metric như bug, vulnerability, code smell, coverage, duplication và complexity có thể cung cấp bằng chứng về một số chiều này. Chúng không đại diện đầy đủ cho toàn bộ chất lượng sản phẩm.

### 1.2. Sức khỏe hệ thống kiểm tra

Sức khỏe hệ thống kiểm tra mô tả khả năng tạo ra bằng chứng chất lượng đáng tin cậy. Các thành phần liên quan gồm:

- Build tool và test runner.
- Static analyzer, SAST, SCA và coverage tool.
- Rule set, quality profile và ngưỡng gate.
- Cấu hình phạm vi, exclusion và source set.
- CI runner, dependency repository và môi trường test.
- Cơ chế thu thập, lưu trữ và hiển thị report.
- Liên kết report với repository, branch và commit SHA.
- Quy trình xử lý lỗi, retry, suppression và ngoại lệ.

Một hệ thống kiểm tra khỏe mạnh phải chạy được, kiểm tra đúng phạm vi, dùng cấu hình đã biết, tạo report mới, phát hiện vấn đề có liên quan và báo rõ khi không thể đưa ra kết luận.

### 1.3. So sánh hai nhóm

| Câu hỏi | Chất lượng mã | Sức khỏe hệ thống kiểm tra |
|---|---|---|
| Đối tượng | Mã nguồn và hành vi phần mềm | Analyzer, pipeline, cấu hình và dữ liệu |
| Ví dụ chỉ số | Bug, vulnerability, coverage, duplication, complexity | Scan success, scope coverage, report freshness, duration, error rate |
| Khi xấu | Mã có vấn đề hoặc khó bảo trì | Kết quả kiểm tra không đầy đủ hoặc không đáng tin |
| Bằng chứng | Finding, test, metric, incident, review | Log, analysis metadata, report, task graph, tool version |
| Người sở hữu | Developer và nhóm sở hữu sản phẩm | Platform/DevEx, quality owner và nhóm repository |
| Hành động | Sửa mã, bổ sung test, refactor, giảm rủi ro | Sửa pipeline, cấu hình, analyzer, dữ liệu hoặc tích hợp |

Hai nhóm liên quan nhưng không thay thế nhau. Một lỗi pipeline không tự chứng minh mã có lỗi; một báo cáo không có finding cũng không chứng minh mã tốt nếu scanner chưa chạy.

## 2. Ma trận hai trục: chất lượng mã và độ tin cậy của phép đo

Có thể dùng hai trục để đọc tình trạng của repository:

1. Mức chất lượng mã theo bằng chứng hiện có.
2. Mức tin cậy của hệ thống kiểm tra tạo ra bằng chứng đó.

| Chất lượng mã | Inspection health yếu | Inspection health khỏe |
|---|---|---|
| Cao | Mã có vẻ tốt nhưng chưa đủ bằng chứng đáng tin | Chất lượng tốt và phép đo đáng tin |
| Thấp | Có rủi ro mã và chưa thể tin kết quả kiểm tra | Phép đo đáng tin đã phát hiện nhiều vấn đề mã |

### 2.1. Mã tốt, hệ thống kiểm tra khỏe

Đây là trạng thái mong muốn. Các kiểm tra bắt buộc chạy thành công, phạm vi rõ, report mới và có thể truy nguyên. Finding đã được xử lý hoặc nằm trong mức rủi ro được chấp nhận theo chính sách.

Nhóm vẫn cần theo dõi xu hướng để phát hiện suy giảm. Một lần chạy xanh không bảo đảm chất lượng luôn tốt trong tương lai.

### 2.2. Mã có vẻ tốt, hệ thống kiểm tra yếu

Dashboard có thể báo không có finding, nhưng:
- Scanner không chạy.
- Một module bị loại khỏi phạm vi.
- Report coverage không được tạo.
- Analyzer dùng profile rỗng hoặc thiếu rule.
- CI gắn report cũ vào commit mới.
- Integration test bị skip.
- Một job thất bại nhưng pipeline vẫn tổng hợp thành xanh.

Đây là trạng thái nguy hiểm vì nhóm có cảm giác an toàn giả. Cần phục hồi khả năng đo trước khi kết luận chất lượng mã tốt.

### 2.3. Hệ thống kiểm tra khỏe, mã còn nhiều vấn đề

Scanner chạy đầy đủ và tạo finding đáng tin, nhưng codebase có nhiều bug, vulnerability, test gap hoặc complexity cao. Đây không phải lỗi của hệ thống kiểm tra; nó là bằng chứng cho thấy hệ thống đã giúp nhìn rõ vấn đề.

Hành động chính là ưu tiên remediation theo tác động, đồng thời giữ độ tin cậy của pipeline.

### 2.4. Mã có vấn đề và hệ thống kiểm tra cũng yếu

Đây là trường hợp cần xử lý hai hướng. Nhóm cần sửa các rủi ro đã biết, đồng thời khôi phục analyzer, test, report và quality gate để không tiếp tục bỏ sót vấn đề.

Không nên đợi hoàn thiện toàn bộ pipeline mới xử lý một vulnerability nghiêm trọng đã được xác nhận.

## 3. Không đồng nhất quality gate xanh với chất lượng mã tốt

Quality gate là quyết định dựa trên một tập điều kiện và dữ liệu tại thời điểm phân tích. Gate xanh chỉ có nghĩa những điều kiện đã cấu hình được đánh giá là đạt trên phạm vi được kiểm tra.

Gate xanh không chứng minh:
- Tất cả mã nguồn đã được phân tích.
- Mọi rule cần thiết đều được bật.
- Test bao phủ mọi hành vi quan trọng.
- Analyzer không có false negative.
- Runtime không có lỗi.
- Báo cáo phản ánh commit mới nhất.
- Những vùng bị exclude không có rủi ro.
- Chất lượng kiến trúc và vận hành đều tốt.

Để diễn giải gate, cần kiểm tra cả kết quả và độ đầy đủ của phép đo.

### 3.1. Gate pass với missing evidence

Giả sử PR hiển thị Quality Gate Passed nhưng coverage report không tồn tại. Có thể gate chỉ kiểm tra finding từ static analyzer và không có điều kiện coverage. Khi đó, trạng thái pass không có nghĩa coverage đạt; nó có nghĩa coverage chưa được đánh giá bởi gate đó.

Nếu coverage là required check, thiếu report phải được thể hiện là incomplete hoặc error theo chính sách, không được mặc định bằng 100% hoặc 0% rồi kết luận sai.

### 3.2. Gate fail do hệ thống kiểm tra

Một analyzer có thể timeout, mất kết nối repository hoặc không tải được rule set. Đây là tool/infrastructure failure. Nó không chứng minh mã vi phạm rule, nhưng cũng không tạo bằng chứng để cho rằng mã đạt.

CI nên phân biệt:
- Passed: kiểm tra hoàn tất và điều kiện đạt.
- Failed: kiểm tra hoàn tất và phát hiện điều kiện không đạt.
- Error: công cụ hoặc môi trường không thể hoàn tất.
- Incomplete: thiếu một phần dữ liệu bắt buộc.
- Stale: kết quả thuộc revision cũ.
- Skipped: bước được bỏ qua theo cấu hình hoặc điều kiện.

Chính sách merge cần quy định cách xử lý Error, Incomplete và Skipped. Không nên chuyển các trạng thái này thành Passed.

## 4. Chỉ số chất lượng mã

Các chỉ số code quality mô tả vấn đề hoặc đặc tính của mã nguồn. Mỗi chỉ số cần được hiểu theo định nghĩa, phạm vi và giới hạn của nó.

### 4.1. Correctness và bug findings

Có thể theo dõi:
- Số bug finding theo severity.
- Finding mới trên mã thay đổi.
- Finding đã xác nhận và chưa xử lý.
- Finding tái xuất hiện sau khi đóng.
- Lỗi production liên quan đến module.
- Tỷ lệ regression sau remediation.

Static analysis có thể tìm nhiều bug pattern nhưng không chứng minh không còn lỗi. Test và dữ liệu runtime bổ sung bằng chứng về hành vi.

### 4.2. Security

Có thể theo dõi:
- Vulnerability đã xác nhận theo severity.
- Security hotspot chưa review.
- Dependency vulnerability và tuổi của bản vá.
- Secret exposure.
- Finding mới trên PR.
- Thời gian từ phát hiện đến khắc phục.
- Rủi ro được accepted và ngày review lại.

Không nên gộp vulnerability, hotspot và dependency advisory thành một số tổng duy nhất vì chúng có trạng thái và hành động khác nhau.

### 4.3. Coverage

Coverage cho biết phần mã được thực thi trong test theo cách đo của công cụ. Có thể theo dõi line coverage, branch coverage hoặc condition coverage.

Cần đọc cùng:
- Phạm vi source được tính.
- Test task nào đã chạy.
- Report có mới không.
- Mã generated hoặc test fixture có bị tính nhầm không.
- Assertion có kiểm tra hành vi hay chỉ chạy qua dòng mã.
- Module quan trọng có test cho đường lỗi và biên không.

Coverage là bằng chứng về mức thực thi, không phải bằng chứng đầy đủ về chất lượng test.

### 4.4. Duplication

Duplication phản ánh các đoạn mã trùng theo thuật toán của analyzer. Cần phân biệt:
- Clone cùng ý nghĩa nghiệp vụ.
- Cấu trúc giống nhau nhưng chính sách khác.
- Mã sinh tự động.
- Mẫu boilerplate cần thiết.
- Trùng lặp có thể được xử lý bằng abstraction phù hợp.

Không nên đặt mục tiêu xóa mọi clone. Một abstraction dùng chung sai ranh giới có thể tăng coupling và làm mã khó thay đổi hơn.

### 4.5. Complexity và maintainability

Có thể theo dõi:
- Cyclomatic complexity.
- Cognitive complexity.
- Method/class/module metrics.
- LOC và kích thước thành phần.
- Coupling và dependency cycles.
- Xu hướng complexity trên mã mới.

Các metric cần gắn với đúng cấp đo. Complexity của một method không đại diện trực tiếp cho kiến trúc module. Giá trị cao là tín hiệu để review, không tự động là kết luận mã sai.

### 4.6. Technical debt

Có thể theo dõi:
- Debt item đang mở theo nhóm và mức ưu tiên.
- Principal ước tính và interest quan sát.
- Tuổi nợ và ngày review.
- Finding được liên kết với debt item.
- Tỷ lệ nợ mới và nợ đã xử lý.
- Khoản nợ tái xuất hiện.

Không nên dùng tổng effort ước tính làm chỉ số duy nhất. Nợ cần được ưu tiên theo impact, tần suất thay đổi, rủi ro và chi phí tiếp tục trì hoãn.

## 5. Chỉ số sức khỏe của hệ thống kiểm tra

Sức khỏe hệ thống kiểm tra cần một bộ chỉ số riêng. Những chỉ số này giúp biết kết quả chất lượng mã có đáng tin và đủ mới hay không.

### 5.1. Scan completion rate

Tỷ lệ các lần phân tích bắt buộc hoàn tất thành công trên tổng số lần được yêu cầu.

\[
CompletionRate = \frac{CompletedAnalyses}{RequestedAnalyses} \times 100\%
\]

Cần định nghĩa rõ mẫu số:
- Có tính lần chạy bị hủy do người dùng không?
- Có tính retry như một lần phân tích riêng không?
- Có phân biệt lỗi analyzer và lỗi hạ tầng không?
- Có tính pipeline bị bỏ qua do cấu hình không?

Nếu chỉ tính các lần chạy thành công, tỷ lệ có thể trông tốt giả tạo vì các lần không chạy bị loại khỏi mẫu số.

### 5.2. Scope coverage

Scope coverage cho biết phạm vi dự kiến có thực sự được kiểm tra hay không. Ví dụ repository có 20 module nhưng analyzer chỉ nhận 17 module, thì báo cáo cần nêu ba module còn thiếu.

Có thể theo dõi:
- Số module dự kiến và thực tế được phân tích.
- Số source file đủ điều kiện và được scan.
- Tỷ lệ file bị exclude.
- Tỷ lệ test source set được chạy.
- Các ngôn ngữ hoặc thư mục chưa được hỗ trợ.
- Module mới chưa được đưa vào project configuration.

Không nên chỉ dùng số file để tính scope coverage nếu các module có kích thước rất khác nhau. Cần báo cả phạm vi theo module và lý do loại trừ.

### 5.3. Report freshness

Freshness đo độ mới của report so với revision cần đánh giá.

Một report có thể thành công nhưng đã thuộc commit cũ. Khi developer push thêm commit, kết quả cũ không còn là bằng chứng cho head hiện tại.

Có thể theo dõi:
- Report commit SHA.
- PR head SHA tại thời điểm kết quả.
- Target SHA nếu phân tích merge result.
- Thời gian hoàn tất.
- Tuổi report khi được dùng để quyết định.
- Tỷ lệ PR có report stale.

Report phải được liên kết với đúng commit và analysis ID. Thời gian gần đây không đủ để chứng minh report mới nếu SHA không khớp.

### 5.4. Analysis duration và feedback latency

Hai thời gian cần phân biệt:
- **Analysis duration:** thời gian công cụ thực sự chạy.
- **Feedback latency:** thời gian từ lúc push/commit đến lúc developer nhận được kết quả.

Feedback latency còn gồm thời gian xếp hàng, resolve dependency, build, test, upload report và chờ hệ thống tổng hợp.

Theo dõi percentile như P50 và P95 giúp thấy cả trải nghiệm thông thường và các trường hợp chậm. Giá trị trung bình có thể che các lần chạy rất lâu.

### 5.5. Tool error rate

Theo dõi tỷ lệ lần chạy gặp lỗi do:
- Analyzer crash hoặc timeout.
- Không tải được rule set.
- Dependency repository không truy cập được.
- Runner hết tài nguyên.
- Credential hoặc token hết hạn.
- Report upload thất bại.
- Plugin không tương thích với JDK hoặc build tool.

Cần phân loại lỗi theo nguyên nhân. Một tỷ lệ error chung không đủ để biết nhóm nên sửa analyzer, runner, mạng hay cấu hình.

### 5.6. Rule/profile integrity

Hệ thống kiểm tra cần bảo đảm rule và profile đúng phiên bản, không bị thay đổi ngoài kiểm soát.

Có thể theo dõi:
- Analyzer version.
- Rule set version.
- Quality profile revision.
- Số rule active theo loại.
- Rule mới bật hoặc tắt.
- Exclusion thay đổi.
- Ngưỡng quality gate thay đổi.
- Mapping rule khi đổi công cụ.

Nếu số finding giảm đột ngột sau khi nâng analyzer, cần kiểm tra rule profile và phạm vi trước khi kết luận mã đã tốt lên.

### 5.7. Evidence completeness

Một lần kiểm tra cần tạo đủ artifact để chứng minh các bước đã chạy:
- Build log.
- Test report.
- Coverage report.
- Static analysis report.
- Dependency/security report nếu bắt buộc.
- Quality gate result.
- Commit và analysis metadata.

Có thể theo dõi tỷ lệ pipeline có đủ report bắt buộc. Thiếu artifact cần được thể hiện là thiếu bằng chứng, không phải kết quả tốt.

## 6. Độ tin cậy của phép đo: precision, recall và giới hạn

Hệ thống kiểm tra có thể tạo false positive và false negative.

- **False positive:** báo finding nhưng ngữ cảnh thực tế không có vấn đề được mô tả.
- **False negative:** bỏ sót vấn đề thực sự tồn tại.

Precision và recall là khái niệm hữu ích để đánh giá một detector khi có tập tham chiếu đáng tin cậy:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

Trong đó TP là true positive, FP là false positive và FN là false negative.

Thực tế, nhóm thường không có nhãn đầy đủ cho mọi dòng mã nên không thể tính chính xác precision/recall toàn repository. Có thể dùng mẫu finding được review, bộ test bảo mật, benchmark hoặc defect đã biết để đánh giá có giới hạn.

### 6.1. False positive rate

Nếu analyzer tạo quá nhiều finding không đúng, developer có thể mất niềm tin và bỏ qua cả cảnh báo quan trọng. Cần:
- Review mẫu finding theo rule.
- Ghi lý do false positive.
- Kiểm tra framework, wrapper và annotation.
- Cải thiện model hoặc cấu hình.
- Điều chỉnh rule chỉ khi có bằng chứng.
- Theo dõi xu hướng sau thay đổi.

Không nên suppress hàng loạt mà không giữ lịch sử, vì khi đó không thể biết analyzer đã cải thiện hay chỉ ngừng báo.

### 6.2. False negative và khoảng trống phát hiện

False negative khó đo hơn vì hệ thống không tạo finding. Bằng chứng có thể đến từ:
- Bug production mà analyzer không phát hiện.
- Penetration test tìm thấy vấn đề chưa có trong static analysis.
- Incident review phát hiện thiếu kiểm soát.
- Test case bổ sung làm lộ lỗi.
- Audit phát hiện module hoặc ngôn ngữ không được scan.

Một finding bị bỏ sót có thể do rule không có, scope thiếu, analyzer không hỗ trợ construct, hoặc dữ liệu đầu vào cho scan không đầy đủ.

### 6.3. Không dùng số finding thấp làm bằng chứng duy nhất

Số finding thấp có thể do:
- Mã thực sự tốt hơn.
- Rule bị tắt.
- Analyzer không chạy.
- Scope bị thu hẹp.
- Report không được cập nhật.
- Fingerprint hoặc baseline ghép sai.
- Công cụ mới phát hiện ít loại vấn đề hơn.

Cần đọc số finding cùng scan health, rule coverage, report freshness và lịch sử cấu hình.

## 7. Quan sát hệ thống kiểm tra như một dịch vụ

Nếu nhiều repository dùng chung nền tảng inspection, hệ thống này nên được vận hành như một dịch vụ có mục tiêu độ tin cậy.

### 7.1. Các thành phần cần quan sát

- CI scheduler và queue.
- Runner/agent.
- Build tool và plugin.
- Analyzer service.
- Rule/profile registry.
- Dependency repository.
- Report storage.
- Dashboard/API.
- Webhook hoặc status check integration.
- Secret và credential dùng để phân tích.

Mỗi thành phần có thể tạo lỗi khác nhau. Ví dụ, scanner chạy thành công nhưng upload report thất bại; pipeline vẫn có log scan nhưng PR không nhận được kết quả. Cần quan sát cả bước xử lý và đường truyền dữ liệu.

### 7.2. Log, metric và trace

**Log** giúp giải thích một lần chạy cụ thể: command, tool version, lỗi và report path.

**Metric** cho biết xu hướng: completion rate, duration, error rate, queue time và số report thiếu.

**Trace hoặc correlation ID** giúp nối một PR với CI run, analyzer execution, report upload và status check.

Nên có một correlation ID hoặc bộ metadata chung để tìm từ PR đến từng thành phần mà không cần suy đoán.

### 7.3. Health check và readiness

Health check nên phân biệt:
- Service process còn sống.
- Service sẵn sàng nhận analysis.
- Rule/profile registry truy cập được.
- Report storage hoạt động.
- Credential hợp lệ.
- Các dependency quan trọng sẵn sàng.

Một endpoint trả 200 không nhất thiết chứng minh toàn bộ scan pipeline hoạt động. Readiness nên kiểm tra những phụ thuộc thiết yếu cho công việc thực tế.

## 8. Xây dựng dashboard hai chiều

Một dashboard tốt cần hiển thị chất lượng mã và sức khỏe hệ thống kiểm tra thành các nhóm riêng, nhưng có thể liên kết để điều tra cùng một lần phân tích.

### 8.1. Bảng chất lượng mã

| Nhóm | Chỉ số gợi ý | Cách đọc |
|---|---|---|
| Correctness | Bug mới, bug theo severity, recurrence | Mức rủi ro hành vi |
| Security | Vulnerability, hotspot pending, dependency risk | Rủi ro bảo mật và trạng thái review |
| Testing | Line/branch coverage, test failures, mutation signal | Bằng chứng kiểm thử |
| Maintainability | Duplication, complexity, code smell | Chi phí hiểu và thay đổi |
| Debt | Debt items, tuổi nợ, principal/interest | Nợ kỹ thuật và ưu tiên |
| Trend | New findings, resolved findings, regressions | Chất lượng thay đổi theo thời gian |

### 8.2. Bảng sức khỏe inspection

| Nhóm | Chỉ số gợi ý | Cách đọc |
|---|---|---|
| Execution | Completion rate, tool error rate | Scan có chạy thành công không |
| Scope | Module/file/test scope coverage | Có kiểm tra đủ phạm vi không |
| Freshness | Report age và commit SHA match | Kết quả có thuộc revision hiện tại không |
| Speed | Queue time, analysis duration, feedback latency | Developer nhận kết quả nhanh không |
| Configuration | Analyzer/profile/rule version, exclusions | Phép đo có ổn định và kiểm soát không |
| Evidence | Required report completeness | Có đủ artifact để kết luận không |
| Reliability | Retry rate, flaky jobs, upload failures | Kết quả có nhất quán không |

### 8.3. Một ví dụ dashboard tổng hợp

| Chỉ số minh họa | Giá trị | Diễn giải |
|---|---:|---|
| Chất lượng mã mới | Đạt | Không có blocker đã xác nhận |
| Inspection health | Chưa đủ | Một module chưa được scan |
| Coverage mã mới | 84% | Ví dụ minh họa |
| Scan completion | 95% | Ví dụ minh họa |

*Các giá trị chỉ minh họa cách trình bày hai nhóm chỉ số; không phải kết quả từ một repository thực tế.*

Dashboard trên cho thấy một tình huống quan trọng: chất lượng mã mới có thể đạt theo các kiểm tra đã chạy, nhưng toàn bộ inspection chưa đủ phạm vi để kết luận chắc chắn. Trạng thái tổng thể nên phản ánh cả hai thông tin.

## 9. Báo cáo theo commit, PR, branch và repository

Mỗi cấp báo cáo trả lời một câu hỏi khác nhau.

### 9.1. Commit report

Commit report cho biết:
- SHA nào được kiểm tra.
- Build/test/analyzer nào chạy.
- Finding mới và thay đổi metric.
- Report nào được tạo.
- Kết quả có đầy đủ và mới không.

Không tái sử dụng report của commit cũ cho commit mới chỉ vì diff nhỏ.

### 9.2. PR report

PR report nên tách:
- Finding mới trong thay đổi.
- Finding cũ liên quan.
- Coverage trên mã mới hoặc diff.
- Quality gate.
- Merge result status nếu có.
- Inspection health: job bắt buộc nào đã chạy, job nào lỗi hoặc thiếu.

PR có thể có gate code quality đạt nhưng inspection health incomplete. Giao diện nên biểu diễn riêng thay vì gộp thành một dấu xanh.

### 9.3. Branch report

Branch report giúp theo dõi:
- Chất lượng mã mới tích lũy.
- Nợ kỹ thuật hiện có.
- Xu hướng finding.
- Coverage và complexity theo module.
- Tình trạng analyzer và profile.
- Report stale hoặc job thất bại.

### 9.4. Repository/portfolio report

Ở cấp nhiều repository, cần tránh so sánh số tuyệt đối nếu quy mô và phạm vi khác nhau. Có thể chuẩn hóa theo:
- Tỷ lệ finding trên số dòng hoặc module, nếu metric phù hợp.
- Tỷ lệ scope được scan.
- Tỷ lệ pipeline hoàn tất.
- Mức độ nghiêm trọng và exposure.
- Tuổi finding.
- Xu hướng theo thời gian.

Không nên xếp hạng nhóm theo số finding thấp nhất. Một nhóm có analyzer đầy đủ có thể báo nhiều finding hơn nhóm chưa bật đủ rule.

## 10. Ví dụ: dashboard xanh nhưng scanner đã bỏ sót một module

Một repository có 12 module. CI báo Quality Gate Passed, coverage 88% và không có blocker. Tuy nhiên, module mới BillingAdapter chưa được thêm vào cấu hình analyzer nên không xuất hiện trong report.

### 10.1. Điều gì đã xảy ra?

- Build và unit test của module vẫn chạy.
- Static analyzer chỉ quét 11 module.
- Coverage report không chứa source của BillingAdapter.
- Dashboard tổng hợp kết quả từ những module có mặt.
- Quality gate không kiểm tra scope completeness.

Kết quả mã nguồn có vẻ tốt hơn thực tế vì phạm vi đo thiếu.

### 10.2. Cách phát hiện

So sánh danh sách module trong build graph với danh sách module trong analysis report. Kiểm tra:
- Module mới có được đưa vào project configuration không?
- Source root có được nhận diện không?
- Có exclusion bao phủ nhầm thư mục không?
- Report có ghi warning về file/module bị bỏ qua không?
- Quality gate có điều kiện scope completeness không?

### 10.3. Cách khắc phục

1. Thêm module vào cấu hình analyzer.
2. Xác minh source root và language version.
3. Chạy lại analysis trên cùng commit.
4. Kiểm tra report có module BillingAdapter.
5. Xác minh coverage và finding được tổng hợp đúng.
6. Cập nhật gate để phát hiện module thiếu trong những lần sau.
7. Lưu analysis metadata và cấu hình mới.

Sau khi sửa, số finding có thể tăng. Điều đó không nhất thiết có nghĩa chất lượng mã vừa giảm; hệ thống đã bắt đầu nhìn thấy phần mã trước đó bị bỏ sót.

## 11. Ví dụ: mã không đổi nhưng số finding giảm sau nâng cấp tool

Một nhóm nâng analyzer từ phiên bản cũ lên phiên bản mới. Số code smell giảm 30% dù commit và source tree không đổi.

Không nên kết luận nhóm đã cải thiện chất lượng mã. Cần kiểm tra:
- Rule nào bị đổi hoặc bỏ?
- Quality profile có thay đổi không?
- Default threshold có khác không?
- Exclusion có mở rộng không?
- Cách tính metric có thay đổi không?
- Fingerprint có khiến finding không được ghép?
- Analyzer mới có giảm false positive hoặc bỏ sót finding?

Nếu rule mới chính xác hơn và loại bỏ false positive, báo cáo có thể tốt lên về độ tin cậy mà không có thay đổi mã. Nếu phạm vi scan bị thu hẹp, số finding thấp hơn có thể phản ánh mất khả năng quan sát.

Cần lưu phiên bản tool và profile để giải thích thay đổi theo thời gian.

## 12. Đặt quality gate có xét đến inspection health

Quality gate nên đánh giá mã và xác nhận dữ liệu đủ điều kiện để ra quyết định.

### 12.1. Gate cho chất lượng mã

Ví dụ:
- Không có vulnerability nghiêm trọng mới đã xác nhận.
- Unit/integration test bắt buộc pass.
- Coverage mã mới đạt ngưỡng đã thống nhất.
- Không tăng duplication vượt chính sách.
- Không có finding blocker mới.
- Required review hoàn tất.

### 12.2. Gate cho sức khỏe kiểm tra

Ví dụ:
- Các analyzer bắt buộc đã hoàn tất.
- Phạm vi module/file dự kiến được kiểm tra.
- Report gắn với đúng commit SHA.
- Coverage report và test report tồn tại.
- Rule profile revision hợp lệ.
- Không có job bắt buộc ở trạng thái error hoặc stale.
- Không có task quan trọng bị skip ngoài chính sách.

### 12.3. Quyết định tổng hợp

Có thể dùng ma trận:

| Code quality | Inspection health | Diễn giải | Hành động |
|---|---|---|---|
| Pass | Healthy | Có bằng chứng đầy đủ cho thấy gate đạt | Cho phép tiếp tục theo policy |
| Fail | Healthy | Phép đo đáng tin đã phát hiện vấn đề | Sửa finding hoặc xử lý theo quy trình |
| Pass | Unhealthy | Chưa đủ bằng chứng để kết luận | Khôi phục scan hoặc dùng quy trình ngoại lệ có kiểm soát |
| Fail | Unhealthy | Có vấn đề mã đã biết và phép đo cũng thiếu | Xử lý rủi ro đã xác nhận, đồng thời khôi phục inspection |

Một số kiểm tra bảo mật hoặc an toàn có thể yêu cầu dừng merge khi inspection health không đạt vì không thể chứng minh trạng thái an toàn. Nếu tổ chức có quy trình emergency waiver, waiver phải có người phê duyệt, phạm vi, thời hạn và bằng chứng còn lại.

Không nên gọi trạng thái Pass/Unhealthy là “quality pass”. Cách diễn đạt chính xác hơn là “code conditions evaluated as pass; inspection incomplete”.

## 13. Quản lý phạm vi scan và exclusion

Scope là một trong những nguyên nhân lớn khiến báo cáo gây hiểu nhầm.

### 13.1. Những gì cần xác định

- Source root.
- Test source root.
- Generated code.
- Third-party code.
- Module hoặc subproject.
- Ngôn ngữ và phiên bản ngôn ngữ.
- Branch/PR diff.
- File pattern và exclusion.
- Code được compile nhưng không được analyzer nhận diện.

### 13.2. Exclusion có chủ đích

Có thể loại trừ mã sinh tự động hoặc mã bên thứ ba khi chính sách cho phép. Nhưng mỗi exclusion cần:
- Lý do.
- Phạm vi nhỏ.
- Owner.
- Ngày review nếu có thời hạn.
- Cách kiểm tra thay thế nếu vùng đó vẫn có rủi ro.

Không nên mở rộng exclusion để làm metric đẹp hơn hoặc loại bỏ finding gây khó chịu.

### 13.3. Kiểm tra scope drift

Scope drift xảy ra khi phạm vi phân tích thay đổi ngoài ý muốn theo thời gian. Ví dụ:
- Thư mục mới không được thêm vào.
- Build module đổi tên.
- Source set mới không được scan.
- File pattern không còn khớp.
- Một profile mới loại trừ package rộng hơn.
- Analyzer mất hỗ trợ cho một ngôn ngữ.

Nên so sánh scope thực tế với inventory repository và cảnh báo khi có module hoặc source root mới chưa được đưa vào phép đo.

## 14. Độ mới và tính nhất quán của dữ liệu

Một báo cáo chỉ đáng dùng khi dữ liệu thuộc đúng revision và được tạo theo cấu hình đã biết.

### 14.1. Metadata tối thiểu

Mỗi analysis nên ghi:
- Repository và project key.
- Branch hoặc PR.
- Commit SHA.
- Target SHA/merge SHA nếu có.
- Analysis ID.
- Thời điểm bắt đầu và kết thúc.
- Analyzer version.
- Rule/profile revision.
- Build tool và JDK.
- Scope và exclusions.
- Report artifact locations.
- Kết quả từng bước.

### 14.2. Phát hiện stale report

Một report stale khi không còn đại diện cho revision cần đánh giá. Ví dụ PR đã có commit mới nhưng dashboard vẫn hiển thị coverage của commit trước.

Cần so sánh SHA thay vì chỉ dựa vào timestamp. Một report vừa được upload nhưng gắn sai commit vẫn là dữ liệu không hợp lệ.

### 14.3. Tái lập kết quả

Khi một metric thay đổi bất thường, nhóm cần có khả năng chạy lại trên cùng:
- Commit.
- Tool version.
- Rule profile.
- Dependency resolution.
- JDK.
- Build arguments.
- Scope.

Không phải mọi analyzer đều hoàn toàn deterministic, nhưng lưu metadata giúp giải thích khác biệt và xác định nguồn biến động.

## 15. Phân công ownership

Chất lượng mã và sức khỏe inspection có các owner giao nhau nhưng trách nhiệm không hoàn toàn giống nhau.

| Vai trò | Trách nhiệm về code quality | Trách nhiệm về inspection health |
|---|---|---|
| Developer | Sửa finding, viết test, giữ hợp đồng | Kiểm tra report trên commit mình tạo, báo lỗi pipeline |
| Repository maintainer | Đặt chuẩn mã và review nợ | Giữ scope, build config và required checks đúng |
| Quality/platform owner | Định nghĩa metric và gate | Vận hành analyzer, profile, integration và dashboard |
| Security owner | Đánh giá vulnerability và risk | Bảo đảm security scan và rule coverage phù hợp |
| CI/platform engineer | Hỗ trợ build và test | Runner, cache, queue, artifact và reliability |
| Engineering lead | Ưu tiên cải thiện chất lượng | Theo dõi độ tin cậy feedback và đầu tư vào tooling |

Nếu không có owner rõ, nhóm có thể liên tục sửa finding nhưng không ai xử lý scanner thiếu module; hoặc platform team sửa pipeline mà không có người chịu trách nhiệm remediation mã.

## 16. Những lỗi thường gặp khi đọc báo cáo

| Cách hiểu sai | Vì sao sai | Cách đọc đúng |
|---|---|---|
| Không có finding nghĩa là code tốt | Scanner có thể chưa chạy hoặc scope thiếu | Kiểm tra scan completion và scope |
| Quality gate xanh nghĩa là mọi thứ đã được kiểm tra | Gate chỉ đánh giá điều kiện được cấu hình | Xem condition, report và metadata |
| Coverage cao chứng minh test tốt | Test có thể thiếu assertion có ý nghĩa | Review test và mutation signal nếu phù hợp |
| Finding giảm nghĩa là nợ đã giảm | Rule, scope hoặc tool version có thể đổi | So sánh cùng cấu hình và revision |
| Analyzer lỗi là code fail | Tool failure không chứng minh lỗi mã | Ghi Error/Incomplete và khôi phục scan |
| Analyzer lỗi nhưng pipeline xanh vẫn ổn | Không có bằng chứng cho check bắt buộc | Không chuyển missing evidence thành Passed |
| Chỉ số pipeline chậm là code quality kém | Duration mô tả hệ thống kiểm tra | Theo dõi inspection health riêng |
| Scope coverage 100% nghĩa là mọi rủi ro đều được phát hiện | Rule có thể không hỗ trợ một loại vấn đề | Xem rule coverage và giới hạn detector |
| Ít false positive nghĩa là ít false negative | Không có quan hệ đảm bảo như vậy | Dùng benchmark và defect history |
| Dashboard portfolio có thể xếp hạng theo finding count | Repository khác quy mô và scope | Chuẩn hóa và hiển thị inspection health |

## 17. Checklist đọc báo cáo chất lượng đáng tin cậy

- [ ] Tách chỉ số chất lượng mã khỏi chỉ số sức khỏe hệ thống kiểm tra.
- [ ] Biết repository, branch, PR và commit SHA được phân tích.
- [ ] Xác nhận các analyzer bắt buộc đã hoàn tất.
- [ ] Kiểm tra scope theo module, source root và ngôn ngữ.
- [ ] Xem danh sách exclusion và lý do.
- [ ] Xác nhận test task và integration test đã chạy.
- [ ] Xác nhận coverage report thuộc đúng commit và phạm vi.
- [ ] Xem rule/profile revision và analyzer version.
- [ ] Kiểm tra report freshness và trạng thái stale.
- [ ] Phân biệt Passed, Failed, Error, Incomplete và Skipped.
- [ ] Đọc finding theo severity, priority và bằng chứng.
- [ ] Không dùng số finding thấp làm kết luận duy nhất.
- [ ] Theo dõi false positive, false negative signal và recurrence.
- [ ] Theo dõi completion rate, duration, error rate và feedback latency.
- [ ] Liên kết log, report, analysis ID và commit để điều tra.
- [ ] Có owner cho remediation mã và cho inspection platform.
- [ ] Quality gate có điều kiện về evidence completeness.
- [ ] Có quy trình xử lý khi inspection health không đạt.
- [ ] So sánh xu hướng trên cùng định nghĩa metric và phạm vi.
- [ ] Ghi nhận thay đổi analyzer, profile và exclusion để giải thích biến động.

Chất lượng mã và sức khỏe của hệ thống kiểm tra là hai trục cần được theo dõi song song. Coverage, duplication, complexity và finding mô tả mã nguồn trong phạm vi được phân tích; completion rate, scope coverage, report freshness, error rate và evidence completeness cho biết phép đo có đáng tin hay không. Khi dashboard tách hai nhóm, gắn report với đúng commit, công khai phạm vi và cấu hình, đồng thời không coi missing evidence là Passed, nhóm có thể ra quyết định dựa trên bằng chứng thay vì cảm giác an toàn do một dấu xanh hoặc số finding thấp.

