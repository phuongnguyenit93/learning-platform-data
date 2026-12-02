# Liên hệ ngưỡng triển khai với SLO, ngân sách lỗi và mức chấp nhận rủi ro

> **Chương:** Quan sát và phân tích  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** chuyển SLI/SLO, error budget và burn rate thành điều kiện promotion, pause hoặc rollback; so sánh release candidate với phiên bản ổn định; chọn ngưỡng theo mức độ rủi ro, blast radius, chất lượng dữ liệu và khả năng phục hồi trong Recreate, Rolling Update, Blue-Green và Canary.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt SLI, SLO, SLA và error budget; xác định chỉ số nào phù hợp làm release gate.
2. Tính error budget, mức tiêu thụ ngân sách và burn rate từ dữ liệu quan sát.
3. Kết hợp ngưỡng tuyệt đối theo SLO với ngưỡng regression so với Stable.
4. Chọn cửa sổ quan sát, số mẫu và mức độ tin cậy phù hợp với traffic.
5. Xây dựng promotion gate gồm hard gate, soft gate và kết quả INCONCLUSIVE.
6. Điều chỉnh ngưỡng theo rủi ro thay đổi, phạm vi ảnh hưởng và khả năng rollback.
7. Đưa ra quyết định tiếp tục, giữ, dừng hoặc rollback dựa trên metric kỹ thuật và nghiệp vụ.
8. Ghi nhận việc chấp nhận rủi ro có giới hạn, người phê duyệt và thời điểm hết hiệu lực.

## 2. Vì sao ngưỡng triển khai cần gắn với SLO?

Một bản phát hành có thể deploy thành công nhưng làm dịch vụ kém tin cậy hơn. Pod có thể Ready, smoke test có thể PASS, nhưng tỷ lệ lỗi, latency hoặc giao dịch thất bại vẫn tăng khi traffic thật đi qua.

Ngưỡng triển khai là điều kiện đo được để quyết định có tiếp tục mở rộng bản phát hành hay không. Nếu ngưỡng chỉ dựa trên cảm giác như “dashboard vẫn xanh” hoặc một con số cố định không gắn với chất lượng dịch vụ, đội vận hành khó giải thích tại sao release được promotion hoặc bị dừng.

SLO (Service Level Objective) cung cấp mục tiêu tin cậy mà dịch vụ cần duy trì. Ngưỡng triển khai nên giúp bảo vệ mục tiêu đó trong khi vẫn cho phép đội phát hành thay đổi phần mềm với tốc độ phù hợp.

Ví dụ:

- SLO availability 99,9% trong cửa sổ 30 ngày.
- SLO latency: 95% request đủ điều kiện hoàn thành dưới 300 ms.
- SLO xử lý đơn: 99,95% giao dịch hợp lệ hoàn tất mà không có lỗi hệ thống.
- Hard invariant: không được tạo giao dịch thanh toán trùng hoặc ghi sai số tiền.

Một release gate cần trả lời: phiên bản mới có làm dịch vụ tiến gần hơn tới vi phạm SLO không; regression có tập trung ở một nhóm người dùng hay một endpoint không; và mức rủi ro còn lại có thể chấp nhận trong giai đoạn rollout không?

## 3. Phân biệt SLI, SLO, SLA và Error Budget

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| SLI (Service Level Indicator) | Chỉ số đo trải nghiệm hoặc độ tin cậy thực tế | Tỷ lệ request thành công, p95 latency |
| SLO (Service Level Objective) | Mục tiêu cho SLI trong một cửa sổ | 99,9% request thành công trong 30 ngày |
| SLA (Service Level Agreement) | Cam kết dịch vụ với khách hàng, có thể kèm điều khoản/biện pháp khắc phục | Cam kết availability trong hợp đồng |
| Error budget | Phần lỗi hoặc thời gian gián đoạn được phép theo SLO | 0,1% request lỗi nếu SLO success là 99,9% |
| Burn rate | Tốc độ tiêu thụ error budget so với tốc độ cho phép | Burn rate 4x nghĩa là đang tiêu ngân sách nhanh gấp bốn lần tốc độ chuẩn |

SLO thường là mục tiêu nội bộ để điều hành độ tin cậy. SLA có thể dùng cùng hoặc khác SLI/SLO và có phạm vi pháp lý/thương mại riêng. Không mặc định SLO bằng SLA.

### 3.1. Chọn SLI có denominator rõ ràng

Tỷ lệ thành công chỉ có ý nghĩa khi xác định rõ tổng số sự kiện đủ điều kiện (eligible events).

```text
SLI_success = good_requests / eligible_requests

error_ratio = bad_requests / eligible_requests

SLI_success = 1 - error_ratio
```

Cần định nghĩa:

- Request nào được tính vào mẫu số.
- Lỗi nào được xem là lỗi dịch vụ.
- Request bị hủy bởi client có được tính hay không.
- Health check, synthetic probe và traffic nội bộ được xử lý ra sao.
- Retry có được tính từng attempt hay theo một logical operation.
- Request bị timeout ở Gateway nhưng backend vẫn xử lý có được xem là lỗi không.

Không loại request lỗi khỏi denominator chỉ để làm đẹp SLI. Nếu loại client error hoặc request không hợp lệ, phải định nghĩa trước và nhất quán giữa Stable và Candidate.

### 3.2. SLI cần bao phủ nhiều khía cạnh

