# Đặt ngưỡng quan sát để tiếp tục hoặc dừng một canary

Một canary release chỉ an toàn khi nhóm biết trước tín hiệu nào cho phép mở rộng traffic, tín hiệu nào yêu cầu giữ nguyên tỷ lệ và điều kiện nào buộc phải dừng hoặc rollback. Nếu chỉ nhìn dashboard rồi quyết định theo cảm giác, một vài request thành công có thể tạo ra sự tự tin sai; ngược lại, một spike ngắn do warm-up có thể khiến nhóm rollback một release tốt.

Bài thực hành tổng hợp này đặt người học vào vai trò đội phát hành của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Nhiệm vụ là triển khai phiên bản mới của một dịch vụ checkout, quan sát theo cohort, áp dụng ngưỡng đã định trước và đưa ra quyết định có thể giải thích bằng dữ liệu. Người học sẽ thiết kế baseline, chọn metric, xác định sample size và observation window, phân tích các cửa sổ traffic, rồi chọn **proceed**, **hold** hoặc **rollback**.

Bài tập dùng số liệu minh họa. Các ngưỡng không phải tiêu chuẩn áp dụng cho mọi hệ thống; trong môi trường thật, service owner phải hiệu chỉnh theo SLO, mức độ nghiêm trọng, traffic, data contract và khả năng phục hồi.

## 1. Bối cảnh capstone

Một nhóm đang phát hành checkout-api từ phiên bản 3.8.4 lên 3.9.0. Phiên bản mới thay đổi cách kiểm tra tồn kho, tối ưu truy vấn đơn hàng và cập nhật luồng gọi payment provider. Release đã qua unit test, integration test, staging smoke test và security scan.

Production đang chạy ổn định. Nhóm chọn canary để đưa phiên bản mới đến một tỷ lệ traffic nhỏ, quan sát hành vi thực tế rồi mới mở rộng.

### Tình huống hệ thống

| Thuộc tính | Giá trị giả định |
|---|---|
| Service | checkout-api |
| Phiên bản ổn định | 3.8.4 |
| Phiên bản canary | 3.9.0 |
| Artifact | OCI image được pin bằng digest |
| Environment | Production |
| Region | region-a |
| Rollout strategy | Canary theo tỷ lệ traffic |
| Data store | Database production hiện tại |
| Dependency quan trọng | Payment provider, inventory service, order database |
| Release owner | Checkout service team |
| Decision owner | Release/incident authority theo policy |

Canary và control cùng nhận traffic production trong cùng khoảng thời gian. Canary chạy phiên bản 3.9.0; control tiếp tục chạy 3.8.4. Hai nhóm phải được so sánh trên cùng loại request và cùng cửa sổ thời gian.

### Mục tiêu của bài thực hành

Đến cuối bài, người học phải có thể:

1. Xác định baseline và control group phù hợp.
2. Định nghĩa metric có numerator, denominator, unit và nguồn dữ liệu rõ.
3. Chọn threshold tuyệt đối và tương đối.
4. Chọn observation window và minimum sample size.
5. Phân biệt **pass**, **hold** và **fail** khi dữ liệu chưa đủ.
6. Phân tích metric kỹ thuật và business guardrail theo version/cohort.
7. Đưa ra quyết định proceed, hold hoặc rollback.
8. Ghi lại lý do, bằng chứng, owner và bước xác minh sau quyết định.

## 2. Quy tắc của bài thực hành

Trong capstone, người học phải tuân thủ các quy tắc sau:

- Threshold và gate được xác định trước khi xem kết quả canary.
- Chỉ so sánh request hợp lệ, cùng định nghĩa và cùng loại traffic.
- Không gộp synthetic traffic vào business metric của người dùng thật.
- Không mở rộng traffic khi telemetry stale hoặc sample chưa đủ.
- Không coi “không thấy lỗi” là bằng chứng pass nếu metric không có dữ liệu.
- Sự cố nghiêm trọng về dữ liệu, bảo mật hoặc giao dịch được xử lý ngay, không chờ đủ sample.
- Một quyết định phải có metric, cửa sổ, sample count và owner đi kèm.
- Không đổi threshold sau khi nhìn thấy kết quả chỉ để hợp thức hóa rollout.

Ba kết quả vận hành được dùng trong bài:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PROCEED** | Đủ dữ liệu và mọi guardrail đạt | Mở rộng sang nấc traffic tiếp theo |
| **HOLD** | Chưa đủ bằng chứng hoặc có cảnh báo cần điều tra | Giữ tỷ lệ hiện tại, thu thập thêm dữ liệu |
| **ROLLBACK** | Guardrail bị vi phạm hoặc có sự cố nghiêm trọng | Dừng canary và phục hồi phiên bản ổn định theo runbook |

HOLD là một quyết định hợp lệ. Nhóm không bị buộc phải chọn pass hoặc rollback khi dữ liệu chưa đủ.

## 3. Thiết kế rollout stages

Nhóm sử dụng các nấc traffic sau:

| Stage | Traffic đến v3.9.0 | Mục tiêu |
|---|---:|---|
| Canary 1 | 5% | Phát hiện lỗi startup, lỗi request và regression rõ rệt |
| Canary 2 | 15% | Xác nhận hành vi ở lượng traffic lớn hơn |
| Canary 3 | 30% | Kiểm tra capacity và dependency dưới tải cao hơn |
| Canary 4 | 50% | Kiểm tra cân bằng tải và business outcome |
| Full rollout | 100% | Hoàn tất promotion và theo dõi sau phát hành |

Traffic phần còn lại tiếp tục chạy phiên bản 3.8.4. Mỗi stage chỉ được mở rộng sau khi gate của stage hiện tại đạt.

### Vì sao tăng theo từng nấc?

Khi traffic canary tăng, phạm vi người dùng có thể bị ảnh hưởng cũng tăng. Nấc nhỏ giúp phát hiện lỗi với blast radius hạn chế. Tuy nhiên, traffic quá nhỏ có thể không tạo đủ sample để đánh giá metric hiếm hoặc business conversion.

