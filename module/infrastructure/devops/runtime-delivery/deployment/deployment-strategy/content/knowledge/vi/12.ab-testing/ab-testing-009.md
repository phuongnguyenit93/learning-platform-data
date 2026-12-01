# Kết thúc thử nghiệm, lưu quyết định và dọn cấu hình thử nghiệm

> **Phạm vi bài học:** Kết thúc một thử nghiệm A/B trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn xác định thời điểm dừng, khóa dữ liệu phân tích, kiểm tra chất lượng mẫu, đưa ra quyết định có thể truy vết, triển khai hoặc loại bỏ biến thể và dọn cấu hình thử nghiệm an toàn. Trọng tâm là bảo toàn bằng chứng và trạng thái vận hành sau khi thử nghiệm kết thúc.

## 1. Vì sao kết thúc thử nghiệm cần một quy trình riêng?

Một thử nghiệm A/B không kết thúc chỉ vì dashboard hiển thị một biến thể có tỷ lệ chuyển đổi cao hơn hoặc vì nhóm đã tắt cờ phân phối. Khi dừng thử nghiệm, nhóm cần biết:

- Thử nghiệm đã thu đủ dữ liệu theo thiết kế hay chưa?
- Phân nhóm và sự kiện exposure có hợp lệ không?
- Có sample ratio mismatch (SRM), dữ liệu trễ hoặc lỗi đo lường không?
- Guardrail có bị vi phạm trong thời gian thử nghiệm không?
- Kết quả có đủ độ tin cậy để ra quyết định hay chỉ là tín hiệu ban đầu?
- Biến thể nào được chọn, trong phạm vi nào và ai phê duyệt?
- Người dùng đang ở biến thể nào sau khi dừng phân nhóm?
- Cấu hình flag, routing, cohort và dashboard nào cần giữ, chuyển đổi hoặc xóa?
- Dữ liệu, mã phân tích và quyết định nào phải lưu để kiểm toán hoặc tái lập?

Kết thúc thiếu kiểm soát có thể dẫn đến các lỗi ngược nhau: dừng quá sớm vì nhìn thấy kết quả thuận lợi, giữ thử nghiệm chạy mãi sau khi đã đủ dữ liệu, xóa cấu hình trước khi lưu bằng chứng, hoặc để một nhóm người dùng tiếp tục nhận biến thể thử nghiệm ngoài dự kiến.

Quy trình kết thúc nên tách thành các giai đoạn:

1. **Stop assignment:** ngừng đưa người dùng mới vào thử nghiệm hoặc ngừng thay đổi phân nhóm.
2. **Close exposure:** xác định thời điểm kết thúc exposure và xử lý người dùng đang ở giữa workflow.
3. **Data finalization:** chờ dữ liệu trễ, đối soát event và khóa tập dữ liệu phân tích.
4. **Decision:** đánh giá primary metric, guardrail, uncertainty và phạm vi áp dụng.
5. **Release decision:** promote, iterate, rollback hoặc stop theo quyết định đã duyệt.
6. **Cleanup:** dọn flag, targeting, route và tài nguyên thử nghiệm theo kế hoạch.
7. **Archive:** lưu dữ liệu, cấu hình, code phân tích, quyết định và bài học.

Không nên gộp tất cả thành một thao tác “tắt experiment”. Ngừng phân nhóm, ngừng tính năng, chuyển traffic và xóa cấu hình có thể diễn ra ở các thời điểm khác nhau.

## 2. Phân biệt các mốc kết thúc

Một thử nghiệm có nhiều mốc thời gian. Ghi rõ từng mốc giúp nhóm biết dữ liệu nào được tính và người dùng nào còn chịu ảnh hưởng.

| Mốc | Ý nghĩa | Bằng chứng cần lưu |
| --- | --- | --- |
| **Assignment closed** | Không còn cấp assignment mới cho experiment | Thời điểm, rule và trạng thái phân phối |
| **Exposure ended** | Kết thúc khoảng thời gian người dùng có thể tiếp xúc với treatment | Exposure event cuối, cohort và version |
| **Observation ended** | Kết thúc cửa sổ đo outcome theo thiết kế | Observation window và quy tắc late event |
| **Data locked** | Tập dữ liệu cuối đã được đối soát và đóng băng cho phân tích | Snapshot/version, query và checksum nếu có |
| **Decision recorded** | Quyết định cuối được phê duyệt và lưu | Kết quả, owner, rationale, ngày quyết định |
| **Rollout completed** | Biến thể được chọn đã được phát hành theo kế hoạch production | Release ID, version và SLI sau rollout |
| **Cleanup completed** | Cấu hình thử nghiệm không còn điều khiển runtime ngoài dự kiến | Danh sách flag/config/route đã xử lý |
| **Archived** | Hồ sơ thử nghiệm được lưu theo chính sách | Experiment record và vị trí lưu trữ |

Ví dụ, assignment đóng lúc 10:00 ngày thứ Hai nhưng người dùng đã nhận treatment trước đó vẫn có thể tạo đơn hàng vào thứ Ba. Nếu outcome được định nghĩa là “mua hàng trong 7 ngày sau exposure”, dữ liệu quan sát phải tiếp tục đến hết cửa sổ đó và cộng thêm thời gian trễ của event pipeline. Không thể khóa dữ liệu ngay lúc ngừng assignment.