Một release có thể giữ availability nhưng làm latency xấu đi hoặc làm nghiệp vụ sai. Nên có các SLI phù hợp:

| Nhóm | SLI tham khảo | Rủi ro được phát hiện |
|---|---|---|
| Availability | Tỷ lệ request thành công | 5xx, timeout, service unavailable |
| Latency | Tỷ lệ request dưới ngưỡng hoặc percentile | Request chậm, tail latency |
| Correctness | Tỷ lệ kết quả đúng theo invariant | Sai giá, sai trạng thái, kết quả tính toán lệch |
| Durability | Tỷ lệ dữ liệu đã xác nhận nhưng vẫn tồn tại/đọc được | Mất hoặc hỏng dữ liệu |
| Freshness | Độ trễ dữ liệu/replication | Dữ liệu stale, event xử lý chậm |
| Queue processing | Tỷ lệ job hoàn thành đúng hạn | Backlog, retry, dead-letter |
| Business outcome | Tỷ lệ thanh toán/đơn hàng hoàn tất hợp lệ | Regression nghiệp vụ dù API vẫn trả 200 |

Không cần biến mọi metric thành SLO. Chọn một số chỉ số phản ánh trải nghiệm và mục tiêu dịch vụ; các metric chẩn đoán khác hỗ trợ giải thích nguyên nhân.

## 4. Tính Error Budget

Error budget là phần không đạt SLO mà dịch vụ có thể tiêu thụ trong cửa sổ SLO.

```text
error_budget_ratio = 1 - SLO_target

allowed_bad_events =
  eligible_events × error_budget_ratio

budget_consumed =
  observed_bad_events / allowed_bad_events

budget_remaining =
  max(0, 1 - budget_consumed)
```

### 4.1. Ví dụ SLO theo request

Giả sử dịch vụ có SLO 99,9% request thành công trong 30 ngày.

- Error budget ratio = 1 - 0,999 = 0,001 = 0,1%.
- Trong 1.000.000 request đủ điều kiện, ngân sách lỗi là 1.000 request.
- Nếu đã có 400 request lỗi, dịch vụ đã tiêu thụ 40% ngân sách.
- Còn 600 request lỗi trong cửa sổ tương ứng trước khi vượt SLO.

Con số ngân sách phải tính trên cùng định nghĩa eligible request và cùng cửa sổ. Nếu SLO theo transaction, không thay bằng số HTTP attempt.

### 4.2. Ví dụ SLO theo thời gian

Với SLO availability 99,9% trong cửa sổ 30 ngày:

```text
30 ngày = 43.200 phút

downtime_budget =
  43.200 × (1 - 0,999)
  = 43,2 phút
```

Đây là cách diễn giải cho SLO theo thời gian. Với SLO dựa trên request, traffic cao/thấp theo thời gian làm mức downtime tương đương khác đi; không đổi qua lại giữa time-based và request-based nếu chưa xác định mô hình đo.

### 4.3. Error budget còn lại không phải giấy phép gây lỗi

Error budget là công cụ cân bằng tốc độ phát hành và độ tin cậy. Ngân sách còn nhiều không có nghĩa có thể chấp nhận lỗi dữ liệu, bảo mật hoặc sai giao dịch. Một hard invariant có thể yêu cầu dừng ngay cả khi SLO availability vẫn đạt.

Ngược lại, khi budget gần cạn hoặc đã cạn, đội có thể giảm tốc độ thay đổi rủi ro cao, ưu tiên cải thiện độ tin cậy và chỉ thực hiện thay đổi khẩn cấp có kiểm soát theo chính sách.

## 5. Burn Rate: tốc độ tiêu thụ Error Budget

Burn rate cho biết tỷ lệ lỗi quan sát được đang tiêu thụ ngân sách nhanh hay chậm so với mục tiêu.

```text
burn_rate = observed_error_ratio / allowed_error_ratio

allowed_error_ratio = 1 - SLO_target
```

Ví dụ SLO 99,9% có error ratio cho phép 0,1%. Nếu trong cửa sổ ngắn, error ratio quan sát là 0,5%:

```text
burn_rate = 0,5% / 0,1% = 5x
```

Nếu mức burn 5x kéo dài liên tục, ngân sách sẽ cạn nhanh gấp năm lần tốc độ chuẩn. Burn rate là tỷ lệ tốc độ tiêu thụ, không phải số phần trăm budget đã dùng.

### 5.1. Vì sao cần nhiều cửa sổ thời gian?

Cửa sổ rất ngắn phát hiện sự cố nhanh nhưng dễ nhiễu khi traffic ít. Cửa sổ dài ổn định hơn nhưng có thể phát hiện regression chậm.

Một chính sách quan sát có thể kết hợp:

- Cửa sổ ngắn để phát hiện lỗi đột ngột sau khi tăng traffic.
- Cửa sổ trung bình để xác nhận xu hướng.
- Cửa sổ dài để hiểu tác động lên SLO và error budget tổng thể.

Ví dụ, một cảnh báo có thể yêu cầu burn rate cao đồng thời xuất hiện ở cửa sổ 5 phút và 1 giờ. Một cảnh báo khác theo dõi burn rate thấp hơn nhưng kéo dài qua vài giờ. Thời lượng và ngưỡng cụ thể phải được hiệu chỉnh theo traffic, SLO window và tốc độ phản ứng cần thiết.

