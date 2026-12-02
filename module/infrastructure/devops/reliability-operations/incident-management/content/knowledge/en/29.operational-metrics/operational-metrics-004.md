# Đo thời gian giảm thiểu tác động và phục hồi dịch vụ

Hai incident có cùng thời lượng từ lúc alert đến khi đóng ticket có thể tạo ra mức thiệt hại rất khác nhau. Trong incident thứ nhất, đội giảm được phần lớn lỗi sau 10 phút nhưng mất thêm vài giờ để xử lý backlog và hoàn tất đối soát. Trong incident thứ hai, dịch vụ chỉ phục hồi sau vài giờ và dữ liệu vẫn còn sai. Nếu chỉ đo một con số “MTTR”, tổ chức khó biết người dùng đã được bảo vệ từ khi nào, dịch vụ trở lại khi nào và phần công việc nào còn tồn đọng.

**Đo thời gian giảm thiểu tác động và phục hồi dịch vụ** là năng lực xác định và theo dõi các mốc thời gian trong vòng đời incident, đặc biệt là thời điểm bắt đầu có impact, thời điểm phát hiện, lúc containment/mitigation có hiệu lực, lúc user journey phục hồi và lúc các recovery criteria được xác nhận. Đo đúng giúp tổ chức đánh giá tốc độ phản ứng, hiệu quả giảm thiểu, khả năng phục hồi và những khoảng trễ trong quy trình.

Không có một định nghĩa MTTR duy nhất được mọi tổ chức sử dụng giống nhau. Tùy ngữ cảnh, MTTR có thể được hiểu là mean time to repair, recover, restore hoặc resolve. Vì vậy, dashboard và báo cáo phải ghi rõ metric đang đo, event bắt đầu, event kết thúc, phạm vi impact, đơn vị và cách xử lý incident chưa kết thúc. Một con số không có định nghĩa ổn định có thể tạo ra xu hướng đẹp nhưng không phản ánh trải nghiệm thực tế.

Bài học thuộc chương **Đo lường vận hành** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung này tập trung vào các phép đo thời gian giúp đánh giá giảm thiểu tác động và phục hồi dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thời gian phát hiện, xác nhận, acknowledge, mitigation, restore, resolve và close.
2. Định nghĩa start/end event cho từng metric theo user impact và service journey.
3. Phân biệt mitigation có hiệu lực với phục hồi đầy đủ đã được xác minh.
4. Tính time-to-mitigate, time-to-restore và các chỉ số liên quan từ timeline có timestamp.
5. Phân tích median, percentile, phân phối và xu hướng thay vì chỉ dùng mean.
6. Phân đoạn theo severity, service, journey, failure mode, region và nhóm người dùng.
7. Xử lý incident đang mở, thiếu timestamp, nhiều giai đoạn impact và dữ liệu bị kiểm duyệt.
8. Xây dựng dashboard, dữ liệu nguồn và quy trình kiểm soát chất lượng metric.
9. Diễn giải chỉ số mà không tạo động cơ đóng incident sớm hoặc hạ severity.
10. Chuyển kết quả đo thành cải tiến có owner và tiêu chí kiểm chứng.

## 1. Vì sao cần đo riêng mitigation và recovery?

Khi incident xảy ra, mục tiêu vận hành thay đổi theo từng giai đoạn:

- Trước hết, cần nhận biết impact và điều phối phản ứng.
- Tiếp theo, cần ngăn tác động tiếp tục tăng hoặc lan rộng.
- Sau đó, cần đưa user journey/service trở lại trạng thái chấp nhận được.
- Cuối cùng, cần xác minh dữ liệu, backlog, downstream và các điều kiện còn lại.

Mitigation có thể giảm đáng kể impact dù nguyên nhân chưa được sửa. Recovery có thể bắt đầu trước khi mọi follow-up hoàn tất. Incident có thể vẫn mở để monitoring hoặc xử lý residual work sau khi dịch vụ chính đã phục hồi.

Nếu chỉ đo thời gian từ incident declaration tới close, tổ chức có thể bỏ qua:

- Impact bắt đầu trước khi incident được declare.
- Alert hoặc acknowledgement bị chậm.
- Mitigation đã giảm thiệt hại nhưng chưa restore toàn bộ journey.
- API đã healthy nhưng payment reconciliation hoặc queue backlog chưa hoàn tất.
- Ticket được đóng vì quy trình hành chính dù recovery criteria chưa đạt.

Do đó, cần đo nhiều khoảng thời gian có ý nghĩa, mỗi khoảng trả lời một câu hỏi vận hành cụ thể.

## 2. Từ điển các mốc thời gian trong incident

Các mốc dưới đây là những event có thể ghi vào incident timeline. Tổ chức cần thống nhất định nghĩa và tên field.

| Mốc | Định nghĩa |
|---|---|
| Impact onset | Thời điểm/khoảng thời gian user hoặc business bắt đầu bị ảnh hưởng |
| First signal | Tín hiệu đầu tiên cho thấy trạng thái bất thường |
| Detection | Khi hệ thống hoặc con người nhận biết sự cố |
| Acknowledgement | Khi người/đội chịu trách nhiệm xác nhận đã nhận cảnh báo |
| Triage started | Khi bắt đầu đánh giá impact, scope và severity |
| Incident declared | Khi incident được mở/declare theo quy trình |
| IC assigned | Khi Incident Commander nhận vai trò điều phối |
| Mitigation proposed | Khi biện pháp giảm thiểu được đề xuất |
| Mitigation approved | Khi người có thẩm quyền phê duyệt |
| Mitigation applied | Khi lệnh/thay đổi được gửi hoặc thực hiện |
| Mitigation effective | Khi biện pháp thực sự thay đổi trạng thái runtime/traffic/data path |
| Impact reduced | Khi impact giảm theo metric đã định |
| Service restored | Khi user journey/service đạt điều kiện phục hồi đã định |
| Recovery verified | Khi owner xác nhận các recovery criteria trong phạm vi |
| Incident resolved | Khi IC/authority xác nhận incident đạt trạng thái resolved |
| Incident closed | Khi các bước hành chính/follow-up theo quy trình đóng hoàn tất |

