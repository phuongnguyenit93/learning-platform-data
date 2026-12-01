# Định lượng tác động và ghi rõ phần chưa thể xác định

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định khoảng thời gian, dịch vụ, hành trình, region, cohort và population cần dùng để định lượng tác động của incident.
- Phân biệt request attempts, logical operations, transactions, unique accounts, unique people, jobs và support cases; tránh cộng hoặc đổi đơn vị sai.
- Tính actual impact, baseline expected impact, excess impact và mức suy giảm SLI với denominator và semantics nhất quán.
- Phân loại tác động trực tiếp, gián tiếp, trễ, correctness, security/privacy và financial exposure.
- Đối chiếu dữ liệu từ gateway, application, queue, database, provider, ledger, analytics và support mà không double-count.
- Đánh dấu điều đã xác minh, ước lượng, chưa xác định và chưa có dữ liệu; định lượng bounds và confidence thay vì tạo độ chính xác giả.
- Lập uncertainty register với owner, phương pháp xác minh, thời hạn review và tác động tới quyết định.
- Viết impact assessment có thể kiểm tra lại, cập nhật khi dữ liệu đến muộn và cung cấp bằng chứng cho postmortem không đổ lỗi của **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao phải định lượng tác động sau sự cố?

Một incident có thể kết thúc về mặt vận hành khi error rate đã trở lại bình thường, nhưng câu hỏi “đã ảnh hưởng bao nhiêu?” vẫn chưa có câu trả lời. Gateway có thể ghi nhận 1.000 timeout, trong đó một số request chưa tới provider, một số provider đã xử lý nhưng response bị mất, và một số người dùng đã thử lại nhiều lần. Nếu coi 1.000 timeout là 1.000 giao dịch thất bại hoặc 1.000 khách hàng, báo cáo sẽ sai.

Định lượng tác động là quá trình xác định **điều gì đã bị ảnh hưởng, trong phạm vi nào, trong bao lâu, ở mức độ nào và phần nào vẫn chưa thể kết luận**. Mục tiêu không phải tạo một con số duy nhất để đóng incident. Mục tiêu là cung cấp bằng chứng đủ rõ cho:
- Đánh giá ảnh hưởng tới người dùng và hoạt động nghiệp vụ.
- Xác định phạm vi dữ liệu/giao dịch cần đối soát hoặc phục hồi.
- Ưu tiên xử lý residual và thông báo stakeholder.
- Đánh giá SLI/SLO và error budget.
- Phân tích contributing factors trong postmortem.
- Chọn cải tiến có thể kiểm chứng, thay vì dựa trên cảm giác.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, impact assessment phải trả lời sáu câu hỏi:

1. **Khi nào?** Impact bắt đầu và kết thúc lúc nào; có khoảng nào chưa đủ telemetry?
2. **Ở đâu?** Service, route, region, version, tenant tier, job class hoặc dependency nào?
3. **Cái gì bị ảnh hưởng?** Request, operation, transaction, dữ liệu, người dùng hay quy trình nào?
4. **Bao nhiêu?** Count, rate, duration, latency, backlog, amount hoặc cohort size nào có bằng chứng?
5. **Chắc chắn tới đâu?** Số liệu đã xác minh, ước lượng, bị giới hạn hay chưa thể xác định?
6. **Còn việc gì?** Unknown, delayed outcome, residual và owner nào cần tiếp tục xử lý?

> **Nguyên tắc:** Mọi con số phải có đơn vị, scope, khoảng thời gian, denominator, nguồn và mức độ chắc chắn. Nếu chưa biết, ghi rõ chưa biết và cách sẽ xác minh.

### 1.1. Impact assessment khác với incident severity

Severity là mức ưu tiên ứng phó theo policy. Impact assessment là bằng chứng mô tả tác động thực tế và chưa xác định.

- Một incident có thể được nâng severity khi dữ liệu cho thấy nhiều cohort hơn bị ảnh hưởng.
- Một incident có severity cao vẫn có thể có số lượng request thấp nếu liên quan data loss hoặc security.
- Số lượng attempts lớn không tự động có nghĩa nhiều unique customers.
- Một số lượng nhỏ giao dịch có giá trị hoặc rủi ro correctness cao vẫn có thể tạo impact nghiêm trọng.

Không suy severity chỉ từ một metric. Dùng impact assessment để hỗ trợ quyết định theo tiêu chí tổ chức.

### 1.2. Impact assessment không phải root-cause analysis

Impact trả lời “điều gì đã xảy ra với người dùng, dữ liệu và dịch vụ”. Root-cause analysis trả lời “vì sao”. Có thể định lượng impact trước khi biết nguyên nhân.

Ví dụ:
- Fact: gateway ghi nhận 7% payment attempts timeout/failed trong region A.
- Fact: provider ledger xác nhận một phần attempts đã capture.
- Unknown: 18 attempts chưa thể đối chiếu.
- Hypothesis: DB pool contention góp phần làm response timeout.

Không để giả thuyết về nguyên nhân làm sai lệch con số tác động.

## 2. Xác định scope và khoảng thời gian impact

### 2.1. Các mốc thời gian cần tách biệt

| Mốc | Ý nghĩa | Dùng để |
| --- | --- | --- |
| T0 | Thời điểm sớm nhất có bằng chứng impact bắt đầu | Xác định impact window |
| T_detect | Thời điểm đội phát hiện/nhận alert | Đo detection delay |
| T_ack | Thời điểm incident được xác nhận/điều phối | Đo response delay |
| T_mitigate | Thời điểm bắt đầu thao tác giảm thiểu | Ghi hành động |
| T_effective | Thời điểm mitigation thực sự có hiệu lực trên scope | Đánh giá hiệu quả |
| T_last_impact | Thời điểm cuối cùng có event bị ảnh hưởng được ghi nhận | Ước lượng impact end |
| T_recovered | Thời điểm IC xác nhận tiêu chí phục hồi | Ghi nhận recovery decision |
| T_reconcile | Thời điểm outcome trễ được đối soát | Đóng phần impact chưa rõ |

Không đồng nhất T_mitigate với T_effective. Một lệnh thay đổi lúc 09:24 có thể chỉ áp dụng đầy đủ lúc 09:32. Cũng không đồng nhất T_recovered với T_reconcile: service có thể phục hồi lúc 09:45 nhưng giao dịch cũ vẫn cần đối soát tới 11:00.

### 2.2. Xác định impact window

Impact window bắt đầu từ event hoặc triệu chứng đầu tiên có thể chứng minh, không mặc định là thời điểm alert đầu tiên.

Các nguồn:
- Gateway/request logs.
- SLI time series và alert history.
- Application errors/traces.
- Queue lag và job state.
- Database audit/transaction records.
- Provider status/ledger.
- Customer support signals.

Nếu T0 chỉ có thể khoanh vùng, ghi khoảng:
- Earliest confirmed impact: 09:03.
- Possible onset: từ 08:55 đến 09:03.
- First alert: 09:08.

Không tự chọn 09:08 làm T0 chỉ vì đó là lúc alert phát ra.

Impact end cũng cần thận trọng. Nếu request errors dừng lúc 09:32 nhưng job backlog chỉ xử lý xong lúc 10:20, báo cáo cần hai mốc: service impact ended và delayed-work recovery completed.

### 2.3. Phân chia cửa sổ theo loại tác động