### 5.2. Không dùng burn rate một mình để rollback

Burn rate cao có thể do:

- Release candidate gây regression.
- Dependency dùng chung bị lỗi.
- Traffic mix thay đổi.
- Sự cố vùng hoặc nhà cung cấp.
- Metric pipeline bị trễ hoặc sai.
- Một nhóm tenant/endpoint có lỗi nhưng phần còn lại bình thường.

Để gắn lỗi với release, cần so sánh Stable và Candidate trong cùng thời gian, phân tầng theo endpoint/region/tenant tier và đối chiếu log/trace/deployment event.

### 5.3. Burn rate trong release gate

Có thể đặt quy tắc:

- Nếu burn rate Candidate vượt hard threshold trong cửa sổ đủ mẫu, dừng tăng traffic.
- Nếu burn rate cao đồng thời Stable cũng cao, điều tra shared dependency trước khi quy lỗi cho release.
- Nếu burn rate tăng chỉ ở Candidate và bắt đầu sau khi tăng weight, ưu tiên pause/abort Canary.
- Nếu burn rate thấp nhưng correctness invariant bị vi phạm, vẫn dừng release.

## 6. Hai lớp ngưỡng: SLO tuyệt đối và Regression tương đối

Một release gate tốt thường cần ít nhất hai góc nhìn:

1. **Absolute threshold:** dịch vụ có còn nằm trong giới hạn SLO hoặc hard limit không?
2. **Relative threshold:** Candidate có tệ hơn Stable đáng kể không?

Chỉ dùng SLO tuyệt đối có thể bỏ sót regression. Ví dụ Stable có error ratio 0,02%, Candidate tăng lên 0,08%; cả hai vẫn thấp hơn error budget ratio 0,1%, nhưng Candidate đã xấu hơn bốn lần.

Chỉ dùng so sánh tương đối cũng có thể gây hiểu nhầm nếu cả Stable và Candidate cùng đang lỗi cao do dependency chung. Khi đó cả hai có thể giống nhau nhưng đều vi phạm SLO.

| Điều kiện | Cách hiểu | Hành động gợi ý |
|---|---|---|
| Candidate đạt SLO và không regression đáng kể | Có bằng chứng tốt | Có thể promotion nếu các gate khác đạt |
| Candidate đạt SLO nhưng tệ hơn Stable rõ rệt | Có regression dù chưa vượt SLO | Giữ hoặc giới hạn rollout, điều tra |
| Candidate vi phạm SLO, Stable đạt | Regression có khả năng gắn với release | Abort/rollback Candidate |
| Cả Candidate và Stable vi phạm SLO | Có thể là sự cố chung | Dừng promotion, điều tra dependency/traffic |
| Dữ liệu Candidate quá ít hoặc telemetry không đầy đủ | Chưa đủ bằng chứng | INCONCLUSIVE, không promotion tự động |

### 6.1. So sánh cùng điều kiện

Candidate và Stable nên được so sánh:

- Cùng cửa sổ thời gian.
- Cùng endpoint hoặc loại transaction.
- Cùng region/zone nếu có thể.
- Cùng nhóm plan/tenant tier hoặc client version.
- Cùng định nghĩa request đủ điều kiện.
- Cùng cách xử lý retry và timeout.

Nếu Candidate chỉ nhận request nhẹ trong khi Stable nhận phần lớn request thanh toán phức tạp, so sánh tổng error rate sẽ không công bằng. Cần phân tầng hoặc chuẩn hóa traffic mix.

## 7. Chọn ngưỡng theo rủi ro của thay đổi

Không có một ngưỡng promotion dùng tốt cho mọi release. Một thay đổi giao diện ít side effect và một thay đổi tính tiền không nên có cùng mức chấp nhận rủi ro.

### 7.1. Phân loại rủi ro

| Mức rủi ro | Ví dụ thay đổi | Cách rollout và gate nên cân nhắc |
|---|---|---|
| Thấp | Nội dung, UI không ảnh hưởng dữ liệu | Smoke test, health check, SLO cơ bản |
| Trung bình | API logic, cache, truy vấn hoặc dependency mới | Canary/rolling có so sánh Stable, latency và error budget |
| Cao | Payment, pricing, authorization, schema hoặc event contract | Ring nhỏ, hard business gates, đối soát dữ liệu, approval rõ |
| Rất cao | Thay đổi có thể gây mất dữ liệu, giao dịch sai diện rộng hoặc mất khả năng phục hồi | Cô lập blast radius, diễn tập rollback/recovery, giới hạn promotion nghiêm ngặt và phê duyệt chuyên trách |

Phân loại phải dựa trên tác động và khả năng phục hồi, không chỉ số dòng code hoặc kích thước diff.

### 7.2. Các yếu tố xác định mức rủi ro

Đánh giá ít nhất:

- **Blast radius:** bao nhiêu user, tenant, region hoặc workflow có thể bị ảnh hưởng.
- **Severity:** hậu quả nếu lỗi xảy ra.
- **Likelihood:** khả năng phát sinh lỗi dựa trên độ mới, độ phức tạp và lịch sử.
- **Detectability:** có thể phát hiện nhanh qua metric/test hay không.
- **Reversibility:** có thể rollback code, flag, traffic và dữ liệu an toàn không.
- **Dependency coupling:** có tác động tới database, queue, payment hoặc service dùng chung không.
- **Data compatibility:** phiên bản cũ/mới có cùng đọc/ghi được dữ liệu trong giai đoạn mixed-version không.
- **Exposure duration:** lỗi có thể tồn tại bao lâu trước khi được phát hiện.