### 2.1. Timestamp của event và timestamp của record

Phân biệt:

- Event time: lúc sự kiện thực sự xảy ra.
- Observed time: lúc hệ thống quan sát được sự kiện.
- Ingested time: lúc telemetry/ticketing system nhận dữ liệu.
- Recorded time: lúc người dùng ghi vào incident record.

Ví dụ, một alert có thể ghi nhận lúc 10:12 nhưng metric cho thấy impact bắt đầu trong cửa sổ 10:05–10:10. Nếu chỉ dùng created_at của ticket làm impact onset, thời gian impact sẽ bị đánh giá thấp.

### 2.2. Dùng timestamp có timezone

Ưu tiên lưu thời điểm ở UTC theo định dạng ISO 8601, ví dụ:

```text
2026-12-01T10:12:30Z
```

Nếu nguồn chỉ có local time, lưu timezone/offset và cách chuyển đổi. Không trộn timestamp không timezone trong một phép tính. Ghi rõ clock skew hoặc ingestion delay nếu có thể ảnh hưởng kết quả.

## 3. Các metric thời gian cần phân biệt

### 3.1. Time to Detect (TTD) / Mean Time to Detect (MTTD)

Đo khoảng thời gian từ impact onset tới detection theo định nghĩa đã thống nhất:

\[
\text{TTD} = t_{\text{detection}} - t_{\text{impact onset}}
\]

TTD giúp đánh giá khả năng quan sát và phát hiện. Nếu impact onset chỉ biết nằm trong một khoảng, TTD cũng nên được biểu diễn như khoảng hoặc dùng quy tắc ước lượng nhất quán.

### 3.2. Time to Acknowledge (TTA)

Đo từ lúc alert được gửi/đến đúng kênh tới khi người có trách nhiệm acknowledge:

\[
\text{TTA} = t_{\text{acknowledged}} - t_{\text{alert delivered}}
\]

TTA phản ánh routing, lịch trực, notification và khả năng tiếp nhận. Cần phân biệt alert generated với alert delivered; notification có thể bị chậm hoặc thất lạc.

### 3.3. Time to Triage

Đo từ detection/acknowledgement tới khi có đánh giá ban đầu đủ để xác định impact, scope và mức độ ưu tiên theo policy. Có thể dùng mốc khác nhau tùy quy trình, nhưng phải ghi rõ:

\[
\text{Time to Triage} =
t_{\text{initial triage complete}} - t_{\text{start event}}
\]

Triage hoàn tất không có nghĩa đã biết root cause.

### 3.4. Time to Mitigate (TTM)

Đo từ impact onset hoặc detection tới thời điểm mitigation thực sự có hiệu lực. Phải nêu rõ start event đang dùng:

\[
\text{TTM}_{\text{impact}} =
t_{\text{mitigation effective}} - t_{\text{impact onset}}
\]

hoặc:

\[
\text{TTM}_{\text{detection}} =
t_{\text{mitigation effective}} - t_{\text{detection}}
\]

Hai metric trả lời hai câu hỏi khác nhau. TTM từ impact onset phản ánh tổng thời gian người dùng phải chịu tác động trước mitigation. TTM từ detection tập trung vào tốc độ ứng phó sau khi tổ chức biết sự cố.

### 3.5. Time to Impact Reduction

Mitigation có thể chỉ giảm một phần impact. Đo thời điểm impact giảm qua một ngưỡng đã định, ví dụ tỷ lệ lỗi giảm xuống dưới mức khẩn cấp hoặc số tenant bị ảnh hưởng giảm.

\[
\text{Time to Impact Reduction} =
t_{\text{impact below agreed threshold}} - t_{\text{impact onset}}
\]

Ngưỡng phải gắn với business/service outcome, không chỉ là lệnh mitigation đã chạy.

### 3.6. Time to Restore Service (TTR)

Đo từ start event tới thời điểm service/user journey đạt tiêu chí phục hồi đã định:

\[
\text{TTR} =
t_{\text{service restored}} - t_{\text{impact onset}}
\]

Có thể báo thêm TTR từ detection hoặc declaration, nhưng không được trộn định nghĩa giữa các kỳ báo cáo.

### 3.7. Time to Verify Recovery

Đo từ khi service có vẻ phục hồi tới khi các recovery criteria được xác minh:

\[
\text{Time to Verify} =
t_{\text{recovery verified}} - t_{\text{service restored}}
\]

Khoảng này có thể bao gồm monitoring window, data reconciliation, queue drain, kiểm tra downstream và xác nhận của domain owner.

### 3.8. Time to Resolve và Time to Close

- Time to Resolve: từ start event tới khi IC/authority chuyển incident sang Resolved theo policy.
- Time to Close: từ start event tới khi incident record và các bước close-out bắt buộc hoàn tất.

Hai mốc có thể sau TTR vì còn follow-up hoặc documentation. Không dùng close time thay cho service restore time.

## 4. MTTR là gì và vì sao cần tránh mơ hồ?

MTTR là chữ viết tắt được dùng cho nhiều cụm từ:

- Mean Time to Repair.
- Mean Time to Recover.
- Mean Time to Restore.
- Mean Time to Resolve.

Trong một số tổ chức, MTTR chỉ thời gian trung bình để khôi phục; ở nơi khác, nó có thể chỉ thời gian sửa chữa hoặc đóng incident. Không nên giả định người đọc hiểu cùng một định nghĩa.

### 4.1. Quy tắc đặt tên

Thay vì dashboard chỉ ghi “MTTR”, dùng tên cụ thể:

- Mean time from impact onset to mitigation effective.
- Median time from detection to service restored.
- P90 time from incident declared to recovery verified.
- Mean time from detection to incident resolved.

Nếu tổ chức vẫn dùng MTTR như KPI tổng hợp, tài liệu metric phải nêu chính xác:

- MTTR viết tắt của từ nào.
- Start event.
- End event.
- Population/incident scope.
- Cách tính mean.
- Cách xử lý ongoing incidents và missing timestamps.
- Timezone và reporting window.