Một incident có thể có nhiều cửa sổ:
- **Request impact window:** từ request đầu tiên bị lỗi tới request cuối cùng bị ảnh hưởng.
- **User journey window:** thời gian người dùng không thể hoàn thành một journey.
- **Data/transaction window:** tập operation cần reconciliation hoặc repair.
- **Backlog window:** thời gian job/event bị chậm và thời gian drain.
- **Security exposure window:** khoảng dữ liệu/quyền có thể bị lộ hoặc truy cập sai.
- **Recovery verification window:** thời gian sau mitigation để xác nhận service behavior.

Không ép tất cả thành một khoảng duy nhất. Mỗi loại impact có thể có điểm bắt đầu, kết thúc và độ trễ khác nhau.

### 2.4. Phân vùng scope

Impact assessment nên tách theo:
- Service/component và user journey.
- API route hoặc event/job type.
- Region/zone/cluster.
- Version/configuration/feature flag.
- Tenant tier hoặc cohort có SLA riêng.
- Dependency/provider.
- Priority/business class.
- Data partition hoặc time range.

Aggregate toàn hệ thống có thể che một cohort nhỏ nhưng quan trọng. Ngược lại, không nhân rộng impact của một route sang toàn bộ service nếu chưa có bằng chứng.

## 3. Phân biệt đơn vị đếm để tránh double-count

### 3.1. Các đơn vị thường bị nhầm lẫn

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Request | Một lần gọi vào API | Một HTTP POST |
| Attempt | Một lần thử xử lý; có thể bao gồm retry | Client gửi lại request sau timeout |
| Logical operation | Một ý định nghiệp vụ ổn định qua nhiều attempts | Một payment capture intent |
| Transaction | Một giao dịch được ghi nhận theo contract nghiệp vụ/provider | Một capture đã được provider xác nhận |
| Event/message | Một bản tin được phát hoặc giao | Một payment-status event |
| Job/task | Một công việc nền | Một reconciliation job |
| Unique account | Một tài khoản đã deduplicate trong scope | Một customer account key |
| Unique person | Một cá nhân đã xác minh danh tính | Có thể khác account count |
| Support case | Một ticket/contact | Một yêu cầu hỗ trợ |

Không thể đổi trực tiếp 1.000 attempts thành 1.000 transactions hoặc 1.000 customers. Một operation có thể có nhiều attempts; một người có thể có nhiều accounts; một ticket có thể liên quan nhiều operations.

### 3.2. Xác định identity và deduplication key

Trước khi đếm unique entities, xác định:
- Key có ổn định xuyên retry không?
- Có thể có nhiều key cho cùng một logical operation không?
- Một key có đại diện cho nhiều side effects không?
- Pseudonymous account key có thay đổi theo region/device không?
- Có dữ liệu bị thiếu hoặc collision không?
- Retention và late-arriving events có làm thiếu record không?

Ví dụ:
- request_id: nhận diện request cụ thể.
- attempt_id: nhận diện lần thực thi.
- logical_operation_id: nhận diện ý định nghiệp vụ.
- provider_reference: nhận diện operation phía provider.
- pseudonymous_account_key: deduplicate account trong phạm vi được phép.

Không dùng email/phone thô làm metric label hoặc công bố trong báo cáo rộng. Dùng khóa giả danh có kiểm soát truy cập và chỉ giữ mức chi tiết cần thiết.

### 3.3. Retry và duplicate delivery

Nếu client retry ba lần sau một timeout, gateway có thể ghi ba attempts nhưng chỉ một logical operation. Khi tính:
- Request/attempt impact: có thể đếm cả ba lần nếu user-facing attempts là đơn vị phân tích.
- Logical operation impact: deduplicate theo operation ID.
- Provider side effects: đếm capture/refund thực tế theo provider ledger.
- Unique accounts: deduplicate theo account key hợp lệ.

Báo cáo có thể cần nhiều con số song song, nhưng phải gắn nhãn đơn vị rõ ràng.

### 3.4. Tránh cộng trùng giữa các hệ thống

Một event có thể xuất hiện ở gateway, application log, message broker và provider callback. Không cộng số record từ bốn nguồn như bốn lần impact.

Chọn:
- **Primary source** cho mỗi đơn vị đo.
- **Cross-check source** để xác minh.
- **Join key** và quy tắc dedupe.
- **Coverage/lag** của từng nguồn.
- **Owner** chịu trách nhiệm đối soát.

Ví dụ, dùng gateway làm nguồn đếm attempts, provider ledger làm nguồn transaction final state, account mapping được phân quyền làm nguồn unique account. Không cộng gateway timeout và provider timeout nếu chúng mô tả cùng operation.

## 4. Phân loại các chiều tác động

### 4.1. Tác động trực tiếp tới người dùng

- Không truy cập được service.
- Request thất bại hoặc timeout.
- Latency vượt deadline.
- Không hoàn thành user journey.
- Kết quả hiển thị sai hoặc không cập nhật.
- Người dùng phải thử lại hoặc liên hệ support.

Định lượng theo cohort, route, time window, attempts và unique accounts khi có bằng chứng.

### 4.2. Tác động gián tiếp tới hoạt động

- Queue/job backlog tăng.
- Batch, report hoặc settlement bị trễ.
- Support workload tăng.
- Nhóm vận hành phải xử lý thủ công.
- Downstream service nhận tải/retry tăng.
- SLA nội bộ hoặc business deadline bị vi phạm.

Không trộn backlog count với user count. Ghi job count, oldest age, processing delay và số operation đã hoàn tất trễ.

### 4.3. Tác động dữ liệu và correctness

- Data loss hoặc write chưa commit.
- Duplicate side effect.
- State transition sai.
- Event ordering bị phá.
- Ledger mismatch.
- Projection/report sai.
- Dữ liệu bị stale hoặc chưa reconcile.

Correctness impact có thể nghiêm trọng dù request error rate thấp. Dùng operation ledger, database audit, provider record, checksum và reconciliation.

### 4.4. Tác động tài chính

Phân biệt:
- **Transaction exposure:** số operation/amount đang UNKNOWN hoặc cần xác minh.
- **Delayed settlement:** giao dịch đã xảy ra nhưng trạng thái/settlement đến muộn.
- **Confirmed failed transaction:** provider/ledger xác nhận không thực hiện.
- **Confirmed duplicate/incorrect transaction:** side effect sai đã được xác minh.
- **Realized financial loss:** khoản tổn thất đã được finance/business xác nhận theo phương pháp của tổ chức.
- **Potential revenue impact:** cơ hội/doanh thu có thể bị ảnh hưởng nhưng chưa được xác nhận.

Không gọi tổng giá trị attempts timeout là “doanh thu mất”. Không cộng amount của retry attempts như các giao dịch độc lập nếu cùng logical operation.

### 4.5. Tác động security/privacy

Khi có dấu hiệu:
- Wrong-tenant access.
- Unauthorized data exposure.
- Privilege escalation.
- Secret/token exposure.
- Integrity tampering.

Cần giới hạn audience, bảo toàn evidence và phối hợp security/privacy/legal theo quy trình. Impact assessment kỹ thuật không tự kết luận nghĩa vụ thông báo pháp lý hoặc số cá nhân bị ảnh hưởng khi chưa có điều tra chuyên môn.

### 4.6. Tác động không xảy ra hoặc chưa quan sát

Có thể báo cáo:
- Chưa ghi nhận impact trong region B tới thời điểm X.
- Route Y không có traffic trong cửa sổ, nên chưa thể đánh giá.
- Không có mismatch trong subset đã đối soát.
- Một số provider outcomes còn UNKNOWN.

“Không phát hiện” chỉ có nghĩa trong phạm vi nguồn, coverage và thời gian đã kiểm tra. Nó không đồng nghĩa “chắc chắn không có”.