Cũng cần phân biệt việc ngừng thử nghiệm với việc tắt tính năng. Một biến thể được chọn có thể cần tiếp tục chạy cho tất cả người dùng; một thử nghiệm thất bại có thể cần tắt treatment ngay; còn một thử nghiệm đã dừng assignment nhưng vẫn cần quan sát outcome thì flag phân tích có thể được giữ ở chế độ chỉ đọc.

## 3. Xác định trước điều kiện dừng

Điều kiện dừng phải được xác định trong experiment plan trước khi xem kết quả. Nếu thay đổi tiêu chí sau khi biết biến thể nào đang dẫn đầu, kết luận có nguy cơ thiên lệch.

### 3.1. Dừng theo thời hạn và cỡ mẫu

Với thiết kế fixed-horizon, nhóm cần xác định:

- Primary metric và cách tính.
- Baseline rate hoặc baseline mean.
- Minimum detectable effect (MDE) có ý nghĩa thực tế.
- Mức ý nghĩa thống kê và statistical power đã chọn.
- Cỡ mẫu mục tiêu cho mỗi nhánh.
- Thời lượng tối thiểu để bao phủ chu kỳ ngày/tuần.
- Observation window và thời gian chờ event trễ.
- Quy tắc loại dữ liệu và xử lý người dùng không có exposure.

Khi đạt cỡ mẫu mục tiêu, vẫn cần kiểm tra chất lượng dữ liệu và guardrail trước khi kết luận. Khi hết thời hạn nhưng chưa đạt cỡ mẫu, kết quả có thể là inconclusive; không nên tự hạ yêu cầu sau khi đã nhìn thấy kết quả.

### 3.2. Dừng theo safety rule

Có những tình huống cần dừng ngay, không chờ đủ mẫu hoặc hết thời hạn:

- Tỷ lệ lỗi thanh toán hoặc giao dịch sai vượt ngưỡng nghiêm trọng.
- Sự cố bảo mật hoặc quyền truy cập sai.
- Tỷ lệ crash, 5xx hoặc latency vi phạm SLO.
- Dữ liệu bị mất, ghi trùng hoặc sai lệch nghiêm trọng.
- Treatment gây tải bất thường lên database hoặc dependency.
- Có SRM hoặc lỗi assignment cho thấy kết quả không đáng tin cậy.
- Hệ thống không còn đo được exposure/outcome đúng cách.

Safety stop cần có owner và hành động cụ thể. Ví dụ: dừng assignment, tắt flag treatment, đưa traffic về stable, giữ dữ liệu và mở incident. Một safety stop không tự động có nghĩa biến thể còn lại là “người thắng”; có thể chỉ có nghĩa thử nghiệm không thể tiếp tục an toàn.

### 3.3. Dừng theo sequential design

Một số thử nghiệm được thiết kế để xem dữ liệu nhiều lần và dừng sớm theo quy tắc sequential testing hoặc alpha spending. Khi đó phải dùng đúng phương pháp và ngưỡng đã định trước.

Không áp dụng quy tắc fixed-horizon rồi liên tục kiểm tra p-value mỗi giờ và dừng ngay khi p nhỏ hơn 0,05. Việc peeking tùy ý làm tăng xác suất false positive. Nếu tổ chức cần quyết định linh hoạt theo dữ liệu liên tục, phải chọn phương pháp sequential phù hợp và ghi rõ trước khi bắt đầu.

### 3.4. Kết quả không có ý nghĩa thống kê không đồng nghĩa hai biến thể giống nhau

Nếu không phát hiện khác biệt, có thể do hiệu ứng thật nhỏ, mẫu chưa đủ, metric nhiễu hoặc khoảng tin cậy còn rộng. Chỉ kết luận tương đương/non-inferior khi thử nghiệm được thiết kế cho mục tiêu đó, có biên tương đương hoặc non-inferiority margin được xác định trước.

## 4. Checklist trước khi đóng assignment

Trước khi ngừng cấp assignment mới, cần xác nhận:

- Experiment ID, owner, hypothesis và thời điểm bắt đầu/kết thúc đúng.
- Primary metric, secondary metric và guardrail không bị thay đổi tùy tiện.
- Cỡ mẫu và observation window đã đạt hoặc có lý do dừng sớm được ghi nhận.
- Phân nhóm ổn định theo đơn vị randomization đã chọn.
- Exposure được ghi nhận đúng thời điểm người dùng thực sự nhìn thấy/nhận hành vi treatment.
- SRM và các lỗi instrumentation đã được kiểm tra.
- Có kế hoạch xử lý người dùng đang ở giữa workflow.
- Có người chịu trách nhiệm quyết định và người thực hiện cleanup.
- Có kế hoạch giữ cấu hình, log, query và snapshot phục vụ phân tích.

### Bảng Go / No-Go để đóng assignment

| Gate | Điều kiện PASS | Nếu chưa đạt |
| --- | --- | --- |
| Thiết kế | Hypothesis, metric và stopping rule được ghi rõ | HOLD hoặc kết thúc với kết quả inconclusive |
| Sample | Đạt cỡ mẫu/thời hạn đã định hoặc có safety stop | Không tự suy ra winner |
| Assignment | SRM và tỷ lệ phân nhóm được kiểm tra | Điều tra instrumentation |
| Exposure | Exposure event và cohort hợp lệ | Sửa pipeline hoặc đánh dấu giới hạn |
| Guardrail | Không có vi phạm nghiêm trọng chưa xử lý | Dừng treatment/incident |
| Data pipeline | Event trễ, duplicate và missing được đánh giá | Chưa khóa dataset |
| Ownership | Owner quyết định và người thực hiện được xác định | Escalate trước khi đóng |