Không nên chọn tỷ lệ chỉ theo một con số cố định. Cần xét traffic tổng, tỷ lệ giao dịch, mức độ đại diện của cohort, capacity và mức rủi ro của thay đổi.

### Điều kiện chuyển stage

Một stage chỉ được xét PROCEED khi:

- Đạt minimum observation duration.
- Đạt minimum sample size cho các metric bắt buộc.
- Telemetry đủ mới và không bị thiếu.
- Không có hard-stop event.
- Không có sustained warning vượt policy.
- Business outcome đã đủ thời gian trưởng thành.
- Site và dependency còn capacity.
- Release owner xác nhận các checkpoint cần thiết.

## 4. Xây dựng baseline và control group

Trước khi phát hành, nhóm lấy baseline từ phiên bản 3.8.4 trong các khoảng thời gian có request mix tương đương. Trong lúc canary chạy, control group vẫn tiếp tục dùng 3.8.4 để phản ánh biến động chung như traffic peak hoặc payment provider chậm.

### Baseline minh họa

| Metric | Baseline v3.8.4 | Mục đích |
|---|---:|---|
| 5xx error rate | 0,30% | Reliability |
| p95 latency | 280 ms | Trải nghiệm tail latency |
| p99 latency | 650 ms | Request chậm nhất |
| Payment success rate | 98,5% | Business outcome |
| Duplicate charge | 0 đã xác minh | Data/financial safety |
| Startup failure | 0 | Runtime health |
| Inventory mismatch | 0 đã xác minh | Data integrity |

Baseline là điểm tham chiếu, không phải ngưỡng duy nhất. Ví dụ, error rate tăng từ 0,30% lên 0,80% vẫn có thể thấp hơn giới hạn SLO chung của hệ thống nhưng đã là regression đáng kể so với phiên bản control.

### Chọn baseline period

Baseline nên bao phủ:

- Khung giờ có traffic tương đương.
- Các endpoint và request class quan trọng.
- Region/tenant có hành vi khác biệt.
- Tác vụ nền và callback liên quan.
- Những ngày có chu kỳ nghiệp vụ tương tự nếu service có seasonality.

Không dùng một khoảng 5 phút bất thường làm baseline. Nếu traffic vừa tăng đột biến hoặc dependency vừa có incident, cần đánh dấu và chọn khoảng tham chiếu phù hợp hơn.

### So sánh cùng cohort

Nếu canary nhận nhiều request phức tạp hơn control, tỷ lệ lỗi có thể cao hơn dù code không phải nguyên nhân. Phân tầng theo endpoint, payment method, region hoặc request class khi các nhóm có hành vi khác nhau.

Tránh đưa user ID, order ID hoặc giá trị cardinality cao vào metric label. Dùng trace hoặc log có kiểm soát để điều tra chi tiết.

## 5. Định nghĩa metric trước khi đặt ngưỡng

Mỗi metric phải có định nghĩa rõ. Ví dụ:

### Error rate

~~~text
error_rate = failed_eligible_requests / total_eligible_requests * 100
~~~

Trong bài này, failed request gồm request kết thúc bằng 5xx hoặc timeout sau retry policy. Request bị client hủy có chủ đích và health check nội bộ không nằm trong denominator.

### p95 latency

p95 là giá trị mà 95% request có latency bằng hoặc thấp hơn. Đây là percentile của phân bố request, không phải latency trung bình.

Để so sánh công bằng, canary và control cần dùng cùng:

- Đơn vị đo.
- Điểm bắt đầu/kết thúc latency.
- Bộ lọc request.
- Aggregation interval.
- Quy tắc xử lý retry.
- Nguồn telemetry và histogram bucket.

### Payment success rate

~~~text
payment_success_rate =
  successful_eligible_payment_attempts
  / matured_eligible_payment_attempts * 100
~~~

Chỉ tính payment attempt đã có kết quả đủ trưởng thành. Một payment đang pending chưa được tính là thất bại nếu quy trình nghiệp vụ cho phép callback đến muộn.

### Duplicate charge

Đây là safety event. Một duplicate charge đã được xác minh là sự cố nghiêm trọng, kể cả khi tổng số giao dịch rất lớn và tỷ lệ tổng thể nhỏ.

Không nên làm nhẹ một lỗi tài chính hoặc data integrity chỉ vì denominator lớn.

## 6. Đặt threshold cho canary

Nhóm kết hợp ngưỡng tuyệt đối, mức thay đổi so với control và điều kiện nghiêm trọng tức thời.

### Hard-stop thresholds

Các điều kiện sau kích hoạt dừng canary và đánh giá rollback ngay:

| Metric/event | Hard-stop condition | Điều kiện sample |
|---|---|---|
| Duplicate charge | Có ít nhất một event đã xác minh | Không chờ sample |
| Data corruption hoặc unauthorized access | Có bằng chứng đáng tin cậy | Không chờ sample |
| 5xx error rate | Từ 1,00% trở lên trong cửa sổ 5 phút | Ít nhất 5.000 request hợp lệ |
| p95 latency | Trên 450 ms trong cửa sổ 5 phút | Ít nhất 2.000 request hợp lệ |
| Payment success | Giảm từ 1,0 điểm phần trăm so với control | Ít nhất 3.500 attempt trưởng thành mỗi nhóm |

Các threshold này là policy giả định cho bài tập. Nếu có sự cố nghiêm trọng, nhóm phải dừng tác động trước rồi điều tra, không trì hoãn vì chưa đủ sample.

### Warning thresholds

Một cửa sổ cảnh báo cần chuyển rollout sang HOLD để điều tra:

| Metric | Warning condition |
|---|---|
| 5xx error rate | Cao hơn control ít nhất 0,30 điểm phần trăm hoặc tăng tương đối trên 50% |
| p95 latency | Cao hơn control ít nhất 20% |
| Payment success | Thấp hơn control ít nhất 0,50 điểm phần trăm sau khi sample trưởng thành |
| Telemetry freshness | Dữ liệu trễ hơn 2 phút |
| Missing metric | Một metric bắt buộc không có dữ liệu hoặc bị lỗi ingestion |

Nếu cùng một warning đo được về reliability, latency hoặc payment xuất hiện trong hai cửa sổ 5 phút liên tiếp, nhóm phải dừng stage và rollback theo policy của bài thực hành. Riêng telemetry stale hoặc missing khiến gate tiếp tục HOLD và escalation cho đến khi dữ liệu được khôi phục; không tự động xem việc thiếu dữ liệu là một regression đo được. Nếu warning biến mất nhưng chưa đạt đủ sample hoặc business window, tiếp tục HOLD cho đến khi có bằng chứng phù hợp.

### Điều kiện PROCEED

Một stage có thể PROCEED khi đồng thời:

- Không có hard-stop event.
- Không có warning kéo dài qua hai cửa sổ liên tiếp.
- Error rate, latency và payment outcome nằm trong guardrail.
- Đạt minimum duration và sample size.
- Telemetry freshness không quá 2 phút.
- Các segment quan trọng đều có dữ liệu.
- Không có dấu hiệu saturation ở database, cache hoặc payment provider.
- Smoke test và business verification đạt.

Không lấy trung bình giữa metric tốt và metric xấu để che một guardrail bị vi phạm. Một safety metric fail không thể được bù bởi CPU thấp hoặc latency trung bình tốt.

## 7. Chọn observation window và minimum sample size

Nhóm dùng hai lớp cửa sổ:

- **Technical window:** fixed window 5 phút để theo dõi error rate, latency, startup và saturation.
- **Business window:** ít nhất 30 phút hoặc đủ thời gian để payment callback có kết quả trưởng thành.

Mỗi stage có thời gian quan sát tối thiểu 15 phút cho technical gate. Business gate có thể kéo dài hơn nếu callback hoặc settlement đến chậm.

Trong các dataset bên dưới, metric kỹ thuật phản ánh fixed window 5 phút gần nhất. Payment success và số payment attempt trưởng thành phản ánh business window 30 phút kết thúc tại checkpoint tương ứng; không diễn giải chúng như số liệu chỉ phát sinh trong 5 phút kỹ thuật đó.

### Minimum sample policy

| Metric | Minimum sample cho quyết định |
|---|---:|
| 5xx error rate | 5.000 request trong cửa sổ 5 phút để đánh giá hard stop |
| Warning error-rate comparison | 2.000 request mỗi nhóm trong từng cửa sổ |
| p95 latency | 2.000 request mỗi nhóm trong từng cửa sổ |
| p99 latency | 10.000 request mỗi nhóm trong stage |
| Payment success | 3.500 attempt trưởng thành mỗi nhóm |
| Duplicate charge | Event đã xác minh, không yêu cầu minimum sample |

Đây là minimum policy cho bài tập, không phải bảo đảm thống kê phổ quát. Cỡ mẫu thực tế phải được hiệu chỉnh theo baseline, mức thay đổi muốn phát hiện, power, alpha, traffic clustering và cách metric được tính.

### Vì sao cần đủ mẫu?

Với tỷ lệ lỗi thấp, vài request có thể làm tỷ lệ dao động mạnh. Với p99, nếu chỉ có 1.000 request thì chỉ khoảng 10 request nằm trong 1% chậm nhất; kết quả có thể rất nhạy với một vài outlier.

Đối với payment success baseline 98,5%, muốn phát hiện mức giảm khoảng 1 điểm phần trăm giữa hai nhóm với alpha 5% và power khoảng 80%, ước lượng đơn giản cần xấp xỉ 3.000 attempt mỗi nhóm. Bài tập chọn 3.500 để có một khoảng đệm. Đây là con số lập kế hoạch; quyết định thử nghiệm thực tế nên dùng công cụ thống kê và giả định đã được review.

### Cỡ mẫu và thời gian là hai điều kiện riêng

Đủ 15 phút không đồng nghĩa đủ request. Đủ request cũng không có nghĩa đã quan sát hết callback hoặc batch job.

Gate có thể mô tả:

~~~text
duration >= minimum_duration
AND canary_requests >= minimum_request_count
AND control_requests >= minimum_request_count
AND matured_payment_attempts >= minimum_payment_sample
AND telemetry_lag <= 2 minutes
AND required_segments_present == true
~~~

Nếu một điều kiện chưa đạt, kết quả là HOLD / INSUFFICIENT_EVIDENCE.

## 8. Xây dựng gate decision table

Một gate tốt phải xác định rõ dữ liệu đầu vào, điều kiện và hành động.

| Gate | Dữ liệu cần có | Pass | Hold | Fail |
|---|---|---|---|---|
| Startup | Pod state, restart, readiness | Tất cả replica canary Ready | Telemetry/state chưa đủ | Startup failure lặp lại |
| Reliability | 5xx, timeout, request count | Trong guardrail | Một warning window | Hard stop hoặc warning kéo dài |
| Latency | p95/p99, sample count | Trong guardrail | Sample thiếu hoặc một warning | Hard stop hoặc warning kéo dài |
| Payment | Success rate, matured attempts | Trong guardrail | Callback/sample chưa đủ | Hard stop hoặc warning kéo dài |
| Data safety | Duplicate, mismatch, audit | Không có sự cố | Chưa đủ đối soát | Có event nghiêm trọng đã xác minh |
| Capacity | CPU, memory, DB pool, queue | Còn headroom | Metric stale | Saturation ảnh hưởng dịch vụ |

Không được đánh dấu PASS nếu metric không có dữ liệu. UNKNOWN, STALE và INSUFFICIENT_EVIDENCE phải giữ stage ở trạng thái hold.

### Thứ tự ưu tiên khi nhiều gate khác nhau