Có thể dùng ma trận likelihood × impact để phân loại ban đầu, nhưng cần bổ sung blast radius và reversibility. Một lỗi ít khả năng xảy ra nhưng hậu quả mất dữ liệu nghiêm trọng vẫn cần hard gate.

### 7.3. Ngưỡng chặt hơn cho thay đổi khó rollback

Nếu rollback code dễ và không có migration dữ liệu, có thể cho phép rollout theo từng bước với cửa sổ ngắn hơn khi đủ mẫu. Nếu release ghi dữ liệu theo schema mới mà phiên bản cũ không đọc được, rollback không còn đơn giản; cần gate tương thích dữ liệu trước khi tăng traffic.

Với thay đổi payment/pricing, không dùng error rate HTTP làm tín hiệu duy nhất. Phải có correctness metric như amount mismatch, duplicate transaction, reconciliation difference và payment outcome.

## 8. Thiết kế Promotion Gate

Promotion gate là tập điều kiện quyết định có được tăng tỷ lệ traffic hoặc đưa release vào ring tiếp theo hay không.

### 8.1. Hard gates và soft gates

**Hard gate** là điều kiện bắt buộc. Chỉ một vi phạm đã xác nhận cũng có thể dừng promotion, ví dụ:

- Sai số tiền, giao dịch trùng hoặc mất dữ liệu.
- Vi phạm authorization hoặc lộ dữ liệu giữa tenant.
- Crash loop hoặc readiness fail trên phần lớn replica Candidate.
- Error rate vượt giới hạn hard stop đã định nghĩa.
- Replication lag vượt ngưỡng RPO.
- Không còn khả năng rollback an toàn.

**Soft gate** là tín hiệu cần đánh giá xu hướng hoặc chấp nhận có điều kiện:

- p95 tăng nhẹ nhưng vẫn trong SLO.
- CPU tăng nhưng còn headroom.
- Cache hit ratio giảm tạm thời.
- Một metric phụ dao động trong giới hạn lịch sử.
- Một nhóm traffic ít mẫu chưa đủ kết luận.

Soft gate không có nghĩa bỏ qua. Nó cần ngưỡng cảnh báo, thời gian quan sát và owner chịu trách nhiệm.

### 8.2. Ma trận điều kiện promotion

| Nhóm gate | Điều kiện mẫu | Nếu không đạt |
|---|---|---|
| Workload health | Pod Ready/Available ổn định, restart không tăng bất thường | Giữ rollout, kiểm tra startup/readiness/liveness |
| Availability | Error ratio Candidate trong giới hạn SLO và regression budget | Pause/abort Candidate |
| Latency | p95/p99 không vi phạm SLO và không regression vượt biên | Giữ hoặc giảm traffic |
| Error budget | Burn rate không vượt hard threshold; budget còn theo policy | Hạn chế promotion rủi ro cao |
| Business correctness | Không vi phạm invariant nghiêm trọng | Dừng ngay và xử lý incident |
| Data integrity | Reconciliation/replication trong giới hạn | Không cutover hoặc rollback theo runbook |
| Capacity | CPU, memory, connection, queue còn headroom | Không tăng traffic |
| Observability | Metric/log/trace đầy đủ, phân biệt release/track | INCONCLUSIVE, sửa telemetry |
| Rollback readiness | Stable đủ capacity, artifact/config cũ sẵn có | Không promotion |

### 8.3. Kết quả PASS, FAIL và INCONCLUSIVE

- **PASS:** đủ mẫu, telemetry hợp lệ, hard gate đạt, soft gate nằm trong phạm vi cho phép và owner phê duyệt nếu policy yêu cầu.
- **FAIL:** có hard gate vi phạm hoặc regression xác nhận vượt ngưỡng. Dừng promotion và thực hiện abort/rollback/incident response.
- **INCONCLUSIVE:** chưa đủ mẫu, metric trễ, traffic không đại diện, test runner lỗi hoặc không phân biệt được Candidate với Stable. Giữ nguyên tỷ lệ và thu thập thêm bằng chứng.

INCONCLUSIVE không phải PASS. Không tăng traffic chỉ vì hết thời gian quan sát.

## 9. Chọn cửa sổ quan sát và số mẫu

Một ngưỡng đúng nhưng được tính trên quá ít mẫu có thể tạo quyết định sai. Ngược lại, cửa sổ dài nhưng không phân biệt Candidate/Stable có thể làm chậm phát hiện regression.

### 9.1. Ước tính số request trong Canary

```text
N_candidate =
  total_QPS × candidate_weight × observation_seconds
```

Ví dụ hệ thống nhận 500 request/giây, Canary nhận 5% traffic và quan sát 10 phút:

```text
N_candidate = 500 × 0,05 × 600
            = 15.000 requests
```

Đây là số request kỳ vọng, không bảo đảm 15.000 mẫu độc lập. Nhiều request có thể thuộc cùng user, tenant hoặc transaction; một lỗi theo tenant có thể bị che khuất trong tổng số.

### 9.2. Cần đủ mẫu cho từng SLI