## 5. Ngừng phân nhóm mà không làm sai lệch outcome

### 5.1. Ngừng cấp assignment mới

Khi đóng assignment, hệ thống cần ngừng đưa người dùng mới vào experiment. Có thể:

- Đặt experiment state thành completed/closed trong nền tảng experiment.
- Tắt rule targeting hoặc allocation cho cohort mới.
- Giữ nguyên assignment đã cấp trong thời gian observation nếu thiết kế yêu cầu.
- Ghi lại assignment version và timestamp đóng.

Không xóa assignment history. Đây là dữ liệu cần để phân tích theo intention-to-treat (ITT), kiểm tra SRM và tái lập quyết định.

### 5.2. Xử lý người dùng đã được phân nhóm

Nếu một người dùng đã được gán vào treatment, cần xác định chính sách sau khi assignment đóng:

- **Sticky assignment:** người dùng tiếp tục thấy cùng biến thể đến hết workflow.
- **Stop exposure:** treatment bị tắt ngay; các outcome đã xảy ra vẫn được ghi nhận.
- **Complete in-flight flow:** cho phép người dùng hoàn tất checkout/form/transaction đang thực hiện rồi mới chuyển hành vi.
- **Global kill switch:** tắt ngay khi có rủi ro an toàn, kể cả người dùng đang ở giữa workflow.

Không thay đổi tùy tiện assignment của một người từ treatment sang control giữa thử nghiệm. Việc này có thể gây contamination và làm phân tích khó diễn giải. Nếu buộc phải tắt treatment vì safety, ghi rõ thời điểm, cohort bị ảnh hưởng và phân tích theo exposure thực tế cùng ITT theo thiết kế.

### 5.3. Giữ nguyên đơn vị phân nhóm

Nếu randomization unit là user, không chuyển sang session khi kết thúc. Nếu unit là tenant, không bật một tenant vào treatment rồi tắt giữa các phiên mà không ghi nhận. Assignment history cần giữ:

- Experiment ID.
- Randomization unit và stable subject ID.
- Variant/arm.
- Assignment timestamp.
- Allocation/config version.
- Exposure timestamp và event.
- Cohort/strata nếu có.
- Các thay đổi hoặc override khẩn cấp.

## 6. Chờ dữ liệu trễ và khóa dataset

### 6.1. Late-arriving events

Event có thể đến muộn do mobile offline, queue backlog, retry, batch import hoặc xử lý downstream. Nếu khóa dataset ngay khi assignment đóng, các outcome hợp lệ có thể bị thiếu.

Cần xác định:

- Event-time và ingestion-time.
- Maximum expected lateness.
- Watermark hoặc điều kiện pipeline hoàn tất.
- Quy tắc deduplicate.
- Cách xử lý event đến sau khi dataset đã khóa.
- Có cho phép mở lại phân tích nếu phát hiện lỗi dữ liệu nghiêm trọng không.

Ví dụ, outcome mua hàng được tính trong 7 ngày sau exposure và event pipeline có thể trễ thêm 24 giờ. Nếu exposure cuối cùng xảy ra vào ngày 30, dataset chỉ nên được khóa sau khi observation window và late-arrival allowance đã kết thúc theo chính sách.

### 6.2. Đối soát chất lượng dữ liệu

Trước khi khóa dataset, kiểm tra:

- Số assignment theo variant so với allocation dự kiến.
- Sample Ratio Mismatch (SRM).
- Số exposure event và tỷ lệ assignment-to-exposure.
- Missing/duplicate event theo user, session hoặc transaction.
- Tỷ lệ event không ghép được với assignment.
- Event timestamp bất thường hoặc nằm ngoài observation window.
- Dữ liệu bị loại và lý do loại.
- Số lượng người dùng/tenant duy nhất và phân bố cohort.
- Mức độ hoàn tất của ETL/stream processing.
- Metric denominator và attribution window.

SRM là tín hiệu cảnh báo mạnh về lỗi randomization, logging, eligibility hoặc pipeline. Không nên tiếp tục diễn giải hiệu ứng nhân quả như bình thường khi SRM chưa được giải thích.

### 6.3. Đóng băng định nghĩa metric

Lưu phiên bản SQL/query, event schema, metric definition, denominator, attribution window, exclusion rule và timezone. Nếu định nghĩa metric thay đổi sau khi xem kết quả, phải ghi rõ lý do, phiên bản cũ/mới và có cần tính lại toàn bộ hay không.

### 6.4. Tạo snapshot phân tích

Dataset cuối nên có định danh bất biến hoặc version rõ ràng. Có thể lưu:

- Snapshot ID hoặc partition range.
- Thời điểm tạo và watermark.
- Row count theo variant.
- Schema version.
- Query/code commit.
- Checksums hoặc metadata kiểm tra toàn vẹn nếu hệ thống hỗ trợ.
- Các bảng nguồn và thời điểm cập nhật cuối.

Không nhất thiết sao chép toàn bộ dữ liệu cá nhân vào hồ sơ experiment. Ưu tiên lưu aggregate, metadata, query và reference đến kho dữ liệu có kiểm soát quyền truy cập.

## 7. Phân tích cuối cùng trước khi quyết định