1. Safety/security/data integrity.
2. Reliability và availability.
3. Business outcome.
4. Latency và capacity.
5. Metric chẩn đoán.

Một metric thứ bậc thấp không thể override một hard-stop ở nhóm ưu tiên cao hơn.

## 9. Chuẩn bị telemetry và dashboard

Dashboard cho capstone cần hiển thị tối thiểu:

- Release ID và artifact digest.
- Version và tỷ lệ traffic canary.
- Request count của canary và control.
- Error count, error rate và delta.
- p95/p99 latency theo cohort.
- Payment attempts trưởng thành và success rate.
- Duplicate charge/data integrity events.
- Readiness, restart và startup duration.
- Database connection wait, provider timeout và queue lag.
- Telemetry freshness.
- Observation window hiện tại và gate status.

### Chú ý data freshness

Một dashboard có thể hiển thị số liệu xanh nhưng dữ liệu mới nhất đã trễ 10 phút. Khi đó stage không đủ bằng chứng để proceed.

Mỗi panel cần hiển thị timestamp hoặc ingestion lag. Nếu pipeline metric bị gián đoạn, giữ tỷ lệ traffic hiện tại và khôi phục observability trước khi mở rộng.

### Phân biệt metric thật và synthetic

Synthetic transaction giúp xác minh endpoint và luồng kỹ thuật, nhưng không được cộng vào payment conversion hoặc business success của người dùng thật. Gắn nhãn riêng cho synthetic source.

## 10. Thực hành: xác định policy trước khi xem dữ liệu

Trước khi đọc kết quả canary, người học cần điền một decision record gồm:

| Trường | Giá trị cần xác định |
|---|---|
| Service/release | checkout-api / 3.9.0 |
| Control | 3.8.4 |
| Canary stages | 5%, 15%, 30%, 50%, 100% |
| Technical window | Fixed 5 phút |
| Minimum stage duration | 15 phút |
| Business window | Tối thiểu 30 phút và callback trưởng thành |
| Request sample | 5.000 cho hard-stop; 2.000 mỗi nhóm cho warning comparison |
| p95 sample | 2.000 request mỗi nhóm |
| p99 sample | 10.000 request mỗi nhóm trong stage |
| Payment sample | 3.500 attempt trưởng thành mỗi nhóm |
| Data safety | Một duplicate charge đã xác minh là hard stop |
| Telemetry freshness | Không quá 2 phút |
| Decision states | Proceed / Hold / Rollback |

Không thay đổi policy sau khi đã xem dataset. Nếu phát hiện policy ban đầu không phù hợp, ghi nhận vấn đề, dừng stage và tạo quyết định policy mới có review.

## 11. Dataset A: canary có dấu hiệu regression

Nhóm bắt đầu stage 5%. Sau 5 phút đầu tiên, dashboard hiển thị:

| Metric | Canary v3.9.0 | Control v3.8.4 |
|---|---:|---:|
| Eligible requests | 5.000 | 95.000 |
| 5xx errors | 45 | 285 |
| Error rate | 0,90% | 0,30% |
| p95 latency | 390 ms | 280 ms |
| Payment success | 98,2% | 98,5% |
| Payment attempts trưởng thành | 3.600 | 3.600 |
| Duplicate charge đã xác minh | 0 | 0 |
| Telemetry lag | 45 giây | 45 giây |

### Tính toán cửa sổ thứ nhất

Error rate canary:

~~~text
45 / 5,000 * 100 = 0.90%
~~~

Error rate control:

~~~text
285 / 95,000 * 100 = 0.30%
~~~

Chênh lệch tuyệt đối:

~~~text
0.90% - 0.30% = 0.60 percentage points
~~~

Mức tăng tương đối so với control:

~~~text
(0.90 - 0.30) / 0.30 * 100 = 200%
~~~

p95 tăng tương đối:

~~~text
(390 - 280) / 280 * 100 ≈ 39.3%
~~~

Payment success giảm 0,3 điểm phần trăm so với control.

### Quyết định sau cửa sổ thứ nhất

- Error-rate delta vượt warning threshold 0,30 điểm phần trăm.
- p95 cao hơn control trên 20%.
- Payment success giảm 0,3 điểm phần trăm, chưa vượt warning threshold 0,50.
- Không có duplicate charge đã xác minh.
- Telemetry đủ mới và sample kỹ thuật của cửa sổ đạt.

**Quyết định: HOLD ở 5%.**

Không mở rộng lên 15%. Giữ tỷ lệ hiện tại, kiểm tra trace, endpoint và dependency. Thu thập cửa sổ tiếp theo theo policy. Không xóa Pod hoặc restart hàng loạt trước khi lưu bằng chứng.

## 12. Dataset A: cửa sổ thứ hai

Sau khi giữ canary ở 5%, cửa sổ 5 phút tiếp theo ghi nhận:

| Metric | Canary v3.9.0 | Control v3.8.4 |
|---|---:|---:|
| Eligible requests | 5.000 | 95.000 |
| 5xx errors | 44 | 295 |
| Error rate | 0,88% | 0,31% |
| p95 latency | 410 ms | 285 ms |
| Payment success | 97,9% | 98,5% |
| Payment attempts trưởng thành | 3.700 | 3.700 |
| Duplicate charge đã xác minh | 0 | 0 |
| Telemetry lag | 50 giây | 50 giây |

### Tính toán cửa sổ thứ hai

Error-rate delta:

~~~text
0.88% - 0.31% = 0.57 percentage points
~~~

Mức tăng tương đối:

~~~text
(0.88 - 0.31) / 0.31 * 100 ≈ 183.9%
~~~

p95 tăng tương đối:

~~~text
(410 - 285) / 285 * 100 ≈ 43.9%
~~~

Payment success giảm 0,6 điểm phần trăm so với control.

### Đánh giá hai cửa sổ liên tiếp

Warning về error rate xuất hiện ở cả hai cửa sổ:

- Cửa sổ 1: delta +0,60 điểm phần trăm.
- Cửa sổ 2: delta +0,57 điểm phần trăm.

Warning về p95 cũng xuất hiện ở cả hai cửa sổ:

- Cửa sổ 1: +39,3%.
- Cửa sổ 2: +43,9%.

Payment success đã giảm 0,6 điểm phần trăm và sample trưởng thành vượt minimum 3.500 mỗi nhóm. Mức giảm này là warning bổ sung.

Hard-stop tuyệt đối 1,00% error rate hoặc p95 trên 450 ms chưa bị vượt trong dataset này. Tuy nhiên, policy đã định trước yêu cầu rollback khi warning kỹ thuật xuất hiện trong hai cửa sổ liên tiếp.

**Quyết định: ROLLBACK canary v3.9.0.**

Lý do: hai guardrail kỹ thuật suy giảm liên tục so với control và payment success cũng giảm. Không cần chờ đến khi error rate vượt 1% hoặc p95 vượt 450 ms mới dừng.

### Việc cần làm ngay

1. Giữ rollout ở trạng thái dừng.
2. Lưu release ID, digest, dashboard snapshot, trace và log đã redaction.
3. Dùng runbook rollback đã được xác minh.
4. Chuyển traffic canary về 3.8.4.
5. Xác minh runtime digest và readiness.
6. Chạy smoke test an toàn.
7. Theo dõi error rate, latency và payment success sau rollback.
8. Kiểm tra các payment attempt trong cửa sổ canary và reconciliation nếu cần.
9. Mở investigation để tìm nguyên nhân trong 3.9.0.

## 13. Điều tra sau rollback

Rollback khôi phục phiên bản ổn định nhưng không giải thích regression. Nhóm cần giữ giả thuyết tách biệt với bằng chứng.

Các giả thuyết có thể kiểm tra:

- Truy vấn tồn kho mới làm tăng thời gian chờ database.
- Connection pool được cấu hình quá thấp.
- Retry policy tạo thêm request đến payment provider.
- Một loại payment method có lỗi tăng cao.
- Canary cohort không cân bằng về request mix.
- Thay đổi serialization làm tăng CPU hoặc payload.
- Cache miss tăng do key/version thay đổi.

### Phân tích theo phân khúc

So sánh theo:

- Endpoint.
- Payment method.
- Region.
- Request class.
- Provider response code.
- Database query fingerprint.
- Release version/digest.

Nếu regression chỉ xuất hiện ở một payment provider, cần kiểm tra provider latency và timeout. Nếu control cũng suy giảm cùng lúc, có thể có dependency incident chung. Nếu chỉ canary xấu đi, giả thuyết release regression mạnh hơn nhưng vẫn cần trace và bằng chứng.

### Không sửa threshold để giữ release

Sau khi rollback, nhóm có thể phát hiện warning threshold quá nhạy hoặc chưa phản ánh traffic mix. Thay đổi policy phải được đề xuất, kiểm tra trên dữ liệu lịch sử và review riêng. Không thay threshold hồi tố để biến một stage fail thành pass.

## 14. Dataset B: canary khỏe mạnh

Một lần chạy khác dùng cùng policy. Stage 5% tạo ra các cửa sổ sau:

| Metric | Window 1 | Window 2 | Window 3 |
|---|---:|---:|---:|
| Canary request | 5.000 | 5.000 | 5.000 |
| Canary 5xx | 14 | 16 | 15 |
| Canary error rate | 0,28% | 0,32% | 0,30% |
| Control error rate | 0,30% | 0,31% | 0,30% |
| Canary p95 | 275 ms | 285 ms | 278 ms |
| Control p95 | 280 ms | 282 ms | 281 ms |
| Canary payment success | 98,6% | 98,5% | 98,6% |
| Control payment success | 98,5% | 98,5% | 98,5% |

Sau 15 phút:

- Canary request sample đạt 15.000.
- Control request sample vượt minimum.
- p95 sample đạt minimum mỗi cửa sổ.
- p99 sample của stage đạt 10.000 request mỗi nhóm.
- Payment attempt trưởng thành đạt 3.700 mỗi nhóm sau business window.
- Telemetry lag luôn dưới 2 phút.
- Không có duplicate charge hoặc data integrity event.
- Không có sustained warning.

**Quyết định: PROCEED từ 5% lên 15%.**

Sau khi lên 15%, bắt đầu observation window mới. Không mang sample của stage 5% sang stage 15% nếu cohort, request mix hoặc điều kiện tải đã thay đổi theo cách làm mất tính đại diện.

### Vì sao vẫn phải theo dõi sau khi lên 15%?

Traffic lớn hơn có thể làm lộ bottleneck chưa xuất hiện ở 5%, chẳng hạn database pool, cache, queue hoặc provider quota. Pass ở stage trước chỉ cho phép bước tiếp theo; nó không bảo đảm các stage sau cũng pass.

## 15. Dataset C: metric tốt nhưng sample chưa đủ

Một dịch vụ ít traffic chạy canary 5% trong 15 phút:

| Metric | Canary | Control |
|---|---:|---:|
| Eligible requests | 1.800 | 34.000 |
| 5xx error rate | 0,22% | 0,29% |
| p95 latency | 270 ms | 278 ms |
| Payment attempts trưởng thành | 420 | 8.100 |
| Duplicate charge | 0 | 0 |
| Telemetry lag | 35 giây | 35 giây |

Các metric quan sát được có vẻ tốt. Tuy nhiên:

- Canary request chưa đạt minimum sample cho warning comparison.
- Payment attempt thấp hơn nhiều so với 3.500.
- p99 chưa có đủ mẫu.
- Không thể kết luận payment success tương đương control.

**Quyết định: HOLD / INSUFFICIENT_EVIDENCE.**

Hành động:

1. Giữ traffic ở 5%.
2. Kéo dài observation window.
3. Kiểm tra traffic có đại diện cho tenant/request class không.
4. Xác minh telemetry ingestion không bị thiếu.
5. Chỉ proceed khi đủ thời gian, sample và business outcome.

Không mở rộng vì các con số đang xanh. Một sample nhỏ có thể bỏ sót lỗi hiếm hoặc tạo ra ước lượng không ổn định.

## 16. Dataset D: sự cố nghiêm trọng không cần chờ sample

Trong một cửa sổ ngắn, hệ thống phát hiện một duplicate charge đã được xác minh. Tổng request mới chỉ có 600; payment attempts mới có 80.

Dù chưa đạt bất kỳ minimum sample nào, duplicate charge là safety event đã xác minh.

**Quyết định: DỪNG CANARY NGAY VÀ KÍCH HOẠT INCIDENT/ROLLBACK PROCESS.**

Lý do:

- Severity cao.
- Có tác động tài chính.
- Không cần thống kê tỷ lệ để chứng minh một giao dịch bị tính tiền hai lần.
- Chờ thêm sample có thể làm tăng blast radius.

Cỡ mẫu giúp hiểu độ bất định của metric; nó không phải điều kiện trì hoãn containment khi đã có bằng chứng sự cố nghiêm trọng.

## 17. Pseudo-policy cho gate automation

Policy sau minh họa cách diễn đạt gate độc lập với một CI/CD vendor cụ thể. Đây không phải manifest có thể áp dụng trực tiếp.

~~~yaml
service: checkout-api
release:
  candidate: "3.9.0"
  control: "3.8.4"
  traffic_stages: [5, 15, 30, 50, 100]

observation:
  technical_window: 5m
  minimum_stage_duration: 15m
  business_window: 30m
  maximum_telemetry_lag: 2m

minimum_samples:
  hard_stop_error_requests: 5000
  warning_comparison_requests_per_group: 2000
  p95_requests_per_group: 2000
  p99_requests_per_group_per_stage: 10000
  matured_payment_attempts_per_group: 3500

hard_stop:
  duplicate_charge: 1
  confirmed_data_corruption: 1
  confirmed_unauthorized_access: 1
  error_rate_percent: 1.00
  p95_latency_ms: 450
  payment_success_drop_percentage_points: 1.00

warning:
  error_delta_percentage_points: 0.30
  error_relative_increase_percent: 50
  p95_relative_increase_percent: 20
  payment_success_drop_percentage_points: 0.50
  consecutive_windows: 2

actions:
  insufficient_evidence: HOLD
  one_warning_window: HOLD
  repeated_warning_windows: ROLLBACK
  hard_stop_event: ROLLBACK
  all_gates_passed: PROCEED
~~~

### Cách diễn giải policy

- Gate phải kiểm tra sample count trước khi đánh giá tỷ lệ.
- Hard-stop safety event không đợi sample.
- Một warning window giữ stage ở trạng thái hold.
- Hai warning windows liên tiếp kích hoạt rollback theo policy bài tập.
- Telemetry stale hoặc missing làm gate hold.
- Chỉ khi mọi gate bắt buộc pass mới được proceed.

Automation cần ghi lý do cho từng quyết định. Không chỉ trả về một exit code chung như failed; cần có metric, observed value, threshold, window, sample count và action.

## 18. Pseudocode cho quyết định

Ví dụ sau diễn tả logic, không phải code production:

~~~text
if confirmed_safety_incident:
    decision = ROLLBACK
elif telemetry_is_stale or required_metrics_missing:
    decision = HOLD
elif sample_size_or_duration_not_met:
    decision = HOLD
elif any_hard_stop_threshold_breached:
    decision = ROLLBACK
elif warning_condition_in_two_consecutive_windows:
    decision = ROLLBACK
elif warning_condition_in_current_window:
    decision = HOLD
elif all_required_gates_pass:
    decision = PROCEED
else:
    decision = HOLD
~~~

Thứ tự kiểm tra rất quan trọng. Nếu sample size được kiểm tra trước safety event, automation có thể trì hoãn dừng một canary đang gây duplicate charge. Nếu thiếu metric bị xem là pass, pipeline có thể mở rộng khi hệ thống quan sát đang hỏng.

### Decision record tối thiểu

Mỗi gate nên lưu:

- Service và release ID.
- Artifact digest.
- Canary stage và traffic percentage.
- Control cohort.
- Observation window start/end.
- Metric definition/version.
- Observed value và threshold.
- Sample count.
- Telemetry freshness.
- Decision và reason code.
- Automation identity hoặc người quyết định.
- Link tới dashboard/trace/incident.

## 19. Thực hành ra quyết định theo từng tình huống

Hãy đọc mỗi tình huống và chọn một trạng thái trước khi xem phần gợi ý.

### Tình huống 1: một warning window

- Error rate canary: 0,75%.
- Error rate control: 0,30%.
- p95 canary tăng 25%.
- Sample đạt minimum cho cửa sổ.
- Đây là warning đầu tiên.
- Không có safety event.

Quyết định phù hợp: **HOLD**. Không mở rộng. Kiểm tra trace và chờ cửa sổ kế tiếp theo policy.

### Tình huống 2: warning kéo dài

- Hai cửa sổ 5 phút liên tiếp có error-rate delta trên 0,30 điểm phần trăm.
- p95 tăng hơn 20% ở cả hai cửa sổ.
- Sample đạt minimum.
- Không có hard-stop tuyệt đối.

Quyết định phù hợp theo policy bài tập: **ROLLBACK**. Hai warning liên tiếp đã vượt điều kiện dừng đã định trước.

### Tình huống 3: metric xanh nhưng dữ liệu trễ

- Error rate thấp.
- p95 thấp.
- Telemetry lag là 8 phút.
- Stage cần freshness không quá 2 phút.

Quyết định: **HOLD**. Dashboard chưa phản ánh dữ liệu đủ mới.

### Tình huống 4: payment sample thiếu