### 4.2. Không cộng các giai đoạn thành một con số không có ngữ nghĩa

TTD + TTA + triage + mitigation có thể chồng lấn hoặc có start/end event khác nhau. Ví dụ, IC có thể triage trong khi mitigation đang chạy. Không cộng các duration nếu chúng không phải các đoạn liên tiếp, không chồng lấn và cùng phạm vi.

## 5. Phân biệt mitigation, restoration và resolution

Đây là điểm quan trọng nhất khi đánh giá thời gian giảm thiểu và phục hồi.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Proposed | Đang đề xuất phương án | Đề xuất giảm traffic canary |
| Approved | Đã được authority phê duyệt | IC duyệt chuyển traffic |
| Applied | Lệnh đã gửi hoặc thay đổi đã được thực hiện | Controller nhận config mới |
| Effective | Runtime/traffic thực sự thay đổi | Serving share của revision lỗi giảm |
| Impact reduced | User/business impact giảm theo metric | Checkout completion tăng, error rate giảm |
| Service restored | Critical journey đạt recovery threshold | Logical checkout completion trở lại SLO |
| Recovery verified | Các điều kiện dữ liệu/downstream/monitoring được xác nhận | Payment reconciliation và queue drain hoàn tất |
| Resolved | IC/authority xác nhận theo lifecycle policy | Incident chuyển Resolved |

Một lệnh rollback thành công ở control plane không chứng minh service đã phục hồi. Một API trả 200 không chứng minh payment đã được đối soát. Một metric trở lại baseline trong một phút không nhất thiết đủ cho recovery verification.

### 5.1. Đo mitigation effective, không chỉ mitigation applied

Nếu ghi TTM theo thời điểm lệnh được gửi, metric sẽ đánh giá thấp thời gian thực tế. Cần lấy:

- Runtime revision/traffic state.
- Feature flag effective state.
- Circuit breaker state.
- Consumer pause/progress state.
- Database writer/replication state.
- Business SLI sau thay đổi.

Ghi cả command time và effective time nếu hai mốc khác nhau.

### 5.2. Đo restoration theo journey

Một dịch vụ có nhiều journey và mức phục hồi khác nhau. Ví dụ:

- Login đã phục hồi.
- Checkout đã phục hồi một phần.
- Payment reconciliation vẫn còn pending.
- Reporting freshness chưa đạt.

Có thể có TTR riêng theo journey/cohort. Nếu cần một mốc service restored tổng thể, định nghĩa rõ journey nào là critical và cách tổng hợp.

### 5.3. Recovery verification không nhất thiết bằng incident close

Incident có thể chuyển Resolved khi recovery criteria đạt, còn postmortem và follow-up action tiếp tục sau đó. Ngược lại, nếu residual impact vẫn tồn tại, không đóng incident chỉ vì phần API chính đã xanh.

## 6. Xác định start event: impact onset không đơn giản

Impact có thể bắt đầu từ từ, chỉ xảy ra ở một cohort, hoặc không có telemetry đủ để xác định một thời điểm chính xác.

### 6.1. Các nguồn xác định impact onset

- Business SLI/SLO time series.
- Synthetic journey checks.
- Customer/support reports.
- Error/latency metrics theo cohort.
- Queue oldest age hoặc freshness breach.
- Data integrity invariant violations.
- Provider/partner event.
- Audit/change timeline.

### 6.2. Quy tắc chọn mốc

Ưu tiên event phản ánh user/business impact đã được định nghĩa. Nếu metric có bucket 5 phút, không giả vờ biết chính xác tới giây. Có thể ghi:

> “Impact onset nằm trong khoảng 10:05–10:10 UTC; metric được tổng hợp theo cửa sổ 5 phút.”

Nếu tổ chức cần một điểm để tính KPI, quy định cách chọn như bucket start, bucket midpoint hoặc first threshold crossing và ghi rõ đó là convention.

### 6.3. Không dùng incident declaration làm impact onset

Incident có thể được declare sau khi user đã bị ảnh hưởng. Declaration time hữu ích để đo quy trình điều phối nhưng không đại diện thời gian người dùng chịu tác động.

### 6.4. Incident có nhiều đợt impact

Một incident có thể:

- Giảm impact sau mitigation đầu tiên.
- Tái phát khi traffic tăng.
- Mở rộng sang region khác.
- Có một journey phục hồi trước journey khác.

Không ghi đè timeline để chỉ giữ lần đầu và lần cuối. Ghi từng interval hoặc wave và nêu metric tổng hợp được tính theo quy tắc nào.

## 7. Xác định end event: service restored khi nào?

End event phải dựa trên tiêu chí có thể xác minh.

### 7.1. Recovery criteria ví dụ

- Business success ratio đạt ngưỡng SLO hoặc baseline được chấp thuận.
- Latency/availability duy trì trong cửa sổ theo dõi.
- Không còn critical error trên journey.
- Queue age và backlog trở lại ngưỡng.
- Payment/data reconciliation hoàn tất trong phạm vi.
- Invariants bắt buộc được đáp ứng.
- Downstream systems đã nhận và xử lý dữ liệu.
- Monitoring đủ coverage và telemetry freshness đạt.

### 7.2. Cửa sổ ổn định

Một service có thể chạm ngưỡng phục hồi trong vài phút rồi suy giảm trở lại. Tổ chức nên định nghĩa stable window theo loại service và risk. Ví dụ, một API giao dịch có thể cần nhiều cửa sổ liên tiếp; một batch pipeline cần chờ chu kỳ hoàn thành; một data reconciliation có thể cần kiểm tra toàn bộ cohort.

Không áp dụng cùng một stable window cho mọi service chỉ để dễ so sánh.

### 7.3. Recovery theo cohort

Nếu region A phục hồi trước region B, ghi TTR theo region. Nếu 90% tenant đã phục hồi nhưng 10% còn lỗi, có thể báo partial restoration và residual scope. Không tuyên bố toàn dịch vụ phục hồi nếu tiêu chí tổng thể chưa đạt.

## 8. Công thức và ví dụ tính thời gian

Giả sử incident giả định có timeline:

| Event | Timestamp UTC |
|---|---|
| Impact onset ước lượng | 09:40 |
| Alert delivered | 09:47 |
| On-call acknowledged | 09:50 |
| Incident declared | 09:53 |
| IC assigned | 09:56 |
| Mitigation command applied | 10:05 |
| Mitigation effective | 10:08 |
| Impact giảm dưới ngưỡng khẩn cấp | 10:12 |
| Critical journey restored | 10:25 |
| Data reconciliation verified | 10:40 |
| Incident resolved | 10:45 |
| Incident record closed | 11:20 |

Các duration:

| Metric | Phép tính | Kết quả |
|---|---|---:|
| TTD | 09:47 − 09:40 | 7 phút |
| TTA | 09:50 − 09:47 | 3 phút |
| Triage/declaration | 09:53 − 09:50 | 3 phút theo start convention này |
| TTM từ impact onset | 10:08 − 09:40 | 28 phút |
| TTM từ detection | 10:08 − 09:47 | 21 phút |
| Time to impact reduction | 10:12 − 09:40 | 32 phút |
| TTR | 10:25 − 09:40 | 45 phút |
| Time to verify | 10:40 − 10:25 | 15 phút |
| Time to resolve | 10:45 − 09:40 | 65 phút |
| Time to close | 11:20 − 09:40 | 100 phút |

Trong ví dụ này, mitigation command được gửi lúc 10:05 nhưng chỉ có hiệu lực lúc 10:08. Nếu dùng command time, TTM sẽ là 25 phút thay vì 28 phút. Cần dùng đúng mốc mà metric định nghĩa.

## 9. Tính mean, median và percentile

Mean hữu ích để tính trung bình số học nhưng dễ bị kéo lên bởi một số incident rất dài. Median cho biết giá trị ở giữa. P90/P95 giúp hiểu các trường hợp chậm ở phần đuôi.

Ví dụ năm TTR (phút): 10, 15, 20, 25, 180.

- Mean = 50 phút.
- Median = 20 phút.
- P90 phụ thuộc phương pháp percentile và mẫu nhỏ; cần nêu convention.

Chỉ báo mean có thể khiến đội nghĩ TTR điển hình là 50 phút, trong khi bốn trong năm incident phục hồi trong 25 phút hoặc ít hơn. Ngược lại, chỉ báo median có thể che khuất những incident cực dài nhưng rất nghiêm trọng.

### 9.1. Báo cáo nhiều thống kê

Một dashboard có thể hiển thị:

- Incident count.
- Mean và median.
- P75/P90/P95.
- Maximum hoặc longest open case.
- Tỷ lệ đạt mục tiêu TTM/TTR.
- Phân phối theo severity/service/journey.

Không dùng percentile trên mẫu quá nhỏ mà không ghi số lượng quan sát. P99 của 8 incident không ổn định và dễ gây hiểu nhầm.

### 9.2. Không chỉ so sánh mean giữa các quý

Mean có thể thay đổi vì severity mix, service mix hoặc số incident. Phân đoạn và chuẩn hóa theo population trước khi kết luận hiệu suất cải thiện.

## 10. Phân đoạn để so sánh công bằng

Không nên so sánh TTR của một incident payment critical với một incident dashboard nội bộ nhẹ rồi kết luận đội nào phản ứng nhanh hơn.

Các chiều phân đoạn:

- Severity theo policy.
- Service và criticality.
- User journey/business capability.
- Failure mode.
- Region/tenant/cohort.
- Data integrity/security/availability.
- Incident detection source.
- Trong/ngoài giờ trực nếu phù hợp.
- Có/không có automation/runbook.
- Impact scope và magnitude.

### 10.1. So sánh cùng loại

So sánh các incident có severity và journey tương tự. Nếu cần KPI toàn tổ chức, hiển thị breakdown và ghi rõ mix thay đổi.

### 10.2. Severity thay đổi trong incident

Severity có thể được nâng/hạ khi scope thay đổi. Lưu lịch sử severity transitions. Khi phân tích thời gian, quyết định dùng severity ban đầu, cao nhất hay severity tại từng interval. Không âm thầm ghi đè severity cũ.

### 10.3. Partial impact và nhiều cohort

Một incident có thể có TTR khác nhau theo region hoặc customer tier. Báo cáo:

- First cohort restored.
- Majority/cohort threshold restored.
- Last affected cohort restored.

Chọn metric phù hợp với business commitment. Không dùng “first restored” như thể toàn bộ người dùng đã phục hồi.

## 11. Xử lý incident đang mở và dữ liệu bị kiểm duyệt

Incident đang mở chưa có end timestamp. Nếu loại bỏ chúng khỏi báo cáo, các incident lâu nhất có thể biến mất khỏi thống kê và làm TTR trông tốt giả tạo.

### 11.1. Right-censoring

Với incident chưa phục hồi tại thời điểm báo cáo:

- Ghi duration hiện tại từ start tới snapshot time.
- Đánh dấu trạng thái ongoing/censored.
- Không gán end time giả.
- Báo số lượng và tuổi của các incident đang mở.
- Có thể dùng survival analysis khi cần phân tích sâu.

### 11.2. Missing timestamp

Nếu thiếu impact onset:

- Ghi unknown hoặc interval.
- Không thay bằng declaration time mà không chú thích.
- Dùng quy tắc estimate đã được phê duyệt nếu cần báo cáo.
- Theo dõi tỷ lệ missing như một data-quality metric.

### 11.3. Incident gộp/tách

Một incident có thể được gộp vào parent incident hoặc tách thành nhiều child incident. Quy tắc tính phải tránh double count:

- Chọn entity phân tích: parent, child, service impact episode hoặc customer journey.
- Giữ liên kết giữa các record.
- Không tính một impact interval nhiều lần trong KPI tổng.

## 12. Thu thập dữ liệu timeline đáng tin cậy

Thời gian chỉ chính xác khi nguồn event đáng tin và được ghi nhất quán.

### 12.1. Nguồn dữ liệu