## 5. Chọn baseline và tính excess impact

### 5.1. Vì sao cần baseline?

Actual failures trong incident không phải toàn bộ đều do incident gây ra. Dịch vụ có thể có một tỷ lệ lỗi nền bình thường. Để ước lượng phần tác động tăng thêm, so actual outcome với baseline phù hợp.

Baseline nên tương đương về:
- Cùng service, route, region và operation class.
- Cùng giờ/ngày hoặc mùa vụ nếu traffic biến động.
- Cùng traffic mix và admission policy.
- Cùng định nghĩa success/failure.
- Cùng cách đếm attempts/operations.
- Cùng telemetry pipeline và maturity.

Không lấy một giờ off-peak làm baseline cho giờ peak. Nếu baseline đã bị incident ảnh hưởng kéo dài, tìm khoảng khỏe mạnh khác và ghi rõ giới hạn.

### 5.2. Công thức cơ bản

Với đơn vị đo nhất quán:

```text
actual_failure_rate = actual_failed_units / actual_eligible_units
expected_failures = actual_eligible_units * baseline_failure_rate
excess_failures = max(0, actual_failed_units - expected_failures)
absolute_rate_change = actual_failure_rate - baseline_failure_rate
relative_rate_change = actual_failure_rate / baseline_failure_rate
```

Relative rate change không xác định khi baseline bằng 0; không thay bằng số vô hạn rồi diễn giải như impact chính xác.

Excess failures là ước lượng theo baseline, không phải số đếm nhân quả chắc chắn. Có thể có traffic mix, retry behavior hoặc điều kiện khác thay đổi cùng lúc.

### 5.3. Ví dụ đơn giản

Giả sử trong cùng route/cohort có 10.000 eligible attempts:
- Actual failed/timeout: 700.
- Baseline failure rate: 0,5%.
- Expected failures: 10.000 × 0,5% = 50.
- Actual failure rate: 7%.
- Excess failures so với baseline: 700 − 50 = 650.
- Chênh lệch tuyệt đối: 6,5 điểm phần trăm.
- Relative rate: 7% / 0,5% = 14 lần baseline.

Không nói “incident chắc chắn gây đúng 650 lỗi”. Cách viết phù hợp: “Ước tính có khoảng 650 failed/timeout attempts vượt mức nền trong cohort và cửa sổ này, theo baseline 0,5%.”

### 5.4. So sánh counterfactual cẩn trọng

Counterfactual là ước lượng điều gì có thể xảy ra nếu incident không xảy ra. Có thể dùng:
- Cùng giờ trong các ngày tương đương.
- Control region/cohort không bị ảnh hưởng.
- Matched traffic class.
- Forecast baseline đã hiệu chỉnh seasonality.
- Historical rate và confidence interval.

Ghi phương pháp, assumptions và sai số. Control region có thể dùng chung dependency nên không hoàn toàn độc lập. Baseline từ dữ liệu đã bị ảnh hưởng có thể làm excess impact bị đánh giá thấp.

## 6. Định lượng SLI và mức suy giảm

### 6.1. Chốt định nghĩa SLI trước khi tính

Ví dụ availability/success SLI:
- Numerator: eligible operations hoàn tất thành công trong deadline.
- Denominator: tất cả eligible operations bắt đầu trong cohort/window.
- Exclusions: synthetic probes, health checks hoặc operation không thuộc contract; phải ghi rõ.
- Maturity: chỉ kết luận cohort sau khi deadline và ingest lag đã qua.

Không thay denominator giữa baseline và incident window.

### 6.2. Percentage và percentage points

Nếu baseline SLI là 99,8% và incident SLI là 93,0%:
- Absolute degradation = 99,8 − 93,0 = 6,8 percentage points.
- Failure rate baseline = 0,2%.
- Failure rate incident = 7,0%.
- Failure-rate multiple = 7,0 / 0,2 = 35 lần.

Không gọi giảm 6,8 percentage points là “giảm 6,8%” vì hai khái niệm khác nhau.

### 6.3. Error budget burn

Error budget burn cần:
- SLO target và compliance window.
- Eligible event count.
- Error count theo SLI definition.
- Window duration.
- Burn rate calculation đã được tổ chức chuẩn hóa.

Không tính burn từ một error metric tùy ý nếu metric đó khác SLI contract. Nêu rõ burn rate là estimate hay giá trị đã tổng hợp từ SLO system.

### 6.4. Latency và deadline impact

Đối với latency:
- p50/p95/p99 theo cùng cohort và time window.
- Request count để hiểu độ ổn định percentile.
- Số requests vượt deadline.
- Số operations hoàn tất trễ.
- Queue/processing delay nếu liên quan.

Một p99 cao không cho biết bao nhiêu người dùng bị ảnh hưởng nếu thiếu sample/denominator. Đếm requests vượt deadline và deduplicate logical operations nếu cần.

## 7. Ước lượng unique users và affected population

### 7.1. Tách các population

Báo cáo có thể gồm:
- Accounts có ít nhất một affected attempt.
- Unique authenticated users có ít nhất một failed journey.
- Anonymous sessions bị ảnh hưởng.
- Unique transactions/operations.
- Support cases.
- Population có thể bị ảnh hưởng nhưng chưa xác định.

Không cộng account count với session count hoặc ticket count. Chúng là các population khác nhau.

### 7.2. Deduplicate và giới hạn quyền truy cập

Dùng pseudonymous key hoặc analytics identity theo policy. Kiểm tra:
- Account có nhiều device/session.
- Người dùng có nhiều account.
- Anonymous-to-authenticated identity merge.
- Key rotation hoặc missing IDs.
- Duplicate events và retry.
- Retention/consent constraints.

Không đưa raw PII vào báo cáo rộng. Chỉ cung cấp aggregate hoặc evidence link có quyền truy cập.

### 7.3. Khi chỉ có sample

Nếu unique user count chỉ có từ sample:
- Nêu sample frame và cách chọn.
- Ghi sample size, response rate và missingness.
- Nêu weighting/extrapolation method.
- Cung cấp khoảng ước lượng nếu phương pháp phù hợp.
- Không trình bày point estimate như exact count.

Nếu sample không đại diện, chỉ báo cáo sample quan sát được và ghi population estimate là UNKNOWN.

### 7.4. Đừng suy ra người dùng duy nhất từ số attempts

Một account có thể thử lại nhiều lần. Một người có thể dùng nhiều account. Vì vậy:
- 1.260 affected attempts không bằng 1.260 accounts.
- 820 distinct account keys không nhất thiết bằng 820 people.
- 150 timed-out attempts không đồng nghĩa 150 failed transactions.

Nêu đơn vị ngay trong tiêu đề metric và bảng báo cáo.

## 8. Xử lý late-arriving data và outcome chưa rõ

### 8.1. Event time và processing time

Một event có:
- Event time: lúc sự kiện xảy ra.
- Ingest time: lúc telemetry nhận được.
- Processing time: lúc pipeline xử lý.
- Reconciliation time: lúc trạng thái cuối được xác nhận.

Nếu chỉ lọc theo ingest time, event đến trễ có thể bị gán sai vào impact window. Dùng event time cho cửa sổ nghiệp vụ nếu semantics đáng tin, đồng thời theo dõi ingest lag và watermark.

### 8.2. Trạng thái outcome