### 7.1. Phân tích theo kế hoạch ban đầu

Báo cáo cuối cần trả lời:

1. Hypothesis ban đầu là gì?
2. Primary metric có cải thiện theo hướng dự kiến không?
3. Effect size và confidence interval là bao nhiêu?
4. Guardrail có bị suy giảm không?
5. Kết quả có khác nhau giữa các segment đã định trước không?
6. Có SRM, missing exposure, data quality issue hoặc contamination không?
7. Kết quả có đủ ý nghĩa thực tế để triển khai không?

Không chỉ báo p-value. Cần báo effect size, confidence interval, sample size và metric baseline để người ra quyết định hiểu mức độ tác động.

### 7.2. Intention-to-treat và exposure analysis

Phân tích ITT giữ người dùng theo assignment ban đầu, kể cả khi họ không thực sự nhìn thấy treatment, tùy định nghĩa thiết kế. Phân tích theo exposure thực tế có thể trả lời câu hỏi khác nhưng dễ bị selection bias nếu người tiếp xúc khác có hệ thống với người không tiếp xúc.

Báo cáo cần nêu rõ phân tích nào là primary, phân tích nào là diagnostic. Không chọn phương pháp có kết quả đẹp hơn sau khi đã xem dữ liệu.

### 7.3. Segment analysis

Segment có thể hữu ích để phát hiện tác động khác nhau theo nền tảng, khu vực, loại khách hàng hoặc thiết bị. Tuy nhiên:

- Chỉ ưu tiên segment đã định trước trong hypothesis/analysis plan.
- Báo sample size và uncertainty cho từng segment.
- Điều chỉnh multiple comparisons hoặc ghi rõ exploratory.
- Không triển khai riêng cho một segment chỉ vì một phân tích hậu nghiệm tình cờ có p-value nhỏ.
- Kiểm tra treatment có ảnh hưởng gián tiếp đến nhóm control hay không.

### 7.4. Kết luận không chỉ là “A thắng” hoặc “B thắng”

Một kết luận có thể thuộc các nhóm:

| Kết quả | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| **Positive** | Có cải thiện đáng tin cậy và đạt mức ý nghĩa thực tế, guardrail ổn | Cân nhắc promote theo rollout plan |
| **Negative** | Treatment gây suy giảm hoặc vi phạm guardrail | Stop treatment, xem xét rollback/repair |
| **No clear effect** | Không đủ bằng chứng cho khác biệt có ý nghĩa | Giữ control hoặc thiết kế thử nghiệm mới |
| **Inconclusive** | Thiếu mẫu, dữ liệu lỗi hoặc thời gian chưa đủ | Không tuyên bố winner; điều tra hoặc chạy lại |
| **Heterogeneous** | Hiệu ứng khác nhau theo segment đã định trước | Đánh giá rollout theo segment nếu có cơ sở |
| **Safety stop** | Dừng vì rủi ro, không phải kết luận thống kê | Xử lý incident và ghi giới hạn phân tích |

Một thử nghiệm không tìm được winner vẫn có giá trị nếu nó giúp loại bỏ giả thuyết sai, phát hiện lỗi đo lường hoặc xác định giới hạn an toàn.

## 8. Ghi quyết định để người khác có thể kiểm tra

Quyết định cần được lưu thành một record chính thức, không chỉ nằm trong chat, dashboard hoặc lời nói trong cuộc họp.

### 8.1. Nội dung decision record

Một decision record nên có:

| Trường | Nội dung |
| --- | --- |
| Experiment ID | Mã định danh duy nhất |
| Owner / approver | Người sở hữu và người phê duyệt |
| Hypothesis | Giả thuyết đã đăng ký |
| Dates | Start, assignment close, exposure end, data lock, decision |
| Randomization | Unit, allocation, stratification và eligibility |
| Variants | Control/treatment và cấu hình chính |
| Metrics | Primary, secondary, guardrail, denominator và window |
| Sample | Assignment, exposure, analyzed units theo arm |
| Quality checks | SRM, missing/duplicate, late data, contamination |
| Results | Effect size, interval, p-value nếu phù hợp, practical impact |
| Safety | Guardrail, incident và stop rule |
| Decision | Promote, iterate, stop, inconclusive hoặc rollback |
| Rationale | Lý do, trade-off và giới hạn |
| Rollout plan | Cohort, tỷ lệ, thời gian và rollback trigger |
| Cleanup | Flag/config/route cần xử lý và deadline |
| Artifacts | Snapshot, query, code commit, dashboard và report |

### 8.2. Ví dụ decision record

~~~yaml
experiment:
  id: checkout-new-pricing-2026-11
  owner: checkout-team
  status: completed
  assignmentClosedAt: "2026-11-30T10:00:00Z"
  dataLockedAt: "2026-12-08T12:00:00Z"
  randomizationUnit: user
  variants:
    control:
      allocation: 50
      artifact: checkout-v1
    treatment:
      allocation: 50
      artifact: checkout-v2
      flag: checkout.newPricing
  primaryMetric:
    name: completed_checkout_rate
    direction: increase
    observationWindow: 7d
  guardrails:
    - payment_error_rate
    - p95_latency
  quality:
    srm: passed
    lateEventsChecked: true
    exposureCoverage: 0.98
  result:
    outcome: positive
    decision: promote_gradually
    rationale: "Primary metric improved; guardrails remained within limits."
  cleanup:
    flag: remove_after_rollout
    owner: checkout-team
    dueDate: "2026-12-15"