| Event | Nguồn ưu tiên |
|---|---|
| Impact onset | Business SLI, synthetic, customer-impact telemetry |
| Alert generated/delivered | Monitoring/alert manager audit |
| Acknowledgement | Paging/on-call system |
| Incident declared/IC assigned | Incident management system |
| Mitigation applied/effective | Change audit + runtime telemetry |
| Service restored | SLI/SLO và recovery verification |
| Recovery verified | Domain owner checklist/evidence |
| Resolved/closed | Incident record audit |

### 12.2. Tự động hóa timestamp

Ưu tiên lấy timestamp từ event system:

- Alert delivery/ack event.
- Deployment controller state.
- Feature flag audit.
- Routing/traffic controller.
- Queue consumer state.
- Reconciliation job result.
- Incident state transition.

Manual entry vẫn cần thiết cho impact onset ước lượng, quyết định IC hoặc xác nhận domain owner. Ghi actor và source để reviewer biết độ tin cậy.

### 12.3. Audit trail

Không cho phép âm thầm sửa timestamp quan trọng. Nếu phải correction:

- Giữ giá trị cũ.
- Ghi giá trị mới.
- Ghi lý do và evidence.
- Ghi người sửa và thời điểm.
- Giữ version/history.

### 12.4. Clock synchronization

Các hệ thống cần đồng bộ clock theo chuẩn vận hành. Clock skew giữa service, alerting và incident platform có thể tạo duration âm hoặc thứ tự event không hợp lý. Phát hiện và ghi nhận skew; không tự đảo event để làm timeline trông hợp lý.

## 13. Mô hình dữ liệu cho time metrics

Một event timeline nên chứa:

- Incident ID và event ID.
- Event type.
- Event timestamp.
- Observed/recorded timestamp nếu khác.
- Timezone/clock source.
- Actor hoặc automation source.
- Service/region/cohort.
- Evidence/reference.
- Confidence và quality flag.

### 13.1. Event ledger

| incident_id | event_type | event_time | source | confidence |
|---|---|---|---|---|
| INC-1001 | impact_onset | 09:40Z | business_sli | estimated |
| INC-1001 | alert_delivered | 09:47Z | paging_audit | confirmed |
| INC-1001 | acknowledged | 09:50Z | paging_audit | confirmed |
| INC-1001 | mitigation_effective | 10:08Z | routing_telemetry | confirmed |
| INC-1001 | service_restored | 10:25Z | business_sli | confirmed |
| INC-1001 | recovery_verified | 10:40Z | payment_reconciliation | confirmed |

### 13.2. Confidence và timestamp range

Có thể phân loại:

- Confirmed: audit/event timestamp có nguồn đáng tin.
- Estimated: xác định từ metric bucket hoặc retrospective analysis.
- Approximate: được ước lượng từ report/phỏng vấn.
- Unknown: không đủ evidence.

Nếu onset nằm trong khoảng [09:40, 09:45], báo cáo có thể tính range duration hoặc dùng quy tắc point estimate đã thống nhất. Không trộn các confidence level mà không ghi rõ.

## 14. SQL minh họa tính duration

Giả sử event ledger có một dòng cho mỗi incident event. Truy vấn sau minh họa pivot các mốc thành một dòng/incident. Cú pháp cần điều chỉnh theo database engine và schema thực tế.

```sql
WITH event_times AS (
    SELECT
        incident_id,
        MIN(CASE WHEN event_type = 'impact_onset'
                 THEN event_time END) AS impact_onset_at,
        MIN(CASE WHEN event_type = 'alert_delivered'
                 THEN event_time END) AS alert_delivered_at,
        MIN(CASE WHEN event_type = 'acknowledged'
                 THEN event_time END) AS acknowledged_at,
        MIN(CASE WHEN event_type = 'mitigation_effective'
                 THEN event_time END) AS mitigation_effective_at,
        MIN(CASE WHEN event_type = 'service_restored'
                 THEN event_time END) AS service_restored_at,
        MIN(CASE WHEN event_type = 'recovery_verified'
                 THEN event_time END) AS recovery_verified_at
    FROM incident_event_ledger
    GROUP BY incident_id
)
SELECT
    incident_id,
    EXTRACT(EPOCH FROM
      (alert_delivered_at - impact_onset_at)) / 60.0 AS ttd_minutes,
    EXTRACT(EPOCH FROM
      (acknowledged_at - alert_delivered_at)) / 60.0 AS tta_minutes,
    EXTRACT(EPOCH FROM
      (mitigation_effective_at - impact_onset_at)) / 60.0 AS ttm_minutes,
    EXTRACT(EPOCH FROM
      (service_restored_at - impact_onset_at)) / 60.0 AS ttr_minutes,
    EXTRACT(EPOCH FROM
      (recovery_verified_at - service_restored_at)) / 60.0
      AS verify_minutes
FROM event_times;
```

### 14.1. Giới hạn của truy vấn

- MIN chỉ phù hợp nếu mỗi event type có một mốc duy nhất theo định nghĩa.
- Incident có nhiều impact wave cần model episode/cohort riêng.
- Alert delivered đầu tiên có thể không phải alert hữu ích.
- Timestamp estimated/unknown cần quality flag.
- Event thiếu sẽ tạo NULL; không thay bằng zero.
- Duration âm cần được đưa vào data-quality investigation.
- Ongoing incident cần snapshot duration riêng, không giả lập end event.

## 15. PromQL minh họa cho time-to-mitigate

Thời gian từ impact onset tới mitigation effective thường cần event timestamp được phát thành gauge hoặc metric phù hợp. Ví dụ dưới đây chỉ minh họa một incident đang hoạt động; không phải cách lưu event history duy nhất.

```promql
# Seconds elapsed since the first recorded impact onset.
time() - incident_impact_onset_timestamp_seconds{
  service="checkout",
  incident_id="INC-1001"
}
```

```promql
# Seconds elapsed since mitigation became effective.
time() - incident_mitigation_effective_timestamp_seconds{
  service="checkout",
  incident_id="INC-1001"
}
```

Metric timestamp kiểu gauge phải được cập nhật và retire đúng cách; không để series của incident cũ tồn tại gây cardinality growth. Với lịch sử dài hạn, event ledger/warehouse thường phù hợp hơn Prometheus time series.