Mỗi logical operation nên được phân loại:
- **CONFIRMED_SUCCESS:** side effect/outcome được nguồn có thẩm quyền xác nhận.
- **CONFIRMED_FAILURE:** nguồn có thẩm quyền xác nhận không thực hiện hoặc thất bại.
- **DELAYED:** đã hoàn tất nhưng vượt deadline.
- **UNKNOWN:** chưa đủ bằng chứng để xác định.
- **PENDING:** còn trong thời gian outcome chưa mature.
- **DUPLICATE/INCORRECT:** side effect sai hoặc trùng đã được xác minh.
- **EXCLUDED:** ngoài scope theo quy tắc được ghi nhận.

Không gộp UNKNOWN và CONFIRMED_FAILURE. Không tính PENDING là success chỉ vì chưa có failure event.

### 8.3. Bounded impact

Khi chưa thể xác định outcome, dùng bounds:
- Minimum confirmed impact: số operation chắc chắn bị ảnh hưởng.
- Maximum plausible impact: confirmed impact + unresolved cases đủ điều kiện có thể bị ảnh hưởng.
- Unknown subset: count và tỷ lệ riêng.
- Assumptions: điều kiện để xác định upper bound.

Ví dụ: 132 operations đã xác nhận capture nhưng confirmation trễ; 18 operation còn UNKNOWN. Có thể báo cáo 132 delayed confirmations và 18 unresolved outcomes; không cộng 18 vào failed transactions.

### 8.4. Uncertainty register

Mỗi unknown cần có:

| Trường | Nội dung |
| --- | --- |
| Unknown ID | Mã tham chiếu không chứa PII |
| Question | Điều gì chưa xác định? |
| Scope/count | Cohort và số lượng |
| Why unknown | Thiếu reference, lag, coverage, conflicting sources |
| Current bound | Minimum/maximum plausible |
| Evidence needed | Provider query, ledger, audit, sample |
| Owner | Người/nhóm chịu trách nhiệm |
| Next review | Ngày/giờ/timezone |
| Decision impact | Có ảnh hưởng severity, customer notice hoặc closure không? |
| Final disposition | Kết quả và evidence khi đóng |

Không để unknown chỉ xuất hiện trong một đoạn văn; cần owner và thời điểm xem xét.

### 8.5. Confidence không phải severity

Một impact có thể nghiêm trọng nhưng confidence thấp vì thiếu telemetry. Một impact có confidence cao có thể nhỏ. Dùng nhãn confidence độc lập:
- **High:** nguồn có thẩm quyền, coverage rõ, key join/dedup ổn định.
- **Medium:** nhiều nguồn hỗ trợ nhưng còn lag/partial coverage.
- **Low:** sample nhỏ, suy rộng nhiều assumptions hoặc nguồn chưa xác minh.
- **Unknown:** chưa có phương pháp đáng tin để ước lượng.

Ghi lý do cho confidence. Không dùng “high confidence” chỉ vì có nhiều chữ số thập phân.

## 9. Chọn và đối chiếu nguồn dữ liệu

### 9.1. Source of truth theo từng loại impact

| Impact | Nguồn chính thường dùng | Cross-check |
| --- | --- | --- |
| Request attempts | Gateway/access logs hoặc request counter | Application traces |
| Logical operations | Operation ledger | Event store/job database |
| Payment capture/refund | Provider ledger/settlement | Local payment ledger |
| Unique accounts | Identity/analytics mapping được duyệt | Support/CRM aggregate |
| Queue/backlog | Broker/job state | Consumer metrics |
| Data correctness | Database audit/reconciliation | Checksums/projection validation |
| Latency/availability | SLI telemetry | Synthetic probes/traces |
| Support impact | Support case system | Customer feedback aggregate |
| Security/privacy | Security audit/evidence system | Access logs/forensic review |

Nguồn chính phụ thuộc contract của hệ thống. Nêu rõ nguồn được dùng và vì sao nó có thẩm quyền cho đơn vị đo đó.

### 9.2. Kiểm tra coverage và freshness

Với mỗi nguồn:
- Coverage theo region/route/tenant/time.
- Missing partitions hoặc exporter outage.
- Scrape/ingest lag.
- Counter reset và duplicate events.
- Sampling rate.
- Retention window.
- Schema/version changes.
- Access restrictions.

Một query trả 0 có thể là không có sự kiện hoặc metric mất. Kiểm tra heartbeat/coverage trước khi kết luận.

### 9.3. Join keys và reconciliation

Khi nối nguồn:
1. Chọn stable key: logical operation ID, provider reference hoặc event ID.
2. Xác định cardinality: một-to-một, một-to-nhiều hoặc nhiều-to-một.
3. Deduplicate theo semantics.
4. Xử lý late arrivals và retry.
5. Lưu unmatched records riêng.
6. Ghi số lượng matched/unmatched/conflicting.
7. Giữ query/version và thời điểm snapshot để tái lập.

Không join chỉ bằng timestamp gần nhau nếu không có khóa tương quan đáng tin.

### 9.4. Tránh query gây thêm incident

Trong incident đang hoạt động:
- Ưu tiên dashboard/replica/warehouse đã có.
- Dùng time range và limit rõ.
- Tránh full table scan hoặc truy vấn join nặng trên primary DB.
- Không export payload/PII rộng.
- Dùng read-only access và audit.
- Xin hỗ trợ data/platform owner nếu truy vấn cần tài nguyên lớn.

Impact assessment không được làm tăng tải trên dịch vụ đang suy giảm.

## 10. Định lượng financial impact một cách có trách nhiệm

### 10.1. Tách amount theo trạng thái

Một báo cáo tài chính có thể tách:
- Confirmed successful amount.
- Confirmed failed/rejected amount.
- Delayed settlement amount.
- Unknown amount under reconciliation.
- Confirmed duplicate/incorrect amount.
- Potential revenue exposure.
- Realized loss được finance xác nhận.

Không cộng amount của attempts trùng operation. Không gọi số tiền đang UNKNOWN là mất mát.

### 10.2. Cách tính exposure

Nếu mỗi logical operation có amount và currency:
- Deduplicate theo operation ID.
- Xác định final state từ provider/ledger.
- Giữ currency gốc; không cộng các currency khác nhau nếu chưa có FX method/time.
- Tách gross amount, net amount, fee và refund.
- Ghi snapshot time và unresolved amount.

Nếu chưa có final state, ghi amount at risk/under reconciliation, không ghi confirmed loss.

### 10.3. Phân biệt revenue, cash movement và customer impact

Một order không hoàn tất có thể chưa phải revenue loss. Một capture bị chậm có thể ảnh hưởng trải nghiệm nhưng cuối cùng thành công. Một refund có thể là cash movement nhưng không nhất thiết là tổn thất bằng toàn bộ amount.

Finance/business owner cần xác nhận cách phân loại. Impact assessment kỹ thuật cung cấp operation counts, status và evidence; không tự đưa ra kết luận kế toán.

## 11. Quy trình lập impact assessment

### Bước 1. Chốt câu hỏi và scope

IC và impact owner xác định:
- Incident ID.
- Service/journey.
- Impact window.
- Region/route/cohort.
- Đơn vị đo cần báo cáo.
- Quyết định mà số liệu sẽ hỗ trợ.

### Bước 2. Chọn source of truth

Gán nguồn chính cho attempts, operations, transactions, users, jobs, data và financial impact. Ghi coverage, lag và owner.

### Bước 3. Snapshot dữ liệu

Lưu:
- Query/version.
- Time range và timezone.
- Event-time/ingest-time semantics.
- Snapshot timestamp/watermark.
- Filters/exclusions.
- Count và checksum nếu phù hợp.

Không chạy lại query động sau đó rồi coi kết quả mới là cùng snapshot.

### Bước 4. Chuẩn hóa identity và dedupe