~~~

Đây là ví dụ cấu trúc tự định nghĩa, không phải schema chuẩn của một experiment platform. Trong thực tế cần bổ sung dataset snapshot, analysis commit, effect size, confidence interval, sample count và approval record. Không ghi dữ liệu cá nhân hoặc secret vào YAML.

### 8.3. Lưu cả quyết định không promote

Nếu kết quả inconclusive hoặc negative, vẫn phải lưu:

- Vì sao không promote.
- Có vấn đề instrumentation hoặc sample không?
- Có cần chạy lại với hypothesis/MDE khác không?
- Có cần sửa sản phẩm hoặc dependency trước khi thử lại không?
- Những điều kiện nào không nên lặp lại?
- Cấu hình và flag đã được dọn ra sao?

Việc chỉ lưu các thử nghiệm thành công tạo thiên lệch khi tổ chức đánh giá hiệu quả chương trình experimentation.

## 9. Thực hiện quyết định: promote, iterate, stop hoặc rollback

### 9.1. Promote

Nếu treatment đạt tiêu chí, không nhất thiết bật 100% ngay lập tức. Có thể triển khai theo các nấc:

~~~text
Experiment complete
       |
       v
Promote approved
       |
       v
10% production rollout
       |
       v
Guardrail + smoke test
       |
       v
50% rollout
       |
       v
Guardrail + business verification
       |
       v
100% rollout
       |
       v
Post-release soak
       |
       v
Cleanup experiment configuration
~~~

A/B test cho biết kết quả trong điều kiện thử nghiệm; rollout production vẫn cần health check, SLO, capacity, data compatibility và rollback plan. Không dùng kết quả thống kê thay thế kiểm tra vận hành.

### 9.2. Iterate

Nếu kết quả chưa rõ hoặc chỉ một phần giả thuyết được xác nhận, nhóm có thể thiết kế thử nghiệm mới. Cần tạo experiment ID mới hoặc version mới, ghi lại thay đổi hypothesis/metric/variant và tránh kéo dài thử nghiệm cũ bằng cách thay đổi mục tiêu sau khi xem kết quả.

### 9.3. Stop

Nếu treatment không có lợi ích thực tế hoặc làm xấu guardrail, giữ control hoặc quay về hành vi ổn định. Dừng assignment và tắt treatment theo runbook; kiểm tra dữ liệu đã phát sinh trước khi dọn flag.

### 9.4. Rollback

Nếu treatment gây lỗi kỹ thuật hoặc nghiệp vụ, dừng ngay theo safety policy. Tùy nguyên nhân có thể:

- Tắt feature flag.
- Chuyển traffic về stable.
- Rollback artifact.
- Dừng worker/consumer.
- Chạy data repair hoặc compensation.

Không coi việc experiment status chuyển thành completed là bằng chứng phiên bản production đã được rollback hoặc rollout xong.

## 10. Dọn cấu hình thử nghiệm mà không phá vận hành

Cleanup là một giai đoạn có kiểm soát. Mục tiêu là loại bỏ rule thử nghiệm đã hết hạn nhưng giữ lại những gì cần cho vận hành, phân tích, audit và phục hồi.

### 10.1. Phân loại tài nguyên trước khi dọn

| Thành phần | Hành động khi kết thúc | Điều cần giữ |
| --- | --- | --- |
| Assignment rule | Đóng hoặc archive, ngừng cấp assignment mới | Assignment history và allocation version |
| Experiment flag | Chuyển thành cấu hình sản phẩm cuối hoặc xóa sau rollout | Audit log, owner và decision record |
| Targeting/cohort | Xóa rule tạm sau khi không còn phụ thuộc | Định nghĩa cohort và sample metadata |
| Traffic routing | Đưa về route production chuẩn | Route history và release record |
| Experiment SDK key | Thu hồi nếu chỉ dùng cho thử nghiệm và không còn consumer | Secret rotation/audit record |
| Dashboard tạm | Archive hoặc chuyển thành dashboard vận hành | Snapshot, query và link báo cáo |
| Analysis job | Dừng lịch chạy và xóa compute tạm | Code, query và output cuối |
| Event instrumentation | Giữ event dùng chung; gỡ event chỉ phục vụ thử nghiệm khi an toàn | Schema/version và data lineage |
| Test data | Xóa theo retention/privacy policy | Aggregate hoặc artifact cần thiết |
| Temporary namespace | Xóa sau khi kiểm tra dependency | Manifest và kết quả lab nếu cần |

Không xóa event hoặc bảng assignment ngay khi dừng thử nghiệm. Các dữ liệu đó có thể cần cho audit, phân tích lại, điều tra incident hoặc kiểm tra kết luận sau này.

### 10.2. Chuyển treatment thành cấu hình mặc định

Nếu treatment được chọn, có hai cách thường gặp:

- **Remove flag:** cập nhật code để hành vi treatment trở thành mặc định, sau đó xóa nhánh control và flag sau khi rollout ổn định.
- **Keep operational flag:** giữ lại flag nếu nó là kill switch có giá trị vận hành lâu dài, đổi tên/owner nếu cần và đưa vào quy trình review định kỳ.

Không giữ mọi release flag mãi mãi. Flag tạm thời làm tăng số nhánh code, tổ hợp test và nguy cơ hành vi không nhất quán. Nhưng cũng không xóa một kill switch đang có giá trị vận hành chỉ vì experiment đã kết thúc.