## 16. Dashboard thời gian incident

Dashboard nên cho biết cả tốc độ phản ứng và chất lượng phục hồi.

### 16.1. Tổng quan

Hiển thị:

- Incident count theo severity.
- Median/P90 TTD, TTA, TTM, TTR và time-to-verify.
- Tỷ lệ đạt target theo từng metric.
- Ongoing incidents và current age.
- Longest open incidents.
- Tỷ lệ thiếu impact onset hoặc recovery timestamp.

### 16.2. Timeline cho từng incident

Một timeline nên có:

1. Impact onset và confidence.
2. Detection/alert delivery/acknowledgement.
3. Triage, declaration và IC assignment.
4. Mitigation proposed/approved/applied/effective.
5. Impact reduction.
6. Service restore và recovery verification.
7. Resolve/close.

Hiển thị khoảng trễ giữa command và effective state nếu có.

### 16.3. Breakdown

Filter theo:

- Severity.
- Service/team.
- Journey.
- Failure mode.
- Region.
- Detection source.
- Business impact class.
- Mitigation type.
- Time period.

### 16.4. Đừng trộn metric

Đặt TTM, TTR và time-to-verify thành các panel riêng. Nếu có một KPI tổng hợp, hiển thị định nghĩa và link tới metric specification.

## 17. Mục tiêu thời gian và SLO vận hành

Có thể đặt mục tiêu cho các giai đoạn, nhưng target phải phản ánh risk, service criticality và khả năng thực tế.

Ví dụ:

- TTA target cho page alert.
- TTD target cho critical user journey.
- TTM target cho một failure mode có mitigation đã chuẩn bị.
- TTR target cho service criticality.
- Recovery verification target cho payment/data pipeline.

Không dùng một con số target chung cho mọi incident. Một outage regional và một lỗi report nội bộ có mức rủi ro khác nhau.

### 17.1. Target cần có owner và rationale

Ghi:

- Metric definition.
- Target và measurement window.
- Severity/service scope.
- Business rationale.
- Data source.
- Exclusions/limitations.
- Owner và review date.

### 17.2. SLO cho response process khác SLO của service

Service SLO đo chất lượng user-facing service. Operational response objective đo khả năng phát hiện, acknowledge, mitigate hoặc restore. Hai loại có thể liên quan nhưng không thay thế nhau.

Ví dụ, TTA đạt target không chứng minh service availability đạt SLO. Ngược lại, service có thể phục hồi nhanh nhờ tự hồi phục dù paging/response process chưa hoạt động tốt.

## 18. Phân tích các khoảng thời gian để tìm điểm nghẽn

Đo tổng TTR cho biết kết quả; phân rã duration giúp tìm nơi cần cải tiến.

Một timeline có thể chia:

- Impact onset → first useful signal.
- Alert delivered → acknowledged.
- Acknowledged → triage decision.
- Decision → approval.
- Approved → action applied.
- Applied → effective.
- Effective → impact reduced.
- Impact reduced → service restored.
- Service restored → recovery verified.

### 18.1. Ví dụ phân tích

Giả sử TTM là 40 phút:

- 12 phút phát hiện và paging.
- 8 phút chờ đúng owner/authority.
- 5 phút thực hiện thay đổi.
- 15 phút chờ runtime và business metric phản ánh hiệu lực.

Nếu chỉ tối ưu tốc độ chạy lệnh, tối đa có thể tiết kiệm 5 phút. Cải thiện alert routing, quyền quyết định và telemetry effective-state có thể tạo tác động lớn hơn.

### 18.2. Phân biệt thời gian chờ và thời gian làm việc

Có thể phân tích:

- Active work time.
- Queue/wait time.
- Approval wait.
- Dependency/provider wait.
- Monitoring/stability window.
- Data reconciliation time.

Không coi toàn bộ thời gian incident là thời gian một responder “làm chậm”. Nhiều giai đoạn cần chờ an toàn, consistency hoặc xác nhận từ bên ngoài.

## 19. Diễn giải metric mà không tạo hành vi sai

KPI thời gian có thể tạo động cơ không mong muốn nếu dùng để xếp hạng cá nhân/đội mà không có context.

### 19.1. Các hành vi có thể phát sinh

- Đóng incident sớm để giảm TTR.
- Ghi impact onset muộn hơn thực tế.
- Chuyển trạng thái Resolved trước khi reconciliation xong.
- Hạ severity để tránh bị tính vào nhóm critical.
- Không declare incident hoặc tách incident để làm số liệu đẹp.
- Chọn mitigation có thể làm dashboard xanh nhưng chuyển impact sang cohort khác.
- Không ghi incident kéo dài hoặc thiếu timestamp.

### 19.2. Guardrails cho KPI

- Công bố metric definition và source of truth.
- Lưu audit trail cho timestamp/status/severity changes.
- Theo dõi ongoing incident và missing data.
- Đo user/business outcome cùng duration.
- Phân đoạn theo severity, journey và impact.
- Review outlier và correction.
- Không dùng metric thời gian đơn lẻ để đánh giá cá nhân.
- Đưa chất lượng recovery và recurrence vào cùng bức tranh.

### 19.3. Tốc độ không được đánh đổi tính đúng đắn

Mitigation nhanh nhưng gây data corruption có thể làm incident tệ hơn. Recovery phải được xác minh theo business/data invariants và authority. Mục tiêu là giảm thời gian impact với rủi ro được kiểm soát, không đơn giản là giảm số phút trên dashboard.

## 20. Ví dụ thực hành: incident checkout

**Bối cảnh giả định:** Checkout completion giảm sau rollout. Canary rollback được gửi nhanh nhưng runtime chuyển traffic chậm; sau khi traffic phục hồi, payment reconciliation còn pending.

### 20.1. Timeline

| Mốc | UTC |
|---|---|
| Impact onset | 09:40 |
| Alert delivered | 09:47 |
| Acknowledged | 09:50 |
| Incident declared | 09:53 |
| Rollback command sent | 10:05 |
| Traffic state confirms rollback | 10:08 |
| Completion below critical impact threshold | 10:12 |
| Checkout journey restored | 10:25 |
| Payment reconciliation verified | 10:40 |