Phân biệt attempts, logical operations, transactions và unique accounts. Xử lý retry, duplicate delivery và unmatched records.

### Bước 5. Tính actual và baseline

Tính actual count/rate, baseline expected count, excess estimate, SLI change, duration, latency/deadline và backlog. Giữ denominator và cohort tương đương.

### Bước 6. Đối soát outcome

Gắn CONFIRMED_SUCCESS/FAILURE, DELAYED, UNKNOWN, PENDING, DUPLICATE/INCORRECT. Với external side effects, dùng provider/ledger có thẩm quyền.

### Bước 7. Đánh giá bounds và confidence

Tách minimum confirmed impact, unresolved subset và maximum plausible impact. Ghi assumptions và confidence cho từng metric.

### Bước 8. Ghi uncertainty register

Mỗi unknown có owner, evidence needed, next review và decision impact.

### Bước 9. Review với business/security/finance

Xác nhận business correctness, financial classification và security/privacy scope theo quyền hạn của các owner.

### Bước 10. Phát hành report và cập nhật

Báo cáo version, snapshot time, impact summary, known/unknown, residual và thời điểm cập nhật tiếp. Dữ liệu đến muộn phải tạo revision có timestamp và delta, không sửa âm thầm.

```mermaid
flowchart TD
    A[Chốt incident scope and impact window] --> B[Chọn unit: attempts, operations, transactions, accounts]
    B --> C[Chọn primary sources and snapshot]
    C --> D[Check coverage, freshness and join keys]
    D --> E{Evidence sufficient?}
    E -- No --> F[Record missing data and uncertainty bounds]
    F --> G[Assign owner and next review]
    E -- Yes --> H[Deduplicate and reconcile outcomes]
    H --> I[Calculate actual, baseline and excess impact]
    I --> J[Review with business, data, finance or security owners]
    J --> K[Publish versioned impact assessment]
    G --> K
    K --> L[Late data or new evidence?]
    L -- Yes --> M[Create revision and explain delta]
    M --> K
    L -- No --> N[Handoff residuals and close assessment]
```

## 12. Case study giả định: định lượng payment impact mà không đếm sai

> **Tên dịch vụ, số liệu, thời gian và trạng thái trong case này là giả định đào tạo.** Không dùng làm severity policy, financial statement hoặc ngưỡng production.

### 12.1. Bối cảnh và timeline

Payment API tại region A bị timeout khi DB pool contention tăng.

- T0: 09:00 ICT, event đầu tiên xác nhận trong gateway logs.
- T_detect: 09:08 ICT, alert kích hoạt.
- T_ack: 09:12 ICT, IC nhận điều phối.
- T_mitigate: 09:24 ICT, bắt đầu giảm concurrency worker.
- T_effective: 09:32 ICT, worker state đã hội tụ trên scope.
- T_last_impact: 09:31 ICT, request cuối cùng trong impact cohort bị ảnh hưởng.
- T_recovered: 09:45 ICT, IC xác nhận request-level service criteria đạt trong scope.
- T_reconcile: 11:00 ICT, lần đối soát provider đầu tiên hoàn tất; vẫn còn một subset UNKNOWN.

Request impact window là 09:00–09:32 (32 phút). Từ 09:32–09:45 là recovery verification window, không cộng vào thời gian impact nếu không có event bị ảnh hưởng.

### 12.2. Gateway attempts

Trong 32 phút impact window, gateway ghi nhận:
- Eligible payment API attempts: 18.000.
- Failed/timeout attempts: 1.260.
- On-time successful responses: 16.740.
- Baseline failure rate từ các cửa sổ tương đương: 0,2%.
- Expected failures ở cùng denominator: 18.000 × 0,2% = 36.

Tính:

```text
Actual failure rate = 1,260 / 18,000 = 7.0%
Request-level success rate = 16,740 / 18,000 = 93.0%
Expected failures at baseline = 18,000 * 0.2% = 36
Excess failed/timeout attempts = 1,260 - 36 = 1,224
Absolute failure-rate increase = 7.0% - 0.2% = 6.8 percentage points
Failure-rate multiple = 7.0% / 0.2% = 35x
```

Cách diễn giải: gateway ghi nhận 1.260 failed/timeout attempts trong impact window; khoảng 1.224 attempts vượt mức nền theo baseline 0,2%. Đây là estimate theo baseline, không phải chứng minh nhân quả cho từng request.

### 12.3. Unique accounts và logical outcomes

Sau khi deduplicate theo pseudonymous account key trong scope được phép:
- 820 unique customer accounts có ít nhất một affected attempt.
- 1.260 affected attempts không đồng nghĩa 1.260 accounts.
- Không có phép suy ra số unique people từ account count.

Trong 1.260 failed/timeout attempts, reconciliation phân loại:
- 1.110 attempts được xác nhận provider không capture hoặc bị reject trước side effect.
- 132 attempts timeout ở client/gateway nhưng provider ledger xác nhận capture; local confirmation bị trễ.
- 18 attempts chưa thể xác định final provider outcome tại 11:00 ICT.

Kiểm tra tổng:

```text
1,110 CONFIRMED_NOT_CAPTURED
+ 132 CONFIRMED_CAPTURED_WITH_DELAYED_CONFIRMATION
+ 18 UNKNOWN
= 1,260 affected attempts
```

Tỷ lệ trong tập timeout/failed:
- Confirmed not captured: 1.110/1.260 = 88,10%.
- Confirmed captured with delayed confirmation: 132/1.260 = 10,48%.
- Unknown: 18/1.260 = 1,43%.

Trong 150 attempts có timeout cần provider reconciliation, 132 đã được match với capture và 18 còn unresolved. Không gọi 150 là failed payments.

### 12.4. Correctness và financial impact

Trong 132 captures đã xác minh:
- Provider reference match với logical operation.
- Local payment state được cập nhật sau reconciliation.
- Không phát hiện duplicate capture trong subset 132 operations đã đối chiếu.

Đối với 18 UNKNOWN:
- Chưa thể kết luận provider có capture hay không.
- Chưa thể kết luận có duplicate hay không.
- Amount tương ứng được giữ ở trạng thái under reconciliation, không tính là realized loss.
- Payment owner tiếp tục query/provider settlement review và ghi next review time.

Đối với 1.110 confirmed not captured:
- Có thể có người dùng thử lại sau đó.
- Không tự động coi toàn bộ là lost orders hoặc lost revenue.
- Cần nối với order lifecycle để xác định order bị bỏ, retry thành công hoặc hết hạn.

### 12.5. Bảng impact assessment lúc 11:00 ICT

| Chiều tác động | Kết quả | Confidence/giới hạn |
| --- | --- | --- |
| Request attempts | 18.000 eligible; 1.260 failed/timeout | High, gateway coverage trong scope |
| Request-level success | 93,0% trong impact window | High, cùng semantics |
| Excess failed/timeout | Ước tính 1.224 so baseline 0,2% | Medium, phụ thuộc baseline tương đương |
| Unique accounts | 820 accounts có ít nhất một affected attempt | High cho account key; không phải unique people |
| Confirmed not captured | 1.110 attempts | High, provider/application evidence |
| Captured with delayed confirmation | 132 attempts | High, provider ledger match |
| Unknown final outcome | 18 attempts | High về count UNKNOWN; outcome chưa biết |
| Duplicate captures | Không phát hiện trong 132 matched operations | Chỉ giới hạn subset đã reconcile |
| Realized financial loss | Chưa xác định | Finance/business review cần thiết |
| Impact duration | 32 phút request impact window | High theo gateway timestamps; possible onset trước T0 cần xem xét |
| Detection delay | 8 phút từ T0 tới T_detect | High theo timeline |
| Mitigation effective | 09:32 ICT | Đã xác minh worker state |
| Request service recovered | 09:45 ICT | Không đóng phần reconciliation UNKNOWN |