### 10.3. Cleanup theo thứ tự

Một thứ tự an toàn:

1. Lưu decision record, dataset snapshot, query và dashboard.
2. Đóng assignment và targeting.
3. Xác nhận người dùng đang ở trạng thái cuối theo chính sách.
4. Promote/rollback treatment theo release plan.
5. Giữ hoặc chuyển flag thành kill switch/production config nếu cần.
6. Gỡ allocation rule, cohort tạm và traffic routing thử nghiệm.
7. Dừng job/worker/analysis tạm.
8. Gỡ code nhánh thử nghiệm khi không còn dependency và đã qua thời hạn rollback.
9. Thu hồi secret/credential riêng cho thử nghiệm.
10. Xóa tài nguyên tạm sau khi owner xác nhận.
11. Kiểm tra không còn reference, dashboard alert hoặc automation trỏ tới cấu hình đã xóa.

Không dọn flag trước khi rollout kết quả hoàn tất nếu ứng dụng production vẫn phụ thuộc vào flag đó. Không xóa cấu hình routing trước khi xác nhận traffic đã về trạng thái chuẩn.

### 10.4. Kiểm tra tham chiếu còn sót

Tìm kiếm trong code/config để phát hiện:

- Flag key còn được gọi nhưng đã xóa ở control plane.
- Experiment ID còn được gửi trong event.
- Cohort rule còn áp dụng cho người dùng mới.
- Dashboard/alert vẫn truy vấn metric thử nghiệm.
- CronJob hoặc pipeline vẫn chạy analysis cũ.
- Service account hoặc secret chỉ dùng cho experiment.
- Route hoặc header thử nghiệm còn được gateway xử lý.

Sau khi loại bỏ, chạy kiểm thử và quan sát log để phát hiện lỗi “flag not found”, default sai hoặc nhánh code không còn được kiểm soát.

Cleanup cần có owner, deadline và bằng chứng hoàn tất. Nếu bước dọn bị retry do pipeline timeout, thao tác lặp lại không được xóa nhầm cấu hình production hoặc làm mất hồ sơ đã archive. Thiết kế cleanup theo hướng idempotent: kiểm tra trạng thái hiện tại trước khi thay đổi, giới hạn đúng Experiment ID và ghi audit cho từng thao tác. Data repair/compensation cũng cần idempotency key hoặc transaction reference để chạy lại không tạo điều chỉnh trùng.

## 11. Giữ hồ sơ và khả năng tái lập

Một quyết định tốt phải có thể giải thích lại sau nhiều tháng. Người đọc cần biết dữ liệu, code và phương pháp nào tạo ra kết luận.

### 11.1. Những gì cần lưu

- Experiment charter/hypothesis và analysis plan đã đăng ký.
- Experiment ID, owner, approver và timeline.
- Randomization unit, allocation, eligibility và assignment history reference.
- Exposure definition và instrumentation version.
- Metric definitions, SQL/query, denominator và attribution window.
- Dataset snapshot hoặc table partitions cùng watermark.
- Code commit/container version của pipeline phân tích.
- SRM, data quality và guardrail report.
- Kết quả theo variant, effect size, confidence interval và sample count.
- Quyết định, lý do, giới hạn và approval.
- Rollout/rollback record.
- Cleanup checklist và bằng chứng hoàn tất.

### 11.2. Quyền truy cập và retention

Hồ sơ thử nghiệm có thể chứa dữ liệu người dùng hoặc thông tin nhạy cảm. Áp dụng:

- Least privilege cho raw assignment/exposure data.
- Mask hoặc aggregate dữ liệu trong report.
- Retention theo chính sách dữ liệu.
- Audit log cho truy cập và thay đổi.
- Không lưu token, secret hoặc raw payment data trong decision record.
- Giữ link tới hệ thống dữ liệu có kiểm soát thay vì sao chép tùy tiện.

### 11.3. Tái phân tích mà không viết lại lịch sử

Nếu phát hiện lỗi SQL hoặc event schema sau khi decision đã ghi, không ghi đè kết quả cũ mà không để lại dấu vết. Tạo phiên bản phân tích mới, ghi lý do, thay đổi, kết quả mới và người phê duyệt. Giữ liên kết giữa decision ban đầu và decision được cập nhật.

## 12. Ví dụ vận hành trên Kubernetes và feature flags

### 12.1. ConfigMap cho lab

Ví dụ cấu hình một flag thử nghiệm:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-experiment
  namespace: demo-ab
data:
  flags.yaml: |
    experiments:
      checkout-new-pricing:
        state: completed
        assignmentEnabled: false
        treatmentEnabled: false
        selectedVariant: control
~~~

Đây là schema ứng dụng tự định nghĩa cho lab. Kubernetes ConfigMap không tự hiểu các trường experiment; ứng dụng hoặc controller phải đọc và áp dụng chúng.

### 12.2. Đóng assignment và tắt treatment

Có thể cập nhật cấu hình lab:

~~~bash
kubectl -n demo-ab patch configmap checkout-experiment --type merge -p '{"data":{"flags.yaml":"experiments:\n  checkout-new-pricing:\n    state: completed\n    assignmentEnabled: false\n    treatmentEnabled: false\n    selectedVariant: control\n"}}'
~~~