- Request sample đủ.
- Payment attempt trưởng thành mới đạt 1.000 mỗi nhóm.
- Payment success nhìn có vẻ tương đương.
- Không có duplicate charge.

Quyết định: **HOLD** cho đến khi business sample đạt minimum hoặc owner phê duyệt một phương pháp đánh giá khác đã được xác định trước.

### Tình huống 5: hard-stop safety event

- Một duplicate charge được xác minh.
- Chỉ có 200 payment attempt.
- Error rate và latency vẫn tốt.

Quyết định: **ROLLBACK/CONTAINMENT ngay**. Safety event có ưu tiên cao hơn các metric khác.

### Tình huống 6: tất cả gate đạt

- Observation duration đủ.
- Request, p95/p99 và payment sample đủ.
- Không có warning kéo dài.
- Telemetry freshness đạt.
- Business smoke test đạt.
- Capacity còn headroom.

Quyết định: **PROCEED** sang nấc traffic kế tiếp, sau đó bắt đầu stage window mới.

## 20. Runbook khi canary phải HOLD

Khi một warning xuất hiện, người vận hành nên:

1. Giữ traffic percentage hiện tại.
2. Không promote artifact hoặc mở rộng cohort.
3. Ghi lại release ID, digest và thời điểm.
4. Kiểm tra data freshness và sample count.
5. So sánh canary/control trên cùng endpoint và request class.
6. Kiểm tra dependency metrics và trace.
7. Xác định warning có xuất hiện ở control không.
8. Ghi giả thuyết, bằng chứng và owner.
9. Chờ cửa sổ tiếp theo nếu policy cho phép.
10. Chuyển sang rollback nếu warning kéo dài hoặc hard-stop xuất hiện.

Không restart canary chỉ để xóa trạng thái warning. Restart có thể che mất lỗi hoặc làm mất evidence.

### Khi nào HOLD cần escalation?

- Không xác định được nguyên nhân sau số cửa sổ đã quy định.
- Một metric bắt buộc liên tục missing/stale.
- Dependency dùng chung đang suy giảm.
- Warning xuất hiện ở nhiều region hoặc cohort.
- Không rõ rollback có tương thích schema/message không.
- Có dấu hiệu data integrity hoặc security issue.

## 21. Runbook rollback canary

Khi gate yêu cầu rollback:

1. Dừng tăng traffic và pause promotion.
2. Xác nhận đúng service, environment, region và release.
3. Lưu dashboard snapshot, event, trace và log đã redaction.
4. Xác minh artifact ổn định 3.8.4 và digest được phép dùng.
5. Kiểm tra schema, message và side effect tương thích.
6. Chuyển desired state về artifact ổn định theo cơ chế quản lý.
7. Để rollout controller reconcile.
8. Theo dõi canary replica kết thúc và stable replica Ready.
9. Xác minh runtime digest thực tế.
10. Chạy smoke test và business verification an toàn.
11. Theo dõi metric sau rollback qua observation window.
12. Đối soát payment/order nếu có side effect.
13. Ghi decision record và mở investigation cho release 3.9.0.

Rollback không tự động đảo ngược database migration hoặc giao dịch đã thực hiện. Nếu migration có thay đổi dữ liệu, cần dùng recovery/reconciliation plan riêng.

## 22. Xác minh sau rollback

Rollback chỉ hoàn tất khi service và business path đã được xác minh.

### Technical verification

- Stable version đang nhận đúng traffic.
- Runtime digest khớp release record.
- Canary version không còn nhận traffic ngoài policy.
- Replica Ready và không restart bất thường.
- Error rate trở lại baseline/control range.
- p95/p99 nằm trong guardrail.
- Database connection pool và dependency ổn định.
- Queue lag và background job bình thường.

### Business verification

- Checkout test an toàn hoàn tất.
- Payment test dùng sandbox/test account theo policy.
- Không phát sinh duplicate charge.
- Payment attempt đang pending được xử lý.
- Order state và inventory state nhất quán.
- Transaction cần reconciliation có owner.

### Closeout

Ghi lại:

- Lý do rollback.
- Thời điểm bắt đầu và kết thúc.
- Traffic percentage trước khi dừng.
- Metric và sample count dẫn đến quyết định.
- Artifact digest cũ/mới.
- Tác động người dùng.
- Data reconciliation còn lại.
- Owner investigation.
- Điều kiện để thử release lại.

## 23. Những sai lầm thường gặp trong canary gate

- **Chỉ dùng ngưỡng tuyệt đối:** bỏ lỡ regression lớn so với baseline.
- **Chỉ dùng ngưỡng tương đối:** baseline xấu có thể làm mức lỗi nghiêm trọng trông bình thường.
- **Không định nghĩa denominator:** các nhóm tính error rate khác nhau.
- **Gộp traffic không tương đồng:** request mix tạo ra chênh lệch giả.
- **Sample nhỏ nhưng vẫn proceed:** tỷ lệ và percentile không ổn định.
- **Cửa sổ quá ngắn:** bỏ lỡ callback hoặc tác vụ nghiệp vụ trễ.
- **Dữ liệu stale nhưng dashboard xanh:** quyết định dựa trên trạng thái cũ.
- **Không có HOLD:** buộc người vận hành chọn pass hoặc rollback khi chưa đủ bằng chứng.
- **Peeking liên tục không có policy:** làm tăng nguy cơ false positive khi suy luận thống kê.
- **Dùng p-value làm tiêu chí duy nhất:** bỏ qua mức tác động và safety event.
- **Cho metric tốt bù metric xấu:** che giấu guardrail bị vi phạm.
- **Đổi threshold sau khi xem kết quả:** tạo thiên lệch quyết định.
- **Dùng synthetic và real traffic lẫn nhau:** làm sai business metric.
- **Không xác minh rollback:** controller có thể vẫn chạy release mới hoặc runtime digest không đúng.
- **Không reconciliation:** giao dịch đã phát sinh side effect vẫn còn sau rollback.