Một Canary có 15.000 request nhưng chỉ có 12 giao dịch thanh toán thì chưa đủ dữ liệu để kết luận payment correctness. Cần đặt minimum sample cho từng loại sự kiện:

- Request đủ điều kiện.
- Giao dịch hoàn tất.
- Job xử lý thành công.
- Tenant/account exposed.
- Luồng ghi dữ liệu quan trọng.

Nếu traffic thấp, kéo dài cửa sổ, dùng synthetic test hoặc kiểm thử có kiểm soát. Không thay mẫu thực tế bằng synthetic data khi SLI đo hành vi người dùng production; hai loại bằng chứng có mục đích khác nhau.

### 9.3. Khoảng tin cậy và độ bất định

Tỷ lệ lỗi quan sát được từ mẫu nhỏ có độ bất định lớn. Ví dụ 1 lỗi trong 100 request là 1%; nhưng 1 lỗi trong 100.000 request là 0,001%. Không nên chỉ so sánh phần trăm mà bỏ qua denominator.

Với tỷ lệ lỗi thấp, có thể dùng confidence interval hoặc mô hình thống kê phù hợp để đánh giá Candidate so với Stable. Khi số mẫu ít, kết quả nên là INCONCLUSIVE. Tránh tự chọn một confidence level hoặc kiểm định sau khi đã nhìn thấy kết quả chỉ để hợp thức hóa promotion.

### 9.4. Không chỉ dùng tổng trung bình

Phân tầng theo:

- Endpoint hoặc transaction type.
- Region/cluster.
- Tenant tier/plan.
- Client version/platform.
- Read path và write path.
- Request đồng bộ và background job.

Một regression nghiêm trọng ở 1% tenant có thể không làm tổng error rate vượt ngưỡng. Theo dõi phân tầng nhưng tránh dùng ID cá nhân làm metric label cardinality cao.

## 10. Ví dụ tính ngưỡng cho Checkout API

**Bối cảnh:** Checkout API có SLO 99,9% request thành công trong 30 ngày. Release v2 thay đổi logic tính khuyến mãi. Canary nhận 10% traffic.

### 10.1. Tính ngân sách

- Allowed error ratio: 0,1%.
- Nếu có 2.000.000 request đủ điều kiện trong cửa sổ SLO, ngân sách lỗi là 2.000 request.
- Đã có 1.200 request lỗi, budget consumed là 60%.
- Budget remaining là 40%.

Đội phát hành cần xem xét mức tiêu thụ này trước khi mở rộng một thay đổi có rủi ro cao.

### 10.2. So sánh Stable và Candidate

Giả sử trong cùng cửa sổ và cùng nhóm request:

| Chỉ số | Stable | Candidate | Đánh giá |
|---|---:|---:|---|
| Error ratio | 0,04% | 0,08% | Candidate cao gấp 2 lần |
| p95 latency | 220 ms | 255 ms | Candidate chậm hơn 35 ms |
| Payment success | 99,96% | 99,95% | Giảm nhẹ, cần đủ mẫu |
| Amount mismatch | 0 | 1 | Hard gate nếu đã xác nhận lỗi |
| CPU trung bình | 48% | 56% | Còn headroom, tiếp tục theo dõi |

Cả hai error ratio đều thấp hơn giới hạn 0,1%, nhưng Candidate có regression tương đối. Nếu policy cho phép regression tối đa theo một biên đã thống nhất, đội có thể giữ Canary và thu thêm mẫu thay vì promotion ngay.

Nếu amount mismatch được xác nhận là do release, đây là hard gate: dừng promotion dù availability và latency vẫn đạt. Không dùng error budget availability để hợp thức hóa lỗi tính tiền.

### 10.3. Ví dụ policy minh họa

Một policy nội bộ có thể quy định:

- Hard stop: bất kỳ amount mismatch đã xác nhận nào do Candidate gây ra.
- Hard stop: Candidate vượt SLO error ratio trong hai cửa sổ liên tiếp có đủ mẫu.
- Pause: Candidate error ratio tăng hơn 1,5 lần Stable nhưng chưa đủ mẫu để kết luận.
- Pause: p95 tăng hơn 10% trong khi baseline ổn định.
- Inconclusive: số giao dịch thanh toán dưới minimum sample.
- Promotion: hard gates đạt, regression trong biên, budget policy cho phép và business owner/SRE phê duyệt.

Các tỷ lệ 1,5 lần và 10% chỉ là ví dụ để minh họa cách viết policy. Ngưỡng production phải dựa trên biến động lịch sử, SLO, noise, traffic và hậu quả nghiệp vụ.

## 11. Ngân sách lỗi và chính sách phát hành

Error budget có thể dùng để điều chỉnh tốc độ thay đổi trong cả chu kỳ SLO, không chỉ trong một lần Canary.

### 11.1. Khi budget còn khỏe

Khi budget còn nhiều và dịch vụ đang ổn định:

- Có thể tiếp tục release theo policy thông thường.
- Vẫn cần hard gates cho correctness, security và data integrity.
- Có thể thử nghiệm thay đổi rủi ro vừa trong ring nhỏ.
- Không bỏ qua regression chỉ vì budget còn lớn.

### 11.2. Khi budget đang tiêu thụ nhanh

Khi burn rate cao:

- Giảm tỷ lệ promotion hoặc tăng thời gian quan sát.
- Dừng các thay đổi không cần thiết có blast radius lớn.
- Ưu tiên điều tra lỗi và cải thiện độ tin cậy.
- Kiểm tra shared dependency và traffic shift.
- Giữ lại release artifact/config đã biết tốt.

### 11.3. Khi budget cạn hoặc vượt SLO

Một chính sách có thể chuyển sang reliability-first:

- Freeze release rủi ro cao.
- Chỉ cho phép hotfix/rollback hoặc thay đổi trực tiếp phục hồi độ tin cậy.
- Yêu cầu approval rõ cho ngoại lệ.
- Theo dõi phục hồi SLO và budget ở cửa sổ tiếp theo.
- Ghi lại nguyên nhân và điều kiện mở lại release thông thường.

Không áp dụng freeze máy móc cho thay đổi khẩn cấp vá lỗ hổng hoặc khôi phục dịch vụ. Ngoại lệ phải có phạm vi, người chịu trách nhiệm, kiểm tra tối thiểu và kế hoạch rollback.

### 11.4. Budget còn lại cần được xem theo nhiều SLO

Một dịch vụ có thể còn availability budget nhưng đã vi phạm latency SLO hoặc correctness invariant. Không gộp tất cả thành một con số tổng. Mỗi SLO có error budget riêng; hard invariant có thể không có budget chấp nhận.

## 12. Liên hệ ngưỡng với chiến lược triển khai

### 12.1. Recreate

Recreate dừng phiên bản cũ trước khi chạy phiên bản mới, nên có khoảng downtime hoặc degraded service. Gate cần nhấn mạnh:

- Backup/restore và tương thích schema.
- Startup/readiness của phiên bản mới.
- Smoke test trước khi mở traffic.
- Thời gian gián đoạn thực tế so với availability budget.
- Kế hoạch phục hồi nếu phiên bản mới không Ready.

Với dịch vụ có SLO availability cao, downtime dự kiến phải được tính vào error budget và được phê duyệt trước.

### 12.2. Rolling Update

Rolling Update trộn phiên bản cũ/mới trong một khoảng thời gian. Gate cần kiểm tra:

- Mixed-version compatibility.
- Error/latency theo version.
- Readiness và capacity trong lúc maxSurge/maxUnavailable.
- Event/schema/API tương thích hai chiều cần thiết.
- Background worker và scheduler không chạy trùng.
- Stable còn đủ capacity nếu phải rollback.

Tổng metric toàn dịch vụ có thể che regression ở Pod mới; phải gắn metric với version/track.

### 12.3. Blue-Green

Blue-Green có hai môi trường và một điểm cutover. Gate cần xác nhận:

- Green health và smoke test qua route riêng.
- Dữ liệu/schema dùng chung tương thích.
- Global routing chuyển đúng.
- Capacity Green đủ nhận traffic dự kiến.
- Có thể route lại Blue trong thời gian rollback.
- Side effect phát sinh sau cutover có thể đối soát.

Không promotion chỉ dựa vào Pod Green Ready; cần bằng chứng end-to-end và traffic manager.

### 12.4. Canary

Canary phù hợp để đo Candidate dưới một phần traffic thật. Gate cần:

- Stable/Candidate có nhãn phân biệt.
- Cùng nhóm request hoặc traffic mix tương đương.
- Minimum sample và observation window.
- Absolute SLO, relative regression và business hard gates.
- Burn rate/impact lên error budget.
- Quy tắc tăng weight, pause, abort và rollback.

Tăng weight theo từng bước; sau mỗi bước mở rộng, bắt đầu cửa sổ đánh giá mới hoặc dùng phương pháp phân tích đã định nghĩa. Không gộp tất cả dữ liệu trước và sau khi tăng weight thành một mẫu không phân biệt.

## 13. Instrumentation: cần đo được release nào gây ra điều gì

Nếu không gắn version và deployment metadata, dashboard khó phân biệt regression của Candidate với sự cố chung.

### 13.1. Metric labels có ích

Có thể phân loại metric theo:

- service.
- environment.
- release_id hoặc version.
- track: stable/canary/blue/green.
- region/cluster.
- endpoint hoặc operation.
- status/outcome.
- tenant tier hoặc cohort label đã được kiểm soát.

Tránh label có cardinality cao như user ID, order ID, request ID hoặc raw tenant ID. Những ID này phù hợp hơn trong trace/log/event có kiểm soát.

### 13.2. Logs và traces

Log/trace nên mang:

- release ID và version.
- trace ID/correlation ID.
- route/track được chọn.
- endpoint/operation.
- error class và dependency.
- region/cluster.
- experiment/flag variant nếu có.

Không ghi token, password, payment data hoặc payload nhạy cảm. Cần sampling đủ để điều tra lỗi hiếm nhưng không làm chi phí telemetry vượt kiểm soát.

### 13.3. Deployment event trên dashboard

Ghi nhận thời điểm:

- Bắt đầu deploy.
- Pod/replica mới Ready.
- Canary weight thay đổi.
- Feature flag bật/tắt.
- Promotion/abort.
- Rollback bắt đầu/kết thúc.
- Config/schema migration áp dụng.

Đặt các event này cạnh metric để xác định thay đổi nào trùng với thời điểm regression.

### 13.4. Ví dụ PromQL minh họa