### 12.6. Uncertainty register của case

| Unknown | Số lượng/phạm vi | Owner | Bằng chứng tiếp theo | Ảnh hưởng |
| --- | --- | --- | --- | --- |
| Final provider outcome | 18 attempts | Payment Operations | Provider settlement/reference lookup | Chưa đóng payment correctness |
| Unique people | Chưa xác định từ account keys | Data/Privacy owner | Identity mapping theo policy | Không công bố people count |
| Lost orders/revenue | Chưa xác định | Business/Finance | Order lifecycle và finance review | Không ghi realized loss |
| Possible earlier onset | Trước 09:00 chưa loại trừ | SRE/Observability | Historical gateway/trace coverage | Có thể điều chỉnh duration |
| Region B no-impact | Chưa có đủ chứng cứ cho mọi cohort | Regional service owner | Region-specific telemetry | Chỉ nói chưa ghi nhận cùng pattern |

### 12.7. Kết luận đúng phạm vi

Một báo cáo có thể viết:

“Trong impact window 09:00–09:32 ICT tại payment API region A, gateway ghi nhận 1.260/18.000 attempts failed/timeout (7,0%), so với baseline failure rate 0,2%; ước tính 1.224 attempts vượt mức nền. Có 820 unique customer accounts với ít nhất một affected attempt. Provider reconciliation xác nhận 1.110 attempts không capture và 132 captures có confirmation trễ; 18 outcomes vẫn UNKNOWN lúc 11:00 ICT. Chưa phát hiện duplicate trong 132 operations đã đối chiếu. Chưa xác định unique people hoặc realized revenue loss. Request-level service được IC xác nhận phục hồi lúc 09:45; payment reconciliation tiếp tục có owner.”

Đoạn này đưa ra số liệu, đơn vị, scope, time window, baseline, outcome và unknown. Nó không khẳng định 1.260 khách hàng, 1.260 giao dịch mất tiền hoặc toàn bộ hệ thống bị ảnh hưởng.

## 13. Truy vấn và phép tính minh họa

Các truy vấn là pseudocode. Xác minh schema, semantics, permissions, retention và query cost trước khi dùng. Không chạy full scan trên primary database đang suy giảm.

### 13.1. Gateway attempts theo impact window

```sql
-- PostgreSQL-like pseudocode; use a bounded partition/time range.
SELECT
    region,
    route,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE outcome IN ('FAILED', 'TIMEOUT')
    ) AS failed_or_timeout_attempts
FROM gateway_request_facts
WHERE event_time >= :impact_start
  AND event_time < :impact_end
  AND service = :service
  AND route = :route
  AND is_eligible = TRUE
GROUP BY region, route;
```

Query này đếm attempts. Không diễn giải thành unique customers hoặc logical operations.

### 13.2. Unique account keys trong affected cohort

```sql
-- Pseudonymous key only; access-controlled analytical dataset.
SELECT
    COUNT(DISTINCT pseudonymous_account_key) AS affected_accounts
FROM gateway_request_facts
WHERE event_time >= :impact_start
  AND event_time < :impact_end
  AND service = :service
  AND outcome IN ('FAILED', 'TIMEOUT')
  AND pseudonymous_account_key IS NOT NULL;
```

Ghi số records không có account key và coverage. DISTINCT account key không đồng nghĩa unique people.

### 13.3. Logical operation outcomes

```sql
SELECT
    final_disposition,
    COUNT(DISTINCT logical_operation_id) AS logical_operations
FROM payment_reconciliation_snapshot
WHERE snapshot_at = :snapshot_at
  AND impact_window_id = :window_id
GROUP BY final_disposition;
```

Dùng snapshot cố định và final disposition từ nguồn có thẩm quyền. Không cộng số attempts từ gateway với số operations từ ledger.

### 13.4. Excess impact calculation

```text
eligible_units = 18000
actual_failed = 1260
baseline_failure_rate = 0.002
expected_failed = eligible_units * baseline_failure_rate
excess_failed = max(0, actual_failed - expected_failed)
```

### 13.5. PromQL request failure ratio

```promql
sum by (service, region, route) (
  increase(payment_attempts_failed_or_timeout_total[32m])
)
/
clamp_min(
  sum by (service, region, route) (
    increase(payment_attempts_total[32m])
  ),
  1
)
```

Hai counter phải cùng cohort, semantics, retention và time window. Counter reset, missing series và scrape lag cần được kiểm tra.

### 13.6. PromQL duration/latency context

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region, route) (
    rate(payment_request_duration_seconds_bucket[5m])
  )
)
```

Đọc cùng request count và SLI. p99 không tự cho biết số người hoặc operation bị ảnh hưởng.

### 13.7. Unknown outcomes

```sql
SELECT
    COUNT(*) AS unknown_operations,
    MIN(last_checked_at) AS oldest_check,
    MAX(last_checked_at) AS latest_check
FROM payment_operation_ledger
WHERE impact_window_id = :window_id
  AND final_disposition = 'UNKNOWN';
```

Dùng để theo dõi backlog reconciliation; không biến UNKNOWN thành failure khi quá thời hạn mà không có bằng chứng.

## 14. Mẫu báo cáo impact assessment

### 14.1. Mẫu Markdown

```text
Incident ID / service / severity:
Report version / snapshot time / owner:

IMPACT WINDOW
- Earliest confirmed onset:
- Possible earlier onset:
- Last confirmed impact:
- Service recovery time:
- Reconciliation completion time:

SCOPE
- Services / journeys / routes:
- Regions / versions / cohorts:
- Included / excluded populations:
- Coverage gaps:

DIRECT IMPACT
- Eligible requests / attempts:
- Failed / timeout / delayed:
- Logical operations:
- Unique accounts / sessions (identity basis):
- SLI actual vs baseline:
- Excess impact estimate:

BUSINESS / DATA IMPACT
- Confirmed successes / failures:
- Delayed outcomes:
- Unknown / pending:
- Data correctness / duplicate / mismatch:
- Backlog and deadline impact:

FINANCIAL / SECURITY
- Confirmed amount by disposition/currency:
- Amount under reconciliation:
- Realized loss (finance-confirmed only):
- Security/privacy scope and owner:

METHODOLOGY
- Primary sources and cross-checks:
- Join/dedup keys:
- Baseline/counterfactual:
- Query/version and exclusions:
- Confidence and assumptions:

UNCERTAINTY REGISTER
- Unknown / count / bounds:
- Owner / evidence needed:
- Next review timestamp:
- Decision or notification impact:

CONCLUSION
- Confirmed impact:
- Estimated impact:
- Not yet determinable:
- Residual owners and deadlines:
```

### 14.2. Mẫu uncertainty register

```text
Unknown ID:
Question:
Affected scope / count / unit:
Why unknown:
Minimum confirmed impact:
Maximum plausible impact:
Confidence and assumptions:
Evidence needed / source owner:
Next review date-time-timezone:
Decision affected:
Final disposition / evidence:
```

### 14.3. Mẫu YAML cho impact snapshot

Mẫu phục vụ đào tạo, không phải schema production:

```yaml
incident_id: "INC-EXAMPLE"
purpose: "TRAINING_ONLY"
snapshot:
  version: 1
  captured_at: "2026-04-12T11:00:00+07:00"
  event_time_start: "2026-04-12T09:00:00+07:00"
  event_time_end: "2026-04-12T09:32:00+07:00"