## 24. Deliverables của capstone

Người học cần nộp một bộ hồ sơ ngắn có thể review:

### A. Canary policy

- Service, release và control version.
- Traffic stages.
- Metric definitions.
- Absolute và relative thresholds.
- Hard-stop conditions.
- Warning conditions.
- Minimum sample size.
- Observation windows.
- Data freshness rule.
- Proceed/hold/rollback logic.

### B. Decision analysis

Cho từng dataset A, B, C và D:

- Tính error rate và delta.
- Tính relative change.
- So sánh latency.
- Kiểm tra payment sample.
- Đánh giá safety event.
- Ghi decision và lý do.
- Nêu dữ liệu còn thiếu.

### C. Operational runbook

- HOLD procedure.
- Rollback procedure.
- Verification sau rollback.
- Escalation và owner.
- Evidence/decision record.
- Điều kiện cho phép thử lại.

### D. Retrospective

- Metric nào phát hiện regression sớm nhất?
- Guardrail nào có thể cần hiệu chỉnh?
- Có phân khúc traffic nào bị bỏ sót?
- Telemetry có đủ freshness và cardinality phù hợp?
- Rollback có tương thích schema/message không?
- Cần bổ sung test hoặc preflight nào?

## 25. Rubric đánh giá

| Tiêu chí | Điểm tối đa | Bằng chứng đạt |
|---|---:|---|
| Metric definition | 15 | Numerator, denominator, filter và source rõ |
| Threshold design | 15 | Kết hợp absolute, relative và safety condition |
| Sample/window design | 15 | Có minimum sample, duration và freshness |
| Dataset analysis | 20 | Tính đúng delta, relative change và nhận diện warning |
| Decision quality | 15 | Proceed/hold/rollback đúng policy và giải thích được |
| Recovery verification | 10 | Có runtime, business và data verification |
| Evidence/documentation | 10 | Có release ID, digest, window, sample, owner và record |
| **Tổng** | **100** | |

### Lỗi nghiêm trọng làm bài không đạt

- Proceed khi duplicate charge hoặc data corruption đã được xác minh.
- Coi telemetry missing/stale là pass.
- Proceed khi minimum sample chưa đạt mà không nêu giới hạn.
- Bỏ qua warning kéo dài đã được policy định nghĩa là rollback.
- Rollback mà không xác minh artifact/digest và schema compatibility.
- Không ghi lại căn cứ cho quyết định.

## 26. Checklist trước khi mở rộng canary

### Release và cohort

- [ ] Release ID và artifact digest đã xác minh.
- [ ] Control và canary được gắn nhãn rõ.
- [ ] Request mix và segment quan trọng được theo dõi.
- [ ] Traffic stage và blast radius được xác định.

### Metric và gate

- [ ] Error rate có denominator và exclusion rõ.
- [ ] p95/p99 có sample count phù hợp.
- [ ] Payment success chỉ tính attempt trưởng thành.
- [ ] Duplicate/data integrity có hard-stop policy.
- [ ] Absolute và relative threshold đã được review.
- [ ] Warning persistence và hard-stop logic được định nghĩa.
- [ ] Missing/stale telemetry dẫn đến HOLD.

### Observation và sample

- [ ] Fixed window và minimum duration được xác định.
- [ ] Request sample đạt.
- [ ] Payment sample đạt.
- [ ] p99 sample đạt.
- [ ] Data freshness trong giới hạn.
- [ ] Business callback/settlement đã trưởng thành.

### Quyết định và phục hồi

- [ ] Không có safety incident.
- [ ] Không có warning kéo dài.
- [ ] Capacity và dependency còn headroom.
- [ ] Smoke/business verification đạt.
- [ ] Rollback artifact và compatibility đã xác minh.
- [ ] Owner và decision record đã được ghi.

## 27. Checklist sau quyết định

### Nếu PROCEED

- [ ] Ghi stage, traffic percentage và gate result.
- [ ] Bắt đầu observation window mới.
- [ ] Tiếp tục theo dõi metric theo cohort.
- [ ] Kiểm tra capacity khi traffic tăng.
- [ ] Không bỏ qua business window ở stage tiếp theo.

### Nếu HOLD

- [ ] Giữ traffic ở tỷ lệ hiện tại.
- [ ] Ghi warning và sample count.
- [ ] Kiểm tra telemetry freshness.
- [ ] Phân tích theo endpoint/dependency/segment.
- [ ] Gán owner và thời hạn xem xét lại.
- [ ] Không proceed cho đến khi có đủ bằng chứng.

### Nếu ROLLBACK

- [ ] Pause promotion.
- [ ] Lưu evidence.
- [ ] Xác minh artifact rollback và compatibility.
- [ ] Khôi phục desired state.
- [ ] Xác minh runtime digest và readiness.
- [ ] Chạy business verification.
- [ ] Reconcile side effect/dữ liệu.
- [ ] Ghi incident và follow-up.

## Kết luận

Canary không phải chỉ là triển khai một phần traffic; đó là một quy trình ra quyết định có ngưỡng, cửa sổ, sample size và điều kiện phục hồi được xác định trước. Baseline và control giúp phân biệt regression do release với biến động chung. Absolute threshold bảo vệ giới hạn dịch vụ; relative threshold phát hiện suy giảm so với trạng thái ổn định. Observation window và sample size giúp tránh kết luận từ dữ liệu ít hoặc chưa trưởng thành.

Trong capstone, Dataset A yêu cầu hold rồi rollback vì warning kỹ thuật kéo dài; Dataset B cho phép proceed vì các gate đều đạt; Dataset C phải hold vì sample chưa đủ; Dataset D phải dừng ngay vì có duplicate charge đã xác minh. Khi quyết định luôn gắn với metric, sample count, thời gian, owner và bằng chứng, nhóm có thể mở rộng canary có kiểm soát và phục hồi rõ ràng khi release gây regression.