Giả sử metric request có label service, track và code:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  track="canary",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout-api",
  track="canary"
}[5m]))
```

Truy vấn này ước tính error ratio 5xx của Canary trong cửa sổ 5 phút. Cần kiểm tra metric thực tế có label và semantics đúng; không áp dụng nguyên tên metric cho mọi ứng dụng.

So sánh Stable bằng cách thay track canary thành track stable. Với traffic thấp, dùng cửa sổ dài hơn và đặt minimum sample. Nếu có request timeout không tạo response code, metric phải có cách ghi nhận chúng để không làm error ratio thấp giả tạo.

## 14. Quy trình ra quyết định sau mỗi bước rollout

Một quy trình thực tế:

1. Xác định release ID, Candidate track và tỷ lệ traffic hiện tại.
2. Xác minh telemetry đủ dữ liệu, denominator đúng và không có metric pipeline outage.
3. Kiểm tra hard invariant về correctness, security và data integrity.
4. Đánh giá availability/latency SLI so với SLO tuyệt đối.
5. So sánh Candidate với Stable trong cùng cửa sổ và traffic mix.
6. Kiểm tra burn rate và error budget remaining.
7. Xác nhận sample size và mức bất định.
8. Đánh giá capacity, dependency và rollback readiness.
9. Phân loại PASS, FAIL hoặc INCONCLUSIVE.
10. Ghi quyết định, người phê duyệt và thời điểm đánh giá lại.

### 14.1. Bảng quyết định

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| PASS | Hard gate đạt, đủ mẫu, SLO/regression trong ngưỡng | Promotion theo từng bước |
| FAIL | Hard invariant vi phạm hoặc regression vượt hard threshold | Abort/rollback và incident response |
| INCONCLUSIVE | Thiếu mẫu, telemetry lỗi, traffic lệch hoặc chưa rõ nguyên nhân | Pause, không tăng weight, thu thêm bằng chứng |
| EXCEPTION APPROVED | Có rủi ro đã hiểu, có người chịu trách nhiệm và biện pháp bù | Chỉ tiếp tục trong phạm vi/thời hạn được phê duyệt |

Exception không thay đổi dữ liệu đo. Nó là quyết định quản trị có ghi nhận rằng một rủi ro cụ thể được chấp nhận tạm thời.

## 15. Chấp nhận rủi ro có giới hạn

Không phải mọi release đều có thể đạt mọi metric trong mọi thời điểm. Có thể cần phát hành một hotfix hoặc tiếp tục một thay đổi khi một metric phụ dao động. Việc chấp nhận rủi ro phải có cấu trúc.

Một exception record nên gồm:

- Release ID và thay đổi cụ thể.
- SLI/SLO hoặc gate chưa đạt.
- Mức độ và phạm vi ảnh hưởng đã biết.
- Bằng chứng/giả định còn thiếu.
- Lý do cần tiếp tục.
- Phạm vi traffic/tenant/region được phép.
- Thời hạn hoặc điều kiện tự hết hiệu lực.
- Biện pháp giảm thiểu và giám sát bổ sung.
- Điều kiện rollback/stop.
- Người có thẩm quyền phê duyệt.
- Người trực theo dõi và thời điểm review.

Không chấp nhận ngoại lệ mơ hồ kiểu “tiếp tục vì deadline”. Nếu không xác định được phạm vi, owner, điều kiện dừng và cách phục hồi, chưa có cơ sở để coi rủi ro là được kiểm soát.

### 15.1. Những trường hợp không nên đổi thành soft gate

Một số điều kiện nên giữ hard stop theo policy:

- Giao dịch sai số tiền hoặc tạo side effect trùng đã xác nhận.
- Rò rỉ dữ liệu hoặc vượt quyền giữa tenant.
- Mất dữ liệu đã được xác nhận.
- Vi phạm tính toàn vẹn hoặc constraint nghiệp vụ cốt lõi.
- Không thể xác định writer/ownership an toàn trong migration/failover.
- Không có khả năng rollback/recovery cho thay đổi phá hủy dữ liệu.

Người có thẩm quyền có thể quyết định phương án incident/recovery, nhưng không nên làm mờ bản chất của vi phạm bằng cách thay metric hoặc denominator.

## 16. Bài thực hành: xây dựng deployment policy theo SLO

**Bối cảnh:** Checkout API có 1.000.000 request đủ điều kiện mỗi ngày. SLO availability là 99,9% trong 30 ngày; SLO latency yêu cầu 95% request dưới 300 ms. Release v4 thay đổi pricing và cache. Canary bắt đầu ở 5%, sau đó dự kiến tăng lên 20%, 50% và 100%.

### Nhiệm vụ

1. Định nghĩa eligible request, good event và bad event cho availability SLI.
2. Tính error budget theo request nếu cửa sổ 30 ngày có 30 triệu request.
3. Tính budget consumed nếu đã có 18.000 request lỗi.
4. Tính burn rate nếu error ratio của một cửa sổ ngắn là 0,4%.
5. Định nghĩa SLI latency và cách xử lý request không hoàn tất.
6. Thiết kế metric label để phân biệt Stable và Candidate.
7. Đặt hard gate cho amount mismatch, duplicate transaction và data integrity.
8. Đặt relative regression gate cho error ratio và p95 so với Stable.
9. Chọn minimum sample riêng cho request và payment transaction.
10. Mô phỏng Candidate error ratio vẫn dưới SLO nhưng cao hơn Stable nhiều lần.
11. Mô phỏng Candidate có ít request và telemetry trễ; phân loại INCONCLUSIVE.
12. Xây dựng policy pause/abort khi burn rate tăng ở cả Stable và Candidate.
13. Tạo exception record cho một release khẩn cấp với phạm vi, owner, expiry và rollback condition.
14. Ghi lại bằng chứng cần có trước khi tăng Canary weight.

### Bảng tính mẫu

| Chỉ số | Giá trị | Công thức/nguồn |
|---|---:|---|
| SLO availability | 99,9% | Mục tiêu |
| Allowed error ratio | 0,1% | 1 - SLO |
| Eligible requests | 30.000.000 | SLO window |
| Allowed bad requests | 30.000 | Eligible × error ratio |
| Observed bad requests | 18.000 | Telemetry |
| Budget consumed | 60% | Observed / allowed |
| Budget remaining | 40% | 1 - consumed |
| Candidate error ratio | 0,4% | Cửa sổ release |
| Burn rate | 4x | 0,4% / 0,1% |

Các con số minh họa dùng cùng một denominator và cửa sổ. Khi làm bài, người học cần nêu rõ liệu 0,4% là error ratio của Candidate hay toàn dịch vụ; burn rate release gate nên được tính trên đúng SLI và traffic scope được định nghĩa.

### Câu hỏi tự kiểm tra

1. **Vì sao SLO tuyệt đối không đủ để đánh giá Canary?**  
   *Candidate có thể vẫn nằm dưới SLO nhưng regression đáng kể so với Stable; cần cả absolute và relative gate.*

2. **Burn rate 5x có nghĩa là đã tiêu thụ 5 lần toàn bộ error budget không?**  
   *Không. Nó có nghĩa tốc độ tiêu thụ đang gấp năm lần tốc độ chuẩn trong cửa sổ đo.*

3. **Budget còn 80% có cho phép chấp nhận amount mismatch không?**  
   *Không. Correctness invariant nghiêm trọng có thể là hard gate độc lập với availability budget.*

4. **Tại sao phải đặt minimum sample cho từng loại giao dịch?**  
   *Request volume lớn không bảo đảm có đủ payment/order transaction để đánh giá correctness.*

5. **Stable và Candidate cùng burn rate cao thì có nên rollback Candidate ngay?**  
   *Cần điều tra shared dependency hoặc sự cố chung; dừng promotion trước, rồi xác định quan hệ nhân quả và hành động.*

6. **INCONCLUSIVE có thể tự động promotion sau khi hết thời gian chờ không?**  
   *Không. Cần thêm dữ liệu hoặc sửa telemetry; thiếu bằng chứng không đồng nghĩa đạt gate.*

## 17. Checklist liên hệ ngưỡng triển khai với SLO

**SLI/SLO và ngân sách**

- [ ] SLI có numerator/denominator và eligibility rõ.
- [ ] SLO có cửa sổ thời gian và nguồn dữ liệu xác định.
- [ ] Error budget được tính đúng theo loại SLO.
- [ ] Burn rate được đo trên cửa sổ phù hợp.
- [ ] Availability, latency, correctness và durability không bị gộp thành một metric.

**Release gate**

- [ ] Có absolute threshold theo SLO/hard limit.
- [ ] Có relative threshold so với Stable.
- [ ] Candidate và Stable dùng cùng traffic scope/định nghĩa.
- [ ] Có minimum sample và observation window.
- [ ] Có phân tầng theo endpoint, region, tenant tier hoặc transaction type.
- [ ] Hard gate và soft gate được phân biệt.
- [ ] PASS/FAIL/INCONCLUSIVE có hành động rõ.

**Risk acceptance**

- [ ] Rủi ro được phân loại theo severity, likelihood, blast radius và reversibility.
- [ ] Thay đổi dữ liệu/payment/authorization có business hard gate.
- [ ] Exception có lý do, scope, expiry, owner và rollback condition.
- [ ] Không biến vi phạm correctness nghiêm trọng thành soft gate.
- [ ] Error budget cạn có policy điều chỉnh release và ngoại lệ khẩn cấp.

**Quan sát và phục hồi**

- [ ] Metric có release/version/track label.
- [ ] Logs/traces có correlation và deployment event.
- [ ] Không dùng label cardinality cao hoặc ghi PII không cần thiết.
- [ ] Stable capacity đủ để nhận traffic nếu rollback.
- [ ] Có runbook pause, abort, rollback và đối soát.
- [ ] Quyết định promotion có audit và người chịu trách nhiệm.

**Kết luận:** ngưỡng triển khai cần phản ánh cả mục tiêu SLO lẫn tác động riêng của release. Error budget cho biết mức lỗi còn có thể chấp nhận trong cửa sổ mục tiêu; burn rate cho biết ngân sách đang bị tiêu thụ nhanh đến đâu. Promotion gate nên kết hợp SLO tuyệt đối, regression so với Stable, số mẫu, business invariant, capacity và khả năng rollback. Khi bằng chứng chưa đủ, giữ rollout ở trạng thái INCONCLUSIVE; khi hard gate vi phạm, dừng và xử lý. Chấp nhận rủi ro chỉ có ý nghĩa khi phạm vi, thời hạn, owner và điều kiện phục hồi được ghi rõ.