scope:
  service: "payment-api"
  region: "region-a"
  route: "payment-authorization"
  cohort: "eligible-payment-attempts"
units:
  request_attempts: 18000
  failed_or_timeout_attempts: 1260
  unique_accounts: 820
  confirmed_not_captured: 1110
  captured_with_delayed_confirmation: 132
  unknown_outcomes: 18
baseline:
  failure_rate: 0.002
  expected_failures: 36
  excess_failed_attempts_estimate: 1224
sources:
  attempts: "gateway request facts"
  final_payment_state: "provider ledger + local operation ledger"
  account_dedup: "approved pseudonymous identity mapping"
uncertainty:
  - id: "U-01"
    question: "Final provider outcome for unresolved attempts"
    count: 18
    unit: "attempts"
    owner: "Payment Operations"
    next_review: "2026-04-12T12:00:00+07:00"
confidence:
  attempts: "high"
  excess_estimate: "medium"
  unique_people: "unknown"
  realized_financial_loss: "unknown"
```

## 15. Truyền thông impact mà không tạo kết luận sai

### 15.1. Mẫu cập nhật ngắn

> Trong impact window đã xác minh, gateway ghi nhận <count>/<denominator> attempts bị failed/timeout tại <scope>. Số unique accounts đã deduplicate là <count> theo <identity basis>. Provider/ledger đã xác nhận <count> outcomes; <count> còn UNKNOWN và đang được đối soát. Ước tính excess impact so với baseline là <count/range> theo phương pháp <method>. Chưa thể kết luận <unknown>. Owner tiếp tục cập nhật lúc <timestamp/timezone>.

### 15.2. Dùng từ ngữ theo mức độ chắc chắn

- **Đã xác nhận:** có nguồn có thẩm quyền và scope rõ.
- **Ước tính:** có phương pháp và assumptions được ghi.
- **Ít nhất:** lower bound đã được xác minh, tổng có thể lớn hơn.
- **Tối đa có thể:** upper bound theo tập unresolved đủ điều kiện.
- **Chưa xác định:** chưa có phương pháp/bằng chứng đủ tin cậy.
- **Không phát hiện trong scope:** đã kiểm tra một phạm vi cụ thể, không khẳng định toàn hệ thống.

Tránh “chính xác”, “toàn bộ”, “không có ai”, “mất toàn bộ doanh thu” nếu evidence không hỗ trợ.

### 15.3. Khi số liệu thay đổi

Khi late data hoặc reconciliation thay đổi kết quả:
1. Tạo report version mới.
2. Ghi snapshot time và event-time range.
3. Nêu metric nào thay đổi, giá trị cũ/mới và lý do.
4. Cập nhật uncertainty register.
5. Nêu tác động tới severity, customer communication hoặc remediation.
6. Giữ bản cũ để audit; không ghi đè lịch sử.

## 16. Postmortem không đổ lỗi và cải tiến

### 16.1. Câu hỏi hồi cứu

- Impact window được xác định từ event evidence hay chỉ từ alert time?
- Có phân biệt T_effective, T_recovered và T_reconcile?
- Attempts, logical operations, transactions và unique accounts có bị nhầm?
- Retry/dedup có làm đếm trùng?
- Baseline có tương đương về route, giờ, cohort và traffic mix?
- SLI denominator và outcome maturity có đúng?
- Provider/ledger reconciliation có bao phủ toàn bộ scope?
- Late-arriving events có làm thay đổi kết quả?
- Unknowns có owner, bounds và next review?
- Có kết luận “không bị ảnh hưởng” từ nguồn thiếu coverage?
- Financial exposure có bị gọi nhầm là realized loss?
- Security/privacy scope có được đánh giá bởi owner phù hợp?
- Report có query version, snapshot và assumptions để tái lập?
- Những số liệu nào đã ảnh hưởng tới severity/decision nhưng sau đó phải sửa?

Không kết luận “không có đủ dashboard” như nguyên nhân duy nhất. Hãy xác định identity, data contracts, observability coverage, retention, ownership và quy trình reconciliation nào khiến impact không thể định lượng.

### 16.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Attempts bị báo thành customers | Metric naming và unit glossary | Tabletop có retry nhiều lần |
| Không có stable operation ID | Propagate logical operation ID | Fault injection và dedup test |
| Provider outcomes đến muộn | Reconciliation workflow và owner | Simulate lost response |
| Baseline không tương đương | Baseline cohort registry | Replay lịch sử cùng time-of-day |
| Event time/ingest time nhầm | Lưu cả hai timestamps và watermark | Test late event |
| Unknown không có owner | Uncertainty register bắt buộc | Audit report sau game day |
| Financial exposure gọi là loss | Finance classification review | Tabletop settlement pending |
| Query không tái lập | Version query/snapshot/filter | Re-run snapshot comparison |
| PII trong report rộng | Aggregate/pseudonymized reporting | Privacy review |
| Coverage gap bị hiểu là zero | Coverage/freshness status | Disable exporter test |

### 16.3. Game day định lượng impact

Trong staging/tabletop:
1. Tạo một incident có retries, duplicate delivery và late events.
2. Cung cấp gateway attempts, application logs và provider ledger có trạng thái khác nhau.
3. Yêu cầu đội chốt impact window và phân biệt T0/T_detect/T_effective.
4. Tạo nhiều attempts cho cùng logical operation.
5. Yêu cầu tính attempts, operations và unique accounts riêng.
6. Giấu một phần provider outcomes để tạo UNKNOWN.
7. Thêm baseline traffic có cùng giờ nhưng khác traffic mix; yêu cầu chọn baseline phù hợp.
8. Tạo data mismatch và delayed settlement.
9. Yêu cầu lập uncertainty register, bounds và owner.
10. Gửi thêm late-arriving data; yêu cầu tạo report revision.
11. Review privacy/financial wording.
12. Viết postmortem về chất lượng dữ liệu và quyết định.

Không dùng dữ liệu production nhạy cảm hoặc tạo financial side effect thật trong game day nếu chưa có authorization và môi trường được duyệt.

## 17. Checklist impact assessment

- [ ] Incident ID, service, route, region và cohort đã xác định.
- [ ] Impact window dựa trên event evidence; possible earlier onset được ghi.
- [ ] T_detect, T_effective, T_recovered và T_reconcile tách riêng.
- [ ] Request, attempt, operation, transaction, account và person không bị nhầm.
- [ ] Retry/duplicate delivery có quy tắc dedup.
- [ ] Mỗi metric có unit, scope, time range, numerator và denominator.
- [ ] Baseline cùng semantics, cohort, giờ và traffic mix.
- [ ] Actual, expected, excess và uncertainty được phân biệt.
- [ ] Direct, indirect, delayed, correctness, financial và security impacts được xem xét.
- [ ] Source of truth và cross-check source được ghi.
- [ ] Coverage, freshness, sampling, retention và late data được kiểm tra.
- [ ] Unmatched/conflicting records được giữ riêng.
- [ ] CONFIRMED, DELAYED, UNKNOWN và PENDING không bị gộp.
- [ ] Bounds/minimum/maximum và confidence có giải thích.
- [ ] Financial exposure không bị gọi là realized loss.
- [ ] Unique accounts không bị diễn giải thành unique people.
- [ ] Unknown có owner, evidence needed và next review.
- [ ] Snapshot/query version và exclusions có thể tái lập.
- [ ] Privacy/security access được kiểm soát.
- [ ] Report revision giữ lịch sử và nêu delta.
- [ ] Residual được bàn giao cho owner và deadline.

## 18. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Attempts vs customers.** Gateway ghi 1.000 attempts nhưng chưa có identity mapping. Có thể báo 1.000 khách hàng?

**Gợi ý:** Không. Chỉ báo 1.000 attempts. Unique accounts/people là UNKNOWN cho tới khi có phương pháp dedup phù hợp.

**Bài 2 – Baseline expected failures.** Có 10.000 attempts và baseline failure rate 0,5%. Expected failures là bao nhiêu?

**Gợi ý:** 10.000 × 0,005 = **50 attempts**.

**Bài 3 – Excess impact.** Actual failures là 700, expected failures là 50. Excess estimate?

**Gợi ý:** 700 − 50 = **650 attempts**, ước lượng theo baseline chứ không phải causal proof cho từng request.

**Bài 4 – Percentage points.** Baseline SLI 99,8%, incident SLI 93,0%. Degradation là bao nhiêu percentage points?

**Gợi ý:** 99,8 − 93,0 = **6,8 percentage points**.

**Bài 5 – Failure-rate multiple.** Baseline failure rate 0,2%, incident 7%. Tỷ lệ tăng gấp bao nhiêu?

**Gợi ý:** 7/0,2 = **35 lần**.

**Bài 6 – Timeout sau side effect.** Có 150 timeout; provider ledger xác nhận 132 captures, 18 chưa rõ. Có thể báo 150 failed payments?

**Gợi ý:** Không. Báo 132 captured with delayed confirmation, 18 UNKNOWN; không suy outcome từ timeout.

**Bài 7 – Dedup.** Một logical operation có bốn retry attempts. Khi đếm request impact và operation impact thì sao?

**Gợi ý:** Có thể là bốn attempts nhưng một logical operation. Báo hai đơn vị riêng.

**Bài 8 – Unique accounts.** 1.260 affected attempts được deduplicate thành 820 account keys. Có thể nói 820 người?

**Gợi ý:** Chỉ nói 820 unique accounts theo pseudonymous key. Không đồng nhất accounts với people.

**Bài 9 – Impact window.** Alert lúc 09:08 nhưng gateway có event đầu tiên lúc 09:00. T0 là lúc nào?

**Gợi ý:** 09:00 theo evidence; T_detect là 09:08. Ghi possible earlier onset nếu coverage trước 09:00 không đầy đủ.

**Bài 10 – Mitigation time.** Lệnh mitigation chạy 09:24, worker hội tụ 09:32. Mốc effective?

**Gợi ý:** 09:32. T_apply và T_effective phải tách.

**Bài 11 – Service recovery vs reconciliation.** Service phục hồi 09:45 nhưng 18 outcomes còn UNKNOWN tới 11:00. Incident report ghi gì?

**Gợi ý:** Request-level service recovered 09:45; reconciliation residual còn 18 UNKNOWN tại 11:00 với owner và next review.

**Bài 12 – No data.** Query trả zero records vì exporter ngừng gửi. Có thể kết luận zero impact?

**Gợi ý:** Không. Kiểm tra coverage/heartbeat/freshness; trạng thái MISSING, không phải zero.

**Bài 13 – Late events.** Event xảy ra 09:10 nhưng ingest lúc 10:00. Dùng timestamp nào để gán vào impact window?

**Gợi ý:** Event time nếu semantics đáng tin; ghi ingest lag và watermark để giải thích thời điểm dữ liệu xuất hiện.

**Bài 14 – Duplicate sources.** Cùng một timeout xuất hiện ở gateway, app log và broker. Có cộng ba records thành ba affected requests?

**Gợi ý:** Không. Join/dedup bằng request/operation identity; chọn source of truth cho từng unit.

**Bài 15 – Financial exposure.** 18 payment operations UNKNOWN có tổng amount 5.000 đơn vị tiền. Có thể ghi realized loss 5.000?

**Gợi ý:** Không. Ghi amount under reconciliation/exposure; chỉ finance owner xác nhận realized loss sau đối soát.

**Bài 16 – Baseline không tương đương.** So incident peak với baseline ban đêm có hợp lệ?

**Gợi ý:** Không. Chọn cùng giờ/traffic mix/route/region hoặc dùng counterfactual có phương pháp và caveat.

**Bài 17 – Unique users từ sample.** Sample có 100 accounts, muốn suy rộng population nhưng sample chỉ gồm người gửi support ticket. Có thể extrapolate?

**Gợi ý:** Không nếu sample selection bias không được xử lý. Báo sample observed và population estimate UNKNOWN hoặc dùng phương pháp đại diện khác.

**Bài 18 – Unknown bounds.** Có 132 confirmed captures và 18 UNKNOWN. Có thể nói confirmed captures là 132 và tối đa 150 trong tập timeout?

**Gợi ý:** Có thể nêu bound cho capture count trong tập 150 là ít nhất 132 và tối đa 150 nếu 18 UNKNOWN đều có thể đã capture; ghi assumption, không gọi upper bound là actual.

**Bài 19 – SLI denominator.** 16.740 successful responses trên 18.000 attempts. Request-level success rate?

**Gợi ý:** 16.740/18.000 = **93,0%**.

**Bài 20 – Financial currency.** Có amount USD và VND. Có thể cộng trực tiếp?

**Gợi ý:** Không. Giữ theo currency hoặc dùng FX method, timestamp và owner-approved rate.

**Bài 21 – Data correctness.** Error rate thấp nhưng ledger mismatch tăng. Có thể kết luận impact nhỏ?

**Gợi ý:** Không. Correctness impact độc lập với availability; xác định operations/data scope và ưu tiên reconciliation.

**Bài 22 – Report revision.** Late data làm 18 UNKNOWN giảm còn 5. Cập nhật ra sao?

**Gợi ý:** Tạo version mới, ghi snapshot time, 13 records đã disposition, 5 còn UNKNOWN, evidence và ảnh hưởng tới kết luận; giữ report cũ.

**Bài 23 – Confidence.** Count 1.260 có nguồn gateway đầy đủ; excess 1.224 phụ thuộc baseline. Hai confidence có giống nhau?

**Gợi ý:** Không. Actual gateway count có thể high confidence; excess estimate có confidence thấp hơn do assumptions baseline.

**Bài 24 – Viết impact summary.** Hãy tóm tắt case payment trong 2–3 câu mà không biến attempts thành customers.

**Gợi ý:** “Trong impact window 09:00–09:32 ICT tại payment API region A, gateway ghi nhận 1.260/18.000 attempts failed/timeout (7,0%), ước tính 1.224 vượt mức nền 0,2%. Có 820 unique accounts với ít nhất một affected attempt; provider reconciliation xác nhận 1.110 attempts không capture, 132 captures có confirmation trễ và 18 outcomes còn UNKNOWN lúc 11:00. Request service được xác nhận phục hồi lúc 09:45, trong khi payment reconciliation tiếp tục với owner riêng.”

---

**Ghi nhớ:** **Định lượng tác động và ghi rõ phần chưa thể xác định** cần giữ đúng đơn vị, scope, thời gian, denominator và nguồn. Tách attempts khỏi operations, transactions và unique accounts; actual impact khỏi excess estimate; service recovery khỏi reconciliation completion; financial exposure khỏi realized loss. Ghi CONFIRMED, DELAYED, UNKNOWN và PENDING riêng, đặt bounds khi có thể, và giao mỗi unknown cho owner có bằng chứng cần thu thập cùng thời điểm review. Một báo cáo tốt không che lấp khoảng trống dữ liệu: nó chỉ rõ điều đã biết, điều ước lượng, điều chưa biết và cách tiếp tục xác minh.