### 20.2. Cách báo cáo

- TTD = 7 phút.
- TTA = 3 phút.
- TTM từ impact onset = 28 phút.
- Time to impact reduction = 32 phút.
- TTR = 45 phút.
- Time to verify recovery = 15 phút.

### 20.3. Insight

Rollback command time không phải effective time. Nếu dashboard chỉ đo lệnh được gửi, nó bỏ sót 3 phút traffic vẫn ở revision lỗi. Nếu TTR chỉ dựa trên checkout completion, residual payment reconciliation sẽ không được phản ánh; cần metric recovery verification riêng.

## 21. Ví dụ thực hành: queue backlog

**Bối cảnh giả định:** Consumer bị pause để tránh duplicate processing. API producer vẫn nhận event. Sau khi consumer hoạt động lại, backlog drain mất thêm 90 phút.

Các mốc:

- Impact onset: oldest event age vượt freshness objective.
- Detection: freshness alert firing.
- Mitigation effective: consumer được pause có kiểm soát, ngăn side effect sai.
- Impact reduced: duplicate risk được giới hạn, nhưng freshness vẫn vi phạm.
- Service restored: consumer xử lý ổn định và oldest age trở về ngưỡng.
- Recovery verified: DLQ/retry/reconciliation được kiểm tra.

Trong trường hợp này, pause consumer là containment có thể làm freshness xấu hơn trong ngắn hạn nhưng giảm rủi ro data integrity. Không nên chấm mitigation là thất bại chỉ vì queue age tăng sau khi pause; cần đo riêng risk containment và user/business recovery.

## 22. Ví dụ thực hành: data integrity

**Bối cảnh giả định:** Một job backfill ghi sai timestamp. Writer được dừng trong 12 phút, nhưng repair và reconciliation mất 4 giờ.

Đo riêng:

- Time to detect integrity invariant violation.
- Time to stop further mutation.
- Time to preserve evidence/restore point.
- Time to bound affected scope.
- Time to repair/reconcile.
- Time to verify business invariants.

Không coi “writer stopped” là service restored. Containment đã đạt nhưng data correctness vẫn chưa được chứng minh. TTR cho data integrity journey nên kết thúc khi recovery criteria được xác nhận, không phải khi job dừng.

## 23. YAML mẫu cho incident time metrics

Mẫu sau minh họa cách lưu event và duration. Thay schema theo incident platform và data warehouse thực tế.

```yaml
incident_metrics:
  incident_id: "INC-EXAMPLE-004"
  service: "checkout"
  severity:
    initial: "SEV-2"
    highest: "SEV-1"
  scope:
    journey: "checkout"
    region: "region-a"
    cohort: "web"

  timestamps:
    impact_onset:
      value: "2026-12-01T09:40:00Z"
      confidence: "ESTIMATED"
      source: "business-sli"
    alert_delivered:
      value: "2026-12-01T09:47:00Z"
      confidence: "CONFIRMED"
      source: "paging-audit"
    acknowledged:
      value: "2026-12-01T09:50:00Z"
      confidence: "CONFIRMED"
      source: "oncall-system"
    mitigation_applied:
      value: "2026-12-01T10:05:00Z"
      confidence: "CONFIRMED"
      source: "change-audit"
    mitigation_effective:
      value: "2026-12-01T10:08:00Z"
      confidence: "CONFIRMED"
      source: "routing-telemetry"
    impact_reduced:
      value: "2026-12-01T10:12:00Z"
      confidence: "CONFIRMED"
      source: "business-sli"
    service_restored:
      value: "2026-12-01T10:25:00Z"
      confidence: "CONFIRMED"
      source: "recovery-dashboard"
    recovery_verified:
      value: "2026-12-01T10:40:00Z"
      confidence: "CONFIRMED"
      source: "payment-reconciliation"

  durations_minutes:
    time_to_detect: 7
    time_to_acknowledge: 3
    time_to_mitigate_from_impact: 28
    time_to_impact_reduction: 32
    time_to_restore: 45
    time_to_verify_recovery: 15

  quality:
    ongoing: false
    missing_events: []
    clock_skew_detected: false
    correction_history: []

  metric_definition:
    ttm_start: "impact_onset"
    ttm_end: "mitigation_effective"
    ttr_start: "impact_onset"
    ttr_end: "service_restored"
    verification_end: "recovery_verified"
```

Không lưu duration như nguồn chân lý duy nhất nếu có thể tính lại từ event timestamps. Duration nên là derived field, có version metric definition và quality flag.

## 24. Những lỗi thường gặp khi đo thời gian incident

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Gọi mọi thứ là MTTR | Không biết start/end event | Đặt tên TTD/TTA/TTM/TTR/resolve cụ thể |
| Dùng declaration làm impact onset | Đánh giá thấp thời gian user bị ảnh hưởng | Dùng business/synthetic evidence |
| Dùng command time làm mitigation time | TTM đẹp giả | Đo effective runtime state |
| Dùng API 200 làm restore | Bỏ sót async/data impact | Đo critical journey và invariant |
| Dùng close time làm TTR | Lẫn recovery với paperwork | Tách restored/resolved/closed |
| Chỉ báo mean | Che tail và outlier | Báo median, percentile, count |
| Loại incident đang mở | TTR bị bias thấp | Báo ongoing/censored và age |
| Thay missing timestamp bằng zero | Sai thống kê | Giữ NULL/unknown và đo data quality |
| Không ghi timezone | Duration sai | Chuẩn hóa UTC và clock source |
| Gộp nhiều impact wave | Mất thông tin tái phát | Lưu impact intervals/cohorts |
| So sánh severity mix khác nhau | Kết luận sai về hiệu suất | Phân đoạn/chuẩn hóa |
| Đóng incident để đạt KPI | Khuyến khích hành vi xấu | Audit status và recovery evidence |
| Không đo residual work | Bỏ sót data/queue recovery | Tách time-to-verify |
| Chỉ đo thời gian responder thao tác | Bỏ qua wait/approval/dependency | Phân rã active và wait time |
| Không kiểm tra clock skew | Timeline có duration âm | Monitor clock và quality flags |
| Dùng KPI để xếp hạng cá nhân | Khuyến khích che giấu và blame | Dùng để cải tiến hệ thống, có context |