Sau khi cập nhật, xác minh ứng dụng đã reload file hoặc rollout Pod nếu cấu hình được đọc qua biến môi trường. Không giả định ConfigMap patch đã làm mọi process đổi hành vi tức thì.

### 12.3. Kiểm tra trạng thái sau khi đóng

~~~bash
kubectl -n demo-ab get configmap checkout-experiment -o yaml
kubectl -n demo-ab get pods -l app=checkout -o wide
kubectl -n demo-ab get events --sort-by=.lastTimestamp
~~~

Kiểm tra log/config revision của từng instance, metric exposure và request thực tế. Nếu flag provider bên ngoài Kubernetes, phải kiểm tra trạng thái tại control plane và runtime SDK.

### 12.4. Rollout treatment đã chọn

Nếu treatment được chọn và cần trở thành hành vi mặc định, có thể triển khai artifact đã loại bỏ nhánh thử nghiệm sau khi code review và test:

~~~bash
kubectl -n production set image deployment/checkout checkout=registry.example.com/checkout:v3
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Lệnh minh họa cập nhật image, không phải quy trình đầy đủ cho mọi môi trường. Cần dùng manifest/GitOps pipeline của tổ chức, kiểm tra image digest, readiness, SLI, data compatibility và rollback trước khi kết thúc release.

## 13. Mẫu checklist kết thúc thử nghiệm

### Trước khi đóng assignment

- [ ] Đã đạt stopping rule hoặc ghi rõ lý do safety stop/inconclusive.
- [ ] Đã xác nhận primary metric, guardrail và analysis plan.
- [ ] Đã kiểm tra SRM và data quality.
- [ ] Đã ghi sample size, exposure coverage và observation window.
- [ ] Đã xác định người dùng đang ở giữa workflow.
- [ ] Đã xác định ai phê duyệt decision và ai thực hiện cleanup.

### Trước khi khóa dữ liệu

- [ ] Đã chờ hết attribution/observation window.
- [ ] Late event đã qua watermark hoặc được xử lý theo policy.
- [ ] Duplicate/missing event đã được kiểm tra.
- [ ] Assignment và exposure được ghép đúng.
- [ ] Query, metric definition và schema version đã lưu.
- [ ] Dataset snapshot/version đã tạo.
- [ ] Có ghi rõ exclusion rule và giới hạn dữ liệu.

### Trước khi ghi quyết định

- [ ] Có effect size và uncertainty, không chỉ p-value.
- [ ] Có kết quả guardrail và safety.
- [ ] Có đánh giá practical significance.
- [ ] Segment analysis được phân loại confirmatory/exploratory.
- [ ] Có kết luận positive/negative/no clear effect/inconclusive.
- [ ] Có owner, approver, rationale và rollout plan.

### Trước khi cleanup

- [ ] Assignment rule đã đóng.
- [ ] Treatment đã được promote, tắt hoặc rollback theo quyết định.
- [ ] User in-flight đã được xử lý.
- [ ] Flag cần giữ lâu dài đã có owner và mục đích.
- [ ] Flag tạm/cohort/route/job đã có kế hoạch xóa.
- [ ] Dashboard, query và dữ liệu cần audit đã archive.
- [ ] Secret, namespace, worker và tài nguyên tạm đã được rà soát.
- [ ] Không còn reference tới cấu hình đã xóa.
- [ ] Có xác nhận sau cleanup từ service owner.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dừng khi dashboard vừa hiện p-value thuận lợi | Tăng false positive do peeking | Dùng stopping rule fixed-horizon hoặc sequential đã định trước |
| Đóng assignment và khóa dữ liệu cùng lúc | Bỏ sót outcome đến trễ | Tách assignment close, observation end và data lock |
| Xóa assignment history | Không thể tái lập ITT/SRM hoặc audit | Archive reference và giữ theo retention |
| Đổi metric sau khi xem kết quả | Kết luận thiên lệch | Version hóa analysis plan và ghi mọi thay đổi |
| Coi không significant là hai biến thể tương đương | Kết luận vượt quá bằng chứng | Dùng equivalence/non-inferiority design nếu cần |
| Chỉ lưu winner | Mất tri thức từ thử nghiệm negative/inconclusive | Lưu mọi decision record |
| Promote 100% ngay khi A/B kết thúc | Bỏ qua rủi ro vận hành ngoài thử nghiệm | Rollout theo nấc với SLO và rollback |
| Tắt flag trước khi xử lý workflow đang chạy | Người dùng có thể bị gián đoạn hoặc dữ liệu dở dang | Xác định in-flight policy và safety override |
| Xóa flag được production dùng làm kill switch | Mất khả năng tắt hành vi khẩn cấp | Phân loại release flag và operational flag |
| Xóa event/schema quá sớm | Pipeline và báo cáo lịch sử bị hỏng | Giữ instrumentation và data lineage theo retention |
| Dọn cấu hình trước khi archive | Mất thông tin phân nhóm và tái lập | Archive trước, cleanup sau |
| Không xác minh propagation | Một số instance vẫn chạy treatment | Kiểm tra config revision/ack và runtime metrics |

## 15. Bài thực hành: kết thúc một thử nghiệm A/B

### Mục tiêu

- Đóng assignment mà vẫn bảo toàn exposure/outcome.
- Chờ late events và khóa dataset.
- Kiểm tra SRM, metric và guardrail.
- Ghi decision record có thể tái lập.
- Promote hoặc stop treatment.
- Dọn flag/cohort/config mà không xóa dữ liệu cần lưu.

### Điều kiện lab

- Namespace thử nghiệm demo-ab hoặc môi trường sandbox tương đương.
- Experiment ID có control và treatment.
- Assignment/exposure event và bảng outcome giả lập.
- Dashboard hoặc notebook phân tích.
- Feature flag provider hoặc ConfigMap giả lập.
- Dataset chứa event đến trễ và một số event duplicate.
- Không sử dụng dữ liệu cá nhân thật trong lab.

### Thực hành A — Đóng assignment

1. Ghi lại allocation và assignment count hiện tại.
2. Đặt experiment state thành closed và ngừng cấp assignment mới.
3. Giữ assignment của người dùng đã tham gia theo chính sách sticky assignment.
4. Ghi thời điểm assignment close và exposure cuối.
5. Xác nhận người dùng mới không còn được thêm vào experiment.

### Thực hành B — Finalize dữ liệu

1. Chờ observation window kết thúc.
2. Nạp late event theo watermark.
3. Deduplicate theo event ID/transaction ID.
4. Ghép assignment với exposure và outcome.
5. Kiểm tra SRM, missing exposure, duplicate và metric denominator.
6. Tạo snapshot dataset cuối và lưu query/code version.
7. Đánh dấu dataset locked.

### Thực hành C — Ra quyết định

1. Tính primary metric theo analysis plan.
2. Báo effect size, confidence interval và sample count.
3. Kiểm tra guardrail và safety incident.
4. Phân biệt kết quả confirmatory với segment exploration.
5. Chọn promote, iterate, stop hoặc inconclusive.
6. Ghi owner, approver, rationale và rollout plan.

### Thực hành D — Cleanup

1. Tắt assignment và treatment theo decision.
2. Nếu promote, triển khai hành vi được chọn qua rollout có health check.
3. Nếu stop, đưa người dùng về control và xác minh runtime.
4. Giữ operational kill switch nếu còn giá trị.
5. Archive decision record, snapshot, dashboard và query.
6. Gỡ cohort, allocation rule, analysis job và tài nguyên tạm.
7. Kiểm tra code/config không còn tham chiếu flag đã xóa.

### Nhật ký lab

| Mốc | Assignment | Exposure | Dataset | Decision | Config |
| --- | --- | --- | --- | --- | --- |
| Baseline | 50/50 | Bắt đầu | Đang thu thập | Chưa có | ON |
| Close | Không cấp mới | Theo dõi in-flight | Chưa khóa | Chờ dữ liệu | Assignment OFF |
| Finalize | Đóng | Kết thúc | Watermark đạt | Phân tích | Read-only |
| Decision | Đóng | Đã ghi nhận | Snapshot locked | Promote/Stop/Iterate | Theo quyết định |
| Rollout | Không đổi assignment | Không còn thử nghiệm | Đã archive | Đang triển khai | Treatment mặc định hoặc OFF |
| Cleanup | Đóng | Lưu lịch sử | Giữ theo retention | Đã phê duyệt | Rule tạm được dọn |

## 16. Tự kiểm tra kiến thức

1. Vì sao assignment close không đồng nghĩa data lock?
2. Nếu outcome có attribution window 7 ngày, người dùng exposure cuối cùng hôm nay thì khi nào mới đủ điều kiện khóa dữ liệu?
3. Vì sao không nên xóa assignment history sau khi experiment kết thúc?
4. Khi nào một safety stop không thể được xem là kết luận treatment thua?
5. Vì sao không được tự thay stopping rule sau khi xem p-value?
6. Nếu không có khác biệt có ý nghĩa thống kê, có thể kết luận hai biến thể tương đương không?
7. Cần lưu những thông tin nào để người khác tái lập decision?
8. Vì sao treatment được promote vẫn cần rollout production có guardrail?
9. Khi nào nên giữ một flag sau khi thử nghiệm kết thúc?
10. Trước khi xóa cohort, route và analysis job, cần xác nhận những gì?

**Gợi ý đối chiếu:** (1) assignment dừng cấp người dùng mới nhưng outcome và event trễ vẫn có thể đến; (2) sau 7 ngày cộng late-arrival allowance/watermark theo pipeline; (3) cần cho ITT, SRM, audit và tái phân tích; (4) safety stop chỉ chứng minh có rủi ro cần dừng, không nhất thiết có đủ bằng chứng thống kê về hiệu quả; (5) làm tăng bias và false positive; (6) không, cần thiết kế equivalence/non-inferiority và biên được định trước; (7) hypothesis, allocation, unit, metric, query, snapshot, sample, result, guardrail, decision và approval; (8) A/B không kiểm tra mọi rủi ro capacity, startup, dependency và production rollout; (9) khi flag là operational kill switch hoặc cấu hình vận hành cần thiết; (10) archive, xử lý in-flight user, kiểm tra dependency/reference, quyết định cuối và retention.

---

**Nguyên tắc vận hành:** kết thúc thử nghiệm là một quy trình có bằng chứng: đóng assignment đúng thời điểm, chờ và khóa dữ liệu có kiểm soát, ghi quyết định cùng giới hạn của kết quả, triển khai quyết định qua release gate riêng rồi mới dọn cấu hình tạm. Giữ lại những dữ liệu và cơ chế cần cho audit, vận hành và phục hồi; chỉ xóa những thành phần đã được xác nhận không còn phụ thuộc.