## 25. Tình huống thực hành

**Tình huống A — Alert tới muộn.** Business metric cho thấy impact từ 09:00, alert delivered lúc 09:20, IC declare lúc 09:25.

*Yêu cầu:* Tính TTD theo impact onset và phân biệt với thời gian tới declaration.

**Tình huống B — Lệnh rollback nhanh, traffic đổi chậm.** Command gửi lúc 10:00, effective lúc 10:12.

*Yêu cầu:* Xác định TTM theo effective time và nêu khoảng trễ control plane/runtime.

**Tình huống C — API phục hồi nhưng queue chưa drain.**

*Yêu cầu:* Định nghĩa TTR cho synchronous journey và recovery verification cho async flow.

**Tình huống D — Payment operation pending sau timeout.**

*Yêu cầu:* Chọn end event khi nào được coi là recovery verified; tránh dùng HTTP success.

**Tình huống E — Incident vẫn mở tại thời điểm báo cáo.**

*Yêu cầu:* Báo current age/censored observation và tránh loại khỏi phân phối.

**Tình huống F — Impact onset chỉ biết trong bucket 5 phút.**

*Yêu cầu:* Ghi timestamp range hoặc point-estimate convention, confidence và giới hạn.

**Tình huống G — Hai region phục hồi ở thời điểm khác nhau.**

*Yêu cầu:* Báo TTR theo region và xác định điều kiện restore toàn service.

**Tình huống H — Incident có hai wave impact.**

*Yêu cầu:* Lưu từng interval, phân biệt first impact, partial mitigation và recurrence.

**Tình huống I — Mean TTR tăng nhưng median giảm.**

*Yêu cầu:* Phân tích outlier, severity mix và percentile trước khi kết luận.

**Tình huống J — Severity được nâng từ SEV-2 lên SEV-1.**

*Yêu cầu:* Giữ history severity và xác định quy tắc phân đoạn trong báo cáo.

**Tình huống K — Incident close sau khi resolved 2 giờ.**

*Yêu cầu:* Phân biệt TTR, time-to-resolve và time-to-close.

**Tình huống L — Mitigation giảm impact nhưng tạo data reconciliation work.**

*Yêu cầu:* Đo impact reduction, service restore và verification riêng; mô tả trade-off.

**Tình huống M — Clock skew tạo event time trước impact onset.**

*Yêu cầu:* Xác định nguồn clock, ghi quality flag và không tự sửa timestamp.

**Tình huống N — Ticket bị gộp vào parent incident.**

*Yêu cầu:* Chọn entity phân tích và tránh double count.

**Tình huống O — TTM tốt lên sau khi thay threshold alert.**

*Yêu cầu:* Kiểm tra false positives/negatives và impact trước mitigation để chắc rằng cải thiện là thực.

**Tình huống P — Một service tự phục hồi trước khi on-call acknowledge.**

*Yêu cầu:* Phân biệt TTR, TTA và hiệu quả self-healing; không gán công lao/độ trễ sai.

## 26. Checklist đo thời gian giảm thiểu và phục hồi

**Metric definition**

- [ ] TTD, TTA, triage, TTM, impact reduction, TTR, verification, resolve và close được phân biệt.
- [ ] Mỗi metric có start event/end event rõ.
- [ ] MTTR được định nghĩa cụ thể nếu vẫn sử dụng.
- [ ] Metric phản ánh user journey/business outcome.
- [ ] Mitigation applied khác mitigation effective.
- [ ] Service restored khác recovery verified/resolved/closed.

**Timestamp và dữ liệu**

- [ ] Timestamp có timezone/UTC và nguồn.
- [ ] Event time được phân biệt với observed/ingested/recorded time.
- [ ] Impact onset có confidence/range khi chưa biết chính xác.
- [ ] Clock skew và ingestion delay được kiểm tra.
- [ ] Missing events không bị thay bằng zero.
- [ ] Incident ongoing được báo cáo như censored/open.
- [ ] Impact waves/cohorts và parent-child incidents được xử lý nhất quán.

**Phân tích và dashboard**

- [ ] Báo count, mean, median, percentile và ongoing age.
- [ ] Phân đoạn theo severity, service, journey và failure mode.
- [ ] Có timeline từ impact tới verified recovery.
- [ ] Phân tích active time và wait time khi cần.
- [ ] TTR không bị thay bằng close time.
- [ ] Data quality và metric definition được hiển thị.

**Governance và hành vi**

- [ ] Target có rationale, owner và scope.
- [ ] Không dùng một KPI thời gian đơn lẻ để đánh giá cá nhân.
- [ ] Status/severity/timestamp correction có audit trail.
- [ ] Recovery được xác minh bằng tiêu chí business/data phù hợp.
- [ ] Kết quả đo được chuyển thành action cải tiến có owner.

## Ghi nhớ

**Đo đúng thời gian incident nghĩa là đo từ lúc người dùng bắt đầu chịu impact tới lúc tác động được giảm, journey được phục hồi và recovery được xác minh.** TTD, TTA, TTM, TTR, time-to-verify, time-to-resolve và time-to-close trả lời các câu hỏi khác nhau. Hãy định nghĩa start/end event, dùng timestamp có nguồn và timezone, phân biệt command applied với mitigation effective, đồng thời giữ lại incident đang mở và các khoảng impact chưa chắc chắn.

Báo cáo mean cùng median/percentile, phân đoạn theo severity và journey, theo dõi residual data/queue work và kiểm soát chất lượng dữ liệu. Dùng metric để tìm điểm nghẽn trong telemetry, routing, decision, execution và verification; không dùng nó để thúc ép đóng incident sớm hoặc đánh giá con người ngoài bối cảnh. Thành công là giảm thời gian người dùng chịu tác động trong khi vẫn khôi phục đúng và an toàn.
